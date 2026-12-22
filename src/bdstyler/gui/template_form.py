"""The dialogs that name a template of the user: when it is made from the project (File → Save as
template), and when it is renamed. They only ask; the window does the work
(:mod:`bdstyler.gui.template_files`).
"""

from __future__ import annotations

from collections.abc import Collection
from dataclasses import dataclass

from PySide6.QtWidgets import (
    QDialogButtonBox,
    QFormLayout,
    QFrame,
    QLineEdit,
    QPlainTextEdit,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from bdstyler.core.user_templates import MAX_NAME, name_key
from bdstyler.i18n import tr
from bdstyler.models import Project

from .design.dialog import ShellDialog
from .design.style_dialogs import add_footer_box, section_title, size_to_content
from .design.widgets import label

__all__ = ["RenameTemplateDialog", "SaveTemplateDialog", "TemplateForm"]

#: Video slots shown without scrolling.
_SLOTS_SHOWN = 6


@dataclass(frozen=True, slots=True)
class TemplateForm:
    """What the user typed to make a template."""

    name: str
    description: str
    slot_names: tuple[str, ...]  # one for each title of the project, in their order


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


class SaveTemplateDialog(_NameDialog):
    """What names the template made from ``project``: its name, its description and the names
    of its video slots, one for each title. A name that another template has replaces it.
    """

    def __init__(
        self,
        project: Project,
        *,
        taken: Collection[str] = (),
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
        slots_layout.setContentsMargins(0, 0, 6, 0)
        slots.setLayout(slots_layout)
        for number, title in enumerate(project.titles, start=1):
            edit = QLineEdit(title.name)
            self.slot_edits.append(edit)
            slots_layout.addRow(tr("Emplacement {number} :").format(number=number), edit)
        _mute_labels(slots_layout)
        _align_labels(self.form_layout, slots_layout)
        self.slots_box = QWidget()
        box_layout = QVBoxLayout(self.slots_box)
        box_layout.setContentsMargins(0, 4, 0, 0)
        box_layout.setSpacing(10)
        box_layout.addWidget(section_title(tr("Emplacements vidéo")))
        if len(project.titles) > _SLOTS_SHOWN:
            scroll = QScrollArea()
            scroll.setFrameShape(QFrame.Shape.NoFrame)
            scroll.setWidgetResizable(True)
            scroll.setWidget(slots)
            # the fields on the background of the dialog, not on that of a list
            scroll.viewport().setAutoFillBackground(False)
            slots.setAutoFillBackground(False)
            row = self.name_edit.sizeHint().height() + slots_layout.verticalSpacing()
            scroll.setMinimumHeight(_SLOTS_SHOWN * row)
            box_layout.addWidget(scroll)
        else:
            box_layout.addWidget(slots)
        self.slots_box.setVisible(bool(project.titles))

        note = label(
            tr(
                "Le modèle garde les menus, avec leurs images et leur musique. Les vidéos, les "
                "sous-titres, les chapitres et les menus pop-up n'en font pas partie : chaque "
                "titre devient un emplacement à remplir."
            ),
            "muted",
        )
        note.setWordWrap(True)
        self._build(self.slots_box, note)

    def form(self) -> TemplateForm:
        name, description = self.values()
        slots = tuple(" ".join(edit.text().split()) for edit in self.slot_edits)
        return TemplateForm(name=name, description=description, slot_names=slots)

    def _check_name(self, *_args: object) -> None:
        taken = self._name_taken()
        self.warning.setText(tr("Un modèle porte déjà ce nom : il sera remplacé.") if taken else "")
        self.warning.setVisible(taken)
        self.accept_button.setText(tr("Remplacer") if taken else tr("Enregistrer le modèle"))
        self.accept_button.setEnabled(bool(self.values()[0]))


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
