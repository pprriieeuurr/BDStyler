"""What the first picture of a copied video cannot be made an IDR picture of: each stream that
``bdmv/idr_start.py`` refuses, the reason it gives, and that the clip is left as it was.

A refusal is right only if the copy could have gone wrong: what these streams have in common is
that the pictures the copy keeps would not be the pictures of the source (or that nothing says
they would).
"""

from __future__ import annotations

import dataclasses
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

import pytest

from bdstyler.bdmv import idr_start
from bdstyler.bdmv.h264 import NalType, nal_units
from bdstyler.bdmv.idr_start import IdrStartRefused, first_picture_problem, make_first_picture_idr

from .clip_support import PACKET, Packet, bdav_clip
from .conftest import VIDEO_PID, pps_nal
from .idr_support import CODING, FIRST, build, bulky, leftovers, open_gop, with_idr
from .stream_support import START, Coding, Pic, nals_of, slice_nal, stand_in


def refuses(
    tmp_path: Path,
    pictures: Sequence[Pic],
    reason: str,
    coding: Coding = CODING,
    **options: Any,
) -> IdrStartRefused:
    """Builds the clip and checks that making its first picture an IDR picture is refused for
    ``reason`` (a regular expression that the words of the reason match), that the clip is as it
    was and nothing else is left next to it, and that the quick look says the same.
    """
    built = build(tmp_path, pictures, coding, **options)
    with pytest.raises(IdrStartRefused, match=reason) as caught:
        make_first_picture_idr(built.path, ffmpeg=None)
    assert built.path.read_bytes() == built.before()
    assert leftovers(built.path) == []
    assert first_picture_problem(built.path) == caught.value.reason == str(caught.value)
    return caught.value


IDR_FIRST = Pic("I", poc=0, idr=True)


def longest_run_of_other_packets(clip: bytes) -> int:
    """The most packets of the other streams between two packets that start a PES packet of the
    video (before the first, after the last): what the reader holds while it waits for a picture.
    """
    longest = run = 0
    for base in range(0, len(clip), PACKET):
        if (clip[base + 5] & 0x1F) << 8 | clip[base + 6] != VIDEO_PID:
            run += 1
        elif clip[base + 5] & 0x40:
            longest, run = max(longest, run), 0
    return max(longest, run)


def operation(kind: int) -> tuple[int, ...]:
    """A ``memory_management_control_operation`` of ``kind`` with some arguments."""
    return {2: (2, 0), 3: (3, 0, 0), 4: (4, 1), 5: (5,), 6: (6, 0)}[kind]


