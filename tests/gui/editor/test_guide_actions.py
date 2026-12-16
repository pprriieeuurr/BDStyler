"""The rulers and "Clear the guides" in the window: the commands, their keys, where they are (the
view options of the status bar, the search and, on macOS, the menu bar), and what they do to the
menus that are open.
"""

from __future__ import annotations

import pytest
from PySide6.QtCore import QPoint, QPointF, QRect, Qt
from PySide6.QtGui import QAction
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from bdstyler.core.settings import DEFAULT_ACCENT, GRID_STEPS
from bdstyler.gui import guide_ops
from bdstyler.gui.main_window import MainWindow
from bdstyler.gui.shell.status_bar import ViewButton
from bdstyler.models import Guide, GuideOrientation

from .editor_support import press

HORIZONTAL, VERTICAL = GuideOrientation.HORIZONTAL, GuideOrientation.VERTICAL
CTRL = Qt.KeyboardModifier.ControlModifier


def main_menu_id(window: MainWindow) -> str:
    return window.document.project.menus[0].id


def guides_of(window: MainWindow, menu_id: str | None = None) -> list[Guide]:
    menu = window.document.require_menu(menu_id or main_menu_id(window))
    return list(menu.guides)


def add(window: MainWindow, orientation: GuideOrientation, position: int) -> None:
    assert guide_ops.add_guide(window.document, main_menu_id(window), orientation, position)


def view_options(window: MainWindow) -> ViewButton:
    """The "View" button of the status bar, whose list holds the options of the view."""
    (button,) = window.statusBar().findChildren(ViewButton)
    return button


def reachable(window: MainWindow) -> set[QAction]:
    """What the menus of the menu bar hold, submenus too."""
    found: set[QAction] = set()
    pending = [entry.menu() for entry in window.menuBar().actions() if entry.menu() is not None]
    while pending:
        menu = pending.pop()
        assert menu is not None
        for action in menu.actions():
            found.add(action)
            if action.menu() is not None:
                pending.append(action.menu())
    return found


class TestTheRulers:
    def test_the_command_is_checkable_off_at_first_and_on_ctrl_r(self, window: MainWindow) -> None:
        action = window.act_rulers
        assert action.isCheckable() and not action.isChecked()
        assert action.shortcut().toString() == "Ctrl+R"
        assert action.statusTip()
        assert action.isEnabled()

    def test_no_view_has_rulers_until_asked(self, window: MainWindow) -> None:
        view = window.current_view()
        assert view is not None and not view.rulers_visible

    def test_the_command_shows_and_hides_the_rulers_of_the_menu(self, window: MainWindow) -> None:
        view = window.current_view()
        assert view is not None
        window.act_rulers.trigger()
        assert view.rulers_visible and view.menu_scene.show_guides
        window.act_rulers.trigger()
        assert not view.rulers_visible and not view.menu_scene.show_guides

    def test_the_key_does_the_same(self, window: MainWindow) -> None:
        view = window.current_view()
        assert view is not None
        press(window, Qt.Key.Key_R, CTRL)
        assert view.rulers_visible and window.act_rulers.isChecked()
        press(window, Qt.Key.Key_R, CTRL)
        assert not view.rulers_visible and not window.act_rulers.isChecked()

    def test_every_open_menu_follows(self, window: MainWindow) -> None:
        window.open_menu(window.document.project.menus[1].id)
        views = list(window._views.values())
        assert len(views) == 2
        window.act_rulers.setChecked(True)
        assert [view.rulers_visible for view in views] == [True, True]
        window.act_rulers.setChecked(False)
        assert [view.rulers_visible for view in views] == [False, False]

    def test_a_menu_opened_or_made_later_has_them_too(self, window: MainWindow) -> None:
        window.act_rulers.setChecked(True)
        window.open_menu(window.document.project.menus[1].id)
        view = window.current_view()
        assert view is not None and view.rulers_visible
        window.new_menu()
        view = window.current_view()
        assert view is not None and view.rulers_visible

    def test_they_go_away_in_the_simulation_and_come_back_with_it(self, window: MainWindow) -> None:
        window.act_rulers.setChecked(True)
        view = window.current_view()
        assert view is not None
        window.act_simulation.setChecked(True)
        assert not view.rulers_visible
        assert window.act_rulers.isChecked()  # the choice stays
        window.act_simulation.setChecked(False)
        assert view.rulers_visible

    def test_they_change_nothing_in_the_project(self, window: MainWindow) -> None:
        steps = window.document.undo_stack.count()
        window.act_rulers.setChecked(True)
        window.act_rulers.setChecked(False)
        assert window.document.undo_stack.count() == steps
        assert window.document.undo_stack.isClean()


