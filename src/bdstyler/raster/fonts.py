"""Liberation Sans read in pure Python: the outlines, the widths and the kerning of its letters.

Only what its four files use of the TrueType format is read. Each character gets one glyph, from
left to right: enough for the Latin, Greek and Cyrillic alphabets. Text in any other is refused
rather than drawn wrong.
"""

from __future__ import annotations

import math
import struct
import unicodedata
from collections.abc import Iterator
from functools import cache
from itertools import pairwise
from pathlib import Path

from bdstyler.i18n import tr

from . import RasterError
from .canvas import Polygon

__all__ = ["Face", "read_face"]

#: A point of an outline in the font: x, y, and whether the outline goes through it (otherwise, it
#: is the control point of a quadratic curve).
_Point = tuple[float, float, bool]

#: Symbols that a menu is likely to use and that Liberation Sans lacks, each drawn as the nearest
#: one it has: the "▶" of a play button must not become the box of the missing characters.
_LOOKALIKES = {
    **dict.fromkeys("▶▷▸▹⏵➤", "►"),
    **dict.fromkeys("◀◁◂◃⏴", "◄"),
    **dict.fromkeys("▴⏶", "▲"),
    **dict.fromkeys("▾⏷", "▼"),
    "⏹": "■",
    "⏺": "●",
    **dict.fromkeys("✓✔", "√"),
    **dict.fromkeys("✕✖✗✘", "×"),
    **dict.fromkeys("➔➜", "→"),
}


@cache
def read_face(fonts: Path, bold: bool = False, italic: bool = False) -> Face:
    """The face of Liberation Sans in this style; ``fonts``: the folder of its four files."""
    style = ("Bold" if bold else "") + ("Italic" if italic else "") or "Regular"
    return Face((fonts / f"LiberationSans-{style}.ttf").read_bytes())


