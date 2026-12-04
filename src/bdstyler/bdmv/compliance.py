"""Blu-ray compliance of an analyzed media file: what can be kept as is, what will be converted.

Rules of the "HD" BD-ROM (HDMV, excluding UHD and 3D), of **level B/C**
(docs/BLURAY_MENUS.md §8): they come from third-party documentation and knowledge of the format,
not from reading the specification. So they block nothing: a non-compliant stream is
*converted*, and a rule that is too strict only costs an avoidable re-encode.

The verdict describes the **media**, not what the writer will do: the video is re-encoded unless
the title asks for its copy as is (``EncodingMode.REMUX``, experimental: :func:`check_copy`, then
:mod:`bdstyler.bdmv.video_copy` on the clip made), and only compliant AC-3 audio is copied. The
plan (:mod:`bdstyler.bdmv.plan`) turns these verdicts into actions and warnings.

This module lives with the disc format (and not in ``core``) because the plan uses it; it is
pure, without Qt, and the interface can query it directly to show its alerts.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from bdstyler.i18n import tr, tr_noop
from bdstyler.models import (
    FPS_23_976,
    FPS_24,
    FPS_25,
    FPS_29_97,
    FPS_50,
    FPS_59_94,
    AudioStreamInfo,
    FrameRate,
    MediaInfo,
    ScanType,
    SubtitleStreamInfo,
    VideoStreamInfo,
)

__all__ = [
    "MAX_AC3_BIT_RATE",
    "MAX_VIDEO_BIT_RATE",
    "VIDEO_FORMATS",
    "ComplianceReport",
    "StreamCheck",
    "SubtitleFormat",
    "Verdict",
    "check_audio",
    "check_copy",
    "check_media",
    "check_subtitle",
    "check_video",
    "describe_audio",
    "describe_subtitle",
    "describe_video",
    "is_lossless",
    "subtitle_format",
]

#: Maximum bitrate of the main video stream of a BD-ROM, in bit/s.
MAX_VIDEO_BIT_RATE = 40_000_000
#: Maximum bitrate of an AC-3 track on Blu-ray, in bit/s.
MAX_AC3_BIT_RATE = 640_000

_P, _I = ScanType.PROGRESSIVE, ScanType.INTERLACED
_FULL_HD = frozenset({(FPS_23_976, _P), (FPS_24, _P), (FPS_25, _I), (FPS_29_97, _I)})
#: (width, height) → allowed (frame rate, scan) combinations. 25 and 29.97 fps are only
#: allowed interlaced in 1080; 1440×1080 is the anamorphic variant.
VIDEO_FORMATS: dict[tuple[int, int], frozenset[tuple[FrameRate, ScanType]]] = {
    (1920, 1080): _FULL_HD,
    (1440, 1080): _FULL_HD,
    (1280, 720): frozenset({(FPS_23_976, _P), (FPS_24, _P), (FPS_50, _P), (FPS_59_94, _P)}),
    (720, 480): frozenset({(FPS_29_97, _I)}),
    (720, 576): frozenset({(FPS_25, _I)}),
}
#: Allowed video codec → allowed profiles (ffprobe names).
_VIDEO_PROFILES = {
    "h264": frozenset({"Main", "High"}),
    "mpeg2video": frozenset({"Main"}),
    "vc1": frozenset({"Advanced"}),
}
_H264_MAX_LEVEL = 4.1
#: What a copy of the video handles for now (:mod:`bdstyler.bdmv.video_copy`): H.264 in 1920×1080
#: with square pixels, progressive at 23.976 fps — the 1080 format of bdmvkit 0.8.0 that is not
#: interlaced.
_COPY_FORMAT = ("h264", 1920, 1080, ScanType.PROGRESSIVE)
_COPY_RATES = frozenset({FPS_23_976})
_COPY_ASPECT = "16:9"
_DTS_RATES = frozenset({48_000, 96_000, 192_000})
_TEXT_SUBTITLES = frozenset({"subrip", "srt", "ass", "ssa", "webvtt", "mov_text", "text"})
_BITMAP_SUBTITLES = frozenset({"dvd_subtitle", "dvb_subtitle", "xsub"})
_LOSSLESS_CODECS = frozenset({"truehd", "mlp", "flac", "alac"})
_NAMES = {
    "h264": "H.264",
    "hevc": "HEVC",
    "mpeg2video": "MPEG-2",
    "vc1": "VC-1",
    "av1": "AV1",
    "vp9": "VP9",
    "ac3": "AC-3",
    "eac3": "E-AC-3",
    "dts": "DTS",
    "truehd": "TrueHD",
    "aac": "AAC",
    "flac": "FLAC",
    "alac": "ALAC",
    "mp3": "MP3",
    "mp2": "MP2",
    "opus": "Opus",
    "vorbis": "Vorbis",
    "hdmv_pgs_subtitle": "PGS",
    "subrip": "SRT",
    "ass": "ASS",
    "ssa": "SSA",
    "webvtt": "WebVTT",
    "mov_text": tr_noop("texte MP4"),
    "dvd_subtitle": "VobSub",
    "dvb_subtitle": "DVB",
}


class Verdict(StrEnum):
    KEEP = "keep"  # compliant: can be kept as is
    CONVERT = "convert"  # will be converted (re-encoded, repackaged or rendered)


class SubtitleFormat(StrEnum):
    """Family of a subtitle stream, from the disc's point of view."""

    PGS = "pgs"  # the Blu-ray format: kept as is
    TEXT = "text"  # SRT, ASS, WebVTT…, rendered as PGS images at compile time
    BITMAP = "bitmap"  # DVD / DVB images: not convertible yet
    OTHER = "other"  # unknown


