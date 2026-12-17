"""The subtitles drawn without Qt against those that Qt draws: places, sizes and colors."""

from __future__ import annotations

import dataclasses
import statistics
import sys
from operator import mul
from pathlib import Path

import pytest

from bdstyler.core.pipeline import subtitle_style
from bdstyler.gui import subtitle_raster
from bdstyler.models import DiscSettings, SubtitleSize, VideoFormat
from bdstyler.raster import subtitles
from bdstyler.subtitles import Block, Picture, Place, Span, SubtitleError, SubtitleStyle

STYLE = SubtitleStyle(font_family="Liberation Sans")


def block(alignment: int, *lines: str, **style: bool) -> Block:
    return Block(alignment, tuple((Span(line, **style),) for line in lines))


RED, GREEN, BLUE, YELLOW = "#FF0000", "#00FF00", "#4060FF", "#FFFF00"


def colored(alignment: int, *words: str, **style: bool) -> Block:
    """One line, a piece for each word, in the four colors in turn."""
    colors = (RED, GREEN, BLUE, YELLOW)
    spans = tuple(Span(word, color=colors[k % 4], **style) for k, word in enumerate(words))
    return Block(alignment, (spans,))


def visible(picture: Picture | None, floor: int = 64) -> tuple[int, int, int, int]:
    """Left, top, right and bottom of what a disc shows of a picture: the pixels at least
    ``floor`` opaque (of 255; the stream shows from 8).
    """
    assert picture is not None
    width, opacity = picture.width, picture.rgba[3::4]
    assert len(opacity) == width * picture.height
    rows = [y for y in range(picture.height) if max(opacity[y * width : (y + 1) * width]) >= floor]
    columns = [x for x in range(width) if max(opacity[x::width]) >= floor]
    left, top = picture.x, picture.y
    return left + columns[0], top + rows[0], left + columns[-1] + 1, top + rows[-1] + 1


def ink(picture: Picture | None) -> tuple[int, int]:
    """Amount of white, then of white and black together."""
    assert picture is not None
    *colors, opacity = (picture.rgba[channel::4] for channel in range(4))
    return sum(sum(map(mul, color, opacity)) for color in colors), 3 * 255 * sum(opacity)


@pytest.mark.parametrize(
    "blocks",
    [
        pytest.param([block(2, "Bonjour, tout le monde !", "Où êtes-vous ?")], id="two lines"),
        pytest.param([block(2, "Une phrase bien trop longue pour une ligne " * 2)], id="cut"),
        pytest.param([block(1, "À gauche"), block(9, "À droite"), block(5, "Ici")], id="corners"),
        pytest.param([block(8, "♪ En chantant !", italic=True)], id="italic"),
        pytest.param([block(2, "En gras", bold=True)], id="bold"),
        pytest.param([block(2, "Souligné", underline=True)], id="underline"),
        pytest.param([block(2, "W" * 60)], id="wider than the frame"),
        pytest.param([colored(2, "Rouge ", "vert ", "bleu")], id="three colors"),
        pytest.param([colored(8, "Rouge", italic=True)], id="a color and a style"),
        pytest.param(
            [Block(2, ((Span("Sans "), Span("rouge", color=RED)),))], id="a piece with no color"
        ),
        pytest.param(
            [Block(8, ((Span("En haut", color=YELLOW),),), Place(0.05, 0.05, 0.12))],
            id="a margin from the top",
        ),
        pytest.param(
            [Block(4, ((Span("À gauche", color=GREEN),),), Place(0.2, 0.0, 0.0))],
            id="a margin at the left",
        ),
        pytest.param(
            [Block(2, ((Span("Une phrase bien trop longue pour une ligne " * 2, color=YELLOW),),),
                   Place(0.2, 0.2, 0.0))],
            id="cut between margins",
        ),
        pytest.param(
            [Block(5, ((Span("Au centre", color=RED),),), Place(0, 0, 0, (0.5, 0.5)))],
            id="a point",
        ),
        pytest.param(
            [Block(9, ((Span("Coin", color=BLUE),),), Place(0, 0, 0, (0.95, 0.05)))],
            id="a point in a corner",
        ),
        pytest.param(
            [
                Block(2, ((Span("Bas", color=YELLOW),),)),
                Block(8, ((Span("Haut", color=GREEN),),), Place(0.0, 0.0, 0.1)),
            ],
            id="a top and a bottom block",
        ),
    ],
)  # fmt: skip
@pytest.mark.parametrize("box", [0, 16], ids=["no box", "box"])
def test_like_qt(blocks: list[Block], box: int, fonts: Path) -> None:
    # the margins are the distance to the box: the text is its padding further in
    style = dataclasses.replace(
        STYLE, box=box, margin_bottom=72 + box, margin_top=72 + box, margin_side=96 + box
    )
    qt = subtitle_raster.render_screen(blocks, style)
    ours = subtitles.render_screen(blocks, style, fonts)
    assert visible(ours) == pytest.approx(visible(qt), abs=2)
    if sys.platform != "darwin":  # Core Text, which Qt uses there, draws bolder glyphs
        assert ink(ours) == pytest.approx(ink(qt), rel=0.05)


