"""The effects of the menu elements drawn without Qt against what Qt draws of them: gradients,
shadows, the outline of a text, shapes turned by any angle.

And the pictures of the projects made before the effects: not one byte of them changes, by
either way of drawing them.
"""

from __future__ import annotations

import json
import random
import sys
from collections import Counter
from collections.abc import Iterable, Iterator
from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QImage, QPainter

from bdstyler.bdmv.plan import compile_project
from bdstyler.core import effects
from bdstyler.core.project_io import load_project, project_to_dict, save_project
from bdstyler.gui import menu_raster
from bdstyler.gui.painting import shape_path
from bdstyler.gui.qt_utils import RASTER_FORMAT, to_qcolor
from bdstyler.models import (
    BLACK,
    RGBA,
    TRANSPARENT,
    FontStyle,
    ImageElement,
    Menu,
    MenuResolution,
    Project,
    Rect,
    ShapeElement,
    ShapeKind,
    TextAlign,
    TextElement,
)
from bdstyler.models.shapes import drawing
from bdstyler.raster import canvas as canvas_module
from bdstyler.raster import menus
from bdstyler.raster.canvas import Box, Canvas, Polygon, Run, png

from .test_menus import Pair, box, difference, draw, project_with

#: The color of the menus of ``project_with``.
BACKGROUND = "#203040"
#: What a version before the effects did not write of an element.
NEW_KEYS = {
    "outline_color", "outline_width", "opacity", "gradient", "gradient_color", "gradient_angle",
    "shadow", "shadow_color", "shadow_dx", "shadow_dy", "shadow_blur",
}  # fmt: skip
NOT_ON_MACOS = pytest.mark.skipif(
    sys.platform == "darwin",
    reason="Qt lays text out through Core Text on macOS: other line heights than on Windows "
    "and Linux, which the phone follows",
)


def same_shapes(pair: Pair) -> None:
    """The two pictures show the same shapes: few channels more than a level apart (the smooth
    edges, worked out otherwise), and none far apart, as a shape, a shadow or a color at another
    place would be.
    """
    assert difference(pair, 1) < 0.02
    assert difference(pair, 12) == 0


def text(color: str, area: Rect, words: str, size: int = 80, **fields: object) -> TextElement:
    font = FontStyle(family="Liberation Sans", size=size, bold=True)
    return TextElement(rect=area, text=words, color=color, font=font, **fields)


# --------------------------------------------------------------------------- #
# Against Qt
# --------------------------------------------------------------------------- #
def test_gradients(tmp_path: Path, fonts: Path) -> None:
    blue = {"gradient": True, "gradient_color": "#0044FF"}
    shapes = [
        ShapeElement(rect=Rect(40, 40, 560, 300), fill="#FF8800", gradient_angle=0, **blue),
        ShapeElement(rect=Rect(680, 40, 560, 300), fill="#FF8800", gradient_angle=90, **blue),
        ShapeElement(
            shape=ShapeKind.HEXAGON, rect=Rect(1320, 40, 560, 300), fill="#FFFFFF",
            gradient_angle=30, **blue,
        ),
        ShapeElement(  # translucent, to nothing
            shape=ShapeKind.STAR, rect=Rect(40, 380, 420, 400), fill="#FFEE00CC", gradient=True,
            gradient_color="#FFEE0000", gradient_angle=45,
        ),
        ShapeElement(  # turned: its gradient turns with it
            shape=ShapeKind.ARROW, rect=Rect(560, 440, 480, 280), fill="#00CC66", rotation=30,
            gradient_angle=0, **blue,
        ),
        ShapeElement(
            rect=Rect(1180, 420, 640, 280), fill="#FF0066", corner_radius=40, stroke_width=14,
            stroke_color="#FFFFFF80", gradient_angle=200, **blue,
        ),
        ShapeElement(
            shape=ShapeKind.ELLIPSE, rect=Rect(60, 800, 700, 250), fill="#FFFFFF80",
            stroke_width=9, stroke_color="#000000", gradient_angle=315, **blue,
        ),
        ShapeElement(  # a quarter turn, with a gradient: no longer on whole pixels
            rect=Rect(900, 800, 301, 200), fill="#FF8800", corner_radius=25, rotation=90,
            gradient_angle=0, **blue,
        ),
        ShapeElement(
            shape=ShapeKind.SPEECH_BUBBLE, rect=Rect(1400, 760, 420, 280), fill="#FF8800",
            corner_radius=30, rotation=180, gradient_angle=60, **blue,
        ),
    ]  # fmt: skip
    background, *_states = draw(project_with(*shapes), tmp_path, fonts)
    same_shapes(background)


