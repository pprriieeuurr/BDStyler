"""What an update of a chapter menu leaves alone, what it refuses, and the language of the labels
(issue 16, since 2.2.0). What it changes is in ``test_chapter_menu_update.py``.
"""

from __future__ import annotations

import copy
from dataclasses import replace
from typing import Any

import pytest

from bdstyler import i18n
from bdstyler.core.chapter_menu_update import apply_update, plan_update
from bdstyler.core.chapter_menus import ChapterMenuError, ChapterMenuOptions, room
from bdstyler.core.menu_scaling import scaled_menu
from bdstyler.core.video_format import apply_video_format
from bdstyler.i18n import tr
from bdstyler.models import (
    Action,
    ActionKind,
    Button,
    ButtonStyle,
    Chapter,
    ChapterPages,
    FontStyle,
    MediaInfo,
    Menu,
    MenuMusic,
    MenuResolution,
    Navigation,
    Project,
    Rect,
    ShapeElement,
    StateStyle,
    TextElement,
    Title,
    VideoFormat,
    VideoStreamInfo,
    pages_of,
    validate_project,
)

from .chapter_menus_support import (
    chapter_buttons,
    film,
    labels,
    named,
    narrow,
    pages_for,
    project_of,
    snapshot,
    updated,
)

RED = ButtonStyle(
    normal=StateStyle(
        fill="#AA0000FF", border_color="#FFFFFFFF", border_width=3, text_color="#FFFF00FF"
    )
)
BLUE = ButtonStyle(
    normal=StateStyle(
        fill="#0000AAFF", border_color="#FFFFFFFF", border_width=5, text_color="#00FFFFFF"
    )
)
SERIF = FontStyle(family="Times New Roman", size=36, italic=True)
SANS = FontStyle(family="Verdana", size=40, bold=True)


def made(
    chapters: int, options: ChapterMenuOptions | None = None, **film_arguments: Any
) -> tuple[Project, Title]:
    """A project with a film of ``chapters`` chapters and its pages (3 x 2, or ``options``)."""
    title = film(chapters, **film_arguments)
    project = project_of(title)
    pages_for(project, title, options, measure=narrow)
    return project, title


def grow(title: Title, count: int = 1) -> None:
    last = max(chapter.time_ms for chapter in title.chapters)
    title.chapters += [Chapter(time_ms=last + 1000 * (n + 1)) for n in range(count)]


def restyle(page: Menu, style: ButtonStyle, font: FontStyle) -> None:
    """The user gave the chapter buttons of a page a look of their own."""
    for button in chapter_buttons(page):
        button.style, button.font = copy.deepcopy(style), copy.deepcopy(font)


def issues(project: Project) -> list[str]:
    return [issue.code for issue in validate_project(project)]


