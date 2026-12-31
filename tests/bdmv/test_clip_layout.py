"""The clips of the movies laid out as the clips of a disc (``bdmv/clip_layout.py``, issue #41),
on clips made packet by packet as ffmpeg multiplexes them: no ffmpeg is run here (the pipeline
tests check real ones).
"""

from __future__ import annotations

import contextlib
import dataclasses
import importlib
import itertools
import sys
from collections import defaultdict
from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from bdstyler.bdmv import bdmvkit_writer, clip_layout
from bdstyler.bdmv.ats import PACKET_SIZE
from bdstyler.bdmv.backend import WriteOptions
from bdstyler.bdmv.bdmvkit_writer import BdmvkitWriter
from bdstyler.bdmv.psi import sit_section, with_crc
from bdstyler.models import VideoFormat
from bdstyler.tasks import OperationCancelled, TaskContext

from .conftest import pcr_bytes
from .writer_support import FakeDisc, Prepared

#: The one of the writer, which ``fake_kit`` replaces.
LAY_OUT_CLIP = bdmvkit_writer._lay_out_clip

#: ``bdmv/bounded_graphics.py`` imports it while a disc is written, and the simulated kit of the
#: writer's tests has none: imported here, the real one is there whatever tests ran before.
with contextlib.suppress(ImportError):  # bdmvkit is optional
    importlib.import_module("bdmvkit.pgs")

#: 1080i at 29.97: the codes of its CLIPINF.
VIDEO = (4, 4)
#: An AC-3 frame at 48 kHz: frame size code 28 (384 kbit/s), bsid 8, stereo.
AC3_FRAME = b"\x0b\x77\x00\x00\x1c\x40\x40" + bytes(1529)
#: A block of LPCM, 48 kHz 16-bit stereo, with its header.
LPCM = b"\x03\xc0\x31\x40" + bytes(960)
DTS = b"\x7f\xfe\x80\x01" + bytes(1004)
#: The SIT that tsMuxeR writes for 48 Mbit/s, byte for byte.
SIT_48 = bytes.fromhex("7ff019ffffc10000f00a6308c1d4c0ffffffffff000180000300386d")

Packets = list[bytes]


def source(
    pid: int,
    payload: bytes,
    *,
    start: bool = False,
    counter: int = 0,
    flags: int | None = None,
    fields: bytes = b"",
) -> bytes:
    """A source packet (4 bytes of arrival time, 188 of transport stream) of ``pid``. ``flags``:
    the flags of its adaptation field, followed by ``fields``; stuffing fills the packet.
    """
    head = bytes(4) + bytes([0x47, (0x40 if start else 0) | pid >> 8, pid & 0xFF])
    room = 184 - len(payload)
    if flags is None and room == 0:
        return head + bytes([0x10 | counter]) + payload
    if flags is None and room == 1:  # an adaptation field of no length
        return head + bytes([0x30 | counter, 0]) + payload
    field = (bytes([flags or 0]) + fields).ljust(room - 1, b"\xff")
    made = head + bytes([(0x30 if payload else 0x20) | counter, room - 1]) + field + payload
    assert len(made) == PACKET_SIZE
    return made


def pes(stream_id: int, data: bytes, pts: int) -> bytes:
    """A PES packet of no declared length, with a PTS, as ffmpeg writes the video."""
    stamp = bytes(
        [
            0x21 | (pts >> 29 & 0x0E),
            pts >> 22 & 0xFF,
            0x01 | (pts >> 14 & 0xFE),
            pts >> 7 & 0xFF,
            0x01 | (pts << 1 & 0xFE),
        ]
    )
    return b"\x00\x00\x01" + bytes([stream_id]) + b"\x00\x00\x80\x80\x05" + stamp + data


class Muxer:
    """Packets made as ffmpeg makes them, the counters of each PID kept."""

    def __init__(self) -> None:
        self.counters: dict[int, int] = defaultdict(int)
        self.packets: Packets = []

    def add(self, pid: int, payload: bytes, **kwargs: Any) -> None:
        self.packets.append(source(pid, payload, counter=self.counters[pid], **kwargs))
        if payload:
            self.counters[pid] = (self.counters[pid] + 1) & 15

    def table(self, pid: int, section: bytes) -> None:
        payload = b"\x00" + section
        for at in range(0, len(payload), 184):
            self.add(pid, payload[at : at + 184].ljust(184, b"\xff"), start=at == 0)

    def unit(self, pid: int, data: bytes, *, pcr: int | None = None, rai: bool = False) -> None:
        start = True
        while data:
            flags, fields = None, b""
            if start and (pcr is not None or rai):
                flags = (0x40 if rai else 0) | (0x10 if pcr is not None else 0)
                fields = b"" if pcr is None else pcr_bytes(pcr)
            room = 184 if flags is None else 182 - len(fields)
            self.add(pid, data[:room], start=start, flags=flags, fields=fields)
            data, start = data[room:], False


