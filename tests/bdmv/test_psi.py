"""The program tables of a clip: how the stream of a menu is declared as data in its PMT
(``bdmv/psi.py``), without which FFmpeg, in Kodi, takes a menu for a sound and waits for it.

The clips are made of bytes; the PMT that ffmpeg writes for a clip of a menu lists its video, its
sound if the menu has a music, and its IG stream with its type only.
"""

from __future__ import annotations

import struct
from pathlib import Path

import pytest

from bdstyler.bdmv import psi
from bdstyler.bdmv.psi import PsiError, declare_menu_streams, with_crc
from bdstyler.diagnostics import bdparse

PACKET = 192
PMT_PID, VIDEO, AUDIO, IG = 0x0100, 0x1011, 0x1100, 0x1400
DECLARED = "05044b4c5641"  # the registration descriptor "KLVA"
AC3 = b"\x05\x04AC-3"


def entry(stream_type: int, pid: int, descriptors: bytes = b"") -> bytes:
    return struct.pack(">BHH", stream_type, 0xE000 | pid, 0xF000 | len(descriptors)) + descriptors


def pmt_section(*entries: bytes) -> bytes:
    program = b"\x05\x04HDMV\x88\x04\x0f\xff\xfc\xfc"
    inner = b"\x00\x01\xc1\x00\x00" + struct.pack(">HH", 0xE000 | VIDEO, 0xF000 | len(program))
    inner += program + b"".join(entries)
    return with_crc(b"\x02\xb0" + bytes([len(inner) + 4]) + inner)


def packet(pid: int, payload: bytes, *, adaptation: int = 0, arrival: int = 7) -> bytes:
    """A source packet: its arrival time, then a transport packet where a section starts.

    ``adaptation``: the bytes of an adaptation field that comes before the payload.
    """
    control = 3 if adaptation else 1
    head = bytes([0x47, 0x40 | pid >> 8, pid & 0xFF, control << 4])
    if adaptation:
        head += bytes([adaptation - 1, 0]) + b"\xff" * (adaptation - 2)
    body = (b"\x00" + payload).ljust(188 - len(head), b"\xff")
    assert len(head + body) == 188
    return struct.pack(">I", arrival) + head + body


def clip(path: Path, *packets: bytes) -> Path:
    path.write_bytes(b"".join(packets))
    return path


def streams(data: bytes, index: int) -> list[tuple[str, str, str]]:
    """The streams that the PMT of the packet ``index`` of ``data`` lists."""
    payload = data[index * PACKET + 4 : (index + 1) * PACKET]
    start = 4 + (1 + payload[4] if payload[3] & 0x20 else 0)
    found = bdparse.parse_pmt(payload[start + 1 + payload[start] :])
    assert found["crc_ok"]
    return [(item["type"], item["pid"], item["descriptors"]) for item in found["streams"]]


MENU = pmt_section(entry(0x1B, VIDEO), entry(0x91, IG))
MUSIC = pmt_section(entry(0x1B, VIDEO), entry(0x91, IG), entry(0x81, AUDIO, AC3))
TITLE = pmt_section(entry(0x1B, VIDEO), entry(0x81, AUDIO, AC3))
OTHER = packet(VIDEO, b"picture" * 20)


