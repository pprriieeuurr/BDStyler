"""Disc plan: numbering, destinations, warnings, errors, JSON."""

from __future__ import annotations

from pathlib import Path

import pytest

from bdstyler.bdmv.plan import (
    MAX_AUDIO_TRACKS,
    STOP,
    Destination,
    DestinationKind,
    DiscPlan,
    PlanError,
    compile_project,
    normalize_volume_label,
    plan_from_json,
    plan_to_json,
)
from bdstyler.core.chapter_menus import ChapterMenuOptions
from bdstyler.models import (
    Action,
    ActionKind,
    AudioStreamInfo,
    Background,
    BackgroundKind,
    Button,
    Chapter,
    DiscType,
    EncodingMode,
    MediaInfo,
    Menu,
    MenuMusic,
    Project,
    Rect,
    SerializationError,
    SubtitleTrack,
    Title,
    TrackSelection,
    VideoQuality,
)

from ..core.chapter_menus_support import film, narrow, pages_for, project_of, updated


def codes(plan: DiscPlan) -> set[str]:
    return {issue.code for issue in plan.warnings}


def error_codes(error: pytest.ExceptionInfo[PlanError]) -> set[str]:
    return {issue.code for issue in error.value.issues}


def single_title_project(
    chapters_ms: list[int], chapter_number: int = 1, source: str | None = "film.mkv"
) -> Project:
    """A title, and a menu with a button that plays its chapter ``chapter_number``."""
    project = Project.new("Mini")
    title = Title(
        name="Film",
        source_path=Path(source) if source else None,
        chapters=[Chapter(time_ms=t) for t in chapters_ms],
    )
    project.add_title(title)
    project.menus[0].elements.append(
        Button(
            id="go",
            label="Aller",
            rect=Rect(100, 100, 300, 80),
            actions=[
                Action(
                    kind=ActionKind.PLAY_CHAPTER, title_id=title.id, chapter_number=chapter_number
                )
            ],
        )
    )
    return project


class TestNumberingAndDestinations:
    def test_films_and_menus_are_numbered_from_one(self, sample_project: Project) -> None:
        plan = compile_project(sample_project)
        assert [title.number for title in plan.titles] == [1, 2]
        assert [(menu.number, menu.slug) for menu in plan.menus] == [(1, "m1"), (2, "m2")]
        assert plan.menu_title_number(2) == 4  # movies first, then menus

    def test_disc_entry_points_default_to_the_main_menu(self, sample_project: Project) -> None:
        plan = compile_project(sample_project)
        assert plan.first_play == Destination.to_menu(1)
        assert plan.top_menu == Destination.to_menu(1)
        assert [title.end for title in plan.titles] == [Destination.to_menu(1)] * 2

    def test_button_destinations(self, sample_project: Project) -> None:
        plan = compile_project(sample_project)
        main, chapters = plan.menus
        assert {b.id: b.jump for b in main.buttons} == {
            "btn-play": Destination.to_title(1),
            "btn-scenes": Destination.to_menu(2),
            "btn-extras": Destination.to_title(2),
        }
        assert {b.id: b.jump for b in chapters.buttons} == {
            "btn-ch1": Destination.to_chapter(1, 1),
            "btn-ch2": Destination.to_chapter(1, 2),
        }

    def test_the_designated_main_menu_comes_first(self, sample_project: Project) -> None:
        chapters_menu = sample_project.menus[1]
        sample_project.top_menu_id = chapters_menu.id
        plan = compile_project(sample_project)
        assert plan.menus[0].source_id == chapters_menu.id and plan.menus[0].slug == "m1"
        assert plan.first_play == Destination.to_menu(1)
        # the "Chapitres" button of the (new) second menu now targets menu no. 1
        scenes = next(b for b in plan.menus[1].buttons if b.id == "btn-scenes")
        assert scenes.jump == Destination.to_menu(1)

    def test_default_button_neighbors_and_asset_names(self, sample_project: Project) -> None:
        plan = compile_project(sample_project)
        main, chapters = plan.menus
        assert main.default_button == "btn-play"
        assert chapters.default_button == "btn-ch1"  # none designated: the first one
        scenes = main.buttons[1]
        assert (scenes.neighbors.up, scenes.neighbors.down) == ("btn-play", "btn-extras")
        assert (scenes.neighbors.left, scenes.neighbors.right) == (None, None)
        assert main.background == "menus/m1/background.png"
        assert main.buttons[0].images.normal == "menus/m1/button01_normal.png"
        assert main.buttons[2].images.activated == "menus/m1/button03_activated.png"
        assert chapters.buttons[1].images.selected == "menus/m2/button02_selected.png"
        assert (main.width, main.height) == (1920, 1080)

    def test_an_explicit_default_button_is_kept(self, sample_project: Project) -> None:
        sample_project.menus[0].default_button_id = "btn-extras"
        assert compile_project(sample_project).menus[0].default_button == "btn-extras"

    def test_project_without_menu_but_with_explicit_entry(self) -> None:
        project = Project(name="Sans menu")
        title = Title(name="Film", source_path=Path("film.mkv"))
        title.end_action = Action(kind=ActionKind.NONE)
        project.add_title(title)
        project.first_play = Action(kind=ActionKind.JUMP_TITLE, title_id=title.id)
        plan = compile_project(project)
        assert plan.menus == () and plan.top_menu is None
        assert plan.first_play == Destination.to_title(1) and plan.titles[0].end == STOP


