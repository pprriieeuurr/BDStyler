"""The sound and subtitles chosen by their language in the simulation of the disc."""

from __future__ import annotations

from pathlib import Path

import pytest

from bdstyler.bdmv.plan import compile_project
from bdstyler.core.playback import Playback, Player, RemoteKey, Screen, tracks_line
from bdstyler.models import (
    Action,
    ActionKind,
    Menu,
    Project,
    SubtitleTrack,
    Title,
    TrackSelection,
)

from .test_playback import SRT, buttons


def title_of(
    root: Path, name: str, sounds: list[str], texts: list[str], *, shown: int = 0
) -> Title:
    for language in texts:
        (root / f"{language}.srt").write_text(SRT, encoding="utf-8")
    return Title(
        name=name,
        source_path=root / f"{name}.mkv",
        audio_tracks=[
            TrackSelection(stream_index=place, language=language)
            for place, language in enumerate(sounds, 1)
        ],
        subtitle_tracks=[
            SubtitleTrack(path=root / f"{language}.srt", language=language, default=place == shown)
            for place, language in enumerate(texts, 1)
        ],
    )


def sound_of(language: str) -> Action:
    return Action(kind=ActionKind.SET_AUDIO, language=language)


def text_of(language: str) -> Action:
    return Action(kind=ActionKind.SET_SUBTITLE, language=language)


@pytest.fixture
def project(tmp_path: Path) -> Project:
    """A film in French and English, a bonus the other way round, another movie in English only
    that shows its English subtitles at start; buttons that choose languages in the main menu and
    in the pop-up menu of the film.
    """
    made = Project.new("Langues")
    film = title_of(tmp_path, "Film", ["fra", "eng"], ["fra", "eng"])
    bonus = title_of(tmp_path, "Bonus", ["eng", "fra"], ["eng", "fra"])
    other = title_of(tmp_path, "Autre", ["eng"], ["eng"], shown=1)
    for title in (film, bonus, other):
        made.add_title(title)

    def jump(title: Title) -> Action:
        return Action(kind=ActionKind.JUMP_TITLE, title_id=title.id)

    buttons(
        made.menus[0],
        ("vf", "Français", [sound_of("fre")]),
        ("st", "Sous-titres français", [text_of("fre")]),
        ("vost", "VOST", [sound_of("eng"), text_of("fre"), jump(film)]),
        ("piste", "Piste 2", [Action(kind=ActionKind.SET_AUDIO, stream_number=2)]),
        ("sans", "Sans", [Action(kind=ActionKind.SET_SUBTITLE)]),
        ("film", "Film", [jump(film)]),
        ("bonus", "Bonus", [jump(bonus)]),
        ("autre", "Autre", [jump(other)]),
    )
    film.popup = Menu()
    buttons(
        film.popup,
        ("p-eng", "English", [sound_of("eng")]),
        ("p-st", "Français", [text_of("fre")]),
        ("p-autre", "Autre", [text_of("fre"), jump(other)]),
    )
    return made


def player_of(project: Project) -> Player:
    player = Player(compile_project(project))
    player.show_menu(project.menus[0].id)
    return player


def playing(player: Player, button: str) -> Playback:
    player.top_menu()
    return player.activate(button)


class TestByLanguage:
    def test_the_menu_says_the_language_chosen(self, project: Project) -> None:
        player = player_of(project)
        state = player.activate("vf")
        assert state.screen is Screen.MENU and state.audio_language == "fre"
        assert state.message == "« Français » : Audio : Français · Sous-titres : aucun"
        state = player.activate("st")
        assert tracks_line(state) == "Audio : Français · Sous-titres : Français"

    def test_every_movie_plays_the_language_whatever_the_order(self, project: Project) -> None:
        player = player_of(project)
        player.activate("vf")
        assert [playing(player, name).audio for name in ("film", "bonus", "autre")] == [1, 2, 1]
        assert tracks_line(player.state).startswith("Audio : piste 1 (eng)")  # it lacks French

    def test_every_movie_shows_the_subtitles_of_the_language(self, project: Project) -> None:
        player = player_of(project)
        player.activate("st")
        assert [playing(player, name).subtitle for name in ("film", "bonus")] == [1, 2]
        assert playing(player, "autre").subtitle == 1  # its own, shown at start

    def test_a_button_that_chooses_and_plays(self, project: Project) -> None:
        player = player_of(project)
        state = player.activate("vost")
        assert (state.audio, state.subtitle) == (2, 1)
        assert playing(player, "bonus").audio == 1
        assert playing(player, "bonus").subtitle == 2

    def test_a_number_or_off_replaces_the_language(self, project: Project) -> None:
        player = player_of(project)
        player.activate("vf")
        player.activate("st")
        state = player.activate("piste")
        assert (state.audio, state.audio_language) == (2, None)
        state = player.activate("sans")
        assert (state.subtitle, state.subtitle_language, state.choice) == (None, None, 0)
        assert [playing(player, name).audio for name in ("film", "bonus")] == [2, 2]
        assert playing(player, "bonus").subtitle is None

    def test_the_pop_up_menu_takes_the_track_of_its_movie_at_once(self, project: Project) -> None:
        player = player_of(project)
        player.activate("film")
        player.press(RemoteKey.POPUP)
        state = player.activate("p-eng")
        assert (state.screen, state.audio, state.audio_language) == (Screen.MOVIE, 2, "eng")
        player.press(RemoteKey.POPUP)
        state = player.activate("p-st")
        assert state.subtitle == 1
        assert playing(player, "bonus").audio == 1
        assert playing(player, "bonus").subtitle == 2

    def test_a_pop_up_button_that_leaves_for_a_movie_without_the_language(
        self, project: Project
    ) -> None:
        player = player_of(project)
        player.activate("film")
        player.press(RemoteKey.POPUP)
        state = player.activate("p-autre")
        assert state.title is not None and state.title.name == "Autre"
        assert (state.audio, state.subtitle) == (1, 1)  # its own English subtitles
