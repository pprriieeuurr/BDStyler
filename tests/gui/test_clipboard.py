"""Menu elements on the clipboard: encoding, decoding, and the clipboard of the test process."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from PySide6.QtGui import QClipboard

from bdstyler.gui import clipboard
from bdstyler.models import (
    Action,
    ActionKind,
    Button,
    ImageElement,
    MenuElement,
    Navigation,
    Rect,
    ShapeElement,
    ShapeKind,
    TextElement,
    to_jsonable,
)


def one_of_each() -> list[MenuElement]:
    play = Button(
        id="btn-play",
        label="Lire le film",
        rect=Rect(160, 400, 480, 90),
        actions=[Action(kind=ActionKind.JUMP_TITLE, title_id="film")],
        navigation=Navigation(down="btn-scenes"),
    )
    return [
        ShapeElement(name="bandeau", rect=Rect(0, 0, 1920, 220)),
        TextElement(name="titre", rect=Rect(160, 60, 1200, 120), text="Mon disque « Blu-ray »"),
        ImageElement(name="logo", rect=Rect(1500, 60, 300, 120), path=Path("/img/logo.png")),
        play,
    ]


def payload(**fields: object) -> bytes:
    content = {"format": clipboard.FORMAT_ID, "version": clipboard.FORMAT_VERSION, "elements": []}
    content.update(fields)
    return json.dumps(content).encode("utf-8")


class TestEncoding:
    def test_round_trip_keeps_every_kind_and_field(self) -> None:
        elements = one_of_each()
        assert clipboard.decode_elements(clipboard.encode_elements(elements)) == elements

    def test_the_content_is_tagged_json(self) -> None:
        content = json.loads(clipboard.encode_elements(one_of_each()[:1]))
        assert (content["format"], content["version"]) == ("bdstyler-elements", 2)
        assert [element["kind"] for element in content["elements"]] == ["shape"]

    @pytest.mark.parametrize(
        "data",
        [
            b"\xff\xfe\x00",  # not UTF-8
            b"not json",
            b"[1, 2]",  # not an object
            b"[" * 200_000,  # nested without end
            b'{"version": ' + b"9" * 5000 + b"}",  # an integer that Python refuses to read
            payload(format="another-application"),
            payload(version=clipboard.FORMAT_VERSION + 1),  # from a newer BDStyler
            payload(elements="none"),
            payload(elements=[{"kind": "hologram"}]),
            payload(elements=[{"kind": "text", "rect": "everywhere"}]),
        ],
    )
    def test_anything_else_gives_no_element(self, data: bytes) -> None:
        assert clipboard.decode_elements(data) == []

    @pytest.mark.parametrize("version", [0, 3, 4, "2", None, [2], True, False])
    def test_elements_of_a_version_it_does_not_know_are_refused(self, version: object) -> None:
        """Whatever they hold: a later version may mean something else by the same fields."""
        elements = one_of_each()
        written = [to_jsonable(element) for element in elements]
        assert clipboard.decode_elements(payload(elements=written)) == elements
        assert clipboard.decode_elements(payload(version=version, elements=written)) == []


class TestEarlierVersion:
    """The versions before 2.0.0b3 copied the elements as their project files held them
    (version 1 of the content): a shape turned a quarter turn filled its box, a rectangle ignored
    its rotation. A window of this version pastes them as they were drawn.
    """

    DRAWN = Rect(100, 100, 301, 100)

    def copied(self, *elements: dict[str, object]) -> bytes:
        return payload(version=1, elements=list(elements))

    @pytest.mark.parametrize("rotation", [90, 270])
    def test_an_arrow_turned_a_quarter_turn_is_pasted_where_it_was_drawn(
        self, rotation: int
    ) -> None:
        arrow = {"kind": "shape", "shape": "arrow", "rotation": rotation}
        [pasted] = clipboard.decode_elements(
            self.copied({**arrow, "rect": to_jsonable(self.DRAWN)})
        )
        assert isinstance(pasted, ShapeElement)
        assert (pasted.shape, pasted.rotation) == (ShapeKind.ARROW, rotation)
        assert pasted.rect == Rect(201, 0, 100, 301)  # the box that this version turns
        assert pasted.extent == self.DRAWN

    @pytest.mark.parametrize("shape", ["rectangle", "ellipse"])
    @pytest.mark.parametrize("rotation", [90, 180, 270])
    def test_a_rectangle_or_an_ellipse_comes_without_the_turn_it_ignored(
        self, shape: str, rotation: int
    ) -> None:
        box = {"kind": "shape", "shape": shape, "rotation": rotation}
        [pasted] = clipboard.decode_elements(self.copied({**box, "rect": to_jsonable(self.DRAWN)}))
        assert isinstance(pasted, ShapeElement)
        assert (pasted.shape.value, pasted.rotation, pasted.rect) == (shape, 0, self.DRAWN)

    def test_what_was_not_turned_is_pasted_as_it_was_copied(self) -> None:
        elements = one_of_each()
        written = [to_jsonable(element) for element in elements]
        for element in written:  # none of what this version adds
            for key in ("gradient", "shadow", "shadow_blur", "outline_width", "opacity"):
                element.pop(key, None)
        assert clipboard.decode_elements(self.copied(*written)) == elements

    def test_what_cannot_be_read_gives_no_element(self) -> None:
        assert clipboard.decode_elements(payload(version=1, elements="none")) == []
        assert clipboard.decode_elements(self.copied({"kind": "shape", "rotation": 45.5})) == []
        assert clipboard.decode_elements(payload(version=1)) == []


class TestThisVersion:
    def test_a_turned_shape_is_pasted_with_the_box_and_the_angle_it_has(self) -> None:
        """Nothing is turned again: what this version copies already turns about its centre."""
        arrow = ShapeElement(shape=ShapeKind.ARROW, rect=Rect(100, 100, 301, 100), rotation=90)
        box = ShapeElement(rect=Rect(100, 100, 301, 100), rotation=270, gradient=True)
        leaning = ShapeElement(shape=ShapeKind.STAR, rect=Rect(5, 5, 90, 90), rotation=33)
        content = clipboard.encode_elements([arrow, box, leaning])
        assert json.loads(content)["version"] == clipboard.FORMAT_VERSION == 2
        pasted = clipboard.decode_elements(content)
        assert pasted == [arrow, box, leaning]
        assert [element.extent for element in pasted] == [
            Rect(200, -1, 100, 301),
            Rect(200, -1, 100, 301),
            Rect(5, 5, 90, 90),
        ]


class TestClipboard:
    def test_copied_elements_come_back(self, offscreen_clipboard: QClipboard) -> None:
        assert not clipboard.has_elements() and clipboard.clipboard_elements() == []
        elements = one_of_each()
        clipboard.copy_elements(elements)
        assert clipboard.has_elements()
        assert clipboard.clipboard_elements() == elements

    def test_text_from_another_application_is_ignored(
        self, offscreen_clipboard: QClipboard
    ) -> None:
        clipboard.copy_elements(one_of_each())
        offscreen_clipboard.setText("Lire le film")
        assert not clipboard.has_elements() and clipboard.clipboard_elements() == []
