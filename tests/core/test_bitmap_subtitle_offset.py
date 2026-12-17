"""The time offset of a converted picture track (``core/bitmap_subtitles.py``): the spans are
shifted before their timing is settled, and what the shift leaves before the start of the video is
counted and said. Same stand-ins as ``test_bitmap_subtitles.py``.
"""

from __future__ import annotations

import dataclasses
from pathlib import Path
from typing import Any

import pytest

from bdstyler.tasks import TaskContext

from .bitmap_support import Fake, blank, movie
from .test_bitmap_subtitles import A, B, run

kit = pytest.importorskip("bdmvkit.pgs")

SOUND = {1000: A, 2500: blank(), 4000: B, 5500: blank()}  # two displays: 1.0-2.5 and 4.0-5.5


def shifted(offsets: dict[int, int], *, streams: tuple[int, ...] = (3,), **options: Any) -> Any:
    """The tasks of a movie whose tracks have the offsets (by number on the disc)."""
    _, tasks = movie(streams=streams, **options)
    return [
        (title, number, dataclasses.replace(sub, offset_ms=offsets.get(number, 0)))
        for title, number, sub in tasks
    ]


def decoded(path: Path) -> list[tuple[float, int]]:
    return [(round(pts / 90_000, 3), len(pics)) for pts, pics, _ in kit.decode(path.read_bytes())]


def written(tmp_path: Path, number: int = 1) -> Path:
    return tmp_path / f"assets/subtitles/t01_s{number:02d}.sup"


class TestMovingTheDisplays:
    def test_a_positive_offset_delays_each_display(self, tmp_path: Path) -> None:
        assert run(tmp_path, Fake({3: SOUND}), shifted({1: 1500})) == []
        assert decoded(written(tmp_path)) == [
            (0.0, 0),
            (2.5, 1),
            (4.0, 0),
            (5.5, 1),
            (7.0, 0),
        ]

    def test_a_negative_offset_advances_them(self, tmp_path: Path) -> None:
        assert run(tmp_path, Fake({3: SOUND}), shifted({1: -800})) == []
        times = [round(time, 3) for time, _ in decoded(written(tmp_path))]
        assert times == [0.0, 0.2, 1.7, 3.2, 4.7]

    def test_an_offset_of_zero_writes_the_very_stream_of_a_track_without_one(
        self, tmp_path: Path
    ) -> None:
        _, plain = movie()
        run(tmp_path / "a", Fake({3: SOUND}), plain)
        run(tmp_path / "b", Fake({3: SOUND}), shifted({1: 0}))
        assert written(tmp_path / "a").read_bytes() == written(tmp_path / "b").read_bytes()

    def test_the_offset_of_a_track_is_not_that_of_the_other(self, tmp_path: Path) -> None:
        tasks = shifted({1: 1000, 2: -500}, streams=(3, 5))
        run(tmp_path, Fake({3: SOUND, 5: SOUND}), tasks)
        assert [t for t, n in decoded(written(tmp_path, 1)) if n] == [2.0, 5.0]
        assert [t for t, n in decoded(written(tmp_path, 2)) if n] == [0.5, 3.5]

    def test_a_display_that_nothing_ends_is_shifted_with_its_start(self, tmp_path: Path) -> None:
        run(tmp_path, Fake({3: {50_000: A}}), shifted({1: 2000}, duration=3600.0))
        assert decoded(written(tmp_path))[1:] == [(52.0, 1), (62.0, 0)]


