"""The formats of the qualification disc made with ``--copy [FORMAT]`` (since 1.3.0).

A disc made with ``--copy`` has a bonus whose video is **copied** onto the disc as it is, without
being encoded again (``EncodingMode.REMUX``, experimental). Until 1.3.0 the only video that a copy
accepted was 1080p at 23.976; the table of what it accepts (``bdstyler.bdmv.copy_rules``) has a row
for each format since, and this module makes one **variant** of the disc from each row: the
bonus is of that format, and so is the disc (its video format, its rate), so that a player can be
shown each of them. The table is the only list of the formats: a row that is added to it has its
variant, and a test fails if the document that says how to judge it does not.

A variant is named by its row: ``1080p23.976`` (the bonus that every ``--copy`` disc has had),
``1440x1080p23.976`` (anamorphic: pixels 4:3, a 16:9 picture), ``1080i25``, ``1080i29.97``,
``720p23.976``, ``720p50`` and ``720p59.94``. **None of them but the first was played by a
player**: the others are experimental, and the sheet of their discs says "not tried on a player
yet". This module only *describes* (the formats and the texts that ffmpeg is given); the media,
the judges and the sheet are ``tools/qualification_copy.py``'s. Pure: neither Qt nor processes.
"""

from __future__ import annotations

from dataclasses import dataclass

from bdstyler.bdmv.copy_rules import COPY_RULES, CopyRule
from bdstyler.core.video_format import apply_video_format
from bdstyler.models import FrameRate, Project, ScanType, VideoFormat

__all__ = [
    "DEFAULT",
    "KEYS",
    "VARIANTS",
    "CopyVariant",
    "chosen",
    "ffmpeg_rate",
    "key_of",
    "variant",
]

#: The variant that ``--copy`` makes when no format is named, and that ``copy_bonus=True`` is: the
#: bonus of every disc that a player has played (docs/QUALIFICATION.md, G1 to G3).
DEFAULT = "1080p23.976"


def ffmpeg_rate(rate: FrameRate) -> str:
    """``rate`` as ffmpeg writes it: ``25``, ``24000/1001``."""
    if rate.denominator == 1:
        return str(rate.numerator)
    return f"{rate.numerator}/{rate.denominator}"


def key_of(rule: CopyRule) -> str:
    """What names the variant of ``rule`` on the command line and in the checklist: its height,
    ``p`` or ``i``, its rate, and its width first when it is not the one of its format (1920 for
    1080, 1280 for 720): ``1080p23.976``, ``1440x1080p23.976``, ``1080i25``, ``720p59.94``.
    """
    width, height = rule.size
    wide = "" if rule.size == rule.video_format.size else f"{width}x"
    scan = "i" if rule.scan is ScanType.INTERLACED else "p"
    return f"{wide}{height}{scan}{rule.rate.label}"


@dataclass(frozen=True, slots=True)
class CopyVariant:
    """A disc whose bonus is copied, in the format of ``rule``."""

    rule: CopyRule

    @property
    def key(self) -> str:
        return key_of(self.rule)

    @property
    def video_format(self) -> VideoFormat:
        """The format of the whole disc: its menus, its movie, its bonus."""
        return self.rule.video_format

    @property
    def rate(self) -> FrameRate:
        """The rate of the disc, and of every video on it."""
        return self.rule.rate

    @property
    def size(self) -> tuple[int, int]:
        """The size of the picture of the bonus, after cropping."""
        return self.rule.size

    @property
    def frame(self) -> tuple[int, int]:
        """The size of the picture of the disc (the movie's): that of its video format. It is the
        size of the bonus except for the anamorphic one (1440 x 1080 on a 1080 disc).
        """
        return self.rule.video_format.size

    @property
    def interlaced(self) -> bool:
        return self.rule.scan is ScanType.INTERLACED

    @property
    def rate_text(self) -> str:
        """The rate of the disc as ffmpeg writes it."""
        return ffmpeg_rate(self.rate)

    @property
    def field_rate_text(self) -> str:
        """Twice the rate of the disc: the pictures of an interlaced bonus are woven from two
        pictures of a source at that rate.
        """
        return ffmpeg_rate(FrameRate(2 * self.rate.numerator, self.rate.denominator))


#: Every variant, by its key, in the order of the table.
VARIANTS: dict[str, CopyVariant] = {key_of(rule): CopyVariant(rule) for rule in COPY_RULES}
KEYS: tuple[str, ...] = tuple(VARIANTS)


def variant(key: str) -> CopyVariant:
    """The variant named ``key``; ``ValueError`` (that lists the formats) if there is none."""
    try:
        return VARIANTS[key]
    except KeyError:
        raise ValueError(
            f"unknown format of copy {key!r}: the formats are {', '.join(KEYS)}"
        ) from None


def chosen(copy_bonus: bool, key: str | None, *, alone: bool) -> CopyVariant | None:
    """The variant that ``build_project`` is asked for, ``None`` for none: ``copy_bonus`` is the
    default variant, ``key`` names one (``ValueError`` if it names none, or if both are given).
    ``alone``: the project has something that a variant other than the default does not go with
    (the default one has always gone with a music and an interlaced source).
    """
    if copy_bonus:
        if key is not None:
            raise ValueError("copy_bonus and copy_variant ask for the same thing: give one of them")
        key = DEFAULT
    if key is None:
        return None
    found = variant(key)
    if found.key != DEFAULT and alone:
        raise ValueError(
            f"a copy of {found.key} does not go with music, an interlaced source, fields, a"
            " cadence, a kept sound, a loudness setting or another video format: it is tried alone"
        )
    return found


def configure(project: Project, found: CopyVariant) -> None:
    """The disc of ``project`` is the disc of ``found``: of its video format (a 720p disc has its
    menus converted as ``--video-format 720`` does) and of its rate.
    """
    if found.video_format is not project.disc.video_format:
        apply_video_format(project, found.video_format)
    project.disc.frame_rate = found.rate
