"""Snapping of a dragged or resized box to lines: pure geometry, next to :mod:`.alignment`.

A box that is being moved is attracted by the lines that things leave on the menu: the edges
and the centre lines of the other elements, those of the frame, the guides and the safe areas.
Its own left, centre and right (and top, centre and bottom) are the features that the lines
attract; on each axis, the nearest line within the tolerance wins, and the box is moved to it.
Where no line is that close, the grid is the fallback.

Conventions, written once. Positions are in pixels of the menu and may be fractional: the
centre of an element of odd width lies on a half pixel. The tolerance is in menu pixels too:
the caller divides the pixels of the screen it wants by the zoom. The coordinate of a line is
``"x"`` for a vertical line (it fixes where something is along the horizontal axis: left,
centre or right) and ``"y"`` for a horizontal one; a vertical guide is an ``"x"`` line
(:class:`~bdstyler.models.guides.Guide`). :mod:`.alignment` names its axes otherwise
(``"horizontal"``: the direction along which elements are spread): do not mix them up.

What attracts (decided here, once): the visible elements, a locked one included (it is on the
screen and a good reference, though it does not move); a hidden element does not (it is not
seen, so the attraction would be a riddle); a guide only when the caller passes it.
"""

from __future__ import annotations

import math
from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum
from typing import Literal, NamedTuple

from ..models.elements import ElementBase
from ..models.enums import GuideOrientation
from ..models.geometry import Rect
from ..models.guides import Guide

__all__ = [
    "SAFE_AREA_MARGINS",
    "Box",
    "Coordinate",
    "Line",
    "LineSource",
    "Placement",
    "Snap",
    "element_lines",
    "frame_lines",
    "guide_lines",
    "safe_area_lines",
    "snap_axis",
    "snap_box",
    "snap_edges",
    "snapped_origin",
    "touching",
    "touching_edges",
]

#: Which coordinate a line fixes: ``"x"`` (a vertical line) or ``"y"`` (a horizontal one).
Coordinate = Literal["x", "y"]

#: Margins of the two safe areas, as a share of the width and of the height of the frame: the
#: action area (93 %) and the title area (90 %) of the broadcast standards. The editor draws
#: them (:class:`~bdstyler.gui.menu_editor.scene.MenuScene`) and snaps to them, from this.
SAFE_AREA_MARGINS = (0.035, 0.05)

#: Two positions that differ by less are the same: what floating point arithmetic leaves.
_EPSILON = 1e-9


class LineSource(StrEnum):
    """What a line comes from. The order is the priority when two lines are equally near."""

    GUIDE = "guide"
    ELEMENT = "element"
    FRAME = "frame"
    SAFE_AREA = "safe_area"


_RANK = {source: rank for rank, source in enumerate(LineSource)}


@dataclass(frozen=True, slots=True)
class Line:
    """A line that attracts: a vertical one (``axis == "x"``) at ``position`` or a horizontal."""

    axis: Coordinate
    position: float
    source: LineSource


class Box(NamedTuple):
    """A rectangle at any position, whole pixels or not: a box that is being dragged."""

    x: float
    y: float
    width: float
    height: float


class Snap(NamedTuple):
    """How far a box moves to meet the lines, and the lines it meets."""

    dx: float
    dy: float
    lines: tuple[Line, ...]


class Placement(NamedTuple):
    """Where a box goes (the position of its corner, in whole pixels) and the lines it meets."""

    x: int
    y: int
    lines: tuple[Line, ...]


# --------------------------------------------------------------------------- #
# The lines
# --------------------------------------------------------------------------- #
def element_lines(elements: Iterable[ElementBase], exclude_ids: Iterable[str] = ()) -> list[Line]:
    """The lines of the visible elements except ``exclude_ids`` (those that move): left, centre
    and right for ``"x"``, top, centre and bottom for ``"y"``.

    They are those of the box by which the element is placed (``extent``): its rectangle, but the
    box it fills for a shape turned a quarter turn. A locked element counts, a hidden one does
    not. A line that several elements share is given once.
    """
    excluded = set(exclude_ids)
    lines: dict[Line, None] = {}
    for element in elements:
        if not element.visible or element.id in excluded:
            continue
        box = element.extent
        for position in (box.x, box.x + box.width / 2, box.right):
            lines[Line("x", position, LineSource.ELEMENT)] = None
        for position in (box.y, box.y + box.height / 2, box.bottom):
            lines[Line("y", position, LineSource.ELEMENT)] = None
    return list(lines)


def frame_lines(width: float, height: float) -> list[Line]:
    """The edges and the centre lines of the frame of a menu of this size."""
    return [Line("x", position, LineSource.FRAME) for position in (0, width / 2, width)] + [
        Line("y", position, LineSource.FRAME) for position in (0, height / 2, height)
    ]


def guide_lines(guides: Iterable[Guide], width: float, height: float) -> list[Line]:
    """The lines of the guides that are in the frame (edges included); the others, which the
    editor does not show, attract nothing.
    """
    lines: list[Line] = []
    for guide in guides:
        vertical = guide.orientation is GuideOrientation.VERTICAL
        if 0 <= guide.position <= (width if vertical else height):
            lines.append(Line("x" if vertical else "y", guide.position, LineSource.GUIDE))
    return lines


