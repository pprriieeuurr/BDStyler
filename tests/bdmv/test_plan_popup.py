"""The pop-up menu of a title in the plan of the disc: what goes onto it, where its buttons lead,
what they choose, and what is said of what will not be as asked.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path

import pytest

from bdstyler.bdmv.plan import (
    STOP,
    ButtonPlan,
    Destination,
    DiscPlan,
    MenuPlan,
    PlanError,
    compile_project,
    plan_from_json,
    plan_to_json,
)
from bdstyler.core.video_format import apply_video_format
from bdstyler.models import (
    FPS_23_976,
    Action,
    ActionKind,
    AudioStreamInfo,
    Background,
    BackgroundKind,
    Button,
    Chapter,
    EncodingMode,
    Issue,
    MediaInfo,
    Menu,
    MenuMusic,
    Navigation,
    Project,
    Rect,
    Severity,
    ShapeElement,
    SubtitleStreamInfo,
    SubtitleTrack,
    TextElement,
    Title,
    TrackSelection,
    VideoFormat,
    VideoStreamInfo,
)


# --------------------------------------------------------------------------- #
# Titles and their menus
# --------------------------------------------------------------------------- #
def sound(number: int | None) -> Action:
    return Action(kind=ActionKind.SET_AUDIO, stream_number=number)


def text(number: int | None) -> Action:
    return Action(kind=ActionKind.SET_SUBTITLE, stream_number=number)


def chapter(title: Title, number: int) -> Action:
    return Action(kind=ActionKind.PLAY_CHAPTER, title_id=title.id, chapter_number=number)


def film(
    name: str = "Film",
    *,
    sounds: Sequence[str] = ("fra",),
    texts: Sequence[str] = (),
    chapters: Sequence[int] = (0, 60_000, 120_000),
    size: tuple[int, int] = (1920, 1080),
) -> Title:
    """An analysed title with a sound track and a subtitle track of each of these languages."""
    width, height = size
    return Title(
        name=name,
        source_path=Path(f"{name}.mkv"),
        chapters=[Chapter(time_ms=time) for time in chapters],
        media=MediaInfo(
            path=Path(f"{name}.mkv"),
            duration_ms=600_000,
            video=VideoStreamInfo(
                codec="h264",
                profile="High",
                level="4.1",
                pixel_format="yuv420p",
                width=width,
                height=height,
                frame_rate=FPS_23_976,
                average_frame_rate=FPS_23_976,
                display_aspect_ratio="16:9",
            ),
            audio=[
                AudioStreamInfo(index=1 + k, codec="ac3", channels=2, language=language)
                for k, language in enumerate(sounds)
            ],
            subtitles=[
                SubtitleStreamInfo(index=20 + k, codec="hdmv_pgs_subtitle", language=language)
                for k, language in enumerate(texts)
            ],
        ),
        audio_tracks=[
            TrackSelection(stream_index=1 + k, language=language)
            for k, language in enumerate(sounds)
        ],
        subtitle_tracks=[
            SubtitleTrack(stream_index=20 + k, language=language)
            for k, language in enumerate(texts)
        ],
    )


def popup_of(title: Title, *buttons: tuple[str, Sequence[Action]]) -> Menu:
    """Gives ``title`` a pop-up menu of these buttons, one after the other, and returns it. The
    name of a button is its identifier and its label."""
    names = [name for name, _ in buttons]
    title.popup = Menu(
        elements=[
            ShapeElement(rect=Rect(100, 800, 1700, 200)),
            *(
                Button(
                    id=name,
                    label=name,
                    rect=Rect(120 + 20 * place, 850, 12, 40),
                    actions=list(actions),
                    navigation=Navigation(
                        left=names[place - 1] if place else None,
                        right=names[place + 1] if place + 1 < len(names) else None,
                    ),
                )
                for place, (name, actions) in enumerate(buttons)
            ),
        ]
    )
    return title.popup


def project_of(*titles: Title, menu: bool = True) -> Project:
    """A project of these titles, with a main menu that plays the first one, or without a menu."""
    project = Project.new("Disque") if menu else Project(name="Disque")
    for title in titles:
        project.add_title(title)
    if menu:
        play = Action(kind=ActionKind.JUMP_TITLE, title_id=titles[0].id)
        project.menus[0].elements.append(
            Button(id="play", label="Lire", rect=Rect(200, 200, 300, 80), actions=[play])
        )
    else:
        project.first_play = Action(kind=ActionKind.JUMP_TITLE, title_id=titles[0].id)
        for title in titles:
            title.end_action = Action(kind=ActionKind.NONE)
    return project


def planned(project: Project, title: int = 1) -> MenuPlan:
    popup = compile_project(project).titles[title - 1].popup
    assert popup is not None
    return popup


def named(menu: MenuPlan, name: str) -> ButtonPlan:
    (found,) = [button for button in menu.buttons if button.id == name]
    return found


def said(plan: DiscPlan, menu: Menu) -> list[Issue]:
    """What the plan says of a menu, but for what it says of every pop-up menu."""
    return [
        issue
        for issue in plan.warnings
        if issue.menu_id == menu.id and issue.code != "popup.experimental"
    ]


# --------------------------------------------------------------------------- #
# Its place
# --------------------------------------------------------------------------- #
class TestItsPlace:
    def test_it_belongs_to_its_title_and_is_no_menu_of_the_disc(self) -> None:
        """The titles of the disc are the movies, then the menus: a pop-up menu that would be
        counted among them would move the numbers of all that follow."""
        title = film()
        menu = popup_of(title, ("Fermer", ()))
        plan = compile_project(project_of(title))
        assert [each.name for each in plan.menus] == ["Menu principal"]
        assert plan.menu_title_number(1) == 2
        popup = plan.titles[0].popup
        assert popup is not None and popup.source_id == menu.id

    def test_its_pictures_have_names_of_their_own(self) -> None:
        one, two = film("Un"), film("Deux")
        popup_of(one, ("Fermer", ()))
        popup_of(two, ("Fermer", ()), ("Aussi", ()))
        plan = compile_project(project_of(one, two))
        names = [
            name
            for menu in [*plan.menus, *(title.popup for title in plan.titles)]
            if menu is not None
            for name in (
                menu.background,
                *(
                    picture
                    for button in menu.buttons
                    for picture in (
                        button.images.normal,
                        button.images.selected,
                        button.images.activated,
                    )
                ),
            )
        ]
        assert len(names) == len(set(names)) == 3 + 4 * 3
        assert names[-7:] == [
            "popups/p2/background.png",
            "popups/p2/button01_normal.png",
            "popups/p2/button01_selected.png",
            "popups/p2/button01_activated.png",
            "popups/p2/button02_normal.png",
            "popups/p2/button02_selected.png",
            "popups/p2/button02_activated.png",
        ]

    def test_it_is_called_by_its_title(self) -> None:
        """Its own name is that of every pop-up menu: it says nothing of which one it is."""
        title = film("Le grand bain")
        popup_of(title, ("Fermer", ())).name = "Menu pop-up"
        assert planned(project_of(title)).name == "Menu pop-up de « Le grand bain »"

    @pytest.mark.parametrize("video_format", list(VideoFormat))
    def test_it_has_the_size_of_the_disc(self, video_format: VideoFormat) -> None:
        title = film()
        popup_of(title, ("Fermer", ()))
        project = project_of(title)
        apply_video_format(project, video_format)
        popup = planned(project)
        assert (popup.width, popup.height) == video_format.size
        assert popup.buttons[0].rect.bottom < video_format.size[1]

    def test_a_disc_without_a_menu_may_have_one(self) -> None:
        """Its only menu: nothing leads to it, and the disc still starts with its movie."""
        title = film()
        popup_of(title, ("Scène 2", [chapter(title, 2)]))
        plan = compile_project(project_of(title, menu=False))
        assert plan.menus == () and plan.top_menu is None
        assert (plan.first_play, plan.titles[0].end) == (Destination.to_title(1), STOP)
        assert plan.titles[0].popup is not None

    def test_the_title_that_has_none_has_none(self) -> None:
        one, two = film("Un"), film("Deux")
        popup_of(two, ("Fermer", ()))
        plan = compile_project(project_of(one, two))
        assert plan.titles[0].popup is None
        popup = plan.titles[1].popup
        assert popup is not None and (popup.number, popup.slug) == (2, "p2")

    def test_it_is_read_back_from_the_plan_file(self) -> None:
        title = film(sounds=("fra", "eng"), texts=("fra",))
        popup_of(title, ("a", [sound(2)]), ("b", [text(None)]), ("c", [chapter(title, 3)]))
        plan = compile_project(project_of(title))
        assert plan_from_json(plan_to_json(plan)) == plan

    def test_a_plan_file_that_predates_it_is_that_of_a_disc_without_one(self) -> None:
        title = film()
        popup_of(title, ("Fermer", ()))
        data = json.loads(plan_to_json(compile_project(project_of(title))))
        for each in data["titles"]:
            del each["popup"]
        assert plan_from_json(json.dumps(data)).titles[0].popup is None


# --------------------------------------------------------------------------- #
# Its buttons
# --------------------------------------------------------------------------- #
class TestItsButtons:
    def test_what_they_lead_to_and_choose(self) -> None:
        one, two = film("Un", sounds=("fra", "eng"), texts=("fra", "eng")), film("Deux")
        project = project_of(one, two)
        popup_of(
            one,
            ("son", [sound(2)]),
            ("texte", [text(2)]),
            ("aucun", [text(None)]),
            ("scène", [chapter(one, 3)]),
            ("début", [Action(kind=ActionKind.JUMP_TITLE, title_id=one.id)]),
            ("suite", [Action(kind=ActionKind.JUMP_TITLE, title_id=two.id)]),
            ("sa scène", [chapter(two, 2)]),
            ("menu", [Action(kind=ActionKind.JUMP_MENU)]),
            ("ce menu", [Action(kind=ActionKind.JUMP_MENU, menu_id=project.menus[0].id)]),
            ("fermer", []),
            ("rien", [Action()]),
        )
        popup = planned(project)
        assert {b.id: (b.audio, b.subtitle, b.jump) for b in popup.buttons} == {
            "son": (2, None, None),
            "texte": (None, 2, None),
            "aucun": (None, 0, None),
            "scène": (None, None, Destination.to_chapter(1, 3)),
            "début": (None, None, Destination.to_title(1)),
            "suite": (None, None, Destination.to_title(2)),
            "sa scène": (None, None, Destination.to_chapter(2, 2)),
            "menu": (None, None, Destination.to_menu(1)),
            "ce menu": (None, None, Destination.to_menu(1)),
            "fermer": (None, None, None),
            "rien": (None, None, None),
        }

    def test_several_actions_whatever_their_order(self) -> None:
        title = film(sounds=("fra", "eng"), texts=("fra", "eng"))
        popup_of(
            title,
            ("a", [chapter(title, 2), text(1), sound(2)]),
            ("b", [sound(1), chapter(title, 2), text(None)]),
        )
        popup = planned(project_of(title))
        seen = [(b.audio, b.subtitle, b.jump) for b in popup.buttons]
        there = Destination.to_chapter(1, 2)
        assert seen == [(2, 1, there), (1, 0, there)]

    def test_a_chapter_is_counted_from_the_one_that_the_disc_adds(self) -> None:
        """A disc always has a chapter at the start of a movie: with one more than the project,
        its chapters have the numbers that follow theirs."""
        title = film(chapters=(30_000, 60_000))
        popup_of(title, ("1", [chapter(title, 1)]), ("2", [chapter(title, 2)]))
        plan = compile_project(project_of(title))
        assert plan.titles[0].chapters == (0.0, 30.0, 60.0)
        popup = plan.titles[0].popup
        assert popup is not None
        assert [button.jump for button in popup.buttons] == [
            Destination.to_chapter(1, 2),
            Destination.to_chapter(1, 3),
        ]

    def test_sixty_chapters(self) -> None:
        title = film(chapters=[5_000 * k for k in range(60)])
        popup_of(title, *((str(k), [chapter(title, k)]) for k in range(1, 61)))
        popup = planned(project_of(title))
        assert [button.jump for button in popup.buttons] == [
            Destination.to_chapter(1, k) for k in range(1, 61)
        ]
        assert popup.buttons[-1].images.normal == "popups/p1/button60_normal.png"

    def test_the_one_selected_first_and_the_arrows(self) -> None:
        title = film()
        menu = popup_of(title, ("a", ()), ("b", ()), ("c", ()))
        project = project_of(title)
        assert planned(project).default_button == "a"
        menu.default_button_id = "c"
        popup = planned(project)
        assert popup.default_button == "c"
        around = named(popup, "b").neighbors
        assert (around.left, around.right, around.up, around.down) == ("a", "c", None, None)

    def test_a_hidden_button_is_not_there(self) -> None:
        title = film()
        menu = popup_of(title, ("a", ()), ("b", [chapter(title, 2)]), ("c", ()))
        menu.default_button_id = "a"
        hidden = menu.get_button("a")
        assert hidden is not None
        hidden.visible = False
        plan = compile_project(project_of(title))
        popup = plan.titles[0].popup
        assert popup is not None
        assert [button.id for button in popup.buttons] == ["b", "c"]
        assert popup.default_button == "b"
        assert named(popup, "b").neighbors.left is None
        assert named(popup, "b").images.normal == "popups/p1/button01_normal.png"
        (note,) = said(plan, menu)
        assert (note.code, note.element_id, note.title_id) == (
            "button.hidden_skipped",
            "a",
            title.id,
        )
        assert note.message == (
            "Menu pop-up de « Film » — Bouton « a » masqué : il n'est ni gravé ni sélectionnable."
        )


# --------------------------------------------------------------------------- #
# What is said of it
# --------------------------------------------------------------------------- #
class TestWhatIsSaid:
    def test_nothing_of_a_disc_without_one(self) -> None:
        plan = compile_project(project_of(film()))
        assert not [issue for issue in plan.warnings if issue.code.startswith("popup.")]

    def test_it_is_experimental_and_said_once(self) -> None:
        one, two, three = film("Un"), film("Deux"), film("Trois")
        menu = popup_of(two, ("Fermer", ()))
        popup_of(three, ("Fermer", ()))
        plan = compile_project(project_of(one, two, three))
        (note,) = [issue for issue in plan.warnings if issue.code.startswith("popup.")]
        assert note.code == "popup.experimental" and note.severity is Severity.WARNING
        assert (note.menu_id, note.title_id) == (menu.id, two.id)  # the first one

    @pytest.mark.parametrize("hidden", [False, True], ids=["empty", "hidden buttons"])
    def test_without_a_button_the_title_has_none(self, hidden: bool) -> None:
        """The format has no page without a button. A menu of the disc without one stops the
        making of the disc; here the movie plays all the same, and the key does nothing."""
        title = film()
        menu = popup_of(title, *([("a", ()), ("b", ())] if hidden else []))
        for button in menu.buttons():
            button.visible = False
        plan = compile_project(project_of(title))
        assert plan.titles[0].popup is None
        *skipped, note = [issue for issue in plan.warnings if issue.menu_id == menu.id]
        assert [issue.code for issue in skipped] == ["button.hidden_skipped"] * (2 * hidden)
        assert (note.code, note.severity) == ("popup.no_buttons", Severity.WARNING)
        assert (note.title_id, note.element_id) == (title.id, None)
        assert note.message.startswith("Menu pop-up de « Film » : ")

    @pytest.mark.parametrize(
        ("background", "music", "said_of_it"),
        [
            (Background(), None, False),
            (Background(color="#FF0000FF"), None, False),
            (Background(kind=BackgroundKind.IMAGE, image_path=Path("a.png")), None, True),
            (Background(kind=BackgroundKind.VIDEO, video_path=Path("a.mkv")), None, True),
            (Background(), MenuMusic(path=Path("a.mp3")), True),
        ],
        ids=["as made", "a color", "a picture", "a video", "a music"],
    )
    def test_the_movie_is_behind_it(
        self, background: Background, music: MenuMusic | None, said_of_it: bool
    ) -> None:
        title = film()
        menu = popup_of(title, ("Fermer", ()))
        menu.background, menu.music = background, music
        plan = compile_project(project_of(title))
        popup = plan.titles[0].popup
        assert popup is not None and popup.music is None and popup.music_s is None
        notes = said(plan, menu)
        assert [issue.code for issue in notes] == ["popup.background_ignored"] * said_of_it
        assert all(issue.title_id == title.id for issue in notes)
        # and it is not told of the music of the menus of the disc
        assert "menu.music_experimental" not in {issue.code for issue in plan.warnings}

    def test_a_track_that_the_title_does_not_have_is_not_asked(self) -> None:
        """Whatever the other titles have: it is chosen over this one. The rest of what the button
        does stays."""
        one, two = film("Un", texts=("fra",)), film("Deux", sounds=["fra"] * 4, texts=["fra"] * 4)
        menu = popup_of(
            one,
            ("son", [sound(2), text(1)]),
            ("texte", [text(3), sound(1), chapter(one, 2)]),
        )
        plan = compile_project(project_of(one, two))
        popup = plan.titles[0].popup
        assert popup is not None
        assert (named(popup, "son").audio, named(popup, "son").subtitle) == (None, 1)
        texte = named(popup, "texte")
        assert (texte.audio, texte.subtitle, texte.jump) == (1, None, Destination.to_chapter(1, 2))
        voice, words = said(plan, menu)
        assert (voice.code, voice.element_id) == ("popup.audio_out_of_range", "son")
        assert (words.code, words.element_id) == ("popup.subtitle_out_of_range", "texte")
        assert voice.title_id == words.title_id == one.id
        assert voice.message.startswith(
            "Menu pop-up de « Un », bouton « son » : piste audio n° 2 demandée, mais ce titre n'en "
            "a que 1 ;"
        )
        assert words.message.startswith(
            "Menu pop-up de « Un », bouton « texte » : sous-titres n° 3 demandés, mais ce titre "
            "n'en a que 1 ;"
        )

    def test_none_is_not_a_track(self) -> None:
        """ "No subtitles" over a title that has none: nothing to choose, and nothing wrong."""
        title = film()
        menu = popup_of(title, ("aucun", [text(None)]))
        plan = compile_project(project_of(title))
        assert said(plan, menu) == []

    def test_only_the_tracks_of_the_disc_are_counted(self) -> None:
        """A track that is not checked is not on it, and those after it have a number less."""
        title = film(sounds=("fra", "eng", "deu"))
        title.audio_tracks[0].enabled = False
        menu = popup_of(title, ("2", [sound(2)]), ("3", [sound(3)]))
        plan = compile_project(project_of(title))
        popup = plan.titles[0].popup
        assert popup is not None
        assert [button.audio for button in popup.buttons] == [2, None]
        (note,) = said(plan, menu)
        assert (note.code, note.element_id) == ("popup.audio_out_of_range", "3")

    def test_a_sound_alone_does_not_hide_the_subtitles(self) -> None:
        """What is said of such a button in a menu of the disc: that of a pop-up menu asks for what
        the player shows."""
        title = film(sounds=("fra", "eng"), texts=("fra",))
        menu = popup_of(title, ("a", [sound(2)]))
        project = project_of(title)
        plan = compile_project(project)
        assert said(plan, menu) == []
        project.menus[0].buttons()[0].actions.insert(0, sound(2))
        assert "action.audio_clears_subtitles" in {
            issue.code for issue in said(compile_project(project), project.menus[0])
        }

    def test_a_sound_and_another_title_do_not_hide_its_subtitles_either(self) -> None:
        """They do when a button of an ordinary menu asks for them, which is warned about."""
        one = film("Un", sounds=("fra", "eng"), texts=("fra",))
        other = film("Deux", sounds=("fra", "eng"), texts=("fra",))
        play = Action(kind=ActionKind.JUMP_TITLE, title_id=other.id)
        menu = popup_of(one, ("a", [sound(2), play]), ("b", [sound(1), chapter(other, 2)]))
        plan = compile_project(project_of(one, other))
        assert said(plan, menu) == []

    @pytest.mark.parametrize("scene", [False, True], ids=["from its start", "from a chapter"])
    def test_a_track_that_the_title_it_starts_does_not_have(self, scene: bool) -> None:
        """Said of that title for each such button, and not of « the others », which keep theirs."""
        one = film("Un", sounds=["fra"] * 3, texts=["fra"] * 3)
        other = film("Deux", sounds=["fra"] * 2, texts=["fra"])
        play = Action(kind=ActionKind.JUMP_TITLE, title_id=other.id)
        there = chapter(other, 2) if scene else play
        menu = popup_of(one, ("a", [sound(3), text(3), there]), ("b", [text(2), there]))
        plan = compile_project(project_of(one, other))
        notes = said(plan, menu)
        assert [(issue.code, issue.element_id, issue.title_id) for issue in notes] == [
            ("action.audio_out_of_range", "a", one.id),
            ("action.subtitle_out_of_range", "a", one.id),
            ("action.subtitle_out_of_range", "b", one.id),
        ]
        assert notes[1].message == (
            "Menu pop-up de « Un » — Bouton « a » : sous-titres n° 3 demandés, mais le titre qu'il "
            "lance n'en a que 1."
        )

    def test_what_the_other_titles_make_of_a_choice_is_said_once(self) -> None:
        """The disc keeps the number of a track, as for a choice made in a menu. A row of buttons
        chooses them all: one message of each kind is enough."""
        one = film("Un", sounds=("fra", "eng", "deu"), texts=("fra", "eng", "deu"))
        two = film("Deux", sounds=("eng", "fra"), texts=("eng", "fra"))
        menu = popup_of(
            one,
            *((f"son {k}", [sound(k)]) for k in (1, 2, 3)),
            *((f"texte {k}", [text(k)]) for k in (1, 2, 3)),
        )
        plan = compile_project(project_of(one, two))
        notes = said(plan, menu)
        assert {issue.code: issue.element_id for issue in notes} == {
            "action.audio_track_differs": "son 1",
            "action.audio_track_missing": "son 3",
            "action.subtitle_track_differs": "texte 1",
            "action.subtitle_track_missing": "texte 3",
        }
        assert len(notes) == 4
        assert {issue.title_id for issue in notes} == {one.id}
        popup = plan.titles[0].popup
        assert popup is not None  # and nothing is taken away from it
        assert [button.audio for button in popup.buttons[:3]] == [1, 2, 3]

    def test_a_second_jump_is_said_with_its_title(self) -> None:
        title = film()
        menu = popup_of(title, ("a", [chapter(title, 2), chapter(title, 3)]))
        plan = compile_project(project_of(title))
        popup = plan.titles[0].popup
        assert popup is not None and popup.buttons[0].jump == Destination.to_chapter(1, 2)
        (note,) = said(plan, menu)
        assert (note.code, note.element_id, note.title_id) == (
            "button.extra_jump_ignored",
            "a",
            title.id,
        )

    @pytest.mark.parametrize(
        ("size", "encoding", "said_of_it"),
        [
            ((1920, 1080), EncodingMode.REMUX, False),
            ((1440, 1080), EncodingMode.REMUX, True),
            ((1440, 1080), EncodingMode.AUTO, False),  # the disc then has it in 1920 × 1080
        ],
        ids=["copied", "copied, narrower", "encoded"],
    )
    def test_a_copied_video_that_does_not_have_its_size(
        self, size: tuple[int, int], encoding: EncodingMode, said_of_it: bool
    ) -> None:
        title = film(size=size)
        title.encoding = encoding
        menu = popup_of(title, ("Fermer", ()))
        plan = compile_project(project_of(title))
        assert plan.titles[0].copy_video == (encoding is EncodingMode.REMUX)
        notes = said(plan, menu)
        assert [issue.code for issue in notes] == ["popup.video_size"] * said_of_it
        for note in notes:
            assert note.title_id == title.id and note.severity is Severity.WARNING
            assert note.message.startswith("Menu pop-up de « Film » : ")
            assert "1440 × 1080" in note.message and "1920 × 1080" in note.message


class TestPlacesLeftEmpty:
    """No picture is less than 8 pixels wide or high: a place narrower than that stays empty on
    the disc, and the movie shows where the menu has a bar. (``test_popup_stream.py`` checks that
    the places judged here are those that the disc does not show.)"""

    BAR = ShapeElement(id="bar", rect=Rect(100, 700, 1700, 340))

    def beside(self, *elements: Button | TextElement | ShapeElement) -> list[Issue]:
        """What is said of a menu made of these elements, once per menu at most."""
        title = film()
        title.popup = Menu(elements=list(elements))
        found = said(compile_project(project_of(title)), title.popup)
        assert {issue.title_id for issue in found} <= {title.id}
        return [issue for issue in found if issue.code == "popup.empty_places"]

    def button(self, name: str, x: int, y: int, width: int = 100, height: int = 50) -> Button:
        return Button(id=name, label=name.upper(), rect=Rect(x, y, width, height))

    @pytest.mark.parametrize("gap", range(10))
    @pytest.mark.parametrize(("across", "down"), [(1, 0), (0, 1)], ids=["beside", "below"])
    def test_between_two_buttons_that_nearly_touch(self, gap: int, across: int, down: int) -> None:
        first = self.button("a", 400, 800)
        second = self.button("b", 400 + across * (100 + gap), 800 + down * (50 + gap))
        found = self.beside(self.BAR, first, second)
        assert [issue.element_id for issue in found] == (["a"] if 0 < gap < 8 else [])
        assert all("à côté de « A » ; « B »," in issue.message for issue in found)

    def test_beside_the_buttons_of_two_rows_that_are_not_aligned(self) -> None:
        """Each is 8 pixels away from the others, or more."""
        row = [
            self.button("a", 220, 730, 80, 24),
            self.button("b", 310, 733, 80, 24),
            self.button("c", 400, 730, 80, 24),
        ]
        below = [self.button("d", 220, 765, 120, 24), self.button("e", 350, 767, 130, 24)]
        (found,) = self.beside(self.BAR, *row, *below)
        assert "à côté de « E »," in found.message and found.element_id == "e"
        below[1].rect = Rect(350, 765, 130, 24)
        assert self.beside(self.BAR, *row, *below) == []

    def test_between_a_button_and_the_edge_of_the_picture(self) -> None:
        bar = ShapeElement(id="bar", rect=Rect(0, 900, 1920, 180))
        assert self.beside(bar, self.button("a", 4, 950))[0].element_id == "a"
        assert self.beside(bar, self.button("a", 400, 1025))[0].element_id == "a"
        assert self.beside(bar, self.button("a", 0, 1030)) == []
        assert self.beside(bar, self.button("a", 8, 1022)) == []

    def test_only_where_something_is_drawn(self) -> None:
        """Without a bar the movie is what shows between two buttons, as in the editor."""
        pair = self.button("a", 400, 800), self.button("b", 505, 800)
        elsewhere = ShapeElement(id="bar", rect=Rect(100, 700, 400, 340))
        hidden = ShapeElement(id="bar", rect=Rect(100, 700, 1700, 340), visible=False)
        text = TextElement(id="text", text="Son", rect=Rect(480, 790, 60, 40))
        assert self.beside(*pair) == []
        assert self.beside(elsewhere, *pair) == []
        assert self.beside(hidden, *pair) == []
        assert len(self.beside(*pair, text)) == 1  # over them or under them
        pair[1].visible = False
        assert self.beside(self.BAR, *pair) == []

    def test_a_grid_is_one_message(self) -> None:
        names = "abcdef"
        grid = [
            self.button(name, 400 + 105 * (place % 3), 800 + 55 * (place // 3))
            for place, name in enumerate(names)
        ]
        (found,) = self.beside(self.BAR, *grid)
        assert found.severity is Severity.WARNING
        assert found.message == (
            "Menu pop-up de « Film » : à côté de « A » ; « B » ; « C » (+ 3 autres), une bande de "
            "moins de 8 pixels reste vide sur le disque, et le film s'y voit à travers le décor. "
            "Écartez davantage ces boutons de leurs voisins et du bord de l'image, alignez-les ou "
            "collez-les."
        )

    def test_a_disc_of_720_lines_brings_the_buttons_closer(self) -> None:
        title = film()
        title.popup = Menu(
            elements=[self.BAR, self.button("a", 400, 800), self.button("b", 510, 800)]
        )
        project, code = project_of(title), "popup.empty_places"
        assert code not in {issue.code for issue in said(compile_project(project), title.popup)}
        apply_video_format(project, VideoFormat.HD_720)
        assert code in {issue.code for issue in said(compile_project(project), title.popup)}


class TestErrors:
    def test_what_the_format_does_not_allow_stops_the_making(self) -> None:
        title = film()
        menu = popup_of(title, ("a", ()), ("b", ()))
        menu.elements.append(TextElement(id="out", rect=Rect(1900, 0, 100, 50)))
        below = menu.get_button("b")
        assert below is not None
        below.rect = Rect(121, 851, 12, 40)
        with pytest.raises(PlanError) as refused:
            compile_project(project_of(title))
        found = {(issue.code, issue.element_id) for issue in refused.value.issues}
        assert found == {("popup.buttons_overlap", "b"), ("element.outside", "out")}
        assert {issue.title_id for issue in refused.value.issues} == {title.id}
