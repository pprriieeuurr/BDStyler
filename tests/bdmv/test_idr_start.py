"""The first picture of a copied video made an IDR picture, without ffmpeg: clips written packet by
packet from pictures whose slice headers the tests write bit by bit (``stream_support``), read again
by the code of the tests (``clip_support``).

What is proven here is what the rewriting does to the numbers, the marking and the lists of each
picture, and to the packets of the clip; the refusals are in ``test_idr_start_refusals.py``, the
comparison of the decoded pictures and the work around the rewriting in
``test_idr_start_checks.py``; that the pictures are the same ones once they are decoded is for the
integration tests (``tests/integration/test_idr_start.py``), which have the real x264 and ffmpeg.
"""

from __future__ import annotations

import dataclasses
import os
import time
import tracemalloc
from pathlib import Path

import pytest

from bdstyler.bdmv import idr_start
from bdstyler.bdmv.h264 import NalType
from bdstyler.bdmv.h264_headers import sei_messages
from bdstyler.bdmv.idr_start import make_first_picture_idr
from bdstyler.bdmv.video_copy import scan_video

from .clip_support import (
    NULL_PID,
    OTHER_PIDS,
    PACKET,
    UNIT,
    ClipPicture,
    Packet,
    VideoUnit,
    others_of,
    packets_of,
    video_units,
)
from .conftest import VIDEO_PID
from .idr_support import (
    CODING,
    FIRST,
    build,
    bulky,
    leftovers,
    numbers,
    open_gop,
    renumbered,
    rewritten,
    weights_of,
    with_idr,
)
from .stream_support import (
    SHORT_START,
    START,
    Coding,
    Pic,
    marking_problems,
    nals_of,
    pcm_read,
    pcm_samples,
    slice_data,
    slice_nal,
    stand_in,
)


