"""The pictures of the elements of a menu, for the editor of the application: texts, shapes and
buttons drawn as on the disc (:mod:`bdstyler.raster`), each alone on a transparent picture, and
kept while what it shows does not change (its key names all of it). A picture is as large as what
its element draws, and no larger: its box and, around it, a shadow or the outline of a text; for
a shape that is turned, the box that it fills as it is turned. It says where its corner is from
the corner of the box by which the editor handles its element. The editor places them over the
background itself, and shows the pictures of the user's files from the files.

A button that shows a picture of its own (:mod:`.button_pictures`) is drawn with it, and its key
names the file as it is: when it was written, its size and how it is fitted. Where the phone cannot
read the picture, the button is drawn as the box without it, as the disc shows a picture that is
not there; the editor never fails for a picture.
"""

from __future__ import annotations

import hashlib
from collections import OrderedDict
from pathlib import Path
from typing import Any, NamedTuple

from bdstyler.core import effects
from bdstyler.core.thumbnail_area import layout_of
from bdstyler.models import (
    Button,
    ButtonState,
    Menu,
    MenuElement,
    ShapeElement,
    ShapeKind,
    TextElement,
)
from bdstyler.raster import RasterError
from bdstyler.raster.canvas import Canvas
from bdstyler.raster.menus import draw_button, draw_element
from bdstyler.tasks import BackendUnavailableError
from bdstyler_android.button_pictures import drawing_name, without_pictures

#: Liberation Sans, the font of the menus drawn on the phone (see :mod:`.rendering`).
FONTS = Path(__file__).parent / "fonts"
#: The pictures kept, in bytes: a full-screen shape takes 8 MB, more with a shadow or turned.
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
            element.align.value, element.outline_color, element.outline_width, *_shadow(element),
        )  # fmt: skip
    elif isinstance(element, ShapeElement):
        shown = (
            "shape", element.shape.value, element.fill, element.stroke_color,
            element.stroke_width, element.corner_radius, element.rotation, element.gradient,
            element.gradient_color, element.gradient_angle, *_shadow(element),
        )  # fmt: skip
    elif isinstance(element, Button):
        style = element.style.for_state(state)
        shown = (
            "button", element.label, element.font.size, element.font.bold, element.font.italic,
            style.fill, style.border_color, style.border_width, style.text_color,
            element.style.corner_radius, element.thumbnail_title_id is not None,
            *_video_room(element), *drawing_name(element, state), *_shape_name(element),
            *_label_apart(element), *_label_effects(element),
        )  # fmt: skip
    else:
        return None
    text = repr((*shown, rect.width, rect.height))
    return hashlib.sha1(text.encode("utf-8"), usedforsecurity=False).hexdigest()


def _video_room(button: Button) -> tuple[Any, ...]:
    """Where the sign and the label of a button that shows a video are, which is part of how it is
    drawn: they start inside the widest of the borders of its *three* states, so the picture of one
    state changes when the border of another does, and its name must change with it. A button that
    shows no video has nothing of it, and keeps the name that it always had.
    """
    layout = layout_of(button)
    return () if layout is None else (layout.sign, layout.label)


def _label_apart(button: Button) -> tuple[Any, ...]:
    """Where the label placed apart from the picture of a button is, relative to its box, which
    is part of how it is drawn; a button whose label is inside its box keeps the name that it
    always had.
    """
    label = button.label_rect
    if button.thumbnail_title_id is None or label is None:
        return ()
    return ("label", label.x, label.y, label.width, label.height)


def _shape_name(button: Button) -> tuple[str, ...]:
    """The shape of a button, which is part of how it is drawn. A rectangle, which every button was,
    adds nothing to the name of the drawing.
    """
    shape = button.style.shape
    return () if shape is ShapeKind.RECTANGLE else (shape.value,)


def _label_effects(button: Button) -> tuple[Any, ...]:
    """The outline and the shadow of the label, which are part of how it is drawn; a button with
    neither keeps the name that it always had.
    """
    look = effects.label_look(button.style)
    return (look,) if look else ()


