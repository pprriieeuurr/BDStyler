"""The header of a slice, read whole and written again with other numbers; the bits and bytes it is
written with; the SEI messages. Streams are written bit by bit (``stream_support``), nothing is
decoded: what a rewriting must keep, it keeps to the bit.
"""

from __future__ import annotations

import random
import tracemalloc
from types import SimpleNamespace

import pytest

from bdstyler.bdmv import h264_headers
from bdstyler.bdmv.h264 import BitReader, H264Error, NalType, SliceType, unescape
from bdstyler.bdmv.h264_headers import (
    BitWriter,
    MisalignedSlice,
    SliceHeader,
    _join_slice_data,
    escape,
    parse_slice_header,
    rewrite_slice,
    sei_messages,
    sei_nal,
)

from .stream_support import Coding, Pic, sei_of, slice_data, slice_nal


def bit_string(value: int, size: int) -> str:
    return format(value, f"0{size}b") if size else ""


def rbsp_bits(header: SliceHeader) -> str:
    """Every bit of the RBSP of a slice, as a string."""
    return bit_string(int.from_bytes(header.rbsp, "big"), 8 * len(header.rbsp))


class TestBitWriter:
    @pytest.mark.parametrize(
        ("value", "bits"),
        [
            (0, "1"),
            (1, "010"),
            (2, "011"),
            (3, "00100"),
            (6, "00111"),
            (7, "0001000"),
            (8, "0001001"),
        ],
    )
    def test_exp_golomb_codes(self, value: int, bits: str) -> None:
        out = BitWriter()
        out.ue(value)
        assert bit_string(out.value, out.size) == bits

    @pytest.mark.parametrize(
        ("value", "bits"),
        [
            (0, "1"),
            (1, "010"),
            (-1, "011"),
            (2, "00100"),
            (-2, "00101"),
            (3, "00110"),
            (-3, "00111"),
        ],
    )
    def test_signed_exp_golomb_codes(self, value: int, bits: str) -> None:
        out = BitWriter()
        out.se(value)
        assert bit_string(out.value, out.size) == bits

    def test_what_is_written_is_read_back(self) -> None:
        rng = random.Random(7)
        unsigned = [rng.randrange(0, 70_000) for _ in range(200)] + [0, 1, 2, 65_534, 65_535]
        signed = [rng.randrange(-30_000, 30_000) for _ in range(200)] + [0, 1, -1]
        out = BitWriter()
        for number in unsigned:
            out.ue(number)
        for number in signed:
            out.se(number)
        out.u(13, 4097)
        out.flag(True)
        padding = -out.size % 8
        bits = BitReader((out.value << padding).to_bytes((out.size + padding) // 8, "big"))
        assert [bits.ue() for _ in unsigned] == unsigned
        assert [bits.se() for _ in signed] == signed
        assert bits.u(13) == 4097
        assert bits.flag() is True

    def test_it_writes_what_the_writer_of_the_tests_writes(self, avc: SimpleNamespace) -> None:
        ours, theirs = BitWriter(), avc.BitWriter()
        for kind, value in [("u3", 5), ("ue", 0), ("ue", 300), ("se", -17), ("se", 4), ("u9", 400)]:
            if kind == "ue":
                ours.ue(value)
                theirs.ue(value)
            elif kind == "se":
                ours.se(value)
                theirs.se(value)
            else:
                ours.u(int(kind[1:]), value)
                theirs.u(int(kind[1:]), value)
        assert (ours.value, ours.size) == (theirs.value, theirs.size)

    @pytest.mark.parametrize(("count", "value"), [(3, 8), (3, -1), (0, 1)])
    def test_a_number_that_does_not_fit_is_refused(self, count: int, value: int) -> None:
        with pytest.raises(ValueError, match="does not fit"):
            BitWriter().u(count, value)

    def test_bits_are_copied_from_any_place_to_any_place(self) -> None:
        data = bytes([0b10110011, 0b01011100, 0b11100001])
        text = "".join(bit_string(byte, 8) for byte in data)
        for start in range(24):
            for end in range(start, 25):
                out = BitWriter()
                out.u(3, 0b101)
                out.copy(data, start, end)
                assert bit_string(out.value, out.size) == "101" + text[start:end], (start, end)

    def test_nothing_is_copied_from_an_empty_range(self) -> None:
        out = BitWriter()
        out.copy(b"\xff", 5, 5)
        out.copy(b"\xff", 5, 2)
        assert out.size == 0


class TestEscape:
    @pytest.mark.parametrize(
        ("rbsp", "escaped"),
        [
            (b"\x00\x00\x00", b"\x00\x00\x03\x00\x03"),
            (b"\x00\x00\x01", b"\x00\x00\x03\x01"),
            (b"\x00\x00\x02", b"\x00\x00\x03\x02"),
            (b"\x00\x00\x03", b"\x00\x00\x03\x03"),
            (b"\x00\x00\x04", b"\x00\x00\x04"),
            (b"\x00\x01\x00\x02", b"\x00\x01\x00\x02"),
            (b"\x00\x00\x00\x00\x05", b"\x00\x00\x03\x00\x00\x05"),
            (b"\x00\x00\x00\x00\x00\x00\x01", b"\x00\x00\x03\x00\x00\x03\x00\x00\x03\x01"),
            (b"\x12\x00\x00", b"\x12\x00\x00\x03"),
            (b"\x12\x00", b"\x12\x00\x03"),
            (b"", b""),
        ],
    )
    def test_a_byte_of_3_is_put_where_a_start_code_could_appear(
        self, rbsp: bytes, escaped: bytes
    ) -> None:
        assert escape(rbsp) == escaped

    def test_the_bytes_of_a_stream_never_hold_a_start_code(self, avc: SimpleNamespace) -> None:
        rng = random.Random(3)
        for _ in range(200):
            rbsp = bytes(
                rng.choice((0, 0, 0, 1, 2, 3, 4, 255)) for _ in range(rng.randrange(0, 60))
            )
            escaped = escape(rbsp)
            assert not any(
                escaped[at : at + 3] in (b"\x00\x00\x00", b"\x00\x00\x01", b"\x00\x00\x02")
                for at in range(len(escaped))
            )
            assert unescape(escaped) == rbsp or rbsp.endswith(b"\x00")
            if not rbsp.endswith(b"\x00"):
                assert escaped == avc.escape(rbsp)  # the writer of the tests escapes the same

    @pytest.mark.parametrize("span", [1, 2, 3, 5, 8, 64, None])
    def test_the_bytes_are_escaped_as_if_they_were_taken_one_by_one(
        self, avc: SimpleNamespace, monkeypatch: pytest.MonkeyPatch, span: int | None
    ) -> None:
        # a pair of zeros, or a run of them, may straddle the place where one piece of the RBSP
        # ends and the next one starts, wherever that is
        if span is not None:
            monkeypatch.setattr(h264_headers, "_SPAN", span)
        rng = random.Random(span or 99)
        for _ in range(300 if span else 30):
            size = rng.randrange(0, 200 if span else 50_000)
            rbsp = bytes(rng.choice((0, 0, 0, 0, 1, 2, 3, 4, 255)) for _ in range(size))
            want = avc.escape(rbsp)
            assert escape(rbsp) == want + b"\x03" * want.endswith(b"\x00")

    @pytest.mark.parametrize(
        "rbsp",
        [
            pytest.param(bytes(1 << 20), id="zeros"),
            pytest.param(b"\x00\x00\x01" * (1 << 18), id="start codes"),
            pytest.param(b"\x00\x00\x00\x01" * (1 << 18), id="zeros and start codes"),
        ],
    )
    def test_the_memory_it_takes_is_a_few_times_the_size_of_the_bytes(self, rbsp: bytes) -> None:
        # every other byte of a run of zeros calls for a byte of 3: what was worked out for each
        # of them one by one took a hundred times the size of the bytes
        tracemalloc.start()
        try:
            escaped = escape(rbsp)
            peak = tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()
        assert len(escaped) > len(rbsp)
        assert peak < 8 * len(rbsp)


def one_slice(
    coding: Coding, pic: Pic, *, frame_num: int = 5, data: bytes | None = None
) -> tuple[bytes, SliceHeader]:
    """A slice NAL unit and its header, as the code under test reads it."""
    pic = pic if data is None else Pic(**{**vars(pic), "data": data})
    nal = slice_nal(pic, coding, frame_num=frame_num)
    sps, pps = coding.parsed()
    return nal, parse_slice_header(nal, sps, pps)


DATA = bytes([0x00, 0x00, 0x01, 0x5A, 0x00, 0x00, 0x00, 0xC3, 0x00, 0x00, 0x03, 0xA5])


class TestParse:
    def test_an_idr_slice(self) -> None:
        coding = Coding()
        _, header = one_slice(coding, Pic("I", poc=0, idr=True, idr_pic_id=9), frame_num=0)
        assert header.nal_unit_type == NalType.IDR and header.is_idr and header.is_intra
        assert (header.first_mb, header.slice_type, header.pps_id) == (0, SliceType.I, 0)
        assert (header.frame_num, header.idr_pic_id, header.poc_lsb) == (0, 9, 0)
        assert (header.nal_ref_idc, header.adaptive_marking, header.operations) == (3, False, ())
        assert header.field_pic is False and header.redundant_pic_cnt == 0
        assert header.num_ref_idx_active == (0, 0)

    def test_a_slice_that_starts_further_in_its_picture(self) -> None:
        sps, pps = Coding().parsed()
        nal = slice_nal(Pic("P", poc=4), Coding(), frame_num=2, first_mb=24)
        header = parse_slice_header(nal, sps, pps)
        assert (header.first_mb, header.slice_type, header.frame_num, header.poc_lsb) == (
            24,
            SliceType.P,
            2,
            4,
        )

    def test_an_i_slice_of_a_picture_that_is_not_an_idr_picture(self) -> None:
        coding = Coding(log2_max_frame_num=5, log2_max_poc_lsb=9)
        _, header = one_slice(coding, Pic("I", poc=300), frame_num=21)
        assert header.nal_unit_type == NalType.SLICE and not header.is_idr
        assert (header.frame_num, header.poc_lsb, header.idr_pic_id) == (21, 300, None)

    def test_the_order_of_display_is_the_lsb(self) -> None:
        _, header = one_slice(Coding(log2_max_poc_lsb=6), Pic("P", poc=70))
        assert header.poc_lsb == 70 % 64

    @pytest.mark.parametrize("kind", ["I", "P", "B", "SP", "SI"])
    @pytest.mark.parametrize("mixed", [False, True])
    def test_the_type_of_a_slice(self, kind: str, mixed: bool) -> None:
        _, header = one_slice(Coding(), Pic(kind, poc=6, mixed_types=mixed))
        assert header.slice_type is SliceType[kind]

    def test_the_reference_pictures_of_a_p_slice(self) -> None:
        coding = Coding(default_refs=(2, 1))
        _, by_default = one_slice(coding, Pic("P", poc=6))
        _, overridden = one_slice(coding, Pic("P", poc=6, active=(4, 1)))
        assert by_default.num_ref_idx_active == (2, 0)  # a P slice has no list 1
        assert overridden.num_ref_idx_active == (4, 0)

    def test_the_reference_pictures_of_a_b_slice(self) -> None:
        coding = Coding(default_refs=(2, 1))
        _, by_default = one_slice(coding, Pic("B", poc=6, ref=False))
        _, overridden = one_slice(coding, Pic("B", poc=6, ref=False, active=(3, 2)))
        assert by_default.num_ref_idx_active == (2, 1)
        assert overridden.num_ref_idx_active == (3, 2)

    def test_the_modifications_of_the_lists(self) -> None:
        pic = Pic("B", poc=6, ref=False, mods=(((0, 3), (1, 0), (0, 12)), ((1, 5),)), active=(3, 1))
        _, header = one_slice(Coding(), pic)
        assert header.modifications == (((0, 3), (1, 0), (0, 12)), ((1, 5),))
        _, plain = one_slice(Coding(), Pic("P", poc=6, mods=(((0, 1),), ())))
        assert plain.modifications == (((0, 1),), ())
        _, without = one_slice(Coding(), Pic("P", poc=6))
        assert without.modifications == ((), ())

    def test_a_modification_by_a_long_term_picture(self) -> None:
        _, header = one_slice(Coding(), Pic("P", poc=6, mods=(((2, 4), (0, 1)), ())))
        assert header.modifications[0] == ((2, 4), (0, 1))

    def test_a_modification_that_does_not_exist(self) -> None:
        sps, pps = Coding().parsed()
        nal = slice_nal(Pic("P", poc=6, mods=(((4, 0),), ())), Coding(), frame_num=1)
        with pytest.raises(H264Error, match="modification_of_pic_nums_idc"):
            parse_slice_header(nal, sps, pps)

    def test_the_marking_by_sliding_window_and_by_operations(self) -> None:
        _, sliding = one_slice(Coding(), Pic("P", poc=6))
        assert (sliding.adaptive_marking, sliding.operations) == (False, ())
        pic = Pic("P", poc=6, ops=((1, 0), (2, 3), (3, 1, 2), (4, 7), (6, 5), (5,)))
        _, adaptive = one_slice(Coding(), pic)
        assert adaptive.adaptive_marking
        assert adaptive.operations == ((1, 0), (2, 3), (3, 1, 2), (4, 7), (6, 5), (5,))

    def test_an_adaptive_marking_without_operations(self) -> None:
        _, header = one_slice(Coding(), Pic("P", poc=6, ops=()))
        assert (header.adaptive_marking, header.operations) == (True, ())

    def test_an_operation_that_does_not_exist(self) -> None:
        sps, pps = Coding().parsed()
        nal = slice_nal(Pic("P", poc=6, ops=((7, 0),)), Coding(), frame_num=1)
        with pytest.raises(H264Error, match="memory_management_control_operation"):
            parse_slice_header(nal, sps, pps)

    def test_a_picture_that_is_not_a_reference_has_no_marking(self) -> None:
        nal, header = one_slice(Coding(), Pic("B", poc=6, ref=False), data=DATA)
        assert header.nal_ref_idc == 0 and nal[0] >> 5 == 0
        assert (header.adaptive_marking, header.operations) == (False, ())
        assert header.marking_at == header.rest_at

    @pytest.mark.parametrize("cabac", [True, False], ids=["CABAC", "CAVLC"])
    @pytest.mark.parametrize(
        "pic",
        [
            Pic("I", poc=0, idr=True),
            Pic("I", poc=10),
            Pic("P", poc=10),
            Pic("P", poc=10, active=(3, 1), mods=(((0, 1), (1, 3)), ())),
            Pic("P", poc=10, ops=((1, 2), (1, 0))),
            Pic("B", poc=10, ref=False, active=(2, 2), mods=(((0, 1),), ((1, 0),))),
            Pic("B", poc=10, ref=True, ops=((1, 1),)),
            Pic("SP", poc=10),
            Pic("SI", poc=10),
        ],
        ids=["idr", "i", "p", "p-lists", "p-marks", "b-lists", "b-ref", "sp", "si"],
    )
    @pytest.mark.parametrize(
        ("deblocking", "idc"),
        [(False, 0), (True, 0), (True, 1), (True, 2)],
        ids=["no control", "filter on", "filter off", "filter off across slices"],
    )
    @pytest.mark.parametrize("seed", [0, 3, 5])
    def test_the_data_starts_where_the_header_ends(
        self, cabac: bool, pic: Pic, deblocking: bool, idc: int, seed: int
    ) -> None:
        coding = Coding(cabac=cabac, deblocking_control=deblocking)
        pic = Pic(**{**vars(pic), "seed": seed, "deblock": idc})
        _, header = one_slice(coding, pic, data=DATA)
        if cabac:
            assert slice_data(header, cabac=True) == DATA
        else:
            trim = seed % 8
            expected = bit_string(int.from_bytes(DATA, "big") >> trim, 8 * len(DATA) - trim) + "1"
            assert slice_data(header, cabac=False) == expected

    @pytest.mark.parametrize("cabac", [True, False], ids=["CABAC", "CAVLC"])
    def test_the_weights_of_the_tables_are_skipped(self, cabac: bool) -> None:
        coding = Coding(cabac=cabac, weighted_pred=True, weighted_bipred_idc=1)
        for pic in (
            Pic("P", poc=10, active=(3, 1), seed=1),
            Pic("B", poc=10, ref=False, active=(2, 3), seed=2),
            Pic("P", poc=10, active=(1, 1), seed=3, ops=((1, 0),)),
        ):
            _, header = one_slice(coding, pic, data=DATA)
            assert header.num_ref_idx_active[0] == (pic.active or (1, 1))[0]
            assert header.weights_at < header.marking_at
            assert header.adaptive_marking is (pic.ops is not None)
            if cabac:
                assert slice_data(header, cabac=True) == DATA

    def test_no_table_where_the_pps_does_not_ask_for_one(self) -> None:
        explicit = Coding(weighted_bipred_idc=2, weighted_pred=False)
        for kind, ref in (("P", True), ("B", False)):
            _, header = one_slice(explicit, Pic(kind, poc=10, ref=ref))
            assert header.weights_at == header.marking_at

    def test_a_pps_that_weights_p_slices_only(self) -> None:
        coding = Coding(weighted_pred=True, weighted_bipred_idc=0)
        _, p_slice = one_slice(coding, Pic("P", poc=10))
        _, b_slice = one_slice(coding, Pic("B", poc=10, ref=False))
        assert p_slice.weights_at < p_slice.marking_at
        assert b_slice.weights_at == b_slice.marking_at

    def test_where_each_part_of_the_header_is(self) -> None:
        coding = Coding(log2_max_frame_num=5, log2_max_poc_lsb=7)
        _, header = one_slice(
            coding, Pic("P", poc=40, mods=(((0, 1),), ())), frame_num=9, data=DATA
        )
        bits = rbsp_bits(header)
        assert bits[header.frame_num_at : header.frame_num_at + 5] == "01001"
        assert bits[header.poc_at : header.poc_at + 7] == bit_string(40, 7)
        # first_mb 0, slice_type 5 + 0, pps 0: three codes of 1, 5 and 1 bits
        assert header.frame_num_at == len("1" + "00110" + "1")
        assert header.poc_at == header.frame_num_at + 5

    def test_a_field_picture_is_told(self) -> None:
        coding = Coding(frame_mbs_only=False)
        _, frame = one_slice(coding, Pic("P", poc=10))
        _, field = one_slice(coding, Pic("P", poc=10, field=True))
        assert (frame.field_pic, field.field_pic) == (False, True)
        assert field.poc_lsb == 10

    def test_the_order_of_display_of_the_bottom_field(self) -> None:
        coding = Coding(bottom_field_pic_order=True)
        _, header = one_slice(coding, Pic("P", poc=10, delta_bottom=-3))
        assert (header.poc_lsb, header.delta_poc_bottom) == (10, -3)
        _, plain = one_slice(Coding(), Pic("P", poc=10))
        assert plain.delta_poc_bottom == 0

    def test_a_field_has_no_order_of_its_bottom_field(self) -> None:
        coding = Coding(frame_mbs_only=False, bottom_field_pic_order=True)
        _, field = one_slice(coding, Pic("P", poc=10, field=True, delta_bottom=-3), data=DATA)
        assert (field.field_pic, field.poc_lsb, field.delta_poc_bottom) == (True, 10, 0)
        assert slice_data(field, cabac=True) == DATA

    def test_redundant_pictures_are_counted(self) -> None:
        _, header = one_slice(Coding(redundant_pic_cnt=True), Pic("P", poc=10, redundant=2))
        assert header.redundant_pic_cnt == 2
        assert header.poc_lsb == 10

    def test_the_colour_plane_is_read_past(self) -> None:
        _, header = one_slice(Coding(separate_planes=True), Pic("P", poc=10), frame_num=7)
        assert (header.frame_num, header.poc_lsb) == (7, 10)

    @pytest.mark.parametrize("poc_type", [1, 2])
    def test_no_lsb_where_the_order_is_told_another_way(self, poc_type: int) -> None:
        _, header = one_slice(Coding(poc_type=poc_type), Pic("P", poc=10), frame_num=3, data=DATA)
        assert header.poc_lsb is None
        assert header.frame_num == 3
        assert slice_data(header, cabac=True) == DATA

    def test_a_slice_that_is_none(self) -> None:
        sps, pps = Coding().parsed()
        with pytest.raises(H264Error, match="tranche"):
            parse_slice_header(b"\x06\x05", sps, pps)

    def test_a_header_cut_short(self) -> None:
        sps, pps = Coding().parsed()
        nal = slice_nal(Pic("P", poc=10, ops=((1, 2),)), Coding(), frame_num=1)
        with pytest.raises(H264Error, match="tronquée"):
            parse_slice_header(nal[:3], sps, pps)

    def test_a_value_the_syntax_does_not_allow(self) -> None:
        sps, pps = Coding().parsed()
        bits = BitWriter()
        bits.ue(0)
        bits.ue(12)  # a slice_type that does not exist
        nal = bytes([0x41]) + (bits.value << (16 - bits.size)).to_bytes(2, "big")
        with pytest.raises(H264Error, match="slice_type"):
            parse_slice_header(nal, sps, pps)


class TestRewrite:
    """A slice rewritten with the numbers it had is the same bytes; with others, it is the same
    slice (every field and the slice data) except for those.
    """

    CODINGS = [
        pytest.param(Coding(cabac=True), id="CABAC"),
        pytest.param(Coding(cabac=False), id="CAVLC"),
        pytest.param(Coding(cabac=True, weighted_pred=True, weighted_bipred_idc=1), id="weights"),
        pytest.param(Coding(cabac=False, deblocking_control=False), id="no deblocking"),
        pytest.param(Coding(cabac=True, log2_max_frame_num=9, log2_max_poc_lsb=12), id="wide"),
    ]
    PICTURES = [
        pytest.param(Pic("I", poc=18), id="i"),
        pytest.param(Pic("P", poc=22), id="p"),
        pytest.param(Pic("P", poc=22, active=(2, 1), mods=(((0, 0), (1, 1)), ())), id="p-lists"),
        pytest.param(Pic("P", poc=22, ops=((1, 0), (1, 3))), id="p-marks"),
        pytest.param(
            Pic("B", poc=20, ref=False, active=(2, 2), mods=(((0, 1),), ((1, 0),))), id="b"
        ),
        pytest.param(Pic("B", poc=20, ref=True, ops=((1, 1),)), id="b-ref"),
        pytest.param(Pic("P", poc=22, ops=()), id="p-empty-marks"),
        pytest.param(Pic("P", poc=22, deblock=1), id="p-filter-off"),
        pytest.param(Pic("I", poc=18, deblock=2), id="i-filter-off-across-slices"),
        pytest.param(Pic("B", poc=20, ref=False, deblock=1), id="b-filter-off"),
    ]

    @pytest.mark.parametrize("coding", CODINGS)
    @pytest.mark.parametrize("pic", PICTURES)
    @pytest.mark.parametrize("seed", [0, 1, 6])
    def test_the_same_numbers_give_the_same_bytes(
        self, coding: Coding, pic: Pic, seed: int
    ) -> None:
        pic = Pic(**{**vars(pic), "seed": seed})
        sps, pps = coding.parsed()
        nal, header = one_slice(coding, pic, frame_num=9)
        assert rewrite_slice(header, sps, pps, frame_num=9, poc_lsb=header.poc_lsb) == nal
        assert rewrite_slice(header, sps, pps, frame_num=9) == nal

    @pytest.mark.parametrize("coding", CODINGS)
    @pytest.mark.parametrize("pic", PICTURES)
    @pytest.mark.parametrize("seed", [0, 1, 6])
    def test_other_numbers_change_nothing_else(self, coding: Coding, pic: Pic, seed: int) -> None:
        pic = Pic(**{**vars(pic), "seed": seed})
        sps, pps = coding.parsed()
        _, old = one_slice(coding, pic, frame_num=9, data=DATA)
        new_nal = rewrite_slice(old, sps, pps, frame_num=2, poc_lsb=5)
        new = parse_slice_header(new_nal, sps, pps)
        assert (new.frame_num, new.poc_lsb) == (2, 5)
        assert new.first_mb == old.first_mb and new.slice_type == old.slice_type
        assert new.nal_unit_type == old.nal_unit_type and new.nal_ref_idc == old.nal_ref_idc
        assert new.num_ref_idx_active == old.num_ref_idx_active
        assert new.modifications == old.modifications
        assert (new.adaptive_marking, new.operations) == (old.adaptive_marking, old.operations)
        assert new.data_at == old.data_at  # the numbers have the width they had
        assert slice_data(new, cabac=coding.cabac) == slice_data(old, cabac=coding.cabac)
        if coding.cabac:
            assert slice_data(new, cabac=True) == DATA

    def test_the_lsb_is_left_where_it_is_when_it_is_not_asked_for(self) -> None:
        coding = Coding()
        sps, pps = coding.parsed()
        _, old = one_slice(coding, Pic("P", poc=22), frame_num=9)
        new = parse_slice_header(rewrite_slice(old, sps, pps, frame_num=3), sps, pps)
        assert (new.frame_num, new.poc_lsb) == (3, 22)

    @pytest.mark.parametrize("coding", [Coding(poc_type=1), Coding(poc_type=2)])
    def test_an_order_of_display_that_is_not_an_lsb(self, coding: Coding) -> None:
        sps, pps = coding.parsed()
        _, old = one_slice(coding, Pic("P", poc=22), frame_num=9)
        new = parse_slice_header(rewrite_slice(old, sps, pps, frame_num=4), sps, pps)
        assert new.frame_num == 4 and new.poc_lsb is None
        assert slice_data(new, cabac=True) == slice_data(old, cabac=True)

    @pytest.mark.parametrize("coding", CODINGS)
    @pytest.mark.parametrize("idr_pic_id", [0, 1, 2, 3, 6, 7, 14, 15])
    @pytest.mark.parametrize("seed", range(8))
    def test_an_i_slice_becomes_an_idr_slice(
        self, coding: Coding, idr_pic_id: int, seed: int
    ) -> None:
        sps, pps = coding.parsed()
        _, old = one_slice(coding, Pic("I", poc=18, seed=seed), frame_num=5, data=DATA)
        nal = rewrite_slice(old, sps, pps, frame_num=0, poc_lsb=0, idr_pic_id=idr_pic_id)
        new = parse_slice_header(nal, sps, pps)
        assert nal[0] == 3 << 5 | NalType.IDR
        assert new.is_idr and new.is_intra
        assert (new.frame_num, new.poc_lsb, new.idr_pic_id) == (0, 0, idr_pic_id)
        assert (new.adaptive_marking, new.operations) == (False, ())
        assert slice_data(new, cabac=coding.cabac) == slice_data(old, cabac=coding.cabac)
        # no_output_of_prior_pics_flag and long_term_reference_flag: both 0
        assert rbsp_bits(new)[new.marking_at : new.marking_at + 2] == "00"
        assert new.rest_at == new.marking_at + 2

    def test_the_data_of_an_idr_slice_follows_its_header_bit_for_bit(self) -> None:
        # the flags are 1 bit for a sliding window and 2 for an IDR picture, idr_pic_id adds
        # its own: the data of a CAVLC slice shifts by what the header gained
        coding = Coding(cabac=False)
        sps, pps = coding.parsed()
        for seed in range(8):
            _, old = one_slice(coding, Pic("I", poc=18, seed=seed), frame_num=5, data=DATA)
            new = parse_slice_header(
                rewrite_slice(old, sps, pps, frame_num=0, poc_lsb=0, idr_pic_id=0), sps, pps
            )
            assert new.data_at - old.data_at == 1 + 1  # idr_pic_id 0 is one bit, one more flag
            assert slice_data(new, cabac=False) == slice_data(old, cabac=False)

    @pytest.mark.parametrize("cabac", [True, False], ids=["CABAC", "CAVLC"])
    @pytest.mark.parametrize("idr_pic_id", range(16))
    def test_cavlc_data_moves_by_whole_bytes_only_if_it_is_asked_to(
        self, cabac: bool, idr_pic_id: int
    ) -> None:
        # the header gains the code of idr_pic_id (1, 3, 5 or 7 bits, here for 0, 1 to 2, 3 to 6
        # and 7 to 14) and one bit of marking: a whole byte only for 7 to 14
        coding = Coding(cabac=cabac)
        sps, pps = coding.parsed()
        _, old = one_slice(coding, Pic("I", poc=18), frame_num=5, data=DATA)
        growth = 2 * (idr_pic_id + 1).bit_length()
        asked = {"idr_pic_id": idr_pic_id, "frame_num": 0, "poc_lsb": 0}
        if cabac or growth % 8 == 0:
            nal = rewrite_slice(old, sps, pps, whole_bytes=True, **asked)
            assert nal == rewrite_slice(old, sps, pps, **asked)
            new = parse_slice_header(nal, sps, pps)
            assert slice_data(new, cabac=cabac) == slice_data(old, cabac=cabac)
            assert cabac or new.data_at - old.data_at == growth
        else:
            with pytest.raises(MisalignedSlice, match=f"by {growth} bits"):
                rewrite_slice(old, sps, pps, whole_bytes=True, **asked)
            rewrite_slice(old, sps, pps, **asked)  # as long as it is not asked to

    @pytest.mark.parametrize("before", range(1, 8))
    @pytest.mark.parametrize("after", range(1, 8))
    def test_a_header_that_loses_or_gains_whole_bytes_is_fine(
        self, before: int, after: int
    ) -> None:
        # each operation on the list takes 2 bits: four more or fewer of them is a byte
        coding = Coding(cabac=False)
        sps, pps = coding.parsed()
        _, old = one_slice(coding, Pic("P", poc=22, mods=(((0, 0),) * before, ())), data=DATA)
        asked = {"frame_num": 9, "modifications": (((0, 0),) * after, ())}
        if (after - before) % 4:
            with pytest.raises(MisalignedSlice, match=f"by {2 * (after - before)} bits"):
                rewrite_slice(old, sps, pps, whole_bytes=True, **asked)
        else:
            nal = rewrite_slice(old, sps, pps, whole_bytes=True, **asked)
            new = parse_slice_header(nal, sps, pps)
            assert new.data_at - old.data_at == 2 * (after - before)
            assert slice_data(new, cabac=False) == slice_data(old, cabac=False)

    def test_the_bits_that_fill_the_byte_before_cabac_data_are_ones(self) -> None:
        coding = Coding(cabac=True)
        sps, pps = coding.parsed()
        for seed in range(8):
            _, old = one_slice(coding, Pic("I", poc=18, seed=seed), frame_num=5, data=DATA)
            for idr_pic_id in range(8):
                new = parse_slice_header(
                    rewrite_slice(old, sps, pps, frame_num=0, poc_lsb=0, idr_pic_id=idr_pic_id),
                    sps,
                    pps,
                )
                aligned = (new.data_at + 7) & ~7
                assert set(rbsp_bits(new)[new.data_at : aligned]) <= {"1"}
                assert len(new.rbsp) * 8 - aligned == 8 * len(DATA)

    def test_the_bytes_that_come_out_are_escaped(self) -> None:
        # slice data made of the very zeros that, once the header has moved them, meet
        coding = Coding(cabac=False)
        sps, pps = coding.parsed()
        data = b"\x00\x00\x00\x00\x00\x01\x00\x00\x02"
        for seed in range(8):
            _, old = one_slice(coding, Pic("I", poc=18, seed=seed), frame_num=5, data=data)
            nal = rewrite_slice(old, sps, pps, frame_num=0, poc_lsb=0, idr_pic_id=0)
            for at in range(len(nal) - 2):
                assert nal[at : at + 3] not in (b"\x00\x00\x00", b"\x00\x00\x01", b"\x00\x00\x02")
            new = parse_slice_header(nal, sps, pps)
            assert slice_data(new, cabac=False) == slice_data(old, cabac=False)

    def test_cabac_data_that_ends_in_zero_words_stays_the_same(self) -> None:
        coding = Coding(cabac=True)
        sps, pps = coding.parsed()
        data = b"\x91\x80\x00\x00\x00\x00"  # trailing bits, then two cabac_zero_words
        nal, old = one_slice(coding, Pic("P", poc=22), frame_num=3, data=data)
        assert nal.endswith(b"\x00\x00\x03\x00\x00\x03")
        assert rewrite_slice(old, sps, pps, frame_num=3, poc_lsb=22) == nal
        new = parse_slice_header(rewrite_slice(old, sps, pps, frame_num=1), sps, pps)
        assert slice_data(new, cabac=True) == data

    def test_the_first_header_bits_are_copied_as_they_are(self) -> None:
        coding = Coding()
        sps, pps = coding.parsed()
        nal = slice_nal(Pic("P", poc=22, mixed_types=True), coding, frame_num=9, first_mb=520)
        old = parse_slice_header(nal, sps, pps)
        new = parse_slice_header(rewrite_slice(old, sps, pps, frame_num=0, poc_lsb=0), sps, pps)
        assert (new.first_mb, new.slice_type, new.pps_id) == (520, SliceType.P, 0)
        assert rbsp_bits(new)[: old.frame_num_at] == rbsp_bits(old)[: old.frame_num_at]

    @pytest.mark.parametrize("coding", CODINGS)
    def test_the_modifications_are_replaced(self, coding: Coding) -> None:
        sps, pps = coding.parsed()
        pic = Pic("B", poc=20, ref=False, active=(3, 2), mods=(((0, 1),), ((1, 0), (0, 4))))
        _, old = one_slice(coding, pic, data=DATA)
        asked = (((1, 2), (1, 0), (0, 9)), ())
        new = parse_slice_header(
            rewrite_slice(old, sps, pps, frame_num=9, modifications=asked), sps, pps
        )
        assert new.modifications == asked
        assert slice_data(new, cabac=coding.cabac) == slice_data(old, cabac=coding.cabac)
        assert new.num_ref_idx_active == (3, 2)
        # a P slice has only the list 0 to write: the second is not
        _, p_old = one_slice(coding, Pic("P", poc=20, mods=(((0, 1),), ())), data=DATA)
        both = (((0, 3),), ((1, 1),))
        p_new = parse_slice_header(
            rewrite_slice(p_old, sps, pps, frame_num=9, modifications=both), sps, pps
        )
        assert p_new.modifications == (((0, 3),), ())
        assert slice_data(p_new, cabac=coding.cabac) == slice_data(p_old, cabac=coding.cabac)

    def test_the_modifications_of_an_i_slice_are_not_written(self) -> None:
        coding = Coding()
        sps, pps = coding.parsed()
        nal, old = one_slice(coding, Pic("I", poc=20), frame_num=9)
        assert (
            rewrite_slice(old, sps, pps, frame_num=9, modifications=(((0, 1),), ((1, 1),))) == nal
        )

    def test_the_modifications_can_be_taken_off(self) -> None:
        coding = Coding()
        sps, pps = coding.parsed()
        _, old = one_slice(coding, Pic("P", poc=20, mods=(((0, 1), (1, 2)), ())), data=DATA)
        new = parse_slice_header(
            rewrite_slice(old, sps, pps, frame_num=9, modifications=((), ())), sps, pps
        )
        assert new.modifications == ((), ())
        assert slice_data(new, cabac=True) == DATA

    @pytest.mark.parametrize("coding", CODINGS)
    @pytest.mark.parametrize(
        "ops",
        [(), ((1, 0),), ((1, 3), (1, 0)), ((1, 15), (1, 0), (1, 2))],
        ids=["none", "one", "two", "three"],
    )
    @pytest.mark.parametrize("sliding", [True, False], ids=["from sliding", "from adaptive"])
    def test_the_operations_of_the_marking_are_replaced(
        self, coding: Coding, ops: tuple[tuple[int, ...], ...], sliding: bool
    ) -> None:
        sps, pps = coding.parsed()
        pic = Pic("P", poc=20, ops=None if sliding else ((1, 4), (1, 1)))
        _, old = one_slice(coding, pic, data=DATA)
        new = parse_slice_header(
            rewrite_slice(old, sps, pps, frame_num=9, operations=ops), sps, pps
        )
        assert (new.adaptive_marking, new.operations) == (True, ops)
        assert slice_data(new, cabac=coding.cabac) == slice_data(old, cabac=coding.cabac)
        assert new.modifications == old.modifications

    def test_the_marking_is_left_alone_when_no_operations_are_given(self) -> None:
        coding = Coding()
        sps, pps = coding.parsed()
        for pic in (Pic("P", poc=20), Pic("P", poc=20, ops=((1, 4),)), Pic("P", poc=20, ops=())):
            nal, old = one_slice(coding, pic, frame_num=9)
            assert rewrite_slice(old, sps, pps, frame_num=9) == nal

    def test_the_marking_of_a_picture_that_is_no_reference_cannot_be_given(self) -> None:
        coding = Coding()
        sps, pps = coding.parsed()
        _, old = one_slice(coding, Pic("B", poc=20, ref=False))
        with pytest.raises(ValueError, match="no marking"):
            rewrite_slice(old, sps, pps, frame_num=9, operations=((1, 0),))

    def test_an_idr_slice_is_not_rewritten(self) -> None:
        coding = Coding()
        sps, pps = coding.parsed()
        _, idr = one_slice(coding, Pic("I", poc=0, idr=True), frame_num=0)
        with pytest.raises(ValueError, match="IDR"):
            rewrite_slice(idr, sps, pps, frame_num=0)

    @pytest.mark.parametrize(
        "pic",
        [Pic("P", poc=20), Pic("B", poc=20, ref=False), Pic("I", poc=20, ref=False)],
        ids=["p", "b", "i not a reference"],
    )
    def test_only_an_i_slice_of_a_reference_picture_becomes_an_idr_slice(self, pic: Pic) -> None:
        coding = Coding()
        sps, pps = coding.parsed()
        _, old = one_slice(coding, pic)
        with pytest.raises(ValueError, match="IDR"):
            rewrite_slice(old, sps, pps, frame_num=0, poc_lsb=0, idr_pic_id=0)

    def test_a_number_that_does_not_fit_is_refused(self) -> None:
        coding = Coding(log2_max_frame_num=4, log2_max_poc_lsb=6)
        sps, pps = coding.parsed()
        _, old = one_slice(coding, Pic("P", poc=20), frame_num=9)
        with pytest.raises(ValueError, match="does not fit"):
            rewrite_slice(old, sps, pps, frame_num=16)
        with pytest.raises(ValueError, match="does not fit"):
            rewrite_slice(old, sps, pps, frame_num=1, poc_lsb=64)


def cavlc_rbsp(head: str, data: str) -> tuple[bytes, int]:
    """The RBSP of a CAVLC slice whose header is the bits ``head`` and whose data is the bits
    ``data``, with its stop bit; and where its data starts.
    """
    bits = head + data + "1"
    bits += "0" * (-len(bits) % 8)
    return int(bits, 2).to_bytes(len(bits) // 8, "big"), len(head)


class TestJoin:
    """The slice data behind a header that has changed its length: every way that the old and the
    new header may end in a byte, for CABAC data and for CAVLC data.
    """

    @pytest.mark.parametrize("old", range(1, 18))
    @pytest.mark.parametrize("new", range(1, 18))
    @pytest.mark.parametrize(
        "data", ["", "0", "1", "0000000", "10110", "00000000", "1101001110001"]
    )
    def test_cavlc_data_goes_on_from_the_new_header(self, old: int, new: int, data: str) -> None:
        old_head = ("10" * 20)[:old]
        new_head = ("0110" * 5)[:new]
        rbsp, data_at = cavlc_rbsp(old_head, data)
        head = BitWriter()
        head.u(new, int(new_head, 2))
        joined = _join_slice_data(head, rbsp, data_at, cabac=False)
        assert joined == cavlc_rbsp(new_head, data)[0]

    @pytest.mark.parametrize("old", range(1, 18))
    @pytest.mark.parametrize("new", range(1, 18))
    def test_cabac_data_starts_on_the_next_byte(self, old: int, new: int) -> None:
        data = bytes([0x00, 0x00, 0xFF, 0x12])
        old_head = ("10" * 20)[:old]
        padding = -old % 8
        rbsp = int(old_head + "1" * padding, 2).to_bytes((old + padding) // 8, "big") + data
        new_head = ("0110" * 5)[:new]
        head = BitWriter()
        head.u(new, int(new_head, 2))
        joined = _join_slice_data(head, rbsp, old, cabac=True)
        expected = (
            int(new_head + "1" * (-new % 8), 2).to_bytes((new + (-new % 8)) // 8, "big") + data
        )
        assert joined == expected

    def test_a_slice_without_a_stop_bit_is_refused(self) -> None:
        head = BitWriter()
        head.u(3, 5)
        with pytest.raises(H264Error, match="bit d'arrêt"):
            _join_slice_data(head, b"\xa0\x00", 3, cabac=False)


class TestSei:
    def test_the_messages_of_a_sei_unit(self) -> None:
        unit = sei_of([(6, b"\x01\x80"), (5, b"abc"), (1, b"")])
        assert sei_messages(unit) == [(6, b"\x01\x80"), (5, b"abc"), (1, b"")]

    def test_types_and_sizes_from_255_on(self) -> None:
        messages = [(255, b"x" * 300), (600, b"y" * 255), (4, b"z" * 510)]
        unit = sei_of(messages)
        assert sei_messages(unit) == messages
        assert sei_nal(0, messages) == unit

    def test_a_unit_is_written_as_the_writer_of_the_tests_does(self) -> None:
        messages = [(6, b"\x01\x80"), (5, b"abc")]
        assert sei_nal(0, messages) == sei_of(messages)

    def test_a_payload_that_would_make_a_start_code_is_escaped(self) -> None:
        messages = [(5, b"\x00\x00\x01\x00\x00\x00"), (7, b"\x00\x00")]
        unit = sei_nal(0, messages)
        assert b"\x00\x00\x01" not in unit and b"\x00\x00\x00" not in unit
        assert sei_messages(unit) == messages

    def test_the_header_byte_keeps_the_reference_idc(self) -> None:
        assert sei_nal(2, [(5, b"a")])[0] == 2 << 5 | NalType.SEI
        assert sei_nal(0, [(5, b"a")])[0] == NalType.SEI

    def test_a_unit_without_messages(self) -> None:
        assert sei_messages(bytes([NalType.SEI, 0x80])) == []
        assert sei_nal(0, []) == bytes([NalType.SEI, 0x80])

    @pytest.mark.parametrize("cut", [2, 3, 4])
    def test_a_unit_cut_short(self, cut: int) -> None:
        unit = sei_of([(5, b"abcdef")])
        with pytest.raises(H264Error, match="tronquée"):
            sei_messages(unit[:cut])

    def test_a_size_that_goes_beyond_the_unit(self) -> None:
        unit = bytes([NalType.SEI, 5, 40, 1, 2, 3, 0x80])
        with pytest.raises(H264Error, match="tronquée"):
            sei_messages(unit)

    def test_another_unit_is_no_sei(self) -> None:
        with pytest.raises(H264Error, match="SEI"):
            sei_messages(Coding().sps())
        with pytest.raises(H264Error):
            sei_messages(b"")
