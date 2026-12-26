"""Where the picture of a video goes in a button: one geometry, in whole pixels, for both
renderers, the same in the three states.
"""

from __future__ import annotations

import inspect
import itertools
import os
import subprocess
import sys
from pathlib import Path

import pytest

import bdstyler
from bdstyler.core.templates import build_template, templates
from bdstyler.core.thumbnail_area import (
    LINE_HEIGHT,
    MIN_HEIGHT,
    MIN_WIDTH,
    Area,
    ThumbnailLayout,
    fitting_size,
    frame_fits,
    half_up,
    label_font,
    layout_of,
    one_line_label,
    one_line_text,
    thumbnail_layout,
    widest_border,
)
from bdstyler.encoders.ffmpeg import Frame
from bdstyler.models import (
    Button,
    ButtonState,
    ButtonStyle,
    FontStyle,
    Rect,
    ShapeKind,
    StateStyle,
    VideoFormat,
)
from bdstyler.models.shapes import content_box


def style_with(*borders: int) -> ButtonStyle:
    """A look whose three states have these borders (normal, selected, activated)."""
    normal, selected, activated = borders
    return ButtonStyle(
        normal=StateStyle(border_width=normal),
        selected=StateStyle(border_width=selected),
        activated=StateStyle(border_width=activated),
    )


#: The look of a new button: borders of 2, 4 and 4 pixels.
DEFAULT = ButtonStyle()


def drawn_today(
    width: int, height: int, border: int, shape: ShapeKind = ShapeKind.RECTANGLE
) -> tuple[Area, float, float]:
    """What both painters of 2.0 work out for a button with the border of the state that they
    draw, written out here as they write it: the padding, the content inside it (inside the
    content box of another shape than a rectangle), the top 62 % of the content for the sign,
    and the label from 4 pixels under it to the bottom of the content. Returns the sign, the top
    and the bottom of the label.
    """
    padding = max(8.0, border + 4.0)
    inner_left, inner_top, inner_right, inner_bottom = content_box(shape, width, height)
    left, top = inner_left + padding, inner_top + padding / 2
    right, bottom = inner_right - padding, inner_bottom - padding / 2
    sign_bottom = top + (bottom - top) * 0.62
    return Area(left, top, right, sign_bottom), sign_bottom + 4, bottom


class TestTheDefaultLook:
    """620 x 110 with borders of 2, 4 and 4 pixels: the padding is 8 in every state, as it was."""

    layout = thumbnail_layout(620, 110, DEFAULT)

    def test_the_sign_is_the_top_62_percent_of_the_content(self) -> None:
        assert self.layout.sign == (8, 4, 612, 4 + 0.62 * 102)
        assert self.layout.sign.bottom == 67.24000000000001

    def test_the_label_has_what_is_under_the_sign(self) -> None:
        assert self.layout.label_top == self.layout.sign.bottom + 4
        assert self.layout.label == Area(8, self.layout.sign.bottom + 4, 612, 106)

    def test_the_picture_takes_the_sign_area_in_whole_pixels(self) -> None:
        assert self.layout.box == (8, 4, 612, 67)
        assert self.layout.size == (604, 63)

    def test_the_painters_work_out_the_same_numbers_in_every_state(self) -> None:
        for state in ButtonState:
            sign, label_top, bottom = drawn_today(620, 110, DEFAULT.for_state(state).border_width)
            assert self.layout.sign == sign, state
            assert self.layout.label_top == label_top, state
            assert self.layout.label.bottom == bottom, state


def every_look() -> list[tuple[str, str, VideoFormat]]:
    return [
        (template.key, look.key, video_format)
        for template in templates()
        for look in template.variants
        for video_format in (VideoFormat.HD_1080, VideoFormat.HD_720)
    ]


