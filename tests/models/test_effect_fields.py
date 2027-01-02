"""The graphic effects of the menu elements (outline and shadow of a text, opacity of an image,
gradient, shadow and angle of a shape): defaults, JSON round trip, limits; and the extent of an
element in its menu.
"""

from __future__ import annotations

import dataclasses
import json
import random
from typing import Any

import pytest

from bdstyler.models import (
    SHADOW,
    Button,
    ButtonStyle,
    ImageElement,
    Menu,
    Project,
    Rect,
    SerializationError,
    ShapeElement,
    ShapeKind,
    TextElement,
    from_jsonable,
    shapes,
    to_jsonable,
)
from bdstyler.models.base import BLUR_LIMIT, OUTLINE_LIMIT, SHADOW_OFFSET_LIMIT

SHADOW_DEFAULTS = {
    "shadow": False,
    "shadow_color": "#00000099",
    "shadow_dx": 4,
    "shadow_dy": 4,
    "shadow_blur": 6,
}
#: What schema 6 adds to each kind of element, with the value that draws nothing new.
DEFAULTS: dict[type, dict[str, Any]] = {
    TextElement: {"outline_color": "#000000FF", "outline_width": 0, **SHADOW_DEFAULTS},
    ImageElement: {"opacity": 100},
    ShapeElement: {
        "gradient": False,
        "gradient_color": "#1E3A8ACC",
        "gradient_angle": 90,
        **SHADOW_DEFAULTS,
    },
}
KINDS = list(DEFAULTS)
#: Each bounded number: the lowest and the highest value its element takes.
LIMITS = [
    (TextElement, "outline_width", 0, 100),
    (TextElement, "shadow_dx", -500, 500),
    (TextElement, "shadow_dy", -500, 500),
    (TextElement, "shadow_blur", 0, 100),
    (ImageElement, "opacity", 0, 100),
    (ShapeElement, "rotation", 0, 359),
    (ShapeElement, "gradient_angle", 0, 359),
    (ShapeElement, "shadow_dx", -500, 500),
    (ShapeElement, "shadow_dy", -500, 500),
    (ShapeElement, "shadow_blur", 0, 100),
]
COLORS = [
    (TextElement, "outline_color"),
    (TextElement, "shadow_color"),
    (ShapeElement, "gradient_color"),
    (ShapeElement, "shadow_color"),
]


def reloaded(value: Any, cls: type) -> Any:
    """``value`` written as JSON text, then read back."""
    return from_jsonable(cls, json.loads(json.dumps(to_jsonable(value))))


def decorated_text() -> TextElement:
    return TextElement(
        text="Titre",
        outline_color="#112233FF",
        outline_width=3,
        shadow=True,
        shadow_color="#44556677",
        shadow_dx=-7,
        shadow_dy=9,
        shadow_blur=0,
    )


def decorated_shape() -> ShapeElement:
    return ShapeElement(
        shape=ShapeKind.STAR,
        rotation=33,
        gradient=True,
        gradient_color="#FFEEDDCC",
        gradient_angle=270,
        shadow=True,
        shadow_color="#00000040",
        shadow_dx=12,
        shadow_dy=-12,
        shadow_blur=20,
    )


class TestDefaults:
    @pytest.mark.parametrize("kind", KINDS)
    def test_a_new_element_has_no_effect(self, kind: type) -> None:
        element = kind()
        assert {name: getattr(element, name) for name in DEFAULTS[kind]} == DEFAULTS[kind]

    def test_a_shadow_is_translucent_black_until_another_color_is_chosen(self) -> None:
        assert SHADOW == "#00000099"
        assert TextElement().shadow_color == ShapeElement().shadow_color == SHADOW

    def test_the_limits_are_wider_than_what_the_editor_offers(self) -> None:
        assert (OUTLINE_LIMIT, SHADOW_OFFSET_LIMIT, BLUR_LIMIT) == (100, 500, 100)

    @pytest.mark.parametrize("kind", KINDS)
    def test_they_are_written_in_the_file_after_the_fields_that_were_there(
        self, kind: type
    ) -> None:
        data = to_jsonable(kind())
        assert {name: data[name] for name in DEFAULTS[kind]} == DEFAULTS[kind]
        assert list(data)[-len(DEFAULTS[kind]) :] == list(DEFAULTS[kind])

    def test_a_button_has_none_of_them_among_its_own_fields(self) -> None:
        """Those of its label are in its style (:class:`TestLabelOfAButton`)."""
        new = {name for fields in DEFAULTS.values() for name in fields}
        assert not new & set(to_jsonable(Button()))

    @pytest.mark.parametrize("kind", KINDS)
    def test_a_file_without_them_loads_with_the_defaults(self, kind: type) -> None:
        element = kind(name="ancien", rect=Rect(10, 20, 300, 100))
        data = to_jsonable(element)
        for name in DEFAULTS[kind]:
            del data[name]
        loaded = from_jsonable(kind, data)
        assert loaded == element
        assert {name: getattr(loaded, name) for name in DEFAULTS[kind]} == DEFAULTS[kind]


