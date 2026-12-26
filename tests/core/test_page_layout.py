"""The two helpers that the templates and the generated chapter menus share: a grid of cells and
the navigation of a menu (issue 16, since 2.2.0). They moved out of the templates unchanged: what
the templates draw is pinned by their own tests and by a comparison of the files they write.
"""

from __future__ import annotations

import inspect

from bdstyler.core import page_layout, templates
from bdstyler.core.navigation import auto_navigation
from bdstyler.core.page_layout import finish, grid
from bdstyler.models import Button, Menu, Rect, TextElement


def cells(columns: int, rows: int) -> list[Rect]:
    return grid(columns, rows, x=160, y=320, width=480, height=150, gap_x=80, gap_y=40)


class TestGrid:
    def test_the_cells_of_a_generated_chapter_page(self) -> None:
        assert cells(3, 2) == [
            Rect(160, 320, 480, 150),
            Rect(720, 320, 480, 150),
            Rect(1280, 320, 480, 150),
            Rect(160, 510, 480, 150),
            Rect(720, 510, 480, 150),
            Rect(1280, 510, 480, 150),
        ]

    def test_the_cells_come_row_by_row(self) -> None:
        found = cells(4, 3)
        assert [rect.y for rect in found] == [320] * 4 + [510] * 4 + [700] * 4
        assert [rect.x for rect in found[:4]] == [160, 720, 1280, 1840]

    def test_a_cell_has_the_size_asked_whatever_its_place(self) -> None:
        assert {(rect.width, rect.height) for rect in cells(5, 4)} == {(480, 150)}

    def test_the_number_of_cells_is_columns_times_rows(self) -> None:
        assert [len(cells(c, r)) for c, r in [(1, 1), (5, 4), (2, 3), (4, 1)]] == [1, 20, 6, 4]

    def test_no_gap_puts_the_cells_side_by_side(self) -> None:
        found = grid(3, 1, x=0, y=0, width=100, height=50, gap_x=0, gap_y=0)
        assert [rect.x for rect in found] == [0, 100, 200]

    def test_no_cell_when_nothing_is_asked(self) -> None:
        assert cells(0, 3) == [] and cells(3, 0) == []

    def test_the_cells_do_not_overlap(self) -> None:
        found = cells(5, 4)
        for index, rect in enumerate(found):
            assert all(not rect.intersects(other) for other in found[index + 1 :])

    def test_the_columns_and_the_rows_are_not_swapped(self) -> None:
        found = cells(2, 3)
        assert {rect.x for rect in found} == {160, 720} and {rect.y for rect in found} == {
            320,
            510,
            700,
        }


class TestFinish:
    def menu(self) -> Menu:
        buttons = [Button(label=str(n), rect=rect) for n, rect in enumerate(cells(2, 2))]
        return Menu(name="m", elements=[TextElement(text="titre"), *buttons])

    def test_it_returns_the_menu_it_was_given(self) -> None:
        menu = self.menu()
        assert finish(menu) is menu

    def test_the_first_button_is_selected_on_opening(self) -> None:
        menu = finish(self.menu())
        assert menu.default_button_id == menu.buttons()[0].id

    def test_a_menu_without_buttons_has_no_default(self) -> None:
        menu = Menu(name="vide", elements=[TextElement(text="seul")], default_button_id="x")
        assert finish(menu).default_button_id is None

    def test_every_button_gets_the_navigation_of_its_place(self) -> None:
        menu = self.menu()
        expected = auto_navigation(menu.buttons())
        finish(menu)
        assert {b.id: b.navigation for b in menu.buttons()} == expected
        first, second, third, fourth = menu.buttons()
        assert first.navigation.right == second.id and first.navigation.down == third.id
        assert fourth.navigation.left == third.id and fourth.navigation.up == second.id

    def test_the_other_elements_are_left_alone(self) -> None:
        menu = self.menu()
        before = menu.elements[0]
        finish(menu)
        assert menu.elements[0] is before and len(menu.elements) == 5


class TestTheTemplatesUseThem:
    def test_the_templates_take_the_helpers_they_always_had(self) -> None:
        """The two were private to the templates: they are the same functions, moved."""
        assert templates._grid is page_layout.grid
        assert templates._finish is page_layout.finish

    def test_they_are_no_longer_defined_in_the_templates(self) -> None:
        source = inspect.getsource(templates)
        assert "def _grid(" not in source and "def _finish(" not in source

    def test_the_chapter_menu_of_a_template_is_laid_out_by_the_grid(self) -> None:
        film = templates.get_template("movie").build("gold")
        chapters = film.menus[1]
        # its own cells, high enough for the picture of each chapter
        pictures = grid(3, 2, x=240, y=250, width=440, height=300, gap_x=60, gap_y=30)
        assert [b.rect for b in chapters.buttons()[:6]] == pictures
        assert chapters.default_button_id == chapters.buttons()[0].id
