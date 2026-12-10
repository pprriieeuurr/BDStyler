"""Group and ungroup elements: the undoable operations (see :mod:`bdstyler.core.groups`).

A group is a ``group_id`` shared by two elements or more of a menu. Grouping several elements
or ungrouping them is one undo step. The selection of the canvas does not decide who is in a
group: the whole group is always affected, hidden and locked members included.
"""

from __future__ import annotations

from collections.abc import Sequence

from bdstyler.core.groups import expand_groups, gathered, new_group_id
from bdstyler.i18n import tr
from bdstyler.models import Menu

from .commands import ReorderElementsCommand, SetFieldCommand
from .document import ProjectDocument


def _to_group(menu: Menu, element_ids: Sequence[str]) -> list[str]:
    """The elements that grouping ``element_ids`` would put together, in stacking order: the
    selection and all the members of its groups. Empty if that is fewer than two elements, or
    one group that already exists.
    """
    members = expand_groups(menu.elements, element_ids)
    by_id = {element.id: element for element in menu.elements}
    shared = {by_id[member].group_id for member in members}
    if len(members) < 2 or (len(shared) == 1 and None not in shared):
        return []
    return members


def can_group(menu: Menu, element_ids: Sequence[str]) -> bool:
    """Whether :func:`group_elements` would group something."""
    return bool(_to_group(menu, element_ids))


def can_ungroup(menu: Menu, element_ids: Sequence[str]) -> bool:
    """Whether :func:`ungroup_elements` would change something: one of the elements has a group
    (a lone ``group_id``, left when the other members were deleted, counts: it is cleared).
    """
    wanted = set(element_ids)
    return any(element.group_id is not None for element in menu.elements if element.id in wanted)


def group_elements(doc: ProjectDocument, menu_id: str, element_ids: Sequence[str]) -> str | None:
    """Puts the elements and the groups they belong to in one new group, in one undo step;
    returns its identifier, ``None`` (nothing pushed) if there is nothing to group.

    The members are brought next to each other, at the place of the topmost one, in their
    order.
    """
    menu = doc.require_menu(menu_id)
    members = _to_group(menu, element_ids)
    if not members:
        return None
    group = new_group_id()
    text = tr("Grouper")
    order = [element.id for element in menu.elements]
    new_order = gathered(order, members)
    with doc.macro(text):
        for member in members:
            doc.undo_stack.push(
                SetFieldCommand.for_element(doc, menu_id, member, "group_id", group, text)
            )
        if new_order != order:
            doc.undo_stack.push(ReorderElementsCommand(doc, menu_id, new_order, text))
    return group


def ungroup_elements(doc: ProjectDocument, menu_id: str, element_ids: Sequence[str]) -> int:
    """Dissolves the groups of the elements, all their members, in one undo step; returns the
    number of elements that left a group (``0``, nothing pushed, if none was in one).
    """
    menu = doc.require_menu(menu_id)
    wanted = set(element_ids)
    touched = {
        element.group_id
        for element in menu.elements
        if element.id in wanted and element.group_id is not None
    }
    # The raw group_id, not core.groups.group_of: a lone id goes too.
    members = [element.id for element in menu.elements if element.group_id in touched]
    if not members:
        return 0
    text = tr("Dissocier")
    with doc.macro(text):
        for member in members:
            doc.undo_stack.push(
                SetFieldCommand.for_element(doc, menu_id, member, "group_id", None, text)
            )
    return len(members)
