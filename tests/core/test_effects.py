"""What the effects of a menu element need (``core/effects.py``), without Qt: masks made wider,
blurred and painted, pictures made more transparent, and the bands of a gradient. The quick
arithmetic of the module is held to plain loops that take the pixels one by one.

Then what an element makes of them: how far it draws beyond its box, the box of all that it
draws, and the layers under it, from a silhouette that stands for a renderer."""

from __future__ import annotations

import math
import random
import subprocess
import sys
from collections.abc import Callable
from fractions import Fraction
from itertools import pairwise
from typing import Any

import pytest

from bdstyler.core import effects
from bdstyler.core.effects import Gradient, Layer, blurred, faded, gradient, spread, tinted
from bdstyler.models import (
    BLACK,
    SHADOW,
    Button,
    FontStyle,
    ImageElement,
    MenuElement,
    Rect,
    ShapeElement,
    ShapeKind,
    TextAlign,
    TextElement,
    shapes,
)

#: Width and height of the small masks: a pixel, a line, a column, and two that are neither.
SIZES = [(1, 1), (1, 9), (9, 1), (7, 5), (31, 17)]


def some_mask(width: int, height: int, seed: int = 19) -> bytes:
    """A mask as a silhouette gives: empty, full, and now and then any level between."""
    rng = random.Random(seed)
    return bytes(rng.choice((0, 0, 255, 255, rng.randrange(256))) for _ in range(width * height))


def at_most(mask: bytes, other: bytes) -> bool:
    """Whether no pixel of ``mask`` is above the same one of ``other``."""
    return all(a <= b for a, b in zip(mask, other, strict=True))


def mirrored(mask: bytes, width: int) -> bytes:
    """The mask seen in a mirror: each row from right to left."""
    return b"".join(mask[at : at + width][::-1] for at in range(0, len(mask), width))


def transposed(mask: bytes, width: int) -> bytes:
    """The mask with its rows as columns."""
    return b"".join(mask[x::width] for x in range(width))


def drawn(mask: bytes, width: int) -> list[str]:
    """The mask as text, a line a row: ``#`` full, ``.`` empty."""
    rows = [mask[at : at + width] for at in range(0, len(mask), width)]
    return ["".join({0: ".", 255: "#"}[level] for level in row) for row in rows]


# --------------------------------------------------------------------------- #
# spread
# --------------------------------------------------------------------------- #
def spread_by_pixel(mask: bytes, width: int, height: int, radius: int) -> bytes:
    """What ``spread`` must give: the greatest value within the disk, a pixel at a time."""
    result = bytearray(width * height)
    for y in range(height):
        for x in range(width):
            result[y * width + x] = max(
                mask[yy * width + xx]
                for yy in range(max(0, y - radius), min(height, y + radius + 1))
                for xx in range(max(0, x - radius), min(width, x + radius + 1))
                if (xx - x) ** 2 + (yy - y) ** 2 <= radius * radius + radius
            )
    return bytes(result)


