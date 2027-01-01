"""Analysis of a video file with ``ffprobe`` → :class:`~bdstyler.models.media.MediaInfo`.

Four stages, testable separately:

* :func:`probe_command` builds the command line (pure);
* :func:`parse_probe` translates ffprobe's JSON answer (pure: testable without ffprobe, on
  recorded answers) — tolerant of missing or "N/A" fields, as ffprobe produces them;
* :func:`run_probe` runs ffprobe (argument list, never a shell), with a timeout, and gives its
  answer unread; it translates its failures into :class:`ProbeError` /
  :class:`~bdstyler.tasks.BackendUnavailableError` (another reader of the answer:
  :mod:`bdstyler.encoders.sub2video`);
* :func:`probe_media` puts the two together. For a video above 40 pictures a second it runs
  ffprobe again on the times of the packets read at three places of the file
  (:func:`timing_command`, :func:`parse_timing`), to see whether the pictures really come at
  that rate. For an H.264 video of 1920×1080 that is read progressive at 25 or 29.97 pictures a
  second it runs ffprobe again on the header of the stream (:func:`header_command`,
  :func:`parse_field_coding`): a stream of progressive pictures coded as interlaced, which ffprobe
  calls progressive too, is what a Blu-ray disc carries at those rates (1080i).

What is collected: container, duration, size; the first video stream that is not a cover
image; each audio stream (codec, variant — "DTS-HD MA"… —, channels, sample rate, bitrate,
language); each subtitle stream; the file's chapters. The rotation that a phone writes in a video
is not collected: :func:`probe_rotation` asks for it, for a video that is to be copied (a copy
cannot turn pictures).

The video that plays behind a menu has a probe of its own, :func:`probe_menu_video`: its stream
and its length.
"""

from __future__ import annotations

import json
import math
import re
import shutil
import subprocess
from collections.abc import Collection, Iterable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from bdstyler.encoders.console import NO_WINDOW
from bdstyler.encoders.tools import SOUND_INPUT, TOOL_HINT, VIDEO_INPUT
from bdstyler.i18n import tr
from bdstyler.models import (
    AudioStreamInfo,
    FieldOrder,
    FrameRate,
    MediaInfo,
    ScanType,
    SourceChapter,
    SubtitleStreamInfo,
    VideoStreamInfo,
)
from bdstyler.tasks import BackendUnavailableError, ToolError

__all__ = [
    "DEEP_PROBE",
    "FileStarts",
    "MenuVideo",
    "PictureDelay",
    "ProbeError",
    "file_starts",
    "find_ffprobe",
    "has_own_clock",
    "header_command",
    "key_command",
    "key_lead_s",
    "late_sound_probing",
    "parse_delay",
    "parse_field_coding",
    "parse_key_lead",
    "parse_probe",
    "parse_rotation",
    "parse_timing",
    "probe_answer",
    "probe_command",
    "probe_delay",
    "probe_media",
    "probe_menu_video",
    "probe_rotation",
    "probe_sound",
    "run_probe",
    "timing_command",
    "truehd_cores",
]

#: ffprobe field orders that indicate an interlaced stream, with the field that comes first in
#: time: the first letter (``tt``, ``tb``: the top one; ``bb``, ``bt``: the bottom one), as
#: ``idet`` agrees on x264 and MPEG-2 streams (measured: an H.264 stream coded top field first
#: without a flag in each picture is read as ``tb``, one that carries it as ``tt``; the
#: second letter is not read).
_FIELD_ORDERS = {
    "tt": FieldOrder.TFF,
    "tb": FieldOrder.TFF,
    "bb": FieldOrder.BFF,
    "bt": FieldOrder.BFF,
}
#: The containers in which ffprobe finds the format of a stream in its packets only, listed
#: before by a table: a sound that starts after what it reads to analyze the file (5 MB, about
#: 1.5 s at the rate of a Blu-ray) has no sample rate and no number of channels.
_LATE_SOUND_CONTAINERS = frozenset({"mpegts"})
#: What ffprobe and ffmpeg are told before such a file to read more of it, up to 100 MB and to
#: 100 s of its sounds and pictures: ffmpeg stops as soon as it has every format, and keeps what
#: it has read in memory until then.
DEEP_PROBE = ("-probesize", "100M", "-analyzeduration", "100M")
#: MPEG-2 levels as ffprobe numbers them.
_MPEG2_LEVELS = {4: "High", 6: "High 1440", 8: "Main", 10: "Low"}
#: ``DURATION`` tag of Matroska streams: ``HH:MM:SS.nnnnnnnnn``.
_TAG_DURATION = re.compile(r"^(\d+):(\d{2}):(\d{2}(?:\.\d+)?)$")
#: A progressive video at this many pictures a second or more is the only one for which the
#: plan chooses pictures by their count (twice the rate of the slowest disc is 47.95): the times
#: of its packets are read, because a file can claim a rate that its pictures do not have (a
#: Matroska stream says the one it was made for, whatever the times of its pictures).
_TIMED_FROM = 40.0
#: How many packets of the video are read at each place (4 seconds at 60 a second).
_TIMED_PACKETS = 240
#: How many packets of the video are read to find its first key one: 20 s at 25 a second, more
#: than any group of pictures of a broadcast.
_KEYED_PACKETS = 500
#: Where they are read, as shares of the duration of the file: its start and two other places,
#: because a variable-rate video can begin at the grid of its times (a screen recording starts
#: with a burst of activity) and slow down later, which its first packets cannot tell.
_TIMED_PLACES = (0.0, 1 / 3, 2 / 3)
#: Seconds one place may take: a seek in a file without an index can be slow, and a measure is
#: only a help (the analysis does not fail for it).
_TIMED_SECONDS = 10.0
#: Fewer times than this say nothing of a rate.
_MIN_TIMES = 30
#: The packets come in decoding order, so those that follow in time a picture still to be decoded
#: leave holes just below the last time: a stream never reorders more than 16 pictures (the
#: deepest an H.264 or HEVC stream can ask for), so the holes are among the last 16 times.
_REORDER = 16
#: The latest chapter kept: ``99:59:59.999``, the last instant that a timecode of BDStyler names
#: (``core.chapters.MAX_TIMECODE_MS``). A damaged file can give a chapter at any instant (the
#: largest 64-bit number of microseconds, for one), and no video is that long.
_MAX_CHAPTER_MS = 100 * 3_600_000 - 1
#: From it on, a number of the answer is no quantity: a duration that long, in milliseconds, is
#: more than the largest integer that a project file holds (2**53, ``models.serialization``), and
#: the project saved with it could not be opened again. About 285,000 years, or 8 TiB.
_QUANTITY_LIMIT = 2**53 // 1000
#: Seconds that counting the packets of a video may take, when it says no length: the whole file
#: is read (:func:`probe_menu_video`).
_COUNT_SECONDS = 600.0
#: A line of the hex dump of ffprobe's ``-show_data``: an offset, then up to 16 bytes in groups of
#: two in the columns 10 to 49, then their characters.
_DUMP_LINE = re.compile(r"^[0-9a-f]{8}: [0-9a-f]")


