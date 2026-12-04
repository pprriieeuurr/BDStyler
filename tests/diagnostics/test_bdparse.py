"""The independent BDMV reader: bounds, HDMV commands, checksums, run-length encoding, files.

The files and commands are written here byte by byte, from the descriptions of the formats: the
reader is a judge, it must not be checked against the code it judges (``bdmvkit``). The whole
reader also runs on real discs: ``tests/integration/test_disc_pipeline.py``.
"""

from __future__ import annotations

import struct
from pathlib import Path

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


def playlist_file(clip: str, marks: list[int], *, still_mode: int = 0) -> bytes:
    """A PlayList of one item: a video and an audio stream, a chapter mark at each time."""
    streams = b""
    for pid, coding, attributes in ((0x1011, 0x1B, b"\x61"), (0x1100, 0x81, b"\x31eng")):
        entry = bytes([1]) + struct.pack(">H", pid) + bytes(6)
        attribute = bytes([coding]) + attributes
        streams += bytes([len(entry)]) + entry + bytes([len(attribute)]) + attribute
    stn = bytes(2) + bytes([1, 1, 0, 0, 0, 0, 0]) + bytes(5) + streams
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
    playlist = bytes(2) + struct.pack(">HH", 1, 0) + struct.pack(">H", len(item)) + item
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


def null_packets(count: int) -> bytes:
    """``count`` source packets of the null PID (0x1FFF), with growing arrival times."""
    return b"".join(
        struct.pack(">I", number * 100) + b"\x47\x1f\xff\x10" + bytes(184)
        for number in range(count)
    )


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
