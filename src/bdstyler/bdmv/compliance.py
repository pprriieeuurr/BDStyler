"""Conformité Blu-ray d'un média analysé : ce qui peut être repris tel quel, ce qui sera converti.

Règles du BD-ROM « HD » (HDMV, hors UHD et 3D), de **niveau B/C** (docs/BLURAY_MENUS.md §8) : elles
viennent de documentation tierce et de la connaissance du format, pas d'une lecture de la
spécification. Elles ne bloquent donc rien : un flux non conforme est *converti*, et une règle
trop stricte ne coûte qu'un ré-encodage évitable.

Le verdict décrit le **média**, pas ce que fera l'écrivain : aujourd'hui la vidéo est toujours
ré-encodée (le remux n'existe pas encore) et seul l'audio AC-3 conforme est copié. Le plan
(:mod:`bdstyler.bdmv.plan`) traduit ces verdicts en actions et en avertissements.

Ce module vit avec le format disque (et non dans ``core``) parce que le plan s'en sert ; il est pur,
sans Qt, et l'interface peut l'interroger directement pour afficher ses alertes.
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
    "check_media",
    "check_subtitle",
    "check_video",
    "describe_audio",
    "describe_subtitle",
    "describe_video",
    "is_lossless",
    "subtitle_format",
]

#: Débit maximal du flux vidéo principal d'un BD-ROM, en bit/s.
MAX_VIDEO_BIT_RATE = 40_000_000
#: Débit maximal d'une piste AC-3 sur Blu-ray, en bit/s.
MAX_AC3_BIT_RATE = 640_000

_P, _I = ScanType.PROGRESSIVE, ScanType.INTERLACED
_FULL_HD = frozenset({(FPS_23_976, _P), (FPS_24, _P), (FPS_25, _I), (FPS_29_97, _I)})
#: (largeur, hauteur) → combinaisons (cadence, balayage) admises. 25 et 29,97 i/s ne
#: s'admettent qu'en entrelacé en 1080 ; 1440×1080 est la variante anamorphosée.
VIDEO_FORMATS: dict[tuple[int, int], frozenset[tuple[FrameRate, ScanType]]] = {
    (1920, 1080): _FULL_HD,
    (1440, 1080): _FULL_HD,
    (1280, 720): frozenset({(FPS_23_976, _P), (FPS_24, _P), (FPS_50, _P), (FPS_59_94, _P)}),
    (720, 480): frozenset({(FPS_29_97, _I)}),
    (720, 576): frozenset({(FPS_25, _I)}),
}
#: Codec vidéo admis → profils admis (noms de ffprobe).
_VIDEO_PROFILES = {
    "h264": frozenset({"Main", "High"}),
    "mpeg2video": frozenset({"Main"}),
    "vc1": frozenset({"Advanced"}),
}
_H264_MAX_LEVEL = 4.1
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
    KEEP = "keep"  # conforme : peut être repris tel quel
    CONVERT = "convert"  # sera converti (ré-encodé, réempaqueté ou rendu)


class SubtitleFormat(StrEnum):
    """Famille d'un flux de sous-titres, du point de vue du disque."""

    PGS = "pgs"  # le format du Blu-ray : repris tel quel
    TEXT = "text"  # SRT, ASS, WebVTT…, rendu en images PGS à la compilation
    BITMAP = "bitmap"  # images DVD / DVB : pas encore convertibles
    OTHER = "other"  # inconnu


def subtitle_format(codec: str) -> SubtitleFormat:
    """Famille d'un codec de sous-titres (nom de ffprobe, ou « srt » pour un fichier SRT)."""
    if codec == "hdmv_pgs_subtitle":
        return SubtitleFormat.PGS
    if codec in _TEXT_SUBTITLES:
        return SubtitleFormat.TEXT
    if codec in _BITMAP_SUBTITLES:
        return SubtitleFormat.BITMAP
    return SubtitleFormat.OTHER


@dataclass(frozen=True, slots=True)
class StreamCheck:
    """Verdict sur un flux du fichier source."""

    index: int  # index ffprobe du flux
    description: str  # « H.264 High@4.1 · 1920×1080 · 23.976p »
    verdict: Verdict
    reasons: tuple[str, ...] = ()  # pourquoi il faut convertir (vide si conforme)


@dataclass(frozen=True, slots=True)
class ComplianceReport:
    video: StreamCheck | None
    audio: tuple[StreamCheck, ...]
    subtitles: tuple[StreamCheck, ...]
    notes: tuple[str, ...] = ()  # remarques sur le fichier entier

    @property
    def remux_possible(self) -> bool:
        """Vidéo et pistes audio conformes : le fichier pourrait être repris sans ré-encodage."""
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
        return tr(_NAMES[codec])  # noms propres des codecs, sauf « texte MP4 »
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
# Règles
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
    """Source sans perte : la convertir en AC-3 est une vraie perte de qualité."""
    return (
        audio.codec in _LOSSLESS_CODECS
        or audio.codec.startswith("pcm_")
        or (audio.codec == "dts" and audio.profile == "DTS-HD MA")
    )


def _check(index: int, description: str, reasons: list[str]) -> StreamCheck:
    verdict = Verdict.CONVERT if reasons else Verdict.KEEP
    return StreamCheck(index, description, verdict, tuple(reasons))
