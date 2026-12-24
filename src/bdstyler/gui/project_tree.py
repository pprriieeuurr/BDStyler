"""Project tree: list of titles and menus (double click = open, right click = manage).

Each title shows the state of its analysis: ✓ compliant (could be kept as is), ↻ to convert,
✗ unusable (no video), ? not analyzed, ○ free slot (no video yet, see
:mod:`bdstyler.core.slots`), ⚠ forced copy (the video goes onto the disc whatever the checks of
a copy say of it) and ✗ again when the disc cannot take that copy; the tooltip gives the report.
A double click on a free slot asks for its video. The title that starts the disc says so, and so
does a menu other than the main one when the disc starts on it.
"""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import QPoint, QSignalBlocker, Qt, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QMenu, QTreeWidget, QTreeWidgetItem, QWidget

from bdstyler.core.disc_start import menu_starts_disc, starts_disc
from bdstyler.core.media_import import describe_title, title_status
from bdstyler.core.slots import empty_slots, is_slot
from bdstyler.i18n import tr, trn

from .descriptions import start_mark
from .document import ProjectDocument
from .qt_utils import plain_tooltip

_ROLE = Qt.ItemDataRole.UserRole


class ProjectTree(QTreeWidget):
    """Reflects the project; changes nothing itself: it emits requests that the window handles."""

    menuActivated = Signal(str)  # double click on a menu
    addMenuRequested = Signal()
    addTitleRequested = Signal()
    renameRequested = Signal(str, str)  # "menu" | "title", identifier
    deleteRequested = Signal(str, str)
    setMainMenuRequested = Signal(str)
    analyzeRequested = Signal(str)  # title identifier: run ffprobe again
    reportRequested = Signal(str)  # title identifier: show the analysis report
    chooseVideoRequested = Signal(str)  # title identifier: choose (or replace) its video
    startRequested = Signal(str, bool)  # title identifier, whether the disc starts with it
    removeSlotsRequested = Signal()  # remove the titles without a video and their buttons
    titleSelected = Signal(str)  # a title becomes the current item (click, arrows)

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
        # Rebuilt at each change: the current row is kept, without emitting a signal again.
        blocker = QSignalBlocker(self)
        try:
            current = self._kind_and_id(self.currentItem())
            scrolled = self.verticalScrollBar().value()
            closed = [self._kind_and_id(root) for root in self._roots() if not root.isExpanded()]
            self._fill()
            if current != ("", ""):
                self._select(current)
            # A heading that had been closed stays closed: the place kept below counts its rows out.
            for root in self._roots():
                if self._kind_and_id(root) in closed:
                    root.setExpanded(False)
        finally:
            blocker.unblock()
        # The tree shows what it showed, not its current item, which was scrolled to just above.
        # The scroll bar knows its range once the items are laid out.
        self.doItemsLayout()
        self.verticalScrollBar().setValue(scrolled)

    def _roots(self) -> list[QTreeWidgetItem]:
        """The headings of the tree, Titles and Menus."""
        roots = (self.topLevelItem(row) for row in range(self.topLevelItemCount()))
        return [root for root in roots if root is not None]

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
        """Makes the title current in the tree (and emits ``titleSelected``)."""
        self._select(("title", title_id))

    def _fill(self) -> None:
        self.clear()
        doc = self._doc
        if doc is None:
            return
        project = doc.project
        disc = project.disc
        bold = QFont()
        bold.setBold(True)
        italic = QFont()
        italic.setItalic(True)

        heading = tr("Titres ({count})").format(count=len(project.titles))
        free = len(empty_slots(project))
        if free:
            heading += " — " + trn(
                "{count} emplacement libre", "{count} emplacements libres", free
            ).format(count=free)
        titles_root = QTreeWidgetItem([heading])
        titles_root.setData(0, _ROLE, ("titles", ""))
        titles_root.setFont(0, bold)
        for title in project.titles:
            starts = starts_disc(project, title.id)
            chapters = len(title.chapters)
            suffix = (
                "  —  "
                + trn("{count} chapitre", "{count} chapitres", chapters).format(count=chapters)
                if chapters
                else ""
            )
            if starts:
                suffix = "  —  " + start_mark() + suffix
            symbol, status = title_status(title, disc.frame_rate, disc.video_format)
            child = QTreeWidgetItem([f"{symbol} {title.name}{suffix}"])
            child.setData(0, _ROLE, ("title", title.id))
            report = describe_title(
                title, disc.frame_rate, disc.video_format, disc.normalize_loudness
            )
            heading = f"{title.name} — {status}" + (" — " + start_mark() if starts else "")
            child.setToolTip(0, plain_tooltip(heading, *report))
            if is_slot(title):
                child.setFont(0, italic)
            titles_root.addChild(child)

        menus_root = QTreeWidgetItem([tr("Menus ({count})").format(count=len(project.menus))])
        menus_root.setData(0, _ROLE, ("menus", ""))
        menus_root.setFont(0, bold)
        main = project.main_menu()
        for menu in project.menus:
            is_main = main is not None and menu.id == main.id
            starts = menu_starts_disc(project, menu.id)
            label = f"★ {menu.name}" if is_main else menu.name
            child = QTreeWidgetItem([label + "  —  " + start_mark() if starts else label])
            child.setData(0, _ROLE, ("menu", menu.id))
            child.setToolTip(
                0,
                f"{menu.resolution.value} — "
                + trn("{count} bouton", "{count} boutons", len(menu.buttons())).format(
                    count=len(menu.buttons())
                )
                + (" — " + tr("menu principal") if is_main else "")
                + (" — " + start_mark() if starts else ""),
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

    def _is_slot(self, title_id: str) -> bool:
        return _slot(self._doc, title_id)

    def _on_double_click(self, item: QTreeWidgetItem, _column: int) -> None:
        kind, identifier = self._kind_and_id(item)
        if kind == "menu":
            self.menuActivated.emit(identifier)
        elif kind == "title" and self._is_slot(identifier):
            self.chooseVideoRequested.emit(identifier)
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
        fill_context_menu(menu, self, self._doc, kind, identifier)
        menu.exec(self.viewport().mapToGlobal(position))


def _slot(doc: ProjectDocument | None, title_id: str) -> bool:
    title = doc.project.get_title(title_id) if doc is not None else None
    return title is not None and is_slot(title)


def fill_context_menu(
    menu: QMenu, view: Any, doc: ProjectDocument | None, kind: str, identifier: str
) -> None:
    """The entries of a right click in a view of the project: ``kind`` "menu" or "title" (the
    item ``identifier``), "menus" or "titles" (a heading), or "" (beside them). ``view`` emits
    the requests, with the signals of :class:`ProjectTree`.
    """
    if kind == "menu":
        menu.addAction(tr("Ouvrir"), lambda: view.menuActivated.emit(identifier))
        menu.addAction(tr("Renommer…"), lambda: view.renameRequested.emit("menu", identifier))
        menu.addAction(
            tr("Définir comme menu principal"),
            lambda: view.setMainMenuRequested.emit(identifier),
        )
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
        start = menu.addAction(tr("Lire au démarrage du disque"))
        start.setCheckable(True)
        start.setChecked(doc is not None and starts_disc(doc.project, identifier))
        start.triggered.connect(lambda on: view.startRequested.emit(identifier, on))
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
    else:
        menu.addAction(tr("Ajouter un menu"), view.addMenuRequested.emit)
        menu.addAction(tr("Ajouter des vidéos…"), view.addTitleRequested.emit)