class ProbeError(ToolError):
    """ffprobe could not analyze the file (missing, unreadable, unexpected answer)."""


@dataclass(frozen=True, slots=True)
class MenuVideo:
    """The video that plays behind a menu (:func:`probe_menu_video`)."""

    #: Index in the file of its video stream: the first that is not a cover picture.
    stream: int
    #: Length of that stream in seconds, more than 0: not that of the file, a sound track of
    #: which may be longer.
    duration_s: float


def probe_command(
    path: Path,
    ffprobe: str = "ffprobe",
    *,
    sound: bool = False,
    video: bool = False,
    deep: bool = False,
) -> list[str]:
    """Analysis command line: everything as JSON, without decoding anything. ``sound``: the file
    is the music of a menu, read in the formats of :data:`~bdstyler.encoders.tools.SOUND_FORMATS`
    only; ``video``: it is the video behind a menu, read in those of
    :data:`~bdstyler.encoders.tools.VIDEO_FORMATS` only; ``deep``: more of the file is read
    (:data:`DEEP_PROBE`).
    """
    return [
        ffprobe, "-v", "error", "-print_format", "json",
        "-show_format", "-show_streams", "-show_chapters",
        *(DEEP_PROBE if deep else ()),
        *(SOUND_INPUT if sound else ()), *(VIDEO_INPUT if video else ()), str(path),
    ]  # fmt: skip


def find_ffprobe(ffprobe: str | None = None) -> str:
    """The ffprobe executable to run: ``ffprobe`` if one is given (it is not looked up), else the
    first one on the PATH.

    Raises :class:`~bdstyler.tasks.BackendUnavailableError` if there is none.
    """
    executable = ffprobe or shutil.which("ffprobe")
    if executable is None:
        raise BackendUnavailableError(
            tr("« ffprobe » est introuvable : {hint}.").format(hint=tr(TOOL_HINT))
        )
    return executable


def sounds_of_unknown_rate(path: Path, *, ffprobe: str | None = None) -> frozenset[int]:
    """The sound streams of ``path`` whose sample rate ffprobe does not find: in a transport
    stream, those whose first packet comes after what it reads to analyze the file. ffmpeg
    cannot copy such a stream, even to nothing.
    """
    try:
        answer = json.loads(run_probe(path, ffprobe=ffprobe))
    except (ValueError, RecursionError) as exc:  # not JSON, or numbers and nesting without end
        raise ProbeError(
            tr("Réponse de ffprobe illisible pour « {name} ».").format(name=path.name)
        ) from exc
    streams = answer.get("streams", [])
    return frozenset(
        int(stream["index"])
        for stream in streams
        if _has_no_rate(stream) and not _empty_core(stream, streams)
    )


def late_sound_probing(path: Path, *, ffprobe: str | None = None) -> tuple[str, ...]:
    """What ffmpeg is told before ``-i path`` for it to find every sound of the file:
    :data:`DEEP_PROBE` if a first analysis leaves one without a sample rate
    (:func:`sounds_of_unknown_rate`), else nothing. An analysis that fails says nothing: what
    reads the file then says why.
    """
    try:
        return DEEP_PROBE if sounds_of_unknown_rate(path, ffprobe=ffprobe) else ()
    except ToolError:
        return ()


def probe_answer(
    path: Path, *, ffprobe: str | None = None, timeout: float = 60.0
) -> Mapping[str, Any]:
    """ffprobe's answer about ``path``, read, as the encoding of the disc sees the file. For a
    transport stream with a sound that a first analysis leaves without a sample rate, a deeper
    one (:data:`DEEP_PROBE`, which ffmpeg is then given too, :func:`late_sound_probing`) says
    where the file and its streams start, and what that sound is, where it finds it; the rest is
    what the first one says (ffprobe takes the channels of an AC-3 from the last frame that it
    reads, so that a deeper analysis can say other channels of a sound that changes). A deeper
    analysis that fails leaves the first answer.

    Raises as :func:`run_probe`, and :class:`ProbeError` for an answer that it cannot read.
    """
    payload = _answer(run_probe(path, ffprobe=ffprobe, timeout=timeout), path)
    names = set((_text(_mapping(payload.get("format")).get("format_name")) or "").split(","))
    streams = payload.get("streams") or []
    if not names & _LATE_SOUND_CONTAINERS or not any(
        _has_no_rate(stream) and not _empty_core(stream, streams) for stream in streams
    ):
        return payload
    try:
        deep = _answer(run_probe(path, ffprobe=ffprobe, timeout=timeout, deep=True), path)
    except ProbeError:
        return payload
    return _with_deeper(payload, deep)


def _with_deeper(first: Mapping[str, Any], deep: Mapping[str, Any]) -> Mapping[str, Any]:
    """The answer ``first`` with what :func:`probe_answer` takes from the deeper one, ``deep``."""

    def starts(answer: Any) -> dict[str, Any]:
        return {key: answer[key] for key in ("start_pts", "start_time") if key in answer}

    found = {
        (stream.get("index"), stream.get("id")): stream
        for stream in deep.get("streams") or []
        if isinstance(stream, Mapping)
    }
    streams = []
    for stream in first.get("streams") or []:
        if isinstance(stream, Mapping):
            other = found.get((stream.get("index"), stream.get("id")))
            if other is not None:
                late = _has_no_rate(stream) and not _has_no_rate(other)
                stream = other if late else {**stream, **starts(other)}
        streams.append(stream)
    fmt = {**_mapping(first.get("format")), **starts(_mapping(deep.get("format")))}
    return {**first, "format": fmt, "streams": streams}


