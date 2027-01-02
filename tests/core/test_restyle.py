"""Applying a template to a project that exists (:mod:`bdstyler.core.restyle`)."""

from __future__ import annotations

from pathlib import Path

import pytest

from bdstyler.core.chapter_menus import ChapterMenuOptions, page_name
from bdstyler.core.chapter_series import apply_generation, plan_generation
from bdstyler.core.media_import import Analysis
from bdstyler.core.project_io import project_to_dict
from bdstyler.core.restyle import Restyle, RestyleChoices, restyle, videos_of
from bdstyler.core.slots import video_fields
from bdstyler.core.standard_popup import popups_follow, standard_titles
from bdstyler.core.templates import get_template, templates
from bdstyler.core.user_templates import TemplateStore
from bdstyler.core.video_format import apply_video_format
from bdstyler.i18n import in_language
from bdstyler.models import (
    FPS_23_976,
    Action,
    ActionKind,
    AudioStreamInfo,
    Background,
    BackgroundKind,
    Button,
    DiscType,
    MediaInfo,
    Menu,
    MenuMusic,
    MenuResolution,
    Project,
    Rect,
    SourceChapter,
    TextElement,
    Title,
    VideoFormat,
    VideoStreamInfo,
    validate_project,
)
from bdstyler.models.chapter_pages import pages_of, reading_order
from bdstyler.models.validation import Severity

BUILT_IN = [template.key for template in templates() if template.key != "blank"]


def media(path: Path, chapters: int, minutes: int) -> MediaInfo:
    return MediaInfo(
        path=path,
        container="matroska,webm",
        duration_ms=minutes * 60_000,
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
        chapters=[SourceChapter(time_ms=n * 30_000) for n in range(chapters)],
    )


def add(project: Project, name: str, *, chapters: int = 0, minutes: int = 10) -> Title:
    """A title of ``name`` with its video, as the editor adds it."""
    title = Title(name=name)
    project.add_title(title)
    fill(project, title, name, chapters=chapters, minutes=minutes)
    return title


def fill(
    project: Project, title: Title, name: str, *, chapters: int = 0, minutes: int = 10
) -> None:
    path = Path(f"{name}.mkv")
    found = Analysis(path, media(path, chapters, minutes))
    with popups_follow(project):
        for field, value in video_fields(project, title, found).items():
            setattr(title, field, value)
        title.name = name


def films(count: int, *, chapters: int = 0) -> Project:
    project = Project.new("Mes films")
    for number in range(1, count + 1):
        add(project, f"Film {number}", chapters=chapters)
    return project


def built(key: str, project: Project) -> Project:
    return get_template(key).build(video_format=project.disc.video_format)


def applied(project: Project, key: str, choices: RestyleChoices | None = None) -> Restyle:
    return restyle(project, built(key, project), choices or RestyleChoices())


def errors(project: Project) -> list[str]:
    found = validate_project(project)
    return [f"{i.code}: {i.message}" for i in found if i.severity is Severity.ERROR]


def snapshot(project: Project) -> object:
    return project_to_dict(project)


def buttons(menu: Menu) -> list[str]:
    return [button.label for button in menu.buttons()]


def texts(menu: Menu) -> list[str]:
    return [element.text for element in menu.elements if isinstance(element, TextElement)]


def plays(project: Project) -> set[str]:
    """The titles that a button of a menu plays."""
    return {
        title_id
        for menu in project.menus
        for button in menu.buttons()
        for action in button.actions
        for title_id in action.played_titles()
    }


# --------------------------------------------------------------------------- #
# The videos in the places
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("key", BUILT_IN)
@pytest.mark.parametrize("count", [1, 3, 8])
def test_every_template_takes_the_videos_of_a_project(key: str, count: int) -> None:
    project = films(count, chapters=4)
    project.disc.disc_type = DiscType.BD50
    before = snapshot(project)
    result = applied(project, key)
    new = result.project
    assert errors(new) == []
    assert snapshot(project) == before  # neither project nor template is changed
    assert new.name == "Mes films" and new.disc == project.disc
    assert [t.id for t in new.titles] == [t.id for t in project.titles]
    assert [t.source_path for t in new.titles] == [t.source_path for t in project.titles]
    assert all(menu.id not in {m.id for m in project.menus} for menu in new.menus)
    placed = [place.video_id for place in result.places if place.video_id is not None]
    assert placed == [t.id for t in project.titles][: len(placed)]
    assert set(result.unplaced) == {t.id for t in project.titles} - set(placed)
    assert plays(new) <= {t.id for t in new.titles}  # no button is left for a place that went


def test_the_videos_take_the_places_with_their_names() -> None:
    project = films(3)
    result = applied(project, "series")
    main = result.project.main_menu()
    assert main is not None
    assert buttons(main)[:4] == ["Tout lire", "Film 1", "Film 2", "Film 3"]
    assert len(buttons(main)) == 4  # the places without a video went, with their buttons
    assert [t.end_action.kind for t in result.project.titles] == [ActionKind.JUMP_MENU] * 3


def test_the_order_of_the_videos_can_be_chosen() -> None:
    project = films(3)
    ids = [t.id for t in project.titles]
    result = applied(project, "series", RestyleChoices(videos=(ids[2], ids[0], ids[1])))
    main = result.project.main_menu()
    assert main is not None
    assert buttons(main)[:4] == ["Tout lire", "Film 3", "Film 1", "Film 2"]
    assert [t.id for t in result.project.titles] == ids  # the titles stay where they are
    with pytest.raises(ValueError):
        applied(project, "series", RestyleChoices(videos=(ids[0], ids[1])))


