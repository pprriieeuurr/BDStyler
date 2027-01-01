"""Undo / redo commands.

Every change of the project by the user goes through a ``QUndoCommand`` pushed onto
``ProjectDocument.undo_stack``; this is what makes the editor 100 % undoable and provides the
"modified" indicator for free (``QUndoStack.isClean``).

Values are deep-copied at construction: a command never shares a mutable object with the
live model.
"""

from __future__ import annotations

import copy
import pickle
from collections.abc import Callable, Hashable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any, Literal

from PySide6.QtGui import QUndoCommand

from bdstyler.core.disc_start import start_after_menu_removal, start_after_title_removal
from bdstyler.core.standard_popup import remade_popups, standard_titles
from bdstyler.core.title_names import linked_elements, shown_field
from bdstyler.i18n import tr
from bdstyler.models import Action, Button, Guide, Menu, MenuElement, Navigation, Rect, Title

from .document import ProjectDocument, get_by_path

#: Merge identifier of the "mergeable" :class:`SetFieldCommand` (repeated typing, arrows).
MERGE_ID = 0x424453

#: The fields of a title that its standard pop-up menu, or that of another title, is made of.
_IN_POPUPS = frozenset(
    {"name", "source_path", "media", "audio_tracks", "subtitle_tracks", "chapters"}
)
#: The settings of the disc that they are made of too. The format is changed by
#: ``operations.set_video_format``, which has them made again itself.
_DISC_IN_POPUPS = frozenset({"disc.disc_type", "disc.normalize_loudness"})

#: The elements of a pop-up menu and its button selected.
_Contents = tuple[list[MenuElement], str | None]


class _PopupsFollow:
    """The pop-up menus that were the standard ones, made again after a command that changes what
    they are made of, and as they were once it is undone (:mod:`bdstyler.core.standard_popup`).
    Each menu stays the same object: the view that shows one goes on showing it.
    """

    def __init__(self, doc: ProjectDocument, standard: Mapping[str, str] | None = None) -> None:
        self._doc = doc
        #: The titles whose menu is the standard one before the change, with its language
        #: (:func:`~bdstyler.core.standard_popup.standard_titles`); so are they after it. ``None``:
        #: not worked out yet, the first :meth:`redo` does.
        self.standard = standard
        #: By title, what its menu had and what it has; ``None``: not worked out yet.
        self._swapped: dict[str, tuple[_Contents, _Contents]] | None = None

    def redo(self, change: Callable[[], None]) -> None:
        if self._swapped is None:
            if self.standard is None:
                self.standard = standard_titles(self._doc.project)
            change()
            self._swapped = {}
            for title_id, new in remade_popups(self._doc.project, self.standard).items():
                old = self._doc.require_title(title_id).popup
                assert old is not None
                # A copy: the model goes on changing in place the elements that it keeps. Through
                # pickle, in half the time of copy.deepcopy: this runs as a name is typed.
                self._swapped[title_id] = (
                    (pickle.loads(pickle.dumps(old.elements)), old.default_button_id),
                    (new.elements, new.default_button_id),
                )
        else:
            change()
        for title_id, (_, (elements, default)) in self._swapped.items():
            self._doc.apply_popup_elements(title_id, elements, default)

    def undo(self, change: Callable[[], None]) -> None:
        assert self._swapped is not None
        change()
        for title_id, ((elements, default), _) in self._swapped.items():
            self._doc.apply_popup_elements(title_id, elements, default)

    def merge(self, later: _PopupsFollow) -> None:
        """Takes in what a later command did to the menus."""
        assert self._swapped is not None and later._swapped is not None
        for title_id, (old, new) in later._swapped.items():
            self._swapped[title_id] = (self._swapped.get(title_id, (old, new))[0], new)


class _NoFollow:
    """A command that leaves the pop-up menus alone: they are not made of what it changes, or a
    macro makes them again once for all its commands (:func:`following_popups`).
    """

    standard: Mapping[str, str] | None = None

    def redo(self, change: Callable[[], None]) -> None:
        change()

    def undo(self, change: Callable[[], None]) -> None:
        change()

    def merge(self, later: _PopupsFollow | _NoFollow) -> None:
        pass


