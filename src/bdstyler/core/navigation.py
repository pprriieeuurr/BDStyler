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


def auto_navigation(buttons: Sequence[Button]) -> dict[str, Navigation]:
    """Proposed neighbors for each button, indexed by button identifier.

    For each direction, among the buttons located *on that side* (center to center), the one
    that minimizes ``distance + 2 × lateral offset`` is kept. On a tie, the first one in the list
    wins (deterministic result). A direction without a candidate stays empty: the key then does
    not move the selection.
    """
    centers = {button.id: button.rect.center for button in buttons}
    result: dict[str, Navigation] = {}
    for source in buttons:
        navigation = Navigation()
        sx, sy = centers[source.id]
        for direction in Direction:
            best_id: str | None = None
            best_score = math.inf
            for candidate in buttons:
                if candidate.id == source.id:
                    continue
                cx, cy = centers[candidate.id]
                along, across = _decompose(direction, cx - sx, cy - sy)
                if along <= 0:
                    continue
                score = along + ACROSS_WEIGHT * across
                if score < best_score:
                    best_score = score
                    best_id = candidate.id
            navigation.set(direction, best_id)
        result[source.id] = navigation
    return result
