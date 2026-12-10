"""Black pictures, silences and scene changes of a video, found by ONE pass of ffmpeg.

ffmpeg has a detector for each: ``blackdetect``, ``silencedetect`` and ``scdet``. They run
together in a single ``-filter_complex`` (one chain per detection, ``-f null -`` as the output),
so the file is read and decoded once, and only the streams that a detection names are decoded:
a pass that looks for silences alone never touches the picture. :func:`detection_command` builds
that command, :func:`run_detection` runs it with progress and cancellation, and
:func:`parse_log` turns what a detector found into :class:`Interval` s of seconds.

What a detector found is read from the **log** of ffmpeg (``-v info``): each detector writes a
line for every interval or cut it finds, and applies its own minimum duration before it does.
:func:`~bdstyler.encoders.ffmpeg.run_ffmpeg` hands those lines over as they come, the rest of
the log is kept to explain a failure, and the standard output is left to the progress. The
``metadata`` filters could write the same to a file, but a file does not survive what ffmpeg
does when the picture changes size or the sound changes layout in the middle of a file (a
programme in 5.1 and its adverts in stereo, two recordings joined): it rebuilds the whole filter
graph, each ``metadata`` filter opens its file again from scratch, and everything found before
is gone, with no error and a plausible list. The log has all of it: the old filters report what
they had when they are flushed, the new ones go on from there (see :func:`parse_log` for how an
interval that the change cuts in two is put back together, by the times alone).

The times are counted on the clock of the video alone, as ffmpeg starts it when only the picture
is read (what the preview of a title uses, and a pass for black pictures or cuts): ffmpeg starts
the clock of a transport stream at the first time stamp of the streams that a command reads, so
the same silence is at another time in a pass that reads the sound (the sound and the picture of
a television capture start a fraction of a second apart). :func:`run_detection` brings a pass
that reads the sound back onto the clock of the picture (see ``picture_stream``); the first
packet of the picture is written to a file of a temporary folder that ffmpeg runs in, under a
bare name: no path enters the command but the file that is read.

Nothing here knows the project, and no Qt: what the intervals mean for chapters is up to the
caller (``core/chapter_detection.py``).
"""

from __future__ import annotations

import contextlib
import math
import os
import re
import tempfile
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Final

from bdstyler.encoders.ffmpeg import FfmpegError, find_ffmpeg, run_ffmpeg
from bdstyler.i18n import tr
from bdstyler.tasks import BackendError, BackendUnavailableError, CancelCheck

__all__ = [
    "Detection",
    "Detector",
    "Interval",
    "detection_command",
    "parse_log",
    "parse_start",
    "run_detection",
    "start_command",
]


class Detector(StrEnum):
    """What a detection looks for."""

    #: Pictures that are black (``blackdetect``): fades between sequences, ad breaks.
    BLACK = "black"
    #: Passages without sound (``silencedetect``).
    SILENCE = "silence"
    #: Cuts of the picture (``scdet``).
    SCENES = "scenes"


