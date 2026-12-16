"""The box behind the subtitles, as rectangles: ``box_rectangles`` is the one function that both
renderers take the shape from, so what they draw cannot differ and no pixel of it is drawn twice.

The union of the lines is worked out here a second way, pixel by pixel, to judge it.
"""

from __future__ import annotations

import random
from itertools import combinations

import pytest

from bdstyler.subtitles import BOX_OPACITY, Rect, SubtitleStyle, box_rectangles

Row = tuple[float, float, float, float]


def style(box: int = 10, width: int = 1920, height: int = 1080) -> SubtitleStyle:
    return SubtitleStyle(box=box, frame_width=width, frame_height=height)


def pixels(rects: list[Rect]) -> set[tuple[int, int]]:
    return {
        (x, y)
        for left, top, right, bottom in rects
        for x in range(left, right)
        for y in range(top, bottom)
    }


def padded(
    rows: list[Row], pad: int, frame: tuple[int, int] = (1920, 1080)
) -> set[tuple[int, int]]:
    """The pixels of the lines made larger by ``pad`` and cut to the frame: the union, worked out
    by looking at each pixel in turn (the pixel centers that are inside).
    """
    found: set[tuple[int, int]] = set()
    for left, top, right, bottom in rows:
        x0, y0 = max(0, int(left - pad)), max(0, int(top - pad))
        x1, y1 = min(frame[0], int(right + pad + 0.999)), min(frame[1], int(bottom + pad + 0.999))
        found |= {(x, y) for x in range(x0, x1) for y in range(y0, y1)}
    return found


def overlap(a: Rect, b: Rect) -> bool:
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


class TestOneLine:
    def test_it_is_made_larger_on_the_four_sides(self) -> None:
        assert box_rectangles([(500.0, 800.0, 900.0, 860.0)], style(10)) == [(490, 790, 910, 870)]

    def test_a_fraction_of_a_pixel_is_drawn_whole(self) -> None:
        # the edges go outward: the glyph that ends at 900.4 is inside the box
        assert box_rectangles([(500.4, 800.4, 900.4, 860.4)], style(10)) == [(490, 790, 911, 871)]

    def test_float_noise_does_not_add_a_row_of_pixels(self) -> None:
        """A margin plus a sum of line heights lands a hair beyond a whole pixel: not one more."""
        rows = [(500.0 - 1e-13, 900.0 - 1e-13, 900.0 + 1e-13, 928.0 + 1e-13)]
        assert box_rectangles(rows, style(10)) == [(490, 890, 910, 938)]

    def test_nothing_is_added_with_no_padding(self) -> None:
        assert box_rectangles([(500.0, 800.0, 900.0, 860.0)], style(0)) == [(500, 800, 900, 860)]

    def test_no_line_no_box(self) -> None:
        assert box_rectangles([], style(10)) == []


class TestTheFrame:
    def test_a_line_that_reaches_the_edge_is_cut_to_the_picture(self) -> None:
        rows = [(5.0, 1050.0, 1915.0, 1075.0)]
        assert box_rectangles(rows, style(20)) == [(0, 1030, 1920, 1080)]

    def test_a_720_picture_is_cut_at_its_own_size(self) -> None:
        rows = [(5.0, 700.0, 1275.0, 715.0)]
        assert box_rectangles(rows, style(20, 1280, 720)) == [(0, 680, 1280, 720)]

    @pytest.mark.parametrize(
        "row",
        [
            (-500.0, 100.0, -300.0, 150.0),  # left of the picture
            (2300.0, 100.0, 2500.0, 150.0),  # right of it
            (100.0, -300.0, 400.0, -200.0),  # above
            (100.0, 1300.0, 400.0, 1400.0),  # below
        ],
    )
    def test_a_line_out_of_the_picture_draws_nothing(self, row: Row) -> None:
        assert box_rectangles([row], style(10)) == []

    def test_a_line_half_out_keeps_the_part_that_is_in(self) -> None:
        assert box_rectangles([(-50.0, 100.0, 100.0, 150.0)], style(10)) == [(0, 90, 110, 160)]


