"""The video of a clip judged for a copy onto the disc, and its chapters moved onto its key
pictures — on clips written picture by picture (``avc``, tests/bdmv/conftest.py). The formats of
the table of the copy have their own file, ``test_video_copy_formats.py``.
"""

from __future__ import annotations

import random
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from bdstyler.bdmv import video_copy
from bdstyler.bdmv.video_copy import (
    ChapterAlignment,
    VideoCopyError,
    VideoScan,
    align_chapters,
    copy_problems,
    repeat_problem,
    scan_after_idr_start,
    scan_video,
)
from bdstyler.models import FPS_23_976, FPS_25
from bdstyler.tasks import OperationCancelled, TaskContext

from .copy_support import GOP, START, pts, scan_of, write_clip


class TestScan:
    def test_a_bluray_stream_is_read_whole(self, avc: SimpleNamespace, tmp_path: Path) -> None:
        scan = scan_of(avc, tmp_path)
        assert scan.pictures == 72
        assert scan.sps is not None and (scan.sps.width, scan.sps.height) == (1920, 1080)
        assert (scan.sps_error, scan.sps_changes) == (None, 0)
        assert (scan.first_pts, scan.last_pts) == (pts(0), pts(71))
        assert scan.starts_with_idr
        assert scan.idr_entries == (pts(0), pts(24), pts(48))
        assert (scan.longest_gop, scan.last_gop) == (pts(24) - pts(0), pts(71) - pts(48))
        assert scan.slices == ((4, 72),)
        assert scan.longest_b_run == 2
        assert (scan.entries_not_intra, scan.missing_delimiters, scan.odd_packets) == (0, 0, 0)
        assert (scan.other_layers, scan.unreadable) == (0, 0)

    def test_it_has_no_problem(self, avc: SimpleNamespace, tmp_path: Path) -> None:
        assert copy_problems(scan_of(avc, tmp_path), FPS_23_976) == []

    def test_the_first_picture_of_an_open_gop_is_a_place_for_a_chapter_if_a_decoder_can_start_there(
        self, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        scan = scan_of(avc, tmp_path, GOP + "O" + GOP[1:] + GOP)
        assert scan.idr_entries == (pts(0), pts(48))  # what it always was
        assert scan.chapter_entries == (pts(0), pts(24), pts(48))
        assert (scan.entries_without_recovery, scan.entries_without_parameters) == (0, 0)
        assert scan.longest_gop == pts(24) - pts(0)  # it is a key picture of the clip, as ever
        assert copy_problems(scan, FPS_23_976) == []

    @pytest.mark.parametrize(
        ("letter", "without_recovery", "without_parameters"),
        [
            ("R", 0, 1),  # x264 into a Matroska or an MP4 file: the sets are in the header
            ("H", 1, 0),  # the sets, no message that says a decoder can start
            ("I", 1, 0),  # nothing but a random access flag
            ("S", 0, 1),  # an SPS without a PPS: a decoder cannot start there
            ("T", 0, 1),  # a PPS without an SPS
        ],
    )
    def test_an_i_picture_that_a_decoder_cannot_start_at_is_no_place_for_a_chapter(
        self,
        avc: SimpleNamespace,
        tmp_path: Path,
        letter: str,
        without_recovery: int,
        without_parameters: int,
    ) -> None:
        scan = scan_of(avc, tmp_path, GOP + letter + GOP[1:] + GOP)
        assert scan.idr_entries == scan.chapter_entries == (pts(0), pts(48))
        assert (scan.entries_without_recovery, scan.entries_without_parameters) == (
            without_recovery,
            without_parameters,
        )
        # it is a key picture all the same: the clip is as good a copy as with a place for a chapter
        assert scan.longest_gop == pts(24) - pts(0)
        assert copy_problems(scan, FPS_23_976) == []

    def test_an_si_picture_is_an_i_picture_for_that(
        self, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        scan = scan_of(avc, tmp_path, GOP + "J" + GOP[1:])
        assert scan.chapter_entries == (pts(0), pts(24))
        assert (scan.entries_not_intra, scan.entries_without_recovery) == (0, 0)

    def test_a_p_picture_that_is_a_random_access_point_is_no_place_for_a_chapter(
        self, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        """What an intra refresh makes of the first picture of a wave: not a place to start from
        (a decoder that starts there lacks the pictures that it refers to), even if it says so."""
        scan = scan_of(avc, tmp_path, GOP + "Q" + GOP[1:])
        assert scan.chapter_entries == (pts(0),)
        assert scan.entries_not_intra == 1
        assert (scan.entries_without_recovery, scan.entries_without_parameters) == (0, 0)
        assert copy_problems(scan, FPS_23_976) == ["1 image clé n'est pas une image I"]

    def test_an_idr_picture_needs_nothing_more_than_it_ever_did(
        self, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        """No sets and no message in the second: it is the same place for a chapter."""
        units = [(avc.access_unit("I", idr=True, sps=avc.Sps().nal()), pts(0), True)]
        units += [(avc.access_unit("P"), pts(n), False) for n in range(1, 24)]
        units += [(avc.access_unit("I", idr=True), pts(24), True)]
        scan = scan_video(avc.clip(tmp_path / "clip.m2ts", units))
        assert scan.idr_entries == scan.chapter_entries == (pts(0), pts(24))
        assert (scan.entries_without_recovery, scan.entries_without_parameters) == (0, 0)

    def test_a_picture_that_is_not_flagged_random_access_is_no_place_for_a_chapter(
        self, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        """What the flag of the transport stream says is what bdmvkit makes an entry of, and the
        chapters are put on its entries."""
        sets = avc.Sps().nal()
        units = [(avc.access_unit("I", idr=True, sps=sets), pts(0), True)]
        units += [(avc.access_unit("P"), pts(n), False) for n in range(1, 24)]
        units += [(avc.access_unit("I", sps=sets, recovery=True), pts(24), False)]
        scan = scan_video(avc.clip(tmp_path / "clip.m2ts", units))
        assert scan.chapter_entries == (pts(0),)
        assert (scan.entries_without_recovery, scan.entries_without_parameters) == (0, 0)

    def test_an_sei_message_of_another_kind_is_no_recovery_point(
        self, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        """An I picture ahead of which stands an SEI NAL unit that holds a recovery point's bytes
        in a user data message: the picture says nothing of where a decoder can start."""
        look_alike = avc.sei((5, b"\x06\x01\xc4"), (1, bytes(6)))
        slices = [avc.slice(number * 2040, "I") for number in range(4)]
        opening = avc.annex_b(
            avc.nal(9, b"\xf0", ref_idc=0), avc.Sps().nal(), avc.pps(), look_alike, *slices
        )
        units = [(avc.access_unit("I", idr=True, sps=avc.Sps().nal()), pts(0), True)]
        units += [(avc.access_unit("P"), pts(n), False) for n in range(1, 24)]
        units += [(opening, pts(24), True)]
        scan = scan_video(avc.clip(tmp_path / "clip.m2ts", units))
        assert scan.chapter_entries == (pts(0),)
        assert (scan.entries_without_recovery, scan.entries_without_parameters) == (1, 0)

    @pytest.mark.parametrize(
        ("sps_id", "pps", "named", "fits"),
        [
            (0, (0, 0), 0, True),
            (3, (2, 3), 2, True),  # the numbers are no more 0 than the stream says
            (0, (0, 0), 1, False),  # the slices name PPS 1, the picture carries PPS 0
            (0, (0, 1), 0, False),  # PPS 0 names SPS 1, the picture carries SPS 0
            (1, (0, 0), 0, False),  # the picture carries SPS 1, PPS 0 names SPS 0
        ],
        ids=["zeros", "other numbers", "another PPS", "another SPS", "an SPS of another number"],
    )
    def test_the_sets_that_a_decoder_needs_are_the_ones_that_the_first_slice_names(
        self,
        avc: SimpleNamespace,
        tmp_path: Path,
        sps_id: int,
        pps: tuple[int, int],
        named: int,
        fits: bool,
    ) -> None:
        """A picture that carries an SPS and a PPS is no place to start from if they are not the
        ones that its slices need: the decoder has no PPS 1 there, or no SPS 1."""
        sps, numbered = avc.Sps(sps_id=sps_id).nal(), avc.pps(*pps)
        idr = avc.access_unit("I", idr=True, sps=sps, pps=numbered, pps_id=named)
        opening = avc.access_unit("I", sps=sps, pps=numbered, pps_id=named, recovery=True)
        units = [(idr, pts(0), True)]
        units += [(avc.access_unit("P"), pts(n), False) for n in range(1, 24)]
        units += [(opening, pts(24), True)]
        scan = scan_video(avc.clip(tmp_path / "clip.m2ts", units))
        assert scan.chapter_entries == ((pts(0), pts(24)) if fits else (pts(0),))
        assert scan.entries_without_parameters == (0 if fits else 1)
        assert copy_problems(scan, FPS_23_976) == []  # a key picture all the same

    def test_a_set_that_is_written_twice_is_counted_and_is_no_reason_to_refuse_a_copy(
        self, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        """What the filters of a second copy once wrote into a picture that has an SEI message
        ahead of its slices: the sets, the message, the same sets again."""
        sps, pps = avc.Sps().nal(), avc.pps()
        message = avc.sei((5, bytes(8)))
        slices = [avc.slice(number * 2040, "I", idr=True) for number in range(4)]
        twice = avc.annex_b(avc.nal(9, b"\xf0"), sps, pps, message, sps, pps, *slices)
        units = [(twice, pts(0), True)]
        units += [(avc.access_unit("P"), pts(n), False) for n in range(1, 24)]
        scan = scan_video(avc.clip(tmp_path / "clip.m2ts", units))
        assert scan.repeated_sets == 1
        assert copy_problems(scan, FPS_23_976) == []
        assert scan_of(avc, tmp_path).repeated_sets == 0

    def test_the_parameter_sets_of_a_stream_are_each_kept_once(
        self, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        sps, pps, other = avc.Sps().nal(), avc.pps(), avc.pps(1, 0)
        assert scan_of(avc, tmp_path).parameter_sets == {sps, pps}
        units = [(avc.access_unit("I", idr=True, sps=sps, pps=pps), pts(0), True)]
        units += [(avc.access_unit("P"), pts(n), False) for n in range(1, 24)]
        units += [(avc.access_unit("I", idr=True, sps=sps, pps=other), pts(24), True)]
        scan = scan_video(avc.clip(tmp_path / "other.m2ts", units))
        assert scan.parameter_sets == {sps, pps, other}

    def test_only_the_first_parameter_sets_are_kept_apart(
        self, avc: SimpleNamespace, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """What is read is held in constant memory: a stream that has a set for every picture
        does not fill it."""
        monkeypatch.setattr(video_copy, "_MAX_PARAMETER_SETS", 2)
        sps, pps = avc.Sps().nal(), avc.pps()
        units = [(avc.access_unit("I", idr=True, sps=sps, pps=pps), pts(0), True)]
        units += [
            (avc.access_unit("P", sps=avc.Sps(sps_id=n).nal()), pts(n), False) for n in range(1, 24)
        ]
        scan = scan_video(avc.clip(tmp_path / "clip.m2ts", units))
        assert scan.parameter_sets == {sps, pps}

    def test_the_stream_is_read_through_its_packets_only(
        self, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        clip = write_clip(avc, tmp_path / "clip.m2ts", GOP)
        assert scan_video(clip, pid=0x1012).pictures == 0

    def test_progress_by_bytes_read_and_cancellation(
        self, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        clip = write_clip(avc, tmp_path / "clip.m2ts", GOP)
        seen: list[tuple[str, float]] = []
        scan_video(
            clip, context=TaskContext(progress=lambda text, value: seen.append((text, value)))
        )
        assert seen[-1] == ("Examen de la vidéo copiée : clip.m2ts", 1.0)
        with pytest.raises(OperationCancelled):
            scan_video(clip, context=TaskContext(cancel=lambda: True))

    def test_a_file_that_is_no_bdav_stream(self, tmp_path: Path) -> None:
        odd = tmp_path / "odd.m2ts"
        odd.write_bytes(bytes(191))
        with pytest.raises(VideoCopyError, match="multiple de 192"):
            scan_video(odd)
        lost = tmp_path / "lost.m2ts"
        lost.write_bytes(bytes(192))
        with pytest.raises(VideoCopyError, match="paquet 0 non synchronisé"):
            scan_video(lost)


class TestRoom:
    def test_the_bytes_of_the_stream_are_counted(
        self, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        clip = write_clip(avc, tmp_path / "clip.m2ts", GOP)
        units = [avc.access_unit("I", idr=True, sps=avc.Sps().nal())]
        units += [avc.access_unit(letter) for letter in GOP[1:]]
        assert scan_video(clip).video_bytes == sum(len(unit) for unit in units)


class TestProblems:
    @pytest.mark.parametrize(
        ("changes", "expected"),
        [
            ({"profile_idc": 110, "bit_depth": 10}, "profil High 10 non admis"),
            ({"level_idc": 42}, "niveau 4.2 (4.1 au plus)"),
            ({"chroma_format_idc": 2, "crop": (0, 0, 0, 8)}, "échantillonnage 4:2:2 en 8 bits"),
            (
                {"width_mbs": 80, "height_map_units": 45, "crop": None},
                "image de 1280×720 (1920×1080 ou 1440×1080 attendu)",
            ),
            ({"sar_idc": 14}, "pixels de rapport 4:3 (carrés attendus)"),
            (
                {"frame_mbs_only": False, "height_map_units": 34, "crop": (0, 0, 0, 2)},
                "codage entrelacé",
            ),
            ({"max_num_ref_frames": 5}, "5 images de référence (4 au plus)"),
            ({"timing": (1, 50, True)}, "cadence de 25 i/s annoncée par le flux (23.976 attendus)"),
            ({"nal_hrd": None}, "aucun débit de crête ni tampon annoncé (HRD)"),
            ({"nal_hrd": ((48_000_000, 30_000_000, False),)}, "débit de crête de 48.0 Mbit/s"),
            ({"nal_hrd": ((40_000_000, 40_000_000, False),)}, "tampon de 40.0 Mbit"),
        ],
    )
    def test_what_the_sps_says(
        self, avc: SimpleNamespace, tmp_path: Path, changes: dict[str, object], expected: str
    ) -> None:
        problems = copy_problems(scan_of(avc, tmp_path, sps=avc.Sps(**changes).nal()), FPS_23_976)
        assert any(expected in problem for problem in problems), problems

    def test_the_peak_rate_is_held_to_40_mbit_unless_a_kept_sound_takes_room(
        self, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        """A peak of 38 Mbit/s is within the 40 of a default disc and not within the 36.6 that is
        left beside a kept 27.648 Mbit/s LPCM track; the text says which limit it is held to.
        """
        scan = scan_of(avc, tmp_path, sps=avc.Sps(nal_hrd=((38_000_000, 30_000_000, False),)).nal())
        assert copy_problems(scan, FPS_23_976) == []
        assert copy_problems(scan, FPS_23_976, 40_000_000) == []
        assert copy_problems(scan, FPS_23_976, 36_600_000) == [
            "débit de crête de 38.0 Mbit/s annoncé (36.6 au plus avec les pistes audio de ce titre)"
        ]

    def test_a_peak_above_40_mbit_keeps_its_own_words_whatever_the_limit_says(
        self, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        scan = scan_of(avc, tmp_path, sps=avc.Sps(nal_hrd=((48_000_000, 30_000_000, False),)).nal())
        assert copy_problems(scan, FPS_23_976) == [
            "débit de crête de 48.0 Mbit/s annoncé (40 au plus)"
        ]
        assert copy_problems(scan, FPS_23_976, 40_000_000) == copy_problems(scan, FPS_23_976)

    def test_the_frame_rate_of_the_disc_is_the_one_expected(
        self, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        # a 25 disc is 1080i: a progressive stream is no match for it either; the second of
        # 24 pictures (1.001 s) is within the 25 pictures that a second of that disc may hold
        assert copy_problems(scan_of(avc, tmp_path), FPS_25) == [
            "codage progressif (images entrelacées attendues)",
            "cadence de 23.976 i/s annoncée par le flux (25 attendus)",
        ]

    def test_a_stream_without_timing_is_taken_at_the_rate_of_the_disc(
        self, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        scan = scan_of(avc, tmp_path, sps=avc.Sps(timing=None).nal())
        assert copy_problems(scan, FPS_23_976) == []

    def test_too_few_slices(self, avc: SimpleNamespace, tmp_path: Path) -> None:
        assert copy_problems(scan_of(avc, tmp_path, slices=1), FPS_23_976) == [
            "72 images en moins de 4 tranches"
        ]

    def test_four_b_pictures_in_a_row(self, avc: SimpleNamespace, tmp_path: Path) -> None:
        letters = "D" + "BBBBP" + "BBP" * 6
        assert copy_problems(scan_of(avc, tmp_path, letters), FPS_23_976) == [
            "4 images B à la suite (3 au plus)"
        ]

    @pytest.mark.parametrize(
        ("letters", "seconds"),
        [
            ("D" + "P" * 29 + GOP, "1.251"),
            (GOP + "D" + "P" * 29, "1.251"),
            ("D" + "P" * 47, "2.002"),
        ],
    )
    def test_key_pictures_more_than_a_second_apart(
        self, avc: SimpleNamespace, tmp_path: Path, letters: str, seconds: str
    ) -> None:
        assert copy_problems(scan_of(avc, tmp_path, letters), FPS_23_976) == [
            f"{seconds} s entre deux images clés (1 s au plus)"
        ]

    def test_a_stream_that_does_not_start_with_an_idr_picture(
        self, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        problems = copy_problems(scan_of(avc, tmp_path, "I" + GOP[1:] + GOP), FPS_23_976)
        assert problems == ["ne commence pas par une image IDR"]

    def test_a_stream_that_does_not_start_with_an_idr_picture_is_no_problem_if_it_is_made_to(
        self, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        """The checked copy too: only the caller that makes its first picture an IDR picture asks
        for this, and nothing else is left out.
        """
        scan = scan_of(avc, tmp_path, "I" + GOP[1:] + GOP)
        assert copy_problems(scan, FPS_23_976, idr_start=True) == []
        late = scan_of(avc, tmp_path, "I" + GOP[1:] + "D" + "P" * 29)
        assert copy_problems(late, FPS_23_976, idr_start=True) == [
            "1.251 s entre deux images clés (1 s au plus)"
        ]

    def test_a_key_picture_that_is_no_i_picture(self, avc: SimpleNamespace, tmp_path: Path) -> None:
        clip = tmp_path / "clip.m2ts"
        units = [(avc.access_unit("I", idr=True, sps=avc.Sps().nal()), pts(0), True)]
        units += [(avc.access_unit("P"), pts(n), n == 12) for n in range(1, 24)]
        assert copy_problems(scan_video(avc.clip(clip, units)), FPS_23_976) == [
            "1 image clé n'est pas une image I"
        ]

    def test_pictures_without_their_delimiter(self, avc: SimpleNamespace, tmp_path: Path) -> None:
        scan = scan_of(avc, tmp_path, GOP, aud=False)
        assert copy_problems(scan, FPS_23_976) == ["24 images sans délimiteur d'unité d'accès"]
        assert (scan.missing_delimiters, scan.late_delimiters) == (24, 0)

    def test_an_sei_may_come_before_the_delimiter(
        self, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        # the first picture of a libx264 stream that ffmpeg put in a Matroska file
        sei = b"\x00\x00\x00\x01" + avc.nal(6, b"\x05\x01\x2a", ref_idc=0)
        clip = tmp_path / "clip.m2ts"
        units = [(sei + avc.access_unit("I", idr=True, sps=avc.Sps().nal()), pts(0), True)]
        units += [(avc.access_unit("P"), pts(n), False) for n in range(1, 24)]
        scan = scan_video(avc.clip(clip, units))
        assert copy_problems(scan, FPS_23_976) == []
        # the delimiter is there but not first: told apart from a picture that has none
        assert (scan.late_delimiters, scan.missing_delimiters) == (1, 0)

    def test_a_sequence_that_changes(self, avc: SimpleNamespace, tmp_path: Path) -> None:
        other = avc.Sps(level_idc=40).nal()
        extra = {24: b"\x00\x00\x00\x01" + other}
        problems = copy_problems(scan_of(avc, tmp_path, extra=extra), FPS_23_976)
        assert problems == ["paramètres de séquence qui changent en cours de film"]

    def test_a_second_view_for_3d(self, avc: SimpleNamespace, tmp_path: Path) -> None:
        extra = {0: b"\x00\x00\x00\x01" + avc.nal(20, b"\x80\x00\x10")}
        problems = copy_problems(scan_of(avc, tmp_path, extra=extra), FPS_23_976)
        assert problems == ["couches SVC ou vue MVC (3D) présentes"]

    def test_two_pictures_in_one_packet(self, avc: SimpleNamespace, tmp_path: Path) -> None:
        extra = {5: avc.access_unit("B")}
        scan = scan_of(avc, tmp_path, extra=extra)
        assert scan.pictures == 73
        assert copy_problems(scan, FPS_23_976) == ["1 paquet PES sans image ou avec plusieurs"]

    def test_an_unreadable_slice(self, avc: SimpleNamespace, tmp_path: Path) -> None:
        broken = avc.nal(1, b"\x80")  # opens a picture, then nothing: no slice type
        clip = tmp_path / "clip.m2ts"
        units = [(avc.access_unit("I", idr=True, sps=avc.Sps().nal()), pts(0), True)]
        units += [(b"\x00\x00\x00\x01\x09\xf0\x00\x00\x00\x01" + broken, pts(1), False)]
        assert copy_problems(scan_video(avc.clip(clip, units)), FPS_23_976) == [
            "1 image en moins de 4 tranches",
            "1 tranche illisible",
        ]

    def test_an_unreadable_sps(self, avc: SimpleNamespace, tmp_path: Path) -> None:
        scan = scan_of(avc, tmp_path, sps=avc.Sps().nal()[:9])
        assert copy_problems(scan, FPS_23_976) == [
            "jeu de paramètres de séquence illisible : unité NAL tronquée"
        ]

    def test_no_sps_or_no_picture(self, avc: SimpleNamespace, tmp_path: Path) -> None:
        clip = tmp_path / "clip.m2ts"
        units = [(avc.access_unit("P"), pts(n), n == 0) for n in range(3)]
        assert copy_problems(scan_video(avc.clip(clip, units)), FPS_23_976) == [
            "aucun jeu de paramètres de séquence (SPS)"
        ]
        assert copy_problems(VideoScan(), FPS_23_976) == ["aucune image vidéo lisible"]


class TestChapters:
    @pytest.fixture
    def scan(self, avc: SimpleNamespace, tmp_path: Path) -> VideoScan:
        """IDR pictures at 0, 1.001 and 2.002 s; the first picture of an open GOP, where a decoder
        can start, at 3.003 s; another one, that lacks the message that says so, at 4.004 s."""
        return scan_of(avc, tmp_path, GOP * 3 + "O" + GOP[1:] + "I" + GOP[1:])

    @staticmethod
    def seconds(number: int) -> float:
        return (pts(number) - START) / 90_000

    def test_each_chapter_goes_to_the_nearest_key_picture(self, scan: VideoScan) -> None:
        aligned = align_chapters([0.0, 1.0, 1.6], scan)
        assert aligned.times == (0.0, self.seconds(24), self.seconds(48))
        assert aligned.largest_shift == pytest.approx(self.seconds(48) - 1.6)
        assert aligned.merged is None and aligned.open_gop == 0

    def test_a_key_picture_that_opens_a_gop_takes_a_chapter(self, scan: VideoScan) -> None:
        aligned = align_chapters([0.0, 3.0], scan)
        assert aligned.times == (0.0, self.seconds(72))
        assert aligned.open_gop == 1

    def test_an_i_picture_that_a_decoder_cannot_start_at_takes_none(self, scan: VideoScan) -> None:
        aligned = align_chapters([0.0, 4.1], scan)
        assert aligned.times == (0.0, self.seconds(72))  # not 4.004 s: the nearest is the other
        assert aligned.largest_shift == pytest.approx(4.1 - self.seconds(72))

    def test_the_chapters_on_idr_pictures_and_on_the_others_are_told_apart(
        self, scan: VideoScan
    ) -> None:
        assert align_chapters([0.0, 1.0, 3.0], scan).open_gop == 1
        assert align_chapters([0.0, 1.0, 2.0], scan).open_gop == 0

    def test_two_chapters_on_the_same_picture(self, scan: VideoScan) -> None:
        aligned = align_chapters([0.0, 0.9, 1.1, 2.0], scan)
        assert aligned.merged == (0.9, 1.1)

    def test_two_chapters_on_the_same_open_gop_picture(self, scan: VideoScan) -> None:
        assert align_chapters([0.0, 2.9, 3.2], scan).merged == (2.9, 3.2)

    def test_a_chapter_that_shares_the_first_picture_with_the_first_chapter(
        self, scan: VideoScan
    ) -> None:
        """bdmvkit puts its first mark on the first picture, and drops the next one that falls
        there."""
        assert align_chapters([0.0, 0.4, 2.0], scan).merged == (0.0, 0.4)

    def test_halfway_goes_to_the_earlier_picture(self, scan: VideoScan) -> None:
        halfway = (self.seconds(24) + self.seconds(48)) / 2
        assert align_chapters([0.0, halfway], scan).times == (0.0, self.seconds(24))
        halfway = (self.seconds(48) + self.seconds(72)) / 2  # an IDR picture, an open GOP's
        assert align_chapters([0.0, halfway], scan).times == (0.0, self.seconds(48))

    def test_the_clip_that_is_made_to_start_on_its_first_picture_is_looked_at_before_it_is_made(
        self, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        """A film cut in an open GOP: a picture is shown before the I picture that opens the
        stream (0.04 s ahead of it). Once the leading pictures are left out, that I picture is the
        start of the clip, and a chapter that is near it lands on it.
        """
        scan = scan_of(avc, tmp_path, "O" + GOP[1:] * 2, offsets={0: 3600 + 3754})
        assert scan.start_pts == pts(0) + 3600 + 3754 and scan.first_pts == pts(1)
        raw = align_chapters([0.0, 0.3], scan)
        assert raw.merged is None  # the first key picture is at 0.04 s of the first picture shown
        converted = align_chapters([0.0, 0.3], scan, rebased=True)
        assert converted.merged == (0.0, 0.3) and converted.times == (0.0, 0.0)

    def test_the_first_picture_is_a_key_picture_of_the_clip_that_it_starts(
        self, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        """Even where a decoder could not start at it as ffmpeg wrote it (no message, no sets):
        the picture that the module makes an IDR picture is a place for a chapter, the others of
        the stream are those that the examination found.
        """
        scan = scan_of(avc, tmp_path, "I" + GOP[1:] + ("O" + GOP[1:]) * 2, offsets={0: 3600 + 3754})
        assert len(scan.chapter_entries) == 2 and scan.start_pts not in scan.chapter_entries
        converted = align_chapters([0.0, 1.0], scan, rebased=True)
        assert converted.times == pytest.approx((0.0, self.seconds(24) - (3600 + 3754) / 90_000))

    @pytest.mark.parametrize("first", ["O", "R", "H", "I", "S", "T"])
    def test_the_clip_that_the_first_picture_made_an_idr_picture_is_predicted_exactly(
        self, avc: SimpleNamespace, tmp_path: Path, first: str
    ) -> None:
        """What the examination of the converted clip would find of its chapters, from the one of
        the clip as it is: the first picture is a key picture of its own, one of those counted for
        want of a message or of sets no more, and the others are as they were (the clip is
        written once with the picture as it is and once as the IDR picture that it becomes).
        """
        tail = GOP[1:] + "O" + GOP[1:] + "R" + GOP[1:] + "I" + GOP[1:] + "O" + GOP[1:]
        cut = scan_of(avc, tmp_path, first + tail)
        made = scan_of(avc, tmp_path, "D" + tail)
        assert not cut.starts_with_idr and made.starts_with_idr
        predicted = scan_after_idr_start(cut)
        assert predicted.starts_with_idr and predicted.first_pts == made.first_pts
        assert sorted(predicted.chapter_entries) == sorted(made.chapter_entries)
        assert predicted.idr_entries == made.idr_entries
        assert predicted.entries_without_recovery == made.entries_without_recovery
        assert predicted.entries_without_parameters == made.entries_without_parameters
        assert (predicted.start_without_recovery, predicted.start_without_parameters) == (
            False,
            False,
        )
        chapters = [0.0, 0.3, 1.0, 1.2, 2.0, 2.9, 3.1]
        assert align_chapters(chapters, predicted) == align_chapters(chapters, made)
        rebased = align_chapters(chapters, cut, rebased=True)
        assert (rebased.times, rebased.merged) == (
            align_chapters(chapters, made).times,
            align_chapters(chapters, made).merged,
        )

    def test_a_first_picture_that_was_counted_for_want_of_a_message_is_counted_no_more(
        self, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        tail = GOP[1:] + ("O" + GOP[1:]) * 2
        for letter, recovery, parameters in (("I", True, False), ("R", False, True)):
            cut = scan_of(avc, tmp_path, letter + tail)
            assert (cut.start_without_recovery, cut.start_without_parameters) == (
                recovery,
                parameters,
            )
            predicted = scan_after_idr_start(cut)
            assert predicted.entries_without_recovery == cut.entries_without_recovery - recovery
            assert predicted.entries_without_parameters == cut.entries_without_parameters - (
                parameters
            )
            assert len(predicted.chapter_entries) == len(cut.chapter_entries) + 1

    def test_the_pictures_that_lead_the_first_one_are_not_the_start_of_the_clip(
        self, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        """A picture is shown before the I picture that opens the stream: once it is left out
        the clip starts at the I picture, which is the origin of the chapters."""
        scan = scan_of(avc, tmp_path, "O" + GOP[1:] * 2, offsets={0: 3600 + 3754})
        predicted = scan_after_idr_start(scan)
        assert scan.first_pts == pts(1) and predicted.first_pts == scan.start_pts
        assert predicted.chapter_entries[0] == scan.start_pts

    def test_a_scan_that_has_no_conversion_to_predict_is_given_back(
        self, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        idr = scan_of(avc, tmp_path)
        assert scan_after_idr_start(idr) is idr
        assert scan_after_idr_start(VideoScan()) == VideoScan()
        nameless = replace(scan_of(avc, tmp_path, "O" + GOP[1:]), start_pts=None)
        assert scan_after_idr_start(nameless) is nameless

    def test_a_scan_that_is_not_looked_at_that_way_is_aligned_as_it_always_was(
        self, scan: VideoScan
    ) -> None:
        assert align_chapters([0.0, 1.0, 1.6], scan, rebased=True) == align_chapters(
            [0.0, 1.0, 1.6], scan
        )

    def test_the_first_chapter_stays_at_the_start_of_the_clip(
        self, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        """Where bdmvkit puts its first mark, whatever the first key picture is: a clip that does
        not start on one (refused all the same) has no chapter taken off the first picture."""
        scan = scan_of(avc, tmp_path, "P" + GOP[1:] + GOP)  # a key picture at 1.001 s, not before
        aligned = align_chapters([0.0, 0.5], scan)
        assert aligned.times == (0.0, self.seconds(24)) and aligned.merged is None

    def test_the_gap_between_the_key_pictures_is_told(self, scan: VideoScan) -> None:
        """The key pictures of the fixture are a second apart: so are two chapters that part."""
        assert align_chapters([0.0, 1.0], scan).key_gap == pytest.approx(self.seconds(24))

    def test_the_largest_gap_is_the_largest(self) -> None:
        scan = VideoScan(
            first_pts=START,
            chapter_entries=(START, START + 90_000, START + 450_000, START + 540_000),
        )
        assert align_chapters([0.0], scan).key_gap == pytest.approx(4.0)

    def test_the_key_pictures_need_not_come_in_order(self) -> None:
        """The pictures are in the order of the stream, which is not the order of the clock."""
        scan = VideoScan(
            first_pts=START,
            idr_entries=(START,),
            chapter_entries=(START + 450_000, START, START + 90_000),
        )
        aligned = align_chapters([0.0, 1.2, 4.4], scan)
        assert aligned.times == (0.0, 1.0, 5.0) and aligned.key_gap == pytest.approx(4.0)

    def test_one_key_picture_is_no_gap(self) -> None:
        scan = VideoScan(first_pts=START, chapter_entries=(START,), idr_entries=(START,))
        aligned = align_chapters([0.0, 2.0], scan)
        assert aligned.key_gap is None and aligned.merged == (0.0, 2.0)

    def test_without_a_key_picture_nothing_moves(self) -> None:
        chapters: Sequence[float] = (0.0, 12.5)
        assert align_chapters(chapters, VideoScan()) == ChapterAlignment((0.0, 12.5))
        scan = VideoScan(first_pts=START, idr_entries=(), chapter_entries=())
        assert align_chapters(chapters, scan) == ChapterAlignment((0.0, 12.5))


class TestTheSecondCopy:
    """``repeat_problem``: whether the clip of a video copied a second time, with the parameter
    sets repeated at its key pictures, may replace the first one."""

    #: x264 into a Matroska or MP4 file: the sets with the IDR pictures only; and the same
    #: pictures once the sets are repeated.
    BARE = GOP + "R" + GOP[1:] + "R" + GOP[1:]
    REPEATED = GOP + "O" + GOP[1:] + "O" + GOP[1:]

    @staticmethod
    def scans(avc: SimpleNamespace, tmp_path: Path, first: str, second: str) -> tuple[Any, Any]:
        return (
            scan_video(write_clip(avc, tmp_path / "first.m2ts", first)),
            scan_video(write_clip(avc, tmp_path / "second.m2ts", second)),
        )

    def test_the_sets_are_where_they_were_missing_and_nothing_else_changed(
        self, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        first, second = self.scans(avc, tmp_path, self.BARE, self.REPEATED)
        assert first.entries_without_parameters == 2 and second.entries_without_parameters == 0
        assert second.video_bytes > first.video_bytes  # the room of the sets
        assert repeat_problem(first, second) is None

    def test_a_first_copy_that_has_no_sets_at_all_gets_them_from_the_second(
        self, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        """A film cut before its first IDR picture, in a Matroska or an MP4 file, has no parameter
        set in its clip: the second copy is what gives it the first (issue #33).
        """
        first, second = self.scans(avc, tmp_path, ("R" + GOP[1:]) * 2, ("O" + GOP[1:]) * 2)
        assert not first.parameter_sets and second.parameter_sets
        assert repeat_problem(first, second) is None
        again = scan_video(write_clip(avc, tmp_path / "again.m2ts", ("R" + GOP[1:]) * 2))
        assert repeat_problem(first, again) == "2 images I n'ont toujours pas de jeux de paramètres"

    @pytest.mark.parametrize(
        ("second", "expected"),
        [
            (BARE, "2 images I n'ont toujours pas de jeux de paramètres"),
            (
                GOP + "O" + GOP[1:] + "R" + GOP[1:],
                "1 image I n'a toujours pas de jeux de paramètres",
            ),
            (
                GOP + "O" + GOP[1:] + "S" + GOP[1:],
                "1 image I n'a toujours pas de jeux de paramètres",
            ),
            (
                GOP + "O" + GOP[1:] + "T" + GOP[1:],
                "1 image I n'a toujours pas de jeux de paramètres",
            ),
        ],
        ids=["none", "one", "an SPS only", "a PPS only"],
    )
    def test_the_sets_are_not_where_they_were_missing(
        self, avc: SimpleNamespace, tmp_path: Path, second: str, expected: str
    ) -> None:
        first, again = self.scans(avc, tmp_path, self.BARE, second)
        assert repeat_problem(first, again) == expected

    def test_the_pictures_are_not_the_same(self, avc: SimpleNamespace, tmp_path: Path) -> None:
        first, second = self.scans(avc, tmp_path, self.BARE, self.REPEATED[:-1])
        assert (
            repeat_problem(first, second)
            == "elle n'a pas les mêmes images (72 images avant, 71 après)"
        )

    def test_the_delimiters_are_in_front_of_the_pictures_still(
        self, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        first = scan_video(write_clip(avc, tmp_path / "first.m2ts", self.BARE))
        second = scan_video(write_clip(avc, tmp_path / "second.m2ts", self.REPEATED, aud=False))
        assert repeat_problem(first, second) == (
            "des images n'ont plus leur délimiteur d'unité d'accès en tête"
        )

    def test_a_delimiter_that_is_pushed_back_is_a_worse_clip_too(
        self, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        first, second = self.scans(avc, tmp_path, self.BARE, self.REPEATED)
        assert repeat_problem(first, replace(second, late_delimiters=1)) == (
            "des images n'ont plus leur délimiteur d'unité d'accès en tête"
        )

    def test_a_delimiter_that_is_put_in_front_is_no_harm(
        self, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        """The SEI message that x264 writes ahead of the delimiter of its first picture: the
        filters that repeat the sets write the delimiter first, as the muxer does."""
        first, second = self.scans(avc, tmp_path, self.BARE, self.REPEATED)
        assert repeat_problem(replace(first, late_delimiters=1), second) is None

    def test_pictures_that_have_their_delimiter_now_are_no_harm_either(
        self, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        """A clip that lacked delimiters and has them is not a worse clip: it is not the number
        of pictures without one that is held to be the same, it is that none is added."""
        first, second = self.scans(avc, tmp_path, self.BARE, self.REPEATED)
        assert repeat_problem(replace(first, missing_delimiters=5), second) is None
        assert repeat_problem(first, replace(second, missing_delimiters=1)) == (
            "des images n'ont plus leur délimiteur d'unité d'accès en tête"
        )

    def test_a_set_written_twice_is_a_worse_clip(
        self, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        """What a pair of filters that each put the sets ahead of a picture did to the IDR
        picture that had an SEI message in front: the clip would carry them twice."""
        first, second = self.scans(avc, tmp_path, self.BARE, self.REPEATED)
        assert repeat_problem(first, replace(second, repeated_sets=1)) == (
            "1 image porte un jeu de paramètres écrit deux fois"
        )
        assert repeat_problem(first, replace(second, repeated_sets=3)) == (
            "3 images portent un jeu de paramètres écrit deux fois"
        )

    def test_a_set_that_was_written_twice_already_is_no_harm_when_it_is_no_more_often(
        self, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        """Pictures of the film that carry it so are what the film is: the copy is not made to
        mend them, only held not to add to them."""
        first, second = self.scans(avc, tmp_path, self.BARE, self.REPEATED)
        twice = replace(first, repeated_sets=2)
        assert repeat_problem(twice, second) is None
        assert repeat_problem(twice, replace(second, repeated_sets=2)) is None
        assert repeat_problem(twice, replace(second, repeated_sets=3)) == (
            "3 images portent un jeu de paramètres écrit deux fois"
        )

    def test_every_parameter_set_of_the_first_copy_is_still_there(
        self, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        """The filters write the sets that the stream announces ahead of every key picture and
        take the others out of the pictures: a set that the stream did not announce is lost."""
        first, second = self.scans(avc, tmp_path, self.BARE, self.REPEATED)
        sets = sorted(first.parameter_sets)
        assert len(sets) == 2
        lost = replace(second, parameter_sets=second.parameter_sets - {sets[0]})
        assert repeat_problem(first, lost) == (
            "1 jeu de paramètres de la première copie n'est plus dans la seconde"
        )
        assert repeat_problem(first, replace(second, parameter_sets=frozenset())) == (
            "2 jeux de paramètres de la première copie ne sont plus dans la seconde"
        )

    def test_a_set_that_the_first_copy_did_not_have_is_not_the_same_film(
        self, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        first, second = self.scans(avc, tmp_path, self.BARE, self.REPEATED)
        other = b"\x68\xce\x3c\x80"  # not the PPS that the clips of the tests carry (68 ee 3c 80)
        assert other not in second.parameter_sets
        more = replace(second, parameter_sets=second.parameter_sets | {other})
        assert repeat_problem(first, more) == (
            "elle diffère de la première par autre chose que les jeux de paramètres"
        )

    @pytest.mark.parametrize(
        "change",
        [
            {"sps_changes": 1},
            {"longest_gop": 90_000},
            {"last_gop": 90_000},
            {"entries_not_intra": 1},
            {"entries_without_recovery": 1},
            {"slices": ((1, 72),)},
            {"longest_b_run": 4},
            {"odd_packets": 1},
            {"other_layers": 1},
            {"field_pictures": 1},
            {"unreadable": 1},
            {"first_pts": START + 3003},
            {"last_pts": START + 3003},
            {"idr_entries": (START, START + 90_000)},
            {"starts_with_idr": False},
        ],
        ids=lambda change: next(iter(change)),
    )
    def test_anything_else_that_is_not_the_same(
        self, avc: SimpleNamespace, tmp_path: Path, change: dict[str, Any]
    ) -> None:
        first, second = self.scans(avc, tmp_path, self.BARE, self.REPEATED)
        assert repeat_problem(first, replace(second, **change)) == (
            "elle diffère de la première par autre chose que les jeux de paramètres"
        )

    def test_the_places_for_a_chapter_are_those_of_the_first_and_the_pictures_that_lacked_the_sets(
        self, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        first, second = self.scans(avc, tmp_path, self.BARE, self.REPEATED)
        assert second.chapter_entries == (*first.chapter_entries, pts(24), pts(48))
        fewer = second.chapter_entries[:2]  # one of the pictures did not get its sets
        assert repeat_problem(first, replace(second, chapter_entries=fewer)) == (
            "elle diffère de la première par autre chose que les jeux de paramètres"
        )

    def test_a_place_of_the_first_that_the_second_has_lost_is_a_difference(
        self, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        """The count is right, but it is not the same pictures: the IDR picture that opens the
        clip is no place any more."""
        first, second = self.scans(avc, tmp_path, self.BARE, self.REPEATED)
        other = (pts(49), *second.chapter_entries[1:])
        assert repeat_problem(first, replace(second, chapter_entries=other)) == (
            "elle diffère de la première par autre chose que les jeux de paramètres"
        )


class TestChaptersAreWhereBdmvkitPutsItsMarks:
    """bdmvkit makes the marks of the playlist from the times it is given, on the key pictures of
    its own scan (``bdmvkit.nav.chapter_marks``): the times of a copy are those of pictures that
    it finds, and a chapter that lands on the picture of the one before is a mark it drops."""

    @pytest.fixture(autouse=True)
    def nav(self) -> Any:
        return pytest.importorskip("bdmvkit.nav")

    @staticmethod
    def marks(nav: Any, chapters: Sequence[float], entries: Sequence[int]) -> list[int]:
        scan = SimpleNamespace(first_pts=START, entries=[(pts, 0, 0) for pts in entries])
        marks: list[int] = nav.chapter_marks(chapters, scan)
        return marks

    @pytest.mark.parametrize("seed", range(40))
    def test_a_mark_is_dropped_where_two_chapters_are_merged(self, nav: Any, seed: int) -> None:
        rng = random.Random(seed)
        entries = [START]
        for _ in range(rng.randint(1, 9)):
            entries.append(entries[-1] + rng.randint(1, 8) * 22_500)
        chapters = sorted({0.0, *(rng.randint(1, 120) * 0.25 for _ in range(rng.randint(0, 6)))})
        scan = VideoScan(
            first_pts=START, idr_entries=tuple(entries), chapter_entries=tuple(entries)
        )
        aligned = align_chapters(chapters, scan)
        marks = self.marks(nav, chapters, entries)
        assert (len(marks) == len(chapters)) == (aligned.merged is None)
        if aligned.merged is None:
            wanted = [START // 2] + [(START + round(t * 90_000)) // 2 for t in aligned.times[1:]]
            assert marks == wanted

    def test_halfway_between_two_pictures_is_the_earlier_one_for_both(self, nav: Any) -> None:
        entries = [START + 180_000 * n for n in range(4)]  # 2 s apart
        scan = VideoScan(
            first_pts=START, idr_entries=tuple(entries), chapter_entries=tuple(entries)
        )
        chapters = [0.0, 3.0, 5.0]  # each exactly between two pictures
        assert align_chapters(chapters, scan).times == (0.0, 2.0, 4.0)
        assert self.marks(nav, chapters, entries) == [(START + 90_000 * s) // 2 for s in (0, 2, 4)]
