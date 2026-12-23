"""The shape of a button (issue #40): one of the shapes of the decorations, the same in its three
states, a rectangle by default; where it leaves room for what the button holds, and where it puts
its label.
"""

from __future__ import annotations

import math
from itertools import pairwise

import pytest

from bdstyler.models import Button, ButtonStyle, ShapeKind
from bdstyler.models.serialization import SerializationError, from_jsonable, to_jsonable
from bdstyler.models.shapes import (
    ROUNDED,
    Point,
    button_figure,
    content_box,
    figure,
    label_box,
    outline,
)

#: Boxes of buttons: the default, a tall one, a small one, a very wide one and a square.
SIZES = [(360, 90), (240, 200), (64, 40), (900, 100), (200, 200), (400, 300), (90, 360)]
OTHER_SHAPES = [shape for shape in ShapeKind if shape is not ShapeKind.RECTANGLE]


def inside_or_on(point: Point, points: list[Point], tolerance: float) -> bool:
    """Whether ``point`` is inside the outline ``points``, or no further out than ``tolerance``."""
    x, y = point
    closed = [*points, points[0]]
    crossings = 0
    nearest = math.inf
    for (ax, ay), (bx, by) in pairwise(closed):
        if (ay > y) != (by > y) and x < ax + (y - ay) * (bx - ax) / (by - ay):
            crossings += 1
        dx, dy = bx - ax, by - ay
        length = dx * dx + dy * dy
        along = max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / length)) if length else 0.0
        nearest = min(nearest, math.hypot(x - ax - along * dx, y - ay - along * dy))
    return crossings % 2 == 1 or nearest <= tolerance


def test_a_button_is_a_rectangle_unless_it_is_given_another_shape() -> None:
    assert Button().style.shape is ShapeKind.RECTANGLE
    assert ButtonStyle().shape is ShapeKind.RECTANGLE


@pytest.mark.parametrize("shape", list(ShapeKind))
def test_the_shape_is_saved_and_read_again(shape: ShapeKind) -> None:
    button = Button(style=ButtonStyle(shape=shape))
    data = to_jsonable(button)
    assert data["style"]["shape"] == shape.value
    again = from_jsonable(Button, data)
    assert again == button
    assert again.style.shape is shape


def test_a_button_written_without_a_shape_is_a_rectangle() -> None:
    data = to_jsonable(Button(style=ButtonStyle(shape=ShapeKind.STAR)))
    del data["style"]["shape"]
    assert from_jsonable(Button, data).style.shape is ShapeKind.RECTANGLE


@pytest.mark.parametrize("value", ["circle", "", "Rectangle", None, 3, True, ["star"]])
def test_a_shape_that_does_not_exist_is_refused_with_its_place(value: object) -> None:
    data = to_jsonable(Button())
    data["style"]["shape"] = value
    with pytest.raises(SerializationError, match=r"style\.shape"):
        from_jsonable(Button, data)


def test_the_room_of_a_rectangle_is_its_whole_box() -> None:
    for width, height in SIZES:
        assert content_box(ShapeKind.RECTANGLE, width, height) == (0, 0, width, height)


@pytest.mark.parametrize("shape", list(ShapeKind))
def test_the_room_of_a_shape_is_inside_its_outline(shape: ShapeKind) -> None:
    for width, height in SIZES:
        left, top, right, bottom = content_box(shape, width, height)
        assert 0 <= left < right <= width and 0 <= top < bottom <= height
        points = outline(shape, width, height)
        # Corners of the box, the middle of its sides and its middle: on or within the edge, which
        # an ellipse follows by chords.
        for x in (left, (left + right) / 2, right):
            for y in (top, (top + bottom) / 2, bottom):
                assert inside_or_on((x, y), points, 0.3), (width, height, x, y)


