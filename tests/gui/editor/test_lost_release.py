"""A gesture of the mouse whose release never comes, and Escape in the middle of one (the real
mouse, in the two windows or on a view).

The menu of a right click made while a button is held takes the release of that button; so may
another window. The scene used to keep the element or the handle that had the mouse, with what
its drag or its resize had begun: the next press, wherever it was, went to that element, which
moved from where its drag had begun while the element pressed was drawn away from its model;
the preview of a resize stayed drawn, and a click on the handle saved it; a rubber band went on
selecting. A guide in hand followed the mouse with no button down, and the next release put it
there; the panning went on with no button down. Escape during a resize by a handle that moves
the top or the left edge saved the preview, and during a drag the drag went on and was saved.

Now the right click gives up the gesture going on before its menu opens, the first move with no
button down (when Qt lets go of the mouse) and the next press of the left button give up one
whose release was lost, a handle that loses the mouse drops its preview, and Escape gives up the
gesture going on: what moved goes back where the model has it, and nothing is written. A press
on a ruler gives up a guide in hand whose release was lost before it pulls a new one. The last
release of a middle button, which the panning takes, leaves no item keeping the mouse and no
rubber band of a left gesture that ended during the panning; a left press made with the middle
button down reaches the element under the mouse. What a button still down is doing goes on.

An element that joins the selection during a drag (Ctrl+A) used to jump to the corner of the
menu and stay drawn there; it stays where it is.

The simulation that begins with a button down (F5) gives up the gesture going on too: the drag
used to be written at the release, while the menu was played, at a place that was not shown.
"""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt, QTimer
from PySide6.QtGui import QContextMenuEvent, QMouseEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMenu, QWidget

from bdstyler.gui import guide_ops
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.main_window import MainWindow
from bdstyler.gui.menu_editor.geometry import HandleAnchor
from bdstyler.gui.menu_editor.scene import MenuScene
from bdstyler.gui.menu_editor.view import MenuView
from bdstyler.models import Guide, GuideOrientation, Rect

from .conftest import BUTTONS, NO_KEYS, ZOOM, Mouse
from .editor_support import rect_of
from .guide_support import GuideMouse, guide_columns

PLAY, SCENES, EXTRAS = BUTTONS
LEFT, MIDDLE, RIGHT = (
    Qt.MouseButton.LeftButton,
    Qt.MouseButton.MiddleButton,
    Qt.MouseButton.RightButton,
)
CTRL = Qt.KeyboardModifier.ControlModifier
#: Where the main menu has nothing, in menu pixels.
EMPTY = (1200.0, 800.0)


def right_click(
    view: MenuView,
    at: QPoint,
    held: Qt.MouseButton | None = None,
    keys: Qt.KeyboardModifier = NO_KEYS,
) -> bool:
    """A right click at ``at`` of the viewport with ``keys`` down: its press, its release and the
    context menu event that follows them, as Windows sends them. The menu that opens is closed
    here, the ``held`` button first let go of over it, as the hand does; returns whether a menu
    was shown. Without a menu the ``held`` button is let go of over the view, so that no test
    leaves it down.
    """
    viewport = view.viewport()
    shown: list[bool] = []

    def close_the_menu() -> None:
        popup = QApplication.activePopupWidget()
        if popup is None:
            shown.append(False)
            return
        try:  # whatever happens here, the menu is closed: left open, it would block the run
            shown.append(isinstance(popup, QMenu))
            if held is not None:
                QTest.mouseRelease(popup, held, NO_KEYS, QPoint(-5, -5))
        finally:
            popup.close()

    timer = QTimer()
    timer.setSingleShot(True)
    timer.timeout.connect(close_the_menu)
    timer.start(10)  # runs in the loop of the menu, which waits for it
    try:
        QTest.mousePress(viewport, RIGHT, keys, at)
        QTest.mouseRelease(viewport, RIGHT, keys, at)
        event = QContextMenuEvent(
            QContextMenuEvent.Reason.Mouse, at, viewport.mapToGlobal(at), keys
        )
        QApplication.sendEvent(viewport, event)
    finally:
        timer.stop()  # no menu ran it: it must not close a menu of a later test
    if not shown and held is not None:
        QTest.mouseRelease(viewport, held, NO_KEYS, at)
    QApplication.processEvents()
    return shown == [True]


def hover(view: MenuView, at: QPoint) -> None:
    """The mouse moves over the view with no button down, as a real one comes back to it."""
    move_with_no_button(view.viewport(), at)


def move_with_no_button(widget: QWidget, at: QPoint) -> None:
    """The mouse moves to ``at`` of ``widget`` with no button down."""
    event = QMouseEvent(
        QEvent.Type.MouseMove,
        QPointF(at),
        QPointF(widget.mapToGlobal(at)),
        Qt.MouseButton.NoButton,
        Qt.MouseButton.NoButton,
        NO_KEYS,
    )
    QApplication.sendEvent(widget, event)
    QApplication.processEvents()


