"""The program tables of a clip (``bdmv/psi.py``): how the stream of a menu is declared as data in
its PMT, without which FFmpeg, in Kodi, takes a menu for a sound and waits for it, and how the
video is declared in it as on a disc.

The clips are made of bytes; the PMT that ffmpeg writes for a clip of a menu lists its video, its
sound if the menu has a music, and its IG stream with its type only.
"""

from __future__ import annotations

import struct
from pathlib import Path

import pytest

from bdstyler.bdmv import psi
from bdstyler.bdmv.psi import PsiError, declare_menu_streams, video_declaration, with_crc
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


#: The HDMV video registration descriptor (Blu-ray, table 9-10) of a 1080i 29.97 16:9 H.264
#: stream: what tsMuxeR writes for it.
DECLARATION = "050848444d56ff1b443f"


def clip_information(attributes: bytes = b"\x1b\x44\x30\x00\x00", pid: int = VIDEO) -> bytes:
    """A CLIPINF as far as its ProgramInfo, where the writer reads what the video is."""
    stream = struct.pack(">HB", pid, len(attributes)) + attributes
    program = struct.pack(">IHBB", 0, PMT_PID, 1, 0) + stream
    body = b"\x00\x01" + program  # a reserved byte, one program
    head = b"HDMV0200" + struct.pack(">IIIII", 0, 40, 0, 0, 0)
    return head.ljust(40, b"\x00") + struct.pack(">I", len(body)) + body


def over_packets(section: bytes) -> list[bytes]:
    """``section`` in the source packets of the PMT PID that carry it, as ffmpeg writes it."""
    data, found = b"\x00" + section, []
    for count, at in enumerate(range(0, len(data), 184)):
        flags = 0x40 if count == 0 else 0
        head = bytes([0x47, flags | PMT_PID >> 8, PMT_PID & 0xFF, 0x10 | count])
        found.append(struct.pack(">I", 7) + head + data[at : at + 184].ljust(184, b"\xff"))
    return found


def sections(data: bytes) -> list[dict[str, object]]:
    """The PMT sections of the source packets of ``data``, joined over their packets, and read."""
    found: list[bytes] = []
    for at in range(4, len(data), PACKET):
        if (data[at + 1] & 0x1F) << 8 | data[at + 2] != PMT_PID:
            continue
        start = at + 4 + (1 + data[at + 4] if data[at + 3] & 0x20 else 0)
        payload = data[start : at + 188]
        if data[at + 1] & 0x40:
            found.append(payload[1 + payload[0] :])
        else:
            found[-1] += payload
    return [bdparse.parse_pmt(each) for each in found]


def videos(data: bytes) -> list[str]:
    """The descriptors of the video in each PMT section of ``data``, each one with a good CRC."""
    found = sections(data)
    assert all(section["crc_ok"] for section in found)
    return [
        item["descriptors"]
        for section in found
        for item in section["streams"]  # type: ignore[attr-defined]
        if item["pid"] == "0x1011"
    ]


def declared(path: Path, clpi: bytes | None = None, *, cut: int | None = None) -> bytes | None:
    """The clip of ``path`` once the change of :func:`video_declaration` is made, in one pass, or
    in two parts cut at the packet ``cut``; ``None``: nothing to change.
    """
    change = video_declaration(path, clpi or clip_information())
    if change is None:
        return None
    data = path.read_bytes()
    parts = [bytearray(data)] if cut is None else [data[: cut * PACKET], data[cut * PACKET :]]
    buffers = [bytearray(part) for part in parts]
    for buffer in buffers:
        change(buffer)
    return b"".join(buffers)


def language(code: str) -> bytes:
    return b"\x0a\x04" + code.encode() + b"\x00"


