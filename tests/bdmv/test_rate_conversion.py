"""What becomes of a video that is not at the rate of the disc: the table of the conversions, the
sentence that tells it, and the warning and the report line made of both.

The numbers of the table were measured with ffmpeg on a clip whose pictures are numbered (10
seconds, through the clip command of the writer: ``tests/integration/test_rate_conversion.py``
measures them again); they are written here as they were measured.
"""

from __future__ import annotations

import math

import pytest

from bdstyler import i18n
from bdstyler.bdmv.rate_conversion import (
    INTERLACED,
    RESAMPLED,
    Conversion,
    Kind,
    conversion,
    conversion_of,
    describe,
    describe_fields,
    frame_pick,
    report_line,
    resample_note,
)
from bdstyler.core.video_choices import deinterlace_option
from bdstyler.models import (
    FPS_23_976,
    FPS_24,
    FPS_25,
    FPS_29_97,
    FPS_50,
    FPS_59_94,
    Deinterlace,
    FrameRate,
    ScanType,
    VideoStreamInfo,
)

RATES = {
    "23.976": FPS_23_976,
    "24": FPS_24,
    "25": FPS_25,
    "29.97": FPS_29_97,
    "30": FrameRate(30),
    "47.952": FrameRate(48000, 1001),
    "48": FrameRate(48),
    "50": FPS_50,
    "59.94": FPS_59_94,
    "60": FrameRate(60),
    "100": FrameRate(100),
    "119.88": FrameRate(120000, 1001),
}
DISCS = ("23.976", "25", "29.97")
S, N, H, D, R = Kind.SAME, Kind.NEAR, Kind.HALF, Kind.DROP, Kind.REPEAT

#: source, disc, kind, pictures dropped or repeated a second, source pictures for each one of
#: them (``None``: not a number of pictures: a whole ratio, or none), evenly spaced, pictures
#: of the source let go by for each one kept. The measured ones (10 s of numbered pictures,
#: dropped or repeated): 25 to 23.976 10, 23.976 to 25 10, 23.976 to 29.97 60, 29.97 to 23.976
#: 60, 29.97 to 25 50, 25 to 29.97 50, 50 to 23.976 260 of 500, 50 to 29.97 200 of 500, 59.94 to
#: 25 349 of 599, 60 to 23.976 360 of 600, 100 to 25 748 of 998, 119.88 to 29.97 899 of 1199.
TABLE = [
    ("23.976", "23.976", S, 0.0, None, True, 1),
    ("23.976", "25", R, 1.024, 23, True, 1),
    ("23.976", "29.97", R, 5.994, 4, True, 1),
    ("24", "23.976", N, 0.024, None, True, 1),
    ("24", "25", R, 1.0, 24, True, 1),
    ("24", "29.97", R, 5.97, 4, True, 1),
    ("25", "23.976", D, 1.024, 24, True, 1),
    ("25", "25", S, 0.0, None, True, 1),
    ("25", "29.97", R, 4.97, 5, True, 1),
    ("29.97", "23.976", D, 5.994, 5, True, 1),
    ("29.97", "25", D, 4.97, 6, True, 1),
    ("29.97", "29.97", S, 0.0, None, True, 1),
    ("30", "23.976", D, 6.024, 5, True, 1),
    ("30", "25", D, 5.0, 6, True, 1),
    ("30", "29.97", N, 0.03, None, True, 1),
    ("47.952", "23.976", H, 23.976, 2, True, 2),
    ("47.952", "25", D, 22.952, None, False, 1),
    ("47.952", "29.97", D, 17.982, None, False, 1),
    ("48", "23.976", H, 24.024, 2, True, 2),
    ("48", "25", D, 23.0, None, False, 1),
    ("48", "29.97", D, 18.03, None, False, 1),
    ("50", "23.976", D, 26.024, None, False, 1),
    ("50", "25", H, 25.0, 2, True, 2),
    ("50", "29.97", D, 20.03, None, False, 1),
    ("59.94", "23.976", D, 35.964, None, False, 1),
    ("59.94", "25", D, 34.94, None, False, 1),
    ("59.94", "29.97", H, 29.97, 2, True, 2),
    ("60", "23.976", D, 36.024, None, False, 1),
    ("60", "25", D, 35.0, None, False, 1),
    ("60", "29.97", H, 30.03, 2, True, 2),
    ("100", "23.976", D, 76.024, None, False, 1),
    ("100", "25", D, 75.0, None, True, 4),
    ("100", "29.97", D, 70.03, None, False, 1),
    ("119.88", "23.976", D, 95.904, None, True, 5),
    ("119.88", "25", D, 94.88, None, False, 1),
    ("119.88", "29.97", D, 89.91, None, True, 4),
]