class TestWhatStays:
    def test_the_decorations_the_heading_and_the_page_itself_are_not_touched(self) -> None:
        project, title = made(7)
        first, second = pages_of(project, title.id)
        decoration = ShapeElement(rect=Rect(100, 100, 50, 50))
        note = TextElement(rect=Rect(160, 960, 900, 60), text="Choisissez", font=FontStyle(size=30))
        second.elements.insert(0, decoration)
        second.elements.append(note)
        second.name = "Deuxième partie"
        second.music = MenuMusic(path=project.menus[0].music.path, duration_ms=5_000)  # type: ignore[union-attr]
        second.background.color = "#445566FF"
        title.name = "Un autre nom"  # the heading says "Film": it is the user's text now
        grow(title)
        updated(project, title)
        assert second.elements[0] is decoration and second.elements[-1] is note
        assert second.name == "Deuxième partie" and second.background.color == "#445566FF"
        assert second.music is not None and second.music.duration_ms == 5_000
        assert first.music is None
        heading = next(e for e in first.elements if isinstance(e, TextElement))
        assert heading.text == "Film"

    def test_a_page_that_is_touched_keeps_its_name_and_its_heading(self) -> None:
        project, title = made(13)
        first = pages_of(project, title.id)[0]
        first.name = "Début"
        heading = next(e for e in first.elements if isinstance(e, TextElement))
        heading.text = "Mes chapitres"
        title.chapters.insert(1, Chapter(time_ms=1_000, name="Nouveau"))  # every page shifts
        apply_update(project, plan_update(project, title.id, measure=narrow))
        assert first.name == "Début" and heading.text == "Mes chapitres"
        assert named(first, "Nouveau") is not None

    def test_the_grid_of_a_set_is_the_one_of_its_first_page(self) -> None:
        project, title = made(13)
        pages = pages_of(project, title.id)
        pages[-1].chapter_pages = ChapterPages(title_id=title.id, columns=1, rows=1)
        grow(title)
        updated(project, title)
        pages = pages_of(project, title.id)
        assert [len(chapter_buttons(page)) for page in pages] == [6, 6, 2]
        assert pages[0].chapter_pages == ChapterPages(title_id=title.id, columns=3, rows=2)

    def test_the_button_that_goes_back_is_not_touched(self) -> None:
        project, title = made(7)
        other = project_of().menus[0]
        project.add_menu(other)
        first, second = pages_of(project, title.id)
        for page in (first, second):
            retour = named(page, "Retour")
            retour.label = "Sortir"
            retour.rect = Rect(100, 1000, 200, 60)
            retour.actions = [Action(kind=ActionKind.JUMP_MENU, menu_id=other.id)]
        before = [copy.deepcopy(named(page, "Sortir")) for page in (first, second)]
        grow(title, 6)
        updated(project, title)
        # the first page is not touched; on the second the arrows of the buttons are made again
        assert named(first, "Sortir") == before[0]
        assert replace(named(second, "Sortir"), navigation=Navigation()) == replace(
            before[1], navigation=Navigation()
        )
        # the page that was added goes back where the first one does, and is called the same
        third = pages_of(project, title.id)[2]
        assert named(third, "Sortir").actions[0].menu_id == other.id
        assert named(third, "Sortir").rect == Rect(100, 1000, 200, 60)

    def test_a_button_made_by_hand_stays_with_its_arrows(self) -> None:
        project, title = made(7)
        second = pages_of(project, title.id)[1]
        bonus = Button(label="Bonus", rect=Rect(160, 960, 300, 60), actions=[])
        last = chapter_buttons(second)[-1]
        bonus.navigation = Navigation(up=last.id)
        second.elements.append(bonus)
        before = copy.deepcopy(bonus)
        grow(title)
        updated(project, title)
        assert bonus == before and second.elements[-1] is bonus

    def test_the_arrows_of_a_button_made_by_hand_to_a_button_that_goes_are_cleared(self) -> None:
        project, title = made(8)
        second = pages_of(project, title.id)[1]
        gone = chapter_buttons(second)[-1]
        bonus = Button(label="Bonus", rect=Rect(160, 960, 300, 60), actions=[])
        bonus.navigation = Navigation(up=gone.id, left=chapter_buttons(second)[0].id)
        second.elements.append(bonus)
        title.chapters.pop()
        plan = plan_update(project, title.id, measure=narrow)
        # the plan itself says so: whoever carries it out does not have to find the arrow
        (change,) = [c for e in plan.edits for c in e.changes if c.element_id == bonus.id]
        assert change.field == "navigation"
        assert change.value == Navigation(left=chapter_buttons(second)[0].id)
        apply_update(project, plan)
        assert bonus.navigation.up is None
        assert bonus.navigation.left == chapter_buttons(second)[0].id
        assert issues(project) == []

    def test_the_default_button_the_user_chose_stays_when_it_is_there(self) -> None:
        project, title = made(7)
        first = pages_of(project, title.id)[0]
        first.default_button_id = named(first, "Retour").id
        grow(title, 6)
        updated(project, title)
        assert first.default_button_id == named(first, "Retour").id

    def test_a_page_that_nothing_changes_is_the_same_object_with_the_same_content(self) -> None:
        project, title = made(13)
        first, _, third = pages_of(project, title.id)
        saved = snapshot(first)
        title.chapters.pop()
        updated(project, title)
        assert snapshot(first) == saved and third not in project.menus

    def test_the_arrows_a_user_drew_on_a_page_that_is_not_touched_stay(self) -> None:
        project, title = made(13)
        first = pages_of(project, title.id)[0]
        buttons = chapter_buttons(first)
        buttons[0].navigation = Navigation(right=buttons[3].id, down=buttons[5].id)
        saved = snapshot(first)
        title.chapters.pop()
        updated(project, title)
        assert snapshot(first) == saved

    def test_chapter_buttons_do_not_share_anything_with_the_plan(self) -> None:
        project, title = made(7)
        grow(title)
        plan = plan_update(project, title.id, measure=narrow)
        apply_update(project, plan)
        [(_, added)] = plan.edits[0].add
        second = pages_of(project, title.id)[1]
        placed = second.get_button(added.id)
        assert placed is not None and placed is not added
        placed.label = "autre"
        assert added.label != "autre"

    def test_a_chapter_button_that_other_titles_play_is_left_alone(self) -> None:
        project, title = made(7)
        other = film(4, name="Bonus")
        project.add_title(other)
        second = pages_of(project, title.id)[1]
        own = Button(
            label="Bonus 2",
            rect=Rect(160, 960, 300, 60),
            actions=[Action(kind=ActionKind.PLAY_CHAPTER, title_id=other.id, chapter_number=2)],
        )
        second.elements.append(own)
        before = copy.deepcopy(own)
        grow(title)
        updated(project, title)
        assert own == before and labels(second).count("Bonus 2") == 1

    def test_a_button_with_two_actions_is_not_a_chapter_button(self) -> None:
        project, title = made(7)
        second = pages_of(project, title.id)[1]
        both = Button(
            label="Deux",
            rect=Rect(160, 960, 300, 60),
            actions=[
                Action(kind=ActionKind.PLAY_CHAPTER, title_id=title.id, chapter_number=2),
                Action(kind=ActionKind.JUMP_MENU, menu_id=project.menus[0].id),
            ],
        )
        second.elements.append(both)
        before = copy.deepcopy(both)
        grow(title)
        updated(project, title)
        assert both == before


