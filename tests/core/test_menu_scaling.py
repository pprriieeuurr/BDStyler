"""A menu at another size: 1920 × 1080 to 1280 × 720 and back, with everything it holds."""

from __future__ import annotations

import copy
import dataclasses
from fractions import Fraction
from typing import Any, get_args, get_type_hints

import pytest

from bdstyler.core.menu_scaling import (
    LENGTHS,
    MenuChange,
    apply_menu_changes,
    ratio,
    scale_length,
    scale_rect_by_edges,
    scaled_menu,
    scaling_changes,
)
from bdstyler.core.templates import templates
from bdstyler.models import (
    Button,
    ButtonStyle,
    FontStyle,
    Guide,
    GuideOrientation,
    ImageElement,
    Menu,
    MenuResolution,
    Rect,
    ShapeElement,
    StateStyle,
    TextElement,
)
from bdstyler.models.base import COORDINATE_LIMIT, FONT_SIZE_LIMIT, STROKE_LIMIT

TO_720 = MenuResolution.HD_720
TO_1080 = MenuResolution.HD_1080
TWO_THIRDS = Fraction(2, 3)
THREE_HALVES = Fraction(3, 2)


def sample_menus() -> list[Menu]:
    """Every menu of the catalog of templates, in every variant (1080 coordinates)."""
    found = []
    for template in templates():
        for variant in [None, *(each.key for each in template.variants)]:
            found.extend(template.build(variant).menus)
    return found


def contained(menu: Menu) -> bool:
    return all(menu.bounds.contains(element.rect) for element in menu.elements)


def edges(rect: Rect) -> tuple[int, int, int, int]:
    return rect.x, rect.y, rect.right, rect.bottom


class TestArithmetic:
    def test_the_ratio_is_two_thirds_down_and_three_halves_up(self) -> None:
        assert ratio(TO_1080, TO_720) == TWO_THIRDS
        assert ratio(TO_720, TO_1080) == THREE_HALVES
        assert ratio(TO_720, TO_720) == 1

    def test_the_two_sizes_have_the_same_shape(self) -> None:
        assert Fraction(1280, 1920) == Fraction(720, 1080)

    @pytest.mark.parametrize(
        ("value", "factor", "expected"),
        [
            (0, TWO_THIRDS, 0),
            (1920, TWO_THIRDS, 1280),
            (1080, TWO_THIRDS, 720),
            (54, TWO_THIRDS, 36),
            (1, TWO_THIRDS, 1),  # 0.67
            (4, TWO_THIRDS, 3),  # 2.67
            (5, TWO_THIRDS, 3),  # 3.33
            (3, THREE_HALVES, 5),  # 4.5 rounds up
            (1, THREE_HALVES, 2),  # 1.5 rounds up
            (1280, THREE_HALVES, 1920),
            (-3, THREE_HALVES, -4),  # -4.5 rounds up, toward zero
            (-1, TWO_THIRDS, -1),  # -0.67
            (-3, TWO_THIRDS, -2),
        ],
    )
    def test_a_length_is_rounded_to_the_nearest_pixel_half_up(
        self, value: int, factor: Fraction, expected: int
    ) -> None:
        assert scale_length(value, factor) == expected

    def test_a_half_always_goes_up(self) -> None:
        for value in range(-300, 300):
            doubled = 2 * value * THREE_HALVES.numerator
            got = scale_length(value, THREE_HALVES)
            assert abs(got - value * 1.5) <= 0.5 and got >= value * 1.5 - 0.5
            if doubled % (2 * THREE_HALVES.denominator) == THREE_HALVES.denominator:
                assert got == value * 1.5 + 0.5


