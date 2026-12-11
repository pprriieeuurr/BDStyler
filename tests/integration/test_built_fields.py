"""Native 1080i built from a progressive video at twice the rate of the disc (EXPERIMENTAL): a 50
pictures a second movie on a disc at 25 (59.94 or 60 on one at 29.97) is written with two fields
of different times in each picture of the clip (real ffmpeg, x264 and ``bdmvkit``).

The sources are a white bar that crosses the frame at a constant speed, one position per picture:
the position of the bar in each field of the clip (``bar_positions``) says whether every picture
of the source became a field (a constant step from field to field) or the pictures were dropped
in pairs (steps of nothing, then twice the step), which is what the automatic mode does. Two more
judges besides the writer: ffprobe (``field_order``, the rate and the format of the clip) and
``idet``, and the parameter set of the stream (``scan_video``). No player has been tried on these
clips.
"""

from __future__ import annotations

from itertools import pairwise
from pathlib import Path

import pytest

from bdstyler.bdmv.video_copy import scan_video
from bdstyler.diagnostics import bdparse, semantics
from bdstyler.diagnostics.expectations import expectations_from_plan
from bdstyler.models import FPS_25, FPS_29_97, Deinterlace, FieldOrder, VideoQuality

from .interlace_support import (
    Written,
    bar_positions,
    field_count,
    field_order_of,
    moving_bar,
    stream_value,
    write_disc,
)

pytest.importorskip("bdmvkit")
pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("real_tools")]

#: The CLPI of a clip at 25 and at 29.97 pictures a second declares 1080i (see test_native_1080i).
DECLARED_25 = "43"
DECLARED_29_97 = "44"

#: Speed of the bar in pixels a second (and, for the 720p movie, in the pixels of its own frame:
#: the same fraction of the width a second, so 16 pixels a field of 1920 once it is fitted).
SPEED = 800
SPEED_720 = 533

#: The fields examined (two seconds at 25 pictures a second): the bar has not yet wrapped around.
FIELDS = 100


def steps(clip: Path, *, chroma: bool = False) -> list[float]:
    """The distance the bar moves from one field of ``clip`` to the next, in pixels (``chroma``:
    that of the red bar in the colors of the fields, not of the white one in their luma).
    """
    found = bar_positions(clip, FIELDS, chroma=chroma)
    return [after - before for before, after in pairwise(found)]


def assert_a_constant_step(clip: Path, rate: float, *, chroma: bool = False) -> None:
    """Every field of ``clip`` has the bar one step further, a step being ``SPEED / rate``: two
    pixels are the finest the measure tells, so each step is allowed that, and the average not.
    """
    expected = SPEED / rate
    found = steps(clip, chroma=chroma)
    assert len(found) == FIELDS - 1
    assert all(abs(each - expected) <= 4 for each in found), (expected, found[:12])
    assert abs(sum(found) / len(found) - expected) < 0.5, (expected, sum(found) / len(found))


@pytest.fixture(scope="module")
def sources(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Path]:
    root = tmp_path_factory.mktemp("built-sources")
    return {
        "50": moving_bar(root / "50.mkv", "50"),
        "59.94": moving_bar(root / "5994.mkv", "60000/1001"),
        "60": moving_bar(root / "60.mkv", "60"),
        "720p50": moving_bar(root / "720.mkv", "50", size=(1280, 720), speed=SPEED_720),
        "4:2:2": moving_bar(root / "422.mkv", "50", pix_fmt="yuv422p"),
        "4:2:2 red": moving_bar(root / "422red.mkv", "50", pix_fmt="yuv422p", color="red"),
        "25": moving_bar(root / "25.mkv", "25"),
    }


@pytest.fixture(scope="module")
def at_25(tmp_path_factory: pytest.TempPathFactory, sources: dict[str, Path]) -> Written:
    """One disc at 25 pictures a second: the 50p movie with its fields built, and the same one
    left to the automatic mode, the 720p and the 4:2:2 movies (a white bar, and a red one, to see
    the colors) with their fields built, and a 25p movie, whose fields cannot be built (nothing
    to build them from).
    """
    plan, disc = write_disc(
        tmp_path_factory.mktemp("built-25"),
        {
            "fields": (sources["50"], Deinterlace.FIELDS),
            "auto": (sources["50"], Deinterlace.AUTO),
            "720p": (sources["720p50"], Deinterlace.FIELDS),
            "4:2:2": (sources["4:2:2"], Deinterlace.FIELDS),
            "25p": (sources["25"], Deinterlace.FIELDS),
            "4:2:2 red": (sources["4:2:2 red"], Deinterlace.FIELDS),
        },
        FPS_25,
    )
    return Written(plan, disc)


