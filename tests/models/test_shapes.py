"""The outlines of the shapes: closed, clockwise, in their box, turned, and their stroke inside;
then the same shapes turned by any angle about the centre of their box, and the stroke of a box,
which is as wide as asked.
"""

from __future__ import annotations

import math
from itertools import pairwise

import pytest

from bdstyler.models import Rect, ShapeElement, ShapeKind
from bdstyler.models.base import STROKE_LIMIT
from bdstyler.models.serialization import SerializationError, from_jsonable, to_jsonable
from bdstyler.models.shapes import (
    ROUNDED,
    Point,
    box_drawing,
    box_outline,
    box_stroke_fits,
    corners,
    drawing,
    extent,
    figure,
    outline,
    quarter_box,
    turned,
    unturned,
)

SIZES = [(300, 260), (80, 400), (900, 90), (40, 40)]
#: Boxes whose sides differ by an odd number: turned a quarter turn, their centre is between pixels.
ODD_SIZES = [(301, 100), (80, 401), (1, 8)]
#: The shapes drawn as a pen draws a box; the others are polygons.
BOXES = [ShapeKind.RECTANGLE, ShapeKind.ELLIPSE]
POLYGONS = [kind for kind in ShapeKind if kind not in BOXES]
QUARTER_TURNS = [0, 90, 180, 270]
OTHER_ANGLES = [1, 30, 45, 133, 271, 359]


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


def test_a_shape_turns_by_any_angle_short_of_a_full_turn() -> None:
    for rotation in (0, 45, 90, 359):
        assert ShapeElement(rotation=rotation).rotation == rotation
    for rotation in (360, -1):
        with pytest.raises(ValueError, match=r"ShapeElement\.rotation : valeur .* hors limites"):
            ShapeElement(rotation=rotation)
        data = to_jsonable(ShapeElement())
        data["rotation"] = rotation
        with pytest.raises(SerializationError, match="rotation"):
            from_jsonable(ShapeElement, data)


# --------------------------------------------------------------------------- #
# Turned by any angle
# --------------------------------------------------------------------------- #
def inside(points: tuple[Point, ...], box: Rect) -> bool:
    return all(
        box.x - 1e-6 <= x <= box.right + 1e-6 and box.y - 1e-6 <= y <= box.bottom + 1e-6
        for x, y in points
    )


def moved(points: tuple[Point, ...], dx: float, dy: float) -> tuple[Point, ...]:
    return tuple((x + dx, y + dy) for x, y in points)


def bounds(points: tuple[Point, ...] | list[Point]) -> tuple[float, float, float, float]:
    """The left, the top, the right and the bottom of what holds ``points``."""
    xs, ys = [x for x, _ in points], [y for _, y in points]
    return min(xs), min(ys), max(xs), max(ys)


def within_the_turned_box(
    points: tuple[Point, ...], width: float, height: float, rotation: int
) -> bool:
    """Whether ``points`` are in what holds the corners of a ``width`` × ``height`` box turned
    ``rotation`` degrees: a turned shape goes beyond its extent, never beyond these.
    """
    left, top, right, bottom = bounds(corners(width, height, rotation))
    return all(
        left - 1e-6 <= x <= right + 1e-6 and top - 1e-6 <= y <= bottom + 1e-6 for x, y in points
    )


def test_a_box_turned_a_quarter_turn_lands_on_whole_pixels() -> None:
    assert quarter_box(300, 100, 0) == quarter_box(300, 100, 180) == (300, 100, 0, 0)
    assert quarter_box(300, 100, 90) == quarter_box(300, 100, 270) == (100, 300, 100, -100)
    assert quarter_box(40, 40, 90) == (40, 40, 0, 0)
    # An odd difference: the centre would be between two pixels, it moves half a pixel up and left.
    assert quarter_box(301, 100, 90) == (100, 301, 100, -101)
    assert quarter_box(100, 301, 270) == (301, 100, -101, 100)
    assert all(type(value) is int for value in quarter_box(301, 100, 90))


