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
    TextElement,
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
        assert (content["format"], content["version"]) == ("bdstyler-elements", 1)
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
