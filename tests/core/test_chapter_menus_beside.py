"""Chapter menus whose buttons have the name of the chapter beside its picture (issue #47):
each cell of the grid holds the picture and the plate of the name, and an update keeps the
arrangement of the buttons.
"""

from __future__ import annotations

from typing import Any

import pytest

from bdstyler.core.chapter_menu_update import plan_update
from bdstyler.core.chapter_menus import ChapterMenuOptions, fitted_label
from bdstyler.core.label_placement import placed_label
from bdstyler.core.thumbnail_area import label_font, plate_text_area
from bdstyler.models import (
    Button,
    Chapter,
    Project,
    Rect,
    Title,
    pages_of,
    validate_project,
)

from .chapter_menus_support import (
    chapter_buttons,
    film,
    narrow,
    pages_for,
    project_of,
    shape,
    updated,
)

LONG = "Un nom de chapitre beaucoup trop long pour tenir sur une seule ligne d'un bouton"


def made(chapters: int = 7, **options: Any) -> tuple[Project, Title]:
    """A project whose chapter pages have their names beside their pictures."""
    title = film(chapters, names=("Le début", LONG), duration_ms=3_600_000)
    project = project_of(title)
    chosen = ChapterMenuOptions(thumbnails=True, labels_beside=True, **options)
    pages_for(project, title, chosen, measure=narrow)
    return project, title


def cells(chapters: int = 7, **options: Any) -> list[Rect]:
    """The boxes of the buttons of the same pages with the names under the pictures."""
    title = film(chapters, names=("Le début", LONG), duration_ms=3_600_000)
    project = project_of(title)
    pages_for(project, title, ChapterMenuOptions(thumbnails=True, **options), measure=narrow)
    return [b.rect for page in pages_of(project, title.id) for b in chapter_buttons(page)]


def buttons(project: Project, title: Title) -> list[Button]:
    return [b for page in pages_of(project, title.id) for b in chapter_buttons(page)]


def errors(project: Project) -> list[str]:
    return [issue.code for issue in validate_project(project) if issue.severity.value == "error"]


@pytest.mark.parametrize("columns, rows", [(1, 1), (2, 2), (3, 2), (5, 4)])
def test_each_cell_holds_the_picture_at_the_left_and_the_name_beside_it(
    columns: int, rows: int
) -> None:
    project, title = made(columns=columns, rows=rows)
    found = buttons(project, title)
    assert [b.footprint() for b in found] == cells(columns=columns, rows=rows)
    for button in found:
        label = button.active_label()
        assert label is not None
        assert label.x >= button.rect.right and label.bottom <= button.footprint().bottom
        assert button.rect.width <= round(button.footprint().width * 0.6)
        assert abs(button.rect.width * 9 - button.rect.height * 16) <= 16
    assert errors(project) == []


def test_without_pictures_the_names_stay_in_the_buttons() -> None:
    title = film(4)
    project = project_of(title)
    pages_for(project, title, ChapterMenuOptions(labels_beside=True), measure=narrow)
    assert all(button.label_rect is None for button in buttons(project, title))


def test_a_long_name_takes_the_lines_of_its_plate_in_its_letters() -> None:
    project, title = made(columns=3, rows=2)
    long = buttons(project, title)[1]
    assert long.label.endswith("…") and LONG.startswith(long.label[:-1])
    assert label_font(long).size == long.font.size  # not made smaller to fit
    area = plate_text_area(long)
    assert area is not None and area.height >= 2 * long.font.size
    assert len(long.label) > len(fitted_label(_narrowed(long), LONG, narrow))


def _narrowed(button: Button) -> Button:
    """``button`` with a plate half as wide, to compare what each holds."""
    label = button.label_rect
    assert label is not None
    return Button(
        rect=button.rect,
        font=button.font,
        style=button.style,
        thumbnail_title_id=button.thumbnail_title_id,
        label_rect=Rect(label.x, label.y, label.width // 2, label.height),
    )


def test_nothing_to_update_once_made() -> None:
    project, title = made()
    assert plan_update(project, title.id, measure=narrow).is_empty


def test_a_new_chapter_gets_the_arrangement_of_the_first() -> None:
    project, title = made(4, columns=3, rows=2)
    before = shape(project, title.id)
    title.chapters.append(Chapter(time_ms=100_000, name=LONG))
    updated(project, title)
    found = buttons(project, title)
    assert len(found) == 5
    new, first = found[-1], found[0]
    assert new.footprint() == cells(5, columns=3, rows=2)[-1]
    assert new.label_rect == first.label_rect
    assert (new.rect.width, new.rect.height) == (first.rect.width, first.rect.height)
    assert shape(project, title.id)[0][1:5] == before[0][1:5]  # the others stay
    assert plan_update(project, title.id, measure=narrow).is_empty


def test_the_names_placed_otherwise_keep_their_place_in_the_cells() -> None:
    project, title = made(4, columns=2, rows=2)
    page = pages_of(project, title.id)[0]
    for button in chapter_buttons(page):
        rect, label = placed_label(button, "below", page.bounds)
        button.rect, button.label_rect = rect, label
    assert plan_update(project, title.id, measure=narrow).is_empty
    title.chapters.append(Chapter(time_ms=100_000, name=LONG))
    updated(project, title)
    new = buttons(project, title)[-1]
    label = new.active_label()
    assert label is not None and label.y >= new.rect.bottom  # under, as the first
    assert new.footprint() == cells(5, columns=2, rows=2)[-1]


def test_a_button_whose_name_left_its_cell_is_laid_out_in_it_again() -> None:
    project, title = made(4, columns=2, rows=2)
    second = buttons(project, title)[1]
    cell = second.footprint()
    assert second.label_rect is not None
    second.label_rect = second.label_rect.moved(40, 0)  # wider than the cell now
    title.chapters.append(Chapter(time_ms=100_000))
    updated(project, title)
    second = buttons(project, title)[1]
    assert second.footprint() == cell
    assert second.label_rect is not None and second.label_rect.x > second.rect.width


def test_pages_without_pictures_made_again_keep_no_label_apart() -> None:
    title = film(4)
    project = project_of(title)
    pages_for(project, title, measure=narrow)
    first = buttons(project, title)[0]
    first.label_rect = Rect(0, 100, 100, 40)  # kept, not used: no picture
    title.chapters.append(Chapter(time_ms=100_000))
    updated(project, title)
    assert all(button.active_label() is None for button in buttons(project, title))
