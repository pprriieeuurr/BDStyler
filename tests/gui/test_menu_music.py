"""The music of a menu in its properties: chosen, shown with its length, removed, undone."""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication, QFileDialog, QGroupBox, QLabel, QMessageBox, QPushButton

from bdstyler.core import media_import
from bdstyler.encoders.ffprobe import ProbeError
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.main_window import MainWindow
from bdstyler.models import AudioStreamInfo, MediaInfo, MenuMusic, Project


@pytest.fixture
def window(qapp: QApplication, sample_project: Project) -> MainWindow:
    win = MainWindow(ProjectDocument(sample_project), restore_state=False)
    win.report_error = lambda title, text: pytest.fail(f"{title}: {text}")
    win.resize(1400, 850)
    win.show()
    scene = win.current_scene()
    assert scene is not None
    scene.clearSelection()  # nothing selected: the panel shows the menu
    qapp.processEvents()
    return win


def music_group(window: MainWindow) -> QGroupBox:
    return next(box for box in window._props.findChildren(QGroupBox) if box.title() == "Musique")


def shown(window: MainWindow) -> str:
    """What the group says of the music: the text beside "Fichier"."""
    texts = [label.text() for label in music_group(window).findChildren(QLabel)]
    (text,) = [text for text in texts if text != "Fichier"]
    return text


def button(window: MainWindow, text: str) -> QPushButton:
    return next(b for b in music_group(window).findChildren(QPushButton) if b.text() == text)


@pytest.fixture
def choose(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """The file dialog answers ``theme.mp3``, which the analysis finds 3 min 05 long."""
    path = tmp_path / "theme.mp3"
    path.write_bytes(b"mp3")
    monkeypatch.setattr(
        QFileDialog, "getOpenFileName", staticmethod(lambda *args, **kwargs: (str(path), ""))
    )
    monkeypatch.setattr(
        media_import,
        "probe_media",
        lambda found: MediaInfo(path=found, duration_ms=185_300, audio=[AudioStreamInfo(index=0)]),
    )
    return path


def test_a_menu_is_silent_until_a_music_is_chosen(window: MainWindow) -> None:
    assert shown(window) == "Aucune : le menu est silencieux."
    assert not button(window, "Retirer").isEnabled()
    assert button(window, "Choisir…").isEnabled()


def test_choosing_a_file_sets_the_music_with_its_length(window: MainWindow, choose: Path) -> None:
    button(window, "Choisir…").click()
    menu = window.document.project.menus[0]
    assert menu.music == MenuMusic(path=choose, duration_ms=185_300)
    assert shown(window) == "theme.mp3 (3:05)"
    assert button(window, "Retirer").isEnabled()
    assert window.document.undo_stack.count() == 1  # one step, the file and its length together
    assert window.document.undo_stack.undoText() == "Musique du menu"


def test_undo_and_redo_show_the_music_of_the_model(window: MainWindow, choose: Path) -> None:
    button(window, "Choisir…").click()
    stack = window.document.undo_stack
    stack.undo()
    assert window.document.project.menus[0].music is None
    assert shown(window) == "Aucune : le menu est silencieux."
    stack.redo()
    assert shown(window) == "theme.mp3 (3:05)"


def test_removing_the_music_makes_the_menu_silent_again(window: MainWindow, choose: Path) -> None:
    button(window, "Choisir…").click()
    button(window, "Retirer").click()
    assert window.document.project.menus[0].music is None
    assert shown(window) == "Aucune : le menu est silencieux."
    assert not button(window, "Retirer").isEnabled()
    window.document.undo_stack.undo()
    assert shown(window) == "theme.mp3 (3:05)"


def test_a_cancelled_dialog_changes_nothing(
    window: MainWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        QFileDialog, "getOpenFileName", staticmethod(lambda *args, **kwargs: ("", ""))
    )
    button(window, "Choisir…").click()
    assert window.document.project.menus[0].music is None
    assert window.document.undo_stack.count() == 0


def test_a_file_without_sound_is_refused_with_its_reason(
    window: MainWindow, choose: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def probe(found: Path) -> MediaInfo:
        raise ProbeError("ffprobe n'a pas pu lire « theme.mp3 »")

    said: list[str] = []
    monkeypatch.setattr(media_import, "probe_media", probe)
    monkeypatch.setattr(
        QMessageBox,
        "warning",
        staticmethod(lambda parent, title, text: said.append(f"{title} | {text}")),
    )
    button(window, "Choisir…").click()
    assert said == ["Musique du menu | ffprobe n'a pas pu lire « theme.mp3 »"]
    assert window.document.project.menus[0].music is None
    assert window.document.undo_stack.count() == 0


def test_the_music_of_another_menu_is_its_own(window: MainWindow, choose: Path) -> None:
    button(window, "Choisir…").click()
    other = window.document.project.menus[1]
    window.open_menu(other.id)
    QApplication.processEvents()
    assert shown(window) == "Aucune : le menu est silencieux."
    assert other.music is None
