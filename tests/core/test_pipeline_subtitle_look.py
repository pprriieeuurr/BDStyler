"""The outline and the margin of the project reach the renderer and the PGS stream of the disc.

The streams are made by the real chain of the compilation (``prepare`` and ``execute``, a simulated
writer, ``bdmvkit.pgs.decode`` as the judge); the pictures by the renderer without Qt with the
bundled fonts, so that a place or a size in the stream is the real one. What the default look
writes, byte for byte, is pinned by ``test_the_default_look_is_that_of_every_earlier_disc``
(``test_pipeline_subtitles.py``) and by the identity run against the commit before release 1.5.
"""

from __future__ import annotations

import copy
import dataclasses
from collections import Counter
from collections.abc import Callable, Sequence
from pathlib import Path

import pytest

from bdstyler.bdmv import DiscPlan
from bdstyler.core import pipeline
from bdstyler.core.pipeline import CompileSettings, Outcome, execute, prepare
from bdstyler.core.video_format import apply_video_format
from bdstyler.models import (
    Project,
    SubtitleColor,
    SubtitleMargin,
    SubtitleOutline,
    SubtitleSize,
    SubtitleTrack,
    VideoFormat,
)
from bdstyler.raster.subtitles import render_screen
from bdstyler.subtitles import Block, Picture, SubtitleStyle

from .test_pipeline_subtitles import Writer, compile_with, kit, menus

# The sample project cites videos: they must exist to be compiled.
pytestmark = pytest.mark.usefixtures("sample_media")

SRT = "1\n00:00:01,000 --> 00:00:02,500\nBonjour, tout le monde !\nOù êtes-vous ?\n"


Draw = Callable[[Sequence[Block], SubtitleStyle], Picture | None]
Written = Callable[..., dict[str, bytes]]
StreamOf = Callable[..., bytes]


@pytest.fixture
def drawn(bundled_fonts: Path) -> Draw:
    """The renderer without Qt with the fonts of the Android application: the same letters on
    every machine.
    """

    def draw(blocks: Sequence[Block], style: SubtitleStyle) -> Picture | None:
        return render_screen(blocks, style, bundled_fonts)

    return draw


@pytest.fixture
def project(sample_project: Project, tmp_path: Path) -> Project:
    srt = tmp_path / "film.fr.srt"
    srt.write_text(SRT, encoding="utf-8")
    sample_project.titles[0].subtitle_tracks = [SubtitleTrack(path=srt, language="fre")]
    return sample_project


@pytest.fixture
def written(drawn: Draw) -> Written:
    """Every ``.sup`` that the compilation of ``project`` writes, by file name."""

    def streams(project: Project, tmp_path: Path, name: str = "two") -> dict[str, bytes]:
        writer = Writer()
        report = compile_with(project, tmp_path / name, writer, render=drawn)
        assert report.outcome is Outcome.SUCCEEDED, report.message
        return writer.streams

    return streams


@pytest.fixture
def stream_of(written: Written) -> StreamOf:
    """The ``.sup`` of the first subtitle track, as the compilation writes it."""

    def stream(project: Project, tmp_path: Path, name: str = "disc") -> bytes:
        return written(project, tmp_path, name)["t01_s01.sup"]

    return stream


def object_of(stream: bytes) -> tuple[int, int, int, int]:
    """(x, y, width, height) of the first object of the stream."""
    (shown,) = [pics for _, pics, _ in kit.decode(stream) if pics][:1]
    x, y, width, height, _ = shown[0]
    return x, y, width, height


