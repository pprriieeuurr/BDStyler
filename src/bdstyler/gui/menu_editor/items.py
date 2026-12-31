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

The label of a video button placed apart from its picture (``Button.label_rect``) is a part of its
item: a click on its plate selects the button, which a drag moves with its label, and the frame
and the handles stay on the picture. A click on the plate of the button that is already selected
alone selects the label itself (``MenuScene.select_label``): a frame and handles on the plate,
which move and resize the label alone.

With several elements selected, handles around all of them (:class:`GroupHandle`, not children of
any item) resize them as one block (:mod:`.group_handles`); meanwhile each item shows the copy of
its element that the resize makes (:meth:`ElementItem.apply_preview`).
"""

from __future__ import annotations

import dataclasses
import math
from typing import TYPE_CHECKING, Any

from PySide6.QtCore import QEvent, QPointF, QRectF, QSizeF, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QFontMetricsF,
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
from bdstyler.core.snapping import Box, Line
from bdstyler.i18n import tr
from bdstyler.models import (
    Button,
    ButtonState,
    ImageElement,
    MenuElement,
    Rect,
    ShapeElement,
    TextElement,
    label_after_resize,
    shapes,
)

from ..design.tokens import current, is_warm
from ..painting import make_font, paint_button, paint_image, paint_shape, paint_text, words_box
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
    from .group_handles import GroupHandles
    from .scene import MenuScene

#: Beneath the outline of a selected element: it stays in sight on what has the main color (and
#: does not show on a dark background).
_OUTLINE_HALO = QColor(0, 0, 0, 40)
#: Radius of the number of a button, in pixels of the screen, at least and at most: beside the
#: label of a wide button, and in the corner of any other.
_BADGE_BESIDE = (7.0, 14.0)
_BADGE_IN_CORNER = (6.5, 11.0)
#: A button shown shorter than this (pixels of the screen) has no number, which could no longer
#: stand beside its label; one shown smaller than the second on its shorter side has its number
#: astride its corner.
_BADGE_FROM_HEIGHT = 16
_BADGE_ASTRIDE_BELOW = 48
#: The number of the button selected by default: orange, apart from the main color of the others
#: (which are gray when that main color is orange or red).
_DEFAULT_BADGE = QColor("#d96b27")
_PLAIN_BADGE = QColor("#4b5563")
#: The least width and height that a resize handle gives a box (``geometry.resized_rect``).
_LEAST_SIZE = 16.0


class _ResizeHandle(QGraphicsRectItem):
    """Resize handle: a square of constant size on screen, whatever the zoom, white with a
    border of the main color.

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
        self.setPen(QPen(QColor(current().accent), 1.5))  # counted in the bounding rectangle
        self.setZValue(1_000_000)

    @property
    def anchor(self) -> HandleAnchor:
        return self._anchor

    def paint(
        self,
        painter: QPainter,
        option: QStyleOptionGraphicsItem,
        widget: QWidget | None = None,
    ) -> None:
        _paint_handle(painter, self)

    def mousePressEvent(self, event: QGraphicsSceneMouseEvent) -> None:
        # A locked element is resized by nothing, whatever handle it still shows.
        if event.button() != Qt.MouseButton.LeftButton or self._owner.element.locked:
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
            rect = self._label_within(rect)
            if self._stays_in_frame(unturned_box(rect, rotation)):
                self._owner.apply_placed_rect(rect)
                scene.set_hit_lines(edge_lines(rect, self._anchor, snapper.lines))
        event.accept()

    def _label_within(self, rect: QRectF) -> QRectF:
        """``rect``, the edges that the handle moves drawn back as far as a label apart from the
        picture, which follows them or the corner, would go beyond the frame: the edge stops
        where the label meets the frame, as it does for the picture. What this cannot settle,
        :meth:`_stays_in_frame` refuses.
        """
        element = self._owner.element
        frame = self._kept_in
        if frame is None or not isinstance(element, Button) or element.active_label() is None:
            return rect
        covered = element.footprint(self._owner.settled_as(rect))
        left, top, right, bottom = rect.left(), rect.top(), rect.right(), rect.bottom()
        anchor = self._anchor
        if anchor.moves_left:
            left += max(0, frame.x - covered.x)
        if anchor.moves_right:
            right -= max(0, covered.right - frame.right)
        if anchor.moves_top:
            top += max(0, frame.y - covered.y)
        if anchor.moves_bottom:
            bottom -= max(0, covered.bottom - frame.bottom)
        if right - left < _LEAST_SIZE or bottom - top < _LEAST_SIZE:
            return rect
        return QRectF(QPointF(left, top), QPointF(right, bottom))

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


