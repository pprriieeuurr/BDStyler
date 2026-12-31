"""A label apart from the video picture of a button, in the editor of the Android application
(issue #47): what the phone is told of it, the choice of its place, the moves and the typed sizes
that keep it inside the menu, and its pictures.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from bdstyler.core.label_placement import placed_label
from bdstyler.core.project_io import project_from_dict, project_to_dict
from bdstyler.models import Button, ButtonState, Project, Rect, Title

ANDROID_PYTHON = Path(__file__).resolve().parents[1] / "android" / "app" / "src" / "main" / "python"
#: Too low for a plate under or above it, or too narrow for one beside it: a label apart makes
#: the button cover more.
SMALL = {"low": Rect(760, 495, 400, 90), "narrow": Rect(800, 450, 320, 180)}
#: A video button of 640 × 360, and its label from its corner on each side of it.
PICTURE = Rect(640, 360, 640, 360)
SIDES = {
    "below": Rect(0, 368, 640, 60),
    "above": Rect(0, -68, 640, 60),
    "right": Rect(648, 0, 200, 360),
    "left": Rect(-208, 0, 200, 360),
}


@pytest.fixture
def editor(monkeypatch: pytest.MonkeyPatch) -> Iterator[ModuleType]:
    monkeypatch.syspath_prepend(str(ANDROID_PYTHON))
    from bdstyler_android import editor

    yield editor


@pytest.fixture
def preview(editor: ModuleType) -> ModuleType:
    from bdstyler_android import preview

    return preview


def button_of(**fields: Any) -> Button:
    values: dict[str, Any] = {"id": "b", "label": "Le départ", "rect": PICTURE}
    values |= {"thumbnail_title_id": "film", **fields}
    return Button(**values)


def session_of(editor: ModuleType, *buttons: Button) -> Any:
    project = Project.new("Texte")
    project.add_title(Title(id="film", name="Film", source_path=Path("film.mkv")))
    project.menus[0].elements = list(buttons)
    return editor.Editor(project)


def change(session: Any, operation: str, merge: str = "", **arguments: Any) -> None:
    menu_id = session.project.menus[0].id
    session.apply(operation, {"menu_id": menu_id, "element_id": "b", **arguments}, merge)


def state_of(session: Any) -> dict[str, Any]:
    [element] = [e for e in session.state()["menus"][0]["elements"] if e["id"] == "b"]
    return element


def stored(session: Any) -> Button:
    button = session.project.menus[0].get_button("b")
    assert button is not None
    return button


def boxes(session: Any) -> tuple[Rect, Rect | None]:
    return stored(session).rect, stored(session).label_rect


def set_rect(session: Any, rect: Rect, merge: str = "") -> None:
    change(session, "set_rect", merge, x=rect.x, y=rect.y, width=rect.width, height=rect.height)


def test_what_the_phone_is_told(editor: ModuleType) -> None:
    session = session_of(editor, button_of())
    assert state_of(session)["label_box"] is None and state_of(session)["label_place"] == "inside"
    for side, label in SIDES.items():
        stored(session).label_rect = label
        found = state_of(session)
        whole = label.moved(PICTURE.x, PICTURE.y)
        assert found["label_box"] == [whole.x, whole.y, whole.width, whole.height]
        assert found["label_place"] == side
        assert (found["x"], found["width"]) == (PICTURE.x, PICTURE.width)  # the picture
    stored(session).label_rect = Rect(10, 10, 100, 40)  # over the picture, placed by hand
    assert state_of(session)["label_place"] == ""
    stored(session).thumbnail_title_id = None
    assert state_of(session)["label_box"] is None


@pytest.mark.parametrize("placement", ["below", "above", "right", "left"])
def test_placing_the_label_as_the_desktop_does(editor: ModuleType, placement: str) -> None:
    session = session_of(editor, button_of())
    rect, label = placed_label(button_of(), placement, Rect(0, 0, 1920, 1080))
    change(session, "place_label", placement=placement)
    assert (stored(session).rect, stored(session).label_rect) == (rect, label)
    assert state_of(session)["label_place"] == placement
    change(session, "place_label", placement="inside")
    assert (stored(session).rect, stored(session).label_rect) == (PICTURE, None)
    session.undo()
    assert stored(session).label_rect == label


@pytest.mark.parametrize("box", SMALL.values(), ids=SMALL)
@pytest.mark.parametrize("side", SIDES)
def test_inside_gives_the_box_back(editor: ModuleType, box: Rect, side: str) -> None:
    session = session_of(editor, button_of(rect=box))
    change(session, "place_label", placement=side)
    change(session, "place_label", placement="inside")
    assert boxes(session) == (box, None)
    session.undo()
    session.undo()
    assert boxes(session) == (box, None)


def test_a_run_of_places_starts_from_the_same_box(editor: ModuleType) -> None:
    box = SMALL["narrow"]
    session = session_of(editor, button_of(rect=box))
    change(session, "place_label", placement="right")
    right = boxes(session)
    change(session, "place_label", placement="right")  # the same again changes nothing
    assert boxes(session) == right
    change(session, "place_label", placement="below")
    session.undo()
    assert boxes(session) == right
    moved = Rect(100, box.y, box.width, box.height)
    set_rect(session, moved)
    change(session, "place_label", placement="inside")
    assert boxes(session) == (moved, None)


def test_a_project_opened_again_starts_from_what_the_button_covers(editor: ModuleType) -> None:
    session = session_of(editor, button_of(rect=SMALL["low"]))
    change(session, "place_label", placement="below")
    opened = editor.Editor(project_from_dict(project_to_dict(session.project)))
    change(opened, "place_label", placement="inside")
    assert boxes(opened) == (Rect(760, 495, 400, 154), None)


def test_what_is_not_placed(editor: ModuleType) -> None:
    for button in (button_of(thumbnail_title_id=None), button_of(locked=True)):
        session = session_of(editor, button)
        change(session, "place_label", placement="right")
        assert stored(session).label_rect is None and not session.dirty
    with pytest.raises(editor.EditError):
        change(session_of(editor, button_of()), "place_label", placement="behind")


@pytest.mark.parametrize(
    ("side", "far"),
    [("below", (0, 3000)), ("above", (0, -3000)), ("right", (3000, 0)), ("left", (-3000, 0))],
)
def test_a_move_keeps_the_label_inside_the_menu(
    editor: ModuleType, side: str, far: tuple[int, int]
) -> None:
    session = session_of(editor, button_of(label_rect=SIDES[side]))
    set_rect(session, PICTURE.moved(*far))
    button = stored(session)
    footprint = button.footprint()
    assert button.label_rect == SIDES[side] and button.rect.width == PICTURE.width
    assert Rect(0, 0, 1920, 1080).contains(footprint)
    assert {
        "below": footprint.bottom == 1080,
        "above": footprint.y == 0,
        "right": footprint.right == 1920,
        "left": footprint.x == 0,
    }[side]


@pytest.mark.parametrize("side", SIDES)
def test_a_typed_size_takes_the_label_with_it(editor: ModuleType, side: str) -> None:
    session = session_of(editor, button_of(label_rect=SIDES[side]))
    for width in (8, 80, 800):  # typed digit by digit: judged from the start of the run
        set_rect(session, Rect(PICTURE.x, PICTURE.y, width, PICTURE.height), merge="width")
    button = stored(session)
    followed = {
        "below": Rect(0, 368, 800, 60),
        "above": Rect(0, -68, 800, 60),
        "right": Rect(808, 0, 200, 360),
        "left": SIDES["left"],
    }[side]
    assert button.label_rect == followed and button.rect.width == 800
    assert Rect(0, 0, 1920, 1080).contains(button.footprint())
    session.undo()
    assert (stored(session).rect, stored(session).label_rect) == (PICTURE, SIDES[side])


@pytest.mark.parametrize(
    ("side", "mode"), [("left", "left"), ("right", "right"), ("above", "top"), ("below", "bottom")]
)
def test_aligning_keeps_the_label_inside_the_menu(editor: ModuleType, side: str, mode: str) -> None:
    session = session_of(editor, button_of(label_rect=SIDES[side]))
    menu_id = session.project.menus[0].id
    session.apply("align_elements", {"menu_id": menu_id, "element_ids": ["b"], "mode": mode})
    footprint = stored(session).footprint()
    assert Rect(0, 0, 1920, 1080).contains(footprint)
    assert {
        "left": footprint.x == 0,
        "right": footprint.right == 1920,
        "top": footprint.y == 0,
        "bottom": footprint.bottom == 1080,
    }[mode]


@pytest.mark.parametrize("side", SIDES)
def test_the_picture_of_the_button_holds_its_label(preview: ModuleType, side: str) -> None:
    button = button_of(label_rect=SIDES[side])
    whole = button.footprint()
    drawn = preview._drawn(button, ButtonState.NORMAL)
    assert (drawn.width, drawn.height) == (whole.width, whole.height)
    assert (drawn.left, drawn.top) == (whole.x - PICTURE.x, whole.y - PICTURE.y)
    key = preview.picture_key(button, ButtonState.NORMAL)
    button.label_rect = button.label_rect.moved(1, 0) if button.label_rect else None
    assert preview.picture_key(button, ButtonState.NORMAL) != key
