"""Chapters found in the video itself, without Qt: what to detect in a title, what the intervals
that ffmpeg finds mean for chapters, and the job that runs them (ffmpeg is faked, then real).
"""

from __future__ import annotations

import dataclasses
import random
import subprocess
import sys
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pytest

from bdstyler import i18n
from bdstyler.core import chapter_detection
from bdstyler.core.chapter_detection import (
    DEFAULT_MIN_GAP_MINUTES,
    MAX_GAP_MINUTES,
    MIN_GAP_MINUTES,
    DetectionRequest,
    Method,
    Sensitivity,
    audio_stream_for,
    detect_chapters,
    detections_for,
    intersect,
    marks_from_intervals,
    request_for,
)
from bdstyler.core.chapters import ChapterError
from bdstyler.core.frames import Unavailable, unavailable_text
from bdstyler.encoders.detection import Detection, Detector, Interval
from bdstyler.encoders.ffmpeg import FfmpegError
from bdstyler.models import Chapter, Title, TrackSelection
from bdstyler.tasks import OperationCancelled, TaskContext

if TYPE_CHECKING:
    from conftest import BreaksClip, RebuiltClip

TitleFactory = Callable[..., Title]

#: The languages that have a catalog, and the ones where the words of French must be gone.
LANGUAGES = ["en", "de", "es", "it"]
NO_AUDIO = "Ce fichier n'a pas de piste audio : la détection des silences est impossible."


def request(
    method: Method = Method.BLACK,
    *,
    sensitivity: Sensitivity = Sensitivity.NORMAL,
    duration_ms: int = 600_000,
    min_gap_ms: int = 30_000,
    video_stream: int | None = 0,
    audio_stream: int | None = 1,
    picture_stream: int = 0,
) -> DetectionRequest:
    """A request for the file ``film.mkv``; the streams that the method does not read are left
    out, so that most calls need no more than the method. The picture stream is always there."""
    return DetectionRequest(
        path=Path("film.mkv").absolute(),
        duration_ms=duration_ms,
        method=method,
        sensitivity=sensitivity,
        min_gap_ms=min_gap_ms,
        video_stream=None if method is Method.SILENCE else video_stream,
        audio_stream=audio_stream if method.needs_audio else None,
        picture_stream=picture_stream,
    )


# --------------------------------------------------------------------------- #
# Method and Sensitivity
# --------------------------------------------------------------------------- #
#: The French source of each choice: what the catalogs translate.
_SOURCE: dict[Method | Sensitivity, str] = {
    Method.BLACK: "Images noires",
    Method.SILENCE: "Silences",
    Method.BLACK_AND_SILENCE: "Noir et silence",
    Method.SCENES: "Changements de scène",
    Sensitivity.LOW: "Basse",
    Sensitivity.NORMAL: "Normale",
    Sensitivity.HIGH: "Haute",
}


class TestChoices:
    def test_the_methods_in_the_order_they_are_shown(self) -> None:
        assert [method.value for method in Method] == [
            "black",
            "silence",
            "black_and_silence",
            "scenes",
        ]
        assert [method.label for method in Method] == [
            "Images noires",
            "Silences",
            "Noir et silence",
            "Changements de scène",
        ]

    def test_the_sensitivities_in_the_order_they_are_shown(self) -> None:
        assert [level.value for level in Sensitivity] == ["low", "normal", "high"]
        assert [level.label for level in Sensitivity] == ["Basse", "Normale", "Haute"]

    def test_the_methods_that_listen(self) -> None:
        assert {method for method in Method if method.needs_audio} == {
            Method.SILENCE,
            Method.BLACK_AND_SILENCE,
        }

    def test_what_the_interface_proposes(self) -> None:
        assert DEFAULT_MIN_GAP_MINUTES == 2.0
        assert (MIN_GAP_MINUTES, MAX_GAP_MINUTES) == (0.5, 240.0)
        assert MIN_GAP_MINUTES <= DEFAULT_MIN_GAP_MINUTES <= MAX_GAP_MINUTES

    @pytest.mark.parametrize("name", LANGUAGES)
    def test_the_texts_follow_the_language_of_the_interface(
        self, name: str, language: None
    ) -> None:
        assert i18n.install(name) == name
        choices = [*Method, *Sensitivity]
        labels = [choice.label for choice in choices]
        assert labels == [i18n.tr(_SOURCE[choice]) for choice in choices]
        # nothing is left empty, and the choices of one list are told apart
        assert all(labels)
        assert len(set(labels[:4])) == 4
        assert len(set(labels[4:])) == 3

    def test_the_english_names(self, language: None) -> None:
        i18n.install("en")
        assert [method.label for method in Method] == [
            "Black frames",
            "Silences",
            "Black and silence",
            "Scene changes",
        ]
        assert [level.label for level in Sensitivity] == ["Low", "Normal", "High"]

    def test_the_texts_are_not_translated_at_import(self, language: None) -> None:
        # the tables hold the French text, which is translated when it is read
        i18n.install("en")
        assert Method.BLACK.label == "Black frames"
        i18n.install("fr")
        assert Method.BLACK.label == "Images noires"


# --------------------------------------------------------------------------- #
# DetectionRequest
# --------------------------------------------------------------------------- #
class TestRequestObject:
    def test_it_is_a_frozen_value(self) -> None:
        asked = request()
        with pytest.raises(dataclasses.FrozenInstanceError):
            asked.min_gap_ms = 1  # type: ignore[misc]
        assert asked == request()
        assert hash(asked) == hash(request())

    @pytest.mark.parametrize("duration_ms", [0, -1])
    def test_a_video_has_a_duration(self, duration_ms: int) -> None:
        with pytest.raises(ValueError, match="duration"):
            request(duration_ms=duration_ms)

    @pytest.mark.parametrize("min_gap_ms", [0, -30_000])
    def test_the_gap_is_at_least_a_millisecond(self, min_gap_ms: int) -> None:
        with pytest.raises(ValueError, match="gap"):
            request(min_gap_ms=min_gap_ms)

    @pytest.mark.parametrize(
        ("method", "video", "audio"),
        [
            (Method.BLACK, None, None),
            (Method.BLACK, 0, 1),
            (Method.SCENES, None, None),
            (Method.SCENES, 0, 1),
            (Method.SILENCE, 0, 1),
            (Method.SILENCE, None, None),
            (Method.BLACK_AND_SILENCE, 0, None),
            (Method.BLACK_AND_SILENCE, None, 1),
        ],
    )
    def test_the_streams_are_those_the_method_reads(
        self, method: Method, video: int | None, audio: int | None
    ) -> None:
        with pytest.raises(ValueError, match="stream"):
            DetectionRequest(
                path=Path("film.mkv"),
                duration_ms=1000,
                method=method,
                sensitivity=Sensitivity.NORMAL,
                min_gap_ms=1,
                video_stream=video,
                audio_stream=audio,
                picture_stream=0,
            )

    @pytest.mark.parametrize("method", list(Method))
    def test_the_picture_stream_is_there_whatever_the_method(self, method: Method) -> None:
        # a silence is put on the clock of the picture: it needs the stream of the picture
        # even when the method does not read it (it is required, not optional)
        asked = request(method, picture_stream=4)
        assert asked.picture_stream == 4
        assert (asked.video_stream is None) == (method is Method.SILENCE)

    def test_a_request_cannot_leave_the_picture_stream_out(self) -> None:
        with pytest.raises(TypeError, match="picture_stream"):
            DetectionRequest(  # type: ignore[call-arg]
                path=Path("film.mkv"),
                duration_ms=1000,
                method=Method.BLACK,
                sensitivity=Sensitivity.NORMAL,
                min_gap_ms=1,
                video_stream=0,
                audio_stream=None,
            )

    def test_a_stream_index_is_not_negative(self) -> None:
        with pytest.raises(ValueError, match="stream index"):
            request(picture_stream=-1)


