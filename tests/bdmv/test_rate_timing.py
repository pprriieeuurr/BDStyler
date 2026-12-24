"""A variable-rate video is not turned into a slideshow.

ffprobe gives a variable-rate video (a screen recording, a phone video) the finest grid of its
times as its rate: 60, 600 or 2000 a second for a file that has about 30 pictures a second. The
plan chooses the pictures of a source at a whole multiple of the rate of the disc by their count
(one in ``frame_pick``): that is right for a video whose pictures really come at the rate its file
claims and leaves, for the others, one picture in 20 of what there is. Its average rate
(``VideoStreamInfo.average_frame_rate``) says which it is; these tests protect the three answers
(steady, irregular, unknown) in the table of the conversions, the plan, the fields that are built
and the disc rate that is proposed.
"""

from __future__ import annotations

import pytest

from bdstyler import i18n
from bdstyler.bdmv.field_coding import field_coding_for, field_coding_problems
from bdstyler.bdmv.plan import compile_project
from bdstyler.bdmv.rate_conversion import (
    RESAMPLED,
    Conversion,
    Kind,
    Timing,
    conversion_of,
    describe,
    effective_rate,
    frame_pick,
    report_line,
    resample_note,
    timing_of,
)
from bdstyler.bdmv.video_chain import pre_filters
from bdstyler.models import (
    FPS_23_976,
    FPS_25,
    FPS_29_97,
    FPS_50,
    FPS_59_94,
    Deinterlace,
    FrameRate,
    Project,
    ScanType,
    VideoStreamInfo,
)

from .film_support import analyze_film, film_warnings

FPS_30 = FrameRate(30)
FPS_60 = FrameRate(60)


def video(
    rate: FrameRate | None, average: FrameRate | None, scan: ScanType = ScanType.PROGRESSIVE
) -> VideoStreamInfo:
    return VideoStreamInfo(
        index=0, codec="h264", width=1920, height=1080, frame_rate=rate,
        average_frame_rate=average, scan_type=scan,
    )  # fmt: skip


def hertz(value: float) -> FrameRate:
    """A rate of ``value`` pictures a second to the thousandth (not snapped to a standard one)."""
    return FrameRate(round(value * 1000), 1000)


#: What ffprobe measured on real variable-rate files (``rate``, ``average``): a phone video
#: (r_frame_rate 600/1, 271800/7199), a screen recording (60/1, 29.8), a recorder that time-stamps
#: in microseconds (2000/1, 151500/4963), an MP4 of 30 pictures a second on a 120 grid.
VARIABLE_FILES = [
    pytest.param(FrameRate(600), hertz(271800 / 7199), id="phone 600 grid, 37.8 on average"),
    pytest.param(FPS_60, hertz(29.8), id="screen 60 grid, 29.8 on average"),
    pytest.param(FrameRate(2000), hertz(151500 / 4963), id="2000 grid, 30.5 on average"),
    pytest.param(FrameRate(120), hertz(7300 / 243), id="120 grid, 30.0 on average"),
]