class TestWhatReachesTheRenderer:
    def test_the_style_of_the_project_is_the_one_the_renderer_gets(
        self, project: Project, tmp_path: Path, drawn: Draw
    ) -> None:
        project.disc.subtitle_outline = SubtitleOutline.THICK
        project.disc.subtitle_margin = SubtitleMargin.HIGH
        styles: list[SubtitleStyle] = []

        def render(blocks: Sequence[Block], style: SubtitleStyle) -> Picture | None:
            styles.append(style)
            return drawn(blocks, style)

        report = compile_with(project, tmp_path, Writer(), render=render)
        assert report.outcome is Outcome.SUCCEEDED, report.message
        assert styles and set(styles) == {pipeline.subtitle_style(project.disc)}
        (style,) = set(styles)
        assert style.outline_px == 54 / 10
        assert style.margin_bottom > 120  # the margin, and what the thick outline adds to it

    def test_the_font_of_the_project_is_the_family_of_the_style_the_renderer_gets(
        self, project: Project, tmp_path: Path, drawn: Draw
    ) -> None:
        project.disc.subtitle_font = "Garamond Premier Pro"
        styles: list[SubtitleStyle] = []

        def render(blocks: Sequence[Block], style: SubtitleStyle) -> Picture | None:
            styles.append(style)
            return drawn(blocks, style)

        report = compile_with(project, tmp_path, Writer(), render=render)
        assert report.outcome is Outcome.SUCCEEDED, report.message
        assert styles and {style.font_family for style in styles} == {"Garamond Premier Pro"}

    def test_the_renderer_without_qt_keeps_the_family_and_draws_with_liberation_sans(
        self, project: Project, tmp_path: Path, stream_of: StreamOf
    ) -> None:
        """The phone: a font that a computer chose changes nothing of the stream it writes (the
        family is in the style, and the four faces of Liberation Sans draw it anyway).
        """
        plain = stream_of(project, tmp_path, "plain")
        project.disc.subtitle_font = "Garamond Premier Pro"
        assert stream_of(project, tmp_path, "named") == plain

    def test_a_720_disc_gets_its_own_margin(
        self, project: Project, tmp_path: Path, drawn: Draw
    ) -> None:
        apply_video_format(project, VideoFormat.HD_720)
        project.disc.subtitle_margin = SubtitleMargin.HIGH
        styles: list[SubtitleStyle] = []

        def render(blocks: Sequence[Block], style: SubtitleStyle) -> Picture | None:
            styles.append(style)
            return drawn(blocks, style)

        compile_with(project, tmp_path, Writer(), render=render)
        assert {(s.margin_bottom, s.frame_height) for s in styles} == {(80, 720)}

    def test_the_job_keeps_the_look_that_it_was_prepared_with(
        self, project: Project, tmp_path: Path, drawn: Draw, stream_of: StreamOf
    ) -> None:
        """An edit made while the worker runs does not reach the compilation."""
        project.disc.subtitle_margin = SubtitleMargin.LOW
        writer = Writer()
        job = prepare(
            project,
            CompileSettings(tmp_path / "DISC"),
            render_assets=menus,
            writer=writer,
            render_subtitles=drawn,
        )
        assert job.subtitle_disc == project.disc and job.subtitle_disc is not project.disc
        project.disc.subtitle_margin = SubtitleMargin.HIGH  # the user, while the disc is written
        project.disc.subtitle_outline = SubtitleOutline.THICK
        assert execute(job).outcome is Outcome.SUCCEEDED
        low = stream_of(project_with(project, SubtitleMargin.LOW), tmp_path, "low")
        assert writer.streams["t01_s01.sup"] == low


def project_with(
    project: Project,
    margin: SubtitleMargin = SubtitleMargin.NORMAL,
    outline: SubtitleOutline = SubtitleOutline.NORMAL,
    box: bool = False,
) -> Project:
    """``project`` with the look given (a copy: the fixture's stays as it is)."""
    clone = dataclasses.replace(
        project,
        disc=dataclasses.replace(project.disc),
        titles=copy.deepcopy(project.titles),
    )
    clone.disc.subtitle_margin = margin
    clone.disc.subtitle_outline = outline
    clone.disc.subtitle_box = box
    return clone