def zoomed_in(view: MenuView) -> QPoint:
    """Puts ``view`` at 200 % on the buttons, where the middle button pans it; returns the centre
    of its viewport."""
    view.set_zoom(2.0)
    view.centerOn(QPointF(400, 520))
    QApplication.processEvents()
    return view.viewport().rect().center()


def scroll_bars(view: MenuView) -> tuple[int, int]:
    return view.horizontalScrollBar().value(), view.verticalScrollBar().value()


def panning_hand(view: MenuView) -> bool:
    """Whether the view shows the closed hand of the panning."""
    return view.cursor().shape() == Qt.CursorShape.ClosedHandCursor


def drawn(scene: MenuScene, element_id: str) -> Rect:
    """Where the element is drawn, in menu pixels."""
    item = scene.item_for(element_id)
    assert item is not None
    rect = item.scene_rect()
    assert rect.x().is_integer() and rect.y().is_integer(), rect
    return Rect(int(rect.x()), int(rect.y()), int(rect.width()), int(rect.height()))


def handle_at(view: MenuView, element_id: str, anchor: HandleAnchor) -> QPoint:
    """The viewport position of a handle of the element, which must be the only one selected."""
    item = view.menu_scene.item_for(element_id)
    assert item is not None
    handles = [h for h in item.handles() if h.anchor is anchor and h.isVisible()]
    assert handles, f"no {anchor.name} handle shown on {element_id}"
    return view.mapFromScene(handles[0].scenePos())


def undo_texts(doc: ProjectDocument) -> list[str]:
    stack = doc.undo_stack
    return [stack.text(index) for index in range(stack.index())]


def at_rest(scene: MenuScene) -> None:
    """No item keeps the mouse, and every element is drawn where the model has it."""
    assert scene.mouseGrabberItem() is None
    menu = scene.menu()
    assert menu is not None
    for element in menu.elements:
        if element.visible:
            assert drawn(scene, element.id) == element.rect, element.id


@pytest.fixture
def canvas(window: MainWindow) -> MenuView:
    """The view of the main menu in the window, at ``ZOOM``, snapping off, the buttons in sight."""
    view = window.current_view()
    assert view is not None
    window.act_snap.setChecked(False)
    view.set_zoom(ZOOM)
    view.centerOn(QPointF(960, 540))
    QApplication.processEvents()
    return view


@pytest.fixture
def on_canvas(canvas: MenuView) -> Mouse:
    return Mouse(canvas)


@pytest.fixture
def plain(editor_view: MenuView) -> MenuScene:
    """``editor_view`` with snapping off, its scene returned."""
    scene = editor_view.menu_scene
    scene.set_snap(False)
    return scene


