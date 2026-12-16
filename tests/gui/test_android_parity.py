"""The editor of the Android application (``bdstyler_android.editor``) changes a menu as the
desktop editor (``bdstyler.gui.operations``) does: the same new elements, the same result of the
same commands, apart from the identifiers drawn at random. A number typed for the place or the
size of an element is compared with the field of the properties panel of the desktop
(``bdstyler.gui.properties_panel``), built without a window.
"""

from __future__ import annotations

import copy
import math
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest
import shiboken6
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QGridLayout, QLabel, QSpinBox

from bdstyler import i18n
from bdstyler.core.disc_choices import DISC_SETTINGS, DISC_TOGGLES, NORMALIZE_LOUDNESS
from bdstyler.gui import operations as ops
from bdstyler.gui.commands import SetFieldCommand
from bdstyler.gui.disc_combos import RateChoice
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.loudness_box import LoudnessBox
from bdstyler.gui.properties_panel import PropertiesPanel
from bdstyler.gui.title_panel import TitlePanel
from bdstyler.i18n import tr
from bdstyler.models import (
    FPS_23_976,
    FPS_25,
    Deinterlace,
    ElementKind,
    Guide,
    GuideOrientation,
    ImageElement,
    Menu,
    MenuElement,
    Project,
    Rect,
    ShapeElement,
    ShapeKind,
    TextElement,
    VideoFormat,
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
    canvas sends for a drag of 10 pixels to the right, and the desktop moves by an arrow key. A
    band across the menu, turned a quarter turn, stands taller than the menu: both bring it down
    to the top and keep its length.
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
    sent = {
        "x": dragged(x, width, 10, menu.bounds.width),
        "y": dragged(y, height, 0, menu.bounds.height),
    }
    session.apply("set_rect", {**where, **sent, "width": width, "height": height})
    got = session.project.get_menu(menu.id)
    assert got is not None
    assert without_ids(got) == without_ids(doc.require_menu(menu.id))
    assert got.elements[-1].rect == moved


def dragged(start: int, length: int, by: int, room: int) -> int:
    """Where the canvas of the phone puts the start of a box ``length`` long, along one way of a
    menu ``room`` long, when the box is dragged ``by`` pixels that way (``movedRect`` of
    ``MenuCanvas.kt``): on its grid of 10 pixels, rounded half up, then between 0 and the far
    edge less the length, or at 0 for a box longer than the menu.
    """
    snapped = math.floor((start + by) / 10 + 0.5) * 10
    return min(max(snapped, 0), max(0, room - length))


def box_field(panel: PropertiesPanel, side: str) -> QSpinBox:
    """The field of the properties panel of the desktop that holds a number of the box of the
    element that the panel shows (``x``, ``y``, ``width``, ``height``): the one beside its label.
    """
    label = {"x": "X", "y": "Y", "width": tr("Largeur"), "height": tr("Hauteur")}[side]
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
        box_field(panel, side).setValue(length)
    finally:
        shiboken6.delete(panel)
    session.apply("set_rect", {"menu_id": menu.id, "element_id": "sized", **box, side: length})
    got = session.project.get_menu(menu.id)
    assert got is not None
    assert without_ids(got) == without_ids(doc.require_menu(menu.id))
    assert got.elements[-1].rect == sized


@pytest.mark.parametrize(
    ("element", "shown", "start", "number", "placed"),
    [
        (
            ShapeElement(id="placed", rect=Rect(0, 430, 1920, 220), rotation=90),
            (850, -420, 220, 1920),
            "y",
            -410,
            Rect(0, 440, 1920, 220),
        ),
        (
            ShapeElement(id="placed", rect=Rect(0, 430, 1920, 220), rotation=90),
            (850, -420, 220, 1920),
            "x",
            860,
            Rect(10, 430, 1920, 220),
        ),
        (
            ShapeElement(id="placed", rect=Rect(0, 0, 1920, 220), rotation=90),
            (850, -850, 220, 1920),
            "x",
            860,
            Rect(10, 0, 1920, 220),
        ),
        (
            ShapeElement(id="placed", rect=Rect(-500, 400, 2400, 200)),
            (-500, 400, 2400, 200),
            "y",
            410,
            Rect(-500, 410, 2400, 200),
        ),
        (
            ShapeElement(
                id="placed", shape=ShapeKind.ARROW, rect=Rect(10, 100, 100, 301), rotation=90
            ),
            (-91, 200, 301, 100),
            "x",
            -1,
            Rect(100, 100, 100, 301),
        ),
    ],
    ids=[
        "standing band, lower",
        "standing band, across",
        "band that leaves the bottom of the menu uncovered, across",
        "band that leaves the right of the menu uncovered, lower",
        "turned arrow, nearer",
    ],
)
def test_the_same_start_typed_alone_places_an_element_the_same(
    editor: ModuleType,
    doc: ProjectDocument,
    sample_project: Project,
    element: ShapeElement,
    shown: tuple[int, int, int, int],
    start: str,
    number: int,
    placed: Rect,
) -> None:
    """A start typed alone moves the element that way alone, on the phone as on the desktop,
    even when the box that places it starts before the menu: a band turned a quarter turn where
    it lies stands from 420 pixels above the menu, and a step of + takes it 10 pixels down on
    both, not 420. The other start stays where it is on both, even that of a band longer than
    the menu that leaves some of it uncovered.
    """
    menu = sample_project.menus[0]
    menu.elements.append(copy.deepcopy(element))
    session = editor.Editor(copy.deepcopy(sample_project))
    state = next(each for each in session.state()["menus"] if each["id"] == menu.id)
    found = next(each for each in state["elements"] if each["id"] == "placed")
    box = {name: found[name] for name in ("x", "y", "width", "height")}
    assert tuple(box.values()) == shown

    panel = PropertiesPanel()  # alone and never shown: no window is made
    try:
        doc.elementChanged.connect(panel.on_element_changed)
        panel.set_context(doc, menu.id, ["placed"])
        box_field(panel, start).setValue(number)
    finally:
        shiboken6.delete(panel)
    session.apply("set_rect", {"menu_id": menu.id, "element_id": "placed", **box, start: number})
    got = session.project.get_menu(menu.id)
    assert got is not None
    assert without_ids(got) == without_ids(doc.require_menu(menu.id))
    assert got.elements[-1].rect == placed


@pytest.mark.parametrize(
    ("element", "side", "text", "placed"),
    [
        (
            ShapeElement(
                id="typed", shape=ShapeKind.ARROW, rect=Rect(100, 10, 301, 100), rotation=90
            ),
            "y",
            "-50",
            Rect(100, 51, 301, 100),
        ),
        (
            ShapeElement(
                id="typed", shape=ShapeKind.ARROW, rect=Rect(1830, 400, 301, 100), rotation=90
            ),
            "x",
            "1925",
            Rect(1825, 400, 301, 100),
        ),
        (
            ShapeElement(id="typed", rect=Rect(0, 430, 1920, 220), rotation=90),
            "y",
            "-300",
            Rect(0, 550, 1920, 220),
        ),
        (
            ShapeElement(id="typed", rect=Rect(10, 850, 1920, 220), rotation=90),
            "height",
            "1500",
            Rect(220, 640, 1500, 220),
        ),
    ],
    ids=[
        "turned arrow, from above the menu",
        "turned arrow, from beyond its right edge",
        "standing band, from above the menu",
        "standing band, shorter",
    ],
)
def test_the_same_number_typed_one_digit_at_a_time_places_an_element_the_same(
    editor: ModuleType,
    doc: ProjectDocument,
    sample_project: Project,
    element: ShapeElement,
    side: str,
    text: str,
    placed: Rect,
) -> None:
    """A number typed is a change at each digit, on the phone as on the desktop, and its first
    digits may take the element anywhere: 5, typed first for 50 above the menu, is nearer the
    menu than the arrow was. The desktop has the keys typed in the field of its properties
    panel, which keeps its range until the entry is finished; the phone gives each number, as
    soon as it is one, with the box that its state then shows, under the key of the fields of
    that field (Properties.kt gives each of them a key). Both end at the number typed.
    """
    menu = sample_project.menus[0]
    menu.elements.append(copy.deepcopy(element))
    session = editor.Editor(copy.deepcopy(sample_project))

    panel = PropertiesPanel()  # alone and never shown: no window is made
    try:
        doc.elementChanged.connect(panel.on_element_changed)
        panel.set_context(doc, menu.id, ["typed"])
        field = box_field(panel, side)
        field.selectAll()
        QTest.keyClicks(field, text)
    finally:
        shiboken6.delete(panel)
    for end in range(1, len(text) + 1):
        if text[:end].lstrip("-").isdigit():
            state = next(each for each in session.state()["menus"] if each["id"] == menu.id)
            found = next(each for each in state["elements"] if each["id"] == "typed")
            box = {name: found[name] for name in ("x", "y", "width", "height")}
            where = {"menu_id": menu.id, "element_id": "typed", **box, side: int(text[:end])}
            session.apply("set_rect", where, merge=f"rect-{side}-typed")
    got = session.project.get_menu(menu.id)
    assert got is not None
    assert without_ids(got) == without_ids(doc.require_menu(menu.id))
    assert got.elements[-1].rect == placed


@pytest.mark.parametrize(
    ("element", "shown", "side", "number", "placed"),
    [
        (
            TextElement(id="beyond", text="Film", rect=Rect(1500, 60, 615, 120)),
            (1500, 60, 615, 120),
            "width",
            600,
            Rect(1500, 60, 600, 120),
        ),
        (
            TextElement(id="beyond", text="Film", rect=Rect(1500, 60, 615, 120)),
            (1500, 60, 615, 120),
            "x",
            1400,
            Rect(1400, 60, 615, 120),
        ),
        (
            TextElement(id="beyond", text="Film", rect=Rect(1500, 60, 615, 120)),
            (1500, 60, 615, 120),
            "y",
            100,
            Rect(1500, 100, 615, 120),
        ),
        (
            ImageElement(id="beyond", rect=Rect(1423, 921, 803, 527)),
            (1423, 921, 803, 527),
            "x",
            359,
            Rect(359, 921, 803, 527),
        ),
        (
            ImageElement(id="beyond", rect=Rect(1423, 921, 803, 527)),
            (1423, 921, 803, 527),
            "height",
            400,
            Rect(1423, 921, 803, 400),
        ),
    ],
    ids=[
        "text beyond the right edge, narrower",
        "text beyond the right edge, nearer",
        "text beyond the right edge, lower",
        "image beyond the bottom edge, to the left",
        "image beyond the bottom edge, shorter",
    ],
)
def test_the_same_number_typed_alone_leaves_a_text_or_an_image_beyond_the_frame_where_it_is(
    editor: ModuleType,
    doc: ProjectDocument,
    sample_project: Project,
    element: TextElement | ImageElement,
    shown: tuple[int, int, int, int],
    side: str,
    number: int,
    placed: Rect,
) -> None:
    """A text or an image that lies beyond the frame, as a project file written by hand can
    hold one (the check of the frame refuses it), is not brought back inside by a number typed
    for its place or its size: its field changes that number alone, on the phone as on the
    desktop, and the box stays beyond the edge that it was beyond. Only the shape was let go on
    the phone before; a text, an image or a button was brought inside by every field and every
    resize.
    """
    menu = sample_project.menus[0]
    menu.elements.append(copy.deepcopy(element))
    session = editor.Editor(copy.deepcopy(sample_project))
    state = next(each for each in session.state()["menus"] if each["id"] == menu.id)
    found = next(each for each in state["elements"] if each["id"] == "beyond")
    box = {name: found[name] for name in ("x", "y", "width", "height")}
    assert tuple(box.values()) == shown
    assert not menu.elements[-1].in_frame(menu.elements[-1].rect, menu.bounds)

    panel = PropertiesPanel()  # alone and never shown: no window is made
    try:
        doc.elementChanged.connect(panel.on_element_changed)
        panel.set_context(doc, menu.id, ["beyond"])
        box_field(panel, side).setValue(number)
    finally:
        shiboken6.delete(panel)
    session.apply("set_rect", {"menu_id": menu.id, "element_id": "beyond", **box, side: number})
    got = session.project.get_menu(menu.id)
    assert got is not None
    assert without_ids(got) == without_ids(doc.require_menu(menu.id))
    assert got.elements[-1].rect == placed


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


# --------------------------------------------------------------------------- #
# The choices of a title: the list of the panel and the one of the phone are one table
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("language_name", ["fr", "en", "de", "es", "it"])
def test_the_deinterlacing_list_of_the_panel_is_the_one_of_the_phone(
    qapp: QApplication, editor: ModuleType, language_name: str, language: None
) -> None:
    assert i18n.install(language_name) == language_name
    combo = TitlePanel().deinterlace_combo
    desktop = [
        (combo.value_at(index).value, combo.itemText(index)) for index in range(combo.count())
    ]
    phone = [(each["key"], each["name"]) for each in editor.choices()["deinterlaces"]]
    assert desktop == phone
    assert [key for key, _ in desktop] == [choice.value for choice in Deinterlace]


def test_the_choice_made_on_the_phone_is_the_one_the_panel_shows(
    qapp: QApplication, editor: ModuleType, sample_project: Project
) -> None:
    session = editor.Editor(copy.deepcopy(sample_project))
    film = sample_project.titles[0].id
    session.apply("set_title", {"title_id": film, "field": "deinterlace", "value": "on"})
    panel = TitlePanel()
    panel.set_context(ProjectDocument(session.project), film)
    assert panel.deinterlace_combo.value_at(panel.deinterlace_combo.currentIndex()) is (
        Deinterlace.ON
    )


# --------------------------------------------------------------------------- #
# The disc: its settings, its video format and what the format takes along
# --------------------------------------------------------------------------- #
#: The list of the phone that offers each setting of the table of the desktop.
OFFERED_BY = {
    "disc_type": "disc_types",
    "video_quality": "video_qualities",
    "subtitle_size": "subtitle_sizes",
    "subtitle_color": "subtitle_colors",
    "video_format": "video_formats",
    "frame_rate": "frame_rates",
    "ac3_bit_rate": "ac3_bit_rates",
}


@pytest.mark.parametrize("setting", DISC_SETTINGS, ids=lambda each: each.field)
def test_every_setting_of_the_disc_is_offered_and_accepted_by_the_phone(
    editor: ModuleType, setting: Any
) -> None:
    assert set(OFFERED_BY) == {each.field for each in DISC_SETTINGS}  # none left out
    offered = editor.choices()[OFFERED_BY[setting.field]]
    assert [each["key"] for each in offered] == [option.key for option in setting.options]
    session = editor.Editor.new("movie")
    for each in offered:
        session.apply("set_disc", {"field": setting.field, "value": each["key"]})
        assert session.state()["disc"][setting.field] == each["key"]


@pytest.mark.parametrize("toggle", DISC_TOGGLES, ids=lambda each: each.field)
def test_every_switch_of_the_disc_is_offered_and_accepted_by_the_phone(
    editor: ModuleType, toggle: Any
) -> None:
    assert [each.field for each in DISC_TOGGLES] == ["normalize_loudness"]  # none left out
    offered = editor.choices()[f"{toggle.field}_options"]
    assert [each["key"] for each in offered] == [key for key, _ in toggle.options()]
    session = editor.Editor.new("movie")
    for each in offered:
        session.apply("set_disc", {"field": toggle.field, "value": each["key"]})
        assert session.state()["disc"][toggle.field] == each["key"]
        assert getattr(session.project.disc, toggle.field) is toggle.value(each["key"])


@pytest.mark.parametrize("name", ["fr", "en", "de", "es", "it"])
def test_the_switch_of_the_phone_says_what_the_box_of_the_dialog_says(
    qapp: QApplication, editor: ModuleType, language: None, name: str
) -> None:
    assert i18n.install(name) == name
    box = LoudnessBox()
    phone = editor.choices()["normalize_loudness_options"]
    assert [each["name"] for each in phone] == [
        NORMALIZE_LOUDNESS.value_name(False),
        NORMALIZE_LOUDNESS.value_name(True),
    ]
    assert box.text() == NORMALIZE_LOUDNESS.name
    assert box.isChecked() is (
        editor.Editor.new("movie").state()["disc"]["normalize_loudness"] == "on"
    )


def test_the_loudness_is_set_on_the_phone_as_on_the_desktop(
    editor: ModuleType, sample_project: Project
) -> None:
    doc = ProjectDocument(copy.deepcopy(sample_project))
    session = editor.Editor(copy.deepcopy(sample_project))
    doc.undo_stack.push(SetFieldCommand.for_project(doc, "disc.normalize_loudness", True, "Volume"))
    session.apply("set_disc", {"field": "normalize_loudness", "value": "on"})
    assert session.project == doc.project  # the same project, the same file
    doc.undo_stack.undo()
    session.undo()
    assert session.project == doc.project


@pytest.mark.parametrize("name", ["fr", "en", "de", "es", "it"])
@pytest.mark.parametrize("video_format", list(VideoFormat), ids=lambda each: each.name)
def test_the_rates_of_the_phone_are_the_list_of_the_dialog(
    qapp: QApplication, editor: ModuleType, language: None, name: str, video_format: VideoFormat
) -> None:
    assert i18n.install(name) == name
    choice = RateChoice(FPS_23_976, None, video_format)  # a rate that both formats have
    combo = choice.combo
    shown = [(combo.itemData(i), combo.itemText(i)) for i in range(combo.count())]
    phone = [
        (each["key"], each["name"]) for each in editor.choices()[f"frame_rates_{video_format}"]
    ]
    assert shown == phone


def at_25_with_rulers(project: Project) -> Project:
    project.disc.frame_rate = FPS_25
    project.menus[0].guides[:] = [Guide(GuideOrientation.VERTICAL, 961)]
    return project


def test_the_video_format_changes_the_project_as_on_the_desktop(
    editor: ModuleType, sample_project: Project
) -> None:
    at_25_with_rulers(sample_project)
    doc = ProjectDocument(copy.deepcopy(sample_project))
    session = editor.Editor(copy.deepcopy(sample_project))
    ops.set_video_format(doc, VideoFormat.HD_720)
    session.apply("set_disc", {"field": "video_format", "value": "720"})
    assert session.project == doc.project  # the format, the rate, every menu, the rulers
    ops.set_video_format(doc, VideoFormat.HD_1080)
    session.apply("set_disc", {"field": "video_format", "value": "1080"})
    assert session.project == doc.project


def test_a_menu_is_converted_as_on_the_desktop(editor: ModuleType, sample_project: Project) -> None:
    sample_project.disc.video_format = VideoFormat.HD_720  # a project of another disc
    doc = ProjectDocument(copy.deepcopy(sample_project))
    session = editor.Editor(copy.deepcopy(sample_project))
    menu_id = sample_project.menus[0].id
    assert ops.convert_menu(doc, menu_id)
    session.apply("set_menu", {"menu_id": menu_id, "field": "resolution", "value": "1280x720"})
    assert session.project == doc.project
