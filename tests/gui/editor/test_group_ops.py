"""Group, ungroup, copy and stack the elements of a group (the operations, without a window)."""

from __future__ import annotations

import pytest
from PySide6.QtWidgets import QApplication

from bdstyler.core.groups import groups_of
from bdstyler.gui import clipboard
from bdstyler.gui import operations as ops
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.group_ops import can_group, can_ungroup, group_elements, ungroup_elements
from bdstyler.models import Menu, Project, Rect, ShapeElement, ShapeKind

from .conftest import BUTTONS, GROUP

PLAY, SCENES, EXTRAS = BUTTONS
BANDEAU, TITLE, LOGO = "bandeau", "titre", "logo"
EVERYTHING = [BANDEAU, TITLE, LOGO, *BUTTONS]


@pytest.fixture
def menu(named_project: Project, doc: ProjectDocument) -> Menu:
    """The main menu of ``doc``; its elements have the identifiers of ``named_project``."""
    return doc.project.menus[0]


def order(menu: Menu) -> list[str]:
    return [element.id for element in menu.elements]


def group_ids(menu: Menu) -> dict[str, str | None]:
    return {element.id: element.group_id for element in menu.elements}


class TestGroupElements:
    def test_groups_the_elements_in_one_undo_step(self, doc: ProjectDocument, menu: Menu) -> None:
        steps = doc.undo_stack.count()
        group = group_elements(doc, menu.id, [TITLE, LOGO])
        assert group is not None
        assert groups_of(menu.elements) == {group: [TITLE, LOGO]}
        assert doc.undo_stack.count() == steps + 1
        assert doc.undo_stack.undoText() == "Grouper"
        doc.undo_stack.undo()
        assert groups_of(menu.elements) == {}
        doc.undo_stack.redo()
        assert groups_of(menu.elements) == {group: [TITLE, LOGO]}

    def test_the_elements_are_gathered_at_the_topmost_one_in_the_same_undo_step(
        self, doc: ProjectDocument, menu: Menu
    ) -> None:
        steps = doc.undo_stack.count()
        group = group_elements(doc, menu.id, [BANDEAU, LOGO, SCENES])
        assert order(menu) == [TITLE, PLAY, BANDEAU, LOGO, SCENES, EXTRAS]
        assert groups_of(menu.elements) == {group: [BANDEAU, LOGO, SCENES]}
        assert doc.undo_stack.count() == steps + 1
        doc.undo_stack.undo()
        assert order(menu) == EVERYTHING
        assert groups_of(menu.elements) == {}
        doc.undo_stack.redo()
        assert order(menu) == [TITLE, PLAY, BANDEAU, LOGO, SCENES, EXTRAS]

    def test_nothing_is_reordered_when_the_elements_are_already_together(
        self, doc: ProjectDocument, menu: Menu
    ) -> None:
        group_elements(doc, menu.id, [PLAY, SCENES, EXTRAS])
        assert order(menu) == EVERYTHING

    def test_a_group_and_a_loose_element_make_one_new_group(
        self, doc: ProjectDocument, menu: Menu
    ) -> None:
        for button in menu.elements[3:]:
            button.group_id = GROUP
        steps = doc.undo_stack.count()
        group = group_elements(doc, menu.id, [PLAY, TITLE])  # one member stands for the group
        assert group is not None and group != GROUP
        assert groups_of(menu.elements) == {group: [TITLE, *BUTTONS]}
        assert doc.undo_stack.count() == steps + 1
        doc.undo_stack.undo()
        assert groups_of(menu.elements) == {GROUP: list(BUTTONS)}

    def test_two_groups_make_one(self, doc: ProjectDocument, menu: Menu) -> None:
        group_elements(doc, menu.id, [BANDEAU, TITLE])
        group_elements(doc, menu.id, [PLAY, SCENES])
        group = group_elements(doc, menu.id, [BANDEAU, PLAY])
        assert group is not None
        assert list(groups_of(menu.elements)) == [group]
        assert sorted(groups_of(menu.elements)[group]) == sorted([BANDEAU, TITLE, PLAY, SCENES])

    @pytest.mark.parametrize("wanted", [[], [PLAY], [PLAY, "unknown"], ["unknown", "other"]])
    def test_fewer_than_two_elements_is_nothing_to_group(
        self, doc: ProjectDocument, menu: Menu, wanted: list[str]
    ) -> None:
        steps = doc.undo_stack.count()
        assert group_elements(doc, menu.id, wanted) is None
        assert doc.undo_stack.count() == steps
        assert groups_of(menu.elements) == {}

    def test_an_existing_group_is_not_grouped_again(self, doc: ProjectDocument, menu: Menu) -> None:
        group_elements(doc, menu.id, [PLAY, SCENES])
        steps = doc.undo_stack.count()
        assert group_elements(doc, menu.id, [PLAY]) is None
        assert group_elements(doc, menu.id, [PLAY, SCENES]) is None
        assert doc.undo_stack.count() == steps

    def test_a_lone_group_id_is_replaced_by_the_new_group(
        self, doc: ProjectDocument, menu: Menu
    ) -> None:
        menu.elements[3].group_id = "left-over"  # the other members were deleted
        group = group_elements(doc, menu.id, [PLAY, SCENES])
        assert group is not None and group != "left-over"
        assert groups_of(menu.elements) == {group: [PLAY, SCENES]}

    def test_locked_and_hidden_elements_are_grouped_too(
        self, doc: ProjectDocument, menu: Menu
    ) -> None:
        menu.elements[3].locked = True
        menu.elements[4].visible = False
        group = group_elements(doc, menu.id, [PLAY, SCENES, EXTRAS])
        assert groups_of(menu.elements) == {group: list(BUTTONS)}

    def test_each_call_makes_a_new_identifier(self, doc: ProjectDocument, menu: Menu) -> None:
        first = group_elements(doc, menu.id, [BANDEAU, TITLE])
        second = group_elements(doc, menu.id, [PLAY, SCENES])
        assert first and second and first != second

    def test_the_document_is_modified_and_tells_of_each_element(
        self, doc: ProjectDocument, menu: Menu
    ) -> None:
        changed: list[str] = []
        doc.elementChanged.connect(lambda _menu, element_id: changed.append(element_id))
        assert not doc.is_modified
        group_elements(doc, menu.id, [TITLE, LOGO])
        assert doc.is_modified
        assert changed == [TITLE, LOGO]


