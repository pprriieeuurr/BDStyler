"""The lists of the inspector and of the title panel follow the project when what they list
comes or goes while the form stays: an undo or a redo that adds or removes a button or a title.

A list left as it was offered what no longer exists: choosing it wrote a neighbor, a default
button or an end of playback that pointed at nothing.
"""

from __future__ import annotations

import gc
from pathlib import Path

from PySide6.QtWidgets import QApplication, QLabel, QWidget

from bdstyler.gui import operations as ops
from bdstyler.gui.commands import SetFieldCommand
from bdstyler.gui.main_window import MainWindow
from bdstyler.gui.properties_panel import ValueCombo
from bdstyler.models import ActionKind, ElementKind

from .conftest import BUTTONS

PLAY = BUTTONS[0]


def lists(window: MainWindow) -> list[list[str]]:
    """The entries of each list of the inspector."""
    return [
        [combo.itemText(row) for row in range(combo.count())]
        for combo in window._props.findChildren(ValueCombo)
    ]


def listing(window: MainWindow, label: str) -> list[ValueCombo]:
    """The lists of the inspector that offer an entry holding ``label``."""
    return [
        combo
        for combo in window._props.findChildren(ValueCombo)
        if any(label in combo.itemText(row) for row in range(combo.count()))
    ]


def add_button(window: MainWindow) -> str:
    """A new button, "Bouton 4", selected as the window selects what it adds."""
    scene = window.current_scene()
    assert scene is not None
    new = window.add_element(ElementKind.BUTTON)
    QApplication.processEvents()
    assert new is not None and scene.selected_ids() == [new]
    return new


class TestNeighborsOfAButton:
    def test_a_button_that_an_undo_removes_leaves_the_neighbors_and_comes_back_with_a_redo(
        self, window: MainWindow
    ) -> None:
        scene, stack = window.current_scene(), window.document.undo_stack
        assert scene is not None
        add_button(window)
        scene.select_ids([PLAY])
        QApplication.processEvents()
        assert len(listing(window, "Bouton 4")) == 4  # up, down, left, right
        stack.undo()
        QApplication.processEvents()
        assert scene.selected_ids() == [PLAY]
        assert listing(window, "Bouton 4") == []
        stack.redo()
        QApplication.processEvents()
        scene.select_ids([PLAY])
        assert len(listing(window, "Bouton 4")) == 4

    def test_a_button_that_an_undo_brings_back_is_offered_again(self, window: MainWindow) -> None:
        scene, doc = window.current_scene(), window.document
        assert scene is not None
        new = add_button(window)
        scene.select_ids([new])
        ops.delete_elements(doc, doc.project.menus[0].id, [new])
        scene.select_ids([PLAY])
        QApplication.processEvents()
        assert listing(window, "Bouton 4") == []
        doc.undo_stack.undo()  # the button is back; the selection is the one the scene keeps
        scene.select_ids([PLAY])
        QApplication.processEvents()
        assert len(listing(window, "Bouton 4")) == 4


class TestMenuForm:
    def test_the_default_button_and_the_count_follow_an_undo_and_a_redo(
        self, window: MainWindow
    ) -> None:
        scene, stack = window.current_scene(), window.document.undo_stack
        menu = window.document.project.menus[0]
        assert scene is not None

        def count() -> list[str]:
            labels = window._props.findChildren(QLabel)
            return [label.text() for label in labels if "boutons" in label.text()]

        before = count()
        assert len(before) == 1
        add_button(window)
        scene.clearSelection()  # the inspector shows the menu
        QApplication.processEvents()
        assert len(listing(window, "Bouton 4")) == 1 and count() != before
        stack.undo()
        QApplication.processEvents()
        assert listing(window, "Bouton 4") == [] and count() == before
        assert len(menu.buttons()) == 3
        stack.redo()
        QApplication.processEvents()
        scene.clearSelection()
        QApplication.processEvents()
        assert len(listing(window, "Bouton 4")) == 1

    def test_a_button_renamed_elsewhere_is_renamed_in_the_default_button(
        self, window: MainWindow
    ) -> None:
        scene, doc = window.current_scene(), window.document
        assert scene is not None
        scene.clearSelection()
        QApplication.processEvents()
        assert listing(window, "Générique") == []
        doc.undo_stack.push(
            SetFieldCommand.for_element(
                doc, doc.project.menus[0].id, PLAY, "label", "Générique", ""
            )
        )
        QApplication.processEvents()
        assert len(listing(window, "Générique")) == 1


