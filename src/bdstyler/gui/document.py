"""Document open in the editor: project + undo stack + change signals.

Separation of responsibilities:

* the **model** (:mod:`bdstyler.models`) does not know Qt;
* the **document** (here) is the only one that mutates the model, and emits a signal at
  each mutation;
* the **commands** (:mod:`bdstyler.gui.commands`) call the ``apply_*`` methods of the
  document in ``redo``/``undo`` and are the *only* ones to do so;
* the **views** (scene, panels) just listen to the signals.

The ``apply_*`` methods record nothing in the undo stack: use the commands or
:mod:`bdstyler.gui.operations`.
"""

from __future__ import annotations

import copy
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QUndoCommand, QUndoStack
from shiboken6 import isValid

from bdstyler.core.label_placement import PlacementMemory
from bdstyler.i18n import tr
from bdstyler.models import Guide, Menu, MenuElement, Project, Title


def get_by_path(obj: Any, path: str) -> Any:
    """Reads an attribute by dotted path (``"style.normal.fill"``)."""
    for part in path.split("."):
        obj = getattr(obj, part)
    return obj


def set_by_path(obj: Any, path: str, value: Any) -> None:
    """Writes an attribute by dotted path; the intermediate objects must be mutable."""
    *parents, last = path.split(".")
    for part in parents:
        obj = getattr(obj, part)
    setattr(obj, last, value)


def _still_wanted(
    late: list[QUndoCommand | str | None],
) -> list[QUndoCommand | str | None]:
    """What was held back, without the writes for what the step removed nor the groups of which
    nothing is left (:class:`_UndoStack`; a text begins a group, ``None`` ends it).
    """
    kept: list[QUndoCommand | str | None] = []
    for entry in late:
        if isinstance(entry, QUndoCommand):
            has_target = getattr(entry, "has_target", None)
            if has_target is not None and not has_target():
                continue
        elif entry is None and kept and isinstance(kept[-1], str):
            kept.pop()
            continue
        kept.append(entry)
    return kept


class _UndoStack(QUndoStack):
    """A stack that takes nothing in while it undoes or redoes a step, nor while it takes in a
    command that changes a pop-up menu.

    A field that loses the focus because of what a step changes (the row or the element it was
    for goes away, the inspector turns to another page) writes what was typed in it then. Taken in
    at once during an undo or a redo, that write would delete the steps from the one under way on,
    that one included (the application ended without a word on Redo), or would be applied after the
    index had moved, as a change that no Undo takes back. Half way through a change of a pop-up
    menu, it could find a menu that looks like the standard one and make it again, after which Undo
    no longer gave it back as it was. What is pushed meanwhile is taken in once the step is done,
    but for the writes in what the step removed: they would raise, which leaves a group open and
    the stack unusable.
    """

    def __init__(self, parent: QObject) -> None:
        super().__init__(parent)
        self._stepping = False
        self._redo_remains = False  # see redo_remains
        self._pushing = 0  # commands being taken in, one inside another
        #: Set by the document: the command being taken in changes a pop-up menu.
        self.popup_changing = False
        self._late: list[QUndoCommand | str | None] = []  # see _still_wanted

    @property
    def busy(self) -> bool:
        """Whether a step is under way, being undone, redone or taken in: what the step before it
        found may no longer hold.
        """
        return self._stepping or self._pushing > 0

    @property
    def redo_remains(self) -> bool:
        """Whether a step is being undone or redone that leaves steps to redo: a command pushed
        once it is done drops them.
        """
        return self._redo_remains

    def undo(self) -> None:
        self._redo_remains = True
        self._step(super().undo)

    def redo(self) -> None:
        self._redo_remains = self.index() + 1 < self.count()
        self._step(super().redo)

    def push(self, cmd: QUndoCommand) -> None:
        if self._holding():
            self._late.append(cmd)
            return
        if not self._pushing:
            self.popup_changing = False
        self._pushing += 1
        try:
            super().push(cmd)
        finally:
            self._pushing -= 1
            if not self._pushing:
                self._take_late()

    def beginMacro(self, text: str) -> None:
        if self._holding():
            self._late.append(text)
        else:
            super().beginMacro(text)

    def endMacro(self) -> None:
        if self._holding():
            self._late.append(None)
        else:
            super().endMacro()

    def _holding(self) -> bool:
        """Whether what is pushed now waits for the step under way."""
        return self._stepping or (self._pushing > 0 and self.popup_changing)

    def _step(self, step: Callable[[], None]) -> None:
        self._stepping = True
        try:
            step()
        finally:
            self._stepping = False
            self._redo_remains = False
            self._take_late()

    def _take_late(self) -> None:
        """Takes in what was held back."""
        self.popup_changing = False
        late, self._late = self._late, []
        for entry in _still_wanted(late):
            if entry is None:
                super().endMacro()
            elif isinstance(entry, str):
                super().beginMacro(entry)
            else:
                self.push(entry)


