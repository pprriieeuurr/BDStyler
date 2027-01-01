"""The look of the generated chapter menus: what the pages take from the menu they are styled from,
and that they share no object with it, with each other or with the project (issue 16, since 2.2.0).
"""

from __future__ import annotations

import copy
from pathlib import Path

import pytest

from bdstyler.core.chapter_menus import ChapterMenuOptions, chapter_pages
from bdstyler.core.menu_scaling import scaled_menu
from bdstyler.core.video_format import apply_video_format
from bdstyler.models import (
    Background,
    Button,
    MenuResolution,
    Rect,
    TextElement,
    VideoFormat,
)
from bdstyler.models.base import BLUR_OFFERED, OUTLINE_OFFERED, SHADOW_OFFSET_OFFERED

from .chapter_menus_support import (
    HEADING_COLOR,
    HEADING_FONT,
    LOOK_BACKGROUND,
    LOOK_FONT,
    LOOK_STYLE,
    chapter_buttons,
    film,
    named,
    pages_for,
    project_of,
)


class TestTheLook:
    def test_the_background_is_that_of_the_main_menu(self) -> None:
        title = film(7)
        project = project_of(title)
        for page in chapter_pages(project, title.id):
            assert page.background == Background(color=LOOK_BACKGROUND)

    def test_the_buttons_have_the_style_and_the_font_of_the_first_button_of_the_main_menu(
        self,
    ) -> None:
        title = film(13)
        for page in chapter_pages(project_of(title), title.id):
            for button in page.buttons():
                assert button.style == LOOK_STYLE
                assert (button.font.family, button.font.bold, button.font.italic) == (
                    LOOK_FONT.family,
                    LOOK_FONT.bold,
                    LOOK_FONT.italic,
                )

    def test_the_letters_are_40_pixels_high_or_32_in_low_cells(self) -> None:
        title = film(20)
        project = project_of(title)
        sizes = {
            rows: {b.font.size for b in chapter_buttons(chapter_pages(project, title.id, o)[0])}
            for rows in (1, 2, 3, 4)
            for o in [ChapterMenuOptions(rows=rows)]
        }
        assert sizes == {1: {40}, 2: {40}, 3: {40}, 4: {32}}
        nav = named(chapter_pages(project, title.id, ChapterMenuOptions(rows=4))[0], "Retour")
        assert nav.font.size == 40  # the row of navigation is the same whatever the grid

    def test_the_heading_is_the_name_of_the_title_in_the_font_of_the_biggest_text(self) -> None:
        title = film(7, name="Le Voyage")
        for page in chapter_pages(project_of(title), title.id):
            heading = next(e for e in page.elements if isinstance(e, TextElement))
            assert heading.text == "Le Voyage"
            assert heading.rect == Rect(160, 80, 1600, 130)
            assert (heading.font.family, heading.font.size) == (HEADING_FONT.family, 72)
            assert heading.color == HEADING_COLOR
            assert not heading.locked  # as in the templates: it can be edited like any text

    def test_a_main_menu_without_text_or_button_gives_the_defaults(self) -> None:
        title = film(7)
        project = project_of(title)
        project.menus[0].elements = []
        for page in chapter_pages(project, title.id):
            heading = next(e for e in page.elements if isinstance(e, TextElement))
            assert heading.font.family == Button().font.family
            assert page.buttons()[0].style == Button().style
            assert page.buttons()[0].font.size == 40 and page.buttons()[0].font.bold

    def test_a_main_menu_with_a_button_but_no_text_takes_the_color_of_its_letters(self) -> None:
        title = film(7)
        project = project_of(title)
        project.menus[0].elements = [project.menus[0].buttons()[0]]
        (heading,) = [
            e for e in chapter_pages(project, title.id)[0].elements if isinstance(e, TextElement)
        ]
        assert heading.color == LOOK_STYLE.normal.text_color
        assert heading.font.family == LOOK_FONT.family

    def test_another_menu_can_give_the_look(self) -> None:
        title = film(7)
        project = project_of(title, extra_menus=1)
        other = project.menus[1]
        other.background = Background(color="#ABCDEFFF")
        look = copy.deepcopy(LOOK_STYLE)
        look.corner_radius = 30
        other.elements = [Button(label="x", style=look, rect=Rect(10, 10, 300, 90))]
        pages = chapter_pages(project, title.id, ChapterMenuOptions(style_from=other.id))
        assert pages[0].background.color == "#ABCDEFFF"
        assert pages[0].buttons()[0].style.corner_radius == 30

    def test_a_720_menu_gives_the_same_look_to_a_720_disc(self) -> None:
        title = film(7)
        project = project_of(title)
        apply_video_format(project, VideoFormat.HD_720)
        source = project.menus[0].buttons()[0]
        pages = chapter_pages(project, title.id)
        for button in pages[0].buttons():
            assert button.style == source.style  # not scaled twice

    @pytest.mark.parametrize("video_format", [VideoFormat.HD_1080, VideoFormat.HD_720])
    def test_the_outline_and_the_shadow_of_the_labels_are_taken_too(
        self, video_format: VideoFormat
    ) -> None:
        title = film(7)
        project = project_of(title)
        apply_video_format(project, video_format)
        style = project.menus[0].buttons()[0].style
        style.text_outline_width, style.text_outline_color = 3, "#102030FF"
        style.text_shadow, style.text_shadow_dx, style.text_shadow_blur = True, -5, 7
        for page in chapter_pages(project, title.id):
            for button in page.buttons():
                assert button.style == style

    def test_the_widest_label_effects_of_a_720_menu_are_not_cut(self) -> None:
        # the pages are laid out at 1920 x 1080, where these values are beyond what is offered
        title = film(7)
        project = project_of(title)
        apply_video_format(project, VideoFormat.HD_720)
        style = project.menus[0].buttons()[0].style
        style.text_outline_width, style.text_shadow = OUTLINE_OFFERED, True
        style.text_shadow_dx, style.text_shadow_dy = SHADOW_OFFSET_OFFERED, -SHADOW_OFFSET_OFFERED
        style.text_shadow_blur = BLUR_OFFERED
        for page in chapter_pages(project, title.id):
            for button in page.buttons():
                assert button.style == style

    def test_the_pictures_of_a_picture_button_are_taken_too(self) -> None:
        title = film(7)
        project = project_of(title)
        style = project.menus[0].buttons()[0].style
        style.image_path = Path("fond.png")
        style.selected.image_path = Path("choisi.png")
        for page in chapter_pages(project, title.id):
            for button in page.buttons():
                assert button.style.image_path == Path("fond.png")
                assert button.style.selected.image_path == Path("choisi.png")
                assert button.style.image_fit == style.image_fit


