"""The part of the progress bar that the clips of the movies take (``bdmvkit_writer._ClipsBar``),
and what it does when a copy is refused once its clip is examined, or made a second time.

The encoding of that title was not in the plan of the bar. With every movie of a disc to be copied,
the copies had taken the whole of the 80 % that the clips have, and the bar stood there while x264
worked (the problem known of 1.4.1): the bar is planned again from where it is. The second pass
over a clip, which repeats the parameter sets at its key pictures, is work that was not in the
plan either. The flow of the writer is tested with the simulated kit in ``test_bdmvkit_writer.py``
(``TestVideoCopy``); these tests hold the arithmetic, and what it must never do.
"""

from __future__ import annotations

import itertools
import random
from types import SimpleNamespace
from typing import Any

import pytest

from bdstyler.bdmv import bdmvkit_writer
from bdstyler.bdmv.bdmvkit_writer import _after_the_clips, _ClipsBar, _plan_second_pass
from bdstyler.tasks import OperationCancelled, TaskContext

ENCODE, DISC = bdmvkit_writer._ENCODE_SHARE, bdmvkit_writer._DISC_SHARE


class TestAPlanThatHolds:
    def test_the_copies_share_what_lies_between_the_measure_and_the_encoding_share(self) -> None:
        # 400 s copied at a tenth of their cost (40), 60 s encoded (60): 40 of the 100 that the
        # clips cost, in the 0.7 that the measure of the loudness leaves them
        bar = _ClipsBar(0.1, 100.0)
        assert bar.position == 0.1
        assert bar.copied(400.0) == pytest.approx(0.1 + (ENCODE - 0.1) * 40 / 100)
        assert bar.end == ENCODE  # exactly: what follows the clips begins where it always began

    def test_each_copy_takes_the_part_of_its_own_cost(self) -> None:
        bar = _ClipsBar(0.0, 12.0)  # copies of 40 s and 80 s: 4 and 8, and nothing else
        assert [bar.copied(seconds) for seconds in (40.0, 80.0)] == pytest.approx(
            [ENCODE / 3, ENCODE]
        )

    def test_a_disc_of_no_clip_has_nothing_to_plan_again(self) -> None:
        bar = _ClipsBar(0.0, 0.0)
        assert (bar.position, bar.end) == (0.0, ENCODE)


class TestACopyIsRefused:
    def test_what_is_left_of_the_bar_is_shared_again_with_what_comes_after(self) -> None:
        # Two copies of 100 s (they cost 20); the first, at 0.4, is refused. Left to do: the
        # second copy (10), the encoding of the first (100) and what comes after the clips, a
        # quarter of the 20 that the clips were to cost (5): 0.6 of the bar for 115.
        bar = _ClipsBar(0.0, 20.0)
        assert bar.copied(100.0) == pytest.approx(0.4)
        bar.replan(110.0)
        scale = 0.6 * 110 / 115
        assert bar.position == pytest.approx(0.4)  # the bar did not move, back or forward
        assert bar.end == pytest.approx(0.4 + scale)
        assert bar.copied(100.0) == pytest.approx(0.4 + scale * 10 / 110)

    def test_the_last_copy_refused_leaves_the_encoding_a_part_of_the_bar(self) -> None:
        """The copies had taken all of it: nothing was left for an encoding of ten times as much."""
        bar = _ClipsBar(0.0, 360.0)  # an hour copied
        assert bar.copied(3600.0) == pytest.approx(ENCODE)
        bar.replan(3600.0)  # and refused: an hour to encode
        assert bar.position == pytest.approx(ENCODE)
        assert bar.end == pytest.approx(ENCODE + 0.2 * 3600 / (3600 + 90))  # 90: what follows
        assert bar.end - bar.position > 0.19  # nearly all that was left, as the encoding is
        assert bar.end < 1.0  # and what follows the clips has a part of its own

    def test_a_second_refusal_plans_what_is_left_again_from_where_the_bar_is(self) -> None:
        # Three copies of 100 s (30); what follows the clips costs 7.5 (a quarter of that)
        bar = _ClipsBar(0.0, 30.0)
        first = bar.copied(100.0)
        assert first == pytest.approx(0.8 / 3)
        bar.replan(20.0 + 100.0)  # the two copies to come, the first title to encode
        scale = (1 - first) * 120 / (120 + 7.5)
        assert bar.end == pytest.approx(first + scale)
        second = bar.copied(100.0)
        assert second == pytest.approx(first + scale * 10 / 120)
        bar.replan(10.0 + 200.0)  # the last copy, two titles to encode
        scale = (1 - second) * 210 / (210 + 7.5)
        assert bar.end == pytest.approx(second + scale)
        third = bar.copied(100.0)  # taken
        assert third == pytest.approx(second + scale * 10 / 210)
        assert bar.position == third < bar.end  # the two encodings have the rest of the clips' bar

    def test_a_disc_that_encodes_some_of_its_movies_from_the_start_shares_by_the_lengths(
        self,
    ) -> None:
        bar = _ClipsBar(0.0, 110.0)  # 100 s copied (10), 100 s encoded (100)
        copied = bar.copied(100.0)
        assert copied == pytest.approx(ENCODE * 10 / 110)
        bar.replan(200.0)  # the copy is refused: two titles of 100 s to encode
        left = bar.end - bar.position
        assert left == pytest.approx((1 - copied) * 200 / (200 + 27.5))  # 27.5: a quarter of 110
        assert bar.end > ENCODE


