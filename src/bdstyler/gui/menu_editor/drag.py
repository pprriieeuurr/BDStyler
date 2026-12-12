"""What a dragged box snaps to, and the drag of a selection as one box.

The lines come from the menu (:func:`menu_lines`); the arithmetic is that of
:mod:`bdstyler.core.snapping`. A :class:`Snapper` holds what one drag needs, built once when the
mouse is pressed: the lines (a menu may hold thousands of elements), the tolerance, the grid and
the frame the box stays in. A :class:`DragSession` moves the movable members of the selection as
ONE box by ONE offset: they keep their layout among themselves, whatever the grid does to each of
them, and the whole box is snapped and kept in the frame once.

The box of an element is the one by which it is placed in the menu: its rectangle, but the box
that it fills for a shape turned a quarter turn (``ElementBase.extent``). The lines are those of
these boxes, and a drag is given them (``ElementItem.placed_rect``).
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
from bdstyler.models import Menu

__all__ = ["SNAP_PX", "DragSession", "Placed", "Snapper", "menu_lines"]

#: How near a line must be to attract a box, in pixels of the screen. The zoom turns it into
#: pixels of the menu, so that the feel stays the same whatever the zoom.
SNAP_PX = 6.0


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

    def place(self, box: Box) -> Placed:
        """The corner of ``box`` once snapped: in whole pixels, the exact position when not
        ``enabled``. A box wider than the frame sits at its left edge.
        """
        x: float
        y: float
        if self.enabled:
            snapped = snapped_origin(box, self.lines, self.tolerance, self.grid)
            x, y, met = snapped.x, snapped.y, snapped.lines
        else:
            x, y, met = box.x, box.y, ()
        frame = self.frame
        x = min(max(x, frame.left()), max(frame.left(), frame.right() - box.width))
        y = min(max(y, frame.top()), max(frame.top(), frame.bottom() - box.height))
        # the lines it meets once clamped, which the clamping may have taken it off
        return Placed(x, y, touching(Box(x, y, box.width, box.height), met))


class DragSession:
    """The drag of a selection by the mouse, from the press to the release.

    ``starts`` are the boxes, in the scene, by which the elements that move are placed (the
    movable ones of the selection: a locked member stays where it is, and takes no part in the
    box); ``press`` is where the mouse went down. :meth:`moved` is told where the mouse is, and
    works out the one offset that all the members share; :meth:`position` gives each its place.
    """

    def __init__(self, starts: Mapping[str, QRectF], press: QPointF, snapper: Snapper) -> None:
        if not starts:
            raise ValueError("a drag needs something to move")
        self._starts = {element_id: QRectF(rect) for element_id, rect in starts.items()}
        rects = iter(self._starts.values())
        box = QRectF(next(rects))
        for rect in rects:
            box = box.united(rect)
        self._box = box
        self._press = QPointF(press)
        self._snapper = snapper
        #: How far the members are from where they started.
        self.delta = QPointF(0.0, 0.0)
        #: The lines that the box lies on at this offset.
        self.hit_lines: tuple[Line, ...] = ()
        self._released = False

    def __contains__(self, element_id: object) -> bool:
        return element_id in self._starts

    def moved(self, scene_pos: QPointF) -> None:
        """The mouse is at ``scene_pos``: the box goes there, snapped once."""
        box = self._box.translated(scene_pos - self._press)
        placed = self._snapper.place(Box(box.x(), box.y(), box.width(), box.height()))
        self.delta = QPointF(placed.x - self._box.x(), placed.y - self._box.y())
        self.hit_lines = placed.lines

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