class TestRoundTrip:
    def test_a_text_keeps_its_outline_and_its_shadow(self) -> None:
        text = decorated_text()
        data = to_jsonable(text)
        assert {name: data[name] for name in DEFAULTS[TextElement]} == {
            "outline_color": "#112233FF",
            "outline_width": 3,
            "shadow": True,
            "shadow_color": "#44556677",
            "shadow_dx": -7,
            "shadow_dy": 9,
            "shadow_blur": 0,
        }
        assert reloaded(text, TextElement) == text

    def test_an_image_keeps_its_opacity(self) -> None:
        image = ImageElement(opacity=35)
        assert to_jsonable(image)["opacity"] == 35
        assert reloaded(image, ImageElement) == image

    def test_a_shape_keeps_its_angle_its_gradient_and_its_shadow(self) -> None:
        shape = decorated_shape()
        data = to_jsonable(shape)
        assert data["rotation"] == 33
        assert {name: data[name] for name in DEFAULTS[ShapeElement]} == {
            "gradient": True,
            "gradient_color": "#FFEEDDCC",
            "gradient_angle": 270,
            "shadow": True,
            "shadow_color": "#00000040",
            "shadow_dx": 12,
            "shadow_dy": -12,
            "shadow_blur": 20,
        }
        assert reloaded(shape, ShapeElement) == shape

    @pytest.mark.parametrize(("kind", "field"), COLORS)
    def test_a_color_is_kept_in_one_form(self, kind: type, field: str) -> None:
        """Upper case with its opacity: the palette compares and cuts these texts."""
        assert getattr(kind(**{field: "#a1b2c3"}), field) == "#A1B2C3FF"
        assert getattr(kind(**{field: "#a1b2c34d"}), field) == "#A1B2C34D"
        data = to_jsonable(kind())
        data[field] = "#a1b2c3"  # a file corrected by hand
        assert getattr(from_jsonable(kind, data), field) == "#A1B2C3FF"

    def test_a_menu_is_equal_after_the_round_trip(self) -> None:
        menu = Menu(elements=[decorated_shape(), decorated_text(), ImageElement(opacity=0)])
        loaded = reloaded(menu, Menu)
        assert loaded == menu
        assert [type(element) for element in loaded.elements] == [
            ShapeElement,
            TextElement,
            ImageElement,
        ]

    def test_a_whole_project_is_equal_after_the_round_trip(self, sample_project: Project) -> None:
        banner, title, logo = sample_project.menus[0].elements[:3]
        assert isinstance(banner, ShapeElement) and isinstance(title, TextElement)
        assert isinstance(logo, ImageElement)
        banner.gradient, banner.gradient_angle, banner.rotation = True, 45, 180
        title.outline_width, title.shadow, title.shadow_blur = 4, True, 12
        logo.opacity = 60
        assert reloaded(sample_project, Project) == sample_project


