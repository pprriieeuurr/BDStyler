"""Playback of a disc in the simulation: menus, movies, chapters, ends, tracks, "Top Menu", pop-up
menus.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from bdstyler.bdmv.plan import PlanError, TitlePlan, compile_project
from bdstyler.core.playback import (
    Playback,
    Player,
    RemoteKey,
    Screen,
    chapter_spans,
    screen_lines,
    tracks_line,
)
from bdstyler.models import (
    Action,
    ActionKind,
    Button,
    Chapter,
    Menu,
    Navigation,
    Project,
    Rect,
    SubtitleTrack,
    Title,
    TrackSelection,
)

from .chapter_menus_support import film, narrow, pages_for, project_of, updated

SRT = "1\n00:00:01,000 --> 00:00:03,000\nBonjour\n"


def buttons(menu: Menu, *specs: tuple[str, str, list[Action]]) -> None:
    """Puts the buttons ``(id, label, actions)`` one under the other, linked up and down."""
    made = [
        Button(id=ident, label=label, rect=Rect(160, 120 + 110 * row, 600, 90), actions=actions)
        for row, (ident, label, actions) in enumerate(specs)
    ]
    for row, button in enumerate(made):
        button.navigation = Navigation(
            up=made[row - 1].id if row > 0 else None,
            down=made[row + 1].id if row + 1 < len(made) else None,
        )
    menu.elements.extend(made)
    menu.default_button_id = made[0].id


@pytest.fixture
def project(tmp_path: Path) -> Project:
    """A movie in French and English with two subtitle tracks (French at start), a bonus that
    stops at its end, a main menu and a bonus menu.
    """
    (tmp_path / "fra.srt").write_text(SRT, encoding="utf-8")
    (tmp_path / "eng.srt").write_text(SRT, encoding="utf-8")
    project = Project.new("Lecture")
    film = Title(
        name="Film",
        source_path=tmp_path / "film.mkv",
        chapters=[Chapter(time_ms=0), Chapter(time_ms=60_000), Chapter(time_ms=120_000)],
        audio_tracks=[
            TrackSelection(stream_index=1, language="fra"),
            TrackSelection(stream_index=2, language="eng"),
        ],
        subtitle_tracks=[
            SubtitleTrack(path=tmp_path / "fra.srt", language="fra", default=True),
            SubtitleTrack(path=tmp_path / "eng.srt", language="eng"),
        ],
    )
    bonus = Title(
        name="Bonus",
        source_path=tmp_path / "bonus.mkv",
        end_action=Action(kind=ActionKind.NONE),
    )
    project.add_title(film)
    project.add_title(bonus)
    main = project.menus[0]
    extras = Menu(name="Suppléments")
    project.add_menu(extras)
    buttons(
        main,
        ("film", "Film", [Action(kind=ActionKind.JUMP_TITLE, title_id=film.id)]),
        (
            "vo",
            "VO sous-titrée",
            [
                Action(kind=ActionKind.SET_AUDIO, stream_number=2),
                Action(kind=ActionKind.SET_SUBTITLE, stream_number=2),
                Action(kind=ActionKind.JUMP_TITLE, title_id=film.id),
            ],
        ),
        ("anglais", "Audio anglais", [Action(kind=ActionKind.SET_AUDIO, stream_number=2)]),
        ("sans", "Sans sous-titres", [Action(kind=ActionKind.SET_SUBTITLE, stream_number=None)]),
        (
            "milieu",
            "Milieu",
            [Action(kind=ActionKind.PLAY_CHAPTER, title_id=film.id, chapter_number=2)],
        ),
        ("bonus", "Suppléments", [Action(kind=ActionKind.JUMP_MENU, menu_id=extras.id)]),
    )
    buttons(
        extras,
        ("voir", "Voir le bonus", [Action(kind=ActionKind.JUMP_TITLE, title_id=bonus.id)]),
        ("retour", "Retour", [Action(kind=ActionKind.JUMP_MENU)]),
    )
    return project


def player_in(project: Project, menu: int = 0) -> Player:
    player = Player(compile_project(project))
    player.show_menu(project.menus[menu].id)
    return player


class TestMenus:
    def test_the_simulation_starts_in_a_menu_with_the_first_tracks(self, project: Project) -> None:
        state = player_in(project).state
        assert state.screen is Screen.MENU and state.menu is not None
        assert (state.menu.name, state.audio, state.subtitle) == ("Menu principal", 1, None)
        assert state.message == "Menu « Menu principal »" and screen_lines(state) == ()

    def test_a_button_opens_a_menu(self, project: Project) -> None:
        player = player_in(project)
        state = player.activate("bonus")
        assert state.screen is Screen.MENU and state.menu is not None
        assert state.menu.name == "Suppléments"
        assert state.message == "« Suppléments » → menu « Suppléments »"
        state = player.activate("retour")  # a menu jump without a menu: the main one
        assert state.menu is not None and state.menu.name == "Menu principal"

    def test_a_menu_out_of_the_plan_is_refused(self, project: Project) -> None:
        with pytest.raises(KeyError):
            Player(compile_project(project)).show_menu("ailleurs")

    def test_a_hidden_button_is_not_on_the_disc(self, project: Project) -> None:
        project.menus[0].get_button("sans").visible = False  # type: ignore[union-attr]
        player = player_in(project)
        state = player.activate("sans")
        assert state.screen is Screen.MENU and state.message == "Ce bouton n'est pas sur le disque."

    def test_what_enters_a_screen_and_what_does_not(self, project: Project) -> None:
        player = player_in(project)
        assert player.state.entered  # a menu shown starts from its default button
        assert not player.activate("anglais").entered  # the tracks only: the menu stays as it is
        assert not player.activate("ailleurs").entered  # no such button: nothing happens
        assert player.activate("bonus").entered
        assert player.activate("retour").entered
        assert player.activate("film").entered
        assert not player.next_chapter().entered
        assert not player.next_chapter().entered  # the last one already
        assert not player.previous_chapter().entered
        assert player.top_menu().entered
        player.activate("bonus")
        player.activate("voir")
        assert player.end_of_title().entered  # the stop

    def test_keys_of_a_movie_do_nothing_in_a_menu(self, project: Project) -> None:
        player = player_in(project)
        before = player.state
        for key in (RemoteKey.NEXT_CHAPTER, RemoteKey.PREVIOUS_CHAPTER, RemoteKey.END):
            assert player.press(key) is before


class TestMovies:
    def test_a_movie_starts_at_its_first_chapter_with_its_own_subtitles(
        self, project: Project
    ) -> None:
        state = player_in(project).activate("film")
        assert state.screen is Screen.MOVIE and state.title is not None
        assert (state.title.name, state.chapter, state.subtitle) == ("Film", 1, 1)
        assert state.message == "« Film » → « Film », chapitre 1" and state.notes == ()
        assert screen_lines(state) == (
            "Film",
            "Chapitre 1 sur 3 · 0:00",
            "Audio : piste 1 (fra) · Sous-titres : piste 1 (fra)",
        )

    def test_the_chapters_one_after_the_other(self, project: Project) -> None:
        player = player_in(project)
        state = player.activate("milieu")
        assert (state.chapter, screen_lines(state)[1]) == (2, "Chapitre 2 sur 3 · 1:00")
        state = player.press(RemoteKey.NEXT_CHAPTER)
        assert (state.chapter, state.message) == (3, "« Film », chapitre 3")
        state = player.next_chapter()
        assert state.chapter == 3
        assert state.message == "« Film » n'a pas d'autre chapitre après celui-ci."
        assert [player.press(RemoteKey.PREVIOUS_CHAPTER).chapter for _ in range(3)] == [2, 1, 1]

    def test_the_end_of_a_movie_follows_its_end_action(self, project: Project) -> None:
        player = player_in(project)
        player.activate("film")
        state = player.press(RemoteKey.END)  # back to the main menu, the default end
        assert state.screen is Screen.MENU and state.menu is not None
        assert state.message == "Fin de « Film » → menu « Menu principal »"
        player.activate("bonus")
        player.activate("voir")
        state = player.end_of_title()  # the bonus asks for nothing after it
        assert state.screen is Screen.STOPPED and state.title is None
        assert state.message == "Fin de « Bonus » → arrêt de la lecture"
        assert screen_lines(state) == ("Lecture arrêtée",)
        assert player.activate("film") is state  # no menu: no button

    def test_a_movie_can_lead_to_the_next_one(self, project: Project) -> None:
        film, bonus = project.titles
        film.end_action = Action(kind=ActionKind.JUMP_TITLE, title_id=bonus.id)
        player = player_in(project)
        player.activate("film")
        state = player.end_of_title()
        assert state.screen is Screen.MOVIE and state.title is not None
        assert state.message == "Fin de « Film » → « Bonus », chapitre 1"
        assert state.subtitle is None  # the bonus's own subtitles: none

    def test_top_menu_from_anywhere(self, project: Project) -> None:
        player = player_in(project, menu=1)
        state = player.press(RemoteKey.TOP_MENU)
        assert state.menu is not None and state.menu.name == "Menu principal"
        assert state.message == "Top Menu → menu « Menu principal »"
        player.activate("film")
        player.next_chapter()
        state = player.top_menu()
        assert state.screen is Screen.MENU and state.title is None
        player.activate("bonus")
        player.activate("voir")
        player.end_of_title()
        assert player.top_menu().screen is Screen.MENU  # after the stop too

    def test_without_a_menu_top_menu_plays_the_first_movie(self, project: Project) -> None:
        film, bonus = project.titles
        project.menus.clear()
        project.top_menu_id = None
        project.first_play = Action(kind=ActionKind.JUMP_TITLE, title_id=bonus.id)
        film.end_action = Action(kind=ActionKind.NONE)
        plan = compile_project(project)
        assert plan.top_menu is None
        state = Player(plan).top_menu()  # as bdmvkit writes it: the first movie, not the bonus
        assert state.screen is Screen.MOVIE and state.title is not None
        assert state.message == "Top Menu → « Film », chapitre 1"


class TestTracks:
    def test_a_button_that_chooses_the_tracks_then_plays_keeps_them(self, project: Project) -> None:
        state = player_in(project).activate("vo")  # the case of D1 (QUALIFICATION)
        assert (state.audio, state.subtitle) == (2, 2)
        assert tracks_line(state) == "Audio : piste 2 (eng) · Sous-titres : piste 2 (eng)"
        assert state.notes == ()

    def test_a_choice_made_in_a_menu_holds_once_a_movie_starts(self, project: Project) -> None:
        player = player_in(project)
        state = player.activate("sans")
        assert state.screen is Screen.MENU and state.subtitle is None
        assert state.message == "« Sans sous-titres » : Audio : piste 1 · Sous-titres : aucun"
        assert state.notes == ()
        assert player.activate("film").subtitle is None  # not the movie's own track at start
        player.top_menu()
        assert player.activate("milieu").subtitle is None  # from a chapter too

    def test_the_choice_follows_from_one_movie_to_the_next(
        self, project: Project, tmp_path: Path
    ) -> None:
        film, bonus = project.titles
        bonus.subtitle_tracks = [
            SubtitleTrack(path=tmp_path / "fra.srt", language="fra", default=True),
            SubtitleTrack(path=tmp_path / "eng.srt", language="eng"),
        ]
        film.end_action = Action(kind=ActionKind.JUMP_TITLE, title_id=bonus.id)
        player = player_in(project)
        assert player.activate("vo").subtitle == 2  # chooses the tracks and plays
        assert player.end_of_title().subtitle == 2  # the bonus, not its own track at start
        player.top_menu()
        assert player.activate("film").subtitle == 2  # kept for another button

    def test_a_movie_without_the_track_chosen_keeps_its_own(
        self, project: Project, tmp_path: Path
    ) -> None:
        film, bonus = project.titles
        bonus.subtitle_tracks = [SubtitleTrack(path=tmp_path / "fra.srt", default=True)]
        film.end_action = Action(kind=ActionKind.JUMP_TITLE, title_id=bonus.id)
        player = player_in(project)
        player.activate("vo")  # track 2, which the bonus does not have
        assert player.end_of_title().subtitle == 1
        player.top_menu()
        assert player.activate("film").subtitle == 2  # the choice is still there

    def test_without_a_choice_a_movie_keeps_its_own(self, project: Project) -> None:
        player = player_in(project)
        player.activate("anglais")  # the audio alone chooses no subtitle
        assert player.state.choice is None
        assert player.activate("film").subtitle == 1

    def test_the_audio_track_stays_from_one_movie_to_the_next(self, project: Project) -> None:
        player = player_in(project)
        state = player.activate("anglais")
        assert state.audio == 2 and state.message.endswith("Audio : piste 2 · Sous-titres : aucun")
        assert any("les coupe sur certains lecteurs" in note for note in state.notes)
        assert player.activate("film").audio == 2
        player.top_menu()
        player.activate("bonus")
        state = player.activate("voir")  # the bonus has one audio track only
        assert tracks_line(state) == "Audio : piste 2, absente de ce titre · Sous-titres : aucun"

    def test_a_subtitle_track_the_movie_lacks(self, project: Project) -> None:
        film, bonus = project.titles
        film.end_action = Action(kind=ActionKind.JUMP_TITLE, title_id=bonus.id)
        player = player_in(project)
        player.activate("vo")
        state = player.end_of_title()  # the bonus starts with its own subtitles: none
        assert state.subtitle is None
        player.top_menu()
        lacking = Playback(Screen.MOVIE, title=player.plan.titles[1], subtitle=2)
        assert tracks_line(lacking).endswith("Sous-titres : piste 2, absente de ce titre")


class TestSlots:
    """A title of a template still without its video: the disc cannot be made, but it can be
    simulated (``compile_project(..., slots=True)``).
    """

    def test_a_title_without_its_video_plays_all_the_same(self, project: Project) -> None:
        film = project.titles[0]
        film.source_path = None
        with pytest.raises(PlanError):
            compile_project(project)
        player = Player(compile_project(project, slots=True))
        player.show_menu(project.menus[0].id)
        state = player.activate("film")
        assert state.screen is Screen.MOVIE and state.title is not None
        assert state.title.name == "Film" and film.source_path is None

    @pytest.mark.parametrize(
        ("chapters", "note"),
        [
            ([], "« Film » n'a qu'un chapitre : la lecture part de celui-ci."),
            ([0, 60_000], "« Film » n'a que 2 chapitres : la lecture part du dernier."),
        ],
    )
    def test_its_chapters_come_with_its_video(
        self, project: Project, chapters: list[int], note: str
    ) -> None:
        film = project.titles[0]
        film.source_path, film.chapters = None, [Chapter(time_ms=time) for time in chapters]
        button = project.menus[0].get_button("milieu")
        assert button is not None
        button.actions = [Action(kind=ActionKind.PLAY_CHAPTER, title_id=film.id, chapter_number=3)]
        player = Player(compile_project(project, slots=True))
        player.show_menu(project.menus[0].id)
        state = player.activate("milieu")
        assert (state.chapter, state.notes[-1]) == (max(1, len(chapters)), note)

    def test_anything_else_still_prevents_the_plan(self, project: Project) -> None:
        project.titles[0].source_path = None
        project.menus[1].elements.clear()  # a menu without a button cannot be burned
        with pytest.raises(PlanError) as caught:
            compile_project(project, slots=True)
        codes = {issue.code for issue in caught.value.issues}
        assert "menu.no_buttons" in codes and "title.no_source" not in codes


class TestPopup:
    """The pop-up menu of a movie: over the picture, the movie going on. Every button closes it."""

    @pytest.fixture
    def film(self, project: Project) -> Title:
        """The movie of the project, with a pop-up menu that has a button of each kind."""
        film, bonus = project.titles
        specs: tuple[tuple[str, str, list[Action]], ...] = (
            ("p-eng", "English", [Action(kind=ActionKind.SET_AUDIO, stream_number=2)]),
            ("p-st2", "English ST", [Action(kind=ActionKind.SET_SUBTITLE, stream_number=2)]),
            ("p-off", "Aucun", [Action(kind=ActionKind.SET_SUBTITLE)]),
            (
                "p-both",
                "VO sous-titrée",
                [
                    Action(kind=ActionKind.SET_AUDIO, stream_number=2),
                    Action(kind=ActionKind.SET_SUBTITLE, stream_number=2),
                ],
            ),
            (
                "p-ch3",
                "3",
                [Action(kind=ActionKind.PLAY_CHAPTER, title_id=film.id, chapter_number=3)],
            ),
            ("p-start", "Début", [Action(kind=ActionKind.JUMP_TITLE, title_id=film.id)]),
            ("p-bonus", "Voir le bonus", [Action(kind=ActionKind.JUMP_TITLE, title_id=bonus.id)]),
            ("p-menu", "Menu principal", [Action(kind=ActionKind.JUMP_MENU)]),
            ("p-close", "Fermer", []),
        )
        film.popup = Menu(
            name="Peu importe",
            elements=[
                Button(id=ident, label=label, rect=Rect(100, 20 + 100 * row, 600, 90), actions=acts)
                for row, (ident, label, acts) in enumerate(specs)
            ],
        )
        return film

    def during(self, project: Project, film: Title) -> Player:
        """The movie plays, at its second chapter, its French subtitles shown, its menu open."""
        assert film.popup is not None
        player = player_in(project)
        player.activate("milieu")
        state = player.press(RemoteKey.POPUP)
        assert state.popup is not None and state.popup.source_id == film.popup.id
        assert (state.chapter, state.audio, state.subtitle) == (2, 1, 1)
        return player

    def test_the_key_opens_it_over_the_movie_then_closes_it(
        self, project: Project, film: Title
    ) -> None:
        player = player_in(project)
        before = player.activate("film")
        assert before.popup is None  # it never opens by itself
        opened = player.press(RemoteKey.POPUP)
        assert opened.popup is not None and opened.entered
        assert opened.message == opened.popup.name == "Menu pop-up de « Film »"
        closed = player.press(RemoteKey.POPUP)
        assert closed.popup is None and not closed.entered
        assert closed.message == "Menu pop-up fermé"
        for state in (opened, closed):  # the movie is where it was, as it was
            assert state.screen is Screen.MOVIE and state.title is before.title
            assert (state.chapter, state.audio, state.subtitle, state.choice) == (1, 1, 1, None)
            assert screen_lines(state) == screen_lines(before)

    def test_the_key_does_nothing_in_a_menu_nor_after_the_end(
        self, project: Project, film: Title
    ) -> None:
        player = player_in(project)
        before = player.state
        assert player.press(RemoteKey.POPUP) is before
        player.activate("bonus")
        player.activate("voir")
        stopped = player.press(RemoteKey.END)
        assert stopped.screen is Screen.STOPPED
        assert player.press(RemoteKey.POPUP) is stopped
        assert Player(player.plan).press(RemoteKey.POPUP).screen is Screen.STOPPED  # nothing yet

    def test_a_movie_without_one_says_so(self, project: Project, film: Title) -> None:
        player = player_in(project, menu=1)
        before = player.activate("voir")
        state = player.press(RemoteKey.POPUP)
        assert state.message == "« Bonus » n'a pas de menu pop-up."
        assert state.popup is None and not state.entered
        assert (state.screen, state.title, state.chapter) == (before.screen, before.title, 1)

    def test_one_without_a_button_that_shows_is_not_on_the_disc(
        self, project: Project, film: Title
    ) -> None:
        assert film.popup is not None
        for button in film.popup.buttons():
            button.visible = False
        player = player_in(project)
        player.activate("film")
        assert player.popup_key().message == "« Film » n'a pas de menu pop-up."

    @pytest.mark.parametrize(
        ("button", "chapter", "audio", "subtitle", "choice", "message"),
        [
            ("p-eng", 2, 2, 1, None, "Audio : piste 2 (eng) · Sous-titres : piste 1 (fra)"),
            ("p-st2", 2, 1, 2, 2, "Audio : piste 1 (fra) · Sous-titres : piste 2 (eng)"),
            ("p-off", 2, 1, None, 0, "Audio : piste 1 (fra) · Sous-titres : aucun"),
            ("p-both", 2, 2, 2, 2, "Audio : piste 2 (eng) · Sous-titres : piste 2 (eng)"),
            ("p-ch3", 3, 1, 1, None, "« 3 » → « Film », chapitre 3"),
            ("p-start", 1, 1, 1, None, "« Début » → « Film », chapitre 1"),
            ("p-close", 2, 1, 1, None, "« Fermer » : menu pop-up fermé"),
        ],
    )
    def test_a_button_acts_at_once_and_the_movie_goes_on(
        self,
        project: Project,
        film: Title,
        button: str,
        chapter: int,
        audio: int,
        subtitle: int | None,
        choice: int | None,
        message: str,
    ) -> None:
        player = self.during(project, film)
        state = player.activate(button)
        assert state.screen is Screen.MOVIE and state.title is not None
        assert state.title.name == "Film" and state.popup is None
        assert not state.entered  # the movie is not entered again: it never stopped
        assert (state.chapter, state.audio, state.subtitle) == (chapter, audio, subtitle)
        assert (state.choice, state.message.endswith(message)) == (choice, True)

    def test_a_chapter_keeps_the_tracks_that_are_playing(
        self, project: Project, film: Title
    ) -> None:
        """The movie is not started again, so that its own subtitles do not come back: those that a
        menu turned off for this movie alone stay off.
        """
        button = project.menus[0].get_button("vo")
        assert button is not None
        button.actions = [
            Action(kind=ActionKind.SET_AUDIO, stream_number=2),
            Action(kind=ActionKind.JUMP_TITLE, title_id=film.id),
        ]
        player = player_in(project)
        player.activate("sans")
        before = player.activate("vo")
        assert (before.audio, before.subtitle) == (2, None)
        player.press(RemoteKey.POPUP)
        state = player.activate("p-ch3")
        assert (state.chapter, state.audio, state.subtitle) == (3, 2, None)
        player.press(RemoteKey.POPUP)
        state = player.activate("p-start")
        assert (state.chapter, state.audio, state.subtitle) == (1, 2, None)

    def test_the_main_menu_is_not_taken_for_the_movie_of_its_number(
        self, project: Project, film: Title
    ) -> None:
        """Both are number 1, each among its own."""
        state = self.during(project, film).activate("p-menu")
        assert state.screen is Screen.MENU and state.menu is not None and state.title is None
        assert state.menu.name == "Menu principal" and state.popup is None and state.entered
        assert state.message == "« Menu principal » → menu « Menu principal »"

    def test_a_button_can_leave_for_another_movie(self, project: Project, film: Title) -> None:
        player = self.during(project, film)
        state = player.activate("p-bonus")
        assert state.title is not None and state.title.name == "Bonus"
        assert state.popup is None and state.entered and state.chapter == 1
        assert state.subtitle is None  # it starts with its own: none
        assert state.message == "« Voir le bonus » → « Bonus », chapitre 1"

    @pytest.mark.parametrize("own", [None, 1, 2])
    def test_a_sound_and_another_movie_which_shows_its_own_subtitles(
        self, project: Project, film: Title, tmp_path: Path, own: int | None
    ) -> None:
        """Those of the movie that was playing are not kept: the disc keeps what a button chose, and
        this one chose no subtitles. A button of a menu leaves them to the player."""
        bonus = project.titles[1]
        bonus.audio_tracks = [TrackSelection(stream_index=k, language="und") for k in (1, 2)]
        bonus.subtitle_tracks = [
            SubtitleTrack(path=tmp_path / f"{language}.srt", language=language, default=k == own)
            for k, language in enumerate(("fra", "eng"), 1)
        ]
        assert film.popup is not None
        button = film.popup.get_button("p-bonus")
        assert button is not None
        button.actions.insert(0, Action(kind=ActionKind.SET_AUDIO, stream_number=2))
        player = self.during(project, film)
        assert player.state.subtitle == 1
        state = player.activate("p-bonus")
        assert state.title is not None and state.title.name == "Bonus"
        assert (state.audio, state.subtitle) == (2, own)

    def test_the_tracks_chosen_are_kept_like_those_of_a_menu(
        self, project: Project, film: Title, tmp_path: Path
    ) -> None:
        bonus = project.titles[1]
        bonus.audio_tracks = [TrackSelection(stream_index=k, language="und") for k in (1, 2)]
        bonus.subtitle_tracks = [
            SubtitleTrack(path=tmp_path / "fra.srt", language="fra", default=True),
            SubtitleTrack(path=tmp_path / "eng.srt", language="eng"),
        ]
        player = self.during(project, film)
        player.activate("p-both")
        player.press(RemoteKey.POPUP)
        state = player.activate("p-bonus")
        assert (state.audio, state.subtitle) == (2, 2)  # not its own track at start
        player.top_menu()
        assert player.activate("film").subtitle == 2  # and the movie itself, started again
        player.press(RemoteKey.POPUP)
        assert player.activate("p-off").subtitle is None
        assert player.end_of_title().screen is Screen.MENU
        assert player.activate("film").subtitle is None  # « none » is kept too

    def test_a_button_that_is_hidden_does_nothing_and_leaves_it_open(
        self, project: Project, film: Title
    ) -> None:
        assert film.popup is not None
        film.popup.get_button("p-eng").visible = False  # type: ignore[union-attr]
        player = self.during(project, film)
        opened = player.state.popup
        state = player.activate("p-eng")
        assert state.message == "Ce bouton n'est pas sur le disque."
        assert state.popup is opened and state.audio == 1 and not state.entered
        # a button of the menu of the disc is not on the screen either
        assert player.activate("film").message == "Ce bouton n'est pas sur le disque."
        assert player.state.popup is opened

    def test_once_closed_its_buttons_are_out_of_reach(self, project: Project, film: Title) -> None:
        player = self.during(project, film)
        closed = player.press(RemoteKey.POPUP)
        assert player.activate("p-eng") is closed
        assert player.activate("film") is closed  # nor those of the menu left behind

    def test_a_track_that_the_movie_does_not_have_changes_nothing_and_is_said(
        self, project: Project, film: Title
    ) -> None:
        assert film.popup is not None
        button = film.popup.get_button("p-eng")
        assert button is not None
        button.actions = [Action(kind=ActionKind.SET_AUDIO, stream_number=3)]
        state = self.during(project, film).activate("p-eng")
        assert (state.audio, state.popup) == (1, None)
        (note,) = state.notes
        assert "piste audio n° 3 demandée, mais ce titre n'en a que 2" in note

    def test_its_warnings_are_not_those_of_a_menu_of_the_disc(
        self, project: Project, film: Title
    ) -> None:
        """A sound chosen in a menu says that it may hide the subtitles: not in a pop-up menu, whose
        buttons ask for what the player shows.
        """
        assert player_in(project).activate("anglais").notes
        assert self.during(project, film).activate("p-eng").notes == ()

    def test_leaving_the_movie_closes_it(self, project: Project, film: Title) -> None:
        bonus = project.titles[1]
        film.end_action = Action(kind=ActionKind.JUMP_TITLE, title_id=bonus.id)
        bonus.popup = Menu(elements=[Button(id="b-close", label="Fermer")])
        bonus.end_action = Action(kind=ActionKind.JUMP_TITLE, title_id=film.id)
        player = self.during(project, film)
        state = player.press(RemoteKey.END)
        assert state.title is not None and state.title.name == "Bonus"
        assert state.popup is None  # it has one of its own, which waits for the key
        opened = player.press(RemoteKey.POPUP)
        assert opened.popup is not None and opened.popup.name == "Menu pop-up de « Bonus »"
        assert player.press(RemoteKey.END).popup is None
        player.press(RemoteKey.POPUP)
        state = player.press(RemoteKey.TOP_MENU)
        assert (state.screen, state.popup) == (Screen.MENU, None)
        assert player.activate("film").popup is None

    def test_the_chapter_keys_go_through_the_movie_under_it(
        self, project: Project, film: Title
    ) -> None:
        """They are not keys of the menu: it stays open until its own key, or one of its buttons."""
        player = self.during(project, film)
        opened = player.state.popup
        assert player.press(RemoteKey.NEXT_CHAPTER).chapter == 3
        state = player.press(RemoteKey.NEXT_CHAPTER)
        assert state.message == "« Film » n'a pas d'autre chapitre après celui-ci."
        assert (state.chapter, state.popup) == (3, opened)
        state = player.press(RemoteKey.PREVIOUS_CHAPTER)
        assert (state.chapter, state.popup) == (2, opened)
        assert player.activate("p-close").chapter == 2

    def test_a_menu_shown_by_the_editor_closes_it(self, project: Project, film: Title) -> None:
        assert film.popup is not None
        player = self.during(project, film)
        with pytest.raises(KeyError):  # it is no menu of the disc
            player.show_menu(film.popup.id)
        assert player.state.popup is not None  # what was refused changed nothing
        state = player.show_menu(project.menus[1].id)
        assert (state.screen, state.popup, state.title) == (Screen.MENU, None, None)


class TestShowPopup:
    """What the editor asks for: the movie with its menu open, from wherever the simulation is."""

    @pytest.fixture
    def film(self, project: Project) -> Title:
        film = project.titles[0]
        film.popup = Menu(elements=[Button(id="p-close", label="Fermer")])
        return film

    def test_the_movie_starts_with_its_menu_open(self, project: Project, film: Title) -> None:
        player = Player(compile_project(project))  # before anything was shown
        state = player.show_popup(film.id)
        assert state.screen is Screen.MOVIE and state.title is not None
        assert (state.title.name, state.chapter, state.subtitle) == ("Film", 1, 1)
        assert state.popup is not None and state.entered
        assert state.message == "Menu pop-up de « Film »"

    def test_the_movie_that_plays_is_not_started_again(self, project: Project, film: Title) -> None:
        player = player_in(project)
        player.activate("milieu")
        state = player.show_popup(film.id)
        assert (state.chapter, state.popup is not None) == (2, True)
        assert player.show_popup(film.id).popup is state.popup  # open already: it stays so
        assert player.state.chapter == 2 and player.state.entered

    def test_another_movie_is_left(self, project: Project, film: Title) -> None:
        player = player_in(project, menu=1)
        player.activate("voir")
        state = player.show_popup(film.id)
        assert state.title is not None and state.title.name == "Film"
        assert state.popup is not None

    def test_a_movie_without_one_plays_all_the_same(self, project: Project, film: Title) -> None:
        state = player_in(project).show_popup(project.titles[1].id)
        assert state.screen is Screen.MOVIE and state.title is not None
        assert (state.title.name, state.popup) == ("Bonus", None)
        assert state.message == "« Bonus » n'a pas de menu pop-up."

    def test_a_title_out_of_the_plan_is_refused(self, project: Project, film: Title) -> None:
        player = player_in(project)
        before = player.state
        with pytest.raises(KeyError):
            player.show_popup("ailleurs")
        assert player.state is before

    def test_a_title_still_without_its_video(self, project: Project, film: Title) -> None:
        film.source_path, film.chapters = None, []
        film.popup = Menu(
            elements=[
                Button(
                    id="p-ch2",
                    label="2",
                    actions=[
                        Action(kind=ActionKind.PLAY_CHAPTER, title_id=film.id, chapter_number=2)
                    ],
                )
            ]
        )
        player = Player(compile_project(project, slots=True))
        assert player.show_popup(film.id).popup is not None
        state = player.activate("p-ch2")
        assert (state.chapter, state.popup) == (1, None)
        assert state.notes == ("« Film » n'a qu'un chapitre : la lecture part de celui-ci.",)


class TestTimeline:
    def plan(self, chapters: tuple[float, ...], duration: float | None) -> TitlePlan:
        return TitlePlan(
            number=1,
            source_id="t",
            name="Film",
            source=Path("film.mkv"),
            chapters=chapters,
            audio=(),
            duration_s=duration,
        )

    def test_in_proportion_to_the_length_of_each_chapter(self) -> None:
        spans = chapter_spans(self.plan((0.0, 60.0, 120.0), 240.0))
        assert spans == ((0.0, 0.25), (0.25, 0.5), (0.5, 1.0))

    @pytest.mark.parametrize("duration", [None, 100.0])
    def test_all_alike_when_the_length_is_unknown_or_wrong(self, duration: float | None) -> None:
        spans = chapter_spans(self.plan((0.0, 60.0, 120.0), duration))
        edges = [edge for span in spans for edge in span]
        assert edges == pytest.approx([0.0, 1 / 3, 1 / 3, 2 / 3, 2 / 3, 1.0])


class TestChapterPages:
    """The pages of a generated chapter menu (#16), walked with the remote: "Suivant" and
    "Précédent" go from page to page, a chapter starts where the title says, "Retour" and the Top
    Menu key lead to the main menu, and "Depuis le début" plays the whole title.
    """

    @pytest.fixture(params=[10_000, 0], ids=["first chapter at 10 s", "first chapter at 0 s"])
    def start(self, request: pytest.FixtureRequest) -> int:
        return int(request.param)

    @pytest.fixture
    def player(self, start: int, tmp_path: Path) -> Player:
        """A title of 7 chapters, one every minute, and its two pages after the main menu."""
        (tmp_path / "music.ac3").write_bytes(b"x")
        title = film(7, first_ms=start, step_ms=60_000)
        project = project_of(title, music=tmp_path / "music.ac3")
        pages_for(project, title)
        return player_in(project)

    @staticmethod
    def press(player: Player, label: str) -> Playback:
        """Activates the button of the menu shown that has this label."""
        assert player.state.menu is not None
        found = [button.id for button in player.state.menu.buttons if button.label == label]
        assert len(found) == 1, (label, [b.label for b in player.state.menu.buttons])
        return player.activate(found[0])

    @staticmethod
    def labels(state: Playback) -> list[str]:
        assert state.menu is not None
        return [button.label for button in state.menu.buttons]

    @staticmethod
    def seconds(state: Playback) -> float:
        """Where the chapter that plays starts in the title, in seconds."""
        assert state.title is not None
        return state.title.chapters[state.chapter - 1]

    def test_the_main_menu_is_where_the_player_starts_and_the_pages_follow(
        self, player: Player
    ) -> None:
        assert player.state.menu is not None and player.state.menu.name == "Menu principal"
        assert [menu.name for menu in player.plan.menus] == [
            "Menu principal",
            "Page 1 — Film",
            "Page 2 — Film",
        ]

    def test_next_leads_to_the_second_page_and_previous_back_to_the_first(
        self, player: Player
    ) -> None:
        player.show_menu(player.plan.menus[1].source_id)
        state = self.press(player, "Suivant")
        assert state.screen is Screen.MENU and state.menu is not None
        assert state.menu.name == "Page 2 — Film" and state.entered
        assert "Suivant" not in self.labels(state) and "Précédent" in self.labels(state)
        state = self.press(player, "Précédent")
        assert state.menu is not None and state.menu.name == "Page 1 — Film"
        assert "Précédent" not in self.labels(state)

    def test_a_chapter_of_the_first_page_starts_where_it_says(
        self, player: Player, start: int
    ) -> None:
        player.show_menu(player.plan.menus[1].source_id)
        state = self.press(player, "Chapitre 1")
        assert state.screen is Screen.MOVIE
        assert self.seconds(state) == start / 1000
        assert state.message.endswith(f"chapitre {state.chapter}")
        player.show_menu(player.plan.menus[1].source_id)
        assert self.seconds(self.press(player, "Chapitre 3")) == (start + 2 * 60_000) / 1000

    def test_the_first_chapter_of_the_second_page_is_the_sixth_of_the_title(
        self, player: Player, start: int
    ) -> None:
        player.show_menu(player.plan.menus[1].source_id)
        self.press(player, "Suivant")
        # the first page holds the start of the title (if it needs one) and five chapters, or six
        user_chapter = 6 if start else 7
        state = self.press(player, f"Chapitre {user_chapter}")
        assert state.screen is Screen.MOVIE and state.title is not None
        assert self.seconds(state) == (start + (user_chapter - 1) * 60_000) / 1000
        # the plan numbers the chapter that it adds at 0 s: the user's chapter 6 is its chapter 7
        assert state.chapter == user_chapter + (1 if start else 0)
        # the duration of the file is unknown here: the chapters share the bar equally
        count = len(state.title.chapters)
        assert chapter_spans(state.title)[state.chapter - 1] == (
            (state.chapter - 1) / count,
            state.chapter / count,
        )

    def test_the_last_chapter_is_the_last_one_of_the_disc(self, player: Player) -> None:
        player.show_menu(player.plan.menus[2].source_id)
        state = self.press(player, "Chapitre 7")
        assert state.title is not None and state.chapter == len(state.title.chapters)

    def test_every_chapter_button_plays_its_own_chapter(self, player: Player, start: int) -> None:
        times = []
        for index in (1, 2):
            for number in range(1, 8):
                player.show_menu(player.plan.menus[index].source_id)
                if f"Chapitre {number}" in self.labels(player.state):
                    times.append(self.seconds(self.press(player, f"Chapitre {number}")))
        assert times == [(start + 60_000 * n) / 1000 for n in range(7)]

    def test_back_leads_to_the_main_menu_from_both_pages(self, player: Player) -> None:
        for index in (1, 2):
            player.show_menu(player.plan.menus[index].source_id)
            state = self.press(player, "Retour")
            assert state.screen is Screen.MENU and state.menu is not None
            assert state.menu.name == "Menu principal"

    def test_the_top_menu_key_in_a_chapter_leads_to_the_main_menu(self, player: Player) -> None:
        player.show_menu(player.plan.menus[2].source_id)
        self.press(player, "Chapitre 7")
        state = player.top_menu()
        assert state.screen is Screen.MENU and state.menu is not None
        assert state.menu.name == "Menu principal"

    def test_from_the_start_plays_the_title_from_its_beginning(
        self, player: Player, start: int
    ) -> None:
        player.show_menu(player.plan.menus[1].source_id)
        if not start:
            assert "Depuis le début" not in self.labels(player.state)
            return
        state = self.press(player, "Depuis le début")
        assert state.screen is Screen.MOVIE and state.chapter == 1
        assert self.seconds(state) == 0.0

    def test_the_previous_chapter_key_goes_back_across_the_pages(
        self, player: Player, start: int
    ) -> None:
        """Chapters are those of the title, whatever the page they were chosen from."""
        player.show_menu(player.plan.menus[2].source_id)
        first = self.seconds(self.press(player, "Chapitre 6" if start else "Chapitre 7"))
        assert first - self.seconds(player.previous_chapter()) == 60.0


class TestChapterPagesAfterAnUpdate:
    """The pages that an update added or took away (#16) are walked like pages that were made so:
    the page that comes is reached with "Suivant" from the one before, and "Précédent" returns.
    """

    @pytest.fixture
    def project(self, tmp_path: Path) -> Project:
        """Twelve chapters on two pages, then three more: a third page is added."""
        (tmp_path / "music.ac3").write_bytes(b"x")
        title = film(12, step_ms=60_000)
        project = project_of(title, music=tmp_path / "music.ac3")
        pages_for(project, title, measure=narrow)
        last = max(chapter.time_ms for chapter in title.chapters)
        title.chapters += [Chapter(time_ms=last + 60_000 * n) for n in (1, 2, 3)]
        updated(project, title)
        return project

    @staticmethod
    def press(player: Player, label: str) -> Playback:
        assert player.state.menu is not None
        found = [b.id for b in player.state.menu.buttons if b.label == label]
        assert len(found) == 1, (label, [b.label for b in player.state.menu.buttons])
        return player.activate(found[0])

    def test_the_menu_has_three_pages_after_the_main_one(self, project: Project) -> None:
        player = player_in(project)
        assert [menu.name for menu in player.plan.menus] == [
            "Menu principal",
            "Page 1 — Film",
            "Page 2 — Film",
            "Page 3 — Film",
        ]

    def test_the_player_walks_from_the_second_page_to_the_new_third_one_and_back(
        self, project: Project
    ) -> None:
        player = player_in(project, menu=2)
        assert player.state.menu is not None and player.state.menu.name == "Page 2 — Film"
        state = self.press(player, "Suivant")
        assert state.menu is not None and state.menu.name == "Page 3 — Film"
        assert [b.label for b in state.menu.buttons] == [
            "Chapitre 13",
            "Chapitre 14",
            "Chapitre 15",
            "Précédent",
            "Retour",
        ]
        state = self.press(player, "Précédent")
        assert state.menu is not None and state.menu.name == "Page 2 — Film"
        assert "Suivant" in [b.label for b in state.menu.buttons]

    def test_a_chapter_of_the_new_page_plays_where_it_says(self, project: Project) -> None:
        player = player_in(project, menu=3)
        state = self.press(player, "Chapitre 14")
        assert state.screen is Screen.MOVIE and state.title is not None
        assert state.chapter == 14
        assert state.title.chapters[13] == 13 * 60.0

    def test_back_from_the_new_page_leads_to_the_main_menu(self, project: Project) -> None:
        player = player_in(project, menu=3)
        state = self.press(player, "Retour")
        assert state.menu is not None and state.menu.name == "Menu principal"

    def test_the_second_page_no_longer_ends_the_set(self, project: Project) -> None:
        player = player_in(project, menu=2)
        menu = player.state.menu
        assert menu is not None
        arrows = [b.label for b in menu.buttons if b.label in ("Suivant", "Précédent")]
        assert arrows == ["Précédent", "Suivant"]
