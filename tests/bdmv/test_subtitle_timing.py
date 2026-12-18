"""Timing of the screens of a converted subtitle track (``bdmv/subtitle_timing.py``)."""

from __future__ import annotations

import random
from itertools import pairwise
from pathlib import Path

import pytest

from bdstyler.bdmv.pgs import MIN_GAP_S
from bdstyler.bdmv.pgs_bitmap import BitmapDisplay, quantize_bitmap, write_bitmap_pgs
from bdstyler.bdmv.subtitle_timing import (
    OPEN_END_S,
    STATED_END_MAX_S,
    Span,
    Timed,
    TimingReport,
    normalise,
    shifted_spans,
)
from bdstyler.subtitles import MIN_DISPLAY_S

from .test_pgs import block

A, B, C = "a", "b", "c"


def run(
    *spans: tuple[float, float | None, str], duration: float | None = 100.0, **options: float
) -> tuple[list[tuple[float, float, str]], TimingReport]:
    kept, report = normalise([Span(*each) for each in spans], duration=duration, **options)
    return [(each.start, each.end, each.payload) for each in kept], report


class TestEachRuleAlone:
    def test_nothing_is_nothing(self) -> None:
        assert run() == ([], TimingReport())
        assert run(duration=None) == ([], TimingReport())

    def test_spans_that_are_fine_stay_as_they_are(self) -> None:
        kept, report = run((1.0, 2.0, A), (3.0, 4.5, B))
        assert kept == [(1.0, 2.0, A), (3.0, 4.5, B)]
        assert report == TimingReport(kept=2)

    def test_the_constants_are_those_of_the_text_path_and_the_writer(self) -> None:
        assert OPEN_END_S == 10.0
        assert MIN_DISPLAY_S == MIN_GAP_S == 0.2

    def test_a_start_before_zero_is_zero(self) -> None:
        kept, report = run((-3.0, 2.0, A))
        assert kept == [(0.0, 2.0, A)]
        assert report == TimingReport(kept=1, clamped=1)

    def test_a_span_that_starts_at_or_after_the_end_of_the_video_is_cut_away(self) -> None:
        kept, report = run(
            (1.0, 2.0, A), (9.0, 12.0, B), (10.0, 12.0, C), (30.0, 31.0, A), duration=10.0
        )
        assert kept == [(1.0, 2.0, A), (9.0, 10.0, B)]  # the one that runs over is shortened
        assert report == TimingReport(kept=2, cut=2, clamped=1)

    def test_a_span_with_no_end_lasts_until_the_next_one(self) -> None:
        kept, report = run((1.0, None, A), (4.0, 5.0, B))
        assert kept == [(1.0, 4.0, A), (4.0, 5.0, B)]
        assert report == TimingReport(kept=2, clamped=1)

    def test_a_span_with_no_end_lasts_at_most_the_open_end_when_the_next_one_is_far(self) -> None:
        kept, _ = run((1.0, None, A), (100.0, 101.0, B), duration=200.0)
        assert kept == [(1.0, 1.0 + OPEN_END_S, A), (100.0, 101.0, B)]

    def test_the_last_span_with_no_end_lasts_the_open_end_or_until_the_end_of_the_video(
        self,
    ) -> None:
        assert run((5.0, None, A), duration=100.0)[0] == [(5.0, 5.0 + OPEN_END_S, A)]
        assert run((5.0, None, A), duration=None)[0] == [(5.0, 5.0 + OPEN_END_S, A)]
        assert run((5.0, None, A), duration=8.0)[0] == [(5.0, 8.0, A)]
        assert run((5.0, None, A), duration=100.0, open_end=3.0)[0] == [(5.0, 8.0, A)]

    @pytest.mark.parametrize("end", [3.0, 2.0, 0.0])
    def test_an_end_that_is_not_after_the_start_is_no_end(self, end: float) -> None:
        kept, _ = run((3.0, end, A), (6.0, 7.0, B))
        assert kept == [(3.0, 6.0, A), (6.0, 7.0, B)]

    def test_an_end_after_the_start_of_the_next_span_is_moved_to_it(self) -> None:
        kept, report = run((1.0, 5.0, A), (3.0, 6.0, B))
        assert kept == [(1.0, 3.0, A), (3.0, 6.0, B)]
        assert report == TimingReport(kept=2, clamped=1)

    def test_an_end_after_the_end_of_the_video_is_moved_to_it(self) -> None:
        kept, report = run((1.0, 15.0, A), duration=12.0)
        assert kept == [(1.0, 12.0, A)]
        assert report.clamped == 1
        assert run((1.0, 15.0, A), duration=None)[0] == [(1.0, 15.0, A)]

    @pytest.mark.parametrize(
        ("stated", "believed"),
        [
            (STATED_END_MAX_S - 0.001, True),
            (STATED_END_MAX_S, True),
            (STATED_END_MAX_S + 0.001, False),
            (745.642, False),
        ],
    )
    def test_an_end_that_is_too_far_from_the_start_is_no_end_and_is_counted(
        self, stated: float, believed: bool
    ) -> None:
        """What a decoder makes up for a subtitle that no stop command ends (745.642 s for a
        VobSub whose stop says 0xFFFF, the page time-out of a DVB page): the screen lasts until the
        next one or the open end, and the report says that an end was not believed."""
        kept, report = run((1.0, 1.0 + stated, A), (50.0, 51.0, B), duration=1000.0)
        assert kept[0] == (1.0, 1.0 + stated if believed else 1.0 + OPEN_END_S, A)
        assert report == TimingReport(
            kept=2, clamped=0 if believed else 1, shortened=0 if believed else 1
        )

    def test_a_screen_that_is_replaced_much_later_is_shortened_all_the_same(self) -> None:
        """Its end is the start of the next one, 49 s later: nothing says that it was shown that
        long (or that it was meant to be), so it is shown for the open end at most."""
        kept, report = run((1.0, 50.0, A), (50.0, 51.0, B), duration=100.0)
        assert kept == [(1.0, 1.0 + OPEN_END_S, A), (50.0, 51.0, B)]
        assert report.shortened == 1

    def test_the_longest_end_that_is_believed_is_a_choice_of_the_caller(self) -> None:
        assert run((1.0, 5.0, A), longest=3.0)[0] == [(1.0, 11.0, A)]
        assert run((1.0, 40.0, A), longest=60.0)[0] == [(1.0, 40.0, A)]

    def test_an_end_that_is_not_believed_is_counted_once_in_the_shortened_and_the_clamped(
        self,
    ) -> None:
        _, report = run((1.0, 100.0, A), (200.0, 400.0, B), duration=500.0)
        assert report == TimingReport(kept=2, clamped=2, shortened=2)

    def test_a_span_shorter_than_the_decoder_needs_is_dropped_and_one_of_exactly_that_is_kept(
        self,
    ) -> None:
        assert run((1.0, 1.19, A))[0] == []
        assert run((1.0, 1.2, A))[0] == [(1.0, 1.2, A)]  # 1.2 - 1.0 < 0.2 by a rounding error
        assert run((0.1, 0.3, A))[0] == [(0.1, 0.3, A)]
        kept, report = run((1.0, 1.1, A), (3.0, 4.0, B))
        assert kept == [(3.0, 4.0, B)]
        assert report == TimingReport(kept=1, dropped=1)

    def test_a_shorter_minimum_is_a_choice_of_the_caller(self) -> None:
        assert run((1.0, 1.1, A), min_display=0.05)[0] == [(1.0, 1.1, A)]
        assert run((1.0, 1.5, A), min_display=1.0)[0] == []

    def test_the_span_that_the_end_of_the_video_leaves_too_short_is_dropped(self) -> None:
        kept, report = run((1.0, 2.0, A), (9.9, 12.0, B), duration=10.0)
        assert kept == [(1.0, 2.0, A)]
        assert report == TimingReport(kept=1, dropped=1, clamped=1)

    def test_the_same_picture_again_straight_after_is_one_span(self) -> None:
        kept, report = run((1.0, 2.0, A), (2.1, 3.0, A))
        assert kept == [(1.0, 3.0, A)]
        assert report == TimingReport(kept=1, merged=1)

    def test_the_same_picture_after_a_pause_the_player_can_use_is_two_spans(self) -> None:
        assert run((1.0, 2.0, A), (2.2, 3.0, A))[0] == [(1.0, 2.0, A), (2.2, 3.0, A)]
        assert run((1.0, 2.0, A), (5.0, 6.0, A))[0] == [(1.0, 2.0, A), (5.0, 6.0, A)]

    def test_another_picture_straight_after_is_not_merged(self) -> None:
        assert run((1.0, 2.0, A), (2.1, 3.0, B))[0] == [(1.0, 2.0, A), (2.1, 3.0, B)]

    def test_a_chain_of_the_same_picture_is_one_span(self) -> None:
        kept, report = run((1.0, 2.0, A), (2.0, 3.0, A), (3.05, 4.0, A))
        assert kept == [(1.0, 4.0, A)]
        assert report == TimingReport(kept=1, merged=2)

    def test_a_picture_that_is_dropped_between_two_equal_ones_lets_them_merge(self) -> None:
        kept, report = run((1.0, 2.0, A), (2.0, 2.1, B), (2.1, 4.0, A))
        assert kept == [(1.0, 4.0, A)]
        assert report == TimingReport(kept=1, merged=1, dropped=1)

    def test_input_out_of_order_is_sorted_by_start(self) -> None:
        kept, _ = run((5.0, 6.0, C), (1.0, 2.0, A), (3.0, 4.0, B))
        assert [payload for _, _, payload in kept] == [A, B, C]

    def test_spans_that_start_together_keep_their_order_and_the_last_one_wins(self) -> None:
        kept, report = run((1.0, 3.0, A), (1.0, 2.0, B))
        assert kept == [(1.0, 2.0, B)]
        assert report == TimingReport(kept=1, dropped=1, clamped=1)
        assert run((1.0, 2.0, B), (1.0, 3.0, A))[0] == [(1.0, 3.0, A)]

    def test_it_works_on_any_payload(self) -> None:
        marks = [object(), object()]
        kept, _ = normalise([Span(1.0, 2.0, marks[0]), Span(3.0, 4.0, marks[1])], duration=None)
        assert [each.payload for each in kept] == marks
        assert kept[0] == Timed(1.0, 2.0, marks[0])


