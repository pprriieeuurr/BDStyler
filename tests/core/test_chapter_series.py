"""The chapter pages of several titles as the disc's menu: pages without "Retour",
linked into one series in the order of the titles, the first page being the main menu; what the
update of a chapter menu and the removal of titles keep of it; and the disc made of it.

The dialog: ``tests/gui/test_chapter_menu_dialog.py``; the desktop operations:
``tests/gui/test_chapter_menu_ops.py``. What a player does with the disc has not been tried.
"""

from __future__ import annotations

import pytest

from bdstyler.bdmv import compile_project
from bdstyler.bdmv.plan import Destination
from bdstyler.core.chapter_menus import ChapterMenuError, ChapterMenuOptions
from bdstyler.core.chapter_series import (
    apply_generation,
    apply_series_removal,
    link_role,
    plan_generation,
    plan_series_removal,
    series_members,
)
from bdstyler.core.disc_start import title_start
from bdstyler.core.quick_disc import remove_empty_slots
from bdstyler.core.slots import plan_slot_removal
from bdstyler.models import (
    Action,
    ActionKind,
    Background,
    Button,
    Menu,
    Project,
    Rect,
    Role,
    Severity,
    Title,
    button_role,
    pages_of,
    reading_order,
    validate_project,
)

from .chapter_menus_support import film, narrow, project_of, updated

#: Pages that are the disc's menu: no "Retour". The default grid is 3 × 2.
ALONE = ChapterMenuOptions(standalone=True)


def movie(name: str, chapters: int) -> Title:
    return film(chapters, name=name, duration_ms=600_000)


def disc(*chapters: int) -> tuple[Project, list[Title]]:
    """A new project (its main menu is empty) of films "A", "B"… of these numbers of chapters:
    six chapters are a page of the default grid.
    """
    project = Project.new("Disque")
    titles = [movie(chr(ord("A") + number), count) for number, count in enumerate(chapters)]
    for title in titles:
        project.add_title(title)
    return project, titles


def generate(
    project: Project, *titles: Title, options: ChapterMenuOptions = ALONE
) -> list[list[Menu]]:
    """The chapter menus of ``titles``, generated one after the other; their pages."""
    made = []
    for title in titles:
        plan = plan_generation(project, title.id, options, measure=narrow)
        apply_generation(project, plan)
        made.append(pages(project, title))
    return made


def pages(project: Project, title: Title) -> list[Menu]:
    return reading_order(pages_of(project, title.id))


def where(project: Project, menu_id: str | None) -> str:
    """ "B2" for the second page of the title "B", else the name of the menu, "?" if it is gone."""
    target = project.get_menu(menu_id)
    if target is None:
        return "?"
    if target.chapter_pages is None:
        return target.name
    title = project.get_title(target.chapter_pages.title_id)
    if title is None:
        return "?"
    return f"{title.name}{[p.id for p in pages(project, title)].index(target.id) + 1}"


def links(project: Project, title: Title) -> list[tuple[str | None, str | None]]:
    """For each page of the title, in order: where "Précédent" and "Suivant" lead."""
    found = []
    for page in pages(project, title):
        here: dict[Role, str] = {}
        for button in page.buttons():
            role = link_role(project, page, button)
            if role is not None:
                assert role not in here, "two links of one kind"
                here[role] = where(project, button.actions[0].menu_id)
        found.append((here.get(Role.PREVIOUS), here.get(Role.NEXT)))
    return found


def roles(project: Project, page: Menu) -> list[Role]:
    return [found[0] for b in page.buttons() if (found := button_role(project, page, b))]


def errors(project: Project) -> list[str]:
    return [i.code for i in validate_project(project) if i.severity is Severity.ERROR]


def jump(menu: Menu | None = None) -> Action:
    return Action(kind=ActionKind.JUMP_MENU, menu_id=menu.id if menu is not None else None)


def shortcut(label: str, target: Menu, x: int, y: int = 60) -> Button:
    """A button that the user added, which shows ``target``: at the top of the page unless ``y``
    is that of the generator's row of navigation (830, with 160 and 1460 for its two arrows).
    """
    return Button(label=label, rect=Rect(x, y, 300, 90), actions=[jump(target)])


