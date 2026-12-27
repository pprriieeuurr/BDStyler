"""Several elements resized as one block (issue #48): their boxes and labels scaled about the point
that stays where it is, the turned shapes, the limits that hold the factors, what the lengths
become, the hidden members that follow a group and the locked elements that stay.
"""

from __future__ import annotations

from fractions import Fraction

import pytest

from bdstyler.core.group_resize import (
    LEAST_SIDE,
    GroupResize,
    Scaling,
    changed_fields,
    imposes_proportions,
    selection_box,
)
from bdstyler.models import (
    Button,
    ButtonStyle,
    FontStyle,
    MenuElement,
    Rect,
    ShapeElement,
    StateStyle,
    TextElement,
)
from bdstyler.models.base import COORDINATE_LIMIT, SHADOW_OFFSET_OFFERED

FRAME = Rect(0, 0, 1920, 1080)
ONE = Fraction(1)


def box(x: int, y: int, width: int, height: int, **values: object) -> ShapeElement:
    return ShapeElement(rect=Rect(x, y, width, height), **values)  # type: ignore[arg-type]


def resize_of(*elements: MenuElement, picked: int | None = None) -> GroupResize:
    """The resize of all of ``elements`` (of the first ``picked`` of them)."""
    chosen = elements if picked is None else elements[:picked]
    return GroupResize(elements, [element.id for element in chosen], FRAME)


def anchor(x: int | Fraction, y: int | Fraction) -> tuple[Fraction, Fraction]:
    return Fraction(x), Fraction(y)


def rects(elements: list[MenuElement]) -> list[Rect]:
    return [element.rect for element in elements]


def doubled(resize: GroupResize) -> list[MenuElement]:
    """The members at twice their size about the top left of the box."""
    at = anchor(resize.box.x, resize.box.y)
    return resize.elements(at, resize.scaled(at, Fraction(2), Fraction(2), uniform=True))


class TestTheBox:
    def test_it_is_that_of_all_that_the_picked_elements_cover(self) -> None:
        turned = box(100, 100, 200, 40, rotation=90)  # it fills 40 × 200
        button = Button(
            label="A",
            rect=Rect(400, 100, 320, 180),
            thumbnail_title_id="t",
            label_rect=Rect(0, 188, 320, 60),
        )
        elements = [turned, button]
        assert selection_box(elements, [turned.id, button.id]) == Rect(180, 20, 540, 328)
        assert resize_of(*elements).box == Rect(180, 20, 540, 328)

    def test_a_locked_element_takes_no_part(self) -> None:
        free, locked = box(0, 0, 100, 100), box(500, 500, 100, 100, locked=True)
        assert selection_box([free, locked], [free.id, locked.id]) == Rect(0, 0, 100, 100)
        resize = resize_of(free, locked)
        assert resize.box == Rect(0, 0, 100, 100) and resize.member_ids == {free.id}

    def test_there_is_none_when_all_are_locked(self) -> None:
        locked = box(0, 0, 100, 100, locked=True)
        assert selection_box([locked], [locked.id]) is None
        with pytest.raises(ValueError):
            resize_of(locked)


