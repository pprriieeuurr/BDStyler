"""Automatic computation of the directional navigation between buttons.

On a Blu-ray disc, the arrow keys of the remote move the selection to the neighbor declared
in ``neighbor_info`` of the current button. This module proposes default neighbors from the
geometry, as DVDStyler does; the user can then correct them by hand.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import replace

from ..models.action import ActionKind
from ..models.button import Button, Navigation
from ..models.enums import Direction
from ..models.geometry import Rect

#: Weight of the lateral offset relative to the distance in the direction: a well-aligned
#: button is preferred to a slightly closer but offset one.
ACROSS_WEIGHT = 2.0

#: How much two buttons of a grid may differ in width and in height (:func:`_grid_buttons`).
GRID_TOLERANCE = 0.1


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

    In a grid, left and right also go from one row to the next, as text is read: right at the end
    of a row leads to the start of the next one, left at its start to the end of the one above, and
    the last row and the first one lead to each other (:func:`_link_grid`). That is on top of the
    above, and only where it puts no button out of the arrows' reach and makes no few buttons of
    the grid lead round to one another (:func:`_goes_round_a_part`).
    """
    on_rows = _neighbors(buttons, rows=True)
    plain = _neighbors(buttons, rows=False)
    keeps = all(_reached(plain, start) <= _reached(on_rows, start) for start in on_rows)
    found = on_rows if keeps else plain
    linked = {key: replace(navigation) for key, navigation in found.items()}
    grid = _link_grid(linked, buttons)
    # on the disc, an arrow towards a hidden button does nothing
    shown = {button.id for button in buttons if button.visible}
    keeps = not _goes_round_a_part(linked, grid, shown) and all(
        _reached(found, start, shown) <= _reached(linked, start, shown) for start in shown
    )
    return linked if keeps else found


def _link_grid(navigation: dict[str, Navigation], buttons: Sequence[Button]) -> set[str]:
    """In a grid, makes left and right go on from a row to the next one; returns the buttons of
    the grid, none when there is no grid and nothing is changed.

    A grid is two rows or more, one of which at least holds several buttons, of buttons of one
    size (:func:`_grid_buttons`) that do something else than lead to a menu, unless none does.
    The other buttons above and under it are read with it, before its first row and after its
    last one (a "Play all" above the episodes, the buttons of the pages under the chapters). Of
    the rows of links to menus under the grid, the first one holds the buttons of the pages: left
    from the first button of the grid goes to its leftmost, right from the last one to its
    rightmost, so that "Previous" and "Next" are where a reader expects them. With a button beside
    the grid, the grid alone is read. Hidden buttons are left out: an arrow towards one does
    nothing on the disc.

    An arrow is changed only where no button is beside on that side. In a grid filled row after
    row (all its rows as long as the first one, but for a shorter last one), it may lead straight
    above or below: refused, as the way round from a last button under the first, or from "Retour"
    to the chapter right above it, it would keep the neighbor that geometry gave it, and go round
    the same few buttons. In another layout, a list filled column after column say, it never does:
    left and right would not show it.
    """
    shown = {button.id: button for button in buttons if button.visible}
    boxes = {key: navigation_box(button) for key, button in shown.items()}
    links = {
        key
        for key, button in shown.items()
        if button.actions and all(a.kind is ActionKind.JUMP_MENU for a in button.actions)
    }
    others = [button for key, button in shown.items() if key not in links]
    grid = _grid_buttons(others or list(shown.values()))
    rows = _rows({key: boxes[key] for key in grid})
    if len(rows) < 2 or max(len(row) for row in rows) < 2:
        return set()
    top = min(boxes[key].y for key in grid)
    bottom = max(boxes[key].bottom for key in grid)
    around = {key: box for key, box in boxes.items() if key not in grid}
    if any(box.y < bottom and top < box.bottom for box in around.values()):
        around = {}  # something is beside the grid
    above = _rows({key: box for key, box in around.items() if box.center[1] < top})
    below = _rows({key: box for key, box in around.items() if box.center[1] > bottom})
    order = [key for row in (*above, *rows, *below) for key in row]
    width = len(rows[0])
    filled = all(len(row) == width for row in rows[:-1]) and len(rows[-1]) <= width
    for current, following in zip(order, order[1:] + order[:1], strict=True):
        _link(navigation, boxes, current, following, Direction.RIGHT, straight=filled)
        _link(navigation, boxes, following, current, Direction.LEFT, straight=filled)
    pages = next((row for row in below if all(key in links for key in row)), None)
    if pages:
        _link(navigation, boxes, rows[0][0], pages[0], Direction.LEFT, straight=True)
        _link(navigation, boxes, rows[-1][-1], pages[-1], Direction.RIGHT, straight=True)
    return grid


