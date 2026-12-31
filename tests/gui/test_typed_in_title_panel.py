"""What is typed in the panel of a title and not entered yet (a chapter cell, the language of a
track, the offset of a subtitle track) stays with its chapter or track while the panel is filled
again under it: a menu changed by a gesture that takes no focus, its stacking order or its default
button gone, an undo. It is never written to another track, chapter, video or title than it was
typed for. Saving, compiling and closing enter it first, the field staying open, and so does a
change of the title shown, unless that would take away steps still to redo.
"""

from __future__ import annotations

import sys
from collections.abc import Callable, Iterator
from dataclasses import asdict
from pathlib import Path

import pytest
from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QFocusEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QAbstractSpinBox,
    QApplication,
    QDialog,
    QLineEdit,
    QMessageBox,
    QTableWidget,
    QToolButton,
    QWidget,
)

from bdstyler.core import media_import
from bdstyler.gui import operations as ops
from bdstyler.gui.commands import SetFieldCommand
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.layer_delegate import NAME
from bdstyler.gui.main_window import MainWindow
from bdstyler.gui.track_table import LANGUAGE
from bdstyler.models import (
    FPS_23_976,
    ActionKind,
    AudioStreamInfo,
    EncodingMode,
    MediaInfo,
    Project,
    SourceChapter,
    SubtitleStreamInfo,
    Title,
    VideoStreamInfo,
)


def media(path: Path) -> MediaInfo:
    """A compliant video with two sounds of the same language and two subtitle tracks."""
    return MediaInfo(
        path=path,
        duration_ms=3_600_000,
        video=VideoStreamInfo(
            index=0,
            codec="h264",
            profile="High",
            level="4.1",
            width=1920,
            height=1080,
            frame_rate=FPS_23_976,
            pixel_format="yuv420p",
        ),
        audio=[
            AudioStreamInfo(index=1, codec="ac3", channels=6, bit_rate=448_000, language="fre"),
            AudioStreamInfo(index=2, codec="ac3", channels=2, bit_rate=192_000, language="eng"),
        ],
        subtitles=[
            SubtitleStreamInfo(index=3, codec="hdmv_pgs_subtitle", language="fre"),
            SubtitleStreamInfo(index=4, codec="hdmv_pgs_subtitle", language="eng"),
        ],
    )


@pytest.fixture
def project(sample_project: Project) -> Project:
    """The sample project, its two titles analysed: the same tracks and two chapters each."""
    for title in sample_project.titles:
        title.media = media(title.source_path or Path("film.mkv"))
        title.audio_tracks = media_import.audio_tracks_for(title.media)
        title.subtitle_tracks = media_import.subtitle_tracks_for(title.media)
        title.chapters = list(sample_project.titles[0].chapters)
    return sample_project


@pytest.fixture
def raised(monkeypatch: pytest.MonkeyPatch) -> list[BaseException]:
    """What the slots raised: PySide hands it to ``sys.excepthook`` and goes on."""
    errors: list[BaseException] = []
    monkeypatch.setattr(sys, "excepthook", lambda _kind, error, _trace: errors.append(error))
    return errors


@pytest.fixture
def window(qapp: QApplication, project: Project) -> Iterator[MainWindow]:
    win = MainWindow(ProjectDocument(project), restore_state=False)
    win.report_error = lambda title, text: pytest.fail(f"{title}: {text}")
    win.ask_save_changes = lambda: pytest.fail("asked about unsaved changes")
    win.resize(1400, 850)
    win.show()
    win.activateWindow()
    # The main menu with its default button selected, then the panel of the film.
    main = project.menus[0]
    win.open_menu(main.id)
    scene = win.current_scene()
    assert scene is not None
    scene.select_ids([main.default_button_id])
    qapp.processEvents()
    win.show_title(project.titles[0].id)
    qapp.processEvents()
    yield win
    win.document.undo_stack.setClean()  # nothing to ask as it closes


def film_of(window: MainWindow) -> Title:
    return window.document.project.titles[0]


def type_in_cell(table: QTableWidget, row: int, column: int, text: str) -> QLineEdit:
    """Opens the editor of the cell and types ``text`` in it, without entering it."""
    table.setFocus()
    table.setCurrentCell(row, column)
    table.editItem(table.item(row, column))
    QApplication.processEvents()
    editor = QApplication.focusWidget()
    assert isinstance(editor, QLineEdit)
    editor.selectAll()
    QTest.keyClicks(editor, text)
    QApplication.processEvents()
    return editor


def focused_line() -> QLineEdit | None:
    """The field that has the focus, if it is a text: that of a spin box is its line."""
    widget = QApplication.focusWidget()
    if isinstance(widget, QAbstractSpinBox):
        return widget.lineEdit()
    return widget if isinstance(widget, QLineEdit) else None


def shortcut(window: MainWindow, key: Qt.Key) -> None:
    """Presses Ctrl and ``key`` on the window, Ctrl still held while the panel is filled again
    after it, as a person holds it.
    """
    handle = window.windowHandle()
    assert handle is not None
    QTest.keyPress(handle, Qt.Key.Key_Control)
    QTest.keyPress(handle, key, Qt.KeyboardModifier.ControlModifier)
    QApplication.processEvents()
    QTest.keyRelease(handle, key, Qt.KeyboardModifier.ControlModifier)
    QTest.keyRelease(handle, Qt.Key.Key_Control)
    QApplication.processEvents()


def selected_chapters(window: MainWindow) -> list[int]:
    table = window._title_panel.chapters.table
    return sorted({index.row() for index in table.selectedIndexes()})


def element_ids(window: MainWindow) -> list[str]:
    return [element.id for element in window.document.project.menus[0].elements]


def press(*keys: Qt.Key) -> None:
    """Presses the keys where they go, the shortcuts of the window consulted."""
    for key in keys:
        widget = QApplication.focusWidget() or QApplication.activeWindow()
        assert widget is not None
        QTest.keyClick(widget, key)
    QApplication.processEvents()


def enter() -> None:
    """Presses Enter where the keys go."""
    widget = QApplication.focusWidget()
    assert widget is not None
    QTest.keyClick(widget, Qt.Key.Key_Return)
    QApplication.processEvents()


def type_in_offset(window: MainWindow, row: int, text: str) -> QLineEdit:
    """Types ``text`` in the offset of the subtitle track of ``row``; its line."""
    panel = window._title_panel
    panel.subtitle_tracks.table.selectRow(row)
    QApplication.processEvents()
    spin = panel.subtitle_track_box.offset_spin
    spin.setFocus()
    assert spin.hasFocus()
    spin.selectAll()
    QTest.keyClicks(spin, text)
    QApplication.processEvents()
    return spin.lineEdit()


#: Each field of the panel: how what is typed is put in it, what is typed, and how the value is
#: read back from the title.
FIELDS: dict[str, tuple[Callable[[MainWindow, str], QLineEdit], str, Callable[[Title], object]]] = {
    "chapter name": (
        lambda win, text: type_in_cell(win._title_panel.chapters.table, 1, 1, text),
        "Le duel",
        lambda film: film.chapters[1].name,
    ),
    "chapter time": (
        lambda win, text: type_in_cell(win._title_panel.chapters.table, 1, 0, text),
        "00:12:00.000",
        lambda film: film.chapters[1].time_ms,
    ),
    "audio language": (
        lambda win, text: type_in_cell(win._title_panel.audio_tracks.table, 1, LANGUAGE, text),
        "ger",
        lambda film: film.audio_tracks[1].language,
    ),
    "subtitle language": (
        lambda win, text: type_in_cell(win._title_panel.subtitle_tracks.table, 1, LANGUAGE, text),
        "ger",
        lambda film: film.subtitle_tracks[1].language,
    ),
    "subtitle offset": (
        lambda win, text: type_in_offset(win, 1, text),
        "700",
        lambda film: film.subtitle_tracks[1].offset_ms,
    ),
}
WRITTEN = {"chapter name": "Le duel", "chapter time": 720_000, "audio language": "ger",
           "subtitle language": "ger", "subtitle offset": 700}  # fmt: skip


def send_to_back(window: MainWindow) -> None:
    window.act_back.trigger()  # as its shortcut does: the field keeps the focus


def delete_the_default_button(window: MainWindow) -> None:
    window.delete_selection()  # as the "Delete" of the list does: it takes no focus


def rename_the_menu(window: MainWindow) -> None:
    menu = window.document.project.menus[0]
    step = SetFieldCommand.for_menu(window.document, menu.id, "name", "Accueil", "Renommer")
    window.document.undo_stack.push(step)