#: Width of the pictures that the video detectors look at, and the scaler that gets them there:
#: the thresholds then mean the same thing on a 480p capture and on a 4K file, and noise is
#: averaged away. Not a speed gain (the decoder is the cost, measured), but ``area`` gives the
#: same intervals as the default scaler on the clips tried.
_SCALE: Final = "scale=320:-2:flags=area"
#: The log level of the pass: ``info``, where the detectors write what they find, and ``repeat``
#: so that ffmpeg never folds two equal lines into "Last message repeated".
_LOG_LEVEL: Final = "repeat+info"
_NO_SUCH_FILTER = re.compile(r"No such filter: '([^']+)'")
_FILTER_OF: Final = {
    Detector.BLACK: "blackdetect",
    Detector.SILENCE: "silencedetect",
    Detector.SCENES: "scdet",
}
#: A line of the log that a detector wrote: ``[blackdetect @ 0x55e78214d2c0] black_start:…``, in
#: front of which ffmpeg puts the NAME of what wrote it, and that name depends on its version. Up
#: to 8.0 the filters log through their private context, whose name is that of the filter
#: (``blackdetect``). From 8.1 they log through their filter context, whose name is the one the
#: graph gave it: ``Parsed_<filter>_<place in the graph>`` in a ``-filter_complex`` (the form here),
#: or ``<filter>@<name>`` for a filter the graph names itself. The words after the bracket are the
#: same in all. The name is read for the filter, and for nothing else (the place in a graph is
#: that of the filters of one graph: the next one, after a rebuild, numbers its own the same way).
#: The address (``%p``, which is with or without ``0x``, in upper or lower case) is NOT used
#: either: ffmpeg frees the filters of the graph it rebuilds and the new ones may be given the
#: same addresses (seen: two ``blackdetect`` of one run at one address), so it tells no instance
#: from another. The line must START with the bracket: what a file writes in its tags is indented
#: and never does.
_LOG_LINE = re.compile(
    rf"^\[(?P<graph>Parsed_)?(?P<filter>{'|'.join(_FILTER_OF.values())})"
    r"(?(graph)_\d+|(?:@\S+)?) @ \S+\] (?P<said>.*)$"
)
#: What the detectors say: a black picture (all at once, when it ends), the start and the end of a
#: silence, a cut (its score, then its instant).
_BLACK_SAID = re.compile(r"^black_start:(\S+) black_end:(\S+) black_duration:\S+$")
_SILENCE_START_SAID = re.compile(r"^silence_start: (\S+)$")
_SILENCE_END_SAID = re.compile(r"^silence_end: (\S+) \| silence_duration: \S+$")
_CUT_SAID = re.compile(r"^lavfi\.scd\.score: \S+, lavfi\.scd\.time: (\S+)$")
#: Seconds at most between the end of a black picture or a silence and the start of the next one of
#: the same detection for the two to be one. ffmpeg flushes the filters of the graph it drops,
#: which report what they have at the last picture or sound they saw, and the new ones start at the
#: next (a picture apart: 0.04 s at 25 pictures a second; the pictures of a capture can lag behind
#: its sound by more: 0.16 s measured). The log does not say which filter wrote a line, so a break
#: that a rebuild cut in two cannot be told from two that are this close, and they are one: two
#: chapters so close are one anyway (the least gap of the interface is 30 s).
_JUNCTION_S: Final = 1.0
#: Where the first packet of the video is written (``framecrc``): by the pass itself, and by the
#: run that reads the video alone. Bare names in the folder that ffmpeg runs in.
_PASS_START: Final = "start.txt"
_ALONE_START: Final = "alone.txt"
#: ``framecrc`` names the time base of the stream (``#tb 0: 1/90000``) before its packets.
_TIME_BASE = re.compile(r"^#tb\s+0:\s*(\d+)/(\d+)", re.MULTILINE)


@dataclass(frozen=True, slots=True)
class Detection:
    """One detection: what to look for, in which stream of the file, and how strictly.

    ``stream`` is the index of the stream in the file (what ``-map 0:N`` takes). ``threshold``:
    black, the level of luma that still counts as black (0 to 1, ``pix_th``); silence, the
    level of sound that still counts as silent, in dB (negative: ``noise``); scenes, the score
    of a cut (0 to 100, ``scdet``). ``min_duration_s``: the shortest black or silence to report
    (above 0; the detector itself drops the shorter ones); scenes have none (0).
    """

    detector: Detector
    stream: int
    threshold: float
    min_duration_s: float = 0.0

    def __post_init__(self) -> None:
        if self.stream < 0:
            raise ValueError("a stream index is not negative")
        if not (math.isfinite(self.threshold) and math.isfinite(self.min_duration_s)):
            raise ValueError("a threshold and a duration are finite numbers")
        if self.detector is Detector.SCENES:
            if not 0 <= self.threshold <= 100:
                raise ValueError("the threshold of a scene change is between 0 and 100")
            if self.min_duration_s != 0:
                raise ValueError("a scene change has no duration")
            return
        if self.min_duration_s <= 0:
            raise ValueError("the minimum duration of a black or a silence is above 0")
        if self.detector is Detector.BLACK and not 0 <= self.threshold <= 1:
            raise ValueError("the threshold of black is between 0 and 1")
        if self.detector is Detector.SILENCE and self.threshold >= 0:
            raise ValueError("the threshold of silence is a negative level in dB")


@dataclass(frozen=True, slots=True)
class Interval:
    """A black picture or a silence from ``start_s`` to ``end_s`` (seconds from the start of the
    file), or a scene change at ``start_s`` (``end_s`` is then ``start_s``).

    ``end_s`` is ``None`` when it lasts to the end of the file and the detector wrote no end for
    it (ffmpeg 6.1 closes it at the last picture or sound; a version that does not leaves it open).
    """

    start_s: float
    end_s: float | None


