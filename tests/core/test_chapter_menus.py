"""The generated chapter menus: how many pages, what each button does, how the pages are linked,
the grid and what is refused (issue 16, since 2.2.0). The labels are in
``test_chapter_menus_labels.py``, the look in ``test_chapter_menus_look.py``.
"""

from __future__ import annotations

import copy
import itertools
import math

import pytest

from bdstyler import i18n
from bdstyler.core.chapter_menus import (
    MIN_CHAPTERS,
    ChapterMenuError,
    ChapterMenuOptions,
    chapter_pages,
    refusal,
)
from bdstyler.core.menu_scaling import scaled_menu
from bdstyler.core.templates import get_template
from bdstyler.core.video_format import apply_video_format
from bdstyler.i18n import tr
from bdstyler.models import (
    MAX_COLUMNS,
    MAX_ROWS,
    Action,
    ActionKind,
    Menu,
    MenuResolution,
    Project,
    Rect,
    TextElement,
    VideoFormat,
    pages_of,
    validate_project,
)

from .chapter_menus_support import (
    chapter_buttons,
    film,
    labels,
    named,
    pages_for,
    project_of,
)


def chapters_of(pages: list[Menu]) -> list[int]:
    """The chapter number of the PLAY_CHAPTER buttons of all the pages, in order."""
    return [
        button.actions[0].chapter_number
        for page in pages
        for button in chapter_buttons(page)
        if button.actions[0].kind is ActionKind.PLAY_CHAPTER
    ]


class TestPages:
    @pytest.mark.parametrize(
        ("chapters", "count", "per_page"),
        [(2, 1, [2]), (6, 1, [6]), (7, 2, [6, 1]), (12, 2, [6, 6]), (13, 3, [6, 6, 1])],
    )
    def test_the_chapters_are_spread_over_pages_of_six(
        self, chapters: int, count: int, per_page: list[int]
    ) -> None:
        title = film(chapters)
        project = project_of(title)
        pages = chapter_pages(project, title.id)
        assert len(pages) == count
        assert [len(chapter_buttons(page)) for page in pages] == per_page

    @pytest.mark.parametrize("chapters", [2, 5, 6, 7, 11, 12, 13, 25])
    def test_button_n_plays_chapter_n_in_order(self, chapters: int) -> None:
        title = film(chapters)
        project = project_of(title)
        pages = chapter_pages(project, title.id)
        assert chapters_of(pages) == list(range(1, chapters + 1))
        for page in pages:
            for button in chapter_buttons(page):
                (action,) = button.actions
                assert action.title_id == title.id

    @pytest.mark.parametrize(("columns", "rows"), [(1, 1), (2, 1), (2, 3), (4, 2), (5, 4)])
    def test_the_grid_decides_how_many_a_page_holds(self, columns: int, rows: int) -> None:
        title = film(23)
        project = project_of(title)
        options = ChapterMenuOptions(columns=columns, rows=rows)
        pages = chapter_pages(project, title.id, options)
        size = columns * rows
        assert len(pages) == math.ceil(23 / size)
        assert [len(chapter_buttons(page)) for page in pages[:-1]] == [size] * (len(pages) - 1)
        assert chapters_of(pages) == list(range(1, 24))

    def test_every_page_carries_the_mark_with_the_grid(self) -> None:
        title = film(13)
        project = project_of(title)
        pages = chapter_pages(project, title.id, ChapterMenuOptions(columns=2, rows=3))
        for page in pages:
            assert page.chapter_pages is not None
            assert (page.chapter_pages.title_id, page.chapter_pages.columns) == (title.id, 2)
            assert page.chapter_pages.rows == 3

    def test_the_pages_are_named_by_the_title_and_their_number(self) -> None:
        title = film(13, name="Le Voyage")
        pages = chapter_pages(project_of(title), title.id)
        assert [page.name for page in pages] == [
            "Page 1 — Le Voyage",
            "Page 2 — Le Voyage",
            "Page 3 — Le Voyage",
        ]

    @pytest.mark.usefixtures("language")
    @pytest.mark.parametrize("code", ["fr", "en", "de", "es", "it", "pl"])
    def test_the_number_comes_first_so_that_a_name_cut_at_its_end_still_tells_the_pages_apart(
        self, code: str
    ) -> None:
        """The lists of the menus (the cards, the tabs, the choice of a menu) cut a long name at
        its end: the first characters of the names of the pages of a long title all differ.
        """
        i18n.install(code)
        title = film(40, name="Vacances d'été en famille, la montagne et la mer")
        pages = chapter_pages(project_of(title), title.id, ChapterMenuOptions(columns=1, rows=3))
        assert len(pages) == 14
        beginnings = {page.name[:10] for page in pages}
        assert len(beginnings) == len(pages), [page.name for page in pages]

    def test_a_title_without_a_name_is_called_chapters(self) -> None:
        title = film(3, name="  ")
        (page,) = chapter_pages(project_of(title), title.id)
        assert page.name == "Page 1 — Chapitres"
        heading = next(e for e in page.elements if isinstance(e, TextElement))
        assert heading.text == "Chapitres"

    def test_the_pages_are_new_menus_and_the_project_is_left_as_it_is(self) -> None:
        title = film(13)
        project = project_of(title)
        before = copy.deepcopy(project)
        pages = chapter_pages(project, title.id)
        assert project == before
        assert not {page.id for page in pages} & {menu.id for menu in project.menus}

    def test_the_names_of_two_titles_tell_their_pages_apart(self) -> None:
        first, second = film(7, name="Film"), film(7, name="Bonus")
        project = project_of(first, second)
        pages_for(project, first)
        pages_for(project, second)
        names = [menu.name for menu in project.menus]
        assert len(names) == len(set(names))
        assert len(pages_of(project, first.id)) == len(pages_of(project, second.id)) == 2


