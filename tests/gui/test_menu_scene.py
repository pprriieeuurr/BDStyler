"""Editing scene: synchronization with the model, interactions, simulation, rendering."""

from __future__ import annotations

from collections.abc import Callable

import pytest
from PySide6.QtCore import QEvent, QPoint, QPointF, QRectF, Qt
from PySide6.QtGui import QImage, QKeyEvent, QPainter
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from bdstyler.bdmv.plan import compile_project
from bdstyler.core.playback import Playback, Player, Screen
from bdstyler.gui import operations as ops
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.menu_editor.geometry import HandleAnchor, resized_rect
from bdstyler.gui.menu_editor.items import ButtonItem, ElementItem
from bdstyler.gui.menu_editor.scene import MenuScene
from bdstyler.gui.menu_editor.view import MenuView
from bdstyler.gui.painting import paint_button
from bdstyler.models import Background, Button, ButtonState, ElementKind, MenuResolution, Rect


@pytest.fixture
def scene(doc: ProjectDocument) -> MenuScene:
    return MenuScene(doc, doc.project.menus[0].id)


def movie_state(scene: MenuScene) -> Playback:
    """The film of the sample project playing, started from the menu of ``scene``."""
    player = Player(compile_project(scene.document.project))
    player.show_menu(scene.menu_id)
    return player.activate("btn-play")


def key_event(
    key: Qt.Key, modifiers: Qt.KeyboardModifier = Qt.KeyboardModifier.NoModifier
) -> QKeyEvent:
    return QKeyEvent(QEvent.Type.KeyPress, key, modifiers)


class TestSync:
    def test_builds_one_item_per_element_at_the_right_place(self, scene: MenuScene) -> None:
        menu = scene.menu()
        assert menu is not None
        assert scene.sceneRect() == QRectF(0, 0, 1920, 1080)
        assert len(scene.items()) == len(menu.elements)
        for z, element in enumerate(menu.elements):
            item = scene.item_for(element.id)
            assert item is not None
            assert (item.pos().x(), item.pos().y()) == (element.rect.x, element.rect.y)
            assert item.zValue() == z

    def test_follows_model_changes(self, doc: ProjectDocument, scene: MenuScene) -> None:
        menu_id = scene.menu_id
        new = ops.new_element(ElementKind.SHAPE, doc.require_menu(menu_id), (500, 500))
        ops.add_element(doc, menu_id, new)
        item = scene.item_for(new.id)
        assert item is not None and item.zValue() == len(doc.require_menu(menu_id).elements) - 1

        ops.nudge_elements(doc, menu_id, [new.id], 15, 0)
        assert item.pos().x() == new.rect.x

        doc.undo_stack.undo()
        doc.undo_stack.undo()  # undoes the move then the addition
        assert scene.item_for(new.id) is None
        doc.undo_stack.redo()
        assert scene.item_for(new.id) is not None  # new item, same element

    def test_resolution_change_resizes_scene(self, doc: ProjectDocument, scene: MenuScene) -> None:
        doc.apply_menu_field(scene.menu_id, "resolution", MenuResolution.HD_720)
        assert scene.sceneRect() == QRectF(0, 0, 1280, 720)

    def test_reorder_updates_z_values(self, doc: ProjectDocument, scene: MenuScene) -> None:
        ops.reorder_elements(doc, scene.menu_id, ["btn-play"], "front")
        item = scene.item_for("btn-play")
        assert item is not None
        assert item.zValue() == len(doc.require_menu(scene.menu_id).elements) - 1

    def test_dispose_disconnects(self, doc: ProjectDocument, scene: MenuScene) -> None:
        scene.dispose()
        menu = doc.require_menu(scene.menu_id)
        ops.add_element(doc, scene.menu_id, ops.new_element(ElementKind.TEXT, menu, (100, 100)))
        assert len(scene.items()) == len(menu.elements) - 1  # no longer synchronized


