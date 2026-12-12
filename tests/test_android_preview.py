"""The pictures of the menus for the editor of the Android application
(``bdstyler_android.preview``): the same drawing as the disc, element by element.
"""

from __future__ import annotations

import copy
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType

import pytest

from bdstyler.core.templates import build_template, templates
from bdstyler.models import (
    Button,
    ButtonState,
    FontStyle,
    ImageElement,
    Menu,
    MenuElement,
    Rect,
    ShapeElement,
    ShapeKind,
    TextElement,
)
from bdstyler.raster.menus import _background, draw_element

ANDROID_PYTHON = Path(__file__).resolve().parents[1] / "android" / "app" / "src" / "main" / "python"


@pytest.fixture
def preview(monkeypatch: pytest.MonkeyPatch) -> Iterator[ModuleType]:
    monkeypatch.syspath_prepend(str(ANDROID_PYTHON))
    from bdstyler_android import preview

    yield preview


@pytest.mark.parametrize("key", [template.key for template in templates()])
def test_every_element_of_every_template_has_its_picture(preview: ModuleType, key: str) -> None:
    pictures = preview.Pictures()
    for menu in build_template(key).menus:
        found = pictures.of_menu(menu, ButtonState.SELECTED)
        drawn = [
            element
            for element in menu.elements
            if element.visible and not isinstance(element, ImageElement)
        ]
        assert set(found) == {element.id for element in drawn}
        for element in drawn:
            picture = found[element.id]
            assert "error" not in picture, picture
            width, height = element.rect.width, element.rect.height
            assert (picture["width"], picture["height"]) == (width, height)
            assert len(pictures.pixels(picture["key"])) == 4 * width * height


@pytest.mark.parametrize(
    "element",
    [
        TextElement(text="Été à Noël", color="#FF8040C0", rect=Rect(100, 200, 700, 120)),
        ShapeElement(
            shape=ShapeKind.STAR,
            fill="#3090F080",
            stroke_color="#F0C030FF",
            stroke_width=6,
            rect=Rect(900, 300, 300, 286),
        ),
        ShapeElement(fill="#20E060FF", corner_radius=30, rect=Rect(40, 40, 360, 220)),
        TextElement(
            text="Été à Noël",
            color="#FF8040C0",
            rect=Rect(100, 200, 700, 120),
            outline_width=4,
            outline_color="#FFFFFF80",
            shadow=True,
        ),
        ShapeElement(
            shape=ShapeKind.ARROW,
            fill="#3090F080",
            stroke_color="#F0C030FF",
            stroke_width=6,
            rect=Rect(900, 300, 300, 200),
            rotation=30,
            gradient=True,
            shadow=True,
        ),
        ShapeElement(shape=ShapeKind.TRIANGLE, rect=Rect(900, 300, 301, 200), rotation=90),
        ShapeElement(
            fill="#20E060FF",
            rect=Rect(40, 40, 360, 220),
            shadow=True,
            shadow_color="#FFFFFFC0",
            shadow_dx=-60,
            shadow_dy=-60,
            shadow_blur=20,
        ),
        ShapeElement(
            shape=ShapeKind.ELLIPSE,
            fill="#3090F080",
            stroke_color="#F0C030FF",
            stroke_width=30,
            rect=Rect(900, 300, 41, 20),
        ),
        ShapeElement(
            fill="#3090F080",
            stroke_color="#F0C030C0",
            stroke_width=60,
            rect=Rect(900, 300, 41, 20),
            rotation=90,
        ),
        TextElement(
            text="jour de fête",
            font=FontStyle(family="Liberation Sans", size=96, bold=True, italic=True),
            color="#FF8040C0",
            rect=Rect(100, 200, 700, 120),
            outline_width=4,
            outline_color="#FFFFFF",
        ),
    ],
    ids=[
        "text",
        "star",
        "rounded rectangle",
        "text with an outline and a shadow",
        "arrow turned, with a gradient and a shadow",
        "triangle turned by a quarter",
        "shadow cut by the corner of the menu",
        "stroke wider than its box",
        "stroke wider than its box, turned by a quarter",
        "outline of letters that overhang their box",
    ],
)
def test_a_picture_put_over_the_background_is_the_disc(
    preview: ModuleType, element: MenuElement
) -> None:
    """The picture goes where it says: at the corner of the box of its element, or before it
    when the element draws beyond its box.
    """
    menu = Menu(name="Menu", elements=[element])
    menu.background.color = "#203050FF"
    empty = copy.deepcopy(menu)
    empty.elements = []
    assert isinstance(element, TextElement | ShapeElement)
    picture = draw_element(element, preview.FONTS)
    composed = _background(empty, preview.FONTS)
    top = element.rect.y + picture.top
    composed.paste(picture.premultiplied(), picture.width, element.rect.x + picture.left, top)
    expected = _background(menu, preview.FONTS)

    got, wanted = composed.rgb(), expected.rgb()
    width = 3 * composed.width
    inside = range(max(0, top), min(composed.height, top + picture.height))
    outside = [row for row in range(composed.height) if row not in inside]
    assert all(got[row * width :][:width] == wanted[row * width :][:width] for row in outside)
    worst = max(
        abs(a - b)
        for row in inside
        for a, b in zip(got[row * width :][:width], wanted[row * width :][:width], strict=True)
    )
    assert worst <= 2


def test_a_picture_has_a_new_name_when_what_it_shows_changes(preview: ModuleType) -> None:
    button = Button(label="Lire", rect=Rect(0, 0, 400, 90))
    first = preview.picture_key(button, ButtonState.NORMAL)
    assert first != preview.picture_key(button, ButtonState.SELECTED)
    moved = copy.deepcopy(button)
    moved.rect = Rect(500, 600, 400, 90)
    assert preview.picture_key(moved, ButtonState.NORMAL) == first  # moved, not redrawn
    for change in ({"label": "Voir"}, {"rect": Rect(0, 0, 401, 90)}):
        other = copy.deepcopy(button)
        for field, value in change.items():
            setattr(other, field, value)
        assert preview.picture_key(other, ButtonState.NORMAL) != first
    assert preview.picture_key(ImageElement(), ButtonState.NORMAL) is None


def test_hidden_elements_and_pictures_of_files_are_not_drawn(preview: ModuleType) -> None:
    menu = Menu(
        name="Menu",
        elements=[
            TextElement(id="hidden", text="x", visible=False),
            ImageElement(id="image"),
        ],
    )
    assert preview.Pictures().of_menu(menu, ButtonState.NORMAL) == {}


def test_a_text_that_cannot_be_drawn_is_said(preview: ModuleType) -> None:
    menu = Menu(name="Menu", elements=[TextElement(id="t", text="日本語")])
    found = preview.Pictures().of_menu(menu, ButtonState.NORMAL)
    assert found["t"]["error"]


def test_the_pictures_not_asked_for_are_forgotten_beyond_the_budget(preview: ModuleType) -> None:
    pictures = preview.Pictures(budget=1)
    one = Menu(name="1", elements=[ShapeElement(id="a", rect=Rect(0, 0, 10, 10))])
    two = Menu(name="2", elements=[ShapeElement(id="b", rect=Rect(0, 0, 20, 20))])
    first = pictures.of_menu(one, ButtonState.NORMAL)["a"]["key"]
    assert pictures.pixels(first)  # asked for just now: kept, even beyond the budget
    pictures.of_menu(two, ButtonState.NORMAL)
    with pytest.raises(KeyError):
        pictures.pixels(first)