#: Stream type, PID and descriptors (as ffmpeg writes them) of each stream of the clip.
STREAMS = (
    (0x1B, 0x1011, b""),
    (0x81, 0x1100, b"\x05\x04AC-3\x0a\x04fre\x00"),
    (0x80, 0x1101, b""),
    (0x82, 0x1102, b""),
    (0x90, 0x1200, b"\x0a\x04fre\x00"),
)


def pmt(streams: tuple[tuple[int, int, bytes], ...] = STREAMS, pcr_pid: int = 0x1011) -> bytes:
    info = b"\x05\x04HDMV\x88\x04\x0f\xff\xfc\xfc"
    entries = b"".join(
        bytes([kind])
        + (0xE000 | pid).to_bytes(2, "big")
        + (0xF000 | len(descriptors)).to_bytes(2, "big")
        + descriptors
        for kind, pid, descriptors in streams
    )
    body = (
        b"\x00\x01\xc1\x00\x00"
        + (0xE000 | pcr_pid).to_bytes(2, "big")
        + (0xF000 | len(info)).to_bytes(2, "big")
        + info
        + entries
    )
    return with_crc(b"\x02" + (0xB000 | len(body) + 4).to_bytes(2, "big") + body)


PAT = with_crc(b"\x00\xb0\x0d\x00\x01\xc1\x00\x00\x00\x01\xe1\x00")
SDT = with_crc(b"\x42\xf0\x0c\x00\x01\xc1\x00\x00\xff\x01\xff")
#: One that spans two packets, as ffmpeg writes it for a long title.
LONG_SDT = with_crc(b"\x42\xf0\xfa" + bytes(246))


def clock(n: int) -> int:
    """The PCR of picture ``n``."""
    return (54_000_000 + 3003 * n - 45_000) * 300


def muxed(
    streams: tuple[tuple[int, int, bytes], ...] = STREAMS,
    *,
    pictures: int = 8,
    long_picture: int = 2,
    long_size: int = 70_000,
    late: int = 0,
    sdt: bytes = SDT,
) -> bytes:
    """A clip as ffmpeg multiplexes it: SDT, PAT, PMT, then each picture with its PCR, one frame
    of each sound and one subtitle of each of theirs, and the tables again. ``long_picture`` is
    ``long_size`` bytes of picture data; the sound of PID 0x1100 starts at picture ``late``.
    """
    muxer = Muxer()
    table = pmt(streams)
    for n in range(pictures):
        if n % 4 == 0:
            muxer.table(0x0011, sdt)
            muxer.table(0x0000, PAT)
            muxer.table(0x0100, table)
        pts = 54_000_000 + 3003 * n
        size = long_size if n == long_picture else 900 + 61 * n  # ends with stuffing, or not
        picture = b"\x00\x00\x00\x01\x09\x10" + bytes([n + 1]) * size
        muxer.unit(0x1011, pes(0xE0, picture, pts), pcr=clock(n), rai=n % 3 == 0)
        for kind, pid, _ in streams:
            if kind == 0x81 and (pid != 0x1100 or n >= late):
                muxer.unit(pid, pes(0xFD, AC3_FRAME, pts), rai=True)
            elif kind == 0x80:
                muxer.unit(pid, pes(0xBD, LPCM, pts), rai=True)
            elif kind == 0x82:
                muxer.unit(pid, pes(0xBD, DTS, pts), rai=True)
            elif kind == 0x90 and n == 3:
                muxer.unit(pid, pes(0xBD, b"\x16\x00\x13" + bytes(19), pts), rai=True)
    null = bytes(4) + b"\x47\x1f\xff\x10" + b"\xff" * 184
    muxer.packets += [null] * (-len(muxer.packets) % 32)
    return b"".join(muxer.packets)


@pytest.fixture
def clip(tmp_path: Path) -> Path:
    path = tmp_path / "title01.m2ts"
    path.write_bytes(muxed())
    return path


