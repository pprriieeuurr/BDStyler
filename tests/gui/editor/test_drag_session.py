"""What a drag snaps to and how a selection moves as one box (``menu_editor/drag.py``), and the
snapping of the edges of a resize (``menu_editor/geometry.py``): the arithmetic alone, no scene.
"""

from __future__ import annotations

import dataclasses

import pytest
from PySide6.QtCore import QPointF, QRectF

from bdstyler.core.snapping import Box, Line, LineSource, safe_area_lines
from bdstyler.gui.menu_editor.drag import SNAP_PX, DragSession, Placed, Snapper, menu_lines
from bdstyler.gui.menu_editor.geometry import HandleAnchor, edge_lines, resized_rect
from bdstyler.models import Guide, GuideOrientation, Menu, MenuResolution, Rect, ShapeElement

FRAME = QRectF(0, 0, 1920, 1080)
ELEMENT, GUIDE, FRAME_LINE, SAFE = (
    LineSource.ELEMENT,
    LineSource.GUIDE,
    LineSource.FRAME,
    LineSource.SAFE_AREA,
)


def vertical(position: float, source: LineSource = ELEMENT) -> Line:
    return Line("x", position, source)


def horizontal(position: float, source: LineSource = ELEMENT) -> Line:
    return Line("y", position, source)


def snapper(
    *lines: Line, tolerance: float = 6.0, grid: float | None = 10, enabled: bool = True
) -> Snapper:
    return Snapper(tuple(lines), tolerance, grid, FRAME, enabled)


def shape(
    element_id: str, x: int, y: int, width: int, height: int, **fields: object
) -> ShapeElement:
    return ShapeElement(id=element_id, rect=Rect(x, y, width, height), **fields)  # type: ignore[arg-type]


def test_the_tolerance_is_six_pixels_of_the_screen() -> None:
    assert SNAP_PX == 6.0


# --------------------------------------------------------------------------- #
# The lines of a menu
# --------------------------------------------------------------------------- #
class TestMenuLines:
    @pytest.fixture
    def menu(self) -> Menu:
        return Menu(
            elements=[
                shape("a", 100, 100, 200, 100),
                shape("hidden", 700, 700, 50, 50, visible=False),
                shape("locked", 400, 400, 100, 100, locked=True),
                shape("mover", 800, 200, 60, 60),
            ],
            guides=[
                Guide(GuideOrientation.VERTICAL, 1000),
                Guide(GuideOrientation.HORIZONTAL, 540),
            ],
        )

    @staticmethod
    def positions(lines: list[Line], axis: str, source: LineSource) -> list[float]:
        return sorted(
            line.position for line in lines if line.axis == axis and line.source == source
        )

    def test_the_visible_elements_and_the_frame(self, menu: Menu) -> None:
        lines = menu_lines(menu)
        assert self.positions(lines, "x", ELEMENT) == [100, 200, 300, 400, 450, 500, 800, 830, 860]
        # a line that two elements share (200: the bottom of "a", the top of "mover") is given once
        assert self.positions(lines, "y", ELEMENT) == [100, 150, 200, 230, 260, 400, 450, 500]
        assert self.positions(lines, "x", FRAME_LINE) == [0, 960, 1920]
        assert self.positions(lines, "y", FRAME_LINE) == [0, 540, 1080]

    def test_a_hidden_element_attracts_nothing_and_a_locked_one_does(self, menu: Menu) -> None:
        xs = self.positions(menu_lines(menu), "x", ELEMENT)
        assert not {700, 725, 750} & set(xs)  # the hidden one
        assert {400, 450, 500} <= set(xs)  # the locked one

    def test_the_elements_that_move_attract_nothing(self, menu: Menu) -> None:
        xs = self.positions(menu_lines(menu, ["mover", "a"]), "x", ELEMENT)
        assert xs == [400, 450, 500]

    def test_no_safe_area_nor_guide_unless_asked(self, menu: Menu) -> None:
        sources = {line.source for line in menu_lines(menu)}
        assert sources == {ELEMENT, FRAME_LINE}

    def test_the_safe_areas_when_they_are_shown(self, menu: Menu) -> None:
        lines = menu_lines(menu, safe_area=True)
        assert {line for line in lines if line.source is SAFE} == set(safe_area_lines(1920, 1080))
        assert GUIDE not in {line.source for line in lines}

    def test_the_guides_when_they_are_shown(self, menu: Menu) -> None:
        lines = menu_lines(menu, guides=True)
        assert {line for line in lines if line.source is GUIDE} == {
            vertical(1000, GUIDE),
            horizontal(540, GUIDE),
        }
        assert SAFE not in {line.source for line in lines}

    def test_the_frame_is_that_of_the_resolution(self) -> None:
        lines = menu_lines(Menu(resolution=MenuResolution.HD_720))
        assert self.positions(lines, "x", FRAME_LINE) == [0, 640, 1280]
        assert self.positions(lines, "y", FRAME_LINE) == [0, 360, 720]

    def test_a_menu_without_elements_has_the_frame(self) -> None:
        assert {line.source for line in menu_lines(Menu())} == {FRAME_LINE}

    def test_a_guide_outside_the_frame_attracts_nothing(self) -> None:
        menu = Menu(guides=[Guide(GuideOrientation.VERTICAL, 5000)])
        assert GUIDE not in {line.source for line in menu_lines(menu, guides=True)}