def test_shadows(tmp_path: Path, fonts: Path) -> None:
    shapes = [
        ShapeElement(  # sharp
            rect=Rect(60, 60, 400, 200), fill="#FF8800", shadow=True, shadow_color="#000000",
            shadow_dx=14, shadow_dy=18, shadow_blur=0,
        ),
        ShapeElement(  # seen through the shape
            rect=Rect(560, 60, 400, 200), fill="#FF880080", corner_radius=30, shadow=True,
            shadow_color="#FF000099", shadow_dx=10, shadow_dy=10, shadow_blur=8,
        ),
        ShapeElement(  # the stroke casts it too; up and to the left
            shape=ShapeKind.STAR, rect=Rect(1080, 70, 280, 280), fill="#FFEE00", stroke_width=8,
            stroke_color="#FFFFFF", shadow=True, shadow_dx=-22, shadow_dy=-16, shadow_blur=10,
        ),
        ShapeElement(
            shape=ShapeKind.ELLIPSE, rect=Rect(1440, 110, 380, 300), fill="#0090E0", rotation=40,
            shadow=True, shadow_color="#00000080", shadow_dx=6, shadow_dy=6, shadow_blur=4,
        ),
        ShapeElement(  # sharp, with the smooth edge of the shape
            shape=ShapeKind.HEART, rect=Rect(40, 330, 300, 260), fill="#FF0066", rotation=20,
            shadow=True, shadow_color="#FFFFFF", shadow_dx=25, shadow_dy=18, shadow_blur=0,
        ),
        ShapeElement(  # very soft, under a gradient
            rect=Rect(420, 380, 860, 400), fill="#3B82F6", corner_radius=60, rotation=10,
            gradient=True, gradient_color="#1E3A8A", gradient_angle=90, shadow=True,
            shadow_color="#000000CC", shadow_dx=-30, shadow_dy=40, shadow_blur=50,
        ),
        # Cut by the edges of the menu: at the left and below, at the right and below, above.
        ShapeElement(
            shape=ShapeKind.TRIANGLE, rect=Rect(10, 760, 280, 310), fill="#FF0000",
            shadow=True, shadow_color="#00FF00", shadow_dx=-30, shadow_dy=20, shadow_blur=3,
        ),
        ShapeElement(
            shape=ShapeKind.SPEECH_BUBBLE, rect=Rect(1610, 870, 300, 200), fill="#FFFFFF",
            corner_radius=30, shadow=True, shadow_dx=30, shadow_dy=30, shadow_blur=20,
        ),
        ShapeElement(
            rect=Rect(1000, 5, 60, 40), fill="#FFFFFF", shadow=True, shadow_color="#FFFFFF",
            shadow_dx=0, shadow_dy=-40, shadow_blur=6,
        ),
    ]  # fmt: skip
    background, *_states = draw(project_with(*shapes), tmp_path, fonts)
    same_shapes(background)


def test_boxes_turned_by_any_angle(tmp_path: Path, fonts: Path) -> None:
    """A rectangle and an ellipse are drawn by a pen when they are upright; turned, their stroke
    is an outline as that of the other shapes.
    """
    ellipse = ShapeKind.ELLIPSE
    white = {"stroke_color": "#FFFFFF", "stroke_width": 12}
    shapes = [
        ShapeElement(rect=Rect(60, 110, 420, 220), fill="#FF8800", rotation=30, **white),
        ShapeElement(shape=ellipse, rect=Rect(680, 110, 420, 220), rotation=30, **white),
        ShapeElement(
            rect=Rect(1400, 120, 420, 220), fill="#FF8800CC", corner_radius=50, rotation=315,
            stroke_color="#FFFFFF80", stroke_width=25,
        ),
        ShapeElement(rect=Rect(100, 480, 500, 180), fill="#00CC66", rotation=1),
        ShapeElement(shape=ellipse, rect=Rect(760, 420, 300, 500), fill="#0090E080", rotation=100),
        ShapeElement(  # a stroke wider than half the box: none of the color is left
            rect=Rect(1300, 500, 400, 120), fill="#FF0000", rotation=45, stroke_color="#FFEE00",
            stroke_width=90,
        ),
        ShapeElement(rect=Rect(80, 720, 240, 240), fill="#FFFFFF", rotation=45, **white),
        ShapeElement(
            shape=ellipse, rect=Rect(1250, 800, 600, 200), fill="#FF0066", rotation=170,
            stroke_color="#00000080", stroke_width=1,
        ),
    ]  # fmt: skip
    background, *_states = draw(project_with(*shapes), tmp_path, fonts)
    same_shapes(background)


