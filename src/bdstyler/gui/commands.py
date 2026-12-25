"""Undo / redo commands.

Every change of the project by the user goes through a ``QUndoCommand`` pushed onto
``ProjectDocument.undo_stack``; this is what makes the editor 100 % undoable and provides the
"modified" indicator for free (``QUndoStack.isClean``).

Values are deep-copied at construction: a command never shares a mutable object with the
live model.
"""

from __future__ import annotations

import copy
from collections.abc import Hashable, Sequence
from dataclasses import dataclass
from typing import Any, Literal

from PySide6.QtGui import QUndoCommand

from bdstyler.core.disc_start import start_after_menu_removal, start_after_title_removal
from bdstyler.i18n import tr
from bdstyler.models import Action, Guide, Menu, MenuElement, Navigation, Title

from .document import ProjectDocument, get_by_path

#: Merge identifier of the "mergeable" :class:`SetFieldCommand` (repeated typing, arrows).
MERGE_ID = 0x424453


@dataclass(frozen=True, slots=True)
class Target:
    """Designates the object whose field is changed."""

    kind: Literal["element", "menu", "title", "project"]
    menu_id: str = ""
    element_id: str = ""
    title_id: str = ""


class SetFieldCommand(QUndoCommand):
    """Replaces the value of a field (dotted path) of an element, menu, title or the project.

    With ``mergeable=True``, consecutive changes of the *same* field of the *same* object merge
    into a single undo step (keyboard input, arrow keys). ``merge_key``: two changes merge only if
    their keys are equal, for a field that holds several things that change one at a time (the
    list of the subtitle tracks of a title: the key is the track that is changed).
    """

    def __init__(
        self,
        doc: ProjectDocument,
        target: Target,
        field: str,
        new_value: Any,
        text: str,
        *,
        mergeable: bool = False,
        merge_key: Hashable = None,
    ) -> None:
        super().__init__(text)
        self._doc = doc
        self._target = target
        self._field = field
        self._mergeable = mergeable
        self._merge_key = merge_key
        self._old = copy.deepcopy(get_by_path(self._object(), field))
        self._new = copy.deepcopy(new_value)

    # -- factories -----------------------------------------------------------
    @classmethod
    def for_element(
        cls,
        doc: ProjectDocument,
        menu_id: str,
        element_id: str,
        field: str,
        value: Any,
        text: str,
        *,
        mergeable: bool = False,
    ) -> SetFieldCommand:
        target = Target("element", menu_id=menu_id, element_id=element_id)
        return cls(doc, target, field, value, text, mergeable=mergeable)

    @classmethod
    def for_menu(
        cls,
        doc: ProjectDocument,
        menu_id: str,
        field: str,
        value: Any,
        text: str,
        *,
        mergeable: bool = False,
    ) -> SetFieldCommand:
        return cls(doc, Target("menu", menu_id=menu_id), field, value, text, mergeable=mergeable)

    @classmethod
    def for_title(
        cls,
        doc: ProjectDocument,
        title_id: str,
        field: str,
        value: Any,
        text: str,
        *,
        mergeable: bool = False,
        merge_key: Hashable = None,
    ) -> SetFieldCommand:
        target = Target("title", title_id=title_id)
        return cls(doc, target, field, value, text, mergeable=mergeable, merge_key=merge_key)

    @classmethod
    def for_project(
        cls,
        doc: ProjectDocument,
        field: str,
        value: Any,
        text: str,
        *,
        mergeable: bool = False,
    ) -> SetFieldCommand:
        return cls(doc, Target("project"), field, value, text, mergeable=mergeable)

    @property
    def changes_nothing(self) -> bool:
        """The field already has this value: pushed, the command would be an undo step that
        undoes nothing, and a saved project would be marked as modified."""
        return bool(self._old == self._new)

    # -- QUndoCommand --------------------------------------------------------
    def _object(self) -> Any:
        target = self._target
        if target.kind == "element":
            return self._doc.require_element(target.menu_id, target.element_id)
        if target.kind == "menu":
            return self._doc.require_menu(target.menu_id)
        if target.kind == "title":
            return self._doc.require_title(target.title_id)
        return self._doc.project

    def _write(self, value: Any) -> None:
        value = copy.deepcopy(value)
        target = self._target
        if target.kind == "element":
            self._doc.apply_element_field(target.menu_id, target.element_id, self._field, value)
        elif target.kind == "menu":
            self._doc.apply_menu_field(target.menu_id, self._field, value)
        elif target.kind == "title":
            self._doc.apply_title_field(target.title_id, self._field, value)
        else:
            self._doc.apply_project_field(self._field, value)

    def redo(self) -> None:
        self._write(self._new)

    def undo(self) -> None:
        self._write(self._old)

    def id(self) -> int:
        return MERGE_ID if self._mergeable else -1

    def mergeWith(self, other: QUndoCommand) -> bool:
        if (
            not isinstance(other, SetFieldCommand)
            or not (self._mergeable and other._mergeable)
            or other._target != self._target
            or other._field != self._field
            or other._merge_key != self._merge_key
        ):
            return False
        self._new = other._new  # the original old value is kept for undo
        self.setText(other.text())
        return True