class TestChapters:
    def test_chapter_at_zero_is_not_duplicated(self) -> None:
        plan = compile_project(single_title_project([0, 600_000], chapter_number=2))
        assert plan.titles[0].chapters == (0.0, 600.0)
        assert plan.menus[0].buttons[0].jump == Destination.to_chapter(1, 2)

    def test_missing_chapter_at_zero_shifts_the_numbers(self) -> None:
        plan = compile_project(single_title_project([5_000], chapter_number=1))
        assert plan.titles[0].chapters == (0.0, 5.0)
        # the user's "chapter 1" = 5 s = chapter 2 of the disc
        assert plan.menus[0].buttons[0].jump == Destination.to_chapter(1, 2)

    def test_no_chapter_at_all_means_the_whole_title(self) -> None:
        plan = compile_project(single_title_project([], chapter_number=1))
        assert plan.titles[0].chapters == (0.0,)
        assert plan.menus[0].buttons[0].jump == Destination.to_chapter(1, 1)

    def test_chapters_are_sorted_in_seconds(self) -> None:
        plan = compile_project(single_title_project([90_500, 0, 30_000]))
        assert plan.titles[0].chapters == (0.0, 30.0, 90.5)
        assert "title.chapters_unsorted" in codes(plan)  # reported, but can be compiled


class TestButtonActions:
    def button(self, project: Project, button_id: str) -> Button:
        found = project.menus[0].get_button(button_id)
        assert found is not None
        return found

    def test_audio_and_subtitle_settings_come_with_the_jump(self, sample_project: Project) -> None:
        film = sample_project.titles[0]
        self.button(sample_project, "btn-play").actions = [
            Action(kind=ActionKind.SET_AUDIO, stream_number=2),
            Action(kind=ActionKind.SET_SUBTITLE, stream_number=None),
            Action(kind=ActionKind.JUMP_TITLE, title_id=film.id),
        ]
        play = compile_project(sample_project).menus[0].buttons[0]
        assert (play.audio, play.subtitle, play.jump) == (2, 0, Destination.to_title(1))

    def test_a_setting_alone_has_no_jump(self, sample_project: Project) -> None:
        self.button(sample_project, "btn-play").actions = [
            Action(kind=ActionKind.SET_SUBTITLE, stream_number=3)
        ]
        play = compile_project(sample_project).menus[0].buttons[0]
        assert (play.audio, play.subtitle, play.jump) == (None, 3, None)

    def test_only_the_first_jump_is_kept_and_the_rest_is_reported(
        self, sample_project: Project
    ) -> None:
        film, bonus = sample_project.titles
        self.button(sample_project, "btn-play").actions = [
            Action(kind=ActionKind.JUMP_TITLE, title_id=film.id),
            Action(kind=ActionKind.JUMP_TITLE, title_id=bonus.id),
        ]
        plan = compile_project(sample_project)
        assert plan.menus[0].buttons[0].jump == Destination.to_title(1)
        extra = [w for w in plan.warnings if w.code == "button.extra_jump_ignored"]
        assert len(extra) == 1 and extra[0].element_id == "btn-play"

    def test_a_button_without_action_stays_in_the_menu(self, sample_project: Project) -> None:
        self.button(sample_project, "btn-play").actions = [Action(kind=ActionKind.NONE)]
        play = compile_project(sample_project).menus[0].buttons[0]
        assert (play.jump, play.audio, play.subtitle) == (None, None, None)

    def test_a_setting_as_title_end_is_ignored_with_a_warning(
        self, sample_project: Project
    ) -> None:
        sample_project.titles[0].end_action = Action(kind=ActionKind.SET_AUDIO, stream_number=1)
        plan = compile_project(sample_project)
        assert plan.titles[0].end == STOP
        assert any(w.code == "action.setting_ignored" for w in plan.warnings)


