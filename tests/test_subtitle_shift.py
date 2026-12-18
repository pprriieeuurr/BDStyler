"""The time offset of the cues of a subtitle track: what moves, what goes, what is counted."""

from __future__ import annotations

import itertools
import random

import pytest

from bdstyler.subtitle_shift import Shifted, shifted
from bdstyler.subtitles import Cue, Span, screens


def cue(start: float, end: float, text: str = "x", alignment: int = 2) -> Cue:
    return Cue(start, end, tuple((Span(line),) for line in text.split("\n")), alignment=alignment)


def times(cues: tuple[Cue, ...]) -> list[tuple[float, float]]:
    return [(each.start, each.end) for each in cues]


class TestNoShift:
    def test_a_shift_of_zero_gives_the_very_cues_it_was_given(self) -> None:
        cues = [cue(1, 2, "a"), cue(3, 4, "b")]
        result = shifted(cues, 0)
        assert all(a is b for a, b in zip(result.cues, cues, strict=True))
        assert len(result.cues) == 2
        assert (result.before_start, result.after_end, result.lost) == (0, 0, 0)

    def test_it_counts_nothing_even_for_cues_that_are_outside_the_video(self) -> None:
        """A file with cues past the end of the video is no reason to say anything: the shift
        did not put them there."""
        cues = [cue(-5, -1), cue(1, 2), cue(100, 110)]
        result = shifted(cues, 0, duration=50)
        assert list(result.cues) == cues
        assert result.lost == 0

    def test_a_negative_zero_is_no_shift_either(self) -> None:
        cues = [cue(1, 2)]
        assert shifted(cues, -0.0).cues[0] is cues[0]

    def test_it_takes_any_iterable_once(self) -> None:
        result = shifted((each for each in [cue(1, 2), cue(3, 4)]), 0)
        assert times(result.cues) == [(1, 2), (3, 4)]


class TestMoving:
    def test_a_positive_shift_delays_start_and_end_together(self) -> None:
        result = shifted([cue(1, 2.5, "a"), cue(10, 11, "b")], 1.5)
        assert times(result.cues) == [(2.5, 4.0), (11.5, 12.5)]

    def test_a_negative_shift_advances_them(self) -> None:
        result = shifted([cue(3, 4.25), cue(10, 11)], -1)
        assert times(result.cues) == [(2, 3.25), (9, 10)]

    def test_the_text_and_the_alignment_are_those_of_the_cue(self) -> None:
        original = cue(1, 2, "deux\nlignes", alignment=8)
        moved = shifted([original], 0.5).cues[0]
        assert (moved.lines, moved.alignment) == (original.lines, original.alignment)

    def test_the_cues_given_are_not_changed(self) -> None:
        original = cue(1, 2)
        shifted([original], 4.0)
        assert (original.start, original.end) == (1, 2)

    def test_the_order_is_kept(self) -> None:
        cues = [cue(5, 6, "a"), cue(1, 2, "b"), cue(3, 4, "c")]
        assert [each.text for each in shifted(cues, 2).cues] == ["a", "b", "c"]

    def test_cues_that_touch_still_touch_whatever_the_shift(self) -> None:
        """The same float is added to an end and to the start that equals it: they stay equal, so
        a text that is replaced by the next one does not flicker."""
        cues = [cue(0, 1, "a"), cue(1, 2, "b"), cue(2, 3, "c")]
        for seconds in (0.3, -0.1, 0.1, 1.7, 0.0001, -0.7):
            moved = shifted(cues, seconds).cues
            assert [moved[k].end == moved[k + 1].start for k in range(2)] == [True, True]


class TestBeforeTheStart:
    def test_a_cue_that_ends_at_zero_is_gone_and_counted(self) -> None:
        result = shifted([cue(1, 2, "gone"), cue(3, 4, "kept")], -2)
        assert [each.text for each in result.cues] == ["kept"]
        assert (result.before_start, result.after_end) == (1, 0)

    def test_a_cue_that_ends_a_little_after_zero_stays(self) -> None:
        result = shifted([cue(1, 2.001)], -2)
        assert result.before_start == 0
        assert times(result.cues) == [pytest.approx((-1, 0.001))]

    def test_a_cue_that_starts_before_zero_keeps_its_negative_start_for_screens_to_clamp(
        self,
    ) -> None:
        result = shifted([cue(1, 3, "straddles")], -2)
        assert times(result.cues) == [(-1, 1)]
        shots = screens(result.cues)
        assert [(shot.start, shot.end) for shot in shots] == [(0.0, 1.0)]

    def test_what_a_negative_shift_takes_is_counted_in_both_places(self) -> None:
        result = shifted([cue(0.5, 1), cue(1, 1.5), cue(5, 6)], -2)
        assert result.before_start == 2
        assert result.lost == 2
        assert len(result.cues) == 1

    def test_a_positive_shift_never_loses_a_cue_before_the_start(self) -> None:
        result = shifted([cue(0, 1), cue(1, 2)], 5)
        assert result.before_start == 0
        assert len(result.cues) == 2


