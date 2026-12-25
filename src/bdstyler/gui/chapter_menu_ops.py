"""The chapter menu of a title, generated and updated as undoable operations (since 2.2.0).

What the pages are, and what an update changes, is decided without Qt
(:mod:`bdstyler.core.chapter_menus`, :mod:`bdstyler.core.chapter_menu_update`): the operations
here only turn the result into the commands of the history. Each one is **one undo step**, however
many menus and buttons it adds, moves or takes away, and a refusal is raised before anything is
pushed: the history, and the project, are then as they were.

The text of a button is cut to fit it with the font that the editor draws it with
(:func:`qt_measure`).
"""

from __future__ import annotations

import copy
from dataclasses import dataclass

from PySide6.QtGui import QFontMetricsF

from bdstyler.core.chapter_menu_update import ChapterMenuUpdate, PageEdit, plan_update
from bdstyler.core.chapter_menus import ChapterMenuOptions, TextMeasure, chapter_pages
from bdstyler.i18n import tr
from bdstyler.models import FontStyle

from .commands import (
    AddElementCommand,
    AddMenuCommand,
    RemoveElementsCommand,
    RemoveMenuCommand,
    SetFieldCommand,
)
from .document import ProjectDocument
from .painting import make_font

__all__ = [
    "ChapterMenuReport",
    "generate_chapter_menu",
    "qt_measure",
    "update_chapter_menu",
]


def qt_measure() -> TextMeasure:
    """How wide Qt draws a text on one line in the font of a button: the text of a button is cut
    to fit it with the same font as the one that the editor draws it with.
    """

    def measure(text: str, font: FontStyle) -> float:
        return QFontMetricsF(make_font(font)).horizontalAdvance(text)

    return measure


@dataclass(frozen=True, slots=True)
class ChapterMenuReport:
    """What an update did to the pages of a title (or would do: nothing, when it has no change)."""

    pages_added: int = 0
    pages_removed: int = 0
    #: The buttons of the pages that stay that were added, taken away or changed (a button that
    #: has only a neighbor to go to that is another one counts too).
    buttons: int = 0

    @property
    def changed(self) -> bool:
        return bool(self.pages_added or self.pages_removed or self.buttons)


def generate_chapter_menu(
    doc: ProjectDocument,
    title_id: str,
    options: ChapterMenuOptions | None = None,
    measure: TextMeasure | None = None,
) -> list[str]:
    """Adds the pages of the chapter menu of the title after the last menu of the project, in one
    undo step; returns their identifiers, in order.

    ``options``: the grid, the menu that "Retour" leads to, the menu that the pages take their
    look from, and whether the buttons show the video (:class:`ChapterMenuOptions`).
    ``ChapterMenuError`` (a ``ValueError``) if the title cannot have a chapter menu, or has one
    already: nothing was pushed then. ``measure``: how wide a text is, which cuts the labels that
    are too long (Qt's, by default).
    """
    pages = chapter_pages(doc.project, title_id, options, measure=measure or qt_measure())
    with doc.macro(tr("Générer le menu de chapitres")):
        for page in pages:
            doc.undo_stack.push(AddMenuCommand(doc, page))
    return [page.id for page in pages]


def update_chapter_menu(
    doc: ProjectDocument, title_id: str, measure: TextMeasure | None = None
) -> ChapterMenuReport:
    """Brings the pages of the chapter menu of the title up to date with its chapters, in one
    undo step; says what changed. When the pages are up to date nothing is pushed.

    ``ChapterMenuError`` (a ``ValueError``) if the title has no pages to update, or cannot have a
    chapter menu any more (no video, fewer than two chapters): nothing was pushed then.
    """
    plan = plan_update(doc.project, title_id, measure=measure or qt_measure())
    report = _report(plan)
    if plan.is_empty:
        return report
    with doc.macro(tr("Mettre à jour le menu de chapitres")):
        for menu_id in plan.remove_pages:
            doc.undo_stack.push(RemoveMenuCommand(doc, menu_id))
        for index, page in plan.add_pages:
            doc.undo_stack.push(AddMenuCommand(doc, copy.deepcopy(page), index))
        for edit in plan.edits:
            _push_edit(doc, edit)
    return report


def _report(plan: ChapterMenuUpdate) -> ChapterMenuReport:
    changed = {(edit.menu_id, change.element_id) for edit in plan.edits for change in edit.changes}
    return ChapterMenuReport(
        pages_added=len(plan.add_pages),
        pages_removed=len(plan.remove_pages),
        buttons=sum(len(edit.add) + len(edit.remove) for edit in plan.edits) + len(changed),
    )


def _push_edit(doc: ProjectDocument, edit: PageEdit) -> None:
    """The commands of what changes in a page that stays, each made once the one before it is
    done: what it records to give back is then what is there.
    """
    stack, menu_id = doc.undo_stack, edit.menu_id
    text = tr("Mettre à jour le menu de chapitres")
    if edit.remove:
        stack.push(RemoveElementsCommand(doc, menu_id, edit.remove))
    for index, button in edit.add:
        stack.push(AddElementCommand(doc, menu_id, copy.deepcopy(button), index))
    for change in edit.changes:
        field = SetFieldCommand.for_element(
            doc, menu_id, change.element_id, change.field, change.value, text
        )
        if not field.changes_nothing:
            stack.push(field)
    if edit.set_default:
        default = SetFieldCommand.for_menu(
            doc, menu_id, "default_button_id", edit.default_button_id, text
        )
        if not default.changes_nothing:
            stack.push(default)