class TestHiddenElements:
    def test_a_hidden_button_is_dropped_and_neighbors_are_rewired(
        self, sample_project: Project
    ) -> None:
        scenes = sample_project.menus[0].get_button("btn-scenes")
        assert scenes is not None
        scenes.visible = False
        plan = compile_project(sample_project)
        main = plan.menus[0]
        assert [b.id for b in main.buttons] == ["btn-play", "btn-extras"]
        assert main.buttons[0].neighbors.down is None  # targeted the hidden button
        assert main.buttons[1].neighbors.up is None
        assert main.buttons[1].images.normal == "menus/m1/button02_normal.png"  # renumbered
        hidden = [w for w in plan.warnings if w.code == "button.hidden_skipped"]
        assert [w.element_id for w in hidden] == ["btn-scenes"]

    def test_a_hidden_default_button_falls_back_to_the_first_visible_one(
        self, sample_project: Project
    ) -> None:
        main = sample_project.menus[0]
        play = main.get_button("btn-play")
        assert play is not None
        play.visible = False
        main.default_button_id = "btn-play"
        assert compile_project(sample_project).menus[0].default_button == "btn-scenes"

    def test_a_menu_with_only_hidden_buttons_cannot_be_compiled(
        self, sample_project: Project
    ) -> None:
        for button in sample_project.menus[1].buttons():
            button.visible = False
        with pytest.raises(PlanError) as error:
            compile_project(sample_project)
        assert "menu.no_buttons" in error_codes(error)


class TestErrors:
    def test_a_project_without_title_cannot_be_compiled(self) -> None:
        with pytest.raises(PlanError) as error:
            compile_project(Project.new())
        assert "project.no_title" in error_codes(error)

    def test_a_title_without_source_is_an_error_not_a_warning(self) -> None:
        with pytest.raises(PlanError) as error:
            compile_project(single_title_project([0], source=None))
        assert "title.no_source" in error_codes(error)
        assert all(i.severity.value == "error" for i in error.value.issues)

    def test_a_title_without_source_is_planned_for_the_simulation(self) -> None:
        project = single_title_project([0, 60_000], chapter_number=5, source=None)
        plan = compile_project(project, slots=True)  # chapter 5: it comes with the video
        (title,) = plan.titles
        assert title.source == Path(f"{project.titles[0].id}.mkv")
        assert title.chapters == (0.0, 60.0)
        assert all(issue.code != "title.no_source" for issue in plan.warnings)

    def test_validation_errors_are_propagated(self, sample_project: Project) -> None:
        sample_project.remove_menu(sample_project.menus[1].id)  # "Chapitres" targets a missing menu
        with pytest.raises(PlanError) as error:
            compile_project(sample_project)
        assert "action.target_missing" in error_codes(error)
        assert "Le projet ne peut pas être compilé" in str(error.value)

    def test_no_menu_and_default_entry_is_an_error(self) -> None:
        project = Project(name="Sans menu")
        project.add_title(Title(name="Film", source_path=Path("film.mkv")))
        with pytest.raises(PlanError) as error:
            compile_project(project)
        assert "action.target_missing" in error_codes(error)

    def test_the_error_message_summarises_many_issues(self, sample_project: Project) -> None:
        sample_project.titles.clear()
        with pytest.raises(PlanError, match=r"\(\+ 2 autres\)$"):
            compile_project(sample_project)


class TestWarnings:
    def test_unsupported_features_are_reported_not_fatal(self, sample_project: Project) -> None:
        film = sample_project.titles[0]
        film.subtitle_tracks = [SubtitleTrack(stream_index=3)]  # title not analyzed: unknown
        film.encoding = EncodingMode.REMUX
        sample_project.menus[0].background = Background(
            kind=BackgroundKind.VIDEO, video_path=Path("fond.mp4")
        )
        found = codes(compile_project(sample_project))
        assert {
            "title.subtitle_unknown",
            "title.copy_refused",
            "menu.video_background_unsupported",
        } <= found

    def test_validation_warnings_are_forwarded(self, sample_project: Project) -> None:
        main = sample_project.menus[0]
        main.get_button("btn-extras").navigation.up = None  # type: ignore[union-attr]
        main.get_button("btn-scenes").navigation.down = None  # type: ignore[union-attr]
        assert "button.unreachable" in codes(compile_project(sample_project))

    def test_a_clean_project_has_only_the_audio_analysis_warnings(
        self, sample_project: Project
    ) -> None:
        # the sample project was not analyzed: only this warning is expected
        assert codes(compile_project(sample_project)) == {"title.audio_not_analyzed"}