@pytest.mark.parametrize("change", [send_to_back, delete_the_default_button, rename_the_menu])
@pytest.mark.parametrize("name", list(FIELDS))
def test_what_is_being_typed_stays_while_the_menu_changes(
    name: str,
    change: Callable[[MainWindow], None],
    window: MainWindow,
    raised: list[BaseException],
) -> None:
    put, typed, value = FIELDS[name]
    put(window, typed)
    before = value(film_of(window))
    assert before != WRITTEN[name]

    change(window)
    QApplication.processEvents()
    line = focused_line()
    assert line is not None and line.text() in (typed, f"{typed} ms")
    enter()
    assert value(film_of(window)) == WRITTEN[name]
    assert raised == []


@pytest.mark.parametrize("name", ["audio language", "subtitle language", "subtitle offset"])
def test_what_is_typed_for_a_track_follows_it_to_its_row(
    name: str, window: MainWindow, raised: list[BaseException]
) -> None:
    film = film_of(window)
    audio = name == "audio language"
    if audio:
        ops.move_audio_track(window.document, film.id, film.audio_tracks[0].stream_index, 1)
    else:
        ops.move_subtitle_track(window.document, film.id, 0, 1)
    QApplication.processEvents()
    put, typed, _value = FIELDS[name]
    put(window, typed)  # in the second row
    tracks = film.audio_tracks if audio else film.subtitle_tracks
    target = tracks[1].stream_index

    window.document.undo_stack.undo()  # as the "Undo" of the title bar: it takes no focus
    QApplication.processEvents()
    other = [(t.stream_index, t.language) for t in tracks if t.stream_index != target]
    enter()
    tracks = film.audio_tracks if audio else film.subtitle_tracks
    [found] = [t for t in tracks if t.stream_index == target]
    assert (found.offset_ms if name == "subtitle offset" else found.language) == WRITTEN[name]
    assert [(t.stream_index, t.language) for t in tracks if t.stream_index != target] == other
    assert raised == []


def test_an_undo_that_removes_a_chapter_above_keeps_the_entry_on_its_own(
    window: MainWindow, raised: list[BaseException]
) -> None:
    film = film_of(window)
    ops.add_chapter(window.document, film.id, 120_000, "Passage")
    QApplication.processEvents()
    type_in_cell(window._title_panel.chapters.table, 2, 1, "Fin")

    window.document.undo_stack.undo()
    QApplication.processEvents()
    QTest.keyClicks(focused_line(), "ale")  # typed on, after the undo
    enter()
    assert [c.name for c in film.chapters] == ["D\u00e9but", "Finale"]
    assert raised == []


def test_an_undo_that_removes_what_is_typed_in_drops_it(
    window: MainWindow, raised: list[BaseException]
) -> None:
    film = film_of(window)
    ops.add_chapter(window.document, film.id, 1_200_000, "Passage")
    QApplication.processEvents()
    type_in_cell(window._title_panel.chapters.table, 2, 1, "Fin")

    window.document.undo_stack.undo()
    QApplication.processEvents()
    assert focused_line() is None  # nothing typed on goes to the chapter that takes its row
    assert [c.name for c in film.chapters] == ["D\u00e9but", "Milieu"]
    elements = element_ids(window)
    press(Qt.Key.Key_Delete, Qt.Key.Key_B, Qt.Key.Key_T)
    assert element_ids(window) == elements  # and no key typed on is a shortcut of the window
    assert window.document.undo_stack.canRedo()

    table = window._title_panel.chapters.table
    first = table.visualItemRect(table.item(0, 1)).center()
    QTest.mouseClick(table.viewport(), Qt.MouseButton.LeftButton, pos=first)
    press(Qt.Key.Key_M)  # a chapter chosen: the keys are those of the table again
    line = focused_line()
    assert line is not None and line.text() == "m"  # the start of a new name, as in any table
    assert element_ids(window) == elements
    press(Qt.Key.Key_Escape)
    assert film.chapters[0].name == "D\u00e9but"
    assert raised == []


def test_an_undo_that_removes_the_track_of_a_language_typed_holds_the_keys(
    window: MainWindow, tmp_path: Path, raised: list[BaseException]
) -> None:
    subtitles = tmp_path / "added.srt"
    subtitles.write_text("1\n00:00:01,000 --> 00:00:02,000\nOui\n", encoding="utf-8")
    ops.add_subtitle_files(window.document, film_of(window).id, [subtitles])
    QApplication.processEvents()
    type_in_cell(window._title_panel.subtitle_tracks.table, 2, LANGUAGE, "ger")

    window.document.undo_stack.undo()
    QApplication.processEvents()
    assert focused_line() is None
    elements = element_ids(window)
    press(Qt.Key.Key_Delete, Qt.Key.Key_B, Qt.Key.Key_T)
    assert element_ids(window) == elements
    assert window.document.undo_stack.canRedo()
    press(Qt.Key.Key_F5)  # a function key still reaches the window
    assert window.act_simulation.isChecked()
    assert raised == []


def test_a_cell_double_clicked_from_the_one_entered_is_kept(
    window: MainWindow, raised: list[BaseException]
) -> None:
    table = window._title_panel.chapters.table
    type_in_cell(table, 1, 0, "00:12:00.000")
    name = table.visualItemRect(table.item(1, 1)).center()
    QTest.mouseClick(table.viewport(), Qt.MouseButton.LeftButton, pos=name)
    QApplication.processEvents()  # the time entered: the table is filled again
    QTest.mouseDClick(table.viewport(), Qt.MouseButton.LeftButton, pos=name)
    QApplication.processEvents()
    line = focused_line()
    assert line is not None
    line.selectAll()
    QTest.keyClicks(line, "Passage")

    rename_the_menu(window)  # a change that takes no focus
    QApplication.processEvents()
    line = focused_line()
    assert line is not None and line.text() == "Passage"
    enter()
    QApplication.processEvents()
    chapters = [(c.time_ms, c.name) for c in film_of(window).chapters]
    assert chapters == [(0, "D\u00e9but"), (720_000, "Passage")]
    assert raised == []


@pytest.mark.parametrize("name", ["audio_tracks", "subtitle_tracks"])
def test_the_current_cell_of_the_tracks_stays_as_the_panel_is_filled_again(
    name: str, window: MainWindow, raised: list[BaseException]
) -> None:
    table = getattr(window._title_panel, name).table
    table.setFocus()
    table.setCurrentCell(1, LANGUAGE)
    QApplication.processEvents()

    rename_the_menu(window)
    QApplication.processEvents()
    assert (table.currentRow(), table.currentColumn()) == (1, LANGUAGE)
    press(Qt.Key.Key_Space)  # on the box of the track, it would leave the track out of the disc
    film = film_of(window)
    assert all(t.enabled for t in (*film.audio_tracks, *film.subtitle_tracks))
    assert raised == []


def test_the_current_cell_goes_with_its_chapter_in_the_same_column(
    window: MainWindow, raised: list[BaseException]
) -> None:
    film = film_of(window)
    ops.add_chapter(window.document, film.id, 1_200_000, "Final")
    ops.add_chapter(window.document, film.id, 900_000, "Passage")
    QApplication.processEvents()
    table = window._title_panel.chapters.table
    table.setFocus()
    table.setCurrentCell(3, 1)

    window.document.undo_stack.undo()  # "Passage", above it, goes
    QApplication.processEvents()
    assert (table.currentRow(), table.currentColumn()) == (2, 1)
    assert selected_chapters(window) == [2]
    assert raised == []


def test_an_undo_that_removes_the_track_of_an_offset_typed_drops_it(
    window: MainWindow, tmp_path: Path, raised: list[BaseException]
) -> None:
    film = film_of(window)
    subtitles = tmp_path / "added.srt"
    subtitles.write_text("1\n00:00:01,000 --> 00:00:02,000\nOui\n", encoding="utf-8")
    ops.add_subtitle_files(window.document, film.id, [subtitles])
    QApplication.processEvents()
    type_in_offset(window, 2, "700")

    window.document.undo_stack.undo()  # the file is no track of the title any more
    QApplication.processEvents()
    assert [t.offset_ms for t in film.subtitle_tracks] == [0, 0]
    elements = element_ids(window)
    press(Qt.Key.Key_Delete, Qt.Key.Key_B, Qt.Key.Key_T)
    assert element_ids(window) == elements  # the keys stay in the field
    assert window.document.undo_stack.canRedo()
    assert raised == []


