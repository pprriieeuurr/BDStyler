"""Reordering the layers by dragging rows (synthetic drag events: ``layers_support.Drag``).

The drag loop of Qt (``QDrag.exec``) needs a window system that moves a pointer, which an
offscreen platform does not; what the panel does with the events of a drag is what is tested.
"""

from __future__ import annotations

import pytest
from PySide6.QtWidgets import QWidget

from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.layers_panel import LayersPanel
from bdstyler.gui.menu_editor.scene import MenuScene
from bdstyler.models import Menu, Project

from .conftest import BUTTONS, GROUP
from .layers_support import EYE, LOCK, Drag, click, selected, shape

PLAY, SCENES, EXTRAS = BUTTONS
ORIGINAL = ["bandeau", "titre", "logo", PLAY, SCENES, EXTRAS]


@pytest.fixture
def menu(named_project: Project, doc: ProjectDocument) -> Menu:
    return doc.project.menus[0]


def stacked(menu: Menu) -> list[str]:
    return [element.id for element in menu.elements]


def z_order(scene: MenuScene, menu: Menu) -> list[str]:
    """The elements by the stacking value of their items on the canvas, the background first."""
    items = [scene.item_for(element.id) for element in menu.elements]
    return [
        item.element_id
        for item in sorted((i for i in items if i is not None), key=lambda i: i.zValue())
    ]


