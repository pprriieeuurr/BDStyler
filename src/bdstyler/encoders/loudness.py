"""The loudness of a sound stream, measured by ONE pass of ffmpeg's ``ebur128`` filter.

``ebur128`` is the EBU R128 / ITU-R BS.1770 meter: with ``peak=true`` it reports, when the stream
ends, the integrated loudness (LUFS), the loudness range (LU) and the true peak (dBFS) of what it
heard, in a *summary* at the end of the log. :func:`loudness_command` builds the command that
decodes one audio stream to nowhere through that filter, :func:`measure_loudness` runs it with
progress and cancellation and :func:`parse_summary` reads the summary. This module knows no target
level: what to do with a measure is up to the caller (``bdmv/loudness.py``).

**The meter, not ``loudnorm``.** ``loudnorm`` measures too (``print_format=json``), but its
``linear`` second pass falls back to a dynamic one, silently, for a source whose range is wider
than its target or whose peak is too close to it; its integrated reading is a few tenths of a LU
below this meter's, the one the written files are checked with; and it takes about three times as
long on a 5.1 track. See ``docs/ARCHITECTURE.md`` (the decision on the loudness).

**The layout is the one that will be written.** The ``-ac`` option of a clip is applied after its
filters, so it cannot be used to measure a downmix: ``aformat=channel_layouts=…`` in front of the
meter brings the stream to the layout of the track on the disc (stereo or 5.1; 7.1 is written as
5.1, three to five channels as stereo). The weights of BS.1770 apply to the layout so measured: the
surround channels count a little more, the LFE not at all.

**The summary is read as it is written**, line by line, by a sink of the error output of ffmpeg
(:class:`_SummaryReader`): nothing depends on how many lines the end of the log holds, and the
lines of the summary do not crowd the message of a failure. A stream whose sound changes format in
the middle (a programme in 5.1 and its adverts in stereo) makes ffmpeg rebuild its filters, each
generation of the meter then reports its own part: no single reading describes the stream, which
is refused rather than guessed. No Qt.
"""

from __future__ import annotations

import math
import re
from collections import deque
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from bdstyler.encoders.ffmpeg import FfmpegError, find_ffmpeg, run_ffmpeg
from bdstyler.encoders.tools import SOUND_INPUT
from bdstyler.i18n import tr
from bdstyler.tasks import BackendUnavailableError, CancelCheck, ToolError

__all__ = [
    "SILENCE_LUFS",
    "Loudness",
    "LoudnessError",
    "loudness_command",
    "measure_loudness",
    "meter_layout",
    "parse_summary",
]

#: The absolute gate of the meter: what it reports for a sound that never rises above it (silence,
#: a sound too faint to count, one shorter than a block of 400 ms).
SILENCE_LUFS: Final = -70.0
#: Lines that are not part of a summary and that are kept, to explain a missing summary.
_TAIL_LINES = 6
#: The layout of the meter for the channels of a track of the disc.
_LAYOUTS: Final = {1: "mono", 2: "stereo", 6: "5.1"}
#: ``[Parsed_ebur128_1 @ 0x55…]`` in front of the first line of the summary (and, in some versions
#: of ffmpeg, of the others too).
_PREFIX = r"^(?:\[[^\]]*\]\s*)?\s*"
_NUMBER = r"(-?inf|[-+]?\d+(?:\.\d+)?)"
_SUMMARY = re.compile(_PREFIX + r"Summary:\s*$")
_FIELDS: Final = {
    "integrated": re.compile(_PREFIX + r"I:\s*" + _NUMBER + r"\s*LUFS\s*$"),
    "lra": re.compile(_PREFIX + r"LRA:\s*" + _NUMBER + r"\s*LU\s*$"),
    "true_peak": re.compile(_PREFIX + r"Peak:\s*" + _NUMBER + r"\s*dBFS\s*$"),
}
#: Every line that the summary is made of, the ones that are not read included.
_SUMMARY_LINE = re.compile(
    _PREFIX
    + r"(?:Integrated loudness:|Loudness range:|True peak:|I:|LRA:|LRA low:|LRA high:"
    + r"|Threshold:|Peak:)"
)
_NO_SUCH_FILTER = re.compile(r"No such filter: '([^']+)'")


class LoudnessError(ToolError):
    """The loudness of a stream could not be measured. The message says why, in a phrase that a
    sentence can carry (``"ffmpeg s'est arrêté en erreur (code 1) : …"``): the caller words the
    notice it makes of it.
    """


@dataclass(frozen=True, slots=True)
class Loudness:
    """What ``ebur128`` measured of a sound: ``integrated`` loudness (LUFS), ``true_peak``
    (dBFS, the peak of the signal once oversampled, which is what a converter will reproduce)
    and ``lra``, the loudness range (LU).
    """

    integrated: float
    true_peak: float
    lra: float

    @property
    def measurable(self) -> bool:
        """Does the measure say how loud the sound is? Not for silence, for a sound too faint
        to pass the gate of the meter, or for one shorter than 400 ms (all reported as
        :data:`SILENCE_LUFS`), nor if the meter gave no real number.
        """
        return (
            math.isfinite(self.integrated)
            and math.isfinite(self.true_peak)
            and self.integrated > SILENCE_LUFS
        )


def meter_layout(channels: int) -> str:
    """The layout name of ffmpeg for a track of ``channels`` channels (1, 2 or 6), which is
    what the disc is written with; ``ValueError`` for any other count.
    """
    try:
        return _LAYOUTS[channels]
    except KeyError:
        raise ValueError(f"no loudness layout for {channels} channels") from None


