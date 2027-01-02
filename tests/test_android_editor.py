"""The editor of the Android application (``android/``: ``bdstyler_android.editor``): the
project file of the desktop application, read, changed and written back without Qt.
"""

from __future__ import annotations

import ast
import copy
import json
from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any

import pytest

from bdstyler import i18n
from bdstyler.bdmv.plan import compile_project, forced_copy_hint
from bdstyler.core import media_import
from bdstyler.core.audio_choices import AUDIO_MODE_OPTIONS
from bdstyler.core.disc_choices import (
    AC3_BIT_RATE,
    DISC_TYPE,
    FRAME_RATE,
    NORMALIZE_LOUDNESS,
    SUBTITLE_BOX,
    SUBTITLE_COLOR,
    SUBTITLE_MARGIN,
    SUBTITLE_OUTLINE,
    SUBTITLE_SIZE,
    VIDEO_QUALITY,
)
from bdstyler.core.palette import color_uses
from bdstyler.core.pipeline import Outcome
from bdstyler.core.project_io import (
    ProjectFormatError,
    load_project,
    project_to_dict,
    save_project,
)
from bdstyler.core.slots import automatic_moments
from bdstyler.core.standard_popup import standard_titles
from bdstyler.core.templates import build_template, templates
from bdstyler.core.video_choices import DEINTERLACE_OPTIONS
from bdstyler.core.video_format import apply_video_format
from bdstyler.encoders.ffprobe import MenuVideo, ProbeError
from bdstyler.gui import operations as ops
from bdstyler.gui.document import ProjectDocument
from bdstyler.i18n import parse_po, tr
from bdstyler.models import (
    FPS_25,
    FPS_50,
    FPS_59_94,
    Ac3BitRate,
    Action,
    ActionKind,
    AudioMode,
    AudioStreamInfo,
    Background,
    BackgroundKind,
    Button,
    ButtonState,
    Deinterlace,
    Direction,
    EncodingMode,
    FieldOrder,
    FitMode,
    FrameRate,
    Guide,
    GuideOrientation,
    ImageElement,
    MediaInfo,
    Menu,
    MenuResolution,
    Project,
    Rect,
    ScanType,
    ShapeElement,
    ShapeKind,
    SourceChapter,
    SubtitleStreamInfo,
    SubtitleTrack,
    TextAlign,
    TextElement,
    TrackSelection,
    VideoFormat,
    VideoStreamInfo,
    normalize_color,
)

ANDROID_PYTHON = Path(__file__).resolve().parents[1] / "android" / "app" / "src" / "main" / "python"


@pytest.fixture
def editor(monkeypatch: pytest.MonkeyPatch) -> Iterator[ModuleType]:
    monkeypatch.syspath_prepend(str(ANDROID_PYTHON))
    from bdstyler_android import editor

    monkeypatch.setattr(editor.Editor, "clipboard", (b"", {}))  # kept by the class
    yield editor


def probe(path: Path) -> MediaInfo:
    """What ffprobe says of the videos of these tests."""
    return MediaInfo(
        path=path,
        container="matroska,webm",
        duration_ms=600_000,
        video=VideoStreamInfo(index=0, codec="h264", width=1920, height=1080),
        audio=[
            AudioStreamInfo(index=1, codec="ac3", channels=6, language="fre"),
            AudioStreamInfo(index=2, codec="ac3", channels=2, language="eng"),
        ],
        subtitles=[SubtitleStreamInfo(index=3, codec="subrip", language="fre")],
        chapters=[SourceChapter(time_ms=0, title="Début"), SourceChapter(time_ms=300_000)],
    )


