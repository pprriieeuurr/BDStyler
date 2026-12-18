"""Compilation: the time offset of the tracks that BDStyler draws from a text.

Simulated writer, simulated rendering, as ``test_pipeline_subtitles.py`` (whose helpers they
are): ``bdmvkit.pgs.decode`` reads back the produced streams. What the offset does to the
cues is ``test_subtitle_shift.py``'s; here it is what reaches the stream and the report.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pytest

from bdstyler.bdmv.pgs import Display, write_pgs
from bdstyler.core import pipeline
from bdstyler.core.pipeline import Outcome
from bdstyler.core.video_format import apply_video_format
from bdstyler.models import (
    MediaInfo,
    Project,
    SubtitleStreamInfo,
    SubtitleTrack,
    Title,
    VideoFormat,
    VideoStreamInfo,
)
from bdstyler.subtitles import Block, Picture, SubtitleStyle, parse_srt, screens

from .test_pipeline_subtitles import SRT, Writer, box, compile_with, decoded

# The sample project cites videos: they must exist to be compiled.
pytestmark = pytest.mark.usefixtures("sample_media")

pytest.importorskip("bdmvkit.pgs")


def analysed(title: Title, seconds: float, *subtitles: SubtitleStreamInfo) -> None:
    """Gives the title an analysis, so that the end of its video is known (its chapters are
    brought back inside a video that is shorter than they say)."""
    for chapter in title.chapters:
        chapter.time_ms = min(chapter.time_ms, round(seconds * 500))
    title.media = MediaInfo(
        path=Path("films/demo.mkv"),
        duration_ms=round(seconds * 1000),
        video=VideoStreamInfo(index=0, codec="h264", width=1920, height=1080),
        subtitles=list(subtitles),
    )


@pytest.fixture
def srt(tmp_path: Path) -> Path:
    path = tmp_path / "film.fr.srt"
    path.write_text(SRT, encoding="utf-8")
    return path


def streams(
    project: Project, tmp_path: Path, **kwargs: Any
) -> tuple[Writer, pipeline.CompileReport]:
    writer = Writer()
    report = compile_with(project, tmp_path, writer, **kwargs)
    assert report.outcome is Outcome.SUCCEEDED, report.message
    return writer, report


def screens_of(data: bytes) -> list[float]:
    """The instants at which something is shown (not the clearings, not the opening)."""
    return [time for time, objects in decoded(data) if objects]


class TestAFileTrack:
    def test_a_positive_offset_delays_every_screen(
        self, sample_project: Project, srt: Path, tmp_path: Path
    ) -> None:
        sample_project.titles[0].subtitle_tracks = [
            SubtitleTrack(path=srt, language="fre", offset_ms=1500)
        ]
        writer, _ = streams(sample_project, tmp_path)
        assert decoded(writer.streams["t01_s01.sup"]) == [
            (0.0, 0),
            (2.5, 1),
            (3.5, 0),
            (4.5, 1),
            (5.5, 0),
            (6.5, 1),
            (7.5, 0),
        ]

    def test_a_negative_offset_advances_them_and_a_screen_may_begin_at_zero(
        self, sample_project: Project, srt: Path, tmp_path: Path
    ) -> None:
        sample_project.titles[0].subtitle_tracks = [SubtitleTrack(path=srt, offset_ms=-1000)]
        writer, _ = streams(sample_project, tmp_path)
        times = decoded(writer.streams["t01_s01.sup"])
        assert [(round(t, 3), n) for t, n in times if t > 0.001] == [
            (1.0, 0),
            (2.0, 1),
            (3.0, 0),
            (4.0, 1),
            (5.0, 0),
        ]
        assert times[1][1] == 1 and times[1][0] < 0.001  # the first cue: at 0

    def test_two_tracks_of_a_title_have_each_their_offset(
        self, sample_project: Project, srt: Path, tmp_path: Path
    ) -> None:
        sample_project.titles[0].subtitle_tracks = [
            SubtitleTrack(path=srt, language="fre", offset_ms=1500),
            SubtitleTrack(path=srt, language="eng", offset_ms=-800),
            SubtitleTrack(path=srt, language="ger"),
        ]
        writer, _ = streams(sample_project, tmp_path)
        assert screens_of(writer.streams["t01_s01.sup"]) == [2.5, 4.5, 6.5]
        assert [round(t, 4) for t in screens_of(writer.streams["t01_s02.sup"])] == [0.2, 2.2, 4.2]
        assert screens_of(writer.streams["t01_s03.sup"]) == [1.0, 3.0, 5.0]

    def test_an_offset_of_zero_writes_the_very_bytes_that_a_track_always_had(
        self, sample_project: Project, srt: Path, tmp_path: Path
    ) -> None:
        sample_project.titles[0].subtitle_tracks = [SubtitleTrack(path=srt, offset_ms=0)]
        writer, _ = streams(sample_project, tmp_path)
        style = SubtitleStyle()
        picture = box([], style)
        assert picture is not None
        shots = screens(parse_srt(SRT).cues)
        expected = tmp_path / "expected.sup"
        write_pgs(expected, [Display(shot.start, shot.end, picture) for shot in shots])
        assert writer.streams["t01_s01.sup"] == expected.read_bytes()

    def test_the_offset_is_the_same_on_a_720_disc(
        self, sample_project: Project, srt: Path, tmp_path: Path
    ) -> None:
        apply_video_format(sample_project, VideoFormat.HD_720)
        sample_project.titles[0].subtitle_tracks = [SubtitleTrack(path=srt, offset_ms=1500)]

        def low_box(blocks: Sequence[Block], style: SubtitleStyle) -> Picture | None:
            return Picture(bytes([255, 255, 255, 255]) * 800, 40, 20, 600, 640)  # inside 1280x720

        writer, _ = streams(sample_project, tmp_path, render=low_box)
        assert screens_of(writer.streams["t01_s01.sup"]) == [2.5, 4.5, 6.5]

    def test_the_cues_that_overlap_still_overlap_by_the_same_time(
        self, sample_project: Project, tmp_path: Path
    ) -> None:
        text = tmp_path / "overlap.srt"
        text.write_text(
            "1\n00:00:01,000 --> 00:00:04,000\nUn\n\n2\n00:00:02,000 --> 00:00:05,000\nDeux\n",
            encoding="utf-8",
        )
        plain, shifted = Writer(), Writer()
        sample_project.titles[0].subtitle_tracks = [SubtitleTrack(path=text)]
        compile_with(sample_project, tmp_path / "a", plain)
        sample_project.titles[0].subtitle_tracks = [SubtitleTrack(path=text, offset_ms=250)]
        compile_with(sample_project, tmp_path / "b", shifted)
        assert [t + 0.25 for t in screens_of(plain.streams["t01_s01.sup"])] == [
            pytest.approx(t) for t in screens_of(shifted.streams["t01_s01.sup"])
        ]


class TestATextTrackOfTheVideo:
    def test_the_offset_applies_to_the_text_extracted_from_the_video(
        self, sample_project: Project, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        film = sample_project.titles[0]
        analysed(film, 3600, SubtitleStreamInfo(index=3, codec="subrip", language="eng"))
        film.subtitle_tracks = [SubtitleTrack(stream_index=3, offset_ms=-800)]

        def extract(source: Path, outputs: dict[int, Path], **kwargs: Any) -> None:
            for path in outputs.values():
                path.write_text(SRT, encoding="utf-8")

        monkeypatch.setattr(pipeline, "extract_text_subtitles", extract)
        writer, _ = streams(sample_project, tmp_path)
        assert [round(t, 4) for t in screens_of(writer.streams["t01_s01.sup"])] == [0.2, 2.2, 4.2]

    def test_two_tracks_that_come_from_one_stream_have_each_their_offset(
        self, sample_project: Project, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        film = sample_project.titles[0]
        analysed(film, 3600, SubtitleStreamInfo(index=3, codec="subrip", language="eng"))
        film.subtitle_tracks = [
            SubtitleTrack(stream_index=3, offset_ms=500),
            SubtitleTrack(stream_index=3, offset_ms=-500),
        ]

        def extract(source: Path, outputs: dict[int, Path], **kwargs: Any) -> None:
            for path in outputs.values():
                path.write_text(SRT, encoding="utf-8")

        monkeypatch.setattr(pipeline, "extract_text_subtitles", extract)
        writer, _ = streams(sample_project, tmp_path)
        assert screens_of(writer.streams["t01_s01.sup"]) == [1.5, 3.5, 5.5]
        assert [round(t, 4) for t in screens_of(writer.streams["t01_s02.sup"])] == [0.5, 2.5, 4.5]


class TestWhatTheOffsetTakesOutOfTheVideo:
    """The track in SRT has cues at 1-2, 3-4 and 5-6 s; the video lasts 6 s."""

    def run(
        self, project: Project, srt: Path, tmp_path: Path, offset_ms: int
    ) -> tuple[Writer, list[str]]:
        analysed(project.titles[0], 6)
        project.titles[0].subtitle_tracks = [
            SubtitleTrack(path=srt, language="fre", offset_ms=offset_ms)
        ]
        writer, report = streams(project, tmp_path)
        return writer, list(report.warnings)

    def about_the_offset(self, warnings: list[str]) -> list[str]:
        return [each for each in warnings if "décalage" in each]

    def test_a_cue_pushed_before_the_start_is_counted_in_one_warning(
        self, sample_project: Project, srt: Path, tmp_path: Path
    ) -> None:
        writer, warnings = self.run(sample_project, srt, tmp_path, -2000)
        (note,) = self.about_the_offset(warnings)
        assert note == (
            "Sous-titres du film 1, piste 1 (fre) : 1 sous-titre repoussé hors de la vidéo "
            "par le décalage de -2000 ms : non gravé"
        )
        assert screens_of(writer.streams["t01_s01.sup"]) == [1.0, 3.0]

    def test_a_cue_pushed_past_the_end_is_counted_too(
        self, sample_project: Project, srt: Path, tmp_path: Path
    ) -> None:
        writer, warnings = self.run(sample_project, srt, tmp_path, 1500)
        (note,) = self.about_the_offset(warnings)
        assert "1 sous-titre repoussé" in note and "+1500 ms" in note
        assert screens_of(writer.streams["t01_s01.sup"]) == [2.5, 4.5]

    def test_several_are_said_in_the_plural(
        self, sample_project: Project, srt: Path, tmp_path: Path
    ) -> None:
        writer, warnings = self.run(sample_project, srt, tmp_path, -4000)
        (note,) = self.about_the_offset(warnings)
        assert "2 sous-titres repoussés" in note and "non gravés" in note
        assert screens_of(writer.streams["t01_s01.sup"]) == [1.0]

    def test_one_that_starts_at_the_end_and_one_that_ends_before_the_start_add_up(
        self, sample_project: Project, tmp_path: Path
    ) -> None:
        text = tmp_path / "x.srt"
        text.write_text(
            "1\n00:00:00,500 --> 00:00:01,000\nA\n\n2\n00:00:03,000 --> 00:00:04,000\nB\n\n"
            "3\n00:00:05,500 --> 00:00:05,900\nC\n",
            encoding="utf-8",
        )
        analysed(sample_project.titles[0], 6)
        sample_project.titles[0].subtitle_tracks = [SubtitleTrack(path=text, offset_ms=-1000)]
        _, report = streams(sample_project, tmp_path / "a")
        (note,) = self.about_the_offset(list(report.warnings))
        assert "1 sous-titre repoussé" in note  # the first one, before the start: nothing after
        sample_project.titles[0].subtitle_tracks = [SubtitleTrack(path=text, offset_ms=1000)]
        _, report = streams(sample_project, tmp_path / "b")
        (note,) = self.about_the_offset(list(report.warnings))
        assert "1 sous-titre repoussé" in note  # the last one: 6.5 s on a video of 6 s

    def test_nothing_is_said_for_a_track_that_is_not_shifted_even_with_cues_past_the_end(
        self, sample_project: Project, tmp_path: Path
    ) -> None:
        text = tmp_path / "x.srt"
        text.write_text(
            "1\n00:00:01,000 --> 00:00:02,000\nA\n\n2\n00:00:50,000 --> 00:00:51,000\nB\n",
            encoding="utf-8",
        )
        analysed(sample_project.titles[0], 6)
        sample_project.titles[0].subtitle_tracks = [SubtitleTrack(path=text)]
        writer, report = streams(sample_project, tmp_path)
        assert self.about_the_offset(list(report.warnings)) == []
        assert not any("repoussé" in each for each in report.warnings)
        assert screens_of(writer.streams["t01_s01.sup"]) == [1.0]

    def test_a_shifted_track_that_loses_nothing_says_nothing(
        self, sample_project: Project, srt: Path, tmp_path: Path
    ) -> None:
        _, warnings = self.run(sample_project, srt, tmp_path, 100)
        assert not any("repoussé" in each for each in warnings)

    def test_without_the_end_of_the_video_only_what_goes_before_the_start_is_counted(
        self, sample_project: Project, srt: Path, tmp_path: Path
    ) -> None:
        sample_project.titles[0].subtitle_tracks = [SubtitleTrack(path=srt, offset_ms=-2000)]
        _, report = streams(sample_project, tmp_path)
        (note,) = self.about_the_offset(list(report.warnings))
        assert "1 sous-titre repoussé" in note
        sample_project.titles[0].subtitle_tracks = [SubtitleTrack(path=srt, offset_ms=3_600_000)]
        _, report = streams(sample_project, tmp_path / "b")
        assert not any("repoussé" in each for each in report.warnings)  # nothing to be past


class TestAShiftedTextTrackBesideAConvertedPictureTrack:
    """The two producers share the progress, and each says what it could not write: the report
    of the compilation holds the sentences of both."""

    def test_the_warnings_of_the_text_track_survive_the_conversion_of_a_picture_track(
        self, sample_project: Project, srt: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        film = sample_project.titles[0]
        analysed(film, 6, SubtitleStreamInfo(index=3, codec="dvd_subtitle", language="eng"))
        film.subtitle_tracks = [
            SubtitleTrack(path=srt, language="fre", offset_ms=-4000),  # 2 cues out of the video
            SubtitleTrack(stream_index=3, language="eng"),  # a picture track, converted
        ]
        asked: list[str] = []

        def convert(job: Any, tasks: Any, folder: Path, context: Any) -> list[str]:
            asked.extend(sub.asset for _, _, sub in tasks)
            return ["PICTURE NOTE"]

        monkeypatch.setattr(pipeline, "produce_bitmap_subtitles", convert)
        _, report = streams(sample_project, tmp_path)
        assert asked == ["subtitles/t01_s02.sup"]
        assert "PICTURE NOTE" in report.warnings
        assert [each for each in report.warnings if "décalage" in each] == [
            "Sous-titres du film 1, piste 1 (fre) : 2 sous-titres repoussés hors de la vidéo "
            "par le décalage de -4000 ms : non gravés"
        ]


class TestTheStepsOfTheCompilation:
    def messages(self, project: Project, tmp_path: Path) -> list[str]:
        seen: list[tuple[str, float]] = []
        compile_with(project, tmp_path, Writer(), progress=lambda m, f: seen.append((m, f)))
        return [message for message, _ in seen]

    def test_the_step_of_a_shifted_track_names_the_offset(
        self, sample_project: Project, srt: Path, tmp_path: Path
    ) -> None:
        sample_project.titles[0].subtitle_tracks = [
            SubtitleTrack(path=srt, language="fre", offset_ms=1500)
        ]
        messages = self.messages(sample_project, tmp_path)
        assert "Sous-titres du film 1, piste 1 (fre), décalage de +1500 ms" in messages
        assert "Sous-titres du film 1, piste 1 (fre)" not in messages

    def test_a_negative_offset_is_signed(
        self, sample_project: Project, srt: Path, tmp_path: Path
    ) -> None:
        sample_project.titles[0].subtitle_tracks = [
            SubtitleTrack(path=srt, language="fre", offset_ms=-250)
        ]
        assert "Sous-titres du film 1, piste 1 (fre), décalage de -250 ms" in self.messages(
            sample_project, tmp_path
        )

    def test_the_step_of_a_track_that_is_not_shifted_is_what_it_was(
        self, sample_project: Project, srt: Path, tmp_path: Path
    ) -> None:
        sample_project.titles[0].subtitle_tracks = [SubtitleTrack(path=srt, language="fre")]
        messages = self.messages(sample_project, tmp_path)
        assert "Sous-titres du film 1, piste 1 (fre)" in messages
        assert not any("décalage" in message for message in messages)
        assert messages[-1] != "" and "Sous-titres prêts" in messages