def test_the_extent_of_a_quarter_turn_is_exact() -> None:
    rect = Rect(10, 20, 300, 100)
    assert extent(rect, 0) is rect and extent(rect, 180) is rect
    assert extent(rect, 90) == extent(rect, 270) == Rect(110, -80, 100, 300)
    assert extent(Rect(10, 20, 301, 100), 90) == Rect(110, -81, 100, 301)
    assert extent(Rect(10, 20, 100, 301), 270) == Rect(-91, 120, 301, 100)
    assert extent(Rect(-5, 7, 40, 40), 90) == Rect(-5, 7, 40, 40)


@pytest.mark.parametrize("rotation", OTHER_ANGLES)
def test_at_any_other_angle_the_extent_is_the_box_itself(rotation: int) -> None:
    """The box of a shape does not turn with it: the shape is placed by it, and goes beyond it."""
    for width, height in [*SIZES, *ODD_SIZES]:
        rect = Rect(-40, 25, width, height)
        assert extent(rect, rotation) is rect


def test_a_square_standing_on_a_corner_goes_beyond_its_extent() -> None:
    half = 50 * math.sqrt(2)  # 70.7…: from the centre to a corner
    rect = Rect(0, 0, 100, 100)
    assert extent(rect, 45) is rect
    assert bounds(corners(100, 100, 45)) == pytest.approx(
        (50 - half, 50 - half, 50 + half, 50 + half)
    )
    # A band as wide as its menu, tilted by one degree, is still placed inside it.
    band = Rect(0, 500, 1920, 80)
    assert Rect(0, 0, 1920, 1080).contains(extent(band, 1))


@pytest.mark.parametrize("rotation", [*QUARTER_TURNS, *OTHER_ANGLES])
def test_the_box_of_an_extent_is_the_one_it_came_from(rotation: int) -> None:
    """Odd or even, lying or standing: a shape placed by an extent has that very extent, and the
    box of a shape is found again from its extent.
    """
    for width, height in [*SIZES, *ODD_SIZES, (100, 301), (8, 1), (2, 1), (1, 1)]:
        for x, y in ((-40, 25), (0, 0), (7, -8)):
            rect = Rect(x, y, width, height)
            assert unturned(extent(rect, rotation), rotation) == rect
            assert extent(unturned(rect, rotation), rotation) == rect


def test_the_box_of_a_shape_placed_by_an_extent() -> None:
    standing = Rect(110, -81, 100, 301)
    assert unturned(standing, 0) is standing and unturned(standing, 180) is standing
    assert unturned(standing, 33) is standing
    assert unturned(standing, 90) == unturned(standing, 270) == Rect(10, 20, 301, 100)
    assert unturned(Rect(-91, 120, 301, 100), 270) == Rect(10, 20, 100, 301)
    assert unturned(Rect(-5, 7, 40, 40), 90) == Rect(-5, 7, 40, 40)


def test_a_shape_turned_at_the_limit_of_the_coordinates_still_has_an_extent() -> None:
    """A rectangle holds no more than a million pixels each way: the extent is cut there rather
    than refused, far from any menu, and so is the box found from an extent.
    """
    limit = 1_000_000
    assert extent(Rect(limit, 0, limit, 1), 90) == Rect(limit, -500_000, 500_000, limit)
    assert extent(Rect(-limit, 0, 1, limit), 270) == Rect(-limit, 499_999, 500_000, 1)
    whole = Rect(-limit, -limit, limit, limit)
    assert extent(whole, 45) is whole and extent(whole, 90) == whole
    assert unturned(Rect(limit, 0, limit, 1), 90) == Rect(limit, -499_999, 500_001, limit)
    assert unturned(Rect(-limit, 0, 1, limit), 270) == Rect(-limit, 500_000, 500_001, 1)


def test_the_corners_of_a_turned_box_in_the_order_they_had() -> None:
    assert corners(100, 80, 0) == ((0, 0), (100, 0), (100, 80), (0, 80))
    assert corners(100, 80, 90) == ((90, -10), (90, 90), (10, 90), (10, -10))
    assert corners(100, 80, 180) == ((100, 80), (0, 80), (0, 0), (100, 0))
    assert corners(100, 80, 270) == ((10, 90), (10, -10), (90, -10), (90, 90))
    # A square on a corner: its top left corner is at the top, then clockwise.
    half = 50 * math.sqrt(2)
    turned_square = corners(100, 100, 45)
    expected = ((50, 50 - half), (50 + half, 50), (50, 50 + half), (50 - half, 50))
    for corner, where in zip(turned_square, expected, strict=True):
        assert corner == pytest.approx(where)


