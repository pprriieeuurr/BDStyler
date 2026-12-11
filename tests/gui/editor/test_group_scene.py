"""A group on the canvas: selected as one, moved as one, one member picked out by a double click."""

from __future__ import annotations

import sys
from collections.abc import Iterator

import pytest
import shiboken6
from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import QApplication

from bdstyler.gui import operations as ops
from bdstyler.gui.commands import SetFieldCommand
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.menu_editor.geometry import HandleAnchor
from bdstyler.gui.menu_editor.scene import MenuScene
from bdstyler.gui.menu_editor.view import MenuView
from bdstyler.models import Project, Rect, ShapeElement

from .conftest import BUTTONS, GROUP, NO_KEYS, Mouse
from .editor_support import lock, rect_of

CTRL = Qt.KeyboardModifier.ControlModifier
PLAY, SCENES, EXTRAS = BUTTONS
TITLE, LOGO = "titre", "logo"


@pytest.fixture
def scene(editor_view: MenuView) -> MenuScene:
    return editor_view.menu_scene


@pytest.fixture
def heard(scene: MenuScene) -> Iterator[list[list[str]]]:
    """The selection at each ``selectionChanged`` of the scene."""
    seen: list[list[str]] = []

    def hear() -> None:
        seen.append(scene.selected_ids())

    scene.selectionChanged.connect(hear)
    yield seen
    scene.selectionChanged.disconnect(hear)


def hide(doc: ProjectDocument, element_id: str) -> None:
    doc.undo_stack.push(
        SetFieldCommand.for_element(doc, doc.project.menus[0].id, element_id, "visible", False, "")
    )


def rects_of(doc: ProjectDocument, *element_ids: str) -> list[Rect]:
    return [rect_of(doc, element_id) for element_id in element_ids]


def key(scene: MenuScene, code: Qt.Key, modifiers: Qt.KeyboardModifier = NO_KEYS) -> None:
    scene.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, code, modifiers))


@pytest.mark.usefixtures("grouped_project")
class TestSelection:
    def test_a_click_on_a_member_selects_the_whole_group(
        self, scene: MenuScene, mouse: Mouse
    ) -> None:
        mouse.click(SCENES)
        assert scene.selected_ids() == list(BUTTONS)

    def test_a_click_on_another_element_replaces_the_group(
        self, scene: MenuScene, mouse: Mouse
    ) -> None:
        mouse.click(SCENES)
        mouse.click(LOGO)
        assert scene.selected_ids() == [LOGO]

    def test_a_click_on_an_ungrouped_element_selects_it_alone(
        self, scene: MenuScene, mouse: Mouse
    ) -> None:
        mouse.click(TITLE)
        assert scene.selected_ids() == [TITLE]

    def test_select_ids_takes_the_group_of_each_element(self, scene: MenuScene) -> None:
        scene.select_ids([PLAY])
        assert scene.selected_ids() == list(BUTTONS)
        scene.select_ids([LOGO, EXTRAS])
        assert scene.selected_ids() == [LOGO, *BUTTONS]

    def test_select_ids_can_take_exactly_what_it_is_given(self, scene: MenuScene) -> None:
        scene.select_ids([SCENES], whole_groups=False)
        assert scene.selected_ids() == [SCENES]

    def test_a_marquee_that_touches_one_member_selects_the_group(
        self, scene: MenuScene, mouse: Mouse
    ) -> None:
        mouse.press((100, 380))  # beside the buttons, on the background
        mouse.move(60, 40)  # 120 × 80 menu pixels: reaches "btn-play" only
        mouse.release()
        assert scene.selected_ids() == list(BUTTONS)

    def test_select_all_selects_every_visible_element(self, scene: MenuScene) -> None:
        scene.select_all()
        menu = scene.menu()
        assert menu is not None
        assert scene.selected_ids() == [element.id for element in menu.elements]

    def test_a_hidden_member_is_left_out_without_a_word(
        self, scene: MenuScene, doc: ProjectDocument
    ) -> None:
        hide(doc, EXTRAS)
        scene.select_ids([PLAY])
        assert scene.selected_ids() == [PLAY, SCENES]
        scene.select_ids([EXTRAS])  # itself hidden, but its group mates are there
        assert scene.selected_ids() == [PLAY, SCENES]

    def test_a_hidden_element_alone_selects_nothing(
        self, scene: MenuScene, doc: ProjectDocument
    ) -> None:
        hide(doc, "bandeau")
        scene.select_ids([LOGO])
        scene.select_ids(["bandeau"])
        assert scene.selected_ids() == []

    def test_hiding_a_selected_member_leaves_the_others_selected(
        self, scene: MenuScene, doc: ProjectDocument
    ) -> None:
        scene.select_ids([PLAY])
        hide(doc, EXTRAS)
        assert scene.selected_ids() == [PLAY, SCENES]

    def test_deleting_a_member_leaves_the_others_selected(
        self, scene: MenuScene, doc: ProjectDocument
    ) -> None:
        scene.select_ids([PLAY])
        ops.delete_elements(doc, scene.menu_id, [EXTRAS])
        assert scene.selected_ids() == [PLAY, SCENES]

    def test_a_group_of_one_is_no_group(
        self, scene: MenuScene, doc: ProjectDocument, mouse: Mouse
    ) -> None:
        ops.delete_elements(doc, scene.menu_id, [PLAY, SCENES])
        mouse.click(EXTRAS)  # still carries the group id, alone
        assert scene.selected_ids() == [EXTRAS]

    def test_nothing_expands_in_simulation(self, scene: MenuScene) -> None:
        scene.set_simulation(True)
        scene.select_ids([PLAY])
        assert scene.selected_ids() == []


