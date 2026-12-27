"""What is written while a step of the history is undone or redone.

A field that loses the focus because of what the step changes writes what was typed in it then.
Taken in at once, that write would delete the step being redone (the application ended without a
word) or be applied as a change that no Undo takes back.
"""

from __future__ import annotations

import sys
from collections.abc import Callable, Iterator
from typing import Any

import pytest
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLineEdit

from bdstyler.core.chapter_menus import ChapterMenuOptions
from bdstyler.core.standard_popup import standard_popup
from bdstyler.gui import operations as ops
from bdstyler.gui.chapter_menu_ops import generate_chapter_menu
from bdstyler.gui.commands import (
    RemoveElementsCommand,
    RemoveMenuCommand,
    RemoveTitleCommand,
    SetFieldCommand,
)
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.main_window import MainWindow
from bdstyler.models import (
    MediaInfo,
    Project,
    Rect,
    SubtitleStreamInfo,
    SubtitleTrack,
    TextElement,
    Title,
    VideoStreamInfo,
    to_jsonable,
)


def once(signal: Any, write: Callable[[], None]) -> None:
    """``write`` runs the first time ``signal`` is emitted, as a field would write then."""
    done: list[bool] = []

    def first(*_args: object) -> None:
        if not done:
            done.append(True)
            write()

    signal.connect(first)


def rename(doc: ProjectDocument, menu_id: str, name: str, *, grouped: bool = False) -> None:
    command = SetFieldCommand.for_menu(doc, menu_id, "name", name, "Renommer")
    if grouped:
        with doc.macro("Renommer"):
            doc.undo_stack.push(command)
    else:
        doc.undo_stack.push(command)


@pytest.mark.parametrize("grouped", [False, True], ids=["step", "group"])
@pytest.mark.parametrize("way", ["undo", "redo"])
def test_what_is_written_while_a_step_is_under_way_comes_after_it(
    way: str, grouped: bool, qapp: QApplication, sample_project: Project
) -> None:
    doc = ProjectDocument(sample_project)
    menu = doc.project.menus[1]
    before, stack = menu.name, doc.undo_stack
    rename(doc, menu.id, "Première")
    if way == "redo":
        stack.undo()

    once(doc.menuChanged, lambda: rename(doc, menu.id, "Tardive", grouped=grouped))
    stack.undo() if way == "undo" else stack.redo()

    assert menu.name == "Tardive" and not stack.isClean()
    # after an undo, the late write replaces the step undone; after a redo, it follows it
    assert stack.count() == stack.index() == (1 if way == "undo" else 2)
    stack.undo()
    assert menu.name == (before if way == "undo" else "Première")
    while stack.canUndo():
        stack.undo()
    assert menu.name == before and stack.isClean()


@pytest.mark.parametrize("grouped", [False, True], ids=["step", "group"])
@pytest.mark.parametrize("target", ["element", "menu", "title"])
def test_what_is_written_in_what_the_step_removes_is_dropped(
    target: str,
    grouped: bool,
    qapp: QApplication,
    sample_project: Project,
    raised: list[BaseException],
) -> None:
    """A field left at the first command of a step, written for what the next one removes: taken
    in after the step, it raised, in the middle of a group that then stayed open."""
    doc = ProjectDocument(sample_project)
    main, other = doc.project.menus
    film = doc.project.titles[0]
    stack = doc.undo_stack
    removal = {
        "element": lambda: RemoveElementsCommand(doc, main.id, ["btn-scenes"]),
        "menu": lambda: RemoveMenuCommand(doc, other.id),
        "title": lambda: RemoveTitleCommand(doc, film.id),
    }[target]
    command = {
        "element": lambda: SetFieldCommand.for_element(
            doc, main.id, "btn-scenes", "label", "Tard", "Renommer"
        ),
        "menu": lambda: SetFieldCommand.for_menu(doc, other.id, "name", "Tard", "Renommer"),
        "title": lambda: SetFieldCommand.for_title(doc, film.id, "name", "Tard", "Renommer"),
    }[target]

    def write() -> None:
        if grouped:
            with doc.macro("Renommer"):
                stack.push(command())
        else:
            stack.push(command())

    with doc.macro("Supprimer"):
        stack.push(RemoveElementsCommand(doc, main.id, [main.elements[0].id]))
        stack.push(removal())
    stack.undo()

    once(doc.elementRemoved, write)
    stack.redo()

    assert raised == []
    assert stack.count() == stack.index() == 1  # nothing came after it, not even an empty group
    stack.undo()
    assert stack.isClean()
    rename(doc, other.id, "Après")  # the history takes in what is done next
    assert stack.count() == stack.index() == 1 and not stack.isClean()


