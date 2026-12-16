"""The look of the message that stands in the place of the picture: it must be readable.

The words of each state are in ``test_frame_preview_states.py``; here, only the colour they are
painted in (the disabled text colour of the palette is about 2:1 on white).
"""

from __future__ import annotations

from collections.abc import Callable

import pytest
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication

from bdstyler.gui.design.tokens import contrast
from bdstyler.gui.frame_preview import FramePreview, _message_colour
from bdstyler.models import Title

#: The least contrast (WCAG, AA) that text needs against its background.
READABLE = 4.5
Make = Callable[..., FramePreview]


def palette_of(text: str, base: str) -> QPalette:
    palette = QPalette()
    palette.setColor(QPalette.ColorRole.Text, QColor(text))
    palette.setColor(QPalette.ColorRole.Base, QColor(base))
    return palette


@pytest.mark.parametrize(
    ("text", "base"),
    [
        ("#000000", "#ffffff"),  # the plain palette
        ("#202124", "#ffffff"),  # a light theme
        ("#e8eaed", "#202124"),  # a dark theme
        ("#ffffff", "#000000"),
    ],
)
def test_the_message_colour_is_readable_and_is_not_the_text_colour(text: str, base: str) -> None:
    colour = _message_colour(palette_of(text, base))
    assert contrast(colour.name(), base) >= READABLE
    assert colour != QColor(text)  # a little toned down: it is no part of a picture


def test_the_message_is_not_painted_in_the_disabled_text_colour(qapp: QApplication) -> None:
    """The first look of it: ``Disabled`` text, 1.9:1 on white, in the plain palette."""
    palette = qapp.palette()
    disabled = palette.color(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Text)
    assert (
        contrast(disabled.name(), palette.color(QPalette.ColorRole.Base).name()) < READABLE
    )  # the premise
    assert _message_colour(palette) != disabled


def test_the_message_is_painted_readable_on_the_picture_area(
    make_preview: Make, qapp: QApplication
) -> None:
    preview = make_preview(Title(name="Film"))  # a slot: "this title still waits for its video"
    qapp.processEvents()
    assert preview.message
    area = preview._picture
    image = area.grab().toImage()
    base = area.palette().color(QPalette.ColorRole.Base).name()
    strongest = max(
        contrast(image.pixelColor(x, y).name(), base)
        for y in range(2, image.height() - 2)
        for x in range(2, image.width() - 2)
    )  # the heaviest stroke of a letter, at least
    assert strongest >= READABLE
