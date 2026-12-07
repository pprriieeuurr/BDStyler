"""The dialogs that name a template of the user: when it is made from the project (File → Save as
template), and when it is renamed. They only ask; the window does the work
(:mod:`bdstyler.gui.template_files`).
"""

from __future__ import annotations

from collections.abc import Collection
from dataclasses import dataclass

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QFrame,
    QGroupBox,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from bdstyler.core.user_templates import MAX_NAME, name_key
from bdstyler.i18n import tr
from bdstyler.models import Project

__all__ = ["RenameTemplateDialog", "SaveTemplateDialog", "TemplateForm"]

#: Video slots shown without scrolling.
_SLOTS_SHOWN = 6


@dataclass(frozen=True, slots=True)
class TemplateForm:
    """What the user typed to make a template."""

    name: str
    description: str
    slot_names: tuple[str, ...]  # one for each title of the project, in their order


class _NameDialog(QDialog):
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
        self.setMinimumWidth(460)

        self.name_edit = QLineEdit(name)
        self.name_edit.setMaxLength(MAX_NAME)
        self.description_edit = QPlainTextEdit(description)
        self.description_edit.setTabChangesFocus(True)
        lines = self.description_edit.fontMetrics().lineSpacing()
        self.description_edit.setFixedHeight(4 * lines)
        self.form_layout = QFormLayout()
        self.form_layout.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        self.form_layout.addRow(tr("&Nom :"), self.name_edit)
        self.form_layout.addRow(tr("&Description :"), self.description_edit)

        #: Says why the name will not do, or what it will replace.
        self.warning = QLabel()
        self.warning.setWordWrap(True)
        self.warning.setTextFormat(Qt.TextFormat.PlainText)

        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        self.accept_button = self.buttons.addButton("", QDialogButtonBox.ButtonRole.AcceptRole)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)

    def _build(self, *extra: QWidget) -> None:
        """Lays the dialog out, ``extra`` widgets below the name and the description."""
        layout = QVBoxLayout(self)
        layout.addLayout(self.form_layout)
        for widget in extra:
            layout.addWidget(widget)
        layout.addWidget(self.warning)
        layout.addStretch(1)
        layout.addWidget(self.buttons)
        # Enter in the name accepts: said once the button is in the dialog, or it would cancel.
        self.accept_button.setDefault(True)
        self.buttons.button(QDialogButtonBox.StandardButton.Cancel).setAutoDefault(False)
        self.name_edit.textChanged.connect(self._check_name)
        self.name_edit.selectAll()
        self.name_edit.setFocus()
        self._check_name()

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
        slots_layout = QFormLayout(slots)
        slots_layout.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        for number, title in enumerate(project.titles, start=1):
            edit = QLineEdit(title.name)
            self.slot_edits.append(edit)
            slots_layout.addRow(tr("Emplacement {number} :").format(number=number), edit)
        self.slots_box = QGroupBox(tr("Emplacements vidéo"))
        box_layout = QVBoxLayout(self.slots_box)
        if len(project.titles) > _SLOTS_SHOWN:
            scroll = QScrollArea()
            scroll.setFrameShape(QFrame.Shape.NoFrame)
            scroll.setWidgetResizable(True)
            scroll.setWidget(slots)
            row = self.name_edit.sizeHint().height() + 6
            scroll.setMinimumHeight(_SLOTS_SHOWN * row)
            box_layout.addWidget(scroll)
        else:
            box_layout.addWidget(slots)
        self.slots_box.setVisible(bool(project.titles))

        note = QLabel(
            tr(
                "Le modèle garde les menus, avec leurs images et leur musique. Les vidéos, les "
                "sous-titres et les chapitres n'en font pas partie : chaque titre devient un "
                "emplacement à remplir."
            )
        )
        note.setWordWrap(True)
        note.setEnabled(False)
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
