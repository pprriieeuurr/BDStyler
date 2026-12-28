"""A video behind a menu (since 2.8.0, issue #2) in the window: chosen in the properties, measured,
refused when it cannot be read; how long its clip lasts and what it takes; its first picture on the
canvas; what the dialog of the chapter menu says; found again, its length measured again.
"""

from __future__ import annotations

from pathlib import Path

import pytest
import shiboken6
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QGroupBox,
    QLabel,
    QMessageBox,
    QToolButton,
)

from bdstyler.core import media_import
from bdstyler.core.project_io import save_project
from bdstyler.encoders.ffmpeg import Frame
from bdstyler.encoders.ffprobe import MenuVideo, ProbeError
from bdstyler.gui import frame_loader
from bdstyler.gui.chapter_menu_dialog import ChapterMenuDialog
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.main_window import MainWindow
from bdstyler.models import Background, BackgroundKind, FitMode, Project

from ..core.chapter_menus_support import film, project_of


@pytest.fixture
def probed(monkeypatch: pytest.MonkeyPatch) -> list[Path]:
    """ffprobe answers 12 s for any video; the files it was asked about."""
    seen: list[Path] = []

    def probe(path: Path) -> MenuVideo:
        seen.append(path)
        return MenuVideo(0, 12.0)

    monkeypatch.setattr(media_import, "probe_menu_video", probe)
    return seen


@pytest.fixture
def window(qapp: QApplication, sample_project: Project) -> MainWindow:
    sample_project.menus[0].background = Background(kind=BackgroundKind.VIDEO, color="#336699FF")
    win = MainWindow(ProjectDocument(sample_project), restore_state=False)
    win.report_error = lambda title, text: pytest.fail(f"{title}: {text}")
    win.resize(1400, 850)
    win.show()
    scene = win.current_scene()
    assert scene is not None
    scene.clearSelection()  # nothing selected: the panel shows the menu
    qapp.processEvents()
    return win


