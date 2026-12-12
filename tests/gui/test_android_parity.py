"""The editor of the Android application (``bdstyler_android.editor``) changes a menu as the
desktop editor (``bdstyler.gui.operations``) does: the same new elements, the same result of the
same commands, apart from the identifiers drawn at random. A number typed for the size of an
element is compared with the field of the properties panel of the desktop
(``bdstyler.gui.properties_panel``), built without a window.
"""

from __future__ import annotations

import copy
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest
import shiboken6
from PySide6.QtWidgets import QGridLayout, QLabel, QSpinBox

from bdstyler.gui import operations as ops
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.properties_panel import PropertiesPanel
from bdstyler.i18n import tr
from bdstyler.models import (
    ElementKind,
    Menu,
    MenuElement,
    Project,
    Rect,
    ShapeElement,
    ShapeKind,
    TextElement,
    to_jsonable,
)

ANDROID_PYTHON = Path(__file__).resolve().parents[2] / "android" / "app" / "src" / "main" / "python"


@pytest.fixture
def editor(monkeypatch: pytest.MonkeyPatch) -> Iterator[ModuleType]:
    monkeypatch.syspath_prepend(str(ANDROID_PYTHON))
    from bdstyler_android import editor

    yield editor


def without_ids(menu: Menu) -> Any:
    """``menu`` as written, each identifier replaced by the rank of what it names."""
    ranks = {element.id: f"#{rank}" for rank, element in enumerate(menu.elements)}

    def ranked(value: Any) -> Any:
        if isinstance(value, dict):
            return {key: ranked(each) for key, each in value.items()}
        if isinstance(value, list):
            return [ranked(each) for each in value]
        return ranks.get(value, value) if isinstance(value, str) else value

    return ranked(to_jsonable(menu.elements)), ranks.get(menu.default_button_id or "")


@pytest.mark.parametrize(
    ("kind", "shape"),
    [(kind, ShapeKind.RECTANGLE) for kind in ElementKind]
    + [(ElementKind.SHAPE, shape) for shape in ShapeKind],
)
@pytest.mark.parametrize("image_size", [None, (3000, 200), (40, 30)])
def test_a_new_element(
    editor: ModuleType,
    kind: ElementKind,
    shape: ShapeKind,
    image_size: tuple[int, int] | None,
) -> None:
    menu = Menu(name="Menu")
    desktop = ops.new_element(kind, menu, menu.bounds.center, shape=shape, image_size=image_size)
    android = editor.new_element(kind, menu, shape=shape, image_size=image_size)
    android.id = desktop.id
    assert android == desktop


def selected(elements: list[MenuElement]) -> list[str]:
    return [element.id for element in elements]


@pytest.mark.parametrize("target", ["btn-play", "btn-scenes", "btn-extras"])
@pytest.mark.parametrize(
    "command",
    [
        ("delete", {}),
        ("duplicate", {}),
        ("reorder", {"mode": "front"}),
        ("reorder", {"mode": "back"}),
        ("reorder", {"mode": "forward"}),
        ("reorder", {"mode": "backward"}),
        ("align", {"mode": "left"}),
        ("align", {"mode": "hcenter"}),
        ("align", {"mode": "bottom"}),
        ("navigation", {}),
    ],
)
def test_the_same_command_gives_the_same_menu(
    editor: ModuleType,
    doc: ProjectDocument,
    sample_project: Project,
    target: str,
    command: tuple[str, dict[str, Any]],
) -> None:
    name, options = command
    session = editor.Editor(copy.deepcopy(sample_project))
    menu_id = sample_project.menus[0].id
    where = {"menu_id": menu_id, "element_id": target}
    if name == "delete":
        ops.delete_elements(doc, menu_id, [target])
        session.apply("delete_element", where)
    elif name == "duplicate":
        ops.duplicate_elements(doc, menu_id, [target])
        session.apply("duplicate_element", where)
    elif name == "reorder":
        ops.reorder_elements(doc, menu_id, [target], options["mode"])
        session.apply("reorder_element", {**where, **options})
    elif name == "align":
        ops.align_elements(doc, menu_id, [target], options["mode"])
        session.apply("align_element", {**where, **options})
    else:
        ops.apply_auto_navigation(doc, menu_id)
        session.apply("auto_navigation", {"menu_id": menu_id})
    expected = doc.require_menu(menu_id)
    got = session.project.get_menu(menu_id)
    assert got is not None
    assert without_ids(got) == without_ids(expected)


