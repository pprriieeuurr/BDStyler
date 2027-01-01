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

from bdstyler.core.effects import drawn_box, has_underlay
from bdstyler.core.project_io import project_from_dict, project_to_dict
from bdstyler.core.templates import build_template, templates
from bdstyler.models import (
    RGBA,
    Button,
    ButtonState,
    ButtonStyle,
    FontStyle,
    ImageElement,
    Menu,
    MenuElement,
    Project,
    Rect,
    ShapeElement,
    ShapeKind,
    TextElement,
)
from bdstyler.models.shapes import drawing
from bdstyler.raster.canvas import Canvas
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
            assert (picture["box_width"], picture["box_height"]) == (width, height)
            # A shadow or an outline goes around the box; without one, the picture is the box.
            left, top, right, bottom = drawn_box(element)
            assert (picture["left"], picture["top"]) == (left, top)
            assert (picture["width"], picture["height"]) == (right - left, bottom - top)
            if not has_underlay(element):
                assert (left, top, right, bottom) == (0, 0, width, height)
            size = 4 * picture["width"] * picture["height"]
            assert len(pictures.pixels(picture["key"])) == size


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
        (90, {"width": 200, "height": 301, "left": 0, "top": 0}),
        (270, {"width": 200, "height": 301, "left": 0, "top": 0}),
    ],
)
def test_the_picture_of_a_shape_turned_by_quarter_turns_is_the_box_it_fills(
    preview: ModuleType, rotation: int, picture: dict[str, int]
) -> None:
    """Turned a quarter turn, the triangle fills a box 200 wide and 301 high, 50 pixels inside
    its own box and 51 above it: the one that the phone handles. The picture is that box, and
    holds nothing of the box that the triangle had before the turn.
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
        ShapeElement(id="e", rect=Rect(300, 300, 101, 400), rotation=90, shadow=True),
    ],
    ids=["shadow of a text", "outline", "shadow of a shape", "quarter turn"],
)
def test_a_picture_larger_than_its_box_says_its_size_and_where_it_is(
    preview: ModuleType, element: TextElement | ShapeElement
) -> None:
    """What ``draw_element`` says from the box of the element, told from the box that the phone
    handles, which the picture holds; the same for an element that looks the same elsewhere,
    whose picture is not drawn again.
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


@pytest.mark.parametrize(
    ("element", "picture"),
    [
        (
            ShapeElement(id="e", rect=Rect(0, 500, 1920, 40), rotation=90),
            {"width": 40, "height": 1920, "left": 0, "top": 0},
        ),
        (
            ShapeElement(
                id="e",
                rect=Rect(900, 300, 301, 200),
                rotation=270,
                shadow=True,
                shadow_dx=-20,
                shadow_dy=10,
                shadow_blur=0,
            ),
            {"width": 221, "height": 312, "left": -21, "top": 0},
        ),
        (
            ShapeElement(id="e", rect=Rect(300, 300, 400, 10), rotation=30),
            {"width": 352, "height": 210, "left": 24, "top": -100},
        ),
        (
            ShapeElement(
                id="e",
                rect=Rect(300, 300, 40, 20),
                rotation=30,
                shadow=True,
                shadow_dx=5,
                shadow_dy=-7,
                shadow_blur=2,
            ),
            {"width": 54, "height": 48, "left": -3, "top": -19},
        ),
        (
            ShapeElement(id="e", rect=Rect(300, 300, 10, 400), rotation=60),
            {"width": 352, "height": 210, "left": -171, "top": 95},
        ),
    ],
    ids=[
        "quarter turn",
        "quarter turn and shadow",
        "free angle",
        "free angle and shadow",
        "free angle, standing",
    ],
)
def test_the_picture_of_a_turned_shape_is_no_larger_than_what_is_drawn_of_it(
    preview: ModuleType, element: ShapeElement, picture: dict[str, int]
) -> None:
    """A band across the menu, turned a quarter turn, is the box that the phone handles: 40
    pixels by 1920, and not the square that would hold the band before the turn as well. With a
    sharp shadow 20 pixels to its left, a shape has a picture that starts a pixel further.

    Turned by another angle, a shape keeps on the phone the box it had: a band 400 wide turned by
    30° only reaches 176 pixels each way from its middle, and its picture starts 24 pixels after
    the left of that box; it goes 105 pixels above and below the middle. A band that stands, 10
    wide and 400 high, turned by 60°, has a picture as large, which starts 95 pixels below the
    top of its box: a ``top`` above zero, as that ``left`` is.
    """
    pictures = preview.Pictures()
    found = pictures.of_menu(Menu(name="Menu", elements=[element]), ButtonState.NORMAL)["e"]
    box = element.extent
    assert found == {
        "key": preview.picture_key(element, ButtonState.NORMAL),
        **picture,
        "box_width": box.width,
        "box_height": box.height,
    }
    assert len(pictures.pixels(found["key"])) == 4 * picture["width"] * picture["height"]
    # From the box of the phone or from the one of the element, the same place in the menu.
    drawn = draw_element(element, preview.FONTS)
    place = box.x + found["left"], box.y + found["top"]
    assert place == (element.rect.x + drawn.left, element.rect.y + drawn.top)