@pytest.mark.parametrize("then", ["no track left", "another not burned", "burned no more"])
def test_an_undo_that_takes_the_offset_box_away_holds_the_keys(
    then: str, window: MainWindow, tmp_path: Path, raised: list[BaseException]
) -> None:
    film = film_of(window)
    subtitles = tmp_path / "added.srt"
    subtitles.write_text("1\n00:00:01,000 --> 00:00:02,000\nOui\n", encoding="utf-8")
    if then == "no track left":
        film.subtitle_tracks = []  # those of the video cannot be removed
    elif then == "another not burned":  # the one selected once the file goes
        ops.set_subtitle_track_enabled(window.document, film.id, 1, False)
    ops.add_subtitle_files(window.document, film.id, [subtitles])
    added = len(film.subtitle_tracks) - 1
    if then == "burned no more":
        ops.set_subtitle_track_enabled(window.document, film.id, added, False)
        ops.set_subtitle_track_enabled(window.document, film.id, added, True)
    QApplication.processEvents()
    type_in_offset(window, added, "700")

    window.document.undo_stack.undo()  # what the box shows cannot have an offset any more
    QApplication.processEvents()
    assert focused_line() is None
    table = window._title_panel.subtitle_tracks.table
    assert table.hasFocus() and not table.selectedIndexes()
    elements = element_ids(window)
    if then == "no track left":  # no row to go to: the arrows do not let go of the keys
        press(Qt.Key.Key_Down, Qt.Key.Key_Left, Qt.Key.Key_Home, Qt.Key.Key_PageDown)
    press(Qt.Key.Key_Delete, Qt.Key.Key_B, Qt.Key.Key_T)
    assert element_ids(window) == elements
    assert window.document.undo_stack.canRedo()
    press(Qt.Key.Key_F5)  # a function key still reaches the window
    assert window.act_simulation.isChecked()
    assert raised == []


def test_an_undo_that_takes_only_the_color_away_keeps_the_track(
    window: MainWindow, tmp_path: Path, raised: list[BaseException]
) -> None:
    film = film_of(window)
    subtitles = tmp_path / "added.ass"
    subtitles.write_text(
        "[Script Info]\nScriptType: v4.00+\n\n[Events]\n"
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
        "Dialogue: 0,0:00:01.00,0:00:02.00,Default,,0,0,0,,Oui\n",
        encoding="utf-8",
    )
    ops.add_subtitle_files(window.document, film.id, [subtitles])
    added = len(film.subtitle_tracks) - 1
    ops.set_subtitle_track_keep_styles(window.document, film.id, added, True)
    ops.set_subtitle_track_keep_styles(window.document, film.id, added, False)
    QApplication.processEvents()
    panel = window._title_panel
    panel.subtitle_tracks.table.selectRow(added)
    QApplication.processEvents()
    color = panel.subtitle_track_box.color_combo
    color.setFocus()
    assert color.hasFocus()

    window.document.undo_stack.undo()  # the file's colors again: the list of colors is disabled
    QApplication.processEvents()
    assert not color.isEnabled()
    assert panel.subtitle_tracks.selected_row() == added
    assert panel.subtitle_track_box.offset_spin.isEnabled()
    assert raised == []


@pytest.mark.parametrize("control", ["forced_check", "styles_check", "color_combo"])
def test_an_undo_that_shows_another_track_keeps_its_settings(
    control: str, window: MainWindow, tmp_path: Path, raised: list[BaseException]
) -> None:
    film = film_of(window)
    subtitles = tmp_path / "added.ass"
    subtitles.write_text(
        "[Script Info]\nScriptType: v4.00+\n\n[Events]\n"
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
        "Dialogue: 0,0:00:01.00,0:00:02.00,Default,,0,0,0,,Oui\n",
        encoding="utf-8",
    )
    panel = window._title_panel
    panel.subtitle_tracks.table.selectRow(1)  # the track of the video that comes back
    ops.add_subtitle_files(window.document, film.id, [subtitles])
    added = len(film.subtitle_tracks) - 1
    QApplication.processEvents()
    panel.subtitle_tracks.table.selectRow(added)
    QApplication.processEvents()
    focused = getattr(panel.subtitle_track_box, control)
    focused.setFocus()
    assert focused.hasFocus()

    window.document.undo_stack.undo()  # the file goes: a track of the video is shown
    QApplication.processEvents()
    assert len(film.subtitle_tracks) == added
    table = panel.subtitle_tracks.table
    assert table.hasFocus() and not table.selectedIndexes()
    elements = element_ids(window)
    looks = [(t.color, t.offset_ms, t.forced) for t in film.subtitle_tracks]
    press(Qt.Key.Key_Delete, Qt.Key.Key_B, Qt.Key.Key_T, Qt.Key.Key_Down)
    assert element_ids(window) == elements
    assert [(t.color, t.offset_ms, t.forced) for t in film.subtitle_tracks] == looks
    assert window.document.undo_stack.canRedo()
    assert raised == []


def test_an_undo_that_leaves_no_default_subtitle_to_choose_holds_the_keys(
    window: MainWindow, tmp_path: Path, raised: list[BaseException]
) -> None:
    film = film_of(window)
    film.subtitle_tracks = []
    subtitles = tmp_path / "added.srt"
    subtitles.write_text("1\n00:00:01,000 --> 00:00:02,000\nOui\n", encoding="utf-8")
    ops.add_subtitle_files(window.document, film.id, [subtitles])
    QApplication.processEvents()
    panel = window._title_panel
    combo = panel.default_subtitle_combo
    combo.setFocus()
    assert combo.hasFocus()

    window.document.undo_stack.undo()  # nothing left to choose: the list is disabled
    QApplication.processEvents()
    assert not combo.isEnabled()
    assert panel.hasFocus()
    elements = element_ids(window)
    press(Qt.Key.Key_Down, Qt.Key.Key_Delete, Qt.Key.Key_B, Qt.Key.Key_T)
    assert element_ids(window) == elements
    assert window.document.undo_stack.canRedo()
    press(Qt.Key.Key_F5)
    assert window.act_simulation.isChecked()
    assert raised == []


@pytest.mark.parametrize("typed", ["a name", "an offset"])
def test_an_undo_that_takes_the_video_away_holds_the_keys(
    typed: str, window: MainWindow, tmp_path: Path, raised: list[BaseException]
) -> None:
    title_id = ops.add_title(window.document, tmp_path / "other.mkv")
    window.show_title(title_id)
    QApplication.processEvents()
    panel = window._title_panel
    if typed == "a name":
        panel.name_edit.setFocus()
        assert panel.name_edit.hasFocus()
    else:  # the track first, then the video
        subtitles = tmp_path / "added.srt"
        subtitles.write_text("1\n00:00:01,000 --> 00:00:02,000\nOui\n", encoding="utf-8")
        ops.add_subtitle_files(window.document, title_id, [subtitles])
        QApplication.processEvents()
        type_in_offset(window, 0, "700")
        window.document.undo_stack.undo()
        QApplication.processEvents()
    window.document.undo_stack.undo()  # the video is gone
    QApplication.processEvents()
    assert window.document.project.get_title(title_id) is None
    assert panel.hasFocus()

    elements = element_ids(window)
    press(Qt.Key.Key_Down, Qt.Key.Key_Delete, Qt.Key.Key_B, Qt.Key.Key_T)
    assert element_ids(window) == elements
    assert window.document.undo_stack.canRedo()
    press(Qt.Key.Key_F5)
    assert window.act_simulation.isChecked()
    assert raised == []


def assert_the_keys_are_held(window: MainWindow) -> None:
    """Delete, and the keys that add a button or a text, reach no element of the menu and push no
    step; a function key still reaches the window.
    """
    elements = element_ids(window)
    press(Qt.Key.Key_Delete, Qt.Key.Key_B, Qt.Key.Key_T)
    assert element_ids(window) == elements
    assert window.document.undo_stack.canRedo()
    press(Qt.Key.Key_F5)
    assert window.act_simulation.isChecked()


def title_step(window: MainWindow, field: str, value: object) -> None:
    """A step of the history that changes a ``field`` of the film."""
    film = film_of(window)
    step = SetFieldCommand.for_title(window.document, film.id, field, value, "Étape")
    window.document.undo_stack.push(step)


def assign(window: MainWindow, path: Path, info: MediaInfo | None = None) -> None:
    """Gives the film the video of ``path``, analysed as ``info``, in one step."""
    path.touch()
    analysis = media_import.Analysis(path, info or media(path))
    ops.assign_video(window.document, film_of(window).id, analysis)


def forced_copy(window: MainWindow, tmp_path: Path) -> QWidget:
    title_step(window, "encoding", EncodingMode.REMUX)
    return window._title_panel.unchecked_check


def sound_of_a_track(window: MainWindow, tmp_path: Path) -> QWidget:
    film = film_of(window)
    stream = film.audio_tracks[1].stream_index
    ops.set_audio_track_enabled(window.document, film.id, stream, False)
    ops.set_audio_track_enabled(window.document, film.id, stream, True)
    QApplication.processEvents()
    window._title_panel.audio_tracks.table.selectRow(1)
    return window._title_panel.audio_mode_box.combo


