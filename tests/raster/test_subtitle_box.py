"""The box behind the text, in both renderers (release 1.5, EXPERIMENTAL): the Qt one of the desktop
and the one without Qt of the Android application draw the same box, in the same places, at the
same opacity, under the outline and the text, and the edge of the box is where the margin says.

Both draw with Liberation Sans (the ``fonts`` fixture loads it in Qt too), so the places are
tested with a tolerance of a few pixels and never against the color of an antialiased pixel: what
is tested exactly is what the box alone draws, where nothing else does.
"""

from __future__ import annotations

import dataclasses
import sys
from pathlib import Path

import pytest

from bdstyler.core.subtitle_look import MARGINS, MARGINS_720, SIDE_MARGIN, SIDE_MARGIN_720
from bdstyler.models import SubtitleMargin, SubtitleOutline, SubtitleSize, VideoFormat
from bdstyler.raster import subtitles
from bdstyler.subtitles import BOX_OPACITY, Block, Picture, SubtitleStyle

from .test_subtitle_look import FORMATS, SHOWN, TOP, TWO_LINES, look, qt_picture, reach
from .test_subtitles import block, ink, visible


def drawn(renderer: str, blocks: list[Block], style: SubtitleStyle, fonts: Path) -> Picture:
    picture = (
        qt_picture(blocks, style)
        if renderer == "qt"
        else subtitles.render_screen(blocks, style, fonts)
    )
    assert picture is not None
    return picture


def without_box(style: SubtitleStyle) -> SubtitleStyle:
    """The same style with the box taken away and everything else kept: the text is where the
    box puts it (the box moves the text inward by its padding), the cue is drawn the same.
    """
    return dataclasses.replace(style, box=0)


def pixel_at(picture: Picture | None, x: int, y: int) -> tuple[int, int, int, int]:
    """The RGBA of the pixel (x, y) of the frame; transparent where the picture is not."""
    if picture is None:
        return 0, 0, 0, 0
    column, row = x - picture.x, y - picture.y
    if not (0 <= column < picture.width and 0 <= row < picture.height):
        return 0, 0, 0, 0
    at = 4 * (row * picture.width + column)
    r, g, b, a = picture.rgba[at : at + 4]
    return r, g, b, a


def pixels_of(picture: Picture) -> list[tuple[int, int, tuple[int, int, int, int]]]:
    return [
        (
            picture.x + column,
            picture.y + row,
            pixel_at(picture, picture.x + column, picture.y + row),
        )
        for row in range(picture.height)
        for column in range(picture.width)
    ]


RENDERERS = ["qt", "ours"]


@pytest.mark.parametrize("outline", list(SubtitleOutline))
@pytest.mark.parametrize("size", list(SubtitleSize))
@pytest.mark.parametrize("video_format", FORMATS, ids=lambda each: each.value)
class TestTheTwoRenderersAgree:
    def test_the_box_is_drawn_alike(
        self, fonts: Path, video_format: VideoFormat, size: SubtitleSize, outline: SubtitleOutline
    ) -> None:
        for margin in (SubtitleMargin.LOW, SubtitleMargin.HIGH):
            style = look(
                video_format,
                subtitle_size=size,
                subtitle_outline=outline,
                subtitle_margin=margin,
                subtitle_box=True,
            )
            for blocks in (TWO_LINES, TOP):
                qt = qt_picture(blocks, style)
                ours = subtitles.render_screen(blocks, style, fonts)
                assert visible(ours) == pytest.approx(visible(qt), abs=2)
                if sys.platform != "darwin":  # Core Text, which Qt uses there, draws bolder glyphs
                    assert ink(ours) == pytest.approx(ink(qt), rel=0.05)


