"""Chapters from the instants that a detection found: merged, capped, always from 0."""

from __future__ import annotations

import itertools
import random
from collections.abc import Iterable, Iterator, Sequence

import pytest

from bdstyler import i18n
from bdstyler.core.chapters import MAX_CHAPTERS, chapters_from_marks
from bdstyler.models import Chapter

SECOND = 1000
MINUTE = 60 * SECOND
HOUR = 60 * MINUTE


def times(chapters: Sequence[Chapter]) -> list[int]:
    return [chapter.time_ms for chapter in chapters]


def spacings(chapters: Sequence[Chapter]) -> list[int]:
    instants = times(chapters)
    return [after - before for before, after in itertools.pairwise(instants)]


class TestMarks:
    def test_no_mark_gives_the_first_chapter_only(self) -> None:
        assert chapters_from_marks([], HOUR, min_gap_ms=2 * MINUTE) == [
            Chapter(time_ms=0, name="Chapitre 1")
        ]

    def test_the_list_starts_at_zero_whatever_the_marks(self) -> None:
        chapters = chapters_from_marks([5 * MINUTE, 20 * MINUTE], HOUR, min_gap_ms=2 * MINUTE)
        assert times(chapters) == [0, 5 * MINUTE, 20 * MINUTE]

    def test_a_mark_at_zero_does_not_duplicate_the_first_chapter(self) -> None:
        chapters = chapters_from_marks([0, 5 * MINUTE], HOUR, min_gap_ms=2 * MINUTE)
        assert times(chapters) == [0, 5 * MINUTE]

    @pytest.mark.parametrize(
        "dropped",
        [-5 * MINUTE, -1, 0, HOUR, HOUR + 1, 3 * HOUR],
        ids=["negative", "-1 ms", "0", "the end", "after the end by 1 ms", "far after"],
    )
    def test_marks_outside_the_video_are_dropped(self, dropped: int) -> None:
        chapters = chapters_from_marks([dropped, 10 * MINUTE], HOUR, min_gap_ms=MINUTE)
        assert times(chapters) == [0, 10 * MINUTE]

    def test_repeated_marks_make_one_chapter(self) -> None:
        chapters = chapters_from_marks([10 * MINUTE] * 3, HOUR, min_gap_ms=MINUTE)
        assert times(chapters) == [0, 10 * MINUTE]

    def test_the_marks_may_come_in_any_order_and_any_kind_of_iterable(self) -> None:
        marks = [30 * MINUTE, 10 * MINUTE, 20 * MINUTE]
        expected = [0, 10 * MINUTE, 20 * MINUTE, 30 * MINUTE]
        assert times(chapters_from_marks(marks, HOUR, min_gap_ms=MINUTE)) == expected
        assert times(chapters_from_marks(tuple(marks), HOUR, min_gap_ms=MINUTE)) == expected
        assert times(chapters_from_marks(set(marks), HOUR, min_gap_ms=MINUTE)) == expected
        generated = (mark for mark in marks)
        assert times(chapters_from_marks(generated, HOUR, min_gap_ms=MINUTE)) == expected

    def test_the_marks_received_are_left_alone(self) -> None:
        marks = [30 * MINUTE, 10 * MINUTE, 10 * MINUTE, 0, HOUR]
        before = list(marks)
        chapters_from_marks(marks, HOUR, min_gap_ms=MINUTE, max_count=2)
        assert marks == before


