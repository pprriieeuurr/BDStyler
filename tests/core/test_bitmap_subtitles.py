"""The conversion of the picture subtitles of a DVD or a DVB recording
(``core/bitmap_subtitles.py``): which displays the pictures of ffmpeg make up, and what is done for
each movie (one probe and one run of ffmpeg, the rectangle, the time origin, the timing settled and
counted, the stream written).

Without ffmpeg: the pictures are PNG files written here, a stand-in reads the source. What the real
ffmpeg writes is tested on streams made by its encoders (``tests/encoders/test_sub2video_real.py``)
and through the whole compilation (``tests/integration/test_bitmap_subtitles.py``).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from fractions import Fraction
from pathlib import Path
from typing import Any

import pytest

from bdstyler.bdmv.pgs_bitmap import BitmapObject, quantize_bitmap
from bdstyler.bdmv.subtitle_geometry import Rect
from bdstyler.core import bitmap_subtitles
from bdstyler.core.bitmap_subtitles import frame_spans, produce
from bdstyler.encoders import sub2video
from bdstyler.encoders.sub2video import SourceFacts, frame_files
from bdstyler.subtitles import Picture, SubtitleError
from bdstyler.tasks import OperationCancelled, TaskContext

from ..encoders.bitmap_stream_support import CUES
from ..encoders.png_support import png
from ..encoders.vobsub_support import Subpicture, vobsub_mkv
from .bitmap_support import FRAME, Fake, blank, facts_of, job_of, movie, picture, write_frames

YELLOW, CYAN = (255, 255, 0), (0, 255, 255)
A, B = picture(YELLOW), picture(CYAN, box=(30, 4, 20, 8))


def quantized(pixels: bytes) -> BitmapObject:
    """The object that a picture of the tests makes."""
    return quantize_bitmap(Picture(pixels, *FRAME, 0, 0))


def spans(
    folder: Path,
    frames: Mapping[int, bytes] | Sequence[tuple[int, bytes]],
    *,
    origin: float = 0.0,
    **options: Any,
) -> list[tuple[float, float | None]]:
    """(start, end) of the displays that the pictures of ``frames`` make."""
    write_frames(folder, frames)
    found = frame_spans(frame_files(folder), FRAME, origin_s=origin, **options)
    return [(span.start, span.end) for span in found]


class TestTheDisplaysOfThePictures:
    def test_nothing_but_empty_pictures_shows_nothing(self, tmp_path: Path) -> None:
        assert spans(tmp_path, {0: blank(), 2000: blank()}) == []
        assert spans(tmp_path / "none", {}) == []

    def test_a_picture_then_an_empty_one_is_a_display_with_the_times_of_the_files(
        self, tmp_path: Path
    ) -> None:
        frames = {0: blank(), 1000: A, 2500: blank(), 4000: B, 4123: blank()}
        assert spans(tmp_path, frames) == [(1.0, 2.5), (4.0, 4.123)]

    def test_a_copy_of_the_picture_that_is_up_does_not_split_the_display(
        self, tmp_path: Path
    ) -> None:
        """ffmpeg pushes the canvas again just before a change (and when another track changes):
        the copy of A before the empty picture is not a second display."""
        frames = {0: blank(), 1000: A, 1500: A, 2999: A, 3000: blank(), 3999: blank(), 4000: B}
        assert spans(tmp_path, frames) == [(1.0, 3.0), (4.0, None)]

    def test_the_same_picture_after_an_empty_one_is_a_new_display(self, tmp_path: Path) -> None:
        frames = {1000: A, 2000: blank(), 5000: A, 6000: blank()}
        assert spans(tmp_path, frames) == [(1.0, 2.0), (5.0, 6.0)]

    def test_a_picture_that_replaces_another_ends_it_where_it_starts(self, tmp_path: Path) -> None:
        assert spans(tmp_path, {1000: A, 3000: B, 6000: blank()}) == [(1.0, 3.0), (3.0, 6.0)]

    def test_a_last_display_that_nothing_ends_has_no_end(self, tmp_path: Path) -> None:
        assert spans(tmp_path, {1000: A, 3000: blank(), 5000: B}) == [(1.0, 3.0), (5.0, None)]

    def test_the_time_of_the_clip_is_the_time_of_the_file_less_the_origin(
        self, tmp_path: Path
    ) -> None:
        frames = {3601_000: A, 3602_500: blank()}
        assert spans(tmp_path, frames, origin=3600.0) == [(1.0, 2.5)]

    def test_the_origin_is_taken_off_the_start_of_a_last_display_that_nothing_ends(
        self, tmp_path: Path
    ) -> None:
        """No picture follows the last display (a subpicture with no stop command at the end of
        the stream, a source whose last display is never cleared): it is the end of the input that
        closes it, and its start is on the clock of the clip like any other."""
        assert spans(tmp_path / "one", {5000: A}, origin=2.0) == [(3.0, None)]
        frames = {1000: A, 3000: blank(), 5000: B}
        assert spans(tmp_path / "two", frames, origin=0.5) == [(0.5, 2.5), (4.5, None)]

    def test_a_time_before_the_origin_is_left_negative_for_the_timing_to_settle(
        self, tmp_path: Path
    ) -> None:
        assert spans(tmp_path, {1000: A, 3000: blank()}, origin=1.5) == [(-0.5, 1.5)]

    def test_an_end_is_the_time_of_the_picture_that_ends_it_however_far(
        self, tmp_path: Path
    ) -> None:
        """The decoder of a VobSub whose stop command says 0xFFFF makes an end up 745.642 s
        later, that of DVB at the page time-out: they are given as they are, and the timing is
        what does not believe them (``tests/bdmv/test_subtitle_timing.py``)."""
        frames = {1000: A, 30_000: B, 1000 + 745_642: blank(), 800_000: A, 861_000: B}
        assert spans(tmp_path, frames) == [
            (1.0, 30.0),
            (30.0, 746.642),
            (800.0, 861.0),
            (861.0, None),
        ]

    def test_a_subpicture_that_no_stop_command_ends_is_shown_until_the_next_one(
        self, tmp_path: Path
    ) -> None:
        """The decoder gives such a subpicture no time: its picture and the empty one that takes
        it away come at one moment (measured: ffmpeg 6.1.1 and 9.0.3 on a VobSub without a stop
        command). The empty one is no end; the display has none, so the timing gives it one."""
        frames = [
            (1000, blank()),  # the empty picture at the time of the first subtitle
            (1000, A),
            (1000, blank()),
            (4000, B),
            (4000, blank()),
        ]
        assert spans(tmp_path, frames) == [(1.0, None), (4.0, None)]

    def test_the_empty_copies_that_come_later_do_not_end_a_display_that_has_no_end(
        self, tmp_path: Path
    ) -> None:
        """With several tracks the decoder pushes its canvas, now empty, when another track
        changes: that is not an end either."""
        frames = [(1000, A), (1000, blank()), (2000, blank()), (3500, blank()), (6000, B)]
        assert spans(tmp_path, frames) == [(1.0, None), (6.0, None)]

    def test_of_the_pictures_that_come_at_one_moment_the_last_counts(self, tmp_path: Path) -> None:
        """Another picture and then the change, at one moment: the first is not a display of no
        length (which the timing would drop, counted, as a screen that is too short)."""
        other = picture((255, 0, 0), box=(2, 2, 10, 6))
        write_frames(tmp_path, [(1000, A), (3000, other), (3000, B), (5000, blank())])
        first, second = frame_spans(frame_files(tmp_path), FRAME)
        assert [(first.start, first.end), (second.start, second.end)] == [(1.0, 3.0), (3.0, 5.0)]
        assert first.payload == quantized(A) and second.payload == quantized(B)

    def test_what_is_shown_from_a_moment_depends_on_the_order_the_pictures_were_made_in(
        self, tmp_path: Path
    ) -> None:
        write_frames(tmp_path / "ab", [(1000, blank()), (1000, A), (1000, B)])
        write_frames(tmp_path / "ba", [(1000, blank()), (1000, B), (1000, A)])
        (after_b,) = frame_spans(frame_files(tmp_path / "ab"), FRAME)
        (after_a,) = frame_spans(frame_files(tmp_path / "ba"), FRAME)
        assert after_b.payload == quantized(B) and after_a.payload == quantized(A)

    def test_a_picture_without_a_visible_pixel_is_an_empty_one(self, tmp_path: Path) -> None:
        """The scaler leaves a residual opacity where nothing is drawn: below the threshold of the
        PGS writer it shows nothing, and it ends the display like an empty picture."""
        faint = picture(box=(0, 0, FRAME[0], FRAME[1]), alpha=3)
        assert spans(tmp_path, {1000: A, 2000: faint, 4000: B}) == [(1.0, 2.0), (4.0, None)]

    def test_a_picture_that_differs_by_what_is_not_visible_is_the_same_display(
        self, tmp_path: Path
    ) -> None:
        noisy = bytearray(A)
        noisy[3] = 5  # the corner: an opacity of 5, and a color, below the threshold
        noisy[0:3] = bytes((9, 9, 9))
        assert spans(tmp_path, {1000: A, 2000: bytes(noisy), 3000: blank()}) == [(1.0, 3.0)]

    def test_the_files_are_deleted_as_they_are_read(self, tmp_path: Path) -> None:
        spans(tmp_path, {1000: A, 2000: blank()})
        assert list(tmp_path.iterdir()) == []

    def test_a_file_that_cannot_be_deleted_is_not_a_failure(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def refuse(self: Path, *args: object, **kwargs: object) -> None:
            raise PermissionError("verrouillé")

        monkeypatch.setattr(Path, "unlink", refuse)
        assert spans(tmp_path, {1000: A, 2000: blank()}) == [(1.0, 2.0)]

    def test_copies_that_are_byte_for_byte_the_file_before_cost_no_decoding(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        decoded: list[str] = []
        real = bitmap_subtitles.decode_png

        def count(data: bytes, size: tuple[int, int], name: str = "") -> bytes:
            decoded.append(name)
            return real(data, size, name)

        monkeypatch.setattr(bitmap_subtitles, "decode_png", count)
        frames = {1000: A, 1100: A, 1200: A, 2000: blank(), 2100: blank()}
        assert spans(tmp_path, frames) == [(1.0, 2.0)]
        assert decoded == ["16000.png", "32000.png"]

    def test_the_progress_is_told_before_each_file_and_a_stop_ends_the_reading(
        self, tmp_path: Path
    ) -> None:
        told: list[tuple[int, int]] = []

        def tick(done: int, total: int) -> None:
            told.append((done, total))
            if done == 2:
                raise OperationCancelled

        write_frames(tmp_path, {1000: A, 2000: blank(), 3000: B, 4000: blank()})
        files = frame_files(tmp_path)
        with pytest.raises(OperationCancelled):
            frame_spans(files, FRAME, tick=tick)
        assert told == [(0, 4), (1, 4), (2, 4)]
        assert [path.name for _, path in frame_files(tmp_path)] == ["48000.png", "64000.png"]

    def test_a_picture_of_another_size_is_refused_with_its_name(self, tmp_path: Path) -> None:
        (tmp_path / "16000.png").write_bytes(png(8, 8))
        with pytest.raises(SubtitleError, match=r"16000\.png"):
            frame_spans(frame_files(tmp_path), FRAME)

    def test_a_file_that_is_not_a_picture_is_refused(self, tmp_path: Path) -> None:
        (tmp_path / "16000.png").write_bytes(b"not a png")
        with pytest.raises(SubtitleError, match="PNG"):
            frame_spans(frame_files(tmp_path), FRAME)


@pytest.fixture
def decoded() -> Callable[[Path], list[tuple[float, int]]]:
    """(instant, number of objects) of each composition of a ``.sup`` file, read by ``bdmvkit``."""
    kit = pytest.importorskip("bdmvkit.pgs")

    def read(path: Path) -> list[tuple[float, int]]:
        return [
            (round(pts / 90_000, 3), len(pics)) for pts, pics, _ in kit.decode(path.read_bytes())
        ]

    return read


def run(
    tmp_path: Path,
    fake: Fake,
    tasks: list[Any],
    *,
    context: TaskContext | None = None,
    frame: tuple[int, int] = FRAME,
) -> list[str]:
    job = job_of(tmp_path / "assets", frame)
    return produce(
        job,
        tasks,
        tmp_path / "frames",
        context or TaskContext(),
        probe=fake.probe,
        extract=fake.extract,
    )


class TestOneMovie:
    def test_each_track_is_written_under_the_name_of_its_plan(
        self, tmp_path: Path, decoded: Callable[[Path], list[tuple[float, int]]]
    ) -> None:
        _, tasks = movie(streams=(3, 5))
        fake = Fake(
            {3: {1000: A, 2500: blank(), 4000: B, 5500: blank()}, 5: {2000: A, 3000: blank()}}
        )
        assert run(tmp_path, fake, tasks) == []
        assets = tmp_path / "assets" / "subtitles"
        assert sorted(path.name for path in assets.iterdir()) == ["t01_s01.sup", "t01_s02.sup"]
        assert decoded(assets / "t01_s01.sup") == [(0.0, 0), (1.0, 1), (2.5, 0), (4.0, 1), (5.5, 0)]
        assert decoded(assets / "t01_s02.sup") == [(0.0, 0), (2.0, 1), (3.0, 0)]

    def test_one_probe_and_one_run_of_ffmpeg_for_all_the_tracks_of_a_movie(
        self, tmp_path: Path
    ) -> None:
        plan, tasks = movie(streams=(3, 5), audio=(1, 2), duration=90.0)
        fake = Fake({3: {1000: A}, 5: {1000: A}}, facts=facts_of(origin=0.25))
        run(tmp_path, fake, tasks)
        assert fake.probed == [(plan.source, [1, 2])]  # the sounds that the clip takes
        (asked,) = fake.extracted
        assert asked["source"] == plan.source and asked["frame"] == FRAME
        (group,) = asked["groups"]
        assert [(track.stream, track.folder) for track in group.tracks] == [(3, "s01"), (5, "s02")]
        assert asked["duration_s"] == 90.0 and asked["start_s"] == 0.25
        assert asked["folder"] == tmp_path / "frames" / "bitmap_01"

    def test_the_stop_that_is_asked_for_reaches_the_run_of_ffmpeg(self, tmp_path: Path) -> None:
        """ffmpeg is stopped by the cancellation of the compilation, not only between pictures."""
        _, tasks = movie()
        fake = Fake({3: {1000: A}})
        stopped = False
        run(tmp_path, fake, tasks, context=TaskContext(cancel=lambda: stopped))
        (asked,) = fake.extracted
        assert asked["cancel"]() is False
        stopped = True
        assert asked["cancel"]() is True

    def test_the_tracks_are_given_to_ffmpeg_by_the_canvas_that_each_needs(
        self, tmp_path: Path
    ) -> None:
        """A VobSub that says no size of its own gets the canvas of a DVD, a DVB track none: they
        are two inputs of ffmpeg."""
        _, tasks = movie(streams=(3, 5))
        facts = SourceFacts(
            video_size=(720, 480),
            sar=Fraction(1),
            origin_s=0.0,
            declared={},
            codecs={3: "dvd_subtitle", 5: "dvb_subtitle"},
        )
        fake = Fake({3: {1000: A}, 5: {1000: A}}, facts=facts)
        run(tmp_path, fake, tasks)
        (asked,) = fake.extracted
        assert [(group.canvas, [t.stream for t in group.tracks]) for group in asked["groups"]] == [
            ((720, 480), [3]),
            (None, [5]),
        ]

    def test_a_sound_that_the_writer_chooses_itself_is_not_listed(self, tmp_path: Path) -> None:
        plan, tasks = movie(audio=(None,))
        fake = Fake({3: {}})
        run(tmp_path, fake, tasks)
        assert fake.probed == [(plan.source, [])]

    def test_two_movies_of_one_file_are_two_probes_and_two_runs(self, tmp_path: Path) -> None:
        """They may differ by their sounds (the time origin) and by the copy of the video (the
        rectangle): what is read once is what is the same."""
        first, tasks_1 = movie(1, (3,), audio=(1,))
        second, tasks_2 = movie(2, (3,), audio=(2,), copy=True)
        fake = Fake({3: {1000: A, 2000: blank()}})
        run(tmp_path, fake, [*tasks_1, *tasks_2])
        assert fake.probed == [(first.source, [1]), (second.source, [2])]
        assert [call["folder"].name for call in fake.extracted] == ["bitmap_01", "bitmap_02"]
        assert sorted(path.name for path in (tmp_path / "assets" / "subtitles").iterdir()) == [
            "t01_s01.sup",
            "t02_s01.sup",
        ]

    def test_the_pictures_are_removed_when_the_movie_is_done(self, tmp_path: Path) -> None:
        _, tasks = movie()
        run(tmp_path, Fake({3: {1000: A, 2000: blank()}}), tasks)
        assert not (tmp_path / "frames" / "bitmap_01").exists()

    def test_a_track_with_no_picture_is_a_valid_stream_and_says_so(
        self, tmp_path: Path, decoded: Callable[[Path], list[tuple[float, int]]]
    ) -> None:
        _, tasks = movie()
        told: list[str] = []
        context = TaskContext(progress=lambda text, share: told.append(text))
        assert run(tmp_path, Fake({3: {0: blank()}}), tasks, context=context) == []
        assert decoded(tmp_path / "assets" / "subtitles" / "t01_s01.sup") == [(0.0, 0)]
        assert told[-1] == "Sous-titres du film 1, piste 1 (fre) : aucun sous-titre"


class TestWhereTheCanvasGoes:
    """The rectangle of the video picture on the frame of the disc, from what the source says."""

    def test_a_video_that_is_fitted_has_its_own_rectangle(self, tmp_path: Path) -> None:
        # 720 x 480 with pixels of 8:9 is a 4:3 picture: pillars on a 16:9 frame
        _, tasks = movie()
        facts = facts_of(video=(720, 480), sar=Fraction(8, 9))
        fake = Fake({3: {}}, facts=facts)
        run(tmp_path, fake, tasks, frame=(1920, 1080))
        assert fake.extracted[0]["rect"] == Rect(240, 0, 1440, 1080)
        assert fake.extracted[0]["frame"] == (1920, 1080)

    def test_a_video_that_is_copied_fills_the_whole_frame(self, tmp_path: Path) -> None:
        _, tasks = movie(copy=True)
        fake = Fake({3: {}}, facts=facts_of(video=(720, 480), sar=Fraction(8, 9)))
        run(tmp_path, fake, tasks, frame=(1920, 1080))
        assert fake.extracted[0]["rect"] == Rect(0, 0, 1920, 1080)

    def test_the_frame_is_the_one_of_the_disc(self, tmp_path: Path) -> None:
        _, tasks = movie()
        fake = Fake({3: {}}, facts=facts_of(video=(1920, 800), sar=Fraction(1)))
        run(tmp_path, fake, tasks, frame=(1280, 720))
        assert fake.extracted[0]["rect"] == Rect(0, 92, 1280, 532)

    def test_the_rectangle_reaches_the_command_of_ffmpeg(self, tmp_path: Path) -> None:
        _, tasks = movie()
        fake = Fake({3: {}}, facts=facts_of(video=(720, 480), sar=Fraction(8, 9)))
        run(tmp_path, fake, tasks, frame=(1920, 1080))
        call = fake.extracted[0]
        command = sub2video.bitmap_command(
            "ffmpeg", call["source"], call["groups"], call["frame"], call["rect"]
        )
        graph = command[command.index("-filter_complex") + 1]
        assert "scale=1440:1080" in graph and "pad=1920:1080:240:0:color=0x00000000" in graph

    def test_an_unknown_video_size_fills_the_frame(self, tmp_path: Path) -> None:
        _, tasks = movie()
        fake = Fake({3: {}}, facts=facts_of(video=None))
        run(tmp_path, fake, tasks, frame=(1920, 1080))
        assert fake.extracted[0]["rect"] == Rect(0, 0, 1920, 1080)


class TestTheTimeOfTheClip:
    def test_the_displays_are_counted_from_the_origin_of_the_clip(
        self, tmp_path: Path, decoded: Callable[[Path], list[tuple[float, int]]]
    ) -> None:
        _, tasks = movie()
        fake = Fake(
            {3: {1500: A, 3500: blank(), 5000: B, 7000: blank()}}, facts=facts_of(origin=0.5)
        )
        run(tmp_path, fake, tasks)
        assert decoded(tmp_path / "assets" / "subtitles" / "t01_s01.sup") == [
            (0.0, 0),
            (1.0, 1),
            (3.0, 0),
            (4.5, 1),
            (6.5, 0),
        ]

    def test_the_last_display_that_nothing_ends_starts_at_its_time_on_the_clock_of_the_clip(
        self, tmp_path: Path, decoded: Callable[[Path], list[tuple[float, int]]]
    ) -> None:
        """A VOB whose picture starts at 0.5 s: the subtitle that has no stop command and no
        picture after it comes 0.5 s earlier on the clip than on the source, and lasts the ten
        seconds that the timing gives a display with no end."""
        _, tasks = movie(duration=3600.0)
        fake = Fake({3: {1500: A, 3500: blank(), 5000: B}}, facts=facts_of(origin=0.5))
        assert run(tmp_path, fake, tasks) == []
        assert decoded(tmp_path / "assets" / "subtitles" / "t01_s01.sup") == [
            (0.0, 0),
            (1.0, 1),
            (3.0, 0),
            (4.5, 1),
            (14.5, 0),
        ]

    def test_a_display_before_the_first_picture_of_the_clip_starts_with_it(
        self, tmp_path: Path, decoded: Callable[[Path], list[tuple[float, int]]]
    ) -> None:
        _, tasks = movie()
        fake = Fake({3: {1000: A, 4000: blank()}}, facts=facts_of(origin=2.0))
        assert run(tmp_path, fake, tasks) == []  # moved to 0, nothing lost
        assert decoded(tmp_path / "assets" / "subtitles" / "t01_s01.sup")[1:] == [
            (0.0, 1),
            (2.0, 0),
        ]


class TestWhatTheTimingDid:
    def test_what_is_kept_is_said_in_the_step_of_each_track(self, tmp_path: Path) -> None:
        _, tasks = movie(streams=(3, 5))
        frames = {1000: A, 2500: blank(), 4000: B, 5500: blank()}
        told: list[str] = []
        context = TaskContext(progress=lambda text, share: told.append(text))
        run(tmp_path, Fake({3: frames, 5: {2000: A, 3000: blank()}}), tasks, context=context)
        assert "Sous-titres du film 1, piste 1 (fre) : 2 écrans" in told
        assert "Sous-titres du film 1, piste 2 (fre) : 1 écran" in told

    def test_screens_that_are_merged_are_counted_and_lose_nothing(self, tmp_path: Path) -> None:
        """The same picture again 0.1 s after it went away is one display (the decoder of a player
        needs 0.2 s between two); nothing is lost, so there is no warning."""
        _, tasks = movie()
        told: list[str] = []
        context = TaskContext(progress=lambda text, share: told.append(text))
        frames = {1000: A, 2000: blank(), 2100: A, 3000: blank()}
        assert run(tmp_path, Fake({3: frames}), tasks, context=context) == []
        assert told[-1] == "Sous-titres du film 1, piste 1 (fre) : 1 écran, 1 fusionné"

    def test_a_screen_that_is_too_short_is_dropped_counted_and_warned_about(
        self, tmp_path: Path, decoded: Callable[[Path], list[tuple[float, int]]]
    ) -> None:
        _, tasks = movie()
        told: list[str] = []
        context = TaskContext(progress=lambda text, share: told.append(text))
        frames = {1000: A, 1100: blank(), 3000: B, 4000: blank()}  # A lasts 0.1 s
        (warning,) = run(tmp_path, Fake({3: frames}), tasks, context=context)
        assert told[-1] == "Sous-titres du film 1, piste 1 (fre) : 1 écran, 1 abandonné"
        assert warning == (
            "Sous-titres du film 1, piste 1 (fre) : 1 écran n'a pas pu être gravé "
            "(1 de moins de 0,2 s)"
        )
        assert [instant for instant, _ in decoded(tmp_path / "assets/subtitles/t01_s01.sup")] == [
            0.0,
            3.0,
            4.0,
        ]

    def test_a_screen_after_the_end_of_the_video_is_cut_counted_and_warned_about(
        self, tmp_path: Path
    ) -> None:
        _, tasks = movie(duration=5.0)
        frames = {1000: A, 2000: blank(), 6000: B, 7000: blank(), 8000: A, 9000: blank()}
        (warning,) = run(tmp_path, Fake({3: frames}), tasks)
        assert "2 écrans n'ont pas pu être gravés (2 après la fin de la vidéo)" in warning

    def test_a_screen_whose_end_is_not_believed_is_counted_and_says_so_without_a_warning(
        self, tmp_path: Path, decoded: Callable[[Path], list[tuple[float, int]]]
    ) -> None:
        """A caption that the stream ends 25 s after it came is shown for ten seconds: the step
        of the track says so, for it is not a screen that could not be written."""
        _, tasks = movie(duration=3600.0)
        told: list[str] = []
        context = TaskContext(progress=lambda text, share: told.append(text))
        frames = {1000: A, 26_000: blank(), 30_000: B, 32_000: blank()}
        assert run(tmp_path, Fake({3: frames}), tasks, context=context) == []
        assert (
            told[-1]
            == "Sous-titres du film 1, piste 1 (fre) : 2 écrans, 1 de plus de 20 s raccourci"
        )
        assert decoded(tmp_path / "assets/subtitles/t01_s01.sup")[1:] == [
            (1.0, 1),
            (11.0, 0),
            (30.0, 1),
            (32.0, 0),
        ]

    def test_the_screens_after_the_end_of_the_video_are_counted_in_the_step_too(
        self, tmp_path: Path
    ) -> None:
        _, tasks = movie(duration=5.0)
        told: list[str] = []
        context = TaskContext(progress=lambda text, share: told.append(text))
        frames = {1000: A, 2000: blank(), 6000: B, 7000: blank()}
        run(tmp_path, Fake({3: frames}), tasks, context=context)
        assert (
            told[-1] == "Sous-titres du film 1, piste 1 (fre) : 1 écran, 1 après la fin de la vidéo"
        )

    def test_a_last_display_with_no_end_lasts_ten_seconds_at_most(
        self, tmp_path: Path, decoded: Callable[[Path], list[tuple[float, int]]]
    ) -> None:
        _, tasks = movie(duration=3600.0)
        assert run(tmp_path, Fake({3: {1000: A}}), tasks) == []
        assert decoded(tmp_path / "assets/subtitles/t01_s01.sup")[1:] == [(1.0, 1), (11.0, 0)]

    def test_a_display_that_the_video_cuts_ends_with_it(
        self, tmp_path: Path, decoded: Callable[[Path], list[tuple[float, int]]]
    ) -> None:
        _, tasks = movie(duration=4.0)
        run(tmp_path, Fake({3: {1000: A}}), tasks)
        assert decoded(tmp_path / "assets/subtitles/t01_s01.sup")[1:] == [(1.0, 1), (4.0, 0)]

    def test_an_unknown_duration_cuts_nothing(
        self, tmp_path: Path, decoded: Callable[[Path], list[tuple[float, int]]]
    ) -> None:
        _, tasks = movie(duration=None)
        assert run(tmp_path, Fake({3: {50_000: A, 52_000: blank()}}), tasks) == []
        assert decoded(tmp_path / "assets/subtitles/t01_s01.sup")[1:] == [(50.0, 1), (52.0, 0)]


class TestATrackThatIsNotAPictureSubtitleAnyMore:
    """The plan trusts the analysis that the project holds; the file may have been replaced."""

    @pytest.mark.parametrize("codec", ["h264", "subrip", "hdmv_pgs_subtitle", "xsub", ""])
    def test_a_stream_that_is_something_else_is_refused_before_ffmpeg_reads_anything(
        self, tmp_path: Path, codec: str
    ) -> None:
        _, tasks = movie(streams=(3, 5))
        fake = Fake(
            {3: {1000: A}, 5: {1000: A}}, facts=facts_of(codecs={3: "dvd_subtitle", 5: codec})
        )
        with pytest.raises(SubtitleError, match=r"piste de sous-titres 2 du film 1.*film\.mkv"):
            run(tmp_path, fake, tasks)
        assert fake.extracted == []
        assert not (tmp_path / "assets" / "subtitles").exists()

    def test_a_stream_that_is_not_there_any_more_is_refused_too(self, tmp_path: Path) -> None:
        _, tasks = movie(streams=(3,))
        fake = Fake({3: {1000: A}}, facts=facts_of(codecs={0: "dvd_subtitle"}))
        with pytest.raises(SubtitleError, match=r"Relancez l.analyse"):
            run(tmp_path, fake, tasks)
        assert fake.extracted == []

    @pytest.mark.parametrize("codec", ["dvd_subtitle", "dvb_subtitle"])
    def test_both_kinds_of_pictures_are_accepted(self, tmp_path: Path, codec: str) -> None:
        _, tasks = movie(streams=(3,))
        fake = Fake({3: {1000: A, 3000: blank()}}, facts=facts_of(codecs={3: codec}))
        assert run(tmp_path, fake, tasks) == []
        assert len(fake.extracted) == 1


class TestFailuresAndStops:
    def test_a_stop_during_the_run_of_ffmpeg_comes_through(self, tmp_path: Path) -> None:
        _, tasks = movie()
        context = TaskContext(cancel=lambda: True)
        with pytest.raises(OperationCancelled):
            run(tmp_path, Fake({3: {1000: A}}), tasks, context=context)

    def test_a_stop_between_the_pictures_comes_through_and_writes_no_stream(
        self, tmp_path: Path
    ) -> None:
        _, tasks = movie()
        asked = iter([False, False, False, True])  # the cancellations asked, one for each look
        context = TaskContext(cancel=lambda: next(asked, True))
        frames = {1000 * k: (A if k % 2 else blank()) for k in range(1, 12)}
        with pytest.raises(OperationCancelled):
            run(tmp_path, Fake({3: frames}), tasks, context=context)
        assert not (tmp_path / "assets" / "subtitles" / "t01_s01.sup").exists()

    def test_every_picture_is_a_point_where_a_stop_is_heard(self, tmp_path: Path) -> None:
        """Not only every tenth: a stop asked while the pictures are read ends it at the next."""
        _, tasks = movie()
        looked = 0

        def cancel() -> bool:
            nonlocal looked
            looked += 1
            return looked > 5  # after the extraction's own look and the first reports

        frames = {1000 * k: (A if k % 2 else blank()) for k in range(1, 12)}
        with pytest.raises(OperationCancelled):
            run(tmp_path, Fake({3: frames}), tasks, context=TaskContext(cancel=cancel))
        assert looked == 6  # one more look was not made after the stop

    def test_an_error_of_the_tool_is_passed_on(self, tmp_path: Path) -> None:
        _, tasks = movie()
        fake = Fake({3: {}})

        def fail() -> None:
            raise RuntimeError("ffmpeg a échoué")

        fake.on_extract = fail
        with pytest.raises(RuntimeError, match="ffmpeg a échoué"):
            run(tmp_path, fake, tasks)

    def test_a_picture_of_the_wrong_size_stops_the_conversion(self, tmp_path: Path) -> None:
        _, tasks = movie()
        with pytest.raises(SubtitleError, match=r"16000\.png"):
            run(tmp_path, Fake({3: {1000: A}}, size=(32, 18)), tasks)

    def test_pictures_that_come_too_fast_for_a_player_are_dropped_not_a_crash(
        self, tmp_path: Path
    ) -> None:
        """What the writer refuses (screens too close, with no duration) is settled by the timing
        before it: a stream of such pictures is counted and warned about, never a ``PgsError``."""
        _, tasks = movie()
        frames = {1000: A, 1100: B, 1200: A, 1300: B, 5000: blank()}
        (warning,) = run(tmp_path, Fake({3: frames}), tasks)
        assert "3 écrans n'ont pas pu être gravés (3 de moins de 0,2 s)" in warning


class TestTheProgress:
    def test_it_goes_forward_and_ends_where_the_window_ends(self, tmp_path: Path) -> None:
        _, first = movie(1, (3, 5))
        _, second = movie(2, (3,))
        told: list[float] = []
        context = TaskContext(progress=lambda text, share: told.append(share))
        frames = {1000 * k: (A if k % 2 else blank()) for k in range(1, 40)}
        run(tmp_path, Fake({3: frames, 5: frames}), [*first, *second], context=context)
        assert told == sorted(told) and told[-1] == 1.0
        assert 0.0 <= told[0] < 0.1

    def test_each_movie_has_its_share_of_it(self, tmp_path: Path) -> None:
        _, first = movie(1, (3,))
        _, second = movie(2, (3,))
        told: list[tuple[str, float]] = []
        context = TaskContext(progress=lambda text, share: told.append((text, share)))
        run(tmp_path, Fake({3: {1000: A, 2000: blank()}}), [*first, *second], context=context)
        done = [share for text, share in told if text.endswith("2 écrans") or "1 écran" in text]
        assert done == [0.5, 1.0]


@pytest.mark.usefixtures("real_tools")
class TestARealStreamWhoseSubtitlesNothingEnds:
    """What the real decoders make of a VobSub whose subtitles are not ended: the stop command
    that says 0xFFFF (what ffmpeg's encoder writes for a cue whose length it is not told), and the
    subpicture with no stop command at all or a stop after no time (made by hand, see
    ``tests/encoders/vobsub_support.py``). Either way each display lasts until the next and the
    last ten seconds (the decoders' own measures are in ``tests/encoders/test_sub2video_real.py``).
    """

    def _starts_and_counts(
        self,
        tmp_path: Path,
        source: Path,
        decoded: Callable[[Path], list[tuple[float, int]]],
    ) -> list[tuple[float, int]]:
        _, tasks = movie(streams=(0,), source=str(source), audio=(), duration=3600.0)
        job = job_of(tmp_path / "assets", (1920, 1080))
        assert produce(job, tasks, tmp_path / "frames", TaskContext()) == []
        return decoded(tmp_path / "assets" / "subtitles" / "t01_s01.sup")[1:]  # after the clearing

    def test_a_stop_of_0xffff_is_no_end_each_display_lasts_until_the_next_and_the_last_ten_seconds(
        self,
        tmp_path: Path,
        bitmap_stream: Any,
        decoded: Callable[[Path], list[tuple[float, int]]],
    ) -> None:
        source = bitmap_stream("dvd", "mkv", CUES, ends=False)
        starts = [start for start, *_ in CUES]
        shown = self._starts_and_counts(tmp_path, source, decoded)
        assert [instant for instant, _ in shown] == pytest.approx(
            [*starts, starts[-1] + 10.0], abs=0.03
        )
        assert [count for _, count in shown] == [1, 1, 1, 1, 0]

    def test_a_subpicture_with_no_stop_command_at_all_is_not_lost(
        self,
        tmp_path: Path,
        decoded: Callable[[Path], list[tuple[float, int]]],
    ) -> None:
        """The decoder shows it for no time: its picture and the empty one come at the same
        moment (the converter once lost every such subtitle, and the disc had an empty track)."""
        source = vobsub_mkv(
            tmp_path / "nostop.mkv",
            [Subpicture(1000), Subpicture(4000, 300), Subpicture(9000, 200)],
        )
        shown = self._starts_and_counts(tmp_path, source, decoded)
        assert [instant for instant, _ in shown] == pytest.approx([1.0, 4.0, 9.0, 19.0], abs=0.03)
        assert [count for _, count in shown] == [1, 1, 1, 0]

    def test_those_that_have_a_stop_command_keep_their_own_end(
        self,
        tmp_path: Path,
        decoded: Callable[[Path], list[tuple[float, int]]],
    ) -> None:
        """A stop of 150 units is 1.7 s, which the decoder says with an empty picture; a stop of
        none (and a stop after no time) lasts until the next subpicture, or ten seconds."""
        source = vobsub_mkv(
            tmp_path / "mixed.mkv",
            [
                Subpicture(1000, stop_after=150),
                Subpicture(4000),
                Subpicture(12000, 200, stop_after=0),
            ],
        )
        shown = self._starts_and_counts(tmp_path, source, decoded)
        assert [instant for instant, _ in shown] == pytest.approx(
            [1.0, 2.7, 4.0, 12.0, 22.0], abs=0.03
        )
        assert [count for _, count in shown] == [1, 0, 1, 1, 0]