class TestScalingTheBlock:
    def test_places_and_sizes_are_scaled_about_the_anchor(self) -> None:
        first, second = box(100, 100, 100, 50), box(300, 200, 40, 40)
        resize = resize_of(first, second)
        assert rects(doubled(resize)) == [Rect(100, 100, 200, 100), Rect(500, 300, 80, 80)]

    def test_from_the_other_corner(self) -> None:
        first, second = box(100, 100, 100, 50), box(300, 200, 40, 40)
        resize = resize_of(first, second)
        at = anchor(resize.box.right, resize.box.bottom)  # 340, 240
        halved = resize.scaled(at, Fraction(1, 2), Fraction(1, 2), uniform=True)
        assert rects(resize.elements(at, halved)) == [
            Rect(220, 170, 50, 25),
            Rect(320, 220, 20, 20),
        ]

    def test_about_the_middle_of_a_side(self) -> None:
        first = box(100, 100, 101, 41)
        resize = resize_of(first)
        at = anchor(100, 100 + Fraction(41, 2))  # the middle of the left side
        wider = resize.scaled(at, Fraction(2), Fraction(2), uniform=True)
        assert rects(resize.elements(at, wider)) == [Rect(100, 80, 202, 82)]

    def test_boxes_that_touch_still_touch(self) -> None:
        row = [box(100 + 100 * index, 100, 100, 100) for index in range(5)]
        resize = resize_of(*row)
        at = anchor(100, 100)
        third = resize.scaled(at, Fraction(100, 301), ONE)
        scaled = rects(resize.elements(at, third))
        assert [r.x for r in scaled[1:]] == [r.right for r in scaled[:-1]]
        assert scaled[0].x == 100

    def test_the_axes_take_their_own_factors(self) -> None:
        first = box(100, 100, 100, 50)
        resize = resize_of(first)
        at = anchor(100, 100)
        stretched = resize.scaled(at, Fraction(3), Fraction(1, 2))
        assert rects(resize.elements(at, stretched)) == [Rect(100, 100, 300, 25)]

    def test_a_quarter_turn_changes_the_factors_of_the_sides(self) -> None:
        turned = box(100, 100, 200, 40, rotation=270)
        resize = resize_of(turned)
        assert resize.box == Rect(180, 20, 40, 200) and not resize.uniform
        at = anchor(180, 20)
        wider = resize.scaled(at, Fraction(3), ONE)  # across the box, along its height
        (shown,) = resize.elements(at, wider)
        assert isinstance(shown, ShapeElement)
        assert shown.extent == Rect(180, 20, 120, 200)
        assert (shown.rect.width, shown.rect.height) == (200, 120)

    def test_a_turned_box_with_sides_of_odd_difference_goes_where_its_extent_says(self) -> None:
        turned = box(101, 57, 33, 20, rotation=90)
        resize = resize_of(turned)
        at = anchor(resize.box.x, resize.box.y)
        for sx, sy in ((Fraction(7, 3), Fraction(5, 7)), (Fraction(2), Fraction(1))):
            (shown,) = resize.elements(at, resize.scaled(at, sx, sy))
            expected = resize.scaled(at, sx, sy)
            assert shown.extent.x == resize.box.x + expected.dx
            assert shown.extent.width == round(resize.box.width * expected.sx)

    def test_a_hidden_follower_at_another_angle_imposes_one_factor(self) -> None:
        shown = box(100, 100, 100, 100, group_id="g")
        hidden = box(300, 100, 100, 100, group_id="g", visible=False, rotation=45)
        assert imposes_proportions([shown, hidden], [shown.id])
        assert GroupResize([shown, hidden], [shown.id], Rect(0, 0, 1920, 1080)).uniform
        hidden.locked = True  # it stays as it is, and imposes nothing
        assert not imposes_proportions([shown, hidden], [shown.id])

    def test_another_angle_imposes_one_factor(self) -> None:
        leaning, upright = box(100, 100, 100, 50, rotation=30), box(300, 300, 100, 50)
        resize = resize_of(leaning, upright)
        assert resize.uniform
        at = anchor(100, 100)
        with pytest.raises(ValueError):
            resize.scaled(at, Fraction(2), Fraction(1))
        twice = resize.scaled(at, Fraction(2), Fraction(2))
        assert rects(resize.elements(at, twice)) == [
            Rect(100, 100, 200, 100),
            Rect(500, 500, 200, 100),
        ]

    def test_a_label_apart_is_scaled_and_kept_from_its_button(self) -> None:
        button = Button(
            label="A",
            rect=Rect(400, 100, 320, 180),
            thumbnail_title_id="t",
            label_rect=Rect(-20, 188, 360, 60),
        )
        resize = resize_of(button)
        assert resize.box == Rect(380, 100, 360, 248)
        (shown,) = doubled(resize)
        assert isinstance(shown, Button)
        assert (shown.rect, shown.label_rect) == (
            Rect(420, 100, 640, 360),
            Rect(-40, 376, 720, 120),
        )
        assert shown.footprint() == Rect(380, 100, 720, 496)

    def test_the_label_of_a_button_without_a_video_is_scaled_too(self) -> None:
        button = Button(label="A", rect=Rect(100, 100, 100, 100), label_rect=Rect(0, 108, 100, 20))
        resize = resize_of(button)
        assert resize.box == button.rect  # not shown: it takes no part in the box
        (shown,) = doubled(resize)
        assert isinstance(shown, Button) and shown.label_rect == Rect(0, 216, 200, 40)

    def test_the_originals_are_not_touched(self) -> None:
        first = box(100, 100, 100, 50)
        resize = resize_of(first)
        first.rect = Rect(0, 0, 5, 5)  # the model changes: the start does not
        assert rects(doubled(resize)) == [Rect(100, 100, 200, 100)]

    def test_nothing_drifts_over_many_steps(self) -> None:
        members = [box(7 + 31 * i, 11 + 17 * i, 23, 19, rotation=90 * (i % 2)) for i in range(6)]
        resize = resize_of(*members)
        at = anchor(resize.box.x, resize.box.y)
        current = Scaling()
        for width in [*range(resize.box.width, resize.box.width + 40), resize.box.width]:
            factor = Fraction(width, resize.box.width)
            current = resize.scaled(at, factor, factor, current, uniform=True)
            resize.elements(at, current)
        assert rects(resize.elements(at, current)) == [member.rect for member in members]