# --------------------------------------------------------------------------- #
# A right click while a button is held: its menu takes the release of that button
# --------------------------------------------------------------------------- #
class TestARightClickInTheMiddleOfAGesture:
    def test_a_drag_is_given_up_and_the_next_one_moves_the_element_pressed(
        self, window: MainWindow, canvas: MenuView, on_canvas: Mouse
    ) -> None:
        doc, scene = window.document, canvas.menu_scene
        play, scenes = rect_of(doc, PLAY), rect_of(doc, SCENES)
        on_canvas.press(PLAY)
        on_canvas.move(20, 0)
        assert drawn(scene, PLAY) == play.moved(40, 0)
        assert right_click(canvas, on_canvas.last, held=LEFT)
        assert rect_of(doc, PLAY) == play and undo_texts(doc) == []
        at_rest(scene)
        on_canvas.drag(SCENES, 0, 20)
        assert rect_of(doc, SCENES) == scenes.moved(0, 40)
        assert rect_of(doc, PLAY) == play  # it used to move by the drag of the other one
        assert undo_texts(doc) == ["Déplacer"]
        at_rest(scene)

    @pytest.mark.parametrize("how", ["right click", "Escape", "release lost, then a hover"])
    def test_the_lines_of_the_snapping_go_when_the_drag_is_given_up(
        self,
        window: MainWindow,
        canvas: MenuView,
        on_canvas: Mouse,
        elsewhere: QWidget,
        how: str,
    ) -> None:
        # The pink lines of an element that snaps to the edges of another stayed drawn.
        window.act_snap.setChecked(True)
        scene = canvas.menu_scene
        on_canvas.press(PLAY)
        on_canvas.move(0, 6)
        assert scene.hit_lines  # the left edge of the button is the one of another button
        if how == "right click":
            assert right_click(canvas, on_canvas.last, held=LEFT)
        elif how == "Escape":
            QTest.keyClick(canvas, Qt.Key.Key_Escape)
        else:
            lose_release(elsewhere)
            hover(canvas, on_canvas.last + QPoint(5, 5))
        assert scene.hit_lines == ()
        at_rest(scene)

    def test_a_right_click_on_the_element_being_dragged_keeps_it_selected(
        self, window: MainWindow, canvas: MenuView, on_canvas: Mouse
    ) -> None:
        # The element under the pointer is picked where it is drawn, before the drag is given up
        # and the element goes back: picked after, the pointer found nothing, and the click
        # cleared the selection, which greyed out Cut, Copy and Delete.
        scene = canvas.menu_scene
        on_canvas.press(PLAY)
        on_canvas.move(0, 28)  # 56 pixels of the menu: below the element, beside the others
        assert right_click(canvas, on_canvas.last, held=LEFT)
        assert scene.selected_ids() == [PLAY]
        assert window.act_cut.isEnabled()
        assert window.act_copy.isEnabled()
        assert window.act_delete.isEnabled()
        at_rest(scene)

    @pytest.mark.parametrize("anchor", [HandleAnchor.SE, HandleAnchor.NW], ids=["SE", "NW"])
    @pytest.mark.parametrize("keys", [NO_KEYS, CTRL], ids=["plain", "Ctrl"])
    def test_a_resize_is_given_up_and_a_click_on_its_handle_saves_nothing(
        self,
        window: MainWindow,
        canvas: MenuView,
        on_canvas: Mouse,
        anchor: HandleAnchor,
        keys: Qt.KeyboardModifier,
    ) -> None:
        doc, scene = window.document, canvas.menu_scene
        play, scenes = rect_of(doc, PLAY), rect_of(doc, SCENES)
        scene.select_ids([PLAY])
        QApplication.processEvents()
        on_canvas.last = handle_at(canvas, PLAY, anchor)
        QTest.mousePress(canvas.viewport(), LEFT, NO_KEYS, on_canvas.last)
        on_canvas.move(10, 10)
        preview = drawn(scene, PLAY)
        assert (preview.width, preview.height) != (play.width, play.height)
        # with Ctrl the handle stays shown, and its release of the right button used to save it
        assert right_click(canvas, on_canvas.last, held=LEFT, keys=keys)
        assert rect_of(doc, PLAY) == play and undo_texts(doc) == []
        at_rest(scene)  # the preview is not drawn any more
        on_canvas.drag(SCENES, 0, 20)  # elsewhere: that element moves, not the other one
        assert rect_of(doc, SCENES) == scenes.moved(0, 40) and rect_of(doc, PLAY) == play
        scene.select_ids([PLAY])
        QApplication.processEvents()
        on_canvas.last = handle_at(canvas, PLAY, anchor)
        QTest.mousePress(canvas.viewport(), LEFT, NO_KEYS, on_canvas.last)
        on_canvas.release()  # a click on the handle: it used to save the preview
        assert rect_of(doc, PLAY) == play
        assert undo_texts(doc) == ["Déplacer"]
        at_rest(scene)

    def test_no_rubber_band_is_left_after_a_resize_given_up(
        self, window: MainWindow, canvas: MenuView, on_canvas: Mouse
    ) -> None:
        scene = canvas.menu_scene
        scene.select_ids([PLAY])
        QApplication.processEvents()
        on_canvas.last = handle_at(canvas, PLAY, HandleAnchor.SE)
        QTest.mousePress(canvas.viewport(), LEFT, NO_KEYS, on_canvas.last)
        on_canvas.move(10, 10)
        assert right_click(canvas, on_canvas.last, held=LEFT)
        on_canvas.press(EXTRAS)  # no move in between, which would have ended the band
        on_canvas.move(0, 30)
        assert canvas.rubberBandRect().isNull()  # it used to select what it went over
        assert scene.selected_ids() == [EXTRAS]
        on_canvas.release()
        assert undo_texts(window.document) == ["Déplacer"]
        at_rest(scene)

    def test_a_rubber_band_is_given_up(
        self, window: MainWindow, canvas: MenuView, on_canvas: Mouse
    ) -> None:
        scene = canvas.menu_scene
        on_canvas.press(EMPTY)
        on_canvas.move(40, 30)
        assert not canvas.rubberBandRect().isNull()
        assert right_click(canvas, on_canvas.last, held=LEFT)
        assert canvas.rubberBandRect().isNull()
        on_canvas.press(SCENES)
        on_canvas.move(0, 30)
        assert canvas.rubberBandRect().isNull() and scene.selected_ids() == [SCENES]
        on_canvas.release()
        assert undo_texts(window.document) == ["Déplacer"]
        at_rest(scene)

    def test_a_guide_in_hand_is_given_up(
        self, window: MainWindow, canvas: MenuView, on_canvas: Mouse
    ) -> None:
        doc = window.document
        menu_id = doc.project.menus[0].id
        assert guide_ops.add_guide(doc, menu_id, GuideOrientation.VERTICAL, 1000)
        doc.undo_stack.clear()
        window.act_rulers.setChecked(True)
        QApplication.processEvents()
        play = rect_of(doc, PLAY)
        on_canvas.press((1000, 900))  # on the guide, below the buttons
        on_canvas.move(30, 0)
        assert 1000 not in guide_columns(canvas.menu_scene)  # drawn where the mouse is
        assert right_click(canvas, on_canvas.last, held=LEFT)
        assert not canvas._guides.active  # at once, before the mouse moves
        assert 1000 in guide_columns(canvas.menu_scene)
        hover(canvas, on_canvas.last + QPoint(40, 0))
        on_canvas.drag(PLAY, 10, 0)  # its release used to put the guide where it was let go of
        assert [guide.position for guide in doc.require_menu(menu_id).guides] == [1000]
        assert rect_of(doc, PLAY) == play.moved(20, 0)
        assert undo_texts(doc) == ["Déplacer"]
        at_rest(canvas.menu_scene)

    def test_the_panning_is_given_up(self, canvas: MenuView) -> None:
        canvas.set_zoom(2.0)
        canvas.centerOn(QPointF(960, 540))
        QApplication.processEvents()
        start = canvas.viewport().rect().center()
        QTest.mousePress(canvas.viewport(), MIDDLE, NO_KEYS, start)
        QTest.mouseMove(canvas.viewport(), start + QPoint(30, 0))
        assert panning_hand(canvas)
        assert right_click(canvas, start + QPoint(30, 0), held=MIDDLE)
        assert not panning_hand(canvas)  # at once, before the mouse moves
        bars = scroll_bars(canvas)
        hover(canvas, start + QPoint(130, 40))  # it used to pan the view with no button down
        assert scroll_bars(canvas) == bars

    def test_the_ordinary_right_click_is_unchanged(
        self, window: MainWindow, canvas: MenuView, on_canvas: Mouse
    ) -> None:
        doc, scene = window.document, canvas.menu_scene
        extras = rect_of(doc, EXTRAS)
        scene.select_ids([SCENES])
        assert right_click(canvas, on_canvas.at(PLAY))
        assert scene.selected_ids() == [PLAY]  # the element under the mouse, alone
        assert undo_texts(doc) == []
        at_rest(scene)
        on_canvas.drag(EXTRAS, 10, 5)
        assert rect_of(doc, EXTRAS) == extras.moved(20, 10)
        assert undo_texts(doc) == ["Déplacer"]
        at_rest(scene)


