"""The layers panel: the elements of the menu shown in the editor, the foreground first.

Each row has the kind of the element, its name (what it shows when it has none), an eye and a
lock. The members of a group are under a row of the group. A click selects the element in the
editor and the selection of the editor selects the rows; the eye and the lock, a rename and a
drop that reorders go through the document, so a hidden element, which the canvas cannot select,
stays reachable: this is the way back to "visible". A filter can show only the rows whose kind or
name contain a text.

The panel changes the project only through :mod:`bdstyler.gui.layer_ops` (one undo step each),
and follows the project through the signals of the document.
"""

from __future__ import annotations

import contextlib
import html
from collections.abc import Callable

from PySide6.QtCore import (
    QEvent,
    QItemSelectionModel,
    QModelIndex,
    QObject,
    QPersistentModelIndex,
    QPoint,
    QRect,
    QRectF,
    QSize,
    Qt,
    QTimer,
    Signal,
)
from PySide6.QtGui import (
    QColor,
    QDragLeaveEvent,
    QDragMoveEvent,
    QDropEvent,
    QHoverEvent,
    QKeyEvent,
    QMouseEvent,
    QPainter,
    QPaintEvent,
    QPalette,
    QPen,
)
from PySide6.QtWidgets import (
    QAbstractItemDelegate,
    QAbstractItemView,
    QLineEdit,
    QStyleOptionViewItem,
    QTreeWidget,
    QTreeWidgetItem,
    QWidget,
)
from shiboken6 import isValid

from bdstyler.i18n import tr, tr_noop
from bdstyler.models import ElementKind, Menu

from . import layer_ops
from .design.widgets import paint_focus_frame
from .document import ProjectDocument
from .layer_delegate import (
    CELL,
    DIMMED,
    EYE,
    ID,
    IS_GROUP,
    KIND,
    LOCK,
    NAME,
    OWNER,
    STATE,
    LayerColors,
    LayerDelegate,
    paint_row,
    row_text,
)
from .layer_rows import (
    LayerRow,
    RowRef,
    Toggle,
    drop_order,
    element_label,
    element_row,
    group_row,
    kind_name,
    layer_rows,
    signature,
)
from .menu_editor.scene import MenuScene

__all__ = ["LayersPanel"]

_TOGGLE_TIPS = {
    (EYE, Toggle.ON): tr_noop("Masquer"),
    (EYE, Toggle.OFF): tr_noop("Afficher"),
    (EYE, Toggle.MIXED): tr_noop("Masquer tout"),
    (LOCK, Toggle.ON): tr_noop("Déverrouiller"),
    (LOCK, Toggle.OFF): tr_noop("Verrouiller"),
    (LOCK, Toggle.MIXED): tr_noop("Verrouiller tout"),
}


def _tip(*lines: str) -> str:
    """A tooltip that shows the lines as they are, whatever a name looks like."""
    return "<qt>" + "<br>".join(html.escape(line) for line in lines) + "</qt>"