class TestTheLeastSide:
    def test_no_side_goes_under_sixteen_pixels(self) -> None:
        wide, small = box(100, 100, 400, 100), box(600, 300, 40, 200)
        resize = resize_of(wide, small)
        at = anchor(100, 100)
        least = resize.scaled(at, Fraction(1, 100), Fraction(1, 100))
        assert least.sx == Fraction(LEAST_SIDE, 40) and least.sy == Fraction(LEAST_SIDE, 100)
        assert [(r.width, r.height) for r in rects(resize.elements(at, least))] == [
            (160, LEAST_SIDE),
            (LEAST_SIDE, 32),
        ]

    def test_a_side_of_sixteen_or_less_does_not_hold_the_others(self) -> None:
        line, block = box(100, 100, 400, 2), box(100, 200, 200, 100)
        resize = resize_of(line, block)
        at = anchor(100, 100)
        least = resize.scaled(at, Fraction(1, 100), Fraction(1, 100))
        assert least.sy == Fraction(LEAST_SIDE, 100)  # the line of 2 px does not count
        assert [r.height for r in rects(resize.elements(at, least))] == [1, LEAST_SIDE]

    def test_the_label_counts_while_it_shows(self) -> None:
        button = Button(
            label="A",
            rect=Rect(400, 100, 320, 180),
            thumbnail_title_id="t",
            label_rect=Rect(0, 188, 320, 40),
        )
        resize = resize_of(button)
        at = anchor(400, 100)
        least = resize.scaled(at, Fraction(1, 100), Fraction(1, 100))
        assert least.sy == Fraction(LEAST_SIDE, 40)

    def test_the_factor_is_never_nothing(self) -> None:
        tiny = box(100, 100, 4, 4)
        resize = resize_of(tiny)
        least = resize.scaled(anchor(100, 100), Fraction(-3), Fraction(0))
        assert (least.sx, least.sy) == (Fraction(1, 4), Fraction(1, 4))


class TestTheFrame:
    def test_a_member_in_the_frame_stays_in_it(self) -> None:
        first, second = box(100, 100, 100, 100), box(1500, 800, 200, 200)
        resize = resize_of(first, second)
        at = anchor(100, 100)
        most = resize.scaled(at, Fraction(5), Fraction(5))
        assert most.sx == Fraction(1920 - 100, 1600) and most.sy == Fraction(1080 - 100, 900)
        shown = rects(resize.elements(at, most))
        assert shown[1].right == 1920 and shown[1].bottom == 1080

    def test_uniformly_the_tighter_axis_holds_both(self) -> None:
        first, second = box(100, 100, 100, 100), box(1500, 800, 200, 200)
        resize = resize_of(first, second)
        at = anchor(100, 100)
        most = resize.scaled(at, Fraction(5), Fraction(5), uniform=True)
        assert most.sx == most.sy == Fraction(980, 900)

    def test_from_an_anchor_outside_the_frame(self) -> None:
        # the far edge of a bleeding shape is the anchor: the others have a least factor too
        bleeding, inside = box(-200, 100, 300, 100), box(1000, 100, 200, 100)
        resize = resize_of(bleeding, inside)
        at = anchor(-200, 100)
        least = resize.scaled(at, Fraction(1, 100), ONE)
        assert rects(resize.elements(at, least))[1].x >= 0

    def test_a_label_stays_in_the_frame(self) -> None:
        button = Button(
            label="A",
            rect=Rect(100, 700, 320, 180),
            thumbnail_title_id="t",
            label_rect=Rect(0, 188, 320, 60),
        )
        resize = resize_of(button)
        at = anchor(100, 700)
        most = resize.scaled(at, Fraction(9), Fraction(9))
        (shown,) = resize.elements(at, most)
        assert shown.footprint().bottom == 1080

    def test_a_member_beyond_the_frame_holds_nothing(self) -> None:
        outside, inside = box(-500, -500, 100, 100), box(100, 100, 100, 100)
        resize = resize_of(outside, inside)
        at = anchor(-500, -500)
        most = resize.scaled(at, Fraction(9), ONE)
        assert most.sx == Fraction(1920 + 500, 700)  # only what was in the frame holds it

    def test_a_shape_beyond_the_frame_keeps_a_pixel_in_it(self) -> None:
        bleeding, free = box(1900, 100, 400, 100), box(100, 100, 100, 100)
        resize = resize_of(bleeding, free)
        at = anchor(100, 100)
        most = resize.scaled(at, Fraction(100), ONE)
        assert rects(resize.elements(at, most))[0].x == 1919

    def test_a_factor_is_held_in_the_coordinates_of_the_model(self) -> None:
        outside = box(2000, 2000, 100, 100)
        resize = resize_of(outside)
        most = resize.scaled(anchor(0, 0), Fraction(10**9), Fraction(10**9))
        (shown,) = resize.elements(anchor(0, 0), most)
        assert shown.rect.right <= COORDINATE_LIMIT