class TestRectangles:
    def test_the_whole_plane_stays_the_whole_plane_both_ways(self) -> None:
        assert scale_rect_by_edges(Rect(0, 0, 1920, 1080), TWO_THIRDS) == Rect(0, 0, 1280, 720)
        assert scale_rect_by_edges(Rect(0, 0, 1280, 720), THREE_HALVES) == Rect(0, 0, 1920, 1080)

    def test_values_that_divide_come_back_exactly(self) -> None:
        rect = Rect(300, 120, 600, 90)
        down = scale_rect_by_edges(rect, TWO_THIRDS)
        assert down == Rect(200, 80, 400, 60)
        assert scale_rect_by_edges(down, THREE_HALVES) == rect

    def test_rectangles_that_touch_still_touch(self) -> None:
        """What the edges are for: rounding the width apart from the position would open a gap or
        make an overlap of a pixel between two neighbors.
        """
        for width in range(2, 40):  # a rectangle of one pixel can fall into the pixel of the next
            for left in (0, 1, 2, 7, 100, 999):
                a, b = Rect(left, 0, width, 10), Rect(left + width, 0, 17, 10)
                for factor in (TWO_THIRDS, THREE_HALVES):
                    assert scale_rect_by_edges(a, factor).right == scale_rect_by_edges(b, factor).x

    def test_a_rectangle_is_never_empty(self) -> None:
        for x in range(60):
            for factor in (TWO_THIRDS, THREE_HALVES):
                moved = scale_rect_by_edges(Rect(x, x, 1, 1), factor)
                assert moved.width >= 1 and moved.height >= 1

    @pytest.mark.parametrize(
        ("factor", "old", "new"), [(TWO_THIRDS, 1920, 1280), (THREE_HALVES, 1280, 1920)]
    )
    def test_one_that_was_in_the_plane_is_still_in_it(
        self, factor: Fraction, old: int, new: int
    ) -> None:
        """Every rectangle of the old plane that ends at a pixel of it or within a few of the
        start, so that nothing needs to be held in the new plane: rounding keeps the order of
        the edges, and the edges of the plane go to those of the other one.
        """
        assert scale_length(0, factor) == 0 and scale_length(old, factor) == new
        for x in range(old):
            for end in {x + 1, x + 2, x + 3, old - 1, old}:
                if x < end <= old:
                    moved = scale_rect_by_edges(Rect(x, 0, end - x, 1), factor)
                    assert moved.x >= 0 and moved.right <= new, (x, end)
                    assert moved.width >= 1, (x, end)

    @pytest.mark.parametrize("factor", [TWO_THIRDS, THREE_HALVES])
    def test_rounding_keeps_the_order_of_the_edges(self, factor: Fraction) -> None:
        values = [scale_length(value, factor) for value in range(-3000, 3000)]
        assert values == sorted(values)

    def test_the_last_pixel_stays_a_pixel_at_the_edge_of_the_plane(self) -> None:
        moved = scale_rect_by_edges(Rect(1919, 1079, 1, 1), TWO_THIRDS)
        assert (moved.right, moved.bottom) == (1280, 720)
        assert (moved.width, moved.height) == (1, 1)
        moved = scale_rect_by_edges(Rect(1279, 719, 1, 1), THREE_HALVES)
        assert (moved.right, moved.bottom) == (1920, 1080)
        assert (moved.width, moved.height) == (1, 1)

    def test_a_rectangle_beyond_the_limits_of_the_model_is_held_in_them(self) -> None:
        huge = Rect(COORDINATE_LIMIT - 10, -COORDINATE_LIMIT, COORDINATE_LIMIT, 400)
        moved = scale_rect_by_edges(huge, THREE_HALVES)  # would be 1.5 million
        assert moved.x == COORDINATE_LIMIT and moved.y == -COORDINATE_LIMIT
        assert 1 <= moved.width <= COORDINATE_LIMIT and moved.height >= 1


def a_menu() -> Menu:
    """One of each kind of element, with lengths that no rounding leaves as they are."""
    menu = Menu(name="Essai", resolution=TO_1080)
    menu.elements = [
        TextElement(id="t", rect=Rect(100, 50, 900, 120), font=FontStyle(size=54)),
        ImageElement(id="i", rect=Rect(1500, 60, 300, 120)),
        ShapeElement(
            id="s", rect=Rect(0, 0, 1920, 220), stroke_width=9, corner_radius=30, rotation=90
        ),
        Button(
            id="b",
            rect=Rect(160, 400, 480, 90),
            font=FontStyle(size=40),
            style=ButtonStyle(
                normal=StateStyle(border_width=3),
                selected=StateStyle(border_width=6),
                activated=StateStyle(border_width=12),
                corner_radius=24,
            ),
        ),
    ]
    menu.guides = [
        Guide(GuideOrientation.VERTICAL, 960),
        Guide(GuideOrientation.HORIZONTAL, 540),
        Guide(GuideOrientation.VERTICAL, -30),
    ]
    return menu


