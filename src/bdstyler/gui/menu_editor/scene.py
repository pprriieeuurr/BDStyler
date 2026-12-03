"""Scène d'édition d'un menu : reflète le modèle ; sélection, aimantation, aperçu, simulation."""

from __future__ import annotations

import contextlib
import math
from collections.abc import Callable, Iterable
from typing import Any

from PySide6.QtCore import QLineF, QObject, QPointF, QRect, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QKeyEvent, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QGraphicsScene, QGraphicsSceneMouseEvent

from bdstyler.i18n import tr
from bdstyler.models import BackgroundKind, ButtonState, Direction, Menu

from .. import operations as ops
from ..document import ProjectDocument
from ..painting import draw_pixmap_fitted, paint_missing
from ..qt_utils import load_pixmap, to_qcolor, to_rect
from .items import ButtonItem, ElementItem, create_item

_DIRECTION_COLORS = {
    Direction.UP: QColor("#34d399"),
    Direction.DOWN: QColor("#60a5fa"),
    Direction.LEFT: QColor("#f472b6"),
    Direction.RIGHT: QColor("#fbbf24"),
}
_SIMULATION_KEYS = {
    Qt.Key.Key_Up: Direction.UP,
    Qt.Key.Key_Down: Direction.DOWN,
    Qt.Key.Key_Left: Direction.LEFT,
    Qt.Key.Key_Right: Direction.RIGHT,
}
_NUDGE_KEYS = {
    Qt.Key.Key_Up: (0, -1),
    Qt.Key.Key_Down: (0, 1),
    Qt.Key.Key_Left: (-1, 0),
    Qt.Key.Key_Right: (1, 0),
}


