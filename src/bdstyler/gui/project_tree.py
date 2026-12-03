"""Arbre du projet : liste des titres et des menus (double-clic = ouvrir, clic droit = gérer).

Chaque titre affiche l'état de son analyse : ✓ conforme (pourrait être repris tel quel),
↻ à convertir, ✗ inutilisable (pas de vidéo), ? non analysé ; l'info-bulle donne le rapport.
"""

from __future__ import annotations

from PySide6.QtCore import QPoint, QSignalBlocker, Qt, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QMenu, QTreeWidget, QTreeWidgetItem, QWidget

from bdstyler.core.media_import import describe_title, title_status
from bdstyler.i18n import tr, trn

from .document import ProjectDocument

_ROLE = Qt.ItemDataRole.UserRole


class ProjectTree(QTreeWidget):
    """Reflet du projet ; ne modifie rien lui-même : il émet des demandes que la fenêtre traite."""

    menuActivated = Signal(str)  # double-clic sur un menu
    addMenuRequested = Signal()
    addTitleRequested = Signal()
    renameRequested = Signal(str, str)  # "menu" | "title", identifiant
    deleteRequested = Signal(str, str)
    setMainMenuRequested = Signal(str)
    analyzeRequested = Signal(str)  # identifiant de titre : relancer ffprobe
    reportRequested = Signal(str)  # identifiant de titre : afficher le rapport d'analyse
    titleSelected = Signal(str)  # un titre devient l'élément courant (clic, flèches)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._doc: ProjectDocument | None = None
        self.setHeaderHidden(True)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self._show_context_menu)
        self.itemDoubleClicked.connect(self._on_double_click)
        self.currentItemChanged.connect(self._on_current_changed)

    def set_document(self, doc: ProjectDocument | None) -> None:
        self._doc = doc
        if doc is not None:
            for signal in (
                doc.menuAdded,
                doc.menuRemoved,
                doc.menuChanged,
                doc.titleAdded,
                doc.titleRemoved,
                doc.titleChanged,
            ):
                signal.connect(self._rebuild)
            doc.projectChanged.connect(self._rebuild)
        self._rebuild()

    def _rebuild(self, *_args: object) -> None:
        # Reconstruit à chaque changement : on garde la ligne courante, sans réémettre de signal.
        blocker = QSignalBlocker(self)
        try:
            current = self._kind_and_id(self.currentItem())
            self._fill()
            if current != ("", ""):
                self._select(current)
        finally:
            blocker.unblock()

    def _select(self, wanted: tuple[str, str]) -> None:
        for top in range(self.topLevelItemCount()):
            root = self.topLevelItem(top)
            if root is None:
                continue
            for row in range(root.childCount()):
                child = root.child(row)
                if child is not None and self._kind_and_id(child) == wanted:
                    self.setCurrentItem(child)
                    return

    def select_title(self, title_id: str) -> None:
        """Rend le titre courant dans l'arbre (et émet ``titleSelected``)."""
        self._select(("title", title_id))

    def _fill(self) -> None:
        self.clear()
        doc = self._doc
        if doc is None:
            return
        project = doc.project
        bold = QFont()
        bold.setBold(True)

        titles_root = QTreeWidgetItem([tr("Titres ({count})").format(count=len(project.titles))])
        titles_root.setData(0, _ROLE, ("titles", ""))
        titles_root.setFont(0, bold)
        for title in project.titles:
            chapters = len(title.chapters)
            suffix = (
                "  —  "
                + trn("{count} chapitre", "{count} chapitres", chapters).format(count=chapters)
                if chapters
                else ""
            )
            symbol, status = title_status(title)
            child = QTreeWidgetItem([f"{symbol} {title.name}{suffix}"])
            child.setData(0, _ROLE, ("title", title.id))
            child.setToolTip(0, "\n".join([f"{title.name} — {status}", *describe_title(title)]))
            titles_root.addChild(child)

        menus_root = QTreeWidgetItem([tr("Menus ({count})").format(count=len(project.menus))])
        menus_root.setData(0, _ROLE, ("menus", ""))
        menus_root.setFont(0, bold)
        main = project.main_menu()
        for menu in project.menus:
            is_main = main is not None and menu.id == main.id
            child = QTreeWidgetItem([f"★ {menu.name}" if is_main else menu.name])
            child.setData(0, _ROLE, ("menu", menu.id))
            child.setToolTip(
                0,
                f"{menu.resolution.value} — "
                + trn("{count} bouton", "{count} boutons", len(menu.buttons())).format(
                    count=len(menu.buttons())
                )
                + (" — " + tr("menu principal") if is_main else ""),
            )
            menus_root.addChild(child)

        self.addTopLevelItem(titles_root)
        self.addTopLevelItem(menus_root)
        self.expandAll()

    @staticmethod
    def _kind_and_id(item: QTreeWidgetItem | None) -> tuple[str, str]:
        if item is None:
            return "", ""
        data = item.data(0, _ROLE)
        return (data[0], data[1]) if data else ("", "")

    def _on_double_click(self, item: QTreeWidgetItem, _column: int) -> None:
        kind, identifier = self._kind_and_id(item)
        if kind == "menu":
            self.menuActivated.emit(identifier)
        elif kind == "title":
            self.titleSelected.emit(identifier)

    def _on_current_changed(
        self, current: QTreeWidgetItem | None, _previous: QTreeWidgetItem | None
    ) -> None:
        kind, identifier = self._kind_and_id(current)
        if kind == "title":
            self.titleSelected.emit(identifier)

    def _show_context_menu(self, position: QPoint) -> None:
        kind, identifier = self._kind_and_id(self.itemAt(position))
        menu = QMenu(self)
        if kind == "menu":
            menu.addAction(tr("Ouvrir"), lambda: self.menuActivated.emit(identifier))
            menu.addAction(tr("Renommer…"), lambda: self.renameRequested.emit("menu", identifier))
            menu.addAction(
                tr("Définir comme menu principal"),
                lambda: self.setMainMenuRequested.emit(identifier),
            )
            menu.addSeparator()
            menu.addAction(tr("Supprimer"), lambda: self.deleteRequested.emit("menu", identifier))
        elif kind == "title":
            menu.addAction(tr("Rapport d'analyse…"), lambda: self.reportRequested.emit(identifier))
            menu.addAction(tr("Analyser à nouveau"), lambda: self.analyzeRequested.emit(identifier))
            menu.addSeparator()
            menu.addAction(tr("Renommer…"), lambda: self.renameRequested.emit("title", identifier))
            menu.addAction(tr("Supprimer"), lambda: self.deleteRequested.emit("title", identifier))
        elif kind == "menus":
            menu.addAction(tr("Ajouter un menu"), self.addMenuRequested.emit)
        elif kind == "titles":
            menu.addAction(tr("Ajouter un titre…"), self.addTitleRequested.emit)
        else:
            menu.addAction(tr("Ajouter un menu"), self.addMenuRequested.emit)
            menu.addAction(tr("Ajouter un titre…"), self.addTitleRequested.emit)
        menu.exec(self.viewport().mapToGlobal(position))