def test_a_video_beyond_the_places_stays_and_joins_play_all() -> None:
    project = films(8)
    result = applied(project, "series")
    new = result.project
    assert len(result.unplaced) == 2
    assert [t.name for t in new.titles] == [f"Film {n}" for n in range(1, 9)]
    main = new.main_menu()
    assert main is not None
    everything = main.buttons()[0].actions[0]
    assert everything.kind is ActionKind.PLAY_TITLES
    assert everything.title_ids == [t.id for t in new.titles]
    assert not any("Film 7" in buttons(menu) for menu in new.menus)


def test_empty_places_can_stay() -> None:
    project = films(2)
    epilogue = Title(name="Épilogue")
    project.add_title(epilogue)
    result = applied(project, "series", RestyleChoices(remove_empty=False))
    new = result.project
    assert errors(new) == []
    assert [t.name for t in new.titles] == [
        "Film 1",
        "Film 2",
        "Épilogue",  # the person's empty place keeps its name, ahead of those of the template
        "Épisode 4",
        "Épisode 5",
        "Épisode 6",
    ]
    main = new.main_menu()
    assert main is not None
    assert buttons(main)[1:4] == ["Film 1", "Film 2", "Épilogue"]
    assert [place.video_id is not None for place in result.places] == [True, True] + [False] * 4


def test_without_a_video_the_places_all_stay() -> None:
    project = Project.new()
    project.add_title(Title(name="Plus tard"))
    result = applied(project, "series")
    new = result.project
    assert [t.name for t in new.titles][:2] == ["Plus tard", "Épisode 2"]
    assert len(new.titles) == 6
    assert videos_of(new) == []


def test_a_template_without_a_place_cannot_be_applied() -> None:
    project = films(1)
    with pytest.raises(ValueError):
        restyle(project, get_template("blank").build())


# --------------------------------------------------------------------------- #
# What a video is, and how the disc behaves
# --------------------------------------------------------------------------- #
def test_a_video_without_chapters_gets_those_of_the_chapter_menu_of_the_template() -> None:
    project = films(1)
    result = applied(project, "movie")
    film = result.project.titles[0]
    assert len(film.chapters) == 6  # spread over it, as when it fills a place of a new project
    assert result.spread == ((film.id, 6),)  # and the person is told
    assert errors(result.project) == []


def test_the_chapters_of_a_video_stay() -> None:
    project = films(1, chapters=12)
    chapters = project.titles[0].chapters
    result = applied(project, "movie")
    assert result.project.titles[0].chapters == chapters
    assert result.partial == ((project.titles[0].id, 6, 12),)
    assert result.spread == ()


def test_the_end_of_a_video_follows_the_place_unless_it_was_chosen() -> None:
    project = films(2)
    first, second = project.titles
    second.end_action = Action(kind=ActionKind.JUMP_TITLE, title_id=first.id)
    result = applied(project, "movie-bonuses")
    new = result.project
    assert errors(new) == []
    bonus_menu = next(m for m in new.menus if m.name == "Bonus")
    # the film takes the place of the film, the second video that of the first bonus…
    assert new.titles[0].end_action.menu_id is None
    # … whose end is a choice made by hand: it stays
    assert new.titles[1].end_action.title_id == first.id
    second.end_action = Action(kind=ActionKind.JUMP_MENU)
    assert applied(project, "movie-bonuses").project.titles[1].end_action.menu_id is not None
    assert bonus_menu.buttons()


def test_a_disc_that_starts_with_a_video_keeps_doing_so() -> None:
    project = films(2)
    project.first_play = Action(kind=ActionKind.JUMP_TITLE, title_id=project.titles[1].id)
    result = applied(project, "series")
    assert result.project.first_play == project.first_play
    project.first_play = Action(kind=ActionKind.JUMP_MENU)
    assert applied(project, "direct-play").project.first_play.kind is ActionKind.JUMP_TITLE


def test_a_720p_disc_gets_menus_of_its_format() -> None:
    project = films(2, chapters=4)
    apply_video_format(project, VideoFormat.HD_720)
    result = applied(project, "movie")
    assert {menu.resolution for menu in result.project.every_menu()} == {MenuResolution.HD_720}
    assert errors(result.project) == []


# --------------------------------------------------------------------------- #
# Chapter menus
# --------------------------------------------------------------------------- #
def with_chapter_pages(count: int = 12) -> Project:
    """A film with its pages of chapters, as generated from a main menu."""
    project = films(1, chapters=count)
    main = project.main_menu()
    assert main is not None
    main.elements += [
        TextElement(text="Accueil"),
        Button(id="watch", label="Lecture", rect=Rect(200, 400, 400, 90)),
    ]
    film = project.titles[0]
    options = ChapterMenuOptions(columns=3, rows=2, thumbnails=True, label_place="below")
    apply_generation(project, plan_generation(project, film.id, options))
    return project


