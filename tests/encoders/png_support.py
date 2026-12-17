"""PNG pictures as ffmpeg writes them for the tests that read them (``encoders/sub2video.py`` and
``core/bitmap_subtitles.py``): built here with ``zlib``, so that no test needs ffmpeg to have a
picture to read.
"""

from __future__ import annotations

import struct
import zlib
from collections.abc import Mapping

__all__ = ["chunk", "png"]


def chunk(kind: bytes, body: bytes) -> bytes:
    return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))


def png(
    width: int,
    height: int,
    pixels: bytes | None = None,
    *,
    depth: int = 8,
    color: int = 6,
    interlace: int = 0,
    filters: Mapping[int, int] | None = None,
    pieces: int = 4096,
    ihdr_size: tuple[int, int] | None = None,
) -> bytes:
    """A PNG as ffmpeg writes one with ``-pred 0`` (rows with filter byte 0, the data in IDAT
    chunks of ``pieces`` bytes, a pHYs chunk between): ``pixels`` is RGBA, row after row."""
    pixels = pixels if pixels is not None else bytes(range(256)) * (width * height * 4 // 256 + 1)
    pixels = pixels[: width * height * 4]
    rows = b"".join(
        bytes([(filters or {}).get(row, 0)]) + pixels[row * width * 4 : (row + 1) * width * 4]
        for row in range(height)
    )
    packed = zlib.compress(rows)
    shown_width, shown_height = ihdr_size or (width, height)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(
            b"IHDR",
            struct.pack(">IIBBBBB", shown_width, shown_height, depth, color, 0, 0, interlace),
        )
        + chunk(b"pHYs", struct.pack(">IIB", 2835, 2835, 1))
        + b"".join(
            chunk(b"IDAT", packed[start : start + pieces])
            for start in range(0, len(packed), pieces)
        )
        + chunk(b"IEND", b"")
    )
