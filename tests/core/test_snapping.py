"""Snapping a box to lines (``core/snapping.py``): tolerance, nearest line, axes, grid."""

from __future__ import annotations

import random

import pytest

from bdstyler.core.snapping import (
    SAFE_AREA_MARGINS,
    Box,
    Line,
    LineSource,
    Placement,
    Snap,
    element_lines,
    frame_lines,
    guide_lines,
    safe_area_lines,
    snap_axis,
    snap_box,
    snap_edges,
    snapped_origin,
    touching,
    touching_edges,
)
from bdstyler.models import Guide, GuideOrientation, Rect, ShapeElement, ShapeKind

GUIDE, ELEMENT, FRAME, SAFE = (
    LineSource.GUIDE,
    LineSource.ELEMENT,
    LineSource.FRAME,
    LineSource.SAFE_AREA,
)


def vertical(position: float, source: LineSource = ELEMENT) -> Line:
    return Line("x", position, source)


def horizontal(position: float, source: LineSource = ELEMENT) -> Line:
    return Line("y", position, source)


def shape(element_id: str, rect: Rect, **fields: object) -> ShapeElement:
    return ShapeElement(id=element_id, rect=rect, **fields)  # type: ignore[arg-type]


# --------------------------------------------------------------------------- #
# The lines
# --------------------------------------------------------------------------- #
class TestElementLines:
    def test_three_lines_per_axis_for_each_element(self) -> None:
        lines = element_lines([shape("a", Rect(100, 200, 300, 80))])
        assert sorted(line.position for line in lines if line.axis == "x") == [100, 250, 400]
        assert sorted(line.position for line in lines if line.axis == "y") == [200, 240, 280]
        assert {line.source for line in lines} == {ELEMENT}

    def test_a_hidden_element_attracts_nothing(self) -> None:
        assert element_lines([shape("a", Rect(0, 0, 10, 10), visible=False)]) == []

    def test_a_locked_element_does_attract(self) -> None:
        assert len(element_lines([shape("a", Rect(0, 0, 10, 10), locked=True)])) == 6

    def test_the_elements_that_move_are_left_out(self) -> None:
        elements = [shape("a", Rect(0, 0, 10, 10)), shape("b", Rect(100, 100, 20, 20))]
        lines = element_lines(elements, {"a"})
        assert {line.position for line in lines} == {100, 110, 120}
        assert element_lines(elements, ["a", "b"]) == []
        assert len(element_lines(elements, ["unknown"])) == 12

    def test_the_centre_of_an_odd_size_is_on_a_half_pixel(self) -> None:
        lines = element_lines([shape("a", Rect(10, 10, 91, 30))])
        assert vertical(55.5) in lines and horizontal(25) in lines

    def test_a_line_that_elements_share_is_given_once(self) -> None:
        elements = [shape("a", Rect(0, 0, 100, 50)), shape("b", Rect(0, 100, 100, 50))]
        lines = element_lines(elements)
        assert len(lines) == len(set(lines)) == 3 + 6  # the 3 vertical ones are shared

    @pytest.mark.parametrize(
        ("lying", "across", "down"),
        [
            (Rect(100, 200, 300, 100), [200, 250, 300], [100, 250, 400]),
            (Rect(100, 200, 301, 100), [200, 250, 300], [99, 249.5, 400]),
        ],
    )
    @pytest.mark.parametrize("rotation", [90, 270])
    def test_a_shape_turned_a_quarter_turn_attracts_by_the_box_it_fills(
        self, rotation: int, lying: Rect, across: list[float], down: list[float]
    ) -> None:
        """An arrow made lying and turned stands: its lines are where it is seen, not around the
        box it is made in.
        """
        arrow = shape("a", lying, shape=ShapeKind.ARROW, rotation=rotation)
        lines = element_lines([arrow])
        assert sorted(line.position for line in lines if line.axis == "x") == across
        assert sorted(line.position for line in lines if line.axis == "y") == down
        assert lines == element_lines([shape("b", arrow.extent)])

    @pytest.mark.parametrize("rotation", [0, 30, 180])
    @pytest.mark.parametrize("lying", [Rect(100, 200, 300, 100), Rect(100, 200, 301, 100)])
    def test_at_any_other_angle_a_shape_attracts_by_its_own_box(
        self, lying: Rect, rotation: int
    ) -> None:
        arrow = shape("a", lying, shape=ShapeKind.ARROW, rotation=rotation)
        lines = element_lines([arrow])
        assert sorted(line.position for line in lines if line.axis == "x") == [
            lying.x,
            lying.x + lying.width / 2,
            lying.right,
        ]
        assert sorted(line.position for line in lines if line.axis == "y") == [200, 250, 300]

    def test_no_element(self) -> None:
        assert element_lines([]) == []


