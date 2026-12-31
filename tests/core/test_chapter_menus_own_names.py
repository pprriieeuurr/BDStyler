"""The names that BDStyler writes in chapter menus ("Chapitre 12", "Depuis le début") are not cut
with the names inside the buttons, or below or above the pictures (since 2.10.5): the
play-from-start button takes a short name where its long one would be cut, and wide letters make
the letters of all the chapter buttons smaller. Measured with the font of the Android application,
the same on every machine, or with a stand-in of a wide font.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

import pytest

from bdstyler.core.chapter_menu_update import plan_update
from bdstyler.core.chapter_menus import (
    ELLIPSIS,
    ChapterMenuOptions,
    TextMeasure,
    room,
)
from bdstyler.core.chapter_series import apply_generation, plan_generation
from bdstyler.core.label_placement import Placement
from bdstyler.core.menu_scaling import scaled_menu
from bdstyler.core.thumbnail_area import label_font
from bdstyler.i18n import in_language
from bdstyler.models import (
    ActionKind,
    Button,
    Chapter,
    FontStyle,
    MenuResolution,
    Project,
    Title,
    VideoFormat,
    pages_of,
    reading_order,
    validate_project,
)

from .chapter_menus_support import (
    chapter_buttons,
    film,
    liberation,
    pages_for,
    project_of,
    updated,
)

#: The short names of the play-from-start button; Italian's long one is never cut.
SHORT = {"fr": "Début", "en": "Start", "de": "Anfang", "es": "Comienzo", "it": "Inizio"}
LONG = {
    "fr": "Depuis le début",
    "en": "From the start",
    "de": "Von Anfang an",
    "es": "Desde el principio",
    "it": "Dall'inizio",
}


def wide(text: str, font: FontStyle) -> float:
    """A font as wide as Verdana bold: "Chapitre 10" does not fit 172 pixels at 27."""
    return 0.6 * font.size * len(text)


def menus(
    chapters: int = 12,
    *,
    columns: int = 5,
    rows: int = 2,
    resolution: MenuResolution = MenuResolution.HD_720,
    first_ms: int = 5_000,
    names: Sequence[str] = (),
    thumbnails: bool = False,
    place: Placement = "inside",
    measure: TextMeasure,
) -> tuple[Project, Title]:
    """A film whose first chapter starts after its beginning, and its chapter pages."""
    title = film(chapters, names=names, first_ms=first_ms, duration_ms=3_600_000)
    project = project_of(title)
    for button in project.menus[0].buttons():  # bold and upright, as in the templates
        button.font.bold, button.font.italic = True, False
    if resolution is MenuResolution.HD_720:
        project.disc.video_format = VideoFormat.HD_720
        project.menus = [scaled_menu(menu, resolution) for menu in project.menus]
    options = ChapterMenuOptions(
        columns=columns, rows=rows, thumbnails=thumbnails, label_place=place
    )
    pages_for(project, title, options, measure=measure)
    return project, title


def buttons(project: Project, title: Title) -> list[Button]:
    pages = reading_order(pages_of(project, title.id))
    return [button for page in pages for button in chapter_buttons(page)]


def start_of(found: list[Button]) -> Button:
    return next(b for b in found if b.actions[0].kind is ActionKind.JUMP_TITLE)


def cut(found: list[Button]) -> list[str]:
    return [b.label for b in found if b.label.endswith(ELLIPSIS)]


def errors(project: Project) -> list[str]:
    return [issue.code for issue in validate_project(project) if issue.severity.value == "error"]


@pytest.mark.parametrize("language", ["fr", "en", "de", "es", "it"])
@pytest.mark.parametrize("resolution", [MenuResolution.HD_1080, MenuResolution.HD_720])
@pytest.mark.parametrize("columns, rows", [(4, 2), (5, 1), (5, 2), (5, 4)])
@pytest.mark.parametrize("thumbnails", [False, True])
def test_no_name_that_bdstyler_writes_is_cut_inside_the_buttons(
    language: str,
    resolution: MenuResolution,
    columns: int,
    rows: int,
    thumbnails: bool,
    bundled_fonts: Path,
) -> None:
    measure = liberation(bundled_fonts)
    with in_language(language):
        project, title = menus(
            columns=columns,
            rows=rows,
            resolution=resolution,
            thumbnails=thumbnails,
            measure=measure,
        )
        found = buttons(project, title)
        assert cut(found) == []
        start = start_of(found)
        assert start.label in (LONG[language], SHORT[language])
        # the short name only where the long one does not fit in the letters that draw it
        if start.label != LONG[language]:
            assert measure(LONG[language], label_font(start)) > room(start)
        assert errors(project) == []
        assert plan_update(project, title.id, measure=measure).is_empty


@pytest.mark.parametrize("language", ["fr", "en", "de", "es", "it"])
def test_the_start_button_takes_its_short_name_in_five_columns(
    language: str, bundled_fonts: Path
) -> None:
    measure = liberation(bundled_fonts)
    with in_language(language):
        found = buttons(*menus(measure=measure))
        assert start_of(found).label == (LONG if language == "it" else SHORT)[language]
        assert {b.font.size for b in found} == {27}  # no letters are made smaller for it
        three = buttons(*menus(columns=3, measure=measure))
        assert start_of(three).label == LONG[language]


def test_wide_letters_shrink_until_the_numbered_names_are_whole() -> None:
    found = buttons(*menus(measure=wide))
    assert cut(found) == []
    assert {b.font.size for b in found} == {26}
    assert start_of(found).label == "Début"
    nine = buttons(*menus(9, measure=wide))  # "Chapitre 9" fits
    assert {b.font.size for b in nine} == {27}


def test_the_names_of_the_user_do_not_shrink_the_letters() -> None:
    mine = ("Un nom bien trop long pour un bouton",) * 12
    found = buttons(*menus(names=mine, measure=wide))
    assert {b.font.size for b in found} == {27}
    assert len(cut(found)) == 12


def test_a_chapter_named_like_the_short_name_shrinks_the_letters_instead(
    bundled_fonts: Path,
) -> None:
    measure = liberation(bundled_fonts)
    found = buttons(*menus(names=("début ",), measure=measure))
    assert [b.label for b in found[:2]] == ["Depuis le début", "début"]
    assert cut(found) == []
    sizes = {b.font.size for b in found}
    assert len(sizes) == 1 and sizes.pop() < 27


def test_under_a_picture_a_name_that_the_drawn_letters_hold_is_not_cut() -> None:
    def measure(text: str, font: FontStyle) -> float:
        return 0.58 * font.size * len(text)

    found = buttons(*menus(columns=4, thumbnails=True, measure=measure))
    start = start_of(found)
    assert label_font(start).size < start.font.size
    assert measure("Depuis le début", start.font) > room(start)
    assert start.label == "Depuis le début"
    assert cut(found) == []


def test_an_update_that_makes_the_start_button_writes_the_short_name(
    bundled_fonts: Path,
) -> None:
    measure = liberation(bundled_fonts)
    project, title = menus(first_ms=0, measure=measure)
    assert cut(buttons(project, title)) == []
    title.chapters[0].time_ms = 5_000
    updated(project, title, measure=measure)
    found = buttons(project, title)
    assert [b.label for b in found[:2]] == ["Début", "Chapitre 1"]
    assert cut(found) == []
    assert plan_update(project, title.id, measure=measure).is_empty
    title.chapters[0].time_ms = 0
    updated(project, title, measure=measure)
    assert buttons(project, title)[0].label == "Chapitre 1"


@pytest.mark.parametrize("language", ["fr", "en", "de", "es"])
@pytest.mark.parametrize("place", ["below", "above"])
def test_below_and_above_the_pictures_the_start_button_takes_its_short_name(
    language: str, place: Placement, bundled_fonts: Path
) -> None:
    measure = liberation(bundled_fonts)
    with in_language(language):
        project, title = menus(thumbnails=True, place=place, measure=measure)
        found = buttons(project, title)
        assert start_of(found).label == SHORT[language]
        assert cut(found) == []
        assert all(b.active_label() is not None for b in found)
        assert plan_update(project, title.id, measure=measure).is_empty


def test_an_update_leaves_no_two_buttons_with_the_short_name(bundled_fonts: Path) -> None:
    measure = liberation(bundled_fonts)
    project, title = menus(measure=measure)
    assert buttons(project, title)[0].label == "Début"
    title.chapters[0].name = "Début"
    updated(project, title, measure=measure)
    start, chapter = buttons(project, title)[:2]
    assert chapter.label == "Début"
    assert start.label.startswith("Depuis")
    assert plan_update(project, title.id, measure=measure).is_empty


def test_the_arrows_that_join_a_series_keep_their_letters() -> None:
    one = film(10, name="Un", duration_ms=3_600_000)
    two = film(10, name="Deux", duration_ms=3_600_000)
    project = project_of(one, two)
    for button in project.menus[0].buttons():
        button.font.bold, button.font.italic = True, False
    project.disc.video_format = VideoFormat.HD_720
    project.menus = [scaled_menu(menu, MenuResolution.HD_720) for menu in project.menus]
    options = ChapterMenuOptions(columns=5, rows=2, standalone=True)
    for title in (one, two):
        apply_generation(project, plan_generation(project, title.id, options, measure=wide))
    pages = [page for title in (one, two) for page in pages_of(project, title.id)]
    links = [
        button
        for page in pages
        for button in page.buttons()
        if button.actions[0].kind is ActionKind.JUMP_MENU
    ]
    assert len(links) == 2  # "Suivant" on the first page, "Précédent" on the second
    assert {button.font.size for button in links} == {27}
    assert {button.font.size for page in pages for button in chapter_buttons(page)} == {26}


def test_the_arrows_of_an_update_keep_their_letters() -> None:
    project, title = menus(9, names=("Début",), measure=wide)
    for page in pages_of(project, title.id):  # no "Retour": the arrows take a chapter's look
        page.elements = [
            element
            for element in page.elements
            if not (isinstance(element, Button) and element.actions[0].kind is ActionKind.JUMP_MENU)
        ]
    title.chapters.extend(Chapter(time_ms=200_000 + 10_000 * index) for index in range(3))
    updated(project, title, measure=wide)
    pages = pages_of(project, title.id)
    links = [
        button
        for page in pages
        for button in page.buttons()
        if button.actions[0].kind is ActionKind.JUMP_MENU
    ]
    assert {button.label for button in links} >= {"Précédent", "Suivant"}
    letters = {button.font.size for page in pages for button in chapter_buttons(page)}
    assert max(letters) < 27
    assert {button.font.size for button in links if button.label != "Retour"} == {27}


def test_a_new_button_without_a_picture_keeps_its_letters(bundled_fonts: Path) -> None:
    measure = liberation(bundled_fonts)
    title = film(12, duration_ms=3_600_000)
    project = project_of(title)
    for button in project.menus[0].buttons():
        button.font.bold, button.font.italic = True, False
    project.disc.video_format = VideoFormat.HD_720
    project.menus = [scaled_menu(menu, MenuResolution.HD_720) for menu in project.menus]
    options = ChapterMenuOptions(columns=5, rows=2, thumbnails=True, label_place="right")
    pages_for(project, title, options, measure=measure)
    buttons(project, title)[0].thumbnail_title_id = None  # no picture, as the editor offers
    title.chapters.extend(Chapter(time_ms=200_000 + 10_000 * index) for index in range(3))
    updated(project, title, measure=measure)
    new = [b for b in buttons(project, title) if (b.actions[0].chapter_number or 0) > 12]
    assert [b.font.size for b in new] == [27, 27, 27]


def test_an_update_keeps_a_short_name_typed_beside_a_chapter_of_that_name(
    bundled_fonts: Path,
) -> None:
    measure = liberation(bundled_fonts)
    project, title = menus(names=("Début",), measure=measure)
    buttons(project, title)[0].label = "Début"  # typed: the two read alike by the user's choice
    assert plan_update(project, title.id, measure=measure).is_empty