@pytest.mark.usefixtures("grouped_project")
class TestSignals:
    """Whatever listens to ``selectionChanged`` never hears of half a group.

    A click is two emissions at most: the press, and Qt's narrowing of the selection at the
    release, which the scene undoes before anyone listening looks at it.
    """

    def test_a_click_on_a_member_tells_of_the_whole_group_only(
        self, mouse: Mouse, heard: list[list[str]]
    ) -> None:
        mouse.click(SCENES)
        assert 1 <= len(heard) <= 2
        assert all(seen == list(BUTTONS) for seen in heard)

    def test_a_click_from_another_selection_tells_of_the_whole_group_only(
        self, scene: MenuScene, mouse: Mouse, heard: list[list[str]]
    ) -> None:
        scene.select_ids([LOGO])
        heard.clear()
        mouse.click(PLAY)
        assert 1 <= len(heard) <= 2
        assert all(seen == list(BUTTONS) for seen in heard)

    def test_select_ids_tells_once_and_only_when_the_selection_changes(
        self, scene: MenuScene, heard: list[list[str]]
    ) -> None:
        scene.select_ids([PLAY])
        scene.select_ids([SCENES])  # the same group
        scene.select_all()
        scene.select_all()
        assert heard == [list(BUTTONS), scene.selected_ids()]

    def test_a_click_on_a_selected_member_changes_nothing_for_the_listeners(
        self, scene: MenuScene, mouse: Mouse, heard: list[list[str]]
    ) -> None:
        scene.select_ids([PLAY])
        heard.clear()
        mouse.click(SCENES)
        assert scene.selected_ids() == list(BUTTONS)
        assert all(seen == list(BUTTONS) for seen in heard)

    def test_a_marquee_never_shows_half_a_group(
        self, scene: MenuScene, mouse: Mouse, heard: list[list[str]]
    ) -> None:
        mouse.press((100, 380))
        mouse.move(60, 40)  # "btn-play"
        mouse.move(0, 60)  # then "btn-scenes" too
        mouse.release()
        assert heard
        assert all(seen == list(BUTTONS) for seen in heard)


