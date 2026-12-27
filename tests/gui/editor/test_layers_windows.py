"""The layers panel in the two interfaces: where it is, what it follows, when it cannot be used,
what is kept of its place from one session to the next.

The panel on its own is in ``test_layers_panel*.py``; here it is the windows that are tested.
The windows of the ``legacy`` and ``modern`` fixtures are closed after the test; one that a test
makes itself is not (a window whose project was changed asks about it before it closes).
"""

from __future__ import annotations

import copy
from pathlib import Path

import pytest
from PySide6.QtCore import QSettings, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDockWidget, QLineEdit, QMenu, QToolButton

from bdstyler.gui import layer_ops
from bdstyler.gui import main_window as main_window_module
from bdstyler.gui import operations as ops
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.layer_delegate import LayerColors
from bdstyler.gui.layers_panel import LayersPanel
from bdstyler.gui.main_window import MainWindow
from bdstyler.gui.modern import window as window_module
from bdstyler.gui.modern.format_pane import PROPERTIES, TITLE
from bdstyler.gui.modern.theme import DARK, LIGHT, Theme
from bdstyler.gui.modern.window import ModernWindow
from bdstyler.models import ElementKind, Project

from .conftest import BUTTONS, GROUP, shown
from .layers_support import CTRL, EYE, LOCK, click, row, selected

#: The identifiers of the elements of the main menu of ``named_project``, front first.
FRONT_FIRST = ["btn-extras", "btn-scenes", "btn-play", "logo", "titre", "bandeau"]


def ids(panel: LayersPanel) -> list[str]:
    """The identifiers of the top level rows of the panel (groups included), front first."""
    panel.flush()
    return [LayersPanel.identifier(panel.topLevelItem(i)) for i in range(panel.topLevelItemCount())]


def dock_of(window: MainWindow, name: str) -> QDockWidget:
    found = window.findChild(QDockWidget, name)
    assert found is not None, name
    return found


def hidden_element(window: MainWindow, element_id: str) -> bool:
    """Whether the project says that the element is hidden."""
    element = window.document.project.menus[0].get_element(element_id)
    assert element is not None
    return not element.visible


