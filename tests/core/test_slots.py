"""Video slots: filling them keeps the menus as they are; removing the empty ones cleans up."""

from __future__ import annotations

import itertools
import unicodedata
from pathlib import Path

import pytest

from bdstyler.core.media_import import Analysis
from bdstyler.core.slots import (
    chapters_needed,
    empty_slots,
    even_chapters,
    is_slot,
    moments_following,
    natural_order,
    new_slot,
    picture_following_actions,
    plan_slot_removal,
    set_moments,
    thumbnail_moments,
    video_fields,
)
from bdstyler.core.standard_popup import popups_follow, standard_popup
from bdstyler.core.templates import build_template
from bdstyler.models import (
    FPS_23_976,
    Action,
    ActionKind,
    AudioStreamInfo,
    Button,
    Chapter,
    MediaInfo,
    Menu,
    Project,
    Rect,
    SourceChapter,
    SubtitleTrack,
    TextElement,
    Title,
    VideoStreamInfo,
)

from .popup_support import popup_on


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


def link(name: str, menu_id: str | None) -> Button:
    """A button that shows a menu (``None``: the main one), its name for identifier."""
    return Button(id=name, label=name, actions=[Action(kind=ActionKind.JUMP_MENU, menu_id=menu_id)])


def plays(name: str, title: Title) -> Button:
    """A button that plays a video, its name for identifier."""
    return Button(id=name, actions=[Action(kind=ActionKind.JUMP_TITLE, title_id=title.id)])


def popup_of(title: Title, **actions: Action) -> Menu:
    """The pop-up menu that ``title`` gets: a button for each action, its name for identifier."""
    title.popup = Menu(
        elements=[
            Button(id=name, label=name, rect=Rect(100, 100 * row, 300, 90), actions=[action])
            for row, (name, action) in enumerate(actions.items())
        ]
    )
    return title.popup


def chained(project: Project) -> Project:
    """``project`` whose titles play one after the other by their end actions."""
    for title, following in itertools.pairwise(project.titles):
        title.end_action = Action(kind=ActionKind.JUMP_TITLE, title_id=following.id)
    return project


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


def test_a_new_slot_is_named_after_its_place_in_the_list() -> None:
    project = build_template("movie-bonuses")
    slot = new_slot(project)
    assert (slot.name, is_slot(slot)) == ("Vidéo 5", True)
    assert slot.id not in {title.id for title in project.titles}
    assert slot.end_action.kind is ActionKind.JUMP_MENU  # as every new title
    assert len(project.titles) == 4  # not added: the caller does it, so that it can be undone


def test_a_new_slot_does_not_take_the_name_of_another_title() -> None:
    project = Project(titles=[Title(name="Vidéo 3"), Title(name=" Vidéo  4 ")])
    assert new_slot(project).name == "Vidéo 5"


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


def test_chapters_needed_by_the_menus() -> None:
    project = build_template("concert")
    assert chapters_needed(project, project.titles[0].id) == 10
    assert chapters_needed(build_template("series"), build_template("series").titles[0].id) == 0


