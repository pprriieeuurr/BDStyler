"""Pure geometry of the editor: resize handles, and the box of a shape that is turned.

A shape is turned about the centre of its box (:mod:`bdstyler.models.shapes`). Turned a quarter
turn, it is handled by the box that it fills, which is the one that places it in the menu
(:func:`placed_box`): the frame and the handles are on that box, and a handle resizes it as it
resizes the box of an element that is not turned. At any other angle the frame and the handles
turn with the shape (:func:`handle_position`), and a handle moves along the axes of the turned box
(:func:`resized_turned`).
"""

from __future__ import annotations

import math
from collections.abc import Iterable
from enum import Enum

from PySide6.QtCore import QPointF, QRectF, QSizeF, Qt

from bdstyler.core.snapping import Line, snap_axis, touching_edges
from bdstyler.models import shapes

#: The resize cursors, by the direction they show: every eighth of a turn from the horizontal,
#: clockwise on the screen.
_CURSORS = (
    Qt.CursorShape.SizeHorCursor,
    Qt.CursorShape.SizeFDiagCursor,
    Qt.CursorShape.SizeVerCursor,
    Qt.CursorShape.SizeBDiagCursor,
)


class HandleAnchor(Enum):
    """The eight handles of an element; value = relative position (fx, fy) in the frame."""

    NW = (0.0, 0.0)
    N = (0.5, 0.0)
    NE = (1.0, 0.0)
    E = (1.0, 0.5)
    SE = (1.0, 1.0)
    S = (0.5, 1.0)
    SW = (0.0, 1.0)
    W = (0.0, 0.5)

    @property
    def fx(self) -> float:
        return self.value[0]

    @property
    def fy(self) -> float:
        return self.value[1]

    @property
    def moves_left(self) -> bool:
        return self.fx == 0.0

    @property
    def moves_right(self) -> bool:
        return self.fx == 1.0

    @property
    def moves_top(self) -> bool:
        return self.fy == 0.0

    @property
    def moves_bottom(self) -> bool:
        return self.fy == 1.0

    @property
    def cursor(self) -> Qt.CursorShape:
        if self in (HandleAnchor.NW, HandleAnchor.SE):
            return Qt.CursorShape.SizeFDiagCursor
        if self in (HandleAnchor.NE, HandleAnchor.SW):
            return Qt.CursorShape.SizeBDiagCursor
        if self in (HandleAnchor.N, HandleAnchor.S):
            return Qt.CursorShape.SizeVerCursor
        return Qt.CursorShape.SizeHorCursor


def resized_rect(
    start: QRectF,
    anchor: HandleAnchor,
    delta: QPointF,
    *,
    bounds: QRectF,
    min_size: float = 16.0,
    grid: float | None = None,
    lines: Iterable[Line] = (),
    tolerance: float = 0.0,
    largest: QSizeF | None = None,
) -> QRectF:
    """Rectangle obtained by dragging the ``anchor`` handle by ``delta`` from ``start``.

    Only the edges carried by the handle move. Each of them snaps to the nearest of the ``lines``
    that is at most ``tolerance`` (in pixels of the menu) away and, where there is none, to the
    grid (if ``grid``); the result keeps a minimum size (the moving edge stops), stays within
    ``bounds`` and is no wider and no taller than ``largest`` (the moving edge stops there).
    """
    left, top, right, bottom = start.left(), start.top(), start.right(), start.bottom()
    if anchor.moves_left:
        left += delta.x()
    if anchor.moves_right:
        right += delta.x()
    if anchor.moves_top:
        top += delta.y()
    if anchor.moves_bottom:
        bottom += delta.y()

    candidates = list(lines)
    vertical = [line for line in candidates if line.axis == "x"]
    horizontal = [line for line in candidates if line.axis == "y"]
    if anchor.moves_left:
        left = _snapped_edge(left, vertical, tolerance, grid)
    if anchor.moves_right:
        right = _snapped_edge(right, vertical, tolerance, grid)
    if anchor.moves_top:
        top = _snapped_edge(top, horizontal, tolerance, grid)
    if anchor.moves_bottom:
        bottom = _snapped_edge(bottom, horizontal, tolerance, grid)

    if right - left < min_size:
        if anchor.moves_left:
            left = right - min_size
        else:
            right = left + min_size
    if bottom - top < min_size:
        if anchor.moves_top:
            top = bottom - min_size
        else:
            bottom = top + min_size

    left = max(left, bounds.left())
    top = max(top, bounds.top())
    right = min(right, bounds.right())
    bottom = min(bottom, bounds.bottom())
    if largest is not None:
        if right - left > largest.width():
            if anchor.moves_left:
                left = right - largest.width()
            else:
                right = left + largest.width()
        if bottom - top > largest.height():
            if anchor.moves_top:
                top = bottom - largest.height()
            else:
                bottom = top + largest.height()
    return QRectF(QPointF(left, top), QPointF(right, bottom))


def _snapped_edge(edge: float, lines: list[Line], tolerance: float, grid: float | None) -> float:
    """An edge that moves: on the nearest line within the tolerance, else on the grid."""
    _, met = snap_axis([edge], lines, tolerance)
    if met:
        return met[0].position  # the line itself: no rounding error of edge + offset
    return round(edge / grid) * grid if grid else edge


