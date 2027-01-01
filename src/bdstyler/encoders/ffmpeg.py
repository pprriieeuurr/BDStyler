"""Running ffmpeg while following its progress (``-progress``), with immediate cancellation.

Besides its work, ffmpeg can write a regular report (about twice a second) as blocks of
``key=value`` ending with ``progress=continue`` — or ``progress=end`` at the end.
:class:`ProgressReader` gets from it the position reached in the output (``out_time_us``)
and relates it to the expected duration; :func:`run_ffmpeg` plugs this reader into
:func:`~bdstyler.encoders.runner.run_process` (argument list, cancellation, tail of the
error output to explain a failure).

*Building* the disc-specific commands stays with their users (e.g. the Blu-ray clip of
``bdmv/bdmvkit_writer.py``); this module only builds generic commands, such as
:func:`extract_text_subtitles` (text subtitles of a video → SRT files, in one pass),
:func:`sound_length` (the length of a sound file as it decodes) and
:func:`extract_frame` (one picture of a video at an instant, as raw RGBA bytes: the preview of
the chapter editor and, since 2.2.0, the video thumbnails of the buttons, which cover the area of
their button, :attr:`FrameFit.COVER`; see :func:`frame_command` for the exact seek). The pass that
finds black pictures, silences and cuts is in :mod:`bdstyler.encoders.detection`, which runs
through :func:`run_ffmpeg`.
"""

from __future__ import annotations

import math
import re
import shutil
import time
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from enum import StrEnum
from fractions import Fraction
from pathlib import Path
from typing import Final

from bdstyler.encoders.pictures import (
    composition_filters,
    fit_filters,
    input_arguments,
    probe_picture,
)
from bdstyler.encoders.runner import (
    CaptureResult,
    ProcessTimeout,
    StderrSink,
    run_capture,
    run_process,
    timed_out,
)
from bdstyler.encoders.tools import SOUND_INPUT, TOOL_HINT
from bdstyler.i18n import tr
from bdstyler.tasks import BackendUnavailableError, CancelCheck, ToolError

__all__ = [
    "DEINTERLACE_FILTER",
    "FRAME_TIMEOUT_S",
    "PROGRESS_ARGUMENTS",
    "SEEK_MARGIN_S",
    "FfmpegError",
    "Frame",
    "FrameFit",
    "NoFrameError",
    "PictureTimes",
    "ProgressReader",
    "extract_frame",
    "extract_picture",
    "extract_text_subtitles",
    "extraction_command",
    "find_ffmpeg",
    "frame_command",
    "pgs_extraction_command",
    "picture_times",
    "run_ffmpeg",
    "sound_length",
    "sound_length_command",
    "times_command",
]