class TestClearTheGuides:
    def test_the_command_is_a_plain_one_with_a_tip_and_no_key(self, window: MainWindow) -> None:
        action = window.act_clear_guides
        assert not action.isCheckable() and action.statusTip()
        assert action.shortcut().isEmpty()

    def test_it_is_off_while_the_menu_has_no_guide(self, window: MainWindow) -> None:
        assert not window.act_clear_guides.isEnabled()
        assert window.clear_guides() is False

    def test_it_is_on_as_soon_as_there_is_one_and_off_when_the_last_goes(
        self, window: MainWindow
    ) -> None:
        add(window, HORIZONTAL, 500)
        assert window.act_clear_guides.isEnabled()
        window.document.undo_stack.undo()
        assert not window.act_clear_guides.isEnabled()
        window.document.undo_stack.redo()
        assert window.act_clear_guides.isEnabled()

    def test_it_follows_the_menu_that_is_shown(self, window: MainWindow) -> None:
        add(window, HORIZONTAL, 500)  # in the main menu
        window.open_menu(window.document.project.menus[1].id)
        assert not window.act_clear_guides.isEnabled()
        window.open_menu(main_menu_id(window))
        assert window.act_clear_guides.isEnabled()

    def test_it_removes_every_guide_of_the_menu_in_one_undo_step(self, window: MainWindow) -> None:
        add(window, HORIZONTAL, 500)
        add(window, VERTICAL, 800)
        add(window, VERTICAL, 1200)
        steps = window.document.undo_stack.count()
        window.act_clear_guides.trigger()
        assert guides_of(window) == []
        assert window.document.undo_stack.count() == steps + 1
        assert window.act_undo.text().endswith("Effacer les repères")
        assert not window.act_clear_guides.isEnabled()
        window.document.undo_stack.undo()
        assert guides_of(window) == [
            Guide(HORIZONTAL, 500),
            Guide(VERTICAL, 800),
            Guide(VERTICAL, 1200),
        ]
        assert window.act_clear_guides.isEnabled()

    def test_it_leaves_the_guides_of_the_other_menus(self, window: MainWindow) -> None:
        other = window.document.project.menus[1].id
        guide_ops.add_guide(window.document, other, VERTICAL, 300)
        add(window, HORIZONTAL, 500)
        window.act_clear_guides.trigger()
        assert guides_of(window) == []
        assert guides_of(window, other) == [Guide(VERTICAL, 300)]

    def test_it_works_whether_the_rulers_are_shown_or_not(self, window: MainWindow) -> None:
        add(window, HORIZONTAL, 500)
        assert not window.act_rulers.isChecked()
        assert window.act_clear_guides.isEnabled()
        assert window.clear_guides() is True
        assert guides_of(window) == []

    def test_it_is_off_in_the_simulation(self, window: MainWindow) -> None:
        add(window, HORIZONTAL, 500)
        window.act_simulation.setChecked(True)
        assert not window.act_clear_guides.isEnabled()
        assert window.clear_guides() is False
        assert guides_of(window) == [Guide(HORIZONTAL, 500)]
        window.act_simulation.setChecked(False)
        assert window.act_clear_guides.isEnabled()

    def test_it_follows_a_guide_made_with_the_mouse(self, window: MainWindow) -> None:
        # the window hears the guides change whoever changed them: here the view's own gesture
        view = window.current_view()
        assert view is not None
        window.act_rulers.setChecked(True)
        QApplication.processEvents()
        view.set_zoom(0.5)
        assert not window.act_clear_guides.isEnabled()
        where = QPointF(view.mapFromScene(QPointF(900, 500)))
        assert view._guides.begin_new(HORIZONTAL, where)
        view._guides.finish(where)
        assert guides_of(window) == [Guide(HORIZONTAL, 500)]
        assert window.act_clear_guides.isEnabled()


