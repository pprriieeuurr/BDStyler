"""The pop-up menu of a title on the phone (issue #13): made from the title, made again, edited as
any menu, removed; what a pop-up menu cannot be (the main menu, where a jump leads, a menu with a
background or a music); and what the rest of the editor does with it: the file, the pictures to
find again, the slots removed, the size of the disc, the pictures that the screen shows.
"""

from __future__ import annotations

import copy
import json
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from bdstyler import i18n
from bdstyler.core.project_io import load_project
from bdstyler.core.standard_popup import standard_popup, standard_titles
from bdstyler.models import (
    Action,
    ActionKind,
    BackgroundKind,
    Button,
    ImageElement,
    Menu,
    MenuMusic,
    MenuResolution,
    Project,
    Rect,
    TextElement,
)

from .test_android_editor import (
    ARROW_ABOVE,
    added,
    answer,
    bridge,
    disc,
    editor,
    ffprobe,
    first,
    opened,
    read,
    touch,
)

__all__ = ["bridge", "editor", "ffprobe"]  # fixtures of test_android_editor, used here


@pytest.fixture
def session(editor: ModuleType, ffprobe: None, tmp_path: Path) -> Any:
    """An editor on a disc of one film with two sounds, a subtitle track and two chapters."""
    session = editor.Editor.new("blank")
    video = touch(tmp_path / "Film.mkv").as_posix()
    [session.film] = session.apply("add_videos", {"paths": [video]})["added"]
    return session


def make(session: Any) -> str:
    """The pop-up menu of the film is made, or made again; its identifier."""
    menu_id = session.apply("create_popup", {"title_id": session.film})["menu_id"]
    assert isinstance(menu_id, str)
    return menu_id


def popup(session: Any) -> Any:
    """What the screens show of the pop-up menu of the film (``None``: it has none)."""
    title = next(title for title in session.state()["titles"] if title["id"] == session.film)
    return title["popup"]


def element(session: Any, element_id: str) -> dict[str, Any]:
    return next(each for each in popup(session)["elements"] if each["id"] == element_id)


def buttons(menu: dict[str, Any]) -> list[dict[str, Any]]:
    return [each for each in menu["elements"] if each["kind"] == "button"]


def labels(menu: dict[str, Any]) -> list[str]:
    return [button["label"] for button in buttons(menu)]


