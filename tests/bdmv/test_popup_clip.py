"""The files of a pop-up menu (``bdmv/popup_clip.py``): the packets of its clip one by one, the file
that describes it, and what a PlayList needs to play it with a movie.

The packets are read with the readers of ``popup_support.py``, the PlayLists with that of this file:
both are made from the format. The PlayLists are those of the real ``bdmvkit``.
"""

from __future__ import annotations

import struct
from collections.abc import Sequence
from dataclasses import dataclass
from itertools import pairwise
from typing import Any

import pytest

from bdstyler.bdmv.avchd import POPUP_STEP
from bdstyler.bdmv.popup_clip import (
    PopupClip,
    clip_information,
    clip_of,
    movie_start,
    with_popup,
)
from bdstyler.bdmv.popup_stream import PopupPictures, Program, Segment, page_of, segments
from bdstyler.diagnostics import bdparse
from bdstyler.models import Rect

from .popup_support import END, ICS, ODS, PDS, Packet, packets_of, pes_of, popup_button, remainder

PAT, PMT, SIT, PCR, IG, NULL = 0x0000, 0x0100, 0x001F, 0x1001, 0x1400, 0x1FFF
#: The clock of the arrival times and of the PCR.
HERTZ = 27_000_000
#: The rate that a disc may give at most, in bits a second.
DISC_RATE = 48_000_000
#: Where the movies of BDStyler start, on the clock of 45 kHz, and one of the discs of the studios
#: (11.650 s) whose pop-up menu was read.
STARTS = {"ours": 27_000_000, "a studio's": 524_250}


def small_menu() -> list[Segment]:
    """The stream of a menu of four buttons in a frame of 1280 × 720."""
    names = "abcd"
    buttons = [
        popup_button(name, Rect(100 + 220 * place, 600, 200, 40))
        for place, name in enumerate(names)
    ]
    page = page_of(PopupPictures((1280, 720), "a", tuple(buttons)))
    return segments(page, {name: Program((bytes(12),) * 3) for name in names}, 6)


def large_menu() -> list[Segment]:
    """Segments that take 9,000 packets: their arrival lasts a third of a second."""
    pictures = [Segment(ODS, bytes([k]) * 0xFFEF, 1000 * k + 1000, 1000 * k) for k in range(25)]
    return [
        Segment(ICS, b"\x0a" * 5000, 60_001, 0),
        Segment(PDS, b"\x0b" * 1277, 0, 0),
        *pictures,
        Segment(END, b"", 25_000, 25_000),
    ]


MENUS = {"small": small_menu, "large": large_menu}


@pytest.fixture(params=MENUS.keys())
def stream(request: pytest.FixtureRequest) -> list[Segment]:
    return MENUS[request.param]()


@pytest.fixture
def clip(stream: list[Segment]) -> PopupClip:
    return clip_of(stream, STARTS["ours"])


def of(packets: Sequence[Packet], pid: int) -> list[Packet]:
    return [packet for packet in packets if packet.pid == pid]


def clocks(packets: Sequence[Packet]) -> list[tuple[int, int]]:
    """The place of each packet that carries the clock, and what it says (27 MHz, whole)."""
    found = []
    for place, packet in enumerate(packets):
        if packet.pid == PCR:
            field = packet.adaptation
            assert field is not None and field[0] == 0x10  # nothing but a PCR
            value = int.from_bytes(field[1:7], "big")
            assert value >> 9 & 0x3F == 0x3F  # reserved
            assert value & 0x1FF < 300
            assert set(field[7:]) == {0xFF}
            found.append((place, (value >> 15) * 300 + (value & 0x1FF)))
    return found


def arrivals(packets: Sequence[Packet]) -> list[int]:
    """When each packet arrives, on the whole clock: the 30 bits of their stamps go round every 40
    seconds."""
    place, clock = clocks(packets)[0]
    whole = [clock]
    for before, packet in zip(packets[place:], packets[place + 1 :], strict=False):
        whole.append(whole[-1] + (packet.arrival - before.arrival) % (1 << 30))
    for after, packet in zip(
        reversed(packets[1 : place + 1]), reversed(packets[:place]), strict=True
    ):
        whole.insert(0, whole[0] - (after.arrival - packet.arrival) % (1 << 30))
    return whole


