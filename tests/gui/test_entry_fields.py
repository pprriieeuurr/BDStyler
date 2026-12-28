"""The fields of the properties panel that are written when their entry ends: the instant of a
video thumbnail, the file of a picture, the background of a menu, the font family typed.

A field that merely shows a value writes nothing back (an Undo would be undone as the field is
left), and a text being entered goes to what it was typed for, even when its form is taken down
under it, the focus still in it: the selection changed by a button that takes no focus, an undo.
"""

from __future__ import annotations

import sys
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
import shiboken6
from PySide6.QtCore import Qt
from PySide6.QtGui import QAccessible, QFontDatabase
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFontComboBox, QLineEdit

from bdstyler.core.chapters import format_timecode
from bdstyler.gui import operations as ops
from bdstyler.gui.commands import SetFieldCommand
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.main_window import MainWindow
from bdstyler.models import (
    BackgroundKind,
    Button,
    ElementKind,
    ImageElement,
    Project,
    Rect,
    Title,
)

#: The instant of the thumbnail of ``btn-play``, the one typed, and the files.
INSTANT, TYPED = 51_000, 42_000
FIRST, SECOND = Path("menus/avant.png"), Path("menus/apres.png")


@pytest.fixture
def project(sample_project: Project, with_a_thumbnail: Callable[..., Title]) -> Project:
    """The sample project: ``btn-play`` shows its film at ``INSTANT``, the main menu has a picture,
    and the menu of the chapters has one for its background."""
    with_a_thumbnail(sample_project)
    main, chapters = sample_project.menus
    button = main.get_button("btn-play")
    assert button is not None
    button.thumbnail_time_ms = INSTANT
    main.elements.append(ImageElement(id="picture", path=FIRST, rect=Rect(900, 100, 200, 100)))
    chapters.background.kind = BackgroundKind.IMAGE
    chapters.background.image_path = FIRST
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
    qapp.processEvents()
    yield win
    win.document.undo_stack.setClean()  # nothing to ask as it closes


def open_form(window: MainWindow, menu: int, *ids: str) -> None:
    """Opens the menu of that number and selects those elements: the panel shows their form."""
    window.open_menu(window.document.project.menus[menu].id)
    scene = window.current_scene()
    assert scene is not None
    scene.select_ids(list(ids))
    QApplication.processEvents()


def field(window: MainWindow, shows: str) -> QLineEdit:
    """The field of the panel that shows that text."""
    [found] = [
        edit
        for edit in window._props.findChildren(QLineEdit)
        if edit.isVisible() and edit.text() == shows
    ]
    return found


def type_in(edit: QLineEdit, text: str, *, enter: bool) -> None:
    edit.setFocus()
    assert edit.hasFocus()
    edit.selectAll()
    QTest.keyClicks(edit, text)
    if enter:
        QTest.keyClick(edit, Qt.Key.Key_Return)
    QApplication.processEvents()


def leave(window: MainWindow) -> None:
    view = window.current_view()
    assert view is not None
    view.setFocus()
    QApplication.processEvents()


def instant(window: MainWindow) -> int:
    button = window.document.project.menus[0].get_button("btn-play")
    assert isinstance(button, Button)
    return button.thumbnail_time_ms


def picture(window: MainWindow) -> Path | None:
    element = window.document.project.menus[0].get_element("picture")
    assert isinstance(element, ImageElement)
    return element.path


def background(window: MainWindow) -> Path | None:
    return window.document.project.menus[1].background.image_path


#: Each field: the menu and the element whose form holds it, what it shows, the text typed, how
#: its value is read, and the value before and after.
FIELDS = {
    "instant": (0, ["btn-play"], format_timecode(INSTANT), "00:00:42.000", instant, INSTANT, TYPED),
    "picture": (0, ["picture"], str(FIRST), str(SECOND), picture, FIRST, SECOND),
    "background": (1, [], str(FIRST), str(SECOND), background, FIRST, SECOND),
}


@pytest.mark.parametrize(
    "name, label", [("instant", "Instant"), ("picture", "Fichier"), ("background", "Image")]
)
def test_a_field_is_called_by_the_name_of_its_row(
    name: str, label: str, window: MainWindow
) -> None:
    """What a screen reader says: the name of a row went to the box around a field with buttons."""
    menu, ids, shows = FIELDS[name][:3]
    open_form(window, menu, *ids)
    found = QAccessible.queryAccessibleInterface(field(window, shows))
    assert found.text(QAccessible.Text.Name) == label