def lay_out(path: Path, **kwargs: Any) -> bytes:
    clip_layout.lay_out(path, video=VIDEO, peak_bps=48_000_000, **kwargs)
    return path.read_bytes()


# --------------------------------------------------------------------------- #
# What a clip holds
# --------------------------------------------------------------------------- #
def packets(data: bytes) -> Iterator[tuple[int, bool, bytes, bytes]]:
    """(PID, payload unit start, adaptation field with its length byte, payload) of each packet."""
    assert len(data) % PACKET_SIZE == 0
    for at in range(0, len(data), PACKET_SIZE):
        one = data[at + 4 : at + PACKET_SIZE]
        assert one[0] == 0x47
        pid = (one[1] & 0x1F) << 8 | one[2]
        adaptation = one[4 : 5 + one[4]] if one[3] & 0x20 else b""
        payload = one[4 + len(adaptation) :] if one[3] & 0x10 else b""
        yield pid, bool(one[1] & 0x40), adaptation, payload


def sections(data: bytes, pid: int) -> list[bytes]:
    """Every section of ``pid``, whole, its CRC included."""
    found: list[bytearray] = []
    for own, start, _, payload in packets(data):
        if own == pid:
            if start:
                found.append(bytearray(payload[1 + payload[0] :]))
            else:
                found[-1] += payload
    return [bytes(s[: 3 + ((s[1] & 0x0F) << 8 | s[2])]) for s in found]


def units(data: bytes, pid: int) -> list[bytes]:
    """The PES packets of ``pid``."""
    found: list[bytearray] = []
    for own, start, _, payload in packets(data):
        if own == pid and payload:
            if start:
                found.append(bytearray())
            found[-1] += payload
    return [bytes(unit) for unit in found]


def content(unit: bytes) -> bytes:
    """A PES packet without its header."""
    return unit[9 + unit[8] :]


def streams_of(section: bytes) -> dict[int, tuple[int, bytes]]:
    """PID → (stream type, descriptors) of a PMT section."""
    found = {}
    at = 12 + ((section[10] & 0x0F) << 8 | section[11])
    while at < len(section) - 4:
        size = (section[at + 3] & 0x0F) << 8 | section[at + 4]
        pid = (section[at + 1] & 0x1F) << 8 | section[at + 2]
        found[pid] = (section[at], section[at + 5 : at + 5 + size])
        at += 5 + size
    return found


# --------------------------------------------------------------------------- #
# The layout
# --------------------------------------------------------------------------- #
class TestTheTables:
    def test_the_program_map_names_the_clock_and_says_what_the_streams_are(
        self, clip: Path
    ) -> None:
        data = lay_out(clip)
        made = sections(data, 0x0100)
        assert len(made) == 2 and made[0] == made[1]
        table = made[0]
        assert with_crc(table[:-4]) == table and 3 + table[2] == len(table)
        assert (table[8] & 0x1F) << 8 | table[9] == 0x1001
        found = streams_of(table)
        assert found[0x1011] == (0x1B, b"\x05\x08HDMV\xff\x1b\x44\x3f")
        # the languages of the source are gone: the CLIPINF and the playlists say them
        assert found[0x1100] == (0x81, b"\x05\x04AC-3\x81\x04\x08\x38\x04\x00")
        assert found[0x1101] == (0x80, b"\x05\x08HDMV\xff\x80\x31\x7f")
        assert found[0x1102] == (0x82, b"")  # DTS and PGS have no descriptor
        assert found[0x1200] == (0x90, b"")

    def test_the_association_table_names_the_sit_which_takes_the_place_of_the_sdt(
        self, clip: Path
    ) -> None:
        data = lay_out(clip)
        (first, _) = sections(data, 0x0000)
        assert with_crc(first[:-4]) == first
        assert first[3:5] == b"\x00\x00"  # the transport stream of tsMuxeR's clips
        assert first[8:-4] == b"\x00\x00\xe0\x1f\x00\x01\xe1\x00"  # programs 0 (SIT) and 1
        assert sections(data, 0x001F) == [SIT_48, SIT_48]
        pids = [pid for pid, *_ in packets(data)]
        assert 0x0011 not in pids
        assert pids[:4] == [0x0000, 0x0100, 0x001F, 0x1001]  # tsMuxeR starts so

    def test_a_service_table_over_two_packets_goes_as_one_does(self, tmp_path: Path) -> None:
        """ffmpeg names the service after the title of the source, which can be long."""
        short, long = tmp_path / "short.m2ts", tmp_path / "long.m2ts"
        short.write_bytes(muxed())
        long.write_bytes(muxed(sdt=LONG_SDT))
        assert len([1 for pid, *_ in packets(long.read_bytes()) if pid == 0x0011]) == 2 * 2
        assert lay_out(long) == lay_out(short)

    def test_the_sit_says_the_peak_rate_of_the_disc(self) -> None:
        assert sit_section(120_000) == SIT_48
        assert sit_section(45_000)[10:15] == b"\x63\x08\xc0\xaf\xc8"  # an AVCHD disc