@pytest.fixture(scope="module")
def at_29_97(tmp_path_factory: pytest.TempPathFactory, sources: dict[str, Path]) -> Written:
    plan, disc = write_disc(
        tmp_path_factory.mktemp("built-29"),
        {
            "59.94": (sources["59.94"], Deinterlace.FIELDS),
            "60": (sources["60"], Deinterlace.FIELDS),
        },
        FPS_29_97,
    )
    return Written(plan, disc)


class TestThePlan:
    def test_the_fields_are_built_for_the_movies_at_twice_the_rate_of_the_disc(
        self, at_25: Written
    ) -> None:
        got = [(t.name, t.fields_built, t.field_coding, t.deinterlace) for t in at_25.plan.titles]
        assert got == [
            ("fields", True, FieldOrder.TFF, False),
            ("auto", False, None, False),
            ("720p", True, FieldOrder.TFF, False),
            ("4:2:2", True, FieldOrder.TFF, False),
            ("25p", False, None, False),
            ("4:2:2 red", True, FieldOrder.TFF, False),
        ]

    def test_a_built_title_is_told_once_as_what_it_is(self, at_25: Written) -> None:
        by_title = {t.name: t.source_id for t in at_25.plan.titles}

        def codes(name: str) -> set[str]:
            return {w.code for w in at_25.plan.warnings if w.title_id == by_title[name]}

        for name in ("fields", "720p", "4:2:2"):
            assert "title.frame_rate_interlaced" in codes(name), name
            assert not {"title.frame_rate_resampled", "title.fields_native"} & codes(name), name
        # the automatic mode drops one picture in two and says it
        assert "title.frame_rate_resampled" in codes("auto")
        assert "title.frame_rate_interlaced" not in codes("auto")
        # a movie at the rate of the disc has nothing to build the fields from: it falls back
        assert "title.fields_unavailable" in codes("25p")
        assert "title.frame_rate_interlaced" not in codes("25p")

    def test_the_29_97_disc_builds_the_fields_of_the_two_rates_that_are_twice_its_own(
        self, at_29_97: Written
    ) -> None:
        assert [(t.fields_built, t.field_coding) for t in at_29_97.plan.titles] == [
            (True, FieldOrder.TFF),
            (True, FieldOrder.TFF),
        ]


class TestTheClipsAt25:
    def test_the_clip_has_the_rate_of_the_disc_and_the_top_field_first(
        self, at_25: Written
    ) -> None:
        clip = at_25.clip(1)
        assert stream_value(clip, "r_frame_rate") == "25/1"
        assert field_order_of(clip) == "tt"
        assert (stream_value(clip, "width"), stream_value(clip, "height")) == ("1920", "1080")

    def test_every_picture_is_made_of_fields_of_different_times_the_top_one_leading(
        self, at_25: Written
    ) -> None:
        count = field_count(at_25.clip(1))
        assert count.mostly_combed("tff") and count.bff < 5, count
        assert 95 <= count.total <= 105  # four seconds at 25 pictures a second

    def test_every_picture_of_the_source_became_a_field(self, at_25: Written) -> None:
        assert_a_constant_step(at_25.clip(1), 50)

    def test_the_automatic_mode_keeps_one_position_in_two_for_the_same_source(
        self, at_25: Written
    ) -> None:
        # whole pictures at 25 a second: the two fields of each picture show the same position,
        # so the bar stays and then jumps twice the step
        clip = at_25.clip(2)
        assert field_order_of(clip) == "progressive"
        assert field_count(clip).mostly_progressive()
        found = steps(clip)
        still = [each for each in found if abs(each) < 2]
        assert 45 <= len(still) <= 55, found[:12]
        assert max(found) > 30

    def test_the_stream_is_coded_as_mbaff_interlaced_where_the_fields_are_built(
        self, at_25: Written
    ) -> None:
        sps = scan_video(at_25.clip(1)).sps
        assert sps is not None
        assert not sps.frame_mbs_only and sps.mb_adaptive_frame_field and sps.pic_struct_present
        assert (sps.width, sps.height) == (1920, 1080) and sps.level == "4.1"
        other = scan_video(at_25.clip(2)).sps  # the automatic mode: bdmvkit's fake interlacing
        assert other is not None and not other.mb_adaptive_frame_field

    def test_a_720p_movie_is_fitted_to_the_1080i_frame_with_its_fields_built(
        self, at_25: Written
    ) -> None:
        clip = at_25.clip(3)
        assert (stream_value(clip, "width"), stream_value(clip, "height")) == ("1920", "1080")
        assert stream_value(clip, "pix_fmt") == "yuv420p" and field_order_of(clip) == "tt"
        assert field_count(clip).mostly_combed("tff")
        # the frame is fitted (the picture is the same fraction of the width a second)
        found = steps(clip)
        assert abs(sum(found) / len(found) - 16) < 1.5, found[:12]

    def test_a_4_2_2_movie_comes_out_in_4_2_0_with_its_fields_built(self, at_25: Written) -> None:
        # the interlacer needs the colors of the disc: the picture is converted before it
        clip = at_25.clip(4)
        assert stream_value(clip, "pix_fmt") == "yuv420p" and field_order_of(clip) == "tt"
        assert field_count(clip).mostly_combed("tff")
        assert_a_constant_step(clip, 50)

    def test_the_colors_of_each_field_come_from_its_own_picture(self, at_25: Written) -> None:
        # a red bar in 4:2:2: the colors of each field are those of its own picture (the red
        # moves by the same step from field to field, not in pairs as it would if the two fields
        # of a picture shared them). Measured with ffmpeg 6.1.1, the clip is the same without the
        # ``format=yuv420p`` before the weaving (a unit test pins that filter): the conversion of
        # the encoder follows the flags of the picture
        clip = at_25.clip(6)
        assert stream_value(clip, "pix_fmt") == "yuv420p" and field_order_of(clip) == "tt"
        assert_a_constant_step(clip, 50, chroma=True)

    def test_a_movie_at_the_rate_of_the_disc_falls_back_to_whole_pictures(
        self, at_25: Written
    ) -> None:
        clip = at_25.clip(5)
        assert field_order_of(clip) == "progressive"
        assert field_count(clip).mostly_progressive()


