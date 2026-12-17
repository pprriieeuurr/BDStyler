"""Compilation: the forced flag of the tracks that BDStyler draws from a text (a file or a text
stream of the video) and of the pictures of a DVD or a DVB recording that it converts.

Simulated writer and rendering as ``test_pipeline_subtitles.py`` (whose helpers they are); the
streams that are produced are read back by the reader of the compositions of
``tests/bdmv/pgs_flags_support.py``, which shares nothing with the writer. What a copied track does
is the writer of the disc's (``tests/bdmv/test_pgs_forced.py`` checks the rewriting).
"""

from __future__ import annotations

import dataclasses
import hashlib
from pathlib import Path
from typing import Any

import pytest

from bdstyler.core import pipeline
from bdstyler.core.pipeline import Outcome
from bdstyler.core.video_format import apply_video_format
from bdstyler.models import Project, SubtitleStreamInfo, SubtitleTrack, VideoFormat
from bdstyler.subtitles import Picture

from ..bdmv.pgs_flags_support import FORCED, compositions
from .bitmap_support import Fake, blank, movie, picture
from .test_bitmap_subtitles import A, B, run
from .test_pipeline_subtitle_offset import analysed
from .test_pipeline_subtitles import SRT, Writer, compile_with

# The sample project cites videos: they must exist to be compiled.
pytestmark = pytest.mark.usefixtures("sample_media")

pytest.importorskip("bdmvkit.pgs")


@pytest.fixture
def srt(tmp_path: Path) -> Path:
    path = tmp_path / "film.fr.srt"
    path.write_text(SRT, encoding="utf-8")
    return path


def flags(data: bytes) -> list[int]:
    """The flags of every object that the stream shows, in order."""
    return [obj.flags for each in compositions(data) for obj in each.objects]


def streams(project: Project, tmp_path: Path, **kwargs: Any) -> Writer:
    writer = Writer()
    report = compile_with(project, tmp_path, writer, **kwargs)
    assert report.outcome is Outcome.SUCCEEDED, report.message
    return writer


def extract_text(monkeypatch: pytest.MonkeyPatch) -> None:
    def extract(source: Path, outputs: dict[int, Path], **kwargs: Any) -> None:
        for path in outputs.values():
            path.write_text(SRT, encoding="utf-8")

    monkeypatch.setattr(pipeline, "extract_text_subtitles", extract)


