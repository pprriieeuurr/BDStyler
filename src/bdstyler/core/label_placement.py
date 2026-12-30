"""Where the label of a button that shows a video goes (issue #47): under its picture, at its
right or left or above it, on a plate apart from the picture (``Button.label_rect``), or back
inside the button. Pure geometry, and where each run of placements began, for the inspector of
the desktop application and for the Android editor.

The box of a button whose label is apart is its picture, ``Button.rect``; what it covers, picture
and label (``Button.footprint``), is what a placement splits. A label moved far from its picture
is no part of that box: the picture stays, and the label alone is placed against it, or dropped.

A split keeps what the button covers, unless the plate does not fit inside its box: with letters of
40 px, under or above a button lower than about 112 px, or beside one narrower than about 355 px.
The plate then goes outside, and splitting what the button covers by then would not give back its
box. So a :class:`PlacementMemory` keeps, for each state with the label apart that a placement led
to (the button, the size of its picture, the box of its label), the boxes that the placement was
computed from, and the next one is computed from them: placing the label on one side after another,
then inside, gives back the box that the button had before the first of them, moved as far as the
button if it was moved meanwhile. A plate may have pushed the button away from an edge of the menu:
along each axis, the push is taken back only while the button has not moved along it (one brought
back to the same row or column counts as not moved), and else the picture stays where it was put.
Choosing the place that the label has already changes nothing,
nor does choosing the side that the label of those first boxes is at: a button made with its
label apart (a chapter menu, a project opened again) does not have its picture cut again.
Undo and redo bring back states that it knows. A button that a resize, or a move of its label
alone, has left in an unknown state starts from what it covers, as does one of a project saved and
opened again, or a copy of a button.

A state does not say all that led to it: a 400 × 90 px box and a 400 × 154 px one give the same
state, as do a box that a plate pushed back from the edge of the menu and one that needed no push.
The memory keeps the latest boxes that gave a state at each place of its picture, which an undo or
a redo comes back to, and the latest of all for a button moved since. An undo may still get the
other box, or the other place, when two of them gave the state at the same place.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Literal

from ..models.button import Button
from ..models.geometry import Rect, clamped_rect
from .thumbnail_area import plate_height

__all__ = [
    "ADJACENT",
    "GAP",
    "LEAST_PICTURE",
    "PLACEMENTS",
    "Placement",
    "PlacementMemory",
    "placed_label",
]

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
LEAST_PICTURE = 16
#: A state with the label apart: menu, button, size of the picture, box of the label.
_State = tuple[str, str, int, int, Rect | None]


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
    picture, label = _split(button, area, placement)
    covered = picture.united(label)
    inside = covered.clamped_into(bounds)
    shift = (inside.x - covered.x, inside.y - covered.y)
    picture, label = picture.moved(*shift), label.moved(*shift)
    return picture, label.moved(-picture.x, -picture.y)


@dataclass(frozen=True)
class _Start:
    """The boxes that a placement was computed from, as they sat around the picture it gave."""

    at: tuple[int, int]  # the corner of that picture
    back: tuple[int, int]  # from it to the corner of the picture box before
    moved: tuple[int, int]  # the same without the push from an edge, for a button moved since
    size: tuple[int, int]
    label: Rect | None


class PlacementMemory:
    """Where the runs of placements of the labels of one open project began (module docstring)."""

    def __init__(self) -> None:
        # By the state that a placement led to, the boxes that it was computed from: the latest
        # of all, and the latest at each corner that the picture had
        self._latest: dict[_State, _Start] = {}
        self._at: dict[tuple[_State, int, int], _Start] = {}

    def start(self, menu_id: str, button: Button) -> tuple[Rect, Rect | None]:
        """The picture box and the label box that a placement of the label of ``button``, of the
        menu ``menu_id``, is computed from: those from before the placements that led to its
        state, moved with it, or else its own.
        """
        rect = button.rect
        state = (menu_id, button.id, rect.width, rect.height, button.label_rect)
        found = self._at.get((state, rect.x, rect.y)) or self._latest.get(state)
        if found is None:
            return rect, button.label_rect
        dx = found.back[0] if rect.x == found.at[0] else found.moved[0]
        dy = found.back[1] if rect.y == found.at[1] else found.moved[1]
        return clamped_rect(rect.x + dx, rect.y + dy, *found.size), found.label

    def place(
        self, menu_id: str, button: Button, placement: Placement, bounds: Rect
    ) -> tuple[Rect, Rect | None]:
        """:func:`placed_label` computed from the boxes that :meth:`start` gives, which are
        remembered for the state that it leads to. ``button`` is left as it is.
        """
        rect, label = self.start(menu_id, button)
        began = replace(button, rect=rect, label_rect=label)
        if label is not None and _is_at(rect, label, placement):
            return began.kept_inside(rect, bounds), label  # the side it has already
        picture, placed = placed_label(began, placement, bounds)
        if placed is None:
            return picture, placed  # a box with its label inside is its own start
        size = (picture.width, picture.height)
        if (size, placed) == ((button.rect.width, button.rect.height), button.label_rect):
            # Already as asked: no push from an edge is applied again to a button moved since.
            return button.kept_inside(button.rect, bounds), placed
        # The start, from the picture: kept inside the menu, as "inside" would put it (a button
        # typed partly out of it must not come out that way again after a move), and, for a
        # button moved since, from where the picture would be without a push from an edge.
        area = _area(began)
        kept = area.clamped_into(bounds)
        unpushed, _plate = _split(began, area, placement)
        state = (menu_id, button.id, picture.width, picture.height, placed)
        self._latest[state] = self._at[state, picture.x, picture.y] = _Start(
            at=(picture.x, picture.y),
            back=(rect.x + kept.x - area.x - picture.x, rect.y + kept.y - area.y - picture.y),
            moved=(rect.x - unpushed.x, rect.y - unpushed.y),
            size=(rect.width, rect.height),
            label=label,
        )
        return picture, placed


def _is_at(rect: Rect, label: Rect, placement: Placement) -> bool:
    """Whether ``label``, from the corner of the picture box ``rect``, is beside it on the side
    that ``placement`` names: level with it and at most :data:`ADJACENT` away (never "inside").
    """
    if placement == "inside":
        return False
    across = label.x < rect.width and label.right > 0
    level = label.y < rect.height and label.bottom > 0
    facing, gap = {
        "below": (across, label.y - rect.height),
        "above": (across, -label.bottom),
        "right": (level, label.x - rect.width),
        "left": (level, -label.right),
    }[placement]
    return facing and 0 <= gap <= ADJACENT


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


def _split(button: Button, area: Rect, placement: Placement) -> tuple[Rect, Rect]:
    """The picture box and the plate that split ``area``, before being kept inside the menu;
    ``placement`` is not "inside".
    """
    if placement in ("below", "above"):
        return _under_or_over(button, area, placement)
    return _beside(button, area, placement)


def _under_or_over(button: Button, area: Rect, placement: Placement) -> tuple[Rect, Rect]:
    one, two = plate_height(button, 1), plate_height(button, 2)
    split = True
    if two <= 0.4 * area.height:
        plate = two
    else:
        plate = one
        split = one <= 0.5 * area.height
    height = area.height - plate - GAP
    if not split or height < LEAST_PICTURE:
        split, height = False, area.height
    if placement == "below":
        picture = Rect(area.x, area.y, area.width, height)
        return picture, Rect(area.x, picture.bottom + GAP, area.width, plate)
    picture = Rect(area.x, area.bottom - height if split else area.y, area.width, height)
    return picture, Rect(area.x, picture.y - GAP - plate, area.width, plate)


def _beside(button: Button, area: Rect, placement: Placement) -> tuple[Rect, Rect]:
    plate = round(area.width * _SIDE_SHARE)
    width = area.width - plate - GAP
    split = plate >= _LETTERS_HIGH * button.font.size and width >= LEAST_PICTURE
    if not split:
        plate, width = max(plate, _LETTERS_HIGH * button.font.size), area.width
    if placement == "right":
        picture = Rect(area.x, area.y, width, area.height)
        return picture, Rect(picture.right + GAP, area.y, plate, area.height)
    picture = Rect(area.right - width if split else area.x, area.y, width, area.height)
    return picture, Rect(picture.x - GAP - plate, area.y, plate, area.height)
