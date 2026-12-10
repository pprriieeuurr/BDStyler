"""A dragged element snaps to what is on the menu (``MenuScene.constrain_position`` and the drag
of the real mouse): the other elements, the frame, the safe areas and the guides when they are
shown, within six pixels of the screen, else the grid; pink lines show what was met.

The menu of these tests is small and its lines are far from one another, so that each test knows
which line attracts. ``scene_at_100`` is at the zoom of 100 % (six pixels of the menu are six
pixels of the screen); ``scene`` is at the zoom of ``editor_view`` (12 pixels of the menu), where
the real mouse is.
"""

from __future__ import annotations

from collections.abc import Iterable

import pytest
from PySide6.QtCore import QPointF
from PySide6.QtWidgets import QApplication

from bdstyler.core.snapping import Line, LineSource
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.menu_editor.drag import SNAP_PX, Snapper
from bdstyler.gui.menu_editor.scene import MenuScene
from bdstyler.gui.menu_editor.view import MenuView
from bdstyler.models import Guide, GuideOrientation, Project, Rect, ShapeElement

from .conftest import ZOOM, Mouse
from .editor_support import rect_of
from .snap_support import EMPTY_ROW, pink_columns, render

ELEMENT, FRAME = LineSource.ELEMENT, LineSource.FRAME

#: "mover" is 120 × 60: its left, centre and right are 0, 60 and 120 from its corner; its top,
#: centre and bottom 0, 30 and 60. "ref" has lines at x 203, 253, 303 and y 301, 326, 351.
MOVER_WIDTH = 120
MOVER_HEIGHT = 60


@pytest.fixture
def snap_project(sample_project: Project) -> Project:
    """The sample project whose main menu holds five elements, a guide of each direction."""
    menu = sample_project.menus[0]
    menu.default_button_id = None
    menu.elements = [
        ShapeElement(id="ref", rect=Rect(203, 301, 100, 50)),
        ShapeElement(id="mover", rect=Rect(800, 600, MOVER_WIDTH, MOVER_HEIGHT)),
        ShapeElement(id="ghost", rect=Rect(1003, 700, 100, 50), visible=False),
        ShapeElement(id="anchor", rect=Rect(1303, 800, 100, 50), locked=True),
        ShapeElement(id="odd", rect=Rect(1100, 100, 101, 51)),
    ]
    menu.guides = [
        Guide(GuideOrientation.VERTICAL, 1603),
        Guide(GuideOrientation.HORIZONTAL, 903),
    ]
    return sample_project


@pytest.fixture
def scene(snap_project: Project, editor_view: MenuView) -> MenuScene:
    return editor_view.menu_scene


@pytest.fixture
def scene_at_100(scene: MenuScene, editor_view: MenuView) -> MenuScene:
    editor_view.set_zoom(1.0)
    return scene


def placed(scene: MenuScene, x: float, y: float, element_id: str = "mover") -> tuple[float, float]:
    """Where ``element_id`` goes when it is dragged to ``x``, ``y``."""
    item = scene.item_for(element_id)
    assert item is not None
    where = scene.constrain_position(item, QPointF(x, y))
    return where.x(), where.y()