def _follow(
    doc: ProjectDocument, concerned: bool = True, standard: Mapping[str, str] | None = None
) -> _PopupsFollow | _NoFollow:
    """What a command keeps of the pop-up menus; ``concerned``: it changes what they are made
    of.
    """
    if not concerned or doc.popups_deferred:
        return _NoFollow()
    return _PopupsFollow(doc, standard)


class FollowPopupsCommand(QUndoCommand):
    """The last step of a macro that changes what the pop-up menus are made of
    (:func:`following_popups`): it makes the standard ones again, once.
    """

    def __init__(self, popups: _PopupsFollow) -> None:
        super().__init__(tr("Menu pop-up"))
        self._popups = popups

    def redo(self) -> None:
        self._popups.redo(lambda: None)

    def undo(self) -> None:
        self._popups.undo(lambda: None)


@contextmanager
def following_popups(doc: ProjectDocument) -> Iterator[None]:
    """Around the commands of a macro that change several things that pop-up menus are made of (a
    video given to a title, videos added, the format of the disc): they do not make the menus
    again one by one, a last command makes the standard ones again, once. Inside another such
    block, nothing more.
    """
    if doc.popups_deferred:
        yield
        return
    popups = _PopupsFollow(doc, standard_titles(doc.project))  # as before the macro
    doc.popups_deferred = True
    try:
        yield
    finally:
        doc.popups_deferred = False
    doc.undo_stack.push(FollowPopupsCommand(popups))


class _NamesFollow:
    """The texts that show the name of a title: given its new name with it, and their texts of
    before once it is undone (:mod:`bdstyler.core.title_names`).
    """

    def __init__(self, doc: ProjectDocument, title_id: str) -> None:
        self._doc = doc
        self._title_id = title_id
        #: By (menu, element), the field that holds the text and what it held; ``None``: not
        #: worked out yet, the first :meth:`redo` does.
        self._before: dict[tuple[str, str], tuple[str, str]] | None = None

    def redo(self, name: str) -> None:
        if self._before is None:
            self._before = {}
            for menu, element in linked_elements(self._doc.project, self._title_id):
                field = shown_field(element)
                self._before[menu.id, element.id] = (field, getattr(element, field))
        for (menu_id, element_id), (field, _text) in self._before.items():
            self._doc.apply_element_field(menu_id, element_id, field, name)

    def undo(self) -> None:
        assert self._before is not None
        for (menu_id, element_id), (field, text) in self._before.items():
            self._doc.apply_element_field(menu_id, element_id, field, text)

    def merge(self, later: _NamesFollow) -> None:
        """Takes in what a later command did to the texts."""
        assert self._before is not None and later._before is not None
        for key, value in later._before.items():
            self._before.setdefault(key, value)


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
        concerned = (target.kind == "title" and field.split(".")[0] in _IN_POPUPS) or (
            target.kind == "project" and field in _DISC_IN_POPUPS
        )
        self._popups = _follow(doc, concerned, self._standard_before() if concerned else None)
        #: A new name of a title goes to the texts that show it.
        self._names = (
            _NamesFollow(doc, target.title_id)
            if target.kind == "title" and field == "name"
            else None
        )
        #: The title whose name a text shows, let go when another text is given to it.
        self._unlinked: str | None = None
        if target.kind == "element" and field in ("label", "text"):
            element = self._object()
            if field == shown_field(element):
                self._unlinked = getattr(element, "name_title_id", None)

    def _standard_before(self) -> Mapping[str, str] | None:
        """The standard pop-up menus as the change just made to the same field left them: typing
        a name goes on without working them out at each letter. Not for what is written while
        a step is under way (a field left as buttons of one of those menus go): that step is
        changing them.
        """
        stack = self._doc.undo_stack
        if stack.busy:
            return None
        previous = stack.command(stack.index() - 1)
        if (
            self._mergeable
            and isinstance(previous, SetFieldCommand)
            and previous._mergeable
            and previous._target == self._target
            and previous._field == self._field
            and previous._merge_key == self._merge_key
        ):
            return previous._popups.standard
        return None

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

    def has_target(self) -> bool:
        """Whether what it writes in is still there: a field left while a step is undone or
        redone may have been written for what that step removes, and is then dropped.
        """
        try:
            self._object()
        except KeyError:
            return False
        return True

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
        def change() -> None:
            self._write(self._new)
            if self._names is not None:
                self._names.redo(self._new)
            self._link(None)

        self._popups.redo(change)

    def undo(self) -> None:
        def change() -> None:
            if self._names is not None:
                self._names.undo()
            self._write(self._old)
            self._link(self._unlinked)

        self._popups.undo(change)

    def _link(self, title_id: str | None) -> None:
        """Gives back, or takes away, the link of a text typed by hand."""
        if self._unlinked is not None:
            target = self._target
            self._doc.apply_element_field(
                target.menu_id, target.element_id, "name_title_id", title_id
            )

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
        if isinstance(self._popups, _PopupsFollow) and isinstance(other._popups, _PopupsFollow):
            self._popups.merge(other._popups)
        if self._names is not None and other._names is not None:
            self._names.merge(other._names)
        self.setText(other.text())
        if self._unlinked is not None and self._new == self._old:
            # Back to the text of before (Ctrl+Z in the field): the video is followed again,
            # and there is nothing left to undo.
            self._link(self._unlinked)
            self.setObsolete(True)
        return True


