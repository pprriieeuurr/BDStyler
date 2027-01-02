"""The update of the pages of a chapter menu: pages added and taken away, buttons rewritten, and
the result the same as a menu generated again (issue 16, since 2.2.0). What stays is in
``test_chapter_menu_update_stays.py``.
"""

from __future__ import annotations

import copy
from collections.abc import Callable
from typing import Any

import pytest

from bdstyler.core.chapter_menu_update import apply_update, plan_update
from bdstyler.core.chapter_menus import ChapterMenuOptions
from bdstyler.core.menu_scaling import scaled_menu
from bdstyler.core.video_format import apply_video_format
from bdstyler.i18n import tr
from bdstyler.models import (
    Action,
    ActionKind,
    Button,
    Chapter,
    MenuResolution,
    Project,
    Rect,
    Role,
    Title,
    VideoFormat,
    button_role,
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
    regenerated,
    shape,
    updated,
)


def made(chapters: int, **film_arguments: Any) -> tuple[Project, Title]:
    """A project with a title of ``chapters`` chapters and its pages, in a grid of 3 x 2."""
    title = film(chapters, **film_arguments)
    project = project_of(title)
    pages_for(project, title, measure=narrow)
    return project, title


def numbers(project: Project, title: Title) -> list[list[int]]:
    """The number of the chapter that each chapter button of each page plays (0: the start)."""
    return [
        [
            b.actions[0].chapter_number if b.actions[0].kind is ActionKind.PLAY_CHAPTER else 0
            for b in chapter_buttons(page)
        ]
        for page in pages_of(project, title.id)
    ]


def issues(project: Project) -> list[str]:
    return [issue.code for issue in validate_project(project)]


def after(title: Title, count: int = 1) -> list[Chapter]:
    """``count`` chapters one second apart, all after the last chapter of the title."""
    last = max(chapter.time_ms for chapter in title.chapters)
    return [Chapter(time_ms=last + 1000 * (n + 1)) for n in range(count)]


