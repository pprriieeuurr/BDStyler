"""The mouse on the guides of a menu: dragging one out of a ruler, moving it, taking it off.

The view of these tests is at ``ZOOM`` (a pixel of the screen for two of the menu) with its
rulers: the menu is at 59, 69 of its viewport, so that the places of the menu with even coordinates
are on a pixel of the screen. The mouse is the real one (``GuideMouse``), sent to the ruler or the
view where the gesture begins.
"""

from __future__ import annotations

import pytest
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from bdstyler.gui import guide_ops
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.menu_editor.items import HandleAnchor
from bdstyler.gui.menu_editor.view import MenuView
from bdstyler.models import Guide, GuideOrientation

from .guide_support import NO_KEYS, GuideMouse, guide_columns, guide_rows

HORIZONTAL, VERTICAL = GuideOrientation.HORIZONTAL, GuideOrientation.VERTICAL
#: Menu pixels of the sample menu where nothing is: no element, no guide, ten pixels from the grid.
FREE = (1000, 500)


@pytest.fixture
def guide_mouse(ruled_view: MenuView) -> GuideMouse:
    return GuideMouse(ruled_view)


@pytest.fixture
def menu_id(doc: ProjectDocument) -> str:
    return doc.project.menus[0].id


def guides_of(doc: ProjectDocument) -> list[Guide]:
    return list(doc.project.menus[0].guides)


def steps(doc: ProjectDocument) -> int:
    return doc.undo_stack.count()