#: Global options added to each command: report on the standard output, without the usual
#: status line (written to the error output, it would drown the real messages).
PROGRESS_ARGUMENTS: Final = ("-progress", "pipe:1", "-nostats")
#: The deinterlacer of the clips of a disc and of the preview pictures alike. ``bwdif``: better
#: than ``yadif`` for a similar cost. ``send_frame``: one picture out for each picture in (with
#: ``send_field`` there would be two, 50 or 59.94 a second, which a 1080 disc cannot carry).
#: ``parity=auto``: the order of the fields that the decoded pictures say, else the top field
#: first. ``deint=all``: every picture, the caller has decided already (the default,
#: ``interlaced``, leaves alone the pictures that are not flagged as interlaced, which is
#: what a file that is wrongly flagged gives).
DEINTERLACE_FILTER: Final = "bwdif=mode=send_frame:parity=auto:deint=all"
#: The same, for the pictures that say they are interlaced only.
_FLAGGED_DEINTERLACE: Final = "bwdif=mode=send_frame:parity=auto:deint=interlaced"
#: Lines of the error output quoted in the message of a failure.
_ERROR_LINES = 6
#: Seconds decoded before the wanted instant of a frame (see :func:`frame_command`).
SEEK_MARGIN_S: Final = 5.0
#: Seconds after which the extraction of one frame is given up (a dead network share). It is the
#: time of the whole extraction, the runs repeated from further back included.
FRAME_TIMEOUT_S: Final = 30.0
#: Seconds taken off the instant in the ``select`` test of a frame (see :func:`frame_command`).
_SELECT_TOLERANCE_S: Final = 0.0005
#: A picture this close after the instant (s) is *at* it: the instants of the interface are the
#: times of pictures in whole milliseconds, and no source has pictures 2 ms apart.
_AT_THE_INSTANT_S: Final = 0.002
#: Factor of the margin when a seek missed and the picture is looked for again (see
#: :func:`extract_frame`).
_MARGIN_GROWTH: Final = 4.0
#: Lines of the error output that are kept: ``showinfo`` writes its lines early, what follows (a
#: decoder that complains, more pictures than asked, each with the lines of its side data, such as
#: captions or HDR) must not push them out.
_REPORT_LINES = 2000
#: The ``showinfo`` of the first picture that came after the skip, and that of the pictures of the
#: instant asked (see :func:`frame_command`): named, so that their lines can be told apart.
_FIRST_REPORT: Final = "showinfo@first"
_SHOWN_REPORT: Final = "showinfo@shown"
_TIME_BASE = re.compile(r"config in time_base: (\d+)/(\d+)")
_FIRST_PICTURE = re.compile(r"\bn:\s*0 pts:\s*(-?\d+) pts_time:(\S+)")
#: A picture in the lines of ``showinfo``: its timestamp.
_PICTURE_PTS = re.compile(r"^\[[^\]]*\] n:\s*\d+ pts:\s*(-?\d+) ", re.MULTILINE)
_OUT_TIME = re.compile(r"^(-)?(\d+):(\d{2}):(\d{2}(?:\.\d+)?)$")
#: The rate at which :func:`sound_length` counts the samples of a sound.
_COUNTED_RATE: Final = 48_000
#: The line of ``astats`` that gives the samples counted, one channel's worth, after the name of
#: the filter in brackets (which changes with the version of ffmpeg). A line of the metadata of
#: the file, indented, is not one.
_SAMPLE_COUNT = re.compile(r"^\[[^\]]*\] Number of samples: (\d+)\s*$")
#: The colors that ``AV_LOG_FORCE_COLOR`` puts in the lines of ffmpeg.
_COLOR = re.compile(r"\x1b\[[0-9;]*m")


class FfmpegError(ToolError):
    """ffmpeg ended with an error; the message quotes the tail of its error output."""


class NoFrameError(FfmpegError):
    """ffmpeg ended without error but wrote no picture (an instant past the end, for instance)."""


@dataclass(frozen=True, slots=True)
class PictureTimes:
    """When pictures of a video show, in seconds on the clock of :func:`frame_command` (exact:
    from their timestamps and their time base).
    """

    #: The first picture that the decoder gave after the skip ahead: the first of the video when
    #: the run started at the beginning of the file. ``None``: it gave none.
    first: Fraction | None
    #: The picture of the instant and the ones after it, as many as were asked for; fewer at the
    #: end of the video, none past it.
    shown: tuple[Fraction, ...]


class FrameFit(StrEnum):
    """How a frame is brought to the size asked."""

    #: The width is asked; the height follows the aspect of the picture (a preview).
    WIDTH = "width"
    #: Width and height are asked; the picture covers that rectangle and what overflows is
    #: cropped, centered (a thumbnail).
    COVER = "cover"


