"""Video slots: filling them keeps the menus as they are; removing the empty ones cleans up."""

from __future__ import annotations

import unicodedata
from pathlib import Path

import pytest

from bdstyler.core.media_import import Analysis
from bdstyler.core.slots import (
    chapters_needed,
    empty_slots,
    even_chapters,
    is_slot,
    natural_order,
    plan_slot_removal,
    video_fields,
)
from bdstyler.core.templates import build_template
from bdstyler.models import (
    FPS_23_976,
    Action,
    ActionKind,
    AudioStreamInfo,
    Button,
    MediaInfo,
    Menu,
    Project,
    Rect,
    SourceChapter,
    SubtitleTrack,
    Title,
    VideoStreamInfo,
)


def video(path: Path, duration_ms: int = 600_000, chapters: int = 0) -> MediaInfo:
    return MediaInfo(
        path=path,
        container="matroska,webm",
        duration_ms=duration_ms,
        video=VideoStreamInfo(
            index=0,
            codec="h264",
            profile="High",
            level="4.1",
            width=1920,
            height=1080,
            frame_rate=FPS_23_976,
            pixel_format="yuv420p",
        ),
        audio=[AudioStreamInfo(index=1, codec="ac3", channels=2, bit_rate=192_000, language="fre")],
        chapters=[SourceChapter(time_ms=n * 60_000) for n in range(chapters)],
    )


def analysis(name: str, **kwargs: int) -> Analysis:
    path = Path(name)
    return Analysis(path, video(path, **kwargs))


def assign(project: Project, title: Title, found: Analysis) -> None:
    for field, value in video_fields(project, title, found).items():
        setattr(title, field, value)


def test_a_slot_is_a_title_without_a_video() -> None:
    project = build_template("series")
    assert all(is_slot(title) for title in project.titles)
    assign(project, project.titles[1], analysis("b.mkv"))
    assert [title.name for title in empty_slots(project)] == [
        "Épisode 1",
        "Épisode 3",
        "Épisode 4",
        "Épisode 5",
        "Épisode 6",
    ]


def test_natural_order_puts_episode_2_before_episode_10() -> None:
    paths = [Path("x/Épisode 10.mkv"), Path("y/épisode 2.mkv"), Path("Épisode 1.mkv")]
    assert natural_order(paths) == [paths[2], paths[1], paths[0]]


@pytest.mark.parametrize("form", ["NFC", "NFD"])  # NFD: names written on a Mac may be so
@pytest.mark.parametrize(
    "ordered",
    [
        ("Ascension", "Été", "Zoo"),
        ("Épisode 2", "Episode 3", "Épisode 10", "Making of"),
        ("Cinéma", "Cœur", "Concert", "Vœux", "Voyage"),
        ("Ägypten", "Alpen", "Straße", "Strom"),
        ("Anuncio", "Año", "Navidad", "Nube", "Ñandú", "Órgano", "Oso"),
        # Marks that are no accents: they make another letter, or are a vowel.
        ("Игра", "История", "Йога", "Кино"),
        ("カメラ", "カード", "ガラス", "ガード"),
        ("กบ", "กา", "กิน"),
    ],
)
def test_natural_order_leaves_the_accents_aside(ordered: tuple[str, ...], form: str) -> None:
    names = [Path(f"{unicodedata.normalize(form, name)}.mkv") for name in ordered]
    assert natural_order(names[::-1]) == names


def test_names_that_differ_by_an_accent_are_always_in_the_same_order() -> None:
    names = [Path("Ete.mkv"), Path("Eté.mkv"), Path("Été.mkv")]
    assert natural_order(names) == natural_order(names[::-1]) == names


def test_natural_order_reads_only_decimal_digits_as_numbers() -> None:
    names = [Path("Film 2²3.mkv"), Path("Film 10.mkv")]  # "²" is no digit for int()
    assert natural_order(names[::-1]) == names


def test_chapters_needed_by_the_menus() -> None:
    project = build_template("concert")
    assert chapters_needed(project, project.titles[0].id) == 10
    assert chapters_needed(build_template("series"), build_template("series").titles[0].id) == 0


def test_even_chapters_start_at_zero() -> None:
    chapters = even_chapters(60_000, 4)
    assert [chapter.time_ms for chapter in chapters] == [0, 15_000, 30_000, 45_000]
    assert [chapter.name for chapter in chapters] == [f"Chapitre {n}" for n in range(1, 5)]


