"""What the guides do besides being dragged: where the mouse takes one, how the scene draws them,
what they attract, and that they stay on the screen of the editor.
"""

from __future__ import annotations

import pytest
from PySide6.QtCore import QPointF, QRectF
from PySide6.QtGui import QImage, QPainter
from PySide6.QtWidgets import QApplication

from bdstyler.gui import menu_raster
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.menu_editor.guides import GRAB_PX, grabbed_guide
from bdstyler.gui.menu_editor.overlay import GUIDE_COLOR, GuidePreview, paint_guides
from bdstyler.gui.menu_editor.scene import MenuScene
from bdstyler.gui.menu_editor.view import MenuView
from bdstyler.models import Guide, GuideOrientation, Menu, Project, Rect, ShapeElement

from .conftest import Mouse
from .guide_support import GuideMouse, guide_columns, guide_rows
from .snap_support import pink_columns

HORIZONTAL, VERTICAL = GuideOrientation.HORIZONTAL, GuideOrientation.VERTICAL
SIZE = (1920.0, 1080.0)


# --------------------------------------------------------------------------- #
# Which guide the mouse takes
# --------------------------------------------------------------------------- #
class TestGrabbedGuide:
    def grabbed(
        self,
        guides: list[Guide],
        point: tuple[float, float],
        origin: tuple[float, float] = (0.0, 0.0),
        zoom: float = 1.0,
    ) -> int | None:
        return grabbed_guide(guides, SIZE, point, origin, zoom)

    def test_the_tolerance_is_three_pixels_of_the_screen(self) -> None:
        assert GRAB_PX == 3.0

    def test_a_horizontal_guide_is_taken_by_the_distance_along_y(self) -> None:
        guides = [Guide(HORIZONTAL, 500)]
        assert self.grabbed(guides, (700, 500)) == 0
        assert self.grabbed(guides, (700, 503)) == 0
        assert self.grabbed(guides, (700, 497)) == 0
        assert self.grabbed(guides, (700, 503.01)) is None
        assert self.grabbed(guides, (700, 496.99)) is None
        assert self.grabbed(guides, (500, 900)) is None  # x tells nothing

    def test_a_vertical_guide_is_taken_by_the_distance_along_x(self) -> None:
        guides = [Guide(VERTICAL, 500)]
        assert self.grabbed(guides, (503, 900)) == 0
        assert self.grabbed(guides, (503.01, 900)) is None
        assert self.grabbed(guides, (900, 500)) is None

    @pytest.mark.parametrize("zoom", [0.05, 0.5, 1.0, 4.0, 8.0])
    def test_three_pixels_of_the_screen_are_the_same_at_any_zoom(self, zoom: float) -> None:
        guides = [Guide(HORIZONTAL, 100)]
        origin = (13.0, 40.0)
        screen = origin[1] + 100 * zoom
        assert self.grabbed(guides, (0, screen + 3), origin, zoom) == 0
        assert self.grabbed(guides, (0, screen - 3), origin, zoom) == 0
        assert self.grabbed(guides, (0, screen + 3.01), origin, zoom) is None

    def test_the_nearest_of_two_is_taken_and_the_first_when_they_are_as_near(self) -> None:
        guides = [Guide(HORIZONTAL, 500), Guide(HORIZONTAL, 502), Guide(VERTICAL, 501)]
        assert self.grabbed(guides, (0, 500.4)) == 0
        assert self.grabbed(guides, (0, 501.6)) == 1
        assert self.grabbed(guides, (0, 501)) == 0  # as near the two of them
        assert self.grabbed(guides, (501, 900)) == 2

    def test_the_vertical_and_the_horizontal_guides_are_taken_each_by_their_own_axis(self) -> None:
        guides = [Guide(HORIZONTAL, 500), Guide(VERTICAL, 800)]
        assert self.grabbed(guides, (802, 500)) == 0  # at the cross, the nearest
        assert self.grabbed(guides, (800, 502)) == 1
        assert self.grabbed(guides, (803, 100)) == 1  # far from the horizontal one
        assert self.grabbed(guides, (100, 503)) == 0

    def test_a_guide_beyond_the_menu_is_not_taken_the_edges_are(self) -> None:
        assert self.grabbed([Guide(HORIZONTAL, 1081)], (0, 1081)) is None
        assert self.grabbed([Guide(HORIZONTAL, 1080)], (0, 1080)) == 0
        assert self.grabbed([Guide(HORIZONTAL, 0)], (0, 0)) == 0
        assert self.grabbed([Guide(HORIZONTAL, -1)], (0, -1)) is None
        assert self.grabbed([Guide(VERTICAL, 1921)], (1921, 0)) is None
        assert self.grabbed([Guide(VERTICAL, 1920)], (1920, 0)) == 0

    def test_no_guide_none_taken(self) -> None:
        assert self.grabbed([], (10, 10)) is None
        assert self.grabbed([Guide(HORIZONTAL, 500)], (10, 10)) is None


