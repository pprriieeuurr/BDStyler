"""The pictures of the menus for the editor of the Android application
(``bdstyler_android.preview``): the same drawing as the disc, element by element.
"""

from __future__ import annotations

import copy
import dataclasses
import enum
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType
from typing import Any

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
            assert (picture["left"], picture["top"]) == (0, 0)  # no effect: nothing but its box
            assert (picture["box_width"], picture["box_height"]) == (width, height)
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
        ShapeElement(
            shape=ShapeKind.ELLIPSE,
            fill="#20E060C0",
            stroke_color="#F0C030FF",
            stroke_width=8,
            rect=Rect(700, 400, 400, 180),
            rotation=45,
        ),
        ShapeElement(
            shape=ShapeKind.ARROW,
            fill="#3090F0FF",
            rect=Rect(1500, 500, 400, 121),
            rotation=270,
            gradient=True,
            gradient_color="#F0C03080",
            gradient_angle=0,
            shadow=True,
            shadow_dx=30,
            shadow_dy=-12,
        ),
        TextElement(
            text="Été à Noël",
            rect=Rect(1300, 950, 600, 120),
            shadow=True,
            shadow_color="#FF0000FF",
            shadow_dx=-40,
            shadow_dy=25,
            shadow_blur=0,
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
        "ellipse turned",
        "arrow turned by three quarters, with a gradient and a shadow",
        "sharp shadow cut by the edges of the menu",
    ],
)
def test_a_picture_put_over_the_background_is_the_disc(
    preview: ModuleType, element: MenuElement
) -> None:
    """The picture goes where it says: at the corner of the box by which the phone handles its
    element, or before it when the element draws beyond that box.
    """
    menu = Menu(name="Menu", elements=[element])
    menu.background.color = "#203050FF"
    empty = copy.deepcopy(menu)
    empty.elements = []
    pictures = preview.Pictures()
    picture = pictures.of_menu(menu, ButtonState.NORMAL)[element.id]
    pixels = pictures.pixels(picture["key"])
    assert len(pixels) == 4 * picture["width"] * picture["height"]
    box = element.extent
    left, top = box.x + picture["left"], box.y + picture["top"]
    composed = _background(empty, preview.FONTS)
    composed.paste(pixels, picture["width"], left, top)
    expected = _background(menu, preview.FONTS)

    got, wanted = composed.rgb(), expected.rgb()
    width = 3 * composed.width
    inside = range(max(0, top), min(composed.height, top + picture["height"]))
    outside = [row for row in range(composed.height) if row not in inside]
    assert all(got[row * width :][:width] == wanted[row * width :][:width] for row in outside)
    worst = max(
        abs(a - b)
        for row in inside
        for a, b in zip(got[row * width :][:width], wanted[row * width :][:width], strict=True)
    )
    assert worst <= 2


@pytest.mark.parametrize(
    ("rotation", "picture"),
    [
        (0, {"width": 301, "height": 200, "left": 0, "top": 0}),
        (180, {"width": 301, "height": 200, "left": 0, "top": 0}),
        (90, {"width": 301, "height": 301, "left": -50, "top": 0}),
        (270, {"width": 301, "height": 301, "left": -50, "top": 0}),
    ],
)
def test_the_picture_of_a_shape_turned_by_quarter_turns_is_placed_from_the_box_it_fills(
    preview: ModuleType, rotation: int, picture: dict[str, int]
) -> None:
    """Turned a quarter turn, the triangle fills a box 200 wide and 301 high, 50 pixels inside
    its own box and 51 above it. The picture holds both boxes: it starts with the one that the
    phone handles at the top, and 50 pixels before it at the left.
    """
    triangle = ShapeElement(
        id="t", shape=ShapeKind.TRIANGLE, rect=Rect(900, 300, 301, 200), rotation=rotation
    )
    turned = rotation in (90, 270)
    assert triangle.extent == (Rect(950, 249, 200, 301) if turned else triangle.rect)
    found = preview.Pictures().of_menu(Menu(name="Menu", elements=[triangle]), ButtonState.NORMAL)
    box = {"box_width": triangle.extent.width, "box_height": triangle.extent.height}
    assert found["t"] == {
        "key": preview.picture_key(triangle, ButtonState.NORMAL),
        **picture,
        **box,
    }