@pytest.mark.parametrize("way", ["delete", "redo"])
def test_a_delay_written_as_buttons_of_a_popup_menu_go_does_not_bring_them_back(
    way: str, qapp: QApplication, sample_project: Project, raised: list[BaseException]
) -> None:
    """A delay still typed is written while a step takes buttons of the pop-up menu away (Delete,
    or the redo of it). It took that menu for the standard one still, as the delay written before
    had found it, and made it again: the buttons came back."""
    film = sample_project.titles[0]
    film.subtitle_tracks = [SubtitleTrack(stream_index=3, language="fre")]
    film.popup = standard_popup(sample_project, film)
    popup_id, gone = film.popup.id, [button.id for button in film.popup.buttons()][-2:]
    left = len(film.popup.elements) - len(gone)
    doc = ProjectDocument(sample_project)
    stack = doc.undo_stack
    start = to_jsonable(doc.project)
    ops.set_subtitle_track_offset(doc, film.id, 0, 500, mergeable=True)

    def delete() -> None:
        ops.delete_elements(doc, popup_id, gone)

    def write() -> None:
        ops.set_subtitle_track_offset(doc, film.id, 0, 700, mergeable=True)

    if way == "redo":
        delete()
        stack.undo()
        once(doc.elementRemoved, write)
        stack.redo()
    else:
        once(doc.elementRemoved, write)
        delete()

    assert len(doc.require_menu(popup_id).elements) == left  # made again, it had one more
    assert doc.require_title(film.id).subtitle_tracks[0].offset_ms == 700
    assert raised == []
    while stack.canUndo():
        stack.undo()
    assert to_jsonable(doc.project) == start and stack.isClean()


@pytest.mark.parametrize("field", ["language", "delay"])
def test_what_is_written_as_elements_of_a_popup_menu_go_leaves_them_to_undo(
    field: str, qapp: QApplication, sample_project: Project, raised: list[BaseException]
) -> None:
    """A value still typed is written while Delete takes elements of the pop-up menu away, one's
    own first. Taken in half way through, it found the standard menu and made it again: Undo no
    longer gave the element back, or a delay typed later made the menu again without it."""
    film = sample_project.titles[0]
    film.media = MediaInfo(
        path=film.source_path,
        duration_ms=1_800_000,
        video=VideoStreamInfo(codec="h264", width=1920, height=1080),
        subtitles=[SubtitleStreamInfo(index=3, codec="subrip", language="fre")],
    )
    film.subtitle_tracks = [SubtitleTrack(stream_index=3, language="fre")]
    film.popup = standard_popup(sample_project, film)
    popup_id, gone = film.popup.id, ["mine", film.popup.buttons()[-1].id]
    film.popup.elements.append(TextElement(id="mine", text="Texte", rect=Rect(200, 100, 300, 60)))
    doc = ProjectDocument(sample_project)
    stack = doc.undo_stack
    start = to_jsonable(doc.project)
    ops.set_subtitle_track_offset(doc, film.id, 0, 500, mergeable=True)
    stack.setClean()  # saved: what is written next does not merge into this step

    def write() -> None:
        if field == "language":
            ops.set_subtitle_track_language(doc, film.id, 0, "ger")
        else:
            ops.set_subtitle_track_offset(doc, film.id, 0, 700, mergeable=True)

    once(doc.elementRemoved, write)
    ops.delete_elements(doc, popup_id, gone)

    track = doc.require_title(film.id).subtitle_tracks[0]
    written = ("ger", 500) if field == "language" else ("fre", 700)
    assert (track.language, track.offset_ms) == written
    while doc.require_menu(popup_id).get_element("mine") is None:
        stack.undo()
    ops.set_subtitle_track_offset(doc, film.id, 0, 900, mergeable=True)
    assert doc.require_menu(popup_id).get_element("mine") is not None
    while stack.canUndo():
        stack.undo()
    assert to_jsonable(doc.project) == start and raised == []


# -- the fields of the window that lose the focus during an undo or a redo --------------------
@pytest.fixture
def raised(monkeypatch: pytest.MonkeyPatch) -> list[BaseException]:
    """What the slots raised: PySide hands it to ``sys.excepthook`` and goes on."""
    errors: list[BaseException] = []
    monkeypatch.setattr(sys, "excepthook", lambda _kind, error, _trace: errors.append(error))
    return errors


@pytest.fixture
def window(qapp: QApplication, sample_project: Project) -> Iterator[MainWindow]:
    win = MainWindow(ProjectDocument(sample_project), restore_state=False)
    win.report_error = lambda title, text: pytest.fail(f"{title}: {text}")
    win.ask_save_changes = lambda: pytest.fail("asked about unsaved changes")
    win.resize(1400, 850)
    win.show()
    win.activateWindow()
    qapp.processEvents()
    yield win
    win.document.undo_stack.setClean()  # nothing to ask as it closes


def select_all_of_the_menu(window: MainWindow) -> None:
    menu = window.document.project.menus[0]
    window.open_menu(menu.id)
    scene = window.current_scene()
    assert scene is not None
    scene.select_ids([element.id for element in menu.elements])
    QApplication.processEvents()