def edge_lines(rect: QRectF, anchor: HandleAnchor, lines: Iterable[Line]) -> tuple[Line, ...]:
    """The lines that the edges carried by the ``anchor`` handle lie on in ``rect``."""
    xs = [rect.left()] if anchor.moves_left else [rect.right()] if anchor.moves_right else []
    ys = [rect.top()] if anchor.moves_top else [rect.bottom()] if anchor.moves_bottom else []
    return touching_edges(xs, ys, lines)


# --------------------------------------------------------------------------- #
# A box that is turned
# --------------------------------------------------------------------------- #
def placed_box(rect: QRectF, rotation: int) -> QRectF:
    """The box by which a shape turned ``rotation`` degrees is placed, ``rect`` being its own:
    the box it fills at a quarter turn, ``rect`` at any other angle.

    It is :func:`bdstyler.models.shapes.extent` for the rectangles of the scene, which are not
    in whole pixels while the mouse moves them.
    """
    if rotation % 180 != 90:
        return QRectF(rect)
    width, height, x, y = shapes.quarter_box(rect.width(), rect.height(), rotation)
    return QRectF(rect.x() + x, rect.y() + y, width, height)


def unturned_box(box: QRectF, rotation: int) -> QRectF:
    """The box of the shape turned ``rotation`` degrees that ``box`` places: the one that
    :func:`placed_box` gives ``box`` for (:func:`bdstyler.models.shapes.unturned`).
    """
    if rotation % 180 != 90:
        return QRectF(box)
    width, height, x, y = shapes.quarter_box(box.width(), box.height(), rotation)
    return QRectF(box.x() - y, box.y() - x, width, height)


def handle_position(anchor: HandleAnchor, width: float, height: float, rotation: int) -> QPointF:
    """Where the ``anchor`` handle of a ``width`` × ``height`` box turned ``rotation`` degrees
    is, from the corner that the box has before it turns.

    At a quarter turn the handles are those of the box that the shape fills, named as the user
    sees them: the east one is on its right. At any other angle they turn with the box, and keep
    the name they have on the box that is not turned.
    """
    if rotation % 90 == 0:
        own_width, own_height, x, y = shapes.quarter_box(width, height, rotation)
        return QPointF(x + anchor.fx * own_width, y + anchor.fy * own_height)
    ((x, y),) = shapes.turned([(anchor.fx * width, anchor.fy * height)], width, height, rotation)
    return QPointF(x, y)


def handle_cursor(anchor: HandleAnchor, rotation: int) -> Qt.CursorShape:
    """The cursor of the ``anchor`` handle of a box turned ``rotation`` degrees: of the four
    resize cursors, the nearest to the direction in which the handle now pulls.
    """
    if rotation % 90 == 0:
        return anchor.cursor  # the handles of the box that the shape fills (handle_position)
    pulls = math.degrees(math.atan2(anchor.fy - 0.5, anchor.fx - 0.5)) + rotation
    return _CURSORS[round(pulls / 45) % 4]


def resized_turned(
    start: QRectF,
    anchor: HandleAnchor,
    delta: QPointF,
    rotation: float,
    *,
    bounds: QRectF,
    min_size: float = 16.0,
    largest: QSizeF | None = None,
) -> QRectF | None:
    """The box obtained by dragging the ``anchor`` handle by ``delta`` when the box ``start`` is
    shown turned ``rotation`` degrees clockwise about its centre; ``None`` if that box would not
    lie within ``bounds``.

    The handle follows the mouse along the axes of the turned box, and what is opposite it (a
    corner, or the middle of a side) stays where it is on the screen. The box is in whole
    pixels, so that place is kept to the nearest pixel; it keeps a minimum size, and is no wider
    and no taller along its own axes than ``largest`` (the moving edge stops). Nothing snaps:
    the edges of a turned box lie on no line of the menu.
    """
    angle = math.radians(rotation)
    cos, sin = math.cos(angle), math.sin(angle)
    # How far the mouse went along each axis of the box.
    across = delta.x() * cos + delta.y() * sin
    down = delta.y() * cos - delta.x() * sin
    # The edges along these axes, from the centre of the box as it started.
    left, right = -start.width() / 2, start.width() / 2
    top, bottom = -start.height() / 2, start.height() / 2
    if anchor.moves_left:
        left += across
    if anchor.moves_right:
        right += across
    if anchor.moves_top:
        top += down
    if anchor.moves_bottom:
        bottom += down
    width = max(min_size, round(right - left))
    height = max(min_size, round(bottom - top))
    if largest is not None:  # in whole pixels, as the box is
        # At any angle this cap stops the step at the largest box, where the edge that moves
        # stops, rather than refusing the whole step as ``bounds`` does below.
        width = min(width, math.floor(largest.width()))
        height = min(height, math.floor(largest.height()))
    if anchor.moves_left:
        left = right - width
    else:
        right = left + width
    if anchor.moves_top:
        top = bottom - height
    else:
        bottom = top + height
    # The centre has moved by half of what the edges did, along the axes of the box: the box is
    # turned about the centre it has now.
    along, away = (left + right) / 2, (top + bottom) / 2
    centre = start.center()
    x = centre.x() + along * cos - away * sin
    y = centre.y() + along * sin + away * cos
    rect = QRectF(round(x - width / 2), round(y - height / 2), width, height)
    return rect if bounds.contains(rect) else None