class SetPlaceCommand(QUndoCommand):
    """The picture box of a button (``Button.rect``) and the box of its label apart from it
    (``Button.label_rect``), changed as one step.

    With ``mergeable=True``, consecutive changes of one ``kind`` to the same button make one step:
    ``"picture"``, the button, its label following it (:meth:`base`), and ``"label"``, the label
    alone.
    """

    def __init__(
        self,
        doc: ProjectDocument,
        menu_id: str,
        element_id: str,
        rect: Rect,
        label_rect: Rect | None,
        text: str,
        *,
        kind: Literal["picture", "label"] = "picture",
        mergeable: bool = False,
    ) -> None:
        super().__init__(text)
        self._doc = doc
        self._menu_id = menu_id
        self._element_id = element_id
        self._kind = kind
        self._mergeable = mergeable
        button = doc.require_element(menu_id, element_id)
        assert isinstance(button, Button)
        self._old = (button.rect, button.label_rect)
        self._new = (rect, label_rect)

    @staticmethod
    def base(doc: ProjectDocument, menu_id: str, element_id: str) -> tuple[Rect, Rect | None]:
        """The picture box and the label box of a button as they were before the changes that a
        "picture" change would merge with: what the label follows. Followed change by change, a
        number typed digit by digit would lose where the label was.
        """
        stack = doc.undo_stack
        previous = stack.command(stack.index() - 1) if stack.index() > 0 else None
        if (
            not stack.busy
            and stack.index() != stack.cleanIndex()  # Qt merges nothing into a saved step
            and isinstance(previous, SetPlaceCommand)
            and previous._mergeable
            and previous._kind == "picture"
            and (previous._menu_id, previous._element_id) == (menu_id, element_id)
        ):
            return previous._old
        button = doc.require_element(menu_id, element_id)
        assert isinstance(button, Button)
        return button.rect, button.label_rect

    @property
    def changes_nothing(self) -> bool:
        return self._old == self._new

    def has_target(self) -> bool:
        """Whether the button is still there (:meth:`SetFieldCommand.has_target`)."""
        try:
            self._doc.require_element(self._menu_id, self._element_id)
        except KeyError:
            return False
        return True

    def _write(self, rect: Rect, label_rect: Rect | None) -> None:
        self._doc.apply_element_field(self._menu_id, self._element_id, "rect", rect)
        self._doc.apply_element_field(self._menu_id, self._element_id, "label_rect", label_rect)

    def redo(self) -> None:
        self._write(*self._new)

    def undo(self) -> None:
        self._write(*self._old)

    def id(self) -> int:
        return MERGE_ID if self._mergeable else -1

    def mergeWith(self, other: QUndoCommand) -> bool:
        if (
            not isinstance(other, SetPlaceCommand)
            or not (self._mergeable and other._mergeable)
            or (other._menu_id, other._element_id) != (self._menu_id, self._element_id)
            or other._kind != self._kind
        ):
            return False
        self._new = other._new  # the original old values are kept for undo
        self.setText(other.text())
        return True