class TestAChapterIsAdded:
    def test_it_goes_where_there_is_room_and_nothing_else_changes(self) -> None:
        project, title = made(7)
        title.chapters += after(title)
        plan = plan_update(project, title.id, measure=narrow)
        assert not plan.add_pages and not plan.remove_pages and not plan.is_empty
        [edit] = plan.edits  # the second page only
        assert edit.menu_id == pages_of(project, title.id)[1].id
        [(_, button)] = edit.add
        assert button.actions[0].chapter_number == 8
        assert button.label == tr("Chapitre {number}").format(number=8)
        assert not edit.remove
        # the page has a button more: the arrows of its buttons are computed again, and no more
        assert {change.field for change in edit.changes} == {"navigation"}

    def test_the_new_buttons_have_the_outline_and_the_shadow_of_the_others(self) -> None:
        project, title = made(6)  # one page, full: a second one is made
        for button in pages_of(project, title.id)[0].buttons():
            button.style.text_outline_width, button.style.text_shadow = 3, True
        title.chapters += after(title)
        updated(project, title)
        assert len(pages_of(project, title.id)) == 2
        for page in pages_of(project, title.id):
            for button in page.buttons():
                style = button.style
                assert (style.text_outline_width, style.text_shadow) == (3, True), button.label

    def test_the_new_button_is_in_the_cell_after_the_last_one(self) -> None:
        project, title = made(7)
        before = pages_of(project, title.id)[1].buttons()[0].rect
        title.chapters += after(title)
        updated(project, title)
        second = chapter_buttons(pages_of(project, title.id)[1])
        assert numbers(project, title) == [[1, 2, 3, 4, 5, 6], [7, 8]]
        assert second[0].rect == before
        assert second[1].rect.x > before.x and second[1].rect.y == before.y

    def test_the_first_page_is_not_touched_by_a_chapter_that_goes_to_the_second(self) -> None:
        project, title = made(7)
        first = pages_of(project, title.id)[0]
        before = copy.deepcopy(first)
        title.chapters += after(title)
        updated(project, title)
        assert first == before

    def test_a_third_page_follows_the_second_when_it_is_full(self) -> None:
        project, title = made(12)
        other = project_of().menus[0]  # a menu of the user's after the pages stays after them
        project.add_menu(other)
        title.chapters += after(title)
        plan = plan_update(project, title.id, measure=narrow)
        [(index, _)] = plan.add_pages
        assert index == project.menus.index(pages_of(project, title.id)[1]) + 1
        apply_update(project, plan)
        first, _, third = pages_of(project, title.id)
        assert project.menus[-1] is other and project.menus[-2] is third
        assert numbers(project, title) == [[1, 2, 3, 4, 5, 6], [7, 8, 9, 10, 11, 12], [13]]
        assert third.name == tr("Page {number} — {title}").format(title="Film", number=3)
        assert third.chapter_pages == first.chapter_pages
        assert issues(project) == []

    def test_the_pages_are_linked_the_new_one_included(self) -> None:
        project, title = made(12)
        title.chapters += after(title)
        updated(project, title)
        first, second, third = pages_of(project, title.id)
        for page, wanted in ((first, ("Suivant",)), (second, ("Précédent", "Suivant"))):
            assert [b.label for b in page.buttons() if b.label in ("Précédent", "Suivant")] == [
                *wanted
            ]
        assert "Suivant" not in labels(third) and "Précédent" in labels(third)
        assert named(first, "Suivant").actions[0].menu_id == second.id
        assert named(second, "Suivant").actions[0].menu_id == third.id
        assert named(second, "Précédent").actions[0].menu_id == first.id
        assert named(third, "Précédent").actions[0].menu_id == second.id
        assert all(
            named(page, "Retour").actions[0].menu_id is None for page in (first, second, third)
        )

    def test_the_new_page_goes_back_where_the_first_one_does(self) -> None:
        project, title = made(12)
        main = project.menus[0]
        other = project_of().menus[0]
        project.add_menu(other)
        retour = named(pages_of(project, title.id)[0], "Retour")
        retour.actions = [Action(kind=ActionKind.JUMP_MENU, menu_id=other.id)]
        assert main.id != other.id
        title.chapters += after(title)
        updated(project, title)
        third = pages_of(project, title.id)[2]
        copied = named(third, "Retour")
        assert copied.actions[0].menu_id == other.id
        assert copied.id != retour.id and copied.rect == retour.rect

    def test_every_button_of_the_new_page_is_reachable_and_it_has_a_default(self) -> None:
        project, title = made(12)
        title.chapters += after(title)
        updated(project, title)
        third = pages_of(project, title.id)[2]
        assert third.reachable_buttons() == {b.id for b in third.buttons()}
        assert third.default_button_id == chapter_buttons(third)[0].id

    def test_two_pages_at_once(self) -> None:
        project, title = made(6)
        title.chapters += after(title, 7)
        plan = plan_update(project, title.id, measure=narrow)
        assert [index for index, _ in plan.add_pages] == [2, 3]
        apply_update(project, plan)
        assert len(pages_of(project, title.id)) == 3 and issues(project) == []
        assert numbers(project, title) == [[1, 2, 3, 4, 5, 6], [7, 8, 9, 10, 11, 12], [13]]

    def test_a_single_page_that_grows_into_two(self) -> None:
        project, title = made(6)
        title.chapters += after(title)
        updated(project, title)
        first, second = pages_of(project, title.id)
        assert named(first, "Suivant").actions[0].menu_id == second.id
        assert named(second, "Précédent").actions[0].menu_id == first.id
        assert issues(project) == []