# --------------------------------------------------------------------------- #
# How the scene draws them
# --------------------------------------------------------------------------- #
@pytest.fixture
def guided(doc: ProjectDocument) -> MenuScene:
    """The scene of the main menu with a horizontal guide at 500 and a vertical one at 1000."""
    menu = doc.project.menus[0]
    menu.guides = [Guide(HORIZONTAL, 500), Guide(VERTICAL, 1000)]
    return MenuScene(doc, menu.id)


class TestDrawing:
    def test_the_guides_are_not_drawn_until_the_rulers_say_so(self, guided: MenuScene) -> None:
        assert guide_rows(guided) == set() and guide_columns(guided) == set()
        guided.set_show_guides(True)
        assert guide_rows(guided) == {500} and guide_columns(guided) == {1000}
        guided.set_show_guides(False)
        assert guide_rows(guided) == set()

    def test_they_are_not_drawn_in_simulation(self, guided: MenuScene) -> None:
        guided.set_show_guides(True)
        guided.set_simulation(True)
        assert guide_rows(guided) == set() and guide_columns(guided) == set()
        guided.set_simulation(False)
        assert guide_rows(guided) == {500}

    def test_one_that_is_moved_is_drawn_when_the_project_changes(
        self, doc: ProjectDocument, guided: MenuScene
    ) -> None:
        guided.set_show_guides(True)
        doc.apply_guides(guided.menu_id, [Guide(HORIZONTAL, 620)])
        assert guide_rows(guided) == {620} and guide_columns(guided) == set()

    def test_one_beyond_the_menu_is_not_drawn(
        self, doc: ProjectDocument, guided: MenuScene
    ) -> None:
        guided.set_show_guides(True)
        doc.apply_guides(guided.menu_id, [Guide(HORIZONTAL, 1500), Guide(VERTICAL, 4000)])
        assert guide_rows(guided) == set() and guide_columns(guided) == set()

    @pytest.mark.parametrize("zoom", [0.25, 0.5, 1.0, 2.0, 5.0])
    def test_a_guide_is_one_pixel_of_the_screen_thick_at_any_zoom(
        self, qapp: QApplication, doc: ProjectDocument, guided: MenuScene, zoom: float
    ) -> None:
        guided.set_show_guides(True)
        view = MenuView(guided)
        view.resize(1100, 700)
        view.show()
        qapp.processEvents()
        view.set_zoom(zoom)
        view.centerOn(1000, 500)
        qapp.processEvents()
        image = view.viewport().grab().toImage()
        where = view.viewportTransform().map(QPointF(1030, 500))
        column = round(where.x())
        thick = [
            y
            for y in range(image.height())
            if image.pixelColor(column, y).rgb() == GUIDE_COLOR.rgb()
        ]
        assert len(thick) == 1
        view.close()


