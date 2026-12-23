"""A drag that follows a click at once, with the real mouse.

Qt sends the second press of a double click as a double click, not as a press. The menu editor
took a drag from a press only: a drag that followed a click at once (click an element, or add it
with Ctrl, then drag) moved the elements on the screen and wrote nothing, and they were back where
they had been at the next change of the project. The second press also asked for the properties,
whose pane in the modern interface, when hidden, opened and changed the size of the canvas under
the drag; and it went past a guide to the element that the guide lies over.
"""

from __future__ import annotations

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from bdstyler.gui import guide_ops
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.main_window import MainWindow
from bdstyler.gui.menu_editor.scene import MenuScene
from bdstyler.gui.menu_editor.view import MenuView
from bdstyler.models import GuideOrientation, Rect

from .conftest import BUTTONS, NO_KEYS, Mouse, Place
from .editor_support import lock, rect_of
from .test_lost_release import at_rest

CTRL = Qt.KeyboardModifier.ControlModifier
PLAY, SCENES, _EXTRAS = BUTTONS
TITLE, LOGO = "titre", "logo"


@pytest.fixture
def scene(editor_view: MenuView) -> MenuScene:
    scene = editor_view.menu_scene
    scene.set_snap(False)  # what a drag moves is where the mouse puts it
    return scene


@pytest.fixture
def asked(scene: MenuScene) -> list[str]:
    """The elements whose properties have been asked for."""
    requests: list[str] = []
    scene.editRequested.connect(requests.append)
    return requests


def second_press(mouse: Mouse, keys: Qt.KeyboardModifier = NO_KEYS) -> None:
    """A press where the last click was, at once: as Qt sends it, a double click."""
    QTest.mouseDClick(mouse.view.viewport(), Qt.MouseButton.LeftButton, keys, mouse.last)