class TestTheTiming:
    @pytest.mark.parametrize(
        "rate", [FPS_23_976, FPS_25, FPS_29_97, FPS_50, FPS_59_94, FPS_60, FrameRate(120000, 1001)]
    )
    def test_a_video_whose_average_is_its_rate_is_steady(self, rate: FrameRate) -> None:
        assert timing_of(video(rate, rate)) is Timing.STEADY

    @pytest.mark.parametrize(("rate", "average"), [(FPS_60, FPS_59_94), (FPS_30, FPS_29_97)])
    def test_the_rates_of_a_standard_that_differ_by_a_thousandth_are_the_same(
        self, rate: FrameRate, average: FrameRate
    ) -> None:
        assert timing_of(video(rate, average)) is Timing.STEADY

    @pytest.mark.parametrize(
        ("share", "timing"),
        [
            # a file counts its pictures over a length that it knows to a picture or two
            (0.99, Timing.STEADY),
            (0.981, Timing.STEADY),
            (1.019, Timing.STEADY),
            (0.975, Timing.IRREGULAR),
            (1.025, Timing.IRREGULAR),
            (0.5, Timing.IRREGULAR),
        ],
    )
    def test_two_per_cent_is_the_limit(self, share: float, timing: Timing) -> None:
        assert timing_of(video(FPS_60, hertz(60 * share))) is timing

    @pytest.mark.parametrize(("rate", "average"), VARIABLE_FILES)
    def test_a_variable_rate_video_is_irregular(self, rate: FrameRate, average: FrameRate) -> None:
        assert timing_of(video(rate, average)) is Timing.IRREGULAR

    def test_a_progressive_file_that_says_twice_its_pictures_is_irregular(self) -> None:
        # "25 pictures a second, 50 tbr": the pictures to keep are not one in two
        assert timing_of(video(FPS_50, FPS_25)) is Timing.IRREGULAR

    @pytest.mark.parametrize(("rate", "average"), [(FPS_60, None), (None, FPS_60), (None, None)])
    def test_a_rate_that_is_not_known_is_not_judged(
        self, rate: FrameRate | None, average: FrameRate | None
    ) -> None:
        assert timing_of(video(rate, average)) is Timing.UNKNOWN

    @pytest.mark.parametrize(("rate", "average"), VARIABLE_FILES)
    def test_the_rate_that_counts_is_the_average_of_a_variable_rate_video(
        self, rate: FrameRate, average: FrameRate
    ) -> None:
        assert effective_rate(video(rate, average)) == average

    @pytest.mark.parametrize(
        ("rate", "average"), [(FPS_60, FPS_60), (FPS_60, None), (None, FPS_25), (None, None)]
    )
    def test_the_others_count_at_their_own_rate(
        self, rate: FrameRate | None, average: FrameRate | None
    ) -> None:
        assert effective_rate(video(rate, average)) == rate


class TestWhichPicturesAreChosenByTheirCount:
    @pytest.mark.parametrize(
        ("rate", "disc", "pick"),
        [(FPS_50, FPS_25, 2), (FPS_59_94, FPS_29_97, 2), (FPS_60, FPS_29_97, 2),
         (FrameRate(120000, 1001), FPS_29_97, 4), (FPS_29_97, FPS_29_97, 1)],
    )  # fmt: skip
    def test_a_steady_video_keeps_one_picture_in_n(
        self, rate: FrameRate, disc: FrameRate, pick: int
    ) -> None:
        assert frame_pick(video(rate, rate), disc) == pick

    @pytest.mark.parametrize(("rate", "average"), VARIABLE_FILES)
    @pytest.mark.parametrize("disc", [FPS_23_976, FPS_25, FPS_29_97], ids=lambda r: r.label)
    def test_a_variable_rate_video_keeps_all_of_its_pictures_for_the_rate_filter(
        self, rate: FrameRate, average: FrameRate, disc: FrameRate
    ) -> None:
        assert frame_pick(video(rate, average), disc) == 1

    @pytest.mark.parametrize(("rate", "disc"), [(FPS_50, FPS_25), (FPS_60, FPS_29_97)])
    def test_a_video_whose_average_is_not_known_is_left_to_the_rate_filter(
        self, rate: FrameRate, disc: FrameRate
    ) -> None:
        # what release 1.1 did for a project analysed before the average was kept
        assert frame_pick(video(rate, None), disc) == 1

    def test_the_pictures_of_the_others_are_still_chosen_by_the_filter_that_keeps_their_times(
        self,
    ) -> None:
        found = conversion_of(video(FPS_60, FPS_60), FPS_29_97)
        assert found is not None and (found.kind, found.pick) == (Kind.HALF, 2)

    def test_the_chain_of_a_variable_rate_video_has_no_selection(
        self, sample_project: Project
    ) -> None:
        film = analyze_film(
            sample_project, frame_rate=FrameRate(2000), average_frame_rate=hertz(30.5)
        )
        sample_project.disc.frame_rate = FPS_29_97
        plan = compile_project(sample_project)
        assert plan.titles[0].frame_pick == 1
        assert not [f for f in pre_filters(plan.titles[0], (30000, 1001)) if "select" in f]
        assert film_warnings(plan, film) >= {RESAMPLED}

    def test_the_chain_of_a_steady_video_has_the_selection(self, sample_project: Project) -> None:
        analyze_film(sample_project, frame_rate=FPS_60)
        sample_project.disc.frame_rate = FPS_29_97
        plan = compile_project(sample_project)
        assert plan.titles[0].frame_pick == 2
        assert pre_filters(plan.titles[0], (30000, 1001)) == ("select='not(mod(n\\,2))'",)


