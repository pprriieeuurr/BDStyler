"""The outline and the shadow of the label of a button (schema 16), drawn by Qt and without it:
both draw them at the same place, in the picture of the button only, under letters that do not
move; a button without them is drawn as one that never had them.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QImage, QPainter

from bdstyler.gui.painting import paint_button
from bdstyler.gui.qt_utils import RASTER_FORMAT
from bdstyler.models import (
    Button,
    ButtonState,
    ButtonStyle,
    FontStyle,
    Rect,
    StateStyle,
)

from .test_label_apart import our_picture, qt_picture
from .test_menus import box, difference

CORE_TEXT = pytest.mark.skipif(
    sys.platform == "darwin",
    reason="Qt lays text out through Core Text on macOS: other line heights than on Windows "
    "and Linux, which the phone follows",
)
#: Each effect in colors that nothing else of the buttons has, sharp where its place is measured.
EFFECTS = {
    "outline": {"text_outline_width": 4, "text_outline_color": "#FF0000"},
    "sharp shadow": {
        "text_shadow": True,
        "text_shadow_color": "#FF00FF",
        "text_shadow_dx": 9,
        "text_shadow_dy": 7,
        "text_shadow_blur": 0,
    },
    "outline over a soft shadow": {
        "text_outline_width": 2,
        "text_outline_color": "#FF0000",
        "text_shadow": True,
        "text_shadow_blur": 6,
    },
}
#: One line, two lines, a label cut because it does not fit, and one placed under a video.
LABELS = {
    "one line": ("Lire le film", False),
    "two lines": ("Souvenirs de vacances en Bretagne", False),
    "cut": ("Anticonstitutionnellement\nsur\ntrois lignes", False),
    "under a video": ("Bonus", True),
}
#: The letters of each state in their own opaque color, on a dark fill.
FILL = "#203040FF"
TEXT = {
    ButtonState.NORMAL: "#FFFFFFFF",
    ButtonState.SELECTED: "#00FF00FF",
    ButtonState.ACTIVATED: "#00FFFFFF",
}


def styled(**effects: object) -> ButtonStyle:
    looks = {
        state.value: StateStyle(fill=FILL, border_color=FILL, border_width=0, text_color=color)
        for state, color in TEXT.items()
    }
    return ButtonStyle(corner_radius=0, **looks, **effects)


def labelled(name: str, **effects: object) -> Button:
    label, below = LABELS[name]
    font = FontStyle(family="Liberation Sans", size=48, bold=True)
    button = Button(label=label, rect=Rect(200, 200, 420, 130), font=font, style=styled(**effects))
    if below:
        button.rect, button.label_rect = Rect(200, 200, 320, 180), Rect(0, 188, 320, 80)
        button.thumbnail_title_id = "film"
    return button


@CORE_TEXT
@pytest.mark.parametrize("label", LABELS)
@pytest.mark.parametrize("effect", EFFECTS)
def test_both_draw_the_effects_at_the_same_place(fonts: Path, effect: str, label: str) -> None:
    button = labelled(label, **EFFECTS[effect])
    for state in ButtonState:
        pair = (qt_picture(button, state), our_picture(button, state, fonts))
        assert difference(pair, 24) < 0.02, state  # the smooth edges
        assert difference(pair, 160) == 0, state
        qt, our = pair
        for setting in ("text_outline_color", "text_shadow_color"):
            color = str(EFFECTS[effect].get(setting, ""))
            if color:
                assert box(our, color) == pytest.approx(box(qt, color), abs=2), color


@pytest.mark.parametrize("renderer", ["qt", "ours"])
@pytest.mark.parametrize("label", LABELS)
def test_the_letters_stay_where_they_are(fonts: Path, renderer: str, label: str) -> None:
    """Neither their size nor their lines change, and the effects are under them."""
    plain, lit = labelled(label), labelled(label, **EFFECTS["sharp shadow"])
    lit.style.text_outline_width = 3
    for state in ButtonState:
        if renderer == "qt":
            before, after = qt_picture(plain, state), qt_picture(lit, state)
        else:
            before, after = our_picture(plain, state, fonts), our_picture(lit, state, fonts)
        letters = box(before, TEXT[state])
        assert box(after, TEXT[state]) == letters, state
        assert before != after, state


@pytest.mark.parametrize("renderer", ["qt", "ours"])
@pytest.mark.parametrize("label", LABELS)
def test_settings_that_are_off_change_no_pixel(fonts: Path, renderer: str, label: str) -> None:
    plain = labelled(label)
    off = labelled(
        label,
        text_outline_color="#FF0000",
        text_shadow_color="#FF00FF",
        text_shadow_dx=40,
        text_shadow_dy=-40,
        text_shadow_blur=0,
    )
    for state in ButtonState:
        if renderer == "qt":
            assert qt_picture(plain, state) == qt_picture(off, state), state
        else:
            ours = our_picture(plain, state, fonts)
            assert ours == our_picture(off, state, fonts), state


@pytest.mark.parametrize("label", ["one line", "under a video"])
def test_the_editor_draws_no_effect_beyond_the_button(fonts: Path, label: str) -> None:
    """The picture of a button on the disc is its footprint: the editor shows no more of it."""
    far = {"text_shadow_dx": 300, "text_shadow_dy": 120, "text_shadow_blur": 0}
    button = labelled(label, text_shadow=True, text_shadow_color="#FF00FF", **far)
    whole = button.footprint()
    room = 400
    image = QImage(whole.width + 2 * room, whole.height + 2 * room, RASTER_FORMAT)
    image.fill(Qt.GlobalColor.black)
    painter = QPainter(image)
    try:
        painter.translate(room + button.rect.x - whole.x, room + button.rect.y - whole.y)
        paint_button(painter, button, ButtonState.NORMAL)
    finally:
        painter.end()
    outside = image.copy()
    eraser = QPainter(outside)
    eraser.fillRect(room, room, whole.width, whole.height, QColor(Qt.GlobalColor.black))
    eraser.end()
    black = QImage(outside.size(), outside.format())
    black.fill(Qt.GlobalColor.black)
    assert outside == black  # nothing of the shadow, which falls far from the letters


def test_the_shadow_of_a_label_is_cut_by_the_button(fonts: Path) -> None:
    """A shadow that falls partly out of the button shows its part inside, in both."""
    button = labelled("one line", text_shadow=True, text_shadow_color="#FF00FF")
    button.style.text_shadow_dx, button.style.text_shadow_blur = 200, 0
    for image in (
        qt_picture(button, ButtonState.NORMAL),
        our_picture(button, ButtonState.NORMAL, fonts),
    ):
        _left, _top, right, _bottom = box(image, "#FF00FF")
        assert right > image.width() - 20  # up to the side of the button