class TestACopyIsMadeASecondTime:
    """The parameter sets repeated at the key pictures of a copy are a second pass over its clip:
    work that the plan did not hold either, which ``_plan_second_pass`` plans the bar for."""

    @staticmethod
    def jobs(*seconds: float) -> list[Any]:
        return [SimpleNamespace(duration_s=length, copy=True, tracks=()) for length in seconds]

    def test_the_second_pass_takes_the_part_of_a_copy_more(self) -> None:
        # Two copies of 100 s (20); the first, at 0.4, is made again. Left to do: that copy (10),
        # the second (10) and what comes after the clips, a quarter of the 20 (5): 0.6 of the bar
        # for 25.
        bar = _ClipsBar(0.0, 20.0)
        assert bar.copied(100.0) == pytest.approx(0.4)
        start, end = _plan_second_pass(bar, self.jobs(100.0, 100.0), 100.0)
        scale = 0.6 * 20 / 25
        assert (start, end) == pytest.approx((0.4, 0.4 + scale / 2))
        assert bar.end == pytest.approx(0.4 + scale) and bar.end > ENCODE
        assert bar.copied(100.0) == pytest.approx(bar.end)  # the second copy takes what is left

    def test_the_second_pass_begins_where_the_first_ended(self) -> None:
        bar = _ClipsBar(0.1, 30.0)
        first = bar.copied(100.0)
        start, end = _plan_second_pass(bar, self.jobs(100.0, 100.0, 100.0), 100.0)
        assert start == first and end > start and bar.position == end

    def test_a_title_to_encode_weighs_what_it_costs(self) -> None:
        """The bar is planned for the work that is left: a copy of 100 s is worth a tenth of the
        encoding of 100 s that comes with it (``_encode_cost``)."""
        bar = _ClipsBar(0.0, 110.0)  # 100 s copied (10), 100 s encoded (100)
        bar.copied(100.0)
        encoding = SimpleNamespace(duration_s=100.0, copy=False, tracks=())
        start, end = _plan_second_pass(bar, [*self.jobs(100.0), encoding], 100.0)
        scale = (1 - start) * 110 / (110 + 27.5)  # 27.5: a quarter of the 110 of the plan
        assert end - start == pytest.approx(scale * 10 / 110)
        assert bar.end == pytest.approx(start + scale)

    def test_a_title_that_is_encoded_all_the_same_has_its_encoding_in_the_plan(self) -> None:
        """A copy that the checks refuse whatever the second pass does is encoded after it: that
        encoding is work that the plan holds from the second pass on."""
        bar = _ClipsBar(0.0, 360.0)  # an hour copied (360): all of the 0.8 of the clips
        assert bar.copied(3600.0) == pytest.approx(ENCODE)
        start, end = _plan_second_pass(bar, self.jobs(3600.0), 3600.0, encoded=True)
        # the copy (360) and its encoding (3600) share the 0.2 that is left, with what comes after
        # the clips (90, a quarter of the 360 of the plan)
        scale = 0.2 * (360 + 3600) / (360 + 3600 + 90)
        assert (start, end) == pytest.approx((ENCODE, ENCODE + scale * 360 / (360 + 3600)))
        assert bar.end == pytest.approx(ENCODE + scale)

    def test_the_encoding_that_follows_has_nearly_all_that_the_second_pass_left(self) -> None:
        """What a second pass that does not know the encoding to come left of the bar: a fifth
        of what the copy had left, for an encoding that costs ten times as much."""

        def left_for_the_encoding(encoded: bool) -> float:
            bar = _ClipsBar(0.0, 360.0)
            bar.copied(3600.0)
            _plan_second_pass(bar, self.jobs(3600.0), 3600.0, encoded=encoded)
            bar.replan(3600.0)  # the copy is refused: an hour to encode
            return bar.end - bar.position

        assert left_for_the_encoding(encoded=True) == pytest.approx(0.1778, abs=1e-4)
        assert left_for_the_encoding(encoded=False) == pytest.approx(0.0390, abs=1e-4)