@pytest.fixture
def choose(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """The file dialog answers ``loop.mp4``."""
    path = tmp_path / "loop.mp4"
    path.write_bytes(b"mp4")
    monkeypatch.setattr(
        QFileDialog, "getOpenFileName", staticmethod(lambda *args, **kwargs: (str(path), ""))
    )
    return path


def background_group(window: MainWindow) -> QGroupBox:
    return next(box for box in window._props.findChildren(QGroupBox) if box.title() == "Fond")


def browse(window: MainWindow) -> QToolButton:
    """The "…" button of the row "Video"."""
    buttons = background_group(window).findChildren(QToolButton)
    (button,) = [b for b in buttons if b.text() == "…" and b.isVisibleTo(window)]
    return button


def estimate(window: MainWindow) -> QLabel:
    label = window._props.findChild(QLabel, "menu-video-estimate")
    assert label is not None
    return label


def test_a_video_chosen_is_measured_and_what_its_clip_takes_is_said(
    window: MainWindow, choose: Path, probed: list[Path]
) -> None:
    assert not estimate(window).isVisibleTo(window)  # no video yet
    browse(window).click()
    menu = window.document.project.menus[0]
    assert (menu.background.video_path, menu.background.video_duration_ms) == (choose, 12_000)
    assert probed == [choose]
    assert window.document.undo_stack.count() == 1  # one step, the file and its length together
    label = estimate(window)
    assert label.isVisibleTo(window)
    assert label.text().startswith("Clip du menu : ") and "au plus environ" in label.text()
    window.document.undo_stack.undo()
    assert (menu.background.video_path, menu.background.video_duration_ms) == (None, None)
    assert not estimate(window).isVisibleTo(window)


def test_a_video_that_cannot_be_read_is_told_of_and_not_taken(
    window: MainWindow, choose: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def refused(path: Path) -> MenuVideo:
        raise ProbeError("« loop.mp4 » ne contient aucune image vidéo.")

    monkeypatch.setattr(media_import, "probe_menu_video", refused)
    warned: list[str] = []
    monkeypatch.setattr(
        QMessageBox, "warning", staticmethod(lambda parent, title, text: warned.append(text))
    )
    browse(window).click()
    assert warned == ["« loop.mp4 » ne contient aucune image vidéo."]
    assert window.document.project.menus[0].background.video_path is None
    assert window.document.undo_stack.count() == 0


@pytest.mark.parametrize("fails", [False, True])
def test_the_pointer_waits_while_the_video_is_read(
    window: MainWindow, choose: Path, monkeypatch: pytest.MonkeyPatch, fails: bool
) -> None:
    pointers: list[Qt.CursorShape | None] = []

    def waiting() -> Qt.CursorShape | None:
        cursor = QApplication.overrideCursor()
        return None if cursor is None else cursor.shape()

    def probe(path: Path) -> MenuVideo:
        pointers.append(waiting())
        if fails:
            raise ProbeError("illisible")
        return MenuVideo(0, 12.0)

    monkeypatch.setattr(media_import, "probe_menu_video", probe)
    monkeypatch.setattr(
        QMessageBox, "warning", staticmethod(lambda *args: pointers.append(waiting()))
    )
    browse(window).click()
    assert pointers == [Qt.CursorShape.WaitCursor] + ([None] if fails else [])
    assert waiting() is None


def test_the_first_picture_of_the_video_is_on_the_canvas(
    qapp: QApplication,
    window: MainWindow,
    choose: Path,
    probed: list[Path],
    monkeypatch: pytest.MonkeyPatch,
    pump,  # type: ignore[no-untyped-def]
) -> None:
    red = bytes([200, 30, 30, 255]) * (1280 * 720)
    monkeypatch.setattr(
        frame_loader, "extract_for_preview", lambda key, cancel: Frame(1280, 720, red)
    )
    menu = window.document.project.menus[0]
    menu.background.fit = FitMode.CONTAIN
    browse(window).click()
    scene = window.current_scene()
    assert scene is not None
    pump(lambda: scene._thumbnails.background_frame(menu) is not None)
    image = QImage(1920, 1080, QImage.Format.Format_ARGB32)
    image.fill(Qt.GlobalColor.green)
    painter = QPainter(image)
    scene.show_grid = False
    scene.drawBackground(painter, QRectF(0, 0, 1920, 1080))
    painter.end()
    # 16:9 as the menu: the picture covers it all, whatever the fit
    assert QColor(image.pixel(20, 1060)).red() == pytest.approx(200, abs=3)


def test_the_dialog_of_a_chapter_menu_says_what_the_video_behind_its_pages_takes(
    qapp: QApplication,
) -> None:
    title = film(13, duration_ms=2_000_000)
    project = project_of(title)
    dialog = ChapterMenuDialog(project, title)
    assert not dialog.video_note.isVisibleTo(dialog)
    shiboken6.delete(dialog)
    project.menus[0].background = Background(
        kind=BackgroundKind.VIDEO, video_path=Path("loop.mp4"), video_duration_ms=6_000
    )
    dialog = ChapterMenuDialog(project, title)
    assert dialog.video_note.isVisibleTo(dialog)
    text = dialog.video_note.text()
    assert text.startswith("Chaque page reprend la vidéo de fond de « Menu principal »")
    dialog.columns.setValue(5)
    dialog.rows.setValue(3)  # 13 chapters on one page
    assert dialog.video_note.text().startswith("La page reprend la vidéo de fond")
    shiboken6.delete(dialog)


def test_a_video_found_again_is_measured_again(
    qapp: QApplication, tmp_path: Path, sample_project: Project, probed: list[Path]
) -> None:
    lost = tmp_path / "old" / "loop.mp4"
    sample_project.menus[0].background = Background(
        kind=BackgroundKind.VIDEO, video_path=lost, video_duration_ms=99_000
    )
    target = tmp_path / "project" / "p.bdstyler"
    save_project(sample_project, target)
    found = tmp_path / "new" / "loop.mp4"
    found.parent.mkdir()
    found.write_bytes(b"x")
    win = MainWindow(restore_state=False)
    win.ask_missing_folder = lambda missing, note: None if note else tmp_path / "new"
    assert win.open_project_path(target)
    background = win.document.project.menus[0].background
    assert (background.video_path, background.video_duration_ms) == (found, 12_000)
    assert probed == [found]
    win.ask_save_changes = lambda: QMessageBox.StandardButton.Discard
    win.close()