class TestMaking:
    def test_a_title_gets_the_standard_pop_up_menu(self, session: Any) -> None:
        before = session.state()
        assert popup(session) is None
        menu_id = make(session)
        made = popup(session)
        assert made["id"] == menu_id and made["burnable"]
        assert labels(made) == [
            *("Français", "English"),
            *("Aucun", "Français"),
            *("1", "2"),
            *("Menu principal", "Depuis le début", "Fermer"),
        ]
        # a sound, a chapter of this title, the main menu, the start; the last one only closes
        sound, *_, chapter, main, start, close = buttons(made)
        assert [action["kind"] for action in sound["actions"]] == ["set_audio"]
        [action] = chapter["actions"]
        assert (action["title_id"], action["chapter_number"]) == (session.film, 2)
        assert [action["kind"] for action in main["actions"]] == ["jump_menu"]
        [again] = start["actions"]
        assert (again["kind"], again["title_id"]) == ("jump_title", session.film)
        assert close["actions"] == []
        # it belongs to its title: the menus of the disc are those that there were
        assert session.state()["menus"] == before["menus"]
        assert not [issue for issue in session.state()["issues"] if issue["title_id"]]

    def test_it_is_the_one_of_the_core(self, session: Any) -> None:
        make(session)
        [title] = session.project.titles
        expected = standard_popup(session.project, title)
        made = title.popup
        assert [type(each) for each in made.elements] == [type(each) for each in expected.elements]
        assert [each.rect for each in made.elements] == [each.rect for each in expected.elements]
        assert [each.style for each in made.buttons()] == [
            each.style for each in expected.buttons()
        ]

    def test_made_undone_and_redone_in_one_step(self, session: Any) -> None:
        menu_id = make(session)
        session.undo()
        assert popup(session) is None
        session.redo()
        assert popup(session)["id"] == menu_id

    def test_made_again_it_follows_the_title_in_one_step(self, session: Any) -> None:
        """The menu is made from the tracks and the chapters that the title has then; the screen
        that shows it goes on showing it, for it keeps its identifier.
        """
        menu_id = make(session)
        french = buttons(popup(session))[0]["id"]
        where = {"menu_id": menu_id, "element_id": french}
        session.apply("set_element", {**where, "field": "label", "value": "VF"})
        session.apply("set_audio", {"title_id": session.film, "stream_index": 2, "enabled": False})
        session.apply("add_chapter", {"title_id": session.film, "time": "00:08:00"})
        changed = popup(session)
        assert labels(changed)[:2] == ["VF", "English"]  # nothing has touched the menu

        assert make(session) == menu_id
        assert labels(popup(session)) == [
            *("Aucun", "Français"),
            *("1", "2", "3"),
            *("Menu principal", "Depuis le début", "Fermer"),
        ]
        assert not {each["id"] for each in changed["elements"]} & {
            each["id"] for each in popup(session)["elements"]
        }
        session.undo()
        assert popup(session) == changed
        session.redo()
        assert labels(popup(session))[:2] == ["Aucun", "Français"]

    def test_removed_and_undone(self, session: Any) -> None:
        make(session)
        made = popup(session)
        session.apply("remove_popup", {"title_id": session.film})
        assert popup(session) is None
        session.undo()
        assert popup(session) == made

    def test_nothing_to_remove_is_no_step(self, session: Any) -> None:
        session.apply("remove_popup", {"title_id": session.film})
        session.undo()  # the step before: the film itself
        assert session.state()["titles"] == []

    def test_a_title_that_is_not_there(self, session: Any) -> None:
        for operation in ("create_popup", "remove_popup"):
            with pytest.raises(KeyError):
                session.apply(operation, {"title_id": "nowhere"})

    def test_a_title_takes_its_pop_up_menu_with_it(self, session: Any) -> None:
        make(session)
        made = popup(session)
        session.apply("delete_title", {"title_id": session.film})
        assert session.project.every_menu() == session.project.menus
        session.undo()
        assert popup(session) == made

    def test_its_texts_are_in_the_language_of_the_application(
        self, session: Any, language: None
    ) -> None:
        make(session)
        i18n.install("en")
        made = ["Menu principal", "Depuis le début", "Fermer"]
        assert labels(popup(session))[-3:] == made  # as it was made
        make(session)
        assert labels(popup(session))[:2] == ["Français", "English"]  # as each language says it
        assert labels(popup(session))[-3] == i18n.tr("Menu principal") != "Menu principal"


