"""H.264 parameter sets and slice headers, read from streams written bit by bit (``avc``)."""

from __future__ import annotations

from collections.abc import Callable
from fractions import Fraction
from types import SimpleNamespace

import pytest

from bdstyler.bdmv.h264 import (
    SEI_RECOVERY_POINT,
    AccessUnitHead,
    BitReader,
    H264Error,
    Hrd,
    NalType,
    Pps,
    SliceStart,
    SliceType,
    Sps,
    access_unit_head,
    nal_units,
    parse_pps,
    parse_slice_start,
    parse_sps,
    profile_name,
    sei_payload_types,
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

    @pytest.mark.parametrize("mbaff", [True, False])
    def test_macroblock_pairs_of_interlaced_coding(self, avc: SimpleNamespace, mbaff: bool) -> None:
        spec = avc.Sps(frame_mbs_only=False, mbaff=mbaff, height_map_units=34, crop=(0, 0, 0, 2))
        sps = parse_sps(spec.nal())
        assert (sps.frame_mbs_only, sps.mb_adaptive_frame_field) == (False, mbaff)
        assert (sps.width, sps.height) == (1920, 1080)

    def test_progressive_coding_has_no_macroblock_pairs(self, avc: SimpleNamespace) -> None:
        assert not parse_sps(avc.Sps(mbaff=True).nal()).mb_adaptive_frame_field

    @pytest.mark.parametrize("separate", [True, False])
    def test_the_colour_planes_of_4_4_4_coded_apart_or_not(
        self, avc: SimpleNamespace, separate: bool
    ) -> None:
        spec = avc.Sps(
            profile_idc=244, chroma_format_idc=3, separate_colour_plane=separate, crop=None
        )
        sps = parse_sps(spec.nal())
        assert (sps.chroma_format_idc, sps.separate_colour_plane) == (3, separate)
        assert (sps.max_num_ref_frames, sps.sar, sps.timing) == (4, (1, 1), (1001, 48000, True))

    def test_one_colour_plane_for_the_others(self, avc: SimpleNamespace) -> None:
        assert not parse_sps(avc.Sps().nal()).separate_colour_plane
        assert not parse_sps(
            avc.Sps(chroma_format_idc=2, crop=(0, 0, 0, 8)).nal()
        ).separate_colour_plane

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


START_CODE = b"\x00\x00\x00\x01"


class TestSei:
    """The messages of an SEI NAL unit, walked by their sizes (§ 7.3.2.3.1)."""

    def test_the_recovery_point_that_x264_writes(self) -> None:
        assert sei_payload_types(bytes.fromhex("060601c480")) == [SEI_RECOVERY_POINT]

    def test_a_unit_without_a_message(self) -> None:
        assert sei_payload_types(b"\x06\x80") == []
        assert sei_payload_types(b"\x06") == []

    def test_every_message_in_order(self, avc: SimpleNamespace) -> None:
        unit = avc.sei((1, b"\x00\x00\x00\x00\x00"), (5, bytes(16)), avc.recovery_point)
        assert sei_payload_types(unit) == [1, 5, 6]

    def test_the_bytes_of_a_payload_are_not_taken_for_messages(self, avc: SimpleNamespace) -> None:
        """A user data message that holds what a recovery point looks like (06 01 c4)."""
        unit = avc.sei((5, b"\x06\x01\xc4"), (1, b"\x00\x00"))
        assert sei_payload_types(unit) == [5, 1]

    def test_a_type_and_a_size_of_255_or_more_take_more_bytes(self, avc: SimpleNamespace) -> None:
        unit = avc.sei((300, b"\x01"), (5, bytes(600)), avc.recovery_point)
        assert unit[1:4] == b"\xff\x2d\x01"  # 255 + 45, then the size
        assert sei_payload_types(unit) == [300, 5, 6]

    def test_the_emulation_prevention_bytes_are_not_part_of_a_size(
        self, avc: SimpleNamespace
    ) -> None:
        """00 00 00 in a payload is written 00 00 03 00: the message is five bytes long, not six,
        and the one after it is where the five bytes end."""
        unit = avc.sei((5, bytes(5)), avc.recovery_point)
        assert b"\x00\x00\x03" in unit and len(unit) > 1 + 2 + 5 + 3 + 1
        assert sei_payload_types(unit) == [5, 6]

    def test_a_message_that_the_unit_ends_inside_of_is_not_listed(
        self, avc: SimpleNamespace
    ) -> None:
        unit = avc.sei((5, bytes(40)), avc.recovery_point)
        assert sei_payload_types(unit[:-1]) == [5, 6]  # the trailing bits are not what is read
        assert sei_payload_types(unit[:-2]) == [5]  # the payload of the second is not there
        assert sei_payload_types(unit[:20]) == []  # the first message is cut
        assert sei_payload_types(unit[:2]) == []  # its size is not there
        assert sei_payload_types(b"\x06\xff\xff") == []  # a type that does not end


class TestAccessUnitHead:
    """What stands ahead of the first slice of a picture."""

    def test_the_idr_picture_of_a_stream_made_for_a_disc(self, avc: SimpleNamespace) -> None:
        unit = avc.access_unit("I", idr=True, sps=avc.Sps().nal())
        assert access_unit_head(unit) == AccessUnitHead(
            delimiter=True, delimiter_first=True, sps=True, pps=True, parameters=True
        )

    def test_the_first_picture_of_an_open_gop_that_carries_everything(
        self, avc: SimpleNamespace
    ) -> None:
        unit = avc.access_unit("I", sps=avc.Sps().nal(), recovery=True)
        assert access_unit_head(unit) == AccessUnitHead(True, True, True, True, True, True)

    def test_the_same_picture_as_x264_writes_it_into_a_matroska_file(
        self, avc: SimpleNamespace
    ) -> None:
        """The parameter sets are in the header of the file, not in the picture."""
        unit = avc.access_unit("I", recovery=True)
        assert access_unit_head(unit) == AccessUnitHead(True, True, False, False, True)

    def test_a_picture_that_is_none_of_that(self, avc: SimpleNamespace) -> None:
        assert access_unit_head(avc.access_unit("P")) == AccessUnitHead(True, True)
        assert access_unit_head(avc.access_unit("P", aud=False)) == AccessUnitHead()

    @pytest.mark.parametrize(("sets", "expected"), [("sps", (True, False)), ("pps", (False, True))])
    def test_one_parameter_set_is_not_both(
        self, avc: SimpleNamespace, sets: str, expected: tuple[bool, bool]
    ) -> None:
        unit = (
            avc.access_unit("I", idr=True, sps=avc.Sps().nal(), pps=False)
            if sets == "sps"
            else avc.access_unit("I", pps=True)
        )
        head = access_unit_head(unit)
        assert (head.sps, head.pps) == expected
        assert not head.parameters

    def test_an_sei_message_may_come_before_the_delimiter(self, avc: SimpleNamespace) -> None:
        """What ffmpeg does to the first picture of an x264 stream: it still has its delimiter."""
        unit = START_CODE + avc.sei((5, bytes(8))) + avc.access_unit("I", idr=True, recovery=True)
        head = access_unit_head(unit)
        assert (head.delimiter, head.delimiter_first, head.recovery_point) == (True, False, True)

    def test_an_sei_that_is_not_a_recovery_point_is_no_recovery_point(
        self, avc: SimpleNamespace
    ) -> None:
        unit = START_CODE.join([b"", avc.nal(9, b"\xf0", ref_idc=0), avc.sei((1, b"\x00\x00\x00"))])
        unit += avc.access_unit("I", aud=False)
        assert not access_unit_head(unit).recovery_point

    @pytest.mark.parametrize(
        "messages",
        [
            [(5, b"\x06\x01\xc4")],
            [(5, bytes(6))],
            [(1, b"\x00\x06\x00"), (5, b"\x06" * 4)],
        ],
        ids=["looks-like-one", "size-is-six", "type-is-not-six"],
    )
    def test_a_six_in_the_bytes_of_an_sei_is_no_recovery_point(
        self, avc: SimpleNamespace, messages: list[tuple[int, bytes]]
    ) -> None:
        """The NAL unit type of an SEI is 6, and so can be a byte of what it says: the messages are
        read by their types, not the bytes by their values."""
        unit = avc.annex_b(avc.nal(9, b"\xf0", ref_idc=0), avc.sei(*messages), avc.slice(0, "I"))
        assert b"\x06" in avc.sei(*messages)[1:]
        assert not access_unit_head(unit).recovery_point

    def test_what_comes_after_the_first_slice_is_not_the_head(self, avc: SimpleNamespace) -> None:
        """A packet that holds two pictures: the sets and the message of the second are its own."""
        unit = avc.access_unit("P") + avc.access_unit("I", sps=avc.Sps().nal(), recovery=True)
        assert access_unit_head(unit) == AccessUnitHead(True, True)

    def test_nothing_in_nothing(self) -> None:
        assert access_unit_head(b"") == AccessUnitHead()
        assert access_unit_head(b"no start code") == AccessUnitHead()


class TestTheSetsThatTheFirstSliceNames:
    """A decoder that starts at a picture needs the PPS that its slices name and the SPS that this
    PPS names: parameter sets of other numbers, or only one of the two, are of no use to it."""

    def test_the_sets_of_the_numbers_that_the_slice_names(self, avc: SimpleNamespace) -> None:
        unit = avc.access_unit(
            "I", sps=avc.Sps(sps_id=2).nal(), pps=avc.pps(1, 2), pps_id=1, recovery=True
        )
        assert access_unit_head(unit).parameters

    def test_a_pps_of_another_number_than_the_slice_names(self, avc: SimpleNamespace) -> None:
        """The head has a PPS and an SPS, but the slice names PPS 1 and the head has PPS 0."""
        unit = avc.access_unit("I", sps=avc.Sps().nal(), pps_id=1, recovery=True)
        head = access_unit_head(unit)
        assert (head.sps, head.pps, head.parameters) == (True, True, False)

    def test_an_sps_of_another_number_than_the_pps_names(self, avc: SimpleNamespace) -> None:
        """PPS 0 names SPS 1, and the SPS that stands ahead of it is SPS 0."""
        unit = avc.access_unit("I", sps=avc.Sps().nal(), pps=avc.pps(0, 1), recovery=True)
        head = access_unit_head(unit)
        assert (head.sps, head.pps, head.parameters) == (True, True, False)
        unit = avc.access_unit("I", sps=avc.Sps(sps_id=1).nal(), pps=avc.pps(0, 1), recovery=True)
        assert access_unit_head(unit).parameters

    def test_the_numbers_are_found_among_several_sets(self, avc: SimpleNamespace) -> None:
        """Two SPS and two PPS ahead of a slice that names PPS 1, which names SPS 1."""
        sets = avc.Sps().nal(), avc.Sps(sps_id=1).nal(), avc.pps(0, 0), avc.pps(1, 1)
        unit = avc.annex_b(*sets, avc.slice(0, "I", pps_id=1))
        assert access_unit_head(unit).parameters
        unit = avc.annex_b(*sets[:3], avc.slice(0, "I", pps_id=1))  # without PPS 1
        assert not access_unit_head(unit).parameters
        unit = avc.annex_b(sets[0], *sets[2:], avc.slice(0, "I", pps_id=1))  # without SPS 1
        assert not access_unit_head(unit).parameters

    def test_the_last_pps_of_a_number_is_the_one_that_counts(self, avc: SimpleNamespace) -> None:
        """A PPS of the same number that names another SPS, written after: the later one is in
        force, and its SPS is not there."""
        unit = avc.annex_b(
            avc.Sps().nal(), avc.pps(0, 0), avc.pps(0, 1), avc.slice(0, "I", pps_id=0)
        )
        assert not access_unit_head(unit).parameters

    @pytest.mark.parametrize("sets", [(), ("sps",), ("pps",)])
    def test_a_slice_with_less_than_the_two_sets_has_none(
        self, avc: SimpleNamespace, sets: tuple[str, ...]
    ) -> None:
        parts = {"sps": avc.Sps().nal(), "pps": avc.pps()}
        unit = avc.annex_b(*(parts[name] for name in sets), avc.slice(0, "I"))
        assert not access_unit_head(unit).parameters

    def test_sets_that_cannot_be_read_are_none(self, avc: SimpleNamespace) -> None:
        """An SPS and a PPS cut short, and a slice whose header is: nothing can be said."""
        cut = avc.annex_b(b"\x67\x64", b"\x68", avc.slice(0, "I"))
        assert not access_unit_head(cut).parameters
        ends_before_its_pps = b"\x65\x88"
        unit = avc.annex_b(avc.Sps().nal(), avc.pps(), ends_before_its_pps)
        assert not access_unit_head(unit).parameters

    def test_a_set_that_comes_after_the_first_slice_is_not_in_the_head(
        self, avc: SimpleNamespace
    ) -> None:
        unit = avc.annex_b(avc.slice(0, "I"), avc.Sps().nal(), avc.pps())
        assert not access_unit_head(unit).parameters


class TestASetWrittenTwice:
    """What the filters of the second copy did to a picture with an SEI message ahead of its slices
    (the sets that the first filter put after the message, the sets that the last put before it)."""

    def test_the_same_sets_twice_in_a_picture(self, avc: SimpleNamespace) -> None:
        sps, pps = avc.Sps().nal(), avc.pps()
        message = avc.sei(avc.recovery_point)
        twice = avc.annex_b(avc.nal(9, b"\xf0"), sps, pps, message, sps, pps, avc.slice(0, "I"))
        head = access_unit_head(twice)
        assert head.repeated and head.parameters
        once = avc.annex_b(avc.nal(9, b"\xf0"), sps, pps, message, avc.slice(0, "I"))
        assert not access_unit_head(once).repeated

    @pytest.mark.parametrize("which", ["sps", "pps"])
    def test_one_of_the_sets_twice_is_enough(self, avc: SimpleNamespace, which: str) -> None:
        sps, pps = avc.Sps().nal(), avc.pps()
        extra = sps if which == "sps" else pps
        assert access_unit_head(avc.annex_b(sps, pps, extra, avc.slice(0, "I"))).repeated

    def test_sets_that_differ_are_no_repetition(self, avc: SimpleNamespace) -> None:
        """Two PPS of other numbers, and an SPS of each number, are what a stream may carry."""
        unit = avc.annex_b(
            avc.Sps().nal(),
            avc.Sps(sps_id=1).nal(),
            avc.pps(0, 0),
            avc.pps(1, 1),
            avc.slice(0, "I"),
        )
        assert not access_unit_head(unit).repeated

    def test_what_comes_after_the_first_slice_is_not_counted(self, avc: SimpleNamespace) -> None:
        sps, pps = avc.Sps().nal(), avc.pps()
        unit = avc.annex_b(sps, pps, avc.slice(0, "I"), sps, pps)
        assert not access_unit_head(unit).repeated


def header_bytes(avc: SimpleNamespace, *, frame_num_bits: int = 0, slice_type: int = 7) -> bytes:
    """A slice NAL unit that ends right after the PPS id (``first_mb`` 0, PPS 0) and then
    ``frame_num_bits`` bits of ``frame_num``: nothing more, not even trailing bits.
    """
    bits = avc.BitWriter().ue(0).ue(slice_type).ue(0)
    if frame_num_bits:
        bits.u(frame_num_bits, 0)
    padding = -bits.size % 8
    return bytes([0x41]) + (bits.value << padding).to_bytes((bits.size + padding) // 8, "big")


class TestFieldPictures:
    """``field_pic_flag``, which follows the PPS id, the colour plane and ``frame_num``."""

    @staticmethod
    def sps_of(avc: SimpleNamespace, **changes: object) -> Sps:
        spec = avc.Sps(frame_mbs_only=False, height_map_units=34, crop=(0, 0, 0, 2), **changes)
        return parse_sps(spec.nal())

    def test_a_frame_picture(self, avc: SimpleNamespace) -> None:
        sps = self.sps_of(avc)
        head = parse_slice_start(avc.slice(0, "I", idr=True, field_pic=False), sps)
        assert head == SliceStart(0, SliceType.I, 0, field_pic=False)

    @pytest.mark.parametrize("bottom", [False, True], ids=["top field", "bottom field"])
    def test_a_field_picture(self, avc: SimpleNamespace, bottom: bool) -> None:
        sps = self.sps_of(avc)
        head = parse_slice_start(avc.slice(0, "P", field_pic=True, bottom_field=bottom), sps)
        assert head == SliceStart(0, SliceType.P, 0, field_pic=True)

    def test_a_field_picture_under_an_sps_that_says_mbaff(self, avc: SimpleNamespace) -> None:
        """What the SPS says (MBAFF) does not tell what each picture is."""
        sps = self.sps_of(avc, mbaff=True)
        assert sps.mb_adaptive_frame_field
        assert parse_slice_start(avc.slice(0, "B", field_pic=True), sps).field_pic is True
        assert parse_slice_start(avc.slice(0, "B", field_pic=False), sps).field_pic is False

    def test_where_the_slice_is_read_is_the_same_as_without_the_sps(
        self, avc: SimpleNamespace
    ) -> None:
        nal = avc.slice(6120, "B", same=False, field_pic=True)
        with_sps = parse_slice_start(nal, self.sps_of(avc))
        assert with_sps == SliceStart(6120, SliceType.B, 0, field_pic=True)
        assert parse_slice_start(nal) == SliceStart(6120, SliceType.B, 0)

    def test_a_stream_of_frames_only_has_no_flag_to_read(self, avc: SimpleNamespace) -> None:
        sps = parse_sps(avc.Sps().nal())
        assert sps.frame_mbs_only
        # whatever follows the PPS id: the stand-in bits of avc.slice, or the end of the header
        assert parse_slice_start(avc.slice(0, "I", idr=True), sps).field_pic is False
        assert parse_slice_start(header_bytes(avc), sps).field_pic is False

    @pytest.mark.parametrize("bits", [4, 9, 16])
    def test_frame_num_has_the_length_that_the_sps_gives(
        self, avc: SimpleNamespace, bits: int
    ) -> None:
        sps = self.sps_of(avc, log2_max_frame_num=bits)
        assert sps.log2_max_frame_num == bits
        for field in (False, True):
            nal = avc.slice(0, "P", field_pic=field, frame_num_bits=bits)
            assert parse_slice_start(nal, sps).field_pic is field

    def test_a_frame_num_read_at_the_wrong_length_shifts_the_flag(
        self, avc: SimpleNamespace
    ) -> None:
        """A field whose ``frame_num`` takes 9 bits, read with an SPS that says 4: the bit read as
        the flag is one of the zeros of ``frame_num``.
        """
        sps = self.sps_of(avc, log2_max_frame_num=4)
        nal = avc.slice(0, "P", field_pic=True, frame_num_bits=9)
        assert parse_slice_start(nal, sps).field_pic is False

    @pytest.mark.parametrize("field", [False, True])
    def test_the_flag_follows_the_colour_plane_and_frame_num(
        self, avc: SimpleNamespace, field: bool
    ) -> None:
        # colour_plane_id (2 bits) then frame_num: the reader skips both, so the order of the
        # two is not seen from the flag, only their lengths are
        sps = self.sps_of(avc, profile_idc=244, chroma_format_idc=3, separate_colour_plane=True)
        assert sps.separate_colour_plane
        nal = avc.slice(0, "P", field_pic=field, colour_plane=3)
        assert parse_slice_start(nal, sps).field_pic is field

    def test_the_two_bits_of_the_colour_plane_shift_the_flag_when_they_are_not_there(
        self, avc: SimpleNamespace
    ) -> None:
        nal = avc.slice(0, "P", field_pic=False, colour_plane=3)
        together = self.sps_of(avc, profile_idc=244, chroma_format_idc=3)
        assert not together.separate_colour_plane
        assert parse_slice_start(nal, together).field_pic is True  # a bit of frame_num

    def test_a_header_that_ends_before_the_flag_leaves_it_unknown(
        self, avc: SimpleNamespace
    ) -> None:
        sps = self.sps_of(avc)  # frame_num of 9 bits
        assert parse_slice_start(header_bytes(avc), sps).field_pic is None
        # frame_num of 7 bits ends the two bytes of the header exactly: the flag is missing
        sps = self.sps_of(avc, log2_max_frame_num=7)
        exact = header_bytes(avc, frame_num_bits=7)
        assert parse_slice_start(exact, sps) == SliceStart(0, SliceType.I, 0, field_pic=None)

    def test_the_first_three_fields_are_still_needed(self, avc: SimpleNamespace) -> None:
        with pytest.raises(H264Error, match="tronquée"):
            parse_slice_start(bytes([0x41, 0x00]), self.sps_of(avc))


class TestPictureNumbering:
    """What an SPS says of the numbers of its pictures: ``frame_num`` and the order of display."""

    @pytest.mark.parametrize("bits", [4, 6, 16])
    def test_the_bits_of_the_order_of_display_of_type_0(
        self, avc: SimpleNamespace, bits: int
    ) -> None:
        sps = parse_sps(avc.Sps(poc_type=0, log2_max_poc_lsb=bits).nal())
        assert (sps.poc_type, sps.log2_max_poc_lsb) == (0, bits)
        assert not sps.delta_pic_order_always_zero

    @pytest.mark.parametrize("always_zero", [False, True])
    def test_type_1_has_no_lsb_and_tells_whether_its_deltas_are_zero(
        self, avc: SimpleNamespace, always_zero: bool
    ) -> None:
        sps = parse_sps(avc.Sps(poc_type=1, delta_always_zero=always_zero).nal())
        assert (sps.poc_type, sps.log2_max_poc_lsb) == (1, 0)
        assert sps.delta_pic_order_always_zero is always_zero
        assert (sps.width, sps.height, sps.max_num_ref_frames) == (1920, 1080, 4)

    def test_type_2_has_nothing_to_say(self, avc: SimpleNamespace) -> None:
        sps = parse_sps(avc.Sps(poc_type=2).nal())
        assert (sps.poc_type, sps.log2_max_poc_lsb, sps.delta_pic_order_always_zero) == (
            2,
            0,
            False,
        )

    @pytest.mark.parametrize("allowed", [False, True])
    def test_gaps_in_frame_num(self, avc: SimpleNamespace, allowed: bool) -> None:
        sps = parse_sps(avc.Sps(gaps_allowed=allowed).nal())
        assert sps.gaps_in_frame_num_allowed is allowed
        assert (sps.width, sps.height) == (1920, 1080)  # the fields after it are still read right

    def test_a_stream_of_the_usual_kind_has_the_values_of_x264(self, avc: SimpleNamespace) -> None:
        sps = parse_sps(avc.Sps().nal())
        assert (sps.poc_type, sps.log2_max_poc_lsb, sps.log2_max_frame_num) == (0, 6, 9)
        assert not sps.gaps_in_frame_num_allowed

    def test_an_sps_made_by_hand_needs_none_of_these(self) -> None:
        sps = Sps(
            profile_idc=100,
            constraint_flags=0,
            level_idc=41,
            sps_id=0,
            width=1920,
            height=1080,
            chroma_format_idc=1,
            bit_depth_luma=8,
            bit_depth_chroma=8,
            max_num_ref_frames=4,
            log2_max_frame_num=4,
            frame_mbs_only=True,
            mb_adaptive_frame_field=False,
            sar=None,
            colour=None,
            timing=None,
            nal_hrd=None,
            vcl_hrd=None,
            pic_struct_present=False,
        )
        assert (sps.poc_type, sps.log2_max_poc_lsb, sps.gaps_in_frame_num_allowed) == (0, 0, False)


class TestPps:
    def test_the_usual_pps_of_x264(self, avc: SimpleNamespace) -> None:
        pps = parse_pps(avc.pps(default_refs=(3, 1), weighted_pred=True, weighted_bipred_idc=2))
        assert pps == Pps(
            pps_id=0,
            sps_id=0,
            cabac=True,
            bottom_field_pic_order_present=False,
            num_slice_groups=1,
            num_ref_idx_default=(3, 1),
            weighted_pred=True,
            weighted_bipred_idc=2,
            deblocking_filter_control_present=True,
            redundant_pic_cnt_present=False,
        )

    def test_every_flag_is_read_where_it_is(self, avc: SimpleNamespace) -> None:
        pps = parse_pps(
            avc.pps(
                pps_id=7,
                sps_id=3,
                cabac=False,
                bottom_field_pic_order=True,
                deblocking_control=False,
                redundant_pic_cnt=True,
                default_refs=(32, 2),
                weighted_bipred_idc=1,
            )
        )
        assert (pps.pps_id, pps.sps_id) == (7, 3)
        assert (pps.cabac, pps.bottom_field_pic_order_present) == (False, True)
        assert (pps.deblocking_filter_control_present, pps.redundant_pic_cnt_present) == (
            False,
            True,
        )
        assert (pps.num_ref_idx_default, pps.weighted_pred, pps.weighted_bipred_idc) == (
            (32, 2),
            False,
            1,
        )

    @pytest.mark.parametrize(
        ("groups", "write"),
        [
            (2, lambda bits: bits.ue(0).ue(5).ue(9)),  # type 0: a run length for each group
            (3, lambda bits: bits.ue(1)),  # type 1: nothing
            (3, lambda bits: bits.ue(2).ue(1).ue(8).ue(2).ue(7)),  # type 2: two rectangles
            (2, lambda bits: bits.ue(3).flag(True).ue(4)),  # type 3: box-out
            (2, lambda bits: bits.ue(4).flag(False).ue(0)),  # type 4: raster scan
            (2, lambda bits: bits.ue(5).flag(True).ue(9)),  # type 5: wipe
            (
                4,
                lambda bits: bits.ue(6).ue(3).u(2, 3).u(2, 1).u(2, 0).u(2, 2),
            ),  # type 6: 2 bits each
        ],
        ids=["type 0", "type 1", "type 2", "type 3", "type 4", "type 5", "type 6"],
    )
    def test_the_slice_groups_are_read_past(
        self, avc: SimpleNamespace, groups: int, write: Callable[..., object]
    ) -> None:
        pps = parse_pps(
            avc.pps(slice_groups=groups, group_map=write, default_refs=(4, 2), cabac=False)
        )
        assert pps.num_slice_groups == groups
        assert (pps.num_ref_idx_default, pps.cabac, pps.deblocking_filter_control_present) == (
            (4, 2),
            False,
            True,
        )

    def test_a_pps_cut_short(self, avc: SimpleNamespace) -> None:
        with pytest.raises(H264Error, match="tronquée"):
            parse_pps(avc.pps()[:2])

    def test_a_value_the_syntax_does_not_allow(self, avc: SimpleNamespace) -> None:
        nal = avc.nal(8, avc.BitWriter().ue(0).ue(40).rbsp())
        with pytest.raises(H264Error, match="seq_parameter_set_id"):
            parse_pps(nal)

    def test_another_unit_is_no_pps(self, avc: SimpleNamespace) -> None:
        with pytest.raises(H264Error, match="PPS"):
            parse_pps(avc.Sps().nal())
        with pytest.raises(H264Error):
            parse_pps(b"")


class TestBitReader:
    def test_it_says_how_many_bits_were_read(self) -> None:
        bits = BitReader(bytes([0b10100110, 0b01000000]))
        assert bits.position == 0
        bits.flag()
        assert bits.position == 1
        bits.ue()  # 010: 1
        assert bits.position == 4
        bits.u(5)
        assert bits.position == 9
