"""Compilation: the PGS streams of the picture subtitles (DVD, DVB) are made before the disc is
written, as those of the text subtitles are, and without the renderer of the text.

A simulated writer and a stand-in for ffprobe and ffmpeg (pictures that are PNG files written by the
test); one test reads a real stream made by ffmpeg's own ``dvdsub`` encoder through the real tools.
The whole compilation of a disc is in ``tests/integration/test_bitmap_subtitles.py``.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from bdstyler.bdmv.plan import SubtitleSource, compile_project
from bdstyler.core import bitmap_subtitles
from bdstyler.core.pipeline import CompileSettings, Outcome, PipelineError, execute, prepare
from bdstyler.encoders.ffmpeg import FfmpegError
from bdstyler.encoders.ffprobe import ProbeError
from bdstyler.models import (
    Project,
    SubtitleStreamInfo,
    SubtitleTrack,
    Title,
)

from ..bdmv.film_support import analyze_film
from ..bdmv.pgs_bitmap_support import read, to_rgb
from ..encoders.bitmap_stream_support import CUES
from .bitmap_support import Fake, blank, facts_of, picture
from .test_pipeline_subtitles import SRT, Writer, box, compile_with, decoded, menus

# The sample project cites videos: they must exist to be compiled.
pytestmark = pytest.mark.usefixtures("sample_media")

HD = (1920, 1080)
YELLOW, CYAN = (255, 255, 0), (0, 255, 255)
A = picture(YELLOW, (500, 900, 300, 50), frame=HD)
B = picture(CYAN, (700, 100, 300, 50), frame=HD)
EMPTY = blank(HD)
#: Two displays (1 s to 3 s, 4 s to 5.5 s) of the stream 3 of the film, as ffmpeg gives them.
TWO = {3: {1000: A, 3000: EMPTY, 4000: B, 5500: EMPTY}}
RESULT = "t01_s01.sup"


def film_with(project: Project, *streams: SubtitleStreamInfo) -> Title:
    """The film with the picture ``streams``, every one of them checked."""
    film = analyze_film(project, subtitles=list(streams))
    film.subtitle_tracks = [
        SubtitleTrack(stream_index=s.index, language=s.language) for s in streams
    ]
    return film


def dvd(index: int = 3, language: str = "fre") -> SubtitleStreamInfo:
    return SubtitleStreamInfo(index=index, codec="dvd_subtitle", language=language)


@pytest.fixture
def source(monkeypatch: pytest.MonkeyPatch) -> Callable[..., Fake]:
    """``source(frames, **options)``: the tools that read the source are replaced by a stand-in."""

    def install(frames: dict[int, dict[int, bytes]], **options: Any) -> Fake:
        fake = Fake(frames, **options)
        monkeypatch.setattr(bitmap_subtitles, "probe_source", fake.probe)
        monkeypatch.setattr(bitmap_subtitles, "extract_bitmap_frames", fake.extract)
        return fake

    return install


class TestWithoutTheRenderer:
    def test_a_project_of_picture_tracks_only_is_prepared_without_one(
        self, sample_project: Project, tmp_path: Path
    ) -> None:
        film_with(sample_project, dvd())
        job = prepare(
            sample_project, CompileSettings(tmp_path / "DISC"), render_assets=menus, writer=Writer()
        )
        assert job.render_subtitles is None
        job.discard()

    def test_a_text_track_beside_them_still_needs_it(
        self, sample_project: Project, tmp_path: Path
    ) -> None:
        film = film_with(sample_project, dvd())
        srt = tmp_path / "film.fr.srt"
        srt.write_text(SRT, encoding="utf-8")
        film.subtitle_tracks.append(SubtitleTrack(path=srt, language="eng"))
        with pytest.raises(PipelineError, match="aucun moteur de rendu"):
            prepare(
                sample_project,
                CompileSettings(tmp_path / "DISC"),
                render_assets=menus,
                writer=Writer(),
            )


class TestProduction:
    def test_a_picture_track_becomes_a_pgs_stream_before_the_disc_is_written(
        self, sample_project: Project, tmp_path: Path, source: Callable[..., Fake]
    ) -> None:
        film_with(sample_project, dvd())
        source(TWO)
        writer = Writer()
        seen: list[tuple[str, float]] = []
        report = compile_with(
            sample_project, tmp_path, writer, progress=lambda m, f: seen.append((m, f)), render=None
        )
        assert report.outcome is Outcome.SUCCEEDED, report.message
        assert list(writer.streams) == [RESULT]
        assert decoded(writer.streams[RESULT]) == [(0.0, 0), (1.0, 1), (3.0, 0), (4.0, 1), (5.5, 0)]
        told = [(message, fraction) for message, fraction in seen if "Sous-titres" in message]
        assert told[-1] == ("Sous-titres prêts", 0.05)
        fractions = [fraction for _, fraction in seen]
        assert fractions == sorted(fractions)
        assert (
            0 < max(f for m, f in seen if m.startswith(("Sous-titres", "Lecture"))) <= 0.05 + 1e-9
        )

    def test_the_steps_say_what_is_done(
        self, sample_project: Project, tmp_path: Path, source: Callable[..., Fake]
    ) -> None:
        film_with(sample_project, dvd())
        source(TWO)
        seen: list[str] = []
        compile_with(
            sample_project, tmp_path, Writer(), progress=lambda m, f: seen.append(m), render=None
        )
        assert "Lecture des sous-titres image du film 1" in seen
        assert "Sous-titres du film 1, piste 1 (fre) : 2 écrans" in seen

    def test_the_tracks_are_produced_where_the_plan_says_and_the_text_ones_too(
        self, sample_project: Project, tmp_path: Path, source: Callable[..., Fake]
    ) -> None:
        film = film_with(sample_project, dvd())
        srt = tmp_path / "film.fr.srt"
        srt.write_text(SRT, encoding="utf-8")
        film.subtitle_tracks.insert(0, SubtitleTrack(path=srt, language="eng"))
        source(TWO)
        writer = Writer()
        seen: list[tuple[str, float]] = []
        report = compile_with(
            sample_project, tmp_path, writer, progress=lambda m, f: seen.append((m, f)), render=box
        )
        assert report.outcome is Outcome.SUCCEEDED, report.message
        assert list(writer.streams) == ["t01_s01.sup", "t01_s02.sup"]
        assert decoded(writer.streams["t01_s01.sup"])[1] == (1.0, 1)  # the text, 1 s to 2 s
        assert decoded(writer.streams["t01_s02.sup"])[1:3] == [(1.0, 1), (3.0, 0)]  # the pictures
        fractions = [fraction for _, fraction in seen]
        assert fractions == sorted(fractions) and fractions[-1] <= 0.05 + 1e-9

    def test_the_text_and_the_pictures_share_the_progress_in_proportion_to_their_number(
        self, sample_project: Project, tmp_path: Path, source: Callable[..., Fake]
    ) -> None:
        """Two text tracks and a picture track: the first two thirds of the share are the text, the
        last third the pictures, and none goes back into the other's."""
        film = film_with(sample_project, dvd())
        srt = tmp_path / "film.fr.srt"
        srt.write_text(
            "".join(
                f"{k}\n00:00:{k:02d},000 --> 00:00:{k:02d},500\nTexte {k}\n\n" for k in range(1, 15)
            ),
            encoding="utf-8",
        )
        film.subtitle_tracks.insert(0, SubtitleTrack(path=srt, language="eng"))
        film.subtitle_tracks.insert(1, SubtitleTrack(path=srt, language="spa"))
        source(TWO)
        seen: list[tuple[str, float]] = []
        report = compile_with(
            sample_project,
            tmp_path,
            Writer(),
            progress=lambda m, f: seen.append((m, f)),
            render=box,
        )
        assert report.outcome is Outcome.SUCCEEDED, report.message
        share = 0.05  # the share of the subtitles, which three tracks of equal weight cut in three
        middle = share * 2 / 3
        text = [f for m, f in seen if "piste 1 (eng)" in m or "piste 2 (spa)" in m]
        pictures = [f for m, f in seen if "piste 3 (fre)" in m or m.startswith("Lecture")]
        assert len(text) > 1 and max(text) > 0.5 * share  # the screens of the text are reported
        assert max(text) <= middle + 1e-9 <= min(pictures) + 2e-9
        assert share - 1e-9 <= max(pictures) <= share + 1e-9

    def test_a_pgs_track_of_the_video_is_copied_and_makes_nothing(
        self, sample_project: Project, tmp_path: Path, source: Callable[..., Fake]
    ) -> None:
        film = film_with(
            sample_project, SubtitleStreamInfo(index=4, codec="hdmv_pgs_subtitle", language="eng")
        )
        fake = source({})
        writer = Writer()
        assert compile_with(sample_project, tmp_path, writer, render=None).outcome is (
            Outcome.SUCCEEDED
        )
        assert writer.streams == {} and fake.probed == [] and film.subtitle_tracks[0].enabled

    def test_the_plan_that_is_written_says_what_the_writer_reads(
        self, sample_project: Project
    ) -> None:
        film_with(sample_project, dvd())
        (track,) = compile_project(sample_project).titles[0].subtitles
        assert track.source is SubtitleSource.BITMAP and track.asset == f"subtitles/{RESULT}"


