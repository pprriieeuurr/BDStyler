"""Commandes d'annulation / rétablissement.

Toute modification du projet par l'utilisateur passe par une ``QUndoCommand`` poussée sur
``ProjectDocument.undo_stack`` ; c'est ce qui rend l'éditeur annulable à 100 % et fournit
gratuitement l'indicateur « modifié » (``QUndoStack.isClean``).

Les valeurs sont copiées en profondeur à la construction : une commande ne partage jamais
d'objet mutable avec le modèle vivant.
"""

from __future__ import annotations

import copy
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Literal

from PySide6.QtGui import QUndoCommand

from bdstyler.i18n import tr
from bdstyler.models import Menu, MenuElement, Navigation, Title

from .document import ProjectDocument, get_by_path

#: Identifiant de fusion des :class:`SetFieldCommand` « fusionnables » (frappe répétée, flèches).
MERGE_ID = 0x424453


@dataclass(frozen=True, slots=True)
class Target:
    """Désigne l'objet dont un champ est modifié."""

    kind: Literal["element", "menu", "title", "project"]
    menu_id: str = ""
    element_id: str = ""
    title_id: str = ""


class SetFieldCommand(QUndoCommand):
    """Remplace la valeur d'un champ (chemin pointé) d'un élément, menu, titre ou du projet.

    Avec ``mergeable=True``, des modifications consécutives du *même* champ du *même*
    objet fusionnent en une seule étape d'annulation (saisie au clavier, touches fléchées).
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
    ) -> None:
        super().__init__(text)
        self._doc = doc
        self._target = target
        self._field = field
        self._mergeable = mergeable
        self._old = copy.deepcopy(get_by_path(self._object(), field))
        self._new = copy.deepcopy(new_value)

    # -- fabriques -----------------------------------------------------------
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
    ) -> SetFieldCommand:
        return cls(doc, Target("title", title_id=title_id), field, value, text, mergeable=mergeable)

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
        ):
            return False
        self._new = other._new  # l'ancienne valeur d'origine est conservée pour l'annulation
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
        # Mémorise la position réelle : un redo après undo réinsère exactement au même endroit.
        self._index = self._doc.require_menu(self._menu_id).index_of(self._element.id)

    def undo(self) -> None:
        self._doc.apply_remove_element(self._menu_id, self._element.id)


class RemoveElementsCommand(QUndoCommand):
    """Supprime des éléments et nettoie ce qui les référençait.

    Les voisins de navigation pointant vers un bouton supprimé sont effacés et le bouton
    par défaut est réinitialisé ; ``undo`` restaure tout à l'identique.
    """

    def __init__(self, doc: ProjectDocument, menu_id: str, element_ids: Sequence[str]) -> None:
        count = len(element_ids)
        super().__init__(
            tr("Supprimer") if count == 1 else tr("Supprimer {count} éléments").format(count=count)
        )
        self._doc = doc
        self._menu_id = menu_id
        wanted = set(element_ids)
        menu = doc.require_menu(menu_id)
        self._ids = [element.id for element in menu.elements if element.id in wanted]
        self._removed: list[tuple[int, MenuElement]] = []  # par index croissant
        self._nav_backup: list[tuple[str, Navigation]] = []
        self._old_default: str | None = None

    def redo(self) -> None:
        doc, menu_id = self._doc, self._menu_id
        menu = doc.require_menu(menu_id)
        self._old_default = menu.default_button_id
        removed = []
        for element_id in reversed(self._ids):  # de la fin au début : les index restent valables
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
        for index, element in self._removed:  # ordre croissant : chaque index est à nouveau valide
            doc.apply_insert_element(menu_id, element, index)
        for button_id, navigation in self._nav_backup:
            doc.apply_element_field(menu_id, button_id, "navigation", copy.deepcopy(navigation))
        if doc.require_menu(menu_id).default_button_id != self._old_default:
            doc.apply_menu_field(menu_id, "default_button_id", self._old_default)


class ReorderElementsCommand(QUndoCommand):
    """Change l'ordre d'empilement (premier plan / arrière-plan)."""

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


class RemoveMenuCommand(QUndoCommand):
    def __init__(self, doc: ProjectDocument, menu_id: str) -> None:
        super().__init__(tr("Supprimer le menu"))
        self._doc = doc
        self._menu_id = menu_id
        self._menu: Menu | None = None
        self._index = 0
        self._old_top: str | None = None

    def redo(self) -> None:
        project = self._doc.project
        self._index = next(i for i, menu in enumerate(project.menus) if menu.id == self._menu_id)
        self._old_top = project.top_menu_id
        self._menu = self._doc.apply_remove_menu(self._menu_id)
        if project.top_menu_id == self._menu_id:
            replacement = project.menus[0].id if project.menus else None
            self._doc.apply_project_field("top_menu_id", replacement)

    def undo(self) -> None:
        assert self._menu is not None
        self._doc.apply_insert_menu(self._menu, self._index)
        self._doc.apply_project_field("top_menu_id", self._old_top)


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


class RemoveTitleCommand(QUndoCommand):
    def __init__(self, doc: ProjectDocument, title_id: str) -> None:
        super().__init__(tr("Supprimer le titre"))
        self._doc = doc
        self._title_id = title_id
        self._title: Title | None = None
        self._index = 0

    def redo(self) -> None:
        titles = self._doc.project.titles
        self._index = next(i for i, title in enumerate(titles) if title.id == self._title_id)
        self._title = self._doc.apply_remove_title(self._title_id)

    def undo(self) -> None:
        assert self._title is not None
        self._doc.apply_insert_title(self._title, self._index)
