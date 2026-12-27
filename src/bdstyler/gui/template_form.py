"""The dialogs that name a template of the user: when it is made from the project (File → Save as
template), and when it is renamed. They only ask; the window does the work
(:mod:`bdstyler.gui.template_files`).
"""

from __future__ import annotations

from collections.abc import Callable, Collection, Mapping
from dataclasses import dataclass, field
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLineEdit,
    QPlainTextEdit,
    QVBoxLayout,
    QWidget,
)

from bdstyler.core.user_templates import MAX_NAME, TemplateFile, name_key, template_files
from bdstyler.i18n import join_list, tr, trn
from bdstyler.models import Project

from .design.dialog import ShellDialog
from .design.style_dialogs import add_footer_box, section_title, size_to_content
from .design.widgets import ElidedLabel, label, repolish
from .qt_utils import breakable, literal_tooltip
from .screen_fit import FitScrollArea, bounded_height

__all__ = ["RenameTemplateDialog", "SaveTemplateDialog", "TemplateForm"]

#: The menus that a box names before it says only how many there are, and the width that its
#: text takes at most, so that it does not widen the dialog: what is left out is in its tooltip.
_NAMED_MENUS, _BOX_WIDTH = 3, 420


@dataclass(frozen=True, slots=True)
class TemplateForm:
    """What the user typed to make a template."""

    name: str
    description: str
    slot_names: tuple[str, ...]  # one for each title of the project, in their order
    #: The pictures and musics to keep as links (:meth:`~bdstyler.core.user_templates.\
    #: TemplateStore.add`): each by its path in the project, with the file that the projects made
    #: from the template will read.
    links: Mapping[Path, Path] = field(default_factory=dict)


class _NameDialog(ShellDialog):
    """The name and the description of a template; ``taken``: the names that other templates
    have.
    """

    def __init__(
        self,
        title: str,
        *,
        name: str,
        description: str,
        taken: Collection[str],
        parent: QWidget | None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(title)
        self._taken = {name_key(other) for other in taken}
        self.setMinimumWidth(540)

        self.name_edit = QLineEdit(name)
        self.name_edit.setMaxLength(MAX_NAME)
        self.description_edit = QPlainTextEdit(description)
        self.description_edit.setTabChangesFocus(True)
        lines = self.description_edit.fontMetrics().lineSpacing()
        self.description_edit.setFixedHeight(4 * lines + 14)  # and its frame and padding
        self.form_layout = _form()
        self.form_layout.addRow(tr("&Nom :"), self.name_edit)
        self.form_layout.addRow(tr("&Description :"), self.description_edit)
        _mute_labels(self.form_layout)

        #: Says why the name will not do, or what it will replace.
        self.warning = label(role="dialogWarning")
        self.warning.setWordWrap(True)
        # its line is kept while it is hidden: the dialog does not move as the name is typed
        self.warning.setMinimumHeight(self.warning.fontMetrics().lineSpacing())
        policy = self.warning.sizePolicy()
        policy.setRetainSizeWhenHidden(True)
        self.warning.setSizePolicy(policy)

        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        self.accept_button = self.buttons.addButton("", QDialogButtonBox.ButtonRole.AcceptRole)
        self.accept_button.setProperty("variant", "primary")
        cancel = self.buttons.button(QDialogButtonBox.StandardButton.Cancel)
        cancel.setProperty("variant", "secondary")
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)

    def _build(self, *extra: QWidget) -> None:
        """Lays the dialog out, ``extra`` widgets below the name and the description."""
        layout = self.body_layout
        layout.setContentsMargins(24, 18, 24, 18)
        layout.setSpacing(12)
        layout.addLayout(self.form_layout)
        for widget in extra:
            layout.addWidget(widget)
        layout.addWidget(self.warning)
        layout.addStretch(1)
        add_footer_box(self, self.buttons)
        # Enter in the name accepts: said once the button is in the dialog, or it would cancel.
        self.accept_button.setDefault(True)
        self.buttons.button(QDialogButtonBox.StandardButton.Cancel).setAutoDefault(False)
        self.name_edit.textChanged.connect(self._check_name)
        self.name_edit.selectAll()
        self.name_edit.setFocus()
        self._check_name()
        size_to_content(self)

    def values(self) -> tuple[str, str]:
        """The name and the description typed."""
        return " ".join(self.name_edit.text().split()), self.description_edit.toPlainText().strip()

    def _name_taken(self) -> bool:
        return name_key(self.name_edit.text()) in self._taken

    def _check_name(self, *_args: object) -> None:
        raise NotImplementedError

    def accept(self) -> None:
        if self.accept_button.isEnabled():  # Enter in the name: not without a name
            super().accept()


