"""The layout that both renderers share (release 1.5.0): the width of a line, the top of a block and
the left edge of each row, with no place (what every disc has always had) and with the place of an
ASS cue that a track keeps (margins, a point).
"""

from __future__ import annotations

import dataclasses
import random

import pytest

from bdstyler.subtitle_layout import MIN_AREA, Place, block_origin, text_width
from bdstyler.subtitles import SubtitleStyle

STYLES = {
    "1080": SubtitleStyle(),
    "720": SubtitleStyle(
        size_px=36,
        margin_bottom=48,
        margin_top=48,
        margin_side=64,
        frame_width=1280,
        frame_height=720,
    ),
    "boxed": SubtitleStyle(margin_bottom=72 + 16, margin_top=72 + 16, margin_side=96 + 16, box=16),
    "odd margins": SubtitleStyle(margin_bottom=60, margin_top=120, margin_side=33),
}
ALIGNMENTS = range(1, 10)


# What the two renderers computed before they shared the layout, copied word for word: with no
# place, the numbers must be these ones, bit for bit (the discs that exist depend on it).
def old_top(alignment: int, style: SubtitleStyle, height: float) -> float:
    return float(
        (
            style.frame_height - style.margin_bottom - height,
            (style.frame_height - height) / 2,
            style.margin_top,
        )[(alignment - 1) // 3]
    )


def old_x(alignment: int, style: SubtitleStyle, width: float) -> float:
    return float(
        (
            style.margin_side,
            (style.frame_width - width) / 2,
            style.frame_width - style.margin_side - width,
        )[(alignment - 1) % 3]
    )


class TestWithNoPlace:
    @pytest.mark.parametrize("name", list(STYLES))
    @pytest.mark.parametrize("alignment", ALIGNMENTS)
    def test_the_numbers_are_those_of_the_renderers_before_they_shared_the_layout(
        self, name: str, alignment: int
    ) -> None:
        style = STYLES[name]
        widths = [0.0, 1.0, 173.3, 640.25, style.frame_width - 2 * style.margin_side + 17.5]
        for height in (35.1, 70.2, 117.0 * 3):
            top, lefts = block_origin(alignment, None, style, widths, height)
            assert top == old_top(alignment, style, height)  # equal, not approximately
            assert lefts == [old_x(alignment, style, width) for width in widths]

    @pytest.mark.parametrize("name", list(STYLES))
    def test_the_width_of_a_line_is_the_frame_less_two_side_margins(self, name: str) -> None:
        style = STYLES[name]
        assert text_width(None, style) == style.frame_width - 2 * style.margin_side

    def test_no_row_gives_no_x(self) -> None:
        top, lefts = block_origin(2, None, STYLES["1080"], [], 70.0)
        assert lefts == [] and top == old_top(2, STYLES["1080"], 70.0)

    def test_a_place_of_nothing_is_the_same_place_as_none_but_for_the_rounding(self) -> None:
        """A file whose margins are all smaller than the disc's lands where the disc puts it."""
        style = STYLES["1080"]
        place = Place(10 / 384, 10 / 384, 10 / 288)  # ASS defaults on the 384 x 288 picture
        assert text_width(place, style) == text_width(None, style)
        for alignment in ALIGNMENTS:
            top, lefts = block_origin(alignment, place, style, [200.0, 450.5], 140.0)
            top0, lefts0 = block_origin(alignment, None, style, [200.0, 450.5], 140.0)
            assert top == pytest.approx(top0, abs=1e-9)
            assert lefts == pytest.approx(lefts0, abs=1e-9)


class TestTheMargins:
    def test_a_margin_of_the_file_that_is_larger_than_the_disc_is_kept(self) -> None:
        style = STYLES["1080"]
        place = Place(0.1, 0.2, 0.15)  # of 1920 and of 1080
        left, right = 0.1 * 1920, 0.2 * 1920
        assert text_width(place, style) == pytest.approx(1920 - left - right)
        top, lefts = block_origin(1, place, style, [300.0], 100.0)  # bottom left
        assert lefts == [pytest.approx(left)]
        assert top == pytest.approx(1080 - 0.15 * 1080 - 100.0)
        top, lefts = block_origin(9, place, style, [300.0], 100.0)  # top right
        assert lefts == [pytest.approx(1920 - right - 300.0)]
        assert top == pytest.approx(0.15 * 1080)

    def test_the_margins_of_the_disc_are_a_minimum(self) -> None:
        style = STYLES["1080"]  # 72 above and below, 96 at the sides
        place = Place(10 / 1920, 20 / 1920, 5 / 1080)
        assert text_width(place, style) == 1920 - 96 * 2
        top, lefts = block_origin(3, place, style, [300.0], 100.0)
        assert top == 1080 - 72 - 100.0
        assert lefts == [pytest.approx(1920 - 96 - 300.0)]
        assert block_origin(7, place, style, [300.0], 100.0)[0] == 72.0

    def test_the_edge_of_a_box_is_at_the_larger_of_the_margin_of_the_file_and_the_disc_s(
        self,
    ) -> None:
        """With a box the text is the padding further in than the edge of the box, so a margin of
        the file is the distance to the box and not to the text."""
        style = STYLES["boxed"]  # margins 72 + 16 hold the padding of 16
        pad = style.box
        high = Place(0.0, 0.0, 200 / 1080)
        top, _ = block_origin(2, high, style, [300.0], 100.0)
        assert top + 100.0 + pad == pytest.approx(1080 - 200)  # the bottom of the box
        top, _ = block_origin(8, high, style, [300.0], 100.0)
        assert top - pad == pytest.approx(200)  # the top of the box
        low = Place(0.0, 0.0, 30 / 1080)  # under the disc's margin: the disc's wins
        top, _ = block_origin(2, low, style, [300.0], 100.0)
        assert top + 100.0 + pad == pytest.approx(1080 - 72)
        _, lefts = block_origin(4, Place(300 / 1920, 0, 0), style, [200.0], 50.0)
        assert lefts[0] - pad == pytest.approx(300)

    def test_the_right_edge_of_a_box_is_at_the_margin_of_the_file_as_the_left_edge_is(self) -> None:
        """The padding of the box is added to the margin on BOTH sides: the box, not the text, is
        the margin away from the edge, so the width of a line is two paddings narrower."""
        style = STYLES["boxed"]
        pad = style.box
        place = Place(300 / 1920, 400 / 1920, 0.0)  # both larger than the margins of the disc
        assert text_width(place, style) == pytest.approx(1920 - (300 + pad) - (400 + pad))
        _, lefts = block_origin(1, place, style, [200.0], 50.0)  # left aligned
        assert lefts[0] - pad == pytest.approx(300)
        _, lefts = block_origin(3, place, style, [200.0], 50.0)  # right aligned
        assert lefts[0] + 200.0 + pad == pytest.approx(1920 - 400)
        _, lefts = block_origin(2, place, style, [200.0], 50.0)  # centered in what is between
        assert lefts[0] + 100.0 == pytest.approx((300 + pad + 1920 - 400 - pad) / 2)

    def test_a_box_that_the_margin_of_the_file_does_not_reach_is_kept_inside_the_disc_s(
        self,
    ) -> None:
        style = STYLES["boxed"]  # margin of 112 holds the padding of 16
        place = Place(20 / 1920, 30 / 1920, 0.0)  # 20 + 16 and 30 + 16 are under 112
        assert text_width(place, style) == 1920 - 2 * 112
        _, lefts = block_origin(3, place, style, [200.0], 50.0)
        assert lefts[0] + 200.0 == pytest.approx(1920 - 112)

    @pytest.mark.parametrize("alignment", [4, 5, 6])
    def test_the_middle_alignments_have_no_vertical_margin(self, alignment: int) -> None:
        style = STYLES["1080"]
        for vertical in (0.0, 0.1, 0.4):
            top, _ = block_origin(alignment, Place(0, 0, vertical), style, [100.0], 90.0)
            assert top == (1080 - 90.0) / 2

    def test_the_margins_move_the_center_of_a_centered_row(self) -> None:
        style = STYLES["1080"]
        _, lefts = block_origin(2, Place(0.1, 0.0, 0.0), style, [400.0], 50.0)
        left, right = 0.1 * 1920, 96  # the margin of the disc is the least of the right one
        assert lefts == [pytest.approx(left + (1920 - left - right - 400.0) / 2)]
        assert lefts[0] > block_origin(2, None, style, [400.0], 50.0)[1][0]

    def test_rows_of_different_widths_are_each_placed_in_the_area(self) -> None:
        style = STYLES["1080"]
        place = Place(0.1, 0.1, 0.0)
        area_left, area = 192.0, 1920 - 384.0
        _, centered = block_origin(2, place, style, [300.0, 500.0], 100.0)
        assert centered == [pytest.approx(area_left + (area - w) / 2) for w in (300.0, 500.0)]
        _, right = block_origin(3, place, style, [300.0, 500.0], 100.0)
        assert right == [pytest.approx(area_left + area - w) for w in (300.0, 500.0)]

    def test_margins_that_leave_no_room_leave_a_fifth_of_the_frame(self) -> None:
        style = STYLES["1080"]
        place = Place(0.9, 0.9, 0.0)
        assert text_width(place, style) == pytest.approx(MIN_AREA * 1920)
        _, lefts = block_origin(2, place, style, [100.0], 50.0)
        assert 0 < lefts[0] < 1920 - 100

    def test_a_negative_or_nonsense_margin_never_breaks_the_layout(self) -> None:
        style = STYLES["1080"]
        for place in (Place(-5, -5, -5), Place(1e9, 1e9, 1e9), Place(0.5, 0.5, 0.5)):
            width = text_width(place, style)
            assert width >= MIN_AREA * 1920 - 1e-9
            for alignment in ALIGNMENTS:
                top, lefts = block_origin(alignment, place, style, [100.0, 200.0], 80.0)
                assert all(map(float.__eq__, lefts, lefts)) and top == top  # no NaN


class TestAMarginThatLeavesTheFrame:
    """A margin of the file may be larger than the picture: the block is cut back into the safe
    rectangle of the disc, as a point is, and never leaves the frame."""

    @pytest.mark.parametrize("alignment", ALIGNMENTS)
    def test_a_huge_margin_keeps_the_block_inside_the_safe_rectangle(self, alignment: int) -> None:
        style = STYLES["1080"]
        for place in (Place(0, 0, 1e9), Place(1e9, 1e9, 1e9), Place(0.5, 0.5, 5.0)):
            top, lefts = block_origin(alignment, place, style, [300.0, 200.0], 120.0)
            assert style.margin_top <= top
            assert top + 120.0 <= style.frame_height - style.margin_bottom
            assert style.margin_side <= min(lefts)
            assert max(x + w for x, w in zip(lefts, [300.0, 200.0], strict=True)) <= (
                style.frame_width - style.margin_side
            )

    def test_a_block_taller_than_the_safe_rectangle_keeps_its_top_in(self) -> None:
        style = STYLES["1080"]
        top, _ = block_origin(2, Place(0, 0, 0.5), style, [100.0], 900.0)
        assert top == style.margin_top

    def test_a_margin_that_fits_is_not_moved(self) -> None:
        style = STYLES["1080"]
        top, lefts = block_origin(2, Place(0.1, 0.1, 0.2), style, [300.0], 100.0)
        assert top == pytest.approx(1080 - 0.2 * 1080 - 100.0)
        assert lefts == [pytest.approx(192 + (1536 - 300) / 2)]


class TestTheFrameOfTheDisc:
    """A margin is a share of the picture of the script: of 1280 on a 720 disc, never of 1920."""

    def test_the_margins_are_shares_of_the_width_and_the_height_of_the_frame(self) -> None:
        style = STYLES["720"]  # margins of 48 above and below, 64 at the sides
        place = Place(0.2, 0.1, 0.25)
        assert text_width(place, style) == pytest.approx(1280 - 0.2 * 1280 - 0.1 * 1280)
        top, lefts = block_origin(1, place, style, [100.0], 40.0)
        assert lefts == [pytest.approx(0.2 * 1280)]
        assert top == pytest.approx(720 - 0.25 * 720 - 40.0)
        top, lefts = block_origin(9, place, style, [100.0], 40.0)
        assert lefts == [pytest.approx(1280 - 0.1 * 1280 - 100.0)]
        assert top == pytest.approx(0.25 * 720)


class TestAPoint:
    @pytest.mark.parametrize(
        ("alignment", "horizontal", "vertical"),
        [
            (1, 0, 0), (2, 1, 0), (3, 2, 0),
            (4, 0, 1), (5, 1, 1), (6, 2, 1),
            (7, 0, 2), (8, 1, 2), (9, 2, 2),
        ],
    )  # fmt: skip
    def test_the_anchor_of_the_alignment_is_put_on_the_point(
        self, alignment: int, horizontal: int, vertical: int
    ) -> None:
        style = STYLES["1080"]
        place = Place(0, 0, 0, (0.5, 0.5))  # (960, 540), far from every margin
        widths, height = [300.0, 200.0], 120.0
        top, lefts = block_origin(alignment, place, style, widths, height)
        anchors = [
            x + (0, width / 2, width)[horizontal] for x, width in zip(lefts, widths, strict=True)
        ]
        assert anchors == [pytest.approx(960.0)] * 2  # each row is anchored at the point
        assert top + (height, height / 2, 0)[vertical] == pytest.approx(540.0)

    def test_the_point_is_a_share_of_the_frame_of_the_disc(self) -> None:
        place = Place(0, 0, 0, (0.25, 0.75))
        for name, (width, height) in (("1080", (1920, 1080)), ("720", (1280, 720))):
            top, lefts = block_origin(7, place, STYLES[name], [100.0], 50.0)
            assert (lefts[0], top) == (pytest.approx(0.25 * width), pytest.approx(0.75 * height))

    def test_a_point_near_an_edge_is_moved_inside_the_margins_of_the_disc(self) -> None:
        style = STYLES["1080"]  # 72 above and below, 96 at the sides
        top, lefts = block_origin(7, Place(0, 0, 0, (0.0, 0.0)), style, [300.0], 100.0)
        assert (lefts, top) == ([96.0], 72.0)
        top, lefts = block_origin(3, Place(0, 0, 0, (1.0, 1.0)), style, [300.0], 100.0)
        assert lefts == [1920 - 96 - 300.0] and top == 1080 - 72 - 100.0
        top, lefts = block_origin(5, Place(0, 0, 0, (0.0, 1.0)), style, [300.0], 100.0)
        assert lefts == [96.0] and top == 1080 - 72 - 100.0

    def test_a_block_that_does_not_fit_keeps_its_left_and_its_top_in(self) -> None:
        style = STYLES["1080"]
        wide, high = 1920 - 2 * 96 + 400.0, 1080 - 2 * 72 + 300.0
        top, lefts = block_origin(2, Place(0, 0, 0, (0.5, 0.5)), style, [wide], high)
        assert lefts == [96.0] and top == 72.0
        top, lefts = block_origin(9, Place(0, 0, 0, (1.0, 1.0)), style, [wide], high)
        assert lefts == [96.0] and top == 72.0

    def test_the_rows_of_a_block_move_together(self) -> None:
        style = STYLES["1080"]
        place = Place(0, 0, 0, (1.0, 0.5))
        _, lefts = block_origin(7, place, style, [100.0, 400.0], 80.0)
        # left aligned rows share an x; the widest of them is what the right margin stops
        assert lefts == [pytest.approx(1920 - 96 - 400.0)] * 2
        _, lefts = block_origin(9, place, style, [100.0, 400.0], 80.0)
        # right aligned rows end together, at the margin: moved as one block
        assert lefts == [pytest.approx(1920 - 96 - 100.0), pytest.approx(1920 - 96 - 400.0)]

    def test_a_block_of_no_row_is_where_the_point_says(self) -> None:
        top, lefts = block_origin(5, Place(0, 0, 0, (0.5, 0.5)), STYLES["1080"], [], 0.0)
        assert lefts == [] and top == 540.0

    @pytest.mark.parametrize("name", list(STYLES))
    def test_the_block_stays_inside_the_safe_rectangle_whenever_it_fits(self, name: str) -> None:
        style = STYLES[name]
        rng = random.Random(9)
        for _ in range(400):
            alignment = rng.randint(1, 9)
            widths = [rng.uniform(5, style.frame_width / 2) for _ in range(rng.randint(1, 3))]
            height = rng.uniform(20, style.frame_height / 3)
            place = Place(0, 0, 0, (rng.uniform(-0.3, 1.3), rng.uniform(-0.3, 1.3)))
            top, lefts = block_origin(alignment, place, style, widths, height)
            assert style.margin_side - 1e-9 <= min(lefts)
            assert (
                max(x + w for x, w in zip(lefts, widths, strict=True))
                <= style.frame_width - style.margin_side + 1e-9
            )
            assert style.margin_top - 1e-9 <= top
            assert top + height <= style.frame_height - style.margin_bottom + 1e-9

    def test_a_point_that_is_inside_is_not_moved(self) -> None:
        style = dataclasses.replace(STYLES["1080"], margin_side=10)
        top, lefts = block_origin(1, Place(0, 0, 0, (0.3, 0.6)), style, [100.0], 50.0)
        assert (lefts, top) == ([pytest.approx(0.3 * 1920)], pytest.approx(0.6 * 1080 - 50.0))