class _LabelPart(QGraphicsRectItem):
    """What moves or resizes the label of a button apart from its picture while the label is
    selected. Like a resize handle of the picture, it keeps the mouse for the whole gesture,
    shows it, and writes it at the release of the left button; the mouse lost, the preview is
    dropped.
    """

    def __init__(self, owner: ButtonItem) -> None:
        super().__init__(owner)
        self._owner = owner
        self._start: QRectF | None = None  # the plate, in the scene, as of the press
        self._press_pos = QPointF()
        self._bounds = QRectF()  # how far an edge of the plate may go, as of the press
        self._snapper: Snapper | None = None
        self.setAcceptedMouseButtons(Qt.MouseButton.LeftButton)

    @property
    def owner(self) -> ButtonItem:
        return self._owner

    def _step_text(self) -> str:
        """The name of the undo step that the gesture makes."""
        raise NotImplementedError

    def _moved_box(
        self, start: QRectF, delta: QPointF, snapper: Snapper
    ) -> tuple[QRectF, tuple[Line, ...]]:
        """Where the plate goes, the mouse gone ``delta`` from where it was pressed, and the
        lines that it lies on there."""
        raise NotImplementedError

    def mousePressEvent(self, event: QGraphicsSceneMouseEvent) -> None:
        scene = self._owner.menu_scene()
        box = self._owner.label_scene_box()
        if (
            event.button() != Qt.MouseButton.LeftButton
            or self._owner.element.locked
            or scene is None
            or box is None
        ):
            event.ignore()
            return
        self._start = box
        self._press_pos = event.scenePos()
        self._bounds = scene.sceneRect().united(box)
        self._snapper = scene.snapper()  # the lines of its own picture too
        event.accept()

    def mouseMoveEvent(self, event: QGraphicsSceneMouseEvent) -> None:
        scene = self._owner.menu_scene()
        if self._start is None or self._snapper is None or scene is None:
            return
        box, lines = self._moved_box(self._start, event.scenePos() - self._press_pos, self._snapper)
        self._owner.apply_label_box(box)
        scene.set_hit_lines(lines)
        event.accept()

    def mouseReleaseEvent(self, event: QGraphicsSceneMouseEvent) -> None:
        if self._start is None or event.button() != Qt.MouseButton.LeftButton:
            return
        self._start = self._snapper = None
        scene = self._owner.menu_scene()
        if scene is not None:
            scene.set_hit_lines(())
            scene.commit_label(self._owner, self._step_text())
        event.accept()

    def sceneEvent(self, event: QEvent) -> bool:
        # the mouse lost without the release, which has written the change (see _ResizeHandle)
        if event.type() == QEvent.Type.UngrabMouse and self._start is not None:
            self._start = self._snapper = None
            self._owner.drop_label_preview()
            scene = self._owner.menu_scene()
            if scene is not None:
                scene.set_hit_lines(())
        return super().sceneEvent(event)


class _LabelGrip(_LabelPart):
    """The plate of a selected label: its dashed frame, and what moves it."""

    def __init__(self, owner: ButtonItem) -> None:
        super().__init__(owner)
        self.setCursor(Qt.CursorShape.SizeAllCursor)
        self.setZValue(999_999)  # under the handles

    def paint(
        self,
        painter: QPainter,
        option: QStyleOptionGraphicsItem,
        widget: QWidget | None = None,
    ) -> None:
        painter.save()
        pen = QPen(QColor(current().accent), 1.5, Qt.PenStyle.DashLine)
        pen.setCosmetic(True)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRect(self.rect())
        painter.restore()

    def _step_text(self) -> str:
        return tr("Déplacer le texte")

    def _moved_box(
        self, start: QRectF, delta: QPointF, snapper: Snapper
    ) -> tuple[QRectF, tuple[Line, ...]]:
        box = start.translated(delta)
        placed = snapper.place(Box(box.x(), box.y(), box.width(), box.height()))
        return QRectF(QPointF(placed.x, placed.y), box.size()), placed.lines