def test_chapter_pages_are_made_again_in_the_style_of_the_template() -> None:
    project = with_chapter_pages()
    film = project.titles[0]
    old = {page.id for page in pages_of(project, film.id)}
    result = applied(project, "movie")
    new = result.project
    assert errors(new) == []
    assert result.remade == (film.id,) and result.lost == () and result.partial == ()
    pages = pages_of(new, film.id)
    assert len(pages) == 2 and not old & {page.id for page in pages}
    assert [m.name for m in new.menus] == ["Menu principal", "Page 1 — Film 1", "Page 2 — Film 1"]
    played = [
        a.chapter_number
        for p in pages
        for b in p.buttons()
        for a in b.actions
        if a.kind is ActionKind.PLAY_CHAPTER
    ]
    assert played == list(range(1, 13))
    main = new.main_menu()
    assert main is not None
    jump = next(b for b in main.buttons() if b.label == "Chapitres")
    assert jump.actions[0].menu_id == pages[0].id
    assert all(
        b.thumbnail_title_id == film.id
        for p in pages
        for b in p.buttons()
        if any(a.kind is ActionKind.PLAY_CHAPTER for a in b.actions)
    )


def test_chapter_pages_without_a_place_are_reported() -> None:
    project = with_chapter_pages()
    film = project.titles[0]
    result = applied(project, "gallery")
    assert result.lost == (film.id,) and result.remade == ()
    assert pages_of(result.project, film.id) == []
    assert errors(result.project) == []
    # chapter cards on the main menu show the first ones
    result = applied(project, "direct-play")
    assert result.lost == (film.id,) and result.partial == ((film.id, 6, 12),)


def test_a_template_saved_from_the_project_applies_to_it(tmp_path: Path) -> None:
    project = built("series", Project.new())
    for title, name in zip(project.titles, ["Un", "Deux", "Trois"], strict=False):
        fill(project, title, name, chapters=8)
    film = project.titles[0]
    apply_generation(project, plan_generation(project, film.id, ChapterMenuOptions()))
    template = TemplateStore(tmp_path).add(project, "Le mien", "")
    saved = template.build(None, project.disc.video_format)

    result = restyle(project, saved)
    new = result.project
    assert errors(new) == []
    ids = [m.id for m in new.menus] + [t.id for t in new.titles]
    assert len(ids) == len(set(ids))
    assert not {m.id for m in project.menus} & {m.id for m in new.menus}
    assert result.remade == (film.id,) and result.lost == ()
    assert [t.id for t in new.titles] == [t.id for t in project.titles[:3]]

    # in another order, the pages of the place go to the video that takes it
    order = tuple(t.id for t in reversed(project.titles[:3]))
    result = restyle(project, saved, RestyleChoices(videos=order))
    new = result.project
    assert errors(new) == []
    pages = [menu for menu in new.menus if menu.chapter_pages is not None]
    assert [menu.name for menu in pages] == ["Page 1 — Trois", "Page 2 — Trois"]
    assert all(texts(menu)[0] == "Trois" for menu in pages)
    assert result.lost == (film.id,)


# --------------------------------------------------------------------------- #
# What is kept
# --------------------------------------------------------------------------- #
def with_heading_and_music() -> Project:
    project = films(1)
    main = project.main_menu()
    assert main is not None
    main.music = MenuMusic(path=Path("theme.mp3"), duration_ms=30_000)
    main.clip_duration_ms = 45_000
    main.elements.append(TextElement(text="Vacances 2026"))
    return project


def test_the_title_and_the_music_of_the_main_menu_can_stay() -> None:
    project = with_heading_and_music()
    result = applied(project, "gallery")
    assert result.heading == "Vacances 2026" and result.music
    main = result.project.main_menu()
    assert main is not None
    assert texts(main)[0] == "Vacances 2026"
    old = project.main_menu()
    assert old is not None
    assert main.music == old.music and main.clip_duration_ms == 45_000

    result = applied(project, "gallery", RestyleChoices(keep_heading=False, keep_music=False))
    main = result.project.main_menu()
    assert main is not None
    assert "Vacances 2026" not in texts(main) and main.music is None
    assert result.heading == "Vacances 2026" and result.music  # still offered


def test_the_name_of_a_video_on_the_new_main_menu_is_not_replaced_by_the_same() -> None:
    project = films(1)
    result = applied(project, "movie")
    assert result.heading == ""


def test_standard_popup_menus_are_made_again_and_edited_ones_stay() -> None:
    project = built("series", Project.new())
    for title, name in zip(project.titles, ["Un", "Deux"], strict=False):
        fill(project, title, name)
    edited = project.titles[1]
    assert edited.popup is not None
    edited.popup.buttons()[0].label = "Autre"
    assert edited.id not in standard_titles(project)
    result = applied(project, "wedding")
    new = result.project
    assert errors(new) == []
    assert new.titles[0].id in standard_titles(new)
    assert new.titles[0].popup != project.titles[0].popup  # the colors of the new menus
    assert new.titles[1].popup is not None
    assert "Autre" in [b.label for b in new.titles[1].popup.buttons()]