@NOT_ON_MACOS
def test_the_outlines_and_the_shadows_of_texts_are_at_the_same_place(
    tmp_path: Path, fonts: Path
) -> None:
    thin = text("#C0FFC0", Rect(60, 40, 900, 110), "Un contour fin", outline_width=1)
    thin.outline_color = "#FF0000"
    thick = text("#FFFF00", Rect(60, 220, 900, 110), "Un contour épais", outline_width=10)
    thick.outline_color = "#0000FF"
    sharp = text("#00FF00", Rect(60, 420, 900, 220), "Une ombre\nnette", shadow=True)
    sharp.shadow_color, sharp.shadow_blur, sharp.align = "#FF00FF", 0, TextAlign.CENTER
    sharp.shadow_dx, sharp.shadow_dy = -14, -11
    soft = text("#00FFFF", Rect(1000, 40, 880, 110), "Ombre floue", size=96, shadow=True)
    soft.shadow_color, soft.shadow_blur = "#800000", 3
    soft.shadow_dx, soft.shadow_dy = 25, 130  # clear of the letters
    cut = text("#FF8000", Rect(1000, 420, 420, 100), "Anticonstitutionnel", outline_width=5)
    cut.outline_color, cut.shadow, cut.shadow_color = "#FFFFFF", True, "#008080"
    cut.shadow_dx, cut.shadow_dy, cut.shadow_blur = 0, 150, 0
    texts = [thin, thick, sharp, soft, cut]
    background, *_states = draw(project_with(*texts), tmp_path, fonts)
    qt, our = background
    for element in texts:
        colors = [element.color]
        # An outline of one pixel has few pixels of its very color, and not the same ones in
        # both pictures: it is measured below, by all that shows around its letters.
        colors += [element.outline_color] if element.outline_width > 1 else []
        colors += [element.shadow_color] if element.shadow else []
        for color in colors:
            assert box(our, color) == pytest.approx(box(qt, color), abs=2), (element.text, color)
    line = Rect(0, 20, 980, 150)  # the text with the thin outline, and nothing else
    assert shown(our, line) == pytest.approx(shown(qt, line), abs=2)
    # Around the letters, as far as the outline is wide.
    for image in background:
        around = box(image, thick.outline_color)
        assert around == pytest.approx(grown(box(image, thick.color), 10), abs=2)
        assert shown(image, line) == pytest.approx(grown(box(image, thin.color), 1), abs=1.5)


def shown(image: QImage, area: Rect) -> tuple[int, int, int, int]:
    """Left, top, right and bottom, in the picture, of what an area of it shows that is not the
    background.
    """
    part = image.copy(area.x, area.y, area.width, area.height)
    left, top, right, bottom = box(part, BACKGROUND, other=True)
    return left + area.x, top + area.y, right + area.x, bottom + area.y


def grown(edges: tuple[int, int, int, int], by: int) -> tuple[int, int, int, int]:
    left, top, right, bottom = edges
    return left - by, top - by, right + by, bottom + by


def colors_of(image: QImage, area: Rect) -> Counter[tuple[int, ...]]:
    """How many pixels of an area of a picture have each color."""
    # The picture is kept in a name until its bytes are copied: what constBits gives does not keep
    # it alive, and read from a temporary one it is freed memory (a crash on Windows x64).
    part = image.copy(area.x, area.y, area.width, area.height).convertToFormat(
        QImage.Format.Format_RGBA8888
    )
    pixels = bytes(part.constBits())
    return Counter(tuple(pixels[at : at + 3]) for at in range(0, 4 * area.width * area.height, 4))


@NOT_ON_MACOS
def test_a_translucent_text_shows_its_outline_through_its_letters(
    tmp_path: Path, fonts: Path
) -> None:
    """The outline is under the whole text, not around it only."""
    area = Rect(100, 100, 900, 300)
    element = text("#0000FF80", area, "HHH", size=280, outline_width=6, outline_color="#FF0000")
    background, *_states = draw(project_with(element), tmp_path, fonts)
    for image in background:
        colors = colors_of(image, area)
        del colors[RGBA.from_hex(BACKGROUND)[:3]], colors[(255, 0, 0)]
        ((inside, _count),) = colors.most_common(1)
        assert inside == pytest.approx((127, 0, 128), abs=2)  # half blue over red


def found(image: QImage, area: Rect, color: str) -> tuple[int, int, int, int]:
    """Left, top, right and bottom, in the picture, of what an area of it shows in a color."""
    part = image.copy(area.x, area.y, area.width, area.height)
    left, top, right, bottom = box(part, color)
    return left + area.x, top + area.y, right + area.x, bottom + area.y