def remove_subtitles(window: MainWindow, tmp_path: Path) -> QWidget:
    subtitles = tmp_path / "added.srt"
    subtitles.write_text("1\n00:00:01,000 --> 00:00:02,000\nOui\n", encoding="utf-8")
    ops.add_subtitle_files(window.document, film_of(window).id, [subtitles])
    QApplication.processEvents()
    window._title_panel.subtitle_tracks.table.selectRow(2)
    return window._title_panel.remove_subtitle_button


def styled_track(window: MainWindow, tmp_path: Path) -> int:
    """Adds an ASS file to the film, which can keep its styles; the row of its track."""
    subtitles = tmp_path / "added.ass"
    subtitles.write_text(
        "[Script Info]\nScriptType: v4.00+\n\n[Events]\n"
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
        "Dialogue: 0,0:00:01.00,0:00:02.00,Default,,0,0,0,,Oui\n",
        encoding="utf-8",
    )
    film = film_of(window)
    ops.add_subtitle_files(window.document, film.id, [subtitles])
    return len(film.subtitle_tracks) - 1


def color_of_a_track(window: MainWindow, tmp_path: Path) -> QWidget:
    """The colors of the disc, then those of the file again."""
    film, added = film_of(window), styled_track(window, tmp_path)
    ops.set_subtitle_track_keep_styles(window.document, film.id, added, True)
    ops.set_subtitle_track_keep_styles(window.document, film.id, added, False)
    QApplication.processEvents()
    window._title_panel.subtitle_tracks.table.selectRow(added)
    return window._title_panel.subtitle_track_box.color_combo


def setting_of_a_track(name: str) -> Callable[[MainWindow, Path], QWidget]:
    """A setting of a subtitle track, which the Undo takes off the disc."""

    def prepare(window: MainWindow, tmp_path: Path) -> QWidget:
        film, added = film_of(window), styled_track(window, tmp_path)
        ops.set_subtitle_track_enabled(window.document, film.id, added, False)
        ops.set_subtitle_track_enabled(window.document, film.id, added, True)
        QApplication.processEvents()
        window._title_panel.subtitle_tracks.table.selectRow(added)
        return getattr(window._title_panel.subtitle_track_box, name)

    return prepare


def add_a_popup(window: MainWindow) -> None:
    """Makes the pop-up menu of the film in one step, then shows the main menu again with its
    button selected, as the fixture does: what Delete would remove.
    """
    ops.add_popup(window.document, film_of(window).id)
    main = window.document.project.menus[0]
    window.open_menu(main.id)
    scene = window.current_scene()
    assert scene is not None
    scene.select_ids([main.default_button_id])
    QApplication.processEvents()
    window.show_title(film_of(window).id)


def popup_again(window: MainWindow, tmp_path: Path) -> QWidget:
    add_a_popup(window)
    return window._title_panel.popup_again_button


def popup_removal(window: MainWindow, tmp_path: Path) -> QWidget:
    add_a_popup(window)
    return window._title_panel.popup_remove_button


def chapter_menu(window: MainWindow, tmp_path: Path) -> QWidget:
    """A menu of chapters needs two of them: one is taken away, then put back."""
    film = film_of(window)
    ops.delete_chapters(window.document, film.id, [1])
    ops.add_chapter(window.document, film.id, 600_000)
    return window._title_panel.chapter_menu_button


def analysis_button(name: str) -> Callable[[MainWindow, Path], QWidget]:
    """A button of the analysis, hidden with its row without a file: the film is a slot, then
    has its video.
    """

    def prepare(window: MainWindow, tmp_path: Path) -> QWidget:
        film = film_of(window)
        film.source_path, film.media = None, None
        window._title_panel.refresh()
        assign(window, tmp_path / "film.mkv")
        return getattr(window._title_panel, name)

    return prepare


def arrow(table: str, way: str) -> Callable[[MainWindow, Path], QWidget]:
    """An arrow under a list of tracks, the track selected at the other end of the list once the
    move is undone: the arrow has nowhere to move it to.
    """

    def prepare(window: MainWindow, tmp_path: Path) -> QWidget:
        film = film_of(window)
        row = 1 if way == "up" else 0
        if table == "audio_tracks":
            moved = film.audio_tracks[1 - row]
            ops.move_audio_track(window.document, film.id, moved.stream_index, 2 * row - 1)
        else:
            ops.move_subtitle_track(window.document, film.id, 1 - row, 2 * row - 1)
        QApplication.processEvents()
        tracks = getattr(window._title_panel, table)
        tracks.table.selectRow(row)
        return getattr(tracks, f"{way}_button")

    return prepare


def chapter_button(name: str) -> Callable[[MainWindow, Path], QWidget]:
    """A button of the chapter editor that needs a chapter selected: the one added is selected,
    and undone.
    """

    def prepare(window: MainWindow, tmp_path: Path) -> QWidget:
        assign(window, tmp_path / "film.mkv")  # a picture to place chapters on
        QApplication.processEvents()
        chapters = window._title_panel.chapters
        chapters.time_input.setText("00:05:00")
        chapters.time_input.returnPressed.emit()
        return getattr(chapters, name)

    return prepare


def picture_control(name: str) -> Callable[[MainWindow, Path], QWidget]:
    """A control that needs a picture to move through: those of the preview, and the button that
    adds a chapter at its instant. The video assigned is undone, and the file of the film's own
    one is not there.
    """

    def prepare(window: MainWindow, tmp_path: Path) -> QWidget:
        assign(window, tmp_path / "film.mkv")
        preview = window._title_panel.chapters.preview
        if name == "here_button":
            return window._title_panel.chapters.here_button
        return getattr(preview, name)

    return prepare


def automatic_button(name: str) -> Callable[[MainWindow, Path], QWidget]:
    """A tool that makes chapters, which needs what the analysis of the video says: the film is
    not analysed, then has a video with a duration and chapters of its own.
    """

    def prepare(window: MainWindow, tmp_path: Path) -> QWidget:
        film = film_of(window)
        film.media = None
        window._title_panel.refresh()
        info = media(tmp_path / "film.mkv")
        info.chapters = [SourceChapter(time_ms=0), SourceChapter(time_ms=600_000)]
        assign(window, tmp_path / "film.mkv", info)
        chapters = window._title_panel.chapters
        chapters.automatic.header.setChecked(True)
        return getattr(chapters, name)

    return prepare


#: Each control of the panel of a title that an Undo can disable or hide, and how to set up a film
#: and a history in which the next Undo does: each gives back the control to focus.
TAKEN_AWAY: dict[str, Callable[[MainWindow, Path], QWidget]] = {
    "force the copy": forced_copy,
    "sound of an audio track": sound_of_a_track,
    "remove subtitles": remove_subtitles,
    "color of a subtitle track": color_of_a_track,
    "size of a subtitle track": setting_of_a_track("size_combo"),
    "forced subtitles": setting_of_a_track("forced_check"),
    "styles of subtitles": setting_of_a_track("styles_check"),
    "pop-up menu made again": popup_again,
    "pop-up menu removed": popup_removal,
    "chapter menu": chapter_menu,
    "analyze again": analysis_button("analyze_button"),
    "report": analysis_button("report_button"),
    "audio up": arrow("audio_tracks", "up"),
    "audio down": arrow("audio_tracks", "down"),
    "subtitle up": arrow("subtitle_tracks", "up"),
    "subtitle down": arrow("subtitle_tracks", "down"),
    "remove chapter": chapter_button("remove_button"),
    "move chapter here": chapter_button("move_button"),
    "add chapter here": picture_control("here_button"),
    "slider": picture_control("slider"),
    "back ten seconds": picture_control("back_ten"),
    "back one second": picture_control("back_second"),
    "back a picture": picture_control("back_frame"),
    "forward a picture": picture_control("forward_frame"),
    "forward one second": picture_control("forward_second"),
    "forward ten seconds": picture_control("forward_ten"),
    "chapters every few minutes": automatic_button("auto_button"),
    "chapters of the file": automatic_button("import_button"),
    "detect chapters": automatic_button("detect_button"),
}


@pytest.mark.parametrize("name", list(TAKEN_AWAY))
def test_an_undo_that_takes_the_control_in_use_away_holds_the_keys(
    name: str, window: MainWindow, tmp_path: Path, raised: list[BaseException]
) -> None:
    panel = window._title_panel
    control = TAKEN_AWAY[name](window, tmp_path)
    QApplication.processEvents()
    control.setFocus()
    assert control.hasFocus()
    scene = window.current_scene()
    assert scene is not None and scene.selected_ids()  # an element that Delete would remove

    window.document.undo_stack.undo()  # as the "Undo" of the title bar: it takes no focus
    QApplication.processEvents()
    assert not (control.isEnabled() and control.isVisibleTo(panel))
    assert_the_keys_are_held(window)
    assert raised == []


