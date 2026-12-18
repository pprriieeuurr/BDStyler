"""The pictures of the subtitles: white text outlined in black, laid out as in
``gui/subtitle_raster.py``.

The outline is the same text in black, shifted in sixteen directions (thirty-two for a thick
outline: :func:`~bdstyler.subtitles.outline_directions`), under the white one. The box behind the
text, when the style has one, is black at :data:`~bdstyler.subtitles.BOX_OPACITY`, laid under the
rest as the rectangles of :func:`~bdstyler.subtitles.box_rectangles`, the same that the Qt renderer
fills. A movie has thousands of letters, always the same ones: each is drawn once, with its
outline, and then only laid over the others. Two things make that fast:

* a layer is described by its *density*, ``-log(1 - opacity)``: two layers, one over the other,
  have the sum of their densities;
* a line of pixels is one integer, with 64 bits for each pixel (the density of the black, then that
  of the white): an addition lays a line over another.

The letters are white and the palette gives them the color of the look. A piece of text that has a
color of its own (a track that keeps the styles of its file, release 1.5.0, EXPERIMENTAL) is drawn
in it: the screen is then made of one lane of black and one lane of white for each color, mixed
pixel by pixel (:func:`_colored_picture`), as the renderer with Qt, which only changes the pen of
its pass of the letters. The place of a block comes from :mod:`bdstyler.subtitle_layout`, which both
renderers ask.
"""

from __future__ import annotations

import math
import re
import struct
from collections import defaultdict
from collections.abc import Callable, Sequence
from functools import cache, lru_cache
from pathlib import Path
from typing import NamedTuple

from bdstyler.subtitle_layout import block_origin, text_width
from bdstyler.subtitles import (
    BOX_OPACITY,
    Block,
    Line,
    Picture,
    SubtitleError,
    SubtitleStyle,
    box_rectangles,
    merged_blocks,
    outline_directions,
)

from . import RasterError
from .canvas import Polygon, runs
from .fonts import Face, read_face

__all__ = ["render_screen"]

#: Density of each opacity (0 to 255), in hundredths; that of 255 is not infinite, only high.
_DENSITIES = [round(-100 * math.log(1 - opacity / 255.01)) for opacity in range(256)]
_EVERYWHERE = (-(10**6), -(10**6), 10**6, 10**6)
#: The "color" of what has no letters (the box): it lays black only.
_NO_FILL = ""
#: The lower 32 bits of a lane of 64: the density of the black (the white is in the upper half).
_LOW_HALF = 0xFFFFFFFF


class _Ink(NamedTuple):
    """Something drawn: its lines of pixels by y, which all start at x = ``left``."""

    left: int
    width: int
    lines: dict[int, int]


class _Word(NamedTuple):
    """A word, or the spaces between two words: what it draws, with the x of each thing, and the
    color of its letters (``None``: that of the look)."""

    inks: list[tuple[_Ink, float]]
    width: float
    blank: bool
    color: str | None = None


class _Placed(NamedTuple):
    """Something to lay on the picture: its ink, its x, its baseline (the top, for a box) and the
    color of its letters: ``None`` for letters of the look, :data:`_NO_FILL` for the box, which has
    none."""

    ink: _Ink
    x: int
    baseline: int
    color: str | None