class TestUngroupElements:
    @pytest.fixture(autouse=True)
    def grouped(self, grouped_project: Project) -> None:
        """The three buttons in ``GROUP``."""

    def test_dissolves_the_group_in_one_undo_step(self, doc: ProjectDocument, menu: Menu) -> None:
        steps = doc.undo_stack.count()
        assert ungroup_elements(doc, menu.id, [SCENES]) == 3  # one member stands for the group
        assert groups_of(menu.elements) == {}
        assert all(element.group_id is None for element in menu.elements)
        assert doc.undo_stack.count() == steps + 1
        assert doc.undo_stack.undoText() == "Dissocier"
        doc.undo_stack.undo()
        assert groups_of(menu.elements) == {GROUP: list(BUTTONS)}
        doc.undo_stack.redo()
        assert groups_of(menu.elements) == {}

    def test_hidden_and_locked_members_leave_too(self, doc: ProjectDocument, menu: Menu) -> None:
        menu.elements[4].locked = True
        menu.elements[5].visible = False
        assert ungroup_elements(doc, menu.id, [PLAY]) == 3
        assert group_ids(menu) == dict.fromkeys(EVERYTHING)

    def test_only_the_groups_of_the_elements_are_dissolved(
        self, doc: ProjectDocument, menu: Menu
    ) -> None:
        group_elements(doc, menu.id, [BANDEAU, TITLE])
        assert ungroup_elements(doc, menu.id, [TITLE, LOGO]) == 2
        assert groups_of(menu.elements) == {GROUP: list(BUTTONS)}

    def test_two_groups_at_once(self, doc: ProjectDocument, menu: Menu) -> None:
        group_elements(doc, menu.id, [BANDEAU, TITLE])
        steps = doc.undo_stack.count()
        assert ungroup_elements(doc, menu.id, [BANDEAU, PLAY]) == 5
        assert groups_of(menu.elements) == {}
        assert doc.undo_stack.count() == steps + 1

    def test_the_elements_keep_their_order_and_their_place(
        self, doc: ProjectDocument, menu: Menu
    ) -> None:
        rects = {element.id: element.rect for element in menu.elements}
        ungroup_elements(doc, menu.id, [PLAY])
        assert order(menu) == EVERYTHING
        assert {element.id: element.rect for element in menu.elements} == rects

    def test_elements_that_are_in_no_group_change_nothing(
        self, doc: ProjectDocument, menu: Menu
    ) -> None:
        steps = doc.undo_stack.count()
        assert ungroup_elements(doc, menu.id, [TITLE, LOGO, "unknown"]) == 0
        assert ungroup_elements(doc, menu.id, []) == 0
        assert doc.undo_stack.count() == steps
        assert groups_of(menu.elements) == {GROUP: list(BUTTONS)}

    def test_a_lone_group_id_is_cleared(self, doc: ProjectDocument, menu: Menu) -> None:
        menu.elements[0].group_id = "left-over"
        assert ungroup_elements(doc, menu.id, [BANDEAU]) == 1
        assert menu.elements[0].group_id is None
        assert groups_of(menu.elements) == {GROUP: list(BUTTONS)}