class TestTheLookOfWhatIsNew:
    def test_a_button_that_stays_keeps_the_style_the_user_gave_it(self) -> None:
        project, title = made(7)
        first, _ = pages_of(project, title.id)
        restyle(first, RED, SERIF)
        saved = [(copy.deepcopy(b.style), copy.deepcopy(b.font)) for b in chapter_buttons(first)]
        grow(title, 6)
        updated(project, title)
        assert [(b.style, b.font) for b in chapter_buttons(first)] == saved

    def test_a_new_button_takes_the_look_of_the_button_that_has_its_rank_on_the_page_before(
        self,
    ) -> None:
        project, title = made(13)
        first, second, _ = pages_of(project, title.id)
        restyle(first, RED, SERIF)
        restyle(second, BLUE, SANS)
        project.menus.remove(pages_of(project, title.id)[2])
        title.chapters.pop()
        grow(title, 3)  # 15 chapters: the second page is full, a third page has three buttons
        updated(project, title)
        third = pages_of(project, title.id)[2]
        for button in chapter_buttons(third):
            assert button.style == BLUE and button.font.family == SANS.family

    def test_a_button_put_on_a_page_that_stays_takes_the_look_of_the_page_before(self) -> None:
        project, title = made(8)
        first, second = pages_of(project, title.id)
        restyle(first, RED, SERIF)
        restyle(second, BLUE, SANS)
        grow(title)  # the second page gets its third button: rank 2, like the third of the first
        updated(project, title)
        added = chapter_buttons(second)[2]
        assert added.style == RED and added.font.family == SERIF.family

    def test_a_button_of_a_rank_that_no_page_before_has_takes_the_first_button_that_was_made(
        self,
    ) -> None:
        project, title = made(2)
        [only] = pages_of(project, title.id)
        restyle(only, RED, SERIF)
        grow(title, 2)
        updated(project, title)
        for button in chapter_buttons(only):
            assert button.style == RED and button.font.family == SERIF.family

    def test_the_arrows_that_are_new_take_the_look_of_the_ones_that_exist(self) -> None:
        project, title = made(13)
        first, second, third = pages_of(project, title.id)
        for page in (first, second, third):
            for button in page.buttons():
                if button.label in ("Précédent", "Suivant"):
                    button.style, button.font = copy.deepcopy(BLUE), copy.deepcopy(SERIF)
        grow(title, 6)
        updated(project, title)
        last = pages_of(project, title.id)[3]
        previous = named(last, "Précédent")
        assert previous.style == BLUE and previous.font.family == SERIF.family
        following = named(third, "Suivant")  # the third page was the last: it had none before
        assert following.style == BLUE and following.font.family == SERIF.family

    def test_the_first_arrow_of_a_set_takes_the_look_of_the_button_that_goes_back(self) -> None:
        project, title = made(6)
        [only] = pages_of(project, title.id)
        retour = named(only, "Retour")
        retour.style, retour.font = copy.deepcopy(RED), copy.deepcopy(SERIF)
        grow(title)
        updated(project, title)
        first, second = pages_of(project, title.id)
        assert named(first, "Suivant").style == RED
        assert named(second, "Précédent").style == RED
        assert named(second, "Retour").style == RED


