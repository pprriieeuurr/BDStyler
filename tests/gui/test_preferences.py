"""The "Preferences" dialog: state of the tools, nonexistent folder, bin subfolder, application,
main color, title bar, interface language.
"""

from __future__ import annotations

import os
import sys
from collections.abc import Sequence
from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication, QDialog, QDialogButtonBox, QLabel

from bdstyler.core.settings import (
    LEGACY_INTERFACE,
    Settings,
    SettingsStore,
    ToolInfo,
    read_settings,
    write_settings,
)
from bdstyler.gui import preferences_dialog
from bdstyler.gui.preferences_dialog import PreferencesDialog, describe_tool


class FakeInspector:
    """Replaces the start of ffmpeg and ffprobe; remembers the inspected folders."""

    def __init__(self) -> None:
        self.calls: list[Path | None] = []

    def __call__(self, folder: Path | None) -> Sequence[ToolInfo]:
        self.calls.append(folder)
        return [
            ToolInfo("ffmpeg", Path("outils") / "ffmpeg", "7.1", libx264=True),
            ToolInfo("ffprobe", problem="introuvable"),
        ]


@pytest.fixture
def inspector() -> FakeInspector:
    return FakeInspector()


def ok_button(dialog: PreferencesDialog) -> bool:
    return dialog.buttons.button(QDialogButtonBox.StandardButton.Ok).isEnabled()


def test_describe_tool() -> None:
    assert describe_tool(ToolInfo("ffprobe", problem="introuvable")) == "✗ ffprobe : introuvable"
    assert describe_tool(ToolInfo("ffprobe", Path("p"), "7.1")) == f"✓ ffprobe 7.1 — {Path('p')}"
    broken = ToolInfo("ffmpeg", Path("f"), "6.0", libx264=False, problem="sans libx264")
    assert describe_tool(broken) == f"✗ ffmpeg 6.0 : sans libx264 — {Path('f')}"


def test_the_tools_are_shown_at_opening(qapp: QApplication, inspector: FakeInspector) -> None:
    dialog = PreferencesDialog(SettingsStore(environ={"PATH": ""}), inspect=inspector)
    assert inspector.calls == [None]
    assert dialog.status_label.text() == (
        f"✓ ffmpeg 7.1, avec libx264 — {Path('outils') / 'ffmpeg'}\n✗ ffprobe : introuvable"
    )
    assert dialog.folder_edit.text() == "" and ok_button(dialog)


def test_the_field_comes_after_one_sentence_the_rest_is_in_the_tooltips(
    qapp: QApplication, inspector: FakeInspector
) -> None:
    dialog = PreferencesDialog(SettingsStore(environ={"PATH": ""}), inspect=inspector)
    texts = [label.text() for label in dialog.findChildren(QLabel)]
    (explanation,) = [text for text in texts if "libx264" in text and "PATH" in text]
    assert explanation.startswith("Indiquez le dossier de ffmpeg")
    assert "sous-dossier « bin »" in dialog.folder_edit.toolTip()
    assert "bin" not in explanation


def test_a_folder_that_does_not_exist_blocks_ok(
    qapp: QApplication, inspector: FakeInspector, tmp_path: Path
) -> None:
    dialog = PreferencesDialog(SettingsStore(environ={"PATH": ""}), inspect=inspector)
    dialog.folder_edit.setText(str(tmp_path / "absent"))
    dialog.refresh()
    assert "n'existe pas" in dialog.status_label.text() and not ok_button(dialog)
    assert inspector.calls == [None]  # nothing was started


def test_browse_finds_the_bin_subfolder(
    qapp: QApplication, inspector: FakeInspector, tmp_path: Path
) -> None:
    bin_dir = tmp_path / "ffmpeg-7.1" / "bin"
    bin_dir.mkdir(parents=True)
    tool = bin_dir / ("ffmpeg.exe" if sys.platform == "win32" else "ffmpeg")
    tool.write_bytes(b"x")
    tool.chmod(0o755)
    dialog = PreferencesDialog(SettingsStore(environ={"PATH": ""}), inspect=inspector)
    dialog.choose_folder = lambda start: str(tmp_path / "ffmpeg-7.1")
    dialog.browse()
    assert dialog.folder_edit.text() == str(bin_dir)
    assert inspector.calls == [None, bin_dir]


