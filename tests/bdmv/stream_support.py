"""H.264 pictures with the whole of their slice headers, written bit by bit: what the tests of the
slice headers (``bdmv/h264_headers.py``) and of the first picture of a copied video
(``bdmv/idr_start.py``) share.

A picture (:class:`Pic`) says what its header holds (its type, its order of display, how it marks
the reference pictures, how it orders its lists) and :func:`access_units` writes the pictures of a
stream in the order of decoding, ``frame_num`` chained as an encoder chains it. The slice data
behind each header is a run of bytes that stands for the macroblocks (it is not coded: nothing
here is decoded): what a rewriting must keep is kept, bit for bit, and these helpers can say it.
The macroblocks of a CAVLC slice may instead be I_PCM macroblocks (``Pic.pcm``), whose samples
are padded to a byte of the RBSP, so that they say whether the data was moved by whole bytes.
"""

from __future__ import annotations

import random
from collections.abc import Sequence
from dataclasses import dataclass

from bdstyler.bdmv.h264 import BitReader, NalType, Pps, Sps, nal_units, parse_pps, parse_sps
from bdstyler.bdmv.h264_headers import SliceHeader, parse_slice_header

from .conftest import BitWriter, SpsSpec, nal, pps_nal

Modification = tuple[int, int]
Operation = tuple[int, ...]
Modifications = tuple[tuple[Modification, ...], tuple[Modification, ...]]

START = b"\x00\x00\x00\x01"
SHORT_START = b"\x00\x00\x01"
#: ``slice_type`` of each kind of slice (table 7-6).
_SLICE_TYPES = {"P": 0, "B": 1, "I": 2, "SP": 3, "SI": 4}
#: Macroblocks that a slice of the stand-in picture holds: where the next one starts.
_MB_PER_SLICE = 8
#: ``mb_type`` of an I_PCM macroblock in a slice of each type (tables 7-11, 7-13 and 7-14: 25 after
#: the 5 types of P macroblocks or the 23 of B macroblocks), and the samples that it holds: the
#: 256 of luma and the 64 of each chroma component of a macroblock (4:2:0, 8 bits).
_PCM_TYPES = {"I": 25, "P": 30, "B": 48}
_PCM_SAMPLES = 384


@dataclass(frozen=True)
class Coding:
    """The parameter sets of a stream, and what the header of each of its slices depends on."""

    cabac: bool = True
    log2_max_frame_num: int = 4
    log2_max_poc_lsb: int = 6
    max_refs: int = 3
    poc_type: int = 0
    frame_mbs_only: bool = True
    separate_planes: bool = False
    default_refs: tuple[int, int] = (1, 1)
    weighted_pred: bool = False
    weighted_bipred_idc: int = 0
    deblocking_control: bool = True
    bottom_field_pic_order: bool = False
    redundant_pic_cnt: bool = False
    gaps_allowed: bool = False

    @property
    def max_frame_num(self) -> int:
        return 1 << self.log2_max_frame_num

    @property
    def max_lsb(self) -> int:
        return 1 << self.log2_max_poc_lsb

    def sps(self, *, sps_id: int = 0, max_refs: int | None = None) -> bytes:
        """The SPS: 64×64 pixels, no VUI, High profile (4:4:4 when the planes are coded apart)."""
        planes = self.separate_planes
        return SpsSpec(
            profile_idc=244 if planes else 100,
            chroma_format_idc=3 if planes else 1,
            separate_colour_plane=planes,
            sps_id=sps_id,
            log2_max_frame_num=self.log2_max_frame_num,
            poc_type=self.poc_type,
            log2_max_poc_lsb=self.log2_max_poc_lsb,
            max_num_ref_frames=self.max_refs if max_refs is None else max_refs,
            gaps_allowed=self.gaps_allowed,
            width_mbs=4,
            height_map_units=4,
            frame_mbs_only=self.frame_mbs_only,
            crop=None,
            vui=False,
        ).nal()

    def pps(self, *, pps_id: int = 0, sps_id: int = 0) -> bytes:
        return pps_nal(
            pps_id=pps_id,
            sps_id=sps_id,
            cabac=self.cabac,
            bottom_field_pic_order=self.bottom_field_pic_order,
            default_refs=self.default_refs,
            weighted_pred=self.weighted_pred,
            weighted_bipred_idc=self.weighted_bipred_idc,
            deblocking_control=self.deblocking_control,
            redundant_pic_cnt=self.redundant_pic_cnt,
        )

    def parsed(self) -> tuple[Sps, Pps]:
        """The SPS and the PPS, read by the code under test."""
        return parse_sps(self.sps()), parse_pps(self.pps())


