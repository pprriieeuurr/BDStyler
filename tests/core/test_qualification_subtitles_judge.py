"""The judge of the pictures of the subtitles of a disc made with ``--subtitle-look``, on the
pictures that the writer makes and on pictures made up for each threshold.

The judge is shown to pass the pictures that the look makes and to fail those of the default look,
each check on its own: the pictures are drawn by the renderer without Qt (the bundled fonts: the
same letters on every machine), written by ``write_pgs`` and read back by ``bdmvkit.pgs.decode``,
as the tool reads them from a clip. The project and the numbers of the judge are in
``test_qualification_subtitles.py``.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pytest

from bdstyler.core import qualification as q
from bdstyler.core import qualification_subtitles as looks
from bdstyler.models import (
    DiscSettings,
    SubtitleColor,
    SubtitleMargin,
    SubtitleOutline,
    SubtitleSize,
    SubtitleTrack,
)
from bdstyler.subtitles import parse_srt, screens

from .qualification_subtitles_support import (
    FRAME,
    LOW,
    YELLOW_LARGE,
    Studio,
    looks_disc,
    reading,
    shot,
)


@pytest.fixture(scope="module")
def studio(bundled_fonts: Path) -> Studio:
    return Studio(bundled_fonts)


def judged(
    studio: Studio, key: str, disc: DiscSettings, english: SubtitleTrack | None = None
) -> list[looks.Verdict]:
    return looks.judge(*studio.tracks(disc, english), looks.look_of(key))


def failed(verdicts: list[looks.Verdict]) -> list[str]:
    """What failed, by the first words of its name: box, outline, margin, colour, larger, DE."""
    heads = ("a box", "the thick", "the margin", "track 1 white", "track 2 larger", "movie DE")
    return [
        next(head for head in heads if head in verdict.name)
        for verdict in verdicts
        if not verdict.ok
    ]


class TestTheJudgeOnTheLookOfTheDisc:
    @pytest.mark.parametrize("key", ["low", "high"])
    def test_the_pictures_that_the_look_makes_pass_every_check(
        self, studio: Studio, key: str
    ) -> None:
        verdicts = judged(studio, key, looks_disc(key), YELLOW_LARGE)
        assert [v for v in verdicts if not v.ok] == []
        assert len(verdicts) == 6

    @pytest.mark.parametrize("key", ["low", "high"])
    def test_the_pictures_of_the_default_look_fail_the_five_things_that_the_look_changes(
        self, studio: Studio, key: str
    ) -> None:
        verdicts = judged(studio, key, DiscSettings())
        assert failed(verdicts) == [
            "a box", "the thick", "the margin", "track 1 white", "track 2 larger",
        ]  # fmt: skip
        assert verdicts[-1].ok  # the German track is as it was made on any disc

    def test_each_failure_says_what_was_measured(self, studio: Studio) -> None:
        verdicts = judged(studio, "low", DiscSettings())
        details = [v.detail for v in verdicts]
        assert re.fullmatch(r"FR [\d.]+( to [\d.]+)? %; EN [\d.]+( to [\d.]+)? %", details[0])
        assert re.fullmatch(r"FR 1\.\d\d; EN 1\.\d\d", details[1]), details[1]
        assert re.fullmatch(r"FR bottom \d+ to \d+ px; FR top \d+ px; EN bottom \d+ px", details[2])
        assert details[3] == "track 1 Cb 128, track 2 Cb 128"
        assert re.fullmatch(r"a line is \d+ px against \d+ px: 0\.\d\d times", details[4])

    def test_the_margin_of_the_other_disc_fails_the_margin_and_nothing_else(
        self, studio: Studio
    ) -> None:
        assert failed(judged(studio, "high", looks_disc("low"), YELLOW_LARGE)) == ["the margin"]
        assert failed(judged(studio, "low", looks_disc("high"), YELLOW_LARGE)) == ["the margin"]

    def test_the_usual_margin_with_everything_else_fails_the_margin_alone(
        self, studio: Studio
    ) -> None:
        disc = looks_disc("low", subtitle_margin=SubtitleMargin.NORMAL)
        assert failed(judged(studio, "low", disc, YELLOW_LARGE)) == ["the margin"]
        verdict = judged(studio, "low", disc, YELLOW_LARGE)[2]
        assert "FR bottom 72 px" in verdict.detail and "EN bottom 72 px" in verdict.detail

    def test_without_the_box_the_box_check_fails_alone(self, studio: Studio) -> None:
        # the margin of a text with no box is the text's, which the box check does not look at
        disc = looks_disc("low", subtitle_box=False)
        assert "a box" in failed(judged(studio, "low", disc, YELLOW_LARGE))
        assert "the thick" not in failed(judged(studio, "low", disc, YELLOW_LARGE))

    def test_with_the_usual_outline_the_outline_check_fails_alone(self, studio: Studio) -> None:
        disc = looks_disc("low", subtitle_outline=SubtitleOutline.NORMAL)
        assert failed(judged(studio, "low", disc, YELLOW_LARGE)) == ["the thick"]
        thin = looks_disc("low", subtitle_outline=SubtitleOutline.THIN)
        assert failed(judged(studio, "low", thin, YELLOW_LARGE)) == ["the thick"]

    def test_a_track_that_is_not_yellow_fails_the_colour_alone(self, studio: Studio) -> None:
        large = SubtitleTrack(size=SubtitleSize.LARGE)
        assert failed(judged(studio, "low", looks_disc("low"), large)) == ["track 1 white"]

    def test_a_track_that_is_not_larger_fails_the_size_alone(self, studio: Studio) -> None:
        yellow = SubtitleTrack(color=SubtitleColor.YELLOW)
        assert failed(judged(studio, "low", looks_disc("low"), yellow)) == ["track 2 larger"]

    def test_a_first_track_that_is_yellow_too_fails_the_colour(self, studio: Studio) -> None:
        disc = looks_disc("low", subtitle_color=SubtitleColor.YELLOW)
        assert "track 1 white" in failed(judged(studio, "low", disc, YELLOW_LARGE))

    def test_a_german_track_drawn_again_with_the_look_fails_that_it_was_kept(
        self, studio: Studio
    ) -> None:
        fr, en, _ = studio.tracks(looks_disc("low"), YELLOW_LARGE)
        redrawn = studio.track("DE", looks_disc("low"), YELLOW_LARGE)
        verdicts = looks.judge(fr, en, redrawn, looks.look_of("low"))
        assert failed(verdicts) == ["movie DE"]
        assert "no picture" not in verdicts[-1].detail and "Cb 24" in verdicts[-1].detail

    def test_the_cues_of_the_full_disc_pass_too(self, bundled_fonts: Path) -> None:
        """The overlap, the bold, the accents and the italics of the 24 cues of the real disc."""
        full = Studio(bundled_fonts, q.FULL)
        french = full.track("FR", looks_disc("low"))
        cues = len(screens(parse_srt(q.film_subtitles_fr(q.FULL)).cues))
        assert len(french.shots) == cues > 24 and max(s.box for s in french.shots) < 0.8
        verdict = looks.judge(french, french, full.track("DE", DiscSettings()),
                              looks.look_of("low"))[0]  # fmt: skip
        assert verdict.ok, verdict.detail


class TestWhatTheMeasuresAreOnTheRealPictures:
    """The numbers that the thresholds were set from, measured again: the check that a threshold
    sits between the two looks, with room on both sides (the pictures of the three sizes)."""

    def test_the_box_share_is_far_from_the_threshold_on_both_sides(self, studio: Studio) -> None:
        with_box = studio.track("FR", looks_disc("low"))
        without = studio.track("FR", DiscSettings())
        assert min(s.box for s in with_box.shots) >= 2 * looks.BOXED
        assert max(s.box for s in without.shots) <= looks.UNBOXED / 5

    def test_the_outline_ratio_is_between_the_usual_and_the_thick_with_room(
        self, studio: Studio
    ) -> None:
        usual = studio.track("FR", DiscSettings())
        thick = studio.track("FR", looks_disc("low"))
        assert looks._ratio(usual) < looks.THICK / 1.3
        assert looks._ratio(thick) > looks.THICK * 1.3

    @pytest.mark.parametrize("size", list(SubtitleSize))
    def test_the_ratio_does_not_depend_on_the_size_of_the_letters(
        self, studio: Studio, size: SubtitleSize
    ) -> None:
        sized = SubtitleTrack(size=size)
        usual = looks._ratio(studio.track("EN", DiscSettings(), sized))
        thick = looks._ratio(studio.track("EN", looks_disc("low"), sized))
        assert usual < looks.THICK < thick

    def test_a_line_of_the_large_track_is_taller_than_the_threshold_asks(
        self, studio: Studio
    ) -> None:
        fr, en, _ = studio.tracks(looks_disc("low"), YELLOW_LARGE)
        ratio = min(s.height for s in en.shots) / min(s.height for s in fr.shots)
        assert ratio > looks.LARGER * 1.05

    def test_the_box_edge_is_at_the_margin_on_every_picture(self, studio: Studio) -> None:
        for key in looks.KEYS:
            fr, en, _ = studio.tracks(looks_disc(key), YELLOW_LARGE)
            gap = looks.look_of(key).gap
            for track in (fr, en):
                bottom, top = looks._edges(track, FRAME[1])
                assert {*bottom, *top} <= {gap - 1, gap, gap + 1}, (key, bottom, top)
            assert looks._edges(fr, FRAME[1])[1], "the French track has a picture at the top"


class TestTheBoxThreshold:
    def test_a_track_boxed_at_the_threshold_passes_and_just_under_it_fails(self) -> None:
        at = reading(shot(box=looks.BOXED))
        under = reading(shot(box=looks.BOXED - 0.001))
        assert looks._boxes({"FR": at}).ok and not looks._boxes({"FR": under}).ok

    def test_one_picture_without_a_box_fails_the_track(self) -> None:
        mixed = reading(shot(), shot(box=0.0), shot())
        verdict = looks._boxes({"FR": mixed, "EN": reading(shot())})
        assert not verdict.ok and verdict.detail == "FR 0.0 to 60.0 %; EN 60.0 %"

    def test_a_track_without_a_picture_fails_and_says_so(self) -> None:
        verdict = looks._boxes({"FR": reading(shot()), "EN": reading()})
        assert not verdict.ok and verdict.detail.endswith("EN: no picture")

    def test_what_counts_as_a_box_is_never_what_counts_as_none(self) -> None:
        assert looks.UNBOXED < looks.BOXED
        assert not looks._kept(reading(shot(box=looks.BOXED, black=1000))).ok
        assert not looks._boxes({"FR": reading(shot(box=looks.UNBOXED))}).ok

    def test_the_german_track_is_unboxed_up_to_the_other_threshold(self) -> None:
        assert looks._kept(reading(shot(box=looks.UNBOXED, black=1000))).ok
        assert not looks._kept(reading(shot(box=looks.UNBOXED + 0.001, black=1000))).ok


class TestTheOutlineThreshold:
    def test_a_ratio_at_the_threshold_passes_and_under_it_fails(self) -> None:
        light = 1000
        at = reading(shot(black=round(looks.THICK * light), light=light))
        under = reading(shot(black=round(looks.THICK * light) - 1, light=light))
        assert looks._outlines({"FR": at}).ok and not looks._outlines({"FR": under}).ok

    def test_one_track_with_the_usual_outline_fails_the_check_of_both(self) -> None:
        thick, usual = reading(shot(black=2200)), reading(shot(black=1000))
        assert looks._outlines({"FR": thick, "EN": thick}).ok
        assert not looks._outlines({"FR": thick, "EN": usual}).ok
        assert not looks._outlines({"FR": usual, "EN": thick}).ok

    def test_the_ratio_is_of_the_whole_track_and_not_of_each_picture(self) -> None:
        heavy, light = shot(black=3000, light=1000), shot(black=100, light=1000)
        assert looks._ratio(reading(heavy, light)) == 1.55
        assert looks._outlines({"FR": reading(heavy, light)}).ok

    def test_a_track_without_letters_does_not_divide_by_zero(self) -> None:
        assert looks._ratio(reading(shot(black=10, light=0))) == 10
        assert looks._ratio(reading()) == 0

    def test_the_german_track_keeps_the_usual_outline_under_the_threshold(self) -> None:
        light = 1000
        assert looks._kept(reading(shot(box=0, black=round(looks.THICK * light) - 1))).ok
        assert not looks._kept(reading(shot(box=0, black=round(looks.THICK * light)))).ok


class TestTheMarginThreshold:
    def top(self, gap: int) -> looks.Shot:
        return shot(y=gap, height=100)

    def bottom(self, gap: int) -> looks.Shot:
        return shot(y=FRAME[1] - gap - 100, height=100)

    def judge(self, found: looks.Reading, look: looks.Look = LOW, at_top: Any = ()) -> bool:
        return looks._margin({"FR": found}, look, FRAME, at_top).ok

    @pytest.mark.parametrize("delta", [-3, -1, 0, 2, 3])
    def test_the_box_within_the_tolerance_of_the_margin_passes(self, delta: int) -> None:
        assert self.judge(reading(self.bottom(LOW.gap + delta)))

    @pytest.mark.parametrize("delta", [-4, -12, 4, 12])
    def test_the_box_beyond_the_tolerance_fails(self, delta: int) -> None:
        assert looks.EDGE_TOLERANCE == 3
        assert not self.judge(reading(self.bottom(LOW.gap + delta)))

    def test_one_picture_out_of_place_fails_the_track(self) -> None:
        assert not self.judge(reading(self.bottom(60), self.bottom(60), self.bottom(72)))

    def test_the_top_is_judged_like_the_bottom_for_the_pictures_of_the_upper_half(self) -> None:
        assert self.judge(reading(self.bottom(60), self.top(60)), at_top=["FR"])
        assert not self.judge(reading(self.bottom(60), self.top(78)), at_top=["FR"])
        assert not self.judge(reading(self.bottom(78), self.top(60)), at_top=["FR"])

    def test_a_track_that_must_have_a_picture_at_the_top_fails_without_one(self) -> None:
        assert self.judge(reading(self.bottom(60)))
        found = looks._margin({"FR": reading(self.bottom(60))}, LOW, FRAME, ["FR"])
        assert not found.ok and "FR top: no picture" in found.detail

    def test_a_track_without_a_bottom_picture_fails(self) -> None:
        found = looks._margin({"EN": reading(self.top(60))}, LOW, FRAME, [])
        assert not found.ok and "EN bottom: no picture" in found.detail

    def test_a_picture_is_at_the_top_when_its_middle_is_in_the_upper_half(self) -> None:
        middle = FRAME[1] // 2
        assert looks._edges(reading(shot(y=middle - 61, height=120)), FRAME[1]) == (
            [],
            [middle - 61],
        )
        bottom = looks._edges(reading(shot(y=middle - 59, height=120)), FRAME[1])
        assert bottom == ([FRAME[1] - (middle + 61)], [])

    def test_nothing_may_be_nearer_than_the_title_safe_area_even_within_the_tolerance(self) -> None:
        deep = looks.Look("deep", SubtitleMargin.LOW, 52)  # 52 is within 3 of 52, not of the 54
        assert not self.judge(reading(self.bottom(52)), deep)
        assert self.judge(reading(self.bottom(54)), looks.Look("deep", SubtitleMargin.LOW, 54))

    def test_the_high_margin_is_judged_at_120_not_at_60(self) -> None:
        high = looks.look_of("high")
        assert self.judge(reading(self.bottom(120)), high)
        assert not self.judge(reading(self.bottom(60)), high)
        assert not self.judge(reading(self.bottom(120)), LOW)

    def test_the_name_of_the_check_says_the_margin_and_the_safe_area(self) -> None:
        found = looks._margin({"FR": reading(self.bottom(60)), "EN": reading()}, LOW, FRAME, [])
        assert "60 ±3 px" in found.name and "(low)" in found.name and "(54 px)" in found.name


class TestTheColourThresholds:
    def test_white_and_yellow_pass_and_the_wrong_way_round_fails(self) -> None:
        assert looks._colours(reading(shot(), cb=128), reading(shot(), cb=24)).ok
        assert not looks._colours(reading(shot(), cb=24), reading(shot(), cb=128)).ok
        assert not looks._colours(reading(shot(), cb=128), reading(shot(), cb=128)).ok
        assert not looks._colours(reading(shot(), cb=24), reading(shot(), cb=24)).ok

    @pytest.mark.parametrize(("cb", "white"), [(looks.WHITE_CB, True), (looks.WHITE_CB - 1, False)])
    def test_the_first_track_is_white_from_its_threshold(self, cb: int, white: bool) -> None:
        assert looks._colours(reading(shot(), cb=cb), reading(shot(), cb=24)).ok is white

    @pytest.mark.parametrize(
        ("cb", "yellow"), [(looks.YELLOW_CB, True), (looks.YELLOW_CB + 1, False)]
    )
    def test_the_second_track_is_yellow_up_to_its_threshold(self, cb: int, yellow: bool) -> None:
        assert looks._colours(reading(shot(), cb=128), reading(shot(), cb=cb)).ok is yellow

    def test_a_track_without_letters_fails_and_says_so(self) -> None:
        verdict = looks._colours(reading(shot(), cb=None), reading(shot(), cb=24))
        assert not verdict.ok and verdict.detail == "no letters read"
        assert not looks._colours(reading(shot()), reading(shot(), cb=None)).ok

    def test_the_german_track_is_white(self) -> None:
        assert looks._kept(reading(shot(box=0, black=1000), cb=128)).ok
        assert not looks._kept(reading(shot(box=0, black=1000), cb=24)).ok
        assert not looks._kept(reading(shot(box=0, black=1000), cb=None)).ok


class TestTheSizeThreshold:
    @pytest.mark.parametrize(
        ("second", "larger"), [(119, True), (108, True), (107, False), (98, False)]
    )
    def test_the_second_track_must_be_a_tenth_taller(self, second: int, larger: bool) -> None:
        first = reading(shot(height=98))
        assert looks._larger(first, reading(shot(height=second))).ok is larger

    def test_the_lowest_picture_of_each_track_is_the_line_that_counts(self) -> None:
        first = reading(shot(height=163), shot(height=98))  # a two-line one and a single line
        second = reading(shot(height=240), shot(height=119))
        assert looks._larger(first, second).ok
        assert looks._larger(first, second).detail == "a line is 119 px against 98 px: 1.21 times"

    def test_a_track_without_a_picture_fails(self) -> None:
        assert not looks._larger(reading(), reading(shot())).ok
        assert not looks._larger(reading(shot()), reading()).ok


class TestTheVerdicts:
    def test_six_checks_in_the_order_of_the_sheet(self) -> None:
        good = reading(shot(), shot(y=60, height=120))
        english = reading(shot(y=880, height=140), cb=24)
        verdicts = looks.judge(good, english, reading(shot(box=0, black=500)), LOW)
        heads = [v.name.split(":")[0] for v in verdicts]
        assert heads == ["movie FR, EN"] * 3 + ["movie"] * 2 + [
            "movie DE (track 3, a PGS track of the video)"
        ]
        assert all(isinstance(v, looks.Verdict) and isinstance(v.ok, bool) for v in verdicts)
        assert [v.ok for v in verdicts] == [True] * 6

    def test_a_name_never_changes_with_what_was_measured(self) -> None:
        a = looks.judge(reading(shot()), reading(shot()), reading(shot()), LOW)
        b = looks.judge(reading(), reading(), reading(), LOW)
        assert [v.name for v in a] == [v.name for v in b]

    def test_the_french_track_must_have_its_picture_at_the_top_and_the_english_one_need_not(
        self,
    ) -> None:
        no_top = reading(shot(), shot())
        with_top = reading(shot(), shot(y=60, height=120))
        english = reading(shot(y=880, height=140), cb=24)
        german = reading(shot(box=0, black=500))
        found = looks.judge(no_top, english, german, LOW)
        assert not found[2].ok and "FR top: no picture" in found[2].detail
        assert looks.judge(with_top, english, german, LOW)[2].ok  # English has none, and need not

    def test_nothing_read_fails_everything_and_raises_nothing(self) -> None:
        verdicts = looks.judge(reading(cb=None), reading(cb=None), reading(cb=None), LOW)
        assert [v.ok for v in verdicts] == [False] * 6
        assert verdicts[-1].detail == "no picture read"


class TestEveryCheckIsShownToBeAbleToFailOnTheWholePictures:
    """The two ways round of every check on pictures that the writer made: the ones above pass the
    default look in the German track and fail it elsewhere, and this one lists them all at once."""

    def test_a_disc_made_with_the_default_look_fails_exactly_the_look_checks(
        self, studio: Studio
    ) -> None:
        for key in looks.KEYS:
            verdicts = judged(studio, key, DiscSettings())
            assert [v.ok for v in verdicts] == [False, False, False, False, False, True]

    def test_the_look_of_the_disc_passes_them_all_for_its_own_margin_only(
        self, studio: Studio
    ) -> None:
        for made, asked in (("low", "low"), ("high", "high")):
            assert all(v.ok for v in judged(studio, asked, looks_disc(made), YELLOW_LARGE)), made
        for made, asked in (("low", "high"), ("high", "low")):
            assert not all(v.ok for v in judged(studio, asked, looks_disc(made), YELLOW_LARGE))