def _shadow(element: TextElement | ShapeElement) -> tuple[Any, ...]:
    return (
        element.shadow, element.shadow_color, element.shadow_dx, element.shadow_dy,
        element.shadow_blur,
    )  # fmt: skip


class _Picture(NamedTuple):
    """A picture drawn: its pixels, its size, and where its corner is from the corner of the box
    by which the editor places its element (``extent``).
    """

    pixels: bytes
    width: int
    height: int
    left: int
    top: int


def _drawn(element: MenuElement, state: ButtonState) -> _Picture:
    if isinstance(element, Button):
        canvas = _drawn_button(element, state)
    else:
        assert isinstance(element, TextElement | ShapeElement)
        canvas = draw_element(element, FONTS)
    # The picture is placed from the box of its element, which is not the one that the editor
    # handles when a shape is turned a quarter turn.
    rect, extent = element.rect, element.extent
    left, top = canvas.left - (extent.x - rect.x), canvas.top - (extent.y - rect.y)
    return _Picture(canvas.premultiplied(), canvas.width, canvas.height, left, top)


def _drawn_button(button: Button, state: ButtonState) -> Canvas:
    """The button as the disc shows it; without its picture where the phone cannot read it (no
    ffmpeg in the application, a file that it cannot run on, a program that fails).
    """
    try:
        return draw_button(button, state, FONTS)
    except (BackendUnavailableError, RasterError, OSError):
        # A button that shows no picture fails again here, with the same words.
        return draw_button(without_pictures(button), state, FONTS)


class Pictures:
    """The pictures drawn lately, by key: the pixels, four bytes each, the colors multiplied by
    the opacity (``Canvas.premultiplied``), as an Android bitmap takes them.
    """

    def __init__(self, budget: int = BUDGET) -> None:
        self._budget = budget
        self._pictures: OrderedDict[str, _Picture] = OrderedDict()

    def of_menu(
        self,
        menu: Menu,
        state: ButtonState,
        focus: str = "",
        focused: ButtonState = ButtonState.SELECTED,
    ) -> dict[str, dict[str, Any]]:
        """For each visible element of ``menu`` that has a picture, by identifier: its ``key``,
        or the ``error`` that keeps it from being drawn. The buttons are drawn in ``state``, but
        the button ``focus``, the one that has the keys of a simulated player, in ``focused``.

        With the key come the ``width`` and the ``height`` of the picture, and where its corner
        is from the corner of the box of its element in the editor (``left`` and ``top``: 0,
        negative for a picture that goes beyond that box, positive for a shape turned by another
        angle than a quarter turn, which may not reach the corner of its box). ``box_width`` and
        ``box_height`` are the size of that box: resized, it takes a picture of another key, and
        meanwhile the editor stretches of this one only the part that is the box, what it draws
        around the box keeping its size (a picture that does not reach both sides of the box
        keeps its own, about the middle of the box).
        """
        found: dict[str, dict[str, Any]] = {}
        for element in menu.elements:
            if not element.visible:
                continue
            drawn_in = focused if element.id == focus else state
            key = picture_key(element, drawn_in)
            if key is None:
                continue
            if key not in self._pictures:
                try:
                    self._pictures[key] = _drawn(element, drawn_in)
                except (RasterError, OSError) as exc:
                    found[element.id] = {"error": str(exc)}
                    continue
            self._pictures.move_to_end(key)
            picture, box = self._pictures[key], element.extent
            found[element.id] = {
                "key": key,
                "width": picture.width,
                "height": picture.height,
                "left": picture.left,
                "top": picture.top,
                "box_width": box.width,
                "box_height": box.height,
            }
        self._trim({picture.get("key") for picture in found.values()})
        return found

    def pixels(self, key: str) -> bytes:
        """The pixels of a picture of the last :meth:`of_menu`; ``KeyError`` if forgotten."""
        return self._pictures[key].pixels

    def _trim(self, wanted: set[Any]) -> None:
        """Forgets the pictures used least recently beyond the budget, but none just asked for."""
        size = sum(len(picture.pixels) for picture in self._pictures.values())
        for key in list(self._pictures):
            if size <= self._budget:
                break
            if key not in wanted:
                size -= len(self._pictures.pop(key).pixels)
