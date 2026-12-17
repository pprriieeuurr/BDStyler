"""Fixtures of the disc format tests: synthetic ``.m2ts`` streams, H.264 streams written bit by
bit.
"""

from __future__ import annotations

import struct
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace

import pytest

PACKET = 192
#: Constant ATS increment found in the output of ``ffmpeg -mpegts_m2ts_mode 1``
#: (docs/SPIKE_BDMVKIT.md §5.5): unrelated to time, it "goes back" at each packet.
FFMPEG_ATS_STEP = 879_552_550


def pcr_bytes(pcr: int) -> bytes:
    """27 MHz PCR → 6 bytes of the adaptation field (33-bit base, reserved, 9-bit extension)."""
    base, extension = divmod(pcr, 300)
    return bytes(
        [
            (base >> 25) & 0xFF,
            (base >> 17) & 0xFF,
            (base >> 9) & 0xFF,
            (base >> 1) & 0xFF,
            ((base & 1) << 7) | 0x7E | (extension >> 8),
            extension & 0xFF,
        ]
    )


def source_packet(index: int, *, pcr: int | None, ats: int, copy_bits: int = 0) -> bytes:
    """A 192-byte source packet, with or without PCR."""
    header = struct.pack(">I", ((copy_bits & 3) << 30) | (ats & 0x3FFFFFFF))
    if pcr is None:  # payload only
        ts = bytes([0x47, 0x10, 0x11, 0x10 | (index & 0x0F)]) + bytes([0xFF]) * 184
    else:  # 7-byte adaptation field (flags + PCR), then stuffing
        ts = (
            bytes([0x47, 0x10, 0x11, 0x30 | (index & 0x0F), 7, 0x10])
            + pcr_bytes(pcr)
            + bytes([0xFF]) * 176
        )
    assert len(ts) == 188
    return header + ts


@pytest.fixture
def build_m2ts(tmp_path: Path) -> Callable[..., Path]:
    """Makes a synthetic clip: one PCR every ``pcr_every`` packets, ATS "the ffmpeg way"."""

    def build(
        name: str = "clip.m2ts",
        *,
        packets: int = 300,
        first_pcr_packet: int = 3,
        pcr_every: int = 25,
        start_pcr: int = 27_000_000,
        pcr_step: int = 2_252_400,
        bad_ats: bool = True,
    ) -> Path:
        out = bytearray()
        count = 0
        for index in range(packets):
            is_pcr = index >= first_pcr_packet and (index - first_pcr_packet) % pcr_every == 0
            pcr = start_pcr + count * pcr_step if is_pcr else None
            count += is_pcr
            ats = (index * FFMPEG_ATS_STEP) % (1 << 30) if bad_ats else 0
            out += source_packet(index, pcr=pcr, ats=ats, copy_bits=index % 4)
        path = tmp_path / name
        path.write_bytes(bytes(out))
        return path

    return build