class TestAudio:
    def test_unanalyzed_title_gets_stereo_ac3_from_its_first_audio_stream(
        self, sample_project: Project
    ) -> None:
        plan = compile_project(sample_project)
        audio = plan.titles[0].audio
        assert len(audio) == 1
        assert (audio[0].codec, audio[0].channels, audio[0].stream_index) == ("ac3", 2, None)
        assert any(w.code == "title.audio_not_analyzed" and w.title_id for w in plan.warnings)

    def test_selected_tracks_keep_their_absolute_index_and_language(
        self, sample_project: Project
    ) -> None:
        film = sample_project.titles[0]
        film.audio_tracks = [
            TrackSelection(stream_index=2, language="eng"),
            TrackSelection(stream_index=1, language="fre", enabled=False),
            TrackSelection(stream_index=3, language="spa"),
        ]
        audio = compile_project(sample_project).titles[0].audio
        assert [(a.stream_index, a.language) for a in audio] == [(2, "eng"), (3, "spa")]

    def test_analyzed_surround_source_keeps_six_channels(self, sample_project: Project) -> None:
        film = sample_project.titles[0]
        film.media = MediaInfo(
            path=Path("film.mkv"),
            duration_ms=3_600_000,
            audio=[
                AudioStreamInfo(index=1, channels=8, language="fre"),
                AudioStreamInfo(index=2, channels=2, language="eng"),
            ],
        )
        film.audio_tracks = [TrackSelection(stream_index=1, language="fre")]
        plan = compile_project(sample_project)
        assert plan.titles[0].audio[0].channels == 6  # 7.1 → 5.1 (maximum of AC-3)
        assert not any(
            w.code == "title.audio_not_analyzed" and w.title_id == film.id for w in plan.warnings
        )

    def test_analyzed_title_without_selection_takes_the_first_stream(
        self, sample_project: Project
    ) -> None:
        film = sample_project.titles[0]
        film.media = MediaInfo(
            path=Path("film.mkv"),
            duration_ms=3_600_000,
            audio=[AudioStreamInfo(index=4, channels=6, language="ger")],
        )
        audio = compile_project(sample_project).titles[0].audio[0]
        assert (audio.stream_index, audio.channels, audio.language) == (4, 6, "ger")

    @pytest.mark.parametrize("checked", [MAX_AUDIO_TRACKS, MAX_AUDIO_TRACKS + 2])
    def test_a_title_has_no_more_sounds_than_the_disc_takes(
        self, sample_project: Project, checked: int
    ) -> None:
        film = sample_project.titles[0]
        streams = range(1, checked + 1)
        film.media = MediaInfo(
            path=Path("film.mkv"),
            duration_ms=3_600_000,
            audio=[AudioStreamInfo(index=index) for index in streams],
        )
        film.audio_tracks = [TrackSelection(stream_index=index) for index in streams]
        plan = compile_project(sample_project)
        kept = [audio.stream_index for audio in plan.titles[0].audio]
        assert kept == list(range(1, MAX_AUDIO_TRACKS + 1))
        assert ("title.audio_too_many" in codes(plan)) == (checked > MAX_AUDIO_TRACKS)

    def test_selecting_a_stream_the_analysis_does_not_know_is_an_error(
        self, sample_project: Project
    ) -> None:
        film = sample_project.titles[0]
        film.media = MediaInfo(
            path=Path("film.mkv"), duration_ms=3_600_000, audio=[AudioStreamInfo(index=1)]
        )
        film.audio_tracks = [TrackSelection(stream_index=9)]
        with pytest.raises(PlanError) as error:
            compile_project(sample_project)
        assert error_codes(error) == {"title.audio_stream_missing"}


