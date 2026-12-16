"""Group and Ungroup in the window: the actions, their keys, their menus, their place in the
toolbar and their state.
"""

from __future__ import annotations

import pytest
from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QApplication, QMenu, QToolButton, QWidget

from bdstyler.core.groups import groups_of
from bdstyler.gui.main_window import MainWindow
from bdstyler.models import Menu

from .conftest import BUTTONS
from .editor_support import press

PLAY, SCENES, EXTRAS = BUTTONS
BANDEAU, TITLE, LOGO = "bandeau", "titre", "logo"
CTRL = Qt.KeyboardModifier.ControlModifier
CTRL_SHIFT = Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier


def menu_of(window: MainWindow) -> Menu:
    scene = window.current_scene()
    assert scene is not None
    menu = scene.menu()
    assert menu is not None
    return menu


def select(window: MainWindow, *element_ids: str, whole_groups: bool = True) -> None:
    scene = window.current_scene()
    assert scene is not None
    scene.select_ids(element_ids, whole_groups=whole_groups)
    QApplication.processEvents()


def selected(window: MainWindow) -> list[str]:
    scene = window.current_scene()
    assert scene is not None
    return scene.selected_ids()


def enabled(window: MainWindow) -> tuple[bool, bool]:
    return window.act_group.isEnabled(), window.act_ungroup.isEnabled()


def organise(window: MainWindow) -> tuple[QWidget, list[QToolButton]]:
    """The "Organise" group of the toolbar and its buttons."""
    return next(
        (group, buttons)
        for group, buttons in window._toolbar._groups
        if group.caption.text() == "ORGANISER"
    )


class TestEnabledState:
    def test_nothing_to_group_or_ungroup_without_a_selection(self, window: MainWindow) -> None:
        assert enabled(window) == (False, False)

    def test_one_element_is_neither(self, window: MainWindow) -> None:
        select(window, TITLE)
        assert enabled(window) == (False, False)

    def test_two_elements_can_be_grouped(self, window: MainWindow) -> None:
        select(window, TITLE, LOGO)
        assert enabled(window) == (True, False)

    def test_a_group_can_be_ungrouped_but_not_grouped_again(self, window: MainWindow) -> None:
        select(window, TITLE, LOGO)
        window.group_selection()
        assert enabled(window) == (False, True)

    def test_a_group_and_another_element_can_be_both(self, window: MainWindow) -> None:
        select(window, TITLE, LOGO)
        window.group_selection()
        select(window, TITLE, BANDEAU)
        assert selected(window) == [BANDEAU, TITLE, LOGO]
        assert enabled(window) == (True, True)

    def test_it_follows_undo_and_redo(self, window: MainWindow) -> None:
        select(window, TITLE, LOGO)
        window.group_selection()
        window.document.undo_stack.undo()
        select(window, TITLE, LOGO)
        assert enabled(window) == (True, False)
        window.document.undo_stack.redo()
        assert enabled(window) == (False, True)

    def test_it_follows_the_deselection(self, window: MainWindow) -> None:
        select(window, TITLE, LOGO)
        scene = window.current_scene()
        assert scene is not None
        scene.clearSelection()
        assert enabled(window) == (False, False)

    def test_neither_in_the_simulation(self, window: MainWindow) -> None:
        select(window, TITLE, LOGO)
        window.act_simulation.setChecked(True)
        assert enabled(window) == (False, False)
        assert window.group_selection() is None
        assert window.ungroup_selection() == 0
        window.act_simulation.setChecked(False)
        assert enabled(window) == (False, False)  # the simulation cleared the selection
        select(window, TITLE, LOGO)
        assert enabled(window) == (True, False)