class TestSelection:
    def test_selected_ids_follow_stacking_order(self, scene: MenuScene) -> None:
        scene.select_ids(["btn-extras", "btn-play"])
        assert scene.selected_ids() == ["btn-play", "btn-extras"]
        scene.clearSelection()
        assert scene.selected_ids() == []

    def test_handles_only_for_single_selection(self, scene: MenuScene) -> None:
        scene.select_ids(["btn-play"])
        item = scene.item_for("btn-play")
        assert item is not None and len(item.handles()) == 8
        assert all(h.isVisible() for h in item.handles())
        scene.select_ids(["btn-play", "btn-scenes"])
        assert not any(h.isVisible() for h in item.handles())

    def test_locked_element_has_no_handles(self, doc: ProjectDocument, scene: MenuScene) -> None:
        button = doc.require_menu(scene.menu_id).get_button("btn-play")
        assert button is not None
        button.locked = True
        doc.elementChanged.emit(scene.menu_id, "btn-play")
        scene.select_ids(["btn-play"])
        item = scene.item_for("btn-play")
        assert item is not None and not any(h.isVisible() for h in item.handles())
        assert not item.flags() & item.GraphicsItemFlag.ItemIsMovable


class TestConstraints:
    def test_snaps_to_grid_and_stays_inside(self, scene: MenuScene) -> None:
        item = scene.item_for("btn-play")
        assert item is not None
        assert scene.constrain_position(item, QPointF(103, 207)) == QPointF(100, 210)
        far = scene.constrain_position(item, QPointF(5000, -40))
        assert far == QPointF(1920 - item.size().width(), 0)

    def test_snap_can_be_disabled(self, scene: MenuScene) -> None:
        item = scene.item_for("btn-play")
        assert item is not None
        scene.set_snap(False)
        assert scene.constrain_position(item, QPointF(103, 207)) == QPointF(103, 207)


class TestCommit:
    def test_move_then_commit_is_one_undoable_step(
        self, doc: ProjectDocument, scene: MenuScene
    ) -> None:
        item = scene.item_for("btn-play")
        assert item is not None
        before = item.element.rect
        item.setPos(item.pos() + QPointF(40, 30))
        scene.commit_geometries([item])
        assert item.element.rect == before.moved(40, 30)
        assert doc.undo_stack.undoText() == "Déplacer"
        doc.undo_stack.undo()
        assert item.element.rect == before and item.pos() == QPointF(before.x, before.y)

    def test_commit_without_change_adds_no_command(
        self, doc: ProjectDocument, scene: MenuScene
    ) -> None:
        item = scene.item_for("btn-play")
        assert item is not None
        scene.commit_geometries([item])
        assert doc.undo_stack.count() == 0

    def test_resize_preview_is_painted_at_preview_size_and_commit_names_the_step(
        self, doc: ProjectDocument, scene: MenuScene
    ) -> None:
        item = scene.item_for("btn-play")
        assert item is not None
        rect = item.scene_rect()
        item.apply_scene_rect(QRectF(rect.left(), rect.top(), 300, 120))
        assert item.display_element().rect.width == 300  # the content follows the preview
        assert item.element.rect.width == 480  # the model has not moved
        scene.commit_geometries([item])
        assert item.element.rect.width == 300 and item.element.rect.height == 120
        assert doc.undo_stack.undoText() == "Redimensionner"

    def test_resized_rect_pure_function(self) -> None:
        start = QRectF(100, 100, 200, 100)
        bounds = QRectF(0, 0, 1920, 1080)
        se = resized_rect(start, HandleAnchor.SE, QPointF(50, 30), bounds=bounds)
        assert se == QRectF(100, 100, 250, 130)
        nw = resized_rect(start, HandleAnchor.NW, QPointF(-30, -20), bounds=bounds)
        assert nw == QRectF(70, 80, 230, 120)
        # minimum size: the moving edge stops
        tiny = resized_rect(start, HandleAnchor.E, QPointF(-500, 0), bounds=bounds, min_size=16)
        assert tiny.width() == 16 and tiny.left() == 100
        # limits of the frame
        clamped = resized_rect(start, HandleAnchor.SE, QPointF(5000, 5000), bounds=bounds)
        assert (clamped.right(), clamped.bottom()) == (1920, 1080)
        # snapping of the moving edges only
        snapped = resized_rect(start, HandleAnchor.E, QPointF(13, 99), bounds=bounds, grid=10)
        assert snapped == QRectF(100, 100, 210, 100)