class TestSoundTrackChoices:
    """The warnings of the buttons that choose a sound track, which the disc keeps by number."""

    @staticmethod
    def sounds(title: Title, *tracks: tuple[str, str]) -> None:
        """Gives the title an analysis with a sound track of each (language, name)."""
        streams = [
            AudioStreamInfo(index=k, language=language, title=name)
            for k, (language, name) in enumerate(tracks, 1)
        ]
        title.media = MediaInfo(path=Path("films/demo.mkv"), duration_ms=3_600_000, audio=streams)
        title.audio_tracks = [
            TrackSelection(stream_index=stream.index, language=stream.language)
            for stream in streams
        ]

    def warned(self, project: Project, number: int, button_id: str = "btn-scenes") -> list[str]:
        """The warnings of a button that chooses sound track ``number``."""
        found = (menu.get_button(button_id) for menu in project.menus)
        button = next(button for button in found if button is not None)
        button.actions = [Action(kind=ActionKind.SET_AUDIO, stream_number=number), *button.actions]
        plan = compile_project(project)
        return [f"{w.code} {w.message}" for w in plan.warnings if w.element_id == button_id]

    def test_the_same_tracks_everywhere_say_nothing(self, sample_project: Project) -> None:
        for title in sample_project.titles:
            self.sounds(title, ("eng", "English"), ("fre", "French"))
        assert self.warned(sample_project, 2) == []

    def test_a_movie_with_fewer_tracks_plays_its_first(self, sample_project: Project) -> None:
        film, bonus = sample_project.titles
        self.sounds(film, ("eng", ""), ("fre", ""), ("ger", ""))
        self.sounds(bonus, ("eng", ""), ("fre", ""))
        (warning,) = self.warned(sample_project, 3)
        assert warning.startswith("action.audio_track_missing ")
        assert "n° 3 n'existe pas dans « Bonus », qui joue alors sa première piste" in warning

    def test_a_movie_of_one_track_has_nothing_to_choose(self, sample_project: Project) -> None:
        film, bonus = sample_project.titles
        self.sounds(film, ("eng", ""), ("fre", ""))
        self.sounds(bonus, ("ger", ""))  # whatever the number, it plays its only track
        assert self.warned(sample_project, 2) == []

    def test_a_number_that_is_not_the_same_track_everywhere(self, sample_project: Project) -> None:
        film, bonus = sample_project.titles
        self.sounds(film, ("eng", ""), ("fre", "French"))
        self.sounds(bonus, ("eng", ""), ("fre", "French (Canada)"))
        (warning,) = self.warned(sample_project, 2)
        assert warning.startswith("action.audio_track_differs ")
        assert "la piste audio n° 2 n'est pas la même partout" in warning
        assert "« French » dans « Film », « French (Canada) » dans « Bonus »" in warning

    @pytest.mark.parametrize(
        ("button", "words"),
        [
            ("btn-extras", "le titre qu'il lance n'en a que 1"),
            ("btn-scenes", "aucun titre n'en a autant (2 au plus)"),
        ],
        ids=["to the movie", "to a menu"],
    )
    def test_a_track_that_is_not_there(
        self, sample_project: Project, button: str, words: str
    ) -> None:
        film, bonus = sample_project.titles
        self.sounds(film, ("eng", ""), ("fre", ""))
        self.sounds(bonus, ("eng", ""))
        number = 2 if button == "btn-extras" else 3
        (warning,) = self.warned(sample_project, number, button)
        assert warning.startswith("action.audio_out_of_range ")
        assert f"piste audio n° {number} demandée, mais {words}" in warning


class TestVolumeLabel:
    @pytest.mark.parametrize(
        ("text", "expected"),
        [
            ("BDSTYLER_SPIKE", "BDSTYLER_SPIKE"),
            ("Mon Disque", "MON_DISQUE"),
            ("Évasion — vol.2!", "EVASION_VOL_2"),
            ("", "BDSTYLER"),
            ("!!!", "BDSTYLER"),
            ("a" * 40, "A" * 32),
            ("a" * 31 + " b", "A" * 31),  # no final "_" after the cut
        ],
    )
    def test_normalization(self, text: str, expected: str) -> None:
        assert normalize_volume_label(text) == expected

    def test_a_changed_label_is_reported_and_a_valid_one_is_not(
        self, sample_project: Project
    ) -> None:
        sample_project.disc.volume_label = "Mon Disque"
        plan = compile_project(sample_project)
        assert plan.volume_label == "MON_DISQUE" and "disc.label_normalized" in codes(plan)
        sample_project.disc.volume_label = "MON_DISQUE"
        assert "disc.label_normalized" not in codes(compile_project(sample_project))