def test_the_outline_and_the_shadow_of_a_popup_made_again_stay() -> None:
    project = built("series", Project.new())
    for title, name in zip(project.titles, ["Un", "Deux"], strict=False):
        fill(project, title, name)
    popup = project.titles[0].popup
    assert popup is not None
    for button in popup.buttons():
        button.style.text_outline_width, button.style.text_outline_color = 3, "#102030FF"
        button.style.text_shadow, button.style.text_shadow_dx = True, 5
    assert project.titles[0].id in standard_titles(project)  # not an edit: it is made again
    new = applied(project, "wedding").project
    first, second = new.titles[0].popup, new.titles[1].popup
    assert first is not None and second is not None
    assert first != popup  # made again, in the colors of the new menus
    for button in first.buttons():
        style = button.style
        assert (style.text_outline_width, style.text_outline_color) == (3, "#102030FF")
        assert (style.text_shadow, style.text_shadow_dx) == (True, 5)
    assert all(not (b.style.text_outline_width or b.style.text_shadow) for b in second.buttons())
    assert new.titles[0].id in standard_titles(new)  # still followed


def test_a_jump_of_a_kept_popup_goes_to_the_menu_of_the_same_name() -> None:
    project = built("movie", Project.new())
    fill(project, project.titles[0], "Film", chapters=8)
    film = project.titles[0]
    assert film.popup is not None
    chapters = next(m for m in project.menus if m.name == "Chapitres")
    film.popup.elements.append(
        Button(
            label="Scènes",
            rect=Rect(100, 100, 300, 90),
            actions=[Action(kind=ActionKind.JUMP_MENU, menu_id=chapters.id)],
        )
    )
    result = applied(project, "movie")
    new = result.project
    assert errors(new) == []
    popup = new.titles[0].popup
    assert popup is not None
    jump = next(b for b in popup.buttons() if b.label == "Scènes")
    assert jump.actions[0].menu_id == next(m.id for m in new.menus if m.name == "Chapitres")
    assert new.get_menu(jump.actions[0].menu_id or "") is not None


def test_a_template_gives_popup_menus_to_videos_that_had_none() -> None:
    project = films(2)
    for title in project.titles:
        title.popup = None
    result = applied(project, "series")
    assert all(title.popup is not None for title in result.project.titles)
    assert standard_titles(result.project).keys() == {t.id for t in result.project.titles}
    assert result.popups_added == tuple(t.id for t in project.titles)


def test_the_videos_that_get_a_popup_menu_are_those_that_had_none() -> None:
    project = built("series", Project.new())
    fill(project, project.titles[0], "Un")  # with the pop-up menu of the template
    added = add(project, "Deux")  # without one
    assert applied(project, "wedding").popups_added == (added.id,)
    without = built("series", Project.new())
    for title in without.titles:
        title.popup = None
    assert restyle(films(2), without).popups_added == ()  # a template that gives none


# --------------------------------------------------------------------------- #
# What goes, and what the person is told of it
# --------------------------------------------------------------------------- #
def test_the_empty_titles_of_the_project_are_counted() -> None:
    project = films(3)
    project.add_title(Title(name="Générique"))
    result = applied(project, "movie")  # its only place is taken
    assert result.own_empty == ("Générique",)
    assert "Générique" not in [t.name for t in result.project.titles]
    result = applied(project, "movie", RestyleChoices(remove_empty=False))
    assert result.own_empty == ("Générique",)
    assert "Générique" in [t.name for t in result.project.titles]


def test_a_jump_of_a_kept_popup_to_an_emptied_menu_goes_to_the_main_menu() -> None:
    project = films(1)
    main = project.main_menu()
    assert main is not None
    bonus = Menu(name="Bonus", elements=[Button(label="Retour", rect=Rect(0, 0, 300, 90))])
    bonus.buttons()[0].actions = [Action(kind=ActionKind.JUMP_MENU)]
    project.add_menu(bonus)
    film = project.titles[0]
    assert film.popup is None
    film.popup = Menu(name="Mon pop-up", resolution=project.disc.menu_resolution)
    jump = Button(
        label="Suppléments",
        rect=Rect(100, 100, 300, 90),
        actions=[Action(kind=ActionKind.JUMP_MENU, menu_id=bonus.id)],
    )
    film.popup.elements.append(jump)
    film.popup.default_button_id = jump.id
    result = applied(project, "movie-bonuses")  # its Bonus menu has no video left: it goes
    popup = result.project.titles[0].popup
    assert popup is not None
    kept = popup.get_button(jump.id)
    assert kept is not None and kept.actions[0].menu_id is None
    assert popup.default_button_id == jump.id
    assert errors(result.project) == []


def test_a_jump_to_a_chapter_menu_that_became_pages_reaches_them() -> None:
    project = with_chapter_pages()
    film = project.titles[0]
    chapters = Menu(name="Chapitres")  # the name of the chapter menu of "movie"
    project.add_menu(chapters)
    extra = add(project, "Bonus")
    extra.end_action = Action(kind=ActionKind.JUMP_MENU, menu_id=chapters.id)
    result = applied(project, "movie")
    new = result.project
    assert errors(new) == []
    assert new.titles[1].end_action.menu_id == pages_of(new, film.id)[0].id


def test_popups_stay_in_their_language() -> None:
    project = built("series", Project.new())
    for title, name in zip(project.titles, ["Un", "Deux"], strict=False):
        fill(project, title, name)
    assert set(standard_titles(project).values()) == {"fr"}
    with in_language("en"):
        result = applied(project, "wedding")
        assert set(standard_titles(result.project).values()) == {"fr"}