def median_color(picture: Picture | None, color: str, tolerance: int = 60) -> tuple[float, ...]:
    """The median of the opaque pixels that are close to ``color``: what the letters of that color
    are drawn in, once the antialiased edge, which is a mix with the outline, is left out."""
    assert picture is not None
    wanted = [int(color[i : i + 2], 16) for i in (1, 3, 5)]
    found = [
        picture.rgba[i : i + 3]
        for i in range(0, len(picture.rgba), 4)
        if picture.rgba[i + 3] == 255
        and all(abs(picture.rgba[i + k] - wanted[k]) < tolerance for k in range(3))
    ]
    assert len(found) > 100, color
    return tuple(statistics.median(pixel[k] for pixel in found) for k in range(3))


@pytest.mark.parametrize("box", [0, 16], ids=["no box", "box"])
def test_the_letters_of_each_piece_are_in_the_color_of_the_piece_in_both_renderers(
    box: int, fonts: Path
) -> None:
    """Within 6 levels of the color asked for, in the renderer with Qt and in the one without."""
    block = colored(2, "Rouge", "vert", "bleu", "jaune")
    style = dataclasses.replace(
        STYLE, box=box, margin_bottom=72 + box, margin_top=72 + box, margin_side=96 + box
    )
    for picture in (
        subtitle_raster.render_screen([block], style),
        subtitles.render_screen([block], style, fonts),
    ):
        for color in (RED, GREEN, BLUE, YELLOW):
            wanted = [int(color[i : i + 2], 16) for i in (1, 3, 5)]
            assert median_color(picture, color) == pytest.approx(wanted, abs=6)


def test_without_outline(fonts: Path) -> None:
    picture = subtitles.render_screen([block(2, "Nu")], SubtitleStyle(outline_px=0), fonts)
    white, total = ink(picture)
    assert white == total


def test_the_picture_stays_inside_the_frame(fonts: Path) -> None:
    style = SubtitleStyle(margin_bottom=-30)  # half below the frame: cut
    picture = subtitles.render_screen([block(2, "Rogné")], style, fonts)
    assert picture is not None and picture.y + picture.height == style.frame_height


def test_nothing_to_draw(fonts: Path) -> None:
    assert subtitles.render_screen([], STYLE, fonts) is None
    assert subtitles.render_screen([Block(2, ())], STYLE, fonts) is None


@pytest.mark.parametrize("text", ["Le mot שלום", "こんにちは", "مرحبا"])
def test_another_alphabet_is_refused(text: str, fonts: Path) -> None:
    with pytest.raises(SubtitleError, match=f"{text.split()[-1]} » ne peut pas être dessiné"):
        subtitles.render_screen([block(2, text)], STYLE, fonts)


@pytest.mark.parametrize("size", list(SubtitleSize))
def test_the_sizes_of_the_project_like_qt(size: SubtitleSize, fonts: Path) -> None:
    """The look chosen in the project (``DiscSettings``) is drawn alike with and without Qt."""
    style = dataclasses.replace(
        subtitle_style(DiscSettings(subtitle_size=size)), font_family="Liberation Sans"
    )
    blocks = [block(2, "Bonjour, tout le monde !", "Où êtes-vous ?")]
    qt = subtitle_raster.render_screen(blocks, style)
    ours = subtitles.render_screen(blocks, style, fonts)
    assert visible(ours) == pytest.approx(visible(qt), abs=2)


@pytest.mark.parametrize("size", list(SubtitleSize))
def test_the_sizes_of_a_720_disc_like_qt(size: SubtitleSize, fonts: Path) -> None:
    """A 720 disc is drawn in its 1280 × 720 picture, alike with and without Qt."""
    style = dataclasses.replace(
        subtitle_style(DiscSettings(video_format=VideoFormat.HD_720, subtitle_size=size)),
        font_family="Liberation Sans",
    )
    blocks = [block(2, "Bonjour, tout le monde !", "Où êtes-vous ?")]
    qt = subtitle_raster.render_screen(blocks, style)
    ours = subtitles.render_screen(blocks, style, fonts)
    assert visible(ours) == pytest.approx(visible(qt), abs=2)
    left, top, right, bottom = visible(ours)
    assert 0 <= left < right <= 1280 and 0 <= top < bottom <= 720


@pytest.mark.parametrize("size", list(SubtitleSize))
def test_the_letters_of_a_720_disc_take_the_share_of_the_picture_that_a_1080_disc_gives(
    size: SubtitleSize, fonts: Path
) -> None:
    blocks = [block(2, "Bonjour, tout le monde !", "Où êtes-vous ?")]
    places = {}
    for video_format in VideoFormat:
        style = dataclasses.replace(
            subtitle_style(DiscSettings(video_format=video_format, subtitle_size=size)),
            font_family="Liberation Sans",
        )
        left, top, right, bottom = visible(subtitles.render_screen(blocks, style, fonts))
        wide, high = video_format.size
        places[video_format] = (left / wide, top / high, right / wide, bottom / high)
    # the same place and the same height in the picture, give or take the pixel of the rounding
    assert places[VideoFormat.HD_720] == pytest.approx(places[VideoFormat.HD_1080], abs=0.012)
