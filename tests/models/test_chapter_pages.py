"""The mark of a generated chapter page and the roles of its buttons (issue 16, since 2.2.0): what
the project file keeps of a page, how a button is told to be a generated one, and the text of a
label.
"""

from __future__ import annotations

import copy
from pathlib import Path

import pytest

from bdstyler import i18n
from bdstyler.models import (
    ELLIPSIS,
    MAX_COLUMNS,
    MAX_ROWS,
    Action,
    ActionKind,
    Button,
    Chapter,
    ChapterPages,
    Menu,
    MenuResolution,
    Project,
    Rect,
    Role,
    Staleness,
    Title,
    button_role,
    chapter_label,
    is_elision,
    is_numbered_label,
    label_matches,
    needs_from_start,
    pages_of,
    staleness,
)


def page(title: Title, name: str = "Page") -> Menu:
    return Menu(name=name, chapter_pages=ChapterPages(title_id=title.id))


def button(*actions: Action) -> Button:
    return Button(label="b", actions=list(actions))


def chapter(title: Title, number: int) -> Action:
    return Action(kind=ActionKind.PLAY_CHAPTER, title_id=title.id, chapter_number=number)


def show(menu: Menu | None = None) -> Action:
    return Action(kind=ActionKind.JUMP_MENU, menu_id=menu.id if menu is not None else None)


class TestTheMark:
    def test_a_menu_has_none_by_default(self) -> None:
        assert Menu().chapter_pages is None

    def test_the_grid_is_three_by_two_by_default(self) -> None:
        marker = ChapterPages(title_id="t")
        assert (marker.columns, marker.rows) == (3, 2)

    def test_the_limits_are_five_columns_and_four_rows(self) -> None:
        assert (MAX_COLUMNS, MAX_ROWS) == (5, 4)
        assert ChapterPages(title_id="t", columns=5, rows=4).columns == 5
        assert ChapterPages(title_id="t", columns=1, rows=1).rows == 1

    @pytest.mark.parametrize(("columns", "rows"), [(0, 2), (6, 2), (3, 0), (3, 5), (-1, 1)])
    def test_a_grid_that_a_page_cannot_hold_is_refused(self, columns: int, rows: int) -> None:
        with pytest.raises(ValueError, match="ChapterPages"):
            ChapterPages(title_id="t", columns=columns, rows=rows)

    def test_it_is_kept_by_a_copy_of_the_menu_and_is_not_shared(self) -> None:
        original = Menu(chapter_pages=ChapterPages(title_id="t", columns=2, rows=1))
        duplicate = copy.deepcopy(original)
        assert duplicate.chapter_pages == original.chapter_pages
        assert duplicate.chapter_pages is not original.chapter_pages


class TestPagesOf:
    def test_the_menus_that_carry_the_title_in_the_order_of_the_project(self) -> None:
        first, second = Title(name="A"), Title(name="B")
        project = Project.new()
        pages = [page(first, "1"), page(second, "x"), page(first, "2"), page(first, "3")]
        project.menus.extend(pages)
        assert [menu.name for menu in pages_of(project, first.id)] == ["1", "2", "3"]
        assert [menu.name for menu in pages_of(project, second.id)] == ["x"]

    def test_none_for_a_title_without_pages_or_unknown(self) -> None:
        project = Project.new()
        assert pages_of(project, Title().id) == []
        assert pages_of(project, "inconnu") == []