def render_screen(blocks: Sequence[Block], style: SubtitleStyle, fonts: Path) -> Picture | None:
    """Picture of a subtitle screen; ``None`` if nothing is visible."""
    ascent = read_face(fonts).ascent(style.size_px)
    line_height = (ascent + read_face(fonts).descent(style.size_px)) * style.line_spacing
    placed: list[_Placed] = []
    rooms: list[tuple[float, float, float, float]] = []  # the room each row takes, for the box
    for block in merged_blocks(blocks, style):
        max_width = text_width(block.place, style)
        rows = [row for line in block.lines for row in _rows(line, style, fonts, max_width)]
        height = line_height * len(rows)
        widths = [sum(word.width for word in row) for row in rows]
        top, lefts = block_origin(block.alignment, block.place, style, widths, height)
        for number, (row, width, x) in enumerate(zip(rows, widths, lefts, strict=True)):
            baseline = round(top + number * line_height + ascent)
            rooms.append(
                (x, top + number * line_height, x + width, top + (number + 1) * line_height)
            )
            for word in row:
                placed += [
                    _Placed(ink, round(x + at) + ink.left, baseline, word.color)
                    for ink, at in word.inks
                ]
                x += word.width
    if style.box:
        for left, top, right, bottom in box_rectangles(rooms, style):
            placed.append(_Placed(_box(right - left, bottom - top), left, top, _NO_FILL))
    return _picture(placed, style)


def _rows(line: Line, style: SubtitleStyle, fonts: Path, max_width: float) -> list[list[_Word]]:
    """Splits a line wider than ``max_width`` between two words (a lone word that is too wide
    stays whole)."""
    rows: list[list[_Word]] = [[]]
    for span in line:
        face = read_face(fonts, span.bold, span.italic)
        for text in re.findall(r"\s+|\S+", span.text):
            try:
                glyphs, width = face.place(text, style.size_px)
            except RasterError as exc:
                raise SubtitleError(str(exc)) from exc
            inks = [
                (_letter(face, glyph, style.size_px, style.outline_px), x) for glyph, x in glyphs
            ]
            if span.underline:
                bottom = 1 + face.underline(style.size_px)
                bar = [(0.0, 1.0), (width, 1.0), (width, bottom), (0.0, bottom)]
                inks.append((_ink([bar], style.outline_px), 0.0))
            blank = text.isspace()
            used = sum(word.width for word in rows[-1])
            if not blank and used + width > max_width:
                rows.append([])
            rows[-1].append(_Word(inks, width, blank, span.color))
    for row in rows:
        while row and row[-1].blank:  # no space at the end of a line
            row.pop()
    return [row for row in rows if row]


@cache
def _letter(face: Face, glyph: int, size_px: int, outline_px: float) -> _Ink:
    """A letter with its outline: only the height of the letters and the width of the outline
    make it, so a box, a color or the look of another track do not draw it again.
    """
    return _ink(face.polygons(glyph, size_px, 0, 0), outline_px)


