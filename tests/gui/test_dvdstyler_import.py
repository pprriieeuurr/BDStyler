"""File → Import a DVDStyler project (``bdstyler.gui.project_files``) and the list of what was
not converted (``bdstyler.gui.dvdstyler_dialog``). The conversion itself is tested in
``tests/core/test_dvdstyler_import.py``.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator, Sequence
from pathlib import Path

import pytest
from PySide6.QtCore import QRect, Qt
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox

from bdstyler.core import media_import
from bdstyler.core.media_import import Analysis
from bdstyler.gui import project_files
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.dvdstyler_dialog import DvdStylerNotesDialog
from bdstyler.gui.main_window import MainWindow
from bdstyler.gui.screen_fit import room
from bdstyler.gui.shell.file_view import OPEN
from bdstyler.models import (
    FPS_25,
    AudioStreamInfo,
    BackgroundKind,
    MediaInfo,
    Project,
    VideoStreamInfo,
)

#: A main menu with one button, which plays one video with its second chapter in the middle.
EXAMPLE = """<?xml version="1.0" encoding="utf-8"?>
<dvdstyler format="4" name="Holidays" videoFormat="2" aspectRatio="2">
 <vmgm>
  <menus>
   <video format="pal" aspect="16:9"/>
   <pgc entry="title">
    <vob pause="inf">
     <menu videoFormat="PAL" aspectRatio="2">
      <svg width="720" height="405">
       <rect id="backgroundColour" width="720" height="405" style="fill:#102030"/>
       <defs>
        <svg id="s_button01">
         <text x="50%" y="50%" style="font-size:26;text-anchor:middle;fill:#ffffff">Beach</text>
        </svg>
       </defs>
       <g id="buttons">
        <use id="button01" x="90" y="200" width="160" height="40" xlink:href="#s_button01"/>
       </g>
      </svg>
      <button id="button01">
       <action tsi="0" pgci="1"/>
       <parameter name="text_fill" normal="#ffffff" highlighted="#ffff00" selected="#ff0000"/>
      </button>
     </menu>
    </vob>
   </pgc>
  </menus>
 </vmgm>
 <titleset>
  <titles>
   <pgc>
    <vob file="beach.mp4" chapters="0:00,5:00"/>
    <post>call last menu;</post>
   </pgc>
  </titles>
 </titleset>