def found(source: str, disc: str) -> Conversion:
    result = conversion(RATES[source], RATES[disc])
    assert result is not None
    return result


class TestTheTable:
    def test_every_source_on_every_disc_is_in_the_table(self) -> None:
        assert {(row[0], row[1]) for row in TABLE} == {(s, d) for s in RATES for d in DISCS}
        assert len(TABLE) == len(RATES) * len(DISCS)

    @pytest.mark.parametrize(
        ("source", "disc", "kind", "per_second", "every", "regular", "pick"), TABLE
    )
    def test_what_is_done_and_how_much(
        self,
        source: str,
        disc: str,
        kind: Kind,
        per_second: float,
        every: int | None,
        regular: bool,
        pick: int,
    ) -> None:
        result = found(source, disc)
        assert (result.source, result.disc) == (RATES[source], RATES[disc])
        assert result.kind is kind
        assert result.per_second == pytest.approx(per_second, abs=0.002)
        assert result.regular is regular
        assert result.pick == pick
        if every is not None:
            assert round(result.every) == every
        if kind is Kind.SAME:
            assert result.every == math.inf

    def test_pictures_are_dropped_by_a_faster_source_and_repeated_by_a_slower_one(self) -> None:
        for source, disc, kind, *_ in TABLE:
            if kind in (D, H):
                assert found(source, disc).faster
            if kind is R:
                assert not found(source, disc).faster

    def test_the_rate_of_the_source_is_not_known(self) -> None:
        assert conversion(None, FPS_25) is None

    def test_a_rate_that_is_the_same_whatever_its_form_is_the_same(self) -> None:
        assert found("25", "25").kind is Kind.SAME
        assert conversion(FrameRate(50, 2), FPS_25).kind is Kind.SAME  # type: ignore[union-attr]
        assert conversion(FrameRate(60000, 2002), FPS_29_97).kind is Kind.SAME  # type: ignore[union-attr]

    def test_the_ratio_is_the_faster_rate_over_the_slower_whichever_is_which(self) -> None:
        assert found("50", "25").ratio == pytest.approx(2.0)
        assert found("23.976", "29.97").ratio == pytest.approx(1.25, abs=0.001)


