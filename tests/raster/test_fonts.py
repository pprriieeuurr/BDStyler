"""Characters that Liberation Sans does not have as such."""

from __future__ import annotations

import unicodedata
from pathlib import Path

import pytest

from bdstyler.raster.fonts import read_face


@pytest.mark.parametrize(
    ("text", "same"),
    [
        (unicodedata.normalize("NFD", "été"), "été"),  # accents apart, as on macOS
        ("porte\N{NON-BREAKING HYPHEN}avions", "porte\N{HYPHEN}avions"),
        ("porte\N{SOFT HYPHEN}avions", "porteavions"),  # invisible
    ],
)
def test_drawn_as(text: str, same: str, fonts: Path) -> None:
    face = read_face(fonts)
    assert face.place(text, 50) == face.place(same, 50)


def test_a_missing_symbol_is_a_box(fonts: Path) -> None:
    assert read_face(fonts).place("☃", 50)[0] == [(0, 0.0)]
