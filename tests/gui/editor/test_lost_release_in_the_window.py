"""The fix of a gesture whose release was lost, where the window of 2.0 holds it.

``test_lost_release.py`` drives the main menu of the window and bare views. What depends on the
window itself is here: the canvas of every menu that the window opens is wired to its right click
menu (a project has other menus than the one that those tests use); a right click made over the
panels beside the canvas, while the left button is held on it, is the right click of the canvas
and gives the gesture up too; the menu of the layers list, which no button held can reach, gives
up the gesture whose release was lost; and Escape reaches the scene through the shortcuts of
the window (the shell has some of its own: Escape leaves the File view).
"""

from __future__ import annotations

import time

import pytest
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from bdstyler.gui.main_window import MainWindow
from bdstyler.gui.menu_editor.view import MenuView
from bdstyler.models import Rect

from .conftest import BUTTONS, ZOOM, Mouse
from .test_lost_release import at_rest, drawn, right_click, undo_texts

PLAY = BUTTONS[0]
LEFT = Qt.MouseButton.LeftButton
#: The two buttons of the second menu of the sample project, "Chapitres".
FIRST, SECOND = "btn-ch1", "btn-ch2"


def settled(view: MenuView) -> MenuView:
    """``view`` at ``ZOOM`` with the middle of the menu in sight, as the editor tests have it."""
    view.set_zoom(ZOOM)
    view.centerOn(QPointF(960, 540))
    QApplication.processEvents()
    return view


@pytest.fixture
def canvas(window: MainWindow) -> MenuView:
    """The view of the main menu in the window, snapping off."""
    window.act_snap.setChecked(False)
    view = window.current_view()
    assert view is not None
    return settled(view)


def rect_in(window: MainWindow, menu_id: str, element_id: str) -> Rect:
    return window.document.require_element(menu_id, element_id).rect


def test_a_right_click_gives_up_the_gesture_on_the_canvas_of_another_menu(
    window: MainWindow,
) -> None:
    # the window makes a canvas for each menu it opens, and wires the right click of each
    doc = window.document
    window.act_snap.setChecked(False)
    other = doc.project.menus[1]
    view = window.open_menu(other.id)
    assert view is not None and view is window.current_view()
    assert view is not window._views[doc.project.menus[0].id]
    settled(view)
    scene, mouse = view.menu_scene, Mouse(view)
    first, second = rect_in(window, other.id, FIRST), rect_in(window, other.id, SECOND)
    mouse.press(FIRST)
    mouse.move(20, 0)
    assert drawn(scene, FIRST) == first.moved(40, 0)
    assert right_click(view, mouse.last, held=LEFT)
    assert rect_in(window, other.id, FIRST) == first and undo_texts(doc) == []
    at_rest(scene)
    mouse.drag(SECOND, 0, 20)  # the next drag moves the element that is pressed
    assert rect_in(window, other.id, SECOND) == second.moved(0, 40)
    assert rect_in(window, other.id, FIRST) == first
    assert undo_texts(doc) == ["Déplacer"]
    at_rest(scene)


def test_a_right_click_over_the_panels_gives_up_the_gesture_held_on_the_canvas(
    window: MainWindow, canvas: MenuView
) -> None:
    # The mouse grab sends the right click to the canvas, wherever the pointer is: over the layers
    # list, which is beside it, it is the right click of the canvas, outside its viewport.
    doc, scene, mouse = window.document, canvas.menu_scene, Mouse(canvas)
    menu_id = doc.project.menus[0].id
    play = rect_in(window, menu_id, PLAY)
    mouse.press(PLAY)
    mouse.move(20, 0)
    assert drawn(scene, PLAY) == play.moved(40, 0)
    over_the_panel = QPoint(-200, mouse.last.y())
    assert not canvas.viewport().rect().contains(over_the_panel)
    assert right_click(canvas, over_the_panel, held=LEFT)
    assert rect_in(window, menu_id, PLAY) == play and undo_texts(doc) == []
    at_rest(scene)


def test_the_layers_menu_gives_up_a_gesture_whose_release_was_lost(
    window: MainWindow, canvas: MenuView
) -> None:
    # The release went to another window and never came: no button is down any more, so a right
    # click over the layers list is the list's own, and not the canvas' (see the test above).
    doc, scene, mouse = window.document, canvas.menu_scene, Mouse(canvas)
    menu_id = doc.project.menus[0].id
    play = rect_in(window, menu_id, PLAY)
    mouse.press(PLAY)
    mouse.move(20, 0)
    assert drawn(scene, PLAY) == play.moved(40, 0)
    assert window.layers_context_menu() is not None
    assert rect_in(window, menu_id, PLAY) == play and undo_texts(doc) == []
    at_rest(scene)
    mouse.release()  # the test lets go of its button, which the canvas does not hear any more
    assert rect_in(window, menu_id, PLAY) == play and undo_texts(doc) == []


@pytest.fixture
def active(window: MainWindow) -> MainWindow:
    """``window`` as the active one, which its shortcuts need (see ``editor_support.press``)."""
    window.activateWindow()
    deadline = time.monotonic() + 2
    while QApplication.activeWindow() is not window and time.monotonic() < deadline:
        QApplication.processEvents()
    if QApplication.activeWindow() is not window:  # a platform that does not activate a window
        pytest.skip("the window did not become the active one: its shortcuts cannot be tried")
    return window


def test_escape_in_the_window_gives_up_the_gesture_going_on(
    active: MainWindow, canvas: MenuView
) -> None:
    # No shortcut of the shell takes Escape from the editor: the File view and the title bar have
    # theirs, for their own pages only.
    doc, scene, mouse = active.document, canvas.menu_scene, Mouse(canvas)
    menu_id = doc.project.menus[0].id
    play = rect_in(active, menu_id, PLAY)
    canvas.setFocus()
    mouse.press(PLAY)
    mouse.move(20, 10)
    assert drawn(scene, PLAY) == play.moved(40, 20)
    QTest.keyClick(canvas, Qt.Key.Key_Escape)
    assert drawn(scene, PLAY) == play  # at once, not at the release
    mouse.move(10, 0)
    mouse.release()
    assert rect_in(active, menu_id, PLAY) == play
    assert undo_texts(doc) == [] and scene.selected_ids() == []
    at_rest(scene)