# --------------------------------------------------------------------------- #
# Where an element goes
# --------------------------------------------------------------------------- #
class TestSnapToElements:
    def test_the_left_edge_goes_to_the_left_edge_of_another(self, scene_at_100: MenuScene) -> None:
        assert placed(scene_at_100, 207, 600) == (203, 600)  # the grid says 210

    def test_the_right_edge_goes_to_a_right_edge(self, scene_at_100: MenuScene) -> None:
        assert placed(scene_at_100, 181, 600) == (183, 600)  # its right edge, 301, goes to 303

    def test_the_centre_goes_to_a_centre(self, scene_at_100: MenuScene) -> None:
        assert placed(scene_at_100, 190, 600) == (193, 600)  # 250 goes to 253

    def test_the_left_edge_goes_to_a_right_edge(self, scene_at_100: MenuScene) -> None:
        assert placed(scene_at_100, 299, 600) == (303, 600)

    def test_top_centre_and_bottom_attract_along_the_other_axis(
        self, scene_at_100: MenuScene
    ) -> None:
        assert placed(scene_at_100, 700, 303) == (700, 301)  # the top goes to 301
        assert placed(scene_at_100, 700, 298) == (700, 296)  # the centre, 328, goes to 326
        assert placed(scene_at_100, 700, 290) == (700, 351 - MOVER_HEIGHT)  # the bottom, 350

    def test_both_axes_snap_at_once_and_on_their_own(self, scene_at_100: MenuScene) -> None:
        assert placed(scene_at_100, 207, 303) == (203, 301)
        assert placed(scene_at_100, 207, 450) == (203, 450)  # no line in y: the grid
        assert placed(scene_at_100, 700, 303) == (700, 301)

    def test_the_nearest_line_wins(self, scene_at_100: MenuScene) -> None:
        # the left edge is 6 from 203, the centre (257) only 4 from 253
        assert placed(scene_at_100, 197, 600) == (193, 600)

    def test_a_line_at_exactly_the_tolerance_attracts_and_a_little_further_does_not(
        self, scene_at_100: MenuScene
    ) -> None:
        assert placed(scene_at_100, 209, 600) == (203, 600)
        assert placed(scene_at_100, 209.5, 600) == (210, 600)  # the grid

    def test_its_own_lines_attract_nothing(self, scene_at_100: MenuScene) -> None:
        # it is at x = 800: were its own lines targets, 806 would stay at 800
        assert placed(scene_at_100, 806, 600) == (810, 600)

    def test_a_hidden_element_attracts_nothing(self, scene_at_100: MenuScene) -> None:
        assert placed(scene_at_100, 1006, 600) == (1010, 600)  # "ghost" has a line at 1003

    def test_a_locked_element_attracts(self, scene_at_100: MenuScene) -> None:
        assert placed(scene_at_100, 1306, 600) == (1303, 600)  # "anchor", locked, at 1303

    def test_the_frame_attracts(self, scene_at_100: MenuScene) -> None:
        assert placed(scene_at_100, 894, 600) == (900, 600)  # its centre, 954, goes to 960
        assert placed(scene_at_100, 700, 515) == (700, 510)  # the centre, 545, goes to 540

    def test_a_centre_between_two_pixels_is_met_to_half_a_pixel(
        self, scene_at_100: MenuScene
    ) -> None:
        x, _ = placed(scene_at_100, 1094, 600)  # "odd" is 101 wide: its centre is at 1150.5
        assert abs(x + MOVER_WIDTH / 2 - 1150.5) <= 0.5
        assert x == int(x)

    def test_the_result_is_in_whole_pixels(self, scene_at_100: MenuScene) -> None:
        x, y = placed(scene_at_100, 207.4, 303.4)
        assert (x, y) == (203, 301)

    def test_the_frame_is_kept_whatever_the_lines(self, scene_at_100: MenuScene) -> None:
        assert placed(scene_at_100, 5000, -40) == (1920 - MOVER_WIDTH, 0)
        assert placed(scene_at_100, -40, 5000) == (0, 1080 - MOVER_HEIGHT)


class TestSafeAreasAndGuides:
    def test_the_safe_areas_attract_only_while_they_are_shown(
        self, scene_at_100: MenuScene
    ) -> None:
        assert placed(scene_at_100, 70, 600) == (70, 600)
        scene_at_100.set_show_safe_area(True)
        assert placed(scene_at_100, 70, 600) == (67, 600)  # 3.5 % of 1920 is 67.2
        assert placed(scene_at_100, 99, 600) == (96, 600)  # 5 % is 96
        scene_at_100.set_show_safe_area(False)
        assert placed(scene_at_100, 70, 600) == (70, 600)

    def test_the_safe_areas_of_the_far_side_and_of_the_other_axis(
        self, scene_at_100: MenuScene
    ) -> None:
        scene_at_100.set_show_safe_area(True)
        assert placed(scene_at_100, 700, 36) == (700, 38)  # 3.5 % of 1080 is 37.8
        # the right edge, 1824 + 3 = 1827, goes to the line of the title area at 1824
        assert placed(scene_at_100, 1707, 600) == (1824 - MOVER_WIDTH, 600)

    def test_the_guides_attract_only_while_they_are_shown(self, scene_at_100: MenuScene) -> None:
        assert placed(scene_at_100, 1606, 600) == (1610, 600)
        assert placed(scene_at_100, 700, 906) == (700, 910)
        scene_at_100.show_guides = True
        assert placed(scene_at_100, 1606, 600) == (1603, 600)
        assert placed(scene_at_100, 700, 906) == (700, 903)
        scene_at_100.show_guides = False
        assert placed(scene_at_100, 1606, 600) == (1610, 600)


