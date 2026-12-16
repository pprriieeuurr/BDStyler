"""Graphics items of the scene: one ``QGraphicsItem`` per element of the model.

The model remains the source of truth: an item just *reflects* its element
(:meth:`ElementItem.sync_from_model`). During a drag or a resize the item moves freely (live
preview); the change is only written to the model — through an undoable command — when the
mouse is released (see ``MenuScene.commit_geometries``).

The origin of an item is the corner of the box of its element, and nothing turns the item itself:
the painters draw a shape turned in that frame, and what is drawn may go beyond the box (a shadow,
the outline of a text, a turned shape). The item keeps the rectangle that holds it all
(``effects.reach`` says how far it goes) for Qt to repaint it. What the user handles is the box
that he sees (:mod:`.geometry`): the frame, the handles and what a click takes are on the turned
box, and a shape turned a quarter turn is moved and resized by the box that it fills
(:meth:`ElementItem.placed_rect`).
"""

from __future__ import annotations

import dataclasses
from typing import TYPE_CHECKING, Any

from PySide6.QtCore import QEvent, QPointF, QRectF, QSizeF, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QPainter,
    QPainterPath,
    QPen,
    QPolygonF,
    QTextOption,
)
from PySide6.QtWidgets import (
    QGraphicsItem,
    QGraphicsRectItem,
    QGraphicsSceneMouseEvent,
    QStyleOptionGraphicsItem,
    QWidget,
)

from bdstyler.core import effects
from bdstyler.models import (
    Button,
    ButtonState,
    ImageElement,
    MenuElement,
    Rect,
    ShapeElement,
    TextElement,
    shapes,
)

from ..painting import paint_button, paint_image, paint_shape, paint_text
from ..qt_utils import to_rect
from .drag import Snapper
from .geometry import (
    HandleAnchor,
    edge_lines,
    handle_cursor,
    handle_position,
    placed_box,
    resized_rect,
    resized_turned,
    unturned_box,
)

if TYPE_CHECKING:
    from .scene import MenuScene

SELECTION_COLOR = QColor("#2d7ff9")


