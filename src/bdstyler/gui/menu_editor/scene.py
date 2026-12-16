"""Editing scene of a menu: reflects the model; selection, snapping, preview, simulation.

In simulation, the scene is the screen of a player: the arrows and Enter use the menu, the other
keys of the remote go to the main window (``remotePressed``), which plays the disc
(``core/playback.py``); a movie playing, or the stop, is then drawn over the menu
(:meth:`MenuScene.set_playback`).
"""

from __future__ import annotations

import contextlib
import math
from collections.abc import Callable, Iterable
from typing import Any

from PySide6.QtCore import QEvent, QLineF, QObject, QPointF, QRect, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QKeyEvent, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import (
    QGraphicsItem,
    QGraphicsScene,
    QGraphicsSceneMouseEvent,
    QGraphicsView,
)

from bdstyler.core.playback import Playback, RemoteKey, Screen, chapter_spans, screen_lines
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
_ACTIVATION_KEYS = (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space)
#: The other keys of the remote, on the keyboard (simulation).
_REMOTE_KEYS = {
    Qt.Key.Key_Home: RemoteKey.TOP_MENU,
    Qt.Key.Key_PageDown: RemoteKey.NEXT_CHAPTER,
    Qt.Key.Key_PageUp: RemoteKey.PREVIOUS_CHAPTER,
    Qt.Key.Key_End: RemoteKey.END,
}
#: What the player shows instead of the menu (simulation): a dark screen, its texts, the chapters.
_PLAYBACK_SCREEN = QColor(8, 10, 14)
_PLAYBACK_TEXT = QColor("#f9fafb")
_PLAYBACK_DIM = QColor("#d1d5db")
_PLAYBACK_KEYS = QColor("#9ca3af")
_PLAYBACK_NOTE = QColor("#fbbf24")
_CHAPTER_PLAYED = QColor("#1e40af")
_CHAPTER_PLAYING = QColor("#60a5fa")
_CHAPTER_AHEAD = QColor("#374151")
_CENTERED_WRAPPED = (
    Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop
).value | Qt.TextFlag.TextWordWrap.value
_NUDGE_KEYS = {
    Qt.Key.Key_Up: (0, -1),
    Qt.Key.Key_Down: (0, 1),
    Qt.Key.Key_Left: (-1, 0),
    Qt.Key.Key_Right: (1, 0),
}