class TestWhatIsToldOfIt:
    def variable(self, disc: FrameRate = FPS_29_97) -> Conversion:
        found = conversion_of(video(FrameRate(600), hertz(37.8)), disc)
        assert found is not None
        return found

    def test_it_is_a_variable_conversion_from_its_average(self) -> None:
        found = self.variable()
        assert (found.kind, found.source, found.disc, found.pick) == (
            Kind.VARIABLE, hertz(37.8), FPS_29_97, 1,
        )  # fmt: skip
        assert not found.regular

    def test_the_sentence_says_that_the_closest_picture_in_time_is_shown(self) -> None:
        text = describe(self.variable())
        assert "la plus proche dans le temps" in text and "sans régularité" in text
        # none of what a count of pictures says
        assert "sur deux" not in text and "à intervalles réguliers" not in text
        assert text[0].islower() and text.endswith(".") and "{" not in text

    @pytest.mark.parametrize("disc", [FPS_23_976, FPS_25, FPS_29_97], ids=lambda r: r.label)
    def test_the_warning_says_the_average_and_keeps_the_code_of_the_conversions(
        self, disc: FrameRate
    ) -> None:
        note = resample_note(self.variable(disc))
        assert note is not None
        code, text = note
        assert code == RESAMPLED
        assert text.startswith(
            f"cadence variable (37.800 i/s en moyenne) convertie en {disc.label}"
        )

    def test_the_report_line_says_it_too(self) -> None:
        line = report_line(self.variable())
        assert line is not None
        assert line.startswith("Cadence : variable (37.800 i/s en moyenne), convertie en 29.97")
        assert line.endswith(describe(self.variable()))

    def test_a_variable_rate_video_at_the_rate_of_the_disc_is_still_said(self) -> None:
        # the rate filter still puts its pictures on the times of the disc
        found = conversion_of(video(FrameRate(600), FPS_29_97), FPS_29_97)
        assert found is not None and found.kind is Kind.VARIABLE
        assert resample_note(found) is not None

    def test_no_video_or_no_rate_is_nothing(self) -> None:
        assert conversion_of(None, FPS_25) is None
        assert conversion_of(video(None, FPS_25), FPS_25) is None


