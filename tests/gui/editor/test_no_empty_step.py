"""Choosing again what is already chosen is not a change.

Qt says ``activated`` when the entry a list already shows is clicked again, and "Set as main
menu" stays offered on the main menu: each used to record an undo step that undid nothing, and
a project just saved was marked as modified.
"""

from __future__ import annotations

from PySide6.QtWidgets import QApplication, QComboBox, QFontComboBox

from bdstyler.gui import operations as ops
from bdstyler.gui.commands import SetFieldCommand
from bdstyler.gui.main_window import MainWindow

from .conftest import BUTTONS

PLAY = BUTTONS[0]


#: The tabs of the inspector, each of which shows its part of the lists.
TABS = ("properties", "navigation", "style")


def choose_again_every_list(window: MainWindow) -> int:
    """Clicks, in each list of the inspector, the entry it already shows; returns their count.

    But for the list of the fonts: a font that the machine does not have is shown as another,
    and choosing the one that is shown is then a change (the test below is about that list).
    """
    count = 0
    for tab in TABS:
        window._props.set_tab(tab)
        QApplication.processEvents()
        for combo in window._props.findChildren(QComboBox):
            if isinstance(combo, QFontComboBox):
                continue
            if combo.isVisible() and combo.isEnabled() and combo.count():
                combo.activated.emit(combo.currentIndex())
                QApplication.processEvents()
                count += 1
    return count


def test_the_same_entry_chosen_again_in_the_lists_of_a_menu_is_no_step(
    window: MainWindow,
) -> None:
    scene, doc = window.current_scene(), window.document
    assert scene is not None
    scene.clearSelection()
    QApplication.processEvents()
    doc.mark_saved()
    # default button, background (the size of a menu is the disc's: a row, no list to choose in)
    assert choose_again_every_list(window) >= 2
    assert doc.undo_stack.index() == 0
    assert not doc.is_modified


def test_the_same_entry_chosen_again_in_the_lists_of_a_button_is_no_step(
    window: MainWindow,
) -> None:
    scene, doc = window.current_scene(), window.document
    assert scene is not None
    scene.select_ids([PLAY])
    QApplication.processEvents()
    doc.mark_saved()
    assert choose_again_every_list(window) >= 6  # shape, neighbors, action, target…
    assert doc.undo_stack.index() == 0
    assert not doc.is_modified


def test_the_font_chosen_again_is_no_step(window: MainWindow) -> None:
    scene, doc = window.current_scene(), window.document
    assert scene is not None
    scene.select_ids([PLAY])
    window._props.set_tab("style")  # where the font is
    QApplication.processEvents()

    def choose_the_font_shown() -> None:
        fonts = [c for c in window._props.findChildren(QFontComboBox) if c.isVisible()]
        assert fonts
        fonts[0].activated.emit(fonts[0].currentIndex())
        QApplication.processEvents()

    # Once, for a machine without the font of the project: the list shows another one, and
    # choosing it is a change. From then on the project has the font that the list shows.
    choose_the_font_shown()
    doc.mark_saved()
    steps = doc.undo_stack.index()
    choose_the_font_shown()
    assert doc.undo_stack.index() == steps
    assert not doc.is_modified


def test_another_entry_chosen_in_a_list_is_still_a_step(window: MainWindow) -> None:
    scene, doc = window.current_scene(), window.document
    assert scene is not None
    scene.clearSelection()
    QApplication.processEvents()
    doc.mark_saved()
    changed = 0
    for combo in window._props.findChildren(QComboBox):
        if combo.isVisible() and combo.isEnabled() and combo.count() > 1:
            other = (combo.currentIndex() + 1) % combo.count()
            combo.setCurrentIndex(other)
            combo.activated.emit(other)
            QApplication.processEvents()
            changed += 1
            break
    assert changed == 1
    assert doc.undo_stack.index() == 1
    assert doc.is_modified


def test_the_main_menu_set_as_main_menu_is_no_step(window: MainWindow) -> None:
    doc = window.document
    main = doc.project.main_menu()
    assert main is not None and doc.project.top_menu_id == main.id
    doc.mark_saved()
    window.set_main_menu(main.id)
    assert doc.undo_stack.index() == 0
    assert not doc.is_modified
    other = next(menu for menu in doc.project.menus if menu.id != main.id)
    window.set_main_menu(other.id)
    assert doc.undo_stack.index() == 1
    assert doc.project.top_menu_id == other.id


def test_a_main_menu_that_is_only_the_first_by_default_can_be_set(window: MainWindow) -> None:
    """A project whose main menu is not named (a file written by hand) shows its first menu as
    the main one: setting it for good is a change."""
    doc = window.document
    doc.project.top_menu_id = None
    first = doc.project.menus[0]
    window.set_main_menu(first.id)
    assert doc.project.top_menu_id == first.id
    assert doc.undo_stack.index() == 1


def test_the_default_button_set_again_is_no_step(window: MainWindow) -> None:
    doc = window.document
    menu = doc.project.menus[0]
    ops.set_default_button(doc, menu.id, menu.default_button_id)
    assert doc.undo_stack.index() == 0
    other = next(b.id for b in menu.buttons() if b.id != menu.default_button_id)
    ops.set_default_button(doc, menu.id, other)
    assert doc.undo_stack.index() == 1
    assert menu.default_button_id == other


def test_a_command_knows_that_it_changes_nothing(window: MainWindow) -> None:
    doc = window.document
    menu = doc.project.menus[0]
    same = SetFieldCommand.for_menu(doc, menu.id, "name", menu.name, "x")
    other = SetFieldCommand.for_menu(doc, menu.id, "name", menu.name + " bis", "x")
    assert same.changes_nothing
    assert not other.changes_nothing