@NOT_ON_MACOS
def test_the_outline_goes_all_round_letters_that_overhang_their_box(
    tmp_path: Path, fonts: Path
) -> None:
    """The tail of a j comes out of the box of its text at the left, the top of an italic f at
    the right.
    """
    font = FontStyle(family="Liberation Sans", size=96, bold=True, italic=True)
    red = {"color": "#FFFFFF", "outline_width": 4, "outline_color": "#FF0000"}
    first = TextElement(rect=Rect(200, 100, 700, 120), text="jour de fête", font=font, **red)
    last = TextElement(
        rect=Rect(1000, 100, 420, 120), text="un œuf", font=font, align=TextAlign.RIGHT, **red
    )
    background, *_states = draw(project_with(first, last), tmp_path, fonts)
    qt, our = background
    for element, around in ((first, Rect(0, 50, 950, 250)), (last, Rect(950, 50, 600, 250))):
        for image in background:
            letters = found(image, around, element.color)
            assert found(image, around, "#FF0000") == pytest.approx(grown(letters, 4), abs=1.5)
        for color in (element.color, "#FF0000"):
            assert found(our, around, color) == pytest.approx(found(qt, around, color), abs=2)
    # Both are out of their box by more than the outline is wide.
    assert found(qt, Rect(0, 50, 950, 250), "#FFFFFF")[0] < first.rect.x - 5
    assert found(qt, Rect(950, 50, 600, 250), "#FFFFFF")[2] > last.rect.x + last.rect.width + 5


@NOT_ON_MACOS
def test_the_sharp_shadow_of_a_text_is_that_of_all_of_its_letters(
    tmp_path: Path, fonts: Path
) -> None:
    """The hook of a large j, well out of the box at the left, has its shadow as the rest."""
    font = FontStyle(family="Liberation Sans", size=200, bold=True, italic=True)
    element = TextElement(
        rect=Rect(200, 100, 420, 230), text="jfj", font=font, color="#FFFFFF", shadow=True,
        shadow_color="#FF0000", shadow_dx=-30, shadow_dy=260, shadow_blur=0,
    )  # fmt: skip
    background, *_states = draw(project_with(element), tmp_path, fonts)
    qt, our = background
    for image in background:
        left, top, right, bottom = box(image, "#FFFFFF")
        assert left < element.rect.x - 15
        moved = (left - 30, top + 260, right - 30, bottom + 260)
        assert box(image, "#FF0000") == pytest.approx(moved, abs=1)
    assert box(our, "#FF0000") == pytest.approx(box(qt, "#FF0000"), abs=2)


# --------------------------------------------------------------------------- #
# The picture of one element
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize(
    "element",
    [
        TextElement(rect=Rect(300, 200, 400, 90), text="Titre"),
        ShapeElement(shape=ShapeKind.STAR, rect=Rect(300, 200, 181, 90), stroke_width=5),
        ShapeElement(rect=Rect(300, 200, 181, 90), rotation=180, gradient_color="#FF0000"),
        ShapeElement(rect=Rect(300, 200, 181, 90), gradient=True, shadow_blur=40),
        TextElement(
            rect=Rect(300, 200, 400, 90), text="Titre", outline_width=7, outline_color="#FFFFFF00"
        ),
        ShapeElement(
            rect=Rect(300, 200, 181, 90), shadow=True, shadow_color="#00000000", shadow_dx=50
        ),
    ],
    ids=["text", "star", "upside down", "gradient", "outline of no color", "shadow of no color"],
)
def test_the_picture_of_an_element_that_stays_in_its_box_is_that_box(
    element: TextElement | ShapeElement, bundled_fonts: Path
) -> None:
    picture = menus.draw_element(element, bundled_fonts)
    assert (picture.width, picture.height) == (element.rect.width, element.rect.height)
    assert (picture.left, picture.top) == (0, 0)


@pytest.mark.parametrize(
    "element",
    [
        TextElement(rect=Rect(300, 200, 400, 90), text="Titre", outline_width=7),
        TextElement(
            rect=Rect(300, 200, 400, 90), text="Titre", shadow=True, shadow_dx=-30, shadow_dy=12
        ),
        ShapeElement(rect=Rect(300, 200, 181, 90), shadow=True, shadow_dx=50, shadow_blur=0),
        ShapeElement(shape=ShapeKind.ARROW, rect=Rect(300, 200, 181, 90), rotation=90),
        ShapeElement(shape=ShapeKind.ELLIPSE, rect=Rect(300, 200, 181, 90), rotation=33),
        ShapeElement(rect=Rect(300, 200, 181, 90), rotation=33, shadow=True, gradient=True),
        ShapeElement(
            shape=ShapeKind.ELLIPSE, rect=Rect(300, 200, 41, 20), stroke_color="#FF0000",
            stroke_width=30,
        ),
        ShapeElement(
            rect=Rect(300, 200, 400, 4), stroke_color="#FF0000", stroke_width=10, rotation=180
        ),
    ],
    ids=[
        "outline", "shadow of a text", "shadow", "quarter turn", "turned", "everything",
        "stroke wider than the box", "wide stroke, upside down",
    ],
)  # fmt: skip
def test_the_picture_of_an_element_that_does_not_stay_in_its_box_is_the_box_that_it_draws_in(
    element: TextElement | ShapeElement, bundled_fonts: Path
) -> None:
    left, top, right, bottom = effects.drawn_box(element)
    assert (left, top, right, bottom) != (0, 0, element.rect.width, element.rect.height)
    picture = menus.draw_element(element, bundled_fonts)
    assert (picture.width, picture.height) == (right - left, bottom - top)
    assert (picture.left, picture.top) == (left, top)