def _has_no_rate(stream: Any) -> bool:
    return (
        isinstance(stream, Mapping)
        and stream.get("codec_type") == "audio"
        and not _int(stream.get("sample_rate"))
    )


def run_probe(
    path: Path,
    *,
    ffprobe: str | None = None,
    timeout: float = 60.0,
    sound: bool = False,
    video: bool = False,
    deep: bool = False,
) -> str:
    """Runs ffprobe on ``path`` and returns its JSON answer (:func:`probe_command`), unread;
    ``ffprobe``: executable to use (by default, the one on the ``PATH``).

    Raises :class:`ProbeError` (the file is missing, ffprobe did not answer in time or could not
    read it) or :class:`~bdstyler.tasks.BackendUnavailableError` (no ffprobe).
    """
    executable = find_ffprobe(ffprobe)
    if not path.is_file():
        raise ProbeError(tr("Fichier introuvable : {path}").format(path=path))
    try:
        done = subprocess.run(
            probe_command(path, executable, sound=sound, video=video, deep=deep),
            capture_output=True,
            encoding="utf-8",  # the JSON answer is UTF-8, whatever the system language
            errors="replace",
            timeout=timeout,
            check=False,
            creationflags=NO_WINDOW,
        )
    except subprocess.TimeoutExpired as exc:
        raise ProbeError(
            tr("ffprobe n'a pas répondu en {timeout:g} s pour « {name} ».").format(
                timeout=timeout, name=path.name
            )
        ) from exc
    except OSError as exc:
        raise BackendUnavailableError(
            tr("Impossible de lancer ffprobe : {error}").format(error=exc)
        ) from exc
    if done.returncode != 0:
        if sound and "Format not on whitelist" in done.stderr:
            raise ProbeError(
                tr(
                    "« {name} » n'est pas un son que BDStyler puisse lire pour un menu : "
                    "convertissez-le en FLAC ou en MP3."
                ).format(name=path.name)
            )
        if video and "Format not on whitelist" in done.stderr:
            raise ProbeError(
                tr(
                    "« {name} » n'est pas une vidéo que BDStyler puisse lire pour un menu : "
                    "convertissez-la en MP4 ou en MKV."
                ).format(name=path.name)
            )
        lines = done.stderr.strip().splitlines()
        detail = (
            lines[-1]
            if lines
            else tr("code de retour {returncode}").format(returncode=done.returncode)
        )
        raise ProbeError(
            tr("ffprobe n'a pas pu lire « {name} » : {detail}").format(
                name=path.name, detail=detail
            )
        )
    return done.stdout


def probe_rotation(
    path: Path, stream: int, *, ffprobe: str | None = None, timeout: float = 60.0
) -> int:
    """The rotation, in degrees, that ``path`` asks its players to give the video stream
    ``stream`` (its index in the file): what a phone writes in a video that it records upright or
    upside down. FFmpeg turns the pictures when it encodes them; a copy takes them as they are.

    Raises as :func:`run_probe`, and :class:`ProbeError` for an answer that it cannot read.
    """
    return parse_rotation(run_probe(path, ffprobe=ffprobe, timeout=timeout), stream, path)


def probe_sound(path: Path, *, ffprobe: str | None = None, timeout: float = 60.0) -> MediaInfo:
    """:func:`probe_media` of the music of a menu: a file that only looks like a sound, such as a
    playlist or a manifest of streaming, is refused (:class:`ProbeError`) instead of being
    followed.
    """
    return probe_media(path, ffprobe=ffprobe, timeout=timeout, sound=True)


def probe_media(
    path: Path, *, ffprobe: str | None = None, timeout: float = 60.0, sound: bool = False
) -> MediaInfo:
    """Analyzes ``path``; ``ffprobe``: executable to use (by default, the one on the ``PATH``).
    ``sound``: as :func:`probe_sound`, without the timing of the pictures. A sound of a transport
    stream that starts late is analyzed with more of the file (:data:`DEEP_PROBE`).
    """
    executable = find_ffprobe(ffprobe)
    if sound:
        answer: str | Mapping[str, Any] = run_probe(
            path, ffprobe=executable, timeout=timeout, sound=True
        )
    else:
        answer = probe_answer(path, ffprobe=executable, timeout=timeout)
    info = parse_probe(answer, path)
    video = info.video
    if not sound and video is not None and video.may_be_psf:
        video.interlaced_coding = _read_field_coding(executable, path, video.index, timeout)
    if not sound and video is not None and _is_timed(video):
        length = info.duration_ms or video.duration_ms  # 0: the format says nothing
        measured = _measure_timing(
            executable, path, video.index, None if length is None else length / 1000, timeout
        )
        if measured is not None:
            known = video.average_frame_rate
            # the lower of the two: the file can say the rate it was made for, the packets
            # cannot hide that the pictures come less often
            video.average_frame_rate = (
                measured if known is None else min(known, measured, key=lambda rate: rate.value)
            )
    return info


def probe_menu_video(path: Path, *, ffprobe: str | None = None, timeout: float = 60.0) -> MenuVideo:
    """The video of ``path``, chosen to play behind a menu (since 2.8.0), read in the formats of
    videos only (:data:`~bdstyler.encoders.tools.VIDEO_FORMATS`).

    Its length is that of the video stream (its ``duration``, or the ``DURATION`` tag of
    Matroska); else its packets counted, at its frame rate, which reads the whole file; else that
    of the file.

    Raises as :func:`run_probe`, and :class:`ProbeError` for a file without a video, or whose
    length cannot be told.
    """
    executable = find_ffprobe(ffprobe)
    answer = _answer(run_probe(path, ffprobe=executable, timeout=timeout, video=True), path)
    video = next(
        (
            entry
            for entry in answer.get("streams") or []
            if isinstance(entry, Mapping)
            and entry.get("codec_type") == "video"
            and not _flag(entry, "attached_pic")
        ),
        None,
    )
    if video is None:
        raise ProbeError(tr("« {name} » ne contient aucune image vidéo.").format(name=path.name))
    stream = _int(video.get("index")) or 0
    milliseconds = _stream_duration_ms(video)
    seconds = None if milliseconds is None else milliseconds / 1000
    if seconds is None:
        seconds = _counted_seconds(executable, path, stream)
    if seconds is None:
        seconds = _float(_mapping(answer.get("format")).get("duration"))
    if seconds is None or seconds <= 0:
        raise ProbeError(tr("Durée de la vidéo « {name} » inconnue.").format(name=path.name))
    return MenuVideo(stream, seconds)


