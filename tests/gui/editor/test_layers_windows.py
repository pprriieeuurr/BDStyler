"""The layers panel in the window: where it is, what it follows, when it cannot be used, what is
kept of its place from one session to the next.

The panel on its own is in ``test_layers_panel*.py``; here it is the window that is tested. The
window of the ``window`` fixture is closed after the test; one that a test makes itself is closed
by the test (:func:`closed`).
"""

from __future__ import annotations

import copy
from pathlib import Path

import pytest
from PySide6.QtCore import QPoint, QSettings
from PySide6.QtWidgets import QApplication, QMenu

from bdstyler.core.settings import DEFAULT_ACCENT
from bdstyler.gui import main_window as main_window_module
from bdstyler.gui.design import tokens
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.layer_delegate import LayerColors
from bdstyler.gui.layers_panel import LayersPanel
from bdstyler.gui.main_window import MainWindow
from bdstyler.gui.shell.inspector import PROPERTIES, TITLE
from bdstyler.gui.shell.status_bar import ViewButton
from bdstyler.models import Project

from .conftest import BUTTONS, GROUP, closed, shown
from .layers_support import CTRL, EYE, LOCK, click, selected

#: The identifiers of the elements of the main menu of ``named_project``, front first.
FRONT_FIRST = ["btn-extras", "btn-scenes", "btn-play", "logo", "titre", "bandeau"]


def ids(panel: LayersPanel) -> list[str]:
    """The identifiers of the top level rows of the panel (groups included), front first."""
    panel.flush()
    return [LayersPanel.identifier(panel.topLevelItem(i)) for i in range(panel.topLevelItemCount())]


def hidden_element(window: MainWindow, element_id: str) -> bool:
    """Whether the project says that the element is hidden."""
    element = window.document.project.menus[0].get_element(element_id)
    assert element is not None
    return not element.visible


def view_options(window: MainWindow) -> ViewButton:
    """The "View" button of the status bar, whose list holds the options of the view."""
    (button,) = window.statusBar().findChildren(ViewButton)
    return button


