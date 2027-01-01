"""The editor of the Android application (``bdstyler_android.editor``) changes a menu as the
desktop editor (``bdstyler.gui.operations``) does: the same new elements, the same result of the
same commands, apart from the identifiers drawn at random. A number typed for the place or the
size of an element is compared with the field of the properties panel of the desktop
(``bdstyler.gui.properties_panel``), built without a window.
"""

from __future__ import annotations

import copy
import dataclasses
import math
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest
import shiboken6
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QSpinBox

from bdstyler import i18n
from bdstyler.core import media_import
from bdstyler.core.disc_choices import (
    DISC_SETTINGS,
    DISC_TOGGLES,
    NORMALIZE_LOUDNESS,
    SUBTITLE_BOX,
    field_heading,
)
from bdstyler.core.disc_start import title_start
from bdstyler.core.standard_popup import standard_popup
from bdstyler.core.subtitle_look import font_note
from bdstyler.core.templates import build_template
from bdstyler.core.title_names import showing_names
from bdstyler.gui import clipboard
from bdstyler.gui import operations as ops
from bdstyler.gui.chapter_menu_entry import chapter_menu_entry
from bdstyler.gui.chapter_menu_ops import generate_chapter_menu, update_chapter_menu
from bdstyler.gui.commands import SetFieldCommand
from bdstyler.gui.disc_combos import RateChoice
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.loudness_box import LoudnessBox
from bdstyler.gui.properties_panel import PropertiesPanel
from bdstyler.gui.subtitle_track_box import SubtitleTrackBox
from bdstyler.gui.title_panel import TitlePanel
from bdstyler.gui.toggle_box import ToggleBox
from bdstyler.i18n import tr
from bdstyler.models import (
    FPS_23_976,
    FPS_25,
    Action,
    ActionKind,
    Chapter,
    Deinterlace,
    DiscSettings,
    ElementKind,
    FitMode,
    Guide,
    GuideOrientation,
    ImageElement,
    MediaInfo,
    Menu,
    MenuElement,
    Project,
    Rect,
    ShapeElement,
    ShapeKind,
    SubtitleColor,
    SubtitleSize,
    SubtitleStreamInfo,
    SubtitleTrack,
    TextElement,
    VideoFormat,
    VideoStreamInfo,
    pages_of,
    to_jsonable,
)

from ..core.chapter_menus_support import anonymous, film, liberation, pages_for, project_of

ANDROID_PYTHON = Path(__file__).resolve().parents[2] / "android" / "app" / "src" / "main" / "python"


@pytest.fixture
def editor(monkeypatch: pytest.MonkeyPatch) -> Iterator[ModuleType]:
    monkeypatch.syspath_prepend(str(ANDROID_PYTHON))
    from bdstyler_android import editor

    monkeypatch.setattr(editor.Editor, "clipboard", (b"", {}))  # kept by the class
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


def on_desktop(
    doc: ProjectDocument, menu_id: str, targets: list[str], name: str, options: dict[str, Any]
) -> None:
    """The command ``name`` of the desktop on the elements ``targets``."""
    if name == "delete":
        ops.delete_elements(doc, menu_id, targets)
    elif name == "duplicate":
        ops.duplicate_elements(doc, menu_id, targets)
    elif name == "reorder":
        ops.reorder_elements(doc, menu_id, targets, options["mode"])
    elif name == "align":
        ops.align_elements(doc, menu_id, targets, options["mode"])
    elif name == "distribute":
        ops.distribute_elements(doc, menu_id, targets, options["axis"])
    elif name == "move":
        ops.nudge_elements(doc, menu_id, targets, options["dx"], options["dy"])
    else:
        ops.apply_auto_navigation(doc, menu_id)


def on_phone(
    session: Any, menu_id: str, targets: list[str], name: str, options: dict[str, Any]
) -> None:
    """The command ``name`` of the phone on the elements ``targets``."""
    if name == "navigation":
        session.apply("auto_navigation", {"menu_id": menu_id})
    else:
        where = {"menu_id": menu_id, "element_ids": targets}
        session.apply(f"{name}_elements", {**where, **options})


COMMANDS: list[tuple[str, dict[str, Any]]] = [
    ("delete", {}),
    ("duplicate", {}),
    *[("reorder", {"mode": mode}) for mode in ("front", "back", "forward", "backward")],
    *[
        ("align", {"mode": mode})
        for mode in ("left", "hcenter", "right", "top", "vcenter", "bottom")
    ],
    *[("distribute", {"axis": axis}) for axis in ("horizontal", "vertical")],
    ("move", {"dx": 7, "dy": -3}),
    ("move", {"dx": 5000, "dy": 5000}),
    ("navigation", {}),
]


@pytest.mark.parametrize(
    "picked",
    [(3,), (4,), (5,), (3, 5), (1, 3, 4), (0, 1, 2, 3, 4, 5)],
    ids=["play", "scenes", "extras", "play-extras", "title-play-scenes", "all"],
)
@pytest.mark.parametrize(
    "command", COMMANDS, ids=[f"{name}-{'-'.join(map(str, o.values()))}" for name, o in COMMANDS]
)
def test_the_same_command_gives_the_same_menu(
    editor: ModuleType,
    doc: ProjectDocument,
    sample_project: Project,
    picked: tuple[int, ...],
    command: tuple[str, dict[str, Any]],
) -> None:
    name, options = command
    session = editor.Editor(copy.deepcopy(sample_project))
    menu_id = sample_project.menus[0].id
    targets = [sample_project.menus[0].elements[rank].id for rank in picked]
    on_desktop(doc, menu_id, targets, name, options)
    on_phone(session, menu_id, targets, name, options)
    expected = doc.require_menu(menu_id)
    got = session.project.get_menu(menu_id)
    assert got is not None
    assert without_ids(got) == without_ids(expected)


