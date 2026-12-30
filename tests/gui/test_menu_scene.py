"""Editing scene: synchronization with the model, interactions, simulation, rendering."""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtCore import QEvent, QPoint, QPointF, QRectF, Qt
from PySide6.QtGui import QImage, QKeyEvent, QPainter
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from bdstyler.bdmv.plan import compile_project
from bdstyler.core.playback import Playback, Player, Screen
from bdstyler.core.snapping import safe_area_lines
from bdstyler.gui import operations as ops
from bdstyler.gui.design import tokens
from bdstyler.gui.design.tokens import current
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.menu_editor import scene as scene_module
from bdstyler.gui.menu_editor.geometry import HandleAnchor, resized_rect
from bdstyler.gui.menu_editor.items import ButtonItem
from bdstyler.gui.menu_editor.scene import MenuScene
from bdstyler.gui.menu_editor.view import MenuView
from bdstyler.gui.painting import paint_button
from bdstyler.models import (
    Background,
    BackgroundKind,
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
    """What the view itself paints: the background of the menu, then the canvas of the interface
    around it.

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

    def test_the_view_paints_the_background_of_the_menu_and_the_canvas_around_it(
        self, qapp: QApplication, doc: ProjectDocument, scene: MenuScene
    ) -> None:
        doc.require_menu(scene.menu_id).background = Background(color="#336699")
        view = self.shown(qapp, scene)
        image = view.viewport().grab().toImage()
        free = view.mapFromScene(QPointF(1500, 900))  # no element of the sample menu there
        assert image.pixelColor(free).name() == "#336699"
        assert image.pixelColor(2, 2).name() == current().canvas  # beyond the menu and its shadow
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
        ("theme", "color", "darker"),
        [
            (tokens.DARK, "#00000000", False),  # the dark canvas shows: white lines
            (tokens.DARK, "#FFFFFF20", False),
            (tokens.LIGHT, "#00000000", True),  # the light one: black lines
            (tokens.LIGHT, "#FFFFFF20", True),
        ],
    )
    def test_the_grid_stands_out_through_a_clear_background(
        self,
        qapp: QApplication,
        doc: ProjectDocument,
        scene: MenuScene,
        monkeypatch: pytest.MonkeyPatch,
        theme: tokens.Theme,
        color: str,
        darker: bool,
    ) -> None:
        monkeypatch.setattr(tokens, "_current", theme)
        doc.require_menu(scene.menu_id).background = Background(color=color)
        view = self.shown(qapp, scene)
        view.set_zoom(1.0)  # at a smaller zoom the grid is too dense to be drawn
        start = view.mapFromScene(QPointF(1000, 800))  # no element of the sample menu there

        def row(image: QImage) -> list[int]:
            return [image.pixelColor(start.x() + dx, start.y()).lightness() for dx in range(30)]

        plain = row(view.viewport().grab().toImage())
        scene.set_show_grid(True)
        qapp.processEvents()
        lines = row(view.viewport().grab().toImage())
        if darker:
            assert min(lines) < min(plain)
        else:
            assert max(lines) > max(plain)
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
        for k in (
            Qt.Key.Key_Home,
            Qt.Key.Key_PageDown,
            Qt.Key.Key_PageUp,
            Qt.Key.Key_End,
            Qt.Key.Key_P,
        ):
            event = key_event(k)
            scene.keyPressEvent(event)
            assert event.isAccepted()
        assert pressed == ["top_menu", "next_chapter", "previous_chapter", "end", "popup"]
        other = key_event(Qt.Key.Key_A)
        scene.keyPressEvent(other)
        assert not other.isAccepted() and len(pressed) == 5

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


def drawn(scene: MenuScene, width: int = 960, height: int = 540) -> QImage:
    """The menu as the scene draws it, by itself, at this size."""
    image = QImage(width, height, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(0)
    painter = QPainter(image)
    scene.render(painter, QRectF(0, 0, width, height), scene.sceneRect())
    painter.end()
    return image


class TestThePopupMenuOfATitle:
    """The movie is behind it: the editor draws what stands for the movie, and the simulation the
    movie that plays."""

    KEYS = "Pg préc. / Pg suiv. : chapitres · Fin : fin du titre · Début : Top Menu"

    @pytest.fixture
    def popup(self, doc: ProjectDocument) -> MenuScene:
        """The scene of the standard pop-up menu of the film: chapters 1 and 2, main menu, close."""
        return MenuScene(doc, ops.add_popup(doc, doc.project.titles[0].id))

    @staticmethod
    def buttons(popup: MenuScene) -> dict[str, str]:
        """The identifiers of its buttons, by their labels."""
        menu = popup.menu()
        assert menu is not None
        return {button.label: button.id for button in menu.buttons()}

    @staticmethod
    def playing(popup: MenuScene) -> Player:
        """A player at the start of the film, its pop-up menu open."""
        player = Player(compile_project(popup.document.project))
        player.show_popup(popup.document.project.titles[0].id)
        return player

    def test_the_focus_leaves_a_button_that_goes(
        self, doc: ProjectDocument, popup: MenuScene
    ) -> None:
        """A menu made again while it is simulated: the default button has the focus once the one
        that had it is gone."""
        popup.set_simulation(True)
        popup.keyPressEvent(key_event(Qt.Key.Key_Down))
        assert popup.simulation_focus() == self.buttons(popup)["Bonus"]
        ops.delete_title(doc, doc.project.titles[1].id)
        menu = popup.menu()
        assert menu is not None and "Bonus" not in self.buttons(popup)
        default = menu.default_button()
        assert default is not None and popup.simulation_focus() == default.id

    def test_it_is_edited_as_the_menus_of_the_disc(
        self, doc: ProjectDocument, scene: MenuScene, popup: MenuScene
    ) -> None:
        menu = popup.menu()
        assert menu is doc.project.titles[0].popup and menu is not None
        assert popup.is_popup() and not scene.is_popup()
        assert popup.sceneRect() == QRectF(0, 0, 1920, 1080)
        close = self.buttons(popup)["Fermer"]
        item = popup.item_for(close)
        assert item is not None and len(popup.items()) == len(menu.elements)
        left = item.pos().x()
        popup.select_ids([close])
        popup.keyPressEvent(key_event(Qt.Key.Key_Left))
        assert item.pos().x() == left - 1 and item.element.rect.x == left - 1

    def test_the_place_of_the_movie_is_behind_it_whatever_background_it_has(
        self, popup: MenuScene, tmp_path: Path
    ) -> None:
        """The disc has no background there: one that the menu still has is not drawn."""
        menu = popup.menu()
        assert menu is not None
        usual = drawn(popup)
        corner = usual.pixelColor(4, 4)
        assert corner.alpha() == 255 and 0 < corner.lightness() < 100  # neither black nor clear
        words = {usual.pixelColor(x, y).name() for x in range(300, 660) for y in range(50, 130)}
        assert len(words) > 3  # it says what will be there
        menu.background = Background(color="#FFFFFF")
        assert drawn(popup) == usual
        menu.background = Background(
            kind=BackgroundKind.IMAGE, image_path=tmp_path / "gone.png", color="#FF0000"
        )
        assert drawn(popup) == usual

    def test_the_grid_is_the_one_of_a_dark_background(
        self, doc: ProjectDocument, scene: MenuScene, popup: MenuScene
    ) -> None:
        lighter = {}
        for name, each in (("disc", scene), ("pop-up", popup)):
            menu = each.menu()
            assert menu is not None
            menu.elements.clear()
            menu.background = Background(color="#FFFFFF")
            each.set_grid_size(40)
            each.set_show_grid(True)
            image = drawn(each)
            line, beside = image.pixelColor(20, 330), image.pixelColor(30, 330)
            assert line != beside
            lighter[name] = line.lightness() > beside.lightness()
        assert lighter == {"disc": False, "pop-up": True}  # both menus are white

    def test_the_movie_is_behind_it_while_it_is_open(self, popup: MenuScene) -> None:
        activated: list[str] = []
        popup.buttonActivated.connect(activated.append)
        popup.set_simulation(True)
        state = self.playing(popup).state
        popup.set_playback(state)
        assert popup.film() is state and popup.playback() is None
        assert popup.playback_texts() == [
            "Film",
            "Chapitre 1 sur 2 · 0:00",
            "Audio : piste 1 (und) · Sous-titres : aucun",
            "Flèches, Entrée : boutons du menu · P : fermer le menu pop-up",
        ]
        ids = self.buttons(popup)
        assert popup.simulation_focus() == ids["1"]  # its buttons have the keys
        popup.keyPressEvent(key_event(Qt.Key.Key_Right))
        popup.keyPressEvent(key_event(Qt.Key.Key_Return))
        popup.simulate_click(ids["Fermer"])
        assert activated == [ids["2"], ids["Fermer"]]

    def test_the_movie_covers_it_once_it_is_closed(self, popup: MenuScene) -> None:
        activated: list[str] = []
        popup.buttonActivated.connect(activated.append)
        popup.set_simulation(True)
        player = self.playing(popup)
        popup.set_playback(player.state)
        closed = player.popup_key()
        popup.set_playback(closed)
        assert popup.playback() is closed and popup.film() is None
        assert popup.playback_texts()[-1] == f"{self.KEYS} · P : menu pop-up"
        focus = popup.simulation_focus()
        for k in (Qt.Key.Key_Right, Qt.Key.Key_Return):
            popup.keyPressEvent(key_event(k))
        popup.simulate_click(self.buttons(popup)["Fermer"])
        assert popup.simulation_focus() == focus and activated == []

    def test_the_movie_is_drawn_behind_its_buttons_or_over_them(self, popup: MenuScene) -> None:
        popup.set_simulation(True)
        player = self.playing(popup)
        popup.set_playback(player.state)
        opened = drawn(popup)
        popup.set_playback(player.popup_key())
        closed = drawn(popup)
        menu = popup.menu()
        assert menu is not None
        center = menu.buttons()[0].rect.center
        x, y = round(center[0] / 2), round(center[1] / 2) - 12  # above the number of the button
        assert opened.pixelColor(4, 4) == closed.pixelColor(4, 4)  # the screen of the movie
        assert opened.pixelColor(4, 4).lightness() < 20
        assert closed.pixelColor(x, y) == closed.pixelColor(4, 4)
        assert opened.pixelColor(x, y).lightness() > 60  # the button selected, on the movie

    def test_open_over_its_movie_it_is_not_the_menu_of_another_tab(
        self, scene: MenuScene, popup: MenuScene
    ) -> None:
        """A menu of the disc whose tab is shown has the movie over it, whatever is open there."""
        scene.set_simulation(True)
        state = self.playing(popup).state
        scene.set_playback(state)
        assert scene.playback() is state and scene.film() is None

    def test_leaving_the_simulation_leaves_the_movie(self, popup: MenuScene) -> None:
        usual = drawn(popup)
        popup.set_playback(self.playing(popup).state)  # editing: nothing is played
        assert popup.film() is None and drawn(popup) == usual
        popup.set_simulation(True)
        popup.set_playback(self.playing(popup).state)
        popup.set_simulation(False)
        assert popup.film() is None and popup.playback_texts() == []
        assert drawn(popup) == usual

    def test_the_key_is_said_during_a_movie_that_has_one_only(
        self, doc: ProjectDocument, scene: MenuScene, popup: MenuScene
    ) -> None:
        scene.set_simulation(True)
        player = Player(compile_project(doc.project))
        for title, keys in zip(
            doc.project.titles, (f"{self.KEYS} · P : menu pop-up", self.KEYS), strict=True
        ):
            player.show_menu(scene.menu_id)
            [button] = [
                each
                for each in doc.project.menus[0].buttons()
                if any(action.title_id == title.id for action in each.actions)
            ]
            scene.set_playback(player.activate(button.id))
            assert scene.playback_texts()[-1] == keys


class TestRendering:
    def render(self, scene: MenuScene) -> QImage:
        return drawn(scene)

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

    def test_the_navigation_arrows_go_around_a_name_apart(
        self, doc: ProjectDocument, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        menu = doc.project.menus[0]
        button = menu.get_button("btn-play")
        assert button is not None
        button.thumbnail_title_id = doc.project.titles[0].id
        button.label_rect = Rect(button.rect.width + 10, 0, 300, button.rect.height)
        scene = MenuScene(doc, menu.id)
        whole = button.footprint()
        boxes: list[QRectF] = []
        for name in ("_edge_midpoint", "_boundary_entry"):
            real = getattr(scene_module, name)

            def seen(first: object, second: object, real: object = real) -> object:
                boxes.extend(each for each in (first, second) if isinstance(each, QRectF))
                return real(first, second)

            monkeypatch.setattr(scene_module, name, seen)
        scene.set_show_navigation(True)
        self.render(scene)
        expected = QRectF(whole.x, whole.y, whole.width, whole.height)
        assert expected in boxes
        assert (
            QRectF(button.rect.x, button.rect.y, button.rect.width, button.rect.height) not in boxes
        )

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