@pytest.mark.parametrize(
    "element",
    [
        TextElement(id="e", text="Noël", rect=Rect(300, 300, 400, 100), shadow=True),
        TextElement(id="e", text="Noël", rect=Rect(300, 300, 400, 100), outline_width=12),
        ShapeElement(
            id="e",
            shape=ShapeKind.STAR,
            rect=Rect(300, 300, 300, 286),
            shadow=True,
            shadow_dx=-80,
            shadow_dy=120,
            shadow_blur=30,
        ),
        ShapeElement(id="e", shape=ShapeKind.BANNER, rect=Rect(300, 300, 560, 130), rotation=30),
        ShapeElement(id="e", rect=Rect(300, 300, 101, 400), rotation=90, shadow=True),
    ],
    ids=["shadow of a text", "outline", "shadow of a shape", "free angle", "quarter turn"],
)
def test_a_picture_larger_than_its_box_says_its_size_and_where_it_is(
    preview: ModuleType, element: TextElement | ShapeElement
) -> None:
    """What ``draw_element`` says from the box of the element, told from the box that the phone
    handles; the same for an element that looks the same elsewhere, whose picture is not drawn
    again.
    """
    drawn = draw_element(element, preview.FONTS)
    rect, box = element.rect, element.extent
    pictures = preview.Pictures()
    menu = Menu(name="Menu", elements=[element])
    picture = pictures.of_menu(menu, ButtonState.NORMAL)["e"]
    assert (picture["width"], picture["height"]) == (drawn.width, drawn.height)
    assert picture["width"] > box.width or picture["height"] > box.height
    assert (picture["left"], picture["top"]) == (
        drawn.left - (box.x - rect.x),
        drawn.top - (box.y - rect.y),
    )
    assert picture["left"] <= 0 and picture["top"] <= 0
    assert picture["left"] + picture["width"] >= box.width
    assert picture["top"] + picture["height"] >= box.height
    assert (picture["box_width"], picture["box_height"]) == (box.width, box.height)
    assert pictures.pixels(picture["key"]) == drawn.premultiplied()

    twin = dataclasses.replace(element, id="twin", rect=rect.moved(-123, 45))
    menu.elements.append(twin)
    again = pictures.of_menu(menu, ButtonState.NORMAL)
    assert again == {"e": picture, "twin": picture}
    assert pictures.pixels(picture["key"]) is pictures.pixels(again["twin"]["key"])


def another(value: Any) -> Any:
    """A value that a field holding ``value`` takes as well, and that is not it."""
    if isinstance(value, bool):
        return not value
    if isinstance(value, int):
        return value + 1
    if isinstance(value, enum.Enum):
        return next(each for each in type(value) if each is not value)
    if isinstance(value, FontStyle):
        return dataclasses.replace(value, size=value.size + 1)
    if isinstance(value, Rect):
        return Rect(value.x, value.y, value.width, value.height + 1)
    assert isinstance(value, str), value
    return "#123456" if value.startswith("#") else value + "!"


@pytest.mark.parametrize(
    "element",
    [TextElement(rect=Rect(100, 200, 700, 120)), ShapeElement(rect=Rect(100, 200, 360, 220))],
    ids=["text", "shape"],
)
def test_every_field_that_a_picture_shows_is_in_its_name(
    preview: ModuleType, element: TextElement | ShapeElement
) -> None:
    """A field of the model left out of the name would leave on the phone the picture drawn
    before it changed. Only what says which element it is, and where, is no part of the name.
    """
    apart = {"id", "name", "visible", "locked", "group_id"}
    first = preview.picture_key(element, ButtonState.NORMAL)
    for field in dataclasses.fields(element):
        value = getattr(element, field.name)
        other = "other" if field.name in apart - {"visible", "locked"} else another(value)
        changed = dataclasses.replace(element, **{field.name: other})
        same = preview.picture_key(changed, ButtonState.NORMAL) == first
        assert same is (field.name in apart), field.name
    moved = dataclasses.replace(element, rect=element.rect.moved(-40, 300))
    assert preview.picture_key(moved, ButtonState.NORMAL) == first  # moved, not redrawn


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
    assert preview.picture_key(ImageElement(opacity=40), ButtonState.NORMAL) is None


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