class TestTheStartOfTheTitle:
    def test_a_first_chapter_at_the_start_needs_no_button_for_it(self) -> None:
        title = film(7, first_ms=0)
        pages = chapter_pages(project_of(title), title.id)
        assert not any(
            button.actions[0].kind is ActionKind.JUMP_TITLE
            for page in pages
            for button in page.buttons()
            if button.actions
        )
        assert len(chapter_buttons(pages[0])) == 6

    def test_a_first_chapter_after_the_start_gets_a_button_that_plays_the_title(self) -> None:
        title = film(7, first_ms=10_000)
        project = project_of(title)
        pages = chapter_pages(project, title.id)
        first = pages[0].buttons()[0]
        assert first.label == "Depuis le début"
        assert first.actions == [Action(kind=ActionKind.JUMP_TITLE, title_id=title.id)]
        assert first.rect == Rect(160, 320, 480, 150)  # the first cell of the grid
        assert pages[0].default_button_id == first.id

    def test_it_takes_a_place_of_the_grid_so_a_page_holds_one_chapter_less(self) -> None:
        title = film(7, first_ms=10_000)
        pages = chapter_pages(project_of(title), title.id)
        assert [len(chapter_buttons(page)) for page in pages] == [6, 2]  # (1 + 5), (2)
        assert chapters_of(pages) == [1, 2, 3, 4, 5, 6, 7]

    @pytest.mark.parametrize(("chapters", "count"), [(5, 1), (6, 2), (11, 2), (12, 3)])
    def test_and_the_page_count_follows(self, chapters: int, count: int) -> None:
        title = film(chapters, first_ms=5000)
        pages = chapter_pages(project_of(title), title.id)
        assert len(pages) == count == math.ceil((chapters + 1) / 6)

    def test_the_start_is_on_the_first_page_only(self) -> None:
        title = film(14, first_ms=3000)
        pages = chapter_pages(project_of(title), title.id)
        starts = [
            page.name
            for page in pages
            for button in page.buttons()
            if button.actions and button.actions[0].kind is ActionKind.JUMP_TITLE
        ]
        assert starts == [pages[0].name]

    def test_the_chapters_are_those_of_the_title_in_time_whatever_the_order_they_were_made_in(
        self,
    ) -> None:
        title = film(4, names=["A", "B", "C", "D"])
        title.chapters.reverse()  # D C B A: the list is not sorted
        (page,) = chapter_pages(project_of(title), title.id)
        assert [(b.label, b.actions[0].chapter_number) for b in chapter_buttons(page)] == [
            ("A", 1),
            ("B", 2),
            ("C", 3),
            ("D", 4),
        ]