class TestThePackets:
    def test_the_clip_is_made_of_whole_units_of_32_packets(self, clip: PopupClip) -> None:
        assert len(clip.data) % 6144 == 0
        assert clip.packets == len(clip.data) // 192 == len(packets_of(clip.data))

    def test_it_carries_the_menu_its_tables_its_clock_and_nothing_else(
        self, clip: PopupClip
    ) -> None:
        packets = packets_of(clip.data)
        assert {packet.pid for packet in packets} <= {PAT, PMT, SIT, PCR, IG, NULL}
        assert [packet.pid for packet in packets[:5]] == [PAT, PMT, SIT, PCR, IG]

    def test_the_byte_810_is_that_of_a_popup_menu(self) -> None:
        """What those who edit discs look at to know a pop-up menu from another: four packets come
        before the composition, whose first bytes fill the fifth."""
        assert clip_of(small_menu(), STARTS["ours"]).data[810] == 0xC0

    def test_what_fills_the_last_unit_comes_last(self, clip: PopupClip) -> None:
        packets = packets_of(clip.data)
        empty = [place for place, packet in enumerate(packets) if packet.pid == NULL]
        assert empty == list(range(len(packets) - len(empty), len(packets)))
        assert len(empty) < 32

    @pytest.mark.parametrize("start", STARTS.values(), ids=STARTS.keys())
    def test_they_arrive_one_after_the_other_no_faster_than_a_disc_gives_them(
        self, stream: list[Segment], start: int
    ) -> None:
        packets = packets_of(clip_of(stream, start).data)
        gaps = [(b.arrival - a.arrival) % (1 << 30) for a, b in pairwise(packets)]
        assert min(gaps) >= 192 * 8 * HERTZ / DISC_RATE  # 864 ticks for a packet of 192 bytes
        assert max(gaps) < 2 * 864  # no hole either: the clock would not be told on time

    def test_the_packets_of_each_stream_are_counted(self, clip: PopupClip) -> None:
        """A counter of 4 bits, which only the packets with a payload move."""
        packets = packets_of(clip.data)
        for pid in (PAT, PMT, SIT, IG):
            counters = [packet.counter for packet in of(packets, pid)]
            assert counters == [place % 16 for place in range(len(counters))]
        assert len({packet.counter for packet in of(packets, PCR)}) == 1
        assert not any(packet.payload for packet in of(packets, PCR))