class TestThumbnails:
    def test_pages_with_thumbnails_give_a_picture_to_the_new_buttons(self) -> None:
        options = ChapterMenuOptions(thumbnails=True)
        project, title = made(7, options, step_ms=60_000)
        grow(title, 6)
        updated(project, title)
        for page in pages_of(project, title.id):
            for button in chapter_buttons(page):
                assert button.thumbnail_title_id == title.id
        # the instant is the one of the generator: a moment after the start of the chapter
        last = chapter_buttons(pages_of(project, title.id)[2])[-1]
        assert last.thumbnail_time_ms == title.sorted_chapters()[-1].time_ms + 1000

    def test_pages_without_thumbnails_stay_without(self) -> None:
        project, title = made(7)
        grow(title, 6)
        updated(project, title)
        assert all(
            b.thumbnail_title_id is None
            for page in pages_of(project, title.id)
            for b in page.buttons()
        )

    def test_an_instant_the_user_chose_inside_the_chapter_stays(self) -> None:
        project, title = made(7, ChapterMenuOptions(thumbnails=True), step_ms=60_000)
        button = chapter_buttons(pages_of(project, title.id)[0])[2]
        button.thumbnail_time_ms = 2 * 60_000 + 30_000  # inside chapter 3
        grow(title)
        updated(project, title)
        assert button.thumbnail_time_ms == 150_000

    def test_an_instant_that_the_chapter_no_longer_contains_is_moved_to_where_it_starts(
        self,
    ) -> None:
        project, title = made(7, ChapterMenuOptions(thumbnails=True), step_ms=60_000)
        button = chapter_buttons(pages_of(project, title.id)[0])[2]
        title.chapters[2].time_ms = 150_000  # the chapter now starts after the old instant
        updated(project, title)
        assert button.thumbnail_time_ms == 151_000

    def test_an_instant_after_the_end_of_the_chapter_is_moved(self) -> None:
        project, title = made(7, ChapterMenuOptions(thumbnails=True), step_ms=60_000)
        button = chapter_buttons(pages_of(project, title.id)[0])[2]
        button.thumbnail_time_ms = 150_000  # inside chapter 3, from 120 to 180 seconds
        title.chapters.insert(3, Chapter(time_ms=130_000))  # chapter 3 now ends at 130 s
        updated(project, title)
        assert button.actions[0].chapter_number == 3 and button.thumbnail_time_ms == 121_000

    def test_an_instant_at_the_very_end_of_the_chapter_is_already_the_next_one(self) -> None:
        project, title = made(7, ChapterMenuOptions(thumbnails=True), step_ms=60_000)
        button = chapter_buttons(pages_of(project, title.id)[0])[2]
        button.thumbnail_time_ms = 180_000  # where chapter 4 starts
        updated(project, title)
        assert button.thumbnail_time_ms == 121_000

    def test_the_first_instant_of_the_chapter_is_inside_it(self) -> None:
        project, title = made(7, ChapterMenuOptions(thumbnails=True), step_ms=60_000)
        button = chapter_buttons(pages_of(project, title.id)[0])[2]
        button.thumbnail_time_ms = 120_000
        assert plan_update(project, title.id, measure=narrow).is_empty

    def test_the_end_of_the_last_chapter_is_not_a_limit(self) -> None:
        project, title = made(7, ChapterMenuOptions(thumbnails=True), step_ms=60_000)
        last = chapter_buttons(pages_of(project, title.id)[1])[0]
        last.thumbnail_time_ms = 10 * 60_000
        assert plan_update(project, title.id, measure=narrow).is_empty

    def test_a_picture_of_another_title_is_not_changed(self) -> None:
        project, title = made(7, ChapterMenuOptions(thumbnails=True), step_ms=60_000)
        other = film(3, name="Autre")
        project.add_title(other)
        button = chapter_buttons(pages_of(project, title.id)[0])[1]
        button.thumbnail_title_id, button.thumbnail_time_ms = other.id, 999_999
        grow(title)
        updated(project, title)
        assert (button.thumbnail_title_id, button.thumbnail_time_ms) == (other.id, 999_999)

    def test_a_button_without_picture_in_pages_that_show_pictures_gets_one(self) -> None:
        project, title = made(7, ChapterMenuOptions(thumbnails=True), step_ms=60_000)
        button = chapter_buttons(pages_of(project, title.id)[0])[4]
        button.thumbnail_title_id = None
        updated(project, title)
        assert button.thumbnail_title_id == title.id and button.thumbnail_time_ms == 241_000