class TestDropOnLooseRows:
    def test_a_drop_stacks_the_elements_in_one_undo_step(
        self, layers: LayersPanel, layers_scene: MenuScene, menu: Menu, doc: ProjectDocument
    ) -> None:
        steps = doc.undo_stack.count()
        drag = Drag(layers, ["bandeau"])

        assert drag.over(SCENES, "above") is True
        drag.drop()

        expected = ["titre", "logo", PLAY, SCENES, "bandeau", EXTRAS]
        assert stacked(menu) == expected
        assert z_order(layers_scene, menu) == expected
        assert shape(layers) == list(reversed(expected))
        assert doc.undo_stack.count() == steps + 1
        assert doc.undo_stack.undoText() == "Réordonner les calques"

        doc.undo_stack.undo()
        assert stacked(menu) == ORIGINAL
        assert shape(layers) == list(reversed(ORIGINAL))
        doc.undo_stack.redo()
        assert stacked(menu) == expected

    def test_below_a_row_goes_behind_it(self, layers: LayersPanel, menu: Menu) -> None:
        drag = Drag(layers, [EXTRAS])

        assert drag.over("titre", "below")
        drag.drop()

        assert stacked(menu) == ["bandeau", EXTRAS, "titre", "logo", PLAY, SCENES]

    def test_in_the_middle_of_a_row_the_nearest_edge_counts(
        self, layers: LayersPanel, menu: Menu
    ) -> None:
        drag = Drag(layers, ["bandeau"])

        assert drag.over(EXTRAS, "upper half")  # above the first row
        drag.drop()
        assert stacked(menu) == ["titre", "logo", PLAY, SCENES, EXTRAS, "bandeau"]

        drag = Drag(layers, ["titre"])
        assert drag.over(EXTRAS, "lower half")  # under the first row
        drag.drop()
        assert stacked(menu) == ["logo", PLAY, SCENES, "titre", EXTRAS, "bandeau"]

    def test_the_empty_space_is_the_background(self, layers: LayersPanel, menu: Menu) -> None:
        drag = Drag(layers, [EXTRAS])

        assert drag.over(None)
        drag.drop()

        assert stacked(menu) == [EXTRAS, "bandeau", "titre", "logo", PLAY, SCENES]

    def test_several_rows_move_together(self, layers: LayersPanel, menu: Menu) -> None:
        drag = Drag(layers, ["bandeau", "titre"])

        assert drag.over(EXTRAS, "above")
        drag.drop()

        assert stacked(menu) == ["logo", PLAY, SCENES, EXTRAS, "bandeau", "titre"]

    def test_the_rows_dragged_stay_selected(
        self, layers: LayersPanel, layers_scene: MenuScene
    ) -> None:
        drag = Drag(layers, ["bandeau", "titre"])
        drag.over(EXTRAS, "above")
        drag.drop()

        assert selected(layers) == {"bandeau", "titre"}
        assert layers_scene.selected_ids() == ["bandeau", "titre"]

    def test_a_hidden_or_locked_row_can_be_moved(self, layers: LayersPanel, menu: Menu) -> None:
        click(layers, "bandeau", EYE)
        click(layers, "titre", LOCK)
        drag = Drag(layers, ["bandeau", "titre"])

        assert drag.over(EXTRAS, "above")
        drag.drop()

        assert stacked(menu)[-2:] == ["bandeau", "titre"]
        assert menu.get_element("bandeau").visible is False
        assert menu.get_element("titre").locked is True

    def test_a_drop_that_changes_nothing_pushes_nothing(
        self, layers: LayersPanel, doc: ProjectDocument, menu: Menu
    ) -> None:
        steps = doc.undo_stack.count()
        drag = Drag(layers, ["logo"])

        assert drag.over(PLAY, "below")  # it is already right under "btn-play"
        drag.drop()

        assert stacked(menu) == ORIGINAL
        assert doc.undo_stack.count() == steps

    def test_the_document_changes_after_the_drop_and_not_inside_it(
        self, layers: LayersPanel, menu: Menu
    ) -> None:
        """The rows are not made again while Qt is still finishing the drag."""
        drag = Drag(layers, ["bandeau"])
        drag.over(EXTRAS, "above")

        drag.drop(settle=False)
        assert stacked(menu) == ORIGINAL

        from PySide6.QtWidgets import QApplication

        QApplication.processEvents()
        assert stacked(menu) == [*ORIGINAL[1:], "bandeau"]

    def test_leaving_the_panel_cancels_the_drop(
        self, layers: LayersPanel, menu: Menu, doc: ProjectDocument
    ) -> None:
        steps = doc.undo_stack.count()
        drag = Drag(layers, ["bandeau"])
        drag.over(EXTRAS, "above")

        drag.leave()
        drag.drop()

        assert stacked(menu) == ORIGINAL
        assert doc.undo_stack.count() == steps

    def test_the_last_place_the_drag_was_accepted_is_the_one_that_counts(
        self, layers: LayersPanel, menu: Menu
    ) -> None:
        drag = Drag(layers, ["bandeau"])
        drag.over(EXTRAS, "above")
        drag.over(PLAY, "below")  # where it ends

        drag.drop()

        assert stacked(menu) == ["titre", "logo", "bandeau", PLAY, SCENES, EXTRAS]

    def test_a_refused_place_leaves_nothing_to_drop(
        self, grouped_layers: LayersPanel, menu: Menu, doc: ProjectDocument
    ) -> None:
        steps = doc.undo_stack.count()
        drag = Drag(grouped_layers, ["logo"])
        assert drag.over(GROUP, "above") is True  # a place that is good…
        assert drag.over(SCENES, "above") is False  # … then one inside the group

        drag.drop()

        assert doc.undo_stack.count() == steps


