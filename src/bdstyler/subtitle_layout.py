"""Where a block of subtitle lines goes in the picture: the one layout of both renderers.

The renderer with Qt (``gui/subtitle_raster.py``) and the one without (``raster/subtitles.py``)
both ask this module for the width a line may take and for the top of a block and the left edge of
each of its rows, so that they cannot disagree on a place. Leaf module, like ``subtitles.py``: no
Qt, and nothing of the project at run time.

A block that has no :class:`Place` is where every disc has always put it: the bottom, the middle or
the top margin of the style, and each row left, centered or right in the text area between the side
margins (the expressions below are those of the renderers before they shared them, and the same
numbers come out of them).

A block that has a place comes from an ASS or SSA file whose styles the track keeps (release 1.5.0,
EXPERIMENTAL). The place is in **fractions of the script's picture** (the margins and the point of
the file divided by its ``PlayResX`` and ``PlayResY``), and the renderer multiplies them by the
frame of the disc, so a script made for 384 × 288 lands the same way on 1920 × 1080 and on
1280 × 720:

* **margins**: the margins of the file say how far the text stays from an edge, and the look of the
  disc is a minimum: the text area never gets nearer to an edge than the margins of the style, which
  hold the safe area of the title and the padding of the box. The edge of the box therefore sits at
  the larger of the margin of the file and the nominal margin of the disc. The middle alignments
  (4 to 6) have no vertical margin, as in libass. A left or centered row is placed in the area
  between the margins;
* **a point** (``\\pos``): the anchor of the alignment (left, center or right of each row; bottom,
  middle or top of the block) is put on the point, and the block is then moved into the safe
  rectangle that the margins of the style leave, the left and the top winning when it is too wide or
  too high for it. libass itself does not move a text that is near an edge.

Several blocks at the same alignment but not the same place are drawn over each other: libass moves
colliding lines apart, this does not.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from bdstyler.subtitles import SubtitleStyle

__all__ = ["MIN_AREA", "Place", "block_origin", "text_width"]

#: The least share of the frame's width that the text area keeps, whatever the margins of a file
#: say (a margin of 90 % of the picture would leave no room to write): each side may take at most
#: the share of the frame that remains to make this.
MIN_AREA = 0.2


@dataclass(frozen=True, slots=True)
class Place:
    """Where a cue sits, in fractions of the script's picture: ``left`` and ``right`` the margins
    (from the left and the right edge, a share of the width), ``vertical`` the margin of the
    alignment (from the bottom edge for a bottom one, from the top edge for a top one, a share of
    the height), ``point`` the ``(x, y)`` of a ``\\pos`` (shares of the width and of the height),
    ``None`` for a cue that has none.
    """

    left: float = 0.0
    right: float = 0.0
    vertical: float = 0.0
    point: tuple[float, float] | None = None


def text_width(place: Place | None, style: SubtitleStyle) -> float:
    """The width that a line of the block may take before it is split between two words."""
    if place is None:
        return style.frame_width - 2 * style.margin_side
    left, right = _gaps(place, style)
    return style.frame_width - left - right


def block_origin(
    alignment: int,
    place: Place | None,
    style: SubtitleStyle,
    widths: Sequence[float],
    height: float,
) -> tuple[float, list[float]]:
    """The top of a block ``height`` high whose rows are ``widths`` wide, and the left edge of each
    row: the block of ``alignment`` (numeric keypad, 1 to 9) of a cue that is at ``place``.
    """
    vertical = (alignment - 1) // 3  # 0 bottom, 1 middle, 2 top
    horizontal = (alignment - 1) % 3  # 0 left, 1 center, 2 right
    frame_width, frame_height = style.frame_width, style.frame_height
    if place is None:
        top = (
            frame_height - style.margin_bottom - height,
            (frame_height - height) / 2,
            float(style.margin_top),
        )[vertical]
        return top, [
            (
                float(style.margin_side),
                (frame_width - width) / 2,
                frame_width - style.margin_side - width,
            )[horizontal]
            for width in widths
        ]
    if place.point is None:
        left, right = _gaps(place, style)
        edge = frame_height * place.vertical + style.box
        top = (frame_height - edge - height, (frame_height - height) / 2, edge)[vertical]
        area = frame_width - left - right
        lefts = [
            (left, left + (area - width) / 2, left + area - width)[horizontal] for width in widths
        ]
        # the margins of the disc are a minimum; a margin of the file may exceed the frame
        return _inside(top, lefts, widths, height, style)
    x, y = place.point[0] * frame_width, place.point[1] * frame_height
    top = (y - height, y - height / 2, y)[vertical]
    lefts = [(x, x - width / 2, x - width)[horizontal] for width in widths]
    return _inside(top, lefts, widths, height, style)


def _gaps(place: Place, style: SubtitleStyle) -> tuple[float, float]:
    """How far the text area keeps from the left and from the right edge: the margins of the file
    (the box grows outward from the text, so it is added), never less than the style's, and never so
    much that less than :data:`MIN_AREA` of the width is left.
    """
    most = (1 - MIN_AREA) / 2 * style.frame_width
    left = max(float(style.margin_side), place.left * style.frame_width + style.box)
    right = max(float(style.margin_side), place.right * style.frame_width + style.box)
    return min(left, most), min(right, most)


def _inside(
    top: float, lefts: list[float], widths: Sequence[float], height: float, style: SubtitleStyle
) -> tuple[float, list[float]]:
    """The block moved, as little as possible, into the rectangle that the margins of the style
    leave: when it does not fit, its left and its top stay in.
    """
    low, high = style.margin_side, style.frame_width - style.margin_side
    left = min(lefts, default=0.0)
    right = max((x + width for x, width in zip(lefts, widths, strict=True)), default=0.0)
    shift = 0.0
    if right > high:
        shift = high - right
    if left + shift < low:
        shift = low - left
    ceiling, floor = style.margin_top, style.frame_height - style.margin_bottom
    lift = 0.0
    if top + height > floor:
        lift = floor - (top + height)
    if top + lift < ceiling:
        lift = ceiling - top
    return top + lift, [x + shift for x in lefts]