class TestWhatCanBeDone:
    @pytest.mark.parametrize(
        ("wanted", "grouped", "group", "ungroup"),
        [
            ([], False, False, False),
            ([TITLE], False, False, False),
            ([TITLE, LOGO], False, True, False),
            ([TITLE, "unknown"], False, False, False),
            ([PLAY], True, False, True),  # a group is selected as a whole
            ([PLAY, SCENES, EXTRAS], True, False, True),
            ([PLAY, TITLE], True, True, True),  # a group and one more
            ([TITLE, LOGO], True, True, False),
            ([TITLE], True, False, False),
        ],
    )
    def test_the_truth_table(
        self,
        doc: ProjectDocument,
        menu: Menu,
        wanted: list[str],
        grouped: bool,
        group: bool,
        ungroup: bool,
    ) -> None:
        if grouped:
            for button in menu.elements[3:]:
                button.group_id = GROUP
        assert can_group(menu, wanted) is group
        assert can_ungroup(menu, wanted) is ungroup

    def test_a_lone_group_id_can_be_ungrouped_but_not_grouped_alone(self, menu: Menu) -> None:
        menu.elements[3].group_id = "left-over"
        assert can_ungroup(menu, [PLAY])
        assert not can_group(menu, [PLAY])
        assert can_group(menu, [PLAY, SCENES])

    def test_what_can_be_done_is_what_is_done(self, doc: ProjectDocument, menu: Menu) -> None:
        for wanted in ([TITLE], [TITLE, LOGO], [PLAY, SCENES], [TITLE, "unknown"]):
            steps = doc.undo_stack.count()
            expected = can_group(menu, wanted)
            assert (group_elements(doc, menu.id, wanted) is not None) is expected
            assert (doc.undo_stack.count() > steps) is expected
        for wanted in ([EXTRAS], [BANDEAU], [TITLE, LOGO]):
            steps = doc.undo_stack.count()
            expected = can_ungroup(menu, wanted)
            assert (ungroup_elements(doc, menu.id, wanted) > 0) is expected
            assert (doc.undo_stack.count() > steps) is expected


