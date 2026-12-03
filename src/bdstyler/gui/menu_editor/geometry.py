"""Pure geometry of the editor: resize handles."""

from __future__ import annotations

from enum import Enum

from PySide6.QtCore import QPointF, QRectF, Qt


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
) -> QRectF:
    """Rectangle obtained by dragging the ``anchor`` handle by ``delta`` from ``start``.

    Only the edges carried by the handle move. The result snaps to the grid (if ``grid``), keeps
    a minimum size (the moving edge stops) and stays within ``bounds``.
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

    if grid:
        if anchor.moves_left:
            left = round(left / grid) * grid
        if anchor.moves_right:
            right = round(right / grid) * grid
        if anchor.moves_top:
            top = round(top / grid) * grid
        if anchor.moves_bottom:
            bottom = round(bottom / grid) * grid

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
