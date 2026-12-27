"""The handles around several selected elements, which resize them as one block (issue #48), with
the real mouse: when they show, what a drag of a corner or of a side gives, the snapping, what
is left as it is, the one undo step, and every way the resize is given up.
"""

from __future__ import annotations

import pytest
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from bdstyler.gui import operations as ops
from bdstyler.gui.commands import SetFieldCommand
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.main_window import MainWindow
from bdstyler.gui.menu_editor.geometry import HandleAnchor
from bdstyler.gui.menu_editor.items import GroupHandle
from bdstyler.gui.menu_editor.scene import MenuScene
from bdstyler.gui.menu_editor.view import MenuView
from bdstyler.models import Button, Guide, GuideOrientation, Rect, ShapeElement

from .conftest import BUTTONS, GROUP, NO_KEYS, Mouse
from .editor_support import lock, rect_of
from .test_lost_release import move_with_no_button, right_click

PLAY, SCENES, EXTRAS = BUTTONS
LEFT = Qt.MouseButton.LeftButton
SHIFT = Qt.KeyboardModifier.ShiftModifier
#: The boxes of the three buttons, and the box of the block that they make.
BOXES = {
    PLAY: Rect(160, 400, 480, 90),
    SCENES: Rect(160, 520, 480, 90),
    EXTRAS: Rect(160, 640, 480, 90),
}
BLOCK = Rect(160, 400, 480, 330)


@pytest.fixture
def scene(editor_view: MenuView) -> MenuScene:
    """The scene of the view, without snapping: a drag goes exactly where the mouse goes."""
    editor_view.menu_scene.set_snap(False)
    return editor_view.menu_scene


def pick(scene: MenuScene, *element_ids: str) -> None:
    scene.select_ids(element_ids)


def handle(scene: MenuScene, anchor: HandleAnchor) -> GroupHandle:
    return next(h for h in scene.group_handles() if h.anchor is anchor)


def place_of(scene: MenuScene, anchor: HandleAnchor) -> tuple[float, float]:
    at = handle(scene, anchor).pos()
    return at.x(), at.y()


def positions(scene: MenuScene) -> dict[HandleAnchor, tuple[float, float]]:
    return {h.anchor: (h.pos().x(), h.pos().y()) for h in scene.group_handles()}


def drag(mouse: Mouse, anchor: HandleAnchor, dx: int, dy: int) -> None:
    mouse.drag(place_of(mouse.view.menu_scene, anchor), dx, dy)


def move_with_keys(view: MenuView, at: QPoint, keys: Qt.KeyboardModifier) -> None:
    """The mouse moves to ``at``, the left button down and ``keys`` held."""
    event = QMouseEvent(
        QEvent.Type.MouseMove,
        QPointF(at),
        QPointF(view.viewport().mapToGlobal(at)),
        Qt.MouseButton.NoButton,
        LEFT,
        keys,
    )
    QApplication.sendEvent(view.viewport(), event)


def boxes(doc: ProjectDocument) -> dict[str, Rect]:
    return {element_id: rect_of(doc, element_id) for element_id in BUTTONS}


def shown_boxes(scene: MenuScene) -> dict[str, Rect]:
    """The boxes of the buttons as the items show them."""
    result = {}
    for element_id in BUTTONS:
        item = scene.item_for(element_id)
        assert item is not None
        result[element_id] = item.display_element().rect
    return result


def steps(doc: ProjectDocument) -> int:
    return doc.undo_stack.count()


def start(mouse: Mouse, anchor: HandleAnchor, dx: int, dy: int) -> None:
    """Holds the ``anchor`` handle, moved by ``dx``, ``dy`` screen pixels, not released."""
    mouse.press(place_of(mouse.view.menu_scene, anchor))
    mouse.move(dx, dy)


