"""What a player shows of a subtitle picture: the picture as the PGS stream makes it.

The renderers draw white letters outlined in black; the stream keeps only a palette index per
pixel (:func:`~bdstyler.bdmv.pgs.quantize`: 16 blends between the outline and the letters, 15
opacities), and the colors of the letters and of the outline are those of its palette
(:func:`~bdstyler.bdmv.pgs.palette`, in BT.709 "studio" YCrCb). :func:`displayed` does the same
steps on a picture and gives back the pixels that the player would put on the screen, so that the
preview of the Compile dialog shows the colors and the steps of the opacity that the disc will
have, not those of the renderer.

No Qt: the dialog hands the pixels to Qt itself.
"""

from __future__ import annotations

from functools import cache

from bdstyler.bdmv import pgs
from bdstyler.subtitles import Picture

__all__ = ["displayed"]


def _channel(value: float) -> int:
    return max(0, min(255, round(value * 255)))


def _rgb(y: int, cr: int, cb: int) -> tuple[int, int, int]:
    """A palette color (BT.709, studio range) as 8-bit red, green and blue."""
    luma, blue_diff, red_diff = (y - 16) / 219, (cb - 128) / 224, (cr - 128) / 224
    red = luma + 1.5748 * red_diff
    blue = luma + 1.8556 * blue_diff
    green = (luma - 0.2126 * red - 0.0722 * blue) / 0.7152
    return _channel(red), _channel(green), _channel(blue)


@cache
def _tables(fill: str, outline: str) -> tuple[bytes, bytes, bytes, bytes]:
    """The red, green, blue and alpha of each of the 256 palette indexes, for ``bytes.translate``
    (an index that the palette does not have is transparent).
    """
    red, green, blue, alpha = (bytearray(256) for _ in range(4))
    for index, y, cr, cb, opacity in pgs.palette(fill, outline):
        red[index], green[index], blue[index] = _rgb(y, cr, cb)
        alpha[index] = opacity
    return bytes(red), bytes(green), bytes(blue), bytes(alpha)


def displayed(picture: Picture, fill: str, outline: str) -> Picture | None:
    """``picture`` (white letters outlined in black, as the renderers draw it) as the PGS stream
    shows it with the colors ``fill`` and ``outline`` (``#RRGGBB``): every pixel goes to its
    palette entry and back to straight RGBA. The picture is cut to what is visible, as in the
    stream, and keeps its place; ``None`` if nothing of it is visible.
    """
    quantized = pgs.quantize(picture)
    if quantized is None:
        return None
    indices, width, height, x, y = quantized
    out = bytearray(4 * len(indices))
    for channel, table in enumerate(_tables(fill, outline)):
        out[channel::4] = indices.translate(table)
    return Picture(rgba=bytes(out), width=width, height=height, x=x, y=y)