# --------------------------------------------------------------------------- #
# The release went to another window: the next press of the left button
# --------------------------------------------------------------------------- #
@pytest.fixture
def elsewhere(qapp: QApplication) -> Iterator[QWidget]:
    """Another window, which takes a release."""
    widget = QWidget()
    widget.resize(200, 100)
    widget.show()
    qapp.processEvents()
    yield widget
    widget.close()


def lose_release(elsewhere: QWidget, button: Qt.MouseButton = LEFT) -> None:
    """The release of ``button`` goes to another window."""
    QTest.mouseRelease(elsewhere, button, NO_KEYS, QPoint(5, 5))
    QApplication.processEvents()


class TestAMoveAfterALostRelease:
    """The mouse comes back over the canvas with no button down: Qt lets go of the item that had
    the mouse, and the gesture is given up at once, before the user aims at what is drawn."""

    @pytest.mark.parametrize("gesture", ["drag", "resize"])
    @pytest.mark.parametrize(
        "then", ["click on the handle", "drag of the handle", "drag of the element"]
    )
    def test_the_gesture_is_given_up_and_the_next_press_reaches_what_is_drawn(
        self,
        doc: ProjectDocument,
        editor_view: MenuView,
        plain: MenuScene,
        mouse: Mouse,
        elsewhere: QWidget,
        gesture: str,
        then: str,
    ) -> None:
        play = rect_of(doc, PLAY)
        if gesture == "drag":
            mouse.press(PLAY)
        else:
            plain.select_ids([PLAY])
            QApplication.processEvents()
            mouse.last = handle_at(editor_view, PLAY, HandleAnchor.SE)
            QTest.mousePress(editor_view.viewport(), LEFT, NO_KEYS, mouse.last)
        mouse.move(20, 10)
        assert drawn(plain, PLAY) != play
        lose_release(elsewhere)
        hover(editor_view, mouse.last + QPoint(5, 5))
        at_rest(plain)  # at once, the handles with it: a dragged element used to stay drawn there
        assert plain.selected_ids() == [PLAY] and undo_texts(doc) == []
        if then == "drag of the element":  # pressed where it is drawn, which it used to miss
            mouse.drag(PLAY, 10, 5)
            assert rect_of(doc, PLAY) == play.moved(20, 10)
            assert undo_texts(doc) == ["Déplacer"]
        else:  # pressed where the user sees it: the click used to clear the selection, and the
            # drag to draw a rubber band or to move the element
            mouse.last = handle_at(editor_view, PLAY, HandleAnchor.SE)
            QTest.mousePress(editor_view.viewport(), LEFT, NO_KEYS, mouse.last)
            if then == "drag of the handle":
                mouse.move(10, 5)
            mouse.release()
            if then == "click on the handle":
                assert rect_of(doc, PLAY) == play and undo_texts(doc) == []
            else:
                assert rect_of(doc, PLAY) == Rect(play.x, play.y, play.width + 20, play.height + 10)
                assert undo_texts(doc) == ["Redimensionner"]
        assert plain.selected_ids() == [PLAY]
        at_rest(plain)

    def test_a_lost_middle_release_stops_the_panning(
        self, editor_view: MenuView, elsewhere: QWidget
    ) -> None:
        centre = zoomed_in(editor_view)
        QTest.mousePress(editor_view.viewport(), MIDDLE, NO_KEYS, centre)
        QTest.mouseMove(editor_view.viewport(), centre + QPoint(30, 0))
        lose_release(elsewhere, MIDDLE)
        bars = scroll_bars(editor_view)
        hover(editor_view, centre + QPoint(130, 40))  # it used to pan the view with no button
        assert scroll_bars(editor_view) == bars and not panning_hand(editor_view)

    def test_a_rubber_band_is_given_up_even_near_where_it_began(
        self, editor_view: MenuView, plain: MenuScene, mouse: Mouse, elsewhere: QWidget
    ) -> None:
        mouse.press(EMPTY)
        start = mouse.last
        mouse.move(40, 30)
        assert not editor_view.rubberBandRect().isNull()
        lose_release(elsewhere)
        hover(editor_view, start + QPoint(2, 2))  # Qt ends a band only farther from its start
        assert editor_view.rubberBandRect().isNull()
        at_rest(plain)