@pytest.fixture
def ffprobe(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(media_import, "probe_media", probe)
    monkeypatch.setattr(media_import, "probe_sound", probe)
    monkeypatch.setattr(media_import, "probe_menu_video", lambda _: MenuVideo(0, 8.0))


def touch(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"x")
    return path


def read(file: Path) -> dict[str, Any]:
    return json.loads(file.read_text(encoding="utf-8"))


def disc(folder: Path, project: Project) -> Path:
    """``project`` saved by the desktop application in ``folder``, with the files it cites."""
    for title in project.titles:
        if title.source_path is not None and not title.source_path.is_absolute():
            touch(folder / title.source_path)
    for menu in project.menus:
        for element in menu.elements:
            if isinstance(element, ImageElement) and element.path is not None:
                touch(folder / element.path)
    file = folder / "disc.bdstyler"
    save_project(project, file)
    return file


def opened(editor: ModuleType, file: Path, folder: Path | None, **places: Any) -> Any:
    return editor.Editor.open(
        file, file_name=file.name, uri="content://disc", folder=folder, **places
    )


# --------------------------------------------------------------------------- #
# The file
# --------------------------------------------------------------------------- #
def test_a_file_saved_back_where_it_was_is_the_same_file(
    editor: ModuleType, tmp_path: Path, sample_project: Project
) -> None:
    file = disc(tmp_path / "disc", sample_project)
    session = opened(editor, file, file.parent)

    state = session.state()
    assert state["dirty"] is False and state["can_undo"] is False
    assert state["missing"] == []
    assert state["titles"][0]["path"] == (file.parent / "films/demo.mkv").as_posix()

    copy = tmp_path / "out.bdstyler"
    session.export(copy, file.parent)
    assert copy.read_bytes() == file.read_bytes()


def test_a_project_of_a_computer_keeps_its_paths_on_the_phone(
    editor: ModuleType, tmp_path: Path
) -> None:
    project = build_template("movie")
    project.titles[0].source_path = Path("C:/Users/someone/Videos/Summer/film.mkv")
    project.menus[0].background.kind = BackgroundKind.IMAGE
    project.menus[0].background.image_path = Path("pictures/back.png")
    data = json.loads(json.dumps(project_to_dict(project)))
    data["saved_in"] = "C:/Users/someone/Discs"
    phone = tmp_path / "phone" / "Download"
    phone.mkdir(parents=True)
    file = phone / "summer.bdstyler"
    file.write_text(json.dumps(data), encoding="utf-8")
    links = tmp_path / "links.json"

    session = opened(editor, file, phone, links=links)
    missing = {entry["name"]: entry for entry in session.state()["missing"]}
    assert set(missing) == {"film.mkv", "back.png"}
    assert missing["film.mkv"]["written"] == "C:/Users/someone/Videos/Summer/film.mkv"
    assert missing["film.mkv"]["kind"] == "video"
    assert missing["back.png"]["kind"] == "image"

    elsewhere = touch(tmp_path / "phone" / "DCIM" / "Winter" / "film.mkv")
    found = touch(tmp_path / "phone" / "Movies" / "Summer" / "FILM.mkv")
    candidates = [elsewhere.as_posix(), found.as_posix()]
    assert session.apply("find_files", {"candidates": candidates}) == 1
    state = session.state()
    assert state["titles"][0]["path"] == found.as_posix()  # the folder of the same name
    assert [entry["name"] for entry in state["missing"]] == ["back.png"]

    out = tmp_path / "out.bdstyler"
    session.export(out, phone)
    written = read(out)
    assert written["saved_in"] == "C:/Users/someone/Discs"
    title = written["project"]["titles"][0]
    assert title["source_path"] == "C:/Users/someone/Videos/Summer/film.mkv"
    background = written["project"]["menus"][0]["background"]
    assert background["image_path"] == "pictures/back.png"

    # Opened again, the video is found where it was last time.
    again = opened(editor, file, phone, links=links)
    assert again.state()["titles"][0]["path"] == found.as_posix()


def test_a_file_chosen_under_another_name_takes_the_place_of_the_old_one(
    editor: ModuleType, tmp_path: Path, sample_project: Project
) -> None:
    file = disc(tmp_path / "disc", sample_project)
    (file.parent / "films/demo.mkv").unlink()
    session = opened(editor, file, file.parent)
    [entry] = session.state()["missing"]
    other = touch(file.parent / "films" / "other.mkv")

    session.apply("relink", {"old": entry["path"], "new": other.as_posix()})
    assert session.state()["missing"] == []
    out = tmp_path / "out.bdstyler"
    session.export(out, file.parent)
    assert read(out)["project"]["titles"][0]["source_path"] == "films/other.mkv"


def test_saved_elsewhere_the_paths_are_those_of_the_new_folder(
    editor: ModuleType, tmp_path: Path, sample_project: Project
) -> None:
    absolute = Path("D:/Videos/bonus.mp4")
    sample_project.titles[1].source_path = absolute
    file = disc(tmp_path / "disc", sample_project)
    session = opened(editor, file, file.parent)
    session.apply("set_name", {"name": "Copy"})

    there = tmp_path / "backup"
    there.mkdir()
    out = there / "copy.bdstyler"
    session.export(out, there)
    session.saved("copy.bdstyler", there, "content://copy")
    written = read(out)
    assert written["saved_in"] == there.as_posix()
    film = (file.parent / "films/demo.mkv").as_posix()
    assert written["project"]["titles"][0]["source_path"] == film
    assert written["project"]["titles"][1]["source_path"] == absolute.as_posix()
    assert session.dirty is False
    # What the desktop reads there is the project of the editor.
    assert load_project(out).titles[0].source_path == file.parent / "films/demo.mkv"
    again = tmp_path / "again.bdstyler"
    session.export(again, there)
    assert again.read_bytes() == out.read_bytes()


def test_without_the_folder_of_the_file_the_paths_stay_as_written(
    editor: ModuleType, tmp_path: Path, sample_project: Project
) -> None:
    file = disc(tmp_path / "disc", sample_project)
    session = opened(editor, file, None)
    assert {entry["name"] for entry in session.state()["missing"]} == {
        "demo.mkv",
        "bonus.mp4",
        "logo.png",
    }
    out = tmp_path / "out.bdstyler"
    session.export(out, None)
    assert read(out)["project"] == read(file)["project"]


@pytest.mark.parametrize(
    "content", [b"not JSON", b'{"format": "something else"}', b"[" * 100_000, b"\xff\xfe"]
)
def test_what_is_not_a_project_is_refused(
    editor: ModuleType, tmp_path: Path, content: bytes
) -> None:
    file = tmp_path / "broken.bdstyler"
    file.write_bytes(content)
    with pytest.raises(ProjectFormatError):
        opened(editor, file, tmp_path)


# --------------------------------------------------------------------------- #
# Undo, recovery
# --------------------------------------------------------------------------- #
def first(menu: dict[str, Any], kind: str) -> dict[str, Any]:
    return next(element for element in menu["elements"] if element["kind"] == kind)


def test_a_text_typed_is_undone_in_one_step(editor: ModuleType) -> None:
    session = editor.Editor.new("movie")
    menu = session.state()["menus"][0]
    text = first(menu, "text")
    where = {"menu_id": menu["id"], "element_id": text["id"], "field": "text"}
    for typed in ("N", "No", "Noël"):
        session.apply("set_element", {**where, "value": typed}, merge="text")
    assert session.dirty and session.state()["can_undo"]

    session.undo()
    assert first(session.state()["menus"][0], "text")["text"] == text["text"]
    assert session.dirty is False  # as it was
    assert session.state()["can_undo"] is False and session.state()["can_redo"]
    session.redo()
    assert first(session.state()["menus"][0], "text")["text"] == "Noël"
    assert session.dirty


def test_a_video_renamed_renames_the_texts_that_show_it(editor: ModuleType) -> None:
    session = editor.Editor.new("movie")
    film, menu = session.project.titles[0], session.project.menus[0]
    heading = next(e for e in menu.elements if getattr(e, "name_title_id", None) == film.id)
    made = heading.text

    def shown() -> TextElement:
        element = session.project.menus[0].get_element(heading.id)
        assert isinstance(element, TextElement)
        return element

    session.apply("set_title", {"title_id": film.id, "field": "name", "value": "Le Voyage"})
    assert shown().text == "Le Voyage"
    session.undo()
    assert shown().text == made
    session.redo()

    where = {"menu_id": menu.id, "element_id": heading.id, "field": "text"}
    session.apply("set_element", {**where, "value": "Le Voyage"})  # the same text stays linked
    assert shown().name_title_id == film.id
    session.apply("set_element", {**where, "value": "Autre"})
    assert (shown().text, shown().name_title_id) == ("Autre", None)


def test_a_change_refused_or_that_changes_nothing_adds_no_step(editor: ModuleType) -> None:
    session = editor.Editor.new("movie")
    menu = session.state()["menus"][0]
    text = first(menu, "text")
    where = {"menu_id": menu["id"], "element_id": text["id"]}
    session.apply("set_name", {"name": session.project.name})
    with pytest.raises(ValueError):
        session.apply("set_element", {**where, "field": "font.size", "value": 100_000})
    with pytest.raises(editor.EditError):
        session.apply("set_element", {**where, "field": "id", "value": "mine"})
    with pytest.raises(editor.EditError):
        session.apply("no_such_operation", {})
    with pytest.raises(KeyError):
        session.apply("delete_elements", {"menu_id": menu["id"], "element_ids": ["nowhere"]})
    assert session.state()["menus"][0] == menu
    assert session.dirty is False and session.state()["can_undo"] is False


def test_only_the_last_steps_can_be_undone(editor: ModuleType, monkeypatch: Any) -> None:
    monkeypatch.setattr(editor, "UNDO_LIMIT", 3)
    session = editor.Editor.new("blank")
    for number in range(5):
        session.apply("set_name", {"name": f"Disc {number}"})
    for _ in range(5):
        session.undo()
    assert session.project.name == "Disc 1"


def test_unsaved_changes_come_back_after_a_stop(
    editor: ModuleType, tmp_path: Path, sample_project: Project
) -> None:
    file = disc(tmp_path / "disc", sample_project)
    recovery = tmp_path / "recovery"
    session = opened(editor, file, file.parent, recovery=recovery)
    assert editor.recoverable(recovery) == []
    session.apply("set_name", {"name": "Unsaved"})
    [kept] = editor.recoverable(recovery)
    assert kept["session"] == session.session and kept["name"] == "disc.bdstyler"

    back = editor.Editor.restore(recovery, session.session)
    assert back.dirty and back.project.name == "Unsaved"
    assert (back.uri, back.folder) == ("content://disc", file.parent)
    expected, restored = tmp_path / "expected.bdstyler", tmp_path / "restored.bdstyler"
    session.export(expected, file.parent)
    back.export(restored, file.parent)
    assert restored.read_bytes() == expected.read_bytes()

    back.saved("disc.bdstyler", file.parent, "content://disc")
    assert editor.recoverable(recovery) == []
    back.apply("set_name", {"name": "Again"})
    back.undo()  # as saved: nothing to recover
    assert editor.recoverable(recovery) == []
    back.redo()
    back.close()
    assert editor.recoverable(recovery) == []


def test_damaged_recovery_copies_are_left_aside(editor: ModuleType, tmp_path: Path) -> None:
    (tmp_path / "a.json").write_text("{", encoding="utf-8")
    (tmp_path / "b.json").write_text('{"format": "other"}', encoding="utf-8")
    assert editor.recoverable(tmp_path) == []
    with pytest.raises(ProjectFormatError):
        editor.Editor.restore(tmp_path, "a")


# --------------------------------------------------------------------------- #
# Menus and elements
# --------------------------------------------------------------------------- #
def added(session: Any, menu_id: str, **arguments: Any) -> str:
    return session.apply("add_element", {"menu_id": menu_id, **arguments})["element_id"]


def element_of(session: Any, menu_id: str, element_id: str) -> dict[str, Any]:
    menu = next(menu for menu in session.state()["menus"] if menu["id"] == menu_id)
    return next(element for element in menu["elements"] if element["id"] == element_id)


def test_new_elements_come_to_the_middle_and_in_front(editor: ModuleType) -> None:
    session = editor.Editor.new("blank")
    menu_id = session.state()["menus"][0]["id"]
    text = added(session, menu_id, kind="text")
    button = added(session, menu_id, kind="button")
    image = added(session, menu_id, kind="image", path="a.png", width=4000, height=1000)
    shapes = [added(session, menu_id, kind="shape", shape=shape.value) for shape in ShapeKind]
    elements = session.state()["menus"][0]["elements"]
    assert [element["id"] for element in elements] == [text, button, image, *shapes]
    assert element_of(session, menu_id, button)["label"] == "Bouton 1"
    picture = element_of(session, menu_id, image)
    assert (picture["width"], picture["height"]) == (960, 240)  # half the menu at most
    for element in elements:
        assert abs(element["x"] + element["width"] / 2 - 960) <= 24 * len(elements)
        assert element["x"] >= 0 and element["x"] + element["width"] <= 1920


def test_two_elements_added_alike_do_not_hide_each_other(editor: ModuleType) -> None:
    session = editor.Editor.new("blank")
    menu_id = session.state()["menus"][0]["id"]
    one = element_of(session, menu_id, added(session, menu_id, kind="text"))
    two = element_of(session, menu_id, added(session, menu_id, kind="text"))
    assert (two["x"], two["y"]) == (one["x"] + 24, one["y"] + 24)


def test_deleting_and_duplicating_a_button(editor: ModuleType, sample_project: Project) -> None:
    session = editor.Editor(sample_project)
    menu_id = sample_project.menus[0].id
    session.apply("delete_elements", {"menu_id": menu_id, "element_ids": ["btn-play"]})
    menu = session.state()["menus"][0]
    assert menu["default_button_id"] is None
    scenes = element_of(session, menu_id, "btn-scenes")
    assert scenes["navigation"]["up"] is None and scenes["navigation"]["down"] == "btn-extras"

    where = {"menu_id": menu_id, "element_ids": ["btn-scenes"]}
    [made] = session.apply("duplicate_elements", where)["element_ids"]
    clone = element_of(session, menu_id, made)
    assert (clone["x"], clone["y"]) == (scenes["x"] + 24, scenes["y"] + 24)
    assert clone["label"] == scenes["label"] and clone["actions"] == scenes["actions"]
    assert clone["navigation"] == dict.fromkeys(("up", "down", "left", "right"))


@pytest.mark.parametrize(
    ("mode", "expected"),
    [("front", "acdb"), ("back", "bacd"), ("forward", "acbd"), ("backward", "bacd")],
)
def test_the_stacking_order(editor: ModuleType, mode: str, expected: str) -> None:
    project = Project.new("Order")
    project.menus[0].elements = [TextElement(id=name, text=name) for name in "abcd"]
    session = editor.Editor(project)
    menu_id = project.menus[0].id
    session.apply("reorder_elements", {"menu_id": menu_id, "element_ids": ["b"], "mode": mode})
    assert "".join(element.id for element in session.project.menus[0].elements) == expected


def test_moving_resizing_and_aligning(editor: ModuleType) -> None:
    project = Project.new("Place")
    shape = ShapeElement(id="s", rect=Rect(10, 20, 200, 100))
    locked = ShapeElement(id="l", rect=Rect(10, 20, 200, 100), locked=True)
    project.menus[0].elements = [shape, locked]
    session = editor.Editor(project)
    menu_id = project.menus[0].id

    def rect(element_id: str) -> tuple[int, ...]:
        element = element_of(session, menu_id, element_id)
        return element["x"], element["y"], element["width"], element["height"]

    move = {"menu_id": menu_id, "x": 1900, "y": -50, "width": 5000, "height": 0}
    session.apply("set_rect", {**move, "element_id": "s"})
    assert rect("s") == (0, 0, 1920, 1)
    session.apply("set_rect", {**move, "element_id": "l"})
    session.apply("align_elements", {"menu_id": menu_id, "element_ids": ["l"], "mode": "right"})
    assert rect("l") == (10, 20, 200, 100)  # locked: it stays
    session.apply("set_rect", {**move, "element_id": "s", "x": 0, "width": 300, "height": 200})
    session.apply("align_elements", {"menu_id": menu_id, "element_ids": ["s"], "mode": "right"})
    session.apply("align_elements", {"menu_id": menu_id, "element_ids": ["s"], "mode": "vcenter"})
    assert rect("s") == (1620, 440, 300, 200)


def test_every_field_of_every_kind_of_element(editor: ModuleType, tmp_path: Path) -> None:
    session = editor.Editor.new("blank")
    menu_id = session.state()["menus"][0]["id"]
    text, image, shape, button = (
        added(session, menu_id, kind=kind) for kind in ("text", "image", "shape", "button")
    )

    def change(element_id: str, field: str, value: Any) -> dict[str, Any]:
        where = {"menu_id": menu_id, "element_id": element_id, "field": field, "value": value}
        session.apply("set_element", where)
        return element_of(session, menu_id, element_id)

    assert change(text, "name", "Title")["summary"] == "Title"
    assert change(text, "visible", False)["visible"] is False
    assert change(text, "locked", True)["locked"] is True
    assert change(text, "text", "A\nB")["text"] == "A\nB"
    assert change(text, "font.size", 72)["font"]["size"] == 72
    assert change(text, "font.bold", False)["font"]["bold"] is False
    assert change(text, "font.italic", True)["font"]["italic"] is True
    assert change(text, "color", "#ff0000")["color"] == "#FF0000FF"
    assert change(text, "align", "right")["align"] == "right"
    picture = touch(tmp_path / "p.png").as_posix()
    assert change(image, "path", picture)["path"] == picture
    assert change(image, "fit", "contain")["fit"] == "contain"
    assert change(image, "path", "")["missing"] is True
    assert change(shape, "shape", "star")["shape"] == "star"
    assert change(shape, "fill", "#11223344")["fill"] == "#11223344"
    assert change(shape, "stroke_color", "#000000")["stroke_color"] == "#000000FF"
    assert change(shape, "stroke_width", 4)["stroke_width"] == 4
    assert change(shape, "corner_radius", 12)["corner_radius"] == 12
    assert change(shape, "rotation", 90)["rotation"] == 90
    assert change(shape, "rotation", 217)["rotation"] == 217  # by any angle
    assert change(button, "label", "Play")["label"] == "Play"
    assert change(button, "font.size", 30)["font"]["size"] == 30
    assert change(button, "style.corner_radius", 7)["style"]["corner_radius"] == 7
    for state in ButtonState:
        for field, value in (
            ("fill", "#102030"),
            ("border_color", "#405060"),
            ("border_width", 3),
            ("text_color", "#708090"),
        ):
            changed = change(button, f"style.{state.value}.{field}", value)
            expected = value if isinstance(value, int) else normalize_color(value)
            assert changed["style"][state.value][field] == expected
    assert change(button, "thumbnail_time", "00:01:02.500")["thumbnail_time"] == "00:01:02.500"
    assert change(button, "thumbnail_title_id", "x")["thumbnail_title_id"] == "x"
    assert change(button, "thumbnail_title_id", "")["thumbnail_title_id"] is None

    effects = [
        (text, "outline_color", "#00ff00", "#00FF00FF"),
        (text, "outline_width", 50, 50),
        (text, "shadow", True, True),
        (text, "shadow_color", "#10203040", "#10203040"),
        (text, "shadow_dx", -200, -200),
        (text, "shadow_dy", 30, 30),
        (text, "shadow_blur", 0, 0),
        (image, "opacity", 40, 40),
        (shape, "gradient", True, True),
        (shape, "gradient_color", "#ffffff", "#FFFFFFFF"),
        (shape, "gradient_angle", 359, 359),
        (shape, "shadow", True, True),
        (shape, "shadow_color", "#000000", "#000000FF"),
        (shape, "shadow_dx", 12, 12),
        (shape, "shadow_dy", -200, -200),
        (shape, "shadow_blur", 50, 50),
    ]
    for element_id, field, value, shown in effects:
        before = element_of(session, menu_id, element_id)
        assert before[field] != shown
        after = change(element_id, field, value)
        assert after == {**before, field: shown}  # nothing else of what the phone shows
        session.undo()
        assert element_of(session, menu_id, element_id) == before
        session.redo()
        assert element_of(session, menu_id, element_id) == after


@pytest.mark.parametrize(
    ("kind", "field", "value"),
    [
        ("text", "outline_width", 101),
        ("text", "outline_width", -1),
        ("text", "outline_color", "green"),
        ("text", "shadow_dx", 501),
        ("text", "shadow_dy", -501),
        ("text", "shadow_blur", 101),
        ("text", "shadow_color", "#12"),
        ("text", "gradient", True),  # of a shape
        ("image", "opacity", 101),
        ("image", "opacity", -1),
        ("image", "shadow", True),  # an image has none
        ("shape", "rotation", 360),
        ("shape", "rotation", -90),
        ("shape", "gradient_angle", 360),
        ("shape", "gradient_color", ""),
        ("shape", "shadow_dx", -501),
        ("shape", "shadow_blur", -1),
        ("shape", "outline_width", 4),  # of a text
        ("shape", "opacity", 50),  # of an image
        ("button", "shadow", True),  # of the label of a button: under style.text_
        ("button", "rotation", 90),
        ("button", "style.text_outline_width", 101),
        ("button", "style.text_outline_color", "green"),
        ("button", "style.text_shadow_dx", 501),
        ("button", "style.text_shadow_blur", -1),
    ],
)
def test_an_effect_that_the_model_does_not_take_is_refused(
    editor: ModuleType, kind: str, field: str, value: Any
) -> None:
    session = editor.Editor.new("blank")
    menu_id = session.state()["menus"][0]["id"]
    element = added(session, menu_id, kind=kind)
    before = session.state()
    where = {"menu_id": menu_id, "element_id": element, "field": field, "value": value}
    with pytest.raises(ValueError):
        session.apply("set_element", where)
    assert session.state() == before
    session.undo()  # the element added: the refusal left no step of its own
    assert session.state()["menus"][0]["elements"] == []
    assert session.state()["can_undo"] is False


def test_the_outline_and_the_shadow_of_the_label_of_a_button(editor: ModuleType) -> None:
    session = editor.Editor.new("blank")
    menu_id = session.state()["menus"][0]["id"]
    button = added(session, menu_id, kind="button")
    for field, value, shown in [
        ("text_outline_color", "#00ff00", "#00FF00FF"),
        ("text_outline_width", 50, 50),
        ("text_shadow", True, True),
        ("text_shadow_color", "#10203040", "#10203040"),
        ("text_shadow_dx", -200, -200),
        ("text_shadow_dy", 30, 30),
        ("text_shadow_blur", 0, 0),
    ]:
        before = element_of(session, menu_id, button)
        assert before["style"][field] != shown
        where = {"menu_id": menu_id, "element_id": button, "field": f"style.{field}"}
        session.apply("set_element", {**where, "value": value})
        after = element_of(session, menu_id, button)
        assert after == {**before, "style": {**before["style"], field: shown}}
        session.undo()
        assert element_of(session, menu_id, button) == before
        session.redo()
        assert element_of(session, menu_id, button) == after


# --------------------------------------------------------------------------- #
# A shape turned: the box that the phone handles
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("rotation", [90, 270])
def test_a_shape_turned_a_quarter_turn_is_handled_by_the_box_it_fills(
    editor: ModuleType, rotation: int
) -> None:
    """Lying, the arrow is 301 wide and 100 high; turned, it stands in a box 100 wide and 301
    high about the same centre: the one that the phone shows, moves and resizes.
    """
    project = Project.new("Turned")
    lying = Rect(100, 200, 301, 100)
    arrow = ShapeElement(id="a", shape=ShapeKind.ARROW, rect=lying, rotation=rotation)
    locked = ShapeElement(id="l", shape=ShapeKind.ARROW, rect=lying, rotation=rotation, locked=True)
    project.menus[0].elements = [arrow, locked]
    session = editor.Editor(project)
    menu = project.menus[0]

    def box(element_id: str = "a") -> tuple[int, ...]:
        element = element_of(session, menu.id, element_id)
        return element["x"], element["y"], element["width"], element["height"]

    def place(x: int, y: int, width: int, height: int, element_id: str = "a") -> None:
        where = {"menu_id": menu.id, "element_id": element_id}
        session.apply("set_rect", {**where, "x": x, "y": y, "width": width, "height": height})

    def rect() -> Rect:
        found = session.project.menus[0].get_element("a")
        assert found is not None
        return found.rect

    standing = (200, 99, 100, 301)
    assert box() == standing

    place(*standing)  # what the state says, given back: nothing moves
    assert rect() == lying and session.state()["can_undo"] is False

    place(500, 300, 120, 400)
    assert box() == (500, 300, 120, 400)
    assert rect() == Rect(360, 440, 400, 120)
    session.undo()
    assert rect() == lying and box() == standing
    session.redo()

    place(1900, -50, 120, 400)  # pushed out by a corner of the menu: it stays inside
    assert box() == (1800, 0, 120, 400)
    place(-30, 900, 5000, 400)  # larger than the menu: cut, then kept inside
    assert box() == (0, 680, 1920, 400)
    assert rect() == Rect(760, -80, 400, 1920)  # only the box it fills is inside
    place(-30, 900, 120, 400)
    assert box() == (0, 680, 120, 400)

    for mode, aligned in (
        ("right", (1800, 680, 120, 400)),
        ("top", (1800, 0, 120, 400)),
        ("hcenter", (900, 0, 120, 400)),
        ("vcenter", (900, 340, 120, 400)),
        ("left", (0, 340, 120, 400)),
        ("bottom", (0, 680, 120, 400)),
    ):
        session.apply("align_elements", {"menu_id": menu.id, "element_ids": ["a"], "mode": mode})
        assert box() == aligned, mode

    place(1790, 670, 120, 400)
    copy = session.apply("duplicate_elements", {"menu_id": menu.id, "element_ids": ["a"]})
    assert box(copy["element_ids"][0]) == (1800, 680, 120, 400)  # 24 further, but inside
    assert box() == (1790, 670, 120, 400)

    place(500, 300, 120, 400, element_id="l")
    session.apply("align_elements", {"menu_id": menu.id, "element_ids": ["l"], "mode": "left"})
    assert box("l") == standing  # locked: it stays


def test_a_move_of_a_turned_shape_that_is_longer_than_the_menu_keeps_its_size(
    editor: ModuleType,
) -> None:
    """A band across the menu, turned a quarter turn, stands taller than the menu: the phone
    shows it from 850 pixels above the top. Dragged 10 pixels to the right, it is given the box
    that the state says, moved: a move, which brings it down to the top and keeps its length, as
    on the desktop. A side that is given another length is cut to the menu, or to the length
    that it had when that is longer: one step of − leaves the band 1910 high, as on the desktop.
    """
    project = Project.new("Standing")
    project.menus[0].elements = [ShapeElement(id="b", rect=Rect(0, 0, 1920, 220), rotation=90)]
    session = editor.Editor(project)
    menu_id = project.menus[0].id
    where = {"menu_id": menu_id, "element_id": "b"}

    def box() -> tuple[int, ...]:
        element = element_of(session, menu_id, "b")
        return element["x"], element["y"], element["width"], element["height"]

    def rect() -> Rect:
        found = session.project.menus[0].get_element("b")
        assert found is not None
        return found.rect

    assert box() == (850, -850, 220, 1920)
    session.apply("set_rect", {**where, "x": 860, "y": 0, "width": 220, "height": 1920})
    assert box() == (860, 0, 220, 1920)
    assert rect() == Rect(10, 850, 1920, 220)

    session.apply("set_rect", {**where, "x": 860, "y": 0, "width": 220, "height": 1920})
    session.undo()  # given back, the box moved nothing: the drag is the only step
    assert box() == (850, -850, 220, 1920) and session.state()["can_undo"] is False
    session.redo()

    session.apply("set_rect", {**where, "x": 400, "y": 0, "width": 220, "height": 1920})
    assert box() == (400, 0, 220, 1920)  # X typed in the properties: a move as well
    session.apply("set_rect", {**where, "x": 400, "y": 0, "width": 220, "height": 1910})
    assert box() == (400, 0, 220, 1910)  # a size asked: no taller than it was
    assert rect() == Rect(-445, 845, 1910, 220)  # lying about the same middle
    session.apply("set_rect", {**where, "x": 400, "y": 0, "width": 220, "height": 1930})
    assert box() == (400, 0, 220, 1910)  # nor taller than that


#: A band across the menu that stands, turned a quarter turn: 1920 pixels high in a menu of 1080.
STANDING = ShapeElement(id="b", rect=Rect(10, 850, 1920, 220), rotation=90)
#: A band wider than the menu, as only a project file written by hand holds one (the place fields
#: of the computer make a shape as wide as the menu at most).
WIDER = ShapeElement(id="b", rect=Rect(0, 400, 2400, 200))
#: A band across the middle of the menu, turned a quarter turn where it lies: it stands from 420
#: pixels above the menu to 420 pixels below it.
TURNED = ShapeElement(id="b", rect=Rect(0, 430, 1920, 220), rotation=90)
#: The band across the top of the menu, turned a quarter turn: 1920 pixels high from 850 above the
#: menu, it leaves the bottom 10 pixels of the menu uncovered.
TOP_BAND = ShapeElement(id="b", rect=Rect(0, 0, 1920, 220), rotation=90)
#: The band across the bottom of the menu, turned the other way: it stands from 10 pixels below
#: the top of the menu to 850 pixels below the menu.
BOTTOM_BAND = ShapeElement(id="b", rect=Rect(0, 860, 1920, 220), rotation=270)


@pytest.mark.parametrize(
    ("band", "shown", "typed", "sized", "held"),
    [
        (STANDING, (860, 0, 220, 1920), {"width": 300}, (860, 0, 300, 1920), (50, 810, 1920, 300)),
        (STANDING, (860, 0, 220, 1920), {"width": 5000}, (0, 0, 1920, 1920), (0, 0, 1920, 1920)),
        (
            STANDING,
            (860, 0, 220, 1920),
            {"height": 1000},
            (860, 0, 220, 1000),
            (470, 390, 1000, 220),
        ),
        (
            STANDING,
            (860, 0, 220, 1920),
            {"height": 1910},
            (860, 0, 220, 1910),
            (15, 845, 1910, 220),
        ),
        (
            STANDING,
            (860, 0, 220, 1920),
            {"height": 1930},
            (860, 0, 220, 1920),
            (10, 850, 1920, 220),
        ),
        (WIDER, (0, 400, 2400, 200), {"height": 300}, (0, 400, 2400, 300), (0, 400, 2400, 300)),
        (WIDER, (0, 400, 2400, 200), {"height": 5000}, (0, 0, 2400, 1080), (0, 0, 2400, 1080)),
        (WIDER, (0, 400, 2400, 200), {"width": 2000}, (0, 400, 2000, 200), (0, 400, 2000, 200)),
        (WIDER, (0, 400, 2400, 200), {"width": 3000}, (0, 400, 2400, 200), (0, 400, 2400, 200)),
        (WIDER, (0, 400, 2400, 200), {"width": 0}, (0, 400, 1, 200), (0, 400, 1, 200)),
        (
            TURNED,
            (850, -420, 220, 1920),
            {"height": 1910},
            (850, -420, 220, 1910),
            (5, 425, 1910, 220),
        ),
        (
            TURNED,
            (850, -420, 220, 1920),
            {"width": 230},
            (850, -420, 230, 1920),
            (5, 425, 1920, 230),
        ),
        (
            TOP_BAND,
            (850, -850, 220, 1920),
            {"height": 1910},
            (850, -850, 220, 1910),
            (5, -5, 1910, 220),
        ),
        (
            BOTTOM_BAND,
            (850, 10, 220, 1920),
            {"height": 1910},
            (850, 10, 220, 1910),
            (5, 855, 1910, 220),
        ),
    ],
    ids=[
        "a width, beside a height taller than the menu",
        "a width wider than the menu is cut",
        "a height, made shorter",
        "a height taller than the menu, made shorter by a step",
        "a height taller than the menu is cut to the length that it had",
        "a height, beside a width wider than the menu",
        "a height taller than the menu is cut, beside such a width",
        "a width that stays wider than the menu",
        "a width wider than the menu is cut to the length that it had",
        "a width of nothing is one pixel",
        "a height made shorter, from above the menu",
        "a width, from above the menu",
        "a height made shorter, leaving some of the menu uncovered",
        "a height made shorter, from below the menu",
    ],
)
def test_a_number_typed_alone_changes_that_side_alone(
    editor: ModuleType,
    band: ShapeElement,
    shown: tuple[int, int, int, int],
    typed: dict[str, int],
    sized: tuple[int, int, int, int],
    held: tuple[int, int, int, int],
) -> None:
    """A field of the properties gives the box that the state shows with its own number changed.
    The side that it does not change keeps its length, even longer than the menu, as the field
    of the desktop keeps it: a band that stands taller than the menu, made 300 wide, is still
    1920 high. The side that it changes is cut to the menu, or to the length that it had when
    that is longer, as the field of the desktop admits it, and is one pixel long at least: one
    step of − on a band 1920 high makes it 1910 high, not 1080. A box that starts above the menu,
    or goes on below it, keeps its start, as on the desktop.
    """
    typed_alone(editor, band, shown, typed, sized, held)


def typed_alone(
    editor: ModuleType,
    element: ShapeElement,
    shown: tuple[int, int, int, int],
    typed: dict[str, int],
    placed: tuple[int, int, int, int],
    held: tuple[int, int, int, int],
) -> None:
    """``element`` alone in a menu, where the phone shows it at ``shown``, given that box with the
    numbers ``typed`` changed, as a field of the properties gives it: the phone then shows it at
    ``placed``, its ``rect`` is ``held``, and an undo brings it back.
    """
    project = Project.new("Typed")
    project.menus[0].elements = [copy.deepcopy(element)]
    session = editor.Editor(project)
    menu_id = project.menus[0].id

    def box() -> dict[str, int]:
        state = element_of(session, menu_id, element.id)
        return {name: state[name] for name in ("x", "y", "width", "height")}

    assert tuple(box().values()) == shown
    session.apply("set_rect", {"menu_id": menu_id, "element_id": element.id, **box(), **typed})
    assert tuple(box().values()) == placed
    found = session.project.menus[0].get_element(element.id)
    assert found is not None and found.rect == Rect(*held)
    session.undo()
    assert tuple(box().values()) == shown and session.state()["can_undo"] is False


#: An arrow near the top of the menu, turned a quarter turn where it lies: it stands from 91
#: pixels above the menu.
ARROW_ABOVE = ShapeElement(id="a", shape=ShapeKind.ARROW, rect=Rect(100, 10, 301, 100), rotation=90)


@pytest.mark.parametrize(
    ("element", "shown", "typed", "placed", "held"),
    [
        (TURNED, (850, -420, 220, 1920), {"y": -410}, (850, -410, 220, 1920), (0, 440, 1920, 220)),
        (TURNED, (850, -420, 220, 1920), {"y": -1}, (850, -1, 220, 1920), (0, 849, 1920, 220)),
        (TURNED, (850, -420, 220, 1920), {"x": 860}, (860, -420, 220, 1920), (10, 430, 1920, 220)),
        (TURNED, (850, -420, 220, 1920), {"y": 100}, (850, 0, 220, 1920), (0, 850, 1920, 220)),
        (ARROW_ABOVE, (200, -91, 100, 301), {"y": -81}, (200, -81, 100, 301), (100, 20, 301, 100)),
        (ARROW_ABOVE, (200, -91, 100, 301), {"y": -200}, (200, -91, 100, 301), (100, 10, 301, 100)),
        (ARROW_ABOVE, (200, -91, 100, 301), {"x": 210}, (210, -91, 100, 301), (110, 10, 301, 100)),
        (ARROW_ABOVE, (200, -91, 100, 301), {"y": 900}, (200, 779, 100, 301), (100, 880, 301, 100)),
        (TOP_BAND, (850, -850, 220, 1920), {"x": 860}, (860, -850, 220, 1920), (10, 0, 1920, 220)),
        (TOP_BAND, (850, -850, 220, 1920), {"y": -845}, (850, -845, 220, 1920), (0, 5, 1920, 220)),
    ],
    ids=[
        "a start above the menu, a step nearer",
        "a start above the menu, typed",
        "a move across, beside a start above the menu",
        "a band taller than the menu stays around it",
        "a start above the menu, of a box shorter than the menu",
        "no further above the menu than it was",
        "a move across, beside such a start",
        "no further below the menu than it was",
        "a move across leaves where it is a band that leaves some of the menu uncovered",
        "a start a little nearer, still leaving some of the menu uncovered",
    ],
)
def test_a_start_typed_alone_keeps_the_box_by_the_menu_or_no_further_beyond_it_than_it_was(
    editor: ModuleType,
    element: ShapeElement,
    shown: tuple[int, int, int, int],
    typed: dict[str, int],
    placed: tuple[int, int, int, int],
    held: tuple[int, int, int, int],
) -> None:
    """A field of the place gives the box that the state shows with its own start changed. The
    box is kept inside the menu, around it when it is longer, or no further beyond an edge than
    it already was: a band turned a quarter turn on the spot, which starts 420 pixels above the
    menu, goes 10 pixels down at a step of +, as on the desktop, and not 420. A move across
    leaves the other start where it is, as the field of the desktop leaves it.
    """
    typed_alone(editor, element, shown, typed, placed, held)


#: An arrow at the right edge of the menu, turned a quarter turn where it lies: it stands from 10
#: pixels beyond the menu.
ARROW_BEYOND = ShapeElement(
    id="a", shape=ShapeKind.ARROW, rect=Rect(1830, 400, 301, 100), rotation=90
)


def typed_by_digits(
    session: Any, menu_id: str, element: ShapeElement, side: str, text: str
) -> None:
    """``text`` typed one key at a time into the field of ``side`` of ``element``, as a field of
    the place gives it: each text that is a whole number, as soon as it is one, with the box that
    the state then shows, all under the key of that field (Properties.kt gives each of the four
    fields of an element a key of its own).
    """
    for end in range(1, len(text) + 1):
        if text[:end].lstrip("-").isdigit():
            shown = element_of(session, menu_id, element.id)
            session.apply(
                "set_rect",
                {
                    "menu_id": menu_id,
                    "element_id": element.id,
                    **{name: shown[name] for name in ("x", "y", "width", "height")},
                    side: int(text[:end]),
                },
                merge=f"rect-{side}-{element.id}",
            )


@pytest.mark.parametrize(
    ("element", "shown", "side", "text", "placed"),
    [
        (ARROW_ABOVE, (200, -91, 100, 301), "y", "-50", (200, -50, 100, 301)),
        (ARROW_BEYOND, (1930, 299, 100, 301), "x", "1925", (1925, 299, 100, 301)),
        (TURNED, (850, -420, 220, 1920), "y", "-300", (850, -300, 220, 1920)),
        (STANDING, (860, 0, 220, 1920), "height", "1500", (860, 0, 220, 1500)),
        (WIDER, (0, 400, 2400, 200), "width", "2100", (0, 400, 2100, 200)),
    ],
    ids=[
        "a start above the menu",
        "a start beyond the right edge of the menu",
        "a start above the menu, of a band taller than it",
        "a height taller than the menu",
        "a width wider than the menu",
    ],
)
def test_a_number_typed_one_digit_at_a_time_is_judged_from_where_the_element_was(
    editor: ModuleType,
    element: ShapeElement,
    shown: tuple[int, int, int, int],
    side: str,
    text: str,
    placed: tuple[int, int, int, int],
) -> None:
    """A field commits a number typed at each digit, under one key, and the first digits may
    take the element anywhere: −5 is nearer the menu than an arrow that starts 91 pixels above
    it, and a band 1920 high is 1 high once 1 is typed for 1500. The editor keeps each digit by
    the element as it was when the run began (the first digit or step of the field in a row), as
    the field of the desktop keeps its range until its entry is finished: the number typed gives
    the box that it gives at once, and one undo brings back the box shown. A change sent under no
    key, as a drag of the canvas is, is judged from where the element is.
    """
    names = ("x", "y", "width", "height")
    project = Project.new("Digits")
    project.menus[0].elements = [copy.deepcopy(element)]
    session = editor.Editor(project)
    menu_id = project.menus[0].id

    def box(of: Any = session) -> tuple[int, ...]:
        [state] = (each for menu in of.state()["menus"] for each in menu["elements"])
        return tuple(state[name] for name in names)

    assert box() == shown
    typed_by_digits(session, menu_id, element, side, text)
    assert box() == placed

    there = Project.new("There")  # the element alone where it is now, in a session of its own
    there.menus[0].elements = [copy.deepcopy(session.project.menus[0].elements[0])]
    fresh = editor.Editor(there)
    asked = {"element_id": element.id, **dict(zip(names, shown, strict=True))}
    session.apply("set_rect", {"menu_id": menu_id, **asked})
    fresh.apply("set_rect", {"menu_id": there.menus[0].id, **asked})
    assert box() == box(fresh)

    session.undo()
    session.undo()
    assert box() == shown and session.state()["can_undo"] is False


def an_arrow_above_the_menu(editor: ModuleType) -> tuple[Any, dict[str, str]]:
    """``ARROW_ABOVE`` alone in a project that the editor holds, and what names it in a change."""
    project = Project.new("Run")
    project.menus[0].elements = [copy.deepcopy(ARROW_ABOVE)]
    return editor.Editor(project), {"menu_id": project.menus[0].id, "element_id": "a"}


def test_a_run_begins_at_its_first_change_whatever_came_before(editor: ModuleType) -> None:
    """The first change under a key is judged from where the element is: the key of the change
    before it, or its absence, makes it no run of that change. An arrow that stands from 91
    pixels above the menu is dragged to the top of the menu, under no key; −5 and −50, typed
    in its field, are then refused: the top of the menu is as far above as it went before them.
    Judged from where it stood before the drag, they would take it above the menu again.
    """
    session, where = an_arrow_above_the_menu(editor)
    session.apply("set_rect", {**where, "x": 200, "y": 0, "width": 100, "height": 301})
    assert element_of(session, where["menu_id"], "a")["y"] == 0
    typed_by_digits(session, where["menu_id"], ARROW_ABOVE, "y", "-50")
    assert element_of(session, where["menu_id"], "a")["y"] == 0
    assert session.state()["can_undo"] is True
    session.undo()
    assert (
        element_of(session, where["menu_id"], "a")["y"] == -91 and not session.state()["can_undo"]
    )


def test_a_run_is_judged_from_where_the_element_was_when_it_began(editor: ModuleType) -> None:
    """Not from where it was when the session began, nor when an earlier run did: after two
    drags, under no key, the arrow is at the top of the menu and 10 pixels to the right of
    where it stood. The first number of a run, 5, takes it inside the menu. The next, −5, is
    judged from the top of the menu, where the run found it, and not from the 91 pixels above
    it that the session began with: it is refused, and the arrow is at the top again.
    """
    session, where = an_arrow_above_the_menu(editor)
    menu_id = where["menu_id"]
    session.apply("set_rect", {**where, "x": 200, "y": 0, "width": 100, "height": 301})
    session.apply("set_rect", {**where, "x": 210, "y": 0, "width": 100, "height": 301})
    for number, at in ((5, 5), (-5, 0)):
        shown = element_of(session, menu_id, "a")
        session.apply(
            "set_rect",
            {**where, **{name: shown[name] for name in ("x", "width", "height")}, "y": number},
            merge="rect-y-a",
        )
        assert element_of(session, menu_id, "a")["y"] == at
    session.undo()
    assert element_of(session, menu_id, "a")["y"] == 0  # one step for the run, as for the digits


def test_the_number_of_another_field_is_a_run_of_its_own(editor: ModuleType) -> None:
    """A run is that of one key, and the application gives each field of the place its own: the
    band that stands from 420 pixels above the menu, made 300 high, then given 900 for its
    start, is judged from where it is when its start is typed: 900 would take its bottom
    120 pixels below the bottom of the menu, further than it went, and it is brought back to
    780. Judged from where the band stood when its height was typed, it would end at 900. Each
    field is one step of Undo.
    """
    project = Project.new("Fields")
    project.menus[0].elements = [copy.deepcopy(TURNED)]
    session = editor.Editor(project)
    menu_id = project.menus[0].id
    assert tuple(element_of(session, menu_id, "b")[n] for n in ("x", "y", "width", "height")) == (
        850,
        -420,
        220,
        1920,
    )
    for side, text in (("height", "300"), ("y", "900")):
        typed_by_digits(session, menu_id, TURNED, side, text)
    shown = element_of(session, menu_id, "b")
    assert tuple(shown[name] for name in ("x", "y", "width", "height")) == (850, 780, 220, 300)
    session.undo()
    assert element_of(session, menu_id, "b")["y"] == -420  # the start alone is undone
    assert element_of(session, menu_id, "b")["height"] == 300
    session.undo()
    assert element_of(session, menu_id, "b")["height"] == 1920 and not session.state()["can_undo"]


def test_a_length_typed_back_is_a_resize_when_the_element_has_another_length_now(
    editor: ModuleType,
) -> None:
    """A box that is given the size that the element has is a move, which never resizes: the size
    that it has when the box comes, not the one that it had when the run began. A band 300 wide
    has its width typed as 150, then typed again as 300: the first digits make it 3 and 30 wide,
    and the 300 that follows is a resize, from 30. Told from the length that the band had when the
    run began, it would be a move, and leave the band 30 wide. The two numbers are one step of
    Undo.
    """
    band = ShapeElement(id="b", rect=Rect(100, 100, 300, 200))
    project = Project.new("Back")
    project.menus[0].elements = [copy.deepcopy(band)]
    session = editor.Editor(project)
    menu_id = project.menus[0].id
    for text in ("150", "300"):
        typed_by_digits(session, menu_id, band, "width", text)
        assert element_of(session, menu_id, "b")["width"] == int(text)
    assert session.state()["can_undo"] is True
    session.undo()
    assert element_of(session, menu_id, "b")["width"] == 300 and not session.state()["can_undo"]


def test_a_run_is_judged_from_where_the_element_was_when_it_began_in_any_menu(
    editor: ModuleType,
) -> None:
    """The run is looked for in the menu of the element and not in the first one: an arrow that
    stands from 91 pixels above the second menu of a project, and has -50 typed in its start one
    digit at a time, ends 50 pixels above it, as it does in a project of one menu. Were the run not
    found, -50 would be judged from where the arrow stood when -5 came, 5 pixels above the menu,
    and refused.
    """
    project = Project.new("Two")
    project.add_menu(Menu(name="Second", elements=[copy.deepcopy(ARROW_ABOVE)]))
    session = editor.Editor(project)
    menu_id = project.menus[1].id
    assert element_of(session, menu_id, "a")["y"] == -91
    typed_by_digits(session, menu_id, ARROW_ABOVE, "y", "-50")
    assert element_of(session, menu_id, "a")["y"] == -50
    session.undo()
    assert element_of(session, menu_id, "a")["y"] == -91 and not session.state()["can_undo"]


def test_a_shape_turned_by_another_angle_is_handled_by_its_own_box(editor: ModuleType) -> None:
    project = Project.new("Turned")
    arrow = ShapeElement(id="a", shape=ShapeKind.ARROW, rect=Rect(100, 200, 301, 100), rotation=30)
    project.menus[0].elements = [arrow]
    session = editor.Editor(project)
    menu_id = project.menus[0].id
    where = {"menu_id": menu_id, "element_id": "a"}

    def box() -> tuple[int, ...]:
        element = element_of(session, menu_id, "a")
        return element["x"], element["y"], element["width"], element["height"]

    assert box() == (100, 200, 301, 100)
    session.apply("set_rect", {**where, "x": 1900, "y": -50, "width": 301, "height": 100})
    assert box() == (1619, 0, 301, 100)  # its box stays inside; what it draws beyond is cut
    session.apply("set_element", {**where, "field": "rotation", "value": 90})
    assert box() == (1719, -101, 100, 301)  # turned on the spot: the phone shows where it is
    session.apply("align_elements", {"menu_id": menu_id, "element_ids": ["a"], "mode": "top"})
    assert box() == (1719, 0, 100, 301)


def test_a_new_element_does_not_hide_a_turned_shape_where_the_phone_shows_it(
    editor: ModuleType,
) -> None:
    """A new arrow comes lying in the middle of the menu. One that was turned a quarter turn
    there no longer fills that box, and the next one takes it; given that box, the turned one
    fills it, and the next one comes a step further.
    """
    session = editor.Editor.new("blank")
    menu_id = session.state()["menus"][0]["id"]

    def box(element_id: str) -> tuple[int, ...]:
        element = element_of(session, menu_id, element_id)
        return element["x"], element["y"], element["width"], element["height"]

    turned = added(session, menu_id, kind="shape", shape="arrow")
    x, y, width, height = middle = box(turned)
    where = {"menu_id": menu_id, "element_id": turned}
    session.apply("set_element", {**where, "field": "rotation", "value": 90})
    assert box(turned) != middle
    assert box(added(session, menu_id, kind="shape", shape="arrow")) == middle
    session.undo()

    session.apply("set_rect", {**where, "x": x, "y": y, "width": width, "height": height})
    assert box(turned) == middle
    further = (x + 24, y + 24, width, height)
    assert box(added(session, menu_id, kind="shape", shape="arrow")) == further


def test_a_turned_shape_finds_a_free_place_by_the_box_it_fills(editor: ModuleType) -> None:
    """The phone adds no shape that is already turned, but the place of one is looked for as it
    is shown everywhere else: two steps further when the first two places are taken, and never
    out of the menu, where the box before it turns would still go on.
    """
    project = Project.new("Free")
    menu = project.menus[0]

    def standing(x: int, y: int) -> ShapeElement:
        arrow = ShapeElement(shape=ShapeKind.ARROW, rect=Rect(0, 0, 400, 120), rotation=90)
        arrow.rect = arrow.kept_inside(
            arrow.rect.moved(x - arrow.extent.x, y - arrow.extent.y), menu.bounds
        )
        assert arrow.extent == Rect(x, y, 120, 400)
        return arrow

    menu.elements = [standing(500, 300), ShapeElement(rect=Rect(524, 324, 120, 400))]
    new = standing(500, 300)
    assert new.extent_of(editor._free_place(new, menu)) == Rect(548, 348, 120, 400)

    menu.elements = [standing(1790, 670), standing(1800, 680)]
    new = standing(1790, 670)
    assert new.extent_of(editor._free_place(new, menu)) == Rect(1800, 680, 120, 400)


def test_the_actions_and_the_navigation_of_a_button(
    editor: ModuleType, sample_project: Project
) -> None:
    session = editor.Editor(sample_project)
    menu_id = sample_project.menus[0].id
    where = {"menu_id": menu_id, "element_id": "btn-play"}
    actions = [{"kind": "set_subtitle"}, {"kind": "jump_menu"}]
    session.apply("set_actions", {**where, "actions": actions})
    play = element_of(session, menu_id, "btn-play")
    assert [action["kind"] for action in play["actions"]] == ["set_subtitle", "jump_menu"]
    assert play["actions"][0]["stream_number"] is None
    session.apply("set_navigation", {**where, "direction": "right", "target": "btn-extras"})
    assert element_of(session, menu_id, "btn-play")["navigation"]["right"] == "btn-extras"
    session.apply("set_navigation", {**where, "direction": "right"})
    assert element_of(session, menu_id, "btn-play")["navigation"]["right"] is None
    with pytest.raises(KeyError):
        session.apply("set_navigation", {**where, "direction": "up", "target": "nowhere"})
    session.apply("auto_navigation", {"menu_id": menu_id})
    scenes = element_of(session, menu_id, "btn-scenes")
    assert (scenes["navigation"]["up"], scenes["navigation"]["down"]) == (
        "btn-play",
        "btn-extras",
    )


def test_a_button_plays_titles_in_turn(editor: ModuleType, sample_project: Project) -> None:
    session = editor.Editor(sample_project)
    menu_id = sample_project.menus[0].id
    where = {"menu_id": menu_id, "element_id": "btn-play"}
    film, bonus = (title.id for title in sample_project.titles)
    session.apply("set_actions", {**where, "actions": [{"kind": "play_titles"}]})
    assert element_of(session, menu_id, "btn-play")["actions"][0]["title_ids"] == []
    session.apply(
        "set_actions",
        {**where, "actions": [{"kind": "play_titles", "title_ids": [bonus, film]}]},
    )
    action = element_of(session, menu_id, "btn-play")["actions"][0]
    assert (action["kind"], action["title_ids"]) == ("play_titles", [bonus, film])
    assert "play_titles" in {each["key"] for each in editor.choices()["action_kinds"]}
    session.apply("delete_title", {"title_id": bonus})  # it leaves the list, as on the desktop
    assert element_of(session, menu_id, "btn-play")["actions"][0]["title_ids"] == [film]
    session.undo()
    assert element_of(session, menu_id, "btn-play")["actions"][0]["title_ids"] == [bonus, film]


def test_a_button_chooses_sound_and_subtitles_by_language(
    editor: ModuleType, sample_project: Project
) -> None:
    film, bonus = sample_project.titles
    film.audio_tracks = [
        TrackSelection(stream_index=1, language="fra"),
        TrackSelection(stream_index=2, language="eng"),
    ]
    bonus.subtitle_tracks = [SubtitleTrack(path=Path("eng.srt"), language="eng")]
    session = editor.Editor(sample_project)
    state = session.state()
    assert (state["sound_languages"], state["text_languages"]) == (["fre", "eng"], ["eng"])
    menu_id = sample_project.menus[0].id
    where = {"menu_id": menu_id, "element_id": "btn-play"}
    session.apply("set_actions", {**where, "actions": [{"kind": "set_audio", "language": "fra"}]})
    action = element_of(session, menu_id, "btn-play")["actions"][0]
    assert (action["language"], action["stream_number"]) == ("fre", None)  # as the lists say it
    button = session.project.menus[0].get_button("btn-play")
    assert button.actions == [Action(kind=ActionKind.SET_AUDIO, language="fra")]
    number = {"kind": "set_subtitle", "stream_number": 1, "language": None}
    session.apply("set_actions", {**where, "actions": [number]})
    action = element_of(session, menu_id, "btn-play")["actions"][0]
    assert (action["language"], action["stream_number"]) == (None, 1)
    session.undo()
    assert element_of(session, menu_id, "btn-play")["actions"][0]["language"] == "fre"


def test_the_look_of_a_button_given_to_the_others(
    editor: ModuleType, sample_project: Project
) -> None:
    session = editor.Editor(sample_project)
    menu_id, other = (menu.id for menu in sample_project.menus)
    where = {"menu_id": menu_id, "element_id": "btn-play"}
    session.apply("set_element", {**where, "field": "style.normal.fill", "value": "#123456"})
    session.apply("copy_style", where)
    assert element_of(session, menu_id, "btn-extras")["style"]["normal"]["fill"] == "#123456FF"
    assert element_of(session, other, "btn-ch1")["style"]["normal"]["fill"] != "#123456FF"
    session.apply("copy_style", {**where, "everywhere": True})
    assert element_of(session, other, "btn-ch1")["style"]["normal"]["fill"] == "#123456FF"


def test_the_effects_of_a_label_go_with_its_look_and_to_the_standard_popups(
    editor: ModuleType, sample_project: Project
) -> None:
    session = editor.Editor(sample_project)
    title_id = sample_project.titles[0].id
    session.apply("create_popup", {"title_id": title_id})
    menu_id = sample_project.menus[0].id
    where = {"menu_id": menu_id, "element_id": "btn-play"}
    for field, value in (("outline_width", 3), ("shadow", True), ("shadow_color", "#112233")):
        session.apply("set_element", {**where, "field": f"style.text_{field}", "value": value})
    session.apply("copy_style", where)
    assert element_of(session, menu_id, "btn-extras")["style"]["text_shadow"] is True
    session.apply("copy_style", {**where, "everywhere": True})
    popup = session.project.titles[0].popup
    assert popup is not None and popup.buttons()
    for button in popup.buttons():
        style = button.style
        assert (style.text_outline_width, style.text_shadow) == (3, True)
        assert style.text_shadow_color == "#112233FF"
    assert title_id in standard_titles(session.project)  # it goes on following its title


def test_the_shape_of_a_button_goes_with_its_look(
    editor: ModuleType, sample_project: Project
) -> None:
    """The shape is chosen on the computer (issue #40): the phone keeps it, and gives it with the
    rest of the look of the button.
    """
    play = sample_project.menus[0].get_button("btn-play")
    assert play is not None
    play.style.shape = ShapeKind.STAR
    session = editor.Editor(sample_project)
    menu_id = sample_project.menus[0].id
    session.apply("copy_style", {"menu_id": menu_id, "element_id": "btn-play"})
    saved = project_to_dict(session.project)["project"]["menus"]  # what the phone writes
    looks = {e["id"]: e["style"] for menu in saved for e in menu["elements"] if "style" in e}
    assert looks["btn-extras"]["shape"] == "star"
    assert looks["btn-ch1"]["shape"] == "rectangle"  # a button of the other menu


def test_the_menus(editor: ModuleType, sample_project: Project) -> None:
    session = editor.Editor(sample_project)
    main, chapters = (menu.id for menu in sample_project.menus)
    added_menu = session.apply("add_menu", {})["menu_id"]
    assert session.state()["menus"][-1]["name"] == "Menu 3"

    copy = session.apply("duplicate_menu", {"menu_id": main})["menu_id"]
    menus = session.state()["menus"]
    assert [menu["id"] for menu in menus] == [main, copy, chapters, added_menu]
    source, clone = menus[0], menus[1]
    assert clone["name"] == f"{source['name']} (2)"
    assert [e["x"] for e in clone["elements"]] == [e["x"] for e in source["elements"]]
    assert not {e["id"] for e in clone["elements"]} & {e["id"] for e in source["elements"]}
    play = next(e for e in clone["elements"] if e.get("label") == "Lire le film")
    assert clone["default_button_id"] == play["id"]
    assert play["navigation"]["down"] in {e["id"] for e in clone["elements"]}

    session.apply("set_menu", {"menu_id": copy, "field": "name", "value": "Second"})
    session.apply("set_top_menu", {"menu_id": copy})
    assert session.state()["top_menu_id"] == copy
    session.apply("delete_menu", {"menu_id": copy})
    assert session.state()["top_menu_id"] == main
    with pytest.raises(KeyError):
        session.apply("set_menu", {"menu_id": copy, "field": "name", "value": "Gone"})


def test_a_duplicated_menu_jumps_to_itself_and_does_not_become_the_main_menu(
    editor: ModuleType, sample_project: Project
) -> None:
    main, chapters = sample_project.menus
    again = Button(id="btn-again", actions=[Action(kind=ActionKind.JUMP_MENU, menu_id=chapters.id)])
    chapters.elements.append(again)
    sample_project.top_menu_id = None  # the first menu is the main one
    session = editor.Editor(sample_project)
    copy = session.apply("duplicate_menu", {"menu_id": chapters.id})["menu_id"]
    assert session.project.get_menu(copy).buttons()[-1].actions[0].menu_id == copy
    assert session.project.top_menu_id == main.id
    third = session.apply("duplicate_menu", {"menu_id": copy})["menu_id"]
    assert session.project.get_menu(third).name == "Chapitres (3)"
    session.undo()
    session.undo()
    assert session.project.top_menu_id is None
    assert [menu.id for menu in session.project.menus] == [main.id, chapters.id]


@pytest.mark.parametrize("recorded", [True, False])
def test_a_duplicated_menu_follows_the_variants_of_its_template(
    editor: ModuleType, recorded: bool
) -> None:
    # in this template, a copy whose colors are not recorded takes other ones in one variant
    project = build_template("sport")
    assert project.coloring is not None
    variants = list(project.coloring.variants)
    if not recorded:  # made by a version that recorded no colors: found again at opening
        project.coloring = None
    session = editor.Editor(project)
    source = session.project.menus[0].id
    copy = session.apply("duplicate_menu", {"menu_id": source})["menu_id"]

    def painted(menu_id: str) -> list[tuple[str, str]]:
        return [(u.field, u.color) for u in color_uses(session.project) if u.menu_id == menu_id]

    first = painted(source)
    for variant in variants[1:]:
        session.apply("use_variant", {"variant": variant})
        assert painted(copy) == painted(source) != first


# --------------------------------------------------------------------------- #
# Groups and guides: the editor keeps them (it shows neither), and copies make new groups
# --------------------------------------------------------------------------- #
GROUP = "group-of-buttons"
BUTTONS = ("btn-play", "btn-scenes", "btn-extras")


def grouped(project: Project) -> Project:
    """``project`` with the three buttons of its main menu in one group, and two guides; the
    decor is known by its name: ``bandeau``, ``titre``, ``logo``.
    """
    menu = project.menus[0]
    for element in menu.elements:
        if element.id in BUTTONS:
            element.group_id = GROUP
        elif element.name:
            element.id = element.name
    menu.guides = [Guide(GuideOrientation.VERTICAL, 960), Guide(GuideOrientation.HORIZONTAL, 540)]
    return project


def groups(menu: Any) -> dict[str, list[str]]:
    """The identifiers of the elements of each group of ``menu``, in stacking order."""
    found: dict[str, list[str]] = {}
    for element in menu.elements:
        if element.group_id is not None:
            found.setdefault(element.group_id, []).append(element.id)
    return found


def test_a_project_with_groups_and_guides_is_saved_back_as_it_was(
    editor: ModuleType, tmp_path: Path, sample_project: Project
) -> None:
    file = disc(tmp_path / "disc", grouped(sample_project))
    session = opened(editor, file, file.parent)
    copy = tmp_path / "out.bdstyler"
    session.export(copy, file.parent)
    assert copy.read_bytes() == file.read_bytes()
    saved = read(copy)["project"]["menus"][0]
    in_groups = {e["id"]: e["group_id"] for e in saved["elements"] if e.get("group_id")}
    assert in_groups == dict.fromkeys(BUTTONS, GROUP)
    assert saved["guides"] == [
        {"orientation": "vertical", "position": 960},
        {"orientation": "horizontal", "position": 540},
    ]


def test_editing_a_member_of_a_group_leaves_the_group_and_the_guides(
    editor: ModuleType, sample_project: Project
) -> None:
    session = editor.Editor(grouped(sample_project))
    menu_id = session.project.menus[0].id
    session.apply(
        "set_rect",
        {
            "menu_id": menu_id,
            "element_id": "btn-scenes",
            "x": 300,
            "y": 500,
            "width": 400,
            "height": 80,
        },
    )
    session.apply(
        "set_element",
        {"menu_id": menu_id, "element_id": "btn-scenes", "field": "label", "value": "Scènes"},
    )
    session.apply("delete_elements", {"menu_id": menu_id, "element_ids": ["btn-extras"]})
    menu = session.project.menus[0]
    assert groups(menu) == {GROUP: ["btn-play", "btn-scenes"]}
    assert len(menu.guides) == 2
    session.undo()
    session.undo()
    session.undo()
    menu = session.project.menus[0]
    assert groups(menu) == {GROUP: list(BUTTONS)}
    assert len(menu.guides) == 2


def test_duplicating_one_element_of_a_group_gives_an_ungrouped_copy(
    editor: ModuleType, sample_project: Project
) -> None:
    session = editor.Editor(grouped(sample_project))
    menu = session.project.menus[0]
    copy = session.apply("duplicate_elements", {"menu_id": menu.id, "element_ids": ["btn-scenes"]})
    [made] = copy["element_ids"]
    clone = next(element for element in menu.elements if element.id == made)
    assert clone.group_id is None
    assert groups(menu) == {GROUP: list(BUTTONS)}


def test_duplicating_a_menu_gives_the_copy_groups_of_its_own(
    editor: ModuleType, sample_project: Project
) -> None:
    project = grouped(sample_project)
    for element in project.menus[0].elements:  # a second group, of two
        if element.name in ("titre", "logo"):
            element.group_id = "decor"
    session = editor.Editor(project)
    copy = session.apply("duplicate_menu", {"menu_id": project.menus[0].id})["menu_id"]
    source, clone = session.project.menus[0], session.project.menus[1]
    assert clone.id == copy
    assert set(groups(source)) == {GROUP, "decor"}
    assert len(groups(clone)) == 2 and not set(groups(clone)) & set(groups(source))
    assert sorted(len(members) for members in groups(clone).values()) == [2, 3]
    assert clone.guides == source.guides
    assert clone.guides is not source.guides  # a list of its own
    assert groups(source) == {GROUP: list(BUTTONS), "decor": ["titre", "logo"]}


def test_the_stacking_order_moves_a_group_as_one(
    editor: ModuleType, sample_project: Project
) -> None:
    """As on the desktop: one member sends the whole group, in its order (``core.groups``)."""
    session = editor.Editor(grouped(sample_project))
    menu_id = session.project.menus[0].id

    def order() -> list[str]:
        return [element.id for element in session.project.menus[0].elements]

    session.apply(
        "reorder_elements", {"menu_id": menu_id, "element_ids": ["logo"], "mode": "front"}
    )
    assert order() == ["bandeau", "titre", "btn-play", "btn-scenes", "btn-extras", "logo"]
    where = {"menu_id": menu_id, "element_ids": ["btn-play"], "mode": "front"}
    session.apply("reorder_elements", where)
    assert order() == ["bandeau", "titre", "logo", "btn-play", "btn-scenes", "btn-extras"]
    session.apply("reorder_elements", {**where, "mode": "back"})
    assert order() == ["btn-play", "btn-scenes", "btn-extras", "bandeau", "titre", "logo"]
    assert groups(session.project.menus[0]) == {GROUP: list(BUTTONS)}
    assert session.state()["menus"][0]["groups"] == [list(BUTTONS)]


# --------------------------------------------------------------------------- #
# Several elements, and copies of them
# --------------------------------------------------------------------------- #
def ids_of(session: Any, menu_id: str) -> list[str]:
    return [element.id for element in session.project.get_menu(menu_id).elements]


def boxes(session: Any, menu_id: str, *element_ids: str) -> list[tuple[int, int, int, int]]:
    found = [element_of(session, menu_id, each) for each in element_ids]
    return [(e["x"], e["y"], e["width"], e["height"]) for e in found]


def test_several_elements_are_duplicated_and_deleted_in_one_step_each(
    editor: ModuleType, sample_project: Project
) -> None:
    session = editor.Editor(sample_project)
    menu_id = sample_project.menus[0].id
    before = session.state()["menus"][0]
    where = {"menu_id": menu_id, "element_ids": ["btn-scenes", "btn-play"]}
    made = session.apply("duplicate_elements", where)["element_ids"]
    # in the order of their originals, in the foreground, the links between them kept
    assert ids_of(session, menu_id)[-2:] == made
    play, scenes = (element_of(session, menu_id, each) for each in made)
    assert (play["label"], scenes["label"]) == ("Lire le film", "Chapitres")
    assert play["navigation"]["down"] == scenes["id"] and scenes["navigation"]["up"] == play["id"]
    assert scenes["navigation"]["down"] is None  # "extras" was not duplicated
    session.undo()
    assert session.state()["menus"][0] == before and session.state()["can_undo"] is False

    session.apply("delete_elements", where)
    assert ids_of(session, menu_id)[-1] == "btn-extras"
    assert session.state()["menus"][0]["default_button_id"] is None
    assert element_of(session, menu_id, "btn-extras")["navigation"]["up"] is None
    session.undo()
    assert session.state()["menus"][0] == before and session.state()["can_undo"] is False


def test_several_elements_align_on_their_box_and_the_locked_ones_count(
    editor: ModuleType,
) -> None:
    project = Project.new("Align")
    project.menus[0].elements = [
        ShapeElement(id="a", rect=Rect(100, 100, 100, 50)),
        ShapeElement(id="b", rect=Rect(300, 200, 200, 50)),
        ShapeElement(id="l", rect=Rect(40, 400, 50, 50), locked=True),
    ]
    session = editor.Editor(project)
    menu_id = project.menus[0].id
    where = {"menu_id": menu_id, "element_ids": ["a", "b", "l"], "mode": "left"}
    session.apply("align_elements", where)
    assert [box[0] for box in boxes(session, menu_id, "a", "b", "l")] == [40, 40, 40]
    session.undo()
    assert [box[0] for box in boxes(session, menu_id, "a", "b", "l")] == [100, 300, 40]
    assert session.state()["can_undo"] is False  # one step for the two


def test_distribution_needs_three_elements(editor: ModuleType) -> None:
    project = Project.new("Spread")
    project.menus[0].elements = [
        ShapeElement(id=name, rect=Rect(x, 100, 100, 100))
        for name, x in (("a", 0), ("b", 150), ("c", 800))
    ]
    session = editor.Editor(project)
    menu_id = project.menus[0].id
    where = {"menu_id": menu_id, "axis": "horizontal"}
    session.apply("distribute_elements", {**where, "element_ids": ["a", "b"]})
    assert session.state()["can_undo"] is False  # two: nothing to spread
    session.apply("distribute_elements", {**where, "element_ids": ["a", "b", "c"]})
    assert [box[0] for box in boxes(session, menu_id, "a", "b", "c")] == [0, 400, 800]
    with pytest.raises(editor.EditError):
        session.apply("distribute_elements", {**where, "element_ids": ["a"], "axis": "up"})


def test_a_selection_moves_as_one_block_and_hidden_members_follow(editor: ModuleType) -> None:
    project = Project.new("Move")
    project.menus[0].elements = [
        ShapeElement(id="a", rect=Rect(1700, 100, 100, 100), group_id="g"),
        ShapeElement(id="b", rect=Rect(1500, 400, 100, 100), group_id="g"),
        ShapeElement(id="h", rect=Rect(1600, 600, 50, 50), group_id="g", visible=False),
        ShapeElement(id="l", rect=Rect(0, 0, 10, 10), locked=True),
    ]
    session = editor.Editor(project)
    menu_id = project.menus[0].id
    where = {"menu_id": menu_id, "element_ids": ["a", "b", "l"]}
    session.apply("move_elements", {**where, "dx": 300, "dy": 20})
    # the block stops at the edge; the hidden member goes with it, the locked element stays
    assert boxes(session, menu_id, "a", "b", "h", "l") == [
        (1820, 120, 100, 100),
        (1620, 420, 100, 100),
        (1720, 620, 50, 50),
        (0, 0, 10, 10),
    ]
    session.undo()
    assert boxes(session, menu_id, "a", "b", "h")[0] == (1700, 100, 100, 100)
    # a member alone moves alone: the hidden one stays where it is
    session.apply("move_elements", {"menu_id": menu_id, "element_ids": ["a"], "dx": -5, "dy": 0})
    assert boxes(session, menu_id, "a", "h") == [(1695, 100, 100, 100), (1600, 600, 50, 50)]


def test_a_copy_changes_nothing_and_pastes_into_another_menu(
    editor: ModuleType, sample_project: Project
) -> None:
    session = editor.Editor(sample_project)
    main, chapters = (menu.id for menu in sample_project.menus)
    assert session.state()["can_paste"] is False
    assert session.apply("paste_elements", {"menu_id": chapters}) == {"element_ids": []}
    assert session.state()["can_undo"] is False

    session.apply("copy_elements", {"menu_id": main, "element_ids": ["btn-play", "btn-scenes"]})
    state = session.state()
    assert state["can_paste"] is True and state["dirty"] is False and state["can_undo"] is False

    before = ids_of(session, chapters)
    made = session.apply("paste_elements", {"menu_id": chapters})["element_ids"]
    assert ids_of(session, chapters) == [*before, *made]
    play, scenes = (element_of(session, chapters, each) for each in made)
    # where they were, as nothing is there; their links kept, those to others cleared
    assert (play["x"], play["y"]) == (160, 400)
    assert play["navigation"]["down"] == scenes["id"] and scenes["navigation"]["down"] is None
    assert play["actions"] == element_of(session, main, "btn-play")["actions"]
    session.undo()
    assert ids_of(session, chapters) == before and session.state()["can_undo"] is False


def test_a_paste_on_the_originals_moves_one_step_per_layer(
    editor: ModuleType, sample_project: Project
) -> None:
    session = editor.Editor(sample_project)
    menu_id = sample_project.menus[0].id
    session.apply("copy_elements", {"menu_id": menu_id, "element_ids": ["btn-play"]})
    places = []
    for _ in range(2):
        [made] = session.apply("paste_elements", {"menu_id": menu_id})["element_ids"]
        element = element_of(session, menu_id, made)
        places.append((element["x"], element["y"]))
    assert places == [(184, 424), (208, 448)]


def test_cut_then_paste_brings_the_elements_back(
    editor: ModuleType, sample_project: Project
) -> None:
    session = editor.Editor(sample_project)
    menu_id = sample_project.menus[0].id
    before = session.state()["menus"][0]
    session.apply("cut_elements", {"menu_id": menu_id, "element_ids": ["btn-extras"]})
    assert "btn-extras" not in ids_of(session, menu_id)
    session.apply("paste_elements", {"menu_id": menu_id})
    extras = session.state()["menus"][0]["elements"][-1]
    assert (extras["label"], extras["x"], extras["y"]) == ("Bonus", 160, 640)
    session.undo()
    session.undo()
    assert session.state()["menus"][0] == before


def test_a_copy_pastes_into_another_project_opened_after(
    editor: ModuleType, sample_project: Project
) -> None:
    """A text that shows the name of a video takes the name that the video has at the paste; a
    video or a menu that the other project lacks stays named by the buttons, as on the desktop.
    """
    main = sample_project.menus[0]
    film = sample_project.titles[0]
    text = next(element for element in main.elements if element.name == "titre")
    assert isinstance(text, TextElement)
    text.text, text.name_title_id = film.name, film.id
    source = editor.Editor(copy.deepcopy(sample_project))
    where = {"menu_id": main.id, "element_ids": [text.id, "btn-play"]}
    source.apply("copy_elements", where)
    source.apply("set_title", {"title_id": film.id, "field": "name", "value": "Renamed"})
    source.apply("paste_elements", {"menu_id": main.id})
    assert source.project.get_menu(main.id).elements[-2].text == "Renamed"

    other = editor.Editor.new("blank")
    menu_id = other.project.menus[0].id
    made = other.apply("paste_elements", {"menu_id": menu_id})["element_ids"]
    shown, play = (element_of(other, menu_id, each) for each in made)
    assert shown["text"] == film.name  # no video of that identifier: the text as it was
    assert play["actions"][0]["title_id"] == film.id
    assert {issue["element_id"] for issue in other.state()["issues"]} >= {play["id"]}


def test_a_copy_keeps_the_path_that_the_computer_reads(editor: ModuleType, tmp_path: Path) -> None:
    """A picture of the computer, found elsewhere on the phone: pasted into another project, the
    file of that project names it as the computer reads it.
    """
    computer = "C:/Users/me/Pictures/logo.png"
    project = Project.new("Source")
    project.menus[0].elements = [ImageElement(id="logo", rect=Rect(10, 10, 100, 100))]
    project.menus[0].elements[0].path = Path(computer)
    file = tmp_path / "disc" / "source.bdstyler"
    file.parent.mkdir()
    save_project(project, file)
    source = opened(editor, file, file.parent)
    [entry] = source.state()["missing"]
    found = touch(tmp_path / "phone" / "logo.png")
    source.apply("relink", {"old": entry["path"], "new": found.as_posix()})
    source.apply("copy_elements", {"menu_id": project.menus[0].id, "element_ids": ["logo"]})

    other = editor.Editor.new("blank")
    other.apply("paste_elements", {"menu_id": other.project.menus[0].id})
    [pasted] = other.project.menus[0].elements
    assert pasted.path == found  # the phone reads the file it found
    written = tmp_path / "other.bdstyler"
    other.export(written, None)
    assert read(written)["project"]["menus"][0]["elements"][0]["path"] == computer


def test_the_background_and_the_music_of_a_menu(
    editor: ModuleType, tmp_path: Path, ffprobe: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    session = editor.Editor.new("blank")
    menu_id = session.state()["menus"][0]["id"]

    def change(field: str, value: Any) -> dict[str, Any]:
        session.apply("set_menu", {"menu_id": menu_id, "field": field, "value": value})
        return session.state()["menus"][0]

    image = touch(tmp_path / "back.png").as_posix()
    assert change("background.color", "#336699")["background"]["color"] == "#336699FF"
    assert change("background.kind", "image")["background"]["kind"] == "image"
    assert change("background.image_path", image)["background"]["image"] == image
    assert change("background.fit", "contain")["background"]["fit"] == "contain"
    video = touch(tmp_path / "loop.mp4").as_posix()
    assert change("background.video_path", video)["background"]["video"] == video
    with pytest.raises(editor.EditError):
        change("elements", [])

    song = touch(tmp_path / "song.mp3")
    session.apply("set_music", {"menu_id": menu_id, "path": song.as_posix()})
    assert session.state()["menus"][0]["music"] == song.as_posix()

    def silent(path: Path) -> MediaInfo:
        return MediaInfo(path=path)

    monkeypatch.setattr(media_import, "probe_sound", silent)
    with pytest.raises(ProbeError):
        session.apply("set_music", {"menu_id": menu_id, "path": video})
    assert session.state()["menus"][0]["music"] == song.as_posix()
    session.apply("set_music", {"menu_id": menu_id})
    assert session.state()["menus"][0]["music"] is None


def test_the_length_of_a_menu_with_music_and_its_fades(
    editor: ModuleType, tmp_path: Path, ffprobe: None
) -> None:
    session = editor.Editor.new("blank")
    menu_id = session.state()["menus"][0]["id"]

    def change(field: str, value: Any) -> dict[str, Any]:
        session.apply("set_menu", {"menu_id": menu_id, "field": field, "value": value})
        return session.state()["menus"][0]

    def rows() -> tuple[Any, ...]:
        state = session.state()["menus"][0]
        return state["moves"], state["clip_duration"], state["fade_in"], state["fade_out"]

    assert rows() == (False, 0, 0, 0)
    with pytest.raises(editor.EditError):  # no music to fade
        change("music.fade_in", 2)
    song = touch(tmp_path / "song.mp3").as_posix()
    session.apply("set_music", {"menu_id": menu_id, "path": song})
    assert rows() == (True, 0, 0, 0)
    assert change("clip_duration", 90)["clip_duration"] == 90
    assert change("music.fade_in", 2)["fade_in"] == 2
    assert change("music.fade_out", 3)["fade_out"] == 3
    session.apply("set_music", {"menu_id": menu_id, "path": song})  # the fades stay
    assert rows() == (True, 90, 2, 3)
    menu = session.project.menus[0]
    assert menu.music is not None
    assert (menu.clip_duration_ms, menu.music.fade_in_ms, menu.music.fade_out_ms) == (
        90_000,
        2_000,
        3_000,
    )
    assert change("clip_duration", 3)["clip_duration"] == 5  # the shortest offered
    assert change("clip_duration", 0)["clip_duration"] == 0  # automatic
    assert session.project.menus[0].clip_duration_ms is None
    for field, value in (("clip_duration", 3601), ("music.fade_in", 61), ("music.fade_out", -1)):
        with pytest.raises(editor.EditError):
            change(field, value)
    # what a file says between two seconds is shown: a fade rounded up, never as none
    session.project.menus[0].music.fade_in_ms = 250  # type: ignore[union-attr]
    session.project.menus[0].clip_duration_ms = 4_400
    assert rows() == (True, 4, 1, 3)


def test_the_video_behind_a_menu_is_measured_when_chosen_and_when_found_again(
    editor: ModuleType, tmp_path: Path, ffprobe: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    session = editor.Editor.new("blank")
    menu_id = session.state()["menus"][0]["id"]

    def choose(path: str) -> Background:
        change = {"menu_id": menu_id, "field": "background.video_path", "value": path}
        session.apply("set_menu", change)
        return session.project.menus[0].background

    video = touch(tmp_path / "loop.mp4")
    assert choose(video.as_posix()).video_duration_ms == 8_000
    assert choose("").video_duration_ms is None

    moved = touch(tmp_path / "moved" / "loop.mp4")
    choose(video.as_posix())
    monkeypatch.setattr(media_import, "probe_menu_video", lambda _: MenuVideo(0, 3.0))
    session.apply("relink", {"old": video.as_posix(), "new": moved.as_posix()})
    background = session.project.menus[0].background
    assert (background.video_path, background.video_duration_ms) == (moved, 3_000)

    def refused(path: Path) -> MenuVideo:
        raise ProbeError("« notes.txt » ne contient aucune image vidéo.")

    monkeypatch.setattr(media_import, "probe_menu_video", refused)
    with pytest.raises(ProbeError):
        choose(touch(tmp_path / "notes.txt").as_posix())
    assert session.project.menus[0].background.video_path == moved  # nothing changed


# --------------------------------------------------------------------------- #
# Titles
# --------------------------------------------------------------------------- #
def test_videos_fill_the_slots_then_become_titles(
    editor: ModuleType, tmp_path: Path, ffprobe: None
) -> None:
    session = editor.Editor.new("movie-bonuses")
    slots = [title["id"] for title in session.state()["titles"]]
    assert session.state()["empty_slots"] == len(slots) == 4
    videos = [touch(tmp_path / f"Part {n}.mkv").as_posix() for n in (10, 2, 1, 3, 4)]

    result = session.apply("add_videos", {"paths": videos})
    assert result["errors"] == [] and len(result["added"]) == 1
    titles = session.state()["titles"]
    assert [title["file"] for title in titles] == [
        "Part 1.mkv",
        "Part 2.mkv",
        "Part 3.mkv",
        "Part 4.mkv",
        "Part 10.mkv",
    ]
    assert session.state()["empty_slots"] == 0
    assert titles[0]["id"] == slots[0] and titles[-1]["id"] == result["added"][0]
    assert titles[0]["duration_ms"] == 600_000 and titles[0]["status"]
    assert titles[0]["details"] and titles[0]["source_chapters"] == 2
    assert [track["number"] for track in titles[0]["audio"]] == [1, 2]
    session.undo()
    assert session.state()["empty_slots"] == 4


def test_a_video_that_cannot_be_read_is_added_and_said(
    editor: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(path: Path) -> MediaInfo:
        raise ProbeError("abîmé")

    monkeypatch.setattr(media_import, "probe_media", broken)
    session = editor.Editor.new("blank")
    video = touch(tmp_path / "film.mkv").as_posix()
    assert session.apply("add_videos", {"paths": [video]})["errors"] == ["abîmé"]
    [title] = session.state()["titles"]
    assert (title["name"], title["symbol"], title["duration_ms"]) == ("film", "?", 0)


def test_the_titles(editor: ModuleType, tmp_path: Path, ffprobe: None) -> None:
    session = editor.Editor.new("blank")
    videos = [touch(tmp_path / name).as_posix() for name in ("a.mkv", "b.mkv")]
    a, b = session.apply("add_videos", {"paths": videos})["added"]

    def title(title_id: str) -> dict[str, Any]:
        return next(each for each in session.state()["titles"] if each["id"] == title_id)

    session.apply("set_title", {"title_id": a, "field": "name", "value": "Le film"})
    session.apply("set_title", {"title_id": a, "field": "encoding", "value": "transcode"})
    assert (title(a)["name"], title(a)["encoding"]) == ("Le film", "transcode")
    with pytest.raises(editor.EditError):
        session.apply("set_title", {"title_id": a, "field": "source_path", "value": "x"})
    action = {"kind": "jump_title", "title_id": b}
    session.apply("set_end_action", {"title_id": a, "action": action})
    assert title(a)["end_action"]["title_id"] == b
    session.apply("move_title", {"title_id": b, "delta": -5})
    assert [each["id"] for each in session.state()["titles"]] == [b, a]
    other = touch(tmp_path / "c.mkv").as_posix()
    assert session.apply("assign_video", {"title_id": a, "path": other}) == {"errors": []}
    assert (title(a)["name"], title(a)["file"]) == ("Le film", "c.mkv")
    session.apply("delete_title", {"title_id": b})
    assert [each["id"] for each in session.state()["titles"]] == [a]


def read_again(path: Path) -> MediaInfo:
    """The same file, read again by a version that reads it better: its second sound is 5.1 and
    not stereo, and it lasts longer.
    """
    info = probe(path)
    first, second = info.audio
    return replace(info, duration_ms=1_200_000, audio=[first, replace(second, channels=6)])


def other_streams(path: Path) -> MediaInfo:
    """Another file of the same name in its place: none of its streams is one that was read."""
    return replace(
        probe(path),
        audio=[AudioStreamInfo(index=4, codec="aac", channels=2, language="ger")],
        subtitles=[SubtitleStreamInfo(index=5, codec="subrip", language="ita")],
    )


def unreadable(path: Path) -> MediaInfo:
    raise ProbeError("abîmé")


def test_analyzing_a_title_again_keeps_its_choices(
    editor: ModuleType, tmp_path: Path, ffprobe: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    session = editor.Editor.new("blank")
    video = touch(tmp_path / "a.mkv").as_posix()
    [film] = session.apply("add_videos", {"paths": [video]})["added"]
    session.apply("set_audio", {"title_id": film, "stream_index": 2, "language": "spa"})
    session.apply("set_audio", {"title_id": film, "stream_index": 2, "audio_mode": "keep"})
    session.apply("set_audio", {"title_id": film, "stream_index": 1, "enabled": False})
    session.apply("move_audio", {"title_id": film, "stream_index": 2, "delta": -1})
    session.apply(
        "set_subtitle",
        {"title_id": film, "position": 0, "language": "ger", "color": "yellow", "offset_ms": 500},
    )
    srt = touch(tmp_path / "added.srt").as_posix()
    session.apply("add_subtitle_file", {"title_id": film, "path": srt})
    session.apply("default_subtitle", {"title_id": film, "position": 1})
    session.apply("set_title", {"title_id": film, "field": "name", "value": "Le film"})
    session.apply("edit_chapter", {"title_id": film, "index": 1, "name": "Ensuite"})
    before = copy.deepcopy(session.project.titles[0])
    desktop = ProjectDocument(copy.deepcopy(session.project))

    monkeypatch.setattr(media_import, "probe_media", read_again)
    assert session.apply("reanalyze_title", {"title_id": film}) == {"errors": []}
    title = session.project.titles[0]
    assert title.media == read_again(Path(video))
    assert replace(title, media=before.media) == before  # nothing but what the analysis learned
    ops.apply_analysis(desktop, film, read_again(Path(video)))  # as Analyze again on the computer
    assert session.project == desktop.project
    [shown] = session.state()["titles"]
    assert shown["duration_ms"] == 1_200_000
    session.undo()  # one step
    assert session.project.titles[0] == before


def test_a_video_found_on_the_phone_is_analyzed_where_it_is(
    editor: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    written = "C:/Users/someone/Videos/film.mkv"
    project = build_template("movie")
    project.titles[0].source_path = Path(written)
    project.titles[0].media = probe(Path(written))
    data = json.loads(json.dumps(project_to_dict(project)))
    data["saved_in"] = "C:/Users/someone/Discs"
    phone = tmp_path / "phone"
    phone.mkdir()
    file = phone / "summer.bdstyler"
    file.write_text(json.dumps(data), encoding="utf-8")
    there = touch(phone / "Movies" / "film.mkv")
    session = opened(editor, file, phone)
    film = session.state()["titles"][0]["id"]
    assert session.apply("find_files", {"candidates": [there.as_posix()]}) == 1

    seen: list[Path] = []

    def read_it(path: Path) -> MediaInfo:
        seen.append(path)
        return read_again(path)

    monkeypatch.setattr(media_import, "probe_media", read_it)
    assert session.apply("reanalyze_title", {"title_id": film}) == {"errors": []}
    assert seen == [there]  # the file of the phone, not the path written in the project
    assert session.project.titles[0].media == read_again(there)

    out = tmp_path / "out.bdstyler"
    session.export(out, phone)
    title = read(out)["project"]["titles"][0]
    assert title["source_path"] == written  # the computer still reads the project
    assert title["media"]["path"] == written


def test_a_title_not_analyzed_yet_is_filled_when_analyzed_again(
    editor: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(media_import, "probe_media", unreadable)
    session = editor.Editor.new("blank")
    video = touch(tmp_path / "a.mkv").as_posix()
    [film] = session.apply("add_videos", {"paths": [video]})["added"]
    assert session.state()["titles"][0]["symbol"] == "?"
    monkeypatch.setattr(media_import, "probe_media", probe)
    assert session.apply("reanalyze_title", {"title_id": film}) == {"errors": []}
    [title] = session.state()["titles"]
    assert title["symbol"] != "?" and title["duration_ms"] == 600_000
    assert [track["stream_index"] for track in title["audio"]] == [1, 2]
    assert len(title["subtitles"]) == 1 and len(title["chapters"]) == 2


def test_analyzing_again_a_file_of_other_streams_makes_its_tracks_again(
    editor: ModuleType, tmp_path: Path, ffprobe: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    session = editor.Editor.new("blank")
    video = touch(tmp_path / "a.mkv").as_posix()
    [film] = session.apply("add_videos", {"paths": [video]})["added"]
    srt = touch(tmp_path / "added.srt").as_posix()
    session.apply("add_subtitle_file", {"title_id": film, "path": srt})
    session.apply("set_audio", {"title_id": film, "stream_index": 2, "language": "spa"})
    monkeypatch.setattr(media_import, "probe_media", other_streams)
    assert session.apply("reanalyze_title", {"title_id": film}) == {"errors": []}
    [title] = session.state()["titles"]
    assert [(t["stream_index"], t["language"], t["enabled"]) for t in title["audio"]] == [
        (4, "ger", True)
    ]
    # the tracks of the file are made again; the subtitle file added by hand stays, after them
    assert [t["file"] for t in title["subtitles"]] == [False, True]
    assert title["subtitles"][0]["language"] == "ita"


def test_a_video_that_cannot_be_read_again_changes_nothing(
    editor: ModuleType, tmp_path: Path, ffprobe: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    session = editor.Editor.new("blank")
    video = touch(tmp_path / "a.mkv").as_posix()
    [film] = session.apply("add_videos", {"paths": [video]})["added"]
    before = copy.deepcopy(session.project)
    monkeypatch.setattr(media_import, "probe_media", unreadable)
    assert session.apply("reanalyze_title", {"title_id": film}) == {"errors": ["abîmé"]}
    assert session.project == before
    session.undo()  # nothing was recorded: this takes back the video added
    assert session.state()["titles"] == []


def test_a_title_without_a_video_is_not_analyzed_again(
    editor: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    def never(path: Path) -> MediaInfo:
        raise AssertionError(f"analyzed: {path}")

    monkeypatch.setattr(media_import, "probe_media", never)
    session = editor.Editor.new("movie")
    slot = session.state()["titles"][0]["id"]
    assert session.apply("reanalyze_title", {"title_id": slot}) == {"errors": []}
    assert not session.state()["can_undo"]


def test_the_pictures_of_the_buttons_follow_a_video_analyzed_again(
    editor: ModuleType, tmp_path: Path, ffprobe: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    session = editor.Editor.new("movie")
    film = session.state()["titles"][0]["id"]  # the slot of the movie
    session.apply("add_videos", {"paths": [touch(tmp_path / "a.mkv").as_posix()]})

    def pictures() -> dict[tuple[str, str], int]:
        return {
            (menu.id, button.id): button.thumbnail_time_ms
            for menu in session.project.menus
            for button in menu.buttons()
            if button.thumbnail_title_id == film
        }

    before = pictures()
    monkeypatch.setattr(media_import, "probe_media", read_again)  # twice as long
    session.apply("reanalyze_title", {"title_id": film})
    title = session.project.titles[0]
    assert pictures() == automatic_moments(session.project, title) != before


def test_a_disc_that_started_with_a_deleted_title_starts_on_the_main_menu(
    editor: ModuleType, sample_project: Project
) -> None:
    session = editor.Editor(sample_project)
    film, bonus = (title.id for title in sample_project.titles)
    session.apply("set_first_play", {"action": {"kind": "jump_title", "title_id": film}})
    session.apply("delete_title", {"title_id": bonus})
    assert session.state()["first_play"]["title_id"] == film  # another title: the start stays
    session.apply("delete_title", {"title_id": film})
    start = session.state()["first_play"]
    assert (start["kind"], start["title_id"], start["menu_id"]) == ("jump_menu", None, None)
    session.undo()  # one step, as on the desktop: the title and the start come back
    assert session.state()["first_play"]["title_id"] == film


def test_a_disc_that_started_on_a_deleted_menu_starts_on_the_main_menu(
    editor: ModuleType, sample_project: Project
) -> None:
    session = editor.Editor(sample_project)
    main, chapters = (menu.id for menu in sample_project.menus)
    session.apply("set_first_play", {"action": {"kind": "jump_menu", "menu_id": chapters}})
    session.apply("delete_menu", {"menu_id": chapters})
    start = session.state()["first_play"]
    assert (start["kind"], start["title_id"], start["menu_id"]) == ("jump_menu", None, None)
    assert session.state()["top_menu_id"] == main
    session.undo()
    assert session.state()["first_play"]["menu_id"] == chapters


def test_the_deinterlacing_of_a_title(editor: ModuleType, sample_project: Project) -> None:
    session = editor.Editor(sample_project)
    film, bonus = (title.id for title in sample_project.titles[:2])

    def shown(title_id: str) -> str:
        return next(each for each in session.state()["titles"] if each["id"] == title_id)[
            "deinterlace"
        ]

    assert [shown(film), shown(bonus)] == ["auto", "auto"]  # what a title has before a choice
    session.apply("set_title", {"title_id": film, "field": "deinterlace", "value": "off"})
    assert [shown(film), shown(bonus)] == ["off", "auto"]
    assert session.project.titles[0].deinterlace is Deinterlace.OFF  # the model's own field
    session.apply("set_title", {"title_id": bonus, "field": "deinterlace", "value": "on"})
    assert [shown(film), shown(bonus)] == ["off", "on"]
    session.undo()  # one step each, as on the desktop
    assert [shown(film), shown(bonus)] == ["off", "auto"]
    session.undo()
    assert shown(film) == "auto"
    session.redo()
    assert shown(film) == "off"


def test_a_wrong_deinterlacing_is_refused_as_a_wrong_encoding_is(
    editor: ModuleType, sample_project: Project
) -> None:
    session = editor.Editor(sample_project)
    film = sample_project.titles[0].id
    session.apply("set_title", {"title_id": film, "field": "deinterlace", "value": "off"})
    for field in ("deinterlace", "encoding"):
        with pytest.raises(ValueError, match="yadif"):
            session.apply("set_title", {"title_id": film, "field": field, "value": "yadif"})
    assert session.project.titles[0].deinterlace is Deinterlace.OFF  # nothing was changed
    assert session.state()["can_undo"]
    session.undo()
    assert session.project.titles[0].deinterlace is Deinterlace.AUTO  # one step: the choice


def test_the_deinterlacing_is_saved_in_the_schema_of_this_release_and_comes_back(
    editor: ModuleType, tmp_path: Path, sample_project: Project
) -> None:
    file = disc(tmp_path / "disc", sample_project)
    session = opened(editor, file, file.parent)
    film = sample_project.titles[0].id
    session.apply("set_title", {"title_id": film, "field": "deinterlace", "value": "off"})
    copy = tmp_path / "out.bdstyler"
    session.export(copy, file.parent)
    saved = read(copy)
    assert saved["schema_version"] == Project.SCHEMA_VERSION  # an older release refuses the file
    assert [title["deinterlace"] for title in saved["project"]["titles"]] == ["off", "auto"]
    assert load_project(copy).titles[0].deinterlace is Deinterlace.OFF
    reopened = opened(editor, copy, file.parent)
    state = {each["id"]: each for each in reopened.state()["titles"]}
    assert state[film]["deinterlace"] == "off"


def test_the_look_of_the_subtitles_is_saved_in_the_schema_of_this_release_and_comes_back(
    editor: ModuleType, tmp_path: Path, sample_project: Project
) -> None:
    file = disc(tmp_path / "disc", sample_project)
    session = opened(editor, file, file.parent)
    session.apply("set_disc", {"field": "subtitle_outline", "value": "thick"})
    session.apply("set_disc", {"field": "subtitle_margin", "value": "high"})
    copy = tmp_path / "out.bdstyler"
    session.export(copy, file.parent)
    saved = read(copy)
    assert saved["schema_version"] == Project.SCHEMA_VERSION  # an older release refuses the file
    assert saved["project"]["disc"]["subtitle_outline"] == "thick"
    assert saved["project"]["disc"]["subtitle_margin"] == "high"
    loaded = load_project(copy)
    assert (loaded.disc.subtitle_outline.value, loaded.disc.subtitle_margin.value) == (
        "thick",
        "high",
    )
    reopened = opened(editor, copy, file.parent)
    assert reopened.state()["disc"]["subtitle_outline"] == "thick"
    assert reopened.state()["disc"]["subtitle_margin"] == "high"


def test_the_empty_slots_are_removed(editor: ModuleType) -> None:
    session = editor.Editor.new("series")
    session.apply("remove_empty_slots", {})
    assert session.state()["titles"] == [] and session.state()["empty_slots"] == 0


def test_an_empty_slot_is_added_and_the_next_video_fills_it(
    editor: ModuleType, tmp_path: Path, ffprobe: None
) -> None:
    session = editor.Editor.new("blank")
    slot = session.apply("add_slot", {})
    [title] = session.state()["titles"]
    assert (title["id"], title["name"], title["path"]) == (slot, "Vidéo 1", None)
    assert session.state()["empty_slots"] == 1

    session.undo()  # one change
    assert session.state()["titles"] == []
    session.redo()

    video = touch(tmp_path / "a.mkv").as_posix()
    assert session.apply("add_videos", {"paths": [video]})["added"] == []
    [title] = session.state()["titles"]
    assert (title["id"], title["path"]) == (slot, video)
    assert session.state()["empty_slots"] == 0


def test_the_chapters(editor: ModuleType, tmp_path: Path, ffprobe: None) -> None:
    session = editor.Editor.new("blank")
    video = touch(tmp_path / "a.mkv").as_posix()
    [film] = session.apply("add_videos", {"paths": [video]})["added"]

    def chapters() -> list[tuple[str, str]]:
        [title] = session.state()["titles"]
        return [(chapter["time"], chapter["name"]) for chapter in title["chapters"]]

    assert [time for time, _ in chapters()] == ["00:00:00.000", "00:05:00.000"]
    session.apply("add_chapter", {"title_id": film, "time": "00:02:00"})
    session.apply("add_chapter", {"title_id": film})  # after the last one
    assert [time for time, _ in chapters()] == [
        "00:00:00.000",
        "00:02:00.000",
        "00:05:00.000",
        "00:06:00.000",
    ]
    session.apply("edit_chapter", {"title_id": film, "index": 1, "name": "  Ensuite  "})
    session.apply("edit_chapter", {"title_id": film, "index": 1, "time": "00:07:00"})
    assert chapters()[-1] == ("00:07:00.000", "Ensuite")
    for refused in ("00:07:00", "00:10:00", "never"):
        with pytest.raises(ValueError):
            session.apply("add_chapter", {"title_id": film, "time": refused})
    session.apply("delete_chapter", {"title_id": film, "index": 0})
    assert chapters()[0][0] == "00:05:00.000"
    session.apply("auto_chapters", {"title_id": film, "minutes": 4})
    assert [time for time, _ in chapters()] == ["00:00:00.000", "00:04:00.000", "00:08:00.000"]
    session.apply("import_chapters", {"title_id": film})
    assert len(chapters()) == 2


def test_the_chapters_of_a_file(editor: ModuleType, tmp_path: Path, ffprobe: None) -> None:
    session = editor.Editor.new("blank")
    video = touch(tmp_path / "a.mkv").as_posix()
    [film] = session.apply("add_videos", {"paths": [video]})["added"]
    listed = tmp_path / "chapters.txt"
    chosen = {"title_id": film, "path": listed.as_posix()}

    def chapters() -> list[tuple[str, str]]:
        [title] = session.state()["titles"]
        return [(chapter["time"], chapter["name"]) for chapter in title["chapters"]]

    listed.write_text("00:00:00 Début\n00:02:00 Suite\n00:20:00\n", encoding="utf-8")
    [warning] = session.apply("import_chapter_file", chosen)["warnings"]
    assert "laissé de côté" in warning
    assert chapters() == [("00:00:00.000", "Début"), ("00:02:00.000", "Suite")]
    listed.write_text("00:00:00\n00:05:00\n", encoding="utf-8")
    assert session.apply("import_chapter_file", chosen)["warnings"] == []
    assert len(chapters()) == 2
    listed.write_text("0\n240\n", encoding="utf-8")  # no frame rate is known of this video
    with pytest.raises(editor.EditError, match="cadence"):
        session.apply("import_chapter_file", chosen)
    assert len(chapters()) == 2


def test_the_pictures_of_the_chapter_cards_follow_the_chapters(
    editor: ModuleType, tmp_path: Path, ffprobe: None
) -> None:
    session = editor.Editor.new("movie")
    film = session.state()["titles"][0]["id"]  # the slot of the movie
    session.apply("add_videos", {"paths": [touch(tmp_path / "a.mkv").as_posix()]})

    def pictures() -> list[int]:
        return [
            button.thumbnail_time_ms
            for menu in session.project.menus
            for button in menu.buttons()
            if button.thumbnail_title_id == film
        ]

    session.apply("auto_chapters", {"title_id": film, "minutes": 1})
    assert pictures() == [n * 60_000 + 1000 for n in range(6)]
    session.apply("edit_chapter", {"title_id": film, "index": 1, "time": "00:00:30"})
    assert pictures()[1] == 31_000
    menu = session.project.menus[1]
    [card] = [button for button in menu.buttons() if button.label == "Chapitre 2"]
    fifth = {"kind": "play_chapter", "title_id": film, "chapter_number": 5}
    session.apply("set_actions", {"menu_id": menu.id, "element_id": card.id, "actions": [fifth]})
    assert pictures()[1] == 241_000


def test_the_pop_up_menus_follow_and_the_cards_show_their_video(
    editor: ModuleType, tmp_path: Path, ffprobe: None
) -> None:
    session = editor.Editor.new("movie-bonuses")
    film, bonus = (title["id"] for title in session.state()["titles"][:2])
    name = session.state()["titles"][1]["name"]

    def popup() -> Menu:
        return session.project.get_title(film).popup

    def listed() -> list[str]:
        return [
            button.label
            for button in popup().buttons()
            if button.actions and button.actions[0].title_id == bonus
        ]

    session.apply("set_title", {"title_id": bonus, "field": "name", "value": "Making of"})
    assert listed() == ["Making of"]
    session.undo()
    assert listed() == [name]
    session.apply("assign_video", {"title_id": film, "path": touch(tmp_path / "a.mkv").as_posix()})
    assert "Son" in [each.text for each in popup().elements if isinstance(each, TextElement)]
    cards = [
        button
        for menu in session.project.menus
        for button in menu.buttons()
        if button.thumbnail_title_id == film
    ]
    assert cards and all(card.thumbnail_time_ms > 0 for card in cards)


def test_no_chapters_without_the_analysis(editor: ModuleType) -> None:
    session = editor.Editor.new("movie")
    slot = session.state()["titles"][0]["id"]
    with pytest.raises(editor.EditError):
        session.apply("auto_chapters", {"title_id": slot, "minutes": 5})
    with pytest.raises(editor.EditError):
        session.apply("import_chapters", {"title_id": slot})


def test_the_audio_tracks(editor: ModuleType, tmp_path: Path, ffprobe: None) -> None:
    session = editor.Editor.new("blank")
    video = touch(tmp_path / "a.mkv").as_posix()
    [film] = session.apply("add_videos", {"paths": [video]})["added"]

    def audio() -> list[tuple[int, bool, str, int | None]]:
        [title] = session.state()["titles"]
        return [
            (track["stream_index"], track["enabled"], track["language"], track["number"])
            for track in title["audio"]
        ]

    session.apply("set_audio", {"title_id": film, "stream_index": 2, "language": "spa"})
    session.apply("move_audio", {"title_id": film, "stream_index": 2, "delta": -1})
    assert audio() == [(2, True, "spa", 1), (1, True, "fre", 2)]
    session.apply("set_audio", {"title_id": film, "stream_index": 2, "enabled": False})
    assert audio() == [(2, False, "spa", None), (1, True, "fre", 1)]
    with pytest.raises(ValueError):  # the last checked track
        session.apply("set_audio", {"title_id": film, "stream_index": 1, "enabled": False})


def with_sounds(project: Project) -> Any:
    """The film of ``project`` was analysed: a DTS 5.1, and a mono FLAC that a disc cannot keep."""
    film = project.titles[0]
    film.media = MediaInfo(
        path=Path("films/demo.mkv"),
        duration_ms=3_600_000,
        video=VideoStreamInfo(index=0, codec="h264", width=1920, height=1080),
        audio=[
            AudioStreamInfo(
                index=1, codec="dts", channels=6, bit_rate=1_509_000, language="fre", profile="DTS"
            ),
            AudioStreamInfo(
                index=2,
                codec="flac",
                channels=1,
                language="eng",
                bit_depth=16,
                channel_layout="mono",
            ),
        ],
    )
    film.audio_tracks = media_import.audio_tracks_for(film.media)
    return film


def sounds(session: Any) -> list[tuple[int, str, str, str]]:
    """What the state says of the sound of each track of the film: its stream, the choice, what it
    becomes on the disc, and why the original cannot be kept.
    """
    [film, *_] = session.state()["titles"]
    return [(t["stream_index"], t["mode"], t["becomes"], t["why"]) for t in film["audio"]]


def test_the_sounds_past_the_thirty_second_are_said_to_be_left_out(
    editor: ModuleType, sample_project: Project, language: None
) -> None:
    i18n.install("fr")
    film = sample_project.titles[0]
    film.media = MediaInfo(
        path=Path("films/demo.mkv"),
        duration_ms=3_600_000,
        video=VideoStreamInfo(index=0, codec="h264", width=1920, height=1080),
        audio=[AudioStreamInfo(index=n, codec="ac3", channels=2) for n in range(1, 35)],
    )
    film.audio_tracks = media_import.audio_tracks_for(film.media)
    [state, *_] = editor.Editor(sample_project).state()["titles"]
    tracks = [(track["number"], track["becomes"] == "ignorée") for track in state["audio"]]
    assert tracks == [*((n, False) for n in range(1, 33)), (None, True), (None, True)]
    assert state["audio"][32]["why"] == "Un titre du disque a au plus 32 pistes audio."


def test_the_sound_of_an_audio_track_is_one_step_and_says_what_it_becomes(
    editor: ModuleType, sample_project: Project, language: None
) -> None:
    i18n.install("fr")
    film = with_sounds(sample_project)
    session = editor.Editor(sample_project)
    assert sounds(session) == [(1, "auto", "AC-3 5.1", ""), (2, "auto", "AC-3 stéréo", "")]
    session.apply("set_audio", {"title_id": film.id, "stream_index": 1, "audio_mode": "keep"})
    assert sounds(session)[0] == (1, "keep", "DTS 5.1 copiée", "")
    assert session.state()["can_undo"]
    session.apply("set_audio", {"title_id": film.id, "stream_index": 2, "audio_mode": "keep"})
    assert sounds(session)[1] == (
        2,
        "keep",
        "AC-3 stéréo",  # the wish stays, and the disc converts
        "piste mono : le disque la déclarerait en stéréo",
    )
    session.undo()
    assert sounds(session) == [(1, "keep", "DTS 5.1 copiée", ""), (2, "auto", "AC-3 stéréo", "")]
    session.undo()
    assert sounds(session)[0][1] == "auto" and not session.state()["can_undo"]
    session.redo()
    assert sounds(session)[0][1] == "keep"
    session.apply("set_audio", {"title_id": film.id, "stream_index": 1, "audio_mode": "auto"})
    assert sounds(session)[0] == (1, "auto", "AC-3 5.1", "")


def test_the_sound_of_a_track_that_is_not_burned_says_nothing(
    editor: ModuleType, sample_project: Project
) -> None:
    film = with_sounds(sample_project)
    session = editor.Editor(sample_project)
    session.apply("set_audio", {"title_id": film.id, "stream_index": 2, "audio_mode": "keep"})
    session.apply("set_audio", {"title_id": film.id, "stream_index": 2, "enabled": False})
    assert sounds(session)[1] == (2, "keep", "", "")  # the wish stays, nothing is said of it


def test_a_wrong_sound_is_refused_and_changes_nothing(
    editor: ModuleType, sample_project: Project
) -> None:
    film = with_sounds(sample_project)
    session = editor.Editor(sample_project)
    before = sounds(session)
    for mode in ("loud", "", "KEEP", "lpcm"):
        with pytest.raises(editor.EditError, match="unknown audio mode"):
            session.apply("set_audio", {"title_id": film.id, "stream_index": 1, "audio_mode": mode})
    with pytest.raises(KeyError):  # a stream that the title does not list
        session.apply("set_audio", {"title_id": film.id, "stream_index": 9, "audio_mode": "keep"})
    with pytest.raises(KeyError):
        session.apply("set_audio", {"title_id": "nowhere", "stream_index": 1, "audio_mode": "keep"})
    assert sounds(session) == before
    assert session.dirty is False and session.state()["can_undo"] is False
    session.apply("set_audio", {"title_id": film.id, "stream_index": 1, "audio_mode": "auto"})
    assert session.state()["can_undo"] is False  # nothing changes: no step


def test_the_sound_is_asked_with_the_language_and_the_check_of_a_track(
    editor: ModuleType, sample_project: Project
) -> None:
    film = with_sounds(sample_project)
    session = editor.Editor(sample_project)
    session.apply(
        "set_audio",
        {"title_id": film.id, "stream_index": 1, "language": "spa", "audio_mode": "keep"},
    )
    track = film.audio_tracks[0]
    assert (track.language, track.audio_mode) == ("spa", AudioMode.KEEP)
    assert track.enabled and film.audio_tracks[1].audio_mode is AudioMode.AUTO


@pytest.mark.parametrize("name", ["fr", "en", "de", "es", "it"])
def test_the_sounds_offered_are_the_words_of_the_desktop_panel(
    editor: ModuleType, sample_project: Project, name: str, language: None
) -> None:
    assert i18n.install(name) == name
    offered = editor.choices()["audio_modes"]
    assert [(each["key"], each["name"], each["hint"]) for each in offered] == [
        (option.value.value, option.name, option.tooltip) for option in AUDIO_MODE_OPTIONS
    ]
    assert [each["key"] for each in offered] == [mode.value for mode in AudioMode]
    film = with_sounds(sample_project)
    session = editor.Editor(sample_project)
    for each in reversed(offered):  # what Kotlin sends back is accepted
        session.apply(
            "set_audio", {"title_id": film.id, "stream_index": 1, "audio_mode": each["key"]}
        )
        assert sounds(session)[0][1] == each["key"]


def test_the_ac3_bit_rate_is_one_undo_step_and_the_plan_carries_it(
    editor: ModuleType, sample_project: Project
) -> None:
    film = with_sounds(sample_project)
    session = editor.Editor(sample_project)
    assert session.state()["disc"]["ac3_bit_rate"] == "auto"
    session.apply("set_disc", {"field": "ac3_bit_rate", "value": "384"})
    assert session.state()["disc"]["ac3_bit_rate"] == "384"
    assert sample_project.disc.ac3_bit_rate is Ac3BitRate.K384
    (converted, other) = compile_project(sample_project).titles[0].audio
    assert (converted.bit_rate, other.bit_rate) == (384_000, 384_000)
    session.undo()  # the project is another object after an undo
    assert session.project.disc.ac3_bit_rate is Ac3BitRate.AUTO
    assert compile_project(session.project).titles[0].audio[0].bit_rate is None
    assert film.audio_tracks  # the tracks are not touched by the rate
    assert not session.state()["can_undo"]


def test_the_phone_asks_for_the_original_sound_and_a_rate_and_the_plan_has_both(
    editor: ModuleType, sample_project: Project
) -> None:
    """The two choices of the sound of #7, made as the application makes them (EXPERIMENTAL
    original sound): the DTS is kept as it is and takes no rate; the track that is converted takes
    the rate of the disc; undoing the rate leaves the kept sound.
    """
    film = with_sounds(sample_project)
    session = editor.Editor(sample_project)
    session.apply("set_disc", {"field": "ac3_bit_rate", "value": "384"})
    session.apply("set_audio", {"title_id": film.id, "stream_index": 1, "audio_mode": "keep"})
    (kept, converted) = compile_project(session.project).titles[0].audio
    assert (kept.codec, kept.copy, kept.bit_rate, kept.channels) == ("dts", True, None, 6)
    assert (converted.codec, converted.copy, converted.bit_rate) == ("ac3", False, 384_000)
    session.undo()  # the sound
    session.undo()  # the rate
    for track in compile_project(session.project).titles[0].audio:
        assert (track.codec, track.copy, track.bit_rate) == ("ac3", False, None)
    assert not session.state()["can_undo"]


@pytest.mark.parametrize("value", ["999", "", "AUTO", "384k", "0"])
def test_a_bit_rate_that_is_not_offered_is_refused(editor: ModuleType, value: str) -> None:
    session = editor.Editor.new("movie")
    with pytest.raises(ValueError):
        session.apply("set_disc", {"field": "ac3_bit_rate", "value": value})
    assert session.state()["disc"]["ac3_bit_rate"] == "auto"
    assert session.state()["can_undo"] is False


def with_ac3_and_dts(project: Project) -> Any:
    """The film of ``project`` was analysed: an AC-3 5.1 that a disc copies, and a DTS 5.1 that the
    user keeps (a sound that the loudness of the disc never touches).
    """
    film = with_sounds(project)
    assert film.media is not None
    film.media.audio[1] = AudioStreamInfo(
        index=2, codec="ac3", channels=6, bit_rate=448_000, language="eng"
    )
    film.audio_tracks = media_import.audio_tracks_for(film.media)
    film.audio_tracks[0].audio_mode = AudioMode.KEEP
    return film


def test_the_loudness_is_one_undo_step_and_the_plan_carries_it(
    editor: ModuleType, sample_project: Project
) -> None:
    with_ac3_and_dts(sample_project)
    session = editor.Editor(sample_project)
    assert session.state()["disc"]["normalize_loudness"] == "off"
    assert not compile_project(sample_project).normalize_loudness
    session.apply("set_disc", {"field": "normalize_loudness", "value": "on"})
    assert session.state()["disc"]["normalize_loudness"] == "on"
    assert sample_project.disc.normalize_loudness is True
    plan = compile_project(sample_project)
    assert plan.normalize_loudness is True
    assert [issue.code for issue in plan.warnings if "loudness" in issue.code] == [
        "title.audio_reencoded_loudness"
    ]
    assert session.state()["can_undo"]
    session.undo()  # the project is another object after an undo
    assert session.project.disc.normalize_loudness is False
    assert session.state()["disc"]["normalize_loudness"] == "off"
    assert not compile_project(session.project).normalize_loudness
    assert not session.state()["can_undo"]
    session.redo()
    assert session.state()["disc"]["normalize_loudness"] == "on"
    assert session.project.disc.normalize_loudness is True


def test_the_loudness_changes_nothing_else_of_the_disc(
    editor: ModuleType, sample_project: Project
) -> None:
    session = editor.Editor(sample_project)
    before = session.state()["disc"]
    session.apply("set_disc", {"field": "normalize_loudness", "value": "on"})
    assert session.state()["disc"] == {**before, "normalize_loudness": "on"}


def test_the_box_behind_the_subtitles_is_set_and_undone_like_any_setting(
    editor: ModuleType, sample_project: Project
) -> None:
    """EXPERIMENTAL box (#10): off by default, on and off through ``set_disc`` with the keys of the
    core's toggle, one undo step, nothing else of the disc touched.
    """
    session = editor.Editor(sample_project)
    before = session.state()["disc"]
    assert before["subtitle_box"] == "off" and sample_project.disc.subtitle_box is False
    session.apply("set_disc", {"field": "subtitle_box", "value": "on"})
    assert session.state()["disc"] == {**before, "subtitle_box": "on"}
    assert sample_project.disc.subtitle_box is True and session.state()["can_undo"]
    session.undo()
    assert session.project.disc.subtitle_box is False
    assert session.state()["disc"]["subtitle_box"] == "off" and not session.state()["can_undo"]
    session.redo()
    assert session.project.disc.subtitle_box is True


@pytest.mark.parametrize("value", ["maybe", "", "ON", "true", "1", "yes", "True", "on "])
def test_a_box_that_is_not_on_or_off_is_refused(editor: ModuleType, value: str) -> None:
    session = editor.Editor.new("movie")
    with pytest.raises(editor.EditError, match="not on or off"):
        session.apply("set_disc", {"field": "subtitle_box", "value": value})
    assert session.state()["disc"]["subtitle_box"] == "off" and not session.state()["can_undo"]


def test_the_box_options_are_the_words_of_the_desktop_box_in_each_language(
    editor: ModuleType, language: None
) -> None:
    for name in ("fr", "en", "de", "es", "it"):
        i18n.install(name)
        offered = editor.choices()["subtitle_box_options"]
        assert offered == [{"key": key, "name": text} for key, text in SUBTITLE_BOX.options()]
        assert [each["key"] for each in offered] == ["off", "on"]
        assert all(each["name"] for each in offered)


def test_the_box_is_saved_in_the_schema_of_this_release_and_comes_back(
    editor: ModuleType, tmp_path: Path, sample_project: Project
) -> None:
    file = disc(tmp_path / "disc", sample_project)
    session = opened(editor, file, file.parent)
    session.apply("set_disc", {"field": "subtitle_box", "value": "on"})
    copy = tmp_path / "out.bdstyler"
    session.export(copy, file.parent)
    saved = read(copy)
    assert saved["schema_version"] == Project.SCHEMA_VERSION  # an older release refuses the file
    assert saved["project"]["disc"]["subtitle_box"] is True
    assert load_project(copy).disc.subtitle_box is True
    assert opened(editor, copy, file.parent).state()["disc"]["subtitle_box"] == "on"


def test_the_plan_of_the_phone_warns_about_the_box_that_the_desktop_would(
    editor: ModuleType, sample_project: Project, tmp_path: Path
) -> None:
    """The warning is the plan's: the disc screen lists it with the others."""
    srt = tmp_path / "film.fr.srt"
    srt.write_text("1\n00:00:01,000 --> 00:00:02,000\nBonjour\n", encoding="utf-8")
    sample_project.titles[0].subtitle_tracks = [SubtitleTrack(path=srt, language="fre")]
    session = editor.Editor(sample_project)
    session.apply("set_disc", {"field": "subtitle_box", "value": "on"})
    codes = [issue.code for issue in compile_project(session.project).warnings]
    assert "disc.subtitle_box_experimental" in codes


@pytest.mark.parametrize("value", ["maybe", "", "ON", "true", "1", "yes", "True", "on "])
def test_a_loudness_that_is_not_on_or_off_is_refused(editor: ModuleType, value: str) -> None:
    session = editor.Editor.new("movie")
    with pytest.raises(editor.EditError, match="not on or off"):
        session.apply("set_disc", {"field": "normalize_loudness", "value": value})
    assert session.state()["disc"]["normalize_loudness"] == "off"
    assert session.state()["can_undo"] is False


def test_the_loudness_options_are_the_words_of_the_desktop_box_in_each_language(
    editor: ModuleType, language: None
) -> None:
    session = editor.Editor.new("movie")
    for name in ("fr", "en", "de", "es", "it"):
        i18n.install(name)
        offered = editor.choices()["normalize_loudness_options"]
        assert offered == [{"key": key, "name": text} for key, text in NORMALIZE_LOUDNESS.options()]
        assert [each["key"] for each in offered] == ["off", "on"]
        assert all(each["name"] for each in offered)
        for each in offered:  # every key that is offered is one that the editor accepts
            session.apply("set_disc", {"field": "normalize_loudness", "value": each["key"]})
            assert session.state()["disc"]["normalize_loudness"] == each["key"]
    i18n.install("fr")
    assert [each["name"] for each in editor.choices()["normalize_loudness_options"]] == [
        "Non",
        "Oui",
    ]


def test_the_sound_says_what_it_becomes_with_the_loudness_set(
    editor: ModuleType, sample_project: Project, language: None
) -> None:
    i18n.install("fr")
    with_ac3_and_dts(sample_project)
    session = editor.Editor(sample_project)
    assert [sound[2] for sound in sounds(session)] == ["DTS 5.1 copiée", "copiée"]
    session.apply("set_disc", {"field": "normalize_loudness", "value": "on"})
    assert [sound[2] for sound in sounds(session)] == [
        "DTS 5.1 copiée",  # a sound that is kept is never touched
        "AC-3 5.1, ré-encodée pour en régler le volume",
    ]
    i18n.install("en")
    assert sounds(session)[1][2] == "AC-3 5.1, encoded again to set the volume"
    session.undo()
    assert [sound[2] for sound in sounds(session)] == ["DTS 5.1 copied", "copied"]


def test_the_lines_of_a_title_say_that_its_ac3_is_encoded_again_with_the_loudness_set(
    editor: ModuleType, sample_project: Project, language: None
) -> None:
    """The Titles tab prints these lines: they must follow the switch like the rows of the sound."""
    i18n.install("fr")
    with_ac3_and_dts(sample_project)
    session = editor.Editor(sample_project)

    def details() -> str:
        [film, *_] = session.state()["titles"]
        return "\n".join(film["details"])

    assert "ré-encodée pour en régler le volume" not in details()
    session.apply("set_disc", {"field": "normalize_loudness", "value": "on"})
    assert "ré-encodée pour en régler le volume, avec une petite perte" in details()
    i18n.install("en")
    assert "encoded again to set its volume, with a small loss" in details()
    session.undo()
    assert "to set its volume" not in details()


def test_the_details_of_a_copied_interlaced_title_say_that_its_fields_are_copied(
    editor: ModuleType, sample_project: Project, language: None
) -> None:
    """The Titles tab prints the lines of the report: the format of the copy and its fields."""
    i18n.install("fr")
    sample_project.disc.frame_rate = FPS_25
    film = sample_project.titles[0]
    film.media = MediaInfo(
        path=Path("films/demo.mkv"),
        duration_ms=3_600_000,
        video=VideoStreamInfo(
            index=0,
            codec="h264",
            profile="High",
            level="4.1",
            width=1920,
            height=1080,
            frame_rate=FPS_25,
            average_frame_rate=FPS_25,
            scan_type=ScanType.INTERLACED,
            field_order=FieldOrder.TFF,
            pixel_format="yuv420p",
        ),
        audio=[AudioStreamInfo(index=1, codec="ac3", channels=6, bit_rate=448_000)],
    )
    film.encoding = EncodingMode.REMUX
    session = editor.Editor(sample_project)

    def details() -> str:
        [film, *_] = session.state()["titles"]
        return "\n".join(film["details"])

    assert "copiée sans ré-encodage (1920×1080 entrelacé à 25 i/s) si son examen" in details()
    assert "Désentrelacement : aucun : les trames de la source entrelacée sont copiées" in details()
    i18n.install("en")
    assert "copied without re-encoding (1920×1080 interlaced at 25 fps) if its check" in details()
    assert "Deinterlacing: none: the fields of the interlaced source are copied" in details()
    # asking for the deinterlacing refuses the copy, and the lines say what is done instead
    session.apply("set_title", {"title_id": film.id, "field": "deinterlace", "value": "on"})
    assert "re-encoded, cannot be copied: deinterlacing requested" in details()
    assert "Deinterlacing: deinterlaced when encoding (bwdif)" in details()
    session.undo()
    assert "copied without re-encoding (1920×1080 interlaced at 25 fps)" in details()


def test_the_subtitles(editor: ModuleType, tmp_path: Path, ffprobe: None) -> None:
    session = editor.Editor.new("blank")
    video = touch(tmp_path / "a.mkv").as_posix()
    [film] = session.apply("add_videos", {"paths": [video]})["added"]
    srt = touch(tmp_path / "a.en.srt").as_posix()

    def subtitles() -> list[tuple[bool, str, bool, bool]]:
        [title] = session.state()["titles"]
        return [
            (track["enabled"], track["language"], track["default"], track["file"])
            for track in title["subtitles"]
        ]

    session.apply("add_subtitle_file", {"title_id": film, "path": srt})
    session.apply("add_subtitle_file", {"title_id": film, "path": srt})  # once is enough
    assert subtitles() == [(True, "fre", False, False), (True, "eng", False, True)]
    session.apply("default_subtitle", {"title_id": film, "position": 1})
    assert subtitles()[1] == (True, "eng", True, True)
    session.apply("set_subtitle", {"title_id": film, "position": 1, "enabled": False})
    assert subtitles()[1] == (False, "eng", False, True)  # no longer at startup
    with pytest.raises(ValueError):
        session.apply("default_subtitle", {"title_id": film, "position": 1})
    session.apply("set_subtitle", {"title_id": film, "position": 0, "enabled": True})
    session.apply("set_subtitle", {"title_id": film, "position": 0, "language": "ger"})
    session.apply("move_subtitle", {"title_id": film, "position": 1, "delta": -1})
    assert subtitles() == [(False, "eng", False, True), (True, "ger", False, False)]
    with pytest.raises(ValueError):  # a track of the video is unchecked, not removed
        session.apply("remove_subtitle", {"title_id": film, "position": 1})
    session.apply("remove_subtitle", {"title_id": film, "position": 0})
    session.apply("default_subtitle", {"title_id": film})
    assert subtitles() == [(True, "ger", False, False)]


# --------------------------------------------------------------------------- #
# Disc and colors
# --------------------------------------------------------------------------- #
def test_the_disc_settings(editor: ModuleType) -> None:
    session = editor.Editor.new("movie")
    choices = editor.choices()
    offered = {
        "frame_rate": choices["frame_rates"],
        "disc_type": choices["disc_types"],
        "video_quality": choices["video_qualities"],
        "subtitle_size": choices["subtitle_sizes"],
        "subtitle_color": choices["subtitle_colors"],
        "subtitle_outline": choices["subtitle_outlines"],
        "subtitle_margin": choices["subtitle_margins"],
        "subtitle_box": choices["subtitle_box_options"],
        "ac3_bit_rate": choices["ac3_bit_rates"],
        "normalize_loudness": choices["normalize_loudness_options"],
        "video_format": choices["video_formats"],  # last: it takes the rate and the menus along
    }
    for field, values in offered.items():
        for value in values:
            session.apply("set_disc", {"field": field, "value": value["key"]})
            assert session.state()["disc"][field] == value["key"]
            assert value["name"]
    session.apply("set_disc", {"field": "volume_label", "value": "SUMMER"})
    assert session.state()["disc"]["volume_label"] == "SUMMER"
    with pytest.raises(editor.EditError):
        session.apply("set_disc", {"field": "menu_resolution", "value": "1080p"})
    with pytest.raises(ValueError):
        session.apply("set_disc", {"field": "disc_type", "value": "dvd"})
    for field in ("subtitle_outline", "subtitle_margin"):
        with pytest.raises(ValueError):  # a value of the lists only
            session.apply("set_disc", {"field": field, "value": "huge"})
    title = session.state()["titles"][0]["id"]
    session.apply("set_first_play", {"action": {"kind": "jump_title", "title_id": title}})
    assert session.state()["first_play"]["kind"] == "jump_title"


def test_a_menu_can_be_burned_when_it_is_the_size_of_the_disc(
    editor: ModuleType, sample_project: Project
) -> None:
    def burnable() -> list[bool]:
        return [menu["burnable"] for menu in editor.Editor(sample_project).state()["menus"]]

    assert burnable() == [True] * len(sample_project.menus)
    sample_project.menus[0].resolution = MenuResolution.HD_720  # a menu of 1.1, on a 1080 disc
    state = editor.Editor(sample_project).state()["menus"][0]
    assert (state["width"], state["height"], state["burnable"]) == (1280, 720, False)
    assert burnable()[1:] == [True] * (len(sample_project.menus) - 1)
    sample_project.disc.video_format = VideoFormat.HD_720  # the disc follows: it is the other way
    assert burnable()[0] is True
    assert not any(burnable()[1:])


def test_the_frame_rates_are_the_three_that_a_disc_can_have(
    editor: ModuleType, language: None
) -> None:
    for name, labels in (
        ("fr", ["23.976 i/s", "25 i/s", "29.97 i/s"]),
        ("en", ["23.976 fps", "25 fps", "29.97 fps"]),
    ):
        i18n.install(name)
        rates = editor.choices()["frame_rates"]
        assert [rate["key"] for rate in rates] == ["24000/1001", "25/1", "30000/1001"]  # no 24
        assert [rate["name"] for rate in rates] == labels
        assert all(set(rate) == {"key", "name"} for rate in rates)  # what Kotlin reads
    session = editor.Editor.new("movie")
    assert session.state()["disc"]["frame_rate"] == "24000/1001"


def test_the_frame_rate_is_one_undo_step(editor: ModuleType) -> None:
    session = editor.Editor.new("movie")
    session.apply("set_disc", {"field": "frame_rate", "value": "25/1"})
    assert session.state()["disc"]["frame_rate"] == "25/1"
    assert session.project.disc.frame_rate == FrameRate(25)
    assert session.state()["can_undo"] and session.dirty
    session.undo()
    assert session.state()["disc"]["frame_rate"] == "24000/1001"
    assert not session.state()["can_undo"] and not session.dirty
    session.redo()
    assert session.state()["disc"]["frame_rate"] == "25/1"
    session.apply("set_disc", {"field": "frame_rate", "value": "25/1"})  # already so: no step
    session.undo()
    assert session.state()["disc"]["frame_rate"] == "24000/1001"


def at_25(editor: ModuleType) -> Any:
    """A 1080 disc at 25 pictures a second, whose menus are of the size of the disc."""
    session = editor.Editor.new("movie")
    session.apply("set_disc", {"field": "frame_rate", "value": "25/1"})
    return session


def disc_state(session: Any) -> tuple[str, str, list[tuple[int, int, bool]]]:
    """The format, the rate, and the size and ``burnable`` of each menu, as the phone reads them."""
    state = session.state()
    return (
        state["disc"]["video_format"],
        state["disc"]["frame_rate"],
        [(menu["width"], menu["height"], menu["burnable"]) for menu in state["menus"]],
    )


def test_the_video_formats_have_their_own_frame_rates(editor: ModuleType, language: None) -> None:
    for name, unit in (("fr", "i/s"), ("en", "fps")):
        i18n.install(name)
        choices = editor.choices()
        assert [each["key"] for each in choices["video_formats"]] == ["1080", "720"]
        assert all(
            set(each) == {"key", "name"} and each["name"] for each in choices["video_formats"]
        )
        assert [each["key"] for each in choices["frame_rates_1080"]] == [
            "24000/1001",
            "25/1",
            "30000/1001",
        ]
        assert [(each["key"], each["name"]) for each in choices["frame_rates_720"]] == [
            ("24000/1001", f"23.976 {unit}"),
            ("50/1", f"50 {unit}"),
            ("60000/1001", f"59.94 {unit}"),
        ]
        assert choices["frame_rates"] == choices["frame_rates_1080"]  # what the lists read today
    assert editor.choices()["video_formats"][1]["name"].startswith("720p")  # 720p, experimental


def test_a_new_disc_is_a_1080_disc(editor: ModuleType) -> None:
    session = editor.Editor.new("movie")
    video_format, rate, menus = disc_state(session)
    assert (video_format, rate) == ("1080", "24000/1001")
    assert menus and all(menu == (1920, 1080, True) for menu in menus)


def test_the_video_format_takes_the_rate_and_the_menus_in_one_undo_step(
    editor: ModuleType,
) -> None:
    session = at_25(editor)
    before = disc_state(session)
    count = len(session.project.menus)
    session.apply("set_disc", {"field": "video_format", "value": "720"})
    video_format, rate, menus = disc_state(session)
    assert (video_format, rate) == ("720", "50/1")  # 25 became 50
    assert menus == [(1280, 720, True)] * count
    for menu in session.project.menus:  # what it holds went with it
        assert all(
            element.rect.x + element.rect.width <= 1280
            and element.rect.y + element.rect.height <= 720
            for element in menu.elements
        )
    assert session.dirty
    session.undo()  # one step: the format, the rate and every menu
    assert disc_state(session) == before
    session.redo()
    assert disc_state(session) == (video_format, rate, menus)
    session.apply("set_disc", {"field": "video_format", "value": "720"})  # already so: no step
    session.undo()
    assert disc_state(session) == before  # one undo, as if the format had never been chosen
    session.undo()
    assert disc_state(session)[:2] == ("1080", "24000/1001")  # the step before: the rate, alone
    assert not session.state()["can_undo"]


def test_the_other_way_gives_the_rate_of_the_same_cadence_back(editor: ModuleType) -> None:
    session = at_25(editor)
    session.apply("set_disc", {"field": "video_format", "value": "720"})
    session.apply("set_disc", {"field": "frame_rate", "value": "60000/1001"})
    session.apply("set_disc", {"field": "video_format", "value": "1080"})
    video_format, rate, menus = disc_state(session)
    assert (video_format, rate) == ("1080", "30000/1001")  # 59.94 -> 29.97
    assert all(menu == (1920, 1080, True) for menu in menus)


def test_a_rate_is_chosen_among_those_of_the_format_of_the_disc(editor: ModuleType) -> None:
    session = at_25(editor)
    for value in ("50/1", "60000/1001"):  # a 720 rate on a 1080 disc
        with pytest.raises(editor.EditError, match=f"unsupported frame rate: {value}"):
            session.apply("set_disc", {"field": "frame_rate", "value": value})
    assert disc_state(session)[:2] == ("1080", "25/1")
    session.apply("set_disc", {"field": "video_format", "value": "720"})
    before = disc_state(session)
    for value in ("25/1", "30000/1001", "24/1"):  # the 1080 rates, and one no disc has
        with pytest.raises(ValueError, match="frame rate"):
            session.apply("set_disc", {"field": "frame_rate", "value": value})
    assert disc_state(session) == before  # refused: nothing changed, nothing to undo
    session.apply("set_disc", {"field": "frame_rate", "value": "60000/1001"})
    assert disc_state(session)[:2] == ("720", "60000/1001")
    session.apply("set_disc", {"field": "frame_rate", "value": "24000/1001"})  # on both
    assert disc_state(session)[:2] == ("720", "24000/1001")


def test_an_unknown_video_format_is_refused_and_changes_nothing(editor: ModuleType) -> None:
    session = at_25(editor)
    before = session.state()
    for value in ("480", "1080p", "", "720p"):
        with pytest.raises(ValueError):
            session.apply("set_disc", {"field": "video_format", "value": value})
    assert session.state() == before


def test_a_menu_follows_the_disc_and_cannot_be_given_another_size(
    editor: ModuleType, sample_project: Project
) -> None:
    session = editor.Editor(sample_project)  # a 1080 disc
    menu = session.project.menus[0].id
    with pytest.raises(editor.EditError, match="follows the disc format"):
        session.apply("set_menu", {"menu_id": menu, "field": "resolution", "value": "1280x720"})
    assert session.project.menus[0].resolution is MenuResolution.HD_1080
    assert not session.state()["can_undo"]
    session.project.disc.video_format = VideoFormat.HD_720  # a project of another disc
    assert [m["burnable"] for m in session.state()["menus"]] == [False, False]
    session.apply("set_menu", {"menu_id": menu, "field": "resolution", "value": "1280x720"})
    first, second = session.state()["menus"]
    assert (first["burnable"], first["width"]) == (True, 1280)
    assert not second["burnable"]  # the others: not asked
    session.undo()
    assert not session.state()["menus"][0]["burnable"]


def test_the_size_of_the_menus_is_not_a_setting_of_the_disc(editor: ModuleType) -> None:
    session = editor.Editor.new("movie")
    with pytest.raises(editor.EditError):  # it follows the video format
        session.apply("set_disc", {"field": "menu_resolution", "value": "1280x720"})
    assert not session.state()["can_undo"]


@pytest.mark.parametrize(
    "value", ["24/1", "50/1", "60000/1001", "30/1", "abc", "", "0", "1/0", "1e400"]
)
def test_a_frame_rate_that_a_disc_cannot_have_is_refused(editor: ModuleType, value: str) -> None:
    # the disc writer refuses these: the editor does not let the project hold one
    session = editor.Editor.new("movie")
    before = session.state()
    with pytest.raises(ValueError):
        session.apply("set_disc", {"field": "frame_rate", "value": value})
    assert session.state() == before
    assert not session.state()["can_undo"] and not session.dirty


def test_a_project_saved_at_24_fps_is_shown_and_can_be_changed(
    editor: ModuleType, tmp_path: Path
) -> None:
    # written by the application before the table was the writer's: it opens, says 24, and
    # one of the three can be chosen (the disc is refused only when it is compiled)
    project = build_template("movie")
    project.disc.frame_rate = FrameRate(24)
    file = disc(tmp_path, project)
    session = editor.Editor.open(
        file, file_name="disc.bdstyler", uri="content://x", folder=tmp_path
    )
    assert session.state()["disc"]["frame_rate"] == "24/1"
    assert "24/1" not in [rate["key"] for rate in editor.choices()["frame_rates"]]
    session.apply("set_disc", {"field": "frame_rate", "value": "24000/1001"})
    assert session.project.disc.frame_rate == FrameRate(24000, 1001)


@pytest.mark.parametrize("language", ["fr", "en", "de"])
def test_the_choices_come_from_the_core_table(editor: ModuleType, language: str) -> None:
    before = i18n.current_language()
    try:
        i18n.install(language)
        choices = editor.choices()
        for name, each in {
            "disc_types": DISC_TYPE,
            "video_qualities": VIDEO_QUALITY,
            "subtitle_sizes": SUBTITLE_SIZE,
            "subtitle_colors": SUBTITLE_COLOR,
            "subtitle_outlines": SUBTITLE_OUTLINE,
            "subtitle_margins": SUBTITLE_MARGIN,
            "frame_rates": FRAME_RATE,
            "ac3_bit_rates": AC3_BIT_RATE,
        }.items():
            assert [(c["key"], c["name"]) for c in choices[name]] == [
                (option.key, tr(option.label)) for option in each.options
            ]
            assert all(set(c) == {"key", "name"} for c in choices[name])
        if language == "fr":  # what Android has always offered
            assert [(c["key"], c["name"]) for c in choices["video_qualities"]] == [
                ("standard", "Qualité standard (CRF 19)"),
                ("high", "Haute qualité (CRF 17)"),
                ("fit", "Ajustée au disque"),
            ]
        if language == "en":
            assert [c["name"] for c in choices["disc_types"]] == [
                "BD-25 (25 GB, one layer)",
                "BD-50 (50 GB, two layers)",
                "DVD-5 AVCHD (4.7 GB, one layer)",
                "DVD-9 AVCHD (8.5 GB, two layers)",
            ]
    finally:
        i18n.install(before)


def test_the_choices_name_every_template_shape_and_language(editor: ModuleType) -> None:
    choices = editor.choices()
    assert [each["key"] for each in choices["templates"]] == [t.key for t in templates()]
    assert {each["key"] for each in choices["shapes"]} == {shape.value for shape in ShapeKind}
    codes = [each["code"] for each in choices["languages"]]
    assert len(codes) == len(set(codes)) and {"und", "fre", "eng"} <= set(codes)
    session = editor.Editor.new("blank")
    for template in choices["templates"]:
        for variant in [None, *(v["key"] for v in template["variants"])]:
            assert editor.Editor.new(template["key"], variant).state()["menus"]
    with pytest.raises(KeyError):
        editor.Editor.new("movie", "no-such-variant")
    assert session.state()["variants"] == []


def fills(session: Any) -> set[str]:
    return {
        element["style"]["normal"]["fill"]
        for menu in session.state()["menus"]
        for element in menu["elements"]
        if element["kind"] == "button"
    }


def current(session: Any) -> list[str]:
    return [v["key"] for v in session.state()["variants"] if v["current"]]


@pytest.mark.parametrize("recorded", [True, False])
def test_the_colors_of_a_template(editor: ModuleType, recorded: bool) -> None:
    project = build_template("wedding", "blush")
    if not recorded:  # as a project made by BDStyler before 0.14
        project.coloring = None
    session = editor.Editor(project)
    assert [v["key"] for v in session.state()["variants"]] == ["ivory", "blush", "sage"]
    assert current(session) == ["blush"]
    blush = fills(session)
    session.apply("use_variant", {"variant": "sage"})
    assert current(session) == ["sage"] and fills(session) != blush
    assert session.project.coloring is not None
    session.undo()
    assert current(session) == ["blush"] and fills(session) == blush


def test_a_color_replaced_everywhere(editor: ModuleType) -> None:
    session = editor.Editor.new("movie")
    palette = session.state()["palette"]
    assert palette and all(entry["count"] > 0 for entry in palette)
    old = palette[0]["color"]
    session.apply("replace_color", {"old": old, "new": "#00FF00"})
    colors = {entry["color"] for entry in session.state()["palette"]}
    assert "#00FF00" in colors and old not in colors


def test_no_variant_without_a_template(editor: ModuleType, sample_project: Project) -> None:
    session = editor.Editor(sample_project)
    assert session.state()["variants"] == []
    with pytest.raises(editor.EditError):
        session.apply("use_variant", {"variant": "red"})


def test_the_choices_of_the_properties_are_those_of_the_model(editor: ModuleType) -> None:
    choices = editor.choices()
    expected = {
        "encodings": EncodingMode,
        "deinterlaces": Deinterlace,
        "action_kinds": ActionKind,
        "background_kinds": BackgroundKind,
        "fits": FitMode,
        "aligns": TextAlign,
        "button_states": ButtonState,
        "directions": Direction,
    }
    for key, values in expected.items():
        assert [each["key"] for each in choices[key]] and {
            each["key"] for each in choices[key]
        } == {value.value for value in values}
        assert all(each["name"] for each in choices[key])
    project = Project.new("Order")
    project.menus[0].elements = [TextElement(id="a"), TextElement(id="b")]
    session = editor.Editor(project)
    menu_id = project.menus[0].id
    where = {"menu_id": menu_id, "element_ids": ["a"]}
    for order in choices["orders"]:
        session.apply("reorder_elements", {**where, "mode": order["key"]})
    for alignment in choices["alignments"]:
        session.apply("align_elements", {**where, "mode": alignment["key"]})
    assert [each["key"] for each in choices["distributions"]] == ["horizontal", "vertical"]
    for distribution in choices["distributions"]:
        session.apply("distribute_elements", {**where, "axis": distribution["key"]})


@pytest.mark.parametrize("name", ["fr", "en", "de", "es", "it"])
def test_the_deinterlacing_is_offered_in_the_order_and_the_words_of_the_desktop_table(
    editor: ModuleType, name: str, language: None
) -> None:
    assert i18n.install(name) == name
    offered = editor.choices()["deinterlaces"]
    assert offered == [
        {"key": option.value.value, "name": option.name} for option in DEINTERLACE_OPTIONS
    ]
    assert [each["key"] for each in offered] == [value.value for value in Deinterlace]
    i18n.install("en")
    assert [each["name"] for each in editor.choices()["deinterlaces"]] == [
        "Automatic (from the analysis)",
        "Do not deinterlace",
        "Always deinterlace",
        "Native 1080i (experimental)",
    ]


# --------------------------------------------------------------------------- #
# Compiling
# --------------------------------------------------------------------------- #
def test_a_disc_of_videos_opens_in_the_editor(
    editor: ModuleType, tmp_path: Path, ffprobe: None
) -> None:
    from bdstyler_android import films_disc

    work = tmp_path / "disc"
    video = touch(tmp_path / "DCIM" / "clip.mp4")
    planned = films_disc.plan_disc([video], "movie", work)
    text = planned["texts"][0]
    recovery = tmp_path / "recovery"

    session = editor.Editor.prepared(work, "SUMMER", {text["id"]: "Été"}, recovery=recovery)
    state = session.state()
    assert (state["name"], state["disc"]["volume_label"]) == ("SUMMER", "SUMMER")
    assert state["dirty"] and state["file_name"] is None
    assert any(
        element.get("text") == "Été" or element.get("label") == "Été"
        for menu in state["menus"]
        for element in menu["elements"]
    )
    assert state["titles"][0]["path"] == video.as_posix()
    assert [each["session"] for each in editor.recoverable(recovery)] == [session.session]


def test_the_texts_that_a_disc_sends_back_unchanged_keep_following_their_video(
    editor: ModuleType, tmp_path: Path, ffprobe: None
) -> None:
    from bdstyler_android import films_disc

    work = tmp_path / "disc"
    video = touch(tmp_path / "DCIM" / "clip.mp4")
    planned = films_disc.plan_disc([video], "movie", work)
    texts = {item["id"]: item["text"] for item in planned["texts"]}
    saved = load_project(work / films_disc.PROJECT_FILE)
    linked = {
        element.id
        for menu in saved.menus
        for element in menu.elements
        if getattr(element, "name_title_id", None) is not None
    }
    assert linked and set(texts) - linked
    typed = next(each for each in texts if each not in linked)

    session = editor.Editor.prepared(
        work, "SUMMER", texts | {typed: "Été"}, recovery=tmp_path / "recovery"
    )

    elements = {e.id: e for menu in session.project.menus for e in menu.elements}
    assert all(elements[each].name_title_id is not None for each in linked)


def test_what_the_compilation_reads(
    editor: ModuleType, tmp_path: Path, sample_project: Project
) -> None:
    file = disc(tmp_path / "disc", sample_project)
    session = opened(editor, file, file.parent)
    work = tmp_path / "work"
    touch(work / "left over")

    checked = session.check(work)
    assert set(checked) == {"errors", "warnings", "size_bound", "room"}
    (file.parent / "films/bonus.mp4").unlink()
    assert any("bonus.mp4" in error for error in session.check(work)["errors"])

    assert session.write_copy(work) == sample_project.name
    assert [child.name for child in work.iterdir()] == ["project.bdstyler"]
    copy = load_project(work / "project.bdstyler")
    assert copy.titles[0].source_path == file.parent / "films/demo.mkv"
    assert session.state()["dirty"] is False  # the copy is not a save


def test_the_gauge_of_the_disc_says_how_full_the_disc_may_get(
    editor: ModuleType, tmp_path: Path, ffprobe: None
) -> None:
    """What the toolbar of the tablet shows: the disc and its pictures, what it holds, the most the
    project may take, and how that reads; as the size gauge of the desktop says it.
    """
    session = editor.Editor.new("direct-play")
    empty = session.usage()
    assert (empty["level"], empty["size_bound"], empty["fraction"]) == ("incomplete", None, None)
    assert empty["problem"] and empty["lines"]  # the film has no video yet: it says so
    assert (empty["disc"], empty["picture"], empty["room"]) == ("BD-25", "1080p", 25_025_314_816)

    session.apply("add_videos", {"paths": [str(touch(tmp_path / "film.mkv"))]})
    film = session.state()["titles"][0]["id"]
    for minute in range(6, 10):  # the buttons of the template ask for the chapters they play
        if session.usage()["problem"]:
            session.apply("add_chapter", {"title_id": film, "time": f"00:{minute:02d}:00.000"})
    usage = session.usage()
    assert usage["problem"] == "" and usage["level"] == "fits"
    assert isinstance(usage["size_bound"], int) and 0 < usage["size_bound"] < usage["room"]
    assert usage["fraction"] == pytest.approx(usage["size_bound"] / usage["room"])
    assert usage["lines"] and all(isinstance(line, str) for line in usage["lines"])
    json.dumps(usage)  # all of it goes to Kotlin as JSON

    session.apply("set_disc", {"field": "disc_type", "value": "bd50"})
    assert (session.usage()["disc"], session.usage()["room"]) == ("BD-50", 50_050_629_632)
    for rate, picture in (("25/1", "1080i"), ("24000/1001", "1080p")):
        session.apply("set_disc", {"field": "frame_rate", "value": rate})
        assert session.usage()["picture"] == picture
    session.apply("set_disc", {"field": "video_format", "value": "720"})
    assert session.usage()["picture"] == "720p"


def forced_720p50(project: Project, *, copy_unchecked: bool = True) -> None:
    """The film of ``project`` (a new project's 1080 disc at 23.976) is a 1280×720 video at 50
    pictures a second whose copy is forced: the disc cannot take it (issue #30).
    """
    film = project.titles[0]
    film.encoding, film.copy_unchecked = EncodingMode.REMUX, copy_unchecked
    film.media = MediaInfo(
        path=Path("films/demo.mkv"),
        container="matroska,webm",
        duration_ms=3_600_000,
        video=VideoStreamInfo(
            index=0,
            codec="h264",
            profile="High",
            level="4.1",
            width=1280,
            height=720,
            frame_rate=FPS_50,
            average_frame_rate=FPS_50,
            pixel_format="yuv420p",
        ),
        audio=[AudioStreamInfo(index=1, codec="ac3", channels=6)],
    )


def test_a_forced_copy_that_the_disc_cannot_take_is_an_error_of_the_list_that_names_the_disc(
    editor: ModuleType, tmp_path: Path, sample_project: Project
) -> None:
    """The list of titles of the application agrees with what the compilation does: a forced
    copy that the disc of the project cannot take is a ✗ with the disc to choose, not a ⚠.
    """
    forced_720p50(sample_project)
    file = disc(tmp_path / "disc", sample_project)
    session = opened(editor, file, file.parent)
    film = session.state()["titles"][0]
    assert (film["symbol"], film["status"]) == ("✗", tr("copie forcée impossible"))
    video = next(line for line in film["details"] if line.startswith(tr("Vidéo")))
    assert "il faut un disque 720p à 50 i/s" in video and "(la compilation s'arrêtera)" in video
    assert "Cadence" not in "".join(film["details"])  # nothing is converted: it stops

    work = tmp_path / "work"
    (error,) = [each for each in session.check(work)["errors"] if "copie forcée" in each]
    assert error.startswith("« Film » : la copie forcée de la vidéo est impossible")
    assert "il faut un disque 720p à 50 i/s" in error


def test_a_forced_copy_at_another_rate_than_the_disc_is_an_error_of_the_list_too(
    editor: ModuleType, tmp_path: Path, sample_project: Project
) -> None:
    """The rate of the disc counts as its format does: a 720p disc at 59.94 cannot take a video
    at 50 pictures a second whose copy is forced.
    """
    forced_720p50(sample_project)
    apply_video_format(sample_project, VideoFormat.HD_720)
    sample_project.disc.frame_rate = FPS_59_94
    file = disc(tmp_path / "disc", sample_project)
    film = opened(editor, file, file.parent).state()["titles"][0]
    assert (film["symbol"], film["status"]) == ("✗", tr("copie forcée impossible"))


def test_the_compilation_of_the_application_runs_without_the_box(
    editor: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The plan is made and the disc written within the context that has no box to send to."""
    from bdstyler_android import compiling

    seen: list[str | None] = []

    def prepare(*_: Any, **__: Any) -> Any:
        seen.append(forced_copy_hint("Film"))
        return SimpleNamespace(plan=None)

    def execute(*_: Any, **__: Any) -> Any:
        seen.append(forced_copy_hint("Film"))
        return SimpleNamespace(outcome=Outcome.FAILED, message="", warnings=[], iso=None)

    monkeypatch.setattr(compiling, "prepare", prepare)
    monkeypatch.setattr(compiling, "execute", execute)
    compiling.compile_and_check(
        Project(name="Disque"), tmp_path / "disc", tmp_path / "disc.iso", lambda *_: None
    )
    assert seen == [None, None]
    assert forced_copy_hint("Film") is not None  # and the box is back outside


def test_the_application_without_the_box_does_not_send_to_it(
    editor: ModuleType, tmp_path: Path, sample_project: Project
) -> None:
    """This application has no box "Force the copy": what the compilation tells of a video whose
    copy is refused never says to tick it.
    """
    forced_720p50(sample_project, copy_unchecked=False)
    sample_project.titles[0].media.video.level = "5.1"  # type: ignore[union-attr]
    apply_video_format(sample_project, VideoFormat.HD_720)
    sample_project.disc.frame_rate = FPS_50
    file = disc(tmp_path / "disc", sample_project)
    session = opened(editor, file, file.parent)
    warnings = session.check(tmp_path / "work")["warnings"]
    assert any("niveau 5.1" in each for each in warnings)  # the copy is refused, and said
    assert not any("Forcer la copie" in each for each in warnings)


# --------------------------------------------------------------------------- #
# The bridge: what Kotlin calls
# --------------------------------------------------------------------------- #
@pytest.fixture
def bridge(editor: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    from bdstyler_android import bridge

    monkeypatch.setattr(bridge, "_files_dir", tmp_path / "files")
    monkeypatch.setattr(bridge, "_editor", None)
    monkeypatch.setattr(bridge, "_pictures", None)
    return bridge


def answer(text: str) -> dict[str, Any]:
    result = json.loads(text)
    assert isinstance(result, dict)
    return result


def test_the_bridge_of_the_editor(bridge: ModuleType, tmp_path: Path) -> None:
    assert answer(bridge.editor_state()) == {"state": None}
    assert json.loads(bridge.editor_choices())["templates"]
    made = answer(bridge.editor_new("movie", ""))
    assert made["error"] is None and made["state"]["menus"]
    menu = made["state"]["menus"][0]

    rename = json.dumps({"name": "Summer"})
    changed = answer(bridge.editor_edit("set_name", rename, ""))
    assert (changed["state"]["name"], changed["error"]) == ("Summer", None)
    refused = answer(bridge.editor_edit("delete_menu", json.dumps({"menu_id": "no"}), ""))
    assert refused["error"] and refused["state"]["name"] == "Summer"
    added = answer(
        bridge.editor_edit("add_element", json.dumps({"menu_id": menu["id"], "kind": "text"}), "")
    )
    assert added["result"]["element_id"]
    assert answer(bridge.editor_undo())["state"]["can_redo"]
    assert answer(bridge.editor_redo())["state"]["can_undo"]

    pictures = answer(bridge.editor_pictures(menu["id"], "normal"))
    picture = next(iter(pictures.values()))
    assert len(bridge.editor_picture(picture["key"])) == 4 * picture["width"] * picture["height"]
    assert bridge.editor_picture("unknown") == b""
    assert answer(bridge.editor_pictures("no such menu", "normal")) == {}

    [kept] = json.loads(bridge.editor_recoverable())
    assert kept["name"] == "Summer"
    out = tmp_path / "saved" / "summer.bdstyler"
    assert answer(bridge.editor_export(str(out), str(out.parent))) == {"error": None}
    saved = answer(bridge.editor_saved(out.name, str(out.parent), "content://summer"))
    assert saved["state"]["dirty"] is False and saved["state"]["file_name"] == out.name
    assert json.loads(bridge.editor_recoverable()) == []

    work = tmp_path / "work"
    assert answer(bridge.editor_check(str(work)))["errors"]  # the slots are empty
    assert answer(bridge.editor_write_copy(str(work))) == {"name": "Summer", "error": None}

    opened_again = answer(bridge.editor_open(str(out), out.name, str(out.parent), "content://x"))
    assert opened_again["error"] is None and opened_again["state"]["name"] == "Summer"
    broken = tmp_path / "broken.bdstyler"
    broken.write_text("{}", encoding="utf-8")
    failed = answer(bridge.editor_open(str(broken), broken.name, "", "content://y"))
    assert failed["error"] and failed["state"] is None
    assert answer(bridge.editor_state())["state"]["name"] == "Summer"  # still the one before

    answer(bridge.editor_edit("set_name", json.dumps({"name": "Lost"}), ""))
    [kept] = json.loads(bridge.editor_recoverable())
    restored = answer(bridge.editor_restore(kept["session"]))
    assert restored["state"]["name"] == "Lost" and restored["state"]["dirty"]
    assert answer(bridge.editor_close()) == {}
    assert json.loads(bridge.editor_recoverable()) == []
    assert answer(bridge.editor_state()) == {"state": None}


def test_the_bridge_says_why_an_effect_is_refused(bridge: ModuleType) -> None:
    def edit(operation: str, **arguments: Any) -> dict[str, Any]:
        return answer(bridge.editor_edit(operation, json.dumps(arguments), ""))

    menu = answer(bridge.editor_new("blank", ""))["state"]["menus"][0]["id"]
    added = edit("add_element", menu_id=menu, kind="shape")
    where = {"menu_id": menu, "element_id": added["result"]["element_id"]}
    turned = edit("set_element", **where, field="rotation", value=45)
    assert turned["error"] is None and turned["state"]["menus"][0]["elements"][0]["rotation"] == 45
    refused = edit("set_element", **where, field="rotation", value=360)
    assert "ShapeElement.rotation" in refused["error"] and "360" in refused["error"]
    assert refused["state"] == turned["state"]  # as before, and it is what the phone shows again
    assert edit("set_element", **where, field="shadow_blur", value="much")["error"]


def test_unsaved_changes_can_be_given_up_from_the_list(bridge: ModuleType, tmp_path: Path) -> None:
    bridge.editor_new("blank", "")
    bridge.editor_edit("set_name", json.dumps({"name": "x"}), "")
    [kept] = json.loads(bridge.editor_recoverable())
    bridge.editor_discard(kept["session"])
    assert json.loads(bridge.editor_recoverable()) == []


def test_the_bridge_compiles_the_copy(
    bridge: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from bdstyler_android import films_disc

    asked: dict[str, Any] = {}

    def compile_project(folder: Path, output_dir: Path, report: Any, **options: Any) -> Any:
        asked.update(folder=folder, output_dir=output_dir, report=report, **options)
        return {"ok": True}

    monkeypatch.setattr(films_disc, "compile_project", compile_project)
    result = bridge.compile_project(str(tmp_path / "w"), str(tmp_path / "o"), True, None, None)
    assert json.loads(result) == {"ok": True}
    assert (asked["folder"], asked["output_dir"]) == (tmp_path / "w", tmp_path / "o")
    assert (asked["draft"], asked["cancel"], asked["report"]) == (True, None, None)


def test_the_loudness_chosen_on_the_phone_reaches_the_compilation_of_the_phone(
    editor: ModuleType, sample_project: Project, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The phone compiles the copy that the editor wrote, with the settings of the project: the
    switch is saved and read back as it was set, and the compilation of the core gets it.
    """
    from bdstyler_android import films_disc

    seen: list[bool] = []

    def compile_and_check(project: Project, *_: Any, **__: Any) -> Any:
        seen.append(project.disc.normalize_loudness)
        return {"ok": True}

    monkeypatch.setattr(films_disc, "compile_and_check", compile_and_check)
    session = editor.Editor(sample_project)
    for value, expected in (("on", True), ("off", False)):
        session.apply("set_disc", {"field": "normalize_loudness", "value": value})
        session.write_copy(tmp_path / "work")
        films_disc.compile_project(tmp_path / "work", tmp_path / "out")
        assert seen[-1] is expected
    assert seen == [True, False]


def test_every_text_of_the_android_python_is_translated() -> None:
    """The texts of ``bdstyler_android`` are those of the core and of the desktop: each has its
    translations (``tools/i18n.py`` reads only ``src/bdstyler``).
    """
    catalogs = ANDROID_PYTHON.parents[4] / "src" / "bdstyler" / "locale"
    known = {
        message.msgid
        for message in parse_po((catalogs / "bdstyler.pot").read_text(encoding="utf-8"))
    }
    used = {}
    for file in sorted((ANDROID_PYTHON / "bdstyler_android").rglob("*.py")):
        for node in ast.walk(ast.parse(file.read_text(encoding="utf-8"))):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Name)
                and node.func.id in ("tr", "trn", "tr_noop")
            ):
                first = node.args[0]
                assert isinstance(first, ast.Constant) and isinstance(first.value, str), file
                used[first.value] = file.name
    assert used
    assert {text: file for text, file in used.items() if text not in known} == {}


def test_the_end_of_a_menu_is_chosen(editor: ModuleType) -> None:
    session = editor.Editor.new("movie")
    main, chapters = session.project.menus

    def change(menu_id: str, action: dict[str, object] | None) -> dict[str, object]:
        session.apply("set_menu_end_action", {"menu_id": menu_id, "action": action})
        return next(each for each in session.state()["menus"] if each["id"] == menu_id)

    stopped = change(main.id, {"kind": "none"})
    assert (stopped["end_action"]["kind"], stopped["ends"], stopped["moves"]) == (
        "none",
        True,
        False,
    )
    assert session.project.menus[0].end_action is not None
    back = change(chapters.id, {"kind": "jump_menu", "menu_id": None})
    assert (back["end_action"]["kind"], back["ends"]) == ("jump_menu", True)
    # the main menu that would show itself has no end
    itself = change(main.id, {"kind": "jump_menu", "menu_id": None})
    assert (itself["end_action"], itself["ends"]) == (None, False)
    assert change(main.id, None)["end_action"] is None
    assert session.project.menus[0].end_action is None
    with pytest.raises(editor.EditError):
        change(main.id, {"kind": "resume"})
