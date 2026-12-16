"""Groups of menu elements: the pure logic of ``ElementBase.group_id``.

A group is the set of the elements of a menu that carry the same ``group_id``. Groups are flat
(no group inside a group) and need at least two members: a ``group_id`` shared by a single
element means nothing, as when the others were deleted, and every function here treats such an
element as ungrouped. Always go through these functions, never compare ``group_id`` directly.

The members of a group are kept next to each other in the stacking order, at the place of the
topmost one (:func:`gathered`); a project written by hand or by another program may hold them
apart, and the first change of the stacking order brings them together again.

Nothing here knows Qt or the interface: the Android editor uses it too.
"""

from __future__ import annotations

from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
from typing import Literal

from ..models.base import new_id
from ..models.elements import ElementBase
from ..models.geometry import Rect

#: Where a stacking command sends the selection: all the way to the foreground or to the
#: background, or one step toward either.
ReorderMode = Literal["front", "back", "forward", "backward"]


def new_group_id() -> str:
    """A new identifier for a group, as opaque as that of an element."""
    return new_id()


def groups_of(elements: Iterable[ElementBase]) -> dict[str, list[str]]:
    """Identifiers of the members of each group (those of two elements or more), in stacking
    order; the groups themselves in the order of their first member.
    """
    found: dict[str, list[str]] = {}
    for element in elements:
        if element.group_id is not None:
            found.setdefault(element.group_id, []).append(element.id)
    return {group: members for group, members in found.items() if len(members) >= 2}


def group_of(elements: Iterable[ElementBase]) -> dict[str, str]:
    """The group of each grouped element (``element id -> group id``); the others are absent."""
    return {member: group for group, members in groups_of(elements).items() for member in members}


def expand_groups(elements: Sequence[ElementBase], ids: Iterable[str]) -> list[str]:
    """``ids`` and all the members of their groups, in stacking order.

    An identifier that is not in ``elements`` is ignored.
    """
    wanted = set(ids)
    membership = group_of(elements)
    touched = {membership[element_id] for element_id in wanted if element_id in membership}
    return [
        element.id
        for element in elements
        if element.id in wanted or membership.get(element.id) in touched
    ]


def fresh_group_ids(
    copies: Sequence[ElementBase], new_group: Callable[[], str] = new_group_id
) -> None:
    """Gives the copies of elements their own groups, in place.

    The copies that share a ``group_id`` (two at least) get a new one together, so that a copy
    never joins the group of its original; a copy whose group lost its other members, or that
    had a lone ``group_id``, is ungrouped. The copies that were not grouped are left alone.
    """
    shared: dict[str, list[ElementBase]] = {}
    for element in copies:
        if element.group_id is not None:
            shared.setdefault(element.group_id, []).append(element)
    for members in shared.values():
        group = new_group() if len(members) >= 2 else None
        for member in members:
            member.group_id = group


def selection_with_groups(
    elements: Sequence[ElementBase],
    previous: Collection[str],
    current: Collection[str],
    *,
    toggling: bool = False,
) -> set[str]:
    """The selection ``current`` as the user means it, in whole groups.

    ``previous`` is the selection before the change. A member that joins the selection brings
    its group with it. A member that leaves cuts its group out of it when ``toggling`` (a
    Ctrl+click on a selected member); otherwise (a click that narrows the selection to the
    member, a hidden member) the others that were selected stay, so a group is never split by
    chance. Without that, a group could not be told from a selection that was narrowed on
    purpose to some of its members: only what changes is completed, not what stays.
    """
    members = groups_of(elements)
    membership = group_of(elements)
    before, now = set(previous), set(current)
    target = set(now)
    for element_id in now - before:
        if element_id in membership:
            target.update(members[membership[element_id]])
    for element_id in before - now:
        group = membership.get(element_id)
        if group is None:
            continue
        if toggling:
            target.difference_update(members[group])
        elif any(member in target for member in members[group]):
            target.update(member for member in members[group] if member in before)
    return target


def gathered(order: Sequence[str], member_ids: Collection[str]) -> list[str]:
    """``order`` with the members brought next to each other, at the place of the topmost one.

    They keep their relative order and so do the others. Fewer than two members of ``order``:
    nothing moves.
    """
    members = set(member_ids)
    present = [element_id for element_id in order if element_id in members]
    if len(present) < 2:
        return list(order)
    topmost = max(index for index, element_id in enumerate(order) if element_id in members)
    result: list[str] = []
    for index, element_id in enumerate(order):
        if element_id not in members:
            result.append(element_id)
        elif index == topmost:
            result.extend(present)
    return result