@pytest.mark.parametrize("rotation", [90, 270])
def test_the_corners_of_a_quarter_turn_are_those_of_its_whole_pixel_box(rotation: int) -> None:
    for width, height in [*SIZES, *ODD_SIZES]:
        own_width, own_height, ox, oy = quarter_box(width, height, rotation)
        assert set(corners(width, height, rotation)) == {
            (ox, oy),
            (ox + own_width, oy),
            (ox + own_width, oy + own_height),
            (ox, oy + own_height),
        }


def test_points_turn_clockwise_on_the_screen() -> None:
    right = [(100.0, 40.0)]  # at the right of the centre of a 100 × 80 box
    assert turned(right, 100, 80, 0) == right
    assert turned(right, 100, 80, 90) == [(50, 90)]  # down: y grows downwards
    assert turned(right, 100, 80, 180) == [(0, 40)]
    assert turned(right, 100, 80, 270) == [(50, -10)]
    [(x, y)] = turned(right, 100, 80, 45)
    assert (x, y) == pytest.approx((50 + 50 * math.sqrt(0.5), 40 + 50 * math.sqrt(0.5)))
    assert turned([(50.0, 40.0)], 100, 80, 77) == [pytest.approx((50, 40))]  # the centre stays


@pytest.mark.parametrize("shape", list(ShapeKind))
def test_turned_points_keep_their_distances_and_their_way_round(shape: ShapeKind) -> None:
    for width, height in SIZES:
        points = outline(shape, width, height, radius=12)
        centre = (width / 2, height / 2)
        for rotation in OTHER_ANGLES:
            there = turned(points, width, height, rotation)
            assert area(there) == pytest.approx(area(points))
            for before, after in zip(points, there, strict=True):
                assert math.dist(after, centre) == pytest.approx(math.dist(before, centre))


@pytest.mark.parametrize("shape", POLYGONS)
@pytest.mark.parametrize("rotation", QUARTER_TURNS)
def test_points_turned_a_quarter_turn_are_on_the_outline_made_that_way(
    shape: ShapeKind, rotation: int
) -> None:
    """Where a point of the shape goes and where the turned shape is drawn are one answer."""
    for width, height in [*SIZES, *ODD_SIZES]:
        upright = outline(shape, width, height, radius=12)
        made = figure(shape, width, height, 12, rotation)
        assert turned(upright, width, height, rotation) == list(made.outer)


def test_the_edge_of_a_box_with_square_or_round_corners() -> None:
    square = [(100, 80), (0, 80), (0, 0), (100, 0)]  # clockwise from the bottom right corner
    assert box_outline(0, 0, 100, 80, 0) == [corner for corner in square for _ in range(2)]
    # Moved outwards, a square corner is cut, as the pen of Qt cuts it.
    cut = box_outline(0, 0, 100, 80, 0, 5)
    expected = [(105, 80), (100, 85), (0, 85), (-5, 80), (-5, 0), (0, -5), (100, -5), (105, 0)]
    for point, where in zip(cut, expected, strict=True):
        assert point == pytest.approx(where)
    for radius in (12, 1000, math.inf):
        points = box_outline(0, 0, 100, 80, radius)
        xs, ys = [x for x, _ in points], [y for _, y in points]
        assert area(points) > 0
        assert (min(xs), max(xs), min(ys), max(ys)) == pytest.approx((0, 100, 0, 80))
    ellipse = box_outline(0, 0, 100, 80, math.inf)
    assert all(((x - 50) / 50) ** 2 + ((y - 40) / 40) ** 2 == pytest.approx(1) for x, y in ellipse)


