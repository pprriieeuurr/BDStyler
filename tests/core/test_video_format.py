"""The video format of a disc: the frame rates that each format has, the rate that follows a
change of format, and what changing the format does to the project (rate and menus).
"""

from __future__ import annotations

import copy
from fractions import Fraction

import pytest

from bdstyler.core.standard_popup import standard_popup
from bdstyler.core.video_format import (
    RATES,
    FormatChange,
    apply_format_change,
    apply_video_format,
    cadence,
    disc_rate,
    nearest_rate,
    picture_name,
    plan_format_change,
    rates_of,
)
from bdstyler.models import (
    FPS_23_976,
    FPS_24,
    FPS_25,
    FPS_29_97,
    FPS_50,
    FPS_59_94,
    FrameRate,
    MenuResolution,
    Project,
    Severity,
    VideoFormat,
    validate_project,
)

from .popup_support import disc_of, film, popup_on, without_identifiers

FPS_30 = FrameRate(30)
FPS_60 = FrameRate(60)
BOTH = [VideoFormat.HD_1080, VideoFormat.HD_720]


def errors(project: Project) -> list[str]:
    return [i.code for i in validate_project(project) if i.severity is Severity.ERROR]


class TestTheTables:
    def test_a_1080_disc_has_23_976_25_and_29_97(self) -> None:
        assert RATES[VideoFormat.HD_1080] == (FPS_23_976, FPS_25, FPS_29_97)

    def test_a_720_disc_has_23_976_50_and_59_94_and_no_24(self) -> None:
        assert RATES[VideoFormat.HD_720] == (FPS_23_976, FPS_50, FPS_59_94)
        assert FPS_24 not in RATES[VideoFormat.HD_720]

    def test_every_format_has_a_table_and_rates_of_reads_it(self) -> None:
        assert set(RATES) == set(VideoFormat)
        for fmt in VideoFormat:
            assert rates_of(fmt) is RATES[fmt]

    def test_the_tables_are_those_of_bdmvkit(self) -> None:
        """A new bdmvkit that learns a rate (or loses one) fails here: the tables, the writer and
        the lists of the interface then have to move together.
        """
        formats = pytest.importorskip("bdmvkit.formats")

        def pairs(table: tuple[FrameRate, ...]) -> set[tuple[int, int]]:
            return {(rate.numerator, rate.denominator) for rate in table}

        assert pairs(RATES[VideoFormat.HD_1080]) == set(formats.FORMATS)
        assert pairs(RATES[VideoFormat.HD_720]) == set(formats.FORMATS_720)
        assert {fmt.value: fmt.size for fmt in VideoFormat} == formats.FRAMES

    def test_a_disc_rate_is_what_bdmvkit_says(self) -> None:
        formats = pytest.importorskip("bdmvkit.formats")
        for rate in (FPS_23_976, FPS_24, FPS_25, FPS_29_97, FPS_30, FPS_50, FPS_59_94, FPS_60):
            for fmt in VideoFormat:
                theirs = formats.disc_rate((rate.numerator, rate.denominator), fmt.value)
                ours = disc_rate(rate, fmt)
                assert (ours.numerator, ours.denominator) == theirs, (rate, fmt)


class TestDiscRate:
    @pytest.mark.parametrize(
        ("source", "expected"),
        [
            (FPS_23_976, FPS_23_976),
            (FPS_25, FPS_50),
            (FPS_29_97, FPS_59_94),
            (FPS_50, FPS_50),
            (FPS_59_94, FPS_59_94),
            (FPS_24, FPS_24),  # no table to say anything: as it is
            (FPS_30, FPS_30),
        ],
    )
    def test_on_a_720_disc_25_and_29_97_go_at_twice_their_rate(
        self, source: FrameRate, expected: FrameRate
    ) -> None:
        assert disc_rate(source, VideoFormat.HD_720) == expected

    @pytest.mark.parametrize("rate", [FPS_23_976, FPS_24, FPS_25, FPS_29_97, FPS_50, FPS_59_94])
    def test_on_a_1080_disc_a_rate_is_what_it_is(self, rate: FrameRate) -> None:
        assert disc_rate(rate, VideoFormat.HD_1080) == rate