@pytest.mark.parametrize("name", list(FIELDS))
def test_an_undone_entry_is_not_written_back_when_the_field_is_left(
    name: str, window: MainWindow, raised: list[BaseException]
) -> None:
    menu, ids, shows, typed, value, before, after = FIELDS[name]
    open_form(window, menu, *ids)
    stack = window.document.undo_stack
    edit = field(window, shows)
    type_in(edit, typed, enter=True)
    assert value(window) == after and stack.count() == 1

    stack.undo()  # as the "Undo" of the toolbar does: it takes no focus
    QApplication.processEvents()
    assert value(window) == before
    assert field(window, shows)  # the field follows
    leave(window)
    assert value(window) == before
    assert stack.canRedo() and stack.count() == 1
    assert raised == []


@pytest.mark.parametrize("name", ["instant", "picture"])
def test_a_field_left_as_it_was_shows_what_an_undo_gave_back(
    name: str, window: MainWindow, raised: list[BaseException]
) -> None:
    """A text typed is left in the field as the value is undone under it; typed back to what the
    field was given, nothing was entered, and the field shows the value again."""
    menu, ids, shows, typed, value, before, _after = FIELDS[name]
    open_form(window, menu, *ids)
    stack = window.document.undo_stack
    edit = field(window, shows)
    type_in(edit, typed, enter=True)
    type_in(edit, "00:00:43.000" if name == "instant" else str(Path("autre.png")), enter=False)

    stack.undo()
    QApplication.processEvents()
    assert value(window) == before
    type_in(edit, typed, enter=False)
    leave(window)
    assert value(window) == before
    assert edit.text() == shows
    assert stack.canRedo() and stack.count() == 1
    assert raised == []


@pytest.mark.parametrize("name", ["instant", "picture"])
def test_an_entry_under_way_goes_to_the_element_it_was_typed_for(
    name: str, window: MainWindow, raised: list[BaseException]
) -> None:
    """The selection changes while the field has the focus, as "Duplicate" or a tool of the
    ribbon make it change."""
    menu, ids, shows, typed, value, before, after = FIELDS[name]
    open_form(window, menu, *ids)
    other = window.document.project.menus[0].get_button("btn-scenes")
    assert other is not None
    type_in(field(window, shows), typed, enter=False)
    assert value(window) == before

    scene = window.current_scene()
    assert scene is not None
    scene.select_ids([other.id])
    QApplication.processEvents()
    assert value(window) == after
    assert other.thumbnail_time_ms == 0
    assert window.document.undo_stack.count() == 1
    assert raised == []


def test_an_entry_under_way_for_an_element_that_is_gone_is_dropped(
    window: MainWindow, raised: list[BaseException]
) -> None:
    open_form(window, 0, "picture")
    scene = window.current_scene()
    assert scene is not None
    type_in(field(window, str(FIRST)), str(SECOND), enter=False)
    window.delete_selection()
    QApplication.processEvents()
    stack = window.document.undo_stack
    assert window.document.project.menus[0].get_element("picture") is None
    assert stack.count() == 1
    stack.undo()
    assert picture(window) == FIRST
    assert raised == []


def test_an_undo_is_not_pushed_into_by_a_form_that_it_replaces(
    window: MainWindow, raised: list[BaseException]
) -> None:
    """The form of a menu is built again as the menu changes: an undo takes it down while a text
    is being entered. The text is then written after the undo, as a step of its own."""
    open_form(window, 1)
    stack = window.document.undo_stack
    menu = window.document.project.menus[1]
    stack.push(SetFieldCommand.for_menu(window.document, menu.id, "name", "Scènes", "Renommer"))
    open_form(window, 1)
    type_in(field(window, str(FIRST)), str(SECOND), enter=False)

    stack.undo()
    QApplication.processEvents()
    assert menu.name == "Chapitres" and background(window) == SECOND
    assert stack.count() == stack.index() == 1 and not stack.isClean()
    stack.undo()
    assert background(window) == FIRST
    assert raised == []


#: A family that the test adds to the list: those of the machine differ from system to system.
ADDED = "Liberation Sans"