def _counted_seconds(executable: str, path: Path, stream: int) -> float | None:
    """The length of the video stream ``stream`` of ``path`` from its packets, counted one by one,
    at its frame rate; ``None``: it cannot be told so.
    """
    command = [
        executable, "-v", "error", "-print_format", "json", "-select_streams", str(stream),
        "-count_packets", "-show_entries", "stream=nb_read_packets,avg_frame_rate,r_frame_rate",
        *VIDEO_INPUT, str(path),
    ]  # fmt: skip
    try:
        done = subprocess.run(
            command,
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            timeout=_COUNT_SECONDS,
            check=False,
            creationflags=NO_WINDOW,
        )
    except (subprocess.TimeoutExpired, OSError):
        return None
    if done.returncode != 0:
        return None
    entries = _answer(done.stdout, path).get("streams") or []
    entry = _mapping(entries[0]) if entries else {}
    packets = _int(entry.get("nb_read_packets"))
    rate = _rate(_text(entry.get("avg_frame_rate"))) or _rate(_text(entry.get("r_frame_rate")))
    return packets / rate.value if packets and rate is not None else None


def timing_command(
    path: Path, stream: int, ffprobe: str = "ffprobe", start: float = 0.0
) -> list[str]:
    """The command that prints the presentation time of the first packets of stream ``stream``
    (its index in the file) from ``start`` seconds (the keyframe before that time), one a line,
    without decoding anything.
    """
    first = f"{start:.3f}" if start > 0 else ""
    return [
        ffprobe, "-v", "error", "-select_streams", str(stream),
        "-read_intervals", f"{first}%+#{_TIMED_PACKETS}",
        "-show_entries", "packet=pts_time",
        "-of", "default=noprint_wrappers=1:nokey=1", str(path),
    ]  # fmt: skip


def parse_timing(text: str) -> FrameRate | None:
    """The pictures a second that the times in ``text`` (:func:`timing_command`'s answer) make,
    from the first to the last (they are sorted: the packets come in decoding order, and the last
    ones are left out, see ``_REORDER``); ``None`` when there are too few to say, or they do not
    advance.
    """
    times: list[float] = []
    for line in text.splitlines():
        try:
            time = float(line.strip())
        except ValueError:  # "N/A", empty
            continue
        if math.isfinite(time):
            times.append(time)
    if len(times) < _MIN_TIMES:
        return None
    times.sort()
    kept = times[: max(_MIN_TIMES, len(times) - _REORDER)]
    span = kept[-1] - kept[0]
    if span <= 0:
        return None
    rate = (len(kept) - 1) / span
    try:
        return FrameRate(round(rate * 1000), 1000).snapped()
    except ValueError:  # fewer than 0.0005 pictures a second
        return None


def _is_timed(video: VideoStreamInfo) -> bool:
    """Whether the times of the packets of ``video`` are worth reading (see ``_TIMED_FROM``)."""
    return (
        video.scan_type is ScanType.PROGRESSIVE
        and video.frame_rate is not None
        and video.frame_rate.value >= _TIMED_FROM
    )


def _measure_timing(
    executable: str, path: Path, stream: int, seconds: float | None, timeout: float
) -> FrameRate | None:
    """The rate that the packets of ``stream`` make, on average over the places where they are
    read (``seconds``: the duration of the file, unknown: only its start is read); ``None``: it
    could not be measured (the analysis does not fail for that: the rate is then only what the
    file says). A place that cannot be read is left out.
    """
    starts = [0.0]
    if seconds is not None and 0 < seconds < math.inf:
        starts = [share * seconds for share in _TIMED_PLACES]
    rates: list[float] = []
    for start in starts:
        try:
            done = subprocess.run(
                timing_command(path, stream, executable, start),
                capture_output=True,
                encoding="utf-8",
                errors="replace",
                timeout=min(timeout, _TIMED_SECONDS),
                check=False,
                creationflags=NO_WINDOW,
            )
        except (subprocess.TimeoutExpired, OSError):
            break  # the next place would be as slow
        found = parse_timing(done.stdout) if done.returncode == 0 else None
        if found is not None:
            rates.append(found.value)
    if not rates:
        return None
    try:
        return FrameRate(round(sum(rates) / len(rates) * 1000), 1000).snapped()
    except ValueError:  # fewer than 0.0005 pictures a second
        return None


def key_command(path: Path, stream: int, ffprobe: str = "ffprobe") -> list[str]:
    """The command that prints the start of stream ``stream`` (its index in the file), and the
    time and the flags of its first packets, one a line, without decoding anything.
    """
    return [
        ffprobe, "-v", "error", "-select_streams", str(stream),
        "-read_intervals", f"%+#{_KEYED_PACKETS}",
        "-show_entries", "stream=start_time:packet=pts_time,flags",
        "-of", "compact=p=0", str(path),
    ]  # fmt: skip


def parse_key_lead(text: str) -> float | None:
    """How long after the start of its stream (s) the first key packet of ``text``
    (:func:`key_command`'s answer) comes; ``None`` when it has no key packet, or does not say one
    of the two times.
    """
    start, key, keyed = None, None, False
    for line in text.splitlines():  # the packets come before the streams
        fields = dict(part.partition("=")[::2] for part in line.split("|"))
        if "start_time" in fields:
            start = _float(fields["start_time"])
        elif not keyed and fields.get("flags", "").startswith("K"):
            key, keyed = _float(fields.get("pts_time")), True
    return None if start is None or key is None else max(0.0, key - start)


def key_lead_s(path: Path, stream: int, *, ffprobe: str | None = None) -> float | None:
    """How long after its start (s) stream ``stream`` of ``path`` has its first key packet: what
    a copy of it leaves out, ffmpeg copying from there. ``None``: no key packet among its first
    ones, or ffprobe could not say.
    """
    try:
        done = subprocess.run(
            key_command(path, stream, find_ffprobe(ffprobe)),
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            timeout=_TIMED_SECONDS,
            check=False,
            creationflags=NO_WINDOW,
        )
    except (subprocess.TimeoutExpired, OSError):
        return None
    return parse_key_lead(done.stdout) if done.returncode == 0 else None