class TestWhatTheReportSays:
    def test_nothing_lost_nothing_added_to_the_warnings_of_the_plan(
        self, sample_project: Project, tmp_path: Path, source: Callable[..., Fake]
    ) -> None:
        film_with(sample_project, dvd())
        source(TWO)
        job = prepare(
            sample_project, CompileSettings(tmp_path / "DISC"), render_assets=menus, writer=Writer()
        )
        expected = job.warnings
        report = execute(job)
        assert report.warnings == expected
        assert any("sera convertie" in w or "est convertie" in w for w in report.warnings)

    def test_what_the_conversion_could_not_keep_comes_in_the_report(
        self, sample_project: Project, tmp_path: Path, source: Callable[..., Fake]
    ) -> None:
        film_with(sample_project, dvd())
        source({3: {1000: A, 1100: B, 5000: EMPTY}})  # A lasts 0.1 s
        job = prepare(
            sample_project, CompileSettings(tmp_path / "DISC"), render_assets=menus, writer=Writer()
        )
        plan_warnings = job.warnings
        report = execute(job)
        assert report.outcome is Outcome.SUCCEEDED
        assert report.warnings == (
            *plan_warnings,
            "Sous-titres du film 1, piste 1 (fre) : 1 écran n'a pas pu être gravé "
            "(1 de moins de 0,2 s)",
        )

    def test_a_disc_of_text_only_has_the_warnings_it_always_had(
        self, sample_project: Project, tmp_path: Path
    ) -> None:
        srt = tmp_path / "film.fr.srt"
        srt.write_text(SRT, encoding="utf-8")
        sample_project.titles[0].subtitle_tracks = [SubtitleTrack(path=srt, language="fre")]
        job = prepare(
            sample_project,
            CompileSettings(tmp_path / "DISC"),
            render_assets=menus,
            writer=Writer(),
            render_subtitles=box,
        )
        expected = job.warnings
        assert execute(job).warnings == expected