@pytest.mark.parametrize("command", COMMANDS[:-1], ids=str)
def test_the_same_command_leaves_the_locked_elements_alike(
    editor: ModuleType,
    doc: ProjectDocument,
    sample_project: Project,
    command: tuple[str, dict[str, Any]],
) -> None:
    for element in sample_project.menus[0].elements:
        if element.name in ("titre", "bandeau") or element.id == "btn-scenes":
            element.locked = True
    name, options = command
    session = editor.Editor(copy.deepcopy(sample_project))
    menu_id = sample_project.menus[0].id
    targets = [element.id for element in sample_project.menus[0].elements[1:]]
    on_desktop(doc, menu_id, targets, name, options)
    on_phone(session, menu_id, targets, name, options)
    got = session.project.get_menu(menu_id)
    assert got is not None
    assert without_ids(got) == without_ids(doc.require_menu(menu_id))


def labelled_apart(project: Project) -> list[str]:
    """The buttons of the main menu made video buttons whose labels stand apart from their
    pictures, under, beside and above them; their identifiers.
    """
    film = project.titles[0]
    buttons = project.menus[0].buttons()
    places = (
        lambda rect: Rect(0, rect.height + 4, rect.width, 40),
        lambda rect: Rect(rect.width + 8, 0, 200, rect.height),
        lambda rect: Rect(0, -44, rect.width, 40),
    )
    for button, place in zip(buttons, places, strict=True):
        button.thumbnail_title_id = film.id
        button.label_rect = place(button.rect)
    return [button.id for button in buttons]


@pytest.mark.parametrize("command", COMMANDS[:-1], ids=str)
def test_the_same_command_places_labels_apart_alike(
    editor: ModuleType,
    doc: ProjectDocument,
    sample_project: Project,
    command: tuple[str, dict[str, Any]],
) -> None:
    targets = labelled_apart(sample_project)
    name, options = command
    session = editor.Editor(copy.deepcopy(sample_project))
    menu_id = sample_project.menus[0].id
    on_desktop(doc, menu_id, targets, name, options)
    on_phone(session, menu_id, targets, name, options)
    got = session.project.get_menu(menu_id)
    assert got is not None
    assert without_ids(got) == without_ids(doc.require_menu(menu_id))


@pytest.mark.parametrize("same_menu", [True, False], ids=["same-menu", "other-menu"])
@pytest.mark.parametrize(
    "picked", [(3,), (3, 4), (0, 1, 2, 3, 4, 5)], ids=["play", "play-scenes", "all"]
)
def test_the_same_copy_and_paste_give_the_same_menu(
    editor: ModuleType,
    doc: ProjectDocument,
    sample_project: Project,
    picked: tuple[int, ...],
    same_menu: bool,
) -> None:
    """Copied and pasted twice, into the same menu or the other one, a text that shows the name
    of a video among them.
    """
    film = sample_project.titles[0]
    title = sample_project.menus[0].elements[1]
    assert isinstance(title, TextElement)
    title.text, title.name_title_id = film.name, film.id
    labelled_apart(sample_project)
    menu_id, chapters = (menu.id for menu in sample_project.menus)
    into = menu_id if same_menu else chapters
    targets = [sample_project.menus[0].elements[rank].id for rank in picked]
    session = editor.Editor(copy.deepcopy(sample_project))
    for _ in range(2):
        sources = [e for e in doc.require_menu(menu_id).elements if e.id in targets]
        data = clipboard.encode_elements(sources, showing_names(doc.project, sources))
        ops.paste_elements(
            doc, into, clipboard.decode_elements(data), clipboard.named_elements(data)
        )
        session.apply("copy_elements", {"menu_id": menu_id, "element_ids": targets})
        session.apply("paste_elements", {"menu_id": into})
    got = session.project.get_menu(into)
    assert got is not None
    assert with_group_ranks(got) == with_group_ranks(doc.require_menu(into))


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
    if command == "duplicate":
        on_desktop(doc, menu.id, ["arrow"], "duplicate", {})
        on_phone(session, menu.id, ["arrow"], "duplicate", {})
    else:
        on_desktop(doc, menu.id, ["arrow"], "align", {"mode": command})
        on_phone(session, menu.id, ["arrow"], "align", {"mode": command})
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
    element that the panel shows (``x``, ``y``, ``width``, ``height``): the one that a screen
    reader names for it.
    """
    name = {
        "x": tr("Position horizontale"),
        "y": tr("Position verticale"),
        "width": tr("Largeur"),
        "height": tr("Hauteur"),
    }[side]
    for field in panel.findChildren(QSpinBox):
        if field.accessibleName() == name:
            return field
    raise AssertionError(f"no field named {name}")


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
    session = editor.Editor(copy.deepcopy(grouped))
    menu_id = grouped.menus[0].id
    where = {"menu_id": menu_id, "element_ids": list(BUTTONS)}
    made = session.apply("duplicate_elements", where)["element_ids"]
    menu = session.project.get_menu(menu_id)
    assert menu is not None
    copies = [element for element in menu.elements if element.id in made]
    assert len({each.group_id for each in copies}) == 1
    assert copies[0].group_id not in (None, GROUP)
    sources = [element for element in menu.elements if element.id in BUTTONS]
    assert all(source.group_id == GROUP for source in sources)  # the sources are untouched


@pytest.mark.parametrize(
    "targets",
    [("btn-play",), ("btn-scenes",), BUTTONS, (*BUTTONS, "logo")],
    ids=["play", "scenes", "group", "group-logo"],
)
@pytest.mark.parametrize("command", COMMANDS[:-1], ids=str)
def test_the_same_command_gives_the_same_grouped_menu(
    editor: ModuleType,
    doc: ProjectDocument,
    grouped: Project,
    targets: tuple[str, ...],
    command: tuple[str, dict[str, Any]],
) -> None:
    for element in grouped.menus[0].elements:
        if element.name == "logo":
            element.id = "logo"
        if element.id == "btn-extras":
            element.visible = False  # a hidden member, which follows a move of its group
    name, options = command
    session = editor.Editor(copy.deepcopy(grouped))
    menu_id = grouped.menus[0].id
    on_desktop(doc, menu_id, list(targets), name, options)
    on_phone(session, menu_id, list(targets), name, options)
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


def without_random_ids(project: Project) -> Any:
    """``project`` as written, each identifier of a menu, an element or a group replaced by what
    it names first, the coloring included ("identifier:field").
    """
    ranks: dict[str, str] = {}
    for number, menu in enumerate(project.menus):
        ranks[menu.id] = f"menu {number}"
        for rank, element in enumerate(menu.elements):
            ranks.setdefault(element.id, f"element {number}.{rank}")
            if element.group_id is not None:
                ranks.setdefault(element.group_id, f"group {number}.{rank}")

    def ranked(value: Any) -> Any:
        if isinstance(value, dict):
            return {key: ranked(each) for key, each in value.items()}
        if isinstance(value, list):
            return [ranked(each) for each in value]
        if not isinstance(value, str):
            return value
        owner, colon, field = value.partition(":")
        if colon and owner in ranks:
            return f"{ranks[owner]}:{field}"
        return ranks.get(value, value)

    return ranked(to_jsonable(project))


@pytest.mark.parametrize("made", ["sample", "template"])
def test_a_menu_duplicated_on_the_phone_and_on_the_computer_is_the_same(
    qapp: QApplication, editor: ModuleType, grouped: Project, made: str
) -> None:
    if made == "sample":  # groups, a button that jumps to its menu, no main menu named
        project = grouped
        back = Action(kind=ActionKind.JUMP_MENU, menu_id=project.menus[0].id)
        project.menus[0].elements[-1].actions.append(back)
        project.top_menu_id = None
    else:  # the colors of a template, which a version before 2.0 did not record
        project = build_template("movie")
        project.coloring = None
    phone = editor.Editor(copy.deepcopy(project))
    computer = ProjectDocument(project)
    source = project.menus[0].id
    ops.duplicate_menu(computer, source)
    phone.apply("duplicate_menu", {"menu_id": source})
    assert without_random_ids(phone.project) == without_random_ids(computer.project)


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


@pytest.mark.parametrize("language_name", ["fr", "en", "de", "es", "it"])
def test_the_lists_of_the_look_of_a_track_are_the_ones_of_the_phone(
    qapp: QApplication, editor: ModuleType, language_name: str, language: None
) -> None:
    """The color and the size of one subtitle track: the title panel and the phone read one table,
    the disc's entry first, the first of each being ``""`` for the phone."""
    assert i18n.install(language_name) == language_name
    box = SubtitleTrackBox()
    offered = editor.choices()

    def listed(combo: Any) -> list[tuple[str, str]]:
        """(key, name) of each entry: the key of "like the disc" (``None``) is the empty text."""
        values = [combo.value_at(index) for index in range(combo.count())]
        return [
            ("" if value is None else value.value, combo.itemText(index))
            for index, value in enumerate(values)
        ]

    for combo, name, enum in (
        (box.color_combo, "subtitle_track_colors", SubtitleColor),
        (box.size_combo, "subtitle_track_sizes", SubtitleSize),
    ):
        phone = [(each["key"], each["name"]) for each in offered[name]]
        assert listed(combo) == phone
        assert [key for key, _ in phone] == ["", *(each.value for each in enum)]