class TestAPressAfterALostRelease:
    """The next press comes with no move before it: a press of the left button gives up what lost
    its release, before its item gets it."""

    def test_a_drag_is_given_up_and_the_press_goes_to_the_element_under_the_mouse(
        self, doc: ProjectDocument, plain: MenuScene, mouse: Mouse, elsewhere: QWidget
    ) -> None:
        play, scenes = rect_of(doc, PLAY), rect_of(doc, SCENES)
        mouse.press(PLAY)
        mouse.move(20, 0)
        lose_release(elsewhere)
        mouse.drag(SCENES, 0, 20)
        assert rect_of(doc, SCENES) == scenes.moved(0, 40)
        assert rect_of(doc, PLAY) == play
        assert undo_texts(doc) == ["Déplacer"]
        at_rest(plain)

    def test_a_drag_is_given_up_by_a_left_press_made_with_the_right_button_down(
        self,
        doc: ProjectDocument,
        editor_view: MenuView,
        plain: MenuScene,
        mouse: Mouse,
        elsewhere: QWidget,
    ) -> None:
        play, scenes = rect_of(doc, PLAY), rect_of(doc, SCENES)
        viewport = editor_view.viewport()
        mouse.press(PLAY)
        mouse.move(20, 0)
        lose_release(elsewhere)
        QTest.mousePress(viewport, RIGHT, NO_KEYS, mouse.at(SCENES))  # its menu: at its release
        mouse.press(SCENES)  # it used to go to PLAY, which had kept the mouse
        assert plain.mouseGrabberItem() is plain.item_for(SCENES)
        assert drawn(plain, PLAY) == play
        mouse.move(0, 20)
        mouse.release()
        QTest.mouseRelease(viewport, RIGHT, NO_KEYS, mouse.last)
        QApplication.processEvents()
        assert rect_of(doc, SCENES) == scenes.moved(0, 40) and rect_of(doc, PLAY) == play
        assert undo_texts(doc) == ["Déplacer"]
        at_rest(plain)

    def test_a_guide_in_hand_is_left_where_it_was(
        self, doc: ProjectDocument, ruled_view: MenuView, mouse: Mouse, elsewhere: QWidget
    ) -> None:
        menu_id = doc.project.menus[0].id
        assert guide_ops.add_guide(doc, menu_id, GuideOrientation.VERTICAL, 1000)
        doc.undo_stack.clear()
        guides = GuideMouse(ruled_view)
        guides.press(guides.at(1000, 900))
        guides.move_to(guides.at(1060, 900))
        lose_release(elsewhere)
        mouse.click(EMPTY)  # its release used to move the guide there
        assert doc.require_menu(menu_id).guides == [Guide(GuideOrientation.VERTICAL, 1000)]
        assert undo_texts(doc) == [] and not ruled_view._guides.active

    def test_the_panning_stops(
        self, editor_view: MenuView, mouse: Mouse, elsewhere: QWidget
    ) -> None:
        centre = zoomed_in(editor_view)
        QTest.mousePress(editor_view.viewport(), MIDDLE, NO_KEYS, centre)
        QTest.mouseMove(editor_view.viewport(), centre + QPoint(30, 0))
        assert panning_hand(editor_view)
        lose_release(elsewhere, MIDDLE)
        mouse.last = centre + QPoint(30, 0)
        QTest.mousePress(editor_view.viewport(), LEFT, NO_KEYS, mouse.last)
        assert not panning_hand(editor_view)  # the closed hand used to stay
        mouse.release()
        bars = scroll_bars(editor_view)
        hover(editor_view, centre + QPoint(130, 40))
        assert scroll_bars(editor_view) == bars

    @pytest.mark.parametrize("hover_first", [False, True], ids=["straight", "hover on the ruler"])
    def test_a_press_on_a_ruler_gives_up_a_guide_in_hand_and_pulls_a_new_one(
        self, doc: ProjectDocument, ruled_view: MenuView, elsewhere: QWidget, hover_first: bool
    ) -> None:
        menu_id = doc.project.menus[0].id
        vertical, horizontal = GuideOrientation.VERTICAL, GuideOrientation.HORIZONTAL
        assert guide_ops.add_guide(doc, menu_id, vertical, 1000)
        doc.undo_stack.clear()
        guides = GuideMouse(ruled_view)
        guides.press(guides.at(1000, 900))
        guides.move_to(guides.at(1060, 900))
        lose_release(elsewhere)
        if hover_first:  # the mouse comes back over the ruler, not over the canvas
            move_with_no_button(ruled_view._rulers.horizontal, QPoint(300, 10))
            assert not ruled_view._guides.active
            # the guide used to follow the mouse there, and so to be drawn nowhere
            assert 1000 in guide_columns(ruled_view.menu_scene)
        guides.drag_out(horizontal, guides.at(1000, 500))  # the old guide used to move instead
        assert doc.require_menu(menu_id).guides == [Guide(vertical, 1000), Guide(horizontal, 500)]
        assert undo_texts(doc) == ["Ajouter un repère"]


