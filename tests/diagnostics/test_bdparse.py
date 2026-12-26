"""The independent BDMV reader: bounds, HDMV commands, checksums, run-length encoding, files.

The files and commands are written here byte by byte, from the descriptions of the formats: the
reader is a judge, it must not be checked against the code it judges (``bdmvkit``). The whole
reader also runs on real discs: ``tests/integration/test_disc_pipeline.py``.
"""

from __future__ import annotations

import struct
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pytest

from bdstyler.diagnostics import bdparse
from bdstyler.diagnostics.bdparse import Instruction, ParseError, Reader, StreamSetting

# Instruction words (hdmv_insn.h): operand count (3 bits), group (2), sub-group (3), immediate
# destination and source (2), then the option of the branch, comparison or setting.
JUMP_TITLE = 0x21810000  # 1 operand, branch/jump, immediate, option 1
JUMP_OBJECT = 0x21800000  # option 0
PLAY_PL = 0x22800000  # branch/play, option 0
PLAY_PL_PM = 0x42C20000  # 2 immediate operands, option 2
MOVE = 0x50400001  # set group, 2 operands, immediate source, option 1
SET_STREAM = 0x51C00001  # set group, "system" sub-group, 2 immediate operands, option 1
IF_EQUAL = 0x48400200  # comparison group, immediate source, option 2 ("==")


class TestReader:
    def test_reads_big_endian_values(self) -> None:
        reader = Reader(bytes([1, 2, 3, 4, 5, 6, 7, 8, 9]))
        assert (reader.u8(), reader.u16(), reader.u32()) == (1, 0x0203, 0x04050607)
        assert reader.raw(2) == b"\x08\x09"

    def test_refuses_to_read_or_seek_past_the_end(self) -> None:
        reader = Reader(b"\x00\x01")
        with pytest.raises(ParseError, match="out of bounds"):
            reader.u32()
        assert reader.pos == 0  # a refused read consumes nothing
        with pytest.raises(ParseError):
            reader.seek(3)
        reader.seek(2)  # the end itself is a position
        with pytest.raises(ParseError):
            reader.u8()


class TestCommands:
    def test_instruction_fields(self) -> None:
        instruction = Instruction.decode(PLAY_PL_PM)
        assert (instruction.operand_count, instruction.group, instruction.sub_group) == (2, 0, 2)
        assert instruction.immediate_dst and instruction.immediate_src
        assert instruction.name == "PLAY_PL_PM"
        assert Instruction.decode(IF_EQUAL).name == "IF"
        assert Instruction.decode(0x51C0001F).name == "SET?1/31"  # unknown option: named as such

    @pytest.mark.parametrize(
        ("command", "text"),
        [
            ((JUMP_TITLE, 3, 0), "JUMP_TITLE #3"),
            ((JUMP_OBJECT, 5, 0), "JUMP_OBJECT #5"),
            ((PLAY_PL, 1, 0), "PLAY_PL #1"),
            ((PLAY_PL_PM, 1, 2), "PLAY_PL_PM #1, #2"),
            ((MOVE, 5, 0), "MOVE GPR[5], #0"),
            ((MOVE & ~0x00400000, 5, 0x80000002), "MOVE GPR[5], PSR[2]"),
        ],
    )
    def test_disassembly(self, command: bdparse.Command, text: str) -> None:
        assert bdparse.disasm(command) == text

    def test_a_comparison_announces_its_condition(self) -> None:
        assert bdparse.disasm((IF_EQUAL, 1, 0)).startswith("IF GPR[1] == #0")

    def test_immediate_operands(self) -> None:
        assert bdparse.immediate_operands((JUMP_TITLE, 3, 0)) == ("JUMP_TITLE", 3, None)
        assert bdparse.immediate_operands((PLAY_PL_PM, 1, 2)) == ("PLAY_PL_PM", 1, 2)
        register = JUMP_TITLE & ~0x00800000  # the title number held in a register
        assert bdparse.immediate_operands((register, 3, 0)) == ("JUMP_TITLE", None, None)

    @pytest.mark.parametrize(
        ("count", "operands"), [(0, (None, None)), (1, (1, None)), (2, (1, 2)), (7, (1, 2))]
    )
    def test_an_operand_that_the_command_does_not_count_is_not_one(
        self, count: int, operands: tuple[int | None, int | None]
    ) -> None:
        """The three highest bits of a command say how many it has, and libbluray reads no more."""
        word = PLAY_PL_PM & 0x1FFFFFFF | count << 29
        assert bdparse.immediate_operands((word, 1, 2)) == ("PLAY_PL_PM", *operands)

    @pytest.mark.parametrize(
        ("dst", "setting"),
        [
            (0x80000000 | 2 << 16 | 0xC000 | 3, StreamSetting(2, 3, True)),
            (0x8000 | 0x4000 | 1, StreamSetting(None, 1, True)),
            # audio alone: libbluray also sets the display flag, here to "hidden"
            (0x80000000 | 2 << 16, StreamSetting(2, None, False)),
            (0, StreamSetting(None, None, False)),  # subtitles off (bdmvkit)
        ],
    )
    def test_stream_settings_as_libbluray_executes_them(
        self, dst: int, setting: StreamSetting
    ) -> None:
        assert bdparse.stream_setting((SET_STREAM, dst, 0)) == setting

    def test_only_an_immediate_set_stream_is_a_stream_setting(self) -> None:
        assert bdparse.stream_setting((JUMP_TITLE, 0x80020000, 0)) is None
        assert bdparse.stream_setting((SET_STREAM & ~0x00800000, 5, 0)) is None  # a register
        assert bdparse.stream_setting((SET_STREAM & 0x1FFFFFFF, 0x80020000, 0)) is None  # none