class LayersPanel(QTreeWidget):
    """The rows of the menu that a scene shows; ``follow`` chooses the scene."""

    #: The rows were made or read again (another menu, other elements, names or states), or
    #: the filter changed those shown.
    rowsChanged = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("layersPanel")
        self.setAccessibleName(tr("Calques"))
        self._filter = ""  # the text that the rows shown contain, in lower case
        self._pointer: QPoint | None = None  # where the mouse is in the viewport
        self._doc: ProjectDocument | None = None
        self._scene: MenuScene | None = None
        self._connections: list[tuple[object, Callable[..., object]]] = []
        self._signature: tuple[object, ...] = ()
        #: The project and the menu that the rows were made from: a name typed in a row goes to them
        #: as the row goes, even if another menu is shown by then (a redo that brings one back).
        self._made_from: tuple[ProjectDocument | None, str] = (None, "")
        self._items: dict[str, QTreeWidgetItem] = {}
        self._groups: dict[str, QTreeWidgetItem] = {}
        #: Above zero while the panel and the scene put their selections in line: neither
        #: answers the other then.
        self._syncing = 0
        #: The order that the drop under the cursor would make, and the one being applied.
        self._drop: list[str] | None = None
        self._dropped: list[str] | None = None
        #: A burst of changes (a group of fifty elements is fifty signals) is one refresh, made
        #: when the events that follow have run, or at once by whoever reads the rows (flush).
        self._pending = QTimer(self)
        self._pending.setSingleShot(True)
        self._pending.setInterval(0)
        self._pending.timeout.connect(self._refresh_now)
        #: An undo or a redo that leaves steps to redo changed the rows: a name typed in them and
        #: written afterwards would drop those steps.
        self._undone = False

        self.setColumnCount(3)
        self.setHeaderHidden(True)
        self.setIndentation(14)
        self.setUniformRowHeights(True)
        self.setAllColumnsShowFocus(False)  # the ring of drawRow says it, alone
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setEditTriggers(
            QAbstractItemView.EditTrigger.DoubleClicked
            | QAbstractItemView.EditTrigger.EditKeyPressed
        )
        # DragDrop rather than InternalMove, which ignores what Qt does not know to come from the
        # panel itself: the rows are never moved by Qt, ``dropEvent`` reorders the document.
        self.setDragDropMode(QAbstractItemView.DragDropMode.DragDrop)
        self.setDefaultDropAction(Qt.DropAction.MoveAction)
        self.setDropIndicatorShown(True)
        header = self.header()
        header.setStretchLastSection(False)
        header.setSectionResizeMode(NAME, header.ResizeMode.Stretch)
        # The padding that the style sheet gives headers, this hidden one included, makes a
        # section 39 px wide at least: the eye and the lock took that from the names.
        header.setMinimumSectionSize(CELL)
        for column in (EYE, LOCK):
            header.setSectionResizeMode(column, header.ResizeMode.Fixed)
            header.resizeSection(column, CELL)
        self._delegate = LayerDelegate(self)
        self._delegate.renamed.connect(self._on_renamed)
        self.setItemDelegate(self._delegate)
        self.itemSelectionChanged.connect(self._on_selection_changed)

    @property
    def colors(self) -> LayerColors | None:
        """The colors that the rows are drawn in (``None``: those of the palette)."""
        return self._delegate.colors

    def set_colors(self, colors: LayerColors | None) -> None:
        """Draws the rows in these colors (``None``: in those of the palette)."""
        self._delegate.colors = colors
        self.viewport().update()

    def initViewItemOption(self, option: QStyleOptionViewItem) -> None:
        super().initViewItemOption(option)
        colors = self._delegate.colors
        if colors is not None:
            # What the view itself paints behind a selected row, and its focus frame.
            option.palette.setColor(QPalette.ColorRole.Highlight, colors.selected)
            option.palette.setColor(QPalette.ColorRole.HighlightedText, colors.selected_text)

    def drawRow(
        self,
        painter: QPainter,
        options: QStyleOptionViewItem,
        index: QModelIndex | QPersistentModelIndex,
    ) -> None:
        colors = self._delegate.colors
        if colors is not None and colors.selected_border is not None:
            # A rounded background of the rows' own: none of the view's under its corners.
            options = QStyleOptionViewItem(options)
            options.palette.setColor(QPalette.ColorRole.Highlight, QColor(0, 0, 0, 0))
        super().drawRow(painter, options, index)
        current = self.currentIndex()
        if (
            colors is None
            or colors.selected_border is None
            or not self.hasFocus()
            or (current.row(), current.parent()) != (index.row(), index.parent())
        ):
            return
        # The current row of the keyboard: a shade marked it, hardly darker than the panel. The
        # line is twice as thick as that of a chosen row, which it would else not tell from.
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(colors.selected_border, 2))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        row = QRectF(0, options.rect.top(), self.viewport().width(), options.rect.height())
        painter.drawRoundedRect(row.adjusted(1, 2, -1, -2), 6, 6)
        painter.restore()

    def drawBranches(
        self,
        painter: QPainter,
        rect: QRect,
        index: QModelIndex | QPersistentModelIndex,
    ) -> None:
        colors = self._delegate.colors
        if colors is not None:
            # The background of the row under the arrow of a group; the cells paint the rest.
            paint_row(
                painter,
                rect,
                self.viewport().width(),
                colors,
                selected=self.selectionModel().isSelected(index),
                hovered=self._under_mouse(index),
                enabled=self.isEnabled(),
            )
        super().drawBranches(painter, rect, index)

    def viewportEvent(self, event: QEvent) -> bool:
        if isinstance(event, QHoverEvent):
            left = event.type() == QEvent.Type.HoverLeave
            self._pointer = None if left else event.position().toPoint()
        return super().viewportEvent(event)

    def _under_mouse(self, index: QModelIndex | QPersistentModelIndex) -> bool:
        """Whether the mouse is over the row of ``index``."""
        if self._pointer is None:
            return False
        at = self.indexAt(self._pointer)
        return at.isValid() and at.row() == index.row() and at.parent() == index.parent()

    def sizeHint(self) -> QSize:
        return QSize(220, 160)

    def minimumSizeHint(self) -> QSize:
        return QSize(80, 60)

    # ------------------------------------------------------------------- what it follows
    def set_document(self, doc: ProjectDocument | None) -> None:
        """Follows the project of the window: its elements and its stacking order."""
        self._release_document()
        self._pending.stop()
        self._doc = doc
        if doc is not None:
            for signal, slot in (
                (doc.elementAdded, self._on_structure_changed),
                (doc.elementRemoved, self._on_structure_changed),
                (doc.menuChanged, self._on_menu_changed),
                (doc.menuAdded, self._on_menu_changed),
                (doc.menuRemoved, self._on_menu_changed),
                (doc.elementChanged, self._on_element_changed),
            ):
                signal.connect(slot)
                self._connections.append((signal, slot))
        self._rebuild()

    def _release_document(self) -> None:
        for signal, slot in self._connections:
            # The document may be gone with its signals: nothing to cut then.
            with contextlib.suppress(RuntimeError, TypeError):
                signal.disconnect(slot)  # type: ignore[attr-defined]
        self._connections.clear()

    def follow(self, scene: MenuScene | None) -> None:
        """Shows the menu of ``scene`` and keeps the selection in line with it (``None``: no
        menu is shown, the panel is empty). Does nothing if it already follows that scene.
        """
        if scene is not None and not isValid(scene):
            scene = None
        if scene is self._scene:
            return
        old = self._scene
        if old is not None and isValid(old):
            with contextlib.suppress(RuntimeError, TypeError):
                old.selectionChanged.disconnect(self._on_scene_selection_changed)
        self._scene = scene
        if scene is not None:
            scene.selectionChanged.connect(self._on_scene_selection_changed)
        self._pending.stop()
        self._rebuild()
        self._select_what_the_scene_selects()

    def _live_scene(self) -> MenuScene | None:
        scene = self._scene
        return scene if scene is not None and isValid(scene) else None

    def _menu(self) -> Menu | None:
        scene, doc = self._live_scene(), self._doc
        return (
            doc.project.find_menu(scene.menu_id) if scene is not None and doc is not None else None
        )

    def menu(self) -> Menu | None:
        """The menu whose elements the rows are (``None``: none is shown)."""
        return self._menu()

    # -------------------------------------------------------------------------- filter
    def set_filter(self, text: str) -> None:
        """Shows only the rows whose kind or name contain ``text`` (all of them for "")."""
        self._filter = text.strip().casefold()
        self._apply_filter()
        self.viewport().update()
        self.rowsChanged.emit()

    def content_height(self) -> int:
        """The height that all the rows shown take (0 without one)."""
        count = 0
        for position in range(self.topLevelItemCount()):
            item = self.topLevelItem(position)
            if item is None or item.isHidden():
                continue
            count += 1
            if item.isExpanded():
                count += sum(1 for child in self._children(item) if not child.isHidden())
        return count * self.sizeHintForRow(0) + 2 * self.frameWidth() if count else 0

    def _matches(self, item: QTreeWidgetItem) -> bool:
        kind = item.data(NAME, KIND)
        shown = row_text(ElementKind(kind) if kind else None, item.text(NAME))
        return self._filter in shown.casefold()

    def _apply_filter(self) -> None:
        """A group is shown when it or one of its members matches; all the members of a group
        that matches are.
        """
        for position in range(self.topLevelItemCount()):
            item = self.topLevelItem(position)
            assert item is not None
            found = own = self._matches(item)
            for child in self._children(item):
                shown = own or self._matches(child)
                child.setHidden(not shown)
                found = found or shown
            item.setHidden(not found)

    # ------------------------------------------------------------------------ the rows
    @staticmethod
    def identifier(item: QTreeWidgetItem) -> str:
        """The identifier of the element, or of the group, that a row stands for."""
        return str(item.data(NAME, ID))

    def flush(self) -> None:
        """Makes at once the refresh that waits for the end of the events, if there is one."""
        if self._pending.isActive():
            self._pending.stop()
            self._refresh_now()

    def element_item(self, element_id: str) -> QTreeWidgetItem | None:
        """The row of an element."""
        self.flush()
        return self._items.get(element_id)

    def group_item(self, group_id: str) -> QTreeWidgetItem | None:
        """The row of a group."""
        self.flush()
        return self._groups.get(group_id)

    def _ref(self, item: QTreeWidgetItem) -> RowRef:
        return RowRef(self.identifier(item), bool(item.data(NAME, IS_GROUP)))

    def _member_ids(self, item: QTreeWidgetItem) -> list[str]:
        """The element of a row, or all the members of a group."""
        if not item.data(NAME, IS_GROUP):
            return [str(item.data(NAME, ID))]
        return [self.identifier(child) for child in self._children(item)]

    @staticmethod
    def _children(item: QTreeWidgetItem) -> list[QTreeWidgetItem]:
        return [child for n in range(item.childCount()) if (child := item.child(n)) is not None]

    def _apply(self, item: QTreeWidgetItem, row: LayerRow) -> None:
        """Puts what the row says into the item (what is already there is left alone)."""
        item.setText(NAME, row.label)
        item.setData(NAME, ID, row.ref.id)
        item.setData(NAME, IS_GROUP, row.ref.group)
        item.setData(NAME, KIND, row.kind.value if row.kind is not None else "")
        item.setData(NAME, DIMMED, row.shown is Toggle.OFF)
        item.setData(NAME, OWNER, row.group or "")
        lines = [row.label if row.kind is None else f"{kind_name(row.kind)} — {row.label}"]
        if row.shown is Toggle.OFF:
            lines.append(tr("Masqué : il ne peut pas être sélectionné dans le menu."))
        item.setToolTip(NAME, _tip(*lines))
        for column, state in ((EYE, row.shown), (LOCK, row.locked)):
            item.setData(column, STATE, state.value)
            item.setToolTip(column, _tip(tr(_TOGGLE_TIPS[column, state])))

    def _add(self, parent: QTreeWidgetItem, row: LayerRow) -> None:
        item = QTreeWidgetItem(parent)
        flags = (
            Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsDragEnabled
        )
        if row.ref.group:
            # A group takes drops, so that the rows between its members can be reached.
            item.setFlags(flags | Qt.ItemFlag.ItemIsDropEnabled)
            self._groups[row.ref.id] = item
        else:
            item.setFlags(flags | Qt.ItemFlag.ItemIsEditable)
            self._items[row.ref.id] = item
        self._apply(item, row)
        for child in row.children:
            self._add(item, child)

    def _rebuild(self, rows: list[LayerRow] | None = None) -> None:
        """Makes all the rows again, keeping the groups open or closed, the selection, the
        scroll position and the row with the focus. A name being typed is written as its row
        goes, but dropped if an undo or a redo changed the rows (see ``_undone``).
        """
        if rows is None:
            menu = self._menu()
            rows = layer_rows(menu) if menu is not None else []
        opened = {group: item.isExpanded() for group, item in self._groups.items()}
        selected = [self._ref(item) for item in self.selectedItems()]
        current = self.currentItem()
        current_ref = self._ref(current) if current is not None else None
        scroll = self.verticalScrollBar().value()
        undone, self._undone = self._undone, False
        if undone or self._redo_remains():
            self._close_names()
        self._syncing += 1
        try:
            self.clear()
            self._items.clear()
            self._groups.clear()
            shown = self._menu()
            self._made_from = (self._doc, shown.id if shown is not None else "")
            for row in rows:
                self._add(self.invisibleRootItem(), row)
            for ref in selected:
                found = self._groups.get(ref.id) if ref.group else self._items.get(ref.id)
                if found is not None:
                    found.setSelected(True)
            if current_ref is not None:
                found = (
                    self._groups.get(current_ref.id)
                    if current_ref.group
                    else self._items.get(current_ref.id)
                )
                if found is not None:
                    self.setCurrentItem(found, NAME, QItemSelectionModel.SelectionFlag.NoUpdate)
            # after the current row, which opens the group that holds it
            for group, item in self._groups.items():
                item.setExpanded(opened.get(group, True))
            self._apply_filter()
            self.doItemsLayout()
            self.verticalScrollBar().setValue(scroll)
        finally:
            self._syncing -= 1
        self._signature = signature(rows)
        self.viewport().update()
        self.rowsChanged.emit()

    def _refresh(self) -> None:
        """The project changed: the rows are made again once the events that follow have run."""
        if self._redo_remains():
            self._undone = True
        self._pending.start()

    def _redo_remains(self) -> bool:
        return self._doc is not None and self._doc.undo_stack.redo_remains

    def _close_names(self) -> None:
        """Closes the line of a name being typed, without writing it."""
        for item in self._items.values():
            editor = self.indexWidget(self.indexFromItem(item, NAME))
            if isinstance(editor, QLineEdit):
                self.closeEditor(editor, QAbstractItemDelegate.EndEditHint.RevertModelCache)

    def _refresh_now(self) -> None:
        """The rows again if their structure changed, otherwise their names and toggles where
        they are.
        """
        menu = self._menu()
        rows = layer_rows(menu) if menu is not None else []
        if signature(rows) != self._signature:
            self._rebuild(rows)
        else:
            self._undone = False  # the rows stay, and what is typed in them
            self._update_in_place(rows)
            self._apply_filter()  # a new name may match, or no longer
            self.rowsChanged.emit()
        self._align_with_scene()

    def _update_in_place(self, rows: list[LayerRow]) -> None:
        """The names and toggles of the rows that are there: their structure did not change."""
        for row in rows:
            for each in (row, *row.children):
                item = self._groups[each.ref.id] if each.ref.group else self._items[each.ref.id]
                self._apply(item, each)

    def _on_structure_changed(self, menu_id: str, _element_id: str) -> None:
        if self._doc is not None and self._doc.replacing_elements:
            return  # a pop-up menu made again: its menuChanged follows
        scene = self._live_scene()
        if scene is not None and menu_id == scene.menu_id:
            self._refresh()

    def _on_menu_changed(self, menu_id: str) -> None:
        scene = self._live_scene()
        if scene is not None and menu_id == scene.menu_id:
            self._refresh()

    def _on_element_changed(self, menu_id: str, element_id: str) -> None:
        scene, menu = self._live_scene(), self._menu()
        if scene is None or menu is None or menu_id != scene.menu_id or self._pending.isActive():
            return  # another menu, or the rows are about to be made again
        element, item = menu.get_element(element_id), self._items.get(element_id)
        owner = str(item.data(NAME, OWNER)) if item is not None else ""
        if element is None or item is None or owner != (element.group_id or ""):
            self._refresh()  # a group was made or dissolved
            return
        # A field of one element: its row and that of its group, nothing else.
        was_shown = item.data(EYE, STATE)
        self._apply(item, element_row(element, owner or None))
        group = self._groups.get(owner)
        if group is not None:
            members = [menu.get_element(self.identifier(child)) for child in self._children(group)]
            self._apply(group, group_row(owner, [member for member in members if member]))
        if item.data(EYE, STATE) != was_shown:
            self._align_with_scene()  # a hidden row that was selected is a chosen element again

    # ------------------------------------------------------------------------ selection
    def _selected_ids(self) -> list[str]:
        """The elements that the selected rows stand for and that the editor can select: the
        hidden ones cannot be.
        """
        self.flush()
        found: list[str] = []
        for item in self.selectedItems():
            for element_id in self._member_ids(item):
                row = self._items.get(element_id)
                if row is not None and Toggle(row.data(EYE, STATE)) is Toggle.ON:
                    found.append(element_id)
        return found

    def _on_selection_changed(self) -> None:
        scene = self._live_scene()
        if self._syncing or scene is None:
            return
        self._syncing += 1
        try:
            # Exactly these elements, not their groups: a row of a member selects that member.
            # Rows that are all hidden select nothing, so that a key that acts on the selection
            # (Delete) never acts on elements that the panel does not show as chosen.
            scene.select_ids(self._selected_ids(), whole_groups=False)
        finally:
            self._syncing -= 1

    def _on_scene_selection_changed(self) -> None:
        if not self._syncing:
            self._select_what_the_scene_selects()

    def _shown_members(self, item: QTreeWidgetItem) -> list[str]:
        """The members of a group row that the editor shows (hidden ones are not selectable)."""
        return [
            child_id
            for child_id in self._member_ids(item)
            if Toggle(self._items[child_id].data(EYE, STATE)) is Toggle.ON
        ]

    def _align_with_scene(self) -> None:
        """Puts the selected rows back in line with the scene if the project changed them apart.

        The scene announces a change of its selection, not a project change that leaves it as it
        is: a group dissolved or made out of selected rows, a selected row that was hidden and
        is shown again. The panel is in line when the rows it has selected stand for exactly the
        elements that the scene selects and a group is selected when all that it shows is. A
        row that the scene cannot select (it is hidden) may stay selected, as the user left it.
        """
        scene = self._live_scene()
        if scene is None or self._syncing:
            return
        chosen = set(scene.selected_ids())
        if set(self._selected_ids()) != chosen or any(
            self._group_apart(item, chosen) for item in self._groups.values()
        ):
            self._select_what_the_scene_selects()

    def _group_apart(self, item: QTreeWidgetItem, chosen: set[str]) -> bool:
        """Whether a group row is selected otherwise than as the scene says (a group row that
        shows nothing is left as the user left it).
        """
        shown = self._shown_members(item)
        return bool(shown) and item.isSelected() != chosen.issuperset(shown)

    def _select_what_the_scene_selects(self) -> None:
        self.flush()  # the rows of an element that has just been added
        scene = self._live_scene()
        chosen = set(scene.selected_ids()) if scene is not None else set()
        self._syncing += 1
        try:
            self.clearSelection()
            first: QTreeWidgetItem | None = None
            for element_id in chosen:
                item = self._items.get(element_id)
                if item is not None:
                    item.setSelected(True)
                    first = self._higher(first, item)
            for item in self._groups.values():  # a group is chosen when all it shows is
                shown = self._shown_members(item)
                if shown and chosen.issuperset(shown):
                    item.setSelected(True)
            if first is not None:
                self.scrollToItem(first)
        finally:
            self._syncing -= 1

    def _higher(self, one: QTreeWidgetItem | None, other: QTreeWidgetItem) -> QTreeWidgetItem:
        """Of two rows, the one that comes first in the panel."""
        if one is None:
            return other
        return one if self.visualItemRect(one).top() <= self.visualItemRect(other).top() else other

    # ----------------------------------------------------------------- eye, lock, name
    def _toggle_at(self, event: QMouseEvent) -> bool:
        """A press on the eye or the lock of a row: flips it (and nothing else happens)."""
        position = event.position().toPoint()
        item, column = self.itemAt(position), self.columnAt(position.x())
        menu, doc = self._menu(), self._doc
        if (
            event.button() != Qt.MouseButton.LeftButton
            or item is None
            or column not in (EYE, LOCK)
            or menu is None
            or doc is None
        ):
            return False
        state = Toggle(item.data(column, STATE))
        if column == EYE:
            layer_ops.set_flag(doc, menu.id, self._member_ids(item), "visible", state is Toggle.OFF)
        else:
            layer_ops.set_flag(
                doc, menu.id, self._member_ids(item), "locked", state is not Toggle.ON
            )
        return True

    def _leave_the_text(self) -> bool:
        """Lets go of the text of a video button selected on the canvas, apart from its picture:
        a row stands for the whole button. ``False``: none was.
        """
        scene = self._live_scene()
        if scene is None or scene.label_selected() is None:
            return False
        scene.select_label(None)
        return True

    def mousePressEvent(self, event: QMouseEvent) -> None:
        self.flush()
        if self._toggle_at(event):
            event.accept()
            return
        if self.itemAt(event.position().toPoint()) is not None:
            self._leave_the_text()
        super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        self.flush()
        if self._toggle_at(event):  # two quick clicks on an eye flip it twice
            event.accept()
        else:
            super().mouseDoubleClickEvent(event)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        # F2 renames the current row, as the guide says, on every platform: for Qt the key that
        # edits is F2 except on macOS, where it is Return, and F2 does nothing there.
        key = event.key()
        if key in (Qt.Key.Key_F2, Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.flush()
            item = self.currentItem()
            # A row that the filter hides, or of a closed group, is not renamed: the line of its
            # name would be a sliver at the top of the list, which renames what is not seen.
            unseen = item is not None and self.visualItemRect(item).isEmpty()
            if item is not None and not unseen:
                self.scrollToItem(item)  # else the line would open out of sight, above or below
            if key == Qt.Key.Key_F2 and item is not None and not unseen:
                self.editItem(item, NAME)  # (a group has no name to edit: nothing opens)
            if key == Qt.Key.Key_F2 or unseen:
                event.accept()
                return
        if key == Qt.Key.Key_Escape and self._leave_the_text():  # as Escape on the canvas
            event.accept()
            return
        super().keyPressEvent(event)

    def _on_renamed(self, element_id: str, text: str) -> None:
        (made_in, menu_id), doc = self._made_from, self._doc
        menu = doc.project.find_menu(menu_id) if doc is not None and doc is made_in else None
        element = menu.get_element(element_id) if menu is not None else None
        if menu is None or doc is None or element is None:
            return
        # What the row shows is not a name: leaving it as it is does not give the element one.
        if text.strip() != element_label(element):
            layer_ops.rename_element(doc, menu.id, element_id, text)

    # ------------------------------------------------------------------- drag and drop
    def _dragged(self) -> list[RowRef]:
        return [self._ref(item) for item in self.selectedItems()]

    def _from_here(self, source: QObject | None) -> bool:
        """Whether a drag comes from the panel (or from nowhere Qt knows of, as a drag made of
        synthetic events): rows of another view are not layers.
        """
        return source is None or source is self

    def _order_for(self, event: QDragMoveEvent) -> list[str] | None:
        """The stacking order that dropping here would make, ``None`` if it is refused."""
        menu = self._menu()
        position = self.dropIndicatorPosition()
        if menu is None or not self._from_here(event.source()):
            return None
        if position == QAbstractItemView.DropIndicatorPosition.OnItem:
            return None
        item = self.itemAt(event.position().toPoint())
        below = position == QAbstractItemView.DropIndicatorPosition.BelowItem
        if item is not None and below and item.isExpanded() and item.childCount():
            # The line under the row of an open group is above its first member.
            item, below = item.child(0), False
        target = self._ref(item) if item is not None else None
        return drop_order(menu, self._dragged(), target, below)

    def dragMoveEvent(self, event: QDragMoveEvent) -> None:
        self.flush()
        self._drop = None
        super().dragMoveEvent(event)  # the indicator, the scrolling
        if not event.isAccepted():
            return
        self._drop = self._order_for(event)
        if self._drop is None:
            # Not a place for these rows: no indicator that promises a drop that will be refused.
            self.setDropIndicatorShown(False)
            super().dragMoveEvent(event)
            self.setDropIndicatorShown(True)
            event.ignore()

    def dragLeaveEvent(self, event: QDragLeaveEvent) -> None:
        self._drop = None
        super().dragLeaveEvent(event)

    def dropEvent(self, event: QDropEvent) -> None:
        # Qt must not move the rows, nor remove them from where they were dragged from: the
        # document is changed, and the rows follow. That is done once the drag has ended.
        self._dropped, self._drop = self._drop, None
        event.setDropAction(Qt.DropAction.IgnoreAction)
        event.accept()
        self.stopAutoScroll()  # what Qt does at the end of a drop
        self.setState(QAbstractItemView.State.NoState)
        self.viewport().update()
        QTimer.singleShot(0, self, self._apply_drop)

    def _apply_drop(self) -> None:
        order, self._dropped = self._dropped, None
        menu, doc = self._menu(), self._doc
        if order is not None and menu is not None and doc is not None:
            layer_ops.reorder_layers(doc, menu.id, order)

    # ---------------------------------------------------------------------- painting
    def empty_text(self) -> str:
        """What the panel says in the place of the rows: that no menu is open, that the menu
        has no element, that the filter hides them all, or nothing (``""``) while rows are shown.
        """
        self.flush()
        rows = [self.topLevelItem(n) for n in range(self.topLevelItemCount())]
        if any(item is not None and not item.isHidden() for item in rows):
            return ""
        if rows:
            return tr("Aucun calque ne correspond.")
        if self._menu() is None:
            return tr("Aucun menu ouvert.")
        return tr("Aucun élément dans ce menu.")

    def currentChanged(
        self,
        chosen: QModelIndex | QPersistentModelIndex,
        before: QModelIndex | QPersistentModelIndex,
        /,
    ) -> None:
        super().currentChanged(chosen, before)
        self.viewport().update()  # all of it: the frame of the keyboard comes or goes

    def paintEvent(self, event: QPaintEvent) -> None:
        super().paintEvent(event)
        current_row = self.currentItem()
        # One filtered out, in a closed group or scrolled out of view is not seen.
        if self.hasFocus() and (
            current_row is None
            or not self.visualItemRect(current_row).intersects(self.viewport().rect())
        ):
            paint_focus_frame(self.viewport())
        text = self.empty_text()
        if not text:
            return
        painter = QPainter(self.viewport())
        # The faint color of the glyphs: the palette's disabled text is overridden by the style
        # sheet, which gives every widget the color of the text.
        colors = self.colors
        painter.setPen(
            colors.glyph
            if colors is not None and colors.glyph is not None
            else self.palette().color(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Text)
        )
        painter.drawText(
            self.viewport().rect().adjusted(8, 8, -8, -8),
            int(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop)
            | Qt.TextFlag.TextWordWrap.value,
            text,
        )
        painter.end()