class TestFrameLines:
    def test_edges_and_centres(self) -> None:
        assert frame_lines(1920, 1080) == [
            Line("x", 0, FRAME),
            Line("x", 960, FRAME),
            Line("x", 1920, FRAME),
            Line("y", 0, FRAME),
            Line("y", 540, FRAME),
            Line("y", 1080, FRAME),
        ]

    def test_a_frame_of_odd_size(self) -> None:
        assert Line("x", 640.5, FRAME) in frame_lines(1281, 721)


class TestGuideLines:
    V, H = GuideOrientation.VERTICAL, GuideOrientation.HORIZONTAL

    def test_a_vertical_guide_fixes_x_and_a_horizontal_one_y(self) -> None:
        lines = guide_lines([Guide(self.V, 100), Guide(self.H, 200)], 1920, 1080)
        assert lines == [Line("x", 100, GUIDE), Line("y", 200, GUIDE)]

    def test_a_guide_outside_the_frame_is_ignored(self) -> None:
        guides = [Guide(self.V, 5000), Guide(self.H, 5000), Guide(self.V, -1), Guide(self.H, 1081)]
        assert guide_lines(guides, 1920, 1080) == []

    def test_each_orientation_is_measured_against_its_own_side(self) -> None:
        guides = [Guide(self.V, 1500), Guide(self.H, 1500)]  # in the width, not in the height
        assert guide_lines(guides, 1920, 1080) == [Line("x", 1500, GUIDE)]

    def test_the_edges_of_the_frame_are_inside(self) -> None:
        guides = [Guide(self.V, 0), Guide(self.V, 1920), Guide(self.H, 0), Guide(self.H, 1080)]
        assert len(guide_lines(guides, 1920, 1080)) == 4

    def test_the_order_of_the_guides_is_kept(self) -> None:
        guides = [Guide(self.H, 9), Guide(self.V, 8), Guide(self.H, 7)]
        assert [line.position for line in guide_lines(guides, 1920, 1080)] == [9, 8, 7]

    def test_no_guide(self) -> None:
        assert guide_lines([], 1920, 1080) == []


class TestSafeAreaLines:
    def test_two_areas_of_four_lines(self) -> None:
        lines = safe_area_lines(1920, 1080)
        assert len(lines) == 8 and {line.source for line in lines} == {SAFE}
        x = sorted(line.position for line in lines if line.axis == "x")
        y = sorted(line.position for line in lines if line.axis == "y")
        assert x == pytest.approx([67.2, 96.0, 1824.0, 1852.8])
        assert y == pytest.approx([37.8, 54.0, 1026.0, 1042.2])

    def test_the_margins_are_the_93_and_90_percent_areas(self) -> None:
        assert SAFE_AREA_MARGINS == (0.035, 0.05)  # drawn by the scene (tests/gui/test_menu_scene)

    def test_they_are_symmetrical_in_any_frame(self) -> None:
        for width, height in [(1920, 1080), (1280, 720), (333, 77)]:
            lines = safe_area_lines(width, height)
            for line in lines:
                size = width if line.axis == "x" else height
                assert any(
                    other.axis == line.axis
                    and other.position == pytest.approx(size - line.position)
                    for other in lines
                )


