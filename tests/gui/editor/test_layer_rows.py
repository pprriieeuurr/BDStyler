"""What the layers panel lists and where a drop lands, without a widget (``gui.layer_rows``).

Rows: the elements of a menu, the foreground first, a group over its members. Drops: the new
stacking order, or ``None`` when the drop is refused.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from bdstyler.gui.layer_rows import (
    LayerRow,
    RowRef,
    Toggle,
    drop_order,
    element_label,
    kind_name,
    layer_rows,
    signature,
)
from bdstyler.models import (
    Button,
    ElementKind,
    ImageElement,
    Menu,
    Project,
    Rect,
    ShapeElement,
    ShapeKind,
    TextElement,
)

from .conftest import BUTTONS, GROUP


def order(menu: Menu) -> list[str]:
    return [element.id for element in menu.elements]


def ref(element_id: str) -> RowRef:
    return RowRef(element_id)


GROUP_ROW = RowRef(GROUP, True)


def groups(project: Project, **members: list[str]) -> Menu:
    """The main menu with these groups: ``groups(project, a=["bandeau", "logo"])``."""
    menu = project.menus[0]
    for element in menu.elements:
        for group, ids in members.items():
            if element.id in ids:
                element.group_id = group
    return menu


# --------------------------------------------------------------------------- #
# Toggle
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize(
    ("values", "state"),
    [
        ([True], Toggle.ON),
        ([False], Toggle.OFF),
        ([True, True, True], Toggle.ON),
        ([False, False], Toggle.OFF),
        ([True, False], Toggle.MIXED),
        ([False, True, False], Toggle.MIXED),
    ],
)
def test_a_toggle_of_several_values(values: list[bool], state: Toggle) -> None:
    assert Toggle.of(values) is state


# --------------------------------------------------------------------------- #
# Rows
# --------------------------------------------------------------------------- #
def test_rows_are_the_elements_from_the_foreground_to_the_background(
    named_project: Project,
) -> None:
    rows = layer_rows(named_project.menus[0])

    assert [row.ref for row in rows] == [
        ref(name) for name in ("btn-extras", "btn-scenes", "btn-play", "logo", "titre", "bandeau")
    ]
    assert [row.kind for row in rows] == [
        ElementKind.BUTTON,
        ElementKind.BUTTON,
        ElementKind.BUTTON,
        ElementKind.IMAGE,
        ElementKind.TEXT,
        ElementKind.SHAPE,
    ]
    assert all(row.children == () and row.group is None for row in rows)


def test_an_empty_menu_has_no_row() -> None:
    assert layer_rows(Menu(name="Vide")) == []


def test_a_row_says_whether_its_element_is_shown_and_locked(named_project: Project) -> None:
    menu = named_project.menus[0]
    menu.get_element("logo").visible = False
    menu.get_element("titre").locked = True

    rows = {row.ref.id: row for row in layer_rows(menu)}

    assert (rows["logo"].shown, rows["logo"].locked) == (Toggle.OFF, Toggle.OFF)
    assert (rows["titre"].shown, rows["titre"].locked) == (Toggle.ON, Toggle.ON)
    assert (rows["bandeau"].shown, rows["bandeau"].locked) == (Toggle.ON, Toggle.OFF)


def test_a_group_is_one_row_over_its_members_at_the_place_of_the_topmost(
    grouped_project: Project,
) -> None:
    rows = layer_rows(grouped_project.menus[0])

    assert [row.ref for row in rows] == [GROUP_ROW, ref("logo"), ref("titre"), ref("bandeau")]
    group = rows[0]
    assert group.kind is None
    assert [child.ref.id for child in group.children] == ["btn-extras", "btn-scenes", "btn-play"]
    assert all(child.group == GROUP for child in group.children)
    assert group.label.endswith("(3)")


def test_a_group_whose_members_are_not_together_is_at_its_topmost_member(
    named_project: Project,
) -> None:
    menu = groups(named_project, g=["bandeau", "logo"])  # "titre" is between them

    rows = layer_rows(menu)

    assert [row.ref.id for row in rows] == ["btn-extras", "btn-scenes", "btn-play", "g", "titre"]
    assert [child.ref.id for child in rows[3].children] == ["logo", "bandeau"]


def test_a_single_element_of_a_group_id_is_not_a_group(named_project: Project) -> None:
    menu = groups(named_project, alone=["logo"])

    assert all(not row.ref.group for row in layer_rows(menu))


def test_two_groups_are_two_rows(named_project: Project) -> None:
    menu = groups(named_project, one=["btn-play", "btn-scenes"], two=["bandeau", "titre"])

    rows = layer_rows(menu)

    assert [row.ref for row in rows] == [
        ref("btn-extras"),
        RowRef("one", True),
        ref("logo"),
        RowRef("two", True),
    ]


def test_a_group_toggle_is_on_off_or_mixed(grouped_project: Project) -> None:
    menu = grouped_project.menus[0]

    assert (layer_rows(menu)[0].shown, layer_rows(menu)[0].locked) == (Toggle.ON, Toggle.OFF)

    menu.get_element("btn-scenes").visible = False
    menu.get_element("btn-play").locked = True
    group = layer_rows(menu)[0]
    assert (group.shown, group.locked) == (Toggle.MIXED, Toggle.MIXED)

    for button in BUTTONS:
        menu.get_element(button).visible = False
        menu.get_element(button).locked = True
    group = layer_rows(menu)[0]
    assert (group.shown, group.locked) == (Toggle.OFF, Toggle.ON)


def test_the_signature_ignores_what_the_rows_say(grouped_project: Project) -> None:
    menu = grouped_project.menus[0]
    before = signature(layer_rows(menu))

    menu.get_element("logo").name = "Autre nom"
    menu.get_element("logo").visible = False
    menu.get_element("btn-play").locked = True
    assert signature(layer_rows(menu)) == before

    menu.elements.reverse()
    assert signature(layer_rows(menu)) != before


def test_the_signature_sees_a_member_that_changes_group(grouped_project: Project) -> None:
    menu = grouped_project.menus[0]
    before = signature(layer_rows(menu))

    menu.get_element("logo").group_id = GROUP

    assert signature(layer_rows(menu)) != before


# --------------------------------------------------------------------------- #
# Names
# --------------------------------------------------------------------------- #
def test_an_element_is_called_by_its_name(named_project: Project) -> None:
    menu = named_project.menus[0]
    menu.get_element("btn-play").name = "Jouer"

    assert element_label(menu.get_element("btn-play")) == "Jouer"
    assert element_label(menu.get_element("bandeau")) == "bandeau"


def test_without_a_name_a_button_is_called_by_its_label(named_project: Project) -> None:
    assert element_label(named_project.menus[0].get_element("btn-play")) == "Lire le film"


def test_without_a_name_a_text_is_called_by_its_first_line_that_says_something() -> None:
    text = TextElement(rect=Rect(0, 0, 10, 10), text="\n  \nSecond\nThird")

    assert element_label(text) == "Second"


def test_without_a_name_an_image_is_called_by_its_file() -> None:
    image = ImageElement(rect=Rect(0, 0, 10, 10), path=Path("dossier/mon logo.png"))

    assert element_label(image) == "mon logo.png"


def test_without_a_name_a_shape_is_called_by_what_it_is() -> None:
    shape = ShapeElement(rect=Rect(0, 0, 10, 10), shape=ShapeKind.ELLIPSE)

    assert element_label(shape) == "Ellipse"


@pytest.mark.parametrize(
    "element",
    [
        Button(rect=Rect(0, 0, 10, 10), label=""),
        Button(rect=Rect(0, 0, 10, 10), label="   "),
        TextElement(rect=Rect(0, 0, 10, 10), text=" \n "),
        ImageElement(rect=Rect(0, 0, 10, 10), path=None),
    ],
)
def test_with_nothing_to_show_an_element_is_called_by_its_kind(
    element: Button | TextElement | ImageElement,
) -> None:
    assert element_label(element) == kind_name(element.KIND)


@pytest.mark.parametrize(
    ("kind", "name"),
    [
        (ElementKind.BUTTON, "Bouton"),
        (ElementKind.TEXT, "Texte"),
        (ElementKind.IMAGE, "Image"),
        (ElementKind.SHAPE, "Forme"),
    ],
)
def test_the_kinds_have_a_name(kind: ElementKind, name: str) -> None:
    assert kind_name(kind) == name


def test_a_very_long_name_is_kept_whole(named_project: Project) -> None:
    long_name = "Un nom très très long " * 5
    named_project.menus[0].get_element("logo").name = long_name

    labels = {row.ref.id: row.label for row in layer_rows(named_project.menus[0])}

    assert labels["logo"] == long_name


def test_a_row_is_a_value() -> None:
    row = LayerRow(ref("a"), ElementKind.TEXT, "A", Toggle.ON, Toggle.OFF)

    assert row == LayerRow(ref("a"), ElementKind.TEXT, "A", Toggle.ON, Toggle.OFF)
    assert hash(ref("a")) == hash(RowRef("a", False))
    assert RowRef("a") != RowRef("a", True)


# --------------------------------------------------------------------------- #
# Drops: loose rows
# --------------------------------------------------------------------------- #
def test_a_row_dropped_above_another_goes_in_front_of_it(named_project: Project) -> None:
    menu = named_project.menus[0]

    new = drop_order(menu, [ref("bandeau")], ref("btn-scenes"), below=False)

    assert new == ["titre", "logo", "btn-play", "btn-scenes", "bandeau", "btn-extras"]


def test_a_row_dropped_below_another_goes_behind_it(named_project: Project) -> None:
    menu = named_project.menus[0]

    new = drop_order(menu, [ref("btn-extras")], ref("titre"), below=True)

    assert new == ["bandeau", "btn-extras", "titre", "logo", "btn-play", "btn-scenes"]


def test_a_row_dropped_above_the_first_goes_to_the_foreground(named_project: Project) -> None:
    new = drop_order(named_project.menus[0], [ref("bandeau")], ref("btn-extras"), below=False)

    assert new == ["titre", "logo", "btn-play", "btn-scenes", "btn-extras", "bandeau"]


def test_a_row_dropped_below_the_last_goes_to_the_background(named_project: Project) -> None:
    new = drop_order(named_project.menus[0], [ref("btn-extras")], ref("bandeau"), below=True)

    assert new == ["btn-extras", "bandeau", "titre", "logo", "btn-play", "btn-scenes"]


def test_a_row_dropped_in_the_empty_space_goes_to_the_background(named_project: Project) -> None:
    new = drop_order(named_project.menus[0], [ref("logo")], None, below=True)

    assert new == ["logo", "bandeau", "titre", "btn-play", "btn-scenes", "btn-extras"]


def test_several_rows_move_together_and_keep_their_order(named_project: Project) -> None:
    menu = named_project.menus[0]

    # Chosen in any order: they land as they were stacked.
    new = drop_order(menu, [ref("bandeau"), ref("titre")], ref("btn-extras"), below=False)

    assert new == ["logo", "btn-play", "btn-scenes", "btn-extras", "bandeau", "titre"]
    again = drop_order(menu, [ref("titre"), ref("bandeau")], ref("btn-extras"), below=False)
    assert again == new


def test_several_rows_dropped_at_the_bottom_keep_their_order(named_project: Project) -> None:
    new = drop_order(named_project.menus[0], [ref("btn-extras"), ref("btn-play")], None, below=True)

    assert new == ["btn-play", "btn-extras", "bandeau", "titre", "logo", "btn-scenes"]


def test_a_drop_that_changes_nothing_gives_the_same_order(named_project: Project) -> None:
    menu = named_project.menus[0]

    # "logo" is already right under "btn-play".
    assert drop_order(menu, [ref("logo")], ref("btn-play"), below=True) == order(menu)
    assert drop_order(menu, [ref("logo")], ref("titre"), below=False) == order(menu)


def test_a_row_dropped_on_itself_or_on_one_that_moves_is_refused(named_project: Project) -> None:
    menu = named_project.menus[0]

    assert drop_order(menu, [ref("logo")], ref("logo"), below=False) is None
    assert drop_order(menu, [ref("logo"), ref("titre")], ref("titre"), below=True) is None


def test_a_drop_without_rows_or_with_unknown_rows_is_refused(named_project: Project) -> None:
    menu = named_project.menus[0]

    assert drop_order(menu, [], ref("logo"), below=False) is None
    assert drop_order(menu, [ref("nothing")], ref("logo"), below=False) is None
    assert drop_order(menu, [ref("logo")], ref("nothing"), below=False) is None


def test_a_drop_never_changes_the_set_of_elements(named_project: Project) -> None:
    menu = named_project.menus[0]
    before = sorted(order(menu))

    for target in [*order(menu), None]:
        for below in (False, True):
            new = drop_order(menu, [ref("titre"), ref("btn-play")], target and ref(target), below)
            if new is not None:
                assert sorted(new) == before
                assert len(new) == len(before)


# --------------------------------------------------------------------------- #
# Drops: groups
# --------------------------------------------------------------------------- #
def test_a_group_moves_as_one(grouped_project: Project) -> None:
    menu = grouped_project.menus[0]

    # Rows: group, logo, titre, bandeau. The group goes under "logo".
    new = drop_order(menu, [GROUP_ROW], ref("logo"), below=True)

    assert new == ["bandeau", "titre", "btn-play", "btn-scenes", "btn-extras", "logo"]


def test_a_group_moves_as_one_whatever_the_rows_chosen_under_it(grouped_project: Project) -> None:
    menu = grouped_project.menus[0]

    new = drop_order(
        menu, [GROUP_ROW, ref("btn-play"), ref("btn-scenes")], ref("bandeau"), below=True
    )

    assert new == ["btn-play", "btn-scenes", "btn-extras", "bandeau", "titre", "logo"]


def test_a_loose_row_dropped_above_a_group_goes_over_all_its_members(
    grouped_project: Project,
) -> None:
    menu = grouped_project.menus[0]

    new = drop_order(menu, [ref("bandeau")], GROUP_ROW, below=False)

    assert new == ["titre", "logo", "btn-play", "btn-scenes", "btn-extras", "bandeau"]


def test_a_loose_row_dropped_below_a_group_goes_under_all_its_members(
    grouped_project: Project,
) -> None:
    menu = grouped_project.menus[0]

    new = drop_order(menu, [ref("titre")], GROUP_ROW, below=True)

    assert new == ["bandeau", "logo", "titre", "btn-play", "btn-scenes", "btn-extras"]


def test_a_loose_row_dropped_under_the_last_member_goes_under_the_group(
    grouped_project: Project,
) -> None:
    menu = grouped_project.menus[0]

    # The row of the last member is "btn-play": below it is the end of the group.
    new = drop_order(menu, [ref("bandeau")], ref("btn-play"), below=True)

    assert new == ["titre", "logo", "bandeau", "btn-play", "btn-scenes", "btn-extras"]


def test_a_loose_row_is_never_dropped_between_the_members_of_a_group(
    grouped_project: Project,
) -> None:
    menu = grouped_project.menus[0]

    assert drop_order(menu, [ref("logo")], ref("btn-scenes"), below=False) is None
    assert drop_order(menu, [ref("logo")], ref("btn-scenes"), below=True) is None
    assert drop_order(menu, [ref("logo")], ref("btn-extras"), below=False) is None
    assert drop_order(menu, [ref("logo")], ref("btn-play"), below=False) is None
    assert drop_order(menu, [GROUP_ROW], ref("btn-scenes"), below=False) is None


def test_a_member_moves_inside_its_group(grouped_project: Project) -> None:
    menu = grouped_project.menus[0]

    new = drop_order(menu, [ref("btn-play")], ref("btn-extras"), below=False)

    assert new == ["bandeau", "titre", "logo", "btn-scenes", "btn-extras", "btn-play"]


def test_a_member_dropped_below_another_goes_behind_it(grouped_project: Project) -> None:
    menu = grouped_project.menus[0]

    new = drop_order(menu, [ref("btn-extras")], ref("btn-scenes"), below=True)

    assert new == ["bandeau", "titre", "logo", "btn-play", "btn-extras", "btn-scenes"]


def test_two_members_move_together_inside_their_group(grouped_project: Project) -> None:
    menu = grouped_project.menus[0]

    moved = [ref("btn-play"), ref("btn-extras")]

    assert drop_order(menu, moved, ref("btn-play"), below=False) is None  # on a row that moves
    # They land above "btn-scenes" in the order they were stacked.
    new = drop_order(menu, moved, ref("btn-scenes"), below=False)
    assert new == ["bandeau", "titre", "logo", "btn-scenes", "btn-play", "btn-extras"]


def test_a_member_is_never_taken_out_of_its_group(grouped_project: Project) -> None:
    menu = grouped_project.menus[0]

    for target in ("logo", "titre", "bandeau"):
        for below in (False, True):
            assert drop_order(menu, [ref("btn-play")], ref(target), below) is None
    assert drop_order(menu, [ref("btn-play")], GROUP_ROW, below=False) is None
    assert drop_order(menu, [ref("btn-play")], GROUP_ROW, below=True) is None
    assert drop_order(menu, [ref("btn-play")], None, below=True) is None


def test_a_member_is_never_dropped_into_another_group(named_project: Project) -> None:
    menu = groups(named_project, one=["btn-play", "btn-scenes"], two=["bandeau", "titre"])

    assert drop_order(menu, [ref("btn-play")], ref("titre"), below=False) is None
    assert drop_order(menu, [ref("bandeau")], ref("btn-scenes"), below=True) is None
    assert drop_order(menu, [ref("btn-play"), ref("titre")], ref("logo"), below=False) is None


def test_rows_of_two_levels_cannot_be_dropped_together(grouped_project: Project) -> None:
    menu = grouped_project.menus[0]

    assert drop_order(menu, [ref("logo"), ref("btn-play")], ref("titre"), below=False) is None
    assert drop_order(menu, [GROUP_ROW, ref("logo")], ref("bandeau"), below=True) is not None
    assert drop_order(menu, [ref("logo"), ref("btn-play")], ref("btn-extras"), below=False) is None


def test_a_drop_gathers_a_group_whose_members_were_apart(named_project: Project) -> None:
    menu = groups(named_project, g=["bandeau", "logo"])  # "titre" is between them

    # Rows: extras, scenes, play, g[logo, bandeau], titre. A drop that moves nothing…
    new = drop_order(menu, [ref("btn-extras")], ref("btn-scenes"), below=False)

    # … still stacks the members of the group together.
    assert new == ["titre", "bandeau", "logo", "btn-play", "btn-scenes", "btn-extras"]


def test_a_group_dropped_on_the_empty_space_goes_to_the_background(
    grouped_project: Project,
) -> None:
    new = drop_order(grouped_project.menus[0], [GROUP_ROW], None, below=True)

    assert new == ["btn-play", "btn-scenes", "btn-extras", "bandeau", "titre", "logo"]


def test_a_group_dropped_on_itself_or_in_itself_is_refused(grouped_project: Project) -> None:
    menu = grouped_project.menus[0]

    assert drop_order(menu, [GROUP_ROW], GROUP_ROW, below=False) is None
    assert drop_order(menu, [GROUP_ROW], ref("btn-extras"), below=False) is None
    assert drop_order(menu, [GROUP_ROW], ref("btn-play"), below=False) is None


def test_the_order_that_a_drop_gives_is_the_one_of_the_rows(grouped_project: Project) -> None:
    """The rows of the panel built from the new order are where the drop said."""
    menu = grouped_project.menus[0]
    new = drop_order(menu, [ref("bandeau")], GROUP_ROW, below=False)
    assert new is not None
    by_id = {element.id: element for element in menu.elements}
    menu.elements[:] = [by_id[element_id] for element_id in new]

    assert [row.ref for row in layer_rows(menu)] == [
        ref("bandeau"),
        GROUP_ROW,
        ref("logo"),
        ref("titre"),
    ]
