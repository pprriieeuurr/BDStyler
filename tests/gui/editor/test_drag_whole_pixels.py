"""A drag with snapping off, at a zoom where a pixel of the screen is not a whole number of
pixels of the menu (200 %, 80 %): the elements land on whole pixels, all moved by the offset of
the mouse rounded once, halves going up, at their own sizes (the real mouse).

Each edge of each element used to be rounded on its own (halves to even): at half a pixel, an
element of an odd width or height came out a pixel narrower or wider, the undo step was called
a resize, and the hidden member of its group stayed behind.
"""

from __future__ import annotations

import pytest
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtTest import QTest

from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.menu_editor.scene import MenuScene
from bdstyler.gui.menu_editor.view import MenuView
from bdstyler.models import Project, Rect, ShapeElement

from .conftest import BUTTONS, GROUP, Mouse
from .editor_support import rect_of

PLAY, SCENES, EXTRAS = BUTTONS
#: The zoom, a move of the mouse along both axes in pixels of the screen, the offset it makes in
#: pixels of the menu (a whole one and a half) and the whole offset the elements land at.
HALF_PIXELS = pytest.mark.parametrize(
    ("zoom", "move", "offset", "whole"),
    [
        pytest.param(2.0, 3, 1.5, 2, id="200%"),
        pytest.param(2.0, -3, -1.5, -1, id="200%-back"),
        pytest.param(0.8, 2, 2.5, 3, id="80%"),
        pytest.param(0.8, -2, -2.5, -2, id="80%-back"),
    ],
)


@pytest.fixture
def odd(named_project: Project) -> Rect:
    """PLAY made a pixel wider and higher than the other buttons: an odd width and height."""
    play = named_project.menus[0].get_element(PLAY)
    assert play is not None
    play.rect = Rect(160, 400, 481, 91)
    return play.rect


@pytest.fixture
def ghost(grouped_project: Project) -> str:
    """A hidden member of the group of the buttons, off to their right."""
    element = ShapeElement(id="ghost", rect=Rect(800, 400, 100, 100), visible=False)
    element.group_id = GROUP
    grouped_project.menus[0].elements.append(element)
    return element.id


@pytest.fixture
def scene(odd: Rect, editor_view: MenuView, zoom: float) -> MenuScene:
    """The menu at ``zoom``, snapping off, the buttons in sight."""
    editor_view.set_zoom(zoom)
    scene = editor_view.menu_scene
    scene.set_snap(False)
    item = scene.item_for(SCENES)
    assert item is not None
    editor_view.centerOn(item.scene_rect().center())
    return scene


def rects(doc: ProjectDocument, *element_ids: str) -> dict[str, Rect]:
    return {element_id: rect_of(doc, element_id) for element_id in element_ids}


@HALF_PIXELS
def test_a_group_moves_at_its_sizes_and_its_hidden_member_follows(
    grouped_project: Project,
    ghost: str,
    doc: ProjectDocument,
    scene: MenuScene,
    mouse: Mouse,
    move: int,
    offset: float,
    whole: int,
) -> None:
    before, steps = rects(doc, *BUTTONS, ghost), doc.undo_stack.count()
    play = scene.item_for(PLAY)
    assert play is not None
    mouse.press(SCENES)  # the press selects the whole group
    mouse.move(move, move)
    # the live preview follows the mouse to the half pixel
    assert play.pos() == QPointF(before[PLAY].x + offset, before[PLAY].y + offset)
    mouse.release()
    assert rects(doc, *BUTTONS, ghost) == {
        element_id: rect.moved(whole, whole) for element_id, rect in before.items()
    }
    assert doc.undo_stack.count() == steps + 1
    assert doc.undo_stack.undoText() == "Déplacer"
    assert play.pos() == QPointF(before[PLAY].x + whole, before[PLAY].y + whole)
    doc.undo_stack.undo()
    assert rects(doc, *BUTTONS, ghost) == before


@HALF_PIXELS
def test_an_element_alone_moves_at_its_size(
    doc: ProjectDocument,
    scene: MenuScene,
    mouse: Mouse,
    odd: Rect,
    move: int,
    offset: float,
    whole: int,
) -> None:
    others, steps = rects(doc, SCENES, EXTRAS), doc.undo_stack.count()
    play = scene.item_for(PLAY)
    assert play is not None
    mouse.press(PLAY)
    mouse.move(move, move)
    assert play.pos() == QPointF(odd.x + offset, odd.y + offset)
    mouse.release()
    assert rect_of(doc, PLAY) == odd.moved(whole, whole)
    assert rects(doc, SCENES, EXTRAS) == others
    assert doc.undo_stack.count() == steps + 1
    assert doc.undo_stack.undoText() == "Déplacer"