class TestLimits:
    """Numbers that draw nothing sensible are refused where they are read, as those of a size."""

    @pytest.mark.parametrize(("kind", "field", "low", "high"), LIMITS)
    def test_the_limits_themselves_are_allowed(
        self, kind: type, field: str, low: int, high: int
    ) -> None:
        for value in (low, high):
            element = kind(**{field: value})
            assert getattr(reloaded(element, kind), field) == value

    @pytest.mark.parametrize(("kind", "field", "low", "high"), LIMITS)
    def test_one_beyond_is_refused_and_the_message_names_the_field(
        self, kind: type, field: str, low: int, high: int
    ) -> None:
        for value in (low - 1, high + 1, -(2**40), 2**40):
            said = f"{kind.__name__}.{field} : valeur {value} hors limites (de {low} à {high})"
            with pytest.raises(ValueError) as refused:
                kind(**{field: value})
            assert str(refused.value) == said
            data = to_jsonable(Menu(elements=[Button(), kind()]))
            data["elements"][1][field] = value
            with pytest.raises(SerializationError) as unread:
                from_jsonable(Menu, data)
            assert (unread.value.path, unread.value.reason) == ("elements[1]", said)

    @pytest.mark.parametrize(("kind", "field"), COLORS)
    def test_what_is_not_a_color_is_refused(self, kind: type, field: str) -> None:
        for value in ("rouge", "#12345", ""):
            with pytest.raises(ValueError, match="Couleur invalide"):
                kind(**{field: value})
            data = to_jsonable(Menu(elements=[kind()]))
            data["elements"][0][field] = value
            with pytest.raises(SerializationError, match="Couleur invalide") as unread:
                from_jsonable(Menu, data)
            assert unread.value.path == "elements[0]"

    @pytest.mark.parametrize(
        ("kind", "field", "value"),
        [
            (TextElement, "shadow", 1),
            (TextElement, "shadow", "true"),
            (TextElement, "outline_width", "3"),
            (TextElement, "outline_width", 2.5),
            (TextElement, "outline_color", 0),
            (TextElement, "shadow_dx", None),
            (TextElement, "shadow_dy", True),
            (ImageElement, "opacity", 50.5),
            (ImageElement, "opacity", True),
            (ImageElement, "opacity", "100 %"),
            (ShapeElement, "gradient", 0),
            (ShapeElement, "gradient", None),
            (ShapeElement, "gradient_angle", [90]),
            (ShapeElement, "gradient_color", None),
            (ShapeElement, "rotation", 45.5),
            (ShapeElement, "shadow_blur", {"radius": 6}),
        ],
    )
    def test_a_file_with_a_value_of_another_kind_is_refused_at_its_place(
        self, kind: type, field: str, value: object
    ) -> None:
        data = to_jsonable(Menu(elements=[kind()]))
        data["elements"][0][field] = value
        with pytest.raises(SerializationError) as unread:
            from_jsonable(Menu, data)
        assert unread.value.path == f"elements[0].{field}"

    def test_a_whole_number_written_with_a_decimal_point_is_read(self) -> None:
        data = to_jsonable(ShapeElement())
        data.update(rotation=45.0, gradient_angle=180.0, shadow_dx=-3.0)
        loaded = from_jsonable(ShapeElement, data)
        assert (loaded.rotation, loaded.gradient_angle, loaded.shadow_dx) == (45, 180, -3)
        assert type(loaded.rotation) is int


#: What schema 16 adds to the style of a button: the outline and the shadow of its label, named as
#: those of a text, with the same defaults.
LABEL_DEFAULTS = {f"text_{name}": value for name, value in DEFAULTS[TextElement].items()}
LABEL_LIMITS = [
    ("text_outline_width", 0, 100),
    ("text_shadow_dx", -500, 500),
    ("text_shadow_dy", -500, 500),
    ("text_shadow_blur", 0, 100),
]
LABEL_COLORS = ["text_outline_color", "text_shadow_color"]


class TestLabelOfAButton:
    def test_a_new_button_has_none(self) -> None:
        style = Button().style
        assert {name: getattr(style, name) for name in LABEL_DEFAULTS} == LABEL_DEFAULTS
        data = to_jsonable(Button())["style"]
        assert {name: data[name] for name in LABEL_DEFAULTS} == LABEL_DEFAULTS
        assert list(data)[-len(LABEL_DEFAULTS) :] == list(LABEL_DEFAULTS)

    def test_a_file_without_them_loads_with_the_defaults(self) -> None:
        button = Button(name="ancien", rect=Rect(10, 20, 300, 100))
        data = to_jsonable(button)
        for name in LABEL_DEFAULTS:
            del data["style"][name]
        assert from_jsonable(Button, data) == button

    def test_a_button_keeps_them(self) -> None:
        button = Button()
        button.style = dataclasses.replace(
            button.style,
            text_outline_color="#112233FF",
            text_outline_width=3,
            text_shadow=True,
            text_shadow_color="#44556677",
            text_shadow_dx=-7,
            text_shadow_dy=9,
            text_shadow_blur=0,
        )
        assert reloaded(button, Button) == button

    @pytest.mark.parametrize(("field", "low", "high"), LABEL_LIMITS)
    def test_the_limits_are_those_of_a_text(self, field: str, low: int, high: int) -> None:
        for value in (low, high):
            assert getattr(ButtonStyle(**{field: value}), field) == value
        for value in (low - 1, high + 1):
            with pytest.raises(ValueError) as refused:
                ButtonStyle(**{field: value})
            said = f"ButtonStyle.{field} : valeur {value} hors limites (de {low} à {high})"
            assert str(refused.value) == said

    @pytest.mark.parametrize("field", LABEL_COLORS)
    def test_a_color_is_kept_in_one_form(self, field: str) -> None:
        assert getattr(ButtonStyle(**{field: "#a1b2c3"}), field) == "#A1B2C3FF"
        with pytest.raises(ValueError, match="Couleur invalide"):
            ButtonStyle(**{field: "rouge"})