# --------------------------------------------------------------------------- #
# One axis
# --------------------------------------------------------------------------- #
class TestSnapAxis:
    def test_no_line_no_move(self) -> None:
        assert snap_axis([10, 20, 30], [], 6) == (0.0, ())

    def test_no_feature_no_move(self) -> None:
        assert snap_axis([], [vertical(10)], 6) == (0.0, ())

    def test_the_nearest_line_wins(self) -> None:
        offset, hit = snap_axis([100], [vertical(105), vertical(103), vertical(98)], 6)
        assert offset == -2 and hit == (vertical(98),)

    def test_the_move_is_signed(self) -> None:
        assert snap_axis([100], [vertical(104)], 6)[0] == 4
        assert snap_axis([100], [vertical(96)], 6)[0] == -4

    def test_a_line_exactly_at_the_tolerance_attracts(self) -> None:
        assert snap_axis([100], [vertical(106)], 6)[0] == 6
        assert snap_axis([100], [vertical(94)], 6)[0] == -6

    def test_a_line_a_hair_beyond_the_tolerance_does_not(self) -> None:
        assert snap_axis([100], [vertical(106.01)], 6) == (0.0, ())
        assert snap_axis([100], [vertical(93.99)], 6) == (0.0, ())

    def test_with_no_tolerance_only_an_exact_meeting_counts(self) -> None:
        assert snap_axis([100], [vertical(100)], 0) == (0.0, (vertical(100),))
        assert snap_axis([100], [vertical(100.5)], 0) == (0.0, ())

    def test_a_negative_tolerance_attracts_nothing(self) -> None:
        assert snap_axis([100], [vertical(100)], -1) == (0.0, ())

    def test_a_box_already_on_a_line_is_reported_on_it_with_no_move(self) -> None:
        offset, hit = snap_axis([100, 150, 200], [vertical(150)], 6)
        assert offset == 0 and hit == (vertical(150),)

    def test_the_centre_of_a_box_meets_the_centre_of_another(self) -> None:
        box = Box(500, 0, 100, 10)  # its centre: 550
        assert snap_box(box, [vertical(553)], 6) == Snap(3, 0.0, (vertical(553),))

    def test_the_right_edge_of_a_box_meets_the_left_edge_of_another(self) -> None:
        box = Box(100, 0, 100, 10)  # its right edge: 200
        assert snap_box(box, [vertical(204)], 6) == Snap(4, 0.0, (vertical(204),))

    def test_two_lines_equally_near_go_to_the_better_source(self) -> None:
        lines = [vertical(104, ELEMENT), vertical(96, GUIDE), vertical(104, FRAME)]
        offset, hit = snap_axis([100], lines, 6)
        assert offset == -4 and hit == (vertical(96, GUIDE),)
        lines = [vertical(104, SAFE), vertical(96, FRAME), vertical(104, ELEMENT)]
        assert snap_axis([100], lines, 6)[0] == 4  # element before frame before safe area
        assert snap_axis([100], lines[:2], 6)[0] == -4  # frame before safe area

    def test_two_lines_of_the_same_source_equally_near_go_to_the_lower(self) -> None:
        assert snap_axis([100], [vertical(104), vertical(96)], 6)[0] == -4
        assert snap_axis([100], [vertical(96), vertical(104)], 6)[0] == -4  # not the list order

    def test_a_nearer_line_beats_a_better_source(self) -> None:
        assert snap_axis([100], [vertical(104, GUIDE), vertical(102, SAFE)], 6)[0] == 2

    def test_two_features_that_meet_the_same_offset_report_both_lines(self) -> None:
        # left at 100 and right at 200: lines 104 and 204 are met by the same move
        offset, hit = snap_axis([100, 150, 200], [vertical(104), vertical(204), vertical(300)], 6)
        assert offset == 4 and hit == (vertical(104), vertical(204))

    def test_lines_that_the_move_does_not_reach_are_not_reported(self) -> None:
        offset, hit = snap_axis([100, 200], [vertical(104), vertical(205)], 6)
        assert offset == 4 and hit == (vertical(104),)

    def test_the_lines_reported_are_in_a_fixed_order(self) -> None:
        lines = [vertical(204, ELEMENT), vertical(104, GUIDE), vertical(204, GUIDE)]
        _, hit = snap_axis([100, 200], lines, 6)
        assert hit == (vertical(104, GUIDE), vertical(204, GUIDE), vertical(204, ELEMENT))

    def test_the_same_line_met_by_two_features_is_reported_once(self) -> None:
        assert snap_axis([100, 108], [vertical(104)], 6) == (-4, (vertical(104),))

    def test_fractional_positions(self) -> None:
        offset, hit = snap_axis([100.25], [vertical(104.75)], 5)
        assert offset == 4.5 and hit == (vertical(104.75),)

    def test_floating_point_noise_does_not_change_the_choice(self) -> None:
        near = 100 + 1e-12
        lines = [vertical(104 + 2e-12, ELEMENT), vertical(96, GUIDE)]
        assert snap_axis([near], lines, 6)[0] == pytest.approx(-4)  # the guide: they tie

    def test_the_lines_may_be_a_generator(self) -> None:
        assert snap_axis(iter([100]), (vertical(p) for p in (103,)), 6)[0] == 3