class TestTheLinks:
    @pytest.fixture
    def pages(self) -> list[Menu]:
        title = film(13)
        project = project_of(title)
        return pages_for(project, title)

    def test_previous_is_missing_on_the_first_page_and_aims_at_the_page_before(
        self, pages: list[Menu]
    ) -> None:
        assert "Précédent" not in labels(pages[0])
        for before, page in itertools.pairwise(pages):
            assert named(page, "Précédent").actions == [
                Action(kind=ActionKind.JUMP_MENU, menu_id=before.id)
            ]

    def test_next_is_missing_on_the_last_page_and_aims_at_the_page_after(
        self, pages: list[Menu]
    ) -> None:
        assert "Suivant" not in labels(pages[-1])
        for page, after in itertools.pairwise(pages):
            assert named(page, "Suivant").actions == [
                Action(kind=ActionKind.JUMP_MENU, menu_id=after.id)
            ]

    def test_back_is_on_every_page_and_leads_to_the_main_menu_by_default(
        self, pages: list[Menu]
    ) -> None:
        for page in pages:
            assert named(page, "Retour").actions == [Action(kind=ActionKind.JUMP_MENU)]

    def test_back_leads_where_the_user_chose(self) -> None:
        title = film(13)
        project = project_of(title, extra_menus=2)
        bonus = project.menus[2]
        pages = chapter_pages(project, title.id, ChapterMenuOptions(back_menu_id=bonus.id))
        for page in pages:
            assert named(page, "Retour").actions == [
                Action(kind=ActionKind.JUMP_MENU, menu_id=bonus.id)
            ]

    def test_a_single_page_has_only_back(self) -> None:
        title = film(4)
        (page,) = chapter_pages(project_of(title), title.id)
        assert labels(page)[-1:] == ["Retour"]
        assert "Suivant" not in labels(page) and "Précédent" not in labels(page)

    def test_a_middle_page_has_the_three(self, pages: list[Menu]) -> None:
        assert labels(pages[1])[-3:] == ["Précédent", "Retour", "Suivant"]

    def test_the_row_of_navigation_is_under_the_grid(self, pages: list[Menu]) -> None:
        for page in pages:
            grid = [button.rect for button in chapter_buttons(page)]
            for button in page.buttons():
                if button not in chapter_buttons(page):
                    assert button.rect.y == 830 and button.rect.height == 90
                    assert all(button.rect.y >= cell.bottom for cell in grid)

    def test_every_button_is_reachable_and_the_first_chapter_is_selected(
        self, pages: list[Menu]
    ) -> None:
        for page in pages:
            assert page.reachable_buttons() == {button.id for button in page.buttons()}
            assert page.default_button_id == chapter_buttons(page)[0].id

    def test_previous_is_at_the_left_back_in_the_middle_and_next_at_the_right(
        self, pages: list[Menu]
    ) -> None:
        previous, back, following = (
            named(pages[1], label) for label in ("Précédent", "Retour", "Suivant")
        )
        assert previous.rect.x == 160 and following.rect.right == 1760  # the edges of the grid
        assert back.rect.x + back.rect.width // 2 == 960  # the middle of the picture
        assert previous.navigation.right == back.id and back.navigation.right == following.id
        assert back.navigation.left == previous.id and following.navigation.left == back.id

    def test_the_arrows_move_between_the_buttons(self, pages: list[Menu]) -> None:
        middle = pages[1]
        for button in middle.buttons():
            assert button.navigation.targets(), button.label
        first = chapter_buttons(middle)[0]
        assert first.navigation.right == chapter_buttons(middle)[1].id
        assert first.navigation.down == chapter_buttons(middle)[3].id

    @pytest.mark.parametrize("grid", [(1, 1), (1, 4), (5, 1), (5, 4), (3, 2), (2, 2)])
    def test_every_grid_is_navigable_to_the_last_button(self, grid: tuple[int, int]) -> None:
        title = film(30)
        pages = chapter_pages(project_of(title), title.id, ChapterMenuOptions(*grid))
        for page in pages:
            assert page.reachable_buttons() == {button.id for button in page.buttons()}