@pytest.fixture
def added_family(qapp: QApplication, bundled_fonts: Path) -> Iterator[str]:
    font = QFontDatabase.addApplicationFont(str(bundled_fonts / "LiberationSans-Regular.ttf"))
    assert ADDED in QFontDatabase.applicationFontFamilies(font)
    yield ADDED
    QFontDatabase.removeApplicationFont(font)


def font_list(window: MainWindow) -> QFontComboBox:
    """The font list of the element whose form is shown, on the "Style" tab."""
    window._props.set_tab("style")
    QApplication.processEvents()
    [found] = [c for c in window._props.findChildren(QFontComboBox) if c.isVisible()]
    return found


def family_to_type(window: MainWindow) -> str:
    """A family of the list other than the one that it shows for the project's: where Arial is
    not installed (Linux), the list shows "Liberation Sans" for it, and a name typed that is
    already shown changes nothing.
    """
    shown = font_list(window).lineEdit().text()
    return next(n for n in [ADDED, *QFontDatabase.families()] if n != shown and n.isascii())


def family_of(window: MainWindow, element_id: str) -> str:
    element = window.document.project.menus[0].get_button(element_id)
    assert element is not None
    return element.font.family


def select(window: MainWindow, element_id: str) -> None:
    """As "Duplicate" or a tool of the ribbon change the selection: no focus is taken."""
    scene = window.current_scene()
    assert scene is not None
    scene.select_ids([element_id])
    QApplication.processEvents()


def test_a_family_typed_goes_to_the_element_it_was_typed_for(
    window: MainWindow, added_family: str, raised: list[BaseException]
) -> None:
    open_form(window, 0, "btn-play")
    before = family_of(window, "btn-play")
    typed = family_to_type(window)
    assert before != typed
    type_in(font_list(window).lineEdit(), typed.lower(), enter=False)
    assert family_of(window, "btn-play") == before

    select(window, "btn-scenes")
    assert family_of(window, "btn-play") == typed
    assert family_of(window, "btn-scenes") == before
    assert window.document.undo_stack.count() == 1
    assert raised == []


def test_a_family_typed_and_entered_is_one_step(
    window: MainWindow, added_family: str, raised: list[BaseException]
) -> None:
    open_form(window, 0, "btn-play")
    fonts = font_list(window)
    typed = family_to_type(window)
    type_in(fonts.lineEdit(), typed, enter=True)
    assert family_of(window, "btn-play") == typed
    leave(window)
    select(window, "btn-scenes")
    assert window.document.undo_stack.count() == 1
    assert raised == []


@pytest.mark.parametrize("typed", ["Nope Sans", "", "\n"], ids=["unknown", "left", "entered"])
def test_no_family_is_written_that_was_not_chosen(
    typed: str, window: MainWindow, added_family: str, raised: list[BaseException]
) -> None:
    """A name that no family has, or nothing typed for a family not installed (the list shows
    another one), even entered: none is written, as the form is taken down under the list."""
    button = window.document.project.menus[0].get_button("btn-play")
    assert button is not None
    button.font.family = "Nope Sans Nowhere"
    open_form(window, 0, "btn-play")
    fonts = font_list(window)
    fonts.setFocus()
    if typed == "\n":
        QTest.keyClick(fonts.lineEdit(), Qt.Key.Key_Return)
    elif typed:
        type_in(fonts.lineEdit(), typed, enter=False)
    select(window, "btn-scenes")
    assert family_of(window, "btn-play") == "Nope Sans Nowhere"
    assert window.document.undo_stack.count() == 0
    assert raised == []


def test_a_family_typed_stays_while_another_step_is_undone(
    window: MainWindow, added_family: str, raised: list[BaseException]
) -> None:
    open_form(window, 0, "btn-play")
    stack = window.document.undo_stack
    menu = window.document.project.menus[0]
    stack.push(
        SetFieldCommand.for_element(window.document, menu.id, "btn-play", "name", "Play", "Nom")
    )
    fonts = font_list(window)
    typed = family_to_type(window)
    type_in(fonts.lineEdit(), typed, enter=False)

    stack.undo()
    QApplication.processEvents()
    assert fonts.lineEdit().text() == typed
    leave(window)
    assert family_of(window, "btn-play") == typed
    assert raised == []