class MenuScene(QGraphicsScene):
    """Scène d'un menu ; sa taille est celle du plan graphique (1920×1080 ou 1280×720)."""

    buttonActivated = Signal(str)  # simulation : identifiant du bouton validé
    editRequested = Signal(str)  # double-clic sur un élément : identifiant

    def __init__(self, doc: ProjectDocument, menu_id: str, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._doc = doc
        self._menu_id = menu_id
        self._items: dict[str, ElementItem] = {}
        self._rebuilding = False
        self._connections: list[tuple[Any, Callable[..., Any]]] = []
        self._press_positions: dict[str, QPointF] = {}

        # Réglages d'affichage (pilotés par la fenêtre principale)
        self.snap_enabled = True
        self.grid_size = 10
        self.show_grid = False
        self.show_safe_area = False
        self.show_navigation = False
        self.show_badges = True
        self.preview_state = ButtonState.NORMAL

        # Simulation de la télécommande
        self.simulation = False
        self._sim_focus: str | None = None
        self._sim_activated: str | None = None
        self._sim_timer = QTimer(self)
        self._sim_timer.setSingleShot(True)
        self._sim_timer.setInterval(250)
        self._sim_timer.timeout.connect(self._sim_release)

        for signal, slot in (
            (doc.elementAdded, self._on_element_added),
            (doc.elementRemoved, self._on_element_removed),
            (doc.elementChanged, self._on_element_changed),
            (doc.menuChanged, self._on_menu_changed),
        ):
            signal.connect(slot)
            self._connections.append((signal, slot))
        self.selectionChanged.connect(self._on_selection_changed)
        self._rebuild()

    # ------------------------------------------------------------------ accès
    @property
    def menu_id(self) -> str:
        return self._menu_id

    @property
    def document(self) -> ProjectDocument:
        return self._doc

    def menu(self) -> Menu | None:
        return self._doc.project.get_menu(self._menu_id)

    def item_for(self, element_id: str) -> ElementItem | None:
        return self._items.get(element_id)

    def dispose(self) -> None:
        """Détache la scène du document (à appeler avant de détruire l'onglet)."""
        for signal, slot in self._connections:
            # Déjà déconnecté ou objet détruit : rien à faire.
            with contextlib.suppress(RuntimeError, TypeError):
                signal.disconnect(slot)
        self._connections.clear()
        self._sim_timer.stop()

    # ------------------------------------------------------------- réglages
    def snap_grid(self) -> float | None:
        return float(self.grid_size) if self.snap_enabled and self.grid_size > 0 else None

    def set_snap(self, enabled: bool) -> None:
        self.snap_enabled = enabled

    def set_grid_size(self, size: int) -> None:
        self.grid_size = max(1, size)
        self.update()

    def set_show_grid(self, show: bool) -> None:
        self.show_grid = show
        self.update()

    def set_show_safe_area(self, show: bool) -> None:
        self.show_safe_area = show
        self.update()

    def set_show_navigation(self, show: bool) -> None:
        self.show_navigation = show
        self.update()

    def set_show_badges(self, show: bool) -> None:
        self.show_badges = show
        self.update()

    def set_preview_state(self, state: ButtonState) -> None:
        self.preview_state = state
        self.update()

    # ------------------------------------------------------------ synchronisation
    def _rebuild(self) -> None:
        self._rebuilding = True
        try:
            for item in list(self._items.values()):
                self.removeItem(item)
            self._items.clear()
            menu = self.menu()
            if menu is None:
                return
            self.setSceneRect(QRectF(0, 0, *menu.size))
            for element in menu.elements:
                self._add_item_for(element)
            self._restack()
        finally:
            self._rebuilding = False
        self.update()

    def _add_item_for(self, element: Any) -> None:
        item = create_item(element)
        item.apply_interaction_mode(simulation=self.simulation)
        self.addItem(item)
        self._items[element.id] = item

    def _restack(self) -> None:
        menu = self.menu()
        if menu is None:
            return
        for index, element in enumerate(menu.elements):
            item = self._items.get(element.id)
            if item is not None:
                item.setZValue(index)

    def _on_element_added(self, menu_id: str, element_id: str) -> None:
        menu = self.menu()
        if menu_id != self._menu_id or menu is None:
            return
        element = menu.get_element(element_id)
        if element is not None:
            self._add_item_for(element)
            self._restack()

    def _on_element_removed(self, menu_id: str, element_id: str) -> None:
        if menu_id != self._menu_id:
            return
        item = self._items.pop(element_id, None)
        if item is not None:
            self.removeItem(item)
        self.update()

    def _on_element_changed(self, menu_id: str, element_id: str) -> None:
        if menu_id != self._menu_id:
            return
        item = self._items.get(element_id)
        if item is not None:
            item.sync_from_model()
        self.update()

    def _on_menu_changed(self, menu_id: str) -> None:
        menu = self.menu()
        if menu_id != self._menu_id or menu is None:
            return
        new_rect = QRectF(0, 0, *menu.size)
        if self.sceneRect() != new_rect:
            self.setSceneRect(new_rect)
        for item in self._items.values():
            item.sync_from_model()
        self._restack()
        self.update()

    def _on_selection_changed(self) -> None:
        if self._rebuilding:
            return
        selected = self._selected_items()
        single = selected[0] if len(selected) == 1 and not self.simulation else None
        for item in self._items.values():
            item.set_handles_visible(item is single and not item.element.locked)
        self.update()

    # --------------------------------------------------------------- sélection
    def _selected_items(self) -> list[ElementItem]:
        return [item for item in self.selectedItems() if isinstance(item, ElementItem)]

    def selected_ids(self) -> list[str]:
        """Identifiants sélectionnés, dans l'ordre d'empilement."""
        menu = self.menu()
        if menu is None:
            return []
        selected = {item.element_id for item in self._selected_items()}
        return [element.id for element in menu.elements if element.id in selected]

    def select_ids(self, element_ids: Iterable[str]) -> None:
        wanted = set(element_ids)
        self.clearSelection()
        for element_id, item in self._items.items():
            if element_id in wanted:
                item.setSelected(True)

    def select_all(self) -> None:
        for item in self._items.values():
            if item.isVisible():
                item.setSelected(True)

    # ------------------------------------------------- services pour les items
    def constrain_position(self, item: ElementItem, pos: QPointF) -> QPointF:
        """Aimante sur la grille et garde l'élément entièrement dans le cadre."""
        x, y = pos.x(), pos.y()
        step = self.snap_grid()
        if step:
            x, y = round(x / step) * step, round(y / step) * step
        frame = self.sceneRect()
        size = item.size()
        x = min(max(x, frame.left()), max(frame.left(), frame.right() - size.width()))
        y = min(max(y, frame.top()), max(frame.top(), frame.bottom() - size.height()))
        return QPointF(x, y)

    def commit_geometries(self, items: Iterable[ElementItem]) -> None:
        """Écrit dans le modèle (commande annulable) la position/taille actuelle des items."""
        items = list(items)
        rects = {item.element_id: to_rect(item.scene_rect()) for item in items}
        resized = any(
            (rects[i.element_id].width, rects[i.element_id].height)
            != (i.element.rect.width, i.element.rect.height)
            for i in items
        )
        changed = ops.set_geometries(
            self._doc,
            self._menu_id,
            rects,
            text=tr("Redimensionner") if resized else tr("Déplacer"),
        )
        if not changed:  # rien à écrire : on remet l'aperçu exactement sur le modèle
            for item in items:
                item.sync_from_model()

    def item_geometry_changed(self) -> None:
        if self.show_navigation:
            self.update()

    def request_edit(self, element_id: str) -> None:
        self.editRequested.emit(element_id)

    def button_number(self, element_id: str) -> int:
        menu = self.menu()
        if menu is not None:
            for number, button in enumerate(menu.buttons(), 1):
                if button.id == element_id:
                    return number
        return 0

    def is_default_button(self, element_id: str) -> bool:
        menu = self.menu()
        default = menu.default_button() if menu is not None else None
        return default is not None and default.id == element_id

    def display_state_for(self, item: ElementItem) -> ButtonState:
        if self.simulation:
            if item.element_id == self._sim_activated:
                return ButtonState.ACTIVATED
            if item.element_id == self._sim_focus:
                return ButtonState.SELECTED
            return ButtonState.NORMAL
        return self.preview_state

    # ------------------------------------------------------------- souris / clavier
    def mousePressEvent(self, event: QGraphicsSceneMouseEvent) -> None:
        super().mousePressEvent(event)
        if event.button() == Qt.MouseButton.LeftButton and not self.simulation:
            self._press_positions = {
                item.element_id: QPointF(item.pos()) for item in self._selected_items()
            }

    def mouseReleaseEvent(self, event: QGraphicsSceneMouseEvent) -> None:
        super().mouseReleaseEvent(event)
        if event.button() != Qt.MouseButton.LeftButton or not self._press_positions:
            return
        start, self._press_positions = self._press_positions, {}
        moved = [
            item
            for item in self._selected_items()
            if item.element_id in start and item.pos() != start[item.element_id]
        ]
        if moved:
            self.commit_geometries(moved)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        key = event.key()
        if self.simulation:
            self._simulation_key(event)
            return
        if key in _NUDGE_KEYS and self.selectedItems():
            step = 10 if event.modifiers() & Qt.KeyboardModifier.ShiftModifier else 1
            dx, dy = _NUDGE_KEYS[Qt.Key(key)]
            ops.nudge_elements(self._doc, self._menu_id, self.selected_ids(), dx * step, dy * step)
            event.accept()
        elif key in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace):
            ops.delete_elements(self._doc, self._menu_id, self.selected_ids())
            event.accept()
        elif key == Qt.Key.Key_Escape:
            self.clearSelection()
            event.accept()
        else:
            super().keyPressEvent(event)

    # ------------------------------------------------------------------ simulation
    def set_simulation(self, enabled: bool) -> None:
        """Mode « télécommande » : flèches = navigation, Entrée = valider ; plus d'édition."""
        if enabled == self.simulation:
            return
        self.simulation = enabled
        self._sim_activated = None
        self._sim_timer.stop()
        menu = self.menu()
        default = menu.default_button() if menu is not None else None
        self._sim_focus = default.id if (enabled and default is not None) else None
        if enabled:
            self.clearSelection()
        for item in self._items.values():
            item.apply_interaction_mode(simulation=enabled)
            if isinstance(item, ButtonItem):
                item.setCursor(
                    Qt.CursorShape.PointingHandCursor if enabled else Qt.CursorShape.ArrowCursor
                )
        if enabled:
            self.setFocus()
        self.update()

    def simulation_focus(self) -> str | None:
        return self._sim_focus

    def _simulation_key(self, event: QKeyEvent) -> None:
        key = event.key()
        if key in _SIMULATION_KEYS:
            self._sim_move(_SIMULATION_KEYS[Qt.Key(key)])
            event.accept()
        elif key in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            self._sim_activate()
            event.accept()
        else:
            event.ignore()

    def _sim_move(self, direction: Direction) -> None:
        menu = self.menu()
        button = menu.get_button(self._sim_focus) if menu is not None else None
        if menu is None or button is None:
            return
        target = button.navigation.get(direction)
        if target is not None and menu.get_button(target) is not None:
            self._sim_focus = target
            self.update()

    def _sim_activate(self) -> None:
        if self._sim_focus is None:
            return
        self._sim_activated = self._sim_focus
        self.update()
        self.buttonActivated.emit(self._sim_focus)
        self._sim_timer.start()

    def _sim_release(self) -> None:
        self._sim_activated = None
        self.update()

    def simulate_click(self, element_id: str) -> None:
        """Clic souris sur un bouton en simulation : le sélectionne puis le valide."""
        self._sim_focus = element_id
        self._sim_activate()

    # --------------------------------------------------------------------- dessin
    def drawBackground(self, painter: QPainter, rect: QRectF | QRect) -> None:
        menu = self.menu()
        if menu is None:
            return
        canvas = self.sceneRect()
        background = menu.background
        painter.save()
        painter.setClipRect(canvas)
        painter.fillRect(canvas, to_qcolor(background.color))
        if background.kind is BackgroundKind.IMAGE:
            pixmap = load_pixmap(background.image_path)
            if pixmap is not None:
                draw_pixmap_fitted(painter, pixmap, canvas, background.fit)
            else:
                paint_missing(painter, canvas, tr("Image de fond introuvable"))
        elif background.kind is BackgroundKind.VIDEO:
            name = background.video_path.name if background.video_path else tr("aucune vidéo")
            paint_missing(painter, canvas, tr("Vidéo de fond en boucle\n{name}").format(name=name))
        painter.restore()
        if self.show_grid:
            self._paint_grid(painter, canvas)

    def _paint_grid(self, painter: QPainter, canvas: QRectF) -> None:
        step = self.grid_size
        if step <= 0 or step * painter.worldTransform().m11() < 6:  # trop dense : illisible
            return
        pen = QPen(QColor(255, 255, 255, 30))
        pen.setCosmetic(True)
        painter.setPen(pen)
        lines: list[QLineF] = []
        x = canvas.left()
        while x <= canvas.right():
            lines.append(QLineF(x, canvas.top(), x, canvas.bottom()))
            x += step
        y = canvas.top()
        while y <= canvas.bottom():
            lines.append(QLineF(canvas.left(), y, canvas.right(), y))
            y += step
        painter.drawLines(lines)

    def drawForeground(self, painter: QPainter, rect: QRectF | QRect) -> None:
        painter.save()
        pen = QPen(QColor(255, 255, 255, 90), 1.0)
        pen.setCosmetic(True)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRect(self.sceneRect())
        if self.show_safe_area:
            self._paint_safe_areas(painter)
        if self.show_navigation and not self.simulation:
            self._paint_navigation(painter)
        painter.restore()

    def _paint_safe_areas(self, painter: QPainter) -> None:
        canvas = self.sceneRect()
        # Repères de diffusion usuels (SMPTE) : action 93 %, titre 90 %. Ce ne sont pas des
        # contraintes du format Blu-ray, juste une aide contre le surbalayage de certains écrans.
        for margin, color in ((0.035, "#22c55e"), (0.05, "#f59e0b")):
            inner = canvas.adjusted(
                canvas.width() * margin,
                canvas.height() * margin,
                -canvas.width() * margin,
                -canvas.height() * margin,
            )
            pen = QPen(QColor(color), 1.0, Qt.PenStyle.DashLine)
            pen.setCosmetic(True)
            painter.setPen(pen)
            painter.drawRect(inner)

    def _paint_navigation(self, painter: QPainter) -> None:
        """Flèches de navigation : une couleur par direction, renforcées autour de la sélection."""
        menu = self.menu()
        if menu is None:
            return
        scale = max(painter.worldTransform().m11(), 0.01)
        selected = set(self.selected_ids())
        offsets = {  # décale les liens aller/retour pour qu'ils ne se superposent pas
            Direction.UP: QPointF(-6, 0),
            Direction.DOWN: QPointF(6, 0),
            Direction.LEFT: QPointF(0, -6),
            Direction.RIGHT: QPointF(0, 6),
        }
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        for button in menu.buttons():
            source = self._items.get(button.id)
            if source is None or not source.isVisible():
                continue
            src = source.scene_rect()
            for direction in Direction:
                target_id = button.navigation.get(direction)
                target = self._items.get(target_id) if target_id else None
                if target is None or not target.isVisible():
                    continue
                dst = target.scene_rect()
                emphasised = button.id in selected or target_id in selected
                color = QColor(_DIRECTION_COLORS[direction])
                color.setAlpha(255 if emphasised or not selected else 90)
                shift = offsets[direction] / scale
                start = _edge_midpoint(src, direction) + shift
                end = _boundary_entry(start, dst)
                if end is None:
                    continue
                pen = QPen(color, 2.0 if emphasised else 1.5)
                pen.setCosmetic(True)
                painter.setPen(pen)
                painter.setBrush(color)
                painter.drawLine(start, end)
                painter.drawPolygon(_arrow_head(start, end, 12.0 / scale))