class _LabelHandle(_LabelPart):
    """A resize handle of the plate of a selected label, as those of a picture look."""

    def __init__(self, owner: ButtonItem, anchor: HandleAnchor) -> None:
        super().__init__(owner)
        self._anchor = anchor
        half = _ResizeHandle.SIZE / 2
        self.setRect(-half, -half, _ResizeHandle.SIZE, _ResizeHandle.SIZE)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIgnoresTransformations, True)
        self.setCursor(anchor.cursor)
        self.setBrush(QBrush(QColor("white")))
        self.setPen(QPen(QColor(current().accent), 1.5))  # counted in the bounding rectangle
        self.setZValue(1_000_000)

    @property
    def anchor(self) -> HandleAnchor:
        return self._anchor

    def paint(
        self,
        painter: QPainter,
        option: QStyleOptionGraphicsItem,
        widget: QWidget | None = None,
    ) -> None:
        _paint_handle(painter, self)

    def _step_text(self) -> str:
        return tr("Redimensionner le texte")

    def _moved_box(
        self, start: QRectF, delta: QPointF, snapper: Snapper
    ) -> tuple[QRectF, tuple[Line, ...]]:
        rect = resized_rect(
            start,
            self._anchor,
            delta,
            bounds=self._bounds,
            grid=snapper.grid,
            lines=snapper.lines,
            tolerance=snapper.tolerance,
        )
        return rect, edge_lines(rect, self._anchor, snapper.lines)


