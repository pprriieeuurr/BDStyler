"""Running ffmpeg while following its progress (``-progress``), with immediate cancellation.

Besides its work, ffmpeg can write a regular report (about twice a second) as blocks of
``key=value`` ending with ``progress=continue`` — or ``progress=end`` at the end.
:class:`ProgressReader` gets from it the position reached in the output (``out_time_us``)
and relates it to the expected duration; :func:`run_ffmpeg` plugs this reader into
:func:`~bdstyler.encoders.runner.run_process` (argument list, cancellation, tail of the
error output to explain a failure).

*Building* the disc-specific commands stays with their users (e.g. the Blu-ray clip of
``bdmv/bdmvkit_writer.py``); this module only builds generic commands, such as
:func:`extract_text_subtitles` (text subtitles of a video → SRT files, in one pass).
"""

from __future__ import annotations

import re
import shutil
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Final

from bdstyler.encoders.runner import run_process
from bdstyler.encoders.tools import TOOL_HINT
from bdstyler.i18n import tr
from bdstyler.tasks import BackendUnavailableError, CancelCheck, ToolError

__all__ = [
    "PROGRESS_ARGUMENTS",
    "FfmpegError",
    "ProgressReader",
    "extract_text_subtitles",
    "extraction_command",
    "pgs_extraction_command",
    "run_ffmpeg",
]

#: Global options added to each command: report on the standard output, without the usual
#: status line (written to the error output, it would drown the real messages).
PROGRESS_ARGUMENTS: Final = ("-progress", "pipe:1", "-nostats")
#: Lines of the error output quoted in the message of a failure.
_ERROR_LINES = 6
_OUT_TIME = re.compile(r"^(-)?(\d+):(\d{2}):(\d{2}(?:\.\d+)?)$")


class FfmpegError(ToolError):
    """ffmpeg ended with an error; the message quotes the tail of its error output."""


class ProgressReader:
    """Reads the ``-progress`` report and reports the fraction done (0..1).

    The position comes from ``out_time_us``; failing that, ``out_time_ms`` (in microseconds too,
    despite its name: a historical quirk of ffmpeg) or ``out_time`` (``HH:MM:SS.ffffff``).
    Missing values ("N/A" at startup) or negative ones are ignored; the fraction never goes
    back and is only reported once per block (``progress=…`` line).
    """

    def __init__(self, duration_s: float, on_fraction: Callable[[float], None]) -> None:
        self._duration_s = duration_s
        self._on_fraction = on_fraction
        self._position_s = 0.0
        self.finished = False  # ``progress=end`` received

    @property
    def position_s(self) -> float:
        return self._position_s

    def feed(self, line: str) -> None:
        key, separator, value = line.partition("=")
        if not separator:
            return
        key, value = key.strip(), value.strip()
        if key in ("out_time_us", "out_time_ms", "out_time"):
            seconds = _seconds(key, value)
            if seconds is not None and seconds > self._position_s:
                self._position_s = seconds
        elif key == "progress":
            self.finished = value == "end"
            self._on_fraction(1.0 if self.finished else self.fraction())

    def fraction(self) -> float:
        if self._duration_s <= 0:
            return 0.0
        return min(1.0, self._position_s / self._duration_s)


def run_ffmpeg(
    command: Sequence[str | Path],
    *,
    duration_s: float,
    on_fraction: Callable[[float], None] | None = None,
    cancel: CancelCheck | None = None,
) -> None:
    """Runs ``command`` (``command[0]``: the ffmpeg executable) while following its progress.

    ``duration_s``: expected duration of the output, to which the position is related.
    :data:`PROGRESS_ARGUMENTS` is added right after the executable. Raises :class:`FfmpegError`
    if ffmpeg fails, :class:`~bdstyler.tasks.OperationCancelled` on cancellation (ffmpeg is
    then stopped); an exception raised by ``on_fraction`` stops ffmpeg in the same way.
    """
    arguments = [str(argument) for argument in command]
    if not arguments:
        raise ValueError(tr("La commande est vide."))
    reader = ProgressReader(duration_s, on_fraction or _ignore)
    result = run_process(
        [arguments[0], *PROGRESS_ARGUMENTS, *arguments[1:]],
        on_line=reader.feed,
        cancel=cancel,
        check=False,
    )
    if result.returncode != 0:
        lines = result.stderr_tail.strip().splitlines()[-_ERROR_LINES:]
        detail = " | ".join(line.strip() for line in lines if line.strip()) or tr("aucun message")
        raise FfmpegError(
            tr("ffmpeg s'est arrêté en erreur (code {returncode}) : {detail}").format(
                returncode=result.returncode, detail=detail
            )
        )


def extraction_command(ffmpeg: str, source: Path, outputs: Mapping[int, Path]) -> list[str]:
    """Command that writes each text subtitle stream of ``outputs`` (index → file) as SRT.

    A single read of the file for all the tracks: extracting means reading the whole video.
    ffmpeg itself converts ASS, WebVTT and mov_text to SRT (italics, bold, ``{\\anN}``).
    """
    command = [ffmpeg, "-hide_banner", "-nostdin", "-v", "error", "-y", "-i", str(source)]
    for index, out in outputs.items():
        command += ["-map", f"0:{index}", "-c:s", "srt", "-f", "srt", str(out)]
    return command


def pgs_extraction_command(ffmpeg: str, source: Path, outputs: Mapping[int, Path]) -> list[str]:
    """Command that writes each PGS subtitle stream of ``outputs`` (index → file) as a ``.sup``
    file, its segments as they are: a single read of the file for all the tracks.
    """
    command = [ffmpeg, "-hide_banner", "-nostdin", "-v", "error", "-y", "-i", str(source)]
    for index, out in outputs.items():
        command += ["-map", f"0:{index}", "-c:s", "copy", "-f", "sup", str(out)]
    return command


def extract_text_subtitles(
    source: Path,
    outputs: Mapping[int, Path],
    *,
    duration_s: float,
    ffmpeg: str | None = None,
    on_fraction: Callable[[float], None] | None = None,
    cancel: CancelCheck | None = None,
) -> None:
    """Extracts the text subtitle streams of ``source`` into SRT files (see the command)."""
    executable = ffmpeg or shutil.which("ffmpeg")
    if executable is None:
        raise BackendUnavailableError(
            tr("« ffmpeg » est introuvable : {hint}.").format(hint=tr(TOOL_HINT))
        )
    if outputs:
        run_ffmpeg(
            extraction_command(executable, source, outputs),
            duration_s=duration_s,
            on_fraction=on_fraction,
            cancel=cancel,
        )


def _ignore(fraction: float) -> None:
    del fraction


def _seconds(key: str, value: str) -> float | None:
    """Position in seconds of an ``out_time*`` line; ``None`` if unreadable or negative."""
    if key == "out_time":
        match = _OUT_TIME.match(value)
        if match is None or match.group(1):
            return None
        hours, minutes, seconds = match.group(2, 3, 4)
        return int(hours) * 3600 + int(minutes) * 60 + float(seconds)
    try:
        microseconds = int(value)
    except ValueError:
        return None
    return microseconds / 1_000_000 if microseconds >= 0 else None