def test_a_redo_that_shows_another_title_holds_the_keys_of_a_control_taken_away(
    window: MainWindow, tmp_path: Path, raised: list[BaseException]
) -> None:
    """A pop-up menu given back moves the panel to its title, which has no chapter selected: the
    editor of the chapters is emptied of its selection before the panel is filled again.
    """
    doc, bonus = window.document, window.document.project.titles[1]
    assign(window, tmp_path / "film.mkv")
    ops.add_popup(doc, bonus.id)
    doc.undo_stack.undo()
    QApplication.processEvents()
    window.show_title(film_of(window).id)
    QApplication.processEvents()
    chapters = window._title_panel.chapters
    chapters.table.selectRow(1)
    chapters.move_button.setFocus()
    assert chapters.move_button.hasFocus()

    doc.undo_stack.redo()
    QApplication.processEvents()
    assert window._title_panel.title_id == bonus.id
    popup, scene = bonus.popup, window.current_scene()
    assert popup is not None and scene is not None and scene.menu_id == popup.id
    elements, index = [e.id for e in popup.elements], doc.undo_stack.index()
    press(Qt.Key.Key_Delete, Qt.Key.Key_B, Qt.Key.Key_T)  # B and T: in the menu shown
    assert [e.id for e in popup.elements] == elements and doc.undo_stack.index() == index
    press(Qt.Key.Key_F5)
    assert window.act_simulation.isChecked()
    assert raised == []


def top_arrow(window: MainWindow, tmp_path: Path) -> QWidget:
    """The arrow that moves the second sound of the film up, and then has nowhere to move it."""
    tracks = window._title_panel.audio_tracks
    tracks.table.selectRow(1)
    return tracks.up_button


#: The buttons that their own action disables or hides.
USED_UP: dict[str, Callable[[MainWindow, Path], QWidget]] = {
    "remove subtitles": remove_subtitles,
    "audio up": top_arrow,
    "pop-up menu removed": popup_removal,
}


@pytest.mark.parametrize("name", list(USED_UP))
def test_an_action_that_takes_its_own_button_away_holds_the_keys(
    name: str,
    window: MainWindow,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    raised: list[BaseException],
) -> None:
    yes = QMessageBox.StandardButton.Yes  # to "remove the pop-up menu?"
    monkeypatch.setattr(QMessageBox, "question", lambda *args: yes)
    panel = window._title_panel
    control = USED_UP[name](window, tmp_path)
    QApplication.processEvents()
    control.setFocus()
    press(Qt.Key.Key_Space)
    QApplication.processEvents()
    assert not (control.isEnabled() and control.isVisibleTo(panel))
    scene = window.current_scene()
    assert scene is not None and scene.selected_ids()  # an element that Delete would remove

    elements, index = element_ids(window), window.document.undo_stack.index()
    press(Qt.Key.Key_Delete, Qt.Key.Key_B, Qt.Key.Key_T)
    assert element_ids(window) == elements and window.document.undo_stack.index() == index
    press(Qt.Key.Key_F5)
    assert window.act_simulation.isChecked()
    assert raised == []


def test_an_undo_that_turns_the_inspector_to_the_selection_holds_the_keys(
    window: MainWindow, tmp_path: Path, raised: list[BaseException]
) -> None:
    """A button added is selected with the default one, then the panel of the film is shown: the
    addition undone, the selection is one button, and the inspector turns from the title to it.
    """
    before = element_ids(window)
    press(Qt.Key.Key_B)  # a button added to the menu, selected
    QApplication.processEvents()
    [added] = [element for element in element_ids(window) if element not in before]
    scene = window.current_scene()
    assert scene is not None
    scene.select_ids([window.document.project.menus[0].default_button_id, added])
    QApplication.processEvents()
    window.show_title(film_of(window).id)
    control = top_arrow(window, tmp_path)
    QApplication.processEvents()
    control.setFocus()
    assert control.hasFocus()

    window.document.undo_stack.undo()
    QApplication.processEvents()
    assert not control.isVisible() and scene.selected_ids()  # an element that Delete would remove
    assert_the_keys_are_held(window)
    assert raised == []


@pytest.mark.parametrize("name", list(FIELDS))
def test_another_title_shown_enters_what_is_typed_for_the_one_before(
    name: str, window: MainWindow, raised: list[BaseException]
) -> None:
    put, typed, value = FIELDS[name]
    put(window, typed)
    bonus = window.document.project.titles[1]
    before = value(bonus)

    window.show_title(bonus.id)  # as a gesture that takes no focus would
    QApplication.processEvents()
    assert value(film_of(window)) == WRITTEN[name]
    assert value(bonus) == before
    assert raised == []


def test_a_redo_that_shows_another_title_writes_nothing_to_it(
    window: MainWindow, raised: list[BaseException]
) -> None:
    """A pop-up menu given back by a Redo moves the panel to its title."""
    doc, bonus = window.document, window.document.project.titles[1]
    ops.add_popup(doc, bonus.id)
    QApplication.processEvents()
    doc.undo_stack.undo()
    QApplication.processEvents()
    window.show_title(film_of(window).id)
    QApplication.processEvents()
    type_in_cell(window._title_panel.chapters.table, 1, 1, "Le duel")

    doc.undo_stack.redo()
    QApplication.processEvents()
    assert film_of(window).chapters[1].name == "Le duel"
    assert [c.name for c in bonus.chapters] == ["D\u00e9but", "Milieu"]
    assert raised == []


@pytest.mark.parametrize("step", ["redo with more to redo", "undo"])
def test_another_title_shown_by_an_undo_or_redo_keeps_the_history(
    step: str, window: MainWindow, raised: list[BaseException]
) -> None:
    doc, bonus = window.document, window.document.project.titles[1]
    ops.add_popup(doc, bonus.id)
    if step == "undo":
        ops.remove_popup(doc, bonus.id)
    else:
        rename_the_menu(window)
        doc.undo_stack.undo()
        doc.undo_stack.undo()
    QApplication.processEvents()
    window.show_title(film_of(window).id)
    QApplication.processEvents()
    type_in_cell(window._title_panel.chapters.table, 1, 1, "Le duel")
    index, count = doc.undo_stack.index(), doc.undo_stack.count()

    if step == "undo":
        doc.undo_stack.undo()
        expected = (index - 1, count)
    else:
        doc.undo_stack.redo()
        expected = (index + 1, count)
    QApplication.processEvents()
    assert (doc.undo_stack.index(), doc.undo_stack.count()) == expected
    assert film_of(window).chapters[1].name == "Milieu"
    assert [c.name for c in bonus.chapters] == ["D\u00e9but", "Milieu"]
    assert raised == []


def test_typing_goes_on_after_saving_a_name_that_is_trimmed(
    window: MainWindow, tmp_path: Path, raised: list[BaseException]
) -> None:
    type_in_cell(window._title_panel.chapters.table, 1, 1, "Partie ")
    assert window.save_to(tmp_path / "film.bdstyler")
    QApplication.processEvents()
    assert film_of(window).chapters[1].name == "Partie"
    line = focused_line()
    assert line is not None and line.text() == "Partie "

    QTest.keyClicks(line, "2")
    enter()
    assert film_of(window).chapters[1].name == "Partie 2"
    assert raised == []


def test_saving_under_a_dialog_enters_what_is_typed(
    window: MainWindow, tmp_path: Path, raised: list[BaseException]
) -> None:
    put, typed, value = FIELDS["chapter name"]
    put(window, typed)
    dialog = QDialog()  # modal: the cell stays open under it, as under "Save as"
    dialog.setModal(True)
    dialog.show()
    dialog.activateWindow()
    QApplication.processEvents()

    assert window.save_to(tmp_path / "film.bdstyler")
    assert value(film_of(window)) == WRITTEN["chapter name"]
    dialog.close()
    assert raised == []


def test_saving_keeps_a_value_refused_in_its_cell(
    window: MainWindow, tmp_path: Path, raised: list[BaseException]
) -> None:
    assert window.save_to(tmp_path / "film.bdstyler")
    type_in_cell(window._title_panel.audio_tracks.table, 1, LANGUAGE, "g")
    assert window.save_to(tmp_path / "film.bdstyler")
    QApplication.processEvents()
    assert film_of(window).audio_tracks[1].language == "eng"
    line = focused_line()
    assert line is not None and line.text() == "g"
    assert raised == []


