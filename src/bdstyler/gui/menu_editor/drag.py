"""What a dragged box snaps to, and the drag of a selection as one box.

The lines come from the menu (:func:`menu_lines`); the arithmetic is that of
:mod:`bdstyler.core.snapping`. A :class:`Snapper` holds what one drag needs, built once when the
mouse is pressed: the lines (a menu may hold thousands of elements), the tolerance, the grid and
the frame the box stays in. A :class:`DragSession` moves the movable members of the selection as
ONE box by ONE offset: they keep their layout among themselves, whatever the grid does to each of
them, and the whole box is snapped and kept in the frame once.

A box larger than the frame cannot be kept in it: a shape may go beyond the menu, and one turned
a quarter turn, or one that stands partly outside, can make the box of the selection larger than
the menu. The snapper then puts the box against the top or the left edge of the frame, which may
take another member wholly out of it. The offset is then bounded further, axis by axis, so that no
member that is in the frame at the press leaves it (``ElementBase.in_frame``, the check of the
frame). Along each axis it stays between the press and the offset of the snapping: the bound may
stop the selection short of where the snapping puts it, never take it back past the press, the
other way from both the mouse and the snapping. The texts, images and buttons that start on whole
pixels are judged as one, so that a move does not look at each of thousands of them.

The box of an element is the one by which it is placed in the menu: its rectangle, but the box
that it fills for a shape turned a quarter turn (``ElementBase.extent``). The lines are those of
these boxes, and a drag is given them (``ElementItem.placed_rect``). A button whose label is apart
from its picture covers that label too (``ElementBase.footprint``): the boxes snap, and what they
cover stays in the frame.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from PySide6.QtCore import QPointF, QRectF

from bdstyler.core.snapping import (
    Box,
    Line,
    element_lines,
    frame_lines,
    guide_lines,
    safe_area_lines,
    snapped_origin,
    touching,
)
from bdstyler.models import Button, Menu, MenuElement, Rect, ShapeElement, shapes

from ..qt_utils import to_rect

__all__ = ["SNAP_PX", "DragSession", "Placed", "Snapper", "margins_of", "menu_lines"]

#: How near a line must be to attract a box, in pixels of the screen. The zoom turns it into
#: pixels of the menu, so that the feel stays the same whatever the zoom.
SNAP_PX = 6.0

#: Whole places, from and to, along one axis.
_Places = tuple[int, int]
#: Offsets, from and to, along one axis.
_Offsets = tuple[float, float]
#: How far what an element covers goes beyond the box that places it: left, top, right, bottom.
_Margins = tuple[float, float, float, float]
_NO_MARGINS: _Margins = (0.0, 0.0, 0.0, 0.0)


def menu_lines(
    menu: Menu,
    exclude_ids: Iterable[str] = (),
    *,
    safe_area: bool = False,
    guides: bool = False,
) -> list[Line]:
    """The lines that attract a box dragged on ``menu``: the visible elements except those of
    ``exclude_ids`` (the ones that move; a locked element stays a target, a hidden one is not
    one) and the frame, plus the safe areas and the guides when they are shown.
    """
    width, height = menu.size
    lines = [*element_lines(menu.elements, exclude_ids), *frame_lines(width, height)]
    if safe_area:
        lines += safe_area_lines(width, height)
    if guides:
        lines += guide_lines(menu.guides, width, height)
    return lines


def margins_of(element: MenuElement) -> _Margins:
    """How far what ``element`` covers goes beyond the box by which it is placed: 0 for all but a
    button whose label is apart from its picture.
    """
    if not isinstance(element, Button) or element.active_label() is None:
        return _NO_MARGINS
    box, covered = element.extent, element.footprint()
    return (
        float(box.x - covered.x),
        float(box.y - covered.y),
        float(covered.right - box.right),
        float(covered.bottom - box.bottom),
    )


@dataclass(frozen=True, slots=True)
class Placed:
    """Where a box goes: its corner and the lines that it lies on there."""

    x: float
    y: float
    lines: tuple[Line, ...]


@dataclass(frozen=True, slots=True)
class Snapper:
    """What a box that is dragged snaps to: its ``lines`` within the ``tolerance`` (pixels of the
    menu), else the ``grid``; it stays inside ``frame``. Not ``enabled``, it only stays inside.
    """

    lines: tuple[Line, ...]
    tolerance: float
    grid: float | None
    frame: QRectF
    enabled: bool = True

    def place(self, box: Box, margins: _Margins = _NO_MARGINS) -> Placed:
        """The corner of ``box`` once snapped: in whole pixels, the exact position when not
        ``enabled``. A box wider than the frame sits at its left edge. ``margins``: how far what
        the box stands for goes beyond it (:func:`margins_of`), which stays in the frame too.
        """
        x: float
        y: float
        if self.enabled:
            snapped = snapped_origin(box, self.lines, self.tolerance, self.grid)
            x, y, met = snapped.x, snapped.y, snapped.lines
        else:
            x, y, met = box.x, box.y, ()
        frame = self.frame
        left, top, right, bottom = margins
        first_x, first_y = frame.left() + left, frame.top() + top
        x = min(max(x, first_x), max(first_x, frame.right() - box.width - right))
        y = min(max(y, first_y), max(first_y, frame.bottom() - box.height - bottom))
        # the lines it meets once clamped, which the clamping may have taken it off
        return Placed(x, y, touching(Box(x, y, box.width, box.height), met))


class DragSession:
    """The drag of a selection by the mouse, from the press to the release.

    ``starts`` are the boxes, in the scene, by which the elements that move are placed (the
    movable ones of the selection: a locked member stays where it is, and takes no part in the
    box); ``press`` is where the mouse went down. :meth:`moved` is told where the mouse is, and
    works out the one offset that all the members share; :meth:`position` gives each its place.

    ``elements`` are the elements of the members, by identifier: each one that is in the frame of
    the menu at the press stays in it at every offset (:meth:`_bounded`). A member whose element
    is not given puts no bound.
    """

    def __init__(
        self,
        starts: Mapping[str, QRectF],
        press: QPointF,
        snapper: Snapper,
        elements: Mapping[str, MenuElement] | None = None,
    ) -> None:
        if not starts:
            raise ValueError("a drag needs something to move")
        self._starts = {element_id: QRectF(rect) for element_id, rect in starts.items()}
        rects = iter(self._starts.values())
        box = QRectF(next(rects))
        for rect in rects:
            box = box.united(rect)
        self._box = box
        covered = QRectF(box)
        for element_id, element in (elements or {}).items():
            start = self._starts[element_id]
            left, top, right, bottom = margins_of(element)
            covered = covered.united(start.adjusted(-left, -top, right, bottom))
        #: How far what the members cover goes beyond the box that they make.
        self._margins: _Margins = (
            box.left() - covered.left(),
            box.top() - covered.top(),
            covered.right() - box.right(),
            covered.bottom() - box.bottom(),
        )
        self._press = QPointF(press)
        self._snapper = snapper
        bounds = to_rect(snapper.frame)
        found = (
            _kept(element, self._starts[element_id], bounds)
            for element_id, element in (elements or {}).items()
        )
        #: The members that are in the frame at the press, and where they stay in it.
        self._kept = _folded(kept for kept in found if kept is not None)
        #: How far the members are from where they started.
        self.delta = QPointF(0.0, 0.0)
        #: The lines that the box lies on at this offset.
        self.hit_lines: tuple[Line, ...] = ()
        self._released = False

    def __contains__(self, element_id: object) -> bool:
        return element_id in self._starts

    def moved(self, scene_pos: QPointF) -> None:
        """The mouse is at ``scene_pos``: the box goes there, snapped once, and no further than
        the members that are in the frame may go, nor back past the press (:meth:`_bounded`).
        Along an axis where that bound moves the box, it no longer lies on the lines it met there:
        they are not given.
        """
        box = self._box.translated(scene_pos - self._press)
        placed = self._snapper.place(
            Box(box.x(), box.y(), box.width(), box.height()), self._margins
        )
        snapped = (placed.x - self._box.x(), placed.y - self._box.y())
        offset = self._bounded(snapped)
        self.delta = QPointF(*offset)
        still = {
            axis for axis, now, met in zip(("x", "y"), offset, snapped, strict=True) if now == met
        }
        self.hit_lines = tuple(line for line in placed.lines if line.axis in still)

    def _bounded(self, offset: _Offsets) -> _Offsets:
        """``offset`` if every member that is in the frame at the press is still in it there;
        otherwise the nearer of two offsets at which they all are, each worked out from the boxes
        of the members along one axis first (:meth:`_bounded_first`), x first when they are as
        near. Along each axis, both lie between the press and ``offset``: the bound never takes
        the selection past the press.
        """
        if all(kept.keeps(offset) for kept in self._kept):
            return offset
        found = [self._bounded_first(axis, offset) for axis in (0, 1)]
        return min(found, key=lambda place: math.dist(place, offset))

    def _bounded_first(self, axis: int, offset: _Offsets) -> _Offsets:
        """``offset`` bounded along ``axis`` (0: x, 1: y) where the offset along the other axis
        stands, if some offset along ``axis`` between the press and ``offset`` keeps the members
        in the frame there. Otherwise along ``axis`` with the other offset back where the press
        left it, then along the other axis where ``axis`` went.

        Each bound takes the nearest offset of a span (:meth:`_span`) cut to the offsets between
        the press and ``offset`` along that axis (:func:`_toward_press`), or the offset of the
        press where none is left: the members are all in the frame there. Every offset found
        keeps them in it, and lies between the press and ``offset`` along each axis.
        """
        other = 1 - axis
        place = list(offset)
        span = _toward_press(self._span(axis, offset[other]), offset[axis])
        if span is not None:
            place[axis] = _clamped(offset[axis], span)
        else:
            span = _toward_press(self._span(axis, 0.0), offset[axis])
            place[axis] = _clamped(offset[axis], span)
            span = _toward_press(self._span(other, place[axis]), offset[other])
            place[other] = _clamped(offset[other], span)
        return place[0], place[1]

    def _span(self, axis: int, at: float) -> _Offsets | None:
        """The offsets along ``axis`` at which every member that is in the frame at the press is
        still in it, the offset along the other axis being ``at``: from and to (``None``: none).
        """
        return _shared(kept.span(axis, at) for kept in self._kept)

    def released(self) -> None:
        """The mouse is released: from now on each member that moved lands on whole pixels, its
        place rounded once, halves going up as in :mod:`bdstyler.core.snapping`. The members
        start on whole pixels and share the offset, so each keeps its size and its place among
        the others, which rounding each of its edges on its own could change by a pixel. The
        place is rounded rather than the offset: a member that a drag whose release was lost
        left half a pixel off its model comes back to whole pixels too.
        """
        self._released = True

    def position(self, element_id: str) -> QPointF:
        """Where the box of the element goes: where it started, moved by the offset of the
        whole (in whole pixels once the mouse is released, if it moved)."""
        place = self._starts[element_id].topLeft() + self.delta
        if self._released and not self.delta.isNull():
            return QPointF(math.floor(place.x() + 0.5), math.floor(place.y() + 0.5))
        return place


@dataclass(frozen=True, slots=True)
class _Kept:
    """A member of a drag that is in the frame at the press, and where it stays in it.

    ``corner`` is the corner of its box at the press. Each of ``reaches`` stands for one box of
    its element that keeps it in the frame (:func:`_kept`): the whole places, from and to along x
    then along y, that the corner may take for that box to keep it there. The member is judged
    where a release would put it, its corner on the nearest whole place, halves going up
    (:meth:`DragSession.released`).
    """

    corner: tuple[float, float]
    reaches: tuple[tuple[_Places, _Places], ...]

    def place(self, axis: int, offset: float) -> int:
        """The whole place of the corner along ``axis`` (0: x, 1: y), moved by ``offset`` and
        released there."""
        return math.floor(self.corner[axis] + offset + 0.5)

    def keeps(self, offset: _Offsets) -> bool:
        """Whether the member is still in the frame at ``offset``."""
        return any(
            all(
                low <= self.place(axis, offset[axis]) <= high
                for axis, (low, high) in enumerate(reach)
            )
            for reach in self.reaches
        )

    def span(self, axis: int, at: float) -> _Offsets | None:
        """The offsets along ``axis`` at which the member is still in the frame, the offset along
        the other axis being ``at``: from and to (``None``: none).

        Each box that keeps the member in the frame along the other axis there gives the offsets
        that put the corner on its first whole place along ``axis``, on its last one, and on
        every place between, where a release leaves it. The two boxes of a shape have one centre,
        so that along each axis one of them reaches as far as the other and further: of two
        spans, one holds the other.
        """
        other = 1 - axis
        here = self.place(other, at)
        corner = self.corner[axis]
        spans = [
            (reach[axis][0] - corner, reach[axis][1] - corner)
            for reach in self.reaches
            if reach[other][0] <= here <= reach[other][1]
        ]
        if not spans:
            return None
        return min(first for first, _ in spans), max(last for _, last in spans)


@dataclass(frozen=True, slots=True)
class _Folded:
    """Members of a drag that start on whole pixels and that one box keeps in the frame (texts,
    images, buttons), judged as one: a move then looks at this record and at the shapes, not at
    each of thousands of members.

    Moved by an offset, the corner of each lands on its own place moved by the offset rounded
    once (:meth:`_Kept.place`), so that they are all still in the frame where that rounded offset
    lies in ``reach``: the offsets, from and to along x then along y, that the reaches of all of
    them allow. But a corner far from 0 is moved with fewer digits than one near it: a hair off a
    half pixel, it may round the other way, and there ``members`` are judged one by one.
    """

    reach: tuple[_Offsets, _Offsets]
    members: tuple[_Kept, ...]

    def keeps(self, offset: _Offsets) -> bool:
        """Whether the members are all still in the frame at ``offset``."""
        if _near_half(offset[0]) or _near_half(offset[1]):
            return all(member.keeps(offset) for member in self.members)
        return all(
            low <= math.floor(value + 0.5) <= high
            for value, (low, high) in zip(offset, self.reach, strict=True)
        )

    def span(self, axis: int, at: float) -> _Offsets | None:
        """The offsets along ``axis`` at which the members are all still in the frame, the offset
        along the other axis being ``at``: from and to (``None``: none)."""
        if _near_half(at):
            return _shared(member.span(axis, at) for member in self.members)
        low, high = self.reach[1 - axis]
        if not low <= math.floor(at + 0.5) <= high:
            return None
        return self.reach[axis]


def _folded(kept: Iterable[_Kept]) -> tuple[_Kept | _Folded, ...]:
    """``kept``, with the members that start on whole pixels and that one box keeps in the frame
    folded into one record (:class:`_Folded`)."""
    records: list[_Kept | _Folded] = []
    whole: list[_Kept] = []
    for record in kept:
        if len(record.reaches) == 1 and all(value.is_integer() for value in record.corner):
            whole.append(record)
        else:
            records.append(record)

    def shared(axis: int) -> _Offsets:
        return (
            max(member.reaches[0][axis][0] - member.corner[axis] for member in whole),
            min(member.reaches[0][axis][1] - member.corner[axis] for member in whole),
        )

    if whole:
        records.append(_Folded((shared(0), shared(1)), tuple(whole)))
    return tuple(records)


def _near_half(value: float) -> bool:
    """Whether ``value`` is a hair off a half pixel, a millionth at most, where a whole corner
    moved by it may round to either side (:class:`_Folded`). Further off, it rounds to the side
    that the value alone rounds to, for any corner up to a million pixels from 0.
    """
    fraction = value % 1.0
    return fraction != 0.5 and abs(fraction - 0.5) < 1e-6


def _kept(element: MenuElement, start: QRectF, bounds: Rect) -> _Kept | None:
    """Where the member placed by the box ``start`` stays in ``bounds``, the frame of its menu;
    ``None`` if it is not in the frame at the press. It is judged as the check of the project
    judges it (``ElementBase.in_frame``), on the rectangle that a release would write. A corner
    beyond the limits of the coordinates, which only a hand-edited file holds, is far outside
    the frame: ``None`` too.

    What ``in_frame`` asks, in boxes that move with the box that places the element: a text, an
    image or a button keeps what it covers (its ``footprint``) wholly inside the frame; a shape
    keeps a pixel in it of its rectangle or of the box that its rectangle becomes at a quarter
    turn (``ShapeElement.in_frame``).
    """
    corner = (start.x(), start.y())
    width, height = max(1, round(start.width())), max(1, round(start.height()))
    try:
        placed = Rect(math.floor(corner[0] + 0.5), math.floor(corner[1] + 0.5), width, height)
    except ValueError:  # beyond the limits of the coordinates: far outside the frame
        return None
    rect = element.rect_of(placed)
    if not element.in_frame(rect, bounds):
        return None
    boxes: tuple[Rect, ...]
    if isinstance(element, ShapeElement):
        boxes, whole = (rect, shapes.extent(rect, 90)), False
    else:
        boxes, whole = (element.footprint(rect),), True
    return _Kept(corner, tuple(_reach(box, placed, bounds, whole=whole) for box in boxes))


def _reach(box: Rect, placed: Rect, bounds: Rect, *, whole: bool) -> tuple[_Places, _Places]:
    """The whole places that the corner of ``placed`` may take, along x then along y, for
    ``box``, which moves with it, to keep its element in ``bounds``: wholly inside them if
    ``whole``, else with a pixel in them (a box that only shares an edge with them has none).
    """
    reach: list[_Places] = []
    for corner, start, size, edge, length in (
        (placed.x, box.x, box.width, bounds.x, bounds.width),
        (placed.y, box.y, box.height, bounds.y, bounds.height),
    ):
        if whole:  # from the first edge of the frame to the last one
            first, last = edge, edge + length - size
        else:  # its last pixel on the first one of the frame, or its first on the last one
            first, last = edge + 1 - size, edge + length - 1
        reach.append((corner + first - start, corner + last - start))
    return reach[0], reach[1]


def _shared(spans: Iterable[_Offsets | None]) -> _Offsets | None:
    """The offsets that all ``spans`` hold, from and to (``None``: none, or one of them is
    ``None``)."""
    first, last = -math.inf, math.inf
    for span in spans:
        if span is None:
            return None
        first, last = max(first, span[0]), min(last, span[1])
        if first > last:
            return None
    return first, last


def _toward_press(span: _Offsets | None, value: float) -> _Offsets | None:
    """The offsets of ``span`` that lie between that of the press and ``value``, from and to
    (``None``: none)."""
    if span is None:
        return None
    first, last = max(span[0], min(0.0, value)), min(span[1], max(0.0, value))
    return (first, last) if first <= last else None


def _clamped(value: float, span: _Offsets | None) -> float:
    """``value`` brought into ``span``; no span gives the offset of the press."""
    if span is None:
        return 0.0
    return min(max(value, span[0]), span[1])
