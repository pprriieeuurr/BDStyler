"""Palette shared by the buttons of a menu: at most 254 colors, flat areas kept exactly — and
``bdmvkit.igs.quantize``, the judge, then keeps every color as it is, in entries 1 to 254: entry
255 of the palette written on the disc, transparent by definition of the format, stays undefined.
"""

from __future__ import annotations

import struct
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


def palette_entries(stream: bytes) -> list[int]:
    """The entries that the palette of an IG stream (``.sup`` layout) defines, in its order."""
    found: list[int] = []
    offset = 0
    while offset < len(stream):
        assert stream[offset : offset + 2] == b"PG"
        kind, size = struct.unpack_from(">BH", stream, offset + 10)
        payload = stream[offset + 13 : offset + 13 + size]
        if kind == 0x14:  # palette: its number, its version, then 5 bytes per entry
            found += list(payload[2::5])
        offset += 13 + size
    return found


class TestSharePalette:
    def test_two_entries_of_the_palette_are_not_for_colors(self) -> None:
        """Entry 0 is the transparent one that ``bdmvkit`` writes first, entry 255 the one that
        the format keeps transparent: a 255th color would take it."""
        assert MAX_COLORS == 256 - 2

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

    @staticmethod
    def stream(igs: ModuleType, picture: bytes, width: int, height: int) -> bytes:
        """The IG stream of a menu of one button, which shows ``picture`` when selected."""
        assert len(picture) == 4 * width * height
        button = igs.Button("play", 100, 200, width, height, selected=picture)
        stream: bytes = igs.ig_stream([button], frame_rate=1)
        return stream

    def test_the_palette_on_the_disc_never_defines_the_transparent_entry(
        self, igs: ModuleType
    ) -> None:
        """What discs made by BDStyler 0.4.0 to 0.10.0 got wrong: 255 colors, the last one in
        entry 255. A set-top player then drew no button (docs/QUALIFICATION.md §5)."""
        picture = RED * 3000 + shades(1000)
        (shared,) = share_palette([picture])
        entries = palette_entries(self.stream(igs, shared, 80, 50))
        assert entries == list(range(MAX_COLORS + 1))  # transparent, then one entry per color
        assert max(entries) == 254

    def test_bdmvkit_alone_gives_its_255th_color_the_transparent_entry(
        self, igs: ModuleType
    ) -> None:
        """The version of ``bdmvkit`` that BDStyler pins numbers up to 255 colors from 1: this is
        why BDStyler gives it 254 at most. A version that leaves entry 255 alone would make this
        test fail — and the 255th color could then come back."""
        picture = RED * 3746 + shades(254)  # 255 colors: what BDStyler 0.4.0 to 0.10.0 gave it
        assert color_count([picture]) == 255
        entries = palette_entries(self.stream(igs, picture, 80, 50))
        assert entries == list(range(256))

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