class TestSnapping:
    def test_it_can_be_turned_off(self, scene_at_100: MenuScene) -> None:
        scene_at_100.set_snap(False)
        assert placed(scene_at_100, 207.3, 600.7) == (207.3, 600.7)  # no line, no grid
        assert placed(scene_at_100, 5000, -40) == (1800, 0)  # the frame still holds it

    def test_the_grid_step_is_the_fallback(self, scene_at_100: MenuScene) -> None:
        # the box is 826 to 946 and 613 to 673: no line within six pixels
        assert placed(scene_at_100, 826, 613) == (830, 610)
        scene_at_100.set_grid_size(40)
        assert placed(scene_at_100, 826, 613) == (840, 600)
        scene_at_100.set_grid_size(5)
        assert placed(scene_at_100, 826, 613) == (825, 615)

    def test_a_line_wins_over_the_grid_whatever_its_step(self, scene_at_100: MenuScene) -> None:
        for step in (5, 10, 20, 40):
            scene_at_100.set_grid_size(step)
            assert placed(scene_at_100, 207, 600) == (203, 600)

    def test_the_grid_step_is_kept_by_the_scene_and_off_means_no_grid(
        self, scene: MenuScene
    ) -> None:
        scene.set_grid_size(40)
        assert scene.grid_size == 40 and scene.snap_grid() == 40.0
        scene.set_snap(False)
        assert scene.snap_grid() is None


class TestGridPainting:
    @pytest.mark.parametrize("step", [10, 20, 40])
    def test_the_lines_of_the_grid_are_drawn_at_its_step(self, scene: MenuScene, step: int) -> None:
        scene.set_show_grid(True)
        scene.set_grid_size(step)
        image = render(scene)
        row = EMPTY_ROW + 3  # not a line of the grid itself
        background = image.pixelColor(5, row)
        columns = {x for x in range(1, 1920) if image.pixelColor(x, row) != background}
        assert columns == set(range(step, 1920, step))

    def test_the_grid_follows_the_step_chosen_later(self, scene: MenuScene) -> None:
        scene.set_show_grid(True)
        scene.set_grid_size(40)
        before = render(scene)
        scene.set_grid_size(20)
        after = render(scene)
        assert before != after


class TestTolerance:
    @pytest.mark.parametrize("zoom", [0.25, 0.5, 1.0, 2.0, 4.0])
    def test_six_pixels_of_the_screen_whatever_the_zoom(
        self, scene: MenuScene, editor_view: MenuView, zoom: float
    ) -> None:
        editor_view.set_zoom(zoom)
        assert scene.snap_tolerance() == pytest.approx(SNAP_PX / zoom)
        assert scene.snapper(["mover"]).tolerance == pytest.approx(SNAP_PX / zoom)

    def test_without_a_view_it_is_six_pixels_of_the_menu(
        self, qapp: QApplication, doc: ProjectDocument, snap_project: Project
    ) -> None:
        bare = MenuScene(doc, doc.project.menus[0].id)
        try:
            assert bare.views() == []
            assert bare.snap_tolerance() == SNAP_PX
        finally:
            bare.dispose()

    def test_a_line_that_attracts_at_one_zoom_not_at_another(
        self, scene: MenuScene, editor_view: MenuView
    ) -> None:
        editor_view.set_zoom(ZOOM)  # 12 pixels of the menu
        assert placed(scene, 215, 600) == (203, 600)
        editor_view.set_zoom(2.0)  # 3 pixels of the menu
        assert placed(scene, 215, 600) == (220, 600)
        assert placed(scene, 207, 600) == (210, 600)
        assert placed(scene, 205, 600) == (203, 600)


class TestSnapper:
    def test_the_lines_leave_out_those_of_the_elements_that_move(self, scene: MenuScene) -> None:
        everyone = scene.snapper().lines
        assert Line("x", 800, ELEMENT) in everyone
        others = scene.snapper(["mover"]).lines
        assert Line("x", 800, ELEMENT) not in others
        assert Line("x", 203, ELEMENT) in others

    def test_the_frame_is_a_target_and_the_range_of_the_element(self, scene: MenuScene) -> None:
        snapper = scene.snapper(["mover"])
        assert {Line("x", 0, FRAME), Line("x", 960, FRAME), Line("x", 1920, FRAME)} <= set(
            snapper.lines
        )
        assert snapper.frame == scene.sceneRect()

    def test_what_is_shown_is_what_attracts(self, scene: MenuScene) -> None:
        sources = {line.source for line in scene.snapper().lines}
        assert sources == {ELEMENT, FRAME}
        scene.set_show_safe_area(True)
        scene.show_guides = True
        sources = {line.source for line in scene.snapper().lines}
        assert sources == {ELEMENT, FRAME, LineSource.SAFE_AREA, LineSource.GUIDE}

    def test_the_grid_and_the_state_of_the_snapping(self, scene: MenuScene) -> None:
        assert scene.snapper().grid == 10.0 and scene.snapper().enabled
        scene.set_snap(False)
        off = scene.snapper()
        assert not off.enabled and off.lines == () and off.grid is None
        assert off.frame == scene.sceneRect()  # it still holds the element in the frame


