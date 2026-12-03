"""Éléments graphiques de la scène : un ``QGraphicsItem`` par élément du modèle.

Le modèle reste la source de vérité : un item se contente de *refléter* son élément
(:meth:`ElementItem.sync_from_model`). Pendant un glisser ou un redimensionnement l'item
bouge librement (aperçu en direct) ; la modification n'est écrite dans le modèle — via une
commande annulable — qu'au relâchement de la souris (voir ``MenuScene.commit_geometries``).
"""

from __future__ import annotations

import dataclasses
from typing import TYPE_CHECKING, Any

from PySide6.QtCore import QPointF, QRectF, QSizeF, Qt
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
from .geometry import HandleAnchor, resized_rect

if TYPE_CHECKING:
    from .scene import MenuScene

SELECTION_COLOR = QColor("#2d7ff9")


class _ResizeHandle(QGraphicsRectItem):
    """Poignée de redimensionnement : carré de taille constante à l'écran, quel que soit le zoom."""

    SIZE = 9.0

    def __init__(self, owner: ElementItem, anchor: HandleAnchor) -> None:
        half = self.SIZE / 2
        super().__init__(-half, -half, self.SIZE, self.SIZE, owner)
        self._owner = owner
        self._anchor = anchor
        self._start_rect: QRectF | None = None
        self._press_pos = QPointF()
        # ItemIgnoresTransformations : la poignée garde 9 px à l'écran à tout niveau de zoom.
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
        self._start_rect = self._owner.scene_rect()
        self._press_pos = event.scenePos()
        event.accept()

    def mouseMoveEvent(self, event: QGraphicsSceneMouseEvent) -> None:
        scene = self._owner.menu_scene()
        if self._start_rect is None or scene is None:
            return
        rect = resized_rect(
            self._start_rect,
            self._anchor,
            event.scenePos() - self._press_pos,
            bounds=scene.sceneRect(),
            grid=scene.snap_grid(),
        )
        self._owner.apply_scene_rect(rect)
        event.accept()

    def mouseReleaseEvent(self, event: QGraphicsSceneMouseEvent) -> None:
        if self._start_rect is None:
            return
        self._start_rect = None
        scene = self._owner.menu_scene()
        if scene is not None:
            scene.commit_geometries([self._owner])
        event.accept()


class ElementItem(QGraphicsItem):
    """Item associé à un élément de menu."""

    MARGIN = 4.0  # marge de repeinture autour du cadre (contour de sélection)

    def __init__(self, element: MenuElement) -> None:
        super().__init__()
        self._element = element
        self._size = QSizeF(element.rect.width, element.rect.height)
        self._syncing = False  # vrai quand c'est le modèle qui déplace l'item (pas l'utilisateur)
        self._handles: list[_ResizeHandle] = []
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges, True)
        self.apply_interaction_mode(simulation=False)
        self.sync_from_model()

    # -- accès ---------------------------------------------------------------
    @property
    def element(self) -> MenuElement:
        return self._element

    @property
    def element_id(self) -> str:
        return self._element.id

    def menu_scene(self) -> MenuScene | None:
        from .scene import MenuScene  # import tardif : scene.py importe ce module

        scene = self.scene()
        return scene if isinstance(scene, MenuScene) else None

    def size(self) -> QSizeF:
        return QSizeF(self._size)

    def scene_rect(self) -> QRectF:
        """Rectangle de l'item en coordonnées de la scène (valeurs flottantes, aperçu compris)."""
        return QRectF(self.pos(), self._size)

    # -- synchronisation avec le modèle ----------------------------------------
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
        """Aperçu en direct d'un redimensionnement (le modèle n'est pas touché)."""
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
        """Édition : sélectionnable, déplaçable sauf verrouillé. Simulation : ni l'un ni l'autre."""
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, not simulation)
        self.setFlag(
            QGraphicsItem.GraphicsItemFlag.ItemIsMovable,
            not simulation and not self._element.locked,
        )
        if simulation:
            self.setSelected(False)
            self.set_handles_visible(False)

    # -- poignées --------------------------------------------------------------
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

    # -- dessin ----------------------------------------------------------------
    def boundingRect(self) -> QRectF:
        m = self.MARGIN
        return QRectF(0, 0, self._size.width(), self._size.height()).adjusted(-m, -m, m, m)

    def shape(self) -> QPainterPath:
        path = QPainterPath()
        path.addRect(QRectF(0, 0, self._size.width(), self._size.height()))
        return path

    def display_element(self) -> MenuElement:
        """Élément à peindre : le modèle, ou une copie à la taille d'aperçu en redimensionnement."""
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
        """Repères de l'éditeur (numéro de bouton…) ; absents de la version compilée."""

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

    # -- événements --------------------------------------------------------------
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
    def paint_content(self, painter: QPainter) -> None:
        element = self.display_element()
        assert isinstance(element, ShapeElement)
        paint_shape(painter, element)


class ButtonItem(ElementItem):
    """Bouton : son apparence dépend de l'état affiché (aperçu ou simulation de la télécommande)."""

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
        # Pastille numérotée (or = bouton sélectionné par défaut), de taille constante à l'écran.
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
    """Fabrique l'item adapté au type d'élément."""
    if isinstance(element, Button):
        return ButtonItem(element)
    if isinstance(element, TextElement):
        return TextItem(element)
    if isinstance(element, ImageElement):
        return ImageItem(element)
    return ShapeItem(element)