class TestWhatReachesTheStream:
    def test_a_larger_margin_puts_the_object_higher(
        self, project: Project, tmp_path: Path, stream_of: StreamOf
    ) -> None:
        bottoms = {}
        for margin in SubtitleMargin:
            *_, y, _width, height = object_of(
                stream_of(project_with(project, margin), tmp_path, margin.value)
            )
            bottoms[margin] = y + height
        # the object moves by the difference of the distances of the table (the ink is a little
        # above the line box, by the room of the descenders: that is the same for the three)
        assert bottoms[SubtitleMargin.LOW] - bottoms[SubtitleMargin.NORMAL] == pytest.approx(
            12, abs=2
        )
        assert bottoms[SubtitleMargin.NORMAL] - bottoms[SubtitleMargin.HIGH] == pytest.approx(
            48, abs=2
        )

    def test_a_720_disc_has_the_same_margins_in_its_own_picture(
        self, project: Project, tmp_path: Path, stream_of: StreamOf
    ) -> None:
        apply_video_format(project, VideoFormat.HD_720)
        bottoms = {}
        for margin in SubtitleMargin:
            *_, y, _width, height = object_of(
                stream_of(project_with(project, margin), tmp_path, margin.value)
            )
            bottoms[margin] = 720 - (y + height)
        assert bottoms[SubtitleMargin.NORMAL] - bottoms[SubtitleMargin.LOW] == pytest.approx(
            8, abs=2
        )
        assert bottoms[SubtitleMargin.HIGH] - bottoms[SubtitleMargin.NORMAL] == pytest.approx(
            32, abs=2
        )

    def test_a_thicker_outline_makes_a_larger_object(
        self, project: Project, tmp_path: Path, stream_of: StreamOf
    ) -> None:
        sizes = {}
        for outline in SubtitleOutline:
            *_, width, height = object_of(
                stream_of(project_with(project, outline=outline), tmp_path, outline.value)
            )
            sizes[outline] = (width, height)
        assert sizes[SubtitleOutline.THIN][0] < sizes[SubtitleOutline.NORMAL][0]
        assert sizes[SubtitleOutline.NORMAL][0] < sizes[SubtitleOutline.THICK][0]
        assert sizes[SubtitleOutline.THIN][1] < sizes[SubtitleOutline.THICK][1]

    def test_the_outline_and_the_margin_apply_to_every_size(
        self, project: Project, tmp_path: Path, stream_of: StreamOf
    ) -> None:
        for size in SubtitleSize:
            project.disc.subtitle_size = size
            normal = object_of(stream_of(project_with(project), tmp_path, f"n{size}"))
            high = object_of(
                stream_of(project_with(project, SubtitleMargin.HIGH), tmp_path, f"h{size}")
            )
            assert high[1] + high[3] < normal[1] + normal[3]  # higher, whatever the letters

    def test_a_project_with_every_field_at_its_default_writes_the_same_bytes(
        self, project: Project, tmp_path: Path, stream_of: StreamOf
    ) -> None:
        """Naming the default look is not a change of the disc."""
        untouched = stream_of(project, tmp_path, "untouched")
        explicit = project_with(project, SubtitleMargin.NORMAL, SubtitleOutline.NORMAL, False)
        explicit.disc.subtitle_size = SubtitleSize.NORMAL
        assert stream_of(explicit, tmp_path, "explicit") == untouched

    def test_the_look_changes_the_bytes(
        self, project: Project, tmp_path: Path, stream_of: StreamOf
    ) -> None:
        usual = stream_of(project, tmp_path, "usual")
        assert stream_of(project_with(project, SubtitleMargin.HIGH), tmp_path, "high") != usual
        assert (
            stream_of(project_with(project, outline=SubtitleOutline.THICK), tmp_path, "thick")
            != usual
        )