class AddElementCommand(QUndoCommand):
    def __init__(
        self,
        doc: ProjectDocument,
        menu_id: str,
        element: MenuElement,
        index: int | None = None,
        text: str | None = None,
    ) -> None:
        super().__init__(tr("Ajouter un élément") if text is None else text)
        self._doc = doc
        self._menu_id = menu_id
        self._element = element
        self._index = index

    def redo(self) -> None:
        self._doc.apply_insert_element(self._menu_id, self._element, self._index)
        # Remembers the real position: a redo after an undo reinserts at exactly the same place.
        self._index = self._doc.require_menu(self._menu_id).index_of(self._element.id)

    def undo(self) -> None:
        self._doc.apply_remove_element(self._menu_id, self._element.id)


class RemoveElementsCommand(QUndoCommand):
    """Deletes elements and cleans up what referenced them.

    The navigation neighbors pointing to a deleted button are cleared and the default button
    is reset; ``undo`` restores everything identically.
    """

    def __init__(
        self,
        doc: ProjectDocument,
        menu_id: str,
        element_ids: Sequence[str],
        text: str | None = None,
    ) -> None:
        count = len(element_ids)
        if text is None:
            text = (
                tr("Supprimer")
                if count == 1
                else tr("Supprimer {count} éléments").format(count=count)
            )
        super().__init__(text)
        self._doc = doc
        self._menu_id = menu_id
        wanted = set(element_ids)
        menu = doc.require_menu(menu_id)
        self._ids = [element.id for element in menu.elements if element.id in wanted]
        self._removed: list[tuple[int, MenuElement]] = []  # by increasing index
        self._nav_backup: list[tuple[str, Navigation]] = []
        self._old_default: str | None = None

    def redo(self) -> None:
        doc, menu_id = self._doc, self._menu_id
        menu = doc.require_menu(menu_id)
        self._old_default = menu.default_button_id
        removed = []
        for element_id in reversed(self._ids):  # from the end to the start: the indexes stay valid
            element, index = doc.apply_remove_element(menu_id, element_id)
            removed.append((index, element))
        self._removed = sorted(removed, key=lambda pair: pair[0])
        gone = set(self._ids)
        self._nav_backup = []
        for button in menu.buttons():
            before = copy.deepcopy(button.navigation)
            changed = False
            for element_id in gone:
                changed = button.navigation.clear_target(element_id) or changed
            if changed:
                self._nav_backup.append((button.id, before))
                doc.elementChanged.emit(menu_id, button.id)
        if self._old_default in gone:
            doc.apply_menu_field(menu_id, "default_button_id", None)

    def undo(self) -> None:
        doc, menu_id = self._doc, self._menu_id
        for index, element in self._removed:  # increasing order: each index is valid again
            doc.apply_insert_element(menu_id, element, index)
        for button_id, navigation in self._nav_backup:
            doc.apply_element_field(menu_id, button_id, "navigation", copy.deepcopy(navigation))
        if doc.require_menu(menu_id).default_button_id != self._old_default:
            doc.apply_menu_field(menu_id, "default_button_id", self._old_default)


class ReorderElementsCommand(QUndoCommand):
    """Changes the stacking order (foreground / background)."""

    def __init__(self, doc: ProjectDocument, menu_id: str, new_order: list[str], text: str) -> None:
        super().__init__(text)
        self._doc = doc
        self._menu_id = menu_id
        self._new = list(new_order)
        self._old = [element.id for element in doc.require_menu(menu_id).elements]

    def redo(self) -> None:
        self._doc.apply_set_order(self._menu_id, self._new)

    def undo(self) -> None:
        self._doc.apply_set_order(self._menu_id, self._old)


class ReorderMenusCommand(QUndoCommand):
    """Changes the order of the menus, which changes what none of them holds or leads to."""

    def __init__(self, doc: ProjectDocument, new_order: list[str], text: str) -> None:
        super().__init__(text)
        self._doc = doc
        self._new = list(new_order)
        self._old = [menu.id for menu in doc.project.menus]

    def redo(self) -> None:
        self._doc.apply_menu_order(self._new)

    def undo(self) -> None:
        self._doc.apply_menu_order(self._old)


