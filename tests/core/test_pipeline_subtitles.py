"""Compilation: production of the PGS streams of text subtitles, before the disc is written.

Simulated writer, simulated rendering (one white rectangle per screen); ``bdmvkit.pgs.decode``
reads back the produced streams. The real rendering and ffmpeg are exercised by the integration
tests.
"""

from __future__ import annotations

import dataclasses
import struct
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pytest

from bdstyler.bdmv import DiscPlan, WriteOptions, WriteResult
from bdstyler.core import pipeline
from bdstyler.core.pipeline import CompileSettings, Outcome, PipelineError, execute, prepare
from bdstyler.core.video_format import apply_video_format
from bdstyler.models import (
    DiscSettings,
    MediaInfo,
    Project,
    SubtitleColor,
    SubtitleSize,
    SubtitleStreamInfo,
    SubtitleTrack,
    VideoFormat,
    VideoStreamInfo,
)
from bdstyler.subtitles import Block, Picture, SubtitleStyle
from bdstyler.tasks import CancelCheck, ProgressCallback

# The sample project cites videos: they must exist to be compiled.
pytestmark = pytest.mark.usefixtures("sample_media")

kit = pytest.importorskip("bdmvkit.pgs")

SRT = (
    "1\n00:00:01,000 --> 00:00:02,000\nUn\n\n"
    "2\n00:00:03,000 --> 00:00:04,000\nDeux\n\n"
    "3\n00:00:05,000 --> 00:00:06,000\nTrois\n"
)


@dataclasses.dataclass
class Writer:
    """Simulated writer: notes the subtitle streams present at write time."""

    name: str = "simulé"
    seen: list[Path] = dataclasses.field(default_factory=list)
    streams: dict[str, bytes] = dataclasses.field(default_factory=dict)  # read during the writing

    def missing_requirements(self) -> list[str]:
        return []

    def unsupported(self, plan: DiscPlan) -> list[str]:
        return []

    def size_bound(self, plan: DiscPlan) -> int | None:
        return None

    def video_rates(self, plan: DiscPlan) -> tuple[int, ...] | None:
        return None

    def write(
        self,
        plan: DiscPlan,
        assets_dir: Path,
        out_dir: Path,
        *,
        options: WriteOptions | None = None,
        progress: ProgressCallback | None = None,
        cancel: CancelCheck | None = None,
    ) -> WriteResult:
        self.seen = sorted(assets_dir.rglob("*.sup"))
        self.streams = {path.name: path.read_bytes() for path in self.seen}
        (out_dir / "BDMV").mkdir(parents=True)
        return WriteResult(disc_dir=out_dir, clips=())


def box(blocks: Sequence[Block], style: SubtitleStyle) -> Picture | None:
    """Simulated rendering: a 40 × 20 white rectangle at the bottom of the picture."""
    return Picture(rgba=bytes([255, 255, 255, 255]) * 800, width=40, height=20, x=900, y=980)


def menus(project: Project, plan: DiscPlan, directory: Path) -> None:
    for menu in plan.menus:
        names = [menu.background]
        for button in menu.buttons:
            names += [button.images.normal, button.images.selected, button.images.activated]
        for name in names:
            (directory / name).parent.mkdir(parents=True, exist_ok=True)
            (directory / name).write_bytes(b"png")


@pytest.fixture
def srt(tmp_path: Path) -> Path:
    path = tmp_path / "film.fr.srt"
    path.write_text(SRT, encoding="utf-8")
    return path


def compile_with(
    project: Project, tmp_path: Path, writer: Writer, **kwargs: Any
) -> pipeline.CompileReport:
    job = prepare(
        project,
        CompileSettings(tmp_path / "DISC"),
        render_assets=menus,
        writer=writer,
        render_subtitles=kwargs.pop("render", box),
    )
    return execute(job, **kwargs)


def decoded(data: bytes) -> list[tuple[float, int]]:
    """(instant, number of objects) of each composition of the stream."""
    return [(pts / 90_000, len(pics)) for pts, pics, _ in kit.decode(data)]