</dvdstyler>
"""


def analysed(path: Path) -> Analysis:
    info = MediaInfo(
        path=path,
        duration_ms=900_000,
        video=VideoStreamInfo(codec="h264", width=1920, height=1080, frame_rate=FPS_25),
        audio=[AudioStreamInfo(index=1, codec="ac3", language="und")],
    )
    return Analysis(path, info=info)


@pytest.fixture
def analyses(monkeypatch: pytest.MonkeyPatch) -> list[list[Path]]:
    """The videos that the window analyzed (ffprobe is not run)."""
    asked: list[list[Path]] = []

    def analyze_all(paths: Sequence[Path], context: object = None) -> list[Analysis]:
        asked.append(list(paths))
        return [analysed(path) for path in paths]

    monkeypatch.setattr(media_import, "analyze_all", analyze_all)
    return asked


@pytest.fixture
def source(tmp_path: Path) -> Path:
    folder = tmp_path / "dvd"
    folder.mkdir()
    (folder / "beach.mp4").write_bytes(b"video")
    path = folder / "holidays.dvds"
    path.write_text(EXAMPLE, encoding="utf-8")
    return path


class Window:
    """The window under test, and what it was told."""

    def __init__(self, window: MainWindow) -> None:
        self.window = window
        self.shown: list[tuple[str, list[str]]] = []
        self.errors: list[tuple[str, str]] = []
        window.ask_missing_folder = lambda missing, note: None
        window.ask_open_preferences = lambda text: False
        window.show_import_notes = lambda summary, notes: self.shown.append((summary, notes))
        window.report_error = lambda title, message: self.errors.append((title, message))


@pytest.fixture
def opened(qapp: QApplication, sample_project: Project, fake_frames: object) -> Iterator[Window]:
    window = MainWindow(ProjectDocument(sample_project), restore_state=False)
    yield Window(window)
    window.ask_save_changes = lambda: QMessageBox.StandardButton.Discard
    window.close()


def test_the_command_imports_the_project_unsaved(
    opened: Window, source: Path, analyses: list[list[Path]]
) -> None:
    window = opened.window
    window.choose_dvdstyler_file = lambda: source
    window.act_import_dvdstyler.trigger()

    assert analyses == [[source.parent / "beach.mp4"]]
    project = window.document.project
    assert window.document.path is None and window.document.is_modified
    assert [title.name for title in project.titles] == ["beach"]
    title = project.titles[0]
    assert title.duration_ms == 900_000
    assert [chapter.time_ms for chapter in title.chapters] == [0, 300_000]
    (menu,) = project.menus
    assert menu.background.kind is BackgroundKind.COLOR
    assert [button.label for button in menu.buttons()] == ["Beach"]
    assert window.current_view() is not None
    ((summary, notes),) = opened.shown
    assert "holidays.dvds" in summary and "1 menu" in summary and "1 vidéo" in summary
    assert "expérimentale" in summary
    assert any("surlignage" in note for note in notes)
    assert opened.errors == []


def test_the_button_of_the_open_page_imports(
    opened: Window, source: Path, analyses: list[list[Path]]
) -> None:
    window = opened.window
    window.choose_dvdstyler_file = lambda: source
    window.open_backstage(OPEN)
    assert window._backstage is not None
    window._backstage.dvdstyler_button.click()

    assert not window._backstage_open()  # back to the project
    assert [title.name for title in window.document.project.titles] == ["beach"]
    assert len(opened.shown) == 1


@pytest.mark.parametrize("stop", ["no file", "analysis", "unsaved changes"])
def test_nothing_changes_when_the_import_is_stopped(
    opened: Window,
    source: Path,
    analyses: list[list[Path]],
    monkeypatch: pytest.MonkeyPatch,
    stop: str,
) -> None:
    window = opened.window
    before = window.document
    window.choose_dvdstyler_file = lambda: None if stop == "no file" else source
    if stop == "analysis":
        monkeypatch.setattr(window, "_analyze_all", lambda paths: None)
    elif stop == "unsaved changes":
        before.mark_modified()
        window.ask_save_changes = lambda: QMessageBox.StandardButton.Cancel

    assert window.import_dvdstyler() is False
    assert window.document is before
    assert opened.shown == [] and opened.errors == []


def test_a_file_that_is_not_a_dvdstyler_project_is_refused(opened: Window, tmp_path: Path) -> None:
    window = opened.window
    before = window.document
    wrong = tmp_path / "wrong.dvds"
    wrong.write_text("<!DOCTYPE dvdstyler><dvdstyler/>", encoding="utf-8")

    assert window.import_dvdstyler(wrong) is False
    ((title, message),) = opened.errors
    assert title == "Importation impossible"
    assert "wrong.dvds" in message and "DOCTYPE" in message
    assert window.document is before and opened.shown == []


def test_a_project_with_nothing_to_import_keeps_the_open_one(
    opened: Window, tmp_path: Path
) -> None:
    window = opened.window
    before = window.document
    empty = tmp_path / "empty.dvds"
    empty.write_text('<dvdstyler format="4"><vmgm/></dvdstyler>', encoding="utf-8")

    assert window.import_dvdstyler(empty) is False
    ((summary, _notes),) = opened.shown
    assert summary.startswith("Rien à importer de « empty.dvds »")
    assert window.document is before


def test_missing_files_are_looked_for(
    opened: Window, source: Path, tmp_path: Path, analyses: list[list[Path]]
) -> None:
    window = opened.window
    moved = tmp_path / "moved"
    moved.mkdir()
    (source.parent / "beach.mp4").rename(moved / "beach.mp4")
    asked: list[list[Path]] = []

    def answer(missing: list[Path], note: str) -> Path | None:
        asked.append(missing)
        return moved

    window.ask_missing_folder = answer
    assert window.import_dvdstyler(source) is True

    assert [path.name for path in asked[0]] == ["beach.mp4"]
    assert window.document.project.titles[0].source_path == moved / "beach.mp4"
    assert analyses == [[moved / "beach.mp4"]]
    assert not any("introuvable" in note for note in opened.shown[0][1])


def test_the_file_dialog_asks_for_a_dvds_file(
    opened: Window, source: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    asked: list[str] = []

    def answer(parent: object, caption: str, start: str, filters: str) -> tuple[str, str]:
        asked.extend([caption, filters])
        return str(source), ""

    monkeypatch.setattr(QFileDialog, "getOpenFileName", answer)
    assert opened.window._choose_dvdstyler_file_box() == source
    assert asked == ["Importer un projet DVDStyler", project_files.DVDSTYLER_FILTER]


class TestTheNotesDialog:
    def test_it_lists_the_notes(self, qapp: QApplication) -> None:
        dialog = DvdStylerNotesDialog("« a.dvds » importé.", ["Un", "Deux"])
        dialog.show()
        assert dialog.summary_label.text() == "« a.dvds » importé."
        assert dialog.notes_view.toPlainText() == "• Un\n\n• Deux"
        assert dialog.notes_view.isReadOnly() and dialog.notes_view.tabChangesFocus()
        assert dialog.notes_view.accessibleName()
        dialog.close()
        dialog.deleteLater()

    def test_without_notes_it_holds_only_the_summary(self, qapp: QApplication) -> None:
        dialog = DvdStylerNotesDialog("« a.dvds » importé.", [])
        dialog.show()
        assert not dialog.notes_view.isVisible()
        assert dialog.height() < 400
        dialog.close()
        dialog.deleteLater()

    def test_many_notes_scroll_on_a_small_screen(
        self, qapp: QApplication, on_screen: Callable[[QRect], None]
    ) -> None:
        screen = QRect(0, 0, 911, 472)  # 1366x768 at 150 %
        on_screen(screen)
        notes = [f"« Menu {number} » : une remarque assez longue. " * 4 for number in range(80)]
        dialog = DvdStylerNotesDialog("Résumé", notes)
        dialog.show()
        for _ in range(10):
            qapp.processEvents()
        allowed = room(screen)
        assert dialog.width() <= allowed.width() and dialog.height() <= allowed.height()
        bar = dialog.notes_view.verticalScrollBar()
        assert bar.maximum() > 0
        assert dialog.notes_view.horizontalScrollBarPolicy() != Qt.ScrollBarPolicy.ScrollBarAlwaysOn
        dialog.close()
        dialog.deleteLater()

    def test_the_window_shows_it(self, opened: Window, monkeypatch: pytest.MonkeyPatch) -> None:
        shown: list[str] = []
        monkeypatch.setattr(
            DvdStylerNotesDialog, "exec", lambda self: shown.append(self.notes_view.toPlainText())
        )
        MainWindow._show_import_notes_box(opened.window, "Résumé", ["Une remarque"])
        assert shown == ["• Une remarque"]
