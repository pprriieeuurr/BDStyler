"""The rulers and "Clear the guides" in the two windows: the commands, their keys and menus, and
what they do to the menus that are open.
"""

from __future__ import annotations

import pytest
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QApplication

from bdstyler import i18n
from bdstyler.gui import guide_ops
from bdstyler.gui.main_window import MainWindow
from bdstyler.gui.modern.ribbon import ActionCheckBox, RibbonButton, RibbonGroup
from bdstyler.gui.modern.window import ModernWindow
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


class TestInTheLegacyWindow:
    def test_both_are_in_the_view_menu_after_the_other_options(self, legacy: MainWindow) -> None:
        entries = {entry.text(): entry.menu() for entry in legacy.menuBar().actions()}
        view_menu = next(menu for text, menu in entries.items() if "ffichage" in text)
        assert view_menu is not None
        actions = view_menu.actions()
        assert legacy.act_rulers in actions and legacy.act_clear_guides in actions
        assert actions.index(legacy.act_clear_guides) == actions.index(legacy.act_rulers) + 1
        assert actions.index(legacy.act_grid_step) == actions.index(legacy.act_clear_guides) + 1

    def test_the_rulers_are_in_a_menu_that_the_bar_reaches(self, legacy: MainWindow) -> None:
        assert {legacy.act_rulers, legacy.act_clear_guides} <= reachable(legacy)


class TestInTheRibbon:
    """The rulers are a check box among those of "Afficher", which keeps the group of the guides
    and the grid narrow (the View tab does not fold at the default width of the window).
    """

    def shown_group(self, modern: ModernWindow) -> RibbonGroup:
        return {g.caption: g for g in modern._ribbon.page("view").groups}[i18n.tr("Afficher")]

    def group(self, modern: ModernWindow) -> list[RibbonButton]:
        groups = {g.caption: g for g in modern._ribbon.page("view").groups}
        group = groups[i18n.tr("Repères et grille")]
        return [b for b in group.findChildren(RibbonButton) if b.defaultAction()]

    def test_the_view_tab_has_the_rulers_as_a_check_and_the_guides_as_a_button(
        self, modern: ModernWindow
    ) -> None:
        group = self.shown_group(modern)
        assert "Règles et repères" in [box.text() for box in group.findChildren(ActionCheckBox)]
        assert modern.act_clear_guides in [b.defaultAction() for b in self.group(modern)]

    def test_the_view_tab_does_not_fold_at_the_default_width(self, modern: ModernWindow) -> None:
        modern._ribbon.set_current("view")
        QApplication.processEvents()
        page = modern._ribbon.page("view")
        assert not any(group.folded for group in page.groups)

    def test_the_clear_button_has_an_icon_in_each_theme(self, modern: ModernWindow) -> None:
        button = next(b for b in self.group(modern) if b.defaultAction() is modern.act_clear_guides)
        assert not button.icon().isNull()
        assert not modern.act_clear_guides.icon().isNull()

    def test_the_check_box_and_the_command_follow_each_other(self, modern: ModernWindow) -> None:
        modern._ribbon.set_current("view")
        QApplication.processEvents()
        group = self.shown_group(modern)
        box = next(b for b in group.findChildren(ActionCheckBox) if b.text() == "Règles et repères")
        assert not box.isChecked()
        box.click()
        view = modern.current_view()
        assert modern.act_rulers.isChecked() and view is not None and view.rulers_visible
        press(modern, Qt.Key.Key_R, CTRL)
        assert not box.isChecked() and not view.rulers_visible

    def test_the_search_finds_both(self, modern: ModernWindow) -> None:
        search = modern._header.search
        assert "Règles et repères" in search.search("règles")
        assert search.search("effacer les repères") == []  # nothing to clear: not offered
        add(modern, HORIZONTAL, 500)
        assert "Effacer les repères" in search.search("effacer les repères")
        search.run("Effacer les repères")
        QApplication.processEvents()
        assert guides_of(modern) == []

    def test_the_clear_command_is_one_of_those_the_file_view_hides(
        self, modern: ModernWindow
    ) -> None:
        add(modern, HORIZONTAL, 500)
        assert modern.act_clear_guides.isEnabled()
        modern.open_backstage()
        QApplication.processEvents()
        assert not modern.act_clear_guides.isEnabled()
        assert modern.act_rulers.isEnabled()  # a view option, not an edit
        modern._backstage.back_button.click()
        QApplication.processEvents()
        assert modern.act_clear_guides.isEnabled()

    @pytest.mark.parametrize("width", [800, 1000, 1280])
    def test_the_tab_fits_at_any_width_with_both_commands_in_reach(
        self, modern: ModernWindow, width: int
    ) -> None:
        modern._ribbon.set_current("view")
        modern.resize(width, 700)
        QApplication.processEvents()
        page = modern._ribbon.page("view")
        assert sum(group.width() for group in page.groups) <= page.width()
        guides = next(g for g in page.groups if g.caption == i18n.tr("Repères et grille"))
        shown = self.shown_group(modern)
        # in the group, or in the list of its folded button: either way one click away
        assert modern.act_clear_guides in guides.folded_menu.actions() or any(
            b.defaultAction() is modern.act_clear_guides for b in guides.findChildren(RibbonButton)
        )
        assert modern.act_rulers in shown.folded_menu.actions() or any(
            box.text() == "Règles et repères" for box in shown.findChildren(ActionCheckBox)
        )