class TestChecksums:
    def test_crc32_mpeg2_check_value(self) -> None:
        assert bdparse.crc32_mpeg2(b"123456789") == 0x0376E6E7

    @pytest.mark.parametrize("value", [0, 1, 126_000, 0x123456789 & 0x1FFFFFFFF, 2**33 - 1])
    def test_pts_fields(self, value: int) -> None:
        field = bytes(
            [
                0x21 | (value >> 29) & 0x0E,
                (value >> 22) & 0xFF,
                (value >> 14) & 0xFE | 1,
                (value >> 7) & 0xFF,
                (value << 1) & 0xFE | 1,
            ]
        )
        assert bdparse.pts_value(field) == value


def pmt_section(streams: list[tuple[int, int]], pcr_pid: int = 0x1001) -> bytes:
    """A PMT of program 1 (no descriptor), its CRC computed by the reader's function."""
    body = b"".join(bytes([kind, 0xE0 | pid >> 8, pid & 0xFF, 0xF0, 0]) for kind, pid in streams)
    head = bytes([0x00, 0x01, 0xC1, 0x00, 0x00, 0xE0 | pcr_pid >> 8, pcr_pid & 0xFF, 0xF0, 0x00])
    length = len(head) + len(body) + 4
    section = bytes([0x02, 0xB0 | length >> 8, length & 0xFF]) + head + body
    return section + bdparse.crc32_mpeg2(section).to_bytes(4, "big")


class TestProgramMap:
    def test_streams_and_crc(self) -> None:
        pmt = bdparse.parse_pmt(pmt_section([(0x1B, 0x1011), (0x81, 0x1100), (0x91, 0x1400)]))
        assert pmt["pcr_pid"] == "0x1001" and pmt["crc_ok"]
        assert [(s["type"], s["pid"]) for s in pmt["streams"]] == [
            ("0x1B", "0x1011"),
            ("0x81", "0x1100"),
            ("0x91", "0x1400"),
        ]

    def test_a_damaged_section_fails_its_crc(self) -> None:
        section = bytearray(pmt_section([(0x1B, 0x1011)]))
        section[13] ^= 0x01
        assert not bdparse.parse_pmt(bytes(section))["crc_ok"]

    def test_another_table_is_refused(self) -> None:
        with pytest.raises(ParseError):
            bdparse.parse_pmt(b"\x00\xb0\x0d")

    @pytest.mark.parametrize("size", [1, 3, 9, 11])
    def test_a_section_cut_before_its_streams_is_refused(self, size: int) -> None:
        with pytest.raises(ParseError, match="PMT cut short"):
            bdparse.parse_pmt(pmt_section([(0x1B, 0x1011)])[:size])


class TestRunLength:
    def test_the_four_forms_of_a_run(self) -> None:
        data = (
            b"\x05"  # one pixel of color 5
            + b"\x00\x03"  # 3 pixels of color 0
            + b"\x00\x41\x00"  # 256 pixels of color 0
            + b"\x00\x84\x07"  # 4 pixels of color 7
            + b"\x00\xc1\x00\x09"  # 256 pixels of color 9
            + b"\x00\x00"  # end of line
        )
        assert bdparse.rle_runs(data) == [(1, 5), (3, 0), (256, 0), (4, 7), (256, 9), None]

    def test_decoding_checks_each_line(self) -> None:
        line = b"\x05\x00\x83\x07\x00\x00"  # 1 + 3 pixels
        assert bdparse.rle_decode(line * 2, 4, 2)["ok"]
        decoded = bdparse.rle_decode(line * 2, 5, 2)
        assert not decoded["ok"] and decoded["problems"][0] == "line 0: 4 px instead of 5"
        assert not bdparse.rle_decode(line, 4, 2)["ok"]  # a line missing

    def test_a_cut_code_is_a_problem_not_a_crash(self) -> None:
        with pytest.raises(ParseError, match="cut"):
            bdparse.rle_runs(b"\x05\x00\xc1\x00")
        decoded = bdparse.rle_decode(b"\x05\x00\xc1\x00", 1, 1)
        assert not decoded["ok"] and "cut" in decoded["problems"][0]


def hdmv_entry(playback: int, movie_object: int) -> bytes:
    """An HDMV entry of the index: object type 1 (HDMV), playback type, movie object."""
    return struct.pack(">IHH4x", 1 << 30, playback << 14, movie_object)


