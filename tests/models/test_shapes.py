"""The outlines of the shapes: closed, clockwise, in their box, turned, and their stroke inside."""

from __future__ import annotations

import math
from itertools import pairwise

import pytest

from bdstyler.models import ShapeElement, ShapeKind
from bdstyler.models.serialization import SerializationError, from_jsonable, to_jsonable
from bdstyler.models.shapes import ROUNDED, Point, drawing, outline

SIZES = [(300, 260), (80, 400), (900, 90), (40, 40)]


def area(points: list[Point]) -> float:
    """Twice nothing: the area, positive for an outline clockwise on the screen."""
    closed = [*points, points[0]]
    return sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in pairwise(closed)) / 2


def distance(point: Point, points: list[Point]) -> float:
    """From ``point`` to the nearest edge of an outline."""
    (px, py), nearest = point, math.inf
    for (ax, ay), (bx, by) in pairwise([*points, points[0]]):
        dx, dy = bx - ax, by - ay
        along = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
        nearest = min(nearest, math.hypot(px - ax - along * dx, py - ay - along * dy))
    return nearest


@pytest.mark.parametrize("shape", list(ShapeKind))
@pytest.mark.parametrize("rotation", [0, 90, 180, 270])
def test_each_outline_fills_its_box(shape: ShapeKind, rotation: int) -> None:
    for width, height in SIZES:
        points = outline(shape, width, height, radius=12, rotation=rotation)
        xs, ys = [x for x, _ in points], [y for _, y in points]
        assert area(points) > 0
        assert (min(xs), max(xs)) == pytest.approx((0, width), abs=1e-6)
        assert (min(ys), max(ys)) == pytest.approx((0, height), abs=1e-6)


@pytest.mark.parametrize("shape", list(ShapeKind))
def test_the_stroke_stays_inside_the_shape(shape: ShapeKind) -> None:
    for width, height in SIZES:
        points = outline(shape, width, height, radius=20)
        for stroke in (2, 9, 500):
            color, ring = drawing(shape, width, height, 20, 0, stroke)
            outer, inner = (list(part) for part in ring)
            assert outer == points
            thickness = min(stroke, *(distance(p, points) for p in inner)) if inner else 0
            for part in (list(color), inner[::-1]):
                assert area(part) > 0  # not turned inside out
                assert all(distance(p, points) >= min(thickness / 2, 1) - 1e-6 for p in part)
                assert all(0 <= x <= width and 0 <= y <= height for x, y in part)


#: Sizes that the model accepts, ordinary, tiny and stretched to its limit. Among them, those for
#: which the speech bubble had no outline: 126 × 280 with a radius of 40 (the new bubble of the
#: editor, made narrower), 3 × 7 with a radius of 1.
ANY_SIZE = sorted(
    {
        *((w, h) for w in (1, 2, 3, 7, 40, 126, 300, 1920) for h in (1, 2, 7, 40, 280, 1080)),
        *((width, 280) for width in range(100, 141)),
        *((420, height) for height in range(60, 101)),
        *((1, 5000), (5000, 1), (3, 1_000_000), (1_000_000, 3), (1_000_000, 1_000_000)),
    }
)


@pytest.mark.parametrize("shape", list(ShapeKind))
def test_a_shape_of_any_size_has_an_outline(shape: ShapeKind) -> None:
    for width, height in ANY_SIZE:
        for radius in (0, 1, 40, 1_000_000) if shape in ROUNDED else (0, 40):
            for rotation in (0, 90):
                points = outline(shape, width, height, radius=radius, rotation=rotation)
                where = f"{shape.value} {width} × {height}, radius {radius}, turned {rotation}"
                assert len(points) >= 3, where
                assert all(math.isfinite(x) and math.isfinite(y) for x, y in points), where
                assert all(-1e-6 <= x <= width + 1e-6 for x, _ in points), where
                assert all(-1e-6 <= y <= height + 1e-6 for _, y in points), where
                assert area(points) > 0, where
            if max(width, height) <= 5000:  # the editor and the disc: with and without a stroke
                for stroke in (0, 4):
                    color, _ring = drawing(shape, width, height, radius, 0, stroke)
                    assert len(color) >= 3, (shape, width, height, radius, stroke)


def test_the_tail_of_a_speech_bubble_goes_into_its_bottom_edge() -> None:
    """Between its two bottom corners, round or square, whatever the size does to the radius."""
    for width, height, radius in ((420, 280, 40), (126, 280, 40), (3, 7, 1), (300, 200, 0)):
        points = outline(ShapeKind.SPEECH_BUBBLE, width, height, radius=radius)
        tip = max(range(len(points)), key=lambda index: points[index][1])
        (left, bottom), (x, y), (right, _) = points[tip + 1], points[tip], points[tip - 1]
        assert y == height and bottom == pytest.approx(height * 0.78)
        assert 0 < x < left < right < width
        body = [point for point in points if point[1] <= bottom + 1e-6]
        assert area(body) > 0 and max(py for _, py in body) == pytest.approx(bottom)


def test_no_stroke_no_ring() -> None:
    color, ring = drawing(ShapeKind.STAR, 300, 280)
    assert ring == () and list(color) == outline(ShapeKind.STAR, 300, 280)


def test_turned_a_half_turn_the_point_goes_down() -> None:
    assert outline(ShapeKind.TRIANGLE, 100, 80)[0] == (50, 0)
    assert outline(ShapeKind.TRIANGLE, 100, 80, rotation=180)[0] == (50, 80)
    assert outline(ShapeKind.TRIANGLE, 100, 80, rotation=90)[0] == (100, 40)
    assert outline(ShapeKind.TRIANGLE, 100, 80, rotation=270)[0] == (0, 40)


def test_a_shape_is_saved_with_its_rotation() -> None:
    element = ShapeElement(shape=ShapeKind.SPEECH_BUBBLE, corner_radius=30, rotation=90)
    data = to_jsonable(element)
    assert (data["shape"], data["rotation"]) == ("speech_bubble", 90)
    assert from_jsonable(ShapeElement, data) == element
    del data["rotation"]  # written by an earlier version
    assert from_jsonable(ShapeElement, data).rotation == 0


def test_only_quarter_turns() -> None:
    with pytest.raises(ValueError, match="rotation"):
        ShapeElement(rotation=45)
    data = to_jsonable(ShapeElement())
    data["rotation"] = 360
    with pytest.raises(SerializationError, match="rotation"):
        from_jsonable(ShapeElement, data)