class TestRefusals:
    def test_a_title_that_does_not_exist(self) -> None:
        project, _ = made(7)
        with pytest.raises(ChapterMenuError, match="existe pas"):
            plan_update(project, "absent")

    def test_a_title_without_pages(self) -> None:
        title = film(7)
        project = project_of(title)
        with pytest.raises(ChapterMenuError, match="pas de menu de chapitres à mettre à jour"):
            plan_update(project, title.id)

    def test_a_title_that_is_a_slot(self) -> None:
        project, title = made(7)
        title.source_path = None
        with pytest.raises(ChapterMenuError, match="pas encore de vidéo"):
            plan_update(project, title.id)

    def test_a_file_without_video(self) -> None:
        project, title = made(7)
        title.media = MediaInfo(path=title.source_path, duration_ms=1000, video=None)  # type: ignore[arg-type]
        with pytest.raises(ChapterMenuError, match="ne contient pas de vidéo"):
            plan_update(project, title.id)

    def test_fewer_than_two_chapters(self) -> None:
        project, title = made(7)
        del title.chapters[1:]
        with pytest.raises(ChapterMenuError, match="au moins deux chapitres"):
            plan_update(project, title.id)

    def test_nothing_is_changed_by_a_refusal(self) -> None:
        project, title = made(7)
        del title.chapters[1:]
        before = copy.deepcopy(project)
        with pytest.raises(ChapterMenuError):
            plan_update(project, title.id)
        assert project == before

    def test_a_title_whose_file_has_a_video_is_accepted(self) -> None:
        project, title = made(7)
        title.media = MediaInfo(
            path=title.source_path,  # type: ignore[arg-type]
            duration_ms=900_000,
            video=VideoStreamInfo(width=1920, height=1080),
        )
        assert plan_update(project, title.id, measure=narrow).is_empty


