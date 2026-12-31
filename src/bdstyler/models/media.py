"""Description of the source media (result of an ffprobe analysis).

These classes only *describe* a file; the analysis itself (call to ``ffprobe``) and the
Blu-ray compliance check live in ``bdstyler.encoders.ffprobe`` and
``bdstyler.bdmv.compliance`` respectively.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from fractions import Fraction
from pathlib import Path

from bdstyler.i18n import tr

from .enums import FieldOrder, ScanType

#: ISO 639-2 codes in their "terminological" form → "bibliographic", the one of the discs: two
#: codes for one language (:mod:`bdstyler.core.languages` brings what it reads to the second).
TERMINOLOGIC_LANGUAGES = {
    "fra": "fre", "deu": "ger", "nld": "dut", "zho": "chi", "ces": "cze", "ell": "gre",
    "ron": "rum", "slk": "slo", "eus": "baq", "fas": "per", "isl": "ice", "msa": "may",
    "hye": "arm", "kat": "geo", "mkd": "mac", "sqi": "alb", "cym": "wel", "bod": "tib",
}  # fmt: skip


#: The slowest and the fastest frame rate (pictures a second) that is a rate at all: a still
#: picture gives 1 and a time base 90000; what lies outside has no float to divide by.
MIN_RATE = 0.001
MAX_RATE = 1_000_000.0


@dataclass(frozen=True, slots=True)
class FrameRate:
    """Exact frame rate as a fraction (23.976 = 24000/1001, not a floating 23.976)."""

    numerator: int
    denominator: int = 1

    def __post_init__(self) -> None:
        if self.numerator <= 0 or self.denominator <= 0:
            raise ValueError(tr("FrameRate : numérateur et dénominateur doivent être > 0"))
        divisor = math.gcd(self.numerator, self.denominator)
        if divisor > 1:  # canonical form: 48000/2002 == 24000/1001
            object.__setattr__(self, "numerator", self.numerator // divisor)
            object.__setattr__(self, "denominator", self.denominator // divisor)
        try:
            plausible = MIN_RATE <= self.value <= MAX_RATE
        except OverflowError:  # a numerator that no float holds
            plausible = False
        if not plausible:  # what no float divides by, or rounds to a whole number of pictures
            raise ValueError(tr("FrameRate : la cadence doit être entre 0.001 et 1000000 i/s"))

    @property
    def value(self) -> float:
        return self.numerator / self.denominator

    @property
    def label(self) -> str:
        """Usual label ("23.976", "29.97"…), otherwise the value with 3 decimals."""
        return _LABELS.get(self, f"{self.value:.3f}")

    @classmethod
    def parse(cls, text: str) -> FrameRate:
        """Parses "24000/1001", "25" or "23.976" (snaps to a standard frame rate)."""
        try:
            fraction = Fraction(text.strip())
        except (ValueError, ZeroDivisionError) as exc:
            raise ValueError(tr("Cadence invalide : {text!r}").format(text=text)) from exc
        if fraction <= 0:
            raise ValueError(tr("Cadence invalide : {text!r}").format(text=text))
        try:
            return cls(fraction.numerator, fraction.denominator).snapped()
        except (OverflowError, ValueError) as exc:  # "1e400", "1e-400": no float holds it
            raise ValueError(tr("Cadence invalide : {text!r}").format(text=text)) from exc

    def snapped(self, tolerance: float = 0.01) -> FrameRate:
        """Closest standard frame rate within ``tolerance`` fps, otherwise ``self``."""
        best = min(STANDARD_FRAME_RATES, key=lambda rate: abs(rate.value - self.value))
        return best if abs(best.value - self.value) <= tolerance else self


FPS_23_976 = FrameRate(24000, 1001)
FPS_24 = FrameRate(24)
FPS_25 = FrameRate(25)
FPS_29_97 = FrameRate(30000, 1001)
FPS_50 = FrameRate(50)
FPS_59_94 = FrameRate(60000, 1001)

#: Frame rates recognized on import (list from the specification).
STANDARD_FRAME_RATES: tuple[FrameRate, ...] = (
    FPS_23_976,
    FPS_24,
    FPS_25,
    FPS_29_97,
    FPS_50,
    FPS_59_94,
)

_LABELS: dict[FrameRate, str] = {
    FPS_23_976: "23.976",
    FPS_24: "24",
    FPS_25: "25",
    FPS_29_97: "29.97",
    FPS_50: "50",
    FPS_59_94: "59.94",
}


@dataclass(kw_only=True)
class VideoStreamInfo:
    index: int = 0  # index of the stream in the file (ffprobe)
    codec: str = ""  # "h264", "hevc", "mpeg2video", "vc1"…
    profile: str | None = None
    level: str | None = None  # "4.1"
    width: int = 0
    height: int = 0
    frame_rate: FrameRate | None = None
    #: The pictures a second that the stream has on average, as the file counts them (ffprobe's
    #: ``avg_frame_rate``) or, above 40 a second, as the times of its first packets say (the
    #: lower of the two). It equals ``frame_rate`` when the pictures come at regular times and
    #: is far below it for a variable-rate video (a screen recording, a phone video): ``frame_rate``
    #: is then the finest grid of their times (60, 600, 2000), not a rate at which pictures come.
    #: ``None``: unknown (the file does not say, or it was analysed before this was kept).
    average_frame_rate: FrameRate | None = None
    scan_type: ScanType = ScanType.PROGRESSIVE
    #: Which field comes first, for an interlaced stream whose file says so (ffprobe's
    #: ``field_order``); ``None``: progressive, not told, or analysed before it was kept.
    field_order: FieldOrder | None = None
    #: Whether an H.264 stream of progressive pictures is coded as interlaced all the same
    #: (``frame_mbs_only_flag`` 0): what x264 calls fake-interlaced and cameras record as PsF, the
    #: way a Blu-ray disc carries 1080 pictures at 25 and 29.97 a second. Read only where it
    #: matters, for a 1920×1080 video at one of those rates that ``field_order`` says is
    #: progressive (the analysis reads the stream's header); ``None``: not read, or analysed
    #: before it was kept.
    interlaced_coding: bool | None = None
    bit_rate: int | None = None  # bits/s
    pixel_format: str | None = None
    display_aspect_ratio: str | None = None  # "16:9"
    #: Duration of the video stream itself (ms), when the file gives it: it can be shorter than
    #: that of the file (audio longer than the video). ``None``: unknown.
    duration_ms: int | None = None
    #: Where the picture ends (ms) on the clock of the chapter editor, when that is later than
    #: its duration: the picture comes after the start of the file (an MP4 whose picture starts
    #: a second after its sound). ``None``: the duration says it, or the analysis predates it
    #: (analyze the file again).
    end_ms: int | None = None

    @property
    def disc_scan(self) -> ScanType:
        """The scan type of the stream as a disc takes it: interlaced for one of progressive
        pictures coded as interlaced (:attr:`interlaced_coding`), which a copy takes as the
        1080i that the disc declares; else :attr:`scan_type`, which says what the pictures are
        (and so whether an encoding deinterlaces them).
        """
        return ScanType.INTERLACED if self.interlaced_coding else self.scan_type

    @property
    def may_be_psf(self) -> bool:
        """Whether the pictures, read as progressive, may be coded as interlaced all the same:
        H.264 of 1920×1080 at 25 or 29.97 a second, the format that a disc takes as 1080i only.
        The analysis reads the stream's header of those (:attr:`interlaced_coding`).
        """
        return (
            self.codec == "h264"
            and self.scan_type is ScanType.PROGRESSIVE
            and (self.width, self.height) == (1920, 1080)
            and self.frame_rate in (FPS_25, FPS_29_97)
        )

    @property
    def field_coding_unread(self) -> bool:
        """Whether the stream :attr:`may_be_psf` and its header was not read: analysed before the
        analysis read it, or it could not be read.
        """
        return self.may_be_psf and self.interlaced_coding is None


@dataclass(kw_only=True)
class AudioStreamInfo:
    index: int = 0
    codec: str = ""  # "ac3", "dts", "truehd", "pcm_s24le", "aac"…
    channels: int = 2
    sample_rate: int = 48000
    bit_rate: int | None = None
    language: str = "und"  # ISO 639-2 (3 letters)
    title: str = ""
    #: Codec variant according to ffprobe: "DTS-HD MA", "DTS-HD HRA", "DTS", "LC" (AAC)…
    profile: str | None = None
    #: Bits of a sample of the original sound (16, 24…), when the file says it: what keeping a
    #: lossless track as LPCM needs. ``None``: not said, or the analysis predates it (schema 5,
    #: optional: analyze the file again).
    bit_depth: int | None = None
    #: Name that ffprobe gives the arrangement of the channels ("stereo", "5.1(side)", "7.1"…);
    #: ``None``: it says none ("unknown"), or the analysis predates it.
    channel_layout: str | None = None

    def __post_init__(self) -> None:
        # The analysis never gives less (encoders/ffprobe.py); a project file could.
        if self.channels < 1 or self.sample_rate < 1:
            raise ValueError(tr("AudioStreamInfo : canaux et fréquence doivent être ≥ 1"))


@dataclass(kw_only=True)
class SubtitleStreamInfo:
    index: int = 0
    codec: str = ""  # "hdmv_pgs_subtitle", "subrip", "ass"…
    language: str = "und"
    title: str = ""
    forced: bool = False


@dataclass(kw_only=True)
class SourceChapter:
    """Chapter already present in the source file (MKV, MP4…), proposed on import."""

    time_ms: int = 0
    title: str = ""


@dataclass(kw_only=True)
class MediaInfo:
    """Result of the analysis of a source video file."""

    path: Path
    container: str | None = None
    duration_ms: int = 0
    size_bytes: int | None = None
    video: VideoStreamInfo | None = None
    audio: list[AudioStreamInfo] = field(default_factory=list)
    subtitles: list[SubtitleStreamInfo] = field(default_factory=list)
    chapters: list[SourceChapter] = field(default_factory=list)