@pytest.mark.usefixtures("qapp")  # the position is text: its font metrics need the application
class TestPaintGuides:
    """``paint_guides`` on an image of 200 × 200: a pixel of the image is a pixel of the menu."""

    FRAME = QRectF(0, 0, 200, 200)

    def paint(
        self,
        guides: list[Guide],
        preview: GuidePreview | None = None,
        visible: QRectF | None = None,
    ) -> QImage:
        image = QImage(200, 200, QImage.Format.Format_ARGB32_Premultiplied)
        image.fill(0)
        painter = QPainter(image)
        paint_guides(painter, guides, self.FRAME, preview, visible)
        painter.end()
        return image

    def lit(self, image: QImage) -> set[tuple[int, int]]:
        return {
            (x, y)
            for x in range(image.width())
            for y in range(image.height())
            if image.pixelColor(x, y).alpha() > 0
        }

    def test_the_guides_alone_are_their_lines_and_nothing_else(self) -> None:
        image = self.paint([Guide(HORIZONTAL, 100), Guide(VERTICAL, 50)])
        lit = self.lit(image)
        assert lit == {(x, 100) for x in range(200)} | {(50, y) for y in range(200)}
        assert image.pixelColor(10, 100).rgb() == GUIDE_COLOR.rgb()

    def test_the_guide_that_is_moved_is_not_drawn_where_it_was(self) -> None:
        image = self.paint(
            [Guide(HORIZONTAL, 100), Guide(VERTICAL, 50)],
            GuidePreview(HORIZONTAL, 150, replaces=0),
        )
        assert self.lit(image) == {(x, 150) for x in range(200)} | {(50, y) for y in range(200)}

    def test_the_guide_that_is_made_is_drawn_with_the_others(self) -> None:
        image = self.paint([Guide(HORIZONTAL, 100)], GuidePreview(VERTICAL, 30))
        assert self.lit(image) == {(x, 100) for x in range(200)} | {(30, y) for y in range(200)}

    def test_a_guide_taken_where_none_goes_is_drawn_nowhere(self) -> None:
        image = self.paint([Guide(HORIZONTAL, 100)], GuidePreview(HORIZONTAL, None, replaces=0))
        assert self.lit(image) == set()

    def test_the_position_is_written_beside_the_guide_that_is_made(self) -> None:
        visible = QRectF(0, 0, 200, 200)
        with_label = self.paint([], GuidePreview(VERTICAL, 100), visible)
        line = {(100, y) for y in range(200)}
        label = self.lit(with_label) - line
        assert label  # something is written
        # at the top of the part that is seen, to the right of the line
        assert all(x > 100 and y < 40 for x, y in label)
        other = self.paint([], GuidePreview(VERTICAL, 105), visible)
        assert self.lit(other) - {(105, y) for y in range(200)} != label  # it says which number

    def test_the_position_of_a_horizontal_guide_is_at_the_left_of_what_is_seen(self) -> None:
        visible = QRectF(40, 0, 160, 200)
        image = self.paint([], GuidePreview(HORIZONTAL, 100), visible)
        label = self.lit(image) - {(x, 100) for x in range(200)}
        assert label and all(x >= 40 and y < 100 for x, y in label)

    def test_without_the_part_that_is_seen_there_is_no_position(self) -> None:
        image = self.paint([], GuidePreview(VERTICAL, 100), None)
        assert self.lit(image) == {(100, y) for y in range(200)}


# --------------------------------------------------------------------------- #
# What they attract
# --------------------------------------------------------------------------- #
@pytest.fixture
def snap_project(sample_project: Project) -> Project:
    """The sample project whose main menu holds one element, "mover" (120 × 60 at 800, 600), and a
    vertical guide at 1003, which is not on the grid."""
    menu = sample_project.menus[0]
    menu.default_button_id = None
    menu.elements = [ShapeElement(id="mover", rect=Rect(800, 600, 120, 60))]
    menu.guides = [Guide(VERTICAL, 1003)]
    return sample_project


