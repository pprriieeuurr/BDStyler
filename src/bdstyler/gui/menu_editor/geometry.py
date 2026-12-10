"""Pure geometry of the editor: resize handles."""

from __future__ import annotations

from collections.abc import Iterable
from enum import Enum

from PySide6.QtCore import QPointF, QRectF, Qt

from bdstyler.core.snapping import Line, snap_axis, touching_edges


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
) -> QRectF:
    """Rectangle obtained by dragging the ``anchor`` handle by ``delta`` from ``start``.

    Only the edges carried by the handle move. Each of them snaps to the nearest of the ``lines``
    that is at most ``tolerance`` (in pixels of the menu) away and, where there is none, to the
    grid (if ``grid``); the result keeps a minimum size (the moving edge stops) and stays within
    ``bounds``.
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