class TestChaptersAreDeleted:
    def test_the_last_page_goes_when_it_has_no_chapter_left(self) -> None:
        project, title = made(13)
        third = pages_of(project, title.id)[2]
        title.chapters.pop()
        plan = plan_update(project, title.id, measure=narrow)
        assert plan.remove_pages == (third.id,) and not plan.add_pages
        apply_update(project, plan)
        _, second = pages_of(project, title.id)
        assert third not in project.menus and "Suivant" not in labels(second)
        assert issues(project) == []
        assert numbers(project, title) == [[1, 2, 3, 4, 5, 6], [7, 8, 9, 10, 11, 12]]

    def test_two_pages_go_at_once_the_last_one_first(self) -> None:
        project, title = made(13)
        _, second, third = pages_of(project, title.id)
        del title.chapters[6:]
        plan = plan_update(project, title.id, measure=narrow)
        assert plan.remove_pages == (third.id, second.id)
        apply_update(project, plan)
        [only] = pages_of(project, title.id)
        assert labels(only) == [tr("Chapitre {number}").format(number=n) for n in range(1, 7)] + [
            "Retour"
        ]
        assert issues(project) == []

    def test_buttons_go_from_a_page_that_stays(self) -> None:
        project, title = made(10)
        del title.chapters[8:]
        plan = plan_update(project, title.id, measure=narrow)
        [edit] = plan.edits
        assert len(edit.remove) == 2 and not plan.remove_pages
        apply_update(project, plan)
        assert numbers(project, title) == [[1, 2, 3, 4, 5, 6], [7, 8]]
        second = pages_of(project, title.id)[1]
        # nothing leads to a button that is gone, and the default button is still there
        gone = set(edit.remove)
        assert all(not gone & set(b.navigation.targets()) for b in second.buttons())
        assert second.get_button(second.default_button_id) is not None

    def test_the_default_button_that_goes_is_replaced_by_the_first_chapter(self) -> None:
        project, title = made(10)
        second = pages_of(project, title.id)[1]
        last = chapter_buttons(second)[-1]
        second.default_button_id = last.id
        del title.chapters[9:]
        updated(project, title)
        assert [b.actions[0].chapter_number for b in chapter_buttons(second)] == [7, 8, 9]
        assert second.default_button_id == chapter_buttons(second)[0].id

    def test_the_button_that_leads_to_nothing_any_more_is_not_asked_for(self) -> None:
        project, title = made(7)
        assert "action.chapter_range" not in issues(project)
        del title.chapters[5:]
        assert "action.chapter_range" in issues(project)
        updated(project, title)
        assert "action.chapter_range" not in issues(project)
        assert issues(project) == []

    def test_the_first_page_never_goes_the_title_keeps_two_chapters(self) -> None:
        project, title = made(13)
        del title.chapters[2:]
        updated(project, title)
        [only] = pages_of(project, title.id)
        assert len(chapter_buttons(only)) == 2 and "Suivant" not in labels(only)
        assert issues(project) == []


class TestTheStartOfTheTitle:
    def test_a_first_chapter_after_the_start_gets_a_button_for_the_start(self) -> None:
        project, title = made(8)
        title.chapters[0].time_ms = 5_000
        plan = plan_update(project, title.id, measure=narrow)
        apply_update(project, plan)
        first = pages_of(project, title.id)[0]
        start = chapter_buttons(first)[0]
        assert start.actions[0].kind is ActionKind.JUMP_TITLE
        assert start.label == tr("Depuis le début")
        assert numbers(project, title) == [[0, 1, 2, 3, 4, 5], [6, 7, 8]]
        assert issues(project) == []

    def test_the_start_button_is_in_the_first_cell_and_every_chapter_moves_one_cell(self) -> None:
        project, title = made(8)
        cells = [b.rect for b in chapter_buttons(pages_of(project, title.id)[0])]
        title.chapters[0].time_ms = 5_000
        updated(project, title)
        first = chapter_buttons(pages_of(project, title.id)[0])
        assert [b.rect for b in first] == cells
        assert [b.actions[0].chapter_number for b in first[1:]] == [1, 2, 3, 4, 5]

    def test_it_goes_when_the_first_chapter_is_back_at_the_start(self) -> None:
        project, title = made(8, first_ms=5_000)
        assert chapter_buttons(pages_of(project, title.id)[0])[0].label == tr("Depuis le début")
        title.chapters[0].time_ms = 0
        updated(project, title)
        assert numbers(project, title) == [[1, 2, 3, 4, 5, 6], [7, 8]]
        assert tr("Depuis le début") not in [
            b.label for page in pages_of(project, title.id) for b in page.buttons()
        ]
        assert issues(project) == []

    def test_a_page_goes_with_the_start_button_that_made_it_necessary(self) -> None:
        project, title = made(6, first_ms=5_000)  # the start and six chapters: two pages
        assert len(pages_of(project, title.id)) == 2
        title.chapters[0].time_ms = 0
        plan = plan_update(project, title.id, measure=narrow)
        assert len(plan.remove_pages) == 1
        apply_update(project, plan)
        assert len(pages_of(project, title.id)) == 1 and issues(project) == []

    def test_the_label_the_user_gave_to_the_start_button_stays(self) -> None:
        project, title = made(8, first_ms=5_000)
        start = chapter_buttons(pages_of(project, title.id)[0])[0]
        start.label = "Tout voir"
        title.chapters += after(title)
        updated(project, title)
        assert start.label == "Tout voir"