class TestVideoFields:
    def test_the_title_keeps_its_name_and_takes_the_tracks_of_the_video(self) -> None:
        project = build_template("memories")
        title = project.titles[0]
        fields = video_fields(project, title, analysis("plage.mkv"))
        assert "name" not in fields and "end_action" not in fields
        assert fields["source_path"] == Path("plage.mkv")
        assert [track.stream_index for track in fields["audio_tracks"]] == [1]

    def test_a_video_without_chapters_gets_one_per_chapter_button(self) -> None:
        project = build_template("movie")
        film = project.titles[0]
        assign(project, film, analysis("film.mkv", duration_ms=600_000))
        assert [chapter.time_ms for chapter in film.chapters] == [
            0,
            100_000,
            200_000,
            300_000,
            400_000,
            500_000,
        ]

    def test_the_chapters_of_the_video_are_never_replaced(self) -> None:
        project = build_template("movie")
        film = project.titles[0]
        assign(project, film, analysis("film.mkv", chapters=3))
        assert [chapter.time_ms for chapter in film.chapters] == [0, 60_000, 120_000]

    def test_a_video_too_short_for_the_chapter_buttons_gets_none(self) -> None:
        project = build_template("concert")
        concert = project.titles[0]
        assign(project, concert, analysis("court.mkv", duration_ms=5_000))
        assert concert.chapters == []

    def test_a_failed_analysis_still_gives_the_video(self) -> None:
        project = build_template("memories")
        title = project.titles[0]
        srt = SubtitleTrack(path=Path("sous-titres.srt"), language="fre")
        title.subtitle_tracks = [srt]
        fields = video_fields(project, title, Analysis(Path("abime.mkv"), error="illisible"))
        assert fields["source_path"] == Path("abime.mkv") and fields["media"] is None
        assert fields["audio_tracks"] == [] and fields["subtitle_tracks"] == [srt]