# --------------------------------------------------------------------------- #
# detections_for
# --------------------------------------------------------------------------- #
#: (threshold, shortest interval in seconds) of each detector at each level.
LEVELS = {
    Detector.BLACK: {
        Sensitivity.LOW: (0.06, 0.8),
        Sensitivity.NORMAL: (0.10, 0.5),
        Sensitivity.HIGH: (0.15, 0.3),
    },
    Detector.SILENCE: {
        Sensitivity.LOW: (-45.0, 2.0),
        Sensitivity.NORMAL: (-35.0, 1.5),
        Sensitivity.HIGH: (-30.0, 1.0),
    },
    Detector.SCENES: {
        Sensitivity.LOW: (25.0, 0.0),
        Sensitivity.NORMAL: (10.0, 0.0),
        Sensitivity.HIGH: (5.0, 0.0),
    },
}


class TestDetections:
    @pytest.mark.parametrize("level", list(Sensitivity))
    @pytest.mark.parametrize(
        ("method", "detectors"),
        [
            (Method.BLACK, [(Detector.BLACK, 3)]),
            (Method.SILENCE, [(Detector.SILENCE, 7)]),
            (Method.BLACK_AND_SILENCE, [(Detector.BLACK, 3), (Detector.SILENCE, 7)]),
            (Method.SCENES, [(Detector.SCENES, 3)]),
        ],
        ids=[method.value for method in Method],
    )
    def test_the_detections_of_each_method_and_level(
        self, method: Method, detectors: list[tuple[Detector, int]], level: Sensitivity
    ) -> None:
        asked = request(method, sensitivity=level, video_stream=3, audio_stream=7)
        assert detections_for(asked) == [
            Detection(detector, stream, *LEVELS[detector][level]) for detector, stream in detectors
        ]

    def test_the_numbers_of_the_default_level_are_the_checked_ones(self) -> None:
        # what was verified on the files of the issue: black d=0.5 pix_th=0.10, silence
        # -35 dB d=1.5, scenes 10
        black, silence = detections_for(request(Method.BLACK_AND_SILENCE))
        assert (black.threshold, black.min_duration_s) == (0.10, 0.5)
        assert (silence.threshold, silence.min_duration_s) == (-35.0, 1.5)
        (scenes,) = detections_for(request(Method.SCENES))
        assert scenes.threshold == 10.0

    @pytest.mark.parametrize("detector", list(Detector))
    def test_a_higher_sensitivity_finds_more(self, detector: Detector) -> None:
        low, normal, high = (LEVELS[detector][level] for level in Sensitivity)
        if detector is Detector.SCENES:  # a cut with a lower score is easier to find
            assert low[0] > normal[0] > high[0]
        else:  # a lighter grey (a louder sound) and a shorter interval still count
            assert low[0] < normal[0] < high[0]
            assert low[1] > normal[1] > high[1]

    def test_every_method_reads_each_stream_once(self) -> None:
        # ffmpeg's detection command refuses a stream that two detections share
        for method in Method:
            streams = [d.stream for d in detections_for(request(method, audio_stream=1))]
            assert len(streams) == len(set(streams))


# --------------------------------------------------------------------------- #
# audio_stream_for
# --------------------------------------------------------------------------- #
class TestAudioStream:
    def test_the_first_track_of_the_title(self, analysed_title: TitleFactory) -> None:
        assert audio_stream_for(analysed_title(audio=[1, 2, 3])) == 1

    def test_the_tracks_are_taken_in_the_order_of_the_list(
        self, analysed_title: TitleFactory
    ) -> None:
        title = analysed_title(audio=[1, 2, 3])
        title.audio_tracks.reverse()
        assert audio_stream_for(title) == 3

    def test_a_track_that_is_not_checked_does_not_play(self, analysed_title: TitleFactory) -> None:
        title = analysed_title(audio=[1, 2, 3])
        title.audio_tracks[0].enabled = False
        assert audio_stream_for(title) == 2
        title.audio_tracks[1].enabled = False
        assert audio_stream_for(title) == 3

    def test_a_stream_that_the_file_does_not_have_is_skipped(
        self, analysed_title: TitleFactory
    ) -> None:
        title = analysed_title(audio=[1, 2])
        title.audio_tracks.insert(0, TrackSelection(stream_index=9))
        assert audio_stream_for(title) == 1

    def test_nothing_checked_gives_the_first_stream_of_the_file(
        self, analysed_title: TitleFactory
    ) -> None:
        # what the disc does too: with no track checked, the first one of the file is played
        title = analysed_title(audio=[4, 2])
        for track in title.audio_tracks:
            track.enabled = False
        assert audio_stream_for(title) == 4

    def test_no_track_at_all_gives_the_first_stream_of_the_file(
        self, analysed_title: TitleFactory
    ) -> None:
        title = analysed_title(audio=[4, 2])
        title.audio_tracks.clear()
        assert audio_stream_for(title) == 4

    def test_only_unknown_streams_give_the_first_stream_of_the_file(
        self, analysed_title: TitleFactory
    ) -> None:
        title = analysed_title(audio=[1])
        title.audio_tracks = [TrackSelection(stream_index=8), TrackSelection(stream_index=9)]
        assert audio_stream_for(title) == 1

    def test_a_file_without_sound_gives_none(self, analysed_title: TitleFactory) -> None:
        assert audio_stream_for(analysed_title()) is None

    def test_a_title_that_was_not_analysed_gives_none(self) -> None:
        assert audio_stream_for(Title(source_path=Path("film.mkv"))) is None


