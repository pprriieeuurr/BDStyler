"""The "Preferences" dialog: folder of ffmpeg and ffprobe, and what BDStyler finds there; the
folder proposed for the compiled discs and whether an ISO image is made of them; the main color of
the interface, its title bar and its language.

The folder of ffmpeg is checked by running the tools (version, libx264 encoder): when the dialog
opens, after "Browse…", when leaving the field and on "Check". Accepting applies it at once to the
whole of BDStyler (analysis, compilation) and saves it in the user's preferences. The folder of the
discs may be missing for now (a drive that is unplugged): a note says so, and it is kept.

The main color and the title bar are saved for the window to take them: the color once the
dialog is accepted (:meth:`~bdstyler.gui.main_window.MainWindow.edit_preferences`), the title
bar at the next startup. The interface language is saved for the next startup too: texts are
translated when the windows are created (:mod:`bdstyler.i18n`).
"""

from __future__ import annotations

import os
import sys
from collections.abc import Callable, Sequence
from pathlib import Path

from PySide6.QtCore import QEvent, Qt
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialogButtonBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from bdstyler.core.settings import (
    APPEARANCES,
    SettingsStore,
    ToolInfo,
    inspect_tools,
    locate_tools_dir,
)
from bdstyler.files import folder_found
from bdstyler.i18n import (
    available_languages,
    current_language,
    language_name,
    tr,
    tr_noop,
)

from .design import icons
from .design.accent import AccentPicker
from .design.appearance import APPEARANCE_NAMES
from .design.dialog import ShellDialog
from .design.style_dialogs import (
    add_footer_box,
    grow_to_content,
    section_title,
    size_to_content,
)
from .design.tokens import current
from .design.widgets import label, separator
from .qt_utils import plain_tooltip
from .screen_fit import FitScrollArea
from .start_folders import DOCUMENTS, VIDEOS, dialog_start

__all__ = ["PreferencesDialog", "describe_tool"]

#: Runs the tools found with this folder (``None``: those of the PATH) and says what they are worth.
Inspector = Callable[[Path | None], Sequence[ToolInfo]]

_EXPLANATION = tr_noop(  # translated when displayed
    "Indiquez le dossier de ffmpeg (avec libx264) et de ffprobe, ou laissez vide pour employer "
    "ceux du PATH."
)
#: The rest of it, in the tooltip of the sentence and of the field.
_EXPLANATION_MORE = tr_noop(
    "BDStyler les emploie pour analyser et encoder les vidéos. Le dossier d'une archive "
    "décompressée suffit : son sous-dossier « bin » est trouvé d'office."
)
_MIN_WIDTH = 660
#: Width of the box of a check box and of the room after it: its note starts under its text.
_CHECK_INDENT = 24


def describe_tool(info: ToolInfo) -> str:
    """A status line for a tool: ✓ usable, ✗ otherwise (and why)."""
    if info.path is None:
        problem = info.problem or tr("introuvable")
        return tr("✗ {tool} : {problem}").format(tool=info.name, problem=problem)
    tool = f"{info.name} {info.version}" if info.version else info.name
    if info.problem is not None:
        return tr("✗ {tool} : {problem} — {path}").format(
            tool=tool, problem=info.problem, path=info.path
        )
    if info.libx264:
        return tr("✓ {tool}, avec libx264 — {path}").format(tool=tool, path=info.path)
    return f"✓ {tool} — {info.path}"


