"""Alignment and distribution of menu elements: pure geometry on rectangles.

Aligning moves rectangles, without resizing them, so that one of their edges or their center
matches that of a reference rectangle: the rectangle that encloses the selection, or the menu
itself for a single element. Distributing leaves equal gaps between rectangles along an axis,
the two outermost ones staying in place.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Literal

from ..models.geometry import Rect

AlignMode = Literal["left", "hcenter", "right", "top", "vcenter", "bottom"]
Axis = Literal["horizontal", "vertical"]


def enclosing(rects: Iterable[Rect]) -> Rect:
    """Smallest rectangle that contains all of ``rects`` (at least one)."""
    items = list(rects)
    if not items:
        raise ValueError("enclosing() needs at least one rectangle")
    left = min(rect.x for rect in items)
    top = min(rect.y for rect in items)
    right = max(rect.right for rect in items)
    bottom = max(rect.bottom for rect in items)
    return Rect(left, top, right - left, bottom - top)


def aligned(rects: Mapping[str, Rect], mode: AlignMode, reference: Rect) -> dict[str, Rect]:
    """``rects`` moved so that the edge or center named by ``mode`` matches ``reference``.

    Only one coordinate changes: ``x`` for left / hcenter / right, ``y`` for top / vcenter /
    bottom. A center that falls between two pixels is rounded.
    """
    return {key: _aligned(rect, mode, reference) for key, rect in rects.items()}


def _aligned(rect: Rect, mode: AlignMode, reference: Rect) -> Rect:
    x, y = rect.x, rect.y
    if mode == "left":
        x = reference.x
    elif mode == "right":
        x = reference.right - rect.width
    elif mode == "hcenter":
        x = round(reference.x + (reference.width - rect.width) / 2)
    elif mode == "top":
        y = reference.y
    elif mode == "bottom":
        y = reference.bottom - rect.height
    else:  # vcenter
        y = round(reference.y + (reference.height - rect.height) / 2)
    return Rect(x, y, rect.width, rect.height)


def distributed(rects: Mapping[str, Rect], axis: Axis) -> dict[str, Rect]:
    """``rects`` with equal gaps between them along ``axis``.

    The rectangles are taken in the order of their centers: the first and the last stay in
    place, the others are placed between them, each keeping its size and its other coordinate.
    If they do not fit in that room, the gaps are negative: they overlap evenly. With fewer
    than three rectangles, nothing moves.
    """
    if len(rects) < 3:
        return dict(rects)
    horizontal = axis == "horizontal"

    def start(rect: Rect) -> int:
        return rect.x if horizontal else rect.y

    def length(rect: Rect) -> int:
        return rect.width if horizontal else rect.height

    order = sorted(rects.items(), key=lambda item: start(item[1]) + length(item[1]) / 2)
    first, last = order[0][1], order[-1][1]
    room = start(last) + length(last) - start(first)
    gap = (room - sum(length(rect) for _, rect in order)) / (len(order) - 1)
    result: dict[str, Rect] = {}
    before = 0  # lengths of the rectangles already placed
    for index, (key, rect) in enumerate(order):
        position = round(start(first) + before + index * gap)
        if horizontal:
            result[key] = Rect(position, rect.y, rect.width, rect.height)
        else:
            result[key] = Rect(rect.x, position, rect.width, rect.height)
        before += length(rect)
    return result