def detection_command(
    ffmpeg: str,
    source: Path,
    detections: Sequence[Detection],
    *,
    picture_stream: int | None = None,
) -> list[str]:
    """Command that decodes the streams of ``detections`` once; what the detectors find is in
    the log (see :func:`parse_log`).

    Each stream feeds one detection and each kind of detection is made once (a ``ValueError``
    otherwise: a stream is read by one chain of the graph, and the log of a filter does not say
    which of two of a kind wrote a line); the output is discarded (``-f null -``). With
    ``picture_stream`` (a video stream), a second output writes the first packet of that stream,
    copied and not decoded, to a file of the folder that ffmpeg runs in: see :func:`parse_start`.
    """
    if not detections:
        raise ValueError("a detection pass looks for something")
    streams = [detection.stream for detection in detections]
    if len(set(streams)) != len(streams):
        raise ValueError("a stream is read by one detection only")
    kinds = [detection.detector for detection in detections]
    if len(set(kinds)) != len(kinds):
        raise ValueError("a kind of detection is made once per pass")
    graph = ";".join(
        f"[0:{detection.stream}]{_chain(detection)}[o{index}]"
        for index, detection in enumerate(detections)
    )
    command = [ffmpeg, "-hide_banner", "-nostdin", "-v", _LOG_LEVEL, "-i", str(source)]
    command += ["-filter_complex", graph]
    for index in range(len(detections)):
        command += ["-map", f"[o{index}]"]
    command += ["-f", "null", "-"]
    if picture_stream is not None:
        command += _first_packet(picture_stream, _PASS_START)
    return command


def start_command(ffmpeg: str, source: Path, picture_stream: int) -> list[str]:
    """Command that reads the video stream ``picture_stream`` ALONE and writes its first packet
    (copied, not decoded) to the folder it runs in: the clock that a pass for black pictures
    uses, and the preview of the title. See :func:`parse_start`.
    """
    command = [ffmpeg, "-hide_banner", "-nostdin", "-v", "error", "-i", str(source)]
    return command + _first_packet(picture_stream, _ALONE_START)


def parse_start(text: str) -> float | None:
    """The time, in seconds, of the first packet of a stream that a ``framecrc`` report holds, on
    the clock of the pass that wrote it; ``None`` if it holds no packet or an unreadable one.

    The presentation time of the packet, failing that its decoding time.
    """
    base = _TIME_BASE.search(text)
    if base is None or int(base[1]) < 1 or int(base[2]) < 1:
        return None
    for line in text.splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        fields = [field.strip() for field in line.split(",")]
        if len(fields) < 3 or fields[0] != "0":
            return None
        for ticks in (fields[2], fields[1]):  # the presentation time, then the decoding time
            try:
                return int(ticks) * int(base[1]) / int(base[2])
            except ValueError:
                continue
        return None
    return None


def parse_log(detection: Detection, text: str) -> list[Interval]:
    """The intervals of ``detection`` that the log of ffmpeg holds, in the order of the log.

    ``text`` is the log (or the lines of it that the detectors wrote: the others are skipped).
    Only the lines of the detector's own filter, however the version of ffmpeg names it in front
    of them (see ``_LOG_LINE``), and in the form it writes count (``black_start:…
    black_end:…`` all at once, ``silence_start: …`` then ``silence_end: …``, ``lavfi.scd.score:
    …, lavfi.scd.time: …``); a value that is not a finite number and a line cut by a crash are
    skipped. A silence that starts inside one that is open and an end with no start are ignored;
    an end before its start too. A negative start is 0. A silence that has a start and no end lasts
    to the end of the file (``end_s`` ``None``).

    The detectors apply their minimum duration before they write: nothing is filtered here.

    ffmpeg rebuilds its filter graph when the size of the picture or the layout of the sound
    changes, and the new filters report from scratch: what an old filter had found is in the log
    (it is flushed first, and writes the interval it had open as ending at its last picture or
    sound), and what follows is written by a new one. A black picture or a silence that went on
    across the change is thus two, the first ending where the old filter stopped and the second
    starting where the new one began (at most :data:`_JUNCTION_S` later). Nothing in a line says
    which filter wrote it (the address does not, see ``_LOG_LINE``), so the times decide: of
    two intervals less than :data:`_JUNCTION_S` apart, or overlapping, the second continues the
    first, and they are one, ending where the second does. Two that a filter really wrote and
    that are that close are one for the same reason, which costs a chapter that is next to
    another one anyway. A cut of the scene exactly where the size of the picture changes is not
    seen (there is no picture to compare with), and a black picture or silence that the change
    cuts in two halves that are both shorter than the minimum duration is not either.
    """
    name = _FILTER_OF[detection.detector]
    lines = [
        found["said"]
        for line in text.splitlines()
        if (found := _LOG_LINE.match(line.rstrip())) is not None and found["filter"] == name
    ]
    if detection.detector is Detector.SCENES:
        cuts = (_cut(said) for said in lines)
        return [Interval(time, time) for time in cuts if time is not None]
    black = detection.detector is Detector.BLACK
    return _joined(_black_spans(lines) if black else _silence_spans(lines))