class TestProduction:
    def test_an_srt_file_becomes_a_pgs_stream_before_the_disc_is_written(
        self, sample_project: Project, srt: Path, tmp_path: Path
    ) -> None:
        sample_project.titles[0].subtitle_tracks = [SubtitleTrack(path=srt, language="fre")]
        writer = Writer()
        seen: list[tuple[str, float]] = []
        report = compile_with(
            sample_project, tmp_path, writer, progress=lambda m, f: seen.append((m, f))
        )
        assert report.outcome is Outcome.SUCCEEDED, report.message
        assert list(writer.streams) == ["t01_s01.sup"]
        assert decoded(writer.streams["t01_s01.sup"]) == [
            (0.0, 0),
            (1.0, 1),
            (2.0, 0),
            (3.0, 1),
            (4.0, 0),
            (5.0, 1),
            (6.0, 0),
        ]
        messages = [message for message, _ in seen]
        assert "Sous-titres du film 1, piste 1 (fre)" in messages
        fractions = [fraction for _, fraction in seen]
        assert fractions == sorted(fractions)  # (the simulated writer does not report)
        assert max(f for m, f in seen if m.startswith("Sous-titres")) <= 0.05 + 1e-9

    def test_text_streams_of_a_video_are_extracted_in_one_pass(
        self, sample_project: Project, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        film = sample_project.titles[0]
        film.media = MediaInfo(
            path=Path("films/demo.mkv"),
            duration_ms=3_600_000,
            video=VideoStreamInfo(index=0, width=1920, height=1080),
            subtitles=[
                SubtitleStreamInfo(index=3, codec="subrip", language="eng"),
                SubtitleStreamInfo(index=4, codec="ass", language="fre"),
            ],
        )
        film.subtitle_tracks = [SubtitleTrack(stream_index=4), SubtitleTrack(stream_index=3)]
        calls: list[dict[str, Any]] = []

        def extract(source: Path, outputs: dict[int, Path], **kwargs: Any) -> None:
            calls.append({"source": source, "outputs": dict(outputs), **kwargs})
            for path in outputs.values():
                path.write_text(SRT, encoding="utf-8")

        monkeypatch.setattr(pipeline, "extract_text_subtitles", extract)
        writer = Writer()
        report = compile_with(sample_project, tmp_path, writer)
        assert report.outcome is Outcome.SUCCEEDED, report.message
        (call,) = calls  # a single pass for both tracks of the same file
        assert call["source"] == film.source_path and sorted(call["outputs"]) == [3, 4]
        assert call["duration_s"] == 3600.0
        assert [path.name for path in writer.seen] == ["t01_s01.sup", "t01_s02.sup"]

    def test_without_a_renderer_preparation_refuses(
        self, sample_project: Project, srt: Path, tmp_path: Path
    ) -> None:
        sample_project.titles[0].subtitle_tracks = [SubtitleTrack(path=srt)]
        with pytest.raises(PipelineError, match="aucun moteur de rendu"):
            prepare(
                sample_project,
                CompileSettings(tmp_path / "DISC"),
                render_assets=menus,
                writer=Writer(),
            )

    def test_no_subtitles_no_renderer_needed(self, sample_project: Project, tmp_path: Path) -> None:
        job = prepare(
            sample_project, CompileSettings(tmp_path / "DISC"), render_assets=menus, writer=Writer()
        )
        assert execute(job).outcome is Outcome.SUCCEEDED


class TestFailures:
    def test_an_unreadable_srt_fails_before_any_encoding(
        self, sample_project: Project, tmp_path: Path
    ) -> None:
        broken = tmp_path / "casse.srt"
        broken.write_text("rien de lisible ici", encoding="utf-8")
        sample_project.titles[0].subtitle_tracks = [SubtitleTrack(path=broken)]
        writer = Writer()
        report = compile_with(sample_project, tmp_path, writer)
        assert report.outcome is Outcome.FAILED
        assert report.message.startswith("Sous-titres impossibles à préparer")
        assert "aucun sous-titre SRT lisible" in report.message
        assert writer.seen == [] and not (tmp_path / "DISC").exists()

    def test_a_renderer_that_draws_nothing_is_a_failure(
        self, sample_project: Project, srt: Path, tmp_path: Path
    ) -> None:
        sample_project.titles[0].subtitle_tracks = [SubtitleTrack(path=srt)]
        report = compile_with(sample_project, tmp_path, Writer(), render=lambda b, s: None)
        assert report.outcome is Outcome.FAILED and "aucune police" in report.message

    def test_cancelling_while_rendering(
        self, sample_project: Project, srt: Path, tmp_path: Path
    ) -> None:
        sample_project.titles[0].subtitle_tracks = [SubtitleTrack(path=srt)]
        drawn: list[int] = []

        def slow(blocks: Sequence[Block], style: SubtitleStyle) -> Picture | None:
            drawn.append(1)
            return box(blocks, style)

        writer = Writer()
        report = compile_with(
            sample_project, tmp_path, writer, render=slow, cancel=lambda: bool(drawn)
        )
        assert report.outcome is Outcome.CANCELLED and writer.seen == []
        assert len(drawn) == 1


class TestSubtitleLook:
    """The size and the color chosen in the project reach the renderer and the PGS stream."""

    def test_the_default_look_is_that_of_every_earlier_disc(self) -> None:
        assert pipeline.subtitle_style(DiscSettings()) == SubtitleStyle()

    @pytest.mark.parametrize(
        ("size", "pixels"),
        [(SubtitleSize.SMALL, 43), (SubtitleSize.NORMAL, 54), (SubtitleSize.LARGE, 65)],
    )
    def test_the_size_sets_the_letters_and_their_outline(
        self, size: SubtitleSize, pixels: int
    ) -> None:
        style = pipeline.subtitle_style(DiscSettings(subtitle_size=size))
        assert style.size_px == pixels  # 4, 5 and 6 % of the 1080 lines
        assert style.outline_px == pytest.approx(pixels / 18)
        assert (style.fill, style.outline) == ("#FFFFFF", "#000000")

    @pytest.mark.parametrize(
        ("size", "pixels"),
        [(SubtitleSize.SMALL, 29), (SubtitleSize.NORMAL, 36), (SubtitleSize.LARGE, 43)],
    )
    def test_a_720_disc_has_letters_of_the_same_share_of_the_picture(
        self, size: SubtitleSize, pixels: int
    ) -> None:
        style = pipeline.subtitle_style(
            DiscSettings(video_format=VideoFormat.HD_720, subtitle_size=size)
        )
        assert (style.frame_width, style.frame_height) == (1280, 720)
        assert style.size_px == pixels  # 4, 5 and 6 % of the 720 lines
        assert style.outline_px == pytest.approx(pixels / 18)
        assert (style.margin_bottom, style.margin_top, style.margin_side) == (48, 48, 64)
        wide = pipeline.subtitle_style(DiscSettings(subtitle_size=size))
        # two thirds of what the 1080 disc has, give or take the pixel of the rounding
        assert style.size_px == pytest.approx(wide.size_px * 2 / 3, abs=1)
        assert style.margin_bottom == wide.margin_bottom * 2 // 3
        assert style.margin_side == wide.margin_side * 2 // 3

    def test_a_720_disc_keeps_the_color_that_the_project_asks_for(self) -> None:
        settings = DiscSettings(
            video_format=VideoFormat.HD_720, subtitle_color=SubtitleColor.YELLOW
        )
        style = pipeline.subtitle_style(settings)
        assert (style.fill, style.outline) == ("#FFE600", "#000000")

    def test_a_1080_disc_is_drawn_for_1920_by_1080_whatever_it_asks(self) -> None:
        for size in SubtitleSize:
            style = pipeline.subtitle_style(
                DiscSettings(video_format=VideoFormat.HD_1080, subtitle_size=size)
            )
            assert (style.frame_width, style.frame_height) == (1920, 1080)
            assert style == pipeline.subtitle_style(DiscSettings(subtitle_size=size))

    def test_yellow_letters_keep_their_black_outline(self) -> None:
        style = pipeline.subtitle_style(DiscSettings(subtitle_color=SubtitleColor.YELLOW))
        assert (style.fill, style.outline, style.size_px) == ("#FFE600", "#000000", 54)

    @staticmethod
    def chroma(stream: bytes) -> set[tuple[int, int]]:
        """(Cr, Cb) of every opaque color of the palettes of ``stream``."""
        return {
            (entry[1], entry[2])
            for _, _, palette in kit.decode(stream)
            for entry in palette.values()
            if entry[3] == 255
        }

    def test_the_look_of_the_project_reaches_the_renderer_and_the_stream(
        self, sample_project: Project, srt: Path, tmp_path: Path
    ) -> None:
        sample_project.titles[0].subtitle_tracks = [SubtitleTrack(path=srt, language="fre")]
        styles: list[SubtitleStyle] = []

        def render(blocks: Sequence[Block], style: SubtitleStyle) -> Picture | None:
            styles.append(style)
            return box(blocks, style)

        white = Writer()
        assert compile_with(sample_project, tmp_path / "a", white, render=render).outcome is (
            Outcome.SUCCEEDED
        )
        assert set(styles) == {SubtitleStyle()}
        assert all(
            abs(cr - 128) <= 2 and abs(cb - 128) <= 2
            for cr, cb in self.chroma(white.streams["t01_s01.sup"])
        )  # white and black: no color at all

        styles.clear()
        sample_project.disc.subtitle_size = SubtitleSize.LARGE
        sample_project.disc.subtitle_color = SubtitleColor.YELLOW
        yellow = Writer()
        assert compile_with(sample_project, tmp_path / "b", yellow, render=render).outcome is (
            Outcome.SUCCEEDED
        )
        assert {(style.size_px, style.fill) for style in styles} == {(65, "#FFE600")}
        assert min(cb for _, cb in self.chroma(yellow.streams["t01_s01.sup"])) < 60  # yellow

    @pytest.mark.parametrize("video_format", list(VideoFormat), ids=lambda each: each.value)
    def test_the_picture_of_the_disc_reaches_the_renderer_and_the_stream(
        self, sample_project: Project, srt: Path, tmp_path: Path, video_format: VideoFormat
    ) -> None:
        if video_format is VideoFormat.HD_720:
            apply_video_format(sample_project, VideoFormat.HD_720)
        sample_project.titles[0].subtitle_tracks = [SubtitleTrack(path=srt, language="fre")]
        width, height = video_format.size
        styles: list[SubtitleStyle] = []

        def render(blocks: Sequence[Block], style: SubtitleStyle) -> Picture | None:
            styles.append(style)
            rgba = bytes([255, 255, 255, 255]) * 800
            return Picture(rgba=rgba, width=40, height=20, x=width // 2, y=height - 100)

        writer = Writer()
        report = compile_with(sample_project, tmp_path, writer, render=render)
        assert report.outcome is Outcome.SUCCEEDED, report.message
        assert {(style.frame_width, style.frame_height) for style in styles} == {(width, height)}
        data = writer.streams["t01_s01.sup"]
        # the first composition of the stream (after the 13 bytes of a segment) has the size
        assert data[10] == 0x16 and struct.unpack_from(">HH", data, 13) == (width, height)
