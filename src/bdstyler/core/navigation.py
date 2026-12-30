"""Automatic computation of the directional navigation between buttons.

On a Blu-ray disc, the arrow keys of the remote move the selection to the neighbor declared
in ``neighbor_info`` of the current button. This module proposes default neighbors from the
geometry, as DVDStyler does; the user can then correct them by hand.
"""

from __future__ import annotations

import math
from collections.abc import Sequence

from ..models.button import Button, Navigation
from ..models.enums import Direction
from ..models.geometry import Rect

#: Weight of the lateral offset relative to the distance in the direction: a well-aligned
#: button is preferred to a slightly closer but offset one.
ACROSS_WEIGHT = 2.0


def _decompose(direction: Direction, dx: float, dy: float) -> tuple[float, float]:
    """Returns (distance along the direction, lateral offset) for the vector (dx, dy)."""
    if direction is Direction.RIGHT:
        return dx, abs(dy)
    if direction is Direction.LEFT:
        return -dx, abs(dy)
    if direction is Direction.DOWN:
        return dy, abs(dx)
    return -dy, abs(dx)  # UP


def name_is_near(picture: Rect, label: Rect) -> bool:
    """Whether a name apart from ``picture`` still counts as part of its button for the arrows: at
    most as far from it, sideways and up or down, as the picture is wide and high. A name dragged
    farther, across the menu, is left aside.
    """
    across = max(label.x - picture.right, picture.x - label.right)
    down = max(label.y - picture.bottom, picture.y - label.bottom)
    return across <= picture.width and down <= picture.height


def navigation_box(button: Button) -> Rect:
    """What the arrows go from and to: the whole of the button, or its picture alone when the name
    apart from it is not :func:`name_is_near`.
    """
    label = button.active_label()
    if label is None or name_is_near(button.rect, label):
        return button.footprint()
    return button.rect


def auto_navigation(buttons: Sequence[Button]) -> dict[str, Navigation]:
    """Proposed neighbors for each button, indexed by button identifier.

    For each direction, among the buttons located *on that side* (center to center), the one
    that minimizes ``distance + 2 × lateral offset`` is kept. On a tie, the first one in the list
    wins (deterministic result). A direction without a candidate stays empty: the key then does
    not move the selection.

    Left and right stay on the row: a button whose center is within half the height of this one
    wins over any other, however near. Geometry alone went from "Previous" up to a chapter button,
    or from a chapter button down to "Back", while a button was beside it. In a menu where the rows
    would put out of the arrows' reach a button that geometry alone reaches (one between two rows,
    say), geometry alone is kept for the whole menu.
    """
    on_rows = _neighbors(buttons, rows=True)
    plain = _neighbors(buttons, rows=False)
    keeps = all(_reached(plain, start) <= _reached(on_rows, start) for start in on_rows)
    return on_rows if keeps else plain


def _reached(navigation: dict[str, Navigation], start: str) -> set[str]:
    """The buttons that the arrows lead to from ``start``, itself included."""
    seen, todo = {start}, [start]
    while todo:
        for target in navigation[todo.pop()].targets():
            if target not in seen:
                seen.add(target)
                todo.append(target)
    return seen


def _neighbors(buttons: Sequence[Button], *, rows: bool) -> dict[str, Navigation]:
    """For each button, the nearest one that way; with ``rows``, left and right take one of the
    row first.
    """
    # the name apart counts: with it beside the picture, the box of the picture alone put the
    # button off the row of the others
    boxes = {button.id: navigation_box(button) for button in buttons}
    centers = {button_id: box.center for button_id, box in boxes.items()}
    result: dict[str, Navigation] = {}
    for source in buttons:
        navigation = Navigation()
        sx, sy = centers[source.id]
        for direction in Direction:
            sideways = rows and direction in (Direction.LEFT, Direction.RIGHT)
            best_id: str | None = None
            best_score = (True, math.inf)  # (off the row, weighted distance)
            for candidate in buttons:
                if candidate.id == source.id:
                    continue
                cx, cy = centers[candidate.id]
                along, across = _decompose(direction, cx - sx, cy - sy)
                if along <= 0:
                    continue
                off_row = not sideways or across > boxes[source.id].height / 2
                score = (off_row, along + ACROSS_WEIGHT * across)
                if score < best_score:
                    best_score = score
                    best_id = candidate.id
            navigation.set(direction, best_id)
        result[source.id] = navigation
    return result