def test_ok_applies_and_saves_the_folder(
    qapp: QApplication, inspector: FakeInspector, tmp_path: Path
) -> None:
    environ = {"PATH": "système"}
    store = SettingsStore(tmp_path / "settings.json", environ=environ)
    dialog = PreferencesDialog(store, inspect=inspector)
    folder = tmp_path / "outils"
    folder.mkdir()
    dialog.folder_edit.setText(str(folder))
    dialog.accept()
    assert dialog.result() == QDialog.DialogCode.Accepted
    assert environ["PATH"].split(os.pathsep) == [str(folder), "système"]
    assert read_settings(tmp_path / "settings.json").tools_dir == folder

    again = PreferencesDialog(store, inspect=inspector)
    assert again.folder_edit.text() == str(folder)
    again.folder_edit.clear()  # empty: back to the tools of the PATH
    again.accept()
    assert environ["PATH"] == "système"
    assert read_settings(tmp_path / "settings.json").tools_dir is None


def test_a_write_failure_is_reported(
    qapp: QApplication, inspector: FakeInspector, tmp_path: Path
) -> None:
    blocked = tmp_path / "settings.json"
    blocked.mkdir()
    dialog = PreferencesDialog(SettingsStore(blocked, environ={"PATH": ""}), inspect=inspector)
    errors: list[str] = []
    dialog.report_error = lambda title, text: errors.append(text)
    dialog.accept()
    assert len(errors) == 1 and errors[0].startswith("Préférences non enregistrées")
    assert dialog.result() == QDialog.DialogCode.Accepted


def test_the_main_color(qapp: QApplication, inspector: FakeInspector, tmp_path: Path) -> None:
    path = tmp_path / "settings.json"
    store = SettingsStore(path, environ={"PATH": ""})
    dialog = PreferencesDialog(store, inspect=inspector)
    picker = dialog.accent_picker
    assert picker.value() == "blue" and picker.swatches["blue"].isChecked()
    assert picker.own_swatch.isHidden()
    picker.swatches["green"].click()
    assert picker.value() == "green" and not picker.swatches["blue"].isChecked()
    dialog.accept()
    assert read_settings(path).accent == "green"

    again = PreferencesDialog(store, inspect=inspector)
    answers = [None, "#8040c0"]
    again.accent_picker.pick_color = lambda initial: answers.pop(0)
    again.accent_picker.other_button.click()  # given up
    assert again.accent_picker.value() == "green"
    again.accent_picker.other_button.click()
    assert again.accent_picker.value() == "#8040c0"
    assert not again.accent_picker.own_swatch.isHidden()
    assert again.accent_picker.own_swatch.isChecked()
    again.accept()
    assert read_settings(path).accent == "#8040c0"
    assert PreferencesDialog(store, inspect=inspector).accent_picker.value() == "#8040c0"


def test_the_title_bar_is_chosen_for_the_next_start(
    qapp: QApplication, inspector: FakeInspector, tmp_path: Path
) -> None:
    path = tmp_path / "settings.json"
    write_settings(Settings(interface=LEGACY_INTERFACE), path)  # as 1.x left it
    store = SettingsStore(path, environ={"PATH": ""})
    dialog = PreferencesDialog(store, inspect=inspector)
    assert not dialog.system_title_bar_check.isChecked()
    dialog.system_title_bar_check.setChecked(True)
    dialog.accept()
    settings = read_settings(path)
    assert settings.system_title_bar is True and settings.interface == LEGACY_INTERFACE

    again = PreferencesDialog(store, inspect=inspector)
    assert again.system_title_bar_check.isChecked()
    again.system_title_bar_check.setChecked(False)
    again.reject()
    assert store.settings.system_title_bar is True


def test_the_title_bar_is_offered_on_windows_only(
    qapp: QApplication, inspector: FakeInspector
) -> None:
    dialog = PreferencesDialog(SettingsStore(environ={"PATH": ""}), inspect=inspector)
    assert dialog.system_title_bar_check.isHidden() == (sys.platform != "win32")


def test_the_language_is_saved_for_the_next_start(
    qapp: QApplication, inspector: FakeInspector, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(preferences_dialog, "available_languages", lambda: ("en", "fr"))
    store = SettingsStore(tmp_path / "settings.json", environ={"PATH": ""})
    dialog = PreferencesDialog(store, inspect=inspector)
    combo = dialog.language_combo
    names = [combo.itemText(index) for index in range(combo.count())]
    assert names == ["Automatique (langue du système)", "English", "Français"]
    assert dialog.chosen_language() is None  # nothing saved: the system language
    combo.setCurrentIndex(combo.findData("en"))
    dialog.accept()
    assert read_settings(tmp_path / "settings.json").language == "en"

    again = PreferencesDialog(store, inspect=inspector)
    assert again.chosen_language() == "en"
    again.language_combo.setCurrentIndex(0)
    again.accept()
    assert read_settings(tmp_path / "settings.json").language is None