@pytest.mark.parametrize(
    ("element", "size", "corner"),
    [
        (ShapeElement(rect=Rect(0, 500, 1920, 40), rotation=90), (40, 1920), (940, -940)),
        (
            ShapeElement(shape=ShapeKind.ARROW, rect=Rect(-270, 470, 800, 60), rotation=270),
            (60, 800),
            (370, -370),
        ),
        (ShapeElement(rect=Rect(300, 200, 181, 90), rotation=90), (90, 181), (45, -46)),
        (ShapeElement(rect=Rect(0, 500, 1920, 40), rotation=45), (1386, 1386), (267, -673)),
        (ShapeElement(rect=Rect(300, 200, 400, 10), rotation=30), (352, 210), (24, -100)),
    ],
    ids=["band", "arrow", "odd difference", "band at 45°", "band at 30°"],
)
def test_the_picture_of_a_turned_shape_is_the_box_that_it_fills_and_not_the_one_it_had(
    element: ShapeElement, size: tuple[int, int], corner: tuple[int, int], bundled_fonts: Path
) -> None:
    """A band across the menu, turned a quarter turn, is a picture as narrow as the band: its box
    before the turn, most of which it has left, takes no room in it.
    """
    picture = menus.draw_element(element, bundled_fonts)
    assert (picture.width, picture.height) == size
    assert (picture.left, picture.top) == corner
    opacity = picture.premultiplied()[3::4]
    rows = [opacity[at : at + picture.width] for at in range(0, len(opacity), picture.width)]
    columns = [opacity[x :: picture.width] for x in range(picture.width)]
    # Turned by another angle, a corner may show nothing of itself in the last pixel it reaches.
    spare = 1 if element.rotation % 90 else 0
    for lines in (rows, columns):
        assert any(lines[spare]) and any(lines[-1 - spare])


#: What takes an element out of its box, or changes how it is filled.
LOOKS: dict[str, dict[str, object]] = {
    "plain": {},
    "gradient": {"gradient": True, "gradient_color": "#0044FF80", "gradient_angle": 70},
    "shadow": {"shadow": True, "shadow_color": "#FF0000C0", "shadow_dx": -35, "shadow_dy": 22},
    "gradient and shadow": {
        "gradient": True, "gradient_color": "#0044FF", "gradient_angle": 200, "shadow": True,
        "shadow_color": "#FFFFFF", "shadow_dx": 18, "shadow_dy": -40, "shadow_blur": 0,
    },
}  # fmt: skip


@pytest.mark.parametrize("look", LOOKS)
@pytest.mark.parametrize("rotation", [0, 30, 90, 180, 270])
@pytest.mark.parametrize(
    ("kind", "stroke"),
    [(ShapeKind.RECTANGLE, 5), (ShapeKind.ARROW, 0), (ShapeKind.ELLIPSE, 4)],
    ids=["rectangle", "arrow", "ellipse"],
)
def test_the_picture_of_a_shape_laid_where_it_says_is_what_its_menu_shows_of_it(
    kind: ShapeKind, stroke: int, rotation: int, look: str, bundled_fonts: Path
) -> None:
    """Pixel for pixel, wherever the shape is: a thin band well inside the menu, which leaves the
    ends of its box empty once it is turned, then a shape across the top left corner of the menu
    and one across its bottom and its right edge. A picture one pixel too small, or laid one
    pixel away, would not do.
    """
    for place in (Rect(500, 300, 400, 12), Rect(-60, -20, 231, 80), Rect(1190, 670, 231, 80)):
        element = ShapeElement(
            shape=kind, rect=place, rotation=rotation, fill="#FF8800", stroke_color="#FFFFFF80",
            stroke_width=stroke, **LOOKS[look],
        )  # fmt: skip
        menu = Menu(name="Menu", resolution=MenuResolution.HD_720, elements=[element])
        menu.background.color = TRANSPARENT  # nothing but black under the element
        picture = menus.draw_element(element, bundled_fonts)
        alone = Canvas(*menu.size)
        left, top = place.x + picture.left, place.y + picture.top
        alone.paste(picture.premultiplied(), picture.width, left, top)
        assert alone.rgb() == menus._background(menu, bundled_fonts).rgb(), place