class TestCadence:
    @pytest.mark.parametrize(
        ("rate", "expected"),
        [
            (FPS_23_976, FPS_23_976),
            (FPS_24, FPS_23_976),
            (FPS_25, FPS_25),
            (FPS_29_97, FPS_29_97),
            (FPS_30, FPS_29_97),
            (FrameRate(48), FPS_23_976),
            (FPS_50, FPS_25),
            (FPS_59_94, FPS_29_97),
            (FPS_60, FPS_29_97),
            (FrameRate(100), FPS_25),
            (FrameRate(120), FPS_29_97),
            (FrameRate(15), FPS_23_976),
            (FrameRate(40), FPS_29_97),  # not above 40: not halved
            (FrameRate(4001, 100), FPS_23_976),  # 40.01: halved to 20
        ],
    )
    def test_the_nearest_rate_of_1080_after_halving_above_40(
        self, rate: FrameRate, expected: FrameRate
    ) -> None:
        assert cadence(rate) == expected

    def test_a_tie_goes_to_the_lower_rate(self) -> None:
        # 55025/2002 is as far from 25 as from 29.97, to the last bit of a float
        middle = FrameRate(55025, 2002)
        assert abs(middle.value - FPS_25.value) == abs(middle.value - FPS_29_97.value)
        assert cadence(middle) == FPS_25


class TestNearestRate:
    @pytest.mark.parametrize(
        ("rate", "to_1080", "to_720"),
        [
            pytest.param(FPS_23_976, FPS_23_976, FPS_23_976, id="23.976 stays both ways"),
            pytest.param(FPS_25, FPS_25, FPS_50, id="25 becomes 50"),
            pytest.param(FPS_29_97, FPS_29_97, FPS_59_94, id="29.97 becomes 59.94"),
            pytest.param(FPS_50, FPS_25, FPS_50, id="50 becomes 25 on 1080"),
            pytest.param(FPS_59_94, FPS_29_97, FPS_59_94, id="59.94 becomes 29.97 on 1080"),
            pytest.param(FPS_24, FPS_23_976, FPS_23_976, id="24 (hand-edited)"),
            pytest.param(FPS_30, FPS_29_97, FPS_59_94, id="30 (hand-edited)"),
            pytest.param(FPS_60, FPS_29_97, FPS_59_94, id="60 (hand-edited)"),
            pytest.param(FrameRate(100), FPS_25, FPS_50, id="100: the cadence of 25"),
            pytest.param(FrameRate(15), FPS_23_976, FPS_23_976, id="15: below the tables"),
        ],
    )
    def test_the_rate_that_a_change_of_format_leads_to(
        self, rate: FrameRate, to_1080: FrameRate, to_720: FrameRate
    ) -> None:
        assert nearest_rate(rate, VideoFormat.HD_1080) == to_1080
        assert nearest_rate(rate, VideoFormat.HD_720) == to_720

    def test_a_rate_that_the_format_has_is_never_moved(self) -> None:
        for fmt in BOTH:
            for rate in RATES[fmt]:
                assert nearest_rate(rate, fmt) == rate

    def test_whatever_the_rate_the_answer_is_in_the_table(self) -> None:
        for hundredth in range(100, 100_000, 97):
            rate = FrameRate(hundredth, 100)
            for fmt in BOTH:
                assert nearest_rate(rate, fmt) in RATES[fmt], (rate, fmt)

    def test_there_and_back_gives_the_rate_back(self) -> None:
        for rate in RATES[VideoFormat.HD_1080]:
            assert nearest_rate(nearest_rate(rate, VideoFormat.HD_720), VideoFormat.HD_1080) == rate
        for rate in RATES[VideoFormat.HD_720]:
            assert nearest_rate(nearest_rate(rate, VideoFormat.HD_1080), VideoFormat.HD_720) == rate