# --------------------------------------------------------------------------- #
# Placing a box
# --------------------------------------------------------------------------- #
class TestSnapper:
    def test_without_a_line_in_reach_the_grid_decides(self) -> None:
        assert snapper().place(Box(103, 207, 100, 50)) == Placed(100, 210, ())
        assert snapper(grid=40).place(Box(103, 207, 100, 50)) == Placed(120, 200, ())

    def test_without_a_grid_the_nearest_pixel(self) -> None:
        assert snapper(grid=None).place(Box(103.4, 207.6, 100, 50)) == Placed(103, 208, ())

    def test_a_line_within_the_tolerance_wins_over_the_grid(self) -> None:
        line = vertical(203)
        placed = snapper(line).place(Box(207, 301, 100, 50))
        assert (placed.x, placed.y) == (203, 300)
        assert placed.lines == (line,)

    def test_the_right_edge_and_the_centre_attract_too(self) -> None:
        right = snapper(vertical(500)).place(Box(395, 0, 100, 50))  # right edge 495
        assert right.x == 400 and right.lines == (vertical(500),)
        centre = snapper(horizontal(300)).place(Box(0, 276, 100, 50))  # centre 301
        assert centre.y == 275 and centre.lines == (horizontal(300),)

    def test_the_tolerance_is_inclusive(self) -> None:
        line = vertical(203)
        assert snapper(line).place(Box(209, 0, 100, 50)).x == 203  # 6 away: attracted
        assert snapper(line).place(Box(209.01, 0, 100, 50)).x == 210  # a hair further: the grid

    def test_the_tolerance_is_the_one_given(self) -> None:
        line = vertical(203)
        assert snapper(line, tolerance=12).place(Box(215, 0, 100, 50)).x == 203
        assert snapper(line, tolerance=3).place(Box(207, 0, 100, 50)).x == 210

    def test_each_axis_snaps_on_its_own(self) -> None:
        placed = snapper(vertical(203)).place(Box(207, 304, 100, 50))
        assert (placed.x, placed.y) == (203, 300)

    def test_a_centre_between_two_pixels_is_met_to_half_a_pixel(self) -> None:
        line = vertical(500)
        placed = snapper(line).place(Box(449, 0, 101, 50))  # centre 499.5
        assert placed.x in (449, 450) and placed.lines == (line,)

    def test_not_enabled_the_box_keeps_its_exact_place(self) -> None:
        off = snapper(vertical(203), enabled=False)
        assert off.place(Box(207.3, 11.7, 100, 50)) == Placed(207.3, 11.7, ())

    def test_it_stays_inside_the_frame_enabled_or_not(self) -> None:
        for enabled in (True, False):
            placed = snapper(enabled=enabled).place(Box(5000, -40, 100, 50))
            assert (placed.x, placed.y) == (1820, 0)
            placed = snapper(enabled=enabled).place(Box(-30, 5000, 100, 50))
            assert (placed.x, placed.y) == (0, 1030)

    def test_a_box_wider_than_the_frame_sits_at_its_left_edge(self) -> None:
        placed = snapper().place(Box(50, 10, 2000, 1200))
        assert (placed.x, placed.y) == (0, 0)

    def test_the_lines_the_clamping_takes_the_box_off_are_dropped(self) -> None:
        beyond = vertical(1930)  # drawn nowhere in the frame, but near the box
        placed = snapper(beyond, vertical(1920, FRAME_LINE)).place(Box(1925, 100, 100, 50))
        assert placed.x == 1820
        assert placed.lines == ()

    def test_the_lines_it_still_lies_on_after_the_clamping_are_kept(self) -> None:
        frame = vertical(1920, FRAME_LINE)
        placed = snapper(frame).place(Box(1815, 0, 100, 50))  # its right edge, 1915, snaps
        assert placed.x == 1820 and placed.lines == (frame,)

    def test_the_coordinates_are_whole_pixels_when_enabled(self) -> None:
        placed = snapper(vertical(11.5), horizontal(20.5)).place(Box(12, 19, 10, 10))
        assert isinstance(placed.x, int) and isinstance(placed.y, int)

    def test_it_is_a_value(self) -> None:
        one = snapper(vertical(1))
        with pytest.raises(dataclasses.FrozenInstanceError):
            one.tolerance = 1.0  # type: ignore[misc]
        assert one == snapper(vertical(1))