class TestTheRoleOfAButton:
    @pytest.fixture
    def film(self) -> Title:
        return Title(name="Film")

    @pytest.fixture
    def project(self, film: Title) -> Project:
        project = Project.new()
        project.menus.extend([page(film, "1"), page(film, "2"), page(film, "3")])
        return project

    def test_a_chapter_with_its_number(self, project: Project, film: Title) -> None:
        assert button_role(project, project.menus[2], button(chapter(film, 7))) == (Role.CHAPTER, 7)

    def test_the_start_of_the_title(self, project: Project, film: Title) -> None:
        start = Action(kind=ActionKind.JUMP_TITLE, title_id=film.id)
        assert button_role(project, project.menus[1], button(start)) == (Role.FROM_START, None)

    def test_the_page_before_and_the_page_after(self, project: Project) -> None:
        _, one, two, three = project.menus
        assert button_role(project, two, button(show(one))) == (Role.PREVIOUS, None)
        assert button_role(project, two, button(show(three))) == (Role.NEXT, None)
        assert button_role(project, one, button(show(three))) == (Role.NEXT, None)  # any page after
        assert button_role(project, three, button(show(one))) == (Role.PREVIOUS, None)

    def test_any_other_jump_to_a_menu_is_back(self, project: Project, film: Title) -> None:
        main, _, two, _ = project.menus
        for action in (show(), show(main), show(two)):  # nothing: the main menu, another, itself
            assert button_role(project, two, button(action)) == (Role.BACK, None)

    @pytest.mark.parametrize(
        ("x", "role"),
        [
            (160, Role.PREVIOUS),  # the left third of the page
            (1460, Role.NEXT),  # the right third
            (810, Role.BACK),  # the middle, where "Retour" is
        ],
    )
    def test_a_jump_to_a_page_of_another_title_counts_by_its_place(
        self, project: Project, x: int, role: Role
    ) -> None:
        other = page(Title(name="Autre"), "ailleurs")
        project.menus.append(other)  # a page of another set is not a page of this one
        for own in project.menus[1:4]:
            link = button(show(other))
            link.rect = Rect(x, 830, 300, 90)
            assert button_role(project, own, link) == (role, None)

    @pytest.mark.parametrize(
        ("x", "role"),
        [
            (160, Role.PREVIOUS),  # where the generator puts the link to the page before
            (1460, Role.NEXT),  # and the link to the page after
            (810, Role.BACK),  # and the button that goes back
            (0, Role.PREVIOUS),
            (1620, Role.NEXT),
            (500, Role.BACK),
            (300, Role.PREVIOUS),  # in the left third, but not at the edge of the page
            (1300, Role.NEXT),  # and in the right third
            (489, Role.PREVIOUS),  # its middle is at 639 of 1920: just in the left third
            (490, Role.BACK),  # at 640, one third: no longer
            (1130, Role.BACK),  # at 1280, two thirds: not yet
            (1131, Role.NEXT),  # at 1281: in the right third
        ],
    )
    def test_a_button_that_leads_to_a_page_that_is_gone_is_told_by_its_place(
        self, project: Project, x: int, role: Role
    ) -> None:
        deleted = page(Title(), "supprimée")  # a menu that is not in the project
        dangling = Button(rect=Rect(x, 830, 300, 90), actions=[show(deleted)])
        assert button_role(project, project.menus[2], dangling) == (role, None)

    def test_the_place_of_a_link_that_is_gone_is_taken_in_the_size_of_the_page(
        self, project: Project
    ) -> None:
        deleted = page(Title(), "supprimée")
        small = project.menus[2]
        small.resolution = MenuResolution.HD_720
        # 1280 pixels wide: a button at x = 900 is in the right third; at 1920 it is in the middle
        dangling = Button(rect=Rect(900, 550, 200, 60), actions=[show(deleted)])
        assert button_role(project, small, dangling) == (Role.NEXT, None)
        small.resolution = MenuResolution.HD_1080
        assert button_role(project, small, dangling) == (Role.BACK, None)

    def test_a_button_that_leads_to_a_menu_that_exists_is_back_wherever_it_is(
        self, project: Project
    ) -> None:
        main = project.menus[0]
        for x in (0, 810, 1620):
            link = Button(rect=Rect(x, 830, 300, 90), actions=[show(main)])
            assert button_role(project, project.menus[2], link) == (Role.BACK, None)

    def test_a_button_that_does_something_else_is_not_a_generated_one(
        self, project: Project, film: Title
    ) -> None:
        menu = project.menus[1]
        elsewhere = Title(name="Autre")
        for actions in (
            [],  # nothing
            [chapter(elsewhere, 1)],  # a chapter of another title
            [Action(kind=ActionKind.JUMP_TITLE, title_id=elsewhere.id)],
            [Action(kind=ActionKind.SET_AUDIO, stream_number=2)],
            [Action(kind=ActionKind.NONE)],
            [Action(kind=ActionKind.SET_AUDIO, stream_number=2), chapter(film, 1)],  # two actions
            [chapter(film, 1), chapter(film, 2)],
        ):
            assert button_role(project, menu, button(*actions)) is None, actions

    def test_a_menu_that_is_not_a_page_has_no_roles(self, project: Project, film: Title) -> None:
        ordinary = project.menus[0]
        assert ordinary.chapter_pages is None
        assert button_role(project, ordinary, button(chapter(film, 1))) is None
        assert button_role(project, ordinary, button(show())) is None

    def test_a_page_that_is_not_in_the_project_yet_does_not_look_for_its_neighbors(
        self, project: Project, film: Title
    ) -> None:
        new = page(film, "nouvelle")
        assert button_role(project, new, button(show(project.menus[1]))) == (Role.BACK, None)
        assert button_role(project, new, button(chapter(film, 3))) == (Role.CHAPTER, 3)


class TestWhereTheChaptersStart:
    @pytest.mark.parametrize(
        ("times", "expected"),
        [
            ([0, 1000], False),
            ([1, 1000], True),
            ([5000, 0], False),
            ([3000, 9000], True),
            ([], False),
        ],
    )
    def test_the_first_chapter_after_the_start_needs_a_button_for_the_start(
        self, times: list[int], expected: bool
    ) -> None:
        title = Title(chapters=[Chapter(time_ms=time) for time in times])
        assert needs_from_start(title) is expected