@pytest.mark.parametrize("rotation", [0, 30, 90, 180, 270])
@pytest.mark.parametrize(
    "command", ["duplicate", "left", "hcenter", "right", "top", "vcenter", "bottom"]
)
def test_the_same_command_places_a_turned_shape_at_the_same_place(
    editor: ModuleType,
    doc: ProjectDocument,
    sample_project: Project,
    rotation: int,
    command: str,
) -> None:
    """A shape turned a quarter turn is placed by the box it fills, on the phone as on the
    desktop. This one lies in the corner of the menu: standing, it goes beyond the bottom edge,
    and both bring it back to the same place.
    """
    menu = sample_project.menus[0]
    lying = Rect(1500, 950, 401, 120)
    menu.elements.append(
        ShapeElement(id="arrow", shape=ShapeKind.ARROW, rect=lying, rotation=rotation)
    )
    session = editor.Editor(copy.deepcopy(sample_project))
    where = {"menu_id": menu.id, "element_id": "arrow"}
    if command == "duplicate":
        ops.duplicate_elements(doc, menu.id, ["arrow"])
        session.apply("duplicate_element", where)
    else:
        ops.align_elements(doc, menu.id, ["arrow"], command)
        session.apply("align_element", {**where, "mode": command})
    got = session.project.get_menu(menu.id)
    assert got is not None
    assert without_ids(got) == without_ids(doc.require_menu(menu.id))
    placed = got.elements[-1]
    assert menu.bounds.contains(placed.extent) and placed.rect != lying


@pytest.mark.parametrize(
    ("element", "shown", "moved"),
    [
        (
            ShapeElement(id="moved", rect=Rect(0, 0, 1920, 220), rotation=90),
            (850, -850, 220, 1920),
            Rect(10, 850, 1920, 220),
        ),
        (
            ShapeElement(id="moved", rect=Rect(0, 860, 1920, 220), rotation=270),
            (850, 10, 220, 1920),
            Rect(10, 850, 1920, 220),
        ),
        (
            ShapeElement(id="moved", shape=ShapeKind.ARROW, rect=Rect(300, 400, 1200, 120)),
            (300, 400, 1200, 120),
            Rect(310, 400, 1200, 120),
        ),
        (
            TextElement(id="moved", text="Film", rect=Rect(1300, 60, 615, 120)),
            (1300, 60, 615, 120),
            Rect(1305, 60, 615, 120),
        ),
    ],
    ids=["standing band", "standing band, turned the other way", "ordinary", "at the edge"],
)
def test_the_same_move_puts_an_element_at_the_same_place(
    editor: ModuleType,
    doc: ProjectDocument,
    sample_project: Project,
    element: ShapeElement | TextElement,
    shown: tuple[int, int, int, int],
    moved: Rect,
) -> None:
    """A move never resizes, on the phone as on the desktop: the phone gives the box that its
    state shows, 10 pixels to the right, and the desktop moves by an arrow key. A band across
    the menu, turned a quarter turn, stands taller than the menu: both bring it down to the top
    and keep its length.
    """
    menu = sample_project.menus[0]
    menu.elements.append(element)
    session = editor.Editor(copy.deepcopy(sample_project))
    state = next(each for each in session.state()["menus"] if each["id"] == menu.id)
    box = next(each for each in state["elements"] if each["id"] == "moved")
    x, y, width, height = shown
    assert (box["x"], box["y"], box["width"], box["height"]) == shown

    ops.nudge_elements(doc, menu.id, ["moved"], 10, 0)
    where = {"menu_id": menu.id, "element_id": "moved"}
    session.apply("set_rect", {**where, "x": x + 10, "y": y, "width": width, "height": height})
    got = session.project.get_menu(menu.id)
    assert got is not None
    assert without_ids(got) == without_ids(doc.require_menu(menu.id))
    assert got.elements[-1].rect == moved


