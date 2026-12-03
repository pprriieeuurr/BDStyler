"""Boîte « Préférences » : dossier de ffmpeg et ffprobe, et ce que BDStyler y trouve ; langue.

Le dossier est vérifié en lançant les outils (version, encodeur libx264) : à l'ouverture de la
boîte, après « Parcourir… », à la sortie du champ et sur « Vérifier ». Valider l'applique aussitôt à
tout BDStyler (analyse, compilation) et l'enregistre dans les préférences de l'utilisateur.

La langue de l'interface, elle, est enregistrée pour le prochain démarrage : les textes sont
traduits à la création des fenêtres (:mod:`bdstyler.i18n`).
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication,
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
    QVBoxLayout,
    QWidget,
)

from bdstyler.core.settings import SettingsStore, ToolInfo, inspect_tools, locate_tools_dir
from bdstyler.i18n import (
    available_languages,
    current_language,
    language_name,
    tr,
    tr_noop,
)

__all__ = ["PreferencesDialog", "describe_tool"]

#: Lance les outils trouvés avec ce dossier (``None`` : ceux du PATH) et dit ce qu'ils valent.
Inspector = Callable[[Path | None], Sequence[ToolInfo]]

_EXPLANATION = tr_noop(  # traduit à l'affichage
    "BDStyler emploie ffmpeg et ffprobe pour analyser et encoder les vidéos ; ffmpeg doit avoir "
    "l'encodeur libx264. Indiquez le dossier qui les contient (celui d'une archive décompressée "
    "suffit : son sous-dossier « bin » est trouvé d'office), ou laissez vide pour employer ceux du "
    "PATH."
)


def describe_tool(info: ToolInfo) -> str:
    """Une ligne d'état pour un outil : ✓ utilisable, ✗ sinon (et pourquoi)."""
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
    """Préférences de l'utilisateur ; « OK » les applique et les enregistre."""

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
        # Points d'extension : remplacés par les tests pour éviter les boîtes modales.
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
        layout.addWidget(language_group)
        layout.addStretch(1)
        layout.addWidget(self.buttons)
        self.refresh()

    # ------------------------------------------------------------------ état
    def chosen_dir(self) -> Path | None:
        """Dossier saisi ; ``None`` : ceux du PATH."""
        text = self.folder_edit.text().strip()
        return Path(text) if text else None

    def chosen_language(self) -> str | None:
        """Langue choisie ; ``None`` : celle du système."""
        data = self.language_combo.currentData()
        return data if isinstance(data, str) else None

    def refresh(self) -> None:
        """Vérifie le dossier saisi et affiche ce que BDStyler y trouve."""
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
        if error is not None:  # appliqué pour la session, même si le fichier n'a pu être écrit
            self.report_error(tr("Préférences"), error)
        super().accept()

    # ------------------------------------------------------------- boîtes
    def _choose_folder_box(self, start: str) -> str:
        return QFileDialog.getExistingDirectory(self, tr("Dossier de ffmpeg et ffprobe"), start)

    def _show_error_box(self, title: str, text: str) -> None:
        QMessageBox.warning(self, title, text)