class PreferencesDialog(ShellDialog):
    """The user's preferences; "OK" applies and saves them."""

    def __init__(
        self,
        store: SettingsStore,
        parent: QWidget | None = None,
        *,
        inspect: Inspector = inspect_tools,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("Préférences"))
        self.setMinimumWidth(_MIN_WIDTH)
        self._store = store
        self._inspect = inspect
        self.tools: list[ToolInfo] = []
        # Extension points: replaced by the tests to avoid modal dialogs.
        self.report_error: Callable[[str, str], None] = self._show_error_box
        self.choose_folder: Callable[[str], str] = self._choose_folder_box
        self.choose_output: Callable[[str], str] = self._choose_output_box
        # Everything but the buttons: it scrolls where the screen is too short (screen_fit).
        content = QWidget()
        body = QVBoxLayout(content)
        body.setContentsMargins(24, 18, 24, 18)
        body.setSpacing(10)
        self._content_layout = body
        self.body_layout.setContentsMargins(0, 0, 0, 0)
        self.scroll_area = FitScrollArea(content)
        self.body_layout.addWidget(self.scroll_area)

        # ------------------------------------------------------------ ffmpeg
        explanation = label(tr(_EXPLANATION), "muted")
        explanation.setWordWrap(True)
        folder = store.settings.tools_dir
        self.folder_edit = QLineEdit(str(folder) if folder is not None else "")
        # the heading of the section is a widget of its own: its words are given to the field
        self.folder_edit.setAccessibleName(tr("Dossier de ffmpeg et ffprobe"))
        self.folder_edit.setPlaceholderText(tr("Vide : ffmpeg et ffprobe du PATH"))
        self.folder_edit.setClearButtonEnabled(True)
        self.folder_edit.editingFinished.connect(self.refresh)
        more = plain_tooltip(tr(_EXPLANATION_MORE))
        explanation.setToolTip(more)
        self.folder_edit.setToolTip(more)
        browse = self._secondary_button(tr("Parcourir…"), "folder")
        browse.clicked.connect(self.browse)
        check = self._secondary_button(tr("Vérifier"), "analyze")
        check.clicked.connect(self.refresh)
        row = QHBoxLayout()
        row.setSpacing(8)
        row.addWidget(self.folder_edit, 1)
        row.addWidget(browse)
        row.addWidget(check)
        self.status_label = QLabel()
        self.status_label.setTextFormat(Qt.TextFormat.PlainText)
        self.status_label.setWordWrap(True)
        self.status_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        # The box around the status, not a padding of the label: a wrapped label with a
        # padding of the style sheet would be given too little height.
        self._status_box = QFrame()
        self._status_box.setObjectName("toolStatus")
        status_layout = QVBoxLayout(self._status_box)
        status_layout.setContentsMargins(12, 9, 12, 9)
        status_layout.addWidget(self.status_label)
        body.addWidget(section_title(tr("Dossier de ffmpeg et ffprobe")))
        body.addWidget(explanation)
        body.addLayout(row)
        body.addWidget(self._status_box)

        # ------------------------------------------------------ compiled discs
        kept = store.settings.output_dir
        #: The folder proposed for the compiled discs; empty: next to their project.
        self.output_edit = QLineEdit(str(kept) if kept is not None else "")
        self.output_edit.setPlaceholderText(tr("Vide : à côté du projet (sinon dans « Vidéos »)"))
        self.output_edit.setClearButtonEnabled(True)
        # whether the folder is there is looked at once it is typed, not at each letter
        self.output_edit.textChanged.connect(lambda _text: self._check_output(found=False))
        self.output_edit.editingFinished.connect(self._check_output)
        output_browse = self._secondary_button(tr("Parcourir…"), "folder")
        output_browse.clicked.connect(self.browse_output)
        output_row = QHBoxLayout()
        output_row.setSpacing(8)
        output_row.addWidget(self.output_edit, 1)
        output_row.addWidget(output_browse)
        #: What is wrong with that folder, if anything.
        self.output_note = label("", "muted")
        self.output_note.setTextFormat(Qt.TextFormat.PlainText)
        self.output_note.setWordWrap(True)
        #: "Also create an ISO image", as the "Compile disc" dialog opens.
        self.compile_iso_check = QCheckBox(
            tr("Créer aussi une image ISO (UDF 2.50, relue et vérifiée)")
        )
        self.compile_iso_check.setChecked(store.settings.compile_iso)
        self._add_separator()
        body.addWidget(section_title(tr("Disques compilés")))
        output_label = label(tr("Dossier proposé pour les nouveaux disques :"), "muted")
        output_label.setBuddy(self.output_edit)  # what a screen reader calls the field
        body.addWidget(output_label)
        body.addLayout(output_row)
        body.addWidget(self.output_note)
        body.addWidget(self.compile_iso_check)

        # --------------------------------------------------------- interface
        #: Dark, light or the system's.
        self.appearance_combo = QComboBox()
        for appearance in APPEARANCES:
            self.appearance_combo.addItem(tr(APPEARANCE_NAMES[appearance]), appearance)
        self.appearance_combo.setCurrentIndex(
            max(self.appearance_combo.findData(store.settings.chosen_appearance()), 0)
        )
        #: The main color of the interface.
        self.accent_picker = AccentPicker(store.settings.chosen_accent())
        #: The title bar of the system instead of BDStyler's own.
        self.system_title_bar_check = QCheckBox(tr("Utiliser la barre de titre du système"))
        self.system_title_bar_check.setChecked(store.settings.system_title_bar)
        title_bar_note = label(tr("Prend effet au prochain démarrage."), "subtle")
        title_bar_note.setIndent(_CHECK_INDENT)
        if sys.platform != "win32":  # elsewhere, windows always have the system's
            self.system_title_bar_check.hide()
            title_bar_note.hide()
        grid = QGridLayout()
        grid.setHorizontalSpacing(16)
        grid.setVerticalSpacing(6)
        appearance_label = label(tr("Apparence :"), "muted")
        appearance_label.setBuddy(self.appearance_combo)  # what a screen reader calls the list
        grid.addWidget(appearance_label, 0, 0)
        grid.addWidget(self.appearance_combo, 0, 1)
        grid.addWidget(label(tr("Couleur principale :"), "muted"), 1, 0)
        grid.addWidget(self.accent_picker, 1, 1)
        grid.addWidget(self.system_title_bar_check, 2, 1)
        grid.addWidget(title_bar_note, 3, 1)
        grid.setColumnStretch(1, 1)
        self._add_separator()
        body.addWidget(section_title(tr("Interface")))
        body.addLayout(grid)

        # ---------------------------------------------------------- language
        self.language_combo = QComboBox()
        # as its heading: the name for Windows, the description for Linux and macOS, which take
        # the language shown for the name
        self.language_combo.setAccessibleName(tr("Langue de l'interface"))
        self.language_combo.setAccessibleDescription(tr("Langue de l'interface"))
        self.language_combo.addItem(tr("Automatique (langue du système)"), None)
        for language in sorted(available_languages(), key=language_name):
            self.language_combo.addItem(language_name(language), language)
        chosen = self.language_combo.findData(store.settings.language)
        self.language_combo.setCurrentIndex(max(chosen, 0))
        language_note = label(
            tr(
                "Langue actuelle : {language}. Un changement prend effet au prochain démarrage."
            ).format(language=language_name(current_language())),
            "muted",
        )
        language_note.setWordWrap(True)
        self._add_separator()
        body.addWidget(section_title(tr("Langue de l'interface")))
        body.addWidget(self.language_combo)
        body.addWidget(language_note)
        body.addStretch(1)

        self.buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        self.buttons.button(QDialogButtonBox.StandardButton.Ok).setProperty("variant", "primary")
        cancel = self.buttons.button(QDialogButtonBox.StandardButton.Cancel)
        cancel.setProperty("variant", "secondary")
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        add_footer_box(self, self.buttons)
        self._check_output()
        self.refresh()
        size_to_content(self)

    # ------------------------------------------------------------------ state
    def chosen_dir(self) -> Path | None:
        """Folder typed in; ``None``: those of the PATH."""
        text = self.folder_edit.text().strip()
        return Path(text) if text else None

    def chosen_language(self) -> str | None:
        """Chosen language; ``None``: the system's."""
        data = self.language_combo.currentData()
        return data if isinstance(data, str) else None

    def chosen_appearance(self) -> str:
        """Chosen appearance: one of :data:`~bdstyler.core.settings.APPEARANCES`."""
        data = self.appearance_combo.currentData()
        return data if isinstance(data, str) else APPEARANCES[0]

    def chosen_system_title_bar(self) -> bool:
        """Whether the title bar of the system is asked for."""
        return self.system_title_bar_check.isChecked()

    def chosen_output_dir(self) -> Path | None:
        """The folder typed in for the discs; ``None``: next to their project."""
        text = self.output_edit.text().strip()
        # not Path.expanduser, which raises for a "~name" that it cannot find
        return Path(os.path.expanduser(text)) if text else None

    def refresh(self) -> None:
        """Checks the typed folder and shows what BDStyler finds there."""
        folder = self.chosen_dir()
        self._update_ok()
        if folder is not None and not folder.is_dir():
            self.tools = []
            self._show_status(
                tr("✗ Ce dossier n'existe pas : {folder}").format(folder=folder), problem=True
            )
            return
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            self.tools = list(self._inspect(folder))
        finally:
            QApplication.restoreOverrideCursor()
        self._show_status(
            "\n".join(describe_tool(info) for info in self.tools),
            problem=not all(info.usable for info in self.tools),
        )

    def browse(self) -> None:
        typed = os.path.expanduser(self.folder_edit.text().strip())
        start = dialog_start(DOCUMENTS, Path.home(), current=typed)
        chosen = self.choose_folder(start)
        if chosen:
            self.folder_edit.setText(str(locate_tools_dir(Path(chosen))))
            self.refresh()

    def browse_output(self) -> None:
        typed = os.path.expanduser(self.output_edit.text().strip())
        start = dialog_start(VIDEOS, Path.home(), current=typed)
        chosen = self.choose_output(start)
        if chosen:
            self.output_edit.setText(str(Path(chosen)))
            self._check_output()

    def _check_output(self, *, found: bool = True) -> None:
        """Says what is wrong with the folder typed in for the discs, if anything; ``found``: looks
        also whether it is there.
        """
        folder = self.chosen_output_dir()
        problem = ""
        if folder is not None and not folder.is_absolute():
            problem = tr("Indiquez un chemin complet.")
        elif found and folder is not None and not folder_found(folder):
            problem = tr(
                "Ce dossier est introuvable : tant qu'il manque, les disques sont proposés à côté "
                "de leur projet."
            )
        self.output_note.setText(problem)
        self.output_note.setVisible(bool(problem))
        self._update_ok()

    def _update_ok(self) -> None:
        """Enables "OK" with a folder of ffmpeg that is there and a complete path for the discs."""
        tools = self.chosen_dir()
        output = self.chosen_output_dir()
        buttons = getattr(self, "buttons", None)
        if buttons is None:  # the fields are filled before the buttons are made
            return
        buttons.button(QDialogButtonBox.StandardButton.Ok).setEnabled(
            (tools is None or tools.is_dir()) and (output is None or output.is_absolute())
        )

    # ------------------------------------------------------------- validation
    def accept(self) -> None:
        folder = self.chosen_dir()
        if folder is not None and not folder.is_dir():
            self.refresh()
            return
        output = self.chosen_output_dir()
        if output is not None and not output.is_absolute():
            self._check_output()
            return
        error = self._store.set_tools_dir(folder)
        if output != self._store.settings.output_dir:
            error = self._store.set_output_dir(output) or error
        if self.compile_iso_check.isChecked() != self._store.settings.compile_iso:
            error = self._store.set_compile_iso(self.compile_iso_check.isChecked()) or error
        if self.chosen_language() != self._store.settings.language:
            error = self._store.set_language(self.chosen_language()) or error
        if self.chosen_appearance() != self._store.settings.chosen_appearance():
            error = self._store.set_appearance(self.chosen_appearance()) or error
        if self.accent_picker.value() != self._store.settings.chosen_accent():
            error = self._store.set_accent(self.accent_picker.value()) or error
        if self.chosen_system_title_bar() != self._store.settings.system_title_bar:
            error = self._store.set_system_title_bar(self.chosen_system_title_bar()) or error
        if error is not None:  # applied for the session, even if the file could not be written
            self.report_error(tr("Préférences"), error)
        super().accept()

    # ------------------------------------------------------------- layout
    def _add_separator(self) -> None:
        self._content_layout.addSpacing(4)
        self._content_layout.addWidget(separator())
        self._content_layout.addSpacing(4)

    @staticmethod
    def _secondary_button(text: str, icon_name: str) -> QPushButton:
        button = QPushButton(icons.themed_icon(icon_name, current()), text)
        button.setProperty("variant", "secondary")
        return button

    def _show_status(self, text: str, *, problem: bool) -> None:
        """What was found, its box edged in amber when something is missing."""
        self.status_label.setText(text)
        self._status_box.setProperty("problem", problem)
        style = self._status_box.style()
        style.unpolish(self._status_box)
        style.polish(self._status_box)

    def event(self, event: QEvent) -> bool:
        handled = super().event(event)
        # a longer status (a folder chosen) asks for more room than the dialog opened with
        if event.type() == QEvent.Type.LayoutRequest and self.isVisible():
            grow_to_content(self)
        return handled

    # ------------------------------------------------------------- dialogs
    def _choose_folder_box(self, start: str) -> str:
        return QFileDialog.getExistingDirectory(self, tr("Dossier de ffmpeg et ffprobe"), start)

    def _choose_output_box(self, start: str) -> str:
        return QFileDialog.getExistingDirectory(self, tr("Dossier des disques compilés"), start)

    def _show_error_box(self, title: str, text: str) -> None:
        QMessageBox.warning(self, title, text)