class ProjectDocument(QObject):
    """A project being edited."""

    # Structure
    # The pop-up menu of a title is a menu for these three: ``Project.popup_owner`` tells which
    menuAdded = Signal(str)  # menu_id
    menuRemoved = Signal(str)
    menuChanged = Signal(str)  # name, resolution, background, default button, stacking order
    titleAdded = Signal(str)  # title_id
    titleRemoved = Signal(str)
    titleChanged = Signal(str)
    projectChanged = Signal()  # name, disc settings, main menu, startup, order of the menus
    # Elements of a menu
    elementAdded = Signal(str, str)  # menu_id, element_id
    elementRemoved = Signal(str, str)
    elementChanged = Signal(str, str)
    # Guides of a menu: a help for the editor, nothing of the disc, so no ``menuChanged``
    guidesChanged = Signal(str)  # menu_id
    # File
    pathChanged = Signal()
    modifiedChanged = Signal(bool)

    def __init__(
        self,
        project: Project | None = None,
        path: Path | None = None,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self.project: Project = project if project is not None else Project.new()
        self._path = path
        self.undo_stack = _UndoStack(self)
        self.undo_stack.setUndoLimit(500)
        #: Where the placements of the labels of this project began (see
        #: :mod:`~bdstyler.core.label_placement`); another project comes with another document.
        self.placement_memory = PlacementMemory()
        #: A macro makes the pop-up menus again once for all its commands
        #: (:func:`~bdstyler.gui.commands.following_popups`).
        self.popups_deferred = False
        #: While a pop-up menu made again tells of its elements: ``menuChanged`` follows, so that
        #: what rebuilds a whole list from them does it once (:meth:`apply_popup_elements`).
        self.replacing_elements = False
        self.undo_stack.cleanChanged.connect(self._on_clean_changed)

    # -- file -------------------------------------------------------------
    @property
    def path(self) -> Path | None:
        return self._path

    def set_path(self, path: Path | None) -> None:
        if path != self._path:
            self._path = path
            self.pathChanged.emit()

    @property
    def is_modified(self) -> bool:
        return not self.undo_stack.isClean()

    def mark_saved(self) -> None:
        """To call after a successful save."""
        self.undo_stack.setClean()

    def mark_modified(self) -> None:
        """The project differs from its file without an undoable command (files found again…)."""
        self.undo_stack.resetClean()

    def display_name(self) -> str:
        return self._path.name if self._path is not None else self.project.name

    def _on_clean_changed(self, clean: bool) -> None:
        # QUndoStack also emits cleanChanged during its destruction, when this document is already
        # half destroyed: nothing is emitted anymore then.
        if isValid(self):
            self.modifiedChanged.emit(not clean)

    @contextmanager
    def macro(self, text: str) -> Iterator[None]:
        """Groups several commands into a single undo step.

        The block must push at least one command (otherwise an empty step would be created).
        """
        self.undo_stack.beginMacro(text)
        try:
            yield
        finally:
            self.undo_stack.endMacro()

    # -- safe access ----------------------------------------------------------
    def require_menu(self, menu_id: str) -> Menu:
        """The menu of the disc or the pop-up menu of a title that has this identifier."""
        menu = self.project.find_menu(menu_id)
        if menu is None:
            raise KeyError(tr("Menu introuvable : {menu_id}").format(menu_id=menu_id))
        return menu

    def require_element(self, menu_id: str, element_id: str) -> MenuElement:
        element = self.require_menu(menu_id).get_element(element_id)
        if element is None:
            raise KeyError(tr("Élément introuvable : {element_id}").format(element_id=element_id))
        return element

    def require_title(self, title_id: str) -> Title:
        title = self.project.get_title(title_id)
        if title is None:
            raise KeyError(tr("Titre introuvable : {title_id}").format(title_id=title_id))
        return title

    def _menu_changes(self, menu_id: str) -> None:
        """Tells the stack when the menu about to change is a pop-up menu (:class:`_UndoStack`)."""
        if self.project.popup_owner(menu_id) is not None:
            self.undo_stack.popup_changing = True

    # -- mutations: project --------------------------------------------------
    def apply_project_field(self, path: str, value: Any) -> None:
        set_by_path(self.project, path, value)
        self.projectChanged.emit()

    # -- mutations: menus ---------------------------------------------------
    def apply_insert_menu(self, menu: Menu, index: int | None = None) -> None:
        self.project.add_menu(menu, index)
        self.menuAdded.emit(menu.id)
        self.projectChanged.emit()  # the first menu added becomes the main menu

    def apply_remove_menu(self, menu_id: str) -> Menu:
        menu = self.project.remove_menu(menu_id)
        self.menuRemoved.emit(menu_id)
        return menu

    def apply_menu_order(self, order: list[str]) -> None:
        """Sets the order of the menus (the list of all their identifiers)."""
        menus = self.project.menus
        by_id = {menu.id: menu for menu in menus}
        if set(order) != set(by_id) or len(order) != len(by_id):
            raise ValueError(tr("L'ordre demandé ne correspond pas aux menus du projet"))
        menus[:] = [by_id[menu_id] for menu_id in order]  # the same list, the same menus
        self.projectChanged.emit()

    def apply_menu_field(self, menu_id: str, path: str, value: Any) -> None:
        self._menu_changes(menu_id)
        set_by_path(self.require_menu(menu_id), path, value)
        self.menuChanged.emit(menu_id)

    def apply_set_order(self, menu_id: str, order: list[str]) -> None:
        """Sets the stacking order (list of identifiers, from the back to the foreground)."""
        self._menu_changes(menu_id)
        menu = self.require_menu(menu_id)
        by_id = {element.id: element for element in menu.elements}
        if set(order) != set(by_id) or len(order) != len(by_id):
            raise ValueError(tr("L'ordre demandé ne correspond pas aux éléments du menu"))
        menu.elements[:] = [by_id[element_id] for element_id in order]
        self.menuChanged.emit(menu_id)

    def apply_guides(self, menu_id: str, guides: Sequence[Guide]) -> None:
        """Replaces the guides of the menu. Only ``guidesChanged`` is emitted: nothing that a guide
        changes is on the disc, so the thumbnails, the size gauge and the simulation are left
        alone."""
        self.require_menu(menu_id).guides[:] = guides
        self.guidesChanged.emit(menu_id)

    # -- mutations: elements ------------------------------------------------
    def apply_insert_element(
        self, menu_id: str, element: MenuElement, index: int | None = None
    ) -> None:
        self._menu_changes(menu_id)
        menu = self.require_menu(menu_id)
        menu.elements.insert(len(menu.elements) if index is None else index, element)
        self.elementAdded.emit(menu_id, element.id)

    def apply_remove_element(self, menu_id: str, element_id: str) -> tuple[MenuElement, int]:
        self._menu_changes(menu_id)
        menu = self.require_menu(menu_id)
        index = menu.index_of(element_id)
        element = menu.elements.pop(index)
        self.elementRemoved.emit(menu_id, element_id)
        return element, index

    def apply_element_field(self, menu_id: str, element_id: str, path: str, value: Any) -> None:
        self._menu_changes(menu_id)
        set_by_path(self.require_element(menu_id, element_id), path, value)
        self.elementChanged.emit(menu_id, element_id)

    # -- mutations: titles --------------------------------------------------
    def apply_insert_title(self, title: Title, index: int | None = None) -> None:
        self.project.add_title(title, index)
        self.titleAdded.emit(title.id)

    def apply_remove_title(self, title_id: str) -> Title:
        """Removes the title, and its pop-up menu with it: said first, so that what shows that
        menu has left it before it hears that the title is gone. A title that comes back says
        nothing of its pop-up menu, which nobody asked to see again."""
        title = self.project.remove_title(title_id)
        if title.popup is not None:
            self.menuRemoved.emit(title.popup.id)
        self.titleRemoved.emit(title_id)
        return title

    def apply_title_field(self, title_id: str, path: str, value: Any) -> None:
        set_by_path(self.require_title(title_id), path, value)
        self.titleChanged.emit(title_id)

    def apply_popup_elements(
        self, title_id: str, elements: Sequence[MenuElement], default_button_id: str | None
    ) -> None:
        """Gives the pop-up menu of the title other elements, the menu staying the one that it
        is: a view that shows it goes on showing it. An element that is as it was stays the object
        that it is, and nothing is said of it: a name typed tells of the buttons that change. The
        others come in as copies: what is given stays the caller's, unchanged.
        """
        menu = self.require_title(title_id).popup
        assert menu is not None
        before = {element.id: element for element in menu.elements}
        after = [
            old if (old := before.get(new.id)) == new else copy.deepcopy(new) for new in elements
        ]
        kept = {element.id for element in after if before.get(element.id) is element}
        gone = [element_id for element_id in before if element_id not in kept]
        came = [element.id for element in after if element.id not in kept]
        same_order = [element.id for element in after] == list(before)
        if same_order and not gone and not came and menu.default_button_id == default_button_id:
            return
        self.undo_stack.popup_changing = True
        menu.elements = after
        menu.default_button_id = default_button_id
        self.replacing_elements = True
        try:
            for element_id in gone:
                self.elementRemoved.emit(menu.id, element_id)
            for element_id in came:
                self.elementAdded.emit(menu.id, element_id)
        finally:
            self.replacing_elements = False
        self.menuChanged.emit(menu.id)

    def apply_title_popup(self, title_id: str, popup: Menu | None, *, shown: bool = True) -> None:
        """Gives the title this pop-up menu, in place of the one it had (``None``: no more).
        ``shown``: the editor opens it, as one made for a title (not one of those that a template
        brings to every title).
        """
        title = self.require_title(title_id)
        self.undo_stack.popup_changing = True
        replaced, title.popup = title.popup, popup
        if replaced is not None:
            self.menuRemoved.emit(replaced.id)
        if popup is not None and shown:
            self.menuAdded.emit(popup.id)
        self.titleChanged.emit(title_id)