class TestMoving:
    def test_the_block_moves_as_one(self) -> None:
        first, second = box(100, 100, 100, 50), box(300, 200, 40, 40)
        resize = resize_of(first, second)
        at = anchor(100, 100)
        shifted = resize.moved(at, 30, -20)
        assert rects(resize.elements(at, shifted)) == [
            Rect(130, 80, 100, 50),
            Rect(330, 180, 40, 40),
        ]

    def test_a_member_in_the_frame_stops_it(self) -> None:
        first, second = box(100, 100, 100, 50), box(300, 200, 40, 40)
        resize = resize_of(first, second)
        at = anchor(100, 100)
        shifted = resize.moved(at, -5000, 5000)
        assert (shifted.dx, shifted.dy) == (-100, 1080 - 240)

    def test_an_element_beyond_the_frame_does_not_jump_in(self) -> None:
        bleeding = box(-50, 100, 200, 100)
        resize = resize_of(bleeding)
        at = anchor(-50, 100)
        assert resize.moved(at, 1, 0).dx == 1  # not pulled in by 50 pixels

    def test_a_move_after_a_resize_is_held_where_the_resized_block_fits(self) -> None:
        first = box(100, 100, 100, 100)
        resize = resize_of(first)
        at = anchor(100, 100)
        current = resize.scaled(at, Fraction(4), ONE)
        current = resize.moved(at, 5000, 0, current)
        assert rects(resize.elements(at, current)) == [Rect(1520, 100, 400, 100)]
        assert resize.scaled(at, Fraction(8), ONE, current).sx == 4  # no further

    def test_a_factor_that_nothing_satisfies_leaves_the_block_as_it_was(self) -> None:
        tall, short = box(100, 100, 100, 20), box(100, 300, 100, 500)
        resize = resize_of(tall, short)
        at = anchor(100, 100)
        current = resize.scaled(at, Fraction(1, 2), ONE)
        current = resize.moved(at, 1760, 0, current)  # near the right edge
        # one factor: the height of 20 px takes at least 4/5, the move at most 1/2
        assert resize.scaled(at, ONE, ONE, current, uniform=True) == current


class TestFollowers:
    def test_the_hidden_members_of_a_group_moved_whole_are_resized(self) -> None:
        shown = box(100, 100, 100, 100, group_id="g")
        other = box(300, 100, 100, 100, group_id="g")
        hidden = box(500, 100, 100, 100, group_id="g", visible=False)
        resize = resize_of(shown, other, hidden, picked=2)
        assert resize.member_ids == {shown.id, other.id, hidden.id}
        assert resize.box == Rect(100, 100, 300, 100)  # the hidden one does not show
        assert rects(doubled(resize))[2] == Rect(900, 100, 200, 200)

    def test_they_stay_when_the_group_is_not_picked_whole(self) -> None:
        shown = box(100, 100, 100, 100, group_id="g")
        other = box(300, 100, 100, 100, group_id="g")
        hidden = box(500, 100, 100, 100, group_id="g", visible=False)
        apart = box(700, 100, 100, 100)
        resize = GroupResize([shown, other, hidden, apart], [shown.id, apart.id], FRAME)
        assert resize.member_ids == {shown.id, apart.id}

    def test_a_locked_member_stays_as_it_is(self) -> None:
        first = box(100, 100, 100, 100, group_id="g")
        second = box(300, 100, 100, 100, group_id="g", locked=True)
        resize = resize_of(first, second)
        assert resize.member_ids == {first.id}

    def test_a_hidden_follower_holds_the_factor(self) -> None:
        shown = box(100, 100, 100, 100, group_id="g")
        hidden = box(1800, 100, 100, 100, group_id="g", visible=False)
        resize = resize_of(shown, hidden, picked=1)
        at = anchor(100, 100)
        most = resize.scaled(at, Fraction(9), ONE)
        assert rects(resize.elements(at, most))[1].right == 1920