@pytest.mark.parametrize("snap", [False, True], ids=["snapping-off", "snapping-on"])
@pytest.mark.parametrize("zoom", [2.0, 0.8])
def test_an_element_left_half_a_pixel_off_moves_at_its_size(
    doc: ProjectDocument, scene: MenuScene, mouse: Mouse, odd: Rect, snap: bool
) -> None:
    # A drag whose release was lost (the context menu opened by a right click in the middle of
    # it takes the release) leaves the element drawn where it was going, half a pixel off its
    # model: the next drag starts from there, and still lands on whole pixels at its size.
    play = scene.item_for(PLAY)
    assert play is not None
    play.setPos(odd.x + 0.5, odd.y)  # snapping off (the fixture): it stays there
    scene.set_snap(snap)
    steps = doc.undo_stack.count()
    mouse.press(PLAY)
    mouse.move(4, 0)  # snapped, it goes back onto a line: at its place, on whole pixels
    mouse.release()
    moved = rect_of(doc, PLAY)
    assert (moved.width, moved.height) == (odd.width, odd.height)
    assert moved.y == odd.y and (moved.x > odd.x or snap)
    assert play.pos() == QPointF(moved.x, moved.y)  # the screen shows the model
    if moved == odd:
        assert doc.undo_stack.count() == steps
    else:
        assert doc.undo_stack.count() == steps + 1
        assert doc.undo_stack.undoText() == "Déplacer"
    mouse.press(PLAY)
    mouse.move(41, 0)  # further, to another place
    mouse.release()
    further = rect_of(doc, PLAY)
    assert (further.width, further.height) == (odd.width, odd.height) and further.x > moved.x
    assert play.pos() == QPointF(further.x, further.y)


@pytest.mark.parametrize("zoom", [2.0])
def test_a_click_puts_an_element_left_half_a_pixel_off_back_onto_its_place(
    doc: ProjectDocument, scene: MenuScene, mouse: Mouse, odd: Rect
) -> None:
    play = scene.item_for(PLAY)
    assert play is not None
    play.setPos(odd.x + 0.5, odd.y)
    steps = doc.undo_stack.count()
    mouse.click(PLAY)
    assert rect_of(doc, PLAY) == odd
    assert play.pos() == QPointF(odd.x, odd.y)
    assert doc.undo_stack.count() == steps  # nothing to undo


@pytest.mark.parametrize("move", [0, 1])
@pytest.mark.parametrize("zoom", [4.0])
def test_an_arrow_key_while_the_button_is_held_leaves_the_element_drawn_where_it_is(
    doc: ProjectDocument,
    editor_view: MenuView,
    scene: MenuScene,
    mouse: Mouse,
    odd: Rect,
    move: int,
) -> None:
    # at 400 % a move of one pixel of the screen is a quarter of a pixel of the menu: no move
    play = scene.item_for(PLAY)
    assert play is not None
    mouse.press(PLAY)
    QTest.keyClick(editor_view, Qt.Key.Key_Right)  # the arrow moves the model, and the item
    assert rect_of(doc, PLAY) == odd.moved(1, 0)
    if move:
        mouse.move(move, 0)
    mouse.release()
    assert rect_of(doc, PLAY) == odd.moved(1, 0)
    assert play.pos() == QPointF(odd.x + 1, odd.y)  # not back where the press found it


@pytest.mark.parametrize("snap", [False, True], ids=["snapping-off", "snapping-on"])
@pytest.mark.parametrize("zoom", [2.0, 0.8])
def test_an_element_left_at_another_size_by_a_resize_is_moved_at_its_own(
    doc: ProjectDocument, scene: MenuScene, mouse: Mouse, odd: Rect, snap: bool
) -> None:
    # A resize whose release was lost (the context menu takes it) leaves the element drawn at
    # the size of the preview, which the model never had: a drag moves it at its own size.
    play = scene.item_for(PLAY)
    assert play is not None
    play.apply_scene_rect(QRectF(odd.x - 0.5, odd.y, odd.width + 0.5, odd.height - 0.25))
    scene.set_snap(snap)
    steps = doc.undo_stack.count()
    mouse.press(PLAY)
    mouse.move(41, 0)
    mouse.release()
    moved = rect_of(doc, PLAY)
    assert (moved.width, moved.height) == (odd.width, odd.height) and moved.x > odd.x
    assert play.pos() == QPointF(moved.x, moved.y)
    assert (play.size().width(), play.size().height()) == (odd.width, odd.height)
    assert doc.undo_stack.count() == steps + 1
    assert doc.undo_stack.undoText() == "Déplacer"