class TestShowing:
    def test_none_around_one_element(self, scene: MenuScene) -> None:
        pick(scene, PLAY)
        assert scene.group_handles() == []

    def test_eight_around_several(self, scene: MenuScene) -> None:
        pick(scene, *BUTTONS)
        assert positions(scene) == {
            HandleAnchor.NW: (160, 400),
            HandleAnchor.N: (400, 400),
            HandleAnchor.NE: (640, 400),
            HandleAnchor.E: (640, 565),
            HandleAnchor.SE: (640, 730),
            HandleAnchor.S: (400, 730),
            HandleAnchor.SW: (160, 730),
            HandleAnchor.W: (160, 565),
        }
        assert all(not h.isVisible() for i in BUTTONS for h in scene.item_for(i).handles())  # type: ignore[union-attr]

    def test_none_when_only_one_can_be_resized(
        self, doc: ProjectDocument, scene: MenuScene
    ) -> None:
        pick(scene, PLAY, SCENES)
        lock(doc, SCENES)
        assert scene.group_handles() == []
        doc.undo_stack.undo()
        assert len(scene.group_handles()) == 8

    def test_a_locked_one_is_left_out_of_their_box(
        self, doc: ProjectDocument, scene: MenuScene
    ) -> None:
        lock(doc, EXTRAS)
        pick(scene, *BUTTONS)
        assert positions(scene)[HandleAnchor.SE] == (640, 610)

    def test_around_everything_after_select_all(self, scene: MenuScene) -> None:
        scene.select_all()
        assert positions(scene)[HandleAnchor.NW] == (0, 0)

    def test_none_in_the_simulation(self, scene: MenuScene) -> None:
        pick(scene, *BUTTONS)
        scene.set_simulation(True)
        assert scene.group_handles() == []
        scene.set_simulation(False)

    def test_they_follow_a_drag_of_the_selection(self, scene: MenuScene, mouse: Mouse) -> None:
        pick(scene, *BUTTONS)
        mouse.press(PLAY)
        mouse.move(50, 0)
        assert positions(scene)[HandleAnchor.NW] == (260, 400)
        mouse.release()
        assert positions(scene)[HandleAnchor.NW] == (260, 400)

    def test_they_follow_the_arrow_keys(self, scene: MenuScene, editor_view: MenuView) -> None:
        pick(scene, *BUTTONS)
        QTest.keyClick(editor_view.viewport(), Qt.Key.Key_Right)
        QApplication.processEvents()  # placed once for all the elements that moved
        assert positions(scene)[HandleAnchor.NW] == (161, 400)

    def test_the_corners_say_what_shift_does(self, scene: MenuScene) -> None:
        pick(scene, *BUTTONS)
        assert "Maj" in handle(scene, HandleAnchor.SE).toolTip()
        assert not handle(scene, HandleAnchor.E).toolTip()


