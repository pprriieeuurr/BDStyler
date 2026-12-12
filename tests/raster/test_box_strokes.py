"""The stroke of a rectangle or an ellipse that is wider than its box: drawn without Qt as the pen
of Qt draws it, out of the box, alone and under a gradient.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from bdstyler.models import Button, ButtonStyle, Rect, ShapeElement, ShapeKind, StateStyle
from bdstyler.raster import menus

from .conftest import FONTS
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
    for state in states:
        assert difference(state, 1) < 0.1
        assert difference(state, 128) == 0  # round corners under so wide a pen: see above


@pytest.mark.parametrize("rotation", [0, 90, 33])
@pytest.mark.parametrize("gradient", [False, True])
def test_no_stroke_is_too_wide_for_the_picture_of_an_element(rotation: int, gradient: bool) -> None:
    for each in [*SQUARE, *ROUND]:
        for stroke in (each["stroke_width"], 1000):
            element = ShapeElement(
                **{**each, "stroke_width": stroke}, rotation=rotation, gradient=gradient
            )
            picture = menus.draw_element(element, FONTS)
            assert picture.width >= element.rect.width and picture.height >= element.rect.height


def test_the_picture_of_a_band_is_covered_by_its_stroke() -> None:
    band = ShapeElement(
        rect=Rect(200, 200, 400, 4), fill="#FF0000", stroke_color="#FFEE00", stroke_width=10
    )
    picture = menus.draw_element(band, FONTS)
    pixels = picture.premultiplied()
    for y in range(4):
        row = 4 * ((y - picture.top) * picture.width - picture.left)
        assert pixels[row : row + 4 * 400] == bytes((255, 238, 0, 255)) * 400