@pytest.mark.usefixtures("grouped_project")
class TestCopies:
    def test_duplicating_a_group_makes_a_new_group(self, doc: ProjectDocument, menu: Menu) -> None:
        copies = ops.duplicate_elements(doc, menu.id, [PLAY, SCENES, EXTRAS])
        groups = groups_of(menu.elements)
        assert set(groups) >= {GROUP}
        assert groups[GROUP] == list(BUTTONS)
        (other,) = set(groups) - {GROUP}
        assert groups[other] == copies
        doc.undo_stack.undo()
        assert groups_of(menu.elements) == {GROUP: list(BUTTONS)}

    def test_each_duplication_makes_its_own_group(self, doc: ProjectDocument, menu: Menu) -> None:
        first = ops.duplicate_elements(doc, menu.id, list(BUTTONS))
        second = ops.duplicate_elements(doc, menu.id, list(BUTTONS))
        groups = groups_of(menu.elements)
        assert len(groups) == 3
        assert sorted(sorted(members) for members in groups.values()) == sorted(
            [sorted(BUTTONS), sorted(first), sorted(second)]
        )

    def test_duplicating_a_member_alone_makes_an_ungrouped_copy(
        self, doc: ProjectDocument, menu: Menu
    ) -> None:
        (copy,) = ops.duplicate_elements(doc, menu.id, [SCENES])
        assert menu.elements[-1].id == copy
        assert menu.elements[-1].group_id is None
        assert groups_of(menu.elements) == {GROUP: list(BUTTONS)}

    def test_duplicating_two_members_makes_a_group_of_two(
        self, doc: ProjectDocument, menu: Menu
    ) -> None:
        copies = ops.duplicate_elements(doc, menu.id, [PLAY, EXTRAS])
        groups = groups_of(menu.elements)
        assert groups[GROUP] == list(BUTTONS)
        (other,) = set(groups) - {GROUP}
        assert groups[other] == copies

    def test_the_copies_of_two_groups_stay_two_groups(
        self, doc: ProjectDocument, menu: Menu
    ) -> None:
        group_elements(doc, menu.id, [BANDEAU, TITLE])
        copies = ops.duplicate_elements(doc, menu.id, [BANDEAU, TITLE, *BUTTONS])
        groups = groups_of(menu.elements)
        assert len(groups) == 4
        new = [members for members in groups.values() if set(members) <= set(copies)]
        assert sorted(len(members) for members in new) == [2, 3]

    def test_the_copies_keep_what_the_group_does_not_touch(
        self, doc: ProjectDocument, menu: Menu
    ) -> None:
        copies = ops.duplicate_elements(doc, menu.id, list(BUTTONS))
        new = [element for element in menu.elements if element.id in copies]
        originals = [element for element in menu.elements if element.id in BUTTONS]
        assert [element.rect for element in new] == [
            element.rect.moved(24, 24) for element in originals
        ]

    def test_a_paste_makes_a_new_group_too(self, doc: ProjectDocument, menu: Menu) -> None:
        elements = [element for element in menu.elements if element.id in BUTTONS]
        pasted = ops.paste_elements(doc, menu.id, elements)
        pasted_again = ops.paste_elements(doc, menu.id, elements)
        groups = groups_of(menu.elements)
        assert groups[GROUP] == list(BUTTONS)
        assert sorted(sorted(members) for members in groups.values()) == sorted(
            [sorted(BUTTONS), sorted(pasted), sorted(pasted_again)]
        )
        assert all(element.group_id == GROUP for element in elements)  # the sources are untouched

    def test_a_paste_into_another_menu_makes_a_new_group(
        self, doc: ProjectDocument, menu: Menu
    ) -> None:
        other = doc.project.menus[1]
        elements = [element for element in menu.elements if element.id in BUTTONS]
        pasted = ops.paste_elements(doc, other.id, elements)
        (group,) = groups_of(other.elements)
        assert group != GROUP
        assert groups_of(other.elements)[group] == pasted

    def test_a_round_trip_through_the_clipboard_makes_a_new_group(
        self, qapp: QApplication, doc: ProjectDocument, menu: Menu
    ) -> None:
        elements = [element for element in menu.elements if element.id in BUTTONS]
        decoded = clipboard.decode_elements(clipboard.encode_elements(elements))
        assert [element.group_id for element in decoded] == [GROUP] * 3  # the file keeps it
        pasted = ops.paste_elements(doc, doc.project.menus[1].id, decoded)
        (group,) = groups_of(doc.project.menus[1].elements)
        assert group != GROUP
        assert groups_of(doc.project.menus[1].elements)[group] == pasted

    def test_pasting_a_single_grouped_element_leaves_it_ungrouped(
        self, doc: ProjectDocument, menu: Menu
    ) -> None:
        element = menu.elements[4]
        (pasted,) = ops.paste_elements(doc, doc.project.menus[1].id, [element])
        assert doc.require_element(doc.project.menus[1].id, pasted).group_id is None

    def test_a_copy_of_a_group_keeps_its_buttons_linked(
        self, doc: ProjectDocument, menu: Menu
    ) -> None:
        copies = ops.duplicate_elements(doc, menu.id, list(BUTTONS))
        first, second, third = (doc.require_element(menu.id, copy) for copy in copies)
        assert first.navigation.down == second.id  # type: ignore[attr-defined]
        assert third.navigation.up == second.id  # type: ignore[attr-defined]