def by_field(changes: list[MenuChange]) -> dict[tuple[str, str], Any]:
    return {(change.element_id, change.field): change.value for change in changes}


class TestWhatChanges:
    def test_everything_that_has_a_length_is_scaled_down(self) -> None:
        got = by_field(scaling_changes(a_menu(), TO_720))
        assert got == {
            ("t", "rect"): Rect(67, 33, 600, 80),
            ("t", "font.size"): 36,
            ("i", "rect"): Rect(1000, 40, 200, 80),
            ("s", "rect"): Rect(0, 0, 1280, 147),
            ("s", "stroke_width"): 6,
            ("s", "corner_radius"): 20,
            ("b", "rect"): Rect(107, 267, 320, 60),
            ("b", "font.size"): 27,
            ("b", "style.corner_radius"): 16,
            ("b", "style.normal.border_width"): 2,
            ("b", "style.selected.border_width"): 4,
            ("b", "style.activated.border_width"): 8,
            ("", "guides"): [
                Guide(GuideOrientation.VERTICAL, 640),
                Guide(GuideOrientation.HORIZONTAL, 360),
                Guide(GuideOrientation.VERTICAL, -20),
            ],
            ("", "resolution"): TO_720,
        }

    def test_and_up(self) -> None:
        menu = scaled_menu(a_menu(), TO_720)
        got = by_field(scaling_changes(menu, TO_1080))
        assert got[("t", "font.size")] == 54
        assert got[("b", "style.selected.border_width")] == 6
        assert got[("", "resolution")] == TO_1080

    def test_what_has_no_length_is_not_in_the_changes(self) -> None:
        fields = {change.field for change in scaling_changes(a_menu(), TO_720)}
        assert not {"rotation", "color", "fill", "text", "label", "actions", "navigation"} & fields

    def test_a_menu_of_that_size_has_no_change(self) -> None:
        assert scaling_changes(a_menu(), TO_1080) == []
        assert scaling_changes(scaled_menu(a_menu(), TO_720), TO_720) == []

    def test_zero_stays_zero_and_anything_else_stays_at_least_one_pixel(self) -> None:
        menu = Menu(resolution=TO_1080)
        menu.elements = [
            ShapeElement(id="a", stroke_width=0, corner_radius=0),
            ShapeElement(id="b", stroke_width=1, corner_radius=1),
            Button(id="c", font=FontStyle(size=1), style=ButtonStyle(corner_radius=0)),
        ]
        scaled = scaled_menu(menu, TO_720)
        a, b, c = (scaled.get_element(each) for each in "abc")
        assert isinstance(a, ShapeElement) and (a.stroke_width, a.corner_radius) == (0, 0)
        assert isinstance(b, ShapeElement) and (b.stroke_width, b.corner_radius) == (1, 1)
        assert isinstance(c, Button) and c.font.size == 1 and c.style.corner_radius == 0
        # the borders of a button (2 and 4 pixels) are 1 and 3
        assert (c.style.normal.border_width, c.style.selected.border_width) == (1, 3)

    def test_the_limits_of_the_model_are_kept_going_up(self) -> None:
        menu = Menu(resolution=TO_720)
        menu.elements = [
            TextElement(id="t", font=FontStyle(size=FONT_SIZE_LIMIT - 1)),
            ShapeElement(id="s", stroke_width=STROKE_LIMIT - 1, corner_radius=COORDINATE_LIMIT),
        ]
        menu.guides = [Guide(GuideOrientation.VERTICAL, COORDINATE_LIMIT)]
        scaled = scaled_menu(menu, TO_1080)  # a Rect, a FontStyle, a Guide would refuse more
        text, shape = scaled.elements
        assert isinstance(text, TextElement) and text.font.size == FONT_SIZE_LIMIT
        assert isinstance(shape, ShapeElement)
        assert (shape.stroke_width, shape.corner_radius) == (STROKE_LIMIT, COORDINATE_LIMIT)
        assert scaled.guides == [Guide(GuideOrientation.VERTICAL, COORDINATE_LIMIT)]

    def test_a_guide_is_scaled_like_the_rest_whichever_way_it_runs(self) -> None:
        menu = Menu(resolution=TO_1080)
        menu.guides = [
            Guide(GuideOrientation.VERTICAL, 300),
            Guide(GuideOrientation.HORIZONTAL, 300),
        ]
        assert scaled_menu(menu, TO_720).guides == [
            Guide(GuideOrientation.VERTICAL, 200),
            Guide(GuideOrientation.HORIZONTAL, 200),
        ]

    def test_a_menu_without_guides_gets_no_guide_change(self) -> None:
        assert ("", "guides") not in by_field(scaling_changes(Menu(resolution=TO_1080), TO_720))