class TestEditing:
    """The operations of a menu are those of a pop-up menu too."""

    def test_the_elements_of_a_pop_up_menu(self, session: Any) -> None:
        menu_id = make(session)
        text = added(session, menu_id, kind="text")
        where = {"menu_id": menu_id, "element_id": text}
        session.apply("set_element", {**where, "field": "text", "value": "Un film"})
        session.apply("set_rect", {**where, "x": 100, "y": 60, "width": 400, "height": 80})
        shown = element(session, text)
        assert (shown["text"], shown["x"], shown["y"]) == ("Un film", 100, 60)
        chosen = {"menu_id": menu_id, "element_ids": [text]}
        session.apply("align_elements", {**chosen, "mode": "right"})
        assert element(session, text)["x"] == 1920 - 400
        session.apply("reorder_elements", {**chosen, "mode": "back"})
        assert popup(session)["elements"][0]["id"] == text
        [clone] = session.apply("duplicate_elements", chosen)["element_ids"]
        assert element(session, clone)["text"] == "Un film"
        session.apply("delete_elements", chosen)
        assert text not in {each["id"] for each in popup(session)["elements"]}
        # and the menu of the disc has none of it
        assert session.state()["menus"][0]["elements"] == []

    def test_a_text_typed_is_undone_in_one_step(self, session: Any) -> None:
        menu_id = make(session)
        caption = first(popup(session), "text")
        where = {"menu_id": menu_id, "element_id": caption["id"], "field": "text"}
        for typed in ("V", "Vo", "Voix"):
            session.apply("set_element", {**where, "value": typed}, merge="text")
        session.undo()
        assert element(session, caption["id"]) == caption

    def test_a_number_typed_is_judged_from_where_the_element_was_when_it_began(
        self, session: Any
    ) -> None:
        """As in any menu of the disc: an arrow that stands from 91 pixels above the menu, and has
        -50 typed in its start one digit at a time, ends 50 pixels above it. Were the run looked
        for in the menus of the disc alone, -50 would be judged from where the arrow stood when -5
        came, 5 pixels above the menu, and refused.
        """
        menu_id = make(session)
        session.project.titles[0].popup.elements.append(copy.deepcopy(ARROW_ABOVE))
        shown = element(session, ARROW_ABOVE.id)
        assert shown["y"] == -91
        box = {name: shown[name] for name in ("x", "width", "height")}
        where = {"menu_id": menu_id, "element_id": ARROW_ABOVE.id}
        for start in (-5, -50):
            session.apply("set_rect", {**where, **box, "y": start}, merge="rect-y-a")
            assert element(session, ARROW_ABOVE.id)["y"] == start

    def test_the_buttons_of_a_pop_up_menu(self, session: Any) -> None:
        menu_id = make(session)
        *_, main, close = buttons(popup(session))
        where = {"menu_id": menu_id, "element_id": close["id"]}
        chapter = {"kind": "play_chapter", "title_id": session.film, "chapter_number": 2}
        session.apply("set_actions", {**where, "actions": [chapter]})
        [action] = element(session, close["id"])["actions"]
        assert (action["kind"], action["chapter_number"]) == ("play_chapter", 2)
        session.apply("set_navigation", {**where, "direction": "left"})
        assert element(session, close["id"])["navigation"]["left"] is None
        session.apply("auto_navigation", {"menu_id": menu_id})
        assert element(session, close["id"])["navigation"]["left"] == main["id"]
        session.apply(
            "set_menu", {"menu_id": menu_id, "field": "default_button_id", "value": main["id"]}
        )
        assert popup(session)["default_button_id"] == main["id"]

    def test_the_look_of_a_button_goes_to_the_whole_project(self, session: Any) -> None:
        """ "Give it to every button of the project": those of the pop-up menus are among them."""
        [disc_menu] = session.state()["menus"]
        play = added(session, disc_menu["id"], kind="button")
        menu_id = make(session)
        where = {"menu_id": disc_menu["id"], "element_id": play}
        session.apply("set_element", {**where, "field": "style.normal.fill", "value": "#123456"})
        session.apply("copy_style", where)
        assert buttons(popup(session))[0]["style"]["normal"]["fill"] != "#123456FF"
        session.apply("copy_style", {**where, "everywhere": True})
        assert {each["style"]["normal"]["fill"] for each in buttons(popup(session))} == {
            "#123456FF"
        }
        # and the other way: from a button of the pop-up menu to those of that menu alone
        close = buttons(popup(session))[-1]["id"]
        there = {"menu_id": menu_id, "element_id": close}
        session.apply("set_element", {**there, "field": "style.normal.fill", "value": "#654321"})
        session.apply("copy_style", there)
        assert buttons(popup(session))[0]["style"]["normal"]["fill"] == "#654321FF"
        assert buttons(session.state()["menus"][0])[0]["style"]["normal"]["fill"] == "#123456FF"

    def test_the_look_given_to_the_whole_project_leaves_the_standard_menus_following(
        self, session: Any
    ) -> None:
        """They take the colors only: their sizes fit their rows."""
        [disc_menu] = session.state()["menus"]
        play = added(session, disc_menu["id"], kind="button")
        make(session)
        where = {"menu_id": disc_menu["id"], "element_id": play}
        session.apply("set_element", {**where, "field": "style.corner_radius", "value": 40})
        session.apply("set_element", {**where, "field": "style.normal.fill", "value": "#123456"})
        radius = buttons(popup(session))[0]["style"]["corner_radius"]
        session.apply("copy_style", {**where, "everywhere": True})
        given = buttons(popup(session))
        assert {each["style"]["normal"]["fill"] for each in given} == {"#123456FF"}
        assert given[0]["style"]["corner_radius"] == radius
        title = session.project.titles[0]
        assert title.id in standard_titles(session.project)

    def test_a_color_replaced_everywhere(self, session: Any) -> None:
        make(session)
        bar = first(popup(session), "shape")
        assert bar["fill"].startswith("#0B1220")
        session.apply("replace_color", {"old": "#0B1220", "new": "#400000"})
        assert first(popup(session), "shape")["fill"] == "#400000" + bar["fill"][7:]


