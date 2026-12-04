"""H.264 parameter sets and slice headers, read from streams written bit by bit (``avc``)."""

from __future__ import annotations

from fractions import Fraction
from types import SimpleNamespace

import pytest

from bdstyler.bdmv.h264 import (
    H264Error,
    Hrd,
    NalType,
    SliceStart,
    SliceType,
    nal_units,
    parse_slice_start,
    parse_sps,
    profile_name,
    unescape,
)


class TestBytes:
    def test_emulation_prevention_bytes_are_removed(self) -> None:
        escaped = b"\x00\x00\x03\x01\x07\x00\x00\x03\x00\x00\x03\x03"
        assert unescape(escaped) == b"\x00\x00\x01\x07\x00\x00\x00\x00\x03"

    def test_what_the_writer_escapes_the_reader_restores(self, avc: SimpleNamespace) -> None:
        rbsp = bytes([0, 0, 0, 1, 0, 0, 2, 0, 0, 3, 0, 0, 4, 9])
        escaped = avc.escape(rbsp)
        assert b"\x00\x00\x00" not in escaped and b"\x00\x00\x01" not in escaped
        assert unescape(escaped) == rbsp

    def test_start_codes_of_three_and_four_bytes(self) -> None:
        stream = b"\xff\x00\x00\x00\x01\x09\xf0\x00\x00\x01\x67\x64\x00\x00\x00\x00\x01\x65\x88"
        assert [stream[start:end] for start, end in nal_units(stream)] == [
            b"\x09\xf0",
            b"\x67\x64",
            b"\x65\x88",
        ]

    def test_escaped_zero_runs_do_not_split_a_unit(self, avc: SimpleNamespace) -> None:
        unit = avc.access_unit("P", slices=4)
        kinds = [unit[start] & 0x1F for start, _ in nal_units(unit)]
        assert kinds == [NalType.AUD, *[NalType.SLICE] * 4]

    def test_nothing_without_a_start_code(self) -> None:
        assert list(nal_units(b"")) == []
        assert list(nal_units(b"\x67\x64\x00\x28")) == []

    def test_names_of_the_profiles(self) -> None:
        assert [profile_name(idc) for idc in (66, 77, 100, 110, 999)] == [
            "Baseline",
            "Main",
            "High",
            "High 10",
            "999",
        ]