def shown(project: Project, page: Menu) -> list[tuple[str, str]]:
    """What the buttons of ``page`` that show a menu are called, and where they lead."""
    return [
        (button.label, where(project, button.actions[0].menu_id))
        for button in page.buttons()
        if button.actions[0].kind is ActionKind.JUMP_MENU
    ]


class TestASingleTitle:
    def test_a_few_chapters_make_one_page_with_no_navigation(self) -> None:
        project, [title] = disc(4)
        [made] = generate(project, title)
        [page] = made
        assert roles(project, page) == [Role.CHAPTER] * 4
        assert project.menus == [page]  # the empty menu of the new project is gone
        assert project.main_menu() is page and project.top_menu_id == page.id
        assert errors(project) == []

    def test_the_pages_of_a_title_have_no_retour(self) -> None:
        project, [title] = disc(9)
        [[first, second]] = generate(project, title)
        assert roles(project, first) == [Role.CHAPTER] * 6 + [Role.NEXT]
        assert roles(project, second) == [Role.CHAPTER] * 3 + [Role.PREVIOUS]
        assert links(project, title) == [(None, "A2"), ("A1", None)]

    def test_no_menu_is_needed_beforehand(self) -> None:
        project, [title] = disc(4)
        project.menus.clear()
        project.top_menu_id = None
        [[page]] = generate(project, title)
        assert project.main_menu() is page
        assert page.background == Background() and page.music is None
        assert errors(project) == []

    def test_pages_with_retour_still_need_a_menu(self) -> None:
        project, [title] = disc(4)
        project.menus.clear()
        project.top_menu_id = None
        with pytest.raises(ChapterMenuError, match="aucun menu"):
            plan_generation(project, title.id, ChapterMenuOptions())

    def test_nothing_changes_in_the_project_that_is_planned_on(self) -> None:
        project, [first, second] = disc(9, 4)
        generate(project, first)
        before = repr(project)
        plan_generation(project, second.id, ALONE, measure=narrow)
        assert repr(project) == before


class TestTheOldMainMenu:
    def test_one_with_content_stays_but_is_no_longer_the_main_menu(self) -> None:
        title = movie("Film", 4)
        project = project_of(title)
        old = project.menus[0]
        [[page]] = generate(project, title)
        assert project.main_menu() is page
        assert project.get_menu(old.id) is old
        assert all(
            a.menu_id != old.id for m in project.menus for b in m.buttons() for a in b.actions
        )

    def test_the_start_of_the_disc_and_the_ends_that_named_it_go_to_the_main_menu(self) -> None:
        title = movie("Film", 4)
        project = project_of(title)
        old = project.menus[0]
        project.first_play = jump(old)
        title.end_action = jump(old)
        generate(project, title)
        assert project.first_play == jump() and title.end_action == jump()

    def test_a_button_that_named_an_empty_one_shows_the_main_menu(self) -> None:
        project, [title] = disc(4)
        empty = project.menus[0]
        bonus = Menu(name="Bonus", elements=[Button(label="Menu", actions=[jump(empty)])])
        project.add_menu(bonus)
        generate(project, title)
        assert project.get_menu(empty.id) is None
        assert bonus.buttons()[0].actions == [jump()]
        assert errors(project) == []

    def test_the_first_page_of_the_series_is_the_main_menu_whatever_is_made_first(self) -> None:
        project, [a, b] = disc(4, 4)
        generate(project, b)
        assert where(project, project.top_menu_id) == "B1"
        generate(project, a)
        assert where(project, project.top_menu_id) == "A1"


