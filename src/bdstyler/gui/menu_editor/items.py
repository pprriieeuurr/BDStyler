"""Graphics items of the scene: one ``QGraphicsItem`` per element of the model.

The model remains the source of truth: an item just *reflects* its element
(:meth:`ElementItem.sync_from_model`). During a drag or a resize the item moves freely (live
preview); the change is only written to the model — through an undoable command — when the
mouse is released (see ``MenuScene.commit_geometries``).
"""

from __future__ import annotations

import dataclasses
from typing import TYPE_CHECKING, Any

from PySide6.QtCore import QEvent, QPointF, QRectF, QSizeF, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QPainter, QPainterPath, QPen, QTextOption
from PySide6.QtWidgets import (
    QGraphicsItem,
    QGraphicsRectItem,
    QGraphicsSceneMouseEvent,
    QStyleOptionGraphicsItem,
    QWidget,
)

from bdstyler.models import (
    Button,
    ButtonState,
    ImageElement,
    MenuElement,
    Rect,
    ShapeElement,
    TextElement,
)

from ..painting import paint_button, paint_image, paint_shape, paint_text
from .drag import Snapper
from .geometry import HandleAnchor, edge_lines, resized_rect

if TYPE_CHECKING:
    from .scene import MenuScene

SELECTION_COLOR = QColor("#2d7ff9")


class _ResizeHandle(QGraphicsRectItem):
    """Resize handle: a square of constant size on screen, whatever the zoom."""

    SIZE = 9.0

    def __init__(self, owner: ElementItem, anchor: HandleAnchor) -> None:
        half = self.SIZE / 2
        super().__init__(-half, -half, self.SIZE, self.SIZE, owner)
        self._owner = owner
        self._anchor = anchor
        self._start_rect: QRectF | None = None
        self._press_pos = QPointF()
        self._snapper: Snapper | None = None  # what the edges snap to, as of the press
        # ItemIgnoresTransformations: the handle keeps 9 px on screen at any zoom level.
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIgnoresTransformations, True)
        self.setAcceptedMouseButtons(Qt.MouseButton.LeftButton)
        self.setCursor(anchor.cursor)
        self.setBrush(QBrush(QColor("white")))
        pen = QPen(SELECTION_COLOR, 1.0)
        pen.setCosmetic(True)
        self.setPen(pen)
        self.setZValue(1_000_000)

    @property
    def anchor(self) -> HandleAnchor:
        return self._anchor

    def mousePressEvent(self, event: QGraphicsSceneMouseEvent) -> None:
        # A locked element is resized by nothing, whatever handle it still shows.
        if event.button() != Qt.MouseButton.LeftButton or self._owner.element.locked:
            event.ignore()
            return
        scene = self._owner.menu_scene()
        self._start_rect = self._owner.scene_rect()
        self._press_pos = event.scenePos()
        self._snapper = scene.snapper({self._owner.element_id}) if scene is not None else None
        event.accept()

    def mouseMoveEvent(self, event: QGraphicsSceneMouseEvent) -> None:
        scene = self._owner.menu_scene()
        snapper = self._snapper
        if self._start_rect is None or scene is None or snapper is None:
            return
        rect = resized_rect(
            self._start_rect,
            self._anchor,
            event.scenePos() - self._press_pos,
            bounds=scene.sceneRect(),
            grid=snapper.grid,
            lines=snapper.lines,
            tolerance=snapper.tolerance,
        )
        self._owner.apply_scene_rect(rect)
        scene.set_hit_lines(edge_lines(rect, self._anchor, snapper.lines))
        event.accept()

    def mouseReleaseEvent(self, event: QGraphicsSceneMouseEvent) -> None:
        # only the release of the left button ends the resize: the handle keeps the mouse while
        # that button is held, and also gets the release of a right click (with Ctrl, Qt does not
        # hide it), whose menu then gives the resize up
        if self._start_rect is None or event.button() != Qt.MouseButton.LeftButton:
            return
        self._start_rect = None
        self._snapper = None
        scene = self._owner.menu_scene()
        if scene is not None:
            scene.set_hit_lines(())
            scene.commit_geometries([self._owner])
        event.accept()

    def sceneEvent(self, event: QEvent) -> bool:
        # The handle lets go of the mouse: after the release, which has committed the resize, or
        # without it (the handle hidden, a menu that took the release): the preview is dropped.
        if event.type() == QEvent.Type.UngrabMouse:
            self.drop_preview()
        return super().sceneEvent(event)

    def drop_preview(self) -> None:
        """Ends the resize going on, if any, without changing the project: the element is drawn
        as the model has it again."""
        if self._start_rect is None:
            return
        self._start_rect = None
        self._snapper = None
        self._owner.sync_from_model()
        scene = self._owner.menu_scene()
        if scene is not None:
            scene.set_hit_lines(())