class _ResizeHandle(QGraphicsRectItem):
    """Resize handle: a square of constant size on screen, whatever the zoom.

    It resizes the box that its owner is placed by: the box of the element, but the one that it
    fills for a shape turned a quarter turn. On a shape turned by another angle it moves along
    the axes of the turned box, and snaps to nothing.

    The frame of the menu stops an edge that moves, and a handle never takes out of the frame an
    element that is in it (``ElementBase.in_frame``). The box of a shape may go beyond the frame:
    an edge that stands there, and that the handle does not carry, stays where it is; a step
    after which the check of the frame would refuse the shape (neither of its two boxes has a
    pixel in the menu) is refused, and the box stays as the last step left it. Nor does a handle
    make the box that it resizes wider or taller than the menu, or than that box was when the
    handle was pressed if it was larger: the edge that moves stops there. An element that is not
    in the frame when the handle is pressed (a text placed beyond the menu, a shape wholly
    outside it) is resized within the frame alone, as it always was: its box is cut at the edges
    of the menu, and a handle pulled into the menu brings it back.
    """

    SIZE = 9.0

    def __init__(self, owner: ElementItem, anchor: HandleAnchor) -> None:
        half = self.SIZE / 2
        super().__init__(-half, -half, self.SIZE, self.SIZE, owner)
        self._owner = owner
        self._anchor = anchor
        self._start_rect: QRectF | None = None  # the box that is resized, as of the press
        self._bounds = QRectF()  # how far an edge of it may go, as of the press
        #: The frame that the element was in at the press, and stays in; ``None``: it was not.
        self._kept_in: Rect | None = None
        #: How wide and tall the box may grow, as of the press; ``None``: the frame holds it.
        self._largest: QSizeF | None = None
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
        if event.button() != Qt.MouseButton.LeftButton:
            event.ignore()
            return
        scene = self._owner.menu_scene()
        self._start_rect = self._owner.placed_rect()
        self._press_pos = event.scenePos()
        self._snapper = scene.snapper({self._owner.element_id}) if scene is not None else None
        if scene is not None:
            # What holds for the whole drag is settled here, on the box as it is pressed: a box
            # that has come into the frame meanwhile may still go back to where it started.
            frame = scene.sceneRect()
            element = self._owner.element
            start = self._start_rect
            if element.in_frame(element.rect, to_rect(frame)):
                self._kept_in = to_rect(frame)
                self._bounds = frame.united(start)
                # The bounds reach beyond the frame where the box does: they would let it grow
                # past the size of the menu, one press after the other.
                self._largest = QSizeF(
                    max(frame.width(), start.width()), max(frame.height(), start.height())
                )
            else:
                self._kept_in = None
                self._bounds = frame
                self._largest = None
        event.accept()

    def mouseMoveEvent(self, event: QGraphicsSceneMouseEvent) -> None:
        scene = self._owner.menu_scene()
        snapper = self._snapper
        if self._start_rect is None or scene is None or snapper is None:
            return
        delta = event.scenePos() - self._press_pos
        rotation = self._owner.turn
        bounds, largest = self._bounds, self._largest
        if rotation % 90:
            turned = resized_turned(
                self._start_rect, self._anchor, delta, rotation, bounds=bounds, largest=largest
            )
            # ``None``: the box would leave these bounds, and it stays as it was.
            if turned is not None and self._stays_in_frame(turned):
                self._owner.apply_scene_rect(turned)
        else:
            rect = resized_rect(
                self._start_rect,
                self._anchor,
                delta,
                bounds=bounds,
                grid=snapper.grid,
                lines=snapper.lines,
                tolerance=snapper.tolerance,
                largest=largest,
            )
            if self._stays_in_frame(unturned_box(rect, rotation)):
                self._owner.apply_placed_rect(rect)
                scene.set_hit_lines(edge_lines(rect, self._anchor, snapper.lines))
        event.accept()

    def _stays_in_frame(self, rect: QRectF) -> bool:
        """Whether the element, shown in ``rect`` (scene coordinates), is still in the frame that
        it was in at the press: judged on the rectangle that a release there would write.
        """
        if self._kept_in is None:
            return True
        owner = self._owner
        return owner.element.in_frame(owner.settled_as(rect), self._kept_in)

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
        #: How far the element is turned and all that it draws, from the corner of the item, as
        #: of the last time Qt was told that the geometry changes: the model is never read for
        #: the geometry in between (see ``_measure``).
        self._rotation = 0
        self._bounds = QRectF()
        self._syncing = False  # true when the model moves the item (not the user)
        self._handles: list[_ResizeHandle] = []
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

    @property
    def turn(self) -> int:
        """How far the element is shown turned, in degrees clockwise (0 to 359): 0 for all but a
        shape."""
        return self._rotation

    def placed_rect(self) -> QRectF:
        """The box by which the element is placed, in scene coordinates (preview included): what
        a drag keeps in the frame and snaps, and what the handles resize.

        It is :meth:`scene_rect`, but for a shape turned a quarter turn: the box that it fills.
        """
        return placed_box(self.scene_rect(), self._rotation)

    def placed_offset(self) -> QPointF:
        """How far the corner of :meth:`placed_rect` is from the position of the item."""
        return placed_box(QRectF(QPointF(), self._size), self._rotation).topLeft()

    def settled_rect(self) -> Rect | None:
        """The rectangle of the element where the item shows it, in whole pixels: what is written
        to the model. The edges that are rounded are those of the box by which it is placed.

        ``None``: a rectangle that cannot be written because its box is beyond the limits of the
        coordinates, which only a hand-edited file allows (a shape turned a quarter turn whose
        box, ``ElementBase.extent``, is cut at the limits, or any element that a drag carries
        beyond them). The element keeps the rectangle that the model has.
        """
        try:
            return self.settled_as(self.scene_rect())
        except ValueError:  # ``Rect``: a coordinate beyond its limits
            return None

    def settled_as(self, rect: QRectF) -> Rect:
        """What :meth:`settled_rect` would be if the item showed its element in ``rect`` (scene
        coordinates): what a handle asks before it resizes anything.
        """
        return shapes.unturned(to_rect(placed_box(rect, self._rotation)), self._rotation)

    # -- synchronization with the model ----------------------------------------
    def sync_from_model(self) -> None:
        rect = self._element.rect
        scene = self.menu_scene()
        self._syncing = True
        try:
            self.prepareGeometryChange()
            self._size = QSizeF(rect.width, rect.height)
            self._measure()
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
            self._measure()
            self.setPos(rect.topLeft())
            self._layout_handles()
        finally:
            self._syncing = False
        self.update()
        scene = self.menu_scene()
        if scene is not None:
            scene.item_geometry_changed()

    def apply_placed_rect(self, box: QRectF) -> None:
        """Live preview of a resize, told by the box that places the element (see
        :meth:`placed_rect`)."""
        self.apply_scene_rect(unturned_box(box, self._rotation))

    def _measure(self) -> None:
        """Reads what the geometry of the item depends on besides its size: how far the element
        is turned, and how far it draws beyond its box at the size shown (``effects.reach``).

        To call once Qt knows that the geometry changes (``prepareGeometryChange``), and only
        then: the document changes the model before it tells the scene, and a bounding rectangle
        read from the model in between would not be the one that Qt has on record.
        """
        self._rotation = self._element_turn()
        left, top, right, bottom = effects.reach(self.display_element())
        drawn = QRectF(0, 0, self._size.width(), self._size.height())
        drawn.adjust(-left, -top, right, bottom)
        if self._rotation:  # the frame of a turned shape goes further than the shape itself
            drawn = drawn.united(self._frame().boundingRect())
        margin = self.MARGIN
        self._bounds = drawn.adjusted(-margin, -margin, margin, margin)

    def _element_turn(self) -> int:
        """How far the element is turned, in degrees clockwise (0 to 359)."""
        return 0

    def apply_interaction_mode(self, *, simulation: bool) -> None:
        """Editing: selectable, movable unless locked. Simulation: neither."""
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, not simulation)
        self.setFlag(
            QGraphicsItem.GraphicsItemFlag.ItemIsMovable,
            not simulation and not self._element.locked,
        )
        if simulation:
            self.setSelected(False)
            self.set_handles_visible(False)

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
        """Puts the handles on the frame of the element, each with the cursor of the way it
        pulls there."""
        width, height = self._size.width(), self._size.height()
        for handle in self._handles:
            anchor = handle.anchor
            handle.setPos(handle_position(anchor, width, height, self._rotation))
            cursor = handle_cursor(anchor, self._rotation)
            if handle.cursor().shape() != cursor:
                handle.setCursor(cursor)

    # -- drawing ----------------------------------------------------------------
    def _box(self) -> QRectF:
        """The box by which the element is placed, from the corner of the item."""
        return placed_box(QRectF(0, 0, self._size.width(), self._size.height()), self._rotation)

    def _frame(self) -> QPolygonF:
        """The corners of the box of the element as it is turned, from the corner of the item:
        where the frame of the selection is drawn, and what a click takes."""
        width, height = self._size.width(), self._size.height()
        corners = (HandleAnchor.NW, HandleAnchor.NE, HandleAnchor.SE, HandleAnchor.SW)
        return QPolygonF(
            [handle_position(corner, width, height, self._rotation) for corner in corners]
        )

    def boundingRect(self) -> QRectF:
        return QRectF(self._bounds)

    def shape(self) -> QPainterPath:
        path = QPainterPath()
        if self._rotation % 90:
            path.addPolygon(self._frame())
            path.closeSubpath()
        else:
            path.addRect(self._box())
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
            if self._rotation % 90:
                painter.drawPolygon(self._frame())
            else:
                painter.drawRect(self._box())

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
        if scene is not None and not scene.simulation:
            scene.narrow_to(self.element_id)
            scene.request_edit(self.element_id)
            event.accept()
            return
        super().mouseDoubleClickEvent(event)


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
    def _element_turn(self) -> int:
        element = self.element
        assert isinstance(element, ShapeElement)
        return element.rotation % 360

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