# --------------------------------------------------------------------------- #
# Making a guide
# --------------------------------------------------------------------------- #
class TestMaking:
    def test_a_guide_dragged_out_of_the_top_ruler_is_horizontal(
        self, doc: ProjectDocument, guide_mouse: GuideMouse
    ) -> None:
        guide_mouse.drag_out(HORIZONTAL, guide_mouse.at(1000, 500))
        assert guides_of(doc) == [Guide(HORIZONTAL, 500)]

    def test_a_guide_dragged_out_of_the_left_ruler_is_vertical(
        self, doc: ProjectDocument, guide_mouse: GuideMouse
    ) -> None:
        guide_mouse.drag_out(VERTICAL, guide_mouse.at(800, 300), along=200)
        assert guides_of(doc) == [Guide(VERTICAL, 800)]

    def test_it_is_one_undo_step_that_undoes_and_redoes(
        self, doc: ProjectDocument, guide_mouse: GuideMouse
    ) -> None:
        before = steps(doc)
        guide_mouse.drag_out(HORIZONTAL, guide_mouse.at(*FREE))
        assert steps(doc) == before + 1
        assert doc.undo_stack.undoText() == "Ajouter un repère"
        doc.undo_stack.undo()
        assert guides_of(doc) == []
        doc.undo_stack.redo()
        assert guides_of(doc) == [Guide(HORIZONTAL, 500)]

    def test_it_goes_to_the_grid_when_snapping_is_on(
        self, doc: ProjectDocument, guide_mouse: GuideMouse
    ) -> None:
        # a pixel of the screen is two of the menu: 504 on the screen, 500 on the grid of ten
        guide_mouse.drag_out(HORIZONTAL, guide_mouse.at(1000, 504))
        assert guides_of(doc) == [Guide(HORIZONTAL, 500)]

    def test_it_follows_the_grid_step(
        self, doc: ProjectDocument, ruled_view: MenuView, guide_mouse: GuideMouse
    ) -> None:
        ruled_view.menu_scene.set_grid_size(50)
        guide_mouse.drag_out(HORIZONTAL, guide_mouse.at(1000, 530))
        assert guides_of(doc) == [Guide(HORIZONTAL, 550)]

    def test_it_is_where_the_mouse_is_when_snapping_is_off(
        self, doc: ProjectDocument, ruled_view: MenuView, guide_mouse: GuideMouse
    ) -> None:
        ruled_view.menu_scene.set_snap(False)
        guide_mouse.drag_out(HORIZONTAL, guide_mouse.at(1000, 506))
        guide_mouse.drag_out(VERTICAL, guide_mouse.at(1002, 300))
        assert guides_of(doc) == [Guide(HORIZONTAL, 506), Guide(VERTICAL, 1002)]

    def test_it_is_drawn_where_it_will_be_while_the_mouse_is_down(
        self, doc: ProjectDocument, ruled_view: MenuView, guide_mouse: GuideMouse
    ) -> None:
        scene = ruled_view.menu_scene
        guide_mouse.press_ruler(HORIZONTAL, 300)
        guide_mouse.move_to(guide_mouse.at(*FREE))
        assert guide_rows(scene) == {500}
        guide_mouse.move_to(guide_mouse.at(1000, 700))
        assert guide_rows(scene) == {700}
        assert guides_of(doc) == []  # the project is changed when the mouse is let go
        guide_mouse.release(guide_mouse.at(1000, 700))
        assert guide_rows(scene) == {700}  # now it is the guide itself
        assert guides_of(doc) == [Guide(HORIZONTAL, 700)]

    def test_it_is_not_made_when_the_mouse_is_let_go_over_the_ruler(
        self, doc: ProjectDocument, ruled_view: MenuView, guide_mouse: GuideMouse
    ) -> None:
        before = steps(doc)
        guide_mouse.press_ruler(HORIZONTAL, 300)
        guide_mouse.move_to(guide_mouse.at(*FREE))
        guide_mouse.release(QPoint(300, -8))  # back over the ruler
        assert guides_of(doc) == [] and steps(doc) == before
        assert guide_rows(ruled_view.menu_scene) == set()  # nothing is left drawn
        assert not ruled_view._guides.active

    @pytest.mark.parametrize(
        ("orientation", "place"),
        [
            (HORIZONTAL, (1000, 1090)),  # below the menu
            (VERTICAL, (1925, 500)),  # to the right of it
        ],
    )
    def test_it_is_not_made_beyond_the_menu(
        self,
        doc: ProjectDocument,
        guide_mouse: GuideMouse,
        orientation: GuideOrientation,
        place: tuple[int, int],
    ) -> None:
        before = steps(doc)
        guide_mouse.drag_out(orientation, guide_mouse.at(*place))
        assert guides_of(doc) == [] and steps(doc) == before

    def test_it_is_not_made_when_the_mouse_is_let_go_off_the_view(
        self, doc: ProjectDocument, ruled_view: MenuView, guide_mouse: GuideMouse
    ) -> None:
        before = steps(doc)
        guide_mouse.drag_out(HORIZONTAL, QPoint(300, ruled_view.viewport().height() + 40))
        assert guides_of(doc) == [] and steps(doc) == before

    def test_a_guide_at_the_edge_of_the_menu_is_made(
        self, doc: ProjectDocument, guide_mouse: GuideMouse
    ) -> None:
        guide_mouse.drag_out(HORIZONTAL, guide_mouse.at(1000, 0))
        guide_mouse.drag_out(VERTICAL, guide_mouse.at(1920, 500))
        assert guides_of(doc) == [Guide(HORIZONTAL, 0), Guide(VERTICAL, 1920)]

    def test_a_guide_is_not_made_twice_on_the_same_place(
        self, doc: ProjectDocument, menu_id: str, guide_mouse: GuideMouse
    ) -> None:
        guide_ops.add_guide(doc, menu_id, HORIZONTAL, 500)
        before = steps(doc)
        guide_mouse.drag_out(HORIZONTAL, guide_mouse.at(*FREE))
        assert guides_of(doc) == [Guide(HORIZONTAL, 500)] and steps(doc) == before
        guide_mouse.drag_out(VERTICAL, guide_mouse.at(*FREE))  # the other direction is another
        assert guides_of(doc) == [Guide(HORIZONTAL, 500), Guide(VERTICAL, 1000)]

    def test_the_right_button_makes_nothing(
        self, doc: ProjectDocument, ruled_view: MenuView, guide_mouse: GuideMouse
    ) -> None:
        ruler = ruled_view._rulers.horizontal
        QTest.mousePress(
            ruler, Qt.MouseButton.RightButton, Qt.KeyboardModifier.NoModifier, QPoint(300, 10)
        )
        assert not ruled_view._guides.active
        QTest.mouseRelease(
            ruler, Qt.MouseButton.RightButton, Qt.KeyboardModifier.NoModifier, QPoint(300, 10)
        )
        assert guides_of(doc) == []

    def test_escape_gives_it_up(
        self,
        qapp: QApplication,
        doc: ProjectDocument,
        ruled_view: MenuView,
        guide_mouse: GuideMouse,
    ) -> None:
        before = steps(doc)
        guide_mouse.press_ruler(HORIZONTAL, 300)
        guide_mouse.move_to(guide_mouse.at(*FREE))
        assert guide_rows(ruled_view.menu_scene) == {500}
        QTest.keyClick(ruled_view.viewport(), Qt.Key.Key_Escape)
        assert guide_rows(ruled_view.menu_scene) == set() and not ruled_view._guides.active
        guide_mouse.release(guide_mouse.at(*FREE))
        assert guides_of(doc) == [] and steps(doc) == before

    def test_the_mouse_is_marked_on_the_rulers_while_it_moves_on_the_view(
        self, ruled_view: MenuView, guide_mouse: GuideMouse
    ) -> None:
        guide_mouse.hover(guide_mouse.at(*FREE))
        rulers = ruled_view._rulers
        assert (rulers.horizontal.cursor_position, rulers.vertical.cursor_position) == FREE


