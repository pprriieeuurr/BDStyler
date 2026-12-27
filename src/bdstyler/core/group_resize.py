"""Several elements of a menu resized and moved as one block (issue #48).

The handles around a selection and the fields of the inspector scale it about a point that stays
where it is, the *anchor*, by one factor along each axis, then move it. Everything that a member
covers is scaled about that point, so that the block keeps its layout: its box, the box that a
shape turned a quarter turn fills (the factor of one axis is then that of the other side of the
shape), and the label of a video button apart from its picture, which is scaled in the menu and
kept relative to its button again. A shape turned by another angle would be sheared by two
factors: with one among the members, both axes take the same factor. Every edge is rounded half
up, so that boxes that touch still touch.

Everything is worked out from the members as they were when the resize started, never from the
step before: a hundred steps of an arrow drift by nothing.

The members are the selected elements that are not locked, and the hidden members of the groups
that move whole with them (:func:`~bdstyler.core.groups.followers`); a locked element is left
out, and does not change. The factors are held within what these rules allow: no side longer than
:data:`LEAST_SIDE` pixels is made shorter than that, and a member that is in the frame of the menu
stays in it.
"""

from __future__ import annotations

import copy
import math
from collections.abc import Collection, Sequence
from dataclasses import dataclass, replace
from fractions import Fraction
from functools import reduce
from operator import attrgetter
from typing import Any

from bdstyler.models import Button, MenuElement, Rect, ShapeElement
from bdstyler.models.base import COORDINATE_LIMIT
from bdstyler.models.geometry import clamped_rect

from .groups import followers
from .menu_scaling import LENGTHS, with_scaled_lengths

#: A side longer than this, in pixels of the menu, is not made shorter than it; a shorter one
#: does not hold the factor back.
LEAST_SIDE = 16

#: A point of the menu that a resize leaves where it is (a corner, or the middle of a side, of the
#: box of the block).
Anchor = tuple[Fraction, Fraction]
#: An edge of a box along one axis, and how low and how high it may go (``None``: as far as it
#: likes), which it does as it starts.
_Limit = tuple[int, int | None, int | None]


@dataclass(slots=True)
class ResizeOptions:
    """What a resize of several elements does besides their boxes: the editor keeps it, the
    inspector changes it, the handles read it.
    """

    #: A corner handle, and the fields of the width and the height, keep the proportions.
    keep_proportions: bool = True
    #: The letters, borders, rounded corners, outlines and shadows are resized too.
    texts: bool = False


@dataclass(frozen=True, slots=True)
class Scaling:
    """A resize of a block: a factor along each axis about the anchor, then a move."""

    sx: Fraction = Fraction(1)
    sy: Fraction = Fraction(1)
    dx: int = 0
    dy: int = 0


def imposes_proportions(elements: Sequence[MenuElement], element_ids: Collection[str]) -> bool:
    """Whether a resize of the elements of ``element_ids`` gives both axes one factor: a shape
    turned by another angle than a quarter turn is among its members.
    """
    return any(_leaning(member) for member in _members(elements, element_ids)[1])


def selection_box(elements: Sequence[MenuElement], element_ids: Collection[str]) -> Rect | None:
    """The box of the elements of ``element_ids`` that are not locked, that of all they cover
    (``ElementBase.footprint``: a turned shape's box, a label apart from its picture); ``None``
    if there is none.
    """
    wanted = set(element_ids)
    covered = [e.footprint() for e in elements if e.id in wanted and not e.locked]
    return reduce(Rect.united, covered) if covered else None


