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
    MIN_HEIGHT,
    MIN_WIDTH,
    Area,
    ThumbnailLayout,
    frame_fits,
    half_up,
    thumbnail_layout,
    widest_border,
)
from bdstyler.encoders.ffmpeg import Frame
from bdstyler.models import Button, ButtonState, ButtonStyle, StateStyle, VideoFormat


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


def drawn_today(width: int, height: int, border: int) -> tuple[Area, float, float]:
    """What both painters of 2.0 work out for a button with the border of the state that they
    draw, written out here as they write it: the padding, the content inside it, the top 62 %
    of the content for the sign, and the label from 4 pixels under it to the bottom of the
    content. Returns the sign, the top and the bottom of the label.
    """
    padding = max(8.0, border + 4.0)
    left, top = padding, padding / 2
    right, bottom = width - padding, height - padding / 2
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
    every template, and of the new project, are laid out exactly as they were drawn.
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
                sign, label_top, bottom = drawn_today(
                    width, height, button.style.for_state(state).border_width
                )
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


def test_the_module_needs_no_qt() -> None:
    source = Path(bdstyler.__file__).resolve().parent.parent
    code = (
        "import sys\n"
        "sys.modules['PySide6'] = None\n"  # an import of Qt would fail
        "from bdstyler.core.thumbnail_area import thumbnail_layout\n"
        "from bdstyler.models import ButtonStyle\n"
        "print(thumbnail_layout(620, 110, ButtonStyle()).box)\n"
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
    assert done.stdout.strip() == "(8, 4, 612, 67)"