def reordered(
    order: Sequence[str],
    selected: Collection[str],
    mode: ReorderMode,
    membership: Mapping[str, str],
) -> list[str]:
    """The stacking order after moving ``selected`` as ``mode`` says; ``order`` if nothing moves.

    A group moves as one: it is selected as soon as one of its members is, and its members stay
    next to each other, in the same order. ``membership`` gives the group of each grouped element
    (:func:`group_of`). Without groups, an element moves alone: one step toward the foreground
    or the background passes one unselected element; "front" and "back" keep the relative
    order of the selection.
    """
    units = _units(order, membership)
    chosen = {
        index
        for index, unit in enumerate(units)
        if any(element_id in selected for element_id in unit)
    }
    moved = _moved(list(range(len(units))), chosen, mode)
    if moved == list(range(len(units))):
        return list(order)
    return [element_id for index in moved for element_id in units[index]]


def _units(order: Sequence[str], membership: Mapping[str, str]) -> list[list[str]]:
    """What moves as one in ``order``: an element alone, or all the members of a group, placed
    where its topmost member is.
    """
    members: dict[str, list[str]] = {}
    for element_id in order:
        group = membership.get(element_id)
        if group is not None:
            members.setdefault(group, []).append(element_id)
    topmost = {group: found[-1] for group, found in members.items()}
    units: list[list[str]] = []
    for element_id in order:
        group = membership.get(element_id)
        if group is None:
            units.append([element_id])
        elif topmost[group] == element_id:
            units.append(members[group])
    return units


def _moved(keys: list[int], chosen: Collection[int], mode: ReorderMode) -> list[int]:
    """``keys`` with those in ``chosen`` sent to the front or the back, or one step either way."""
    result = list(keys)
    if mode == "front":
        return [key for key in result if key not in chosen] + [
            key for key in result if key in chosen
        ]
    if mode == "back":
        return [key for key in result if key in chosen] + [
            key for key in result if key not in chosen
        ]
    if mode == "forward":
        for index in range(len(result) - 2, -1, -1):
            if result[index] in chosen and result[index + 1] not in chosen:
                result[index], result[index + 1] = result[index + 1], result[index]
    else:  # backward
        for index in range(1, len(result)):
            if result[index] in chosen and result[index - 1] not in chosen:
                result[index], result[index - 1] = result[index - 1], result[index]
    return result


def followers(elements: Sequence[ElementBase], moved_ids: Collection[str]) -> list[str]:
    """The hidden members that move along with ``moved_ids``, in stacking order.

    A hidden element cannot be selected on the canvas, so it would be left behind by the group
    it belongs to. It follows when its group is moved whole: the group has a member in
    ``moved_ids`` and every member that is visible and not locked is in it. A group of which
    only some visible members move (one of them picked out, or one resized) leaves its hidden
    members where they are, and so does a locked member, which never moves.
    """
    moved = set(moved_ids)
    by_id = {element.id: element for element in elements}
    following: set[str] = set()
    for members in groups_of(elements).values():
        group = [by_id[member] for member in members]
        if not any(element.id in moved for element in group):
            continue
        if any(
            element.visible and not element.locked and element.id not in moved for element in group
        ):
            continue
        following.update(
            element.id
            for element in group
            if not element.visible and not element.locked and element.id not in moved
        )
    return [element.id for element in elements if element.id in following]


def with_followers(
    elements: Sequence[ElementBase], rects: Mapping[str, Rect], bounds: Rect
) -> dict[str, Rect]:
    """``rects``, the new rectangles of the elements that move, with those of their followers.

    The hidden members that follow (:func:`followers`) move by the shift of the first moved
    member of their group, in stacking order, whose rectangle really changed, and are kept
    inside ``bounds``: by the box that places them there (``ElementBase.kept_inside``), which
    for a shape turned a quarter turn is the box it fills. Only a translation drags anything
    along: if one rectangle has another size than its element, the change is a resize and
    nothing follows. A follower that the shift takes beyond the limits of the coordinates (only
    a project file made by hand puts one so close to them) has no rectangle to be given: it is
    left out of the result, so it stays where it is.
    """
    by_id = {element.id: element for element in elements}
    result = dict(rects)
    resized = any(
        (rect.width, rect.height) != (by_id[element_id].rect.width, by_id[element_id].rect.height)
        for element_id, rect in rects.items()
        if element_id in by_id
    )
    if resized:
        return result
    membership = group_of(elements)
    shifts: dict[str, tuple[int, int]] = {}
    for element in elements:
        group, rect = membership.get(element.id), rects.get(element.id)
        if group is None or rect is None or group in shifts:
            continue
        shift = (rect.x - element.rect.x, rect.y - element.rect.y)
        if shift != (0, 0):
            shifts[group] = shift
    for follower in followers(elements, rects):
        moved_by = shifts.get(membership[follower])
        if moved_by is not None:
            member = by_id[follower]
            try:
                moved = member.rect.moved(*moved_by)
            except ValueError:  # beyond the limits of the coordinates: it stays where it is
                continue
            result[follower] = member.kept_inside(moved, bounds)
    return result
