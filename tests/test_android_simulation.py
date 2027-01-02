"""The disc tried with the remote control in the editor of the Android application
(``bdstyler_android.simulation``): played as the player of the core plays it, or its menus alone
where it cannot be made yet.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from bdstyler.core.templates import build_template
from bdstyler.models import Action, ActionKind, Button, ButtonState, SubtitleTrack

from .test_android_bridge import run_android
from .test_android_editor_kotlin import function, sources, squeezed

ANDROID_PYTHON = Path(__file__).resolve().parents[1] / "android" / "app" / "src" / "main" / "python"


@pytest.fixture
def editor(monkeypatch: pytest.MonkeyPatch) -> Iterator[ModuleType]:
    monkeypatch.syspath_prepend(str(ANDROID_PYTHON))
    from bdstyler_android import editor

    yield editor


def movie(editor: ModuleType) -> Any:
    """The "movie" template: a film slot, a main menu (play, chapters) and a chapter menu."""
    return editor.Editor(build_template("movie"))


def labelled(menu: Any, label: str) -> Button:
    return next(button for button in menu.buttons() if button.label == label)


def test_the_disc_is_played_with_the_remote_from_the_menu_shown(editor: ModuleType) -> None:
    session = movie(editor)
    main, chapters = session.project.menus
    film = session.project.titles[0]

    started = session.simulate("start", chapters.id)

    first = chapters.buttons()[0]
    assert (started["screen"], started["menu"], started["focus"]) == ("menu", chapters.id, first.id)
    assert started["lines"] == [] and started["chapters"] == [] and started["problem"] == ""
    assert session.simulate("down")["focus"] == first.navigation.down
    assert session.simulate("up")["focus"] == first.id
    assert session.simulate("up")["focus"] == first.id  # nothing above
    # nothing on that side: the grid goes round, "Retour" being read after its last button
    assert session.simulate("left")["focus"] == labelled(chapters, "Retour").id
    assert session.simulate("right")["focus"] == first.id

    second = chapters.buttons()[1]
    played = session.simulate("activate", second.id)
    assert (played["screen"], played["menu"], played["focus"]) == ("movie", "", "")
    assert played["lines"][0] == film.name
    assert played["chapters"] == [[0.0, 1.0]] and played["chapter"] == 1
    # a slot has no video yet: it has one chapter, and the message says so
    assert played["message"].startswith(f"« {second.label} » → ")
    assert "⚠" in played["message"]
    refused = session.simulate("next_chapter")
    assert (refused["screen"], refused["chapter"]) == ("movie", 1)

    ended = session.simulate("end")
    assert (ended["screen"], ended["menu"], ended["focus"]) == (
        "menu",
        main.id,
        main.default_button().id,
    )
    assert session.simulate("top_menu")["menu"] == main.id


def test_a_menu_entered_starts_from_its_default_button(editor: ModuleType) -> None:
    session = movie(editor)
    main, chapters = session.project.menus
    session.simulate("start", main.id)
    to_chapters = labelled(main, "Chapitres")
    assert session.simulate("down")["focus"] == to_chapters.id

    entered = session.simulate("activate", to_chapters.id)

    assert entered["menu"] == chapters.id
    assert entered["focus"] == chapters.default_button().id
    back = session.simulate("activate", labelled(chapters, "Retour").id)
    assert (back["menu"], back["focus"]) == (main.id, main.default_button().id)


def test_the_pop_up_menu_of_a_film_opens_over_it(editor: ModuleType) -> None:
    session = movie(editor)
    film = session.project.titles[0]
    session.apply("create_popup", {"title_id": film.id})
    popup = session.project.titles[0].popup
    assert popup is not None

    opened = session.simulate("start", popup.id)

    assert (opened["screen"], opened["menu"]) == ("movie", popup.id)
    assert opened["focus"] == popup.default_button().id
    assert opened["lines"][0] == film.name  # the film behind the menu
    closed = session.simulate("popup")
    assert (closed["screen"], closed["menu"], closed["focus"]) == ("movie", "", "")
    again = session.simulate("popup")
    assert (again["menu"], again["focus"]) == (popup.id, popup.default_button().id)
    # a button of a pop-up menu that does nothing closes it
    stays = session.simulate("activate", labelled(popup, "Fermer").id)
    assert (stays["screen"], stays["menu"]) == ("movie", "")
    left = session.simulate("popup")
    out = session.simulate("activate", labelled(popup, "Menu principal").id)
    assert left["menu"] == popup.id
    assert (out["screen"], out["menu"]) == ("menu", session.project.main_menu().id)


def ok_code(where: str) -> str:
    """What the Kotlin runs for the OK of the simulation, that of the ``screen`` or those of a
    ``keyboard``.
    """
    text = dict(sources())["Simulation.kt"]
    if where == "screen":
        written = squeezed(function(text, "Remote"))
        button = r"Button\( onClick = \{ (.+?) \}, enabled = played\.focus != null"
        found = re.search(button, written)
    else:
        written = squeezed(function(text, "remoteKey"))
        keys = r"Key\.Enter, Key\.NumPadEnter, Key\.DirectionCenter, Key\.Spacebar"
        found = re.search(rf"{keys} -> (.+?) Key\.MoveHome", written)
    assert found is not None, where
    return found[1]


@pytest.mark.parametrize("where", ["screen", "keyboard"])
def test_ok_pressed_just_after_an_arrow_is_on_the_button_that_the_arrow_leads_to(
    editor: ModuleType, where: str
) -> None:
    """The model sends each key to the one thread of the core, which plays them in order, and the
    screen may not have shown an arrow yet when OK is pressed (that thread still drawing the
    pictures of a key). OK is then on the button that has the keys once the arrow is played, as on
    a player, not on the one that the screen shows.
    """
    session = movie(editor)
    main, chapters = session.project.menus
    shown = session.simulate("start", main.id)  # what the screen shows, until it is drawn again
    assert shown["focus"] != labelled(main, "Chapitres").id

    model = squeezed(dict(sources())["Editor.kt"])
    code = ok_code(where)
    if code == "model.ok()":  # the focus is read when the core comes to the key
        assert "fun ok() = task { _simulation.value?.focus?.let(::activate) }" in model

        def pressed(state: dict[str, Any]) -> Any:
            return session.simulate("activate", state["focus"])

    else:  # the focus of the screen, read as the key is pressed
        assert code == "played.focus?.let { model.press(it) }"

        def pressed(state: dict[str, Any]) -> Any:
            return session.simulate("activate", shown["focus"])

    state = shown
    for key in (lambda state: session.simulate("down"), pressed):  # queued, then played in turn
        state = key(state)

    assert (state["screen"], state["menu"]) == ("menu", chapters.id)
    # a touch still names the button that is touched
    assert "fun press(buttonId: String) = task { activate(buttonId) }" in model


def unplannable(editor: ModuleType) -> Any:
    """The "movie" template with a subtitle file that is not there: no disc can be planned."""
    session = movie(editor)
    session.project.titles[0].subtitle_tracks.append(
        SubtitleTrack(path=Path("nowhere.srt"), language="fre")
    )
    return session


def test_where_the_disc_cannot_be_made_the_menus_alone_are_played(editor: ModuleType) -> None:
    session = unplannable(editor)
    main, chapters = session.project.menus

    started = session.simulate("start", main.id)

    assert started["problem"].startswith("Simulation des menus seulement")
    assert "nowhere.srt" in started["problem"]
    assert (started["screen"], started["menu"], started["focus"]) == (
        "menu",
        main.id,
        main.default_button().id,
    )
    to_chapters = labelled(main, "Chapitres")
    assert session.simulate("down")["focus"] == to_chapters.id
    entered = session.simulate("activate", to_chapters.id)
    assert (entered["menu"], entered["focus"]) == (chapters.id, chapters.default_button().id)
    assert entered["message"] == "« Chapitres » → Aller au menu « Chapitres »"
    said = session.simulate("activate", labelled(chapters, "Chapitre 2").id)
    assert said["menu"] == chapters.id
    assert said["message"] == "« Chapitre 2 » → Lire « Film » au chapitre 2"
    for key in ("next_chapter", "previous_chapter", "end", "popup"):
        assert session.simulate(key) == said, key  # there is no film to act on
    home = session.simulate("top_menu")
    assert (home["menu"], home["focus"]) == (main.id, main.default_button().id)


def test_a_hidden_button_keeps_no_focus_without_the_disc(editor: ModuleType) -> None:
    session = unplannable(editor)
    main = session.project.menus[0]
    play, to_chapters = main.buttons()
    main.default_button_id = play.id
    play.visible = False

    started = session.simulate("start", main.id)

    assert started["focus"] == to_chapters.id
    assert session.simulate("up")["focus"] == to_chapters.id  # up leads to the hidden one


def test_a_change_made_meanwhile_plans_the_disc_again_from_the_menu_shown(
    editor: ModuleType,
) -> None:
    session = movie(editor)
    main, chapters = session.project.menus
    session.simulate("start", main.id)
    session.simulate("activate", labelled(main, "Chapitres").id)
    session.simulate("down")  # off the default button

    session.apply("set_name", {"name": "Other"})
    after = session.simulate("down")

    # planned again from the chapter menu, the default button first, then the key
    assert after["menu"] == chapters.id
    assert after["focus"] == chapters.default_button().navigation.down


def test_a_key_before_any_start_is_refused(editor: ModuleType) -> None:
    with pytest.raises(editor.EditError, match="no simulation"):
        movie(editor).simulate("down")


def test_a_key_that_is_none_is_refused(editor: ModuleType) -> None:
    session = movie(editor)
    session.simulate("start", session.project.menus[0].id)
    with pytest.raises(ValueError, match="nonsense"):
        session.simulate("nonsense")


def test_the_button_that_has_the_keys_is_drawn_as_the_disc_draws_it(
    editor: ModuleType,
) -> None:
    from bdstyler_android import preview

    session = movie(editor)
    main = session.project.menus[0]
    play, to_chapters = main.buttons()
    pictures = preview.Pictures()
    normal = pictures.of_menu(main, ButtonState.NORMAL)
    selected = pictures.of_menu(main, ButtonState.SELECTED)
    activated = pictures.of_menu(main, ButtonState.ACTIVATED)

    focused = pictures.of_menu(main, ButtonState.NORMAL, to_chapters.id)
    pressed = pictures.of_menu(main, ButtonState.NORMAL, to_chapters.id, ButtonState.ACTIVATED)

    assert focused[to_chapters.id]["key"] == selected[to_chapters.id]["key"]
    assert pressed[to_chapters.id]["key"] == activated[to_chapters.id]["key"]
    assert focused[play.id]["key"] == pressed[play.id]["key"] == normal[play.id]["key"]


def test_the_bridge_plays_the_open_project(
    editor: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from bdstyler_android import bridge

    monkeypatch.setattr(bridge, "_files_dir", tmp_path / "files")
    monkeypatch.setattr(bridge, "_editor", None)
    monkeypatch.setattr(bridge, "_pictures", None)
    state = json.loads(bridge.editor_new("movie", ""))["state"]
    menu = state["menus"][0]["id"]

    started = json.loads(bridge.editor_simulate("start", menu))
    moved = json.loads(bridge.editor_simulate("down"))

    assert started["menu"] == menu and moved["focus"] != started["focus"]
    pictures = json.loads(bridge.editor_pictures(menu, "normal", moved["focus"]))
    plain = json.loads(bridge.editor_pictures(menu, "normal"))
    assert pictures[moved["focus"]]["key"] != plain[moved["focus"]]["key"]
    assert pictures[started["focus"]]["key"] == plain[started["focus"]]["key"]


def test_the_simulation_needs_no_qt() -> None:
    said = run_android(
        "from bdstyler.core.templates import build_template\n"
        "from bdstyler_android import editor\n"
        "session = editor.Editor(build_template('movie'))\n"
        "print(session.simulate('start', session.project.menus[0].id)['screen'])\n"
    )
    assert said.strip() == "menu"


def test_the_end_key_is_offered_in_a_menu_that_ends(editor: ModuleType) -> None:
    session = movie(editor)
    main, chapters = session.project.menus
    chapters.end_action = Action(kind=ActionKind.JUMP_MENU)

    assert session.simulate("start", main.id)["ends"] is False
    assert session.simulate("start", chapters.id)["ends"] is True
    ended = session.simulate("end")
    assert (ended["menu"], ended["ends"]) == (main.id, False)