class TestNothingIsSharedWithTheStyleMenu:
    def test_no_object_of_a_page_is_one_of_the_main_menu(self) -> None:
        title = film(13)
        project = project_of(title)
        main = project.menus[0]
        taken = {
            id(part)
            for button in main.buttons()
            for part in (
                button.style,
                button.style.normal,
                button.style.selected,
                button.style.activated,
                button.font,
                button.rect,
            )
        }
        taken |= {id(main.background), id(main.music)}
        taken |= {id(e.font) for e in main.elements if isinstance(e, TextElement)}
        for page in chapter_pages(project, title.id):
            parts = {id(page.background), id(page.music)}
            for element in page.elements:
                parts.add(id(element.font)) if hasattr(element, "font") else None
            for button in page.buttons():
                parts |= {
                    id(button.style),
                    id(button.style.normal),
                    id(button.style.selected),
                    id(button.style.activated),
                    id(button.font),
                }
            assert not parts & taken

    def test_the_pages_do_not_share_their_styles_with_each_other(self) -> None:
        title = film(13)
        pages = chapter_pages(project_of(title), title.id)
        buttons = [button for page in pages for button in page.buttons()]
        assert len({id(b.style) for b in buttons}) == len(buttons)
        assert len({id(b.font) for b in buttons}) == len(buttons)
        assert len({id(b.actions[0]) for b in buttons}) == len(buttons)
        assert len({id(page.background) for page in pages}) == len(pages)

    def test_changing_a_page_leaves_the_main_menu_and_the_other_pages_alone(self) -> None:
        title = film(13)
        project = project_of(title)
        main_before = copy.deepcopy(project.menus[0])
        pages = chapter_pages(project, title.id)
        others_before = copy.deepcopy(pages[1:])
        button = pages[0].buttons()[0]
        button.style.normal.fill = "#FF0000FF"
        button.style.selected.border_width = 9
        button.font.size = 11
        pages[0].background.color = "#00FF00FF"
        assert project.menus[0] == main_before
        assert pages[1:] == others_before

    def test_changing_the_main_menu_afterwards_leaves_the_pages_alone(self) -> None:
        title = film(13)
        project = project_of(title)
        pages = chapter_pages(project, title.id)
        before = copy.deepcopy(pages)
        main = project.menus[0]
        main.buttons()[0].style.normal.fill = "#FF0000FF"
        main.background.color = "#00FF00FF"
        assert pages == before

    def test_the_music_of_the_main_menu_is_never_taken(self) -> None:
        title = film(13)
        project = project_of(title)
        assert project.menus[0].music is not None
        assert all(page.music is None for page in chapter_pages(project, title.id))

    def test_the_ids_are_unique_in_the_whole_project(self) -> None:
        title = film(13)
        project = project_of(title)
        pages_for(project, title)
        ids = [menu.id for menu in project.menus]
        ids += [element.id for menu in project.menus for element in menu.elements]
        assert len(ids) == len(set(ids))

    def test_two_calls_make_the_same_pages_but_for_their_identifiers(self) -> None:
        title = film(13, first_ms=1000, names=["Un", "Deux"])
        project = project_of(title)
        first = chapter_pages(project, title.id)
        second = chapter_pages(project, title.id)
        assert len(first) == len(second) == 3
        assert {page.id for page in first}.isdisjoint(page.id for page in second)
        for one, other in zip(first, second, strict=True):
            assert one.id != other.id
            assert [(b.label, b.rect, b.font, b.style) for b in one.buttons()] == [
                (b.label, b.rect, b.font, b.style) for b in other.buttons()
            ]

    def test_scaling_a_page_keeps_its_mark(self) -> None:
        title = film(13)
        (page, *_) = chapter_pages(project_of(title), title.id)
        low = scaled_menu(page, MenuResolution.HD_720)
        assert low.chapter_pages == page.chapter_pages
        assert low.chapter_pages is not page.chapter_pages
