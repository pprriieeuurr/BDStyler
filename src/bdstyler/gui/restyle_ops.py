"""Applying a template to the open project, as one step that can be undone
(:mod:`bdstyler.core.restyle` says what it does).
"""

from __future__ import annotations

from bdstyler.core.restyle import Restyle
from bdstyler.i18n import tr
from bdstyler.models import Project

from .commands import (
    AddMenuCommand,
    AddTitleCommand,
    RemoveMenuCommand,
    RemoveTitleCommand,
    SetFieldCommand,
    SetTitlePopupCommand,
    following_popups,
)
from .document import ProjectDocument

__all__ = ["apply_restyle"]


def apply_restyle(doc: ProjectDocument, result: Restyle) -> None:
    """Makes the project of ``doc`` as ``result`` has it (made from it as it is), in one undo step:
    the new menus and empty places first, what names them then, and last the old menus and the
    titles that go.
    """
    project: Project = doc.project
    wanted = result.project
    text = tr("Appliquer un modèle")
    old_menus = [menu.id for menu in project.menus]
    old_titles = {title.id for title in project.titles}
    kept = {title.id for title in wanted.titles}
    gone = [title.id for title in project.titles if title.id not in kept]
    stack = doc.undo_stack
    with doc.macro(text), following_popups(doc):
        for title in wanted.titles:
            if title.id not in old_titles:
                stack.push(AddTitleCommand(doc, title))
        for title in wanted.titles:
            if title.id not in old_titles:
                continue
            current = doc.require_title(title.id)
            for field in ("chapters", "end_action"):
                command = SetFieldCommand.for_title(
                    doc, title.id, field, getattr(title, field), text
                )
                if not command.changes_nothing:
                    stack.push(command)
            if current.popup != title.popup:
                stack.push(SetTitlePopupCommand(doc, title.id, title.popup, text, shown=False))
        for menu in wanted.menus:
            stack.push(AddMenuCommand(doc, menu))
        for field in ("top_menu_id", "first_play", "coloring"):
            command = SetFieldCommand.for_project(doc, field, getattr(wanted, field), text)
            if not command.changes_nothing:
                stack.push(command)
        # the last first, so that undo puts the first page of each chapter menu back first: only it
        # opens as a tab
        for menu_id in reversed(old_menus):
            stack.push(RemoveMenuCommand(doc, menu_id))
        for title_id in gone:
            stack.push(RemoveTitleCommand(doc, title_id))
