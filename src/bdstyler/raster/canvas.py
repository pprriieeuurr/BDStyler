"""Drawing in pure Python: outlines filled with a color, with smooth edges, over one another."""

from __future__ import annotations

import math
import struct
import zlib
from collections import defaultdict
from collections.abc import Iterable, Iterator
from functools import cache
from itertools import pairwise

from bdstyler.models import RGBA

__all__ = ["Box", "Canvas", "Polygon", "png", "runs"]

#: A closed outline, in pixels, y downwards.
Polygon = list[tuple[float, float]]
#: Left, top, right and bottom, in pixels.
Box = tuple[int, int, int, int]


def runs(polygons: Iterable[Polygon], box: Box) -> Iterator[tuple[int, int, int, int]]:
    """The pixels of ``box`` inside the outlines, by pieces of lines: y, first x, end (excluded)
    and how much of each pixel is inside (1 to 255).
    """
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


#: What is left of each value (0 to 255) under a layer of each opacity.
_UNDER = [
    bytes(round(value * (255 - opacity) / 255) for value in range(256)) for opacity in range(256)
]
#: Each value, then 255: ``_SUMS[n : n + 256]`` adds n to each value, up to 255.
_SUMS = bytes(range(256)) + b"\xff" * 255


class Canvas:
    """A picture, transparent at first."""

    def __init__(self, width: int, height: int) -> None:
        self.width = width
        self.height = height
        #: Red, green and blue, multiplied by the opacity, then the opacity itself.
        self._planes = [bytearray(width * height) for _ in range(4)]

    def fill(self, polygons: Iterable[Polygon], color: RGBA, box: Box | None = None) -> None:
        """Draws the inside of the outlines, and nothing outside ``box``."""
        left, top, right, bottom = box or (0, 0, self.width, self.height)
        box = max(0, left), max(0, top), min(self.width, right), min(self.height, bottom)
        layer = [channel * color.a / 255 for channel in color[:3]] + [color.a]
        for y, start, end, share in runs(polygons, box):
            part = slice(y * self.width + start, y * self.width + end)
            under = _UNDER[round(color.a * share / 255)]
            for plane, value in zip(self._planes, layer, strict=True):
                more = round(value * share / 255)
                plane[part] = plane[part].translate(under).translate(_SUMS[more : more + 256])

    def paste(self, picture: bytes, width: int, x: int, y: int) -> None:
        """Draws a picture at (x, y): four bytes a pixel, the colors multiplied by the opacity."""
        left, right = max(0, x), min(self.width, x + width)
        for row in range(max(0, -y), min(len(picture) // (4 * width), self.height - y)):
            start = 4 * (row * width - x)
            line = picture[start + 4 * left : start + 4 * right]
            part = slice((y + row) * self.width + left, (y + row) * self.width + right)
            opacity = line[3::4]
            for channel, plane in enumerate(self._planes):
                values = line[channel::4]
                if min(opacity, default=255) < 255:
                    layers = zip(values, opacity, plane[part], strict=True)
                    values = bytes(_SUMS[value + _UNDER[a][below]] for value, a, below in layers)
                plane[part] = values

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