class TestSpread:
    @pytest.mark.parametrize(("width", "height"), SIZES)
    def test_each_pixel_takes_the_greatest_value_within_the_disk(
        self, width: int, height: int
    ) -> None:
        mask = some_mask(width, height)
        for radius in (*range(10), 23, 100):  # the last one: the widest outline there is
            expected = spread_by_pixel(mask, width, height, radius)
            assert spread(mask, width, height, radius) == expected, radius

    def test_a_long_row_and_a_radius_that_is_no_power_of_two(self) -> None:
        mask = some_mask(200, 12, seed=4)
        for radius in (5, 7):
            assert spread(mask, 200, 12, radius) == spread_by_pixel(mask, 200, 12, radius), radius

    @pytest.mark.parametrize(
        ("radius", "disk"),
        [
            (1, ["###", "###", "###"]),  # dx² + dy² <= 2: the corners are in
            (2, [".###.", "#####", "#####", "#####", ".###."]),
            (
                3,
                [
                    "..###..",
                    ".#####.",
                    "#######",
                    "#######",
                    "#######",
                    ".#####.",
                    "..###..",
                ],
            ),
        ],
    )
    def test_a_single_pixel_becomes_the_disk(self, radius: int, disk: list[str]) -> None:
        side = 2 * radius + 3  # an empty pixel all around the disk
        mask = bytearray(side * side)
        mask[side * side // 2] = 255
        frame = "." * side
        assert drawn(spread(bytes(mask), side, side, radius), side) == [
            frame,
            *(f".{row}." for row in disk),
            frame,
        ]

    def test_a_row_does_not_spread_into_the_next_one_by_its_end(self) -> None:
        mask = bytes([0, 0, 0, 0, 255]) + bytes(10)  # the last pixel of the first of three rows
        assert drawn(spread(mask, 5, 3, 1), 5) == ["...##", "...##", "....."]
        mask = bytes(10) + bytes([255, 0, 0, 0, 0])  # the first pixel of the last one
        assert drawn(spread(mask, 5, 3, 1), 5) == [".....", "##...", "##..."]

    def test_what_is_outside_the_mask_is_empty_and_the_size_is_kept(self) -> None:
        full = b"\xff" * 12
        assert spread(full, 4, 3, 2) == full
        assert spread(bytes(12), 4, 3, 2) == bytes(12)

    def test_a_radius_of_zero_gives_the_mask_back(self) -> None:
        mask = some_mask(7, 5)
        assert spread(mask, 7, 5, 0) is mask

    @pytest.mark.parametrize(("width", "height"), [(0, 0), (0, 4), (4, 0)])
    def test_a_mask_without_pixels(self, width: int, height: int) -> None:
        assert spread(b"", width, height, 3) == b""

    def test_a_radius_beyond_the_mask_fills_it_with_its_greatest_value(self) -> None:
        mask = bytes([0, 3, 0, 0, 200, 7])
        flat = bytes([200]) * 6
        for radius in (3, 50, 100):
            assert spread(mask, 3, 2, radius) == flat, radius
        assert spread(flat, 3, 2, 100) == flat  # and then nothing changes any more

    @pytest.mark.parametrize(("width", "height"), SIZES)
    def test_it_only_ever_adds(self, width: int, height: int) -> None:
        mask = some_mask(width, height, seed=7)
        before = mask
        for radius in range(1, 8):
            wider = spread(mask, width, height, radius)
            assert at_most(before, wider), radius  # a larger radius covers the smaller one
            assert max(wider) == max(mask)
            before = wider

    def test_a_fuller_mask_gives_a_fuller_one(self) -> None:
        mask = some_mask(31, 17, seed=1)
        fuller = bytes(max(a, b) for a, b in zip(mask, some_mask(31, 17, seed=2), strict=True))
        for radius in (1, 4, 9):
            assert at_most(spread(mask, 31, 17, radius), spread(fuller, 31, 17, radius))

    def test_the_disk_is_the_same_in_every_direction(self) -> None:
        mask = some_mask(31, 17, seed=3)
        for radius in (1, 2, 5, 9):
            wider = spread(mask, 31, 17, radius)
            assert spread(mirrored(mask, 31), 31, 17, radius) == mirrored(wider, 31)
            assert spread(mask[::-1], 31, 17, radius) == wider[::-1]
            assert spread(transposed(mask, 31), 17, 31, radius) == transposed(wider, 31)


# --------------------------------------------------------------------------- #
# blurred
# --------------------------------------------------------------------------- #
def box_mean(mask: bytes, width: int, height: int, radius: int) -> bytes:
    """The mean of the (2 * radius + 1) ** 2 pixels around each, a pixel at a time."""
    count = (2 * radius + 1) ** 2
    result = bytearray(width * height)
    for y in range(height):
        for x in range(width):
            total = sum(
                mask[yy * width + xx]
                for yy in range(max(0, y - radius), min(height, y + radius + 1))
                for xx in range(max(0, x - radius), min(width, x + radius + 1))
            )
            result[y * width + x] = nearest(total, count)
    return bytes(result)


def box_mean_by_sums(mask: bytes, width: int, height: int, radius: int) -> bytes:
    """``box_mean`` again, from the sum of all the pixels above and at the left of each: as
    plain, and quick enough for a large box on a large mask."""
    count = (2 * radius + 1) ** 2
    sums = [[0] * (width + 1) for _ in range(height + 1)]
    for y in range(height):
        row = 0
        for x in range(width):
            row += mask[y * width + x]
            sums[y + 1][x + 1] = sums[y][x + 1] + row
    result = bytearray(width * height)
    for y in range(height):
        above, below = sums[max(0, y - radius)], sums[min(height, y + radius + 1)]
        for x in range(width):
            left, right = max(0, x - radius), min(width, x + radius + 1)
            total = below[right] - below[left] - above[right] + above[left]
            result[y * width + x] = nearest(total, count)
    return bytes(result)


def nearest(total: int, count: int) -> int:
    """``total / count`` rounded to the nearest whole number; ``count`` is odd, so there is
    always one."""
    assert (2 * total + count) % (2 * count)  # else it would be halfway between two
    level = (2 * total + count) // (2 * count)
    assert level == round(total / count)
    return level


def radii_of(blur: int) -> list[int]:
    """The radii of the three box means of a blur: equal, or the first ones one larger."""
    each, more = divmod(blur, 3)
    return [each + 1] * more + [each] * (3 - more)


def blurred_by_pixel(
    mask: bytes,
    width: int,
    height: int,
    blur: int,
    mean: Callable[[bytes, int, int, int], bytes] = box_mean,
) -> bytes:
    """What ``blurred`` must give."""
    for radius in radii_of(blur):
        mask = mean(mask, width, height, radius)
    return mask


class TestBlurred:
    def test_the_radii_of_the_reference(self) -> None:
        assert radii_of(7) == [3, 2, 2]
        assert radii_of(1) == [1, 0, 0]
        assert radii_of(2) == [1, 1, 0]
        assert radii_of(6) == [2, 2, 2]
        assert all(sum(radii_of(blur)) == blur for blur in range(101))

    @pytest.mark.parametrize(("width", "height"), SIZES)
    def test_three_box_means_one_after_the_other(self, width: int, height: int) -> None:
        mask = some_mask(width, height)
        for blur in (*range(10), 27, 100):  # the last one: the largest blur there is
            expected = blurred_by_pixel(mask, width, height, blur)
            assert blurred(mask, width, height, blur) == expected, blur

    def test_the_larger_boxes_come_first(self) -> None:
        mask = bytearray(15 * 15)
        mask[15 * 15 // 2] = 255
        first = box_mean(bytes(mask), 15, 15, 1)
        assert blurred(bytes(mask), 15, 15, 1) == first  # 1: one mean of radius 1
        assert blurred(bytes(mask), 15, 15, 2) == box_mean(first, 15, 15, 1)  # 2: two of them
        # 7 is 3, then 2, then 2; a single pixel tells it from 2, 2, then 3
        steps = bytes(mask)
        for radius in (3, 2, 2):
            steps = box_mean(steps, 15, 15, radius)
        other = bytes(mask)
        for radius in (2, 2, 3):
            other = box_mean(other, 15, 15, radius)
        assert blurred(bytes(mask), 15, 15, 7) == steps != other

    def test_the_two_references_agree(self) -> None:
        mask = some_mask(31, 17, seed=5)
        for radius in (1, 2, 8, 16, 40):
            assert box_mean_by_sums(mask, 31, 17, radius) == box_mean(mask, 31, 17, radius)

    @pytest.mark.parametrize("blur", [3, 21, 24, 50, 93, 96, 100])
    def test_large_boxes_on_a_mask_larger_than_they_are(self, blur: int) -> None:
        # nearly full everywhere: the sums are as large as they get
        rng = random.Random(blur)
        width, height = 90, 80
        mask = bytes(rng.choice((255, 255, 254, 250, rng.randrange(256))) for _ in range(7200))
        expected = blurred_by_pixel(mask, width, height, blur, box_mean_by_sums)
        assert blurred(mask, width, height, blur) == expected

    def test_a_mean_is_rounded_to_the_nearest_level(self) -> None:
        # a pixel alone in its box of nine: its level divided by 9
        for level in range(256):
            assert blurred(bytes([level]), 1, 1, 1) == bytes([(2 * level + 9) // 18]), level
        assert blurred(bytes([4]), 1, 1, 1) == b"\x00"  # 0.44
        assert blurred(bytes([5]), 1, 1, 1) == b"\x01"  # 0.56
        assert blurred(bytes([13]), 1, 1, 1) == b"\x01"  # 1.44
        assert blurred(bytes([14]), 1, 1, 1) == b"\x02"  # 1.56

    @pytest.mark.parametrize("radius", [*range(1, 41), 64, 100])
    def test_a_box_is_divided_exactly_right_below_and_right_above_a_half(self, radius: int) -> None:
        # The box of the middle pixel is the whole mask: `level` everywhere, and one more on
        # nearly half of the pixels, then on just over half of them.
        side = 2 * radius + 1
        count = side * side
        middle = count // 2
        for level in (0, 1, 127, 254):
            below = bytes([level + 1]) * (count // 2) + bytes([level]) * (count // 2 + 1)
            above = bytes([level + 1]) * (count // 2 + 1) + bytes([level]) * (count // 2)
            assert effects._box_mean(below, side, radius)[middle] == level
            assert effects._box_mean(above, side, radius)[middle] == level + 1
        assert effects._box_mean(b"\xff" * count, side, radius)[middle] == 255

    def test_what_is_outside_the_mask_is_empty_and_the_size_is_kept(self) -> None:
        # of the nine pixels around: 4 in a corner, 6 along an edge, all 9 in the middle
        assert list(blurred(b"\xff" * 9, 3, 3, 1)) == [113, 170, 113, 170, 255, 170, 113, 170, 113]
        assert blurred(bytes(12), 4, 3, 5) == bytes(12)

    def test_a_row_does_not_blur_into_the_next_one_by_its_end(self) -> None:
        mask = bytes([0, 0, 0, 0, 0, 0, 0, 0, 255]) + bytes(18)  # the end of the first row
        assert list(blurred(mask, 9, 3, 1)) == [*[0] * 7, 28, 28, *[0] * 7, 28, 28, *[0] * 9]

    def test_no_blur_gives_the_mask_back(self) -> None:
        mask = some_mask(7, 5)
        assert blurred(mask, 7, 5, 0) is mask

    @pytest.mark.parametrize(("width", "height"), [(0, 0), (0, 4), (4, 0)])
    def test_a_mask_without_pixels(self, width: int, height: int) -> None:
        assert blurred(b"", width, height, 6) == b""

    @pytest.mark.parametrize(("width", "height"), SIZES)
    def test_it_never_goes_above_the_greatest_value(self, width: int, height: int) -> None:
        mask = some_mask(width, height, seed=11)
        for blur in (1, 2, 6, 20):
            assert max(blurred(mask, width, height, blur)) <= max(mask)

    def test_a_fuller_mask_gives_a_fuller_one(self) -> None:
        mask = some_mask(31, 17, seed=1)
        fuller = bytes(max(a, b) for a, b in zip(mask, some_mask(31, 17, seed=2), strict=True))
        for blur in (1, 5, 6, 30):
            assert at_most(blurred(mask, 31, 17, blur), blurred(fuller, 31, 17, blur))

    def test_the_blur_is_the_same_in_every_direction(self) -> None:
        mask = some_mask(31, 17, seed=3)
        for blur in (1, 4, 6, 25):
            soft = blurred(mask, 31, 17, blur)
            assert blurred(mirrored(mask, 31), 31, 17, blur) == mirrored(soft, 31)
            assert blurred(mask[::-1], 31, 17, blur) == soft[::-1]
            assert blurred(transposed(mask, 31), 17, 31, blur) == transposed(soft, 31)

    def test_the_middle_of_a_flat_mask_stays_as_it_is(self) -> None:
        for level in (1, 100, 254, 255):
            soft = blurred(bytes([level]) * (40 * 40), 40, 40, 9)  # 9 pixels from every edge
            assert {soft[y * 40 + x] for y in range(9, 31) for x in range(9, 31)} == {level}


# --------------------------------------------------------------------------- #
# tinted, faded
# --------------------------------------------------------------------------- #
LEVELS = bytes(range(256))


class TestTinted:
    @pytest.mark.parametrize(
        "color",
        ["#FFFFFFFF", "#00000099", "#FF8800", "#12345678", "#FFFFFF00", "#80C0FF01", "#010203FE"],
    )
    def test_every_level_of_the_mask(self, color: str) -> None:
        digits = color[1:].ljust(8, "F")
        red, green, blue, alpha = (int(digits[at : at + 2], 16) for at in (0, 2, 4, 6))
        pixels = tinted(LEVELS, color)
        assert len(pixels) == 4 * 256
        for level in range(256):
            # to the nearest level: with 255 below the line, nothing is ever halfway
            opacity = (2 * level * alpha + 255) // 510
            expected = [(2 * opacity * channel + 255) // 510 for channel in (red, green, blue)]
            assert list(pixels[4 * level : 4 * level + 4]) == [*expected, opacity], level
            assert max(expected) <= opacity  # as a picture multiplied by its opacity must be

    def test_a_full_pixel_is_the_color_and_an_empty_one_is_transparent(self) -> None:
        assert tinted(b"\xff\x00", "#FF8800") == bytes([255, 136, 0, 255, 0, 0, 0, 0])
        # half transparent: 128, and the colors multiplied by it
        assert tinted(b"\xff", "#FF880080") == bytes([128, 68, 0, 128])
        # and half covered on top of that: 64
        assert tinted(b"\x80", "#FF880080") == bytes([64, 34, 0, 64])

    def test_the_pixels_come_in_the_order_of_the_mask(self) -> None:
        assert tinted(bytes([0, 255, 0, 51]), "#000000")[3::4] == bytes([0, 255, 0, 51])
        assert tinted(b"", "#000000") == b""

    def test_what_is_not_a_color_is_refused(self) -> None:
        with pytest.raises(ValueError):
            tinted(b"\xff", "black")


class TestFaded:
    def test_every_level_at_every_opacity(self) -> None:
        for opacity in range(101):
            expected = bytes(round(value * opacity / 100) for value in range(256))
            assert faded(LEVELS, opacity) == expected, opacity
            assert list(expected) == sorted(expected)  # a color stays at most its opacity

    def test_a_half_goes_to_the_even_level(self) -> None:
        assert faded(bytes([1, 3, 5, 7]), 50) == bytes([0, 2, 2, 4])  # 0.5, 1.5, 2.5, 3.5
        assert faded(bytes([10, 30]), 25) == bytes([2, 8])  # 2.5 and 7.5
        assert faded(bytes([2, 99, 255]), 50) == bytes([1, 50, 128])  # 49.5 and 127.5 too

    def test_the_ends(self) -> None:
        pixels = bytes([200, 100, 0, 255, 3, 2, 1, 4])
        assert faded(pixels, 100) is pixels
        assert faded(pixels, 0) == bytes(8)
        assert faded(pixels, 50) == bytes([100, 50, 0, 128, 2, 1, 0, 2])
        assert faded(b"", 50) == b""


# --------------------------------------------------------------------------- #
# The gradient
# --------------------------------------------------------------------------- #
ANGLES = [0, 90, 180, 270, 45, 30, 135, 211, 359]
#: Left, top, width and height.
BOXES = [(0, 0, 60, 25), (-45, -30, 61, 23), (-300, 120, 300, 7), (7, -9, 2, 40)]
#: Opaque, translucent, close to one another (few bands), and to nothing.
PAIRS = [
    ("#FF8800", "#0044FF"),
    ("#FF8800CC", "#0044FF40"),
    ("#101010", "#141414"),
    ("#FFFFFFFF", "#00000000"),
]


def corners_of(left: float, top: float, width: float, height: float) -> list[tuple[float, float]]:
    """The corners of a box, clockwise from the top left one."""
    return [(left, top), (left + width, top), (left + width, top + height), (left, top + height)]


def turned_corners(
    left: float, top: float, width: float, height: float, angle: float
) -> list[tuple[float, float]]:
    """The corners of a box turned about its center, clockwise."""
    cx, cy = left + width / 2, top + height / 2
    cos, sin = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    return [
        (cx + (x - cx) * cos - (y - cy) * sin, cy + (x - cx) * sin + (y - cy) * cos)
        for x, y in corners_of(left, top, width, height)
    ]


def check_pieces(shade: Gradient, y: int, start: int, end: int) -> list[tuple[int, int, int]]:
    """The pieces of a line, after checking that they cover it once, from left to right, each
    pixel in the band of its center."""
    pieces = shade.pieces(y, start, end)
    x = start
    for first, after, band in pieces:
        assert first == x < after, (y, pieces)
        for pixel in range(first, after):
            assert shade.band(pixel + 0.5, y + 0.5) == band, (pixel, y)
        x = after
    assert x == end, (y, pieces)
    bands = [band for _, _, band in pieces]
    assert bands in (sorted(set(bands)), sorted(set(bands), reverse=True)), (y, pieces)
    return pieces


@pytest.fixture
def counted_searches(monkeypatch: pytest.MonkeyPatch) -> list[tuple[int, int]]:
    """Each time the edge of a band was not where it was expected: where it was looked for from,
    and where it was found."""
    searches = []
    first = effects._first

    def counted(reached: Callable[[int, int], bool], level: int, near: int) -> int:
        found = first(reached, level, near)
        searches.append((near, found))
        return found

    monkeypatch.setattr(effects, "_first", counted)
    return searches


class TestGradientColors:
    def test_the_first_and_the_last_band_are_the_two_colors_multiplied_by_their_opacity(
        self,
    ) -> None:
        shade = gradient("#FF8800CC", "#0044FF40", 0, corners_of(0, 0, 500, 10))
        assert shade.colors[0] == (204, 109, 0, 204)  # 136 * 204 / 255 = 108.8
        assert shade.colors[-1] == (0, 17, 64, 64)  # 68 * 64 / 255 = 17.07
        assert gradient("#FF8800", "#0044FF", 90, corners_of(0, 0, 9, 9)).colors[::8] == (
            (255, 136, 0, 255),
            (0, 68, 255, 255),
        )

    @pytest.mark.parametrize(
        ("fill", "end", "length", "count"),
        [
            ("#000000", "#FFFFFF", 1000, 256),  # a band for each level
            ("#000000", "#FFFFFF", 256, 256),
            ("#000000", "#FFFFFF", 255, 255),  # never thinner than a pixel
            ("#000000", "#FFFFFF", 10, 10),
            ("#000000", "#FFFFFF", 1, 1),
            ("#101010", "#141414", 1000, 5),
            ("#FF0000", "#FF0A05", 1000, 11),  # the channel that changes most
            ("#FFFFFF80", "#FFFFFF00", 1000, 129),  # 128 levels once multiplied by the opacity
            ("#FFFFFF02", "#00000002", 1000, 3),
            ("#FFFFFF00", "#12345600", 1000, 1),  # nothing, whatever its color
            ("#336699CC", "#336699CC", 1000, 1),
        ],
    )
    def test_as_many_bands_as_levels_but_none_thinner_than_a_pixel(
        self, fill: str, end: str, length: int, count: int
    ) -> None:
        assert len(gradient(fill, end, 0, corners_of(0, 0, length, 50)).colors) == count
        assert len(gradient(fill, end, 270, corners_of(-7, 3, 50, length)).colors) == count

    def test_a_length_that_is_not_whole_is_rounded_up(self) -> None:
        shade = gradient("#000000", "#FFFFFF", 0, corners_of(0.25, 0, 10.5, 4))
        assert (shade.start, shade.length, len(shade.colors)) == (0.25, 10.5, 11)

    def test_a_whole_length_missed_by_a_hair_is_not_rounded_up(self) -> None:
        """What sines and cosines leave of a whole number: no band thinner than a pixel."""
        hair = 2.0000000000000004
        assert hair > 2
        shade = gradient("#000000", "#FFFFFF", 0, corners_of(0, 0, hair, 5))
        assert (shade.length, len(shade.colors)) == (hair, 2)
        shade = gradient("#000000", "#FFFFFF", 90, corners_of(3, 0, 5, 37.00000000000001))
        assert len(shade.colors) == 37
        shade = gradient("#000000", "#FFFFFF", 0, corners_of(0, 0, 2.00001, 5))  # more than a hair
        assert len(shade.colors) == 3

    def test_the_same_color_twice_is_one_band_of_it(self) -> None:
        shade = gradient("#33669980", "#33669980", 30, corners_of(0, 0, 400, 300))
        assert shade.colors == ((26, 51, 77, 128),)
        assert {shade.band(x, y) for x in (-50, 0, 399.5, 1000) for y in (-9, 150, 600)} == {0}
        assert shade.pieces(5, -20, 700) == [(-20, 700, 0)]

    def test_a_box_without_length_is_one_band_of_the_first_color(self) -> None:
        shade = gradient("#FF0000", "#0000FF", 45, [(5.0, 5.0)] * 4)
        assert (shade.length, shade.colors) == (0.0, ((255, 0, 0, 255),))
        assert shade.band(100, -100) == 0
        assert shade.texture(0, 0, 2, 1) == bytes([255, 0, 0, 255]) * 2

    def test_the_bands_between_go_evenly_from_one_color_to_the_other(self) -> None:
        shade = gradient("#000000", "#040810", 0, corners_of(0, 0, 100, 1))
        assert len(shade.colors) == 17
        assert shade.colors[4] == (1, 2, 4, 255)
        assert shade.colors[8] == (2, 4, 8, 255)
        assert shade.colors[11] == (3, 6, 11, 255)  # 2.75, 5.5 and 11
        fade = gradient("#FFFFFFFF", "#00000000", 0, corners_of(0, 0, 1000, 1))
        assert fade.colors == tuple((level,) * 4 for level in range(255, -1, -1))

    def test_a_color_halfway_goes_to_the_even_level(self) -> None:
        # five bands: the second one is at 1, 0.5 and 0.5, the fourth one at 3, 1.5 and 1.5
        shade = gradient("#000000", "#040202", 0, corners_of(0, 0, 100, 1))
        assert [color[:3] for color in shade.colors] == [
            (0, 0, 0),
            (1, 0, 0),
            (2, 1, 1),
            (3, 2, 2),
            (4, 2, 2),
        ]
        # three bands only, for want of room: the middle one is at 127.5 and at 126.5
        shade = gradient("#000000", "#FFFDFF", 0, corners_of(0, 0, 3, 1))
        assert shade.colors == ((0, 0, 0, 255), (128, 126, 128, 255), (255, 253, 255, 255))
        # 23 bands: the sixteenth is at 15 and at 7.5, though 15 / 22 * 11 is a hair below
        shade = gradient("#000000", "#160B00", 0, corners_of(0, 0, 100, 1))
        assert 15 / 22 * 11 < 7.5
        assert shade.colors[15] == (15, 8, 0, 255)

    @pytest.mark.parametrize(
        ("fill", "end"), [*PAIRS, ("#000000", "#160B37"), ("#FFEEDD", "#0A6F2C80")]
    )
    def test_each_band_is_its_exact_color_rounded(self, fill: str, end: str) -> None:
        shade = gradient(fill, end, 0, corners_of(0, 0, 2000, 1))
        first, last = shade.colors[0], shade.colors[-1]
        steps = len(shade.colors) - 1
        for index, color in enumerate(shade.colors):
            exact = (a + Fraction((b - a) * index, steps) for a, b in zip(first, last, strict=True))
            assert color == tuple(round(channel) for channel in exact), index

    @pytest.mark.parametrize(("fill", "end"), PAIRS)
    def test_every_band_is_a_color_multiplied_by_its_opacity(self, fill: str, end: str) -> None:
        shade = gradient(fill, end, 0, corners_of(0, 0, 2000, 1))
        assert all(max(color[:3]) <= color[3] for color in shade.colors)
        for one, other in pairwise(shade.colors):  # a level at a time, never two
            assert max(abs(b - a) for a, b in zip(one, other, strict=True)) == 1


class TestGradientAxis:
    @pytest.mark.parametrize(
        ("angle", "axis", "start", "length"),
        [
            (0, (1, 0), 10, 100),  # to the right
            (90, (0, 1), 20, 50),  # downwards
            (180, (-1, 0), -110, 100),
            (270, (0, -1), -70, 50),
            (360, (1, 0), 10, 100),
            (-90, (0, -1), -70, 50),
            (450, (0, 1), 20, 50),
            (90.0, (0, 1), 20, 50),
        ],
    )
    def test_quarter_turns_are_exact(
        self, angle: float, axis: tuple[int, int], start: int, length: int
    ) -> None:
        shade = gradient("#000000", "#FFFFFF", angle, corners_of(10, 20, 100, 50))
        assert (shade.ux, shade.uy, shade.start, shade.length) == (*axis, start, length)

    def test_the_angle_is_clockwise_with_y_downwards(self) -> None:
        shade = gradient("#000000", "#FFFFFF", 45, corners_of(10, 20, 100, 50))
        half = math.sqrt(0.5)
        assert (shade.ux, shade.uy) == pytest.approx((half, half))
        assert shade.start == pytest.approx(30 * half)  # the top left corner comes first
        assert shade.length == pytest.approx(150 * half)
        shade = gradient("#000000", "#FFFFFF", 135, corners_of(10, 20, 100, 50))
        assert (shade.ux, shade.uy) == pytest.approx((-half, half))
        assert shade.start == pytest.approx(-90 * half)  # the top right one

    def test_from_the_first_corner_to_the_last_one_of_a_turned_box(self) -> None:
        # the gradient turns with the box: along its width, it is as long as the box is wide
        shade = gradient("#000000", "#FFFFFF", 30, turned_corners(100, 50, 300, 120, 30))
        assert shade.length == pytest.approx(300)
        shade = gradient("#000000", "#FFFFFF", 90 + 30, turned_corners(100, 50, 300, 120, 30))
        assert shade.length == pytest.approx(120)

    def test_the_band_of_a_point(self) -> None:
        shade = gradient("#000000", "#FFFFFF", 0, corners_of(0, 0, 256, 10))
        assert [shade.band(x + 0.5, 3) for x in range(256)] == list(range(256))
        assert shade.band(7, -1000) == shade.band(7.999, 1000) == 7
        assert (shade.band(-5, 0), shade.band(256, 0), shade.band(9999, 0)) == (0, 255, 255)
        back = gradient("#000000", "#FFFFFF", 180, corners_of(0, 0, 256, 10))
        assert [back.band(x + 0.5, 3) for x in range(256)] == list(range(255, -1, -1))
        down = gradient("#000000", "#FFFFFF", 90, corners_of(0, 100, 10, 512))
        assert [down.band(-3, y) for y in (0, 100, 101.9, 102, 355, 611.9, 612, 700)] == [
            0,
            0,
            0,
            1,
            127,
            255,
            255,
            255,
        ]


class TestGradientPieces:
    @pytest.mark.parametrize("angle", ANGLES)
    def test_a_line_is_covered_once_each_pixel_in_the_band_of_its_center(self, angle: int) -> None:
        for left, top, width, height in BOXES:
            for fill, end in PAIRS:
                shade = gradient(fill, end, angle, corners_of(left, top, width, height))
                met = set()
                for y in range(top - 2, top + height + 2):  # and beyond the box, all around
                    pieces = check_pieces(shade, y, left - 3, left + width + 4)
                    met.update(band for _, _, band in pieces)
                assert met == set(range(len(shade.colors))), (left, top, fill)

    @pytest.mark.parametrize("angle", ANGLES)
    def test_a_turned_box_with_corners_between_pixels(self, angle: int) -> None:
        corners = turned_corners(-20.25, -31.5, 90.5, 40, angle)
        shade = gradient("#FF8800", "#0044FF80", angle + 37, corners)
        for y in range(-80, 60):
            check_pieces(shade, y, -75, 100)

    def test_a_part_of_a_line(self) -> None:
        shade = gradient("#000000", "#FFFFFF", 30, corners_of(0, 0, 300, 200))
        whole = check_pieces(shade, 77, 0, 300)
        for start, end in ((0, 1), (299, 300), (100, 101), (100, 180), (-50, 0), (300, 400)):
            part = check_pieces(shade, 77, start, end)
            inside = [piece for piece in whole if piece[0] < end and piece[1] > start]
            if inside:  # the same bands as in the whole line
                assert [band for _, _, band in part] == [band for _, _, band in inside]
        assert shade.pieces(77, 300, 300) == []
        assert shade.pieces(77, 12, 5) == []

    def test_beyond_the_gradient_the_first_and_the_last_band_go_on(self) -> None:
        shade = gradient("#000000", "#FFFFFF", 0, corners_of(0, 0, 256, 10))
        assert shade.pieces(5, -50, 0) == [(-50, 0, 0)]
        assert shade.pieces(5, 256, 400) == [(256, 400, 255)]
        assert shade.pieces(5, -2, 2) == [(-2, 1, 0), (1, 2, 1)]
        assert shade.pieces(5, 254, 300) == [(254, 255, 254), (255, 300, 255)]

    @pytest.mark.parametrize("angle", [90, 270])
    def test_across_a_vertical_axis_a_line_is_one_piece(self, angle: int) -> None:
        shade = gradient("#000000", "#FFFFFF", angle, corners_of(-40, -100, 5000, 256))
        bands = []
        for y in range(-100, 156):
            ((start, end, band),) = shade.pieces(y, -4000, 9000)
            assert (start, end) == (-4000, 9000)
            bands.append(band)
        assert bands == (list(range(256)) if angle == 90 else list(range(255, -1, -1)))

    @pytest.mark.parametrize("angle", [0, 180])
    def test_across_a_horizontal_axis_every_line_is_cut_alike(self, angle: int) -> None:
        shade = gradient("#000000", "#FFFFFF", angle, corners_of(-40, -100, 512, 30))
        pieces = check_pieces(shade, -100, -40, 472)
        bands = list(range(256)) if angle == 0 else list(range(255, -1, -1))
        assert pieces == [(-40 + 2 * at, -38 + 2 * at, band) for at, band in enumerate(bands)]
        assert all(shade.pieces(y, -40, 472) == pieces for y in (-5000, -1, 0, 77, 5000))
        assert check_pieces(shade, 3, -37, -31) == [
            (-37, -36, bands[1]),
            (-36, -34, bands[2]),
            (-34, -32, bands[3]),
            (-32, -31, bands[4]),
        ]

    def test_a_band_with_the_center_of_no_pixel_of_the_line_is_left_out(self) -> None:
        # three bands in 2.02 pixels: the middle one, from 0.67 to 1.35, holds no center
        shade = gradient("#000000", "#FFFFFF", 0, corners_of(0, 0, 2.02, 5))
        assert len(shade.colors) == 3
        assert check_pieces(shade, 0, -3, 6) == [(-3, 1, 0), (1, 6, 2)]
        assert check_pieces(shade, 0, 0, 2) == [(0, 1, 0), (1, 2, 2)]
        back = gradient("#000000", "#FFFFFF", 180, corners_of(0, 0, 2.02, 5))
        assert check_pieces(back, 0, -3, 6) == [(-3, 1, 2), (1, 6, 0)]
        # the same, a little turned: on some lines it does hold one
        shade = gradient("#000000", "#FFFFFF", 10, turned_corners(0, 0, 2.02, 60, 10))
        assert len(shade.colors) == 3
        met = {tuple(band for _, _, band in check_pieces(shade, y, -40, 40)) for y in range(60)}
        assert {(0, 2), (0, 1, 2)} <= met

    def test_a_center_right_on_the_edge_of_a_band_goes_where_band_puts_it(self) -> None:
        # A hundred bands of a pixel each, the center of pixel x at x from the start: on the
        # edge of band x. What is left of 29 / 100 * 100 is a hair below 29: that pixel is in
        # band 28 for band(), hence for the pieces, and no pixel is left for band 29.
        shade = gradient("#000000", "#FFFFFF", 0, corners_of(0.5, 0, 100, 4))
        assert (shade.start, shade.length, len(shade.colors)) == (0.5, 100, 100)
        assert 29 / 100 * 100 < 29
        assert [shade.band(x + 0.5, 0.5) for x in (27, 28, 29, 30)] == [27, 28, 28, 30]
        assert check_pieces(shade, 0, 27, 31) == [(27, 28, 27), (28, 30, 28), (30, 31, 30)]
        assert check_pieces(shade, 0, 29, 30) == [(29, 30, 28)]
        # 57 and 58 are a hair short too: pixel 57 joins band 56, pixel 58 is alone in band 57
        whole = check_pieces(shade, 2, -5, 110)
        assert [band for _, _, band in whole] == sorted({*range(100)} - {29, 58})
        back = gradient("#000000", "#FFFFFF", 180, corners_of(0.5, 0, 100, 4))
        whole = check_pieces(back, 2, -5, 110)
        assert [band for _, _, band in whole] == sorted({*range(100)} - {29, 58}, reverse=True)

    @pytest.mark.parametrize(("ux", "uy"), [(0.6, 0.8), (-0.6, 0.8), (0.8, -0.6), (-0.8, -0.6)])
    def test_an_edge_one_pixel_from_where_it_is_expected_is_found_all_the_same(
        self, ux: float, uy: float, counted_searches: list[tuple[int, int]]
    ) -> None:
        # An axis of plain numbers, across lines too, and bands of a pixel each from 0.1: many
        # pixels have their center on the edge of a band (3 x + 4 y + 3 = 5 m), where what
        # floating point arithmetic leaves decides between the two.
        least = min(x * ux + y * uy for x, y in corners_of(0, 0, 300, 200))
        colors = tuple((level % 256,) * 4 for level in range(340))
        shade = Gradient(ux, uy, least + 0.1, 340.0, colors)
        for y in range(40):
            check_pieces(shade, y, 0, 300)
        assert counted_searches
        assert {found - near for near, found in counted_searches} <= {-1, 1}

    def test_an_edge_that_can_be_anywhere_is_found_all_the_same(
        self, counted_searches: list[tuple[int, int]]
    ) -> None:
        # An axis a hair away from the vertical, and the middle of each line of pixels right on
        # the edge of a band: along a line, the place of a pixel on the axis changes by less
        # than what floating point arithmetic tells apart.
        for angle in (90 + 1e-13, 90 - 1e-13, 270 + 1e-13):
            shade = gradient("#000000", "#FFFFFF", angle, corners_of(0, 0.5, 1000, 256))
            assert 0 < abs(shade.ux) < 1e-14
            cut = 0
            for y in range(1, 256):
                cut += len(check_pieces(shade, y, 0, 1000)) > 1
            assert cut, angle  # some lines do change band on their way
        assert counted_searches


class TestGradientTexture:
    @pytest.mark.parametrize("angle", ANGLES)
    def test_each_pixel_is_of_the_color_of_its_band(self, angle: int) -> None:
        for (left, top, width, height), (fill, end) in zip(BOXES, PAIRS, strict=True):
            shade = gradient(fill, end, angle, corners_of(left, top, width, height))
            # a box that goes beyond the gradient on the left and above, and stops within it
            box = (left - 2, top - 3, width + 1, height + 2)
            texture = shade.texture(*box)
            assert len(texture) == 4 * box[2] * box[3]
            pixels = iter(texture[at : at + 4] for at in range(0, len(texture), 4))
            for y in range(box[1], box[1] + box[3]):
                for x in range(box[0], box[0] + box[2]):
                    assert tuple(next(pixels)) == shade.colors[shade.band(x + 0.5, y + 0.5)]

    def test_it_is_made_of_the_pieces_of_its_lines(self) -> None:
        shade = gradient("#FF8800CC", "#0044FF40", 211, corners_of(-30, -20, 120, 80))
        rows = b"".join(
            bytes(shade.colors[band]) * (end - start)
            for y in range(-25, 70)
            for start, end, band in shade.pieces(y, -40, 100)
        )
        assert shade.texture(-40, -25, 140, 95) == rows

    def test_a_box_without_pixels(self) -> None:
        shade = gradient("#000000", "#FFFFFF", 30, corners_of(0, 0, 100, 100))
        assert shade.texture(0, 0, 0, 10) == shade.texture(0, 0, 10, 0) == b""

    def test_a_single_pixel(self) -> None:
        shade = gradient("#000000", "#FFFFFF", 0, corners_of(0, 0, 256, 1))
        assert shade.texture(200, 0, 1, 1) == bytes([200, 200, 200, 255])


# --------------------------------------------------------------------------- #
# The effects of an element
# --------------------------------------------------------------------------- #
#: The box of the elements below: 40 wide, 20 high, away from the corner of the menu.
PLACE = Rect(300, 200, 40, 20)
#: How far the letters of the texts below may overhang their box: a quarter of the size of their
#: font, 48 pixels unless a test says otherwise.
OVERHANG = 12


def text_with(**fields: Any) -> TextElement:
    return TextElement(**{"rect": PLACE, "text": "Titre", **fields})


def shape_with(**fields: Any) -> ShapeElement:
    return ShapeElement(**{"rect": PLACE, **fields})


class Silhouette:
    """Stands for a renderer: whatever the element, a full square of two pixels at the corner
    of its box. Keeps the boxes that it was asked for.
    """

    def __init__(self) -> None:
        self.asked: list[tuple[int, int, int, int]] = []

    def __call__(self, left: int, top: int, width: int, height: int) -> bytes:
        self.asked.append((left, top, width, height))
        mask = bytearray(width * height)
        for y in (0, 1):
            for x in (0, 1):
                mask[(y - top) * width + x - left] = 255
        return bytes(mask)


def covered(layer: Layer) -> tuple[int, int, int, int]:
    """Left, top, right and bottom of the pixels of a layer that are not empty, from the corner
    of the element.
    """
    opacity = layer.pixels[3::4]
    xs = [at % layer.width for at, level in enumerate(opacity) if level]
    ys = [at // layer.width for at, level in enumerate(opacity) if level]
    return layer.x + min(xs), layer.y + min(ys), layer.x + max(xs) + 1, layer.y + max(ys) + 1


class TestHasUnderlay:
    @pytest.mark.parametrize(
        "element",
        [
            text_with(),
            shape_with(),
            ImageElement(rect=PLACE, opacity=40),
            Button(rect=PLACE),
            text_with(outline_color="#FF0000", shadow_color="#00FF00", shadow_blur=9),
            shape_with(gradient=True, rotation=30, stroke_width=4),
            text_with(outline_width=3, outline_color="#FF000000"),
            text_with(shadow=True, shadow_color="#00000000"),
            shape_with(shadow=True, shadow_color="#FFFFFF00"),
            text_with(
                outline_width=3, outline_color="#12345600", shadow=True, shadow_color="#00000000"
            ),
        ],
        ids=[
            "text", "shape", "picture", "button", "colors alone", "gradient, turned",
            "transparent outline", "transparent shadow of a text", "transparent shadow of a shape",
            "transparent outline and shadow",
        ],
    )  # fmt: skip
    def test_nothing_is_drawn_under_these(self, element: MenuElement) -> None:
        silhouette = Silhouette()
        assert not effects.has_underlay(element)
        assert effects.look(element) == ()
        assert effects.underlays(element, silhouette) == []
        assert silhouette.asked == []

    @pytest.mark.parametrize(
        "element",
        [
            text_with(outline_width=1),
            text_with(shadow=True),
            shape_with(shadow=True),
            text_with(outline_width=1, outline_color="#00000001"),
            shape_with(shadow=True, shadow_color="#FFFFFF01"),
        ],
        ids=["outline", "shadow of a text", "shadow of a shape", "faint outline", "faint shadow"],
    )
    def test_an_outline_or_a_shadow_is(self, element: MenuElement) -> None:
        assert effects.has_underlay(element)
        assert effects.look(element)
        assert effects.underlays(element, Silhouette())


class TestReach:
    @pytest.mark.parametrize(
        "element",
        [
            text_with(),
            ImageElement(rect=PLACE, opacity=40),
            Button(rect=PLACE),
            shape_with(),
            shape_with(rotation=180, stroke_width=6, shape=ShapeKind.STAR),
            shape_with(gradient=True, gradient_angle=45),
            shape_with(gradient=True, rotation=180),
            text_with(outline_color="#FF0000", shadow_dx=30, shadow_dy=-30, shadow_blur=20),
            shape_with(shadow_dx=30, shadow_dy=-30, shadow_blur=20),
            text_with(outline_width=9, outline_color="#FFFFFF00"),
            text_with(shadow=True, shadow_color="#00000000", shadow_dx=30, shadow_blur=20),
            shape_with(shadow=True, shadow_color="#00000000", shadow_dx=30, shadow_blur=20),
        ],
    )
    def test_an_element_without_effect_stays_in_its_box(self, element: MenuElement) -> None:
        assert effects.reach(element) == (0, 0, 0, 0)

    @pytest.mark.parametrize("kind", [ShapeKind.RECTANGLE, ShapeKind.ELLIPSE])
    @pytest.mark.parametrize(
        ("size", "stroke", "rotation", "beyond"),
        [
            ((41, 20), 30, 0, (0, 10, 0, 10)),  # 10 too wide for its height: 10 above and below
            ((400, 4), 10, 0, (0, 6, 0, 6)),
            ((20, 41), 30, 180, (10, 0, 10, 0)),
            ((10, 16), 40, 0, (30, 24, 30, 24)),  # too wide both ways
            ((41, 20), 30, 90, (0, 11, 0, 10)),  # out of the box turned with it: within its own
            ((41, 20), 60, 90, (30, 30, 29, 29)),
        ],
    )
    def test_a_stroke_wider_than_a_box_comes_out_of_it(
        self,
        kind: ShapeKind,
        size: tuple[int, int],
        stroke: int,
        rotation: int,
        beyond: tuple[int, int, int, int],
    ) -> None:
        """A rectangle and an ellipse have the stroke of a pen, as wide as asked."""
        element = ShapeElement(
            shape=kind, rect=Rect(300, 200, *size), stroke_width=stroke, rotation=rotation
        )
        assert effects.reach(element) == beyond

    @pytest.mark.parametrize(
        "element",
        [
            shape_with(stroke_width=20),  # as wide as the box is high: it still holds in it
            shape_with(shape=ShapeKind.ELLIPSE, stroke_width=20, rotation=180),
            shape_with(shape=ShapeKind.STAR, stroke_width=500),
            shape_with(shape=ShapeKind.SPEECH_BUBBLE, stroke_width=500, corner_radius=8),
        ],
        ids=["rectangle", "ellipse", "star", "speech bubble"],
    )
    def test_a_stroke_that_fits_and_the_stroke_of_the_other_shapes_stay_in_the_box(
        self, element: ShapeElement
    ) -> None:
        assert effects.reach(element) == (0, 0, 0, 0)
        element.rotation = 90
        assert effects.reach(element) == (0, 10, 0, 10)

    @pytest.mark.parametrize(
        ("size", "rotation", "beyond"),
        [
            ((40, 20), 90, (0, 10, 0, 10)),
            ((40, 20), 270, (0, 10, 0, 10)),
            ((20, 40), 90, (10, 0, 10, 0)),
            ((41, 20), 90, (0, 11, 0, 10)),  # an odd difference: the half pixel goes one way
            ((20, 41), 270, (11, 0, 10, 0)),
            ((30, 30), 90, (0, 0, 0, 0)),
        ],
    )
    def test_a_shape_turned_by_a_quarter_fills_the_box_turned_with_it(
        self, size: tuple[int, int], rotation: int, beyond: tuple[int, int, int, int]
    ) -> None:
        for kind in (ShapeKind.RECTANGLE, ShapeKind.ARROW):
            element = ShapeElement(shape=kind, rect=Rect(300, 200, *size), rotation=rotation)
            assert effects.reach(element) == beyond

    @pytest.mark.parametrize("kind", [ShapeKind.RECTANGLE, ShapeKind.ELLIPSE, ShapeKind.STAR])
    @pytest.mark.parametrize("rotation", [1, 30, 45, 135, 200, 359])
    def test_a_shape_turned_freely_holds_in_its_reach_and_no_more(
        self, kind: ShapeKind, rotation: int
    ) -> None:
        element = shape_with(shape=kind, rotation=rotation, stroke_width=3)
        beyond = effects.reach(element)
        left, top, right, bottom = -beyond[0], -beyond[1], 40 + beyond[2], 20 + beyond[3]
        xs, ys = zip(*effects.figure_of(element).outer, strict=True)
        # its box and its outline hold in it, and it is not a whole pixel larger than them
        assert left <= min(0, *xs) < left + 1
        assert top <= min(0, *ys) < top + 1
        assert right - 1 < max(40, *xs) <= right
        assert bottom - 1 < max(20, *ys) <= bottom

    def test_the_outline_of_a_text_goes_around_letters_that_may_overhang_its_box(self) -> None:
        """As wide as asked, with a pixel of smooth edge, around the box and what letters may
        overhang it by.
        """
        around = 3 + 1 + OVERHANG
        assert effects.reach(text_with(outline_width=3)) == (around,) * 4

    @pytest.mark.parametrize(("size", "overhang"), [(8, 2), (10, 3), (96, 24), (200, 50)])
    def test_letters_may_overhang_their_box_by_a_quarter_of_their_size(
        self, size: int, overhang: int
    ) -> None:
        font = FontStyle(size=size)
        assert effects.reach(text_with(font=font, outline_width=3)) == (4 + overhang,) * 4
        sharp = text_with(font=font, shadow=True, shadow_dx=0, shadow_dy=0, shadow_blur=0)
        assert effects.reach(sharp) == (1 + overhang,) * 4
        assert effects.reach(text_with(font=font)) == (0, 0, 0, 0)  # nothing to draw around them

    @pytest.mark.parametrize(
        ("shadow", "of_a_shape", "of_a_text"),
        [
            ({"shadow_dx": 0, "shadow_dy": 0, "shadow_blur": 0}, (1, 1, 1, 1), (13, 13, 13, 13)),
            ({"shadow_dx": 0, "shadow_dy": 0, "shadow_blur": 5}, (6, 6, 6, 6), (18, 18, 18, 18)),
            ({"shadow_dx": 5, "shadow_dy": -7, "shadow_blur": 2}, (0, 10, 8, 0), (10, 22, 20, 8)),
            ({"shadow_dx": -30, "shadow_dy": 30, "shadow_blur": 0}, (31, 0, 0, 31), (43, 0, 0, 43)),
        ],
    )
    def test_a_shadow_goes_where_it_is_moved_and_as_far_as_it_is_blurred(
        self,
        shadow: dict[str, int],
        of_a_shape: tuple[int, int, int, int],
        of_a_text: tuple[int, int, int, int],
    ) -> None:
        """That of a text is the shadow of letters that may overhang its box."""
        assert effects.reach(shape_with(shadow=True, **shadow)) == of_a_shape
        assert effects.reach(text_with(shadow=True, **shadow)) == of_a_text

    def test_the_shadow_of_an_outlined_text_is_the_one_of_its_outline(self) -> None:
        element = text_with(outline_width=3, shadow=True, shadow_dx=5, shadow_dy=-7, shadow_blur=2)
        assert effects.reach(element) == (6 + OVERHANG, 13 + OVERHANG, 11 + OVERHANG, 6 + OVERHANG)

    def test_a_layer_that_does_not_show_takes_no_room(self) -> None:
        """An outline of a color that is wholly transparent still widens the shadow; a shadow of
        such a color is not there, nor the room of its blur.
        """
        hidden = text_with(
            outline_width=3, outline_color="#FF000000", shadow=True, shadow_dx=50, shadow_dy=0,
            shadow_blur=0,
        )  # fmt: skip
        around = 3 + 1 + OVERHANG
        assert effects.reach(hidden) == (0, around, around + 50, around)
        hidden.outline_color = "#FF0000"
        assert effects.reach(hidden) == (around, around, around + 50, around)
        unseen = text_with(
            outline_width=3, shadow=True, shadow_color="#00000000", shadow_dx=50, shadow_blur=20
        )
        assert effects.reach(unseen) == (around,) * 4

    def test_the_shadow_of_a_turned_shape_is_the_one_of_the_shape_as_it_is_turned(self) -> None:
        element = shape_with(rotation=90, shadow=True, shadow_dx=0, shadow_dy=0, shadow_blur=2)
        assert effects.reach(element) == (0, 13, 0, 13)
        element.shadow_dx = 20
        assert effects.reach(element) == (0, 13, 13, 13)

    @pytest.mark.parametrize(
        "element",
        [
            text_with(outline_width=5),
            text_with(shadow=True, shadow_dx=-9, shadow_dy=3, shadow_blur=4),
            text_with(outline_width=2, shadow=True, shadow_dx=40, shadow_dy=-40, shadow_blur=0),
            shape_with(shadow=True, shadow_dx=-50, shadow_dy=-1, shadow_blur=7),
            shape_with(shadow=True, rotation=30, stroke_width=4, shape=ShapeKind.HEART),
            shape_with(shadow=True, rotation=270, shadow_blur=0, shape=ShapeKind.ELLIPSE),
            shape_with(shadow=True, stroke_width=70, shadow_dx=-3, shape=ShapeKind.ELLIPSE),
            text_with(outline_width=2, outline_color="#00000000", shadow=True, shadow_dx=60),
        ],
    )
    def test_every_layer_is_within_the_reach(self, element: TextElement | ShapeElement) -> None:
        left, top, right, bottom = effects.reach(element)
        layers = effects.underlays(element, Silhouette())
        assert layers
        for layer in layers:
            assert -left <= layer.x and layer.x + layer.width <= 40 + right
            assert -top <= layer.y and layer.y + layer.height <= 20 + bottom


def any_element(rng: random.Random) -> TextElement | ShapeElement:
    """A text or a shape of any size, upright or turned, with any of what goes beyond a box."""
    side = rng.randint(1, 60)
    width = rng.choice((side, rng.randint(1, 400)))
    rect = Rect(rng.randint(-500, 2000), rng.randint(-500, 1200), width, rng.randint(1, 300))
    shadow: dict[str, Any] = {}
    if rng.random() < 0.5:
        shadow = {
            "shadow": True,
            "shadow_color": rng.choice((SHADOW, "#FF000000")),
            "shadow_dx": rng.randint(-200, 200),
            "shadow_dy": rng.randint(-200, 200),
            "shadow_blur": rng.choice((0, rng.randint(0, 50))),
        }
    if rng.random() < 0.25:
        return TextElement(
            rect=rect,
            text="Titre",
            font=FontStyle(size=rng.randint(8, 200)),
            outline_width=rng.choice((0, rng.randint(1, 50))),
            outline_color=rng.choice((BLACK, "#FF000000")),
            **shadow,
        )
    low = min(rect.width, rect.height)
    return ShapeElement(
        shape=rng.choice(list(ShapeKind)),
        rect=rect,
        rotation=rng.choice((0, 30, 90, 180, 270, rng.randrange(360))),
        stroke_width=rng.choice((0, 3, low, low + 1, 3 * low)),
        corner_radius=rng.choice((0, 12)),
        **shadow,
    )


class TestDrawnBox:
    @pytest.mark.parametrize(
        "element",
        [
            text_with(),
            ImageElement(rect=PLACE, opacity=40),
            Button(rect=PLACE),
            shape_with(),
            shape_with(shape=ShapeKind.STAR, stroke_width=6),
            shape_with(rotation=180, gradient=True),
            shape_with(shape=ShapeKind.ELLIPSE, rotation=180, stroke_width=20),
            text_with(outline_width=9, outline_color="#FFFFFF00"),
            shape_with(shadow=True, shadow_color="#00000000", shadow_dx=30, shadow_blur=20),
        ],
    )
    def test_an_element_that_stays_in_its_box_draws_in_that_box(self, element: MenuElement) -> None:
        assert effects.drawn_box(element) == (0, 0, 40, 20)

    @pytest.mark.parametrize(
        ("size", "rotation", "box"),
        [
            ((40, 20), 90, (10, -10, 30, 30)),
            ((40, 20), 270, (10, -10, 30, 30)),
            ((20, 40), 90, (-10, 10, 30, 30)),
            ((41, 20), 90, (10, -11, 30, 30)),  # an odd difference: the half pixel goes one way
            ((20, 41), 270, (-11, 10, 30, 30)),
            ((30, 30), 90, (0, 0, 30, 30)),
            ((1920, 40), 90, (940, -940, 980, 980)),
            ((60, 800), 270, (-370, 370, 430, 430)),
        ],
    )
    def test_a_shape_turned_by_a_quarter_draws_in_the_box_turned_with_it_and_not_in_its_own(
        self, size: tuple[int, int], rotation: int, box: tuple[int, int, int, int]
    ) -> None:
        """The box that it fills, by which it is placed: nothing is left of the one it had."""
        for kind in (ShapeKind.RECTANGLE, ShapeKind.ARROW):
            element = ShapeElement(shape=kind, rect=Rect(300, 200, *size), rotation=rotation)
            assert effects.drawn_box(element) == box
            left, top, right, bottom = box
            assert Rect(300 + left, 200 + top, right - left, bottom - top) == element.extent
            assert (right - left, bottom - top) == size[::-1]

    @pytest.mark.parametrize(
        ("size", "rotation", "box"),
        [
            ((40, 20), 30, (-3, -9, 43, 29)),
            ((40, 20), 45, (-2, -12, 42, 32)),
            ((40, 20), 200, (-3, -7, 43, 27)),
            ((41, 20), 30, (-3, -9, 44, 29)),
            ((30, 30), 45, (-7, -7, 37, 37)),
            ((400, 10), 30, (24, -100, 376, 110)),  # it leaves both ends of its box empty
            ((10, 400), 30, (-100, 24, 110, 376)),
        ],
    )
    def test_a_rectangle_turned_by_another_angle_draws_in_the_whole_pixels_that_it_reaches(
        self, size: tuple[int, int], rotation: int, box: tuple[int, int, int, int]
    ) -> None:
        """Half of the box turned about its middle, each way: for 40 by 20 at 30°, 20 cos 30° +
        10 sin 30° = 22.3 across and 20 sin 30° + 10 cos 30° = 18.7 down.
        """
        element = ShapeElement(rect=Rect(300, 200, *size), rotation=rotation)
        assert effects.drawn_box(element) == box

    @pytest.mark.parametrize("kind", list(ShapeKind))
    @pytest.mark.parametrize("rotation", [1, 30, 45, 135, 200, 359])
    @pytest.mark.parametrize("stroke", [0, 3, 70])
    def test_a_shape_turned_by_another_angle_holds_in_its_drawn_box_and_no_more(
        self, kind: ShapeKind, rotation: int, stroke: int
    ) -> None:
        """Its outline, the stroke with it, and not its box: a pixel less on any side would cut
        it.
        """
        element = shape_with(shape=kind, rotation=rotation, stroke_width=stroke)
        left, top, right, bottom = effects.drawn_box(element)
        xs, ys = zip(*effects.figure_of(element).outer, strict=True)
        hair = 1e-6  # what a whole number may be missed by
        assert left - hair <= min(xs) < left + 1
        assert top - hair <= min(ys) < top + 1
        assert right - 1 < max(xs) <= right + hair
        assert bottom - 1 < max(ys) <= bottom + hair

    @pytest.mark.parametrize("kind", [ShapeKind.RECTANGLE, ShapeKind.ELLIPSE])
    @pytest.mark.parametrize(
        ("size", "stroke", "rotation", "box"),
        [
            ((41, 20), 30, 0, (0, -10, 41, 30)),  # 10 too wide for its height: 10 above and below
            ((20, 41), 30, 180, (-10, 0, 30, 41)),
            ((41, 20), 30, 90, (0, -11, 40, 30)),  # 10 too wide for the box turned with it
            ((41, 20), 30, 270, (0, -11, 40, 30)),
            ((41, 20), 60, 90, (-30, -30, 70, 49)),  # too wide both ways
        ],
    )
    def test_a_stroke_wider_than_a_box_is_drawn_out_of_the_box_as_it_is_turned(
        self,
        kind: ShapeKind,
        size: tuple[int, int],
        stroke: int,
        rotation: int,
        box: tuple[int, int, int, int],
    ) -> None:
        element = ShapeElement(
            shape=kind, rect=Rect(300, 200, *size), stroke_width=stroke, rotation=rotation
        )
        assert effects.drawn_box(element) == box

    @pytest.mark.parametrize(
        ("element", "box"),
        [
            (shape_with(shadow=True, shadow_dx=5, shadow_dy=-7, shadow_blur=2), (0, -10, 48, 20)),
            (
                shape_with(rotation=90, shadow=True, shadow_dx=0, shadow_dy=0, shadow_blur=2),
                (7, -13, 33, 33),
            ),
            (
                shape_with(rotation=90, shadow=True, shadow_dx=20, shadow_dy=0, shadow_blur=2),
                (10, -13, 53, 33),
            ),
            (
                shape_with(rotation=270, shadow=True, shadow_dx=-30, shadow_dy=30, shadow_blur=0),
                (-21, -10, 30, 61),
            ),
            (
                shape_with(rotation=30, shadow=True, shadow_dx=5, shadow_dy=-7, shadow_blur=2),
                (-3, -19, 51, 29),
            ),
            (text_with(outline_width=3), (-16, -16, 56, 36)),
            (text_with(shadow=True, shadow_dx=5, shadow_dy=-7, shadow_blur=2), (-10, -22, 60, 28)),
            (
                text_with(outline_width=3, shadow=True, shadow_dx=5, shadow_dy=-7, shadow_blur=2),
                (-18, -25, 63, 38),
            ),
            (
                text_with(shadow=True, shadow_dx=-30, shadow_dy=30, shadow_blur=0),
                (-43, 0, 40, 63),
            ),
        ],
        ids=[
            "shadow of a shape", "of a shape turned by a quarter", "moved to its right",
            "moved to the left and down", "of a shape turned by another angle", "outline",
            "shadow of a text", "outline and its shadow", "sharp shadow of a text",
        ],
    )  # fmt: skip
    def test_a_shadow_and_an_outline_are_added_to_the_box_that_the_element_fills(
        self, element: TextElement | ShapeElement, box: tuple[int, int, int, int]
    ) -> None:
        """Around the shape as it is turned: a pixel of smooth edge and the blur, then moved.
        Around a text: the same and the outline, and what its letters may overhang its box by.
        """
        assert effects.drawn_box(element) == box

    @pytest.mark.parametrize("kind", [ShapeKind.RECTANGLE, ShapeKind.ELLIPSE])
    @pytest.mark.parametrize("side", [2, 10])
    def test_a_shape_that_draws_nothing_still_has_a_pixel(self, kind: ShapeKind, side: int) -> None:
        """A pen as wide as its square box stands on a point, the middle of the box: turned,
        its outline reaches no pixel at all.
        """
        element = ShapeElement(
            shape=kind, rect=Rect(300, 200, side, side), stroke_width=side, rotation=30
        )
        middle = side // 2
        assert set(effects.figure_of(element).outer) == {(middle, middle)}
        assert effects.drawn_box(element) == (middle, middle, middle + 1, middle + 1)
        assert effects.reach(element) == (0, 0, 0, 0)

    def test_the_reach_is_what_the_drawn_box_has_outside_the_box_of_the_element(self) -> None:
        """The box of the element united with the one it draws in, for every kind of element,
        upright and turned, odd and even, with and without what goes beyond.
        """
        rng = random.Random(19)
        elements = [any_element(rng) for _ in range(2000)]
        assert {type(element) for element in elements} == {TextElement, ShapeElement}
        beyond = 0
        for element in elements:
            left, top, right, bottom = effects.drawn_box(element)
            assert left < right and top < bottom
            width, height = element.rect.width, element.rect.height
            united = min(0, left), min(0, top), max(width, right), max(height, bottom)
            reach = -united[0], -united[1], united[2] - width, united[3] - height
            assert effects.reach(element) == reach
            beyond += (left, top, right, bottom) != united
        assert beyond > 500  # the turned shapes that do not cover their box

    @pytest.mark.parametrize(
        "element",
        [
            text_with(outline_width=5),
            text_with(outline_width=2, shadow=True, shadow_dx=40, shadow_dy=-40, shadow_blur=0),
            shape_with(shadow=True, shadow_dx=-50, shadow_dy=-1, shadow_blur=7),
            shape_with(shadow=True, rotation=30, stroke_width=4, shape=ShapeKind.HEART),
            shape_with(shadow=True, rotation=270, shadow_blur=0, shape=ShapeKind.ELLIPSE),
            shape_with(shadow=True, rotation=90, shadow_dx=3, shadow_dy=-2, shadow_blur=1),
            shape_with(shadow=True, stroke_width=70, shadow_dx=-3, shape=ShapeKind.ELLIPSE),
        ],
    )
    def test_every_layer_is_within_the_drawn_box(self, element: TextElement | ShapeElement) -> None:
        left, top, right, bottom = effects.drawn_box(element)
        layers = effects.underlays(element, Silhouette())
        assert layers
        for layer in layers:
            assert left <= layer.x and layer.x + layer.width <= right
            assert top <= layer.y and layer.y + layer.height <= bottom


class TestLook:
    def test_the_place_the_colors_of_the_element_and_its_name_do_not_count(self) -> None:
        text = text_with(outline_width=2, shadow=True)
        other = TextElement(
            rect=Rect(-5, 900, 40, 20), text="Titre", outline_width=2, shadow=True,
            color="#123456", name="autre", locked=True, visible=False,
        )  # fmt: skip
        assert effects.look(text) == effects.look(other)
        shape = shape_with(shadow=True)
        other = ShapeElement(
            rect=Rect(1, 2, 40, 20), shadow=True, fill="#123456", stroke_color="#654321",
            gradient=True, gradient_color="#FF0000", gradient_angle=77, name="autre",
        )  # fmt: skip
        assert effects.look(shape) == effects.look(other)

    def test_what_is_off_does_not_count(self) -> None:
        outlined = text_with(outline_width=2)
        assert effects.look(outlined) == effects.look(
            text_with(outline_width=2, shadow_color="#FF0000", shadow_dx=9, shadow_blur=0)
        )
        shadowed = text_with(shadow=True)
        assert effects.look(shadowed) == effects.look(
            text_with(shadow=True, outline_color="#FF0000")
        )

    def test_what_does_not_show_counts_as_off(self) -> None:
        outlined = text_with(outline_width=2)
        unseen = text_with(outline_width=2, shadow=True, shadow_color="#12345600", shadow_dx=9)
        assert effects.look(unseen) == effects.look(outlined)

    def test_an_outline_that_does_not_show_counts_for_its_width_alone(self) -> None:
        """It widens the shadow, whatever the color that it does not show."""
        hidden = text_with(outline_width=2, outline_color="#FF000000", shadow=True)
        assert effects.look(hidden) == effects.look(
            text_with(outline_width=2, outline_color="#00FF0000", shadow=True)
        )
        assert effects.look(hidden) != effects.look(text_with(shadow=True))
        assert effects.look(hidden) != effects.look(
            text_with(outline_width=3, outline_color="#FF000000", shadow=True)
        )
        assert effects.look(hidden) != effects.look(text_with(outline_width=2, shadow=True))

    @pytest.mark.parametrize(
        "change",
        [
            {"text": "Titres"},
            {"rect": Rect(300, 200, 41, 20)},
            {"rect": Rect(300, 200, 40, 21)},
            {"font": FontStyle(family="Liberation Serif")},
            {"font": FontStyle(size=31)},
            {"font": FontStyle(bold=True)},
            {"font": FontStyle(italic=True)},
            {"align": TextAlign.RIGHT},
            {"outline_width": 3},
            {"outline_color": "#FF0000"},
            {"shadow_color": "#FF000080"},
            {"shadow_dx": 5},
            {"shadow_dy": 5},
            {"shadow_blur": 5},
            {"shadow": False},
        ],
        ids=lambda change: next(iter(change)),
    )
    def test_whatever_the_layers_of_a_text_are_made_from_does(self, change: dict[str, Any]) -> None:
        fields: dict[str, Any] = {"outline_width": 2, "shadow": True}
        assert effects.look(text_with(**fields)) != effects.look(text_with(**{**fields, **change}))

    @pytest.mark.parametrize(
        "change",
        [
            {"rect": Rect(300, 200, 41, 20)},
            {"rect": Rect(300, 200, 40, 21)},
            {"shape": ShapeKind.STAR},
            {"corner_radius": 4},
            {"rotation": 180},
            {"stroke_width": 3},
            {"shadow_color": "#FF000080"},
            {"shadow_dx": 5},
            {"shadow_dy": 5},
            {"shadow_blur": 5},
        ],
        ids=lambda change: next(iter(change)),
    )
    def test_whatever_the_layers_of_a_shape_are_made_from_does(
        self, change: dict[str, Any]
    ) -> None:
        assert effects.look(shape_with(shadow=True)) != effects.look(
            shape_with(shadow=True, **change)
        )

    def test_a_text_and_a_shape_never_look_the_same(self) -> None:
        looks = {effects.look(text_with(shadow=True)): "text"}
        looks[effects.look(shape_with(shadow=True))] = "shape"  # a look is a key
        assert len(looks) == 2


def around(by: int) -> tuple[int, int, int, int]:
    """Left, top, width and height of the box of the elements above with ``by`` pixels around
    it, from its corner.
    """
    return -by, -by, 40 + 2 * by, 20 + 2 * by


class TestUnderlays:
    def test_the_outline_of_a_text_is_its_silhouette_made_wider(self) -> None:
        silhouette = Silhouette()
        element = text_with(outline_width=2, outline_color="#FF000080")
        (layer,) = effects.underlays(element, silhouette)
        # Around the box: what letters may overhang it by, the outline, and a pixel.
        box = around(OVERHANG + 2 + 1)
        assert silhouette.asked == [box]
        assert layer[:4] == box == (-15, -15, 70, 50)
        mask = silhouette(*box)
        assert layer.pixels == tinted(spread(mask, 70, 50, 2), "#FF000080")
        assert covered(layer) == (-2, -2, 4, 4)

    def test_a_sharp_shadow_is_the_silhouette_itself_moved(self) -> None:
        silhouette = Silhouette()
        element = text_with(
            shadow=True, shadow_color="#00FF00", shadow_dx=7, shadow_dy=-5, shadow_blur=0
        )
        (layer,) = effects.underlays(element, silhouette)
        box = around(OVERHANG + 1)
        assert silhouette.asked == [box]
        assert layer[:4] == (box[0] + 7, box[1] - 5, 66, 46)
        assert layer.pixels == tinted(silhouette(*box), "#00FF00")
        assert covered(layer) == (7, -5, 9, -3)

    def test_the_silhouette_of_a_shape_is_asked_no_further_than_its_edge(self) -> None:
        """Nothing of a shape overhangs its outline, as letters do their box."""
        silhouette = Silhouette()
        effects.underlays(shape_with(shadow=True, shadow_blur=0), silhouette)
        assert silhouette.asked == [around(1)]

    def test_a_blurred_shadow_has_the_room_that_it_spreads_into(self) -> None:
        silhouette = Silhouette()
        element = shape_with(shadow=True, shadow_dx=0, shadow_dy=0, shadow_blur=4)
        (layer,) = effects.underlays(element, silhouette)
        assert silhouette.asked == [(-5, -5, 50, 30)]
        assert layer[:4] == (-5, -5, 50, 30)
        assert layer.pixels == tinted(blurred(silhouette(-5, -5, 50, 30), 50, 30, 4), SHADOW)
        assert covered(layer) == (-4, -4, 6, 6)  # four pixels around the square, not the fifth

    def test_the_shadow_is_under_the_outline_and_is_the_shadow_of_the_outline(self) -> None:
        silhouette = Silhouette()
        element = text_with(
            outline_width=3, outline_color="#FF0000", shadow=True, shadow_color="#0000FF",
            shadow_dx=10, shadow_dy=20, shadow_blur=0,
        )  # fmt: skip
        shadow, outline = effects.underlays(element, silhouette)
        box = around(OVERHANG + 3 + 1)
        assert silhouette.asked == [box]  # asked once, for both
        wide = spread(silhouette(*box), 72, 52, 3)
        assert outline == Layer(-16, -16, 72, 52, tinted(wide, "#FF0000"))
        assert shadow == Layer(-6, 4, 72, 52, tinted(wide, "#0000FF"))
        assert covered(outline) == (-3, -3, 5, 5)
        assert covered(shadow) == (7, 17, 15, 25)

    def test_the_blur_of_the_shadow_of_an_outlined_text_has_its_room_too(self) -> None:
        silhouette = Silhouette()
        element = text_with(outline_width=3, shadow=True, shadow_dx=1, shadow_dy=2, shadow_blur=5)
        shadow, outline = effects.underlays(element, silhouette)
        box = around(OVERHANG + 3 + 5 + 1)
        assert silhouette.asked == [box]
        wide = spread(silhouette(*box), 82, 62, 3)
        assert shadow == Layer(-20, -19, 82, 62, tinted(blurred(wide, 82, 62, 5), SHADOW))
        assert outline == Layer(-21, -21, 82, 62, tinted(wide, BLACK))

    def test_an_outline_that_does_not_show_is_not_made_but_widens_the_shadow(self) -> None:
        silhouette = Silhouette()
        element = text_with(
            outline_width=3, outline_color="#FF000000", shadow=True, shadow_color="#0000FF",
            shadow_dx=10, shadow_dy=20, shadow_blur=0,
        )  # fmt: skip
        (shadow,) = effects.underlays(element, silhouette)
        box = around(OVERHANG + 3 + 1)
        assert silhouette.asked == [box]
        wide = spread(silhouette(*box), 72, 52, 3)
        assert shadow == Layer(-6, 4, 72, 52, tinted(wide, "#0000FF"))
        assert covered(shadow) == (7, 17, 15, 25)

    def test_a_shadow_that_does_not_show_is_not_made_nor_the_room_of_its_blur(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        worked: list[str] = []
        for name in ("spread", "blurred", "tinted"):
            work = getattr(effects, name)

            def counted(*given: Any, name: str = name, work: Callable[..., bytes] = work) -> bytes:
                worked.append(name)
                return work(*given)

            monkeypatch.setattr(effects, name, counted)
        silhouette = Silhouette()
        element = text_with(
            outline_width=3, outline_color="#FF0000", shadow=True, shadow_color="#0000FF00",
            shadow_dx=10, shadow_dy=20, shadow_blur=30,
        )  # fmt: skip
        (outline,) = effects.underlays(element, silhouette)
        assert worked == ["spread", "tinted"]  # nothing blurred, nothing painted in no color
        box = around(OVERHANG + 3 + 1)
        assert silhouette.asked == [box]
        wide = spread(silhouette(*box), 72, 52, 3)
        assert outline == Layer(-16, -16, 72, 52, tinted(wide, "#FF0000"))
        element.outline_color = "#FF000000"
        assert effects.underlays(element, silhouette) == []
        assert worked == ["spread", "tinted"]

    @pytest.mark.parametrize("rotation", [0, 90, 30])
    def test_the_silhouette_of_a_shape_is_asked_where_the_shape_is_turned(
        self, rotation: int
    ) -> None:
        silhouette = Silhouette()
        element = shape_with(
            shape=ShapeKind.STAR, rotation=rotation, stroke_width=4, shadow=True, shadow_blur=2
        )
        (layer,) = effects.underlays(element, silhouette)
        left, top, right, bottom = effects.pixel_box(effects.figure_of(element).outer)
        assert silhouette.asked == [(left - 3, top - 3, right - left + 6, bottom - top + 6)]
        assert layer[:4] == (left - 3 + 4, top - 3 + 4, right - left + 6, bottom - top + 6)

    def test_an_element_far_larger_than_a_menu_has_no_layer(self) -> None:
        silhouette = Silhouette()
        element = ShapeElement(rect=Rect(0, 0, 4000, 3000), shadow=True)
        assert effects.underlays(element, silhouette) == []
        assert silhouette.asked == []
        assert effects.underlays(TextElement(rect=Rect(0, 0, 1920, 1080), shadow=True), silhouette)

    @pytest.mark.parametrize("size", [(4, 32_766), (32_766, 4), (2, 1_000_000)])
    def test_an_element_far_longer_than_a_menu_has_no_layer(self, size: tuple[int, int]) -> None:
        """However thin it is: its mask has few pixels, in more rows than could be worked."""
        silhouette = Silhouette()
        element = ShapeElement(rect=Rect(0, 0, *size), shadow=True, shadow_blur=0)
        assert effects.underlays(element, silhouette) == []
        assert silhouette.asked == []

    def test_the_longest_element_that_has_a_layer(self) -> None:
        silhouette = Silhouette()
        element = ShapeElement(rect=Rect(0, 0, 4, 32_765), shadow=True, shadow_blur=0)
        (layer,) = effects.underlays(element, silhouette)
        assert silhouette.asked == [(-1, -1, 6, 32_767)]
        assert (layer.width, layer.height) == (6, 32_767)


class TestShapesOfElements:
    def test_the_whole_pixels_that_an_outline_reaches(self) -> None:
        assert effects.pixel_box([(0.2, -0.2), (9.5, 3), (4, 7.01)]) == (0, -1, 10, 8)
        assert effects.pixel_box([(-3, 2), (5, 6)]) == (-3, 2, 5, 6)

    def test_a_whole_number_missed_by_a_hair_is_that_number(self) -> None:
        hair = 1e-9
        assert effects.pixel_box([(3 - hair, 2 + hair), (8 + hair, 6 - hair)]) == (3, 2, 8, 6)
        assert effects.pixel_box([(-hair, -hair), (40 + hair, 20 + hair)]) == (0, 0, 40, 20)

    def test_the_figure_of_a_shape_is_made_from_its_fields(self) -> None:
        element = ShapeElement(
            shape=ShapeKind.SPEECH_BUBBLE, rect=Rect(7, 9, 300, 200), corner_radius=25,
            rotation=40, stroke_width=6,
        )  # fmt: skip
        made = shapes.figure(ShapeKind.SPEECH_BUBBLE, 300, 200, 25, 40, 6)
        assert effects.figure_of(element) == made

    @pytest.mark.parametrize("rotation", [0, 90, 30, 215])
    def test_the_gradient_of_a_shape_turns_with_it(self, rotation: int) -> None:
        element = ShapeElement(
            rect=Rect(7, 9, 300, 200), fill="#FF8800CC", rotation=rotation, gradient=True,
            gradient_color="#0044FF40", gradient_angle=20,
        )  # fmt: skip
        across = shapes.corners(300, 200, rotation)
        assert effects.gradient_of(element) == gradient(
            "#FF8800CC", "#0044FF40", 20 + rotation, across
        )

    @pytest.mark.parametrize("rotation", [1, 2])
    @pytest.mark.parametrize("angle", [0, 90])
    def test_a_shape_has_as_many_bands_turned_as_upright(self, rotation: int, angle: int) -> None:
        """Along its width or its height, a whole number of pixels: the corners of the turned
        box give it back but for a hair, which must not make a band more.
        """
        for width in range(2, 61):
            shape = ShapeElement(
                rect=Rect(0, 0, width, 37), fill="#000000", gradient=True,
                gradient_color="#FFFFFF", gradient_angle=angle,
            )  # fmt: skip
            upright = len(effects.gradient_of(shape).colors)
            assert upright == (37 if angle else width)
            shape.rotation = rotation
            assert len(effects.gradient_of(shape).colors) == upright, width

    def test_a_gradient_from_left_to_right_follows_the_shape_upside_down(self) -> None:
        upright = ShapeElement(rect=Rect(0, 0, 256, 50), fill="#000000", gradient_color="#FFFFFF")
        upright.gradient = True
        upright.gradient_angle = 0
        turned = ShapeElement(rect=upright.rect, fill="#000000", gradient_color="#FFFFFF")
        turned.gradient, turned.gradient_angle, turned.rotation = True, 0, 180
        there, back = effects.gradient_of(upright), effects.gradient_of(turned)
        for x in (0.5, 40.5, 128.5, 255.5):
            assert there.colors[there.band(x, 25)] == back.colors[back.band(256 - x, 25)]


# --------------------------------------------------------------------------- #
# No Qt
# --------------------------------------------------------------------------- #
def test_the_module_needs_no_qt() -> None:
    """The Android application draws its menus with it, and has no Qt."""
    code = (
        "import sys, bdstyler.core.effects;"
        "assert not any(name.startswith(('PySide6', 'shiboken6')) for name in sys.modules)"
    )
    done = subprocess.run(
        [sys.executable, "-I", "-c", code], capture_output=True, text=True, check=False
    )
    assert done.returncode == 0, done.stderr