def test_a_box_the_wrong_way_round_one_way_only_keeps_the_chords_that_it_had() -> None:
    """The sign of a video with room one way only is such a box: its picture is not to change."""
    for reversed_box in ((40, 0, 0, 12), (0, 12, 40, 0), (300, 0, 0, 12), (0, 12, 300, 0)):
        assert len(box_outline(*reversed_box, 6)) == len(box_outline(0, 0, 40, 12, 6))


def test_a_box_the_wrong_way_round_is_rounded_by_its_negative_sides() -> None:
    """As the painter of Qt rounds it, whatever radius was asked for: wrong both ways, the box is
    the ellipse that it would hold the right way round; wrong one way, it has the tips of that
    ellipse along that way.
    """

    def in_order(points: list[Point]) -> list[Point]:
        return sorted(points, key=lambda point: (round(point[0], 6), round(point[1], 6)))

    ellipse = in_order(box_outline(2, 2, 10, 8, math.inf))
    for radius in (0, 6, math.inf):
        both = in_order(box_outline(10, 8, 2, 2, radius))
        assert len(both) == len(ellipse)
        for point, where in zip(both, ellipse, strict=True):
            assert point == pytest.approx(where)
    across = box_outline(10, 0, 2, 40, 6)  # its right side before its left one: 8 wide, 40 high
    assert bounds(across) == pytest.approx((2, 0, 10, 40))
    tip = [(x, y) for x, y in across if y < 6]
    assert all(((x - 6) / 4) ** 2 + ((y - 6) / 6) ** 2 == pytest.approx(1) for x, y in tip)
    down = box_outline(0, 10, 40, 2, 6)  # its bottom above its top
    assert bounds(down) == pytest.approx((0, 2, 40, 10))


@pytest.mark.parametrize("shape", BOXES)
def test_the_figure_of_a_box_is_what_a_pen_draws(shape: ShapeKind) -> None:
    """The color up to the middle of the stroke, the stroke half on each side of it: the very
    outlines that the renderer of the Android application fills for a rectangle.
    """
    for width, height in SIZES:
        for radius, stroke in ((0, 0), (12, 0), (0, 9), (30, 18), (500, 4)):
            corner = math.inf if shape is ShapeKind.ELLIPSE else radius
            half = stroke / 2
            edge = (half, half, width - half, height - half)
            made = figure(shape, width, height, radius, 0, stroke)
            assert list(made.area) == box_outline(*edge, corner)
            if stroke:
                outer, inner = made.ring
                assert list(outer) == box_outline(*edge, corner, half)
                assert list(inner) == box_outline(*edge, corner, -half)[::-1]
                assert made.outer == outer
            else:
                assert made.ring == () and made.outer == made.area
            xs, ys = [x for x, _ in made.outer], [y for _, y in made.outer]
            assert (min(xs), max(xs)) == pytest.approx((0, width), abs=1e-6)
            assert (min(ys), max(ys)) == pytest.approx((0, height), abs=1e-6)


@pytest.mark.parametrize("shape", POLYGONS)
def test_the_figure_of_a_polygon_is_its_drawing(shape: ShapeKind) -> None:
    for width, height in SIZES:
        points = tuple(outline(shape, width, height, radius=20))
        assert figure(shape, width, height, 20) == (points, (), points)
        for stroke in (2, 9, 500):
            color, ring = drawing(shape, width, height, 20, 0, stroke)
            assert figure(shape, width, height, 20, 0, stroke) == (color, ring, points)


@pytest.mark.parametrize("shape", list(ShapeKind))
def test_the_stroke_of_a_figure_is_inside_its_silhouette(shape: ShapeKind) -> None:
    for width, height in SIZES:
        for stroke in (2, 9):
            made = figure(shape, width, height, 20, 0, stroke)
            outer, inner = made.ring
            assert outer == made.outer
            # The arcs of a box end where the next one starts, and are made of chords: at the tips
            # of a flat ellipse, the color comes a few hundredths nearer to the edge than asked.
            edge = [point for point, next_ in pairwise([*outer, outer[0]]) if point != next_]
            for part in (made.area, inner[::-1]):
                assert area(list(part)) > 0  # not turned inside out
                assert inside(part, Rect(0, 0, width, height))
                assert all(distance(p, edge) >= 0.95 * min(stroke / 2, 1) for p in part)