# --------------------------------------------------------------------------- #
# Moving a guide, and taking it off
# --------------------------------------------------------------------------- #
@pytest.fixture
def ruled(doc: ProjectDocument, menu_id: str, ruled_view: MenuView) -> MenuView:
    """``ruled_view`` of a menu with a horizontal guide at 500 and a vertical one at 1000."""
    guide_ops.add_guide(doc, menu_id, HORIZONTAL, 500)
    guide_ops.add_guide(doc, menu_id, VERTICAL, 1000)
    doc.undo_stack.clear()
    return ruled_view


class TestMoving:
    def test_a_guide_is_moved_by_dragging_it(
        self, doc: ProjectDocument, ruled: MenuView, guide_mouse: GuideMouse
    ) -> None:
        guide_mouse.drag(guide_mouse.at(1400, 500), guide_mouse.at(1400, 700))
        assert guides_of(doc) == [Guide(HORIZONTAL, 700), Guide(VERTICAL, 1000)]
        guide_mouse.drag(guide_mouse.at(1000, 900), guide_mouse.at(1200, 900))
        assert guides_of(doc) == [Guide(HORIZONTAL, 700), Guide(VERTICAL, 1200)]

    def test_it_is_one_undo_step_that_gives_the_guide_back_to_its_place(
        self, doc: ProjectDocument, ruled: MenuView, guide_mouse: GuideMouse
    ) -> None:
        guide_mouse.drag(guide_mouse.at(1400, 500), guide_mouse.at(1400, 700))
        assert steps(doc) == 1 and doc.undo_stack.undoText() == "Déplacer un repère"
        doc.undo_stack.undo()
        assert guides_of(doc) == [Guide(HORIZONTAL, 500), Guide(VERTICAL, 1000)]

    def test_it_is_shown_where_it_will_be_and_not_where_it_was(
        self, doc: ProjectDocument, ruled: MenuView, guide_mouse: GuideMouse
    ) -> None:
        scene = ruled.menu_scene
        assert guide_rows(scene) == {500}
        guide_mouse.press(guide_mouse.at(1400, 500))
        guide_mouse.move_to(guide_mouse.at(1400, 700))
        assert guide_rows(scene) == {700}
        assert guide_columns(scene) == {1000}  # the other one stays
        guide_mouse.release(guide_mouse.at(1400, 700))
        assert guide_rows(scene) == {700}

    def test_it_goes_to_the_grid_or_where_the_mouse_is(
        self, doc: ProjectDocument, ruled: MenuView, guide_mouse: GuideMouse
    ) -> None:
        guide_mouse.drag(guide_mouse.at(1400, 500), guide_mouse.at(1400, 704))
        assert guides_of(doc)[0] == Guide(HORIZONTAL, 700)
        ruled.menu_scene.set_snap(False)
        guide_mouse.drag(guide_mouse.at(1400, 700), guide_mouse.at(1400, 706))
        assert guides_of(doc)[0] == Guide(HORIZONTAL, 706)

    def test_a_press_and_a_release_in_the_same_place_change_nothing(
        self, doc: ProjectDocument, ruled: MenuView, guide_mouse: GuideMouse
    ) -> None:
        guide_mouse.drag(guide_mouse.at(1400, 500), guide_mouse.at(1400, 500))
        assert steps(doc) == 0
        assert guides_of(doc) == [Guide(HORIZONTAL, 500), Guide(VERTICAL, 1000)]

    def test_it_cannot_go_where_another_guide_of_the_direction_is(
        self, doc: ProjectDocument, menu_id: str, ruled: MenuView, guide_mouse: GuideMouse
    ) -> None:
        guide_ops.add_guide(doc, menu_id, HORIZONTAL, 600)
        before = steps(doc)
        guide_mouse.drag(guide_mouse.at(1400, 500), guide_mouse.at(1400, 600))
        assert guides_of(doc)[0] == Guide(HORIZONTAL, 500) and steps(doc) == before

    def test_a_guide_over_an_element_is_taken_before_the_element(
        self, doc: ProjectDocument, ruled: MenuView, guide_mouse: GuideMouse
    ) -> None:
        # the guide at 500 crosses the button "btn-play" (160, 400, 480 x 90)
        rect = doc.require_element(doc.project.menus[0].id, "btn-play").rect
        guide_mouse.drag(guide_mouse.at(400, 500), guide_mouse.at(400, 800))
        assert guides_of(doc)[0] == Guide(HORIZONTAL, 800)
        assert doc.require_element(doc.project.menus[0].id, "btn-play").rect == rect
        assert ruled.menu_scene.selected_ids() == []

    def test_the_resize_handle_of_an_element_keeps_the_mouse(
        self, doc: ProjectDocument, menu_id: str, ruled: MenuView, guide_mouse: GuideMouse
    ) -> None:
        guide_ops.add_guide(doc, menu_id, VERTICAL, 640)  # along the right edge of "btn-extras"
        scene = ruled.menu_scene
        scene.select_ids(["btn-extras"])
        item = scene.item_for("btn-extras")
        assert item is not None
        handle = next(h for h in item.handles() if h.anchor is HandleAnchor.E)
        start = ruled.mapFromScene(handle.mapToScene(handle.rect().center()))
        before = doc.require_element(menu_id, "btn-extras").rect
        guide_mouse.drag(start, start + QPoint(30, 0))
        assert doc.require_element(menu_id, "btn-extras").rect.width == before.width + 60
        assert Guide(VERTICAL, 640) in guides_of(doc)
        assert Guide(VERTICAL, 640 + 60) not in guides_of(doc)

    def test_a_guide_beyond_the_menu_is_not_taken(
        self, doc: ProjectDocument, menu_id: str, ruled: MenuView, guide_mouse: GuideMouse
    ) -> None:
        guide_ops.add_guide(doc, menu_id, HORIZONTAL, 1200)
        before = steps(doc)
        guide_mouse.drag(guide_mouse.at(1400, 1200), guide_mouse.at(1400, 900))
        assert Guide(HORIZONTAL, 1200) in guides_of(doc) and steps(doc) == before


