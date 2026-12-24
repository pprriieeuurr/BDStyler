"""The pictures of the elements of a menu, for the editor of the application: texts, shapes and
buttons drawn as on the disc (:mod:`bdstyler.raster`), each alone on a transparent picture of the
size of its element, and kept while what it shows does not change (its key names all of it). The
editor places them over the background itself, and shows the pictures of the user's files from
the files.
"""

from __future__ import annotations

import hashlib
from collections import OrderedDict
from pathlib import Path
from typing import Any

from bdstyler.core.thumbnail_area import label_font, one_line_label
from bdstyler.models import Button, ButtonState, Menu, MenuElement, ShapeElement, TextElement
from bdstyler.raster import RasterError
from bdstyler.raster.menus import draw_button, draw_element

#: Liberation Sans, the font of the menus drawn on the phone (see :mod:`.rendering`).
FONTS = Path(__file__).parent / "fonts"
#: The pictures kept, in bytes: a full-screen shape takes 8 MB.
BUDGET = 48 * 1024 * 1024


def picture_key(element: MenuElement, state: ButtonState) -> str | None:
    """What names the picture of ``element`` (``state``: that of a button), or ``None`` for an
    element without one (a picture of the user's, shown from its file).
    """
    rect = element.rect
    if isinstance(element, TextElement):
        font = element.font
        shown: tuple[Any, ...] = (
            "text", element.text, font.size, font.bold, font.italic, element.color,
            element.align.value,
        )  # fmt: skip
    elif isinstance(element, ShapeElement):
        shown = (
            "shape", element.shape.value, element.fill, element.stroke_color,
            element.stroke_width, element.corner_radius, element.rotation,
        )  # fmt: skip
    elif isinstance(element, Button):
        style = element.style.for_state(state)
        # The letters as they are drawn: under a picture their size depends on the borders of the
        # three states, not only on this one's, and made smaller they take one line only.
        shown = (
            "button", element.label, label_font(element).size, one_line_label(element),
            element.font.bold, element.font.italic, style.fill, style.border_color,
            style.border_width, style.text_color, element.style.corner_radius,
            element.thumbnail_title_id is not None,
        )  # fmt: skip
    else:
        return None
    text = repr((*shown, rect.width, rect.height))
    return hashlib.sha1(text.encode("utf-8"), usedforsecurity=False).hexdigest()


class Pictures:
    """The pictures drawn lately, by key: the pixels, four bytes each, the colors multiplied by
    the opacity (``Canvas.premultiplied``), as an Android bitmap takes them.
    """

    def __init__(self, budget: int = BUDGET) -> None:
        self._budget = budget
        self._pixels: OrderedDict[str, bytes] = OrderedDict()

    def of_menu(self, menu: Menu, state: ButtonState) -> dict[str, dict[str, Any]]:
        """For each visible element of ``menu`` that has a picture, by identifier: its ``key``,
        ``width`` and ``height``, or the ``error`` that keeps it from being drawn. The buttons are
        drawn in ``state``.
        """
        found: dict[str, dict[str, Any]] = {}
        for element in menu.elements:
            if not element.visible:
                continue
            key = picture_key(element, state)
            if key is None:
                continue
            rect = element.rect
            if key not in self._pixels:
                try:
                    if isinstance(element, Button):
                        canvas = draw_button(element, state, FONTS)
                    else:
                        assert isinstance(element, TextElement | ShapeElement)
                        canvas = draw_element(element, FONTS)
                except (RasterError, OSError) as exc:
                    found[element.id] = {"error": str(exc)}
                    continue
                self._pixels[key] = canvas.premultiplied()
            self._pixels.move_to_end(key)
            found[element.id] = {"key": key, "width": rect.width, "height": rect.height}
        self._trim({picture.get("key") for picture in found.values()})
        return found

    def pixels(self, key: str) -> bytes:
        """The pixels of a picture of the last :meth:`of_menu`; ``KeyError`` if forgotten."""
        return self._pixels[key]

    def _trim(self, wanted: set[Any]) -> None:
        """Forgets the pictures used least recently beyond the budget, but none just asked for."""
        size = sum(len(pixels) for pixels in self._pixels.values())
        for key in list(self._pixels):
            if size <= self._budget:
                break
            if key not in wanted:
                size -= len(self._pixels.pop(key))