# --------------------------------------------------------------------------- #
# The real mouse
# --------------------------------------------------------------------------- #
class TestMouse:
    def test_the_element_lands_on_the_line_in_one_undo_step(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        before = rect_of(doc, "mover")
        mouse.drag("mover", -297, 0)  # 594 pixels of the menu: its left edge, at 206, is 3 off
        assert rect_of(doc, "mover") == Rect(203, 600, MOVER_WIDTH, MOVER_HEIGHT)
        assert doc.undo_stack.count() == 1
        doc.undo_stack.undo()
        assert rect_of(doc, "mover") == before

    def test_without_a_line_in_reach_it_stays_on_the_grid(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        mouse.drag("mover", 31, 0)  # 62 pixels of the menu: 862, the grid says 860
        assert rect_of(doc, "mover") == Rect(860, 600, MOVER_WIDTH, MOVER_HEIGHT)

    def test_the_lines_met_are_pink_until_the_mouse_is_released(
        self, scene: MenuScene, mouse: Mouse
    ) -> None:
        mouse.press("mover")
        assert scene.hit_lines == () and pink_columns(scene) == set()
        mouse.move(-100, 0)  # at 600: nothing near
        assert scene.hit_lines == ()
        mouse.move(-197, 0)  # at 206: the left edge is on the line at 203 once snapped
        assert scene.hit_lines == (Line("x", 203, ELEMENT),)
        columns = pink_columns(scene)
        assert columns and all(abs(column - 203) <= 1 for column in columns)
        mouse.move(100, 0)  # away again
        assert scene.hit_lines == () and pink_columns(scene) == set()
        mouse.move(-100, 0)
        assert scene.hit_lines == (Line("x", 203, ELEMENT),)
        mouse.release()
        assert scene.hit_lines == () and pink_columns(scene) == set()

    def test_a_line_on_each_axis_shows_both(self, scene: MenuScene, mouse: Mouse) -> None:
        mouse.press("mover")
        mouse.move(-297, -150)  # (206, 300): the left edge near 203, the top near 301
        assert set(scene.hit_lines) == {Line("x", 203, ELEMENT), Line("y", 301, ELEMENT)}
        mouse.release()

    def test_pushed_beyond_the_frame_the_element_stops_on_its_edge(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        mouse.press("mover")
        mouse.move(540, 0)  # 1080 pixels of the menu to the right: it stops at the edge
        assert scene.hit_lines == ()  # no line attracted it: the frame only stopped it
        mouse.release()
        assert rect_of(doc, "mover").right == 1920

    def test_without_snapping_the_drag_is_free_and_shows_nothing(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        scene.set_snap(False)
        mouse.press("mover")
        mouse.move(-149, 0)
        mouse.move(-148, 0)
        assert scene.hit_lines == ()
        mouse.release()
        assert rect_of(doc, "mover") == Rect(206, 600, MOVER_WIDTH, MOVER_HEIGHT)

    def test_a_locked_element_stays_where_it_is(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        before = rect_of(doc, "anchor")
        mouse.press("anchor")
        mouse.move(20, 20)
        assert scene.hit_lines == ()
        mouse.release()
        assert rect_of(doc, "anchor") == before
        assert doc.undo_stack.count() == 0

    def test_a_click_without_a_move_changes_nothing(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        mouse.click("mover")
        assert rect_of(doc, "mover") == Rect(800, 600, MOVER_WIDTH, MOVER_HEIGHT)
        assert doc.undo_stack.count() == 0 and scene.hit_lines == ()
        assert scene.selected_ids() == ["mover"]

    def test_the_lines_are_worked_out_once_at_the_press_not_at_each_move(
        self, scene: MenuScene, mouse: Mouse, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """A menu may hold thousands of elements: they are not read again at each move."""
        built = scene.snapper
        calls: list[object] = []

        def watching(exclude_ids: Iterable[str] = ()) -> Snapper:
            calls.append(exclude_ids)
            return built(exclude_ids)

        monkeypatch.setattr(scene, "snapper", watching)
        mouse.press("mover")
        assert len(calls) == 1
        mouse.move(-100, 0)
        mouse.move(-100, 0)
        mouse.move(-97, 0)
        mouse.release()
        assert len(calls) == 1