class TestGap:
    def test_the_gap_counts_from_zero(self) -> None:
        # 60 s and 100 s are both closer to the start than the 120 s gap
        chapters = chapters_from_marks([60 * SECOND, 100 * SECOND], HOUR, min_gap_ms=2 * MINUTE)
        assert times(chapters) == [0]

    def test_a_cluster_keeps_its_first_mark(self) -> None:
        marks = [5 * MINUTE, 5 * MINUTE + 1, 5 * MINUTE + SECOND, 6 * MINUTE]
        chapters = chapters_from_marks(marks, HOUR, min_gap_ms=2 * MINUTE)
        assert times(chapters) == [0, 5 * MINUTE]

    @pytest.mark.parametrize(
        ("delta", "kept"),
        [(2 * MINUTE, True), (2 * MINUTE - 1, False), (2 * MINUTE + 1, True)],
        ids=["exactly the gap", "1 ms short", "1 ms more"],
    )
    def test_the_gap_to_the_last_chapter_kept_is_inclusive(self, delta: int, kept: bool) -> None:
        chapters = chapters_from_marks(
            [10 * MINUTE, 10 * MINUTE + delta], HOUR, min_gap_ms=2 * MINUTE
        )
        assert (10 * MINUTE + delta in times(chapters)) is kept

    @pytest.mark.parametrize(
        ("mark", "kept"),
        [(2 * MINUTE, True), (2 * MINUTE - 1, False)],
        ids=["exactly", "1 ms short"],
    )
    def test_the_gap_to_the_start_is_inclusive_too(self, mark: int, kept: bool) -> None:
        chapters = chapters_from_marks([mark], HOUR, min_gap_ms=2 * MINUTE)
        assert (mark in times(chapters)) is kept

    def test_a_mark_is_measured_from_the_last_kept_one_not_from_a_dropped_one(self) -> None:
        # 200 s is dropped (70 s after the 130 s one); 255 s is 125 s after the kept one, but only
        # 55 s after the dropped one: it stays
        marks = [130 * SECOND, 200 * SECOND, 255 * SECOND]
        chapters = chapters_from_marks(marks, HOUR, min_gap_ms=2 * MINUTE)
        assert times(chapters) == [0, 130 * SECOND, 255 * SECOND]

    def test_a_gap_of_one_millisecond_keeps_every_distinct_mark(self) -> None:
        chapters = chapters_from_marks([1, 2, 3, 4], 5, min_gap_ms=1)
        assert times(chapters) == [0, 1, 2, 3, 4]


