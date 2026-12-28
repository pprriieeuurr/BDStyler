"""What the copy of a video accepts: one table, a row for each format, rate and scan type.

A video can go onto the disc without being encoded again (``EncodingMode.REMUX``, **experimental**)
only if its stream already holds to what BDStyler's own encoding writes for that disc. Those
rules were spread over the analysis (``compliance.check_copy``), the examination of the clip
(``video_copy.copy_problems``) and the plan; they are here, once, and each of these readers —
the plan, the report of the analysis, the writer, the qualification tool — takes its numbers and
the list of the formats it names in its refusals from this table.

Where each column comes from. **None of them comes from the specification.** The formats are
those of docs/BLURAY_MENUS.md §8 that ``bdmvkit`` declares; the other numbers were *measured on
the branch's own encode*: what ``bdmvkit.encode.video_args`` and ``bdmv.disc_720.video_args``
make x264 write (its Blu-ray settings, "bluray-compat"), read back from the SPS of real clips.
Nothing here was played by a player except 1080p at 23.976 (docs/QUALIFICATION.md, G1 to G3):
every other row is **experimental**. A stricter rule only costs a re-encode, a looser one could
cost a disc that does not play.

* ``video_format``, ``size``, ``rate``, ``scan``: the formats of docs/BLURAY_MENUS.md §8 that
  ``bdmvkit`` 0.8.0 declares for a clip (``formats.FORMATS``: 1080p at 23.976, and 1080i at 25
  and 29.97; ``formats.FORMATS_720``: 720p at 23.976, 50 and 59.94). The disc declares one
  format for all its titles, and the rate of the disc is the rate of the stream: a title of
  another format is refused, not converted. There is **no row at 24 images a second**:
  ``bdmvkit`` has no (24, 1) entry, ``Disc.add_title`` refuses it. The scan type is that of the
  stream's coding (``VideoStreamInfo.disc_scan``): progressive pictures coded as interlaced
  (PsF, x264's ``fake-interlaced``, which BDStyler's own 25 and 29.97 discs are) are of an
  interlaced row.
* ``sar``: the shape of the pixels. 1 to 1 for the formats of the specification; 4 to 3 for the
  anamorphic 1440×1080 (docs/BLURAY_MENUS.md §8), which is shown at 1440 × 4/3 = 1920 pixels
  across and is therefore a 16:9 picture on a disc that stays declared 1080.
* ``max_refs``: the reference frames that a decoder of level 4.1 holds at 1920×1080, the
  largest picture of the table (``MaxDpbMbs`` 32768 for 8160 macroblocks: 4 frames; it holds 5
  at 1440×1080 and 9 at 1280×720). Kept for every row because a stricter rule costs only a
  re-encode. x264 does not clamp it itself: with ``ref=16`` it writes 5 at every format, which
  was measured.
* ``min_slices``, ``max_level_idc``: measured — ``slices=4`` and High at level 4.1 are what
  ``bdmvkit.encode.video_args`` and ``disc_720.video_args`` make x264 write at every format.
* ``key_pictures``: the same measurement, ``keyint=round(rate)``: a key picture every second.
* ``pic_struct_required``: of the interlaced rows only. Measured: the encoding of a 25 or 29.97
  disc (``fake-interlaced=1:pic-struct=1``, and the native fields, ``tff=1:pic-struct=1``) writes
  the ``pic_struct`` of each picture, and the copy asks the same of what it takes.

The rest of what the copy asks of a stream does not depend on the format and stays in
``video_copy``: the profile, the 4:2:0 chroma in 8 bits, the B pictures, the HRD.

**Beyond the standard** (:data:`OFF_STANDARD_RULES`): 1080p at 50 and 59.94 pictures a second,
level 4.2 at most, which cameras and phones record and the standard has no place for (it has 720p
at those rates, and 1080i at 25 and 29.97). Only a copy that the user forces may take them: they
are not rows of :data:`COPY_RULES`, so no check lists them among the formats of a disc (a forced
copy of one onto a 720 disc is told that a 1080 disc takes it,
:func:`~bdstyler.bdmv.plan.copy_refusals`). Their clip and their PlayList declare 1080p and their
own rate; the other
titles, the menus and the index of the disc keep the disc's (:mod:`bdstyler.bdmv.off_standard`).
Nothing was tried on a player.

**Progressive pictures at 25 and 29.97** (:func:`forced_interlaced_rule`): 1920×1080 coded in
progressive frames, which the standard has no place for either (it has 1080i only at these
rates). Only a copy that the user forces may take them, onto a 1080 disc at their rate: the
stream stays as it is, and its clip and its PlayList declare 1080p, as those of the copies at 50
and 59.94 do, the rest of the disc staying 1080i. Nothing was tried on a player.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace
from fractions import Fraction

from bdstyler.i18n import tr
from bdstyler.models import (
    FPS_23_976,
    FPS_25,
    FPS_29_97,
    FPS_50,
    FPS_59_94,
    FrameRate,
    ScanType,
    VideoFormat,
    VideoStreamInfo,
)

__all__ = [
    "COPY_RULES",
    "OFF_STANDARD_RULES",
    "CopyRule",
    "admitted_formats",
    "describe",
    "describe_copy",
    "describe_disc",
    "describe_sizes",
    "forced_interlaced_rule",
    "has_rule_at",
    "off_standard_rule",
    "off_standard_rules",
    "rule_for",
    "rule_of",
    "rule_on_some_disc",
    "rules_for",
]

_SQUARE = (1, 1)
_ANAMORPHIC = (4, 3)


@dataclass(frozen=True, slots=True)
class CopyRule:
    """What the video of a title must be to go onto a disc of ``video_format`` at ``rate``
    without being encoded again (see the module's docstring for where each number comes from).
    """

    video_format: VideoFormat
    #: Width and height of the picture shown, after cropping.
    size: tuple[int, int]
    rate: FrameRate
    scan: ScanType
    #: Sample aspect ratio (width, height) of the pixels.
    sar: tuple[int, int]
    max_refs: int = 4
    min_slices: int = 4
    max_level_idc: int = 41  # ten times the level: 41 for 4.1

    @property
    def key_pictures(self) -> int:
        """A key picture at least every this many pictures: a second of the video."""
        return round(self.rate.value)

    @property
    def pic_struct_required(self) -> bool:
        """The stream must say, picture by picture, which fields it holds (interlaced rows)."""
        return self.scan is ScanType.INTERLACED

    @property
    def square_pixels(self) -> bool:
        """The pixels are square (every row but the anamorphic 1440×1080)."""
        return self.sar == _SQUARE

    @property
    def display_ratio(self) -> Fraction:
        """Shape of the picture as it is shown: the size times the shape of its pixels."""
        return Fraction(self.size[0] * self.sar[0], self.size[1] * self.sar[1])


#: The rows, in the order in which the formats are listed to the user.
COPY_RULES: tuple[CopyRule, ...] = (
    # A 1080 disc at 23.976: 1080p (bdmvkit's video_format 6), whole or anamorphic.
    CopyRule(VideoFormat.HD_1080, (1920, 1080), FPS_23_976, ScanType.PROGRESSIVE, _SQUARE),
    CopyRule(VideoFormat.HD_1080, (1440, 1080), FPS_23_976, ScanType.PROGRESSIVE, _ANAMORPHIC),
    # A 1080 disc at 25 or 29.97: 1080i (video_format 4), the only format bdmvkit declares there.
    CopyRule(VideoFormat.HD_1080, (1920, 1080), FPS_25, ScanType.INTERLACED, _SQUARE),
    CopyRule(VideoFormat.HD_1080, (1920, 1080), FPS_29_97, ScanType.INTERLACED, _SQUARE),
    # A 720 disc (video_format 5): 1280×720 progressive at each of the rates bdmvkit declares.
    CopyRule(VideoFormat.HD_720, (1280, 720), FPS_23_976, ScanType.PROGRESSIVE, _SQUARE),
    CopyRule(VideoFormat.HD_720, (1280, 720), FPS_50, ScanType.PROGRESSIVE, _SQUARE),
    CopyRule(VideoFormat.HD_720, (1280, 720), FPS_59_94, ScanType.PROGRESSIVE, _SQUARE),
)

#: What a forced copy may put on a 1080 disc beyond the standard (see the module's docstring): the
#: rows are not the disc's rate, and the level is the one that the pictures need, 4.2.
OFF_STANDARD_RULES: tuple[CopyRule, ...] = tuple(
    CopyRule(
        VideoFormat.HD_1080,
        (1920, 1080),
        rate,
        ScanType.PROGRESSIVE,
        _SQUARE,
        max_level_idc=42,
    )
    for rate in (FPS_50, FPS_59_94)
)


def rules_for(video_format: VideoFormat, rate: FrameRate | None = None) -> tuple[CopyRule, ...]:
    """The rows of a disc of ``video_format`` (at ``rate``, if it is given)."""
    return tuple(
        rule
        for rule in COPY_RULES
        if rule.video_format is video_format and (rate is None or rule.rate == rate)
    )


def rule_for(
    video_format: VideoFormat,
    rate: FrameRate,
    size: tuple[int, int],
    scan: ScanType | None = None,
) -> CopyRule | None:
    """The row for a picture of ``size`` (and of ``scan``, if it is given) on a disc of
    ``video_format`` at ``rate``; ``None``: there is none. The rows of a format and a rate differ
    by their size today, and the scan type is the other thing that tells them apart.
    """
    return next(
        (
            rule
            for rule in rules_for(video_format, rate)
            if rule.size == size and (scan is None or rule.scan is scan)
        ),
        None,
    )


def rule_of(video: VideoStreamInfo, video_format: VideoFormat) -> CopyRule | None:
    """The row that ``video``, as the analysis describes it, is on a disc of ``video_format``:
    H.264 of the size, the scan type and the rate of a row; ``None``: it is none of them. The
    scan type is the one that a disc takes the stream in (``VideoStreamInfo.disc_scan``): one of
    progressive pictures coded as interlaced (PsF) is of an interlaced row.
    """
    if video.codec != "h264" or video.frame_rate is None:
        return None
    size = (video.width, video.height)
    return rule_for(video_format, video.frame_rate, size, video.disc_scan)


def off_standard_rules(
    video_format: VideoFormat, rate: FrameRate | None = None
) -> tuple[CopyRule, ...]:
    """The rows of :data:`OFF_STANDARD_RULES` of a disc of ``video_format`` (at ``rate``, the rate
    of the title, if it is given): none for a 720 disc.
    """
    return tuple(
        rule
        for rule in OFF_STANDARD_RULES
        if rule.video_format is video_format and (rate is None or rule.rate == rate)
    )


def off_standard_rule(video: VideoStreamInfo, video_format: VideoFormat) -> CopyRule | None:
    """The row of :data:`OFF_STANDARD_RULES` that ``video``, as the analysis describes it, is on a
    disc of ``video_format``: H.264 of the size, the scan type and the rate of one; ``None``: none.
    Only a copy that the user forces may take it, the analysis judging the rest
    (:func:`~bdstyler.bdmv.compliance.check_copy`).
    """
    if video.codec != "h264" or video.frame_rate is None:
        return None
    size = (video.width, video.height)
    return next(
        (
            rule
            for rule in off_standard_rules(video_format, video.frame_rate)
            if rule.size == size and rule.scan is video.scan_type
        ),
        None,
    )


def forced_interlaced_rule(video: VideoStreamInfo, video_format: VideoFormat) -> CopyRule | None:
    """The interlaced row whose disc takes a copy of ``video`` that the user forces: H.264 of
    1920×1080 whose pictures are progressive, and coded so, at 25 or 29.97 a second, which the
    standard has no place for (issue of the forum: a camera or an export at 1080p25). The stream
    stays as it is, its progressive pictures coded in frames, and its title is declared 1080p
    (:mod:`bdstyler.bdmv.off_standard`), the rest of the disc 1080i. ``None``: it is not one (a
    stream coded as interlaced, PsF, is a row of its own: :func:`rule_of`).
    """
    if video.codec != "h264" or video.frame_rate is None:
        return None
    if video.disc_scan is not ScanType.PROGRESSIVE:
        return None
    size = (video.width, video.height)
    return rule_for(video_format, video.frame_rate, size, ScanType.INTERLACED)


def rule_on_some_disc(video: VideoStreamInfo) -> CopyRule | None:
    """The row, on whatever disc has one, that ``video`` is: H.264 of the size, the scan type and
    the rate of a row; ``None``: no disc takes it as it is. It is the disc to choose (its format
    and its rate) for a video that the disc of the project cannot copy because it is another.
    """
    if video.codec != "h264" or video.frame_rate is None:
        return None
    size = (video.width, video.height)
    return next(
        (
            rule
            for rule in COPY_RULES
            if rule.size == size and rule.rate == video.frame_rate and rule.scan is video.disc_scan
        ),
        None,
    )


def describe_disc(rule: CopyRule) -> str:
    """The disc of a row, as the user knows it: "720p à 50 i/s", "1080i à 25 i/s"."""
    if rule.video_format is VideoFormat.HD_720:
        name = "720p"
    else:
        name = "1080i" if rule.scan is ScanType.INTERLACED else "1080p"
    return tr("{shape} à {rates} i/s").format(shape=name, rates=rule.rate.label)


def has_rule_at(rate: FrameRate) -> bool:
    """Whether a row of any format is at ``rate``; if none is, no disc declares that rate (24
    images a second: ``bdmvkit`` has no format for it), whatever the video is made of.
    """
    return any(rule.rate == rate for rule in COPY_RULES)


def describe(rule: CopyRule) -> str:
    """The format of ``rule`` in words: "1920×1080 progressif à 23.976 i/s"."""
    return _phrase(rule, [rule.rate])


def describe_copy(video: VideoStreamInfo, video_format: VideoFormat) -> str:
    """The format in which ``video`` is copied onto a disc of ``video_format`` (:func:`describe`
    of its row, said to be beyond the standard for one of :data:`OFF_STANDARD_RULES` or of
    :func:`forced_interlaced_rule`, whose pictures are progressive; for a video whose header was
    not read, progressive or PsF); its size alone if it has none, for a video that a check let
    through all the same.
    """
    rule = rule_of(video, video_format)
    if rule is not None:
        if video.interlaced_coding:  # say what the pictures are, the disc's format being 1080i
            return tr("{format}, images progressives (PsF)").format(format=describe(rule))
        return describe(rule)
    beyond = off_standard_rule(video, video_format)
    if beyond is None and (rule := forced_interlaced_rule(video, video_format)) is not None:
        if video.field_coding_unread:  # progressive or PsF: only a new analysis tells
            shape = tr("{shape} à {rates} i/s").format(
                shape=f"{video.width}×{video.height}", rates=rule.rate.label
            )
            return tr("{format}, progressif ou PsF").format(format=shape)
        beyond = replace(rule, scan=ScanType.PROGRESSIVE)  # what its pictures are
    if beyond is not None:
        return tr("{format}, hors norme").format(format=describe(beyond))
    return f"{video.width}×{video.height}"


def admitted_formats(video_format: VideoFormat) -> str:
    """Every format that a disc of ``video_format`` copies, in words, one phrase for the rows that
    differ only by their rate: "1920×1080 entrelacé à 25 ou 29.97 i/s".
    """
    groups: dict[tuple[tuple[int, int], ScanType, tuple[int, int]], list[CopyRule]] = {}
    for rule in rules_for(video_format):
        groups.setdefault((rule.size, rule.scan, rule.sar), []).append(rule)
    return ", ".join(_phrase(rows[0], [rule.rate for rule in rows]) for rows in groups.values())


def describe_sizes(rules: Sequence[CopyRule]) -> str:
    """The sizes of ``rules`` in words, each once: "1920×1080", "1920×1080 ou 1440×1080"."""
    return _listed([f"{width}×{height}" for width, height in dict.fromkeys(r.size for r in rules)])


def _phrase(rule: CopyRule, rates: Sequence[FrameRate]) -> str:
    width, height = rule.size
    shape = [
        f"{width}×{height}",
        tr("entrelacé") if rule.scan is ScanType.INTERLACED else tr("progressif"),
    ]
    if rule.sar != _SQUARE:
        shape.append(tr("(pixels {ratio})").format(ratio=f"{rule.sar[0]}:{rule.sar[1]}"))
    return tr("{shape} à {rates} i/s").format(
        shape=" ".join(shape), rates=_listed([rate.label for rate in rates])
    )


def _listed(labels: Sequence[str]) -> str:
    """ "23.976", "25 ou 29.97", "23.976, 50 ou 59.94"."""
    if len(labels) == 1:
        return labels[0]
    return tr("{head} ou {last}").format(head=", ".join(labels[:-1]), last=labels[-1])
