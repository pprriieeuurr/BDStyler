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
        ("▶ Lecture", "► Lecture"),  # symbols it lacks, drawn as their look-alikes
        ("▶\N{VARIATION SELECTOR-16} Lecture", "► Lecture"),  # as an emoji keyboard types it
        ("◀ ⏹ ⏺ ✔ ✖ ➜", "◄ ■ ● √ × →"),
    ],
)
@pytest.mark.parametrize("bold", [False, True])
@pytest.mark.parametrize("italic", [False, True])
def test_drawn_as(text: str, same: str, fonts: Path, bold: bool, italic: bool) -> None:
    face = read_face(fonts, bold=bold, italic=italic)
    assert face.place(text, 50) == face.place(same, 50)
    assert 0 not in {glyph for glyph, _ in face.place(text, 50)[0]}  # no box


def test_a_missing_symbol_is_a_box(fonts: Path) -> None:
    assert read_face(fonts).place("☃", 50)[0] == [(0, 0.0)]
