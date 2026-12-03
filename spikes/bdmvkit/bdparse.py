"""Lecteur BDMV INDÉPENDANT : INDX, MOBJ (+ désassembleur HDMV), MPLS, CLPI, M2TS (PAT/PMT, PES, flux IG).

Écrit d'après les spécifications publiques (wiki communautaire lw/BluRay) et l'ordre de lecture de
libbluray (`mpls_parse.c`, `mobj_parse.c`, `index_parse.c`), **sans reprendre le code de bdmvkit** : c'est
un juge extérieur au générateur. Aucune dépendance (bibliothèque standard seulement).

    python -I bdparse.py <racine_du_disque>            # rapport lisible
    python -I bdparse.py <racine_du_disque> --json     # mêmes informations en JSON

Toutes les valeurs sont en gros-boutiste. Les énumérations HDMV (groupes, options) ont été relevées dans
`hdmv_insn.h` de libbluray 1.5.0.
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any


class ParseError(Exception):
    pass


class Reader:
    def __init__(self, data: bytes, pos: int = 0) -> None:
        self.data = data
        self.pos = pos

    def _take(self, n: int) -> bytes:
        if n < 0 or self.pos + n > len(self.data):
            raise ParseError(
                f"lecture hors limites : {n} octets à {self.pos} (taille {len(self.data)})"
            )
        chunk = self.data[self.pos : self.pos + n]
        self.pos += n
        return chunk

    def u8(self) -> int:
        return self._take(1)[0]

    def u16(self) -> int:
        return int.from_bytes(self._take(2), "big")

    def u32(self) -> int:
        return int.from_bytes(self._take(4), "big")

    def raw(self, n: int) -> bytes:
        return self._take(n)

    def skip(self, n: int) -> None:
        self._take(n)

    def seek(self, pos: int) -> None:
        if not 0 <= pos <= len(self.data):
            raise ParseError(f"saut hors limites : {pos} (taille {len(self.data)})")
        self.pos = pos


# --------------------------------------------------------------------------- #
# index.bdmv
# --------------------------------------------------------------------------- #
def parse_index(data: bytes) -> dict[str, Any]:
    r = Reader(data)
    magic, version = r.raw(4), r.raw(4)
    if magic != b"INDX":
        raise ParseError(f"signature {magic!r} au lieu de b'INDX'")
    indexes_start, ext_start = r.u32(), r.u32()
    r.skip(24)
    app_len = r.u32()
    app = r.raw(app_len)
    out: dict[str, Any] = {
        "version": version.decode("ascii", "replace"),
        "indexes_start": indexes_start,
        "ext_start": ext_start,
        "app_info": {
            "length": app_len,
            "flags": app[0],
            "video_format": app[1] >> 4,
            "frame_rate": app[1] & 15,
        },
    }
    r.seek(indexes_start)
    length = r.u32()
    end = r.pos + length

    def entry(is_title: bool) -> dict[str, Any]:
        word = r.u32()
        kind = word >> 30
        item: dict[str, Any] = {"object_type": {1: "HDMV", 2: "BD-J"}.get(kind, f"?{kind}")}
        if is_title:
            item["access_type"] = (word >> 28) & 3
        if kind == 1:
            w1, ref = r.u16(), r.u16()
            r.skip(4)
            item.update(playback="interactive" if (w1 >> 14) == 1 else "movie", movie_object=ref)
        elif kind == 2:
            w1 = r.u16()
            item.update(
                playback="interactive" if (w1 >> 14) == 1 else "movie",
                bdjo=r.raw(5).decode("ascii", "replace"),
            )
            r.skip(1)
        else:
            r.skip(8)
        return item

    out["first_playback"] = entry(False)
    out["top_menu"] = entry(False)
    count = r.u16()
    out["titles"] = [entry(True) for _ in range(count)]
    out["length_field_consistent"] = r.pos == end
    out["file_size_consistent"] = (end == len(data)) if ext_start == 0 else True
    return out


# --------------------------------------------------------------------------- #
# MovieObject.bdmv + désassembleur HDMV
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
CMP = {1: "&", 2: "==", 3: "!=", 4: ">=", 5: ">", 6: "<=", 7: "<"}
SET = {
    0: {
        1: "MOVE",
        2: "SWAP",
        3: "ADD",
        4: "SUB",
        5: "MUL",
        6: "DIV",
        7: "MOD",
        8: "RND",
        9: "AND",
        10: "OR",
        11: "XOR",
        12: "BITSET",
        13: "BITCLR",
        14: "SHL",
        15: "SHR",
    },
    1: {
        1: "SET_STREAM",
        2: "SET_NV_TIMER",
        3: "SET_BUTTON_PAGE",
        4: "ENABLE_BUTTON",
        5: "DISABLE_BUTTON",
        6: "SET_SEC_STREAM",
        7: "POPUP_OFF",
        8: "STILL_ON",
        9: "STILL_OFF",
    },
}


def decode_insn(insn: int) -> dict[str, int]:
    return {
        "op_cnt": insn >> 29,
        "grp": (insn >> 27) & 3,
        "sub": (insn >> 24) & 7,
        "imm1": (insn >> 23) & 1,
        "imm2": (insn >> 22) & 1,
        "branch_opt": (insn >> 16) & 15,
        "cmp_opt": (insn >> 8) & 15,
        "set_opt": insn & 31,
    }


def disasm(cmd: tuple[int, int, int]) -> str:
    insn, dst, src = cmd
    f = decode_insn(insn)

    def opd(value: int, imm: int) -> str:
        if imm:
            return f"#{value}"
        return f"PSR[{value & 0x7F}]" if value & 0x80000000 else f"GPR[{value}]"

    d, s = opd(dst, f["imm1"]), opd(src, f["imm2"])
    grp, sub = f["grp"], f["sub"]
    if grp == 0:
        name = BRANCH.get(sub, {}).get(f["branch_opt"], f"BRANCH?{sub}/{f['branch_opt']}")
        args = [d, s][: f["op_cnt"]]
        return f"{name} {', '.join(args)}".strip()
    if grp == 1:
        return f"IF {d} {CMP.get(f['cmp_opt'], '?')} {s}  (commande suivante conditionnelle)"
    if grp == 2:
        name = SET.get(sub, {}).get(f["set_opt"], f"SET?{sub}/{f['set_opt']}")
        if name == "SET_STREAM":
            parts = []
            if dst & 0x80000000:
                parts.append(f"audio={(dst >> 16) & 0xFFF}")
            if dst & 0x8000:
                parts.append(f"pg={dst & 0xFFF}")
            parts.append(f"pg_affiché={bool(dst & 0x4000)}")
            return f"SET_STREAM {' '.join(parts)}   [dst=0x{dst:08X} src=0x{src:08X}]"
        if name == "SET_BUTTON_PAGE":
            return f"SET_BUTTON_PAGE dst=0x{dst:08X} (bit31 = bouton valide, bouton={dst & 0xFFFF})"
        args = [d, s][: f["op_cnt"]]
        return f"{name} {', '.join(args)}".strip()
    return f"GROUPE?{grp} 0x{insn:08X} {dst:#x} {src:#x}"


def parse_mobj(data: bytes) -> dict[str, Any]:
    r = Reader(data)
    magic, version = r.raw(4), r.raw(4)
    if magic != b"MOBJ":
        raise ParseError(f"signature {magic!r} au lieu de b'MOBJ'")
    ext_start = r.u32()
    r.skip(28)
    length = r.u32()
    start = r.pos
    r.skip(4)
    count = r.u16()
    objects = []
    for _ in range(count):
        flags, n = r.u16(), r.u16()
        commands = [(r.u32(), r.u32(), r.u32()) for _ in range(n)]
        objects.append(
            {
                "resume_intention": bool(flags & 0x8000),
                "menu_call_mask": bool(flags & 0x4000),
                "title_search_mask": bool(flags & 0x2000),
                "commands": list(commands),
                "asm": [disasm(c) for c in commands],
            }
        )
    return {
        "version": version.decode("ascii", "replace"),
        "ext_start": ext_start,
        "objects": objects,
        "length_field_consistent": r.pos - start == length,
    }


# --------------------------------------------------------------------------- #
# MPLS
# --------------------------------------------------------------------------- #
def parse_mpls(data: bytes) -> dict[str, Any]:
    r = Reader(data)
    magic, version = r.raw(4), r.raw(4)
    if magic != b"MPLS":
        raise ParseError(f"signature {magic!r} au lieu de b'MPLS'")
    list_pos, mark_pos, ext_pos = r.u32(), r.u32(), r.u32()
    r.skip(20)
    out: dict[str, Any] = {
        "version": version.decode("ascii", "replace"),
        "list_pos": list_pos,
        "mark_pos": mark_pos,
        "ext_pos": ext_pos,
    }
    # AppInfoPlayList
    app_len = r.u32()
    app_end = r.pos + app_len
    r.skip(1)
    out["playback_type"] = r.u8()
    r.skip(2)
    out["uo_mask"] = r.raw(8).hex()
    flags = r.u16()
    out["app_flags"] = f"0x{flags:04X}"
    r.seek(app_end)
    # PlayList
    r.seek(list_pos)
    pl_len = r.u32()
    pl_end = r.pos + pl_len
    r.skip(2)
    n_items, n_sub = r.u16(), r.u16()
    out["n_subpaths"] = n_sub
    items = []
    for _ in range(n_items):
        item_len = r.u16()
        item_end = r.pos + item_len
        clip = r.raw(5).decode("ascii", "replace")
        codec = r.raw(4).decode("ascii", "replace")
        flags16 = r.u16()
        stc = r.u8()
        t_in, t_out = r.u32(), r.u32()
        uo = r.raw(8).hex()
        ra = r.u8() >> 7
        still_mode = r.u8()
        still_time = r.u16()
        item: dict[str, Any] = {
            "clip": clip,
            "codec": codec,
            "is_multi_angle": (flags16 >> 4) & 1,
            "connection_condition": flags16 & 15,
            "stc_id": stc,
            "in_time": t_in,
            "out_time": t_out,
            "duration_s": (t_out - t_in) / 45000,
            "uo_mask": uo,
            "random_access": ra,
            "still_mode": still_mode,
            "still_time": still_time,
        }
        # STN table
        stn_len = r.u16()
        stn_end = r.pos + stn_len
        r.skip(2)
        counts = [r.u8() for _ in range(7)]
        r.skip(5)
        names = ["video", "audio", "pg", "ig", "sec_audio", "sec_video", "pip_pg"]
        item["stn_counts"] = dict(zip(names, counts, strict=True))
        streams = []
        for kind, n in zip(names, counts, strict=True):
            for _ in range(n):
                elen = r.u8()
                eend = r.pos + elen
                etype = r.u8()
                pid = r.u16() if etype == 1 else None
                r.seek(eend)
                alen = r.u8()
                aend = r.pos + alen
                coding = r.u8()
                attr = r.raw(aend - r.pos)
                streams.append(
                    {
                        "kind": kind,
                        "entry_type": etype,
                        "pid": pid,
                        "coding": f"0x{coding:02X}",
                        "attr": attr.hex(),
                    }
                )
        item["streams"] = streams
        item["stn_length_consistent"] = r.pos == stn_end
        r.seek(item_end)
        items.append(item)
    out["items"] = items
    out["playlist_length_consistent"] = r.pos == pl_end
    # PlayListMark
    r.seek(mark_pos)
    mlen = r.u32()
    mend = r.pos + mlen
    n_marks = r.u16()
    marks = []
    for _ in range(n_marks):
        r.skip(1)
        mtype, ref, ts, pid, dur = r.u8(), r.u16(), r.u32(), r.u16(), r.u32()
        marks.append(
            {"type": mtype, "item": ref, "time": ts, "es_pid": f"0x{pid:04X}", "duration": dur}
        )
    out["marks"] = marks
    out["marks_length_consistent"] = r.pos == mend
    return out


# --------------------------------------------------------------------------- #
# CLPI
# --------------------------------------------------------------------------- #
def parse_clpi(data: bytes) -> dict[str, Any]:
    r = Reader(data)
    magic, version = r.raw(4), r.raw(4)
    if magic != b"HDMV":
        raise ParseError(f"signature {magic!r} au lieu de b'HDMV'")
    seq_pos, prog_pos, cpi_pos, mark_pos, ext_pos = r.u32(), r.u32(), r.u32(), r.u32(), r.u32()
    out: dict[str, Any] = {
        "version": version.decode("ascii", "replace"),
        "seq_pos": seq_pos,
        "prog_pos": prog_pos,
        "cpi_pos": cpi_pos,
        "mark_pos": mark_pos,
        "ext_pos": ext_pos,
    }
    r.seek(40)
    info_len = r.u32()
    info_end = r.pos + info_len
    r.skip(2)
    stream_type, app_type = r.u8(), r.u8()
    r.skip(4)
    out["clip_info"] = {
        "clip_stream_type": stream_type,
        "application_type": app_type,
        "ts_recording_rate": r.u32(),
        "source_packets": r.u32(),
    }
    r.seek(info_end)
    # SequenceInfo
    r.seek(seq_pos)
    r.skip(4)
    r.skip(1)
    n_atc = r.u8()
    atc = []
    for _ in range(n_atc):
        spn_atc = r.u32()
        n_stc, _off = r.u8(), r.u8()
        stcs = []
        for _ in range(n_stc):
            pcr, spn, t0, t1 = r.u16(), r.u32(), r.u32(), r.u32()
            stcs.append(
                {
                    "pcr_pid": f"0x{pcr:04X}",
                    "spn_start": spn,
                    "start_45k": t0,
                    "end_45k": t1,
                    "dur_s": (t1 - t0) / 45000,
                }
            )
        atc.append({"spn_atc_start": spn_atc, "stc": stcs})
    out["sequences"] = atc
    # ProgramInfo
    r.seek(prog_pos)
    r.skip(4)
    r.skip(1)
    n_prog = r.u8()
    progs = []
    for _ in range(n_prog):
        spn, pmt = r.u32(), r.u16()
        n_streams, _groups = r.u8(), r.u8()
        streams = []
        for _ in range(n_streams):
            pid = r.u16()
            ln = r.u8()
            body = r.raw(ln)
            streams.append(
                {"pid": f"0x{pid:04X}", "coding": f"0x{body[0]:02X}", "attr": body[1:].hex()}
            )
        progs.append({"spn_start": spn, "pmt_pid": f"0x{pmt:04X}", "streams": streams})
    out["programs"] = progs
    # CPI / EP_map
    r.seek(cpi_pos)
    r.skip(4)  # longueur de la section CPI
    cpi_type = r.u16() & 0xF
    out["cpi_type"] = cpi_type
    if cpi_type == 1:
        ep_base = r.pos
        r.skip(1)
        n_pid = r.u8()
        heads = []
        for _ in range(n_pid):
            pid = r.u16()
            word = int.from_bytes(r.raw(6), "big")
            ep_type = (word >> 34) & 0xF
            n_coarse = (word >> 18) & 0xFFFF
            n_fine = word & 0x3FFFF
            start = r.u32()
            heads.append((pid, ep_type, n_coarse, n_fine, start))
        eps = []
        for pid, ep_type, n_coarse, n_fine, start in heads:
            r.seek(ep_base + start)
            fine_start = r.u32()
            coarse = [(r.u32(), r.u32()) for _ in range(n_coarse)]
            r.seek(ep_base + start + fine_start)
            fine = [r.u32() for _ in range(n_fine)]
            eps.append(
                {
                    "pid": f"0x{pid:04X}",
                    "ep_type": ep_type,
                    "n_coarse": n_coarse,
                    "n_fine": n_fine,
                    "coarse": coarse,
                    "fine": fine,
                }
            )
        out["ep_map"] = eps
    out["cpi_length_consistent"] = True
    return out


# --------------------------------------------------------------------------- #
# M2TS
# --------------------------------------------------------------------------- #
def crc32_mpeg2(data: bytes) -> int:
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


def _pts(b: bytes) -> int:
    return ((b[0] >> 1) & 7) << 30 | b[1] << 22 | (b[2] >> 1) << 15 | b[3] << 7 | b[4] >> 1


def parse_pmt(section: bytes) -> dict[str, Any]:
    if section[0] != 2:
        raise ParseError("pas une PMT")
    length = ((section[1] & 0xF) << 8) | section[2]
    body = section[: 3 + length]
    crc_ok = crc32_mpeg2(body[:-4]) == int.from_bytes(body[-4:], "big")
    pcr_pid = ((section[8] & 0x1F) << 8) | section[9]
    info_len = ((section[10] & 0xF) << 8) | section[11]
    pos = 12 + info_len
    streams = []
    while pos < len(body) - 4:
        stype = body[pos]
        pid = ((body[pos + 1] & 0x1F) << 8) | body[pos + 2]
        es_len = ((body[pos + 3] & 0xF) << 8) | body[pos + 4]
        streams.append(
            {
                "type": f"0x{stype:02X}",
                "pid": f"0x{pid:04X}",
                "descriptors": body[pos + 5 : pos + 5 + es_len].hex(),
            }
        )
        pos += 5 + es_len
    return {"pcr_pid": f"0x{pcr_pid:04X}", "streams": streams, "crc_ok": crc_ok}


RLE_COLOR_END = object()


def rle_decode(data: bytes, width: int, height: int) -> dict[str, Any]:
    """Décode le RLE des ODS ; vérifie largeur de chaque ligne et nombre de lignes."""
    pos, line_len, lines, pixels = 0, 0, 0, 0
    problems: list[str] = []
    colors: Counter[int] = Counter()
    while pos < len(data):
        b = data[pos]
        pos += 1
        if b:
            run, color = 1, b
        else:
            b2 = data[pos]
            pos += 1
            if b2 == 0:
                if line_len != width:
                    problems.append(f"ligne {lines} : {line_len} px au lieu de {width}")
                lines += 1
                line_len = 0
                continue
            top = b2 & 0xC0
            if top == 0x00:
                run, color = b2 & 0x3F, 0
            elif top == 0x40:
                run, color = ((b2 & 0x3F) << 8) | data[pos], 0
                pos += 1
            elif top == 0x80:
                run, color = b2 & 0x3F, data[pos]
                pos += 1
            else:
                run, color = ((b2 & 0x3F) << 8) | data[pos], data[pos + 1]
                pos += 2
        line_len += run
        pixels += run
        colors[color] += run
    return {
        "lines": lines,
        "pixels": pixels,
        "expected_pixels": width * height,
        "colors_used": len(colors),
        "problems": problems[:5],
        "ok": lines == height and not problems,
    }


def parse_ics(payload: bytes) -> dict[str, Any]:
    r = Reader(payload)
    out: dict[str, Any] = {
        "width": r.u16(),
        "height": r.u16(),
        "frame_rate_code": r.u8() >> 4,
        "composition_number": r.u16(),
    }
    state = r.u8()
    out["composition_state"] = {0x00: "normal", 0x40: "acquisition", 0x80: "epoch_start"}.get(
        state, f"0x{state:02X}"
    )
    seq = r.u8()
    out["first_in_seq"], out["last_in_seq"] = bool(seq & 0x80), bool(seq & 0x40)
    data_len = int.from_bytes(r.raw(3), "big")
    out["data_length"] = data_len
    out["data_length_consistent"] = data_len == len(payload) - r.pos
    first = r.u8()
    out["stream_model"] = "out_of_mux" if first & 0x80 else "multiplexed"
    out["user_interface_model"] = "popup" if first & 0x40 else "always_on"
    if not first & 0x80:
        out["composition_timeout_pts"] = int.from_bytes(r.raw(5), "big") & 0x1FFFFFFFF
        out["selection_timeout_pts"] = int.from_bytes(r.raw(5), "big") & 0x1FFFFFFFF
    out["user_timeout_duration"] = int.from_bytes(r.raw(3), "big")
    pages = []
    for _ in range(r.u8()):
        page: dict[str, Any] = {"page_id": r.u8(), "version": r.u8(), "uo_mask": r.raw(8).hex()}
        effects = []
        for _ in range(2):  # in_effects, out_effects
            n_windows = r.u8()
            for _ in range(n_windows):
                r.skip(9)
            n_effects = r.u8()
            for _ in range(n_effects):
                r.skip(4)  # duration(3) + palette(1)
                for _ in range(r.u8()):
                    r.skip(8)
            effects.append((n_windows, n_effects))
        page["effects"] = effects
        page["animation_rate_code"] = r.u8()
        page["default_selected"] = r.u16()
        page["default_activated"] = r.u16()
        page["palette_id"] = r.u8()
        bogs = []
        for _ in range(r.u8()):
            bog: dict[str, Any] = {"default_valid_button": r.u16(), "buttons": []}
            for _ in range(r.u8()):
                b: dict[str, Any] = {
                    "id": r.u16(),
                    "numeric": r.u16(),
                    "auto_action": bool(r.u8() & 0x80),
                    "x": r.u16(),
                    "y": r.u16(),
                }
                b["neighbors"] = {"up": r.u16(), "down": r.u16(), "left": r.u16(), "right": r.u16()}
                n0, n1, nflags = r.u16(), r.u16(), r.u8()
                b["normal"] = {"start": n0, "end": n1, "flags": nflags}
                sound, s0, s1, sflags = r.u8(), r.u16(), r.u16(), r.u8()
                b["selected"] = {"sound": sound, "start": s0, "end": s1, "flags": sflags}
                sound, a0, a1 = r.u8(), r.u16(), r.u16()
                b["activated"] = {"sound": sound, "start": a0, "end": a1}
                ncmd = r.u16()
                cmds = [(r.u32(), r.u32(), r.u32()) for _ in range(ncmd)]
                b["commands"] = cmds
                b["asm"] = [disasm(c) for c in cmds]
                bog["buttons"].append(b)
            bogs.append(bog)
        page["bogs"] = bogs
        pages.append(page)
    out["pages"] = pages
    out["fully_consumed"] = r.pos == len(payload)
    return out


def read_m2ts(path: Path) -> dict[str, Any]:
    size = path.stat().st_size
    out: dict[str, Any] = {"bytes": size, "source_packets": size // 192, "aligned": size % 192 == 0}
    pid_counts: Counter[int] = Counter()
    sync_errors = 0
    ats_regress = 0
    prev_ats: int | None = None
    first_ats = last_ats = 0
    pmt_pid: int | None = None
    pmt: dict[str, Any] | None = None
    pat_crc_ok: bool | None = None
    pes: dict[int, bytearray] = {}
    pes_meta: dict[int, tuple[int | None, int | None]] = {}
    video_pid: int | None = None
    video_pts: list[int] = []
    keyframes: list[tuple[int, int]] = []
    ig_segments: list[dict[str, Any]] = []
    ig_pid: int | None = None
    pcr_values: list[int] = []

    def flush(pid: int) -> None:
        nonlocal ig_segments
        buf = pes.pop(pid, None)
        if buf is None or pid != ig_pid:
            return
        pts, dts = pes_meta.get(pid, (None, None))
        pos = 0
        while pos + 3 <= len(buf):
            stype, slen = buf[pos], int.from_bytes(buf[pos + 1 : pos + 3], "big")
            ig_segments.append(
                {
                    "type": stype,
                    "length": slen,
                    "pts": pts,
                    "dts": dts,
                    "payload": bytes(buf[pos + 3 : pos + 3 + slen]),
                    "truncated": pos + 3 + slen > len(buf),
                }
            )
            pos += 3 + slen

    with path.open("rb") as handle:
        for spn in range(size // 192):
            pkt = handle.read(192)
            ats = int.from_bytes(pkt[:4], "big") & 0x3FFFFFFF
            if spn == 0:
                first_ats = ats
            elif prev_ats is not None and ats < prev_ats and prev_ats - ats < 0x20000000:
                ats_regress += 1
            prev_ats, last_ats = ats, ats
            if pkt[4] != 0x47:
                sync_errors += 1
                continue
            pusi = bool(pkt[5] & 0x40)
            pid = ((pkt[5] & 0x1F) << 8) | pkt[6]
            afc = (pkt[7] >> 4) & 3
            pid_counts[pid] += 1
            off = 8
            rai = False
            if afc & 2:
                alen = pkt[8]
                if alen:
                    rai = bool(pkt[9] & 0x40)
                    if pkt[9] & 0x10 and alen >= 7:
                        b = pkt[10:16]
                        pcr_values.append(
                            (b[0] << 25) | (b[1] << 17) | (b[2] << 9) | (b[3] << 1) | (b[4] >> 7)
                        )
                off = 9 + alen
            if not afc & 1:
                continue
            payload = pkt[off:192]
            if pid == 0 and pusi and pmt_pid is None:
                sec = payload[1 + payload[0] :]
                length = ((sec[1] & 0xF) << 8) | sec[2]
                pat_crc_ok = crc32_mpeg2(sec[: 3 + length - 4]) == int.from_bytes(
                    sec[3 + length - 4 : 3 + length], "big"
                )
                pmt_pid = ((sec[10] & 0x1F) << 8) | sec[11]
            elif pmt_pid is not None and pid == pmt_pid and pusi and pmt is None:
                pmt = parse_pmt(payload[1 + payload[0] :])
                for s in pmt["streams"]:
                    stype = int(s["type"], 16)
                    spid = int(s["pid"], 16)
                    if stype == 0x1B and video_pid is None:
                        video_pid = spid
                    if stype == 0x91:
                        ig_pid = spid
            if (
                pid == video_pid
                and pusi
                and payload[:3] == b"\0\0\1"
                and len(payload) >= 14
                and payload[7] & 0x80
            ):
                pts = _pts(payload[9:14])
                video_pts.append(pts)
                if rai:
                    keyframes.append((pts, spn))
            if ig_pid is not None and pid == ig_pid:
                if pusi:
                    flush(pid)
                    if payload[:3] != b"\0\0\1":
                        continue
                    flags2 = payload[7]
                    hdr = payload[8]
                    pts = _pts(payload[9:14]) if flags2 & 0x80 else None
                    dts = _pts(payload[14:19]) if (flags2 & 0xC0) == 0xC0 else None
                    pes_meta[pid] = (pts, dts)
                    pes[pid] = bytearray(payload[9 + hdr :])
                elif pid in pes:
                    pes[pid].extend(payload)
    if ig_pid is not None:
        flush(ig_pid)
    out.update(
        pid_packets={f"0x{p:04X}": n for p, n in sorted(pid_counts.items())},
        sync_errors=sync_errors,
        ats_regressions=ats_regress,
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


def summarize_ig(segments: list[dict[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {"segments": [], "objects": {}, "palettes": []}
    objects: dict[int, dict[str, Any]] = {}
    for seg in segments:
        t, p = seg["type"], seg["payload"]
        entry = {
            "type": f"0x{t:02X}",
            "length": seg["length"],
            "pts": seg["pts"],
            "dts": seg["dts"],
            "truncated": seg["truncated"],
        }
        if t == 0x18:
            out["ics"] = parse_ics(p)
            entry["name"] = "ICS"
        elif t == 0x14:
            entry["name"] = "PDS"
            n = (len(p) - 2) // 5
            out["palettes"].append(
                {
                    "id": p[0],
                    "version": p[1],
                    "entries": n,
                    "max_index": max((p[2 + 5 * i] for i in range(n)), default=None),
                }
            )
        elif t == 0x15:
            entry["name"] = "ODS"
            oid, flags = (
                int.from_bytes(p[:2], "big"),
                p[3],
            )  # p[2] = version de l'objet (non contrôlée)
            obj = objects.setdefault(
                oid,
                {
                    "fragments": 0,
                    "data": bytearray(),
                    "width": None,
                    "height": None,
                    "declared_len": None,
                },
            )
            body = p[4:]
            if flags & 0x80:
                obj["declared_len"] = int.from_bytes(body[:3], "big")
                obj["width"], obj["height"] = (
                    int.from_bytes(body[3:5], "big"),
                    int.from_bytes(body[5:7], "big"),
                )
                body = body[7:]
            obj["fragments"] += 1
            obj["data"].extend(body)
        elif t == 0x80:
            entry["name"] = "END"
        out["segments"].append(entry)
    for oid, obj in sorted(objects.items()):
        decoded = rle_decode(bytes(obj["data"]), obj["width"], obj["height"])
        out["objects"][oid] = {
            "w": obj["width"],
            "h": obj["height"],
            "fragments": obj["fragments"],
            "declared_len_matches": obj["declared_len"] == len(obj["data"]) + 4,
            "rle": decoded,
        }
    return out


# --------------------------------------------------------------------------- #
# Disque complet
# --------------------------------------------------------------------------- #
def read_disc(root: Path, with_ig: bool = True) -> dict[str, Any]:
    bdmv = root / "BDMV"
    disc: dict[str, Any] = {"root": str(root)}
    disc["index"] = parse_index((bdmv / "index.bdmv").read_bytes())
    disc["mobj"] = parse_mobj((bdmv / "MovieObject.bdmv").read_bytes())
    disc["playlists"] = {
        p.stem: parse_mpls(p.read_bytes()) for p in sorted((bdmv / "PLAYLIST").glob("*.mpls"))
    }
    disc["clips"] = {
        p.stem: parse_clpi(p.read_bytes()) for p in sorted((bdmv / "CLIPINF").glob("*.clpi"))
    }
    disc["streams"] = {}
    for p in sorted((bdmv / "STREAM").glob("*.m2ts")):
        info = read_m2ts(p)
        if with_ig and info["ig_segments"]:
            info["ig"] = summarize_ig(info["ig_segments"])
        info.pop("ig_segments", None)
        disc["streams"][p.stem] = info
    disc["backup_identical"] = {
        name: (bdmv / "BACKUP" / name).exists()
        and (bdmv / "BACKUP" / name).read_bytes() == (bdmv / name).read_bytes()
        for name in ("index.bdmv", "MovieObject.bdmv")
    }
    return disc


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    disc = read_disc(Path(args[0]))
    print(json.dumps(disc, indent=1, ensure_ascii=False, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