@pytest.mark.parametrize("name", list(FIELDS))
def test_an_undo_after_saving_is_not_written_over(
    name: str, window: MainWindow, tmp_path: Path, raised: list[BaseException]
) -> None:
    put, typed, value = FIELDS[name]
    put(window, typed)
    before = value(film_of(window))
    assert window.save_to(tmp_path / "film.bdstyler")
    QApplication.processEvents()

    window.document.undo_stack.undo()
    QApplication.processEvents()
    window.current_view().setFocus()  # left
    QApplication.processEvents()
    assert value(film_of(window)) == before
    assert window.document.undo_stack.canRedo()
    assert raised == []


@pytest.mark.parametrize("name", ["audio language", "subtitle language", "subtitle offset"])
def test_what_is_typed_for_a_new_video_is_not_written_to_the_old(
    name: str, window: MainWindow, tmp_path: Path, raised: list[BaseException]
) -> None:
    film = film_of(window)
    other = tmp_path / "other.mkv"
    analysis = media_import.Analysis(other, media(other))
    ops.assign_video(window.document, film.id, analysis)
    QApplication.processEvents()
    put, typed, value = FIELDS[name]
    put(window, typed)

    window.document.undo_stack.undo()  # the old video again
    QApplication.processEvents()
    window.current_view().setFocus()
    QApplication.processEvents()
    assert value(film_of(window)) != WRITTEN[name]
    assert window.document.undo_stack.canRedo()
    assert raised == []


def test_a_name_typed_for_a_new_video_is_not_written_to_the_old(
    window: MainWindow, tmp_path: Path, raised: list[BaseException]
) -> None:
    """Both videos have chapters without a name at the same instants: "Chapitre 1", "Chapitre 2"."""
    film = film_of(window)
    for name in ("one.mkv", "two.mkv"):
        video = media(tmp_path / name)
        video.chapters = [SourceChapter(time_ms=0), SourceChapter(time_ms=600_000)]
        ops.assign_video(window.document, film.id, media_import.Analysis(tmp_path / name, video))
    QApplication.processEvents()
    type_in_cell(window._title_panel.chapters.table, 1, 1, "Le duel")

    window.document.undo_stack.undo()  # the first video again
    QApplication.processEvents()
    window.current_view().setFocus()
    QApplication.processEvents()
    assert film_of(window).source_path == tmp_path / "one.mkv"
    assert [c.name for c in film_of(window).chapters] == ["Chapitre 1", "Chapitre 2"]
    assert window.document.undo_stack.canRedo()
    assert raised == []


def test_a_time_typed_is_not_written_to_another_chapter_at_the_same_instant(
    window: MainWindow, raised: list[BaseException]
) -> None:
    film = film_of(window)
    ops.auto_chapter_title(window.document, film.id, 10.0)
    window.document.undo_stack.undo()
    QApplication.processEvents()
    type_in_cell(window._title_panel.chapters.table, 1, 0, "00:12:00.000")

    window.document.undo_stack.redo()  # chapters of their own, one at the same instant
    QApplication.processEvents()
    enter()
    assert [c.time_ms for c in film.chapters] == [0, 600_000, 1_200_000, 1_800_000, 2_400_000,
                                                  3_000_000]  # fmt: skip
    assert raised == []


def test_the_chapter_clicked_stays_selected_as_a_name_is_entered(
    window: MainWindow, raised: list[BaseException]
) -> None:
    chapters = window._title_panel.chapters
    type_in_cell(chapters.table, 0, 1, "Ouverture")
    second = chapters.table.visualItemRect(chapters.table.item(1, 1)).center()
    QTest.mouseClick(chapters.table.viewport(), Qt.MouseButton.LeftButton, pos=second)
    QApplication.processEvents()
    assert [c.name for c in film_of(window).chapters] == ["Ouverture", "Milieu"]

    chapters.remove_button.click()  # removes the chapter clicked
    assert [c.name for c in film_of(window).chapters] == ["Ouverture"]
    assert raised == []


def test_the_selection_follows_the_chapter_that_a_time_entered_moves(
    window: MainWindow, raised: list[BaseException]
) -> None:
    chapters = window._title_panel.chapters
    type_in_cell(chapters.table, 0, 0, "00:12:00.000")
    second = chapters.table.visualItemRect(chapters.table.item(1, 1)).center()
    QTest.mouseClick(chapters.table.viewport(), Qt.MouseButton.LeftButton, pos=second)
    QApplication.processEvents()
    assert [c.name for c in film_of(window).chapters] == ["Milieu", "D\u00e9but"]
    assert sorted({index.row() for index in chapters.table.selectedIndexes()}) == [0]
    assert raised == []


@pytest.mark.parametrize("table", ["audio_tracks", "subtitle_tracks"])
def test_the_row_clicked_stays_selected_as_a_language_is_entered(
    table: str, window: MainWindow, raised: list[BaseException]
) -> None:
    tracks = getattr(window._title_panel, table)
    type_in_cell(tracks.table, 0, LANGUAGE, "ger")
    second = tracks.table.visualItemRect(tracks.table.item(1, 0)).center()
    QTest.mouseClick(tracks.table.viewport(), Qt.MouseButton.LeftButton, pos=second)
    QApplication.processEvents()
    assert getattr(film_of(window), table)[0].language == "ger"
    assert tracks.selected_row() == 1
    assert raised == []


def test_the_instant_dropped_for_another_title_adds_no_chapter_there(
    window: MainWindow, raised: list[BaseException]
) -> None:
    doc, bonus = window.document, window.document.project.titles[1]
    ops.add_popup(doc, bonus.id)
    doc.undo_stack.undo()
    QApplication.processEvents()
    window.show_title(film_of(window).id)
    QApplication.processEvents()
    chapters = window._title_panel.chapters
    chapters.time_input.setFocus()
    QTest.keyClicks(chapters.time_input, "00:20")

    doc.undo_stack.redo()  # the pop-up menu of the other title
    QApplication.processEvents()
    elements = element_ids(window)
    press(Qt.Key.Key_Return)
    assert [c.name for c in bonus.chapters] == ["D\u00e9but", "Milieu"]
    press(Qt.Key.Key_B)
    assert element_ids(window) == elements and chapters.time_input.text() == "b"
    assert raised == []


def test_the_tab_key_leaves_the_next_cell_open(
    window: MainWindow, raised: list[BaseException]
) -> None:
    """Tab enters a cell and opens the next one: filling the table again leaves it open."""
    type_in_cell(window._title_panel.chapters.table, 0, 1, "Ouverture")
    QTest.keyClick(QApplication.focusWidget(), Qt.Key.Key_Tab)
    QApplication.processEvents()
    assert film_of(window).chapters[0].name == "Ouverture"
    following = focused_line()
    assert following is not None

    following.selectAll()
    QTest.keyClicks(following, "00:11:00.000")
    enter()
    assert film_of(window).chapters[1].time_ms == 660_000
    assert raised == []


def test_the_tab_key_follows_the_chapter_that_has_moved(
    window: MainWindow, raised: list[BaseException]
) -> None:
    type_in_cell(window._title_panel.chapters.table, 0, 0, "00:12:00.000")
    QTest.keyClick(QApplication.focusWidget(), Qt.Key.Key_Tab)  # to the second row
    QApplication.processEvents()
    line = focused_line()
    assert line is not None and line.text() == "D\u00e9but"

    line.selectAll()
    QTest.keyClicks(line, "Ouverture")
    enter()
    assert [(c.time_ms, c.name) for c in film_of(window).chapters] == [
        (600_000, "Milieu"),
        (720_000, "Ouverture"),
    ]
    assert raised == []


@pytest.mark.parametrize("name", list(FIELDS))
def test_saving_the_project_enters_what_is_typed(
    name: str, window: MainWindow, tmp_path: Path, raised: list[BaseException]
) -> None:
    put, typed, value = FIELDS[name]
    line = put(window, typed)
    cursor = line.cursorPosition()

    assert window.save_to(tmp_path / "film.bdstyler")  # Ctrl+S takes no focus
    QApplication.processEvents()
    assert value(film_of(window)) == WRITTEN[name]
    assert not window.document.is_modified
    after = focused_line()
    assert after is not None and after.text() in (typed, f"{typed} ms")  # still open
    assert after.cursorPosition() == cursor
    elements = element_ids(window)
    press(Qt.Key.Key_Delete, Qt.Key.Key_B, Qt.Key.Key_T)
    assert element_ids(window) == elements  # the keys stay in the field
    assert raised == []