class ElementItem(QGraphicsItem):
    """Item associated with a menu element."""

    MARGIN = 4.0  # repaint margin around the frame (selection outline)

    def __init__(self, element: MenuElement) -> None:
        super().__init__()
        self._element = element
        self._size = QSizeF(element.rect.width, element.rect.height)
        self._syncing = False  # true when the model moves the item (not the user)
        self._handles: list[_ResizeHandle] = []
        self._locked = element.locked  # as the handles last took it
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges, True)
        self.apply_interaction_mode(simulation=False)
        self.sync_from_model()

    # -- access ---------------------------------------------------------------
    @property
    def element(self) -> MenuElement:
        return self._element

    @property
    def element_id(self) -> str:
        return self._element.id

    def menu_scene(self) -> MenuScene | None:
        from .scene import MenuScene  # late import: scene.py imports this module

        scene = self.scene()
        return scene if isinstance(scene, MenuScene) else None

    def size(self) -> QSizeF:
        return QSizeF(self._size)

    def scene_rect(self) -> QRectF:
        """Rectangle of the item in scene coordinates (float values, preview included)."""
        return QRectF(self.pos(), self._size)

    # -- synchronization with the model ----------------------------------------
    def sync_from_model(self) -> None:
        rect = self._element.rect
        scene = self.menu_scene()
        self._syncing = True
        try:
            self.prepareGeometryChange()
            self._size = QSizeF(rect.width, rect.height)
            self.setPos(rect.x, rect.y)
            self.setVisible(self._element.visible)
            self.apply_interaction_mode(simulation=scene.simulation if scene else False)
            self._layout_handles()
        finally:
            self._syncing = False
        self.update()

    def apply_scene_rect(self, rect: QRectF) -> None:
        """Live preview of a resize (the model is not touched)."""
        self._syncing = True
        try:
            self.prepareGeometryChange()
            self._size = rect.size()
            self.setPos(rect.topLeft())
            self._layout_handles()
        finally:
            self._syncing = False
        self.update()
        scene = self.menu_scene()
        if scene is not None:
            scene.item_geometry_changed()

    def apply_interaction_mode(self, *, simulation: bool) -> None:
        """Editing: selectable, movable unless locked. Simulation: neither.

        An element that is locked or unlocked while it is selected loses its handles or gets them
        back at once, as it does when it is selected: the scene puts them where they belong.
        """
        locked = self._element.locked
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, not simulation)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable, not simulation and not locked)
        if simulation:
            self.setSelected(False)
            self.set_handles_visible(False)
        if locked != self._locked:
            self._locked = locked
            scene = self.menu_scene()
            if scene is not None:
                scene.refresh_handles()

    # -- handles --------------------------------------------------------------
    def set_handles_visible(self, visible: bool) -> None:
        if visible and not self._handles:
            self._handles = [_ResizeHandle(self, anchor) for anchor in HandleAnchor]
            self._layout_handles()
        for handle in self._handles:
            handle.setVisible(visible)

    def handles(self) -> list[_ResizeHandle]:
        return list(self._handles)

    def _layout_handles(self) -> None:
        for handle in self._handles:
            anchor = handle.anchor
            handle.setPos(anchor.fx * self._size.width(), anchor.fy * self._size.height())

    # -- drawing ----------------------------------------------------------------
    def boundingRect(self) -> QRectF:
        m = self.MARGIN
        return QRectF(0, 0, self._size.width(), self._size.height()).adjusted(-m, -m, m, m)

    def shape(self) -> QPainterPath:
        path = QPainterPath()
        path.addRect(QRectF(0, 0, self._size.width(), self._size.height()))
        return path

    def display_element(self) -> MenuElement:
        """Element to paint: the model, or a copy at the preview size during a resize."""
        rect = self._element.rect
        width, height = round(self._size.width()), round(self._size.height())
        if (width, height) == (rect.width, rect.height):
            return self._element
        return dataclasses.replace(
            self._element, rect=Rect(rect.x, rect.y, max(1, width), max(1, height))
        )

    def paint_content(self, painter: QPainter) -> None:
        raise NotImplementedError

    def paint_overlays(self, painter: QPainter, option: QStyleOptionGraphicsItem) -> None:
        """Editor markers (button number…); absent from the compiled version."""

    def paint(
        self,
        painter: QPainter,
        option: QStyleOptionGraphicsItem,
        widget: QWidget | None = None,
    ) -> None:
        self.paint_content(painter)
        self.paint_overlays(painter, option)
        if self.isSelected():
            pen = QPen(SELECTION_COLOR, 1.0, Qt.PenStyle.DashLine)
            pen.setCosmetic(True)
            painter.setPen(pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRect(QRectF(0, 0, self._size.width(), self._size.height()))

    # -- events --------------------------------------------------------------
    def itemChange(self, change: QGraphicsItem.GraphicsItemChange, value: Any) -> Any:
        scene = self.menu_scene()
        if scene is not None:
            if change == QGraphicsItem.GraphicsItemChange.ItemPositionChange and not self._syncing:
                return scene.constrain_position(self, value)
            if change == QGraphicsItem.GraphicsItemChange.ItemPositionHasChanged:
                scene.item_geometry_changed()
        return super().itemChange(change, value)

    def mouseDoubleClickEvent(self, event: QGraphicsSceneMouseEvent) -> None:
        scene = self.menu_scene()
        # With Ctrl the second of two quick clicks is a click, not a double click: each adds the
        # element to the selection or takes it out.
        toggling = event.modifiers() & Qt.KeyboardModifier.ControlModifier
        if scene is not None and not scene.simulation and not toggling:
            if event.button() != Qt.MouseButton.LeftButton:
                scene.narrow_to(self.element_id)
                scene.request_edit(self.element_id)
                event.accept()
                return
            scene.double_clicked(self.element_id)  # picked out and edited at the release
        super().mouseDoubleClickEvent(event)  # QGraphicsItem: a press


class TextItem(ElementItem):
    def paint_content(self, painter: QPainter) -> None:
        element = self.display_element()
        assert isinstance(element, TextElement)
        paint_text(painter, element)


class ImageItem(ElementItem):
    def paint_content(self, painter: QPainter) -> None:
        element = self.display_element()
        assert isinstance(element, ImageElement)
        paint_image(painter, element)


class ShapeItem(ElementItem):
    def paint_content(self, painter: QPainter) -> None:
        element = self.display_element()
        assert isinstance(element, ShapeElement)
        paint_shape(painter, element)


class ButtonItem(ElementItem):
    """Button: its appearance depends on the displayed state (preview or remote simulation)."""

    def paint_content(self, painter: QPainter) -> None:
        element = self.display_element()
        assert isinstance(element, Button)
        scene = self.menu_scene()
        state = scene.display_state_for(self) if scene is not None else ButtonState.NORMAL
        paint_button(painter, element, state)

    def paint_overlays(self, painter: QPainter, option: QStyleOptionGraphicsItem) -> None:
        scene = self.menu_scene()
        if scene is None or scene.simulation or not scene.show_badges:
            return
        # Numbered badge (gold = button selected by default), of constant size on screen.
        lod = max(option.levelOfDetailFromTransform(painter.worldTransform()), 0.01)
        radius = 11.0 / lod
        center = QPointF(radius + 3.0 / lod, radius + 3.0 / lod)
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setPen(QPen(QColor("white"), 1.2 / lod))
        painter.setBrush(
            QColor("#d97706") if scene.is_default_button(self.element_id) else QColor("#2563eb")
        )
        painter.drawEllipse(center, radius, radius)
        font = QFont()
        font.setPixelSize(max(1, round(13 / lod)))
        font.setBold(True)
        painter.setFont(font)
        painter.setPen(QColor("white"))
        area = QRectF(center.x() - radius, center.y() - radius, 2 * radius, 2 * radius)
        painter.drawText(
            area,
            str(scene.button_number(self.element_id)),
            QTextOption(Qt.AlignmentFlag.AlignCenter),
        )
        painter.restore()

    def mousePressEvent(self, event: QGraphicsSceneMouseEvent) -> None:
        scene = self.menu_scene()
        if scene is not None and scene.simulation:
            scene.simulate_click(self.element_id)
            event.accept()
            return
        super().mousePressEvent(event)


def create_item(element: MenuElement) -> ElementItem:
    """Makes the item suited to the type of element."""
    if isinstance(element, Button):
        return ButtonItem(element)
    if isinstance(element, TextElement):
        return TextItem(element)
    if isinstance(element, ImageElement):
        return ImageItem(element)
    return ShapeItem(element)
