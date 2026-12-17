"""The renderer without Qt, in the colors of the pieces of text (a track that keeps the styles of
its ASS file, release 1.5.0, EXPERIMENTAL): what changes when a piece has a color, and above all
what does not when none has.
"""

from __future__ import annotations

import dataclasses
import hashlib
from pathlib import Path

import pytest

from bdstyler.raster import subtitles
from bdstyler.subtitles import Block, Picture, Place, Span, SubtitleStyle

STYLE = SubtitleStyle(font_family="Liberation Sans")
RED, GREEN, BLUE, YELLOW = "#FF0000", "#00FF00", "#4060FF", "#FFFF00"


def block(alignment: int, *lines: str, color: str | None = None, **style: bool) -> Block:
    return Block(alignment, tuple((Span(line, color=color, **style),) for line in lines))


def pixels(picture: Picture | None) -> list[tuple[int, int, int, int]]:
    assert picture is not None
    return [
        tuple(picture.rgba[i : i + 4])  # type: ignore[misc]
        for i in range(0, len(picture.rgba), 4)
    ]


def opaque(picture: Picture | None, floor: int = 250) -> list[tuple[int, int, int]]:
    return [(r, g, b) for r, g, b, a in pixels(picture) if a >= floor]


SCREENS = [
    ([block(2, "Bonjour, tout le monde !", "Où êtes-vous ?")], STYLE),
    ([block(1, "À gauche"), block(9, "À droite"), block(5, "Ici")], STYLE),
    (
        [block(8, "♪ En chantant !", italic=True)],
        dataclasses.replace(STYLE, box=16, margin_bottom=88, margin_top=88, margin_side=112),
    ),
    ([block(2, "Une phrase bien trop longue pour une ligne " * 2)], STYLE),
    (
        [block(2, "En gras", bold=True), block(8, "Souligné", underline=True)],
        dataclasses.replace(
            STYLE,
            size_px=36,
            outline_px=2.0,
            frame_width=1280,
            frame_height=720,
            margin_bottom=48,
            margin_top=48,
            margin_side=64,
        ),
    ),
]
#: The digest of these five screens drawn before the colors and the places existed.
DEFAULT_DIGEST = "97651ac25dd541aa0ba10b1c6711a6436cf785ce6206e29e973f7989b5619ee6"


def digest(screens: list[tuple[list[Block], SubtitleStyle]], fonts: Path) -> str:
    total = hashlib.sha256()
    for blocks, style in screens:
        picture = subtitles.render_screen(blocks, style, fonts)
        assert picture is not None
        total.update(f"{picture.x},{picture.y},{picture.width},{picture.height}".encode())
        total.update(picture.rgba)
    return total.hexdigest()


class TestWithNoColor:
    def test_the_screens_that_have_no_color_are_drawn_as_they_always_were(
        self, bundled_fonts: Path
    ) -> None:
        assert digest(SCREENS, bundled_fonts) == DEFAULT_DIGEST

    def test_a_place_that_is_none_changes_nothing(self, bundled_fonts: Path) -> None:
        explicit = [
            ([Block(b.alignment, b.lines, None) for b in blocks], style)
            for blocks, style in SCREENS
        ]
        assert digest(explicit, bundled_fonts) == DEFAULT_DIGEST

    def test_the_letters_of_the_look_are_white_and_the_palette_gives_them_their_color(
        self, bundled_fonts: Path
    ) -> None:
        yellow_look = dataclasses.replace(STYLE, fill="#FFFF00")
        first = subtitles.render_screen([block(2, "Texte")], STYLE, bundled_fonts)
        second = subtitles.render_screen([block(2, "Texte")], yellow_look, bundled_fonts)
        assert first == second  # the fill of the look is not drawn here
        found = opaque(first)
        assert all(r == g == b for r, g, b in found)  # gray: white over black, no hue
        assert (255, 255, 255) in found and (0, 0, 0) in found


class TestOneColor:
    def test_white_is_the_same_screen_as_no_color(self, bundled_fonts: Path) -> None:
        plain = subtitles.render_screen([block(2, "Bonjour", "le monde")], STYLE, bundled_fonts)
        white = subtitles.render_screen(
            [block(2, "Bonjour", "le monde", color="#FFFFFF")], STYLE, bundled_fonts
        )
        assert white == plain  # the pixels and the place, to the byte

    @pytest.mark.parametrize("color", [RED, GREEN, BLUE, YELLOW, "#336699", "#000000"])
    def test_a_color_is_the_white_screen_recolored(self, color: str, bundled_fonts: Path) -> None:
        white = subtitles.render_screen([block(2, "Bonjour, le monde")], STYLE, bundled_fonts)
        painted = subtitles.render_screen(
            [block(2, "Bonjour, le monde", color=color)], STYLE, bundled_fonts
        )
        assert white is not None and painted is not None
        assert (painted.x, painted.y, painted.width, painted.height) == (
            (white.x, white.y, white.width, white.height)
        )
        assert painted.rgba[3::4] == white.rgba[3::4]  # the same opacity everywhere
        target = [int(color[i : i + 2], 16) for i in (1, 3, 5)]
        for index in range(0, len(white.rgba), 4):
            gray = white.rgba[index]  # white drawn is gray, the same in the three channels
            for channel in range(3):
                assert abs(painted.rgba[index + channel] - gray * target[channel] / 255) <= 1.01

    def test_the_outline_stays_black_and_the_letters_are_the_color(
        self, bundled_fonts: Path
    ) -> None:
        picture = subtitles.render_screen([block(2, "Bonjour", color=BLUE)], STYLE, bundled_fonts)
        colors = opaque(picture)
        assert colors.count((64, 96, 255)) > 500  # the letters
        assert colors.count((0, 0, 0)) > 500  # the outline
        # nothing is lighter than the color of the letters in any channel: no white anywhere
        assert all(r <= 65 and g <= 97 for r, g, _ in colors)