class TestAnAverageThatIsNotKnown:
    """A title analysed before the average was kept (release 1.1): the plan does not choose the
    pictures of a whole multiple of the rate of the disc, the rate filter alone does, and in
    Matroska its steps can be uneven (``tests/integration/test_rate_conversion.py``). What is
    told of it must not promise the regular intervals that a known average gives.
    """

    @pytest.mark.parametrize(
        ("rate", "disc", "pick"),
        [
            (FPS_50, FPS_25, 2),
            (FPS_59_94, FPS_29_97, 2),
            (FPS_60, FPS_29_97, 2),
            (FrameRate(48000, 1001), FPS_23_976, 2),
            (FrameRate(100), FPS_25, 4),
            (FrameRate(120000, 1001), FPS_29_97, 4),
        ],
        ids=lambda value: value.label if isinstance(value, FrameRate) else str(value),
    )
    def test_a_whole_multiple_is_left_to_the_filter_and_not_said_regular(
        self, rate: FrameRate, disc: FrameRate, pick: int
    ) -> None:
        found = conversion_of(video(rate, None), disc)
        assert found is not None and found.left_to_filter and not found.regular
        assert found.pick == pick  # what the rates say; the plan chooses nothing:
        assert frame_pick(video(rate, None), disc) == 1
        text = describe(found)
        assert text.startswith(f"une image de la source sur {pick} environ est gardée")
        assert "laissé au filtre de cadence" in text and "pas irréguliers" in text
        assert "analysez de nouveau le fichier" in text
        # none of the promises of a count of pictures
        assert "à intervalles réguliers" not in text.split("analysez")[0]
        assert "sur deux supprimée" not in text and "la moitié" not in text

    @pytest.mark.parametrize(
        ("rate", "disc"),
        [(FPS_60, FPS_25), (FPS_59_94, FPS_25), (FPS_30, FPS_25), (FPS_25, FPS_23_976),
         (FPS_23_976, FPS_29_97), (FPS_29_97, FPS_29_97)],
    )  # fmt: skip
    def test_the_others_are_told_as_they_are_since_the_filter_alone_converts_them(
        self, rate: FrameRate, disc: FrameRate
    ) -> None:
        # no whole multiple: the plan would not have chosen anything with the average either
        found = conversion_of(video(rate, None), disc)
        known = conversion_of(video(rate, rate), disc)
        assert found == known and found is not None and not found.left_to_filter

    def test_the_warning_keeps_its_code_and_asks_to_analyse_the_file_again(self) -> None:
        found = conversion_of(video(FPS_59_94, None), FPS_29_97)
        assert found is not None
        note = resample_note(found, fields_possible=False)
        assert note is not None
        code, text = note
        assert code == RESAMPLED
        assert text.startswith("59.94 i/s convertis en 29.97 i/s pour le disque : une image de la")
        assert text.endswith(
            "analysez de nouveau le fichier pour un choix à intervalles réguliers."
        )

    def test_the_report_line_says_the_same_thing(self) -> None:
        found = conversion_of(video(FPS_50, None), FPS_25)
        line = report_line(found)
        assert found is not None and line is not None
        assert line.startswith("Cadence : 50 i/s convertis en 25 i/s pour le disque — ")
        assert line.endswith(describe(found))

    def test_analysing_the_file_again_gives_the_regular_choice_back(self) -> None:
        unknown = conversion_of(video(FPS_59_94, None), FPS_29_97)
        steady = conversion_of(video(FPS_59_94, FPS_59_94), FPS_29_97)
        assert unknown is not None and steady is not None
        assert steady.regular and not steady.left_to_filter
        assert describe(steady).startswith("une image sur deux supprimée à intervalles réguliers")
        assert describe(unknown) != describe(steady)

    def test_the_native_1080i_hint_is_not_given_where_the_choice_is_refused(self) -> None:
        # the choice refuses the title (field_coding_problems), so the sentence cannot point to it
        found = conversion_of(video(FPS_50, None), FPS_25)
        assert found is not None
        assert describe(found, fields_possible=True) == describe(found)
        assert "1080i natif" not in describe(found)

    def test_an_interlaced_video_is_not_told_to_analyse_again(self) -> None:
        # it is left to the filter whatever the average (frame_pick), so the advice would be false
        found = conversion_of(video(FPS_50, None, ScanType.INTERLACED), FPS_25)
        assert found is not None and not found.left_to_filter
        assert frame_pick(video(FPS_50, None, ScanType.INTERLACED), FPS_25) == 1
        assert "analysez" not in describe(found)

    def test_a_variable_rate_video_is_told_its_own_way(self) -> None:
        found = conversion_of(video(FrameRate(600), hertz(37.8)), FPS_29_97)
        assert found is not None and found.kind is Kind.VARIABLE and not found.left_to_filter

    def test_the_plan_tells_it_and_does_not_choose_the_pictures(
        self, sample_project: Project
    ) -> None:
        film = analyze_film(sample_project, frame_rate=FPS_59_94, average_frame_rate=None)
        sample_project.disc.frame_rate = FPS_29_97
        plan = compile_project(sample_project)
        assert plan.titles[0].frame_pick == 1
        assert not [f for f in pre_filters(plan.titles[0], (30000, 1001)) if "select" in f]
        (warning,) = [w for w in plan.warnings if w.code == RESAMPLED]
        assert warning.title_id == film.id
        assert "laissé au filtre de cadence" in warning.message
        assert "analysez de nouveau le fichier" in warning.message
        assert "à intervalles réguliers" not in warning.message.split("analysez")[0]

    def test_the_plan_of_an_analysed_again_title_has_the_regular_choice(
        self, sample_project: Project
    ) -> None:
        film = analyze_film(sample_project, frame_rate=FPS_59_94, average_frame_rate=None)
        sample_project.disc.frame_rate = FPS_29_97
        before = compile_project(sample_project)
        assert film.media is not None and film.media.video is not None
        film.media.video.average_frame_rate = FPS_59_94  # the analysis, made again
        after = compile_project(sample_project)
        assert (before.titles[0].frame_pick, after.titles[0].frame_pick) == (1, 2)
        (warning,) = [w for w in after.warnings if w.code == RESAMPLED]
        assert "une image sur deux supprimée à intervalles réguliers" in warning.message
        assert "analysez" not in warning.message