class TestPlanningAFormatChange:
    def test_to_the_format_it_has_the_change_is_empty(self, sample_project: Project) -> None:
        change = plan_format_change(sample_project, VideoFormat.HD_1080)
        assert change == FormatChange() and change.empty
        assert change.conversions == () and change.frame_rate is None

    def test_to_720_it_says_the_format_the_rate_and_the_menus(
        self, sample_project: Project
    ) -> None:
        sample_project.disc.frame_rate = FPS_25
        change = plan_format_change(sample_project, VideoFormat.HD_720)
        assert not change.empty
        assert change.video_format is VideoFormat.HD_720
        assert change.frame_rate == FPS_50
        assert [c.menu_id for c in change.conversions] == [m.id for m in sample_project.menus]
        assert all(c.changes for c in change.conversions)

    def test_planning_changes_nothing(self, sample_project: Project) -> None:
        before = copy.deepcopy(sample_project)
        plan_format_change(sample_project, VideoFormat.HD_720)
        assert sample_project == before

    def test_a_rate_that_the_new_table_has_is_not_in_the_change(
        self, sample_project: Project
    ) -> None:
        assert plan_format_change(sample_project, VideoFormat.HD_720).frame_rate is None

    def test_only_the_menus_of_the_other_size_are_converted(self, sample_project: Project) -> None:
        sample_project.menus[1].resolution = MenuResolution.HD_720  # one already is
        change = plan_format_change(sample_project, VideoFormat.HD_720)
        assert [c.menu_id for c in change.conversions] == [sample_project.menus[0].id]

    def test_the_popup_menus_are_converted_after_the_menus_of_the_disc(
        self, sample_project: Project
    ) -> None:
        first, second = sample_project.titles
        popups = [popup_on(sample_project, title) for title in (first, second)]
        change = plan_format_change(sample_project, VideoFormat.HD_720)
        menus = [*sample_project.menus, *popups]
        assert [conversion.menu_id for conversion in change.conversions] == [m.id for m in menus]
        popups[0].resolution = MenuResolution.HD_720  # one that already is, as a file may hold
        change = plan_format_change(sample_project, VideoFormat.HD_720)
        assert popups[0].id not in [conversion.menu_id for conversion in change.conversions]