class TestWhatItCannotBe:
    """A pop-up menu is shown by its key over its title, and by nothing else."""

    @pytest.mark.parametrize(
        ("operation", "arguments"),
        [
            ("set_top_menu", {}),
            ("duplicate_menu", {}),
            ("delete_menu", {}),
            ("set_music", {"path": "song.mp3"}),
            ("set_music", {}),
            ("set_menu", {"field": "background.kind", "value": "image"}),
            ("set_menu", {"field": "background.color", "value": "#FF0000"}),
            ("set_menu", {"field": "background.image_path", "value": "back.png"}),
            ("set_menu", {"field": "background.video_path", "value": "loop.mp4"}),
            ("set_menu", {"field": "clip_duration", "value": 30}),
            ("set_menu", {"field": "music.fade_in", "value": 2}),
        ],
    )
    def test_a_menu_of_the_disc(
        self, editor: ModuleType, session: Any, operation: str, arguments: dict[str, str]
    ) -> None:
        menu_id = make(session)
        before = session.state()
        with pytest.raises(editor.EditError, match=menu_id):
            session.apply(operation, {"menu_id": menu_id, **arguments})
        assert session.state() == before

    def test_the_target_of_a_jump(self, editor: ModuleType, session: Any) -> None:
        menu_id = make(session)
        [disc_menu] = session.state()["menus"]
        play = added(session, disc_menu["id"], kind="button")
        close = buttons(popup(session))[-1]["id"]
        before = session.state()
        jump = {"kind": "jump_menu", "menu_id": menu_id}
        refused: list[tuple[str, dict[str, Any]]] = [
            ("set_first_play", {"action": jump}),
            ("set_end_action", {"title_id": session.film, "action": jump}),
            ("set_actions", {"menu_id": disc_menu["id"], "element_id": play, "actions": [jump]}),
            ("set_actions", {"menu_id": menu_id, "element_id": close, "actions": [jump]}),
        ]
        for operation, arguments in refused:
            with pytest.raises(editor.EditError, match=menu_id):
                session.apply(operation, arguments)
        assert session.state() == before
        # the menus of the disc remain where a button of a pop-up menu can lead
        there = {"kind": "jump_menu", "menu_id": disc_menu["id"]}
        session.apply("set_actions", {"menu_id": menu_id, "element_id": close, "actions": [there]})
        assert element(session, close)["actions"][0]["menu_id"] == disc_menu["id"]