class TestTheTables:
    @staticmethod
    def sections(clip: PopupClip, pid: int) -> list[bytes]:
        """The section of each packet of a table, which holds it whole."""
        found = []
        for packet in of(packets_of(clip.data), pid):
            assert packet.starts and packet.adaptation is None
            assert packet.payload[0] == 0  # the section starts right away
            length = int.from_bytes(packet.payload[2:4], "big") & 0x0FFF
            section, stuffing = packet.payload[1 : 4 + length], packet.payload[4 + length :]
            assert set(stuffing) == {0xFF}
            assert remainder(section) == 0
            found.append(section)
        return found

    def test_the_program_is_where_the_discs_have_it(self, clip: PopupClip) -> None:
        (section,) = set(self.sections(clip, PAT))
        assert section[0] == 0x00
        programs = struct.iter_unpack(">HH", section[8:-4])
        assert {number: pid & 0x1FFF for number, pid in programs} == {0: SIT, 1: PMT}

    def test_it_has_one_stream_of_interactive_graphics(self, clip: PopupClip) -> None:
        (section,) = set(self.sections(clip, PMT))
        assert section[0] == 0x02
        assert int.from_bytes(section[3:5], "big") == 1  # the program of the PAT
        assert int.from_bytes(section[8:10], "big") & 0x1FFF == PCR
        described = int.from_bytes(section[10:12], "big") & 0x0FFF
        descriptors, streams = section[12 : 12 + described], section[12 + described : -4]
        assert descriptors[:6] == b"\x05\x04HDMV"  # the registration that makes 0x91 a menu
        assert streams == bytes.fromhex("91 F4 00 F0 00")

    def test_its_service_is_described(self, clip: PopupClip) -> None:
        (section,) = set(self.sections(clip, SIT))
        assert section[0] == 0x7F

    def test_the_peak_rate_it_tells_is_that_of_the_clip(self, clip: PopupClip) -> None:
        """In units of 400 bit/s, after two bits that are set, in the descriptor 0x63 of the SIT."""
        (section,) = set(self.sections(clip, SIT))
        assert section[10:12] == b"\x63\x08"
        told = int.from_bytes(section[12:15], "big")
        times = arrivals(packets_of(clip.data))
        (step,) = {later - earlier for earlier, later in pairwise(times)}
        assert told >> 22 == 3
        assert (told & 0x3FFFFF) * 400 == 188 * 8 * HERTZ / step == 40_608_000

    @pytest.mark.parametrize("step", [1000, POPUP_STEP], ids=["blu-ray", "dvd"])
    def test_they_come_back_often_enough(self, step: int) -> None:
        """Every 100 ms for the program and the clock, every second for the service."""
        packets = packets_of(clip_of(large_menu(), STARTS["ours"], step=step).data)
        times = arrivals(packets)
        assert times[-1] - times[0] > 0.3 * HERTZ
        for pid, most in ((PAT, 0.1), (PMT, 0.1), (PCR, 0.1), (SIT, 1)):
            seen = [time for time, packet in zip(times, packets, strict=True) if packet.pid == pid]
            assert len(seen) > 3
            assert max(b - a for a, b in pairwise(seen)) <= most * HERTZ
            assert times[-1] - seen[-1] <= most * HERTZ


class TestTheClock:
    @pytest.mark.parametrize("start", STARTS.values(), ids=STARTS.keys())
    def test_it_is_told_as_it_is(self, stream: list[Segment], start: int) -> None:
        """Each PCR is the time at which its packet arrives, to the tick."""
        packets = packets_of(clip_of(stream, start).data)
        times = arrivals(packets)
        for place, clock in clocks(packets):
            assert clock == times[place]
            assert clock % (1 << 30) == packets[place].arrival

    @pytest.mark.parametrize("start", [*STARTS.values(), 0], ids=[*STARTS.keys(), "at zero"])
    def test_the_whole_menu_is_there_before_it_is_decoded(
        self, stream: list[Segment], start: int
    ) -> None:
        packets = packets_of(clip_of(stream, start).data)
        times, found = arrivals(packets), pes_of(packets, IG)
        assert times[0] >= 0
        first_decoding = 300 * min(each.dts for each in found)
        assert max(times[each.last] for each in found) < first_decoding
        # and the player is not asked to wait for more than a second
        assert first_decoding - times[0] < HERTZ