class TestApplyingIt:
    def test_the_sample_project_goes_to_720_and_stays_valid(self, sample_project: Project) -> None:
        sample_project.disc.frame_rate = FPS_25
        change = apply_video_format(sample_project, VideoFormat.HD_720)
        assert not change.empty
        assert sample_project.disc.video_format is VideoFormat.HD_720
        assert sample_project.disc.frame_rate == FPS_50
        assert [menu.size for menu in sample_project.menus] == [(1280, 720)] * 2
        assert errors(sample_project) == []

    def test_a_template_goes_to_720_and_stays_valid(self) -> None:
        from bdstyler.core.templates import get_template

        project = get_template("series").build()
        apply_video_format(project, VideoFormat.HD_720)
        assert [menu.size for menu in project.menus] == [(1280, 720)] * len(project.menus)
        assert {i.code for i in validate_project(project)} == {"title.no_source"}

    def test_the_second_time_nothing_happens(self, sample_project: Project) -> None:
        apply_video_format(sample_project, VideoFormat.HD_720)
        once = copy.deepcopy(sample_project)
        again = apply_video_format(sample_project, VideoFormat.HD_720)
        assert again.empty and sample_project == once

    def test_to_the_format_it_has_nothing_is_touched(self, sample_project: Project) -> None:
        before = copy.deepcopy(sample_project)
        assert apply_video_format(sample_project, VideoFormat.HD_1080).empty
        assert sample_project == before

    def test_there_and_back_leaves_valid_menus_and_the_rate_of_the_table(
        self, sample_project: Project
    ) -> None:
        sample_project.disc.frame_rate = FPS_29_97
        apply_video_format(sample_project, VideoFormat.HD_720)
        assert sample_project.disc.frame_rate == FPS_59_94
        apply_video_format(sample_project, VideoFormat.HD_1080)
        assert sample_project.disc.video_format is VideoFormat.HD_1080
        assert sample_project.disc.frame_rate == FPS_29_97
        assert [menu.size for menu in sample_project.menus] == [(1920, 1080)] * 2
        assert errors(sample_project) == []

    def test_a_hand_edited_rate_goes_to_the_rate_of_its_cadence(
        self, sample_project: Project
    ) -> None:
        sample_project.disc.frame_rate = FPS_60
        apply_video_format(sample_project, VideoFormat.HD_720)
        assert sample_project.disc.frame_rate == FPS_59_94

    def test_the_plan_applied_later_gives_the_same_project(self, sample_project: Project) -> None:
        planned = copy.deepcopy(sample_project)
        change = plan_format_change(planned, VideoFormat.HD_720)
        apply_format_change(planned, change)
        direct = copy.deepcopy(sample_project)
        apply_video_format(direct, VideoFormat.HD_720)
        assert planned == direct

    def test_an_empty_change_applies_to_nothing(self, sample_project: Project) -> None:
        before = copy.deepcopy(sample_project)
        apply_format_change(sample_project, FormatChange())
        assert sample_project == before

    def test_the_ids_the_navigation_and_the_default_button_are_kept(
        self, sample_project: Project
    ) -> None:
        before = copy.deepcopy(sample_project)
        apply_video_format(sample_project, VideoFormat.HD_720)
        for old, new in zip(before.menus, sample_project.menus, strict=True):
            assert [e.id for e in new.elements] == [e.id for e in old.elements]
            assert new.default_button_id == old.default_button_id
            assert [b.navigation for b in new.buttons()] == [b.navigation for b in old.buttons()]
            assert [b.actions for b in new.buttons()] == [b.actions for b in old.buttons()]

    def test_a_popup_taken_to_720_is_the_one_that_a_720_disc_is_given(self) -> None:
        """Made before the change of format or after it: the same menu, which nothing is said
        against; and the way back is as good, to a pixel.
        """
        title = film([("fre", 6), ("eng", 2)], ("fre", "eng"), 12)
        project = disc_of(title)
        popup = popup_on(project, title)
        made = copy.deepcopy(popup)
        apply_video_format(project, VideoFormat.HD_720)
        assert popup.size == (1280, 720) and validate_project(project) == []
        assert without_identifiers(popup) == without_identifiers(standard_popup(project, title))
        apply_video_format(project, VideoFormat.HD_1080)
        assert title.popup is popup and popup.size == (1920, 1080)
        assert validate_project(project) == []
        for old, new in zip(made.elements, popup.elements, strict=True):
            assert abs(old.rect.x - new.rect.x) <= 1 and abs(old.rect.y - new.rect.y) <= 1

    def test_the_menus_are_scaled_by_two_thirds(self, sample_project: Project) -> None:
        main = sample_project.menus[0]
        play = main.get_button("btn-play")
        assert play is not None and play.rect.width == 480
        apply_video_format(sample_project, VideoFormat.HD_720)
        assert play.rect.width == 480 * Fraction(2, 3)
        assert main.resolution is MenuResolution.HD_720


@pytest.mark.parametrize(
    ("video_format", "rate", "name"),
    [
        (VideoFormat.HD_1080, FPS_23_976, "1080p"),
        (VideoFormat.HD_1080, FPS_25, "1080i"),  # 1080 lines at 25 pictures a second: interlaced
        (VideoFormat.HD_1080, FPS_29_97, "1080i"),
        (VideoFormat.HD_720, FPS_23_976, "720p"),
        (VideoFormat.HD_720, FPS_50, "720p"),
    ],
)
def test_the_pictures_of_the_disc_are_named_as_the_gauge_and_the_compile_dialog_do(
    video_format: VideoFormat, rate: FrameRate, name: str
) -> None:
    project = Project.new("Demo")
    project.disc.video_format = video_format
    project.disc.frame_rate = rate
    assert picture_name(project.disc) == name