@dataclass(frozen=True)
class Pic:
    """A picture of a stream, in the order of decoding."""

    kind: str = "P"
    #: Order of display, in any unit that the pictures share: ``pic_order_cnt_lsb`` is this number
    #: modulo the range of the lsb.
    poc: int = 0
    ref: bool = True
    idr: bool = False
    #: ``None``: ``PrevRefFrameNum + 1`` (0 for an IDR picture and for the first picture).
    frame_num: int | None = None
    #: ``memory_management_control_operation`` and their arguments; ``None``: sliding window.
    ops: tuple[Operation, ...] | None = None
    #: ``ref_pic_list_modification`` of list 0 and of list 1.
    mods: Modifications = ((), ())
    #: ``num_ref_idx_active`` of the two lists, when the slice overrides the PPS.
    active: tuple[int, int] | None = None
    slices: int = 1
    idr_pic_id: int = 0
    #: The SEI messages in front of the slices: (payloadType, payload), in one NAL unit.
    messages: tuple[tuple[int, bytes], ...] = ()
    #: The parameter sets in front of the slices (the first picture of a stream has them anyway).
    sets: bool = False
    aud: bool = True
    #: NAL units behind the slices (end of sequence…), complete with their header byte.
    after: tuple[bytes, ...] = ()
    #: ``disable_deblocking_filter_idc``, when the PPS has the control of the filter: 0 (the filter
    #: is on, and the two offsets follow), 1 (off, nothing follows), 2 (on, but not across the edges
    #: of slices, and the two offsets follow).
    deblock: int = 0
    #: ``delta_pic_order_cnt_bottom``, ``redundant_pic_cnt`` and ``field_pic_flag``, when the
    #: parameter sets have the field.
    delta_bottom: int = 0
    redundant: int = 0
    field: bool = False
    #: Every slice says its own type (a ``slice_type`` below 5).
    mixed_types: bool = False
    #: The type of each slice, when they are not all ``kind``.
    kinds: tuple[str, ...] | None = None
    #: Bytes that stand for the macroblocks of a slice; ``None``: made from ``seed``, which also
    #: gives the weights of a ``pred_weight_table``.
    data: bytes | None = None
    seed: int = 0
    #: The macroblocks of every slice of a CAVLC picture, as that many I_PCM macroblocks (§ 7.3.5)
    #: instead of ``data``: each is its type, the zero bits that fill the byte of the RBSP that it
    #: is in (so that they depend on the length of the header) and its samples; ``0``: ``data``.
    pcm: int = 0