class TestExtent:
    """The box by which an element is placed in its menu: its rectangle, but the box it fills for
    a shape turned a quarter turn.
    """

    @pytest.mark.parametrize("kind", [Button, TextElement, ImageElement])
    def test_what_does_not_turn_is_placed_by_its_rectangle(self, kind: type) -> None:
        element = kind(rect=Rect(10, 20, 300, 100))
        assert element.extent is element.rect
        elsewhere = Rect(-5, 7, 31, 900)
        assert element.extent_of(elsewhere) is elsewhere
        assert element.rect_of(elsewhere) is elsewhere

    def test_an_outline_and_a_shadow_do_not_count(self) -> None:
        rect = Rect(10, 20, 300, 100)
        text = TextElement(
            rect=rect, outline_width=50, shadow=True, shadow_dx=200, shadow_dy=-200, shadow_blur=50
        )
        shape = ShapeElement(rect=rect, shadow=True, shadow_dx=-200, shadow_dy=200, shadow_blur=50)
        assert text.extent == rect and shape.extent == rect

    @pytest.mark.parametrize("shape", list(ShapeKind))
    def test_a_shape_turned_a_quarter_turn_is_placed_by_the_box_it_fills(
        self, shape: ShapeKind
    ) -> None:
        rect = Rect(10, 20, 301, 100)
        assert ShapeElement(shape=shape, rect=rect).extent is rect
        assert ShapeElement(shape=shape, rect=rect, rotation=180).extent is rect
        assert ShapeElement(shape=shape, rect=rect, rotation=90).extent == Rect(110, -81, 100, 301)
        assert ShapeElement(shape=shape, rect=rect, rotation=270).extent == Rect(110, -81, 100, 301)

    @pytest.mark.parametrize("shape", list(ShapeKind))
    def test_at_any_other_angle_the_box_of_a_shape_does_not_turn(self, shape: ShapeKind) -> None:
        """The shape goes beyond its box, and beyond its menu, where it is cut: a band as wide as
        the menu, tilted by one degree, is still inside it.
        """
        rect = Rect(0, 500, 1920, 80)
        for rotation in (1, 45, 200, 359):
            assert ShapeElement(shape=shape, rect=rect, rotation=rotation).extent is rect

    def test_the_extent_follows_the_element(self) -> None:
        shape = ShapeElement(shape=ShapeKind.ARROW, rect=Rect(0, 0, 300, 100))
        shape.rotation = 90
        assert shape.extent == Rect(100, -100, 100, 300)
        shape.rect = Rect(500, 500, 100, 100)
        assert shape.extent == Rect(500, 500, 100, 100)

    @pytest.mark.parametrize("rotation", [0, 30, 90, 180, 270])
    @pytest.mark.parametrize("width", [300, 301])
    def test_the_rectangle_of_an_extent_is_the_one_placed_by_it(
        self, rotation: int, width: int
    ) -> None:
        """What a field that shows the extent writes: the element is not changed."""
        shape = ShapeElement(shape=ShapeKind.ARROW, rect=Rect(0, 0, 50, 50), rotation=rotation)
        extent = Rect(10, 20, width, 100)
        rect = shape.rect_of(extent)
        assert shape.extent_of(rect) == extent
        assert rect == shapes.unturned(extent, rotation)
        assert (rect == extent) is (rotation % 180 != 90)
        assert shape.rect == Rect(0, 0, 50, 50)

    def test_the_extent_of_another_rectangle_is_that_of_the_element_placed_there(self) -> None:
        """What a drag asks before it moves anything: the element is not changed."""
        shape = ShapeElement(shape=ShapeKind.ARROW, rect=Rect(0, 0, 300, 100), rotation=270)
        there = Rect(10, 20, 301, 100)
        assert shape.extent_of(there) == shapes.extent(there, 270) == Rect(110, -81, 100, 301)
        assert shape.rect == Rect(0, 0, 300, 100)
        shape.rotation = 30
        assert shape.extent_of(there) is there
        shape.rect = there
        assert shape.extent == shape.extent_of(there)