def run_detection(
    source: Path,
    detections: Sequence[Detection],
    *,
    duration_s: float,
    picture_stream: int | None = None,
    ffmpeg: str | None = None,
    on_fraction: Callable[[float], None] | None = None,
    cancel: CancelCheck | None = None,
) -> list[list[Interval]]:
    """Runs the detections on ``source`` in one pass and returns the intervals of each, in the
    order of ``detections``.

    ``duration_s`` is the length of the file, to relate the progress to (``on_fraction``, 0 to
    1); ``cancel`` stops ffmpeg as soon as it says so
    (:class:`~bdstyler.tasks.OperationCancelled`). Raises
    :class:`~bdstyler.tasks.BackendUnavailableError` if ffmpeg is missing or lacks one of the
    filters (a stripped build), :class:`~bdstyler.encoders.ffmpeg.FfmpegError` if it fails (a
    stream that is not there, an unreadable file) and :class:`~bdstyler.tasks.BackendError` if
    the temporary folder of a pass on the clock of the picture cannot be used. That folder is
    removed whatever happens.

    The times are those of the pass, which ffmpeg counts from the first time stamp of the streams
    that the command reads. ``picture_stream`` (the video stream of the file) puts a pass that
    reads a sound on the clock of the video alone, which is that of a pass that reads the picture
    only and of the preview: the pass writes the time of the first packet of the video on its own
    clock, a second run of ffmpeg that reads the video alone writes it on the clock of the video,
    and the difference (nothing for a pass that reads only the picture, which is not asked) is
    taken off every time. The same silence is thereby at the same instant of the picture whether
    the sound of a capture starts before the picture or after it. What falls before the first
    picture is cut off (a negative time is 0).
    """
    executable = _absolute(find_ffmpeg(ffmpeg))
    # ffmpeg may run in a folder of its own: a path that is not absolute would change meaning
    path = Path(source).absolute()
    aligned = picture_stream is not None and any(
        detection.detector is Detector.SILENCE for detection in detections
    )
    command = detection_command(
        executable, path, detections, picture_stream=picture_stream if aligned else None
    )
    log = _DetectorLog()
    with _working_folder(aligned) as folder:
        try:
            run_ffmpeg(
                command,
                duration_s=duration_s,
                on_fraction=on_fraction,
                cancel=cancel,
                cwd=folder,
                stderr_sink=log.keep,
            )
        except FfmpegError as error:
            missing = _NO_SUCH_FILTER.search(str(error))
            if missing is None:
                raise
            raise BackendUnavailableError(
                tr(
                    "Ce « ffmpeg » ne sait pas faire cette détection : "
                    "le filtre « {name} » lui manque."
                ).format(name=missing[1])
            ) from error
        shift = 0.0
        if folder is not None:
            assert picture_stream is not None
            run_ffmpeg(
                start_command(executable, path, picture_stream),
                duration_s=duration_s,
                cancel=cancel,
                cwd=folder,
            )
            try:
                shift = _shift(_read(folder / _PASS_START), _read(folder / _ALONE_START))
            except OSError as error:
                raise _unusable(error) from error
    text = log.text()
    return [_moved(parse_log(detection, text), shift) for detection in detections]


# --------------------------------------------------------------------------- #
# Internals
# --------------------------------------------------------------------------- #
class _DetectorLog:
    """The lines of the log of ffmpeg that the detectors wrote, taken as they come.

    ``keep`` runs in the thread that reads the error output (see ``run_process``): it only tests
    and appends.
    """

    def __init__(self) -> None:
        self._lines: list[str] = []

    def keep(self, line: str) -> bool:
        """Keeps ``line`` if a detector wrote it (and says so: it is then no news of a failure)."""
        if _LOG_LINE.match(line.rstrip()) is None:
            return False
        self._lines.append(line)
        return True

    def text(self) -> str:
        return "\n".join(self._lines)


def _black_spans(lines: Sequence[str]) -> list[Interval]:
    spans = []
    for said in lines:
        found = _BLACK_SAID.match(said)
        if found is None:
            continue
        start, end = _seconds(found[1]), _seconds(found[2])
        if start is None or end is None:
            continue
        start = max(0.0, start)
        if end >= start:
            spans.append(Interval(start, end))
    return spans