def with_popup(project: Project, folder: Path) -> Menu:
    """``project`` (the sample one) with a pop-up menu on its first title, which has a logo and —
    from another editor — a background and a music that the disc does not use.
    """
    title = project.titles[0]
    menu = standard_popup(project, title)
    menu.elements.append(ImageElement(path=Path("img/corner.png"), rect=Rect(1600, 60, 200, 100)))
    menu.background.kind = BackgroundKind.IMAGE
    menu.background.image_path = Path("img/unused.png")
    menu.music = MenuMusic(path=Path("sounds/unused.mp3"), duration_ms=1_000)
    title.popup = menu
    touch(folder / "img" / "corner.png")
    return menu


class TestTheFile:
    def test_a_file_saved_back_is_the_same_file(
        self, editor: ModuleType, tmp_path: Path, sample_project: Project
    ) -> None:
        folder = tmp_path / "disc"
        with_popup(sample_project, folder)
        file = disc(folder, sample_project)
        session = opened(editor, file, folder)
        assert session.state()["missing"] == []
        out = tmp_path / "out.bdstyler"
        session.export(out, folder)
        assert out.read_bytes() == file.read_bytes()
        assert read(out)["schema_version"] == Project.SCHEMA_VERSION >= 8

    def test_a_pop_up_menu_made_on_the_phone_is_read_by_the_desktop(
        self, session: Any, tmp_path: Path
    ) -> None:
        make(session)
        out = tmp_path / "film.bdstyler"
        session.export(out, tmp_path)
        [title] = load_project(out).titles
        assert title.popup is not None
        assert [button.label for button in title.popup.buttons()] == labels(popup(session))
        assert title.popup.id == popup(session)["id"]

    def test_a_missing_picture_is_found_again(
        self, editor: ModuleType, tmp_path: Path, sample_project: Project
    ) -> None:
        """Its pictures are files that the disc needs, under the name of the title; its background
        and its music are not: the disc uses neither.
        """
        folder = tmp_path / "disc"
        menu = with_popup(sample_project, folder)
        file = disc(folder, sample_project)
        (folder / "img" / "corner.png").unlink()
        session = opened(editor, file, folder)
        [entry] = session.state()["missing"]
        assert (entry["name"], entry["kind"]) == ("corner.png", "image")
        assert entry["used_by"] == [f"Menu pop-up de « {sample_project.titles[0].name} »"]
        shown = session.state()["titles"][0]["popup"]["elements"][-1]
        assert shown["missing"] and menu.elements[-1].id == shown["id"]

        found = touch(tmp_path / "phone" / "corner.png").as_posix()
        assert session.apply("find_files", {"candidates": [found]}) == 1
        assert session.state()["missing"] == []
        shown = session.state()["titles"][0]["popup"]["elements"][-1]
        assert (shown["path"], shown["missing"]) == (found, False)

    def test_a_missing_picture_of_one_of_its_buttons_is_to_be_found(
        self, editor: ModuleType, tmp_path: Path, sample_project: Project
    ) -> None:
        folder = tmp_path / "disc"
        menu = with_popup(sample_project, folder)
        menu.buttons()[0].style.image_path = Path("img/face.png")  # never there
        file = disc(folder, sample_project)
        session = opened(editor, file, folder)
        [entry] = session.state()["missing"]
        assert (entry["name"], entry["kind"]) == ("face.png", "image")
        assert entry["used_by"] == [f"Menu pop-up de « {sample_project.titles[0].name} »"]

    def test_unsaved_changes_come_back_with_it(
        self, bridge: ModuleType, tmp_path: Path, ffprobe: None
    ) -> None:
        made = on_the_bridge(bridge, tmp_path)
        [kept] = json.loads(bridge.editor_recoverable())
        restored = answer(bridge.editor_restore(kept["session"]))
        assert restored["state"]["titles"][0]["popup"]["id"] == made["result"]["menu_id"]