class TestTheLabelOfAChapter:
    def title(self, *names: str) -> Title:
        return Title(
            source_path=Path("f.mkv"),
            chapters=[Chapter(time_ms=10_000 * n, name=name) for n, name in enumerate(names)],
        )

    def test_the_name_of_the_chapter(self) -> None:
        title = self.title("Début", "Le duel")
        assert [chapter_label(title, n) for n in (1, 2)] == ["Début", "Le duel"]

    def test_a_chapter_without_a_name_is_called_by_its_number(self) -> None:
        title = self.title("", "  ", "\n")
        assert [chapter_label(title, n) for n in (1, 2, 3)] == [
            "Chapitre 1",
            "Chapitre 2",
            "Chapitre 3",
        ]

    def test_the_name_is_on_one_line(self) -> None:
        assert chapter_label(self.title(" Le  duel\n final\t"), 1) == "Le duel final"

    def test_the_number_is_that_of_the_chapters_in_time(self) -> None:
        title = Title(
            chapters=[
                Chapter(time_ms=30_000, name="c"),
                Chapter(time_ms=10_000, name="a"),
                Chapter(time_ms=20_000, name=""),
            ]
        )
        assert [chapter_label(title, n) for n in (1, 2, 3)] == ["a", "Chapitre 2", "c"]

    def test_the_default_is_in_the_language_of_the_interface(self, language: None) -> None:
        title = self.title("", "")
        assert i18n.install("en") == "en"
        assert chapter_label(title, 2) == "Chapter 2"


class TestWhatALabelMayShow:
    """A button shows the name of its chapter whole, or cut short and ended with "…"; for a chapter
    without a name, "Chapitre n" in any language that BDStyler is translated into.
    """

    @staticmethod
    def title(*names: str) -> Title:
        return Title(
            chapters=[Chapter(time_ms=10_000 * n, name=name) for n, name in enumerate(names)]
        )

    @pytest.mark.parametrize(
        ("label", "whole", "expected"),
        [
            ("Le duel final", "Le duel final", False),  # whole: not a cut
            ("Le duel…", "Le duel final", True),
            ("Le duel f…", "Le duel final", True),
            ("Le duel fina…", "Le duel final", True),
            ("Le duel final…", "Le duel final", False),  # no shorter than the name
            ("Le duel final !…", "Le duel final", False),
            ("Le duer…", "Le duel final", False),
            ("duel…", "Le duel final", False),  # a piece from the middle is not a cut
            ("uel f…", "Le duel final", False),
            ("…", "Le duel final", True),  # what is left when nothing fits
            ("Le duel", "Le duel final", False),  # no "…": changed by hand
            ("…duel final", "Le duel final", False),
            ("…", "", False),
        ],
    )
    def test_a_cut_label_is_the_beginning_of_the_name_and_an_ellipsis(
        self, label: str, whole: str, expected: bool
    ) -> None:
        assert is_elision(label, whole) is expected

    def test_the_name_whole_or_cut(self) -> None:
        title = self.title("Le duel final")
        assert label_matches(title, 1, "Le duel final")
        assert label_matches(title, 1, "Le d" + ELLIPSIS)
        assert not label_matches(title, 1, "Le duel")
        assert not label_matches(title, 1, "Chapitre 1")

    def test_the_name_on_one_line(self) -> None:
        assert label_matches(self.title(" Le  duel\n final"), 1, "Le duel final")

    @pytest.mark.usefixtures("language")
    @pytest.mark.parametrize("language_name", ["fr", "en", "de", "es", "it"])
    def test_a_chapter_without_a_name_in_any_language(self, language_name: str) -> None:
        title = self.title("", "")
        assert i18n.install(language_name) == language_name
        texts = ("Chapitre 2", "Chapter 2", "Kapitel 2", "Capítulo 2", "Capitolo 2")
        assert all(label_matches(title, 2, text) for text in texts)
        assert not label_matches(title, 2, "Chapitre 1") and not label_matches(
            title, 2, "Chapter 20"
        )

    @pytest.mark.usefixtures("language")
    def test_a_chapter_without_a_name_cut_short(self) -> None:
        title = self.title("", "")
        assert label_matches(title, 2, "Chap" + ELLIPSIS)
        assert label_matches(title, 2, "Kapi" + ELLIPSIS)
        assert not label_matches(title, 2, "Chapitre 22" + ELLIPSIS)

    def test_a_name_that_looks_like_the_default_of_another_chapter_is_a_name(self) -> None:
        title = self.title("Chapitre 5", "")
        assert label_matches(title, 1, "Chapitre 5")
        assert not label_matches(title, 1, "Chapitre 1")  # the chapter has a name

    @pytest.mark.usefixtures("language")
    @pytest.mark.parametrize("language_name", ["fr", "en", "it"])
    def test_the_numbered_names_of_bdstyler_in_any_language(self, language_name: str) -> None:
        assert i18n.install(language_name) == language_name
        texts = ("Chapitre 2", "Chapter 01", "Kapitel 12", "Capítulo 3", "Capitolo 4")
        assert all(is_numbered_label(text) for text in texts)
        others = ("Chapitre", "Chapitre deux", "Chapitre 2 bis", "Le duel", "", "2")
        assert not any(is_numbered_label(text) for text in others)


