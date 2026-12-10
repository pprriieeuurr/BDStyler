"""A selection moves as one box, and a resized edge snaps (the sample menu, the real mouse).

The three buttons of the sample menu are 480 × 90 at x = 160 and y = 400, 520 and 640: with them
selected the box is (160, 400, 480, 330). At the zoom of ``editor_view`` one pixel of the screen
is two of the menu and a line attracts within 12 pixels of the menu. The lines near the buttons:
the centre of the title, at x = 760 (the title is (160, 60, 1200, 120)), and the frame.
"""

from __future__ import annotations

import pytest
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QApplication

from bdstyler.core.snapping import Line, LineSource
from bdstyler.gui import operations as ops
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.menu_editor.geometry import HandleAnchor
from bdstyler.gui.menu_editor.scene import MenuScene
from bdstyler.gui.menu_editor.view import MenuView
from bdstyler.models import Project, Rect

from .conftest import BUTTONS, Mouse
from .editor_support import lock, rect_of
from .snap_support import pink_columns

PLAY, SCENES, EXTRAS = BUTTONS
ELEMENT = LineSource.ELEMENT
CTRL = Qt.KeyboardModifier.ControlModifier
#: The line of the centre of the title.
TITLE_CENTRE = Line("x", 760, ELEMENT)


@pytest.fixture
def scene(named_project: Project, editor_view: MenuView) -> MenuScene:
    return editor_view.menu_scene


def places(doc: ProjectDocument) -> dict[str, tuple[int, int]]:
    """Where the three buttons are."""
    return {name: (rect_of(doc, name).x, rect_of(doc, name).y) for name in BUTTONS}


def offset(doc: ProjectDocument, element_id: str, rect: Rect) -> None:
    """Puts an element where the grid would not (an undo step of its own)."""
    ops.set_geometries(doc, doc.project.menus[0].id, {element_id: rect}, text="Placer")


