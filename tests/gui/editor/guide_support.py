"""What the tests of the guides share: the real mouse on the rulers and on the view, and a look at
the cyan lines that the scene draws.
"""

from __future__ import annotations

from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QWidget

from bdstyler.gui.menu_editor.overlay import GUIDE_COLOR
from bdstyler.gui.menu_editor.scene import MenuScene
from bdstyler.gui.menu_editor.view import MenuView
from bdstyler.models import GuideOrientation

from .snap_support import EMPTY_COLUMN, EMPTY_ROW, render

NO_KEYS = Qt.KeyboardModifier.NoModifier


class GuideMouse:
    """The real mouse of a gesture on a guide, begun on a ruler or on the view.

    Places are positions of the viewport of the view, in pixels of the screen (``at`` gives the one
    of a place of the menu). The events are sent to the widget the gesture began on, as the mouse
    grab makes Qt do for a real one, wherever the mouse goes.
    """

    def __init__(self, view: MenuView) -> None:
        self.view = view
        self._widget: QWidget | None = None

    def at(self, x: float, y: float) -> QPoint:
        """The place of the viewport where the point ``x``, ``y`` of the menu is."""
        return self.view.viewportTransform().map(QPointF(x, y)).toPoint()

    def _local(self, place: QPoint) -> QPoint:
        assert self._widget is not None
        return self._widget.mapFrom(self.view, place + self.view.viewport().pos())

    # ------------------------------------------------------------------- the gesture
    def press_ruler(self, orientation: GuideOrientation, along: int) -> None:
        """Goes down on the ruler that makes guides of ``orientation``, ``along`` it (in screen
        pixels from the corner of the viewport)."""
        rulers = self.view._rulers
        horizontal = orientation is GuideOrientation.HORIZONTAL
        self._widget = rulers.horizontal if horizontal else rulers.vertical
        place = QPoint(along, -10) if horizontal else QPoint(-10, along)
        QTest.mousePress(self._widget, Qt.MouseButton.LeftButton, NO_KEYS, self._local(place))

    def press(self, place: QPoint, keys: Qt.KeyboardModifier = NO_KEYS) -> None:
        """Goes down on the view."""
        self._widget = self.view.viewport()
        QTest.mousePress(self._widget, Qt.MouseButton.LeftButton, keys, self._local(place))

    def move_to(self, place: QPoint) -> None:
        assert self._widget is not None
        QTest.mouseMove(self._widget, self._local(place))

    def release(self, place: QPoint) -> None:
        assert self._widget is not None
        QTest.mouseRelease(self._widget, Qt.MouseButton.LeftButton, NO_KEYS, self._local(place))
        QApplication.processEvents()
        self._widget = None

    def hover(self, place: QPoint) -> None:
        """The mouse over the view, no button down."""
        QTest.mouseMove(self.view.viewport(), place)

    # -------------------------------------------------------------------- whole gestures
    def drag_out(self, orientation: GuideOrientation, to: QPoint, along: int = 300) -> None:
        """Makes a guide: down on the ruler, up at ``to``."""
        self.press_ruler(orientation, along)
        self.move_to(to)
        self.release(to)

    def drag(self, start: QPoint, to: QPoint) -> None:
        """Down on the view at ``start``, up at ``to``, the mouse going by the middle."""
        self.press(start)
        self.move_to((start + to) / 2)
        self.move_to(to)
        self.release(to)


def guide_rows(scene: MenuScene, column: int = EMPTY_COLUMN) -> set[int]:
    """The rows of ``column`` where the scene draws a guide (a horizontal one, or being made)."""
    image = render(scene)
    return {
        y for y in range(image.height()) if image.pixelColor(column, y).rgb() == GUIDE_COLOR.rgb()
    }


def guide_columns(scene: MenuScene, row: int = EMPTY_ROW) -> set[int]:
    """The columns of ``row`` where the scene draws a guide (a vertical one, or being made)."""
    image = render(scene)
    return {x for x in range(image.width()) if image.pixelColor(x, row).rgb() == GUIDE_COLOR.rgb()}
