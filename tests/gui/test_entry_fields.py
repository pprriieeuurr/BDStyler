"""The fields of the properties panel that are written when their entry ends: the instant of a
video thumbnail, the file of a picture, the background of a menu.

A field that merely shows a value writes nothing back (an Undo would be undone as the field is
left), and a text being entered goes to what it was typed for, even when its form is taken down
under it, the focus still in it: the selection changed by a button that takes no focus, an undo.
"""

from __future__ import annotations

import sys
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QAccessible
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLineEdit

from bdstyler.core.chapters import format_timecode
from bdstyler.gui.commands import SetFieldCommand
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.main_window import MainWindow
from bdstyler.models import BackgroundKind, Button, ImageElement, Project, Rect, Title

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
