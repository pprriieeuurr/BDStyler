"""The pictures of the buttons on the phone (``bdstyler_android``): the editor sets, shows, finds
and copies them as the desktop does, and the preview draws a button with its picture where it can
and as the plain box where it cannot, never failing for a picture.
"""

from __future__ import annotations

import copy
import hashlib
import os
import shutil
import subprocess
from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from bdstyler.bdmv.plan import compile_project
from bdstyler.core.project_io import load_project, save_project
from bdstyler.models import (
    Button,
    ButtonState,
    FitMode,
    Menu,
    Project,
    Rect,
)
from bdstyler.tasks import BackendUnavailableError

from .picture_support import BLUE, FakeFfmpeg, button_of, flat, later, near, style_of
from .test_menus import project_with

ANDROID_PYTHON = Path(__file__).resolve().parents[2] / "android" / "app" / "src" / "main" / "python"
STATES = tuple(ButtonState)
RED_PIXEL, BLUE_PIXEL = (255, 0, 0, 255), (0, 0, 255, 255)


@pytest.fixture
def phone(monkeypatch: pytest.MonkeyPatch) -> Iterator[SimpleNamespace]:
    """The modules of the application, as ``phone.editor``, ``phone.preview`` and
    ``phone.button_pictures``.
    """
    monkeypatch.syspath_prepend(str(ANDROID_PYTHON))
    from bdstyler_android import button_pictures, editor, preview

    yield SimpleNamespace(editor=editor, preview=preview, button_pictures=button_pictures)


def session_on(phone: SimpleNamespace, button: Button, **places: Any) -> tuple[Any, str]:
    """An editor on a project whose only menu holds ``button``, and the identifier of the menu."""
    project = Project.new("Pictures")
    project.menus[0].elements = [button]
    project.menus[0].default_button_id = button.id
    return phone.editor.Editor(project, **places), project.menus[0].id


def change(session: Any, menu: str, button: Button, field: str, value: Any) -> dict[str, Any]:
    where = {"menu_id": menu, "element_id": button.id, "field": field, "value": value}
    session.apply("set_element", where)
    state = session.state()["menus"][0]["elements"][0]
    assert isinstance(state, dict)
    return state


def held(session: Any) -> Button:
    found = session.project.menus[0].elements[0]
    assert isinstance(found, Button)
    return found


def pixel(pixels: bytes, width: int, x: int, y: int) -> tuple[int, ...]:
    return tuple(pixels[4 * (y * width + x) : 4 * (y * width + x) + 4])