def spans_from(seed: int) -> tuple[list[Span[str]], float | None]:
    """A list of spans as a stream can make them: unordered, overlapping, without ends, too
    short, before 0 and beyond the end, of three pictures that repeat.
    """
    generator = random.Random(seed)
    spans = []
    for _ in range(generator.randrange(0, 25)):
        start = round(generator.uniform(-1.0, 60.0), 3)
        kind = generator.randrange(5)
        end = (
            None
            if kind == 0
            else round(start + generator.choice([-0.5, 0.05, 0.2, 1.5, 4.0, 30.0]), 3)
        )
        spans.append(Span(start, end, generator.choice([A, B, C])))
    return spans, generator.choice([None, 20.0, 45.0, 60.0])


class TestWhatIsKept:
    SEEDS = range(300)

    def test_the_counts_add_up_and_the_writer_takes_what_is_kept(self, tmp_path: Path) -> None:
        obj = quantize_bitmap(block(20, 12))
        for seed in self.SEEDS:
            spans, duration = spans_from(seed)
            kept, report = normalise(spans, duration=duration)
            assert len(spans) == report.kept + report.merged + report.dropped + report.cut, seed
            assert report.kept == len(kept), seed
            assert report.lost == report.dropped + report.cut, seed
            for each in kept:
                assert each.start >= 0 and each.end > each.start, seed
                assert duration is None or each.end <= duration + 1e-9, seed
            for earlier, later in pairwise(kept):
                assert earlier.end <= later.start + 1e-9, seed
                assert later.start - earlier.start >= MIN_GAP_S - 1e-9, seed
            write_bitmap_pgs(
                tmp_path / "piste.sup", [BitmapDisplay(each.start, each.end, obj) for each in kept]
            )  # the writer raises on anything that overlaps, is too short or too close

    def test_the_inputs_are_not_all_easy(self) -> None:
        """The random lists do make every rule act: the test above is not a walk in the park."""
        reports = [
            normalise(*spans_from(seed)[:1], duration=spans_from(seed)[1])[1] for seed in self.SEEDS
        ]
        for field in ("merged", "dropped", "cut", "clamped"):
            assert sum(getattr(report, field) for report in reports) > 100, field

    def test_normalising_what_was_normalised_changes_nothing(self) -> None:
        for seed in self.SEEDS:
            spans, duration = spans_from(seed)
            kept, _ = normalise(spans, duration=duration)
            again = [Span(each.start, each.end, each.payload) for each in kept]
            assert normalise(again, duration=duration) == (kept, TimingReport(kept=len(kept))), seed

    def test_the_same_input_always_gives_the_same_output(self) -> None:
        spans, duration = spans_from(11)
        assert normalise(spans, duration=duration) == normalise(list(spans), duration=duration)