# ---------------------------------------------------------------------------
# Petites fonctions géométriques du dessin des flèches
# ---------------------------------------------------------------------------
def _edge_midpoint(rect: QRectF, direction: Direction) -> QPointF:
    center = rect.center()
    if direction is Direction.UP:
        return QPointF(center.x(), rect.top())
    if direction is Direction.DOWN:
        return QPointF(center.x(), rect.bottom())
    if direction is Direction.LEFT:
        return QPointF(rect.left(), center.y())
    return QPointF(rect.right(), center.y())


def _boundary_entry(start: QPointF, target: QRectF) -> QPointF | None:
    """Point où le segment [start → centre de target] entre dans le rectangle ``target``."""
    center = target.center()
    vx, vy = start.x() - center.x(), start.y() - center.y()
    half_w, half_h = target.width() / 2, target.height() / 2
    ratio = max(abs(vx) / half_w if half_w else 0.0, abs(vy) / half_h if half_h else 0.0)
    if ratio <= 1.0:  # le départ est déjà dans la cible : pas de flèche lisible
        return None
    return QPointF(center.x() + vx / ratio, center.y() + vy / ratio)


def _arrow_head(start: QPointF, end: QPointF, size: float) -> QPolygonF:
    dx, dy = end.x() - start.x(), end.y() - start.y()
    length = math.hypot(dx, dy) or 1.0
    ux, uy = dx / length, dy / length
    left = QPointF(end.x() - ux * size - uy * size * 0.45, end.y() - uy * size + ux * size * 0.45)
    right = QPointF(end.x() - ux * size + uy * size * 0.45, end.y() - uy * size - ux * size * 0.45)
    return QPolygonF([end, left, right])