def test_a_heading_is_only_kept_if_it_was_written() -> None:
    project = built("movie", Project.new())
    fill(project, project.titles[0], "Bande-annonce")  # the heading follows its name
    add(project, "Le film")
    result = applied(
        project, "movie", RestyleChoices(videos=tuple(t.id for t in project.titles[::-1]))
    )
    assert result.heading == ""
    assert texts(result.project.main_menu())[0] == "Le film"  # type: ignore[arg-type]

    project = films(2, chapters=8)
    main = project.main_menu()
    assert main is not None
    main.elements.append(TextElement(text="Vacances"))
    film = project.titles[0]
    apply_generation(
        project, plan_generation(project, film.id, ChapterMenuOptions(standalone=True))
    )
    assert project.main_menu().chapter_pages is not None  # type: ignore[union-attr]
    assert applied(project, "series").heading == ""  # "Film 1" heads a page of chapters


def test_a_hidden_text_is_not_the_title_of_the_main_menu() -> None:
    project = with_heading_and_music()
    main = project.main_menu()
    assert main is not None
    hidden = TextElement(text="Brouillon", visible=False)
    hidden.font.size = 200
    main.elements.append(hidden)
    assert applied(project, "gallery").heading == "Vacances 2026"


def test_the_music_of_the_main_menu_can_stay_where_the_template_has_one() -> None:
    project = with_heading_and_music()
    template = built("gallery", project)
    new_main = template.main_menu()
    assert new_main is not None
    new_main.music = MenuMusic(path=Path("jingle.mp3"), duration_ms=10_000)
    result = restyle(project, template)
    assert result.music
    main = result.project.main_menu()
    assert main is not None and main.music is not None
    assert main.music.path == Path("theme.mp3")


def test_the_music_and_video_backgrounds_that_go_are_reported() -> None:
    project = with_heading_and_music()
    extras = Menu(name="Suppléments")
    extras.background = Background(kind=BackgroundKind.VIDEO, video_path=Path("fond.mp4"))
    project.add_menu(extras)
    result = applied(project, "gallery")  # the music of the main menu is kept
    assert result.lost_music == () and result.lost_videos == ("Suppléments",)
    result = applied(project, "gallery", RestyleChoices(keep_music=False))
    assert result.lost_music == ("Menu principal",) and result.lost_videos == ("Suppléments",)
    # keeping the music does not keep the video that played behind the main menu
    main = project.main_menu()
    assert main is not None
    main.background = Background(kind=BackgroundKind.VIDEO, video_path=Path("accueil.mp4"))
    result = applied(project, "gallery")
    assert result.lost_music == ()
    assert result.lost_videos == ("Menu principal", "Suppléments")


# --------------------------------------------------------------------------- #
# The title of the main menu, kept
# --------------------------------------------------------------------------- #
def heading_of(project: Project, text: str) -> TextElement:
    main = project.main_menu()
    assert main is not None
    return next(e for e in main.elements if isinstance(e, TextElement) and e.text == text)


# "series" writes its title in 96 px letters in a box of 1000 x 120 px; without a renderer, a
# letter counts as 0.62 of its size (estimated_width)
@pytest.mark.parametrize(
    ("title", "size", "cut"),
    [
        ("Vacances 2026", 96, False),  # it fits: as the template has it
        ("Nos vacances en Bretagne 2026", 55, False),  # on one line
        ("Nos vacances en Bretagne 2026 avec toute la famille réunie", 48, False),  # on two
        (" ".join(["Vacances"] * 12), 48, True),  # cut even in letters half as large
        ("Anticonstitutionnellement" * 2, 48, True),  # one word that no line holds
    ],
)
def test_the_title_that_is_kept_shrinks_to_fit_its_box(title: str, size: int, cut: bool) -> None:
    project = films(1)
    main = project.main_menu()
    assert main is not None
    main.elements.append(TextElement(text=title))
    template = built("series", project)
    box = heading_of(template, "Saison 1")
    result = restyle(project, template)
    assert result.heading == title and result.heading_cut is cut
    heading = heading_of(result.project, title)
    assert heading.font.size == size
    assert heading.rect == box.rect  # the subtitle is right under it: the box stays
    assert box.font.size == 96  # the template is not changed
    assert not applied(project, "series", RestyleChoices(keep_heading=False)).heading_cut


def test_the_title_that_is_kept_is_measured_as_it_is_drawn() -> None:
    project = with_heading_and_music()
    narrow = restyle(project, built("series", project), measure=lambda text, font: 10.0)
    assert heading_of(narrow.project, "Vacances 2026").font.size == 96
    wide = restyle(project, built("series", project), measure=lambda text, font: 2000.0)
    assert heading_of(wide.project, "Vacances 2026").font.size == 48 and wide.heading_cut

    # what the renderer says of the text comes first
    shown = restyle(project, built("series", project), fits=lambda element: element.font.size <= 60)
    assert heading_of(shown.project, "Vacances 2026").font.size == 60 and not shown.heading_cut


# a renderer can show a title whole in some size and cut it in smaller letters, which lean over
# the edge of the box by a pixel; the letters of "series" shrink down to 48 px
@pytest.mark.parametrize(("whole", "size"), [((49, 50), 50), ((51,), 51)])
def test_the_title_that_is_kept_is_not_said_cut_for_its_smallest_letters(
    whole: tuple[int, ...], size: int
) -> None:
    project = with_heading_and_music()
    result = restyle(project, built("series", project), fits=lambda text: text.font.size in whole)
    assert heading_of(result.project, "Vacances 2026").font.size == size and not result.heading_cut


