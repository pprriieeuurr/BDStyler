"""The "Preferences" dialog: folder of ffmpeg and ffprobe, and what BDStyler finds there; the
interface (modern or legacy), the main color of the modern one, and the language.

The folder is checked by running the tools (version, libx264 encoder): when the dialog opens,
after "Browse…", when leaving the field and on "Check". Accepting applies it at once to the
whole of BDStyler (analysis, compilation) and saves it in the user's preferences.

The interface chosen is saved too; the window that opened the dialog switches to it at once
(:meth:`~bdstyler.gui.main_window.MainWindow.edit_preferences`), and the modern one takes the
main color at once. The interface language is saved for the next startup: texts are translated
when the windows are created (:mod:`bdstyler.i18n`).
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QRadioButton,
    QVBoxLayout,
    QWidget,
)

from bdstyler.core.settings import (
    LEGACY_INTERFACE,
    MODERN_INTERFACE,
    SettingsStore,
    ToolInfo,
    inspect_tools,
    locate_tools_dir,
)
from bdstyler.i18n import (
    available_languages,
    current_language,
    language_name,
    tr,
    tr_noop,
)

from .modern.accent import AccentPicker

__all__ = ["PreferencesDialog", "describe_tool"]

#: Runs the tools found with this folder (``None``: those of the PATH) and says what they are worth.
Inspector = Callable[[Path | None], Sequence[ToolInfo]]

_EXPLANATION = tr_noop(  # translated when displayed
    "BDStyler emploie ffmpeg et ffprobe pour analyser et encoder les vidéos ; ffmpeg doit avoir "
    "l'encodeur libx264. Indiquez le dossier qui les contient (celui d'une archive décompressée "
    "suffit : son sous-dossier « bin » est trouvé d'office), ou laissez vide pour employer ceux du "
    "PATH."
)


#: The choices of interface: key, name, what it looks like (translated when displayed).
_INTERFACES = (
    (
        MODERN_INTERFACE,
        tr_noop("Moderne"),
        tr_noop("Un ruban à onglets, les menus en vignettes, comme dans une suite bureautique."),
    ),
    (
        LEGACY_INTERFACE,
        tr_noop("Classique (legacy)"),
        tr_noop("Une barre de menus, des barres d'outils et des panneaux, comme auparavant."),
    ),
)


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


class PreferencesDialog(QDialog):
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
        self.setMinimumWidth(620)
        self._store = store
        self._inspect = inspect
        self.tools: list[ToolInfo] = []
        # Extension points: replaced by the tests to avoid modal dialogs.
        self.report_error: Callable[[str, str], None] = self._show_error_box
        self.choose_folder: Callable[[str], str] = self._choose_folder_box

        explanation = QLabel(tr(_EXPLANATION))
        explanation.setWordWrap(True)
        current = store.settings.tools_dir
        self.folder_edit = QLineEdit(str(current) if current is not None else "")
        self.folder_edit.setPlaceholderText(tr("Vide : ffmpeg et ffprobe du PATH"))
        self.folder_edit.setClearButtonEnabled(True)
        self.folder_edit.editingFinished.connect(self.refresh)
        browse = QPushButton(tr("Parcourir…"))
        browse.clicked.connect(self.browse)
        check = QPushButton(tr("Vérifier"))
        check.clicked.connect(self.refresh)
        row = QHBoxLayout()
        row.addWidget(self.folder_edit, 1)
        row.addWidget(browse)
        row.addWidget(check)
        self.status_label = QLabel()
        self.status_label.setTextFormat(Qt.TextFormat.PlainText)
        self.status_label.setWordWrap(True)
        self.status_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)

        group = QGroupBox(tr("Dossier de ffmpeg et ffprobe"))
        inner = QVBoxLayout(group)
        inner.addWidget(explanation)
        inner.addLayout(row)
        inner.addWidget(self.status_label)

        interface_group = QGroupBox(tr("Interface"))
        interface_layout = QVBoxLayout(interface_group)
        self.interface_buttons = QButtonGroup(self)
        self.interface_radios: dict[str, QRadioButton] = {}
        #: The main color of the modern interface.
        self.accent_picker = AccentPicker(store.settings.chosen_accent())
        accent_row = QWidget()
        accent_layout = QHBoxLayout(accent_row)
        accent_layout.setContentsMargins(24, 0, 0, 4)
        accent_layout.addWidget(QLabel(tr("Couleur principale :")))
        accent_layout.addWidget(self.accent_picker, 1)
        for key, name, description in _INTERFACES:
            radio = QRadioButton(tr(name))
            note = QLabel(tr(description))
            note.setWordWrap(True)
            note.setEnabled(False)
            note.setIndent(24)
            self.interface_buttons.addButton(radio)
            self.interface_radios[key] = radio
            interface_layout.addWidget(radio)
            interface_layout.addWidget(note)
            if key == MODERN_INTERFACE:
                interface_layout.addWidget(accent_row)
        # The color is that of the modern interface only.
        self.interface_radios[MODERN_INTERFACE].toggled.connect(accent_row.setEnabled)
        self.interface_radios[store.settings.chosen_interface()].setChecked(True)
        accent_row.setEnabled(self.interface_radios[MODERN_INTERFACE].isChecked())

        self.language_combo = QComboBox()
        self.language_combo.addItem(tr("Automatique (langue du système)"), None)
        for language in sorted(available_languages(), key=language_name):
            self.language_combo.addItem(language_name(language), language)
        chosen = self.language_combo.findData(store.settings.language)
        self.language_combo.setCurrentIndex(max(chosen, 0))
        language_note = QLabel(
            tr(
                "Langue actuelle : {language}. Un changement prend effet au prochain démarrage."
            ).format(language=language_name(current_language()))
        )
        language_note.setWordWrap(True)
        language_group = QGroupBox(tr("Langue de l'interface"))
        language_layout = QVBoxLayout(language_group)
        language_layout.addWidget(self.language_combo)
        language_layout.addWidget(language_note)

        self.buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        layout = QVBoxLayout(self)
        layout.addWidget(group)
        layout.addWidget(interface_group)
        layout.addWidget(language_group)
        layout.addStretch(1)
        layout.addWidget(self.buttons)
        self.refresh()

    # ------------------------------------------------------------------ state
    def chosen_dir(self) -> Path | None:
        """Folder typed in; ``None``: those of the PATH."""
        text = self.folder_edit.text().strip()
        return Path(text) if text else None

    def chosen_language(self) -> str | None:
        """Chosen language; ``None``: the system's."""
        data = self.language_combo.currentData()
        return data if isinstance(data, str) else None

    def chosen_interface(self) -> str:
        """The interface checked, one of :data:`~bdstyler.core.settings.INTERFACES`."""
        return next(key for key, radio in self.interface_radios.items() if radio.isChecked())

    def refresh(self) -> None:
        """Checks the typed folder and shows what BDStyler finds there."""
        folder = self.chosen_dir()
        ok = self.buttons.button(QDialogButtonBox.StandardButton.Ok)
        if folder is not None and not folder.is_dir():
            self.tools = []
            self.status_label.setText(
                tr("✗ Ce dossier n'existe pas : {folder}").format(folder=folder)
            )
            ok.setEnabled(False)
            return
        ok.setEnabled(True)
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            self.tools = list(self._inspect(folder))
        finally:
            QApplication.restoreOverrideCursor()
        self.status_label.setText("\n".join(describe_tool(info) for info in self.tools))

    def browse(self) -> None:
        start = self.folder_edit.text().strip() or str(Path.home())
        chosen = self.choose_folder(start)
        if chosen:
            self.folder_edit.setText(str(locate_tools_dir(Path(chosen))))
            self.refresh()

    # ------------------------------------------------------------- validation
    def accept(self) -> None:
        folder = self.chosen_dir()
        if folder is not None and not folder.is_dir():
            self.refresh()
            return
        error = self._store.set_tools_dir(folder)
        if self.chosen_language() != self._store.settings.language:
            error = self._store.set_language(self.chosen_language()) or error
        if self.chosen_interface() != self._store.settings.chosen_interface():
            error = self._store.set_interface(self.chosen_interface()) or error
        if self.accent_picker.value() != self._store.settings.chosen_accent():
            error = self._store.set_accent(self.accent_picker.value()) or error
        if error is not None:  # applied for the session, even if the file could not be written
            self.report_error(tr("Préférences"), error)
        super().accept()

    # ------------------------------------------------------------- dialogs
    def _choose_folder_box(self, start: str) -> str:
        return QFileDialog.getExistingDirectory(self, tr("Dossier de ffmpeg et ffprobe"), start)

    def _show_error_box(self, title: str, text: str) -> None:
        QMessageBox.warning(self, title, text)
