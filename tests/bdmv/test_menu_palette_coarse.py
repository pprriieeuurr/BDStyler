"""The palette of a menu of photographs: above ``COARSE_ABOVE`` colors they are gathered into
buckets before the choice, so that the work stays bounded; at or below it nothing changes.

The tests say what the work is (the number of points that the choice runs on), never how long it
takes, and use small pictures: ``COARSE_ABOVE`` is lowered so that they cross it.
"""

from __future__ import annotations

import sys
from collections import Counter
from collections.abc import Callable, Iterator, Sequence

import pytest

from bdstyler.bdmv import menu_palette
from bdstyler.bdmv.menu_palette import COARSE_ABOVE, MAX_COLORS, color_count, share_palette

from .test_menu_palette import FAINT, RED, WHITE, pixels, shades, visible

Pixel = tuple[int, int, int, int]
Points = Sequence[tuple[float, float, float, float]]


def numbers(seed: int) -> Iterator[int]:
    """Numbers that every platform and every version of Python gives alike."""
    state = seed
    while True:
        state = (state * 1103515245 + 12345) & 0x7FFFFFFF
        yield state >> 8


def clamp(value: int) -> int:
    return max(0, min(255, value))


def photograph(width: int, height: int, seed: int = 1, grain: int = 4) -> bytes:
    """A picture whose colors lie along a smooth surface, with a grain: thousands of colors."""
    rnd = numbers(seed)
    out = bytearray()
    for y in range(height):
        for x in range(width):
            red = clamp(30 + 180 * x // (width - 1) + next(rnd) % (2 * grain + 1) - grain)
            green = clamp(40 + 150 * y // (height - 1) + next(rnd) % (2 * grain + 1) - grain)
            blue = clamp(100 + (red + green) // 4 + next(rnd) % (2 * grain + 1) - grain)
            out += bytes([red, green, blue, 255])
    return bytes(out)


def noisy(count: int, seed: int = 1) -> bytes:
    """``count`` pixels of colors drawn at random: nearly as many distinct colors."""
    rnd = numbers(seed)
    return b"".join(
        bytes([next(rnd) % 256, next(rnd) % 256, next(rnd) % 256, 255]) for _ in range(count)
    )


def a_menu_of_photographs() -> list[bytes]:
    """100×50 pictures with a flat red area, a flat white one and a photograph; 2,000+ colors."""
    return [RED * 2000 + WHITE * 800 + photograph(60, 40, seed) for seed in (1, 2)]


def mean_error(before: Sequence[bytes], after: Sequence[bytes]) -> float:
    """Mean difference per channel (alpha included) between pictures and their redrawing."""
    total = count = 0
    for old, new in zip(before, after, strict=True):
        total += sum(abs(a - b) for a, b in zip(old, new, strict=True))
        count += len(old)
    return total / count


def mapping(before: Sequence[bytes], after: Sequence[bytes]) -> dict[bytes, bytes]:
    """The color that each color of the pictures became (one only, or the test fails)."""
    found: dict[bytes, bytes] = {}
    for old, new in zip(before, after, strict=True):
        for source, result in zip(pixels(old), pixels(new), strict=True):
            assert found.setdefault(source, result) == result
    return found


@pytest.fixture
def farthest(monkeypatch: pytest.MonkeyPatch) -> list[int]:
    """The number of points that each choice among colors runs on."""
    calls: list[int] = []
    real = menu_palette._farthest

    def spy(points: Points, weights: Sequence[float], limit: int) -> list[int]:
        calls.append(len(points))
        return real(points, weights, limit)

    monkeypatch.setattr(menu_palette, "_farthest", spy)
    return calls


@pytest.fixture
def buckets(monkeypatch: pytest.MonkeyPatch) -> list[int]:
    """The mask of each gathering of the colors into buckets."""
    calls: list[int] = []
    real = menu_palette._buckets

    def spy(counts: Counter[int], mask: int) -> tuple[dict[int, int], dict[int, int]]:
        calls.append(mask)
        return real(counts, mask)

    monkeypatch.setattr(menu_palette, "_buckets", spy)
    return calls


@pytest.fixture
def lowered(monkeypatch: pytest.MonkeyPatch) -> Callable[[int], None]:
    """Lowers ``COARSE_ABOVE``: a small picture then has more colors than it."""

    def lower(value: int) -> None:
        monkeypatch.setattr(menu_palette, "COARSE_ABOVE", value)

    return lower


def frozen_share_palette(pictures: Sequence[bytes], limit: int = MAX_COLORS) -> list[bytes]:
    """The choice of the palette as it was written before the buckets existed, kept as it was so
    that a change of the module cannot change what it is compared to."""
    counts: Counter[int] = Counter()
    for picture in pictures:
        counts.update(memoryview(picture).cast("I"))
    for pixel in [pixel for pixel in counts if not bytes(pixel.to_bytes(4, sys.byteorder))[3]]:
        del counts[pixel]
    if len(counts) <= limit:
        return [bytes(picture) for picture in pictures]

    def channels(pixel: int) -> tuple[int, int, int, int]:
        r, g, b, a = pixel.to_bytes(4, sys.byteorder)
        return r, g, b, a

    colors = sorted(counts, key=lambda pixel: (-counts[pixel], channels(pixel)))
    weights = [counts[pixel] ** 0.5 for pixel in colors]
    points = [
        (r * a / 255, g * a / 255, b * a / 255, float(a)) for r, g, b, a in map(channels, colors)
    ]
    best = [float("inf")] * len(colors)
    nearest = [0] * len(colors)
    for _ in range(limit):
        scores = [weight * distance for weight, distance in zip(weights, best, strict=True)]
        chosen = scores.index(max(scores))
        if best[chosen] == 0:
            break
        cr, cg, cb, ca = points[chosen]
        for index, (r, g, b, a) in enumerate(points):
            dr, dg, db, da = r - cr, g - cg, b - cb, a - ca
            distance = dr * dr + dg * dg + db * db + da * da
            if distance < best[index]:
                best[index] = distance
                nearest[index] = chosen
    mapped = {pixel: colors[nearest[index]] for index, pixel in enumerate(colors)}
    return [
        b"".join(
            mapped.get(pixel, pixel).to_bytes(4, sys.byteorder)
            for pixel in memoryview(picture).cast("I")
        )
        for picture in pictures
    ]


class TestTheThreshold:
    def test_it_is_far_above_the_menus_of_the_templates(self) -> None:
        """They have 500 to 1,349 colors (measured on the templates): none is touched."""
        assert COARSE_ABOVE == 16_384
        assert COARSE_ABOVE >= 10 * 1_349

    def test_the_limit_of_the_palette_is_the_same(self) -> None:
        assert MAX_COLORS == 254  # a 255th color blanked every button of a set-top player


class TestAtOrBelowTheThreshold:
    def test_the_choice_runs_on_every_color_and_no_bucket_is_made(
        self, farthest: list[int], buckets: list[int]
    ) -> None:
        pictures = a_menu_of_photographs()
        share_palette(pictures)
        assert buckets == []
        assert farthest == [color_count(pictures)]

    def test_the_result_is_that_of_the_choice_among_all_the_colors(self) -> None:
        pictures = [photograph(60, 40, seed) + shades(300) for seed in (1, 2, 3)]
        assert color_count(pictures) > MAX_COLORS
        assert share_palette(pictures) == frozen_share_palette(pictures)
        assert share_palette(pictures, limit=40) == frozen_share_palette(pictures, limit=40)

    def test_a_menu_at_the_threshold_takes_the_exact_way_and_one_color_more_does_not(
        self, lowered: Callable[[int], None], farthest: list[int], buckets: list[int]
    ) -> None:
        pictures = a_menu_of_photographs()
        colors = color_count(pictures)
        lowered(colors)
        assert share_palette(pictures) == frozen_share_palette(pictures)
        assert buckets == [] and farthest == [colors]
        lowered(colors - 1)
        share_palette(pictures)
        assert buckets and farthest[-1] < colors

    def test_pictures_that_fit_are_not_gathered_whatever_the_threshold(
        self, lowered: Callable[[int], None], buckets: list[int]
    ) -> None:
        lowered(1)
        pictures = [RED * 40 + shades(100)]
        assert share_palette(pictures) == pictures
        assert buckets == []


class TestAboveTheThreshold:
    @pytest.fixture(autouse=True)
    def crossed(self, lowered: Callable[[int], None]) -> None:
        lowered(1_000)

    def test_the_choice_runs_on_the_buckets_not_on_the_colors(
        self, farthest: list[int], buckets: list[int]
    ) -> None:
        pictures = a_menu_of_photographs()
        assert color_count(pictures) > 2_000
        share_palette(pictures)
        (points,) = farthest
        assert MAX_COLORS < points <= 1_000
        assert buckets == [0xF8F8F8F8]  # 5 bits of every channel, alpha too: no more was needed

    def test_at_most_254_colors_come_out(self) -> None:
        pictures = a_menu_of_photographs()
        assert color_count(share_palette(pictures)) <= MAX_COLORS
        assert color_count(share_palette(pictures, limit=20)) <= 20
        assert color_count(share_palette(pictures, limit=1)) == 1

    def test_the_palette_is_shared_by_all_the_pictures(self) -> None:
        pictures = a_menu_of_photographs()
        assert max(color_count([picture]) for picture in pictures) > MAX_COLORS
        assert color_count(share_palette(pictures)) <= MAX_COLORS

    def test_every_color_comes_from_the_pictures(self) -> None:
        pictures = a_menu_of_photographs()
        shared = share_palette(pictures)
        assert set().union(*map(visible, shared)) <= set().union(*map(visible, pictures))

    def test_the_flat_areas_keep_their_exact_color(self) -> None:
        pictures = a_menu_of_photographs()
        shared = share_palette(pictures)
        assert [picture[: 2800 * 4] for picture in shared] == [
            picture[: 2800 * 4] for picture in pictures
        ]

    def test_a_rare_color_far_from_everything_keeps_its_own_entry(self) -> None:
        lone = bytes([0, 255, 0, 255])
        (shared,) = share_palette([RED * 3000 + photograph(60, 40) + lone])
        assert shared[-4:] == lone

    def test_transparent_pixels_stay_transparent_and_translucent_ones_visible(self) -> None:
        clear = b"".join(bytes([k, 255 - k, 7, 0]) for k in range(256))  # alpha 0, any color
        faint = bytes([200, 100, 50, 3]) * 40  # alpha 3: in the bucket of alpha 0 (5 bits kept)
        veil = bytes([200, 100, 50, 0]) * 40  # transparent, in the same bucket as the faint ones
        picture = clear + faint + veil + FAINT * 500 + photograph(60, 40)
        (shared,) = share_palette([picture])
        assert shared[: len(clear)] == clear
        out = pixels(shared)
        offset = len(clear) // 4
        assert set(out[offset : offset + 40]) == {bytes([200, 100, 50, 3])}
        assert set(out[offset + 40 : offset + 80]) == {bytes([200, 100, 50, 0])}
        assert set(out[offset + 80 : offset + 580]) == {FAINT}
        assert all(
            pixel[3] for pixel, source in zip(out, pixels(picture), strict=True) if source[3]
        )

    def test_the_result_is_always_the_same(self) -> None:
        pictures = a_menu_of_photographs()
        assert share_palette(pictures) == share_palette(pictures) == share_palette(list(pictures))

    def test_the_order_of_the_pixels_does_not_change_what_a_color_becomes(self) -> None:
        """The first color of a bucket seen is not its representative: the most frequent one is,
        and among equal counts the lowest."""
        picture = a_menu_of_photographs()[0] + noisy(1_500, seed=5)  # colors of count one: ties
        shuffled = b"".join(reversed(pixels(picture)))
        rotated = picture[4 * 1234 :] + picture[: 4 * 1234]
        reference = mapping([picture], share_palette([picture]))
        assert mapping([shuffled], share_palette([shuffled])) == reference
        assert mapping([rotated], share_palette([rotated])) == reference

    def test_the_order_of_the_pictures_does_not_change_the_result(self) -> None:
        first, second = a_menu_of_photographs()
        assert share_palette([first, second]) == share_palette([second, first])[::-1]

    def test_what_a_bucket_shows_is_its_most_frequent_color_then_its_lowest(
        self, lowered: Callable[[int], None], buckets: list[int]
    ) -> None:
        """Two buckets of 5 colors, which the limit of 4 colors forces to gather: the colors of
        one bucket take that of the bucket, which is not the first met."""
        lowered(4)
        low, mid, high = (80, 40, 16, 255), (81, 40, 16, 255), (82, 40, 16, 255)
        other, most = (200, 100, 50, 255), (201, 100, 50, 255)

        def made(*runs: tuple[Pixel, int]) -> bytes:
            return b"".join(bytes(color) * count for color, count in runs)

        for first in (((low, 5), (mid, 9), (high, 9)), ((high, 9), (mid, 9), (low, 5))):
            picture = made(*first, (other, 2), (most, 7))
            (shared,) = share_palette([picture], limit=4)
            assert buckets[-1] == 0xF8F8F8F8
            assert set(pixels(shared)) == {bytes(mid), bytes(most)}  # 9 and 9: the lowest wins
        picture = made((low, 2), (mid, 3), (high, 4), (other, 7), (most, 2))
        (shared,) = share_palette([picture], limit=4)
        assert set(pixels(shared)) == {bytes(high), bytes(other)}

    def test_a_bucket_weighs_the_square_root_of_its_pixels(
        self, lowered: Callable[[int], None]
    ) -> None:
        """As the colors do on the exact way: of two colors that the first entry serves badly, a
        rare one far away wins an entry over a frequent one nearby (the count itself served the
        edges worse). 10,000 pixels, 100 pixels 10 levels off, one pixel 50 levels off."""
        lowered(3)

        def made(red: int, count: int) -> bytes:
            return bytes([red, 100, 100, 255]) * count

        picture = made(100, 9000) + made(101, 1000) + made(110, 60) + made(111, 40) + made(150, 1)
        (shared,) = share_palette([picture], limit=2)
        assert set(pixels(shared)) == {made(100, 1), made(150, 1)}
        assert shared[: 9000 * 4] == picture[: 9000 * 4]


class TestTheBucketsGetCoarserWhenTheyMustBe:
    def test_one_more_bit_is_dropped_until_at_most_COARSE_ABOVE_buckets_are_left(
        self, lowered: Callable[[int], None], farthest: list[int], buckets: list[int]
    ) -> None:
        picture = noisy(4_000)
        lowered(300)
        shared = share_palette([picture])
        masks = [(0xFF >> dropped << dropped) * 0x01010101 for dropped in range(3, 8)]
        sizes = [len({pixel & mask for pixel in memoryview(picture).cast("I")}) for mask in masks]
        wanted = next(size for size in sizes if size <= 300)
        assert sizes[0] > 300  # the first gathering is not enough, and the first that is wins
        assert buckets == masks[: sizes.index(wanted) + 1]
        assert farthest == [wanted]
        assert color_count(shared) <= min(wanted, MAX_COLORS)

    def test_the_work_is_bounded_whatever_the_picture(
        self, lowered: Callable[[int], None], farthest: list[int]
    ) -> None:
        lowered(50)
        for count in (500, 2_000, 6_000):
            farthest.clear()
            share_palette([noisy(count, seed=count)])
            assert farthest and farthest[0] <= 50, count

    def test_every_color_can_end_in_one_bucket_and_the_picture_is_still_drawn(
        self, lowered: Callable[[int], None], farthest: list[int]
    ) -> None:
        lowered(1)
        picture = noisy(500)
        (shared,) = share_palette([picture], limit=100)
        assert farthest == [1] and color_count([shared]) == 1
        assert visible(shared) <= visible(picture)


class TestTheQualityStaysTheSame:
    def test_the_mean_error_is_that_of_the_choice_among_all_the_colors(
        self, lowered: Callable[[int], None], farthest: list[int]
    ) -> None:
        """Measured on photographs of 360×90: 3.97 with all the colors, 3.99 with the buckets."""
        pictures = [photograph(100, 50, seed) for seed in (1, 2, 3)]
        exact = mean_error(pictures, share_palette(pictures))
        assert farthest == [color_count(pictures)]
        lowered(color_count(pictures) // 3)
        farthest.clear()
        coarse = mean_error(pictures, share_palette(pictures))
        assert farthest[0] < color_count(pictures) // 3 + 1
        assert coarse <= exact + 0.5, (coarse, exact)
        assert exact < 8  # the pictures are redrawn with 254 colors: the error is that of a palette

    def test_a_picture_that_is_not_a_photograph_is_not_worse_off(
        self, lowered: Callable[[int], None]
    ) -> None:
        pictures = [RED * 3000 + shades(1_500), WHITE * 400 + shades(900, alpha=128)]
        exact = mean_error(pictures, share_palette(pictures))
        lowered(500)
        coarse = mean_error(pictures, share_palette(pictures))
        assert coarse <= exact + 0.5, (coarse, exact)