class TestWhatIsRewritten:
    def test_a_chapter_renamed_changes_the_label_of_its_button_only(self) -> None:
        project, title = made(7)
        title.chapters[2].name = "Le départ"
        plan = plan_update(project, title.id, measure=narrow)
        [edit] = plan.edits
        [change] = edit.changes
        assert (change.field, change.value) == ("label", "Le départ")
        apply_update(project, plan)
        assert labels(pages_of(project, title.id)[0])[2] == "Le départ"
        assert issues(project) == []

    def test_chapters_that_change_places_take_their_buttons_in_time_order(self) -> None:
        project, title = made(4)
        for chapter, name in zip(title.chapters, ("A", "B", "C", "D"), strict=True):
            chapter.name = name
        updated(project, title)
        title.chapters[0].time_ms, title.chapters[3].time_ms = 30_000, 0
        updated(project, title)
        (page,) = pages_of(project, title.id)
        assert labels(page)[:4] == ["D", "B", "C", "A"]
        assert [b.actions[0].chapter_number for b in chapter_buttons(page)] == [1, 2, 3, 4]

    def test_a_name_too_long_for_its_button_is_cut_with_the_measure_that_is_given(self) -> None:
        project, title = made(7)
        title.chapters[
            1
        ].name = "Un nom beaucoup trop long pour tenir dans un bouton de cette taille"
        updated(project, title)
        label = pages_of(project, title.id)[0].buttons()[1].label
        assert label.endswith("…") and title.chapters[1].name.startswith(label[:-1])
        assert (
            narrow(label, project.menus[0].buttons()[0].font) <= 480
        )  # the room of a cell, scaled

    def test_a_label_cut_by_another_measure_is_taken_as_it_is(self) -> None:
        project, title = made(7)
        title.chapters[
            1
        ].name = "Un nom beaucoup trop long pour tenir dans un bouton de cette taille"
        updated(project, title)
        cut = pages_of(project, title.id)[0].buttons()[1].label
        assert plan_update(project, title.id, measure=lambda text, font: 5.0 * len(text)).is_empty
        assert pages_of(project, title.id)[0].buttons()[1].label == cut

    def test_a_label_that_is_nothing_but_an_ellipsis_shows_the_name_when_some_of_it_fits(
        self,
    ) -> None:
        project, title = made(7)
        title.chapters[1].name = "Intro"
        updated(project, title)
        button = pages_of(project, title.id)[0].buttons()[1]
        button.label = "…"  # what a cut leaves when nothing fits: the check takes it for any name
        assert issues(project) == []
        plan = plan_update(project, title.id, measure=narrow)
        assert [(c.field, c.value) for e in plan.edits for c in e.changes] == [("label", "Intro")]
        updated(project, title)
        assert button.label == "Intro"
        assert plan_update(project, title.id, measure=narrow).is_empty

    def test_a_label_that_is_nothing_but_an_ellipsis_stays_when_nothing_fits_still(self) -> None:
        project, title = made(7)
        title.chapters[1].name = "Intro"
        updated(project, title)
        button = pages_of(project, title.id)[0].buttons()[1]
        button.label = "…"
        nothing = plan_update(project, title.id, measure=lambda text, font: 10_000.0)
        assert nothing.is_empty
        assert button.label == "…"

    def test_a_chapter_that_is_named_with_an_ellipsis_keeps_it(self) -> None:
        project, title = made(7)
        title.chapters[1].name = "…"
        updated(project, title)
        assert pages_of(project, title.id)[0].buttons()[1].label == "…"
        assert plan_update(project, title.id, measure=narrow).is_empty

    def test_a_label_that_is_not_the_name_of_the_chapter_is_written_again(self) -> None:
        project, title = made(7)
        title.chapters[1].name = "Intro"
        updated(project, title)
        button = pages_of(project, title.id)[0].buttons()[1]
        button.label = "Intro (modifié)"
        plan = plan_update(project, title.id, measure=narrow)
        assert [(c.field, c.value) for e in plan.edits for c in e.changes] == [("label", "Intro")]

    def test_a_chapter_button_in_the_wrong_cell_goes_back_to_its_cell(self) -> None:
        project, title = made(7)
        button = pages_of(project, title.id)[0].buttons()[1]
        wanted = button.rect
        button.rect = Rect(wanted.x + 30, wanted.y + 20, wanted.width, wanted.height)
        updated(project, title)
        assert button.rect == wanted

    def test_the_actions_of_a_chapter_button_are_written_again(self) -> None:
        project, title = made(7)
        button = pages_of(project, title.id)[0].buttons()[2]
        button.actions = [Action(kind=ActionKind.PLAY_CHAPTER, title_id=title.id, chapter_number=5)]
        updated(project, title)
        assert button.actions[0].chapter_number == 3


