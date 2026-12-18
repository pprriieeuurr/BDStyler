"""The outline and the margin of the subtitles, in both renderers (release 1.5): the Qt one of the
desktop and the one without Qt of the Android application draw the same, and no text leaves the
title safe area.

Both draw with Liberation Sans (the ``fonts`` fixture loads it in Qt too): the same letters on
every machine, so that the places are tested with a tolerance of a few pixels, never against a
colour of an antialiased pixel.
"""

from __future__ import annotations

import dataclasses
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest

from bdstyler.core.subtitle_look import MARGINS, MARGINS_720, subtitle_style
from bdstyler.gui import subtitle_raster
from bdstyler.models import (
    DiscSettings,
    SubtitleMargin,
    SubtitleOutline,
    SubtitleSize,
    VideoFormat,
)
from bdstyler.raster import subtitles
from bdstyler.subtitles import Block, Picture, SubtitleStyle

from .test_subtitles import block, ink, visible

#: What the stream shows: from this opacity (of 255) a pixel is on the screen.
SHOWN = 8
#: The title safe area: 5 % of the height, at the top and at the bottom.
SAFE = 0.05

#: The worst cases: accents above the first line and descenders under the last one, wide letters.
BOTTOM = [block(2, "Les gens que j'ai vus, qui jouent à Paris,", "gjpqyÇ ÉÀÔ (gjpqy) ; Qg,")]
TOP = [block(8, "ÉÀÔÎ ÂÊÛÇ ÆŒ ÈÙ Ü", "Les gens que j'ai vus gjpqy")]
TWO_LINES = [block(2, "Bonjour, tout le monde !", "Où êtes-vous ?")]

FORMATS = list(VideoFormat)


def look(video_format: VideoFormat = VideoFormat.HD_1080, **fields: object) -> SubtitleStyle:
    """The style of a disc with that look, drawn in Liberation Sans on every machine."""
    disc = DiscSettings(video_format=video_format, **fields)  # type: ignore[arg-type]
    return dataclasses.replace(subtitle_style(disc), font_family="Liberation Sans")


def reach(picture: Picture | None, style: SubtitleStyle) -> tuple[int, int, int, int]:
    """Distance from the left, top, right and bottom edge of the picture to what is shown."""
    left, top, right, bottom = visible(picture, SHOWN)
    return left, top, style.frame_width - right, style.frame_height - bottom


def at_the_margin(distance: int, margin: int) -> bool:
    """The text is at the margin, give or take what the letters and the outline do: the accents
    and the descenders of the worst cues reach a pixel or two past it, a thin outline leaves a
    few pixels more room under a line that has no descender.
    """
    return margin - 3 <= distance <= margin + 5


def qt_picture(blocks: list[Block], style: SubtitleStyle) -> Picture | None:
    return subtitle_raster.render_screen(blocks, style)


@pytest.mark.parametrize("outline", list(SubtitleOutline))
@pytest.mark.parametrize("size", list(SubtitleSize))
@pytest.mark.parametrize("video_format", FORMATS, ids=lambda each: each.value)
class TestTheTwoRenderersAgree:
    def test_the_outline_and_the_margin_are_drawn_alike(
        self, fonts: Path, video_format: VideoFormat, size: SubtitleSize, outline: SubtitleOutline
    ) -> None:
        for margin in (SubtitleMargin.LOW, SubtitleMargin.HIGH):
            style = look(
                video_format, subtitle_size=size, subtitle_outline=outline, subtitle_margin=margin
            )
            for blocks in (TWO_LINES, TOP):
                qt = subtitle_raster.render_screen(blocks, style)
                ours = subtitles.render_screen(blocks, style, fonts)
                assert visible(ours) == pytest.approx(visible(qt), abs=2)
                if sys.platform != "darwin":  # Core Text, which Qt uses there, draws bolder glyphs
                    assert ink(ours) == pytest.approx(ink(qt), rel=0.05)


class TestTheMargin:
    """The distance from the edge to the text is the margin of the table, whatever the outline."""

    @pytest.mark.parametrize("video_format", FORMATS, ids=lambda each: each.value)
    @pytest.mark.parametrize("margin", list(SubtitleMargin))
    def test_the_bottom_and_the_top_of_the_picture_are_at_the_margin_in_qt(
        self, qapp: object, fonts: Path, video_format: VideoFormat, margin: SubtitleMargin
    ) -> None:
        table = MARGINS if video_format is VideoFormat.HD_1080 else MARGINS_720
        for outline in SubtitleOutline:
            for size in SubtitleSize:
                style = look(
                    video_format,
                    subtitle_size=size,
                    subtitle_outline=outline,
                    subtitle_margin=margin,
                )
                _, _, _, bottom = reach(qt_picture(BOTTOM, style), style)
                _, top, _, _ = reach(qt_picture(TOP, style), style)
                assert at_the_margin(bottom, table[margin])
                assert at_the_margin(top, table[margin])

    @pytest.mark.parametrize("video_format", FORMATS, ids=lambda each: each.value)
    @pytest.mark.parametrize("margin", [SubtitleMargin.LOW, SubtitleMargin.HIGH])
    def test_and_in_the_renderer_without_qt(
        self, fonts: Path, video_format: VideoFormat, margin: SubtitleMargin
    ) -> None:
        table = MARGINS if video_format is VideoFormat.HD_1080 else MARGINS_720
        for outline in SubtitleOutline:
            style = look(video_format, subtitle_outline=outline, subtitle_margin=margin)
            _, _, _, bottom = reach(subtitles.render_screen(BOTTOM, style, fonts), style)
            _, top, _, _ = reach(subtitles.render_screen(TOP, style, fonts), style)
            assert at_the_margin(bottom, table[margin])
            assert at_the_margin(top, table[margin])