class TestTheClock:
    def test_each_clock_reference_has_a_packet_of_its_own(self, clip: Path) -> None:
        before = clip.read_bytes()
        data = lay_out(clip)
        clocks = []
        previous: tuple[int, bytes] = (0, b"")
        for pid, start, adaptation, payload in packets(data):
            if pid == 0x1001:  # an adaptation field alone, the counter still
                assert not payload and adaptation[0] == 183 and adaptation[1] == 0x10
                assert adaptation[8:] == b"\xff" * 176
                clocks.append(adaptation[2:8])
            if pid == 0x1011:
                assert not adaptation[1:2] or not adaptation[1] & 0x10
                if start:  # its clock comes just before
                    assert previous == (0x1001, clocks[-1])
            previous = (pid, adaptation[2:8])
        assert clocks == [pcr_bytes(clock(n)) for n in range(8)]
        # the random access indicator stays on the video, and the fields keep their lengths
        assert [a[:2] for p, s, a, _ in packets(data) if p == 0x1011 and s] == [
            bytes([7, 0x40 if n % 3 == 0 else 0x00]) for n in range(8)
        ]
        assert len([1 for p, *_ in packets(before) if p == 0x1011]) == len(
            [1 for p, *_ in packets(data) if p == 0x1011]
        )


class TestThePesPackets:
    def test_nothing_of_the_pictures_and_sounds_changes(self, clip: Path) -> None:
        before = clip.read_bytes()
        data = lay_out(clip)
        for pid in (0x1011, 0x1100, 0x1101, 0x1102, 0x1200):
            assert [content(u) for u in units(data, pid)] == [
                content(u) for u in units(before, pid)
            ]

    def test_each_video_packet_says_its_length_when_its_field_can(self, clip: Path) -> None:
        for n, unit in enumerate(units(lay_out(clip), 0x1011)):
            length = int.from_bytes(unit[4:6], "big")
            assert length == (0 if n == 2 else len(unit) - 6), n

    def test_each_packet_of_picture_and_sound_starts_on_one(self, clip: Path) -> None:
        data = lay_out(clip)
        for pid in (0x1011, 0x1100, 0x1101, 0x1102):
            assert all(unit[6] & 0x04 for unit in units(data, pid)), hex(pid)

    def test_the_sounds_and_subtitles_have_no_random_access_indicator(self, clip: Path) -> None:
        sounds = {0x1100, 0x1101, 0x1102, 0x1200}

        def marked(data: bytes) -> set[int]:
            return {
                pid
                for pid, _, a, _ in packets(data)
                if pid in sounds and len(a) > 1 and a[1] & 0x40
            }

        assert marked(clip.read_bytes()) == sounds  # ffmpeg sets it
        assert marked(lay_out(clip)) == set()  # tsMuxeR does not

    @pytest.mark.parametrize(("size", "length"), [(65_521, 65_535), (65_522, 0)])
    def test_the_length_field_holds_up_to_65535_bytes(
        self, tmp_path: Path, size: int, length: int
    ) -> None:
        path = tmp_path / "edge.m2ts"
        path.write_bytes(muxed(pictures=4, long_size=size))
        unit = units(lay_out(path), 0x1011)[2]
        assert int.from_bytes(unit[4:6], "big") == length
        assert len(unit) - 6 == 8 + 6 + size  # its header, its delimiter and its data


