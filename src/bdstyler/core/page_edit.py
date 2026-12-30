"""What changes in a menu that stays when its chapter pages are made or remade (no Qt).

An update of a chapter menu (:mod:`bdstyler.core.chapter_menu_update`) and the joining of the
pages of several titles (:mod:`bdstyler.core.chapter_series`) both plan first and change nothing:
what they plan for a menu that stays is a :class:`PageEdit`, the difference between the menu as it
is and as it has to be. :func:`apply_edit` makes it in a project, and the desktop application turns
it into commands of its history.
"""

from __future__ import annotations

import copy
from collections.abc import Collection
from dataclasses import dataclass
from typing import Any

from bdstyler.core.navigation import auto_navigation, navigation_box
from bdstyler.models import Button, Menu

__all__ = ["FieldChange", "PageEdit", "apply_edit", "edit_of", "settle_arrows"]

#: The fields of a button that a plan may change.
_FIELDS = (
    "label",
    "actions",
    "rect",
    "label_rect",
    "navigation",
    "thumbnail_title_id",
    "thumbnail_time_ms",
)


@dataclass(frozen=True, slots=True)
class FieldChange:
    """``element_id`` of a page gets ``value`` in its field ``field``."""

    element_id: str
    field: str
    value: Any


@dataclass(frozen=True, slots=True)
class PageEdit:
    """What changes in a menu that stays: the buttons to take away (by id), the buttons to put in
    (with their place among the elements of the menu as it ends up, in increasing order), the
    fields that change, and the default button if it is another one.
    """

    menu_id: str
    remove: tuple[str, ...] = ()
    add: tuple[tuple[int, Button], ...] = ()
    changes: tuple[FieldChange, ...] = ()
    set_default: bool = False
    default_button_id: str | None = None


def apply_edit(menu: Menu, edit: PageEdit) -> None:
    """Does ``edit`` (made for ``menu`` as it is) to ``menu``."""
    gone = set(edit.remove)
    menu.elements = [element for element in menu.elements if element.id not in gone]
    for button in menu.buttons():
        for button_id in gone:
            button.navigation.clear_target(button_id)
    if menu.default_button_id in gone:
        menu.default_button_id = None
    for index, button in edit.add:
        menu.elements.insert(index, copy.deepcopy(button))
    for change in edit.changes:
        element = menu.get_element(change.element_id)
        if element is None:
            raise KeyError(change.element_id)
        setattr(element, change.field, copy.deepcopy(change.value))
        if change.field == "label" and isinstance(element, Button):
            element.name_title_id = None  # the text is no longer the name of its video
    if edit.set_default:
        menu.default_button_id = edit.default_button_id


def edit_of(original: Menu, page: Menu) -> PageEdit | None:
    """What turns ``original`` into ``page``; ``None`` if nothing."""
    before = {element.id: element for element in original.elements}
    now = {element.id for element in page.elements}
    changes = []
    for element in page.elements:
        old = before.get(element.id)
        if isinstance(element, Button) and isinstance(old, Button):
            changes += [
                FieldChange(element.id, name, copy.deepcopy(getattr(element, name)))
                for name in _FIELDS
                if getattr(element, name) != getattr(old, name)
            ]
    edit = PageEdit(
        original.id,
        remove=tuple(element_id for element_id in before if element_id not in now),
        add=tuple(
            (index, element)
            for index, element in enumerate(page.elements)
            if element.id not in before and isinstance(element, Button)
        ),
        changes=tuple(changes),
        set_default=page.default_button_id != original.default_button_id,
        default_button_id=page.default_button_id,
    )
    if edit.remove or edit.add or edit.changes or edit.set_default:
        return edit
    return None


def settle_arrows(
    original: Menu, page: Menu, *, generated: Collection[str], grid: Collection[str]
) -> None:
    """``page`` is ``original`` with buttons put in, taken away or moved: nothing leads to a button
    that is gone, and if something came, went or moved, the arrows of the generated buttons
    (``generated``: their ids, and those that came) are computed again, those of the others are
    left as they are. A default button that is gone gives way to the first of ``grid`` (the
    chapter buttons) that is there, else to the first button.
    """
    before = {element.id: element for element in original.elements}
    gone = set(before) - {element.id for element in page.elements}
    added = {button.id for button in page.buttons() if button.id not in before}
    for button in page.buttons():
        for button_id in gone:
            button.navigation.clear_target(button_id)
    boxes = {button.id: navigation_box(button) for button in original.buttons()}
    moved = any(
        button.id in boxes and boxes[button.id] != navigation_box(button)
        for button in page.buttons()
    )
    if gone or added or moved:
        arrows = auto_navigation(page.buttons())
        for button in page.buttons():
            if button.id in added or button.id in generated:
                button.navigation = arrows[button.id]
    if original.default_button_id in gone:
        buttons = page.buttons()
        first = [button for button in buttons if button.id in grid] or buttons
        page.default_button_id = first[0].id if first else None
