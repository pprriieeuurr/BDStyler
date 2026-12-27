"""The music of a menu in its properties: chosen, shown with its length, removed, undone."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
import shiboken6
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QFileDialog, QGroupBox, QLabel, QMessageBox, QPushButton

from bdstyler.core import media_import
from bdstyler.encoders.ffprobe import ProbeError
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.main_window import MainWindow
from bdstyler.gui.properties_panel import PropertiesPanel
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
        "probe_sound",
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
    monkeypatch.setattr(media_import, "probe_sound", probe)
    monkeypatch.setattr(
        QMessageBox,
        "warning",
        staticmethod(lambda parent, title, text: said.append(f"{title} | {text}")),
    )
    button(window, "Choisir…").click()
    assert said == ["Musique du menu | ffprobe n'a pas pu lire « theme.mp3 »"]
    assert window.document.project.menus[0].music is None
    assert window.document.undo_stack.count() == 0


@pytest.mark.parametrize("fails", [False, True])
def test_the_pointer_waits_while_the_file_is_read(
    window: MainWindow, choose: Path, monkeypatch: pytest.MonkeyPatch, fails: bool
) -> None:
    pointers: list[Qt.CursorShape | None] = []

    def waiting() -> Qt.CursorShape | None:
        cursor = QApplication.overrideCursor()
        return None if cursor is None else cursor.shape()

    def probe(found: Path) -> MediaInfo:
        pointers.append(waiting())
        if fails:
            raise ProbeError("illisible")
        return MediaInfo(path=found, duration_ms=1000, audio=[AudioStreamInfo(index=0)])

    monkeypatch.setattr(media_import, "probe_sound", probe)
    monkeypatch.setattr(
        QMessageBox, "warning", staticmethod(lambda *args: pointers.append(waiting()))
    )
    button(window, "Choisir…").click()
    assert pointers == [Qt.CursorShape.WaitCursor] + ([None] if fails else [])
    assert waiting() is None


def test_the_music_of_another_menu_is_its_own(window: MainWindow, choose: Path) -> None:
    button(window, "Choisir…").click()
    other = window.document.project.menus[1]
    window.open_menu(other.id)
    QApplication.processEvents()
    assert shown(window) == "Aucune : le menu est silencieux."
    assert other.music is None


class TestTheNameOfTheFile:
    """It is often one long word, which no line can break: the row "File" asked for all of its
    width, the panel scrolled sideways and the ends of its fields were out of view.
    """

    @pytest.fixture
    def shown_at_320(
        self, qapp: QApplication, sample_project: Project
    ) -> Iterator[Callable[[str], tuple[PropertiesPanel, QLabel]]]:
        """Shows the form of a menu, 320 px wide, whose music has the name given: the panel, and
        the label that says that name."""
        doc = ProjectDocument(sample_project)
        menu = sample_project.menus[0]
        panel = PropertiesPanel()

        def show(name: str) -> tuple[PropertiesPanel, QLabel]:
            menu.music = MenuMusic(path=Path("sons") / name, duration_ms=185_300)
            panel.set_context(doc, menu.id, [])
            panel.resize(320, 700)
            panel.show()
            qapp.processEvents()
            labels = panel.findChildren(QLabel)
            (label,) = [label for label in labels if label.text() == f"{name} (3:05)"]
            return panel, label

        yield show
        panel.hide()
        shiboken6.delete(panel)

    @pytest.mark.parametrize(
        "name",
        [
            "Vacances.En.Bretagne.2026.Episode.03.Le.Phare.1080p.BluRay.x265.10bit.DTS.mkv",
            "V" * 90 + ".flac",
        ],
        ids=["with dots", "letters only"],
    )
    def test_a_long_one_wraps_and_the_panel_does_not_scroll_sideways(
        self, shown_at_320: Callable[[str], tuple[PropertiesPanel, QLabel]], name: str
    ) -> None:
        panel, label = shown_at_320(name)
        assert panel.horizontalScrollBar().maximum() == 0
        assert label.height() >= label.heightForWidth(label.width())  # every line of it is there
        assert label.height() >= 2 * label.fontMetrics().height()

    def test_one_that_looks_like_markup_is_shown_as_it_is_written(
        self, shown_at_320: Callable[[str], tuple[PropertiesPanel, QLabel]]
    ) -> None:
        _panel, label = shown_at_320("<i>Theme.flac")  # a name that Linux and macOS accept
        as_written = QLabel("<i>Theme.flac (3:05)")
        as_written.setTextFormat(Qt.TextFormat.PlainText)
        label.setWordWrap(False)
        assert label.sizeHint() == as_written.sizeHint()  # "<i>" takes its room: it is shown
