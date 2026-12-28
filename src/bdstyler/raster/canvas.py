"""Drawing in pure Python: outlines filled with a color, with smooth edges, over one another."""

from __future__ import annotations

import math
import struct
import zlib
from collections import defaultdict
from collections.abc import Iterable, Iterator
from functools import cache
from itertools import pairwise

from bdstyler.core.effects import Gradient
from bdstyler.models import RGBA

__all__ = ["Box", "Canvas", "Cover", "Polygon", "Run", "clipped", "png", "runs"]

#: A closed outline, in pixels, y downwards.
Polygon = list[tuple[float, float]]
#: Left, top, right and bottom, in pixels.
Box = tuple[int, int, int, int]
#: A piece of a line of pixels: y, first x, end (excluded) and how much of each pixel is inside
#: the outlines (1 to 255).
Run = tuple[int, int, int, int]


def runs(polygons: Iterable[Polygon], box: Box) -> Iterator[Run]:
    """The pixels of ``box`` inside the outlines, by pieces of lines."""
    left, top, right, bottom = box
    # What each line gains at each x: the height that is inside, from this x on.
    gains: defaultdict[int, defaultdict[int, float]] = defaultdict(lambda: defaultdict(float))
    for polygon in polygons:
        for (x0, y0), (x1, y1) in pairwise([polygon[-1], *polygon]):
            if y0 == y1:
                continue
            slope = (x1 - x0) / (y1 - y0)
            low, high = min(y0, y1), max(y0, y1)
            for y in range(max(top, math.floor(low)), min(bottom, math.ceil(high))):
                start, end = max(y, low), min(y + 1, high)
                height = end - start if y0 < y1 else start - end
                _cross(gains[y], x0 + (start - y0) * slope, x0 + (end - y0) * slope, height)
    for y, line in gains.items():
        inside = 0.0
        for x, following in pairwise(sorted(line)):
            inside += line[x]
            share = min(255, round(abs(inside) * 255))
            if share and max(x, left) < min(following, right):
                yield y, max(x, left), min(following, right), share


def clipped(pixels: bytes, width: int, polygons: Iterable[Polygon], left: int, top: int) -> bytes:
    """A picture whose corner is at (``left``, ``top``) (four bytes a pixel, the colors multiplied
    by the opacity, ``width`` pixels a line) cut to the inside of the outlines: each pixel is
    kept by as much as the outlines cover it, as :meth:`Canvas.fill` lays a color, and goes
    where they do not.
    """
    box = left, top, left + width, top + len(pixels) // (4 * width)
    cut = bytearray(len(pixels))
    for y, start, end, share in runs(polygons, box):
        first = 4 * ((y - top) * width + start - left)
        last = 4 * ((y - top) * width + end - left)
        part = pixels[first:last]
        cut[first:last] = part if share == 255 else part.translate(_shares(share))
    return bytes(cut)


def _cross(line: defaultdict[int, float], x0: float, x1: float, height: float) -> None:
    """An edge goes through a line of pixels from ``x0`` to ``x1``: what is at its right gains
    ``height``.
    """
    low, high = min(x0, x1), max(x0, x1)
    first = math.floor(low)
    for x in range(first, max(first + 1, math.ceil(high))):
        start, end = max(x, low), min(x + 1, high)
        part = height * (end - start) / (high - low) if low < high else height
        middle = (start + end) / 2 - x
        line[x] += part * (1 - middle)
        line[x + 1] += part * middle


