"""Buttons that resume the video left for the menus (EXPERIMENTAL): the project, its checks, the
plan of the disc, the simulation, and what follows the jumps of buttons in the editors.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from bdstyler.bdmv.plan import (
    Destination,
    DestinationKind,
    DiscPlan,
    PlanError,
    compile_project,
    plan_from_json,
    plan_to_json,
)
from bdstyler.core.playback import Playback, Player, RemoteKey, Screen
from bdstyler.core.project_io import load_project, save_project
from bdstyler.core.slots import plan_slot_removal
from bdstyler.core.title_names import buttons_showing_names
from bdstyler.models import (
    Action,
    ActionKind,
    Button,
    Chapter,
    Menu,
    Project,
    Rect,
    Severity,
    SubtitleTrack,
    Title,
    TrackSelection,
    validate_project,
)

SRT = "1\n00:00:01,000 --> 00:00:03,000\nBonjour\n"


def resume() -> Action:
    return Action(kind=ActionKind.RESUME)


def play(title: Title) -> Action:
    return Action(kind=ActionKind.JUMP_TITLE, title_id=title.id)


def to_menu(menu: Menu | None = None) -> Action:
    return Action(kind=ActionKind.JUMP_MENU, menu_id=menu.id if menu else None)


def sound(number: int) -> Action:
    return Action(kind=ActionKind.SET_AUDIO, stream_number=number)


def subtitles(number: int | None) -> Action:
    return Action(kind=ActionKind.SET_SUBTITLE, stream_number=number)


def buttons(menu: Menu, *specs: tuple[str, list[Action]]) -> None:
    """Puts the buttons ``(id, actions)`` on ``menu``, the id their label too."""
    for row, (ident, actions) in enumerate(specs):
        rect = Rect(160, 100 + 100 * row, 600, 80)
        menu.elements.append(Button(id=ident, label=ident, rect=rect, actions=actions))
    menu.default_button_id = specs[0][0]


@pytest.fixture
def project(tmp_path: Path) -> Project:
    """A film with two sounds, two subtitle tracks and three chapters, with a pop-up menu, a bonus
    video, a main menu with a "resume" button and a second menu with one too.
    """
    for name in ("fra.srt", "eng.srt"):
        (tmp_path / name).write_text(SRT, encoding="utf-8")
    project = Project.new("Reprise")
    film = Title(
        name="Film",
        source_path=tmp_path / "film.mkv",
        chapters=[Chapter(time_ms=0), Chapter(time_ms=60_000), Chapter(time_ms=120_000)],
        audio_tracks=[
            TrackSelection(stream_index=1, language="fra"),
            TrackSelection(stream_index=2, language="eng"),
        ],
        subtitle_tracks=[
            SubtitleTrack(path=tmp_path / "fra.srt", language="fra"),
            SubtitleTrack(path=tmp_path / "eng.srt", language="eng"),
        ],
    )
    bonus = Title(name="Bonus", source_path=tmp_path / "bonus.mkv")
    project.add_title(film)
    project.add_title(bonus)
    main = project.menus[0]
    scenes = Menu(name="Scènes")
    project.add_menu(scenes)
    second = Action(kind=ActionKind.PLAY_CHAPTER, title_id=film.id, chapter_number=2)
    buttons(
        main,
        ("Lire", [play(film)]),
        ("Chapitre 2", [second]),
        ("Reprendre", [resume()]),
        ("Scènes", [to_menu(scenes)]),
        ("VO", [sound(2), subtitles(2)]),
        ("Reprendre en VO", [sound(2), resume()]),
        ("Bonus", [play(bonus)]),
    )
    buttons(scenes, ("Reprendre ici", [resume()]), ("Retour", [to_menu()]))
    film.popup = Menu(name="Pendant le film")
    buttons(
        film.popup,
        ("VO pop-up", [sound(2)]),
        ("Menu principal", [to_menu()]),
        ("Scènes pop-up", [to_menu(scenes)]),
    )
    return project


def errors(project: Project) -> set[str]:
    return {issue.code for issue in validate_project(project) if issue.severity is Severity.ERROR}


class TestTheProject:
    def test_a_saved_project_keeps_the_action(self, project: Project, tmp_path: Path) -> None:
        save_project(project, tmp_path / "reprise.bdstyler")
        read = load_project(tmp_path / "reprise.bdstyler")
        assert read.menus[0].buttons()[2].actions == [resume()]
        assert '"resume"' in (tmp_path / "reprise.bdstyler").read_text(encoding="utf-8")

    def test_a_button_of_a_menu_may_resume(self, project: Project) -> None:
        assert errors(project) == set()

    def test_a_button_of_a_pop_up_menu_may_not(self, project: Project) -> None:
        popup = project.titles[0].popup
        assert popup is not None
        popup.buttons()[0].actions = [resume()]
        assert errors(project) == {"action.resume_not_allowed"}

    @pytest.mark.parametrize("where", ["first_play", "end_action"])
    def test_neither_the_disc_nor_the_end_of_a_video_may(
        self, project: Project, where: str
    ) -> None:
        if where == "first_play":
            project.first_play = resume()
        else:
            project.titles[0].end_action = resume()
        assert errors(project) == {"action.resume_not_allowed"}
        with pytest.raises(PlanError):
            compile_project(project)


class TestThePlan:
    def test_the_button_resumes(self, project: Project) -> None:
        plan = compile_project(project)
        main, scenes = plan.menus
        assert main.buttons[2].jump == Destination(kind=DestinationKind.RESUME)
        assert scenes.buttons[0].jump == Destination(kind=DestinationKind.RESUME)
        assert main.buttons[5].jump == Destination(kind=DestinationKind.RESUME)
        assert plan.resumes
        assert plan_from_json(plan_to_json(plan)) == plan

    def test_it_says_that_it_is_experimental_and_what_a_choice_is_for(
        self, project: Project
    ) -> None:
        plan = compile_project(project)
        warnings = [each for each in plan.warnings if each.code.startswith("button.resume")]
        assert [(each.code, each.element_id) for each in warnings] == [
            ("button.resume_experimental", "Reprendre"),
            ("button.resume_tracks", "Reprendre en VO"),
        ]
        assert "vidéos lancées ensuite" in warnings[1].message

    def test_a_disc_without_it_says_nothing(self, project: Project) -> None:
        project.menus[0].elements = [
            element
            for element in project.menus[0].elements
            if getattr(element, "label", "").split(" ")[0] != "Reprendre"
        ]
        project.menus[1].elements.pop(0)
        project.menus[1].default_button_id = "Retour"
        plan = compile_project(project)
        assert not plan.resumes
        assert not [each for each in plan.warnings if each.code.startswith("button.resume")]


def press(player: Player, label: str) -> Playback:
    state = player.state
    menu = state.menu if state.screen is Screen.MENU else state.popup
    assert menu is not None
    (button,) = [each for each in menu.buttons if each.label == label]
    return player.activate(button.id)


def tracks(state: Playback) -> tuple[int, int | None]:
    return state.audio, state.subtitle


def where(state: Playback) -> tuple[Screen, str | None, int]:
    return state.screen, state.title.name if state.title else None, state.chapter


@pytest.fixture
def plan(project: Project) -> DiscPlan:
    return compile_project(project)


@pytest.fixture
def player(plan: DiscPlan) -> Player:
    player = Player(plan)
    player.show_menu(plan.menus[0].source_id)
    return player


class TestTheSimulation:
    def test_nothing_to_resume_does_nothing(self, player: Player) -> None:
        state = press(player, "Reprendre")
        assert state.screen is Screen.MENU
        assert "aucune lecture à reprendre" in state.message

    def test_the_film_left_with_top_menu_comes_back(self, player: Player) -> None:
        press(player, "Lire")
        player.next_chapter()
        player.press(RemoteKey.TOP_MENU)
        press(player, "Scènes")
        state = press(player, "Reprendre ici")
        assert where(state) == (Screen.MOVIE, "Film", 2)
        assert state.message == "« Reprendre ici » → « Film », chapitre 2"
        # resumed once: nothing is left once it plays again
        assert state.suspended is None

    def test_it_keeps_its_tracks_and_a_choice_is_for_the_next_film(self, player: Player) -> None:
        press(player, "Lire")
        player.press(RemoteKey.TOP_MENU)
        press(player, "VO")
        state = press(player, "Reprendre")
        assert tracks(state) == (1, None)
        player.press(RemoteKey.TOP_MENU)
        assert tracks(press(player, "Lire")) == (2, 2)

    def test_a_button_that_resumes_and_chooses_keeps_the_tracks_of_the_film(
        self, player: Player
    ) -> None:
        press(player, "Lire")
        player.press(RemoteKey.TOP_MENU)
        state = press(player, "Reprendre en VO")
        assert where(state)[:2] == (Screen.MOVIE, "Film")
        assert tracks(state) == (1, None)
        assert state.audio_choice == 2
        assert any("vidéos lancées ensuite" in note for note in state.notes)

    def test_the_pop_up_menu_leaves_the_film_too(self, player: Player) -> None:
        press(player, "Chapitre 2")
        player.popup_key()
        press(player, "VO pop-up")
        player.popup_key()
        press(player, "Scènes pop-up")
        state = press(player, "Reprendre ici")
        assert where(state) == (Screen.MOVIE, "Film", 2)
        assert state.audio == 2

    @pytest.mark.parametrize("started", ["Lire", "Bonus"])
    def test_a_video_started_forgets_the_one_left(self, player: Player, started: str) -> None:
        press(player, "Chapitre 2")
        player.press(RemoteKey.TOP_MENU)
        press(player, started)
        player.press(RemoteKey.END)
        assert press(player, "Reprendre").screen is Screen.MENU

    def test_a_film_played_in_a_list_goes_on_with_the_list(self, project: Project) -> None:
        film, bonus = project.titles
        in_turn = Action(kind=ActionKind.PLAY_TITLES, title_ids=[film.id, bonus.id])
        rect = Rect(960, 100, 600, 80)
        project.menus[0].elements.append(
            Button(id="all", label="Tout lire", rect=rect, actions=[in_turn])
        )
        plan = compile_project(project)
        player = Player(plan)
        player.show_menu(plan.menus[0].source_id)
        press(player, "Tout lire")
        player.press(RemoteKey.TOP_MENU)
        assert where(press(player, "Reprendre"))[:2] == (Screen.MOVIE, "Film")
        assert where(player.press(RemoteKey.END))[:2] == (Screen.MOVIE, "Bonus")

    def test_the_end_of_the_film_leaves_nothing(self, player: Player) -> None:
        press(player, "Lire")
        player.press(RemoteKey.TOP_MENU)
        press(player, "Reprendre")
        player.press(RemoteKey.END)
        assert press(player, "Reprendre").screen is Screen.MENU


class TestTheEditors:
    def test_resuming_counts_as_the_jump_of_a_button(self, project: Project) -> None:
        film = project.titles[0]
        first = project.menus[0].buttons()[0]
        first.actions = [resume(), play(film)]  # the disc resumes: the video is not played
        first.label = film.name
        # "Bonus" still shows the name of the video that it plays
        assert [button.id for _, button, _ in buttons_showing_names(project)] == ["Bonus"]

    def test_removing_the_empty_videos_keeps_a_button_that_resumes(self, project: Project) -> None:
        """A disc keeps the first jump of a button: it resumes, and never shows the menu."""
        scenes = project.menus[1]
        first = project.menus[0].buttons()[2]
        first.actions = [resume(), to_menu(scenes)]
        project.titles[1].source_path = None
        removal = plan_slot_removal(project)
        assert first.id not in removal.buttons.get(project.menus[0].id, [])