class TestTheClip:
    def test_it_fills_whole_units_with_null_packets_at_its_end_alone(self, clip: Path) -> None:
        data = lay_out(clip)
        assert len(data) % (32 * PACKET_SIZE) == 0
        pids = [pid for pid, *_ in packets(data)]
        last = max(n for n, pid in enumerate(pids) if pid != 0x1FFF)
        assert 0x1FFF not in pids[:last] and len(pids) - last - 1 < 32
        for pid in (0x0000, 0x001F, 0x0100, 0x1011, 0x1100):  # the counters follow
            counters = [
                data[at + 7] & 0x0F
                for at in range(0, len(data), PACKET_SIZE)
                if (data[at + 5] & 0x1F) << 8 | data[at + 6] == pid
            ]
            assert all((b - a) % 16 == 1 for a, b in itertools.pairwise(counters))

    def test_laid_out_again_it_stays_as_it_is(self, clip: Path) -> None:
        once = lay_out(clip)
        assert lay_out(clip) == once

    @pytest.mark.parametrize("size", [1, 2, 3, 5, 33])
    def test_the_size_of_the_pieces_read_changes_nothing(
        self, clip: Path, monkeypatch: pytest.MonkeyPatch, size: int
    ) -> None:
        whole = lay_out(clip)
        clip.write_bytes(muxed())
        monkeypatch.setattr(clip_layout, "_CHUNK", size * PACKET_SIZE)
        assert lay_out(clip) == whole

    def test_a_sound_that_starts_late_is_described_too(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        path = tmp_path / "late.m2ts"
        path.write_bytes(muxed(pictures=12, late=9))
        monkeypatch.setattr(clip_layout, "_CHUNK", 64 * PACKET_SIZE)
        (table, *_) = sections(lay_out(path), 0x0100)
        assert streams_of(table)[0x1100][1].endswith(b"\x81\x04\x08\x38\x04\x00")

    def test_a_table_of_the_most_tracks_a_disc_has_holds(self, tmp_path: Path) -> None:
        language = b"\x0a\x04fre\x00"
        many = (
            (0x1B, 0x1011, b""),
            *((0x81, 0x1100 + k, b"\x05\x04AC-3" + language) for k in range(32)),
            *((0x90, 0x1200 + k, language) for k in range(32)),
        )
        path = tmp_path / "many.m2ts"
        path.write_bytes(muxed(many, pictures=4, long_picture=9))
        (table, *_) = sections(lay_out(path), 0x0100)
        assert 3 + 1021 >= len(table) == 3 + ((table[1] & 0x0F) << 8 | table[2])
        assert with_crc(table[:-4]) == table
        found = streams_of(table)
        assert len(found) == 65
        assert found[0x1100][1] == b"\x05\x04AC-3\x81\x04\x08\x38\x04\x00"
        assert found[0x1200][1] == b""

    @pytest.mark.parametrize(
        "broken",
        [
            muxed()[:-1],  # not whole packets
            b"",
            bytes(32 * PACKET_SIZE),  # no sync byte
            muxed()[: 2 * PACKET_SIZE] * 16,  # an SDT and a PAT, no PMT
        ],
    )
    def test_a_clip_it_does_not_expect_is_refused(self, tmp_path: Path, broken: bytes) -> None:
        path = tmp_path / "broken.m2ts"
        path.write_bytes(broken)
        with pytest.raises(clip_layout.LayoutError):
            lay_out(path)

    def test_a_cancellation_stops_it(self, clip: Path) -> None:
        with pytest.raises(OperationCancelled):
            lay_out(clip, context=TaskContext(cancel=lambda: True))


# --------------------------------------------------------------------------- #
# The clip information
# --------------------------------------------------------------------------- #
def clpi(pcr_pid: int) -> bytes:
    """A CLIPINF as far as its SequenceInfo, which starts at byte 40."""
    sequence = (
        b"\x00\x01\x00\x00\x00\x00\x01\x00"
        + pcr_pid.to_bytes(2, "big")
        + (0).to_bytes(4, "big")
        + (27_000_000).to_bytes(4, "big")
        + (27_900_000).to_bytes(4, "big")
    )
    return (
        b"HDMV0200"
        + (40).to_bytes(4, "big")
        + bytes(28)
        + len(sequence).to_bytes(4, "big")
        + sequence
    )


def disc(tmp_path: Path, data: bytes) -> Path:
    """A folder of a disc with one clip ``data``, its CLIPINF naming the video for its clock."""
    bdmv = tmp_path / "BDMV"
    for folder in ("STREAM", "CLIPINF", "BACKUP/CLIPINF"):
        (bdmv / folder).mkdir(parents=True)
    (bdmv / "STREAM" / "00001.m2ts").write_bytes(data)
    for folder in ("CLIPINF", "BACKUP/CLIPINF"):
        (bdmv / folder / "00001.clpi").write_bytes(clpi(0x1011))
    return bdmv


class TestTheClipInformation:
    def test_it_names_the_pid_of_the_clock(self, tmp_path: Path, clip: Path) -> None:
        bdmv = disc(tmp_path, lay_out(clip))
        clip_layout.declare_clock(bdmv / "STREAM" / "00001.m2ts")
        for folder in ("CLIPINF", "BACKUP/CLIPINF"):
            assert (bdmv / folder / "00001.clpi").read_bytes() == clpi(0x1001)

    def test_a_clip_not_laid_out_keeps_it(self, tmp_path: Path) -> None:
        bdmv = disc(tmp_path, muxed())  # its program map names the video
        clip_layout.declare_clock(bdmv / "STREAM" / "00001.m2ts")
        assert (bdmv / "CLIPINF" / "00001.clpi").read_bytes() == clpi(0x1011)

    def test_one_that_is_not_as_bdmvkit_writes_it_is_reported(
        self, tmp_path: Path, clip: Path
    ) -> None:
        bdmv = disc(tmp_path, lay_out(clip))
        (bdmv / "CLIPINF" / "00001.clpi").write_bytes(b"HDMV0200" + bytes(64))
        with pytest.raises(clip_layout.LayoutError):
            clip_layout.declare_clock(bdmv / "STREAM" / "00001.m2ts")


# --------------------------------------------------------------------------- #
# In the writing
# --------------------------------------------------------------------------- #
class TestInTheWriting:
    @pytest.fixture
    def laid(
        self, fake_kit: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
    ) -> list[dict[str, Any]]:
        """What each clip was laid out with, the real step of the writer kept, and how many
        titles the disc had then."""
        if "bdmvkit.pgs" not in sys.modules:
            pytest.skip("bdmvkit is not installed")
        monkeypatch.setattr(bdmvkit_writer, "_lay_out_clip", LAY_OUT_CLIP)

        def codes(fps: tuple[int, int], video: str) -> tuple[int, int]:
            return (5 if video == "720" else 6, fps[0])

        formats = sys.modules["bdmvkit.formats"]
        monkeypatch.setattr(formats, "video_codes", codes, raising=False)
        made: list[dict[str, Any]] = []

        def spy(clip: Path, *, video: tuple[int, int], peak_bps: int, context: TaskContext) -> None:
            titles = sum(len(disc.titles) for disc in FakeDisc.instances)
            made.append({"clip": clip.name, "video": video, "peak": peak_bps, "titles": titles})

        monkeypatch.setattr(clip_layout, "lay_out", spy)
        return made

    def test_the_clip_of_each_movie_is_laid_out_before_it_is_added(
        self, laid: list[dict[str, Any]], prepared: Prepared
    ) -> None:
        said: list[str] = []
        BdmvkitWriter().write(
            prepared.plan,
            prepared.assets,
            prepared.out,
            options=WriteOptions(),
            progress=lambda message, _: said.append(message),
        )
        assert [tuple(one.values()) for one in laid] == [
            ("title01.m2ts", (6, 24000), 48_000_000, 0),
            ("title02.m2ts", (6, 24000), 48_000_000, 1),
        ]
        assert [m for m in said if m.startswith("Mise en forme")] == [
            "Mise en forme du clip du film 1/2 : Film",
            "Mise en forme du clip du film 2/2 : Bonus",
        ]

    def test_a_720_disc_says_the_rate_of_its_plan(
        self, laid: list[dict[str, Any]], prepared: Prepared, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        plan = dataclasses.replace(prepared.plan, video_format=VideoFormat.HD_720)
        job = SimpleNamespace(title=plan.titles[0])
        LAY_OUT_CLIP(
            sys.modules["bdmvkit.formats"],
            plan,
            job,  # type: ignore[arg-type]
            prepared.out / "title01.m2ts",
            (30000, 1001),  # the façade's, not the disc's
            TaskContext(),
            0.5,
        )
        assert [tuple(one.values()) for one in laid] == [
            ("title01.m2ts", (5, 24000), 48_000_000, 0)
        ]

    def test_a_clip_that_cannot_be_laid_out_fails_the_writing(
        self, laid: list[dict[str, Any]], prepared: Prepared, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def refuse(clip: Path, **kwargs: Any) -> None:
            raise clip_layout.LayoutError("le clip est cassé")

        monkeypatch.setattr(clip_layout, "lay_out", refuse)
        with pytest.raises(bdmvkit_writer.BackendError, match="le clip est cassé"):
            BdmvkitWriter().write(prepared.plan, prepared.assets, prepared.out)