@pytest.mark.parametrize("shape", POLYGONS)
@pytest.mark.parametrize("rotation", QUARTER_TURNS)
def test_at_a_quarter_turn_the_figure_is_the_drawing_in_the_turned_box(
    shape: ShapeKind, rotation: int
) -> None:
    """The same points, to the last bit, moved by whole pixels: a quarter turn is as sharp as no
    turn at all.
    """
    for width, height in [*SIZES, *ODD_SIZES]:
        own_width, own_height, ox, oy = quarter_box(width, height, rotation)
        for stroke in (0, 9):
            color, ring = drawing(shape, own_width, own_height, 12, rotation, stroke)
            made = figure(shape, width, height, 12, rotation, stroke)
            assert made.area == moved(color, ox, oy)
            assert made.ring == tuple(moved(part, ox, oy) for part in ring)
            assert made.outer == moved(ring[0] if ring else color, ox, oy)
            assert inside(made.outer, extent(Rect(0, 0, width, height), rotation))


@pytest.mark.parametrize("shape", BOXES)
@pytest.mark.parametrize("stroke", [6, 150, 1000])
def test_a_box_turned_a_quarter_turn_is_the_box_of_the_turned_size(
    shape: ShapeKind, stroke: int
) -> None:
    for width, height in [*SIZES, *ODD_SIZES]:
        upright = figure(shape, width, height, 12, 0, stroke)
        assert figure(shape, width, height, 12, 180, stroke) == upright
        for rotation in (90, 270):
            own_width, own_height, ox, oy = quarter_box(width, height, rotation)
            lying = figure(shape, own_width, own_height, 12, 0, stroke)
            made = figure(shape, width, height, 12, rotation, stroke)
            assert made.area == moved(lying.area, ox, oy)
            assert made.ring == tuple(moved(part, ox, oy) for part in lying.ring)
            assert made.outer == made.ring[0]


@pytest.mark.parametrize("shape", list(ShapeKind))
def test_at_any_other_angle_the_figure_is_the_upright_one_turned(shape: ShapeKind) -> None:
    for width, height in SIZES:
        upright = figure(shape, width, height, 12, 0, 9)
        for rotation in OTHER_ANGLES:
            made = figure(shape, width, height, 12, rotation, 9)
            assert list(made.area) == turned(upright.area, width, height, rotation)
            assert [list(part) for part in made.ring] == [
                turned(part, width, height, rotation) for part in upright.ring
            ]
            assert made.outer == made.ring[0]
            # Neither stretched nor turned inside out, and within what holds the turned box.
            for part, was in zip(
                (made.area, made.outer, made.ring[1][::-1]),
                (upright.area, upright.outer, upright.ring[1][::-1]),
                strict=True,
            ):
                assert area(list(part)) > 0
                assert area(list(part)) == pytest.approx(area(list(was)))
            assert within_the_turned_box(made.outer, width, height, rotation)


@pytest.mark.parametrize("shape", [ShapeKind.STAR, ShapeKind.ARROW])
def test_a_turn_of_more_than_a_full_one_is_what_is_left_of_it(shape: ShapeKind) -> None:
    assert figure(shape, 300, 100, 0, 393, 9) == figure(shape, 300, 100, 0, 33, 9)
    assert figure(shape, 300, 100, 0, 450, 9) == figure(shape, 300, 100, 0, 90, 9)
    assert figure(shape, 300, 100, 0, -90, 9) == figure(shape, 300, 100, 0, 270, 9)
    assert figure(shape, 300, 100, 0, 360, 9) == figure(shape, 300, 100, 0, 0, 9)


@pytest.mark.parametrize("shape", POLYGONS)
def test_a_stroke_wider_than_a_polygon_still_gives_a_figure(shape: ShapeKind) -> None:
    """The model allows a stroke of 1000 pixels on a shape of one: it stays inside the shape."""
    for width, height in ((10, 10), (10, 40), (300, 2), (1, 1)):
        for rotation in (0, 90, 33):
            made = figure(shape, width, height, 0, rotation, STROKE_LIMIT)
            points = [*made.area, *made.outer, *(point for part in made.ring for point in part)]
            assert len(made.outer) >= 3
            assert all(math.isfinite(x) and math.isfinite(y) for x, y in points)
            assert within_the_turned_box(made.outer, width, height, rotation)