# --------------------------------------------------------------------------- #
# One element, a selection
# --------------------------------------------------------------------------- #
class TestOneElement:
    def test_a_button_snaps_to_a_line_of_another_element_and_shows_it(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        mouse.press(PLAY)
        mouse.move(28, 0)
        mouse.move(28, 0)  # 112 pixels of the menu: the right edge, 752, goes to 760
        assert scene.hit_lines == (TITLE_CENTRE,)
        columns = pink_columns(scene)
        assert columns and all(abs(column - 760) <= 1 for column in columns)
        mouse.release()
        assert rect_of(doc, PLAY) == Rect(280, 400, 480, 90)  # the grid says 270
        assert scene.hit_lines == () and pink_columns(scene) == set()


class TestAsOneBox:
    def test_the_members_keep_their_layout_whatever_the_grid(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        offset(doc, SCENES, Rect(163, 523, 480, 90))
        doc.undo_stack.clear()
        scene.select_ids(BUTTONS)
        mouse.drag(PLAY, 12, 12)  # 24 pixels of the menu: the box goes to 180, 420
        assert places(doc) == {PLAY: (180, 420), SCENES: (183, 543), EXTRAS: (180, 660)}
        assert doc.undo_stack.count() == 1  # one step for the three
        doc.undo_stack.undo()
        assert places(doc) == {PLAY: (160, 400), SCENES: (163, 523), EXTRAS: (160, 640)}

    def test_the_box_snaps_once_and_everyone_follows(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        scene.select_ids(BUTTONS)
        mouse.press(PLAY)
        mouse.move(28, 0)
        mouse.move(28, 0)  # the box, 160 to 640, goes to 272 to 752: its right edge, to 760
        assert scene.hit_lines == (TITLE_CENTRE,)
        mouse.release()
        assert places(doc) == {PLAY: (280, 400), SCENES: (280, 520), EXTRAS: (280, 640)}
        assert doc.undo_stack.count() == 1

    def test_only_the_edges_of_the_box_attract_not_those_of_each_button(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        offset(doc, EXTRAS, Rect(160, 640, 300, 90))  # the box is as wide as the others
        doc.undo_stack.clear()
        scene.select_ids([PLAY, EXTRAS])
        # the box (160 to 640) is 112 pixels from the line at 760 by its right edge (that of
        # PLAY); the right edge of EXTRAS, 460, is 300 pixels from it and takes no part
        mouse.drag(PLAY, 56, 0)
        assert rect_of(doc, PLAY).x == 280 and rect_of(doc, EXTRAS).x == 280

    def test_a_locked_button_stays_and_takes_no_part_in_the_box(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        lock(doc, EXTRAS)
        doc.undo_stack.clear()
        scene.select_ids(BUTTONS)
        # the box of the two that move (160, 400, 480, 210) goes to y = 424: its bottom, 634,
        # is six from the top of the locked button, a target (the grid would say 420)
        mouse.drag(PLAY, 0, 12)
        assert places(doc) == {PLAY: (160, 430), SCENES: (160, 550), EXTRAS: (160, 640)}
        assert doc.undo_stack.count() == 1
        doc.undo_stack.undo()
        assert places(doc) == {PLAY: (160, 400), SCENES: (160, 520), EXTRAS: (160, 640)}

    def test_the_box_stays_in_the_frame_with_its_layout(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        scene.select_ids(BUTTONS)
        mouse.drag(PLAY, 660, 300)  # far beyond the right and the bottom of the frame
        # the box (480 × 330) stops at 1440 and 750: neither button is squeezed against it alone
        assert places(doc) == {PLAY: (1440, 750), SCENES: (1440, 870), EXTRAS: (1440, 990)}

    def test_a_ctrl_press_on_a_button_that_is_not_selected_moves_it_with_the_others(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse, editor_view: MenuView
    ) -> None:
        scene.select_ids([PLAY])
        mouse.press(SCENES, CTRL)
        # QTest's moves carry no key: this one holds Ctrl, as the hand does
        mouse.last += QPoint(12, 0)
        viewport = editor_view.viewport()
        event = QMouseEvent(
            QEvent.Type.MouseMove,
            QPointF(mouse.last),
            QPointF(viewport.mapToGlobal(mouse.last)),
            Qt.MouseButton.NoButton,
            Qt.MouseButton.LeftButton,
            CTRL,
        )
        QApplication.sendEvent(viewport, event)
        mouse.release(CTRL)
        assert scene.selected_ids() == [PLAY, SCENES]
        # 24 pixels: the box of the two goes to x = 184, the grid makes it 180 for both
        assert places(doc) == {PLAY: (180, 400), SCENES: (180, 520), EXTRAS: (160, 640)}
        assert doc.undo_stack.count() == 1

    def test_without_snapping_all_move_by_the_exact_offset(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        offset(doc, SCENES, Rect(163, 523, 480, 90))
        scene.set_snap(False)
        scene.select_ids(BUTTONS)
        mouse.press(PLAY)
        mouse.move(6, 3)
        assert scene.hit_lines == ()
        mouse.release()
        assert places(doc) == {PLAY: (172, 406), SCENES: (175, 529), EXTRAS: (172, 646)}

    def test_a_group_moves_as_one_box_too(
        self, grouped_project: Project, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        mouse.press(SCENES)  # the press selects the whole group
        assert scene.selected_ids() == list(BUTTONS)
        mouse.move(28, 0)
        mouse.move(28, 0)
        assert scene.hit_lines == (TITLE_CENTRE,)
        mouse.release()
        assert places(doc) == {PLAY: (280, 400), SCENES: (280, 520), EXTRAS: (280, 640)}
        assert doc.undo_stack.count() == 1


# --------------------------------------------------------------------------- #
# A handle
# --------------------------------------------------------------------------- #
class TestResizing:
    @staticmethod
    def press_handle(scene: MenuScene, mouse: Mouse, anchor: HandleAnchor) -> None:
        item = scene.item_for(EXTRAS)
        assert item is not None
        handle = next(h for h in item.handles() if h.anchor is anchor)
        centre = handle.mapToScene(handle.rect().center())
        mouse.press((centre.x(), centre.y()))

    def test_the_moving_edge_snaps_to_a_line_and_shows_it(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        scene.select_ids([EXTRAS])
        self.press_handle(scene, mouse, HandleAnchor.E)
        assert scene.hit_lines == ()
        mouse.move(28, 0)
        mouse.move(28, 0)  # 112 pixels of the menu: the edge, 752, goes to 760 (the grid: 750)
        assert scene.hit_lines == (TITLE_CENTRE,)
        columns = pink_columns(scene)
        assert columns and all(abs(column - 760) <= 1 for column in columns)
        mouse.release()
        assert rect_of(doc, EXTRAS) == Rect(160, 640, 600, 90)  # the other edge stays
        assert scene.hit_lines == () and pink_columns(scene) == set()
        assert doc.undo_stack.undoText() == "Redimensionner"

    def test_the_line_goes_when_the_edge_leaves_it(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        scene.select_ids([EXTRAS])
        self.press_handle(scene, mouse, HandleAnchor.E)
        mouse.move(56, 0)
        assert scene.hit_lines == (TITLE_CENTRE,)
        mouse.move(30, 0)  # 172 pixels: nothing near 812
        assert scene.hit_lines == ()
        mouse.release()
        assert rect_of(doc, EXTRAS).right == 810

    def test_a_handle_on_a_side_snaps_the_edges_it_carries_only(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        scene.select_ids([EXTRAS])
        self.press_handle(scene, mouse, HandleAnchor.S)
        mouse.move(0, 5)  # 10 pixels: the bottom edge, 740, is no line's (the grid says 740)
        assert scene.hit_lines == ()
        mouse.release()
        assert rect_of(doc, EXTRAS) == Rect(160, 640, 480, 100)

    def test_without_snapping_the_edge_is_where_the_mouse_is(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        scene.set_snap(False)
        scene.select_ids([EXTRAS])
        self.press_handle(scene, mouse, HandleAnchor.E)
        mouse.move(56, 0)
        assert scene.hit_lines == ()
        mouse.release()
        assert rect_of(doc, EXTRAS) == Rect(160, 640, 592, 90)

    def test_the_element_that_is_resized_attracts_nothing(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        offset(doc, EXTRAS, Rect(160, 640, 300, 90))  # its right edge, 460, is no one else's
        scene.select_ids([EXTRAS])
        self.press_handle(scene, mouse, HandleAnchor.E)
        mouse.move(4, 0)  # 8 pixels: the edge, 468, would go back to 460 if it attracted itself
        assert scene.hit_lines == ()
        mouse.release()
        assert rect_of(doc, EXTRAS).right == 470  # the grid