def test_the_look_of_a_track_is_set_on_the_phone_as_on_the_desktop(
    editor: ModuleType, sample_project: Project, tmp_path: Path
) -> None:
    srt = tmp_path / "film.fr.srt"
    srt.write_text("1\n00:00:01,000 --> 00:00:02,000\nBonjour\n", encoding="utf-8")
    sample_project.titles[0].subtitle_tracks = [SubtitleTrack(path=srt, language="fre")]
    film = sample_project.titles[0].id
    doc = ProjectDocument(copy.deepcopy(sample_project))
    session = editor.Editor(copy.deepcopy(sample_project))
    ops.set_subtitle_track_look(doc, film, 0, color=SubtitleColor.YELLOW, size=SubtitleSize.LARGE)
    session.apply("set_subtitle", {"title_id": film, "position": 0, "color": "yellow"})
    session.apply("set_subtitle", {"title_id": film, "position": 0, "size": "large"})
    assert session.project == doc.project  # the same project, the same file
    ops.set_subtitle_track_look(doc, film, 0, color=None, size=None)
    session.apply("set_subtitle", {"title_id": film, "position": 0, "color": "", "size": ""})
    assert session.project == doc.project
    doc.undo_stack.undo()
    session.undo()
    assert session.project == doc.project
    assert session.project.titles[0].subtitle_tracks[0].size is SubtitleSize.LARGE


def test_the_offset_of_a_track_is_set_on_the_phone_as_on_the_desktop(
    editor: ModuleType, sample_project: Project, tmp_path: Path
) -> None:
    srt = tmp_path / "film.fr.srt"
    srt.write_text("1\n00:00:01,000 --> 00:00:02,000\nBonjour\n", encoding="utf-8")
    sample_project.titles[0].subtitle_tracks = [
        SubtitleTrack(path=srt, language="fre"),
        SubtitleTrack(path=tmp_path / "other.srt", language="eng"),
    ]
    film = sample_project.titles[0].id
    doc = ProjectDocument(copy.deepcopy(sample_project))
    session = editor.Editor(copy.deepcopy(sample_project))
    for value in (1500, -800, 0):
        ops.set_subtitle_track_offset(doc, film, 1, value)
        session.apply("set_subtitle", {"title_id": film, "position": 1, "offset_ms": value})
        assert session.project == doc.project  # the same project, the same file
    ops.set_subtitle_track_offset(doc, film, 0, 250)
    session.apply("set_subtitle", {"title_id": film, "position": 0, "offset_ms": 250})
    assert session.project == doc.project
    doc.undo_stack.undo()
    session.undo()
    assert session.project == doc.project
    assert session.project.titles[0].subtitle_tracks[0].offset_ms == 0


