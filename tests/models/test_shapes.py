"""The outlines of the shapes: closed, clockwise, in their box, turned, and their stroke inside."""

from __future__ import annotations

import math
from itertools import pairwise

import pytest

from bdstyler.models import ShapeElement, ShapeKind
from bdstyler.models.serialization import SerializationError, from_jsonable, to_jsonable
from bdstyler.models.shapes import Point, drawing, outline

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
