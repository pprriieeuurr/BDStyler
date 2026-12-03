"""Judges of PES packets (unbounded, timestamps): synthetic clips made packet by packet."""

from __future__ import annotations

from pathlib import Path

import pytest

from bdstyler.bdmv.pes_check import (
    PesCheckError,
    PesStamp,
    UnboundedPes,
    pes_stamps,
    unbounded_pes,
)

PG_PID, AUDIO_PID, VIDEO_PID = 0x1200, 0x1100, 0x1011


def source_packet(pid: int, payload: bytes, *, start: bool = False) -> bytes:
    """192-byte source packet: zero ATS, transport header, stuffing if needed."""
    assert len(payload) <= 184
    flags = (0x40 if start else 0) | pid >> 8
    if len(payload) == 184:
        head = bytes([0x47, flags, pid & 0xFF, 0x10])
    else:  # adaptation field: length, flags, then 0xFF stuffing
        stuffing = 183 - len(payload)
        adaptation = bytes([stuffing]) + (b"\x00" + b"\xff" * (stuffing - 1) if stuffing else b"")
        head = bytes([0x47, flags, pid & 0xFF, 0x30]) + adaptation
    return b"\x00" * 4 + head + payload


def pes(pid: int, stream_id: int, body: bytes, *, declared: int | None = None) -> bytes:
    """A PES packet (PTS only) split into source packets; ``declared``: announced length."""
    header = b"\x80\x80\x05" + b"\x21\x00\x01\x00\x01"  # flags, PTS present, PTS
    length = len(header) + len(body) if declared is None else declared
    data = b"\x00\x00\x01" + bytes([stream_id]) + length.to_bytes(2, "big") + header + body
    pieces = [data[k : k + 184] for k in range(0, len(data), 184)]
    return b"".join(source_packet(pid, piece, start=k == 0) for k, piece in enumerate(pieces))


def clip(tmp_path: Path, *parts: bytes) -> Path:
    path = tmp_path / "00001.m2ts"
    path.write_bytes(b"".join(parts))
    return path


PAT = source_packet(0x0000, b"\x00\x00\xb0\x0d" + b"\x00" * 180, start=True)


def test_a_clean_clip_has_none(tmp_path: Path) -> None:
    path = clip(
        tmp_path,
        PAT,
        pes(VIDEO_PID, 0xE0, b"v" * 500, declared=0),  # video: length 0 allowed
        pes(AUDIO_PID, 0xBD, b"a" * 700),
        pes(PG_PID, 0xBD, b"p" * 400),
    )
    assert unbounded_pes(path) == []


def test_an_unbounded_subtitle_packet_is_reported_with_its_real_size(tmp_path: Path) -> None:
    path = clip(
        tmp_path,
        PAT,
        pes(PG_PID, 0xBD, b"p" * 1000, declared=0),  # source packets 1 to 6
        pes(AUDIO_PID, 0xBD, b"a" * 300),
        pes(PG_PID, 0xBD, b"q" * 50),  # the next one, bounded, closes the previous one
    )
    assert unbounded_pes(path) == [UnboundedPes(PG_PID, 1, 0xBD, 8 + 1000)]


def test_one_running_to_the_end_of_the_file_is_reported_too(tmp_path: Path) -> None:
    path = clip(tmp_path, pes(PG_PID, 0xBD, b"p" * 300), pes(PG_PID, 0xBD, b"r" * 400, declared=0))
    assert unbounded_pes(path) == [UnboundedPes(PG_PID, 2, 0xBD, 8 + 400)]


def test_reports_come_in_file_order(tmp_path: Path) -> None:
    path = clip(
        tmp_path,
        pes(PG_PID + 1, 0xBD, b"e" * 200, declared=0),
        pes(PG_PID, 0xBD, b"f" * 200, declared=0),
        pes(PG_PID + 1, 0xBD, b"e" * 10),
    )
    assert [(item.pid, item.packet) for item in unbounded_pes(path)] == [
        (PG_PID + 1, 0),
        (PG_PID, 2),
    ]


@pytest.mark.parametrize(
    ("data", "message"),
    [(b"\x00" * 191, "multiple de 192"), (b"\x00" * 192, "non synchronisé")],
)
def test_what_is_not_a_bdav_stream_is_refused(tmp_path: Path, data: bytes, message: str) -> None:
    with pytest.raises(PesCheckError, match=message):
        unbounded_pes(clip(tmp_path, data))


def timestamp(prefix: int, value: int) -> bytes:
    """PTS or DTS on 5 bytes: 4-bit prefix, 33 bits between marker bits."""
    return bytes(
        [
            prefix << 4 | (value >> 29 & 0x0E) | 1,
            value >> 22 & 0xFF,
            (value >> 14 & 0xFE) | 1,
            value >> 7 & 0xFF,
            (value << 1 & 0xFE) | 1,
        ]
    )


def stamped(pid: int, body: bytes, pts: int, dts: int | None = None) -> bytes:
    """A "private stream 1" PES packet with PTS, and DTS if given."""
    if dts is None:
        header = b"\x80\x80\x05" + timestamp(2, pts)
    else:
        header = b"\x80\xc0\x0a" + timestamp(3, pts) + timestamp(1, dts)
    data = b"\x00\x00\x01\xbd" + (len(header) + len(body)).to_bytes(2, "big") + header + body
    pieces = [data[k : k + 184] for k in range(0, len(data), 184)]
    return b"".join(source_packet(pid, piece, start=k == 0) for k, piece in enumerate(pieces))


def test_timestamps_are_read_with_the_first_byte_carried(tmp_path: Path) -> None:
    top = 2**33 - 1  # the largest timestamp: no bit lost
    path = clip(
        tmp_path,
        PAT,
        stamped(PG_PID, b"\x16" + b"c" * 400, pts=126_000, dts=119_273),  # packets 1 to 3
        stamped(AUDIO_PID, b"\x0b\x77" + b"a" * 100, pts=130_000),  # other stream: ignored
        stamped(PG_PID, b"\x80", pts=top, dts=top - 90),
        stamped(PG_PID, b"\x14" + b"p" * 50, pts=119_275),
    )
    assert pes_stamps(path, PG_PID) == [
        PesStamp(1, 126_000, 119_273, 0x16),
        PesStamp(5, top, top - 90, 0x80),
        PesStamp(6, 119_275, None, 0x14),
    ]
