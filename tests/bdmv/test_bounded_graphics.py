"""Large pictures of menus cut to fit packets of announced length (``bdmv/bounded_graphics.py``)."""

from __future__ import annotations

import random
import struct
from typing import Any

import pytest

from bdstyler.bdmv.bounded_graphics import MAX_SEGMENT, bounded_graphics

igs: Any = pytest.importorskip("bdmvkit.igs")
pgs: Any = pytest.importorskip("bdmvkit.pgs")

#: An index picture of noise, whose run-length coding is longer than two segments.
WIDTH, HEIGHT = 640, 360
PICTURE = random.Random(1).randbytes(WIDTH * HEIGHT)


def segments(data: bytes) -> list[bytes]:
    """The payloads of the "PG" segments of an IG stream in ``.sup`` layout."""
    found = []
    at = 0
    while at < len(data):
        assert data[at : at + 2] == b"PG"
        length = struct.unpack(">H", data[at + 11 : at + 13])[0]
        found.append(data[at + 13 : at + 13 + length])
        at += 13 + length
    return found


def object_data(payloads: list[bytes]) -> bytes:
    """The data of the object that the ODS payloads hold, their flags checked."""
    assert [p[3] for p in payloads] == [0x80, *[0x00] * (len(payloads) - 2), 0x40]
    return b"".join(p[4:] for p in payloads)


def test_the_library_alone_writes_segments_too_long_for_a_packet() -> None:
    # if this fails, the library cuts them itself now, and bounded_graphics can go
    assert max(map(len, segments(igs._objects(0, WIDTH, HEIGHT, PICTURE)))) > MAX_SEGMENT


def test_every_segment_fits_a_packet_and_the_object_is_the_same() -> None:
    alone = segments(igs._objects(0, WIDTH, HEIGHT, PICTURE))
    with bounded_graphics():
        bounded = segments(igs._objects(0, WIDTH, HEIGHT, PICTURE))
    # 3 header bytes of the PES, 10 of time stamps, the type and length of the segment
    assert all(3 + 10 + 3 + len(payload) <= 0xFFFF for payload in bounded)
    assert object_data(bounded) == object_data(alone)


def test_the_library_is_left_as_it_was() -> None:
    longest = pgs.MAX_SEGMENT
    with pytest.raises(RuntimeError, match="stop"), bounded_graphics():
        assert pgs.MAX_SEGMENT == MAX_SEGMENT
        raise RuntimeError("stop")
    assert longest == pgs.MAX_SEGMENT