@pytest.mark.parametrize("language_name", ["fr", "en"])
def test_the_panel_and_the_phone_shift_the_same_tracks(
    qapp: QApplication,
    editor: ModuleType,
    sample_project: Project,
    tmp_path: Path,
    language_name: str,
    language: None,
) -> None:
    """The rule of the offset, for each kind of track and each state of its check: on the panel and
    on the phone, it can be changed for a track that is checked and goes to the disc, a copied one
    included, and for none other; and both show the value that the project holds."""
    assert i18n.install(language_name) == language_name
    srt = tmp_path / "film.fr.srt"
    srt.write_text("1\n00:00:01,000 --> 00:00:02,000\nBonjour\n", encoding="utf-8")
    film = sample_project.titles[0]
    film.media = MediaInfo(
        path=Path("films/demo.mkv"),
        duration_ms=3_600_000,
        video=VideoStreamInfo(index=0, codec="h264", width=1920, height=1080),
        subtitles=[
            SubtitleStreamInfo(index=3, codec="hdmv_pgs_subtitle", language="fre"),
            SubtitleStreamInfo(index=4, codec="subrip", language="eng"),
            SubtitleStreamInfo(index=5, codec="xsub", language="ger"),
            SubtitleStreamInfo(index=6, codec="dvd_subtitle", language="ita"),
        ],
    )
    film.subtitle_tracks = [
        SubtitleTrack(stream_index=3, language="fre", offset_ms=40),
        SubtitleTrack(stream_index=4, language="eng", offset_ms=-250),
        SubtitleTrack(stream_index=5, language="ger", offset_ms=900),
        SubtitleTrack(stream_index=6, language="ita", offset_ms=1500),
        SubtitleTrack(path=srt, language="spa", offset_ms=-3_600_000),
        SubtitleTrack(stream_index=4, language="eng", enabled=False, offset_ms=70),
    ]
    session = editor.Editor(copy.deepcopy(sample_project))
    [phone] = [each for each in session.state()["titles"] if each["subtitles"]]
    panel = TitlePanel()
    panel.set_context(ProjectDocument(copy.deepcopy(sample_project)), film.id)
    for row, track in enumerate(phone["subtitles"]):
        panel.subtitle_tracks.table.selectRow(row)
        spin = panel.subtitle_track_box.offset_spin
        assert spin.value() == track["offset_ms"] == film.subtitle_tracks[row].offset_ms, row
        assert spin.isEnabled() == (track["enabled"] and track["on_disc"]), row
    assert [each["enabled"] and each["on_disc"] for each in phone["subtitles"]] == [
        True,  # copied
        True,  # text
        False,  # XSUB: not burned
        True,  # converted
        True,  # file
        False,  # not checked
    ]


def test_the_forced_flag_of_a_track_is_set_on_the_phone_as_on_the_desktop(
    editor: ModuleType, sample_project: Project, tmp_path: Path
) -> None:
    srt = tmp_path / "film.fr.srt"
    srt.write_text("1\n00:00:01,000 --> 00:00:02,000\nBonjour\n", encoding="utf-8")
    sample_project.titles[0].subtitle_tracks = [
        SubtitleTrack(path=srt, language="fre"),
        SubtitleTrack(path=tmp_path / "other.srt", language="eng"),
    ]
    film = sample_project.titles[0].id
    doc = ProjectDocument(copy.deepcopy(sample_project))
    session = editor.Editor(copy.deepcopy(sample_project))
    for value in (True, False, True):
        ops.set_subtitle_track_forced(doc, film, 1, value)
        session.apply("set_subtitle", {"title_id": film, "position": 1, "forced": value})
        assert session.project == doc.project  # the same project, the same file
    ops.set_subtitle_track_forced(doc, film, 0, True)
    session.apply("set_subtitle", {"title_id": film, "position": 0, "forced": True})
    assert session.project == doc.project
    doc.undo_stack.undo()
    session.undo()
    assert session.project == doc.project
    assert not session.project.titles[0].subtitle_tracks[0].forced
    assert session.project.titles[0].subtitle_tracks[1].forced


@pytest.mark.parametrize("language_name", ["fr", "en"])
def test_the_panel_and_the_phone_force_the_same_tracks(
    qapp: QApplication,
    editor: ModuleType,
    sample_project: Project,
    tmp_path: Path,
    language_name: str,
    language: None,
) -> None:
    """The rule of the forced flag, for each kind of track and each state of its check: on the
    panel and on the phone, it can be changed for a track that is checked and that BDStyler writes
    (a text, a file, a converted picture track), and for none other (not a copied PGS track, not an
    XSUB track that the disc does not take, not a track that is not checked); and both show the
    value that the project holds."""
    assert i18n.install(language_name) == language_name
    srt = tmp_path / "film.fr.srt"
    srt.write_text("1\n00:00:01,000 --> 00:00:02,000\nBonjour\n", encoding="utf-8")
    film = sample_project.titles[0]
    film.media = MediaInfo(
        path=Path("films/demo.mkv"),
        duration_ms=3_600_000,
        video=VideoStreamInfo(index=0, codec="h264", width=1920, height=1080),
        subtitles=[
            SubtitleStreamInfo(index=3, codec="hdmv_pgs_subtitle", language="fre"),
            SubtitleStreamInfo(index=4, codec="subrip", language="eng"),
            SubtitleStreamInfo(index=5, codec="xsub", language="ger"),
            SubtitleStreamInfo(index=6, codec="dvd_subtitle", language="ita"),
        ],
    )
    film.subtitle_tracks = [
        SubtitleTrack(stream_index=3, language="fre", forced=True),
        SubtitleTrack(stream_index=4, language="eng", forced=True),
        SubtitleTrack(stream_index=5, language="ger", forced=True),
        SubtitleTrack(stream_index=6, language="ita"),
        SubtitleTrack(path=srt, language="spa", forced=True),
        SubtitleTrack(stream_index=4, language="eng", enabled=False, forced=True),
    ]
    session = editor.Editor(copy.deepcopy(sample_project))
    [phone] = [each for each in session.state()["titles"] if each["subtitles"]]
    panel = TitlePanel()
    panel.set_context(ProjectDocument(copy.deepcopy(sample_project)), film.id)
    for row, track in enumerate(phone["subtitles"]):
        panel.subtitle_tracks.table.selectRow(row)
        check = panel.subtitle_track_box.forced_check
        assert check.isChecked() == track["forced"] == film.subtitle_tracks[row].forced, row
        assert check.isEnabled() == (track["enabled"] and track["forceable"]), row
    assert [each["enabled"] and each["forceable"] for each in phone["subtitles"]] == [
        False,  # copied: keeps its own flags
        True,  # text
        False,  # XSUB: not burned
        True,  # converted
        True,  # file
        False,  # not checked
    ]
    # and the sentence of the panel is for the copied track alone, as the plan's warning is
    sentences = []
    for row in range(len(phone["subtitles"])):
        panel.subtitle_tracks.table.selectRow(row)
        sentences.append(panel.subtitle_track_box.forced_reason.isVisibleTo(panel))
    assert sentences == [True, False, False, False, False, False]