class TestAClick:
    """A press and a release with no movement between them leave the guide where it is, though the
    pixel of the screen under the mouse is another pixel of the menu, or off it.
    """

    @pytest.mark.parametrize(
        ("zoom", "position", "away", "snap"),
        [
            (0.4, 501, 0, False),  # on its line: a pixel of the screen is 2.5 of the menu
            (0.5, 500, 2, False),  # two pixels of the screen from it, within the grip
            (2.0, 500, 3, False),
            (0.5, 503, 0, True),  # off the grid
            (0.5, 0, -2, False),  # on the edge of the menu: beyond it, where it was removed
        ],
    )
    def test_it_moves_nothing(
        self,
        qapp: QApplication,
        doc: ProjectDocument,
        menu_id: str,
        ruled_view: MenuView,
        guide_mouse: GuideMouse,
        zoom: float,
        position: int,
        away: int,
        snap: bool,
    ) -> None:
        guide_ops.add_guide(doc, menu_id, HORIZONTAL, position)
        doc.undo_stack.clear()
        scene = ruled_view.menu_scene
        scene.set_snap(snap)
        ruled_view.set_zoom(zoom)
        ruled_view.centerOn(1400, position)
        qapp.processEvents()
        place = guide_mouse.at(1400, position) + QPoint(0, away)
        under, grid = ruled_view.scene_point(QPointF(place)).y(), scene.snap_grid() or 1
        assert round(under / grid) * grid != position, "the test needs another place under it"
        drawn = guide_rows(scene)
        guide_mouse.press(place)
        assert ruled_view._guides.active  # taken
        assert guide_rows(scene) == drawn  # and not drawn under the mouse before it moves
        guide_mouse.release(place)
        assert guides_of(doc) == [Guide(HORIZONTAL, position)] and steps(doc) == 0

    def test_a_double_click_moves_nothing_either(
        self, doc: ProjectDocument, ruled: MenuView, guide_mouse: GuideMouse
    ) -> None:
        ruled.menu_scene.set_snap(False)
        place = guide_mouse.at(1400, 500) + QPoint(0, 2)
        guide_mouse.press(place)
        guide_mouse.release(place)
        QTest.mouseDClick(ruled.viewport(), Qt.MouseButton.LeftButton, NO_KEYS, place)
        QTest.mouseRelease(ruled.viewport(), Qt.MouseButton.LeftButton, NO_KEYS, place)
        assert guides_of(doc) == [Guide(HORIZONTAL, 500), Guide(VERTICAL, 1000)]
        assert steps(doc) == 0

    def test_a_drag_of_one_pixel_of_the_screen_still_moves_it(
        self, doc: ProjectDocument, ruled: MenuView, guide_mouse: GuideMouse
    ) -> None:
        ruled.menu_scene.set_snap(False)
        on = guide_mouse.at(1400, 500)
        guide_mouse.drag(on, on + QPoint(0, 1))
        assert guides_of(doc)[0] == Guide(HORIZONTAL, 502)

    def test_once_moved_it_is_where_the_mouse_is_even_back_where_it_was_taken(
        self, doc: ProjectDocument, ruled: MenuView, guide_mouse: GuideMouse
    ) -> None:
        ruled.menu_scene.set_snap(False)
        place = guide_mouse.at(1400, 500) + QPoint(0, 2)
        guide_mouse.press(place)
        guide_mouse.move_to(place + QPoint(0, 60))
        guide_mouse.move_to(place)
        assert guide_rows(ruled.menu_scene) == {504}
        guide_mouse.release(place)
        assert guides_of(doc)[0] == Guide(HORIZONTAL, 504)


