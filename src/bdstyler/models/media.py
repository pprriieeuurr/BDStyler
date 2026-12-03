"""Description des médias sources (résultat d'une analyse ffprobe).

Ces classes ne font que *décrire* un fichier ; l'analyse elle-même (appel à
``ffprobe``) et le contrôle de conformité Blu-ray vivent respectivement dans
``bdstyler.encoders.ffprobe`` et ``bdstyler.core.compliance`` (à venir).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from fractions import Fraction
from pathlib import Path

from bdstyler.i18n import tr

from .enums import ScanType


@dataclass(frozen=True, slots=True)
class FrameRate:
    """Cadence exacte sous forme de fraction (23.976 = 24000/1001, pas 23.976 flottant)."""

    numerator: int
    denominator: int = 1

    def __post_init__(self) -> None:
        if self.numerator <= 0 or self.denominator <= 0:
            raise ValueError(tr("FrameRate : numérateur et dénominateur doivent être > 0"))
        divisor = math.gcd(self.numerator, self.denominator)
        if divisor > 1:  # forme canonique : 48000/2002 == 24000/1001
            object.__setattr__(self, "numerator", self.numerator // divisor)
            object.__setattr__(self, "denominator", self.denominator // divisor)

    @property
    def value(self) -> float:
        return self.numerator / self.denominator

    @property
    def label(self) -> str:
        """Libellé usuel (« 23.976 », « 29.97 »…), sinon la valeur à 3 décimales."""
        return _LABELS.get(self, f"{self.value:.3f}")

    @classmethod
    def parse(cls, text: str) -> FrameRate:
        """Analyse « 24000/1001 », « 25 » ou « 23.976 » (recolle sur une cadence standard)."""
        try:
            fraction = Fraction(text.strip())
        except (ValueError, ZeroDivisionError) as exc:
            raise ValueError(tr("Cadence invalide : {text!r}").format(text=text)) from exc
        if fraction <= 0:
            raise ValueError(tr("Cadence invalide : {text!r}").format(text=text))
        return cls(fraction.numerator, fraction.denominator).snapped()

    def snapped(self, tolerance: float = 0.01) -> FrameRate:
        """Cadence standard la plus proche à ``tolerance`` fps près, sinon ``self``."""
        best = min(STANDARD_FRAME_RATES, key=lambda rate: abs(rate.value - self.value))
        return best if abs(best.value - self.value) <= tolerance else self


FPS_23_976 = FrameRate(24000, 1001)
FPS_24 = FrameRate(24)
FPS_25 = FrameRate(25)
FPS_29_97 = FrameRate(30000, 1001)
FPS_50 = FrameRate(50)
FPS_59_94 = FrameRate(60000, 1001)

#: Cadences reconnues à l'import (liste du cahier des charges).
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
    index: int = 0  # index du flux dans le fichier (ffprobe)
    codec: str = ""  # « h264 », « hevc », « mpeg2video », « vc1 »…
    profile: str | None = None
    level: str | None = None  # « 4.1 »
    width: int = 0
    height: int = 0
    frame_rate: FrameRate | None = None
    scan_type: ScanType = ScanType.PROGRESSIVE
    bit_rate: int | None = None  # bits/s
    pixel_format: str | None = None
    display_aspect_ratio: str | None = None  # « 16:9 »
    #: Durée du flux vidéo lui-même (ms), quand le fichier la donne : elle peut être plus courte
    #: que celle du fichier (son plus long que l'image). ``None`` : inconnue.
    duration_ms: int | None = None


@dataclass(kw_only=True)
class AudioStreamInfo:
    index: int = 0
    codec: str = ""  # « ac3 », « dts », « truehd », « pcm_s24le », « aac »…
    channels: int = 2
    sample_rate: int = 48000
    bit_rate: int | None = None
    language: str = "und"  # ISO 639-2 (3 lettres)
    title: str = ""
    #: Variante du codec selon ffprobe : « DTS-HD MA », « DTS-HD HRA », « DTS », « LC » (AAC)…
    profile: str | None = None


@dataclass(kw_only=True)
class SubtitleStreamInfo:
    index: int = 0
    codec: str = ""  # « hdmv_pgs_subtitle », « subrip », « ass »…
    language: str = "und"
    title: str = ""
    forced: bool = False


@dataclass(kw_only=True)
class SourceChapter:
    """Chapitre déjà présent dans le fichier source (MKV, MP4…), proposé à l'import."""

    time_ms: int = 0
    title: str = ""


@dataclass(kw_only=True)
class MediaInfo:
    """Résultat de l'analyse d'un fichier vidéo source."""

    path: Path
    container: str | None = None
    duration_ms: int = 0
    size_bytes: int | None = None
    video: VideoStreamInfo | None = None
    audio: list[AudioStreamInfo] = field(default_factory=list)
    subtitles: list[SubtitleStreamInfo] = field(default_factory=list)
    chapters: list[SourceChapter] = field(default_factory=list)