def any_element(rng: random.Random) -> TextElement | ShapeElement:
    """A text or a shape, small, of any look. The letters of the text stay in its box."""
    shadow: dict[str, object] = {}
    if rng.random() < 0.5:
        shadow = {
            "shadow": True,
            "shadow_color": rng.choice(("#00000099", "#FF0000")),
            "shadow_dx": rng.randint(-60, 60),
            "shadow_dy": rng.randint(-60, 60),
            "shadow_blur": rng.choice((0, rng.randint(0, 20))),
        }
    if rng.random() < 0.2:
        return TextElement(
            rect=Rect(0, 0, rng.randint(140, 200), rng.randint(40, 60)),
            text="Titre",
            font=FontStyle(family="Liberation Sans", size=rng.randint(12, 30)),
            align=TextAlign.CENTER,
            outline_width=rng.choice((0, rng.randint(1, 12))),
            **shadow,
        )
    side = rng.randint(1, 40)
    rect = Rect(
        0, 0, rng.choice((side, rng.randint(1, 160))), rng.choice((side, rng.randint(1, 90)))
    )
    low = min(rect.width, rect.height)
    return ShapeElement(
        shape=rng.choice(list(ShapeKind)),
        rect=rect,
        rotation=rng.choice((0, 30, 90, 180, 270, rng.randrange(360))),
        fill=rng.choice(("#FF8800", "#3090F080")),
        stroke_color="#FFFFFF",
        stroke_width=rng.choice((0, 3, low, low + 1, 3 * low)),
        corner_radius=rng.choice((0, 12)),
        gradient=rng.random() < 0.5,
        gradient_angle=rng.randrange(360),
        **shadow,
    )


def test_an_element_draws_nothing_outside_the_box_that_it_says_it_draws_in(
    bundled_fonts: Path,
) -> None:
    """Each of a few hundred elements is drawn in the middle of a canvas far larger than the
    picture it gets: around the place of that picture, the canvas stays empty.
    """
    rng = random.Random(19)
    around = 120
    kinds: Counter[tuple[type, bool, bool]] = Counter()
    shown = 0
    for _ in range(300):
        element = any_element(rng)
        left, top, right, bottom = effects.drawn_box(element)
        width, height = right - left, bottom - top
        canvas = menus._Painter(width + 2 * around, height + 2 * around, bundled_fonts)
        rect = element.rect
        x, y = around - left, around - top  # where the corner of its box goes
        menus._element(canvas, element, menus._Area(x, y, x + rect.width, y + rect.height))
        opacity = canvas.premultiplied()[3::4]
        rows = [opacity[at : at + canvas.width] for at in range(0, len(opacity), canvas.width)]
        assert not any(map(any, rows[:around])), element
        assert not any(map(any, rows[around + height :])), element
        for row in rows[around : around + height]:
            assert not any(row[:around]) and not any(row[around + width :]), element
        shown += any(map(any, rows))
        turned = isinstance(element, ShapeElement) and element.rotation % 180 != 0
        kinds[type(element), turned, effects.has_underlay(element)] += 1
    assert len(kinds) == 6 and min(kinds.values()) >= 10  # texts, shapes upright and turned
    assert shown > 290  # all but a pen as wide as its square box, which stands on a point


def test_a_sharp_shadow_is_in_the_picture_where_it_is_moved(bundled_fonts: Path) -> None:
    element = ShapeElement(
        rect=Rect(300, 200, 100, 60), fill="#FFFFFF", shadow=True, shadow_color="#FF0000",
        shadow_dx=-20, shadow_dy=10, shadow_blur=0,
    )  # fmt: skip
    picture = menus.draw_element(element, bundled_fonts)
    assert (picture.left, picture.top, picture.width, picture.height) == (-21, 0, 121, 71)
    pixels = picture.premultiplied()

    def pixel(x: int, y: int) -> tuple[int, ...]:
        """The pixel at (x, y) from the corner of the box of the element."""
        at = 4 * ((y - picture.top) * picture.width + x - picture.left)
        return tuple(pixels[at : at + 4])

    assert pixel(-20, 10) == pixel(-1, 69) == pixel(50, 69) == (255, 0, 0, 255)  # the shadow
    assert pixel(0, 0) == pixel(50, 30) == pixel(99, 59) == (255, 255, 255, 255)  # over it
    assert pixel(-21, 30) == pixel(-10, 5) == pixel(90, 65) == (0, 0, 0, 0)


@pytest.mark.parametrize(
    "place",
    [Rect(300, 200, 700, 120), Rect(300, 200, 90, 40), Rect(-40, -30, 700, 120)],
    ids=["fits", "cut by its box", "partly out of the menu"],
)
def test_the_letters_of_a_text_with_effects_are_worked_out_once(
    monkeypatch: pytest.MonkeyPatch, place: Rect, bundled_fonts: Path
) -> None:
    """Their pieces of lines serve their silhouette, for what is under them, then themselves."""
    asked: list[Box] = []
    real = canvas_module.runs

    def counted(polygons: Iterable[Polygon], where: Box) -> Iterator[Run]:
        asked.append(where)
        return real(polygons, where)

    element = text("#FFFFFF", place, "jour de fête", outline_width=4, shadow=True)
    monkeypatch.setattr(canvas_module, "runs", counted)
    menus.draw_element(element, bundled_fonts)
    assert len(asked) == 1
    del asked[:]
    menus._background(Menu(name="Menu", elements=[element]), bundled_fonts)
    assert len(asked) == 3  # black, the color of the menu over it, and the letters