class TestSlots:
    def test_group_selection_groups_and_keeps_the_whole_group_selected(
        self, window: MainWindow
    ) -> None:
        steps = window.document.undo_stack.count()
        select(window, LOGO, BANDEAU)
        group = window.group_selection()
        assert group is not None
        assert groups_of(menu_of(window).elements) == {group: [BANDEAU, LOGO]}
        assert selected(window) == [BANDEAU, LOGO]
        assert window.document.undo_stack.count() == steps + 1
        assert window.act_undo.text() == "&Annuler Grouper"

    def test_a_group_picked_out_member_and_a_loose_element_make_a_whole_selection(
        self, window: MainWindow
    ) -> None:
        select(window, TITLE, LOGO)
        window.group_selection()
        select(window, LOGO, BANDEAU, whole_groups=False)  # one member picked out, and one more
        group = window.group_selection()
        assert group is not None
        assert groups_of(menu_of(window).elements) == {group: [BANDEAU, TITLE, LOGO]}
        assert selected(window) == [BANDEAU, TITLE, LOGO]

    def test_nothing_to_group_says_so(self, window: MainWindow) -> None:
        select(window, TITLE)
        steps = window.document.undo_stack.count()
        assert window.group_selection() is None
        assert window.statusBar().currentMessage() == "Rien à grouper"
        assert window.document.undo_stack.count() == steps

    def test_ungroup_selection_leaves_the_elements_selected(self, window: MainWindow) -> None:
        select(window, TITLE, LOGO)
        window.group_selection()
        steps = window.document.undo_stack.count()
        assert window.ungroup_selection() == 2
        assert groups_of(menu_of(window).elements) == {}
        assert selected(window) == [TITLE, LOGO]
        assert window.document.undo_stack.count() == steps + 1
        assert window.act_undo.text() == "&Annuler Dissocier"
        assert window.statusBar().currentMessage() == "2 éléments dissociés"

    def test_ungrouping_one_element_of_a_group_of_two_says_how_many(
        self, window: MainWindow
    ) -> None:
        menu_of(window).elements[1].group_id = "left-over"  # a lone group id
        select(window, TITLE)
        assert window.ungroup_selection() == 1
        assert window.statusBar().currentMessage() == "1 élément dissocié"

    def test_nothing_to_ungroup_says_so(self, window: MainWindow) -> None:
        select(window, TITLE, LOGO)
        steps = window.document.undo_stack.count()
        assert window.ungroup_selection() == 0
        assert window.statusBar().currentMessage() == "Rien à dissocier"
        assert window.document.undo_stack.count() == steps

    def test_the_actions_run_the_slots(self, window: MainWindow) -> None:
        select(window, TITLE, LOGO)
        window.act_group.trigger()
        assert len(groups_of(menu_of(window).elements)) == 1
        window.act_ungroup.trigger()
        assert groups_of(menu_of(window).elements) == {}

    def test_undo_brings_the_group_back_selected(self, window: MainWindow) -> None:
        select(window, BANDEAU, LOGO)
        window.group_selection()
        window.act_undo.trigger()
        assert groups_of(menu_of(window).elements) == {}
        window.act_redo.trigger()
        assert len(groups_of(menu_of(window).elements)) == 1


class TestKeys:
    def test_ctrl_g_groups_and_ctrl_shift_g_ungroups(self, window: MainWindow) -> None:
        if window._uses_system_menu_bar():
            pytest.skip("macOS keeps its menu bar")
        select(window, TITLE, LOGO)
        press(window, Qt.Key.Key_G, CTRL)
        assert len(groups_of(menu_of(window).elements)) == 1
        press(window, Qt.Key.Key_G, CTRL)  # already one group: the action is off
        assert len(groups_of(menu_of(window).elements)) == 1
        press(window, Qt.Key.Key_G, CTRL_SHIFT)
        assert groups_of(menu_of(window).elements) == {}

    def test_the_keys_are_the_ones_of_the_actions(self, window: MainWindow) -> None:
        assert window.act_group.shortcut().toString() == "Ctrl+G"
        assert window.act_ungroup.shortcut().toString() == "Ctrl+Shift+G"

    def test_no_other_action_takes_those_keys(self, window: MainWindow) -> None:
        actions: list[QAction] = window.findChildren(QAction)
        for action in (window.act_group, window.act_ungroup):
            sharing = [
                other
                for other in actions
                if other is not action and other.shortcut() == action.shortcut()
            ]
            assert sharing == []


