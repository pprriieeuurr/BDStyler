"""The editor of the Android application (``bdstyler_android.editor``) changes a menu as the
desktop editor (``bdstyler.gui.operations``) does: the same new elements, the same result of the
same commands, apart from the identifiers drawn at random.
"""

from __future__ import annotations

import copy
import dataclasses
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest
from PySide6.QtWidgets import QApplication

from bdstyler import i18n
from bdstyler.core.disc_choices import (
    DISC_SETTINGS,
    DISC_TOGGLES,
    NORMALIZE_LOUDNESS,
    SUBTITLE_BOX,
    field_heading,
)
from bdstyler.core.disc_start import title_start
from bdstyler.core.subtitle_look import font_note
from bdstyler.gui import operations as ops
from bdstyler.gui.commands import SetFieldCommand
from bdstyler.gui.disc_combos import RateChoice
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.loudness_box import LoudnessBox
from bdstyler.gui.subtitle_track_box import SubtitleTrackBox
from bdstyler.gui.title_panel import TitlePanel
from bdstyler.gui.toggle_box import ToggleBox
from bdstyler.models import (
    FPS_23_976,
    FPS_25,
    Action,
    ActionKind,
    Deinterlace,
    DiscSettings,
    ElementKind,
    Guide,
    GuideOrientation,
    MediaInfo,
    Menu,
    MenuElement,
    Project,
    ShapeKind,
    SubtitleColor,
    SubtitleSize,
    SubtitleStreamInfo,
    SubtitleTrack,
    VideoFormat,
    VideoStreamInfo,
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