# --------------------------------------------------------------------------- #
# The stroke of a rectangle or an ellipse, wider than the box
# --------------------------------------------------------------------------- #
#: Corners: square, round, as round as can be, and the ellipse.
CORNERS = [0, 7, 1000, math.inf]


def convex(edge: tuple[Point, ...] | list[Point]) -> bool:
    """Whether an outline always turns the same way: one that crossed itself would not."""
    points = [point for point, next_ in pairwise([*edge, edge[0]]) if point != next_]
    turns = set()
    for index in range(len(points)):
        (ax, ay), (bx, by), (cx, cy) = points[index - 2], points[index - 1], points[index]
        cross = (bx - ax) * (cy - by) - (by - ay) * (cx - bx)
        if abs(cross) > 1e-9:
            turns.add(cross > 0)
    return len(turns) == 1


def test_a_stroke_wider_than_a_box_comes_out_of_it() -> None:
    """The pen follows the middle of the stroke: on a band 4 pixels high, the middles of a stroke
    of 10 are 6 pixels apart the other way round, and the stroke covers 16 rows, 6 above the band
    and 6 below.
    """
    color, ring = box_drawing(0, 0, 400, 4, 0, 10)
    assert bounds(color) == (5, -1, 395, 5)
    assert len(ring) == 1  # nothing is left inside the pen
    assert bounds(ring[0]) == pytest.approx((0, -6, 400, 10))
    made = figure(ShapeKind.RECTANGLE, 400, 4, 0, 0, 10)
    assert (
        made.area == tuple(color) and made.ring == (tuple(ring[0]),) and made.outer == made.ring[0]
    )
    # Wider than both sides: it comes out all round, by what it has too much.
    color, ring = box_drawing(0, 0, 30, 20, 0, 100)
    assert bounds(color) == (-20, -30, 50, 50)
    assert bounds(ring[0]) == pytest.approx((-70, -80, 100, 100))


@pytest.mark.parametrize("radius", CORNERS)
def test_a_box_drawn_from_another_corner_is_the_same_one_moved(radius: float) -> None:
    for stroke in (0, 6, 20, 21, 100):
        color, ring = box_drawing(0, 0, 60, 20, radius, stroke)
        there, ring_there = box_drawing(128, 64, 188, 84, radius, stroke)
        assert len(ring_there) == len(ring)
        for part, was in zip((there, *ring_there), (color, *ring), strict=True):
            assert part == [pytest.approx((x + 128, y + 64)) for x, y in was]


@pytest.mark.parametrize("radius", CORNERS)
def test_no_stroke_is_too_wide_for_a_box(radius: float) -> None:
    """From one pixel and up to the widest stroke of the model: outlines that never cross
    themselves, as far out as the pen goes.
    """
    sizes = (1, 2, 3, 4, 7, 20, 60, 301)
    strokes = (1, 2, 3, 4, 5, 8, 19, 20, 21, 59, 60, 61, 120, 301, 302, 999, STROKE_LIMIT)
    for width in sizes:
        for height in sizes:
            for stroke in strokes:
                color, ring = box_drawing(0, 0, width, height, radius, stroke)
                half = stroke / 2
                left, right = sorted((half, width - half))
                top, bottom = sorted((half, height - half))
                assert bounds(color) == pytest.approx((left, top, right, bottom))
                points = [*color, *(point for part in ring for point in part)]
                assert all(math.isfinite(x) and math.isfinite(y) for x, y in points)
                if left == right and top == bottom:
                    assert ring == []  # the pen goes nowhere
                    continue
                # Along a line, the pen has flat ends.
                across = 0 if top == bottom and left != right else half
                down = 0 if left == right and top != bottom else half
                reached = (left - across, top - down, right + across, bottom + down)
                assert bounds(ring[0]) == pytest.approx(reached)
                assert convex(ring[0]) and area(ring[0]) > 0
                if left != right and top != bottom:
                    assert convex(color) and area(color) > 0