def _goes_round_a_part(
    navigation: Mapping[str, Navigation], grid: set[str], shown: set[str]
) -> bool:
    """Whether left or right, pressed again and again from a button of ``grid``, comes back to
    where it was without having gone through all of them, on the visible buttons ``shown``:
    never with the neighbors of geometry, which only go one way.
    """
    for direction in (Direction.LEFT, Direction.RIGHT):
        for start in grid:
            path = [start]
            while (target := navigation[path[-1]].get(direction)) in shown:
                if target in path:
                    if not grid <= set(path[path.index(target) :]):
                        return True
                    break
                path.append(target)
    return False


def _link(
    navigation: dict[str, Navigation],
    boxes: Mapping[str, Rect],
    source: str,
    target: str,
    direction: Direction,
    *,
    straight: bool = False,
) -> None:
    """Leads the arrow ``direction`` of ``source`` to ``target``, unless a button is beside it on
    that side, or ``target`` is straight above or below it and ``straight`` does not allow that.
    """
    if _has_beside(source, boxes, direction):
        return
    across = abs(boxes[source].center[0] - boxes[target].center[0])
    if not straight and across < min(boxes[source].width, boxes[target].width) / 2:
        return
    navigation[source].set(direction, target)


def _grid_buttons(buttons: Sequence[Button]) -> set[str]:
    """The identifiers of the buttons of the size that most of them have, within
    :data:`GRID_TOLERANCE`; between two sizes as common, of the larger one.
    """

    def alike(first: Button, second: Button) -> bool:
        return all(
            abs(a - b) <= GRID_TOLERANCE * max(a, b)
            for a, b in (
                (first.rect.width, second.rect.width),
                (first.rect.height, second.rect.height),
            )
        )

    if not buttons:
        return set()
    counts = {button.id: sum(alike(button, other) for other in buttons) for button in buttons}
    best = max(buttons, key=lambda b: (counts[b.id], b.rect.width * b.rect.height))
    return {button.id for button in buttons if alike(best, button)}


def _rows(boxes: Mapping[str, Rect]) -> list[list[str]]:
    """The buttons by rows, from top to bottom, each row from left to right: a button joins the row
    when its center is within half the height of the first button of that row.
    """
    rows: list[list[str]] = []
    first: Rect | None = None
    for button_id in sorted(boxes, key=lambda each: boxes[each].center[::-1]):
        box = boxes[button_id]
        if first is not None and box.center[1] - first.center[1] <= first.height / 2:
            rows[-1].append(button_id)
        else:
            rows.append([button_id])
            first = box
    for row in rows:
        row.sort(key=lambda each: boxes[each].center[0])
    return rows


def _has_beside(button_id: str, boxes: Mapping[str, Rect], direction: Direction) -> bool:
    """Whether another button is on that side of this one, left or right, at its height."""
    own = boxes[button_id]
    for other, box in boxes.items():
        along, _ = _decompose(direction, box.center[0] - own.center[0], 0)
        if other != button_id and along > 0 and box.y < own.bottom and own.y < box.bottom:
            return True
    return False


def _reached(
    navigation: dict[str, Navigation], start: str, within: set[str] | None = None
) -> set[str]:
    """The buttons that the arrows lead to from ``start``, itself included, through the buttons
    of ``within`` only when it is given.
    """
    seen, todo = {start}, [start]
    while todo:
        for target in navigation[todo.pop()].targets():
            if target not in seen and (within is None or target in within):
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