class TestACopyIsMade:
    def test_the_menu_is_left_as_it_is(self) -> None:
        menu = a_menu()
        before = copy.deepcopy(menu)
        scaled = scaled_menu(menu, TO_720)
        assert menu == before and scaled is not menu
        assert scaled.resolution is TO_720 and scaled.size == (1280, 720)

    def test_the_identifiers_the_navigation_and_the_default_button_are_those_of_the_menu(
        self,
    ) -> None:
        for menu in sample_menus():
            scaled = scaled_menu(menu, TO_720)
            assert [e.id for e in scaled.elements] == [e.id for e in menu.elements]
            assert scaled.default_button_id == menu.default_button_id
            assert [b.navigation for b in scaled.buttons()] == [
                b.navigation for b in menu.buttons()
            ]
            assert [b.actions for b in scaled.buttons()] == [b.actions for b in menu.buttons()]
            assert scaled.id == menu.id and scaled.name == menu.name
            assert scaled.background == menu.background

    def test_the_changes_are_copied_when_applied(self) -> None:
        menu = a_menu()
        guides = [Guide(GuideOrientation.VERTICAL, 100)]
        change = MenuChange("", "guides", guides)
        apply_menu_changes(menu, [change])
        guides.append(Guide(GuideOrientation.HORIZONTAL, 5))
        assert menu.guides == [Guide(GuideOrientation.VERTICAL, 100)]


class TestOrder:
    @pytest.mark.parametrize("target", [TO_720, TO_1080])
    def test_no_element_is_outside_the_plane_between_two_changes(
        self, target: MenuResolution
    ) -> None:
        """The undo commands are pushed one by one: after each of them the menu must be one that
        the editor and the checks accept (a menu that shrinks takes its new size last, one that
        grows takes it first).
        """
        for menu in sample_menus():
            if target is TO_1080:
                menu = scaled_menu(menu, TO_720)
            assert contained(menu)
            for change in scaling_changes(menu, target):
                apply_menu_changes(menu, [change])
                assert contained(menu), (menu.name, change.field, change.element_id)
            assert menu.resolution is target

    def test_the_resolution_comes_last_going_down_and_first_going_up(self) -> None:
        down = scaling_changes(a_menu(), TO_720)
        assert (down[-1].element_id, down[-1].field) == ("", "resolution")
        up = scaling_changes(scaled_menu(a_menu(), TO_720), TO_1080)
        assert (up[0].element_id, up[0].field) == ("", "resolution")
        assert [c for c in up if c.field == "resolution"] == up[:1]


class TestEveryTemplate:
    def test_there_are_menus_to_try(self) -> None:
        assert len(sample_menus()) > 50

    @pytest.mark.parametrize("target", [TO_720, TO_1080])
    def test_every_element_stays_inside_the_plane(self, target: MenuResolution) -> None:
        for menu in sample_menus():
            source = menu if target is TO_720 else scaled_menu(menu, TO_720)
            scaled = scaled_menu(source, target)
            assert scaled.resolution is target and contained(scaled), menu.name
            assert len(scaled.elements) == len(menu.elements)

    def test_there_and_back_an_edge_moves_by_a_pixel_at_most(self) -> None:
        for menu in sample_menus():
            back = scaled_menu(scaled_menu(menu, TO_720), TO_1080)
            assert back.size == menu.size
            for before, after in zip(menu.elements, back.elements, strict=True):
                for old, new in zip(edges(before.rect), edges(after.rect), strict=True):
                    assert abs(old - new) <= 1, (menu.name, before.name)

    def test_the_lengths_come_back_within_a_pixel_too(self) -> None:
        for menu in sample_menus():
            back = scaled_menu(scaled_menu(menu, TO_720), TO_1080)
            for before, after in zip(menu.elements, back.elements, strict=True):
                for path, _high in LENGTHS.get(type(before), ()):
                    old, new = (_read(each, path) for each in (before, after))
                    assert abs(old - new) <= 1, (menu.name, before.name, path)

    def test_a_menu_is_a_smaller_one_down_and_a_bigger_one_up(self) -> None:
        for menu in sample_menus():
            down = scaled_menu(menu, TO_720)
            for before, after in zip(menu.elements, down.elements, strict=True):
                assert after.rect.width <= before.rect.width
                assert after.rect.height <= before.rect.height