class TestRemoval:
    def test_nothing_to_remove_once_every_slot_is_filled(self) -> None:
        project = build_template("movie")
        assign(project, project.titles[0], analysis("film.mkv"))
        removal = plan_slot_removal(project)
        assert removal.titles == [] and removal.buttons == {} and removal.button_count == 0

    def test_the_last_episode_kept_goes_back_to_the_menu(self) -> None:
        project = build_template("series")
        for number, title in enumerate(project.titles[:4], 1):
            assign(project, title, analysis(f"e{number}.mkv"))
        removal = plan_slot_removal(project)
        episodes = project.titles
        assert removal.titles == [episodes[4].id, episodes[5].id]
        menu = project.menus[0]
        assert [menu.get_button(b).label for b in removal.buttons[menu.id]] == [  # type: ignore[union-attr]
            "Épisode 5",
            "Épisode 6",
        ]
        assert removal.end_actions == {episodes[3].id: Action(kind=ActionKind.JUMP_MENU)}
        assert removal.first_play is None

    def test_a_chain_goes_on_with_the_next_title_kept(self) -> None:
        project = build_template("series")
        episodes = project.titles
        for title in (episodes[0], episodes[3]):
            assign(project, title, analysis("e.mkv"))
        removal = plan_slot_removal(project)
        assert removal.end_actions[episodes[0].id] == Action(
            kind=ActionKind.JUMP_TITLE, title_id=episodes[3].id
        )

    def test_a_disc_that_started_a_removed_title_starts_on_the_menu(self) -> None:
        removal = plan_slot_removal(build_template("direct-play"))
        assert removal.first_play == Action(kind=ActionKind.JUMP_MENU)
        assert removal.button_count == 7  # "Play" and the six chapters

    def test_a_start_that_goes_on_with_a_title_kept_follows_it(self) -> None:
        project = Project.new()
        intro = Title(name="Intro")
        film = Title(name="Film", source_path=Path("film.mkv"))
        intro.end_action = Action(kind=ActionKind.JUMP_TITLE, title_id=film.id)
        project.titles = [intro, film]
        project.first_play = Action(kind=ActionKind.JUMP_TITLE, title_id=intro.id)
        removal = plan_slot_removal(project)
        assert removal.first_play == Action(kind=ActionKind.JUMP_TITLE, title_id=film.id)

    @pytest.mark.parametrize("goes_on_to", ["a menu", "a chapter"])
    def test_a_start_that_goes_on_to_a_menu_or_a_chapter_goes_there(self, goes_on_to: str) -> None:
        """A menu and a chapter lead somewhere, as a title does: the disc starts there, not on
        the main menu that a start without destination becomes.
        """
        project = Project.new()
        chapters = Menu(name="Chapitres")
        project.add_menu(chapters)
        film = Title(name="Film", source_path=Path("film.mkv"))
        end = {
            "a menu": Action(kind=ActionKind.JUMP_MENU, menu_id=chapters.id),
            "a chapter": Action(kind=ActionKind.PLAY_CHAPTER, title_id=film.id, chapter_number=2),
        }[goes_on_to]
        intro = Title(name="Intro", end_action=end)
        project.titles = [intro, film]
        project.first_play = Action(kind=ActionKind.JUMP_TITLE, title_id=intro.id)
        assert plan_slot_removal(project).first_play == end

    @pytest.mark.parametrize(
        "end",
        [
            Action(kind=ActionKind.NONE),
            Action(kind=ActionKind.SET_AUDIO, stream_number=2),
            Action(kind=ActionKind.SET_SUBTITLE, stream_number=1),
        ],
        ids=["stop", "audio", "subtitles"],
    )
    def test_a_start_left_without_destination_goes_to_the_menu(self, end: Action) -> None:
        """The plan makes a stop of them, which bdmvkit writes as a jump to the first title."""
        project = Project.new()
        intro = Title(name="Intro", end_action=end)
        project.titles = [intro, Title(name="Film", source_path=Path("film.mkv"))]
        project.first_play = Action(kind=ActionKind.JUMP_TITLE, title_id=intro.id)
        removal = plan_slot_removal(project)
        assert removal.first_play == Action(kind=ActionKind.JUMP_MENU)
        # the end of a title kept that went on to the removed one is not a start: it stays as is
        project.titles[1].end_action = Action(kind=ActionKind.JUMP_TITLE, title_id=intro.id)
        assert plan_slot_removal(project).end_actions == {project.titles[1].id: end}

    def test_a_start_left_without_destination_goes_to_the_first_title_kept_where_there_is_no_menu(
        self,
    ) -> None:
        """A jump to a menu that does not exist is an error of the project (the check refuses the
        compilation): a disc without a menu starts on its first film, as the stop made it do."""
        project = Project.new()
        project.menus, project.top_menu_id = [], None
        intro = Title(name="Intro", end_action=Action(kind=ActionKind.NONE))
        film = Title(name="Film", source_path=Path("film.mkv"))
        project.titles = [intro, film]
        project.first_play = Action(kind=ActionKind.JUMP_TITLE, title_id=intro.id)
        assert plan_slot_removal(project).first_play == Action(
            kind=ActionKind.JUMP_TITLE, title_id=film.id
        )

    def test_where_there_is_no_menu_and_nothing_is_kept_the_start_is_what_the_plan_made_of_it(
        self,
    ) -> None:
        project = Project.new()
        project.menus, project.top_menu_id = [], None
        intro = Title(name="Intro", end_action=Action(kind=ActionKind.NONE))
        project.titles = [intro]
        project.first_play = Action(kind=ActionKind.JUMP_TITLE, title_id=intro.id)
        assert plan_slot_removal(project).first_play == Action(kind=ActionKind.NONE)

    def test_a_start_that_is_not_a_removed_title_is_left_alone(self) -> None:
        project = Project.new()
        film = Title(name="Film", source_path=Path("film.mkv"))
        project.titles = [Title(name="Vide", end_action=Action(kind=ActionKind.NONE)), film]
        project.first_play = Action(kind=ActionKind.JUMP_TITLE, title_id=film.id)
        assert plan_slot_removal(project).first_play is None
        project.first_play = Action(kind=ActionKind.NONE)  # the user's own choice
        assert plan_slot_removal(project).first_play is None

    def test_a_loop_of_removed_titles_ends_on_the_menu(self) -> None:
        project = Project.new()
        kept = Title(name="Gardé", source_path=Path("a.mkv"))
        first, second = Title(name="1"), Title(name="2")
        kept.end_action = Action(kind=ActionKind.JUMP_TITLE, title_id=first.id)
        first.end_action = Action(kind=ActionKind.JUMP_TITLE, title_id=second.id)
        second.end_action = Action(kind=ActionKind.JUMP_TITLE, title_id=first.id)
        project.titles = [kept, first, second]
        removal = plan_slot_removal(project)
        assert removal.end_actions == {kept.id: Action(kind=ActionKind.JUMP_MENU)}

    def test_a_thumbnail_taken_from_a_removed_title_is_dropped(self) -> None:
        project = Project.new()
        kept = Title(name="Gardé", source_path=Path("a.mkv"))
        empty = Title(name="Vide")
        button = Button(
            rect=Rect(100, 100, 300, 100),
            label="Gardé",
            actions=[Action(kind=ActionKind.JUMP_TITLE, title_id=kept.id)],
            thumbnail_title_id=empty.id,
        )
        menu: Menu = project.menus[0]
        menu.elements = [button]
        project.titles = [kept, empty]
        removal = plan_slot_removal(project)
        assert removal.buttons == {} and removal.thumbnails == [(menu.id, button.id)]
