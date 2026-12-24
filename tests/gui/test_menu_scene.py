"""Editing scene: synchronization with the model, interactions, simulation, rendering."""

from __future__ import annotations

import pytest
from PySide6.QtCore import QEvent, QPoint, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QKeyEvent, QPainter, QPalette
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from bdstyler.bdmv.plan import compile_project
from bdstyler.core.playback import Playback, Player, Screen
from bdstyler.core.snapping import safe_area_lines
from bdstyler.gui import operations as ops
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.menu_editor.geometry import HandleAnchor, resized_rect
from bdstyler.gui.menu_editor.items import ButtonItem
from bdstyler.gui.menu_editor.scene import MenuScene
from bdstyler.gui.menu_editor.view import MenuView
from bdstyler.gui.painting import paint_button
from bdstyler.gui.qt_utils import to_qcolor
from bdstyler.models import (
    Background,
    Button,
    ButtonState,
    ElementKind,
    MenuResolution,
    Project,
    Rect,
)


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
        # 40 and 50 screen px at 50 % = 80 and 100 menu px: no line of the menu is within 12 menu
        # px (6 screen px) of the element there, so nothing snaps it but the grid
        end = start + QPoint(40, 50)
        viewport = view.viewport()
        QTest.mousePress(viewport, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, start)
        QTest.mouseMove(viewport, end)
        QTest.mouseRelease(viewport, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, end)
        qapp.processEvents()
        assert item.element.rect == before.moved(80, 100)
        assert scene.selected_ids() == ["btn-scenes"]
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

    @pytest.mark.parametrize(
        ("color", "around", "darker"),
        [
            ("#FFFFFF", None, True),  # black lines on a light menu, where white ones do not show
            ("#E8DCC0", None, True),
            ("#336699", None, False),
            ("#FFFFFF20", None, False),  # a white that barely covers the dark gray of the view
            # the light theme of the modern window shows its light gray through a clear color
            ("#FFFFFF20", "#e4e6ea", True),
            ("#00000000", "#e4e6ea", True),
        ],
    )
    def test_the_grid_stands_out_on_light_and_on_dark_menus(
        self,
        qapp: QApplication,
        doc: ProjectDocument,
        scene: MenuScene,
        color: str,
        around: str | None,
        darker: bool,
    ) -> None:
        doc.require_menu(scene.menu_id).background = Background(color=color)
        view = self.shown(qapp, scene)
        if around is not None:  # as ModernWindow._style_view colors the view and its viewport
            for widget in (view, view.viewport()):
                colors = widget.palette()
                colors.setColor(QPalette.ColorRole.Base, QColor(around))
                widget.setPalette(colors)
        view.set_zoom(1.0)
        start = view.mapFromScene(QPointF(1000, 800))  # no element of the sample menu there

        def row() -> list[int]:
            qapp.processEvents()
            image = view.viewport().grab().toImage()
            return [image.pixelColor(start.x() + dx, start.y()).lightness() for dx in range(30)]

        plain = row()
        assert len(set(plain)) == 1
        scene.set_show_grid(True)
        differences = [value - plain[0] for value in row() if value != plain[0]]
        # seen, not guessed at: an antialiased line is spread over two pixels of the screen
        assert any(abs(difference) >= 5 for difference in differences)
        assert all((difference < 0) is darker for difference in differences)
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
            "Pg préc. / Pg suiv. : chapitres · Fin : fin du titre · Début : Top Menu",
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
        assert scene.playback_texts() == ["Lecture arrêtée", "⚠ Note", "Début : Top Menu"]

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

    def test_the_safe_areas_are_drawn_where_elements_snap_to(self, qapp: QApplication) -> None:
        document = ProjectDocument(Project.new())
        scene = MenuScene(document, document.project.menus[0].id)
        scene.set_show_safe_area(True)
        image = QImage(1920, 1080, QImage.Format.Format_ARGB32_Premultiplied)
        image.fill(0)
        painter = QPainter(image)
        scene.render(painter, QRectF(0, 0, 1920, 1080), scene.sceneRect())
        painter.end()
        background = image.pixelColor(900, 500)
        lines = safe_area_lines(1920, 1080)
        # a dashed line is not drawn on every pixel: look along a stretch of it
        columns = {
            x
            for x in range(1, 1920)
            if any(image.pixelColor(x, y) != background for y in range(100, 140))
        }
        rows = {
            y
            for y in range(1, 1080)
            if any(image.pixelColor(x, y) != background for x in range(500, 540))
        }
        assert columns == {int(line.position) for line in lines if line.axis == "x"}
        assert rows == {int(line.position) for line in lines if line.axis == "y"}

    @pytest.mark.parametrize("shown", ["set_show_grid", "set_show_safe_area", None])
    def test_the_simulation_draws_no_line_of_the_editor(
        self, qapp: QApplication, shown: str | None
    ) -> None:
        """The screen of a player: neither the grid, the safe areas nor the edge of the menu."""
        document = ProjectDocument(Project.new())
        scene = MenuScene(document, document.project.menus[0].id)
        if shown is not None:
            getattr(scene, shown)(True)

        def render() -> QImage:  # at 100 %, where the grid is drawn
            image = QImage(1920, 1080, QImage.Format.Format_ARGB32_Premultiplied)
            image.fill(0)
            painter = QPainter(image)
            scene.render(painter, QRectF(0, 0, 1920, 1080), scene.sceneRect())
            painter.end()
            return image

        bare = QImage(1920, 1080, QImage.Format.Format_ARGB32_Premultiplied)
        bare.fill(to_qcolor(document.project.menus[0].background.color))  # no element
        assert render() != bare  # editing: the lines are there
        scene.set_simulation(True)
        assert render() == bare
        scene.set_simulation(False)
        assert render() != bare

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