class TestRealMouse:
    def test_dragging_an_item_with_the_mouse_moves_it_and_is_undoable(
        self, qapp: QApplication, doc: ProjectDocument, scene: MenuScene
    ) -> None:
        view = MenuView(scene)
        view.resize(1100, 700)
        view.show()
        qapp.processEvents()
        view.set_zoom(0.5)
        item = scene.item_for("btn-scenes")
        assert item is not None
        before = item.element.rect
        start = view.mapFromScene(item.mapToScene(item.boundingRect().center()))
        end = start + QPoint(40, 20)  # 40 screen px at 50 % = 80 menu px
        viewport = view.viewport()
        QTest.mousePress(viewport, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, start)
        QTest.mouseMove(viewport, end)
        QTest.mouseRelease(viewport, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, end)
        qapp.processEvents()
        assert item.element.rect == before.moved(80, 40)
        assert scene.selected_ids() == ["btn-scenes"]
        doc.undo_stack.undo()
        assert item.element.rect == before
        view.close()

    def test_a_ctrl_drag_of_an_element_that_is_not_selected_keeps_the_move(
        self, qapp: QApplication, doc: ProjectDocument, scene: MenuScene
    ) -> None:
        # Qt selects it at the first move only: it was not among the elements held at the
        # press, and went back to its place at the release.
        view = MenuView(scene)
        view.resize(1100, 700)
        view.show()
        qapp.processEvents()
        view.set_zoom(0.5)
        item = scene.item_for("btn-scenes")
        assert item is not None
        scene.clearSelection()
        before = item.element.rect
        start = view.mapFromScene(item.mapToScene(item.boundingRect().center()))
        end = start + QPoint(40, 20)
        viewport = view.viewport()
        ctrl = Qt.KeyboardModifier.ControlModifier
        QTest.mousePress(viewport, Qt.MouseButton.LeftButton, ctrl, start)
        QTest.mouseMove(viewport, end)
        QTest.mouseRelease(viewport, Qt.MouseButton.LeftButton, ctrl, end)
        qapp.processEvents()
        assert item.element.rect == before.moved(80, 40)
        doc.undo_stack.undo()
        assert item.element.rect == before
        view.close()

    def test_dragging_a_resize_handle_resizes_the_element(
        self, qapp: QApplication, doc: ProjectDocument, scene: MenuScene
    ) -> None:
        view = MenuView(scene)
        view.resize(1100, 700)
        view.show()
        qapp.processEvents()
        view.set_zoom(0.5)
        scene.select_ids(["btn-extras"])
        item = scene.item_for("btn-extras")
        assert item is not None
        handle = next(h for h in item.handles() if h.anchor is HandleAnchor.E)
        before = item.element.rect
        start = view.mapFromScene(handle.mapToScene(handle.rect().center()))
        end = start + QPoint(30, 0)  # 60 menu px
        viewport = view.viewport()
        QTest.mousePress(viewport, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, start)
        QTest.mouseMove(viewport, end)
        QTest.mouseRelease(viewport, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, end)
        qapp.processEvents()
        assert item.element.rect.width == before.width + 60
        assert item.element.rect.x == before.x
        view.close()

    @pytest.mark.parametrize(
        ("zoom", "move", "offset", "whole"),
        [
            pytest.param(2.0, 3, 1.5, 2, id="200%"),
            pytest.param(2.0, -3, -1.5, -1, id="200%-back"),
            pytest.param(0.8, 2, 2.5, 3, id="80%"),
            pytest.param(0.8, -2, -2.5, -2, id="80%-back"),
        ],
    )
    def test_a_drag_without_snapping_at_half_a_pixel_moves_without_resizing(
        self,
        qapp: QApplication,
        doc: ProjectDocument,
        scene: MenuScene,
        zoom: float,
        move: int,
        offset: float,
        whole: int,
    ) -> None:
        # at 200 % or 80 % a pixel of the screen is not a whole number of pixels of the menu: the
        # elements land on whole pixels, moved by the offset of the mouse rounded once (halves
        # going up), at their own sizes. Each edge used to be rounded on its own (halves to
        # even): an odd width or height came out a pixel narrower or wider, the step a resize.
        ops.set_geometries(doc, scene.menu_id, {"btn-play": Rect(160, 400, 481, 91)}, text="")
        doc.undo_stack.clear()
        view = MenuView(scene)
        view.resize(1100, 700)
        view.show()
        qapp.processEvents()
        view.set_zoom(zoom)
        scene.set_snap(False)
        scene.select_ids(["btn-play", "btn-scenes"])
        play, scenes = scene.item_for("btn-play"), scene.item_for("btn-scenes")
        assert play is not None and scenes is not None
        before = [play.element.rect, scenes.element.rect]
        view.centerOn(scenes.scene_rect().center())
        start = view.mapFromScene(scenes.scene_rect().center())
        end = start + QPoint(move, move)
        viewport = view.viewport()
        none = Qt.KeyboardModifier.NoModifier
        QTest.mousePress(viewport, Qt.MouseButton.LeftButton, none, start)
        QTest.mouseMove(viewport, end)
        assert play.pos() == QPointF(160 + offset, 400 + offset)  # the preview: the half pixel
        QTest.mouseRelease(viewport, Qt.MouseButton.LeftButton, none, end)
        qapp.processEvents()
        assert [play.element.rect, scenes.element.rect] == [r.moved(whole, whole) for r in before]
        assert play.pos() == QPointF(160 + whole, 400 + whole)  # the screen shows the model
        assert doc.undo_stack.count() == 1 and doc.undo_stack.undoText() == "Déplacer"
        doc.undo_stack.undo()
        assert [play.element.rect, scenes.element.rect] == before
        view.close()

    @pytest.mark.parametrize("second", [2, 4, -2])
    def test_a_drag_after_an_escape_keeps_the_size(
        self, qapp: QApplication, doc: ProjectDocument, scene: MenuScene, second: int
    ) -> None:
        # Escape gives up a drag that had taken the element half a pixel off its model at
        # 200 %: the next drag still lands on whole pixels at the element's own size (an even
        # number of pixels of the screen: a whole number of pixels of the menu, which would
        # leave half a pixel off an element left where Escape found it).
        ops.set_geometries(doc, scene.menu_id, {"btn-play": Rect(160, 400, 481, 91)}, text="")
        doc.undo_stack.clear()
        view = MenuView(scene)
        view.resize(1100, 700)
        view.show()
        qapp.processEvents()
        view.set_zoom(2.0)
        scene.set_snap(False)
        item = scene.item_for("btn-play")
        assert item is not None
        viewport = view.viewport()
        none, left = Qt.KeyboardModifier.NoModifier, Qt.MouseButton.LeftButton

        def centre() -> QPoint:
            middle = item.mapToScene(item.boundingRect().center())
            view.centerOn(middle)
            qapp.processEvents()
            return view.mapFromScene(middle)

        start = centre()
        QTest.mousePress(viewport, left, none, start)
        QTest.mouseMove(viewport, start + QPoint(1, 0))
        QTest.keyClick(view, Qt.Key.Key_Escape)
        QTest.mouseRelease(viewport, left, none, start + QPoint(1, 0))
        qapp.processEvents()
        start = centre()
        QTest.mousePress(viewport, left, none, start)
        QTest.mouseMove(viewport, start + QPoint(second, 0))
        QTest.mouseRelease(viewport, left, none, start + QPoint(second, 0))
        qapp.processEvents()
        rect = item.element.rect
        view.close()
        assert (rect.width, rect.height) == (481, 91)
        assert item.pos() == QPointF(rect.x, rect.y)  # the screen shows the model

    def test_a_drag_with_escape_leaves_the_element_drawn_where_the_model_has_it(
        self, qapp: QApplication, doc: ProjectDocument, scene: MenuScene
    ) -> None:
        # Escape gives the drag up: nothing is written, and the element is drawn back where the
        # model has it (tests/gui/test_lost_release.py: the mouse moving on after it).
        view, item, centre = self._shown(qapp, doc, scene, 2.0)
        none, left = Qt.KeyboardModifier.NoModifier, Qt.MouseButton.LeftButton
        start = centre()
        QTest.mousePress(view.viewport(), left, none, start)
        QTest.mouseMove(view.viewport(), start + QPoint(13, 0))
        QTest.keyClick(view, Qt.Key.Key_Escape)
        QTest.mouseRelease(view.viewport(), left, none, start + QPoint(13, 0))
        qapp.processEvents()
        view.close()
        assert item.element.rect == Rect(160, 400, 481, 91)
        assert item.pos() == QPointF(160, 400)
        assert doc.undo_stack.count() == 0

    @pytest.mark.parametrize("move", [0, 1])
    def test_an_arrow_key_while_the_button_is_held_leaves_the_element_drawn_where_it_is(
        self, qapp: QApplication, doc: ProjectDocument, scene: MenuScene, move: int
    ) -> None:
        # at 400 % a move of one pixel of the screen is a quarter of a pixel of the menu
        view, item, centre = self._shown(qapp, doc, scene, 4.0)
        none, left = Qt.KeyboardModifier.NoModifier, Qt.MouseButton.LeftButton
        start = centre()
        QTest.mousePress(view.viewport(), left, none, start)
        QTest.keyClick(view, Qt.Key.Key_Right)  # the arrow moves the model, and the item
        if move:
            QTest.mouseMove(view.viewport(), start + QPoint(move, 0))
        QTest.mouseRelease(view.viewport(), left, none, start + QPoint(move, 0))
        qapp.processEvents()
        view.close()
        assert item.element.rect == Rect(161, 400, 481, 91)
        assert item.pos() == QPointF(161, 400)  # not back where the press found it

    def test_a_click_puts_an_element_drawn_off_its_place_back_onto_it(
        self, qapp: QApplication, doc: ProjectDocument, scene: MenuScene
    ) -> None:
        # a drag whose release was lost (to another window) leaves the element drawn where the
        # mouse took it until the mouse moves over the canvas again: a click puts it back too,
        # unwritten
        view, item, centre = self._shown(qapp, doc, scene, 2.0)
        item.setPos(QPointF(160.5, 400))
        start = centre()
        QTest.mouseClick(
            view.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, start
        )
        qapp.processEvents()
        view.close()
        assert item.element.rect == Rect(160, 400, 481, 91)
        assert item.pos() == QPointF(160, 400)
        assert doc.undo_stack.count() == 0

    @pytest.mark.parametrize(("zoom", "move"), [(2.0, 2), (2.0, 41), (0.8, 2), (0.8, 20)])
    def test_an_element_left_at_another_size_by_a_resize_is_moved_at_its_own(
        self, qapp: QApplication, doc: ProjectDocument, scene: MenuScene, zoom: float, move: int
    ) -> None:
        # A resize whose release was lost (to another window) leaves the element drawn at the
        # size of the preview, which the model never had, until the mouse moves over the canvas
        # again: a drag at once moves it at its own.
        view, item, centre = self._shown(qapp, doc, scene, zoom)
        item.apply_scene_rect(QRectF(159.5, 400, 481.5, 90.75))
        none, left = Qt.KeyboardModifier.NoModifier, Qt.MouseButton.LeftButton
        start = centre()
        QTest.mousePress(view.viewport(), left, none, start)
        QTest.mouseMove(view.viewport(), start + QPoint(move, 0))
        QTest.mouseRelease(view.viewport(), left, none, start + QPoint(move, 0))
        qapp.processEvents()
        view.close()
        rect = item.element.rect
        assert (rect.width, rect.height) == (481, 91) and rect.x > 160
        assert item.pos() == QPointF(rect.x, rect.y)
        assert (item.size().width(), item.size().height()) == (481, 91)
        assert doc.undo_stack.undoText() == "Déplacer"

    @staticmethod
    def _shown(
        qapp: QApplication, doc: ProjectDocument, scene: MenuScene, zoom: float
    ) -> tuple[MenuView, ElementItem, Callable[[], QPoint]]:
        """The play button at (160, 400, 481, 91), shown at ``zoom`` with snapping off, and a
        function that centres the view on it and gives its centre on the screen."""
        ops.set_geometries(doc, scene.menu_id, {"btn-play": Rect(160, 400, 481, 91)}, text="")
        doc.undo_stack.clear()
        view = MenuView(scene)
        view.resize(1100, 700)
        view.show()
        qapp.processEvents()
        view.set_zoom(zoom)
        scene.set_snap(False)
        item = scene.item_for("btn-play")
        assert item is not None

        def centre() -> QPoint:
            middle = item.mapToScene(item.boundingRect().center())
            view.centerOn(middle)
            qapp.processEvents()
            return view.mapFromScene(middle)

        return view, item, centre


