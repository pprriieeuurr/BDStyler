"""Where the label of a button that shows a video goes (issue #47): under its picture, at its
right or left or above it, on a plate apart from the picture (``Button.label_rect``), or back
inside the button. Pure geometry, for the inspector of the desktop application and for the
Android editor.

The box of a button whose label is apart is its picture, ``Button.rect``; what it covers, picture
and label (``Button.footprint``), is what a placement splits, so that placing the label and
putting it back keep the button where it was. A label moved far from its picture is no part of
that box: the picture stays, and the label alone is placed against it, or dropped.
"""

from __future__ import annotations

from typing import Literal

from ..models.button import Button
from ..models.geometry import Rect
from .thumbnail_area import plate_height

__all__ = ["ADJACENT", "GAP", "PLACEMENTS", "Placement", "placed_label"]

Placement = Literal["below", "right", "left", "above", "inside"]
#: The four places apart from the picture, then back inside the button.
PLACEMENTS: tuple[Placement, ...] = ("below", "right", "left", "above", "inside")

#: Between the picture and the plate, in pixels of the menu.
GAP = 8
#: A label at most this far from its picture is part of the box of its button.
ADJACENT = 24
#: A plate beside the picture takes this share of the width, and is at least this many times as
#: wide as its letters are high (it then goes beyond the box of the button).
_SIDE_SHARE = 0.45
_LETTERS_HIGH = 4
#: A picture that a placement would leave lower or narrower than this keeps its box.
_LEAST_PICTURE = 16


def placed_label(button: Button, placement: Placement, bounds: Rect) -> tuple[Rect, Rect | None]:
    """The picture box of ``button``, which shows a video, and the box of its label from the
    corner of that picture (``None``: inside it), with the label placed as ``placement`` says,
    kept inside ``bounds``, its menu, as far as their sizes allow.

    Under or above the picture, the plate holds two lines of the label if they take 40 % of the
    height at most, one if it takes half at most, and else one line outside the box, which the
    picture keeps. Beside it, the plate takes 45 % of the width, or goes outside the box if that
    is narrower than four times the height of its letters.
    """
    area = _area(button)
    if placement == "inside":
        return area.clamped_into(bounds), None
    if placement in ("below", "above"):
        picture, label = _under_or_over(button, area, placement)
    else:
        picture, label = _beside(button, area, placement)
    covered = picture.united(label)
    inside = covered.clamped_into(bounds)
    shift = (inside.x - covered.x, inside.y - covered.y)
    picture, label = picture.moved(*shift), label.moved(*shift)
    return picture, label.moved(-picture.x, -picture.y)


def _area(button: Button) -> Rect:
    """The box that a placement splits: what the button covers, unless its label is far from its
    picture, whose box it then splits.
    """
    label = button.active_label()
    if label is None:
        return button.rect
    picture = button.rect
    apart = max(
        0,
        label.x - picture.right,
        picture.x - label.right,
        label.y - picture.bottom,
        picture.y - label.bottom,
    )
    return button.footprint() if apart <= ADJACENT else picture


def _under_or_over(button: Button, area: Rect, placement: Placement) -> tuple[Rect, Rect]:
    one, two = plate_height(button, 1), plate_height(button, 2)
    split = True
    if two <= 0.4 * area.height:
        plate = two
    else:
        plate = one
        split = one <= 0.5 * area.height
    height = area.height - plate - GAP
    if not split or height < _LEAST_PICTURE:
        split, height = False, area.height
    if placement == "below":
        picture = Rect(area.x, area.y, area.width, height)
        return picture, Rect(area.x, picture.bottom + GAP, area.width, plate)
    picture = Rect(area.x, area.bottom - height if split else area.y, area.width, height)
    return picture, Rect(area.x, picture.y - GAP - plate, area.width, plate)


def _beside(button: Button, area: Rect, placement: Placement) -> tuple[Rect, Rect]:
    plate = round(area.width * _SIDE_SHARE)
    width = area.width - plate - GAP
    split = plate >= _LETTERS_HIGH * button.font.size and width >= _LEAST_PICTURE
    if not split:
        plate, width = max(plate, _LETTERS_HIGH * button.font.size), area.width
    if placement == "right":
        picture = Rect(area.x, area.y, width, area.height)
        return picture, Rect(picture.right + GAP, area.y, plate, area.height)
    picture = Rect(area.right - width if split else area.x, area.y, width, area.height)
    return picture, Rect(picture.x - GAP - plate, area.y, plate, area.height)
