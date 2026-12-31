"""Independent BDMV reader: index, MovieObject (+ HDMV disassembler), MPLS, CLPI, M2TS, IG stream.

Written from the public descriptions (community wiki ``lw/BluRay``) and the reading order of
libbluray (``mpls_parse.c``, ``mobj_parse.c``, ``index_parse.c``), **without reusing the code of
bdmvkit nor of BDStyler's writer**: a judge external to the generator (see the package). The
HDMV enumerations (groups, options) come from ``hdmv_insn.h`` of libbluray 1.5.0. Standard
library only; all values are big-endian.

The results are plain dictionaries, close to the structures of the files, so that a report can
show them as they are (``json.dumps``).
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

#: An HDMV command: instruction word, destination and source operands.
Command = tuple[int, int, int]
#: Source packets read between two reports of a clip's reading (about 12 MB).
PROGRESS_PACKETS = 1 << 16


class ParseError(Exception):
    """A file of the disc does not have the structure it should have."""


class Reader:
    """Big-endian reading of a byte string, refusing to read past its end."""

    def __init__(self, data: bytes, pos: int = 0) -> None:
        self.data = data
        self.pos = pos

    def _take(self, count: int) -> bytes:
        if count < 0 or self.pos + count > len(self.data):
            raise ParseError(
                f"read out of bounds: {count} bytes at {self.pos} (size {len(self.data)})"
            )
        chunk = self.data[self.pos : self.pos + count]
        self.pos += count
        return chunk

    def u8(self) -> int:
        return self._take(1)[0]

    def u16(self) -> int:
        return int.from_bytes(self._take(2), "big")

    def u32(self) -> int:
        return int.from_bytes(self._take(4), "big")

    def raw(self, count: int) -> bytes:
        return self._take(count)

    def skip(self, count: int) -> None:
        self._take(count)

    def seek(self, pos: int) -> None:
        if not 0 <= pos <= len(self.data):
            raise ParseError(f"seek out of bounds: {pos} (size {len(self.data)})")
        self.pos = pos


def _check_magic(reader: Reader, expected: bytes) -> str:
    """Reads the signature and the version (``"0200"``…) at the start of a file."""
    magic, version = reader.raw(4), reader.raw(4)
    if magic != expected:
        raise ParseError(f"signature {magic!r} instead of {expected!r}")
    return version.decode("ascii", "replace")


# --------------------------------------------------------------------------- #
# index.bdmv
# --------------------------------------------------------------------------- #
def parse_index(data: bytes) -> dict[str, Any]:
    reader = Reader(data)
    version = _check_magic(reader, b"INDX")
    indexes_start, ext_start = reader.u32(), reader.u32()
    reader.skip(24)
    app_len = reader.u32()
    app = reader.raw(app_len)
    out: dict[str, Any] = {
        "version": version,
        "indexes_start": indexes_start,
        "ext_start": ext_start,
        "app_info": {
            "length": app_len,
            "flags": app[0] if app else None,
            "video_format": app[1] >> 4 if len(app) > 1 else None,
            "frame_rate": app[1] & 15 if len(app) > 1 else None,
        },
    }
    reader.seek(indexes_start)
    length = reader.u32()
    end = reader.pos + length

    def entry(is_title: bool) -> dict[str, Any]:
        word = reader.u32()
        kind = word >> 30
        item: dict[str, Any] = {"object_type": {1: "HDMV", 2: "BD-J"}.get(kind, f"?{kind}")}
        if is_title:
            item["access_type"] = (word >> 28) & 3
        if kind == 1:
            flags, reference = reader.u16(), reader.u16()
            reader.skip(4)
            playback = "interactive" if (flags >> 14) == 1 else "movie"
            item.update(playback=playback, movie_object=reference)
        elif kind == 2:
            flags = reader.u16()
            item.update(
                playback="interactive" if (flags >> 14) == 1 else "movie",
                bdjo=reader.raw(5).decode("ascii", "replace"),
            )
            reader.skip(1)
        else:
            reader.skip(8)
        return item

    out["first_playback"] = entry(False)
    out["top_menu"] = entry(False)
    count = reader.u16()
    out["titles"] = [entry(True) for _ in range(count)]
    out["length_field_consistent"] = reader.pos == end
    out["file_size_consistent"] = (end == len(data)) if ext_start == 0 else True
    return out


# --------------------------------------------------------------------------- #
# MovieObject.bdmv and the HDMV commands
# --------------------------------------------------------------------------- #
BRANCH = {
    0: {0: "NOP", 1: "GOTO", 2: "BREAK"},
    1: {0: "JUMP_OBJECT", 1: "JUMP_TITLE", 2: "CALL_OBJECT", 3: "CALL_TITLE", 4: "RESUME"},
    2: {
        0: "PLAY_PL",
        1: "PLAY_PL_PI",
        2: "PLAY_PL_PM",
        3: "TERMINATE_PL",
        4: "LINK_PI",
        5: "LINK_MK",
    },
}
COMPARE = {1: "&", 2: "==", 3: "!=", 4: ">=", 5: ">", 6: "<=", 7: "<"}
SET = {
    0: {
        1: "MOVE", 2: "SWAP", 3: "ADD", 4: "SUB", 5: "MUL", 6: "DIV", 7: "MOD", 8: "RND",
        9: "AND", 10: "OR", 11: "XOR", 12: "BITSET", 13: "BITCLR", 14: "SHL", 15: "SHR",
    },
    1: {
        1: "SET_STREAM", 2: "SET_NV_TIMER", 3: "SET_BUTTON_PAGE", 4: "ENABLE_BUTTON",
        5: "DISABLE_BUTTON", 6: "SET_SEC_STREAM", 7: "POPUP_OFF", 8: "STILL_ON", 9: "STILL_OFF",
    },
}  # fmt: skip


@dataclass(frozen=True, slots=True)
class Instruction:
    """The fields of an instruction word (``hdmv_insn.h``)."""

    operand_count: int
    group: int  # 0 branch, 1 compare, 2 set
    sub_group: int
    immediate_dst: bool
    immediate_src: bool
    branch_option: int
    compare_option: int
    set_option: int

    @classmethod
    def decode(cls, word: int) -> Instruction:
        return cls(
            operand_count=word >> 29,
            group=(word >> 27) & 3,
            sub_group=(word >> 24) & 7,
            immediate_dst=bool((word >> 23) & 1),
            immediate_src=bool((word >> 22) & 1),
            branch_option=(word >> 16) & 15,
            compare_option=(word >> 8) & 15,
            set_option=word & 31,
        )

    @property
    def name(self) -> str:
        """``JUMP_TITLE``, ``PLAY_PL_PM``, ``SET_STREAM``… (``IF`` for a comparison)."""
        if self.group == 0:
            names = BRANCH.get(self.sub_group, {})
            return names.get(self.branch_option, f"BRANCH?{self.sub_group}/{self.branch_option}")
        if self.group == 1:
            return "IF"
        if self.group == 2:
            names = SET.get(self.sub_group, {})
            return names.get(self.set_option, f"SET?{self.sub_group}/{self.set_option}")
        return f"GROUP?{self.group}"


@dataclass(frozen=True, slots=True)
class StreamSetting:
    """What a ``SET_STREAM`` command changes, as libbluray executes it (``hdmv_vm.c``).

    The audio and subtitle stream numbers change only when their flag is set; the subtitle
    display flag is set by *every* ``SET_STREAM``, so one that only chooses the audio also hides
    the subtitles.
    """

    audio: int | None  # primary audio stream number, None if unchanged
    subtitle: int | None  # PG stream number, None if unchanged
    subtitle_shown: bool  # PG display flag


def stream_setting(command: Command) -> StreamSetting | None:
    """The settings of a ``SET_STREAM`` with an immediate operand; ``None`` for anything else."""
    name, dst, _src = immediate_operands(command)
    if name != "SET_STREAM" or dst is None:
        return None
    return StreamSetting(
        audio=(dst >> 16) & 0xFFF if dst & 0x80000000 else None,
        subtitle=dst & 0xFFF if dst & 0x8000 else None,
        subtitle_shown=bool(dst & 0x4000),
    )


def immediate_operands(command: Command) -> tuple[str, int | None, int | None]:
    """Name of the command and its immediate operands (``None`` for a register, and for one that the
    command does not say it has: a player does not look at it).
    """
    word, dst, src = command
    instruction = Instruction.decode(word)
    return (
        instruction.name,
        dst if instruction.immediate_dst and instruction.operand_count > 0 else None,
        src if instruction.immediate_src and instruction.operand_count > 1 else None,
    )


def disasm(command: Command) -> str:
    """A readable line for an HDMV command."""
    word, dst, src = command
    instruction = Instruction.decode(word)

    def operand(value: int, immediate: bool) -> str:
        if immediate:
            return f"#{value}"
        return f"PSR[{value & 0x7F}]" if value & 0x80000000 else f"GPR[{value}]"

    first = operand(dst, instruction.immediate_dst)
    second = operand(src, instruction.immediate_src)
    name = instruction.name
    if instruction.group == 0:
        arguments = [first, second][: instruction.operand_count]
        return f"{name} {', '.join(arguments)}".strip()
    if instruction.group == 1:
        sign = COMPARE.get(instruction.compare_option, "?")
        return f"IF {first} {sign} {second}  (the next command is conditional)"
    if instruction.group == 2:
        if name == "SET_STREAM":

            def number(value: int) -> str:  # the number, or the register that holds it
                return str(value) if instruction.immediate_dst else f"GPR[{value}]"

            parts = []
            if dst & 0x80000000:
                parts.append(f"audio={number((dst >> 16) & 0xFFF)}")
            if dst & 0x8000:
                parts.append(f"pg={number(dst & 0xFFF)}")
            parts.append(f"pg_displayed={bool(dst & 0x4000)}")
            return f"SET_STREAM {' '.join(parts)}   [dst=0x{dst:08X} src=0x{src:08X}]"
        if name == "SET_BUTTON_PAGE":
            return f"SET_BUTTON_PAGE dst=0x{dst:08X} (bit31 = valid button, button={dst & 0xFFFF})"
        arguments = [first, second][: instruction.operand_count]
        return f"{name} {', '.join(arguments)}".strip()
    return f"{name} 0x{word:08X} {dst:#x} {src:#x}"


def parse_mobj(data: bytes) -> dict[str, Any]:
    reader = Reader(data)
    version = _check_magic(reader, b"MOBJ")
    ext_start = reader.u32()
    reader.skip(28)
    length = reader.u32()
    start = reader.pos
    reader.skip(4)
    count = reader.u16()
    objects = []
    for _ in range(count):
        flags, size = reader.u16(), reader.u16()
        commands = [(reader.u32(), reader.u32(), reader.u32()) for _ in range(size)]
        objects.append(
            {
                "resume_intention": bool(flags & 0x8000),
                "menu_call_mask": bool(flags & 0x4000),
                "title_search_mask": bool(flags & 0x2000),
                "commands": commands,
                "asm": [disasm(command) for command in commands],
            }
        )
    return {
        "version": version,
        "ext_start": ext_start,
        "objects": objects,
        "length_field_consistent": reader.pos - start == length,
    }


# --------------------------------------------------------------------------- #
# MPLS
# --------------------------------------------------------------------------- #
STREAM_KINDS = ("video", "audio", "pg", "ig", "sec_audio", "sec_video", "pip_pg")


def _parse_subpaths(reader: Reader, count: int) -> list[dict[str, Any]]:
    """The sub-paths of a PlayList: clips that a player reads besides those of its play items."""
    paths = []
    for _ in range(count):
        path_len = reader.u32()
        path_end = reader.pos + path_len
        reader.skip(1)
        path_type = reader.u8()
        repeat = bool(reader.u16() & 1)
        reader.skip(1)
        path: dict[str, Any] = {"type": path_type, "repeat": repeat, "items": []}
        for _ in range(reader.u8()):
            item_len = reader.u16()
            item_end = reader.pos + item_len
            clip = reader.raw(5).decode("ascii", "replace")
            codec = reader.raw(4).decode("ascii", "replace")
            flags = reader.u32()
            path["items"].append(
                {
                    "clip": clip,
                    "codec": codec,
                    "connection_condition": (flags >> 1) & 15,
                    "several_clips": bool(flags & 1),
                    "stc_id": reader.u8(),
                    "in_time": reader.u32(),
                    "out_time": reader.u32(),
                    "sync_item": reader.u16(),
                    "sync_pts": reader.u32(),
                }
            )
            reader.seek(item_end)
        path["length_consistent"] = reader.pos == path_end
        reader.seek(path_end)
        paths.append(path)
    return paths


def parse_mpls(data: bytes) -> dict[str, Any]:
    reader = Reader(data)
    version = _check_magic(reader, b"MPLS")
    list_pos, mark_pos, ext_pos = reader.u32(), reader.u32(), reader.u32()
    reader.skip(20)
    out: dict[str, Any] = {
        "version": version,
        "list_pos": list_pos,
        "mark_pos": mark_pos,
        "ext_pos": ext_pos,
    }
    # AppInfoPlayList
    app_len = reader.u32()
    app_end = reader.pos + app_len
    reader.skip(1)
    out["playback_type"] = reader.u8()
    reader.skip(2)
    out["uo_mask"] = reader.raw(8).hex()
    out["app_flags"] = f"0x{reader.u16():04X}"
    reader.seek(app_end)
    # PlayList
    reader.seek(list_pos)
    list_len = reader.u32()
    list_end = reader.pos + list_len
    reader.skip(2)
    item_count, out["n_subpaths"] = reader.u16(), reader.u16()
    items = []
    for _ in range(item_count):
        item_len = reader.u16()
        item_end = reader.pos + item_len
        clip = reader.raw(5).decode("ascii", "replace")
        codec = reader.raw(4).decode("ascii", "replace")
        flags = reader.u16()
        stc = reader.u8()
        time_in, time_out = reader.u32(), reader.u32()
        uo_mask = reader.raw(8).hex()
        random_access = reader.u8() >> 7
        still_mode = reader.u8()
        still_time = reader.u16()
        item: dict[str, Any] = {
            "clip": clip,
            "codec": codec,
            "is_multi_angle": (flags >> 4) & 1,
            "connection_condition": flags & 15,
            "stc_id": stc,
            "in_time": time_in,
            "out_time": time_out,
            "duration_s": (time_out - time_in) / 45000,
            "uo_mask": uo_mask,
            "random_access": random_access,
            "still_mode": still_mode,
            "still_time": still_time,
        }
        # STN table
        stn_len = reader.u16()
        stn_end = reader.pos + stn_len
        reader.skip(2)
        counts = [reader.u8() for _ in range(len(STREAM_KINDS))]
        reader.skip(5)
        item["stn_counts"] = dict(zip(STREAM_KINDS, counts, strict=True))
        streams = []
        for kind, count in zip(STREAM_KINDS, counts, strict=True):
            for _ in range(count):
                entry_len = reader.u8()
                entry_end = reader.pos + entry_len
                entry_type = reader.u8()
                # 2: a stream of the clip of a sub-path, which the entry names before the PID
                place = {"subpath": reader.u8(), "subclip": reader.u8()} if entry_type == 2 else {}
                pid = reader.u16() if entry_type in (1, 2) else None
                reader.seek(entry_end)
                attr_len = reader.u8()
                attr_end = reader.pos + attr_len
                coding = reader.u8()
                attributes = reader.raw(attr_end - reader.pos)
                streams.append(
                    {
                        "kind": kind,
                        "entry_type": entry_type,
                        "pid": pid,
                        "coding": f"0x{coding:02X}",
                        "attr": attributes.hex(),
                        **place,
                    }
                )
        item["streams"] = streams
        item["stn_length_consistent"] = reader.pos == stn_end
        reader.seek(item_end)
        items.append(item)
    out["items"] = items
    out["subpaths"] = _parse_subpaths(reader, out["n_subpaths"])
    out["playlist_length_consistent"] = reader.pos == list_end
    # PlayListMark
    reader.seek(mark_pos)
    marks_len = reader.u32()
    marks_end = reader.pos + marks_len
    marks = []
    for _ in range(reader.u16()):
        reader.skip(1)
        mark_type, item_ref, time = reader.u8(), reader.u16(), reader.u32()
        es_pid, duration = reader.u16(), reader.u32()
        marks.append(
            {
                "type": mark_type,
                "item": item_ref,
                "time": time,
                "es_pid": f"0x{es_pid:04X}",
                "duration": duration,
            }
        )
    out["marks"] = marks
    out["marks_length_consistent"] = reader.pos == marks_end
    return out


# --------------------------------------------------------------------------- #
# CLPI
# --------------------------------------------------------------------------- #
def parse_clpi(data: bytes) -> dict[str, Any]:
    reader = Reader(data)
    version = _check_magic(reader, b"HDMV")
    seq_pos, prog_pos, cpi_pos = reader.u32(), reader.u32(), reader.u32()
    mark_pos, ext_pos = reader.u32(), reader.u32()
    out: dict[str, Any] = {
        "version": version,
        "seq_pos": seq_pos,
        "prog_pos": prog_pos,
        "cpi_pos": cpi_pos,
        "mark_pos": mark_pos,
        "ext_pos": ext_pos,
    }
    reader.seek(40)
    info_len = reader.u32()
    info_end = reader.pos + info_len
    reader.skip(2)
    stream_type, app_type = reader.u8(), reader.u8()
    reader.skip(4)
    out["clip_info"] = {
        "clip_stream_type": stream_type,
        "application_type": app_type,
        "ts_recording_rate": reader.u32(),
        "source_packets": reader.u32(),
    }
    reader.seek(info_end)
    # SequenceInfo
    reader.seek(seq_pos)
    reader.skip(5)
    sequences = []
    for _ in range(reader.u8()):
        spn_atc = reader.u32()
        stc_count, _offset = reader.u8(), reader.u8()
        stcs = []
        for _ in range(stc_count):
            pcr_pid, spn, start, end = reader.u16(), reader.u32(), reader.u32(), reader.u32()
            stcs.append(
                {
                    "pcr_pid": f"0x{pcr_pid:04X}",
                    "spn_start": spn,
                    "start_45k": start,
                    "end_45k": end,
                    "dur_s": (end - start) / 45000,
                }
            )
        sequences.append({"spn_atc_start": spn_atc, "stc": stcs})
    out["sequences"] = sequences
    # ProgramInfo
    reader.seek(prog_pos)
    reader.skip(5)
    programs = []
    for _ in range(reader.u8()):
        spn, pmt_pid = reader.u32(), reader.u16()
        stream_count, _groups = reader.u8(), reader.u8()
        streams = []
        for _ in range(stream_count):
            pid = reader.u16()
            body = reader.raw(reader.u8())
            if not body:  # its first byte is the coding type
                raise ParseError(f"stream 0x{pid:04X} of the program information: empty entry")
            streams.append(
                {"pid": f"0x{pid:04X}", "coding": f"0x{body[0]:02X}", "attr": body[1:].hex()}
            )
        programs.append({"spn_start": spn, "pmt_pid": f"0x{pmt_pid:04X}", "streams": streams})
    out["programs"] = programs
    # CPI / EP_map
    reader.seek(cpi_pos)
    cpi_len = reader.u32()  # 0: a clip that is read from its start to its end has no CPI
    cpi_type = reader.u16() & 0xF if cpi_len else 0
    out["cpi_type"] = cpi_type
    if cpi_type == 1:
        ep_base = reader.pos
        reader.skip(1)
        heads = []
        for _ in range(reader.u8()):
            pid = reader.u16()
            word = int.from_bytes(reader.raw(6), "big")
            heads.append(
                (pid, (word >> 34) & 0xF, (word >> 18) & 0xFFFF, word & 0x3FFFF, reader.u32())
            )
        maps = []
        for pid, ep_type, coarse_count, fine_count, start in heads:
            reader.seek(ep_base + start)
            fine_start = reader.u32()
            coarse = [(reader.u32(), reader.u32()) for _ in range(coarse_count)]
            reader.seek(ep_base + start + fine_start)
            fine = [reader.u32() for _ in range(fine_count)]
            maps.append(
                {
                    "pid": f"0x{pid:04X}",
                    "ep_type": ep_type,
                    "n_coarse": coarse_count,
                    "n_fine": fine_count,
                    "coarse": coarse,
                    "fine": fine,
                }
            )
        out["ep_map"] = maps
    return out


# --------------------------------------------------------------------------- #
# M2TS
# --------------------------------------------------------------------------- #
def crc32_mpeg2(data: bytes) -> int:
    """CRC-32/MPEG-2 of the PSI sections (PAT, PMT)."""
    crc = 0xFFFFFFFF
    for byte in data:
        crc ^= byte << 24
        for _ in range(8):
            crc = (
                ((crc << 1) ^ 0x04C11DB7) & 0xFFFFFFFF
                if crc & 0x80000000
                else (crc << 1) & 0xFFFFFFFF
            )
    return crc


def pts_value(field: bytes) -> int:
    """The 33 bits of a PTS or DTS field of a PES header (5 bytes)."""
    return (
        ((field[0] >> 1) & 7) << 30
        | field[1] << 22
        | (field[2] >> 1) << 15
        | field[3] << 7
        | field[4] >> 1
    )


#: Bytes of a PAT or a PMT up to what is read of them without a look at their length: the
#: program of a PAT, the length of the descriptors of a PMT.
_PSI_HEAD = 12


def _psi_section(payload: bytes, table: str) -> bytes:
    """The section that starts in the payload of a packet, after its pointer field.

    Raises :class:`ParseError` if the packet does not hold its first :data:`_PSI_HEAD` bytes.
    """
    section = payload[1 + payload[0] :] if payload else b""
    if len(section) < _PSI_HEAD:
        raise ParseError(f"{table} cut short: {len(section)} bytes of it in its packet")
    return section


def _program_pid(entries: bytes) -> int | None:
    """PID of the PMT, from the entries of a PAT: that of its first program. Program 0 is none:
    it names the PID of another table (the SIT of the clips of most discs).
    """
    for at in range(0, len(entries) - 3, 4):
        if entries[at] or entries[at + 1]:
            return (entries[at + 2] & 0x1F) << 8 | entries[at + 3]
    return None


def parse_pmt(section: bytes) -> dict[str, Any]:
    if not section or section[0] != 2:
        raise ParseError("not a PMT")
    if len(section) < _PSI_HEAD:
        raise ParseError(f"PMT cut short: {len(section)} bytes")
    length = ((section[1] & 0xF) << 8) | section[2]
    body = section[: 3 + length]
    crc_ok = crc32_mpeg2(body[:-4]) == int.from_bytes(body[-4:], "big")
    pcr_pid = ((section[8] & 0x1F) << 8) | section[9]
    info_len = ((section[10] & 0xF) << 8) | section[11]
    pos = 12 + info_len
    streams = []
    while pos < len(body) - 4:
        stream_type = body[pos]
        pid = ((body[pos + 1] & 0x1F) << 8) | body[pos + 2]
        es_len = ((body[pos + 3] & 0xF) << 8) | body[pos + 4]
        streams.append(
            {
                "type": f"0x{stream_type:02X}",
                "pid": f"0x{pid:04X}",
                "descriptors": body[pos + 5 : pos + 5 + es_len].hex(),
            }
        )
        pos += 5 + es_len
    return {"pcr_pid": f"0x{pcr_pid:04X}", "streams": streams, "crc_ok": crc_ok}


def rle_runs(data: bytes) -> list[tuple[int, int] | None]:
    """The runs of a graphics object (RLE): ``(length, color)``, ``None`` at the end of a line."""
    runs: list[tuple[int, int] | None] = []
    pos = 0
    try:
        while pos < len(data):
            byte = data[pos]
            pos += 1
            if byte:
                runs.append((1, byte))
                continue
            flag = data[pos]
            pos += 1
            if flag == 0:
                runs.append(None)
                continue
            top = flag & 0xC0
            if top == 0x00:
                runs.append((flag & 0x3F, 0))
            elif top == 0x40:
                runs.append((((flag & 0x3F) << 8) | data[pos], 0))
                pos += 1
            elif top == 0x80:
                runs.append((flag & 0x3F, data[pos]))
                pos += 1
            else:
                runs.append((((flag & 0x3F) << 8) | data[pos], data[pos + 1]))
                pos += 2
    except IndexError as error:
        raise ParseError(f"RLE cut in the middle of a code, at byte {pos}") from error
    return runs


def rle_decode(data: bytes, width: int, height: int) -> dict[str, Any]:
    """Decodes the RLE of an object; checks the width of each line and the number of lines."""
    lines = line_len = pixels = 0
    problems: list[str] = []
    colors: Counter[int] = Counter()
    try:
        runs = rle_runs(data)
    except ParseError as error:
        runs, problems = [], [str(error)]
    for run in runs:
        if run is None:
            if line_len != width:
                problems.append(f"line {lines}: {line_len} px instead of {width}")
            lines += 1
            line_len = 0
            continue
        length, color = run
        line_len += length
        pixels += length
        colors[color] += length
    return {
        "lines": lines,
        "pixels": pixels,
        "expected_pixels": width * height,
        "colors_used": len(colors),
        "problems": problems[:5],
        "ok": lines == height and not problems,
    }


def parse_ics(payload: bytes) -> dict[str, Any]:
    """Interactive Composition Segment: the pages, their buttons, neighbors and commands."""
    reader = Reader(payload)
    out: dict[str, Any] = {
        "width": reader.u16(),
        "height": reader.u16(),
        "frame_rate_code": reader.u8() >> 4,
        "composition_number": reader.u16(),
    }
    state = reader.u8()
    out["composition_state"] = {0x00: "normal", 0x40: "acquisition", 0x80: "epoch_start"}.get(
        state, f"0x{state:02X}"
    )
    sequence = reader.u8()
    out["first_in_seq"], out["last_in_seq"] = bool(sequence & 0x80), bool(sequence & 0x40)
    data_len = int.from_bytes(reader.raw(3), "big")
    out["data_length"] = data_len
    out["data_length_consistent"] = data_len == len(payload) - reader.pos
    first = reader.u8()
    out["stream_model"] = "out_of_mux" if first & 0x80 else "multiplexed"
    out["user_interface_model"] = "popup" if first & 0x40 else "always_on"
    if not first & 0x80:
        out["composition_timeout_pts"] = int.from_bytes(reader.raw(5), "big") & 0x1FFFFFFFF
        out["selection_timeout_pts"] = int.from_bytes(reader.raw(5), "big") & 0x1FFFFFFFF
    out["user_timeout_duration"] = int.from_bytes(reader.raw(3), "big")
    pages = []
    for _ in range(reader.u8()):
        page: dict[str, Any] = {
            "page_id": reader.u8(),
            "version": reader.u8(),
            "uo_mask": reader.raw(8).hex(),
        }
        effects = []
        for _ in range(2):  # in_effects, out_effects
            window_count = reader.u8()
            reader.skip(9 * window_count)
            effect_count = reader.u8()
            for _ in range(effect_count):
                reader.skip(4)  # duration (3) + palette (1)
                reader.skip(8 * reader.u8())
            effects.append((window_count, effect_count))
        page["effects"] = effects
        page["animation_rate_code"] = reader.u8()
        page["default_selected"] = reader.u16()
        page["default_activated"] = reader.u16()
        page["palette_id"] = reader.u8()
        groups = []
        for _ in range(reader.u8()):
            group: dict[str, Any] = {"default_valid_button": reader.u16(), "buttons": []}
            for _ in range(reader.u8()):
                button: dict[str, Any] = {
                    "id": reader.u16(),
                    "numeric": reader.u16(),
                    "auto_action": bool(reader.u8() & 0x80),
                    "x": reader.u16(),
                    "y": reader.u16(),
                }
                button["neighbors"] = {
                    "up": reader.u16(),
                    "down": reader.u16(),
                    "left": reader.u16(),
                    "right": reader.u16(),
                }
                start, end, flags = reader.u16(), reader.u16(), reader.u8()
                button["normal"] = {"start": start, "end": end, "flags": flags}
                sound, start, end, flags = reader.u8(), reader.u16(), reader.u16(), reader.u8()
                button["selected"] = {"sound": sound, "start": start, "end": end, "flags": flags}
                sound, start, end = reader.u8(), reader.u16(), reader.u16()
                button["activated"] = {"sound": sound, "start": start, "end": end}
                commands = [(reader.u32(), reader.u32(), reader.u32()) for _ in range(reader.u16())]
                button["commands"] = commands
                button["asm"] = [disasm(command) for command in commands]
                group["buttons"].append(button)
            groups.append(group)
        page["bogs"] = groups
        pages.append(page)
    out["pages"] = pages
    out["fully_consumed"] = reader.pos == len(payload)
    return out


def read_m2ts(path: Path, *, progress: Callable[[int], None] | None = None) -> dict[str, Any]:
    """Reads a clip packet by packet: PAT/PMT, video pictures and keyframes, ATS, IG segments.

    ``keyframes``: ``(PTS, source packet number)`` of the video pictures that start on a packet
    with the random access indicator. ``ig_segments``: the segments of the IG stream, PES by PES.

    ``progress(read)``: bytes of the clip read so far, at the start, every
    :data:`PROGRESS_PACKETS` packets and at the end; it may raise an exception to stop the
    reading (a whole disc takes minutes).
    """
    size = path.stat().st_size
    every = PROGRESS_PACKETS
    out: dict[str, Any] = {"bytes": size, "source_packets": size // 192, "aligned": size % 192 == 0}
    pid_counts: Counter[int] = Counter()
    sync_errors = ats_regressions = 0
    previous_ats: int | None = None
    first_ats = last_ats = 0
    pmt_pid: int | None = None
    pmt: dict[str, Any] | None = None
    pmt_section: bytearray | None = None  # the packets of the PMT gathered so far
    pat_crc_ok: bool | None = None
    pes: dict[int, bytearray] = {}
    pes_stamps: dict[int, tuple[int | None, int | None]] = {}
    video_pid: int | None = None
    video_pts: list[int] = []
    keyframes: list[tuple[int, int]] = []
    ig_segments: list[dict[str, Any]] = []
    ig_pid: int | None = None
    pcr_values: list[int] = []

    def flush(pid: int) -> None:
        buffer = pes.pop(pid, None)
        if buffer is None or pid != ig_pid:
            return
        pts, dts = pes_stamps.get(pid, (None, None))
        pos = 0
        while pos + 3 <= len(buffer):
            segment_type = buffer[pos]
            length = int.from_bytes(buffer[pos + 1 : pos + 3], "big")
            ig_segments.append(
                {
                    "type": segment_type,
                    "length": length,
                    "pts": pts,
                    "dts": dts,
                    "payload": bytes(buffer[pos + 3 : pos + 3 + length]),
                    "truncated": pos + 3 + length > len(buffer),
                }
            )
            pos += 3 + length

    with path.open("rb") as handle:
        for spn in range(size // 192):
            if progress is not None and not spn % every:
                progress(spn * 192)
            packet = handle.read(192)
            ats = int.from_bytes(packet[:4], "big") & 0x3FFFFFFF
            if spn == 0:
                first_ats = ats
            elif previous_ats is not None and previous_ats - 0x20000000 < ats < previous_ats:
                ats_regressions += 1  # a drop of more than half the range is a wrap-around
            previous_ats = last_ats = ats
            if packet[4] != 0x47:
                sync_errors += 1
                continue
            unit_start = bool(packet[5] & 0x40)
            pid = ((packet[5] & 0x1F) << 8) | packet[6]
            adaptation = (packet[7] >> 4) & 3
            pid_counts[pid] += 1
            offset = 8
            random_access = False
            if adaptation & 2:
                field_len = packet[8]
                if field_len:
                    random_access = bool(packet[9] & 0x40)
                    if packet[9] & 0x10 and field_len >= 7:
                        pcr = packet[10:16]
                        pcr_values.append(
                            (pcr[0] << 25) | (pcr[1] << 17) | (pcr[2] << 9) | (pcr[3] << 1)
                            | (pcr[4] >> 7)
                        )  # fmt: skip
                offset = 9 + field_len
            if not adaptation & 1:
                continue
            payload = packet[offset:192]
            if pid == 0 and unit_start and pmt_pid is None:
                section = _psi_section(payload, f"{path.name}: PAT")
                length = ((section[1] & 0xF) << 8) | section[2]
                pat_crc_ok = crc32_mpeg2(section[: 3 + length - 4]) == int.from_bytes(
                    section[3 + length - 4 : 3 + length], "big"
                )
                pmt_pid = _program_pid(section[8 : 3 + length - 4])
            elif pmt_pid is not None and pid == pmt_pid and pmt is None:
                # the table of a movie with many tracks runs into the next packets of its PID
                if unit_start:
                    pmt_section = bytearray(_psi_section(payload, f"{path.name}: PMT"))
                elif pmt_section is not None:
                    pmt_section += payload
                if pmt_section is None or len(pmt_section) < 3 + (
                    (pmt_section[1] & 0xF) << 8 | pmt_section[2]
                ):
                    continue
                pmt = parse_pmt(bytes(pmt_section))
                for stream in pmt["streams"]:
                    stream_type, stream_pid = int(stream["type"], 16), int(stream["pid"], 16)
                    if stream_type == 0x1B and video_pid is None:
                        video_pid = stream_pid
                    if stream_type == 0x91:
                        ig_pid = stream_pid
            if (
                pid == video_pid
                and unit_start
                and payload[:3] == b"\0\0\1"
                and len(payload) >= 14
                and payload[7] & 0x80
            ):
                pts = pts_value(payload[9:14])
                video_pts.append(pts)
                if random_access:
                    keyframes.append((pts, spn))
            if ig_pid is not None and pid == ig_pid:
                if unit_start:
                    flush(pid)
                    if payload[:3] != b"\0\0\1":
                        continue
                    # 9 bytes up to the length of the header, then 5 for each time stamp
                    flags = payload[7] if len(payload) > 7 else 0
                    stamped = 19 if (flags & 0xC0) == 0xC0 else 14 if flags & 0x80 else 9
                    if len(payload) < stamped:
                        raise ParseError(
                            f"{path.name}: PES header of the IG stream cut short "
                            f"({len(payload)} bytes of it in its packet)"
                        )
                    pes_stamps[pid] = (
                        pts_value(payload[9:14]) if flags & 0x80 else None,
                        pts_value(payload[14:19]) if (flags & 0xC0) == 0xC0 else None,
                    )
                    pes[pid] = bytearray(payload[9 + payload[8] :])
                elif pid in pes:
                    pes[pid].extend(payload)
    if progress is not None:
        progress(size)
    if ig_pid is not None:
        flush(ig_pid)
    out.update(
        pid_packets={f"0x{pid:04X}": count for pid, count in sorted(pid_counts.items())},
        sync_errors=sync_errors,
        ats_regressions=ats_regressions,
        ats_first=first_ats,
        ats_last=last_ats,
        pat_crc_ok=pat_crc_ok,
        pmt=pmt,
        video_pid=f"0x{video_pid:04X}" if video_pid else None,
        video_pictures=len(video_pts),
        video_first_pts=min(video_pts) if video_pts else None,
        video_last_pts=max(video_pts) if video_pts else None,
        keyframes=keyframes,
        ig_pid=f"0x{ig_pid:04X}" if ig_pid else None,
        ig_segments=ig_segments,
        pcr_first=pcr_values[0] if pcr_values else None,
    )
    return out


SEGMENT_NAMES = {0x14: "PDS", 0x15: "ODS", 0x18: "ICS", 0x80: "END"}


def summarize_ig(segments: list[dict[str, Any]]) -> dict[str, Any]:
    """The IG stream of a clip: its composition (ICS), palettes and objects, decoded."""
    out: dict[str, Any] = {"segments": [], "objects": {}, "palettes": []}
    objects: dict[int, dict[str, Any]] = {}
    for segment in segments:
        segment_type, payload = segment["type"], segment["payload"]
        out["segments"].append(
            {
                "type": f"0x{segment_type:02X}",
                "name": SEGMENT_NAMES.get(segment_type, "?"),
                "length": segment["length"],
                "pts": segment["pts"],
                "dts": segment["dts"],
                "truncated": segment["truncated"],
            }
        )
        if segment_type == 0x18:
            out["ics"] = parse_ics(payload)
        elif segment_type == 0x14:
            if len(payload) < 2:
                raise ParseError(f"palette segment cut short: {len(payload)} bytes")
            count = (len(payload) - 2) // 5
            out["palettes"].append(
                {
                    "id": payload[0],
                    "version": payload[1],
                    "entries": count,
                    "max_index": max((payload[2 + 5 * i] for i in range(count)), default=None),
                }
            )
        elif segment_type == 0x15:
            if len(payload) < 4:
                raise ParseError(f"object segment cut short: {len(payload)} bytes")
            object_id, flags = int.from_bytes(payload[:2], "big"), payload[3]
            entry = objects.setdefault(
                object_id,
                {"fragments": 0, "data": bytearray(), "width": 0, "height": 0, "declared": None},
            )
            body = payload[4:]
            if flags & 0x80:  # first fragment: length of the data, then the size
                entry["declared"] = int.from_bytes(body[:3], "big")
                entry["width"] = int.from_bytes(body[3:5], "big")
                entry["height"] = int.from_bytes(body[5:7], "big")
                body = body[7:]
            entry["fragments"] += 1
            entry["data"].extend(body)
    for object_id, entry in sorted(objects.items()):
        out["objects"][object_id] = {
            "w": entry["width"],
            "h": entry["height"],
            "fragments": entry["fragments"],
            "declared_len_matches": entry["declared"] == len(entry["data"]) + 4,
            "rle": rle_decode(bytes(entry["data"]), entry["width"], entry["height"]),
        }
    return out


# --------------------------------------------------------------------------- #
# Complete disc
# --------------------------------------------------------------------------- #
def read_disc(
    root: Path, *, with_ig: bool = True, progress: Callable[[int, int], None] | None = None
) -> dict[str, Any]:
    """Reads the ``BDMV`` folder of a disc (``root`` holds ``BDMV/``).

    ``progress(read, total)``: bytes of the transport streams read so far, and in all (the
    navigation files, small, are read before them), as :func:`read_m2ts` reports them; it may
    raise an exception to stop the reading.
    """
    bdmv = root / "BDMV"
    disc: dict[str, Any] = {"root": str(root)}
    disc["index"] = parse_index((bdmv / "index.bdmv").read_bytes())
    disc["mobj"] = parse_mobj((bdmv / "MovieObject.bdmv").read_bytes())
    disc["playlists"] = {
        path.stem: parse_mpls(path.read_bytes())
        for path in sorted((bdmv / "PLAYLIST").glob("*.mpls"))
    }
    disc["clips"] = {
        path.stem: parse_clpi(path.read_bytes())
        for path in sorted((bdmv / "CLIPINF").glob("*.clpi"))
    }
    clips = sorted((bdmv / "STREAM").glob("*.m2ts"))
    total = sum(path.stat().st_size for path in clips)
    before = 0  # bytes of the clips already read
    disc["streams"] = {}
    for path in clips:
        info = read_m2ts(path, progress=_shifted(progress, before, total))
        before += info["bytes"]
        segments = info.pop("ig_segments")
        if with_ig and segments:
            info["ig"] = summarize_ig(segments)
        disc["streams"][path.stem] = info
    # The BACKUP folder must hold the same navigation files, byte for byte.
    names = ["index.bdmv", "MovieObject.bdmv"]
    names += [f"PLAYLIST/{path.name}" for path in sorted((bdmv / "PLAYLIST").glob("*.mpls"))]
    names += [f"CLIPINF/{path.name}" for path in sorted((bdmv / "CLIPINF").glob("*.clpi"))]
    disc["backup_identical"] = {
        name: (bdmv / "BACKUP" / name).is_file()
        and (bdmv / "BACKUP" / name).read_bytes() == (bdmv / name).read_bytes()
        for name in names
    }
    return disc


def _shifted(
    progress: Callable[[int, int], None] | None, before: int, total: int
) -> Callable[[int], None] | None:
    """The ``progress`` of a whole reading, for a clip that starts after ``before`` bytes."""
    if progress is None:
        return None
    return lambda read: progress(before + read, total)