def index_file(titles: list[tuple[int, int]]) -> bytes:
    app_info = struct.pack(">I", 34) + bytes([0x00, 0x61]) + bytes(32)
    start = 8 + 8 + 24 + len(app_info)
    indexes = hdmv_entry(0, 2) + hdmv_entry(0, 3) + struct.pack(">H", len(titles))
    indexes += b"".join(hdmv_entry(playback, number) for playback, number in titles)
    return (
        b"INDX0200"
        + struct.pack(">II", start, 0)
        + bytes(24)
        + app_info
        + struct.pack(">I", len(indexes))
        + indexes
    )


def movie_object_file(objects: list[list[bdparse.Command]]) -> bytes:
    body = bytes(4) + struct.pack(">H", len(objects))
    for commands in objects:
        body += struct.pack(">HH", 0x8000, len(commands))
        body += b"".join(struct.pack(">III", *command) for command in commands)
    return b"MOBJ0200" + struct.pack(">I", 0) + bytes(28) + struct.pack(">I", len(body)) + body


class TestNavigationFiles:
    def test_index(self) -> None:
        index = bdparse.parse_index(index_file([(0, 0), (1, 1)]))
        assert index["version"] == "0200"
        assert index["first_playback"]["movie_object"] == 2
        assert index["top_menu"]["movie_object"] == 3
        assert [(t["playback"], t["movie_object"]) for t in index["titles"]] == [
            ("movie", 0),
            ("interactive", 1),
        ]
        assert index["length_field_consistent"] and index["file_size_consistent"]
        assert index["app_info"]["video_format"] == 6  # 1080p

    def test_a_truncated_or_foreign_file_is_refused(self) -> None:
        with pytest.raises(ParseError):
            bdparse.parse_index(index_file([(0, 0)])[:-6])
        with pytest.raises(ParseError, match="signature"):
            bdparse.parse_index(b"MOBJ0200" + bytes(100))

    def test_movie_objects(self) -> None:
        objects = [[(PLAY_PL, 1, 0), (JUMP_TITLE, 2, 0)], [(PLAY_PL, 2, 0)]]
        mobj = bdparse.parse_mobj(movie_object_file(objects))
        assert [entry["commands"] for entry in mobj["objects"]] == objects
        assert mobj["objects"][0]["asm"] == ["PLAY_PL #1", "JUMP_TITLE #2"]
        assert mobj["objects"][0]["resume_intention"]
        assert mobj["length_field_consistent"]


def stream_entry(entry: bytes, coding: int, attributes: bytes) -> bytes:
    """A stream in the table of a play item: where it is, then what it is, after their lengths."""
    attribute = bytes([coding]) + attributes
    return bytes([len(entry)]) + entry + bytes([len(attribute)]) + attribute


def sub_path(
    *clips: tuple[bytes, int, int],
    kind: int = 3,
    repeat: int = 0,
    flags: int = 1 << 1,
    clock: int = 0,
    sync: tuple[int, int] = (0, 0),
    more: bytes = b"",
) -> bytes:
    """A sub-path that plays ``clips`` (their name, from when, to when): that of a pop-up menu (type
    3), once (``repeat``), a clip that nothing ties to another (``flags``: the condition 1 from the
    bit 1 on, and the bit 0 of a clip that has several angles, which ``more`` then lists).
    """
    body = bytes([0, kind]) + struct.pack(">HBB", repeat, 0, len(clips))
    for name, start, end in clips:
        item = name + b"M2TS" + struct.pack(">IBIIHI", flags, clock, start, end, *sync) + more
        body += struct.pack(">H", len(item)) + item
    return struct.pack(">I", len(body)) + body


def playlist_file(
    clip: str,
    marks: list[int],
    *,
    still_mode: int = 0,
    menu: bytes = b"",
    paths: Sequence[bytes] = (),
    declared: int | None = None,
) -> bytes:
    """A PlayList of one item: a video and an audio stream, a chapter mark at each time; then the
    IG stream ``menu`` in its table, and the sub-paths ``paths`` (as many as ``declared``, if it
    is given) after it.
    """
    streams = b"".join(
        stream_entry(bytes([1]) + struct.pack(">H", pid) + bytes(6), coding, attributes)
        for pid, coding, attributes in ((0x1011, 0x1B, b"\x61"), (0x1100, 0x81, b"\x31eng"))
    )
    stn = bytes(2) + bytes([1, 1, 0, 1 if menu else 0, 0, 0, 0]) + bytes(5) + streams + menu
    item = (
        clip.encode("ascii")
        + b"M2TS"
        + struct.pack(">HBII", 0x0001, 0, 0, 45_000 * 6)
        + bytes(8)
        + bytes([0x00, still_mode])
        + struct.pack(">H", 0)
        + struct.pack(">H", len(stn))
        + stn
    )
    count = len(paths) if declared is None else declared
    playlist = bytes(2) + struct.pack(">HH", 1, count) + struct.pack(">H", len(item)) + item
    playlist += b"".join(paths)
    app = bytes([0, 1, 0, 0]) + bytes(8) + struct.pack(">H", 0x4000)
    mark_list = struct.pack(">H", len(marks)) + b"".join(
        struct.pack(">BBHIHI", 0, 1, 0, time, 0xFFFF, 0) for time in marks
    )
    list_pos = 40 + 4 + len(app)
    mark_pos = list_pos + 4 + len(playlist)
    return (
        b"MPLS0200"
        + struct.pack(">III", list_pos, mark_pos, 0)
        + bytes(20)
        + struct.pack(">I", len(app))
        + app
        + struct.pack(">I", len(playlist))
        + playlist
        + struct.pack(">I", len(mark_list))
        + mark_list
    )


