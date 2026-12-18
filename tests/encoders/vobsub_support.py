"""A VobSub made by hand, for what ffmpeg's own ``dvdsub`` encoder cannot make: a subpicture that
has **no stop command** (nor one that stops after no time), as some DVD authoring tools write them.

The encoder always writes a stop command (it says 0xFFFF when it is not told the length of a cue),
so the streams of ``bitmap_stream_support.py`` never show what a decoder does with a subpicture
that nothing ends. Here the subpictures are written byte by byte (the format is the DVD's SPU:
a header, two interlaced fields of run-length coded rows of 4 colors, then control sequences with
the start, the stop, the palette, the opacities, the area and the offsets of the fields) and put in
a Matroska file (``S_VOBSUB``, whose CodecPrivate is the ``.idx`` text), which ffmpeg reads.
"""

from __future__ import annotations

import struct
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

__all__ = ["Subpicture", "vobsub_mkv"]

#: The box of a subpicture: width and height in pixels (a row is coded with runs of up to 255).
BOX = (200, 40)
#: What the stop command of a subpicture says is its length: units of 1024 / 90000 s.
STOP_UNIT_S = 1024 / 90000
_INDEX = (
    "# VobSub index file, v7 (do not modify this line!)\n"
    "size: 720x480\norg: 0, 0\nscale: 100%, 100%\nalpha: 100%\nsmooth: OFF\nfadein/out: 0, 0\n"
    "align: OFF at LEFT TOP\ntime offset: 0\nforced subs: OFF\n"
    "palette: 000000, ffffff, 808080, 101010, ff0000, 00ff00, 0000ff, ffff00, 00ffff, ff00ff, "
    "c0c0c0, 404040, e0e0e0, a0a0a0, 606060, 202020\n"
    "custom colors: OFF, tridx: 0000, colors: 000000, 000000, 000000, 000000\n"
    "langidx: 0\nid: fr, index: 0\n"
)


@dataclass(frozen=True, slots=True)
class Subpicture:
    """A box of 200 × 40 pixels (white, with a border of the fourth color) that shows from
    ``time_ms`` at ``top`` (a row of the 720 × 480 canvas). ``stop_after``: the delay of its stop
    command in units of 1024 / 90000 s, or ``None`` for a subpicture without a stop command."""

    time_ms: int
    top: int = 400
    stop_after: int | None = None


def vobsub_mkv(path: Path, subpictures: Sequence[Subpicture], *, seconds: float = 30.0) -> Path:
    """A Matroska file of ``seconds`` with one ``S_VOBSUB`` stream made of ``subpictures``."""
    blocks: dict[int, bytes] = {}
    for subpicture in subpictures:
        cluster = subpicture.time_ms // 10_000 * 10_000
        offset = subpicture.time_ms - cluster  # a block's time is a 16-bit offset in its cluster
        blocks[cluster] = blocks.get(cluster, b"") + _element(
            0xA3, b"\x81" + struct.pack(">h", offset) + b"\x00" + _spu(subpicture)
        )
    track = _element(
        0xAE,
        _uint(0xD7, 1) + _uint(0x73C5, 1) + _uint(0x83, 17) + _uint(0x9C, 0)
        + _element(0x86, b"S_VOBSUB") + _element(0x63A2, _INDEX.encode()),
    )  # fmt: skip
    header = _element(
        0x1A45DFA3,
        _uint(0x4286, 1) + _uint(0x42F7, 1) + _uint(0x42F2, 4) + _uint(0x42F3, 8)
        + _element(0x4282, b"matroska") + _uint(0x4287, 4) + _uint(0x4285, 2),
    )  # fmt: skip
    info = _element(
        0x1549A966,
        _uint(0x2AD7B1, 1_000_000) + _element(0x4489, struct.pack(">d", seconds * 1000)),
    )
    clusters = b"".join(
        _element(0x1F43B675, _uint(0xE7, cluster) + body)
        for cluster, body in sorted(blocks.items())
    )
    segment = _element(0x18538067, info + _element(0x1654AE6B, track) + clusters)
    path.write_bytes(header + segment)
    return path


# --------------------------------------------------------------------------- #
# Matroska
# --------------------------------------------------------------------------- #
def _element(identifier: int, body: bytes) -> bytes:
    """An EBML element: its id, the size of its body (as a variable-length integer), its body."""
    name = identifier.to_bytes((identifier.bit_length() + 7) // 8, "big")
    for length in range(1, 9):
        if len(body) < (1 << (7 * length)) - 1:
            return name + ((1 << (7 * length)) | len(body)).to_bytes(length, "big") + body
    raise ValueError("an element this big is not made by the tests")


def _uint(identifier: int, value: int) -> bytes:
    return _element(identifier, value.to_bytes(max(1, (value.bit_length() + 7) // 8), "big"))


# --------------------------------------------------------------------------- #
# The subpicture (SPU)
# --------------------------------------------------------------------------- #
def _rows() -> list[list[int]]:
    """The color index of each pixel, row after row: a border of 3 around a fill of 1."""
    width, height = BOX
    return [
        [3] * width if row in (0, height - 1) else [3] + [1] * (width - 2) + [3]
        for row in range(height)
    ]


def _coded(row: list[int]) -> bytes:
    """A row as runs of a color: a run of 3 or less is one nibble (length, color), longer ones
    take 2, 3 or 4; the row ends on a whole byte."""
    nibbles: list[int] = []
    position = 0
    while position < len(row):
        end = position
        while end < len(row) and row[end] == row[position]:
            end += 1
        value = ((end - position) << 2) | row[position]
        run = end - position
        size = 1 if run < 4 else 2 if run < 16 else 3 if run < 64 else 4
        nibbles += [(value >> (4 * shift)) & 15 for shift in reversed(range(size))]
        position = end
    nibbles += [0] * (len(nibbles) % 2)
    return bytes((nibbles[k] << 4) | nibbles[k + 1] for k in range(0, len(nibbles), 2))


def _area(left: int, right: int, top: int, bottom: int) -> bytes:
    """The command that gives the area: four 12-bit numbers packed in 6 bytes."""
    return bytes(
        (
            left >> 4,
            (left & 15) << 4 | right >> 8,
            right & 255,
            top >> 4,
            (top & 15) << 4 | bottom >> 8,
            bottom & 255,
        )
    )


def _spu(subpicture: Subpicture) -> bytes:
    rows = _rows()
    even = b"".join(_coded(row) for row in rows[0::2])
    odd = b"".join(_coded(row) for row in rows[1::2])
    width, height = BOX
    left, top = 260, subpicture.top
    commands = (
        b"\x01"  # start display
        + b"\x03\x32\x10"  # palette: the colors 0 to 3 are the entries 0 to 3 of the idx
        + b"\x04\xff\xf0"  # opacities: the color 0 is transparent, the other three opaque
        + b"\x05"
        + _area(left, left + width - 1, top, top + height - 1)
        + b"\x06"
        + struct.pack(">HH", 4, 4 + len(even))  # where the two fields start
        + b"\xff"
    )
    first = 4 + len(even) + len(odd)  # the first control sequence follows the two fields
    if subpicture.stop_after is None:  # its "next" is itself: it is the last, and there is no stop
        sequences = struct.pack(">HH", 0, first) + commands
    else:
        second = first + 4 + len(commands)
        sequences = (
            struct.pack(">HH", 0, second)
            + commands
            + struct.pack(">HH", subpicture.stop_after, second)
            + b"\x02\xff"  # stop display
        )
    return struct.pack(">HH", first + len(sequences), first) + even + odd + sequences
