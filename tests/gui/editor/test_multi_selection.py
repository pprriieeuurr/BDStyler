"""Several items at once, with the real mouse: Shift adds to the selection as Ctrl does, and a
rubber band can be drawn from a locked element, which it leaves where it is.

Qt knows Ctrl alone, so Shift+click replaced the selection. And Qt gives a press to any element
that can be selected: a drag from a locked one, which cannot be moved, did nothing, while the
templates lock their decorations, whose frames cover most of the menu ("Movie and extras",
"Wedding"): a band drawn inside them picked no button. A band drawn from outside took the frames
with the buttons, and Delete then removed them.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator

import pytest
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QWheelEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QWidget

from bdstyler.core.templates import build_template, templates
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.main_window import MainWindow
from bdstyler.gui.menu_editor.scene import MenuScene
from bdstyler.gui.menu_editor.view import MenuView
from bdstyler.models import Button, Menu, Project, Rect, ShapeElement

from .conftest import BUTTONS, NO_KEYS, ZOOM, Mouse, Place
from .editor_support import lock, rect_of
from .test_lost_release import at_rest, hover, lose_release, right_click

CTRL = Qt.KeyboardModifier.ControlModifier
SHIFT = Qt.KeyboardModifier.ShiftModifier
LEFT = Qt.MouseButton.LeftButton
PLAY, SCENES, EXTRAS = BUTTONS
TITLE, LOGO, FRAME = "titre", "logo", "frame"
#: Where only the frame of ``framed`` is, in menu pixels.
IN_FRAME = (1000.0, 900.0)
#: A band from ``IN_FRAME`` to here goes over the three buttons, and nothing else but the frame.
OVER_BUTTONS = (100.0, 380.0)
BOTH_KEYS = pytest.mark.parametrize("keys", [CTRL, SHIFT], ids=["Ctrl", "Shift"])


@pytest.fixture
def framed(named_project: Project) -> Project:
    """``named_project`` with a locked frame behind everything, as the templates have it."""
    frame = ShapeElement(
        id=FRAME,
        rect=Rect(80, 60, 1760, 960),
        fill="#00000000",
        stroke_color="#D4AF37",
        stroke_width=3,
        locked=True,
    )
    named_project.menus[0].elements.insert(0, frame)
    return named_project


@pytest.fixture
def scene(editor_view: MenuView) -> MenuScene:
    scene = editor_view.menu_scene
    scene.set_snap(False)  # what a drag moves is where the mouse puts it
    return scene


def band(
    mouse: Mouse,
    start: Place,
    end: tuple[float, float],
    keys: Qt.KeyboardModifier = NO_KEYS,
) -> None:
    """A rubber band drawn from ``start`` to ``end`` (menu pixels) with the left button."""
    mouse.press(start, keys)
    across = mouse.at(end) - mouse.last
    mouse.move(across.x() // 2, across.y() // 2)
    mouse.move(across.x() - across.x() // 2, across.y() - across.y() // 2)
    assert not mouse.view.rubberBandRect().isNull()
    mouse.release(keys)


# --------------------------------------------------------------------------- #
# Shift does what Ctrl does
# --------------------------------------------------------------------------- #
class TestShift:
    @pytest.mark.usefixtures("named_project")
    def test_a_shift_click_adds_an_element_and_takes_it_out(
        self, scene: MenuScene, mouse: Mouse
    ) -> None:
        mouse.click(TITLE)
        mouse.click(LOGO, SHIFT)
        assert scene.selected_ids() == [TITLE, LOGO]
        mouse.click(LOGO, SHIFT)
        assert scene.selected_ids() == [TITLE]

    @pytest.mark.usefixtures("grouped_project")
    def test_a_shift_click_takes_a_whole_group(self, scene: MenuScene, mouse: Mouse) -> None:
        mouse.click(LOGO)
        mouse.click(SCENES, SHIFT)
        assert scene.selected_ids() == [LOGO, *BUTTONS]
        mouse.click(PLAY, SHIFT)
        assert scene.selected_ids() == [LOGO]

    @pytest.mark.usefixtures("named_project")
    def test_a_shift_drag_of_another_element_moves_it_with_the_selection(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        title, logo, steps = rect_of(doc, TITLE), rect_of(doc, LOGO), doc.undo_stack.count()
        mouse.click(TITLE)
        mouse.drag(LOGO, 20, 10, SHIFT)  # 40 × 20 menu pixels
        assert scene.selected_ids() == [TITLE, LOGO]
        assert rect_of(doc, TITLE) == title.moved(40, 20)
        assert rect_of(doc, LOGO) == logo.moved(40, 20)
        assert doc.undo_stack.count() == steps + 1

    @pytest.mark.usefixtures("named_project")
    def test_a_shift_band_adds_to_the_selection(self, scene: MenuScene, mouse: Mouse) -> None:
        mouse.click(LOGO)
        band(mouse, (100, 380), (220, 460), SHIFT)  # reaches "btn-play" only
        assert scene.selected_ids() == [LOGO, PLAY]

    @pytest.mark.usefixtures("named_project")
    def test_a_shift_click_on_an_empty_part_keeps_the_selection(
        self, scene: MenuScene, mouse: Mouse
    ) -> None:
        mouse.click(LOGO)
        mouse.click((1200, 800), SHIFT)
        assert scene.selected_ids() == [LOGO]


@pytest.mark.usefixtures("framed")
@BOTH_KEYS
@pytest.mark.parametrize("place", [LOGO, IN_FRAME, (20, 1060)], ids=["element", "locked", "empty"])
def test_two_quick_clicks_with_ctrl_or_shift_are_two_clicks(
    scene: MenuScene, mouse: Mouse, keys: Qt.KeyboardModifier, place: Place
) -> None:
    # Qt sends the second click as a double click, which narrows the selection to the element and
    # asks for its properties: with the key held, it left nothing selected once released.
    asked: list[str] = []
    scene.editRequested.connect(asked.append)
    mouse.click(TITLE)
    mouse.click(place, keys)
    QTest.mouseDClick(mouse.view.viewport(), LEFT, keys, mouse.last)
    mouse.release(keys)
    assert scene.selected_ids() == [TITLE]
    assert asked == []


# --------------------------------------------------------------------------- #
# A locked element: the band drawn from it, and left without it
# --------------------------------------------------------------------------- #
@pytest.mark.usefixtures("framed")
class TestABandFromALockedElement:
    def test_it_selects_the_elements_it_touches_and_not_the_locked_one(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        assert mouse.view.itemAt(mouse.at(IN_FRAME)) is scene.item_for(FRAME)
        steps = doc.undo_stack.count()
        band(mouse, IN_FRAME, OVER_BUTTONS)
        assert scene.selected_ids() == list(BUTTONS)
        assert doc.undo_stack.count() == steps
        at_rest(scene)

    def test_the_elements_it_selects_then_move_together(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        before = [rect_of(doc, element_id) for element_id in BUTTONS]
        frame, steps = rect_of(doc, FRAME), doc.undo_stack.count()
        band(mouse, IN_FRAME, OVER_BUTTONS)
        mouse.drag(PLAY, 20, 10)  # 40 × 20 menu pixels
        assert [rect_of(doc, element_id) for element_id in BUTTONS] == [
            rect.moved(40, 20) for rect in before
        ]
        assert rect_of(doc, FRAME) == frame
        assert doc.undo_stack.count() == steps + 1

    def test_a_band_drawn_around_it_leaves_it_out_too(self, scene: MenuScene, mouse: Mouse) -> None:
        band(mouse, (20, 1060), (1900, 240))  # from outside the frame, over the buttons
        assert scene.selected_ids() == list(BUTTONS)

    @BOTH_KEYS
    def test_with_ctrl_or_shift_it_adds_and_keeps_what_was_selected(
        self, scene: MenuScene, mouse: Mouse, keys: Qt.KeyboardModifier
    ) -> None:
        mouse.click(IN_FRAME)  # the locked element itself
        mouse.click(LOGO, keys)
        band(mouse, IN_FRAME, OVER_BUTTONS, keys)
        assert scene.selected_ids() == [FRAME, LOGO, *BUTTONS]

    @pytest.mark.parametrize("keys", [NO_KEYS, CTRL, SHIFT], ids=["no key", "Ctrl", "Shift"])
    def test_right_after_a_click_on_it_a_band_is_drawn_too(
        self, scene: MenuScene, mouse: Mouse, keys: Qt.KeyboardModifier
    ) -> None:
        # Qt sends the second press of a double click as a double click alone, and draws no band
        # from one
        asked: list[str] = []
        scene.editRequested.connect(asked.append)
        mouse.click(IN_FRAME, keys)  # the frame is selected
        QTest.mouseDClick(mouse.view.viewport(), LEFT, keys, mouse.last)
        across = mouse.at(OVER_BUTTONS) - mouse.last
        mouse.move(across.x(), across.y())
        assert not mouse.view.rubberBandRect().isNull()
        mouse.release(keys)
        assert scene.selected_ids() == ([FRAME] if keys != NO_KEYS else []) + list(BUTTONS)
        assert asked == []
        at_rest(scene)

    def test_a_band_that_comes_back_to_its_start_is_no_click(
        self, scene: MenuScene, mouse: Mouse
    ) -> None:
        mouse.press(IN_FRAME)
        mouse.move(40, 30)
        mouse.move(-40, -30)
        mouse.release()
        assert scene.selected_ids() == []

    def test_a_scroll_during_the_band_does_not_take_it(
        self, editor_view: MenuView, scene: MenuScene, mouse: Mouse
    ) -> None:
        editor_view.set_zoom(1.0)  # the menu no longer fits: the wheel scrolls
        editor_view.centerOn(QPointF(960, 540))
        QApplication.processEvents()
        mouse.press((900, 300))
        mouse.move(-300, 30)  # a band over the frame alone, above the buttons
        assert scene.selected_ids() == []
        wheel = QWheelEvent(
            QPointF(mouse.last),
            QPointF(editor_view.viewport().mapToGlobal(mouse.last)),
            QPoint(0, 0),
            QPoint(0, -120),
            LEFT,
            NO_KEYS,
            Qt.ScrollPhase.NoScrollPhase,
            False,
        )
        QApplication.sendEvent(editor_view.viewport(), wheel)
        # Qt works the band out again, lower down the menu: a button comes into it, the frame
        # still does not
        assert scene.selected_ids() == [PLAY]
        mouse.release()
        assert scene.selected_ids() == [PLAY]

    def test_select_all_still_takes_it(self, scene: MenuScene) -> None:
        scene.select_all()
        assert FRAME in scene.selected_ids()


@pytest.mark.usefixtures("framed")
class TestAClickOnALockedElement:
    def test_it_selects_it_without_handles(self, scene: MenuScene, mouse: Mouse) -> None:
        mouse.click(LOGO)
        mouse.click(IN_FRAME)
        assert scene.selected_ids() == [FRAME]
        item = scene.item_for(FRAME)
        assert item is not None and not any(handle.isVisible() for handle in item.handles())

    def test_a_mouse_that_moved_too_little_for_a_band_is_a_click(
        self, scene: MenuScene, mouse: Mouse
    ) -> None:
        mouse.press(IN_FRAME)
        mouse.move(2, 1)  # less than the distance that begins a drag
        mouse.release()
        assert scene.selected_ids() == [FRAME]

    @BOTH_KEYS
    def test_with_ctrl_or_shift_it_is_added_and_taken_out(
        self, scene: MenuScene, mouse: Mouse, keys: Qt.KeyboardModifier
    ) -> None:
        mouse.click(LOGO)
        mouse.click(IN_FRAME, keys)
        assert scene.selected_ids() == [FRAME, LOGO]
        mouse.click(IN_FRAME, keys)
        assert scene.selected_ids() == [LOGO]

    def test_a_double_click_asks_for_its_properties_once_the_button_is_up(
        self, scene: MenuScene, mouse: Mouse
    ) -> None:
        asked: list[str] = []
        scene.editRequested.connect(asked.append)
        mouse.click(IN_FRAME)
        QTest.mouseDClick(mouse.view.viewport(), LEFT, NO_KEYS, mouse.last)
        mouse.move(2, 1)  # less than the distance that begins a drag: still a double click
        assert asked == []
        mouse.release()
        assert asked == [FRAME] and scene.selected_ids() == [FRAME]
        at_rest(scene)

    def test_a_double_click_asks_for_its_properties_after_another_element_had_the_mouse(
        self, scene: MenuScene, mouse: Mouse
    ) -> None:
        # Qt turns a double click into a press when another item had the mouse last: the frame,
        # whose press no item gets, would get a press, and no request for its properties.
        asked: list[str] = []
        scene.editRequested.connect(asked.append)
        mouse.click(PLAY)
        mouse.double_click(IN_FRAME)
        assert scene.selected_ids() == [FRAME]
        assert asked == [FRAME]

    @pytest.mark.parametrize("how", ["Escape", "right click", "release lost, then a hover"])
    def test_a_press_given_up_is_no_click(
        self, editor_view: MenuView, scene: MenuScene, mouse: Mouse, how: str
    ) -> None:
        mouse.click(LOGO)
        mouse.press(IN_FRAME, CTRL)
        if how == "Escape":
            QTest.keyClick(editor_view, Qt.Key.Key_Escape)
        elif how == "right click":
            scene.cancel_gesture()  # what the menu of a right click does before it opens
        else:
            elsewhere = QWidget()
            elsewhere.show()
            lose_release(elsewhere)
            elsewhere.close()
            hover(editor_view, mouse.last + QPoint(3, 3))
        mouse.release(CTRL)  # a release still to come must not click on it any more
        assert scene.selected_ids() == ([] if how == "Escape" else [LOGO])
        at_rest(scene)

    def test_simulation_is_as_it_was(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        lock(doc, PLAY)  # a locked button is one of the remote all the same
        asked: list[str] = []
        activated: list[str] = []
        scene.editRequested.connect(asked.append)
        scene.buttonActivated.connect(activated.append)
        scene.set_simulation(True)
        mouse.double_click(IN_FRAME)
        mouse.drag(IN_FRAME, -300, -200)
        mouse.click(PLAY)
        assert scene.selected_ids() == [] and asked == []
        assert activated == [PLAY]

    def test_a_press_while_an_element_has_the_mouse_is_left_to_it(
        self, editor_view: MenuView, scene: MenuScene, mouse: Mouse
    ) -> None:
        viewport = editor_view.viewport()
        QTest.mousePress(viewport, Qt.MouseButton.RightButton, NO_KEYS, mouse.at(LOGO))
        assert scene.mouseGrabberItem() is scene.item_for(LOGO)
        mouse.click(IN_FRAME, CTRL)  # Qt gives it to the logo, as before: no click on the frame
        assert scene.selected_ids() == [LOGO]
        QTest.mouseRelease(viewport, Qt.MouseButton.RightButton, NO_KEYS, mouse.last)


@pytest.mark.usefixtures("grouped_project")
class TestLockedElementsAndGroups:
    def test_a_band_over_a_group_takes_its_locked_member_with_it(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        lock(doc, SCENES)
        band(mouse, (100, 380), (220, 460))  # reaches "btn-play" only
        assert scene.selected_ids() == list(BUTTONS)

    def test_a_drag_from_a_locked_member_of_a_group_with_free_members_draws_no_band(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        lock(doc, SCENES)
        before = [rect_of(doc, element_id) for element_id in BUTTONS]
        steps = doc.undo_stack.count()
        mouse.press(SCENES)  # the group is grabbed, by a member that cannot be moved
        mouse.move(-60, -40)
        assert mouse.view.rubberBandRect().isNull()
        mouse.release()
        assert scene.selected_ids() == list(BUTTONS)
        assert [rect_of(doc, element_id) for element_id in BUTTONS] == before
        assert doc.undo_stack.count() == steps

    def test_a_group_whose_elements_are_all_locked_is_drawn_on_and_clicked_as_one(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        for element_id in BUTTONS:
            lock(doc, element_id)
        mouse.click(SCENES)
        assert scene.selected_ids() == list(BUTTONS)
        mouse.double_click(SCENES)  # picks the member out, as on a group that is not locked
        assert scene.selected_ids() == [SCENES]
        band(mouse, SCENES, (1600, 100))  # from one of its members up to the logo
        assert scene.selected_ids() == ["bandeau", TITLE, LOGO]


# --------------------------------------------------------------------------- #
# The window: the menu of a right click, the templates
# --------------------------------------------------------------------------- #
@pytest.mark.usefixtures("framed")
def test_a_right_click_during_a_band_selects_the_locked_element_under_it(
    window: MainWindow,
) -> None:
    view = window.current_view()
    assert view is not None
    view.set_zoom(ZOOM)
    view.centerOn(QPointF(960, 540))
    QApplication.processEvents()
    mouse, scene = Mouse(view), view.menu_scene
    mouse.press(IN_FRAME)
    mouse.move(-100, -60)  # a band over the frame alone, which finds no locked element
    assert not view.rubberBandRect().isNull()
    assert right_click(view, mouse.last, held=LEFT)
    assert view.rubberBandRect().isNull()
    assert scene.selected_ids() == [FRAME]  # as a right click on it at rest
    assert window.act_delete.isEnabled()


@pytest.fixture
def show_menu(qapp: QApplication) -> Iterator[Callable[[Project, Menu], tuple[MenuScene, Mouse]]]:
    """Shows a menu of a project in a view of its own, as ``editor_view``."""
    made: list[tuple[MenuView, MenuScene]] = []

    def show(project: Project, menu: Menu) -> tuple[MenuScene, Mouse]:
        scene = MenuScene(ProjectDocument(project), menu.id)
        view = MenuView(scene)
        view.resize(1100, 700)
        view.show()
        qapp.processEvents()
        view.set_zoom(ZOOM)
        made.append((view, scene))
        return scene, Mouse(view)

    yield show
    for view, scene in made:
        view.close()
        scene.dispose()


@pytest.mark.parametrize("key", [template.key for template in templates()])
def test_a_band_over_a_menu_of_a_template_takes_its_unlocked_elements_alone(
    show_menu: Callable[[Project, Menu], tuple[MenuScene, Mouse]], key: str
) -> None:
    project = build_template(key)
    for menu in project.menus:
        scene, mouse = show_menu(project, menu)
        band(mouse, (4, 4), (1916, 1076))  # the whole menu
        unlocked = [e.id for e in menu.elements if e.visible and not e.locked]
        assert scene.selected_ids() == unlocked, menu.name


@pytest.mark.parametrize("key", ["movie-bonuses", "wedding"])
def test_the_buttons_of_a_framed_menu_are_picked_by_a_band_drawn_inside_its_frame(
    show_menu: Callable[[Project, Menu], tuple[MenuScene, Mouse]], key: str
) -> None:
    project = build_template(key)
    for menu in project.menus:
        scene, mouse = show_menu(project, menu)
        buttons = [e for e in menu.elements if isinstance(e, Button)]
        start = (min(b.rect.x for b in buttons) - 10, min(b.rect.y for b in buttons) - 10)
        end = (max(b.rect.right for b in buttons) + 10, max(b.rect.bottom for b in buttons) + 10)
        under = mouse.view.itemAt(mouse.at(start))
        assert under is not None and under.element.locked, menu.name  # the press is on a frame
        band(mouse, start, end)
        chosen = [e for e in menu.elements if e.id in scene.selected_ids()]
        assert {b.id for b in buttons} <= {e.id for e in chosen}, menu.name
        assert not any(e.locked for e in chosen), menu.name