@pytest.mark.usefixtures("grouped_project")
class TestStacking:
    def test_a_member_moves_the_whole_group(self, doc: ProjectDocument, menu: Menu) -> None:
        assert ops.reorder_elements(doc, menu.id, [SCENES], "back")
        assert order(menu) == [PLAY, SCENES, EXTRAS, BANDEAU, TITLE, LOGO]
        assert doc.undo_stack.undoText() == "Arrière-plan"

    def test_front_keeps_the_group_together_over_the_others(
        self, doc: ProjectDocument, menu: Menu
    ) -> None:
        group_elements(doc, menu.id, [BANDEAU, LOGO])  # gathered above "logo"
        assert order(menu) == [TITLE, BANDEAU, LOGO, *BUTTONS]
        assert ops.reorder_elements(doc, menu.id, [BANDEAU], "front")
        assert order(menu) == [TITLE, *BUTTONS, BANDEAU, LOGO]

    def test_one_step_passes_one_unit(self, doc: ProjectDocument, menu: Menu) -> None:
        assert ops.reorder_elements(doc, menu.id, [PLAY], "backward")
        assert order(menu) == [BANDEAU, TITLE, PLAY, SCENES, EXTRAS, LOGO]
        assert ops.reorder_elements(doc, menu.id, [LOGO], "backward")
        assert order(menu) == [BANDEAU, TITLE, LOGO, PLAY, SCENES, EXTRAS]
        assert not ops.reorder_elements(doc, menu.id, [PLAY], "forward")  # already in front
        assert ops.reorder_elements(doc, menu.id, [EXTRAS], "forward") is False

    def test_a_group_between_two_elements_passes_one_of_them(
        self, doc: ProjectDocument, menu: Menu
    ) -> None:
        ops.reorder_elements(doc, menu.id, [LOGO], "front")
        assert order(menu) == [BANDEAU, TITLE, *BUTTONS, LOGO]
        assert ops.reorder_elements(doc, menu.id, [SCENES], "forward")
        assert order(menu) == [BANDEAU, TITLE, LOGO, *BUTTONS]
        assert ops.reorder_elements(doc, menu.id, [PLAY], "backward")
        assert order(menu) == [BANDEAU, TITLE, *BUTTONS, LOGO]

    def test_the_group_stays_contiguous_whatever_the_mode(
        self, doc: ProjectDocument, menu: Menu
    ) -> None:
        for mode in ("back", "forward", "front", "backward", "backward", "back", "forward"):
            ops.reorder_elements(doc, menu.id, [SCENES], mode)  # type: ignore[arg-type]
            ids = order(menu)
            places = sorted(ids.index(button) for button in BUTTONS)
            assert places == list(range(places[0], places[0] + 3)), (mode, ids)
            assert [ids[place] for place in places] == list(BUTTONS)

    def test_one_undo_step_brings_the_group_back(self, doc: ProjectDocument, menu: Menu) -> None:
        steps = doc.undo_stack.count()
        ops.reorder_elements(doc, menu.id, [EXTRAS], "back")
        assert doc.undo_stack.count() == steps + 1
        doc.undo_stack.undo()
        assert order(menu) == EVERYTHING

    def test_a_group_and_an_element_selected_together(
        self, doc: ProjectDocument, menu: Menu
    ) -> None:
        assert ops.reorder_elements(doc, menu.id, [PLAY, BANDEAU], "front")
        assert order(menu) == [TITLE, LOGO, BANDEAU, *BUTTONS]

    def test_an_ungrouped_menu_behaves_as_before(self, doc: ProjectDocument, menu: Menu) -> None:
        ungroup_elements(doc, menu.id, [PLAY])
        assert ops.reorder_elements(doc, menu.id, [PLAY], "front")
        assert order(menu) == [BANDEAU, TITLE, LOGO, SCENES, EXTRAS, PLAY]