class TestSeveralTitles:
    def test_the_pages_make_one_series_in_the_order_of_the_titles(self) -> None:
        project, [a, b, c] = disc(9, 3, 14)
        generate(project, b, c, a)  # the order of the project counts, not that of the making
        assert links(project, a) == [(None, "A2"), ("A1", "B1")]
        assert links(project, b) == [("A2", "C1")]
        assert links(project, c) == [("B1", "C2"), ("C1", "C3"), ("C2", None)]
        assert where(project, project.top_menu_id) == "A1"
        assert series_members(project) == [a.id, b.id, c.id]
        assert errors(project) == []
        # no page has a button that goes back
        for page in project.menus:
            assert Role.BACK not in roles(project, page)

    def test_a_link_that_a_page_of_another_title_gets_looks_like_those_it_has(self) -> None:
        project, [a, b] = disc(9, 3)
        generate(project, a)
        following = next(x for x in pages(project, a)[0].buttons() if x.label == "Suivant")
        following.style.corner_radius = 33
        following.style.text_outline_width, following.style.text_shadow = 2, True
        following.font.size = 29
        following.label = "Après"
        generate(project, b)
        [new] = [
            x
            for x in pages(project, a)[1].buttons()
            if button_role(project, pages(project, a)[1], x)[0] is Role.NEXT
        ]
        assert new.id != following.id
        assert (new.label, new.style, new.font) == ("Après", following.style, following.font)
        assert new.rect == Rect(1460, 830, 300, 90)  # where the generator puts it

    def test_pages_with_retour_are_not_part_of_the_series(self) -> None:
        project, [a, b] = disc(9, 3)
        generate(project, a, options=ChapterMenuOptions())
        before = [repr(page) for page in pages(project, a)]
        generate(project, b)
        assert [repr(page) for page in pages(project, a)] == before
        assert links(project, b) == [(None, None)]
        assert where(project, project.top_menu_id) == "B1"

    def test_a_button_to_pages_with_retour_does_not_take_them_into_the_series(self) -> None:
        project, [a, b, c] = disc(4, 4, 4)
        generate(project, a)
        generate(project, b, options=ChapterMenuOptions())
        first = pages(project, a)[0]
        # where the generator puts "Suivant", which the button does not make it a link
        first.elements.append(shortcut("Bonus", pages(project, b)[0], 1460, 830))
        assert series_members(project) == [a.id]
        generate(project, c)
        assert series_members(project) == [a.id, c.id]
        assert links(project, a) == [(None, "C1")]
        assert links(project, b) == [(None, None)]
        assert ("Bonus", "B1") in shown(project, first)
        assert errors(project) == []

    def test_pages_with_retour_that_are_the_main_menu_are_in_the_series(self) -> None:
        project, [a, b] = disc(4, 4)
        generate(project, a, options=ChapterMenuOptions())
        project.top_menu_id = pages(project, a)[0].id
        generate(project, b)
        assert series_members(project) == [a.id, b.id]
        assert links(project, a) == [(None, "B1")]
        assert where(project, project.top_menu_id) == "A1"