class TestDestinationAndJson:
    def test_destination_validation(self) -> None:
        with pytest.raises(ValueError, match="commencent à 1"):
            Destination(kind=DestinationKind.TITLE, number=0)
        with pytest.raises(ValueError, match="chapitres"):
            Destination(kind=DestinationKind.CHAPTER, number=1, chapter=0)
        assert STOP.kind is DestinationKind.STOP

    def test_json_roundtrip_is_lossless(self, sample_project: Project) -> None:
        film = sample_project.titles[0]
        film.audio_tracks = [TrackSelection(stream_index=2, language="eng")]
        sample_project.menus[0].get_button("btn-play").actions.insert(  # type: ignore[union-attr]
            0, Action(kind=ActionKind.SET_AUDIO, stream_number=2)
        )
        plan = compile_project(sample_project)
        assert plan_from_json(plan_to_json(plan)) == plan

    def test_the_disc_and_the_encoding_go_to_the_writer(self, sample_project: Project) -> None:
        plan = compile_project(sample_project)
        assert (plan.disc_type, plan.video_quality) == (DiscType.BD25, VideoQuality.STANDARD)
        sample_project.disc.disc_type = DiscType.BD50
        sample_project.disc.video_quality = VideoQuality.FIT
        plan = compile_project(sample_project)
        assert (plan.disc_type, plan.video_quality) == (DiscType.BD50, VideoQuality.FIT)
        assert plan_from_json(plan_to_json(plan)) == plan

    def test_json_is_readable(self, sample_project: Project) -> None:
        text = plan_to_json(compile_project(sample_project))
        assert '"kind": "menu"' in text and '"slug": "m1"' in text
        assert "Début" in text  # accents written as they are, not as é

    def test_json_errors_name_the_field(self, sample_project: Project) -> None:
        import json

        data = json.loads(plan_to_json(compile_project(sample_project)))
        del data["menus"][0]["background"]
        with pytest.raises(SerializationError, match=r"menus\[0\]\.background"):
            plan_from_json(json.dumps(data))

    def test_menu_ids_are_unique_in_the_plan(self, sample_project: Project) -> None:
        plan = compile_project(sample_project)
        assert len({menu.slug for menu in plan.menus}) == len(plan.menus)
        names = [
            name
            for menu in plan.menus
            for name in (
                menu.background,
                *(
                    n
                    for b in menu.buttons
                    for n in (b.images.normal, b.images.selected, b.images.activated)
                ),
            )
        ]
        assert len(set(names)) == len(names)


class TestMenuMusic:
    """The music of a menu: carried to the plan with its length, announced as experimental."""

    @pytest.fixture
    def music(self, tmp_path: Path) -> Path:
        path = tmp_path / "theme.mp3"
        path.write_bytes(b"mp3")
        return path

    def test_a_silent_disc_says_nothing_of_music(self, sample_project: Project) -> None:
        plan = compile_project(sample_project)
        assert [(menu.music, menu.music_s) for menu in plan.menus] == [(None, None)] * 2
        assert not {code for code in codes(plan) if code.startswith("menu.music")}

    def test_the_music_and_its_length_reach_the_plan(
        self, sample_project: Project, music: Path
    ) -> None:
        sample_project.menus[0].music = MenuMusic(path=music, duration_ms=95_500)
        plan = compile_project(sample_project)
        main, chapters = plan.menus
        assert (main.music, main.music_s) == (music, 95.5)
        assert (chapters.music, chapters.music_s) == (None, None)
        (note,) = [w for w in plan.warnings if w.code == "menu.music_experimental"]
        assert "expérimentale" in note.message and note.menu_id == sample_project.menus[0].id

    def test_a_length_never_measured_stays_unknown(
        self, sample_project: Project, music: Path
    ) -> None:
        sample_project.menus[1].music = MenuMusic(path=music)
        chapters = compile_project(sample_project).menus[1]
        assert (chapters.music, chapters.music_s) == (music, None)

    def test_a_missing_music_file_is_an_error(
        self, sample_project: Project, tmp_path: Path
    ) -> None:
        sample_project.menus[0].music = MenuMusic(path=tmp_path / "absente.mp3", duration_ms=1000)
        with pytest.raises(PlanError) as error:
            compile_project(sample_project)
        assert "menu.music_file_missing" in error_codes(error)
        assert "absente.mp3" in str(error.value)
        # the simulation of the disc reads no file: it plays the menu all the same
        assert compile_project(sample_project, slots=True).menus[0].music is not None

    def test_the_plan_with_music_survives_json(self, sample_project: Project, music: Path) -> None:
        sample_project.menus[0].music = MenuMusic(path=music, duration_ms=95_500)
        plan = compile_project(sample_project)
        assert plan_from_json(plan_to_json(plan)) == plan


