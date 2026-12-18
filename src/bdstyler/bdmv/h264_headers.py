"""The header of an H.264 slice, read whole and written again with other numbers (§ 7.3.3), and the
SEI messages that carry a number of the same kind.

``bdmv/idr_start.py`` turns the first picture of a copied video into an IDR picture and renumbers
the pictures that follow it: ``frame_num``, the order of display, the marking of the reference
pictures and the reordering of the reference lists, which are fields in the middle of each slice
header. The slice data behind the header is not decoded and not changed, but it must still be
joined to the new header: CABAC data starts on a byte (the header is padded with one bits up to
it, ``cabac_alignment_one_bit``) and is copied as it is, CAVLC data goes on from the very bit where
the header ends and is shifted with it. :func:`parse_slice_header` says where each part of the
header is, :func:`rewrite_slice` writes the others as they were and the numbers as they are asked.

The shift of CAVLC data is exact but for one thing: the samples of an I_PCM macroblock follow zero
bits that pad them up to a byte of the RBSP (``pcm_alignment_zero_bit``, § 7.3.5), so that they
are not what they were if the data moves by a number of bits that is not a multiple of 8, and the
data does not say where they are unless it is decoded, which nothing here does. A caller that
cannot tell that its slices have none asks ``rewrite_slice`` to refuse that shift
(:class:`MisalignedSlice`).

Only what a progressive Blu-ray stream has is rewritten: frames, short-term reference pictures,
marking by sliding window or by ``memory_management_control_operation`` and reordering of the
reference lists; the reader reads past the rest (field pictures, long-term pictures) so that its
caller can tell it is there.

Pure Python, without ffmpeg: the tests write their streams bit by bit.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from bdstyler.bdmv.h264 import (
    BitReader,
    H264Error,
    NalType,
    Pps,
    SliceType,
    Sps,
    unescape,
)
from bdstyler.i18n import tr

__all__ = [
    "BitWriter",
    "MisalignedSlice",
    "Modification",
    "Operation",
    "SeiMessage",
    "SliceHeader",
    "escape",
    "parse_slice_header",
    "rewrite_slice",
    "sei_messages",
    "sei_nal",
]

#: One ``ref_pic_list_modification`` operation: (``modification_of_pic_nums_idc``, its value:
#: ``abs_diff_pic_num_minus1`` for 0 and 1, ``long_term_pic_num`` for 2).
Modification = tuple[int, int]
#: One ``memory_management_control_operation`` of ``dec_ref_pic_marking``, then its arguments.
Operation = tuple[int, ...]
#: One SEI message: its ``payloadType`` and its payload.
SeiMessage = tuple[int, bytes]

#: Bytes of the RBSP of a slice read for its header: far more than any header takes (two lists of
#: 32 weights come to about 800).
_HEADER_BYTES = 2048
#: Two zero bytes that a third byte of 0 to 3 must not follow (§ 7.4.1): a byte 03 goes between.
_EMULATION = re.compile(rb"\x00\x00(?=[\x00-\x03])")
#: How many bytes of an RBSP are escaped at once. A run of zeros calls for a 03 at every other byte,
#: and what the expression builds for each of them takes a hundred times as much room as the
#: byte: the memory that it takes is bounded by this, not by the size of the RBSP.
_SPAN = 1 << 14
#: The ``modification_of_pic_nums_idc`` that ends the list.
_END_OF_MODIFICATIONS = 3
_MAX_MMCO = 6
_SEI_TRAILING = b"\x80"  # rbsp_trailing_bits of a byte-aligned message


class MisalignedSlice(ValueError):
    """The data of a CAVLC slice would move by a number of bits that is not a multiple of 8."""


@dataclass(frozen=True, slots=True)
class SliceHeader:
    """A slice header as it is read, and where each part of it is in the RBSP (in bits, counted
    from its first bit, the NAL unit header byte left out).
    """

    nal_unit_type: int
    nal_ref_idc: int
    first_mb: int
    slice_type: SliceType
    pps_id: int
    frame_num: int
    #: A slice of a field (``field_pic_flag``), not of a whole frame.
    field_pic: bool
    #: ``idr_pic_id`` of an IDR slice.
    idr_pic_id: int | None
    #: ``pic_order_cnt_lsb``; ``None`` where the order of display is not told that way.
    poc_lsb: int | None
    #: ``delta_pic_order_cnt_bottom``, 0 where the slice does not give it.
    delta_poc_bottom: int
    redundant_pic_cnt: int
    #: Reference pictures the slice may use, in list 0 and in list 1 (0 where it has no such list).
    num_ref_idx_active: tuple[int, int]
    #: ``ref_pic_list_modification`` of list 0 and of list 1: the operations, in order.
    modifications: tuple[tuple[Modification, ...], tuple[Modification, ...]]
    #: ``adaptive_ref_pic_marking_mode_flag`` and the operations that follow it.
    adaptive_marking: bool
    operations: tuple[Operation, ...]
    frame_num_at: int
    #: Where ``idr_pic_id`` is (an IDR slice) or would be, then ``pic_order_cnt_lsb``.
    poc_at: int
    modifications_at: int
    #: The ``pred_weight_table``, if there is one, starts here and ends where the marking starts.
    weights_at: int
    marking_at: int
    #: Behind the marking: ``cabac_init_idc``, ``slice_qp_delta`` and the deblocking filter.
    rest_at: int
    #: The end of the header, where the slice data starts (for CABAC, after its alignment bits).
    data_at: int
    #: The bytes of the slice, emulation prevention bytes removed, header and data.
    rbsp: bytes = field(repr=False, compare=False)

    @property
    def is_idr(self) -> bool:
        return self.nal_unit_type == NalType.IDR

    @property
    def is_intra(self) -> bool:
        return self.slice_type in (SliceType.I, SliceType.SI)


# --------------------------------------------------------------------------- #
# Writing bits
# --------------------------------------------------------------------------- #
class BitWriter:
    """Writes the syntax elements of an RBSP, high bit first (§ 7.2): the bits written are one
    number (``value``, ``size`` bits of it).
    """

    __slots__ = ("size", "value")

    def __init__(self) -> None:
        self.value = 0
        self.size = 0

    def u(self, count: int, value: int) -> None:
        """``u(n)``: ``value`` in ``count`` bits."""
        if not 0 <= value < 1 << count:
            raise ValueError(f"{value} does not fit in {count} bits")
        self.value = self.value << count | value
        self.size += count

    def flag(self, value: bool) -> None:
        self.u(1, int(value))

    def ue(self, value: int) -> None:
        """``ue(v)``: an Exp-Golomb code (§ 9.1)."""
        code = value + 1
        self.u(code.bit_length() - 1, 0)
        self.u(code.bit_length(), code)

    def se(self, value: int) -> None:
        """``se(v)``: a signed Exp-Golomb code (§ 9.1.1)."""
        self.ue(2 * value - 1 if value > 0 else -2 * value)

    def copy(self, data: bytes, start: int, end: int) -> None:
        """The bits ``start`` to ``end`` (excluded) of ``data``, as they are."""
        if end <= start:
            return
        first, last = start >> 3, (end + 7) >> 3
        covered = int.from_bytes(data[first:last], "big")
        count = end - start
        self.value = self.value << count | (covered >> (8 * last - end)) & ((1 << count) - 1)
        self.size += count


def escape(rbsp: bytes) -> bytes:
    """The bytes of a NAL unit after its header byte: ``rbsp`` with the emulation prevention
    bytes that keep a start code from appearing in it (§ 7.4.1): a 03 after two zeros, before a
    byte from 00 to 03, and at the end of an RBSP that ends with a zero byte.
    """
    pieces: list[bytes] = []
    zeros = b""  # those that end what is done: the next byte may need a 03 before it
    for start in range(0, len(rbsp), _SPAN):
        escaped = _EMULATION.sub(b"\x00\x00\x03", zeros + rbsp[start : start + _SPAN])
        pieces.append(escaped[len(zeros) :])
        zeros = b"\x00" * (len(escaped) - len(escaped.rstrip(b"\x00")))
    escaped = b"".join(pieces)
    return escaped + b"\x03" if escaped.endswith(b"\x00") else escaped


# --------------------------------------------------------------------------- #
# Reading a slice header
# --------------------------------------------------------------------------- #
def parse_slice_header(nal: bytes | bytearray, sps: Sps, pps: Pps) -> SliceHeader:
    """The header of the slice NAL unit ``nal`` (type 1 or 5, its header byte included), which
    refers to the parameter sets ``sps`` and ``pps``. Raises :class:`H264Error` if it is cut
    short or has a value that the syntax does not allow.
    """
    kind = nal[0] & 0x1F
    if kind not in (NalType.SLICE, NalType.IDR):
        raise H264Error(tr("ce n'est pas une tranche d'image"))
    rbsp = unescape(nal[1:])
    bits = BitReader(rbsp[:_HEADER_BYTES])
    first_mb = bits.ue()
    slice_type = SliceType(_at_most(bits.ue(), 9, "slice_type") % 5)
    pps_id = _at_most(bits.ue(), 255, "pic_parameter_set_id")
    if sps.separate_colour_plane:
        bits.u(2)  # colour_plane_id
    frame_num_at = bits.position
    frame_num = bits.u(sps.log2_max_frame_num)
    field_pic = False
    if not sps.frame_mbs_only:
        field_pic = bits.flag()
        if field_pic:
            bits.flag()  # bottom_field_flag
    idr_pic_id = bits.ue() if kind == NalType.IDR else None
    poc_at = bits.position
    poc_lsb, delta_poc_bottom = _picture_order(bits, sps, pps, field_pic)
    redundant_pic_cnt = bits.ue() if pps.redundant_pic_cnt_present else 0
    if slice_type is SliceType.B:
        bits.flag()  # direct_spatial_mv_pred_flag
    active = (0, 0)
    if slice_type in (SliceType.P, SliceType.SP, SliceType.B):
        active = _active_references(bits, pps, slice_type)
    modifications_at = bits.position
    modifications = _modifications(bits, slice_type)
    weights_at = bits.position
    if (pps.weighted_pred and slice_type in (SliceType.P, SliceType.SP)) or (
        pps.weighted_bipred_idc == 1 and slice_type is SliceType.B
    ):
        _skip_weights(bits, sps, active, slice_type is SliceType.B)
    marking_at = bits.position
    nal_ref_idc = nal[0] >> 5 & 3
    adaptive, operations = _marking(bits, kind == NalType.IDR) if nal_ref_idc else (False, ())
    rest_at = bits.position
    if pps.cabac and slice_type not in (SliceType.I, SliceType.SI):
        bits.ue()  # cabac_init_idc
    bits.se()  # slice_qp_delta
    if slice_type in (SliceType.SP, SliceType.SI):
        if slice_type is SliceType.SP:
            bits.flag()  # sp_for_switch_flag
        bits.se()  # slice_qs_delta
    if pps.deblocking_filter_control_present and bits.ue() != 1:  # disable_deblocking_filter_idc
        bits.se()  # slice_alpha_c0_offset_div2
        bits.se()  # slice_beta_offset_div2
    return SliceHeader(
        nal_unit_type=kind,
        nal_ref_idc=nal_ref_idc,
        first_mb=first_mb,
        slice_type=slice_type,
        pps_id=pps_id,
        frame_num=frame_num,
        field_pic=field_pic,
        idr_pic_id=idr_pic_id,
        poc_lsb=poc_lsb,
        delta_poc_bottom=delta_poc_bottom,
        redundant_pic_cnt=redundant_pic_cnt,
        num_ref_idx_active=active,
        modifications=modifications,
        adaptive_marking=adaptive,
        operations=operations,
        frame_num_at=frame_num_at,
        poc_at=poc_at,
        modifications_at=modifications_at,
        weights_at=weights_at,
        marking_at=marking_at,
        rest_at=rest_at,
        data_at=bits.position,
        rbsp=rbsp,
    )


def _at_most(value: int, limit: int, name: str) -> int:
    if value > limit:
        raise H264Error(
            tr("{name} = {value}, hors des valeurs permises").format(name=name, value=value)
        )
    return value


def _picture_order(bits: BitReader, sps: Sps, pps: Pps, field_pic: bool) -> tuple[int | None, int]:
    """``pic_order_cnt_lsb`` and ``delta_pic_order_cnt_bottom`` of a slice header; the fields of
    the other types of order are read and left out.
    """
    lsb: int | None = None
    delta_bottom = 0
    if sps.poc_type == 0:
        lsb = bits.u(sps.log2_max_poc_lsb)
        if pps.bottom_field_pic_order_present and not field_pic:
            delta_bottom = bits.se()
    elif sps.poc_type == 1 and not sps.delta_pic_order_always_zero:
        bits.se()  # delta_pic_order_cnt[0]
        if pps.bottom_field_pic_order_present and not field_pic:
            bits.se()  # delta_pic_order_cnt[1]
    return lsb, delta_bottom


def _active_references(bits: BitReader, pps: Pps, slice_type: SliceType) -> tuple[int, int]:
    """The reference pictures of a P or B slice: those of its PPS, or the ones it says."""
    first, second = pps.num_ref_idx_default
    if bits.flag():  # num_ref_idx_active_override_flag
        first = 1 + _at_most(bits.ue(), 31, "num_ref_idx_l0_active_minus1")
        if slice_type is SliceType.B:
            second = 1 + _at_most(bits.ue(), 31, "num_ref_idx_l1_active_minus1")
    return first, second if slice_type is SliceType.B else 0


def _modifications(
    bits: BitReader, slice_type: SliceType
) -> tuple[tuple[Modification, ...], tuple[Modification, ...]]:
    """``ref_pic_list_modification()`` (§ 7.3.3.1): the operations on list 0, and on list 1."""
    lists: list[tuple[Modification, ...]] = []
    for number in (0, 1):
        operations: list[Modification] = []
        has_list = slice_type in (SliceType.P, SliceType.SP, SliceType.B) and (
            number == 0 or slice_type is SliceType.B
        )
        if has_list and bits.flag():  # ref_pic_list_modification_flag_lX
            while (idc := bits.ue()) != _END_OF_MODIFICATIONS:
                if idc > 2:
                    raise H264Error(
                        tr("{name} = {value}, hors des valeurs permises").format(
                            name="modification_of_pic_nums_idc", value=idc
                        )
                    )
                operations.append((idc, bits.ue()))
        lists.append(tuple(operations))
    return lists[0], lists[1]


def _skip_weights(bits: BitReader, sps: Sps, active: tuple[int, int], two_lists: bool) -> None:
    """``pred_weight_table()`` (§ 7.3.3.2), read and forgotten: it is copied as it is."""
    chroma = sps.chroma_format_idc != 0 and not sps.separate_colour_plane
    bits.ue()  # luma_log2_weight_denom
    if chroma:
        bits.ue()  # chroma_log2_weight_denom
    for count in active[: 2 if two_lists else 1]:
        for _ in range(count):
            if bits.flag():  # luma_weight_lX_flag
                bits.se()
                bits.se()
            if chroma and bits.flag():  # chroma_weight_lX_flag
                for _ in range(4):  # a weight and an offset for each of the two chroma planes
                    bits.se()


def _marking(bits: BitReader, idr: bool) -> tuple[bool, tuple[Operation, ...]]:
    """``dec_ref_pic_marking()`` (§ 7.3.3.3): whether the marking is adaptive, and its
    operations.
    """
    if idr:
        bits.flag()  # no_output_of_prior_pics_flag
        bits.flag()  # long_term_reference_flag
        return False, ()
    if not bits.flag():  # adaptive_ref_pic_marking_mode_flag
        return False, ()
    operations: list[Operation] = []
    while kind := bits.ue():
        if kind > _MAX_MMCO:
            raise H264Error(
                tr("{name} = {value}, hors des valeurs permises").format(
                    name="memory_management_control_operation", value=kind
                )
            )
        arguments = {1: 1, 2: 1, 3: 2, 4: 1, 5: 0, 6: 1}[kind]
        operations.append((kind, *(bits.ue() for _ in range(arguments))))
    return True, tuple(operations)


# --------------------------------------------------------------------------- #
# Writing a slice header
# --------------------------------------------------------------------------- #
def rewrite_slice(
    header: SliceHeader,
    sps: Sps,
    pps: Pps,
    *,
    frame_num: int,
    poc_lsb: int | None = None,
    idr_pic_id: int | None = None,
    modifications: tuple[tuple[Modification, ...], tuple[Modification, ...]] | None = None,
    operations: tuple[Operation, ...] | None = None,
    whole_bytes: bool = False,
) -> bytes:
    """The slice NAL unit of ``header`` (a slice that is no IDR slice) with its ``frame_num`` and
    ``pic_order_cnt_lsb`` (``poc_lsb``, where its SPS gives the order that way) changed to those
    asked, and its slice data as it was.

    ``idr_pic_id``: the slice becomes an IDR slice with that identifier; it must be a slice of an
    I picture that is a reference picture, and its marking is the one of an IDR picture (nothing
    is kept for a long time). ``modifications``: the operations of its reference lists
    (``None``: as they are). ``operations``: the operations of its marking, which become adaptive
    if they were not (``None``: the marking as it is); the slice must be one of a reference
    picture. Every other field is copied bit for bit; a CABAC slice keeps its data byte for byte,
    a CAVLC slice shifts it, by whatever the header gained or lost. ``whole_bytes``: a CAVLC slice
    is shifted by a number of bytes only, :class:`MisalignedSlice` is raised if its header would
    gain or lose any other number of bits (the I_PCM macroblocks that its data may hold would be
    spoilt: see the head of this module).
    """
    if header.is_idr:
        raise ValueError("an IDR slice is not rewritten")
    become_idr = idr_pic_id is not None
    if become_idr and not (header.is_intra and header.nal_ref_idc):
        raise ValueError("an IDR slice is an intra slice of a reference picture")
    if operations is not None and not header.nal_ref_idc:
        raise ValueError("a slice of a picture that is not a reference has no marking")
    rbsp = header.rbsp
    out = BitWriter()
    out.copy(rbsp, 0, header.frame_num_at)
    out.u(sps.log2_max_frame_num, frame_num)
    out.copy(rbsp, header.frame_num_at + sps.log2_max_frame_num, header.poc_at)
    if idr_pic_id is not None:
        out.ue(idr_pic_id)
    if poc_lsb is None:
        out.copy(rbsp, header.poc_at, header.modifications_at)
    else:
        out.u(sps.log2_max_poc_lsb, poc_lsb)
        out.copy(rbsp, header.poc_at + sps.log2_max_poc_lsb, header.modifications_at)
    if modifications is None:
        out.copy(rbsp, header.modifications_at, header.weights_at)
    else:
        _write_modifications(out, header.slice_type, modifications)
    out.copy(rbsp, header.weights_at, header.marking_at)
    if become_idr:
        out.flag(False)  # no_output_of_prior_pics_flag
        out.flag(False)  # long_term_reference_flag
    elif operations is None:
        out.copy(rbsp, header.marking_at, header.rest_at)
    else:
        out.flag(True)  # adaptive_ref_pic_marking_mode_flag
        for operation in operations:
            for number in operation:
                out.ue(number)
        out.ue(0)
    out.copy(rbsp, header.rest_at, header.data_at)
    if whole_bytes and not pps.cabac and (out.size - header.data_at) % 8:
        raise MisalignedSlice(
            f"the header of a CAVLC slice changes by {out.size - header.data_at} bits"
        )
    kind = NalType.IDR if become_idr else header.nal_unit_type
    body = _join_slice_data(out, rbsp, header.data_at, pps.cabac)
    return bytes([header.nal_ref_idc << 5 | kind]) + escape(body)


def _write_modifications(
    out: BitWriter,
    slice_type: SliceType,
    modifications: tuple[tuple[Modification, ...], tuple[Modification, ...]],
) -> None:
    """``ref_pic_list_modification()`` of a slice of ``slice_type`` with these operations."""
    lists = {SliceType.P: 1, SliceType.SP: 1, SliceType.B: 2}.get(slice_type, 0)
    for operations in modifications[:lists]:
        out.flag(bool(operations))
        if operations:
            for idc, value in operations:
                out.ue(idc)
                out.ue(value)
            out.ue(_END_OF_MODIFICATIONS)


def _join_slice_data(head: BitWriter, rbsp: bytes, data_at: int, cabac: bool) -> bytes:
    """The RBSP of a slice: the bits of its new header, then its slice data from the bit
    ``data_at`` of the old ``rbsp`` on.
    """
    if cabac:
        # slice_data() starts on a byte: one bits fill the one that the header ends in
        padding = -head.size % 8
        header = head.value << padding | (1 << padding) - 1
        return header.to_bytes((head.size + padding) // 8, "big") + rbsp[(data_at + 7) >> 3 :]
    # CAVLC: the data goes on at the bit where the header ends. Its last bits are the stop bit
    # of the RBSP and the zeros that filled its byte: those are left out and put again.
    tail_size = 8 * len(rbsp) - data_at
    tail = int.from_bytes(rbsp, "big") & ((1 << tail_size) - 1)
    if not tail:
        raise H264Error(tr("tranche sans bit d'arrêt"))
    zeros = (tail & -tail).bit_length() - 1
    tail >>= zeros
    size = head.size + tail_size - zeros
    padding = -size % 8
    joined = (head.value << (tail_size - zeros) | tail) << padding
    return joined.to_bytes((size + padding) // 8, "big")


# --------------------------------------------------------------------------- #
# SEI
# --------------------------------------------------------------------------- #
def sei_messages(nal: bytes | bytearray) -> list[SeiMessage]:
    """The messages of the SEI NAL unit ``nal`` (§ 7.3.2.3): the ``payloadType`` of each and its
    payload. Raises :class:`H264Error` if it is cut short.
    """
    if not nal or nal[0] & 0x1F != NalType.SEI:
        raise H264Error(tr("ce n'est pas un message SEI"))
    rbsp = unescape(nal[1:])
    messages: list[SeiMessage] = []
    position = 0
    while rbsp[position:] != _SEI_TRAILING:
        kind, position = _sei_number(rbsp, position)
        size, position = _sei_number(rbsp, position)
        if position + size >= len(rbsp):  # the trailing bits are to come
            raise H264Error(tr("unité NAL tronquée"))
        messages.append((kind, rbsp[position : position + size]))
        position += size
    return messages


def sei_nal(ref_idc: int, messages: list[SeiMessage]) -> bytes:
    """A SEI NAL unit (its header byte included) that carries ``messages``."""
    rbsp = bytearray()
    for kind, payload in messages:
        for number in (kind, len(payload)):
            rbsp += b"\xff" * (number // 255) + bytes([number % 255])
        rbsp += payload
    rbsp += _SEI_TRAILING
    return bytes([ref_idc << 5 | NalType.SEI]) + escape(bytes(rbsp))


def _sei_number(rbsp: bytes, position: int) -> tuple[int, int]:
    """A ``payloadType`` or a ``payloadSize`` (a run of bytes 0xff, then a last one), and where
    it ends.
    """
    total = 0
    while position < len(rbsp) and rbsp[position] == 0xFF:
        total += 255
        position += 1
    if position >= len(rbsp):
        raise H264Error(tr("unité NAL tronquée"))
    return total + rbsp[position], position + 1