@pytest.mark.usefixtures("grouped_project")
class TestNudge:
    def test_nudging_a_member_moves_its_hidden_group_mates(
        self, doc: ProjectDocument, menu: Menu
    ) -> None:
        ghost = ShapeElement(id="ghost", rect=Rect(800, 400, 100, 100), visible=False)
        ghost.group_id = GROUP
        menu.elements.append(ghost)
        before = [element.rect for element in menu.elements if element.id in BUTTONS]
        steps = doc.undo_stack.count()
        ops.nudge_elements(doc, menu.id, [PLAY, SCENES, EXTRAS], 10, 0)
        assert [element.rect for element in menu.elements if element.id in BUTTONS] == [
            rect.moved(10, 0) for rect in before
        ]
        assert ghost.rect == Rect(810, 400, 100, 100)
        assert doc.undo_stack.count() == steps + 1

    @pytest.mark.parametrize(
        ("rotation", "stopped"),
        [
            (90, Rect(1720, 500, 300, 100)),
            (270, Rect(1720, 500, 300, 100)),
            (0, Rect(1620, 500, 300, 100)),
            (30, Rect(1620, 500, 300, 100)),
            (180, Rect(1620, 500, 300, 100)),
        ],
    )
    def test_a_hidden_mate_that_is_turned_stops_at_the_edge_where_it_would_be_seen(
        self, doc: ProjectDocument, menu: Menu, rotation: int, stopped: Rect
    ) -> None:
        """A hidden arrow made lying, 300 × 100: turned a quarter turn it stands, 100 pixels
        wide in the middle of its box, and goes on until what stands touches the edge; turned
        otherwise, it stops when its box does.
        """
        lying = Rect(1500, 500, 300, 100)
        ghost = ShapeElement(
            id="ghost", shape=ShapeKind.ARROW, rect=lying, rotation=rotation, visible=False
        )
        ghost.group_id = GROUP
        menu.elements.append(ghost)
        ops.nudge_elements(doc, menu.id, list(BUTTONS), 500, 0)
        assert [e.rect.x for e in menu.elements if e.id in BUTTONS] == [660, 660, 660]
        assert ghost.rect == stopped and ghost.extent.right == menu.bounds.right
        doc.undo_stack.undo()
        assert ghost.rect == lying
        doc.undo_stack.redo()
        assert ghost.rect == stopped


def layout(menu: Menu, ids: list[str]) -> list[tuple[int, int]]:
    """Where each of ``ids`` is from the first of them: what a block keeps when it moves."""
    rects = [next(e.rect for e in menu.elements if e.id == each) for each in ids]
    return [(rect.x - rects[0].x, rect.y - rects[0].y) for rect in rects]