# --------------------------------------------------------------------------- #
# The drag of a selection
# --------------------------------------------------------------------------- #
def session(
    starts: dict[str, QRectF], press: tuple[float, float] = (0, 0), *lines: Line, **options: object
) -> DragSession:
    return DragSession(starts, QPointF(*press), snapper(*lines, **options))  # type: ignore[arg-type]


class TestDragSession:
    def test_it_starts_where_it_is(self) -> None:
        drag = session({"a": QRectF(100, 100, 200, 100)})
        assert drag.delta == QPointF(0, 0) and drag.hit_lines == ()
        assert drag.position("a") == QPointF(100, 100)

    def test_a_drag_needs_something_to_move(self) -> None:
        with pytest.raises(ValueError):
            session({})

    def test_it_knows_who_moves(self) -> None:
        drag = session({"a": QRectF(0, 0, 10, 10), "b": QRectF(50, 0, 10, 10)})
        assert "a" in drag and "b" in drag and "c" not in drag

    def test_every_member_moves_by_the_same_offset(self) -> None:
        drag = session(
            {"a": QRectF(100, 100, 200, 100), "b": QRectF(500, 300, 100, 50)}, (150, 150)
        )
        drag.moved(QPointF(190, 177))  # the mouse moved by (40, 27): the grid makes it (40, 30)
        assert drag.delta == QPointF(40, 30)
        assert drag.position("a") == QPointF(140, 130)
        assert drag.position("b") == QPointF(540, 330)

    def test_members_off_the_grid_keep_their_layout(self) -> None:
        a, b = QRectF(103, 107, 100, 50), QRectF(205, 154, 100, 50)
        drag = session({"a": a, "b": b}, (150, 150))
        drag.moved(QPointF(150, 150))  # no move: the box (at 103, 107) goes to the grid
        assert drag.delta == QPointF(-3, 3)
        assert drag.position("a") == QPointF(100, 110)
        assert drag.position("b") - drag.position("a") == b.topLeft() - a.topLeft()

    def test_the_box_snaps_once_to_a_line_and_all_follow(self) -> None:
        line = vertical(600)
        drag = session(
            {"a": QRectF(100, 100, 200, 100), "b": QRectF(300, 100, 200, 100)},
            (0, 0),
            line,
        )
        drag.moved(QPointF(95, 0))  # the box (100 to 500) would end at 595: the line is at 600
        assert drag.delta.x() == 100
        assert drag.position("a").x() == 200 and drag.position("b").x() == 400
        assert drag.hit_lines == (line,)

    def test_only_the_edges_of_the_box_attract_not_those_of_each_member(self) -> None:
        # the box is 100 to 600 (centre 350): the right edge of "a", at 200, is inside it
        drag = session(
            {"a": QRectF(100, 100, 100, 100), "b": QRectF(500, 100, 100, 100)},
            (0, 0),
            vertical(205),
        )
        drag.moved(QPointF(0, 0))
        assert drag.hit_lines == () and drag.delta.x() == 0

    def test_the_whole_box_stays_in_the_frame_and_the_layout_with_it(self) -> None:
        drag = session({"a": QRectF(1700, 100, 100, 50), "b": QRectF(1800, 300, 100, 50)})
        drag.moved(QPointF(500, 0))
        assert drag.delta.x() == 20  # the box (1700 to 1900) goes to 1720 to 1920
        assert drag.position("a").x() == 1720 and drag.position("b").x() == 1820

    def test_a_member_alone_may_stand_where_the_box_could_not(self) -> None:
        drag = session({"a": QRectF(100, 100, 100, 50), "b": QRectF(1700, 100, 100, 50)})
        drag.moved(QPointF(-500, -500))  # the box starts at 100: it goes to 0, 0
        assert drag.delta == QPointF(-100, -100)
        assert drag.position("b") == QPointF(1600, 0)

    def test_the_lines_met_are_those_of_the_box_where_it_is(self) -> None:
        drag = session({"a": QRectF(100, 100, 100, 50)}, (0, 0), horizontal(300))
        drag.moved(QPointF(0, 146))  # top 246, centre 271, bottom 296: 4 from 300
        assert drag.hit_lines == (horizontal(300),)
        assert drag.position("a").y() == 250
        drag.moved(QPointF(0, 80))  # 20 or more from any line: the grid only
        assert drag.hit_lines == ()

    def test_it_follows_the_mouse_back_and_forth(self) -> None:
        drag = session({"a": QRectF(100, 100, 100, 50)}, (0, 0))
        drag.moved(QPointF(200, 0))
        drag.moved(QPointF(40, 0))
        assert drag.delta == QPointF(40, 0)

    def test_the_rectangles_given_are_copied(self) -> None:
        start = QRectF(100, 100, 100, 50)
        drag = session({"a": start})
        start.moveTo(900, 900)
        assert drag.position("a") == QPointF(100, 100)

    def test_an_unknown_member_has_no_place(self) -> None:
        with pytest.raises(KeyError):
            session({"a": QRectF(0, 0, 10, 10)}).position("b")

    def test_not_snapping_the_offset_is_the_mouse_s(self) -> None:
        drag = session({"a": QRectF(100, 100, 100, 50)}, (10, 10), enabled=False)
        drag.moved(QPointF(13.4, 17.7))
        assert drag.delta.x() == pytest.approx(3.4) and drag.delta.y() == pytest.approx(7.7)
        assert drag.hit_lines == ()

    def test_released_the_offset_goes_to_whole_pixels_halves_going_up(self) -> None:
        drag = session(
            {"a": QRectF(101, 101, 101, 51), "b": QRectF(400, 300, 100, 100)}, enabled=False
        )
        drag.moved(QPointF(1.5, -2.5))
        drag.released()  # the same for both, whatever their edges: their places rounded once
        assert drag.position("a") == QPointF(103, 99) and drag.position("b") == QPointF(402, 298)

    def test_released_a_member_half_a_pixel_off_lands_on_whole_pixels(self) -> None:
        # where a drag whose release was lost left it: the next drag puts it back on whole pixels
        drag = session({"a": QRectF(160.5, 400, 481, 91)}, enabled=False)
        drag.moved(QPointF(1, 0))
        assert drag.position("a") == QPointF(161.5, 400)  # the live preview, to the half pixel
        drag.released()
        assert drag.position("a") == QPointF(162, 400)

    def test_released_without_a_move_a_member_stays_where_it_started(self) -> None:
        drag = session({"a": QRectF(160.5, 400, 481, 91)}, enabled=False)
        drag.released()  # a click: nothing is rounded, the scene puts it back onto its model
        assert drag.position("a") == QPointF(160.5, 400)