class TestButtonsOfTheUser:
    """A button that the user added on a page of the series, which leads to another title, is not a
    link of the series, even at the end of the pages: nothing moves it or takes it away.
    """

    def series(self) -> tuple[Project, list[Title]]:
        """Three films of one page each, and on their pages buttons of the user's to other films:
        "Film C" on the right of A and "Film B" on its left, "Film A" on the left of C.
        """
        project, [a, b, c, d] = disc(4, 4, 4, 4)
        generate(project, a, b, c)
        first, last = pages(project, a)[0], pages(project, c)[0]
        first.elements += [
            shortcut("Film C", last, 1460),
            shortcut("Film B", pages(project, b)[0], 160),
        ]
        last.elements.append(shortcut("Film A", first, 160))
        return project, [a, b, c, d]

    def test_they_are_not_links(self) -> None:
        project, [a, b, c, _] = self.series()
        assert links(project, a) == [(None, "B1")]
        assert links(project, b) == [("A1", "C1")]
        assert links(project, c) == [("B1", None)]

    def test_the_update_of_up_to_date_pages_has_nothing_to_do(self) -> None:
        project, [a, b, c, _] = self.series()
        for title in (a, b, c):
            assert updated(project, title).is_empty

    def test_the_pages_of_another_title_leave_them_as_they_are(self) -> None:
        project, [a, _, c, d] = self.series()
        generate(project, d)
        assert shown(project, pages(project, a)[0]) == [
            ("Suivant", "B1"),
            ("Film C", "C1"),
            ("Film B", "B1"),
        ]
        assert ("Film A", "A1") in shown(project, pages(project, c)[0])
        assert links(project, c) == [("B1", "D1")]
        assert errors(project) == []

    def test_removing_a_title_does_not_aim_them_elsewhere(self) -> None:
        project, [a, b, c, _] = self.series()
        first = pages(project, a)[0]
        gone = pages(project, b)[0]
        removal = plan_series_removal(project, {b.id})
        apply_series_removal(project, removal)
        project.remove_title(b.id)
        assert removal.pages == (gone.id,)
        assert links(project, a) == [(None, "C1")]
        assert links(project, c) == [("A1", None)]
        # "Film B" has no destination now: the check of the project says so
        assert [x.actions for x in first.buttons() if x.label == "Film B"] == [[jump(gone)]]
        assert ("Film C", "C1") in shown(project, first)
        assert ("Film A", "A1") in shown(project, pages(project, c)[0])
        assert "action.target_missing" in errors(project)

    def test_one_on_an_end_page_stays_on_its_page_as_pages_come(self) -> None:
        project, [a, b, c] = disc(9, 4, 4)
        generate(project, a, b, c)
        second = pages(project, a)[1]
        second.elements.append(shortcut("Vers C", pages(project, c)[0], 1460))
        a.chapters = movie("A", 14).chapters
        updated(project, a)
        assert links(project, a) == [(None, "A2"), ("A1", "A3"), ("A2", "B1")]
        assert ("Vers C", "C1") in shown(project, pages(project, a)[1])
        assert [label for label, _ in shown(project, pages(project, a)[2])] == [
            "Précédent",
            "Suivant",
        ]
        assert errors(project) == []

    def test_a_loop_from_the_last_title_to_the_first_is_the_users(self) -> None:
        project, [a, b, c, d] = disc(4, 4, 4, 4)
        generate(project, a, b, c)
        first, last = pages(project, a)[0], pages(project, c)[0]
        # with the words and at the places of the generator, both ways
        last.elements.append(shortcut("Suivant", first, 1460, 830))
        first.elements.append(shortcut("Précédent", last, 160, 830))
        assert links(project, a) == [(None, "B1")]
        assert links(project, c) == [("B1", None)]
        assert updated(project, a).is_empty and updated(project, c).is_empty
        generate(project, d)
        assert ("Précédent", "C1") in shown(project, first)
        assert ("Suivant", "A1") in shown(project, last)
        assert links(project, c) == [("B1", "D1")]

    def test_one_whose_menu_was_deleted_is_left_for_the_check_to_report(self) -> None:
        project, [a, b] = disc(4, 4)
        generate(project, a, b)
        bonus = Menu(name="Bonus")
        project.add_menu(bonus)
        last = pages(project, b)[0]
        own = shortcut("Bonus", bonus, 1460)  # at the right, where a lost "Suivant" would be
        last.elements.append(own)
        project.remove_menu(bonus.id)
        assert updated(project, b).is_empty
        assert own.actions == [jump(bonus)]
        assert "action.target_missing" in errors(project)


