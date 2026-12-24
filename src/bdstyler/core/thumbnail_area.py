"""The letters of the label of a button that shows a video: as large as the room takes.

A button that shows a video (``Button.thumbnail_title_id``) keeps the top 62 % of its content for
the picture, and its label has what is left, from 4 pixels further down: in a new button, which is
90 pixels high, that is 27 pixels for letters of 40, whose line is 48, so the bottom of the label
was cut. Both renderers draw the label with the font that :func:`label_font` gives: that of the
button or, when one line of it is higher than that room, the largest size whose line fits. A label
that the room holds no two lines of takes one (:func:`one_line_label`). The font of the button is
not changed. No Qt here: the Android application imports this module.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import replace
from typing import Final

from bdstyler.models import Button, ButtonState, FontStyle

__all__ = ["LINE_HEIGHT", "fitting_size", "label_font", "one_line_label", "one_line_text"]

#: How many times its size the line of a font is high: what one line of a label needs. An estimate,
#: a little more than Arial, Georgia and Times New Roman have (1.11 to 1.16), less than Verdana or
#: Segoe UI: nothing here measures a font.
LINE_HEIGHT: Final = 1.2

#: Where a label drawn on one line ends: a line break, or a line or paragraph separator of Unicode.
_BREAKS: Final = re.compile("[\n\u2028\u2029]")
#: How many times the size of its letters the room under a picture has to be for two lines of a
#: label to be drawn: in a lower room they would be cut into their letters, and the label takes
#: one line. A little higher, two lines still lose some of their accents, tails and capitals.
_TWO_LINES: Final = 1.6


def fitting_size(room: float) -> int:
    """The largest size of letters, in pixels, whose line is no higher than ``room``: at least 1."""
    return max(1, int(room / LINE_HEIGHT))


def _label_room(button: Button) -> float:
    """The height that the picture of a button that shows a video leaves to its label, that of
    the state whose border is the widest.
    """
    # The geometry of the renderers: half the padding of the sides above and below, the top 62 %
    # of what is left for the picture, and the label from 4 pixels under it.
    border = max(button.style.for_state(state).border_width for state in ButtonState)
    padding = max(8.0, border + 4.0)
    top, bottom = padding / 2, button.rect.height - padding / 2
    return bottom - (top + (bottom - top) * 0.62 + 4.0)


def label_font(button: Button) -> FontStyle:
    """The font that the label of ``button`` is drawn with, by both renderers, in all its states.

    That of the button, as it is, except under a picture when one line of it is higher than the
    room that the picture leaves: it is then as large as that room takes. The room is that of the
    state whose border is the widest, the smallest of the three, so that the letters do not change
    with the selection. Only the height is looked at for the size: a label that is too wide wraps,
    except where the room is too low for two lines of its letters, where it stops after its first
    line (:func:`one_line_label`).
    """
    if button.thumbnail_title_id is None:
        return button.font
    size = min(button.font.size, fitting_size(_label_room(button)))
    return button.font if size == button.font.size else replace(button.font, size=size)


def one_line_label(button: Button) -> bool:
    """Whether the label of ``button`` is drawn on one line only, the first of its wrapped text
    (:func:`one_line_text`): when it shows a video and the room under its picture is less than
    1.6 times as high as its letters are large, as it always is for the letters that
    :func:`label_font` made smaller. The two lines of a label that wraps would be cut there. Any
    other label wraps as it does in any button.
    """
    if button.thumbnail_title_id is None:
        return False
    return _label_room(button) < _TWO_LINES * label_font(button).size


def one_line_text(label: str) -> str:
    """What a label drawn on one line (:func:`one_line_label`) is made of: the first of its lines
    that shows something (not only spaces and invisible characters, such as the byte order mark),
    from its first character that does (a space or an invisible character before it, such as a
    zero-width space, could take a line of its own when wrapped, and the line drawn would be
    blank), its tabs and carriage returns read as spaces and without its soft hyphens, so that both
    renderers, and Qt when it measures and when it draws, read it alike.
    """
    text = label.replace("\r\n", "\n").replace("\r", " ").replace("\t", " ").replace("\xad", "")
    lines = (line[_first_shown(line) :] for line in _BREAKS.split(text))
    return next((line for line in lines if line), "")


def _first_shown(line: str) -> int:
    """The place of the first character of ``line`` that draws something (not a space, nor an
    invisible format character), the length of the line without one.
    """
    return next(
        (
            place
            for place, character in enumerate(line)
            if not character.isspace() and unicodedata.category(character) != "Cf"
        ),
        len(line),
    )