class TestMenus:
    def test_the_edit_menu_of_macos_has_both_after_the_alignments(
        self, mac_window: MainWindow
    ) -> None:
        edit = next(
            action.menu()
            for action in mac_window.menuBar().actions()
            if action.text() == "&Édition" and action.menu() is not None
        )
        assert isinstance(edit, QMenu)
        actions = edit.actions()
        align = actions.index(mac_window._align_menu.menuAction())
        group = actions.index(mac_window.act_group)
        assert actions[group + 1] is mac_window.act_ungroup
        assert group > align
        assert actions.index(mac_window.act_front) > group

    def test_the_context_menu_has_both(self, window: MainWindow) -> None:
        view, scene = window.current_view(), window.current_scene()
        assert view is not None and scene is not None
        item = scene.item_for(TITLE)
        assert item is not None
        pos = view.mapFromScene(item.mapToScene(item.boundingRect().center()))
        menu = window.context_menu(view, pos)
        assert menu is not None
        actions = menu.actions()
        assert actions.index(window.act_ungroup) == actions.index(window.act_group) + 1
        assert actions.index(window.act_group) > actions.index(window._align_menu.menuAction())
        assert actions.index(window.act_front) > actions.index(window.act_ungroup)

    def test_a_right_click_on_a_member_selects_the_whole_group(self, window: MainWindow) -> None:
        select(window, TITLE, LOGO)
        window.group_selection()
        scene, view = window.current_scene(), window.current_view()
        assert scene is not None and view is not None
        scene.clearSelection()
        item = scene.item_for(LOGO)
        assert item is not None
        pos = view.mapFromScene(item.mapToScene(item.boundingRect().center()))
        assert window.context_menu(view, pos) is not None
        assert selected(window) == [TITLE, LOGO]
        assert enabled(window) == (False, True)

    def test_both_have_a_tip(self, window: MainWindow) -> None:
        assert window.act_group.statusTip()
        assert window.act_ungroup.statusTip()


class TestToolbar:
    def test_the_arrangement_ends_with_both_after_the_stacking_order(
        self, window: MainWindow
    ) -> None:
        _group, buttons = organise(window)
        assert [button.defaultAction() for button in buttons] == [
            window._align_menu.menuAction(),
            window.act_front,
            window.act_back,
            window.act_forward,
            window.act_backward,
            window.act_group,
            window.act_ungroup,
        ]

    def test_their_buttons_group_and_ungroup(self, window: MainWindow) -> None:
        select(window, TITLE, LOGO)
        group, ungroup = window._toolbar.buttons["Grouper"], window._toolbar.buttons["Dissocier"]
        assert group.defaultAction() is window.act_group
        assert ungroup.defaultAction() is window.act_ungroup
        group.click()
        assert len(groups_of(menu_of(window).elements)) == 1
        ungroup.click()
        assert groups_of(menu_of(window).elements) == {}

    def test_the_arrangement_is_not_folded_at_the_default_width(self, window: MainWindow) -> None:
        window.resize(1440, 900)  # the size of a new window
        QApplication.processEvents()
        group, buttons = organise(window)
        assert not group.folded_button.isVisible()
        assert all(button.isVisible() for button in buttons)

    @pytest.mark.parametrize("width", [1400, 1100, 800])
    def test_both_stay_in_reach_whatever_the_width(self, window: MainWindow, width: int) -> None:
        window.resize(width, 850)  # never narrower than the window allows
        QApplication.processEvents()
        toolbar = window._toolbar
        group, _buttons = organise(window)
        for label, action in (("Grouper", window.act_group), ("Dissocier", window.act_ungroup)):
            button = toolbar.buttons[label]
            # its button, or the list of the group folded into one: either way one click away
            reached = button if button.isVisible() else group.folded_button
            place = QRect(reached.mapTo(toolbar, QPoint(0, 0)), reached.size())
            assert reached.isVisible() and toolbar.rect().contains(place)
            if reached is button:
                assert action.text().replace("&", "") in button.toolTip()  # named when an icon
            else:
                assert action in reached.menu().actions()

    def test_both_have_an_icon(self, window: MainWindow) -> None:
        assert not window.act_group.icon().isNull()
        assert not window.act_ungroup.icon().isNull()
        assert window.act_group.icon().cacheKey() != window.act_ungroup.icon().cacheKey()
        group, ungroup = window._toolbar.buttons["Grouper"], window._toolbar.buttons["Dissocier"]
        assert not group.icon().isNull() and not ungroup.icon().isNull()

    def test_the_file_view_turns_them_off(self, window: MainWindow) -> None:
        select(window, TITLE, LOGO)
        assert enabled(window) == (True, False)
        window.open_backstage()
        assert enabled(window) == (False, False)
        window.close_backstage()
        assert enabled(window) == (True, False)

    def test_they_are_among_the_commands_that_the_search_finds(self, window: MainWindow) -> None:
        found = window._searchable_commands()
        assert window.act_group in found and window.act_ungroup in found