class TestAValidProject:
    def test_the_project_is_clean_once_the_pages_are_in_it(self) -> None:
        title = film(13, first_ms=7000)
        project = project_of(title)
        assert validate_project(project) == []
        pages_for(project, title)
        assert validate_project(project) == []

    @pytest.mark.parametrize("columns", range(1, MAX_COLUMNS + 1))
    @pytest.mark.parametrize("rows", range(1, MAX_ROWS + 1))
    def test_every_grid_makes_clean_pages(self, columns: int, rows: int) -> None:
        title = film(26)
        project = project_of(title)
        pages_for(project, title, ChapterMenuOptions(columns=columns, rows=rows))
        assert validate_project(project) == []

    @pytest.mark.parametrize("columns", range(1, MAX_COLUMNS + 1))
    @pytest.mark.parametrize("rows", range(1, MAX_ROWS + 1))
    def test_the_cells_do_not_touch_each_other_nor_the_row_of_navigation(
        self, columns: int, rows: int
    ) -> None:
        title = film(max(columns * rows + 1, 3))  # a first page that is full, and a second
        pages = chapter_pages(
            project_of(title), title.id, ChapterMenuOptions(columns=columns, rows=rows)
        )
        rects = [button.rect for button in pages[0].buttons()]
        assert len(rects) == columns * rows + 2  # the grid, "Retour" and "Suivant"
        for index, rect in enumerate(rects):
            assert all(not rect.intersects(other) for other in rects[index + 1 :])
        assert max(rect.bottom for rect in rects[:-2]) <= 800 < rects[-1].y

    @pytest.mark.parametrize(
        ("grid", "cell", "left", "gap"),
        [
            ((1, 1), (760, 150), 580, 0),  # one cell is at most 760 wide, and centered
            ((2, 1), (760, 150), 160, 80),
            ((3, 2), (480, 150), 160, 80),
            ((4, 3), (370, 133), 160, 40),  # beyond three columns the gap is 40
            ((5, 4), (288, 90), 160, 40),
        ],
    )
    def test_the_size_and_the_place_of_the_cells(
        self, grid: tuple[int, int], cell: tuple[int, int], left: int, gap: int
    ) -> None:
        """The room is 1600 x 480 pixels from (160, 320): the cells fill it as far as they may."""
        title = film(grid[0] * grid[1] + 1)
        options = ChapterMenuOptions(columns=grid[0], rows=grid[1])
        first, *_ = chapter_pages(project_of(title), title.id, options)
        cells = [button.rect for button in chapter_buttons(first)]
        assert {(rect.width, rect.height) for rect in cells} == {cell}
        assert cells[0].x == left and cells[0].y == 320
        if grid[0] > 1:
            assert cells[1].x - cells[0].right == gap
        if grid[1] > 1:
            assert cells[grid[0]].y - cells[0].bottom == 40

    def test_the_cells_of_the_grid_are_those_of_the_chapter_menu_of_the_templates(self) -> None:
        template = get_template("movie").build().menus[1]
        title = film(6)
        (page,) = chapter_pages(project_of(title), title.id)
        assert [b.rect for b in chapter_buttons(page)] == [b.rect for b in template.buttons()[:6]]
        assert named(page, "Retour").rect == named(template, "Retour").rect

    def test_a_disc_of_720_gets_pages_of_720(self) -> None:
        title = film(13, first_ms=5000)
        project = project_of(title)
        apply_video_format(project, VideoFormat.HD_720)
        pages = pages_for(project, title)
        assert {page.resolution for page in pages} == {MenuResolution.HD_720}
        cells = [button.rect for button in chapter_buttons(pages[0])]
        assert {(rect.width, rect.height) for rect in cells} == {(320, 100)}
        assert validate_project(project) == []

    def test_the_720_pages_are_the_1080_pages_taken_down(self) -> None:
        title = film(9)
        low = project_of(title)
        apply_video_format(low, VideoFormat.HD_720)
        high = project_of(title)
        for low_page, high_page in zip(
            chapter_pages(low, title.id), chapter_pages(high, title.id), strict=True
        ):
            assert [b.rect for b in low_page.buttons()] == [
                b.rect for b in scaled_menu(high_page, MenuResolution.HD_720).buttons()
            ]

    def test_no_grid_beyond_what_a_page_holds(self) -> None:
        for columns, rows in [(0, 1), (MAX_COLUMNS + 1, 1), (1, 0), (1, MAX_ROWS + 1)]:
            with pytest.raises(ValueError, match="ChapterMenuOptions"):
                ChapterMenuOptions(columns=columns, rows=rows)
        assert ChapterMenuOptions(columns=MAX_COLUMNS, rows=MAX_ROWS)

    def test_a_project_that_has_only_its_main_menu_gets_pages(self) -> None:
        """The usual project of a new user: the main menu and nothing else."""
        title = film(13)
        project = Project.new("Seul")
        project.add_title(title)
        pages = pages_for(project, title)
        assert [menu.name for menu in project.menus] == [
            "Menu principal",
            *(page.name for page in pages),
        ]
        assert project.main_menu() is project.menus[0]  # the pages never become the main menu
        for page in pages:
            assert named(page, "Retour").actions[0].menu_id is None  # the main menu
        assert not [i for i in validate_project(project) if i.menu_id in {p.id for p in pages}]


