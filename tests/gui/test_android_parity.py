"""The editor of the Android application (``bdstyler_android.editor``) changes a menu as the
desktop editor (``bdstyler.gui.operations``) does: the same new elements, the same result of the
same commands, apart from the identifiers drawn at random.
"""

from __future__ import annotations

import copy
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest
from PySide6.QtWidgets import QApplication

from bdstyler import i18n
from bdstyler.core.disc_choices import DISC_SETTINGS, DISC_TOGGLES, NORMALIZE_LOUDNESS
from bdstyler.core.disc_start import title_start
from bdstyler.gui import operations as ops
from bdstyler.gui.commands import SetFieldCommand
from bdstyler.gui.disc_combos import RateChoice
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.loudness_box import LoudnessBox
from bdstyler.gui.title_panel import TitlePanel
from bdstyler.models import (
    FPS_23_976,
    FPS_25,
    Action,
    ActionKind,
    Deinterlace,
    ElementKind,
    Guide,
    GuideOrientation,
    Menu,
    MenuElement,
    Project,
    ShapeKind,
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