class TestUpdate:
    def series(self) -> tuple[Project, list[Title]]:
        project, titles = disc(9, 3, 14)
        generate(project, *titles)
        return project, titles

    def test_nothing_to_do_on_pages_that_are_up_to_date(self) -> None:
        project, titles = self.series()
        for title in titles:
            assert updated(project, title).is_empty

    def test_pages_that_come_are_linked_and_have_no_retour(self) -> None:
        project, [a, b, c] = self.series()
        b.chapters = movie("B", 9).chapters
        plan = updated(project, b)
        assert len(plan.add_pages) == 1
        assert links(project, a) == [(None, "A2"), ("A1", "B1")]
        assert links(project, b) == [("A2", "B2"), ("B1", "C1")]
        assert links(project, c)[0] == ("B2", "C2")
        for page in pages(project, b):
            assert Role.BACK not in roles(project, page)
        assert where(project, project.top_menu_id) == "A1"
        assert errors(project) == []

    def test_pages_that_go_leave_the_series_whole(self) -> None:
        project, [a, b, c] = self.series()
        b.chapters = movie("B", 9).chapters
        updated(project, b)
        b.chapters = movie("B", 3).chapters
        plan = updated(project, b)
        assert len(plan.remove_pages) == 1
        assert links(project, a) == [(None, "A2"), ("A1", "B1")]
        assert links(project, b) == [("A2", "C1")]
        assert links(project, c)[0] == ("B1", "C2")
        assert errors(project) == []

    def test_the_last_page_of_the_first_title_that_comes_is_the_one_to_go_on_from(self) -> None:
        project, [a, b, _] = self.series()
        a.chapters = movie("A", 14).chapters
        updated(project, a)
        assert links(project, a) == [(None, "A2"), ("A1", "A3"), ("A2", "B1")]
        assert links(project, b) == [("A3", "C1")]
        assert where(project, project.top_menu_id) == "A1"

    def test_the_end_of_the_series_stays_the_end(self) -> None:
        project, [_, b, c] = self.series()
        c.chapters = movie("C", 3).chapters
        updated(project, c)
        assert links(project, c) == [("B1", None)]
        assert links(project, b) == [("A2", "C1")]

    def test_a_page_that_was_deleted_by_hand_is_repaired(self) -> None:
        project, [a, b, c] = disc(9, 9, 3)
        generate(project, a, b, c)
        project.remove_menu(pages(project, b)[0].id)  # "Suivant" of A2 leads nowhere
        updated(project, b)
        assert links(project, a) == [(None, "A2"), ("A1", "B1")]
        assert links(project, b) == [("A2", "B2"), ("B1", "C1")]
        assert links(project, c) == [("B2", None)]
        assert errors(project) == []

    def test_the_link_to_the_next_title_moves_with_the_last_page(self) -> None:
        project, [a, b, _] = self.series()
        link = next(x for x in pages(project, a)[1].buttons() if x.label == "Suivant")
        link.label, link.style.corner_radius = "Film B", 40
        a.chapters = movie("A", 14).chapters
        updated(project, a)
        _, second, third = pages(project, a)
        [moved] = [x for x in third.buttons() if x.label == "Film B"]
        assert moved.style == link.style
        assert moved.actions == [jump(pages(project, b)[0])]
        assert [x.label for x in second.buttons()].count("Film B") == 0
        assert links(project, a) == [(None, "A2"), ("A1", "A3"), ("A2", "B1")]
        assert errors(project) == []
        a.chapters = movie("A", 3).chapters
        updated(project, a)
        [only] = pages(project, a)
        assert [x.label for x in only.buttons()].count("Film B") == 1
        assert links(project, a) == [(None, "B1")]
        assert errors(project) == []

    def test_a_button_of_the_user_to_another_title_is_left_as_it_is(self) -> None:
        project, [a, b, c] = self.series()
        page = pages(project, c)[1]  # a page in the middle of C
        own = Button(
            label="Vers A", rect=Rect(760, 40, 400, 96), actions=[jump(pages(project, a)[0])]
        )
        page.elements.append(own)
        assert link_role(project, page, own) is None
        c.chapters = movie("C", 16).chapters
        updated(project, c)
        assert own.actions == [jump(pages(project, a)[0])]
        assert links(project, b) == [("A2", "C1")]

    def test_a_button_of_the_user_within_a_title_does_not_stop_the_repair(self) -> None:
        project, [a, b] = disc(14, 3)
        generate(project, a, b)
        first, second, third = pages(project, a)
        own = shortcut("Fin", third, 1460)  # the last page of the same title: a link of its kind
        first.elements.append(own)
        project.remove_menu(second.id)  # "Suivant" of the first page leads nowhere
        updated(project, a)
        assert "action.target_missing" not in errors(project)
        [arrow] = [button for button in first.buttons() if button.label == "Suivant"]
        assert arrow.actions == [jump(pages(project, a)[1])]

    def test_pages_with_retour_keep_the_buttons_to_other_titles_as_the_users(self) -> None:
        project, [a, b] = disc(4, 4)
        generate(project, a, b, options=ChapterMenuOptions())
        first, second = pages(project, a)[0], pages(project, b)[0]
        # at the places of the generator, as a project of 2.2.0 to 2.4.0 may have them
        first.elements.append(shortcut("Film B", second, 1460, 830))
        second.elements.append(shortcut("Film A", first, 1460, 830))
        assert updated(project, a).is_empty and updated(project, b).is_empty
        assert links(project, a) == [(None, None)]
        a.chapters = movie("A", 9).chapters
        updated(project, a)
        assert links(project, a) == [(None, "A2"), ("A1", None)]
        assert ("Film B", "B1") in shown(project, pages(project, a)[0])
        assert ("Film A", "A1") in shown(project, second)
        assert errors(project) == []

    def test_a_button_on_the_left_of_pages_with_retour_brings_no_links(self) -> None:
        project, [a, b] = disc(4, 4)
        generate(project, a, b, options=ChapterMenuOptions())
        second = pages(project, b)[0]
        second.elements.append(shortcut("Film A", pages(project, a)[0], 160, 830))
        a.chapters = movie("A", 9).chapters
        updated(project, a)
        assert links(project, a) == [(None, "A2"), ("A1", None)]
        assert ("Film A", "A1") in shown(project, second)

    def test_titles_put_in_another_order_keep_their_links(self) -> None:
        project, [a, b, c, d] = disc(9, 4, 4, 4)
        generate(project, a, b, c)
        project.titles = [c, b, a, d]
        a.chapters = movie("A", 14).chapters
        updated(project, a)
        assert links(project, a) == [(None, "A2"), ("A1", "A3"), ("A2", "B1")]
        assert links(project, b) == [("A3", "C1")]
        assert errors(project) == []
        # the pages made next follow the new order
        generate(project, d)
        assert links(project, c) == [(None, "B1")]
        assert links(project, b) == [("C1", "A1")]
        assert links(project, a) == [("B1", "A2"), ("A1", "A3"), ("A2", "D1")]
        assert links(project, d) == [("A3", None)]
        assert errors(project) == []


