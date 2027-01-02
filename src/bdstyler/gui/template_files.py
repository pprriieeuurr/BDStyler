"""Templates in the window: a new project from one of them, one applied to the open project, the
project saved as a template of the user, and those templates imported, exported, renamed and
deleted (:mod:`bdstyler.core.user_templates`).

:class:`TemplateFiles` is a base class of :class:`~bdstyler.gui.main_window.MainWindow`, above
what the File menu does with projects (:mod:`bdstyler.gui.project_files`). The window provides
the store of the templates and the dialogs that the tests replace (``ask_new_template``,
``ask_apply_template``, ``ask_template_name``, ``confirm_delete_template``,
``choose_template_file``, ``choose_template_destination``).
"""

from __future__ import annotations

import copy
import logging
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QDialog, QFileDialog, QMessageBox, QWidget

from bdstyler.core.restyle import Restyle, RestyleChoices, restyle, videos_of
from bdstyler.core.settings import SettingsStore
from bdstyler.core.slots import empty_slots
from bdstyler.core.templates import Template, get_template
from bdstyler.core.title_names import (
    NamesError,
    apply_names,
    names_beyond,
    read_names,
    rename_title,
)
from bdstyler.core.user_templates import (
    FILE_EXTENSION,
    KEY_PREFIX,
    LinksError,
    TemplateError,
    TemplateStore,
    UserTemplate,
    is_template_file,
    name_key,
    suggested_file_name,
)
from bdstyler.i18n import tr, tr_noop, trn
from bdstyler.models import Project, Title, VideoFormat

from .chapter_menu_ops import qt_measure
from .design.widgets import repolish
from .document import ProjectDocument
from .painting import text_shows_whole
from .pending_entry import enter_typed_field
from .project_files import ProjectFiles
from .qt_utils import picture_readable
from .restyle_dialog import ApplyTemplateDialog
from .restyle_ops import apply_restyle
from .start_folders import DOCUMENTS, dialog_start, last_folder, remember_folder
from .template_form import RenameTemplateDialog, SaveTemplateDialog, TemplateForm

__all__ = ["NAMES_FILTER", "TEMPLATE_FILTER", "TemplateFiles", "named_message", "template_filter"]

_LOG = logging.getLogger(__name__)

#: Filter of the template file dialogs (translated when displayed: ``template_filter()``).
TEMPLATE_FILTER = tr_noop("Modèles BDStyler (*{extension});;Tous les fichiers (*)")
#: Filter of the dialog of a list of names (translated when displayed).
NAMES_FILTER = tr_noop("Listes de noms (*.txt);;Tous les fichiers (*)")


def named_message(count: int, path: Path, spare: int) -> str:
    """What giving the videos the names of the list ``path`` did: ``count`` videos renamed, and
    ``spare`` names beyond the number of videos.
    """
    if count:
        message = trn(
            "{count} vidéo nommée d'après « {name} »",
            "{count} vidéos nommées d'après « {name} »",
            count,
        ).format(count=count, name=path.name)
    else:
        message = tr("La liste « {name} » ne change aucun nom").format(name=path.name)
    if spare > 0:
        message += " — " + trn(
            "{count} nom de trop dans la liste", "{count} noms de trop dans la liste", spare
        ).format(count=spare)
    return message


def template_filter() -> str:
    """Filter of BDStyler templates for the file dialogs, in the language of the interface."""
    return tr(TEMPLATE_FILTER).format(extension=FILE_EXTENSION)