class TestKeptInside:
    """An element moved, never resized, so that the box by which it is placed lies in bounds."""

    FRAME = Rect(0, 0, 1920, 1080)

    @pytest.mark.parametrize("kind", [Button, TextElement, ImageElement, ShapeElement])
    @pytest.mark.parametrize(
        "rect",
        [
            Rect(100, 100, 300, 100),  # inside: it stays
            Rect(-50, 1000, 300, 100),  # beyond two edges
            Rect(1900, -30, 300, 100),
            Rect(5000, 5000, 1, 1),
            Rect(-10, -10, 3000, 2000),  # larger than the frame: at its corner
            Rect(700, 20, 3000, 100),
        ],
    )
    def test_what_does_not_turn_is_brought_back_as_its_rectangle_is(
        self, kind: type, rect: Rect
    ) -> None:
        element = kind(rect=Rect(0, 0, 10, 10))
        assert element.kept_inside(rect, self.FRAME) == rect.clamped_into(self.FRAME)
        assert element.rect == Rect(0, 0, 10, 10)  # asked, not done

    @pytest.mark.parametrize("rotation", [90, 270])
    def test_a_shape_turned_a_quarter_turn_is_brought_back_by_the_box_it_fills(
        self, rotation: int
    ) -> None:
        shape = ShapeElement(shape=ShapeKind.ARROW, rotation=rotation)
        # Lying 301 × 100, it stands 100 × 301: what stands must be in the frame.
        for rect in (
            Rect(-200, 300, 301, 100),
            Rect(1800, 300, 301, 100),
            Rect(500, -40, 301, 100),
            Rect(500, 1050, 301, 100),
            Rect(-999, 9999, 301, 100),
        ):
            kept = shape.kept_inside(rect, self.FRAME)
            assert (kept.width, kept.height) == (301, 100)
            assert self.FRAME.contains(shape.extent_of(kept))
            # ... and by no more than it takes: the extent is the one brought back.
            assert shape.extent_of(kept) == shape.extent_of(rect).clamped_into(self.FRAME)
        # Its rectangle may well be out of the frame: here it starts 100 pixels left of it.
        assert shape.kept_inside(Rect(-200, 300, 301, 100), self.FRAME) == Rect(-100, 300, 301, 100)
        # Already inside, though its rectangle is not: it stays.
        standing = Rect(-100, 101, 301, 100)
        assert shape.extent_of(standing) == Rect(0, 0, 100, 301)
        assert shape.kept_inside(standing, self.FRAME) == standing

    def test_a_shape_too_tall_once_turned_starts_at_the_corner(self) -> None:
        shape = ShapeElement(shape=ShapeKind.ARROW, rotation=90)
        kept = shape.kept_inside(Rect(400, 400, 1500, 100), self.FRAME)
        assert shape.extent_of(kept) == Rect(1100, 0, 100, 1500)

    def test_at_any_other_angle_only_the_rectangle_counts(self) -> None:
        shape = ShapeElement(shape=ShapeKind.ARROW, rotation=45)
        for rect in (Rect(0, 0, 300, 300), Rect(-50, 1000, 300, 300), Rect(0, 500, 1920, 80)):
            assert shape.kept_inside(rect, self.FRAME) == rect.clamped_into(self.FRAME)

    @pytest.mark.parametrize("kind", [Button, TextElement, ImageElement, ShapeElement])
    def test_it_is_worked_out_and_never_written_in_the_file(self, kind: type) -> None:
        assert "extent" not in {field.name for field in dataclasses.fields(kind)}
        data = to_jsonable(kind(rect=Rect(1, 2, 30, 40)))
        assert "extent" not in data
        data["extent"] = {"x": 0, "y": 0, "width": 9, "height": 9}  # ignored, like any other key
        assert from_jsonable(kind, data).extent == Rect(1, 2, 30, 40)
        with pytest.raises(TypeError):
            kind(extent=Rect(0, 0, 9, 9))