# --------------------------------------------------------------------------- #
# Another button during a gesture: the middle one pans, and the panning takes its release
# --------------------------------------------------------------------------- #
class TestAnotherButtonDuringAGesture:
    @pytest.mark.parametrize("gesture", ["drag", "rubber band"])
    def test_a_middle_release_after_that_of_the_left_button_leaves_nothing(
        self,
        doc: ProjectDocument,
        editor_view: MenuView,
        plain: MenuScene,
        mouse: Mouse,
        gesture: str,
    ) -> None:
        play = rect_of(doc, PLAY)
        mouse.press(PLAY if gesture == "drag" else EMPTY)
        mouse.move(20, 10)
        assert (gesture == "drag") == editor_view.rubberBandRect().isNull()
        QTest.mousePress(editor_view.viewport(), MIDDLE, NO_KEYS, mouse.last)
        mouse.release()  # the left button first: the middle one is still down
        QTest.mouseRelease(editor_view.viewport(), MIDDLE, NO_KEYS, mouse.last)
        QApplication.processEvents()
        # the element used to keep the mouse, and the rubber band to stay drawn
        assert editor_view.rubberBandRect().isNull()
        at_rest(plain)
        if gesture == "drag":
            assert rect_of(doc, PLAY) == play.moved(40, 20)
            assert undo_texts(doc) == ["Déplacer"]
        else:
            assert undo_texts(doc) == []

    def test_a_left_press_with_the_middle_button_held_reaches_the_element_under_it(
        self, doc: ProjectDocument, editor_view: MenuView, plain: MenuScene, mouse: Mouse
    ) -> None:
        play, scenes = rect_of(doc, PLAY), rect_of(doc, SCENES)
        mouse.press(PLAY)
        mouse.move(20, 0)
        QTest.mousePress(editor_view.viewport(), MIDDLE, NO_KEYS, mouse.last)
        mouse.release()  # PLAY is written, and Qt keeps it as the item that has the mouse
        mouse.press(SCENES)  # the middle button still down: this press used to go to PLAY
        assert plain.mouseGrabberItem() is plain.item_for(SCENES)
        QTest.mouseRelease(editor_view.viewport(), MIDDLE, NO_KEYS, mouse.last)
        mouse.move(0, 20)  # the left button still down: its drag goes on
        mouse.release()
        assert rect_of(doc, SCENES) == scenes.moved(0, 40)
        assert rect_of(doc, PLAY) == play.moved(40, 0)
        assert undo_texts(doc) == ["Déplacer", "Déplacer"]
        assert plain.selected_ids() == [SCENES]
        at_rest(plain)

    def test_a_drag_goes_on_through_a_middle_press_a_panning_and_its_release(
        self, doc: ProjectDocument, editor_view: MenuView, plain: MenuScene, mouse: Mouse
    ) -> None:
        zoomed_in(editor_view)
        play = rect_of(doc, PLAY)
        mouse.press(PLAY)
        mouse.move(20, 0)
        bars = scroll_bars(editor_view)
        QTest.mousePress(editor_view.viewport(), MIDDLE, NO_KEYS, mouse.last)
        mouse.move(30, 10)
        assert scroll_bars(editor_view) != bars  # the view pans
        QTest.mouseRelease(editor_view.viewport(), MIDDLE, NO_KEYS, mouse.last)
        mouse.move(10, 0)
        mouse.release()
        assert rect_of(doc, PLAY) != play
        assert undo_texts(doc) == ["Déplacer"]  # written once, at the release
        at_rest(plain)

    @pytest.mark.parametrize("held", [MIDDLE, RIGHT], ids=["middle", "right"])
    def test_a_left_press_does_not_give_up_what_a_button_still_down_is_doing(
        self,
        doc: ProjectDocument,
        editor_view: MenuView,
        plain: MenuScene,
        mouse: Mouse,
        held: Qt.MouseButton,
    ) -> None:
        viewport = editor_view.viewport()
        if held == MIDDLE:  # the panning
            centre = zoomed_in(editor_view)
            QTest.mousePress(viewport, MIDDLE, NO_KEYS, centre)
            QTest.mouseMove(viewport, centre + QPoint(30, 0))
            mouse.press(PLAY)
            bars = scroll_bars(editor_view)
            QTest.mouseMove(viewport, mouse.last + QPoint(20, 10))
            assert scroll_bars(editor_view) != bars and panning_hand(editor_view)
        else:  # the rubber band that a right press draws until its menu, at the release
            QTest.mousePress(viewport, RIGHT, NO_KEYS, mouse.at(EMPTY))
            QTest.mouseMove(viewport, mouse.at(EMPTY) + QPoint(40, 30))
            band = editor_view.rubberBandRect()
            assert not band.isNull()
            mouse.press((1300.0, 900.0))
            assert editor_view.rubberBandRect() == band
        QTest.mouseRelease(viewport, held, NO_KEYS, mouse.last)
        if held == MIDDLE:
            mouse.move(10, 0)  # the left button still down: the drag of PLAY goes on
        mouse.release()
        QApplication.processEvents()
        assert undo_texts(doc) == (["Déplacer"] if held == MIDDLE else [])
        at_rest(plain)