class TestTail:
    @pytest.mark.parametrize(
        ("mark", "kept"), [(480_000, True), (480_001, False)], ids=["at the limit", "1 ms past"]
    )
    def test_the_last_chapter_is_never_shorter_than_the_gap(self, mark: int, kept: bool) -> None:
        chapters = chapters_from_marks([mark], 600_000, min_gap_ms=120_000)
        assert (mark in times(chapters)) is kept

    def test_a_tail_mark_does_not_hide_the_ones_before_it(self) -> None:
        chapters = chapters_from_marks([200_000, 400_000, 599_000], 600_000, min_gap_ms=120_000)
        assert times(chapters) == [0, 200_000, 400_000]

    @pytest.mark.parametrize("duration", [120_000, 100_000, 1], ids=["= gap", "< gap", "1 ms"])
    def test_a_video_not_longer_than_the_gap_has_one_chapter(self, duration: int) -> None:
        chapters = chapters_from_marks(
            [1, duration // 2, duration - 1], duration, min_gap_ms=120_000
        )
        assert times(chapters) == [0]


class TestCap:
    def marks(self) -> list[int]:
        return [30 * SECOND * k for k in range(1, 40)]  # every 30 s, over 20 minutes

    def test_below_the_cap_nothing_changes(self) -> None:
        chapters = chapters_from_marks(self.marks(), 20 * MINUTE, min_gap_ms=30 * SECOND)
        assert times(chapters) == [0, *self.marks()]

    def test_above_the_cap_the_gap_is_raised_not_the_end_cut_off(self) -> None:
        chapters = chapters_from_marks(
            self.marks(), 20 * MINUTE, min_gap_ms=30 * SECOND, max_count=10
        )
        assert len(chapters) == 10
        assert chapters[0].time_ms == 0
        assert min(spacings(chapters)) > 30 * SECOND
        # one and the same gap for the whole list: the marks every 120 s fit, those every 90 s do
        # not, so the smallest gap that fits is just above 90 s
        assert times(chapters) == [120 * SECOND * k for k in range(10)]
        assert chapters[-1].time_ms > 15 * MINUTE  # the end of the video is covered

    def test_a_count_equal_to_the_uncapped_one_changes_nothing(self) -> None:
        uncapped = chapters_from_marks(self.marks(), 20 * MINUTE, min_gap_ms=30 * SECOND)
        capped = chapters_from_marks(
            self.marks(), 20 * MINUTE, min_gap_ms=30 * SECOND, max_count=len(uncapped)
        )
        assert capped == uncapped
        fewer = chapters_from_marks(
            self.marks(), 20 * MINUTE, min_gap_ms=30 * SECOND, max_count=len(uncapped) - 1
        )
        assert len(fewer) <= len(uncapped) - 1

    def test_one_chapter_is_the_smallest_cap(self) -> None:
        chapters = chapters_from_marks(self.marks(), 20 * MINUTE, min_gap_ms=SECOND, max_count=1)
        assert times(chapters) == [0]

    def test_the_default_cap_is_the_most_chapters_of_a_detection(self) -> None:
        marks = range(SECOND, 5001 * SECOND, SECOND)  # 5000 marks, a second apart
        chapters = chapters_from_marks(marks, 5001 * SECOND, min_gap_ms=SECOND)
        assert 0.8 * MAX_CHAPTERS < len(chapters) <= MAX_CHAPTERS
        assert times(chapters)[0] == 0

    def test_the_result_does_not_depend_on_the_order_of_the_marks(self) -> None:
        marks = self.marks()
        shuffled = random.Random(7).sample(marks, len(marks))
        assert chapters_from_marks(
            shuffled, 20 * MINUTE, min_gap_ms=30 * SECOND, max_count=7
        ) == chapters_from_marks(marks, 20 * MINUTE, min_gap_ms=30 * SECOND, max_count=7)


def longest_chain(candidates: Iterable[int], duration_ms: int, gap_ms: int) -> int:
    """The most marks that can stay at least ``gap_ms`` apart (the first from 0, the last at
    least ``gap_ms`` before the end): found by dynamic programming over every choice, which is
    not the earliest-first walk that ``chapters_from_marks`` makes.
    """
    usable = sorted(
        mark for mark in set(candidates) if mark >= gap_ms and duration_ms - mark >= gap_ms
    )
    best: list[int] = []
    for index, mark in enumerate(usable):
        best.append(
            1
            + max(
                (best[before] for before in range(index) if mark - usable[before] >= gap_ms),
                default=0,
            )
        )
    return max(best, default=0)


def random_marks(rng: random.Random, duration_ms: int, count: int) -> list[int]:
    # including instants outside the video and repeated ones, as a detector may give them
    return [rng.randint(-duration_ms // 10, duration_ms + duration_ms // 10) for _ in range(count)]


class TestProperties:
    @pytest.mark.parametrize("seed", range(200))
    def test_every_list_is_valid(self, seed: int) -> None:
        rng = random.Random(seed)
        duration = rng.randint(1, 4 * HOUR)
        gap = rng.randint(1, max(1, duration // rng.randint(1, 30)))
        cap = rng.randint(1, 40)
        marks = random_marks(rng, duration, rng.randint(0, 400))
        chapters = chapters_from_marks(marks, duration, min_gap_ms=gap, max_count=cap)
        instants = times(chapters)
        assert instants[0] == 0
        assert instants == sorted(set(instants))  # strictly increasing
        assert instants[-1] < duration
        assert 1 <= len(chapters) <= cap
        assert set(instants) - {0} <= set(marks)
        assert all(spacing >= gap for spacing in spacings(chapters))
        if len(chapters) > 1:
            assert duration - instants[-1] >= gap
        assert chapters == chapters_from_marks(marks, duration, min_gap_ms=gap, max_count=cap)

    @pytest.mark.parametrize("seed", range(150))
    def test_the_gap_is_raised_as_little_as_possible(self, seed: int) -> None:
        # Small numbers, so that every gap can be tried against the exhaustive count
        rng = random.Random(seed)
        duration = rng.randint(2, 120)
        gap = rng.randint(1, 10)
        cap = rng.randint(1, 8)
        marks = random_marks(rng, duration, rng.randint(0, 60))
        chapters = chapters_from_marks(marks, duration, min_gap_ms=gap, max_count=cap)
        smallest = next(
            candidate
            for candidate in range(gap, max(gap, duration) + 1)
            if 1 + longest_chain(marks, duration, candidate) <= cap
        )
        assert len(chapters) == 1 + longest_chain(marks, duration, smallest)
        assert all(spacing >= smallest for spacing in spacings(chapters))


class TestNames:
    def test_the_chapters_are_numbered_after_the_drops(self) -> None:
        chapters = chapters_from_marks(
            [10 * SECOND, 5 * MINUTE, 5 * MINUTE + SECOND, 9 * MINUTE], HOUR, min_gap_ms=MINUTE
        )
        assert [(c.time_ms, c.name) for c in chapters] == [
            (0, "Chapitre 1"),
            (5 * MINUTE, "Chapitre 2"),
            (9 * MINUTE, "Chapitre 3"),
        ]

    def test_the_names_follow_the_language_of_the_interface(self, language: None) -> None:
        i18n.install("en")
        chapters = chapters_from_marks([5 * MINUTE], HOUR, min_gap_ms=MINUTE)
        assert [c.name for c in chapters] == ["Chapter 1", "Chapter 2"]

    def test_a_template_names_them_instead(self) -> None:
        chapters = chapters_from_marks(
            [5 * MINUTE, 9 * MINUTE], HOUR, min_gap_ms=MINUTE, name_template="Scène {number}"
        )
        assert [c.name for c in chapters] == ["Scène 1", "Scène 2", "Scène 3"]

    @pytest.mark.parametrize(
        ("duration", "gap", "count"),
        [(0, 1, 5), (-1, 1, 5), (HOUR, 0, 5), (HOUR, -1, 5), (HOUR, MINUTE, 0), (HOUR, MINUTE, -3)],
        ids=[
            "no duration",
            "negative duration",
            "no gap",
            "negative gap",
            "no count",
            "negative count",
        ],
    )
    def test_a_mistake_of_the_caller_is_a_value_error(
        self, duration: int, gap: int, count: int
    ) -> None:
        with pytest.raises(ValueError, match="must be at least"):
            chapters_from_marks([MINUTE], duration, min_gap_ms=gap, max_count=count)

    def test_a_generator_is_not_read_when_the_arguments_are_refused(self) -> None:
        read: list[int] = []

        def marks() -> Iterator[int]:
            read.append(1)
            yield MINUTE

        with pytest.raises(ValueError, match="duration"):
            chapters_from_marks(marks(), 0, min_gap_ms=1)
        assert read == []


class TestLimit:
    def test_the_cap_is_the_count_that_authoring_tools_allow(self) -> None:
        assert MAX_CHAPTERS == 999

    def test_it_is_the_number_that_bdmvkit_plans_for(self) -> None:
        planner = pytest.importorskip("bdmvkit.plan")
        assert MAX_CHAPTERS == planner.MAX_CHAPTERS

    def test_the_encoder_command_stays_far_below_what_windows_accepts(self) -> None:
        # every chapter instant is one more word of one -force_key_frames argument: at the cap,
        # for a video of a day, still about 13 KB of the 32,767 characters of a Windows command
        encode = pytest.importorskip("bdmvkit.encode")
        instants = [24 * 3600 * k / MAX_CHAPTERS for k in range(MAX_CHAPTERS)]
        command = " ".join(encode.video_args((24000, 1001), keys=instants))
        assert 10_000 < len(command) < 32_767 // 2