@pytest.fixture
def kept_layout(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> QSettings:
    """Where the windows made with ``restore_state`` keep their layout: a file, never the
    settings of the system.
    """
    path = tmp_path / "layout.ini"

    def settings(*_names: str) -> QSettings:
        return QSettings(str(path), QSettings.Format.IniFormat)

    monkeypatch.setattr(main_window_module, "QSettings", settings)
    return settings()


class TestLayersPanel:
    def test_the_panel_is_the_third_section_of_the_side_panel(self, window: MainWindow) -> None:
        navigation = window._navigation
        panel = navigation.layers_panel
        assert window._layers is panel
        assert navigation.isAncestorOf(panel) and panel.isVisible()
        assert navigation.layers_label.text() == "CALQUES (6)"
        # left of the menu being edited
        assert navigation.mapTo(window, QPoint()).x() < window._canvas.mapTo(window, QPoint()).x()

        def top(widget: object) -> int:
            return widget.mapTo(navigation, widget.rect().topLeft()).y()  # type: ignore[attr-defined]

        assert top(navigation.menu_list) < top(navigation.video_list) < top(panel)

    def test_the_panel_lists_the_menu_of_the_tab(self, window: MainWindow) -> None:
        assert ids(window._layers) == FRONT_FIRST

    def test_the_view_options_have_a_toggle_for_it(self, window: MainWindow) -> None:
        assert window.act_layers.isCheckable() and window.act_layers.isChecked()
        assert window.act_layers in view_options(window).menu().actions()
        assert window.act_layers.text() == "Volet des calques"  # no access key in the list

    def test_the_view_menu_of_macos_has_the_toggle_too(self, mac_window: MainWindow) -> None:
        view_menu = next(
            a.menu() for a in mac_window.menuBar().actions() if a.text() == "&Affichage"
        )
        assert isinstance(view_menu, QMenu)
        assert mac_window.act_layers in view_menu.actions()
        mac_window.act_layers.trigger()
        assert not mac_window._navigation.layers_section.isVisible()
        mac_window.act_layers.trigger()
        assert mac_window._navigation.layers_section.isVisible()

    def test_the_toggle_hides_and_shows_the_section_and_leaves_the_other_panes(
        self, window: MainWindow
    ) -> None:
        section = window._navigation.layers_section
        assert section.isVisible()

        window.act_layers.trigger()
        QApplication.processEvents()
        assert not section.isVisible() and not window._layers.isVisible()
        assert window._navigation.menu_list.isVisible()  # the menus and titles stay
        assert window._navigation.video_list.isVisible()

        window.act_layers.trigger()
        QApplication.processEvents()
        assert section.isVisible() and window._layers.isVisible()

    def test_the_toggle_of_the_side_panel_takes_the_layers_with_it(
        self, window: MainWindow
    ) -> None:
        window.act_navigation_pane.trigger()
        QApplication.processEvents()
        assert not window._layers.isVisible()

        window.act_navigation_pane.trigger()
        QApplication.processEvents()
        assert window._layers.isVisible()

    def test_what_the_canvas_selects_the_panel_selects(self, window: MainWindow) -> None:
        scene = window.current_scene()
        assert scene is not None

        scene.select_ids(["logo", "titre"])

        assert selected(window._layers) == {"logo", "titre"}

    def test_what_the_panel_selects_the_canvas_selects(self, window: MainWindow) -> None:
        scene = window.current_scene()
        assert scene is not None

        click(window._layers, "logo")

        assert scene.selected_ids() == ["logo"]
        assert window._selection_label.text() == "1 sélectionné"  # the status bar follows too

    def test_a_selection_in_the_panel_shows_the_properties_of_the_element(
        self, window: MainWindow
    ) -> None:
        window._format_pane.show_page(TITLE)

        click(window._layers, "logo")
        QApplication.processEvents()

        scene = window.current_scene()
        assert scene is not None and scene.selected_ids() == ["logo"]
        assert window._format_pane.current == PROPERTIES  # as a click on the canvas would

    def test_the_eye_of_the_panel_hides_the_element_of_the_canvas_and_undo_shows_it(
        self, window: MainWindow
    ) -> None:
        scene = window.current_scene()
        assert scene is not None
        item = scene.item_for("logo")
        assert item is not None and item.isVisible()

        click(window._layers, "logo", EYE)
        assert hidden_element(window, "logo") and not item.isVisible()

        window.document.undo_stack.undo()
        assert not hidden_element(window, "logo") and item.isVisible()
        assert ids(window._layers) == FRONT_FIRST

    def test_the_eye_is_one_undo_step_named_for_what_it_does(self, window: MainWindow) -> None:
        click(window._layers, "logo", EYE)

        assert window.document.undo_stack.undoText() == "Masquer"
        assert hidden_element(window, "logo")

    def test_the_lock_of_the_panel_locks_the_element(self, window: MainWindow) -> None:
        click(window._layers, "logo", LOCK)

        element = window.document.project.menus[0].get_element("logo")
        assert element is not None and element.locked

    def test_the_panel_follows_the_tab_that_is_in_front(self, window: MainWindow) -> None:
        first = window.document.project.menus[0]
        other = window.document.project.menus[1]

        window.open_menu(other.id)
        QApplication.processEvents()
        assert ids(window._layers) == [element.id for element in reversed(other.elements)]

        window.open_menu(first.id)
        QApplication.processEvents()
        assert ids(window._layers) == FRONT_FIRST

    def test_each_tab_keeps_its_own_selection_in_the_panel(self, window: MainWindow) -> None:
        first = window.current_scene()
        assert first is not None
        first.select_ids(["titre"])

        window.open_menu(window.document.project.menus[1].id)
        QApplication.processEvents()
        assert selected(window._layers) == set()

        window.open_menu(first.menu_id)
        QApplication.processEvents()
        assert selected(window._layers) == {"titre"}

    def test_the_panel_is_disabled_in_the_simulation_and_enabled_again_after(
        self, window: MainWindow
    ) -> None:
        assert window._layers.isEnabled()

        window.act_simulation.setChecked(True)
        assert not window._layers.isEnabled()
        assert ids(window._layers) == FRONT_FIRST  # disabled, not emptied

        window.act_simulation.setChecked(False)
        assert window._layers.isEnabled()

    def test_a_click_on_a_disabled_panel_changes_nothing(self, window: MainWindow) -> None:
        window.act_simulation.setChecked(True)

        click(window._layers, "logo", EYE)

        assert not hidden_element(window, "logo")

    def test_the_panel_is_disabled_while_the_file_view_is_open(self, window: MainWindow) -> None:
        window.open_backstage()
        assert not window._layers.isEnabled()

        window.close_backstage()
        assert window._layers.isEnabled()

    def test_the_file_view_over_a_simulation_gives_back_a_disabled_panel(
        self, window: MainWindow
    ) -> None:
        window.act_simulation.setChecked(True)
        window.open_backstage()
        window.close_backstage()

        assert not window._layers.isEnabled()  # the simulation is still playing

    def test_the_panel_is_empty_and_disabled_when_no_tab_is_open(self, window: MainWindow) -> None:
        for menu_id in window.open_menu_ids():
            window._discard_tab(menu_id)
        QApplication.processEvents()

        assert ids(window._layers) == []
        assert not window._layers.isEnabled()

    def test_a_new_project_replaces_the_rows(
        self, window: MainWindow, sample_project: Project
    ) -> None:
        other = copy.deepcopy(sample_project)
        other.menus[0].elements = other.menus[0].elements[:2]
        window.set_document(ProjectDocument(other))
        QApplication.processEvents()

        assert ids(window._layers) == [e.id for e in reversed(other.menus[0].elements)]
        assert len(ids(window._layers)) == 2
        assert window._layers.isEnabled()

    def test_a_group_has_a_row_and_a_click_on_it_selects_its_members(
        self, grouped_project: Project, window: MainWindow
    ) -> None:
        scene = window.current_scene()
        assert scene is not None
        assert window._layers.group_item(GROUP) is not None

        click(window._layers, GROUP)

        assert sorted(scene.selected_ids()) == sorted(BUTTONS)

    @pytest.mark.parametrize("accent", ["blue", "green"])
    def test_the_colors_of_the_rows_are_those_of_the_theme(
        self, window: MainWindow, accent: str
    ) -> None:
        window.set_accent(accent)
        try:
            theme = tokens.current()
            assert theme == tokens.theme(accent)
            colors = window._layers.colors
            assert isinstance(colors, LayerColors)
            assert colors.text.name() == theme.text_soft
            assert colors.selected.name() == theme.accent_soft
            assert colors.selected_border is not None
            assert colors.selected_border.name() == theme.accent
        finally:
            window.set_accent(DEFAULT_ACCENT)  # the theme of the application outlives the test

    def test_the_visibility_of_the_section_is_kept_for_the_next_session(
        self, qapp: QApplication, named_project: Project, kept_layout: QSettings
    ) -> None:
        first = shown(MainWindow(ProjectDocument(named_project), restore_state=True))
        first.act_layers.trigger()
        first.save_window_settings()
        assert kept_layout.value("editor/layers_pane") in (False, "false")

        again = shown(MainWindow(ProjectDocument(copy.deepcopy(named_project)), restore_state=True))
        assert not again.act_layers.isChecked() and not again._navigation.layers_section.isVisible()
        assert again.act_navigation_pane.isChecked() and again.act_format_pane.isChecked()

        untouched = shown(
            MainWindow(ProjectDocument(copy.deepcopy(named_project)), restore_state=False)
        )
        assert untouched.act_layers.isChecked()
        for window in (first, again, untouched):
            closed(window)


class TestGroupCommands:
    """Group and Ungroup change the rows without a change of what the canvas has selected: the
    selected rows follow the project all the same.
    """

    def test_ungroup_leaves_the_rows_of_the_members_selected(
        self, grouped_project: Project, window: MainWindow
    ) -> None:
        click(window._layers, GROUP)
        assert selected(window._layers) == {GROUP}

        window.act_ungroup.trigger()
        QApplication.processEvents()

        assert selected(window._layers) == set(BUTTONS)
        scene = window.current_scene()
        assert scene is not None and sorted(scene.selected_ids()) == sorted(BUTTONS)

    def test_group_selects_the_row_of_the_group_with_its_members(
        self, named_project: Project, window: MainWindow
    ) -> None:
        click(window._layers, "logo")
        click(window._layers, "titre", keys=CTRL)

        window.act_group.trigger()
        QApplication.processEvents()

        (group,) = (n for n in ids(window._layers) if n not in FRONT_FIRST)
        assert selected(window._layers) == {group, "logo", "titre"}

    def test_group_of_a_group_row_and_an_element_selects_the_new_group(
        self, grouped_project: Project, window: MainWindow
    ) -> None:
        click(window._layers, GROUP)
        click(window._layers, "logo", keys=CTRL)

        window.act_group.trigger()
        QApplication.processEvents()

        (group,) = (n for n in ids(window._layers) if n not in FRONT_FIRST)
        assert group != GROUP
        assert selected(window._layers) == {group, "logo", *BUTTONS}

    def test_undo_and_redo_of_ungroup_keep_the_rows_in_line_with_the_canvas(
        self, grouped_project: Project, window: MainWindow
    ) -> None:
        scene = window.current_scene()
        assert scene is not None
        click(window._layers, GROUP)
        window.act_ungroup.trigger()
        QApplication.processEvents()

        for step in (window.document.undo_stack.undo, window.document.undo_stack.redo):
            step()
            QApplication.processEvents()
            on_canvas = set(scene.selected_ids())
            on_rows = {i for i in selected(window._layers) if i not in (GROUP,)}
            assert on_canvas == set(BUTTONS) and set(BUTTONS) <= on_rows
