"""A reader of the compositions of a ``.sup``, for the flags of their objects.

``bdmvkit.pgs.decode`` keeps the position of each object and drops the byte that says whether it is
cropped or forced, and nothing of ``bdstyler.bdmv.pgs`` is imported here: the tests that check the
forced flag of the streams that BDStyler writes read them with this one, which knows the format
only from its description: a segment is ``PG``, a PTS and a DTS (4 bytes each), a type (1) and a
length (2); a composition (type 0x16) is 11 bytes (width, height, frame rate, number, state,
palette update, palette, count of objects) then 8 bytes for each object: its identifier (2), its
window (1), its flags (1: 0x80 cropped, 0x40 forced), its x and y (2 each).
"""

from __future__ import annotations

import struct
from dataclasses import dataclass

__all__ = ["CROPPED", "FORCED", "Composition", "CompositionObject", "compositions"]

#: The flags of a composition object.
CROPPED, FORCED = 0x80, 0x40
_PCS = 0x16
_HEAD = struct.Struct(">2sIIBH")
_OBJECTS_AT = 10  # the count of objects, in the payload of a composition
_OBJECT = struct.Struct(">HBBHH")


@dataclass(frozen=True)
class CompositionObject:
    identifier: int
    window: int
    flags: int
    x: int
    y: int


@dataclass(frozen=True)
class Composition:
    pts: int
    dts: int
    state: int
    number: int
    objects: tuple[CompositionObject, ...]


def compositions(data: bytes) -> list[Composition]:
    """Every composition of the ``.sup`` ``data``, in the order of the stream."""
    found: list[Composition] = []
    position = 0
    while position < len(data):
        magic, pts, dts, kind, length = _HEAD.unpack_from(data, position)
        assert magic == b"PG", position
        position += _HEAD.size
        payload = data[position : position + length]
        assert len(payload) == length, "a segment is cut"
        position += length
        if kind != _PCS:
            continue
        count = payload[_OBJECTS_AT]
        assert len(payload) == _OBJECTS_AT + 1 + 8 * count, "a composition of the wrong length"
        found.append(
            Composition(
                pts=pts,
                dts=dts,
                state=payload[7],
                number=int.from_bytes(payload[5:7], "big"),
                objects=tuple(
                    CompositionObject(*_OBJECT.unpack_from(payload, _OBJECTS_AT + 1 + 8 * k))
                    for k in range(count)
                ),
            )
        )
    return found