class Face:
    """A font file. All the sizes and positions are in pixels."""

    def __init__(self, data: bytes) -> None:
        self._data = data
        tables = {
            data[at : at + 4]: self._u32(at + 8) for at in range(12, 12 + 16 * self._u16(4), 16)
        }
        self._units = self._u16(tables[b"head"] + 18)  # per pixel of a font of 1 pixel
        self._ascent = self._i16(tables[b"hhea"] + 4)
        self._descent = -self._i16(tables[b"hhea"] + 6)
        self._underline = self._i16(tables[b"post"] + 10)
        self._widths = self._u16s(tables[b"hmtx"], 2 * self._u16(tables[b"hhea"] + 34))[::2]
        self._offsets = tables[b"loca"]
        self._outlines = tables[b"glyf"]
        self._glyphs = self._read_characters(tables[b"cmap"])
        self._kerning = self._read_kerning(tables[b"kern"])

    # -- metrics --------------------------------------------------------------
    def ascent(self, size: float) -> float:
        """Height of a line above its baseline."""
        return self._ascent * size / self._units

    def descent(self, size: float) -> float:
        """Height of a line below its baseline."""
        return self._descent * size / self._units

    def underline(self, size: float) -> float:
        """Thickness of the bar under an underlined text."""
        return self._underline * size / self._units

    def place(self, text: str, size: float) -> tuple[list[tuple[int, float]], float]:
        """The glyphs of ``text`` with the x of each, then the width of the whole."""
        placed = []
        x = previous = 0
        for glyph in self._glyphs_of(text):
            x += self._kerning.get((previous, glyph), 0)
            placed.append((glyph, x * size / self._units))
            x += self._widths[min(glyph, len(self._widths) - 1)]
            previous = glyph
        return placed, x * size / self._units

    def _glyphs_of(self, text: str) -> Iterator[int]:
        # The font has the composed letters (é), and no non-breaking hyphen.
        text = unicodedata.normalize("NFC", text)
        for char in text.replace("\N{NON-BREAKING HYPHEN}", "\N{HYPHEN}"):
            if unicodedata.category(char) == "Cf":
                continue  # invisible: soft hyphen, direction mark…
            glyph = self._glyphs.get(char, 0)
            if not glyph and char in _LOOKALIKES:
                glyph = self._glyphs[_LOOKALIKES[char]]
            if not glyph and char.isspace():
                glyph = self._glyphs[" "]
            if (not glyph and char.isalpha()) or unicodedata.bidirectional(char) in ("R", "AL"):
                raise RasterError(
                    tr(
                        "« {text} » ne peut pas être dessiné : seuls les alphabets latin, grec et "
                        "cyrillique le sont."
                    ).format(text=text)
                )
            if glyph or unicodedata.category(char) != "Mn":
                yield glyph  # 0: the box of the missing characters

    # -- outlines -------------------------------------------------------------
    def polygons(self, glyph: int, size: float, x: float, baseline: float) -> list[Polygon]:
        """The outlines of a glyph."""
        scale = size / self._units
        return [
            _flattened([(x + px * scale, baseline - py * scale, on) for px, py, on in contour])
            for contour in self._contours(glyph)
        ]

    def _contours(self, glyph: int) -> list[list[_Point]]:
        """The outlines of a glyph in the units of the font, y upwards (``glyf`` table)."""
        at, end = (self._outlines + self._u32(self._offsets + 4 * glyph + k) for k in (0, 4))
        if at == end:
            return []  # a space
        count = self._i16(at)
        at += 10
        if count < 0:
            return self._composed(at)
        ends = self._u16s(at, count)
        at += 2 * count
        at += 2 + self._u16(at)  # instructions for small sizes
        flags: list[int] = []
        while len(flags) <= ends[-1]:
            flag = self._data[at]
            at += 1
            flags.append(flag)
            if flag & 8:
                flags += [flag] * self._data[at]
                at += 1
        axes = []
        for short, same in ((2, 16), (4, 32)):  # all the x, then all the y
            value = 0
            values: list[int] = []
            for flag in flags:
                if flag & short:
                    value += self._data[at] if flag & same else -self._data[at]
                    at += 1
                elif not flag & same:
                    value += self._i16(at)
                    at += 2
                values.append(value)
            axes.append(values)
        xs, ys = axes
        points: list[_Point] = [
            (x, y, bool(flag & 1)) for x, y, flag in zip(xs, ys, flags, strict=True)
        ]
        return [points[first + 1 : last + 1] for first, last in pairwise([-1, *ends])]

    def _composed(self, at: int) -> list[list[_Point]]:
        """A glyph made of others, each moved (é: e and an accent)."""
        contours: list[list[_Point]] = []
        flags = 32
        while flags & 32:
            flags, glyph = self._u16s(at, 2)
            dx, dy = struct.unpack_from(">2h" if flags & 1 else ">2b", self._data, at + 4)
            at += 8 if flags & 1 else 6
            for contour in self._contours(glyph):
                contours.append([(x + dx, y + dy, on) for x, y, on in contour])
        return contours

    # -- tables ---------------------------------------------------------------
    def _read_characters(self, table: int) -> dict[str, int]:
        """The glyph of each character (``cmap`` table: its subtable 3, 1, in format 4)."""
        entries = range(table + 4, table + 4 + 8 * self._u16(table + 2), 8)
        at = table + next(self._u32(e + 4) for e in entries if self._u16s(e, 2) == (3, 1))
        count = self._u16(at + 6) // 2
        ends = self._u16s(at + 14, count)
        starts, deltas, offsets = (self._u16s(at + 16 + 2 * count * k, count) for k in (1, 2, 3))
        glyphs = {}
        for segment in range(count):
            for code in range(starts[segment], ends[segment] + 1):
                glyph = code
                if offsets[segment]:
                    first = at + 16 + 6 * count + 2 * segment + offsets[segment]
                    glyph = self._u16(first + 2 * (code - starts[segment]))
                if glyph:
                    glyphs[chr(code)] = (glyph + deltas[segment]) % 65536
        return glyphs

    def _read_kerning(self, table: int) -> dict[tuple[int, int], int]:
        """What to add between two glyphs (``kern`` table: its only subtable, in format 0)."""
        pairs = range(table + 18, table + 18 + 6 * self._u16(table + 10), 6)
        return {(self._u16(at), self._u16(at + 2)): self._i16(at + 4) for at in pairs}

    def _u16(self, at: int) -> int:
        return int.from_bytes(self._data[at : at + 2])

    def _i16(self, at: int) -> int:
        return int.from_bytes(self._data[at : at + 2], signed=True)

    def _u32(self, at: int) -> int:
        return int.from_bytes(self._data[at : at + 4])

    def _u16s(self, at: int, count: int) -> tuple[int, ...]:
        return struct.unpack_from(f">{count}H", self._data, at)


def _flattened(contour: list[_Point]) -> Polygon:
    """The outline with its curves turned into segments, less than 0.05 pixel away."""
    points: list[_Point] = []
    for (x0, y0, on0), (x1, y1, on1) in pairwise([contour[-1], *contour]):
        if not on0 and not on1:  # between two control points, the outline goes through the middle
            points.append(((x0 + x1) / 2, (y0 + y1) / 2, True))
        points.append((x1, y1, on1))
    polygon: Polygon = []
    for index, (x1, y1, on) in enumerate(points):
        if on:
            polygon.append((x1, y1))
            continue
        x0, y0, _ = points[index - 1]
        x2, y2, _ = points[(index + 1) % len(points)]
        steps = math.ceil(math.sqrt(math.hypot(x0 - 2 * x1 + x2, y0 - 2 * y1 + y2) / 0.2))
        for step in range(1, steps):
            t, u = step / steps, 1 - step / steps
            x = u * u * x0 + 2 * t * u * x1 + t * t * x2
            polygon.append((x, u * u * y0 + 2 * t * u * y1 + t * t * y2))
    return polygon