class TestWhatTheOffsetLeavesBeforeTheStart:
    def frames(self) -> dict[int, bytes]:
        """A display of 0.8 s at 1.0 s, then two displays of 1.5 s at 4.0 and 7.0 s."""
        return {1000: A, 1800: blank(), 4000: B, 5500: blank(), 7000: A, 8500: blank()}

    def test_a_display_that_ends_before_zero_is_not_a_screen_of_ten_seconds_at_zero(
        self, tmp_path: Path
    ) -> None:
        run(tmp_path, Fake({3: self.frames()}), shifted({1: -2000}))
        assert decoded(written(tmp_path)) == [
            (0.0, 0),
            (2.0, 1),
            (3.5, 0),
            (5.0, 1),
            (6.5, 0),
        ]  # no picture at 0: the display of 1.0 s was before the start of the video

    def test_it_is_counted_in_the_step_and_in_one_warning(self, tmp_path: Path) -> None:
        told: list[str] = []
        context = TaskContext(progress=lambda text, share: told.append(text))
        (warning,) = run(tmp_path, Fake({3: self.frames()}), shifted({1: -2000}), context=context)
        assert told[-1] == (
            "Sous-titres du film 1, piste 1 (fre), décalage de -2000 ms : "
            "2 écrans, 1 avant le début de la vidéo"
        )
        assert warning == (
            "Sous-titres du film 1, piste 1 (fre) : 1 écran n'a pas pu être gravé "
            "(1 avant le début de la vidéo)"
        )

    def test_several_are_said_in_the_plural(self, tmp_path: Path) -> None:
        (warning,) = run(tmp_path, Fake({3: self.frames()}), shifted({1: -7000}))
        assert warning.endswith("2 écrans n'ont pas pu être gravés (2 avant le début de la vidéo)")

    def test_what_the_timing_dropped_and_what_the_offset_left_are_added(
        self, tmp_path: Path
    ) -> None:
        frames = {1000: A, 1800: blank(), 3000: B, 3100: blank(), 6000: A, 7000: blank()}
        (warning,) = run(tmp_path, Fake({3: frames}), shifted({1: -2000}))
        assert (
            "2 écrans n'ont pas pu être gravés (1 de moins de 0,2 s ; 1 avant le début" in warning
        )

    def test_everything_gone_is_a_valid_empty_stream_and_says_so(self, tmp_path: Path) -> None:
        told: list[str] = []
        context = TaskContext(progress=lambda text, share: told.append(text))
        (warning,) = run(tmp_path, Fake({3: SOUND}), shifted({1: -30_000}), context=context)
        assert told[-1].endswith("aucun sous-titre")
        assert "2 écrans n'ont pas pu être gravés (2 avant le début de la vidéo)" in warning
        assert decoded(written(tmp_path)) == [(0.0, 0)]

    def test_a_positive_offset_leaves_nothing_before_the_start(self, tmp_path: Path) -> None:
        assert run(tmp_path, Fake({3: self.frames()}), shifted({1: 2000})) == []


class TestWhatTheOffsetLeavesAfterTheEnd:
    """It is the cut of the timing, which counts it as it counts every display after the end."""

    def test_a_display_that_only_ends_after_the_video_is_cut_there_and_not_lost(
        self, tmp_path: Path
    ) -> None:
        assert run(tmp_path, Fake({3: SOUND}), shifted({1: 1500}, duration=6.0)) == []
        assert decoded(written(tmp_path))[-2:] == [(5.5, 1), (6.0, 0)]

    def test_a_display_pushed_to_the_end_of_the_video_is_cut_and_warned_about(
        self, tmp_path: Path
    ) -> None:
        told: list[str] = []
        context = TaskContext(progress=lambda text, share: told.append(text))
        (warning,) = run(
            tmp_path, Fake({3: SOUND}), shifted({1: 2000}, duration=6.0), context=context
        )  # the second display, 4.0 + 2.0, starts at the end of the video
        assert warning.endswith("1 écran n'a pas pu être gravé (1 après la fin de la vidéo)")
        assert told[-1].endswith("1 écran, 1 après la fin de la vidéo")
        assert [t for t, n in decoded(written(tmp_path)) if n] == [3.0]


class TestTheStepNamesTheOffsetOnlyWhenThereIsOne:
    def test_the_steps_of_a_shifted_track_all_name_the_offset(self, tmp_path: Path) -> None:
        told: list[str] = []
        context = TaskContext(progress=lambda text, share: told.append(text))
        run(tmp_path, Fake({3: SOUND}), shifted({1: 1500}), context=context)
        named = [text for text in told if text.startswith("Sous-titres du film 1, piste 1")]
        assert named and all("décalage de +1500 ms" in text for text in named)

    def test_the_steps_of_a_track_that_is_not_shifted_do_not(self, tmp_path: Path) -> None:
        told: list[str] = []
        context = TaskContext(progress=lambda text, share: told.append(text))
        run(tmp_path, Fake({3: SOUND}), shifted({}), context=context)
        assert not any("décalage" in text for text in told)
        assert told[-1] == "Sous-titres du film 1, piste 1 (fre) : 2 écrans"
