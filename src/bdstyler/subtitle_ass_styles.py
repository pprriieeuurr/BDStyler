"""What an ASS or SSA file says of colors and places, for a track that keeps its styles (release
1.5.0, EXPERIMENTAL): the colors of the styles and of ``{\\c}``, the size of the script's picture,
and the :class:`~bdstyler.subtitle_layout.Place` of a cue.

Leaf module, like ``subtitle_ass.py``, which reads the file and asks this one what the numbers mean.
The rules are those of libass, which was run on frames of a known size to measure them:

* a **color** is written ``&HBBGGRR&`` in an override tag, ``&HAABBGGRR`` in an ASS style and as a
  decimal number (the same bytes) in an SSA style; the short forms (``&HFF&``) and the missing
  ampersands are read, the byte of the alpha is dropped (the letters are opaque, whatever it says:
  a translucent letter over the black outline would not look translucent, and the two renderers
  would not agree on it) and the outline and shadow colors are not read;
* the **picture of the script** is ``PlayResX`` by ``PlayResY``; with only one of them libass
  guesses the other (a 4:3 picture, with the two usual exceptions 1280 × 1024), with none it takes
  384 × 288. A value that is no number, or none that a picture has, is taken as missing;
* a **margin** of the ``Dialogue:`` line that is not 0 replaces the one of its style.
"""

from __future__ import annotations

import re

from bdstyler.subtitle_layout import Place

__all__ = ["DEFAULT_COLOR", "MAX_RESOLUTION", "parse_color", "place_of", "play_resolution"]

#: The color of the letters when a style says none that can be read: white.
DEFAULT_COLOR = "#FFFFFF"
#: The size of the picture of a script that libass takes when the file says none.
_DEFAULT_RESOLUTION = (384, 288)
#: The largest ``PlayResX`` or ``PlayResY`` that is believed: a number beyond it is a mistake, and
#: every position would fall on the same pixel.
MAX_RESOLUTION = 100_000

_HEX = re.compile(r"[0-9a-fA-F]{1,8}")
_DECIMAL = re.compile(r"-?\d{1,11}")
_NUMBER = re.compile(r"\s*([+-]?\d{1,9})")


def parse_color(text: str) -> str | None:
    """A color of an ASS or SSA file → ``#RRGGBB``; ``None`` for what is none (nothing, a letter
    that is no digit, more digits than a color has). The alpha byte, if there is one, is dropped.
    """
    value = text.strip().removeprefix("&")
    base = 16 if value[:1] in ("h", "H") else 10
    if base == 16:
        value = value[1:]
    value = value.removesuffix("&").strip()
    if not (_HEX if base == 16 else _DECIMAL).fullmatch(value):
        return None
    number = int(value, base) & 0xFFFFFF
    return f"#{number & 0xFF:02X}{(number >> 8) & 0xFF:02X}{(number >> 16) & 0xFF:02X}"


def play_resolution(width: str | None, height: str | None) -> tuple[int, int]:
    """The size of the picture of a script, from its ``PlayResX`` and ``PlayResY`` (the text after
    the colon, or ``None`` for a line the file does not have).
    """
    x, y = _dimension(width), _dimension(height)
    if x is None and y is None:
        return _DEFAULT_RESOLUTION
    if x is None:
        assert y is not None
        return (1280 if y == 1024 else max(1, y * 4 // 3)), y
    if y is None:
        return x, (1024 if x == 1280 else max(1, x * 3 // 4))
    return x, y


def _dimension(text: str | None) -> int | None:
    match = _NUMBER.match(text) if text is not None else None
    if match is None:
        return None
    value = int(match[1])
    return value if 1 <= value <= MAX_RESOLUTION else None


def place_of(
    margins: tuple[int, int, int],
    point: tuple[float, float] | None,
    resolution: tuple[int, int],
) -> Place:
    """The place of a cue: its margins (left, right, vertical, in the script's pixels; a negative
    one is no margin) and its ``\\pos`` point, if any, as fractions of the picture of the script.
    """
    left, right, vertical = margins
    width, height = resolution
    return Place(
        max(0, left) / width,
        max(0, right) / width,
        max(0, vertical) / height,
        None if point is None else (point[0] / width, point[1] / height),
    )