def test_a_stroke_as_wide_as_a_side_is_a_line_with_flat_ends() -> None:
    """The pen goes along the line and back: the outline of the line comes twice, the same way
    round, and what it covers adds up as under Qt.
    """
    for radius in CORNERS:
        color, ring = box_drawing(0, 0, 60, 24, radius, 24)
        assert area(color) == pytest.approx(0)  # no room for the color
        there, back = ring
        assert there == back and bounds(there) == (12, 0, 48, 24)
        assert area(there) == pytest.approx(36 * 24)  # a rectangle
        # As wide as both: no line to go along, and nothing drawn.
        assert box_drawing(0, 0, 24, 24, radius, 24)[1] == []
        # As wide as the longer side: the line goes the other way, out of the box.
        _color, ring = box_drawing(0, 0, 60, 24, radius, 60)
        there, back = ring
        assert there == back and bounds(there) == (0, -6, 60, 30)


def test_the_inner_edge_of_a_stroke_is_kept_as_under_the_pen_of_qt() -> None:
    """With square corners, a pen wider than half a side meets itself, and covers what it goes
    round. With round ones its inner edge comes out on the far side, and its outline is kept:
    turned over one way, it goes round the way the outer one does, and Qt counts what it holds
    once more; turned over both ways, it leaves an inside again. Edges that just meet leave
    nothing.
    """
    for radius in CORNERS:
        beyond = 1 if radius == 0 else 2
        assert len(box_drawing(0, 0, 200, 40, radius, 19)[1]) == 2  # a ring
        assert len(box_drawing(0, 0, 200, 40, radius, 20)[1]) == 1  # half the height: they meet
        assert len(box_drawing(0, 0, 200, 40, radius, 25)[1]) == beyond  # wider than half of it
        assert len(box_drawing(0, 0, 200, 40, radius, 50)[1]) == beyond  # wider than the height
        assert len(box_drawing(0, 0, 200, 40, radius, 150)[1]) == beyond  # than half of both sides
        assert len(box_drawing(0, 0, 200, 40, radius, 300)[1]) == beyond  # than both sides
    outer, inner = box_drawing(0, 0, 200, 40, math.inf, 25)[1]
    assert area(outer) > area(inner) > 0
    outer, inner = box_drawing(0, 0, 200, 40, math.inf, 300)[1]
    assert area(outer) > 0 > area(inner)


def test_a_stroke_that_fits_is_told_from_one_that_takes_a_pen() -> None:
    assert box_stroke_fits(300, 100, 0, 0) and box_stroke_fits(300, 100, 12, 0)
    for radius in CORNERS:
        assert box_stroke_fits(300, 100, radius, 20)
        # As wide as a side, or wider.
        assert box_stroke_fits(300, 100, radius, 99) == (radius == 0)
        assert not box_stroke_fits(300, 100, radius, 100)
        assert not box_stroke_fits(100, 300, radius, 101)
        assert not box_stroke_fits(1, 1, radius, 1)
    # Square corners: wider than half of both sides is not enough to leave a hole.
    assert box_stroke_fits(40, 40, 0, 21) and box_stroke_fits(40, 40, 0, 26)
    assert not box_stroke_fits(40, 40, 0, 27)
    assert box_stroke_fits(90, 60, 0, 50) and not box_stroke_fits(90, 60, 0, 51)
    assert box_stroke_fits(300, 40, 0, 39)  # one way only: the pen covers it, and so do the edges
    # Round corners: the flatter and the further moved, the sooner.
    assert box_stroke_fits(300, 40, math.inf, 14) and not box_stroke_fits(300, 40, math.inf, 15)
    assert box_stroke_fits(40, 300, math.inf, 14) and not box_stroke_fits(40, 300, math.inf, 15)
    assert box_stroke_fits(300, 100, math.inf, 51) and not box_stroke_fits(300, 100, math.inf, 52)
    assert box_stroke_fits(400, 90, 1000, 39) and not box_stroke_fits(400, 90, 1000, 40)
    assert box_stroke_fits(400, 90, 12, 72) and not box_stroke_fits(400, 90, 12, 73)
    assert box_stroke_fits(200, 200, 2, 26) and not box_stroke_fits(200, 200, 2, 27)
    assert box_stroke_fits(200, 200, 100, 150)  # a circle: as many points as it takes