def size_field(panel: PropertiesPanel, side: str) -> QSpinBox:
    """The field of the properties panel of the desktop that holds the width or the height of
    the element that the panel shows: the one beside its label.
    """
    label = {"width": tr("Largeur"), "height": tr("Hauteur")}[side]
    for grid in panel.findChildren(QGridLayout):
        for index in range(grid.count()):
            named = grid.itemAt(index).widget()
            if isinstance(named, QLabel) and named.text() == label:
                row, column, _rows, _columns = grid.getItemPosition(index)
                field = grid.itemAtPosition(row, column + 1).widget()
                assert isinstance(field, QSpinBox)
                return field
    raise AssertionError(f"no field named {label}")


@pytest.mark.parametrize(
    ("element", "shown", "side", "length", "sized"),
    [
        (
            ShapeElement(id="sized", rect=Rect(10, 850, 1920, 220), rotation=90),
            (860, 0, 220, 1920),
            "width",
            300,
            Rect(50, 810, 1920, 300),
        ),
        (
            ShapeElement(id="sized", rect=Rect(10, 850, 1920, 220), rotation=270),
            (860, 0, 220, 1920),
            "width",
            300,
            Rect(50, 810, 1920, 300),
        ),
        (
            ShapeElement(id="sized", rect=Rect(10, 850, 1920, 220), rotation=90),
            (860, 0, 220, 1920),
            "height",
            1000,
            Rect(470, 390, 1000, 220),
        ),
        (
            ShapeElement(id="sized", rect=Rect(0, 400, 2400, 200)),
            (0, 400, 2400, 200),
            "height",
            300,
            Rect(0, 400, 2400, 300),
        ),
        (
            ShapeElement(id="sized", shape=ShapeKind.ARROW, rect=Rect(300, 400, 1200, 120)),
            (300, 400, 1200, 120),
            "width",
            800,
            Rect(300, 400, 800, 120),
        ),
        (
            TextElement(id="sized", text="Film", rect=Rect(1300, 60, 615, 120)),
            (1300, 60, 615, 120),
            "height",
            200,
            Rect(1300, 60, 615, 200),
        ),
    ],
    ids=[
        "standing band, wider",
        "standing band turned the other way, wider",
        "standing band, shorter",
        "band wider than the menu, higher",
        "ordinary, narrower",
        "at the edge, higher",
    ],
)
def test_the_same_number_typed_alone_sizes_an_element_the_same(
    editor: ModuleType,
    doc: ProjectDocument,
    sample_project: Project,
    element: ShapeElement | TextElement,
    shown: tuple[int, int, int, int],
    side: str,
    length: int,
    sized: Rect,
) -> None:
    """A width or a height typed alone changes that side alone, on the phone as on the desktop.
    The desktop has the number typed in the field of its properties panel; the phone gives the
    box that its state shows with that number changed, as its own field does. A band that
    stands taller than the menu, made wider, keeps its length on both: cut to the menu, as the
    phone cut every size that it was given, it would be 1080 high.
    """
    menu = sample_project.menus[0]
    menu.elements.append(copy.deepcopy(element))
    session = editor.Editor(copy.deepcopy(sample_project))
    state = next(each for each in session.state()["menus"] if each["id"] == menu.id)
    found = next(each for each in state["elements"] if each["id"] == "sized")
    box = {name: found[name] for name in ("x", "y", "width", "height")}
    assert tuple(box.values()) == shown

    panel = PropertiesPanel()  # alone and never shown: no window is made
    try:
        doc.elementChanged.connect(panel.on_element_changed)
        panel.set_context(doc, menu.id, ["sized"])
        size_field(panel, side).setValue(length)
    finally:
        shiboken6.delete(panel)
    session.apply("set_rect", {"menu_id": menu.id, "element_id": "sized", **box, side: length})
    got = session.project.get_menu(menu.id)
    assert got is not None
    assert without_ids(got) == without_ids(doc.require_menu(menu.id))
    assert got.elements[-1].rect == sized


