"""What the window does with the chapter menu of a title (since 2.2.0): asks how it is made,
generates it, updates it, and decides which of the menus that an undo or a redo brings back get
a tab.

:class:`ChapterMenuActions` is a mixin of :class:`~bdstyler.gui.main_window.MainWindow`, like
:class:`~bdstyler.gui.template_files.TemplateFiles`. The button of the Title panel, the right click
on a title and the command of the window all end in :meth:`ChapterMenuActions.request_chapter_menu`.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, cast

from PySide6.QtWidgets import QDialog, QWidget

from bdstyler.core.chapter_menus import ChapterMenuError, ChapterMenuOptions
from bdstyler.i18n import join_list, tr, trn
from bdstyler.models import Project, Title, pages_of

from .chapter_menu_dialog import ChapterMenuDialog
from .chapter_menu_entry import chapter_menu_entry
from .chapter_menu_ops import ChapterMenuReport, generate_chapter_menu, update_chapter_menu

if TYPE_CHECKING:
    from PySide6.QtWidgets import QStatusBar

    from .document import ProjectDocument
    from .main_window import MainWindow
    from .menu_editor.view import MenuView

__all__ = ["ChapterMenuActions"]


class ChapterMenuActions:
    """Mixin: the chapter menu of a title, in the window."""

    if TYPE_CHECKING:  # provided by the window
        #: How the chapter menu is made: the choices of the user, or ``None`` (they gave up).
        ask_chapter_menu: Callable[[Project, Title], ChapterMenuOptions | None]
        report_error: Callable[[str, str], None]
        _doc: ProjectDocument | None

        def statusBar(self) -> QStatusBar: ...
        def _dialog_parent(self) -> QWidget | None: ...
        def _selected_title(self) -> Title | None: ...
        def _with_undo_advice(self, message: str) -> str: ...
        def open_menu(self, menu_id: str) -> MenuView | None: ...

    # ------------------------------------------------------------------ the request
    def request_chapter_menu(self, title_id: str) -> None:
        """Generates the chapter menu of the title, asking how, or updates the one that it has,
        without asking: what the three entry points do.
        """
        doc = self._doc
        entry = chapter_menu_entry(doc.project, title_id) if doc is not None else None
        if doc is None or entry is None:
            return
        try:
            if entry.reason is not None:
                raise ChapterMenuError(entry.reason)
            if entry.updating:
                self._update_chapter_menu(doc, title_id)
            else:
                self._generate_chapter_menu(doc, title_id)
        except ChapterMenuError as exc:
            self.report_error(tr("Menu de chapitres"), str(exc))

    def _chapter_menu_of_selected_title(self) -> None:
        """The command of the window: for the title that the Title panel shows."""
        if (title := self._selected_title()) is not None:
            self.request_chapter_menu(title.id)

    def _generate_chapter_menu(self, doc: ProjectDocument, title_id: str) -> None:
        title = doc.project.get_title(title_id)
        assert title is not None
        options = self.ask_chapter_menu(doc.project, title)
        if options is None:
            return
        pages = generate_chapter_menu(doc, title_id, options)
        if options.standalone:
            self._announce_disc_menu(doc, len(pages))
            return
        first = doc.project.get_menu(pages[0])  # shown: the only page that gets a tab
        assert first is not None
        # What the user has to do is the part that must be read: the status bar leaves a message
        # about half of its width (the rest is its permanent widgets), and what does not fit is
        # cut at the end. So the sentence is short, the page to aim at is named before its end,
        # and the advice to undo, which comes after, is what goes first. The dialog said already
        # that nothing leads to the pages.
        message = trn(
            "Menu de chapitres créé : {count} page. Placez un bouton « Aller à un menu » vers "
            "« {name} »",
            "Menu de chapitres créé : {count} pages. Placez un bouton « Aller à un menu » vers "
            "« {name} »",
            len(pages),
        ).format(count=len(pages), name=first.name)
        self.statusBar().showMessage(self._with_undo_advice(message), 20000)

    def _announce_disc_menu(self, doc: ProjectDocument, count: int) -> None:
        """What was made when the pages are the disc's menu: nothing is left to do, and the main
        menu is the first page of the series, which may be that of another title.
        """
        main = doc.project.main_menu()
        assert main is not None
        message = trn(
            "Menu de chapitres créé : {count} page. Menu principal du disque : « {name} »",
            "Menu de chapitres créé : {count} pages. Menu principal du disque : « {name} »",
            count,
        ).format(count=count, name=main.name)
        self.statusBar().showMessage(self._with_undo_advice(message), 20000)

    def _update_chapter_menu(self, doc: ProjectDocument, title_id: str) -> None:
        report = update_chapter_menu(doc, title_id)
        if not report.changed:
            self.statusBar().showMessage(tr("Le menu de chapitres est déjà à jour"), 5000)
            return
        message = tr("Menu de chapitres mis à jour : {changes}").format(
            changes=join_list(_changes(report))
        )
        self.statusBar().showMessage(self._with_undo_advice(message), 10000)

    # ------------------------------------------------------------------ the dialog
    def _ask_chapter_menu_box(self, project: Project, title: Title) -> ChapterMenuOptions | None:
        dialog = ChapterMenuDialog(project, title, self._dialog_parent())
        options = dialog.options() if dialog.exec() == QDialog.DialogCode.Accepted else None
        dialog.deleteLater()
        return options

    # ------------------------------------------------------------------ the tabs
    def _on_menu_added(self, menu_id: str) -> None:
        """Opens the tab of a menu that came: not one of those that a chapter menu adds after its
        first page. A chapter menu can have dozens of pages, each costs an editor and a drawing,
        and what it makes is read in the panel on the left; the first page shows where it is.
        """
        doc = self._doc
        menu = doc.project.get_menu(menu_id) if doc is not None else None
        if doc is not None and menu is not None and menu.chapter_pages is not None:
            pages = pages_of(doc.project, menu.chapter_pages.title_id)
            if pages and pages[0].id != menu_id:
                return
        self.open_menu(menu_id)

    def _on_menu_edited(self, menu_id: str, *_args: object) -> None:
        """An element or a setting of a menu changed: the entries of the chapter menu say again
        whether its pages are up to date, if that menu is one of them.
        """
        doc = self._doc
        menu = doc.project.get_menu(menu_id) if doc is not None else None
        if menu is not None and menu.chapter_pages is not None:
            title = self._selected_title()
            self._update_chapter_menu_action(title.id if title is not None else None)
            cast("MainWindow", self)._title_panel.on_menu_edited(menu_id)

    def _update_chapter_menu_action(self, title_id: str | None) -> None:
        """Gives the command of the window the text, the state and the tip that the title shown
        asks for (the same as its button and its entry in the right click).
        """
        doc = self._doc
        entry = chapter_menu_entry(doc.project, title_id) if doc and title_id else None
        action = cast("MainWindow", self).act_title_chapter_menu
        action.setText(entry.text if entry is not None else tr("Générer le menu de chapitres…"))
        action.setEnabled(entry is not None and entry.enabled)
        action.setStatusTip(entry.tip if entry is not None else "")


def _changes(report: ChapterMenuReport) -> list[str]:
    """What an update did, in words."""
    parts = []
    if count := report.pages_added:
        text = trn("{count} page ajoutée", "{count} pages ajoutées", count)
        parts.append(text.format(count=count))
    if count := report.pages_removed:
        text = trn("{count} page retirée", "{count} pages retirées", count)
        parts.append(text.format(count=count))
    if count := report.buttons:
        text = trn("{count} bouton touché", "{count} boutons touchés", count)
        parts.append(text.format(count=count))
    return parts