#: What can happen to the chapters of a title: each scenario changes the title.
SCENARIOS: dict[str, Callable[[Title], None]] = {
    "none": lambda title: None,
    "one more": lambda title: title.chapters.extend(after(title)),
    "a page more": lambda title: title.chapters.extend(after(title, 6)),
    "three pages more": lambda title: title.chapters.extend(after(title, 15)),
    "one less": lambda title: title.chapters.pop(),
    "a page less": lambda title: title.chapters.__delitem__(slice(6, None)),
    "two chapters left": lambda title: title.chapters.__delitem__(slice(2, None)),
    "the start no longer at 0": lambda title: setattr(title.chapters[0], "time_ms", 5_000),
    "names": lambda title: [setattr(c, "name", f"Nom {n}") for n, c in enumerate(title.chapters)],
    "a long name": lambda title: setattr(title.chapters[1], "name", "Mot " * 30),
    "a chapter deleted in the middle": lambda title: title.chapters.pop(1),
    "a chapter inserted in the middle": lambda title: title.chapters.insert(
        1, Chapter(time_ms=15_000, name="Entre deux")
    ),
}
GRIDS = {
    "3x2": ChapterMenuOptions(),
    "1x1": ChapterMenuOptions(columns=1, rows=1),
    "2x2": ChapterMenuOptions(columns=2, rows=2),
    "5x4": ChapterMenuOptions(columns=5, rows=4),
    "1x3": ChapterMenuOptions(columns=1, rows=3),
}


def viable(chapters: int, scenario: str) -> bool:
    """Whether a title of ``chapters`` chapters still has two after the scenario."""
    title = film(chapters, step_ms=60_000)
    SCENARIOS[scenario](title)
    return len(title.chapters) >= 2


CASES = [
    pytest.param(chapters, scenario, id=f"{chapters}-{scenario}")
    for chapters in (2, 7, 13)
    for scenario in SCENARIOS
    if viable(chapters, scenario)
]


class TestTheUpdateIsAFreshGeneration:
    """What an update makes of pages that nobody touched is what the generator makes of the title
    as it is now: the same buttons, labels, actions, cells and links, page after page.
    """

    @pytest.mark.parametrize("grid", GRIDS)
    @pytest.mark.parametrize(("chapters", "scenario"), CASES)
    def test_pages_updated_are_pages_generated_again(
        self, chapters: int, grid: str, scenario: str
    ) -> None:
        title = film(chapters, step_ms=60_000)
        project = project_of(title)
        pages_for(project, title, GRIDS[grid], measure=narrow)
        SCENARIOS[scenario](title)
        updated(project, title)
        assert shape(project, title.id) == regenerated(project, title.id, GRIDS[grid])
        assert plan_update(project, title.id, measure=narrow).is_empty
        assert not [i for i in issues(project) if i != "title.no_source"]

    @pytest.mark.parametrize("scenario", ["one more", "a page less", "the start no longer at 0"])
    def test_pages_of_a_720_disc_are_updated_in_720(self, scenario: str) -> None:
        title = film(7, step_ms=60_000)
        project = project_of(title)
        apply_video_format(project, VideoFormat.HD_720)
        pages_for(project, title, measure=narrow)
        assert {p.resolution for p in pages_of(project, title.id)} == {MenuResolution.HD_720}
        SCENARIOS[scenario](title)
        updated(project, title)
        assert shape(project, title.id) == regenerated(project, title.id)
        assert {p.resolution for p in pages_of(project, title.id)} == {MenuResolution.HD_720}
        assert plan_update(project, title.id, measure=narrow).is_empty
        assert [i for i in issues(project) if i.startswith(("menu.", "element."))] == []

    def test_a_page_of_the_set_in_another_size_is_updated_in_its_own(self) -> None:
        title = film(7, step_ms=60_000)
        project = project_of(title)
        pages_for(project, title, measure=narrow)
        first = pages_of(project, title.id)[0]
        # the first page was taken down to 720 on its own: the update does not change its size
        low = scaled_menu(first, MenuResolution.HD_720)
        project.menus[project.menus.index(first)] = low
        title.chapters += after(title, 6)
        updated(project, title)
        first, second, third = pages_of(project, title.id)
        assert first.resolution is MenuResolution.HD_720
        assert second.resolution is third.resolution is project.disc.menu_resolution
        assert plan_update(project, title.id, measure=narrow).is_empty
        # the page that is smaller than the disc is the user's to settle: it is said, once
        assert [i for i in issues(project) if i.startswith("menu.")] == ["menu.resolution_mismatch"]