# --------------------------------------------------------------------------- #
# A box, the grid
# --------------------------------------------------------------------------- #
class TestSnapBox:
    def test_the_axes_are_independent(self) -> None:
        box = Box(100, 100, 50, 50)
        snap = snap_box(box, [vertical(103), horizontal(200)], 6)
        assert (snap.dx, snap.dy) == (3, 0.0)
        assert snap.lines == (vertical(103),)

    def test_both_axes_can_snap(self) -> None:
        snap = snap_box(Box(100, 100, 50, 50), [vertical(103), horizontal(97)], 6)
        assert (snap.dx, snap.dy) == (3, -3) and len(snap.lines) == 2

    def test_a_vertical_line_never_attracts_along_y(self) -> None:
        assert snap_box(Box(100, 100, 50, 50), [vertical(101)], 6).dy == 0.0
        assert snap_box(Box(100, 100, 50, 50), [horizontal(101)], 6).dx == 0.0

    def test_a_rect_is_a_box(self) -> None:
        assert snap_box(Rect(100, 100, 50, 50), [vertical(103)], 6).dx == 3

    def test_the_whole_snap_is_a_tuple(self) -> None:
        dx, dy, lines = snap_box(Box(0, 0, 10, 10), [], 6)
        assert (dx, dy, lines) == (0.0, 0.0, ())


class TestSnapEdges:
    """A box that is resized: only the edges that move are attracted."""

    def test_only_the_moving_edges_are_looked_at(self) -> None:
        # the right edge is at 797 and the bottom one at 300; the left edge (100) is not moving
        snap = snap_edges([797], [300], [vertical(100), vertical(800), horizontal(500)], 6)
        assert snap == Snap(3, 0.0, (vertical(800),))

    def test_no_edge_on_an_axis_no_snap_there(self) -> None:
        snap = snap_edges([], [300], [vertical(300), horizontal(302)], 6)
        assert snap == Snap(0.0, 2, (horizontal(302),))

    def test_nothing_near(self) -> None:
        assert snap_edges([10], [10], [vertical(500), horizontal(500)], 6) == Snap(0.0, 0.0, ())