def test_keeping_the_styles_of_a_track_is_set_on_the_phone_as_on_the_desktop(
    editor: ModuleType, sample_project: Project, tmp_path: Path
) -> None:
    ass = tmp_path / "film.fr.ass"
    ass.write_text("[Events]\n", encoding="utf-8")
    sample_project.titles[0].subtitle_tracks = [
        SubtitleTrack(path=ass, language="fre"),
        SubtitleTrack(path=tmp_path / "other.ass", language="eng"),
    ]
    film = sample_project.titles[0].id
    doc = ProjectDocument(copy.deepcopy(sample_project))
    session = editor.Editor(copy.deepcopy(sample_project))
    for value in (True, False, True):
        ops.set_subtitle_track_keep_styles(doc, film, 1, value)
        session.apply("set_subtitle", {"title_id": film, "position": 1, "keep_styles": value})
        assert session.project == doc.project  # the same project, the same file
    ops.set_subtitle_track_keep_styles(doc, film, 0, True)
    session.apply("set_subtitle", {"title_id": film, "position": 0, "keep_styles": True})
    assert session.project == doc.project
    doc.undo_stack.undo()
    session.undo()
    assert session.project == doc.project
    assert not session.project.titles[0].subtitle_tracks[0].keep_styles
    assert session.project.titles[0].subtitle_tracks[1].keep_styles


@pytest.mark.parametrize("language_name", ["fr", "en"])
def test_the_panel_and_the_phone_keep_the_styles_of_the_same_tracks(
    qapp: QApplication,
    editor: ModuleType,
    sample_project: Project,
    tmp_path: Path,
    language_name: str,
    language: None,
) -> None:
    """The rule of keeping the styles, for each kind of track and each state of its check: on the
    panel and on the phone, the choice can be changed for a track that is checked and that is an
    ASS or SSA file or stream, and for none other; both show the value that the project holds, and
    the list of colors is the panel's to disable when the styles are kept."""
    assert i18n.install(language_name) == language_name
    ass, srt = tmp_path / "film.fr.ass", tmp_path / "film.fr.srt"
    for path in (ass, srt):
        path.write_text("x", encoding="utf-8")
    film = sample_project.titles[0]
    film.media = MediaInfo(
        path=Path("films/demo.mkv"),
        duration_ms=3_600_000,
        video=VideoStreamInfo(index=0, codec="h264", width=1920, height=1080),
        subtitles=[
            SubtitleStreamInfo(index=3, codec="hdmv_pgs_subtitle", language="fre"),
            SubtitleStreamInfo(index=4, codec="subrip", language="eng"),
            SubtitleStreamInfo(index=5, codec="ass", language="jpn"),
            SubtitleStreamInfo(index=6, codec="ssa", language="ger"),
            SubtitleStreamInfo(index=7, codec="dvd_subtitle", language="ita"),
            SubtitleStreamInfo(index=8, codec="xsub", language="rus"),
        ],
    )
    film.subtitle_tracks = [
        SubtitleTrack(stream_index=3, language="fre", keep_styles=True),
        SubtitleTrack(stream_index=4, language="eng", keep_styles=True),
        SubtitleTrack(stream_index=5, language="jpn", keep_styles=True),
        SubtitleTrack(stream_index=6, language="ger"),
        SubtitleTrack(stream_index=7, language="ita", keep_styles=True),
        SubtitleTrack(stream_index=8, language="rus", keep_styles=True),
        SubtitleTrack(path=ass, language="fre", keep_styles=True),
        SubtitleTrack(path=srt, language="spa", keep_styles=True),
        SubtitleTrack(path=ass, language="fre", enabled=False, keep_styles=True),
    ]
    session = editor.Editor(copy.deepcopy(sample_project))
    [phone] = [each for each in session.state()["titles"] if each["subtitles"]]
    panel = TitlePanel()
    panel.set_context(ProjectDocument(copy.deepcopy(sample_project)), film.id)
    for row, track in enumerate(phone["subtitles"]):
        panel.subtitle_tracks.table.selectRow(row)
        check = panel.subtitle_track_box.styles_check
        assert check.isChecked() == track["keep_styles"] == film.subtitle_tracks[row].keep_styles
        assert check.isEnabled() == (track["enabled"] and track["styled"]), row
    assert [each["enabled"] and each["styled"] for each in phone["subtitles"]] == [
        False,  # copied PGS
        False,  # SRT stream
        True,  # ASS stream
        True,  # SSA stream
        False,  # converted DVD track
        False,  # XSUB: not burned
        True,  # ASS file
        False,  # SRT file
        False,  # not checked
    ]