class TestAFileTrack:
    def test_a_forced_file_has_the_flag_on_every_object(
        self, sample_project: Project, srt: Path, tmp_path: Path
    ) -> None:
        sample_project.titles[0].subtitle_tracks = [SubtitleTrack(path=srt, forced=True)]
        writer = streams(sample_project, tmp_path)
        assert flags(writer.streams["t01_s01.sup"]) == [FORCED] * 3

    def test_a_file_that_is_not_forced_has_none(
        self, sample_project: Project, srt: Path, tmp_path: Path
    ) -> None:
        sample_project.titles[0].subtitle_tracks = [SubtitleTrack(path=srt)]
        writer = streams(sample_project, tmp_path)
        assert flags(writer.streams["t01_s01.sup"]) == [0] * 3

    def test_only_the_forced_track_of_a_title_has_it(
        self, sample_project: Project, srt: Path, tmp_path: Path
    ) -> None:
        sample_project.titles[0].subtitle_tracks = [
            SubtitleTrack(path=srt, language="fre"),
            SubtitleTrack(path=srt, language="eng", forced=True),
            SubtitleTrack(path=srt, language="ger"),
        ]
        writer = streams(sample_project, tmp_path)
        assert [flags(writer.streams[f"t01_s0{k}.sup"]) for k in (1, 2, 3)] == [
            [0] * 3,
            [FORCED] * 3,
            [0] * 3,
        ]

    def test_the_flag_changes_nothing_else_of_the_stream(
        self, sample_project: Project, srt: Path, tmp_path: Path
    ) -> None:
        sample_project.titles[0].subtitle_tracks = [SubtitleTrack(path=srt)]
        plain = streams(sample_project, tmp_path / "a").streams["t01_s01.sup"]
        sample_project.titles[0].subtitle_tracks = [SubtitleTrack(path=srt, forced=True)]
        forced = streams(sample_project, tmp_path / "b").streams["t01_s01.sup"]
        assert len(plain) == len(forced)
        assert sum(a != b for a, b in zip(plain, forced, strict=True)) == 3  # one byte a screen

    def test_a_track_that_is_not_forced_is_written_as_it_always_was(
        self, sample_project: Project, srt: Path, tmp_path: Path
    ) -> None:
        """The digest is that of the stream of this SRT before the flag existed."""
        sample_project.titles[0].subtitle_tracks = [SubtitleTrack(path=srt)]
        data = streams(sample_project, tmp_path).streams["t01_s01.sup"]
        assert hashlib.sha256(data).hexdigest() == PLAIN_FILE

    def test_it_is_the_same_on_a_720_disc(
        self, sample_project: Project, srt: Path, tmp_path: Path
    ) -> None:
        apply_video_format(sample_project, VideoFormat.HD_720)
        sample_project.titles[0].subtitle_tracks = [
            SubtitleTrack(path=srt, forced=True),
            SubtitleTrack(path=srt),
        ]

        def low_box(blocks: Any, style: Any) -> Picture:
            return Picture(bytes([255, 255, 255, 255]) * 800, 40, 20, 600, 640)

        writer = streams(sample_project, tmp_path, render=low_box)
        assert flags(writer.streams["t01_s01.sup"]) == [FORCED] * 3
        assert flags(writer.streams["t01_s02.sup"]) == [0] * 3

    def test_it_goes_with_a_shifted_and_coloured_track(
        self, sample_project: Project, srt: Path, tmp_path: Path
    ) -> None:
        sample_project.titles[0].subtitle_tracks = [
            SubtitleTrack(path=srt, forced=True, offset_ms=1500)
        ]
        writer = streams(sample_project, tmp_path)
        assert flags(writer.streams["t01_s01.sup"]) == [FORCED] * 3
        shown = [each.pts / 90_000 for each in compositions(writer.streams["t01_s01.sup"])]
        assert [t for t in shown if t > 0] == [2.5, 3.5, 4.5, 5.5, 6.5, 7.5]