class TestGeneratedChapterMenus:
    """The pages of a generated chapter menu (#16) are ordinary menus for the plan: numbered after
    the others, their buttons aimed at the chapters and the pages, and no warning of their own.
    """

    @pytest.fixture(params=[0, 10_000], ids=["chapter at the start", "chapter after the start"])
    def paged(self, request: pytest.FixtureRequest, tmp_path: Path) -> tuple[Project, list[Menu]]:
        (tmp_path / "music.ac3").write_bytes(b"x")
        title = film(7, first_ms=request.param, step_ms=60_000)
        project = project_of(title, music=tmp_path / "music.ac3")
        return project, pages_for(project, title)

    @staticmethod
    def offset(project: Project) -> int:
        """What the plan adds to the number of a chapter: 1 for the one it makes at 0 s."""
        return 0 if project.titles[0].chapters[0].time_ms == 0 else 1

    @staticmethod
    def jumps(plan: DiscPlan, menu: int) -> dict[str, Destination | None]:
        return {button.label: button.jump for button in plan.menus[menu].buttons}

    def test_the_pages_are_menus_of_the_plan_after_the_main_one(
        self, paged: tuple[Project, list[Menu]]
    ) -> None:
        project, pages = paged
        plan = compile_project(project)
        assert [menu.source_id for menu in plan.menus] == [
            project.menus[0].id,
            *[page.id for page in pages],
        ]
        assert [(menu.number, menu.slug) for menu in plan.menus] == [
            (1, "m1"),
            (2, "m2"),
            (3, "m3"),
        ]
        assert [menu.name for menu in plan.menus[1:]] == [page.name for page in pages]
        assert plan.first_play == plan.top_menu == Destination.to_menu(1)

    def test_a_chapter_button_aims_at_its_chapter_of_the_disc(
        self, paged: tuple[Project, list[Menu]]
    ) -> None:
        """The button of the chapter n of the title plays the chapter n + 1 of the disc when the
        plan has added a chapter at 0 s before the first one.
        """
        project, _ = paged
        shift = self.offset(project)
        plan = compile_project(project)
        found = [
            button.jump
            for menu in plan.menus[1:]
            for button in menu.buttons
            if button.label.startswith("Chapitre")
        ]
        assert found == [Destination.to_chapter(1, n + shift) for n in range(1, 8)]
        assert len(plan.titles[0].chapters) == 7 + shift
        assert found[-1] == Destination.to_chapter(1, len(plan.titles[0].chapters))

    def test_the_start_button_plays_the_title(self, paged: tuple[Project, list[Menu]]) -> None:
        project, _ = paged
        plan = compile_project(project)
        first = self.jumps(plan, 1)
        if self.offset(project):
            assert first["Depuis le début"] == Destination.to_title(1)
        else:
            assert "Depuis le début" not in first
        assert "Depuis le début" not in self.jumps(plan, 2)  # the second page has no such button

    def test_the_arrows_aim_at_the_neighbor_pages_and_back_at_the_main_menu(
        self, paged: tuple[Project, list[Menu]]
    ) -> None:
        project, _ = paged
        plan = compile_project(project)
        first, second = self.jumps(plan, 1), self.jumps(plan, 2)
        assert first["Suivant"] == Destination.to_menu(3) and "Précédent" not in first
        assert second["Précédent"] == Destination.to_menu(2) and "Suivant" not in second
        assert first["Retour"] == second["Retour"] == Destination.to_menu(1)

    def test_back_aims_at_the_menu_that_was_chosen(self, tmp_path: Path) -> None:
        (tmp_path / "music.ac3").write_bytes(b"x")
        title = film(7, step_ms=60_000)
        project = project_of(title, extra_menus=1, music=tmp_path / "music.ac3")
        bonus = project.menus[1]
        pages_for(project, title, ChapterMenuOptions(back_menu_id=bonus.id))
        plan = compile_project(project)
        for index in (2, 3):  # menus 3 and 4: the pages come after the bonus menu
            assert self.jumps(plan, index)["Retour"] == Destination.to_menu(2)

    def test_the_pages_have_no_music_and_the_first_chapter_is_selected(
        self, paged: tuple[Project, list[Menu]]
    ) -> None:
        project, pages = paged
        plan = compile_project(project)
        assert plan.menus[0].music is not None
        for menu, page in zip(plan.menus[1:], pages, strict=True):
            assert menu.music is None and menu.music_s is None
            assert menu.default_button == page.default_button_id

    def test_they_add_no_warning_to_the_plan(self, paged: tuple[Project, list[Menu]]) -> None:
        project, pages = paged
        with_pages = compile_project(project)
        for page in pages:
            project.menus.remove(page)
        without = compile_project(project)
        assert sorted(w.code for w in with_pages.warnings) == sorted(
            w.code for w in without.warnings
        )
        assert with_pages.warnings == without.warnings

    def test_the_plan_goes_through_its_json(self, paged: tuple[Project, list[Menu]]) -> None:
        plan = compile_project(paged[0])
        assert plan_from_json(plan_to_json(plan)) == plan