class TestSeveralColors:
    def test_each_piece_is_drawn_in_its_color(self, bundled_fonts: Path) -> None:
        line = (Span("Rouge ", color=RED), Span("vert ", color=GREEN), Span("bleu", color=BLUE))
        picture = subtitles.render_screen([Block(2, (line,))], STYLE, bundled_fonts)
        assert picture is not None
        found = opaque(picture)
        for color in ((255, 0, 0), (0, 255, 0), (64, 96, 255)):
            assert found.count(color) > 300, color

        # the colors are laid out one after the other: red is left of green, green left of blue
        def centre(color: tuple[int, int, int]) -> float:
            xs = [
                k % picture.width
                for k, (r, g, b, a) in enumerate(pixels(picture))
                if a >= 250 and (r, g, b) == color
            ]
            return sum(xs) / len(xs)

        assert centre((255, 0, 0)) < centre((0, 255, 0)) < centre((64, 96, 255))

    def test_a_piece_with_no_color_takes_the_fill_of_the_look(self, bundled_fonts: Path) -> None:
        look = dataclasses.replace(STYLE, fill="#FFFF00")
        line = (Span("Jaune ", color=None), Span("rouge", color=RED))
        picture = subtitles.render_screen([Block(2, (line,))], look, bundled_fonts)
        found = opaque(picture)
        assert found.count((255, 255, 0)) > 300 and found.count((255, 0, 0)) > 300
        assert (255, 255, 255) not in found

    def test_a_piece_with_no_color_beside_a_colored_one_is_white_with_a_white_look(
        self, bundled_fonts: Path
    ) -> None:
        line = (Span("Blanc ", color=None), Span("rouge", color=RED))
        found = opaque(subtitles.render_screen([Block(2, (line,))], STYLE, bundled_fonts))
        assert found.count((255, 255, 255)) > 300 and found.count((255, 0, 0)) > 300

    def test_the_two_colors_of_a_screen_do_not_leak_into_each_other(
        self, bundled_fonts: Path
    ) -> None:
        both = subtitles.render_screen(
            [
                Block(2, ((Span("Rouge", color=RED),),)),
                Block(8, ((Span("Vert", color=GREEN),),)),
            ],
            STYLE,
            bundled_fonts,
        )
        found = opaque(both)
        assert found.count((255, 0, 0)) > 100 and found.count((0, 255, 0)) > 100
        assert not any(r > 50 and g > 50 for r, g, _ in found)  # no yellow: nothing is laid twice

    def test_a_long_list_of_colors_is_drawn_and_the_caches_stay_small(
        self, bundled_fonts: Path
    ) -> None:
        subtitles._mixer.cache_clear()
        for batch in range(40):  # forty different sets of colors, one after the other
            spans = tuple(
                Span(
                    f"mot{k} ", color=f"#{(batch * 6 + k) * 5 % 256:02X}{k * 40:02X}{batch * 6:02X}"
                )
                for k in range(6)
            )
            assert subtitles.render_screen([Block(2, (spans,))], STYLE, bundled_fonts) is not None
        assert subtitles._mixer.cache_info().currsize <= 32  # the mixers are not kept for ever

    def test_the_letters_are_not_drawn_again_for_a_color(self, bundled_fonts: Path) -> None:
        """A letter is cached by its face, its glyph, its size and its outline: a color, which
        is laid over it when the picture is made, is not a reason to draw it again."""
        subtitles._letter.cache_clear()
        subtitles.render_screen([block(2, "Bonjour")], STYLE, bundled_fonts)
        misses = subtitles._letter.cache_info().misses
        for color in (RED, GREEN, BLUE, YELLOW, "#123456"):
            subtitles.render_screen([block(2, "Bonjour", color=color)], STYLE, bundled_fonts)
        assert subtitles._letter.cache_info().misses == misses


