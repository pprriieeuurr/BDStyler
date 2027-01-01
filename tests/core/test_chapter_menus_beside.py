"""Chapter menus whose buttons have the name of the chapter beside its picture (issue #47):
each cell of the grid holds the picture and the plate of the name, and an update keeps the
arrangement of the buttons.
"""

from __future__ import annotations

from dataclasses import replace
from typing import Any

import pytest

from bdstyler.core.chapter_menu_update import plan_update
from bdstyler.core.chapter_menus import ChapterMenuOptions, fitted_label
from bdstyler.core.chapter_series import apply_generation, plan_generation
from bdstyler.core.label_placement import placed_label
from bdstyler.core.navigation import auto_navigation
from bdstyler.core.thumbnail_area import label_font, plate_text_area
from bdstyler.models import (
    Button,
    Chapter,
    MenuResolution,
    Project,
    Rect,
    Title,
    VideoFormat,
    pages_of,
    reading_order,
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
    chosen = ChapterMenuOptions(thumbnails=True, label_place="right", **options)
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


def led(columns: int, rows: int, **options: Any) -> list[list[tuple[int | None, ...]]]:
    """Where the arrows of each button of each page lead, as the positions of the buttons."""
    title = film(columns * rows + 1, names=("Le début",), duration_ms=3_600_000)
    project = project_of(title)
    chosen = ChapterMenuOptions(thumbnails=True, columns=columns, rows=rows, **options)
    pages_for(project, title, chosen, measure=narrow)
    leads = []
    for page in reading_order(pages_of(project, title.id)):
        found = page.buttons()
        ids = [button.id for button in found]
        for button in found:
            around = button.navigation
            leads.append(
                [
                    None if target is None else ids.index(target)
                    for target in (around.up, around.down, around.left, around.right)
                ]
            )
    return [tuple(each) for each in leads]


@pytest.mark.parametrize("columns, rows", [(2, 2), (3, 2), (4, 3), (5, 4)])
def test_the_arrows_lead_as_between_buttons_with_their_names_inside(
    columns: int, rows: int
) -> None:
    # computed from the pictures alone, Left from a first chapter did not reach "Previous"
    assert led(columns, rows, label_place="right") == led(columns, rows)


@pytest.mark.parametrize("columns, rows", [(1, 3), (3, 2), (5, 4)])
@pytest.mark.parametrize("moved, narrowed", [(17, 0), (40, 0), (0, 17), (0, 40)])
def test_a_name_moved_or_narrowed_a_little_skips_no_button(
    columns: int, rows: int, moved: int, narrowed: int
) -> None:
    project, title = made(columns * rows + 1, columns=columns, rows=rows)
    for page in pages_of(project, title.id):
        expected = auto_navigation(page.buttons())
        links = {button.id for button in page.buttons() if button.thumbnail_title_id is None}
        chapters = chapter_buttons(page)
        button = chapters[min(1, len(chapters) - 1)]
        label = button.label_rect
        assert label is not None
        button.label_rect = Rect(
            label.x + moved + narrowed, label.y, label.width - narrowed, label.height
        )
        found = auto_navigation(page.buttons())
        for ident, before in expected.items():
            assert (found[ident].up, found[ident].down) == (before.up, before.down)
            # "Previous", which the first chapter of a row must still reach; in one column it is
            # not on the row of the chapters, and Left goes to what is nearest below
            if columns > 1 and before.left in links:
                assert found[ident].left == before.left


def test_without_pictures_the_names_stay_in_the_buttons() -> None:
    title = film(4)
    project = project_of(title)
    pages_for(project, title, ChapterMenuOptions(label_place="right"), measure=narrow)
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


#: Long names that a plate of the default grid holds only in smaller letters.
LONG_NAMES = (
    "Arrivée à l'aéroport de Lisbonne",
    "Les enfants ouvrent leurs cadeaux sous le sapin",
    "Interview de grand-père sur son enfance à la ferme",
    "Le repas",
)


def named(
    names: tuple[str, ...], *, resolution: MenuResolution = MenuResolution.HD_1080
) -> list[Button]:
    """The chapter buttons of the pages of a title whose chapters have these names."""
    title = film(len(names), names=names, duration_ms=3_600_000)
    project = project_of(title)
    if resolution is MenuResolution.HD_720:
        project.disc.video_format = VideoFormat.HD_720
    options = ChapterMenuOptions(thumbnails=True, label_place="right", columns=2, rows=2)
    if len(names) > 4:
        options = ChapterMenuOptions(thumbnails=True, label_place="right")
    pages_for(project, title, options)  # the estimate, which grows with the letters
    return buttons(project, title)


@pytest.mark.parametrize("resolution", list(MenuResolution))
def test_the_letters_of_all_the_pages_shrink_until_the_names_are_whole(
    resolution: MenuResolution,
) -> None:
    names = (*LONG_NAMES, "Retour", "Le départ", "La plage", "Le soir")  # two pages of six
    found = named(names, resolution=resolution)
    assert [button.label for button in found] == list(names)
    sizes = {label_font(button).size for button in found}  # as drawn
    short = {button.font.size for button in named(("A", "B", "C", "D", "E", "F", "G"))}
    assert len(sizes) == 1 and sizes == {button.font.size for button in found}
    if resolution is MenuResolution.HD_1080:
        assert min(short) > min(sizes) >= 22


def test_a_name_too_long_for_the_smallest_letters_does_not_shrink_the_others() -> None:
    short = named(("Le début", "La fin", "Le repas", "Le soir", "La nuit", "Le matin", "Midi"))
    found = named(("Le début", LONG, "Le repas", "Le soir", "La nuit", "Le matin", "Midi"))
    assert found[1].label.endswith("…")
    assert {button.font.size for button in found} == {button.font.size for button in short}


#: Pages that are the disc's menu, with the names beside the pictures.
SERIES = ChapterMenuOptions(standalone=True, thumbnails=True, label_place="right")


def series(*titles: Title) -> Project:
    """A new project whose chapter pages of ``titles`` make the menu of the disc."""
    project = Project.new("Disque")
    for title in titles:
        project.add_title(title)
    for title in titles:
        apply_generation(project, plan_generation(project, title.id, SERIES))
    return project


def arrows(project: Project, title: Title) -> list[tuple[str, int]]:
    """The buttons of navigation of the pages of ``title``: their text and size of letters."""
    return [
        (button.label, button.font.size)
        for page in reading_order(pages_of(project, title.id))
        for button in page.buttons()
        if button.thumbnail_title_id is None
    ]


def test_an_arrow_that_a_series_adds_does_not_take_the_small_letters_of_the_names() -> None:
    first = film(3, names=LONG_NAMES[1:2], name="A", duration_ms=600_000)
    second = film(9, name="B", duration_ms=600_000)
    project = series(first, second)
    assert buttons(project, first)[0].font.size < 30  # made small to fit the long name
    assert arrows(project, first) == [("Suivant", 40)]


def test_arrows_that_an_update_adds_do_not_take_the_small_letters_of_the_names() -> None:
    title = film(6, names=LONG_NAMES[1:2], duration_ms=600_000)
    project = series(title)
    assert arrows(project, title) == []
    title.chapters.append(Chapter(time_ms=100_000))
    updated(project, title)
    assert arrows(project, title) == [("Suivant", 40), ("Précédent", 40)]


def test_nothing_to_update_once_made() -> None:
    project, title = made()
    assert plan_update(project, title.id, measure=narrow).is_empty


@pytest.mark.parametrize("columns", [3, 4])
def test_nothing_to_update_once_made_with_the_letters_made_small(columns: int) -> None:
    title = film(9, names=(*LONG_NAMES, "Retour", "H" * 200), duration_ms=600_000)
    project = Project.new("Disque")
    project.add_title(title)
    options = replace(SERIES, columns=columns)
    apply_generation(project, plan_generation(project, title.id, options))
    assert plan_update(project, title.id).is_empty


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
    # the others stay: the heading, then the buttons but for their arrows (the last field)
    after = shape(project, title.id)[0]
    assert after[1] == before[0][1]
    assert [entry[:-1] for entry in after[2:5]] == [entry[:-1] for entry in before[0][2:5]]
    # two rows of several buttons now: the end of the first leads to the start of the second
    assert (found[2].navigation.right, found[3].navigation.left) == (found[3].id, found[2].id)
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