class GroupHandle(QGraphicsRectItem):
    """A resize handle of the box around several selected elements: it looks like the handle of
    one, and gives what the mouse does with it to what resizes them (:class:`.GroupHandles`).

    It takes the right button too, and does nothing with it: a press of it on a handle that stands
    over the background would otherwise clear the selection before the menu opens.
    """

    def __init__(self, owner: GroupHandles, anchor: HandleAnchor) -> None:
        half = _ResizeHandle.SIZE / 2
        super().__init__(-half, -half, _ResizeHandle.SIZE, _ResizeHandle.SIZE)
        self._owner = owner
        self._anchor = anchor
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIgnoresTransformations, True)
        self.setAcceptedMouseButtons(Qt.MouseButton.LeftButton | Qt.MouseButton.RightButton)
        self.setCursor(anchor.cursor)
        self.setBrush(QBrush(QColor("white")))
        self.setPen(QPen(QColor(current().accent), 1.5))  # counted in the bounding rectangle
        self.setZValue(1_000_001)
        if anchor.fx != 0.5 and anchor.fy != 0.5:  # a corner, which may keep the proportions
            self.setToolTip(tr("Maj : inverser « Conserver les proportions »"))

    @property
    def anchor(self) -> HandleAnchor:
        return self._anchor

    def paint(
        self,
        painter: QPainter,
        option: QStyleOptionGraphicsItem,
        widget: QWidget | None = None,
    ) -> None:
        _paint_handle(painter, self)

    def mousePressEvent(self, event: QGraphicsSceneMouseEvent) -> None:
        left = event.button() == Qt.MouseButton.LeftButton
        if left and not self._owner.press(self._anchor, event.scenePos()):
            event.ignore()
            return
        event.accept()

    def mouseMoveEvent(self, event: QGraphicsSceneMouseEvent) -> None:
        self._owner.move(event.scenePos(), event.modifiers())
        event.accept()

    def mouseReleaseEvent(self, event: QGraphicsSceneMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._owner.release()
        event.accept()

    def sceneEvent(self, event: QEvent) -> bool:
        # the mouse lost without the release, which has written the change (see _ResizeHandle)
        if event.type() == QEvent.Type.UngrabMouse:
            self._owner.drop()
        return super().sceneEvent(event)


def _paint_handle(painter: QPainter, handle: QGraphicsRectItem) -> None:
    painter.save()
    owner = handle.parentItem()
    if isinstance(owner, ButtonItem):  # painted after the button, over its number
        clear = owner.clear_of_the_number(handle)
        if clear is not None:
            painter.setClipPath(clear, Qt.ClipOperation.IntersectClip)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setPen(QPen(QColor(current().accent), 1.5))  # the main color of now
    painter.setBrush(handle.brush())
    painter.drawRoundedRect(handle.rect().adjusted(0.5, 0.5, -0.5, -0.5), 2.0, 2.0)
    painter.restore()


class ElementItem(QGraphicsItem):
    """Item associated with a menu element."""

    MARGIN = 4.0  # repaint margin around the frame (selection outline)
    #: What the item shows instead of its element while a block is resized (apply_preview).
    _preview: MenuElement | None = None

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

    def boxes(self) -> list[QRectF]:
        """Where the element is drawn, from its corner."""
        return [QRectF(QPointF(0, 0), self._size)]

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

    def covered_rect(self) -> QRectF:
        """What the element covers in the scene as it is shown: :meth:`placed_rect`, and for a
        button its label apart from its picture.
        """
        return self.placed_rect()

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
        self._preview = None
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

    def apply_preview(self, element: MenuElement) -> None:
        """Shows ``element``, a copy of the element of the item that the resize of several
        elements made (its box, its label, its letters…); the model is not touched.
        """
        rect = element.rect
        self._syncing = True
        try:
            self.prepareGeometryChange()
            self._preview = element
            self._size = QSizeF(rect.width, rect.height)
            self._measure()
            self.setPos(rect.x, rect.y)
            self._layout_handles()
        finally:
            self._syncing = False
        self.update()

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

    def collidesWithPath(
        self,
        path: QPainterPath,
        mode: Qt.ItemSelectionMode = Qt.ItemSelectionMode.IntersectsItemShape,
    ) -> bool:
        # While a rubber band is drawn, a locked element collides with nothing, so that the band,
        # whose selection Qt works out here, does not take it: the frames that the templates put
        # around the screen would come with every band, and be deleted with the rest, or be what
        # an alignment aligns on. A click, Ctrl+A and the layers still select it.
        scene = self.menu_scene()
        if self._element.locked and scene is not None and scene.banding():
            return False
        return super().collidesWithPath(path, mode)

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
        if self._preview is not None:
            return self._preview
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
            self._paint_outline(painter)

    def _paint_outline(self, painter: QPainter) -> None:
        """Around a selected element: a line of the main color, dashed on a locked one, which can
        be neither moved nor resized. It goes round the box by which the element is placed, or
        round the corners of a shape turned by another angle than a quarter turn.
        """
        locked = self._element.locked
        painter.save()
        painter.setBrush(Qt.BrushStyle.NoBrush)
        if not locked:
            halo = QPen(_OUTLINE_HALO, 3.0)
            halo.setCosmetic(True)
            painter.setPen(halo)
            self._draw_frame(painter)
        style = Qt.PenStyle.DashLine if locked else Qt.PenStyle.SolidLine
        pen = QPen(QColor(current().accent), 1.5, style)
        pen.setCosmetic(True)
        painter.setPen(pen)
        self._draw_frame(painter)
        painter.restore()

    def _draw_frame(self, painter: QPainter) -> None:
        """Draws the frame of the element, with the pen that the painter has."""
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
        # With Ctrl (or Shift, see the view) the second of two quick clicks is a click, not a
        # double click: each adds the element to the selection or takes it out.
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

    def boxes(self) -> list[QRectF]:
        """Its words: the rest of its box shows nothing."""
        element = self.display_element()
        assert isinstance(element, TextElement)
        words = words_box(element)
        return [] if words.isEmpty() else [words]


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
    """Button: its appearance depends on the displayed state (preview or remote simulation).

    A label apart from its picture is drawn and hit with it; selected on its own
    (:meth:`set_label_selected`), it has a frame and handles of its own.
    """

    #: The label box shown while the mouse moves or resizes it, from the corner of the picture.
    _label_preview: Rect | None = None
    _label_selected = False
    _label_grip: _LabelGrip | None = None
    _label_handles: tuple[_LabelHandle, ...] = ()
    #: The number last drawn: its place (item coordinates), its radius (pixels of the screen) and
    #: the zoom; None when none was drawn.
    _number: tuple[QPointF, float, float] | None = None

    # -- the label apart from the picture ------------------------------------
    def label_box(self) -> QRectF | None:
        """The plate of the label apart from the picture, from the corner of the item, as shown
        now; ``None`` for a label inside the box of the button.
        """
        element = self.display_element()
        assert isinstance(element, Button)
        label = element.active_label()
        if label is None:
            return None
        box = label.moved(-element.rect.x, -element.rect.y)
        return QRectF(box.x, box.y, box.width, box.height)

    def label_scene_box(self) -> QRectF | None:
        """:meth:`label_box` in the scene."""
        box = self.label_box()
        return None if box is None else box.translated(self.pos())

    def covered_rect(self) -> QRectF:
        covered, label = super().covered_rect(), self.label_scene_box()
        return covered if label is None else covered.united(label)

    def label_selected(self) -> bool:
        return self._label_selected

    def set_label_selected(self, selected: bool) -> None:
        """Gives the label its frame and its handles, or takes them away."""
        if selected and self._label_grip is None:
            self._label_grip = _LabelGrip(self)
            self._label_handles = tuple(_LabelHandle(self, anchor) for anchor in HandleAnchor)
        self._label_selected = selected
        self._layout_label_parts()
        self.update()

    def label_parts(self) -> list[QGraphicsRectItem]:
        """What moves and resizes the label: the plate and its handles (empty before the label
        was first selected).
        """
        grip = self._label_grip
        return [] if grip is None else [grip, *self._label_handles]

    def apply_label_box(self, box: QRectF) -> None:
        """Live preview of the plate at ``box`` (scene coordinates); the model is not touched."""
        rect = to_rect(box.translated(-self.pos()))
        self.prepareGeometryChange()
        self._label_preview = rect
        self._measure()
        self._layout_handles()
        self.update()

    def drop_label_preview(self) -> None:
        if self._label_preview is None:
            return
        self.prepareGeometryChange()
        self._label_preview = None
        self._measure()
        self._layout_handles()
        self.update()

    def label_preview(self) -> Rect | None:
        """The plate being moved or resized, from the corner of the picture."""
        return self._label_preview

    def sync_from_model(self) -> None:
        self._label_preview = None
        super().sync_from_model()

    def display_element(self) -> MenuElement:
        shown = super().display_element()
        if self._preview is not None:  # with its own label box
            return shown
        model = self.element
        assert isinstance(shown, Button) and isinstance(model, Button)
        label = self._label_preview if self._label_preview is not None else model.label_rect
        if label is None:
            return shown
        if shown is not model:  # a resize: the label follows the picture as a release writes it
            label = label_after_resize(model.rect, shown.rect, label)
        return shown if label == shown.label_rect else dataclasses.replace(shown, label_rect=label)

    def _measure(self) -> None:
        super()._measure()
        box = self.label_box()
        if box is not None:
            margin = self.MARGIN
            self._bounds = self._bounds.united(box.adjusted(-margin, -margin, margin, margin))

    def shape(self) -> QPainterPath:
        path = super().shape()
        box = self.label_box()
        if box is not None:
            path.setFillRule(Qt.FillRule.WindingFill)  # where the two overlap, too
            path.addRect(box)
        return path

    def _layout_handles(self) -> None:
        super()._layout_handles()
        self._layout_label_parts()

    def _layout_label_parts(self) -> None:
        grip = self._label_grip
        if grip is None:
            return
        box = self.label_box()
        shown = self._label_selected and box is not None
        for part in (grip, *self._label_handles):
            part.setVisible(shown)
        if box is None:
            return
        grip.setRect(box)
        for handle in self._label_handles:
            anchor = handle.anchor
            handle.setPos(box.x() + anchor.fx * box.width(), box.y() + anchor.fy * box.height())

    # -- drawing ----------------------------------------------------------------
    def paint_content(self, painter: QPainter) -> None:
        element = self.display_element()
        assert isinstance(element, Button)
        scene = self.menu_scene()
        state = scene.display_state_for(self) if scene is not None else ButtonState.NORMAL
        frame = scene.thumbnail_frame(element) if scene is not None else None
        paint_button(painter, element, state, frame=frame)

    def clear_of_the_number(self, handle: QGraphicsRectItem) -> QPainterPath | None:
        """What of ``handle`` (its coordinates: pixels of the screen) does not cover the number
        of the button; None when it stands clear of it, or stands right on it, as one of a label
        laid over the picture can: cut out, it could not be seen, and the mouse would still take
        it. A number that stays in a small button, between its neighbors, is under the handles:
        they are painted after it.
        """
        if self._number is None:
            return None
        place, radius, zoom = self._number
        center = (place - handle.pos()) * zoom
        if math.hypot(center.x(), center.y()) <= radius:
            return None
        number = QPainterPath()
        number.addEllipse(center, radius + 1, radius + 1)
        box = QPainterPath()
        box.addRect(handle.boundingRect())
        return box.subtracted(number) if box.intersects(number) else None

    def paint_overlays(self, painter: QPainter, option: QStyleOptionGraphicsItem) -> None:
        self._number = None
        scene = self.menu_scene()
        if scene is None or scene.simulation or not scene.show_badges:
            return
        element = self.display_element()
        assert isinstance(element, Button)
        # The number of the button (orange: the one selected by default), of constant size on
        # screen: drawn in the pixels of the screen.
        lod = max(option.levelOfDetailFromTransform(painter.worldTransform()), 0.01)
        if self._size.height() * lod < _BADGE_FROM_HEIGHT:
            return
        # A handle of its own, or one of those around the several items selected, may stand on
        # its corner. Those of its text apart stand around the plate, outside the picture.
        handled = any(handle.isVisible() for handle in self._handles) or (
            self.isSelected() and bool(scene.group_handles())
        )
        place, radius = badge_place(
            element, self._size, lod, handled=handled, inside=self.label_selected()
        )
        if self._reaches_another(place, radius / lod):
            place, radius = badge_place(element, self._size, lod, inside=True)
        self._number = (place, radius, lod)
        center = painter.worldTransform().map(place)
        default = scene.is_default_button(self.element_id)
        painter.save()
        painter.resetTransform()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(0, 0, 0, 60))
        painter.drawEllipse(center + QPointF(0, 1.0), radius + 0.5, radius + 0.5)
        painter.setPen(QPen(QColor(255, 255, 255, 220), 1.0))
        painter.setBrush(_badge_color(default))
        painter.drawEllipse(center, radius, radius)
        font = painter.font()
        font.setPixelSize(max(8, round(radius * 1.15)))
        font.setBold(True)
        font.setStyleStrategy(QFont.StyleStrategy.NoSubpixelAntialias)  # no colored fringes
        painter.setFont(font)
        painter.setPen(QColor("white"))
        area = QRectF(center.x() - radius, center.y() - radius, 2 * radius, 2 * radius)
        painter.drawText(
            area,
            str(scene.button_number(self.element_id)),
            QTextOption(Qt.AlignmentFlag.AlignCenter),
        )
        painter.restore()

    def _reaches_another(self, place: QPointF, radius: float) -> bool:
        """Whether a number at ``place``, of ``radius`` in menu pixels, would go past this button
        well onto another button or the words of a text, and be read as its number or hide
        them. Less than half its radius over an edge does neither, and the buttons of a pop-up
        menu are that close: kept inside such a small button, the number would hide its label.
        """
        inner = QRectF(QPointF(0, 0), self._size).adjusted(radius, radius, -radius, -radius)
        scene = self.menu_scene()
        if scene is None or inner.contains(place):
            return False
        for item in scene.element_items():
            if item is self or not isinstance(item, ButtonItem | TextItem) or not item.isVisible():
                continue
            center = item.mapFromItem(self, place)
            if any(_distance(box, center) < radius / 2 for box in item.boxes()):
                return True
        return False

    def boxes(self) -> list[QRectF]:
        label = self.label_box()
        return super().boxes() + ([] if label is None else [label])

    def mousePressEvent(self, event: QGraphicsSceneMouseEvent) -> None:
        scene = self.menu_scene()
        if scene is not None and scene.simulation:
            scene.simulate_click(self.element_id)
            event.accept()
            return
        super().mousePressEvent(event)