@pytest.mark.parametrize("kind", [ShapeKind.RECTANGLE, ShapeKind.ELLIPSE])
def test_a_stroke_wider_than_its_box_is_whole_in_the_picture(
    kind: ShapeKind, bundled_fonts: Path
) -> None:
    """30 pixels of stroke across a box 20 pixels high: 10 above the box and 10 below it."""
    element = ShapeElement(
        shape=kind, rect=Rect(300, 200, 41, 20), fill="#FFFFFF", stroke_color="#FF0000",
        stroke_width=30,
    )  # fmt: skip
    picture = menus.draw_element(element, bundled_fonts)
    assert (picture.left, picture.top, picture.width, picture.height) == (0, -10, 41, 40)
    pixels = picture.premultiplied()
    middle = [tuple(pixels[at:][:4]) for at in range(4 * 20, len(pixels), 4 * 41)]  # of each row
    assert len(middle) == 40
    for row in (0, 5, 34, 39):  # the first and the last have its smooth edge
        assert middle[row] == pytest.approx((255, 0, 0, 255), abs=8)


# --------------------------------------------------------------------------- #
# The projects made before the effects
# --------------------------------------------------------------------------- #
def saved_before_the_effects(project: Project, path: Path, schema: int = 5) -> Path:
    """The file that version 1.3 (schema 5), or 1.2 (schema 4), wrote for ``project``: nothing
    about the effects.
    """
    data = project_to_dict(project)
    data["schema_version"] = schema
    for menu in data["project"]["menus"]:
        for element in menu["elements"]:
            for key in NEW_KEYS & set(element):
                del element[key]
    if schema == 4:  # nor the deinterlacing of a title, which came with 1.3
        for title in data["project"]["titles"]:
            del title["deinterlace"]
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def bits(image: QImage) -> tuple[int, int, QImage.Format, bytes]:
    return image.width(), image.height(), image.format(), bytes(image.constBits())


def drawn_without_qt(project: Project, folder: Path, fonts: Path) -> bytes:
    """The file of the background of the menu of ``project``."""
    written = menus.render_menu_assets(project, compile_project(project), folder, fonts)
    return written[0].read_bytes()


#: Shapes turned by a quarter as versions 1.2 and 1.3 had them: in their box, not turned with it.
#: Sides that differ by an even number and by an odd one, a square, with a stroke and without. The
#: last two stand along an edge of the menu: the box that is now turned with them sticks out of it.
QUARTER_TURNS = [
    (ShapeKind.ARROW, Rect(100, 50, 300, 260), 90, 0),
    (ShapeKind.STAR, Rect(500, 140, 301, 100), 270, 18),
    (ShapeKind.TRIANGLE, Rect(900, 60, 80, 401), 90, 7),
    (ShapeKind.SPEECH_BUBBLE, Rect(1100, 100, 331, 260), 270, 0),
    (ShapeKind.HEART, Rect(1500, 500, 250, 333), 90, 12),
    (ShapeKind.CHEVRON, Rect(640, 600, 140, 140), 270, 3),
    (ShapeKind.BANNER, Rect(30, 800, 400, 101), 90, 5),
    (ShapeKind.PARALLELOGRAM, Rect(1700, 800, 100, 201), 270, 0),
    (ShapeKind.CROSS, Rect(1000, 600, 301, 300), 90, 20),
    (ShapeKind.ARROW, Rect(8, 300, 33, 170), 90, 4),
    (ShapeKind.HEXAGON, Rect(1870, 20, 50, 201), 270, 0),
]