class TestTheTitleSafeArea:
    """Nothing that a television may show leaves the 5 % that it may cut off: a margin that lets
    a two-line cue (accents, descenders, a thick outline) cross it is a defect.
    """

    @pytest.mark.parametrize("video_format", FORMATS, ids=lambda each: each.value)
    @pytest.mark.parametrize("margin", list(SubtitleMargin))
    def test_no_pixel_of_the_picture_is_in_the_safe_band_in_qt(
        self, qapp: object, fonts: Path, video_format: VideoFormat, margin: SubtitleMargin
    ) -> None:
        for box in (False, True):  # the box grows outward: its edge is at the margin too
            for outline in SubtitleOutline:
                for size in SubtitleSize:
                    style = look(
                        video_format,
                        subtitle_size=size,
                        subtitle_outline=outline,
                        subtitle_margin=margin,
                        subtitle_box=box,
                    )
                    band = SAFE * style.frame_height
                    for blocks in (BOTTOM, TOP):
                        _, top, _, bottom = reach(qt_picture(blocks, style), style)
                        assert min(top, bottom) >= band, (size, outline, margin, box, blocks)

    @pytest.mark.parametrize("video_format", FORMATS, ids=lambda each: each.value)
    def test_nor_in_the_renderer_without_qt(self, fonts: Path, video_format: VideoFormat) -> None:
        for box in (False, True):
            for outline in SubtitleOutline:
                for size in SubtitleSize:
                    style = look(
                        video_format,
                        subtitle_size=size,
                        subtitle_outline=outline,
                        subtitle_margin=SubtitleMargin.LOW,  # the nearest to the edge
                        subtitle_box=box,
                    )
                    band = SAFE * style.frame_height
                    for blocks in (BOTTOM, TOP):
                        picture = subtitles.render_screen(blocks, style, fonts)
                        _, top, _, bottom = reach(picture, style)
                        assert min(top, bottom) >= band, (size, outline, box, blocks)

    def test_the_largest_thick_letters_at_the_lowest_margin_are_the_hardest_case(
        self, fonts: Path
    ) -> None:
        """The same cue with the usual outline reaches no nearer: the thick outline takes its
        width from the room of the text, not from the margin.
        """
        usual = look(subtitle_size=SubtitleSize.LARGE, subtitle_margin=SubtitleMargin.LOW)
        thick = look(
            subtitle_size=SubtitleSize.LARGE,
            subtitle_margin=SubtitleMargin.LOW,
            subtitle_outline=SubtitleOutline.THICK,
        )
        for blocks in (BOTTOM, TOP):
            near = reach(qt_picture(blocks, usual), usual)
            far = reach(qt_picture(blocks, thick), thick)
            assert min(far[1], far[3]) >= min(near[1], near[3]) - 2


@pytest.fixture(autouse=True)
def _fresh_letters() -> Iterator[None]:
    """The letters of the renderer without Qt are cached by style: a test that changes what draws
    an outline leaves none behind for the next one.
    """
    subtitles._letter.cache_clear()
    yield
    subtitles._letter.cache_clear()


class TestTheOutlineDirections:
    """Both renderers take the number of copies of the text from ``outline_directions``: a thick
    outline of 16 copies would show scallops along the diagonals of the letters.
    """

    def test_a_thick_outline_is_not_the_one_of_sixteen_copies(
        self, fonts: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        style = look(subtitle_size=SubtitleSize.LARGE, subtitle_outline=SubtitleOutline.THICK)
        assert style.outline_px > 4.0
        for render in (
            lambda: qt_picture(TWO_LINES, style),
            lambda: subtitles.render_screen(TWO_LINES, style, fonts),
        ):
            finer = render()
            monkeypatch.setattr(subtitle_raster, "outline_directions", lambda radius: 16)
            monkeypatch.setattr(subtitles, "outline_directions", lambda radius: 16)
            subtitles._letter.cache_clear()
            coarser = render()
            monkeypatch.undo()
            subtitles._letter.cache_clear()
            assert finer is not None and coarser is not None
            assert finer.rgba != coarser.rgba

    def test_the_usual_outline_is_not_touched_by_it(
        self, fonts: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """16 copies up to 4 pixels: the default look of every size stays what it was."""
        style = look(subtitle_size=SubtitleSize.LARGE)
        assert style.outline_px < 4.0
        before = qt_picture(TWO_LINES, style), subtitles.render_screen(TWO_LINES, style, fonts)
        monkeypatch.setattr(subtitle_raster, "outline_directions", lambda radius: 16)
        monkeypatch.setattr(subtitles, "outline_directions", lambda radius: 16)
        subtitles._letter.cache_clear()
        after = qt_picture(TWO_LINES, style), subtitles.render_screen(TWO_LINES, style, fonts)
        assert [p and p.rgba for p in before] == [p and p.rgba for p in after]