class TestNothingMovesForTheTemplates:
    """The padding that a button takes comes from the widest of its three borders, which is the
    padding of the state it is drawn in as long as that stays within 4 pixels: so the buttons of
    every template, and of the new project, are laid out exactly as they are drawn.
    """

    @pytest.mark.parametrize(("key", "variant", "video_format"), every_look())
    def test_every_button_of_every_look_is_laid_out_as_it_was(
        self, key: str, variant: str, video_format: VideoFormat
    ) -> None:
        project = build_template(key, variant, video_format)
        buttons = [b for menu in project.menus for b in menu.elements if isinstance(b, Button)]
        assert buttons
        for button in buttons:
            width, height = button.rect.width, button.rect.height
            layout = thumbnail_layout(width, height, button.style)
            for state in ButtonState:
                border = button.style.for_state(state).border_width
                sign, label_top, bottom = drawn_today(width, height, border, button.style.shape)
                assert layout.sign == sign, (button.label, state)
                assert layout.label_top == label_top, (button.label, state)
                assert layout.label.bottom == bottom, (button.label, state)

    def test_the_catalog_is_not_empty_and_has_no_border_above_4(self) -> None:
        # what the test above stands on: no template has a border wider than 4 pixels
        widths = {
            button.style.for_state(state).border_width
            for template in templates()
            for look in template.variants
            for menu in template.build(look.key).menus
            for button in menu.elements
            if isinstance(button, Button)
            for state in ButtonState
        }
        assert widths and max(widths) <= 4


class TestTheBorderIsTheWidestOfTheThree:
    def test_a_border_above_4_pixels_moves_everything_in_every_state(self) -> None:
        wide = thumbnail_layout(620, 110, style_with(2, 4, 6))
        assert wide.sign.left == 10 and wide.sign.right == 610 and wide.sign.top == 5
        assert wide.box == (10, 5, 610, half_up(5 + (110 - 5 - 5) * 0.62))
        # 2 pixels narrower on each side than the default look: the documented exception
        default = thumbnail_layout(620, 110, DEFAULT)
        assert default.box is not None and wide.box is not None
        assert wide.box[0] - default.box[0] == 2 and default.box[2] - wide.box[2] == 2

    @pytest.mark.parametrize("borders", list(itertools.permutations((2, 4, 6))))
    def test_which_state_has_the_widest_border_changes_nothing(
        self, borders: tuple[int, ...]
    ) -> None:
        assert thumbnail_layout(620, 110, style_with(*borders)) == thumbnail_layout(
            620, 110, style_with(2, 4, 6)
        )

    @pytest.mark.parametrize(("border", "padding"), [(0, 8), (3, 8), (4, 8), (5, 9), (12, 16)])
    def test_the_padding_is_8_pixels_or_the_border_and_4(self, border: int, padding: int) -> None:
        layout = thumbnail_layout(620, 110, style_with(0, border, 0))
        assert layout.sign.left == padding
        assert layout.sign.right == 620 - padding
        assert layout.sign.top == padding / 2

    def test_a_half_pixel_of_padding_is_rounded_up_in_the_box(self) -> None:
        # a border of 5: padding 9, so the content starts 4.5 pixels down
        layout = thumbnail_layout(620, 110, style_with(5, 5, 5))
        assert layout.sign.top == 4.5 and layout.box is not None
        assert layout.box[1] == 5  # Python's round() would say 4


class TestWidestBorder:
    """The one border that the padding and the outline of the picture both follow."""

    @pytest.mark.parametrize("borders", list(itertools.permutations((2, 4, 6))))
    def test_it_is_the_widest_of_the_three_whichever_state_has_it(
        self, borders: tuple[int, ...]
    ) -> None:
        assert widest_border(style_with(*borders)) == 6

    @pytest.mark.parametrize(
        ("borders", "widest"), [((0, 0, 0), 0), ((3, 3, 3), 3), ((0, 0, 9), 9), ((12, 1, 12), 12)]
    )
    def test_it_is_none_for_no_border_and_the_one_there_is_otherwise(
        self, borders: tuple[int, int, int], widest: int
    ) -> None:
        assert widest_border(style_with(*borders)) == widest

    def test_it_is_4_for_the_look_of_a_new_button(self) -> None:
        assert widest_border(DEFAULT) == 4

    @pytest.mark.parametrize("border", [0, 1, 4, 5, 9, 20])
    def test_the_padding_follows_it(self, border: int) -> None:
        layout = thumbnail_layout(620, 110, style_with(0, border, 1))
        assert layout.sign.left == max(8, widest_border(style_with(0, border, 1)) + 4)


