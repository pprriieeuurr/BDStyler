"""The context menu of the menus and the titles of the project, in the lists of the side panel."""

from __future__ import annotations

from typing import Any

from PySide6.QtWidgets import QMenu

from bdstyler.core.disc_start import starts_disc
from bdstyler.core.slots import empty_slots, is_slot
from bdstyler.i18n import tr

from ..chapter_menu_entry import chapter_menu_entry
from ..document import ProjectDocument

__all__ = ["fill_context_menu"]


def fill_context_menu(
    menu: QMenu, view: Any, doc: ProjectDocument | None, kind: str, identifier: str
) -> None:
    """The entries of a right click in a view of the project: ``kind`` "menu" or "title" (the
    item ``identifier``), "menus" or "titles" (a heading or the room beside the items), or ""
    (beside everything). ``view`` emits the requests, with the signals of
    :class:`~bdstyler.gui.shell.sidebar.Sidebar`.
    """
    if kind == "menu":
        menu.addAction(tr("Ouvrir"), lambda: view.menuActivated.emit(identifier))
        menu.addAction(tr("Renommer…"), lambda: view.renameRequested.emit("menu", identifier))
        menu.addAction(tr("Dupliquer"), lambda: view.duplicateRequested.emit(identifier))
        menu.addAction(
            tr("Définir comme menu principal"),
            lambda: view.setMainMenuRequested.emit(identifier),
        )
        menu.addSeparator()
        ids = [other.id for other in doc.project.menus] if doc is not None else []
        place = ids.index(identifier) if identifier in ids else -1
        up = menu.addAction(tr("Monter"), lambda: view.moveRequested.emit(identifier, -1))
        up.setEnabled(place > 0)
        down = menu.addAction(tr("Descendre"), lambda: view.moveRequested.emit(identifier, 1))
        down.setEnabled(0 <= place < len(ids) - 1)
        menu.addSeparator()
        menu.addAction(tr("Supprimer"), lambda: view.deleteRequested.emit("menu", identifier))
    elif kind == "title":
        slot = _slot(doc, identifier)
        menu.addAction(
            tr("Choisir la vidéo…") if slot else tr("Remplacer la vidéo…"),
            lambda: view.chooseVideoRequested.emit(identifier),
        )
        menu.addSeparator()
        report = menu.addAction(
            tr("Rapport d'analyse…"), lambda: view.reportRequested.emit(identifier)
        )
        analyze = menu.addAction(
            tr("Analyser à nouveau"), lambda: view.analyzeRequested.emit(identifier)
        )
        for action in (report, analyze):
            action.setEnabled(not slot)
        menu.addSeparator()
        _add_chapter_menu(menu, view, doc, identifier)
        menu.addSeparator()
        start = menu.addAction(tr("Lire au démarrage du disque"))
        start.setCheckable(True)
        start.setChecked(doc is not None and starts_disc(doc.project, identifier))
        start.triggered.connect(lambda on: view.startRequested.emit(identifier, on))
        popup = _has_popup(doc, identifier)
        menu.addAction(
            tr("Modifier le menu pop-up") if popup else tr("Créer le menu pop-up"),
            lambda: view.popupRequested.emit(identifier),
        )
        if popup:
            menu.addAction(
                tr("Retirer le menu pop-up"),
                lambda: view.popupRemovalRequested.emit(identifier),
            )
        menu.addSeparator()
        menu.addAction(tr("Renommer…"), lambda: view.renameRequested.emit("title", identifier))
        menu.addAction(tr("Supprimer"), lambda: view.deleteRequested.emit("title", identifier))
    elif kind == "menus":
        menu.addAction(tr("Ajouter un menu"), view.addMenuRequested.emit)
    elif kind == "titles":
        menu.addAction(tr("Ajouter des vidéos…"), view.addTitleRequested.emit)
        remove = menu.addAction(
            tr("Retirer les emplacements vides"), view.removeSlotsRequested.emit
        )
        remove.setEnabled(doc is not None and bool(empty_slots(doc.project)))
        name = menu.addAction(
            tr("Nommer les vidéos d'après une liste…"), view.nameVideosRequested.emit
        )
        name.setEnabled(doc is not None and bool(doc.project.titles))
    else:
        menu.addAction(tr("Ajouter un menu"), view.addMenuRequested.emit)
        menu.addAction(tr("Ajouter des vidéos…"), view.addTitleRequested.emit)


def _slot(doc: ProjectDocument | None, title_id: str) -> bool:
    """Whether the title ``title_id`` is a free slot, still without its video."""
    title = doc.project.get_title(title_id) if doc is not None else None
    return title is not None and is_slot(title)


def _has_popup(doc: ProjectDocument | None, title_id: str) -> bool:
    """Whether the title ``title_id`` has a pop-up menu."""
    title = doc.project.get_title(title_id) if doc is not None else None
    return title is not None and title.popup is not None


def _add_chapter_menu(menu: QMenu, view: Any, doc: ProjectDocument | None, title_id: str) -> None:
    """The entry that generates the chapter menu of the title, or updates it; it says in its
    status tip why it cannot be used when it cannot.
    """
    entry = chapter_menu_entry(doc.project, title_id) if doc is not None else None
    action = menu.addAction(
        entry.text if entry is not None else tr("Générer le menu de chapitres…"),
        lambda: view.chapterMenuRequested.emit(title_id),
    )
    action.setEnabled(entry is not None and entry.enabled)
    if entry is not None:
        action.setStatusTip(entry.tip)