class TestSnappedOrigin:
    def test_without_lines_it_is_the_grid(self) -> None:
        assert snapped_origin(Box(103, 207, 480, 90), [], 6, 10) == Placement(100, 210, ())
        assert snapped_origin(Box(104.9, 205.1, 20, 20), [], 6, 10) == Placement(100, 210, ())

    def test_without_lines_and_without_a_grid_it_is_the_nearest_pixel(self) -> None:
        assert snapped_origin(Box(103.4, 206.6, 20, 20), [], 6, None) == Placement(103, 207, ())
        assert snapped_origin(Box(103.5, 206.5, 20, 20), [], 6, None) == Placement(104, 207, ())

    def test_a_zero_grid_is_no_grid(self) -> None:
        assert snapped_origin(Box(103.4, 206.6, 20, 20), [], 6, 0) == Placement(103, 207, ())

    def test_a_line_wins_over_the_grid(self) -> None:
        placed = snapped_origin(Box(103, 207, 50, 50), [vertical(160)], 6, 10)
        assert placed.x == 100 and (placed.y, placed.lines) == (210, ())  # 160 is 57 away
        placed = snapped_origin(Box(157, 207, 50, 50), [vertical(160)], 6, 10)
        assert placed == Placement(160, 210, (vertical(160),))

    def test_the_grid_is_the_fallback_on_the_other_axis_only(self) -> None:
        placed = snapped_origin(Box(157, 203, 50, 50), [vertical(160)], 6, 10)
        assert (placed.x, placed.y) == (160, 200)

    def test_the_result_is_made_of_integers(self) -> None:
        placed = snapped_origin(Box(157.3, 203.8, 51, 51), [vertical(160.6)], 6, 10)
        assert type(placed.x) is int and type(placed.y) is int

    def test_the_right_edge_can_be_the_one_that_meets(self) -> None:
        # a box 90 wide whose right edge (at 297) meets the line 300: the corner goes to 210
        assert snapped_origin(Box(207, 0, 90, 10), [vertical(300)], 6, None).x == 210

    def test_the_centre_of_an_odd_box_meets_a_line_within_half_a_pixel(self) -> None:
        for width in (90, 91):
            placed = snapped_origin(Box(918.4, 0, width, 10), [vertical(960, FRAME)], 6, None)
            assert abs(placed.x + width / 2 - 960) <= 0.5
            assert placed.lines == (vertical(960, FRAME),)

    def test_a_line_on_a_half_pixel_is_met_within_half_a_pixel(self) -> None:
        placed = snapped_origin(Box(100, 0, 90, 10), [vertical(145.5)], 6, None)  # centre line
        assert abs(placed.x + 45 - 145.5) <= 0.5

    def test_a_box_already_on_a_line_stays(self) -> None:
        placed = snapped_origin(Box(160, 220, 480, 90), [vertical(160), horizontal(220)], 6, 10)
        assert placed == Placement(160, 220, (vertical(160), horizontal(220)))

    def test_a_rect_is_a_box_here_too(self) -> None:
        assert snapped_origin(Rect(103, 207, 480, 90), [], 6, 10).x == 100

    def test_the_tolerance_is_in_menu_pixels_so_the_zoom_is_the_callers(self) -> None:
        box = Box(10 + 8, 0, 50, 10)
        assert snapped_origin(box, [vertical(10)], 6 / 0.5, None).x == 10  # 12 px at zoom 0.5
        assert snapped_origin(box, [vertical(10)], 6 / 2.0, None).x == 18  # 3 px at zoom 2


class TestTouching:
    def test_the_lines_the_box_lies_on(self) -> None:
        box = Box(100, 100, 200, 100)  # x: 100, 200, 300 and y: 100, 150, 200
        lines = [vertical(100), vertical(200), vertical(250), horizontal(150), horizontal(151)]
        assert touching(box, lines) == (vertical(100), vertical(200), horizontal(150))

    def test_within_half_a_pixel(self) -> None:
        box = Box(100, 100, 200, 100)
        assert touching(box, [vertical(100.5)]) == (vertical(100.5),)
        assert touching(box, [vertical(100.6)]) == ()
        assert touching(box, [vertical(100.6)], 1) == (vertical(100.6),)
        assert touching(box, [vertical(100.5)], 0) == ()

    def test_a_line_only_touches_along_its_own_axis(self) -> None:
        assert touching(Box(100, 100, 10, 10), [horizontal(100)]) == (horizontal(100),)
        assert touching(Box(100, 0, 10, 10), [horizontal(100)]) == ()  # x is 100, not y

    def test_a_line_is_reported_once(self) -> None:
        box = Box(100, 100, 200, 100)
        assert touching(box, [vertical(100), vertical(100)]) == (vertical(100),)

    def test_none(self) -> None:
        assert touching(Box(0, 0, 10, 10), []) == ()