class TestTheVideo:
    def test_every_pmt_says_what_the_clip_information_says_of_it(self, tmp_path: Path) -> None:
        path = clip(tmp_path / "00001.m2ts", packet(PMT_PID, TITLE), OTHER, packet(PMT_PID, TITLE))
        data = declared(path)
        assert data is not None and len(data) == path.stat().st_size
        assert videos(data) == [DECLARATION, DECLARATION]
        assert data[PACKET : 2 * PACKET] == OTHER  # the other packets as they were
        assert [item["pid"] for item in sections(data)[0]["streams"]] == ["0x1011", "0x1100"]

    @pytest.mark.parametrize(
        ("attributes", "descriptor"),
        [
            (b"\x1b\x61\x30", "050848444d56ff1b613f"),  # 1080p23.976
            (b"\x1b\x43\x30", "050848444d56ff1b433f"),  # 1080i25
            (b"\x1b\x51\x20", "050848444d56ff1b512f"),  # 720p23.976, 4:3
        ],
    )
    def test_its_format_rate_and_aspect_are_those_of_the_clip(
        self, tmp_path: Path, attributes: bytes, descriptor: str
    ) -> None:
        path = clip(tmp_path / "00001.m2ts", packet(PMT_PID, TITLE), OTHER)
        data = declared(path, clip_information(attributes))
        assert data is not None and videos(data) == [descriptor]

    @pytest.mark.parametrize("cut", [None, 1, 3], ids=["one pass", "cut inside", "cut between"])
    def test_a_table_over_two_packets_is_declared_too(
        self, tmp_path: Path, cut: int | None
    ) -> None:
        sounds = [
            entry(0x81, AUDIO + number, AC3 + language("fra")) for number in range(12)
        ]  # a movie with many tracks
        long = over_packets(pmt_section(entry(0x1B, VIDEO), *sounds))
        assert len(long) == 2
        path = clip(tmp_path / "00001.m2ts", *long, OTHER, *long, OTHER)
        data = declared(path, cut=cut)
        assert data is not None and videos(data) == [DECLARATION, DECLARATION]
        streams_of = sections(data)[0]["streams"]
        assert [item["descriptors"] for item in streams_of[1:]] == [  # type: ignore[index]
            (AC3 + language("fra")).hex()
        ] * 12

    def test_the_languages_leave_room_when_the_packets_have_none(self, tmp_path: Path) -> None:
        sounds = [entry(0x81, AUDIO + number, AC3 + language("fra")) for number in range(8)]
        full = pmt_section(entry(0x1B, VIDEO), *sounds, entry(0x90, 0x1200, language("eng")))
        assert 183 - 9 <= len(full) <= 183  # in one packet, without room for ten bytes more
        path = clip(tmp_path / "00001.m2ts", packet(PMT_PID, full), OTHER)
        data = declared(path)
        assert data is not None and videos(data) == [DECLARATION]
        streams_of = sections(data)[0]["streams"]
        assert [item["descriptors"] for item in streams_of[1:]] == [AC3.hex()] * 8 + [""]  # type: ignore[index]

    def test_a_clip_whose_table_has_no_room_is_left_as_it_is(self, tmp_path: Path) -> None:
        sounds = [entry(0x81, AUDIO + number, AC3) for number in range(13)]
        full = pmt_section(entry(0x1B, VIDEO), *sounds, entry(0x90, 0x1200))
        assert 183 - 9 <= len(full) <= 183
        assert declared(clip(tmp_path / "00001.m2ts", packet(PMT_PID, full), OTHER)) is None

    def test_a_table_that_says_it_already_is_left_as_it_is(self, tmp_path: Path) -> None:
        said = pmt_section(entry(0x1B, VIDEO, bytes.fromhex(DECLARATION)), entry(0x81, AUDIO, AC3))
        assert declared(clip(tmp_path / "00001.m2ts", packet(PMT_PID, said))) is None

    def test_a_table_that_changes_is_left_as_it_is_where_it_does(self, tmp_path: Path) -> None:
        path = clip(tmp_path / "00001.m2ts", packet(PMT_PID, TITLE), packet(PMT_PID, MENU))
        data = declared(path)
        assert data is not None and data[PACKET:] == packet(PMT_PID, MENU)

    @pytest.mark.parametrize(
        "clpi",
        [b"", b"MPLS0200", clip_information(pid=0x1100), clip_information(b"\x1b")],
        ids=["empty", "not a CLIPINF", "no video", "video cut short"],
    )
    def test_nothing_to_read_of_the_video_changes_nothing(
        self, tmp_path: Path, clpi: bytes
    ) -> None:
        path = clip(tmp_path / "00001.m2ts", packet(PMT_PID, TITLE))
        assert video_declaration(path, clpi) is None

    def test_a_clip_without_a_table_changes_nothing(self, tmp_path: Path) -> None:
        assert declared(clip(tmp_path / "00001.m2ts", OTHER, OTHER)) is None