class TestTheBox:
    """The box behind the text (EXPERIMENTAL) reaches the renderer and the stream of the disc."""

    def test_the_box_of_the_project_is_the_one_the_renderer_gets(
        self, project: Project, tmp_path: Path, drawn: Draw
    ) -> None:
        styles: list[SubtitleStyle] = []

        def render(blocks: Sequence[Block], style: SubtitleStyle) -> Picture | None:
            styles.append(style)
            return drawn(blocks, style)

        report = compile_with(project_with(project, box=True), tmp_path, Writer(), render=render)
        assert report.outcome is Outcome.SUCCEEDED, report.message
        assert styles and {(each.box, each.margin_bottom) for each in styles} == {(16, 72 + 16)}

    def test_a_720_disc_gets_the_box_of_its_own_size(
        self, project: Project, tmp_path: Path, drawn: Draw
    ) -> None:
        apply_video_format(project, VideoFormat.HD_720)
        styles: list[SubtitleStyle] = []

        def render(blocks: Sequence[Block], style: SubtitleStyle) -> Picture | None:
            styles.append(style)
            return drawn(blocks, style)

        compile_with(project_with(project, box=True), tmp_path, Writer(), render=render)
        assert {(each.box, each.margin_bottom, each.frame_height) for each in styles} == {
            (11, 48 + 11, 720)
        }

    def test_the_stream_has_the_box_in_its_palette_and_its_object(
        self, project: Project, tmp_path: Path, stream_of: StreamOf
    ) -> None:
        stream = stream_of(project_with(project, box=True), tmp_path, "boxed")
        (_, shown, colours), *_ = [each for each in kit.decode(stream) if each[1]]
        ((_, _, _, _, pixels),) = shown
        assert Counter(pixels).most_common(1)[0][0] == 9  # the box is the commonest entry
        assert colours[9] == (16, 128, 128, 153)

    def test_the_object_is_larger_and_its_bottom_is_at_the_margin_of_the_disc(
        self, project: Project, tmp_path: Path, stream_of: StreamOf
    ) -> None:
        _, _, width, height = object_of(stream_of(project, tmp_path, "plain"))
        x, y, boxed_width, boxed_height = object_of(
            stream_of(project_with(project, box=True), tmp_path, "boxed")
        )
        assert boxed_width > width + 20 and boxed_height > height + 20
        assert 1080 - (y + boxed_height) == 72  # the box ends at the margin of the table
        assert x > 0 and x + boxed_width < 1920

    def test_the_box_changes_the_bytes_and_a_box_that_is_off_does_not(
        self, project: Project, tmp_path: Path, stream_of: StreamOf
    ) -> None:
        usual = stream_of(project, tmp_path, "usual")
        assert stream_of(project_with(project, box=True), tmp_path, "boxed") != usual
        assert stream_of(project_with(project, box=False), tmp_path, "off") == usual

    def test_the_box_of_every_track_is_the_disc_s(
        self, project: Project, tmp_path: Path, drawn: Draw
    ) -> None:
        second = tmp_path / "film.en.srt"
        second.write_text(SRT, encoding="utf-8")
        project.titles[0].subtitle_tracks.append(SubtitleTrack(path=second, language="eng"))
        writer = Writer()
        compile_with(project_with(project, box=True), tmp_path / "two", writer, render=drawn)
        sizes = [object_of(writer.streams[name]) for name in ("t01_s01.sup", "t01_s02.sup")]
        assert sizes[0] == sizes[1]  # both boxed alike

    def test_the_job_keeps_the_box_that_it_was_prepared_with(
        self, project: Project, tmp_path: Path, drawn: Draw, stream_of: StreamOf
    ) -> None:
        boxed = project_with(project, box=True)
        writer = Writer()
        job = prepare(
            boxed,
            CompileSettings(tmp_path / "DISC"),
            render_assets=menus,
            writer=writer,
            render_subtitles=drawn,
        )
        boxed.disc.subtitle_box = False  # the user, while the disc is written
        assert execute(job).outcome is Outcome.SUCCEEDED
        assert writer.streams["t01_s01.sup"] == stream_of(project_with(project, box=True), tmp_path)