def test_the_room_of_some_shapes() -> None:
    assert content_box(ShapeKind.TRIANGLE, 200, 100) == (50, 50, 150, 100)
    assert content_box(ShapeKind.DIAMOND, 200, 100) == (50, 25, 150, 75)
    assert content_box(ShapeKind.SPEECH_BUBBLE, 200, 100) == (0, 0, 200, 78)
    assert content_box(ShapeKind.ARROW, 200, 100) == pytest.approx((0, 28, 170, 72))
    assert content_box(ShapeKind.PARALLELOGRAM, 200, 100) == (40, 0, 160, 100)


def test_the_label_of_a_rectangle_keeps_the_padding_all_round() -> None:
    assert label_box(ShapeKind.RECTANGLE, 360, 90, 8.0, 45, 100) == (8.0, 4.0, 352.0, 86.0)
    assert label_box(ShapeKind.RECTANGLE, 500, 300, 14.0, 290, 100) == (14.0, 7.0, 486.0, 293.0)


@pytest.mark.parametrize("shape", OTHER_SHAPES)
def test_the_label_of_a_shape_is_as_wide_as_that_of_a_rectangle(shape: ShapeKind) -> None:
    """So that no shape cuts a word that a rectangle shows, and the label wraps where it does
    there: only its height on the button follows the shape, inside the padding, and it is high
    enough for its lines, whatever the shape.
    """
    for width, height in SIZES:
        for taken in (45.0, 60.0, 230.0):  # one line, two, five
            # lines as wide as the box: it is not moved sideways, however off the middle the room
            plain = label_box(ShapeKind.RECTANGLE, width, height, 8.0, taken, width)
            left, top, right, bottom = label_box(shape, width, height, 8.0, taken, width)
            assert (left, right) == (plain[0], plain[2])
            assert plain[1] <= top < bottom <= plain[3]
            assert bottom - top >= min(taken, plain[3] - plain[1]) - 1e-9


def test_the_label_of_a_shape_is_at_the_middle_of_its_room() -> None:
    # a triangle: in its lower half; a speech bubble: in its body, above its tail
    _, top, _, bottom = label_box(ShapeKind.TRIANGLE, 400, 400, 8.0, 45, 100)
    assert (top + bottom) / 2 == pytest.approx(300)
    _, top, _, bottom = label_box(ShapeKind.SPEECH_BUBBLE, 400, 300, 8.0, 45, 100)
    assert (top + bottom) / 2 == pytest.approx(117)
    # where the middle of the room is too near the edge, the label stays whole in the button
    _, top, _, bottom = label_box(ShapeKind.TRIANGLE, 360, 90, 8.0, 44, 100)
    assert (top, bottom) == (38.0, 86.0)


@pytest.mark.parametrize(
    ("shape", "widest", "middle"),
    [
        # a narrow chevron has its room right of the middle: from its notch to its point
        (ShapeKind.CHEVRON, 44, 150),
        # a line wider than the box of its room, which the notch would cross there, goes further,
        # to where the outline holds it
        (ShapeKind.CHEVRON, 85, 168.75),
        # a line that the box cannot move that far keeps the padding
        (ShapeKind.CHEVRON, 200, 132),
        # an arrow has it left of the middle, in the shaft and half of the head
        (ShapeKind.ARROW, 44, 90),
        # a shape with its room in the middle moves nothing
        (ShapeKind.DIAMOND, 44, 120),
    ],
)
def test_the_label_of_a_shape_is_moved_sideways_into_its_room(
    shape: ShapeKind, widest: int, middle: float
) -> None:
    left, _, right, _ = label_box(shape, 240, 240, 8.0, 45, widest)
    assert (left + right) / 2 == pytest.approx(middle)
    assert right - left == pytest.approx(224)  # as wide as before: the lines wrap alike


def test_only_a_rectangle_and_a_speech_bubble_have_corners_to_round() -> None:
    for shape in ShapeKind:
        made = button_figure(shape, 360, 90, 30, 4)
        if shape in ROUNDED:
            assert made.area == figure(shape, 360, 90, 30, 0, 4).area
            assert made.area != figure(shape, 360, 90, 0, 0, 4).area
        else:
            assert made.area == figure(shape, 360, 90, 0, 0, 4).area