@pytest.mark.parametrize("radius", CORNERS[1:])
def test_a_stroke_that_fits_has_the_points_of_its_middle(radius: float) -> None:
    """Its edges are its middle moved point by point: what a renderer draws by itself, when it
    does not ask for these outlines.
    """
    for width, height in SIZES:
        for stroke in (1, 4, 9, 14, 19):
            assert box_stroke_fits(width, height, radius, stroke)
            half = stroke / 2
            edge = (half, half, width - half, height - half)
            color, (outer, inner) = box_drawing(0, 0, width, height, radius, stroke)
            assert color == box_outline(*edge, radius)
            assert outer == box_outline(*edge, radius, half)
            assert inner == box_outline(*edge, radius, -half)[::-1]


@pytest.mark.parametrize("radius", CORNERS[1:])
def test_the_edges_of_a_stroke_are_never_far_from_those_of_the_pen(radius: float) -> None:
    """Moved far, the edge of a round corner has more points than the corner: with those of the
    corner alone, the end of a flat ellipse under a wide stroke would be a point, some pixels
    short of the round end that the pen draws.
    """
    for width, height in [(300, 40), (40, 300), (200, 200), (400, 90)]:
        for stroke in (2, 15, 30, min(width, height) - 1):
            half = stroke / 2
            edge = (half, half, width - half, height - half)
            rx, ry = min(radius, (width - stroke) / 2), min(radius, (height - stroke) / 2)
            _color, ring = box_drawing(0, 0, width, height, radius, stroke)
            for part, away in zip(ring, (half, -half), strict=False):
                outline = [point for point, after in pairwise([*part, part[0]]) if point != after]
                true = moved_edge(*edge, rx, ry, away)
                assert max(distance(point, outline) for point in true) < 0.3


def moved_edge(
    left: float, top: float, right: float, bottom: float, rx: float, ry: float, away: float
) -> list[Point]:
    """Points of the edge of a box whose corners have these radii, each one moved ``away`` at
    right angles to the edge: as many where the edge turns fast as where it turns slowly.
    """
    points = []
    centres = [(right - rx, bottom - ry), (left + rx, bottom - ry), (left + rx, top + ry)]
    for quarter, (x, y) in enumerate([*centres, (right - rx, top + ry)]):
        for step in range(41):
            way = (quarter + step / 40) * math.pi / 2  # where the edge faces
            angle = math.atan2(ry * math.sin(way), rx * math.cos(way))
            on_edge = x + rx * math.cos(angle), y + ry * math.sin(angle)
            points.append((on_edge[0] + away * math.cos(way), on_edge[1] + away * math.sin(way)))
    return points


@pytest.mark.parametrize("shape", BOXES)
def test_the_figure_of_a_box_has_the_stroke_that_was_asked(shape: ShapeKind) -> None:
    corner = math.inf if shape is ShapeKind.ELLIPSE else 12
    for width, height in ((10, 10), (10, 40), (300, 2), (1, 1), (400, 4)):
        for stroke in (3, 10, 150, STROKE_LIMIT):
            color, ring = box_drawing(0, 0, width, height, corner, stroke)
            made = figure(shape, width, height, 12, 0, stroke)
            assert made.area == tuple(color)
            assert made.ring == tuple(tuple(part) for part in ring)
            assert made.outer == (made.ring[0] if ring else made.area)
            # Turned, it is that figure turned: as far from the centre, and never inside out.
            leaning = figure(shape, width, height, 12, 33, stroke)
            centre = (width / 2, height / 2)
            for part, was in zip(
                (leaning.area, *leaning.ring), (made.area, *made.ring), strict=True
            ):
                assert len(part) == len(was)
                assert area(list(part)) == pytest.approx(area(list(was)))
                for after, before in zip(part, was, strict=True):
                    assert math.dist(after, centre) == pytest.approx(math.dist(before, centre))