class TestPlayList:
    def test_items_streams_and_marks(self) -> None:
        playlist = bdparse.parse_mpls(playlist_file("00001", [0, 135_000]))
        (item,) = playlist["items"]
        assert (item["clip"], item["codec"], item["duration_s"]) == ("00001", "M2TS", 6.0)
        assert item["stn_counts"]["video"] == item["stn_counts"]["audio"] == 1
        assert [(s["kind"], s["pid"], s["coding"]) for s in item["streams"]] == [
            ("video", 0x1011, "0x1B"),
            ("audio", 0x1100, "0x81"),
        ]
        assert [mark["time"] for mark in playlist["marks"]] == [0, 135_000]
        assert playlist["playback_type"] == 1 and playlist["app_flags"] == "0x4000"
        consistent = ("playlist_length_consistent", "marks_length_consistent")
        assert all(playlist[key] for key in consistent) and item["stn_length_consistent"]

    def test_a_menu_holds_its_picture(self) -> None:
        playlist = bdparse.parse_mpls(playlist_file("00003", [0], still_mode=2))
        assert playlist["items"][0]["still_mode"] == 2

    def test_the_pop_up_menu_of_a_movie(self) -> None:
        """Named twice: a sub-path plays its clip, an entry of the table of the item points to it
        (type 2: the number of the sub-path, that of the clip in it, then the PID).
        """
        menu = stream_entry(bytes([2, 0, 0, 0x14, 0x00]) + bytes(4), 0x91, b"eng\x00")
        path = sub_path((b"00012", 27_000, 72_000))
        playlist = bdparse.parse_mpls(playlist_file("00001", [0], menu=menu, paths=[path]))
        (item,) = playlist["items"]
        video, sound, found = item["streams"]
        assert found == {
            "kind": "ig",
            "entry_type": 2,
            "subpath": 0,
            "subclip": 0,
            "pid": 0x1400,
            "coding": "0x91",
            "attr": b"eng\x00".hex(),
        }
        assert (video["entry_type"], video["pid"], sound["pid"]) == (1, 0x1011, 0x1100)
        assert "subpath" not in video and "subpath" not in sound  # they are in the clip itself
        assert playlist["subpaths"] == [
            {
                "type": 3,
                "repeat": False,
                "length_consistent": True,
                "items": [
                    {
                        "clip": "00012",
                        "codec": "M2TS",
                        "connection_condition": 1,
                        "several_clips": False,
                        "stc_id": 0,
                        "in_time": 27_000,
                        "out_time": 72_000,
                        "sync_item": 0,
                        "sync_pts": 0,
                    }
                ],
            }
        ]
        assert playlist["playlist_length_consistent"] and item["stn_length_consistent"]
        assert [mark["time"] for mark in playlist["marks"]] == [0]  # what follows is still read

    def test_every_field_of_a_sub_path(self) -> None:
        """Each with a value of its own, as the slide show of a disc may have them: played again
        and again, three clips that follow each other without a break, one of them with angles.
        """
        clips = [(b"00020", 1, 2), (b"00021", 3, 4), (b"00022", 5, 6)]
        angles = bytes([2, 0]) + b"00023M2TS" + bytes([7])  # length to skip, whatever it holds
        first = sub_path(
            *clips, kind=2, repeat=1, flags=5 << 1 | 1, clock=9, sync=(258, 66_051), more=angles
        )
        second = sub_path((b"00012", 27_000, 72_000))
        playlist = bdparse.parse_mpls(playlist_file("00001", [0], paths=[first, second]))
        show, menu = playlist["subpaths"]
        assert (show["type"], show["repeat"], show["length_consistent"]) == (2, True, True)
        assert [(i["clip"], i["in_time"], i["out_time"]) for i in show["items"]] == [
            ("00020", 1, 2),
            ("00021", 3, 4),
            ("00022", 5, 6),
        ]
        for found in show["items"]:
            assert (found["connection_condition"], found["several_clips"]) == (5, True)
            assert (found["stc_id"], found["sync_item"], found["sync_pts"]) == (9, 258, 66_051)
        assert (menu["type"], menu["items"][0]["clip"]) == (3, "00012")
        assert playlist["playlist_length_consistent"]

    def test_a_playlist_without_a_sub_path_has_an_empty_list(self) -> None:
        assert bdparse.parse_mpls(playlist_file("00001", [0]))["subpaths"] == []

    def test_a_length_that_is_not_that_of_the_sub_path_is_said(self) -> None:
        path = bytearray(sub_path((b"00012", 27_000, 72_000)))
        longer = struct.pack(">I", len(path) - 4 + 2) + bytes(path[4:]) + bytes(2)
        playlist = bdparse.parse_mpls(playlist_file("00001", [0], paths=[longer]))
        assert not playlist["subpaths"][0]["length_consistent"]
        assert playlist["subpaths"][0]["items"][0]["out_time"] == 72_000
        assert playlist["playlist_length_consistent"]  # that of the list holds both bytes

    def test_sub_paths_that_the_playlist_does_not_count_are_said(self) -> None:
        path = sub_path((b"00012", 27_000, 72_000))
        playlist = bdparse.parse_mpls(playlist_file("00001", [0], paths=[path], declared=0))
        assert playlist["subpaths"] == [] and not playlist["playlist_length_consistent"]

    def test_a_sub_path_cut_short_is_refused(self) -> None:
        cut = struct.pack(">I", 1 << 20) + sub_path((b"00012", 27_000, 72_000))[4:]
        with pytest.raises(ParseError, match="out of bounds"):
            bdparse.parse_mpls(playlist_file("00001", [0], paths=[cut]))


