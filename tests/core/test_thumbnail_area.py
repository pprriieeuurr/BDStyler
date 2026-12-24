"""The letters of the label of a button that shows a video: those that fit the room left.

A line of the letters of a new button (40 pixels) is higher than the 27 pixels that a button 90
pixels high leaves under its picture: they are drawn as large as the room takes, by both
renderers, which ask :func:`bdstyler.core.thumbnail_area.label_font`.
"""

from __future__ import annotations

import itertools
import os
import subprocess
import sys
from pathlib import Path

import pytest

import bdstyler
from bdstyler.core.thumbnail_area import (
    LINE_HEIGHT,
    fitting_size,
    label_font,
    one_line_label,
    one_line_text,
)
from bdstyler.models import Button, ButtonState, ButtonStyle, FontStyle, Rect, StateStyle


def style_with(*borders: int) -> ButtonStyle:
    """A style whose three states have these widths of border: normal, selected, activated."""
    normal, selected, activated = borders
    return ButtonStyle(
        normal=StateStyle(border_width=normal),
        selected=StateStyle(border_width=selected),
        activated=StateStyle(border_width=activated),
    )


def video_button(width: int, height: int, *, size: int = 40, label: str = "Chapitre 1") -> Button:
    """A button that shows a video, with letters of ``size`` pixels (40: those of a new one)."""
    return Button(
        label=label,
        rect=Rect(0, 0, width, height),
        font=FontStyle(family="Georgia", size=size, bold=True, italic=True),
        thumbnail_title_id="film",
    )


@pytest.mark.parametrize(
    ("room", "size"),
    [
        (27.2, 22),  # what a new button (90 pixels high) leaves under its picture
        (34.76, 28),
        (48.0, 40),  # exactly one line of 40 pixels
        (47.99, 39),
        (120.0, 100),
        (LINE_HEIGHT, 1),
        (1.0, 1),  # no room: one pixel, the least that a font has
        (0.0, 1),
        (-5.0, 1),  # a button smaller than its padding has an upside-down area
    ],
)
def test_the_largest_whole_size_whose_line_fits(room: float, size: int) -> None:
    assert fitting_size(room) == size


def test_a_line_is_a_little_more_than_the_usual_fonts_have() -> None:
    # Arial and Liberation Sans: 1.12 (ascent and descent); DejaVu Sans: 1.16
    assert 1.16 < LINE_HEIGHT <= 1.25


def test_a_new_button_that_shows_a_video_has_smaller_letters_under_the_picture() -> None:
    button = Button(label="Chapitre 1", thumbnail_title_id="film")
    assert (button.rect.width, button.rect.height, button.font.size) == (360, 90, 40)
    assert label_font(button).size == 22


def test_only_the_size_changes_and_the_font_of_the_button_is_left_alone() -> None:
    button = video_button(360, 90)
    drawn = label_font(button)
    assert (drawn.family, drawn.bold, drawn.italic) == ("Georgia", True, True)
    assert drawn.size == 22
    assert button.font == FontStyle(family="Georgia", size=40, bold=True, italic=True)
    assert label_font(button) == drawn  # asking again changes nothing


def test_a_button_that_shows_no_video_keeps_its_font_whatever_its_size() -> None:
    for height in (10, 90, 500):
        button = Button(label="Lire", rect=Rect(0, 0, 360, height))
        assert label_font(button) is button.font


def test_letters_that_fit_are_not_touched() -> None:
    button = video_button(360, 200)
    assert label_font(button) is button.font
    fitting = video_button(360, 90, size=22)
    assert label_font(fitting) is fitting.font


def test_the_font_does_not_depend_on_the_label() -> None:
    labels = ("", "W" * 80, "A\nB")
    assert {label_font(video_button(360, 90, label=label)).size for label in labels} == {22}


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


@pytest.mark.parametrize("size", [8, 22, 40, 72, 150])
def test_the_size_follows_the_height_of_the_button_up_to_that_of_the_font(size: int) -> None:
    heights = range(20, 700, 7)
    drawn = [label_font(video_button(360, height, size=size)).size for height in heights]
    assert drawn == sorted(drawn)  # a higher button never has smaller letters
    assert drawn[0] < size  # the lowest ones have smaller letters than the font
    assert drawn[-1] == size  # and the highest ones have the letters of the font


@pytest.mark.parametrize("height", [1, 8, 12, 20])
def test_a_very_low_button_still_has_letters_of_a_pixel_at_least(height: int) -> None:
    assert label_font(video_button(360, height)).size >= 1  # less than a pixel is refused


def test_the_widest_of_the_three_borders_decides_for_all_the_states() -> None:
    # A border of 24 pixels, in any of the states: 31 pixels of room, for letters of 25.
    sizes = set()
    for borders in itertools.permutations((0, 8, 24)):
        button = video_button(360, 120)
        button.style = style_with(*borders)
        sizes.add(label_font(button).size)
    assert sizes == {25}
    plain = video_button(360, 120)
    plain.style = style_with(2, 4, 4)  # the borders of a new button: the padding is the same
    assert label_font(plain).size == 32
    assert {plain.style.for_state(state).border_width for state in ButtonState} == {2, 4}


def test_the_module_needs_no_qt() -> None:
    source = Path(bdstyler.__file__).resolve().parent.parent
    code = (
        "import sys\n"
        "sys.modules['PySide6'] = None\n"  # an import of Qt would fail
        "from bdstyler.core.thumbnail_area import label_font, one_line_label, one_line_text\n"
        "from bdstyler.models import Button\n"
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
    assert done.stdout.split() == ["22", "True", "Film", "1"]