class TestTheLimits:
    """The tolerances: 0.2% of the rate of the disc for a source that is the same for any
    practical purpose, 0.4% of a whole ratio for a source that is an exact multiple.
    """

    @staticmethod
    def kind(source: float, disc: FrameRate) -> Kind:
        # a rate that FrameRate would snap to a standard one is built as a fraction
        result = conversion(FrameRate(round(source * 100_000), 100_000), disc)
        assert result is not None
        return result.kind

    @pytest.mark.parametrize("share", [0.0019, -0.0019])
    def test_just_inside_the_near_limit(self, share: float) -> None:
        assert self.kind(25 * (1 + share), FPS_25) is Kind.NEAR

    @pytest.mark.parametrize(("share", "kind"), [(0.0021, Kind.DROP), (-0.0021, Kind.REPEAT)])
    def test_just_outside_the_near_limit(self, share: float, kind: Kind) -> None:
        assert self.kind(25 * (1 + share), FPS_25) is kind

    @pytest.mark.parametrize("share", [0.0039, -0.0039])
    def test_just_inside_the_whole_ratio_limit(self, share: float) -> None:
        result = conversion(FrameRate(round(50 * (1 + share) * 100_000), 100_000), FPS_25)
        assert result is not None and result.kind is Kind.HALF and result.pick == 2

    @pytest.mark.parametrize("share", [0.0041, -0.0041])
    def test_just_outside_the_whole_ratio_limit(self, share: float) -> None:
        result = conversion(FrameRate(round(50 * (1 + share) * 100_000), 100_000), FPS_25)
        assert result is not None and result.kind is Kind.DROP and result.pick == 1
        assert not result.regular

    def test_a_source_half_as_fast_as_the_disc_is_not_dropped_from(self) -> None:
        result = conversion(FrameRate(25, 2), FPS_25)  # 12.5 fps on a 25 disc
        assert result is not None
        assert (result.kind, result.regular, result.pick) == (Kind.REPEAT, True, 1)

    def test_up_to_one_and_a_half_the_pictures_that_go_are_spread_out(self) -> None:
        near = conversion(FrameRate(44, 1), FPS_29_97)  # 1.468
        far = conversion(FrameRate(45, 1), FPS_29_97)  # 1.5015
        assert near is not None and near.regular
        assert far is not None and not far.regular


class TestWhichPicturesAreChosenBeforeTheRateFilter:
    @staticmethod
    def video(rate: FrameRate | None, scan: ScanType = ScanType.PROGRESSIVE) -> VideoStreamInfo:
        # its pictures come at the rate its file claims
        return VideoStreamInfo(
            index=0, codec="h264", width=1920, height=1080,
            frame_rate=rate, average_frame_rate=rate, scan_type=scan,
        )  # fmt: skip

    @pytest.mark.parametrize(("source", "disc", "pick"), [(r[0], r[1], r[6]) for r in TABLE])
    def test_a_progressive_video_has_its_pick_from_the_table(
        self, source: str, disc: str, pick: int
    ) -> None:
        assert frame_pick(self.video(RATES[source]), RATES[disc]) == pick

    @pytest.mark.parametrize(("source", "disc"), [("50", "25"), ("59.94", "29.97"), ("100", "25")])
    def test_an_interlaced_video_is_left_to_the_rate_filter(self, source: str, disc: str) -> None:
        # the rate of an interlaced stream can be the one of its fields: the filter then does
        # nothing, and choosing one picture in two would halve the motion
        video = self.video(RATES[source], ScanType.INTERLACED)
        assert frame_pick(video, RATES[disc]) == 1

    def test_no_video_or_an_unknown_rate_has_no_pick(self) -> None:
        assert frame_pick(None, FPS_25) == 1
        assert frame_pick(self.video(None), FPS_25) == 1

    def test_the_conversion_of_a_video_is_the_one_of_its_rate(self) -> None:
        assert conversion_of(None, FPS_25) is None
        assert conversion_of(self.video(None), FPS_25) is None
        assert conversion_of(self.video(FPS_50), FPS_25) == found("50", "25")