def on_the_bridge(bridge: ModuleType, folder: Path) -> dict[str, Any]:
    """What Kotlin gets when a title of a new disc is given its pop-up menu."""
    bridge.editor_new("blank", "")
    video = json.dumps({"paths": [touch(folder / "Film.mkv").as_posix()]})
    [film] = answer(bridge.editor_edit("add_videos", video, ""))["result"]["added"]
    made = answer(bridge.editor_edit("create_popup", json.dumps({"title_id": film}), ""))
    assert made["error"] is None
    return made


class TestTheProblems:
    def test_a_problem_names_the_pop_up_menu_the_element_and_the_title(self, session: Any) -> None:
        """What a tap on the problem needs: the menu to open, and what to select in it."""
        menu_id = make(session)
        sound = buttons(popup(session))[0]
        where = {"menu_id": menu_id, "element_ids": [sound["id"]]}
        [clone] = session.apply("duplicate_elements", where)["element_ids"]  # over its model
        issues = [each for each in session.state()["issues"] if each["title_id"]]
        [overlap] = [each for each in issues if each["severity"] == "error"]
        assert overlap["code"] == "popup.buttons_overlap"
        assert (overlap["menu_id"], overlap["element_id"]) == (menu_id, clone)
        assert overlap["title_id"] == session.film
        assert overlap["message"].startswith("Menu pop-up de « Film »")


class TestTheDisc:
    def test_the_size_of_the_disc_takes_it_along_in_one_step(self, session: Any) -> None:
        make(session)
        before = popup(session)
        session.apply("set_disc", {"field": "video_format", "value": "720"})
        after = popup(session)
        assert (after["width"], after["height"], after["burnable"]) == (1280, 720, True)
        assert after["elements"][0]["x"] == 64  # 96 in 1920
        session.undo()
        assert popup(session) == before

    def test_a_pop_up_menu_of_another_size_is_converted(self, session: Any) -> None:
        """A file made elsewhere may hold one of another size: it is brought to that of the disc as
        a menu is."""
        menu_id = make(session)
        session.project.titles[0].popup.resolution = MenuResolution.HD_720
        assert popup(session)["burnable"] is False
        value = session.project.disc.menu_resolution.value
        session.apply("set_menu", {"menu_id": menu_id, "field": "resolution", "value": value})
        assert popup(session)["burnable"] and popup(session)["width"] == 1920

    def test_the_phone_draws_its_elements(
        self, bridge: ModuleType, tmp_path: Path, ffprobe: None
    ) -> None:
        made = on_the_bridge(bridge, tmp_path)
        elements = made["state"]["titles"][0]["popup"]["elements"]
        pictures = answer(bridge.editor_pictures(made["result"]["menu_id"], "selected"))
        assert set(pictures) == {each["id"] for each in elements}
        assert not [picture for picture in pictures.values() if picture.get("error")]


class TestTheSlots:
    def test_a_button_that_leads_to_an_empty_slot_goes_with_it(self, editor: ModuleType) -> None:
        """ "Remove the empty slots" looks at the buttons of the pop-up menus too: their menu is
        not one of the menus of the disc, and was not found."""
        session = editor.Editor.new("series")
        project: Project = session.project
        film, second, *_ = project.titles
        film.source_path = Path("episode 1.mkv")
        film.popup = standard_popup(project, film)
        to_the_next = Button(
            rect=Rect(0, 0, 200, 60),
            label="Next",
            actions=[Action(kind=ActionKind.JUMP_TITLE, title_id=second.id)],
        )
        film.popup.elements += [to_the_next, TextElement(text="Kept")]
        film.popup.default_button_id = to_the_next.id

        session.apply("remove_empty_slots", {})
        [title] = session.project.titles
        assert title.id == film.id and title.popup is not None
        left = title.popup.buttons()
        assert left and to_the_next.id not in {button.id for button in left}
        assert title.popup.default_button_id is None
        assert isinstance(title.popup.elements[-1], TextElement)
        session.undo()
        back: Any = session.project.titles[0].popup
        assert back.default_button_id == to_the_next.id