class TestTitlesMovedThenAPageDeleted:
    """On the phone, which can put the titles in another order and delete a page: the update then
    finds the title whose link led to the deleted page, not the neighbor of the new order.
    """

    def check_reachable(self, project: Project) -> None:
        main = project.main_menu()
        assert main is not None
        seen, todo = {main.id}, [main]
        while todo:
            for button in todo.pop().buttons():
                for action in button.actions:
                    target = project.get_menu(action.menu_id)
                    if action.kind is ActionKind.JUMP_MENU and target and target.id not in seen:
                        seen.add(target.id)
                        todo.append(target)
        assert seen == {menu.id for menu in project.menus}

    def test_the_last_page_of_the_first_title_comes_back(self) -> None:
        project, [a, b, c] = disc(7, 6, 6)
        generate(project, a, b, c)
        project.titles = [b, c, a]
        project.remove_menu(pages(project, a)[1].id)
        for title in (a, b, c):
            updated(project, title)
        assert links(project, a) == [(None, "A2"), ("A1", "B1")]
        assert links(project, b) == [("A2", "C1")]
        assert errors(project) == []
        self.check_reachable(project)

    def test_a_dead_link_to_the_page_of_a_third_title_is_not_taken(self) -> None:
        project, [a, b, c] = disc(3, 12, 11)
        generate(project, a, b, c)
        project.titles = [b, a, c]
        # "Suivant" of B's last page and "Précédent" of C's second page led there: it was C's
        project.remove_menu(pages(project, c)[0].id)
        for title in (a, c, b):
            updated(project, title)
        assert links(project, a) == [(None, "B1")]
        assert links(project, b) == [("A1", "B2"), ("B1", "C1")]
        assert links(project, c) == [("B2", "C2"), ("C1", None)]
        assert errors(project) == []
        self.check_reachable(project)

    def check_labels(self, project: Project) -> None:
        for page in project.menus:
            labels = [button.label for button in page.buttons()]
            assert len(labels) == len(set(labels)), (where(project, page.id), labels)

    def test_no_link_that_closes_a_loop_is_made(self) -> None:
        project, [a, b, c] = disc(7, 7, 7)
        generate(project, a, b, c)
        project.titles = [b, c, a]
        for gone in (pages(project, a)[0], pages(project, b)[0]):
            project.remove_menu(gone.id)
        project.top_menu_id = project.menus[0].id  # the main menu went: as the applications do
        for title in (b, c, a):
            updated(project, title)
        assert links(project, a) == [(None, "A2"), ("A1", "B1")]
        assert links(project, b) == [("A2", "B2"), ("B1", "C1")]
        assert links(project, c) == [("B2", "C2"), ("C1", None)]
        self.check_labels(project)
        assert errors(project) == []
        self.check_reachable(project)

    def test_a_dead_button_of_the_user_does_not_close_a_loop(self) -> None:
        project, [a, b, c] = disc(7, 7, 7)
        generate(project, a, b, c)
        last = pages(project, c)[1]
        # where the generator puts "Précédent", to go round to the end of the disc
        pages(project, a)[0].elements.append(shortcut("Précédent", last, 160, 830))
        project.remove_menu(last.id)
        for title in (c, b, a):
            updated(project, title)
        c.chapters = movie("C", 13).chapters
        updated(project, c)
        self.check_labels(project)
        assert links(project, c) == [("B2", "C2"), ("C1", "C3"), ("C2", None)]
        assert errors(project) == []
        self.check_reachable(project)

    def test_three_pages_deleted_leave_every_title_reachable(self) -> None:
        project, [a, b, c] = disc(7, 7, 7)
        generate(project, a, b, c)
        project.titles = [b, a, c]
        gone = [pages(project, a)[1], pages(project, b)[0], pages(project, c)[0]]
        for page in gone:
            project.remove_menu(page.id)
        for title in (a, b, c):
            updated(project, title)
        self.check_labels(project)
        assert errors(project) == []
        self.check_reachable(project)