#: A title too long for "birthday" in letters larger than those of "Surprise !" (48 px there).
LONG_TITLE = "Les 70 ans de Mamie : la fête surprise à la maison de campagne"


def test_the_title_that_is_kept_stays_in_the_largest_letters_of_its_menu() -> None:
    project = films(1)
    main = project.main_menu()
    assert main is not None
    main.elements.append(TextElement(text=LONG_TITLE))
    result = applied(project, "birthday")  # a title of 84 px, then "Surprise !" and 40 px
    # not as small as "Surprise !", which would be the title of the menu from then on
    assert heading_of(result.project, LONG_TITLE).font.size == 49 and result.heading_cut


@pytest.mark.parametrize("key", BUILT_IN)
def test_the_title_that_is_kept_stays_when_the_template_is_applied_again(key: str) -> None:
    project = films(1)
    main = project.main_menu()
    assert main is not None
    main.elements.append(TextElement(text=LONG_TITLE))
    once = applied(project, key)
    assert once.heading == LONG_TITLE
    again = applied(once.project, key)
    assert again.heading == LONG_TITLE
    assert heading_of(again.project, LONG_TITLE).font.size > 40


def test_an_empty_line_at_the_end_of_the_title_takes_no_room() -> None:
    project = films(1)
    main = project.main_menu()
    assert main is not None
    main.elements.append(TextElement(text="Vacances 2026\n\n"))
    result = applied(project, "series")
    assert heading_of(result.project, "Vacances 2026\n\n").font.size == 96


# --------------------------------------------------------------------------- #
# Places left without a button
# --------------------------------------------------------------------------- #
def test_the_places_left_without_a_button_are_counted() -> None:
    project = built("series", Project.new())  # six places, none with a video
    result = applied(project, "travel")  # four places: the last two videos have no button
    assert len(result.project.titles) == 6 and result.without_button == 2
    assert applied(project, "series").without_button == 0


def test_chapters_that_no_menu_leads_to_any_more_are_reported() -> None:
    project = built("movie", Project.new())
    fill(project, project.titles[0], "Film", chapters=8)
    result = applied(project, "series")  # no chapter menu, no chapter buttons
    assert result.lost == (project.titles[0].id,) and result.short == ()


def test_the_pages_of_a_template_for_a_video_with_one_chapter_go(tmp_path: Path) -> None:
    project = built("movie", Project.new())
    fill(project, project.titles[0], "Film", chapters=8)
    film = project.titles[0]
    apply_generation(project, plan_generation(project, film.id, ChapterMenuOptions()))
    saved = TemplateStore(tmp_path).add(project, "Le mien", "").build()
    with popups_follow(project):
        film.chapters = film.chapters[:1]  # one chapter left: no chapter menu for it
    result = restyle(project, saved)
    new = result.project
    assert errors(new) == []
    assert pages_of(new, film.id) == []
    assert result.short == (film.id,) and result.remade == () and result.lost == ()


def test_the_headings_of_a_template_take_the_new_name_cut_to_their_room(tmp_path: Path) -> None:
    long = "Mariage de Julie et Thomas - La cérémonie à l'église Saint-Martin"
    project = built("movie", Project.new())
    fill(project, project.titles[0], long, chapters=8)
    film = project.titles[0]
    apply_generation(project, plan_generation(project, film.id, ChapterMenuOptions()))
    saved = TemplateStore(tmp_path).add(project, "Le mien", "").build()
    saved.titles[0].name = "Film"  # the place was renamed in "Save as template"
    other = films(1, chapters=8)
    result = restyle(other, saved)
    new = result.project
    pages = [m for m in new.menus if m.chapter_pages is not None]
    assert [m.name for m in pages] == ["Page 1 — Film 1", "Page 2 — Film 1"]
    assert all(texts(page)[0] == "Film 1" for page in pages)
    # and a long name is cut with "…", as on generated pages
    longer = films(1, chapters=8)
    longer.titles[0].name = long
    pages = [m for m in restyle(longer, saved).project.menus if m.chapter_pages is not None]
    assert all(texts(page)[0].endswith("…") for page in pages)


def test_a_moment_past_the_end_of_the_video_is_chosen_again(tmp_path: Path) -> None:
    project = built("series", Project.new())
    fill(project, project.titles[0], "Un", minutes=30)
    main = project.main_menu()
    assert main is not None
    shown = next(b for b in main.buttons() if b.thumbnail_title_id == project.titles[0].id)
    shown.thumbnail_time_ms = 480_000
    saved = TemplateStore(tmp_path).add(project, "Le mien", "").build()
    short = films(1)
    short.titles[0].media = media(Path("Film 1.mkv"), 0, 2)
    new = restyle(short, saved).project
    found = validate_project(new)
    assert "button.thumbnail_beyond_end" not in {issue.code for issue in found}


# --------------------------------------------------------------------------- #
# Chapter pages that are the disc's menu, and what a removal of pages must not break
# --------------------------------------------------------------------------- #
def reached(project: Project) -> set[str]:
    """The titles that a button of a menu reached from the main one plays."""
    main = project.main_menu()
    seen: set[str] = set()
    todo = [] if main is None else [main]
    played: set[str] = set()
    while todo:
        menu = todo.pop()
        if menu.id in seen:
            continue
        seen.add(menu.id)
        for button in menu.buttons():
            for action in button.actions:
                played |= set(action.played_titles())
                if action.kind is ActionKind.JUMP_MENU:
                    target = project.get_menu(action.menu_id or "") or project.main_menu()
                    assert target is not None
                    todo.append(target)
    return played