# --------------------------------------------------------------------------- #
# Escape during a gesture
# --------------------------------------------------------------------------- #
class TestEscapeDuringAGesture:
    @pytest.mark.parametrize("anchor", list(HandleAnchor), ids=[a.name for a in HandleAnchor])
    def test_a_resize_is_given_up_whatever_the_handle(
        self,
        doc: ProjectDocument,
        editor_view: MenuView,
        plain: MenuScene,
        mouse: Mouse,
        anchor: HandleAnchor,
    ) -> None:
        play = rect_of(doc, PLAY)
        plain.select_ids([PLAY])
        QApplication.processEvents()
        mouse.last = handle_at(editor_view, PLAY, anchor)
        QTest.mousePress(editor_view.viewport(), LEFT, NO_KEYS, mouse.last)
        mouse.move(10, 10)
        assert drawn(plain, PLAY) != play
        QTest.keyClick(editor_view, Qt.Key.Key_Escape)
        assert drawn(plain, PLAY) == play  # at once, not at the release
        mouse.move(5, 5)
        mouse.release()  # NW, N, NE, SW and W used to save the preview here
        assert rect_of(doc, PLAY) == play and undo_texts(doc) == []
        assert plain.selected_ids() == []  # Escape still clears the selection
        at_rest(plain)

    def test_a_drag_is_given_up(
        self, doc: ProjectDocument, editor_view: MenuView, plain: MenuScene, mouse: Mouse
    ) -> None:
        play = rect_of(doc, PLAY)
        mouse.press(PLAY)
        mouse.move(20, 10)
        assert drawn(plain, PLAY) == play.moved(40, 20)
        QTest.keyClick(editor_view, Qt.Key.Key_Escape)
        assert drawn(plain, PLAY) == play  # at once, not at the release
        mouse.move(10, 0)  # the element does not follow the mouse any more
        assert drawn(plain, PLAY) == play
        mouse.release()  # the drag used to be written here
        assert rect_of(doc, PLAY) == play and undo_texts(doc) == []
        assert plain.selected_ids() == []
        at_rest(plain)