class TestTheUpdateIsDoneOnce:
    @pytest.mark.parametrize("scenario", [s for s in SCENARIOS if viable(13, s)])
    def test_a_second_update_has_nothing_to_do(self, scenario: str) -> None:
        project, title = made(13, step_ms=60_000)
        SCENARIOS[scenario](title)
        updated(project, title)
        again = plan_update(project, title.id, measure=narrow)
        assert again.is_empty and not again.edits

    def test_pages_that_are_up_to_date_have_nothing_to_do(self) -> None:
        for chapters in (2, 6, 7, 13):
            project, title = made(chapters, step_ms=60_000)
            assert plan_update(project, title.id, measure=narrow).is_empty

    def test_the_same_plan_can_be_done_to_two_projects_that_do_not_share_anything(self) -> None:
        project, title = made(12)
        other = copy.deepcopy(project)
        title.chapters += after(title)
        other_title = other.get_title(title.id)
        assert other_title is not None
        other_title.chapters += after(title)
        plan = plan_update(project, title.id, measure=narrow)
        apply_update(project, plan)
        pages_of(project, title.id)[2].buttons()[0].label = "changé"
        apply_update(other, plan)
        assert pages_of(other, title.id)[2].buttons()[0].label != "changé"
        assert shape(other, title.id)[2][1:] != shape(project, title.id)[2][1:]

    def test_planning_changes_nothing(self) -> None:
        project, title = made(12)
        title.chapters += after(title)
        before = copy.deepcopy(project)
        plan_update(project, title.id, measure=narrow)
        assert project == before

    def test_a_plan_made_without_a_measure_is_made_with_the_estimate(self) -> None:
        title = film(7)
        project = project_of(title)
        pages_for(project, title)  # no measure
        title.chapters += after(title)
        assert not plan_update(project, title.id).is_empty
        apply_update(project, plan_update(project, title.id))
        assert plan_update(project, title.id).is_empty


class TestTheStartOfTheDisc:
    def test_a_page_that_goes_and_started_the_disc_leaves_the_start_to_the_main_menu(self) -> None:
        project, title = made(13)
        third = pages_of(project, title.id)[2]
        project.first_play = Action(kind=ActionKind.JUMP_MENU, menu_id=third.id)
        title.chapters.pop()
        updated(project, title)
        assert project.first_play == Action(kind=ActionKind.JUMP_MENU)
        assert project.top_menu_id == project.menus[0].id

    def test_a_start_on_a_page_that_stays_is_left_as_it_is(self) -> None:
        project, title = made(13)
        second = pages_of(project, title.id)[1]
        start = Action(kind=ActionKind.JUMP_MENU, menu_id=second.id)
        project.first_play = copy.deepcopy(start)
        title.chapters.pop()
        updated(project, title)
        assert project.first_play == start