@dataclass(frozen=True, slots=True)
class Frame:
    """A picture: ``width`` x ``height`` pixels of 4 bytes (R, G, B, A), row after row."""

    width: int
    height: int
    rgba: bytes
    #: When the picture shows, in seconds, on the clock of the instant asked
    #: (:func:`extract_frame`); ``None``: not told. Two pictures of the same bytes are equal.
    time: Fraction | None = field(default=None, compare=False)

    def __post_init__(self) -> None:
        if self.width < 1 or self.height < 1 or len(self.rgba) != self.width * self.height * 4:
            raise ValueError("an RGBA picture has 4 bytes per pixel")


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
    cwd: Path | None = None,
    stderr_sink: StderrSink | None = None,
) -> None:
    """Runs ``command`` (``command[0]``: the ffmpeg executable) while following its progress.

    ``duration_s``: expected duration of the output, to which the position is related.
    :data:`PROGRESS_ARGUMENTS` is added right after the executable. Raises :class:`FfmpegError`
    if ffmpeg fails, :class:`~bdstyler.tasks.OperationCancelled` on cancellation (ffmpeg is
    then stopped); an exception raised by ``on_fraction`` stops ffmpeg in the same way.

    ``cwd`` is the folder ffmpeg runs in: a file that it writes can then be named without a
    path (nothing to escape, whatever the folder is called). A relative path in ``command`` (the
    executable included, if it has a directory) is then relative to that folder.

    ``stderr_sink`` reads the log of ffmpeg line by line (see
    :func:`~bdstyler.encoders.runner.run_process`): what the filters report at ``-v info`` level
    (the findings of ``blackdetect``) comes that way, and the lines it keeps do not crowd the
    message of a failure.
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
        cwd=cwd,
        stderr_sink=stderr_sink,
    )
    if result.returncode != 0:
        raise _failure(result.returncode, result.stderr_tail)


def find_ffmpeg(ffmpeg: str | None = None) -> str:
    """The ffmpeg executable to run: ``ffmpeg`` if one is given (it is not looked up), else the
    first one on the PATH (the folder of the preferences is at its head, see
    :func:`~bdstyler.encoders.tools.use_tools_dir`).

    Raises :class:`~bdstyler.tasks.BackendUnavailableError` if there is none.
    """
    executable = ffmpeg or shutil.which("ffmpeg")
    if executable is None:
        raise BackendUnavailableError(
            tr("« ffmpeg » est introuvable : {hint}.").format(hint=tr(TOOL_HINT))
        )
    return executable


def sound_length_command(ffmpeg: str, source: Path) -> list[str]:
    """The command that decodes the first audio track of ``source``, a sound file
    (:data:`~bdstyler.encoders.tools.SOUND_INPUT`), to nowhere, and reports its samples
    (``astats``, hence the ``info`` log level).
    """
    return [
        ffmpeg, "-hide_banner", "-nostdin", "-v", "info", *SOUND_INPUT, "-i", str(source),
        "-map", "0:a:0", "-af", f"aresample={_COUNTED_RATE},astats=measure_perchannel=none",
        "-f", "null", "-",
    ]  # fmt: skip


def sound_length(
    source: Path,
    *,
    duration_s: float,
    ffmpeg: str | None = None,
    on_fraction: Callable[[float], None] | None = None,
    cancel: CancelCheck | None = None,
) -> float:
    """The length (s) of the first audio track of the sound file ``source`` as it decodes: what
    something made of it plays. Its header can say something else by far: it is an estimate for
    a raw AAC file or an MP3 of variable rate without a Xing header, and a video file gives its
    own length for the sound in it. ``0``: it decodes to nothing. ``duration_s``: what the header
    says, for the progress.

    The samples are counted: the timestamps of some formats start late, leave gaps, or are wrong
    where the file is cut. Raises as :func:`run_ffmpeg`.
    """
    counts: list[int] = []  # one for each part of a sound whose format changes in the middle

    def count(line: str) -> bool:
        found = _SAMPLE_COUNT.match(_COLOR.sub("", line))
        if found is None:
            return False
        counts.append(int(found[1]))
        return True

    run_ffmpeg(
        sound_length_command(find_ffmpeg(ffmpeg), source),
        duration_s=duration_s,
        on_fraction=on_fraction,
        cancel=cancel,
        stderr_sink=count,
    )
    return sum(counts) / _COUNTED_RATE


def extraction_command(
    ffmpeg: str,
    source: Path,
    outputs: Mapping[int, Path],
    styled: Mapping[int, Path] | None = None,
) -> list[str]:
    """Command that writes each text subtitle stream of ``outputs`` (index → file) as SRT, and each
    one of ``styled`` (index → file) as it is, as an ASS file with its header, its styles and its
    complete ``Dialogue:`` lines: the tracks that keep the styles of their ASS or SSA stream. A
    stream may be in both (two titles that do not ask the same of it).

    A single read of the file for all the tracks: extracting means reading the whole video.
    ffmpeg itself converts ASS, WebVTT and mov_text to SRT (italics, bold, ``{\\anN}``). Without
    ``styled`` the command is what it has always been.
    """
    command = [ffmpeg, "-hide_banner", "-nostdin", "-v", "error", "-y", "-i", str(source)]
    for index, out in outputs.items():
        command += ["-map", f"0:{index}", "-c:s", "srt", "-f", "srt", str(out)]
    for index, out in (styled or {}).items():
        command += ["-map", f"0:{index}", "-c:s", "copy", "-f", "ass", str(out)]
    return command


def pgs_extraction_command(
    ffmpeg: str,
    source: Path,
    outputs: Mapping[int, Path],
    clip_streams: Iterable[int] = (),
    decoded_streams: Iterable[int] = (),
    input_options: Sequence[str] = (),
) -> list[str]:
    """Command that writes each PGS subtitle stream of ``outputs`` (index → file) as a ``.sup``
    file, its segments as they are: a single read of the file for all the tracks.

    Each file keeps the times that ffmpeg counts for the command. Without this, the ``.sup``
    muxer moves each file on its own so that its first decoding time is 0. A time before 0 is
    thus written as 2**32 ticks minus itself (a ``.sup`` has 32 bits), which
    :func:`~bdstyler.bdmv.pgs.rewrite_pgs` reads.

    ``clip_streams``: the video and the sound streams that the clip of the disc takes, copied to
    nothing by the same command. Without ``-copyts``, ffmpeg counts the times of a transport
    stream (``.ts``, ``.m2ts``) from the earliest of the streams that a command takes. The start
    of the file is that of its pictures and sounds, or of a subtitle stream that starts less than
    a second before them: ffmpeg up to 7.1 counts from before it for a subtitle track that starts
    a second or more before the picture, later versions never do; one whose start its probing did
    not find starts with the file. A command that took the subtitles alone counted them from the
    first subtitle when that one came in what is probed (the first seconds of a file of a low
    bit rate), and showed every one of them earlier by that time.

    ``decoded_streams``: the sounds of the clip that ffmpeg cannot copy, those whose sample rate
    it does not find (a sound of a transport stream that starts after what it reads to analyze
    the file). They are decoded to nothing instead, and count as in the clip.

    ``input_options``: what ffmpeg is told before the source, as for the encoding of the clip
    (:func:`~bdstyler.encoders.ffprobe.late_sound_probing`).
    """
    command = [ffmpeg, "-hide_banner", "-nostdin", "-v", "error", "-y"]
    command += [*input_options, "-i", str(source)]
    for streams, codec in ((clip_streams, ["-c", "copy"]), (decoded_streams, [])):
        taken = list(dict.fromkeys(streams))
        if taken:
            for index in taken:
                command += ["-map", f"0:{index}"]
            command += [*codec, "-f", "null", "-"]
    for index, out in outputs.items():
        command += ["-map", f"0:{index}", "-c:s", "copy", "-avoid_negative_ts", "disabled"]
        command += ["-f", "sup", str(out)]
    return command


def extract_text_subtitles(
    source: Path,
    outputs: Mapping[int, Path],
    *,
    duration_s: float,
    styled: Mapping[int, Path] | None = None,
    ffmpeg: str | None = None,
    on_fraction: Callable[[float], None] | None = None,
    cancel: CancelCheck | None = None,
) -> None:
    """Extracts the text subtitle streams of ``source`` into SRT files, and the ``styled`` ones
    into ASS files (see the command).
    """
    executable = find_ffmpeg(ffmpeg)
    if outputs or styled:
        run_ffmpeg(
            extraction_command(executable, source, outputs, styled),
            duration_s=duration_s,
            on_fraction=on_fraction,
            cancel=cancel,
        )


def frame_command(
    ffmpeg: str,
    source: Path,
    time_s: float,
    *,
    stream: int | str | None = None,
    width: int,
    height: int | None = None,
    fit: FrameFit = FrameFit.WIDTH,
    deinterlace: bool = False,
    flagged_only: bool = False,
    input_options: Sequence[str] = (),
    seek_margin_s: float = SEEK_MARGIN_S,
) -> list[str]:
    """Command that writes to the standard output the picture of ``source`` at ``time_s``, as
    raw RGBA, ``width`` pixels wide (the height follows the aspect; see :class:`FrameFit`).

    The picture is *the first one whose time is at least* ``time_s``: where a forced key frame
    lands at a chapter time, so a chapter starts on the picture shown. ``stream`` is the index
    of the video stream in the file (``None``: the first one), or a specifier of it (``"V:0"``:
    the first that is not a cover picture). ``deinterlace`` runs ``bwdif`` (one picture per frame)
    on interlaced sources; ``flagged_only``: on the pictures that say they are interlaced only.
    ``input_options`` go before the input (its formats, say).

    The exact choice is made by a ``select`` filter on the real timestamps (``-copyts
    -start_at_zero``), not by ``-ss``: measured on ffmpeg 6.1, ``-ss`` alone is exact on mkv and
    mp4 but lands 1 to 45 pictures off on MPEG-TS, and writes nothing near its end. ``-ss`` only
    skips ahead, to ``seek_margin_s`` before the instant (``0``: at the instant itself).

    That skip is exact only if it lands on a key frame, which a container without an index
    (MPEG-TS, M2TS, MPEG-PS) does not do: ffmpeg lands anywhere near it and the decoder outputs
    nothing before the next key frame, so ``select`` takes the first picture *after* that key
    frame, which is the right one only if a key frame lies in the ``seek_margin_s`` before the
    instant. The command therefore also reports (``showinfo``, hence the ``info`` log level) the
    time of the first picture that the decoder gave after the skip: when it is before the
    instant, the pictures from there to the instant were all seen and the choice is the right
    one; :func:`extract_frame` repeats the run from further back when it is not. The time of the
    picture chosen is reported too, after the ``select``.

    ``select`` compares the time of a picture, a double worked out from its timestamp and the
    time base, with the instant. When the instant is exactly the time of a picture (24000/1001
    pictures a second: every 24th one, in mp4) the double can fall one ulp below the decimal
    text and the *next* picture is chosen. The test is therefore against ``time_s`` minus half
    a millisecond: an instant within half a millisecond after a picture still gives that
    picture, and the pictures are far more than 2 ms apart, so the one before is never chosen.
    """
    if width < 2:
        raise ValueError("a picture is at least 2 pixels wide")
    _check_instant(time_s, seek_margin_s)
    if fit is FrameFit.COVER:
        if height is None or height < 1:
            raise ValueError("a cover fit needs the height")
        size = f"scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height}"
    elif height is not None:
        raise ValueError("a width fit takes no height: it follows the aspect of the picture")
    else:
        size = f"scale={width}:-2"

    filters = [_from_the_instant(time_s), _SHOWN_REPORT]
    if deinterlace:
        filters.append(_FLAGGED_DEINTERLACE if flagged_only else DEINTERLACE_FILTER)
    # the width of the display aspect (a no-op on square pixels), then the size asked
    filters += ["scale=trunc(iw*sar/2)*2:ih,setsar=1", size]
    command = _seeking_command(
        ffmpeg, source, time_s, stream, ",".join(filters), input_options, seek_margin_s
    )
    return [*command, "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgba", "-"]


def _check_instant(time_s: float, seek_margin_s: float) -> None:
    if not all(math.isfinite(seconds) and seconds >= 0 for seconds in (time_s, seek_margin_s)):
        raise ValueError("an instant and a margin are finite and not negative")


def _from_the_instant(time_s: float) -> str:
    """The filter that keeps the pictures of the instant ``time_s`` and after (see
    :func:`frame_command`).
    """
    return f"select=gte(t\\,{_time_argument(time_s - _SELECT_TOLERANCE_S)})"


def _seeking_command(
    ffmpeg: str,
    source: Path,
    time_s: float,
    stream: int | str | None,
    chain: str,
    input_options: Sequence[str],
    seek_margin_s: float,
) -> list[str]:
    """The start of a command that reads the pictures of ``source`` from ``time_s`` on: one branch
    of its graph reports the first picture that the decoder gave, the other one, ``chain``, is the
    output ``[picture]``.
    """
    graph = (
        f"[0:{'v:0' if stream is None else stream}]split=2[first][main];"
        f"[first]select=eq(n\\,0),{_FIRST_REPORT},nullsink;"
        f"[main]{chain}[picture]"
    )
    command = [ffmpeg, "-hide_banner", "-nostdin", "-v", "info", "-nostats"]
    command += ["-copyts", "-start_at_zero"]
    if time_s - seek_margin_s > 0:
        command += ["-ss", _time_argument(time_s - seek_margin_s)]
    command += [*input_options, "-i", str(source), "-filter_complex", graph]
    return [*command, "-map", "[picture]"]


def times_command(
    ffmpeg: str,
    source: Path,
    time_s: float,
    *,
    stream: int | str | None = None,
    count: int = 1,
    seek_margin_s: float = SEEK_MARGIN_S,
) -> list[str]:
    """Command that reports, without writing any picture, when the picture that
    :func:`frame_command` gives for ``time_s`` shows, and the ``count - 1`` that follow it: the
    same seek and the same ``select``, then ``showinfo`` (on the error output).
    """
    _check_instant(time_s, seek_margin_s)
    if count < 1:
        raise ValueError("at least one picture is asked for")
    chain = f"{_from_the_instant(time_s)},{_SHOWN_REPORT}"
    command = _seeking_command(ffmpeg, source, time_s, stream, chain, (), seek_margin_s)
    # nothing is kept of the pictures: what follows would only repeat the chapters of the file
    command += ["-map_metadata", "-1", "-map_chapters", "-1"]
    return [*command, "-frames:v", str(count), "-f", "null", "-"]


def extract_frame(
    source: Path,
    time_s: float,
    *,
    stream: int | str | None = None,
    width: int,
    height: int | None = None,
    fit: FrameFit = FrameFit.WIDTH,
    deinterlace: bool = False,
    flagged_only: bool = False,
    input_options: Sequence[str] = (),
    ffmpeg: str | None = None,
    timeout: float = FRAME_TIMEOUT_S,
    cancel: CancelCheck | None = None,
    seek_margin_s: float = SEEK_MARGIN_S,
) -> Frame:
    """One picture of ``source`` at ``time_s`` (see :func:`frame_command`, which takes the same
    arguments), read from ffmpeg's standard output.

    The picture is the first one at or after ``time_s`` whatever the container. When the skip
    ahead of the first run cannot be trusted (see :func:`frame_command`: a container without an
    index and key frames further apart than the margin), the run is repeated with a margin four
    times larger, up to the whole file, so a source with a key frame every 10 seconds costs a
    second run on about half of the instants rather than a wrong picture. ``timeout`` is for all
    the runs together; an instant past the last picture of a file of that kind costs those runs
    before :class:`NoFrameError`.

    Raises :class:`~bdstyler.tasks.BackendUnavailableError` if ffmpeg cannot be found,
    :class:`FfmpegError` if it fails or writes something that is not a picture of the size
    asked, :class:`NoFrameError` if there is no picture at that instant (past the end of the
    video), :class:`~bdstyler.encoders.runner.ProcessTimeout` after ``timeout`` seconds and
    :class:`~bdstyler.tasks.OperationCancelled` as soon as ``cancel`` says so (ffmpeg is then
    killed).
    """
    executable = find_ffmpeg(ffmpeg)
    result = _from_far_enough(
        lambda margin: frame_command(
            executable,
            source,
            time_s,
            stream=stream,
            width=width,
            height=height,
            fit=fit,
            deinterlace=deinterlace,
            flagged_only=flagged_only,
            input_options=input_options,
            seek_margin_s=margin,
        ),
        time_s,
        executable=executable,
        seek_margin_s=seek_margin_s,
        timeout=timeout,
        cancel=cancel,
    )
    if not result.stdout:
        raise NoFrameError(
            tr("ffmpeg n'a produit aucune image à l'instant {seconds:.3f} s.").format(
                seconds=time_s
            )
        )
    rows, extra = divmod(len(result.stdout), 4 * width)
    if extra or (height is not None and rows != height):
        raise FfmpegError(
            tr("ffmpeg a rendu une image de taille inattendue ({count} octets).").format(
                count=len(result.stdout)
            )
        )
    shown = _first_exact_time(_lines_of(result.stderr_tail, "shown"))
    return Frame(width, rows, result.stdout, shown)


def extract_picture(
    path: Path,
    *,
    canvas: tuple[int, int],
    fit: str,
    box: tuple[int, int] | None = None,
    ffmpeg: str | None = None,
    timeout: float = FRAME_TIMEOUT_S,
    cancel: CancelCheck | None = None,
) -> Frame:
    """The photo ``path`` composed in a picture of ``canvas`` pixels as ``fit`` says
    (:mod:`bdstyler.encoders.pictures`), then, with ``box``, covering a rectangle of that size,
    what overflows being cropped: the picture of a slideshow as the disc shows it.

    Raises :class:`~bdstyler.encoders.pictures.PictureError` for a photo that cannot be read,
    and, as :func:`extract_frame` does, ``BackendUnavailableError``, :class:`FfmpegError`,
    ``ProcessTimeout`` and ``OperationCancelled``.
    """
    picture = probe_picture(path)
    executable = find_ffmpeg(ffmpeg)
    filters = composition_filters(picture, *canvas, fit)
    if box is not None:
        filters += fit_filters(*box, "cover")
    command = [
        executable,
        "-hide_banner",
        "-nostdin",
        "-v",
        "error",
        *input_arguments(picture),
        "-vf",
        ",".join([*filters, "format=rgb24"]),  # flat over black: no transparency left
        "-frames:v",
        "1",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgba",
        "-",
    ]
    try:
        result = run_capture(command, timeout=timeout, cancel=cancel)
    except ProcessTimeout:
        raise timed_out(executable, timeout) from None
    if result.returncode != 0:
        raise _failure(result.returncode, result.stderr_tail)
    width, height = box or canvas
    if not result.stdout:
        raise NoFrameError(tr("ffmpeg n'a lu aucune image dans « {path} ».").format(path=path))
    if len(result.stdout) != width * height * 4:
        raise FfmpegError(
            tr("ffmpeg a rendu une image de taille inattendue ({count} octets).").format(
                count=len(result.stdout)
            )
        )
    return Frame(width, height, result.stdout)


def picture_times(
    source: Path,
    time_s: float,
    *,
    stream: int | str | None = None,
    count: int = 1,
    ffmpeg: str | None = None,
    timeout: float = FRAME_TIMEOUT_S,
    cancel: CancelCheck | None = None,
    seek_margin_s: float = SEEK_MARGIN_S,
) -> PictureTimes:
    """When the picture that :func:`extract_frame` gives for ``time_s`` shows, and the ``count - 1``
    that follow it, on the same clock, with no picture written (see :func:`times_command`): the
    skip ahead is checked and repeated from further back as there, and the errors are the same,
    but for an instant past the last picture, which gives no time at all.
    """
    executable = find_ffmpeg(ffmpeg)
    result = _from_far_enough(
        lambda margin: times_command(
            executable,
            source,
            time_s,
            stream=stream,
            count=count,
            seek_margin_s=margin,
        ),
        time_s,
        executable=executable,
        seek_margin_s=seek_margin_s,
        timeout=timeout,
        cancel=cancel,
    )
    return PictureTimes(
        first=_first_exact_time(_lines_of(result.stderr_tail, "first")),
        shown=_exact_times(_lines_of(result.stderr_tail, "shown"))[:count],
    )


def _from_far_enough(
    command_for: Callable[[float], list[str]],
    time_s: float,
    *,
    executable: str,
    seek_margin_s: float,
    timeout: float,
    cancel: CancelCheck | None,
) -> CaptureResult:
    """The run of ``command_for(margin)``, from the margin ``seek_margin_s`` and then from further
    back while the skip ahead cannot be trusted (:func:`_seek_was_sure`). ``timeout`` is for all
    the runs together.
    """
    deadline = time.monotonic() + timeout
    margin = seek_margin_s
    while True:
        command = command_for(margin)
        # never more than the whole: on a clock that has not moved, the rounding of the sum
        # and of the difference can give back a hair more than ``timeout``
        remaining = min(timeout, deadline - time.monotonic())
        if remaining <= 0:
            raise timed_out(executable, timeout)
        try:
            result = run_capture(
                command, timeout=remaining, cancel=cancel, tail_lines=_REPORT_LINES
            )
        except ProcessTimeout:
            raise timed_out(executable, timeout) from None
        if result.returncode != 0:
            raise _failure(result.returncode, result.stderr_tail)
        if _seek_was_sure(time_s, margin, _lines_of(result.stderr_tail, "first")):
            return result
        margin = max(margin * _MARGIN_GROWTH, SEEK_MARGIN_S)


def _lines_of(report: str, instance: str) -> str:
    """The lines of the ``showinfo@<instance>`` filter in ``report``. A line of the metadata of
    the file, indented, is not one of them.
    """
    prefix = f"[showinfo@{instance} @"
    return "\n".join(
        line
        for line in (_COLOR.sub("", line) for line in report.splitlines())
        if line.startswith(prefix)
    )


def _exact_times(report: str) -> tuple[Fraction, ...]:
    """The times of the pictures of the ``showinfo`` lines of ``report``, from their timestamps
    and the time base: the printed time has six digits only, a hundredth of a second after a
    quarter of an hour.
    """
    base = _TIME_BASE.search(report)
    if base is None or int(base[1]) <= 0 or int(base[2]) <= 0:
        return ()
    unit = Fraction(int(base[1]), int(base[2]))
    return tuple(int(pts) * unit for pts in _PICTURE_PTS.findall(report))


def _first_exact_time(report: str) -> Fraction | None:
    """The first of :func:`_exact_times`, or ``None``."""
    times = _exact_times(report)
    return times[0] if times else None


def _seek_was_sure(time_s: float, margin_s: float, report: str) -> bool:
    """Does the run that started ``margin_s`` before ``time_s`` give *the* picture of the
    instant, or nothing because there is none?

    Yes if it decoded from the start of the file, or if the first picture that the decoder gave
    is before the instant (the choice then saw every picture up to it) or at it. No if that
    picture comes later (the pictures between were skipped over, a key frame was missed) or if
    the report holds none (no picture at all after the skip).
    """
    if time_s - margin_s <= 0:
        return True
    first = _first_picture_time(report)
    if first is None:
        return False
    return first < time_s - _SELECT_TOLERANCE_S or first - time_s < _AT_THE_INSTANT_S


def _first_picture_time(report: str) -> float | None:
    """The time (s) of the first picture in the ``showinfo`` lines of ``report``, or ``None``."""
    line = _FIRST_PICTURE.search(report)
    if line is None:
        return None
    base = _TIME_BASE.search(report)
    if base is not None and int(base[1]) > 0 and int(base[2]) > 0:
        return int(line[1]) * int(base[1]) / int(base[2])
    try:  # no time base reported: the time as ffmpeg prints it (6 digits)
        return float(line[2])
    except ValueError:
        return None


def _failure(returncode: int, stderr_tail: str) -> FfmpegError:
    """The error that explains a failed run: its code and the end of its error output."""
    lines = stderr_tail.strip().splitlines()[-_ERROR_LINES:]
    detail = " | ".join(line.strip() for line in lines if line.strip()) or tr("aucun message")
    return FfmpegError(
        tr("ffmpeg s'est arrêté en erreur (code {returncode}) : {detail}").format(
            returncode=returncode, detail=detail
        )
    )


def _time_argument(seconds: float) -> str:
    """A time for the command line: 6 decimals at most, no trailing zeros, ``0`` for nothing."""
    return f"{max(0.0, seconds):.6f}".rstrip("0").rstrip(".") or "0"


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