class TestTheSentence:
    """What is told, with the numbers and the right verb."""

    @pytest.mark.parametrize(
        ("source", "disc", "words"),
        [
            ("25", "23.976", ("images supprimées", "1 par seconde", "une sur 24")),
            ("29.97", "23.976", ("images supprimées", "6 par seconde", "une sur 5")),
            ("29.97", "25", ("images supprimées", "5 par seconde", "une sur 6")),
            ("23.976", "25", ("images dupliquées", "1 par seconde", "une sur 23")),
            ("23.976", "29.97", ("images dupliquées", "6 par seconde", "une sur 4")),
            ("25", "29.97", ("images dupliquées", "5 par seconde", "une sur 5")),
        ],
    )
    def test_one_picture_in_some_goes_or_comes_twice(
        self, source: str, disc: str, words: tuple[str, ...]
    ) -> None:
        text = describe(found(source, disc))
        assert all(word in text for word in words), text
        assert "saccade" not in text  # evenly spaced: a slight jerk, not a judder

    @pytest.mark.parametrize(
        ("source", "disc", "verb", "seconds"),
        [("24", "23.976", "supprimée", "42"), ("30", "29.97", "supprimée", "33")],
    )
    def test_a_source_close_to_the_disc_loses_a_picture_in_some_seconds(
        self, source: str, disc: str, verb: str, seconds: str
    ) -> None:
        text = describe(found(source, disc))
        assert text == f"une image {verb} toutes les {seconds} s environ, imperceptible."

    def test_a_slower_source_close_to_the_disc_repeats_a_picture_in_some_seconds(self) -> None:
        slower = conversion(FrameRate(2995, 100), FPS_29_97)  # 29.95 on 29.97
        assert slower is not None and slower.kind is Kind.NEAR and not slower.faster
        assert describe(slower).startswith("une image dupliquée toutes les ")

    @pytest.mark.parametrize(
        ("source", "disc"), [("50", "25"), ("59.94", "29.97"), ("60", "29.97")]
    )
    def test_twice_the_rate_loses_one_picture_in_two(self, source: str, disc: str) -> None:
        text = describe(found(source, disc))
        assert text.startswith("une image sur deux supprimée à intervalles réguliers")
        assert "la moitié des positions du mouvement" in text

    @pytest.mark.parametrize(
        ("source", "disc", "low", "high"),
        [
            ("59.94", "25", 2, 3),
            ("60", "23.976", 2, 3),
            ("50", "29.97", 1, 2),
            ("100", "29.97", 3, 4),
        ],
    )
    def test_the_steps_that_alternate_are_told_with_their_sizes(
        self, source: str, disc: str, low: int, high: int
    ) -> None:
        text = describe(found(source, disc))
        assert f"tantôt de {low} tantôt de {high} images de la source" in text
        assert "saccade visible" in text and "images supprimées" in text

    @pytest.mark.parametrize(("source", "disc", "pick"), [("100", "25", 4), ("119.88", "29.97", 4)])
    def test_a_whole_multiple_keeps_one_picture_in_n(
        self, source: str, disc: str, pick: int
    ) -> None:
        text = describe(found(source, disc))
        assert text == (
            f"une image de la source sur {pick} seulement est gardée, à intervalles réguliers."
        )

    def test_a_source_slower_by_a_whole_ratio_shows_each_picture_that_many_times(self) -> None:
        text = describe(conversion(FrameRate(15), FPS_29_97))  # type: ignore[arg-type]
        assert text == "chaque image de la source est affichée 2 fois."

    def test_a_slower_source_at_an_uneven_ratio_is_told_with_its_sizes(self) -> None:
        text = describe(conversion(FrameRate(15), FPS_25))  # type: ignore[arg-type]
        assert (
            "images dupliquées" in text and "certaines affichées 1 fois et d'autres 2 fois" in text
        )
        assert "saccade visible" in text

    def test_there_is_a_sentence_for_every_kind_that_converts(self) -> None:
        kinds = {row[2] for row in TABLE}
        # a variable-rate video is not a pair of rates: tests/bdmv/test_rate_timing.py
        assert kinds == set(Kind) - {Kind.VARIABLE}
        for source, disc, kind, *_ in TABLE:
            if kind is Kind.SAME:
                continue
            text = describe(found(source, disc))
            assert text and text[0].islower() and text.endswith(".") and "{" not in text

    def test_nothing_is_told_of_a_video_at_the_rate_of_the_disc(self) -> None:
        with pytest.raises(ValueError, match="not converted"):
            describe(found("25", "25"))

    @pytest.mark.parametrize(
        ("number", "text"),
        [(1.024, "1"), (5.994, "6"), (34.94, "34.9"), (36.024, "36"), (4.97, "5")],
    )
    def test_the_numbers_have_at_most_one_decimal(self, number: float, text: str) -> None:
        result = Conversion(FPS_59_94, FPS_25, Kind.DROP, number, 1.7, False, 1)
        assert f"au rythme de {text} par seconde" in describe(result)


