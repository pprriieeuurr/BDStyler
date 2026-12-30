"""Which picture of the disc a chapter opens on: that of the picture that the chapter editor
shows at its instant, placed as the encoding places it. The discs themselves are written in
``tests/integration/test_chapter_pictures.py``.
"""

from __future__ import annotations

import math
from fractions import Fraction
from pathlib import Path

import pytest

from bdstyler.bdmv.bdmvkit_writer import BdmvkitWriter, _ClipJob, _disc_picture, _kept
from bdstyler.bdmv.plan import STOP, TitlePlan
from bdstyler.encoders.ffmpeg import PictureTimes
from bdstyler.tasks import TaskContext

NTSC = Fraction(30_000, 1001)


def job(
    *chapters: float,
    duration_s: float = 20.0,
    fields_built: bool = False,
    frame_pick: int = 1,
    **more: object,
) -> _ClipJob:
    title = TitlePlan(
        number=1,
        source_id="film",
        name="Film",
        source=Path("film.mkv"),
        duration_s=duration_s,
        chapters=chapters,
        audio=(),
        subtitles=(),
        default_subtitle=None,
        end=STOP,
        fields_built=fields_built,
        frame_pick=frame_pick,
    )
    return _ClipJob(title=title, video_stream=0, tracks=(), duration_s=duration_s, **more)


def placed(
    monkeypatch: pytest.MonkeyPatch,
    given: _ClipJob,
    shown: dict[float, tuple[Fraction, ...]],
    *,
    fps: tuple[int, int] = (30_000, 1001),
) -> tuple[float, ...]:
    """The chapters of the clip of ``given`` where the editor shows ``shown`` at each instant."""

    def times(self: BdmvkitWriter, job: _ClipJob, time_s: float, count: int, *_: object):
        found = shown.get(time_s, ())
        return PictureTimes(first=found[0] if found else None, shown=found[:count])

    monkeypatch.setattr(BdmvkitWriter, "_picture_times", times)
    writer = BdmvkitWriter()
    return writer._on_shown_pictures(given, fps, "ffmpeg", TaskContext()).title.chapters


def of_picture(number: int, rate: Fraction = NTSC) -> Fraction:
    return number / rate


def micros(number: int, rate: Fraction = NTSC) -> float:
    """The time of that picture, down to the microsecond."""
    return math.floor(of_picture(number, rate) * 1_000_000) / 1_000_000


class TestChaptersOnThePicturesOfTheEditor:
    def test_a_chapter_goes_on_the_picture_that_the_editor_shows(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # 1.002 s is just after picture 30 (1.001 s); the editor shows picture 30 at 1.0015 s
        chapters = placed(monkeypatch, job(0.0, 1.0015), {1.0015: (of_picture(30),)})
        assert chapters == (0.0, micros(30))

    def test_what_cannot_be_told_leaves_the_chapter_at_its_instant(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        assert placed(monkeypatch, job(0.0, 5.0, 7.5), {}) == (0.0, 5.0, 7.5)

    def test_a_picture_long_after_the_instant_is_not_the_one_of_the_instant(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        shown = {2.0: (Fraction(5),), 4.0: (of_picture(120),)}
        assert placed(monkeypatch, job(0.0, 2.0, 4.0), shown) == (0.0, 2.0, micros(120))

    def test_a_video_of_a_few_pictures_a_second_may_show_one_much_later(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        slow = job(0.0, 2.0, source_rate=Fraction(2))  # a picture every half second
        chapters = placed(monkeypatch, slow, {2.0: (Fraction(5, 2),)})
        assert chapters == (0.0, micros(75))  # picture 75 of the disc is at 2.5025 s

    def test_two_chapters_on_one_picture_are_on_two_pictures_of_the_disc(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        shown = {2.92: (of_picture(90),), 3.0: (of_picture(90),)}
        assert placed(monkeypatch, job(0.0, 2.92, 3.0), shown) == (0.0, micros(90), micros(91))

    def test_no_chapter_is_on_the_first_picture(self, monkeypatch: pytest.MonkeyPatch) -> None:
        chapters = placed(monkeypatch, job(0.0, 0.0004), {0.0004: (Fraction(0),)})
        assert chapters == (0.0, micros(1))

    def test_a_chapter_at_the_end_stays_on_the_last_picture(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # a clip of 4 s at 29.97: pictures 0 to 119
        short = job(0.0, 3.99, duration_s=4.0)
        assert placed(monkeypatch, short, {3.99: (of_picture(120),)}) == (0.0, micros(119))


class TestDiscPicture:
    def test_the_picture_of_the_disc_nearest_to_that_of_the_source(self) -> None:
        # picture 499 of a video at 24 on a disc at 23.976
        ntsc_film = (24_000, 1001)
        assert _disc_picture(job(0.0), Fraction(499, 24), Fraction(0), ntsc_film) == 499

    def test_a_late_video_from_the_whole_picture_of_its_first_one(self) -> None:
        late = job(0.0, late=True)
        shown = 1 + of_picture(10, Fraction(24_000, 1001))
        assert _disc_picture(late, shown, Fraction(1), (24_000, 1001)) == 34

    def test_built_fields_on_the_picture_that_holds_the_field(self) -> None:
        fields = job(0.0, fields_built=True)
        sixty = Fraction(60_000, 1001)
        found = [
            _disc_picture(fields, of_picture(n, sixty), Fraction(0), (30_000, 1001))
            for n in (10, 11, 12)
        ]
        assert found == [5, 5, 6]


class TestKept:
    def test_the_first_picture_that_the_encoding_takes(self) -> None:
        # of 21, 22: one picture in two, counted from the first of the video
        shown = [of_picture(n, Fraction(50)) for n in (21, 22)]
        assert _kept(shown, Fraction(0), Fraction(50), 2) == shown[1]
        assert _kept(shown, Fraction(0), Fraction(50), 1) == shown[0]
        assert _kept(shown, None, Fraction(50), 2) == shown[0]