def _silence_spans(lines: Sequence[str]) -> list[Interval]:
    spans: list[Interval] = []
    started: float | None = None
    for said in lines:
        if (found := _SILENCE_START_SAID.match(said)) is not None:
            start = _seconds(found[1])
            if start is not None and started is None:
                started = max(0.0, start)
        elif (found := _SILENCE_END_SAID.match(said)) is not None:
            end = _seconds(found[1])
            if end is not None and started is not None and end >= started:
                spans.append(Interval(started, end))
                started = None
    if started is not None:  # no end: lasts to the end of the file
        spans.append(Interval(started, None))
    return spans


def _cut(said: str) -> float | None:
    """The instant of a cut that ``scdet`` says, 0 at the least."""
    found = _CUT_SAID.match(said)
    time = None if found is None else _seconds(found[1])
    return None if time is None else max(0.0, time)


def _joined(spans: Sequence[Interval]) -> list[Interval]:
    """``spans`` where each one that starts within :data:`_JUNCTION_S` of the end of the one before
    it continues it (see :func:`parse_log`)."""
    joined: list[Interval] = []
    for span in spans:
        last = joined[-1] if joined else None
        if last is not None and last.end_s is not None and span.start_s <= last.end_s + _JUNCTION_S:
            end = None if span.end_s is None else max(last.end_s, span.end_s)
            joined[-1] = Interval(last.start_s, end)
        else:
            joined.append(span)
    return joined


@contextlib.contextmanager
def _working_folder(needed: bool) -> Iterator[Path | None]:
    """A temporary folder for ffmpeg to run in (and write the first packet of the picture to),
    removed afterwards; ``None`` when the pass writes no file."""
    if not needed:
        yield None
        return
    try:
        folder = tempfile.TemporaryDirectory(prefix="bdstyler-detect-", ignore_cleanup_errors=True)
    except OSError as error:
        raise _unusable(error) from error
    with folder as name:
        yield Path(name)


def _chain(detection: Detection) -> str:
    """The filters of one detection: the detector alone, after the scaler for a video one."""
    threshold, duration = _number(detection.threshold), _number(detection.min_duration_s)
    match detection.detector:
        case Detector.BLACK:
            return f"{_SCALE},blackdetect=d={duration}:pix_th={threshold}"
        case Detector.SILENCE:
            return f"silencedetect=noise={threshold}dB:d={duration}"
        case Detector.SCENES:
            return f"{_SCALE},scdet=threshold={threshold}"


def _first_packet(stream: int, report: str) -> list[str]:
    """The output that writes the first packet of video stream ``stream`` to ``report``: copied,
    so that nothing is decoded, and from the first packet, not the first key frame (what ffmpeg
    does by default), since the clock of a transport stream starts at the first packet.
    """
    copy = ["-map", f"0:{stream}", "-c:v", "copy", "-copyinkf", "-frames:v", "1"]
    return [*copy, "-f", "framecrc", report]


def _shift(in_the_pass: str, alone: str) -> float:
    """Seconds by which the clock of the pass is ahead of that of the video alone: the first
    packet of the video is later on the first by this much. 0 when either time is not known.
    """
    in_pass, on_its_own = parse_start(in_the_pass), parse_start(alone)
    if in_pass is None or on_its_own is None:
        return 0.0
    return in_pass - on_its_own


def _moved(found: Sequence[Interval], shift: float) -> list[Interval]:
    """``found`` on a clock that starts ``shift`` seconds later: what ends before 0 is gone, a
    start before 0 is 0."""
    if shift == 0:
        return list(found)
    moved = []
    for interval in found:
        end = None if interval.end_s is None else interval.end_s - shift
        if end is not None and end < 0:
            continue
        moved.append(Interval(max(0.0, interval.start_s - shift), end))
    return moved


def _number(value: float) -> str:
    """A number for a filter option: ``0.1``, ``-35``, ``1.5``, ``10`` (never a locale's comma)."""
    return format(value, "g")


def _seconds(value: str) -> float | None:
    """The time that the log spells, or ``None`` if it is not a finite number."""
    try:
        seconds = float(value)
    except ValueError:
        return None
    return seconds if math.isfinite(seconds) else None


def _absolute(executable: str) -> str:
    """``executable`` as is, unless it names a folder: ffmpeg may run in another working folder,
    where a relative path would lead somewhere else."""
    return os.path.abspath(executable) if os.path.dirname(executable) else executable


def _read(report: Path) -> str:
    """A file that ffmpeg wrote, as text; one that it did not get to write is an empty one."""
    try:
        return report.read_text(encoding="utf-8", errors="replace")
    except FileNotFoundError:
        return ""


def _unusable(error: OSError) -> BackendError:
    return BackendError(
        tr("La détection n'a pas pu utiliser son dossier temporaire : {error}").format(error=error)
    )