# --------------------------------------------------------------------------- #
# The edges of a resize
# --------------------------------------------------------------------------- #
class TestResizeSnapping:
    START = QRectF(100, 100, 200, 100)  # 100 to 300, 100 to 200
    BOUNDS = QRectF(0, 0, 1920, 1080)

    def resize(self, anchor: HandleAnchor, dx: float, dy: float, **options: object) -> QRectF:
        return resized_rect(
            self.START,
            anchor,
            QPointF(dx, dy),
            bounds=self.BOUNDS,
            **options,  # type: ignore[arg-type]
        )

    def test_a_moving_edge_snaps_to_a_line_within_the_tolerance(self) -> None:
        rect = self.resize(HandleAnchor.E, 157, 0, lines=[vertical(460)], tolerance=6)
        assert rect.right() == 460 and rect.left() == 100  # the other edge stays

    def test_the_line_itself_not_a_sum_with_a_rounding_error(self) -> None:
        rect = self.resize(HandleAnchor.E, 0.1 + 0.2, 0, lines=[vertical(300.3)], tolerance=6)
        assert rect.right() == 300.3

    def test_a_line_out_of_reach_leaves_the_grid_to_decide(self) -> None:
        rect = self.resize(HandleAnchor.E, 157, 0, grid=10, lines=[vertical(470)], tolerance=6)
        assert rect.right() == 460

    def test_the_line_wins_over_the_grid(self) -> None:
        rect = self.resize(HandleAnchor.E, 157, 0, grid=10, lines=[vertical(463)], tolerance=6)
        assert rect.right() == 463

    def test_the_tolerance_is_inclusive(self) -> None:
        line = [vertical(470)]
        assert self.resize(HandleAnchor.E, 164, 0, lines=line, tolerance=6).right() == 470
        assert self.resize(HandleAnchor.E, 164, 0, lines=line, tolerance=5.9).right() == 464

    def test_the_nearest_of_two_lines_wins(self) -> None:
        lines = [vertical(458), vertical(465)]
        assert self.resize(HandleAnchor.E, 160, 0, lines=lines, tolerance=6).right() == 458
        assert self.resize(HandleAnchor.E, 163, 0, lines=lines, tolerance=6).right() == 465

    def test_a_handle_of_a_corner_snaps_both_edges(self) -> None:
        lines = [vertical(458), horizontal(547)]
        rect = self.resize(HandleAnchor.SE, 160, 345, lines=lines, tolerance=6)
        assert (rect.right(), rect.bottom()) == (458, 547)
        assert (rect.left(), rect.top()) == (100, 100)

    def test_the_left_and_top_edges_snap_too(self) -> None:
        lines = [vertical(48), horizontal(31)]
        rect = self.resize(HandleAnchor.NW, -50, -67, lines=lines, tolerance=6)
        assert (rect.left(), rect.top()) == (48, 31)
        assert (rect.right(), rect.bottom()) == (300, 200)

    def test_a_handle_on_a_side_looks_at_its_own_axis_only(self) -> None:
        lines = [vertical(458), horizontal(147)]
        rect = self.resize(HandleAnchor.N, 160, 45, lines=lines, tolerance=6)
        assert rect.left() == 100 and rect.right() == 300  # x untouched: it is a N handle
        assert rect.top() == 147

    def test_the_minimum_size_wins_over_a_line(self) -> None:
        rect = self.resize(HandleAnchor.E, -190, 0, lines=[vertical(105)], tolerance=6, min_size=16)
        assert rect.width() == 16 and rect.left() == 100

    def test_the_frame_wins_over_a_line_beyond_it(self) -> None:
        start = QRectF(1700, 100, 100, 50)
        rect = resized_rect(
            start,
            HandleAnchor.E,
            QPointF(123, 0),  # the edge at 1923, 2 from the line, which is beyond the frame
            bounds=self.BOUNDS,
            lines=[vertical(1925)],
            tolerance=6,
        )
        assert rect.right() == 1920

    def test_no_lines_is_what_it_always_was(self) -> None:
        for anchor in HandleAnchor:
            plain = self.resize(anchor, 13, 99, grid=10)
            assert plain == self.resize(anchor, 13, 99, grid=10, lines=(), tolerance=6)
            assert plain == self.resize(anchor, 13, 99, grid=10, lines=[vertical(7)], tolerance=0)

    def test_lines_without_a_tolerance_attract_nothing(self) -> None:
        rect = self.resize(HandleAnchor.E, 157, 0, lines=[vertical(461)])
        assert rect.right() == 457