class TestFailuresAndStops:
    def test_a_stop_while_ffmpeg_reads_the_source_keeps_nothing(
        self, sample_project: Project, tmp_path: Path, source: Callable[..., Fake]
    ) -> None:
        film_with(sample_project, dvd())
        started: list[int] = []
        source(TWO, on_extract=lambda: started.append(1))
        writer = Writer()
        job = prepare(
            sample_project,
            CompileSettings(tmp_path / "DISC"),
            render_assets=menus,
            writer=writer,
        )
        report = execute(job, cancel=lambda: bool(started))
        assert report.outcome is Outcome.CANCELLED
        assert report.message == "Compilation annulée : rien n'a été conservé."
        assert writer.seen == [] and not (tmp_path / "DISC").exists()
        assert not job.assets_dir.exists()  # the temporary pictures went with the job

    def test_a_stop_between_two_pictures_keeps_nothing_either(
        self, sample_project: Project, tmp_path: Path, source: Callable[..., Fake]
    ) -> None:
        film_with(sample_project, dvd())
        frames = {1000 * k: (A if k % 2 else EMPTY) for k in range(1, 30)}
        started: list[int] = []
        source({3: frames}, on_extract=lambda: started.append(1))
        asked: list[int] = []

        def cancel() -> bool:
            if started:
                asked.append(1)
            return len(asked) > 8

        writer = Writer()
        job = prepare(
            sample_project, CompileSettings(tmp_path / "DISC"), render_assets=menus, writer=writer
        )
        report = execute(job, cancel=cancel)
        assert report.outcome is Outcome.CANCELLED
        assert writer.seen == [] and not job.assets_dir.exists()

    @pytest.mark.parametrize(
        ("tool", "error"),
        [
            ("extract_bitmap_frames", FfmpegError("ffmpeg a échoué")),
            ("probe_source", ProbeError("ffprobe a échoué")),
        ],
    )
    def test_a_tool_that_fails_is_a_failure_to_prepare_the_subtitles(
        self,
        sample_project: Project,
        tmp_path: Path,
        source: Callable[..., Fake],
        monkeypatch: pytest.MonkeyPatch,
        tool: str,
        error: Exception,
    ) -> None:
        film_with(sample_project, dvd())
        source(TWO)

        def fail(*args: object, **kwargs: object) -> Any:
            raise error

        monkeypatch.setattr(bitmap_subtitles, tool, fail)
        writer = Writer()
        report = compile_with(sample_project, tmp_path, writer, render=None)
        assert report.outcome is Outcome.FAILED
        assert report.message.startswith("Sous-titres impossibles à préparer")
        assert str(error) in report.message
        assert writer.seen == [] and not (tmp_path / "DISC").exists()

    def test_a_picture_that_cannot_be_read_is_a_failure_to_prepare_the_subtitles(
        self, sample_project: Project, tmp_path: Path, source: Callable[..., Fake]
    ) -> None:
        film_with(sample_project, dvd())
        source(TWO, size=(32, 18))
        report = compile_with(sample_project, tmp_path, Writer(), render=None)
        assert report.outcome is Outcome.FAILED
        assert "Sous-titres impossibles à préparer" in report.message
        assert "illisible" in report.message

    def test_a_file_that_was_replaced_since_its_analysis_is_a_failure_not_a_disc_of_garbage(
        self, sample_project: Project, tmp_path: Path, source: Callable[..., Fake]
    ) -> None:
        """The stream of the track is now something else in the file (a video, say): ffmpeg would
        take it for subtitles and the disc would carry its pictures."""
        film_with(sample_project, dvd())
        fake = source(TWO, facts=facts_of(codecs={3: "h264"}))
        writer = Writer()
        report = compile_with(sample_project, tmp_path, writer, render=None)
        assert report.outcome is Outcome.FAILED
        assert report.message.startswith("Sous-titres impossibles à préparer")
        assert "n'est plus un sous-titre image" in report.message
        assert fake.extracted == [] and writer.seen == [] and not (tmp_path / "DISC").exists()


