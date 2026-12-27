"""The editor with a video button whose label is apart from its picture: what the drag, the
arrows, the alignments and the resize handles keep in the frame, and the selection of the label.
"""

from __future__ import annotations

import pytest
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from bdstyler.gui import operations as ops
from bdstyler.gui.commands import SetFieldCommand
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.main_window import MainWindow
from bdstyler.gui.menu_editor.items import ButtonItem
from bdstyler.gui.menu_editor.scene import MenuScene
from bdstyler.models import Button, ButtonState, Menu, Project, Rect

from .conftest import Mouse
from .editor_support import press

BOUNDS = Rect(0, 0, 1920, 1080)
#: The label box of a video button of 320 × 180, by the side of its picture it is on.
SIDES = {
    "below": Rect(0, 188, 320, 60),
    "above": Rect(0, -68, 320, 60),
    "right": Rect(328, 0, 200, 180),
    "left": Rect(-208, 0, 200, 180),
}
PICTURE = Rect(800, 450, 320, 180)
#: Where a box pushed past each edge of the frame stops, what it covers against that edge.
PUSHES = {"left": (-2000, 0), "right": (2000, 0), "up": (0, -2000), "down": (0, 2000)}


def apart(doc: ProjectDocument, side: str, rect: Rect = PICTURE, element_id: str = "btn-play"):
    """Gives the button ``element_id`` of the main menu a video, the picture box ``rect`` and its
    label on ``side``.
    """
    button = doc.require_element(doc.project.menus[0].id, element_id)
    assert isinstance(button, Button)
    button.rect = rect
    button.thumbnail_title_id = doc.project.titles[0].id
    button.label_rect = SIDES[side]
    doc.elementChanged.emit(doc.project.menus[0].id, element_id)
    return button


def covers(doc: ProjectDocument, element_id: str = "btn-play") -> Rect:
    element = doc.require_element(doc.project.menus[0].id, element_id)
    return element.footprint()


def against(area: Rect, push: str) -> bool:
    """Whether ``area`` is inside the frame, against the edge that ``push`` goes to."""
    edge = {
        "left": area.x == 0,
        "right": area.right == BOUNDS.right,
        "up": area.y == 0,
        "down": area.bottom == BOUNDS.bottom,
    }[push]
    return edge and BOUNDS.contains(area)


def menu_of(doc: ProjectDocument) -> Menu:
    return doc.project.menus[0]


@pytest.fixture
def scene(editor_view) -> MenuScene:  # type: ignore[no-untyped-def]
    scene = editor_view.menu_scene
    scene.set_snap(False)
    return scene


def plate_center(scene: MenuScene, element_id: str = "btn-play") -> tuple[float, float]:
    button = scene.document.require_element(scene.menu_id, element_id)
    assert isinstance(button, Button)
    label = button.active_label()
    assert label is not None
    return label.center