@pytest.mark.parametrize("zoom", [0.5, 1.0, 2.0])
class TestTheGrip:
    """The mouse takes a guide within three pixels of the screen, at any zoom."""

    @pytest.fixture
    def zoomed(self, qapp: QApplication, ruled: MenuView, zoom: float) -> MenuView:
        ruled.set_zoom(zoom)
        ruled.centerOn(1000, 500)
        qapp.processEvents()
        return ruled

    def place_of_the_guide(self, view: MenuView, guide_mouse: GuideMouse) -> QPoint:
        where = view.viewportTransform().map(QPointF(1000, 500))
        assert where.y() == round(where.y()), "the test needs the guide on a pixel"
        return guide_mouse.at(1000, 500)

    @pytest.mark.parametrize("distance", [0, 1, 3, -3])
    def test_it_is_taken_within_three_pixels(
        self, doc: ProjectDocument, zoomed: MenuView, guide_mouse: GuideMouse, distance: int
    ) -> None:
        on = self.place_of_the_guide(zoomed, guide_mouse)
        guide_mouse.drag(on + QPoint(-120, distance), guide_mouse.at(1000, 540) + QPoint(-120, 0))
        assert Guide(HORIZONTAL, 540) in guides_of(doc)
        assert Guide(HORIZONTAL, 500) not in guides_of(doc)

    @pytest.mark.parametrize("distance", [4, -4, 10])
    def test_it_is_not_taken_from_further(
        self, doc: ProjectDocument, zoomed: MenuView, guide_mouse: GuideMouse, distance: int
    ) -> None:
        on = self.place_of_the_guide(zoomed, guide_mouse)
        guide_mouse.drag(on + QPoint(-120, distance), guide_mouse.at(1000, 540) + QPoint(-120, 0))
        assert Guide(HORIZONTAL, 500) in guides_of(doc)
        assert doc.undo_stack.count() == 0