def test_the_panel_and_the_phone_take_the_same_subtitle_files(
    qapp: QApplication, editor: ModuleType, sample_project: Project, tmp_path: Path
) -> None:
    """A subtitle file is taken by its suffix, in any case, SRT, ASS, SSA or WebVTT: the column of
    the panel ("On the disc") and the state of the phone say the same of each file."""
    names = ["a.srt", "b.ass", "c.SSA", "d.Vtt", "e.txt", "f.sub", "g"]
    film = sample_project.titles[0]
    film.subtitle_tracks = []
    for name in names:
        path = tmp_path / name
        path.write_text("x", encoding="utf-8")
        film.subtitle_tracks.append(SubtitleTrack(path=path, language="fre"))
    session = editor.Editor(copy.deepcopy(sample_project))
    [phone] = [each for each in session.state()["titles"] if each["subtitles"]]
    panel = TitlePanel()
    panel.set_context(ProjectDocument(copy.deepcopy(sample_project)), film.id)
    column = []
    for row in range(len(names)):
        item = panel.subtitle_tracks.table.item(row, 3)
        assert item is not None
        column.append(item.text())
    assert [each["on_disc"] for each in phone["subtitles"]] == [True] * 4 + [False] * 3
    assert [each["number"] if each["on_disc"] else None for each in phone["subtitles"]] == [
        1,
        2,
        3,
        4,
        None,
        None,
        None,
    ]
    assert [text.endswith("rendue") for text in column] == [True] * 4 + [False] * 3
    assert column[4:] == ["ignorée"] * 3