class TestTouchingEdges:
    """``touching`` for whatever features there are: the moving edges of a resized box."""

    def test_only_the_features_given_count(self) -> None:
        lines = [vertical(100), vertical(200), horizontal(50), horizontal(60)]
        assert touching_edges([200], [60], lines) == (vertical(200), horizontal(60))
        assert touching_edges([], [], lines) == ()

    def test_vertical_lines_are_met_by_the_xs_and_horizontal_ones_by_the_ys(self) -> None:
        assert touching_edges([100], [], [horizontal(100)]) == ()
        assert touching_edges([], [100], [vertical(100)]) == ()
        assert touching_edges([], [100], [horizontal(100)]) == (horizontal(100),)

    def test_within_half_a_pixel_by_default_and_the_epsilon_given(self) -> None:
        assert touching_edges([10], [], [vertical(10.5)]) == (vertical(10.5),)
        assert touching_edges([10], [], [vertical(10.6)]) == ()
        assert touching_edges([10], [], [vertical(10.6)], 1) == (vertical(10.6),)
        assert touching_edges([10], [], [vertical(10.5)], 0) == ()

    def test_is_what_touching_asks_of_a_box(self) -> None:
        box = Box(100, 100, 200, 100)
        lines = [vertical(100), vertical(200), vertical(300), horizontal(150), horizontal(1)]
        xs = (box.x, box.x + box.width / 2, box.x + box.width)
        ys = (box.y, box.y + box.height / 2, box.y + box.height)
        assert touching_edges(xs, ys, lines) == touching(box, lines)

    def test_a_line_is_reported_once_and_in_the_order_of_touching(self) -> None:
        lines = [
            horizontal(5, FRAME),
            vertical(9, SAFE),
            vertical(9, ELEMENT),
            vertical(9, ELEMENT),
        ]
        assert touching_edges([9, 9.2], [5], lines) == (
            vertical(9, ELEMENT),
            vertical(9, SAFE),
            horizontal(5, FRAME),
        )


# --------------------------------------------------------------------------- #
# Against a brute-force reading of the rules
# --------------------------------------------------------------------------- #
def test_random_boxes_move_by_no_more_than_the_tolerance_or_the_grid() -> None:
    generator = random.Random(2012)
    for _ in range(300):
        box = Box(
            generator.uniform(0, 1800),
            generator.uniform(0, 1000),
            generator.randint(1, 600),
            generator.randint(1, 400),
        )
        lines = [
            Line(
                generator.choice(("x", "y")),
                generator.choice((generator.randint(0, 1920), generator.uniform(0, 1920))),
                generator.choice(list(LineSource)),
            )
            for _ in range(generator.randint(0, 40))
        ]
        tolerance = generator.choice((0.0, 1.0, 3.0, 6.0, 12.0))
        grid = generator.choice((None, 5, 10, 20, 40))
        placed = snapped_origin(box, lines, tolerance, grid)
        for axis, origin, size, result in (
            ("x", box.x, box.width, placed.x),
            ("y", box.y, box.height, placed.y),
        ):
            features = (origin, origin + size / 2, origin + size)
            reach = [
                abs(line.position - feature)
                for line in lines
                if line.axis == axis
                for feature in features
            ]
            nearest = min(reach, default=None)
            if nearest is not None and nearest <= tolerance + 1e-9:
                # a line is near: the corner moved by what brings the nearest feature onto it
                assert abs(result - origin) <= nearest + 0.5 + 1e-9, (box, tolerance)
                assert any(line.axis == axis for line in placed.lines)
            else:
                # none is: the grid, or the nearest pixel
                step = grid or 1
                assert result == round(origin / step) * step or grid is None
                assert abs(result - origin) <= max(step / 2, 0.5) + 1e-9
                assert not any(line.axis == axis for line in placed.lines)
            assert isinstance(result, int)


def test_random_snaps_agree_with_a_search_of_every_feature_and_line() -> None:
    generator = random.Random(99)
    for _ in range(300):
        features = [generator.uniform(0, 500) for _ in range(generator.randint(1, 4))]
        lines = [
            Line("x", generator.uniform(0, 500), generator.choice(list(LineSource)))
            for _ in range(generator.randint(0, 30))
        ]
        tolerance = generator.choice((0.0, 2.0, 6.0, 25.0))
        offset, hit = snap_axis(features, lines, tolerance)
        within = [
            abs(line.position - feature)
            for feature in features
            for line in lines
            if abs(line.position - feature) <= tolerance
        ]
        if within:
            assert abs(offset) == pytest.approx(min(within), abs=1e-6)
            assert hit
            for line in hit:  # what is reported is really met
                assert any(abs(line.position - (f + offset)) < 1e-6 for f in features)
        else:
            assert (offset, hit) == (0.0, ())