def subtitle_format(codec: str) -> SubtitleFormat:
    """Family of a subtitle codec (ffprobe name, or "srt" for an SRT file)."""
    if codec == "hdmv_pgs_subtitle":
        return SubtitleFormat.PGS
    if codec in _TEXT_SUBTITLES:
        return SubtitleFormat.TEXT
    if codec in _BITMAP_SUBTITLES:
        return SubtitleFormat.BITMAP
    return SubtitleFormat.OTHER


@dataclass(frozen=True, slots=True)
class StreamCheck:
    """Verdict on a stream of the source file."""

    index: int  # ffprobe index of the stream
    description: str  # "H.264 High@4.1 · 1920×1080 · 23.976p"
    verdict: Verdict
    reasons: tuple[str, ...] = ()  # why it must be converted (empty if compliant)


@dataclass(frozen=True, slots=True)
class ComplianceReport:
    video: StreamCheck | None
    audio: tuple[StreamCheck, ...]
    subtitles: tuple[StreamCheck, ...]
    notes: tuple[str, ...] = ()  # remarks about the whole file

    @property
    def remux_possible(self) -> bool:
        """Compliant video and audio tracks: the file could be kept without re-encoding."""
        return (
            self.video is not None
            and self.video.verdict is Verdict.KEEP
            and all(audio.verdict is Verdict.KEEP for audio in self.audio)
        )

    def audio_check(self, index: int) -> StreamCheck | None:
        return next((check for check in self.audio if check.index == index), None)


# --------------------------------------------------------------------------- #
# Descriptions
# --------------------------------------------------------------------------- #
def _name(codec: str) -> str:
    if codec.startswith("pcm_"):
        return "PCM"
    if codec in _NAMES:
        return tr(_NAMES[codec])  # codec names stay untranslated, except "texte MP4"
    return codec.upper() or tr("codec inconnu")


def _layout(channels: int) -> str:
    names = {1: tr("mono"), 2: tr("stéréo"), 6: "5.1", 8: "7.1"}
    return names.get(channels) or tr("{count} canaux").format(count=channels)