class SetGuidesCommand(QUndoCommand):
    """Replaces the guides of a menu, as a whole: one gesture on the guides is one undo step.

    Not mergeable: two gestures stay two steps. The guides are immutable, so the lists are
    copied and nothing else is shared with the live model.
    """

    def __init__(
        self, doc: ProjectDocument, menu_id: str, new_guides: Sequence[Guide], text: str
    ) -> None:
        super().__init__(text)
        self._doc = doc
        self._menu_id = menu_id
        self._new = list(new_guides)
        self._old = list(doc.require_menu(menu_id).guides)

    def redo(self) -> None:
        self._doc.apply_guides(self._menu_id, self._new)

    def undo(self) -> None:
        self._doc.apply_guides(self._menu_id, self._old)


class AddMenuCommand(QUndoCommand):
    def __init__(self, doc: ProjectDocument, menu: Menu, index: int | None = None) -> None:
        super().__init__(tr("Ajouter un menu"))
        self._doc = doc
        self._menu = menu
        self._index = index
        self._old_top: str | None = None

    def redo(self) -> None:
        self._old_top = self._doc.project.top_menu_id
        self._doc.apply_insert_menu(self._menu, self._index)

    def undo(self) -> None:
        self._doc.apply_remove_menu(self._menu.id)
        self._doc.apply_project_field("top_menu_id", self._old_top)


def _start_elsewhere(doc: ProjectDocument, start: Action | None) -> Action | None:
    """Gives the disc this start, unless ``None`` (it keeps its own); returns the one replaced."""
    if start is None:
        return None
    replaced = doc.project.first_play
    doc.apply_project_field("first_play", start)
    return replaced


class RemoveMenuCommand(QUndoCommand):
    """Removes a menu. A disc that started on it starts on its main menu instead, and ``undo``
    gives everything back: the menu, the main menu and the start of the disc.
    """

    def __init__(self, doc: ProjectDocument, menu_id: str) -> None:
        super().__init__(tr("Supprimer le menu"))
        self._doc = doc
        self._menu_id = menu_id
        self._menu: Menu | None = None
        self._index = 0
        self._old_top: str | None = None
        self._old_start: Action | None = None

    def redo(self) -> None:
        project = self._doc.project
        self._index = next(i for i, menu in enumerate(project.menus) if menu.id == self._menu_id)
        self._old_top = project.top_menu_id
        # The start moves first: it never names a menu that is no longer there.
        self._old_start = _start_elsewhere(
            self._doc, start_after_menu_removal(project, self._menu_id)
        )
        self._menu = self._doc.apply_remove_menu(self._menu_id)
        if project.top_menu_id == self._menu_id:
            replacement = project.menus[0].id if project.menus else None
            self._doc.apply_project_field("top_menu_id", replacement)

    def undo(self) -> None:
        assert self._menu is not None
        self._doc.apply_insert_menu(self._menu, self._index)
        self._doc.apply_project_field("top_menu_id", self._old_top)
        if self._old_start is not None:
            self._doc.apply_project_field("first_play", self._old_start)


class AddTitleCommand(QUndoCommand):
    def __init__(self, doc: ProjectDocument, title: Title, index: int | None = None) -> None:
        super().__init__(tr("Ajouter un titre"))
        self._doc = doc
        self._title = title
        self._index = index

    def redo(self) -> None:
        self._doc.apply_insert_title(self._title, self._index)

    def undo(self) -> None:
        self._doc.apply_remove_title(self._title.id)


class SetTitlePopupCommand(QUndoCommand):
    """Gives a title a pop-up menu, in place of the one it has, or takes it away (``None``).

    The menus themselves are kept, never copies: the steps before and after this one name their
    elements, and an open canvas holds them.
    """

    def __init__(self, doc: ProjectDocument, title_id: str, popup: Menu | None, text: str) -> None:
        super().__init__(text)
        self._doc = doc
        self._title_id = title_id
        self._new = popup
        self._old = doc.require_title(title_id).popup

    def redo(self) -> None:
        self._doc.apply_title_popup(self._title_id, self._new)

    def undo(self) -> None:
        self._doc.apply_title_popup(self._title_id, self._old)


class RemoveTitleCommand(QUndoCommand):
    """Removes a title. A disc that started with it starts on its main menu instead, and
    ``undo`` gives back the title and the start of the disc.
    """

    def __init__(self, doc: ProjectDocument, title_id: str) -> None:
        super().__init__(tr("Supprimer le titre"))
        self._doc = doc
        self._title_id = title_id
        self._title: Title | None = None
        self._index = 0
        self._old_start: Action | None = None

    def redo(self) -> None:
        project = self._doc.project
        titles = project.titles
        self._index = next(i for i, title in enumerate(titles) if title.id == self._title_id)
        # The start moves first: it never names a title that is no longer there.
        self._old_start = _start_elsewhere(
            self._doc, start_after_title_removal(project, self._title_id)
        )
        self._title = self._doc.apply_remove_title(self._title_id)

    def undo(self) -> None:
        assert self._title is not None
        self._doc.apply_insert_title(self._title, self._index)
        if self._old_start is not None:
            self._doc.apply_project_field("first_play", self._old_start)