def _read(target: Any, path: str) -> Any:
    for part in path.split("."):
        target = getattr(target, part)
    return target


# --------------------------------------------------------------------------- #
# The guard: a number of the model that nobody scales
# --------------------------------------------------------------------------- #
#: The numbers of the model that are not lengths in pixels of the plane (or whose scaling the
#: menu does not own): the guard test fails when a number is neither here nor scaled.
NOT_LENGTHS = {
    ("ShapeElement", "rotation"),  # degrees
    ("Button", "thumbnail_time_ms"),  # a time
    ("MenuMusic", "duration_ms"),  # a time
    ("Action", "chapter_number"),  # a number of the disc
    ("Action", "stream_number"),  # a number of the disc
}
#: What is scaled apart from the table ``LENGTHS``.
SCALED_APART = {
    ("Rect", "x"),
    ("Rect", "y"),
    ("Rect", "width"),
    ("Rect", "height"),
    ("Guide", "position"),
}


def classes_of(hint: Any) -> list[type]:
    if isinstance(hint, type):
        return [hint]
    found: list[type] = []
    for argument in get_args(hint):
        found.extend(classes_of(argument))
    return found


def reachable(root: type) -> list[type]:
    seen: list[type] = []
    pending = [root]
    while pending:
        current = pending.pop()
        if current in seen or not dataclasses.is_dataclass(current):
            continue
        seen.append(current)
        for hint in get_type_hints(current).values():
            pending.extend(classes_of(hint))
    return seen


def is_number(hint: Any) -> bool:
    if hint in (int, float):
        return True
    origin_args = get_args(hint)
    return bool(origin_args) and all(
        is_number(argument) for argument in origin_args if argument is not type(None)
    )


def owner_of(root: type, path: str) -> tuple[str, str]:
    """The class that holds the field at the end of the dotted ``path``, and the field."""
    *parents, last = path.split(".")
    current = root
    for part in parents:
        current = get_type_hints(current)[part]
    assert last in get_type_hints(current), (root, path)
    return current.__name__, last


class TestNothingIsForgotten:
    def test_every_number_of_a_menu_is_scaled_or_said_not_to_be_a_length(self) -> None:
        numbers = {
            (cls.__name__, name)
            for cls in reachable(Menu)
            for name, hint in get_type_hints(cls).items()
            if is_number(hint)
        }
        scaled = {owner_of(kind, path) for kind, paths in LENGTHS.items() for path, _ in paths}
        assert numbers == scaled | SCALED_APART | NOT_LENGTHS, (
            "a new number in the model of a menu: scale it in menu_scaling or say it is not a "
            f"length here: {sorted(numbers - (scaled | SCALED_APART | NOT_LENGTHS))}"
        )

    def test_the_guard_sees_the_numbers_it_is_about(self) -> None:
        names = {cls.__name__ for cls in reachable(Menu)}
        assert {"Button", "TextElement", "ShapeElement", "FontStyle", "StateStyle", "Rect"} <= names
        assert {"ButtonStyle", "Guide", "Action", "MenuMusic", "Background"} <= names

    def test_every_table_entry_is_a_field_that_scaling_really_changes(self) -> None:
        changed = {(c.element_id, c.field) for c in scaling_changes(a_menu(), TO_720)}
        for kind, paths in LENGTHS.items():
            element = next(e for e in a_menu().elements if type(e) is kind)
            for path, _high in paths:
                assert (element.id, path) in changed, (kind.__name__, path)

    def test_every_element_has_a_rectangle_that_is_scaled(self) -> None:
        changed = {(c.element_id, c.field) for c in scaling_changes(a_menu(), TO_720)}
        for element in a_menu().elements:
            assert (element.id, "rect") in changed

    def test_the_guard_reads_optional_numbers_and_ignores_the_rest(self) -> None:
        assert is_number(int | None) and is_number(float) and not is_number(str | None)
        assert not is_number(list[Guide]) and not is_number(bool | str)
