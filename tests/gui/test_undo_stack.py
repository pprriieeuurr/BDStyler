"""What is written while a step of the history is undone or redone.

A field that loses the focus because of what the step changes writes what was typed in it then.
Taken in at once, that write would delete the step being redone (the application ended without a
word) or be applied as a change that no Undo takes back.
"""

from __future__ import annotations

import sys
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLineEdit

from bdstyler.core.settings import SettingsStore
from bdstyler.gui import operations as ops
from bdstyler.gui.commands import (
    RemoveElementsCommand,
    RemoveMenuCommand,
    RemoveTitleCommand,
    SetFieldCommand,
)
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.modern.window import ModernWindow
from bdstyler.models import Project, TextElement, Title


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


# -- the fields of the window that lose the focus during an undo or a redo --------------------
@pytest.fixture
def raised(monkeypatch: pytest.MonkeyPatch) -> list[BaseException]:
    """What the slots raised: PySide hands it to ``sys.excepthook`` and goes on."""
    errors: list[BaseException] = []
    monkeypatch.setattr(sys, "excepthook", lambda _kind, error, _trace: errors.append(error))
    return errors


@pytest.fixture
def window(qapp: QApplication, sample_project: Project, tmp_path: Path) -> Iterator[ModernWindow]:
    """The modern window, where the panel of a title goes as the selection of the menu changes."""
    store = SettingsStore(tmp_path / "settings.json", environ={"PATH": ""})
    win = ModernWindow(ProjectDocument(sample_project), restore_state=False, settings=store)
    win.report_error = lambda title, text: pytest.fail(f"{title}: {text}")
    win.ask_save_changes = lambda: pytest.fail("asked about unsaved changes")
    win.resize(1400, 850)
    win.show()
    win.activateWindow()
    qapp.processEvents()
    yield win
    win.document.undo_stack.setClean()  # nothing to ask as it closes


def select_all_of_the_menu(window: ModernWindow) -> None:
    menu = window.document.project.menus[0]
    window.open_menu(menu.id)
    scene = window.current_scene()
    assert scene is not None
    scene.select_ids([element.id for element in menu.elements])
    QApplication.processEvents()


def type_a_chapter_name(
    window: ModernWindow, title: Title, row: int, text: str, *, column: int = 1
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
    window: ModernWindow, raised: list[BaseException]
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
    window: ModernWindow, raised: list[BaseException]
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
