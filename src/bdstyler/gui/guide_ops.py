"""What is done to the guides of a menu, as undoable operations.

A guide is a line that the editor draws and that elements snap to (:mod:`bdstyler.models.guides`).
Each operation is one undo step and returns whether it changed something; when it did not (the
guide is already there, or already where it is asked to go) nothing is pushed. Positions are
rounded to whole pixels of the menu. A position beyond what a coordinate may be is refused with
the ``ValueError`` of :class:`~bdstyler.models.guides.Guide`.
"""

from __future__ import annotations

from bdstyler.i18n import tr
from bdstyler.models import Guide, GuideOrientation

from .commands import SetGuidesCommand
from .document import ProjectDocument

__all__ = ["add_guide", "clear_guides", "move_guide", "remove_guide"]


def add_guide(
    doc: ProjectDocument, menu_id: str, orientation: GuideOrientation, position: float
) -> bool:
    """Adds a guide at ``position`` (``x`` of a vertical one, ``y`` of a horizontal one); returns
    whether it was added: not if the menu has that guide already.
    """
    guide = Guide(orientation, round(position))
    guides = doc.require_menu(menu_id).guides
    if guide in guides:
        return False
    doc.undo_stack.push(SetGuidesCommand(doc, menu_id, [*guides, guide], tr("Ajouter un repère")))
    return True


def move_guide(doc: ProjectDocument, menu_id: str, index: int, position: float) -> bool:
    """Moves the guide at ``index`` (in the order of ``menu.guides``) to ``position``; returns
    whether it moved: not if it is there already, if another guide of its direction is, or if
    there is no guide at ``index``.
    """
    guides = list(doc.require_menu(menu_id).guides)
    if not 0 <= index < len(guides):
        return False
    moved = Guide(guides[index].orientation, round(position))
    if moved in guides:
        return False
    guides[index] = moved
    doc.undo_stack.push(SetGuidesCommand(doc, menu_id, guides, tr("Déplacer un repère")))
    return True


def remove_guide(doc: ProjectDocument, menu_id: str, index: int) -> bool:
    """Removes the guide at ``index``; returns whether there was one."""
    guides = list(doc.require_menu(menu_id).guides)
    if not 0 <= index < len(guides):
        return False
    del guides[index]
    doc.undo_stack.push(SetGuidesCommand(doc, menu_id, guides, tr("Supprimer un repère")))
    return True


def clear_guides(doc: ProjectDocument, menu_id: str) -> bool:
    """Removes every guide of the menu in one step; returns whether there was any."""
    if not doc.require_menu(menu_id).guides:
        return False
    doc.undo_stack.push(SetGuidesCommand(doc, menu_id, [], tr("Effacer les repères")))
    return True