def styled() -> list[MenuElement]:
    state = StateStyle(border_width=8)
    button = Button(
        label="A",
        rect=Rect(100, 100, 400, 100),
        font=FontStyle(size=40),
        style=ButtonStyle(corner_radius=20, normal=state, selected=StateStyle(border_width=1)),
    )
    text = TextElement(
        rect=Rect(100, 300, 400, 100),
        font=FontStyle(size=60),
        outline_width=4,
        shadow=True,
        shadow_dx=-6,
        shadow_dy=SHADOW_OFFSET_OFFERED,
        shadow_blur=0,
    )
    shape = box(100, 500, 400, 100, stroke_width=3, corner_radius=30, rotation=90)
    return [button, text, shape]


class TestTheTexts:
    def test_they_are_kept_without_being_asked(self) -> None:
        elements = styled()
        resize = resize_of(*elements)
        for element, shown in zip(elements, doubled(resize), strict=True):
            assert set(changed_fields(element, shown)) == {"rect"}

    def test_asked_they_take_the_smaller_factor(self) -> None:
        elements = styled()
        resize = resize_of(*elements)
        at = anchor(resize.box.x, resize.box.y)
        halved = resize.scaled(at, Fraction(1, 2), ONE)
        button, text, shape = resize.elements(at, halved, texts=True)
        assert isinstance(button, Button) and isinstance(text, TextElement)
        assert isinstance(shape, ShapeElement)
        assert (button.font.size, button.style.corner_radius) == (20, 10)
        assert button.style.normal.border_width == 4
        assert button.style.selected.border_width == 1  # never lost
        assert (text.font.size, text.outline_width, text.shadow_blur) == (30, 2, 0)
        assert (text.shadow_dx, text.shadow_dy) == (-3, SHADOW_OFFSET_OFFERED // 2)
        assert (shape.stroke_width, shape.corner_radius) == (2, 15)
        assert elements[0].font.size == 40  # type: ignore[union-attr]

    def test_a_small_factor_keeps_a_pixel_of_what_was_not_zero(self) -> None:
        text = TextElement(rect=Rect(100, 100, 1000, 500), font=FontStyle(size=3), shadow_dy=-1)
        resize = resize_of(text)
        at = anchor(100, 100)
        least = resize.scaled(at, Fraction(1, 100), Fraction(1, 100))
        (shown,) = resize.elements(at, least, texts=True)
        assert isinstance(shown, TextElement)
        assert (shown.font.size, shown.shadow_dy) == (1, -1)

    def test_the_effects_stay_within_what_the_editors_offer(self) -> None:
        text = TextElement(rect=Rect(100, 100, 100, 100), shadow_dy=SHADOW_OFFSET_OFFERED)
        resize = resize_of(text)
        (shown,) = resize.elements(anchor(100, 100), Scaling(Fraction(4), Fraction(4)), texts=True)
        assert isinstance(shown, TextElement) and shown.shadow_dy == SHADOW_OFFSET_OFFERED

    def test_the_fields_that_change_are_listed(self) -> None:
        button = Button(
            label="A",
            rect=Rect(100, 100, 400, 100),
            label_rect=Rect(0, 110, 400, 40),
            font=FontStyle(size=40),
        )
        resize = resize_of(button)
        at = anchor(100, 100)
        (shown,) = resize.elements(at, resize.scaled(at, Fraction(2), Fraction(2)), texts=True)
        changes = changed_fields(button, shown)
        assert changes["rect"] == Rect(100, 100, 800, 200)
        assert changes["label_rect"] == Rect(0, 220, 800, 80)
        assert changes["font.size"] == 80


def test_the_module_needs_no_qt() -> None:
    """Android bundles ``core/`` without Qt: importing it must not load it."""
    import subprocess
    import sys

    code = (
        "import sys, bdstyler.core.group_resize;"
        "assert not any(name.startswith(('PySide6', 'shiboken6')) for name in sys.modules)"
    )
    done = subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