@pytest.fixture
def kept_layout(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> QSettings:
    """Where the windows made with ``restore_state`` keep their layout: a file, never the
    settings of the system.
    """
    path = tmp_path / "layout.ini"

    def settings(*_names: str) -> QSettings:
        return QSettings(str(path), QSettings.Format.IniFormat)

    monkeypatch.setattr(window_module, "QSettings", settings)
    monkeypatch.setattr(main_window_module, "QSettings", settings)
    return settings()


class TestLegacyWindow:
    def test_the_panel_is_a_dock_under_the_project_dock(self, legacy: MainWindow) -> None:
        dock, project = dock_of(legacy, "dock-layers"), dock_of(legacy, "dock-project")

        assert dock.widget() is legacy._layers
        assert dock.isVisible() and dock.windowTitle() == "Calques"
        assert legacy.dockWidgetArea(dock) == Qt.DockWidgetArea.LeftDockWidgetArea
        assert dock.geometry().top() >= project.geometry().bottom()  # under it, not beside it

    def test_the_panel_lists_the_menu_of_the_tab(self, legacy: MainWindow) -> None:
        assert ids(legacy._layers) == FRONT_FIRST

    def test_the_dock_has_a_command_in_the_view_menu_that_hides_and_shows_it(
        self, legacy: MainWindow
    ) -> None:
        dock = dock_of(legacy, "dock-layers")
        toggle = dock.toggleViewAction()
        view_menu = next(a.menu() for a in legacy.menuBar().actions() if a.text() == "&Affichage")
        assert isinstance(view_menu, QMenu)
        assert toggle in legacy._panel_actions() and toggle in view_menu.actions()
        assert toggle.text() == "Calques" and toggle.isChecked()

        toggle.trigger()
        assert not dock.isVisible()
        toggle.trigger()
        assert dock.isVisible()

    def test_what_the_canvas_selects_the_panel_selects(self, legacy: MainWindow) -> None:
        scene = legacy.current_scene()
        assert scene is not None

        scene.select_ids(["logo", "titre"])

        assert selected(legacy._layers) == {"logo", "titre"}

    def test_what_the_panel_selects_the_canvas_selects(self, legacy: MainWindow) -> None:
        scene = legacy.current_scene()
        assert scene is not None

        click(legacy._layers, "logo")

        assert scene.selected_ids() == ["logo"]
        assert legacy._selection_label.text() == "1 sélectionné"  # the status bar follows too

    def test_the_eye_of_the_panel_hides_the_element_of_the_canvas_and_undo_shows_it(
        self, legacy: MainWindow
    ) -> None:
        scene = legacy.current_scene()
        assert scene is not None
        item = scene.item_for("logo")
        assert item is not None and item.isVisible()

        click(legacy._layers, "logo", EYE)
        assert hidden_element(legacy, "logo") and not item.isVisible()

        legacy.document.undo_stack.undo()
        assert not hidden_element(legacy, "logo") and item.isVisible()
        assert ids(legacy._layers) == FRONT_FIRST

    def test_the_lock_of_the_panel_locks_the_element(self, legacy: MainWindow) -> None:
        click(legacy._layers, "logo", LOCK)

        element = legacy.document.project.menus[0].get_element("logo")
        assert element is not None and element.locked

    def test_the_panel_follows_the_tab_that_is_in_front(self, legacy: MainWindow) -> None:
        first = legacy.document.project.menus[0]
        other = legacy.document.project.menus[1]

        legacy.open_menu(other.id)
        QApplication.processEvents()
        assert ids(legacy._layers) == [element.id for element in reversed(other.elements)]

        legacy.open_menu(first.id)
        QApplication.processEvents()
        assert ids(legacy._layers) == FRONT_FIRST

    def test_each_tab_keeps_its_own_selection_in_the_panel(self, legacy: MainWindow) -> None:
        first = legacy.current_scene()
        assert first is not None
        first.select_ids(["titre"])

        legacy.open_menu(legacy.document.project.menus[1].id)
        QApplication.processEvents()
        assert selected(legacy._layers) == set()

        legacy.open_menu(first.menu_id)
        QApplication.processEvents()
        assert selected(legacy._layers) == {"titre"}

    def test_the_panel_is_disabled_in_the_simulation_and_enabled_again_after(
        self, legacy: MainWindow
    ) -> None:
        assert legacy._layers.isEnabled()

        legacy.act_simulation.setChecked(True)
        assert not legacy._layers.isEnabled()
        assert ids(legacy._layers) == FRONT_FIRST  # disabled, not emptied

        legacy.act_simulation.setChecked(False)
        assert legacy._layers.isEnabled()

    def test_a_click_on_a_disabled_panel_changes_nothing(self, legacy: MainWindow) -> None:
        legacy.act_simulation.setChecked(True)

        click(legacy._layers, "logo", EYE)

        assert not hidden_element(legacy, "logo")

    def test_the_panel_is_empty_and_disabled_when_no_tab_is_open(self, legacy: MainWindow) -> None:
        for menu_id in legacy.open_menu_ids():
            legacy._discard_tab(menu_id)
        QApplication.processEvents()

        assert ids(legacy._layers) == []
        assert not legacy._layers.isEnabled()

    def test_a_new_project_replaces_the_rows(
        self, legacy: MainWindow, sample_project: Project
    ) -> None:
        other = copy.deepcopy(sample_project)
        other.menus[0].elements = other.menus[0].elements[:2]
        legacy.set_document(ProjectDocument(other))
        QApplication.processEvents()

        assert ids(legacy._layers) == [e.id for e in reversed(other.menus[0].elements)]
        assert len(ids(legacy._layers)) == 2
        assert legacy._layers.isEnabled()

    def test_a_group_has_a_row_and_a_click_on_it_selects_its_members(
        self, qapp: QApplication, grouped_project: Project
    ) -> None:
        window = shown(MainWindow(ProjectDocument(grouped_project), restore_state=False))
        scene = window.current_scene()
        assert scene is not None
        assert window._layers.group_item(GROUP) is not None

        click(window._layers, GROUP)

        assert sorted(scene.selected_ids()) == sorted(BUTTONS)

    def test_the_hidden_dock_stays_hidden_in_the_next_session(
        self, qapp: QApplication, named_project: Project, kept_layout: QSettings
    ) -> None:
        first = shown(MainWindow(ProjectDocument(named_project), restore_state=True))
        assert dock_of(first, "dock-layers").isVisible()
        dock_of(first, "dock-layers").toggleViewAction().trigger()
        first.save_window_settings()

        again = shown(MainWindow(ProjectDocument(copy.deepcopy(named_project)), restore_state=True))

        assert not dock_of(again, "dock-layers").isVisible()
        assert dock_of(again, "dock-project").isVisible()


class TestModernWindow:
    def test_the_panel_is_the_third_section_of_the_navigation_pane(
        self, modern: ModernWindow
    ) -> None:
        navigation = modern._navigation
        panel = navigation.layers_panel
        assert modern._layers is panel
        assert navigation.isAncestorOf(panel) and panel.isVisible()
        assert navigation.layers_label.text() == "Calques"

        def top(widget: object) -> int:
            return widget.mapTo(navigation, widget.rect().topLeft()).y()  # type: ignore[attr-defined]

        assert top(navigation.menu_list) < top(navigation.video_list) < top(panel)

    def test_the_panel_lists_the_menu_of_the_tab(self, modern: ModernWindow) -> None:
        assert ids(modern._layers) == FRONT_FIRST

    def test_the_ribbon_has_a_toggle_for_it(self, modern: ModernWindow) -> None:
        assert modern.act_layers.isCheckable() and modern.act_layers.isChecked()
        assert modern.act_layers in modern._panel_actions()
        assert modern.act_layers.text() == "Volet des &calques"

    def test_the_toggle_hides_and_shows_the_section_and_leaves_the_other_panes(
        self, modern: ModernWindow
    ) -> None:
        section = modern._navigation.layers_section
        assert section.isVisible()

        modern.act_layers.trigger()
        QApplication.processEvents()
        assert not section.isVisible() and not modern._layers.isVisible()
        assert modern._navigation.menu_list.isVisible()  # the menus and titles stay
        assert modern._navigation.video_list.isVisible()

        modern.act_layers.trigger()
        QApplication.processEvents()
        assert section.isVisible() and modern._layers.isVisible()

    def test_the_toggle_of_the_navigation_pane_takes_the_layers_with_it(
        self, modern: ModernWindow
    ) -> None:
        modern.act_navigation_pane.trigger()
        QApplication.processEvents()
        assert not modern._layers.isVisible()

        modern.act_navigation_pane.trigger()
        QApplication.processEvents()
        assert modern._layers.isVisible()

    def test_what_the_canvas_selects_the_panel_selects(self, modern: ModernWindow) -> None:
        scene = modern.current_scene()
        assert scene is not None

        scene.select_ids(["titre"])

        assert selected(modern._layers) == {"titre"}

    def test_a_selection_in_the_panel_shows_the_properties_of_the_element(
        self, modern: ModernWindow
    ) -> None:
        modern._format_pane.show_page(TITLE)

        click(modern._layers, "logo")
        QApplication.processEvents()

        scene = modern.current_scene()
        assert scene is not None and scene.selected_ids() == ["logo"]
        assert modern._format_pane.current == PROPERTIES  # as a click on the canvas would

    def test_the_eye_hides_the_element_and_undo_shows_it(self, modern: ModernWindow) -> None:
        click(modern._layers, "titre", EYE)
        assert hidden_element(modern, "titre")

        modern.document.undo_stack.undo()
        assert not hidden_element(modern, "titre")

    def test_the_panel_is_disabled_in_the_simulation(self, modern: ModernWindow) -> None:
        modern.act_simulation.setChecked(True)
        assert not modern._layers.isEnabled()

        modern.act_simulation.setChecked(False)
        assert modern._layers.isEnabled()

    def test_the_panel_is_disabled_while_the_file_view_is_open(self, modern: ModernWindow) -> None:
        modern.open_backstage()
        assert not modern._layers.isEnabled()

        modern.close_backstage()
        assert modern._layers.isEnabled()

    def test_the_file_view_over_a_simulation_gives_back_a_disabled_panel(
        self, modern: ModernWindow
    ) -> None:
        modern.act_simulation.setChecked(True)
        modern.open_backstage()
        modern.close_backstage()

        assert not modern._layers.isEnabled()  # the simulation is still playing

    def test_the_panel_follows_the_tab_that_is_in_front(self, modern: ModernWindow) -> None:
        other = modern.document.project.menus[1]

        modern.open_menu(other.id)
        QApplication.processEvents()

        assert ids(modern._layers) == [element.id for element in reversed(other.elements)]

    @pytest.mark.parametrize("theme", [LIGHT, DARK], ids=["light", "dark"])
    def test_the_colors_of_the_rows_are_those_of_the_theme(
        self, modern: ModernWindow, monkeypatch: pytest.MonkeyPatch, theme: Theme
    ) -> None:
        monkeypatch.setattr(window_module, "current_theme", lambda: theme)
        modern._apply_theme()

        colors = modern._layers.colors
        assert isinstance(colors, LayerColors)
        assert (colors.text.name(), colors.selected.name()) == (theme.text, theme.selected)

    def test_the_visibility_of_the_section_is_kept_for_the_next_session(
        self, qapp: QApplication, named_project: Project, kept_layout: QSettings
    ) -> None:
        first = shown(ModernWindow(ProjectDocument(named_project), restore_state=True))
        first.act_layers.trigger()
        first.save_window_settings()
        assert kept_layout.value("modern/layers_pane") in (False, "false")

        again = shown(
            ModernWindow(ProjectDocument(copy.deepcopy(named_project)), restore_state=True)
        )
        assert not again.act_layers.isChecked() and not again._navigation.layers_section.isVisible()
        assert again.act_navigation_pane.isChecked() and again.act_format_pane.isChecked()

        untouched = ModernWindow(ProjectDocument(copy.deepcopy(named_project)), restore_state=False)
        assert untouched.act_layers.isChecked()


class TestGroupCommands:
    """Group and Ungroup change the rows without a change of what the canvas has selected: the
    selected rows follow the project all the same, in both windows.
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


@pytest.mark.parametrize("kind", ["legacy", "modern"])
def test_the_two_windows_make_the_same_change_with_the_same_undo_text(
    request: pytest.FixtureRequest, kind: str
) -> None:
    window: MainWindow = request.getfixturevalue(kind)

    click(window._layers, "logo", EYE)

    assert window.document.undo_stack.undoText() == "Masquer"
    assert hidden_element(window, "logo")


def test_a_name_being_typed_in_the_layers_survives_a_change_of_its_row(
    window: MainWindow,
) -> None:
    """The Undo button takes no focus: the editor of the name stays open while it undoes."""
    panel = window._layers
    click(panel, "titre", EYE)  # one step to undo, which changes the row
    panel.editItem(row(panel, "titre"), 0)
    editor = panel.viewport().findChild(QLineEdit)
    assert editor is not None and QApplication.focusWidget() is editor
    row(panel, "titre").setText(0, "Autre")  # nothing typed yet: the editor follows its row
    assert editor.text() == "Autre"
    editor.selectAll()
    QTest.keyClicks(editor, "Mon titre")
    undo = next(
        button
        for button in window.findChildren(QToolButton)
        if button.defaultAction() is window.act_undo and button.isVisible()
    )

    QTest.mouseClick(undo, Qt.MouseButton.LeftButton)
    QApplication.processEvents()

    assert not hidden_element(window, "titre")  # the row did change
    assert QApplication.focusWidget() is editor and editor.text() == "Mon titre"
    QTest.keyClick(editor, Qt.Key.Key_Return)
    QApplication.processEvents()
    element = window.document.project.menus[0].get_element("titre")
    assert element is not None and element.name == "Mon titre"


def test_an_undo_after_saving_a_layer_name_is_not_written_over(
    window: MainWindow, tmp_path: Path
) -> None:
    panel = window._layers
    panel.editItem(row(panel, "titre"), 0)
    editor = panel.viewport().findChild(QLineEdit)
    assert editor is not None and QApplication.focusWidget() is editor
    label = editor.text()
    editor.selectAll()
    QTest.keyClicks(editor, "Mon titre")
    assert window.save_to(tmp_path / "film.bdstyler")  # Ctrl+S: the name stays being typed
    stack = window.document.undo_stack
    assert stack.count() == 1
    undo = next(
        button
        for button in window.findChildren(QToolButton)
        if button.defaultAction() is window.act_undo and button.isVisible()
    )

    QTest.mouseClick(undo, Qt.MouseButton.LeftButton)  # takes no focus
    QApplication.processEvents()

    assert editor.text() == label
    view = window.current_view()
    assert view is not None
    view.setFocus()  # leaves the line
    QApplication.processEvents()
    assert stack.canRedo() and stack.count() == 1


def test_a_letter_typed_and_erased_in_a_name_saved_leaves_it_to_an_undo(
    window: MainWindow, tmp_path: Path
) -> None:
    panel = window._layers
    panel.editItem(row(panel, "titre"), 0)
    editor = panel.viewport().findChild(QLineEdit)
    assert editor is not None and QApplication.focusWidget() is editor
    label = editor.text()
    editor.selectAll()
    QTest.keyClicks(editor, "Mon titre")
    assert window.save_to(tmp_path / "film.bdstyler")
    QTest.keyClick(editor, Qt.Key.Key_X)
    QTest.keyClick(editor, Qt.Key.Key_Backspace)  # the line holds the name written again
    stack = window.document.undo_stack
    stack.undo()
    QApplication.processEvents()
    assert editor.text() == label
    view = window.current_view()
    assert view is not None
    view.setFocus()
    QApplication.processEvents()
    assert stack.canRedo() and stack.count() == 1


def test_a_name_erased_is_not_written_again_over_an_undo(
    window: MainWindow, tmp_path: Path
) -> None:
    panel = window._layers
    menu = window.document.project.menus[0]
    titre = menu.get_element("titre")
    assert titre is not None
    layer_ops.rename_element(window.document, menu.id, "titre", titre.text)  # named as its text
    QApplication.processEvents()
    panel.setCurrentItem(row(panel, "titre"), 0)
    panel.editItem(row(panel, "titre"), 0)
    editor = panel.viewport().findChild(QLineEdit)
    assert editor is not None and QApplication.focusWidget() is editor
    editor.selectAll()
    QTest.keyClick(editor, Qt.Key.Key_Delete)  # no name: the row still shows the text
    assert window.save_to(tmp_path / "film.bdstyler")
    stack = window.document.undo_stack
    stack.undo()
    QApplication.processEvents()
    assert titre.name == titre.text
    assert window.save_to(tmp_path / "film.bdstyler")
    view = window.current_view()
    assert view is not None
    view.setFocus()
    QApplication.processEvents()
    assert titre.name == titre.text and stack.canRedo() and stack.count() == 2


@pytest.mark.parametrize("change", ["element added", "element brought to front"])
def test_an_undo_that_rebuilds_the_layers_drops_the_name_typed(
    change: str, window: MainWindow
) -> None:
    """Written once the rows are made again, the name would drop the step to redo."""
    doc = window.document
    menu = doc.project.menus[0]
    if change == "element added":
        window.add_element(ElementKind.SHAPE)
    else:
        ops.reorder_elements(doc, menu.id, [menu.elements[0].id], "front")
    QApplication.processEvents()
    panel = window._layers
    play = menu.get_element("btn-play")
    assert play is not None
    name = play.name
    panel.setCurrentItem(row(panel, "btn-play"), 0)  # as a double-click does
    panel.editItem(row(panel, "btn-play"), 0)
    editor = panel.viewport().findChild(QLineEdit)
    assert editor is not None and QApplication.focusWidget() is editor
    editor.selectAll()
    QTest.keyClicks(editor, "Mon nom")
    undo = next(
        button
        for button in window.findChildren(QToolButton)
        if button.defaultAction() is window.act_undo and button.isVisible()
    )

    QTest.mouseClick(undo, Qt.MouseButton.LeftButton)  # takes no focus
    QApplication.processEvents()
    view = window.current_view()
    assert view is not None
    view.setFocus()
    QApplication.processEvents()
    assert play.name == name
    assert doc.undo_stack.canRedo() and doc.undo_stack.index() == 0


def test_the_former_name_typed_again_after_an_undo_is_written(window: MainWindow) -> None:
    doc = window.document
    menu = doc.project.menus[0]
    titre = menu.get_element("titre")
    assert titre is not None
    former = titre.name
    layer_ops.rename_element(doc, menu.id, "titre", "Intro")
    QApplication.processEvents()
    panel = window._layers
    panel.setCurrentItem(row(panel, "titre"), 0)
    panel.editItem(row(panel, "titre"), 0)
    editor = panel.viewport().findChild(QLineEdit)
    assert editor is not None and QApplication.focusWidget() is editor
    editor.selectAll()
    QTest.keyClicks(editor, "Other")
    doc.undo_stack.undo()  # the Undo button takes no focus: the line stays open
    QApplication.processEvents()
    assert titre.name == former and editor.text() == "Other"
    editor.selectAll()
    QTest.keyClicks(editor, "Intro")
    QTest.keyClick(editor, Qt.Key.Key_Return)
    QApplication.processEvents()
    assert titre.name == "Intro"


def test_a_name_typed_is_written_when_the_last_redo_brings_another_menu(
    window: MainWindow,
) -> None:
    doc = window.document
    menu = doc.project.menus[0]
    window.new_menu()
    QApplication.processEvents()
    doc.undo_stack.undo()
    QApplication.processEvents()
    play = menu.get_element("btn-play")
    assert play is not None
    panel = window._layers
    panel.setCurrentItem(row(panel, "btn-play"), 0)
    panel.editItem(row(panel, "btn-play"), 0)
    editor = panel.viewport().findChild(QLineEdit)
    assert editor is not None and QApplication.focusWidget() is editor
    editor.selectAll()
    QTest.keyClicks(editor, "Mon nom")

    doc.undo_stack.redo()  # the Redo button takes no focus either
    QApplication.processEvents()
    assert len(doc.project.menus) > 1 and not doc.undo_stack.canRedo()
    assert play.name == "Mon nom"


def test_typing_taken_back_in_the_line_after_an_undo_writes_nothing(window: MainWindow) -> None:
    doc = window.document
    menu = doc.project.menus[0]
    titre = menu.get_element("titre")
    assert titre is not None
    former = titre.name
    layer_ops.rename_element(doc, menu.id, "titre", "Intro")
    QApplication.processEvents()
    panel = window._layers
    panel.setCurrentItem(row(panel, "titre"), 0)
    panel.editItem(row(panel, "titre"), 0)
    editor = panel.viewport().findChild(QLineEdit)
    assert editor is not None and QApplication.focusWidget() is editor
    editor.selectAll()
    QTest.keyClicks(editor, "Other")
    doc.undo_stack.undo()  # the Undo button takes no focus: the line stays open
    QApplication.processEvents()
    QTest.keyClick(editor, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
    assert editor.text() == "Intro"  # the line's own undo
    QTest.keyClick(editor, Qt.Key.Key_Return)
    QApplication.processEvents()
    assert titre.name == former and doc.undo_stack.canRedo()