def test_closing_asks_about_what_is_typed(
    window: MainWindow, tmp_path: Path, raised: list[BaseException]
) -> None:
    assert window.save_to(tmp_path / "film.bdstyler")
    asked: list[bool] = []

    def cancel() -> QMessageBox.StandardButton:
        asked.append(True)
        return QMessageBox.StandardButton.Cancel

    window.ask_save_changes = cancel
    put, typed, value = FIELDS["chapter name"]
    put(window, typed)

    assert not window.close()
    assert asked == [True]
    assert value(film_of(window)) == typed
    assert raised == []


def test_compiling_the_disc_enters_what_is_typed(
    window: MainWindow, raised: list[BaseException]
) -> None:
    put, typed, value = FIELDS["chapter name"]
    put(window, typed)

    dialog = window.compile_disc()  # as its button does: it takes no focus
    assert value(film_of(window)) == typed
    dialog.reject()
    assert raised == []


@pytest.mark.parametrize(
    ("column", "typed", "row"),
    [(1, "Ouverture", 0), (0, "00:12:00.000", 1)],  # a name; a time that moves its chapter
)
def test_saving_by_its_shortcut_leaves_the_chapter_typed_in_selected(
    column: int,
    typed: str,
    row: int,
    window: MainWindow,
    tmp_path: Path,
    raised: list[BaseException],
) -> None:
    assert window.save_to(tmp_path / "film.bdstyler")  # Ctrl+S then asks for no file
    chapters = window._title_panel.chapters
    type_in_cell(chapters.table, 0, column, typed)

    shortcut(window, Qt.Key.Key_S)
    assert not window.document.is_modified
    assert selected_chapters(window) == [row]
    chapters.remove_button.click()  # that chapter, and no other
    assert [c.name for c in film_of(window).chapters] == ["Milieu"]
    assert raised == []


def test_undo_by_its_shortcut_leaves_the_chapter_selected_alone(
    window: MainWindow, raised: list[BaseException]
) -> None:
    film = film_of(window)
    ops.add_chapter(window.document, film.id, 1_200_000)
    ops.add_chapter(window.document, film.id, 300_000)  # before "Milieu"
    QApplication.processEvents()
    table = window._title_panel.chapters.table
    second = table.visualItemRect(table.item(2, 1)).center()
    QTest.mouseClick(table.viewport(), Qt.MouseButton.LeftButton, pos=second)
    QApplication.processEvents()

    shortcut(window, Qt.Key.Key_Z)
    assert [c.time_ms for c in film.chapters] == [0, 600_000, 1_200_000]
    assert selected_chapters(window) == [1]
    shortcut(window, Qt.Key.Key_Y)
    assert selected_chapters(window) == [2]
    assert raised == []


@pytest.mark.parametrize(("start", "then", "offset"), [("", "300", 300), ("-", "250", -250)])
def test_saving_a_number_half_typed_leaves_it_to_be_finished(
    start: str,
    then: str,
    offset: int,
    window: MainWindow,
    tmp_path: Path,
    raised: list[BaseException],
) -> None:
    assert window.save_to(tmp_path / "film.bdstyler")
    line = type_in_offset(window, 1, start)
    if not start:
        QTest.keyClick(line, Qt.Key.Key_Delete)  # erased, to be typed again

    shortcut(window, Qt.Key.Key_S)
    QTest.keyClicks(window._title_panel.subtitle_track_box.offset_spin, then)
    enter()
    assert film_of(window).subtitle_tracks[1].offset_ms == offset
    assert raised == []


def test_the_instant_dropped_no_longer_counts_after_the_field_is_left(
    window: MainWindow, raised: list[BaseException]
) -> None:
    doc, film, bonus = window.document, film_of(window), window.document.project.titles[1]
    ops.add_popup(doc, bonus.id)
    doc.undo_stack.undo()
    QApplication.processEvents()
    window.show_title(film.id)
    QApplication.processEvents()
    chapters = window._title_panel.chapters
    chapters.time_input.setFocus()
    QTest.keyClicks(chapters.time_input, "00:20")
    doc.undo_stack.redo()  # the pop-up menu of the other title: what was typed is dropped
    QApplication.processEvents()

    window.current_view().setFocus()
    window.show_title(film.id)
    QApplication.processEvents()
    chapters.time_input.setFocus()
    press(Qt.Key.Key_Return)  # an empty field: after the last one
    assert len(film.chapters) == 3
    assert raised == []


@pytest.mark.parametrize("name", ["audio language", "subtitle language", "subtitle offset"])
def test_saving_or_undoing_by_shortcut_keeps_the_track_selected(
    name: str, window: MainWindow, tmp_path: Path, raised: list[BaseException]
) -> None:
    assert window.save_to(tmp_path / "film.bdstyler")
    put, typed, value = FIELDS[name]
    put(window, typed)
    panel = window._title_panel
    tracks = panel.audio_tracks if name == "audio language" else panel.subtitle_tracks

    shortcut(window, Qt.Key.Key_S)
    assert value(film_of(window)) == WRITTEN[name] and tracks.selected_row() == 1
    window.current_view().setFocus()
    shortcut(window, Qt.Key.Key_Z)
    assert value(film_of(window)) != WRITTEN[name] and tracks.selected_row() == 1
    assert raised == []


@pytest.mark.parametrize(
    "reason", [Qt.FocusReason.PopupFocusReason, Qt.FocusReason.ActiveWindowFocusReason]
)
def test_a_menu_or_another_window_keeps_the_instant_dropped(
    reason: Qt.FocusReason, window: MainWindow, raised: list[BaseException]
) -> None:
    doc, bonus = window.document, window.document.project.titles[1]
    ops.add_popup(doc, bonus.id)
    doc.undo_stack.undo()
    QApplication.processEvents()
    window.show_title(film_of(window).id)
    QApplication.processEvents()
    chapters = window._title_panel.chapters
    chapters.time_input.setFocus()
    QTest.keyClicks(chapters.time_input, "00:20")
    doc.undo_stack.redo()  # the pop-up menu of the other title
    QApplication.processEvents()

    for kind in (QEvent.Type.FocusOut, QEvent.Type.FocusIn):  # lent, and given back
        QApplication.sendEvent(chapters.time_input, QFocusEvent(kind, reason))
    press(Qt.Key.Key_Return)
    assert [c.name for c in bonus.chapters] == ["D\u00e9but", "Milieu"]
    assert raised == []


def test_a_refused_value_is_entered_once_it_can_be(
    window: MainWindow, tmp_path: Path, raised: list[BaseException]
) -> None:
    """A time that another chapter has is refused and stays in its cell: once an Undo has taken
    that chapter away, saving writes it.
    """
    film = film_of(window)
    ops.add_chapter(window.document, film.id, 60_000)
    QApplication.processEvents()
    type_in_cell(window._title_panel.chapters.table, 2, 0, "00:01:00.000")  # the one at 10:00
    assert window.save_to(tmp_path / "film.bdstyler")
    QApplication.processEvents()
    assert [c.time_ms for c in film.chapters] == [0, 60_000, 600_000]  # refused

    window.document.undo_stack.undo()  # the chapter added goes
    QApplication.processEvents()
    assert window.save_to(tmp_path / "film.bdstyler")
    QApplication.processEvents()
    assert [c.time_ms for c in film.chapters] == [0, 60_000]
    assert not window.document.is_modified
    assert raised == []


def test_the_selection_follows_a_chapter_whose_time_is_undone_or_redone(
    window: MainWindow, raised: list[BaseException]
) -> None:
    film = film_of(window)
    ops.add_chapter(window.document, film.id, 1_200_000, "Final")
    QApplication.processEvents()
    chapters = window._title_panel.chapters
    type_in_cell(chapters.table, 1, 0, "00:25:00.000")
    enter()
    QApplication.processEvents()  # the table is filled again at the next turn
    assert selected_chapters(window) == [2]

    window.document.undo_stack.undo()
    QApplication.processEvents()
    assert selected_chapters(window) == [1]
    window.document.undo_stack.redo()
    QApplication.processEvents()
    assert selected_chapters(window) == [2]

    chapters.remove_button.click()  # removes the chapter retimed, not the one that took its row
    assert [c.name for c in film.chapters] == ["D\u00e9but", "Final"]
    assert raised == []


def test_several_chapters_selected_follow_them_to_their_rows(
    window: MainWindow, raised: list[BaseException]
) -> None:
    film = film_of(window)
    ops.add_chapter(window.document, film.id, 1_200_000, "Final")
    ops.update_chapter(window.document, film.id, 1, time_ms=1_500_000)  # "Milieu" goes last
    QApplication.processEvents()
    table = window._title_panel.chapters.table
    table.selectRow(2)
    table.setSelectionMode(QTableWidget.SelectionMode.MultiSelection)
    table.selectRow(0)
    table.setSelectionMode(QTableWidget.SelectionMode.ExtendedSelection)
    assert selected_chapters(window) == [0, 2]

    window.document.undo_stack.undo()  # "Milieu" back before "Final"
    QApplication.processEvents()
    assert selected_chapters(window) == [0, 1]
    assert raised == []