class TestATextTrackOfTheVideo:
    def test_a_forced_stream_is_written_with_the_flag(
        self, sample_project: Project, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        film = sample_project.titles[0]
        analysed(film, 3600, SubtitleStreamInfo(index=3, codec="subrip", forced=True))
        film.subtitle_tracks = [SubtitleTrack(stream_index=3, forced=True)]
        extract_text(monkeypatch)
        writer = streams(sample_project, tmp_path)
        assert flags(writer.streams["t01_s01.sup"]) == [FORCED] * 3

    def test_two_tracks_of_one_stream_are_forced_one_by_one(
        self, sample_project: Project, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        film = sample_project.titles[0]
        analysed(film, 3600, SubtitleStreamInfo(index=3, codec="subrip", language="eng"))
        film.subtitle_tracks = [
            SubtitleTrack(stream_index=3),
            SubtitleTrack(stream_index=3, forced=True),
        ]
        extract_text(monkeypatch)
        writer = streams(sample_project, tmp_path)
        assert flags(writer.streams["t01_s01.sup"]) == [0] * 3
        assert flags(writer.streams["t01_s02.sup"]) == [FORCED] * 3

    def test_a_copied_track_is_not_produced_so_it_has_nothing_to_flag(
        self, sample_project: Project, srt: Path, tmp_path: Path
    ) -> None:
        film = sample_project.titles[0]
        analysed(film, 3600, SubtitleStreamInfo(index=4, codec="hdmv_pgs_subtitle"))
        film.subtitle_tracks = [
            SubtitleTrack(stream_index=4, forced=True),
            SubtitleTrack(path=srt, forced=True),
        ]
        writer = streams(sample_project, tmp_path)
        assert list(writer.streams) == ["t01_s02.sup"]  # the copied track has no stream here
        assert flags(writer.streams["t01_s02.sup"]) == [FORCED] * 3


class TestAConvertedPictureTrack:
    SOUND = {1000: A, 2500: blank(), 4000: B, 5500: blank()}

    def forced(self, forced: tuple[bool, ...]) -> Any:
        _, tasks = movie(streams=(3, 5)[: len(forced)])
        return [
            (title, number, dataclasses.replace(sub, forced=forced[number - 1]))
            for title, number, sub in tasks
        ]

    def stream(self, tmp_path: Path, number: int = 1) -> bytes:
        return (tmp_path / f"assets/subtitles/t01_s{number:02d}.sup").read_bytes()

    def test_a_forced_track_has_the_flag_on_every_object(self, tmp_path: Path) -> None:
        run(tmp_path, Fake({3: self.SOUND}), self.forced((True,)))
        assert flags(self.stream(tmp_path)) == [FORCED] * 2

    def test_a_track_that_is_not_forced_has_none(self, tmp_path: Path) -> None:
        run(tmp_path, Fake({3: self.SOUND}), self.forced((False,)))
        assert flags(self.stream(tmp_path)) == [0] * 2

    def test_a_plan_that_says_nothing_is_a_track_that_is_not_forced(self, tmp_path: Path) -> None:
        _, plain = movie()
        run(tmp_path / "a", Fake({3: self.SOUND}), plain)
        run(tmp_path / "b", Fake({3: self.SOUND}), self.forced((False,)))
        assert self.stream(tmp_path / "a") == self.stream(tmp_path / "b")

    def test_two_tracks_of_a_title_one_forced(self, tmp_path: Path) -> None:
        run(tmp_path, Fake({3: self.SOUND, 5: self.SOUND}), self.forced((False, True)))
        assert flags(self.stream(tmp_path, 1)) == [0] * 2
        assert flags(self.stream(tmp_path, 2)) == [FORCED] * 2

    def test_the_flag_changes_nothing_else_of_the_stream(self, tmp_path: Path) -> None:
        run(tmp_path / "a", Fake({3: self.SOUND}), self.forced((False,)))
        run(tmp_path / "b", Fake({3: self.SOUND}), self.forced((True,)))
        plain, forced = self.stream(tmp_path / "a"), self.stream(tmp_path / "b")
        assert len(plain) == len(forced)
        assert sum(a != b for a, b in zip(plain, forced, strict=True)) == 2

    def test_a_forced_track_with_an_offset_still_carries_the_flag(self, tmp_path: Path) -> None:
        tasks = [
            (title, number, dataclasses.replace(sub, forced=True, offset_ms=1500))
            for title, number, sub in movie()[1]
        ]
        run(tmp_path, Fake({3: self.SOUND}), tasks)
        assert flags(self.stream(tmp_path)) == [FORCED] * 2
        assert [each.pts / 90_000 for each in compositions(self.stream(tmp_path))][1] == 2.5

    def test_it_is_the_same_on_a_720_disc(self, tmp_path: Path) -> None:
        frame = (1280, 720)
        sound = {1000: picture(frame=frame), 2500: blank(frame), 4000: picture(frame=frame)}
        run(tmp_path, Fake({3: sound}), self.forced((True,)), frame=frame)
        assert flags(self.stream(tmp_path)) == [FORCED] * 2


#: sha256 of the stream that the SRT of these tests gave before the flag existed (the simulated
#: rendering is a white rectangle): recorded on the commit that precedes it.
PLAIN_FILE = "5598b2f799107c0dddd07232dd671339bc742b706487d96ec196dd308491531a"