class TestRemoval:
    def removed(self, project: Project, title: Title) -> None:
        """``title`` removed from the project, with what goes with it, as the desktop does."""
        removal = plan_series_removal(project, {title.id})
        apply_series_removal(project, removal)
        project.remove_title(title.id)

    def series(self) -> tuple[Project, list[Title]]:
        project, titles = disc(9, 9, 3)
        generate(project, *titles)
        return project, titles

    def test_the_pages_of_a_title_in_the_middle_go_and_the_neighbors_are_joined(self) -> None:
        project, [a, b, c] = self.series()
        self.removed(project, b)
        assert links(project, a) == [(None, "A2"), ("A1", "C1")]
        assert links(project, c) == [("A2", None)]
        assert len(project.menus) == 3 and where(project, project.top_menu_id) == "A1"
        assert errors(project) == []

    def test_the_main_menu_goes_to_the_first_page_that_is_left(self) -> None:
        project, [a, b, c] = self.series()
        self.removed(project, a)
        assert where(project, project.top_menu_id) == "B1"
        assert links(project, b) == [(None, "B2"), ("B1", "C1")]
        assert links(project, c) == [("B2", None)]
        assert project.first_play == jump()
        assert errors(project) == []

    def test_the_last_title_takes_its_link_with_it(self) -> None:
        project, [_, b, c] = self.series()
        self.removed(project, c)
        assert links(project, b) == [("A2", "B2"), ("B1", None)]
        assert errors(project) == []

    def test_the_start_of_the_disc_and_the_ends_that_named_a_page_that_goes(self) -> None:
        project, [a, b, c] = self.series()
        project.first_play = jump(pages(project, b)[0])
        a.end_action = jump(pages(project, b)[1])
        c.end_action = jump(pages(project, a)[1])  # a page that stays
        self.removed(project, b)
        assert project.first_play == jump() and a.end_action == jump()
        assert c.end_action == jump(pages(project, a)[1])

    def test_a_page_with_a_button_of_the_user_stays_and_stays_linked(self) -> None:
        project, [a, b, c] = self.series()
        page = pages(project, b)[0]
        own = Button(label="Autre", rect=Rect(760, 40, 400, 96), actions=[jump()])
        page.elements.append(own)
        removal = plan_series_removal(project, {b.id})
        assert removal.kept == (page.id,) and len(removal.pages) == 1
        apply_series_removal(project, removal)
        project.remove_title(b.id)
        assert project.get_menu(page.id) is page
        # its links still hold the series together, round the page that went
        assert [b.actions[0].menu_id for b in page.buttons() if link_role(project, page, b)] == [
            pages(project, a)[1].id,
            pages(project, c)[0].id,
        ]

    def test_pages_with_retour_are_left_alone(self) -> None:
        title = movie("Film", 9)
        project = project_of(title)
        generate(project, title, options=ChapterMenuOptions())
        removal = plan_series_removal(project, {title.id})
        assert removal.pages == () and removal.edits == ()

    def test_every_title_removed_leaves_no_menu(self) -> None:
        project, [a, b] = disc(3, 3)
        generate(project, a, b)
        removal = plan_series_removal(project, {a.id, b.id})
        apply_series_removal(project, removal)
        assert project.menus == [] and project.top_menu_id is None

    def test_with_no_menu_left_the_disc_does_not_start_with_a_title_that_goes(self) -> None:
        project, [a, b] = disc(3, 3)
        generate(project, a)
        project.first_play = title_start(a.id)
        self.removed(project, a)
        assert project.menus == [] and project.first_play == title_start(b.id)


