"""Chapter menus whose names are apart from the pictures of their buttons, on any side
(``ChapterMenuOptions.label_place``): the two boxes of each button fill its cell of the grid, on
menus of 1920 × 1080 and of 1280 × 720, the arrows are those of buttons with their names inside,
and an update keeps the side. The names at the right, the first side that was offered, are also
in ``test_chapter_menus_beside.py``.
"""

from __future__ import annotations

from collections.abc import Sequence

import pytest

from bdstyler.core.chapter_menu_update import plan_update
from bdstyler.core.chapter_menus import ChapterMenuOptions
from bdstyler.core.chapter_series import apply_generation, plan_generation
from bdstyler.core.label_placement import GAP, Placement, placed_label
from bdstyler.core.menu_scaling import ratio, scale_rect_by_edges, scaled_menu
from bdstyler.core.thumbnail_area import label_font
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

from .chapter_menus_support import chapter_buttons, film, pages_for, project_of, updated

SIDES: tuple[Placement, ...] = ("below", "right", "left", "above")
GRIDS = [(1, 1), (2, 2), (3, 2), (5, 4)]
#: Names that a plate of 2 x 2 holds only in smaller letters, on any side.
LONG_NAMES = (
    "Arrivée à l'aéroport de Lisbonne",
    "Les enfants ouvrent leurs cadeaux sous le sapin",
    "Interview de grand-père sur son enfance à la ferme",
    "Le repas",
)


def titled(
    chapters: int,
    *,
    names: Sequence[str] = ("Le début",),
    resolution: MenuResolution = MenuResolution.HD_1080,
) -> tuple[Project, Title]:
    title = film(chapters, names=names, duration_ms=3_600_000)
    project = project_of(title)
    if resolution is MenuResolution.HD_720:  # the disc and its main menu
        project.disc.video_format = VideoFormat.HD_720
        project.menus = [scaled_menu(menu, resolution) for menu in project.menus]
    return project, title


def generated(
    chapters: int,
    place: Placement = "inside",
    *,
    columns: int = 3,
    rows: int = 2,
    names: Sequence[str] = ("Le début",),
    resolution: MenuResolution = MenuResolution.HD_1080,
) -> tuple[Project, Title]:
    """A project whose chapter pages, with pictures, have their names at ``place``."""
    project, title = titled(chapters, names=names, resolution=resolution)
    options = ChapterMenuOptions(thumbnails=True, label_place=place, columns=columns, rows=rows)
    pages_for(project, title, options)
    return project, title


def buttons(project: Project, title: Title) -> list[Button]:
    """The chapter buttons of the pages of ``title``, in the order of the chapters."""
    pages = reading_order(pages_of(project, title.id))
    return [button for page in pages for button in chapter_buttons(page)]


def errors(project: Project) -> list[str]:
    return [issue.code for issue in validate_project(project) if issue.severity.value == "error"]


@pytest.mark.parametrize("columns, rows", GRIDS)
@pytest.mark.parametrize("place", SIDES)
def test_the_name_is_on_the_side_asked_and_the_two_boxes_fill_the_cell(
    place: Placement, columns: int, rows: int
) -> None:
    chapters = columns * rows + 1
    project, title = generated(chapters, place, columns=columns, rows=rows)
    cells = [b.rect for b in buttons(*generated(chapters, columns=columns, rows=rows))]
    found = buttons(project, title)
    assert [b.footprint() for b in found] == cells
    for button, cell in zip(found, cells, strict=True):
        picture, label = button.rect, button.active_label()
        assert label is not None
        if place in ("below", "above"):  # as wide as the cell, both
            assert (picture.width, label.width) == (cell.width, cell.width)
            gap = label.y - picture.bottom if place == "below" else picture.y - label.bottom
        else:  # a 16:9 picture, and the plate as high as the cell
            assert (label.y, label.height) == (cell.y, cell.height)
            assert picture.width <= round(cell.width * 0.6)
            assert abs(picture.width * 9 - picture.height * 16) <= 16
            gap = label.x - picture.right if place == "right" else picture.x - label.right
        assert gap == GAP
    assert errors(project) == []
    assert plan_update(project, title.id).is_empty