class TestAMenu:
    def test_its_stream_is_declared_as_data_in_every_pmt(self, tmp_path: Path) -> None:
        path = clip(tmp_path / "00001.m2ts", packet(PMT_PID, MENU), OTHER, packet(PMT_PID, MENU))
        assert declare_menu_streams(path) == 2
        data = path.read_bytes()
        for index in (0, 2):
            assert streams(data, index) == [
                ("0x1B", "0x1011", ""),
                ("0x91", "0x1400", DECLARED),
            ]

    def test_nothing_but_the_pmt_changes(self, tmp_path: Path) -> None:
        original = packet(PMT_PID, MENU, arrival=1234) + OTHER + packet(PMT_PID, MENU)
        path = clip(tmp_path / "00001.m2ts", original)
        declare_menu_streams(path)
        data = path.read_bytes()
        assert len(data) == len(original)
        assert data[PACKET : 2 * PACKET] == OTHER
        for index in (0, 2):  # the arrival times and the transport headers stay
            assert data[index * PACKET : index * PACKET + 8] == original[index * PACKET :][:8]

    def test_the_sound_of_a_music_keeps_its_descriptor(self, tmp_path: Path) -> None:
        path = clip(tmp_path / "00001.m2ts", packet(PMT_PID, MUSIC))
        assert declare_menu_streams(path) == 1
        assert streams(path.read_bytes(), 0) == [
            ("0x1B", "0x1011", ""),
            ("0x91", "0x1400", DECLARED),
            ("0x81", "0x1100", AC3.hex()),
        ]

    def test_an_adaptation_field_is_stepped_over(self, tmp_path: Path) -> None:
        path = clip(tmp_path / "00001.m2ts", packet(PMT_PID, MENU, adaptation=30))
        assert declare_menu_streams(path) == 1
        assert streams(path.read_bytes(), 0)[1] == ("0x91", "0x1400", DECLARED)

    def test_running_it_again_changes_nothing(self, tmp_path: Path) -> None:
        path = clip(tmp_path / "00001.m2ts", packet(PMT_PID, MENU), OTHER)
        declare_menu_streams(path)
        declared = path.read_bytes()
        assert declare_menu_streams(path) == 0
        assert path.read_bytes() == declared

    def test_every_chunk_of_a_long_clip_is_reached(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(psi, "_CHUNK", 2 * PACKET)
        packets = [packet(PMT_PID, MENU), OTHER, OTHER, OTHER, packet(PMT_PID, MENU), OTHER]
        path = clip(tmp_path / "00001.m2ts", *packets)
        assert declare_menu_streams(path) == 2
        data = path.read_bytes()
        assert len(data) == 6 * PACKET
        assert streams(data, 4)[1] == ("0x91", "0x1400", DECLARED)
        assert data[5 * PACKET :] == OTHER


class TestAClipWithoutAMenu:
    def test_a_movie_is_left_as_it_is(self, tmp_path: Path) -> None:
        original = packet(PMT_PID, TITLE) + OTHER + packet(PMT_PID, TITLE)
        path = clip(tmp_path / "00001.m2ts", original)
        assert declare_menu_streams(path) == 0
        assert path.read_bytes() == original

    def test_it_is_not_read_past_its_first_pmt(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        reads: list[int] = []
        monkeypatch.setattr(psi, "_CHUNK", PACKET)
        real = Path.open

        def opened(self: Path, *args: str, **kwargs: str) -> object:
            stream = real(self, *args, **kwargs)
            read = stream.read
            stream.read = lambda size: (reads.append(size), read(size))[1]
            return stream

        monkeypatch.setattr(Path, "open", opened)
        path = clip(tmp_path / "00001.m2ts", packet(PMT_PID, TITLE), *[OTHER] * 50)
        assert declare_menu_streams(path) == 0
        assert len(reads) == 1

    def test_a_movie_whose_pmt_runs_over_its_packet_is_left_as_it_is(self, tmp_path: Path) -> None:
        # many sounds and subtitles: the section goes on in the next packet of its PID
        section = pmt_section(entry(0x1B, VIDEO), *[entry(0x81, AUDIO + n, AC3) for n in range(16)])
        assert len(section) > 183
        first = packet(PMT_PID, section[:183])
        path = clip(tmp_path / "00001.m2ts", first, OTHER)
        original = path.read_bytes()
        assert declare_menu_streams(path) == 0
        assert path.read_bytes() == original

    def test_a_clip_without_tables_is_no_menu(self, tmp_path: Path) -> None:
        path = clip(tmp_path / "00001.m2ts", OTHER, OTHER)
        assert declare_menu_streams(path) == 0


class TestAPmtThatCannotSayIt:
    def test_a_section_that_does_not_fit_in_its_packet(self, tmp_path: Path) -> None:
        # the descriptors leave no room for six bytes more
        filler = b"\x80\x8c" + b"\x00" * 140
        section = pmt_section(entry(0x1B, VIDEO, filler), entry(0x91, IG))
        assert len(section) > 188 - 5 - 6
        path = clip(tmp_path / "00001.m2ts", packet(PMT_PID, section))
        with pytest.raises(PsiError, match=r"00001\.m2ts : la table des programmes"):
            declare_menu_streams(path)

    def test_a_section_too_short_to_be_a_pmt(self, tmp_path: Path) -> None:
        path = clip(tmp_path / "00001.m2ts", packet(PMT_PID, b"\x02\xb0\x05\x00\x01\xc1\x00\x00"))
        with pytest.raises(PsiError, match="PMT"):
            declare_menu_streams(path)