@pytest.mark.parametrize("renderer", RENDERERS)
class TestWhatTheBoxDrawsAlone:
    """Where nothing else is drawn, a pixel is transparent or the black of the box, at its one
    opacity: the same cue is drawn with and without the box, and the second tells where the text
    and its outline are.
    """

    @pytest.fixture
    def cue(self) -> list[Block]:
        # two lines of different widths: the box is a staircase, with a band where they meet
        return TWO_LINES

    @pytest.mark.parametrize("video_format", FORMATS, ids=lambda each: each.value)
    def test_every_pixel_that_no_text_draws_is_the_box_or_nothing(
        self, fonts: Path, renderer: str, cue: list[Block], video_format: VideoFormat
    ) -> None:
        for size in SubtitleSize:
            boxed_style = look(video_format, subtitle_size=size, subtitle_box=True)
            plain = drawn(renderer, cue, without_box(boxed_style), fonts)
            boxed = drawn(renderer, cue, boxed_style, fonts)
            slack = 1 if renderer == "qt" else 0  # Qt rounds a premultiplied color
            seen = set()
            for x, y, pixel in pixels_of(boxed):
                if pixel_at(plain, x, y)[3] != 0:
                    continue  # the text and its outline
                seen.add(pixel[3])
                assert pixel[3] == 0 or abs(pixel[3] - BOX_OPACITY) <= slack, (x, y, pixel)
                if pixel[3]:
                    assert pixel[:3] == (0, 0, 0)  # black
            assert any(abs(alpha - BOX_OPACITY) <= slack for alpha in seen)
            assert max(seen) <= BOX_OPACITY + slack  # nowhere darker: no layer is drawn twice

    def test_the_band_where_two_lines_meet_is_no_darker_and_has_no_gap(
        self, fonts: Path, renderer: str, cue: list[Block]
    ) -> None:
        """The padding of the first line and that of the second overlap in a band. A column inside
        the narrow second line's box, from the top of the box to its bottom, is the box at its one
        opacity all the way (no text on it): two layers would be darker in the band, and
        rectangles that do not meet would leave a gap.
        """
        style = look(subtitle_box=True)
        boxed = drawn(renderer, cue, style, fonts)
        plain = drawn(renderer, cue, without_box(style), fonts)
        last = boxed.y + boxed.height - 1
        narrow_left = next(
            column for column in range(boxed.width) if pixel_at(boxed, boxed.x + column, last)[3]
        )
        x = boxed.x + narrow_left + 3
        slack = 1 if renderer == "qt" else 0
        column = [
            (y, pixel_at(boxed, x, y), pixel_at(plain, x, y))
            for y in range(boxed.y, boxed.y + boxed.height)
        ]
        empty = [(y, p) for y, p, u in column if u[3] == 0]
        assert len(empty) > boxed.height // 2  # most of the column is the box alone
        for y, pixel in empty:
            assert abs(pixel[3] - BOX_OPACITY) <= slack, (y, pixel)

    def test_the_outline_and_the_text_are_drawn_over_the_box(
        self, fonts: Path, renderer: str, cue: list[Block]
    ) -> None:
        """A pixel that the text or its outline draws solid stays as it was: the box is under."""
        style = look(subtitle_box=True)
        plain = drawn(renderer, cue, without_box(style), fonts)
        boxed = drawn(renderer, cue, style, fonts)
        solid = [(x, y, pixel) for x, y, pixel in pixels_of(plain) if pixel[3] == 255]
        assert len(solid) > 500  # the cue has letters
        slack = 2 if renderer == "qt" else 0
        for x, y, pixel in solid:
            seen = pixel_at(boxed, x, y)
            assert seen[3] == 255, (x, y)
            assert all(abs(a - b) <= slack for a, b in zip(seen[:3], pixel[:3], strict=True))
        # and next to a letter, the black of the outline is as opaque as ever, not the box's 153
        outline = [pixel for _, _, pixel in solid if pixel[0] < 16]
        assert outline

    def test_the_box_is_wider_than_the_ink_by_the_padding(
        self, fonts: Path, renderer: str, cue: list[Block]
    ) -> None:
        style = look(subtitle_box=True)
        plain = visible(drawn(renderer, cue, without_box(style), fonts), SHOWN)
        boxed = visible(drawn(renderer, cue, style, fonts), SHOWN)
        # (the outline, 3 pixels, is in the ink; the letters start a little inside their line)
        assert boxed[0] == pytest.approx(plain[0] - style.box, abs=6)
        assert boxed[2] == pytest.approx(plain[2] + style.box, abs=6)