def clip_info_file(
    streams: list[tuple[int, bytes]], *, application: int = 1, without_cpi: bytes | None = None
) -> bytes:
    """A clip information file: one sequence, one program of ``streams`` (PID, then the coding
    type and the attributes of the stream), and an EP table of one entry for the PID 0x1011;
    or (``without_cpi``) an empty CPI section, and these bytes after it.
    """

    def section(body: bytes) -> bytes:
        return struct.pack(">I", len(body)) + body

    info = bytes(2) + bytes([1, application]) + bytes(4) + struct.pack(">II", 6_000, 2_000)
    sequence = bytes(1) + bytes([1]) + struct.pack(">IBB", 0, 1, 0)
    sequence += struct.pack(">HIII", 0x1001, 0, 27_000, 297_000)
    program = bytes(1) + bytes([1]) + struct.pack(">IHBB", 0, 0x0100, len(streams), 0)
    program += b"".join(struct.pack(">HB", pid, len(body)) + body for pid, body in streams)
    # EP table: type 1 (video), 1 coarse and 1 fine entry, which start 14 bytes after its base
    counts = (1 << 34 | 1 << 18 | 1).to_bytes(6, "big")
    table = bytes(1) + bytes([1]) + struct.pack(">H", 0x1011) + counts + struct.pack(">I", 14)
    table += struct.pack(">I", 12) + struct.pack(">II", 0, 0) + struct.pack(">I", 7 << 17 | 3)
    sections = [section(info), section(sequence), section(program)]
    positions = [40 + sum(len(part) for part in sections[:count]) for count in (1, 2, 3)]
    cpi = section(struct.pack(">H", 1) + table)
    return (
        b"HDMV0200"
        + struct.pack(">IIIII", *positions, 0, 0)
        + bytes(12)
        + b"".join(sections)
        + (cpi if without_cpi is None else section(b"") + without_cpi)
    )


class TestClipInformation:
    def test_sequences_programs_and_entry_points(self) -> None:
        clip = bdparse.parse_clpi(clip_info_file([(0x1011, b"\x1b\x61"), (0x1100, b"\x81\x31eng")]))
        assert clip["clip_info"]["source_packets"] == 2_000
        (sequence,) = clip["sequences"]
        (clock,) = sequence["stc"]
        assert (clock["pcr_pid"], clock["start_45k"], clock["dur_s"]) == ("0x1001", 27_000, 6.0)
        (program,) = clip["programs"]
        assert program["pmt_pid"] == "0x0100"
        assert program["streams"] == [
            {"pid": "0x1011", "coding": "0x1B", "attr": "61"},
            {"pid": "0x1100", "coding": "0x81", "attr": b"\x31eng".hex()},
        ]
        assert clip["cpi_type"] == 1
        (entries,) = clip["ep_map"]
        assert (entries["pid"], entries["ep_type"]) == ("0x1011", 1)
        assert (entries["coarse"], entries["fine"]) == ([(0, 0)], [7 << 17 | 3])

    def test_a_stream_entry_without_a_coding_type_is_refused(self) -> None:
        """As a run of zeroed bytes leaves it: a length of 0, where a traceback ended the
        diagnosis of a disc.
        """
        with pytest.raises(ParseError, match=r"stream 0x1100 .* empty entry"):
            bdparse.parse_clpi(clip_info_file([(0x1011, b"\x1b\x61"), (0x1100, b"")]))

    def test_a_truncated_file_is_refused(self) -> None:
        with pytest.raises(ParseError, match="out of bounds"):
            bdparse.parse_clpi(clip_info_file([(0x1011, b"\x1b\x61")])[:-2])

    @pytest.mark.parametrize("after", [b"", bytes(4), b"\x00\x01\x02\x03\x04"])
    def test_a_clip_read_whole_has_no_entry_point(self, after: bytes) -> None:
        """The clip of a pop-up menu: its CPI section is empty, and what comes after it is the
        next section, or nothing. The first two bytes of that one were taken for the type of an EP
        table, and the end of the file for a damage.
        """
        streams = [(0x1400, b"\x91eng\x00")]
        clip = bdparse.parse_clpi(clip_info_file(streams, application=5, without_cpi=after))
        assert clip["clip_info"]["application_type"] == 5
        assert clip["cpi_type"] == 0 and "ep_map" not in clip
        assert clip["programs"][0]["streams"] == [
            {"pid": "0x1400", "coding": "0x91", "attr": b"eng\x00".hex()}
        ]


