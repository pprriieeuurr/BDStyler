"""A copy of a menu: its new identifiers, the links to itself led to the copy, its name, and the
places of the coloring of a template that follow it.

The desktop editor (``gui/operations.py``) and the Android application both duplicate a menu
with these functions, so that the copy is the same on both. Nothing here knows Qt.
"""

from __future__ import annotations

import copy
import re
from collections.abc import Iterable, Mapping

from ..models.action import ActionKind
from ..models.base import new_id
from ..models.button import Button, Navigation
from ..models.coloring import Coloring
from ..models.menu import Menu
from .groups import fresh_group_ids

__all__ = ["coloring_with_copy", "copy_menu", "copy_name"]

#: A name that ends with a number in parentheses, as the name of a copy does: the name before it,
#: and the number. A longer number is part of the name, such as a year ("Noël (2024)").
_NUMBERED = re.compile(r"(.*\S)\s+\(\d{1,3}\)\s*")


def copy_name(name: str, taken: Iterable[str]) -> str:
    """The name of a copy of the menu named ``name``: "name (2)", or the first number after it
    that no name of ``taken`` has, whatever the case and the spaces between the words. A name
    that ends with such a number already ("name (2)") counts on from the name before it.
    """
    numbered = _NUMBERED.fullmatch(name)
    base = numbered.group(1) if numbered else name
    used = {_compared(other) for other in taken}
    number = 2
    while _compared(f"{base} ({number})") in used:
        number += 1
    return f"{base} ({number})"


def _compared(name: str) -> str:
    """``name`` as the names are compared: without case, with runs of spaces as one."""
    return " ".join(name.split()).casefold()


def copy_menu(menu: Menu, name: str) -> tuple[Menu, dict[str, str]]:
    """A copy of ``menu`` named ``name``, and the new identifier of the menu and of each of its
    elements (``old -> new``).

    The copy has all that the menu has (background, music, guides, elements where they are, the
    navigation of its buttons and its default button, its length and what follows it), with
    identifiers of its own. The navigation and the default button lead to the copies of their
    targets (cleared if the target is not in the menu), the groups are new ones, and a button or
    an end that jumps to the menu itself jumps to the copy. A jump elsewhere, the main menu and
    the titles included, stays. A copy of a page
    of a chapter menu is a menu of its own, not one more page: it has no mark
    (:attr:`~bdstyler.models.menu.Menu.chapter_pages`), and an update of the chapter menu leaves it
    as it is.
    """
    clone = copy.deepcopy(menu)
    elements = {element.id: new_id() for element in menu.elements}
    clone.id = new_id()
    clone.name = name
    clone.chapter_pages = None
    for element in clone.elements:
        element.id = elements[element.id]
        if isinstance(element, Button):
            old = element.navigation
            element.navigation = Navigation(
                up=elements.get(old.up or ""),
                down=elements.get(old.down or ""),
                left=elements.get(old.left or ""),
                right=elements.get(old.right or ""),
            )
    actions = [action for button in clone.buttons() for action in button.actions]
    if clone.end_action is not None:
        actions.append(clone.end_action)
    for action in actions:
        if action.kind is ActionKind.JUMP_MENU and action.menu_id == menu.id:
            action.menu_id = clone.id
    clone.default_button_id = elements.get(menu.default_button_id or "")
    fresh_group_ids(clone.elements)
    return clone, {menu.id: clone.id, **elements}


def coloring_with_copy(coloring: Coloring, ids: Mapping[str, str]) -> Coloring:
    """``coloring`` once a menu has been copied (``ids``: what :func:`copy_menu` gives): the
    fields of the copy follow the slots of those they are copies of, so that the colors of a
    variant give the copy those of its menu.
    """
    result = copy.deepcopy(coloring)
    for slot in result.slots:
        fields = (use.partition(":") for use in slot.uses)
        copies = [f"{ids[owner]}:{field}" for owner, _, field in fields if owner in ids]
        slot.uses += dict.fromkeys(copies)  # an identifier that two menus share is named twice
    return result