class MenuScene(QGraphicsScene):
    """Scene of a menu; its size is that of the graphics plane (1920×1080 or 1280×720)."""

    buttonActivated = Signal(str)  # simulation: identifier of the activated button
    remotePressed = Signal(str)  # simulation: another key of the remote (a RemoteKey value)
    editRequested = Signal(str)  # double click on an element: identifier

    def __init__(self, doc: ProjectDocument, menu_id: str, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._doc = doc
        self._menu_id = menu_id
        self._items: dict[str, ElementItem] = {}
        self._rebuilding = False
        self._connections: list[tuple[Any, Callable[..., Any]]] = []
        self._press_positions: dict[str, QPointF] = {}

        # Display settings (driven by the main window)
        self.snap_enabled = True
        self.grid_size = 10
        self.show_grid = False
        self.show_safe_area = False
        self.show_navigation = False
        self.show_badges = True
        self.preview_state = ButtonState.NORMAL

        # Remote control simulation
        self.simulation = False
        self._sim_focus: str | None = None
        self._sim_activated: str | None = None
        self._playback: Playback | None = None  # a movie or the stop, drawn over the menu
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

    # ------------------------------------------------------------------ access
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
        """Detaches the scene from the document (to call before destroying the tab)."""
        for signal, slot in self._connections:
            # Already disconnected or object destroyed: nothing to do.
            with contextlib.suppress(RuntimeError, TypeError):
                signal.disconnect(slot)
        self._connections.clear()
        self._sim_timer.stop()

    # ------------------------------------------------------------- settings
    def snap_grid(self) -> float | None:
        return float(self.grid_size) if self.snap_enabled and self.grid_size > 0 else None

    def set_snap(self, enabled: bool) -> None:
        self.snap_enabled = enabled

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

    # ------------------------------------------------------------ synchronization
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

    # --------------------------------------------------------------- selection
    def _selected_items(self) -> list[ElementItem]:
        return [item for item in self.selectedItems() if isinstance(item, ElementItem)]

    def selected_ids(self) -> list[str]:
        """Selected identifiers, in stacking order."""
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

    # ------------------------------------------------- services for the items
    def constrain_position(self, item: ElementItem, pos: QPointF) -> QPointF:
        """Snaps to the grid and keeps the element entirely within the frame."""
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
        """Writes the current position/size of the items to the model (undoable command)."""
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
        if not changed:  # nothing to write: put the preview exactly back onto the model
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

    # ------------------------------------------------------------- mouse / keyboard
    def cancel_gesture(self) -> None:
        """Gives up the drag, the resize or the rubber band in progress, whose release will not
        come here: a right click opens the context menu, which takes it; Escape; or it went to a
        dialog or another window (seen at the next move without a button or the next press).
        Nothing is written: the elements are drawn again where the model has them, no item keeps
        the mouse and the rubber band is cleared. Without a gesture in progress, nothing changes.
        """
        grabber = self.mouseGrabberItem()
        if grabber is not None:  # otherwise it would take the next press, wherever it is
            grabber.ungrabMouse()  # a resize handle then drops its preview
        self._press_positions = {}
        # Qt keeps where the items it drags started until a release reaches one of them; left
        # over, the next drag would move its items from there (or from the corner of the menu).
        # A release without a button clears it and does nothing else.
        anyone = next(iter(self._items.values()), None)
        if anyone is not None:
            release = QGraphicsSceneMouseEvent(QEvent.Type.GraphicsSceneMouseRelease)
            QGraphicsItem.mouseReleaseEvent(anyone, release)
        for item in self._items.values():
            if not _at_its_model(item):
                item.sync_from_model()
        for view in self.views():
            mode = view.dragMode()
            if mode == QGraphicsView.DragMode.RubberBandDrag:  # a change of mode clears it
                view.setDragMode(QGraphicsView.DragMode.NoDrag)
                view.setDragMode(mode)

    def mousePressEvent(self, event: QGraphicsSceneMouseEvent) -> None:
        left, middle = Qt.MouseButton.LeftButton, Qt.MouseButton.MiddleButton
        if event.button() == left and (event.buttons() | middle) == (left | middle):
            # a new press of the left button: a gesture still in progress lost its release (to a
            # dialog, another window…) and would take this press; it is given up first. The
            # middle button may be held: it pans the view and never reaches the scene. Not with
            # the right one held, whose press may have taken the mouse and still holds it.
            self.cancel_gesture()
        super().mousePressEvent(event)
        if event.button() == Qt.MouseButton.LeftButton and not self.simulation:
            # the selection and the element grabbed: a Ctrl press on one that is not selected
            # yet selects it at the first move, and it is dragged with the others
            held = self._selected_items()
            grabbed = self.mouseGrabberItem()
            if isinstance(grabbed, ElementItem) and grabbed not in held:
                held.append(grabbed)
            if isinstance(grabbed, ElementItem):  # a drag (not a handle), which never resizes:
                for item in held:  # from the sizes of the model, which a resize whose release
                    if not _at_its_size(item):  # was lost may have left the items without
                        item.sync_from_model()
            self._press_positions = {item.element_id: QPointF(item.pos()) for item in held}

    def mouseMoveEvent(self, event: QGraphicsSceneMouseEvent) -> None:
        if not event.buttons() and (self._press_positions or self.mouseGrabberItem() is not None):
            # the mouse moves without a button while a gesture is in progress: its release went
            # elsewhere (a dialog, another window) and Qt now forgets the item that had the
            # mouse. The gesture is given up at once, before the next press is aimed: that press
            # then reaches what is drawn.
            self.cancel_gesture()
        super().mouseMoveEvent(event)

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
        for item in moved:  # whole pixels: a drag moves, it never resizes
            item.setPos(_whole(item.pos()))
        if moved:
            self.commit_geometries(moved)
        written = {item.element_id for item in moved}
        for element_id, other in self._items.items():
            # the others are drawn where the model has them: an arrow key pressed while the
            # button was held moved the model, or the element left the selection (the drag goes
            # on without it; Escape gives up the whole drag, see keyPressEvent); one that joined
            # the selection (Ctrl+A) had no start for Qt, which moved it from the corner
            if element_id not in written and (element_id in start or not _at_its_model(other)):
                other.sync_from_model()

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
            self.cancel_gesture()  # a drag or a resize in progress is given up, not written
            self.clearSelection()
            event.accept()
        else:
            super().keyPressEvent(event)

    # ------------------------------------------------------------------ simulation
    def set_simulation(self, enabled: bool) -> None:
        """Remote control mode: arrows = navigation, Enter = activate; no more editing."""
        if enabled == self.simulation:
            return
        self.simulation = enabled
        self._sim_activated = None
        self._playback = None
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

    def restart_simulation(self) -> None:
        """The menu is entered (again), as on a player: its default button has the focus."""
        if not self.simulation:
            return
        menu = self.menu()
        default = menu.default_button() if menu is not None else None
        self._sim_focus = default.id if default is not None else None
        self._sim_activated = None
        self._playback = None
        self.update()

    def set_playback(self, state: Playback | None) -> None:
        """What the simulated player shows instead of this menu: a movie or the stop, drawn over
        it (the menu cannot be used then); ``None``, or a menu: the menu itself.
        """
        shown = state if self.simulation and state is not None else None
        if shown is not None and shown.screen is Screen.MENU:
            shown = None
        if shown is not self._playback:
            self._playback = shown
            self.update()

    def playback(self) -> Playback | None:
        """The movie or the stop drawn over the menu; ``None``: the menu is shown."""
        return self._playback

    def playback_texts(self) -> list[str]:
        """The texts drawn over the menu: what the player shows, its notes, the keys."""
        state = self._playback
        if state is None:
            return []
        notes = [f"⚠ {note}" for note in state.notes]
        return [*screen_lines(state), *notes, _playback_keys(state)]

    def _simulation_key(self, event: QKeyEvent) -> None:
        key = event.key()
        if key in _REMOTE_KEYS:
            self.remotePressed.emit(_REMOTE_KEYS[Qt.Key(key)].value)
        elif key in _SIMULATION_KEYS:
            if self._playback is None:  # otherwise a movie, or the stop, hides the menu
                self._sim_move(_SIMULATION_KEYS[Qt.Key(key)])
        elif key in _ACTIVATION_KEYS:
            if self._playback is None:
                self._sim_activate()
        else:
            event.ignore()
            return
        event.accept()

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
        """Mouse click on a button in simulation: selects it, then activates it; nothing while a
        movie, or the stop, hides the menu.
        """
        if self._playback is not None:
            return
        self._sim_focus = element_id
        self._sim_activate()

    # --------------------------------------------------------------------- drawing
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
        if step <= 0 or step * painter.worldTransform().m11() < 6:  # too dense: unreadable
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
        if self.simulation and self._playback is not None:
            self._paint_playback(painter, self._playback)

    def _paint_playback(self, painter: QPainter, state: Playback) -> None:
        """The movie playing, or the stop, over the menu: what the player shows instead of it.
        The sizes are those of a 1080-line screen.
        """
        canvas = self.sceneRect()
        unit = canvas.height() / 1080
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.fillRect(canvas, _PLAYBACK_SCREEN)
        lines = screen_lines(state)
        top = canvas.top() + 280 * unit
        if state.screen is Screen.MOVIE and len(lines) == 3:
            name, chapter, tracks = lines
            top = self._paint_text(painter, name, top, 64, _PLAYBACK_TEXT, bold=True)
            top = self._paint_text(painter, chapter, top + 12 * unit, 34, _PLAYBACK_DIM)
            top = self._paint_chapters(painter, state, top + 32 * unit)
            top = self._paint_text(painter, tracks, top + 32 * unit, 32, _PLAYBACK_DIM)
        else:
            for line in lines:
                top = self._paint_text(
                    painter, line, top + 120 * unit, 56, _PLAYBACK_TEXT, bold=True
                )
        for note in state.notes:
            top = self._paint_text(painter, f"⚠ {note}", top + 28 * unit, 28, _PLAYBACK_NOTE)
        keys = _playback_keys(state)
        self._paint_text(painter, keys, canvas.bottom() - 90 * unit, 26, _PLAYBACK_KEYS)
        painter.restore()

    def _paint_text(
        self,
        painter: QPainter,
        text: str,
        top: float,
        size: float,
        color: QColor,
        *,
        bold: bool = False,
    ) -> float:
        """``text`` centered and wrapped from ``top``, ``size`` high on a 1080-line screen;
        returns its bottom.
        """
        canvas = self.sceneRect()
        font = QFont(painter.font())
        font.setPixelSize(max(1, round(size * canvas.height() / 1080)))
        font.setBold(bold)
        painter.setFont(font)
        painter.setPen(color)
        width = canvas.width() * 0.8
        area = QRectF(canvas.left() + (canvas.width() - width) / 2, top, width, canvas.height())
        return painter.drawText(area, _CENTERED_WRAPPED, text).bottom()

    def _paint_chapters(self, painter: QPainter, state: Playback, top: float) -> float:
        """The chapters of the movie on a line, the one playing lit; returns its bottom."""
        if state.title is None:
            return top
        canvas = self.sceneRect()
        unit = canvas.height() / 1080
        left, width = canvas.left() + canvas.width() * 0.15, canvas.width() * 0.7
        height, gap = 22 * unit, 4 * unit
        painter.setPen(Qt.PenStyle.NoPen)
        for number, (start, end) in enumerate(chapter_spans(state.title), 1):
            if number < state.chapter:
                painter.setBrush(_CHAPTER_PLAYED)
            else:
                painter.setBrush(_CHAPTER_PLAYING if number == state.chapter else _CHAPTER_AHEAD)
            span = QRectF(left + start * width, top, max((end - start) * width - gap, unit), height)
            painter.drawRoundedRect(span, height / 4, height / 4)
        return top + height

    def _paint_safe_areas(self, painter: QPainter) -> None:
        canvas = self.sceneRect()
        # Usual broadcast safe areas (SMPTE): action 93 %, title 90 %. These are not constraints of
        # the Blu-ray format, just an aid against the overscan of some screens.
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
        """Navigation arrows: one color per direction, emphasized around the selection."""
        menu = self.menu()
        if menu is None:
            return
        scale = max(painter.worldTransform().m11(), 0.01)
        selected = set(self.selected_ids())
        offsets = {  # offsets the back-and-forth links so that they do not overlap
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


def _playback_keys(state: Playback) -> str:
    """The keys that act on what the player shows instead of the menu (simulation)."""
    if state.screen is Screen.MOVIE:
        return tr("Pg préc. / Pg suiv. : chapitres · Fin : fin du titre · Origine : Top Menu")
    return tr("Origine : Top Menu")


def _at_its_size(item: ElementItem) -> bool:
    """Whether ``item`` is drawn at the size of its element (not at that of a resize preview)."""
    size, rect = item.size(), item.element.rect
    return (size.width(), size.height()) == (rect.width, rect.height)


def _at_its_model(item: ElementItem) -> bool:
    """Whether ``item`` is drawn at the place and size of its element."""
    pos, rect = item.pos(), item.element.rect
    return (pos.x(), pos.y()) == (rect.x, rect.y) and _at_its_size(item)


def _whole(place: QPointF) -> QPointF:
    """Where a dragged element lands, in whole pixels: its place rounded once, halves going up.
    The elements start on whole pixels and share the offset of the mouse (unless the frame,
    whose edges are whole too, stopped one), so they all move by that offset rounded once. Its
    edges, each rounded on its own by ``to_rect``, could make it a pixel wider or narrower; the
    place is rounded rather than the offset, so that an element that an Escape left half a
    pixel off its model comes back to whole pixels too.
    """
    return QPointF(math.floor(place.x() + 0.5), math.floor(place.y() + 0.5))


# ---------------------------------------------------------------------------
# Small geometric functions for drawing the arrows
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
    """Point where the segment [start → center of target] enters the ``target`` rectangle."""
    center = target.center()
    vx, vy = start.x() - center.x(), start.y() - center.y()
    half_w, half_h = target.width() / 2, target.height() / 2
    ratio = max(abs(vx) / half_w if half_w else 0.0, abs(vy) / half_h if half_h else 0.0)
    if ratio <= 1.0:  # the start is already inside the target: no readable arrow
        return None
    return QPointF(center.x() + vx / ratio, center.y() + vy / ratio)


def _arrow_head(start: QPointF, end: QPointF, size: float) -> QPolygonF:
    dx, dy = end.x() - start.x(), end.y() - start.y()
    length = math.hypot(dx, dy) or 1.0
    ux, uy = dx / length, dy / length
    left = QPointF(end.x() - ux * size - uy * size * 0.45, end.y() - uy * size + ux * size * 0.45)
    right = QPointF(end.x() - ux * size + uy * size * 0.45, end.y() - uy * size - ux * size * 0.45)
    return QPolygonF([end, left, right])
