"""The end of a menu in its properties: "À la fin de sa durée" and the length that goes with it."""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QSpinBox

from bdstyler.gui.commands import SetFieldCommand
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.main_window import MainWindow
from bdstyler.gui.properties_panel import ValueCombo, _ClipLengthSpin
from bdstyler.models import Action, ActionKind, MenuMusic, Project


@pytest.fixture
def window(qapp: QApplication, sample_project: Project) -> MainWindow:
    win = MainWindow(ProjectDocument(sample_project), restore_state=False)
    win.report_error = lambda title, text: pytest.fail(f"{title}: {text}")
    win.resize(1400, 850)
    win.show()
    scene = win.current_scene()
    assert scene is not None
    scene.clearSelection()  # nothing selected: the panel shows the menu
    qapp.processEvents()
    return win


def combo(window: MainWindow) -> ValueCombo:
    return window._props.findChild(ValueCombo, "menu-end-action")


def length(window: MainWindow) -> QSpinBox:
    return window._props.findChild(_ClipLengthSpin)


def entries(window: MainWindow) -> list[str]:
    box = combo(window)
    return [box.itemText(index) for index in range(box.count())]


def choose(window: MainWindow, text: str) -> None:
    box = combo(window)
    index = box.findText(text)
    assert index >= 0, entries(window)
    box.setCurrentIndex(index)
    box.activated.emit(index)
    QApplication.processEvents()


def typed(spin: QSpinBox, text: str) -> None:
    spin.selectAll()
    QTest.keyClicks(spin, text)
    QTest.keyClick(spin, Qt.Key.Key_Return)


def test_a_still_menu_stays_until_an_end_is_chosen(window: MainWindow) -> None:
    project = window.document.project
    main, other = project.menus[:2]
    assert combo(window).currentText() == "Le menu reste affiché"
    assert length(window).isHidden()
    offered = entries(window)
    assert "Arrêter la lecture" in offered
    assert f"Lire « {project.titles[0].name} »" in offered
    assert f"Menu « {other.name} »" in offered
    assert f"Menu « {main.name} »" not in offered  # not itself
    assert "Retour au menu principal" not in offered  # it is the main menu


def test_choosing_an_end_shows_a_length_that_is_not_written(window: MainWindow) -> None:
    project = window.document.project
    main = project.menus[0]
    stack = window.document.undo_stack
    count = stack.count()
    choose(window, "Arrêter la lecture")
    assert main.end_action == Action(kind=ActionKind.NONE)
    assert main.clip_duration_ms is None
    assert (stack.count(), stack.undoText()) == (count + 1, "Fin du menu")
    spin = length(window)
    assert not spin.isHidden() and (spin.value(), spin.minimum()) == (60, 5)
    assert spin.specialValueText() == ""
    typed(spin, "90")
    assert main.clip_duration_ms == 90_000
    stack.undo()
    stack.undo()
    assert main.end_action is None and main.clip_duration_ms is None
    assert length(window).isHidden()
    assert combo(window).currentText() == "Le menu reste affiché"


def test_a_menu_that_moves_starts_over_by_default(window: MainWindow) -> None:
    menu = window.document.project.menus[0]
    menu.music = MenuMusic(path=Path("theme.mp3"), duration_ms=30_000)
    window._props.on_menu_changed(menu.id)
    assert combo(window).currentText() == "Le menu recommence"
    spin = length(window)
    assert (spin.value(), spin.text()) == (0, "Automatique (≥ 5 min)")
    choose(window, "Arrêter la lecture")
    assert (length(window).value(), length(window).minimum()) == (0, 0)
    assert "au lieu de relancer" in length(window).toolTip()


def test_another_menu_offers_the_main_one_and_follows_a_new_name(window: MainWindow) -> None:
    document = window.document
    main, other = document.project.menus[:2]
    window.open_menu(other.id)
    window.current_scene().clearSelection()
    QApplication.processEvents()
    assert "Retour au menu principal" in entries(window)
    choose(window, f"Menu « {main.name} »")
    assert other.end_action == Action(kind=ActionKind.JUMP_MENU, menu_id=main.id)
    document.undo_stack.push(SetFieldCommand.for_menu(document, main.id, "name", "Accueil", "n"))
    QApplication.processEvents()
    assert combo(window).currentText() == "Menu « Accueil »"


def test_a_menu_that_would_show_itself_reads_as_no_end(window: MainWindow) -> None:
    main = window.document.project.menus[0]
    main.end_action = Action(kind=ActionKind.JUMP_MENU)
    window._props.on_menu_changed(main.id)
    assert combo(window).currentText() == "Le menu reste affiché"
    assert length(window).isHidden()


def test_an_end_that_the_list_does_not_make_is_kept_in_it(window: MainWindow) -> None:
    main = window.document.project.menus[0]
    main.end_action = Action(kind=ActionKind.RESUME)
    window._props.on_menu_changed(main.id)
    assert combo(window).currentText() == "Reprendre la lecture"
    assert length(window).isHidden()  # the disc leaves it out: no length to choose