def null_packets(count: int) -> bytes:
    """``count`` source packets of the null PID (0x1FFF), with growing arrival times."""
    return b"".join(
        struct.pack(">I", number * 100) + b"\x47\x1f\xff\x10" + bytes(184)
        for number in range(count)
    )


def source_packet(pid: int, payload: bytes, *, stuffed: bool = False) -> bytes:
    """A source packet that starts a unit of ``pid``: ``payload``, then bytes 0xFF to its end, or
    (``stuffed``) an adaptation field of stuffing bytes, then ``payload`` alone.
    """
    head = bytes(4) + bytes([0x47, 0x40 | pid >> 8, pid & 0xFF])
    if not stuffed:
        return head + b"\x10" + payload.ljust(184, b"\xff")
    field = bytes([0x00]) + b"\xff" * (182 - len(payload))  # its flags, then the stuffing
    return head + b"\x30" + bytes([len(field)]) + field + payload


def pat_section(pmt_pid: int, *, number: int = 1, network: str = "") -> bytes:
    """A PAT of one program, ``number``, whose PMT is on ``pmt_pid``; ``network``: whether it also
    has the program 0, ``"before"`` or ``"after"`` that one. That is no program: it names the PID
    of another table, that of the SIT on a disc.
    """
    programs = [(number, pmt_pid)]
    if network:
        programs.insert(0 if network == "before" else 1, (0, SIT_PID))
    body = bytes([0x00, 0x01, 0xC1, 0x00, 0x00])
    body += b"".join(struct.pack(">HH", each, 0xE000 | pid) for each, pid in programs)
    section = bytes([0x00, 0xB0, len(body) + 4]) + body
    return section + bdparse.crc32_mpeg2(section).to_bytes(4, "big")


#: PID of the SIT ("selection information") of a clip, and its first packet: a table of type
#: 0x7F, which is not one of the two that are read.
SIT_PID = 0x001F
SIT = source_packet(SIT_PID, b"\x00\x7f\xf0\x0f\xff\xff\xc1\x00\x00\xf0\x00" + bytes(8))
#: The tables of a menu's clip: its video, and its IG stream on the PID 0x1400.
TABLES = source_packet(0, b"\x00" + pat_section(0x0100)) + source_packet(
    0x0100, b"\x00" + pmt_section([(0x1B, 0x1011), (0x91, 0x1400)])
)


def ig_packet(segments: bytes, *, stamp: bool = True) -> bytes:
    """A packet of the IG stream that holds a whole PES packet: its header, with a PTS of 0
    unless ``stamp`` is false, then ``segments``.
    """
    stamps = b"\x21\x00\x01\x00\x01" if stamp else b""
    header = b"\x00\x00\x01\xbd\x00\x00\x80" + bytes([0x80 if stamp else 0x00, len(stamps)])
    return source_packet(0x1400, header + stamps + segments, stuffed=True)


def segment(kind: int, payload: bytes) -> bytes:
    return bytes([kind]) + struct.pack(">H", len(payload)) + payload


