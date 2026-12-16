"""A gesture of the mouse on the canvas whose release does not come back to it.

A right click while the left button is held opens the context menu of the canvas, which takes
the release of the left button; the release can also go to another widget (a dialog, another
window). Escape is pressed while the button is held. The gesture is given up: nothing of it is
written, the elements are drawn where the model has them, and nothing of it is left over to
take the next press of the mouse. The same goes for the panning of the middle button.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt, QTimer
from PySide6.QtGui import QContextMenuEvent, QMouseEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMenu, QWidget

from bdstyler.core.settings import SettingsStore
from bdstyler.gui import main_window
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.main_window import MainWindow
from bdstyler.gui.menu_editor.geometry import HandleAnchor
from bdstyler.gui.menu_editor.scene import MenuScene
from bdstyler.gui.menu_editor.view import MenuView
from bdstyler.gui.modern.window import ModernWindow
from bdstyler.models import Project

LEFT, RIGHT = Qt.MouseButton.LeftButton, Qt.MouseButton.RightButton
MIDDLE = Qt.MouseButton.MiddleButton
NONE, CTRL = Qt.KeyboardModifier.NoModifier, Qt.KeyboardModifier.ControlModifier
#: Where two of the buttons of the sample project are, and an empty part of its menu.
PLAY, SCENES = (160, 400, 480, 90), (160, 520, 480, 90)
EMPTY = QPointF(1000, 400)


@pytest.fixture(params=["classic", "modern"])
def window(
    request: pytest.FixtureRequest, qapp: QApplication, sample_project: Project, tmp_path: Path
) -> Iterator[MainWindow]:
    """Each of the two windows on the sample project, its menu shown at 200 % without
    snapping."""
    store = SettingsStore(tmp_path / "settings.json", environ={"PATH": ""})
    kind = MainWindow if request.param == "classic" else ModernWindow
    win = kind(ProjectDocument(sample_project), restore_state=False, settings=store)
    win.report_error = lambda title, text: pytest.fail(f"{title}: {text}")
    win.ask_save_changes = lambda: pytest.fail("asked about unsaved changes")
    win.resize(1400, 850)
    win.show()
    qapp.processEvents()
    view = win.current_view()
    assert view is not None
    view.set_zoom(2.0)
    win.act_snap.setChecked(False)
    qapp.processEvents()
    yield win
    let_go(win)
    win.document.undo_stack.setClean()
    win.close()


def let_go(widget: QWidget) -> None:
    """Releases over ``widget`` the buttons still held: a test that failed with one held would
    leave it so for the next ones."""
    held = QApplication.mouseButtons()
    for button in (LEFT, MIDDLE, RIGHT):
        if held & button:
            QTest.mouseRelease(widget, button, NONE, QPoint(5, 5))
    QApplication.processEvents()


@pytest.fixture
def menus(monkeypatch: pytest.MonkeyPatch) -> list[int]:
    """The context menus of the canvas that are shown (their number of entries), each closed by
    the test as soon as it is: the left or middle button, if it is held, is released over it
    first, which is where the release goes while it is open. (A subclass of QMenu that overrides
    ``exec`` crashes PySide.)
    """
    seen: list[int] = []

    def closing_menu(parent: QWidget) -> QMenu:
        menu = QMenu(parent)

        def release_and_close() -> None:
            if not menu.isVisible():  # not shown yet: once it is (exec runs the timers)
                QTimer.singleShot(10, menu, release_and_close)
                return
            try:  # closed whatever happens: a menu left open would block the run
                seen.append(len(menu.actions()))
                held = QApplication.mouseButtons()
                for button in (LEFT, MIDDLE):
                    if held & button:
                        QTest.mouseRelease(menu, button, NONE, QPoint(-5, -5))
            finally:
                menu.close()

        QTimer.singleShot(0, menu, release_and_close)  # dropped with the menu
        return menu

    monkeypatch.setattr(main_window, "QMenu", closing_menu)
    return seen


@pytest.fixture
def shown(qapp: QApplication, doc: ProjectDocument) -> Iterator[MenuView]:
    """The main menu of the sample project in a view of its own, at 200 % without snapping."""
    scene = MenuScene(doc, doc.project.menus[0].id)
    view = MenuView(scene)
    view.resize(1100, 700)
    view.show()
    qapp.processEvents()
    view.set_zoom(2.0)
    scene.set_snap(False)
    yield view
    let_go(view)
    view.close()


def parts(window: MainWindow) -> tuple[MenuView, MenuScene]:
    view, scene = window.current_view(), window.current_scene()
    assert view is not None and scene is not None
    return view, scene


def on_screen(view: MenuView, point: QPointF) -> QPoint:
    """Where ``point`` of the menu is on the screen, the view centred on it."""
    view.centerOn(point)
    QApplication.processEvents()
    return view.mapFromScene(point)


def centre(view: MenuView, element_id: str) -> QPoint:
    item = view.menu_scene.item_for(element_id)
    assert item is not None
    return on_screen(view, item.scene_rect().center())


def handle_point(view: MenuView, element_id: str, anchor: HandleAnchor) -> QPoint:
    """The handle ``anchor`` of the element, alone selected, on the screen."""
    scene = view.menu_scene
    scene.select_ids([element_id])
    QApplication.processEvents()
    item = scene.item_for(element_id)
    assert item is not None
    handle = next(h for h in item.handles() if h.anchor is anchor)
    assert handle.isVisible()
    return on_screen(view, handle.scenePos())


def drawn(scene: MenuScene, element_id: str) -> tuple[float, float, float, float]:
    item = scene.item_for(element_id)
    assert item is not None
    return (item.pos().x(), item.pos().y(), item.size().width(), item.size().height())


def model(scene: MenuScene, element_id: str) -> tuple[int, int, int, int]:
    item = scene.item_for(element_id)
    assert item is not None
    rect = item.element.rect
    return (rect.x, rect.y, rect.width, rect.height)


def steps(doc: ProjectDocument) -> list[str]:
    """The names of the undo steps."""
    stack = doc.undo_stack
    return [stack.text(i) for i in range(stack.count())]


def right_click(
    view: MenuView, at: QPoint, modifiers: Qt.KeyboardModifier = Qt.KeyboardModifier.NoModifier
) -> None:
    """A right click at ``at``, which opens the context menu of the canvas (the left or the
    middle button may be held: the menu takes its release)."""
    viewport = view.viewport()
    QTest.mousePress(viewport, RIGHT, modifiers, at)
    QTest.mouseRelease(viewport, RIGHT, modifiers, at)
    event = QContextMenuEvent(
        QContextMenuEvent.Reason.Mouse, at, viewport.mapToGlobal(at), modifiers
    )
    QApplication.sendEvent(viewport, event)
    QApplication.processEvents()


def scrolled(view: MenuView) -> tuple[int, int]:
    return view.horizontalScrollBar().value(), view.verticalScrollBar().value()


def panning(view: MenuView) -> bool:
    """Whether the view shows the hand of the panning."""
    return view.cursor().shape() == Qt.CursorShape.ClosedHandCursor


def drag(view: MenuView, start: QPoint, by: QPoint) -> None:
    viewport = view.viewport()
    QTest.mousePress(viewport, LEFT, NONE, start)
    QTest.mouseMove(viewport, start + QPoint(by.x() // 2, by.y() // 2))
    QTest.mouseMove(viewport, start + by)
    QTest.mouseRelease(viewport, LEFT, NONE, start + by)
    QApplication.processEvents()


def move_with_no_button(view: MenuView, at: QPoint) -> None:
    """The mouse moves over the canvas with no button held. The event is sent to the viewport
    itself: ``QTest.mouseMove`` goes through the windows of the platform, and after the tests
    of some dialogs it no longer reaches the view."""
    viewport = view.viewport()
    event = QMouseEvent(
        QEvent.Type.MouseMove,
        QPointF(at),
        QPointF(viewport.mapToGlobal(at)),
        Qt.MouseButton.NoButton,
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
    )
    QApplication.sendEvent(viewport, event)


def come_back(view: MenuView) -> None:
    """The mouse comes back over the canvas, no button held (Qt then forgets the item that took
    the press)."""
    for point in (QPoint(30, 30), QPoint(40, 35)):
        move_with_no_button(view, point)
    QApplication.processEvents()


class TestTheContextMenuTakesTheRelease:
    @pytest.mark.parametrize("mouse_back", [False, True], ids=["still", "mouse-back"])
    def test_a_drag_is_given_up_and_the_next_press_drags_the_element_under_the_mouse(
        self, window: MainWindow, menus: list[int], mouse_back: bool
    ) -> None:
        # The element dragged kept the mouse: the next press, on another element, dragged it
        # from where the first press was, hundreds of pixels away, and wrote that move; once
        # the mouse came back over the canvas, the other element jumped to the corner.
        view, scene = parts(window)
        start = centre(view, "btn-play")
        QTest.mousePress(view.viewport(), LEFT, NONE, start)
        QTest.mouseMove(view.viewport(), start + QPoint(15, 0))
        QTest.mouseMove(view.viewport(), start + QPoint(30, 0))
        right_click(view, start + QPoint(30, 0))
        assert len(menus) == 1 and menus[0] > 0
        assert drawn(scene, "btn-play") == PLAY == model(scene, "btn-play")
        assert scene.mouseGrabberItem() is None
        assert steps(window.document) == []
        if mouse_back:
            come_back(view)
        drag(view, centre(view, "btn-extras"), QPoint(20, 0))  # 10 pixels of the menu
        assert model(scene, "btn-play") == PLAY == drawn(scene, "btn-play")
        assert model(scene, "btn-extras") == (170, 640, 480, 90) == drawn(scene, "btn-extras")
        assert steps(window.document) == ["Déplacer"]
        assert scene.selected_ids() == ["btn-extras"]

    def test_a_right_click_on_the_element_being_dragged_keeps_it_selected(
        self, window: MainWindow, menus: list[int]
    ) -> None:
        # The element under the pointer is picked where it is drawn, before the drag is given up
        # and the element goes back: picked after, the pointer found nothing, and the click
        # cleared the selection, which greyed out Cut, Copy and Delete.
        view, scene = parts(window)
        start = centre(view, "btn-play")
        QTest.mousePress(view.viewport(), LEFT, NONE, start)
        QTest.mouseMove(view.viewport(), start + QPoint(0, 50))
        QTest.mouseMove(view.viewport(), start + QPoint(0, 110))  # 55 pixels of the menu: below it
        right_click(view, start + QPoint(0, 110))
        assert len(menus) == 1 and menus[0] > 0
        assert scene.selected_ids() == ["btn-play"]
        assert window.act_cut.isEnabled()
        assert window.act_copy.isEnabled()
        assert window.act_delete.isEnabled()

    def test_a_resize_is_given_up_and_leaves_neither_preview_nor_rubber_band(
        self, window: MainWindow, menus: list[int]
    ) -> None:
        # The preview stayed drawn on the element, which the model never had, and the press of
        # the right button had started a rubber band, drawn during the next drag, whose
        # selection it changed.
        view, scene = parts(window)
        start = handle_point(view, "btn-play", HandleAnchor.SE)
        QTest.mousePress(view.viewport(), LEFT, NONE, start)
        QTest.mouseMove(view.viewport(), start + QPoint(12, 8))
        assert drawn(scene, "btn-play") == (160, 400, 486, 94)  # the preview
        right_click(view, start + QPoint(12, 8))
        assert menus == [menus[0]] and menus[0] > 0
        assert drawn(scene, "btn-play") == PLAY == model(scene, "btn-play")
        assert scene.mouseGrabberItem() is None
        assert view.rubberBandRect().isNull()
        other = centre(view, "btn-extras")
        QTest.mousePress(view.viewport(), LEFT, NONE, other)
        QTest.mouseMove(view.viewport(), other + QPoint(10, 0))
        QTest.mouseMove(view.viewport(), other + QPoint(20, 0))
        assert view.rubberBandRect().isNull()
        assert scene.selected_ids() == ["btn-extras"]
        QTest.mouseRelease(view.viewport(), LEFT, NONE, other + QPoint(20, 0))
        QApplication.processEvents()
        assert model(scene, "btn-extras") == (170, 640, 480, 90)
        assert drawn(scene, "btn-play") == PLAY == model(scene, "btn-play")
        assert steps(window.document) == ["Déplacer"]

    def test_after_a_resize_given_up_a_click_on_its_handle_writes_nothing(
        self, window: MainWindow, menus: list[int]
    ) -> None:
        # A press on the handle started from the preview left on the element, and its release
        # wrote the preview.
        view, scene = parts(window)
        start = handle_point(view, "btn-play", HandleAnchor.SE)
        QTest.mousePress(view.viewport(), LEFT, NONE, start)
        QTest.mouseMove(view.viewport(), start + QPoint(12, 8))
        right_click(view, start + QPoint(12, 8))
        come_back(view)
        point = handle_point(view, "btn-play", HandleAnchor.SE)
        QTest.mouseClick(view.viewport(), LEFT, NONE, point)
        QApplication.processEvents()
        assert model(scene, "btn-play") == PLAY == drawn(scene, "btn-play")
        assert steps(window.document) == []

    def test_a_rubber_band_is_given_up(self, window: MainWindow, menus: list[int]) -> None:
        # The rubber band stayed on the canvas, and the next drag of an element drew it again
        # and changed the selection with it.
        view, scene = parts(window)
        start = on_screen(view, EMPTY)
        QTest.mousePress(view.viewport(), LEFT, NONE, start)
        QTest.mouseMove(view.viewport(), start + QPoint(30, 30))
        QTest.mouseMove(view.viewport(), start + QPoint(60, 60))
        assert not view.rubberBandRect().isNull()
        right_click(view, start + QPoint(60, 60))
        assert len(menus) == 1
        assert view.rubberBandRect().isNull()
        other = centre(view, "btn-scenes")
        QTest.mousePress(view.viewport(), LEFT, NONE, other)
        QTest.mouseMove(view.viewport(), other + QPoint(10, 0))
        QTest.mouseMove(view.viewport(), other + QPoint(40, 30))
        assert view.rubberBandRect().isNull()
        assert scene.selected_ids() == ["btn-scenes"]
        QTest.mouseRelease(view.viewport(), LEFT, NONE, other + QPoint(40, 30))
        QApplication.processEvents()
        assert model(scene, "btn-scenes") == (180, 535, 480, 90)
        assert steps(window.document) == ["Déplacer"]

    @pytest.mark.parametrize(
        ("modifiers", "selected"), [(NONE, []), (CTRL, ["btn-play"])], ids=["plain", "ctrl"]
    )
    def test_a_right_click_on_the_preview_beside_the_model_picks_what_is_drawn_there(
        self,
        window: MainWindow,
        menus: list[int],
        modifiers: Qt.KeyboardModifier,
        selected: list[str],
    ) -> None:
        # The element under the mouse is looked for where it is drawn, before the resize is
        # given up: the click, on the preview but beside the model, is on the element. The press
        # of the right button clears the selection (it starts a rubber band) unless Ctrl is down,
        # which does not hide the handle: then the release of the right button wrote the resize
        # before the menu opened, and the element stays selected, as before the fix.
        view, scene = parts(window)
        start = handle_point(view, "btn-play", HandleAnchor.SE)
        QTest.mousePress(view.viewport(), LEFT, NONE, start)
        QTest.mouseMove(view.viewport(), start + QPoint(6, 4))
        QTest.mouseMove(view.viewport(), start + QPoint(12, 8))
        assert drawn(scene, "btn-play") == (160, 400, 486, 94)  # the preview
        right_click(view, view.mapFromScene(QPointF(643, 480)), modifiers)
        assert menus == [menus[0]] and menus[0] > 0
        assert scene.selected_ids() == selected
        assert drawn(scene, "btn-play") == PLAY == model(scene, "btn-play")
        assert scene.mouseGrabberItem() is None
        assert view.rubberBandRect().isNull()
        assert steps(window.document) == []

    def test_a_pan_is_given_up(self, window: MainWindow, menus: list[int]) -> None:
        # The view went on panning with no button held, the hand shown: every move of the mouse
        # scrolled it, and a drag then moved its element by what the view had scrolled, which
        # was written.
        view, scene = parts(window)
        start = on_screen(view, EMPTY)
        QTest.mousePress(view.viewport(), MIDDLE, NONE, start)
        QTest.mouseMove(view.viewport(), start + QPoint(10, 0))
        assert panning(view)
        right_click(view, start + QPoint(10, 0))  # the menu takes the release of the middle one
        assert len(menus) == 1
        assert not panning(view)
        before = scrolled(view)
        come_back(view)
        assert scrolled(view) == before
        drag(view, centre(view, "btn-play"), QPoint(20, 0))
        assert model(scene, "btn-play") == (170, 400, 480, 90) == drawn(scene, "btn-play")
        assert steps(window.document) == ["Déplacer"]


class TestTheReleaseGoesElsewhere:
    def test_a_drag_does_not_take_the_next_press(self, window: MainWindow) -> None:
        # the release went to another widget: the element dragged kept the mouse, and the next
        # press, on another element, dragged the first one from where the first press was
        view, scene = parts(window)
        start = centre(view, "btn-play")
        QTest.mousePress(view.viewport(), LEFT, NONE, start)
        QTest.mouseMove(view.viewport(), start + QPoint(15, 0))
        QTest.mouseMove(view.viewport(), start + QPoint(30, 0))
        QTest.mouseRelease(window, LEFT, NONE, QPoint(5, 5))  # another widget
        QApplication.processEvents()
        drag(view, centre(view, "btn-extras"), QPoint(20, 0))
        assert model(scene, "btn-play") == PLAY == drawn(scene, "btn-play")
        assert model(scene, "btn-extras") == (170, 640, 480, 90) == drawn(scene, "btn-extras")
        assert steps(window.document) == ["Déplacer"]

    def test_a_drag_is_given_up_once_the_mouse_comes_back(self, window: MainWindow) -> None:
        # The element stayed drawn where the drag had left it, its handles with it, until the
        # next press, which put it back before looking for what was under the mouse: a click on
        # the handle seen cleared the selection, a drag of it drew a rubber band, and a press on
        # the element where it was drawn missed it.
        view, scene = parts(window)
        start = centre(view, "btn-play")
        QTest.mousePress(view.viewport(), LEFT, NONE, start)
        QTest.mouseMove(view.viewport(), start + QPoint(15, 0))
        QTest.mouseMove(view.viewport(), start + QPoint(30, 0))
        QTest.mouseRelease(window, LEFT, NONE, QPoint(5, 5))  # another widget
        QApplication.processEvents()
        come_back(view)
        assert drawn(scene, "btn-play") == PLAY == model(scene, "btn-play")
        assert scene.mouseGrabberItem() is None
        seen = handle_point(view, "btn-play", HandleAnchor.SE)
        QTest.mouseClick(view.viewport(), LEFT, NONE, seen)
        QApplication.processEvents()
        assert scene.selected_ids() == ["btn-play"]
        assert steps(window.document) == []
        drag(view, handle_point(view, "btn-play", HandleAnchor.SE), QPoint(12, 8))
        assert model(scene, "btn-play") == (160, 400, 486, 94) == drawn(scene, "btn-play")
        drag(view, centre(view, "btn-play"), QPoint(20, 0))
        assert model(scene, "btn-play") == (170, 400, 486, 94) == drawn(scene, "btn-play")
        assert steps(window.document) == ["Redimensionner", "Déplacer"]

    def test_a_pan_ends_at_the_first_move_without_the_middle_button(
        self, window: MainWindow
    ) -> None:
        # the view went on panning with no button held: every move of the mouse scrolled it
        view = parts(window)[0]
        start = on_screen(view, EMPTY)
        QTest.mousePress(view.viewport(), MIDDLE, NONE, start)
        QTest.mouseMove(view.viewport(), start + QPoint(10, 0))
        QTest.mouseRelease(window, MIDDLE, NONE, QPoint(5, 5))  # another widget
        QApplication.processEvents()
        before = scrolled(view)
        come_back(view)
        assert scrolled(view) == before
        assert not panning(view)

    def test_a_pan_ends_at_the_next_press(self, window: MainWindow) -> None:
        # a press of the left button, with no move before it, still found the view panning
        view, scene = parts(window)
        start = on_screen(view, EMPTY)
        QTest.mousePress(view.viewport(), MIDDLE, NONE, start)
        QTest.mouseMove(view.viewport(), start + QPoint(10, 0))
        QTest.mouseRelease(window, MIDDLE, NONE, QPoint(5, 5))  # another widget
        QApplication.processEvents()
        point = centre(view, "btn-play")
        QTest.mousePress(view.viewport(), LEFT, NONE, point)
        assert not panning(view)
        QTest.mouseMove(view.viewport(), point + QPoint(10, 0))
        QTest.mouseMove(view.viewport(), point + QPoint(20, 0))
        QTest.mouseRelease(view.viewport(), LEFT, NONE, point + QPoint(20, 0))
        QApplication.processEvents()
        assert model(scene, "btn-play") == (170, 400, 480, 90) == drawn(scene, "btn-play")
        assert steps(window.document) == ["Déplacer"]

    @pytest.mark.parametrize("mouse_back", [False, True], ids=["still", "mouse-back"])
    def test_a_resize_leaves_no_preview(self, window: MainWindow, mouse_back: bool) -> None:
        # the handle kept the preview: drawn on the element after the next press elsewhere, and
        # written by the next click on the handle
        view, scene = parts(window)
        start = handle_point(view, "btn-play", HandleAnchor.NW)
        QTest.mousePress(view.viewport(), LEFT, NONE, start)
        QTest.mouseMove(view.viewport(), start + QPoint(-12, -8))
        assert drawn(scene, "btn-play") == (154, 396, 486, 94)  # the preview
        QTest.mouseRelease(window, LEFT, NONE, QPoint(5, 5))  # another widget
        QApplication.processEvents()
        if mouse_back:  # Qt takes the mouse back from the handle: the preview goes at once
            come_back(view)
            assert drawn(scene, "btn-play") == PLAY
        QTest.mouseClick(view.viewport(), LEFT, NONE, on_screen(view, EMPTY))
        QApplication.processEvents()
        assert drawn(scene, "btn-play") == PLAY == model(scene, "btn-play")
        assert scene.mouseGrabberItem() is None
        point = handle_point(view, "btn-play", HandleAnchor.NW)
        QTest.mouseClick(view.viewport(), LEFT, NONE, point)
        QApplication.processEvents()
        assert model(scene, "btn-play") == PLAY == drawn(scene, "btn-play")
        assert steps(window.document) == []


class TestTheMiddleButton:
    """The middle button pans the view, which keeps its press and its release from the scene."""

    def test_a_drag_released_during_a_pan_leaves_nothing_behind(self, window: MainWindow) -> None:
        # the release of the left button, written, came while the middle one was held: the
        # element kept the mouse once both were up, and Qt the place the drag started from
        view, scene = parts(window)
        start = centre(view, "btn-play")
        QTest.mousePress(view.viewport(), LEFT, NONE, start)
        QTest.mouseMove(view.viewport(), start + QPoint(10, 0))
        QTest.mouseMove(view.viewport(), start + QPoint(20, 0))
        QTest.mousePress(view.viewport(), MIDDLE, NONE, start + QPoint(20, 0))
        QTest.mouseRelease(view.viewport(), LEFT, NONE, start + QPoint(20, 0))
        QTest.mouseRelease(view.viewport(), MIDDLE, NONE, start + QPoint(20, 0))
        QApplication.processEvents()
        assert model(scene, "btn-play") == (170, 400, 480, 90) == drawn(scene, "btn-play")
        assert scene.mouseGrabberItem() is None
        drag(view, centre(view, "btn-extras"), QPoint(20, 0))
        assert model(scene, "btn-play") == (170, 400, 480, 90) == drawn(scene, "btn-play")
        assert model(scene, "btn-extras") == (170, 640, 480, 90) == drawn(scene, "btn-extras")
        assert steps(window.document) == ["Déplacer", "Déplacer"]

    def test_a_rubber_band_released_during_a_pan_goes(self, window: MainWindow) -> None:
        # the release of the left button came while the middle one was held: the rubber band
        # stayed drawn once both were up
        view = parts(window)[0]
        start = on_screen(view, EMPTY)
        QTest.mousePress(view.viewport(), LEFT, NONE, start)
        QTest.mouseMove(view.viewport(), start + QPoint(30, 30))
        QTest.mouseMove(view.viewport(), start + QPoint(60, 60))
        assert not view.rubberBandRect().isNull()
        QTest.mousePress(view.viewport(), MIDDLE, NONE, start + QPoint(60, 60))
        QTest.mouseRelease(view.viewport(), LEFT, NONE, start + QPoint(60, 60))
        QTest.mouseRelease(view.viewport(), MIDDLE, NONE, start + QPoint(60, 60))
        QApplication.processEvents()
        assert view.rubberBandRect().isNull()

    def test_a_left_press_with_the_middle_button_held_reaches_the_element_under_the_mouse(
        self, window: MainWindow
    ) -> None:
        # a drag whose release went elsewhere kept the mouse: a press of the left button while
        # the middle one was held went to it, and moved it from its old start
        view, scene = parts(window)
        start = centre(view, "btn-play")
        QTest.mousePress(view.viewport(), LEFT, NONE, start)
        QTest.mouseMove(view.viewport(), start + QPoint(15, 0))
        QTest.mouseMove(view.viewport(), start + QPoint(30, 0))
        QTest.mouseRelease(window, LEFT, NONE, QPoint(5, 5))  # another widget
        QApplication.processEvents()
        other = centre(view, "btn-extras")
        QTest.mousePress(view.viewport(), MIDDLE, NONE, other)
        QTest.mousePress(view.viewport(), LEFT, NONE, other)
        assert scene.mouseGrabberItem() is scene.item_for("btn-extras")
        assert drawn(scene, "btn-play") == PLAY
        QTest.mouseRelease(view.viewport(), MIDDLE, NONE, other)
        QTest.mouseMove(view.viewport(), other + QPoint(10, 0))
        QTest.mouseMove(view.viewport(), other + QPoint(20, 0))
        QTest.mouseRelease(view.viewport(), LEFT, NONE, other + QPoint(20, 0))
        QApplication.processEvents()
        assert model(scene, "btn-play") == PLAY == drawn(scene, "btn-play")
        assert model(scene, "btn-extras") == (170, 640, 480, 90) == drawn(scene, "btn-extras")
        assert steps(window.document) == ["Déplacer"]


class TestWhileTheButtonIsHeld:
    def test_select_all_during_a_drag_leaves_the_others_where_the_model_has_them(
        self, window: MainWindow
    ) -> None:
        # Ctrl+A while the left button is held: Qt has no start for the elements that join the
        # selection, and moved them from the corner of the menu; the release, which writes only
        # the drag, left them drawn there.
        view, scene = parts(window)
        start = centre(view, "btn-play")
        QTest.mousePress(view.viewport(), LEFT, NONE, start)
        QTest.mouseMove(view.viewport(), start + QPoint(10, 0))
        QTest.mouseMove(view.viewport(), start + QPoint(20, 4))
        window.act_select_all.trigger()  # Ctrl+A
        QTest.mouseMove(view.viewport(), start + QPoint(30, 4))
        QTest.mouseRelease(view.viewport(), LEFT, NONE, start + QPoint(30, 4))
        QApplication.processEvents()
        assert model(scene, "btn-play") == (175, 402, 480, 90)
        assert steps(window.document) == ["Déplacer"]
        menu = scene.menu()
        assert menu is not None
        for element in menu.elements:
            assert drawn(scene, element.id) == model(scene, element.id), element.name

    @pytest.mark.parametrize("anchor", [HandleAnchor.NW, HandleAnchor.SE], ids=lambda a: a.name)
    def test_select_all_during_a_resize_gives_it_up(
        self, window: MainWindow, anchor: HandleAnchor
    ) -> None:
        # Ctrl+A selects more than one element, which hides the handles: the preview stayed
        # drawn, and with a handle on the top or the left edge the release wrote it.
        view, scene = parts(window)
        start = handle_point(view, "btn-play", anchor)
        QTest.mousePress(view.viewport(), LEFT, NONE, start)
        QTest.mouseMove(view.viewport(), start + QPoint(6, 4))
        QTest.mouseMove(view.viewport(), start + QPoint(12, 8))
        assert drawn(scene, "btn-play") != PLAY  # the preview
        window.act_select_all.trigger()  # Ctrl+A
        assert drawn(scene, "btn-play") == PLAY
        QTest.mouseMove(view.viewport(), start + QPoint(20, 12))
        QTest.mouseRelease(view.viewport(), LEFT, NONE, start + QPoint(20, 12))
        QApplication.processEvents()
        assert model(scene, "btn-play") == PLAY == drawn(scene, "btn-play")
        assert steps(window.document) == []


class TestEscape:
    @pytest.mark.parametrize("anchor", list(HandleAnchor), ids=lambda a: a.name)
    def test_escape_during_a_resize_puts_the_element_back_at_once(
        self, shown: MenuView, doc: ProjectDocument, anchor: HandleAnchor
    ) -> None:
        # The preview stayed drawn until the release (which did not write it): whatever the
        # handle, Escape gives the resize up at once.
        scene = shown.menu_scene
        start = handle_point(shown, "btn-play", anchor)
        QTest.mousePress(shown.viewport(), LEFT, NONE, start)
        QTest.mouseMove(shown.viewport(), start + QPoint(8, 6))
        assert drawn(scene, "btn-play") != PLAY  # the preview
        QTest.keyClick(shown, Qt.Key.Key_Escape)
        assert drawn(scene, "btn-play") == PLAY
        assert scene.mouseGrabberItem() is None
        QTest.mouseMove(shown.viewport(), start + QPoint(16, 12))
        assert drawn(scene, "btn-play") == PLAY
        QTest.mouseRelease(shown.viewport(), LEFT, NONE, start + QPoint(16, 12))
        QApplication.processEvents()
        assert model(scene, "btn-play") == PLAY == drawn(scene, "btn-play")
        assert steps(doc) == []
        assert scene.selected_ids() == []

    @pytest.mark.parametrize("held", [["btn-play"], ["btn-play", "btn-scenes"]])
    def test_escape_during_a_drag_gives_it_up(
        self, shown: MenuView, doc: ProjectDocument, held: list[str]
    ) -> None:
        # Escape took the elements out of the selection, but the next move of the mouse put
        # the one under it back in, and the release wrote its move.
        scene = shown.menu_scene
        scene.select_ids(held)
        start = centre(shown, "btn-play")
        QTest.mousePress(shown.viewport(), LEFT, NONE, start)
        QTest.mouseMove(shown.viewport(), start + QPoint(10, 0))
        assert drawn(scene, "btn-play") == (165, 400, 480, 90)
        QTest.keyClick(shown, Qt.Key.Key_Escape)
        assert drawn(scene, "btn-play") == PLAY
        assert drawn(scene, "btn-scenes") == SCENES
        QTest.mouseMove(shown.viewport(), start + QPoint(20, 0))
        QTest.mouseMove(shown.viewport(), start + QPoint(30, 0))
        QTest.mouseRelease(shown.viewport(), LEFT, NONE, start + QPoint(30, 0))
        QApplication.processEvents()
        assert model(scene, "btn-play") == PLAY == drawn(scene, "btn-play")
        assert model(scene, "btn-scenes") == SCENES == drawn(scene, "btn-scenes")
        assert steps(doc) == []
        assert scene.selected_ids() == []


class TestUnchanged:
    def test_a_drag_a_resize_and_a_right_click(self, window: MainWindow, menus: list[int]) -> None:
        # the gestures whose release comes back are as they were (this passed before too)
        view, scene = parts(window)
        drag(view, centre(view, "btn-play"), QPoint(20, 10))
        assert model(scene, "btn-play") == (170, 405, 480, 90) == drawn(scene, "btn-play")
        assert steps(window.document) == ["Déplacer"]
        start = handle_point(view, "btn-play", HandleAnchor.SE)
        drag(view, start, QPoint(12, 8))
        assert model(scene, "btn-play") == (170, 405, 486, 94) == drawn(scene, "btn-play")
        assert steps(window.document) == ["Déplacer", "Redimensionner"]  # written once
        right_click(view, centre(view, "btn-scenes"))  # the left button not held
        assert len(menus) == 1 and menus[0] > 0
        assert scene.selected_ids() == ["btn-scenes"]  # the element under the mouse, alone
        assert model(scene, "btn-play") == (170, 405, 486, 94) == drawn(scene, "btn-play")
        assert model(scene, "btn-scenes") == SCENES == drawn(scene, "btn-scenes")
        assert steps(window.document) == ["Déplacer", "Redimensionner"]

    def test_a_left_press_during_a_pan_does_not_end_it(self, window: MainWindow) -> None:
        # the middle button still held: the view goes on panning (this passed before too)
        view = parts(window)[0]
        start = on_screen(view, EMPTY)
        QTest.mousePress(view.viewport(), MIDDLE, NONE, start)
        QTest.mouseMove(view.viewport(), start + QPoint(10, 0))
        QTest.mousePress(view.viewport(), LEFT, NONE, start + QPoint(10, 0))
        assert panning(view)
        before = scrolled(view)
        QTest.mouseMove(view.viewport(), start + QPoint(40, 20))
        assert scrolled(view) == (before[0] - 30, before[1] - 20)
        QTest.mouseRelease(view.viewport(), LEFT, NONE, start + QPoint(40, 20))
        QTest.mouseRelease(view.viewport(), MIDDLE, NONE, start + QPoint(40, 20))
        QApplication.processEvents()
        assert not panning(view)
        assert steps(window.document) == []

    def test_a_left_press_with_the_right_button_held_leaves_it_the_mouse(
        self, window: MainWindow, menus: list[int]
    ) -> None:
        # the right button still held: the element its press took keeps the mouse, and the
        # menu, at the release of that button, is where the gesture ends (this passed before)
        view, scene = parts(window)
        on_screen(view, QPointF(400, 505))  # between the centres of btn-play and btn-scenes
        point, other = view.mapFromScene(QPointF(400, 445)), view.mapFromScene(QPointF(400, 565))
        QTest.mousePress(view.viewport(), RIGHT, NONE, point)
        held = scene.item_for("btn-play")
        assert held is not None and scene.mouseGrabberItem() is held
        QTest.mousePress(view.viewport(), LEFT, NONE, other)
        assert scene.mouseGrabberItem() is held
        QTest.mouseRelease(view.viewport(), LEFT, NONE, other)
        QTest.mouseRelease(view.viewport(), RIGHT, NONE, other)
        at = view.viewport().mapToGlobal(other)
        QApplication.sendEvent(
            view.viewport(), QContextMenuEvent(QContextMenuEvent.Reason.Mouse, other, at)
        )
        QApplication.processEvents()
        assert len(menus) == 1
        assert scene.mouseGrabberItem() is None
        assert scene.selected_ids() == ["btn-scenes"]
        assert steps(window.document) == []