# --------------------------------------------------------------------------- #
# Groups: a copy makes a group of its own, on the phone as on the desktop
# --------------------------------------------------------------------------- #
GROUP = "group-of-buttons"
BUTTONS = ["btn-play", "btn-scenes", "btn-extras"]


def with_group_ranks(menu: Menu) -> Any:
    """:func:`without_ids`, and each ``group_id`` replaced by the order in which the groups of
    the menu appear.
    """
    elements, default = without_ids(menu)
    ranks: dict[str, str] = {}
    for element in elements:
        group = element.get("group_id")
        if group is not None:
            element["group_id"] = ranks.setdefault(group, f"group {len(ranks)}")
    return elements, default


@pytest.fixture
def grouped(sample_project: Project) -> Project:
    """``sample_project`` with its buttons in a group (``doc`` is made on it)."""
    for element in sample_project.menus[0].elements:
        if element.id in BUTTONS:
            element.group_id = GROUP
    return sample_project


def test_the_copies_of_a_whole_group_are_a_group_of_their_own(
    editor: ModuleType, grouped: Project
) -> None:
    menu = grouped.menus[0]
    sources = [element for element in menu.elements if element.id in BUTTONS]
    desktop = ops._copies(sources, (24, 24), menu.bounds)
    android = editor._copies(sources, (24, 24), menu.bounds)
    assert len({copy_.group_id for copy_ in android}) == 1
    assert android[0].group_id not in (None, GROUP)
    assert with_group_ranks(Menu(elements=android)) == with_group_ranks(Menu(elements=desktop))
    assert all(source.group_id == GROUP for source in sources)  # the sources are untouched


@pytest.mark.parametrize("target", BUTTONS)
@pytest.mark.parametrize("name", ["delete", "duplicate"])
def test_the_same_command_gives_the_same_grouped_menu(
    editor: ModuleType, doc: ProjectDocument, grouped: Project, target: str, name: str
) -> None:
    session = editor.Editor(copy.deepcopy(grouped))
    menu_id = grouped.menus[0].id
    where = {"menu_id": menu_id, "element_id": target}
    if name == "delete":
        ops.delete_elements(doc, menu_id, [target])
        session.apply("delete_element", where)
    else:
        ops.duplicate_elements(doc, menu_id, [target])  # one member: a copy outside the group
        session.apply("duplicate_element", where)
    got = session.project.get_menu(menu_id)
    assert got is not None
    assert with_group_ranks(got) == with_group_ranks(doc.require_menu(menu_id))


def test_the_groups_of_a_duplicated_menu_are_those_of_a_duplicated_selection(
    editor: ModuleType, doc: ProjectDocument, grouped: Project
) -> None:
    """The phone duplicates a menu, the desktop a selection of all its elements: each copy has
    its elements in the same groups, none of them the group of the original.
    """
    menu = grouped.menus[0]
    for element in menu.elements:
        if element.name in ("titre", "logo"):
            element.group_id = "decor"
    session = editor.Editor(copy.deepcopy(grouped))
    session.apply("duplicate_menu", {"menu_id": menu.id})
    phone = session.project.menus[1].elements
    pasted = ops.duplicate_elements(doc, menu.id, [element.id for element in menu.elements])
    desktop = [element for element in doc.require_menu(menu.id).elements if element.id in pasted]
    for copied in (phone, desktop):
        assert {element.group_id for element in copied}.isdisjoint({GROUP, "decor"})
    shape = [
        [element["group_id"] for element in with_group_ranks(Menu(elements=copied))[0]]
        for copied in (phone, desktop)
    ]
    assert shape[0] == shape[1]
    assert sorted(group for group in set(shape[0]) if group) == ["group 0", "group 1"]