class TestRolesOfPagesTheUserMoved:
    """The menus can be moved in the list (issue 38), the pages of a chapter menu too: a page keeps
    its chapters and its place between the others, which are told by what its buttons play.
    """

    def test_a_page_keeps_its_chapters_when_the_menus_are_moved(self) -> None:
        project, title = made(8)
        first, second = pages_of(project, title.id)
        project.menus.remove(second)
        project.menus.insert(project.menus.index(first), second)
        title.chapters += after(title)
        updated(project, title)
        assert pages_of(project, title.id) == [second, first]  # the list keeps the order given
        assert numbers(project, title) == [[7, 8, 9], [1, 2, 3, 4, 5, 6]]
        assert named(first, "Suivant").actions[0].menu_id == second.id
        assert named(second, "Précédent").actions[0].menu_id == first.id
        assert issues(project) == []

    def test_pages_moved_in_the_list_need_no_update(self) -> None:
        project, title = made(14)
        first, second, third = pages_of(project, title.id)
        project.menus.remove(third)
        project.menus.insert(project.menus.index(first), third)
        assert button_role(project, second, named(second, "Précédent")) == (Role.PREVIOUS, None)
        assert button_role(project, first, named(first, "Suivant")) == (Role.NEXT, None)
        assert plan_update(project, title.id, measure=narrow).is_empty

    def test_the_page_that_goes_is_the_one_of_the_last_chapters(self) -> None:
        project, title = made(14)
        first, second, _ = pages_of(project, title.id)
        to_the_chapters = Button(
            label="Chapitres",
            rect=Rect(1400, 900, 300, 60),
            actions=[Action(kind=ActionKind.JUMP_MENU, menu_id=first.id)],
        )
        project.menus[0].elements.append(to_the_chapters)
        project.menus.remove(first)  # moved to the end of the list
        project.menus.append(first)
        del title.chapters[-2:]
        updated(project, title)
        assert pages_of(project, title.id) == [second, first]
        assert numbers(project, title) == [[7, 8, 9, 10, 11, 12], [1, 2, 3, 4, 5, 6]]
        assert to_the_chapters.actions[0].menu_id == first.id
        assert "action.target_missing" not in issues(project)

    def test_a_page_without_chapter_buttons_stays_in_its_place(self) -> None:
        project, title = made(14)
        first, second, third = pages_of(project, title.id)
        second.elements = [e for e in second.elements if e not in chapter_buttons(second)]
        second.default_button_id = None  # as the command that deletes the default button does
        updated(project, title)
        assert pages_of(project, title.id) == [first, second, third]
        assert numbers(project, title) == [[1, 2, 3, 4, 5, 6], [7, 8, 9, 10, 11, 12], [13, 14]]
        assert whole(project, title) == []

    def test_a_button_aimed_at_another_chapter_does_not_turn_the_links_around(self) -> None:
        # the side of a link is told by the chapters that the two pages play: the first button of
        # the last page, aimed at the first chapter, does not put that page before the others
        project, title = made(14)
        first, second, third = pages_of(project, title.id)
        again = chapter_buttons(third)[0]
        again.actions[0].chapter_number = 1
        assert button_role(project, second, named(second, "Suivant")) == (Role.NEXT, None)
        updated(project, title)
        assert again.actions[0].chapter_number == 13
        assert named(second, "Précédent").actions[0].menu_id == first.id
        assert named(second, "Suivant").actions[0].menu_id == third.id
        assert whole(project, title) == []

    def test_a_link_that_skips_a_page_is_aimed_again_at_the_next_one(self) -> None:
        project, title = made(13)
        first, second, third = pages_of(project, title.id)
        link = named(first, "Suivant")
        link.actions[0].menu_id = third.id  # still a link to a later page: the next one is wanted
        assert button_role(project, first, link) == (Role.NEXT, None)
        updated(project, title)
        assert link.actions[0].menu_id == second.id
        assert issues(project) == []

    def test_a_link_to_the_wrong_side_is_aimed_again(self) -> None:
        project, title = made(13)
        first, second, third = pages_of(project, title.id)
        previous = named(third, "Précédent")
        previous.actions[0].menu_id = first.id  # two pages back
        updated(project, title)
        assert previous.actions[0].menu_id == second.id

    def test_a_button_that_leads_to_a_page_that_was_deleted_is_a_link_to_aim_again(self) -> None:
        project, title = made(13)
        first, second, _ = pages_of(project, title.id)
        project.menus.remove(second)
        dangling = named(first, "Suivant")
        assert button_role(project, first, dangling) == (Role.NEXT, None)
        assert issues(project).count("action.target_missing") >= 1
        updated(project, title)
        assert numbers(project, title)[:2] == [[1, 2, 3, 4, 5, 6], [7, 8, 9, 10, 11, 12]]
        assert len(pages_of(project, title.id)) == 3
        assert dangling in first.buttons()  # the same button, aimed at the page that follows now
        assert dangling.actions[0].menu_id == pages_of(project, title.id)[1].id
        assert issues(project) == []