@pytest.mark.usefixtures("grouped_project")
class TestCtrlClick:
    def test_ctrl_click_on_a_selected_member_takes_the_whole_group_out(
        self, scene: MenuScene, mouse: Mouse, heard: list[list[str]]
    ) -> None:
        mouse.click(PLAY)
        heard.clear()
        mouse.click(SCENES, CTRL)
        assert scene.selected_ids() == []
        assert heard == [[]]

    def test_ctrl_click_on_an_unselected_member_adds_the_group(
        self, scene: MenuScene, mouse: Mouse
    ) -> None:
        mouse.click(LOGO)
        mouse.click(SCENES, CTRL)
        assert scene.selected_ids() == [LOGO, *BUTTONS]

    def test_ctrl_click_on_another_element_keeps_the_group(
        self, scene: MenuScene, mouse: Mouse
    ) -> None:
        mouse.click(PLAY)
        mouse.click(LOGO, CTRL)
        assert scene.selected_ids() == [LOGO, *BUTTONS]
        mouse.click(LOGO, CTRL)  # and takes it out again
        assert scene.selected_ids() == list(BUTTONS)

    def test_ctrl_click_on_a_selected_member_leaves_the_rest_of_the_selection(
        self, scene: MenuScene, mouse: Mouse
    ) -> None:
        mouse.click(LOGO)
        mouse.click(PLAY, CTRL)
        assert scene.selected_ids() == [LOGO, *BUTTONS]
        mouse.click(PLAY, CTRL)
        assert scene.selected_ids() == [LOGO]

    def test_the_key_is_forgotten_once_the_mouse_is_released(
        self, scene: MenuScene, mouse: Mouse
    ) -> None:
        mouse.click(PLAY, CTRL)
        assert scene.selected_ids() == list(BUTTONS)
        scene.clearSelection()
        mouse.click(PLAY)
        mouse.click(SCENES)  # a plain click on a selected member keeps the group
        assert scene.selected_ids() == list(BUTTONS)


@pytest.mark.usefixtures("grouped_project")
class TestDoubleClick:
    def test_it_picks_one_member_out_of_the_group_and_asks_for_its_properties(
        self, scene: MenuScene, mouse: Mouse
    ) -> None:
        asked: list[str] = []
        scene.editRequested.connect(asked.append)
        mouse.click(SCENES)
        mouse.double_click(SCENES)
        assert scene.selected_ids() == [SCENES]
        assert asked == [SCENES]

    def test_it_works_from_a_group_that_was_not_selected(
        self, scene: MenuScene, mouse: Mouse
    ) -> None:
        mouse.double_click(EXTRAS)
        assert scene.selected_ids() == [EXTRAS]

    def test_the_member_picked_out_stays_picked_out_until_the_selection_changes(
        self, scene: MenuScene, mouse: Mouse
    ) -> None:
        mouse.double_click(SCENES)
        mouse.click(LOGO, CTRL)  # another element joins: the narrowed selection stays
        assert scene.selected_ids() == [LOGO, SCENES]
        mouse.click(PLAY, CTRL)  # a member joins: its group comes whole
        assert scene.selected_ids() == [LOGO, *BUTTONS]

    def test_it_asks_once_for_an_ungrouped_element(self, scene: MenuScene, mouse: Mouse) -> None:
        asked: list[str] = []
        scene.editRequested.connect(asked.append)
        mouse.double_click(TITLE)
        assert scene.selected_ids() == [TITLE] and asked == [TITLE]

    def test_nothing_is_asked_in_simulation(self, scene: MenuScene, mouse: Mouse) -> None:
        asked: list[str] = []
        scene.editRequested.connect(asked.append)
        scene.set_simulation(True)
        mouse.double_click(SCENES)
        assert asked == []


@pytest.fixture
def ghost(grouped_project: Project) -> str:
    """A hidden member of the group, off to the right of the buttons."""
    element = ShapeElement(id="ghost", rect=Rect(800, 400, 100, 100), visible=False)
    element.group_id = GROUP
    grouped_project.menus[0].elements.append(element)
    return element.id


@pytest.fixture
def pair(ghost: str, grouped_project: Project) -> str:
    """The group is the hidden ``ghost`` and ``EXTRAS``, the only member that can be selected."""
    for element in grouped_project.menus[0].elements:
        if element.id in (PLAY, SCENES):
            element.group_id = None
    return ghost