class ResizeElementsCommand(QUndoCommand):
    """Several elements resized or moved as one block (:mod:`bdstyler.core.group_resize`), as
    one step. ``changes`` gives the new value of each field, by element and dotted path.

    The steps of one editing session (``session``, any object that stands for it) merge into one
    step, which goes away once they are back where the session started.
    """

    def __init__(
        self,
        doc: ProjectDocument,
        menu_id: str,
        changes: Mapping[tuple[str, str], Any],
        text: str,
        *,
        session: object = None,
    ) -> None:
        super().__init__(text)
        self._doc = doc
        self._menu_id = menu_id
        self.session = session
        self._new = {key: copy.deepcopy(value) for key, value in changes.items()}
        self._old = {
            (element_id, path): copy.deepcopy(
                get_by_path(doc.require_element(menu_id, element_id), path)
            )
            for element_id, path in changes
        }

    def has_target(self) -> bool:
        """Whether the elements are still there (:meth:`SetFieldCommand.has_target`)."""
        menu = self._doc.project.find_menu(self._menu_id)
        return menu is not None and all(
            menu.get_element(element_id) is not None for element_id, _ in self._new
        )

    def _write(self, values: Mapping[tuple[str, str], Any]) -> None:
        for (element_id, path), value in values.items():
            self._doc.apply_element_field(self._menu_id, element_id, path, copy.deepcopy(value))

    def redo(self) -> None:
        self._write(self._new)

    def undo(self) -> None:
        self._write(self._old)

    def id(self) -> int:
        return MERGE_ID if self.session is not None else -1

    def mergeWith(self, other: QUndoCommand) -> bool:
        if (
            not isinstance(other, ResizeElementsCommand)
            or self.session is None
            or other.session is not self.session
        ):
            return False
        for key, value in other._new.items():
            self._old.setdefault(key, other._old[key])  # the value before the session
            self._new[key] = value
        self.setText(other.text())
        if self._old == self._new:
            self.setObsolete(True)  # back where the session started: nothing to undo
        return True