def whole(project: Project, title: Title) -> list[str]:
    """What is wrong with the pages of ``title``, as a list of sentences: nothing when they are
    what the generator makes (one link to the page before except on the first, one to the page
    after except on the last, one that goes back, every chapter once, no two pages of one name).
    """
    problems = [f"{code}" for code in issues(project)]
    pages = pages_of(project, title.id)
    names = [page.name for page in pages]
    if len(set(names)) != len(names):
        problems.append(f"names: {names}")
    for index, page in enumerate(pages):
        roles = [found[0] for b in page.buttons() if (found := button_role(project, page, b))]
        for role, wanted in (
            (Role.PREVIOUS, int(index > 0)),
            (Role.NEXT, int(index + 1 < len(pages))),
            (Role.BACK, 1),
        ):
            if roles.count(role) != wanted:
                problems.append(f"page {index + 1}: {roles.count(role)} x {role}, not {wanted}")
    return problems


class TestAPageThatTheUserDeleted:
    """The command that deletes a menu leaves the links that led to it aimed at nothing. The update
    of the chapter menu is what brings the pages right again: the project is valid after it.
    """

    @pytest.mark.parametrize("which", [0, 1, 2], ids=["first", "middle", "last"])
    def test_the_pages_are_whole_again_after_an_update(self, which: int) -> None:
        project, title = made(13)
        project.menus.remove(pages_of(project, title.id)[which])
        assert whole(project, title) != []
        updated(project, title)
        assert whole(project, title) == []
        assert numbers(project, title) == [[1, 2, 3, 4, 5, 6], [7, 8, 9, 10, 11, 12], [13]]

    @pytest.mark.parametrize("which", [0, 1, 2], ids=["first", "middle", "last"])
    def test_a_second_update_has_nothing_to_do(self, which: int) -> None:
        project, title = made(13)
        project.menus.remove(pages_of(project, title.id)[which])
        updated(project, title)
        assert plan_update(project, title.id, measure=narrow).is_empty

    def test_the_page_that_comes_is_not_named_like_one_that_stays(self) -> None:
        project, title = made(13)
        project.menus.remove(pages_of(project, title.id)[1])
        updated(project, title)
        assert [page.name for page in pages_of(project, title.id)] == [
            tr("Page {number} — {title}").format(title="Film", number=number)
            for number in (1, 3, 4)
        ]

    def test_two_pages_that_are_deleted_and_two_that_come(self) -> None:
        project, title = made(25)  # five pages
        for page in pages_of(project, title.id)[1:3]:
            project.menus.remove(page)
        updated(project, title)
        assert whole(project, title) == []
        assert len(pages_of(project, title.id)) == 5
        names = [page.name for page in pages_of(project, title.id)]
        assert len(set(names)) == 5

    def test_the_page_that_becomes_the_first_one_starts_with_the_start_of_the_title(self) -> None:
        project, title = made(13, first_ms=5000)  # the first page starts with "Depuis le début"
        project.menus.remove(pages_of(project, title.id)[0])
        updated(project, title)
        assert whole(project, title) == []
        assert numbers(project, title)[0][0] == 0

    def test_the_chapters_that_went_with_the_page_are_followed_too(self) -> None:
        project, title = made(13)
        project.menus.remove(pages_of(project, title.id)[2])
        del title.chapters[7:]  # 7 chapters are left: two pages
        updated(project, title)
        assert whole(project, title) == []
        assert len(pages_of(project, title.id)) == 2

    def test_a_menu_that_goes_back_that_is_gone_is_left_to_the_user(self) -> None:
        project, title = made(13)
        other = project_of().menus[0]
        project.add_menu(other)
        back = named(pages_of(project, title.id)[0], "Retour")
        back.actions[0].menu_id = other.id
        project.menus.remove(other)
        assert button_role(project, pages_of(project, title.id)[0], back) == (Role.BACK, None)
        title.chapters.pop()
        updated(project, title)
        assert back.actions[0].menu_id == other.id
        assert issues(project) == ["action.target_missing"]


def test_a_hand_made_button_with_the_action_of_a_chapter_counts_as_generated() -> None:
    project, title = made(7)
    first = pages_of(project, title.id)[0]
    extra = Button(
        label="Mon bouton",
        rect=Rect(160, 960, 300, 60),
        actions=[Action(kind=ActionKind.PLAY_CHAPTER, title_id=title.id, chapter_number=2)],
    )
    first.elements.append(extra)
    plan = plan_update(project, title.id, measure=narrow)
    assert extra.id in {e.element_id for edit in plan.edits for e in edit.changes} | {
        i for edit in plan.edits for i in edit.remove
    }