class TestInTheMenuBarOfMacOS:
    def test_both_are_in_the_view_menu_after_the_other_options(
        self, mac_window: MainWindow
    ) -> None:
        entries = {entry.text(): entry.menu() for entry in mac_window.menuBar().actions()}
        view_menu = next(menu for text, menu in entries.items() if "ffichage" in text)
        assert view_menu is not None
        actions = view_menu.actions()
        assert mac_window.act_rulers in actions and mac_window.act_clear_guides in actions
        assert actions.index(mac_window.act_clear_guides) == (
            actions.index(mac_window.act_rulers) + 1
        )
        assert actions.index(mac_window.act_grid_step) == (
            actions.index(mac_window.act_clear_guides) + 1
        )

    def test_the_rulers_are_in_a_menu_that_the_bar_reaches(self, mac_window: MainWindow) -> None:
        assert {mac_window.act_rulers, mac_window.act_clear_guides} <= reachable(mac_window)


class TestInTheViewOptions:
    """The rulers are ticked in the list of the "View" button of the status bar, which also holds
    the command that clears the guides and the step of the grid.
    """

    def test_the_list_has_the_rulers_as_a_check_and_the_guides_as_a_command(
        self, window: MainWindow
    ) -> None:
        actions = view_options(window).menu().actions()
        assert window.act_rulers in actions and window.act_rulers.isCheckable()
        assert window.act_clear_guides in actions and not window.act_clear_guides.isCheckable()
        step = actions.index(window.act_grid_step)
        assert actions[step - 1] is window.act_clear_guides
        steps = window.act_grid_step.menu().actions()
        assert steps == [window.grid_step_actions[n] for n in GRID_STEPS]

    @pytest.mark.parametrize("width", [800, 1000, 1280])
    def test_the_list_stays_in_the_status_bar_whatever_the_width(
        self, window: MainWindow, width: int
    ) -> None:
        window.resize(width, 700)  # never narrower than the window allows
        QApplication.processEvents()
        button, status = view_options(window), window.statusBar()
        place = QRect(button.mapTo(status, QPoint(0, 0)), button.size())
        assert button.isVisible() and status.rect().contains(place)
        assert {window.act_rulers, window.act_clear_guides} <= set(button.menu().actions())

    def test_the_clear_command_has_an_icon_with_another_main_color_too(
        self, window: MainWindow
    ) -> None:
        for accent in ("green", DEFAULT_ACCENT):
            window.set_accent(accent)
            assert not window.act_clear_guides.icon().isNull()

    def test_a_tick_in_the_list_and_the_key_follow_each_other(self, window: MainWindow) -> None:
        menu = view_options(window).menu()
        menu.popup(view_options(window).mapToGlobal(QPoint(0, 0)))
        QApplication.processEvents()
        assert not window.act_rulers.isChecked()
        QTest.mouseClick(
            menu,
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier,
            menu.actionGeometry(window.act_rulers).center(),
        )
        QApplication.processEvents()
        view = window.current_view()
        assert window.act_rulers.isChecked() and view is not None and view.rulers_visible
        assert not menu.isVisible()
        press(window, Qt.Key.Key_R, CTRL)
        assert not window.act_rulers.isChecked() and not view.rulers_visible

    def test_the_search_finds_both(self, window: MainWindow) -> None:
        search = window._header.search
        assert "Règles et repères" in search.search("règles")
        assert search.search("effacer les repères") == []  # nothing to clear: not offered
        add(window, HORIZONTAL, 500)
        assert "Effacer les repères" in search.search("effacer les repères")
        search.run("Effacer les repères")
        QApplication.processEvents()
        assert guides_of(window) == []

    def test_the_clear_command_is_one_of_those_the_file_view_hides(
        self, window: MainWindow
    ) -> None:
        add(window, HORIZONTAL, 500)
        assert window.act_clear_guides.isEnabled()
        window.open_backstage()
        QApplication.processEvents()
        assert not window.act_clear_guides.isEnabled()
        assert window.act_rulers.isEnabled()  # a view option, not an edit
        window._header.back_button.click()
        QApplication.processEvents()
        assert window.act_clear_guides.isEnabled()
