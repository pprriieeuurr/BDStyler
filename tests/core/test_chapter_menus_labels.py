"""The labels of the generated chapter menus: a name too long for its button is cut, in the size of
the disc's menus, so that it stays on one line in both renderers (issue 16, since 2.2.0).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from bdstyler.core.chapter_menus import (
    ELLIPSIS,
    ChapterMenuOptions,
    chapter_pages,
    elide_label,
    estimated_width,
)
from bdstyler.core.thumbnail_area import label_font
from bdstyler.core.video_format import apply_video_format
from bdstyler.models import (
    MAX_COLUMNS,
    MAX_ROWS,
    Button,
    FontStyle,
    ShapeKind,
    TextElement,
    VideoFormat,
)

from .chapter_menus_support import (
    chapter_buttons,
    film,
    liberation,
    narrow,
    pages_for,
    project_of,
)

LONG = "Une partie très longue du film avec un nom interminable que personne ne lira jamais"
FONT = FontStyle(size=40)


class TestElideLabel:
    def test_a_text_that_fits_is_given_back_as_it_is(self) -> None:
        assert elide_label("ABCDE", FONT, 50, narrow) == "ABCDE"  # 50 px in 50: it fits
        assert elide_label("ABCDE", FONT, 500, narrow) == "ABCDE"
        assert elide_label("", FONT, 0, narrow) == ""

    def test_a_text_that_is_too_long_is_cut_and_ends_with_an_ellipsis(self) -> None:
        assert elide_label("ABCDEFGHIJ", FONT, 55, narrow) == f"ABCD{ELLIPSIS}"  # 5 characters

    def test_it_is_the_longest_text_that_fits(self) -> None:
        for available in range(10, 100):
            cut = elide_label("ABCDEFGHIJ", FONT, available, narrow)
            assert narrow(cut, FONT) <= available
            longer = "ABCDEFGHIJ"[: len(cut)] + ELLIPSIS  # one letter more
            assert narrow(longer, FONT) > available

    def test_what_is_kept_is_the_beginning_of_the_text(self) -> None:
        cut = elide_label(LONG, FONT, 200, narrow)
        assert cut.endswith(ELLIPSIS) and LONG.startswith(cut[:-1])

    def test_a_space_before_the_ellipsis_is_not_kept(self) -> None:
        assert elide_label("ABC DEFGH", FONT, 50, narrow) == f"ABC{ELLIPSIS}"

    def test_when_not_even_one_letter_fits_the_ellipsis_is_what_is_left(self) -> None:
        assert elide_label("ABCDEFGHIJ", FONT, 15, narrow) == ELLIPSIS
        assert elide_label("ABCDEFGHIJ", FONT, 0, narrow) == ELLIPSIS

    def test_the_measure_is_asked_with_the_font_of_the_label(self) -> None:
        seen: list[FontStyle] = []

        def measure(text: str, font: FontStyle) -> float:
            seen.append(font)
            return 10.0 * len(text)

        font = FontStyle(family="Georgia", size=27, italic=True)
        elide_label("ABCDEFGHIJ", font, 55, measure)
        assert seen and all(each is font for each in seen)

    def test_without_a_measure_a_character_is_a_share_of_the_size(self) -> None:
        assert estimated_width("abcd", FontStyle(size=40)) == pytest.approx(0.62 * 40 * 4)
        assert estimated_width("", FontStyle(size=40)) == 0
        assert estimated_width("ab", FontStyle(size=20)) < estimated_width("ab", FontStyle(size=40))


def room_of(button: Button) -> float:
    """What a renderer gives the text of ``button``: the width less the padding of its widest
    border on both sides, the same in the three states.
    """
    style = button.style
    widest = max(state.border_width for state in (style.normal, style.selected, style.activated))
    return button.rect.width - 2 * max(8, widest + 4)


class TestTheLabelsOfAPage:
    def test_a_name_that_fits_is_kept_whole(self) -> None:
        title = film(3, names=["Début", "Le duel", "Fin"])
        (page,) = chapter_pages(project_of(title), title.id, measure=narrow)
        assert [b.label for b in chapter_buttons(page)] == ["Début", "Le duel", "Fin"]

    def test_a_long_name_is_cut_to_the_room_of_the_button(self) -> None:
        """3 x 2 on a disc of 1080: 480 pixels, a border of 5 (so 9 of padding on each side) and a
        margin of 4 leave 458, which is 45 characters of 10 pixels: 44 and the ellipsis.
        """
        title = film(2, names=[LONG, "Court"])
        (page,) = chapter_pages(project_of(title), title.id, measure=narrow)
        first, second = chapter_buttons(page)
        assert first.label == LONG[:44].rstrip() + ELLIPSIS and len(first.label) == 45
        assert second.label == "Court"

    def test_what_is_cut_is_the_label_and_not_the_chapter(self) -> None:
        title = film(2, names=[LONG, "Court"])
        project = project_of(title)
        (page,) = chapter_pages(project, title.id, measure=narrow)
        assert title.chapters[0].name == LONG  # the name stays whole in the chapter
        assert [b.actions[0].chapter_number for b in chapter_buttons(page)] == [1, 2]

    def test_the_start_of_the_title_is_never_cut_by_a_name(self) -> None:
        title = film(3, first_ms=5000, names=[LONG])
        (page,) = chapter_pages(project_of(title), title.id, measure=narrow)
        assert chapter_buttons(page)[0].label == "Depuis le début"

    def test_the_navigation_buttons_have_their_whole_label(self) -> None:
        title = film(13)
        pages = chapter_pages(project_of(title), title.id, measure=narrow)
        assert [b.label for b in pages[1].buttons()[-3:]] == ["Précédent", "Retour", "Suivant"]

    def test_the_heading_is_cut_to_its_rectangle_and_keeps_the_whole_name(self) -> None:
        name = "Un film dont le titre est vraiment beaucoup trop long " * 6
        title = film(3, name=name)
        (page,) = chapter_pages(project_of(title), title.id, measure=narrow)
        heading = next(e for e in page.elements if isinstance(e, TextElement))
        assert heading.name == name.strip()
        assert heading.text.endswith(ELLIPSIS) and name.startswith(heading.text[:-1])
        assert narrow(heading.text, heading.font) <= heading.rect.width - 8
        assert len(heading.text) == 159  # 1600 - 8 pixels, of 10: 158 letters and the ellipsis

    def test_a_short_title_is_the_heading_as_it_is(self) -> None:
        title = film(3, name="Le Voyage")
        (page,) = chapter_pages(project_of(title), title.id, measure=narrow)
        heading = next(e for e in page.elements if isinstance(e, TextElement))
        assert (heading.name, heading.text) == ("Le Voyage", "Le Voyage")

    def test_without_a_measure_the_estimate_is_used_and_keeps_every_label_on_a_line(self) -> None:
        title = film(6, names=[LONG] * 6)
        (page,) = chapter_pages(project_of(title), title.id)
        for button in chapter_buttons(page):
            assert button.label.endswith(ELLIPSIS)
            assert estimated_width(button.label, button.font) <= room_of(button)
        short = film(2)
        (other,) = chapter_pages(project_of(short), short.id)
        assert [b.label for b in chapter_buttons(other)] == ["Chapitre 1", "Chapitre 2"]

    def test_the_measure_is_asked_in_the_size_of_the_disc(self) -> None:
        """The text is measured with the size of the letters it will have, not the one it had
        in the 1080 coordinates where the page is laid out.
        """
        sizes: list[float] = []

        def measure(text: str, font: FontStyle) -> float:
            sizes.append(font.size)
            return 10.0 * len(text)

        title = film(2, names=[LONG, "Court"])
        for video_format, expected in ((VideoFormat.HD_1080, 40), (VideoFormat.HD_720, 27)):
            project = project_of(title)
            apply_video_format(project, video_format)
            sizes.clear()
            chapter_pages(project, title.id, measure=measure)
            assert expected in sizes
            assert not {40, 27} - {expected} & set(sizes)  # nothing at the other disc's size
            # the heading is 72 at 1080 and 48 at 720
            assert ({72} if expected == 40 else {48}) <= set(sizes)

    def test_the_room_follows_the_padding_of_a_thicker_border(self) -> None:
        title = film(2, names=[LONG, "Court"])
        project = project_of(title)
        style = project.menus[0].buttons()[0].style
        style.selected.border_width = 20  # 24 pixels of padding on each side: 432 - 4 = 428
        (page,) = chapter_pages(project, title.id, measure=narrow)
        assert len(chapter_buttons(page)[0].label) == 42

    def test_the_room_of_a_button_under_a_picture_is_the_same(self) -> None:
        title = film(2, names=[LONG, "Court"])
        options = ChapterMenuOptions(thumbnails=True)
        (page,) = chapter_pages(project_of(title), title.id, options, measure=narrow)
        assert len(chapter_buttons(page)[0].label) == 45


NAMES = [
    LONG,
    "W" * 40,  # the widest capitals
    "i" * 80,  # the narrowest letters
    "Chapitre 12",
    "Épilogue : à la découverte d'îles très éloignées",
    "Ça",
    "A B C D E F G H I J K L M N O P Q R S T U V W X Y Z " * 2,
]


class TestWithARealFont:
    """The names are measured with the font file that the renderer without Qt draws with: what is
    kept always fits the room on one line, and is as much of the name as fits.
    """

    @pytest.mark.parametrize("video_format", [VideoFormat.HD_1080, VideoFormat.HD_720])
    @pytest.mark.parametrize(
        ("columns", "rows"), [(3, 2), (1, 1), (2, 4), (5, 4), (4, 3), (MAX_COLUMNS, 1)]
    )
    @pytest.mark.parametrize("thumbnails", [False, True])
    def test_every_label_fits_on_one_line(
        self,
        bundled_fonts: Path,
        video_format: VideoFormat,
        columns: int,
        rows: int,
        thumbnails: bool,
    ) -> None:
        measure = liberation(bundled_fonts)
        title = film(
            columns * rows * 2,
            names=NAMES * ((columns * rows * 2) // len(NAMES) + 1),
            first_ms=1000,
        )
        project = project_of(title)
        apply_video_format(project, video_format)
        options = ChapterMenuOptions(columns=columns, rows=rows, thumbnails=thumbnails)
        for page in chapter_pages(project, title.id, options, measure=measure):
            for button in chapter_buttons(page):
                assert measure(button.label, button.font) <= room_of(button), button.label

    @pytest.mark.parametrize("video_format", [VideoFormat.HD_1080, VideoFormat.HD_720])
    def test_and_a_cut_label_is_the_longest_that_does(
        self, bundled_fonts: Path, video_format: VideoFormat
    ) -> None:
        measure = liberation(bundled_fonts)
        title = film(6, names=NAMES)
        project = project_of(title)
        apply_video_format(project, video_format)
        (page,) = chapter_pages(project, title.id, measure=measure)
        cut = 0
        for button, name in zip(chapter_buttons(page), NAMES, strict=False):
            if button.label == name:
                continue
            cut += 1
            kept = button.label[:-1]  # the letters kept, without the ellipsis
            assert button.label.endswith(ELLIPSIS) and name.startswith(kept)
            end = len(kept) + 1
            while name[:end].rstrip() == kept:  # a space is not a letter more
                end += 1
            more = name[:end].rstrip() + ELLIPSIS
            assert measure(more, button.font) > room_of(button) - 4, button.label
        assert cut >= 3  # the long names, the capitals, the narrow letters

    def test_the_number_of_a_chapter_without_a_name_fits_in_every_grid(
        self, bundled_fonts: Path
    ) -> None:
        measure = liberation(bundled_fonts)
        for video_format in VideoFormat:
            for rows in range(1, MAX_ROWS + 1):
                title = film(40)
                project = project_of(title)
                apply_video_format(project, video_format)
                options = ChapterMenuOptions(columns=MAX_COLUMNS, rows=rows)
                for page in chapter_pages(project, title.id, options, measure=measure):
                    labels = [b.label for b in chapter_buttons(page)]
                    assert not any(label.endswith(ELLIPSIS) for label in labels), labels

    def test_the_heading_fits_its_rectangle(self, bundled_fonts: Path) -> None:
        measure = liberation(bundled_fonts)
        title = film(3, name="WWW " * 40)
        for video_format in VideoFormat:
            project = project_of(title)
            apply_video_format(project, video_format)
            (page,) = chapter_pages(project, title.id, measure=measure)
            heading = next(e for e in page.elements if isinstance(e, TextElement))
            assert heading.text.endswith(ELLIPSIS)
            assert measure(heading.text, heading.font) <= heading.rect.width - 8

    def test_cutting_at_the_size_of_the_disc_matters(self, bundled_fonts: Path) -> None:
        """A name cut in the 1080 coordinates and then taken to 720 can be too wide there: the
        padding of a button is not scaled with it, the letters are not scaled exactly.
        """
        measure = liberation(bundled_fonts)
        title = film(6, names=NAMES)
        project = project_of(title)
        apply_video_format(project, VideoFormat.HD_720)
        pages = pages_for(project, title, measure=measure)
        for page in pages:
            for button in chapter_buttons(page):
                assert button.rect.width == 320 and button.font.size == 27
                assert measure(button.label, button.font) <= room_of(button)


GRIDS = [(3, 2), (1, 1), (2, 4), (5, 4), (4, 3), (MAX_COLUMNS, 1), (2, 2), (3, 3), (1, MAX_ROWS)]


class TestTheLettersUnderAPicture:
    """What the generator gives a button under a picture, and what both renderers draw there.

    The renderers draw a label under a picture in the letters that fit its room (``label_font``).
    The generator chooses its sizes by the same rule, so that at 1080 they are already those
    letters and nothing is reduced; at 720 it chooses at 1080 and the scaling rounds the size and
    the room each by itself, which leaves the size up to two pixels above what the room takes: the
    renderers draw those a little smaller than the font of the button says, never larger.
    """

    @staticmethod
    def pages(video_format: VideoFormat, columns: int, rows: int, thumbnails: bool) -> list[Button]:
        title = film(columns * rows * 2, first_ms=1000)
        project = project_of(title)
        apply_video_format(project, video_format)
        options = ChapterMenuOptions(columns=columns, rows=rows, thumbnails=thumbnails)
        return [
            button
            for page in chapter_pages(project, title.id, options)
            for button in chapter_buttons(page)
        ]

    @pytest.mark.parametrize(("columns", "rows"), GRIDS)
    @pytest.mark.parametrize("thumbnails", [False, True])
    def test_at_1080_nothing_is_reduced(self, columns: int, rows: int, thumbnails: bool) -> None:
        buttons = self.pages(VideoFormat.HD_1080, columns, rows, thumbnails)
        assert buttons
        for button in buttons:
            assert (button.thumbnail_title_id is not None) is thumbnails
            assert label_font(button) is button.font

    @pytest.mark.parametrize(("columns", "rows"), GRIDS)
    def test_at_720_without_a_picture_nothing_is_reduced_either(
        self, columns: int, rows: int
    ) -> None:
        for button in self.pages(VideoFormat.HD_720, columns, rows, False):
            assert label_font(button) is button.font

    @pytest.mark.parametrize(("columns", "rows"), GRIDS)
    def test_at_720_under_a_picture_the_rounding_costs_two_pixels_at_most(
        self, columns: int, rows: int
    ) -> None:
        buttons = self.pages(VideoFormat.HD_720, columns, rows, True)
        assert buttons
        for button in buttons:
            assert 0 <= button.font.size - label_font(button).size <= 2, button.rect

    def test_a_shape_of_the_main_menu_does_not_shrink_the_letters(self) -> None:
        """The pages copy the style of the buttons of the main menu, its shape included: their
        letters are those of a rectangle of their size, as the renderers draw them.
        """
        title = film(12, first_ms=1000)
        options = ChapterMenuOptions(columns=3, rows=2, thumbnails=True)
        rectangles, stars = project_of(title), project_of(title)
        for button in stars.menus[0].buttons():
            button.style.shape = ShapeKind.STAR
        plain, shaped = (
            [
                button
                for page in chapter_pages(project, title.id, options)
                for button in chapter_buttons(page)
            ]
            for project in (rectangles, stars)
        )
        assert shaped and {button.style.shape for button in shaped} == {ShapeKind.STAR}
        assert [button.font.size for button in shaped] == [button.font.size for button in plain]
        assert all(label_font(button) is button.font for button in shaped)

    def test_the_letters_of_a_page_are_the_same_in_every_button_of_its_grid(self) -> None:
        for video_format in VideoFormat:
            for columns, rows in GRIDS:
                sizes = {b.font.size for b in self.pages(video_format, columns, rows, True)}
                assert len(sizes) == 1, (video_format, columns, rows, sizes)