class TestWhatComesAfterTheClips:
    """The writing of the folder and the correction of the ATS are written as if the clips ended at
    80 %: ``_after_the_clips`` brings them into what is left of the bar."""

    @staticmethod
    def run(end: float) -> list[float]:
        seen: list[float] = []
        context = _after_the_clips(TaskContext(progress=lambda m, f: seen.append(f)), end)
        context.report("writing", ENCODE)
        context.scaled(ENCODE, DISC).report("menus", 0.5)
        context.report("ATS", DISC)
        context.report("ATS", 1.0)
        return seen

    def test_clips_that_end_where_they_were_planned_to_change_nothing(self) -> None:
        context = TaskContext(progress=lambda m, f: None)
        assert _after_the_clips(context, ENCODE) is context
        silent = TaskContext()
        assert _after_the_clips(silent, 0.9) is silent  # nobody to tell

    def test_the_phases_keep_their_proportions_in_what_is_left(self) -> None:
        # the folder is written in 60 % of what comes after the clips (12 of the last 20 %), and
        # the menus are the middle of that
        assert self.run(0.95) == pytest.approx([0.95, 0.95 + 0.05 * 0.3, 0.95 + 0.05 * 0.6, 1.0])

    @pytest.mark.parametrize("end", [0.8000001, 0.9, 0.99, 0.999999])
    def test_the_end_of_the_bar_stays_the_end_of_the_bar(self, end: float) -> None:
        seen = self.run(end)
        assert seen[-1] == 1.0 and seen == sorted(seen)

    def test_a_cancellation_is_still_asked_for(self) -> None:
        context = _after_the_clips(TaskContext(lambda m, f: None, cancel=lambda: True), 0.9)
        with pytest.raises(OperationCancelled):
            context.report("writing", ENCODE)


class TestTheBarNeverGoesBack:
    """Discs of every kind, each copy refused or taken: the clips are walked as ``_build_disc``
    walks them (the copies in order, then every title to encode), whatever their lengths and
    the measure of the loudness that came before."""

    @pytest.mark.parametrize("seed", range(60))
    def test_whatever_is_refused(self, seed: int) -> None:
        rng = random.Random(seed)
        titles = [(rng.uniform(2.0, 7200.0), rng.random() < 0.7) for _ in range(rng.randint(1, 7))]
        copies = [seconds for seconds, copied in titles if copied]
        encodings = [seconds for seconds, copied in titles if not copied]
        lead = rng.choice([0.0, rng.uniform(0.0, 0.6) * ENCODE])
        bar = _ClipsBar(lead, 0.1 * sum(copies) + sum(encodings))
        seen, ends = [bar.position], [bar.end]
        for number, seconds in enumerate(copies, 1):
            seen.append(bar.copied(seconds))
            second = rng.random() < 0.4
            encoded = second and rng.random() < 0.5  # refused whatever the second pass does
            if second:  # made a second time: that copy once more
                work: list[Any] = [
                    SimpleNamespace(duration_s=length, copy=True, tracks=())
                    for length in copies[number - 1 :]
                ]
                work += [
                    SimpleNamespace(duration_s=length, copy=False, tracks=())
                    for length in encodings
                ]
                start, end = _plan_second_pass(bar, work, seconds, encoded)
                assert start == seen[-1] and bar.position == end
                ends.append(bar.end)
                seen.append(end)
            if encoded or rng.random() < 0.5:  # refused
                encodings.append(seconds)
                planned = bar.end
                bar.replan(0.1 * sum(copies[number:]) + sum(encodings))
                assert bar.position == seen[-1]  # a refusal moves nothing by itself
                if encoded:  # the second pass held that encoding: nothing is new to the plan
                    assert bar.end == pytest.approx(planned)
                ends.append(bar.end)
        base, span, elapsed = bar.position, bar.end - bar.position, 0.0
        assert span > -1e-9
        for seconds in encodings:
            elapsed += seconds
            seen.append(base + span * elapsed / sum(encodings))
        assert all(before <= after + 1e-9 for before, after in itertools.pairwise(seen))
        assert seen[0] >= 0.0 and seen[-1] <= bar.end + 1e-9 and bar.end <= 1.0
        if len(ends) == 1:  # nothing was refused: the plan held
            assert bar.end == ENCODE
        else:  # the clips never end sooner, and never at the end of the bar itself
            assert all(before <= after + 1e-9 for before, after in itertools.pairwise(ends))
            assert ENCODE < bar.end < 1.0