class TestWholePixels:
    def test_a_half_goes_up_as_it_does_for_qt(self) -> None:
        # a button 83 pixels high: its sign ends at 4 + 75 * 0.62 = 50.5
        layout = thumbnail_layout(620, 83, DEFAULT)
        assert layout.sign.bottom == 50.5
        assert layout.box == (8, 4, 612, 51)
        assert round(layout.sign.bottom) == 50  # what round() would have done

    @pytest.mark.parametrize(
        ("value", "expected"),
        [(0.5, 1), (1.5, 2), (2.5, 3), (50.5, 51), (49.999, 50), (50.0, 50), (-0.5, 0), (-1.5, -1)],
    )
    def test_half_up(self, value: float, expected: int) -> None:
        assert half_up(value) == expected

    def test_the_box_is_inside_the_button(self) -> None:
        for width, height in [(360, 90), (200, 200), (150, 40), (620, 110), (1000, 700)]:
            layout = thumbnail_layout(width, height, DEFAULT)
            assert layout.box is not None
            left, top, right, bottom = layout.box
            assert 0 <= left < right <= width and 0 <= top < bottom <= height

    def test_the_layout_is_not_asked_for_a_state(self) -> None:
        # there is one box for the three pictures of a button and for the background
        assert list(inspect.signature(thumbnail_layout).parameters) == ["width", "height", "style"]


class TestTooSmall:
    def test_the_smallest_box_that_is_extracted(self) -> None:
        layout = thumbnail_layout(18, 9, DEFAULT)
        assert layout.box == (8, 4, 10, 5)
        assert layout.size == (MIN_WIDTH, MIN_HEIGHT) == (2, 1)

    @pytest.mark.parametrize(
        ("width", "height"),
        [(17, 9), (18, 8), (20, 4), (1, 90), (360, 1), (0, 0), (16, 200), (360, 8), (-5, -5)],
    )
    def test_anything_smaller_has_no_box_and_keeps_the_play_sign(
        self, width: int, height: int
    ) -> None:
        layout = thumbnail_layout(width, height, DEFAULT)
        assert layout.box is None and layout.size is None

    def test_a_border_that_leaves_no_room_has_no_box(self) -> None:
        assert thumbnail_layout(60, 60, style_with(30, 30, 30)).box is None

    def test_the_areas_of_the_painters_are_still_given(self) -> None:
        # the sign and the label are drawn as they always were even where nothing is extracted
        layout = thumbnail_layout(20, 4, DEFAULT)
        assert layout.sign == Area(8, 4, 12, 4 + (-4) * 0.62)
        assert layout.label_top == layout.sign.bottom + 4


class TestFrameFits:
    layout = thumbnail_layout(620, 110, DEFAULT)  # a box of 604 x 63

    def frame(self, width: int, height: int) -> Frame:
        return Frame(width, height, bytes(width * height * 4))

    def test_the_picture_of_the_size_of_the_box_fits(self) -> None:
        assert frame_fits(self.frame(604, 63), self.layout)

    @pytest.mark.parametrize(
        ("width", "height"), [(603, 63), (605, 63), (604, 62), (604, 64), (63, 604), (1, 1)]
    )
    def test_a_picture_that_is_off_by_one_does_not(self, width: int, height: int) -> None:
        assert not frame_fits(self.frame(width, height), self.layout)

    def test_nothing_fits_a_button_without_a_box(self) -> None:
        none = thumbnail_layout(10, 10, DEFAULT)
        assert none.box is None
        assert not frame_fits(self.frame(2, 1), none)
        assert not frame_fits(self.frame(1, 1), none)


class TestTheTuple:
    def test_it_unpacks_and_is_immutable(self) -> None:
        layout = thumbnail_layout(620, 110, DEFAULT)
        sign, label, box = layout
        assert (sign, label, box) == (layout.sign, layout.label, layout.box)
        assert isinstance(layout, ThumbnailLayout)
        with pytest.raises(AttributeError):
            layout.box = None  # type: ignore[misc]

    def test_an_area_knows_its_size(self) -> None:
        area = Area(8, 4, 612, 67.5)
        assert (area.width, area.height) == (604, 63.5)