class TestThumbnails:
    def test_they_are_off_by_default(self) -> None:
        title = film(7)
        for page in chapter_pages(project_of(title), title.id):
            assert all(button.thumbnail_title_id is None for button in page.buttons())

    def test_a_chapter_shows_the_picture_a_little_after_its_start(self) -> None:
        title = film(7, first_ms=10_000, step_ms=20_000)
        pages = chapter_pages(project_of(title), title.id, ChapterMenuOptions(thumbnails=True))
        shown = {
            (button.label, button.thumbnail_title_id, button.thumbnail_time_ms)
            for page in pages
            for button in chapter_buttons(page)
        }
        assert ("Depuis le début", title.id, 1000) in shown  # half of 10 s: more than a second
        assert ("Chapitre 1", title.id, 11_000) in shown
        assert ("Chapitre 7", title.id, 130_000 + 1000) in shown  # the last one: duration unknown
        assert len(shown) == 8

    def test_never_further_than_half_the_way_to_the_next_chapter(self) -> None:
        title = film(3, step_ms=1500)  # chapters 1.5 s apart: half is 750 ms
        (page,) = chapter_pages(project_of(title), title.id, ChapterMenuOptions(thumbnails=True))
        assert [b.thumbnail_time_ms for b in chapter_buttons(page)] == [750, 2250, 3000 + 1000]

    def test_nor_beyond_the_end_of_the_title(self) -> None:
        title = film(3, step_ms=10_000, duration_ms=20_400)  # the last chapter lasts 400 ms
        project = project_of(title)
        pages = pages_for(project, title, ChapterMenuOptions(thumbnails=True))
        times = [b.thumbnail_time_ms for page in pages for b in chapter_buttons(page)]
        assert times == [1000, 11_000, 20_200]
        assert not [i for i in validate_project(project) if i.code.startswith("button.thumb")]

    def test_the_picture_comes_from_the_title_of_the_pages(self) -> None:
        film_title, bonus = film(7), film(7, name="Bonus")
        project = project_of(film_title, bonus)
        pages = chapter_pages(project, bonus.id, ChapterMenuOptions(thumbnails=True))
        assert {b.thumbnail_title_id for p in pages for b in chapter_buttons(p)} == {bonus.id}

    def test_the_navigation_buttons_show_no_picture(self) -> None:
        title = film(13)
        pages = chapter_pages(project_of(title), title.id, ChapterMenuOptions(thumbnails=True))
        for page in pages:
            for button in page.buttons():
                if button not in chapter_buttons(page):
                    assert button.thumbnail_title_id is None

    def test_the_letters_fit_the_room_under_the_picture(self) -> None:
        title = film(26)
        project = project_of(title)
        for rows in range(1, MAX_ROWS + 1):
            pages = chapter_pages(project, title.id, ChapterMenuOptions(rows=rows, thumbnails=True))
            button = chapter_buttons(pages[0])[0]
            line = 1.2 * button.font.size
            assert line <= 0.38 * (button.rect.height - 8) - 4 + 1, (rows, button.font.size)

    def test_the_chapters_are_taken_in_time_when_the_list_is_not_sorted(self) -> None:
        title = film(4, step_ms=10_000)
        title.chapters.reverse()
        (page,) = chapter_pages(project_of(title), title.id, ChapterMenuOptions(thumbnails=True))
        assert [b.thumbnail_time_ms for b in chapter_buttons(page)] == [
            1000,
            11_000,
            21_000,
            31_000,
        ]

    def test_the_pages_with_pictures_are_clean(self) -> None:
        title = film(13, first_ms=4000)
        project = project_of(title)
        pages_for(project, title, ChapterMenuOptions(thumbnails=True))
        assert validate_project(project) == []