def test_an_undone_family_is_not_written_back(
    window: MainWindow, added_family: str, raised: list[BaseException]
) -> None:
    open_form(window, 0, "btn-play")
    stack = window.document.undo_stack
    before = family_of(window, "btn-play")
    fonts = font_list(window)
    type_in(fonts.lineEdit(), family_to_type(window), enter=True)
    type_in(fonts.lineEdit(), before, enter=False)

    stack.undo()
    QApplication.processEvents()
    assert family_of(window, "btn-play") == before
    leave(window)
    select(window, "btn-scenes")
    assert family_of(window, "btn-play") == before
    assert stack.canRedo() and stack.count() == 1
    assert raised == []


def test_a_family_typed_is_not_written_over_an_undo_that_takes_its_form_down(
    window: MainWindow, added_family: str, raised: list[BaseException]
) -> None:
    """The Undo of another menu added builds the form again: writing the family typed after it
    would drop that step, which can be redone."""
    ops.add_menu(window.document)
    open_form(window, 0, "btn-play")
    before = family_of(window, "btn-play")
    stack = window.document.undo_stack
    type_in(font_list(window).lineEdit(), family_to_type(window), enter=False)

    stack.undo()
    QApplication.processEvents()
    assert stack.canRedo() and stack.count() == 1
    assert family_of(window, "btn-play") == before
    assert raised == []


@pytest.mark.parametrize("gesture", ["duplicate", "add"])
def test_a_family_typed_is_entered_before_an_element_is_added(
    gesture: str, window: MainWindow, added_family: str, raised: list[BaseException]
) -> None:
    open_form(window, 0, "btn-play")
    typed = family_to_type(window)
    type_in(font_list(window).lineEdit(), typed, enter=False)
    menu = window.document.project.menus[0]
    count = len(menu.elements)

    if gesture == "duplicate":
        window.duplicate_selection()  # as Ctrl+D does: it takes no focus
    else:
        assert window.add_element(ElementKind.TEXT) is not None
    QApplication.processEvents()
    assert family_of(window, "btn-play") == typed
    scene = window.current_scene()
    assert scene is not None
    [added] = scene.selected_ids()
    if gesture == "duplicate":
        assert family_of(window, added) == typed
    window.document.undo_stack.undo()  # the element added, not the family
    assert len(menu.elements) == count and family_of(window, "btn-play") == typed
    assert raised == []


@pytest.mark.parametrize("name", [*FIELDS, "family"])
def test_saving_the_project_enters_what_is_typed(
    name: str, window: MainWindow, added_family: str, tmp_path: Path, raised: list[BaseException]
) -> None:
    if name == "family":
        open_form(window, 0, "btn-play")
        typed_family = family_to_type(window)
        type_in(font_list(window).lineEdit(), typed_family, enter=False)
    else:
        menu, ids, shows, typed, value, _before, after = FIELDS[name]
        open_form(window, menu, *ids)
        type_in(field(window, shows), typed, enter=False)

    assert window.save_to(tmp_path / "film.bdstyler")  # Ctrl+S takes no focus
    QApplication.processEvents()
    if name == "family":
        assert family_of(window, "btn-play") == typed_family
    else:
        assert value(window) == after
    assert not window.document.is_modified
    assert window.document.undo_stack.count() == 1
    assert QApplication.focusWidget() is not None
    assert raised == []


def test_saving_keeps_the_selection_of_the_field(
    window: MainWindow, tmp_path: Path, raised: list[BaseException]
) -> None:
    """Ctrl+S leaves the field as it was: what is typed next replaces what was selected."""
    open_form(window, 0, "picture")
    edit = field(window, str(FIRST))
    type_in(edit, str(Path("menus/autre.png")), enter=False)
    edit.setSelection(0, 5)

    assert window.save_to(tmp_path / "film.bdstyler")
    QApplication.processEvents()
    assert edit.hasFocus() and edit.selectedText() == "menus"
    QTest.keyClicks(edit, "images")
    leave(window)
    assert picture(window) == Path("images/autre.png")
    assert raised == []


def test_a_window_destroyed_in_the_font_list_raises_nothing(
    project: Project, added_family: str, raised: list[BaseException]
) -> None:
    win = MainWindow(ProjectDocument(project), restore_state=False)
    win.show()
    win.activateWindow()
    QApplication.processEvents()
    open_form(win, 0, "btn-play")
    type_in(font_list(win).lineEdit(), family_to_type(win), enter=False)
    win.document.undo_stack.setClean()

    shiboken6.delete(win)
    QApplication.processEvents()
    assert raised == []