def unshown(project: Project) -> list[str]:
    """The menus without a button, which a disc refuses."""
    return [m.name for m in project.menus if not any(b.visible for b in m.buttons())]


def series_template(tmp_path: Path, *names: str) -> Project:
    """A template saved from a project whose menu is the chapter pages of its videos."""
    project = Project.new("Série")
    for name in names:
        add(project, name, chapters=8)
    options = ChapterMenuOptions(columns=2, rows=2, standalone=True)
    for title in project.titles:
        apply_generation(project, plan_generation(project, title.id, options))
    return TemplateStore(tmp_path).add(project, "Série", "").build()


def one_chapter(project: Project, *at: int) -> None:
    for index in at:
        project.titles[index].chapters = project.titles[index].chapters[:1]


@pytest.mark.parametrize("short", [(0,), (1,), (2,), (0, 1), (0, 2), (0, 1, 2)])
def test_a_video_with_one_chapter_stays_reachable_in_a_series(
    tmp_path: Path, short: tuple[int, ...]
) -> None:
    saved = series_template(tmp_path, "Un", "Deux", "Trois")
    project = films(3, chapters=8)
    one_chapter(project, *short)
    result = restyle(project, saved)
    new = result.project
    assert errors(new) == [] and unshown(new) == []
    assert reached(new) == {title.id for title in project.titles}
    for index, title in enumerate(project.titles):
        names = [page.name for page in pages_of(new, title.id)]
        expected = [f"Page 1 — Film {index + 1}"]
        if index not in short:
            expected.append(f"Page 2 — Film {index + 1}")
        assert names == expected
    assert result.short == () and result.lost == ()
    main = new.main_menu()
    assert main is not None and main.name == "Page 1 — Film 1"


def test_pages_that_are_the_menu_of_the_disc_keep_one_for_a_single_video(tmp_path: Path) -> None:
    saved = series_template(tmp_path, "Mariage Durand")
    project = films(1, chapters=8)
    one_chapter(project, 0)
    project.titles[0].name = "Noël"
    result = restyle(project, saved)
    new = result.project
    assert errors(new) == [] and unshown(new) == []
    main = new.main_menu()
    assert main is not None and [m.name for m in new.menus] == ["Page 1 — Noël"]
    assert buttons(main) == ["Chapitre 1"] and texts(main) == ["Noël"]
    assert result.short == () and result.lost == ()


def test_the_arrows_lead_past_the_pages_that_go(tmp_path: Path) -> None:
    saved = series_template(tmp_path, "Un", "Deux", "Trois")
    project = films(3, chapters=8)
    one_chapter(project, 1)
    new = restyle(project, saved).project
    order = ["Page 1 — Film 1", "Page 2 — Film 1", "Page 1 — Film 2", "Page 1 — Film 3",
             "Page 2 — Film 3"]  # fmt: skip
    for here, menu in enumerate(new.menus):
        assert menu.name == order[here]
        arrows = {
            button.label: new.get_menu(button.actions[0].menu_id or "")
            for button in menu.buttons()
            if button.label in ("Précédent", "Suivant")
        }
        assert {label: target.name for label, target in arrows.items() if target} == {
            label: order[at]
            for label, at in (("Précédent", here - 1), ("Suivant", here + 1))
            if 0 <= at < len(order)
        }


def test_a_hub_of_the_chapters_of_a_video_that_has_none_goes(tmp_path: Path) -> None:
    project = Project.new("Bonus")
    film = add(project, "Film", chapters=8)
    bonus = add(project, "Bonus", chapters=8)
    main = project.main_menu()
    assert main is not None
    hub = Menu(name="Chapitres bonus")
    project.add_menu(hub)
    main.elements += [
        Button(label="Lecture", rect=Rect(200, 200, 400, 90),
               actions=[Action(kind=ActionKind.JUMP_TITLE, title_id=film.id)]),
        Button(label="Bonus", rect=Rect(200, 320, 400, 90),
               actions=[Action(kind=ActionKind.JUMP_TITLE, title_id=bonus.id)]),
        Button(label="Chapitres du bonus", rect=Rect(200, 440, 400, 90),
               actions=[Action(kind=ActionKind.JUMP_MENU, menu_id=hub.id)]),
    ]  # fmt: skip
    apply_generation(
        project, plan_generation(project, bonus.id, ChapterMenuOptions(back_menu_id=hub.id))
    )
    first = pages_of(project, bonus.id)[0]
    hub.elements.append(
        Button(label="Les chapitres", rect=Rect(200, 200, 400, 90),
               actions=[Action(kind=ActionKind.JUMP_MENU, menu_id=first.id)])
    )  # fmt: skip
    saved = TemplateStore(tmp_path).add(project, "Le mien", "").build()
    other = films(2, chapters=8)
    one_chapter(other, 1)
    new = restyle(other, saved).project
    assert errors(new) == [] and unshown(new) == []
    assert [m.name for m in new.menus] == ["Menu principal"]
    assert buttons(new.menus[0]) == ["Lecture", "Bonus"]