def header_command(path: Path, stream: int, ffprobe: str = "ffprobe") -> list[str]:
    """The command that prints, as a hex dump in JSON, the header of the codec of stream
    ``stream`` (its index in the file): for H.264, its parameter sets, as a transport stream
    carries them (annex B) or as MP4 and Matroska keep them (the ``avcC`` record).
    """
    return [
        ffprobe, "-v", "error", "-select_streams", str(stream),
        "-show_entries", "stream=extradata", "-show_data",
        "-print_format", "json", str(path),
    ]  # fmt: skip


def parse_field_coding(data: str | Mapping[str, Any], path: Path) -> bool | None:
    """From ffprobe's answer to :func:`header_command`: whether the H.264 stream is coded with
    fields (``frame_mbs_only_flag`` 0 in its first sequence parameter set); ``None``: the answer
    holds no parameter set that can be read. :class:`ProbeError` for an answer that is not one.
    """
    # the reader of H.264 streams of the disc writer; imported late, as its package imports the
    # plan and the writer, which import this module
    from bdstyler.bdmv.h264 import H264Error, parse_sps

    for stream in _answer(data, path).get("streams") or []:
        dump = stream.get("extradata") if isinstance(stream, Mapping) else None
        if isinstance(dump, str):
            try:
                nal = _sps_of(_dumped_bytes(dump))
                return None if nal is None else not parse_sps(nal).frame_mbs_only
            except (H264Error, ValueError):  # ValueError: a dump that is not one
                return None
    return None


def _read_field_coding(executable: str, path: Path, stream: int, timeout: float) -> bool | None:
    """:func:`parse_field_coding` of stream ``stream`` of ``path``; ``None`` if ffprobe cannot
    give it (the analysis does not fail for that: the video is then taken as its pictures are).
    """
    try:
        done = subprocess.run(
            header_command(path, stream, executable),
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
            creationflags=NO_WINDOW,
        )
    except (subprocess.TimeoutExpired, OSError):
        return None
    if done.returncode != 0:
        return None
    try:
        return parse_field_coding(done.stdout, path)
    except ProbeError:
        return None


def _dumped_bytes(dump: str) -> bytes:
    """The bytes that the hex dump ``dump`` of ffprobe writes (``_DUMP_LINE``)."""
    lines = (line for line in dump.splitlines() if _DUMP_LINE.match(line))
    return b"".join(bytes.fromhex(line[10:50]) for line in lines)


def _sps_of(header: bytes) -> bytes | None:
    """The first sequence parameter set of the header of an H.264 stream (its header byte
    included): annex B (ISO/IEC 14496-10) or the ``avcC`` record (ISO/IEC 14496-15), whose first
    byte is its version, 1; ``None``: it has none.
    """
    from bdstyler.bdmv.h264 import NalType, nal_units  # late, as in parse_field_coding

    if header[:1] == b"\x01":
        # version, profile, compatibility, level, length size, then the number of the SPS (in
        # its five low bits) and each one after its length on two bytes
        if len(header) < 8 or not header[5] & 0x1F:
            return None
        length = int.from_bytes(header[6:8], "big")
        nal = header[8 : 8 + length]
        return nal if len(nal) == length else None
    units = (header[start:end] for start, end in nal_units(header))
    return next((unit for unit in units if unit[0] & 0x1F == NalType.SPS), None)


def _answer(data: str | Mapping[str, Any], path: Path) -> Mapping[str, Any]:
    """ffprobe's JSON answer about ``path``, read; :class:`ProbeError` if it is not one."""
    if isinstance(data, str):
        try:
            payload: Any = json.loads(data)
        except (ValueError, RecursionError) as exc:  # not JSON, or numbers and nesting without end
            raise ProbeError(
                tr("Réponse de ffprobe illisible pour « {name} ».").format(name=path.name)
            ) from exc
    else:
        payload = data
    if not isinstance(payload, Mapping):
        raise ProbeError(
            tr("Réponse de ffprobe inattendue pour « {name} ».").format(name=path.name)
        )
    return payload


def parse_rotation(data: str | Mapping[str, Any], stream: int, path: Path) -> int:
    """The rotation that ffprobe's answer (:func:`run_probe`) gives stream ``stream``, from -180
    to 179 degrees, 0 when it gives none: the display matrix among its side data, as FFmpeg 5
    and later print it, else the ``rotate`` tag that older versions wrote.
    """
    found = next(
        (
            entry
            for entry in _answer(data, path).get("streams") or []
            if isinstance(entry, Mapping) and _int(entry.get("index")) == stream
        ),
        None,
    )
    if found is None:
        return 0
    given = [
        _float(entry.get("rotation"))
        for entry in found.get("side_data_list") or []
        if isinstance(entry, Mapping)
    ]
    given.append(_float(_tags(found).get("rotate")))
    degrees = next((value for value in given if value is not None), 0.0)
    return (round(degrees) + 180) % 360 - 180