def test_the_plan_does_not_depend_on_the_look(project: Project, tmp_path: Path) -> None:
    """The look is drawn at the compilation: the plan, and so the disc, has no part of it."""
    plans: list[DiscPlan] = []

    class Recording(Writer):
        def write(self, plan: DiscPlan, *args: object, **kwargs: object):  # type: ignore[no-untyped-def,override]
            plans.append(plan)
            return super().write(plan, *args, **kwargs)  # type: ignore[arg-type]

    for margin in (SubtitleMargin.NORMAL, SubtitleMargin.HIGH):
        compile_with(project_with(project, margin), tmp_path / margin.value, Recording())
    assert len(plans) == 2 and plans[0] == plans[1]


def with_second_track(project: Project, tmp_path: Path, **look: object) -> Project:
    """``project`` with a second SRT file, English, that has the look given (``project`` itself
    is changed: make the copy first with ``project_with``, whose titles are the project's own).
    """
    second = tmp_path / "film.en.srt"
    second.write_text(SRT, encoding="utf-8")
    project.titles[0].subtitle_tracks.append(SubtitleTrack(path=second, language="eng", **look))  # type: ignore[arg-type]
    return project


def opaque_cb(stream: bytes) -> set[int]:
    """The blue chroma of the opaque entries of the palette of the first picture of a stream."""
    (_, _, colours), *_ = [each for each in kit.decode(stream) if each[1]]
    return {cb for (_y, _cr, cb, alpha) in colours.values() if alpha == 255}


