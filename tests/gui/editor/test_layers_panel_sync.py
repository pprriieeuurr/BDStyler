"""The layers panel keeps up with the project: what changes it, undo and redo, other documents."""

from __future__ import annotations

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from shiboken6 import delete

from bdstyler.gui import operations as ops
from bdstyler.gui.commands import SetFieldCommand
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.group_ops import group_elements, ungroup_elements
from bdstyler.gui.layer_ops import rename_element, reorder_layers, set_flag
from bdstyler.gui.layers_panel import LayersPanel
from bdstyler.gui.menu_editor.scene import MenuScene
from bdstyler.models import Menu, Project, Rect, ShapeElement

from .conftest import BUTTONS, GROUP
from .layers_support import CTRL, click, row, selected, selection_changes, shape

PLAY, SCENES, EXTRAS = BUTTONS
FRONT_FIRST = [EXTRAS, SCENES, PLAY, "logo", "titre", "bandeau"]


@pytest.fixture
def menu(named_project: Project, doc: ProjectDocument) -> Menu:
    return doc.project.menus[0]


def new_shape(name: str = "nouveau") -> ShapeElement:
    return ShapeElement(name=name, rect=Rect(0, 0, 100, 100))


class TestStructure:
    def test_an_added_element_is_the_first_row(
        self, layers: LayersPanel, doc: ProjectDocument, menu: Menu
    ) -> None:
        added = ops.add_element(doc, menu.id, new_shape())

        assert shape(layers) == [added, *FRONT_FIRST]
        assert row(layers, added).text(0) == "nouveau"

    def test_a_removed_element_leaves_and_comes_back_with_undo(
        self, layers: LayersPanel, doc: ProjectDocument, menu: Menu
    ) -> None:
        ops.delete_elements(doc, menu.id, ["logo"])
        assert shape(layers) == [EXTRAS, SCENES, PLAY, "titre", "bandeau"]
        assert layers.element_item("logo") is None

        doc.undo_stack.undo()
        assert shape(layers) == FRONT_FIRST
        doc.undo_stack.redo()
        assert shape(layers) == [EXTRAS, SCENES, PLAY, "titre", "bandeau"]

    def test_reordering_from_anywhere_reorders_the_rows(
        self, layers: LayersPanel, doc: ProjectDocument, menu: Menu
    ) -> None:
        reorder_layers(doc, menu.id, list(reversed([element.id for element in menu.elements])))

        assert shape(layers) == list(reversed(FRONT_FIRST))
        doc.undo_stack.undo()
        assert shape(layers) == FRONT_FIRST

    def test_grouping_and_ungrouping_make_and_dissolve_a_group_row(
        self, layers: LayersPanel, doc: ProjectDocument, menu: Menu
    ) -> None:
        group = group_elements(doc, menu.id, ["titre", "logo"])
        assert group is not None
        assert shape(layers) == [EXTRAS, SCENES, PLAY, (group, ["logo", "titre"]), "bandeau"]
        assert row(layers, group).text(0).endswith("(2)")

        ungroup_elements(doc, menu.id, ["titre"])
        assert shape(layers) == [EXTRAS, SCENES, PLAY, "logo", "titre", "bandeau"]

        doc.undo_stack.undo()
        assert shape(layers) == [EXTRAS, SCENES, PLAY, (group, ["logo", "titre"]), "bandeau"]
        doc.undo_stack.undo()
        assert shape(layers) == FRONT_FIRST

    def test_the_count_of_a_group_follows_its_members(
        self, grouped_layers: LayersPanel, doc: ProjectDocument, menu: Menu
    ) -> None:
        assert row(grouped_layers, GROUP).text(0).endswith("(3)")

        ops.delete_elements(doc, menu.id, [SCENES])

        assert row(grouped_layers, GROUP).text(0).endswith("(2)")
        assert shape(grouped_layers)[0] == (GROUP, [EXTRAS, PLAY])

    def test_a_group_left_with_one_member_is_no_group(
        self, grouped_layers: LayersPanel, doc: ProjectDocument, menu: Menu
    ) -> None:
        ops.delete_elements(doc, menu.id, [SCENES, PLAY])

        assert shape(grouped_layers) == [EXTRAS, "logo", "titre", "bandeau"]
        assert grouped_layers.group_item(GROUP) is None

    def test_a_closed_group_stays_closed_when_the_rows_are_made_again(
        self, grouped_layers: LayersPanel, doc: ProjectDocument, menu: Menu
    ) -> None:
        row(grouped_layers, GROUP).setExpanded(False)

        ops.add_element(doc, menu.id, new_shape())

        assert not row(grouped_layers, GROUP).isExpanded()

    def test_a_closed_group_stays_closed_with_the_current_row_in_it(
        self, grouped_layers: LayersPanel, doc: ProjectDocument, menu: Menu
    ) -> None:
        """Giving the row made again the focus opened its group."""
        grouped_layers.setCurrentItem(row(grouped_layers, EXTRAS))
        row(grouped_layers, GROUP).setExpanded(False)

        ops.add_element(doc, menu.id, new_shape())

        assert not row(grouped_layers, GROUP).isExpanded()
        current = grouped_layers.currentItem()
        assert current is not None and grouped_layers.identifier(current) == EXTRAS

    def test_the_scroll_position_is_kept_when_the_rows_are_made_again(
        self, layers: LayersPanel, doc: ProjectDocument, menu: Menu
    ) -> None:
        for number in range(40):
            ops.add_element(doc, menu.id, new_shape(f"forme {number}"))
        layers.flush()
        bar = layers.verticalScrollBar()
        assert bar.maximum() > 0
        bar.setValue(bar.maximum() // 2)
        value = bar.value()

        reorder_layers(doc, menu.id, list(reversed([element.id for element in menu.elements])))

        assert bar.value() == value


class TestBursts:
    """Fifty signals of one operation are one refresh, made when the events that follow ran."""

    @pytest.fixture
    def made(self, layers: LayersPanel, monkeypatch: pytest.MonkeyPatch) -> list[int]:
        """One entry each time that the panel makes all its rows again."""
        calls: list[int] = []
        original = layers._rebuild

        def counting(*args: object) -> None:
            calls.append(1)
            original(*args)  # type: ignore[arg-type]

        monkeypatch.setattr(layers, "_rebuild", counting)
        return calls

    def test_the_rows_are_made_once_for_all_the_signals_of_an_operation(
        self, layers: LayersPanel, doc: ProjectDocument, menu: Menu, made: list[int]
    ) -> None:
        group = group_elements(doc, menu.id, ["bandeau", "titre", "logo"])
        assert made == []  # not while the operation is still sending its signals

        QApplication.processEvents()

        assert len(made) == 1
        assert shape(layers) == [EXTRAS, SCENES, PLAY, (group, ["logo", "titre", "bandeau"])]

    def test_reading_the_rows_makes_them_at_once(
        self, layers: LayersPanel, doc: ProjectDocument, menu: Menu, made: list[int]
    ) -> None:
        ops.delete_elements(doc, menu.id, ["logo"])

        assert layers.element_item("logo") is None

        assert len(made) == 1
        QApplication.processEvents()
        assert len(made) == 1  # and not once more afterwards

    def test_a_change_that_comes_while_the_rows_wait_is_not_lost(
        self, layers: LayersPanel, doc: ProjectDocument, menu: Menu
    ) -> None:
        ops.delete_elements(doc, menu.id, ["logo"])
        set_flag(doc, menu.id, ["titre"], "visible", False)

        assert row(layers, "titre").toolTip(1) == "<qt>Afficher</qt>"
        assert layers.element_item("logo") is None

    def test_an_element_just_added_can_be_selected_at_once(
        self, layers: LayersPanel, layers_scene: MenuScene, doc: ProjectDocument, menu: Menu
    ) -> None:
        added = ops.add_element(doc, menu.id, new_shape())

        layers_scene.select_ids([added])

        assert selected(layers) == {added}

    def test_nothing_is_made_for_a_scene_that_is_not_followed_any_more(
        self, layers: LayersPanel, doc: ProjectDocument, menu: Menu, made: list[int]
    ) -> None:
        ops.delete_elements(doc, menu.id, ["logo"])

        layers.follow(None)
        QApplication.processEvents()

        assert len(made) == 1  # the one of follow(None)
        assert shape(layers) == []

    def test_a_click_finds_the_rows_that_have_just_changed(
        self, layers: LayersPanel, layers_scene: MenuScene, doc: ProjectDocument, menu: Menu
    ) -> None:
        ops.delete_elements(doc, menu.id, [EXTRAS])  # every row moves up by one

        click(layers, "logo")

        assert layers_scene.selected_ids() == ["logo"]


class TestInPlace:
    """What changes a row but not the list is shown where the rows are."""

    def test_a_rename_updates_the_row_in_place(
        self, layers: LayersPanel, doc: ProjectDocument, menu: Menu
    ) -> None:
        item = row(layers, "titre")

        rename_element(doc, menu.id, "titre", "Mon titre")

        assert row(layers, "titre") is item
        assert item.text(0) == "Mon titre"

    def test_a_toggle_updates_the_row_in_place(
        self, layers: LayersPanel, doc: ProjectDocument, menu: Menu
    ) -> None:
        item = row(layers, "logo")

        set_flag(doc, menu.id, ["logo"], "visible", False)

        assert row(layers, "logo") is item
        assert item.toolTip(1) == "<qt>Afficher</qt>"

    def test_the_selection_and_the_current_row_are_kept(
        self, layers: LayersPanel, layers_scene: MenuScene, doc: ProjectDocument, menu: Menu
    ) -> None:
        click(layers, "titre")

        set_flag(doc, menu.id, ["logo"], "locked", True)

        assert selected(layers) == {"titre"}
        assert layers.currentItem() is row(layers, "titre")

    def test_a_change_in_another_menu_does_not_touch_the_rows(
        self, layers: LayersPanel, doc: ProjectDocument
    ) -> None:
        items = {ident: row(layers, ident) for ident in FRONT_FIRST}
        other = doc.project.menus[1]

        ops.add_element(doc, other.id, new_shape())
        set_flag(doc, other.id, ["btn-ch1"], "visible", False)
        ops.delete_elements(doc, other.id, ["btn-ch2"])

        assert shape(layers) == FRONT_FIRST
        assert all(row(layers, ident) is item for ident, item in items.items())

    def test_the_toggle_of_a_group_follows_a_member_changed_elsewhere(
        self, grouped_layers: LayersPanel, doc: ProjectDocument, menu: Menu
    ) -> None:
        set_flag(doc, menu.id, [SCENES], "visible", False)

        assert row(grouped_layers, GROUP).toolTip(1) == "<qt>Masquer tout</qt>"
        doc.undo_stack.undo()
        assert row(grouped_layers, GROUP).toolTip(1) == "<qt>Masquer</qt>"


class TestSelectionStaysInLine:
    """What the rows have selected is what the scene has, also after a change of the project
    that the scene does not announce as a change of its selection.
    """

    def test_ungrouping_a_selected_group_row_selects_the_rows_of_its_members(
        self, grouped_layers: LayersPanel, layers_scene: MenuScene, doc: ProjectDocument, menu: Menu
    ) -> None:
        click(grouped_layers, GROUP)
        assert selected(grouped_layers) == {GROUP}

        with selection_changes(layers_scene) as changes:
            ungroup_elements(doc, menu.id, [PLAY])
            assert selected(grouped_layers) == set(BUTTONS)

        assert changes == []  # the scene had nothing to announce: the panel is what had to follow
        assert layers_scene.selected_ids() == [PLAY, SCENES, EXTRAS]

    def test_undoing_that_selects_the_group_row_again(
        self, grouped_layers: LayersPanel, layers_scene: MenuScene, doc: ProjectDocument, menu: Menu
    ) -> None:
        click(grouped_layers, GROUP)
        ungroup_elements(doc, menu.id, [PLAY])
        assert selected(grouped_layers) == set(BUTTONS)

        doc.undo_stack.undo()

        assert shape(grouped_layers)[0] == (GROUP, [EXTRAS, SCENES, PLAY])
        assert selected(grouped_layers) == {GROUP, *BUTTONS}  # as the scene selects it
        assert layers_scene.selected_ids() == [PLAY, SCENES, EXTRAS]

    def test_a_new_group_of_selected_rows_is_selected_with_its_members(
        self, layers: LayersPanel, layers_scene: MenuScene, doc: ProjectDocument, menu: Menu
    ) -> None:
        click(layers, "logo")
        click(layers, "titre", keys=CTRL)

        group = group_elements(doc, menu.id, layers_scene.selected_ids())

        assert group is not None
        assert selected(layers) == {group, "logo", "titre"}

    def test_a_group_row_selected_with_an_element_gives_one_group_of_them_all(
        self, grouped_layers: LayersPanel, layers_scene: MenuScene, doc: ProjectDocument, menu: Menu
    ) -> None:
        click(grouped_layers, GROUP)
        click(grouped_layers, "logo", keys=CTRL)
        assert selected(grouped_layers) == {GROUP, "logo"}

        group = group_elements(doc, menu.id, layers_scene.selected_ids())

        assert group is not None and group != GROUP
        assert layers_scene.selected_ids() == ["logo", *BUTTONS]
        assert selected(grouped_layers) == {group, "logo", *BUTTONS}

    def test_a_row_selected_while_hidden_is_not_selected_once_shown(
        self, layers: LayersPanel, layers_scene: MenuScene, doc: ProjectDocument, menu: Menu
    ) -> None:
        set_flag(doc, menu.id, ["logo"], "visible", False)
        click(layers, "logo")
        assert selected(layers) == {"logo"} and layers_scene.selected_ids() == []

        set_flag(doc, menu.id, ["logo"], "visible", True)

        assert selected(layers) == set() and layers_scene.selected_ids() == []
        click(layers, "logo")  # one click selects it: the row does not claim to be selected
        assert selected(layers) == {"logo"} and layers_scene.selected_ids() == ["logo"]

    def test_undoing_a_hide_while_the_row_is_selected(
        self, layers: LayersPanel, layers_scene: MenuScene, doc: ProjectDocument, menu: Menu
    ) -> None:
        set_flag(doc, menu.id, ["logo"], "visible", False)
        click(layers, "logo")

        doc.undo_stack.undo()

        assert selected(layers) == set() and layers_scene.selected_ids() == []

    def test_a_member_shown_again_does_not_make_the_group_row_all_selected(
        self, grouped_layers: LayersPanel, layers_scene: MenuScene, doc: ProjectDocument, menu: Menu
    ) -> None:
        set_flag(doc, menu.id, [SCENES], "visible", False)
        click(grouped_layers, GROUP)  # what it shows: play and extras
        assert selected(grouped_layers) == {GROUP}
        assert layers_scene.selected_ids() == [PLAY, EXTRAS]

        set_flag(doc, menu.id, [SCENES], "visible", True)

        # The group is no longer all selected: the rows say what the scene selects.
        assert selected(grouped_layers) == {PLAY, EXTRAS}
        assert layers_scene.selected_ids() == [PLAY, EXTRAS]

    def test_a_row_that_stays_hidden_stays_selected_whatever_else_changes(
        self, layers: LayersPanel, layers_scene: MenuScene, doc: ProjectDocument, menu: Menu
    ) -> None:
        set_flag(doc, menu.id, ["logo"], "visible", False)
        click(layers, "logo")

        set_flag(doc, menu.id, ["titre"], "locked", True)
        rename_element(doc, menu.id, "logo", "Mon logo")
        ops.add_element(doc, menu.id, new_shape())
        reorder_layers(doc, menu.id, list(reversed([element.id for element in menu.elements])))

        assert selected(layers) == {"logo"}

    def test_a_group_row_of_hidden_members_stays_selected(
        self, grouped_layers: LayersPanel, layers_scene: MenuScene, doc: ProjectDocument, menu: Menu
    ) -> None:
        set_flag(doc, menu.id, list(BUTTONS), "visible", False)
        click(grouped_layers, GROUP)
        assert selected(grouped_layers) == {GROUP} and layers_scene.selected_ids() == []

        rename_element(doc, menu.id, PLAY, "Lecture")
        ops.add_element(doc, menu.id, new_shape())

        assert selected(grouped_layers) == {GROUP}

    def test_a_click_on_a_group_row_is_not_undone_by_a_change_of_the_project(
        self, grouped_layers: LayersPanel, layers_scene: MenuScene, doc: ProjectDocument, menu: Menu
    ) -> None:
        click(grouped_layers, GROUP)

        set_flag(doc, menu.id, ["logo"], "locked", True)
        ops.add_element(doc, menu.id, new_shape())

        assert selected(grouped_layers) == {GROUP}  # the row of the group, as the user chose it


class TestFollowing:
    def test_a_menu_followed_by_two_panels_updates_both(
        self, layers: LayersPanel, layers_scene: MenuScene, doc: ProjectDocument, menu: Menu
    ) -> None:
        second = LayersPanel()
        second.set_document(doc)
        second.follow(layers_scene)
        try:
            ops.delete_elements(doc, menu.id, ["logo"])

            assert shape(second) == shape(layers)
        finally:
            second.follow(None)
            second.set_document(None)

    def test_without_a_document_the_panel_is_empty(
        self, layers: LayersPanel, doc: ProjectDocument, menu: Menu
    ) -> None:
        layers.set_document(None)

        assert layers.topLevelItemCount() == 0
        ops.delete_elements(doc, menu.id, ["logo"])  # nobody listens any more
        assert layers.topLevelItemCount() == 0

    def test_another_document_replaces_the_first(
        self, layers: LayersPanel, doc: ProjectDocument, menu: Menu, qapp: QApplication
    ) -> None:
        other = ProjectDocument(Project.new("Autre"))
        scene = MenuScene(other, other.project.menus[0].id)
        try:
            layers.set_document(other)
            layers.follow(scene)
            assert shape(layers) == []

            ops.add_element(other, other.project.menus[0].id, new_shape())
            assert len(shape(layers)) == 1
            ops.delete_elements(doc, menu.id, ["logo"])  # the first document: not listened to
            assert len(shape(layers)) == 1
        finally:
            layers.follow(None)
            scene.dispose()

    def test_a_scene_that_is_gone_leaves_an_empty_panel(
        self, qapp: QApplication, doc: ProjectDocument, named_project: Project, menu: Menu
    ) -> None:
        panel = LayersPanel()
        scene = MenuScene(doc, menu.id)
        panel.set_document(doc)
        panel.follow(scene)
        assert panel.topLevelItemCount() == 6

        scene.dispose()
        delete(scene)
        ops.delete_elements(doc, menu.id, ["logo"])  # must not reach the dead scene
        panel.follow(None)

        assert panel.topLevelItemCount() == 0
        panel.set_document(None)

    def test_a_deleted_menu_leaves_an_empty_panel_and_undo_fills_it_again(
        self, layers: LayersPanel, doc: ProjectDocument
    ) -> None:
        other = doc.project.menus[1]
        scene = MenuScene(doc, other.id)
        try:
            layers.follow(scene)
            assert shape(layers) == ["btn-ch2", "btn-ch1"]

            ops.delete_menu(doc, other.id)
            assert shape(layers) == []

            doc.undo_stack.undo()
            assert shape(layers) == ["btn-ch2", "btn-ch1"]
        finally:
            layers.follow(None)
            scene.dispose()


def test_everything_that_changes_the_rows_is_undone(
    layers: LayersPanel, doc: ProjectDocument, menu: Menu
) -> None:
    added = ops.add_element(doc, menu.id, new_shape())
    group_elements(doc, menu.id, [added, "logo"])
    set_flag(doc, menu.id, ["titre"], "visible", False)
    reorder_layers(doc, menu.id, list(reversed([element.id for element in menu.elements])))
    ops.delete_elements(doc, menu.id, [PLAY])

    while doc.undo_stack.canUndo():
        doc.undo_stack.undo()

    assert shape(layers) == FRONT_FIRST
    assert row(layers, "titre").toolTip(1) == "<qt>Masquer</qt>"


@pytest.mark.parametrize("gesture", ["a click on its row", "Escape"])
def test_the_list_lets_go_of_a_selected_text(
    layers: LayersPanel,
    layers_scene: MenuScene,
    doc: ProjectDocument,
    menu: Menu,
    gesture: str,
) -> None:
    """A button's text selected on the canvas stayed so under a click on the button's row, and
    Escape in the list did nothing."""
    film = doc.project.titles[0].id
    doc.undo_stack.push(
        SetFieldCommand.for_element(doc, menu.id, PLAY, "thumbnail_title_id", film, "Vignette")
    )
    ops.place_labels(doc, menu.id, [PLAY], "below")
    layers_scene.select_ids([PLAY])
    layers_scene.select_label(PLAY)
    assert layers_scene.label_selected() == PLAY and selected(layers) == {PLAY}

    if gesture == "Escape":
        QTest.keyClick(layers, Qt.Key.Key_Escape)
    else:
        click(layers, PLAY)

    assert layers_scene.label_selected() is None
    assert layers_scene.selected_ids() == [PLAY]
