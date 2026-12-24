"""The letters of the label of a button that shows a video: as large as the room takes.

A button that shows a video (``Button.thumbnail_title_id``) keeps the top 62 % of its content for
the picture, and its label has what is left, from 4 pixels further down: in a new button, which is
90 pixels high, that is 27 pixels for letters of 40, whose line is 48, so the bottom of the label
was cut. Both renderers draw the label with the font that :func:`label_font` gives: that of the
button or, when one line of it is higher than that room, the largest size whose line fits. A label
drawn smaller takes one line (:func:`one_line_label`). The font of the button is not changed. No Qt
here: the Android application imports this module.
"""

from __future__ import annotations

from dataclasses import replace
from typing import Final

from bdstyler.models import Button, ButtonState, FontStyle

__all__ = ["LINE_HEIGHT", "fitting_size", "label_font", "one_line_label"]

#: How many times its size the line of a font is high: what one line of a label needs. An estimate,
#: a little more than the usual sans-serif fonts have (1.12 to 1.16): nothing here measures a font.
LINE_HEIGHT: Final = 1.2


def fitting_size(room: float) -> int:
    """The largest size of letters, in pixels, whose line is no higher than ``room``: at least 1."""
    return max(1, int(room / LINE_HEIGHT))


def label_font(button: Button) -> FontStyle:
    """The font that the label of ``button`` is drawn with, by both renderers, in all its states.

    That of the button, as it is, except under a picture when one line of it is higher than the
    room that the picture leaves: it is then as large as that room takes. The room is that of the
    state whose border is the widest, the smallest of the three, so that the letters do not change
    with the selection. Only the height is looked at: a label that is too wide wraps, except in
    these smaller letters, where it stops after its first line (:func:`one_line_label`).
    """
    if button.thumbnail_title_id is None:
        return button.font
    # The geometry of the renderers: half the padding of the sides above and below, the top 62 %
    # of what is left for the picture, and the label from 4 pixels under it.
    border = max(button.style.for_state(state).border_width for state in ButtonState)
    padding = max(8.0, border + 4.0)
    top, bottom = padding / 2, button.rect.height - padding / 2
    room = bottom - (top + (bottom - top) * 0.62 + 4.0)
    size = min(button.font.size, fitting_size(room))
    return button.font if size == button.font.size else replace(button.font, size=size)


def one_line_label(button: Button) -> bool:
    """Whether the label of ``button`` is drawn on one line only, the first of its wrapped text:
    when :func:`label_font` makes its letters smaller to fit under the picture. That room then
    holds one line of them, and the two lines of a label that wraps would each show only half of
    their letters. A label drawn with the font of the button wraps as it does in any button.
    """
    return label_font(button).size < button.font.size
