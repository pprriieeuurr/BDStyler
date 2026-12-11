"""Analysis of a video file with ``ffprobe`` → :class:`~bdstyler.models.media.MediaInfo`.

Three stages, testable separately:

* :func:`probe_command` builds the command line (pure);
* :func:`parse_probe` translates ffprobe's JSON answer (pure: testable without ffprobe, on
  recorded answers) — tolerant of missing or "N/A" fields, as ffprobe produces them;
* :func:`probe_media` runs ffprobe (argument list, never a shell), with a timeout, and
  translates its failures into :class:`ProbeError` /
  :class:`~bdstyler.tasks.BackendUnavailableError`.

What is collected: container, duration, size; the first video stream that is not a cover
image; each audio stream (codec, variant — "DTS-HD MA"… —, channels, sample rate, bitrate,
language); each subtitle stream; the file's chapters.
"""

from __future__ import annotations

import json
import math
import re
import shutil
import subprocess
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from bdstyler.encoders.tools import TOOL_HINT
from bdstyler.i18n import tr
from bdstyler.models import (
    AudioStreamInfo,
    FrameRate,
    MediaInfo,
    ScanType,
    SourceChapter,
    SubtitleStreamInfo,
    VideoStreamInfo,
)
from bdstyler.tasks import BackendUnavailableError, ToolError

__all__ = ["ProbeError", "parse_probe", "probe_command", "probe_media"]

#: ffprobe field orders that indicate an interlaced stream.
_INTERLACED_ORDERS = frozenset({"tt", "bb", "tb", "bt"})
#: MPEG-2 levels as ffprobe numbers them.
_MPEG2_LEVELS = {4: "High", 6: "High 1440", 8: "Main", 10: "Low"}
#: ``DURATION`` tag of Matroska streams: ``HH:MM:SS.nnnnnnnnn``.
_TAG_DURATION = re.compile(r"^(\d+):(\d{2}):(\d{2}(?:\.\d+)?)$")
#: The latest chapter kept: ``99:59:59.999``, the last instant that a timecode of BDStyler names
#: (``core.chapters.MAX_TIMECODE_MS``). A damaged file can give a chapter at any instant (the
#: largest 64-bit number of microseconds, for one), and no video is that long.
_MAX_CHAPTER_MS = 100 * 3_600_000 - 1
#: From it on, a number of the answer is no quantity: a duration that long, in milliseconds, is
#: more than the largest integer that a project file holds (2**53, ``models.serialization``), and
#: the project saved with it could not be opened again. About 285,000 years, or 8 TiB.
_QUANTITY_LIMIT = 2**53 // 1000


class ProbeError(ToolError):
    """ffprobe could not analyze the file (missing, unreadable, unexpected answer)."""


def probe_command(path: Path, ffprobe: str = "ffprobe") -> list[str]:
    """Analysis command line: everything as JSON, without decoding anything."""
    return [
        ffprobe, "-v", "error", "-print_format", "json",
        "-show_format", "-show_streams", "-show_chapters", str(path),
    ]  # fmt: skip


def probe_media(path: Path, *, ffprobe: str | None = None, timeout: float = 60.0) -> MediaInfo:
    """Analyzes ``path``; ``ffprobe``: executable to use (by default, the one on the ``PATH``)."""
    executable = ffprobe or shutil.which("ffprobe")
    if executable is None:
        raise BackendUnavailableError(
            tr("« ffprobe » est introuvable : {hint}.").format(hint=tr(TOOL_HINT))
        )
    if not path.is_file():
        raise ProbeError(tr("Fichier introuvable : {path}").format(path=path))
    try:
        done = subprocess.run(
            probe_command(path, executable),
            capture_output=True,
            encoding="utf-8",  # the JSON answer is UTF-8, whatever the system language
            errors="replace",
            timeout=timeout,
            check=False,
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
    return parse_probe(done.stdout, path)


def parse_probe(data: str | Mapping[str, Any], path: Path) -> MediaInfo:
    """JSON answer of ``ffprobe -show_format -show_streams -show_chapters`` → ``MediaInfo``."""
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
        video=_video(video) if video is not None else None,
        audio=[_audio(s) for s in streams if s.get("codec_type") == "audio"],
        subtitles=[_subtitle(s) for s in streams if s.get("codec_type") == "subtitle"],
        chapters=_chapters(payload.get("chapters")),
    )


# --------------------------------------------------------------------------- #
# Streams
# --------------------------------------------------------------------------- #
def _video(stream: Mapping[str, Any]) -> VideoStreamInfo:
    codec = _text(stream.get("codec_name")) or ""
    return VideoStreamInfo(
        index=_int(stream.get("index")) or 0,
        codec=codec,
        profile=_text(stream.get("profile")),
        level=_level(codec, _int(stream.get("level"))),
        width=_int(stream.get("width")) or 0,
        height=_int(stream.get("height")) or 0,
        frame_rate=_frame_rate(stream),
        scan_type=(
            ScanType.INTERLACED
            if stream.get("field_order") in _INTERLACED_ORDERS
            else ScanType.PROGRESSIVE
        ),
        bit_rate=_bit_rate(stream),
        pixel_format=_text(stream.get("pix_fmt")),
        display_aspect_ratio=_text(stream.get("display_aspect_ratio")),
        duration_ms=_stream_duration_ms(stream),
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
    )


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


def _frame_rate(stream: Mapping[str, Any]) -> FrameRate | None:
    for key in ("r_frame_rate", "avg_frame_rate"):
        text = _text(stream.get(key))
        if text is None or text.startswith("0/") or text.endswith("/0"):
            continue
        try:
            return FrameRate.parse(text)
        except ValueError:
            continue
    return None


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