def centre(pictures: Any, key: str, button: Button) -> tuple[int, ...]:
    width, height = button.rect.width, button.rect.height
    return pixel(pictures.pixels(key), width, width // 2, height // 2)


# --------------------------------------------------------------------------- #
# The fields
# --------------------------------------------------------------------------- #
class TestTheFieldsTheEditorTakes:
    def test_they_are_the_picture_of_the_three_states_how_it_fits_and_one_picture_a_state(
        self, phone: SimpleNamespace
    ) -> None:
        taken = phone.editor._ELEMENT_FIELDS[Button]
        offered = phone.button_pictures.FIELDS
        assert offered == {
            "style.image_path",
            "style.image_fit",
            "style.normal.image_path",
            "style.selected.image_path",
            "style.activated.image_path",
        }
        assert offered <= taken

    def test_no_other_kind_of_element_takes_them(self, phone: SimpleNamespace) -> None:
        for kind, fields in phone.editor._ELEMENT_FIELDS.items():
            assert (kind is Button) == bool(phone.button_pictures.FIELDS & fields), kind

    def test_a_picture_is_set_for_the_three_states_and_taken_off_again(
        self, phone: SimpleNamespace, tmp_path: Path
    ) -> None:
        button = Button(id="b", rect=Rect(0, 0, 300, 80))
        session, menu = session_on(phone, button)
        picture = flat(tmp_path / "a.png", 4, 4, "#FF0000")
        shown = change(session, menu, button, "style.image_path", picture.as_posix())["style"]
        assert shown["image_path"] == picture.as_posix() and shown["image_missing"] is False
        assert held(session).style.image_path == picture
        assert isinstance(held(session).style.image_path, Path)
        cleared = change(session, menu, button, "style.image_path", "")["style"]
        assert cleared["image_path"] is None and cleared["image_missing"] is False
        assert held(session).style.image_path is None

    @pytest.mark.parametrize("state", STATES)
    def test_a_picture_is_set_for_one_state_only(
        self, phone: SimpleNamespace, tmp_path: Path, state: ButtonState
    ) -> None:
        button = Button(id="b", rect=Rect(0, 0, 300, 80))
        session, menu = session_on(phone, button)
        picture = flat(tmp_path / "own.png", 4, 4, "#FF0000")
        shown = change(session, menu, button, f"style.{state.value}.image_path", str(picture))
        for each in STATES:
            expected = picture.as_posix() if each is state else None
            assert shown["style"][each.value]["image_path"] == expected
            assert held(session).style.for_state(each).image_path == (
                picture if each is state else None
            )
        assert shown["style"]["image_path"] is None
        change(session, menu, button, f"style.{state.value}.image_path", "")
        assert held(session).style.for_state(state).image_path is None

    @pytest.mark.parametrize("fit", list(FitMode))
    def test_the_fit_is_a_fit_mode_of_the_model(self, phone: SimpleNamespace, fit: FitMode) -> None:
        button = Button(id="b", rect=Rect(0, 0, 300, 80))
        session, menu = session_on(phone, button)
        shown = change(session, menu, button, "style.image_fit", fit.value)["style"]
        assert shown["image_fit"] == fit.value
        assert held(session).style.image_fit is fit  # the member, not the text

    def test_the_fit_is_cover_before_it_is_chosen(self, phone: SimpleNamespace) -> None:
        session, _ = session_on(phone, Button(id="b", rect=Rect(0, 0, 300, 80)))
        shown = session.state()["menus"][0]["elements"][0]["style"]
        assert shown["image_fit"] == FitMode.COVER.value

    def test_a_fit_that_does_not_exist_is_refused_and_changes_nothing(
        self, phone: SimpleNamespace
    ) -> None:
        button = Button(id="b", rect=Rect(0, 0, 300, 80))
        session, menu = session_on(phone, button)
        before = copy.deepcopy(session.project)
        where = {"menu_id": menu, "element_id": "b", "field": "style.image_fit", "value": "zoom"}
        with pytest.raises(ValueError, match="zoom"):
            session.apply("set_element", where)
        assert session.project == before
        assert not session.state()["can_undo"]

    def test_each_change_is_one_step_of_undo(self, phone: SimpleNamespace, tmp_path: Path) -> None:
        button = Button(id="b", rect=Rect(0, 0, 300, 80))
        session, menu = session_on(phone, button)
        picture = flat(tmp_path / "a.png", 4, 4, "#FF0000")
        change(session, menu, button, "style.image_path", str(picture))
        change(session, menu, button, "style.image_fit", "stretch")
        change(session, menu, button, "style.selected.image_path", str(picture))
        session.undo()
        assert held(session).style.for_state(ButtonState.SELECTED).image_path is None
        session.undo()
        assert held(session).style.image_fit is FitMode.COVER
        assert held(session).style.image_path == picture
        session.undo()
        assert held(session).style.image_path is None
        session.redo()
        assert held(session).style.image_path == picture

    def test_the_same_picture_again_is_no_step(
        self, phone: SimpleNamespace, tmp_path: Path
    ) -> None:
        button = Button(id="b", rect=Rect(0, 0, 300, 80))
        session, menu = session_on(phone, button)
        picture = flat(tmp_path / "a.png", 4, 4, "#FF0000")
        change(session, menu, button, "style.image_path", str(picture))
        change(session, menu, button, "style.image_path", str(picture))
        session.undo()
        assert held(session).style.image_path is None
        assert not session.state()["can_undo"]


# --------------------------------------------------------------------------- #
# The files
# --------------------------------------------------------------------------- #
class TestTheFilesTheDiscNeeds:
    def test_a_picture_that_is_not_there_is_missing_and_said_so_where_it_is_shown(
        self, phone: SimpleNamespace, tmp_path: Path
    ) -> None:
        here = flat(tmp_path / "here.png", 4, 4, "#FF0000")
        lost = tmp_path / "lost.png"
        button = Button(id="b", rect=Rect(0, 0, 300, 80))
        button.style = style_of(image_path=lost)
        button.style.selected.image_path = here
        button.style.activated.image_path = lost
        session, _ = session_on(phone, button)
        [entry] = session.state()["missing"]
        assert (entry["path"], entry["name"], entry["kind"]) == (
            lost.as_posix(),
            "lost.png",
            "image",
        )
        assert entry["used_by"] == [session.project.menus[0].name]
        shown = session.state()["menus"][0]["elements"][0]["style"]
        assert shown["image_missing"] is True
        assert [shown[state.value]["image_missing"] for state in STATES] == [False, False, True]
        assert shown["selected"]["image_path"] == here.as_posix()

    def test_a_picture_that_no_state_shows_is_still_needed(
        self, phone: SimpleNamespace, tmp_path: Path
    ) -> None:
        """The picture shared by the states, when every state has one of its own, is shown by
        none; the project still names it, so the editor still asks for it.
        """
        shared = tmp_path / "shared.png"
        button = Button(id="b", rect=Rect(0, 0, 300, 80), style=style_of(image_path=shared))
        for state in STATES:
            button.style.for_state(state).image_path = flat(
                tmp_path / f"{state.value}.png", 4, 4, "#FF0000"
            )
        session, _ = session_on(phone, button)
        assert [entry["path"] for entry in session.state()["missing"]] == [shared.as_posix()]

    def test_a_picture_used_by_two_buttons_is_one_file_that_two_menus_name(
        self, phone: SimpleNamespace, tmp_path: Path
    ) -> None:
        lost = tmp_path / "lost.png"
        project = Project.new("Pictures")
        second = Menu(name="Second")
        project.add_menu(second)
        project.menus[0].elements = [Button(id="a", style=style_of(image_path=lost))]
        second.elements = [Button(id="b", style=style_of(image_path=lost))]
        session = phone.editor.Editor(project)
        [entry] = session.state()["missing"]
        assert sorted(entry["used_by"]) == sorted([project.menus[0].name, "Second"])

    def test_a_file_that_is_found_takes_the_place_of_the_missing_one_in_every_state(
        self, phone: SimpleNamespace, tmp_path: Path
    ) -> None:
        lost = tmp_path / "lost.png"
        button = Button(id="b", rect=Rect(0, 0, 300, 80), style=style_of(image_path=lost))
        button.style.activated.image_path = lost
        session, _ = session_on(phone, button)
        (tmp_path / "elsewhere").mkdir()
        found = flat(tmp_path / "elsewhere" / "lost.png", 4, 4, "#FF0000")
        assert session.apply("find_files", {"candidates": [found.as_posix()]}) == 1
        assert session.state()["missing"] == []
        style = held(session).style
        assert style.image_path == found and style.activated.image_path == found
        other = flat(tmp_path / "other.png", 4, 4, "#00FF00")
        session.apply("relink", {"old": found.as_posix(), "new": other.as_posix()})
        assert held(session).style.image_path == other
        assert held(session).style.activated.image_path == other

    def test_the_file_of_the_project_names_the_pictures_as_the_desktop_reads_them(
        self, phone: SimpleNamespace, tmp_path: Path
    ) -> None:
        folder = tmp_path / "disc"
        (folder / "pictures").mkdir(parents=True)
        picture = flat(folder / "pictures" / "a.png", 4, 4, "#FF0000")
        own = flat(folder / "pictures" / "own.png", 4, 4, "#00FF00")
        button = Button(id="b", rect=Rect(0, 0, 300, 80), style=style_of(image_path=picture))
        button.style.image_fit = FitMode.CONTAIN
        button.style.selected.image_path = own
        project = Project.new("Pictures")
        project.menus[0].elements = [button]
        file = folder / "disc.bdstyler"
        save_project(project, file)

        session = phone.editor.Editor.open(
            file, file_name=file.name, uri="content://disc", folder=folder
        )
        assert session.state()["missing"] == []
        assert held(session).style.image_path == picture
        out = folder / "out.bdstyler"
        session.export(out, folder)
        assert out.read_bytes() == file.read_bytes()  # the same file, the pictures as written
        assert '"pictures/a.png"' in out.read_text(encoding="utf-8")
        again = load_project(out).menus[0].elements[0]
        assert isinstance(again, Button)
        assert again.style == button.style


# --------------------------------------------------------------------------- #
# The style of a button
# --------------------------------------------------------------------------- #
class TestCopyingTheStyle:
    def build(self, phone: SimpleNamespace, tmp_path: Path) -> tuple[Any, str, Button]:
        source = Button(id="source", rect=Rect(0, 0, 300, 80))
        source.style = style_of(image_path=flat(tmp_path / "a.png", 4, 4, "#FF0000"))
        source.style.image_fit = FitMode.STRETCH
        source.style.normal.image_path = flat(tmp_path / "n.png", 4, 4, "#00FF00")
        project = Project.new("Pictures")
        second = Menu(name="Second", elements=[Button(id="far", rect=Rect(0, 0, 300, 80))])
        project.add_menu(second)
        project.menus[0].elements = [source, Button(id="near", rect=Rect(0, 100, 300, 80))]
        return phone.editor.Editor(project), project.menus[0].id, source

    def test_the_other_buttons_of_the_menu_take_the_pictures_with_the_look(
        self, phone: SimpleNamespace, tmp_path: Path
    ) -> None:
        session, menu, source = self.build(phone, tmp_path)
        session.apply("copy_style", {"menu_id": menu, "element_id": "source"})
        near = session.project.menus[0].get_button("near")
        far = session.project.menus[1].get_button("far")
        assert near is not None and far is not None
        assert near.style == source.style and near.style is not source.style
        assert far.style.image_path is None  # another menu: not asked for

    def test_every_button_of_the_project_with_everywhere(
        self, phone: SimpleNamespace, tmp_path: Path
    ) -> None:
        session, menu, source = self.build(phone, tmp_path)
        session.apply("copy_style", {"menu_id": menu, "element_id": "source", "everywhere": True})
        far = session.project.menus[1].get_button("far")
        assert far is not None and far.style == source.style

    def test_a_picture_changed_after_the_copy_is_the_picture_of_one_button(
        self, phone: SimpleNamespace, tmp_path: Path
    ) -> None:
        session, menu, source = self.build(phone, tmp_path)
        session.apply("copy_style", {"menu_id": menu, "element_id": "source"})
        where = {"menu_id": menu, "element_id": "near", "field": "style.image_path", "value": ""}
        session.apply("set_element", where)
        near = session.project.menus[0].get_button("near")
        assert near is not None and near.style.image_path is None
        assert source.style.image_path is not None


# --------------------------------------------------------------------------- #
# The key of a drawing
# --------------------------------------------------------------------------- #
def key(phone: SimpleNamespace, button: Button, state: ButtonState = ButtonState.NORMAL) -> str:
    found = phone.preview.picture_key(button, state)
    assert found is not None
    return found


class TestTheNameOfADrawing:
    def test_a_button_with_no_picture_keeps_the_name_that_it_had(
        self, phone: SimpleNamespace
    ) -> None:
        button = button_of(style_of("#102030", 2), size=(300, 80), label="Lire")
        style = button.style.normal
        shown = (
            "button", "Lire", button.font.size, button.font.bold, button.font.italic,
            style.fill, style.border_color, style.border_width, style.text_color,
            button.style.corner_radius, False, 300, 80,
        )  # fmt: skip
        expected = hashlib.sha1(repr(shown).encode("utf-8"), usedforsecurity=False).hexdigest()
        assert key(phone, button) == expected

    def test_the_file_the_fit_and_a_file_written_again_each_name_another_drawing(
        self, phone: SimpleNamespace, tmp_path: Path
    ) -> None:
        one = flat(tmp_path / "one.png", 4, 4, "#FF0000")
        two = flat(tmp_path / "two.png", 4, 4, "#FF0000")
        button = button_of(style_of(image_path=one), size=(300, 80))
        first = key(phone, button)
        assert first != key(phone, button_of(style_of(), size=(300, 80)))  # none
        assert first != key(phone, button_of(style_of(image_path=two), size=(300, 80)))
        other = button_of(style_of(image_path=one, image_fit=FitMode.CONTAIN), size=(300, 80))
        assert first != key(phone, other)
        assert key(phone, copy.deepcopy(button)) == first  # the same thing, the same name
        later(flat(one, 5, 4, "#FF0000"))  # another file, written later
        assert key(phone, button) != first

    def test_a_file_of_the_same_size_written_later_is_another_drawing(
        self, phone: SimpleNamespace, tmp_path: Path
    ) -> None:
        one = flat(tmp_path / "one.png", 4, 4, "#FF0000")
        button = button_of(style_of(image_path=one), size=(300, 80))
        first = key(phone, button)
        status = one.stat()
        os.utime(one, ns=(status.st_atime_ns, status.st_mtime_ns + 5_000_000_000))
        assert one.stat().st_size == status.st_size
        assert key(phone, button) != first

    def test_a_file_that_is_not_there_has_a_name_and_it_is_not_that_of_a_file_that_is(
        self, phone: SimpleNamespace, tmp_path: Path
    ) -> None:
        lost = tmp_path / "lost.png"
        button = button_of(style_of(image_path=lost), size=(300, 80))
        missing = key(phone, button)
        assert missing == key(phone, button)
        assert missing != key(phone, button_of(style_of(), size=(300, 80)))
        flat(lost, 4, 4, "#FF0000")
        assert key(phone, button) != missing  # found: drawn again

    def test_a_file_of_another_size_with_the_same_date_is_another_drawing(
        self, phone: SimpleNamespace, tmp_path: Path
    ) -> None:
        one = flat(tmp_path / "one.png", 4, 4, "#FF0000")
        button = button_of(style_of(image_path=one), size=(300, 80))
        first, status = key(phone, button), one.stat()
        flat(one, 40, 40, "#FF0000")
        os.utime(one, ns=(status.st_atime_ns, status.st_mtime_ns))
        assert one.stat().st_mtime_ns == status.st_mtime_ns and one.stat().st_size != status.st_size
        assert key(phone, button) != first

    def test_a_picture_that_is_not_there_is_named_by_its_path_and_says_so(
        self, phone: SimpleNamespace, tmp_path: Path
    ) -> None:
        lost, other = tmp_path / "lost.png", tmp_path / "other.png"
        names = phone.button_pictures.drawing_name
        shown = names(button_of(style_of(image_path=lost)), ButtonState.NORMAL)
        assert shown == ("picture", lost.as_posix(), phone.button_pictures.MISSING, "cover")
        assert key(phone, button_of(style_of(image_path=lost), size=(300, 80))) != key(
            phone, button_of(style_of(image_path=other), size=(300, 80))
        )

    def test_a_name_never_fails_whatever_the_path(
        self, phone: SimpleNamespace, tmp_path: Path
    ) -> None:
        for path in (tmp_path, tmp_path / ("x" * 400), Path("\0bad"), Path("")):
            assert key(phone, button_of(style_of(image_path=path), size=(300, 80)))

    def test_the_states_that_show_the_same_picture_in_the_same_box_share_one_drawing(
        self, phone: SimpleNamespace, tmp_path: Path
    ) -> None:
        picture = flat(tmp_path / "a.png", 4, 4, "#FF0000")
        button = button_of(style_of("#102030", 2, image_path=picture), size=(300, 80))
        assert len({key(phone, button, state) for state in STATES}) == 1

    def test_the_state_with_a_picture_of_its_own_is_a_drawing_of_its_own(
        self, phone: SimpleNamespace, tmp_path: Path
    ) -> None:
        shared = flat(tmp_path / "a.png", 4, 4, "#FF0000")
        own = flat(tmp_path / "b.png", 4, 4, "#00FF00")
        button = button_of(style_of("#102030", 2, image_path=shared), size=(300, 80))
        button.style.selected.image_path = own
        keys = {state: key(phone, button, state) for state in STATES}
        assert keys[ButtonState.NORMAL] == keys[ButtonState.ACTIVATED]
        assert keys[ButtonState.SELECTED] != keys[ButtonState.NORMAL]

    def test_a_picture_that_the_state_does_not_show_is_no_part_of_its_name(
        self, phone: SimpleNamespace, tmp_path: Path
    ) -> None:
        shared = flat(tmp_path / "a.png", 4, 4, "#FF0000")
        own = flat(tmp_path / "b.png", 4, 4, "#00FF00")
        button = button_of(style_of("#102030", 2, image_path=shared), size=(300, 80))
        button.style.selected.image_path = own
        before = key(phone, button, ButtonState.NORMAL)
        button.style.selected.image_path = flat(tmp_path / "c.png", 4, 4, "#0000FF")
        assert key(phone, button, ButtonState.NORMAL) == before
        button.style.selected.image_path = None
        assert key(phone, button, ButtonState.NORMAL) == before


# --------------------------------------------------------------------------- #
# The drawing
# --------------------------------------------------------------------------- #
def drawn(phone: SimpleNamespace, button: Button, state: ButtonState = ButtonState.NORMAL) -> Any:
    """``(pictures, found)``: what :meth:`Pictures.of_menu` says of the one button of a menu."""
    pictures = phone.preview.Pictures()
    menu = Menu(name="Menu", elements=[button])
    return pictures, pictures.of_menu(menu, state)[button.id]


class TestTheDrawing:
    def test_a_button_is_drawn_with_its_picture(
        self, phone: SimpleNamespace, tmp_path: Path, fake_ffmpeg: FakeFfmpeg
    ) -> None:
        picture = flat(tmp_path / "red.png", 4, 4, "#FF0000")
        button = button_of(style_of(image_path=picture), size=(300, 80))
        pictures, found = drawn(phone, button)
        assert "error" not in found
        assert near(centre(pictures, found["key"], button), RED_PIXEL)  # type: ignore[arg-type]
        assert fake_ffmpeg.runs_for("red.png") == 1

    def test_each_state_shows_its_own_picture(
        self, phone: SimpleNamespace, tmp_path: Path, fake_ffmpeg: FakeFfmpeg
    ) -> None:
        button = button_of(
            style_of(image_path=flat(tmp_path / "red.png", 4, 4, "#FF0000")), size=(300, 80)
        )
        button.style.selected.image_path = flat(tmp_path / "blue.png", 4, 4, BLUE)
        shades = {}
        for state in STATES:
            pictures, found = drawn(phone, button, state)
            shades[state] = centre(pictures, found["key"], button)
        assert near(shades[ButtonState.NORMAL], RED_PIXEL)  # type: ignore[arg-type]
        assert near(shades[ButtonState.SELECTED], BLUE_PIXEL)  # type: ignore[arg-type]
        assert near(shades[ButtonState.ACTIVATED], RED_PIXEL)  # type: ignore[arg-type]

    def test_a_picture_that_is_still_the_same_is_not_read_again(
        self, phone: SimpleNamespace, tmp_path: Path, fake_ffmpeg: FakeFfmpeg
    ) -> None:
        picture = flat(tmp_path / "red.png", 4, 4, "#FF0000")
        button = button_of(style_of(image_path=picture), size=(300, 80))
        menu = Menu(name="Menu", elements=[button])
        pictures = phone.preview.Pictures()
        for _ in range(3):
            pictures.of_menu(menu, ButtonState.NORMAL)
        assert fake_ffmpeg.runs_for("red.png") == 1

    def test_a_file_written_again_is_drawn_again(
        self, phone: SimpleNamespace, tmp_path: Path, fake_ffmpeg: FakeFfmpeg
    ) -> None:
        path = flat(tmp_path / "pic.png", 4, 4, "#FF0000")
        button = button_of(style_of(image_path=path), size=(300, 80))
        menu = Menu(name="Menu", elements=[button])
        pictures = phone.preview.Pictures()
        first = pictures.of_menu(menu, ButtonState.NORMAL)[button.id]
        assert near(centre(pictures, first["key"], button), RED_PIXEL)  # type: ignore[arg-type]
        later(flat(path, 6, 6, BLUE))
        second = pictures.of_menu(menu, ButtonState.NORMAL)[button.id]
        assert second["key"] != first["key"]
        assert near(centre(pictures, second["key"], button), BLUE_PIXEL)  # type: ignore[arg-type]
        assert fake_ffmpeg.runs_for("pic.png") == 2

    def test_a_picture_that_is_not_there_is_the_plain_box_and_no_error(
        self, phone: SimpleNamespace, tmp_path: Path
    ) -> None:
        button = button_of(style_of(BLUE, image_path=tmp_path / "lost.png"), size=(300, 80))
        pictures, found = drawn(phone, button)
        assert "error" not in found
        assert near(centre(pictures, found["key"], button), BLUE_PIXEL)  # type: ignore[arg-type]

    def test_a_file_that_is_no_picture_is_the_plain_box_and_no_error(
        self, phone: SimpleNamespace, tmp_path: Path, fake_ffmpeg: FakeFfmpeg
    ) -> None:
        text = tmp_path / "notes.png"
        text.write_text("this is no picture", encoding="utf-8")
        button = button_of(style_of(BLUE, image_path=text), size=(300, 80))
        pictures, found = drawn(phone, button)
        assert "error" not in found
        assert near(centre(pictures, found["key"], button), BLUE_PIXEL)  # type: ignore[arg-type]
        assert fake_ffmpeg.runs_for("notes.png") == 1  # it was tried

    def test_without_ffmpeg_a_picture_that_is_there_is_the_plain_box_and_no_error(
        self, phone: SimpleNamespace, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(shutil, "which", lambda *args, **kwargs: None)
        picture = flat(tmp_path / "red.png", 4, 4, "#FF0000")
        button = button_of(style_of(BLUE, image_path=picture), size=(300, 80))
        pictures, found = drawn(phone, button)
        assert "error" not in found
        assert near(centre(pictures, found["key"], button), BLUE_PIXEL)  # type: ignore[arg-type]
        assert found["width"] == 300 and found["height"] == 80

    def test_without_ffmpeg_a_picture_for_each_state_is_the_plain_box_in_each(
        self, phone: SimpleNamespace, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(shutil, "which", lambda *args, **kwargs: None)
        button = button_of(style_of(BLUE), size=(300, 80))
        button.style.image_path = flat(tmp_path / "shared.png", 4, 4, "#FF0000")
        for state in STATES:
            button.style.for_state(state).image_path = flat(
                tmp_path / f"{state.value}.png", 4, 4, "#FF0000"
            )
        for state in STATES:
            pictures, found = drawn(phone, button, state)
            assert "error" not in found, state
            assert near(centre(pictures, found["key"], button), BLUE_PIXEL), state  # type: ignore[arg-type]

    def test_the_plain_box_is_the_one_that_the_button_without_pictures_has(
        self, phone: SimpleNamespace, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(shutil, "which", lambda *args, **kwargs: None)
        picture = flat(tmp_path / "red.png", 4, 4, "#FF0000")
        shown = button_of(style_of("#336699", 3, image_path=picture), size=(300, 80), label="Lire")
        plain = button_of(style_of("#336699", 3), size=(300, 80), label="Lire")
        pictures, found = drawn(phone, shown)
        again, alone = drawn(phone, plain)
        assert pictures.pixels(found["key"]) == again.pixels(alone["key"])

    def test_a_program_that_cannot_be_run_is_the_plain_box_and_no_error(
        self,
        phone: SimpleNamespace,
        tmp_path: Path,
        fake_ffmpeg: FakeFfmpeg,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        def broken(command: list[str], *args: Any, **kwargs: Any) -> Any:
            raise PermissionError(13, "Permission denied", command[0])

        monkeypatch.setattr(subprocess, "run", broken)
        picture = flat(tmp_path / "red.png", 4, 4, "#FF0000")
        button = button_of(style_of(BLUE, image_path=picture), size=(300, 80))
        pictures, found = drawn(phone, button)
        assert "error" not in found
        assert near(centre(pictures, found["key"], button), BLUE_PIXEL)  # type: ignore[arg-type]

    def test_a_drawing_that_fails_with_a_picture_is_drawn_again_without_it(
        self, phone: SimpleNamespace, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from bdstyler.raster import RasterError

        real = phone.preview.draw_button

        def failing(button: Button, state: ButtonState, *args: Any, **kwargs: Any) -> Any:
            if button.style.image_for(state) is not None:
                raise RasterError("this picture cannot be drawn")
            return real(button, state, *args, **kwargs)

        monkeypatch.setattr(phone.preview, "draw_button", failing)
        picture = flat(tmp_path / "red.png", 4, 4, "#FF0000")
        button = button_of(style_of(BLUE, image_path=picture), size=(300, 80))
        pictures, found = drawn(phone, button)
        assert "error" not in found
        assert near(centre(pictures, found["key"], button), BLUE_PIXEL)  # type: ignore[arg-type]

    def test_a_picture_that_takes_too_long_is_the_plain_box_and_no_error(
        self, phone: SimpleNamespace, tmp_path: Path, fake_ffmpeg: FakeFfmpeg
    ) -> None:
        picture = flat(tmp_path / "slow.png", 4, 4, "#FF0000")
        fake_ffmpeg.hangs.add("slow.png")
        button = button_of(style_of(BLUE, image_path=picture), size=(300, 80))
        pictures, found = drawn(phone, button)
        assert "error" not in found
        assert near(centre(pictures, found["key"], button), BLUE_PIXEL)  # type: ignore[arg-type]

    def test_one_button_that_fails_leaves_the_others_of_the_menu_drawn(
        self, phone: SimpleNamespace, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(shutil, "which", lambda *args, **kwargs: None)
        picture = flat(tmp_path / "red.png", 4, 4, "#FF0000")
        first = button_of(style_of(BLUE, image_path=picture), size=(300, 80))
        second = button_of(style_of(BLUE), size=(300, 80))
        second.id = "second"
        menu = Menu(name="Menu", elements=[first, second])
        found = phone.preview.Pictures().of_menu(menu, ButtonState.NORMAL)
        assert set(found) == {first.id, second.id}
        assert all("error" not in each for each in found.values())

    def test_a_button_that_cannot_be_drawn_for_another_reason_is_still_an_error(
        self, phone: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Only a picture is forgiven: a button without one that fails says why, as before."""
        from bdstyler.raster import RasterError

        def refuse(*args: Any, **kwargs: Any) -> Any:
            raise RasterError("no way")

        monkeypatch.setattr(phone.preview, "draw_button", refuse)
        button = button_of(style_of(BLUE), size=(300, 80))
        _, found = drawn(phone, button)
        assert found == {"error": "no way"}

    def test_the_disc_still_says_that_there_is_no_ffmpeg(
        self, phone: SimpleNamespace, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """What the preview forgives, the drawing of the disc does not: it stops, and says why."""
        from bdstyler_android import rendering

        monkeypatch.setattr(shutil, "which", lambda *args, **kwargs: None)
        picture = flat(tmp_path / "red.png", 4, 4, "#FF0000")
        project = project_with(button_of(style_of(BLUE, image_path=picture), size=(300, 80)))
        with pytest.raises(BackendUnavailableError):
            rendering.render_menu_assets(project, compile_project(project), tmp_path / "out")