def test_chapters_needed_by_the_popup_menus_too() -> None:
    """That of the title, and that of another one: both lead to its chapters."""
    project = build_template("series")
    first, second, third, *_ = project.titles
    popup_of(first, ch4=Action(kind=ActionKind.PLAY_CHAPTER, title_id=first.id, chapter_number=4))
    popup_of(second, ch9=Action(kind=ActionKind.PLAY_CHAPTER, title_id=first.id, chapter_number=9))
    assert [chapters_needed(project, title.id) for title in (first, second, third)] == [9, 0, 0]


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

    def test_a_video_without_chapters_gets_one_per_chapter_button_of_its_popup(self) -> None:
        project = build_template("memories")
        title = project.titles[0]
        chapters = {
            f"ch{number}": Action(
                kind=ActionKind.PLAY_CHAPTER, title_id=title.id, chapter_number=number
            )
            for number in (1, 2, 3)
        }
        popup = popup_of(title, **chapters)
        assign(project, title, analysis("plage.mkv", duration_ms=600_000))
        assert [chapter.time_ms for chapter in title.chapters] == [0, 200_000, 400_000]
        assert title.popup is popup  # as it was: only its owner can make it again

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
        project = chained(build_template("series"))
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
        project = chained(build_template("series"))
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

    def test_the_popup_of_a_title_kept_loses_the_buttons_that_lead_to_a_removed_one(self) -> None:
        project = build_template("series")
        kept, gone = project.titles[0], project.titles[1]
        assign(project, kept, analysis("e1.mkv"))
        popup = popup_of(
            kept,
            suivant=Action(kind=ActionKind.JUMP_TITLE, title_id=gone.id),
            chapitre=Action(kind=ActionKind.PLAY_CHAPTER, title_id=gone.id, chapter_number=2),
            debut=Action(kind=ActionKind.JUMP_TITLE, title_id=kept.id),
            son=Action(kind=ActionKind.SET_AUDIO, stream_number=1),
            menu=Action(kind=ActionKind.JUMP_MENU),
        )
        both = Button(
            id="son-et-suivant",
            actions=[
                Action(kind=ActionKind.SET_AUDIO, stream_number=1),
                Action(kind=ActionKind.JUMP_TITLE, title_id=gone.id),
            ],
        )
        close, thumbnail = Button(id="fermer"), Button(id="vignette", thumbnail_title_id=gone.id)
        popup.elements += [both, close, thumbnail]
        # the menu of a title that goes, goes with it: nothing has to be taken out of it
        lost = popup_of(gone, suivant=Action(kind=ActionKind.JUMP_TITLE, title_id=gone.id))
        lost.elements.append(Button(id="autre", thumbnail_title_id=gone.id))
        removal = plan_slot_removal(project)
        assert set(removal.buttons) == {project.menus[0].id, popup.id}
        assert removal.buttons[popup.id] == ["suivant", "chapitre", "son-et-suivant"]
        assert removal.button_count == 5 + 3  # the 5 episodes of the main menu, and these
        assert removal.thumbnails == [(popup.id, "vignette")]

    def test_a_popup_that_leads_to_no_removed_title_is_left_alone(self) -> None:
        project = build_template("series")
        kept = project.titles[0]
        assign(project, kept, analysis("e1.mkv", chapters=3))
        popup = popup_on(project, kept)
        assert popup.buttons()
        removal = plan_slot_removal(project)
        assert set(removal.buttons) == {project.menus[0].id} and removal.thumbnails == []