# --------------------------------------------------------------------------- #
# Ctrl+A during a drag
# --------------------------------------------------------------------------- #
def test_the_elements_that_join_the_selection_during_a_drag_stay_where_they_are(
    window: MainWindow, canvas: MenuView, on_canvas: Mouse
) -> None:
    doc, scene = window.document, canvas.menu_scene
    play = rect_of(doc, PLAY)
    on_canvas.press(PLAY)
    on_canvas.move(10, 0)
    window.act_select_all.trigger()  # Ctrl+A, the left button down
    on_canvas.move(10, 5)
    assert set(scene.selected_ids()) > {PLAY, SCENES, EXTRAS}
    # Qt moved them from the corner of the menu, where they stayed drawn after the release
    assert drawn(scene, SCENES) == rect_of(doc, SCENES)
    assert drawn(scene, EXTRAS) == rect_of(doc, EXTRAS)
    assert drawn(scene, PLAY) == play.moved(40, 10)
    on_canvas.release()
    assert rect_of(doc, PLAY) == play.moved(40, 10)
    assert undo_texts(doc) == ["Déplacer"]
    at_rest(scene)


@pytest.mark.parametrize("anchor", [HandleAnchor.SE, HandleAnchor.NW], ids=["SE", "NW"])
def test_a_resize_whose_handle_goes_with_the_selection_is_given_up(
    window: MainWindow, canvas: MenuView, on_canvas: Mouse, anchor: HandleAnchor
) -> None:
    doc, scene = window.document, canvas.menu_scene
    play = rect_of(doc, PLAY)
    scene.select_ids([PLAY])
    QApplication.processEvents()
    on_canvas.last = handle_at(canvas, PLAY, anchor)
    QTest.mousePress(canvas.viewport(), LEFT, NO_KEYS, on_canvas.last)
    on_canvas.move(10, 10)
    window.act_select_all.trigger()  # Ctrl+A: no handle is shown on a selection of several
    assert drawn(scene, PLAY) == play  # the preview used to stay drawn
    on_canvas.move(5, 5)
    on_canvas.release()  # NW used to save the preview here
    assert rect_of(doc, PLAY) == play and undo_texts(doc) == []
    at_rest(scene)


# --------------------------------------------------------------------------- #
# The simulation begins with the button down (F5)
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("gesture", ["drag", "resize", "rubber band"])
def test_the_simulation_that_begins_gives_up_the_gesture(
    doc: ProjectDocument, editor_view: MenuView, plain: MenuScene, mouse: Mouse, gesture: str
) -> None:
    play = rect_of(doc, PLAY)
    if gesture == "resize":
        plain.select_ids([PLAY])
        QApplication.processEvents()
        mouse.last = handle_at(editor_view, PLAY, HandleAnchor.SE)
        QTest.mousePress(editor_view.viewport(), LEFT, NO_KEYS, mouse.last)
    else:
        mouse.press(PLAY if gesture == "drag" else EMPTY)
    mouse.move(20, 10)
    plain.set_simulation(True)
    assert editor_view.rubberBandRect().isNull()
    at_rest(plain)  # at once
    mouse.move(10, 0)
    mouse.release()
    assert rect_of(doc, PLAY) == play and undo_texts(doc) == []
    at_rest(plain)


# --------------------------------------------------------------------------- #
# What has not changed: the gestures whose release comes
# --------------------------------------------------------------------------- #
def test_a_drag_and_a_resize_whose_release_comes_are_written_once_each(
    doc: ProjectDocument, editor_view: MenuView, plain: MenuScene, mouse: Mouse
) -> None:
    play = rect_of(doc, PLAY)
    mouse.drag(PLAY, 20, 10)
    assert rect_of(doc, PLAY) == play.moved(40, 20)
    plain.select_ids([PLAY])
    QApplication.processEvents()
    mouse.last = handle_at(editor_view, PLAY, HandleAnchor.SE)
    QTest.mousePress(editor_view.viewport(), LEFT, NO_KEYS, mouse.last)
    mouse.move(10, 5)
    mouse.release()
    moved = play.moved(40, 20)
    assert rect_of(doc, PLAY) == Rect(moved.x, moved.y, moved.width + 20, moved.height + 10)
    assert undo_texts(doc) == ["Déplacer", "Redimensionner"]
    assert plain.selected_ids() == [PLAY]
    at_rest(plain)


def test_escape_with_nothing_going_on_clears_the_selection(
    editor_view: MenuView, plain: MenuScene
) -> None:
    plain.select_ids([PLAY, SCENES])
    QTest.keyClick(editor_view, Qt.Key.Key_Escape)
    assert plain.selected_ids() == []