@dataclass(frozen=True, slots=True)
class PictureDelay:
    """How late the picture of a source is in a clip that ffmpeg makes from it, in seconds; all
    are counted from the start of the clip, which is that of the first stream it takes.
    """

    #: When the first picture comes: what a sound that starts before it is ahead by.
    picture_s: float = 0.0
    #: Where the time 0 of the chapter editor (preview, detection) lies: with the first picture
    #: for a transport or program stream, whose clock ffmpeg starts at the first stream that a
    #: command takes (the preview takes the picture alone), at the start of the clip otherwise.
    editor_s: float = 0.0
    #: Where the picture ends; ``None``: the file does not say.
    end_s: float | None = None

    def pictures(self, rate: float) -> int:
        """The whole pictures of a disc at ``rate`` that the delay lasts, a half counted as one,
        as ffmpeg counts them. From whole microseconds, as ffprobe gives the times: summed in
        floating point, half a picture can come out a hair short.
        """
        return math.floor(round(self.picture_s * 1_000_000) * rate / 1_000_000 + 0.5)

    def held(self, rate: float, *, built: bool = False) -> int:
        """The pictures of a disc at ``rate`` for which its clip holds the first picture until it
        comes. ``built``: the fields are built from a source at twice the rate, fitted at twice the
        rate of the disc and then woven two by two, so half as many, rounded up.
        """
        return (self.pictures(2 * rate) + 1) // 2 if built else self.pictures(rate)

    def tail_s(self, duration_s: float, rate: float, *, built: bool = False) -> float:
        """What the clip made of this source lasts after ``duration_s``, the length that was read of
        its video: the time by which its picture comes late, so that its end is not cut — never more
        than the delay, the rest being what the plan read. 0 when the clip holds no picture ahead
        (:meth:`held`), or when the file does not say where its picture ends.
        """
        if not self.held(rate, built=built) or self.end_s is None:
            return 0.0
        return min(max(self.end_s - duration_s, 0.0), self.picture_s)

    def video_end_s(
        self, duration_s: float | None, rate: float, *, built: bool = False
    ) -> float | None:
        """Where the video of the clip made of this source ends, on the clock of the clip:
        ``duration_s``, the length that was read of its video, and what the clip lasts after it
        (:meth:`tail_s`); ``None`` when no length was read. What draws over the video (the
        subtitles) is cut there.
        """
        if duration_s is None:
            return None
        return duration_s + self.tail_s(duration_s, rate, built=built)


#: The containers whose clock ffmpeg starts at the streams that a command takes
#: (``AVFMT_TS_DISCONT``), not at the start that the file declares.
_OWN_CLOCK = frozenset({"mpegts", "mpeg", "ogg"})


def has_own_clock(container: str | None) -> bool:
    """Does ffmpeg count the times of a file of ``container`` (the format that ffprobe names) from
    the earliest of the streams that a command reads, rather than from the start that the file
    declares (a transport or program stream)?
    """
    return bool(set((container or "").split(",")) & _OWN_CLOCK)


@dataclass(frozen=True, slots=True)
class FileStarts:
    """When a file and its streams start, in seconds on the clock of the file, as ffmpeg reads
    them (:func:`probe_answer`)."""

    #: Where the file starts: the earliest of its pictures and sounds, or of a subtitle stream
    #: that starts less than a second before them (one that starts sooner is left aside).
    #: ``None``: not said.
    file_s: float | None = None
    #: Where each stream starts (index → time). One that the analysis did not reach starts with
    #: the file; one whose start is not said is left out.
    streams: Mapping[int, float] = field(default_factory=dict)

    def zero_s(self, read: Iterable[int]) -> float | None:
        """The time of the file that ffmpeg counts as 0 in a command that reads the streams
        ``read`` of a transport or program stream (:func:`has_own_clock`): the earliest of their
        starts, but never before that of the file. ``None``: not said. ffmpeg up to 7.1 does count
        from before the file for a stream that starts before it, which only the subtitles do: what
        reads them asks the ``.sup`` that it wrote.
        """
        found = [self.streams[index] for index in read if index in self.streams]
        if not found:
            return self.file_s
        first = min(found)
        return first if self.file_s is None else max(first, self.file_s)


def file_starts(path: Path, *, ffprobe: str | None = None, timeout: float = 60.0) -> FileStarts:
    """When ``path`` and each of its streams start, as ffmpeg sees them (:func:`probe_answer`).

    Raises as :func:`probe_answer`.
    """
    payload = probe_answer(path, ffprobe=ffprobe, timeout=timeout)
    streams: dict[int, float] = {}
    for stream in payload.get("streams") or []:
        if not isinstance(stream, Mapping):
            continue
        index, start = _int(stream.get("index")), _float(stream.get("start_time"))
        if index is not None and start is not None:
            streams[index] = start
    return FileStarts(_float(_mapping(payload.get("format")).get("start_time")), streams)


def probe_delay(
    path: Path,
    audio_streams: Collection[int] = (),
    *,
    ffprobe: str | None = None,
    timeout: float = 60.0,
) -> PictureDelay:
    """:func:`parse_delay` of what ffprobe says of ``path`` (:func:`probe_answer`)."""
    return parse_delay(probe_answer(path, ffprobe=ffprobe, timeout=timeout), path, audio_streams)


def parse_delay(
    data: str | Mapping[str, Any], path: Path, audio_streams: Collection[int] = ()
) -> PictureDelay:
    """ffprobe's JSON answer → :class:`PictureDelay` of a clip that takes the video and the
    sound streams ``audio_streams``; no delay when the file does not say where they start.
    """
    payload = _answer(data, path)
    fmt = _mapping(payload.get("format"))
    streams = [s for s in payload.get("streams") or [] if isinstance(s, Mapping)]
    video = next(
        (s for s in streams if s.get("codec_type") == "video" and not _flag(s, "attached_pic")),
        None,
    )
    picture = _float(video.get("start_time")) if video is not None else None
    if video is None or picture is None:
        return PictureDelay()
    own_clock = has_own_clock(_text(fmt.get("format_name")))
    declared = _float(fmt.get("start_time"))
    if own_clock:
        sounds = [
            _float(s.get("start_time")) for s in streams if _int(s.get("index")) in audio_streams
        ]
        start = min([picture, *(s for s in sounds if s is not None)])
    else:
        start = picture if declared is None else declared
    late = max(0.0, picture - start)
    return PictureDelay(
        picture_s=late,
        editor_s=late if own_clock else 0.0,
        end_s=_picture_end(fmt, video, picture, start, declared),
    )


def _picture_end(
    fmt: Mapping[str, Any],
    video: Mapping[str, Any],
    picture: float,
    start: float,
    declared: float | None,
) -> float | None:
    """Where the picture ends, counted from ``start``. The ``duration`` of a stream is its
    length, from its first picture. The ``DURATION`` tag of Matroska is, as ffmpeg writes it,
    the time at which the stream ends; as mkvmerge writes it (with its statistics tags), its
    length. ffmpeg copies those tags into a file whose ``DURATION`` it writes itself, so a file
    that it wrote (its ``encoder`` starts with ``Lavf``) is read as its own; and the end is
    never past the one that the file declares.
    """
    length = _float(video.get("duration"))
    if length is not None and length > 0:
        return picture + length - start
    milliseconds = _stream_duration_ms(video)
    if milliseconds is None:
        return None
    seconds = milliseconds / 1000
    by_ffmpeg = _tags(fmt).get("encoder", "").startswith("Lavf")
    if by_ffmpeg or not any(key.startswith("_statistics") for key in _tags(video)):
        return seconds - start
    end = picture + seconds - start
    whole = _float(fmt.get("duration"))
    return end if whole is None else min(end, (declared or 0.0) + whole - start)