class TestEdgeLines:
    RECT = QRectF(100, 100, 200, 100)  # 100 to 300, 100 to 200

    def test_the_lines_the_moving_edges_lie_on(self) -> None:
        lines = [vertical(300), vertical(100), horizontal(200), horizontal(100)]
        assert edge_lines(self.RECT, HandleAnchor.E, lines) == (vertical(300),)
        assert edge_lines(self.RECT, HandleAnchor.W, lines) == (vertical(100),)
        assert edge_lines(self.RECT, HandleAnchor.S, lines) == (horizontal(200),)
        assert edge_lines(self.RECT, HandleAnchor.N, lines) == (horizontal(100),)

    def test_a_corner_looks_along_both_axes(self) -> None:
        lines = [vertical(300), horizontal(200), vertical(100)]
        assert edge_lines(self.RECT, HandleAnchor.SE, lines) == (vertical(300), horizontal(200))

    def test_the_edges_that_stay_and_the_centre_count_for_nothing(self) -> None:
        assert edge_lines(self.RECT, HandleAnchor.E, [vertical(100), vertical(200)]) == ()

    def test_within_half_a_pixel(self) -> None:
        assert edge_lines(self.RECT, HandleAnchor.E, [vertical(300.4)]) == (vertical(300.4),)
        assert edge_lines(self.RECT, HandleAnchor.E, [vertical(301)]) == ()