class TestViewBackground:
    """What the view itself paints: the background of the menu, then dark gray around it.

    ``QGraphicsView`` asks its scene for the background only while the view has no brush of its
    own, so rendering the scene (``TestRendering``) cannot tell: the view is looked at here.
    """

    @staticmethod
    def shown(qapp: QApplication, scene: MenuScene) -> MenuView:
        view = MenuView(scene)
        view.resize(1100, 700)
        view.show()
        qapp.processEvents()
        return view

    def test_the_view_paints_the_background_of_the_menu_and_gray_around_it(
        self, qapp: QApplication, doc: ProjectDocument, scene: MenuScene
    ) -> None:
        doc.require_menu(scene.menu_id).background = Background(color="#336699")
        view = self.shown(qapp, scene)
        image = view.viewport().grab().toImage()
        free = view.mapFromScene(QPointF(1500, 900))  # no element of the sample menu there
        assert image.pixelColor(free).name() == "#336699"
        assert image.pixelColor(2, 2).name() == "#1e1e1e"  # beyond the menu: above its frame
        view.close()

    def test_the_view_paints_the_grid_on_request(
        self, qapp: QApplication, doc: ProjectDocument, scene: MenuScene
    ) -> None:
        doc.require_menu(scene.menu_id).background = Background(color="#336699")
        view = self.shown(qapp, scene)
        view.set_zoom(1.0)  # at a smaller zoom the grid is too dense to be drawn
        start = view.mapFromScene(QPointF(1000, 800))

        def row(image: QImage) -> set[str]:
            return {image.pixelColor(start.x() + dx, start.y()).name() for dx in range(30)}

        assert row(view.viewport().grab().toImage()) == {"#336699"}
        scene.set_show_grid(True)
        qapp.processEvents()
        assert len(row(view.viewport().grab().toImage())) > 1  # the lines, lighter than the menu
        view.close()