class TestTheMenu:
    def test_each_segment_is_a_packet_of_its_stream(
        self, stream: list[Segment], clip: PopupClip
    ) -> None:
        found = pes_of(packets_of(clip.data), IG)
        assert [each.payload for each in found] == [
            bytes([segment.kind]) + len(segment.payload).to_bytes(2, "big") + segment.payload
            for segment in stream
        ]

    def test_their_times_are_those_of_the_decoder_model(
        self, stream: list[Segment], clip: PopupClip
    ) -> None:
        """Counted from another origin, but as far from each other."""
        found = pes_of(packets_of(clip.data), IG)
        (origin,) = {each.dts - segment.dts for each, segment in zip(found, stream, strict=True)}
        assert [each.pts - origin for each in found] == [segment.pts for segment in stream]

    @pytest.mark.parametrize("start", [*STARTS.values(), 27_000_001, 600_000, 3_600 * 45_000])
    def test_it_is_shown_as_the_movie_starts(self, stream: list[Segment], start: int) -> None:
        """Their clocks have nothing in common, but a menu whose times are outside the movie's has
        been seen to be a problem."""
        clip = clip_of(stream, start)
        composition, *others = pes_of(packets_of(clip.data), IG)
        assert composition.pts == 2 * start
        assert clip.start == start
        assert composition.pts >= max(each.pts for each in others)  # nothing comes after it

    @pytest.mark.parametrize("start", [0, 1, 45_000 // 24])
    def test_a_movie_that_starts_too_early_gives_it_the_time_to_be_read(
        self, stream: list[Segment], start: int
    ) -> None:
        clip = clip_of(stream, start)
        found = pes_of(packets_of(clip.data), IG)
        assert found[0].pts == 2 * clip.start > 2 * start
        assert clip.start - start < 3 * 45_000 / 2
        assert min(each.dts for each in found) >= 0

    def test_it_lasts_a_second_on_its_own_clock(self, clip: PopupClip) -> None:
        assert clip.end - clip.start == 45_000


class TestItsInformation:
    @staticmethod
    def parts(clip: PopupClip) -> list[bytes]:
        """The parts of the file in their order: the clip, its sequences, its program, its access
        points, its marks."""
        data = clip_information(clip)
        assert data[:8] == b"HDMV0200"
        addresses = [40, *struct.unpack(">5I", data[8:28])]
        assert addresses[-1] == 0  # no extension
        assert data[28:40] == bytes(12)
        found, after = [], 40
        for address in addresses[:-1]:
            assert address >= after and address % 4 == 0
            assert data[after:address] == bytes(address - after)
            length = int.from_bytes(data[address : address + 4], "big")
            after = address + 4 + length
            found.append(data[address + 4 : after])
            assert len(found[-1]) == length
        assert data[after:] == b""
        return found

    def test_it_is_a_clip_of_a_popup_menu(self, clip: PopupClip) -> None:
        described = self.parts(clip)[0]
        assert described[2] == 1  # a clip of a movie, as they all are
        assert described[3] == 5  # "sub-TS for a sub-path of an interactive graphics menu"
        assert described[4:8] == bytes(4)
        assert int.from_bytes(described[8:12], "big") == 6_000_000  # 48 Mbit/s, in bytes
        assert int.from_bytes(described[12:16], "big") == len(clip.data) // 192
        assert described[16:144] == bytes(128)
        assert described[144:] == b"\x00\x1e\x80HDMV" + bytes(25)

    def test_it_has_one_clock_from_its_start_to_its_end(self, clip: PopupClip) -> None:
        sequences = self.parts(clip)[1]
        assert sequences[:8] == bytes.fromhex("00 01 00000000 01 00")
        assert sequences[8:] == struct.pack(">HIII", PCR, 0, clip.start, clip.end)

    def test_it_has_one_program_of_one_stream(self, clip: PopupClip) -> None:
        program = self.parts(clip)[2]
        assert program[:10] == bytes.fromhex("00 01 00000000 0100 01 00")
        assert program[10:13] == bytes.fromhex("1400 15")  # its PID, then 21 bytes that say what
        assert program[13:18] == b"\x91und\x00"
        assert len(program) == 13 + 21

    def test_it_has_neither_access_points_nor_marks(self, clip: PopupClip) -> None:
        """The clip is read from one end to the other: the format has no access points for it."""
        assert self.parts(clip)[3:] == [b"", b""]

    def test_the_judge_reads_the_same(self, clip: PopupClip) -> None:
        found = bdparse.parse_clpi(clip_information(clip))
        assert found["clip_info"] == {
            "clip_stream_type": 1,
            "application_type": 5,
            "ts_recording_rate": 6_000_000,
            "source_packets": clip.packets,
        }
        assert [sequence["stc"][0]["start_45k"] for sequence in found["sequences"]] == [clip.start]
        assert [stream["pid"] for stream in found["programs"][0]["streams"]] == ["0x1400"]
        assert "ep_map" not in found


# --------------------------------------------------------------------------- #
# The PlayLists
# --------------------------------------------------------------------------- #
MARKS = [(0, 27_000_000), (0, 27_225_000), (0, 27_400_000)]


def item(sounds: int = 1, subtitles: int = 0, *, name: str = "00001", menu: bool = False) -> Any:
    """A play item of a movie as ``bdmvkit`` lists it."""
    audio = [(0x81, 2, language) for language in ("fra", "eng", "deu", "spa") * 8][:sounds]
    texts = list(("fra", "eng", "deu", "spa") * 8)[:subtitles]
    return (name, 27_000_000, 27_450_000, 6, 1, audio, texts, menu, 0)


def playlist_of(*items: Any, marks: Sequence[tuple[int, int]] = MARKS) -> bytes:
    kit_playlist = pytest.importorskip("bdmvkit.playlist")
    data: bytes = kit_playlist.mpls(list(items), list(marks))
    return data


@dataclass(frozen=True)
class ReadItem:
    fixed: bytes  # the clip, the times, the mask of the keys, the still
    streams: tuple[tuple[tuple[bytes, bytes], ...], ...]  # by kind: entry and attributes


@dataclass(frozen=True)
class ReadPlayList:
    application: bytes
    items: tuple[ReadItem, ...]
    paths: tuple[bytes, ...]
    marks: bytes


def read_playlist(data: bytes) -> ReadPlayList:
    """A PlayList file, every length of which must be right."""
    assert data[:8] == b"MPLS0200"
    start, marks, extension = struct.unpack(">3I", data[8:20])
    assert extension == 0 and data[20:40] == bytes(20)
    length = int.from_bytes(data[start : start + 4], "big")
    assert start + 4 + length == marks
    _, items, paths = struct.unpack(">3H", data[start + 4 : start + 10])
    at = start + 10
    read = []
    for _ in range(items):
        size = int.from_bytes(data[at : at + 2], "big")
        read.append(_read_item(data[at + 2 : at + 2 + size]))
        at += 2 + size
    found = []
    for _ in range(paths):
        size = int.from_bytes(data[at : at + 4], "big")
        found.append(data[at : at + 4 + size])
        at += 4 + size
    assert at == marks
    assert marks + 4 + int.from_bytes(data[marks : marks + 4], "big") == len(data)
    return ReadPlayList(data[40:start], tuple(read), tuple(found), data[marks:])


def _read_item(data: bytes) -> ReadItem:
    table = data[34:]
    assert int.from_bytes(data[32:34], "big") == len(table)
    assert table[:2] == bytes(2) and table[10:14] == bytes(4)
    at, kinds = 14, []
    for count in table[2:10]:  # video, sound, subtitles, menus…
        streams = []
        for _ in range(count):
            fields = []
            for _ in range(2):
                fields.append(table[at + 1 : at + 1 + table[at]])
                assert len(fields[-1]) == table[at]
                at += 1 + table[at]
            streams.append((fields[0], fields[1]))
        kinds.append(tuple(streams))
    assert at == len(table)
    return ReadItem(data[:32], tuple(kinds))


#: "A stream of a clip used by a sub-path", the first one, its first clip, its PID; then its coding
#: and its language.
MENU_ENTRY = (bytes.fromhex("02 00 00 1400 00000000"), b"\x91und\x00")


class TestThePlayList:
    CLIP = PopupClip(b"", 27_000_000, 27_045_000)

    @pytest.mark.parametrize(
        "items",
        [
            (item(),),
            (item(3, 2),),
            (item(32, 32),),
            (item(2, 1, name="00001"), item(1, 0, name="00002"), item(4, 7, name="00003")),
        ],
        ids=["one sound", "sounds and subtitles", "as many as it can", "three items"],
    )
    def test_the_menu_is_added_and_nothing_else_changes(self, items: tuple[Any, ...]) -> None:
        before = playlist_of(*items)
        data = with_popup(before, "00012", self.CLIP)
        old, new = read_playlist(before), read_playlist(data)
        assert new.application == old.application
        assert new.marks == old.marks and len(old.marks) == 4 + 2 + 14 * len(MARKS)
        assert len(new.items) == len(old.items) == len(items)
        for one, other in zip(old.items, new.items, strict=True):
            assert other.fixed == one.fixed
            video, sounds, subtitles, menus, *rest = other.streams
            assert (video, sounds, subtitles) == one.streams[:3]
            assert menus == (MENU_ENTRY,)  # in every item, not in the first one only
            assert rest == [(), (), (), ()]

    def test_one_subpath_plays_its_clip(self) -> None:
        """Byte for byte what a disc of a studio's tool has: a path of type 3 of one item, not
        repeated, not synchronized with the movie."""
        data = with_popup(playlist_of(item(2, 1), item()), "00012", self.CLIP)
        (path,) = read_playlist(data).paths
        assert path == (
            bytes.fromhex("00000024 00 03 0000 00 01")
            + bytes.fromhex("001C")
            + b"00012M2TS"
            + bytes.fromhex("00000002 00")
            + struct.pack(">II", 27_000_000, 27_045_000)
            + bytes.fromhex("0000 00000000")
        )

    def test_the_lengths_of_the_entries_are_written_too(self) -> None:
        data = with_popup(playlist_of(item()), "00012", self.CLIP)
        assert bytes.fromhex("09 02 00 00 14 00 00 00 00 00 05 91 75 6E 64 00") in data

    def test_the_keys_of_the_remote_are_not_masked(self) -> None:
        """Bits 24 and 25 of the mask would forbid the pop-up key."""
        data = with_popup(playlist_of(item()), "00012", self.CLIP)
        found = read_playlist(data)
        assert found.application[8:16] == bytes(8)
        assert found.items[0].fixed[20:28] == bytes(8)

    def test_the_judge_reads_the_same(self) -> None:
        before = bdparse.parse_mpls(playlist_of(item(3, 2), item()))
        after = bdparse.parse_mpls(with_popup(playlist_of(item(3, 2), item()), "00012", self.CLIP))
        assert after["marks"] == before["marks"] and len(after["marks"]) == len(MARKS)
        for one, other in zip(before["items"], after["items"], strict=True):
            *streams, menu = other["streams"]
            assert streams == one["streams"]
            assert (menu["kind"], menu["entry_type"], menu["pid"]) == ("ig", 2, 0x1400)
        (path,) = after["subpaths"]
        assert (path["type"], [played["clip"] for played in path["items"]]) == (3, ["00012"])

    @pytest.mark.parametrize("start", [0, 27_000_000, 0xFFFFFFF0])
    def test_where_the_movie_starts(self, start: int) -> None:
        first = ("00001", start, 0xFFFFFFFF, 6, 1, [(0x81, 2, "fra")], [], False, 0)
        assert movie_start(playlist_of(first, item(name="00002"))) == start

    def test_the_start_is_read_again_once_the_menu_is_there(self) -> None:
        data = with_popup(playlist_of(item(3, 2)), "00012", self.CLIP)
        assert movie_start(data) == 27_000_000

    def test_a_playlist_that_has_a_menu_already_is_refused(self) -> None:
        once = with_popup(playlist_of(item()), "00012", self.CLIP)
        with pytest.raises(ValueError, match="already has a sub-path"):
            with_popup(once, "00013", self.CLIP)
        with pytest.raises(ValueError, match="already has an IG stream"):
            with_popup(playlist_of(item(menu=True)), "00012", self.CLIP)

    def test_a_playlist_with_an_extension_is_refused(self) -> None:
        """Its address would no longer be right."""
        data = playlist_of(item())
        extended = data[:16] + struct.pack(">I", len(data)) + data[20:] + bytes(4)
        with pytest.raises(ValueError, match="extension"):
            with_popup(extended, "00012", self.CLIP)
