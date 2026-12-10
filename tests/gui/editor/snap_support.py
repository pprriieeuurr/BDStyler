"""What the tests of the snapping share: a look at the pink lines that the scene draws."""

from __future__ import annotations

from PySide6.QtCore import QRectF
from PySide6.QtGui import QImage, QPainter

from bdstyler.gui.menu_editor.overlay import HIT_COLOR
from bdstyler.gui.menu_editor.scene import MenuScene

#: A row and a column where the sample menu and the menus of these tests hold no element.
EMPTY_ROW = 1000
EMPTY_COLUMN = 1700


def render(scene: MenuScene) -> QImage:
    """The scene as it is drawn, one pixel of the image for one pixel of the menu."""
    width, height = int(scene.sceneRect().width()), int(scene.sceneRect().height())
    image = QImage(width, height, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(0)
    painter = QPainter(image)
    scene.render(painter, QRectF(0, 0, width, height), scene.sceneRect())
    painter.end()
    return image


def pink_columns(scene: MenuScene, row: int = EMPTY_ROW) -> set[int]:
    """The columns of ``row`` where the scene draws the pink of a line that was hit."""
    image = render(scene)
    return {x for x in range(image.width()) if image.pixelColor(x, row).rgb() == HIT_COLOR.rgb()}


def pink_rows(scene: MenuScene, column: int = EMPTY_COLUMN) -> set[int]:
    """The rows of ``column`` where the scene draws the pink of a line that was hit."""
    image = render(scene)
    return {
        y for y in range(image.height()) if image.pixelColor(column, y).rgb() == HIT_COLOR.rgb()
    }