def safe_area_lines(width: float, height: float) -> list[Line]:
    """The lines of the two safe areas (:data:`SAFE_AREA_MARGINS`) of a frame of this size:
    four lines for each.
    """
    lines: list[Line] = []
    for margin in SAFE_AREA_MARGINS:
        for position in (width * margin, width - width * margin):
            lines.append(Line("x", position, LineSource.SAFE_AREA))
        for position in (height * margin, height - height * margin):
            lines.append(Line("y", position, LineSource.SAFE_AREA))
    return lines


# --------------------------------------------------------------------------- #
# Snapping
# --------------------------------------------------------------------------- #
def snap_axis(
    features: Iterable[float], lines: Iterable[Line], tolerance: float
) -> tuple[float, tuple[Line, ...]]:
    """How far to move along one axis for the nearest line to meet one of the ``features``.

    ``lines`` are those of this axis only. A line attracts a feature that is at most
    ``tolerance`` away (that far included). Of two equally near, the one with the higher
    priority wins (:class:`LineSource`), then the lower position, then the move toward the
    start of the axis.

    Returns the offset and every line that the features meet once moved by it (the winner, and
    those that happen to coincide with it); ``(0.0, ())`` if no line is near enough.
    """
    positions = list(features)
    candidates = list(lines)
    best: tuple[float, int, float, float] | None = None
    for feature in positions:
        for line in candidates:
            offset = line.position - feature
            if abs(offset) > tolerance + _EPSILON:
                continue
            key = (round(abs(offset), 6), _RANK[line.source], line.position, offset)
            if best is None or key < best:
                best = key
    if best is None:
        return 0.0, ()
    offset = best[3]
    met = {
        line
        for feature in positions
        for line in candidates
        if abs(line.position - feature - offset) <= 1e-6
    }
    return offset, tuple(sorted(met, key=lambda line: (_RANK[line.source], line.position)))


def snap_edges(
    xs: Iterable[float], ys: Iterable[float], lines: Iterable[Line], tolerance: float
) -> Snap:
    """:func:`snap_axis` on both axes: ``xs`` and ``ys`` are the features along each, whatever
    they are (the moving edges of a box that is being resized, say). ``lines`` are all the lines.
    """
    vertical, horizontal = _by_axis(lines)
    dx, hit_x = snap_axis(xs, vertical, tolerance)
    dy, hit_y = snap_axis(ys, horizontal, tolerance)
    return Snap(dx, dy, hit_x + hit_y)


def snap_box(box: Box | Rect, lines: Iterable[Line], tolerance: float) -> Snap:
    """:func:`snap_edges` for a box that is moved: its left, centre and right, its top, centre
    and bottom. The axes are independent: the box can meet a line along one and not the other.
    """
    return snap_edges(_xs(box), _ys(box), lines, tolerance)


def snapped_origin(
    box: Box | Rect, lines: Iterable[Line], tolerance: float, grid: float | None
) -> Placement:
    """Where the corner of ``box`` goes: to the nearest line within the tolerance, and where
    there is none along an axis, to the nearest point of the grid (``grid`` pixels; ``None``: no
    grid, the nearest pixel).

    The line wins over the grid, along each axis on its own. The corner is a whole number of
    pixels, so a centre line that falls between two pixels is met to within half a pixel.
    """
    vertical, horizontal = _by_axis(lines)
    dx, hit_x = snap_axis(_xs(box), vertical, tolerance)
    dy, hit_y = snap_axis(_ys(box), horizontal, tolerance)
    x = _whole(box.x + dx) if hit_x else _grid_point(box.x, grid)
    y = _whole(box.y + dy) if hit_y else _grid_point(box.y, grid)
    return Placement(x, y, hit_x + hit_y)


def touching(box: Box | Rect, lines: Iterable[Line], epsilon: float = 0.5) -> tuple[Line, ...]:
    """The lines that a box lies on: those within ``epsilon`` of its left, centre or right (top,
    centre or bottom) — what the editor draws once the box is where it is going.
    """
    return touching_edges(_xs(box), _ys(box), lines, epsilon)


def touching_edges(
    xs: Iterable[float], ys: Iterable[float], lines: Iterable[Line], epsilon: float = 0.5
) -> tuple[Line, ...]:
    """:func:`touching` for whatever features there are (the moving edges of a box that is being
    resized, say): the lines within ``epsilon`` of one of the ``xs``, for a vertical line, or of
    the ``ys``.
    """
    features = {"x": tuple(xs), "y": tuple(ys)}
    met = {
        line
        for line in lines
        if any(
            abs(line.position - feature) <= epsilon + _EPSILON for feature in features[line.axis]
        )
    }
    return tuple(sorted(met, key=lambda line: (line.axis, _RANK[line.source], line.position)))


def _by_axis(lines: Iterable[Line]) -> tuple[list[Line], list[Line]]:
    """The vertical lines, and the horizontal ones."""
    candidates = list(lines)
    return (
        [line for line in candidates if line.axis == "x"],
        [line for line in candidates if line.axis == "y"],
    )


def _xs(box: Box | Rect) -> tuple[float, float, float]:
    return box.x, box.x + box.width / 2, box.x + box.width


def _ys(box: Box | Rect) -> tuple[float, float, float]:
    return box.y, box.y + box.height / 2, box.y + box.height


def _grid_point(value: float, grid: float | None) -> int:
    return _whole(round(value / grid) * grid) if grid else _whole(value)


def _whole(value: float) -> int:
    """The nearest whole number of pixels, halves going up."""
    return math.floor(value + 0.5)