class TestTheFirstPicture:
    @pytest.mark.parametrize(
        ("pictures", "reason"),
        [
            pytest.param(
                [Pic("I", poc=0, idr=True), Pic("P", poc=2)],
                "déjà une image IDR",
                id="already an IDR picture",
            ),
            pytest.param(
                [Pic("I", poc=16, ref=False, frame_num=5), Pic("P", poc=20)],
                "pas une image de référence",
                id="not a reference picture",
            ),
            pytest.param(
                [Pic("P", poc=16, frame_num=5), Pic("P", poc=20)],
                "pas entièrement codée en I",
                id="a P picture",
            ),
            pytest.param(
                [Pic("I", poc=16, frame_num=5, slices=2, kinds=("I", "P")), Pic("P", poc=20)],
                "pas entièrement codée en I",
                id="a slice that is not I",
            ),
            pytest.param(
                [Pic("I", poc=16, frame_num=5, slices=2, kinds=("I", "SP")), Pic("P", poc=20)],
                "commutation",
                id="an SP slice",
            ),
        ],
    )
    def test_it_must_be_a_reference_picture_of_I_slices(
        self, tmp_path: Path, pictures: list[Pic], reason: str
    ) -> None:
        refuses(tmp_path, pictures, reason)

    @pytest.mark.parametrize(
        "kinds",
        [(NalType.SPS,), (NalType.PPS,), (NalType.SPS, NalType.PPS)],
        ids=["no SPS", "no PPS", "neither"],
    )
    def test_it_needs_the_parameter_sets_in_front_of_it(
        self, tmp_path: Path, kinds: tuple[int, ...]
    ) -> None:
        reason = "pas précédée de ses jeux de paramètres"
        refuses(tmp_path, open_gop(), reason, edit=removing(*kinds))

    @pytest.mark.parametrize(
        "kinds",
        [(NalType.SPS,), (NalType.PPS,), (NalType.SPS, NalType.PPS)],
        ids=["no SPS", "no PPS", "neither"],
    )
    def test_the_refusal_for_want_of_parameter_sets_says_so(
        self, tmp_path: Path, kinds: tuple[int, ...]
    ) -> None:
        """A second copy of the video with the sets written ahead of its key pictures gives them:
        the caller that makes it must be able to tell this refusal from the others.
        """
        built = build(tmp_path, open_gop(), CODING, edit=removing(*kinds))
        refusal = idr_start.first_picture_refusal(built.path)
        assert refusal is not None and refusal.parameters
        assert refusal.reason == first_picture_problem(built.path)
        with pytest.raises(IdrStartRefused) as caught:
            make_first_picture_idr(built.path, ffmpeg=None)
        assert caught.value.parameters and caught.value.reason == refusal.reason

    def test_no_other_refusal_says_that_parameter_sets_would_help(self, tmp_path: Path) -> None:
        sets = (CODING.sps(), CODING.pps(pps_id=1))
        assert not refuses(
            tmp_path, open_gop(), "jeu de paramètres d'image introuvable", sets=sets
        ).parameters
        (tmp_path / "idr").mkdir()
        already = [Pic("I", poc=0, idr=True), Pic("P", poc=2)]
        assert not refuses(tmp_path / "idr", already, "déjà une image IDR").parameters

    def test_the_refusal_of_a_picture_that_is_an_idr_picture_already_says_so(
        self, tmp_path: Path
    ) -> None:
        """A caller that tells why a first picture cannot become an IDR picture must not say it of
        a picture that is one: the refusal is told apart from the others, by the quick look too.
        """
        built = build(tmp_path, [Pic("I", poc=0, idr=True), Pic("P", poc=2)], CODING)
        refusal = idr_start.first_picture_refusal(built.path)
        assert refusal is not None and refusal.already_idr and not refusal.parameters
        with pytest.raises(IdrStartRefused) as caught:
            make_first_picture_idr(built.path, ffmpeg=None)
        assert caught.value.already_idr
        (tmp_path / "other").mkdir()
        other = refuses(tmp_path / "other", [Pic("P", poc=16, frame_num=5)], "pas entièrement")
        assert not other.already_idr

    def test_the_quick_look_gives_no_refusal_where_nothing_is_in_the_way(
        self, tmp_path: Path
    ) -> None:
        built = build(tmp_path, open_gop(), CODING)
        assert idr_start.first_picture_refusal(built.path) is None

    def test_the_pps_must_be_the_one_its_slices_say(self, tmp_path: Path) -> None:
        sets = (CODING.sps(), CODING.pps(pps_id=1))
        refuses(tmp_path, open_gop(), "jeu de paramètres d'image introuvable", sets=sets)

    @pytest.mark.parametrize("where", [0, 1])
    def test_the_slices_of_every_picture_must_say_that_pps(
        self, tmp_path: Path, where: int
    ) -> None:
        pictures = [FIRST, Pic("P", poc=20)]
        other = slice_nal(pictures[where], CODING, frame_num=5 + where, first_mb=8, pps_id=1)
        pictures[where] = dataclasses.replace(pictures[where], after=(other,))
        refuses(tmp_path, pictures, "jeu de paramètres d'image introuvable")

    def test_the_sps_must_be_the_one_the_pps_says(self, tmp_path: Path) -> None:
        sets = (CODING.sps(), CODING.pps(sps_id=1))
        refuses(tmp_path, open_gop(), "jeu de paramètres de séquence introuvable", sets=sets)

    @pytest.mark.parametrize(
        ("sets", "reason"),
        [
            pytest.param((b"\x67\x64", CODING.pps()), "flux H.264 illisible", id="a cut SPS"),
            pytest.param((CODING.sps(), b"\x68"), "flux H.264 illisible", id="a cut PPS"),
        ],
    )
    def test_parameter_sets_that_cannot_be_read(
        self, tmp_path: Path, sets: tuple[bytes, bytes], reason: str
    ) -> None:
        refuses(tmp_path, open_gop(), reason, sets=sets)