class TestFrame:
    """Every way of moving or resizing keeps the picture and the label in the menu."""

    @pytest.mark.parametrize("side", SIDES)
    @pytest.mark.parametrize("push", PUSHES)
    def test_a_drag(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse, side: str, push: str
    ) -> None:
        apart(doc, side)
        dx, dy = PUSHES[push]
        mouse.drag((960.0, 540.0), dx // 2, dy // 2)
        button = doc.require_element(scene.menu_id, "btn-play")
        assert isinstance(button, Button)
        assert against(button.footprint(), push)
        assert button.label_rect == SIDES[side]  # moved, not resized
        assert (button.rect.width, button.rect.height) == (PICTURE.width, PICTURE.height)

    @pytest.mark.parametrize("side", SIDES)
    @pytest.mark.parametrize("push", PUSHES)
    def test_the_arrows(self, doc: ProjectDocument, scene: MenuScene, side: str, push: str) -> None:
        apart(doc, side)
        dx, dy = PUSHES[push]
        ops.nudge_elements(doc, scene.menu_id, ["btn-play"], dx, dy)
        assert against(covers(doc), push)

    @pytest.mark.parametrize("side", SIDES)
    @pytest.mark.parametrize(
        "mode, push", [("left", "left"), ("right", "right"), ("top", "up"), ("bottom", "down")]
    )
    def test_an_alignment_on_the_menu(
        self, doc: ProjectDocument, scene: MenuScene, side: str, mode: str, push: str
    ) -> None:
        apart(doc, side)
        ops.align_elements(doc, scene.menu_id, ["btn-play"], mode)  # type: ignore[arg-type]
        assert against(covers(doc), push)

    @pytest.mark.parametrize("side", SIDES)
    @pytest.mark.parametrize("mode", ["left", "right", "top", "bottom"])
    def test_buttons_aligned_together_stay_aligned(
        self, doc: ProjectDocument, scene: MenuScene, side: str, mode: str
    ) -> None:
        # at the edges, so that aligning their pictures takes one label past the frame
        edge = {"left": (0, 450), "right": (1600, 450), "top": (800, 0), "bottom": (800, 900)}[mode]
        first = apart(doc, side, Rect(*edge, 320, 180))
        second = doc.require_element(scene.menu_id, "btn-scenes")
        second.rect = Rect(700, 300, 320, 180)
        ops.align_elements(doc, scene.menu_id, [first.id, second.id], mode)  # type: ignore[arg-type]
        a, b = first.rect, second.rect
        assert {
            "left": a.x == b.x,
            "right": a.right == b.right,
            "top": a.y == b.y,
            "bottom": a.bottom == b.bottom,
        }[mode]
        assert BOUNDS.contains(first.footprint()) and BOUNDS.contains(second.footprint())

    @pytest.mark.parametrize("side", SIDES)
    @pytest.mark.parametrize("axis", ["horizontal", "vertical"])
    def test_a_distribution(
        self, doc: ProjectDocument, scene: MenuScene, side: str, axis: str
    ) -> None:
        first = apart(doc, side, Rect(0, 0, 320, 180))
        second = doc.require_element(scene.menu_id, "btn-scenes")
        third = doc.require_element(scene.menu_id, "btn-extras")
        second.rect, third.rect = Rect(700, 300, 320, 180), Rect(1600, 900, 320, 180)
        ids = [first.id, second.id, third.id]
        ops.distribute_elements(doc, scene.menu_id, ids, axis)  # type: ignore[arg-type]
        assert BOUNDS.contains(first.footprint())

    @pytest.mark.parametrize("side", SIDES)
    def test_copies(self, doc: ProjectDocument, scene: MenuScene, side: str) -> None:
        apart(doc, side, Rect(1580, 880, 320, 180) if side != "left" else Rect(0, 880, 320, 180))
        (copy_id,) = ops.duplicate_elements(doc, scene.menu_id, ["btn-play"])
        assert BOUNDS.contains(covers(doc, copy_id))
        original = doc.require_element(scene.menu_id, "btn-play")
        (pasted,) = ops.paste_elements(doc, scene.menu_id, [original])
        assert BOUNDS.contains(covers(doc, pasted))

    @pytest.mark.parametrize("side", SIDES)
    @pytest.mark.parametrize(
        "anchor, delta, push",
        [
            ("W", (-2000, 0), "left"),
            ("E", (2000, 0), "right"),
            ("N", (0, -2000), "up"),
            ("S", (0, 2000), "down"),
        ],
    )
    def test_a_resize_handle_stops_where_the_label_meets_the_frame(
        self,
        doc: ProjectDocument,
        scene: MenuScene,
        mouse: Mouse,
        side: str,
        anchor: str,
        delta: tuple[int, int],
        push: str,
    ) -> None:
        apart(doc, side)
        scene.select_ids(["btn-play"])
        item = scene.item_for("btn-play")
        assert item is not None
        handle = next(h for h in item.handles() if h.anchor.name == anchor)
        start = mouse.view.mapFromScene(handle.scenePos())
        QTest.mousePress(mouse.view.viewport(), Qt.MouseButton.LeftButton, pos=start)
        end = start + QPoint(delta[0] // 2, delta[1] // 2)
        QTest.mouseMove(mouse.view.viewport(), end)
        QTest.mouseRelease(mouse.view.viewport(), Qt.MouseButton.LeftButton, pos=end)
        QApplication.processEvents()
        button = doc.require_element(scene.menu_id, "btn-play")
        assert isinstance(button, Button)
        assert against(button.footprint(), push)
        assert button.rect != PICTURE  # it went as far as it could, the label following

    def test_the_preview_of_a_resize_shows_the_label_where_it_goes(
        self, doc: ProjectDocument, scene: MenuScene
    ) -> None:
        apart(doc, "below")
        item = scene.item_for("btn-play")
        assert isinstance(item, ButtonItem)
        item.apply_placed_rect(item.placed_rect().adjusted(0, 0, 80, 40))
        shown = item.display_element()
        assert isinstance(shown, Button)
        assert shown.label_rect == Rect(0, 228, 400, 60)  # under the picture, as wide as it
        assert item.boundingRect().contains(QPointF(200, 280))


class TestSelection:
    def clicked_twice(self, scene: MenuScene, mouse: Mouse) -> ButtonItem:
        mouse.click(plate_center(scene))
        mouse.click(plate_center(scene))
        item = scene.item_for("btn-play")
        assert isinstance(item, ButtonItem)
        return item

    def test_a_click_on_the_plate_selects_the_button_then_the_label(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        apart(doc, "below")
        mouse.click(plate_center(scene))
        assert scene.selected_ids() == ["btn-play"] and scene.label_selected() is None
        mouse.click(plate_center(scene))
        assert scene.label_selected() == "btn-play"
        item = scene.item_for("btn-play")
        assert isinstance(item, ButtonItem)
        assert not any(handle.isVisible() for handle in item.handles())
        assert len(item.label_parts()) == 9 and all(part.isVisible() for part in item.label_parts())
        assert doc.undo_stack.count() == 0

    def test_a_click_on_the_picture_goes_back_to_the_button(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        apart(doc, "below")
        item = self.clicked_twice(scene, mouse)
        mouse.click(PICTURE.center)
        assert scene.label_selected() is None and scene.selected_ids() == ["btn-play"]
        assert all(handle.isVisible() for handle in item.handles())
        assert not any(part.isVisible() for part in item.label_parts())

    def test_a_click_with_ctrl_selects_no_label(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        apart(doc, "below")
        mouse.click(plate_center(scene))
        mouse.click(plate_center(scene), Qt.KeyboardModifier.ControlModifier)
        assert scene.label_selected() is None

    def test_a_drag_from_the_plate_moves_the_button_and_its_label(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        apart(doc, "below")
        mouse.click(plate_center(scene))  # selected, not yet its label
        mouse.drag(plate_center(scene), 50, 20)
        button = doc.require_element(scene.menu_id, "btn-play")
        assert isinstance(button, Button)
        assert button.rect == PICTURE.moved(100, 40) and button.label_rect == SIDES["below"]
        assert scene.label_selected() is None

    def test_a_drag_of_the_selected_label_moves_it_alone(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        apart(doc, "below")
        self.clicked_twice(scene, mouse)
        mouse.drag(plate_center(scene), 50, 20)
        button = doc.require_element(scene.menu_id, "btn-play")
        assert isinstance(button, Button)
        assert button.rect == PICTURE and button.label_rect == SIDES["below"].moved(100, 40)
        assert scene.label_selected() == "btn-play"
        assert doc.undo_stack.count() == 1 and doc.undo_stack.undoText() == "Déplacer le texte"
        doc.undo_stack.undo()
        assert button.label_rect == SIDES["below"]

    def test_a_handle_of_the_label_resizes_it_alone(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        apart(doc, "below")
        item = self.clicked_twice(scene, mouse)
        handle = item.label_parts()[1:][4]  # SE, in the order of HandleAnchor
        start = mouse.view.mapFromScene(handle.scenePos())
        QTest.mousePress(mouse.view.viewport(), Qt.MouseButton.LeftButton, pos=start)
        QTest.mouseMove(mouse.view.viewport(), start + QPoint(20, 10))
        QTest.mouseRelease(
            mouse.view.viewport(), Qt.MouseButton.LeftButton, pos=start + QPoint(20, 10)
        )
        button = doc.require_element(scene.menu_id, "btn-play")
        assert isinstance(button, Button)
        assert button.rect == PICTURE and button.label_rect == Rect(0, 188, 360, 80)
        assert doc.undo_stack.undoText() == "Redimensionner le texte"

    def test_the_arrows_move_the_selected_label_as_one_step_inside_the_menu(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        apart(doc, "below")
        self.clicked_twice(scene, mouse)
        for _ in range(3):
            QTest.keyClick(mouse.view, Qt.Key.Key_Down, Qt.KeyboardModifier.ShiftModifier)
        button = doc.require_element(scene.menu_id, "btn-play")
        assert isinstance(button, Button)
        assert button.rect == PICTURE and button.label_rect == SIDES["below"].moved(0, 30)
        assert doc.undo_stack.count() == 1
        for _ in range(100):
            QTest.keyClick(mouse.view, Qt.Key.Key_Down, Qt.KeyboardModifier.ShiftModifier)
        assert button.footprint().bottom == BOUNDS.bottom

    def test_escape_goes_back_to_the_button_and_delete_keeps_it(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        apart(doc, "below")
        self.clicked_twice(scene, mouse)
        QTest.keyClick(mouse.view, Qt.Key.Key_Delete)
        QTest.keyClick(mouse.view, Qt.Key.Key_Backspace)
        assert menu_of(doc).get_element("btn-play") is not None
        QTest.keyClick(mouse.view, Qt.Key.Key_Escape)
        assert scene.label_selected() is None and scene.selected_ids() == ["btn-play"]
        QTest.keyClick(mouse.view, Qt.Key.Key_Delete)
        assert menu_of(doc).get_element("btn-play") is None

    @pytest.mark.parametrize(
        "change", ["selection", "undo", "lock", "simulation", "removal", "no video"]
    )
    def test_the_label_is_let_go(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse, change: str
    ) -> None:
        button = apart(doc, "below")
        item = self.clicked_twice(scene, mouse)
        if change == "selection":
            scene.select_ids(["btn-scenes"])
        elif change == "undo":
            doc.undo_stack.push(
                SetFieldCommand.for_element(
                    doc, scene.menu_id, button.id, "label_rect", SIDES["above"], "x"
                )
            )
            doc.undo_stack.undo()
            assert scene.label_selected() == "btn-play"  # still apart: still selected
            button.label_rect = None
            doc.elementChanged.emit(scene.menu_id, button.id)
        elif change == "lock":
            doc.undo_stack.push(
                SetFieldCommand.for_element(doc, scene.menu_id, button.id, "locked", True, "")
            )
        elif change == "simulation":
            scene.set_simulation(True)
        elif change == "removal":
            ops.delete_elements(doc, scene.menu_id, [button.id])
        else:
            doc.undo_stack.push(
                SetFieldCommand.for_element(
                    doc, scene.menu_id, button.id, "thumbnail_title_id", None, ""
                )
            )
        assert scene.label_selected() is None
        if change != "removal":  # the item is gone with its parts
            assert not any(part.isVisible() for part in item.label_parts())

    def test_a_drag_given_up_writes_nothing(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        apart(doc, "below")
        item = self.clicked_twice(scene, mouse)
        mouse.press(plate_center(scene))
        mouse.move(60, 30)
        assert item.label_preview() is not None
        scene.cancel_gesture()  # a right click, a lost release, F5
        assert item.label_preview() is None
        mouse.release()
        assert doc.undo_stack.count() == 0

    def test_the_simulation_presses_a_button_by_its_plate(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        apart(doc, "below")
        activated: list[str] = []
        scene.buttonActivated.connect(activated.append)
        scene.set_simulation(True)
        mouse.click(plate_center(scene))
        assert activated == ["btn-play"]
        item = scene.item_for("btn-play")
        assert item is not None
        assert scene.display_state_for(item) is ButtonState.ACTIVATED

    def test_a_double_click_on_the_plate_asks_for_the_properties(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        apart(doc, "below")
        asked: list[str] = []
        scene.editRequested.connect(asked.append)
        mouse.double_click(plate_center(scene))
        assert asked == ["btn-play"]
        mouse.double_click(plate_center(scene))
        assert asked == ["btn-play", "btn-play"]


class TestWindow:
    @pytest.fixture
    def project(self, named_project: Project) -> Project:
        return named_project

    def test_delete_and_cut_keep_the_button_whose_label_is_selected(
        self, window: MainWindow, offscreen_clipboard: object
    ) -> None:
        doc = window.document
        apart(doc, "below")
        scene = window.current_scene()
        assert scene is not None
        scene.select_ids(["btn-play"])
        scene.select_label("btn-play")
        press(window, Qt.Key.Key_Delete, Qt.KeyboardModifier.NoModifier)
        window.cut_selection()
        window.delete_selection()
        assert menu_of(doc).get_element("btn-play") is not None
        assert window.statusBar().currentMessage()
        window.layers_context_menu()
        assert scene.label_selected() is None