# --------------------------------------------------------------------------- #
# request_for
# --------------------------------------------------------------------------- #
class TestRequestFor:
    @pytest.mark.parametrize("method", list(Method))
    def test_a_request_holds_what_the_job_needs(
        self, method: Method, analysed_title: TitleFactory
    ) -> None:
        title = analysed_title(600_000, index=2, audio=[5, 6])
        asked = request_for(title, method, Sensitivity.HIGH, 90_000)
        assert asked == DetectionRequest(
            path=title.source_path.absolute(),  # type: ignore[union-attr]
            duration_ms=600_000,
            method=method,
            sensitivity=Sensitivity.HIGH,
            min_gap_ms=90_000,
            video_stream=None if method is Method.SILENCE else 2,
            audio_stream=5 if method.needs_audio else None,
            picture_stream=2,  # the picture, whatever the method reads
        )

    def test_the_path_is_absolute(self, analysed_title: TitleFactory) -> None:
        title = analysed_title()
        assert request_for(title, Method.BLACK, Sensitivity.NORMAL, 1).path.is_absolute()

    def test_a_relative_path_is_made_absolute(
        self,
        analysed_title: TitleFactory,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        title = analysed_title()
        monkeypatch.chdir(tmp_path)
        assert title.source_path is not None
        title.source_path = Path(title.source_path.name)
        asked = request_for(title, Method.BLACK, Sensitivity.NORMAL, 1)
        assert asked.path == Path.cwd() / title.source_path

    def test_the_gap_is_taken_as_it_is(self, analysed_title: TitleFactory) -> None:
        # the range of the interface is its own (the spin box): one second is a gap for a short
        # clip, and a gap longer than the video only leaves the first chapter
        title = analysed_title(22_000)
        for gap in (1, 1000, 30_000, 10**9):
            asked = request_for(title, Method.BLACK, Sensitivity.NORMAL, gap)
            assert asked.min_gap_ms == gap

    @pytest.mark.parametrize("gap", [0, -1, -120_000])
    def test_a_gap_below_a_millisecond_is_a_mistake_of_the_caller(
        self, gap: int, analysed_title: TitleFactory
    ) -> None:
        with pytest.raises(ValueError, match="gap") as raised:
            request_for(analysed_title(), Method.BLACK, Sensitivity.NORMAL, gap)
        assert not isinstance(raised.value, ChapterError)

    @pytest.mark.parametrize(
        ("reason", "make"),
        [
            (Unavailable.SLOT, lambda title: setattr(title, "source_path", None)),
            (Unavailable.NOT_ANALYSED, lambda title: setattr(title, "media", None)),
            (Unavailable.NO_VIDEO, lambda title: setattr(title.media, "video", None)),
        ],
        ids=["a slot", "not analysed", "no video"],
    )
    @pytest.mark.parametrize("method", list(Method))
    def test_what_cannot_show_a_picture_cannot_be_detected(
        self,
        method: Method,
        reason: Unavailable,
        make: Callable[[Title], None],
        analysed_title: TitleFactory,
    ) -> None:
        title = analysed_title(audio=[1])
        make(title)
        with pytest.raises(ChapterError) as raised:
            request_for(title, method, Sensitivity.NORMAL, 1000)
        assert str(raised.value) == unavailable_text(reason)

    @pytest.mark.parametrize("method", list(Method))
    def test_a_file_that_is_gone_is_told(
        self, method: Method, analysed_title: TitleFactory
    ) -> None:
        title = analysed_title(audio=[1], write=False)
        with pytest.raises(ChapterError) as raised:
            request_for(title, method, Sensitivity.NORMAL, 1000)
        assert str(raised.value) == unavailable_text(Unavailable.MISSING)

    def test_a_duration_that_is_unknown_is_told(self, analysed_title: TitleFactory) -> None:
        title = analysed_title(0, audio=[1])
        with pytest.raises(ChapterError) as raised:
            request_for(title, Method.BLACK, Sensitivity.NORMAL, 1000)
        assert str(raised.value) == unavailable_text(Unavailable.NOT_ANALYSED)

    @pytest.mark.parametrize("method", [Method.SILENCE, Method.BLACK_AND_SILENCE])
    def test_a_file_without_sound_has_no_silence_to_find(
        self, method: Method, analysed_title: TitleFactory
    ) -> None:
        with pytest.raises(ChapterError) as raised:
            request_for(analysed_title(), method, Sensitivity.NORMAL, 1000)
        assert str(raised.value) == NO_AUDIO

    @pytest.mark.parametrize("method", [Method.BLACK, Method.SCENES])
    def test_a_file_without_sound_can_still_be_cut_by_the_picture(
        self, method: Method, analysed_title: TitleFactory
    ) -> None:
        asked = request_for(analysed_title(), method, Sensitivity.NORMAL, 1000)
        assert asked.audio_stream is None
        assert asked.video_stream == 0

    def test_a_silence_is_counted_on_the_clock_of_the_picture_of_the_title(
        self, analysed_title: TitleFactory
    ) -> None:
        # the method reads no picture, but the marks are time from the start of the picture
        title = analysed_title(600_000, index=2, audio=[5, 6])
        asked = request_for(title, Method.SILENCE, Sensitivity.NORMAL, 1000)
        assert (asked.video_stream, asked.audio_stream, asked.picture_stream) == (None, 5, 2)

    def test_the_text_for_no_sound_is_translated(
        self, analysed_title: TitleFactory, language: None
    ) -> None:
        i18n.install("en")
        with pytest.raises(ChapterError, match="no audio track"):
            request_for(analysed_title(), Method.SILENCE, Sensitivity.NORMAL, 1000)

    def test_the_sound_that_counts_is_the_one_the_disc_plays_first(
        self, analysed_title: TitleFactory
    ) -> None:
        title = analysed_title(audio=[1, 2])
        title.audio_tracks.reverse()
        asked = request_for(title, Method.SILENCE, Sensitivity.NORMAL, 1000)
        assert asked.audio_stream == 2

    def test_the_picture_that_is_shorter_than_the_file_sets_the_duration(
        self, analysed_title: TitleFactory
    ) -> None:
        # the sound can outlast the picture: a chapter after the picture is refused at compile
        title = analysed_title(60_000, duration_ms=45_000)
        asked = request_for(title, Method.BLACK, Sensitivity.NORMAL, 1000)
        assert asked.duration_ms == 45_000

    def test_a_stream_that_is_longer_than_the_file_does_not_stretch_it(
        self, analysed_title: TitleFactory
    ) -> None:
        title = analysed_title(60_000, duration_ms=70_000)
        assert request_for(title, Method.BLACK, Sensitivity.NORMAL, 1000).duration_ms == 60_000

    def test_a_stream_without_duration_leaves_the_duration_of_the_file(
        self, analysed_title: TitleFactory
    ) -> None:
        title = analysed_title(60_000)
        assert request_for(title, Method.BLACK, Sensitivity.NORMAL, 1000).duration_ms == 60_000

    def test_it_is_a_snapshot(self, analysed_title: TitleFactory, tmp_path: Path) -> None:
        title = analysed_title(60_000, audio=[1, 2])
        original = title.source_path
        asked = request_for(title, Method.BLACK_AND_SILENCE, Sensitivity.NORMAL, 5000)
        before = dataclasses.replace(asked)
        title.source_path = tmp_path / "other.mkv"
        title.audio_tracks.reverse()
        assert title.media is not None
        title.media.duration_ms = 5000
        assert title.media.video is not None
        title.media.video.index = 4
        assert asked == before
        assert original is not None
        assert asked.path == original.absolute()
        assert (asked.duration_ms, asked.video_stream, asked.audio_stream) == (60_000, 0, 1)
        assert asked.picture_stream == 0


# --------------------------------------------------------------------------- #
# intersect
# --------------------------------------------------------------------------- #
def spans(*pairs: tuple[float, float | None]) -> list[Interval]:
    return [Interval(start, end) for start, end in pairs]


class TestIntersect:
    def test_a_partial_overlap(self) -> None:
        assert intersect(spans((1, 5)), spans((3, 8)), 20) == spans((3, 5))

    def test_one_inside_the_other(self) -> None:
        assert intersect(spans((1, 10)), spans((3, 4)), 20) == spans((3, 4))
        assert intersect(spans((3, 4)), spans((1, 10)), 20) == spans((3, 4))

    def test_the_same_interval(self) -> None:
        assert intersect(spans((2, 6)), spans((2, 6)), 20) == spans((2, 6))

    def test_intervals_that_only_touch_have_nothing_in_common(self) -> None:
        assert intersect(spans((1, 5)), spans((5, 8)), 20) == []
        assert intersect(spans((5, 8)), spans((1, 5)), 20) == []

    def test_intervals_apart_have_nothing_in_common(self) -> None:
        assert intersect(spans((1, 2)), spans((3, 4)), 20) == []

    def test_a_cut_is_not_an_overlap(self) -> None:
        assert intersect(spans((3, 3)), spans((1, 5)), 20) == []

    def test_several_overlaps(self) -> None:
        black = spans((1, 4), (6, 9), (12, 20))
        silence = spans((3, 7), (8, 13), (15, 16))
        assert intersect(black, silence, 30) == spans((3, 4), (6, 7), (8, 9), (12, 13), (15, 16))

    def test_one_interval_over_several(self) -> None:
        assert intersect(spans((0, 100)), spans((1, 2), (5, 6), (9, 10)), 100) == spans(
            (1, 2), (5, 6), (9, 10)
        )

    def test_an_open_end_is_closed_at_the_duration(self) -> None:
        assert intersect(spans((10, None)), spans((12, 15)), 22) == spans((12, 15))
        assert intersect(spans((10, None)), spans((12, None)), 22) == spans((12, 22))
        assert intersect(spans((10, None)), spans((20, 21), (21.5, None)), 22) == spans(
            (20, 21), (21.5, 22)
        )

    def test_an_interval_that_starts_after_the_duration_overlaps_nothing(self) -> None:
        assert intersect(spans((30, None)), spans((25, None)), 22) == []

    def test_an_empty_list_has_nothing_in_common_with_anything(self) -> None:
        assert intersect([], spans((1, 2)), 10) == []
        assert intersect(spans((1, 2)), [], 10) == []
        assert intersect([], [], 10) == []

    def test_the_inputs_are_left_alone(self) -> None:
        first, second = spans((1, 5), (7, None)), spans((3, 8))
        intersect(first, second, 10)
        assert first == spans((1, 5), (7, None))
        assert second == spans((3, 8))

    @pytest.mark.parametrize("seed", range(40))
    def test_it_is_what_a_scan_of_every_cell_finds_and_does_not_depend_on_the_order(
        self, seed: int
    ) -> None:
        # intervals on a grid of whole seconds, apart (as one detector gives them); a cell
        # is in the result when both lists cover it, and the overlaps are the runs of such cells
        rng = random.Random(seed)
        duration = 40

        def draw() -> list[Interval]:
            found, at = [], rng.randint(0, 3)
            while at < duration and rng.random() < 0.85:
                length = rng.randint(1, 8)
                end = at + length
                found.append(Interval(at, None if end >= duration and rng.random() < 0.5 else end))
                at = end + rng.randint(1, 5)
            return found

        first, second = draw(), draw()

        def covered(intervals: Sequence[Interval]) -> set[int]:
            return {
                cell
                for interval in intervals
                for cell in range(int(interval.start_s), int(_end(interval)))
            }

        def _end(interval: Interval) -> float:
            return duration if interval.end_s is None else interval.end_s

        cells = sorted(covered(first) & covered(second))
        runs: list[Interval] = []
        for cell in cells:
            if runs and runs[-1].end_s == cell:
                runs[-1] = Interval(runs[-1].start_s, cell + 1)
            else:
                runs.append(Interval(cell, cell + 1))
        assert intersect(first, second, duration) == runs
        assert intersect(second, first, duration) == runs


# --------------------------------------------------------------------------- #
# marks_from_intervals
# --------------------------------------------------------------------------- #
class TestMarks:
    def test_the_end_of_each_black_picture(self) -> None:
        found = [spans((4.005, 5.045), (12.005, 13.525))]
        assert marks_from_intervals(Method.BLACK, found, 22_000) == [5045, 13525]

    def test_the_end_of_each_silence(self) -> None:
        found = [spans((4.00533, 6.00535), (15.0053, 17.0054))]
        assert marks_from_intervals(Method.SILENCE, found, 22_000) == [6005, 17005]

    def test_what_lasts_to_the_end_ends_with_the_video(self) -> None:
        # a mark equal to the duration: chapters_from_marks drops it, no chapter is created there
        found = [spans((4, 5), (20.525, None))]
        assert marks_from_intervals(Method.BLACK, found, 22_000) == [5000, 22_000]
        assert marks_from_intervals(Method.SILENCE, found, 22_000) == [5000, 22_000]

    def test_a_cut_is_the_instant_of_the_cut(self) -> None:
        found = [spans((4.005, 4.005), (5.045, 5.045), (19.005, 19.005))]
        assert marks_from_intervals(Method.SCENES, found, 22_000) == [4005, 5045, 19005]

    def test_a_black_picture_and_a_silence_give_the_end_of_their_overlap(self) -> None:
        black = spans((4.005, 5.045), (12.005, 13.525), (20.525, None))
        silence = spans((4.00533, 6.00535), (15.0053, 17.0054), (20.0053, None))
        # the black one ends first (5.045); the one that is open at the end of both ends with
        # the video
        assert marks_from_intervals(Method.BLACK_AND_SILENCE, [black, silence], 22_000) == [
            5045,
            22_000,
        ]

    def test_a_silence_that_ends_first_gives_its_end(self) -> None:
        black = spans((10, 20))
        silence = spans((8, 12))
        assert marks_from_intervals(Method.BLACK_AND_SILENCE, [black, silence], 30_000) == [12_000]

    def test_a_black_picture_and_a_silence_apart_give_nothing(self) -> None:
        found = [spans((1, 2)), spans((5, 6))]
        assert marks_from_intervals(Method.BLACK_AND_SILENCE, found, 30_000) == []

    @pytest.mark.parametrize(
        ("seconds", "milliseconds"),
        [
            (4.005, 4005),
            (1.005, 1005),  # 1.005 * 1000 is 1004.9999999999999
            (4.031, 4031),  # 4030.9999999999995
            (5.04533, 5045),
            (6.00535, 6005),
            (7200.04, 7_200_040),
            (0.0, 0),
            (0.0004, 0),
            (0.9999, 999),
            (1.0, 1000),
            (-3.0, 0),  # never negative
        ],
    )
    def test_milliseconds_are_rounded_down(self, seconds: float, milliseconds: int) -> None:
        found = [spans((seconds, seconds))]
        assert marks_from_intervals(Method.SCENES, found, 10_000_000) == [milliseconds]

    def test_a_black_picture_from_the_start_ends_where_it_ends(self) -> None:
        assert marks_from_intervals(Method.BLACK, [spans((0, 2))], 60_000) == [2000]

    def test_no_interval_gives_no_mark(self) -> None:
        for method in (Method.BLACK, Method.SILENCE, Method.SCENES):
            assert marks_from_intervals(method, [[]], 60_000) == []
        assert marks_from_intervals(Method.BLACK_AND_SILENCE, [[], []], 60_000) == []

    @pytest.mark.parametrize(
        ("method", "count"),
        [
            (Method.BLACK, 0),
            (Method.BLACK, 2),
            (Method.SCENES, 3),
            (Method.BLACK_AND_SILENCE, 1),
            (Method.BLACK_AND_SILENCE, 3),
        ],
    )
    def test_the_results_are_those_of_the_detections_of_the_method(
        self, method: Method, count: int
    ) -> None:
        # one list of intervals for each detection that was asked: no more, no less
        with pytest.raises(ValueError):
            marks_from_intervals(method, [[] for _ in range(count)], 60_000)

    def test_the_input_is_left_alone(self) -> None:
        found = [spans((4, 5), (8, None))]
        marks_from_intervals(Method.BLACK, found, 22_000)
        assert found == [spans((4, 5), (8, None))]


# --------------------------------------------------------------------------- #
# detect_chapters, with a fake run_detection
# --------------------------------------------------------------------------- #
class FakeRun:
    """Stands for ``run_detection``: records the call, reports some progress, answers."""

    def __init__(self, results: list[list[Interval]], *, fractions: Sequence[float] = ()) -> None:
        self.results = results
        self.fractions = fractions
        self.calls: list[tuple[Any, ...]] = []
        self.kwargs: dict[str, Any] = {}
        self.after: Callable[[], None] | None = None

    def __call__(self, source: Path, detections: Sequence[Detection], **kwargs: Any) -> Any:
        self.calls.append((source, list(detections)))
        self.kwargs = kwargs
        for fraction in self.fractions:
            kwargs["on_fraction"](fraction)
        if self.after is not None:
            self.after()
        return self.results


class Recorder:
    """A ``TaskContext`` that remembers the progress it was told."""

    def __init__(self, *, stop: bool = False) -> None:
        self.stop = stop
        self.reports: list[tuple[str, float]] = []
        self.context = TaskContext(
            progress=lambda message, fraction: self.reports.append((message, fraction)),
            cancel=lambda: self.stop,
        )


@pytest.fixture
def fake_run(monkeypatch: pytest.MonkeyPatch) -> Callable[..., FakeRun]:
    def install(results: list[list[Interval]], **kwargs: Any) -> FakeRun:
        fake = FakeRun(results, **kwargs)
        monkeypatch.setattr(chapter_detection, "run_detection", fake)
        return fake

    return install


class TestDetectChapters:
    def test_it_asks_ffmpeg_for_the_detections_of_the_request(
        self, fake_run: Callable[..., FakeRun]
    ) -> None:
        fake = fake_run([[]])
        asked = request(Method.BLACK, duration_ms=123_456, video_stream=2)
        detect_chapters(asked)
        assert fake.calls == [(asked.path, detections_for(asked))]
        assert fake.kwargs["duration_s"] == 123.456

    @pytest.mark.parametrize("method", list(Method))
    def test_the_picture_stream_goes_to_ffmpeg_whatever_the_method(
        self, method: Method, fake_run: Callable[..., FakeRun]
    ) -> None:
        # the silences are put on the clock of the picture: the stream of the picture is given
        # even for the method that reads no picture
        fake = fake_run([[], []] if method is Method.BLACK_AND_SILENCE else [[]])
        detect_chapters(request(method, video_stream=2, audio_stream=5, picture_stream=3))
        assert fake.kwargs["picture_stream"] == 3

    def test_the_progress_names_the_file_and_reaches_the_context(
        self, fake_run: Callable[..., FakeRun]
    ) -> None:
        fake_run([[]], fractions=[0.25, 0.5, 1.0])
        recorder = Recorder()
        detect_chapters(request(), recorder.context)
        message = "Recherche des chapitres dans « film.mkv »…"
        assert recorder.reports == [(message, 0.0), (message, 0.25), (message, 0.5), (message, 1.0)]

    def test_the_message_is_in_the_language_of_the_interface(
        self, fake_run: Callable[..., FakeRun], language: None
    ) -> None:
        fake_run([[]])
        i18n.install("en")
        recorder = Recorder()
        detect_chapters(request(), recorder.context)
        assert recorder.reports[0] == ("Looking for chapters in “film.mkv”…", 0.0)

    def test_the_cancellation_is_given_to_ffmpeg(self, fake_run: Callable[..., FakeRun]) -> None:
        fake = fake_run([[]])
        recorder = Recorder()
        detect_chapters(request(), recorder.context)
        assert fake.kwargs["cancel"] is recorder.context.cancel

    def test_a_stop_asked_before_the_start_runs_nothing(
        self, fake_run: Callable[..., FakeRun]
    ) -> None:
        fake = fake_run([[]])
        with pytest.raises(OperationCancelled):
            detect_chapters(request(), Recorder(stop=True).context)
        assert fake.calls == []

    def test_a_stop_that_ffmpeg_reports_goes_up(self, fake_run: Callable[..., FakeRun]) -> None:
        fake_run([[]]).after = _raise(OperationCancelled())
        with pytest.raises(OperationCancelled):
            detect_chapters(request(), Recorder().context)

    def test_a_stop_asked_during_the_last_poll_is_not_forgotten(
        self, fake_run: Callable[..., FakeRun]
    ) -> None:
        # ffmpeg ends on its own just as the user stops: the result must be thrown away
        fake = fake_run([spans((10, 11))])
        recorder = Recorder()
        fake.after = lambda: setattr(recorder, "stop", True)
        with pytest.raises(OperationCancelled):
            detect_chapters(request(), recorder.context)

    def test_it_runs_without_a_context(self, fake_run: Callable[..., FakeRun]) -> None:
        fake_run([spans((130, 131))])
        chapters = detect_chapters(request(duration_ms=600_000, min_gap_ms=120_000))
        assert [chapter.time_ms for chapter in chapters] == [0, 131_000]

    def test_a_cut_every_thirty_seconds_with_a_gap_of_two_minutes_gives_a_chapter_every_two_minutes(
        self, fake_run: Callable[..., FakeRun]
    ) -> None:
        cuts = [Interval(t, t) for t in range(30, 3600, 30)]
        fake_run([cuts])
        chapters = detect_chapters(
            request(Method.SCENES, duration_ms=3_600_000, min_gap_ms=120_000)
        )
        assert [chapter.time_ms for chapter in chapters] == list(range(0, 3_600_000, 120_000))

    def test_the_chapters_are_named_in_the_language_of_the_interface(
        self, fake_run: Callable[..., FakeRun], language: None
    ) -> None:
        fake_run([spans((130, 131), (300, 301))])
        asked = request(duration_ms=600_000, min_gap_ms=60_000)
        assert [chapter.name for chapter in detect_chapters(asked)] == [
            "Chapitre 1",
            "Chapitre 2",
            "Chapitre 3",
        ]
        i18n.install("en")
        assert [chapter.name for chapter in detect_chapters(asked)] == [
            "Chapter 1",
            "Chapter 2",
            "Chapter 3",
        ]

    def test_nothing_found_gives_the_first_chapter_only(
        self, fake_run: Callable[..., FakeRun]
    ) -> None:
        fake_run([[]])
        assert detect_chapters(request()) == [Chapter(time_ms=0, name="Chapitre 1")]

    def test_what_lasts_to_the_end_makes_no_chapter(self, fake_run: Callable[..., FakeRun]) -> None:
        fake_run([spans((500, None))])
        asked = request(duration_ms=600_000, min_gap_ms=30_000)
        assert detect_chapters(asked) == [Chapter(time_ms=0, name="Chapitre 1")]

    def test_the_marks_stay_inside_the_picture(self, fake_run: Callable[..., FakeRun]) -> None:
        # the sound lasts longer than the picture: a silence that ends after the picture (45 s)
        # does not put a chapter beyond it
        fake_run([spans((10, 20), (30, 38), (40, 50))])
        asked = request(Method.SILENCE, duration_ms=45_000, min_gap_ms=5000)
        assert [chapter.time_ms for chapter in detect_chapters(asked)] == [0, 20_000, 38_000]

    def test_a_black_picture_and_a_silence_together(self, fake_run: Callable[..., FakeRun]) -> None:
        black, silence = spans((100, 105), (200, 210)), spans((90, 103), (400, 405))
        fake = fake_run([black, silence])
        asked = request(Method.BLACK_AND_SILENCE, duration_ms=600_000, min_gap_ms=30_000)
        assert [chapter.time_ms for chapter in detect_chapters(asked)] == [0, 103_000]
        assert [d.detector for d in fake.calls[0][1]] == [Detector.BLACK, Detector.SILENCE]

    def test_the_errors_of_the_pass_go_up(self, fake_run: Callable[..., FakeRun]) -> None:
        fake_run([[]]).after = _raise(RuntimeError("boom"))
        with pytest.raises(RuntimeError, match="boom"):
            detect_chapters(request())


def _raise(error: Exception) -> Callable[[], None]:
    def fail() -> None:
        raise error

    return fail


# --------------------------------------------------------------------------- #
# No Qt
# --------------------------------------------------------------------------- #
def test_the_detection_imports_without_qt() -> None:
    # the Android application bundles it (everything but gui/), and it has neither Qt nor the
    # disc writer
    code = (
        "import sys\n"
        "import bdstyler.core.chapter_detection, bdstyler.core.chapters\n"
        "import bdstyler.encoders.detection\n"
        "print(','.join(m for m in ('PySide6', 'shiboken6', 'bdmvkit', 'udfkit') "
        "if m in sys.modules))\n"
    )
    done = subprocess.run(
        [sys.executable, "-I", "-c", code], capture_output=True, text=True, check=False
    )
    assert done.returncode == 0, done.stderr
    assert done.stdout.strip() == ""


# --------------------------------------------------------------------------- #
# Against real clips
# --------------------------------------------------------------------------- #
#: What each clip is made of: container, shift of the time stamps, and the seconds by which the
#: sound and the picture start after the other (a capture whose streams do not start together).
CLIPS = [
    pytest.param("mkv", None, 0, 0, id="mkv"),
    pytest.param("mp4", None, 0, 0, id="mp4"),
    pytest.param("ts", None, 0, 0, id="ts"),
    pytest.param("m2ts", None, 0, 0, id="m2ts"),
    pytest.param("ts", 10, 0, 0, id="ts+10s"),
    pytest.param("ts", None, 0.5, 0, id="ts-sound-late"),
    pytest.param("ts", None, 0, 0.5, id="ts-picture-late"),
    pytest.param("m2ts", None, 0, 0.5, id="m2ts-picture-late"),
    pytest.param("ts", 10, 0.5, 0, id="ts+10s-sound-late"),
    pytest.param("mkv", None, 0.5, 0, id="mkv-sound-late"),
    pytest.param("mkv", None, 0, 0.5, id="mkv-picture-late"),
    pytest.param("mp4", None, 0, 0.5, id="mp4-picture-late"),
]
#: One second: the clips last 22 s (a gap of the interface would leave no chapter at all).
GAP_MS = 1000

FoundAt = Callable[..., list[int]]


@pytest.fixture(scope="module")
def found_at(analysed_clip: Callable[[BreaksClip | RebuiltClip], Title]) -> FoundAt:
    """``found_at(clip, method, sensitivity=NORMAL, gap_ms=GAP_MS)``: the chapters of ``clip`` by
    a real ffmpeg, as instants in ms (each run is made once per module)."""
    runs: dict[tuple[Path, Method, Sensitivity, int], tuple[int, ...]] = {}

    def look(
        clip: BreaksClip | RebuiltClip,
        method: Method,
        sensitivity: Sensitivity = Sensitivity.NORMAL,
        gap_ms: int = GAP_MS,
    ) -> list[int]:
        key = (clip.path, method, sensitivity, gap_ms)
        if key not in runs:
            asked = request_for(analysed_clip(clip), method, sensitivity, gap_ms)
            runs[key] = tuple(chapter.time_ms for chapter in detect_chapters(asked))
        return list(runs[key])

    return look


def assert_near(found: Sequence[int], expected: Sequence[float], tolerance_s: float = 0.1) -> None:
    assert len(found) == len(expected), (found, expected)
    for time_ms, seconds in zip(found, expected, strict=True):
        assert abs(time_ms / 1000 - seconds) <= tolerance_s, (found, expected)


@pytest.mark.usefixtures("real_tools")
@pytest.mark.parametrize(("container", "offset", "sound_delay", "picture_delay"), CLIPS)
class TestRealClips:
    """The marks are on the clock of the picture, whatever the container and whichever of the
    sound and the picture starts first: that is where a chapter of the disc is."""

    def test_black_pictures(
        self,
        container: str,
        offset: float | None,
        sound_delay: float,
        picture_delay: float,
        breaks_clip: Callable[..., BreaksClip],
        found_at: FoundAt,
    ) -> None:
        clip = breaks_clip(container, offset, audio_delay=sound_delay, video_delay=picture_delay)
        chapters = found_at(clip, Method.BLACK)
        # the chapter is where the black ends; the black that lasts to the end of the clip
        # ends with the clip and makes none
        assert_near(chapters, [0.0, *clip.black_ends])

    def test_silences(
        self,
        container: str,
        offset: float | None,
        sound_delay: float,
        picture_delay: float,
        breaks_clip: Callable[..., BreaksClip],
        found_at: FoundAt,
    ) -> None:
        clip = breaks_clip(container, offset, audio_delay=sound_delay, video_delay=picture_delay)
        assert_near(found_at(clip, Method.SILENCE), [0.0, *clip.silence_ends])

    def test_a_black_picture_and_a_silence_together(
        self,
        container: str,
        offset: float | None,
        sound_delay: float,
        picture_delay: float,
        breaks_clip: Callable[..., BreaksClip],
        found_at: FoundAt,
    ) -> None:
        # only the first black (4-5 s) is silent too: the one at 12-13.5 s has sound, the
        # silence at 15-17 s has a picture
        clip = breaks_clip(container, offset, audio_delay=sound_delay, video_delay=picture_delay)
        assert_near(found_at(clip, Method.BLACK_AND_SILENCE), [0.0, clip.black_ends[0]])

    def test_scene_changes(
        self,
        container: str,
        offset: float | None,
        sound_delay: float,
        picture_delay: float,
        breaks_clip: Callable[..., BreaksClip],
        found_at: FoundAt,
    ) -> None:
        clip = breaks_clip(container, offset, audio_delay=sound_delay, video_delay=picture_delay)
        chapters = found_at(clip, Method.SCENES)
        assert len(chapters) >= 6
        # the cuts that are no black edge of 0.3 s nor the end of the clip: 4, 5, 12, 13.5, 19 s
        for cut in (clip.scene_cuts[index] for index in (0, 1, 4, 5, 6)):
            assert any(abs(time_ms / 1000 - cut) <= 0.1 for time_ms in chapters), (cut, chapters)

    def test_the_methods_that_share_a_clock_agree_on_a_silence_and_a_black_picture(
        self,
        container: str,
        offset: float | None,
        sound_delay: float,
        picture_delay: float,
        breaks_clip: Callable[..., BreaksClip],
        found_at: FoundAt,
    ) -> None:
        # the same black picture, found alone and in the pass that listens, is at the same time:
        # the sound that starts before or after the picture moves neither
        clip = breaks_clip(container, offset, audio_delay=sound_delay, video_delay=picture_delay)
        both = found_at(clip, Method.BLACK_AND_SILENCE)
        assert abs(both[1] - found_at(clip, Method.BLACK)[1]) <= 5


@pytest.mark.usefixtures("real_tools")
@pytest.mark.parametrize("method", list(Method))
def test_a_transport_stream_that_starts_at_ten_seconds_gives_the_same_chapters(
    method: Method, breaks_clip: Callable[..., BreaksClip], found_at: FoundAt
) -> None:
    # the marks are time from the start of the video, not the time stamps of the file
    plain, shifted = breaks_clip("ts"), breaks_clip("ts", 10)
    here, there = found_at(plain, method), found_at(shifted, method)
    assert len(here) == len(there)
    assert all(abs(a - b) <= 1 for a, b in zip(here, there, strict=True)), (here, there)
    assert here[-1] < 22_000


@pytest.mark.usefixtures("real_tools")
@pytest.mark.parametrize("change", ["size", "layout"])
class TestRealClipsThatAreRebuilt:
    """A picture that changes size or a sound that changes layout half way (the programme and the
    adverts of a capture) makes ffmpeg build new filters: the chapters of what comes before the
    change are still there, and a black picture or a silence that goes across it is one."""

    def test_black_pictures(
        self, rebuilt_clip: Callable[[str], RebuiltClip], found_at: FoundAt, change: str
    ) -> None:
        clip = rebuilt_clip(change)
        assert_near(found_at(clip, Method.BLACK), [0.0, *clip.black_ends])

    def test_silences(
        self, rebuilt_clip: Callable[[str], RebuiltClip], found_at: FoundAt, change: str
    ) -> None:
        clip = rebuilt_clip(change)
        assert_near(found_at(clip, Method.SILENCE), [0.0, *clip.silence_ends])

    def test_a_black_picture_and_a_silence_together(
        self, rebuilt_clip: Callable[[str], RebuiltClip], found_at: FoundAt, change: str
    ) -> None:
        clip = rebuilt_clip(change)
        assert_near(found_at(clip, Method.BLACK_AND_SILENCE), [0.0, *clip.both_ends])

    def test_scene_changes(
        self, rebuilt_clip: Callable[[str], RebuiltClip], found_at: FoundAt, change: str
    ) -> None:
        clip = rebuilt_clip(change)
        assert_near(found_at(clip, Method.SCENES), [0.0, *clip.scene_cuts])


@pytest.mark.usefixtures("real_tools", "ffmpeg_8_1_log")
@pytest.mark.parametrize("method", list(Method))
def test_an_ffmpeg_that_names_its_detectors_by_their_place_in_the_graph_gives_the_chapters(
    method: Method,
    breaks_clip: Callable[..., BreaksClip],
    analysed_clip: Callable[[BreaksClip], Title],
) -> None:
    # ffmpeg 8.1 and later: ``[Parsed_blackdetect_1 @ …]`` in front of a finding, not the name of
    # the filter. Not through ``found_at``, which keeps what an earlier test found with the other.
    clip = breaks_clip("mkv")
    asked = request_for(analysed_clip(clip), method, Sensitivity.NORMAL, GAP_MS)
    found = [chapter.time_ms for chapter in detect_chapters(asked)]
    if method is Method.SCENES:
        assert len(found) >= 6
        for cut in (clip.scene_cuts[index] for index in (0, 1, 4, 5, 6)):
            assert any(abs(time_ms / 1000 - cut) <= 0.1 for time_ms in found), (cut, found)
    else:
        ends = {
            Method.BLACK: clip.black_ends,
            Method.SILENCE: clip.silence_ends,
            Method.BLACK_AND_SILENCE: clip.black_ends[:1],
        }[method]
        assert_near(found, [0.0, *ends])


@pytest.mark.usefixtures("real_tools")
class TestRealClipsOneContainer:
    def test_the_chapters_are_named_from_the_first(
        self,
        breaks_clip: Callable[..., BreaksClip],
        analysed_clip: Callable[[BreaksClip], Title],
    ) -> None:
        clip = breaks_clip("mkv")
        asked = request_for(analysed_clip(clip), Method.BLACK, Sensitivity.NORMAL, GAP_MS)
        assert [chapter.name for chapter in detect_chapters(asked)] == [
            "Chapitre 1",
            "Chapitre 2",
            "Chapitre 3",
        ]

    def test_a_gap_of_two_minutes_leaves_the_first_chapter_only(
        self, breaks_clip: Callable[..., BreaksClip], found_at: FoundAt
    ) -> None:
        # what the interface proposes (2 min) on a clip of 22 s: nothing is far enough
        clip = breaks_clip("mkv")
        gap = round(DEFAULT_MIN_GAP_MINUTES * 60_000)
        for method in Method:
            assert found_at(clip, method, gap_ms=gap) == [0], method

    def test_a_high_sensitivity_finds_the_short_black_picture(
        self, breaks_clip: Callable[..., BreaksClip], found_at: FoundAt
    ) -> None:
        clip = breaks_clip("mkv")
        normal = found_at(clip, Method.BLACK, Sensitivity.NORMAL)
        high = found_at(clip, Method.BLACK, Sensitivity.HIGH)
        assert_near(normal, [0.0, *clip.black_ends])
        assert_near(high, [0.0, 5.0, clip.short_black[1], 13.5])

    def test_a_low_sensitivity_finds_fewer_silences(
        self, breaks_clip: Callable[..., BreaksClip], found_at: FoundAt
    ) -> None:
        # the silence of 2 s is at the limit of the lowest level: it is not found
        clip = breaks_clip("mkv")
        assert len(found_at(clip, Method.SILENCE, Sensitivity.LOW)) < len(
            found_at(clip, Method.SILENCE, Sensitivity.NORMAL)
        )

    def test_a_gap_keeps_the_first_chapter_of_a_cluster(
        self, breaks_clip: Callable[..., BreaksClip], found_at: FoundAt
    ) -> None:
        # cuts at 4, 5, 9, 9.3, 12, 13.5, 19 and 20.5 s: with 2.5 s between chapters, the ones
        # at 5 s, 9.3 s, 13.5 s and 20.5 s go (they follow a kept one too closely)
        clip = breaks_clip("mkv")
        chapters = found_at(clip, Method.SCENES, gap_ms=2500)
        assert_near(chapters, [0.0, 4.0, 9.0, 12.0, 19.0])

    def test_a_picture_that_ends_before_the_file_does_not_get_a_chapter_after_it(
        self,
        breaks_clip: Callable[..., BreaksClip],
        analysed_clip: Callable[[BreaksClip], Title],
    ) -> None:
        # the black picture from 12 s ends at 13.5 s: a title whose picture is 13 s long (the
        # analysis says so) cannot have a chapter there
        title = analysed_clip(breaks_clip("mkv"))
        assert title.media is not None
        assert title.media.video is not None
        title.media.video.duration_ms = 13_000
        # (the analysis gives the end of the picture too when it is past its length: by the
        # 5 ms of the AC-3 sound of ffmpeg 6, which starts before 0)
        title.media.video.end_ms = None
        asked = request_for(title, Method.BLACK, Sensitivity.NORMAL, GAP_MS)
        assert asked.duration_ms == 13_000
        assert_near([chapter.time_ms for chapter in detect_chapters(asked)], [0.0, 5.0])

    def test_the_sound_that_counts_is_the_first_one_checked(
        self,
        breaks_clip: Callable[..., BreaksClip],
        analysed_clip: Callable[[BreaksClip], Title],
    ) -> None:
        # a file with no track checked and one stream: that one is read (no error from ffmpeg)
        title = analysed_clip(breaks_clip("mkv"))
        for track in title.audio_tracks:
            track.enabled = False
        asked = request_for(title, Method.SILENCE, Sensitivity.NORMAL, GAP_MS)
        assert asked.audio_stream == 1
        assert_near([chapter.time_ms for chapter in detect_chapters(asked)], [0.0, 6.0, 17.0])

    @pytest.mark.parametrize("method", [Method.BLACK, Method.SILENCE, Method.BLACK_AND_SILENCE])
    def test_a_stop_leaves_no_ffmpeg_behind(
        self,
        method: Method,
        breaks_clip: Callable[..., BreaksClip],
        analysed_clip: Callable[[BreaksClip], Title],
        spawned: list[subprocess.Popen[str]],
    ) -> None:
        title = analysed_clip(breaks_clip("ts", None, video_delay=0.5))
        asked = request_for(title, method, Sensitivity.NORMAL, GAP_MS)
        before = len(spawned)  # (ffprobe, which read the clip)

        def stop_once_ffmpeg_runs() -> bool:
            return len(spawned) > before

        with pytest.raises(OperationCancelled):
            detect_chapters(asked, TaskContext(cancel=stop_once_ffmpeg_runs))
        assert len(spawned) > before  # ffmpeg did start: the stop came while it ran
        assert all(process.poll() is not None for process in spawned), [p.args for p in spawned]

    def test_a_failure_leaves_no_ffmpeg_behind(
        self,
        breaks_clip: Callable[..., BreaksClip],
        analysed_clip: Callable[[BreaksClip], Title],
        spawned: list[subprocess.Popen[str]],
    ) -> None:
        # a title whose analysis names a picture that the file does not have (it changed since)
        title = analysed_clip(breaks_clip("mkv"))
        assert title.media is not None and title.media.video is not None
        title.media.video.index = 5
        asked = request_for(title, Method.SILENCE, Sensitivity.NORMAL, GAP_MS)
        assert asked.picture_stream == 5
        before = len(spawned)
        with pytest.raises(FfmpegError, match=r"0:5"):
            detect_chapters(asked)
        assert len(spawned) > before
        assert all(process.poll() is not None for process in spawned), [p.args for p in spawned]