class TestTheStreamsThatTheCopyCannotRenumber:
    @pytest.mark.parametrize(
        ("coding", "reason"),
        [
            pytest.param(Coding(poc_type=1), "ordre d'affichage de type 1", id="order type 1"),
            pytest.param(Coding(poc_type=2), "ordre d'affichage de type 2", id="order type 2"),
            pytest.param(Coding(frame_mbs_only=False), "entrelacée", id="interlaced"),
            pytest.param(Coding(gaps_allowed=True), "admet des trous", id="gaps in frame_num"),
            pytest.param(Coding(separate_planes=True), "plans de couleur", id="colour planes"),
        ],
    )
    def test_the_sequence_parameter_set(self, tmp_path: Path, coding: Coding, reason: str) -> None:
        refuses(tmp_path, [FIRST, Pic("P", poc=20)], reason, coding)

    @pytest.mark.parametrize(
        "coding",
        [
            pytest.param(Coding(poc_type=1), id="order type 1"),
            pytest.param(Coding(frame_mbs_only=False), id="interlaced"),
            pytest.param(Coding(gaps_allowed=True), id="gaps in frame_num"),
            pytest.param(Coding(separate_planes=True), id="colour planes"),
        ],
    )
    def test_a_first_picture_that_is_an_idr_picture_is_refused_for_that_whatever_the_sets_say(
        self, tmp_path: Path, coding: Coding
    ) -> None:
        """The module has nothing to do for a clip that starts on an IDR picture, and that is all
        a caller needs to be told: not that the video is interlaced (it need not be refused for a
        picture that stays as it is).
        """
        refusal = refuses(tmp_path, [IDR_FIRST, Pic("P", poc=2)], "déjà une image IDR", coding)
        assert refusal.already_idr and not refusal.parameters
        (tmp_path / "again").mkdir()
        built = build(tmp_path / "again", [IDR_FIRST, Pic("P", poc=2)], coding)
        quick = idr_start.first_picture_refusal(built.path)
        assert quick is not None and quick.already_idr

    def test_a_first_picture_that_is_not_an_idr_picture_keeps_the_refusal_of_the_sets(
        self, tmp_path: Path
    ) -> None:
        refusal = refuses(
            tmp_path, [FIRST, Pic("P", poc=20)], "entrelacée", Coding(frame_mbs_only=False)
        )
        assert not refusal.already_idr

    def test_slice_groups(self, tmp_path: Path) -> None:
        sets = (CODING.sps(), pps_nal(slice_groups=2, group_map=lambda bits: bits.ue(1)))
        refuses(tmp_path, [FIRST, Pic("P", poc=20)], "groupes de tranches", sets=sets)

    def test_switching_slices(self, tmp_path: Path) -> None:
        pictures = [FIRST, Pic("P", poc=20, slices=2, kinds=("P", "SI"))]
        refuses(tmp_path, pictures, "commutation")

    def test_redundant_pictures(self, tmp_path: Path) -> None:
        coding = Coding(redundant_pic_cnt=True)
        refuses(tmp_path, [FIRST, Pic("P", poc=20, redundant=1)], "images redondantes", coding)

    def test_an_order_of_display_of_the_bottom_field(self, tmp_path: Path) -> None:
        coding = Coding(bottom_field_pic_order=True)
        refuses(
            tmp_path, [FIRST, Pic("P", poc=20, delta_bottom=2)], "propre à la trame du bas", coding
        )

    def test_fields_that_are_there_but_say_nothing_are_taken(self, tmp_path: Path) -> None:
        coding = Coding(bottom_field_pic_order=True, redundant_pic_cnt=True)
        built = build(tmp_path, open_gop(), coding)
        assert make_first_picture_idr(built.path, ffmpeg=None).renumbered == 8
        for seen in built.new():
            assert (seen.headers[0].redundant_pic_cnt, seen.headers[0].delta_poc_bottom) == (0, 0)

    def test_slices_of_two_pictures_in_one_unit(self, tmp_path: Path) -> None:
        foreign = slice_nal(Pic("P", poc=30), CODING, frame_num=11, first_mb=8, index=1)
        refuses(tmp_path, [FIRST, Pic("P", poc=20, after=(foreign,))], "ne vont pas ensemble")

    @pytest.mark.parametrize(
        ("first", "other", "frame_num"),
        [
            pytest.param(FIRST, FIRST, 6, id="frame_num"),
            pytest.param(FIRST, dataclasses.replace(FIRST, poc=18), 5, id="order of display"),
            pytest.param(FIRST, dataclasses.replace(FIRST, ref=False), 5, id="not a reference"),
            pytest.param(FIRST, dataclasses.replace(FIRST, ops=()), 5, id="adaptive marking"),
            pytest.param(
                dataclasses.replace(FIRST, ops=((1, 0),)),
                dataclasses.replace(FIRST, ops=((1, 1),)),
                5,
                id="other operations",
            ),
        ],
    )
    def test_slices_that_do_not_go_together(
        self, tmp_path: Path, first: Pic, other: Pic, frame_num: int
    ) -> None:
        # (the second picture is there for the stream to be one: it is the first that is refused)
        foreign = slice_nal(other, CODING, frame_num=frame_num, first_mb=8, index=1)
        pictures = [dataclasses.replace(first, after=(foreign,)), Pic("P", poc=20)]
        refuses(tmp_path, pictures, "ne vont pas ensemble")

    def test_slices_of_an_idr_picture_that_do_not_go_together_are_left_to_the_player(
        self, tmp_path: Path
    ) -> None:
        # a first picture that is an IDR picture needs nothing of the module, which says so and
        # reads no further (what a decoder makes of the slices is its own business)
        other = dataclasses.replace(IDR_FIRST, idr_pic_id=1)
        foreign = slice_nal(other, CODING, frame_num=0, first_mb=8, index=1)
        pictures = [dataclasses.replace(IDR_FIRST, after=(foreign,)), Pic("P", poc=20)]
        assert refuses(tmp_path, pictures, "déjà une image IDR").already_idr

    def test_a_delimiter_in_the_middle_of_a_unit(self, tmp_path: Path) -> None:
        delimiter = bytes([NalType.AUD, 0xF0])
        refuses(tmp_path, [FIRST, Pic("P", poc=20, after=(delimiter,))], "plusieurs images")

    @pytest.mark.parametrize("kind", [2, 3, 4, 14, 15, 19, 20, 21])
    @pytest.mark.parametrize("where", [0, 1])
    def test_units_of_other_kinds(self, tmp_path: Path, kind: int, where: int) -> None:
        pictures = [FIRST, Pic("P", poc=20)]
        pictures[where] = dataclasses.replace(
            pictures[where], after=(bytes([3 << 5 | kind, 0x80]),)
        )
        refuses(tmp_path, pictures, f"unité NAL de type {kind} non gérée")

    @pytest.mark.parametrize(
        "extra",
        [
            pytest.param(Coding(max_refs=2).sps(), id="another SPS"),
            pytest.param(CODING.sps(sps_id=1), id="an SPS with another number"),
            pytest.param(Coding(cabac=False).pps(), id="another PPS"),
            pytest.param(CODING.pps(pps_id=1), id="a PPS with another number"),
        ],
    )
    @pytest.mark.parametrize("where", [0, 1])
    def test_several_sets_of_parameters(self, tmp_path: Path, extra: bytes, where: int) -> None:
        pictures = [FIRST, Pic("P", poc=20)]
        pictures[where] = dataclasses.replace(pictures[where], after=(extra,))
        refuses(tmp_path, pictures, "jeux de paramètres qui changent en cours de route")