class TestKeyboard:
    def test_arrows_nudge_and_shift_moves_by_ten(
        self, doc: ProjectDocument, scene: MenuScene
    ) -> None:
        scene.select_ids(["btn-play"])
        x = doc.require_menu(scene.menu_id).get_button("btn-play").rect.x  # type: ignore[union-attr]
        scene.keyPressEvent(key_event(Qt.Key.Key_Right))
        scene.keyPressEvent(key_event(Qt.Key.Key_Right, Qt.KeyboardModifier.ShiftModifier))
        assert doc.require_menu(scene.menu_id).get_button("btn-play").rect.x == x + 11  # type: ignore[union-attr]
        assert doc.undo_stack.count() == 1  # merged

    def test_delete_removes_selection_and_escape_clears_it(
        self, doc: ProjectDocument, scene: MenuScene
    ) -> None:
        scene.select_ids(["btn-extras"])
        scene.keyPressEvent(key_event(Qt.Key.Key_Delete))
        assert doc.require_menu(scene.menu_id).get_element("btn-extras") is None
        scene.select_ids(["btn-play"])
        scene.keyPressEvent(key_event(Qt.Key.Key_Escape))
        assert scene.selected_ids() == []


class TestSimulation:
    def test_remote_navigation_and_activation(self, scene: MenuScene) -> None:
        activated: list[str] = []
        scene.buttonActivated.connect(activated.append)
        scene.set_simulation(True)
        assert scene.simulation_focus() == "btn-play"  # default button
        play = scene.item_for("btn-play")
        scenes_item = scene.item_for("btn-scenes")
        assert isinstance(play, ButtonItem) and isinstance(scenes_item, ButtonItem)
        assert scene.display_state_for(play) is ButtonState.SELECTED
        assert scene.display_state_for(scenes_item) is ButtonState.NORMAL

        scene.keyPressEvent(key_event(Qt.Key.Key_Down))
        assert scene.simulation_focus() == "btn-scenes"
        scene.keyPressEvent(key_event(Qt.Key.Key_Left))  # no neighbor on the left: we stay
        assert scene.simulation_focus() == "btn-scenes"
        scene.keyPressEvent(key_event(Qt.Key.Key_Return))
        assert activated == ["btn-scenes"]
        assert scene.display_state_for(scenes_item) is ButtonState.ACTIVATED

        scene.set_simulation(False)
        assert scene.display_state_for(scenes_item) is ButtonState.NORMAL

    def test_items_are_not_editable_in_simulation(self, scene: MenuScene) -> None:
        scene.select_ids(["btn-play"])
        scene.set_simulation(True)
        item = scene.item_for("btn-play")
        assert item is not None
        assert scene.selected_ids() == []
        assert not item.flags() & item.GraphicsItemFlag.ItemIsMovable
        assert not item.flags() & item.GraphicsItemFlag.ItemIsSelectable

    def test_click_selects_and_activates(self, scene: MenuScene) -> None:
        activated: list[str] = []
        scene.buttonActivated.connect(activated.append)
        scene.set_simulation(True)
        scene.simulate_click("btn-extras")
        assert scene.simulation_focus() == "btn-extras" and activated == ["btn-extras"]

    def test_the_other_keys_of_the_remote_go_to_the_window(self, scene: MenuScene) -> None:
        pressed: list[str] = []
        scene.remotePressed.connect(pressed.append)
        scene.set_simulation(True)
        for k in (Qt.Key.Key_Home, Qt.Key.Key_PageDown, Qt.Key.Key_PageUp, Qt.Key.Key_End):
            event = key_event(k)
            scene.keyPressEvent(event)
            assert event.isAccepted()
        assert pressed == ["top_menu", "next_chapter", "previous_chapter", "end"]
        other = key_event(Qt.Key.Key_A)
        scene.keyPressEvent(other)
        assert not other.isAccepted() and len(pressed) == 4

    def test_a_movie_hides_the_menu(self, scene: MenuScene) -> None:
        activated: list[str] = []
        scene.buttonActivated.connect(activated.append)
        scene.set_simulation(True)
        movie = movie_state(scene)
        scene.set_playback(movie)
        assert scene.playback() is movie
        assert scene.playback_texts() == [
            "Film",
            "Chapitre 1 sur 2 · 0:00",
            "Audio : piste 1 (und) · Sous-titres : aucun",
            "Pg préc. / Pg suiv. : chapitres · Fin : fin du titre · Origine : Top Menu",
        ]
        for k in (Qt.Key.Key_Down, Qt.Key.Key_Return):  # taken, but the menu is not there
            event = key_event(k)
            scene.keyPressEvent(event)
            assert event.isAccepted()
        scene.simulate_click("btn-extras")
        assert scene.simulation_focus() == "btn-play" and activated == []
        scene.set_playback(Playback(Screen.MENU))  # the player shows a menu: this one, unhidden
        assert scene.playback() is None
        scene.keyPressEvent(key_event(Qt.Key.Key_Down))
        assert scene.simulation_focus() == "btn-scenes"

    def test_the_stop_and_its_key(self, scene: MenuScene) -> None:
        scene.set_simulation(True)
        scene.set_playback(Playback(Screen.STOPPED, notes=("Note",)))
        assert scene.playback_texts() == ["Lecture arrêtée", "⚠ Note", "Origine : Top Menu"]

    def test_a_menu_entered_again_starts_from_its_default_button(self, scene: MenuScene) -> None:
        scene.set_simulation(True)
        scene.keyPressEvent(key_event(Qt.Key.Key_Down))
        scene.set_playback(movie_state(scene))
        scene.restart_simulation()
        assert scene.simulation_focus() == "btn-play" and scene.playback() is None

    def test_nothing_is_played_outside_the_simulation(self, scene: MenuScene) -> None:
        scene.set_playback(movie_state(scene))  # editing: the menu stays shown
        assert scene.playback() is None
        scene.set_simulation(True)
        scene.set_playback(movie_state(scene))
        scene.set_simulation(False)
        assert scene.playback() is None and scene.playback_texts() == []

    def test_preview_state_applies_to_every_button_in_edit_mode(self, scene: MenuScene) -> None:
        item = scene.item_for("btn-play")
        assert isinstance(item, ButtonItem)
        scene.set_preview_state(ButtonState.ACTIVATED)
        assert scene.display_state_for(item) is ButtonState.ACTIVATED