class TestTheLookOfATrack:
    """A track with a color or a size of its own is drawn with them, in its own stream; the
    others are drawn with the look of the disc. One style per track, not one for the disc.
    """

    def test_every_track_gets_the_style_that_its_own_look_makes(
        self, project: Project, tmp_path: Path, drawn: Draw
    ) -> None:
        with_second_track(project, tmp_path, color=SubtitleColor.YELLOW, size=SubtitleSize.LARGE)
        styles: list[SubtitleStyle] = []

        def render(blocks: Sequence[Block], style: SubtitleStyle) -> Picture | None:
            styles.append(style)
            return drawn(blocks, style)

        report = compile_with(project, tmp_path, Writer(), render=render)
        assert report.outcome is Outcome.SUCCEEDED, report.message
        first, second = project.titles[0].subtitle_tracks
        assert styles == [
            pipeline.subtitle_style(project.disc),
            pipeline.subtitle_style(project.disc, second),
        ]
        assert styles[0] == pipeline.subtitle_style(project.disc, first) == SubtitleStyle()
        assert (styles[1].fill, styles[1].size_px) == ("#FFE600", 65)
        # what goes with the size follows it, as for a disc that has this size
        assert styles[1].outline_px == 65 / 18 and styles[1].margin_bottom == 72

    def test_the_stream_of_a_track_has_the_color_and_the_size_of_the_track(
        self, project: Project, tmp_path: Path, written: Written
    ) -> None:
        with_second_track(project, tmp_path, color=SubtitleColor.YELLOW, size=SubtitleSize.LARGE)
        streams = written(project, tmp_path)
        assert list(streams) == ["t01_s01.sup", "t01_s02.sup"]
        assert opaque_cb(streams["t01_s01.sup"]) == {128}  # white and black: no chroma at all
        assert min(opaque_cb(streams["t01_s02.sup"])) < 60  # yellow: little blue
        first, second = (object_of(streams[name]) for name in streams)
        assert second[3] > first[3]  # the letters are larger, so is the object

    def test_a_track_without_a_look_of_its_own_is_not_changed_by_the_look_of_another(
        self, project: Project, tmp_path: Path, written: Written
    ) -> None:
        alone = written(project_with(project), tmp_path, "alone")["t01_s01.sup"]
        with_second_track(project, tmp_path, color=SubtitleColor.YELLOW, size=SubtitleSize.LARGE)
        assert written(project, tmp_path)["t01_s01.sup"] == alone

    def test_a_track_can_take_the_other_color_than_the_disc(
        self, project: Project, tmp_path: Path, written: Written
    ) -> None:
        """``None`` is the disc's; the other color is a choice, and white is one as yellow is."""
        project.disc.subtitle_color = SubtitleColor.YELLOW
        with_second_track(project, tmp_path, color=SubtitleColor.WHITE)
        streams = written(project, tmp_path)
        assert min(opaque_cb(streams["t01_s01.sup"])) < 60
        assert opaque_cb(streams["t01_s02.sup"]) == {128}

    def test_a_look_that_is_the_discs_writes_the_bytes_of_no_look(
        self, project: Project, tmp_path: Path, written: Written
    ) -> None:
        plain = written(with_second_track(project_with(project), tmp_path), tmp_path, "plain")
        named = project_with(project)
        with_second_track(
            named, tmp_path, color=named.disc.subtitle_color, size=named.disc.subtitle_size
        )
        assert written(named, tmp_path, "named") == plain

    def test_two_tracks_without_a_look_are_drawn_alike(
        self, project: Project, tmp_path: Path, written: Written
    ) -> None:
        streams = written(with_second_track(project, tmp_path), tmp_path)
        assert streams["t01_s01.sup"] == streams["t01_s02.sup"]

    def test_the_size_of_a_track_is_that_of_the_picture_of_a_720_disc(
        self, project: Project, tmp_path: Path, drawn: Draw
    ) -> None:
        apply_video_format(project, VideoFormat.HD_720)
        with_second_track(project, tmp_path, size=SubtitleSize.LARGE)
        styles: list[SubtitleStyle] = []

        def render(blocks: Sequence[Block], style: SubtitleStyle) -> Picture | None:
            styles.append(style)
            return drawn(blocks, style)

        compile_with(project, tmp_path, Writer(), render=render)
        assert [(s.size_px, s.frame_height, s.margin_bottom) for s in styles] == [
            (36, 720, 48),
            (43, 720, 48),
        ]

    def test_the_box_of_the_disc_follows_the_size_of_the_track(
        self, project: Project, tmp_path: Path, drawn: Draw
    ) -> None:
        """The padding is a share of the letters, and the box grows outward from the margin: a
        larger track has the larger box, and the same edge.
        """
        with_second_track(project, tmp_path, size=SubtitleSize.LARGE)
        styles: list[SubtitleStyle] = []

        def render(blocks: Sequence[Block], style: SubtitleStyle) -> Picture | None:
            styles.append(style)
            return drawn(blocks, style)

        compile_with(project_with(project, box=True), tmp_path, Writer(), render=render)
        assert [(s.box, s.margin_bottom) for s in styles] == [(16, 72 + 16), (20, 72 + 20)]

    def test_the_outline_the_margin_and_the_font_stay_the_discs(
        self, project: Project, tmp_path: Path, drawn: Draw
    ) -> None:
        project.disc.subtitle_margin = SubtitleMargin.HIGH
        project.disc.subtitle_font = "Garamond Premier Pro"
        with_second_track(project, tmp_path, color=SubtitleColor.YELLOW)
        styles: list[SubtitleStyle] = []

        def render(blocks: Sequence[Block], style: SubtitleStyle) -> Picture | None:
            styles.append(style)
            return drawn(blocks, style)

        compile_with(project, tmp_path, Writer(), render=render)
        assert {(s.margin_bottom, s.font_family) for s in styles} == {(120, "Garamond Premier Pro")}

    def test_a_failure_on_the_second_track_leaves_nothing(
        self, project: Project, tmp_path: Path, drawn: Draw
    ) -> None:
        with_second_track(project, tmp_path, color=SubtitleColor.YELLOW)

        def render(blocks: Sequence[Block], style: SubtitleStyle) -> Picture | None:
            return None if style.fill == "#FFE600" else drawn(blocks, style)

        writer = Writer()
        report = compile_with(project, tmp_path, writer, render=render)
        assert report.outcome is Outcome.FAILED and "aucune police" in report.message
        assert writer.seen == [] and not (tmp_path / "DISC").exists()