class TestTheNumbersThatDoNotAddUp:
    def test_a_gap_in_frame_num(self, tmp_path: Path) -> None:
        pictures = [FIRST, Pic("P", poc=20, frame_num=8)]
        refuses(tmp_path, pictures, "image 2 : trou dans la numérotation des images")

    def test_more_leading_pictures_than_a_buffer_holds(self, tmp_path: Path) -> None:
        pictures = [FIRST, *[Pic("B", poc=15 - n, ref=False) for n in range(17)]]
        refuses(tmp_path, pictures, "plus de 16 images avant la première")

    @pytest.mark.parametrize(
        ("coding", "idr_pic_id"),
        [
            pytest.param(CODING, 0, id="CABAC: 0"),
            # the data moves with the header, by a whole number of bytes: that takes an identifier
            # of 7 bits at least, 7 the first (the new picture marks its reference pictures with
            # one bit more than the sliding window)
            pytest.param(Coding(cabac=False), 7, id="CAVLC: 7"),
        ],
    )
    def test_two_idr_pictures_in_a_row_with_the_same_identifier(
        self, tmp_path: Path, coding: Coding, idr_pic_id: int
    ) -> None:
        pictures = [
            FIRST,
            Pic("B", poc=12, ref=False),
            Pic("I", poc=0, idr=True, idr_pic_id=idr_pic_id),
        ]
        refuses(tmp_path, pictures, "même identifiant", coding)

    def test_more_reference_pictures_than_the_buffer_holds(self, tmp_path: Path) -> None:
        pictures = [FIRST, Pic("P", poc=20, ops=()), Pic("P", poc=24, ops=())]
        refuses(tmp_path, pictures, "image 3 : trop d'images de référence", Coding(max_refs=2))

    def test_an_order_of_display_that_the_new_numbers_do_not_give(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # a stream cannot make the numbers of the copy disagree with the order of the source:
        # this is what a bug in how they are worked out would look like (the second call, for
        # each picture, works out those of the copy)
        real, calls = idr_start._msb, []

        def wrong(lsb: int, previous: tuple[int, int], max_lsb: int) -> int:
            calls.append(lsb)
            return real(lsb, previous, max_lsb) + (max_lsb if len(calls) % 2 == 0 else 0)

        monkeypatch.setattr(idr_start, "_msb", wrong)
        pictures = [FIRST, Pic("P", poc=20), Pic("P", poc=24)]
        refuses(tmp_path, pictures, "image 2 : ordre d'affichage qui ne se déduit pas")


class TestTheHeadersOfCavlcSlices:
    """The data of a CAVLC slice goes on from the bit where its header ends. The samples of the
    I_PCM macroblocks that it may hold follow bits that pad them to a byte of the RBSP, and the
    data does not say where they are: a header that changes by a number of bits that is not a
    multiple of 8 spoils them, and is refused (``tests/bdmv/test_idr_start.py`` has the data that
    survives the ones that change by whole bytes).
    """

    REASON = "données CAVLC à décaler d'un nombre de bits qui n'est pas un multiple de 8"

    @pytest.mark.parametrize("cabac", [False, True], ids=["CAVLC", "CABAC"])
    @pytest.mark.parametrize(
        "operations",
        [((1, 0),), ((1, 3), (1, 5)), ()],
        ids=["one operation", "two operations", "no operation"],
    )
    def test_a_first_picture_whose_marking_is_by_operations(
        self, tmp_path: Path, cabac: bool, operations: tuple[tuple[int, ...], ...]
    ) -> None:
        # an even number of bits (the flag, each operation and its argument, the end), that become
        # two, plus the code of an identifier, which is odd: the header never grows by a byte
        pictures = [dataclasses.replace(FIRST, ops=operations), Pic("P", poc=20)]
        coding = Coding(cabac=cabac)
        if cabac:
            built = build(tmp_path, pictures, coding)
            assert make_first_picture_idr(built.path, ffmpeg=None).renumbered == 2
        else:
            refuses(tmp_path, pictures, f"image 1 : {self.REASON}", coding)

    @pytest.mark.parametrize("cabac", [False, True], ids=["CAVLC", "CABAC"])
    def test_a_later_picture_whose_lists_are_named_with_shorter_codes(
        self, tmp_path: Path, cabac: bool
    ) -> None:
        pictures = [
            FIRST,  # frame_num 5
            Pic("P", poc=12),  # a leading picture, 6
            # 7: names the first picture, two back (abs_diff_pic_num_minus1 = 1, code 010); the
            # copy numbers it 1 and the first picture 0: abs_diff_pic_num_minus1 = 0, code 1
            Pic("P", poc=24, mods=(((0, 1),), ())),
        ]
        coding = Coding(cabac=cabac)
        if cabac:
            built = build(tmp_path, pictures, coding)
            assert make_first_picture_idr(built.path, ffmpeg=None).renumbered == 2
        else:
            refuses(tmp_path, pictures, f"image 3 : {self.REASON}", coding)


class TestTheLeadingPicturesThatAreNotJustDropped:
    def test_a_leading_picture_whose_marking_takes_off_a_picture_that_stays(
        self, tmp_path: Path
    ) -> None:
        pictures = [FIRST, Pic("P", poc=12, ops=((1, 0),)), Pic("P", poc=20)]
        refuses(tmp_path, pictures, "image 2 : une image retirée libère une image qui reste")

    def test_a_leading_picture_whose_sliding_window_takes_off_one_that_stays(
        self, tmp_path: Path
    ) -> None:
        pictures = [FIRST, Pic("P", poc=12), Pic("P", poc=20)]
        refuses(tmp_path, pictures, "image 2 : une image retirée libère", Coding(max_refs=1))

    def test_a_list_that_names_a_picture_that_is_left_out(self, tmp_path: Path) -> None:
        pictures = [FIRST, Pic("P", poc=12), Pic("P", poc=20, mods=(((0, 0),), ()))]
        refuses(tmp_path, pictures, "image 3 : le réordonnancement des listes nomme une image")

    def test_a_list_that_names_a_picture_that_the_cut_took_away(self, tmp_path: Path) -> None:
        pictures = [FIRST, Pic("P", poc=20, mods=(((0, 3),), ()))]
        refuses(tmp_path, pictures, "image 2 : le réordonnancement des listes nomme une image")

    def test_a_list_that_starts_with_a_picture_that_is_left_out(self, tmp_path: Path) -> None:
        pictures = [FIRST, Pic("P", poc=12), Pic("P", poc=20)]
        refuses(tmp_path, pictures, "image 3 : une image s'appuie sur une image retirée")

    def test_a_list_that_holds_a_picture_that_is_left_out_further_on(self, tmp_path: Path) -> None:
        mods = (((0, 1),), ())  # the I picture first, the leading picture behind it
        pictures = [FIRST, Pic("P", poc=12), Pic("P", poc=20, active=(2, 1), mods=mods)]
        refuses(tmp_path, pictures, "image 3 : une image s'appuie sur une image retirée")

    def test_the_second_list_of_a_b_picture_starts_with_it(self, tmp_path: Path) -> None:
        # list 0 and list 1 would be the same: the second one has its first two entries swapped
        # (8.2.4.2.4), so that it starts with the picture that is left out
        pictures = [FIRST, Pic("P", poc=12), Pic("B", poc=20, ref=False)]
        refuses(tmp_path, pictures, "image 3 : une image s'appuie sur une image retirée")

    @pytest.mark.parametrize(
        ("mods", "refused"),
        [
            pytest.param((((0, 0), (0, 0)), ()), True, id="the second list is left as it is"),
            pytest.param((((0, 0), (0, 0)), ((0, 0), (0, 0))), False, id="both lists are named"),
        ],
    )
    def test_the_second_list_of_a_b_picture_is_swapped_in_the_copy_and_not_in_the_source(
        self, tmp_path: Path, mods: tuple[tuple[tuple[int, int], ...], ...], refused: bool
    ) -> None:
        # the leading picture (6) is shown before the last one: with it the lists 0 and 1 of that
        # one differ ([6, 8, 7] and [8, 7, 6]), and operations make the first [8, 7]. Without it
        # the two would be alike ([8, 7]), and a decoder makes the second from the first with its
        # first two entries swapped (8.2.4.2.4): [7, 8], unless operations name 8 and 7 for it too
        pictures = [
            FIRST,  # 5
            Pic("I", poc=8),  # leading, and a reference picture: 6
            Pic("P", poc=32, active=(1, 1), mods=(((0, 1),), ())),  # 7: starts with the I picture
            Pic("B", poc=28, active=(1, 1)),  # 8: a reference picture, which takes the I one off
            Pic("B", poc=24, ref=False, active=(2, 2), mods=mods),  # 9
        ]
        if refused:
            reason = "image 5 : les listes de références changeraient sans les images retirées"
            refuses(tmp_path, pictures, reason)
        else:
            built = build(tmp_path, pictures)
            assert make_first_picture_idr(built.path, ffmpeg=None).dropped == 1

    def test_a_list_that_names_the_picture_it_starts_with_still_holds_the_one_behind_it(
        self, tmp_path: Path
    ) -> None:
        pictures = [
            FIRST,  # 5
            Pic("P", poc=12),  # leading: 6
            # 7: starts with the I picture, which it takes off the buffer
            Pic("P", poc=20, ops=((1, 1),), mods=(((0, 1),), ())),
            # 8: list 0 is [7, 6]: naming 7 again changes nothing, and 6 is behind it
            Pic("P", poc=24, active=(2, 1), mods=(((0, 0),), ())),
        ]
        refuses(tmp_path, pictures, "image 4 : une image s'appuie sur une image retirée")

    @pytest.mark.parametrize(
        ("active", "refused"), [((1, 1), False), ((1, 2), True)], ids=["one entry", "two entries"]
    )
    def test_each_list_is_looked_at_as_far_as_it_is_long(
        self, tmp_path: Path, active: tuple[int, int], refused: bool
    ) -> None:
        pictures = [
            FIRST,  # 5
            Pic("B", poc=12),  # leading, and a reference picture: 6
            # 7: starts with the I picture, which it takes off the buffer
            Pic("P", poc=24, ops=((1, 1),), mods=(((0, 1),), ())),
            # 8: list 0 is [6, 7], made to start with 7; list 1 is [7, 6]: it holds 6 if it has
            # two entries, whatever the length of list 0
            Pic("B", poc=20, ref=False, active=active, mods=(((0, 0),), ())),
        ]
        if refused:
            refuses(tmp_path, pictures, "image 4 : une image s'appuie sur une image retirée")
        else:
            built = build(tmp_path, pictures)
            assert make_first_picture_idr(built.path, ffmpeg=None).dropped == 1

    @pytest.mark.parametrize("kind", [2, 3, 4, 5, 6])
    def test_an_operation_that_is_not_the_unmarking_of_a_short_term_picture(
        self, tmp_path: Path, kind: int
    ) -> None:
        reason = f"image 2 : opération n° {kind} de gestion de la mémoire non gérée"
        refuses(tmp_path, [FIRST, Pic("P", poc=20, ops=(operation(kind),))], reason)

    @pytest.mark.parametrize(
        "operations",
        [pytest.param((operation(kind),), id=f"operation {kind}") for kind in (2, 3, 4, 5, 6)]
        + [pytest.param(((4, 1), (6, 0)), id="a long-term index, then this picture is one")],
    )
    def test_the_same_in_the_first_picture(
        self, tmp_path: Path, operations: tuple[tuple[int, ...], ...]
    ) -> None:
        # what the IDR picture does is to take every picture off and be a short-term picture: an
        # operation that does more (a long-term picture, all pictures taken off) is not carried over
        first = dataclasses.replace(FIRST, ops=operations)
        reason = f"image 1 : opération n° {operations[0][0]} de gestion de la mémoire non gérée"
        refuses(tmp_path, [first, Pic("P", poc=20)], reason)

    @pytest.mark.parametrize("kind", [2, 3, 4, 5, 6])
    def test_the_same_in_a_picture_that_is_left_out(self, tmp_path: Path, kind: int) -> None:
        pictures = [FIRST, Pic("P", poc=12, ops=(operation(kind),)), Pic("P", poc=20)]
        refuses(tmp_path, pictures, f"image 2 : opération n° {kind} de gestion")

    def test_a_list_that_names_a_long_term_picture(self, tmp_path: Path) -> None:
        pictures = [FIRST, Pic("P", poc=20, mods=(((2, 0),), ()))]
        refuses(tmp_path, pictures, "image 2 : réordonnancement des listes par image à long terme")


def removing(*kinds: int) -> Callable[[list[bytes]], None]:
    """An ``edit`` for :func:`build` that takes the NAL units of these types off the first
    picture.
    """

    def edit(units: list[bytes]) -> None:
        units[0] = b"".join(START + n for n in nals_of(units[0]) if n[0] & 0x1F not in kinds)

    return edit


def packet_where(data: bytearray, wanted: Callable[[Packet], bool] = lambda _: True) -> int:
    """Where the first packet of the video that is ``wanted`` starts in ``data``."""
    for at in range(0, len(data), PACKET):
        packet = Packet(bytes(data[at : at + PACKET]))
        if packet.pid == VIDEO_PID and wanted(packet):
            return at
    raise AssertionError("no such packet")


def scrambled(data: bytearray) -> None:
    data[packet_where(data) + 7] |= 0x80


def adaptation_only(data: bytearray) -> None:
    at = packet_where(data, lambda p: not p.start)
    data[at + 7] = data[at + 7] & 0xCF | 0x20


def no_time_of_display(data: bytearray) -> None:
    at = packet_where(data)
    data[at + 9 + data[at + 8] + 7] &= 0x3F  # PTS_DTS_flags of the PES header: no PTS, no DTS


def with_opcr(data: bytearray) -> None:
    data[packet_where(data) + 9] |= 0x08


def flags_in_a_continuation(data: bytearray) -> None:
    data[packet_where(data, lambda p: not p.start and bool(p.adaptation)) + 9] = 0x40


def lost_sync(data: bytearray) -> None:
    data[2 * PACKET + 4] = 0x00


def no_start_code(data: bytearray) -> None:
    at = packet_where(data)
    data[at + 9 + data[at + 8]] = 0x55


def starts_in_the_middle(data: bytearray) -> None:
    data[packet_where(data) + 5] &= ~0x40


def a_byte_too_many(data: bytearray) -> None:
    data.append(0)


def starts_with_a_continuation(data: bytearray) -> None:
    at = packet_where(data)  # the first packet of the video goes: the next one goes on from it
    del data[at : at + PACKET]


def a_field_too_long(data: bytearray) -> None:
    data[packet_where(data, lambda p: not p.start and bool(p.adaptation)) + 8] = 200


def a_pcr_that_does_not_fit(data: bytearray) -> None:
    # an adaptation field of 3 bytes that says it holds a PCR (which takes 6), the payload behind
    at = packet_where(data)
    payload = bytes(data[at + 9 + data[at + 8] : at + PACKET])
    data[at + 8 : at + 12] = bytes([3, 0x10, 0xFF, 0xFF])
    data[at + 12 : at + PACKET] = (payload + bytes(4))[: PACKET - 12]


class TestTheTransportStream:
    @pytest.mark.parametrize(
        "patch",
        [
            scrambled,
            adaptation_only,
            no_time_of_display,
            with_opcr,
            flags_in_a_continuation,
            lost_sync,
            no_start_code,
            starts_in_the_middle,
            a_byte_too_many,
            starts_with_a_continuation,
            a_field_too_long,
            a_pcr_that_does_not_fit,
        ],
        ids=lambda patch: patch.__name__,
    )
    def test_what_the_rewriting_does_not_carry_over(
        self, tmp_path: Path, patch: Callable[[bytearray], None]
    ) -> None:
        pictures = [dataclasses.replace(p, data=stand_in(n, 400)) for n, p in enumerate(open_gop())]
        refuses(tmp_path, pictures, "flux de transport inhabituel", patch=patch)

    def test_a_clip_that_ends_in_the_middle_of_a_packet_is_refused_whatever_is_read(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # reads of four packets and an IDR picture in the first of them: the copy goes on from that
        # picture without parsing, and never reads the chunk that has the stray byte in it
        monkeypatch.setattr(idr_start, "_CHUNK_PACKETS", 4)
        built = build(tmp_path, bulky(with_idr()), patch=a_byte_too_many)
        with pytest.raises(IdrStartRefused, match="flux de transport inhabituel"):
            make_first_picture_idr(built.path, ffmpeg=None)
        assert built.path.read_bytes() == built.before()
        assert leftovers(built.path) == []

    @pytest.mark.parametrize(("room", "refused"), [(0, False), (-1, True)], ids=["fits", "too big"])
    def test_a_picture_is_held_in_memory_only_up_to_a_bound(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, room: int, refused: bool
    ) -> None:
        # a PES packet that never ends would be read whole: the clip is not made as a clip is
        built = build(tmp_path, bulky(with_idr()))
        monkeypatch.setattr(
            idr_start, "_MAX_PICTURE", max(len(unit.pes) for unit in built.old_units()) + room
        )
        if not refused:
            assert make_first_picture_idr(built.path, ffmpeg=None).dropped == 2
            return
        with pytest.raises(IdrStartRefused, match="flux de transport inhabituel") as caught:
            make_first_picture_idr(built.path, ffmpeg=None)
        assert built.path.read_bytes() == built.before()
        assert leftovers(built.path) == []
        assert first_picture_problem(built.path) == caught.value.reason

    @pytest.mark.parametrize(
        ("room", "refused"), [(0, False), (-1, True)], ids=["fits", "too many"]
    )
    def test_a_clip_with_no_picture_is_held_in_memory_only_up_to_a_bound(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, room: int, refused: bool
    ) -> None:
        # the packets of the other streams would be read to the end of the clip
        path = bdav_clip(tmp_path / "sound.m2ts", [], audio_first=40)
        before = path.read_bytes()
        monkeypatch.setattr(idr_start, "_MAX_PICTURE", len(before) + room)
        reason = "flux de transport inhabituel" if refused else "aucune image vidéo"
        with pytest.raises(IdrStartRefused, match=reason) as caught:
            make_first_picture_idr(path, ffmpeg=None)
        assert path.read_bytes() == before
        assert leftovers(path) == []
        assert first_picture_problem(path) == caught.value.reason

    @pytest.mark.parametrize(
        "sound",
        [{"audio_first": 40}, {"audio_every": 1}, {"audio_last": 40}],
        ids=["before the first picture", "between the pictures", "after the last picture"],
    )
    @pytest.mark.parametrize(
        ("room", "refused"), [(0, False), (-1, True)], ids=["fits", "too many"]
    )
    def test_the_sound_that_waits_for_a_picture_is_held_in_memory_only_up_to_a_bound(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        sound: dict[str, int],
        room: int,
        refused: bool,
    ) -> None:
        # no picture after the first one is an IDR picture: the clip is read to its end
        built = build(tmp_path, bulky(open_gop()), **sound)
        run = longest_run_of_other_packets(built.before())
        monkeypatch.setattr(idr_start, "_MAX_PICTURE", run * PACKET + room)
        if not refused:
            assert make_first_picture_idr(built.path, ffmpeg=None).dropped == 2
            return
        with pytest.raises(IdrStartRefused, match="flux de transport inhabituel") as caught:
            make_first_picture_idr(built.path, ffmpeg=None)
        assert built.path.read_bytes() == built.before()
        assert leftovers(built.path) == []
        assert first_picture_problem(built.path) == caught.value.reason

    @pytest.mark.parametrize(
        ("room", "refused"), [(0, False), (-1, True)], ids=["fits", "too many"]
    )
    def test_a_picture_has_only_so_many_nal_units(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, room: int, refused: bool
    ) -> None:
        # a payload of start codes would be held as that many records
        built = build(tmp_path, bulky(with_idr()))
        most = max(
            sum(1 for _ in nal_units(unit.pes[9 + unit.pes[8] :])) for unit in built.old_units()
        )
        monkeypatch.setattr(idr_start, "_MAX_NAL_UNITS", most + room)
        if not refused:
            assert make_first_picture_idr(built.path, ffmpeg=None).dropped == 2
            return
        with pytest.raises(IdrStartRefused, match="flux de transport inhabituel") as caught:
            make_first_picture_idr(built.path, ffmpeg=None)
        assert built.path.read_bytes() == built.before()
        assert leftovers(built.path) == []
        assert first_picture_problem(built.path) == caught.value.reason

    def test_a_clip_that_is_empty(self, tmp_path: Path) -> None:
        built = build(tmp_path, open_gop(), patch=bytearray.clear)
        with pytest.raises(IdrStartRefused, match="flux de transport inhabituel"):
            make_first_picture_idr(built.path, ffmpeg=None)
        assert leftovers(built.path) == []
        assert first_picture_problem(built.path) == "aucune image vidéo"

    def test_a_first_picture_that_is_not_h264(self, tmp_path: Path) -> None:
        def junk(units: list[bytes]) -> None:
            units[0] = bytes([0x55]) * 300

        refuses(tmp_path, open_gop(), "flux de transport inhabituel", edit=junk)

    def test_a_unit_without_a_slice(self, tmp_path: Path) -> None:
        pictures = [FIRST, Pic("P", poc=20, slices=0)]
        refuses(tmp_path, pictures, "flux de transport inhabituel")

    def test_a_clip_without_video(self, tmp_path: Path) -> None:
        path = bdav_clip(tmp_path / "sound.m2ts", [], audio_first=5)
        before = path.read_bytes()
        with pytest.raises(IdrStartRefused, match="aucune image vidéo"):
            make_first_picture_idr(path, ffmpeg=None)
        assert path.read_bytes() == before
        assert first_picture_problem(path) == "aucune image vidéo"

    @pytest.mark.parametrize("where", [0, 3])
    def test_a_picture_that_is_cut_short(self, tmp_path: Path, where: int) -> None:
        def cut(units: list[bytes]) -> None:
            start = units[where].rindex(START)  # the last NAL unit: the slice
            units[where] = units[where][: start + 5 + 2]

        refuses(tmp_path, open_gop(), "flux H.264 illisible", edit=cut)


class TestWhatComesOutOfADamagedClip:
    """``IdrStartRefused`` is the one error that a caller has to name (the docstring of the
    module): a bit of the first bytes of a picture, where the headers are, that is not what it was
    gives a clip or a refusal, and a refusal leaves the clip as it was and nothing next to it.
    """

    SHAPES = {
        "CABAC": (bulky(with_idr(), 220), CODING),
        "CAVLC": (bulky(with_idr(), 220), Coding(cabac=False)),
        "weights and marking": (
            [
                FIRST,
                Pic("P", poc=22),
                Pic("B", poc=20, ref=False),
                Pic("P", poc=28, active=(2, 1), ops=((1, 0),)),
                Pic("B", poc=26, ref=False, active=(2, 1)),
            ],
            Coding(weighted_pred=True, weighted_bipred_idc=1),
        ),
    }

    @pytest.mark.parametrize("shape", SHAPES)
    def test_a_bit_that_is_not_what_it_was_gives_a_clip_or_a_refusal(
        self, tmp_path: Path, shape: str
    ) -> None:
        pictures, coding = self.SHAPES[shape]
        built = build(tmp_path, pictures, coding)
        good = built.before()
        starts = [
            base
            for base in range(0, len(good), PACKET)
            if good[base + 5] & 0x40 and (good[base + 5] & 0x1F) << 8 | good[base + 6] == VIDEO_PID
        ]
        refused = converted = 0
        for number, base in enumerate(starts):
            for offset in range(8, 8 + 56, 4):
                data = bytearray(good)
                data[base + offset] ^= 1 << (offset + number) % 8
                built.path.write_bytes(data)
                try:
                    make_first_picture_idr(built.path, ffmpeg=None)
                except IdrStartRefused as error:
                    refused += 1
                    assert built.path.read_bytes() == data
                    assert first_picture_problem(built.path) == error.reason == str(error)
                else:
                    converted += 1
                assert leftovers(built.path) == []
        assert refused and converted  # some of the bits matter, and some do not