@lru_cache(maxsize=64)
def _box_line(width: int) -> int:
    """A line of ``width`` pixels of the box: black at the opacity of the box in each of them."""
    return _DENSITIES[BOX_OPACITY] * ((1 << 64 * width) // ((1 << 64) - 1))


def _box(width: int, height: int) -> _Ink:
    """A rectangle of the box, laid with its top left corner at the place it is given: every one
    of its lines is the same integer (shared, not copied).
    """
    line = _box_line(width)
    return _Ink(0, width, dict.fromkeys(range(height), line))


def _ink(polygons: list[Polygon], radius: float) -> _Ink:
    """The inside of the outlines in white, over the same in black all around."""
    pieces = [
        (y, start, end, _DENSITIES[share] << 32)
        for y, start, end, share in runs(polygons, _EVERYWHERE)
    ]
    directions = outline_directions(radius) if radius > 0 else 0
    for k in range(directions):
        angle = 2 * math.pi * k / directions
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


def _picture(placed: list[_Placed], style: SubtitleStyle) -> Picture | None:
    """Everything that was placed (x, baseline), cut to the frame. White letters, whatever the
    colors of the look: those are the palette's; letters that have colors of their own (a track
    that keeps the styles of its file) are drawn in them (:func:`_colored_picture`).
    """
    if any(color for *_, color in placed):
        return _colored_picture(placed, style)
    lines: defaultdict[int, int] = defaultdict(int)
    origin = min((item.x for item in placed), default=0)
    for ink, x, baseline, _ in placed:
        for y, pixels in ink.lines.items():
            lines[baseline + y] += pixels << 64 * (x - origin)
    if not lines:
        return None
    left, top = max(0, origin), max(0, min(lines))
    right = min(style.frame_width, max(item.x + item.ink.width for item in placed))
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


def _colored_picture(placed: list[_Placed], style: SubtitleStyle) -> Picture | None:
    """The same, in the colors of the letters. The black (outline and box) is one lane of
    densities; the letters are one lane for each color, kept apart so that a pixel can be mixed
    (:func:`_mixer`): the picture is the colors laid one over the other, in the order of their
    names, over the black. A letter that has no color of its own takes ``style.fill``.
    """
    names = sorted({color or style.fill for *_, color in placed if color != _NO_FILL})
    classes = {name: number for number, name in enumerate(names)}
    black: defaultdict[int, int] = defaultdict(int)
    fills: list[defaultdict[int, int]] = [defaultdict(int) for _ in names]
    origin = min((item.x for item in placed), default=0)
    for ink, x, baseline, color in placed:
        shift = 64 * (x - origin)
        mask = _lanes(ink.width) * _LOW_HALF
        fill = None if color == _NO_FILL else fills[classes[color or style.fill]]
        for y, pixels in ink.lines.items():
            black[baseline + y] += (pixels & mask) << shift
            if fill is not None:
                fill[baseline + y] += ((pixels >> 32) & mask) << shift
    if not black:
        return None
    left, top = max(0, origin), max(0, min(black))
    right = min(style.frame_width, max(item.x + item.ink.width for item in placed))
    bottom = min(style.frame_height, max(black) + 1)
    if left >= right or top >= bottom:
        return None
    width = right - left
    mix = _mixer(tuple(names))
    rgba = bytearray()
    for y in range(top, bottom):
        lanes = []
        for source in (black, *fills):
            pixels = source.get(y, 0) >> 64 * (left - origin) & (1 << 64 * width) - 1
            lanes.append(struct.unpack(f"<{width}Q", pixels.to_bytes(8 * width, "little")))
        rgba += b"".join(map(mix, *lanes))
    return Picture(rgba=bytes(rgba), width=width, height=bottom - top, x=left, y=top)


@lru_cache(maxsize=64)
def _lanes(width: int) -> int:
    """1 in the lowest bit of each of ``width`` lanes of 64 bits."""
    return (1 << 64 * width) // ((1 << 64) - 1)


@lru_cache(maxsize=32)
def _mixer(names: tuple[str, ...]) -> Callable[..., bytes]:
    """The function that makes the four bytes of a pixel from the density of the black and the
    densities of the colors ``names``: the opacity is that of all the densities together, and the
    color is the colors laid over each other, divided by it (a single color gives what ``_pixel``
    gives of the same density).
    """
    rgb = [tuple(int(name[i : i + 2], 16) for i in (1, 3, 5)) for name in names]

    @lru_cache(maxsize=1 << 15)
    def mix(black: int, *fills: int) -> bytes:
        opacity = 1 - math.exp(-(black + sum(fills)) / 100)
        if not opacity:
            return bytes(4)
        premultiplied = [0.0, 0.0, 0.0]
        for density, color in zip(fills, rgb, strict=True):
            share = 1 - math.exp(-density / 100)
            premultiplied = [
                share * c + (1 - share) * p for c, p in zip(color, premultiplied, strict=True)
            ]
        return bytes((*(round(p / opacity) for p in premultiplied), round(255 * opacity)))

    return mix


@lru_cache(maxsize=1 << 16)
def _pixel(densities: int) -> bytes:
    """The four bytes of a pixel."""
    white, black = divmod(densities, 1 << 32)
    opacity = 1 - math.exp(-(white + black) / 100)
    gray = round(255 * (1 - math.exp(-white / 100)) / opacity) if opacity else 0
    return bytes((gray, gray, gray, round(255 * opacity)))