class TestSps:
    def test_a_bluray_stream_from_x264(self, avc: SimpleNamespace) -> None:
        sps = parse_sps(avc.Sps().nal())
        assert (sps.profile, sps.level, sps.profile_idc, sps.level_idc) == ("High", "4.1", 100, 41)
        assert (sps.width, sps.height) == (1920, 1080)
        assert sps.frame_mbs_only and not sps.mb_adaptive_frame_field
        assert (sps.chroma_format_idc, sps.bit_depth_luma, sps.bit_depth_chroma) == (1, 8, 8)
        assert (sps.max_num_ref_frames, sps.log2_max_frame_num, sps.sps_id) == (4, 9, 0)
        assert sps.sar == (1, 1)
        assert sps.colour == (1, 1, 1)
        assert sps.timing == (1001, 48000, True)
        assert sps.frame_rate == Fraction(24000, 1001)
        assert sps.nal_hrd == Hrd((40_000_000,), (30_000_000,), (False,))
        assert sps.vcl_hrd is None
        assert not sps.pic_struct_present
        assert (sps.max_num_reorder_frames, sps.max_dec_frame_buffering) == (2, 4)

    def test_an_escaped_sps_is_read_unescaped(self, avc: SimpleNamespace) -> None:
        nal = avc.Sps(timing=(1, 50, False)).nal()  # a tick of 1: 31 zero bits in a row
        assert b"\x00\x00\x03" in nal
        sps = parse_sps(nal)
        assert (sps.timing, sps.frame_rate) == ((1, 50, False), 25)
        assert sps.nal_hrd == Hrd((40_000_000,), (30_000_000,), (False,))

    def test_main_profile_gives_no_chroma_format(self, avc: SimpleNamespace) -> None:
        sps = parse_sps(avc.Sps(profile_idc=77, level_idc=40).nal())
        assert (sps.profile, sps.level, sps.chroma_format_idc, sps.bit_depth_luma) == (
            "Main",
            "4.0",
            1,
            8,
        )
        assert (sps.width, sps.height, sps.frame_rate) == (1920, 1080, Fraction(24000, 1001))

    def test_scaling_matrices_are_read_past(self, avc: SimpleNamespace) -> None:
        sps = parse_sps(avc.Sps(scaling_lists=True).nal())
        assert (sps.width, sps.height, sps.max_num_ref_frames, sps.sar) == (1920, 1080, 4, (1, 1))

    def test_picture_order_of_type_1_is_read_past(self, avc: SimpleNamespace) -> None:
        sps = parse_sps(avc.Sps(poc_type=1).nal())
        assert (sps.width, sps.height, sps.nal_hrd) == (
            1920,
            1080,
            Hrd((40_000_000,), (30_000_000,), (False,)),
        )

    def test_interlaced_coding_counts_pairs_of_lines(self, avc: SimpleNamespace) -> None:
        sps = parse_sps(avc.Sps(frame_mbs_only=False, height_map_units=34, crop=(0, 0, 0, 2)).nal())
        assert not sps.frame_mbs_only and sps.mb_adaptive_frame_field
        assert (sps.width, sps.height) == (1920, 1080)

    def test_an_uncropped_720p_picture(self, avc: SimpleNamespace) -> None:
        sps = parse_sps(avc.Sps(width_mbs=80, height_map_units=45, crop=None).nal())
        assert (sps.width, sps.height) == (1280, 720)

    def test_ten_bit_4_2_2_crops_whole_lines(self, avc: SimpleNamespace) -> None:
        spec = avc.Sps(profile_idc=122, chroma_format_idc=2, bit_depth=10, crop=(0, 0, 0, 8))
        sps = parse_sps(spec.nal())
        assert (sps.profile, sps.chroma_format_idc, sps.bit_depth_luma, sps.bit_depth_chroma) == (
            "High 4:2:2",
            2,
            10,
            10,
        )
        assert (sps.width, sps.height) == (1920, 1080)

    @pytest.mark.parametrize(
        ("sar_idc", "extended", "expected"),
        [(14, (0, 0), (4, 3)), (255, (64, 45), (64, 45)), (255, (0, 0), None), (0, (0, 0), None)],
    )
    def test_sample_aspect_ratios(
        self,
        avc: SimpleNamespace,
        sar_idc: int,
        extended: tuple[int, int],
        expected: tuple[int, int] | None,
    ) -> None:
        assert parse_sps(avc.Sps(sar_idc=sar_idc, extended_sar=extended).nal()).sar == expected

    def test_several_schedules_and_a_vcl_hrd(self, avc: SimpleNamespace) -> None:
        schedules = ((20_000_000, 15_000_000, False), (40_000_000, 30_000_000, True))
        sps = parse_sps(avc.Sps(nal_hrd=schedules, vcl_hrd=schedules[:1]).nal())
        assert sps.nal_hrd == Hrd((20_000_000, 40_000_000), (15_000_000, 30_000_000), (False, True))
        assert sps.vcl_hrd == Hrd((20_000_000,), (15_000_000,), (False,))

    def test_picture_structure_without_hrd(self, avc: SimpleNamespace) -> None:
        sps = parse_sps(avc.Sps(nal_hrd=None, pic_struct_present=True, restriction=None).nal())
        assert (sps.nal_hrd, sps.pic_struct_present, sps.max_num_reorder_frames) == (
            None,
            True,
            None,
        )

    def test_without_video_usability_information(self, avc: SimpleNamespace) -> None:
        sps = parse_sps(avc.Sps(vui=False).nal())
        assert (sps.sar, sps.colour, sps.timing, sps.frame_rate, sps.nal_hrd) == (
            None,
            None,
            None,
            None,
            None,
        )
        assert (sps.width, sps.height) == (1920, 1080)

    def test_level_1b_is_written_two_ways(self, avc: SimpleNamespace) -> None:
        main = avc.Sps(profile_idc=77, level_idc=11, constraint_flags=0x10)
        assert parse_sps(main.nal()).level == "1b"
        assert parse_sps(avc.Sps(level_idc=9).nal()).level == "1b"
        assert parse_sps(avc.Sps(level_idc=11).nal()).level == "1.1"

    def test_a_truncated_sps(self, avc: SimpleNamespace) -> None:
        with pytest.raises(H264Error, match="tronquée"):
            parse_sps(avc.Sps().nal()[:12])

    def test_a_value_the_syntax_does_not_allow(self, avc: SimpleNamespace) -> None:
        with pytest.raises(H264Error, match="pic_order_cnt_type = 3"):
            parse_sps(avc.Sps(poc_type=3).nal())

    def test_another_unit_is_no_sps(self, avc: SimpleNamespace) -> None:
        with pytest.raises(H264Error, match="SPS"):
            parse_sps(avc.slice(0, "I", idr=True))
        with pytest.raises(H264Error):
            parse_sps(b"")


class TestSliceStart:
    def test_the_first_slice_of_an_idr_picture(self, avc: SimpleNamespace) -> None:
        assert parse_slice_start(avc.slice(0, "I", idr=True)) == SliceStart(0, SliceType.I, 0)

    @pytest.mark.parametrize(("kind", "expected"), [("P", SliceType.P), ("B", SliceType.B)])
    def test_a_slice_further_in_its_picture(
        self, avc: SimpleNamespace, kind: str, expected: SliceType
    ) -> None:
        assert parse_slice_start(avc.slice(6120, kind, same=False)) == SliceStart(6120, expected, 0)

    def test_the_first_bit_tells_whether_a_slice_starts_its_picture(
        self, avc: SimpleNamespace
    ) -> None:
        assert avc.slice(0, "P")[1] & 0x80
        assert not avc.slice(2040, "P")[1] & 0x80

    def test_a_parameter_set_is_no_slice(self, avc: SimpleNamespace) -> None:
        with pytest.raises(H264Error, match="tranche"):
            parse_slice_start(avc.Sps().nal())