def describe_video(video: VideoStreamInfo) -> str:
    codec = _name(video.codec)
    if video.profile:
        codec += f" {video.profile}" + (f"@{video.level}" if video.level else "")
    parts = [codec, f"{video.width}×{video.height}"]
    if video.frame_rate is not None:
        scan = "i" if video.scan_type is ScanType.INTERLACED else "p"
        parts.append(f"{video.frame_rate.label}{scan}")
    if video.bit_rate:
        parts.append(f"{video.bit_rate / 1_000_000:.1f} Mb/s")
    return " · ".join(parts)


def describe_audio(audio: AudioStreamInfo, *, with_language: bool = True) -> str:
    name = audio.profile if audio.codec == "dts" and audio.profile else _name(audio.codec)
    parts = [f"{name} {_layout(audio.channels)}"]
    if audio.bit_rate:
        parts.append(f"{round(audio.bit_rate / 1000)} kb/s")
    parts.append(f"{audio.sample_rate / 1000:g} kHz")
    if with_language:
        parts.append(audio.language)
    return " · ".join(parts)


def describe_subtitle(subtitle: SubtitleStreamInfo) -> str:
    parts = [_name(subtitle.codec), subtitle.language]
    if subtitle.forced:
        parts.append(tr("forcés"))
    return " · ".join(parts)


# --------------------------------------------------------------------------- #
# Rules
# --------------------------------------------------------------------------- #
def _level_number(level: str | None) -> float | None:
    try:
        return float(level) if level is not None else None
    except ValueError:
        return None


def check_video(video: VideoStreamInfo) -> StreamCheck:
    reasons: list[str] = []
    profiles = _VIDEO_PROFILES.get(video.codec)
    if profiles is None:
        reasons.append(
            tr("codec {name} non admis (H.264, MPEG-2 ou VC-1)").format(name=_name(video.codec))
        )
    else:
        if video.profile not in profiles:
            reasons.append(
                tr("profil {profile} non admis").format(profile=video.profile or tr("inconnu"))
            )
        level = _level_number(video.level)
        if video.codec == "h264" and (level is None or level > _H264_MAX_LEVEL):
            reasons.append(
                tr("niveau {level} (4.1 au plus)").format(level=video.level or tr("inconnu"))
            )
    if video.pixel_format != "yuv420p":
        reasons.append(
            tr("échantillonnage {pixel_format} (yuv420p 8 bits attendu)").format(
                pixel_format=video.pixel_format or tr("inconnu")
            )
        )
    formats = VIDEO_FORMATS.get((video.width, video.height))
    if formats is None:
        reasons.append(
            tr("résolution {width}×{height} non admise").format(
                width=video.width, height=video.height
            )
        )
    elif video.frame_rate is None or (video.frame_rate, video.scan_type) not in formats:
        rate = video.frame_rate.label if video.frame_rate is not None else tr("inconnue")
        scan = tr("entrelacée") if video.scan_type is ScanType.INTERLACED else tr("progressive")
        reasons.append(
            tr("cadence {rate} {scan} non admise en {width}×{height}").format(
                rate=rate, scan=scan, width=video.width, height=video.height
            )
        )
    if video.bit_rate and video.bit_rate > MAX_VIDEO_BIT_RATE:
        reasons.append(
            tr("débit {rate:.1f} Mb/s (40 Mb/s au plus)").format(rate=video.bit_rate / 1_000_000)
        )
    return _check(video.index, describe_video(video), reasons)


def check_copy(video: VideoStreamInfo, disc_rate: FrameRate | None = None) -> tuple[str, ...]:
    """Why ``video`` cannot be copied as is onto a disc at ``disc_rate`` (``None``: left out), as
    the analysis sees it; empty if it may be. The clip made, its stream is then examined picture
    by picture (:mod:`bdstyler.bdmv.video_copy`), which can still refuse it.
    """
    reasons = check_video(video).reasons
    if reasons:
        return reasons
    found: list[str] = []
    form = (video.codec, video.width, video.height, video.scan_type)
    if form != _COPY_FORMAT or video.frame_rate not in _COPY_RATES:
        found.append(tr("copie limitée pour l'instant au H.264 1080p à 23.976 i/s"))
    if video.display_aspect_ratio not in (None, _COPY_ASPECT):
        found.append(
            tr("image au format {ratio} (16:9 attendu)").format(ratio=video.display_aspect_ratio)
        )
    if disc_rate is not None and video.frame_rate is not None and video.frame_rate != disc_rate:
        found.append(
            tr("cadence de {rate} i/s, celle du disque est de {disc} i/s").format(
                rate=video.frame_rate.label, disc=disc_rate.label
            )
        )
    return tuple(found)