class TestTakingOff:
    @pytest.mark.parametrize("where", ["ruler", "below the menu", "off the view"])
    def test_a_guide_let_go_where_none_is_made_is_removed(
        self, doc: ProjectDocument, ruled: MenuView, guide_mouse: GuideMouse, where: str
    ) -> None:
        end = {
            "ruler": QPoint(300, -8),
            "below the menu": guide_mouse.at(1400, 1100),
            "off the view": QPoint(300, ruled.viewport().height() + 50),
        }[where]
        guide_mouse.drag(guide_mouse.at(1400, 500), end)
        assert guides_of(doc) == [Guide(VERTICAL, 1000)]
        assert steps(doc) == 1 and doc.undo_stack.undoText() == "Supprimer un repère"

    def test_a_vertical_one_is_taken_off_to_the_left_ruler(
        self, doc: ProjectDocument, ruled: MenuView, guide_mouse: GuideMouse
    ) -> None:
        guide_mouse.drag(guide_mouse.at(1000, 900), QPoint(-8, 300))
        assert guides_of(doc) == [Guide(HORIZONTAL, 500)]

    def test_it_is_not_drawn_while_the_mouse_is_where_it_would_be_removed(
        self, doc: ProjectDocument, ruled: MenuView, guide_mouse: GuideMouse
    ) -> None:
        scene = ruled.menu_scene
        guide_mouse.press(guide_mouse.at(1400, 500))
        guide_mouse.move_to(QPoint(300, -8))
        assert guide_rows(scene) == set()
        assert guides_of(doc) == [Guide(HORIZONTAL, 500), Guide(VERTICAL, 1000)]
        guide_mouse.move_to(guide_mouse.at(1400, 600))  # back in: it is shown again
        assert guide_rows(scene) == {600}
        guide_mouse.release(guide_mouse.at(1400, 600))

    def test_undo_puts_it_back_in_its_place_in_the_list(
        self, doc: ProjectDocument, ruled: MenuView, guide_mouse: GuideMouse
    ) -> None:
        guide_mouse.drag(guide_mouse.at(1400, 500), QPoint(300, -8))
        doc.undo_stack.undo()
        assert guides_of(doc) == [Guide(HORIZONTAL, 500), Guide(VERTICAL, 1000)]

    def test_escape_keeps_the_guide_where_it_was(
        self, doc: ProjectDocument, ruled: MenuView, guide_mouse: GuideMouse
    ) -> None:
        guide_mouse.press(guide_mouse.at(1400, 500))
        guide_mouse.move_to(guide_mouse.at(1400, 800))
        QTest.keyClick(ruled.viewport(), Qt.Key.Key_Escape)
        assert guide_rows(ruled.menu_scene) == {500}
        guide_mouse.release(guide_mouse.at(1400, 800))
        assert guides_of(doc) == [Guide(HORIZONTAL, 500), Guide(VERTICAL, 1000)]
        assert steps(doc) == 0


class TestWhenTheGuidesChangeUnderTheMouse:
    """Undo is a shortcut away from a mouse that is down: the guide it holds may be gone."""

    def test_a_guide_that_is_no_more_is_not_removed_in_the_place_of_another(
        self, doc: ProjectDocument, menu_id: str, ruled: MenuView, guide_mouse: GuideMouse
    ) -> None:
        guide_mouse.press(guide_mouse.at(1400, 500))  # the first of the two
        guide_ops.remove_guide(doc, menu_id, 0)  # the second is the first now
        guide_mouse.move_to(QPoint(300, -8))
        guide_mouse.release(QPoint(300, -8))
        assert guides_of(doc) == [Guide(VERTICAL, 1000)]
        assert steps(doc) == 1  # the removal of the test, none of the mouse

    def test_a_guide_that_is_beyond_the_list_is_not_moved(
        self, doc: ProjectDocument, menu_id: str, ruled: MenuView, guide_mouse: GuideMouse
    ) -> None:
        guide_mouse.press(guide_mouse.at(1000, 900))  # the second
        guide_ops.clear_guides(doc, menu_id)
        guide_mouse.move_to(guide_mouse.at(1200, 900))
        guide_mouse.release(guide_mouse.at(1200, 900))
        assert guides_of(doc) == [] and steps(doc) == 1


