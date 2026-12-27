"""No sound before the first picture of a clip (``bdmv/early_sound.py``): libbluray drops what
starts before it, and FFmpeg, in Kodi, then reads far ahead to know the packets that it renames.

The clips are made of source packets whose payload is a PES header, as ffmpeg writes them.
"""

from __future__ import annotations

import struct
from functools import partial
from pathlib import Path

import pytest

from bdstyler.bdmv import early_sound as module
from bdstyler.bdmv.ats import rewrite_ats
from bdstyler.bdmv.early_sound import MAX_EARLY, delay_sound, early_sound
from bdstyler.diagnostics.bdparse import pts_value

PACKET = 192
VIDEO, AUDIO, SECOND, PG = 0x1011, 0x1100, 0x1101, 0x1200
START = 133_508  # the first picture of the clips of bdmvkit, in ticks of 90 kHz


def stamp(prefix: int, value: int) -> bytes:
    return bytes(
        (
            prefix << 4 | ((value >> 30) & 7) << 1 | 1,
            (value >> 22) & 0xFF,
            ((value >> 15) & 0x7F) << 1 | 1,
            (value >> 7) & 0xFF,
            (value & 0x7F) << 1 | 1,
        )
    )


def pes(pts: int, dts: int | None = None) -> bytes:
    flags = 0x80 if dts is None else 0xC0
    fields = stamp(2, pts) if dts is None else stamp(3, pts) + stamp(1, dts)
    return b"\x00\x00\x01\xfd\x00\x00\x80" + bytes((flags, len(fields))) + fields


def packet(pid: int, payload: bytes, *, start: bool = True, adaptation: int = 0) -> bytes:
    control = 3 if adaptation else 1
    head = bytes([0x47, (0x40 if start else 0) | pid >> 8, pid & 0xFF, control << 4])
    if adaptation:
        head += bytes([adaptation - 1, 0]) + b"\xff" * (adaptation - 2)
    body = payload.ljust(188 - len(head), b"\xaa")
    assert len(head + body) == 188
    return struct.pack(">I", 0) + head + body


def clip(path: Path, *packets: bytes) -> Path:
    path.write_bytes(b"".join(packets))
    return path


def stamps(data: bytes, index: int) -> list[int]:
    """The PTS (and DTS) of the PES header of packet ``index`` of ``data``."""
    start = index * PACKET + 8
    if data[start - 1] & 0x20:
        start += 1 + data[start]
    count = 2 if data[start + 7] & 0x40 else 1
    return [pts_value(data[start + 9 + 5 * k : start + 14 + 5 * k]) for k in range(count)]


class TestWhatStartsEarly:
    def test_the_priming_of_an_ac3_encoder(self, tmp_path: Path) -> None:
        path = clip(
            tmp_path / "00001.m2ts",
            packet(AUDIO, pes(START - 480)),
            packet(VIDEO, pes(START, START - 3754), adaptation=8),
        )
        assert early_sound(path) == {AUDIO: 480}

    def test_each_sound_has_its_own_delay(self, tmp_path: Path) -> None:
        path = clip(
            tmp_path / "00001.m2ts",
            packet(VIDEO, pes(START)),
            packet(AUDIO, pes(START - 450)),
            packet(SECOND, pes(START - 30)),
            packet(AUDIO, pes(START - 900)),  # not the first of its stream
            packet(PG, pes(START - 480)),  # subtitles are timed to the pictures
        )
        assert early_sound(path) == {AUDIO: 450, SECOND: 30}

    def test_the_first_picture_shown_is_not_always_the_first_of_the_file(
        self, tmp_path: Path
    ) -> None:
        path = clip(
            tmp_path / "00001.m2ts",
            packet(VIDEO, pes(START + 3754)),
            packet(VIDEO, pes(START)),
            packet(AUDIO, pes(START - 480)),
        )
        assert early_sound(path) == {AUDIO: 480}

    # 3 600 ticks: the 40 ms by which the sound of a source may lead its pictures
    @pytest.mark.parametrize("ahead", [0, -480, MAX_EARLY + 1, 3_600])
    def test_a_sound_that_starts_with_or_after_the_picture_or_much_before_it_stays(
        self, tmp_path: Path, ahead: int
    ) -> None:
        path = clip(
            tmp_path / "00001.m2ts",
            packet(VIDEO, pes(START)),
            packet(AUDIO, pes(START - ahead)),
        )
        assert early_sound(path) == {}

    def test_a_clip_without_pictures_or_without_pes(self, tmp_path: Path) -> None:
        sound = clip(tmp_path / "sound.m2ts", packet(AUDIO, pes(START - 480)))
        assert early_sound(sound) == {}
        empty = clip(tmp_path / "other.m2ts", packet(VIDEO, b"not a PES", start=False))
        assert early_sound(empty) == {}

    def test_only_the_start_of_the_clip_is_read(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(module, "_START", 2 * PACKET)
        path = clip(
            tmp_path / "00001.m2ts",
            packet(VIDEO, pes(START)),
            packet(AUDIO, pes(START - 480)),
            packet(SECOND, pes(START - 480)),
        )
        assert early_sound(path) == {AUDIO: 480}


class TestTheDelay:
    def test_every_pes_of_the_delayed_streams_moves(self) -> None:
        data = bytearray(
            packet(AUDIO, pes(START - 480))
            + packet(VIDEO, pes(START, START - 3754))
            + packet(AUDIO, b"\x55" * 20, start=False)
            + packet(AUDIO, pes(START + 2400, START + 2400), adaptation=10)
        )
        before = bytes(data)
        delay_sound(data, {AUDIO: 480})
        assert stamps(data, 0) == [START]
        assert stamps(data, 1) == [START, START - 3754]
        assert data[2 * PACKET : 3 * PACKET] == before[2 * PACKET : 3 * PACKET]
        assert stamps(data, 3) == [START + 2880, START + 2880]
        assert len(data) == len(before)

    def test_the_prefix_of_each_stamp_stays(self) -> None:
        data = bytearray(packet(AUDIO, pes(START, START - 10)))
        delay_sound(data, {AUDIO: 5})
        start = 8
        assert (data[start + 9] >> 4, data[start + 14] >> 4) == (3, 1)

    def test_the_time_stamps_count_modulo_two_to_the_33(self) -> None:
        data = bytearray(packet(AUDIO, pes((1 << 33) - 100)))
        delay_sound(data, {AUDIO: 480})
        assert stamps(data, 0) == [380]


def with_pcr(pid: int, value: int) -> bytes:
    field = struct.pack(">Q", (value // 300) << 15 | 0x3F << 9 | value % 300)[2:]
    body = bytes([183, 0x10]) + field
    return (
        struct.pack(">I", 0) + bytes([0x47, pid >> 8, pid & 0xFF, 0x20]) + body.ljust(184, b"\xff")
    )


def test_the_pass_that_rewrites_the_arrival_times_delays_the_sound(tmp_path: Path) -> None:
    path = clip(
        tmp_path / "00001.m2ts",
        with_pcr(0x1001, 1_000_000),
        packet(VIDEO, pes(START)),
        packet(AUDIO, pes(START - 480)),
        with_pcr(0x1001, 2_000_000),
    )
    delays = early_sound(path)
    rewrite_ats(path, patch=partial(delay_sound, delays=delays))
    data = path.read_bytes()
    assert stamps(data, 2) == [START]
    assert int.from_bytes(data[:4], "big") == 1_000_000  # the arrival times are rewritten too
    assert early_sound(path) == {}  # running it again moves nothing
