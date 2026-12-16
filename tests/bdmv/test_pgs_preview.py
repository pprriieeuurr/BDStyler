"""What a player shows of a subtitle picture (``bdmv/pgs_preview.py``): the picture that goes
through the palette of the PGS stream and comes back as pixels, for the preview of the look.
"""

from __future__ import annotations

import pytest

from bdstyler.bdmv import pgs, pgs_preview
from bdstyler.diagnostics.ig_pictures import ycrcb_to_rgb
from bdstyler.subtitles import Picture

OPAQUE = 255


def picture(
    pixels: list[list[tuple[int, int]]], x: int = 40, y: int = 30, wide: int = 24, high: int = 16
) -> Picture:
    """``pixels``: rows of (gray, opacity), as the renderers draw white letters outlined in
    black; the rest of the ``wide`` × ``high`` picture is transparent.
    """
    rgba = bytearray(wide * high * 4)
    for row, line in enumerate(pixels):
        for column, (gray, opacity) in enumerate(line):
            at = (row * wide + column) * 4
            rgba[at : at + 4] = bytes((gray, gray, gray, opacity))
    return Picture(rgba=bytes(rgba), width=wide, height=high, x=x, y=y)


def letter(inner: int = 12, ring: int = 2) -> Picture:
    """A white block of ``inner`` pixels with a black ring of ``ring`` pixels around it."""
    size = inner + 2 * ring
    inside = range(ring, size - ring)
    rows = [
        [(255, OPAQUE) if r in inside and c in inside else (0, OPAQUE) for c in range(size)]
        for r in range(size)
    ]
    return picture(rows, wide=size, high=size)


def pixel(shown: Picture, column: int, row: int) -> tuple[int, int, int, int]:
    at = (row * shown.width + column) * 4
    red, green, blue, opacity = shown.rgba[at : at + 4]
    return red, green, blue, opacity


def close(found: tuple[int, ...], expected: tuple[int, ...], by: int = 2) -> bool:
    return all(abs(a - b) <= by for a, b in zip(found, expected, strict=True))