class TestEndsOfPlayback:
    def ends(self, window: MainWindow) -> list[str]:
        combo = window._title_panel.end_combo
        return [combo.itemText(row) for row in range(combo.count())]

    def test_a_title_that_an_undo_removes_leaves_the_ends_of_the_title_shown(
        self, window: MainWindow
    ) -> None:
        doc = window.document
        film = doc.project.titles[0]
        ops.add_title(doc, Path("films/extra.mkv"))
        window.show_title(film.id)
        QApplication.processEvents()
        assert any("extra" in end for end in self.ends(window))
        doc.undo_stack.undo()
        QApplication.processEvents()
        assert window._title_panel.title_id == film.id
        assert not any("extra" in end for end in self.ends(window))
        doc.undo_stack.redo()
        QApplication.processEvents()
        assert any("extra" in end for end in self.ends(window))

    def test_another_title_renamed_is_renamed_among_the_ends(self, window: MainWindow) -> None:
        doc = window.document
        film = doc.project.titles[0]
        extra = ops.add_title(doc, Path("films/extra.mkv"))
        window.show_title(film.id)
        QApplication.processEvents()
        panel = window._title_panel
        chapters = panel.chapters_box.title()
        doc.undo_stack.push(SetFieldCommand.for_title(doc, extra, "name", "Coulisses", ""))
        QApplication.processEvents()
        assert any("Coulisses" in end for end in self.ends(window))
        assert not any("extra" in end for end in self.ends(window))
        assert panel.title_id == film.id and panel.chapters_box.title() == chapters

    def test_the_end_chosen_is_kept_when_another_title_is_renamed(self, window: MainWindow) -> None:
        doc = window.document
        film = doc.project.titles[0]
        extra = ops.add_title(doc, Path("films/extra.mkv"))
        window.show_title(film.id)
        QApplication.processEvents()
        combo = window._title_panel.end_combo
        row = next(row for row in range(combo.count()) if "extra" in combo.itemText(row))
        combo.setCurrentIndex(row)
        combo.activated.emit(row)
        assert film.end_action.kind is ActionKind.JUMP_TITLE and film.end_action.title_id == extra
        doc.undo_stack.push(SetFieldCommand.for_title(doc, extra, "name", "Coulisses", ""))
        QApplication.processEvents()
        assert "Coulisses" in combo.currentText()
        assert film.end_action.title_id == extra


def windows_shown() -> set[int]:
    """The windows that the application shows. The collector is kept off while they are listed:
    it may start halfway, free a window that is still to be listed (the tests leave some without
    a parent) and leave a bare ``QObject`` in the list, which looks like what failed once in the CI
    of the tag v1.2.6, on Python 3.11."""
    gc.disable()
    try:
        return {
            id(widget)
            for widget in QApplication.topLevelWidgets()
            if isinstance(widget, QWidget) and widget.isVisible()
        }
    finally:
        gc.enable()


def test_a_form_replaced_at_once_is_not_shown_as_windows(window: MainWindow) -> None:
    """An element added is selected at once: the form of the menu, built again for its lists
    when the element came, is replaced in the same turn of the event loop. Its boxes, taken
    out before they were ever shown, appeared as windows of their own."""
    scene = window.current_scene()
    assert scene is not None
    scene.clearSelection()
    QApplication.processEvents()
    before = windows_shown()
    assert window.add_element(ElementKind.TEXT) is not None
    QApplication.processEvents()
    assert windows_shown() == before
