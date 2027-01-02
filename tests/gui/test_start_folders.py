"""Where the file dialogs start (``bdstyler.gui.start_folders``).

The shortcut of the packaged application makes its folder the current one, under Program Files,
and Qt opens there a dialog that is given no folder: a new project was proposed in it, and could
not be saved. These tests start as that shortcut does.
"""

from __future__ import annotations

import sys
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from PySide6.QtCore import QStandardPaths
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QMessageBox,
    QPushButton,
    QToolButton,
)

from bdstyler.core.project_io import save_project
from bdstyler.core.settings import SettingsStore
from bdstyler.gui import start_folders
from bdstyler.gui.compile_dialog import CompileDialog
from bdstyler.gui.diagnosis_dialog import DiagnosisDialog
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.main_window import MainWindow
from bdstyler.gui.preferences_dialog import PreferencesDialog
from bdstyler.gui.start_folders import (
    DOCUMENTS,
    MUSIC,
    PICTURES,
    VIDEOS,
    dialog_start,
    program_folder,
    remember_folder,
)
from bdstyler.i18n import tr
from bdstyler.models import Project


@pytest.fixture(autouse=True)
def nothing_chosen_yet(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(start_folders, "_last", {})


@pytest.fixture
def folders(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict[object, Path]:
    """Folders of the system made for the test, instead of those of who runs it."""
    made = {}
    for kind in (DOCUMENTS, MUSIC, PICTURES, VIDEOS):
        made[kind] = tmp_path / "home" / kind.name
        made[kind].mkdir(parents=True)
    monkeypatch.setattr(QStandardPaths, "writableLocation", lambda kind: str(made[kind]))
    return made


@pytest.fixture
def window(qapp: QApplication, sample_project: Project) -> Iterator[MainWindow]:
    win = MainWindow(ProjectDocument(sample_project), restore_state=False)
    win.ask_missing_folder = lambda missing, note: None
    yield win
    win.ask_save_changes = lambda: QMessageBox.StandardButton.Discard
    win.close()


@pytest.fixture
def program(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """The application installed for all users, started by its shortcut: the current folder is
    its own, where nothing can be written.
    """
    folder = tmp_path / "Program Files" / "BDStyler"
    folder.mkdir(parents=True)
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(folder / "BDStyler.exe"))
    monkeypatch.setattr(start_folders, "_writable", lambda found: False)
    monkeypatch.chdir(folder)
    return folder


@pytest.fixture
def starts(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """What each file dialog is given to start from; none of them opens."""
    given: list[str] = []

    def one(*args: object) -> tuple[str, str]:
        given.append(str(args[2]))
        return "", ""

    def many(*args: object) -> tuple[list[str], str]:
        given.append(str(args[2]))
        return [], ""

    def folder(*args: object) -> str:
        given.append(str(args[2]))
        return ""

    monkeypatch.setattr(QFileDialog, "getOpenFileName", one)
    monkeypatch.setattr(QFileDialog, "getSaveFileName", one)
    monkeypatch.setattr(QFileDialog, "getOpenFileNames", many)
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", folder)
    return given


# ----------------------------------------------------------------------- the rule
def test_what_a_field_holds_is_kept(folders: dict[object, Path], tmp_path: Path) -> None:
    held = str(tmp_path / "picture.png")  # the file itself may be gone
    assert dialog_start(PICTURES, current=held) == held


@pytest.mark.parametrize("held", ["gone/picture.png", "/somewhere/a.png", "menus/fond.png"])
def test_what_a_field_holds_is_proposed_elsewhere_once_its_folder_is_gone(
    folders: dict[object, Path], tmp_path: Path, held: str
) -> None:
    # Qt would open the current folder instead, that of the program
    current = str(tmp_path / held) if held.startswith("gone") else held
    start = dialog_start(PICTURES, current=current)
    assert start == str(folders[PICTURES] / Path(held).name)


def test_a_name_that_no_file_can_have_is_made_one(folders: dict[object, Path]) -> None:
    start = dialog_start(DOCUMENTS, name="Films / Séries : 2.bdstyler")
    assert start == str(folders[DOCUMENTS] / "Films _ Séries _ 2.bdstyler")


def test_a_name_is_proposed_in_the_first_folder_that_serves(
    folders: dict[object, Path], tmp_path: Path
) -> None:
    beside = tmp_path / "beside"
    beside.mkdir()
    start = dialog_start(DOCUMENTS, None, Path("relative"), tmp_path / "gone", beside, name="a")
    assert start == str(beside / "a")
    assert dialog_start(DOCUMENTS, name="a") == str(folders[DOCUMENTS] / "a")
    assert dialog_start(VIDEOS) == str(folders[VIDEOS])
    assert dialog_start(MUSIC, current="song.mp3") == str(folders[MUSIC] / "song.mp3")


def test_home_serves_when_the_system_has_no_folder(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(QStandardPaths, "writableLocation", lambda kind: "")
    assert dialog_start(PICTURES) == str(Path.home())


def test_the_folder_of_the_program_is_never_proposed(
    folders: dict[object, Path], program: Path
) -> None:
    assert program_folder() == program
    nested = program / "projects"
    nested.mkdir()
    assert dialog_start(DOCUMENTS, program, nested) == str(folders[DOCUMENTS])


def test_the_folders_of_a_portable_copy_are_those_of_the_person(
    folders: dict[object, Path], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    copy = tmp_path / "BDStyler"
    films = copy / "Films"
    films.mkdir(parents=True)
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(copy / "BDStyler.exe"))
    assert dialog_start(VIDEOS, films) == str(films)
    assert list(copy.iterdir()) == [films]  # nothing left of the writing tried


def test_the_program_of_macos_is_its_whole_bundle(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(
        sys, "executable", str(tmp_path / "BDStyler.app" / "Contents" / "MacOS" / "BDStyler")
    )
    assert program_folder() == tmp_path / "BDStyler.app"


def test_from_the_sources_there_is_no_program_folder(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delattr(sys, "frozen", raising=False)
    assert program_folder() is None


def test_the_folder_of_the_last_choice_comes_first(
    folders: dict[object, Path], tmp_path: Path
) -> None:
    chosen = tmp_path / "shoots"
    chosen.mkdir()
    remember_folder(PICTURES, str(chosen / "a.png"))
    assert dialog_start(PICTURES, start_folders.last_folder(PICTURES)) == str(chosen)
    assert dialog_start(VIDEOS, start_folders.last_folder(VIDEOS)) == str(folders[VIDEOS])


# ----------------------------------------------------------------------- the window
CHOOSERS: dict[str, tuple[Callable[[MainWindow], object], object]] = {
    "open": (lambda w: w.open_project(), DOCUMENTS),
    "import a template": (lambda w: w._choose_template_file_box(), DOCUMENTS),
    "picture": (lambda w: w.add_image(), PICTURES),
    "background": (lambda w: w.choose_background_image(), PICTURES),
    "videos": (lambda w: w.add_titles(), VIDEOS),
    "list of names": (lambda w: w._choose_names_file_box(None), DOCUMENTS),
    "video of a title": (lambda w: w._choose_video_box("Film"), VIDEOS),
    "picture of a field": (
        lambda w: w._props._choose_file_box(PICTURES, "", "", ""),
        PICTURES,
    ),
    "subtitles": (lambda w: w._title_panel._choose_subtitle_files_box(), VIDEOS),
    "photos of a new slideshow": (lambda w: w._choose_photos_box("Photos"), PICTURES),
    "photos added": (lambda w: w._title_panel.slideshow._choose_photos_box(), PICTURES),
    "music of a slideshow": (lambda w: w._title_panel.slideshow._choose_music_box(), MUSIC),
    "chapter file": (lambda w: w._title_panel.chapters._choose_chapter_file_box(), VIDEOS),
}


@pytest.mark.parametrize("chooser", list(CHOOSERS))
def test_a_dialog_does_not_open_in_the_folder_of_the_program(
    window: MainWindow,
    folders: dict[object, Path],
    program: Path,
    starts: list[str],
    chooser: str,
) -> None:
    choose, kind = CHOOSERS[chooser]
    choose(window)
    assert starts == [str(folders[kind])]


def test_a_new_project_is_proposed_in_documents(
    window: MainWindow, folders: dict[object, Path], program: Path, starts: list[str]
) -> None:
    window.save_as()
    name = f"{window.document.project.name}.bdstyler"
    assert starts == [str(folders[DOCUMENTS] / name)]


def test_a_template_is_exported_to_documents(
    window: MainWindow, folders: dict[object, Path], program: Path, starts: list[str]
) -> None:
    window._choose_template_destination_box("Mine.bdtemplate")
    assert starts == [str(folders[DOCUMENTS] / "Mine.bdtemplate")]


def test_a_new_project_is_proposed_beside_the_last_one(
    window: MainWindow,
    folders: dict[object, Path],
    program: Path,
    starts: list[str],
    tmp_path: Path,
) -> None:
    films = tmp_path / "Films"
    films.mkdir()
    window.settings_store.remember(films / "Before.bdstyler")
    window.save_as()
    window.open_project()
    name = f"{window.document.project.name}.bdstyler"
    assert starts == [str(films / name), str(films)]


def test_the_dialogs_of_a_project_start_beside_it(
    window: MainWindow,
    folders: dict[object, Path],
    program: Path,
    starts: list[str],
    tmp_path: Path,
) -> None:
    project = tmp_path / "Wedding" / "Wedding.bdstyler"
    project.parent.mkdir()
    window.document.set_path(project)
    window.add_image()
    window.add_titles()
    window.save_as()
    assert starts == [str(project.parent), str(project.parent), str(project)]


def test_the_next_dialog_opens_where_the_last_choice_was(
    window: MainWindow,
    folders: dict[object, Path],
    program: Path,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    shoots = tmp_path / "Shoots"
    shoots.mkdir()
    given: list[str] = []

    def answer(*args: object) -> tuple[str, str]:
        given.append(str(args[2]))
        return str(shoots / "a.png"), ""

    monkeypatch.setattr(QFileDialog, "getOpenFileName", answer)
    window._choose_picture_box("first")
    window._choose_picture_box("second")
    assert given == [str(folders[PICTURES]), str(shoots)]


def test_the_buttons_of_the_inspector_start_in_the_folders_of_the_user(
    window: MainWindow,
    folders: dict[object, Path],
    program: Path,
    starts: list[str],
    qapp: QApplication,
) -> None:
    scene = window.current_scene()
    assert scene is not None
    scene.clearSelection()  # the menu: its background picture or video, and its music
    qapp.processEvents()
    for button in window._props.findChildren(QToolButton):
        if button.text() == "…":
            button.click()
    for chooser in window._props.findChildren(QPushButton):
        if chooser.text() == tr("Choisir…"):
            chooser.click()
    scene.select_ids(["logo"])  # an image element and its file
    qapp.processEvents()
    for button in window._props.findChildren(QToolButton):
        if button.text() == "…":
            button.click()
    assert set(starts) == {str(folders[PICTURES]), str(folders[VIDEOS]), str(folders[MUSIC])}
    assert len(starts) >= 4


def test_a_project_whose_folder_is_gone_is_proposed_elsewhere(
    window: MainWindow,
    folders: dict[object, Path],
    program: Path,
    starts: list[str],
    tmp_path: Path,
) -> None:
    window.document.set_path(tmp_path / "unplugged" / "Wedding.bdstyler")
    window.save_as()
    window.ask_save_changes = lambda: QMessageBox.StandardButton.Discard
    window.open_project()
    assert starts == [str(folders[DOCUMENTS] / "Wedding.bdstyler"), str(folders[DOCUMENTS])]


@pytest.mark.parametrize("dialog", ["disc folder", "disc image", "diagnosis", "burning"])
def test_the_dialogs_of_the_discs_do_not_open_in_the_folder_of_the_program(
    window: MainWindow,
    folders: dict[object, Path],
    program: Path,
    starts: list[str],
    tmp_path: Path,
    dialog: str,
) -> None:
    gone = tmp_path / "unplugged" / "Films" / "Wedding"  # nothing of it is there
    if dialog == "disc folder":
        CompileDialog._choose_folder_box(window, gone)
    elif dialog == "disc image":
        CompileDialog._choose_iso_box(window, gone.with_suffix(".iso"))
    elif dialog == "diagnosis":
        DiagnosisDialog._choose_folder_box(window, gone)
        DiagnosisDialog._choose_image_box(window, gone)
    else:
        window.settings_store.settings.output_dir = gone
        window.document.set_path(gone / "Wedding.bdstyler")
        window._choose_folder_box()
        window._choose_image_box()
    assert starts
    for start in starts:  # the folder of the videos, or a name in it
        assert folders[VIDEOS] in (Path(start), Path(start).parent), start


@pytest.mark.parametrize("field", ["ffmpeg", "discs"])
def test_a_folder_of_the_preferences_that_is_gone_is_not_browsed_from_the_program(
    qapp: QApplication,
    program: Path,
    starts: list[str],
    tmp_path: Path,
    field: str,
) -> None:
    dialog = PreferencesDialog(SettingsStore(environ={"PATH": ""}), inspect=lambda folder: [])
    gone = str(tmp_path / "unplugged" / "Discs")
    if field == "ffmpeg":
        dialog.folder_edit.setText(gone)
        dialog.browse()
    else:
        dialog.output_edit.setText(gone)
        dialog.browse_output()
    assert starts == [str(Path.home() / "Discs")]


def test_opening_a_project_forgets_the_folders_of_the_last_one(
    window: MainWindow,
    folders: dict[object, Path],
    sample_project: Project,
    starts: list[str],
    tmp_path: Path,
) -> None:
    shoots = tmp_path / "Shoots"
    shoots.mkdir()
    remember_folder(VIDEOS, str(shoots / "a.mp4"))
    other = tmp_path / "Other" / "Other.bdstyler"
    other.parent.mkdir()
    save_project(sample_project, other)
    window.ask_save_changes = lambda: QMessageBox.StandardButton.Discard
    assert window.open_project_path(other)
    window.add_titles()
    assert starts == [str(other.parent)]


def test_a_relative_project_of_the_command_line_gets_a_complete_path(
    window: MainWindow,
    sample_project: Project,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    save_project(sample_project, tmp_path / "given.bdstyler")
    monkeypatch.chdir(tmp_path)
    assert window.open_project_path(Path("given.bdstyler"))
    assert window.document.path == tmp_path / "given.bdstyler"