def drag_after_click(
    mouse: Mouse, place: Place, dx: int, dy: int, keys: Qt.KeyboardModifier = NO_KEYS
) -> None:
    """A click on ``place``, then at once a drag of ``dx``, ``dy`` screen pixels from there."""
    mouse.click(place, keys)
    second_press(mouse, keys)
    mouse.move(dx // 2, dy // 2)
    mouse.move(dx - dx // 2, dy - dy // 2)
    mouse.release(keys)


@pytest.mark.usefixtures("named_project")
class TestADragThatFollowsAClick:
    def test_it_moves_the_element_and_asks_for_nothing(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse, asked: list[str]
    ) -> None:
        play, steps = rect_of(doc, PLAY), doc.undo_stack.count()
        drag_after_click(mouse, PLAY, 40, 20)  # 80 × 40 menu pixels
        assert rect_of(doc, PLAY) == play.moved(80, 40)
        assert doc.undo_stack.count() == steps + 1
        assert asked == []
        at_rest(scene)

    def test_with_ctrl_it_moves_the_selection(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        title, logo, steps = rect_of(doc, TITLE), rect_of(doc, LOGO), doc.undo_stack.count()
        mouse.click(TITLE)
        drag_after_click(mouse, LOGO, 20, 10, CTRL)  # added, then dragged with the title
        assert scene.selected_ids() == [TITLE, LOGO]
        assert rect_of(doc, TITLE) == title.moved(40, 20)
        assert rect_of(doc, LOGO) == logo.moved(40, 20)
        assert doc.undo_stack.count() == steps + 1
        at_rest(scene)

    @pytest.mark.usefixtures("grouped_project")
    def test_it_moves_a_whole_group(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        before = [rect_of(doc, element_id) for element_id in BUTTONS]
        drag_after_click(mouse, PLAY, 40, 0)
        assert scene.selected_ids() == list(BUTTONS)
        assert [rect_of(doc, element_id) for element_id in BUTTONS] == [
            rect.moved(80, 0) for rect in before
        ]
        at_rest(scene)

    def test_it_takes_a_guide_that_lies_over_the_element(
        self, doc: ProjectDocument, editor_view: MenuView, scene: MenuScene, mouse: Mouse
    ) -> None:
        assert guide_ops.add_guide(doc, scene.menu_id, GuideOrientation.VERTICAL, 300)
        editor_view.set_rulers_visible(True)
        QApplication.processEvents()
        play = rect_of(doc, PLAY)
        drag_after_click(mouse, (300.0, 445.0), 30, 0)  # on the guide, over the button
        assert [guide.position for guide in doc.require_menu(scene.menu_id).guides] == [360]
        assert rect_of(doc, PLAY) == play
        at_rest(scene)

    def test_a_handle_still_resizes_the_element_in_one_step(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        logo, steps = rect_of(doc, LOGO), doc.undo_stack.count()
        right = (logo.x + logo.width - 2.0, logo.y + logo.height / 2)  # on the E handle
        drag_after_click(mouse, right, 20, 0)  # the click selects, the handle shows: 40 wider
        assert rect_of(doc, LOGO) == Rect(logo.x, logo.y, logo.width + 40, logo.height)
        assert doc.undo_stack.count() == steps + 1
        at_rest(scene)

    def test_a_locked_element_stays_and_asks_for_nothing(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse, asked: list[str]
    ) -> None:
        lock(doc, PLAY)
        play, steps = rect_of(doc, PLAY), doc.undo_stack.count()
        drag_after_click(mouse, PLAY, 40, 20)  # a drag of what does not move: not a double click
        assert rect_of(doc, PLAY) == play
        assert doc.undo_stack.count() == steps
        assert asked == []
        at_rest(scene)

    def test_like_any_press_it_gives_up_a_drag_whose_release_was_lost(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        play, steps = rect_of(doc, PLAY), doc.undo_stack.count()
        mouse.press(PLAY)
        mouse.move(20, 10)  # dragged, and the release goes elsewhere
        second_press(mouse)  # the drag is given up, and another one begins
        mouse.move(20, 0)
        mouse.release()
        assert rect_of(doc, PLAY) == play.moved(40, 0)
        assert doc.undo_stack.count() == steps + 1
        at_rest(scene)


@pytest.mark.usefixtures("named_project")
class TestASecondPressOnNoElement:
    def test_from_an_empty_spot_it_draws_a_selection(
        self, scene: MenuScene, mouse: Mouse, asked: list[str]
    ) -> None:
        mouse.click((1100.0, 900.0))  # nothing is there
        second_press(mouse)
        mouse.move(-250, -175)
        mouse.move(-250, -175)  # over the three buttons
        mouse.release()
        assert set(BUTTONS) <= set(scene.selected_ids())
        assert asked == []
        at_rest(scene)

    def test_with_the_middle_button_it_pans_even_over_an_element(
        self, editor_view: MenuView, scene: MenuScene, mouse: Mouse, asked: list[str]
    ) -> None:
        editor_view.set_zoom(1.0)  # the menu is larger than the view
        QApplication.processEvents()
        bar, viewport = editor_view.horizontalScrollBar(), editor_view.viewport()
        bar.setValue(bar.minimum())
        middle, at = Qt.MouseButton.MiddleButton, mouse.at(PLAY)
        start, there = bar.value(), at - QPoint(50, 0)
        QTest.mouseClick(viewport, middle, NO_KEYS, at)
        QTest.mouseDClick(viewport, middle, NO_KEYS, at)
        QTest.mouseMove(viewport, there)
        QTest.mouseRelease(viewport, middle, NO_KEYS, there)
        assert bar.value() == start + 50
        assert asked == []


@pytest.mark.usefixtures("named_project")
class TestADoubleClick:
    def test_it_asks_for_the_properties_once_the_button_is_up(
        self, scene: MenuScene, mouse: Mouse, asked: list[str]
    ) -> None:
        mouse.click(PLAY)
        second_press(mouse)
        assert asked == []  # a pane that opens now would move the menu under the mouse
        mouse.release()
        assert asked == [PLAY]

    def test_a_mouse_that_moved_too_little_for_a_drag_moves_nothing(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse, asked: list[str]
    ) -> None:
        play, steps = rect_of(doc, PLAY), doc.undo_stack.count()
        drag_after_click(mouse, PLAY, 4, 2)  # less than the distance that begins a drag
        assert rect_of(doc, PLAY) == play
        assert doc.undo_stack.count() == steps
        assert asked == [PLAY]
        at_rest(scene)

    def test_the_elements_do_not_move_under_a_mouse_that_is_short_of_a_drag(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        play = rect_of(doc, PLAY)
        mouse.click(PLAY)
        second_press(mouse)
        item = scene.item_for(PLAY)
        assert item is not None
        where = item.pos()
        mouse.move(4, 2)  # less than the distance that begins a drag: nothing is shown moving
        assert item.pos() == where
        mouse.release()
        assert rect_of(doc, PLAY) == play
        at_rest(scene)

    def test_given_up_with_escape_it_asks_for_nothing(
        self, editor_view: MenuView, scene: MenuScene, mouse: Mouse, asked: list[str]
    ) -> None:
        mouse.click(PLAY)
        second_press(mouse)
        QTest.keyClick(editor_view, Qt.Key.Key_Escape)
        mouse.release()
        assert asked == []
        at_rest(scene)

    def test_the_simulation_begun_before_the_release_asks_for_nothing(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse, asked: list[str]
    ) -> None:
        play = rect_of(doc, PLAY)
        mouse.click(PLAY)
        second_press(mouse)
        scene.set_simulation(True)  # F5, the button still down
        mouse.move(3, 0)  # short of a drag
        mouse.release()
        assert asked == []  # the pane would take the keys of the remote with it
        assert rect_of(doc, PLAY) == play

    def test_with_ctrl_it_is_a_second_click(
        self, scene: MenuScene, mouse: Mouse, asked: list[str]
    ) -> None:
        mouse.click(TITLE)
        mouse.click(LOGO, CTRL)
        second_press(mouse, CTRL)
        mouse.release(CTRL)  # the two clicks on the logo add it, then take it out
        assert scene.selected_ids() == [TITLE]
        assert asked == []
        at_rest(scene)

    @pytest.mark.usefixtures("grouped_project")
    def test_on_a_locked_member_of_a_group_it_still_picks_it_out(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse, asked: list[str]
    ) -> None:
        lock(doc, SCENES)
        mouse.double_click(SCENES)
        assert scene.selected_ids() == [SCENES]
        assert asked == [SCENES]


@pytest.mark.usefixtures("named_project")
def test_in_each_interface_a_drag_after_a_click_is_saved(window: MainWindow) -> None:
    """In the classic window and in the modern one. The modern one has a pane on the right, which a
    double click opens: hidden, it stays so, and the size of the canvas does not change under the
    drag.
    """
    pane = getattr(window, "act_format_pane", None)  # the modern window only
    if pane is not None:
        pane.trigger()  # the right pane, hidden
        QApplication.processEvents()
        assert not pane.isChecked()
    view = window.current_view()
    assert view is not None
    window.act_snap.setChecked(False)
    mouse, doc, zoom = Mouse(view), window.document, view.zoom  # fitted: follows its size
    play, steps = rect_of(doc, PLAY), doc.undo_stack.count()
    drag_after_click(mouse, PLAY, 40, 20)
    if pane is not None:
        assert not pane.isChecked()
    assert view.zoom == zoom  # nothing has changed the size of the canvas
    moved = rect_of(doc, PLAY)
    assert moved.x - play.x == pytest.approx(40 / zoom, abs=1.0)
    assert moved.y - play.y == pytest.approx(20 / zoom, abs=1.0)
    assert doc.undo_stack.count() == steps + 1