@pytest.mark.usefixtures("grouped_project")
class TestMoving:
    def test_a_drag_moves_every_member_by_the_same_delta_in_one_undo_step(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        before = rects_of(doc, *BUTTONS)
        steps = doc.undo_stack.count()
        mouse.drag(SCENES, 20, 10)  # 40 × 20 menu pixels, on the grid
        assert rects_of(doc, *BUTTONS) == [rect.moved(40, 20) for rect in before]
        assert doc.undo_stack.count() == steps + 1
        assert scene.selected_ids() == list(BUTTONS)
        doc.undo_stack.undo()
        assert rects_of(doc, *BUTTONS) == before
        doc.undo_stack.redo()
        assert rects_of(doc, *BUTTONS) == [rect.moved(40, 20) for rect in before]

    @pytest.mark.parametrize(
        "moves", [((20, 10),), ((10, 5), (10, 5)), ((6, 3), (6, 3), (8, 4))], ids=["1", "2", "3"]
    )
    @pytest.mark.parametrize("selected_first", [(), (LOGO,)])
    def test_a_ctrl_drag_of_a_member_that_is_not_selected_moves_its_whole_group(
        self,
        doc: ProjectDocument,
        scene: MenuScene,
        mouse: Mouse,
        moves: tuple[tuple[int, int], ...],
        selected_first: tuple[str, ...],
    ) -> None:
        """Qt selects the member at the first move only, and its group joins the selection
        then: Qt had no place to start the other members from, and threw them to the top left
        corner at the second move, on the screen alone (the next drag then wrote those places).
        With one move, the member left its group behind."""
        scene.select_ids(selected_first)
        before, logo, steps = rects_of(doc, *BUTTONS), rect_of(doc, LOGO), doc.undo_stack.count()
        mouse.press(SCENES, CTRL)
        for dx, dy in moves:  # 20 × 10 screen pixels in all: 40 × 20 of the menu, on the grid
            mouse.move(dx, dy)
        mouse.release(CTRL)
        moved = [rect.moved(40, 20) for rect in before]
        assert rects_of(doc, *BUTTONS) == moved
        assert rect_of(doc, LOGO) == (logo.moved(40, 20) if selected_first else logo)
        assert doc.undo_stack.count() == steps + 1
        assert scene.selected_ids() == [*selected_first, *BUTTONS]
        for element_id in (*BUTTONS, LOGO):  # the screen shows what the project holds
            item = scene.item_for(element_id)
            assert item is not None
            place = rect_of(doc, element_id)
            assert (item.pos().x(), item.pos().y()) == (place.x, place.y)
        doc.undo_stack.undo()
        assert rects_of(doc, *BUTTONS) == before and rect_of(doc, LOGO) == logo

    def test_a_ctrl_click_on_a_member_that_is_not_selected_moves_nothing(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        before, steps = rects_of(doc, *BUTTONS), doc.undo_stack.count()
        mouse.click(SCENES, CTRL)
        assert rects_of(doc, *BUTTONS) == before and doc.undo_stack.count() == steps
        assert scene.selected_ids() == list(BUTTONS)

    def test_a_member_alone_leaves_its_group_where_it_is(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        mouse.double_click(SCENES)
        before = rects_of(doc, *BUTTONS)
        mouse.drag(SCENES, 20, 10)
        after = rects_of(doc, *BUTTONS)
        assert after[1] == before[1].moved(40, 20)
        assert (after[0], after[2]) == (before[0], before[2])

    def test_a_locked_member_stays_while_the_others_move(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        lock(doc, SCENES)
        before = rects_of(doc, *BUTTONS)
        mouse.drag(PLAY, 20, 10)
        after = rects_of(doc, *BUTTONS)
        assert after[1] == before[1]
        assert (after[0], after[2]) == (before[0].moved(40, 20), before[2].moved(40, 20))

    def test_grabbing_the_locked_member_moves_nothing(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        lock(doc, SCENES)
        before, steps = rects_of(doc, *BUTTONS), doc.undo_stack.count()
        mouse.drag(SCENES, 20, 10)  # Qt moves what the grabbing item can move: nothing
        assert rects_of(doc, *BUTTONS) == before
        assert doc.undo_stack.count() == steps
        assert scene.selected_ids() == list(BUTTONS)

    def test_a_hidden_member_follows_in_the_same_undo_step(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse, ghost: str
    ) -> None:
        before, home, steps = rects_of(doc, *BUTTONS), rect_of(doc, ghost), doc.undo_stack.count()
        mouse.drag(SCENES, 20, 10)
        assert rect_of(doc, ghost) == home.moved(40, 20)
        assert rects_of(doc, *BUTTONS) == [rect.moved(40, 20) for rect in before]
        assert doc.undo_stack.count() == steps + 1
        doc.undo_stack.undo()
        assert rect_of(doc, ghost) == home and rects_of(doc, *BUTTONS) == before

    def test_a_hidden_member_stays_when_only_one_member_is_dragged(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse, ghost: str
    ) -> None:
        home = rect_of(doc, ghost)
        mouse.double_click(SCENES)
        mouse.drag(SCENES, 20, 10)
        assert rect_of(doc, ghost) == home

    def test_a_hidden_member_stays_when_a_member_is_resized(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse, ghost: str
    ) -> None:
        home, before = rect_of(doc, ghost), rect_of(doc, EXTRAS)
        mouse.double_click(EXTRAS)  # picked out, so that its handles show
        item = scene.item_for(EXTRAS)
        assert item is not None
        handle = next(h for h in item.handles() if h.anchor is HandleAnchor.E)
        centre = handle.mapToScene(handle.rect().center())
        mouse.drag((centre.x(), centre.y()), 30, 0)  # 60 menu pixels wider
        assert rect_of(doc, EXTRAS).width == before.width + 60
        assert rect_of(doc, EXTRAS).x == before.x
        assert rect_of(doc, ghost) == home

    @pytest.mark.parametrize("anchor", [HandleAnchor.W, HandleAnchor.NW])
    def test_a_hidden_member_stays_when_a_resize_moves_the_origin(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse, pair: str, anchor: HandleAnchor
    ) -> None:
        """The only visible member of a group is resized from its west or north edge: its
        origin shifts with its size, and the hidden member of the group does not follow (it
        would if that shift were taken for a move)."""
        home, before = rect_of(doc, pair), rect_of(doc, EXTRAS)
        mouse.click(EXTRAS)  # the whole group that can be selected: this one, with its handles
        item = scene.item_for(EXTRAS)
        assert item is not None and scene.selected_ids() == [EXTRAS]
        handle = next(h for h in item.handles() if h.anchor is anchor)
        centre = handle.mapToScene(handle.rect().center())
        mouse.drag((centre.x(), centre.y()), -30, 0)  # 60 menu pixels to the left
        after = rect_of(doc, EXTRAS)
        assert after.x < before.x and after.width > before.width  # the origin and the size changed
        assert rect_of(doc, pair) == home

    def test_the_hidden_member_of_a_pair_follows_a_move_of_the_other(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse, pair: str
    ) -> None:
        home = rect_of(doc, pair)
        mouse.drag(EXTRAS, 20, 10)
        assert rect_of(doc, pair) == home.moved(40, 20)

    def test_the_arrow_keys_move_the_whole_group_and_its_hidden_member(
        self, doc: ProjectDocument, scene: MenuScene, ghost: str
    ) -> None:
        scene.select_ids([PLAY])
        before, home = rects_of(doc, *BUTTONS), rect_of(doc, ghost)
        steps = doc.undo_stack.count()
        key(scene, Qt.Key.Key_Right, Qt.KeyboardModifier.ShiftModifier)
        assert rects_of(doc, *BUTTONS) == [rect.moved(10, 0) for rect in before]
        assert rect_of(doc, ghost) == home.moved(10, 0)
        assert doc.undo_stack.count() == steps + 1
        doc.undo_stack.undo()
        assert rect_of(doc, ghost) == home and rects_of(doc, *BUTTONS) == before

    def test_the_arrow_keys_on_a_member_picked_out_leave_the_others(
        self, doc: ProjectDocument, scene: MenuScene, ghost: str
    ) -> None:
        scene.select_ids([PLAY], whole_groups=False)
        before, home = rects_of(doc, *BUTTONS), rect_of(doc, ghost)
        key(scene, Qt.Key.Key_Down)
        after = rects_of(doc, *BUTTONS)
        assert after[0] == before[0].moved(0, 1) and after[1:] == before[1:]
        assert rect_of(doc, ghost) == home


@pytest.mark.usefixtures("grouped_project")
class TestDestruction:
    def test_a_scene_destroyed_with_a_selection_raises_nothing(
        self, qapp: QApplication, doc: ProjectDocument, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Qt tells ``selectionChanged`` while it deletes the selected items of a dying scene:
        the slot (which now settles groups) must not trip over the scene that is going."""
        errors: list[BaseException] = []
        monkeypatch.setattr(sys, "excepthook", lambda kind, error, trace: errors.append(error))
        scene = MenuScene(doc, doc.project.menus[0].id)
        scene.select_ids([PLAY])
        assert scene.selected_ids() == list(BUTTONS)
        shiboken6.delete(scene)
        qapp.processEvents()
        assert errors == []