# --------------------------------------------------------------------------- #
# H.264 streams written bit by bit, and the clips that carry them
# --------------------------------------------------------------------------- #
class BitWriter:
    """Writes the syntax elements of an H.264 RBSP (§ 7.2), high bit first."""

    def __init__(self) -> None:
        self.value = 0
        self.size = 0

    def u(self, count: int, value: int) -> BitWriter:
        assert 0 <= value < 1 << count, (count, value)
        self.value = self.value << count | value
        self.size += count
        return self

    def flag(self, value: bool) -> BitWriter:
        return self.u(1, int(value))

    def ue(self, value: int) -> BitWriter:
        code = value + 1
        return self.u(code.bit_length() - 1, 0).u(code.bit_length(), code)

    def se(self, value: int) -> BitWriter:
        return self.ue(2 * value - 1 if value > 0 else -2 * value)

    def rbsp(self) -> bytes:
        """The bits written, closed by ``rbsp_trailing_bits``: a 1, then 0s up to the byte."""
        size = self.size + 1
        padding = -size % 8
        return ((self.value << 1 | 1) << padding).to_bytes((size + padding) // 8, "big")


def escape(rbsp: bytes) -> bytes:
    """Emulation prevention (§ 7.4.1): a 03 after two zeros, before any byte from 00 to 03."""
    out = bytearray()
    zeros = 0
    for byte in rbsp:
        if zeros >= 2 and byte <= 3:
            out.append(3)
            zeros = 0
        out.append(byte)
        zeros = zeros + 1 if byte == 0 else 0
    return bytes(out)


def nal(kind: int, rbsp: bytes, *, ref_idc: int = 3) -> bytes:
    """A NAL unit: its header byte, then its RBSP escaped."""
    return bytes([ref_idc << 5 | kind]) + escape(rbsp)


def _trailing_zeros(value: int) -> int:
    return (value & -value).bit_length() - 1


def _write_hrd(bits: BitWriter, schedules: Sequence[tuple[int, int, bool]]) -> None:
    """``hrd_parameters()`` giving exactly these (rate, buffer, cbr), as x264 scales them."""
    rate_scale = max(0, min(15, min(_trailing_zeros(rate) for rate, _, _ in schedules) - 6))
    size_scale = max(0, min(15, min(_trailing_zeros(size) for _, size, _ in schedules) - 4))
    bits.ue(len(schedules) - 1).u(4, rate_scale).u(4, size_scale)
    for rate, size, cbr in schedules:
        assert rate % (1 << (6 + rate_scale)) == 0 and size % (1 << (4 + size_scale)) == 0
        bits.ue((rate >> (6 + rate_scale)) - 1).ue((size >> (4 + size_scale)) - 1).flag(cbr)
    bits.u(5, 23).u(5, 23).u(5, 23).u(5, 24)


@dataclass
class SpsSpec:
    """A sequence parameter set to write; by default that of a Blu-ray stream made by x264 with
    bdmvkit's settings: High 4.1, 1920×1080, 23.976 fps, 40 Mbit/s peak and 30 Mbit buffer.
    """

    profile_idc: int = 100
    constraint_flags: int = 0
    level_idc: int = 41
    sps_id: int = 0
    chroma_format_idc: int = 1
    bit_depth: int = 8
    scaling_lists: bool = False
    log2_max_frame_num: int = 9
    poc_type: int = 0
    #: Type 0: the bits of ``pic_order_cnt_lsb``; type 1: ``delta_pic_order_always_zero_flag``.
    log2_max_poc_lsb: int = 6
    delta_always_zero: bool = False
    max_num_ref_frames: int = 4
    #: ``gaps_in_frame_num_value_allowed_flag``.
    gaps_allowed: bool = False
    width_mbs: int = 120
    height_map_units: int = 68
    frame_mbs_only: bool = True
    #: ``mb_adaptive_frame_field_flag``, written when the pictures may be interlaced.
    mbaff: bool = True
    #: ``separate_colour_plane_flag``, written for 4:4:4.
    separate_colour_plane: bool = False
    crop: tuple[int, int, int, int] | None = (0, 0, 0, 4)
    vui: bool = True
    sar_idc: int | None = 1
    extended_sar: tuple[int, int] = (0, 0)
    colour: tuple[int, int, int] | None = (1, 1, 1)
    timing: tuple[int, int, bool] | None = (1001, 48000, True)
    nal_hrd: tuple[tuple[int, int, bool], ...] | None = ((40_000_000, 30_000_000, False),)
    vcl_hrd: tuple[tuple[int, int, bool], ...] | None = None
    pic_struct_present: bool = False
    restriction: tuple[int, int] | None = (2, 4)

    def nal(self) -> bytes:
        bits = BitWriter().u(8, self.profile_idc).u(8, self.constraint_flags)
        bits.u(8, self.level_idc).ue(self.sps_id)
        if self.profile_idc in (100, 110, 122, 244):
            bits.ue(self.chroma_format_idc)
            if self.chroma_format_idc == 3:
                bits.flag(self.separate_colour_plane)
            bits.ue(self.bit_depth - 8).ue(self.bit_depth - 8).flag(False)
            bits.flag(self.scaling_lists)
            if self.scaling_lists:  # a flat list of 16s for the first 4×4 and the first 8×8
                for index in range(8):
                    bits.flag(index in (0, 6))
                    if index in (0, 6):
                        bits.se(8)
                        for _ in range(15 if index < 6 else 63):
                            bits.se(0)
        bits.ue(self.log2_max_frame_num - 4).ue(self.poc_type)
        if self.poc_type == 0:
            bits.ue(self.log2_max_poc_lsb - 4)
        elif self.poc_type == 1:
            bits.flag(self.delta_always_zero).se(-2).se(1).ue(2).se(3).se(-5)
        bits.ue(self.max_num_ref_frames).flag(self.gaps_allowed)
        bits.ue(self.width_mbs - 1).ue(self.height_map_units - 1).flag(self.frame_mbs_only)
        if not self.frame_mbs_only:
            bits.flag(self.mbaff)
        bits.flag(True).flag(self.crop is not None)  # direct_8x8_inference_flag, cropping
        for offset in self.crop or ():
            bits.ue(offset)
        bits.flag(self.vui)
        if self.vui:
            self._vui(bits)
        return nal(7, bits.rbsp())

    def _vui(self, bits: BitWriter) -> None:
        bits.flag(self.sar_idc is not None)
        if self.sar_idc is not None:
            bits.u(8, self.sar_idc)
            if self.sar_idc == 255:
                bits.u(16, self.extended_sar[0]).u(16, self.extended_sar[1])
        bits.flag(False).flag(self.colour is not None)  # overscan, video signal type
        if self.colour is not None:
            bits.u(3, 5).flag(False).flag(True)
            for value in self.colour:
                bits.u(8, value)
        bits.flag(False).flag(self.timing is not None)  # chroma location, timing
        if self.timing is not None:
            units, scale, fixed = self.timing
            bits.u(32, units).u(32, scale).flag(fixed)
        for hrd in (self.nal_hrd, self.vcl_hrd):
            bits.flag(hrd is not None)
            if hrd is not None:
                _write_hrd(bits, hrd)
        if self.nal_hrd is not None or self.vcl_hrd is not None:
            bits.flag(False)  # low_delay_hrd_flag
        bits.flag(self.pic_struct_present).flag(self.restriction is not None)
        if self.restriction is not None:
            bits.flag(True).ue(0).ue(0).ue(16).ue(16)
            bits.ue(self.restriction[0]).ue(self.restriction[1])


def pps_nal(
    *,
    pps_id: int = 0,
    sps_id: int = 0,
    cabac: bool = True,
    bottom_field_pic_order: bool = False,
    slice_groups: int = 1,
    group_map: Callable[[BitWriter], object] | None = None,
    default_refs: tuple[int, int] = (1, 1),
    weighted_pred: bool = False,
    weighted_bipred_idc: int = 0,
    deblocking_control: bool = True,
    redundant_pic_cnt: bool = False,
) -> bytes:
    """A picture parameter set (§ 7.3.2.2); with several ``slice_groups``, ``group_map`` writes
    their ``slice_group_map_type`` and what follows it.
    """
    bits = BitWriter().ue(pps_id).ue(sps_id).flag(cabac).flag(bottom_field_pic_order)
    bits.ue(slice_groups - 1)
    if slice_groups > 1:
        assert group_map is not None
        group_map(bits)
    bits.ue(default_refs[0] - 1).ue(default_refs[1] - 1)
    bits.flag(weighted_pred).u(2, weighted_bipred_idc)
    bits.se(0).se(0).se(0)  # pic_init_qp_minus26, pic_init_qs_minus26, chroma_qp_index_offset
    bits.flag(deblocking_control).flag(False).flag(redundant_pic_cnt)
    return nal(8, bits.rbsp())


#: ``slice_type`` of each kind of slice (the value + 5 says that the whole picture is of it).
_SLICE_TYPES = {"P": 0, "B": 1, "I": 2, "SI": 4}
#: The recovery point message of an SEI (payload type 6), as x264 writes it at the first picture of
#: an open GOP: recovery_frame_cnt 0, exact_match_flag 1, broken_link_flag 0,
#: changing_slice_group_idc 0, then the bit that ends the payload and its alignment (§ D.1.8).
RECOVERY_POINT = (6, b"\xc4")
#: Bytes standing for the coded macroblocks: zero runs that the escaping must keep apart.
_SLICE_DATA = b"\x5a\x00\x00\x00\x01\x02\x00\x00\x03\xa5" * 3


def pps_nal(pps_id: int = 0, sps_id: int = 0) -> bytes:
    """A picture parameter set (§ 7.3.2.2): number ``pps_id``, naming the SPS ``sps_id``."""
    return nal(8, BitWriter().ue(pps_id).ue(sps_id).flag(True).rbsp())


def annex_b(*units: bytes) -> bytes:
    """NAL units one after the other, each behind its start code (an access unit, as ffmpeg
    writes it, when they are the units of a picture)."""
    return b"".join(b"\x00\x00\x00\x01" + unit for unit in units)


def slice_nal(
    first_mb: int,
    kind: str = "P",
    *,
    idr: bool = False,
    same: bool = True,
    field_pic: bool | None = None,
    bottom_field: bool = False,
    frame_num_bits: int = 9,
    colour_plane: int | None = None,
    pps_id: int = 0,
) -> bytes:
    """A slice: its first fields (where it starts, its type, the PPS ``pps_id`` that it names),
    then stand-in data.

    ``field_pic``: when it is given the header goes on as the syntax of a stream that may be
    interlaced has it (§ 7.3.3): ``colour_plane`` (``colour_plane_id``, with separate colour
    planes), ``frame_num`` of ``frame_num_bits`` bits, ``field_pic_flag`` and, for a field,
    ``bottom_field_flag``. Left out, the bytes after the PPS id are a stand-in.
    """
    slice_type = _SLICE_TYPES[kind] + (5 if same else 0)
    head = BitWriter().ue(first_mb).ue(slice_type).ue(pps_id)
    if field_pic is not None:
        if colour_plane is not None:
            head.u(2, colour_plane)
        head.u(frame_num_bits, 0 if idr else 3).flag(field_pic)
        if field_pic:
            head.flag(bottom_field)
    head.ue(0)
    return nal(5 if idr else 1, head.rbsp() + _SLICE_DATA, ref_idc=0 if kind == "B" else 2)


def sei(*messages: tuple[int, bytes]) -> bytes:
    """An SEI NAL unit that holds ``messages`` (payload type, payload), each as § 7.3.2.3.1 writes
    it: its type, then its size, each as many bytes of 0xFF as it takes (255 each) and a last one.
    """
    body = bytearray()
    for kind, payload in messages:
        for number in (kind, len(payload)):
            body += b"\xff" * (number // 255) + bytes([number % 255])
        body += payload
    return nal(6, bytes(body) + b"\x80", ref_idc=0)


def access_unit(
    kind: str = "P",
    *,
    idr: bool = False,
    slices: int = 4,
    aud: bool = True,
    sps: bytes | None = None,
    pps: bool | bytes | None = None,
    pps_id: int = 0,
    recovery: bool = False,
    twice: bool = False,
    macroblocks: int = 8160,
    field_pic: bool | None = None,
    bottom_field: bool = False,
) -> bytes:
    """A picture as a stream carries it: its delimiter, the parameter sets before an IDR picture
    (``sps``, and the PPS that goes with it unless ``pps`` is false; ``pps`` true: a PPS alone,
    PPS 0 of SPS 0, and ``pps`` as bytes: that NAL unit, see :func:`pps_nal`), a recovery point
    SEI message if it is the first picture of an open GOP (``recovery``), the same sets again
    behind it if ``twice`` (what two filters that each put the sets ahead of a picture make of one
    that has a message ahead of its slices), its slices spread over its ``macroblocks`` and naming
    the PPS ``pps_id``; ``field_pic``: see :func:`slice_nal`.
    """
    units = [nal(9, BitWriter().u(3, 7).rbsp(), ref_idc=0)] if aud else []
    sets = [] if sps is None else [sps]
    if pps or (pps is None and sps is not None):
        sets.append(pps if isinstance(pps, bytes) else pps_nal())
    units += sets
    if recovery:
        units.append(sei(RECOVERY_POINT))
    if twice:
        units += sets
    units += [
        slice_nal(
            index * macroblocks // slices,
            "I" if idr else kind,
            idr=idr,
            field_pic=field_pic,
            bottom_field=bottom_field,
            pps_id=pps_id,
        )
        for index in range(slices)
    ]
    return annex_b(*units)


VIDEO_PID = 0x1011


def ts_packet(pid: int, payload: bytes, *, start: bool, rai: bool, counter: int) -> bytes:
    """A source packet (ATS 0) carrying ``payload``, its adaptation field filling the rest."""
    room = 184 - len(payload)
    assert room >= (2 if rai else 0), room
    if room == 0:
        control, field = 0x10, b""
    elif room == 1:
        control, field = 0x30, b"\x00"
    else:
        flags = 0x40 if rai else 0x00
        control, field = 0x30, bytes([room - 1, flags]) + b"\xff" * (room - 2)
    header = bytes([0x47, (0x40 if start else 0) | pid >> 8, pid & 0xFF, control | counter & 0x0F])
    return bytes(4) + header + field + payload


def pes_packet(unit: bytes, pts: int) -> bytes:
    """A video PES packet of unbounded length (as ffmpeg writes them) with its PTS."""
    stamp = bytes(
        [
            0x21 | (pts >> 29) & 0x0E,
            (pts >> 22) & 0xFF,
            0x01 | (pts >> 14) & 0xFE,
            (pts >> 7) & 0xFF,
            0x01 | (pts << 1) & 0xFE,
        ]
    )
    return b"\x00\x00\x01\xe0\x00\x00\x80\x80\x05" + stamp + unit


def video_clip(
    path: Path, units: Sequence[tuple[bytes, int, bool]], *, audio_every: int = 0
) -> Path:
    """A clip whose video stream carries ``units``: (access unit, PTS at 90 kHz, random access),
    one PES packet each, as ffmpeg writes them; with ``audio_every``, a packet of another stream
    after every so many video packets.
    """
    out = bytearray()
    count = 0
    for unit, pts, rai in units:
        pes = pes_packet(unit, pts)
        first = True
        while pes:
            size = min(len(pes), 182 if first and rai else 184)
            out += ts_packet(VIDEO_PID, pes[:size], start=first, rai=first and rai, counter=count)
            pes, first, count = pes[size:], False, count + 1
            if audio_every and count % audio_every == 0:
                out += ts_packet(0x1100, bytes(184), start=False, rai=False, counter=count)
    path.write_bytes(bytes(out))
    return path


@pytest.fixture
def avc() -> SimpleNamespace:
    """Writers of H.264 streams and of the clips that carry them (see above)."""
    return SimpleNamespace(
        BitWriter=BitWriter,
        Sps=SpsSpec,
        nal=nal,
        pps=pps_nal,
        escape=escape,
        pps=pps_nal,
        annex_b=annex_b,
        sei=sei,
        recovery_point=RECOVERY_POINT,
        slice=slice_nal,
        access_unit=access_unit,
        ts_packet=ts_packet,
        pes=pes_packet,
        clip=video_clip,
    )


# The fixtures of the tests of the writer (a simulated bdmvkit, the plan of the sample project):
# defined in writer_support.py, which the tests of the 720 writer use as well. The plan of a movie
# whose copy has an open GOP: open_gop_support.py.
from .open_gop_support import copying  # noqa: E402, F401
from .writer_support import fake_kit, fake_loudness, prepared  # noqa: E402, F401
