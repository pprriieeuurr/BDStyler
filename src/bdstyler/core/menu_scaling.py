"""A menu at another size: its elements, and what they hold, taken from 1920 × 1080 to 1280 × 720
and back.

A disc has one video format and every menu of it has its size (see
:class:`~bdstyler.models.enums.VideoFormat`), so a menu made for the other format is converted
with everything it holds: the rectangles, the size of the letters, the width of the outlines and
of the borders, the radius of the corners, what the effects draw around an element (the outline
of a text, how far a shadow is moved and how much it is blurred) and the guides, all by 2/3 (to
1280 × 720) or by 3/2 (to 1920 × 1080). An angle (the turn of a shape, the way of its gradient)
and the opacity of an image are no lengths: a menu keeps them, and looks the same at either size.
The same arithmetic converts the menus of a project when the disc changes its format, the
templates (written in 1080 coordinates), and one menu on its own.

* A rectangle is scaled by its *edges* (its left and its right edge are rounded, then its width
  is what lies between them): two rectangles that touch still touch, and a rectangle that fills
  the plane still fills it. A rectangle is never empty and, if it was in the plane, it still is
  (the edges of the plane go to the edges of the other plane, and rounding keeps the order). A
  shape turned a quarter turn fills the box by which it is placed, its own box turned: that box
  is scaled so, and the shape takes the own box that it places. The box of a label apart from
  its button's picture (kept relative to the button) is scaled in the menu the same way, then
  taken from the corner of the scaled button: a label flush with it stays flush.
* A length (letters, outline, border, radius, blur) is rounded to the nearest pixel, half up (so
  one that was not zero is at least one pixel), and held in the limits of the model, the outline,
  the offset and the blur of the effects in what the editors offer. The offset of a shadow is a
  length with a way: its size is rounded so and keeps its sign, so that a shadow moved to the
  left is still the mirror of one moved as far to the right.
* There and back again, an edge can move by one pixel (2/3 then 3/2 does not give back 1 exactly):
  the undo of the conversion is the exact way back.

Everything is a list of :class:`MenuChange`, in an order in which no element is ever outside the
plane of the menu at its moment (a menu that grows takes its new size first, one that shrinks
takes it last): ``gui/operations.py`` turns them into undoable commands, the other callers apply
them with :func:`apply_menu_changes`. No Qt here: the Android application imports this module.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass
from fractions import Fraction
from typing import Any, TypeVar

from bdstyler.models import (
    Button,
    ElementBase,
    Guide,
    Menu,
    MenuResolution,
    Rect,
    ShapeElement,
    TextElement,
)
from bdstyler.models.base import (
    BLUR_LIMIT,
    BLUR_OFFERED,
    COORDINATE_LIMIT,
    FONT_SIZE_LIMIT,
    OUTLINE_LIMIT,
    OUTLINE_OFFERED,
    SHADOW_OFFSET_LIMIT,
    SHADOW_OFFSET_OFFERED,
    STROKE_LIMIT,
)
from bdstyler.models.geometry import clamped_rect
from bdstyler.models.shapes import extent, unturned

__all__ = [
    "LENGTHS",
    "MenuChange",
    "apply_menu_changes",
    "ratio",
    "scale_length",
    "scale_rect_by_edges",
    "scaled_lengths",
    "scaled_menu",
    "scaling_changes",
    "with_scaled_lengths",
]


@dataclass(frozen=True, slots=True)
class MenuChange:
    """One field of a menu, or of one of its elements, that takes a new value."""

    #: The element, or ``""`` for the menu itself.
    element_id: str
    #: A dotted path (``"rect"``, ``"font.size"``, ``"style.selected.border_width"``).
    field: str
    value: Any


#: The shadow of a text or of a shape: how far it is moved each way (the largest value either
#: way), and how much it is blurred.
_SHADOW = (
    ("shadow_dx", SHADOW_OFFSET_LIMIT),
    ("shadow_dy", SHADOW_OFFSET_LIMIT),
    ("shadow_blur", BLUR_LIMIT),
)
#: The effects of the label of a button are in its style, under the names of those of a text.
_LABEL = "style.text_"
#: What the editors offer of the lengths of the effects (either way, for an offset): a menu
#: taken to a larger size keeps them within it, or within what they were if they were beyond it
#: (a file written by hand). A menu made at 1280 × 720 with the widest of them is thus taken to
#: 1920 × 1080 with values that the properties show, and that ``core/effects.py`` counts the
#: pixels for; going down, a length only gets smaller.
_OFFERED_OF_A_TEXT = {
    "outline_width": OUTLINE_OFFERED,
    "shadow_dx": SHADOW_OFFSET_OFFERED,
    "shadow_dy": SHADOW_OFFSET_OFFERED,
    "shadow_blur": BLUR_OFFERED,
}
_OFFERED = _OFFERED_OF_A_TEXT | {_LABEL + name: most for name, most in _OFFERED_OF_A_TEXT.items()}

#: The fields that hold a length, by kind of element: the dotted path and the largest value that
#: the model accepts (either way, for the offset of a shadow, which may be negative). The rectangle
#: of an element (``rect``) and the ``guides`` and the ``resolution`` of the menu are scaled apart.
#: A test lists every number of the model and fails when a new one is neither here nor declared
#: not to be a length.
LENGTHS: dict[type[ElementBase], tuple[tuple[str, int], ...]] = {
    TextElement: (("font.size", FONT_SIZE_LIMIT), ("outline_width", OUTLINE_LIMIT), *_SHADOW),
    ShapeElement: (
        ("stroke_width", STROKE_LIMIT),
        ("corner_radius", COORDINATE_LIMIT),
        *_SHADOW,
    ),
    Button: (
        ("font.size", FONT_SIZE_LIMIT),
        ("style.corner_radius", COORDINATE_LIMIT),
        ("style.normal.border_width", STROKE_LIMIT),
        ("style.selected.border_width", STROKE_LIMIT),
        ("style.activated.border_width", STROKE_LIMIT),
        (f"{_LABEL}outline_width", OUTLINE_LIMIT),
        *((_LABEL + name, high) for name, high in _SHADOW),
    ),
}


def ratio(source: MenuResolution, target: MenuResolution) -> Fraction:
    """What a length of a ``source`` menu is multiplied by in a ``target`` menu: 2/3 or 3/2
    (the width and the height of both sizes give the same fraction).
    """
    fraction = Fraction(target.size[0], source.size[0])
    assert fraction == Fraction(target.size[1], source.size[1])  # 16:9 both
    return fraction


def scale_length(value: int, factor: Fraction) -> int:
    """``value`` times ``factor``, rounded to the nearest integer, half up (toward the greater
    one, also below zero).
    """
    return (2 * value * factor.numerator + factor.denominator) // (2 * factor.denominator)


def _scaled_length(value: int, factor: Fraction, high: int) -> int:
    """A width, a size, a radius or the offset of a shadow: zero stays zero, a positive one stays
    positive (with a factor of 2/3 or 3/2 the nearest integer of a whole number of at least 1 is at
    least 1) and none is above ``high``, the largest that the model accepts. A negative one (an
    offset to the left or up) is the positive one of its size, with its sign: the same distance
    the other way, never below ``-high``.
    """
    size = min(scale_length(abs(value), factor), high)
    return size if value >= 0 else -size


def _edges(start: int, length: int, factor: Fraction) -> tuple[int, int]:
    """The position and the length of ``start`` and ``length`` scaled by their edges."""
    low = scale_length(start, factor)
    high = scale_length(start + length, factor)
    low = min(max(low, -COORDINATE_LIMIT), COORDINATE_LIMIT)
    if high <= low:  # never empty
        high = low + 1
    high = min(high, low + COORDINATE_LIMIT)
    return low, high - low


def scale_rect_by_edges(rect: Rect, factor: Fraction) -> Rect:
    """``rect`` scaled by its edges: never empty, and held in the limits of the model."""
    x, width = _edges(rect.x, rect.width, factor)
    y, height = _edges(rect.y, rect.height, factor)
    return Rect(x, y, width, height)


def _read(target: Any, path: str) -> Any:
    for part in path.split("."):
        target = getattr(target, part)
    return target


def _write(target: Any, path: str, value: Any) -> None:
    *parents, last = path.split(".")
    for part in parents:
        target = getattr(target, part)
    setattr(target, last, value)


def _scaled_label(button: Button, label: Rect, rect: Rect, factor: Fraction) -> Rect:
    """The box of the label apart of ``button``, whose box becomes ``rect``: scaled by its edges
    in the menu, then taken from the corner of ``rect`` again, so that a label flush with a side
    of its button stays so, and one inside the menu stays inside it.
    """
    in_menu = clamped_rect(
        button.rect.x + label.x, button.rect.y + label.y, label.width, label.height
    )
    scaled = scale_rect_by_edges(in_menu, factor)
    return clamped_rect(scaled.x - rect.x, scaled.y - rect.y, scaled.width, scaled.height)


def _element_changes(element: Any, factor: Fraction, within_offered: bool) -> list[MenuChange]:
    changes: list[MenuChange] = []
    if isinstance(element, ShapeElement) and element.rotation % 180 == 90:
        # turned a quarter turn, a shape fills the box by which it is placed, not its own: that
        # box is scaled by its edges, as everything the menu shows
        turn = element.rotation
        rect = unturned(scale_rect_by_edges(extent(element.rect, turn), factor), turn)
    else:
        rect = scale_rect_by_edges(element.rect, factor)
    if rect != element.rect:
        changes.append(MenuChange(element.id, "rect", rect))
    if isinstance(element, Button) and element.label_rect is not None:
        label = _scaled_label(element, element.label_rect, rect, factor)
        if label != element.label_rect:
            changes.append(MenuChange(element.id, "label_rect", label))
    for path, value in scaled_lengths(element, factor, within_offered=within_offered).items():
        changes.append(MenuChange(element.id, path, value))
    return changes


def scaled_lengths(
    element: ElementBase, factor: Fraction, *, within_offered: bool = True
) -> dict[str, int]:
    """The lengths of ``element`` (:data:`LENGTHS`) multiplied by ``factor``, those that change:
    dotted path to new value. Each is rounded half up (a length that was not zero keeps at least
    one pixel, with its sign, even by a small factor) and held where the model, or for the effects
    the editors, accept it. Without ``within_offered``, the model alone holds the effects: for a
    copy that is only worked on and then taken back to its size.
    """
    changed: dict[str, int] = {}
    for path, high in LENGTHS.get(type(element), ()):
        old = _read(element, path)
        if within_offered and path in _OFFERED:
            high = min(high, max(_OFFERED[path], abs(old)))
        new = _scaled_length(old, factor, high)
        if old and not new:  # a factor small enough rounds it away
            new = 1 if old > 0 else -1
        if new != old:
            changed[path] = new
    return changed


_Element = TypeVar("_Element", bound=ElementBase)


def with_scaled_lengths(element: _Element, factor: Fraction) -> _Element:
    """A copy of ``element`` whose lengths are multiplied by ``factor``
    (:func:`scaled_lengths`), its boxes as they were.
    """
    scaled = copy.deepcopy(element)
    for path, value in scaled_lengths(element, factor).items():
        _write(scaled, path, value)
    return scaled


def scaling_changes(
    menu: Menu, target: MenuResolution, *, within_offered: bool = True
) -> list[MenuChange]:
    """What taking ``menu`` to the size ``target`` changes: empty if it already has it. Apply
    the changes in this order (:func:`apply_menu_changes`, or one undo command each).
    ``within_offered``: as in :func:`scaled_lengths`.
    """
    if menu.resolution is target:
        return []
    factor = ratio(menu.resolution, target)
    shrinks = target.size[0] < menu.size[0]
    content: list[MenuChange] = []
    for element in menu.elements:
        content.extend(_element_changes(element, factor, within_offered))
    if menu.guides:
        guides = [
            Guide(
                guide.orientation,
                min(max(scale_length(guide.position, factor), -COORDINATE_LIMIT), COORDINATE_LIMIT),
            )
            for guide in menu.guides
        ]
        content.append(MenuChange("", "guides", guides))
    resolution = MenuChange("", "resolution", target)
    # no element is ever outside the plane: out of the way before it shrinks, after it grows
    return [*content, resolution] if shrinks else [resolution, *content]


def apply_menu_changes(menu: Menu, changes: list[MenuChange]) -> None:
    """Makes ``changes`` in ``menu`` itself."""
    for change in changes:
        target: Any = menu
        if change.element_id:
            target = menu.get_element(change.element_id)
            assert target is not None
        _write(target, change.field, copy.deepcopy(change.value))


def scaled_menu(menu: Menu, target: MenuResolution, *, within_offered: bool = True) -> Menu:
    """A copy of ``menu`` taken to the size ``target`` (``menu`` is left as it is); the same
    identifiers, so the navigation and the default button are those of ``menu``.
    ``within_offered``: as in :func:`scaled_lengths`.
    """
    scaled = copy.deepcopy(menu)
    changes = scaling_changes(scaled, target, within_offered=within_offered)
    apply_menu_changes(scaled, changes)
    return scaled