def _badge_color(default: bool) -> QColor:
    if default:
        return _DEFAULT_BADGE
    accent = current().accent_strong
    return _PLAIN_BADGE if is_warm(accent) else QColor(accent)


def badge_place(
    button: Button, size: QSizeF, zoom: float, *, handled: bool = False, inside: bool = False
) -> tuple[QPointF, float]:
    """Where the number of ``button`` (of ``size`` menu pixels, seen at ``zoom``) goes, in its own
    coordinates, and its radius in pixels of the screen. At the left of a wide button, half-way
    up, as long as its label leaves room there; else in its top-left corner, smaller on a button
    that is small on screen, and there astride the corner so as to hide less of it. A small wide
    button whose label leaves only just room keeps its number half-way up, before the label: at
    the corner of a button that shows no box, it would stand apart. A button that is ``handled``
    (a handle may stand on its corner) and small has its number outside, clear of the handle.
    ``inside`` keeps it within the corner whatever its size: the handles of its text apart are
    around it, or what stands around it would take a number outside for its own.
    """
    width, height = size.width() * zoom, size.height() * zoom  # on screen
    wide = button.thumbnail_title_id is None and width >= 2 * height  # with a label inside
    room = _label_start(button, size) * zoom - 2 if wide else 0.0  # left of the label
    if wide:
        least, most = _BADGE_BESIDE
        # clear of the edge, or of the handle in the middle of that side
        edge = _ResizeHandle.SIZE / 2 + 2 if handled else 3.0
        radius = min(max(height * 0.32, 8.0), most, (room - edge) / 2, (height - 2) / 2)
        if radius >= least:
            x = min(max(radius + edge, height / 2), room - radius)
            return QPointF(x / zoom, size.height() / 2), radius
    least, most = _BADGE_IN_CORNER
    radius = min(max(height * 0.22, least), most)
    if min(width, height) < _BADGE_ASTRIDE_BELOW and not inside:
        if wide and not handled and room >= radius:
            return QPointF((room - radius) / zoom, size.height() / 2), radius
        # just clear of the square of the handle, on the diagonal
        clear = _ResizeHandle.SIZE / 2 + (radius + 1) / math.sqrt(2)
        offset = -clear / zoom if handled else 0.0
        return QPointF(offset, offset), radius
    inset = (radius + 3) / zoom
    return QPointF(inset, inset), radius


def _distance(box: QRectF, point: QPointF) -> float:
    """From ``point`` to the nearest point of ``box``."""
    return math.hypot(
        max(box.left() - point.x(), 0.0, point.x() - box.right()),
        max(box.top() - point.y(), 0.0, point.y() - box.bottom()),
    )


def _label_start(button: Button, size: QSizeF) -> float:
    """Where the label of ``button`` (of ``size``) begins, from its left edge: centered in the
    room that ``painting.paint_button`` gives it.
    """
    padding = max(8.0, button.style.normal.border_width + 4.0)
    metrics = QFontMetricsF(make_font(button.font))
    lines = button.label.split("\n")
    widest = max(metrics.horizontalAdvance(line) for line in lines)
    # only its left and right edges, which the height of the label does not change
    left, _, right, _ = shapes.label_box(
        button.style.shape, size.width(), size.height(), padding, 0.0, widest
    )
    return left + max(right - left - widest, 0.0) / 2


def create_item(element: MenuElement) -> ElementItem:
    """Makes the item suited to the type of element."""
    if isinstance(element, Button):
        return ButtonItem(element)
    if isinstance(element, TextElement):
        return TextItem(element)
    if isinstance(element, ImageElement):
        return ImageItem(element)
    return ShapeItem(element)