def video_button(width: int, height: int, *, size: int = 40, label: str = "Chapitre 1") -> Button:
    """A button that shows a video, with letters of ``size`` pixels (40: those of a new one)."""
    return Button(
        label=label,
        rect=Rect(0, 0, width, height),
        font=FontStyle(family="Georgia", size=size, bold=True, italic=True),
        thumbnail_title_id="film",
    )


class TestFittingSize:
    @pytest.mark.parametrize(
        ("room", "size"),
        [
            (27.2, 22),  # what a new button (90 pixels high) leaves under its picture
            (34.76, 28),  # the buttons of the qualification discs (620 x 110): their 28 pixels
            (48.0, 40),  # exactly one line of 40 pixels
            (47.99, 39),
            (120.0, 100),
            (LINE_HEIGHT, 1),
            (1.0, 1),  # no room: one pixel, the least that a font has
            (0.0, 1),
            (-5.0, 1),  # a button smaller than its padding has an upside-down area
        ],
    )
    def test_the_largest_whole_size_whose_line_fits(self, room: float, size: int) -> None:
        assert fitting_size(room) == size

    @pytest.mark.parametrize("room", [LINE_HEIGHT * n + n / 7 for n in range(1, 160, 3)])
    def test_one_line_of_it_fits_and_one_more_pixel_does_not(self, room: float) -> None:
        size = fitting_size(room)
        assert size * LINE_HEIGHT <= room < (size + 1) * LINE_HEIGHT

    def test_a_line_is_a_little_more_than_the_usual_fonts_have(self) -> None:
        # Arial and Liberation Sans: 1.12 (ascent and descent); DejaVu Sans: 1.16
        assert 1.16 < LINE_HEIGHT <= 1.25


class TestTheLabelFont:
    """The label of a button that shows a video has what is left under the picture. A line of the
    letters of a new button (40 pixels) is higher than the 27 pixels that a button 90 pixels high
    leaves: they are drawn as large as the room takes, by both renderers, which ask this module.
    """

    def test_a_new_button_that_shows_a_video_has_smaller_letters_under_the_picture(self) -> None:
        button = Button(label="Chapitre 1", thumbnail_title_id="film")
        assert (button.rect.width, button.rect.height, button.font.size) == (360, 90, 40)
        layout = layout_of(button)
        assert layout is not None and round(layout.label.height, 1) == 27.2
        assert label_font(button).size == 22

    def test_only_the_size_changes_and_the_font_of_the_button_is_left_alone(self) -> None:
        button = video_button(360, 90)
        drawn = label_font(button)
        assert (drawn.family, drawn.bold, drawn.italic) == ("Georgia", True, True)
        assert drawn.size == 22
        assert button.font == FontStyle(family="Georgia", size=40, bold=True, italic=True)
        assert label_font(button).size == 22  # asking again changes nothing

    def test_a_button_that_shows_no_video_keeps_its_font_whatever_its_size(self) -> None:
        for height in (10, 90, 500):
            button = Button(label="Lire", rect=Rect(0, 0, 360, height))
            assert label_font(button) is button.font

    def test_letters_that_fit_are_not_touched(self) -> None:
        button = video_button(360, 200)
        assert label_font(button) is button.font
        fitting = video_button(360, 90, size=22)
        assert label_font(fitting) is fitting.font

    def test_the_font_does_not_depend_on_the_label(self) -> None:
        labels = ("", "W" * 80, "A\nB")
        assert {label_font(video_button(360, 90, label=label)).size for label in labels} == {22}

    @pytest.mark.parametrize("size", [8, 22, 40, 72, 150])
    def test_the_size_follows_the_height_of_the_button_up_to_that_of_the_font(
        self, size: int
    ) -> None:
        drawn = []
        for height in range(20, 700, 7):
            button = video_button(360, height, size=size)
            layout = layout_of(button)
            assert layout is not None
            shown = label_font(button).size
            drawn.append(shown)
            assert shown == min(size, fitting_size(layout.label.height))
            if shown > 1:  # (one pixel is the least, even where nothing fits)
                assert shown * LINE_HEIGHT <= layout.label.height
        assert drawn == sorted(drawn)  # a higher button never has smaller letters
        assert drawn[0] < size  # the lowest ones have smaller letters than the font
        assert drawn[-1] == size  # and the highest ones have the letters of the font

    @pytest.mark.parametrize("height", [1, 8, 12, 20])
    def test_a_very_low_button_still_has_letters_of_a_pixel_at_least(self, height: int) -> None:
        button = video_button(360, height)
        assert layout_of(button) is not None
        assert label_font(button).size >= 1  # a font of less than one pixel is refused

    def test_the_border_that_narrows_the_room_narrows_the_letters(self) -> None:
        plain = video_button(360, 120)
        thick = video_button(360, 120)
        thick.style = style_with(4, 4, 24)  # the widest border of the three states: 24 pixels
        assert label_font(thick).size < label_font(plain).size
        layout = layout_of(thick)
        assert layout is not None
        assert label_font(thick).size == fitting_size(layout.label.height)

    def test_the_widest_of_the_three_borders_decides_not_the_state_that_has_it(self) -> None:
        sizes = set()
        for borders in itertools.permutations((0, 8, 24)):
            button = video_button(360, 120)
            button.style = style_with(*borders)
            sizes.add(label_font(button).size)
        assert len(sizes) == 1