class TestShiftedSpans:
    """The offset of a track, applied to its spans before the timing is settled."""

    def test_a_shift_of_zero_changes_nothing_and_counts_nothing(self) -> None:
        spans = [Span(1.0, 2.0, A), Span(3.0, None, B), Span(-4.0, -1.0, C)]
        moved, early = shifted_spans(spans, 0)
        assert moved == spans
        assert early == 0

    def test_a_positive_shift_delays_starts_and_ends(self) -> None:
        moved, early = shifted_spans([Span(1.0, 2.5, A), Span(4.0, None, B)], 1.5)
        assert moved == [Span(2.5, 4.0, A), Span(5.5, None, B)]
        assert early == 0

    def test_a_negative_shift_advances_them(self) -> None:
        moved, early = shifted_spans([Span(3.0, 4.0, A), Span(7.0, None, B)], -2.5)
        assert moved == [Span(0.5, 1.5, A), Span(4.5, None, B)]
        assert early == 0

    def test_a_span_that_ends_at_or_before_zero_is_removed_and_counted(self) -> None:
        moved, early = shifted_spans(
            [Span(1.0, 2.0, A), Span(1.0, 2.5, B), Span(0.5, 1.0, A), Span(3.0, 4.0, C)], -2.0
        )
        assert early == 2  # the one that ends at 0 exactly, and the one that ends before it
        assert moved == [Span(-1.0, 0.5, B), Span(1.0, 2.0, C)]

    def test_a_span_that_ends_just_after_zero_stays_and_starts_before_it(self) -> None:
        moved, early = shifted_spans([Span(1.0, 2.001, A)], -2.0)
        assert early == 0
        assert moved[0].start == pytest.approx(-1.0)
        assert moved[0].end == pytest.approx(0.001)

    def test_a_span_with_no_end_has_none_to_be_before_zero(self) -> None:
        moved, early = shifted_spans([Span(1.0, None, A)], -50.0)
        assert moved == [Span(-49.0, None, A)]
        assert early == 0

    def test_the_trap_a_span_that_ends_before_zero_is_not_made_a_screen_at_zero(self) -> None:
        """``normalise`` takes an end that is not after the start for no end: shown for ten
        seconds from 0. Taken out first, a span that the offset put before the video is lost,
        which is the truth, instead of being shown for ten seconds."""
        spans = [Span(1.0, 2.0, A), Span(30.0, 31.0, B)]
        wrong, _ = normalise([Span(-1.0, -0.5, A), spans[1]], duration=100.0)
        assert (wrong[0].start, wrong[0].end) == (0.0, OPEN_END_S)  # the trap
        moved, early = shifted_spans(spans, -10.0)
        right, report = normalise(moved, duration=100.0)
        assert early == 1
        assert [(each.start, each.end, each.payload) for each in right] == [(20.0, 21.0, B)]
        assert report == TimingReport(kept=1)

    def test_what_is_lost_counts_what_the_shift_left_before_the_video(self) -> None:
        report = TimingReport(kept=2, dropped=1, cut=3, early=4)
        assert report.lost == 8
        assert TimingReport(kept=2, dropped=1, cut=3).lost == 4

    def test_normalise_never_says_anything_of_the_offset(self) -> None:
        _, report = normalise([Span(1.0, 2.0, A)], duration=None)
        assert report.early == 0

    @pytest.mark.parametrize("seed", range(60))
    def test_the_counts_of_a_shifted_list_add_up(self, seed: int) -> None:
        spans, duration = spans_from(seed)
        seconds = random.Random(seed).choice([0.0, -3.7, 2.2, -0.4, 12.0, -25.0])
        moved, early = shifted_spans(spans, seconds)
        assert len(moved) + early == len(spans)
        kept, report = normalise(moved, duration=duration)
        assert len(moved) == report.kept + report.merged + report.dropped + report.cut
        total = TimingReport(
            kept=report.kept,
            merged=report.merged,
            dropped=report.dropped,
            cut=report.cut,
            early=early,
        )
        assert total.lost == report.lost + early
        if seconds == 0:
            assert early == 0
        for each in kept:
            assert each.end > each.start >= 0