class TestAfterTheEnd:
    def test_a_cue_pushed_to_the_end_of_the_video_is_gone_and_counted(self) -> None:
        result = shifted([cue(9, 9.5, "gone"), cue(1, 2, "kept")], 1, duration=10)
        assert [each.text for each in result.cues] == ["kept"]
        assert (result.before_start, result.after_end) == (0, 1)

    def test_a_cue_pushed_to_just_before_the_end_stays(self) -> None:
        result = shifted([cue(8, 8.5)], 1.9, duration=10)
        assert result.after_end == 0
        assert len(result.cues) == 1

    def test_a_cue_that_only_ends_after_the_end_is_left_for_screens_to_cut(self) -> None:
        result = shifted([cue(8, 9)], 1.5, duration=10)
        assert result.after_end == 0
        assert times(result.cues) == [(9.5, 10.5)]
        assert [(s.start, s.end) for s in screens(result.cues, duration=10)] == [(9.5, 10)]

    def test_a_cue_that_was_already_past_the_end_is_not_the_shifts_doing(self) -> None:
        result = shifted([cue(100, 110)], 1, duration=50)
        assert result.after_end == 0
        assert times(result.cues) == [(101, 111)]  # screens drops it, silently, as it always did

    def test_without_the_end_of_the_video_nothing_is_counted_past_it(self) -> None:
        result = shifted([cue(9, 9.5)], 1000, duration=None)
        assert result.after_end == 0
        assert len(result.cues) == 1

    def test_a_negative_shift_counts_nothing_past_the_end(self) -> None:
        result = shifted([cue(100, 110)], -1, duration=50)
        assert result.after_end == 0


class TestTheCountsAdd:
    @pytest.mark.parametrize("seed", range(12))
    def test_the_cues_kept_and_those_counted_are_the_cues_given(self, seed: int) -> None:
        rng = random.Random(seed)
        cues = []
        for _ in range(rng.randint(0, 40)):
            start = rng.uniform(-5, 60)
            cues.append(cue(start, start + rng.uniform(0.1, 8)))
        seconds = rng.choice([0, 0, rng.uniform(-30, 30), rng.randint(-10, 10)])
        duration = rng.choice([None, 40.0, 55.5])
        result = shifted(cues, seconds, duration=duration)
        assert len(result.cues) + result.before_start + result.after_end == len(cues)
        assert result.lost == result.before_start + result.after_end
        if seconds == 0:
            assert result.lost == 0

    @pytest.mark.parametrize("seed", range(12))
    def test_what_is_kept_has_the_same_lengths_and_the_same_gaps(self, seed: int) -> None:
        rng = random.Random(100 + seed)
        cues = [
            cue(t, t + rng.uniform(0.2, 3)) for t in sorted(rng.uniform(0, 100) for _ in range(30))
        ]
        seconds = rng.uniform(-3, 3)
        result = shifted(cues, seconds)
        kept = [each for each in cues if each.end + seconds > 0]
        assert len(result.cues) == len(kept)
        for before, after in zip(kept, result.cues, strict=True):
            assert after.end - after.start == pytest.approx(before.end - before.start)
            assert after.start - before.start == pytest.approx(seconds)
        for (a, b), (c, d) in zip(
            itertools.pairwise(kept), itertools.pairwise(result.cues), strict=True
        ):
            assert d.start - c.end == pytest.approx(b.start - a.end)

    def test_two_shifts_make_one_when_nothing_is_lost(self) -> None:
        cues = [cue(10, 12), cue(20, 21.5)]
        once = shifted(shifted(cues, 1.25).cues, 2.5)
        both = shifted(cues, 3.75)
        assert [t for pair in times(once.cues) for t in pair] == pytest.approx(
            [t for pair in times(both.cues) for t in pair]
        )


def test_a_shifted_result_is_what_it_says() -> None:
    result = Shifted((), before_start=2, after_end=3)
    assert result.lost == 5