class TestTheLanguageOfTheLabels:
    """A chapter that has no name is called "Chapitre n" in the language of the interface of whoever
    made the pages: the pages are the same in another language, and they are not out of date.
    """

    LANGUAGES = ("fr", "en", "de", "es", "it", "pl")

    @pytest.mark.usefixtures("language")
    @pytest.mark.parametrize("made_in", LANGUAGES)
    @pytest.mark.parametrize("seen_in", LANGUAGES)
    def test_pages_made_in_one_language_are_up_to_date_in_another(
        self, made_in: str, seen_in: str
    ) -> None:
        assert i18n.install(made_in) == made_in
        project, title = made(7)
        i18n.install(seen_in)
        assert "menu.chapters_stale" not in issues(project)
        assert plan_update(project, title.id, measure=narrow).is_empty

    @pytest.mark.usefixtures("language")
    @pytest.mark.parametrize(("made_in", "seen_in"), [("fr", "en"), ("de", "it"), ("es", "fr")])
    def test_a_chapter_that_is_added_has_a_label_in_the_language_of_the_update(
        self, made_in: str, seen_in: str
    ) -> None:
        i18n.install(made_in)
        project, title = made(7)
        second = pages_of(project, title.id)[1]
        old = labels(second)
        i18n.install(seen_in)
        grow(title)
        updated(project, title)
        # what was there is not rewritten, what is new is in the language that updates
        new = tr("Chapitre {number}").format(number=8)
        assert [label for label in labels(second) if label != new] == old
        assert chapter_buttons(second)[1].label == new != chapter_buttons(second)[0].label

    @pytest.mark.usefixtures("language")
    def test_a_chapter_that_gets_a_name_has_it_whatever_the_language(self) -> None:
        i18n.install("de")
        project, title = made(7)
        i18n.install("en")
        title.chapters[1].name = "Intro"
        assert "menu.chapters_stale" in issues(project)
        updated(project, title)
        assert chapter_buttons(pages_of(project, title.id)[0])[1].label == "Intro"
        assert "menu.chapters_stale" not in issues(project)

    @pytest.mark.usefixtures("language")
    def test_a_chapter_that_loses_its_name_has_the_label_of_the_language_of_the_update(
        self,
    ) -> None:
        i18n.install("fr")
        project, title = made(7, names=["", "Intro"])
        i18n.install("it")
        title.chapters[1].name = ""
        updated(project, title)
        assert chapter_buttons(pages_of(project, title.id)[0])[1].label == "Capitolo 2"

    @pytest.mark.usefixtures("language")
    def test_a_chapter_edited_in_another_language_makes_the_pages_out_of_date(self) -> None:
        i18n.install("es")
        project, title = made(7)
        i18n.install("de")
        assert "menu.chapters_stale" not in issues(project)
        grow(title)
        [issue] = [i for i in validate_project(project) if i.code == "menu.chapters_stale"]
        assert "1 Kapitel ohne Schaltfläche" in issue.message

    @pytest.mark.usefixtures("language")
    def test_the_update_of_pages_in_the_wrong_language_is_nothing_to_do(self) -> None:
        i18n.install("en")
        project, title = made(13)
        i18n.install("fr")
        before = copy.deepcopy(project)
        assert plan_update(project, title.id, measure=narrow).is_empty
        assert project == before


class TestPagesOfATemplateSlot:
    def test_a_title_without_video_is_left_alone_by_the_check(self) -> None:
        project, title = made(7)
        title.source_path = None
        grow(title)
        assert "menu.chapters_stale" not in issues(project)


THICK = ButtonStyle(
    normal=StateStyle(
        fill="#00AA00FF", border_color="#FFFFFFFF", border_width=60, text_color="#FFFFFFFF"
    )
)


class TestTheLookOfANewPage:
    def test_each_button_takes_the_look_of_the_button_of_its_rank_and_is_cut_to_its_room(
        self,
    ) -> None:
        names = ["Un chapitre dont le nom est vraiment beaucoup trop long pour sa case " * 2] * 20
        project, title = made(8, names=names)
        first, second = pages_of(project, title.id)
        ranks = chapter_buttons(second)
        ranks[0].style, ranks[0].font = copy.deepcopy(RED), copy.deepcopy(SERIF)
        ranks[1].style, ranks[1].font = copy.deepcopy(THICK), copy.deepcopy(SANS)
        grow(title, 6)
        for chapter in title.chapters[8:]:
            chapter.name = names[0]
        updated(project, title)
        third = pages_of(project, title.id)[2]
        new = chapter_buttons(third)
        assert [b.actions[0].chapter_number for b in new] == [13, 14]
        assert (new[0].style, new[0].font.family) == (RED, SERIF.family)
        assert (new[1].style, new[1].font.family) == (THICK, SANS.family)
        # the ranks that the second page did not have come from the first page, not restyled
        assert chapter_buttons(second)[2].style == chapter_buttons(first)[2].style
        # every label that the update writes fits the room of its button, with the look it gets
        written = [*chapter_buttons(third), *chapter_buttons(second)[2:]]
        assert len(written) == 6
        for button in written:
            assert narrow(button.label, button.font) <= room(button), button.label
        assert len(new[1].label) < len(new[0].label)  # the thick border leaves less room

    def test_the_background_and_the_heading_are_those_of_the_last_page(self) -> None:
        project, title = made(12)
        first, second = pages_of(project, title.id)
        first.background.color = "#111111FF"
        second.background.color = "#222222FF"
        heading = next(e for e in second.elements if isinstance(e, TextElement))
        heading.font, heading.color = FontStyle(family="Courier", size=72), "#00FF00FF"
        grow(title)
        updated(project, title)
        third = pages_of(project, title.id)[2]
        new = next(e for e in third.elements if isinstance(e, TextElement))
        assert third.background.color == "#222222FF"
        assert (new.font.family, new.color) == ("Courier", "#00FF00FF")
        assert new.text == "Film"

    def test_the_music_of_the_pages_is_not_taken(self) -> None:
        project, title = made(12)
        for page in pages_of(project, title.id):
            page.music = MenuMusic(path=project.menus[0].music.path, duration_ms=5_000)  # type: ignore[union-attr]
        grow(title)
        updated(project, title)
        assert pages_of(project, title.id)[2].music is None

    def test_the_button_that_goes_back_of_a_new_page_is_not_in_a_group(self) -> None:
        project, title = made(12)
        retour = named(pages_of(project, title.id)[0], "Retour")
        retour.group_id = "groupe"
        grow(title)
        updated(project, title)
        third = pages_of(project, title.id)[2]
        copied = named(third, "Retour")
        assert copied.group_id is None and copied.id != retour.id
        assert [e.group_id for e in third.elements] == [None] * len(third.elements)

    def test_the_new_page_is_new_all_through(self) -> None:
        project, title = made(12)
        grow(title)
        updated(project, title)
        ids = [element.id for page in project.menus for element in page.elements]
        assert len(ids) == len(set(ids))
        assert len({page.id for page in project.menus}) == len(project.menus)