def test_the_module_needs_no_qt() -> None:
    source = Path(bdstyler.__file__).resolve().parent.parent
    code = (
        "import sys\n"
        "sys.modules['PySide6'] = None\n"  # an import of Qt would fail
        "from bdstyler.core.thumbnail_area import label_font, one_line_label, one_line_text\n"
        "from bdstyler.core.thumbnail_area import thumbnail_layout\n"
        "from bdstyler.models import Button, ButtonStyle\n"
        "print(thumbnail_layout(620, 110, ButtonStyle()).box)\n"
        "video = Button(label='Film 1', thumbnail_title_id='film')\n"
        "print(label_font(video).size, one_line_label(video), one_line_text(video.label))\n"
    )
    done = subprocess.run(
        [sys.executable, "-c", code],
        env={**os.environ, "PYTHONPATH": str(source)},
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    assert done.returncode == 0, done.stderr
    assert done.stdout.split() == ["(8,", "4,", "612,", "67)", "22", "True", "Film", "1"]


def test_a_label_takes_one_line_where_the_room_holds_no_two() -> None:
    assert one_line_label(video_button(360, 90))  # 40 pixels drawn at 22 in 27 pixels
    assert one_line_label(video_button(360, 90, size=22))  # they fit, one line of them only
    assert one_line_label(video_button(360, 150))  # 50 pixels for letters of 40: two half lines
    assert one_line_label(video_button(360, 185))  # 63: two lines would be cut into their letters
    assert not one_line_label(video_button(360, 190))  # 65: two lines, cut at their edges
    assert not one_line_label(video_button(360, 220))  # 77: two lines, whole but for their tails
    assert not one_line_label(video_button(360, 200, size=30))  # two lines of 30 fit in 69
    assert not one_line_label(video_button(360, 208, size=45))  # 72 pixels: 1.6 times, not less
    assert not one_line_label(video_button(360, 400))
    assert not one_line_label(Button(rect=Rect(0, 0, 360, 90)))  # no video


@pytest.mark.parametrize(
    ("label", "text"),
    [
        ("Chapitre 1", "Chapitre 1"),
        ("Les vacances\nà la mer", "Les vacances"),
        ("\n \n\u3000Merci  ", "Merci  "),  # the first line that says something, no space before
        ("a\tb\rc\r\nd", "a b c"),
        ("Va\xadcances\u2029été", "Vacances"),
        (" \n\t", ""),
        ("\ufeff\nBonus", "Bonus"),  # a line that shows nothing is passed over
        ("\u200b \u200e\r\nBonus", "Bonus"),
        ("\u200bAnniversaire de Paul", "Anniversaire de Paul"),
        ("\u200e \ufeffPaul", "Paul"),
    ],
)
def test_the_text_of_a_label_on_one_line(label: str, text: str) -> None:
    assert one_line_text(label) == text
