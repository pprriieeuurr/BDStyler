"""A forced copy (``Title.copy_unchecked``, issue #30) skips the checks, not the declarations."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest

from bdstyler.bdmv.compliance import check_copy, skipped_by_forcing
from bdstyler.bdmv.video_copy import VideoScan, copy_problems
from bdstyler.models import (
    FPS_23_976,
    FPS_25,
    FPS_50,
    FrameRate,
    ScanType,
    VideoFormat,
    VideoStreamInfo,
)

from .copy_support import GOP, scan_of

_VIDEO = VideoStreamInfo(
    index=0, codec="h264", profile="High", level=52, width=1920, height=1080,
    pixel_format="yuv420p", frame_rate=FrameRate(24000, 1001),
)  # fmt: skip


def test_a_forced_copy_keeps_only_what_the_disc_declares() -> None:
    rate = FrameRate(24000, 1001)
    assert check_copy(_VIDEO, rate)  # level 5.2 is refused by default
    assert check_copy(_VIDEO, rate, unchecked=True) == ()
    assert check_copy(_VIDEO, FrameRate(25, 1), unchecked=True)  # another rate than the disc's
    assert check_copy(replace(_VIDEO, codec="hevc"), rate, unchecked=True)
    assert check_copy(replace(_VIDEO, height=800), rate, unchecked=True)


def test_a_forced_copy_is_refused_for_the_disc_and_not_for_what_the_stream_says_of_itself() -> None:
    """A 1280×720 video at 50 pictures a second at level 5.2 on a 1080 disc: the level is what a
    forced copy goes without, the disc is what the user has to change — it is the disc that is told.
    """
    video = replace(_VIDEO, width=1280, height=720, frame_rate=FPS_50)
    rate, hd_1080 = FrameRate(24000, 1001), VideoFormat.HD_1080
    forced = check_copy(video, rate, hd_1080, True)
    assert forced and not any("niveau" in reason for reason in forced)
    assert "cadence de 50 i/s, celle du disque est de 23.976 i/s" in forced
    unforced = check_copy(video, rate, hd_1080)  # not forced: the analysis speaks first
    assert unforced and "niveau" in unforced[0]
    # a video that no disc could copy is refused for its codec alone, forced or not
    hevc = replace(video, codec="hevc")
    assert check_copy(hevc, rate, hd_1080, True) == check_copy(hevc, rate, hd_1080)
    (reason,) = check_copy(hevc, rate, hd_1080, True)
    assert reason.startswith("codec HEVC non admis")


def test_a_forced_copy_of_a_stream_that_gives_no_rate_says_that_its_rate_is_unknown() -> None:
    rate, hd_1080 = FrameRate(24000, 1001), VideoFormat.HD_1080
    unknown = replace(_VIDEO, frame_rate=None)
    said = "cadence inconnue progressive non admise en 1920×1080"
    assert check_copy(unknown, rate, hd_1080, True) == (said,)
    assert said in check_copy(unknown, rate, hd_1080)  # not forced: the analysis says it too
    # a size that no disc has is told what the discs have, not a rate to give
    no_size = check_copy(replace(unknown, width=1000, height=500), rate, hd_1080, True)
    assert len(no_size) == 1 and no_size[0].startswith("copie limitée pour l'instant au H.264")


def test_what_a_forced_copy_goes_without_is_the_analysis_and_the_shape_of_the_picture() -> None:
    video = replace(_VIDEO, display_aspect_ratio="4:3")
    assert skipped_by_forcing(video) == (
        "niveau 52 (4.1 au plus)",
        "image au format 4:3 (16:9 attendu)",
    )
    # no row of the table: the shape is the row's to say, so there is none to say
    no_row = replace(video, width=1280, height=720)
    assert skipped_by_forcing(no_row) == ("niveau 52 (4.1 au plus)",)
    assert skipped_by_forcing(replace(video, level="4.1", display_aspect_ratio="16:9")) == ()


def test_a_forced_copy_names_the_variable_rate_that_it_keeps() -> None:
    """A phone records at a variable rate, which a copy keeps: the forced copy says it. The rates
    of an interlaced file are not compared, which can count its fields or its frames.
    """
    video = replace(_VIDEO, level="4.1", frame_rate=FPS_25, average_frame_rate=FrameRate(70, 3))
    variable = "cadence variable : 23.333 i/s en moyenne, 25 annoncées"
    assert skipped_by_forcing(video)[-1] == variable
    for other in (
        replace(video, average_frame_rate=FPS_25),
        replace(video, average_frame_rate=None),
        replace(video, scan_type=ScanType.INTERLACED),
    ):
        assert variable not in skipped_by_forcing(other)


class TestExamination:
    """The clip that the writer made, read picture by picture, held to the disc's declarations."""

    #: What the SPS of a stream can say that a forced copy goes without: its profile, its level,
    #: its references, its HRD, the shape of its pixels and what its timing says of its rate.
    SKIPPED = [
        pytest.param({"profile_idc": 110, "bit_depth": 10}, id="High 10"),
        pytest.param({"chroma_format_idc": 2, "crop": (0, 0, 0, 8)}, id="4:2:2"),
        pytest.param({"level_idc": 52}, id="level 5.2"),
        pytest.param({"max_num_ref_frames": 16}, id="16 reference frames"),
        pytest.param({"nal_hrd": None}, id="no HRD"),
        pytest.param({"nal_hrd": ((48_000_000, 40_000_000, False),)}, id="an HRD too high"),
        pytest.param({"sar_idc": 14}, id="pixels of 4:3"),
        pytest.param({"timing": (1, 50, True)}, id="25 pictures a second announced"),
        pytest.param({"timing": (1, 2000, False)}, id="a time base of 1000 a second"),
        pytest.param({"timing": (1, 180_000, False)}, id="a time base of 90000 a second"),
    ]

    @pytest.mark.parametrize("changes", SKIPPED)
    def test_what_the_stream_says_of_itself_is_the_users_risk(
        self, avc: SimpleNamespace, tmp_path: Path, changes: dict[str, object]
    ) -> None:
        scan = scan_of(avc, tmp_path, sps=avc.Sps(**changes).nal())
        assert copy_problems(scan, FPS_23_976, unchecked=True) == []
        assert copy_problems(scan, FPS_23_976)  # refused otherwise

    def test_a_stream_that_says_nothing_of_its_rate_is_refused_by_neither(
        self, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        """No timing at all: the forced examination does not stumble on it, and what is not
        announced is nothing to refuse for a copy that is not forced either.
        """
        scan = scan_of(avc, tmp_path, sps=avc.Sps(timing=None).nal())
        assert copy_problems(scan, FPS_23_976, unchecked=True) == []
        assert copy_problems(scan, FPS_23_976) == []

    def test_the_pictures_of_a_stream_are_not_held_to_the_rules_either(
        self, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        scan = scan_of(avc, tmp_path, slices=1)  # one slice a picture: refused by default
        assert copy_problems(scan, FPS_23_976) == ["72 images en moins de 4 tranches"]
        assert copy_problems(scan, FPS_23_976, unchecked=True) == []

    def test_the_size_of_the_picture_is_still_the_disc_s(
        self, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        small = avc.Sps(width_mbs=80, height_map_units=45, crop=None).nal()
        problems = copy_problems(scan_of(avc, tmp_path, sps=small), FPS_23_976, unchecked=True)
        assert any("image de 1280×720" in problem for problem in problems), problems

    def test_a_size_that_is_not_the_discs_is_the_only_thing_that_is_told(
        self, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        """The refusal of a forced copy names what stops it, not what the copy goes without."""
        odd = avc.Sps(width_mbs=80, height_map_units=45, crop=None, level_idc=52, nal_hrd=None)
        problems = copy_problems(
            scan_of(avc, tmp_path, sps=odd.nal(), slices=1), FPS_23_976, unchecked=True
        )
        assert problems == ["image de 1280×720 (1920×1080 ou 1440×1080 attendu)"]

    def test_a_stream_that_does_not_start_on_an_idr_picture_is_refused_all_the_same(
        self, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        """The marks of the chapters go on IDR pictures, the first at the start of the clip: from
        a stream that starts on another picture they would not be what the plan has.
        """
        scan = scan_of(avc, tmp_path, "I" + GOP[1:] + GOP)
        assert not scan.starts_with_idr
        assert copy_problems(scan, FPS_23_976, unchecked=True) == [
            "ne commence pas par une image IDR"
        ]
        assert copy_problems(scan_of(avc, tmp_path), FPS_23_976, unchecked=True) == []

    def test_a_caller_that_makes_the_first_picture_an_idr_picture_is_not_told_of_it(
        self, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        """What a forced copy does for a video that starts on an I picture
        (``bdmv/idr_start.py``): the clip is not refused for it, whatever else stands in the way.
        """
        scan = scan_of(avc, tmp_path, "I" + GOP[1:] + GOP)
        assert not scan.starts_with_idr
        assert copy_problems(scan, FPS_23_976, unchecked=True, idr_start=True) == []
        small = avc.Sps(width_mbs=80, height_map_units=45, crop=None).nal()
        odd = scan_of(avc, tmp_path, "I" + GOP[1:] + GOP, sps=small)
        assert copy_problems(odd, FPS_23_976, unchecked=True, idr_start=True) == [
            "image de 1280×720 (1920×1080 ou 1440×1080 attendu)"
        ]

    def test_both_are_told_when_both_stand_in_the_way(
        self, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        small = avc.Sps(width_mbs=80, height_map_units=45, crop=None).nal()
        scan = scan_of(avc, tmp_path, "I" + GOP[1:] + GOP, sps=small)
        assert copy_problems(scan, FPS_23_976, unchecked=True) == [
            "image de 1280×720 (1920×1080 ou 1440×1080 attendu)",
            "ne commence pas par une image IDR",
        ]

    def test_the_rate_of_the_disc_has_a_row_or_the_copy_is_refused(
        self, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        problems = copy_problems(scan_of(avc, tmp_path), FrameRate(24), unchecked=True)
        assert problems and "aucun format copiable à 24 i/s" in problems[0]

    def test_a_stream_that_cannot_be_read_is_refused_all_the_same(
        self, avc: SimpleNamespace, tmp_path: Path
    ) -> None:
        assert copy_problems(VideoScan(), FPS_23_976, unchecked=True) == [
            "aucune image vidéo lisible"
        ]
        scan = scan_of(avc, tmp_path, sps=avc.Sps().nal()[:9])
        assert copy_problems(scan, FPS_23_976, unchecked=True) == [
            "jeu de paramètres de séquence illisible : unité NAL tronquée"
        ]

    @pytest.mark.parametrize(
        ("timing", "said"),
        [
            ((1, 20_000_000, True), "10000000.000"),  # more than FrameRate holds: a time base
            ((4_000_000, 1, True), "0.000"),  # less than FrameRate holds
            ((1, 1, True), "0.500"),
            ((1, 180_000, False), "90000.000"),
        ],
    )
    def test_an_absurd_rate_is_told_not_refused_by_an_exception(
        self, avc: SimpleNamespace, tmp_path: Path, timing: tuple[int, int, bool], said: str
    ) -> None:
        """The timing of an SPS is data of the file: whatever it says, the examination answers."""
        scan = scan_of(avc, tmp_path, sps=avc.Sps(timing=timing).nal())
        problems = copy_problems(scan, FPS_23_976)
        assert f"cadence de {said} i/s annoncée par le flux (23.976 attendus)" in problems
        assert copy_problems(scan, FPS_25, unchecked=False)  # the disc at 25: refused too