@pytest.mark.parametrize("renderer", RENDERERS)
@pytest.mark.parametrize("video_format", FORMATS, ids=lambda each: each.value)
class TestTheEdgeOfTheBoxIsWhereTheMarginSays:
    """The margin is the distance to the box when there is one: the box grows outward from the
    text, so its edge sits at the margin of the table, for each of the four sides.
    """

    @pytest.mark.parametrize("margin", list(SubtitleMargin))
    def test_the_bottom_and_the_top_edges(
        self, fonts: Path, renderer: str, video_format: VideoFormat, margin: SubtitleMargin
    ) -> None:
        table = MARGINS if video_format is VideoFormat.HD_1080 else MARGINS_720
        for outline in SubtitleOutline:
            for size in SubtitleSize:
                style = look(
                    video_format,
                    subtitle_size=size,
                    subtitle_outline=outline,
                    subtitle_margin=margin,
                    subtitle_box=True,
                )
                bottom = reach(drawn(renderer, TWO_LINES, style, fonts), style)[3]
                top = reach(drawn(renderer, TOP, style, fonts), style)[1]
                assert bottom == pytest.approx(table[margin], abs=1), (size, outline, "bottom")
                assert top == pytest.approx(table[margin], abs=1), (size, outline, "top")

    def test_the_left_and_the_right_edges(
        self, fonts: Path, renderer: str, video_format: VideoFormat
    ) -> None:
        side = SIDE_MARGIN if video_format is VideoFormat.HD_1080 else SIDE_MARGIN_720
        for size in SubtitleSize:
            style = look(video_format, subtitle_size=size, subtitle_box=True)
            left = reach(
                drawn(renderer, [block(1, "À gauche", "et à gauche")], style, fonts), style
            )
            right = reach(
                drawn(renderer, [block(3, "À droite", "et à droite")], style, fonts), style
            )
            assert left[0] == pytest.approx(side, abs=1), size
            assert right[2] == pytest.approx(side, abs=1), size

    def test_a_long_line_fills_the_room_between_the_side_margins(
        self, fonts: Path, renderer: str, video_format: VideoFormat
    ) -> None:
        """A line that is cut to fit has its box from one side margin to the other."""
        side = SIDE_MARGIN if video_format is VideoFormat.HD_1080 else SIDE_MARGIN_720
        style = look(video_format, subtitle_box=True)
        long_line = [block(2, "Une phrase bien trop longue pour tenir sur une seule ligne " * 3)]
        left, _, right, _ = reach(drawn(renderer, long_line, style, fonts), style)
        assert side - 1 <= left <= side + 90  # the widest row nearly fills the room
        assert side - 1 <= right <= side + 90


@pytest.mark.parametrize("renderer", RENDERERS)
def test_a_cue_with_no_box_has_none_at_the_opacity_of_the_box(fonts: Path, renderer: str) -> None:
    """Nothing of the box is drawn when it is off: no pixel of a plain cue is at its opacity but
    by the chance of an antialiased edge, and far from all of them (a box is a large area).
    """
    plain = drawn(renderer, TWO_LINES, look(), fonts)
    boxed = drawn(renderer, TWO_LINES, look(subtitle_box=True), fonts)
    count = [
        sum(1 for _, _, p in pixels_of(each) if abs(p[3] - BOX_OPACITY) <= 1)
        for each in (plain, boxed)
    ]
    assert count[0] < 0.02 * plain.width * plain.height
    assert count[1] > 0.4 * boxed.width * boxed.height


class TestTheRendererWithoutQt:
    def test_the_letters_are_not_drawn_again_for_a_box(self, fonts: Path) -> None:
        """A letter is drawn for a height of letters and a width of outline: a box, a color or the
        look of another track does not change either, so the letters are the ones already drawn
        (a feature film with a boxed track would else draw every letter twice on the phone).
        """
        subtitles._letter.cache_clear()
        subtitles.render_screen(TWO_LINES, look(), fonts)
        letters = subtitles._letter.cache_info()
        subtitles.render_screen(TWO_LINES, look(subtitle_box=True), fonts)
        again = subtitles._letter.cache_info()
        assert again.misses == letters.misses
        assert again.hits > letters.hits

    def test_the_lines_of_the_box_are_kept_in_a_small_cache(self) -> None:
        """Every cue has other widths: a cache that never forgets would grow with the film."""
        info = subtitles._box_line.cache_info()
        assert info.maxsize is not None and 0 < info.maxsize <= 256
        subtitles._box_line.cache_clear()
        for width in range(300, 300 + 4 * info.maxsize):
            subtitles._box_line(width)
        assert subtitles._box_line.cache_info().currsize <= info.maxsize

    def test_a_rectangle_of_the_box_holds_one_line_that_all_its_rows_share(self) -> None:
        """A rectangle is as many rows as its height, all the same integer: the one that the cache
        keeps for its width, not a copy for each row (a box is many rows of a big integer).
        """
        ink = subtitles._box(300, 90)
        rows = list(ink.lines.values())
        assert len(rows) == 90 and len({id(row) for row in rows}) == 1
        assert rows[0] is subtitles._box_line(300)
        assert (ink.left, ink.width) == (0, 300)

    def test_a_box_cut_by_the_frame_is_drawn_inside_it(self, fonts: Path) -> None:
        style = look(subtitle_box=True)
        picture = subtitles.render_screen([block(2, "W" * 80)], style, fonts)
        assert picture is not None
        assert picture.x >= 0 and picture.x + picture.width <= style.frame_width
        assert picture.y + picture.height <= style.frame_height