def test_saving_in_an_untouched_font_list_writes_no_family(
    window: MainWindow, added_family: str, tmp_path: Path, raised: list[BaseException]
) -> None:
    button = window.document.project.menus[0].get_button("btn-play")
    assert button is not None
    button.font.family = "Nope Sans Nowhere"  # the list shows another one
    open_form(window, 0, "btn-play")
    font_list(window).setFocus()

    assert window.save_to(tmp_path / "film.bdstyler")
    assert family_of(window, "btn-play") == "Nope Sans Nowhere"
    assert window.document.undo_stack.count() == 0
    assert raised == []


def test_saving_an_instant_half_typed_leaves_it_to_be_finished(
    window: MainWindow, tmp_path: Path, raised: list[BaseException]
) -> None:
    open_form(window, 0, "btn-play")
    edit = field(window, format_timecode(INSTANT))
    type_in(edit, "00:05:", enter=False)

    assert window.save_to(tmp_path / "film.bdstyler")
    QApplication.processEvents()
    assert edit.text() == "00:05:" and instant(window) == INSTANT
    QTest.keyClicks(edit, "30")
    leave(window)
    assert instant(window) == 330_000
    assert raised == []


def test_saving_a_path_leaves_the_cursor_where_it_was(
    window: MainWindow, tmp_path: Path, raised: list[BaseException]
) -> None:
    open_form(window, 0, "picture")
    edit = field(window, str(FIRST))
    type_in(edit, "images/photo.png", enter=False)  # a "/" that the project writes otherwise
    edit.setCursorPosition(2)

    assert window.save_to(tmp_path / "film.bdstyler")
    QApplication.processEvents()
    assert picture(window) == Path("images/photo.png")
    assert edit.text() == "images/photo.png" and edit.cursorPosition() == 2
    QTest.keyClicks(edit, "X")
    leave(window)
    assert picture(window) == Path("imXages/photo.png")
    assert raised == []


def test_an_undo_after_saving_an_entry_is_not_written_over(
    window: MainWindow, tmp_path: Path, raised: list[BaseException]
) -> None:
    """The field still holds what was typed, not as the project writes it: an Undo shows the
    value that it gives back, and leaving the field writes nothing.
    """
    open_form(window, 0, "btn-play")
    edit = field(window, format_timecode(INSTANT))
    type_in(edit, "1:30", enter=False)
    assert window.save_to(tmp_path / "film.bdstyler")
    QApplication.processEvents()
    assert instant(window) == 90_000 and edit.text() == "1:30"
    stack = window.document.undo_stack
    assert stack.count() == 1

    stack.undo()
    QApplication.processEvents()
    assert edit.text() == format_timecode(INSTANT)
    leave(window)
    assert instant(window) == INSTANT and stack.canRedo()
    assert raised == []


def test_saving_in_the_font_list_keeps_a_name_half_typed(
    window: MainWindow, added_family: str, tmp_path: Path, raised: list[BaseException]
) -> None:
    open_form(window, 0, "btn-play")
    edit = font_list(window).lineEdit()
    typed = family_to_type(window)
    edit.setFocus()
    edit.selectAll()
    QTest.keyClick(edit, Qt.Key.Key_Delete)

    assert window.save_to(tmp_path / "film.bdstyler")
    QApplication.processEvents()
    assert edit.text() == ""
    QTest.keyClicks(edit, typed)
    leave(window)
    assert family_of(window, "btn-play") == typed
    assert raised == []


def test_an_undo_after_saving_a_family_is_not_written_over(
    window: MainWindow, added_family: str, tmp_path: Path, raised: list[BaseException]
) -> None:
    open_form(window, 0, "btn-play")
    before = family_of(window, "btn-play")
    edit = font_list(window).lineEdit()
    typed = family_to_type(window)
    type_in(edit, typed.lower(), enter=False)
    assert window.save_to(tmp_path / "film.bdstyler")
    QApplication.processEvents()
    assert family_of(window, "btn-play") == typed
    assert edit.text().lower() == typed.lower() and window.document.undo_stack.count() == 1

    window.document.undo_stack.undo()
    QApplication.processEvents()
    leave(window)
    assert family_of(window, "btn-play") == before and window.document.undo_stack.canRedo()
    assert raised == []