class TestOpenGop:
    @pytest.mark.parametrize("cabac", [True, False], ids=["CABAC", "CAVLC"])
    def test_the_numbers_of_the_pictures_start_again_from_the_first(
        self, tmp_path: Path, cabac: bool
    ) -> None:
        coding = Coding(cabac=cabac)
        built = build(tmp_path, open_gop(), coding)
        result = make_first_picture_idr(built.path, ffmpeg=None)
        assert (result.dropped, result.renumbered, result.until) == (2, 8, None)
        # (NAL unit type, frame_num, pic_order_cnt_lsb): the I picture, which became an IDR
        # picture, then the P picture of each run and the two B pictures that precede it
        assert numbers(built.path, coding) == [
            (NalType.IDR, 0, 0),
            (NalType.SLICE, 1, 6),
            (NalType.SLICE, 2, 2),
            (NalType.SLICE, 2, 4),
            (NalType.SLICE, 2, 12),
            (NalType.SLICE, 3, 8),
            (NalType.SLICE, 3, 10),
            (NalType.SLICE, 3, 18),
        ]

    @pytest.mark.parametrize("first", [61, 64, 70, 125, 127])
    def test_the_order_of_display_may_come_round_anywhere_in_the_clip(
        self, tmp_path: Path, first: int
    ) -> None:
        # the lsb of 64 values is 0 for the I picture and 62 and 60 for the pictures that
        # precede it, or goes from 125 to 1 while the pictures that follow it are shown
        built = build(tmp_path, open_gop(first))
        assert make_first_picture_idr(built.path, ffmpeg=None).dropped == 2
        assert [(fn, lsb) for _, fn, lsb in numbers(built.path, CODING)] == [
            (0, 0), (1, 6), (2, 2), (2, 4), (2, 12), (3, 8), (3, 10), (3, 18)
        ]  # fmt: skip

    def test_a_picture_that_is_not_a_reference_does_not_move_the_base_of_the_order_of_display(
        self, tmp_path: Path
    ) -> None:
        # the leading picture is 30 before the I picture: the picture that follows it is 4 after
        # the I picture, which is what its order of display is counted from, not from the B picture
        pictures = [Pic("I", poc=40, frame_num=5), Pic("B", poc=10, ref=False), Pic("P", poc=44)]
        built = build(tmp_path, pictures)
        assert make_first_picture_idr(built.path, ffmpeg=None).renumbered == 2
        assert numbers(built.path, CODING)[1] == (NalType.SLICE, 1, 4)

    @pytest.mark.parametrize("first", [12, 20])
    def test_an_order_of_display_that_is_half_the_range_of_the_lsb_away_is_ahead(
        self, tmp_path: Path, first: int
    ) -> None:
        # the lsb has 16 values: 12 then 4 (or 4 then 12) is eight ahead of the last reference
        # picture, never eight behind it (8.2.1.1): the P picture is no leading picture
        coding = Coding(log2_max_poc_lsb=4)
        built = build(tmp_path, [Pic("I", poc=first, frame_num=5), Pic("P", poc=first + 8)], coding)
        assert make_first_picture_idr(built.path, ffmpeg=None).dropped == 0
        assert numbers(built.path, coding) == [(NalType.IDR, 0, 0), (NalType.SLICE, 1, 8)]

    def test_the_first_picture_is_an_idr_picture(self, tmp_path: Path) -> None:
        built = build(tmp_path, open_gop())
        assert not scan_video(built.path).starts_with_idr
        make_first_picture_idr(built.path, ffmpeg=None)
        assert scan_video(built.path).starts_with_idr
        first = built.new()[0]
        assert first.kinds == [NalType.AUD, NalType.SPS, NalType.PPS, NalType.IDR]
        header = first.headers[0]
        assert (header.idr_pic_id, header.nal_ref_idc, header.is_intra) == (0, 3, True)
        assert (header.adaptive_marking, header.operations) == (False, ())

    def test_the_marking_and_the_lists_of_the_others_are_the_ones_they_had(
        self, tmp_path: Path
    ) -> None:
        built = build(tmp_path, open_gop())
        make_first_picture_idr(built.path, ffmpeg=None)
        for seen in built.new()[1:]:
            header = seen.headers[0]
            assert (header.adaptive_marking, header.operations) == (False, ())
            assert header.modifications == ((), ())

    def test_the_leading_pictures_are_left_out(self, tmp_path: Path) -> None:
        built = build(tmp_path, open_gop())
        make_first_picture_idr(built.path, ffmpeg=None)
        before = [(unit.pts, unit.dts) for unit in built.old_units()]
        after = [(unit.pts, unit.dts) for unit in built.new_units()]
        assert len(before) == 10
        assert after == before[:1] + before[3:]

    @pytest.mark.parametrize("cabac", [True, False], ids=["CABAC", "CAVLC"])
    @pytest.mark.parametrize("deblock", [0, 1, 2], ids=["filter on", "off", "off across slices"])
    def test_the_slices_keep_their_data(self, tmp_path: Path, cabac: bool, deblock: int) -> None:
        coding = Coding(cabac=cabac)
        pictures = [
            dataclasses.replace(p, slices=3, seed=n + 1, deblock=deblock)
            for n, p in enumerate(open_gop())
        ]
        built = build(tmp_path, pictures, coding)
        old = built.old()
        make_first_picture_idr(built.path, ffmpeg=None)
        new = built.new()
        assert len(new) == 8
        for after, before in zip(new, [old[0], *old[3:]], strict=True):
            assert len(after.headers) == 3
            for header, was in zip(after.headers, before.headers, strict=True):
                assert slice_data(header, cabac=cabac) == slice_data(was, cabac=cabac)
                assert (header.first_mb, header.slice_type) == (was.first_mb, was.slice_type)
                assert (header.nal_ref_idc, header.pps_id) == (was.nal_ref_idc, was.pps_id)

    def test_the_slices_of_a_picture_keep_their_start_codes(self, tmp_path: Path) -> None:
        pictures = [dataclasses.replace(p, slices=3) for p in open_gop()]
        built = build(tmp_path, pictures)
        make_first_picture_idr(built.path, ffmpeg=None)
        picture = built.new()[1].unit.picture
        # four bytes of start code before the delimiter and the first slice, three before the others
        assert picture.count(b"\x00\x00\x00\x01") == 2
        assert picture.count(b"\x00\x00\x01") == 2 + 2

    def test_a_slice_that_ends_in_zeros_keeps_the_byte_that_follows_them(
        self, tmp_path: Path
    ) -> None:
        # CABAC data may end with cabac_zero_words (7.4.2.10): 00 00 and an emulation prevention
        # byte, which the NAL unit that is written again must have as well
        data = b"\x55\x00\x00\x00\x01\x00\x00"
        built = build(tmp_path, [dataclasses.replace(p, data=data) for p in open_gop()])
        make_first_picture_idr(built.path, ffmpeg=None)
        for seen in built.new():
            (slice_nal,) = [n for n in nals_of(seen.unit.picture) if n[0] & 0x1F in (1, 5)]
            assert slice_nal.endswith(b"\x00\x00\x03")
            assert slice_data(seen.headers[0], cabac=True) == data

    def test_the_new_numbers_make_a_stream_that_a_decoder_can_follow(self, tmp_path: Path) -> None:
        built = build(tmp_path, open_gop())
        make_first_picture_idr(built.path, ffmpeg=None)
        assert marking_problems(renumbered(built), CODING) == []

    def test_a_cut_with_no_leading_picture_loses_none(self, tmp_path: Path) -> None:
        pictures = [FIRST, *[Pic("P", poc=16 + 2 * n) for n in range(1, 6)]]
        built = build(tmp_path, pictures)
        result = make_first_picture_idr(built.path, ffmpeg=None)
        assert (result.dropped, result.renumbered) == (0, 6)
        assert numbers(built.path, CODING) == [
            (NalType.IDR, 0, 0),
            *[(NalType.SLICE, n, 2 * n) for n in range(1, 6)],
        ]

    def test_a_picture_that_is_alone(self, tmp_path: Path) -> None:
        built = build(tmp_path, [FIRST])
        result = make_first_picture_idr(built.path, ffmpeg=None)
        assert (result.dropped, result.renumbered, result.until) == (0, 1, None)
        assert scan_video(built.path).starts_with_idr

    def test_sixteen_leading_pictures_are_the_most_a_clip_may_have(self, tmp_path: Path) -> None:
        pictures = [FIRST, *[Pic("B", poc=15 - n, ref=False) for n in range(16)], Pic("P", poc=20)]
        built = build(tmp_path, pictures)
        result = make_first_picture_idr(built.path, ffmpeg=None)
        assert (result.dropped, result.renumbered) == (16, 2)

    def test_the_parameter_sets_may_be_repeated(self, tmp_path: Path) -> None:
        pictures = open_gop()
        pictures[3] = dataclasses.replace(pictures[3], sets=True)
        built = build(tmp_path, pictures)
        assert make_first_picture_idr(built.path, ffmpeg=None).renumbered == 8
        assert built.new()[1].kinds == [NalType.AUD, NalType.SPS, NalType.PPS, NalType.SLICE]

    def test_the_units_that_close_a_picture_stay_with_it(self, tmp_path: Path) -> None:
        filler = bytes([NalType.FILLER]) + b"\xff\xff\x80"
        pictures = open_gop()
        pictures[0] = dataclasses.replace(pictures[0], after=(filler,))
        ends = (bytes([NalType.END_OF_SEQUENCE]), bytes([NalType.END_OF_STREAM]))
        pictures[9] = dataclasses.replace(pictures[9], after=ends)
        built = build(tmp_path, pictures)
        make_first_picture_idr(built.path, ffmpeg=None)
        new = built.new()
        assert new[0].kinds[-2:] == [NalType.IDR, NalType.FILLER]
        assert new[-1].kinds[-3:] == [NalType.SLICE, NalType.END_OF_SEQUENCE, NalType.END_OF_STREAM]

    def test_what_follows_the_last_unit_of_a_picture_stays_there(self, tmp_path: Path) -> None:
        def pad(units: list[bytes]) -> None:
            units[0] += b"\x00\x00"
            units[3] += b"\x00"

        built = build(tmp_path, open_gop(), edit=pad)
        make_first_picture_idr(built.path, ffmpeg=None)
        new = built.new_units()
        assert new[0].picture.endswith(b"\x00\x00") and new[1].picture.endswith(b"\x00")
        assert not new[2].picture.endswith(b"\x00")

    def test_a_picture_that_starts_with_a_message_that_goes_starts_with_its_slice(
        self, tmp_path: Path
    ) -> None:
        def short_start(units: list[bytes]) -> None:  # the slice has a start code of 3 bytes
            at = units[3].rindex(START)
            units[3] = units[3][:at] + SHORT_START + units[3][at + len(START) :]

        pictures = open_gop()
        pictures[3] = dataclasses.replace(pictures[3], aud=False, messages=((7, b"\x00"),))
        built = build(tmp_path, pictures, edit=short_start)
        make_first_picture_idr(built.path, ffmpeg=None)
        picture = built.new()[1].unit.picture
        assert picture[:4] == b"\x00\x00\x00\x01"
        assert picture[4] & 0x1F == NalType.SLICE

    def test_weighted_prediction_tables_are_kept(self, tmp_path: Path) -> None:
        coding = Coding(cabac=False, weighted_pred=True, weighted_bipred_idc=1)
        pictures = [dataclasses.replace(p, active=(2, 2)) for p in open_gop()]
        pictures[0] = open_gop()[0]
        built = build(tmp_path, pictures, coding)
        old = built.old()
        make_first_picture_idr(built.path, ffmpeg=None)
        for after, before in zip(built.new(), [old[0], *old[3:]], strict=True):
            assert weights_of(after.headers[0]) == weights_of(before.headers[0])
        assert sum(bool(weights_of(seen.headers[0])) for seen in built.new()) == 7

    def test_units_that_are_carried_and_not_looked_at(self, tmp_path: Path) -> None:
        extension = bytes([3 << 5 | NalType.SPS_EXTENSION, 0x80])
        pictures = open_gop()
        pictures[0] = dataclasses.replace(pictures[0], after=(extension,))
        built = build(tmp_path, pictures)
        make_first_picture_idr(built.path, ffmpeg=None)
        assert built.new()[0].kinds[-2:] == [NalType.IDR, NalType.SPS_EXTENSION]

    def test_a_delimiter_after_the_parameter_sets_is_the_one_of_the_picture(
        self, tmp_path: Path
    ) -> None:
        def delimiter_later(units: list[bytes]) -> None:
            delimiter, sps, pps, picture = nals_of(units[3])
            units[3] = b"".join(START + nal for nal in (sps, pps, delimiter, picture))

        pictures = open_gop()
        pictures[3] = dataclasses.replace(pictures[3], sets=True)
        built = build(tmp_path, pictures, edit=delimiter_later)
        assert make_first_picture_idr(built.path, ffmpeg=None).renumbered == 8

    def test_slices_of_a_picture_may_not_all_have_the_same_reference_idc(
        self, tmp_path: Path
    ) -> None:
        # nal_ref_idc is zero or not, for the slices of a picture (7.4.1.2.4): 2 and 3 go together
        other = slice_nal(Pic("I", poc=20), CODING, frame_num=6, first_mb=8, index=1)
        built = build(tmp_path, [FIRST, Pic("P", poc=20, after=(other,))])
        assert make_first_picture_idr(built.path, ffmpeg=None).renumbered == 2
        assert [header.nal_ref_idc for header in built.new()[1].headers] == [2, 3]

    def test_a_stream_that_has_no_reference_frame_in_its_sps_has_one_in_the_buffer(
        self, tmp_path: Path
    ) -> None:
        # num_ref_frames is 0 for a stream of I pictures: the buffer holds the last one the same
        coding = Coding(max_refs=0)
        pictures = [FIRST, Pic("I", poc=18), Pic("I", poc=20)]
        built = build(tmp_path, pictures, coding)
        assert make_first_picture_idr(built.path, ffmpeg=None).renumbered == 3
        assert marking_problems(renumbered(built), Coding(max_refs=1)) == []

    def test_a_b_picture_whose_buffer_holds_one_picture(self, tmp_path: Path) -> None:
        built = build(tmp_path, [FIRST, Pic("B", poc=20, ref=False)])
        assert make_first_picture_idr(built.path, ffmpeg=None).renumbered == 2

    def test_the_time_it_took_is_told(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        built = build(tmp_path, open_gop())
        replace = os.replace

        def slow(source: Path, target: Path) -> None:
            time.sleep(0.2)  # many ticks of the 15.6 ms clock of Python 3.11 on Windows
            replace(source, target)

        monkeypatch.setattr(os, "replace", slow)
        assert 0.05 <= make_first_picture_idr(built.path, ffmpeg=None).seconds < 60


def without_counter(packet: Packet) -> bytes:
    """A packet as it is, but for the continuity counter if it is a packet of the video."""
    if packet.pid != VIDEO_PID:
        return packet.raw
    return packet.raw[:7] + bytes([packet.raw[7] & 0xF0]) + packet.raw[8:]


def from_unit(packets: list[Packet], unit: VideoUnit) -> list[Packet]:
    """The packets of a clip from the first packet of ``unit`` to its end."""
    return packets[next(n for n, p in enumerate(packets) if p.raw == unit.first.raw) :]


class TestCavlcData:
    """The data of a CAVLC slice goes on from the bit where its header ends, and moves with it. The
    samples of an I_PCM macroblock follow bits that pad them to a byte of the RBSP (§ 7.3.5): they
    are where they were only if the data moved by a whole number of bytes. (The refusal of the
    headers that change by other numbers of bits is in ``test_idr_start_refusals.py``.)
    """

    @pytest.mark.parametrize("slices", [1, 3])
    def test_the_samples_of_the_i_pcm_macroblocks_are_where_they_were(
        self, tmp_path: Path, slices: int
    ) -> None:
        coding = Coding(cabac=False)
        pictures = [
            dataclasses.replace(pic, pcm=2, slices=slices, seed=n + 1)
            for n, pic in enumerate(open_gop())
        ]
        built = build(tmp_path, pictures, coding)
        make_first_picture_idr(built.path, ffmpeg=None)
        kept = [pictures[0], *pictures[3:]]  # the leading pictures are left out
        new = built.new()
        assert len(new) == len(kept)
        for seen, pic in zip(new, kept, strict=True):
            assert len(seen.headers) == slices
            for index, header in enumerate(seen.headers):
                assert pcm_read(header, pic.kind, 2) == pcm_samples(pic, index)

    def test_the_first_picture_gets_the_identifier_that_moves_its_data_by_a_byte(
        self, tmp_path: Path
    ) -> None:
        # the sliding window is one bit and the marking of an IDR picture two: with the identifier,
        # whose code is 1, 3, 5 or 7 bits (for 0, 1 and 2, 3 to 6, 7 to 14), 8 bits come in
        # the header only with 7 to 14; 7 is the first of them
        coding = Coding(cabac=False)
        built = build(tmp_path, [dataclasses.replace(FIRST, pcm=1), Pic("P", poc=20)], coding)
        old = built.old()[0].headers[0]
        make_first_picture_idr(built.path, ffmpeg=None)
        new = built.new()[0].headers[0]
        assert new.idr_pic_id == 7
        assert new.data_at - old.data_at == 8

    def test_cabac_data_does_not_care(self, tmp_path: Path) -> None:
        built = build(tmp_path, [FIRST, Pic("P", poc=20)])
        make_first_picture_idr(built.path, ffmpeg=None)
        assert built.new()[0].headers[0].idr_pic_id == 0

    @pytest.mark.parametrize("idr_pic_id", [0, 7])
    def test_an_idr_picture_after_the_first_may_have_the_identifier_of_the_other_one(
        self, tmp_path: Path, idr_pic_id: int
    ) -> None:
        pictures = [FIRST, Pic("B", poc=12, ref=False), Pic("P", poc=20)]
        pictures += [Pic("I", poc=0, idr=True, idr_pic_id=idr_pic_id)]
        built = build(tmp_path, pictures, Coding(cabac=False))
        assert make_first_picture_idr(built.path, ffmpeg=None).renumbered == 2


class TestWhereItStops:
    def test_the_next_idr_picture_and_what_follows_are_copied_as_they_are(
        self, tmp_path: Path
    ) -> None:
        built = build(tmp_path, with_idr(), audio_every=3, first_counter=7)
        result = make_first_picture_idr(built.path, ffmpeg=None)
        assert (result.dropped, result.renumbered) == (2, 8)
        tail = from_unit(packets_of(built.original), built.old_units()[10])
        moved = from_unit(packets_of(built.path), built.new_units()[8])
        assert [without_counter(p) for p in moved[: len(tail)]] == [
            without_counter(p) for p in tail
        ]
        assert {p.pid for p in moved[len(tail) :]} <= {NULL_PID}  # the padding to a unit, at most
        assert numbers(built.path, CODING)[8:] == [
            (NalType.IDR, 0, 0),
            (NalType.SLICE, 1, 2),
            (NalType.SLICE, 1, 6),
            (NalType.SLICE, 2, 4),
            (NalType.SLICE, 2, 12),
        ]

    def test_the_packets_of_other_streams_are_not_counted_with_the_video_after_the_join(
        self, tmp_path: Path
    ) -> None:
        # the video counters of the clip that follows the join are shifted (the pictures before it
        # are fewer); the other streams, whose PID has the low byte of the video's or its high
        # byte, keep their own counters
        built = build(tmp_path, bulky(with_idr()), audio_every=2)
        make_first_picture_idr(built.path, ffmpeg=None)
        tail = from_unit(packets_of(built.original), built.old_units()[10])
        moved = from_unit(packets_of(built.path), built.new_units()[8])
        assert {p.pid for p in tail} >= set(OTHER_PIDS)

        def counters(packets: list[Packet]) -> list[int]:
            return [p.counter for p in packets if p.pid == VIDEO_PID]

        assert counters(moved[: len(tail)]) != counters(tail)
        other = [p.raw for p in tail if p.pid in OTHER_PIDS]
        assert [p.raw for p in moved[: len(tail)] if p.pid in OTHER_PIDS] == other

    def test_the_time_up_to_the_next_idr_picture_is_told(self, tmp_path: Path) -> None:
        built = build(tmp_path, with_idr())
        result = make_first_picture_idr(built.path, ffmpeg=None)
        old = built.old_units()
        assert result.until == pytest.approx((old[10].pts - old[0].pts) / 90_000)
        assert result.until is not None and result.until > 0

    def test_what_follows_is_not_read_as_h264(self, tmp_path: Path) -> None:
        def junk(units: list[bytes]) -> None:
            units[11:] = [bytes([0xDE, 0xAD]) * 300 for _ in units[11:]]

        built = build(tmp_path, with_idr(), edit=junk)
        make_first_picture_idr(built.path, ffmpeg=None)
        old, new = built.old_units(), built.new_units()
        assert [u.pes for u in new[8:]] == [u.pes for u in old[10:]]

    def test_the_messages_of_the_pictures_that_follow_are_not_touched(self, tmp_path: Path) -> None:
        pictures = with_idr()
        for number in (10, 12):
            pictures[number] = dataclasses.replace(pictures[number], messages=((7, b"\x01\x02"),))
        built = build(tmp_path, pictures)
        make_first_picture_idr(built.path, ffmpeg=None)
        old, new = built.old_units(), built.new_units()
        assert [u.pes for u in new[8:]] == [u.pes for u in old[10:]]

    def test_the_next_idr_picture_may_belong_to_other_parameter_sets(self, tmp_path: Path) -> None:
        other = Coding(cabac=False, log2_max_frame_num=6, log2_max_poc_lsb=8, max_refs=4)
        tail = [Pic("I", poc=0, idr=True, idr_pic_id=1), Pic("P", poc=6)]
        built = build(tmp_path, [*open_gop(), *tail], edit=rewritten(10, tail, other))
        assert make_first_picture_idr(built.path, ffmpeg=None).renumbered == 8
        assert [u.pes for u in built.new_units()[8:]] == [u.pes for u in built.old_units()[10:]]

    def test_two_idr_pictures_in_a_row_tell_themselves_apart(self, tmp_path: Path) -> None:
        built = build(tmp_path, [FIRST, Pic("I", poc=0, idr=True, idr_pic_id=1)])
        assert make_first_picture_idr(built.path, ffmpeg=None).renumbered == 1

    def test_an_idr_picture_after_others_may_have_the_identifier_of_the_new_one(
        self, tmp_path: Path
    ) -> None:
        built = build(tmp_path, with_idr(idr_pic_id=0))
        assert make_first_picture_idr(built.path, ffmpeg=None).renumbered == 8


class TestTransport:
    @pytest.mark.parametrize("align", [True, False], ids=["whole units", "cut short"])
    @pytest.mark.parametrize("pictures", [open_gop(), with_idr()], ids=["open GOP", "with an IDR"])
    def test_the_clip_is_a_whole_number_of_units(
        self, tmp_path: Path, align: bool, pictures: list[Pic]
    ) -> None:
        built = build(tmp_path, bulky(pictures), align=align, audio_every=3)
        assert (built.path.stat().st_size % UNIT == 0) is align
        make_first_picture_idr(built.path, ffmpeg=None)
        assert built.path.stat().st_size % UNIT == 0
        packets = packets_of(built.path)
        last = max(at for at, packet in enumerate(packets) if packet.pid != NULL_PID)
        assert all(packet.pid == NULL_PID for packet in packets[last + 1 :])
        assert len(packets) - last - 1 < 32 + 32  # the padding to a unit, and what the clip had

    def test_the_stamps_the_pcr_and_the_random_access_of_the_pictures_that_stay_are_kept(
        self, tmp_path: Path
    ) -> None:
        built = build(tmp_path, bulky(open_gop()))
        old = built.old_units()
        make_first_picture_idr(built.path, ffmpeg=None)
        new = built.new_units()
        for after, before in zip(new, [old[0], *old[3:]], strict=True):
            assert len(after.packets) > 1
            assert (after.pts, after.dts) == (before.pts, before.dts)
            assert (after.pcr, after.rai) == (before.pcr, before.rai)
            assert after.first.ats == before.first.ats
            assert after.pes[:19] == before.pes[:19]  # the header of the PES packet
            # a PCR and the random access flag are the first packet's: nothing else carries them
            assert not any(p.adaptation and p.adaptation[0] & 0x50 for p in after.packets[1:])
        assert any(unit.pcr is not None for unit in new) and any(unit.rai for unit in new)

    @pytest.mark.parametrize("pcr", [True, False], ids=["with a PCR", "no adaptation field"])
    def test_the_new_first_picture_is_a_place_to_start_whatever_the_source_said(
        self, tmp_path: Path, pcr: bool
    ) -> None:
        # the source says nothing of random access in its first packet (it was no IDR picture):
        # an IDR picture is one, and the scan of the clip wants it said
        def unmarked(clip: list[ClipPicture]) -> None:
            clip[0] = dataclasses.replace(clip[0], rai=False, pcr=clip[0].pcr if pcr else None)

        built = build(tmp_path, bulky(open_gop()), stamps=unmarked)
        old = built.old_units()[0]
        assert (old.rai, old.pcr is not None, bool(old.first.adaptation)) == (False, pcr, pcr)
        make_first_picture_idr(built.path, ffmpeg=None)
        first = built.new_units()[0]
        assert first.rai and first.pcr == old.pcr
        assert not any(p.adaptation and p.adaptation[0] & 0x40 for p in first.packets[1:])
        assert scan_video(built.path).starts_with_idr

    @pytest.mark.parametrize("cabac", [True, False], ids=["CABAC", "CAVLC"])
    def test_a_picture_of_zeros_takes_a_few_times_its_size_in_memory(
        self, tmp_path: Path, cabac: bool
    ) -> None:
        # a run of zeros calls for a byte of 3 at every other byte: the data that takes most room
        # to write again (a legal one: cabac_zero_words, or a damaged region that was zeroed)
        coding = Coding(cabac=cabac)
        built = build(
            tmp_path, [dataclasses.replace(FIRST, data=bytes(1 << 20)), Pic("P", poc=20)], coding
        )
        size = len(built.old_units()[0].pes)
        tracemalloc.start()
        try:
            make_first_picture_idr(built.path, ffmpeg=None)
            peak = tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()
        assert peak < 20 * size

    def test_the_priority_of_the_packets_of_a_picture_is_the_one_of_its_first(
        self, tmp_path: Path
    ) -> None:
        def prioritize(data: bytearray) -> None:
            for at in range(0, len(data), 192):
                if data[at + 5] & 0x1F == 0x10 and data[at + 6] == 0x11 and data[at + 5] & 0x40:
                    data[at + 5] |= 0x20

        built = build(tmp_path, bulky(open_gop()), patch=prioritize)
        make_first_picture_idr(built.path, ffmpeg=None)
        for unit in built.new_units():
            assert len(unit.packets) > 1 and all(p.raw[5] & 0x20 for p in unit.packets)

    def test_every_packet_of_a_picture_has_the_time_of_its_first(self, tmp_path: Path) -> None:
        pictures = [
            dataclasses.replace(p, slices=4, data=stand_in(n, 300))
            for n, p in enumerate(open_gop())
        ]
        built = build(tmp_path, pictures)
        make_first_picture_idr(built.path, ffmpeg=None)
        for unit in built.new_units():
            assert len(unit.packets) > 4
            assert {packet.ats for packet in unit.packets} == {unit.first.ats}

    def test_the_times_of_the_packets_do_not_go_back(self, tmp_path: Path) -> None:
        built = build(tmp_path, with_idr(), audio_first=1, audio_every=2, audio_last=2)
        make_first_picture_idr(built.path, ffmpeg=None)
        packets = [p for p in packets_of(built.path) if p.pid != NULL_PID]
        times = [int.from_bytes(p.ats, "big") & 0x3FFFFFFF for p in packets]
        assert times == sorted(times)

    @pytest.mark.parametrize("size", [150, 250, 300, 380, 500, 777])
    @pytest.mark.parametrize("first", [0, 1, 3, 5, 7, 11, 15])
    def test_the_continuity_counters_of_the_video_go_on_from_where_they_were(
        self, tmp_path: Path, first: int, size: int
    ) -> None:
        # the first counter and the size of the pictures (how many packets each takes, and so by
        # how much the counters of the clip that is copied from the IDR picture on are shifted)
        # take every value that matters to the arithmetic modulo 16
        built = build(tmp_path, bulky(with_idr(), size), first_counter=first, audio_every=2)
        make_first_picture_idr(built.path, ffmpeg=None)
        counters = [p.counter for p in packets_of(built.path) if p.pid == VIDEO_PID]
        assert len(counters) > 20
        assert counters == [(first + n) % 16 for n in range(len(counters))]

    @pytest.mark.parametrize("first", [0, 5, 11, 15])
    def test_a_packet_of_the_video_that_holds_a_pcr_and_nothing_else_stays_one_when_counters_move(
        self, tmp_path: Path, first: int
    ) -> None:
        def pcr_only(data: bytearray) -> None:
            # the last padding packet becomes a packet of the video with an adaptation field and no
            # payload, which does not count: its counter is the one of the packet before
            def pid_at(at: int) -> int:
                return (data[at + 5] & 0x1F) << 8 | data[at + 6]

            ats = range(0, len(data), PACKET)
            at = max(n for n in ats if pid_at(n) == NULL_PID)
            before = max(n for n in ats if n < at and pid_at(n) == VIDEO_PID)
            header = bytes((0x47, VIDEO_PID >> 8, VIDEO_PID & 0xFF, 0x20 | data[before + 7] & 15))
            data[at + 4 : at + PACKET] = header + bytes((183, 0x10)) + bytes(6) + b"\xff" * 176

        built = build(
            tmp_path, bulky(with_idr()), first_counter=first, audio_every=2, patch=pcr_only
        )
        make_first_picture_idr(built.path, ffmpeg=None)
        video = [p for p in packets_of(built.path) if p.pid == VIDEO_PID]
        assert video[-1].raw[7] & 0x30 == 0x20  # an adaptation field, still, and no payload
        assert video[-1].counter == video[-2].counter  # which does not count, still
        assert [p.counter for p in video[:-1]] == [(first + n) % 16 for n in range(len(video) - 1)]

    def test_a_clip_that_is_a_whole_number_of_units_gets_no_padding(self, tmp_path: Path) -> None:
        # a last picture one packet longer each time: one of the clips is a whole number of units
        # as it is written, whatever the pictures before it are
        for extra in range(32):
            folder = tmp_path / str(extra)
            folder.mkdir()
            last = Pic("P", poc=40, data=b"\x55" * (100 + 184 * extra))
            built = build(folder, [*open_gop(), last], align=False)
            make_first_picture_idr(built.path, ffmpeg=None)
            packets = packets_of(built.path)
            assert len(packets) % 32 == 0
            padding = len(packets) - 1 - max(n for n, p in enumerate(packets) if p.pid != NULL_PID)
            assert padding < 32, extra

    @pytest.mark.parametrize(
        ("pictures", "options"),
        [
            pytest.param(open_gop(), {}, id="the clip ends with a picture"),
            pytest.param(open_gop(), {"audio_last": 3}, id="the clip ends with sound"),
            pytest.param(with_idr(), {"audio_every": 2}, id="the end of the clip is copied"),
        ],
    )
    def test_the_padding_has_the_time_of_the_last_packet(
        self, tmp_path: Path, pictures: list[Pic], options: dict[str, int]
    ) -> None:
        built = build(tmp_path, pictures, align=False, **options)
        make_first_picture_idr(built.path, ffmpeg=None)
        packets = packets_of(built.path)
        last = max(at for at, packet in enumerate(packets) if packet.pid != NULL_PID)
        padding = packets[last + 1 :]
        assert padding
        null = bytes([0x47, 0x1F, 0xFF, 0x10]) + b"\xff" * 184
        assert {packet.raw for packet in padding} == {packets[last].ats + null}

    def test_a_picture_of_any_size_fills_its_packets(self, tmp_path: Path) -> None:
        # the PES packet of each pair of pictures is one byte longer than the one before (the first
        # of a pair has a PCR, the second has not): the last packet of each has all the fill levels
        # of a packet, from no stuffing at all to a lot
        data = [b"\x55" * (100 + k // 2) for k in range(380)]
        pictures = [FIRST, *[Pic("P", poc=16 + 2 * k, data=data[k]) for k in range(380)]]
        built = build(tmp_path, pictures)
        old = built.old_units()
        make_first_picture_idr(built.path, ffmpeg=None)
        sizes = set()
        for number, (after, before) in enumerate(zip(built.new_units(), old, strict=True)):
            *middle, last = after.packets
            assert not any(packet.adaptation for packet in middle[1:])  # filled to the last byte
            field = last.adaptation
            assert set(field[1 + 6 * bool(field and field[0] & 0x10) :]) <= {0xFF}
            sizes.add(last.raw[8] + 1 if last.raw[7] & 0x20 else 0)
            if number:  # (the first picture becomes an IDR picture: its header is longer)
                assert len(after.picture) == len(before.picture)  # not a byte more
        assert {0, 1, 2, 3} <= sizes

    @pytest.mark.parametrize("packets", [1, 2, 3, 5, 33])
    def test_how_much_is_read_at_once_does_not_matter(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, packets: int
    ) -> None:
        pictures = bulky(with_idr())
        options: dict[str, int] = {"audio_every": 3, "audio_last": 2, "first_counter": 5}
        (tmp_path / "whole").mkdir()
        (tmp_path / "small").mkdir()
        whole = build(tmp_path / "whole", pictures, **options)
        make_first_picture_idr(whole.path, ffmpeg=None)
        monkeypatch.setattr(idr_start, "_CHUNK_PACKETS", packets)
        small = build(tmp_path / "small", pictures, **options)
        make_first_picture_idr(small.path, ffmpeg=None)
        assert small.path.read_bytes() == whole.path.read_bytes()

    def test_a_picture_that_has_a_presentation_time_only(self, tmp_path: Path) -> None:
        built = build(tmp_path, with_idr(), decoding_times=False)
        result = make_first_picture_idr(built.path, ffmpeg=None)
        old = built.old_units()
        assert old[0].dts is None
        assert result.until == pytest.approx((old[10].pts - old[0].pts) / 90_000)

    def test_time_stamps_may_use_all_of_their_33_bits(self, tmp_path: Path) -> None:
        # the first picture is just before 2**30 ticks, the IDR picture just after it
        built = build(tmp_path, with_idr(), first_pts=(1 << 30) - 40_000)
        old = built.old_units()
        assert old[0].pts < 1 << 30 < old[10].pts
        result = make_first_picture_idr(built.path, ffmpeg=None)
        assert result.until == pytest.approx((old[10].pts - old[0].pts) / 90_000)

    def test_a_pes_packet_of_the_video_may_have_any_stream_id_of_a_video(
        self, tmp_path: Path
    ) -> None:
        def restream(data: bytearray) -> None:
            for at in range(0, len(data), PACKET):
                packet = Packet(bytes(data[at : at + PACKET]))
                if packet.pid == VIDEO_PID and packet.start:
                    data[at + PACKET - len(packet.payload) + 3] = 0xEF

        built = build(tmp_path, open_gop(), patch=restream)
        assert make_first_picture_idr(built.path, ffmpeg=None).dropped == 2
        assert all(unit.pes[3] == 0xEF for unit in built.new_units())

    def test_the_length_of_a_pes_packet_that_does_not_fit_sixteen_bits_is_left_at_zero(
        self,
    ) -> None:
        header = b"\x00\x00\x01\xe0\x00\x10" + bytes(13)
        assert idr_start._with_size(header, 100)[4:6] == (len(header) - 6 + 100).to_bytes(2, "big")
        assert idr_start._with_size(header, 70_000)[4:6] == b"\x00\x00"
        assert (
            idr_start._with_size(header[:4] + bytes(2) + header[6:], 100)
            == header[:4] + bytes(2) + header[6:]
        )

    def test_the_video_may_be_on_another_pid(self, tmp_path: Path) -> None:
        built = build(tmp_path, open_gop(), pid=0x1B00, audio_every=2)
        assert idr_start.first_picture_problem(built.path) == "aucune image vidéo"
        with pytest.raises(idr_start.IdrStartRefused, match="aucune image vidéo"):
            make_first_picture_idr(built.path, ffmpeg=None)
        assert idr_start.first_picture_problem(built.path, pid=0x1B00) is None
        assert make_first_picture_idr(built.path, pid=0x1B00, ffmpeg=None).dropped == 2
        assert len(video_units(packets_of(built.path), 0x1B00)) == 8

    def test_the_other_streams_are_not_touched(self, tmp_path: Path) -> None:
        built = build(tmp_path, open_gop(), audio_first=2, audio_every=2, audio_last=3)
        before = others_of(packets_of(built.original))
        assert len(before) > 8
        make_first_picture_idr(built.path, ffmpeg=None)
        assert others_of(packets_of(built.path)) == before

    def test_a_length_that_a_pes_packet_says_is_said_again(self, tmp_path: Path) -> None:
        pictures = with_idr()
        # a message that the first picture loses: its PES packet is shorter than it was
        pictures[0] = dataclasses.replace(pictures[0], messages=((6, b"\x01\x80" * 20),))
        built = build(tmp_path, pictures, bounded=True)
        make_first_picture_idr(built.path, ffmpeg=None)
        new = built.new_units()
        assert [int.from_bytes(u.pes[4:6], "big") for u in new] == [len(u.pes) - 6 for u in new]
        assert new[0].pes[4:6] != built.old_units()[0].pes[4:6]

    def test_a_length_that_was_left_at_zero_is_left_there(self, tmp_path: Path) -> None:
        built = build(tmp_path, open_gop())
        make_first_picture_idr(built.path, ffmpeg=None)
        assert built.new_units()
        assert all(unit.pes[4:6] == b"\x00\x00" for unit in built.new_units())

    def test_the_clip_is_replaced_only_when_it_is_done(self, tmp_path: Path) -> None:
        built = build(tmp_path, open_gop())
        make_first_picture_idr(built.path, ffmpeg=None)
        assert leftovers(built.path) == []
        assert built.path.read_bytes() != built.before()

    def test_a_file_that_a_stopped_run_left_is_written_over(self, tmp_path: Path) -> None:
        built = build(tmp_path, open_gop())
        stale = built.path.with_name(built.path.name + ".idr")
        stale.write_bytes(b"x" * 100_000)
        make_first_picture_idr(built.path, ffmpeg=None)
        assert leftovers(built.path) == []
        assert scan_video(built.path).starts_with_idr


def messages_of(unit: VideoUnit) -> list[list[int]]:
    """The types of the messages of each SEI NAL unit of a picture."""
    return [
        [kind for kind, _ in sei_messages(nal)]
        for nal in nals_of(unit.picture)
        if nal[0] & 0x1F == NalType.SEI
    ]


def sei_units(unit: VideoUnit) -> list[bytes]:
    """The SEI NAL units of a picture, as they are."""
    return [nal for nal in nals_of(unit.picture) if nal[0] & 0x1F == NalType.SEI]


class TestSei:
    def test_the_recovery_point_of_the_first_picture_goes(self, tmp_path: Path) -> None:
        pictures = open_gop()
        pictures[0] = dataclasses.replace(pictures[0], messages=((6, b"\x00\x00\x80"),))
        built = build(tmp_path, pictures)
        assert built.old()[0].kinds.count(NalType.SEI) == 1
        make_first_picture_idr(built.path, ffmpeg=None)
        assert built.new()[0].kinds == [NalType.AUD, NalType.SPS, NalType.PPS, NalType.IDR]

    def test_the_other_messages_of_the_unit_that_had_it_stay(self, tmp_path: Path) -> None:
        messages = ((0, b"\x03\x01\x02"), (6, b"\x00\x00\x80"), (5, b"u" * 300), (7, b"\x00"))
        pictures = open_gop()
        pictures[0] = dataclasses.replace(pictures[0], messages=messages)
        built = build(tmp_path, pictures)
        make_first_picture_idr(built.path, ffmpeg=None)
        (sei,) = sei_units(built.new()[0].unit)
        assert sei_messages(sei) == [(0, b"\x03\x01\x02"), (5, b"u" * 300)]
        assert sei[0] >> 5 == 0  # as it was

    def test_the_timing_messages_stay_as_they_were(self, tmp_path: Path) -> None:
        # buffering period (0) and picture timing (1): the pictures that stay keep their time
        # stamps, so that what they say about the buffer is still true
        messages = ((0, b"\x0f\x80\x12\x34"), (1, b"\x00\x00\x01\x02\x03"))
        pictures = [dataclasses.replace(p, messages=messages) for p in open_gop()]
        built = build(tmp_path, pictures)
        old = built.old()
        make_first_picture_idr(built.path, ffmpeg=None)
        for after, before in zip(built.new(), [old[0], *old[3:]], strict=True):
            assert sei_units(after.unit) == sei_units(before.unit) != []

    def test_a_message_that_repeats_a_marking_goes_from_the_pictures_that_are_numbered_again(
        self, tmp_path: Path
    ) -> None:
        pictures = [dataclasses.replace(p, messages=((7, b"\x01"), (5, b"u"))) for p in open_gop()]
        built = build(tmp_path, pictures)
        make_first_picture_idr(built.path, ffmpeg=None)
        assert [messages_of(seen.unit) for seen in built.new()] == [[[5]]] * 8

    def test_a_recovery_point_of_a_later_picture_stays(self, tmp_path: Path) -> None:
        pictures = open_gop()
        pictures[3] = dataclasses.replace(pictures[3], messages=((6, b"\x00\x00\x80"),))
        built = build(tmp_path, pictures)
        make_first_picture_idr(built.path, ffmpeg=None)
        assert messages_of(built.new()[1].unit) == [[6]]

    def test_the_messages_of_the_pictures_that_are_left_out_do_not_matter(
        self, tmp_path: Path
    ) -> None:
        pictures = open_gop()
        pictures[1] = dataclasses.replace(pictures[1], messages=((6, b"\x00"), (7, b"\x00")))
        built = build(tmp_path, pictures)
        assert make_first_picture_idr(built.path, ffmpeg=None).dropped == 2


class TestRenumbering:
    """The operations that name pictures, for the numbers of the copy."""

    def test_a_window_that_the_copy_would_not_close_in_the_same_place_is_made_explicit(
        self, tmp_path: Path
    ) -> None:
        # a reference picture of the leading ones is left out: the buffer of the copy holds one
        # picture less than the buffer of the source, so that the sliding window of the source
        # takes the I picture off one picture earlier than the window of the copy would
        pictures = [
            FIRST,  # frame_num 5
            Pic("P", poc=12),  # a leading picture that others could use: frame_num 6
            Pic("P", poc=20, mods=(((0, 1),), ())),  # 7: its list starts with the I picture
            Pic("P", poc=24),  # 8: the window of the source takes the I picture off
            Pic("P", poc=28),  # 9: and the leading picture, that the copy does not have
        ]
        built = build(tmp_path, pictures)
        result = make_first_picture_idr(built.path, ffmpeg=None)
        assert (result.dropped, result.renumbered) == (1, 4)
        assert numbers(built.path, CODING) == [
            (NalType.IDR, 0, 0),
            (NalType.SLICE, 1, 4),
            (NalType.SLICE, 2, 8),
            (NalType.SLICE, 3, 12),
        ]
        first, one, two, three = renumbered(built)
        assert one.modifications == (((0, 0),), ())  # it was (0, 1): a picture lies between
        assert [h.adaptive_marking for h in (one, two, three)] == [False, True, False]
        assert two.operations == ((1, 1),)  # the picture of frame_num 0, from 2
        assert marking_problems([first, one, two, three], CODING) == []

    def test_the_operations_of_the_source_that_name_a_picture_the_copy_has_are_translated(
        self, tmp_path: Path
    ) -> None:
        pictures = [
            FIRST,  # frame_num 5
            Pic("P", poc=12),  # leading: 6
            # 7: unmarks the I picture (7 - 1 - 1) and the leading one (7 - 0 - 1)
            Pic("P", poc=20, ops=((1, 1), (1, 0)), mods=(((0, 1),), ())),
            Pic("P", poc=24, ops=((1, 3),)),  # 8: unmarks 4, which the cut took away
            Pic("P", poc=28),
        ]
        built = build(tmp_path, pictures)
        make_first_picture_idr(built.path, ffmpeg=None)
        first, one, two, three = renumbered(built)
        assert (one.adaptive_marking, one.operations) == (True, ((1, 0),))  # the I picture
        assert (two.adaptive_marking, two.operations) == (True, ())  # nothing to take off
        assert (three.adaptive_marking, three.operations) == (False, ())
        assert marking_problems([first, one, two, three], CODING) == []

    def test_the_numbers_come_round_in_the_source_and_in_the_copy(self, tmp_path: Path) -> None:
        coding = Coding(log2_max_poc_lsb=4, max_refs=4)
        # frame_num 14, 15, 0, 1... in the source; 0, 1... 15, 0, 1 in the copy; the order of
        # display goes round every eight pictures
        pictures = [Pic("I", poc=20, frame_num=14)]
        pictures += [Pic("P", poc=20 + 2 * k) for k in range(1, 21)]
        pictures[17] = dataclasses.replace(pictures[17], ops=((1, 1),))  # P17 unmarks P15
        built = build(tmp_path, pictures, coding)
        make_first_picture_idr(built.path, ffmpeg=None)
        assert numbers(built.path, coding) == [
            (NalType.IDR, 0, 0),
            *[(NalType.SLICE, k % 16, (2 * k) % 16) for k in range(1, 21)],
        ]
        headers = renumbered(built)
        # frame_num 1 unmarks the picture of frame_num 15: all the way round the other way
        assert (headers[17].adaptive_marking, headers[17].operations) == (True, ((1, 1),))
        assert marking_problems(headers, coding) == []

    def test_an_operation_of_the_source_may_name_a_picture_across_the_wrap_of_frame_num(
        self, tmp_path: Path
    ) -> None:
        coding = Coding(max_refs=4)
        pictures = [
            Pic("I", poc=16, frame_num=14),
            Pic("P", poc=20),  # 15
            Pic("P", poc=24),  # 0
            Pic("P", poc=28, ops=((1, 2),)),  # 1: 1 - 3 is 14 (the I picture) all the way round
        ]
        built = build(tmp_path, pictures, coding)
        make_first_picture_idr(built.path, ffmpeg=None)
        last = renumbered(built)[3]
        assert (last.frame_num, last.adaptive_marking, last.operations) == (3, True, ((1, 2),))

    def test_a_first_picture_that_unmarks_pictures_of_before_the_cut_is_left_as_an_idr_picture(
        self, tmp_path: Path
    ) -> None:
        # what it takes off the buffer is not in the clip, and an IDR picture takes off everything
        first = dataclasses.replace(FIRST, ops=((1, 0), (1, 3)))
        built = build(tmp_path, [first, Pic("P", poc=20), Pic("P", poc=24)])
        assert make_first_picture_idr(built.path, ffmpeg=None).renumbered == 3
        idr, one, two = renumbered(built)
        assert (idr.is_idr, idr.operations) == (True, ())
        assert (one.frame_num, one.adaptive_marking, two.frame_num) == (1, False, 2)

    def test_a_picture_that_is_unmarked_twice_is_unmarked_once(self, tmp_path: Path) -> None:
        built = build(tmp_path, [FIRST, Pic("P", poc=20, ops=((1, 0), (1, 0)))])
        make_first_picture_idr(built.path, ffmpeg=None)
        assert renumbered(built)[1].operations == ((1, 0),)

    def test_a_list_names_the_pictures_it_names_in_the_numbers_of_the_copy(
        self, tmp_path: Path
    ) -> None:
        coding = Coding(max_refs=4)
        pictures = [
            Pic("I", poc=16, frame_num=3),
            Pic("P", poc=12),  # leading: 4
            Pic("P", poc=20, mods=(((0, 1),), ())),  # 5: starts with the I picture
            # 6: three entries: the picture of 5, the I picture, the picture of 5 again
            Pic("P", poc=24, active=(3, 1), mods=(((0, 0), (0, 1), (1, 1)), ())),
        ]
        built = build(tmp_path, pictures, coding)
        make_first_picture_idr(built.path, ffmpeg=None)
        _, one, two = renumbered(built)
        assert one.modifications == (((0, 0),), ())
        assert two.modifications == (((0, 0), (0, 0), (1, 0)), ())
        assert two.num_ref_idx_active == (3, 0)

    def test_a_list_that_names_the_same_picture_twice_in_a_row_goes_all_the_way_round(
        self, tmp_path: Path
    ) -> None:
        pictures = [FIRST, Pic("P", poc=20, active=(2, 1), mods=(((0, 0), (0, 15)), ()))]
        built = build(tmp_path, pictures)
        make_first_picture_idr(built.path, ffmpeg=None)
        assert renumbered(built)[1].modifications == (((0, 0), (0, 15)), ())

    def test_both_lists_of_a_b_picture_are_translated(self, tmp_path: Path) -> None:
        pictures = [
            FIRST,  # 5
            Pic("P", poc=12),  # leading: 6
            Pic("P", poc=24, mods=(((0, 1),), ())),  # 7: starts with the I picture
            # 8: after the I picture and before the P picture on the screen; list 0 is made to
            # start with the P picture (7), list 1 with the I picture (5)
            Pic("B", poc=20, ref=False, mods=(((0, 0),), ((0, 2),))),
        ]
        built = build(tmp_path, pictures)
        make_first_picture_idr(built.path, ffmpeg=None)
        b = renumbered(built)[2]
        assert b.modifications == (((0, 0),), ((0, 1),))
        assert b.num_ref_idx_active == (1, 1)

    def test_a_b_picture_between_two_pictures_that_stay_keeps_its_lists(
        self, tmp_path: Path
    ) -> None:
        # the buffer holds the leading picture too: the lists of the B picture, which start with
        # the pictures that lie on either side of it on the screen, do not reach it
        pictures = [
            FIRST,
            Pic("P", poc=12),  # leading
            Pic("P", poc=24, mods=(((0, 1),), ())),
            Pic("B", poc=20, ref=False),
        ]
        built = build(tmp_path, pictures)
        make_first_picture_idr(built.path, ffmpeg=None)
        assert renumbered(built)[2].modifications == ((), ())

    def test_the_pictures_of_the_buffer_come_in_the_order_of_their_numbers_after_they_come_round(
        self, tmp_path: Path
    ) -> None:
        # frame_num 14 and 15 are older than 0 and 1: the list of the picture of 1 starts with the
        # picture of 0, not with the leading picture of 15
        coding = Coding(max_refs=4)
        pictures = [
            Pic("I", poc=16, frame_num=14),
            Pic("P", poc=12),  # leading: 15
            Pic("P", poc=20, mods=(((0, 1),), ())),  # 0: starts with the I picture
            Pic("P", poc=24),  # 1
        ]
        built = build(tmp_path, pictures, coding)
        assert make_first_picture_idr(built.path, ffmpeg=None).renumbered == 3
        assert numbers(built.path, coding) == [
            (NalType.IDR, 0, 0),
            (NalType.SLICE, 1, 4),
            (NalType.SLICE, 2, 8),
        ]

    def test_the_second_list_of_a_b_picture_is_swapped_only_when_it_is_the_first_list(
        self, tmp_path: Path
    ) -> None:
        pictures = [
            FIRST,  # 5
            Pic("B", poc=12),  # leading, and a reference picture: 6
            # 7: starts with the I picture, which it takes off the buffer
            Pic("P", poc=24, ops=((1, 1),), mods=(((0, 1),), ())),
            # 8: the buffer holds the leading picture and the P picture, one on each side of it;
            # list 0 is made to start with the P picture, and list 1 does (the leading picture,
            # which a swap would put in front, is not for the copy to use)
            Pic("B", poc=20, ref=False, mods=(((0, 0),), ())),
        ]
        built = build(tmp_path, pictures)
        assert make_first_picture_idr(built.path, ffmpeg=None).dropped == 1
        assert renumbered(built)[2].modifications == (((0, 0),), ())

    def test_the_pictures_that_go_are_not_looked_at_for_their_lists(self, tmp_path: Path) -> None:
        # a leading picture may use whatever it likes, a long-term list included
        leading = Pic("P", poc=12, mods=(((2, 0),), ()))
        pictures = [FIRST, leading, Pic("P", poc=20, mods=(((0, 1),), ()))]
        built = build(tmp_path, pictures)
        assert make_first_picture_idr(built.path, ffmpeg=None).dropped == 1
