"""H.264 streams read as far as a copy onto a Blu-ray needs: parameter sets and slice headers.

ITU-T H.264 (ISO/IEC 14496-10), byte stream of its annex B — the form a BDAV transport stream
carries. Copying a video onto the disc without encoding it again (``bdmv/video_copy.py``) must
check what is written *in the stream*, which ffprobe does not report: the sequence parameter set
(SPS, § 7.3.2.1) and its video usability information (VUI, annex E) give the profile, the level,
the size of the picture, the reference frames, the frame rate and the hypothetical reference
decoder (HRD: peak rate and buffer, annex C); the header of each slice (§ 7.3.3) says where it
starts in its picture and its type (I, P, B). Nothing is decoded. The SPS also says how the
pictures are numbered (``frame_num``, the order of display) and the picture parameter set (PPS,
§ 7.3.2.2) which tools a slice header goes on with: what ``bdmv/idr_start.py`` needs to renumber a
stream (``bdmv/h264_headers.py`` reads and writes the whole slice header).

Pure Python, without ffmpeg: the tests write their streams bit by bit.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import suppress
from dataclasses import dataclass
from enum import IntEnum
from fractions import Fraction

from bdstyler.i18n import tr

__all__ = [
    "SEI_RECOVERY_POINT",
    "AccessUnitHead",
    "BitReader",
    "FieldSlice",
    "H264Error",
    "Hrd",
    "NalType",
    "ParameterSets",
    "Pps",
    "SliceStart",
    "SliceType",
    "Sps",
    "access_unit_head",
    "complementary_fields",
    "nal_units",
    "parse_field",
    "parse_pps",
    "parse_slice_start",
    "parse_sps",
    "profile_name",
    "sei_payload_types",
    "unescape",
]

#: ``payloadType`` of the recovery point SEI message (annex D, table D-1): the picture that it
#: goes with is a place where decoding may start, which an I picture that is not an IDR picture
#: (the first of an open GOP) needs to say, as nothing else in its NAL unit types does.
SEI_RECOVERY_POINT = 6
_START_CODE = b"\x00\x00\x01"
_EMULATION_PREVENTION = b"\x00\x00\x03"
#: Profiles whose SPS gives the chroma format, the bit depths and the scaling matrices.
_HIGH_PROFILES = frozenset({100, 110, 122, 244, 44, 83, 86, 118, 128, 138, 139, 134, 135})
_PROFILE_NAMES = {
    66: "Baseline",
    77: "Main",
    88: "Extended",
    100: "High",
    110: "High 10",
    122: "High 4:2:2",
    244: "High 4:4:4 Predictive",
    44: "CAVLC 4:4:4 Intra",
}
#: Sample aspect ratio of each ``aspect_ratio_idc`` from 1 to 16 (table E-1).
_SAMPLE_ASPECT_RATIOS = {
    1: (1, 1),
    2: (12, 11),
    3: (10, 11),
    4: (16, 11),
    5: (40, 33),
    6: (24, 11),
    7: (20, 11),
    8: (32, 11),
    9: (80, 33),
    10: (18, 11),
    11: (15, 11),
    12: (64, 33),
    13: (160, 99),
    14: (4, 3),
    15: (3, 2),
    16: (2, 1),
}
_EXTENDED_SAR = 255
#: (SubWidthC, SubHeightC) of each chroma format (table 6-1).
_CHROMA_SUBSAMPLING = {1: (2, 2), 2: (2, 1), 3: (1, 1)}
#: Bytes of a slice NAL unit read for its first fields: far more than they ever take.
_SLICE_START_BYTES = 32
#: Bytes of an SPS or a PPS read for its number: far more than the number ever takes.
_SET_START_BYTES = 16


class H264Error(ValueError):
    """A NAL unit that cannot be read: cut short, or a value the syntax does not allow."""


class NalType(IntEnum):
    """``nal_unit_type`` (table 7-1), those a Blu-ray stream may carry or must not."""

    SLICE = 1  # a slice of a picture other than IDR
    IDR = 5  # a slice of an IDR picture: nothing before it is needed to decode it and what follows
    SEI = 6
    SPS = 7
    PPS = 8
    AUD = 9  # access unit delimiter: the start of a picture
    END_OF_SEQUENCE = 10
    END_OF_STREAM = 11
    FILLER = 12
    SPS_EXTENSION = 13
    PREFIX = 14  # SVC or MVC
    SUBSET_SPS = 15  # SVC or MVC
    SLICE_EXTENSION = 20  # SVC or MVC: another layer, or the second view of a 3D picture


class SliceType(IntEnum):
    """``slice_type`` modulo 5 (table 7-6)."""

    P = 0
    B = 1
    I = 2  # noqa: E741 (the name of the standard)
    SP = 3
    SI = 4


@dataclass(frozen=True, slots=True)
class Hrd:
    """Hypothetical reference decoder of the VUI (E.1.2): for each of its delivery schedules, the
    peak rate in bit/s and the size of the coded picture buffer in bits.
    """

    bit_rates: tuple[int, ...]
    cpb_sizes: tuple[int, ...]
    cbr: tuple[bool, ...]


@dataclass(frozen=True, slots=True)
class Sps:
    """What a sequence parameter set says, as far as the copy of a stream needs."""

    profile_idc: int
    #: ``constraint_set0_flag`` to ``constraint_set5_flag``, the first one as the high bit (0x80).
    constraint_flags: int
    level_idc: int  # ten times the level: 41 for 4.1
    sps_id: int
    chroma_format_idc: int  # 0 monochrome, 1 4:2:0, 2 4:2:2, 3 4:4:4
    bit_depth_luma: int
    bit_depth_chroma: int
    log2_max_frame_num: int
    #: True: only frames are coded (progressive); False: fields or MBAFF frames may be (interlaced).
    frame_mbs_only: bool
    mb_adaptive_frame_field: bool
    max_num_ref_frames: int
    #: Size of the picture shown, after cropping.
    width: int
    height: int
    #: Sample aspect ratio (width, height); ``None``: not given, or "unspecified".
    sar: tuple[int, int] | None = None
    #: ``colour_primaries``, ``transfer_characteristics``, ``matrix_coefficients`` (E.2.1).
    colour: tuple[int, int, int] | None = None
    #: ``num_units_in_tick``, ``time_scale``, ``fixed_frame_rate_flag``.
    timing: tuple[int, int, bool] | None = None
    nal_hrd: Hrd | None = None
    vcl_hrd: Hrd | None = None
    pic_struct_present: bool = False
    max_num_reorder_frames: int | None = None
    max_dec_frame_buffering: int | None = None
    #: The three colour planes of a 4:4:4 picture are coded apart (each slice says which one).
    separate_colour_plane: bool = False
    #: ``pic_order_cnt_type`` (0, 1 or 2): how the order of display of the pictures is told
    #: (§ 8.2.1).
    poc_type: int = 0
    #: Type 0: the bits of ``pic_order_cnt_lsb`` in each slice header; 0 for the other types.
    log2_max_poc_lsb: int = 0
    #: Type 1: ``delta_pic_order_always_zero_flag``.
    delta_pic_order_always_zero: bool = False
    #: ``gaps_in_frame_num_value_allowed_flag``: ``frame_num`` may skip values (pictures that the
    #: stream leaves out on purpose, as a scalable stream does).
    gaps_in_frame_num_allowed: bool = False

    @property
    def profile(self) -> str:
        """Name of the profile: "High", "Main"…"""
        return profile_name(self.profile_idc)

    @property
    def level(self) -> str:
        """The level as it is written: "4.1", "1b"."""
        main_1b = self.profile_idc in (66, 77, 88) and self.constraint_flags & 0x10
        if self.level_idc == 9 or (self.level_idc == 11 and main_1b):
            return "1b"
        return f"{self.level_idc // 10}.{self.level_idc % 10}"

    @property
    def frame_rate(self) -> Fraction | None:
        """Frames per second that the timing gives (two ticks a frame, E.2.1); ``None``: none."""
        if self.timing is None or not self.timing[0]:
            return None
        units, scale, _ = self.timing
        return Fraction(scale, 2 * units)


@dataclass(frozen=True, slots=True)
class Pps:
    """What a picture parameter set says, as far as the header of a slice depends on it."""

    pps_id: int
    sps_id: int
    #: ``entropy_coding_mode_flag``: the slice data is CABAC coded (else CAVLC).
    cabac: bool
    #: ``bottom_field_pic_order_in_frame_present_flag``: a frame's slice header gives the order
    #: of its bottom field.
    bottom_field_pic_order_present: bool
    #: Slice groups (flexible macroblock ordering, never in a Blu-ray stream): 1 for none.
    num_slice_groups: int
    #: Reference pictures of a slice that does not say otherwise: lists 0 and 1.
    num_ref_idx_default: tuple[int, int]
    #: ``weighted_pred_flag`` (P slices) and ``weighted_bipred_idc`` (B slices: 0 none, 1
    #: explicit, 2 implicit).
    weighted_pred: bool
    weighted_bipred_idc: int
    deblocking_filter_control_present: bool
    #: ``redundant_pic_cnt_present_flag``: a slice header counts a redundant coded picture.
    redundant_pic_cnt_present: bool


@dataclass(frozen=True, slots=True)
class SliceStart:
    """The first fields of a slice header: where it starts in its picture, and its kind."""

    first_mb: int  # 0: the slice starts a picture
    slice_type: SliceType
    pps_id: int
    #: The slice is a field of its picture, not a whole frame (``field_pic_flag``); ``None``: it is
    #: not known, because no SPS was given or the header ends before the flag.
    field_pic: bool | None = None


@dataclass(frozen=True, slots=True)
class FieldSlice:
    """The first slice of a picture coded as a field: what tells the two fields of one frame."""

    frame_num: int
    bottom_field: bool
    #: The slice is of an IDR picture (``nal_unit_type`` 5).
    idr: bool


@dataclass(frozen=True, slots=True)
class AccessUnitHead:
    """What an access unit carries ahead of its first slice (§ 7.4.1.2.3), where a decoder that
    starts at its picture reads what it needs to decode it (:func:`access_unit_head`).
    """

    #: An access unit delimiter: the start of the picture.
    delimiter: bool = False
    #: The delimiter is the first NAL unit, as the format wants it: nothing comes before it.
    delimiter_first: bool = False
    #: A sequence parameter set and a picture parameter set, whichever they are.
    sps: bool = False
    pps: bool = False
    #: A recovery point SEI message (:data:`SEI_RECOVERY_POINT`).
    recovery_point: bool = False
    #: The sets that the first slice needs are there: the PPS that it names, and the SPS that this
    #: PPS names. With them in the access unit itself, a decoder can start there, whatever it has
    #: been given before; with the sets of other numbers, or only one of them, it cannot.
    parameters: bool = False
    #: A parameter set is written twice, byte for byte: not what an encoder writes.
    repeated: bool = False


def profile_name(profile_idc: int) -> str:
    """Usual name of a profile ("High"), or its number if it has none here."""
    return _PROFILE_NAMES.get(profile_idc, str(profile_idc))


def unescape(data: bytes | bytearray) -> bytes:
    """The RBSP of a NAL unit: its emulation prevention bytes (``00 00 03``) removed (§ 7.4.1)."""
    return bytes(data).replace(_EMULATION_PREVENTION, b"\x00\x00")


def nal_units(stream: bytes | bytearray) -> Iterator[tuple[int, int]]:
    """(start, end) of each NAL unit of the byte stream ``stream`` (annex B): from its header byte
    to the start code of the next one, the zero bytes in between left out.
    """
    found = stream.find(_START_CODE)
    while found >= 0:
        start = found + 3
        found = stream.find(_START_CODE, start)
        end = len(stream) if found < 0 else found
        while end > start and stream[end - 1] == 0:
            end -= 1
        if end > start:
            yield start, end


def sei_payload_types(nal: bytes | bytearray) -> list[int]:
    """The type of each message of the SEI NAL unit ``nal`` (its header byte included), in
    order (§ 7.3.2.3.1, table D-1: 5 is user data, 6 a recovery point). The messages are walked
    by their sizes, so that a byte of a payload that looks like a type is not taken for one; a
    NAL unit that ends inside a message does not list it.
    """
    data = unescape(nal[1:])
    types: list[int] = []
    at = 0
    while at < len(data) - 1:  # the last byte holds the trailing bits of the RBSP
        kind = _coded_number(data, at)
        size = None if kind is None else _coded_number(data, kind[1])
        if kind is None or size is None or size[1] + size[0] > len(data):
            break
        types.append(kind[0])
        at = size[1] + size[0]
    return types


def access_unit_head(unit: bytes | bytearray) -> AccessUnitHead:
    """What the NAL units of the access unit ``unit`` (an annex B byte stream) hold ahead of its
    first slice: its delimiter, its parameter sets (and whether they are those that the slice
    needs) and its recovery point.
    """
    delimiter = first = sps = pps = recovery = repeated = False
    written: set[bytes] = set()  # the parameter sets, as they are written
    sps_ids: set[int] = set()
    pps_names: dict[int, int] = {}  # pic_parameter_set_id → seq_parameter_set_id
    needed: int | None = None  # the PPS that the first slice names
    for index, (start, end) in enumerate(nal_units(unit)):
        kind = unit[start] & 0x1F
        if kind in (NalType.SLICE, NalType.IDR):
            needed = _slice_pps_id(unit[start:end])
            break
        if kind == NalType.AUD:
            delimiter = True
            first = first or index == 0
        elif kind in (NalType.SPS, NalType.PPS):
            nal = bytes(unit[start:end])
            repeated = repeated or nal in written
            written.add(nal)
            sps = sps or kind == NalType.SPS
            pps = pps or kind == NalType.PPS
            _note_parameter_set(nal, sps_ids, pps_names)
        elif kind == NalType.SEI and SEI_RECOVERY_POINT in sei_payload_types(unit[start:end]):
            recovery = True
    parameters = needed is not None and pps_names.get(needed) in sps_ids
    return AccessUnitHead(delimiter, first, sps, pps, recovery, parameters, repeated)


def _slice_pps_id(nal: bytes | bytearray) -> int | None:
    """``pic_parameter_set_id`` of the slice ``nal``; ``None`` if its header cannot be read."""
    try:
        return parse_slice_start(nal).pps_id
    except H264Error:
        return None


def _note_parameter_set(nal: bytes, sps_ids: set[int], pps_names: dict[int, int]) -> None:
    """Notes the number of the parameter set ``nal`` (its header byte included): the
    ``seq_parameter_set_id`` of an SPS (§ 7.3.2.1.1) goes into ``sps_ids``; for a PPS
    (§ 7.3.2.2), its ``pic_parameter_set_id`` goes into ``pps_names`` with the SPS that it names.
    A set that cannot be read is no set that a slice can refer to: nothing is noted.
    """
    bits = BitReader(unescape(nal[1:_SET_START_BYTES]))
    try:
        if nal[0] & 0x1F == NalType.SPS:
            bits.u(24)  # profile_idc, the constraint flags, level_idc
            sps_ids.add(_at_most(bits.ue(), 31, "seq_parameter_set_id"))
        else:
            pps_id = _at_most(bits.ue(), 255, "pic_parameter_set_id")
            pps_names[pps_id] = _at_most(bits.ue(), 31, "seq_parameter_set_id")
    except H264Error:
        pass


class ParameterSets:
    """The parameter sets of a stream as it is read, so that a slice is read with the SPS that
    its PPS names: a stream may hold several, and may change one as it goes.
    """

    __slots__ = ("_last", "_pps_names", "_sps")

    def __init__(self) -> None:
        self._sps: dict[int, Sps] = {}
        self._pps_names: dict[int, int] = {}  # pic_parameter_set_id -> seq_parameter_set_id
        self._last: Sps | None = None

    def note(self, nal: bytes) -> None:
        """Takes the SPS or the PPS ``nal``; one that cannot be read changes nothing."""
        if nal[0] & 0x1F == NalType.PPS:
            _note_parameter_set(nal, set(), self._pps_names)
            return
        with suppress(H264Error):
            sps = parse_sps(nal)
            self._sps[sps.sps_id] = self._last = sps

    def sps_of(self, nal: bytes | bytearray) -> Sps | None:
        """The SPS of the slice ``nal``; the last one read if its PPS or that SPS is not
        known; ``None``: no SPS yet.
        """
        pps_id = _slice_pps_id(nal)
        name = None if pps_id is None else self._pps_names.get(pps_id)
        return self._last if name is None else self._sps.get(name, self._last)


def parse_sps(nal: bytes | bytearray) -> Sps:
    """The sequence parameter set of the NAL unit ``nal`` (its header byte included)."""
    if not nal or nal[0] & 0x1F != NalType.SPS:
        raise H264Error(tr("ce n'est pas un jeu de paramètres de séquence (SPS)"))
    bits = BitReader(unescape(nal[1:]))
    profile_idc, constraint_flags, level_idc = bits.u(8), bits.u(8), bits.u(8)
    sps_id = _at_most(bits.ue(), 31, "seq_parameter_set_id")
    chroma_format_idc, depth_luma, depth_chroma, separate_planes = 1, 8, 8, False
    if profile_idc in _HIGH_PROFILES:
        chroma_format_idc = _at_most(bits.ue(), 3, "chroma_format_idc")
        if chroma_format_idc == 3:
            separate_planes = bits.flag()
        depth_luma = 8 + _at_most(bits.ue(), 6, "bit_depth_luma_minus8")
        depth_chroma = 8 + _at_most(bits.ue(), 6, "bit_depth_chroma_minus8")
        bits.flag()  # qpprime_y_zero_transform_bypass_flag
        if bits.flag():  # seq_scaling_matrix_present_flag
            for index in range(8 if chroma_format_idc != 3 else 12):
                if bits.flag():  # seq_scaling_list_present_flag
                    _skip_scaling_list(bits, 16 if index < 6 else 64)
    log2_max_frame_num = 4 + _at_most(bits.ue(), 12, "log2_max_frame_num_minus4")
    poc_type = _at_most(bits.ue(), 2, "pic_order_cnt_type")
    log2_max_poc_lsb, always_zero = 0, False
    if poc_type == 0:
        log2_max_poc_lsb = 4 + _at_most(bits.ue(), 12, "log2_max_pic_order_cnt_lsb_minus4")
    elif poc_type == 1:
        always_zero = bits.flag()  # delta_pic_order_always_zero_flag
        bits.se()  # offset_for_non_ref_pic
        bits.se()  # offset_for_top_to_bottom_field
        for _ in range(_at_most(bits.ue(), 255, "num_ref_frames_in_pic_order_cnt_cycle")):
            bits.se()  # offset_for_ref_frame
    max_num_ref_frames = bits.ue()
    gaps_allowed = bits.flag()  # gaps_in_frame_num_value_allowed_flag
    width_mbs = bits.ue() + 1
    height_map_units = bits.ue() + 1
    frame_mbs_only = bits.flag()
    mbaff = False if frame_mbs_only else bits.flag()
    bits.flag()  # direct_8x8_inference_flag
    crop = (0, 0, 0, 0)
    if bits.flag():  # frame_cropping_flag
        crop = (bits.ue(), bits.ue(), bits.ue(), bits.ue())
    left, right, top, bottom = crop
    vui = _read_vui(bits) if bits.flag() else _Vui()
    # cropping is counted in chroma samples, and in pairs of lines when fields may be coded
    fields = 1 if frame_mbs_only else 2
    if separate_planes or chroma_format_idc == 0:
        unit_x, unit_y = 1, fields
    else:
        sub_width, sub_height = _CHROMA_SUBSAMPLING[chroma_format_idc]
        unit_x, unit_y = sub_width, sub_height * fields
    return Sps(
        profile_idc=profile_idc,
        constraint_flags=constraint_flags,
        level_idc=level_idc,
        sps_id=sps_id,
        chroma_format_idc=chroma_format_idc,
        bit_depth_luma=depth_luma,
        bit_depth_chroma=depth_chroma,
        log2_max_frame_num=log2_max_frame_num,
        frame_mbs_only=frame_mbs_only,
        mb_adaptive_frame_field=mbaff,
        max_num_ref_frames=max_num_ref_frames,
        width=16 * width_mbs - unit_x * (left + right),
        height=16 * height_map_units * fields - unit_y * (top + bottom),
        sar=vui.sar,
        colour=vui.colour,
        timing=vui.timing,
        nal_hrd=vui.nal_hrd,
        vcl_hrd=vui.vcl_hrd,
        pic_struct_present=vui.pic_struct_present,
        max_num_reorder_frames=vui.max_num_reorder_frames,
        max_dec_frame_buffering=vui.max_dec_frame_buffering,
        separate_colour_plane=separate_planes,
        poc_type=poc_type,
        log2_max_poc_lsb=log2_max_poc_lsb,
        delta_pic_order_always_zero=always_zero,
        gaps_in_frame_num_allowed=gaps_allowed,
    )


def parse_pps(nal: bytes | bytearray) -> Pps:
    """The picture parameter set of the NAL unit ``nal`` (its header byte included), up to the
    fields that a slice header depends on (§ 7.3.2.2); what follows (the quantizers, the
    constrained intra prediction, the extension of the High profiles) is left unread.
    """
    if not nal or nal[0] & 0x1F != NalType.PPS:
        raise H264Error(tr("ce n'est pas un jeu de paramètres d'image (PPS)"))
    bits = BitReader(unescape(nal[1:]))
    pps_id = _at_most(bits.ue(), 255, "pic_parameter_set_id")
    sps_id = _at_most(bits.ue(), 31, "seq_parameter_set_id")
    cabac = bits.flag()
    bottom_field_pic_order_present = bits.flag()
    groups = 1 + _at_most(bits.ue(), 7, "num_slice_groups_minus1")
    if groups > 1:
        _skip_slice_groups(bits, groups)
    num_ref_idx_default = (
        1 + _at_most(bits.ue(), 31, "num_ref_idx_l0_default_active_minus1"),
        1 + _at_most(bits.ue(), 31, "num_ref_idx_l1_default_active_minus1"),
    )
    weighted_pred = bits.flag()
    weighted_bipred_idc = bits.u(2)
    for _ in range(3):
        bits.se()  # pic_init_qp_minus26, pic_init_qs_minus26, chroma_qp_index_offset
    deblocking_filter_control_present = bits.flag()
    bits.flag()  # constrained_intra_pred_flag
    redundant_pic_cnt_present = bits.flag()
    return Pps(
        pps_id=pps_id,
        sps_id=sps_id,
        cabac=cabac,
        bottom_field_pic_order_present=bottom_field_pic_order_present,
        num_slice_groups=groups,
        num_ref_idx_default=num_ref_idx_default,
        weighted_pred=weighted_pred,
        weighted_bipred_idc=weighted_bipred_idc,
        deblocking_filter_control_present=deblocking_filter_control_present,
        redundant_pic_cnt_present=redundant_pic_cnt_present,
    )


def parse_slice_start(nal: bytes | bytearray, sps: Sps | None = None) -> SliceStart:
    """The first fields of the header of the slice NAL unit ``nal`` (type 1 or 5, its header
    byte included): enough to tell where a picture starts and which kind of picture it is.

    With the SPS the slice refers to, the header is read two fields further (§ 7.3.3) to say
    whether the slice is a field of its picture: ``frame_num``, then ``field_pic_flag``, which a
    stream coded in frames only (``frame_mbs_only``) does not carry. A header that ends before
    them leaves ``field_pic`` at ``None``.
    """
    if not nal or nal[0] & 0x1F not in (NalType.SLICE, NalType.IDR):
        raise H264Error(tr("ce n'est pas une tranche d'image"))
    bits = BitReader(unescape(nal[1:_SLICE_START_BYTES]))
    first_mb = bits.ue()
    slice_type = _at_most(bits.ue(), 9, "slice_type")
    pps_id = _at_most(bits.ue(), 255, "pic_parameter_set_id")
    field_pic = None if sps is None else _field_pic(bits, sps)
    return SliceStart(first_mb, SliceType(slice_type % 5), pps_id, field_pic)


# --------------------------------------------------------------------------- #
# Reading
# --------------------------------------------------------------------------- #
class BitReader:
    """The bits of an RBSP, read from the high bit of its first byte (§ 7.2). It holds the bytes
    as one number: give it the start of a long RBSP, not all of it.
    """

    __slots__ = ("_position", "_size", "_value")

    def __init__(self, data: bytes) -> None:
        self._value = int.from_bytes(data, "big")
        self._size = 8 * len(data)
        self._position = 0

    @property
    def position(self) -> int:
        """The number of bits read."""
        return self._position

    def u(self, count: int) -> int:
        """``u(n)``: an unsigned number of ``count`` bits."""
        end = self._position + count
        if end > self._size:
            raise H264Error(tr("unité NAL tronquée"))
        self._position = end
        return (self._value >> (self._size - end)) & ((1 << count) - 1)

    def flag(self) -> bool:
        return self.u(1) == 1

    def ue(self) -> int:
        """``ue(v)``: an Exp-Golomb code (§ 9.1), at most 32 bits of value."""
        zeros = 0
        while not self.u(1):
            zeros += 1
            if zeros > 31:
                raise H264Error(tr("code Exp-Golomb trop long"))
        return (1 << zeros) - 1 + self.u(zeros)

    def se(self) -> int:
        """``se(v)``: a signed Exp-Golomb code (§ 9.1.1)."""
        code = self.ue()
        return (code + 1) // 2 if code % 2 else -(code // 2)


def _coded_number(data: bytes, at: int) -> tuple[int, int] | None:
    """A ``payloadType`` or a ``payloadSize`` (§ 7.3.2.3.1): as many bytes of 0xFF as it takes
    (255 each), then a last byte; its value and where it ends; ``None`` if ``data`` ends first.
    """
    value = 0
    while at < len(data):
        byte = data[at]
        value += byte
        at += 1
        if byte != 0xFF:
            return value, at
    return None


def _field_pic(bits: BitReader, sps: Sps) -> bool | None:
    """``field_pic_flag`` of a slice header whose first three fields are read; ``None`` if the
    header is too short to hold it.
    """
    if sps.frame_mbs_only:  # only frames are coded: the flag is not there
        return False
    try:
        if sps.separate_colour_plane:
            bits.u(2)  # colour_plane_id
        bits.u(sps.log2_max_frame_num)  # frame_num
        return bits.flag()
    except H264Error:
        return None


def parse_field(nal: bytes | bytearray, sps: Sps) -> FieldSlice | None:
    """The field that the slice NAL unit ``nal`` (type 1 or 5, its header byte included) is of:
    ``frame_num`` and, behind ``field_pic_flag``, ``bottom_field_flag`` (§ 7.3.3). ``None``: a
    frame picture, or a header that ends before them.
    """
    if sps.frame_mbs_only:
        return None
    bits = BitReader(unescape(nal[1:_SLICE_START_BYTES]))
    try:
        bits.ue()  # first_mb_in_slice
        bits.ue()  # slice_type
        bits.ue()  # pic_parameter_set_id
        if sps.separate_colour_plane:
            bits.u(2)  # colour_plane_id
        frame_num = bits.u(sps.log2_max_frame_num)
        if not bits.flag():  # field_pic_flag
            return None
        bottom = bits.flag()
    except H264Error:
        return None
    return FieldSlice(frame_num, bottom, nal[0] & 0x1F == NalType.IDR)


def complementary_fields(first: FieldSlice | None, second: FieldSlice | None) -> bool:
    """Whether ``second`` is the other field of the frame that ``first`` is a field of: the same
    ``frame_num``, the other parity, and not an IDR picture, which starts a frame of its own
    (§ 7.4.1.2.4).
    """
    return (
        first is not None
        and second is not None
        and first.frame_num == second.frame_num
        and first.bottom_field != second.bottom_field
        and not second.idr
    )


def _at_most(value: int, limit: int, name: str) -> int:
    if value > limit:
        raise H264Error(
            tr("{name} = {value}, hors des valeurs permises").format(name=name, value=value)
        )
    return value


def _skip_slice_groups(bits: BitReader, groups: int) -> None:
    """The slice groups of a PPS (§ 7.3.2.2), read and forgotten: a stream that has them is told
    by ``Pps.num_slice_groups``, what follows them is what matters here.
    """
    map_type = _at_most(bits.ue(), 6, "slice_group_map_type")
    if map_type == 0:
        for _ in range(groups):
            bits.ue()  # run_length_minus1
    elif map_type == 2:
        for _ in range(groups - 1):
            bits.ue()  # top_left
            bits.ue()  # bottom_right
    elif map_type in (3, 4, 5):
        bits.flag()  # slice_group_change_direction_flag
        bits.ue()  # slice_group_change_rate_minus1
    elif map_type == 6:
        for _ in range(_at_most(bits.ue(), 139_263, "pic_size_in_map_units_minus1") + 1):
            bits.u((groups - 1).bit_length())  # slice_group_id


def _skip_scaling_list(bits: BitReader, size: int) -> None:
    """``scaling_list()`` (§ 7.3.2.1.1.1): read and forgotten, the copy does not need it."""
    last = following = 8
    for _ in range(size):
        if following:
            following = (last + bits.se() + 256) % 256
        last = following or last


@dataclass(frozen=True, slots=True)
class _Vui:
    sar: tuple[int, int] | None = None
    colour: tuple[int, int, int] | None = None
    timing: tuple[int, int, bool] | None = None
    nal_hrd: Hrd | None = None
    vcl_hrd: Hrd | None = None
    pic_struct_present: bool = False
    max_num_reorder_frames: int | None = None
    max_dec_frame_buffering: int | None = None


def _read_vui(bits: BitReader) -> _Vui:
    """``vui_parameters()`` (E.1.1)."""
    sar = None
    if bits.flag():  # aspect_ratio_info_present_flag
        idc = bits.u(8)
        if idc == _EXTENDED_SAR:
            width, height = bits.u(16), bits.u(16)
            sar = (width, height) if width and height else None
        else:  # 0: unspecified; 17 to 254: reserved
            sar = _SAMPLE_ASPECT_RATIOS.get(idc)
    if bits.flag():  # overscan_info_present_flag
        bits.flag()  # overscan_appropriate_flag
    colour = None
    if bits.flag():  # video_signal_type_present_flag
        bits.u(3)  # video_format
        bits.flag()  # video_full_range_flag
        if bits.flag():  # colour_description_present_flag
            colour = (bits.u(8), bits.u(8), bits.u(8))
    if bits.flag():  # chroma_loc_info_present_flag
        bits.ue()
        bits.ue()
    timing = (bits.u(32), bits.u(32), bits.flag()) if bits.flag() else None
    nal_hrd = _read_hrd(bits) if bits.flag() else None
    vcl_hrd = _read_hrd(bits) if bits.flag() else None
    if nal_hrd is not None or vcl_hrd is not None:
        bits.flag()  # low_delay_hrd_flag
    pic_struct_present = bits.flag()
    reorder = buffering = None
    if bits.flag():  # bitstream_restriction_flag
        bits.flag()  # motion_vectors_over_pic_boundaries_flag
        for _ in range(4):  # max_bytes_per_pic_denom … log2_max_mv_length_vertical
            bits.ue()
        reorder, buffering = bits.ue(), bits.ue()
    return _Vui(
        sar=sar,
        colour=colour,
        timing=timing,
        nal_hrd=nal_hrd,
        vcl_hrd=vcl_hrd,
        pic_struct_present=pic_struct_present,
        max_num_reorder_frames=reorder,
        max_dec_frame_buffering=buffering,
    )


def _read_hrd(bits: BitReader) -> Hrd:
    """``hrd_parameters()`` (E.1.2): rates and buffers in bits, as E.2.2 scales them."""
    count = _at_most(bits.ue(), 31, "cpb_cnt_minus1") + 1
    rate_scale, size_scale = bits.u(4), bits.u(4)
    rates: list[int] = []
    sizes: list[int] = []
    cbr: list[bool] = []
    for _ in range(count):
        rates.append((bits.ue() + 1) << (6 + rate_scale))
        sizes.append((bits.ue() + 1) << (4 + size_scale))
        cbr.append(bits.flag())
    bits.u(20)  # the lengths of four delays and offsets, five bits each
    return Hrd(tuple(rates), tuple(sizes), tuple(cbr))
