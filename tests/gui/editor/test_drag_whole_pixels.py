"""A drag with snapping off, at a zoom where a pixel of the screen is not a whole number of
pixels of the menu (200 %, 80 %): the elements land on whole pixels, all moved by the offset of
the mouse rounded once, halves going up, at their own sizes (the real mouse).

Each edge of each element used to be rounded on its own (halves to even): at half a pixel, an
element of an odd width or height came out a pixel narrower or wider, the undo step was called
a resize, and the hidden member of its group stayed behind.
"""

from __future__ import annotations

import pytest
from PySide6.QtCore import QPointF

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