# --------------------------------------------------------------------------- #
# The pointer
# --------------------------------------------------------------------------- #
class TestThePointer:
    def shape(self, view: MenuView) -> Qt.CursorShape:
        return view.viewport().cursor().shape()

    def test_it_crosses_the_guide_it_is_over(
        self, ruled: MenuView, guide_mouse: GuideMouse
    ) -> None:
        normal = self.shape(ruled)
        guide_mouse.hover(guide_mouse.at(1400, 500))
        assert self.shape(ruled) == Qt.CursorShape.SizeVerCursor  # a horizontal guide
        guide_mouse.hover(guide_mouse.at(1400, 600))
        assert self.shape(ruled) == normal
        guide_mouse.hover(guide_mouse.at(1000, 900))
        assert self.shape(ruled) == Qt.CursorShape.SizeHorCursor  # a vertical one
        guide_mouse.hover(guide_mouse.at(1400, 600))
        assert self.shape(ruled) == normal

    def test_it_stays_so_while_the_guide_is_moved_and_goes_back_after(
        self, ruled: MenuView, guide_mouse: GuideMouse
    ) -> None:
        normal = self.shape(ruled)
        guide_mouse.press(guide_mouse.at(1400, 500))
        guide_mouse.move_to(guide_mouse.at(1400, 800))
        assert self.shape(ruled) == Qt.CursorShape.SizeVerCursor
        guide_mouse.release(guide_mouse.at(1400, 800))
        guide_mouse.hover(guide_mouse.at(1400, 600))
        assert self.shape(ruled) == normal

    def test_it_is_the_normal_one_over_a_resize_handle(
        self, doc: ProjectDocument, menu_id: str, ruled: MenuView, guide_mouse: GuideMouse
    ) -> None:
        guide_ops.add_guide(doc, menu_id, VERTICAL, 640)
        scene = ruled.menu_scene
        scene.select_ids(["btn-extras"])
        item = scene.item_for("btn-extras")
        assert item is not None
        # the guide at 640 runs through the NE handle of the element too
        handle = next(h for h in item.handles() if h.anchor is HandleAnchor.NE)
        guide_mouse.hover(ruled.mapFromScene(handle.mapToScene(handle.rect().center())))
        assert self.shape(ruled) not in (Qt.CursorShape.SizeHorCursor, Qt.CursorShape.SizeVerCursor)


# --------------------------------------------------------------------------- #
# Where the gestures are not
# --------------------------------------------------------------------------- #
class TestInert:
    def test_without_rulers_a_guide_is_not_taken(
        self, doc: ProjectDocument, ruled: MenuView, guide_mouse: GuideMouse
    ) -> None:
        ruled.set_rulers_visible(False)
        guide_mouse.hover(guide_mouse.at(1400, 500))
        assert ruled.viewport().cursor().shape() != Qt.CursorShape.SizeVerCursor
        guide_mouse.drag(guide_mouse.at(1400, 500), guide_mouse.at(1400, 800))
        assert guides_of(doc) == [Guide(HORIZONTAL, 500), Guide(VERTICAL, 1000)]
        assert steps(doc) == 0

    def test_in_simulation_a_guide_is_not_taken_and_none_is_made(
        self, doc: ProjectDocument, ruled: MenuView, guide_mouse: GuideMouse
    ) -> None:
        ruled.menu_scene.set_simulation(True)
        guide_mouse.drag(guide_mouse.at(1400, 500), guide_mouse.at(1400, 800))
        assert guides_of(doc) == [Guide(HORIZONTAL, 500), Guide(VERTICAL, 1000)]
        assert not ruled._guides.active
        assert not ruled._guides.begin_new(HORIZONTAL, QPointF(300, 300))
        assert steps(doc) == 0

    def test_the_rulers_going_away_in_the_middle_of_a_gesture_ends_it(
        self, doc: ProjectDocument, ruled: MenuView, guide_mouse: GuideMouse
    ) -> None:
        guide_mouse.press(guide_mouse.at(1400, 500))
        guide_mouse.move_to(guide_mouse.at(1400, 800))
        ruled.set_rulers_visible(False)
        assert not ruled._guides.active
        guide_mouse.release(guide_mouse.at(1400, 800))
        assert guides_of(doc) == [Guide(HORIZONTAL, 500), Guide(VERTICAL, 1000)]
        assert steps(doc) == 0

    def test_the_other_menu_of_the_project_is_left_alone(
        self, doc: ProjectDocument, ruled: MenuView, guide_mouse: GuideMouse
    ) -> None:
        guide_mouse.drag_out(HORIZONTAL, guide_mouse.at(1000, 700))
        assert doc.project.menus[1].guides == []
