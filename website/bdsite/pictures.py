"""The size of a picture, read from its first bytes: the pages give it to the browser, which then
keeps the room of a picture before it arrives.
"""

from __future__ import annotations

import struct
from functools import cache
from pathlib import Path


@cache
def size(path: Path) -> tuple[int, int]:
    """The width and the height of a WebP, PNG or JPEG file, in pixels."""
    data = path.read_bytes()
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return _webp(data, path)
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        width, height = struct.unpack(">II", data[16:24])
        return width, height
    if data[:2] == b"\xff\xd8":
        return _jpeg(data, path)
    raise ValueError(f"{path}: not a WebP, PNG or JPEG picture")


def _webp(data: bytes, path: Path) -> tuple[int, int]:
    kind = data[12:16]
    if kind == b"VP8X":
        width = int.from_bytes(data[24:27], "little") + 1
        height = int.from_bytes(data[27:30], "little") + 1
        return width, height
    if kind == b"VP8 ":
        width, height = struct.unpack("<HH", data[26:30])
        return width & 0x3FFF, height & 0x3FFF
    if kind == b"VP8L":
        bits = int.from_bytes(data[21:25], "little")
        return (bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1
    raise ValueError(f"{path}: a WebP picture of an unknown kind")


def _jpeg(data: bytes, path: Path) -> tuple[int, int]:
    index = 2
    while index + 9 < len(data):
        if data[index] != 0xFF:
            break
        marker = data[index + 1]
        length = int.from_bytes(data[index + 2 : index + 4], "big")
        if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
            height, width = struct.unpack(">HH", data[index + 5 : index + 9])
            return width, height
        index += 2 + length
    raise ValueError(f"{path}: the size of this JPEG picture cannot be read")
