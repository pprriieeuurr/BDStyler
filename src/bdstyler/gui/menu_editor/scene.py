"""Editing scene of a menu: reflects the model; selection, snapping, preview, simulation.

A button whose label is apart from its picture, already selected alone, has its label selected by
a click on the plate (:meth:`MenuScene.select_label`): the plate has its own frame and handles,
the arrows move it, Escape goes back to the button, and nothing deletes the button. The label
goes back to being a part of it on any change of the selection or of what it was on.

The pop-up menu of a title is edited as the other menus. The movie is behind it on the disc: the
scene draws what stands for the movie, never the background of the menu, which is not used.

In simulation, the scene is the screen of a player: the arrows and Enter use the menu, the other
keys of the remote go to the main window (``remotePressed``), which plays the disc
(``core/playback.py``); a movie playing, or the stop, is then drawn over the menu, or behind it
when it is the pop-up menu open over that movie (:meth:`MenuScene.set_playback`).
"""

from __future__ import annotations

import contextlib
import math
from collections.abc import Callable, Iterable
from typing import Any

from PySide6.QtCore import QLineF, QObject, QPoint, QPointF, QRect, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QKeyEvent, QPainter, QPen, QPixmap, QPolygonF
from PySide6.QtWidgets import (
    QApplication,
    QGraphicsItem,
    QGraphicsScene,
    QGraphicsSceneMouseEvent,
    QGraphicsView,
)

from bdstyler.core.group_resize import ResizeOptions
from bdstyler.core.groups import expand_groups, selection_with_groups, with_followers
from bdstyler.core.navigation import name_is_near
from bdstyler.core.playback import Playback, RemoteKey, Screen, chapter_spans, screen_lines
from bdstyler.core.snapping import SAFE_AREA_MARGINS, Box, Line
from bdstyler.encoders.ffmpeg import Frame
from bdstyler.i18n import tr
from bdstyler.models import BackgroundKind, Button, ButtonState, Direction, Menu

from .. import operations as ops
from ..commands import SetPlaceCommand
from ..design.tokens import current
from ..document import ProjectDocument
from ..painting import draw_pixmap_fitted, paint_missing, paint_movie_place
from ..qt_utils import load_pixmap, to_qcolor, to_rect
from ..thumbnail_loader import ThumbnailLoader
from ..thumbnail_painting import frame_image
from .drag import SNAP_PX, DragSession, Snapper, margins_of, menu_lines
from .group_handles import GroupHandles
from .items import ButtonItem, ElementItem, GroupHandle, create_item
from .overlay import GuidePreview, paint_guides, paint_hit_lines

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
    Qt.Key.Key_P: RemoteKey.POPUP,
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
#: The editor's own lines: the edge of the menu, light on a dark canvas and dark on a light one;
#: the safe areas, gray as in the concept drawing; the grid, white, or black on a light
#: background.
_OUTLINE = QColor(255, 255, 255, 36)
_OUTLINE_ON_LIGHT = QColor(0, 0, 0, 46)
_SAFE_AREA = QColor(156, 163, 175, 150)
_GRID_ON_DARK = QColor(255, 255, 255, 30)
_GRID_ON_LIGHT = QColor(0, 0, 0, 30)