def parse_probe(data: str | Mapping[str, Any], path: Path) -> MediaInfo:
    """JSON answer of ``ffprobe -show_format -show_streams -show_chapters`` → ``MediaInfo``."""
    payload = _answer(data, path)
    fmt = _mapping(payload.get("format"))
    streams = [s for s in payload.get("streams") or [] if isinstance(s, Mapping)]
    video = next(
        (s for s in streams if s.get("codec_type") == "video" and not _flag(s, "attached_pic")),
        None,
    )
    return MediaInfo(
        path=path,
        container=_text(fmt.get("format_name")),
        duration_ms=_duration_ms(fmt, video),
        size_bytes=_int(fmt.get("size")),
        video=_video(video, fmt) if video is not None else None,
        audio=[
            _audio(s)
            for s in streams
            if s.get("codec_type") == "audio" and not _empty_core(s, streams)
        ],
        subtitles=[_subtitle(s) for s in streams if s.get("codec_type") == "subtitle"],
        chapters=_chapters(payload.get("chapters")),
    )


def _truehd_pids(streams: Iterable[Any]) -> dict[Any, int]:
    """By PID (``id``), the index of each TrueHD stream of a transport stream."""
    return {
        stream["id"]: _int(stream.get("index")) or 0
        for stream in streams
        if isinstance(stream, Mapping)
        and stream.get("codec_name") == "truehd"
        and stream.get("id") is not None
    }


def _empty_core(stream: Mapping[str, Any], streams: Iterable[Any]) -> bool:
    """Whether ``stream`` is the AC-3 core that ffmpeg announces on the PID of every TrueHD of a
    Blu-ray stream, and that holds nothing: a TrueHD without a core. Taken for a sound, it would be
    one of 2 channels at 48 kHz that plays nothing.
    """
    return (
        stream.get("codec_name") == "ac3"
        and not _int(stream.get("sample_rate"))
        and not _int(stream.get("channels"))
        and stream.get("id") in _truehd_pids(streams)
    )


def truehd_cores(
    path: Path, info: MediaInfo, *, ffprobe: str | None = None, timeout: float = 60.0
) -> dict[int, int]:
    """By the index of each AC-3 core of ``path`` (``info``: its analysis), the index of the TrueHD
    stream that holds it on its PID, for a Blu-ray stream (``.m2ts``). What reads a core alone must
    read its TrueHD as well: read alone, a core can give no packet and no error (seen with ffmpeg
    9.0.2, from a file with a picture too), which the loudness measure takes for silence. The
    writer of a disc reads the picture with it, which gave the core; it reads the TrueHD as well.

    Raises as :func:`probe_answer`.
    """
    if "mpegts" not in (info.container or "").split(","):
        return {}
    if not {"ac3", "truehd"} <= {stream.codec for stream in info.audio}:
        return {}
    answer = probe_answer(path, ffprobe=ffprobe, timeout=timeout)
    streams = [s for s in answer.get("streams") or [] if isinstance(s, Mapping)]
    tracks = _truehd_pids(streams)
    return {
        _int(stream.get("index")) or 0: tracks[stream["id"]]
        for stream in streams
        if stream.get("codec_name") == "ac3" and stream.get("id") in tracks
    }


# --------------------------------------------------------------------------- #
# Streams
# --------------------------------------------------------------------------- #
#: The containers of which :func:`_picture_end` reads the end of a picture right: an MP4 or
#: QuickTime file and a Matroska one. In an ASF file (``.wmv``) the ``duration`` of a stream is
#: the time at which it ends, not its length, and of the others nothing says which it is.
_END_CONTAINERS = frozenset({"mov", "mp4", "matroska", "webm"})


def _late_end_ms(fmt: Mapping[str, Any], video: Mapping[str, Any]) -> int | None:
    """Where the picture ends (ms) on the clock of the chapter editor, when that is later than
    its duration: it comes after the start of the file. ``None`` otherwise, in a container other
    than :data:`_END_CONTAINERS` (the editor also starts the clock of a transport or program
    stream at its first picture), or when the file does not say.
    """
    picture = _float(video.get("start_time"))
    names = set((_text(fmt.get("format_name")) or "").split(","))
    if picture is None or not names & _END_CONTAINERS:
        return None
    declared = _float(fmt.get("start_time"))
    start = picture if declared is None else declared
    end = _picture_end(fmt, video, picture, start, declared)
    if end is None:
        return None
    milliseconds = round(end * 1000)
    return milliseconds if milliseconds > (_stream_duration_ms(video) or 0) else None


def _video(stream: Mapping[str, Any], fmt: Mapping[str, Any]) -> VideoStreamInfo:
    codec = _text(stream.get("codec_name")) or ""
    field_order = _FIELD_ORDERS.get(_text(stream.get("field_order")) or "")
    return VideoStreamInfo(
        index=_int(stream.get("index")) or 0,
        codec=codec,
        profile=_text(stream.get("profile")),
        level=_level(codec, _int(stream.get("level"))),
        width=_int(stream.get("width")) or 0,
        height=_int(stream.get("height")) or 0,
        frame_rate=_frame_rate(stream, interlaced=field_order is not None),
        average_frame_rate=_rate(_text(stream.get("avg_frame_rate"))),
        scan_type=ScanType.INTERLACED if field_order is not None else ScanType.PROGRESSIVE,
        field_order=field_order,
        bit_rate=_bit_rate(stream),
        pixel_format=_text(stream.get("pix_fmt")),
        display_aspect_ratio=_text(stream.get("display_aspect_ratio")),
        duration_ms=_stream_duration_ms(stream),
        end_ms=_late_end_ms(fmt, stream),
    )


