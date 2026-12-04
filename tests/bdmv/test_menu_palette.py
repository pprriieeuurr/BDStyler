"""Palette shared by the buttons of a menu: at most 255 colors, flat areas kept exactly — and
``bdmvkit.igs.quantize``, the judge, then keeps every color as it is.
"""

from __future__ import annotations

from types import ModuleType

import pytest

from bdstyler.bdmv.menu_palette import MAX_COLORS, color_count, share_palette

RED = bytes([192, 38, 45, 255])
WHITE = bytes([255, 255, 255, 255])
FAINT = bytes([255, 255, 255, 15])  # a fill at 6 % (#FFFFFF0F)


def shades(count: int, alpha: int = 255) -> bytes:
    """``count`` distinct colors, one pixel each, still distinct with 5 bits per channel: the
    antialiasing of edges in several colors."""
    return b"".join(
        bytes([8 * (k % 32), 8 * (k // 32 % 32), 64 + 8 * (k // 1024), alpha]) for k in range(count)
    )


def pixels(picture: bytes) -> list[bytes]:
    return [picture[i : i + 4] for i in range(0, len(picture), 4)]


def visible(picture: bytes) -> set[bytes]:
    return {pixel for pixel in pixels(picture) if pixel[3]}


@pytest.fixture
def igs() -> ModuleType:
    return pytest.importorskip("bdmvkit.igs")


class TestSharePalette:
    def test_pictures_that_fit_come_back_unchanged(self) -> None:
        pictures = [RED * 50 + shades(200), WHITE * 10 + bytes([1, 2, 3, 0]) * 5]
        assert share_palette(pictures) == pictures

    def test_many_colors_fit_in_the_palette_flat_areas_exact(self) -> None:
        text = RED * 5000 + WHITE * 2000 + shades(1000)
        (shared,) = share_palette([text])
        assert color_count([text]) == 1002 and color_count([shared]) == MAX_COLORS
        assert shared[: 7000 * 4] == text[: 7000 * 4]  # the fill and the text, untouched

    def test_every_color_comes_from_the_pictures(self) -> None:
        text = RED * 300 + shades(900)
        (shared,) = share_palette([text])
        assert visible(shared) <= visible(text)

    def test_the_palette_is_shared_between_the_pictures(self) -> None:
        first, second = RED * 100 + shades(200), WHITE * 100 + shades(200, alpha=128)
        shared = share_palette([first, second])
        assert color_count([first]) <= MAX_COLORS and color_count([second]) <= MAX_COLORS
        assert color_count(shared) == MAX_COLORS < color_count([first, second])

    def test_transparent_pixels_are_left_alone_and_take_no_entry(self) -> None:
        clear = b"".join(bytes([k, 255 - k, 7, 0]) for k in range(256))  # alpha 0, any color
        text = clear + RED * 100 + shades(600)
        (shared,) = share_palette([text])
        assert shared[: len(clear)] == clear
        assert color_count([clear]) == 0

    def test_a_faint_fill_keeps_its_opacity(self) -> None:
        text = FAINT * 4000 + shades(800)
        (shared,) = share_palette([text])
        assert shared[: 4000 * 4] == FAINT * 4000

    def test_a_rare_shade_far_from_everything_keeps_its_own_entry(self) -> None:
        lone = bytes([0, 255, 0, 255])  # one green pixel among reds and blues
        text = RED * 3000 + shades(700) + lone
        (shared,) = share_palette([text])
        assert shared[-4:] == lone

    def test_the_result_does_not_depend_on_the_order_of_the_pictures(self) -> None:
        first, second = RED * 100 + shades(400), WHITE * 100 + shades(300, alpha=200)
        assert share_palette([first, second]) == share_palette([second, first])[::-1]

    def test_a_smaller_palette_can_be_asked_for(self) -> None:
        text = RED * 10 + WHITE * 5 + shades(30)
        (shared,) = share_palette([text], limit=16)
        assert color_count([shared]) == 16 and shared[:60] == text[:60]

    def test_bad_pictures_and_limits_are_refused(self) -> None:
        with pytest.raises(ValueError, match="4 bytes"):
            share_palette([b"\x00" * 6])
        with pytest.raises(ValueError, match="at least one"):
            share_palette([RED], limit=0)


class TestJudgedByBdmvkit:
    """``igs.quantize`` drops low bits of every channel until at most 255 colors are left."""

    def test_the_shared_colors_go_through_unchanged(self, igs: ModuleType) -> None:
        pictures = [RED * 3000 + shades(700), FAINT * 2000 + WHITE * 500 + shades(400, 90)]
        shared = share_palette(pictures)
        palette, indexed = igs.quantize(shared)
        assert {bytes(entry) for entry in palette} == set().union(*map(visible, shared))
        table = [None, *(bytes(entry) for entry in palette)]
        for picture, indexes in zip(shared, indexed, strict=True):
            rebuilt = [table[k] for k in indexes]
            assert all(
                k == 0 if not pixel[3] else got == pixel
                for pixel, got, k in zip(pixels(picture), rebuilt, indexes, strict=True)
            )

    def test_without_it_a_faint_fill_vanishes_and_an_opaque_one_lets_light_through(
        self, igs: ModuleType
    ) -> None:
        """The case the shared palette exists for (the templates' menus fell to 3 bits)."""
        pictures = [FAINT * 2000 + WHITE * 2000 + shades(1500)]
        palette, (indexes,) = igs.quantize(pictures)
        assert indexes[0] == 0  # the faint fill: transparent
        assert palette[indexes[2000] - 1][3] < 255  # the white: no longer opaque
        palette, (indexes,) = igs.quantize(share_palette(pictures))
        assert tuple(palette[indexes[0] - 1]) == tuple(FAINT)
        assert tuple(palette[indexes[2000] - 1]) == tuple(WHITE)
