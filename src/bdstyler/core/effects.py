"""What the effects of a menu element need, for both renderers: the outline of a text, the shadow
of a text or of a shape, the gradient of a shape, the opacity of an image, and the outline and the
shadow of the label of a button.

The menus are drawn twice: by Qt on the computer (:mod:`bdstyler.gui.painting`) and in pure Python
in the Android application (:mod:`bdstyler.raster.menus`). Each draws an element with its own
means; what an effect adds to it is worked out here, once, from plain bytes, so that the two
cannot disagree:

* a **mask** is one byte a pixel, row by row: how much of the pixel a silhouette covers (0 to
  255). :func:`spread` widens it (the outline of a text), :func:`blurred` softens it (a shadow)
  and :func:`tinted` paints it in a color;
* a **picture** is four bytes a pixel, red, green, blue and opacity, the colors multiplied by the
  opacity: what :meth:`bdstyler.raster.canvas.Canvas.paste` takes, and a ``QImage`` of the format
  ``Format_RGBA8888_Premultiplied``. :func:`faded` makes one more transparent (the opacity of an
  image);
* a :class:`Gradient` tells the color of each pixel of a shape. A gradient is made of bands of
  one color each, which both renderers fill alike, pixel for pixel;
* a :class:`Layer` is a picture to draw under an element: its shadow, the outline of its text.
  :func:`underlays` makes them from the silhouette of the element, the one thing that each
  renderer draws by its own means, and :func:`label_underlays` from that of the letters of a
  label, which each renderer cuts to the picture of the button; :func:`reach` tells how far they
  go beyond the box of an element, and :func:`drawn_box` the box of all that it draws.

Nothing here needs Qt, nor anything but the standard library. The pixels are never taken one by
one: a row of them is one very large integer, a pixel in each *lane* of a few bytes, or bytes that
``bytes.translate`` changes all at once.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from functools import lru_cache
from typing import NamedTuple

from ..models import shapes
from ..models.button import ButtonStyle
from ..models.color import RGBA
from ..models.elements import ShapeElement, TextElement
from ..models.enums import ShapeKind
from ..models.menu import MenuElement

__all__ = [
    "Gradient",
    "Layer",
    "blurred",
    "drawn_box",
    "faded",
    "figure_of",
    "gradient",
    "gradient_of",
    "has_underlay",
    "label_has_underlay",
    "label_look",
    "label_underlays",
    "look",
    "pixel_box",
    "reach",
    "spread",
    "tinted",
    "underlays",
]

#: The most pixels of a mask: beyond it an element gets no outline and no shadow, from both
#: renderers alike (:func:`underlays`), rather than hours of arithmetic. An element as large as
#: a menu is far below it: a shape, turned an eighth of a turn, takes 4,946,176 pixels under the
#: largest blur that the editors offer (5,400,976 under the largest that a file may hold), and a
#: text 3,831,604 in the largest font, with the widest outline and the largest blur that they
#: offer. The largest shape that the editors make is 1920 × 1920 (1280 × 1280 in the menu of a 720
#: disc), which the fields of the place give it (a handle of the desktop editor never makes a box
#: wider or taller than the menu, or than that box was when it was pressed, and the phone cuts to
#: the menu a side that it changes): it stays just under the limit, with 7,941,124 pixels near an
#: eighth of a turn under the largest blur that they offer. Only a file written by hand goes
#: beyond it. What counts for a shape is the length of its two sides together, not its area: near
#: an eighth of a turn its mask is about half the square of that length, so a long, thin shape
#: loses its shadow before a square one of the same area. Under that blur, both lose it near an
#: eighth of a turn once their two sides add up to about 3,860 pixels: a square of 1927 × 1927,
#: and a band of 3760 × 100, a tenth of its area. So does, in such a file, a text as large as a
#: menu whose font is about 1900 px or more under the widest outline and the largest blur that a
#: file may hold, for the mask of a text also grows by a quarter of the size of its font on each
#: side (:func:`_mask_box`).
_MOST_PIXELS = 8_000_000
#: The longest side of a mask, many times that of a menu. A mask is worked a row at a time: one
#: that is endless and a few pixels wide stays under the limit above, and would take as long as
#: a far larger one. It is also as far as a painter of Qt draws.
_LONGEST_SIDE = 32_767


# --------------------------------------------------------------------------- #
# Masks: a silhouette made wider, softer, then painted
# --------------------------------------------------------------------------- #
def spread(mask: bytes, width: int, height: int, radius: int) -> bytes:
    """``mask`` made wider by ``radius`` pixels: each pixel takes the greatest value of the mask
    within the disk ``dx * dx + dy * dy <= radius * radius + radius`` around it.

    The result has the size of the mask (what is outside the mask counts as 0); a radius of 0
    gives the mask back.
    """
    if radius <= 0 or not mask:
        return mask
    lane = 16  # bits: a byte, and room above it for the bit that tells the greater of two
    # The disk is a pile of lines: how far each goes to the left and to the right of its middle.
    reaches = [math.isqrt(radius * radius + radius - dy * dy) for dy in range(-radius, radius + 1)]
    # A line of the disk is two windows of 2 ** power pixels, the second one `rest` pixels further.
    powers = {reach: (2 * reach + 1).bit_length() - 1 for reach in reaches}
    lines = [(reach, power, 2 * reach + 1 - (1 << power)) for reach, power in powers.items()]
    limit = (1 << (lane * width)) - 1
    guard = int.from_bytes(b"\x00\x01" * (width + radius), "little")
    narrow_guard = guard & limit
    lanes = bytearray(2 * len(mask))
    lanes[::2] = mask
    view = memoryview(lanes)
    rows = [0] * height
    for y in range(height):
        row = int.from_bytes(view[2 * y * width : 2 * (y + 1) * width], "little")
        if not row:
            continue
        # windows[k]: for each pixel, the greatest of the 2 ** k pixels from it to the right. The
        # row is moved `radius` pixels to the right first, to leave room for those at its left.
        windows = [row << (lane * radius)]
        for power in range(max(powers.values())):
            last = windows[-1]
            windows.append(_greatest(last, last >> (lane << power), guard))
        across: dict[int, int] = {}
        for reach, power, rest in lines:
            window = windows[power]
            line = _greatest(window, window >> (lane * rest), guard) if rest else window
            across[reach] = (line >> (lane * (radius - reach))) & limit
        # A row within reach of this one sees it through one line of the disk: it takes that.
        for target in range(max(0, y - radius), min(height, y + radius + 1)):
            line = across[reaches[target - y + radius]]
            below = rows[target]
            rows[target] = _greatest(below, line, narrow_guard) if below else line
    return b"".join(row.to_bytes(2 * width, "little")[::2] for row in rows)


def _greatest(a: int, b: int, guard: int) -> int:
    """The greater byte of each lane of ``a`` and of ``b``; ``guard``: bit 8 of each lane."""
    over = (a | guard) - b  # 256 + a - b in each lane: bit 8 is still there where a >= b
    kept = over & guard
    return b + (over & (kept - (kept >> 8)))


def blurred(mask: bytes, width: int, height: int, blur: int) -> bytes:
    """``mask`` blurred over ``blur`` pixels: three box means, one after the other, whose radii
    add up to ``blur``, as equal as possible, the larger ones first (7: 3, 2 and 2; 1: 1 alone).

    A box mean of radius r gives each pixel the mean of the (2r + 1) ** 2 pixels around it, those
    outside the mask counting as 0, rounded to the nearest whole level: ``(2 * total + count) //
    (2 * count)``. The count is odd, so a mean never falls halfway between two levels.

    The result has the size of the mask: what the blur would add around it is lost, so the mask
    must come with that margin. A blur of 0 gives the mask back.
    """
    if not mask:
        return mask
    for radius in ((blur + 2) // 3, (blur + 1) // 3, blur // 3):
        if radius > 0:
            mask = _box_mean(mask, width, radius)
    return mask


def _box_mean(mask: bytes, width: int, radius: int) -> bytes:
    """The mean of the (2 * radius + 1) ** 2 pixels around each pixel of ``mask``, rounded to the
    nearest whole level; the rows of the mask are ``width`` pixels long.

    The sum of a box is divided by a multiplication: by ``2 ** shift / count`` rounded up, after
    which ``shift`` bits are dropped. With T = total + count // 2 (at most 255.5 * count), that
    gives T // count exactly as long as 255.5 * count ** 2 <= 2 ** shift. The product is then
    below 2 ** (shift + 8): that many bits make the lane of a pixel.
    """
    side = 2 * radius + 1
    count = side * side
    shift = 8
    while 511 * count * count > 2 << shift:
        shift += 8
    lane = shift + 8
    size = lane // 8
    limit = (1 << (lane * width)) - 1
    ones = limit // ((1 << lane) - 1)  # 1 in each lane
    half = ones * (count // 2)
    multiplier = -(-(1 << shift) // count)
    step = size * width
    lanes = bytearray(step)  # those of one row: the whole mask in lanes is several times its size
    # Across: each pixel gets the sum of the `side` pixels around it, as the sum of that many
    # copies of the row, each moved one pixel further (1, 2, 4… copies at a time).
    sums = []
    for at in range(0, len(mask), width):
        lanes[::size] = mask[at : at + width]
        row = int.from_bytes(lanes, "little")
        total, block, copies, done, left = 0, row, 1, 0, side if row else 0
        while left:
            if left & 1:
                total += block << (lane * done)
                done += copies
            left >>= 1
            if left:
                block += block << (lane * copies)
                copies *= 2
        sums.append((total >> (lane * radius)) & limit)
    # Down: the sum of `side` rows follows the row it is for, then it is divided. The mean is
    # the byte above the `shift` bits of each lane.
    means = []
    nothing = bytes(width)
    running = 0
    for y in range(-radius, len(sums)):
        if y + radius < len(sums):
            running += sums[y + radius]
        if y - radius > 0:
            running -= sums[y - radius - 1]
        if y >= 0 and running:
            scaled = (running + half) * multiplier
            means.append(scaled.to_bytes(step, "little")[size - 1 :: size])
        elif y >= 0:
            means.append(nothing)
    return b"".join(means)


def tinted(mask: bytes, color: str) -> bytes:
    """The picture of ``mask`` painted in ``color`` ("#RRGGBBAA"): four bytes a pixel, the colors
    multiplied by the opacity.

    The opacity of a pixel is ``round(level * a / 255)`` and each of its colors ``round(opacity *
    c / 255)``, never above the opacity.
    """
    red, green, blue, alpha = RGBA.from_hex(color)
    opacities = [round(level * alpha / 255) for level in range(256)]
    pixels = bytearray(4 * len(mask))
    for channel, value in enumerate((red, green, blue)):
        levels = bytes(round(opacity * value / 255) for opacity in opacities)
        pixels[channel::4] = mask.translate(levels)
    pixels[3::4] = mask.translate(bytes(opacities))
    return bytes(pixels)


def faded(pixels: bytes, opacity: int) -> bytes:
    """A picture (colors multiplied by the opacity) at ``opacity`` percent: each byte becomes
    ``round(value * opacity / 100)``, a half going to the even level as ``round`` does.
    """
    if opacity >= 100:
        return pixels
    return pixels.translate(bytes(round(value * opacity / 100) for value in range(256)))


# --------------------------------------------------------------------------- #
# The gradient of a shape
# --------------------------------------------------------------------------- #
class Gradient(NamedTuple):
    """A gradient: bands of one color each, across an axis. Made by :func:`gradient`.

    A point is in the band ``floor((t - start) / length * N)`` of the N bands (the first or the
    last one when it is beyond them), ``t = x * ux + y * uy`` being where it is along the axis.
    A pixel is in the band of its center, (x + 0.5, y + 0.5).
    """

    #: The unit vector of the axis (y downwards).
    ux: float
    uy: float
    #: Where the first band begins along the axis, and how far the last one ends from there.
    start: float
    length: float
    #: The color of each band: red, green and blue multiplied by the opacity, then the opacity.
    colors: tuple[tuple[int, int, int, int], ...]

    def band(self, x: float, y: float) -> int:
        """The band of a point: 0 for the first one."""
        count = len(self.colors)
        if count == 1:
            return 0
        share = (x * self.ux + y * self.uy - self.start) / self.length
        return max(0, min(count - 1, math.floor(share * count)))

    def pieces(self, y: int, start: int, end: int) -> list[tuple[int, int, int]]:
        """The pixels ``start`` to ``end`` (excluded) of line ``y`` cut by band, from left to
        right: first x, end (excluded) and band, each pixel being in the band of its center.
        """
        if start >= end:
            return []
        first, last = self.band(start + 0.5, y + 0.5), self.band(end - 0.5, y + 0.5)
        if first == last:
            return [(start, end, first)]
        count = len(self.colors)
        step = 1 if first < last else -1
        edges: Sequence[int]
        if self.uy == 0:  # every line is cut at the same places
            met = first if step > 0 else count - 1 - first
            edges = _cuts(self.ux, self.start, self.length, count)[met : met + abs(last - first)]
        else:
            bands = range(first + step, last + step, step)
            row = (y + 0.5) * self.uy
            edges = _edges(self.ux, row, self.start, self.length, count, bands)
        pieces = []
        x, band = start, first
        for edge in edges:
            if edge > x:  # else no pixel has its center in that band
                pieces.append((x, edge, band))
                x = edge
            band += step
        pieces.append((x, end, last))
        return pieces

    def texture(self, left: int, top: int, width: int, height: int) -> bytes:
        """The picture of a box, each pixel in the color of its band: four bytes a pixel, row by
        row.
        """
        if width <= 0 or height <= 0:
            return b""
        colors = [bytes(color) for color in self.colors]

        def line(y: int) -> bytes:
            pieces = self.pieces(y, left, left + width)
            return b"".join(colors[band] * (end - start) for start, end, band in pieces)

        if self.uy == 0:
            return line(top) * height
        return b"".join(line(y) for y in range(top, top + height))


def gradient(fill: str, end: str, angle: float, corners: Sequence[tuple[float, float]]) -> Gradient:
    """The gradient from ``fill`` to ``end`` ("#RRGGBBAA") across ``corners``.

    Its axis is the unit vector at ``angle`` degrees clockwise (0: to the right, 90: downwards);
    it runs from the corner that is first along it to the one that is last. The two colors are
    multiplied by their opacity and rounded to whole levels, c0 and c1; there are as many bands
    as levels between them, yet none thinner than a pixel: ``N = max(1, min(ceil(length), max(|c1
    - c0|) + 1))``, and band k is of the color ``round(c0 + (c1 - c0) * k / (N - 1))``, a half
    going to the even level as ``round`` does.

    A length that is a whole number of pixels but for a hair counts as that number: the corners
    of a turned box come out of sines and cosines, and what these leave must not add a band.
    """
    ux, uy = _direction(angle)
    along = [x * ux + y * uy for x, y in corners]
    start = min(along)
    length = max(along) - start
    first, last = _premultiplied(fill), _premultiplied(end)
    furthest = max(abs(b - a) for a, b in zip(first, last, strict=True))
    count = max(1, min(math.ceil(round(length, 6)), furthest + 1))
    colors = [first]
    for index in range(1, count):
        r, g, b, a = (
            round(c0 + (c1 - c0) * index / (count - 1)) for c0, c1 in zip(first, last, strict=True)
        )
        colors.append((r, g, b, a))
    return Gradient(ux, uy, start, length, tuple(colors))


def _direction(angle: float) -> tuple[float, float]:
    """The unit vector at ``angle`` degrees clockwise from the right (y downwards): exactly
    along x or y for a multiple of a quarter turn.
    """
    quarters, rest = divmod(angle, 90)
    if not rest:
        return ((1.0, 0.0), (0.0, 1.0), (-1.0, 0.0), (0.0, -1.0))[int(quarters) % 4]
    return math.cos(math.radians(angle)), math.sin(math.radians(angle))


def _premultiplied(color: str) -> tuple[int, int, int, int]:
    """Red, green and blue multiplied by the opacity (whole levels), then the opacity."""
    red, green, blue, alpha = RGBA.from_hex(color)
    return round(red * alpha / 255), round(green * alpha / 255), round(blue * alpha / 255), alpha


def _edges(
    ux: float, row: float, begin: float, length: float, count: int, bands: range
) -> list[int]:
    """Along a line of pixels, where each band of ``bands`` begins: the x of its first pixel, or
    of the first pixel beyond it when no pixel has its center in that band. The bands are given
    in the order of the line, from left to right.

    ``ux``, ``begin``, ``length`` and ``count`` are those of a :class:`Gradient` (its axis, its
    start, its length and how many bands it has) and ``row`` is what the y of the line adds to
    the place of a pixel along the axis.

    Where a band begins is worked out, then checked with the very numbers that
    :meth:`Gradient.band` gets at the centers of the pixels there: what floating point
    arithmetic leaves cannot put a pixel in the wrong band.
    """
    rising = ux > 0  # the bands go up from left to right

    def reached(x: int, level: int) -> bool:
        """Whether pixel x is in the band looked for, or beyond it."""
        return (((x + 0.5) * ux + row - begin) / length * count >= level) is rising

    edges = []
    for band in bands:
        # A band begins `band` bands from the start and ends where the next one begins: going
        # down, a line enters it by its end.
        level = band if rising else band + 1
        center = (level * length / count + begin - row) / ux
        x = math.ceil(center - 0.5) if rising else math.floor(center - 0.5) + 1
        if not reached(x, level) or reached(x - 1, level):
            x = _first(reached, level, x)
        edges.append(x)
    return edges


@lru_cache(maxsize=64)
def _cuts(ux: float, begin: float, length: float, count: int) -> tuple[int, ...]:
    """Where each band but the first one met begins, from left to right, on any line of a
    gradient whose axis is horizontal: the same on every line, hence kept.
    """
    bands = range(1, count) if ux > 0 else range(count - 2, -1, -1)
    return tuple(_edges(ux, 0.0, begin, length, count, bands))


def _first(reached: Callable[[int, int], bool], level: int, near: int) -> int:
    """The least x that has reached ``level``, every greater one having reached it too: looked
    for from ``near``, by steps that double, then by halves.
    """
    step = 1
    if reached(near, level):
        high = near
        while reached(high - step, level):
            high -= step
            step *= 2
        low = high - step
    else:
        low = near
        while not reached(low + step, level):
            low += step
            step *= 2
        high = low + step
    while high - low > 1:
        middle = (low + high) // 2
        if reached(middle, level):
            high = middle
        else:
            low = middle
    return high


# --------------------------------------------------------------------------- #
# The effects of an element
# --------------------------------------------------------------------------- #
class Layer(NamedTuple):
    """A picture to draw under an element: four bytes a pixel, the colors multiplied by the
    opacity, row by row, placed from the corner of the box of the element.
    """

    x: int
    y: int
    width: int
    height: int
    pixels: bytes


def has_underlay(element: MenuElement) -> bool:
    """Whether something is drawn under ``element``: the outline of a text, or a shadow, in a
    color that shows.
    """
    return _outlined(element) or _shadowed(element)


def _outlined(element: MenuElement) -> bool:
    """Whether an outline is drawn around the letters of ``element``."""
    return (
        isinstance(element, TextElement)
        and element.outline_width > 0
        and _shows(element.outline_color)
    )


def _shadowed(element: MenuElement) -> bool:
    """Whether a shadow is drawn under ``element``."""
    return (
        isinstance(element, TextElement | ShapeElement)
        and element.shadow
        and _shows(element.shadow_color)
    )


def _shows(color: str) -> bool:
    """Whether what is painted in ``color`` can be seen: nothing of a wholly transparent one."""
    return RGBA.from_hex(color).a > 0


#: An outline: its width, and its color, ``None`` for one that does not show (it still widens the
#: shadow).
_Outline = tuple[int, str | None]
#: A shadow: its color, its offset to the right and down, and its blur.
_Shadow = tuple[str, int, int, int]


def _outline(width: int, color: str) -> _Outline | None:
    """An outline as :func:`_layers` takes it; ``None``: no outline."""
    return (width, color if _shows(color) else None) if width > 0 else None


def label_has_underlay(style: ButtonStyle) -> bool:
    """Whether something is drawn under the label of a button: an outline or a shadow, in a color
    that shows.
    """
    return (style.text_outline_width > 0 and _shows(style.text_outline_color)) or (
        _label_shadow(style) is not None
    )


def _label_shadow(style: ButtonStyle) -> _Shadow | None:
    """The shadow of the label as :func:`_layers` takes it; ``None``: none that shows."""
    if not (style.text_shadow and _shows(style.text_shadow_color)):
        return None
    return (
        style.text_shadow_color,
        style.text_shadow_dx,
        style.text_shadow_dy,
        style.text_shadow_blur,
    )


def figure_of(element: ShapeElement) -> shapes.Figure:
    """The outlines of a shape as it is turned, from the corner of its box."""
    rect = element.rect
    return shapes.figure(
        element.shape,
        rect.width,
        rect.height,
        element.corner_radius,
        element.rotation,
        element.stroke_width,
    )


def gradient_of(element: ShapeElement) -> Gradient:
    """The gradient that fills a shape, from the corner of its box: from its color to the one of
    the end, across its box, and turned with it.
    """
    rect = element.rect
    return gradient(
        element.fill,
        element.gradient_color,
        element.gradient_angle + element.rotation,
        shapes.corners(rect.width, rect.height, element.rotation),
    )


def pixel_box(points: Sequence[tuple[float, float]]) -> tuple[int, int, int, int]:
    """The whole pixels that an outline reaches: left, top, right and bottom (excluded)."""
    xs = [x for x, _ in points]
    ys = [y for _, y in points]
    # A whole number missed by a hair is that number: nothing shows of so thin a sliver.
    return (
        math.floor(round(min(xs), 6)),
        math.floor(round(min(ys), 6)),
        math.ceil(round(max(xs), 6)),
        math.ceil(round(max(ys), 6)),
    )


def reach(element: MenuElement) -> tuple[int, int, int, int]:
    """How far beyond its box ``element`` may draw, in whole pixels: at its left, above it, at
    its right and below it. It is what :func:`drawn_box` has outside that box.

    A shape turned goes beyond its box, and so does the stroke of a rectangle or of an ellipse
    that is wider than a side of it; so do a shadow and the outline of a text, with a pixel of
    smooth edge around them and, for a text, the room of the letters that overhang its box
    (:func:`_mask_box`). Nothing but zeros for an element without them, as for a shape turned
    upside down.
    """
    rect = element.rect
    left, top, right, bottom = drawn_box(element)
    return max(0, -left), max(0, -top), max(0, right - rect.width), max(0, bottom - rect.height)


def drawn_box(element: MenuElement) -> tuple[int, int, int, int]:
    """The box of all that ``element`` may draw, in whole pixels from the corner of its own box:
    left, top, right and bottom (the last two excluded). It is what a picture of the element
    alone has to hold, and no more.

    It is the box that the element fills (:func:`_filled_box`), which is not its own once a shape
    is turned, and with it what goes beyond: the stroke of a rectangle or of an ellipse that is
    wider than a side of it, a shadow and the outline of a text, with a pixel of smooth edge
    around them and, for a text, the room of the letters that overhang its box
    (:func:`_mask_box`). As for :func:`reach`, a text without a shadow nor an outline counts as
    staying in its box.

    It is never empty: a shape that draws nothing at all, as a pen that stands on a point does,
    has a pixel there.
    """
    left, top, right, bottom = _filled_box(element)
    for box in _boxes_beyond(element):
        left, top = min(left, box[0]), min(top, box[1])
        right, bottom = max(right, box[2]), max(bottom, box[3])
    return left, top, max(right, left + 1), max(bottom, top + 1)


def _filled_box(element: MenuElement) -> tuple[int, int, int, int]:
    """The box that an element fills, from the corner of its own: left, top, right and bottom.

    Its own box, but for a shape that is turned: by a quarter turn, the box turned with it; by
    any other angle, the whole pixels that its outline reaches, for it does not cover its box.
    """
    rect = element.rect
    if isinstance(element, ShapeElement) and element.rotation % 180:
        if element.rotation % 90:
            return pixel_box(figure_of(element).outer)
        width, height, x, y = shapes.quarter_box(rect.width, rect.height, element.rotation)
        return x, y, x + width, y + height
    return 0, 0, rect.width, rect.height


def _boxes_beyond(element: MenuElement) -> list[tuple[int, int, int, int]]:
    """The boxes of what an element may draw outside the box that it fills, from the corner of
    its own: left, top, right and bottom.
    """
    boxes: list[tuple[int, int, int, int]] = []
    if isinstance(element, ShapeElement):
        rect = element.rect
        # The pen of a rectangle or of an ellipse is as wide as asked: wider than a side, it
        # comes out of the box, whichever way the box is turned.
        pen = element.shape in (ShapeKind.RECTANGLE, ShapeKind.ELLIPSE)
        if pen and element.stroke_width > min(rect.width, rect.height):
            boxes.append(pixel_box(figure_of(element).outer))
    if isinstance(element, TextElement | ShapeElement) and has_underlay(element):
        x, y, width, height = _mask_box(element)
        if _outlined(element):
            boxes.append((x, y, x + width, y + height))
        if _shadowed(element):
            x, y = x + element.shadow_dx, y + element.shadow_dy
            boxes.append((x, y, x + width, y + height))
    return boxes


def _mask_box(element: TextElement | ShapeElement) -> tuple[int, int, int, int]:
    """The box of the mask of an element, from its corner (left, top, width and height): what
    holds its silhouette, and the room around it that the outline and the blur spread into, with
    a pixel for the smooth edge.

    The letters of a text overhang its box: the tail of a j at its left, the top of an italic f
    at its right, by about a tenth of the size of the font where it was measured. Their
    silhouette is asked a quarter of that size further each way.
    """
    blur = element.shadow_blur if _shadowed(element) else 0
    if isinstance(element, TextElement):
        left, top, right, bottom = 0, 0, element.rect.width, element.rect.height
        margin = element.outline_width + blur + 1 + math.ceil(element.font.size / 4)
    else:
        left, top, right, bottom = pixel_box(figure_of(element).outer)
        margin = blur + 1
    return left - margin, top - margin, right - left + 2 * margin, bottom - top + 2 * margin


def look(element: MenuElement) -> tuple[object, ...]:
    """What the layers under ``element`` are made from, its place apart: two elements of the
    same look have the same layers, wherever they are. Empty for an element without any.

    The font of a text is told here by the name of its family: what the letters are really drawn
    with is for the renderer to add.
    """
    if not isinstance(element, TextElement | ShapeElement) or not has_underlay(element):
        return ()
    rect = element.rect
    shadow = _shadow_of(element)
    if isinstance(element, TextElement):
        font = element.font
        outline = _outline(element.outline_width, element.outline_color)
        return (
            "text", rect.width, rect.height, element.text, font.family, font.size, font.bold,
            font.italic, element.align.value, outline, shadow,
        )  # fmt: skip
    return (
        "shape", rect.width, rect.height, element.shape.value, element.corner_radius,
        element.rotation, element.stroke_width, shadow,
    )  # fmt: skip


def label_look(style: ButtonStyle) -> tuple[object, ...]:
    """What the layers under the label of a button are made from, its letters apart; empty when
    nothing of them shows.
    """
    if not label_has_underlay(style):
        return ()
    outline = _outline(style.text_outline_width, style.text_outline_color)
    return ("label", outline, _label_shadow(style))


def _shadow_of(element: TextElement | ShapeElement) -> _Shadow | None:
    """The shadow of an element as :func:`_layers` takes it; ``None``: none that shows."""
    if not _shadowed(element):
        return None
    return element.shadow_color, element.shadow_dx, element.shadow_dy, element.shadow_blur


def underlays(
    element: MenuElement, silhouette: Callable[[int, int, int, int], bytes]
) -> list[Layer]:
    """The layers under ``element``, in the order they are painted: its shadow, then the outline
    of its text.

    ``silhouette(left, top, width, height)`` gives the mask of that box, placed from the corner
    of the element: how much of each of its pixels the element covers, were it opaque. For a text,
    its letters; for a shape, the ``outer`` outline of its :func:`figure_of`. It is asked once,
    for a box that holds the silhouette and the room that the effects need around it.

    The outline is the silhouette made wider (:func:`spread`); the shadow is the silhouette, the
    outline with it, blurred (:func:`blurred`) and moved by whole pixels. A layer whose color is
    wholly transparent is not made; an outline of such a color still widens the shadow.

    An element far larger than any menu gets no layer, and its silhouette is not asked.
    """
    if not isinstance(element, TextElement | ShapeElement) or not has_underlay(element):
        return []
    outline = None
    if isinstance(element, TextElement):
        outline = _outline(element.outline_width, element.outline_color)
    return _layers(_mask_box(element), silhouette, outline, _shadow_of(element))


def label_underlays(
    style: ButtonStyle,
    area: tuple[float, float, float, float],
    size: int,
    silhouette: Callable[[int, int, int, int], bytes],
) -> list[Layer]:
    """The layers under the label of a button, in the order they are painted: its shadow, then its
    outline, made as those of a text (:func:`underlays`).

    ``area``: the box that the letters are laid out in (left, top, right and bottom, from any
    corner: the layers are placed from the same), which cuts them where they do not fit in it;
    ``size``: that of the font; ``silhouette(left, top, width, height)`` gives the mask of the
    letters in that box. The renderer cuts what it draws to the picture of the button.
    """
    if not label_has_underlay(style):
        return []
    outline = _outline(style.text_outline_width, style.text_outline_color)
    shadow = _label_shadow(style)
    # the room of :func:`_mask_box`, around the box that the letters are laid out in
    margin = style.text_outline_width + (shadow[3] if shadow else 0) + 1 + math.ceil(size / 4)
    left, top = math.floor(area[0]) - margin, math.floor(area[1]) - margin
    box = left, top, math.ceil(area[2]) + margin - left, math.ceil(area[3]) + margin - top
    return _layers(box, silhouette, outline, shadow)


def _layers(
    box: tuple[int, int, int, int],
    silhouette: Callable[[int, int, int, int], bytes],
    outline: _Outline | None,
    shadow: _Shadow | None,
) -> list[Layer]:
    """The shadow and the outline of the silhouette in ``box`` (left, top, width and height),
    none for a box too large (:data:`_MOST_PIXELS`), whose silhouette is then not asked.
    """
    left, top, width, height = box
    if width * height > _MOST_PIXELS or max(width, height) > _LONGEST_SIDE:
        return []
    mask = silhouette(left, top, width, height)
    layers: list[Layer] = []
    if outline is not None:
        spread_by, color = outline
        mask = spread(mask, width, height, spread_by)
        if color is not None:
            layers.append(Layer(left, top, width, height, tinted(mask, color)))
    if shadow is not None:
        color, dx, dy, blur = shadow
        soft = blurred(mask, width, height, blur)
        layers.insert(0, Layer(left + dx, top + dy, width, height, tinted(soft, color)))
    return layers