class TestPagesWithoutGeneratedButtons:
    def test_they_get_them_back_with_the_look_of_the_first_button_of_the_last_page(self) -> None:
        project, title = made(5)
        apply_video_format(project, VideoFormat.HD_720)
        [only] = pages_of(project, title.id)
        mine = Button(
            label="Mon bouton",
            rect=Rect(10, 10, 100, 40),
            style=ButtonStyle(
                normal=StateStyle(fill="#336699FF", border_color="#FFFFFFFF", border_width=6)
            ),
            font=FontStyle(family="Courier", size=24),
        )
        only.elements = [e for e in only.elements if not isinstance(e, Button)] + [mine]
        only.default_button_id = None
        grow(title)
        updated(project, title)
        new = chapter_buttons(only)
        assert len(new) == 6 and "Retour" not in labels(only)  # the update never adds a Back
        assert all(b.style.normal.fill == "#336699FF" for b in new)
        assert {b.style.normal.border_width for b in new} == {6}
        assert {b.font.family for b in new} == {"Courier"}
        assert all(b.rect.right <= 1280 and b.rect.bottom <= 720 for b in only.buttons())


class TestPagesOfAnotherSize:
    @pytest.mark.parametrize("which", [0, -1], ids=["the first page", "the last page"])
    def test_a_page_taken_down_to_720_stays_in_720_and_the_new_ones_are_the_disc_size(
        self, which: int
    ) -> None:
        project, title = made(7, step_ms=60_000)
        pages = pages_of(project, title.id)
        low = scaled_menu(pages[which], MenuResolution.HD_720)
        project.menus[project.menus.index(pages[which])] = low
        before = [b.rect for b in low.buttons()]
        grow(title, 6)
        updated(project, title)
        first, second, third = pages_of(project, title.id)
        assert third.resolution is MenuResolution.HD_1080
        assert (first if which == 0 else second).resolution is MenuResolution.HD_720
        if which == 0:
            assert [b.rect for b in first.buttons()] == before  # not moved to 1080 cells
        # the new page is in 1080: its buttons are as big as those of the first page of a disc
        assert named(third, "Retour").rect == Rect(810, 830, 300, 90)
        new = chapter_buttons(third)[0]
        assert abs(new.font.size - 40) <= 1 and new.rect.width <= 760  # 27 of 720 and back: 41
        assert all(b.rect.right <= 1920 and b.rect.bottom <= 1080 for b in third.buttons())
        low_buttons = low.buttons()
        assert all(b.rect.right <= 1280 and b.rect.bottom <= 720 for b in low_buttons)