class TestResizing:
    def test_a_corner_keeps_the_proportions(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        pick(scene, *BUTTONS)
        before = steps(doc)
        drag(mouse, HandleAnchor.SE, 240, 165)  # twice as large
        assert boxes(doc) == {
            PLAY: Rect(160, 400, 960, 180),
            SCENES: Rect(160, 640, 960, 180),
            EXTRAS: Rect(160, 880, 960, 180),
        }
        assert steps(doc) == before + 1
        assert doc.undo_stack.undoText() == "Redimensionner"
        doc.undo_stack.undo()
        assert boxes(doc) == BOXES
        doc.undo_stack.redo()
        assert rect_of(doc, EXTRAS) == Rect(160, 880, 960, 180)

    def test_a_corner_off_the_diagonal_keeps_them_too(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        pick(scene, *BUTTONS)
        drag(mouse, HandleAnchor.SE, 120, 0)
        play = rect_of(doc, PLAY)
        assert play.width / play.height == pytest.approx(480 / 90, rel=0.02)
        assert play.width > 480

    def test_without_the_proportions_each_axis_goes_its_way(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        scene.resize_options.keep_proportions = False
        pick(scene, *BUTTONS)
        drag(mouse, HandleAnchor.SE, 240, 0)
        assert rect_of(doc, EXTRAS) == Rect(160, 640, 960, 90)

    @pytest.mark.parametrize("keep", [True, False])
    def test_shift_does_the_contrary(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse, keep: bool
    ) -> None:
        scene.resize_options.keep_proportions = keep
        pick(scene, *BUTTONS)
        mouse.press(place_of(scene, HandleAnchor.SE))
        end = mouse.last + QPoint(240, 0)
        move_with_keys(mouse.view, end, SHIFT)
        QTest.mouseRelease(mouse.view.viewport(), LEFT, SHIFT, end)
        QApplication.processEvents()
        rect = rect_of(doc, EXTRAS)
        assert (rect.height == 90) is keep  # inverted: free with the option on

    def test_the_opposite_corner_stays(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        pick(scene, *BUTTONS)
        drag(mouse, HandleAnchor.NW, 120, 0)  # smaller from the top left: the bottom right stays
        extras = rect_of(doc, EXTRAS)
        assert (extras.right, extras.bottom) == (640, 730)
        assert rect_of(doc, PLAY).x > 160

    @pytest.mark.parametrize(
        ("anchor", "move", "expected"),
        [
            (HandleAnchor.E, (120, 30), Rect(160, 640, 720, 90)),
            (HandleAnchor.W, (120, 30), Rect(400, 640, 240, 90)),
            (HandleAnchor.S, (30, 165), Rect(160, 880, 480, 180)),
            (HandleAnchor.N, (30, 55), Rect(160, 670, 480, 60)),
        ],
    )
    def test_a_side_stretches_its_axis_alone(
        self,
        doc: ProjectDocument,
        scene: MenuScene,
        mouse: Mouse,
        anchor: HandleAnchor,
        move: tuple[int, int],
        expected: Rect,
    ) -> None:
        pick(scene, *BUTTONS)
        drag(mouse, anchor, *move)
        assert rect_of(doc, EXTRAS) == expected

    def test_a_shape_turned_by_another_angle_keeps_them_from_a_side_too(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        menu_id = doc.project.menus[0].id
        shape = ShapeElement(id="leaning", rect=Rect(160, 800, 100, 100), rotation=30)
        ops.add_element(doc, menu_id, shape)
        pick(scene, *BUTTONS, "leaning")
        drag(mouse, HandleAnchor.E, 120, 0)  # the box is 480 wide
        assert rect_of(doc, "leaning").width == rect_of(doc, "leaning").height == 150

    def test_the_block_is_shown_resized_before_the_release(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        pick(scene, *BUTTONS)
        start(mouse, HandleAnchor.E, 120, 0)
        assert boxes(doc) == BOXES
        assert shown_boxes(scene)[EXTRAS] == Rect(160, 640, 720, 90)
        assert positions(scene)[HandleAnchor.E] == (880, 565)
        mouse.release()
        assert rect_of(doc, EXTRAS) == Rect(160, 640, 720, 90)

    def test_a_click_on_a_handle_changes_nothing(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        pick(scene, *BUTTONS)
        before = steps(doc)
        mouse.click(place_of(scene, HandleAnchor.SE))
        mouse.double_click(place_of(scene, HandleAnchor.E))
        assert steps(doc) == before and boxes(doc) == BOXES
        assert scene.selected_ids() == list(BUTTONS)

    def test_the_frame_of_the_menu_stops_it(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        pick(scene, *BUTTONS)
        drag(mouse, HandleAnchor.S, 0, 300)  # past the bottom
        assert rect_of(doc, EXTRAS).bottom == 1080

    def test_the_members_of_a_group_hidden_or_locked(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        menu_id = doc.project.menus[0].id
        for element_id, field, value in (
            (PLAY, "group_id", GROUP),
            (SCENES, "group_id", GROUP),
            (EXTRAS, "group_id", GROUP),
            (EXTRAS, "visible", False),
        ):
            doc.undo_stack.push(
                SetFieldCommand.for_element(doc, menu_id, element_id, field, value, "")
            )
        pick(scene, PLAY)
        assert scene.selected_ids() == [PLAY, SCENES]
        drag(mouse, HandleAnchor.E, 120, 0)
        assert rect_of(doc, EXTRAS) == Rect(160, 640, 720, 90)  # the hidden one follows
        doc.undo_stack.undo()
        assert rect_of(doc, EXTRAS) == BOXES[EXTRAS]
        lock(doc, SCENES)
        pick(scene, PLAY)  # the group: play alone can be resized
        assert scene.group_handles() == []

    def test_a_label_apart_is_resized_with_its_button(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        button = doc.require_element(doc.project.menus[0].id, PLAY)
        assert isinstance(button, Button)
        button.thumbnail_title_id = doc.project.titles[0].id
        button.label_rect = Rect(0, 90, 480, 20)
        doc.elementChanged.emit(doc.project.menus[0].id, PLAY)
        pick(scene, PLAY, SCENES)
        drag(mouse, HandleAnchor.E, 120, 0)
        assert rect_of(doc, PLAY).width == 720
        assert button.label_rect == Rect(0, 90, 720, 20)
        doc.undo_stack.undo()
        assert button.label_rect == Rect(0, 90, 480, 20)

    @pytest.mark.parametrize("texts", [False, True])
    def test_the_letters_follow_when_asked(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse, texts: bool
    ) -> None:
        scene.resize_options.texts = texts
        button = doc.require_element(doc.project.menus[0].id, PLAY)
        assert isinstance(button, Button)
        size = button.font.size
        pick(scene, *BUTTONS)
        drag(mouse, HandleAnchor.SE, 240, 165)
        assert button.font.size == (2 * size if texts else size)
        doc.undo_stack.undo()
        assert button.font.size == size


class TestSnapping:
    def test_the_edge_that_moves_snaps_to_the_other_elements(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        scene.set_snap(True)
        pick(scene, *BUTTONS)
        mouse.press(place_of(scene, HandleAnchor.E))
        mouse.move(426, 0)  # 852 pixels of the menu: 8 short of the left of the logo
        assert [(line.axis, line.position) for line in scene.hit_lines] == [("x", 1500)]
        mouse.release()
        assert rect_of(doc, PLAY).right == 1500
        assert scene.hit_lines == ()

    def test_a_corner_snaps_one_edge_and_keeps_the_proportions(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        scene.set_snap(True)
        scene.set_grid_size(0)
        pick(scene, *BUTTONS)
        mouse.press(place_of(scene, HandleAnchor.SE))
        mouse.move(157, 108)  # the right edge 5 pixels short of the middle of the frame
        mouse.release()
        play = rect_of(doc, PLAY)
        assert play.right == 960
        assert play.width / play.height == pytest.approx(480 / 90, rel=0.02)


class TestGivingUp:
    """Each of these ends the resize without a change of the project."""

    def held(self, scene: MenuScene, mouse: Mouse) -> None:
        pick(scene, *BUTTONS)
        start(mouse, HandleAnchor.SE, 240, 165)
        assert shown_boxes(scene)[PLAY].width == 960

    def unchanged(self, doc: ProjectDocument, scene: MenuScene, before: int) -> None:
        assert boxes(doc) == BOXES and steps(doc) == before
        assert shown_boxes(scene) == BOXES
        assert not scene.group_resizing() and scene.mouseGrabberItem() is None

    def test_escape(self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse) -> None:
        before = steps(doc)
        self.held(scene, mouse)
        QTest.keyClick(mouse.view.viewport(), Qt.Key.Key_Escape)
        mouse.release()
        self.unchanged(doc, scene, before)
        assert scene.selected_ids() == []

    def test_a_release_that_was_lost(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        before = steps(doc)
        self.held(scene, mouse)
        move_with_no_button(mouse.view.viewport(), mouse.last + QPoint(20, 0))
        self.unchanged(doc, scene, before)
        assert scene.selected_ids() == list(BUTTONS)
        assert positions(scene)[HandleAnchor.SE] == (640, 730)

    def test_the_next_press_after_a_lost_release(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        before = steps(doc)
        self.held(scene, mouse)
        QTest.mousePress(mouse.view.viewport(), LEFT, NO_KEYS, mouse.at((1200.0, 900.0)))
        QTest.mouseRelease(mouse.view.viewport(), LEFT, NO_KEYS, mouse.at((1200.0, 900.0)))
        self.unchanged(doc, scene, before)

    def test_a_new_press_with_the_right_button_still_down(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        before = steps(doc)
        self.held(scene, mouse)
        right = Qt.MouseButton.RightButton
        viewport = mouse.view.viewport()
        QTest.mousePress(viewport, right, NO_KEYS, mouse.last)
        QTest.mousePress(viewport, LEFT, NO_KEYS, mouse.at((1200.0, 900.0)))  # its release lost
        self.unchanged(doc, scene, before)
        QTest.mouseRelease(viewport, LEFT, NO_KEYS, mouse.at((1200.0, 900.0)))
        QTest.mouseRelease(viewport, right, NO_KEYS, mouse.at((1200.0, 900.0)))

    def test_the_simulation(self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse) -> None:
        before = steps(doc)
        self.held(scene, mouse)
        scene.set_simulation(True)
        mouse.release()
        scene.set_simulation(False)
        self.unchanged(doc, scene, before)

    def test_select_all(self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse) -> None:
        before = steps(doc)
        self.held(scene, mouse)
        scene.select_all()
        self.unchanged(doc, scene, before)
        assert len(scene.group_handles()) == 8  # around everything now
        mouse.move(10, 10)
        mouse.release()
        assert boxes(doc) == BOXES and steps(doc) == before

    def test_another_selection(self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse) -> None:
        before = steps(doc)
        self.held(scene, mouse)
        scene.select_ids([PLAY])
        mouse.release()
        self.unchanged(doc, scene, before)

    def test_a_member_removed(self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse) -> None:
        self.held(scene, mouse)
        ops.delete_elements(doc, doc.project.menus[0].id, [SCENES])
        before = steps(doc)
        mouse.release()
        assert steps(doc) == before
        assert rect_of(doc, PLAY) == BOXES[PLAY]
        item = scene.item_for(PLAY)
        assert item is not None and item.display_element().rect == BOXES[PLAY]

    def test_a_member_changed(self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse) -> None:
        self.held(scene, mouse)
        ops.nudge_elements(doc, doc.project.menus[0].id, [PLAY], 1, 0)
        before = steps(doc)
        mouse.release()
        assert steps(doc) == before
        assert rect_of(doc, PLAY) == Rect(161, 400, 480, 90)

    def test_the_menu_changed(self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse) -> None:
        before = steps(doc)
        self.held(scene, mouse)
        doc.menuChanged.emit(doc.project.menus[0].id)
        mouse.release()
        self.unchanged(doc, scene, before)

    def test_the_right_button(self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse) -> None:
        before = steps(doc)
        self.held(scene, mouse)
        QTest.mousePress(mouse.view.viewport(), Qt.MouseButton.RightButton, NO_KEYS, mouse.last)
        QTest.mouseRelease(mouse.view.viewport(), Qt.MouseButton.RightButton, NO_KEYS, mouse.last)
        assert scene.group_resizing()  # the menu that follows gives it up, see the window
        mouse.view.cancel_gesture()
        mouse.release()
        self.unchanged(doc, scene, before)


class TestGuides:
    def test_a_guide_does_not_take_a_press_on_a_handle(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        doc.apply_guides(doc.project.menus[0].id, [Guide(GuideOrientation.VERTICAL, 640)])
        scene.set_show_guides(True)
        pick(scene, *BUTTONS)
        drag(mouse, HandleAnchor.E, 120, 0)  # the handle stands on the guide
        assert rect_of(doc, PLAY).width == 720
        assert doc.project.menus[0].guides[0].position == 640


class TestTheContextMenu:
    """In the window, whose right click keeps the selection on a handle."""

    def selection(self, window: MainWindow) -> list[str]:
        scene = window.current_scene()
        assert scene is not None
        return scene.selected_ids()

    def test_a_right_click_on_a_handle_keeps_the_selection(self, window: MainWindow) -> None:
        scene, view = window.current_scene(), window.current_view()
        assert scene is not None and view is not None
        pick(scene, *BUTTONS)
        at = view.mapFromScene(handle(scene, HandleAnchor.SE).pos()) + QPoint(3, 3)
        assert right_click(view, at)
        assert self.selection(window) == list(BUTTONS)

    def test_a_right_click_on_a_handle_over_another_element_keeps_it_too(
        self, window: MainWindow
    ) -> None:
        scene, view = window.current_scene(), window.current_view()
        assert scene is not None and view is not None
        menu_id = window.document.project.menus[0].id
        ops.add_element(
            window.document, menu_id, ShapeElement(id="fond", rect=Rect(0, 0, 1920, 1080))
        )
        pick(scene, *BUTTONS)
        assert right_click(view, view.mapFromScene(handle(scene, HandleAnchor.SE).pos()))
        assert self.selection(window) == list(BUTTONS)

    def test_a_right_click_while_resizing_gives_it_up(self, window: MainWindow) -> None:
        scene, view = window.current_scene(), window.current_view()
        assert scene is not None and view is not None
        doc = window.document
        scene.set_snap(False)
        pick(scene, *BUTTONS)
        start_at = view.mapFromScene(handle(scene, HandleAnchor.SE).pos())
        QTest.mousePress(view.viewport(), LEFT, NO_KEYS, start_at)
        QTest.mouseMove(view.viewport(), start_at + QPoint(60, 40))
        assert scene.group_resizing()
        assert right_click(view, start_at + QPoint(60, 40), held=LEFT)
        assert not scene.group_resizing()
        assert boxes(doc) == BOXES and doc.undo_stack.isClean()
        assert self.selection(window) == list(BUTTONS)

    def test_the_canvas_keeps_the_options_of_the_inspector(self, window: MainWindow) -> None:
        scene = window.current_scene()
        assert scene is not None
        assert scene.resize_options is window._props.resize_options