def _bytes_of(bits: BitWriter) -> bytes:
    padding = -bits.size % 8
    return (bits.value << padding).to_bytes((bits.size + padding) // 8, "big")


def stand_in(seed: int, size: int = 40) -> bytes:
    """Bytes that stand for the coded macroblocks: some zero runs, no final zero byte."""
    rng = random.Random(seed)
    data = bytes(rng.choice((0, 0, 1, 2, 3, 0x55, 0xA7, 0xFF, 0x80)) for _ in range(size))
    return data[:-1] + b"\xa5"


def pcm_samples(pic: Pic, index: int = 0) -> list[bytes]:
    """The samples of the I_PCM macroblocks of the slice number ``index`` of ``pic``."""
    rng = random.Random(1000 * pic.seed + index)
    return [rng.randbytes(_PCM_SAMPLES) for _ in range(pic.pcm)]


def _weights(bits: BitWriter, count: int, seed: int) -> None:
    """The ``pred_weight_table`` of ``count`` entries in a list (chroma format 4:2:0)."""
    rng = random.Random(seed)
    for _ in range(count):
        luma = rng.random() < 0.5
        bits.flag(luma)
        if luma:
            bits.se(rng.randint(-20, 20)).se(rng.randint(-20, 20))
        chroma = rng.random() < 0.5
        bits.flag(chroma)
        if chroma:
            for _ in range(4):
                bits.se(rng.randint(-20, 20))


def slice_nal(
    pic: Pic,
    coding: Coding,
    *,
    frame_num: int,
    first_mb: int = 0,
    index: int = 0,
    kind: str | None = None,
    pps_id: int = 0,
) -> bytes:
    """The NAL unit of one slice of ``pic`` whose ``frame_num`` is ``frame_num`` (and whose
    picture parameter set is the one of the number ``pps_id``): its whole header (§ 7.3.3), then
    the data that stands for its macroblocks.
    """
    kind = kind or pic.kind
    bits = BitWriter().ue(first_mb)
    bits.ue(_SLICE_TYPES[kind] + (0 if pic.mixed_types else 5)).ue(pps_id)
    if coding.separate_planes:
        bits.u(2, 0)  # colour_plane_id
    bits.u(coding.log2_max_frame_num, frame_num)
    if not coding.frame_mbs_only:
        bits.flag(pic.field)
        if pic.field:
            bits.flag(False)  # bottom_field_flag
    if pic.idr:
        bits.ue(pic.idr_pic_id)
    if coding.poc_type == 0:
        bits.u(coding.log2_max_poc_lsb, pic.poc % coding.max_lsb)
        if coding.bottom_field_pic_order and not pic.field:
            bits.se(pic.delta_bottom)
    elif coding.poc_type == 1:
        bits.se(0)  # delta_pic_order_cnt[0]
    if coding.redundant_pic_cnt:
        bits.ue(pic.redundant)
    inter = kind in ("P", "B", "SP")
    if kind == "B":
        bits.flag(True)  # direct_spatial_mv_pred_flag
    active = pic.active or coding.default_refs
    if inter:
        bits.flag(pic.active is not None)
        if pic.active is not None:
            bits.ue(pic.active[0] - 1)
            if kind == "B":
                bits.ue(pic.active[1] - 1)
        for number in range(2 if kind == "B" else 1):
            operations = pic.mods[number]
            bits.flag(bool(operations))
            if operations:
                for idc, value in operations:
                    bits.ue(idc).ue(value)
                bits.ue(3)
    if (coding.weighted_pred and kind in ("P", "SP")) or (
        coding.weighted_bipred_idc == 1 and kind == "B"
    ):
        bits.ue(5).ue(5)  # luma_log2_weight_denom, chroma_log2_weight_denom
        for number in range(2 if kind == "B" else 1):
            _weights(bits, active[number], pic.seed + number)
    if pic.ref:
        if pic.idr:
            bits.flag(False).flag(False)
        elif pic.ops is None:
            bits.flag(False)
        else:
            bits.flag(True)
            for operation in pic.ops:
                for number in operation:
                    bits.ue(number)
            bits.ue(0)
    if coding.cabac and inter:
        bits.ue(1)  # cabac_init_idc
    bits.se(-3)  # slice_qp_delta
    if kind == "SP":
        bits.flag(False)  # sp_for_switch_flag
    if kind in ("SP", "SI"):
        bits.se(0)  # slice_qs_delta
    if coding.deblocking_control:
        bits.ue(pic.deblock)
        if pic.deblock != 1:
            bits.se(1).se(-1)  # slice_alpha_c0_offset_div2, slice_beta_offset_div2
    data = pic.data if pic.data is not None else stand_in(1000 * pic.seed + index)
    if coding.cabac:
        if pic.pcm:
            raise ValueError("I_PCM macroblocks are written for CAVLC only")
        # slice_data() starts on a byte: one bits fill the one that the header ends in
        padding = -bits.size % 8
        bits.u(padding, (1 << padding) - 1)
        rbsp = _bytes_of(bits) + data
    elif pic.pcm:
        for samples in pcm_samples(pic, index):
            if kind != "I":
                bits.ue(0)  # mb_skip_run
            bits.ue(_PCM_TYPES[kind])  # mb_type
            bits.u(-bits.size % 8, 0)  # pcm_alignment_zero_bit
            bits.u(8 * len(samples), int.from_bytes(samples, "big"))
        bits.u(1, 1)
        rbsp = _bytes_of(bits)
    else:
        # CAVLC: the data goes on from the bit where the header ends, then the stop bit
        trim = (pic.seed + index) % 8
        bits.u(8 * len(data) - trim, int.from_bytes(data, "big") >> trim)
        bits.u(1, 1)
        rbsp = _bytes_of(bits)
    nal_ref_idc = 0 if not pic.ref else (3 if pic.idr or pic.kind == "I" else 2)
    unit = nal(NalType.IDR if pic.idr else NalType.SLICE, rbsp, ref_idc=nal_ref_idc)
    # a NAL unit does not end with a zero byte (cabac_zero_words): a byte of 3 follows it (7.4.1)
    return unit + b"\x03" if unit.endswith(b"\x00") else unit


def sei_of(messages: Sequence[tuple[int, bytes]]) -> bytes:
    """A SEI NAL unit with these messages: its type and size are written as a run of 0xff bytes
    and a last byte (§ 7.3.2.3.1).
    """
    rbsp = bytearray()
    for kind, payload in messages:
        for number in (kind, len(payload)):
            rbsp += b"\xff" * (number // 255) + bytes([number % 255])
        rbsp += payload
    rbsp += b"\x80"
    return nal(NalType.SEI, bytes(rbsp), ref_idc=0)


def access_units(
    pictures: Sequence[Pic], coding: Coding, *, sets: tuple[bytes, bytes] | None = None
) -> list[bytes]:
    """The pictures as the access units of a byte stream, in the order given (the order of
    decoding); each has its delimiter, the first has the parameter sets, then come the SEI
    message of a picture and its slices. ``frame_num`` goes on from the last reference picture;
    ``sets``: the SPS and the PPS to write instead of those of ``coding``.
    """
    sps, pps = sets or (coding.sps(), coding.pps())
    units: list[bytes] = []
    previous = 0
    for position, pic in enumerate(pictures):
        if pic.idr:
            frame_num = 0
        elif pic.frame_num is not None:
            frame_num = pic.frame_num
        else:
            frame_num = 0 if position == 0 else (previous + 1) % coding.max_frame_num
        if pic.ref:
            previous = frame_num
        nals: list[bytes] = []
        if pic.aud:
            nals.append(nal(NalType.AUD, BitWriter().u(3, 7).rbsp(), ref_idc=0))
        if pic.sets or position == 0:
            nals += [sps, pps]
        if pic.messages:
            nals.append(sei_of(pic.messages))
        for index in range(pic.slices):
            nals.append(
                slice_nal(
                    pic,
                    coding,
                    frame_num=frame_num,
                    first_mb=index * _MB_PER_SLICE,
                    index=index,
                    kind=pic.kinds[index] if pic.kinds else None,
                )
            )
        nals += pic.after
        units.append(_join(nals))
    return units


def _join(nals: Sequence[bytes]) -> bytes:
    """NAL units in a byte stream: four bytes of start code, three before a slice that is not the
    first of its picture (how x264 writes them).
    """
    out = bytearray()
    slices = 0
    for unit in nals:
        is_slice = unit[0] & 0x1F in (NalType.SLICE, NalType.IDR)
        out += SHORT_START if is_slice and slices else START
        out += unit
        slices += is_slice
    return bytes(out)


# --------------------------------------------------------------------------- #
# Reading what the code under test wrote
# --------------------------------------------------------------------------- #
def nals_of(unit: bytes) -> list[bytes]:
    """The NAL units of an access unit (a byte stream), each with its header byte."""
    return [unit[start:end] for start, end in nal_units(unit)]


def kinds_of(unit: bytes) -> list[int]:
    """The ``nal_unit_type`` of each NAL unit of an access unit."""
    return [unit_[0] & 0x1F for unit_ in nals_of(unit)]


def headers_of(unit: bytes, coding: Coding) -> list[SliceHeader]:
    """The header of each slice of an access unit."""
    sps, pps = coding.parsed()
    return [
        parse_slice_header(unit_, sps, pps)
        for unit_ in nals_of(unit)
        if unit_[0] & 0x1F in (NalType.SLICE, NalType.IDR)
    ]


def slice_data(header: SliceHeader, *, cabac: bool) -> bytes | str:
    """What a slice header leaves of its slice, which a rewriting of the header must not change:
    CABAC data (the bytes from the byte where it starts) or the bits that CAVLC data and its stop
    bit are, as a string.
    """
    if cabac:
        return header.rbsp[(header.data_at + 7) >> 3 :]
    bits = bin(int.from_bytes(header.rbsp, "big") | 1 << 8 * len(header.rbsp))[3:]
    return bits[header.data_at :].rstrip("0")


def pcm_read(header: SliceHeader, kind: str, count: int) -> list[bytes]:
    """The samples of the ``count`` I_PCM macroblocks of a slice of type ``kind`` that ``Pic.pcm``
    wrote, read as § 7.3.5 says (the one syntax that this reader knows of the macroblock layer):
    the padding comes from the position in the RBSP, not from anything that was written. A slice
    whose data was moved by other than whole bytes does not read so: ``AssertionError``.
    """
    bits = BitReader(header.rbsp)
    bits.u(header.data_at)
    found = []
    for number in range(count):
        if kind != "I":
            assert bits.ue() == 0, f"macroblock {number}: mb_skip_run"
        assert bits.ue() == _PCM_TYPES[kind], f"macroblock {number}: mb_type is not I_PCM"
        assert bits.u(-bits.position % 8) == 0, f"macroblock {number}: pcm_alignment_zero_bit"
        found.append(bytes(bits.u(8) for _ in range(_PCM_SAMPLES)))
    assert bits.u(1) == 1, "the stop bit"
    return found


def marking_problems(pictures: Sequence[SliceHeader], coding: Coding) -> list[str]:
    """What is wrong in the numbers and the marking of the pictures of a stream, given the first
    slice header of each, in the order of decoding: a ``frame_num`` that is not the one that the
    chain asks for, an operation that unmarks a picture that is not a reference, more reference
    pictures than the SPS allows. (Written after what a decoder keeps, not after the code under
    test: it does not look at anything but the headers.)
    """
    problems: list[str] = []
    references: list[int] = []  # ``frame_num`` of the short-term pictures, the oldest first
    previous: int | None = None
    for number, header in enumerate(pictures):
        if header.is_idr:
            references, previous = [], 0
            if header.frame_num:
                problems.append(f"picture {number}: an IDR picture of frame_num {header.frame_num}")
        elif previous is not None:
            wanted = (previous + 1) % coding.max_frame_num
            if header.frame_num != wanted:
                problems.append(f"picture {number}: frame_num {header.frame_num}, not {wanted}")
        if not header.nal_ref_idc:
            continue
        if header.adaptive_marking:
            for kind, *arguments in header.operations:
                assert kind == 1, kind
                target = (header.frame_num - arguments[0] - 1) % coding.max_frame_num
                if target in references:
                    references.remove(target)
                else:
                    problems.append(f"picture {number}: an operation unmarks {target}: absent")
        elif not header.is_idr and len(references) >= coding.max_refs:
            references.pop(0)
        references.append(header.frame_num)
        previous = header.frame_num
        if len(references) > coding.max_refs:
            problems.append(f"picture {number}: {len(references)} reference pictures")
    return problems