def loudness_command(
    ffmpeg: str,
    source: Path,
    stream: int | None,
    channels: int,
    duration_s: float | None,
    *,
    sound: bool = False,
    companion: int | None = None,
) -> list[str]:
    """The command that measures audio stream ``stream`` of ``source`` (``None``: its first one)
    as a track of ``channels`` channels, over its first ``duration_s`` seconds (``None`` or 0:
    all of it): the sound is decoded to nowhere through the meter, and its summary is in the log.
    ``sound``: ``source`` is the music of a menu (:data:`~bdstyler.encoders.tools.SOUND_INPUT`).
    ``companion``: a stream read as well, copied to nowhere: the TrueHD of ``stream`` when that is
    its AC-3 core, which ffmpeg can otherwise give nothing of.
    """
    command = [
        ffmpeg, "-hide_banner", "-nostdin", "-v", "info",
        *(SOUND_INPUT if sound else ()), "-i", str(source),
    ]  # fmt: skip
    if companion is not None:
        limit = ["-t", f"{duration_s:.3f}"] if duration_s else []
        command += ["-map", f"0:{companion}", "-c", "copy", *limit, "-f", "null", "-"]
    command += ["-map", f"0:{stream}" if stream is not None else "0:a:0"]
    meter = f"aformat=channel_layouts={meter_layout(channels)},ebur128=peak=true:framelog=quiet"
    if duration_s:
        command += ["-t", f"{duration_s:.3f}"]
        if sound:  # -t counts the samples: the timestamps of a sound can start late
            meter = f"asetpts=N/SR/TB,{meter}"
    return [*command, "-af", meter, "-f", "null", "-"]


def parse_summary(lines: Iterable[str]) -> Loudness | None:
    """The measure that the summary of the meter in ``lines`` (a log of ffmpeg) gives, or ``None``
    if it has none. ``LoudnessError`` if it has several (see the module).
    """
    reader = _SummaryReader()
    for line in lines:
        reader.keep(line)
    return reader.result()


def measure_loudness(
    source: Path,
    *,
    stream: int | None,
    channels: int,
    duration_s: float | None,
    ffmpeg: str | None = None,
    on_fraction: Callable[[float], None] | None = None,
    cancel: CancelCheck | None = None,
    sound: bool = False,
    companion: int | None = None,
) -> Loudness:
    """Measures audio stream ``stream`` of ``source`` (``None``: the first one) as a track of
    ``channels`` channels (see :func:`loudness_command`), the first ``duration_s`` seconds of it.

    ``on_fraction`` gets the fraction done (0 to 1), ``cancel`` stops the pass as soon as it says
    so (:class:`~bdstyler.tasks.OperationCancelled`). Raises
    :class:`~bdstyler.tasks.BackendUnavailableError` if ffmpeg is missing or has no ``ebur128``
    filter, and :class:`LoudnessError` if the stream cannot be read, or the log has no summary,
    or has several (a measure that is not a number is still a measure: see
    :attr:`Loudness.measurable`).
    """
    executable = find_ffmpeg(ffmpeg)
    reader = _SummaryReader()
    try:
        run_ffmpeg(
            loudness_command(
                executable,
                source,
                stream,
                channels,
                duration_s,
                sound=sound,
                companion=companion,
            ),
            duration_s=duration_s or 0.0,
            on_fraction=on_fraction,
            cancel=cancel,
            stderr_sink=reader.keep,
        )
    except FfmpegError as error:
        if (missing := _NO_SUCH_FILTER.search(str(error))) is not None:
            raise BackendUnavailableError(
                tr(
                    "Ce « ffmpeg » ne sait pas mesurer le volume sonore : "
                    "le filtre « {name} » lui manque."
                ).format(name=missing[1])
            ) from error
        raise LoudnessError(str(error)) from error
    measured = reader.result()
    if measured is None:
        raise LoudnessError(
            tr("ffmpeg n'a rendu aucune mesure du volume sonore : {detail}").format(
                detail=" | ".join(reader.tail) or tr("aucun message")
            )
        )
    return measured


class _SummaryReader:
    """Reads the summaries of the meter in the log of ffmpeg as it is written, line by line.

    ``keep`` is the sink of the error output (see ``run_process``): it runs in the thread that
    drains the pipe, only tests and appends, and what it has found is read once ffmpeg has ended.
    A summary opens at its ``Summary:`` line and is complete when its three readings are in;
    lines of another kind that come between (a warning) do not break it, and the start of another
    summary drops one that was never complete.
    """

    def __init__(self) -> None:
        self.found: list[Loudness] = []
        #: The last lines that are not the summary's: what a missing summary is explained with.
        self.tail: deque[str] = deque(maxlen=_TAIL_LINES)
        self._open: dict[str, float] | None = None

    def keep(self, line: str) -> bool:
        """Takes ``line`` if the summary owns it (and says so: it is then no news of a failure)."""
        text = line.rstrip()
        if _SUMMARY.match(text) is not None:
            self._open = {}
            return True
        if _SUMMARY_LINE.match(text) is None:
            if text.strip():
                self.tail.append(text.strip())
            return False
        if self._open is not None:
            self._read(text)
        return True

    def result(self) -> Loudness | None:
        """The one measure of the stream; ``None`` without any summary."""
        if len(self.found) > 1:
            raise LoudnessError(
                tr(
                    "le son change de format en cours de lecture : ffmpeg l'a mesuré en {count} "
                    "parties, sans mesure d'ensemble"
                ).format(count=len(self.found))
            )
        return self.found[0] if self.found else None

    def _read(self, text: str) -> None:
        assert self._open is not None
        for name, pattern in _FIELDS.items():
            if (match := pattern.match(text)) is not None:
                self._open.setdefault(name, float(match[1]))
        if len(self._open) == len(_FIELDS):
            self.found.append(Loudness(**self._open))
            self._open = None