class TestClip:
    def read(self, tmp_path: Path, data: bytes) -> dict[str, Any]:
        path = tmp_path / "00002.m2ts"
        path.write_bytes(data)
        return bdparse.read_m2ts(path)

    def test_a_table_of_two_packets_is_read_whole(self, tmp_path: Path) -> None:
        """The table of a movie with many tracks runs into the next packet of its PID."""
        sounds = [(0x81, 0x1100 + number) for number in range(12)]
        subtitles = [(0x90, 0x1200 + number) for number in range(24)]
        data = b"\x00" + pmt_section([(0x1B, 0x1011), *sounds, *subtitles])
        assert 184 < len(data) <= 2 * 184
        first = source_packet(0x0100, data[:184])
        second = bytes(4) + b"\x47\x01\x00\x11" + data[184:].ljust(184, b"\xff")  # goes on
        tables = source_packet(0, b"\x00" + pat_section(0x0100)) + first + second
        info = self.read(tmp_path, tables)
        assert info["pmt"]["crc_ok"] and len(info["pmt"]["streams"]) == 37
        assert info["video_pid"] == "0x1011"

    def test_tables_and_segments_of_the_ig_stream(self, tmp_path: Path) -> None:
        palette = segment(0x14, bytes([0, 0]) + bytes([1, 16, 128, 128, 255]))
        info = self.read(tmp_path, TABLES + ig_packet(palette + segment(0x80, b"")))
        assert (info["pat_crc_ok"], info["pmt"]["crc_ok"], info["ig_pid"]) == (True, True, "0x1400")
        assert [(found["type"], found["pts"]) for found in info["ig_segments"]] == [
            (0x14, 0),
            (0x80, 0),
        ]
        assert bdparse.summarize_ig(info["ig_segments"])["palettes"] == [
            {"id": 0, "version": 0, "entries": 1, "max_index": 1}
        ]

    def test_a_pes_packet_without_a_time_stamp(self, tmp_path: Path) -> None:
        info = self.read(tmp_path, TABLES + ig_packet(segment(0x80, b""), stamp=False))
        assert [(found["type"], found["pts"]) for found in info["ig_segments"]] == [(0x80, None)]

    @pytest.mark.parametrize("pointer", [0xFF, 180])
    def test_a_table_that_its_packet_does_not_hold_is_refused(
        self, tmp_path: Path, pointer: int
    ) -> None:
        """A damaged pointer field sends the start of the table past the end of the packet, or
        close to it.
        """
        damaged = source_packet(0, bytes([pointer]) + pat_section(0x0100))
        with pytest.raises(ParseError, match=r"00002\.m2ts: PAT cut short"):
            self.read(tmp_path, damaged)
        pat = source_packet(0, b"\x00" + pat_section(0x0100))
        damaged = source_packet(0x0100, bytes([pointer]) + pmt_section([(0x1B, 0x1011)]))
        with pytest.raises(ParseError, match=r"00002\.m2ts: PMT cut short"):
            self.read(tmp_path, pat + damaged)

    @pytest.mark.parametrize("network", ["", "before", "after"])
    @pytest.mark.parametrize("number", [1, 256, 0xFFFF])
    def test_the_program_of_a_clip_is_not_its_program_0(
        self, tmp_path: Path, network: str, number: int
    ) -> None:
        """Where a program 0 comes before the only program, as in the clip of a pop-up menu, the
        PID of the SIT was taken for that of the PMT, and the SIT for a PMT that is not one ("not
        a PMT").
        """
        pat = source_packet(0, b"\x00" + pat_section(0x0100, number=number, network=network))
        pmt = source_packet(0x0100, b"\x00" + pmt_section([(0x1B, 0x1011), (0x91, 0x1400)]))
        for tables in (pat + SIT + pmt, pat + pmt + SIT, pat + pmt):
            info = self.read(tmp_path, tables + ig_packet(segment(0x80, b"")))
            assert info["pat_crc_ok"] and info["pmt"]["crc_ok"]
            assert (info["video_pid"], info["ig_pid"]) == ("0x1011", "0x1400")
            assert len(info["ig_segments"]) == 1

    def test_a_clip_without_a_program_has_no_streams(self, tmp_path: Path) -> None:
        """Its PAT only has the program 0, or none at all: it is read, and nothing is found."""
        for entries in (struct.pack(">HH", 0, 0xE000 | SIT_PID), b""):
            body = bytes([0x00, 0x01, 0xC1, 0x00, 0x00]) + entries
            section = bytes([0x00, 0xB0, len(body) + 4]) + body
            section += bdparse.crc32_mpeg2(section).to_bytes(4, "big")
            info = self.read(tmp_path, source_packet(0, b"\x00" + section) + SIT)
            assert info["pat_crc_ok"]
            assert (info["pmt"], info["video_pid"], info["ig_pid"]) == (None, None, None)

    @pytest.mark.parametrize(
        "start",
        [
            b"\x00\x00\x01\xbd\x00",  # cut before the flags of its header
            b"\x00\x00\x01\xbd\x00\x00\x80\x80\x05\x21\x00",  # cut in its time stamp
            b"\x00\x00\x01\xbd\x00\x00\x80\xc0\x0a\x31\x00\x01\x00\x01\x11\x00",  # in the second
        ],
        ids=["before its flags", "in its PTS", "in its DTS"],
    )
    def test_a_pes_header_that_its_packet_does_not_hold_is_refused(
        self, tmp_path: Path, start: bytes
    ) -> None:
        with pytest.raises(ParseError, match="PES header of the IG stream cut short"):
            self.read(tmp_path, TABLES + source_packet(0x1400, start, stuffed=True))

    @pytest.mark.parametrize(
        ("kind", "payload", "named"),
        [(0x14, b"\x00", "palette"), (0x15, b"\x00\x01\x00", "object")],
        ids=["palette", "object"],
    )
    def test_a_palette_or_an_object_cut_before_its_content_is_refused(
        self, tmp_path: Path, kind: int, payload: bytes, named: str
    ) -> None:
        info = self.read(tmp_path, TABLES + ig_packet(segment(kind, payload)))
        with pytest.raises(ParseError, match=f"{named} segment cut short"):
            bdparse.summarize_ig(info["ig_segments"])


def button_entry(number: int, digit: int, x: int, commands: list[bdparse.Command]) -> bytes:
    """A button overlap group of one button, 300 pixels down, whose arrows all lead to itself."""
    button = struct.pack(">HHBHH4H", number, digit, 0, x, 300, *[number] * 4)
    button += struct.pack(">HHB", 3 * number, 3 * number, 0)  # its normal picture, no animation
    button += struct.pack(">BHHB", 0xFF, 3 * number + 1, 3 * number + 1, 0)  # no sound
    button += struct.pack(">BHH", 0xFF, 3 * number + 2, 3 * number + 2)
    button += struct.pack(">H", len(commands))
    button += b"".join(struct.pack(">III", *command) for command in commands)
    return struct.pack(">HB", number, 1) + button