# --------------------------------------------------------------------------- #
# The disc: its settings, its video format and what the format takes along
# --------------------------------------------------------------------------- #
#: The list of the phone that offers each setting of the table of the desktop.
OFFERED_BY = {
    "disc_type": "disc_types",
    "video_quality": "video_qualities",
    "subtitle_size": "subtitle_sizes",
    "subtitle_color": "subtitle_colors",
    "subtitle_outline": "subtitle_outlines",
    "subtitle_margin": "subtitle_margins",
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
    assert [each.field for each in DISC_TOGGLES] == [  # none left out
        "normalize_loudness",
        "subtitle_box",
    ]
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


@pytest.mark.parametrize("name", ["fr", "en", "de", "es", "it"])
def test_the_box_switch_of_the_phone_says_what_the_box_of_the_dialog_says(
    qapp: QApplication, editor: ModuleType, language: None, name: str
) -> None:
    """EXPERIMENTAL box behind the subtitles (#10): the two interfaces read one description."""
    assert i18n.install(name) == name
    box = ToggleBox(SUBTITLE_BOX)
    phone = editor.choices()["subtitle_box_options"]
    assert [each["name"] for each in phone] == [
        SUBTITLE_BOX.value_name(False),
        SUBTITLE_BOX.value_name(True),
    ]
    assert box.text() == SUBTITLE_BOX.name
    assert box.isChecked() is (editor.Editor.new("movie").state()["disc"]["subtitle_box"] == "on")


#: The fields of the disc settings that the phone keeps and saves but does not offer: the font of
#: the subtitles is a family of the machine, and the phone draws with Liberation Sans whatever the
#: project says.
KEPT_BY_THE_PHONE = {"subtitle_font"}


def test_every_field_of_the_disc_is_offered_by_the_phone_or_kept_by_it(editor: ModuleType) -> None:
    """A field added to the disc settings is offered (a list, a switch, the label) or kept and said
    so here: none is forgotten by one of the interfaces.
    """
    fields = {each.name for each in dataclasses.fields(DiscSettings)}
    offered = set(OFFERED_BY) | {each.field for each in DISC_TOGGLES} | {"volume_label"}
    assert fields == offered | KEPT_BY_THE_PHONE
    assert fields <= set(editor.Editor.new("movie").state()["disc"])  # the screen reads each


@pytest.mark.parametrize("name", ["fr", "en", "de", "es", "it"])
def test_the_font_chosen_on_the_desktop_is_kept_by_the_phone_and_reported_as_missing_there(
    editor: ModuleType, sample_project: Project, language: None, name: str
) -> None:
    """The desktop dialog and the phone read one rule: the same sentence for a family that the
    device lacks (each says it for its own fonts).
    """
    assert i18n.install(name) == name
    doc = ProjectDocument(copy.deepcopy(sample_project))
    doc.undo_stack.push(
        SetFieldCommand.for_project(
            doc, "disc.subtitle_font", "Arial", field_heading("subtitle_font")
        )
    )
    session = editor.Editor(copy.deepcopy(doc.project))
    assert session.state()["disc"]["subtitle_font"] == "Arial"
    session.apply("set_disc", {"field": "subtitle_size", "value": "large"})
    assert session.project.disc.subtitle_font == "Arial"  # kept through another change
    from bdstyler_android.rendering import installed_fonts

    phone = font_note("Arial", True, installed_fonts)
    desktop = font_note("Arial", True, lambda: ["DejaVu Sans"])
    assert phone == desktop is not None and "Arial" in phone


def test_the_pictures_of_a_button_are_set_on_the_phone_as_on_the_desktop(
    editor: ModuleType, doc: ProjectDocument, sample_project: Project, tmp_path: Path
) -> None:
    """The panel pushes the path and the fit as the model holds them; the phone is given the text
    that its screens write, and the project that results is the same, step by step and undone.
    """
    menu_id = sample_project.menus[0].id
    session = editor.Editor(copy.deepcopy(sample_project))
    shared, own = tmp_path / "shared.png", tmp_path / "own.png"
    steps: list[tuple[str, Any, Any]] = [
        ("style.image_path", shared, shared.as_posix()),
        ("style.image_fit", FitMode.CONTAIN, "contain"),
        ("style.selected.image_path", own, own.as_posix()),
        ("style.normal.image_path", shared, shared.as_posix()),
        ("style.activated.image_path", own, own.as_posix()),
        ("style.selected.image_path", None, ""),
        ("style.image_path", None, ""),
    ]
    for field, desktop, phone in steps:
        doc.undo_stack.push(
            SetFieldCommand.for_element(doc, menu_id, "btn-play", field, desktop, "x")
        )
        session.apply(
            "set_element",
            {"menu_id": menu_id, "element_id": "btn-play", "field": field, "value": phone},
        )
        assert session.project == doc.project, field
    for _ in steps:
        doc.undo_stack.undo()
        session.undo()
        assert session.project == doc.project
    assert session.project == sample_project
    for _ in steps:
        doc.undo_stack.redo()
        session.redo()
    assert session.project == doc.project
    button = session.project.menus[0].get_button("btn-play")
    assert button is not None and button.style.image_fit is FitMode.CONTAIN


def test_the_box_is_set_on_the_phone_as_on_the_desktop(
    editor: ModuleType, sample_project: Project
) -> None:
    doc = ProjectDocument(copy.deepcopy(sample_project))
    session = editor.Editor(copy.deepcopy(sample_project))
    doc.undo_stack.push(SetFieldCommand.for_project(doc, "disc.subtitle_box", True, "Fond"))
    session.apply("set_disc", {"field": "subtitle_box", "value": "on"})
    assert session.project == doc.project  # the same project, the same file
    assert to_jsonable(session.project.disc) == to_jsonable(doc.project.disc)
    doc.undo_stack.undo()
    session.undo()
    assert session.project == doc.project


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


# --------------------------------------------------------------------------- #
# What starts the disc: a deletion leaves it a start that exists, on the phone as on the desktop
# --------------------------------------------------------------------------- #
def start_named(project: Project, name: str) -> Action:
    film = project.titles[0].id
    main, other = (menu.id for menu in project.menus)
    return {
        "usual": Action(kind=ActionKind.JUMP_MENU),
        "film": title_start(film),
        "chapter": Action(kind=ActionKind.PLAY_CHAPTER, title_id=film, chapter_number=2),
        "other menu": Action(kind=ActionKind.JUMP_MENU, menu_id=other),
        "main menu": Action(kind=ActionKind.JUMP_MENU, menu_id=main),
    }[name]


@pytest.mark.parametrize("start", ["usual", "film", "chapter", "other menu", "main menu"])
@pytest.mark.parametrize("deleted", ["film", "bonus", "main menu", "other menu"])
def test_what_starts_the_disc_follows_a_deletion_on_the_phone_as_on_the_desktop(
    editor: ModuleType, sample_project: Project, start: str, deleted: str
) -> None:
    sample_project.first_play = start_named(sample_project, start)
    doc = ProjectDocument(copy.deepcopy(sample_project))
    session = editor.Editor(copy.deepcopy(sample_project))
    ids = {
        "film": sample_project.titles[0].id,
        "bonus": sample_project.titles[1].id,
        "main menu": sample_project.menus[0].id,
        "other menu": sample_project.menus[1].id,
    }
    if deleted in ("film", "bonus"):
        ops.delete_title(doc, ids[deleted])
        session.apply("delete_title", {"title_id": ids[deleted]})
    else:
        ops.delete_menu(doc, ids[deleted])
        session.apply("delete_menu", {"menu_id": ids[deleted]})
    assert session.project == doc.project
    doc.undo_stack.undo()
    session.undo()
    assert session.project == doc.project == sample_project


# --------------------------------------------------------------------------- #
# The pop-up menu of a title (issue #13)
# --------------------------------------------------------------------------- #
def popups(project: Project) -> list[Any]:
    """The pop-up menu of each title (``None``: it has none), apart from the identifiers."""
    return [
        without_ids(title.popup) if title.popup is not None else None for title in project.titles
    ]


def test_the_pop_up_menu_of_a_title_is_made_and_removed_as_on_the_desktop(
    editor: ModuleType, sample_project: Project
) -> None:
    """Made, made again after the title has changed, and removed: the same menu each time, and one
    step of Undo for each. Removed again, it is no step.
    """
    doc = ProjectDocument(copy.deepcopy(sample_project))
    session = editor.Editor(copy.deepcopy(sample_project))
    film = sample_project.titles[0].id
    menus = [without_ids(menu) for menu in sample_project.menus]
    chapters = [Chapter(time_ms=time) for time in (0, 60_000, 120_000)]

    def same() -> list[Any]:
        assert popups(session.project) == popups(doc.project)
        assert [without_ids(menu) for menu in session.project.menus] == menus
        assert [without_ids(menu) for menu in doc.project.menus] == menus
        return popups(session.project)

    seen = [same()]
    assert seen == [[None, None]]
    ops.add_popup(doc, film)
    session.apply("create_popup", {"title_id": film})
    seen.append(same())
    doc.require_title(film).chapters = copy.deepcopy(chapters)  # outside the steps of both
    session.project.titles[0].chapters = copy.deepcopy(chapters)
    ops.add_popup(doc, film)
    session.apply("create_popup", {"title_id": film})
    seen.append(same())
    assert seen[1] != seen[2] and None not in (seen[1][0], seen[2][0])
    for _ in range(2):  # the second time, there is nothing left to remove
        ops.remove_popup(doc, film)
        session.apply("remove_popup", {"title_id": film})
    assert same() == seen[0]
    for expected in reversed(seen):
        doc.undo_stack.undo()
        session.undo()
        assert same() == expected


@pytest.mark.parametrize("name", ["duplicate", "front", "left", "navigation", "delete"])
def test_the_same_command_gives_the_same_pop_up_menu(
    editor: ModuleType, sample_project: Project, name: str
) -> None:
    """The commands of a menu, in the pop-up menu of a title."""
    title = sample_project.titles[0]
    popup = title.popup = standard_popup(sample_project, title)
    doc = ProjectDocument(copy.deepcopy(sample_project))
    session = editor.Editor(copy.deepcopy(sample_project))
    target = popup.buttons()[0].id
    command = {"front": ("reorder", {"mode": "front"}), "left": ("align", {"mode": "left"})}
    kind, options = command.get(name, (name, {}))
    on_desktop(doc, popup.id, [target], kind, options)
    on_phone(session, popup.id, [target], kind, options)
    assert popups(session.project) == popups(doc.project) != popups(sample_project)


def test_a_pop_up_menu_follows_the_size_of_the_disc_as_on_the_desktop(
    editor: ModuleType, sample_project: Project
) -> None:
    title = sample_project.titles[0]
    title.popup = standard_popup(sample_project, title)
    doc = ProjectDocument(copy.deepcopy(sample_project))
    session = editor.Editor(copy.deepcopy(sample_project))
    ops.set_video_format(doc, VideoFormat.HD_720)
    session.apply("set_disc", {"field": "video_format", "value": "720"})
    assert session.project == doc.project
    changed = session.project.titles[0].popup
    assert changed.size == (1280, 720) and without_ids(changed) != without_ids(title.popup)


def test_a_title_deleted_takes_its_pop_up_menu_with_it_as_on_the_desktop(
    editor: ModuleType, sample_project: Project
) -> None:
    title = sample_project.titles[0]
    title.popup = standard_popup(sample_project, title)
    doc = ProjectDocument(copy.deepcopy(sample_project))
    session = editor.Editor(copy.deepcopy(sample_project))
    ops.delete_title(doc, title.id)
    session.apply("delete_title", {"title_id": title.id})
    assert session.project == doc.project
    doc.undo_stack.undo()
    session.undo()
    assert session.project == doc.project == sample_project


# --------------------------------------------------------------------------- #
# The chapter menu of a title: made, updated and undone on the phone as on the desktop
# --------------------------------------------------------------------------- #
def test_the_chapter_menu_is_made_and_updated_on_the_phone_as_on_the_desktop(
    editor: ModuleType, bundled_fonts: Path
) -> None:
    names = ["Introduction", "A name too long for the button that has to hold it, really", "Fin"]
    title = film(13, names=names, first_ms=5_000, duration_ms=1_000_000)
    project = project_of(title)
    doc = ProjectDocument(copy.deepcopy(project))
    session = editor.Editor(copy.deepcopy(project))
    measure = liberation(bundled_fonts)

    # the pages: the same ones, with the same font to cut the labels
    generate_chapter_menu(doc, title.id, measure=measure)
    session.apply("generate_chapter_menu", {"title_id": title.id})
    assert anonymous(to_jsonable(session.project)) == anonymous(to_jsonable(doc.project))
    made = copy.deepcopy(session.project)

    # the chapters change: an update does the same to the pages
    ops.add_chapter(doc, title.id, 700_000)
    session.apply("add_chapter", {"title_id": title.id, "time": "00:11:40.000"})
    ops.delete_chapters(doc, title.id, [3])
    session.apply("delete_chapter", {"title_id": title.id, "index": 3})
    ops.update_chapter(doc, title.id, 1, name="Renamed")
    session.apply("edit_chapter", {"title_id": title.id, "index": 1, "name": "Renamed"})
    before = anonymous(to_jsonable(doc.project))
    assert before == anonymous(to_jsonable(session.project))
    update_chapter_menu(doc, title.id, measure=measure)
    session.apply("update_chapter_menu", {"title_id": title.id})
    assert before != anonymous(to_jsonable(doc.project))  # something was done
    assert anonymous(to_jsonable(session.project)) == anonymous(to_jsonable(doc.project))

    # and each is one step of the history, on the phone as on the computer
    session.undo()
    assert anonymous(to_jsonable(session.project)) == before
    session.undo()
    session.undo()
    session.undo()
    assert session.project == made


@pytest.mark.parametrize(
    "scenario",
    ["ready", "slot", "one chapter", "pages", "pages of a slot", "pages of one chapter", "no menu"],
)
def test_the_titles_screen_and_the_title_panel_offer_the_same_chapter_menu(
    editor: ModuleType, scenario: str
) -> None:
    title = film(1 if scenario == "one chapter" else 7, source=scenario != "slot")
    project = project_of(title)
    if scenario.startswith("pages"):
        pages_for(project, title)
        if scenario == "pages of a slot":
            title.source_path = None
        if scenario == "pages of one chapter":
            title.chapters = title.chapters[:1]
    if scenario == "no menu":
        project.menus.clear()
        project.top_menu_id = None
    [shown] = editor.Editor(project).state()["titles"]
    entry = chapter_menu_entry(project, title.id)

    assert entry is not None
    assert shown["chapter_menu_pages"] == len(pages_of(project, title.id))
    assert (shown["chapter_menu_pages"] > 0) is entry.updating
    if scenario == "no menu":
        # only the desktop makes pages that are the disc's menu, which need no menu
        assert entry.enabled
        assert "aucun menu" in shown["chapter_menu_reason"]
        return
    assert shown["chapter_menu_reason"] == (entry.reason or "")
    assert (shown["chapter_menu_reason"] == "") is entry.enabled


# --------------------------------------------------------------------------- #
# A slideshow of photos, made on the computer
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("change", ["name", "video"])
def test_a_slideshow_changed_on_the_phone_is_as_on_the_desktop(
    qapp: QApplication,
    editor: ModuleType,
    sample_project: Project,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    change: str,
) -> None:
    computer = ProjectDocument(sample_project)
    title_id = ops.add_slideshow(computer, [tmp_path / "a.jpg", tmp_path / "b.jpg"], "Été")
    phone = editor.Editor(copy.deepcopy(computer.project))
    if change == "name":  # the one thing that the phone changes of its photos
        ops.update_chapter(computer, title_id, 1, name="Le port")
        phone.apply("edit_chapter", {"title_id": title_id, "index": 1, "name": "Le port"})
    else:  # a video in its place, once confirmed
        video = VideoStreamInfo(index=0, codec="h264", width=1920, height=1080)
        monkeypatch.setattr(
            media_import,
            "probe_media",
            lambda path: MediaInfo(path=path, duration_ms=60_000, video=video),
        )
        film = tmp_path / "film.mp4"
        film.write_bytes(b"film")
        ops.assign_video(computer, title_id, media_import.analyze(film))
        phone.apply("assign_video", {"title_id": title_id, "path": film.as_posix()})
    assert phone.project.get_title(title_id) == computer.project.get_title(title_id)
