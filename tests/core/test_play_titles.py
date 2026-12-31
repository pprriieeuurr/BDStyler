"""The titles that a button plays one after the other (``ActionKind.PLAY_TITLES``, "Play all",
schema 15): the project file, its checks, the plan of the disc, the simulation, what removing
titles does to the lists, and the templates that use it.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from bdstyler.bdmv.plan import Destination, compile_project, plan_from_json, plan_to_json
from bdstyler.core.playback import Player, RemoteKey, Screen, screen_lines
from bdstyler.core.project_io import project_from_dict, project_to_dict
from bdstyler.core.quick_disc import remove_empty_slots
from bdstyler.core.slots import lists_without, picture_following_actions, plan_slot_removal
from bdstyler.core.standard_popup import popups_follow
from bdstyler.core.templates import build_template
from bdstyler.core.title_names import buttons_showing_names, name_following_actions
from bdstyler.diagnostics.expectations import expectations_from_plan
from bdstyler.models import (
    Action,
    ActionKind,
    Button,
    Menu,
    Project,
    Rect,
    Severity,
    Title,
    validate_project,
)


def in_turn(*title_ids: str) -> Action:
    return Action(kind=ActionKind.PLAY_TITLES, title_ids=list(title_ids))


@pytest.fixture
def project(sample_project: Project) -> Project:
    """The sample with a third title, "Film", "Bonus" and "Suite", and a button "all" that
    plays them in turn on the main menu; "Bonus" goes on to "Film" at its end.
    """
    sample_project.add_title(Title(name="Suite", source_path=Path("films/suite.mkv")))
    film, bonus, third = sample_project.titles
    bonus.end_action = Action(kind=ActionKind.JUMP_TITLE, title_id=film.id)
    button = Button(
        id="btn-all",
        label="Tout lire",
        rect=Rect(800, 400, 480, 90),
        actions=[in_turn(film.id, bonus.id, third.id)],
    )
    sample_project.menus[0].elements.append(button)
    return sample_project


def ids(project: Project) -> list[str]:
    return [title.id for title in project.titles]


def main_button(project: Project, button_id: str) -> Button:
    button = project.menus[0].get_button(button_id)
    assert button is not None
    return button


def errors(project: Project) -> list[tuple[str, str]]:
    return [
        (issue.code, issue.message)
        for issue in validate_project(project)
        if issue.severity is Severity.ERROR
    ]


# --------------------------------------------------------------------------- #
# The model, the project file and the checks
# --------------------------------------------------------------------------- #
class TestTheAction:
    def test_it_says_which_titles_it_plays(self) -> None:
        action = in_turn("a", "b")
        assert action.played_titles() == ("a", "b")
        assert Action(kind=ActionKind.JUMP_TITLE, title_id="c").played_titles() == ("c",)
        assert Action(kind=ActionKind.JUMP_MENU).played_titles() == ()
        assert action.leads_only_to({"a", "b", "c"}) and not action.leads_only_to({"a"})
        assert not in_turn().leads_only_to({"a"})

    def test_the_project_file_keeps_it(self, project: Project) -> None:
        data = project_to_dict(project)
        assert project_from_dict(data) == project
        saved = data["project"]["menus"][0]["elements"][-1]["actions"][0]
        assert saved["kind"] == "play_titles" and saved["title_ids"] == ids(project)

    def test_a_list_of_titles_is_checked(self, project: Project) -> None:
        assert errors(project) == []
        film = ids(project)[0]
        action = main_button(project, "btn-all").actions[0]
        action.title_ids = []
        assert errors(project) == [
            (
                "action.titles_empty",
                "Bouton « Tout lire » : aucun titre à lire : choisissez-en au moins un.",
            )
        ]
        action.title_ids = [film, "disparu"]
        assert [code for code, _ in errors(project)] == ["action.target_missing"]
        action.title_ids = [film, ids(project)[1], film]
        assert errors(project) == [
            (
                "action.titles_repeated",
                "Bouton « Tout lire » : « Film » est deux fois dans la liste des titres à lire.",
            )
        ]

    def test_only_buttons_play_several_titles(self, project: Project) -> None:
        project.first_play = in_turn(*ids(project))
        project.titles[0].end_action = in_turn(*ids(project))
        assert [code for code, _ in errors(project)] == ["action.titles_not_allowed"] * 2

    def test_a_pop_up_menu_may_have_it(self, project: Project) -> None:
        button = Button(label="Tout", rect=Rect(100, 900, 300, 80), actions=[])
        button.actions = [in_turn(*ids(project))]
        project.titles[0].popup = Menu(elements=[button])
        assert errors(project) == []


# --------------------------------------------------------------------------- #
# The plan of the disc
# --------------------------------------------------------------------------- #
class TestThePlan:
    def test_the_button_jumps_to_the_first_title_of_its_list(self, project: Project) -> None:
        film, bonus, third = ids(project)
        extra = Button(
            id="btn-again",
            label="Revoir",
            rect=Rect(800, 520, 480, 90),
            actions=[in_turn(film, bonus, third)],
        )
        other = Button(
            id="btn-end", label="Fin", rect=Rect(800, 640, 480, 90), actions=[in_turn(third, film)]
        )
        project.menus[0].elements += [extra, other]
        plan = compile_project(project)
        assert plan.sequences == ((1, 2, 3), (3, 1))  # the same list once
        planned = {button.id: button for button in plan.menus[0].buttons}
        assert [(planned[key].sequence, planned[key].jump) for key in ("btn-all", "btn-end")] == [
            (1, Destination.to_title(1)),
            (2, Destination.to_title(3)),
        ]
        assert planned["btn-again"].sequence == 1 and planned["btn-play"].sequence is None
        assert plan_from_json(plan_to_json(plan)) == plan
        expected = {button.id: button for button in expectations_from_plan(plan).menus[0].buttons}
        assert expected["btn-end"].sequence == (3, 1) and expected["btn-end"].jump == "title:3"
        assert expected["btn-play"].sequence == ()

    def test_a_list_of_one_title_is_a_jump_to_it(self, project: Project) -> None:
        main_button(project, "btn-all").actions = [in_turn(ids(project)[2])]
        plan = compile_project(project)
        planned = next(button for button in plan.menus[0].buttons if button.id == "btn-all")
        assert (plan.sequences, planned.sequence) == ((), None)
        assert planned.jump == Destination.to_title(3)

    def test_only_the_first_destination_is_kept(self, project: Project) -> None:
        button = main_button(project, "btn-all")
        button.actions = [Action(kind=ActionKind.JUMP_MENU), *button.actions]
        plan = compile_project(project)
        planned = next(each for each in plan.menus[0].buttons if each.id == "btn-all")
        assert (plan.sequences, planned.sequence) == ((), None)
        codes = [issue.code for issue in plan.warnings if issue.element_id == "btn-all"]
        assert "button.extra_jump_ignored" in codes

    def test_a_project_without_it_has_the_same_plan(self, sample_project: Project) -> None:
        plan = compile_project(sample_project)
        assert plan.sequences == ()
        assert all(button.sequence is None for menu in plan.menus for button in menu.buttons)


# --------------------------------------------------------------------------- #
# The simulation
# --------------------------------------------------------------------------- #
def player_of(project: Project) -> Player:
    player = Player(compile_project(project))
    player.show_menu(project.menus[0].id)
    return player


def watched(player: Player) -> list[str]:
    """The movie playing, then what follows each end, up to a menu."""
    seen: list[str] = []
    for _ in range(10):
        state = player.state
        if state.screen is not Screen.MOVIE or state.title is None:
            return [*seen, state.menu.name if state.screen is Screen.MENU else "stop"]
        seen.append(state.title.name)
        player.press(RemoteKey.END)
    raise AssertionError(seen)


class TestTheSimulation:
    def test_the_titles_play_one_after_the_other(self, project: Project) -> None:
        player = player_of(project)
        state = player.activate("btn-all")
        assert state.message == "« Tout lire » → « Film », chapitre 1"
        assert screen_lines(state)[1] == "Chapitre 1 sur 2 · 0:00 · à la suite : titre 1 sur 3"
        state = player.press(RemoteKey.END)
        assert state.message == "Fin de « Film » → « Bonus », chapitre 1"
        assert watched(player) == ["Bonus", "Suite", "Menu principal"]

    def test_a_title_started_alone_ends_as_its_end_says(self, project: Project) -> None:
        player = player_of(project)
        player.activate("btn-all")
        player.top_menu()  # back to the menu in the middle of the list
        player.activate("btn-extras")  # "Bonus", which goes on to "Film"
        assert screen_lines(player.state)[1] == "Chapitre 1 sur 1 · 0:00"
        assert watched(player) == ["Bonus", "Film", "Menu principal"]

    def test_the_end_of_the_last_title_applies(self, project: Project) -> None:
        film = ids(project)[0]
        project.titles[2].end_action = Action(kind=ActionKind.JUMP_TITLE, title_id=film)
        player = player_of(project)
        player.activate("btn-all")
        assert watched(player) == ["Film", "Bonus", "Suite", "Film", "Menu principal"]

    def test_the_pop_up_menu_plays_lists_too(self, project: Project) -> None:
        film, _, third = ids(project)
        again = Button(id="p-again", label="Relire", rect=Rect(100, 900, 300, 80))
        again.actions = [in_turn(film, third)]
        chapter = Button(id="p-ch2", label="Chapitre 2", rect=Rect(500, 900, 300, 80))
        chapter.actions = [Action(kind=ActionKind.PLAY_CHAPTER, title_id=film, chapter_number=2)]
        project.titles[0].popup = Menu(elements=[again, chapter])
        player = player_of(project)
        player.activate("btn-all")
        player.press(RemoteKey.POPUP)
        state = player.activate("p-ch2")  # within the movie: the list goes on
        assert state.chapter == 2 and state.sequence == (1, 2, 3)
        player.press(RemoteKey.POPUP)
        state = player.activate("p-again")  # the movie again, at the head of another list
        assert state.chapter == 1 and state.sequence == (1, 3)
        assert watched(player) == ["Film", "Suite", "Menu principal"]
        player.activate("btn-play")  # one title
        player.press(RemoteKey.POPUP)
        assert player.activate("p-ch2").sequence == ()


# --------------------------------------------------------------------------- #
# Titles removed
# --------------------------------------------------------------------------- #
class TestRemovedTitles:
    def test_the_lists_lose_the_title_removed(self, project: Project) -> None:
        film, bonus, third = ids(project)
        menu = project.menus[0]
        assert lists_without(project, {bonus}) == {(menu.id, "btn-all"): [in_turn(film, third)]}
        assert lists_without(project, {film, bonus, third}) == {}  # nothing left to play

    def test_removing_empty_slots_keeps_the_lists_of_the_videos_there(
        self, project: Project
    ) -> None:
        film, bonus, third = ids(project)
        project.titles[1].source_path = None
        alone = Button(id="btn-slot", label="Bonus", rect=Rect(800, 700, 300, 80))
        alone.actions = [in_turn(bonus)]
        project.menus[0].elements.append(alone)
        removal = plan_slot_removal(project)
        menu = project.menus[0].id
        assert set(removal.buttons[menu]) == {"btn-extras", "btn-slot"}
        assert removal.actions[menu, "btn-all"] == [in_turn(film, third)]
        remove_empty_slots(project)
        assert main_button(project, "btn-all").actions == [in_turn(film, third)]
        assert project.menus[0].get_button("btn-slot") is None
        assert errors(project) == []

    def test_a_button_of_empty_slots_only_goes(self, project: Project) -> None:
        for title in project.titles[1:]:
            title.source_path = None
        main_button(project, "btn-all").actions = [in_turn(*ids(project)[1:])]
        remove_empty_slots(project)
        assert project.menus[0].get_button("btn-all") is None

    def test_the_picture_of_a_button_follows_the_first_title(self, project: Project) -> None:
        film, bonus, _ = ids(project)
        button = main_button(project, "btn-play")
        button.thumbnail_title_id = film
        fields = picture_following_actions(project, button, [in_turn(bonus, film)])
        assert fields == {"thumbnail_title_id": bonus}

    def test_the_name_of_one_video_is_not_that_of_a_list(self, project: Project) -> None:
        button = main_button(project, "btn-play")
        button.label = "Film"
        button.actions = [in_turn(*ids(project))]
        shown = [button.id for _, button, _ in buttons_showing_names(project)]
        assert "btn-play" not in shown
        assert name_following_actions(project, button, [in_turn(*ids(project)[1:])]) == {}


# --------------------------------------------------------------------------- #
# Templates
# --------------------------------------------------------------------------- #
def test_a_template_with_some_videos_plays_only_those(tmp_path: Path) -> None:
    project = build_template("series")
    for title in project.titles[:3]:
        title.source_path = tmp_path / f"{title.id}.mkv"
    with popups_follow(project):
        remove_empty_slots(project)
    button = next(b for b in project.menus[0].buttons() if b.label == "Tout lire")
    assert button.actions == [in_turn(*ids(project))] and len(project.titles) == 3
    assert errors(project) == []