class TestTheWarningAndTheReportLine:
    def test_the_warning_has_its_code_and_names_both_rates_and_the_sentence(self) -> None:
        note = resample_note(found("25", "23.976"))
        assert note == (
            "title.frame_rate_resampled",
            "25 i/s convertis en 23.976 i/s pour le disque : " + describe(found("25", "23.976")),
        )
        assert RESAMPLED == "title.frame_rate_resampled"

    def test_the_report_line_says_the_same_thing_after_the_name_of_the_row(self) -> None:
        line = report_line(found("59.94", "25"))
        assert line == (
            "Cadence : 59.94 i/s convertis en 25 i/s pour le disque — "
            + describe(found("59.94", "25"))
        )

    @pytest.mark.parametrize("builder", [resample_note, report_line])
    def test_there_is_nothing_to_say_when_nothing_is_converted(self, builder: object) -> None:
        assert callable(builder)
        assert builder(None) is None
        assert builder(found("25", "25")) is None

    def test_a_rate_close_to_the_disc_is_still_said(self) -> None:
        note = resample_note(found("24", "23.976"))
        assert note is not None and note[1].startswith("24 i/s convertis en 23.976 i/s")
        assert "imperceptible" in note[1]

    @pytest.mark.usefixtures("language")
    @pytest.mark.parametrize("name", ["en", "de", "es", "it", "pl"])
    def test_the_texts_are_translated(self, name: str) -> None:
        rows = [
            ("25", "23.976"), ("24", "23.976"), ("30", "29.97"), ("50", "25"), ("59.94", "25"),
            ("100", "25"), ("23.976", "25"), ("119.88", "29.97"),
        ]  # fmt: skip
        found_all = [found(source, disc) for source, disc in rows]
        found_all += [conversion(FrameRate(15), FPS_29_97), conversion(FrameRate(15), FPS_25)]  # type: ignore[list-item]

        def texts() -> list[str]:
            lines: list[str] = []
            for each in found_all:
                note, line = resample_note(each), report_line(each)
                assert note is not None and line is not None
                lines += [note[1], line]
            return lines

        assert i18n.install("fr") == "fr"
        french = texts()
        assert i18n.install(name) == name
        translated = texts()
        for text, original in zip(translated, french, strict=True):
            assert text != original and "{" not in text and "i/s" not in text
        # the row of the report is not called "Cadence" any more, nor a picture "image" in English
        assert all(not line.startswith("Cadence") for line in translated[1::2])