class TestInFrame:
    """Whether an element is in the frame of its menu: its rectangle inside it, but a shape as
    long as it has a pixel there, lying or standing, whatever its angle.
    """

    FRAME = Rect(0, 0, 1920, 1080)

    @pytest.mark.parametrize("kind", [Button, TextElement, ImageElement])
    def test_what_is_not_a_shape_is_in_the_frame_when_its_rectangle_is_inside(
        self, kind: type
    ) -> None:
        element = kind(rect=Rect(0, 0, 10, 10))
        for rect in (Rect(0, 0, 1920, 1080), Rect(1620, 980, 300, 100), Rect(0, 0, 1, 1)):
            assert element.in_frame(rect, self.FRAME)
        for rect in (
            Rect(1621, 980, 300, 100),  # one pixel beyond an edge
            Rect(1620, 981, 300, 100),
            Rect(-1, 0, 300, 100),
            Rect(0, -1, 300, 100),
            Rect(0, 0, 1921, 1080),  # larger than the frame, at its corner
            Rect(5000, 5000, 1, 1),
        ):
            assert not element.in_frame(rect, self.FRAME)
        assert element.rect == Rect(0, 0, 10, 10)  # asked of another rectangle, not of its own
        assert not element.in_frame(Rect(0, 0, 10, 10), Rect(5, 5, 100, 100))  # nor of a menu

    @pytest.mark.parametrize("rotation", [0, 45, 90, 91, 180, 270])
    def test_a_shape_is_in_the_frame_when_it_lies_or_stands_on_a_pixel_of_it(
        self, rotation: int
    ) -> None:
        shape = ShapeElement(shape=ShapeKind.ARROW, rect=Rect(0, 0, 10, 10), rotation=rotation)
        for rect in (
            Rect(100, 100, 300, 100),
            Rect(-299, 500, 300, 100),  # lying, one column of its pixels is in the frame
            Rect(1919, 1079, 300, 100),
            Rect(800, -199, 300, 100),  # standing, in (900, -299, 100, 300): one row is
            Rect(-600, -400, 3000, 2000),
        ):
            assert shape.in_frame(rect, self.FRAME), rect
        for rect in (
            Rect(-300, 500, 300, 100),  # lying, it shares an edge of the frame and nothing more
            Rect(1920, 1080, 300, 100),
            Rect(800, -200, 300, 100),  # and standing: in (900, -300, 100, 300)
            Rect(5000, 5000, 1, 1),
        ):
            assert not shape.in_frame(rect, self.FRAME), rect
        assert (shape.rect, shape.rotation) == (Rect(0, 0, 10, 10), rotation)

    def test_what_is_kept_inside_is_in_the_frame(self) -> None:
        """Whatever the element, its angle and the rectangle: an arrow key, an alignment or a copy
        ends in ``kept_inside``, and none of them makes a project that can no longer be burned. A
        text, an image or a button larger than the frame is the one exception, as it always was:
        no place of the frame holds it.
        """
        rng = random.Random(1912)
        frames = (self.FRAME, Rect(0, 0, 1280, 720))
        shape = ShapeElement(shape=ShapeKind.ARROW)
        others = (Button(), TextElement(), ImageElement())
        taller = 0
        for _ in range(4000):
            frame = rng.choice(frames)
            width = rng.choice((rng.randint(1, 600), rng.randint(1, 3000)))
            height = rng.choice((rng.randint(1, 600), rng.randint(1, 3000)))
            rect = Rect(rng.randint(-4000, 4000), rng.randint(-4000, 4000), width, height)
            shape.rotation = rng.choice((0, 45, 90, 91, 180, 270, rng.randrange(360)))
            kept = shape.kept_inside(rect, frame)
            assert shape.in_frame(kept, frame), (rect, shape.rotation)
            assert (kept.width, kept.height) == (width, height)
            taller += max(width, height) > frame.height
            fits = width <= frame.width and height <= frame.height
            for other in others:
                assert other.in_frame(other.kept_inside(rect, frame), frame) is fits, rect
        assert taller > 1000  # boxes that no place of the frame holds, lying or standing
