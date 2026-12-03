"""Analyse d'un fichier vidéo avec ``ffprobe`` → :class:`~bdstyler.models.media.MediaInfo`.

Trois étages, testables séparément :

* :func:`probe_command` construit la ligne de commande (pure) ;
* :func:`parse_probe` traduit la réponse JSON de ffprobe (pure : testable sans ffprobe, sur des
  réponses enregistrées) — tolérante aux champs absents ou « N/A », comme ffprobe en produit ;
* :func:`probe_media` lance ffprobe (liste d'arguments, jamais de shell), avec un délai maximal,
  et traduit ses échecs en :class:`ProbeError` / :class:`~bdstyler.tasks.BackendUnavailableError`.

Ce qui est relevé : conteneur, durée, taille ; le premier flux vidéo qui n'est pas une image de
couverture ; chaque flux audio (codec, variante — « DTS-HD MA »… —, canaux, fréquence, débit,
langue) ; chaque flux de sous-titres ; les chapitres du fichier.
"""

from __future__ import annotations

import json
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

#: Ordres de trames de ffprobe qui signalent un flux entrelacé.
_INTERLACED_ORDERS = frozenset({"tt", "bb", "tb", "bt"})
#: Niveaux MPEG-2 tels que ffprobe les numérote.
_MPEG2_LEVELS = {4: "High", 6: "High 1440", 8: "Main", 10: "Low"}
#: Étiquette ``DURATION`` des flux Matroska : ``HH:MM:SS.nnnnnnnnn``.
_TAG_DURATION = re.compile(r"^(\d+):(\d{2}):(\d{2}(?:\.\d+)?)$")


class ProbeError(ToolError):
    """ffprobe n'a pas pu analyser le fichier (absent, illisible, réponse inattendue)."""


def probe_command(path: Path, ffprobe: str = "ffprobe") -> list[str]:
    """Ligne de commande d'analyse : tout en JSON, sans rien décoder."""
    return [
        ffprobe, "-v", "error", "-print_format", "json",
        "-show_format", "-show_streams", "-show_chapters", str(path),
    ]  # fmt: skip


def probe_media(path: Path, *, ffprobe: str | None = None, timeout: float = 60.0) -> MediaInfo:
    """Analyse ``path`` ; ``ffprobe`` : exécutable à employer (par défaut, celui du ``PATH``)."""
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
            encoding="utf-8",  # la réponse JSON est en UTF-8, quelle que soit la langue du système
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
    """Réponse JSON de ``ffprobe -show_format -show_streams -show_chapters`` → ``MediaInfo``."""
    if isinstance(data, str):
        try:
            payload: Any = json.loads(data)
        except json.JSONDecodeError as exc:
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
# Flux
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
        if start is None or start < 0:
            continue
        chapters.append(
            SourceChapter(time_ms=round(start * 1000), title=_tags(entry).get("title", ""))
        )
    return sorted(chapters, key=lambda chapter: chapter.time_ms)


# --------------------------------------------------------------------------- #
# Champs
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
        return value
    number = _float(value)
    return round(number) if number is not None else None


def _float(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value)
        except ValueError:
            return None
    return None


def _flag(stream: Mapping[str, Any], name: str) -> bool:
    return _mapping(stream.get("disposition")).get(name) == 1


def _tags(entry: Mapping[str, Any]) -> dict[str, str]:
    """Étiquettes, clés en minuscules (Matroska et MP4 n'ont pas la même casse)."""
    return {
        str(key).lower(): str(value)
        for key, value in _mapping(entry.get("tags")).items()
        if value is not None
    }


def _language(tags: Mapping[str, str]) -> str:
    language = tags.get("language", "").strip().lower()
    return language if len(language) in (2, 3) and language.isalpha() else "und"


def _bit_rate(stream: Mapping[str, Any]) -> int | None:
    """Débit du flux ; à défaut, la statistique « BPS » que Matroska stocke dans les étiquettes."""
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
    """Niveau lisible : H.264 « 4.1 » (ffprobe donne 41), HEVC « 4.1 » (123), MPEG-2 « High »."""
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
    """Durée propre d'un flux : champ ``duration`` ou, en Matroska, étiquette ``DURATION``
    (``00:01:00.041000000``), que ffprobe ne reporte pas dans le champ."""
    seconds = _float(stream.get("duration"))
    if seconds is None:
        match = _TAG_DURATION.match(_tags(stream).get("duration", "").strip())
        if match is not None:
            hours, minutes, rest = match.groups()
            seconds = int(hours) * 3600 + int(minutes) * 60 + float(rest)
    return round(seconds * 1000) if seconds is not None and seconds > 0 else None


def _duration_ms(fmt: Mapping[str, Any], video: Mapping[str, Any] | None) -> int:
    for value in (fmt.get("duration"), video.get("duration") if video is not None else None):
        seconds = _float(value)
        if seconds is not None and seconds > 0:
            return round(seconds * 1000)
    return 0