class TestABlockStopsAtTheEdgeAsABlock:
    """Arrow keys, Duplicate and Paste kept each element inside the frame on its own: against
    an edge the first ones stopped, the others went on, and the block lost its layout for good
    (the keys the other way did not bring it back). The mouse always moved the block whole."""

    IDS = ["left", "middle", "right"]

    @pytest.fixture
    def row(self, doc: ProjectDocument, menu: Menu) -> list[str]:
        """Three shapes in a row, 60 pixels from the left edge."""
        for name, x in zip(self.IDS, (60, 400, 760), strict=True):
            menu.elements.append(ShapeElement(id=name, rect=Rect(x, 200, 300, 80)))
        return list(self.IDS)

    def test_the_arrow_keys_stop_the_whole_block_at_the_edge(
        self, doc: ProjectDocument, menu: Menu, row: list[str]
    ) -> None:
        before = layout(menu, row)
        for _ in range(10):  # ten pixels each: the edge is reached at the sixth
            ops.nudge_elements(doc, menu.id, row, -10, 0)
        assert layout(menu, row) == before
        assert next(e.rect.x for e in menu.elements if e.id == "left") == 0
        assert ops.nudge_elements(doc, menu.id, row, -10, 0) == 0  # against the edge: no step
        for _ in range(6):
            ops.nudge_elements(doc, menu.id, row, 10, 0)
        assert [next(e.rect.x for e in menu.elements if e.id == each) for each in row] == [
            60,
            400,
            760,
        ]

    def test_a_move_larger_than_the_room_left_moves_all_by_the_room_left(
        self, doc: ProjectDocument, menu: Menu, row: list[str]
    ) -> None:
        ops.nudge_elements(doc, menu.id, row, 5000, 5000)
        rects = [next(e.rect for e in menu.elements if e.id == each) for each in row]
        assert [(rect.x, rect.y) for rect in rects] == [
            (menu.bounds.width - 1000, menu.bounds.height - 80),
            (menu.bounds.width - 660, menu.bounds.height - 80),
            (menu.bounds.width - 300, menu.bounds.height - 80),
        ]

    def test_a_duplicate_against_the_edge_keeps_the_layout(
        self, doc: ProjectDocument, menu: Menu
    ) -> None:
        """A band as wide as the menu and its caption: the copy of the band cannot go right,
        so the copy of the caption does not either."""
        menu.elements.append(ShapeElement(id="band", rect=Rect(0, 900, menu.bounds.width, 120)))
        menu.elements.append(ShapeElement(id="caption", rect=Rect(100, 920, 600, 80)))
        copies = ops.duplicate_elements(doc, menu.id, ["band", "caption"])
        assert layout(menu, copies) == layout(menu, ["band", "caption"]) == [(0, 0), (100, 20)]
        assert all(menu.bounds.contains(e.rect) for e in menu.elements if e.id in copies)

    def test_a_paste_against_the_edge_keeps_the_layout(
        self, doc: ProjectDocument, menu: Menu
    ) -> None:
        band = ShapeElement(id="band", rect=Rect(0, 900, menu.bounds.width, 120))
        caption = ShapeElement(id="caption", rect=Rect(100, 920, 600, 80))
        menu.elements += [band, caption]
        pasted = ops.paste_elements(doc, menu.id, [band, caption])
        assert layout(menu, pasted) == [(0, 0), (100, 20)]
        again = ops.paste_elements(doc, menu.id, [band, caption])
        assert layout(menu, again) == [(0, 0), (100, 20)]
        assert all(menu.bounds.contains(e.rect) for e in menu.elements if e.id in again)

    @pytest.mark.parametrize(
        ("rotation", "arrow_stops", "caption_stops"),
        [
            (90, Rect(-100, 100, 300, 100), Rect(200, 120, 300, 80)),
            (270, Rect(-100, 100, 300, 100), Rect(200, 120, 300, 80)),
            (0, Rect(0, 0, 300, 100), Rect(300, 20, 300, 80)),
            (30, Rect(0, 0, 300, 100), Rect(300, 20, 300, 80)),
            (180, Rect(0, 0, 300, 100), Rect(300, 20, 300, 80)),
        ],
    )
    def test_a_block_with_a_turned_shape_stops_where_the_shape_is_seen(
        self,
        doc: ProjectDocument,
        menu: Menu,
        rotation: int,
        arrow_stops: Rect,
        caption_stops: Rect,
    ) -> None:
        """An arrow made lying, 300 × 100, and its caption on its right. Turned a quarter turn,
        the arrow stands from 200 to 300 across and from 400 to 700 down: it is what the left and
        the top edges stop, its box already across the first and still far from the second.
        Turned otherwise, its box is what they stop.
        """
        arrow = ShapeElement(
            id="arrow", shape=ShapeKind.ARROW, rect=Rect(100, 500, 300, 100), rotation=rotation
        )
        caption = ShapeElement(id="caption", rect=Rect(400, 520, 300, 80))
        menu.elements += [arrow, caption]
        ids, steps = ["arrow", "caption"], doc.undo_stack.count()
        for _ in range(25):  # ten pixels each: no edge is further than 200
            ops.nudge_elements(doc, menu.id, ids, -10, 0)
        assert ops.nudge_elements(doc, menu.id, ids, -10, 0) == 0  # against the edge: no step
        ops.nudge_elements(doc, menu.id, ids, 0, -5000)
        assert (arrow.rect, caption.rect) == (arrow_stops, caption_stops)
        assert (arrow.extent.x, arrow.extent.y) == (0, 0)
        assert layout(menu, ids) == [(0, 0), (300, 20)]
        doc.undo_stack.setIndex(steps)
        assert (arrow.rect, caption.rect) == (Rect(100, 500, 300, 100), Rect(400, 520, 300, 80))
        doc.undo_stack.setIndex(doc.undo_stack.count())
        assert (arrow.rect, caption.rect) == (arrow_stops, caption_stops)

    @pytest.mark.parametrize("rotation", [90, 270])
    def test_the_copies_of_a_block_stop_where_its_turned_shape_is_seen(
        self, doc: ProjectDocument, menu: Menu, rotation: int
    ) -> None:
        """The arrow stands against the right edge, its box across it, and its caption is on its
        left: their copies cannot go right, and go down together.
        """
        arrow = ShapeElement(
            id="arrow", shape=ShapeKind.ARROW, rect=Rect(1720, 500, 300, 100), rotation=rotation
        )
        caption = ShapeElement(id="caption", rect=Rect(1400, 520, 300, 80))
        menu.elements += [arrow, caption]
        assert arrow.extent == Rect(1820, 400, 100, 300)
        copies = ops.duplicate_elements(doc, menu.id, ["arrow", "caption"])
        assert [doc.require_element(menu.id, copy).rect for copy in copies] == [
            Rect(1720, 524, 300, 100),
            Rect(1400, 544, 300, 80),
        ]
        pasted = ops.paste_elements(doc, menu.id, [arrow, caption])  # two steps: one is taken
        assert [doc.require_element(menu.id, copy).rect for copy in pasted] == [
            Rect(1720, 548, 300, 100),
            Rect(1400, 568, 300, 80),
        ]

    @pytest.mark.parametrize("rotation", [90, 270])
    def test_in_a_block_wider_than_the_frame_a_turned_shape_comes_back_by_what_is_seen(
        self, doc: ProjectDocument, menu: Menu, rotation: int
    ) -> None:
        """A band as wide as the menu and an arrow that stands across the right edge, 80 pixels
        beyond it: the block cannot be put inside as one, the arrow is on its own, and it is what
        stands that comes back against the edge.
        """
        band = ShapeElement(id="band", rect=Rect(0, 900, menu.bounds.width, 120))
        arrow = ShapeElement(
            id="arrow", shape=ShapeKind.ARROW, rect=Rect(1800, 500, 300, 100), rotation=rotation
        )
        menu.elements += [band, arrow]
        assert arrow.extent == Rect(1900, 400, 100, 300)
        ops.nudge_elements(doc, menu.id, ["band", "arrow"], 0, 10)
        assert band.rect == Rect(0, 910, menu.bounds.width, 120)
        assert (arrow.rect, arrow.extent) == (Rect(1720, 510, 300, 100), Rect(1820, 410, 100, 300))