class TestRemovingTheEmptySlots:
    def slots_series(self) -> tuple[Project, list[Title]]:
        """A series of three titles, the middle one then a slot without its video (as in a
        template saved from such a project).
        """
        project, titles = disc(9, 9, 3)
        generate(project, *titles)
        titles[1].source_path = None
        return project, titles

    def test_with_the_series_relinked_the_neighbors_are_joined(self) -> None:
        project, [a, _, c] = self.slots_series()
        remove_empty_slots(project, relink_series=True)
        assert [t.name for t in project.titles] == ["A", "C"]
        assert links(project, a) == [(None, "A2"), ("A1", "C1")]
        assert links(project, c) == [("A2", None)]
        assert errors(project) == []

    def test_the_main_menu_of_a_slot_goes_to_the_next_title(self) -> None:
        project, [a, b, c] = disc(9, 9, 3)
        generate(project, a, b, c)
        a.source_path = None
        remove_empty_slots(project, relink_series=True)
        assert where(project, project.top_menu_id) == "B1"
        assert links(project, b) == [(None, "B2"), ("B1", "C1")]
        assert errors(project) == []

    def test_without_it_the_pages_are_treated_as_any_others(self) -> None:
        project, _ = self.slots_series()
        removal = plan_slot_removal(project)
        assert removal.relinks == [] and removal.top_menu_id is None
        assert removal.menus == []  # as before: the pages of the slot are the way to those of C

    def bonus_series(self) -> tuple[Project, list[Title], Menu]:
        """The films A, B and C of one page each, and a menu of the user's that the page of A shows,
        whose only button shows the page of C, which is a slot.
        """
        project, [a, b, c] = disc(4, 4, 4)
        generate(project, a, b, c)
        button = Button(
            label="Chapitres de C",
            rect=Rect(760, 650, 400, 96),
            actions=[jump(pages(project, c)[0])],
        )
        bonus = Menu(name="Bonus", elements=[button])
        project.add_menu(bonus)
        pages(project, a)[0].elements.append(shortcut("Bonus", bonus, 760))
        c.source_path = None
        return project, [a, b, c], bonus

    def test_a_menu_whose_only_button_led_to_the_pages_goes_with_them(self) -> None:
        project, [a, b, _], bonus = self.bonus_series()
        remove_empty_slots(project, relink_series=True)
        assert project.get_menu(bonus.id) is None
        assert shown(project, pages(project, a)[0]) == [("Suivant", "B1")]  # not "Bonus"
        assert links(project, b) == [("A1", None)]
        assert errors(project) == []

    def test_the_main_menu_keeps_its_button_which_plays_a_video_instead(self) -> None:
        project, [a, _, _], bonus = self.bonus_series()
        project.top_menu_id = bonus.id
        remove_empty_slots(project, relink_series=True)
        assert project.main_menu() is bonus
        assert [x.actions for x in bonus.buttons()] == [[title_start(a.id)]]
        assert errors(project) == []

    def test_a_page_kept_for_a_button_leads_to_the_main_menu_instead(self) -> None:
        project, [a, b, c] = disc(4, 4, 4)
        generate(project, b, c)
        button = Button(label="Lecture", rect=Rect(760, 650, 400, 96), actions=[title_start(a.id)])
        home = Menu(name="Accueil", elements=[button])
        project.add_menu(home)
        project.top_menu_id = home.id
        page = pages(project, b)[0]
        page.elements.append(shortcut("Vers C", pages(project, c)[0], 760))
        b.source_path = c.source_path = None
        remove_empty_slots(project, relink_series=True)
        assert project.get_menu(page.id) is page
        assert [x.actions for x in page.buttons()] == [[jump()]]
        assert errors(project) == []


class TestTheDisc:
    def test_it_compiles_and_the_menu_key_shows_the_first_page(self) -> None:
        project, [a, b] = disc(9, 3)
        generate(project, a, b)
        assert errors(project) == []
        plan = compile_project(project)
        assert plan.menus[0].source_id == pages(project, a)[0].id
        assert plan.top_menu == Destination.to_menu(plan.menus[0].number)
        assert len(plan.menus) == 3