class TestRendering:
    def render(self, scene: MenuScene) -> QImage:
        image = QImage(960, 540, QImage.Format.Format_ARGB32_Premultiplied)
        image.fill(0)
        painter = QPainter(image)
        scene.render(painter, QRectF(0, 0, 960, 540), scene.sceneRect())
        painter.end()
        return image

    def test_a_movie_and_the_stop_are_drawn_over_the_menu(self, scene: MenuScene) -> None:
        scene.set_simulation(True)
        menu = self.render(scene)
        scene.set_playback(movie_state(scene))
        movie = self.render(scene)
        band = menu.pixelColor(10, 50)  # the blue band at the top of the menu: hidden
        assert movie.pixelColor(10, 50).lightness() < band.lightness() // 3
        scene.set_playback(Playback(Screen.STOPPED))
        stopped = self.render(scene)
        assert stopped.pixelColor(10, 50) == movie.pixelColor(10, 50)
        assert stopped != movie  # the texts differ, and the chapters are gone

    def test_scene_renders_with_every_overlay_enabled(self, scene: MenuScene) -> None:
        scene.set_show_grid(True)
        scene.set_show_safe_area(True)
        scene.set_show_navigation(True)
        scene.select_ids(["btn-scenes"])
        image = self.render(scene)
        assert not image.isNull()
        assert image.pixelColor(480, 270).alpha() == 255  # the background covers the whole frame

    def test_button_states_render_differently(self, qapp: QApplication) -> None:
        button = Button(rect=Rect(0, 0, 200, 80), label="OK")
        images = []
        for state in ButtonState:
            image = QImage(200, 80, QImage.Format.Format_ARGB32_Premultiplied)
            image.fill(0)
            painter = QPainter(image)
            paint_button(painter, button, state)
            painter.end()
            images.append(image.bits().tobytes())
        assert len(set(images)) == 3  # three distinct appearances

    def test_transparent_button_style_leaves_alpha_zero(self, qapp: QApplication) -> None:
        button = Button(rect=Rect(0, 0, 100, 60), label="")
        for style in (button.style.normal, button.style.selected, button.style.activated):
            style.fill = "#00000000"
            style.border_width = 0
        image = QImage(100, 60, QImage.Format.Format_ARGB32_Premultiplied)
        image.fill(0)
        painter = QPainter(image)
        paint_button(painter, button, ButtonState.SELECTED)
        painter.end()
        assert image.pixelColor(50, 30).alpha() == 0