class TestDropAndGroups:
    def test_a_group_moves_as_one(
        self, grouped_layers: LayersPanel, menu: Menu, layers_scene: MenuScene
    ) -> None:
        drag = Drag(grouped_layers, [GROUP])

        assert drag.over("logo", "below")
        drag.drop()

        assert stacked(menu) == ["bandeau", "titre", PLAY, SCENES, EXTRAS, "logo"]
        assert shape(grouped_layers) == [
            "logo",
            (GROUP, [EXTRAS, SCENES, PLAY]),
            "titre",
            "bandeau",
        ]
        assert layers_scene.selected_ids() == list(BUTTONS)

    def test_a_loose_row_goes_over_a_group_not_in_it(
        self, grouped_layers: LayersPanel, menu: Menu
    ) -> None:
        drag = Drag(grouped_layers, ["bandeau"])

        assert drag.over(EXTRAS, "above") is False  # between the group row and the first member
        assert drag.over(GROUP, "above") is True
        drag.drop()

        assert stacked(menu) == ["titre", "logo", PLAY, SCENES, EXTRAS, "bandeau"]

    def test_under_the_last_member_is_under_the_group(
        self, grouped_layers: LayersPanel, menu: Menu
    ) -> None:
        drag = Drag(grouped_layers, ["bandeau"])

        assert drag.over(PLAY, "below")
        drag.drop()

        assert stacked(menu) == ["titre", "logo", "bandeau", PLAY, SCENES, EXTRAS]

    def test_never_between_the_members_of_a_group(self, grouped_layers: LayersPanel) -> None:
        drag = Drag(grouped_layers, ["logo"])

        assert drag.over(SCENES, "above") is False
        assert drag.over(SCENES, "below") is False
        assert drag.over(PLAY, "above") is False

    def test_a_member_moves_inside_its_group(self, grouped_layers: LayersPanel, menu: Menu) -> None:
        drag = Drag(grouped_layers, [PLAY])

        assert drag.over(EXTRAS, "above")
        drag.drop()

        assert stacked(menu) == ["bandeau", "titre", "logo", SCENES, EXTRAS, PLAY]
        assert shape(grouped_layers)[0] == (GROUP, [PLAY, EXTRAS, SCENES])

    def test_the_line_under_an_open_group_row_is_above_its_first_member(
        self, grouped_layers: LayersPanel, menu: Menu
    ) -> None:
        drag = Drag(grouped_layers, [PLAY])

        assert drag.over(GROUP, "below")
        drag.drop()

        assert shape(grouped_layers)[0] == (GROUP, [PLAY, EXTRAS, SCENES])

    def test_a_member_never_leaves_its_group(self, grouped_layers: LayersPanel) -> None:
        drag = Drag(grouped_layers, [PLAY])

        for target, where in (("logo", "above"), ("titre", "below"), ("bandeau", "below")):
            assert drag.over(target, where) is False, (target, where)
        assert drag.over(None) is False

    def test_the_middle_of_a_group_row_takes_no_drop(self, grouped_layers: LayersPanel) -> None:
        drag = Drag(grouped_layers, ["logo"])

        assert drag.over(GROUP, "on") is False

    def test_a_drop_on_a_group_row_keeps_every_member_where_it_was(
        self, grouped_layers: LayersPanel, menu: Menu, doc: ProjectDocument
    ) -> None:
        steps = doc.undo_stack.count()
        drag = Drag(grouped_layers, ["logo"])
        drag.over(GROUP, "on")

        drag.drop()

        assert doc.undo_stack.count() == steps
        assert shape(grouped_layers)[0] == (GROUP, [EXTRAS, SCENES, PLAY])

    def test_rows_of_two_levels_are_not_dropped_together(self, grouped_layers: LayersPanel) -> None:
        drag = Drag(grouped_layers, ["logo", PLAY])

        assert drag.over("bandeau", "below") is False

    def test_a_group_is_not_dropped_into_itself(self, grouped_layers: LayersPanel) -> None:
        drag = Drag(grouped_layers, [GROUP])

        assert drag.over(SCENES, "above") is False
        assert drag.over(GROUP, "on") is False


class TestForeignDrags:
    def test_only_what_comes_from_the_panel_itself_or_from_nowhere_is_taken(
        self, layers: LayersPanel
    ) -> None:
        other = QWidget()

        # ``None``: a drag that Qt does not know the origin of, as the ones of these tests.
        assert layers._from_here(None) is True
        assert layers._from_here(layers) is True
        assert layers._from_here(other) is False
        assert layers._from_here(layers.viewport()) is False