@pytest.fixture
def shown(snap_project: Project, editor_view: MenuView) -> MenuView:
    return editor_view


class TestAttraction:
    def placed(self, scene: MenuScene, x: float, y: float = 600) -> float:
        item = scene.item_for("mover")
        assert item is not None
        return scene.constrain_position(item, QPointF(x, y)).x()

    def test_a_guide_attracts_while_the_rulers_are_there(self, shown: MenuView) -> None:
        shown.set_zoom(1.0)
        scene = shown.menu_scene
        assert self.placed(scene, 1000) == 1000  # the grid: the guide is not shown
        shown.set_rulers_visible(True)
        assert self.placed(scene, 1000) == 1003  # the left edge goes to the guide
        shown.set_rulers_visible(False)
        assert self.placed(scene, 1000) == 1000

    def test_the_centre_and_the_right_edge_go_to_it_too(self, shown: MenuView) -> None:
        shown.set_zoom(1.0)
        shown.set_rulers_visible(True)
        scene = shown.menu_scene
        assert self.placed(scene, 940) == 943  # the centre, 1000, goes to 1003
        assert self.placed(scene, 880) == 883  # the right edge, 1000

    @pytest.mark.parametrize(("dx", "x"), [(100, 1003), (70, 943), (40, 883)])
    def test_an_element_dragged_with_the_mouse_goes_to_the_guide(
        self, shown: MenuView, mouse: Mouse, doc: ProjectDocument, dx: int, x: int
    ) -> None:
        shown.set_rulers_visible(True)
        mouse.drag("mover", dx, 0)
        assert doc.require_element(doc.project.menus[0].id, "mover").rect.x == x

    def test_an_element_dragged_without_the_rulers_goes_to_the_grid(
        self, shown: MenuView, mouse: Mouse, doc: ProjectDocument
    ) -> None:
        mouse.drag("mover", 100, 0)
        assert doc.require_element(doc.project.menus[0].id, "mover").rect.x == 1000

    def test_the_line_that_was_hit_is_pink_while_the_mouse_is_down(
        self, shown: MenuView, mouse: Mouse
    ) -> None:
        shown.set_rulers_visible(True)
        scene = shown.menu_scene
        mouse.press("mover")
        mouse.move(50, 0)
        mouse.move(50, 0)  # the left edge is at 1000: within reach of the guide
        assert 1003 in pink_columns(scene)
        mouse.release()
        assert pink_columns(scene) == set()


# --------------------------------------------------------------------------- #
# Not on the disc
# --------------------------------------------------------------------------- #
def disc_bytes(menu: Menu) -> bytes:
    """The picture of the menu as the disc has it; its image lives while the bytes are copied."""
    image = menu_raster.render_menu_preview(menu)
    return bytes(image.constBits())


class TestOnTheScreenOnly:
    def test_the_picture_of_a_menu_is_the_same_with_the_guides(
        self, qapp: QApplication, doc: ProjectDocument
    ) -> None:
        menu = doc.project.menus[0]
        without = disc_bytes(menu)
        menu.guides = [Guide(HORIZONTAL, 500), Guide(VERTICAL, 1000), Guide(VERTICAL, 5000)]
        assert disc_bytes(menu) == without

    def test_the_guides_made_with_the_mouse_do_not_change_it_either(
        self, doc: ProjectDocument, ruled_view: MenuView
    ) -> None:
        menu = doc.project.menus[0]
        before = disc_bytes(menu)
        guide_mouse = GuideMouse(ruled_view)
        guide_mouse.drag_out(HORIZONTAL, guide_mouse.at(1000, 500))
        assert menu.guides == [Guide(HORIZONTAL, 500)]
        assert guide_rows(ruled_view.menu_scene) == {500}  # on the screen
        assert disc_bytes(menu) == before  # not on the disc
