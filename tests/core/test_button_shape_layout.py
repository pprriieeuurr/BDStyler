"""Where the video and the label go in a button of another shape than a rectangle (issue #40): the
picture inside the shape, the label as wide as in a rectangle and never with less room than a
rectangle would give it.
"""

from __future__ import annotations

import math
from itertools import pairwise

import pytest

from bdstyler.core.thumbnail_area import (
    LINE_HEIGHT,
    label_font,
    label_for,
    layout_of,
    one_line_label,
    thumbnail_layout,
    widest_border,
)
from bdstyler.models import Button, ButtonStyle, FontStyle, Rect, ShapeKind, StateStyle
from bdstyler.models.shapes import Point, button_figure

OTHER_SHAPES = [shape for shape in ShapeKind if shape is not ShapeKind.RECTANGLE]
SIZES = [(360, 90), (360, 200), (360, 300), (240, 200), (620, 340), (120, 400), (1000, 560)]
BORDERS = [0, 4, 8, 25, 50]


def shaped(shape: ShapeKind, size: tuple[int, int], border: int = 4, label: str = "Film") -> Button:
    states = [StateStyle(border_width=border) for _ in range(3)]
    style = ButtonStyle(
        shape=shape, corner_radius=0, normal=states[0], selected=states[1], activated=states[2]
    )
    return Button(
        label=label,
        rect=Rect(0, 0, *size),
        style=style,
        font=FontStyle(size=40),
        thumbnail_title_id="t",
    )


def within(point: Point, points: tuple[Point, ...], tolerance: float) -> bool:
    x, y = point
    crossings, nearest = 0, math.inf
    for (ax, ay), (bx, by) in pairwise([*points, points[0]]):
        if (ay > y) != (by > y) and x < ax + (y - ay) * (bx - ax) / (by - ay):
            crossings += 1
        dx, dy = bx - ax, by - ay
        length = dx * dx + dy * dy
        along = max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / length)) if length else 0.0
        nearest = min(nearest, math.hypot(x - ax - along * dx, y - ay - along * dy))
    return crossings % 2 == 1 or nearest <= tolerance


@pytest.mark.parametrize("shape", list(ShapeKind))
def test_the_picture_of_the_video_is_inside_the_fill_of_the_button(shape: ShapeKind) -> None:
    extracted = 0
    for size in SIZES:
        for border in BORDERS:
            button = shaped(shape, size, border)
            layout = layout_of(button)
            assert layout is not None
            if layout.box is None:
                continue
            extracted += 1
            inside = button_figure(shape, *size, 0, widest_border(button.style)).area
            left, top, right, bottom = layout.box
            for x in (left, right):
                for y in (top, bottom):
                    assert within((x, y), inside, 1.0), (size, border, layout.box)
    assert extracted


@pytest.mark.parametrize("shape", OTHER_SHAPES)
@pytest.mark.parametrize("label", ["Film", "Deux\nlignes"])
def test_a_shape_never_leaves_the_label_less_room_than_a_rectangle(
    shape: ShapeKind, label: str
) -> None:
    for size in SIZES:
        for border in BORDERS:
            button = shaped(shape, size, border, label)
            found = layout_of(button)
            plain = layout_of(shaped(ShapeKind.RECTANGLE, size, border, label))
            assert found is not None and plain is not None
            # its lines, in the letters that they are drawn with: one only when they are smaller
            lines = 1 if one_line_label(button) else label.count("\n") + 1
            wanted = lines * LINE_HEIGHT * label_font(button).size
            # as wide as the label of a rectangle, high enough, inside the padding
            assert (found.label.left, found.label.right) == (plain.label.left, plain.label.right)
            assert found.label.height >= min(wanted, plain.label.height) - 1e-6, (size, border)
            padding = max(8.0, border + 4.0)
            assert found.label.bottom <= size[1] - padding / 2 + 1e-6
            # and the picture stays above it, or there is none for want of room: never upside down
            assert found.sign.height >= 0
            assert found.sign.height == 0 or found.sign.bottom + 4 <= found.label.top + 1e-6


@pytest.mark.parametrize("shape", OTHER_SHAPES)
@pytest.mark.parametrize("label", ["\u200b", "\ufeff\n \xad", "\u2060"])
def test_a_label_that_shows_nothing_takes_no_room_in_a_shape(shape: ShapeKind, label: str) -> None:
    for size in [(360, 90), (360, 240), *SIZES]:
        for border in BORDERS:
            button = shaped(shape, size, border, label)
            assert layout_of(button) == layout_of(shaped(shape, size, border, ""))


@pytest.mark.parametrize("shape", OTHER_SHAPES)
def test_a_long_label_in_smaller_letters_takes_no_more_room_than_a_short_one(
    shape: ShapeKind,
) -> None:
    # Only its first line is drawn: the shape does not take room from the picture for the others.
    long = "Chapitre 3 - La plage de Biarritz au soleil"
    for size in [(360, 90), (240, 90)]:
        for border in BORDERS:
            button = shaped(shape, size, border, long)
            assert one_line_label(button)
            assert layout_of(button) == layout_of(shaped(shape, size, border, "Lire"))


