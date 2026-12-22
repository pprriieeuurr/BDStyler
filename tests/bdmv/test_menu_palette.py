"""Palette shared by the buttons of a menu: at most 254 colors, flat areas kept exactly — and
``bdmvkit.igs.quantize``, the judge, then keeps every color as it is, in entries 1 to 254: entry
255 of the palette written on the disc, transparent by definition of the format, stays undefined.
"""

from __future__ import annotations

import math
import random
import struct
import sys
from collections import Counter
from collections.abc import Sequence
from types import ModuleType

import pytest

from bdstyler.bdmv import menu_palette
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


def photo(width: int, height: int, alpha: int = 255) -> bytes:
    """What a photograph is for a palette: slow changes of color, a grain, few pixels alike."""
    grain = random.Random(3)
    return b"".join(
        bytes(
            [
                40 + 150 * x // width + grain.randrange(12),
                30 + 160 * y // height + grain.randrange(12),
                60 + 60 * (x + y) // (width + height) + grain.randrange(12),
                alpha,
            ]
        )
        for y in range(height)
        for x in range(width)
    )


def every_color_looked_at(colors: Sequence[int], weights: Sequence[float], limit: int) -> list[int]:
    """What the choice of the palette means, written without a thought for its speed: releases
    0.4.0 to 2.0.0 did it so."""
    points = []
    for color in colors:
        red, green, blue, alpha = color.to_bytes(4, sys.byteorder)
        points.append((red * alpha / 255, green * alpha / 255, blue * alpha / 255, float(alpha)))
    best, nearest = [math.inf] * len(colors), [0] * len(colors)
    for _ in range(limit):
        scores = [weight * distance for weight, distance in zip(weights, best, strict=True)]
        chosen = scores.index(max(scores))
        if best[chosen] == 0:
            break
        cr, cg, cb, ca = points[chosen]
        for index, (r, g, b, a) in enumerate(points):
            dr, dg, db, da = r - cr, g - cg, b - cb, a - ca
            distance = dr * dr + dg * dg + db * db + da * da  # not sum(), which rounds otherwise
            if distance < best[index]:
                best[index], nearest[index] = distance, chosen
    return nearest


def counted(monkeypatch: pytest.MonkeyPatch, pictures: list[bytes]) -> tuple[list[bytes], int]:
    """The shared pictures, and how many colors the palette was chosen among."""
    seen: list[int] = []

    def told(counts: Counter[int]) -> list[int]:
        found = first(counts)
        seen.append(len(found))
        return found

    first = menu_palette._most_frequent_first
    monkeypatch.setattr(menu_palette, "_most_frequent_first", told)
    return share_palette(pictures), seen[-1]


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

    @pytest.mark.parametrize(
        "picture",
        [
            shades(2000),
            shades(900) + shades(900, alpha=90) + RED * 400 + WHITE * 300 + FAINT * 50,
            random.Random(1).randbytes(4 * 1500),
            b"".join(bytes([20, 60, 200, alpha]) * (alpha % 7 + 1) for alpha in range(1, 256))
            + shades(300),
            photo(60, 40),
        ],
        ids=["shades", "opacities", "noise", "one color fading", "photograph"],
    )
    @pytest.mark.parametrize("limit", [1, 2, 17, MAX_COLORS])
    def test_the_colors_left_aside_change_nothing(self, picture: bytes, limit: int) -> None:
        """A color is only compared with the entries that may serve it better: the palette is the
        one that comparing it with all of them gives, to the last pixel."""
        counts = menu_palette._visible([picture])
        colors = menu_palette._most_frequent_first(counts)
        weights = [counts[color] ** 0.5 for color in colors]
        found = menu_palette._nearest_entries(colors, weights, limit)
        assert found == every_color_looked_at(colors, weights, limit)

    def test_a_photograph_is_not_looked_at_color_by_color(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """With the hundred thousand colors of a photograph, the window did not answer for a
        quarter of a minute."""
        photograph = photo(300, 200)
        assert color_count([photograph]) > 40_000 > menu_palette._MANY
        text = RED * 5000 + WHITE * 2000
        ((*shared,), looked_at) = counted(monkeypatch, [photograph + text])
        assert looked_at <= menu_palette._MANY
        assert color_count(shared) == MAX_COLORS
        assert visible(shared[0]) <= visible(photograph + text)
        assert shared[0].endswith(text)  # what is flat stays exact
        off = [
            max(abs(a - b) for a, b in zip(was, now, strict=True))
            for was, now in zip(pixels(photograph), pixels(shared[0]), strict=False)
        ]
        assert sum(off) / len(off) < 8 and max(off) < 48

    def test_two_flat_areas_of_nearly_one_color_stay_apart(self) -> None:
        """The color of a bar and that of its border are often a few levels away: next to a
        photograph too, neither takes the place of the other."""
        bar, border = bytes([16, 24, 32, 255]), bytes([19, 27, 35, 255])
        (shared,) = share_palette([photo(300, 200) + bar * 9000 + border * 3000])
        assert shared.endswith(bar * 9000 + border * 3000)

    def test_the_opacity_of_a_photograph_stays_as_it_is(self) -> None:
        """Only the low bits of red, green and blue are left out when colors are counted
        together: those of a group have one opacity."""
        counts = menu_palette._visible([photo(150, 150), photo(150, 150, alpha=252)])
        colors = menu_palette._most_frequent_first(counts)
        stands = menu_palette._counted_together(colors)
        assert set(stands) == set(colors) and len(set(stands.values())) <= menu_palette._MANY
        assert len(set(stands.values())) < len(colors)
        for color, counted_as in stands.items():
            assert color.to_bytes(4, sys.byteorder)[3] == counted_as.to_bytes(4, sys.byteorder)[3]

    def test_with_a_photograph_too_the_order_of_the_pictures_does_not_count(self) -> None:
        first, second = photo(300, 200), RED * 100 + shades(700, alpha=128)
        assert share_palette([first, second]) == share_palette([second, first])[::-1]

    def test_a_picture_that_changes_everywhere_still_ends(self) -> None:
        """As many bits are left out as needed: every opacity, and colors far apart."""
        noise = random.Random(7).randbytes(4 * 60_000)
        (shared,) = share_palette([noise])
        assert color_count([noise]) > 50_000 and color_count([shared]) == MAX_COLORS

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