class TestWithTheRealTools:
    """A stream made by ffmpeg's own ``dvdsub`` encoder, read by the real ffprobe and ffmpeg."""

    pytestmark = pytest.mark.usefixtures("real_tools")

    def test_a_dvd_track_is_converted_where_the_cues_are(
        self, sample_project: Project, tmp_path: Path, bitmap_stream: Any
    ) -> None:
        path = bitmap_stream("dvd", "mkv", CUES)
        film = film_with(sample_project, dvd(0))
        film.source_path = path
        writer = Writer()
        report = compile_with(sample_project, tmp_path, writer, render=None)
        assert report.outcome is Outcome.SUCCEEDED, report.message
        stream = tmp_path / RESULT
        stream.write_bytes(writer.streams[RESULT])
        shown = [(second, pictures) for second, pictures, _ in read(stream) if pictures]
        # the four cues at their times (the DVD says its ends in units of 11.4 ms), whole frame
        assert [round(second, 1) for second, _ in shown] == [1.0, 4.0, 6.0, 9.0]
        for (second, pictures), (start, _, _, _) in zip(shown, CUES, strict=True):
            assert abs(second - start) < 0.03
            ((x, y, width, height, _),) = pictures
            assert x >= 0 and x + width <= 1920 and y >= 0 and y + height <= 1080
        top = shown[2][1][0]  # the cue near the top of the picture
        assert top[1] < 300 and shown[0][1][0][1] > 700
        # the colors: the fill of each cue is the opaque entry that most pixels have, apart from
        # the black outline (a DVD keeps four colors of a fixed palette, which ffmpeg's encoder
        # picks the nearest of)
        for index, (_, _, _, color) in enumerate(CUES):
            _, pictures, palette = read(stream)[1 + 2 * index]
            counts: dict[int, int] = {}
            for value in pictures[0][4]:
                counts[value] = counts.get(value, 0) + 1
            opaque = [
                (count, to_rgb(*palette[value][:3]))
                for value, count in counts.items()
                if value in palette and palette[value][3] >= 250 and value
            ]
            fill = max((item for item in opaque if max(item[1]) > 100), key=lambda item: item[0])[1]
            assert all(abs(a - b) < 30 for a, b in zip(fill, color, strict=True)), (fill, color)