def type_a_chapter_name(
    window: MainWindow, title: Title, row: int, text: str, *, column: int = 1
) -> None:
    """Opens a cell of a chapter in the panel of the title (that of its name; ``column`` 0:
    of its start), and types in it without entering."""
    window.show_title(title.id)
    QApplication.processEvents()
    table = window._title_panel.chapters.table
    table.editItem(table.item(row, column))
    editor = QApplication.focusWidget()
    assert isinstance(editor, QLineEdit)
    editor.selectAll()
    QTest.keyClicks(editor, text)


def names(title: Title) -> list[str]:
    return [chapter.name for chapter in title.chapters]


def test_a_redo_keeps_its_step_while_a_name_is_typed_in_the_title_panel(
    window: MainWindow, raised: list[BaseException]
) -> None:
    """The redo takes the selected element away, so the panel of the title goes and the cell
    being typed in commits: the application ended there, without a word."""
    doc = window.document
    menu, film = doc.project.menus[0], doc.project.titles[0]
    ops.delete_elements(doc, menu.id, ["btn-scenes"])
    doc.undo_stack.undo()
    select_all_of_the_menu(window)
    type_a_chapter_name(window, film, 1, "Fin")

    window._redo()  # as the "Redo" of the title bar does: it takes no focus
    QApplication.processEvents()

    stack = doc.undo_stack
    assert menu.get_element("btn-scenes") is None and names(film) == ["Début", "Fin"]
    assert stack.count() == stack.index() == 2
    stack.undo()
    assert names(film) == ["Début", "Milieu"]
    stack.undo()
    assert menu.get_element("btn-scenes") is not None and stack.isClean()
    assert raised == []


def test_an_undo_does_not_leave_a_name_typed_in_the_title_panel_unsaved_and_done(
    window: MainWindow, raised: list[BaseException]
) -> None:
    doc = window.document
    menu, film = doc.project.menus[0], doc.project.titles[0]
    text = TextElement(id="added", text="Texte", rect=menu.elements[0].rect)
    ops.add_element(doc, menu.id, text)
    select_all_of_the_menu(window)
    type_a_chapter_name(window, film, 1, "Fin")

    window._undo()
    QApplication.processEvents()

    stack = doc.undo_stack
    assert menu.get_element("added") is None and names(film) == ["Début", "Fin"]
    assert stack.count() == stack.index() == 1 and not stack.isClean()
    stack.undo()
    assert names(film) == ["Début", "Milieu"] and stack.isClean()
    assert raised == []


def test_a_redo_that_removes_a_title_with_a_popup_menu_drops_the_cell_still_open(
    window: MainWindow, raised: list[BaseException]
) -> None:
    """The pop-up menu goes before the title does: the panel hides, and the cell commits for a
    title that is no longer there."""
    doc = window.document
    film = doc.project.titles[0]
    ops.add_popup(doc, film.id)
    ops.delete_title(doc, film.id)
    doc.undo_stack.undo()
    type_a_chapter_name(window, doc.project.titles[0], 1, "Fin")

    window._redo()
    QApplication.processEvents()

    assert doc.project.get_title(film.id) is None
    assert doc.undo_stack.count() == doc.undo_stack.index() == 2
    assert raised == []


def test_an_undo_that_takes_away_a_button_whose_picture_follows_the_chapter_typed(
    window: MainWindow, raised: list[BaseException]
) -> None:
    """The start of a chapter moves the pictures of the buttons too, in one group; for a button
    that the undo takes away, there is nothing to move: written, the move raised, the group stayed
    open, and Undo and Redo were dead."""
    doc = window.document
    film = doc.project.titles[0]
    video = VideoStreamInfo(codec="h264", width=1920, height=1080)
    film.media = MediaInfo(path=film.source_path, duration_ms=1_800_000, video=video)
    [page_id] = generate_chapter_menu(doc, film.id, ChapterMenuOptions(thumbnails=True))
    doc.undo_stack.clear()
    doc.undo_stack.setClean()
    page = doc.project.get_menu(page_id)
    assert page is not None
    kept = [button for button in page.buttons() if button.thumbnail_title_id == film.id]
    assert len(kept) == 2
    window.open_menu(page_id)
    scene = window.current_scene()
    assert scene is not None
    scene.select_ids([button.id for button in kept])
    QApplication.processEvents()
    window.act_duplicate.trigger()
    QApplication.processEvents()
    type_a_chapter_name(window, film, 0, "00:00:30.000", column=0)

    window._undo()  # the copies go: the panel of the title with them
    QApplication.processEvents()

    stack = doc.undo_stack
    assert raised == []
    assert [chapter.time_ms for chapter in film.chapters] == [30_000, 600_000]
    assert sorted(button.thumbnail_time_ms for button in kept) == [31_000, 601_000]
    assert stack.canUndo() and stack.count() == stack.index() == 1
    stack.undo()
    assert [chapter.time_ms for chapter in film.chapters] == [0, 600_000] and stack.isClean()
