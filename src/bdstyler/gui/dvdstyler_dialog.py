"""What the import of a DVDStyler project (:mod:`bdstyler.core.dvdstyler_import`) gave, and what
it could not convert, in a list that scrolls.
"""

from __future__ import annotations

from collections.abc import Sequence

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialogButtonBox, QLabel, QPlainTextEdit, QWidget

from bdstyler.i18n import tr

from .design.dialog import ShellDialog
from .design.style_dialogs import add_footer_box, size_to_content

__all__ = ["DvdStylerNotesDialog"]


class DvdStylerNotesDialog(ShellDialog):
    """Says what became of a DVDStyler project (``summary``) and lists the ``notes`` of what was
    not converted as it was.
    """

    def __init__(self, summary: str, notes: Sequence[str], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("Importation d'un projet DVDStyler"))
        layout = self.body_layout
        layout.setSpacing(12)
        self.summary_label = QLabel(summary)
        self.summary_label.setTextFormat(Qt.TextFormat.PlainText)  # the name of a file
        self.summary_label.setWordWrap(True)
        layout.addWidget(self.summary_label)

        self.notes_view = QPlainTextEdit("\n\n".join(f"• {note}" for note in notes))
        self.notes_view.setObjectName("importNotes")
        self.notes_view.setAccessibleName(tr("Ce qui n'a pas été repris tel quel"))
        self.notes_view.setReadOnly(True)
        self.notes_view.setTabChangesFocus(True)
        layout.addWidget(self.notes_view, 1)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        close = buttons.button(QDialogButtonBox.StandardButton.Close)
        if close is not None:
            close.setProperty("variant", "primary")
        add_footer_box(self, buttons)
        if close is not None:
            close.setDefault(True)
        self.notes_view.setVisible(bool(notes))
        if notes:
            self.setMinimumSize(560, 360)
            self.resize(760, 520)
        else:
            self.setMinimumWidth(520)
            size_to_content(self)