class MenuScene(QGraphicsScene):
    """Scene of a menu; its size is that of the graphics plane (1920×1080 or 1280×720)."""

    buttonActivated = Signal(str)  # simulation: identifier of the activated button
    remotePressed = Signal(str)  # simulation: another key of the remote (a RemoteKey value)
    editRequested = Signal(str)  # double click on an element: identifier
    simulationChanged = Signal(bool)  # the simulation starts or ends

    def __init__(self, doc: ProjectDocument, menu_id: str, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._doc = doc
        self._menu_id = menu_id
        self._items: dict[str, ElementItem] = {}
        self._rebuilding = False
        self._connections: list[tuple[Any, Callable[..., Any]]] = []
        self._press_positions: dict[str, QPointF] = {}
        #: The button whose label apart from its picture is selected (:meth:`select_label`), and
        #: the one that a press on its plate is to select so, at the release, if it drags nothing.
        self._label_of: str | None = None
        self._plate_press: str | None = None
        #: The selection as it was left (see ``_settled_selection``) and whether the mouse is
        #: being released with Ctrl held, which toggles the item under it.
        self._chosen: set[str] = set()
        self._toggling = False
        #: The element that the second press of a double click is on (``double_clicked``), until
        #: the release acts on it or a drag makes it a press like another.
        self._double_clicked: str | None = None
        #: A press on a locked element from which the view draws a rubber band
        #: (``background_element``): the element and the selection before the press. ``None``:
        #: there is no such press, or it has drawn a band, and is no click on the element any more.
        self._background_press: tuple[str, set[str]] | None = None
        #: The drag of the selection that is going on, and the lines it lies on (pink).
        self._drag: DragSession | None = None
        self._hit_lines: tuple[Line, ...] = ()
        #: The guide that the mouse is making or moving (drawn where it is for now).
        self._guide_preview: GuidePreview | None = None
        #: Where the buttons that show a video get their picture, if the window has one.
        self._thumbnails: ThumbnailLoader | None = None
        #: The frame of the video behind the menu, as it was last painted.
        self._poster: tuple[Frame, QPixmap] | None = None
        #: The handles around several selected elements, and what the window says of the resizes
        #: that they make.
        self._group = GroupHandles(self)
        self.resize_options = ResizeOptions()

        # Display settings (driven by the main window)
        self.snap_enabled = True
        self.grid_size = 10
        self.show_grid = False
        self.show_safe_area = False
        self.show_guides = False  # the guides attract while they are shown
        self.show_navigation = False
        self.show_badges = True
        self.preview_state = ButtonState.NORMAL

        # Remote control simulation
        self.simulation = False
        self._sim_focus: str | None = None
        self._sim_activated: str | None = None
        self._playback: Playback | None = None  # a movie or the stop, drawn over the menu
        self._film: Playback | None = None  # the movie behind the menu, a pop-up menu open
        self._sim_timer = QTimer(self)
        self._sim_timer.setSingleShot(True)
        self._sim_timer.setInterval(250)
        self._sim_timer.timeout.connect(self._sim_release)

        for signal, slot in (
            (doc.elementAdded, self._on_element_added),
            (doc.elementRemoved, self._on_element_removed),
            (doc.elementChanged, self._on_element_changed),
            (doc.menuChanged, self._on_menu_changed),
            (doc.guidesChanged, self._on_guides_changed),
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
        return self._doc.project.find_menu(self._menu_id)

    def is_popup(self) -> bool:
        """The menu is the pop-up menu of a title: the movie is behind it."""
        return self._doc.project.popup_owner(self._menu_id) is not None

    def item_for(self, element_id: str) -> ElementItem | None:
        return self._items.get(element_id)

    def element_items(self) -> list[ElementItem]:
        """The items of the elements of the menu, from the back."""
        return list(self._items.values())

    def set_thumbnails(self, loader: ThumbnailLoader | None) -> None:
        """Takes the pictures of the videos that buttons show from ``loader`` (``None``: the play
        sign), and paints the buttons again each time it has a new one. Painting only looks them
        up: it never asks for one.
        """
        if self._thumbnails is not None:
            with contextlib.suppress(RuntimeError, TypeError):
                self._thumbnails.changed.disconnect(self._on_thumbnails_changed)
        self._thumbnails = loader
        self._poster = None
        if loader is not None:
            loader.changed.connect(self._on_thumbnails_changed)
        self.update()

    def thumbnail_frame(self, button: Button) -> Frame | None:
        """The picture that ``button`` shows of its video now, ``None`` if there is none yet."""
        loader = self._thumbnails
        return loader.frame_for(self._menu_id, button) if loader is not None else None

    def _video_frame(self, menu: Menu) -> QPixmap | None:
        """The first picture of the video behind ``menu``, ``None`` if there is none yet."""
        if self._thumbnails is None:
            return None
        frame = self._thumbnails.background_frame(menu)
        if frame is None:
            return None
        if self._poster is None or self._poster[0] is not frame:
            self._poster = (frame, QPixmap.fromImage(frame_image(frame)))
        return self._poster[1]

    def _on_thumbnails_changed(self, menu_ids: object) -> None:
        if isinstance(menu_ids, tuple) and self._menu_id in menu_ids:
            self.update()

    def dispose(self) -> None:
        """Detaches the scene from the document (to call before destroying the tab)."""
        for signal, slot in self._connections:
            # Already disconnected or object destroyed: nothing to do.
            with contextlib.suppress(RuntimeError, TypeError):
                signal.disconnect(slot)
        self._connections.clear()
        self._sim_timer.stop()
        self.set_thumbnails(None)

    # ------------------------------------------------------------- settings
    def snap_grid(self) -> float | None:
        return float(self.grid_size) if self.snap_enabled and self.grid_size > 0 else None

    def set_snap(self, enabled: bool) -> None:
        self.snap_enabled = enabled

    def set_grid_size(self, size: int) -> None:
        """The step of the grid, in pixels of the menu: what elements snap to, and what is shown."""
        self.grid_size = size
        self.update()

    @property
    def hit_lines(self) -> tuple[Line, ...]:
        """The lines that the dragged element lies on, drawn until the mouse is released."""
        return self._hit_lines

    def set_hit_lines(self, lines: Iterable[Line]) -> None:
        lines = tuple(lines)
        if lines != self._hit_lines:
            self._hit_lines = lines
            self.update()

    def set_show_guides(self, show: bool) -> None:
        """Whether the guides are drawn and attract the elements that are dragged."""
        self.show_guides = show
        self.update()

    def set_guide_preview(self, preview: GuidePreview | None) -> None:
        if preview != self._guide_preview:
            self._guide_preview = preview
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

    # ------------------------------------------------------------ synchronization
    def _rebuild(self) -> None:
        self._rebuilding = True
        try:
            for item in list(self._items.values()):
                self.removeItem(item)
            self._items.clear()
            self._chosen.clear()
            self._label_of = self._plate_press = None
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
            if not self._doc.replacing_elements:  # menuChanged, which follows, restacks once
                self._restack()

    def _on_element_removed(self, menu_id: str, element_id: str) -> None:
        if menu_id != self._menu_id:
            return
        item = self._items.pop(element_id, None)
        if item is not None:
            self.removeItem(item)
        if element_id == self._label_of:
            self._label_of = None
        if element_id in self._group.member_ids:
            self._group.cancel()  # a resize of several holds it
        self._group.place()
        self.update()

    def _on_element_changed(self, menu_id: str, element_id: str) -> None:
        if menu_id != self._menu_id:
            return
        item = self._items.get(element_id)
        if item is not None:
            item.sync_from_model()
        if element_id in self._group.member_ids:
            self._group.cancel()  # changed under the resize, which is given up
        self._group.place()
        self._check_label_selection()
        self.update()

    def _on_menu_changed(self, menu_id: str) -> None:
        menu = self.menu()
        if menu_id != self._menu_id or menu is None:
            return
        new_rect = QRectF(0, 0, *menu.size)
        if self.sceneRect() != new_rect:
            self.setSceneRect(new_rect)
        self._group.cancel()
        for item in self._items.values():
            item.sync_from_model()
        self._restack()
        self._group.refresh()
        self._check_label_selection()
        if self._sim_focus is not None and menu.get_element(self._sim_focus) is None:
            self.restart_simulation()  # the button that had the focus is gone
        self.update()

    def _on_guides_changed(self, menu_id: str) -> None:
        if menu_id == self._menu_id:
            self.update()

    def _on_selection_changed(self) -> None:
        if self._rebuilding:
            return
        self._chosen = self._settled_selection()
        if self._drag is None:
            self.set_hit_lines(())
        self._group.cancel()  # Ctrl+A keeps the handles shown, not what they were resizing
        self._check_label_selection()
        self.refresh_handles()
        self.update()

    def refresh_handles(self) -> None:
        """Puts the handles on the one element that is selected, unless it is locked (or the
        remote control is simulated), or those around several (:class:`.GroupHandles`): they
        follow the selection, and the lock of the elements that are selected, which an element
        asks for when it is locked or unlocked (:meth:`ElementItem.apply_interaction_mode`).
        """
        if self._rebuilding:
            return
        selected = self._selected_items()
        single = selected[0] if len(selected) == 1 and not self.simulation else None
        for item in self._items.values():
            item.set_handles_visible(
                item is single and not item.element.locked and item.element_id != self._label_of
            )
        self._group.refresh()

    # ---------------------------------------- the label apart from its picture
    def label_selected(self) -> str | None:
        """The button whose label apart from its picture is selected, ``None`` if none is."""
        return self._label_of

    def select_label(self, element_id: str | None) -> None:
        """Selects the label of the button ``element_id``, apart from its picture, which must be
        selected alone (``None``, or a button whose label cannot be selected: none is).
        """
        if element_id is not None and not self._can_select_label(element_id):
            element_id = None
        previous, self._label_of = self._label_of, element_id
        for changed in {previous, element_id} - {None}:
            item = self._items.get(changed) if changed is not None else None
            if isinstance(item, ButtonItem):
                item.set_label_selected(changed == element_id)
        if previous != element_id:
            self.refresh_handles()
            self.update()

    def _can_select_label(self, element_id: str) -> bool:
        item = self._items.get(element_id)
        return (
            not self.simulation
            and isinstance(item, ButtonItem)
            and item.isVisible()
            and not item.element.locked
            and item.label_box() is not None
            and self.selected_ids() == [element_id]
        )

    def _check_label_selection(self) -> None:
        """Lets the selected label go once it is no longer to be selected (another selection, a
        label back inside its button, a locked or hidden button), or draws its frame again where
        it is now.
        """
        if self._label_of is not None and not self._rebuilding:
            self.select_label(self._label_of)

    def _plate_under(self, event: QGraphicsSceneMouseEvent) -> str | None:
        """The button selected alone, if the mouse of ``event`` is on the plate of its label."""
        ids = self.selected_ids()
        if len(ids) != 1:
            return None
        item = self._items.get(ids[0])
        if not isinstance(item, ButtonItem) or item.element.locked:
            return None
        box = item.label_box()
        if box is None or not box.contains(item.mapFromScene(event.scenePos())):
            return None
        return ids[0]

    def _plate_candidate(self, event: QGraphicsSceneMouseEvent) -> str | None:
        """The button whose label a click where ``event`` is would select: the only one selected,
        if the press is on the plate of its label, with no modifier, and its label is not yet.
        """
        if event.modifiers() or self._label_of is not None:
            return None
        return self._plate_under(event)

    def _on_label(self) -> bool:
        """Whether the mouse is held by the plate or a handle of the selected label."""
        grabber = self.mouseGrabberItem()
        owner = grabber.parentItem() if grabber is not None else None
        return (
            isinstance(owner, ButtonItem)
            and owner.element_id == self._label_of
            and grabber in owner.label_parts()
        )

    def commit_label(self, item: ButtonItem, text: str) -> None:
        """Writes the plate that ``item`` shows for its label (one undo step)."""
        rect = item.label_preview()
        element = item.element
        if rect is not None and isinstance(element, Button):
            command = SetPlaceCommand(
                self._doc,
                self._menu_id,
                element.id,
                element.rect,
                rect,
                text,
                kind="label",
            )
            if not command.changes_nothing:
                self._doc.undo_stack.push(command)
                return
        item.sync_from_model()

    def _nudge_label(self, dx: int, dy: int) -> None:
        """Moves the selected label by the arrows, kept inside the menu."""
        menu = self.menu()
        button = menu.get_button(self._label_of) if menu is not None and self._label_of else None
        if menu is None or button is None:
            return
        label = button.active_label()
        if label is None:
            return
        moved = label.moved(dx, dy).clamped_into(menu.bounds)
        command = SetPlaceCommand(
            self._doc,
            self._menu_id,
            button.id,
            button.rect,
            moved.moved(-button.rect.x, -button.rect.y),
            tr("Déplacer le texte"),
            kind="label",
            mergeable=True,
        )
        if not command.changes_nothing:
            self._doc.undo_stack.push(command)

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

    def select_ids(self, element_ids: Iterable[str], *, whole_groups: bool = True) -> None:
        """Selects exactly these elements and, unless ``whole_groups`` is false, the groups they
        belong to; the hidden ones cannot be selected. ``selectionChanged`` is emitted once, and
        only if the selection changes.
        """
        menu = self.menu()
        wanted = set(element_ids)
        if whole_groups and menu is not None:
            wanted = set(expand_groups(menu.elements, wanted))
        before = {item.element_id for item in self._selected_items()}
        self._chosen = self._select_quietly(wanted)
        if self._chosen != before:
            self.selectionChanged.emit()

    def select_all(self) -> None:
        self.select_ids(
            [element_id for element_id, item in self._items.items() if item.isVisible()],
            whole_groups=False,
        )

    def narrow_to(self, element_id: str) -> None:
        """Selects this element alone, out of its group (a double click): its properties are
        shown, not those of the group."""
        self.select_ids([element_id], whole_groups=False)

    def _select_quietly(self, element_ids: set[str]) -> set[str]:
        """Selects exactly these elements without a signal; returns those that are selected."""
        blocked = self.blockSignals(True)
        try:
            for element_id, item in self._items.items():
                item.setSelected(element_id in element_ids)
        finally:
            self.blockSignals(blocked)
        return {item.element_id for item in self._selected_items()}

    def _settled_selection(self) -> set[str]:
        """The selection after a change, completed to whole groups (``core.groups``) before the
        other listeners of ``selectionChanged`` see it: they never meet half a group, nor hear of
        it once per member.
        """
        menu = self.menu()
        now = {item.element_id for item in self._selected_items()}
        if menu is None or self.simulation:
            return now
        wanted = selection_with_groups(menu.elements, self._chosen, now, toggling=self._toggling)
        return now if wanted == now else self._select_quietly(wanted)

    # ------------------------------------------------- services for the items
    def snap_tolerance(self) -> float:
        """How near a line attracts, in pixels of the menu: ``SNAP_PX`` of the screen, at the
        zoom of the first view (100 % without one)."""
        views = self.views()
        zoom = views[0].transform().m11() if views else 1.0
        return SNAP_PX / zoom if zoom > 0 else SNAP_PX

    def snapper(self, exclude_ids: Iterable[str] = ()) -> Snapper:
        """What a box snaps to as of now: the lines of the other elements (not ``exclude_ids``,
        those that move), the frame and what is shown, then the grid; nothing if snapping is off.
        """
        menu = self.menu()
        if menu is None or not self.snap_enabled:
            return Snapper((), 0.0, None, self.sceneRect(), enabled=False)
        lines = menu_lines(
            menu, exclude_ids, safe_area=self.show_safe_area, guides=self.show_guides
        )
        return Snapper(tuple(lines), self.snap_tolerance(), self.snap_grid(), self.sceneRect())

    def constrain_position(self, item: ElementItem, pos: QPointF) -> QPointF:
        """Where ``item`` goes when it is dragged to ``pos``: on a line of the menu, else on the
        grid, and entirely within the frame. Under the mouse the selection moves as one box
        (:class:`DragSession`), which says where each member goes. An element that joins the
        selection during the drag (Ctrl+A) stays where it is: Qt, which moves every element
        selected, has no place where its move began for it, and would move it from the corner of
        the menu.

        What is snapped and kept in the frame is the box by which the element is placed
        (``ElementItem.placed_rect``): the one that a shape turned a quarter turn fills.
        """
        offset = item.placed_offset()
        if self._drag is not None:
            if item.element_id in self._drag:
                return self._drag.position(item.element_id) - offset
            return QPointF(item.pos())
        size = item.placed_rect().size()
        box = Box(pos.x() + offset.x(), pos.y() + offset.y(), size.width(), size.height())
        placed = self.snapper({item.element_id}).place(box, margins_of(item.element))
        return QPointF(placed.x, placed.y) - offset

    def commit_geometries(self, items: Iterable[ElementItem]) -> None:
        """Writes the current position/size of the items to the model (undoable command).

        An item that has no rectangle to write (``ElementItem.settled_rect``: its box is beyond
        the limits of the coordinates, which only a hand-edited file allows) keeps the one that
        the model has, and is drawn there again; the others are written as one step. It is left
        out of the rectangles that decide who follows, not counted as moved: a group that holds
        one is not moving whole, so its hidden members stay where they are, as when one member
        of a group is picked out. A hidden member that the shift of its group takes beyond the
        limits stays too (:func:`bdstyler.core.groups.with_followers`).
        """
        items = list(items)
        settled = {item.element_id: item.settled_rect() for item in items}
        rects = {element_id: rect for element_id, rect in settled.items() if rect is not None}
        resized = any(
            (rects[i.element_id].width, rects[i.element_id].height)
            != (i.element.rect.width, i.element.rect.height)
            for i in items
            if i.element_id in rects
        )
        menu = self.menu()
        if menu is not None:  # the hidden members of the groups that move follow
            rects = with_followers(menu.elements, rects, menu.bounds)
        changed = ops.set_geometries(
            self._doc,
            self._menu_id,
            rects,
            text=tr("Redimensionner") if resized else tr("Déplacer"),
        )
        for item in items:
            # nothing to write, or none for this one: put the preview exactly back onto the model
            if not changed or settled[item.element_id] is None:
                item.sync_from_model()

    def item_geometry_changed(self) -> None:
        self._group.place()  # around the elements, where they are shown now
        if self.show_navigation:
            self.update()

    def request_edit(self, element_id: str) -> None:
        self.editRequested.emit(element_id)

    def double_clicked(self, element_id: str) -> None:
        """The second press of a double click is on this element. Qt sends it as a double click
        alone, not as a press, but it is one: a drag from it moves what a drag from any press
        moves. Without a drag, the release picks the element out of its group and asks for its
        properties. Done at the press, that would make the drag of a group move one of its
        members, and could open the pane and change the size of the canvas under the drag.
        """
        self._double_clicked = element_id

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
    def group_handles(self) -> list[GroupHandle]:
        """The handles around several selected elements, when they show."""
        return self._group.handles()

    def group_resizing(self) -> bool:
        """Whether a resize of several elements is under way."""
        return self._group.active

    def banding(self) -> bool:
        """Whether a view is drawing a rubber band."""
        return any(not view.rubberBandRect().isNull() for view in self.views())

    def cancel_gesture(self) -> None:
        """Ends the gesture of the mouse going on, if any, without changing the project: the
        elements of a drag go back where the model has them, a resize drops its preview, a rubber
        band goes away, and no item keeps the mouse. For a gesture whose release will not come
        (a right click while the left button is held opens a menu, which takes it) or that is
        given up (Escape, the simulation beginning).
        """
        held, self._press_positions, self._drag = self._press_positions, {}, None
        self._background_press = self._double_clicked = self._plate_press = None
        self._group.cancel()
        grabber = self.mouseGrabberItem()
        while grabber is not None:  # a handle that lets go of the mouse drops its preview
            grabber.ungrabMouse()
            grabber, before = self.mouseGrabberItem(), grabber
            if grabber is before:
                break
        for element_id in held:
            item = self._items.get(element_id)
            if item is not None:
                item.sync_from_model()
        self.set_hit_lines(())
        for view in self.views():
            _end_rubber_band(view)

    def give_up_lost_gesture(self, buttons: Qt.MouseButton) -> None:
        """The left button goes down, ``buttons`` being down: gives up the gesture whose release
        was lost (to a menu, a dialog, another window), whose item would get this press. A drag
        or a resize lost it, since the left button is pressed again. An item that keeps the
        mouse, or a rubber band, lost it too, unless the right button (or another one that the
        scene saw go down) is still down: the middle one does not count, the view keeps it for
        the panning and the scene never sees it.
        """
        others = buttons & ~(Qt.MouseButton.LeftButton | Qt.MouseButton.MiddleButton)
        held = self._press_positions or self._drag is not None or self._group.active
        if held or not others:
            self.cancel_gesture()

    def _background_at(self, event: QGraphicsSceneMouseEvent) -> str | None:
        """:meth:`background_element` under the mouse of ``event``; ``None`` for an event that no
        view sends.
        """
        viewport = event.widget()
        view = viewport.parentWidget() if viewport is not None else None
        if viewport is None or not isinstance(view, QGraphicsView):
            return None
        return self.background_element(view, viewport.mapFromGlobal(event.screenPos()))

    def background_element(self, view: QGraphicsView, pos: QPoint) -> str | None:
        """The locked element at ``pos`` of the viewport of ``view`` from which a rubber band can
        be drawn, as if it were not there; ``None``: there is none. Qt gives a press to any
        element that can be selected, locked ones too, and the templates lock their decorations,
        whose frames cover most of the menu: without this, no band could be drawn inside them.

        The locked member of a group that has a visible member free to move is not one: grabbing
        it moves nothing. None either while an item has the mouse (another button is down) or in
        simulation.
        """
        menu = self.menu()
        if menu is None or self.simulation or self.mouseGrabberItem() is not None:
            return None
        # the element that Qt would give the press to: the topmost one at the pixel of the mouse
        item = view.itemAt(pos)
        if not isinstance(item, ElementItem) or not item.element.locked:
            return None
        members = expand_groups(menu.elements, [item.element_id])
        if any(e.id in members and e.visible and not e.locked for e in menu.elements):
            return None
        return item.element_id

    def _click_locked(
        self, element_id: str, previous: set[str], modifiers: Qt.KeyboardModifier
    ) -> None:
        """A press on the locked element ``element_id`` that drew no rubber band was a click on
        it, with ``modifiers`` down: it changes the selection, ``previous`` before the press, as
        a click on an item does. With Ctrl (or Shift, see the view), the element is added to it
        or taken out of it; without, it is selected alone. Its group goes with it.
        """
        menu = self.menu()
        if menu is None or element_id not in self._items:  # gone while the button was held
            return
        toggling = bool(modifiers & Qt.KeyboardModifier.ControlModifier)
        current = previous ^ {element_id} if toggling else {element_id}
        wanted = selection_with_groups(menu.elements, previous, current, toggling=toggling)
        self.select_ids(wanted, whole_groups=False)

    def mousePressEvent(self, event: QGraphicsSceneMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.give_up_lost_gesture(event.buttons())
            self._background_press = self._double_clicked = None
            locked = self._background_at(event)
            if locked is not None:
                # The press is ignored and reaches no item: the view draws a rubber band from
                # here, and clears the selection first unless Ctrl is down (as on an empty part).
                self._background_press = (locked, set(self.selected_ids()))
                event.ignore()
                return
        left = event.button() == Qt.MouseButton.LeftButton and not self.simulation
        plate = self._plate_candidate(event) if left else None
        super().mousePressEvent(event)
        if left:
            grabbed = self._grabbed()
            on_plate = grabbed is not None and grabbed.element_id == plate
            self._plate_press = plate if on_plate else None
            if self._label_of is not None and not self._on_label():
                self.select_label(None)  # a press beside the plate: the button again
            self._hold_for_drag(event)

    def mouseDoubleClickEvent(self, event: QGraphicsSceneMouseEvent) -> None:
        left = event.button() == Qt.MouseButton.LeftButton and not self.simulation
        plate = self._plate_under(event) if left and not event.modifiers() else None
        super().mouseDoubleClickEvent(event)  # to the item under the mouse, as a press
        if left:
            grabbed = self._grabbed()
            # A double click on a plate is one on its button. Once the label is selected (by the
            # first click or before it), Qt gives this press to the plate or a handle of the
            # label, which a drag then moves or resizes, as any drag would.
            if plate is not None and (
                self._on_label() or (grabbed is not None and grabbed.element_id == plate)
            ):
                self.double_clicked(plate)  # as Qt tells it to the item that gets it twice
            self._hold_for_drag(event)  # for a drag too, see double_clicked

    def _hold_for_drag(self, event: QGraphicsSceneMouseEvent) -> None:
        """Takes what a drag from this press of the left button moves, once Qt has given the
        press to an item: the element grabbed and the selection, where they are now.
        """
        if isinstance(self.mouseGrabberItem(), GroupHandle):  # it resizes, and drags nothing
            self._press_positions, self._drag = {}, None
            return
        held = self._held()
        if self._grabbed() is not None:  # a drag (not a handle), which never resizes:
            for item in held:  # from the sizes of the model, which a resize whose release
                if not _at_its_size(item):  # was lost may have left the items without
                    item.sync_from_model()
        self._press_positions = {item.element_id: QPointF(item.pos()) for item in held}
        self._drag = self._begin_drag(event.scenePos(), held)

    def _grabbed(self) -> ElementItem | None:
        """The element that has the mouse (not one of its handles)."""
        grabber = self.mouseGrabberItem()
        return grabber if isinstance(grabber, ElementItem) else None

    def _held(self) -> list[ElementItem]:
        """The elements that a drag from this press takes along: the selection and the element
        grabbed. A Ctrl press on an element that is not selected yet selects it at the first
        move only, and its group then joins the selection with it: both are held from the press,
        or they would have no place to start from.
        """
        held = self._selected_items()
        grabbed = self._grabbed()
        if grabbed is None or grabbed in held:
            return held
        held.append(grabbed)
        menu = self.menu()
        if menu is None:
            return held
        now = {item.element_id for item in held}
        for element_id in selection_with_groups(menu.elements, self._chosen, now) - now:
            item = self._items.get(element_id)
            if item is not None and item.isVisible():  # a hidden member is not selected
                held.append(item)
        return held

    def _begin_drag(self, press: QPointF, held: Iterable[ElementItem]) -> DragSession | None:
        """The drag that a press on an element starts: of that element and of the movable ones
        among ``held``, which Qt moves with it. A handle, or a locked element, starts none. Each
        of them that is in the frame of the menu at the press stays in it.
        """
        grabber = self._grabbed()
        movable = QGraphicsItem.GraphicsItemFlag.ItemIsMovable
        if grabber is None or not grabber.flags() & movable:
            return None
        movers = {item.element_id: item for item in held if item.flags() & movable}
        movers[grabber.element_id] = grabber
        starts = {element_id: item.placed_rect() for element_id, item in movers.items()}
        elements = {element_id: item.element for element_id, item in movers.items()}
        return DragSession(starts, press, self.snapper(movers), elements)

    def mouseMoveEvent(self, event: QGraphicsSceneMouseEvent) -> None:
        if not event.buttons() and (
            self._press_positions
            or self._drag is not None
            or self._background_press is not None
            or self._group.active
            or self.banding()
        ):
            # No button down: the release of the gesture went elsewhere (a menu, another
            # window). Qt lets go of the mouse at this move; the gesture is given up with it,
            # before the user aims at what is drawn.
            self.cancel_gesture()
        if self.banding():  # a rubber band, even one that comes back to its start
            self._background_press = self._double_clicked = None  # no click, no double click
        if self._double_clicked is not None and event.buttons() & Qt.MouseButton.LeftButton:
            # The second press of a double click is held: nothing moves until the mouse has gone
            # as far as a drag goes, or the release would put back what was shown moving
            if not _dragged(event):
                return
            self._double_clicked = None  # it was the press of a drag
        if self._drag is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self._drag.moved(event.scenePos())  # before Qt moves the items, which ask where
            self.set_hit_lines(self._drag.hit_lines)
        super().mouseMoveEvent(event)
        self._group.settle()  # the handles around several go with them, in this frame

    def mouseReleaseEvent(self, event: QGraphicsSceneMouseEvent) -> None:
        left = event.button() == Qt.MouseButton.LeftButton
        double_clicked = None
        if left:
            double_clicked, self._double_clicked = self._double_clicked, None
        if left and self._background_press is not None:
            (element_id, previous), self._background_press = self._background_press, None
            self._click_locked(element_id, previous, event.modifiers())
        # Qt toggles an item at the release of a Ctrl+click: a group leaves the selection whole.
        self._toggling = left and bool(event.modifiers() & Qt.KeyboardModifier.ControlModifier)
        try:
            super().mouseReleaseEvent(event)
        finally:
            self._toggling = False
        if left:
            if self._drag is not None:
                self._drag.released()  # whole pixels: a drag moves, it never resizes
                # every element of the drag ends where the drag puts it. Qt moves the ones that
                # are selected when the mouse moves: the group of an element grabbed with Ctrl
                # joins the selection at the first move, and is moved from the second one only
                for item in self._items.values():
                    if item.element_id in self._drag:
                        item.setPos(self._drag.position(item.element_id) - item.placed_offset())
            self._drag = None
            self.set_hit_lines(())
        plate = None
        if left:
            plate, self._plate_press = self._plate_press, None
        if left and self._press_positions:
            start, self._press_positions = self._press_positions, {}
            dragged = [item for item in self._items.values() if item.element_id in start]
            # a double click moves nothing, however the mouse jittered
            if double_clicked is None and any(i.pos() != start[i.element_id] for i in dragged):
                self.commit_geometries(dragged)  # all of them: the others tell who moves whole
                plate = None
            else:  # nothing moved: each is drawn where the model has it (an arrow key may have
                for item in dragged:  # moved it while the button was held, the drag put it back)
                    item.sync_from_model()
        if plate is not None and double_clicked is None and not _dragged(event):
            self.select_label(plate)  # a click on the plate of the button selected alone
        if double_clicked is not None and double_clicked in self._items:
            self.select_label(None)  # a double click on the plate is one on the whole button
            self.narrow_to(double_clicked)
            self.request_edit(double_clicked)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        key = event.key()
        if self.simulation:
            self._simulation_key(event)
            return
        if self._label_of is not None and self._label_key(event):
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
            self.cancel_gesture()  # a drag or a resize going on is given up: nothing is written
            self.clearSelection()
            event.accept()
        else:
            super().keyPressEvent(event)

    def _label_key(self, event: QKeyEvent) -> bool:
        """The keys while a label is selected: the arrows move it, Escape goes back to its
        button, and Delete deletes nothing.
        """
        key = event.key()
        if key in _NUDGE_KEYS:
            step = 10 if event.modifiers() & Qt.KeyboardModifier.ShiftModifier else 1
            dx, dy = _NUDGE_KEYS[Qt.Key(key)]
            self._nudge_label(dx * step, dy * step)
        elif key == Qt.Key.Key_Escape:
            self.cancel_gesture()
            self.select_label(None)
        elif key not in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace):
            return False
        event.accept()
        return True

    # ------------------------------------------------------------------ simulation
    def set_simulation(self, enabled: bool) -> None:
        """Remote control mode: arrows = navigation, Enter = activate; no more editing."""
        if enabled == self.simulation:
            return
        if enabled:  # F5 with a button down: what the mouse was doing is given up, not written
            self.cancel_gesture()
            self.select_label(None)
        self.simulation = enabled
        self.simulationChanged.emit(enabled)
        self._sim_activated = None
        self._playback = self._film = None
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
        it (the menu cannot be used then); ``None``, or a menu: the menu itself. A movie whose
        open pop-up menu is this one is drawn behind it, and the menu has the keys.
        """
        shown = state if self.simulation and state is not None else None
        if shown is not None and shown.screen is Screen.MENU:
            shown = None
        film = None
        if shown is not None and shown.popup is not None and shown.popup.source_id == self._menu_id:
            shown, film = None, shown
        if shown is not self._playback or film is not self._film:
            self._playback, self._film = shown, film
            self.update()

    def playback(self) -> Playback | None:
        """The movie or the stop drawn over the menu; ``None``: the menu is shown."""
        return self._playback

    def film(self) -> Playback | None:
        """The movie drawn behind the menu, which is its pop-up menu, open (simulation)."""
        return self._film

    def playback_texts(self) -> list[str]:
        """The texts drawn over the menu, or behind the pop-up menu of a movie: what the player
        shows, its notes, the keys."""
        state = self._playback if self._playback is not None else self._film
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
        if self._film is not None:
            self._paint_playback(painter, self._film)
            return
        popup = self.is_popup()
        background = menu.background
        painter.save()
        painter.setClipRect(canvas)
        painter.fillRect(canvas, to_qcolor(background.color))
        if popup:
            paint_movie_place(painter, canvas)
        elif background.kind is BackgroundKind.IMAGE:
            pixmap = load_pixmap(background.image_path)
            if pixmap is not None:
                draw_pixmap_fitted(painter, pixmap, canvas, background.fit)
            else:
                paint_missing(painter, canvas, tr("Image de fond introuvable"))
        elif background.kind is BackgroundKind.VIDEO:
            poster = self._video_frame(menu)
            if poster is not None:  # as burned: the color over black around it, the video over
                painter.fillRect(canvas, QColor("black"))
                painter.fillRect(canvas, to_qcolor(background.color))
                draw_pixmap_fitted(painter, poster, canvas, background.fit)
            else:
                name = background.video_path.name if background.video_path else tr("aucune vidéo")
                paint_missing(
                    painter, canvas, tr("Vidéo de fond en boucle\n{name}").format(name=name)
                )
        painter.restore()
        if self.show_grid and not self.simulation:
            light = (
                not popup  # the movie is dark, whatever color the menu has
                and background.kind is BackgroundKind.COLOR
                and self._shown(to_qcolor(background.color)).lightnessF() > 0.6
            )
            self._paint_grid(painter, canvas, light)

    @staticmethod
    def _shown(color: QColor) -> QColor:
        """A plain background as the editor shows it: what it lets through is the canvas
        around the menu, dark or light with the theme.
        """
        behind = QColor(current().canvas)
        share = color.alphaF()
        return QColor.fromRgbF(
            share * color.redF() + (1 - share) * behind.redF(),
            share * color.greenF() + (1 - share) * behind.greenF(),
            share * color.blueF() + (1 - share) * behind.blueF(),
        )

    def _paint_grid(self, painter: QPainter, canvas: QRectF, light: bool) -> None:
        step = self.grid_size
        if step <= 0 or step * painter.worldTransform().m11() < 6:  # too dense: unreadable
            return
        pen = QPen(_GRID_ON_LIGHT if light else _GRID_ON_DARK)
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
        if self.simulation:  # the screen of a player: none of the editor's lines
            if self._playback is not None:
                self._paint_playback(painter, self._playback)
            return
        painter.save()
        pen = QPen(_OUTLINE if current().dark else _OUTLINE_ON_LIGHT, 1.0)
        pen.setCosmetic(True)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRect(self.sceneRect())
        if self.show_safe_area:
            self._paint_safe_areas(painter)
        menu = self.menu()
        if self.show_guides and menu is not None:
            paint_guides(painter, menu.guides, self.sceneRect(), self._guide_preview, QRectF(rect))
        if self.show_navigation:
            self._paint_navigation(painter)
        paint_hit_lines(painter, self._hit_lines, self.sceneRect())
        self._group.paint_frame(painter)
        painter.restore()

    def _paint_playback(self, painter: QPainter, state: Playback) -> None:
        """The movie playing, or the stop, over the menu: what the player shows instead of it, or
        behind it when it is the pop-up menu of that movie. The sizes are those of a 1080-line
        screen.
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
        # At the bottom, or at the top when a pop-up menu, which hides the bottom, is open.
        place = canvas.bottom() - 90 * unit if state.popup is None else canvas.top() + 64 * unit
        self._paint_text(painter, _playback_keys(state), place, 26, _PLAYBACK_KEYS)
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
        # the Blu-ray format, just an aid against the overscan of some screens. The margins are
        # those that elements snap to (core/snapping.py). Action safe is plain, title safe dashed.
        styles = (Qt.PenStyle.SolidLine, Qt.PenStyle.DashLine)
        for margin, style in zip(SAFE_AREA_MARGINS, styles, strict=True):
            inner = canvas.adjusted(
                canvas.width() * margin,
                canvas.height() * margin,
                -canvas.width() * margin,
                -canvas.height() * margin,
            )
            pen = QPen(_SAFE_AREA, 1.0, style)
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
            src = _arrow_box(source)
            for direction in Direction:
                target_id = button.navigation.get(direction)
                target = self._items.get(target_id) if target_id else None
                if target is None or not target.isVisible():
                    continue
                dst = _arrow_box(target)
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


def _dragged(event: QGraphicsSceneMouseEvent) -> bool:
    """Whether the mouse has gone far enough from where the left button went down to be dragging:
    the distance of the platform, as for a rubber band.
    """
    way = event.screenPos() - event.buttonDownScreenPos(Qt.MouseButton.LeftButton)
    return way.manhattanLength() >= QApplication.startDragDistance()


def _at_its_size(item: ElementItem) -> bool:
    """Whether ``item`` is drawn at the size of its element (not at that of a resize preview)."""
    size, rect = item.size(), item.element.rect
    return (size.width(), size.height()) == (rect.width, rect.height)


def _end_rubber_band(view: QGraphicsView) -> None:
    """Ends the rubber band that ``view`` is drawing, if any: Qt gives no other way to end one
    without the release of the mouse than a change of the drag mode."""
    mode = view.dragMode()
    if mode == QGraphicsView.DragMode.RubberBandDrag:
        view.setDragMode(QGraphicsView.DragMode.NoDrag)
        view.setDragMode(mode)


def _playback_keys(state: Playback) -> str:
    """The keys that act on what the player shows instead of the menu (simulation), or on the
    pop-up menu open over the movie."""
    if state.popup is not None:
        return tr("Flèches, Entrée : boutons du menu · P : fermer le menu pop-up")
    if state.screen is not Screen.MOVIE:
        return tr("Début : Top Menu")
    keys = tr("Pg préc. / Pg suiv. : chapitres · Fin : fin du titre · Début : Top Menu")
    if state.title is not None and state.title.popup is not None:
        keys = f"{keys} · {popup_key()}"
    return keys


def popup_key() -> str:
    """The key that stands for the Pop-up key of the remote (simulation), said where the movie, or
    the disc, has a pop-up menu."""
    return tr("P : menu pop-up")


# ---------------------------------------------------------------------------
# Small geometric functions for drawing the arrows
# ---------------------------------------------------------------------------
def _arrow_box(item: ElementItem) -> QRectF:
    """What the arrows are drawn from and to: what a button covers, or its picture alone while the
    arrows of the remote leave its name aside (:func:`~bdstyler.core.navigation.name_is_near`).
    """
    label = item.label_scene_box() if isinstance(item, ButtonItem) else None
    picture = item.scene_rect()
    if label is not None and not name_is_near(to_rect(picture), to_rect(label)):
        return picture
    return item.covered_rect()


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
