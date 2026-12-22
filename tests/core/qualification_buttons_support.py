"""What the tests of the picture buttons of the qualification disc share: the project of the disc,
and the pictures that a disc holds for the six buttons of its main menu, made without Qt and
without ffmpeg (each button drawn as the renderers draw it: its fill, its picture over it, its
border over both, its four corners clear), read as the tool reads them from a clip.

A picture of a button is a whole 620 × 110 picture, as ``ig_pictures`` gives it; the judge reads
two bands of it, the border and the corners, and the tests change what they want of the rest.
"""

from __future__ import annotations

import struct
import zlib
from dataclasses import replace
from functools import cache
from pathlib import Path
from typing import Any

from bdstyler.core import qualification as q
from bdstyler.core import qualification_buttons as buttons
from bdstyler.models import FPS_23_976, Project

from .qualification_support import make_sources, media

__all__ = [
    "SIZE",
    "decode_png",
    "ideal",
    "ideal_reading",
    "plain_look",
    "project_of",
    "rgba",
    "sources_in",
    "with_pixels",
]

SIZE = buttons.SIZE
Looks = tuple[buttons.Look, ...]


def sources_in(folder: Path) -> q.QualificationSources:
    """The sources of the tool (its subtitle files written), without the source of a cadence, and
    the folder where the tool writes its pictures."""
    return replace(make_sources(folder), cadence=None, buttons=folder / "images")


def project_of(sources: q.QualificationSources, **options: Any) -> Project:
    """The project of the disc of the picture buttons (``options`` change what is asked)."""
    found = media(sources, FPS_23_976)
    return q.build_project(sources, **found, image_buttons=True, **options)


def plain_look(look: buttons.Look) -> buttons.Look:
    """``look`` without any picture: the plain box of the same fills and borders."""
    return replace(look, shared=None, own=(None, None, None))


def rgba(text: str) -> tuple[int, int, int, int]:
    """The color of ``#RRGGBBAA`` (written here, so that the tests do not lean on the judge)."""
    return tuple(int(text[k : k + 2], 16) for k in (1, 3, 5, 7))  # type: ignore[return-value]


@cache
def ideal(
    look: buttons.Look, state: int, shift: tuple[int, int] = (0, 0), border: int | None = None
) -> buttons.Picture:
    """What a writer that does everything right gives for ``look`` in ``state``: the fill, the
    picture over it (taken ``shift`` pixels away: a picture that is off by that much), the border
    of its colour and of its width (``border``: another width than the look's), the four corners
    clear. ``None`` for the picture of a look that has none.
    """
    width, height = SIZE
    fill = rgba(look.fills[state])
    colour, thick = look.borders[state]
    ring = bytes(rgba(colour))
    thick = thick if border is None else border
    name = look.drawn(state)
    plain = bytes(fill)
    rows = []
    for y in range(height):
        row = bytearray()
        for x in range(width):
            if x < thick or x >= width - thick or y < thick or y >= height - thick:
                row += ring
            elif name is None:
                row += plain
            else:
                top = buttons.art(name, (x - shift[0]) % width, (y - shift[1]) % height)
                row += bytes(top if top[3] == 255 else fill)  # the pictures are opaque or clear
        rows.append(bytes(row))
    pixels = bytearray(b"".join(rows))
    for x, y in ((0, 0), (width - 1, 0), (0, height - 1), (width - 1, height - 1)):
        start = (y * width + x) * 4
        pixels[start : start + 4] = bytes(4)
    return buttons.Picture(width, height, bytes(pixels))


def with_pixels(
    picture: buttons.Picture, changes: dict[tuple[int, int], tuple[int, int, int, int]]
) -> buttons.Picture:
    """``picture`` with the pixels at (x, y) of ``changes`` replaced."""
    pixels = bytearray(picture.rgba)
    for (x, y), value in changes.items():
        start = (y * picture.width + x) * 4
        pixels[start : start + 4] = bytes(value)
    return buttons.Picture(picture.width, picture.height, bytes(pixels))


def ideal_reading(looks: Looks = buttons.LOOKS) -> buttons.Reading:
    """What the clip of a disc made right holds: six buttons of three pictures, a palette of 255
    entries whose highest is 254."""
    return buttons.Reading(
        tuple((ideal(look, 0), ideal(look, 1), ideal(look, 2)) for look in looks), 255, 254
    )


def decode_png(data: bytes) -> tuple[int, int, bytes]:
    """The size and the RGBA pixels of a PNG file of the kind that the tool writes (8 bits, RGBA,
    not interlaced, every row unfiltered), with every length and every CRC checked. Written here
    from the format and not from the writer, which it must not follow."""
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    chunks: list[tuple[bytes, bytes]] = []
    at = 8
    while at < len(data):
        (length,) = struct.unpack(">I", data[at : at + 4])
        kind, body = data[at + 4 : at + 8], data[at + 8 : at + 8 + length]
        (crc,) = struct.unpack(">I", data[at + 8 + length : at + 12 + length])
        assert crc == zlib.crc32(kind + body), kind
        chunks.append((kind, body))
        at += 12 + length
    assert [kind for kind, _ in chunks] == [b"IHDR", b"IDAT", b"IEND"]
    width, height, depth, colour, compression, filtering, interlace = struct.unpack(
        ">IIBBBBB", chunks[0][1]
    )
    assert (depth, colour, compression, filtering, interlace) == (8, 6, 0, 0, 0)
    raw = zlib.decompress(chunks[1][1])
    stride = 4 * width
    assert len(raw) == height * (1 + stride) and chunks[2][1] == b""
    rows = []
    for y in range(height):
        row = raw[y * (1 + stride) : (y + 1) * (1 + stride)]
        assert row[0] == 0  # the filter "none"
        rows.append(row[1:])
    return width, height, b"".join(rows)