@pytest.mark.parametrize("columns, rows", GRIDS)
@pytest.mark.parametrize("place", SIDES)
def test_on_menus_of_1280_by_720_the_boxes_fill_the_scaled_cell(
    place: Placement, columns: int, rows: int
) -> None:
    chapters = columns * rows + 1
    size = MenuResolution.HD_720
    project, title = generated(chapters, place, columns=columns, rows=rows, resolution=size)
    wide = buttons(*generated(chapters, columns=columns, rows=rows))
    factor = ratio(MenuResolution.HD_1080, size)
    found = buttons(project, title)
    assert [b.footprint() for b in found] == [scale_rect_by_edges(b.rect, factor) for b in wide]
    # the plates hold the letters as they are there: none is drawn smaller
    assert [label_font(b).size for b in found] == [b.font.size for b in found]
    assert errors(project) == []
    assert plan_update(project, title.id).is_empty


@pytest.mark.parametrize("resolution", list(MenuResolution))
@pytest.mark.parametrize("columns, rows", GRIDS)
@pytest.mark.parametrize("place", ["below", "above"])
def test_below_and_above_are_where_the_properties_put_the_name(
    place: Placement, columns: int, rows: int, resolution: MenuResolution
) -> None:
    chapters = columns * rows + 1
    grid = {"columns": columns, "rows": rows, "resolution": resolution}
    inside = buttons(*generated(chapters, **grid))  # type: ignore[arg-type]
    made = buttons(*generated(chapters, place, **grid))  # type: ignore[arg-type]
    bounds = Rect(0, 0, *resolution.size)
    for button, expected in zip(inside, made, strict=True):
        assert button.font.size == expected.font.size  # short names: no smaller letters
        assert placed_label(button, place, bounds) == (expected.rect, expected.label_rect)


@pytest.mark.parametrize("resolution", list(MenuResolution))
@pytest.mark.parametrize("place", SIDES)
def test_an_update_after_new_chapters_keeps_the_side(
    place: Placement, resolution: MenuResolution
) -> None:
    project, title = generated(4, place, resolution=resolution)  # one page, with room for two
    first = buttons(project, title)[0]
    title.chapters += [Chapter(time_ms=100_000 + 10_000 * n) for n in range(3)]
    updated(project, title)
    found = buttons(project, title)
    assert (len(found), len(pages_of(project, title.id))) == (7, 2)  # a page came
    cells = [b.rect for b in buttons(*generated(7, resolution=resolution))]
    assert [b.footprint() for b in found] == cells
    for new in found[4:]:
        assert new.label_rect == first.label_rect
        assert (new.rect.width, new.rect.height) == (first.rect.width, first.rect.height)
    assert errors(project) == []
    assert plan_update(project, title.id).is_empty


@pytest.mark.parametrize("resolution", list(MenuResolution))
@pytest.mark.parametrize("place", SIDES)
def test_long_names_make_the_letters_smaller_down_to_their_floor(
    place: Placement, resolution: MenuResolution
) -> None:
    names = (*LONG_NAMES, "Retour", "Le départ", "La plage", "Le soir")  # two pages of four
    grid = {"names": names, "columns": 2, "rows": 2, "resolution": resolution}
    inside = buttons(*generated(len(names), **grid))  # type: ignore[arg-type]
    found = buttons(*generated(len(names), place, **grid))  # type: ignore[arg-type]
    [size] = {b.font.size for b in found}  # the same on every page
    assert {label_font(b).size for b in found} == {size}  # and drawn at it
    full = inside[0].font.size
    if place in ("below", "above"):  # their plates hold one line: not under 80 %
        assert round(0.8 * full) <= size < full
    else:  # several lines beside the picture: not under 22 pixels of a 1080 menu
        floor = 22 if resolution is MenuResolution.HD_1080 else 15
        assert floor <= size <= full
    assert sum(b.label == name for b, name in zip(found, names, strict=True)) >= sum(
        b.label == name for b, name in zip(inside, names, strict=True)
    )


