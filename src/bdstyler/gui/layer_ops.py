"""What the layers panel changes in a menu, as undoable operations.

The panel reaches the elements through the document, never through the scene: a hidden element
cannot be selected on the canvas, yet it must stay possible to show it again.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Literal

from bdstyler.i18n import tr, tr_noop

from .commands import ReorderElementsCommand, SetFieldCommand
from .document import ProjectDocument

__all__ = ["rename_element", "reorder_layers", "set_flag"]

_TEXTS = {
    ("visible", True): tr_noop("Afficher"),
    ("visible", False): tr_noop("Masquer"),
    ("locked", True): tr_noop("Verrouiller"),
    ("locked", False): tr_noop("Déverrouiller"),
}


def set_flag(
    doc: ProjectDocument,
    menu_id: str,
    element_ids: Sequence[str],
    field: Literal["visible", "locked"],
    value: bool,
) -> int:
    """Shows or hides, locks or unlocks the elements, in one undo step; returns how many changed
    (``0``: they were already so, nothing is pushed).
    """
    wanted = set(element_ids)
    changing = [
        element.id
        for element in doc.require_menu(menu_id).elements
        if element.id in wanted and getattr(element, field) is not value
    ]
    if not changing:
        return 0
    text = tr(_TEXTS[field, value])
    if len(changing) == 1:
        doc.undo_stack.push(
            SetFieldCommand.for_element(doc, menu_id, changing[0], field, value, text)
        )
    else:
        with doc.macro(text):
            for element_id in changing:
                doc.undo_stack.push(
                    SetFieldCommand.for_element(doc, menu_id, element_id, field, value, text)
                )
    return len(changing)


def rename_element(doc: ProjectDocument, menu_id: str, element_id: str, name: str) -> bool:
    """Gives the element this name (``""``: none, it is then called by what it shows); returns
    whether it changed.
    """
    name = name.strip()
    if doc.require_element(menu_id, element_id).name == name:
        return False
    doc.undo_stack.push(
        SetFieldCommand.for_element(doc, menu_id, element_id, "name", name, tr("Renommer"))
    )
    return True


def reorder_layers(doc: ProjectDocument, menu_id: str, new_order: Sequence[str]) -> bool:
    """Puts the elements in this stacking order (the background first); returns whether it
    changed.
    """
    order = list(new_order)
    if order == [element.id for element in doc.require_menu(menu_id).elements]:
        return False
    doc.undo_stack.push(ReorderElementsCommand(doc, menu_id, order, tr("Réordonner les calques")))
    return True