def _audio(stream: Mapping[str, Any]) -> AudioStreamInfo:
    tags = _tags(stream)
    return AudioStreamInfo(
        index=_int(stream.get("index")) or 0,
        codec=_text(stream.get("codec_name")) or "",
        profile=_text(stream.get("profile")),
        channels=_int(stream.get("channels")) or 2,
        sample_rate=_int(stream.get("sample_rate")) or 48000,
        bit_rate=_bit_rate(stream),
        language=_language(tags),
        title=tags.get("title", ""),
        bit_depth=_bit_depth(stream),
        channel_layout=_text(stream.get("channel_layout")),
    )


def _bit_depth(stream: Mapping[str, Any]) -> int | None:
    """Bits of a sample of the original sound: what the stream says of it
    (``bits_per_raw_sample``, else ``bits_per_sample``), else 16 for 16-bit samples; ``None`` for
    what says nothing (a floating-point or compressed sound).
    """
    for name in ("bits_per_raw_sample", "bits_per_sample"):
        bits = _int(stream.get(name))
        if bits is not None and bits > 0:
            return bits
    return 16 if _text(stream.get("sample_fmt")) in ("s16", "s16p") else None


def _subtitle(stream: Mapping[str, Any]) -> SubtitleStreamInfo:
    tags = _tags(stream)
    return SubtitleStreamInfo(
        index=_int(stream.get("index")) or 0,
        codec=_text(stream.get("codec_name")) or "",
        language=_language(tags),
        title=tags.get("title", ""),
        forced=_flag(stream, "forced"),
    )


def _chapters(raw: Any) -> list[SourceChapter]:
    chapters: list[SourceChapter] = []
    for entry in raw or []:
        if not isinstance(entry, Mapping):
            continue
        start = _float(entry.get("start_time"))
        if start is None or start < 0 or round(start * 1000) > _MAX_CHAPTER_MS:
            continue
        chapters.append(
            SourceChapter(time_ms=round(start * 1000), title=_tags(entry).get("title", ""))
        )
    return sorted(chapters, key=lambda chapter: chapter.time_ms)


# --------------------------------------------------------------------------- #
# Fields
# --------------------------------------------------------------------------- #
def _mapping(value: Any) -> Mapping[str, Any]:
    return value if isinstance(value, Mapping) else {}


def _text(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    value = value.strip()
    return value if value and value not in ("N/A", "unknown") else None


def _int(value: Any) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value if abs(value) < _QUANTITY_LIMIT else None
    number = _float(value)
    return round(number) if number is not None else None


def _float(value: Any) -> float | None:
    """A number of the answer, or ``None``: "N/A", a text that is no number, and the values
    that are no quantity ("nan", "inf", a number too large for a float or for a project file:
    :data:`_QUANTITY_LIMIT`), which ffprobe can write for a damaged file and which would
    otherwise be rounded — an error — or kept, in a project that could not be opened again.
    """
    if isinstance(value, bool):
        return None
    try:
        number = float(value) if isinstance(value, (int, float, str)) else None
    except (ValueError, OverflowError):  # OverflowError: an integer of hundreds of digits
        return None
    if number is None or not math.isfinite(number) or abs(number) >= _QUANTITY_LIMIT:
        return None
    return number


def _flag(stream: Mapping[str, Any], name: str) -> bool:
    return _mapping(stream.get("disposition")).get(name) == 1


def _tags(entry: Mapping[str, Any]) -> dict[str, str]:
    """Tags, with lowercase keys (Matroska and MP4 do not use the same case)."""
    return {
        str(key).lower(): str(value)
        for key, value in _mapping(entry.get("tags")).items()
        if value is not None
    }


def _language(tags: Mapping[str, str]) -> str:
    language = tags.get("language", "").strip().lower()
    return language if len(language) in (2, 3) and language.isalpha() else "und"


def _bit_rate(stream: Mapping[str, Any]) -> int | None:
    """Bitrate of the stream; failing that, the "BPS" statistic that Matroska stores in the tags."""
    direct = _int(stream.get("bit_rate"))
    if direct:
        return direct
    tags = _tags(stream)
    for key in ("bps", "bps-eng"):
        value = _int(tags.get(key))
        if value:
            return value
    return None


def _rate(text: str | None) -> FrameRate | None:
    if text is None or text.startswith("0/") or text.endswith("/0"):
        return None
    try:
        return FrameRate.parse(text)
    except ValueError:
        return None


def _frame_rate(stream: Mapping[str, Any], *, interlaced: bool = False) -> FrameRate | None:
    """The frame rate of the video: ffprobe's base rate (``r_frame_rate``), else its average.

    For an interlaced video whose base rate is twice its average (a broadcast stream coded with
    field pictures says "25 fps, 50 tbr": the base rate counts the fields), the average is the
    number of pictures a second, and the rate of the video as a disc sees it.
    """
    base = _rate(_text(stream.get("r_frame_rate")))
    average = _rate(_text(stream.get("avg_frame_rate")))
    if base is None:
        return average
    if (
        interlaced
        and average is not None
        and base == FrameRate(average.numerator * 2, average.denominator)
    ):
        return average
    return base


def _level(codec: str, level: int | None) -> str | None:
    """Readable level: H.264 "4.1" (ffprobe gives 41), HEVC "4.1" (123), MPEG-2 "High"."""
    if level is None or level < 0:
        return None
    if codec == "h264":
        return f"{level // 10}.{level % 10}"
    if codec == "hevc":
        return f"{level / 30:.1f}"
    if codec == "mpeg2video":
        return _MPEG2_LEVELS.get(level, str(level))
    return str(level)


def _stream_duration_ms(stream: Mapping[str, Any]) -> int | None:
    """Own duration of a stream: ``duration`` field or, in Matroska, the ``DURATION`` tag
    (``00:01:00.041000000``), which ffprobe does not report in the field.
    """
    seconds = _float(stream.get("duration"))
    if seconds is None:
        match = _TAG_DURATION.match(_tags(stream).get("duration", "").strip())
        if match is not None:
            hours, minutes, rest = match.groups()
            seconds = _float(float(hours) * 3600 + int(minutes) * 60 + float(rest))
    return round(seconds * 1000) if seconds is not None and seconds > 0 else None


def _duration_ms(fmt: Mapping[str, Any], video: Mapping[str, Any] | None) -> int:
    for value in (fmt.get("duration"), video.get("duration") if video is not None else None):
        seconds = _float(value)
        if seconds is not None and seconds > 0:
            return round(seconds * 1000)
    return 0