class TestSeveralLines:
    def test_two_lines_of_the_same_width_one_under_the_other_are_one_rectangle(self) -> None:
        rows = [(400.0, 800.0, 1500.0, 870.0), (400.0, 870.0, 1500.0, 940.0)]
        assert box_rectangles(rows, style(16)) == [(384, 784, 1516, 956)]

    def test_two_lines_of_different_widths_make_a_staircase_that_is_the_union(self) -> None:
        wide = (400.0, 800.0, 1500.0, 870.0)
        narrow = (700.0, 870.0, 1200.0, 940.0)
        rects = box_rectangles([wide, narrow], style(16))
        assert pixels(rects) == padded([wide, narrow], 16)
        assert not any(overlap(a, b) for a, b in combinations(rects, 2))  # none drawn twice
        # the wide line alone, then both (the wide one's span holds the narrow one's): one piece,
        # and the narrow line alone under it
        assert rects == [(384, 784, 1516, 886), (684, 886, 1216, 956)]

    def test_the_band_where_the_lines_meet_is_drawn_once(self) -> None:
        """Two translucent layers would be darker there: the area is that of the union."""
        wide = (400.0, 800.0, 1500.0, 870.0)
        narrow = (700.0, 870.0, 1200.0, 940.0)
        rects = box_rectangles([wide, narrow], style(16))
        union = padded([wide, narrow], 16)
        assert sum((r - left) * (b - top) for left, top, r, b in rects) == len(union)

    def test_lines_that_overlap_a_lot_are_still_disjoint(self) -> None:
        rows = [(100.0, 100.0, 600.0, 160.0), (300.0, 120.0, 800.0, 180.0)]
        rects = box_rectangles(rows, style(30))
        assert pixels(rects) == padded(rows, 30)
        assert not any(overlap(a, b) for a, b in combinations(rects, 2))

    def test_lines_apart_stay_apart(self) -> None:
        rows = [(100.0, 100.0, 300.0, 160.0), (100.0, 900.0, 300.0, 960.0)]
        assert box_rectangles(rows, style(10)) == [(90, 90, 310, 170), (90, 890, 310, 970)]

    def test_the_order_of_the_lines_does_not_matter(self) -> None:
        rows = [
            (400.0, 800.0, 1500.0, 870.0),
            (700.0, 870.0, 1200.0, 940.0),
            (100.0, 100.0, 300.0, 160.0),
        ]
        assert box_rectangles(rows, style(12)) == box_rectangles(rows[::-1], style(12))

    def test_the_rectangles_come_from_the_top_then_from_the_left(self) -> None:
        rects = box_rectangles(
            [
                (1000.0, 100.0, 1200.0, 160.0),
                (100.0, 100.0, 300.0, 160.0),
                (100.0, 600.0, 300.0, 660.0),
            ],
            style(10),
        )
        assert rects == sorted(rects, key=lambda rect: (rect[1], rect[0]))
        assert len(rects) == 3

    def test_a_property_of_random_lines(self) -> None:
        """Whatever the lines: the pixels are those of the union, and no pixel is in two pieces."""
        generator = random.Random(2026)
        for _ in range(40):
            rows = []
            for _ in range(generator.randint(1, 5)):
                left, top = generator.uniform(-50, 600), generator.uniform(-30, 500)
                rows.append(
                    (left, top, left + generator.uniform(5, 500), top + generator.uniform(5, 120))
                )
            pad = generator.randint(0, 25)
            frame = (generator.choice([400, 600]), generator.choice([300, 500]))
            rects = box_rectangles(rows, style(pad, *frame))
            assert not any(overlap(a, b) for a, b in combinations(rects, 2)), rows
            assert sum((r - left) * (b - top) for left, top, r, b in rects) == len(pixels(rects))
            assert pixels(rects) == padded(rows, pad, frame), (rows, pad, frame)
            assert all(
                0 <= left < r <= frame[0] and 0 <= top < b <= frame[1] for left, top, r, b in rects
            )


def test_the_opacity_of_the_box_is_a_level_of_the_palette() -> None:
    """153 = 9 x 17: the opacity of the ninth of the fifteen levels (``tests/bdmv/test_pgs_box.py``
    checks that the stream gives it an entry of its own).
    """
    assert BOX_OPACITY == 9 * 255 // 15 == 153
    assert pytest.approx(0.6) == BOX_OPACITY / 255