@pytest.mark.parametrize("schema", [4, 5])
def test_the_picture_of_a_quarter_turn_of_version_1_2_or_1_3_is_the_one_that_it_drew(
    preview: ModuleType, schema: int
) -> None:
    """Versions 1.2 (schema 4) and 1.3 (schema 5) made an arrow turned a quarter turn in its box,
    60 wide and 800 high, and its picture was that box. Its file read again, the arrow has the box
    turned with it, 800 wide and 60 high, and the picture that it had, to the byte: not a square
    that holds both boxes.
    """
    written_before = project_to_dict(Project.new("Film"))
    written_before["schema_version"] = schema
    written_before["project"]["menus"][0]["elements"] = [
        {
            "kind": "shape",
            "id": "arrow",
            "name": "",
            "rect": {"x": 100, "y": 140, "width": 60, "height": 800},
            "visible": True,
            "locked": False,
            "group_id": None,
            "shape": "arrow",
            "fill": "#3090F080",
            "stroke_color": "#F0C030FF",
            "stroke_width": 7,
            "corner_radius": 0,
            "rotation": 90,
        }
    ]
    menu = project_from_dict(written_before).menus[0]
    (arrow,) = menu.elements
    assert isinstance(arrow, ShapeElement)
    assert (arrow.rect, arrow.rotation) == (Rect(-270, 510, 800, 60), 90)
    assert arrow.extent == Rect(100, 140, 60, 800)

    pictures = preview.Pictures()
    key = preview.picture_key(arrow, ButtonState.NORMAL)
    assert pictures.of_menu(menu, ButtonState.NORMAL)["arrow"] == {
        "key": key,
        "width": 60,
        "height": 800,
        "left": 0,
        "top": 0,
        "box_width": 60,
        "box_height": 800,
    }
    color, ring = drawing(ShapeKind.ARROW, 60, 800, 0, 90, 7)
    canvas = Canvas(60, 800)
    canvas.fill([list(color)], RGBA.from_hex("#3090F080"))
    canvas.fill([list(outline) for outline in ring], RGBA.from_hex("#F0C030FF"))
    assert pictures.pixels(key) == canvas.premultiplied()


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
    # name_title_id: the title whose name the text shows; the text is what is drawn
    apart = {"id", "name", "visible", "locked", "group_id", "name_title_id"}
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


def test_the_outline_and_the_shadow_of_a_label_are_part_of_the_name_of_its_pictures(
    preview: ModuleType,
) -> None:
    button = Button(label="Lire", rect=Rect(0, 0, 400, 90))

    def name(style: ButtonStyle) -> str | None:
        return preview.picture_key(dataclasses.replace(button, style=style), ButtonState.NORMAL)

    plain = button.style
    first = name(plain)
    # switched off, they draw nothing: the name stays what it was
    assert name(dataclasses.replace(plain, text_outline_color="#FF0000", text_shadow_dx=9)) == first
    outlined = dataclasses.replace(plain, text_outline_width=3)
    shadowed = dataclasses.replace(plain, text_shadow=True)
    assert len({first, name(outlined), name(shadowed)}) == 3
    lit = dataclasses.replace(outlined, text_shadow=True)
    for field in ("outline_color", "outline_width", "shadow_color", "shadow_dx", "shadow_dy"):
        changed = {f"text_{field}": another(getattr(lit, f"text_{field}"))}
        assert name(dataclasses.replace(lit, **changed)) != name(lit), field
    assert name(dataclasses.replace(lit, text_shadow_blur=0)) != name(lit)


def test_the_shape_of_a_button_is_part_of_the_name_of_its_pictures(preview: ModuleType) -> None:
    """A shape chosen on the computer (issue #40) redraws the pictures that the phone kept. A
    rectangle, the shape of every button until now, adds nothing to the name.
    """
    button = Button(label="Lire", rect=Rect(0, 0, 400, 90))
    names = set()
    for shape in ShapeKind:
        shaped = copy.deepcopy(button)
        shaped.style.shape = shape
        names.add(preview.picture_key(shaped, ButtonState.NORMAL))
    assert len(names) == len(ShapeKind)
    assert preview.picture_key(button, ButtonState.NORMAL) in names  # the rectangle's