def test_pages_of_a_place_that_goes_leave_no_empty_page(tmp_path: Path) -> None:
    project = Project.new("Deux")
    add(project, "Bande-annonce", chapters=1)
    film = add(project, "Film", chapters=8)
    apply_generation(
        project, plan_generation(project, film.id, ChapterMenuOptions(standalone=True))
    )
    main = project.main_menu()
    assert main is not None  # the pages: the menu of the disc
    trailer = Menu(name="Accueil")
    project.add_menu(trailer, 0)
    trailer.elements.append(
        Button(label="Bande-annonce", rect=Rect(200, 200, 400, 90),
               actions=[Action(kind=ActionKind.JUMP_TITLE, title_id=project.titles[0].id)])
    )  # fmt: skip
    project.top_menu_id = trailer.id
    saved = TemplateStore(tmp_path).add(project, "Le mien", "").build()
    new = restyle(films(1, chapters=8), saved).project
    assert errors(new) == [] and unshown(new) == []
    assert [m.name for m in new.menus] == ["Accueil"] and len(new.titles) == 1


def test_the_empty_places_stay_where_their_removal_would_leave_no_menu(tmp_path: Path) -> None:
    project = Project.new("Deux")
    add(project, "Bande-annonce", chapters=1)
    film = add(project, "Film", chapters=8)
    apply_generation(
        project, plan_generation(project, film.id, ChapterMenuOptions(standalone=True))
    )
    saved = TemplateStore(tmp_path).add(project, "Le mien", "").build()
    result = restyle(films(1, chapters=8), saved)
    new = result.project
    assert new.menus and unshown(new) == []
    assert "action.target_missing" not in " ".join(errors(new))
    assert len(new.titles) == 2  # the place of "Film" is still there, to be filled


def test_the_title_of_the_main_menu_is_not_written_on_a_chapter_page(tmp_path: Path) -> None:
    saved = series_template(tmp_path, "Un", "Deux")
    project = films(2, chapters=8)
    main = project.main_menu()
    assert main is not None
    main.elements.append(TextElement(text="Nos vacances 2026"))
    result = restyle(project, saved)
    assert result.heading == ""
    pages = [m for m in result.project.menus if m.chapter_pages is not None]
    assert [texts(page)[0] for page in pages] == ["Film 1", "Film 1", "Film 2", "Film 2"]


def test_a_menu_with_a_shortcut_to_a_chapter_is_not_taken_for_the_chapter_menu(
    tmp_path: Path,
) -> None:
    project = Project.new("Bonus")
    film = add(project, "Film", chapters=8)
    main = project.main_menu()
    assert main is not None
    bonus, photos = Menu(name="Bonus"), Menu(name="Photos")
    project.add_menu(bonus)
    project.add_menu(photos)
    main.elements += [
        Button(label="Lecture", rect=Rect(200, 200, 400, 90),
               actions=[Action(kind=ActionKind.JUMP_TITLE, title_id=film.id)]),
        Button(label="Bonus", rect=Rect(200, 320, 400, 90),
               actions=[Action(kind=ActionKind.JUMP_MENU, menu_id=bonus.id)]),
    ]  # fmt: skip
    bonus.elements += [
        Button(label="Le gâteau", rect=Rect(200, 200, 400, 90),
               actions=[Action(kind=ActionKind.PLAY_CHAPTER, title_id=film.id, chapter_number=3)]),
        Button(label="La danse", rect=Rect(700, 200, 400, 90),
               actions=[Action(kind=ActionKind.PLAY_CHAPTER, title_id=film.id, chapter_number=5)]),
        Button(label="Photos", rect=Rect(200, 320, 400, 90),
               actions=[Action(kind=ActionKind.JUMP_MENU, menu_id=photos.id)]),
        Button(label="Retour", rect=Rect(200, 440, 400, 90),
               actions=[Action(kind=ActionKind.JUMP_MENU)]),
    ]  # fmt: skip
    photos.elements.append(
        Button(label="Retour", rect=Rect(200, 200, 400, 90),
               actions=[Action(kind=ActionKind.JUMP_MENU, menu_id=bonus.id)])
    )  # fmt: skip
    saved = TemplateStore(tmp_path).add(project, "Le mien", "").build()
    old = with_chapter_pages()
    result = restyle(old, saved)
    new = result.project
    assert errors(new) == [] and unshown(new) == []
    assert [m.name for m in new.menus] == ["Menu principal", "Bonus", "Photos"]
    assert buttons(new.menus[1]) == ["Le gâteau", "La danse", "Photos", "Retour"]
    assert result.remade == () and result.lost == (old.titles[0].id,)


def test_pages_are_renamed_whatever_their_numbers(tmp_path: Path) -> None:
    project = built("movie", Project.new())
    fill(project, project.titles[0], "Film", chapters=8)
    film = project.titles[0]
    apply_generation(
        project, plan_generation(project, film.id, ChapterMenuOptions(columns=2, rows=2))
    )
    second = reading_order(pages_of(project, film.id))[1]
    second.name = page_name(film, 3)  # a page before it was deleted: the numbers have a gap
    saved = TemplateStore(tmp_path).add(project, "Le mien", "").build()
    new = restyle(films(1, chapters=8), saved).project
    pages = [m.name for m in new.menus if m.chapter_pages is not None]
    assert pages == ["Page 1 — Film 1", "Page 3 — Film 1"]