@pytest.mark.parametrize("shape", OTHER_SHAPES)
def test_a_shaped_video_button_has_the_letters_of_a_rectangle(shape: ShapeKind) -> None:
    # in low buttons, where the letters of the button are too tall for the room under the picture
    for size in [(360, 90), (240, 90), (620, 110), (500, 140), *SIZES]:
        for border in BORDERS:
            button = shaped(shape, size, border)
            plain = shaped(ShapeKind.RECTANGLE, size, border)
            drawn = label_font(button)
            assert drawn == label_font(plain), (size, border)
            assert one_line_label(button) == one_line_label(plain), (size, border)
            found = layout_of(button)
            assert found is not None
            room = thumbnail_layout(*size, plain.style).label.height
            assert found.label.height >= min(LINE_HEIGHT * drawn.size, room) - 1e-6, (size, border)
    # in a button 90 high, 22 pixels in place of 40, as in a rectangle
    assert label_font(shaped(shape, (360, 90))).size == 22


def test_the_label_takes_room_from_the_picture_only_when_the_shape_needs_it() -> None:
    # a triangle 200 high has not the room of a line under its picture: the picture is lower
    plain = thumbnail_layout(360, 200, shaped(ShapeKind.TRIANGLE, (360, 200)).style)
    fitted = layout_of(shaped(ShapeKind.TRIANGLE, (360, 200)))
    assert fitted is not None
    assert fitted.sign.bottom < plain.sign.bottom
    assert fitted.label.height == pytest.approx(48)
    # one that has it keeps the picture of the layout
    for size in ((360, 300), (620, 340)):
        button = shaped(ShapeKind.TRIANGLE, size)
        found = layout_of(button)
        assert found is not None
        assert found.sign == thumbnail_layout(*size, button.style).sign


def test_a_label_without_spaces_is_counted_letter_by_letter() -> None:
    # East Asian scripts are wrapped between any two letters: the nine of this label, 40 pixels
    # wide each, take two lines of the 344 pixels of the button
    found = layout_of(shaped(ShapeKind.TRIANGLE, (360, 400), label="日本語の長いラベル"))
    assert found is not None
    assert found.label.height >= 2 * 48 - 1e-6


@pytest.mark.parametrize("label", ["Bande-annonce", "Marche/Arr\u00eat", "Qui?Quoi!Comment\u2026"])
def test_a_label_is_counted_as_the_renderers_cut_it(label: str) -> None:
    # they cut after a hyphen, a slash and the like too: two lines of the 300 pixels of the button,
    # of 48 pixels each
    found = layout_of(shaped(ShapeKind.TRIANGLE, (316, 420), label=label))
    assert found is not None
    assert found.label.height == pytest.approx(96)


def test_a_rectangle_is_laid_out_as_it_was_whatever_its_label() -> None:
    for size in SIZES:
        button = shaped(ShapeKind.RECTANGLE, size, label="Un titre\nsur trois\nlignes")
        assert layout_of(button) == thumbnail_layout(*size, button.style)


@pytest.mark.parametrize(
    ("shape", "size", "widest", "middle"),
    [
        # the head of an arrow 240 wide leaves the picture 30 pixels left of the middle: a short
        # label goes under it, a longer one as far as its line keeps the padding, a wider one stays
        (ShapeKind.ARROW, (240, 240), 80, 90),
        (ShapeKind.ARROW, (240, 240), 200, 108),
        (ShapeKind.ARROW, (240, 240), 230, 120),
        # the notch of a narrow chevron leaves it right of the middle
        (ShapeKind.CHEVRON, (320, 240), 100, 170),
        # and a shape whose room is in the middle moves no label
        (ShapeKind.DIAMOND, (240, 240), 80, 120),
    ],
)
def test_the_label_is_written_under_a_picture_that_is_off_the_middle(
    shape: ShapeKind, size: tuple[int, int], widest: int, middle: int
) -> None:
    button = shaped(shape, size)
    layout = layout_of(button)
    assert layout is not None
    area = label_for(button, layout, 48, widest)
    assert area.left + area.right == pytest.approx(2 * middle)
    assert area.width == pytest.approx(layout.label.width)  # the lines are wrapped as before


@pytest.mark.parametrize(
    ("shape", "size"),
    [
        (ShapeKind.ARROW, (400, 300)),
        (ShapeKind.CROSS, (400, 300)),
        (ShapeKind.SPEECH_BUBBLE, (500, 140)),
    ],
)
def test_the_picture_gives_the_label_room_inside_a_flat_edge(
    shape: ShapeKind, size: tuple[int, int]
) -> None:
    button = shaped(shape, size)
    found, plain = layout_of(button), thumbnail_layout(*size, button.style)
    assert found is not None
    assert found.label.bottom == plain.label.bottom  # still inside the shape
    assert found.label.height == pytest.approx(LINE_HEIGHT * label_font(button).size)
    assert plain.sign.height / 2 <= found.sign.height < plain.sign.height


def test_a_label_crosses_a_flat_edge_rather_than_cost_the_picture_more_than_half() -> None:
    button = shaped(ShapeKind.ARROW, (500, 140))
    found, plain = layout_of(button), thumbnail_layout(500, 140, button.style)
    assert found is not None
    assert found.label.bottom > plain.label.bottom
    assert found.sign.height == plain.sign.height