class TestTheColors:
    def test_white_letters_with_a_black_outline(self) -> None:
        shown = pgs_preview.displayed(letter(), "#FFFFFF", "#000000")
        assert shown is not None
        middle = shown.width // 2
        assert close(pixel(shown, middle, middle), (255, 255, 255, 255))
        assert close(pixel(shown, 0, 0), (0, 0, 0, 255))  # the outline: black
        assert close(pixel(shown, middle, 0), (0, 0, 0, 255))

    def test_yellow_letters_keep_a_black_outline(self) -> None:
        shown = pgs_preview.displayed(letter(), "#FFE600", "#000000")
        assert shown is not None
        middle = shown.width // 2
        assert close(pixel(shown, middle, middle), (255, 230, 0, 255), by=3)
        assert close(pixel(shown, 0, 0), (0, 0, 0, 255))

    def test_the_outline_color_is_the_one_asked_for(self) -> None:
        """The palette goes from the outline color to the letters', not the other way round."""
        shown = pgs_preview.displayed(letter(), "#FFFFFF", "#FF0000")
        assert shown is not None
        assert close(pixel(shown, 0, 0), (255, 0, 0, 255), by=3)
        assert close(pixel(shown, shown.width // 2, shown.width // 2), (255, 255, 255, 255))

    def test_a_gray_in_between_is_a_mix_of_the_two(self) -> None:
        """The red of the picture says the blend (16 steps) between the outline and the letters."""
        shown = pgs_preview.displayed(picture([[(128, OPAQUE)] * 12] * 10), "#FFFFFF", "#000000")
        assert shown is not None
        red, green, blue, _ = pixel(shown, 3, 3)
        assert red == green == blue
        assert 120 <= red <= 136  # 8 of the 15 blends of the way, in studio levels

    def test_the_color_is_the_one_of_the_stream_palette(self) -> None:
        """Whatever the colors, the pixels are what the palette entry of the index says."""
        entries = {e[0]: e for e in pgs.palette("#FFE600", "#102030")}
        quantized = pgs.quantize(letter())
        assert quantized is not None
        indices = quantized[0]
        shown = pgs_preview.displayed(letter(), "#FFE600", "#102030")
        assert shown is not None
        for index, at in {indices[0]: 0, indices[len(indices) // 2]: len(indices) // 2}.items():
            _, y, cr, cb, opacity = entries[index]
            assert close(
                tuple(shown.rgba[at * 4 : at * 4 + 4]), (*ycrcb_to_rgb(y, cr, cb), opacity), by=1
            )


class TestTheOpacity:
    def test_each_step_of_the_opacity_is_the_palette_s(self) -> None:
        """15 levels: the opacity of a pixel is that of the entry it is quantized to."""
        opacities = list(range(8, 256, 7))
        rows = [[(255, opacity) for opacity in opacities]] * 9
        source = picture(rows, wide=len(opacities), high=9)
        shown = pgs_preview.displayed(source, "#FFFFFF", "#000000")
        assert shown is not None and shown.width == len(opacities)
        for column, opacity in enumerate(opacities):
            level = opacity * 15 // 256
            assert pixel(shown, column, 4)[3] == round((level + 1) * 255 / 15)

    def test_what_is_not_visible_is_transparent(self) -> None:
        shown = pgs_preview.displayed(letter(), "#FFFFFF", "#000000")
        assert shown is not None
        assert all(shown.rgba[at + 3] == 255 for at in range(0, len(shown.rgba), 4))

    def test_nothing_visible_is_nothing(self) -> None:
        faint = picture([[(255, 7)] * 10] * 10)  # under the 8 from which the stream shows a pixel
        assert pgs_preview.displayed(faint, "#FFFFFF", "#000000") is None


class TestThePlace:
    def test_the_picture_is_cut_to_what_is_visible_and_keeps_its_place(self) -> None:
        rows = [[(255, OPAQUE)] * 10 for _ in range(10)]
        source = picture([[(0, 0)] * 3 + row for row in rows], x=100, y=200, wide=16, high=14)
        shown = pgs_preview.displayed(source, "#FFFFFF", "#000000")
        assert shown is not None
        assert (shown.x, shown.y, shown.width, shown.height) == (103, 200, 10, 10)

    def test_a_small_picture_is_padded_as_the_stream_does(self) -> None:
        """An object is at least 8 × 8: the padding is transparent."""
        shown = pgs_preview.displayed(picture([[(255, OPAQUE)] * 3] * 3), "#FFFFFF", "#000000")
        assert shown is not None and (shown.width, shown.height) == (8, 8)
        assert pixel(shown, 1, 1)[3] == 255 and pixel(shown, 6, 6)[3] == 0

    def test_the_size_of_the_pixels_is_that_of_the_picture(self) -> None:
        shown = pgs_preview.displayed(letter(), "#FFFFFF", "#000000")
        assert shown is not None
        assert len(shown.rgba) == shown.width * shown.height * 4


class TestTheConversion:
    def test_the_inverse_of_the_color_space_is_that_of_the_judge(self) -> None:
        """The 241 colors of the palette, back to RGB, as the independent judge of the menus does
        it (``diagnostics.ig_pictures``): a swapped matrix or a wrong range shows here.
        """
        for fill in ("#FFFFFF", "#FFE600", "#00A0FF"):
            for _, y, cr, cb, _opacity in pgs.palette(fill, "#000000"):
                assert pgs_preview._rgb(y, cr, cb) == pytest.approx(ycrcb_to_rgb(y, cr, cb), abs=1)

    def test_black_and_white_come_back_as_black_and_white(self) -> None:
        assert pgs_preview._rgb(16, 128, 128) == (0, 0, 0)
        assert pgs_preview._rgb(235, 128, 128) == (255, 255, 255)