class TestAbsurdPlaces:
    """A script that puts a cue nowhere that a picture has still gives a picture, inside the frame:
    the compilation does not fail for it."""

    @pytest.mark.parametrize(
        "place",
        [
            Place(0, 0, 1e9),
            Place(1e9, 1e9, 1e9),
            Place(0, 0, 0, (1e9, 1e9)),
            Place(0, 0, 0, (-1e9, -1e9)),
            Place(0.0, 0.0, 0.0, (1e6, 1e6)),
        ],
    )
    @pytest.mark.parametrize("alignment", [1, 5, 9])
    def test_the_picture_is_there_and_inside_the_frame(
        self, place: Place, alignment: int, bundled_fonts: Path
    ) -> None:
        block_ = Block(alignment, ((Span("Nulle part", color=RED),),), place)
        picture = subtitles.render_screen([block_], STYLE, bundled_fonts)
        assert picture is not None
        assert picture.x >= 0 and picture.x + picture.width <= STYLE.frame_width
        assert picture.y >= 0 and picture.y + picture.height <= STYLE.frame_height


class TestTheBoxHasNoLetters:
    def test_a_box_adds_no_color_to_the_mixer(
        self, bundled_fonts: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """The box is black only: the colors of a screen are those of its letters, so the mixer
        (cached by them) is the same with a box or without."""
        asked: list[tuple[str, ...]] = []
        real = subtitles._mixer

        def spy(names: tuple[str, ...]) -> object:
            asked.append(names)
            return real(names)

        monkeypatch.setattr(subtitles, "_mixer", spy)
        look = dataclasses.replace(STYLE, box=16, margin_bottom=88, margin_top=88, margin_side=112)
        subtitles.render_screen([block(2, "Rouge", color=RED)], look, bundled_fonts)
        assert asked == [(RED,)]


class TestBlocksThatLandTogether:
    def test_two_places_under_the_margins_of_the_disc_are_stacked_not_overdrawn(
        self, bundled_fonts: Path
    ) -> None:
        a, b = Place(0.01, 0.01, 10 / 288), Place(0.02, 0.0, 15 / 288)  # both under the disc's
        two = subtitles.render_screen(
            [
                Block(2, ((Span("Premier", color=RED),),), a),
                Block(2, ((Span("Second", color=GREEN),),), b),
            ],
            STYLE,
            bundled_fonts,
        )
        one = subtitles.render_screen(
            [Block(2, ((Span("Second", color=GREEN),), (Span("Premier", color=RED),)))],
            STYLE,
            bundled_fonts,
        )
        assert two == one  # one block of two lines, the later above at the bottom
        assert two is not None and two.height > 100  # two rows, not one

    def test_two_places_that_are_apart_are_two_blocks_in_one_picture(
        self, bundled_fonts: Path
    ) -> None:
        picture = subtitles.render_screen(
            [
                Block(2, ((Span("Bas", color=RED),),), Place(0, 0, 0)),
                Block(2, ((Span("Plus haut", color=GREEN),),), Place(0, 0, 0.3)),
            ],
            STYLE,
            bundled_fonts,
        )
        assert (
            picture is not None and picture.height > 250
        )  # far apart: stacked, two rows would be 130


class TestUnderTheLetters:
    def test_the_box_is_black_at_its_opacity_under_the_colors(self, bundled_fonts: Path) -> None:
        look = dataclasses.replace(
            STYLE, box=16, margin_bottom=88, margin_top=88, margin_side=112, fill="#FFFF00"
        )
        picture = subtitles.render_screen(
            [block(2, "Bonjour, le monde", color=GREEN)], look, bundled_fonts
        )
        assert picture is not None
        everything = pixels(picture)
        assert everything.count((0, 0, 0, 153)) > 0.4 * len(everything)  # the box
        assert everything[0] == (0, 0, 0, 153)  # a corner of the box
        assert (0, 255, 0, 255) in everything  # the letters

    def test_a_colored_screen_with_a_box_is_as_large_as_the_white_one(
        self, bundled_fonts: Path
    ) -> None:
        look = dataclasses.replace(STYLE, box=16, margin_bottom=88, margin_top=88, margin_side=112)
        white = subtitles.render_screen([block(2, "Bonjour", "le monde")], look, bundled_fonts)
        painted = subtitles.render_screen(
            [block(2, "Bonjour", "le monde", color=RED)], look, bundled_fonts
        )
        assert white is not None and painted is not None
        assert (painted.x, painted.y, painted.width, painted.height) == (
            (white.x, white.y, white.width, white.height)
        )
        assert painted.rgba[3::4] == white.rgba[3::4]

    def test_a_720_frame_is_drawn_in_its_own_picture(self, bundled_fonts: Path) -> None:
        look = dataclasses.replace(
            STYLE,
            size_px=36,
            outline_px=2.0,
            frame_width=1280,
            frame_height=720,
            margin_bottom=48,
            margin_top=48,
            margin_side=64,
        )
        spot = Block(5, ((Span("Au centre", color=RED),),), Place(0, 0, 0, (0.5, 0.5)))
        picture = subtitles.render_screen([spot], look, bundled_fonts)
        assert picture is not None
        assert picture.x + picture.width <= 1280 and picture.y + picture.height <= 720
        assert abs(picture.x + picture.width / 2 - 640) < 12  # the center of the point
        assert abs(picture.y + picture.height / 2 - 360) < 20
        assert (255, 0, 0) in opaque(picture)