def test_a_button_that_shows_a_video_is_drawn_with_the_play_sign_whatever_the_video(
    preview: ModuleType,
) -> None:
    """The phone draws the sign where a button will show a video (the picture is taken from the
    video when the disc is compiled): which video, and where in it, is no part of the name of its
    picture, that there is one is (the sign is drawn, the box is not).
    """
    plain = Button(label="Lire", rect=Rect(0, 0, 480, 90))
    video = copy.deepcopy(plain)
    video.thumbnail_title_id, video.thumbnail_time_ms = "film-1", 5_000
    pictures = preview.Pictures()

    def drawn(button: Button) -> tuple[str, bytes]:
        found = pictures.of_menu(Menu(name="Menu", elements=[button]), ButtonState.NORMAL)
        key = found[button.id]["key"]
        return key, pictures.pixels(key)

    key, pixels = drawn(video)
    assert key != drawn(plain)[0]  # the sign is on one and not on the other
    assert pixels != drawn(plain)[1]
    for change in ({"thumbnail_title_id": "film-2"}, {"thumbnail_time_ms": 61_000}):
        other = copy.deepcopy(video)
        for field, value in change.items():
            setattr(other, field, value)
        assert preview.picture_key(other, ButtonState.NORMAL) == key
        assert drawn(other) == (key, pixels)  # the same picture: nothing is drawn again for it


def test_the_widest_border_of_a_button_that_shows_a_video_is_part_of_the_name_of_each_picture(
    preview: ModuleType,
) -> None:
    """The sign and the label of a button that shows a video start inside the widest of the borders
    of its three states, so the picture of one state changes when the border of another does, and a
    stale one would stay on the phone. A button without a video is not drawn by it: the borders of
    the other states change nothing of its picture, nor of its name.
    """
    plain = Button(label="Lire", rect=Rect(0, 0, 480, 90))
    video = copy.deepcopy(plain)
    video.thumbnail_title_id = "film-1"
    for state, other in (
        (ButtonState.NORMAL, ButtonState.SELECTED),
        (ButtonState.NORMAL, ButtonState.ACTIVATED),
        (ButtonState.SELECTED, ButtonState.ACTIVATED),
    ):
        for button, renamed in ((video, True), (plain, False)):
            wider = copy.deepcopy(button)
            wider.style.for_state(other).border_width = 9
            first = preview.picture_key(button, state)
            assert (preview.picture_key(wider, state) != first) is renamed, (state, other)
    # a border that stays within the padding that every button has moves nothing: the same name
    narrow = copy.deepcopy(video)
    narrow.style.for_state(ButtonState.SELECTED).border_width = 3
    assert preview.picture_key(narrow, ButtonState.NORMAL) == preview.picture_key(
        video, ButtonState.NORMAL
    )


def test_a_picture_of_a_video_button_drawn_before_a_border_changed_is_not_served_again(
    preview: ModuleType,
) -> None:
    """The same, in what the editor is given: the key of the picture of the normal state changes
    when the border of the selected one grows, and the pixels do, so the old ones are not served.
    """
    video = Button(label="Lire", rect=Rect(0, 0, 480, 90), thumbnail_title_id="film-1")
    wider = copy.deepcopy(video)
    wider.style.for_state(ButtonState.SELECTED).border_width = 9
    pictures = preview.Pictures()

    def drawn(button: Button) -> tuple[str, bytes]:
        found = pictures.of_menu(Menu(name="Menu", elements=[button]), ButtonState.NORMAL)
        key = found[button.id]["key"]
        return key, pictures.pixels(key)

    (key, pixels), (new_key, new_pixels) = drawn(video), drawn(wider)
    assert pixels != new_pixels
    assert key != new_key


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


def test_beyond_the_budget_the_picture_asked_for_longest_ago_is_the_one_forgotten(
    preview: ModuleType,
) -> None:
    """Three pictures of 400 bytes and room for two. The first, asked for again after the second,
    is the latest of the two when the third comes: the second is forgotten, and only it, for two
    pictures fit.
    """
    pictures = preview.Pictures(budget=800)
    menus = [
        Menu(name=fill, elements=[ShapeElement(id="e", rect=Rect(0, 0, 10, 10), fill=fill)])
        for fill in ("#FF0000", "#00FF00", "#0000FF")
    ]

    def asked(menu: Menu) -> str:
        key: str = pictures.of_menu(menu, ButtonState.NORMAL)["e"]["key"]
        assert len(pictures.pixels(key)) == 400
        return key

    first, second = asked(menus[0]), asked(menus[1])
    assert asked(menus[0]) == first
    third = asked(menus[2])
    assert len({first, second, third}) == 3
    assert pictures.pixels(first) and pictures.pixels(third)
    with pytest.raises(KeyError):
        pictures.pixels(second)