def check_audio(audio: AudioStreamInfo) -> StreamCheck:
    reasons: list[str] = []
    codec = audio.codec
    if codec == "ac3":
        if audio.sample_rate != 48_000:
            reasons.append(
                tr("fréquence {frequency:g} kHz (48 kHz attendus)").format(
                    frequency=audio.sample_rate / 1000
                )
            )
        if audio.channels > 6:
            reasons.append(tr("{channels} canaux (5.1 au plus)").format(channels=audio.channels))
        if audio.bit_rate and audio.bit_rate > MAX_AC3_BIT_RATE:
            reasons.append(
                tr("débit {rate} kb/s (640 kb/s au plus)").format(rate=round(audio.bit_rate / 1000))
            )
    elif codec == "dts":
        if audio.profile == "DTS Express":
            reasons.append(tr("DTS Express : réservé aux pistes secondaires"))
        if audio.sample_rate not in _DTS_RATES:
            reasons.append(
                tr("fréquence {frequency:g} kHz").format(frequency=audio.sample_rate / 1000)
            )
    elif codec == "truehd":
        reasons.append(tr("TrueHD sans cœur AC-3 : ne peut pas être repris tel quel"))
    elif codec == "eac3":
        reasons.append(tr("E-AC-3 : réservé aux pistes secondaires"))
    elif codec.startswith("pcm_"):
        reasons.append(tr("PCM à réempaqueter en LPCM Blu-ray"))
    else:
        reasons.append(tr("codec {name} non admis sur Blu-ray").format(name=_name(codec)))
    return _check(audio.index, describe_audio(audio), reasons)


def check_subtitle(subtitle: SubtitleStreamInfo) -> StreamCheck:
    family = subtitle_format(subtitle.codec)
    reasons: list[str] = []
    if family is SubtitleFormat.TEXT:
        reasons.append(tr("sous-titres texte : rendus en images PGS à la compilation"))
    elif family is SubtitleFormat.BITMAP:
        reasons.append(tr("sous-titres image (DVD, DVB) : pas encore convertis en PGS, non gravés"))
    elif family is SubtitleFormat.OTHER:
        reasons.append(tr("format {name} non admis : non gravé").format(name=_name(subtitle.codec)))
    return _check(subtitle.index, describe_subtitle(subtitle), reasons)


def check_media(info: MediaInfo) -> ComplianceReport:
    notes: list[str] = []
    if info.video is None:
        notes.append(tr("aucune piste vidéo : ce fichier ne peut pas devenir un titre"))
    if not info.audio:
        notes.append(tr("aucune piste audio : un silence sera ajouté"))
    if info.duration_ms <= 0:
        notes.append(tr("durée inconnue"))
    return ComplianceReport(
        video=check_video(info.video) if info.video is not None else None,
        audio=tuple(check_audio(audio) for audio in info.audio),
        subtitles=tuple(check_subtitle(subtitle) for subtitle in info.subtitles),
        notes=tuple(notes),
    )


def is_lossless(audio: AudioStreamInfo) -> bool:
    """Lossless source: converting it to AC-3 is a real loss of quality."""
    return (
        audio.codec in _LOSSLESS_CODECS
        or audio.codec.startswith("pcm_")
        or (audio.codec == "dts" and audio.profile == "DTS-HD MA")
    )


def _check(index: int, description: str, reasons: list[str]) -> StreamCheck:
    verdict = Verdict.CONVERT if reasons else Verdict.KEEP
    return StreamCheck(index, description, verdict, tuple(reasons))