class TestTheFieldsThatAreBuilt:
    """A source at twice the rate of a disc that has fields can have them made of its pictures:
    the sentence that says it, the warning and the line of the report made of it.
    """

    HINT = "Le choix « 1080i natif (expérimental) » du titre garde tout le mouvement."

    @pytest.mark.parametrize(
        ("source", "disc", "positions"),
        [("50", "25", "50"), ("59.94", "29.97", "59.94"), ("60", "29.97", "59.94")],
    )
    def test_the_sentence_says_the_positions_of_the_motion_that_the_disc_shows(
        self, source: str, disc: str, positions: str
    ) -> None:
        sentence = describe_fields(found(source, disc))
        assert sentence == (
            f"vraies trames, 1080i : {positions} positions de mouvement par seconde, la trame du "
            "haut en premier ; expérimental, non essayé sur une platine."
        )
        # none of what the plain conversion says: pictures are not dropped
        assert "supprim" not in sentence

    @pytest.mark.parametrize(
        ("source", "disc"),
        [
            ("25", "25"),
            ("24", "23.976"),
            ("29.97", "25"),
            ("100", "25"),
            ("25", "50"),
            ("23.976", "25"),
        ],
    )
    def test_only_a_source_at_twice_the_rate_has_its_fields_built(
        self, source: str, disc: str
    ) -> None:
        with pytest.raises(ValueError, match="twice"):
            describe_fields(found(source, disc))

    def test_the_warning_has_its_own_code_and_the_numbers_of_the_rates(self) -> None:
        note = resample_note(found("59.94", "29.97"), fields=True)
        assert note == (
            "title.frame_rate_interlaced",
            "59.94 i/s convertis en 29.97 i/s pour le disque : "
            + describe_fields(found("59.94", "29.97")),
        )
        assert INTERLACED == "title.frame_rate_interlaced" != RESAMPLED

    def test_the_report_line_says_the_same_thing_after_the_name_of_the_row(self) -> None:
        line = report_line(found("50", "25"), fields=True)
        assert line == (
            "Cadence : 50 i/s convertis en 25 i/s pour le disque — "
            + describe_fields(found("50", "25"))
        )

    @pytest.mark.parametrize("builder", [resample_note, report_line])
    def test_there_is_nothing_to_say_without_a_conversion(self, builder: object) -> None:
        assert callable(builder)
        assert builder(None, fields=True) is None
        assert builder(found("25", "25"), fields=True) is None

    def test_the_plain_conversion_of_a_source_at_twice_the_rate_points_to_the_choice_if_it_can(
        self,
    ) -> None:
        half = found("50", "25")
        assert describe(half, fields_possible=True) == describe(half) + " " + self.HINT
        assert describe(half).endswith("est perdue.")  # not said when the choice is not possible
        note = resample_note(half, fields_possible=True)
        assert note is not None and note[0] == RESAMPLED and note[1].endswith(self.HINT)
        line = report_line(half, fields_possible=True)
        assert line is not None and line.endswith(self.HINT)

    @pytest.mark.parametrize(
        ("source", "disc"),
        [("100", "25"), ("59.94", "25"), ("29.97", "25"), ("24", "23.976"), ("23.976", "25")],
    )
    def test_every_other_conversion_says_nothing_of_it(self, source: str, disc: str) -> None:
        # a source that is not at twice the rate of the disc cannot have its fields built
        each = found(source, disc)
        assert describe(each, fields_possible=True) == describe(each)

    @pytest.mark.usefixtures("language")
    @pytest.mark.parametrize("name", ["en", "de", "es", "it", "pl"])
    def test_the_texts_are_translated(self, name: str) -> None:
        half = found("50", "25")

        def texts() -> list[str]:
            note, line = resample_note(half, fields=True), report_line(half, fields=True)
            hinted = resample_note(half, fields_possible=True)
            assert note is not None and line is not None and hinted is not None
            # the sentences themselves, not only the rows around them
            fields, hint = describe_fields(half), describe(half, fields_possible=True)
            return [note[1], line, hinted[1], fields, hint]

        assert i18n.install("fr") == "fr"
        french = texts()
        assert i18n.install(name) == name
        for text, original in zip(texts(), french, strict=True):
            assert text != original and "{" not in text and "i/s" not in text

    @pytest.mark.usefixtures("language")
    @pytest.mark.parametrize("name", ["en", "de", "es", "it", "pl"])
    def test_the_hint_names_the_choice_as_it_is_shown_in_the_language(self, name: str) -> None:
        # the sentence points to a choice: it must be the name the title window shows
        assert i18n.install(name) == name
        half = found("50", "25")
        assert deinterlace_option(Deinterlace.FIELDS).name in describe(half, fields_possible=True)
        for sentence in (describe_fields(half), describe(half, fields_possible=True)):
            for word in ("trames", "vraies", "mouvement", "expérimental", "platine"):
                assert word not in sentence, (name, word)