def composition(model: int, page: bytes) -> bytes:
    """The composition of a menu of 1920 x 1080 at 23.976: ``model``, the bit of a stream that is
    read before the movie (0x80) and that of a menu that waits for the pop-up key (0x40).

    Only a menu multiplexed with its picture says when it ends: a stream that is read before has
    no such time.
    """
    ends = b"" if model & 0x80 else b"\x00\x00\x01\x5f\x90" + b"\x00\x00\x02\xbf\x20"
    body = bytes([model]) + ends + b"\x00\x00\x00" + b"\x01" + page  # no time-out, one page
    head = struct.pack(">HHBHBB", 1920, 1080, 1 << 4, 0, 0x80, 0xC0)
    return head + len(body).to_bytes(3, "big") + body


class TestComposition:
    #: A page of two buttons: page 0, no key forbidden, no effect, the second button selected.
    PAGE = (
        bytes(2) + bytes(8) + bytes(4) + bytes([0]) + struct.pack(">HHBB", 1, 0xFFFF, 0, 2)
        + button_entry(0, 1, 100, [(JUMP_TITLE, 1, 0)]) + button_entry(1, 0xFFFF, 500, [])
    )  # fmt: skip

    @pytest.mark.parametrize(
        ("model", "stream", "interface"),
        [
            (0x00, "multiplexed", "always_on"),
            (0x40, "multiplexed", "popup"),
            (0x80, "out_of_mux", "always_on"),
            (0xC0, "out_of_mux", "popup"),
        ],
    )
    def test_the_same_page_is_read_after_every_model(
        self, model: int, stream: str, interface: str
    ) -> None:
        found = bdparse.parse_ics(composition(model, self.PAGE))
        assert (found["stream_model"], found["user_interface_model"]) == (stream, interface)
        assert (found["width"], found["height"], found["frame_rate_code"]) == (1920, 1080, 1)
        assert found["composition_state"] == "epoch_start"
        assert found["first_in_seq"] and found["last_in_seq"]
        assert found["data_length_consistent"] and found["fully_consumed"]
        assert found["user_timeout_duration"] == 0
        ends = (found.get("composition_timeout_pts"), found.get("selection_timeout_pts"))
        assert ends == ((None, None) if model & 0x80 else (90_000, 180_000))
        (page,) = found["pages"]
        assert (page["uo_mask"], page["default_selected"]) == ("0" * 16, 1)
        first, second = (button for group in page["bogs"] for button in group["buttons"])
        assert (first["numeric"], first["x"], first["y"]) == (1, 100, 300)
        assert first["commands"] == [(JUMP_TITLE, 1, 0)]
        assert (second["numeric"], second["commands"]) == (0xFFFF, [])
        assert second["activated"]["start"] == 5


class Stop(Exception):
    pass


class TestReadingProgress:
    """A whole disc takes minutes to read: the reading tells how far it is, and can stop."""

    @pytest.fixture(autouse=True)
    def small_steps(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(bdparse, "PROGRESS_PACKETS", 4)

    def test_a_clip_reports_the_bytes_read(self, tmp_path: Path) -> None:
        path = tmp_path / "00001.m2ts"
        path.write_bytes(null_packets(10))
        reports: list[int] = []
        info = bdparse.read_m2ts(path, progress=reports.append)
        assert reports == [0, 4 * 192, 8 * 192, 10 * 192]
        assert (info["source_packets"], info["sync_errors"], info["aligned"]) == (10, 0, True)
        assert info["pid_packets"] == {"0x1FFF": 10}

    def test_a_report_can_stop_the_reading(self, tmp_path: Path) -> None:
        path = tmp_path / "00001.m2ts"
        path.write_bytes(null_packets(10))

        def stop(read: int) -> None:
            if read:
                raise Stop

        with pytest.raises(Stop):
            bdparse.read_m2ts(path, progress=stop)
        path.unlink()  # closed (Windows refuses to remove an open file)

    def test_a_disc_reports_the_bytes_of_all_its_clips(self, tmp_path: Path) -> None:
        bdmv = tmp_path / "BDMV"
        for folder in ("STREAM", "BACKUP"):
            (bdmv / folder).mkdir(parents=True)
        for name, data in (
            ("index.bdmv", index_file([(0, 0)])),
            ("MovieObject.bdmv", movie_object_file([[(PLAY_PL, 1, 0)]])),
        ):
            (bdmv / name).write_bytes(data)
            (bdmv / "BACKUP" / name).write_bytes(data)
        (bdmv / "STREAM" / "00001.m2ts").write_bytes(null_packets(6))
        (bdmv / "STREAM" / "00002.m2ts").write_bytes(null_packets(3))
        reports: list[tuple[int, int]] = []
        disc = bdparse.read_disc(
            tmp_path, progress=lambda read, total: reports.append((read, total))
        )
        total = 9 * 192
        # first clip: start, 4 packets, end; second clip: start, end
        assert reports == [(0, total), (768, total), (1152, total), (1152, total), (total, total)]
        assert sorted(disc["streams"]) == ["00001", "00002"]
        assert disc["backup_identical"] == {"index.bdmv": True, "MovieObject.bdmv": True}