class TestWhatIsRefused:
    def test_a_title_that_does_not_exist(self) -> None:
        project = project_of(film(7))
        reason = refusal(project, "inconnu")
        assert reason == "Ce titre n'existe pas dans le projet."
        with pytest.raises(ChapterMenuError, match="n'existe pas"):
            chapter_pages(project, "inconnu")

    def test_a_title_that_waits_for_its_video(self) -> None:
        title = film(7, source=False)
        project = project_of(title)
        reason = refusal(project, title.id)
        assert reason is not None and "n'a pas encore de vidéo" in reason and "Film" in reason
        with pytest.raises(ChapterMenuError) as caught:
            chapter_pages(project, title.id)
        assert str(caught.value) == reason

    def test_a_file_without_video(self) -> None:
        title = film(7, duration_ms=60_000, video=False)
        reason = refusal(project_of(title), title.id)
        assert reason is not None and "ne contient pas de vidéo" in reason

    def test_a_video_that_is_not_analysed_yet_is_taken_as_it_is(self) -> None:
        title = film(7)
        assert title.media is None
        assert refusal(project_of(title), title.id) is None

    @pytest.mark.parametrize("chapters", range(MIN_CHAPTERS))
    def test_fewer_than_two_chapters(self, chapters: int) -> None:
        title = film(chapters)
        project = project_of(title)
        before = copy.deepcopy(project)
        reason = refusal(project, title.id)
        assert reason is not None
        assert "au moins deux chapitres" in reason and f"il en a {chapters}" in reason
        with pytest.raises(ChapterMenuError) as caught:
            chapter_pages(project, title.id)
        assert str(caught.value) == reason
        assert project == before

    def test_two_chapters_are_enough(self) -> None:
        title = film(MIN_CHAPTERS)
        assert refusal(project_of(title), title.id) is None

    def test_a_title_that_has_its_pages_already(self) -> None:
        title = film(7)
        project = project_of(title)
        assert refusal(project, title.id) is None
        pages_for(project, title)
        reason = refusal(project, title.id)
        assert reason is not None and "a déjà un menu de chapitres" in reason
        assert "mettez-le à jour" in reason
        with pytest.raises(ChapterMenuError):
            chapter_pages(project, title.id)

    def test_a_project_without_any_menu(self) -> None:
        """A page would become the main menu of the project, and Back would lead to itself."""
        title = film(7)
        project = Project()
        project.add_title(title)
        reason = refusal(project, title.id)
        assert reason is not None and "aucun menu" in reason
        with pytest.raises(ChapterMenuError):
            chapter_pages(project, title.id)

    def test_a_menu_that_does_not_exist_cannot_be_the_way_back_or_the_style(self) -> None:
        title = film(7)
        project = project_of(title)
        with pytest.raises(ChapterMenuError, match="Retour"):
            chapter_pages(project, title.id, ChapterMenuOptions(back_menu_id="absent"))
        with pytest.raises(ChapterMenuError, match="style"):
            chapter_pages(project, title.id, ChapterMenuOptions(style_from="absent"))

    def test_the_reasons_are_sentences_in_the_language_of_the_interface(
        self, language: None
    ) -> None:
        assert i18n.install("en") == "en"
        title = film(1)
        reason = refusal(project_of(title), title.id)
        assert reason is not None and "at least two chapters" in reason
        assert "au moins" not in reason
        assert tr("Retour") == "Back"

    def test_replacing_asks_for_pages_to_exist(self) -> None:
        title = film(7)
        project = project_of(title)
        reason = refusal(project, title.id, replacing=True)
        assert reason is not None and "pas de menu de chapitres à mettre à jour" in reason
        pages_for(project, title)
        assert refusal(project, title.id, replacing=True) is None

    def test_replacing_still_wants_a_title_with_its_video_and_chapters(self) -> None:
        slot, short = film(7, source=False, name="Vide"), film(1, name="Court")
        project = project_of(slot, short)
        assert "pas encore de vidéo" in (refusal(project, slot.id, replacing=True) or "")
        assert "au moins deux" in (refusal(project, short.id, replacing=True) or "")
        assert refusal(project, "inconnu", replacing=True) is not None

    def test_replacing_does_not_ask_for_a_menu_to_go_back_to(self) -> None:
        title = film(7)
        project = project_of(title)
        pages_for(project, title)
        project.menus.pop(0)  # the pages remain, the main menu is gone
        assert refusal(project, title.id, replacing=True) is None