class TestTheClipsAt29_97:
    @pytest.mark.parametrize(("number", "rate"), [(1, 60000 / 1001), (2, 60.0)])
    def test_the_movie_at_59_94_and_at_60_have_every_picture_as_a_field(
        self, at_29_97: Written, number: int, rate: float
    ) -> None:
        clip = at_29_97.clip(number)
        assert stream_value(clip, "r_frame_rate") == "30000/1001"
        assert field_order_of(clip) == "tt"
        count = field_count(clip)
        assert count.mostly_combed("tff") and count.bff < 5, count
        # a 60 pictures a second movie is written at 59.94 fields a second, as the disc is
        assert_a_constant_step(clip, 60000 / 1001)


class TestTheDisc:
    def test_the_disc_declares_1080i_at_the_rate_of_the_disc(
        self, at_25: Written, at_29_97: Written
    ) -> None:
        assert {at_25.declared(n) for n in range(1, 7)} == {DECLARED_25}
        assert {at_29_97.declared(n) for n in (1, 2)} == {DECLARED_29_97}
        index = bdparse.parse_index((at_25.disc / "BDMV" / "index.bdmv").read_bytes())
        assert (index["app_info"]["video_format"], index["app_info"]["frame_rate"]) == (4, 3)

    @pytest.mark.parametrize("disc", ["at_25", "at_29_97"])
    def test_the_independent_judges_find_what_the_plan_asks(
        self, disc: str, request: pytest.FixtureRequest
    ) -> None:
        written: Written = request.getfixturevalue(disc)
        checks = semantics.check_disc(
            expectations_from_plan(written.plan), bdparse.read_disc(written.disc)
        )
        clips = [check for check in checks if check.text.startswith("clip ")]
        assert len(clips) >= 7 and all(check.ok for check in clips), semantics.failures(checks)
        # the disc has no menu: the one thing it cannot pass is the jump to the top menu
        assert semantics.failures(checks) == ["Top Menu: no jump"]


class TestTheNormalPreset:
    @pytest.mark.parametrize(
        "quality", [VideoQuality.FIT, VideoQuality.HIGH], ids=["average rate", "high quality"]
    )
    def test_the_preset_of_the_real_discs_builds_them_too(
        self, tmp_path: Path, sources: dict[str, Path], quality: VideoQuality
    ) -> None:
        # not the draft: High profile, through -b:v or the CRF
        plan, disc = write_disc(
            tmp_path,
            {"fields": (sources["50"], Deinterlace.FIELDS)},
            FPS_25,
            draft=False,
            quality=quality,
        )
        written = Written(plan, disc)
        assert plan.titles[0].fields_built
        assert field_order_of(written.clip(1)) == "tt"
        count = field_count(written.clip(1))
        assert count.mostly_combed("tff") and count.bff < 5, count
        sps = scan_video(written.clip(1)).sps
        assert sps is not None and sps.mb_adaptive_frame_field and sps.profile == "High"
        assert_a_constant_step(written.clip(1), 50)