class RenameTemplateDialog(_NameDialog):
    """Another name and description for a template; ``others``: the names of the other ones,
    which cannot be taken.
    """

    def __init__(
        self,
        name: str,
        description: str,
        *,
        others: Collection[str],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(
            tr("Renommer le modèle"),
            name=name,
            description=description,
            taken=others,
            parent=parent,
        )
        self.accept_button.setText(tr("Renommer"))
        self._build()

    def _check_name(self, *_args: object) -> None:
        taken = self._name_taken()
        self.warning.setText(tr("Un autre modèle porte déjà ce nom.") if taken else "")
        self.warning.setVisible(taken)
        self.accept_button.setEnabled(bool(self.values()[0]) and not taken)


class _LinkRow(QWidget):
    """A picture or a music of the menus, that can be kept as a link to its file."""

    def __init__(self, item: TemplateFile, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.file = item.path
        self._menus, self._menu_count = item.menus, item.menu_count
        self.box = QCheckBox()
        #: The file that the projects made from the template will read.
        self.path = ElidedLabel("", "muted", Qt.TextElideMode.ElideMiddle)
        self.show_file(item.path)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)
        layout.addWidget(self.box)
        indented = QHBoxLayout()
        indented.setContentsMargins(26, 0, 0, 0)  # below the text of the box
        indented.addWidget(self.path)
        layout.addLayout(indented)

    def show_file(self, file: Path) -> None:
        """Names the row after ``file``, which the projects made from the template will read."""
        every = join_list(self._menus)
        menus, count = every, self._menu_count
        if count > _NAMED_MENUS:  # a picture of every menu: how many says enough
            menus = trn("{count} menu", "{count} menus", count).format(count=count)
        self.box.ensurePolished()  # measured with the font of the interface
        text = tr("{file} ({menus})").format(file=file.name, menus=menus)
        metrics = self.box.fontMetrics()
        shown = metrics.elidedText(text, Qt.TextElideMode.ElideMiddle, _BOX_WIDTH)
        self.box.setText(shown.replace("&", "&&"))  # a name, not an access key
        full = tr("{file} ({menus})").format(file=file.name, menus=every)
        self.box.setToolTip(literal_tooltip(full) if shown != full else "")
        self.path.setText(str(file))


class SaveTemplateDialog(_NameDialog):
    """What names the template made from ``project``: its name, its description and the names
    of its video slots, one for each title. A name that another template has replaces it.

    It also asks which pictures and musics of the menus the template keeps as links to their
    files: none, or those that the template being replaced linked to (``previous``: what a
    project made from the template of a name holds for what it links to, as
    :meth:`~bdstyler.core.user_templates.TemplateStore.linked_files`). ``is_copy``: whether a
    file is a copy that BDStyler made for a template, which is only offered when it stands for
    a linked file.
    """

    def __init__(
        self,
        project: Project,
        *,
        taken: Collection[str] = (),
        previous: Callable[[str], Mapping[Path, Path]] | None = None,
        is_copy: Callable[[Path], bool] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        # the name of the project, unless it is still the one that a new project has
        name = "" if project.name in ("Nouveau projet", tr("Nouveau projet")) else project.name
        super().__init__(
            tr("Enregistrer comme modèle"),
            name=name,
            description="",
            taken=taken,
            parent=parent,
        )
        self.name_edit.setPlaceholderText(tr("Nom du modèle"))
        self.description_edit.setPlaceholderText(tr("Facultative"))

        #: The name of each video slot, in the order of the titles.
        self.slot_edits: list[QLineEdit] = []
        slots = QWidget()
        slots_layout = _form()
        slots_layout.setContentsMargins(0, 0, 0, 0)
        slots.setLayout(slots_layout)
        for number, title in enumerate(project.titles, start=1):
            edit = QLineEdit(title.name)
            self.slot_edits.append(edit)
            slots_layout.addRow(tr("Emplacement {number} :").format(number=number), edit)
        _mute_labels(slots_layout)
        _align_labels(self.form_layout, slots_layout)
        self.slots_box, slots_section = _section(tr("Emplacements vidéo"))
        slots_section.addWidget(slots)
        self.slots_box.setVisible(bool(project.titles))

        self._previous = previous or (lambda name: {})
        self._previous_of: dict[str, Mapping[Path, Path]] = {}  # asked once for each name
        self._is_copy = is_copy or (lambda file: False)
        self._touched: set[Path] = set()  # the boxes that the user has checked or unchecked
        #: One row for each picture and music of the menus.
        self.link_rows: list[_LinkRow] = []
        self.links_box, links_section = _section(tr("Images et musique"))
        explained = label(
            tr(
                "Les fichiers cochés restent liés : les projets créés à partir du modèle les "
                "lisent tels qu'ils sont alors (une vignette refaite pour chaque disque, par "
                "exemple). Le modèle en garde tout de même une copie, qui sert si le fichier "
                "manque : c'est elle que l'export partage."
            ),
            "muted",
        )
        explained.setWordWrap(True)
        links_section.addWidget(explained)
        for item in template_files(project):
            row = _LinkRow(item)
            row.box.clicked.connect(lambda _checked=False, file=item.path: self._clicked(file))
            row.box.toggled.connect(lambda _checked: self._warn())
            self.link_rows.append(row)
            links_section.addWidget(row)

        note = label(
            tr(
                "Le modèle garde les menus, avec leurs images et leur musique. Les vidéos, les "
                "sous-titres, les chapitres et les menus pop-up n'en font pas partie : chaque "
                "titre devient un emplacement à remplir."
            ),
            "muted",
        )
        note.setWordWrap(True)
        #: The lists, which scroll where the screen is too short for the dialog.
        lists = QWidget()
        lists_layout = QVBoxLayout(lists)
        lists_layout.setContentsMargins(0, 0, 6, 0)
        lists_layout.setSpacing(12)
        for part in (self.slots_box, note, self.links_box):
            lists_layout.addWidget(part)
        self._build(FitScrollArea(lists))

    def setVisible(self, visible: bool) -> None:
        opening = visible and not self.isVisible()
        super().setVisible(visible)
        if opening:  # the lines of the wrapped texts are known only now
            self.make_room()
            self.resize(self.width(), bounded_height(self, self.height()))

    def form(self) -> TemplateForm:
        name, description = self.values()
        slots = tuple(" ".join(edit.text().split()) for edit in self.slot_edits)
        previous = self._previous_links()
        links = {
            row.file: previous.get(row.file, row.file)
            for row in self.link_rows
            if not row.isHidden() and row.box.isChecked()
        }
        return TemplateForm(name=name, description=description, slot_names=slots, links=links)

    def _previous_links(self) -> Mapping[Path, Path]:
        """What the template of the name typed links to, if it takes its place."""
        name = self.name_edit.text()
        key = name_key(name)
        if key not in self._previous_of:
            self._previous_of[key] = self._previous(name) if key else {}
        return self._previous_of[key]

    def _show_links(self) -> None:
        previous = self._previous_links()
        for row in self.link_rows:
            target = previous.get(row.file)
            # a copy that BDStyler made is offered only for the file that it stands for
            row.setVisible(target is not None or not self._is_copy(row.file))
            row.show_file(target or row.file)
            if row.file not in self._touched:
                row.box.setChecked(target is not None)
        self.links_box.setVisible(any(not row.isHidden() for row in self.link_rows))

    def _check_name(self, *_args: object) -> None:
        taken = self._name_taken()
        self.accept_button.setText(tr("Remplacer") if taken else tr("Enregistrer le modèle"))
        # replacing loses the template of that name: in the color of what cannot be undone
        variant = "danger" if taken else "primary"
        if self.accept_button.property("variant") != variant:
            self.accept_button.setProperty("variant", variant)
            repolish(self.accept_button)
        self.accept_button.setEnabled(bool(self.values()[0]))
        self._show_links()
        self._warn()
        self._refit()

    def _clicked(self, file: Path) -> None:
        """The box of ``file`` was checked or unchecked by hand: it stays as it is while the name
        is typed, and the warning has said what follows from it.
        """
        self._touched.add(file)
        self._refit()

    def _refit(self) -> None:
        """Room for a warning that has grown. Before it is shown, the dialog is sized to its
        content.
        """
        if self.isVisible():
            self.make_room()

    def _warn(self) -> None:
        """What saving under the name typed replaces, and the links that it gives up."""
        lines = []
        if self._name_taken():
            lines.append(tr("Un modèle porte déjà ce nom : il sera remplacé."))
            lost = set(self._previous_links().values()) - set(self.form().links.values())
            if lost:
                files = breakable(join_list(sorted(str(file) for file in lost)))
                lines.append(tr("Il ne sera plus lié à ces fichiers : {files}").format(files=files))
        self.warning.setText("\n".join(lines))
        self.warning.setVisible(bool(lines))


def _section(title: str) -> tuple[QWidget, QVBoxLayout]:
    """A part of a dialog under its title, with its layout."""
    box = QWidget()
    layout = QVBoxLayout(box)
    layout.setContentsMargins(0, 4, 0, 0)
    layout.setSpacing(10)
    layout.addWidget(section_title(title))
    return box, layout


def _form() -> QFormLayout:
    """A form of the dialogs: fields that take the width, rows apart."""
    form = QFormLayout()
    form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
    form.setHorizontalSpacing(16)
    form.setVerticalSpacing(10)
    return form


def _labels(form: QFormLayout) -> list[QWidget]:
    """The names of the fields of ``form``."""
    items = (form.itemAt(row, QFormLayout.ItemRole.LabelRole) for row in range(form.rowCount()))
    return [widget for item in items if item is not None and (widget := item.widget())]


def _mute_labels(form: QFormLayout) -> None:
    """The names of the fields quieter than what is typed."""
    for widget in _labels(form):
        widget.setProperty("role", "muted")


def _align_labels(*forms: QFormLayout) -> None:
    """The same width for the names of the fields of ``forms``, so that their fields line up."""
    widgets = [widget for form in forms for widget in _labels(form)]
    width = max((widget.sizeHint().width() for widget in widgets), default=0)
    for widget in widgets:
        widget.setMinimumWidth(width)