class TestHowFarThePagesAreFromTheChapters:
    @staticmethod
    def pages(chapters: int = 6, *, first_ms: int = 0) -> tuple[Project, Title]:
        title = Title(
            source_path=Path("f.mkv"),
            chapters=[Chapter(time_ms=first_ms + 10_000 * n) for n in range(chapters)],
        )
        project = Project.new()
        project.add_title(title)
        marker = ChapterPages(title_id=title.id)
        first = Menu(name="p1", chapter_pages=marker)
        second = Menu(name="p2", chapter_pages=marker)
        project.add_menu(first)
        project.add_menu(second)
        numbers = list(range(1, chapters + 1))
        if needs_from_start(title):
            first.elements.append(
                Button(
                    label="Depuis le début",
                    actions=[Action(kind=ActionKind.JUMP_TITLE, title_id=title.id)],
                )
            )
        for number in numbers:
            (first if number <= 3 else second).elements.append(
                Button(
                    label=chapter_label(title, number),
                    actions=[chapter(title, number)],
                )
            )
        return project, title

    def test_pages_that_cover_the_chapters_are_up_to_date(self) -> None:
        project, title = self.pages()
        assert staleness(project, title) == Staleness()
        assert not staleness(project, title)

    def test_the_start_of_the_title_is_part_of_it(self) -> None:
        project, title = self.pages(first_ms=1_000)
        assert not staleness(project, title)

    def test_the_chapters_are_put_in_order_once_for_all_the_buttons(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """The check runs at every change of the project: sorting the chapters of a long film for
        each of its buttons is what made a window with hundreds of chapters freeze.
        """
        project, title = self.pages(60)
        sorted_chapters = Title.sorted_chapters
        calls: list[int] = []

        def counting(self: Title) -> list[Chapter]:
            calls.append(1)
            return sorted_chapters(self)

        monkeypatch.setattr(Title, "sorted_chapters", counting)
        assert not staleness(project, title)
        assert len(calls) == 1

    def test_a_chapter_without_a_button(self) -> None:
        project, title = self.pages()
        title.chapters.append(Chapter(time_ms=999_000))
        assert staleness(project, title) == Staleness(missing=(7,))

    def test_a_button_for_a_chapter_that_is_gone(self) -> None:
        project, title = self.pages()
        del title.chapters[4:]
        assert staleness(project, title) == Staleness(surplus=2)

    def test_two_buttons_for_the_same_chapter(self) -> None:
        project, title = self.pages()
        project.menus[1].elements.append(Button(label="Chapitre 2", actions=[chapter(title, 2)]))
        assert staleness(project, title) == Staleness(surplus=1)

    def test_a_chapter_renamed(self) -> None:
        project, title = self.pages()
        title.chapters[1].name = "Autre"
        title.chapters[4].name = "Encore"
        assert staleness(project, title) == Staleness(renamed=(2, 5))

    def test_the_start_button_missing_or_too_many(self) -> None:
        project, title = self.pages(first_ms=1_000)
        title.chapters[0].time_ms = 0
        assert staleness(project, title) == Staleness(from_start_surplus=1)
        project, title = self.pages()
        title.chapters[0].time_ms = 500
        assert staleness(project, title) == Staleness(from_start_missing=True)

    def test_the_buttons_that_are_none_of_the_roles_are_not_counted(self) -> None:
        project, title = self.pages()
        project.menus[1].elements += [
            Button(label="Bonus", actions=[]),
            Button(label="Deux", actions=[chapter(title, 1), show()]),
        ]
        assert not staleness(project, title)

    def test_the_pages_of_another_title_are_not_counted(self) -> None:
        project, title = self.pages()
        other = Title(source_path=Path("g.mkv"), chapters=[Chapter(), Chapter(time_ms=10)])
        project.add_title(other)
        project.add_menu(
            Menu(
                chapter_pages=ChapterPages(title_id=other.id),
                elements=[Button(label="Chapitre 1", actions=[chapter(other, 1)])],
            )
        )
        assert not staleness(project, title)
        assert staleness(project, other) == Staleness(missing=(2,))