class TestUpdatedChapterMenus:
    """The pages that an update changed are, for the plan, the pages that a fresh generation makes:
    the jumps of the page that was added, of the one that got a button, of the neighbors.
    """

    @pytest.fixture
    def grown(self, tmp_path: Path) -> Project:
        """Twelve chapters on two pages, a minute apart; three more are added and the pages are
        updated: a third page comes.
        """
        (tmp_path / "music.ac3").write_bytes(b"x")
        title = film(12, step_ms=60_000)
        project = project_of(title, music=tmp_path / "music.ac3")
        pages_for(project, title, measure=narrow)
        last = max(chapter.time_ms for chapter in title.chapters)
        title.chapters += [Chapter(time_ms=last + 60_000 * n) for n in (1, 2, 3)]
        updated(project, title)
        return project

    @staticmethod
    def jumps(plan: DiscPlan, menu: int) -> dict[str, Destination | None]:
        return {button.label: button.jump for button in plan.menus[menu].buttons}

    def test_the_new_page_is_a_menu_of_the_plan_with_its_chapters(self, grown: Project) -> None:
        plan = compile_project(grown)
        assert [m.name for m in plan.menus] == [
            "Menu principal",
            "Page 1 — Film",
            "Page 2 — Film",
            "Page 3 — Film",
        ]
        jumps = self.jumps(plan, 3)
        assert [jumps[f"Chapitre {n}"] for n in (13, 14, 15)] == [
            Destination.to_chapter(1, n) for n in (13, 14, 15)
        ]
        assert len(plan.titles[0].chapters) == 15

    def test_the_second_page_leads_to_the_new_one_and_the_new_one_back(
        self, grown: Project
    ) -> None:
        plan = compile_project(grown)
        assert self.jumps(plan, 2)["Suivant"] == Destination.to_menu(4)
        assert self.jumps(plan, 3)["Précédent"] == Destination.to_menu(3)
        assert "Suivant" not in self.jumps(plan, 3)
        assert self.jumps(plan, 3)["Retour"] == Destination.to_menu(1)

    def test_the_plan_is_that_of_the_pages_generated_again(self, grown: Project) -> None:
        title = grown.titles[0]
        fresh = project_of(title, music=grown.menus[0].music.path)  # type: ignore[union-attr]
        pages_for(fresh, title, measure=narrow)

        def shape(plan: DiscPlan) -> list[tuple[str, list[tuple[str, Destination | None, Rect]]]]:
            return [(m.name, [(b.label, b.jump, b.rect) for b in m.buttons]) for m in plan.menus]

        assert shape(compile_project(grown)) == shape(compile_project(fresh))

    def test_a_plan_made_after_the_update_carries_no_chapter_warning(self, grown: Project) -> None:
        plan = compile_project(grown)
        assert "menu.chapters_stale" not in {w.code for w in plan.warnings}

    def test_the_plan_of_pages_that_are_out_of_date_carries_the_warning(
        self, tmp_path: Path
    ) -> None:
        (tmp_path / "music.ac3").write_bytes(b"x")
        title = film(7, step_ms=60_000)
        project = project_of(title, music=tmp_path / "music.ac3")
        pages_for(project, title, measure=narrow)
        title.chapters.append(Chapter(time_ms=600_000))
        plan = compile_project(project)
        (warning,) = [w for w in plan.warnings if w.code == "menu.chapters_stale"]
        assert warning.menu_id == project.menus[1].id and warning.title_id == title.id
