"""The pictures of the subtitles: white text outlined in black, laid out as in
``gui/subtitle_raster.py``.

The outline is the same text in black, shifted in sixteen directions, under the white one. A movie
has thousands of letters, always the same ones: each is drawn once, with its outline, and then only
laid over the others. Two things make that fast:

* a layer is described by its *density*, ``-log(1 - opacity)``: two layers, one over the other,
  have the sum of their densities;
* a line of pixels is one integer, with 64 bits for each pixel (the density of the black, then that
  of the white): an addition lays a line over another.
"""

from __future__ import annotations

import math
import re
import struct
from collections import defaultdict
from collections.abc import Sequence
from functools import cache, lru_cache
from pathlib import Path
from typing import NamedTuple

from bdstyler.subtitles import Block, Line, Picture, SubtitleError, SubtitleStyle

from . import RasterError
from .canvas import Polygon, runs
from .fonts import Face, read_face

__all__ = ["render_screen"]

#: Outline directions: enough for it to look round at 3 px.
_DIRECTIONS = 16
#: Density of each opacity (0 to 255), in hundredths; that of 255 is not infinite, only high.
_DENSITIES = [round(-100 * math.log(1 - opacity / 255.01)) for opacity in range(256)]
_EVERYWHERE = (-(10**6), -(10**6), 10**6, 10**6)


class _Ink(NamedTuple):
    """Something drawn: its lines of pixels by y, which all start at x = ``left``."""

    left: int
    width: int
    lines: dict[int, int]


class _Word(NamedTuple):
    """A word, or the spaces between two words: what it draws, with the x of each thing."""

    inks: list[tuple[_Ink, float]]
    width: float
    blank: bool


def render_screen(blocks: Sequence[Block], style: SubtitleStyle, fonts: Path) -> Picture | None:
    """Picture of a subtitle screen; ``None`` if nothing is visible."""
    ascent = read_face(fonts).ascent(style.size_px)
    line_height = (ascent + read_face(fonts).descent(style.size_px)) * style.line_spacing
    placed: list[tuple[_Ink, int, int]] = []
    for block in blocks:
        rows = [row for line in block.lines for row in _rows(line, style, fonts)]
        height = line_height * len(rows)
        top = (
            style.frame_height - style.margin_bottom - height,
            (style.frame_height - height) / 2,
            style.margin_top,
        )[(block.alignment - 1) // 3]
        for number, row in enumerate(rows):
            width = sum(word.width for word in row)
            x = (
                style.margin_side,
                (style.frame_width - width) / 2,
                style.frame_width - style.margin_side - width,
            )[(block.alignment - 1) % 3]
            baseline = round(top + number * line_height + ascent)
            for word in row:
                placed += [(ink, round(x + at) + ink.left, baseline) for ink, at in word.inks]
                x += word.width
    return _picture(placed, style)


def _rows(line: Line, style: SubtitleStyle, fonts: Path) -> list[list[_Word]]:
    """Splits a too-wide line between two words (a lone word that is too wide stays whole)."""
    rows: list[list[_Word]] = [[]]
    for span in line:
        face = read_face(fonts, span.bold, span.italic)
        for text in re.findall(r"\s+|\S+", span.text):
            try:
                glyphs, width = face.place(text, style.size_px)
            except RasterError as exc:
                raise SubtitleError(str(exc)) from exc
            inks = [(_letter(face, glyph, style), x) for glyph, x in glyphs]
            if span.underline:
                bottom = 1 + face.underline(style.size_px)
                bar = [(0.0, 1.0), (width, 1.0), (width, bottom), (0.0, bottom)]
                inks.append((_ink([bar], style.outline_px), 0.0))
            blank = text.isspace()
            used = sum(word.width for word in rows[-1])
            if not blank and used + width > style.frame_width - 2 * style.margin_side:
                rows.append([])
            rows[-1].append(_Word(inks, width, blank))
    for row in rows:
        while row and row[-1].blank:  # no space at the end of a line
            row.pop()
    return [row for row in rows if row]


@cache
def _letter(face: Face, glyph: int, style: SubtitleStyle) -> _Ink:
    return _ink(face.polygons(glyph, style.size_px, 0, 0), style.outline_px)


def _ink(polygons: list[Polygon], radius: float) -> _Ink:
    """The inside of the outlines in white, over the same in black all around."""
    pieces = [
        (y, start, end, _DENSITIES[share] << 32)
        for y, start, end, share in runs(polygons, _EVERYWHERE)
    ]
    for k in range(_DIRECTIONS if radius > 0 else 0):
        angle = 2 * math.pi * k / _DIRECTIONS
        dx, dy = radius * math.cos(angle), radius * math.sin(angle)
        shifted = [[(x + dx, y + dy) for x, y in polygon] for polygon in polygons]
        pieces += [
            (y, start, end, _DENSITIES[share])
            for y, start, end, share in runs(shifted, _EVERYWHERE)
        ]
    left = min((start for _, start, _, _ in pieces), default=0)
    right = max((end for _, _, end, _ in pieces), default=0)
    lines: defaultdict[int, int] = defaultdict(int)
    for y, start, end, density in pieces:
        ones = (1 << 64 * (end - start)) // ((1 << 64) - 1)  # 1 in each pixel of the piece
        lines[y] += density * ones << 64 * (start - left)
    return _Ink(left, right - left, lines)


def _picture(placed: list[tuple[_Ink, int, int]], style: SubtitleStyle) -> Picture | None:
    """Everything that was placed (x, baseline), cut to the frame."""
    lines: defaultdict[int, int] = defaultdict(int)
    origin = min((x for _, x, _ in placed), default=0)
    for ink, x, baseline in placed:
        for y, pixels in ink.lines.items():
            lines[baseline + y] += pixels << 64 * (x - origin)
    if not lines:
        return None
    left, top = max(0, origin), max(0, min(lines))
    right = min(style.frame_width, max(x + ink.width for ink, x, _ in placed))
    bottom = min(style.frame_height, max(lines) + 1)
    if left >= right or top >= bottom:
        return None
    width = right - left
    rgba = bytearray()
    for y in range(top, bottom):
        pixels = lines[y] >> 64 * (left - origin) & (1 << 64 * width) - 1
        line = struct.unpack(f"<{width}Q", pixels.to_bytes(8 * width, "little"))
        rgba += b"".join(map(_pixel, line))
    return Picture(rgba=bytes(rgba), width=width, height=bottom - top, x=left, y=top)


@lru_cache(maxsize=1 << 16)
def _pixel(densities: int) -> bytes:
    """The four bytes of a pixel."""
    white, black = divmod(densities, 1 << 32)
    opacity = 1 - math.exp(-(white + black) / 100)
    gray = round(255 * (1 - math.exp(-white / 100)) / opacity) if opacity else 0
    return bytes((gray, gray, gray, round(255 * opacity)))
