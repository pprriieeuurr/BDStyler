"""Blu-ray compliance of an analyzed media file: what can be kept as is, what will be converted.

Rules of the "HD" BD-ROM (HDMV, excluding UHD and 3D), of **level B/C**
(docs/BLURAY_MENUS.md §8): they come from third-party documentation and knowledge of the format,
not from reading the specification. So they block nothing: a non-compliant stream is
*converted*, and a rule that is too strict only costs an avoidable re-encode.

The verdict describes the **media**, not what the writer will do: the video is re-encoded unless
the title asks for its copy as is (``EncodingMode.REMUX``, experimental: :func:`check_copy`, which
reads the formats of the table :mod:`bdstyler.bdmv.copy_rules`, then :mod:`bdstyler.bdmv.video_copy`
on the clip made), and only compliant AC-3 audio is copied. The plan
(:mod:`bdstyler.bdmv.plan`) turns these verdicts into actions and warnings.

This module lives with the disc format (and not in ``core``) because the plan uses it; it is
pure, without Qt, and the interface can query it directly to show its alerts.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from fractions import Fraction

from bdstyler.bdmv.audio_chain import (
    LOSSLESS_CODECS,
    MAX_AC3_BIT_RATE,
    dts_rates,
    is_dts_ma,
    layout_name,
    truehd_decision,
)
from bdstyler.bdmv.copy_rules import (
    CopyRule,
    admitted_formats,
    forced_interlaced_rule,
    has_rule_at,
    off_standard_rule,
    rule_of,
)
from bdstyler.bdmv.rate_conversion import Timing, timing_of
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
    VideoFormat,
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
    "skipped_by_forcing",
    "subtitle_format",
]

#: Maximum bitrate of the main video stream of a BD-ROM, in bit/s.
MAX_VIDEO_BIT_RATE = 40_000_000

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
_TEXT_SUBTITLES = frozenset({"subrip", "srt", "ass", "ssa", "webvtt", "mov_text", "text"})
#: Picture subtitles that are converted to PGS when the disc is compiled (since 1.5.0).
_BITMAP_SUBTITLES = frozenset({"dvd_subtitle", "dvb_subtitle"})
#: Picture subtitles of DivX files: not converted, not burned.
_UNCONVERTED_SUBTITLES = frozenset({"xsub"})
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
    BITMAP = "bitmap"  # DVD / DVB images, converted to PGS at compile time (EXPERIMENTAL)
    OTHER = "other"  # unknown, and the picture formats that are not converted (XSUB)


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


def describe_video(video: VideoStreamInfo) -> str:
    codec = _name(video.codec)
    if video.profile:
        codec += f" {video.profile}" + (f"@{video.level}" if video.level else "")
    parts = [codec, f"{video.width}×{video.height}"]
    if video.frame_rate is not None:
        if video.scan_type is ScanType.INTERLACED:
            scan = "i"
        else:  # progressive pictures, coded as interlaced or not
            scan = "PsF" if video.interlaced_coding else "p"
        parts.append(f"{video.frame_rate.label}{scan}")
    if video.bit_rate:
        parts.append(f"{video.bit_rate / 1_000_000:.1f} Mb/s")
    return " · ".join(parts)


def describe_audio(audio: AudioStreamInfo, *, with_language: bool = True) -> str:
    name = audio.profile if audio.codec == "dts" and audio.profile else _name(audio.codec)
    parts = [f"{name} {layout_name(audio.channels)}"]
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


def check_video(video: VideoStreamInfo, avchd: bool = False) -> StreamCheck:
    """What the analysis finds against ``video`` on a disc; with ``avchd``, a DVD: H.264 only,
    and no limit of rate here, as a DVD takes less
    (:func:`~bdstyler.bdmv.plan.avchd_rate_problem`).
    """
    reasons: list[str] = []
    profiles = _VIDEO_PROFILES.get(video.codec)
    if avchd and video.codec != "h264":
        message = tr("codec {name} non admis sur un disque AVCHD (H.264 seul)")
        reasons.append(message.format(name=_name(video.codec)))
    elif profiles is None:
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
    elif video.frame_rate is None or (video.frame_rate, video.disc_scan) not in formats:
        reasons.append(_unlisted_rate(video))
    if not avchd and video.bit_rate and video.bit_rate > MAX_VIDEO_BIT_RATE:
        reasons.append(
            tr("débit {rate:.1f} Mb/s (40 Mb/s au plus)").format(rate=video.bit_rate / 1_000_000)
        )
    return _check(video.index, describe_video(video), reasons)


def _unlisted_rate(video: VideoStreamInfo) -> str:
    """The rate of ``video`` (unknown when the stream gives none), in a scan type, is not one of
    the size that it has.
    """
    rate = video.frame_rate.label if video.frame_rate is not None else tr("inconnue")
    scan = tr("entrelacée") if video.scan_type is ScanType.INTERLACED else tr("progressive")
    return tr("cadence {rate} {scan} non admise en {width}×{height}").format(
        rate=rate, scan=scan, width=video.width, height=video.height
    )


def check_copy(
    video: VideoStreamInfo,
    disc_rate: FrameRate | None = None,
    video_format: VideoFormat = VideoFormat.HD_1080,
    unchecked: bool = False,
    avchd: bool = False,
) -> tuple[str, ...]:
    """Why ``video`` cannot be copied as is onto a disc of ``video_format`` at ``disc_rate``
    (``None``: left out), as the analysis sees it; empty if it may be. What a copy takes is the
    table of :mod:`bdstyler.bdmv.copy_rules`: H.264 whose size, scan type and rate are those of a
    row of the format, shown as 16:9; the rate of the disc is the video's. The clip made, its
    stream is then examined picture by picture (:mod:`bdstyler.bdmv.video_copy`), which can still
    refuse it. ``unchecked`` (a copy that the user forces): only what the disc declares counts,
    and it is all that is told, whatever else the analysis finds against the stream
    (:func:`skipped_by_forcing`). A forced copy may also take a video beyond the standard, 1080p
    at 50 or 59.94 pictures a second (:data:`~bdstyler.bdmv.copy_rules.OFF_STANDARD_RULES`): it
    has a rate of its own, which is not the disc's, and keeps the checks of its level, its
    profile, its sampling, its constant rate and its bit rate. ``avchd``: onto a DVD
    (:func:`check_video`), which has no such copy, its AVCHD structure having no format for it.
    """
    reasons = check_video(video, avchd).reasons
    rule = rule_of(video, video_format)
    if reasons and not (unchecked and video.codec == "h264"):
        return reasons
    if rule is None and unchecked and not avchd:
        beyond = off_standard_rule(video, video_format)
        if beyond is not None:
            return _off_standard_problems(video, beyond)
    if rule is None and unchecked:  # progressive at 25 or 29.97: the 1080i row, declared 1080p
        rule = forced_interlaced_rule(video, video_format)
    found: list[str] = []
    rate = video.frame_rate
    if rule is None:
        found.append(_copy_format_reason(video, video_format))
    elif not unchecked:
        found += _shape_problems(video, rule)
    if disc_rate is not None and rate is not None and rate != disc_rate:
        found.append(
            tr("cadence de {rate} i/s, celle du disque est de {disc} i/s").format(
                rate=rate.label, disc=disc_rate.label
            )
        )
    return tuple(found)


def skipped_by_forcing(
    video: VideoStreamInfo, video_format: VideoFormat = VideoFormat.HD_1080, avchd: bool = False
) -> tuple[str, ...]:
    """What the checks of a copy find against ``video`` that a copy forced by the user goes
    without: what the analysis finds against the stream, the shape of its picture (a display
    ratio that is not the row's) and, for progressive pictures, a variable rate, which the copy
    keeps as it is (the rates of an interlaced file can count its fields or its frames). Empty:
    the video would pass them all.
    """
    rule = rule_of(video, video_format) or forced_interlaced_rule(video, video_format)
    if rule is None and not avchd:
        rule = off_standard_rule(video, video_format)
    shape = _shape_problems(video, rule) if rule is not None else []
    found = [*check_video(video, avchd).reasons, *shape]
    rate, average = video.frame_rate, video.average_frame_rate
    if video.scan_type is ScanType.PROGRESSIVE and timing_of(video) is Timing.IRREGULAR:
        assert rate is not None and average is not None  # IRREGULAR says so
        message = tr("cadence variable : {average} i/s en moyenne, {rate} annoncées")
        found.append(message.format(average=average.label, rate=rate.label))
    return tuple(found)


def _off_standard_problems(video: VideoStreamInfo, rule: CopyRule) -> tuple[str, ...]:
    """What stops a forced copy beyond the standard (``rule``): a player reads of it declarations
    that no disc has, so its profile, its level, its sampling and its constant rate are kept, and
    the video has no more than :data:`MAX_VIDEO_BIT_RATE`, for the clip information declares
    48 Mbit/s for its whole stream. A variable-rate video, as phones record them, is told by its
    average rate. An analysis that gives no bit rate (a transport stream) leaves it to the
    examination of the copied clip (:mod:`bdstyler.bdmv.video_copy`).
    """
    found: list[str] = []
    if video.profile not in _VIDEO_PROFILES["h264"]:
        profile = video.profile or tr("inconnu")
        found.append(tr("profil {profile} non admis").format(profile=profile))
    level = _level_number(video.level)
    if level is None or level > rule.max_level_idc / 10:
        found.append(
            tr("niveau {level} ({maximum} au plus)").format(
                level=video.level or tr("inconnu"), maximum=f"{rule.max_level_idc / 10:.1f}"
            )
        )
    if video.pixel_format != "yuv420p":
        found.append(
            tr("échantillonnage {pixel_format} (yuv420p 8 bits attendu)").format(
                pixel_format=video.pixel_format or tr("inconnu")
            )
        )
    average = video.average_frame_rate
    if average is not None and timing_of(video) is Timing.IRREGULAR:
        found.append(
            tr("cadence variable : {average} i/s en moyenne, {rate} annoncées").format(
                average=average.label, rate=rule.rate.label
            )
        )
    if video.bit_rate and video.bit_rate > MAX_VIDEO_BIT_RATE:
        found.append(
            tr("débit {rate:.1f} Mb/s (40 Mb/s au plus)").format(rate=video.bit_rate / 1_000_000)
        )
    return tuple(found)


def _shape_problems(video: VideoStreamInfo, rule: CopyRule) -> list[str]:
    """The shape of the picture as it is shown (16:9, the display ratio of every row) against what
    the analysis says of it. A video that says nothing is taken for square pixels, as a copy of
    the stream is: a row whose pixels are not square (1440×1080) has no use for it.
    """
    expected = f"{rule.display_ratio.numerator}:{rule.display_ratio.denominator}"
    if video.display_aspect_ratio is None:
        if rule.square_pixels:
            return []
        return [tr("forme de l'image non indiquée ({expected} attendu)").format(expected=expected)]
    if _ratio(video.display_aspect_ratio) == rule.display_ratio:
        return []
    text = tr("image au format {ratio} ({expected} attendu)")
    return [text.format(ratio=video.display_aspect_ratio, expected=expected)]


def _copy_format_reason(video: VideoStreamInfo, video_format: VideoFormat) -> str:
    """The one reason that no row of the table is the video's: its rate, when the stream gives
    none or no disc declares it (the table has no row at 24 images a second, ``bdmvkit`` having
    no format for it), else the formats that the disc copies.
    """
    rate = video.frame_rate
    if video.codec == "h264" and rate is None and (video.width, video.height) in VIDEO_FORMATS:
        return _unlisted_rate(video)
    if video.codec == "h264" and rate is not None and not has_rule_at(rate):
        return tr("{rate} images par seconde : le disque ne les déclare pas").format(
            rate=rate.label
        )
    return tr("copie limitée pour l'instant au H.264 en {formats}").format(
        formats=admitted_formats(video_format)
    )


def _ratio(text: str) -> Fraction | None:
    """The shape of a picture as ffprobe writes it ("16:9"); ``None``: not a ratio."""
    width, _, height = text.partition(":")
    try:
        return Fraction(int(width), int(height))
    except (ValueError, ZeroDivisionError):
        return None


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
        if audio.sample_rate not in dts_rates(audio.profile):
            reasons.append(
                tr("fréquence {frequency:g} kHz").format(frequency=audio.sample_rate / 1000)
            )
    elif codec == "truehd":
        if truehd_decision(audio) is None:
            reasons.append(tr("TrueHD : ne peut pas être repris tel quel"))
        else:
            reasons.append(
                tr("TrueHD : gardé seulement avec le choix expérimental « Son d'origine »")
            )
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
        reasons.append(
            tr(
                "sous-titres image (DVD, DVB) : convertis en PGS à la compilation (expérimental, "
                "jamais essayé sur une platine)"
            )
        )
    elif subtitle.codec in _UNCONVERTED_SUBTITLES:
        reasons.append(tr("sous-titres image DivX (XSUB) : non convertis en PGS, non gravés"))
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
        audio.codec in LOSSLESS_CODECS
        or audio.codec.startswith("pcm_")
        or (audio.codec == "dts" and is_dts_ma(audio.profile))
    )


def _check(index: int, description: str, reasons: list[str]) -> StreamCheck:
    verdict = Verdict.CONVERT if reasons else Verdict.KEEP
    return StreamCheck(index, description, verdict, tuple(reasons))