class SetElementsFieldCommand(QUndoCommand):
    """Gives one field (dotted path) of several elements of a menu their values, ``values`` by
    element, as one step: what the Style tab of several elements selected writes. ``paths``: the
    path of the elements that keep the field under another one (the outline of the label of a
    button is ``style.text_outline_width``, that of a text ``outline_width``).

    With ``mergeable=True``, consecutive changes of the same field of the same elements merge into
    one step (a number typed, then stepped), which goes away once they are back where they were.
    """

    def __init__(
        self,
        doc: ProjectDocument,
        menu_id: str,
        field: str,
        values: Mapping[str, Any],
        text: str,
        *,
        mergeable: bool = False,
        paths: Mapping[str, str] | None = None,
    ) -> None:
        super().__init__(text)
        self._doc = doc
        self._menu_id = menu_id
        self._field = field
        self._mergeable = mergeable
        self._paths = {element_id: (paths or {}).get(element_id, field) for element_id in values}
        self._new = {element_id: copy.deepcopy(value) for element_id, value in values.items()}
        self._old = {
            element_id: copy.deepcopy(
                get_by_path(doc.require_element(menu_id, element_id), self._paths[element_id])
            )
            for element_id in values
        }

    @property
    def changes_nothing(self) -> bool:
        """Every element already has its value (:meth:`SetFieldCommand.changes_nothing`)."""
        return self._old == self._new

    def has_target(self) -> bool:
        """Whether the elements are still there (:meth:`SetFieldCommand.has_target`)."""
        menu = self._doc.project.find_menu(self._menu_id)
        return menu is not None and all(
            menu.get_element(element_id) is not None for element_id in self._new
        )

    def _write(self, values: Mapping[str, Any]) -> None:
        for element_id, value in values.items():
            element = self._doc.require_element(self._menu_id, element_id)
            path = self._paths[element_id]
            if get_by_path(element, path) != value:  # nothing is said of the others
                self._doc.apply_element_field(self._menu_id, element_id, path, copy.deepcopy(value))

    def redo(self) -> None:
        self._write(self._new)

    def undo(self) -> None:
        self._write(self._old)

    def id(self) -> int:
        return MERGE_ID if self._mergeable else -1

    def mergeWith(self, other: QUndoCommand) -> bool:
        if (
            not isinstance(other, SetElementsFieldCommand)
            or not (self._mergeable and other._mergeable)
            or (other._menu_id, other._field) != (self._menu_id, self._field)
            or other._new.keys() != self._new.keys()
        ):
            return False
        self._new = other._new  # the original old values are kept for undo
        self.setText(other.text())
        if self.changes_nothing:
            self.setObsolete(True)  # back where the steps started: nothing to undo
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
        # the pop-up menus have a button to the main menu once there is one
        self._popups = _follow(doc, not doc.project.menus)

    def redo(self) -> None:
        self._popups.redo(self._insert)

    def _insert(self) -> None:
        self._old_top = self._doc.project.top_menu_id
        self._doc.apply_insert_menu(self._menu, self._index)

    def undo(self) -> None:
        self._popups.undo(self._take_back)

    def _take_back(self) -> None:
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
        # the pop-up menus lose their button to the main menu with the last one
        self._popups = _follow(doc, len(doc.project.menus) == 1)

    def redo(self) -> None:
        self._popups.redo(self._remove)

    def _remove(self) -> None:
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
        self._popups.undo(self._restore)

    def _restore(self) -> None:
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
        self._popups = _follow(doc)

    @property
    def title_id(self) -> str:
        return self._title.id

    def redo(self) -> None:
        self._popups.redo(lambda: self._doc.apply_insert_title(self._title, self._index))

    def undo(self) -> None:
        self._popups.undo(self._take_back)

    def _take_back(self) -> None:
        self._doc.apply_remove_title(self._title.id)


class SetTitlePopupCommand(QUndoCommand):
    """Gives a title a pop-up menu, in place of the one it has, or takes it away (``None``).

    The menus themselves are kept, never copies: the steps before and after this one name their
    elements, and an open canvas holds them.
    """

    def __init__(
        self,
        doc: ProjectDocument,
        title_id: str,
        popup: Menu | None,
        text: str,
        *,
        shown: bool = True,
    ) -> None:
        super().__init__(text)
        self._doc = doc
        self._title_id = title_id
        self._new = popup
        self._old = doc.require_title(title_id).popup
        self._shown = shown  # whether the editor opens it (redone and undone alike)

    def redo(self) -> None:
        self._doc.apply_title_popup(self._title_id, self._new, shown=self._shown)

    def undo(self) -> None:
        self._doc.apply_title_popup(self._title_id, self._old, shown=self._shown)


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
        self._popups = _follow(doc)

    def redo(self) -> None:
        self._popups.redo(self._remove)

    def _remove(self) -> None:
        project = self._doc.project
        titles = project.titles
        self._index = next(i for i, title in enumerate(titles) if title.id == self._title_id)
        # The start moves first: it never names a title that is no longer there.
        self._old_start = _start_elsewhere(
            self._doc, start_after_title_removal(project, self._title_id)
        )
        self._title = self._doc.apply_remove_title(self._title_id)

    def undo(self) -> None:
        self._popups.undo(self._restore)

    def _restore(self) -> None:
        assert self._title is not None
        self._doc.apply_insert_title(self._title, self._index)
        if self._old_start is not None:
            self._doc.apply_project_field("first_play", self._old_start)