@pytest.mark.parametrize("schema", [4, 5])
def test_the_quarter_turns_of_versions_1_2_and_1_3_are_drawn_as_they_drew_them(
    tmp_path: Path, fonts: Path, schema: int
) -> None:
    """A shape turned by a quarter was drawn in its own box; its file read again, it is turned
    with its box, and still drawn at the same pixels: here against the very instructions of
    versions 1.2 and 1.3 (a file of 1.3 goes through the migration 5 → 6 alone, one of 1.2
    through 4 → 5 first).
    """
    old = [
        ShapeElement(
            shape=kind, rect=rect, rotation=rotation, stroke_width=stroke, corner_radius=30,
            fill="#FF8800CC", stroke_color="#FFFFFF80",
        )
        for kind, rect, rotation, stroke in QUARTER_TURNS
    ]  # fmt: skip
    before = saved_before_the_effects(project_with(*old), tmp_path / "old.bdstyler", schema)
    project = load_project(before)
    read = project.menus[0].elements[: len(old)]
    assert [element.rotation for element in read] == [element.rotation for element in old]
    moved = [was.rect != now.rect for was, now in zip(old, read, strict=True)]
    assert moved == [rect.width != rect.height for _, rect, _, _ in QUARTER_TURNS]
    assert [now.extent for now in read] == [was.rect for was in old]
    frame = project.menus[0].bounds
    assert [frame.contains(now.rect) for now in read] == [True] * (len(old) - 2) + [False] * 2

    image = QImage(1920, 1080, RASTER_FORMAT)
    painter = QPainter(image)
    painter.fillRect(0, 0, 1920, 1080, QColor("black"))
    painter.fillRect(0, 0, 1920, 1080, to_qcolor(BACKGROUND))
    canvas = Canvas(1920, 1080)
    screen = [(0.0, 0.0), (1920.0, 0.0), (1920.0, 1080.0), (0.0, 1080.0)]
    canvas.fill([screen], RGBA.from_hex(BLACK))
    canvas.fill([screen], RGBA.from_hex(BACKGROUND))
    for shape in old:
        rect = shape.rect
        color, ring = drawing(
            shape.shape, rect.width, rect.height, shape.corner_radius, shape.rotation,
            shape.stroke_width,
        )  # fmt: skip
        painter.save()
        painter.translate(rect.x, rect.y)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(to_qcolor(shape.fill))
        painter.drawPath(shape_path([color]))
        if ring:
            painter.setBrush(to_qcolor(shape.stroke_color))
            painter.drawPath(shape_path(ring))
        painter.restore()
        placed = [[(rect.x + x, rect.y + y) for x, y in outline] for outline in (color, *ring)]
        canvas.fill(placed[:1], RGBA.from_hex(shape.fill))
        if ring:
            canvas.fill(placed[1:], RGBA.from_hex(shape.stroke_color))
    painter.end()

    expected = image.convertToFormat(QImage.Format.Format_RGB32)
    assert bits(menu_raster.render_background(project.menus[0])) == bits(expected)
    assert drawn_without_qt(project, tmp_path, fonts) == png(canvas.rgb(), 1920, 1080)


def test_effects_that_are_off_change_no_byte(tmp_path: Path, fonts: Path) -> None:
    """Upright or upside down, with every effect off: the same pictures from a file that holds
    the fields of the effects, whatever they say, as from the file of version 1.3, without them.
    """
    off = {
        "gradient_color": "#FF0000", "gradient_angle": 45, "shadow_color": "#FFFFFF",
        "shadow_dx": 50, "shadow_dy": -50, "shadow_blur": 0,
    }  # fmt: skip
    white = {"stroke_color": "#FFFFFF80", "stroke_width": 9}
    elements = [
        TextElement(
            rect=Rect(60, 40, 900, 200), text="Sans effet\nsur deux lignes", color="#FFEE00C0",
            font=FontStyle(family="Liberation Sans", size=70), outline_color="#FF0000",
            shadow_color="#00FF00", shadow_dx=30, shadow_dy=-30, shadow_blur=0,
        ),
        ShapeElement(rect=Rect(60, 300, 401, 200), fill="#FF8800CC", corner_radius=20, **off),
        ShapeElement(rect=Rect(560, 300, 401, 200), rotation=180, **white, **off),
        ShapeElement(shape=ShapeKind.ELLIPSE, rect=Rect(1060, 300, 401, 200), **white, **off),
        ShapeElement(shape=ShapeKind.STAR, rect=Rect(60, 600, 301, 280), **white, **off),
        ShapeElement(shape=ShapeKind.ARROW, rect=Rect(560, 600, 301, 280), rotation=180, **off),
        ShapeElement(
            shape=ShapeKind.SPEECH_BUBBLE, rect=Rect(1060, 600, 400, 281), fill="#FFFFFF80",
            corner_radius=40, rotation=180, **white, **off,
        ),
        ImageElement(rect=Rect(1500, 60, 360, 200), path=tmp_path / "absente.png", opacity=30),
    ]  # fmt: skip
    project = project_with(*elements)
    save_project(project, tmp_path / "effects.bdstyler")
    new = load_project(tmp_path / "effects.bdstyler")
    old = load_project(saved_before_the_effects(project, tmp_path / "1.3.bdstyler"))
    kept, lost = new.menus[0].elements[1], old.menus[0].elements[1]
    assert isinstance(kept, ShapeElement) and isinstance(lost, ShapeElement)
    assert (kept.shadow_dx, lost.shadow_dx) == (50, 4)  # the two files do not say the same

    pictures = [bits(menu_raster.render_background(read.menus[0])) for read in (new, old)]
    assert pictures[0] == pictures[1]
    files = [
        drawn_without_qt(read, tmp_path / name, fonts) for read, name in ((new, "a"), (old, "b"))
    ]
    assert files[0] == files[1]