class Cover:
    """The pixels inside outlines, for what draws them more than once: their pieces of lines,
    long to work out, are kept from one box to those that it holds.

    A text with effects is drawn so: the silhouette of its letters for what is under them, then
    the letters.
    """

    def __init__(self, polygons: Iterable[Polygon]) -> None:
        self._polygons = [polygon for polygon in polygons if polygon]
        #: Nothing is inside the outlines beyond the pixels that their points are in.
        self._bounds: Box = (0, 0, 0, 0)
        if self._polygons:
            xs = [x for polygon in self._polygons for x, _ in polygon]
            ys = [y for polygon in self._polygons for _, y in polygon]
            self._bounds = (
                math.floor(min(xs)),
                math.floor(min(ys)),
                math.ceil(max(xs)) + 1,
                math.ceil(max(ys)) + 1,
            )
        self._box: Box = (0, 0, 0, 0)
        self._runs: list[Run] = []

    def runs(self, box: Box) -> list[Run]:
        """What :func:`runs` gives of the outlines in ``box``."""
        within = self._bounds
        left, top = max(box[0], within[0]), max(box[1], within[1])
        right, bottom = min(box[2], within[2]), min(box[3], within[3])
        if left >= right or top >= bottom:
            return []
        kept = self._box
        if left < kept[0] or top < kept[1] or right > kept[2] or bottom > kept[3]:
            self._box = left, top, right, bottom
            self._runs = list(runs(self._polygons, self._box))
            return self._runs
        if (left, top, right, bottom) == kept:
            return self._runs
        return [
            (y, max(start, left), min(end, right), share)
            for y, start, end, share in self._runs
            if top <= y < bottom and max(start, left) < min(end, right)
        ]

    def mask(self, left: int, top: int, width: int, height: int, box: Box | None = None) -> bytes:
        """The mask of the outlines on a ``width`` × ``height`` picture whose corner is at (left,
        top): how much of each of its pixels is inside them (0 to 255), a byte a pixel, row by
        row; nothing outside ``box``.

        It is the opacity of the picture that :meth:`Canvas.fill` would make of them in an opaque
        color.
        """
        right, bottom = left + width, top + height
        seen = left, top, right, bottom
        if box is not None:
            seen = max(left, box[0]), max(top, box[1]), min(right, box[2]), min(bottom, box[3])
        mask = bytearray(width * height)
        for y, start, end, share in self.runs(seen):
            at = (y - top) * width - left
            mask[at + start : at + end] = _LEVELS[share] * (end - start)
        return bytes(mask)


#: What is left of each value (0 to 255) under a layer of each opacity.
_UNDER = [
    bytes(round(value * (255 - opacity) / 255) for value in range(256)) for opacity in range(256)
]
#: Each value, then 255: ``_SUMS[n : n + 256]`` adds n to each value, up to 255.
_SUMS = bytes(range(256)) + b"\xff" * 255
#: A pixel of each level.
_LEVELS = [bytes((level,)) for level in range(256)]
#: What each opacity leaves to see of what is under it.
_REST = bytes(range(255, -1, -1))
#: A line shorter than this many pixels is laid a pixel at a time: the arithmetic on whole lines
#: only pays beyond.
_SHORT = 24
#: A stretch of a line where the opacity does not change is laid apart from this many pixels on.
_LONG = 64
#: A run of a gradient cut in more pieces than this is laid as one line of pixels.
_FEW = 4


@cache
def _shares(share: int) -> bytes:
    """What becomes of each value (0 to 255) in a pixel that is only ``share`` / 255 covered."""
    return bytes(round(value * share / 255) for value in range(256))


def _lanes(values: bytes | bytearray) -> int:
    """A line of bytes as one number, each byte at the bottom of 16 bits of its own."""
    wide = bytearray(2 * len(values))
    wide[::2] = values
    return int.from_bytes(wide, "little")


def _capped(lanes: int, ones: int, count: int) -> bytes:
    """The ``count`` bytes of a number made by :func:`_lanes`, what went beyond 255 being 255;
    ``ones``: 1 in each of its lanes.
    """
    lanes |= 255 * ((lanes >> 8) & ones)
    return (lanes & (255 * ones)).to_bytes(2 * count, "little")[::2]