@pytest.mark.parametrize("place", SIDES)
def test_a_name_that_no_letters_hold_leaves_the_letters_of_the_others(place: Placement) -> None:
    short = buttons(*generated(7, place, names=("Le début", "La fin")))
    long = buttons(*generated(7, place, names=("Le début", "H" * 200)))
    assert long[1].label.endswith("…")
    assert [b.font.size for b in long] == [b.font.size for b in short]


@pytest.mark.parametrize("place", SIDES)
def test_a_wide_border_keeps_the_two_boxes_in_the_cell(place: Placement) -> None:
    def page_of(at: Placement) -> list[Button]:
        project, title = titled(21)
        main = project.main_menu()
        assert main is not None
        style = main.buttons()[0].style
        for state in (style.normal, style.selected, style.activated):
            state.border_width = 30
        options = ChapterMenuOptions(thumbnails=True, label_place=at, columns=5, rows=4)
        pages_for(project, title, options)
        return buttons(project, title)

    assert [b.footprint() for b in page_of(place)] == [b.rect for b in page_of("inside")]


@pytest.mark.parametrize("place", SIDES)
def test_without_pictures_the_names_stay_in_the_buttons(place: Placement) -> None:
    project, title = titled(4)
    pages_for(project, title, ChapterMenuOptions(label_place=place))
    assert all(button.label_rect is None for button in buttons(project, title))


def arrows_of_the_pages(columns: int, rows: int, place: Placement) -> list[list[int | None]]:
    """Where the arrows of each button of three pages lead, as the positions of the buttons."""
    project, title = generated(2 * columns * rows + 1, place, columns=columns, rows=rows)
    leads: list[list[int | None]] = []
    for page in reading_order(pages_of(project, title.id)):
        found = page.buttons()
        ids = [button.id for button in found]
        for button in found:
            around = button.navigation
            targets = (around.up, around.down, around.left, around.right)
            leads.append([None if target is None else ids.index(target) for target in targets])
    return leads


@pytest.mark.parametrize("columns, rows", [(2, 2), (3, 2), (4, 3), (5, 4)])
@pytest.mark.parametrize("place", SIDES)
def test_the_arrows_lead_as_between_buttons_with_their_names_inside(
    place: Placement, columns: int, rows: int
) -> None:
    assert arrows_of_the_pages(columns, rows, place) == arrows_of_the_pages(columns, rows, "inside")


@pytest.mark.parametrize("place", ["inside", *SIDES])
def test_left_from_the_first_chapter_of_a_page_reaches_previous(place: Placement) -> None:
    project, title = generated(13, place)  # three pages of 3 x 2
    second = reading_order(pages_of(project, title.id))[1]
    [previous] = [button for button in second.buttons() if button.label == "Précédent"]
    assert chapter_buttons(second)[0].navigation.left == previous.id


@pytest.mark.parametrize("place", SIDES)
def test_pages_that_are_the_disc_menu_keep_the_side_and_the_letters_of_their_arrows(
    place: Placement,
) -> None:
    first = film(3, names=LONG_NAMES[1:2], name="A", duration_ms=600_000)
    second = film(9, name="B", duration_ms=600_000)
    project = Project.new("Disque")
    for title in (first, second):
        project.add_title(title)
    options = ChapterMenuOptions(standalone=True, thumbnails=True, label_place=place)
    for title in (first, second):
        apply_generation(project, plan_generation(project, title.id, options))

    def links(title: Title) -> list[tuple[str, int]]:
        return [
            (button.label, button.font.size)
            for page in reading_order(pages_of(project, title.id))
            for button in page.buttons()
            if button.thumbnail_title_id is None
        ]

    assert links(first) == [("Suivant", 40)]  # not the small letters of the names
    assert plan_update(project, first.id).is_empty and plan_update(project, second.id).is_empty
    first.chapters += [Chapter(time_ms=100_000 + 10_000 * n) for n in range(4)]
    updated(project, first)
    found = buttons(project, first)
    assert len(found) == 7
    assert {button.label_rect for button in found} == {found[0].label_rect}
    assert links(first) == [("Suivant", 40), ("Précédent", 40), ("Suivant", 40)]
    assert errors(project) == []
    assert plan_update(project, first.id).is_empty
