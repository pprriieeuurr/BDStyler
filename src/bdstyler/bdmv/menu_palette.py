"""The palette that the buttons of a menu share on the disc: at most 254 colors.

An IG stream gives a menu one palette of 256 entries, shared by the three pictures of every
button. Two of them are not for its colors: ``bdmvkit`` keeps entry 0 for what is transparent
and numbers the colors from 1, and entry 255 is transparent by definition of the format — a
palette does not define it. A 255th color takes that entry: BDStyler 0.4.0 to 0.10.0 gave
``bdmvkit`` 255 colors, software players showed such a palette as it was written, and a set-top
player drew none of the buttons, which still answered the remote (docs/QUALIFICATION.md §5).
Hence 254 colors (:data:`MAX_COLORS`).

``bdmvkit`` (``igs.quantize``) makes the pictures fit by dropping the low bits of every channel,
alpha included, until few enough colors are left: a menu with antialiased texts and edges in
several colors falls to 4 or even 3 bits per channel, where an opaque button becomes 94 %
opaque, a faint fill disappears and every color moves by up to 16 levels (measured on the
templates by decoding the IG stream, as ``diagnostics.ig_pictures`` does: up to 31/255).

:func:`share_palette` chooses the palette beforehand, among the colors of the pictures
themselves: the most frequent one first, then, one at a time, the color worst served by those
already chosen — its distance to the nearest one, weighted by the square root of its pixel
count. The flat areas — fills, borders, texts — are thus kept exactly, and a rare shade far
from everything still gets its entry (weighting by the count itself served the edges worse:
measured on the templates, worst pixel 32 levels off instead of 22, for the same mean error);
each remaining color, an antialiasing shade, takes the nearest chosen one. Distances are
measured on premultiplied colors (what a pixel adds over what lies behind it) and on opacity,
so that two nearly transparent pixels count as close. Given at most 254 colors, ``bdmvkit``
keeps them as they are, in entries 1 to 254.

Pure Python, no Qt: ``gui/menu_raster.py`` calls it on the pictures of each menu before writing
them.
"""

from __future__ import annotations

import sys
from array import array
from collections import Counter
from collections.abc import Sequence

__all__ = ["MAX_COLORS", "color_count", "share_palette"]

MAX_COLORS = 254
"""Colors of the palette of a menu: its 256 entries less the transparent one that ``bdmvkit``
writes first (0) and the one that the format keeps transparent (255)."""

if array("I").itemsize != 4:  # pragma: no cover - every supported platform has 32-bit ints
    raise ImportError("menu_palette needs 32-bit unsigned ints")


def _pixels(picture: bytes) -> memoryview:
    """The pixels of an RGBA picture as native 32-bit integers (one per pixel)."""
    if len(picture) % 4:
        raise ValueError("an RGBA picture has 4 bytes per pixel")
    return memoryview(picture).cast("I")


def _rgba(pixel: int) -> tuple[int, int, int, int]:
    r, g, b, a = pixel.to_bytes(4, sys.byteorder)
    return r, g, b, a


def _visible(pictures: Sequence[bytes]) -> Counter[int]:
    """Pixel count of each visible color (alpha > 0) of the pictures."""
    counts: Counter[int] = Counter()
    for picture in pictures:
        counts.update(_pixels(picture))
    for pixel in [pixel for pixel in counts if not _rgba(pixel)[3]]:
        del counts[pixel]  # fully transparent: the palette's own entry, whatever its color
    return counts


def color_count(pictures: Sequence[bytes]) -> int:
    """Number of distinct visible colors (alpha > 0) among RGBA pictures."""
    return len(_visible(pictures))


def share_palette(pictures: Sequence[bytes], limit: int = MAX_COLORS) -> list[bytes]:
    """The RGBA pictures (straight alpha, 4 bytes per pixel) drawn again with at most ``limit``
    visible colors between them, all taken from the pictures; fully transparent pixels are left
    as they are. Pictures that already fit come back unchanged.
    """
    if limit < 1:
        raise ValueError("a palette needs at least one color")
    counts = _visible(pictures)
    if len(counts) <= limit:
        return [bytes(picture) for picture in pictures]
    # The most frequent first; equal counts by channels, so that the result never depends on
    # the order of the pictures.
    colors = sorted(counts, key=lambda pixel: (-counts[pixel], _rgba(pixel)))
    weights = [counts[pixel] ** 0.5 for pixel in colors]
    points = []
    for pixel in colors:
        red, green, blue, alpha = _rgba(pixel)
        points.append((red * alpha / 255, green * alpha / 255, blue * alpha / 255, float(alpha)))
    best = [float("inf")] * len(colors)  # squared distance to the nearest chosen color
    nearest = [0] * len(colors)
    for _ in range(limit):
        scores = [weight * distance for weight, distance in zip(weights, best, strict=True)]
        chosen = scores.index(max(scores))
        if best[chosen] == 0:
            break  # every color already has its own entry
        cr, cg, cb, ca = points[chosen]
        for index, (r, g, b, a) in enumerate(points):
            dr, dg, db, da = r - cr, g - cg, b - cb, a - ca
            distance = dr * dr + dg * dg + db * db + da * da
            if distance < best[index]:
                best[index] = distance
                nearest[index] = chosen
    mapping = {pixel: colors[nearest[index]] for index, pixel in enumerate(colors)}
    return [
        array("I", map(mapping.get, pixels, pixels)).tobytes() for pixels in map(_pixels, pictures)
    ]