def test_an_undo_that_takes_the_chapter_selected_away_selects_none(
    window: MainWindow, raised: list[BaseException]
) -> None:
    chapters = window._title_panel.chapters
    chapters.time_input.setText("00:05:00")
    chapters.time_input.returnPressed.emit()
    QApplication.processEvents()
    assert selected_chapters(window) == [1]

    window.document.undo_stack.undo()
    QApplication.processEvents()
    assert selected_chapters(window) == []
    assert not chapters.remove_button.isEnabled()
    assert raised == []


@pytest.mark.parametrize(
    ("column", "typed", "change", "expected"),
    [
        (1, "Le duel", {"time_ms": 660_000}, ("Le duel", 600_000)),
        (0, "00:12:00.000", {"name": "Renomm\u00e9"}, ("Milieu", 720_000)),
    ],
    ids=["name, time undone", "time, name undone"],
)
def test_what_is_typed_stays_while_the_other_value_of_its_chapter_is_undone(
    column: int,
    typed: str,
    change: dict[str, object],
    expected: tuple[str, int],
    window: MainWindow,
    raised: list[BaseException],
) -> None:
    film = film_of(window)
    ops.update_chapter(window.document, film.id, 1, **change)  # type: ignore[arg-type]
    QApplication.processEvents()
    type_in_cell(window._title_panel.chapters.table, 1, column, typed)

    window.document.undo_stack.undo()
    QApplication.processEvents()
    after = focused_line()
    assert after is not None and after.text() == typed
    enter()
    assert (film.chapters[1].name, film.chapters[1].time_ms) == expected
    assert raised == []


@pytest.mark.parametrize("track", ["subtitle", "audio"])
def test_duplicate_takes_the_buttons_that_a_typed_language_deselects(
    track: str, window: MainWindow, raised: list[BaseException]
) -> None:
    """The pop-up menu is made again as the language is entered."""
    film = film_of(window)
    window.make_title_popup(film.id)
    QApplication.processEvents()
    popup = film.popup
    assert popup is not None
    kind = ActionKind.SET_SUBTITLE if track == "subtitle" else ActionKind.SET_AUDIO
    english = next(
        b for b in popup.buttons() if b.actions and b.actions[0].kind is kind
        and b.actions[0].stream_number == 2
    )  # fmt: skip
    close = next(b for b in popup.buttons() if not b.actions)
    scene = window.current_scene()
    assert scene is not None and scene.menu_id == popup.id
    scene.select_ids([english.id, close.id])
    window.show_title(film.id)
    QApplication.processEvents()
    tables = window._title_panel
    table = (tables.subtitle_tracks if track == "subtitle" else tables.audio_tracks).table
    editor = type_in_cell(table, 1, LANGUAGE, "deu")
    count = len(popup.elements)

    QTest.keyClick(editor, Qt.Key.Key_D, Qt.KeyboardModifier.ControlModifier)
    QApplication.processEvents()
    tracks = film.subtitle_tracks if track == "subtitle" else film.audio_tracks
    assert tracks[1].language == "deu"
    assert len(popup.elements) == count + 2
    assert len(scene.selected_ids()) == 2
    assert raised == []


@pytest.mark.parametrize(
    "command", ["new menu", "menu duplicated", "pop-up menu made", "pop-up menu opened"]
)
def test_a_layer_name_typed_is_entered_before_the_menu_shown_changes(
    command: str, window: MainWindow, raised: list[BaseException]
) -> None:
    """These commands take no focus: the rows of the layers go with the menu, and the name."""
    film = film_of(window)
    if command == "pop-up menu opened":
        window.make_title_popup(film.id)
        window.open_menu(window.document.project.menus[0].id)
        QApplication.processEvents()
    scene = window.current_scene()
    assert scene is not None
    menu = scene.menu()
    assert menu is not None
    element = menu.elements[0]
    panel = window._navigation.layers_panel
    item = panel.element_item(element.id)
    panel.setFocus()
    panel.setCurrentItem(item, NAME)
    panel.editItem(item, NAME)
    editor = panel.viewport().findChild(QLineEdit)
    assert editor is not None and editor.hasFocus()
    editor.selectAll()
    QTest.keyClicks(editor, "Mon nom")

    if command == "new menu":
        window.act_new_menu.trigger()
    elif command == "menu duplicated":
        window.act_duplicate_menu.trigger()
    else:
        window.edit_title_popup(film.id)
    QApplication.processEvents()
    assert element.name == "Mon nom"
    assert raised == []


def chapter_list(window: MainWindow, tmp_path: Path) -> QWidget:
    table = window._title_panel.chapters.table
    table.selectRow(1)
    return table


def track_list(window: MainWindow, tmp_path: Path) -> QWidget:
    table = window._title_panel.audio_tracks.table
    table.selectRow(1)
    return table


def offset_box(window: MainWindow, tmp_path: Path) -> QWidget:
    window._title_panel.subtitle_tracks.table.selectRow(1)
    QApplication.processEvents()
    return window._title_panel.subtitle_track_box.offset_spin


#: A control of each kind in the panel of a title, and how to set it up to have the keys.
KINDS: dict[str, Callable[[MainWindow, Path], QWidget]] = {
    "panel": lambda window, tmp_path: window._title_panel,
    "section header": lambda window, tmp_path: window._title_panel.findChildren(
        QToolButton, "formSectionHeader"
    )[0],
    "label of the file": lambda window, tmp_path: window._title_panel.source_label,
    "button": lambda window, tmp_path: window._title_panel.report_button,
    "check box": lambda window, tmp_path: window._title_panel.start_check,
    "drop-down list": lambda window, tmp_path: window._title_panel.encoding_combo,
    "arrow": arrow("audio_tracks", "up"),
    "list of chapters": chapter_list,
    "list of tracks": track_list,
    "slider": picture_control("slider"),
    "number box": offset_box,
    "text field": lambda window, tmp_path: window._title_panel.name_edit,
}


@pytest.mark.parametrize("kind", list(KINDS))
def test_the_keys_of_a_control_of_the_panel_are_not_those_of_the_menu(
    kind: str, window: MainWindow, tmp_path: Path, raised: list[BaseException]
) -> None:
    """Delete and the keys that add a button or a text do nothing to the menu from the panel,
    whatever has the focus in it. Shortcuts with Ctrl or Alt and the function keys still work.
    """
    control = KINDS[kind](window, tmp_path)
    QApplication.processEvents()
    control.setFocus()
    assert control.hasFocus()
    scene = window.current_scene()
    assert scene is not None
    selected, elements = scene.selected_ids(), element_ids(window)
    assert selected  # an element that Delete would remove

    press(Qt.Key.Key_Delete, Qt.Key.Key_Backspace, Qt.Key.Key_B, Qt.Key.Key_T)
    assert element_ids(window) == elements and scene.selected_ids() == selected

    control.setFocus()
    grid = window.act_grid.isChecked()
    shortcut(window, Qt.Key.Key_Apostrophe)  # Ctrl+' : the grid
    assert window.act_grid.isChecked() != grid
    QTest.keyClick(QApplication.focusWidget(), Qt.Key.Key_Q, Qt.KeyboardModifier.AltModifier)
    assert window._header.search.hasFocus()  # Alt+Q: the search of commands
    control.setFocus()
    press(Qt.Key.Key_F5)
    assert window.act_simulation.isChecked()
    assert raised == []


@pytest.mark.parametrize("kind", ["list of chapters", "list of tracks"])
def test_delete_in_a_list_of_the_panel_changes_nothing_of_the_title(
    kind: str, window: MainWindow, tmp_path: Path, raised: list[BaseException]
) -> None:
    """A row selected is not taken out of its list either: the trash and "Remove" do that."""
    table = KINDS[kind](window, tmp_path)
    table.setFocus()
    before, elements = asdict(film_of(window)), element_ids(window)
    press(Qt.Key.Key_Delete, Qt.Key.Key_Backspace)
    assert focused_line() is None  # no cell emptied to be typed again
    assert asdict(film_of(window)) == before and element_ids(window) == elements
    assert raised == []


def test_delete_removes_the_selection_again_once_the_keys_are_back_on_the_menu(
    window: MainWindow, raised: list[BaseException]
) -> None:
    elements = element_ids(window)
    window._title_panel.report_button.setFocus()
    press(Qt.Key.Key_Delete)
    assert element_ids(window) == elements

    window.current_view().setFocus()
    press(Qt.Key.Key_Delete)
    assert len(element_ids(window)) == len(elements) - 1
    assert raised == []