class Canvas:
    """A picture, transparent at first."""

    def __init__(self, width: int, height: int) -> None:
        self.width = width
        self.height = height
        #: Where its corner is from the corner of the box of what it is the picture of: 0, negative
        #: when the picture starts before that box, positive when it starts after it (a turned
        #: shape; see :func:`bdstyler.raster.menus.draw_element`).
        self.left = 0
        self.top = 0
        #: Red, green and blue, multiplied by the opacity, then the opacity itself.
        self._planes = [bytearray(width * height) for _ in range(4)]

    def fill(
        self, polygons: Iterable[Polygon] | Cover, color: RGBA, box: Box | None = None
    ) -> None:
        """Draws the inside of the outlines, and nothing outside ``box``."""
        left, top, right, bottom = box or (0, 0, self.width, self.height)
        box = max(0, left), max(0, top), min(self.width, right), min(self.height, bottom)
        inside: Iterable[Run]
        inside = polygons.runs(box) if isinstance(polygons, Cover) else runs(polygons, box)
        layer = [channel * color.a / 255 for channel in color[:3]] + [color.a]
        for y, start, end, share in inside:
            part = slice(y * self.width + start, y * self.width + end)
            under = _UNDER[round(color.a * share / 255)]
            for plane, value in zip(self._planes, layer, strict=True):
                more = round(value * share / 255)
                plane[part] = plane[part].translate(under).translate(_SUMS[more : more + 256])

    def erase(self, box: Box) -> None:
        """Makes the pixels of ``box`` (left, top, right, bottom: the last two outside) transparent
        again, whatever was drawn there: a hole in the picture.

        Whole pixels, with no smooth edge: what a rectangle of the pixels of the picture is, as
        Qt makes it with ``CompositionMode_Clear``. What is outside the picture is ignored.
        """
        left, top = max(0, box[0]), max(0, box[1])
        right, bottom = min(self.width, box[2]), min(self.height, box[3])
        if left >= right:
            return
        nothing = bytes(right - left)
        for row in range(top, bottom):
            start = row * self.width
            for plane in self._planes:
                plane[start + left : start + right] = nothing

    def shade(
        self,
        polygons: Iterable[Polygon],
        gradient: Gradient,
        x: int,
        y: int,
        box: Box | None = None,
    ) -> None:
        """Draws the inside of the outlines in the colors of ``gradient``, whose own (0, 0) is at
        (x, y), and nothing outside ``box``: each piece of line is cut where the bands change.
        """
        left, top, right, bottom = box or (0, 0, self.width, self.height)
        box = max(0, left), max(0, top), min(self.width, right), min(self.height, bottom)
        colors = gradient.colors
        pixels = [bytes(color) for color in colors]
        level = gradient.uy == 0  # every line is cut alike: those of the same ends are the same
        lines: dict[tuple[int, int, int], bytes] = {}
        for row, start, end, share in runs(polygons, box):
            at = row * self.width
            pieces = gradient.pieces(row - y, start - x, end - x)
            if len(pieces) > _FEW:
                line = lines.get((start, end, share)) if level else None
                if line is None:
                    line = b"".join(
                        [pixels[band] * (after - first) for first, after, band in pieces]
                    )
                    line = line.translate(_shares(share))
                    if level:
                        lines[start, end, share] = line
                self._lay(line, at + start)
                continue
            for first, after, band in pieces:
                part = slice(at + x + first, at + x + after)
                color = colors[band]
                under = _UNDER[round(color[3] * share / 255)]
                for plane, value in zip(self._planes, color, strict=True):
                    more = round(value * share / 255)
                    plane[part] = plane[part].translate(under).translate(_SUMS[more : more + 256])

    def copy(self, source: Canvas, x: int, y: int) -> None:
        """Takes the pixels of another picture, from its (x, y) on, in place of its own: all of
        them must be inside that one.
        """
        for own, other in zip(self._planes, source._planes, strict=True):
            for row in range(self.height):
                start = (y + row) * source.width + x
                own[row * self.width : (row + 1) * self.width] = other[start : start + self.width]

    def put(self, source: Canvas, x: int, y: int) -> None:
        """Writes the pixels of another picture, in place of its own, with its corner at (x, y):
        all of it must be inside this one.
        """
        for own, other in zip(self._planes, source._planes, strict=True):
            for row in range(source.height):
                start = (y + row) * self.width + x
                line = other[row * source.width : (row + 1) * source.width]
                own[start : start + source.width] = line

    def paste(self, picture: bytes, width: int, x: int, y: int) -> None:
        """Draws a picture at (x, y): four bytes a pixel, the colors multiplied by the opacity."""
        left, right = max(0, x), min(self.width, x + width)
        if left >= right:
            return
        for row in range(max(0, -y), min(len(picture) // (4 * width), self.height - y)):
            start = 4 * (row * width - x)
            self._lay(picture[start + 4 * left : start + 4 * right], (y + row) * self.width + left)

    def _lay(self, line: bytes, at: int) -> None:
        """Draws a line of pixels (four bytes each, the colors multiplied by the opacity) over
        those of the picture, from its pixel number ``at`` on.

        Each value becomes ``value + round(below * (255 - opacity) / 255)``, 255 at most,
        whichever way the line is laid: all at once where it is opaque, a pixel at a time when it
        is short, and otherwise by the arithmetic of whole lines.
        """
        opacity = line[3::4]
        count = len(opacity)
        part = slice(at, at + count)
        if min(opacity, default=255) == 255:
            for channel, plane in enumerate(self._planes):
                plane[part] = line[channel::4]
            return
        # The pixels that hold nothing, at both ends of the line, change nothing.
        first = (len(line) - len(line.lstrip(b"\0"))) // 4
        last = count - (len(line) - len(line.rstrip(b"\0"))) // 4
        if first or last < count:
            if first < last:
                self._lay(line[4 * first : 4 * last], at + first)
            return
        if count < _SHORT:
            for channel, plane in enumerate(self._planes):
                layers = zip(line[channel::4], opacity, plane[part], strict=True)
                plane[part] = bytes(_SUMS[value + _UNDER[a][below]] for value, a, below in layers)
            return
        # A long stretch of one opacity, as the inside of a shadow: it dims what is below alike.
        middle = count // 2
        level = opacity[middle : middle + 1]
        start = len(opacity[:middle].rstrip(level))
        end = count - len(opacity[middle:].lstrip(level))
        if end - start >= _LONG:
            if start:
                self._lay(line[: 4 * start], at)
            self._lay_even(line[4 * start : 4 * end], at + start, level[0])
            if end < count:
                self._lay(line[4 * end :], at + end)
            return
        # Each pixel in 16 bits of one large number. The product of what is below by what the
        # opacity leaves of it is added up bit by bit of the latter, then divided by 255 to the
        # nearest: (t + (t >> 8)) >> 8 with t = product + 128.
        ones = int.from_bytes(b"\x01\x00" * count, "little")
        low = 255 * ones
        rest = _lanes(opacity.translate(_REST))
        chosen = [((rest >> bit) & ones) * 0xFFFF for bit in range(8)]
        for channel, plane in enumerate(self._planes):
            below = _lanes(plane[part])
            product = 128 * ones
            for bit, lanes in enumerate(chosen):
                if lanes:
                    product += (below & lanes) << bit
            left = ((product + ((product >> 8) & low)) >> 8) & low
            plane[part] = _capped(left + _lanes(line[channel::4]), ones, count)

    def _lay_even(self, line: bytes, at: int, opacity: int) -> None:
        """:meth:`_lay` for a line whose pixels all have this opacity."""
        count = len(line) // 4
        if line.count(0) == len(line):
            return
        part = slice(at, at + count)
        under = _UNDER[opacity]
        for channel, plane in enumerate(self._planes):
            values = line[channel::4]
            if opacity == 255:
                plane[part] = values
            elif values == values[:1] * count:
                value = values[0]
                plane[part] = plane[part].translate(under).translate(_SUMS[value : value + 256])
            else:
                ones = int.from_bytes(b"\x01\x00" * count, "little")
                total = _lanes(plane[part].translate(under)) + _lanes(values)
                plane[part] = _capped(total, ones, count)

    def premultiplied(self) -> bytes:
        """The pixels, four bytes each, the colors multiplied by the opacity: as an Android
        bitmap holds them.
        """
        pixels = bytearray(4 * self.width * self.height)
        for channel, plane in enumerate(self._planes):
            pixels[channel::4] = plane
        return bytes(pixels)

    def rgb(self) -> bytes:
        """The pixels, three bytes each, over black."""
        pixels = bytearray(3 * self.width * self.height)
        for channel, plane in enumerate(self._planes[:3]):
            pixels[channel::3] = plane
        return bytes(pixels)

    def rgba(self) -> bytes:
        """The pixels, four bytes each."""
        *colors, opacity = self._planes
        pixels = bytearray(4 * self.width * self.height)
        pixels[3::4] = opacity
        for channel, plane in enumerate(colors):
            pixels[channel::4] = bytes(map(_color, plane, opacity))
        return bytes(pixels)


@cache
def _color(value: int, opacity: int) -> int:
    """The value of a channel before it was multiplied by the opacity."""
    return min(255, round(value * 255 / opacity)) if opacity else 0


def png(pixels: bytes, width: int, height: int) -> bytes:
    """A PNG file; ``pixels``: three or four bytes for each (with the opacity)."""
    size = len(pixels) // height
    lines = b"".join(b"\0" + pixels[at : at + size] for at in range(0, len(pixels), size))
    kind = 2 if size == 3 * width else 6
    header = struct.pack(">2I5B", width, height, 8, kind, 0, 0, 0)
    chunks = ((b"IHDR", header), (b"IDAT", zlib.compress(lines)), (b"IEND", b""))
    return b"\x89PNG\r\n\x1a\n" + b"".join(
        struct.pack(">I", len(data)) + name + data + struct.pack(">I", zlib.crc32(name + data))
        for name, data in chunks
    )