class TestMenusLeftWithoutAVideo:
    """A page of videos or of chapters that has none left goes with the buttons that show it."""

    def test_the_chapters_of_the_second_film_of_a_double_feature(self) -> None:
        project = build_template("double-feature")
        assign(project, project.titles[0], analysis("film.mkv", chapters=6))
        removal = plan_slot_removal(project)
        main, _first, second = project.menus
        assert removal.menus == [second.id]
        leading = [b for b in main.buttons() if b.actions[0].menu_id == second.id]
        assert leading and leading[0].id in removal.buttons[main.id]
        assert second.id not in removal.buttons
        assert all(menu != second.id for menu, _ in removal.thumbnails)

    def test_the_buttons_that_led_to_the_slots_are_counted_with_those_of_a_page(self) -> None:
        project = build_template("movie-bonuses")
        with popups_follow(project):  # as the application: the pop-up menu stays standard
            assign(project, project.titles[0], analysis("film.mkv", chapters=6))
        removal = plan_slot_removal(project)
        # the three bonus videos; their page goes with the button that showed it, "Bonus"
        assert removal.menus and removal.led_count == 3 and removal.button_count == 1

    @pytest.mark.parametrize(("count", "pages"), [(3, 1), (6, 1), (7, 2), (12, 2)])
    def test_the_pages_of_the_gallery(self, count: int, pages: int) -> None:
        project = build_template("gallery")
        for title in project.titles[:count]:
            assign(project, title, analysis("video.mkv"))
        removal = plan_slot_removal(project)
        assert len(project.menus) - len(removal.menus) == pages

    def test_a_menu_that_is_the_only_way_to_another_one_stays(self) -> None:
        empty = Title(name="Making of")
        project = Project(titles=[empty])
        main, extras, photos = (Menu(name=name) for name in ("Home", "Extras", "Photos"))
        main.elements = [link("extras", extras.id)]
        extras.elements = [
            link("photos", photos.id),
            link("home", None),
            Button(id="video", actions=[Action(kind=ActionKind.JUMP_TITLE, title_id=empty.id)]),
        ]
        photos.elements = [link("back", extras.id)]
        project.menus = [main, extras, photos]
        removal = plan_slot_removal(project)
        assert removal.menus == []
        assert removal.buttons == {extras.id: ["video"]}
        main.elements.append(link("photos-too", photos.id))  # now the photos have another way
        assert plan_slot_removal(project).menus == []  # their only button leads back to it
        photos.elements.append(link("home-from-photos", None))
        removal = plan_slot_removal(project)
        assert removal.menus == [extras.id]
        assert removal.buttons == {main.id: ["extras"], photos.id: ["back"]}

    def test_a_page_between_two_stays_while_the_next_one_keeps_its_videos(self) -> None:
        empty, kept = Title(name="1"), Title(name="2", source_path=Path("2.mkv"))
        project = Project(titles=[empty, kept])
        first, second, third = (Menu(name=name) for name in ("1", "2", "3"))
        first.elements = [
            link("next", second.id),
            Button(id="video", actions=[Action(kind=ActionKind.JUMP_TITLE, title_id=kept.id)]),
        ]
        second.elements = [
            link("previous", first.id),
            link("next", third.id),
            Button(id="video", actions=[Action(kind=ActionKind.JUMP_TITLE, title_id=empty.id)]),
        ]
        third.elements = [
            link("previous", second.id),
            Button(id="video", actions=[Action(kind=ActionKind.JUMP_TITLE, title_id=kept.id)]),
        ]
        project.menus = [first, second, third]
        assert plan_slot_removal(project).menus == []
        third.elements[-1] = Button(
            id="video", actions=[Action(kind=ActionKind.JUMP_TITLE, title_id=empty.id)]
        )
        assert plan_slot_removal(project).menus == [second.id, third.id]
        first.elements.append(
            Button(id="gone", actions=[Action(kind=ActionKind.JUMP_TITLE, title_id=empty.id)])
        )
        assert plan_slot_removal(project).menus == [second.id, third.id]  # it keeps "video"
        del first.elements[-2]  # the first page without another video: the button to the second
        assert plan_slot_removal(project).menus == [third.id]
        del first.elements[-1]  # without a video at all: the button to the second stays
        assert plan_slot_removal(project).menus == [third.id]

    def test_the_end_of_a_video_behind_the_page_is_no_other_way(self) -> None:
        empty = Title(name="Bonus")
        film, clip = (Title(name=n, source_path=Path(f"{n}.mkv")) for n in ("Film", "Clip"))
        main, extras, behind = (Menu(name=name) for name in ("Home", "Extras", "Behind"))
        main.elements = [plays("film", film), link("extras", extras.id)]
        extras.elements = [plays("bonus", empty), link("behind", behind.id), link("back", None)]
        behind.elements = [plays("clip", clip), link("back", extras.id)]
        clip.end_action = Action(kind=ActionKind.JUMP_MENU, menu_id=behind.id)
        project = Project(titles=[film, empty, clip], menus=[main, extras, behind])
        assert plan_slot_removal(project).menus == []  # the videos behind would be lost
        hidden = link("hidden", behind.id)
        hidden.visible = False
        main.elements.append(hidden)  # not on the disc: no way either
        assert plan_slot_removal(project).menus == []
        hidden.visible = True
        assert plan_slot_removal(project).menus == [extras.id]

    def test_a_page_that_never_had_a_video_stays(self) -> None:
        empty, film = Title(name="Making of"), Title(name="Film", source_path=Path("f.mkv"))
        main, credits, making = (Menu(name=name) for name in ("Home", "Credits", "Making"))
        main.elements = [plays("film", film), link("credits", credits.id)]
        credits.elements = [TextElement(text="Cast"), link("making", making.id), link("back", None)]
        making.elements = [plays("video", empty), link("back", credits.id)]
        project = Project(titles=[film, empty], menus=[main, credits, making])
        removal = plan_slot_removal(project)
        assert removal.menus == [making.id]
        assert removal.buttons == {credits.id: ["making"]}

    def test_a_page_that_would_be_left_without_a_button_keeps_its_link(self) -> None:
        intro = Title(name="Intro", source_path=Path("intro.mkv"))
        film, bonus = Title(name="Film"), Title(name="Bonus")
        main, page, sub = (Menu(name=name) for name in ("Home", "Page", "Sub"))
        main.elements = [link("enter", page.id)]
        page.elements = [plays("film", film), link("more", sub.id)]
        sub.elements = [plays("bonus", bonus), link("back", page.id)]
        project = Project(titles=[intro, film, bonus], menus=[main, page, sub])
        project.first_play = Action(kind=ActionKind.JUMP_TITLE, title_id=intro.id)
        removal = plan_slot_removal(project)
        assert removal.menus == []
        assert removal.buttons == {page.id: ["film"], sub.id: ["bonus"]}

    def test_a_button_that_also_chooses_a_track_stays_and_shows_the_main_menu(self) -> None:
        empty, film = Title(name="Making of"), Title(name="Film", source_path=Path("f.mkv"))
        main, sound, extras = (Menu(name=name) for name in ("Home", "Sound", "Extras"))
        main.elements = [plays("film", film), link("sound", sound.id)]
        track = Action(kind=ActionKind.SET_AUDIO, stream_number=2)
        page = Action(kind=ActionKind.JUMP_MENU, menu_id=extras.id)
        sound.elements = [Button(id="english", actions=[track, page]), link("back", None)]
        extras.elements = [plays("video", empty), link("back", None)]
        project = Project(titles=[film, empty], menus=[main, sound, extras])
        removal = plan_slot_removal(project)
        assert removal.menus == [extras.id]
        assert removal.buttons == {}
        assert removal.actions == {
            (sound.id, "english"): [track, Action(kind=ActionKind.JUMP_MENU)]
        }

    def test_a_disc_makes_only_the_first_jump_of_a_button(self) -> None:
        empty = Title(name="Bonus")
        film, clip = (Title(name=n, source_path=Path(f"{n}.mkv")) for n in ("Film", "Clip"))
        main, gallery, extras = (Menu(name=name) for name in ("Home", "Gallery", "Extras"))
        start = Action(kind=ActionKind.JUMP_TITLE, title_id=clip.id)
        shows = Action(kind=ActionKind.JUMP_MENU, menu_id=extras.id)
        main.elements = [Button(id="clip", actions=[start, shows])]
        extras.elements = [plays("bonus", empty), link("back", None)]
        project = Project(titles=[clip, empty], menus=[main, extras])
        removal = plan_slot_removal(project)
        assert removal.menus == [extras.id]
        assert removal.actions == {(main.id, "clip"): [start]}  # the jump ignored is left out
        # nor is the jump that a disc ignores a way to a page
        behind = Action(kind=ActionKind.JUMP_MENU, menu_id=gallery.id)
        main.elements = [
            Button(
                id="film", actions=[Action(kind=ActionKind.JUMP_TITLE, title_id=film.id), behind]
            ),
            link("extras", extras.id),
        ]
        extras.elements = [plays("bonus", empty), link("gallery", gallery.id)]
        gallery.elements = [link("back", None)]
        project = Project(titles=[film, empty], menus=[main, gallery, extras])
        assert plan_slot_removal(project).menus == []

    def test_the_videos_of_a_standard_pop_up_menu_are_ways(self) -> None:
        empty = Title(name="Bonus")
        film, clip = (Title(name=n, source_path=Path(f"{n}.mkv")) for n in ("Film", "Clip"))
        main, gallery, extras = (Menu(name=name) for name in ("Home", "Gallery", "Extras"))
        main.elements = [plays("film", film)]
        extras.elements = [plays("bonus", empty), link("gallery", gallery.id)]
        gallery.elements = [link("back", None)]
        clip.end_action = Action(kind=ActionKind.JUMP_MENU, menu_id=extras.id)
        project = Project(titles=[film, clip, empty], menus=[main, gallery, extras])
        film.popup = standard_popup(project, film)
        assert clip.id in {
            action.title_id for button in film.popup.buttons() for action in button.actions
        }
        removal = plan_slot_removal(project)
        assert removal.menus == []  # the gallery is reached through the clip and its page only

    def test_of_the_pages_shown_the_one_with_a_button_is_kept(self) -> None:
        first, second, film = Title(name="1"), Title(name="2"), Title(name="Film")
        film.source_path = Path("film.mkv")
        main, empty, other = (Menu(name=name) for name in ("Home", "Empty", "Other"))
        main.elements = [link("empty", empty.id), link("other", other.id)]
        empty.elements = [plays("video", first)]
        other.elements = [plays("video", second), link("back", None)]
        project = Project(titles=[film, first, second], menus=[main, empty, other])
        project.first_play = Action(kind=ActionKind.JUMP_TITLE, title_id=film.id)
        removal = plan_slot_removal(project)
        assert removal.menus == [empty.id]
        assert removal.buttons == {main.id: ["empty"], other.id: ["video"]}


