"""The words for the actions of the buttons, and the names of what they number in a title: its
chapters, its sound tracks and its subtitles, as the actions editor of a pop-up menu lists them.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from bdstyler import i18n
from bdstyler.bdmv.plan import MAX_AUDIO_TRACKS, MAX_SUBTITLE_TRACKS, compile_project
from bdstyler.gui.descriptions import (
    chapter_choices,
    describe_action,
    describe_actions,
    sound_choices,
    subtitle_choices,
)
from bdstyler.models import (
    Action,
    ActionKind,
    AudioMode,
    AudioStreamInfo,
    Chapter,
    MediaInfo,
    Project,
    SubtitleStreamInfo,
    SubtitleTrack,
    Title,
    TrackSelection,
    VideoStreamInfo,
)


@pytest.fixture
def film(sample_project: Project) -> Title:
    """The film of the sample, analysed: a French AC-3 5.1, an English DTS-HD MA 7.1 and a German
    stereo, all checked; French subtitles in a file, English ones in the video."""
    film = sample_project.titles[0]
    path = film.source_path or Path("film.mkv")
    film.media = MediaInfo(
        path=path,
        duration_ms=5_400_000,
        video=VideoStreamInfo(codec="h264", width=1920, height=1080),
        audio=[
            AudioStreamInfo(index=1, codec="ac3", channels=6, language="fre"),
            AudioStreamInfo(index=2, codec="dts", profile="DTS-HD MA", channels=8, language="eng"),
            AudioStreamInfo(index=3, codec="ac3", channels=2, language="ger"),
        ],
        subtitles=[SubtitleStreamInfo(index=4, codec="subrip", language="eng")],
    )
    film.audio_tracks = [
        TrackSelection(stream_index=1, language="fre"),
        TrackSelection(stream_index=2, language="eng"),
        TrackSelection(stream_index=3, language="ger"),
    ]
    film.subtitle_tracks = [
        SubtitleTrack(path=Path("film.fr.srt"), language="fre"),
        SubtitleTrack(stream_index=4, language="eng"),
    ]
    return film


def texts(choices: list[tuple[int, str]]) -> list[str]:
    """The texts of the choices, whose numbers are the ones that the texts begin with."""
    for number, text in choices:
        assert text.split(" · ")[0] == str(number)
    return [text for _, text in choices]


class TestTheChapters:
    def test_they_have_the_numbers_of_the_actions_their_names_and_their_times(
        self, film: Title
    ) -> None:
        film.chapters.append(Chapter(time_ms=3_725_000))  # without a name
        film.chapters.insert(0, Chapter(time_ms=4_000_000, name="Fin"))  # in the order of the film
        assert texts(chapter_choices(film)) == [
            "1 · Début · 0:00",
            "2 · Milieu · 10:00",
            "3 · 1:02:05",
            "4 · Fin · 1:06:40",
        ]

    def test_a_title_without_a_chapter_has_nothing_to_choose(self, film: Title) -> None:
        film.chapters.clear()
        assert chapter_choices(film) == []


class TestTheSounds:
    def test_they_have_the_numbers_of_the_disc_and_what_it_makes_of_them(
        self, sample_project: Project, film: Title
    ) -> None:
        """The 7.1 is converted to 5.1, unless it is kept."""
        assert texts(sound_choices(sample_project, film)) == [
            "1 · Français · 5.1",
            "2 · English · 5.1",
            "3 · Deutsch · stéréo",
        ]
        film.audio_tracks[1].audio_mode = AudioMode.KEEP
        assert texts(sound_choices(sample_project, film))[1] == "2 · English · 7.1"

    def test_a_track_that_is_not_on_the_disc_has_no_number(
        self, sample_project: Project, film: Title
    ) -> None:
        first, second, third = film.audio_tracks
        first.enabled = False
        film.audio_tracks = [third, first, second]
        assert texts(sound_choices(sample_project, film)) == [
            "1 · Deutsch · stéréo",
            "2 · English · 5.1",
        ]

    def test_there_are_no_more_than_the_disc_takes(
        self, sample_project: Project, film: Title
    ) -> None:
        film.media = None
        film.audio_tracks = [TrackSelection(stream_index=index) for index in range(40)]
        numbers = [number for number, _ in sound_choices(sample_project, film)]
        assert numbers == list(range(1, MAX_AUDIO_TRACKS + 1))

    def test_without_an_analysis_the_language_is_enough_and_a_code_without_a_name_is_shown(
        self, sample_project: Project, film: Title
    ) -> None:
        film.media = None
        film.audio_tracks[1].language = "und"
        assert texts(sound_choices(sample_project, film)) == [
            "1 · Français",
            "2 · und",
            "3 · Deutsch",
        ]


class TestTheSubtitles:
    def test_they_have_the_numbers_of_the_disc(self, sample_project: Project, film: Title) -> None:
        assert texts(subtitle_choices(sample_project, film)) == ["1 · Français", "2 · English"]
        film.subtitle_tracks[0].enabled = False
        assert texts(subtitle_choices(sample_project, film)) == ["1 · English"]

    def test_a_track_that_the_disc_cannot_take_has_no_number(
        self, sample_project: Project, film: Title, tmp_path: Path
    ) -> None:
        """The numbers are those of the plan, which leaves such a track out."""
        files = [tmp_path / "film.it.xyz", tmp_path / "film.fr.srt"]
        for file in files:
            file.write_bytes(b"")
        film.subtitle_tracks[0].path = files[1]
        film.subtitle_tracks.insert(0, SubtitleTrack(path=files[0], language="ita"))
        assert texts(subtitle_choices(sample_project, film)) == ["1 · Français", "2 · English"]
        burned = compile_project(sample_project).titles[0].subtitles
        assert [track.language for track in burned] == ["fre", "eng"]

    def test_the_forced_ones_say_so_a_copied_track_as_its_own_pictures(
        self, sample_project: Project, film: Title
    ) -> None:
        assert film.media is not None
        film.media.subtitles += [
            SubtitleStreamInfo(index=5, codec="hdmv_pgs_subtitle", language="ger", forced=True),
            SubtitleStreamInfo(index=6, codec="hdmv_pgs_subtitle", language="spa"),
        ]
        film.subtitle_tracks[1].forced = True
        film.subtitle_tracks += [
            SubtitleTrack(stream_index=5, language="ger"),
            SubtitleTrack(stream_index=6, language="spa", forced=True),  # which the disc ignores
        ]
        assert texts(subtitle_choices(sample_project, film)) == [
            "1 · Français",
            "2 · English · forcés",
            "3 · Deutsch · forcés",
            "4 · Español",
        ]

    def test_there_are_no_more_than_the_disc_takes(
        self, sample_project: Project, film: Title
    ) -> None:
        film.subtitle_tracks = [
            SubtitleTrack(path=Path(f"{number}.srt"), language="fre") for number in range(40)
        ]
        assert [number for number, _ in subtitle_choices(sample_project, film)] == list(
            range(1, MAX_SUBTITLE_TRACKS + 1)
        )


class TestTheActionsInWords:
    @staticmethod
    def actions(film: Title) -> list[Action]:
        return [
            Action(kind=ActionKind.SET_AUDIO, stream_number=2),
            Action(kind=ActionKind.SET_SUBTITLE, stream_number=1),
            Action(kind=ActionKind.SET_SUBTITLE),
            Action(kind=ActionKind.PLAY_CHAPTER, title_id=film.id, chapter_number=2),
            Action(kind=ActionKind.JUMP_MENU),
            Action(kind=ActionKind.NONE),
        ]

    def test_a_menu_of_the_disc_has_numbers_any_title_may_play(
        self, sample_project: Project, film: Title
    ) -> None:
        assert [describe_action(sample_project, action) for action in self.actions(film)] == [
            "Choisir la piste audio 2",
            "Choisir les sous-titres 1",
            "Désactiver les sous-titres",
            "Lire « Film » au chapitre 2",
            "Aller au menu principal « Menu principal »",
            "Aucune action",
        ]
        assert describe_actions(sample_project, []) == "Aucune action"

    def test_the_pop_up_menu_of_a_title_has_its_tracks_and_closes(
        self, sample_project: Project, film: Title
    ) -> None:
        said = [describe_action(sample_project, action, film) for action in self.actions(film)]
        assert said == [
            "Choisir la piste audio 2 · English · 5.1",
            "Choisir les sous-titres 1 · Français",
            "Désactiver les sous-titres",
            "Lire « Film » au chapitre 2",
            "Aller au menu principal « Menu principal »",
            "Fermer le menu",
        ]
        assert describe_actions(sample_project, [], film) == "Fermer le menu"

    def test_a_track_that_the_title_does_not_have_keeps_its_number(
        self, sample_project: Project, film: Title
    ) -> None:
        actions = [
            Action(kind=ActionKind.SET_AUDIO, stream_number=7),
            Action(kind=ActionKind.SET_SUBTITLE, stream_number=9),
        ]
        assert describe_actions(sample_project, actions, film) == (
            "Choisir la piste audio 7 puis Choisir les sous-titres 9"
        )

    def test_the_languages_are_written_in_themselves(
        self, sample_project: Project, film: Title, language: None
    ) -> None:
        """As the buttons of the menus write them, whatever the language of the interface."""
        i18n.install("de")
        assert [text for _, text in subtitle_choices(sample_project, film)] == [
            "1 · Français",
            "2 · English",
        ]