class TemplateFiles(ProjectFiles):
    """What the window does with templates."""

    if TYPE_CHECKING:  # provided by the window
        settings_store: SettingsStore
        template_store: TemplateStore
        show_information: Callable[[str, str], None]
        ask_new_template: Callable[[Project], TemplateForm | None]
        ask_apply_template: Callable[
            [str, Callable[[RestyleChoices], Restyle], list[Title]], RestyleChoices | None
        ]
        close_backstage: Callable[[], None]
        open_menu: Callable[[str], object]
        _with_undo_advice: Callable[[str], str]
        ask_template_name: Callable[[UserTemplate], tuple[str, str] | None]
        confirm_delete_template: Callable[[str], bool]
        choose_template_file: Callable[[], Path | None]
        choose_template_destination: Callable[[str], Path | None]

    # ------------------------------------------------------------------ new project
    def new_from_template(self, key: str, variant: str | None = None) -> None:
        """Replaces the project, without asking, by a new one made from the template ``key``,
        of BDStyler or of the user, in the colors of ``variant`` (the usual ones by default).
        """
        made = self._build_template(key, variant)
        if made is None:
            return
        template, project, problems = made
        named, unused = self._name_from_list(project)
        self.set_document(ProjectDocument(project))
        free = len(empty_slots(self.document.project))
        if free:
            message = trn(
                "Modèle « {name} » : {count} emplacement vidéo à remplir. Glissez vos vidéos "
                "dans la fenêtre, ou choisissez « Ajouter des vidéos… ».",
                "Modèle « {name} » : {count} emplacements vidéo à remplir. Glissez vos vidéos "
                "dans la fenêtre, ou choisissez « Ajouter des vidéos… ».",
                free,
            ).format(name=template.name, count=free)
            if named:
                message = f"{named}. {message}"
            self.statusBar().showMessage(message, 30000)
        if unused:
            self.show_information(tr("Liste de noms non utilisée"), unused)
        self._report_unused_links(key, problems)

    # ------------------------------------------------------------------ the open project
    def apply_template(self, key: str, variant: str | None = None) -> None:
        """Gives the open project the menus of the template ``key``, of BDStyler or of the user,
        in the colors of ``variant``: its videos take the places of the template
        (:mod:`bdstyler.core.restyle`). A box says what changes and lets the person choose; the
        change is one step that can be undone.
        """
        enter_typed_field(self)
        doc = self.document
        made = self._build_template(key, variant, doc.project.disc.video_format)
        if made is None:
            return
        template, built, problems = made
        if not built.titles:  # a template of the user saved from a project without a video
            self.report_error(
                tr("Modèle non appliqué"), tr("Ce modèle n'a aucun emplacement vidéo.")
            )
            return

        def preview(choices: RestyleChoices) -> Restyle:
            return restyle(doc.project, built, choices, measure=qt_measure(), fits=text_shows_whole)

        choices = self.ask_apply_template(template.name, preview, videos_of(doc.project))
        if choices is None or doc is not self.document:
            return
        self.close_backstage()
        apply_restyle(doc, preview(choices))
        main = doc.project.main_menu()
        if main is not None:
            self.open_menu(main.id)
        message = tr("Modèle « {name} » appliqué au projet").format(name=template.name)
        self.statusBar().showMessage(self._with_undo_advice(message), 10000)
        self._report_unused_links(key, problems)

    def _build_template(
        self, key: str, variant: str | None, video_format: VideoFormat | None = None
    ) -> tuple[Template | UserTemplate, Project, list[str]] | None:
        """The template ``key``, of BDStyler or of the user, the project made from it, and why the
        linked files that stayed copies did; ``None`` once the error is shown, if the template
        cannot be used.
        """
        problems: list[str] = []
        try:
            template = (
                self.template_store.get(key) if key.startswith(KEY_PREFIX) else get_template(key)
            )
            project = template.build(variant, video_format)
            if isinstance(template, UserTemplate):
                problems = self.template_store.apply_links(
                    template, project, readable=picture_readable
                )
        except KeyError:
            self.report_error(tr("Modèle introuvable"), tr("Ce modèle n'existe plus."))
            return None
        except TemplateError as exc:
            _LOG.warning("Template not used: %s (%s)", key, exc)
            self.report_error(tr("Modèle illisible"), str(exc))
            return None
        return template, project, problems

    def _report_unused_links(self, key: str, problems: list[str]) -> None:
        if problems:
            _LOG.warning("Linked files not used by the template %s: %s", key, "; ".join(problems))
            self.show_information(
                tr("Fichiers liés non utilisés"),
                tr("Le projet utilise à leur place les copies que contient le modèle :")
                + "\n\n"
                + "\n".join(problems),
            )

    def _name_from_list(self, project: Project) -> tuple[str, str]:
        """Gives the videos of a new project the names of the list of the preferences, if the New
        page says to; returns what was done, then why the list was not used (each "" if nothing).
        """
        settings = self.settings_store.settings
        path = settings.names_file
        if not settings.use_names_file or path is None or not empty_slots(project):
            return "", ""
        try:
            names = read_names(path)
        except NamesError as exc:
            _LOG.warning("List of names not used: %s", exc)
            return "", str(exc)
        count = apply_names(project, names)
        return named_message(count, path, names_beyond(project, names)), ""

    # ------------------------------------------------------------------ the templates
    def save_as_template(self) -> None:
        """File → Save as template: the menus of the project, its titles as empty video
        slots, under a name of one's own; a template of that name is replaced.
        """
        store = self.template_store
        if not store.available:
            return
        enter_typed_field(self)
        project = self.document.project
        form = self.ask_new_template(project)
        if form is None:
            return
        kept = copy.deepcopy(project)
        for title, name in zip(kept.titles, form.slot_names, strict=True):
            # a slot left as proposed keeps its texts, which may not be its name ("TITRE DU FILM");
            # the form collapses the spaces of the names, so they are compared collapsed
            if name and name != " ".join(title.name.split()):
                rename_title(kept, title, name)
        try:
            template = store.add(
                kept,
                form.name,
                form.description,
                replacing=store.named(form.name),
                links=form.links,
            )
        except LinksError as exc:
            _LOG.warning("Links of a template not written: %s", exc)
            self._report_links_lost(form.name, exc)
            return
        except TemplateError as exc:
            _LOG.warning("Template not saved: %s", exc)
            self.report_error(tr("Modèle non enregistré"), str(exc))
            return
        _LOG.info("Template saved: %s", template.path)
        self.statusBar().showMessage(
            tr("Modèle « {name} » enregistré : il est proposé dans Fichier → Nouveau.").format(
                name=template.name
            ),
            10000,
        )

    def import_template(self, source: Path | None = None) -> UserTemplate | None:
        """Adds a template file to those of the user: ``source``, or the one chosen; returns the
        template, ``None`` if there is none.
        """
        store = self.template_store
        if not store.available:
            return None
        dropped = source is not None
        source = source if source is not None else self.choose_template_file()
        if source is None:
            return None
        before = {template.key for template in store.templates()}
        try:
            template = store.import_file(source)
        except TemplateError as exc:
            _LOG.warning("Template not imported: %s (%s)", source, exc)
            self.report_error(tr("Import impossible"), f"{source.name}\n\n{exc}")
            return None
        _LOG.info("Template imported: %s", source)
        if template.key in before:
            self.show_information(
                tr("Modèle déjà présent"),
                tr("Le modèle « {name} » est déjà dans vos modèles.").format(name=template.name),
            )
            return template
        message = tr("Modèle « {name} » ajouté : il est proposé dans Fichier → Nouveau.").format(
            name=template.name
        )
        if dropped:  # nothing else shows that it is there
            self.show_information(tr("Modèle importé"), message)
        else:
            self.statusBar().showMessage(message, 10000)
        return template

    def export_template(self, key: str) -> None:
        """Copies the template of the user ``key`` where chosen, to share it."""
        template = self._user_template(key)
        if template is None:
            return
        destination = self.choose_template_destination(suggested_file_name(template.name))
        if destination is None:
            return
        if destination.suffix.lower() != FILE_EXTENSION:
            destination = destination.with_name(destination.name + FILE_EXTENSION)
        try:
            self.template_store.export(template, destination)
        except TemplateError as exc:
            _LOG.warning("Template not exported: %s (%s)", destination, exc)
            self.report_error(tr("Export impossible"), str(exc))
            return
        _LOG.info("Template exported: %s", destination)
        self.statusBar().showMessage(tr("Modèle exporté : {path}").format(path=destination), 10000)

    def rename_template(self, key: str) -> None:
        """Gives the template of the user ``key`` another name and description."""
        template = self._user_template(key)
        if template is None:
            return
        values = self.ask_template_name(template)
        if values is None:
            return
        name, description = values
        other = self.template_store.named(name)
        if other is not None and other.key != template.key:
            self.report_error(tr("Renommer le modèle"), tr("Un autre modèle porte déjà ce nom."))
            return
        try:
            self.template_store.rename(template, name, description)
        except LinksError as exc:
            _LOG.warning("Links of a template not written: %s (%s)", template.path, exc)
            self._report_links_lost(name, exc)
        except TemplateError as exc:
            _LOG.warning("Template not renamed: %s (%s)", template.path, exc)
            self.report_error(tr("Renommage impossible"), str(exc))

    def delete_template(self, key: str) -> None:
        """Deletes the template of the user ``key``, once confirmed."""
        template = self._user_template(key)
        if template is None or not self.confirm_delete_template(template.name):
            return
        try:
            self.template_store.delete(template)
        except TemplateError as exc:
            _LOG.warning("Template not deleted: %s (%s)", template.path, exc)
            self.report_error(tr("Suppression impossible"), str(exc))
            return
        _LOG.info("Template deleted: %s", template.path)
        self.statusBar().showMessage(
            tr("Modèle « {name} » supprimé.").format(name=template.name), 10000
        )

    def _report_links_lost(self, name: str, error: TemplateError) -> None:
        """The template was saved: only what it links to could not be."""
        self.report_error(
            tr("Liens non gardés"),
            tr(
                "Le modèle « {name} » est enregistré, mais pas ses liens vers les fichiers : "
                "{error}"
            ).format(name=name, error=error),
        )

    def _user_template(self, key: str) -> UserTemplate | None:
        try:
            return self.template_store.get(key)
        except KeyError:  # deleted meanwhile, by another window
            self.report_error(tr("Modèle introuvable"), tr("Ce modèle n'existe plus."))
            return None

    # ------------------------------------------------------------------ files received
    def open_file(self, path: Path) -> bool:
        """A template handed by the system is added to those of the user: the project stays."""
        if is_template_file(path):
            return self.import_template(path) is not None
        return super().open_file(path)

    # ------------------------------------------------------------------ dialogs
    def _dialog_parent(self) -> QWidget:
        """What the next dialog opens over: the dialog already open, if any."""
        return QApplication.activeModalWidget() or self

    def _ask_new_template_box(self, project: Project) -> TemplateForm | None:
        store = self.template_store
        templates = {name_key(template.name): template for template in store.templates()}

        def linked(name: str) -> Mapping[Path, Path]:
            template = templates.get(name_key(name))
            if template is None:
                return {}
            try:  # out-of-date links too: saving again keeps what was linked
                return store.linked_files(template, stale=True)
            except TemplateError as exc:
                _LOG.warning("Links of a template not read: %s (%s)", template.path, exc)
                return {}

        dialog = SaveTemplateDialog(
            project,
            taken=[template.name for template in templates.values()],
            previous=linked,
            is_copy=store.is_copy,
            parent=self._dialog_parent(),
        )
        form = dialog.form() if dialog.exec() == QDialog.DialogCode.Accepted else None
        dialog.deleteLater()
        return form

    def _ask_apply_template_box(
        self, name: str, preview: Callable[[RestyleChoices], Restyle], videos: list[Title]
    ) -> RestyleChoices | None:
        dialog = ApplyTemplateDialog(name, preview, videos, parent=self._dialog_parent())
        choices = dialog.choices() if dialog.exec() == QDialog.DialogCode.Accepted else None
        dialog.deleteLater()
        return choices

    def _ask_template_name_box(self, template: UserTemplate) -> tuple[str, str] | None:
        dialog = RenameTemplateDialog(
            template.name,
            template.description,
            others=[
                other.name for other in self.template_store.templates() if other.key != template.key
            ],
            parent=self._dialog_parent(),
        )
        values = dialog.values() if dialog.exec() == QDialog.DialogCode.Accepted else None
        dialog.deleteLater()
        return values

    def _confirm_delete_template_box(self, name: str) -> bool:
        box = QMessageBox(
            QMessageBox.Icon.Question,
            tr("Supprimer le modèle"),
            tr(
                "Supprimer le modèle « {name} » ? Les projets créés à partir de lui ne changent "
                "pas."
            ).format(name=name),
            parent=self._dialog_parent(),
        )
        box.setTextFormat(Qt.TextFormat.PlainText)  # a name that may come from someone else
        delete = box.addButton(tr("Supprimer"), QMessageBox.ButtonRole.DestructiveRole)
        delete.setProperty("variant", "danger")  # nothing brings a deleted template back
        repolish(delete)
        cancel = box.addButton(QMessageBox.StandardButton.Cancel)
        box.setDefaultButton(cancel)
        box.exec()
        confirmed = box.clickedButton() is delete
        box.deleteLater()
        return confirmed

    def _choose_template_file_box(self) -> Path | None:
        start = dialog_start(DOCUMENTS, last_folder(DOCUMENTS))
        chosen, _ = QFileDialog.getOpenFileName(
            self._dialog_parent(), tr("Importer un modèle"), start, template_filter()
        )
        if not chosen:
            return None
        remember_folder(DOCUMENTS, chosen)
        return Path(chosen)

    def _choose_template_destination_box(self, name: str) -> Path | None:
        start = dialog_start(DOCUMENTS, last_folder(DOCUMENTS), self._recent_folder(), name=name)
        chosen, _ = QFileDialog.getSaveFileName(
            self._dialog_parent(), tr("Exporter le modèle"), start, template_filter()
        )
        if not chosen:
            return None
        remember_folder(DOCUMENTS, chosen)
        return Path(chosen)
