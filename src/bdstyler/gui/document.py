"""Document ouvert dans l'éditeur : projet + pile d'annulation + signaux de changement.

Séparation des responsabilités :

* le **modèle** (:mod:`bdstyler.models`) ne connaît pas Qt ;
* le **document** (ici) est le seul à muter le modèle, et émet un signal à chaque mutation ;
* les **commandes** (:mod:`bdstyler.gui.commands`) appellent les méthodes ``apply_*`` du
  document dans ``redo``/``undo`` et sont les *seules* à le faire ;
* les **vues** (scène, panneaux) se contentent d'écouter les signaux.

Les méthodes ``apply_*`` n'enregistrent rien dans la pile d'annulation : utilisez les
commandes ou :mod:`bdstyler.gui.operations`.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QUndoStack
from shiboken6 import isValid

from bdstyler.i18n import tr
from bdstyler.models import Menu, MenuElement, Project, Title


def get_by_path(obj: Any, path: str) -> Any:
    """Lit un attribut par chemin pointé (``"style.normal.fill"``)."""
    for part in path.split("."):
        obj = getattr(obj, part)
    return obj


def set_by_path(obj: Any, path: str, value: Any) -> None:
    """Écrit un attribut par chemin pointé ; les objets intermédiaires doivent être mutables."""
    *parents, last = path.split(".")
    for part in parents:
        obj = getattr(obj, part)
    setattr(obj, last, value)


class ProjectDocument(QObject):
    """Un projet en cours d'édition."""

    # Structure
    menuAdded = Signal(str)  # menu_id
    menuRemoved = Signal(str)
    menuChanged = Signal(str)  # nom, résolution, fond, bouton par défaut, ordre d'empilement
    titleAdded = Signal(str)  # title_id
    titleRemoved = Signal(str)
    titleChanged = Signal(str)
    projectChanged = Signal()  # nom, réglages du disque, menu principal, lancement
    # Éléments d'un menu
    elementAdded = Signal(str, str)  # menu_id, element_id
    elementRemoved = Signal(str, str)
    elementChanged = Signal(str, str)
    # Fichier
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
        self.undo_stack = QUndoStack(self)
        self.undo_stack.setUndoLimit(500)
        self.undo_stack.cleanChanged.connect(self._on_clean_changed)

    # -- fichier -------------------------------------------------------------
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
        """À appeler après un enregistrement réussi."""
        self.undo_stack.setClean()

    def mark_modified(self) -> None:
        """Le projet diffère de son fichier sans commande annulable (fichiers retrouvés…)."""
        self.undo_stack.resetClean()

    def display_name(self) -> str:
        return self._path.name if self._path is not None else self.project.name

    def _on_clean_changed(self, clean: bool) -> None:
        # QUndoStack émet cleanChanged aussi pendant sa destruction, quand ce document est déjà
        # à moitié détruit : on n'émet alors plus rien.
        if isValid(self):
            self.modifiedChanged.emit(not clean)

    @contextmanager
    def macro(self, text: str) -> Iterator[None]:
        """Regroupe plusieurs commandes en une seule étape d'annulation.

        Le bloc doit pousser au moins une commande (sinon une étape vide serait créée).
        """
        self.undo_stack.beginMacro(text)
        try:
            yield
        finally:
            self.undo_stack.endMacro()

    # -- accès sûrs ----------------------------------------------------------
    def require_menu(self, menu_id: str) -> Menu:
        menu = self.project.get_menu(menu_id)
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

    # -- mutations : projet --------------------------------------------------
    def apply_project_field(self, path: str, value: Any) -> None:
        set_by_path(self.project, path, value)
        self.projectChanged.emit()

    # -- mutations : menus ---------------------------------------------------
    def apply_insert_menu(self, menu: Menu, index: int | None = None) -> None:
        self.project.add_menu(menu, index)
        self.menuAdded.emit(menu.id)
        self.projectChanged.emit()  # le premier menu ajouté devient le menu principal

    def apply_remove_menu(self, menu_id: str) -> Menu:
        menu = self.project.remove_menu(menu_id)
        self.menuRemoved.emit(menu_id)
        return menu

    def apply_menu_field(self, menu_id: str, path: str, value: Any) -> None:
        set_by_path(self.require_menu(menu_id), path, value)
        self.menuChanged.emit(menu_id)

    def apply_set_order(self, menu_id: str, order: list[str]) -> None:
        """Impose l'ordre d'empilement (liste d'identifiants, du fond vers le premier plan)."""
        menu = self.require_menu(menu_id)
        by_id = {element.id: element for element in menu.elements}
        if set(order) != set(by_id) or len(order) != len(by_id):
            raise ValueError(tr("L'ordre demandé ne correspond pas aux éléments du menu"))
        menu.elements[:] = [by_id[element_id] for element_id in order]
        self.menuChanged.emit(menu_id)

    # -- mutations : éléments ------------------------------------------------
    def apply_insert_element(
        self, menu_id: str, element: MenuElement, index: int | None = None
    ) -> None:
        menu = self.require_menu(menu_id)
        menu.elements.insert(len(menu.elements) if index is None else index, element)
        self.elementAdded.emit(menu_id, element.id)

    def apply_remove_element(self, menu_id: str, element_id: str) -> tuple[MenuElement, int]:
        menu = self.require_menu(menu_id)
        index = menu.index_of(element_id)
        element = menu.elements.pop(index)
        self.elementRemoved.emit(menu_id, element_id)
        return element, index

    def apply_element_field(self, menu_id: str, element_id: str, path: str, value: Any) -> None:
        set_by_path(self.require_element(menu_id, element_id), path, value)
        self.elementChanged.emit(menu_id, element_id)

    # -- mutations : titres --------------------------------------------------
    def apply_insert_title(self, title: Title, index: int | None = None) -> None:
        self.project.add_title(title, index)
        self.titleAdded.emit(title.id)

    def apply_remove_title(self, title_id: str) -> Title:
        title = self.project.remove_title(title_id)
        self.titleRemoved.emit(title_id)
        return title

    def apply_title_field(self, title_id: str, path: str, value: Any) -> None:
        set_by_path(self.require_title(title_id), path, value)
        self.titleChanged.emit(title_id)
