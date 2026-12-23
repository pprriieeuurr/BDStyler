"""The picture of a video in a button, for the drawing without Qt (experimental, since 2.1.0).

The picture is a :class:`~bdstyler.encoders.ffmpeg.Frame` that was extracted at the size of its
box (:mod:`bdstyler.core.thumbnail_area`), so it is laid as it is, one pixel on one pixel: it is
not scaled here. Where it goes is decided by :func:`~bdstyler.core.thumbnail_area.frame_box`, for
this renderer and for the one of Qt alike.
"""

from __future__ import annotations

from collections.abc import Iterable

from bdstyler.core.thumbnail_area import Box
from bdstyler.encoders.ffmpeg import Frame

from .canvas import Canvas, Polygon, clipped

__all__ = ["lay_frame", "opaque"]


def opaque(frame: Frame) -> bytes:
    """The pixels of ``frame`` as a canvas lays them (four bytes each, the colors multiplied by the
    opacity), the opacity being full: the picture of a video has none to give, and the same is
    drawn whatever the fourth byte of an extracted pixel holds.
    """
    pixels = bytearray(frame.rgba)
    pixels[3::4] = b"\xff" * (len(pixels) // 4)
    return bytes(pixels)


def lay_frame(
    canvas: Canvas,
    frame: Frame,
    box: Box,
    outline: Iterable[Polygon],
    dx: int = 0,
    dy: int = 0,
) -> None:
    """Lays ``frame`` on ``canvas`` at the top left of ``box``, only where it is inside ``outline``
    (the outlines of the fill of the button with the widest border of its states, from its own
    corner, with their smooth edges: a button with big round corners and a thick border does not
    show the corners of its picture, nor beyond any of its borders), the corner of the button being
    at (``dx``, ``dy``) on the canvas.
    """
    left, top = box[0] + dx, box[1] + dy
    placed = [[(x + dx, y + dy) for x, y in polygon] for polygon in outline]
    canvas.paste(clipped(opaque(frame), frame.width, placed, left, top), frame.width, left, top)
