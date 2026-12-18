"""The stroke of a rectangle or an ellipse that takes a pen: as wide as a side of its box or wider,
or too wide for its corners. Drawn without Qt as the pen of Qt draws it, alone and under a
gradient; and a stroke that fits well, drawn as it always was.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from bdstyler.core import effects
from bdstyler.models import (
    Button,
    ButtonState,
    ButtonStyle,
    Rect,
    ShapeElement,
    ShapeKind,
    StateStyle,
)
from bdstyler.raster import menus
from bdstyler.raster.canvas import RGBA, Canvas, Polygon

from .test_menu_effects import same_shapes
from .test_menus import Pair, box, difference, draw, project_with

ELLIPSE = ShapeKind.ELLIPSE
#: Square corners, and a stroke wider than a side of the box, than both, than a box of one pixel.
SQUARE: list[dict[str, Any]] = [
    {"rect": Rect(100, 100, 400, 4), "stroke_width": 10},
    {"rect": Rect(700, 150, 30, 20), "stroke_width": 100},
    {"rect": Rect(1000, 80, 20, 200), "stroke_width": 21},
    {"rect": Rect(1300, 150, 1, 1), "stroke_width": 60},
    {"rect": Rect(1500, 100, 300, 40), "stroke_width": 41},
]
#: The same with round corners, and ellipses.
ROUND: list[dict[str, Any]] = [
    {"rect": Rect(100, 150, 300, 40), "stroke_width": 60, "corner_radius": 12},
    {"rect": Rect(600, 150, 60, 40), "stroke_width": 100, "corner_radius": 20},
    {"rect": Rect(900, 150, 200, 60), "stroke_width": 80, "corner_radius": 1000},
    {"shape": ELLIPSE, "rect": Rect(1300, 150, 300, 20), "stroke_width": 30},
    {"shape": ELLIPSE, "rect": Rect(200, 500, 40, 30), "stroke_width": 100},
    {"shape": ELLIPSE, "rect": Rect(600, 500, 120, 80), "stroke_width": 200},
    {"shape": ELLIPSE, "rect": Rect(1100, 500, 60, 20), "stroke_width": 61},
    {"shape": ELLIPSE, "rect": Rect(1500, 500, 50, 50), "stroke_width": 120},
    {"shape": ELLIPSE, "rect": Rect(1700, 300, 2, 200), "stroke_width": 3},
]
#: Square corners and a stroke that stays in the box, but so wide that its inner edges, each one
#: gone past the one opposite, would leave a hole between them: three times the stroke is more
#: than the two sides together. The pen leaves none.
CROSSED: list[dict[str, Any]] = [
    {"rect": Rect(100, 100, 40, 40), "stroke_width": 30},
    {"rect": Rect(300, 100, 90, 60), "stroke_width": 55},
    {"rect": Rect(600, 100, 100, 70), "stroke_width": 69},
    {"rect": Rect(900, 100, 61, 60), "stroke_width": 41},  # the smallest hole: a pixel
    {"rect": Rect(1200, 100, 200, 150), "stroke_width": 149},
]
#: A stroke as wide as the smaller side of the box: the pen goes along a line and back, and
#: draws it with flat ends, whatever the corners.
LINES: list[dict[str, Any]] = [
    {"rect": Rect(100, 400, 300, 40), "stroke_width": 40},
    {"rect": Rect(500, 400, 300, 41), "stroke_width": 41},  # ends half way through a pixel
    {"rect": Rect(900, 400, 300, 40), "stroke_width": 40, "corner_radius": 12},
    {"rect": Rect(1300, 400, 120, 41), "stroke_width": 41, "corner_radius": 1000},
    {"shape": ELLIPSE, "rect": Rect(100, 600, 300, 41), "stroke_width": 41},
    {"shape": ELLIPSE, "rect": Rect(500, 600, 40, 200), "stroke_width": 40},
    {"rect": Rect(700, 600, 25, 200), "stroke_width": 25},
    {"rect": Rect(1000, 700, 200, 25), "stroke_width": 25, "corner_radius": 8, "rotation": 90},
]
#: Round corners and ellipses whose stroke stays in the box, but is wide for the few points of
#: its corners: the tips of a flat ellipse are round under the pen, and so are corners that are
#: hardly round under a wide stroke.
FAR: list[dict[str, Any]] = [
    {"shape": ELLIPSE, "rect": Rect(100, 100, 300, 40), "stroke_width": 30},
    {"shape": ELLIPSE, "rect": Rect(500, 100, 120, 40), "stroke_width": 39},
    {"shape": ELLIPSE, "rect": Rect(700, 100, 300, 60), "stroke_width": 45},
    {"rect": Rect(1100, 100, 400, 90), "stroke_width": 80, "corner_radius": 36},
    {"rect": Rect(100, 400, 200, 200), "stroke_width": 150, "corner_radius": 2},
    {"rect": Rect(400, 400, 240, 60), "stroke_width": 59, "corner_radius": 12},
    {"rect": Rect(800, 400, 240, 60), "stroke_width": 50, "corner_radius": 1000},
    {"rect": Rect(1200, 400, 80, 60), "stroke_width": 59, "corner_radius": 12},
    # Its inner edge has gone through itself: what it holds counts once more under the pen.
    {"shape": ELLIPSE, "rect": Rect(100, 700, 200, 3), "stroke_width": 2},
    {"shape": ELLIPSE, "rect": Rect(600, 750, 300, 40), "stroke_width": 30, "rotation": 270},
]
#: Strokes that fit well: thin, thick, and the widest that still take no pen.
FITTING: list[dict[str, Any]] = [
    {"rect": Rect(0, 0, 300, 100), "stroke_width": 20},
    {"rect": Rect(0, 0, 300, 100), "stroke_width": 20, "corner_radius": 30},
    {"shape": ELLIPSE, "rect": Rect(0, 0, 500, 120), "stroke_width": 20},
    {"rect": Rect(0, 0, 400, 90), "stroke_width": 3, "corner_radius": 36},
    {"rect": Rect(0, 0, 200, 40), "stroke_width": 39},  # square: it covers the box, no more
    {"rect": Rect(0, 0, 90, 60), "stroke_width": 50},  # three times 50, and 90 + 60: no hole yet
    {"rect": Rect(0, 0, 64, 20), "stroke_width": 10, "corner_radius": 7},  # its edges meet
    {"rect": Rect(0, 0, 200, 3), "stroke_width": 2, "corner_radius": 12},  # and cross
    {"shape": ELLIPSE, "rect": Rect(0, 0, 300, 40), "stroke_width": 14},  # 15 takes the pen
    {"rect": Rect(0, 0, 400, 90), "stroke_width": 72, "corner_radius": 12},  # 73 does
]


def stroked(boxes: list[dict[str, Any]], stroke: str, **fields: Any) -> list[ShapeElement]:
    return [ShapeElement(fill="#FF0000", stroke_color=stroke, **each, **fields) for each in boxes]


def same_but_for_the_edges(pair: Pair) -> None:
    """The two pictures show the same shapes, whose smooth edges may differ: the pen of Qt goes
    round a corner along curves of its own, a little off those that are drawn without Qt. A
    stroke that fits in its box is as far from it (an ellipse of 300 × 120 with a stroke of 30
    has hundreds of channels more than 12 levels apart); no pixel has the color of another part.
    """
    assert difference(pair, 1) < 0.02
    assert difference(pair, 64) == 0


@pytest.mark.parametrize("stroke", ["#FFFFFF", "#FFFFFF80"])
@pytest.mark.parametrize("gradient", [False, True])
def test_square_corners(tmp_path: Path, fonts: Path, gradient: bool, stroke: str) -> None:
    shapes = stroked(SQUARE, stroke, gradient=gradient, gradient_color="#0044FF")
    background, *_states = draw(project_with(*shapes), tmp_path, fonts)
    same_shapes(background)


@pytest.mark.parametrize("stroke", ["#FFFFFF", "#FFFFFF80"])
def test_round_corners_and_ellipses_under_a_gradient(
    tmp_path: Path, fonts: Path, stroke: str
) -> None:
    """With a gradient, Qt fills the outlines that are filled without it."""
    shapes = stroked(ROUND, stroke, gradient=True, gradient_color="#0044FF")
    background, *_states = draw(project_with(*shapes), tmp_path, fonts)
    same_shapes(background)


@pytest.mark.parametrize("stroke", ["#FFFFFF", "#FFFFFF80"])
def test_round_corners_and_ellipses_under_the_pen(tmp_path: Path, fonts: Path, stroke: str) -> None:
    background, *_states = draw(project_with(*stroked(ROUND, stroke)), tmp_path, fonts)
    same_but_for_the_edges(background)


@pytest.mark.parametrize("gradient", [False, True])
def test_the_stroke_of_a_band_covers_the_rows_that_the_pen_covers(
    tmp_path: Path, fonts: Path, gradient: bool
) -> None:
    """A band 4 pixels high with a stroke of 10: 16 rows of stroke, 6 above it and 6 below, and
    none of its color.
    """
    band = ShapeElement(
        rect=Rect(200, 200, 400, 4), fill="#FF0000", stroke_color="#FFEE00", stroke_width=10,
        gradient=gradient, gradient_color="#FF0000",
    )  # fmt: skip
    qt, ours = draw(project_with(band), tmp_path, fonts)[0]
    assert box(qt, "#FFEE00") == box(ours, "#FFEE00") == (200, 194, 599, 209)
    for image in (qt, ours):
        assert image.pixelColor(400, 202).name() == image.pixelColor(400, 194).name() == "#ffee00"
        assert image.pixelColor(400, 193).name() == image.pixelColor(400, 210).name() == "#203040"


@pytest.mark.parametrize("radius", [0, 12, 1000])
@pytest.mark.parametrize("border", [70, 130, 400])
def test_a_button_whose_border_is_wider_than_it(
    tmp_path: Path, fonts: Path, radius: int, border: int
) -> None:
    """Its picture is as large as the button: what its border has too much is cut."""
    thick = StateStyle(fill="#FF000080", border_color="#00FF00", border_width=border)
    style = ButtonStyle(normal=thick, selected=thick, activated=thick, corner_radius=radius)
    button = Button(label="", rect=Rect(300, 300, 240, 60), style=style)
    _background, *states = draw(project_with(button), tmp_path, fonts)
    assert len(states) == 3
    for state in states:
        assert difference(state, 1) < 0.1
        assert difference(state, 128) == 0  # round corners under so wide a pen: see above


@pytest.mark.parametrize("rotation", [0, 90, 33])
@pytest.mark.parametrize("gradient", [False, True])
def test_no_stroke_is_too_wide_for_the_picture_of_an_element(
    rotation: int, gradient: bool, bundled_fonts: Path
) -> None:
    """The picture holds the stroke whole, as far as it goes out of the box of the shape as it
    is turned.
    """
    for each in [*SQUARE, *ROUND]:
        for stroke in (each["stroke_width"], 1000):
            element = ShapeElement(
                **{**each, "stroke_width": stroke}, rotation=rotation, gradient=gradient
            )
            picture = menus.draw_element(element, bundled_fonts)
            left, top, right, bottom = effects.pixel_box(effects.figure_of(element).outer)
            assert picture.left <= left and picture.left + picture.width >= right
            assert picture.top <= top and picture.top + picture.height >= bottom


def test_the_picture_of_a_band_is_covered_by_its_stroke(bundled_fonts: Path) -> None:
    band = ShapeElement(
        rect=Rect(200, 200, 400, 4), fill="#FF0000", stroke_color="#FFEE00", stroke_width=10
    )
    picture = menus.draw_element(band, bundled_fonts)
    pixels = picture.premultiplied()
    for y in range(4):
        row = 4 * ((y - picture.top) * picture.width - picture.left)
        assert pixels[row : row + 4 * 400] == bytes((255, 238, 0, 255)) * 400


# --------------------------------------------------------------------------- #
# A stroke that stays in its box, and takes a pen all the same
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("stroke", ["#FFFFFF", "#FFFFFF80"])
@pytest.mark.parametrize(
    ("boxes", "same"),
    [(CROSSED, same_shapes), (LINES, same_shapes), (FAR, same_but_for_the_edges)],
    ids=["crossed", "lines", "far"],
)
def test_a_stroke_that_takes_a_pen_is_the_one_of_qt(
    tmp_path: Path,
    fonts: Path,
    boxes: list[dict[str, Any]],
    same: Callable[[Pair], None],
    stroke: str,
) -> None:
    """Under the pen, then with a gradient between twice the same color, which makes Qt fill the
    outlines that are filled without it: four pictures of the same boxes, and all the same one.
    """
    twice = {"gradient": True, "gradient_color": "#FF0000"}
    pen = draw(project_with(*stroked(boxes, stroke)), tmp_path / "pen", fonts)[0]
    filled = draw(project_with(*stroked(boxes, stroke, **twice)), tmp_path / "filled", fonts)[0]
    same(pen)
    same(filled)
    for one, other in zip(pen, filled, strict=True):  # those of Qt, then those drawn without it
        same((one, other))


@pytest.mark.parametrize(
    ("size", "radius", "borders", "levels"),
    [
        ((80, 60), 0, (50, 59, 60), 12),  # inner edges crossed, twice, then a line
        ((240, 60), 12, (56, 59, 60), 64),  # corners hardly round for the border, then a line
        ((240, 60), 1000, (40, 50, 60), 64),  # round ends
    ],
)
def test_the_border_of_a_button_that_takes_a_pen_is_the_one_of_qt(
    tmp_path: Path,
    fonts: Path,
    size: tuple[int, int],
    radius: int,
    borders: tuple[int, int, int],
    levels: int,
) -> None:
    """In each of its three states, which has a border of its own."""
    normal, selected, activated = (
        StateStyle(fill="#FF000080", border_color="#00FF00", border_width=border)
        for border in borders
    )
    style = ButtonStyle(normal=normal, selected=selected, activated=activated, corner_radius=radius)
    button = Button(label="", rect=Rect(300, 300, *size), style=style)
    _background, *states = draw(project_with(button), tmp_path, fonts)
    assert len(states) == 3
    for state in states:
        assert difference(state, 1) < 0.1
        assert difference(state, levels) == 0


# --------------------------------------------------------------------------- #
# A stroke that fits well
# --------------------------------------------------------------------------- #
def edge_moved(
    left: float, top: float, right: float, bottom: float, radius: float, outwards: float = 0
) -> Polygon:
    """The edge of a box with round corners, each of its points moved ``outwards``: the
    arithmetic that drew every border before any took a pen, kept here as it was.
    """
    rx, ry = min(radius, (right - left) / 2), min(radius, (bottom - top) / 2)
    steps = math.ceil(2.5 * math.sqrt(max(rx, ry))) or 1
    centres = [(right - rx, bottom - ry), (left + rx, bottom - ry), (left + rx, top + ry)]
    points = []
    for quarter, (x, y) in enumerate([*centres, (right - rx, top + ry)]):
        for step in range(steps + 1):
            angle = (quarter + step / steps) * math.pi / 2
            cos, sin = math.cos(angle), math.sin(angle)
            across, down = (ry or 1) * cos, (rx or 1) * sin
            shift = outwards / math.hypot(across, down)
            points.append((x + rx * cos + shift * across, y + ry * sin + shift * down))
    return points


def between_two_edges(
    width: int, height: int, color: str, radius: float, border: str, thickness: int
) -> bytes:
    """A box that fills its picture: its color as far as the middle of its border, then the
    border, which is what the two edges of it leave between them.
    """
    canvas = Canvas(width, height)
    half = thickness / 2
    middle = (half, half, width - half, height - half)
    canvas.fill([edge_moved(*middle, radius)], RGBA.from_hex(color))
    if thickness:
        inner = edge_moved(*middle, radius, -half)[::-1]
        canvas.fill([edge_moved(*middle, radius, half), inner], RGBA.from_hex(border))
    return canvas.premultiplied()


@pytest.fixture
def no_pen(monkeypatch: pytest.MonkeyPatch) -> None:
    """Nothing may ask what a pen draws."""

    def refuse(*box: float) -> None:
        raise AssertionError(f"a pen for {box}")

    monkeypatch.setattr(menus, "box_drawing", refuse)


@pytest.mark.usefixtures("no_pen")
@pytest.mark.parametrize("each", FITTING, ids=range(len(FITTING)))
def test_a_stroke_that_fits_is_drawn_as_it_always_was(
    each: dict[str, Any], bundled_fonts: Path
) -> None:
    """To the byte: by the same arithmetic, which takes no pen."""
    shape = ShapeElement(fill="#FF0000C0", stroke_color="#FFFFFF80", **each)
    picture = menus.draw_element(shape, bundled_fonts)
    size = shape.rect.width, shape.rect.height
    assert (picture.left, picture.top, picture.width, picture.height) == (0, 0, *size)
    radius = math.inf if shape.shape is ELLIPSE else shape.corner_radius
    expected = between_two_edges(*size, "#FF0000C0", radius, "#FFFFFF80", shape.stroke_width)
    assert picture.premultiplied() == expected


@pytest.mark.usefixtures("no_pen")
@pytest.mark.parametrize("radius", [0, 12, 36, 1000])
def test_the_border_of_a_button_that_fits_is_drawn_as_it_always_was(
    radius: int, bundled_fonts: Path
) -> None:
    normal, selected, activated = (
        StateStyle(fill="#FF000080", border_color="#00FF00", border_width=border)
        for border in (0, 3, 25)
    )
    style = ButtonStyle(normal=normal, selected=selected, activated=activated, corner_radius=radius)
    button = Button(label="", rect=Rect(300, 300, 400, 90), style=style)
    for state in ButtonState:
        border = style.for_state(state).border_width
        expected = between_two_edges(400, 90, "#FF000080", radius, "#00FF00", border)
        assert menus.draw_button(button, state, bundled_fonts).premultiplied() == expected


def test_a_stroke_takes_a_pen_only_when_it_does_not_fit(
    monkeypatch: pytest.MonkeyPatch, bundled_fonts: Path
) -> None:
    """Every box of the other lists goes through what a pen draws, and none that fits."""
    asked = []

    def pen(*box: float) -> tuple[Polygon, list[Polygon]]:
        asked.append(box)
        return box_drawing(*box)

    box_drawing = menus.box_drawing
    monkeypatch.setattr(menus, "box_drawing", pen)
    others = [*SQUARE, *ROUND, *CROSSED, *LINES, *FAR]
    for each in [*others, *FITTING]:
        menus.draw_element(ShapeElement(fill="#FF0000", **each), bundled_fonts)
    assert len(asked) == len(others)
    widths = [each["stroke_width"] for each in others]
    assert [stroke for *_box, stroke in asked] == widths