class GroupResize:
    """The resize of the elements ``element_ids`` among ``elements``, those of a menu whose frame
    is ``bounds``. They are kept as they are now, and every step is worked out from them.
    """

    def __init__(
        self, elements: Sequence[MenuElement], element_ids: Collection[str], bounds: Rect
    ) -> None:
        movable, members = _members(elements, element_ids)
        self._movable = frozenset(movable)
        self._members = tuple(copy.deepcopy(member) for member in members)
        self._bounds = bounds
        box = selection_box(self._members, self._movable)
        if box is None:
            raise ValueError("a resize needs an element that is not locked")
        #: The box of the elements that the user picked, as they were at the start.
        self.box: Rect = box
        #: A shape turned by another angle than a quarter turn imposes one factor on both axes.
        self.uniform = any(_leaning(member) for member in self._members)
        self._limits_x: list[_Limit] = []
        self._limits_y: list[_Limit] = []
        self._least_x = Fraction(1, box.width)  # a factor is positive: the block is never empty
        self._least_y = Fraction(1, box.height)
        for member in self._members:
            self._limit(member)
        # boxes that line up share their edges: each limit is looked at once, at every step
        self._limits_x = list(dict.fromkeys(self._limits_x))
        self._limits_y = list(dict.fromkeys(self._limits_y))

    @property
    def member_ids(self) -> frozenset[str]:
        """The elements that the resize changes: those picked that are not locked, and the hidden
        ones that follow them.
        """
        return frozenset(member.id for member in self._members)

    # -- the limits -------------------------------------------------------
    def _limit(self, member: MenuElement) -> None:
        """Takes in what ``member`` allows: the least factors of its sides, and how far its edges
        may go.
        """
        shown = _shown_boxes(member)
        for box in shown:
            if box.width > LEAST_SIDE:
                self._least_x = max(self._least_x, Fraction(LEAST_SIDE, box.width))
            if box.height > LEAST_SIDE:
                self._least_y = max(self._least_y, Fraction(LEAST_SIDE, box.height))
        frame = self._bounds
        footprint = member.footprint()
        if frame.contains(footprint):  # in the frame: it stays wholly in it
            for box in shown:
                self._limits_x += [(box.x, frame.x, None), (box.right, None, frame.right)]
                self._limits_y += [(box.y, frame.y, None), (box.bottom, None, frame.bottom)]
        elif member.in_frame(member.rect, frame) and frame.intersects(footprint):
            # a shape that goes beyond the frame keeps a pixel in it
            self._limits_x += [
                (footprint.right, frame.x + 1, None),
                (footprint.x, None, frame.right - 1),
            ]
            self._limits_y += [
                (footprint.bottom, frame.y + 1, None),
                (footprint.y, None, frame.bottom - 1),
            ]
        # the limits of the coordinates of the model, for every box that is written
        for box in _written_boxes(member):
            for limits, start, end in (
                (self._limits_x, box.x, box.right),
                (self._limits_y, box.y, box.bottom),
            ):
                limits += [
                    (edge, -COORDINATE_LIMIT, COORDINATE_LIMIT)
                    for edge in (start, end)
                    if -COORDINATE_LIMIT <= edge <= COORDINATE_LIMIT
                ]

    def scaled(
        self,
        anchor: Anchor,
        sx: Fraction,
        sy: Fraction,
        current: Scaling = Scaling(),
        *,
        uniform: bool = False,
    ) -> Scaling:
        """``current`` with the factors about ``anchor`` nearest to ``sx`` and ``sy`` that the
        limits allow, its move kept. With ``uniform`` (:attr:`uniform` implies it), ``sx`` and
        ``sy`` are one factor, held within the limits of both axes. A factor that no value can
        satisfy leaves ``current`` as it is.
        """
        low_x, high_x = _factors(self._limits_x, anchor[0], current.dx, self._least_x)
        low_y, high_y = _factors(self._limits_y, anchor[1], current.dy, self._least_y)
        if uniform or self.uniform:
            if sx != sy:
                raise ValueError("a uniform resize takes one factor")
            highs = [high for high in (high_x, high_y) if high is not None]
            factor = _held(sx, max(low_x, low_y), min(highs) if highs else None)
            return current if factor is None else replace(current, sx=factor, sy=factor)
        across, down = _held(sx, low_x, high_x), _held(sy, low_y, high_y)
        return replace(
            current,
            sx=current.sx if across is None else across,
            sy=current.sy if down is None else down,
        )

    def moved(self, anchor: Anchor, dx: int, dy: int, current: Scaling = Scaling()) -> Scaling:
        """``current`` with the move nearest to (``dx``, ``dy``) that the limits allow, its
        factors kept.
        """
        across = _offsets(self._limits_x, anchor[0], current.sx, dx)
        down = _offsets(self._limits_y, anchor[1], current.sy, dy)
        return replace(
            current,
            dx=current.dx if across is None else across,
            dy=current.dy if down is None else down,
        )

    # -- the result -------------------------------------------------------
    def elements(
        self, anchor: Anchor, scaling: Scaling, *, texts: bool = False
    ) -> list[MenuElement]:
        """Copies of the members, resized by ``scaling`` about ``anchor``; with ``texts``, their
        letters, borders, rounded corners, outlines and shadows are resized too, by the smaller
        of the two factors (:data:`~bdstyler.core.menu_scaling.LENGTHS`). Without ``texts``, a
        copy shares what a resize does not write (styles, actions) with the members kept here:
        it is to be read, not changed.
        """
        factor = min(scaling.sx, scaling.sy)
        result: list[MenuElement] = []
        for member in self._members:
            element = with_scaled_lengths(member, factor) if texts else copy.copy(member)
            element.rect = member.rect_of(_scaled(member.extent, anchor, scaling))
            if isinstance(element, Button):
                label = _label_in_menu(member)
                if label is not None:
                    box = _scaled(label, anchor, scaling)
                    element.label_rect = clamped_rect(
                        box.x - element.rect.x, box.y - element.rect.y, box.width, box.height
                    )
            result.append(element)
        return result

    def box_of(self, elements: Sequence[MenuElement]) -> Rect:
        """The box of the elements picked, among the resized ``elements``."""
        box = selection_box(elements, self._movable)
        assert box is not None
        return box


