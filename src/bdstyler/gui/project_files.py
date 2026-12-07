"""New project, opening and saving, recent projects, files a project lost, unsaved changes
recovered at startup.

:class:`ProjectFiles` is a base class of :class:`~bdstyler.gui.main_window.MainWindow`, above
its actions (:mod:`bdstyler.gui.actions`, which create the recent projects menu). The window
provides the rest, declared below for the type checkers: the document shown, the preferences,
and the dialogs that the tests replace (``choose_start``, ``ask_missing_folder``,
``ask_save_changes``, ``ask_recovery``, ``report_error``).
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING

from PySide6.QtGui import QAction
from PySide6.QtWidgets import QDialog, QFileDialog, QMessageBox

from bdstyler.core import locations
from bdstyler.core import recovery as recovery_copies
from bdstyler.core.project_io import FILE_EXTENSION, ProjectFormatError, load_project, save_project
from bdstyler.core.recovery import Recovery
from bdstyler.core.settings import SettingsStore
from bdstyler.core.slots import empty_slots
from bdstyler.core.templates import get_template
from bdstyler.i18n import tr, tr_noop, trn
from bdstyler.models import Project
from bdstyler.tasks import OperationCancelled

from .actions import WindowActions
from .background import run_task
from .document import ProjectDocument
from .recovery import RecoveryChoice, RecoveryDialog, RecoveryKeeper
from .template_dialog import StartChoice, TemplateDialog

__all__ = ["PROJECT_FILTER", "ProjectFiles", "is_project_file", "project_filter"]

_LOG = logging.getLogger(__name__)

#: Filter of the project file dialog (translated when displayed: ``project_filter()``).
PROJECT_FILTER = tr_noop("Projets BDStyler (*{extension});;Tous les fichiers (*)")


def project_filter() -> str:
    """Filter of BDStyler projects for the file dialogs, in the language of the interface."""
    return tr(PROJECT_FILTER).format(extension=FILE_EXTENSION)


def is_project_file(path: Path) -> bool:
    """A file named like a BDStyler project (its content is judged when it is opened)."""
    return path.suffix.lower() == FILE_EXTENSION


class ProjectFiles(WindowActions):
    """What the File menu does with projects: new, open, recent projects, save."""

    if TYPE_CHECKING:  # provided by the window
        settings_store: SettingsStore
        recovery: RecoveryKeeper
        report_error: Callable[[str, str], None]
        ask_recovery: Callable[[list[Recovery]], RecoveryChoice]
        ask_save_changes: Callable[[], QMessageBox.StandardButton]
        ask_missing_folder: Callable[[list[Path], str], Path | None]
        choose_start: Callable[[bool], StartChoice | None]
        _doc: ProjectDocument | None

        @property
        def document(self) -> ProjectDocument:
            raise NotImplementedError

        def set_document(self, doc: ProjectDocument) -> None:
            raise NotImplementedError

        def _alive(self) -> bool:
            raise NotImplementedError

    def new_project(self) -> None:
        """File → New project: the templates of the start dialog, the empty project first."""
        choice = self.choose_start(False)
        if choice is not None:
            self._start(choice)

    def show_start_dialog(self) -> None:
        """At startup without a project to open: the templates, the recent projects, opening."""
        choice = self.choose_start(True)
        if choice is not None:
            self._start(choice)

    def show_startup(self, *, start_dialog: bool = True) -> None:
        """Once the window is shown: the unsaved changes that a session that ended badly left,
        if any; then, unless one was recovered or a project is already there (given on the
        command line, or opened meanwhile by the system), the start dialog.
        """
        if self.offer_recovery() or not start_dialog:
            return
        if self.document.path is None and not self.document.is_modified:
            self.show_start_dialog()

    # ------------------------------------------------------------------ recovery
    def offer_recovery(self) -> bool:
        """Offers the recovery copies left by sessions that no longer run; ``True`` if one was
        opened in this window.

        The copy opened becomes the project of the window, marked as modified: its file, if it
        has one, is untouched until the user saves. Its copy is deleted once this session has
        written its own; the others stay for a later start, unless the user deleted them.
        """
        keeper = self.recovery
        copies = keeper.orphans()
        if not copies:
            return False
        chosen, deleted = self.ask_recovery(copies)
        for each in deleted:
            _LOG.info("Recovery copy deleted by the user: %s", each.name)
            keeper.remove(each.session)
        opened = chosen is not None and self._open_recovery(chosen)
        for each in copies:  # those left for later, and one that could not be opened
            keeper.release(each.session)
        return opened

    def _open_recovery(self, chosen: Recovery) -> bool:
        if not self._confirm_discard_changes():
            return False
        try:
            project = recovery_copies.read(chosen)
        except (OSError, ProjectFormatError) as exc:
            self.report_error(tr("Récupération impossible"), f"{chosen.name}\n\n{exc}")
            return False
        document = ProjectDocument(project, chosen.project_path)
        document.mark_modified()  # differs from its file, or has none
        self.set_document(document)
        if self.recovery.save_now():  # this session keeps it from now on
            self.recovery.remove(chosen.session)
        _LOG.info("Recovery copy opened: %s", chosen.name)
        self.statusBar().showMessage(
            tr("« {name} » récupéré : enregistrez-le pour garder ses modifications.").format(
                name=chosen.name
            ),
            15000,
        )
        return True

    def _ask_recovery_box(self, copies: list[Recovery]) -> RecoveryChoice:
        dialog = RecoveryDialog(copies, parent=self)
        dialog.exec()
        choice = dialog.choice()
        dialog.deleteLater()
        return choice

    def _start(self, choice: StartChoice) -> None:
        if choice.path is not None:
            self.open_recent(choice.path)
        elif choice.browse:
            self.open_project()
        elif choice.template is not None and self._confirm_discard_changes():
            self.new_from_template(choice.template, choice.variant)

    def new_from_template(self, key: str, variant: str | None = None) -> None:
        """Replaces the project, without asking, by a new one made from the template ``key``,
        in the colors of ``variant`` (the usual ones by default).
        """
        template = get_template(key)
        self.set_document(ProjectDocument(template.build(variant)))
        free = len(empty_slots(self.document.project))
        if free:
            self.statusBar().showMessage(
                trn(
                    "Modèle « {name} » : {count} emplacement vidéo à remplir. Glissez vos vidéos "
                    "dans la fenêtre, ou Titres → Ajouter des vidéos…",
                    "Modèle « {name} » : {count} emplacements vidéo à remplir. Glissez vos vidéos "
                    "dans la fenêtre, ou Titres → Ajouter des vidéos…",
                    free,
                ).format(name=template.name, count=free),
                30000,
            )

    def _choose_start_box(self, startup: bool) -> StartChoice | None:
        recent = self.settings_store.settings.recent_projects if startup else []
        dialog = TemplateDialog(
            startup=startup, recent=[path for path in recent if path.is_file()], parent=self
        )
        accepted = dialog.exec() == QDialog.DialogCode.Accepted
        choice = dialog.choice() if accepted else None
        dialog.deleteLater()
        return choice

    def open_project(self) -> None:
        if not self._confirm_discard_changes():
            return
        start = str(self.document.path.parent) if self.document.path else ""
        chosen, _ = QFileDialog.getOpenFileName(
            self, tr("Ouvrir un projet"), start, project_filter()
        )
        if chosen:
            self.open_project_path(Path(chosen))

    def open_file(self, path: Path) -> bool:
        """Opens a project handed by the system (dropped on the window, double-clicked in the
        file manager of macOS), once the changes of the current one are saved or given up.
        """
        if not self._confirm_discard_changes():
            return False
        return self.open_project_path(path)

    def open_project_path(self, path: Path) -> bool:
        try:
            project = load_project(path)
        except (OSError, ProjectFormatError) as exc:
            _LOG.info("Project not opened: %s (%s)", path, exc)
            self.report_error(tr("Ouverture impossible"), f"{path.name}\n\n{exc}")
            return False
        _LOG.info("Project opened: %s", path)
        project, found, missing = self._find_missing_files(project)
        document = ProjectDocument(project, path)
        if found:  # paths corrected: the project differs from its file
            document.mark_modified()
        self.set_document(document)
        self._settings_saved(self.settings_store.remember(path))
        message = tr("Projet « {name} » ouvert").format(name=path.name)
        if found:
            message += " — " + trn(
                "{count} fichier retrouvé", "{count} fichiers retrouvés", found
            ).format(count=found)
        if missing:
            message += " — " + trn(
                "{count} fichier introuvable", "{count} fichiers introuvables", len(missing)
            ).format(count=len(missing))
        self.statusBar().showMessage(message, 10000)
        return True

    def _find_missing_files(self, project: Project) -> tuple[Project, int, list[Path]]:
        """Offers to look for the project's missing files; returns the corrected project."""
        missing = locations.missing_files(project)
        found_total, note = 0, ""
        while missing:
            folder = self.ask_missing_folder(missing, note)
            if folder is None:
                break
            found = self._search_folder(missing, folder)
            if found is None:
                note = tr("Recherche dans « {folder} » annulée.").format(folder=folder)
                continue
            project = locations.relink(project, found)
            found_total += len(found)
            missing = locations.missing_files(project)
            note = (
                trn(
                    "{count} fichier retrouvé dans « {folder} ».",
                    "{count} fichiers retrouvés dans « {folder} ».",
                    len(found),
                ).format(count=len(found), folder=folder)
                if found
                else tr("Aucun n'a été retrouvé dans « {folder} ».").format(folder=folder)
            )
        return project, found_total, missing

    def _search_folder(self, missing: list[Path], folder: Path) -> dict[Path, Path] | None:
        """Looks for ``missing`` in ``folder``, outside the interface thread; None if stopped."""
        try:
            return run_task(
                self,
                tr("Recherche des fichiers dans « {folder} »…").format(folder=folder),
                lambda context: locations.find_in_folder(missing, folder, context=context),
            )
        except OperationCancelled:
            return None

    def _ask_missing_folder_box(self, missing: list[Path], note: str) -> Path | None:
        shown = "\n".join(f"• {path.name} — {path.parent}" for path in missing[:8])
        if len(missing) > 8:
            others = len(missing) - 8
            shown += trn("\n… et {count} autre", "\n… et {count} autres", others).format(
                count=others
            )
        count = trn(
            "{count} fichier de ce projet est introuvable",
            "{count} fichiers de ce projet sont introuvables",
            len(missing),
        ).format(count=len(missing))
        text = f"{note}\n\n" if note else ""
        text += tr(
            "{missing} :\n{shown}\n\nIndiquez un dossier où les chercher (sous-dossiers "
            "compris), ou ouvrez le projet sans eux : la compilation les signalera."
        ).format(missing=count, shown=shown)
        box = QMessageBox(QMessageBox.Icon.Warning, tr("Fichiers introuvables"), text, parent=self)
        search = box.addButton(tr("Chercher dans un dossier…"), QMessageBox.ButtonRole.ActionRole)
        box.addButton(tr("Ouvrir sans eux"), QMessageBox.ButtonRole.AcceptRole)
        box.exec()
        if box.clickedButton() is not search:
            return None
        start = str(missing[0].parent) if missing[0].parent.is_dir() else str(Path.home())
        chosen = QFileDialog.getExistingDirectory(
            self, tr("Dossier où chercher les fichiers"), start
        )
        return Path(chosen) if chosen else None

    # ------------------------------------------------------------ recent projects
    def open_recent(self, path: Path) -> bool:
        """Opens a recent project; if it no longer exists, removes it from the list."""
        if not path.is_file():
            self.report_error(
                tr("Projet introuvable"),
                tr(
                    "{path}\n\nCe projet a été déplacé ou supprimé : il est retiré de la liste "
                    "des projets récents."
                ).format(path=path),
            )
            self._settings_saved(self.settings_store.forget(path))
            return False
        if not self._confirm_discard_changes():
            return False
        return self.open_project_path(path)

    def clear_recent_projects(self) -> None:
        self._settings_saved(self.settings_store.clear_recent())

    def recent_actions(self) -> list[QAction]:
        """The project entries of the recent menu, in the displayed order."""
        return [action for action in self._recent_menu.actions() if action.data()]

    def _on_recent_triggered(self, action: QAction) -> None:
        data = action.data()
        if isinstance(data, str) and data:
            self.open_recent(Path(data))

    def _refresh_recent_menu(self) -> None:
        menu = self._recent_menu
        menu.clear()
        recent = self.settings_store.settings.recent_projects
        for number, path in enumerate(recent, start=1):
            label = path.name.replace("&", "&&")
            action = menu.addAction(f"&{number % 10}  {label}" if number <= 10 else label)
            action.setData(str(path))
            action.setStatusTip(str(path))
            action.setToolTip(str(path))
        menu.addSeparator()
        menu.addAction(self.act_clear_recent)
        menu.menuAction().setEnabled(bool(recent))

    def _settings_saved(self, error: str | None) -> None:
        """After a change of preferences: recent menu up to date, write error reported."""
        if not self._alive():
            return
        self._refresh_recent_menu()
        if error is not None:
            self.statusBar().showMessage(error, 10000)

    def save(self) -> bool:
        path = self.document.path
        return self.save_to(path) if path is not None else self.save_as()

    def save_as(self) -> bool:
        doc = self.document
        suggestion = str(doc.path) if doc.path else f"{doc.project.name}{FILE_EXTENSION}"
        chosen, _ = QFileDialog.getSaveFileName(
            self, tr("Enregistrer le projet"), suggestion, project_filter()
        )
        if not chosen:
            return False
        path = Path(chosen)
        if path.suffix.lower() != FILE_EXTENSION:
            path = path.with_name(path.name + FILE_EXTENSION)
        return self.save_to(path)

    def save_to(self, path: Path) -> bool:
        doc = self.document
        try:
            save_project(doc.project, path)
        except (OSError, TypeError, ValueError) as exc:
            _LOG.warning("Project not saved: %s (%s)", path, exc)
            self.report_error(tr("Enregistrement impossible"), f"{path}\n\n{exc}")
            return False
        _LOG.info("Project saved: %s", path)
        doc.set_path(path)
        doc.mark_saved()
        self._settings_saved(self.settings_store.remember(path))
        self.statusBar().showMessage(tr("Projet enregistré : {path}").format(path=path), 4000)
        return True

    def _confirm_discard_changes(self) -> bool:
        """True if the project can be replaced/closed (saved, discarded or unchanged)."""
        doc = self._doc
        if doc is None or not doc.is_modified:
            return True
        choice = self.ask_save_changes()
        if choice == QMessageBox.StandardButton.Save:
            return self.save()
        return choice == QMessageBox.StandardButton.Discard

    def _ask_save_changes_box(self) -> QMessageBox.StandardButton:
        buttons = (
            QMessageBox.StandardButton.Save
            | QMessageBox.StandardButton.Discard
            | QMessageBox.StandardButton.Cancel
        )
        return QMessageBox.question(
            self,
            "BDStyler",
            tr("Enregistrer les modifications de « {display_name} » ?").format(
                display_name=self.document.display_name()
            ),
            buttons,
            QMessageBox.StandardButton.Save,
        )
