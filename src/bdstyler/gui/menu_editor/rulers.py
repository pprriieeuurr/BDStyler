"""The rulers along the top and the left of a menu view, in pixels of the menu.

:class:`Rulers` owns the two rulers and the square where they meet. They are children of the view
placed in the margins that it leaves around its viewport (``setViewportMargins``), so that they
neither scroll nor cover the menu, and they follow the view's scrolling and zoom. A press on a ruler
starts a guide (:mod:`bdstyler.gui.menu_editor.guides`).

The colors are those of the side panels of the interface (:mod:`bdstyler.gui.design.tokens`):
the part of a ruler along the menu is a little lighter than the rest.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

from PySide6.QtCore import QPoint, QPointF, QRect, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QMouseEvent, QPainter, QPaintEvent, QPen
from PySide6.QtWidgets import QWidget

from bdstyler.models import GuideOrientation

from ..design.tokens import DARK, current

if TYPE_CHECKING:
    from .guides import GuideEditor
    from .view import MenuView

__all__ = [
    "MARKER_COLOR",
    "MIN_LABEL_PX",
    "RULER_SIZE",
    "TEXT_COLOR",
    "TICK_COLOR",
    "Ruler",
    "Rulers",
    "tick_step",
]

#: Thickness of a ruler, in pixels of the screen.
RULER_SIZE = 20
#: Two numbers of a ruler are at least this far apart, in pixels of the screen.
MIN_LABEL_PX = 50

#: The colors of the ticks, of the numbers and of the mark of the mouse in the default theme (the
#: mark follows the main color of the interface).
TICK_COLOR = QColor(DARK.faint)
TEXT_COLOR = QColor(DARK.muted)
MARKER_COLOR = QColor(DARK.accent)
_LABEL_PIXELS = 10


def tick_step(zoom: float) -> tuple[int, int]:
    """The distance between two numbers of a ruler and between two of its ticks, in pixels of the
    menu, at this zoom.

    The first is the smallest of 1, 2, 5, 10, 20, 50, 100… that keeps the numbers at least
    ``MIN_LABEL_PX`` pixels of the screen apart; the second is a fifth of it (one pixel where that
    is less), so that a number is always on a tick.
    """
    if not zoom > 0:
        raise ValueError(f"the zoom must be positive, not {zoom}")
    unit = 1
    while True:
        for factor in (1, 2, 5):
            major = factor * unit
            if major * zoom >= MIN_LABEL_PX - 1e-9:
                return major, max(major // 5, 1)
        unit *= 10


class Ruler(QWidget):
    """A ruler: horizontal along the top of the view, vertical along its left."""

    def __init__(self, view: MenuView, editor: GuideEditor, orientation: Qt.Orientation) -> None:
        super().__init__(view)
        self._view = view
        self._editor = editor
        self._orientation = orientation
        self._cursor: int | None = None  # where the mouse is, in menu pixels
        self.setMouseTracking(True)
        # a horizontal ruler makes a horizontal guide, which is moved up and down
        self.setCursor(
            Qt.CursorShape.SplitVCursor
            if orientation is Qt.Orientation.Horizontal
            else Qt.CursorShape.SplitHCursor
        )

    @property
    def orientation(self) -> Qt.Orientation:
        return self._orientation

    @property
    def guide_orientation(self) -> GuideOrientation:
        """The direction of the guide that is dragged out of this ruler."""
        if self._orientation is Qt.Orientation.Horizontal:
            return GuideOrientation.HORIZONTAL
        return GuideOrientation.VERTICAL

    @property
    def cursor_position(self) -> int | None:
        """Where the mouse is along this ruler, in menu pixels; ``None``: nowhere."""
        return self._cursor

    def set_cursor_position(self, position: int | None) -> None:
        """Marks where the mouse is (``None``: nowhere)."""
        if position != self._cursor:
            self._cursor = position
            self.update()

    # ---------------------------------------------------------------------------- the mouse
    def _in_viewport(self, event: QMouseEvent) -> QPointF:
        """Where the mouse is, in the viewport of the view (negative over the rulers)."""
        # the viewport is the ruler's sibling, not an ancestor: through the view that holds both
        in_view = self.mapTo(self._view, event.position().toPoint())
        return QPointF(in_view - self._view.viewport().pos())

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self._editor.begin_new(
            self.guide_orientation, self._in_viewport(event)
        ):
            event.accept()
        else:
            event.ignore()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        where = self._in_viewport(event)
        self._view.mark_cursor(where)  # on both rulers, though the mouse is on one
        if self._editor.active:
            self._editor.move(where)
        event.accept()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self._editor.active:
            self._editor.finish(self._in_viewport(event))
        event.accept()

    # --------------------------------------------------------------------------- painting
    def paintEvent(self, event: QPaintEvent) -> None:
        horizontal = self._orientation is Qt.Orientation.Horizontal
        transform = self._view.viewportTransform()
        scale = transform.m11() if horizontal else transform.m22()
        shift = transform.dx() if horizontal else transform.dy()
        length = self.width() if horizontal else self.height()
        colors = current()
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(colors.panel))
        menu = self._view.menu_scene.menu()
        if menu is not None:  # what lies within the menu is lighter
            start = shift
            end = shift + menu.size[0 if horizontal else 1] * scale
            span = (
                QRectF(start, 0, end - start, RULER_SIZE)
                if horizontal
                else QRectF(0, start, RULER_SIZE, end - start)
            )
            painter.fillRect(span, QColor(colors.control))
        self._paint_ticks(painter, scale, shift, length)
        if self._cursor is not None:
            at = shift + self._cursor * scale
            painter.setPen(QPen(QColor(colors.accent), 1.0))
            if horizontal:
                painter.drawLine(QPointF(at, 0), QPointF(at, RULER_SIZE))
            else:
                painter.drawLine(QPointF(0, at), QPointF(RULER_SIZE, at))
        painter.setPen(QColor(colors.border))  # the edge against the menu
        if horizontal:
            painter.drawLine(0, RULER_SIZE - 1, self.width(), RULER_SIZE - 1)
        else:
            painter.drawLine(RULER_SIZE - 1, 0, RULER_SIZE - 1, self.height())
        painter.end()

    def _paint_ticks(self, painter: QPainter, scale: float, shift: float, length: int) -> None:
        """The ticks and the numbers, from one end of the ruler to the other."""
        horizontal = self._orientation is Qt.Orientation.Horizontal
        major, minor = tick_step(scale)
        first = math.floor((0 - shift) / scale / minor) * minor
        last = math.ceil((length - shift) / scale)
        font = QFont(painter.font())
        font.setPixelSize(_LABEL_PIXELS)
        painter.setFont(font)
        for position in range(first, last + 1, minor):
            at = round(shift + position * scale)
            long = position % major == 0
            size = RULER_SIZE if long else RULER_SIZE // 4
            painter.setPen(TICK_COLOR)
            if horizontal:
                painter.drawLine(at, RULER_SIZE - size, at, RULER_SIZE - 1)
            else:
                painter.drawLine(RULER_SIZE - size, at, RULER_SIZE - 1, at)
            if long:
                painter.setPen(TEXT_COLOR)
                self._paint_number(painter, position, at)

    def _paint_number(self, painter: QPainter, number: int, at: int) -> None:
        """``number`` beside the tick at ``at``: written along a horizontal ruler, turned a
        quarter along a vertical one, which is narrower than a number is long."""
        text = str(number)
        if self._orientation is Qt.Orientation.Horizontal:
            painter.drawText(QPoint(at + 3, _LABEL_PIXELS + 1), text)
            return
        painter.save()
        painter.translate(_LABEL_PIXELS + 1, at - 3)
        painter.rotate(-90)
        painter.drawText(QPoint(0, 0), text)
        painter.restore()


class _Corner(QWidget):
    """The square where the two rulers meet."""

    def paintEvent(self, event: QPaintEvent) -> None:
        colors = current()
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(colors.panel))
        painter.setPen(QColor(colors.border))
        painter.drawLine(0, RULER_SIZE - 1, RULER_SIZE, RULER_SIZE - 1)
        painter.drawLine(RULER_SIZE - 1, 0, RULER_SIZE - 1, RULER_SIZE)
        painter.end()


class Rulers:
    """The two rulers of a view and their corner: shown, placed and repainted together."""

    def __init__(self, view: MenuView, editor: GuideEditor) -> None:
        self._view = view
        self.horizontal = Ruler(view, editor, Qt.Orientation.Horizontal)
        self.vertical = Ruler(view, editor, Qt.Orientation.Vertical)
        self._corner = _Corner(view)
        self._shown = False
        self._widgets = (self.horizontal, self.vertical, self._corner)
        for widget in self._widgets:
            widget.hide()
        # the numbers follow what the view shows
        view.horizontalScrollBar().valueChanged.connect(self.update)
        view.verticalScrollBar().valueChanged.connect(self.update)

    @property
    def shown(self) -> bool:
        return self._shown

    def set_shown(self, shown: bool) -> None:
        """Shows the rulers, in margins that they take from the viewport, or hides them and gives
        the margins back."""
        if shown == self._shown:
            return
        self._shown = shown
        self._view.setViewportMargins(RULER_SIZE if shown else 0, RULER_SIZE if shown else 0, 0, 0)
        for widget in self._widgets:
            widget.setVisible(shown)
        self.place()

    def place(self) -> None:
        """Puts the rulers along the viewport, wherever the view has put it."""
        if not self._shown:
            return
        viewport: QRect = self._view.viewport().geometry()
        self._corner.setGeometry(
            viewport.x() - RULER_SIZE, viewport.y() - RULER_SIZE, RULER_SIZE, RULER_SIZE
        )
        self.horizontal.setGeometry(
            viewport.x(), viewport.y() - RULER_SIZE, viewport.width(), RULER_SIZE
        )
        self.vertical.setGeometry(
            viewport.x() - RULER_SIZE, viewport.y(), RULER_SIZE, viewport.height()
        )
        self.update()

    def update(self, *_args: object) -> None:
        """Repaints the numbers (the view scrolled or zoomed)."""
        if self._shown:
            self.horizontal.update()
            self.vertical.update()

    def set_cursor(self, x: int, y: int) -> None:
        """Marks where the mouse is, in pixels of the menu, on both rulers."""
        self.horizontal.set_cursor_position(x)
        self.vertical.set_cursor_position(y)