def changed_fields(before: MenuElement, after: MenuElement) -> dict[str, Any]:
    """The fields that a resize may change (the box, that of a label apart, the lengths) whose
    values differ from ``before`` to ``after``, a resized copy of it: dotted path to new value.
    """
    paths = ["rect", *(path for path, _ in LENGTHS.get(type(before), ()))]
    if isinstance(before, Button):
        paths.insert(1, "label_rect")
    changes: dict[str, Any] = {}
    for path in paths:
        read = attrgetter(path)
        if read(after) != read(before):
            changes[path] = read(after)
    return changes


def _members(
    elements: Sequence[MenuElement], element_ids: Collection[str]
) -> tuple[list[str], list[MenuElement]]:
    """The elements of ``element_ids`` that are not locked (their ids), and what a resize of them
    changes: them and the hidden ones that follow them, in stacking order.
    """
    wanted = set(element_ids)
    movable = [e.id for e in elements if e.id in wanted and not e.locked]
    changed = {*movable, *followers(elements, movable)}
    return movable, [e for e in elements if e.id in changed]


def _leaning(element: MenuElement) -> bool:
    return isinstance(element, ShapeElement) and element.rotation % 90 != 0


def _label_in_menu(element: MenuElement) -> Rect | None:
    """The box of the label apart of a button in the menu, whether the button shows a video (which
    makes the label count) or not; ``None`` for any other element.
    """
    if not isinstance(element, Button) or element.label_rect is None:
        return None
    label, rect = element.label_rect, element.rect
    return clamped_rect(rect.x + label.x, rect.y + label.y, label.width, label.height)


def _shown_boxes(element: MenuElement) -> list[Rect]:
    """The boxes of what the element covers in the menu: that which places it, and the label apart
    from its picture if it shows one.
    """
    boxes = [element.extent]
    if isinstance(element, Button) and (label := element.active_label()) is not None:
        boxes.append(label)
    return boxes


def _written_boxes(element: MenuElement) -> list[Rect]:
    """The boxes of the element that a resize writes, shown or not."""
    label = _label_in_menu(element)
    return [element.extent] if label is None else [element.extent, label]


def _half_up(value: Fraction) -> int:
    return math.floor(value + Fraction(1, 2))


def _scaled(box: Rect, anchor: Anchor, scaling: Scaling) -> Rect:
    """``box`` scaled about ``anchor`` by its edges, then moved: never empty."""
    ax, ay = anchor
    left = _half_up(ax + (box.x - ax) * scaling.sx) + scaling.dx
    right = _half_up(ax + (box.right - ax) * scaling.sx) + scaling.dx
    top = _half_up(ay + (box.y - ay) * scaling.sy) + scaling.dy
    bottom = _half_up(ay + (box.bottom - ay) * scaling.sy) + scaling.dy
    return clamped_rect(left, top, right - left, bottom - top)


def _factors(
    limits: Sequence[_Limit], anchor: Fraction, offset: int, least: Fraction
) -> tuple[Fraction, Fraction | None]:
    """The factors, from ``least``, that keep each edge of ``limits`` within its bounds once
    scaled about ``anchor`` and moved by ``offset``; ``None``: no factor is too large.
    """
    low, high = least, None
    for edge, lowest, highest in limits:
        slope = edge - anchor  # the edge goes to anchor + slope * factor + offset
        if not slope:
            continue
        for bound, is_lowest in ((lowest, True), (highest, False)):
            if bound is None:
                continue
            factor = (bound - offset - anchor) / slope
            if (slope > 0) == is_lowest:
                low = max(low, factor)
            else:
                high = factor if high is None else min(high, factor)
    return low, high


def _held(value: Fraction, low: Fraction, high: Fraction | None) -> Fraction | None:
    """``value`` within ``low`` and ``high``; ``None``: there is nothing between them."""
    if high is not None and low > high:
        return None
    value = max(value, low)
    return value if high is None else min(value, high)


def _offsets(
    limits: Sequence[_Limit], anchor: Fraction, factor: Fraction, offset: int
) -> int | None:
    """``offset`` held where it keeps each edge of ``limits``, scaled about ``anchor`` by
    ``factor``, within its bounds; ``None``: no move does.
    """
    low: int | None = None
    high: int | None = None
    for edge, lowest, highest in limits:
        scaled = _half_up(anchor + (edge - anchor) * factor)
        if lowest is not None:
            low = lowest - scaled if low is None else max(low, lowest - scaled)
        if highest is not None:
            high = highest - scaled if high is None else min(high, highest - scaled)
    if low is not None and high is not None and low > high:
        return None
    if low is not None:
        offset = max(offset, low)
    return offset if high is None else min(offset, high)