class TestTheFieldsThatAreBuilt:
    """Fields are woven from pictures that really come at twice the rate of the disc."""

    def film(self, project: Project, rate: FrameRate, average: FrameRate | None) -> object:
        project.disc.frame_rate = FPS_25
        film = analyze_film(project, frame_rate=rate, average_frame_rate=average)
        film.deinterlace = Deinterlace.FIELDS
        return film

    def test_a_steady_video_can_have_them(self, sample_project: Project) -> None:
        film = self.film(sample_project, FPS_50, FPS_50)
        assert field_coding_problems(film, FPS_25) == []  # type: ignore[arg-type]
        assert field_coding_for(film, FPS_25) is not None  # type: ignore[arg-type]

    @pytest.mark.parametrize(
        ("rate", "average", "reason"),
        [
            (
                FPS_50,
                hertz(24.9),
                "cadence de la source irrégulière (24.900 i/s en moyenne pour 50",
            ),
            (
                FrameRate(600),
                hertz(37.8),
                "cadence de la source irrégulière (37.800 i/s en moyenne",
            ),
            (FPS_50, None, "cadence moyenne de la source inconnue (analysez de nouveau"),
        ],
    )
    def test_a_video_that_does_not_come_at_its_rate_cannot(
        self, sample_project: Project, rate: FrameRate, average: FrameRate | None, reason: str
    ) -> None:
        film = self.film(sample_project, rate, average)
        found = field_coding_problems(film, FPS_25)  # type: ignore[arg-type]
        assert len(found) == 1 and found[0].startswith(reason), found
        assert field_coding_for(film, FPS_25) is None  # type: ignore[arg-type]

    def test_a_wrong_rate_is_said_before_the_average(self, sample_project: Project) -> None:
        # 30 is not twice 25: that is the reason, whatever the average
        film = self.film(sample_project, FPS_30, None)
        found = field_coding_problems(film, FPS_25)  # type: ignore[arg-type]
        assert len(found) == 1 and found[0].startswith("source à 30.000 i/s")

    def test_the_plan_converts_it_like_any_other_title_and_says_why_not(
        self, sample_project: Project
    ) -> None:
        film = self.film(sample_project, FPS_60, hertz(29.8))
        sample_project.disc.frame_rate = FPS_29_97
        plan = compile_project(sample_project)
        assert not plan.titles[0].fields_built and plan.titles[0].field_coding is None
        assert plan.titles[0].frame_pick == 1
        codes = film_warnings(plan, film)
        assert {RESAMPLED, "title.fields_unavailable"} <= codes
        assert "title.frame_rate_interlaced" not in codes


class TestTranslated:
    @pytest.mark.usefixtures("language")
    @pytest.mark.parametrize("name", ["en", "de", "es", "it", "pl"])
    def test_what_is_said_of_a_title_whose_average_is_not_known_is_said_in_every_language(
        self, name: str
    ) -> None:
        found = conversion_of(video(FPS_59_94, None), FPS_29_97)
        assert found is not None
        assert i18n.install("fr") == "fr"
        french = describe(found)
        assert i18n.install(name) == name
        translated = describe(found)
        assert (
            translated != french
            and "{" not in translated
            and "environ est gardée" not in translated
        )
        assert "2" in translated  # the number of the picture kept is there
        note, line = resample_note(found), report_line(found)
        assert note is not None and line is not None
        assert note[1].endswith(translated) and line.endswith(translated)

    @pytest.mark.usefixtures("language")
    @pytest.mark.parametrize("name", ["en", "de", "es", "it", "pl"])
    def test_what_is_said_of_a_variable_rate_video_is_said_in_every_language(
        self, name: str, sample_project: Project
    ) -> None:
        found = conversion_of(video(FrameRate(600), hertz(37.8)), FPS_29_97)
        assert found is not None
        film = analyze_film(sample_project, frame_rate=FPS_50, average_frame_rate=hertz(24.9))
        film.deinterlace = Deinterlace.FIELDS

        def texts() -> list[str]:
            note, line = resample_note(found), report_line(found)
            assert note is not None and line is not None
            return [
                describe(found),
                note[1],
                line,
                *field_coding_problems(film, FPS_25),
                *field_coding_problems(
                    analyze_film(sample_project, frame_rate=FPS_50, average_frame_rate=None), FPS_25
                ),
            ]

        assert i18n.install("fr") == "fr"
        french = texts()
        assert i18n.install(name) == name
        translated = texts()
        assert len(translated) == len(french) == 5
        for text, original in zip(translated, french, strict=True):
            assert text != original and "{" not in text and "i/s" not in text
        assert all(not line.startswith("Cadence") for line in translated)