class TestThumbnailMoments:
    """Where the buttons of a template take their picture once their video is chosen."""

    def moments(self, project: Project, title: Title, found: Analysis) -> dict[str, int]:
        fields = video_fields(project, title, found)
        return {
            project.get_menu(menu).get_button(button).label: time  # type: ignore[union-attr]
            for menu, button, time in thumbnail_moments(project, title, fields)
        }

    def test_a_chapter_button_takes_it_after_the_start_of_its_chapter(self) -> None:
        project = build_template("movie")
        found = self.moments(project, project.titles[0], analysis("film.mkv", chapters=6))
        assert found == {f"Chapitre {n}": (n - 1) * 60_000 + 1000 for n in range(1, 7)}

    def test_a_whole_video_takes_it_a_tenth_of_the_way_through(self) -> None:
        project = build_template("baby")
        first = project.titles[0]
        found = self.moments(project, first, analysis("a.mkv"))
        assert list(found.values()) == [60_000]

    def test_a_very_short_chapter_is_not_left_behind(self) -> None:
        project = build_template("movie")
        path = Path("film.mkv")
        media = video(path, duration_ms=9_000)
        media.chapters = [SourceChapter(time_ms=n * 1_200) for n in range(6)]
        found = self.moments(project, project.titles[0], Analysis(path, media))
        assert found["Chapitre 1"] == 600 and found["Chapitre 5"] == 5_400

    def test_a_moment_that_was_chosen_stays(self) -> None:
        project = build_template("movie")
        title = project.titles[0]
        cards = [b for m in project.menus for b in m.buttons() if b.thumbnail_title_id]
        cards[2].thumbnail_time_ms = 5_000
        found = self.moments(project, title, analysis("film.mkv", chapters=6))
        assert cards[2].label not in found and len(found) == len(cards) - 1

    def test_nothing_without_a_known_duration_or_for_a_video_like_the_one_before(self) -> None:
        project = build_template("movie")
        title = project.titles[0]
        failed = Analysis(Path("film.mkv"), None)
        assert self.moments(project, title, failed) == {}
        found = video_fields(project, title, analysis("film.mkv", chapters=6))
        set_moments(project, thumbnail_moments(project, title, found))
        assign(project, title, analysis("film.mkv", chapters=6))
        assert self.moments(project, title, analysis("other.mkv", chapters=6)) == {}

    def cards(self, project: Project, title: Title, found: Analysis) -> dict[str, Button]:
        """The cards of the movie template by label, their pictures taken once it has ``found``."""
        set_moments(project, thumbnail_moments(project, title, video_fields(project, title, found)))
        assign(project, title, found)
        return {b.label: b for m in project.menus for b in m.buttons() if b.thumbnail_title_id}

    def followed(self, project: Project, title: Title, **fields: object) -> dict[str, int]:
        return {
            project.get_menu(menu).get_button(button).label: time  # type: ignore[union-attr]
            for menu, button, time in moments_following(project, title, fields)
        }

    def test_they_follow_the_chapters_but_for_the_chosen_ones(self) -> None:
        project = build_template("movie")
        title = project.titles[0]
        cards = self.cards(project, title, analysis("film.mkv", chapters=6))
        cards["Chapitre 4"].thumbnail_time_ms = 77_000  # chosen by hand
        chapters = [Chapter(time_ms=n * 30_000) for n in range(6)]
        assert self.followed(project, title, chapters=chapters) == {
            "Chapitre 2": 31_000,
            "Chapitre 3": 61_000,
            "Chapitre 5": 121_000,
            "Chapitre 6": 151_000,
        }
        assert self.followed(project, title, name="Film") == {}

    def test_after_a_failed_analysis_the_next_video_gives_them(self) -> None:
        project = build_template("movie")
        title = project.titles[0]
        assign(project, title, Analysis(Path("x.mkv"), None))  # no longer a slot, not known
        cards = self.cards(project, title, analysis("film.mkv", chapters=6))
        assert [card.thumbnail_time_ms for card in cards.values()] == [
            n * 60_000 + 1000 for n in range(6)
        ]
        cards["Chapitre 4"].thumbnail_time_ms = 77_000  # chosen by hand
        failed = Analysis(Path("b.mkv"), None)
        cards = self.cards(project, title, failed)  # the moments made for the film are given back
        assert [card.thumbnail_time_ms for card in cards.values()] == [0, 0, 0, 77_000, 0, 0]
        cards = self.cards(project, title, analysis("c.mkv", duration_ms=420_000, chapters=6))
        assert [card.thumbnail_time_ms for card in cards.values()] == [
            1000,
            61_000,
            121_000,
            77_000,
            241_000,
            301_000,
        ]

    def test_a_card_given_another_chapter_or_video_takes_its_picture(self) -> None:
        project = build_template("movie")
        title = project.titles[0]
        other = Title(name="Bonus")
        project.titles.append(other)
        cards = self.cards(project, title, analysis("film.mkv", chapters=6))
        assign(project, other, analysis("bonus.mkv", duration_ms=300_000))
        card = cards["Chapitre 2"]
        fifth = Action(kind=ActionKind.PLAY_CHAPTER, title_id=title.id, chapter_number=5)
        assert picture_following_actions(project, card, [fifth]) == {"thumbnail_time_ms": 241_000}
        bonus = Action(kind=ActionKind.JUMP_TITLE, title_id=other.id)
        assert picture_following_actions(project, card, [bonus]) == {
            "thumbnail_title_id": other.id,
            "thumbnail_time_ms": 30_000,
        }
        card.thumbnail_title_id = other.id  # a picture of another video than the one played
        card.thumbnail_time_ms = 30_000
        assert picture_following_actions(project, card, [fifth]) == {}
        card.thumbnail_title_id, card.thumbnail_time_ms = title.id, 12_345  # chosen by hand
        assert picture_following_actions(project, card, [fifth]) == {}

    def test_a_card_that_played_nothing_takes_the_picture_of_the_video_it_is_given(self) -> None:
        project = build_template("movie")
        title = project.titles[0]
        other = Title(name="Bonus")
        project.titles.append(other)
        cards = self.cards(project, title, analysis("film.mkv", chapters=6))
        assign(project, other, analysis("bonus.mkv", duration_ms=300_000))
        card = cards["Chapitre 2"]
        link = [Action(kind=ActionKind.JUMP_MENU)]
        for field, value in picture_following_actions(project, card, link).items():
            setattr(card, field, value)
        card.actions = link
        assert (card.thumbnail_title_id, card.thumbnail_time_ms) == (title.id, 60_000)
        bonus = [Action(kind=ActionKind.JUMP_TITLE, title_id=other.id)]
        assert picture_following_actions(project, card, bonus) == {
            "thumbnail_title_id": other.id,
            "thumbnail_time_ms": 30_000,
        }

    def test_the_picture_of_a_deleted_video_gives_way_to_that_of_the_one_given(self) -> None:
        project = build_template("movie")
        title = project.titles[0]
        other = Title(name="Bonus")
        project.titles.append(other)
        cards = self.cards(project, title, analysis("film.mkv", chapters=6))
        assign(project, other, analysis("bonus.mkv", duration_ms=300_000))
        project.titles.remove(title)
        card = cards["Chapitre 2"]
        bonus = [Action(kind=ActionKind.JUMP_TITLE, title_id=other.id)]
        assert picture_following_actions(project, card, bonus) == {
            "thumbnail_title_id": other.id,
            "thumbnail_time_ms": 30_000,
        }
        assert picture_following_actions(project, card, [Action(kind=ActionKind.JUMP_MENU)]) == {}

    def test_a_video_analyzed_again_shorter_keeps_them_within_it(self) -> None:
        project = build_template("movie")
        title = project.titles[0]
        cards = self.cards(project, title, analysis("film.mkv", chapters=6))
        cards["Chapitre 4"].thumbnail_time_ms = 500_000  # chosen, past the end of 400 s
        shorter = video(Path("film.mkv"), duration_ms=400_000)
        assert self.followed(project, title, media=shorter) == {"Chapitre 4": 181_000}

    def test_a_video_whose_duration_becomes_known_gives_them(self) -> None:
        project = build_template("movie")
        title = project.titles[0]
        assign(project, title, Analysis(Path("film.mkv"), None))  # its analysis failed
        found = video(Path("film.mkv"), chapters=6)
        chapters = [Chapter(time_ms=n * 60_000) for n in range(6)]
        assert self.followed(project, title, media=found, chapters=chapters) == {
            f"Chapitre {n}": (n - 1) * 60_000 + 1000 for n in range(1, 7)
        }

    def test_a_moment_past_the_end_of_another_video_is_given_again(self) -> None:
        project = build_template("movie")
        title = project.titles[0]
        assign(project, title, analysis("film.mkv", chapters=6))
        card = next(b for m in project.menus for b in m.buttons() if b.thumbnail_title_id)
        card.thumbnail_time_ms = 400_000  # chosen, but past the end of a video of 5 minutes
        found = self.moments(project, title, analysis("short.mkv", duration_ms=300_000))
        assert found[card.label] < 300_000

    def test_another_video_gives_again_the_moments_made_for_the_first(self) -> None:
        project = build_template("movie")
        title = project.titles[0]
        first = video_fields(project, title, analysis("a.mkv", chapters=6))
        set_moments(project, thumbnail_moments(project, title, first))
        assign(project, title, analysis("a.mkv", chapters=6))
        cards = {b.label: b for m in project.menus for b in m.buttons() if b.thumbnail_title_id}
        cards["Chapitre 4"].thumbnail_time_ms = 77_000  # chosen by hand
        found = self.moments(project, title, analysis("b.mkv", duration_ms=120_000, chapters=2))
        # the first two chapters of both videos start at the same times
        assert found == {f"Chapitre {n}": 12_000 for n in (3, 5, 6)}
