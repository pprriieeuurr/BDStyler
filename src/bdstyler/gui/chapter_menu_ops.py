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
from bdstyler.core.chapter_menus import ChapterMenuOptions, TextMeasure
from bdstyler.core.chapter_series import SeriesRemoval, plan_generation
from bdstyler.i18n import tr
from bdstyler.models import Action, FontStyle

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
    "push_series_removal",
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
    look from, whether the buttons show the video, and whether the pages are the disc's menu
    (:class:`ChapterMenuOptions`): they then join the pages of the other titles of the series,
    the first page of the series becomes the main menu, and an empty main menu goes, its end
    passing to that page (:func:`~bdstyler.core.chapter_series.plan_generation`), all in the same
    step.
    ``ChapterMenuError`` (a ``ValueError``) if the title cannot have a chapter menu, or has one
    already: nothing was pushed then. ``measure``: how wide a text is, which cuts the labels that
    are too long (Qt's, by default).
    """
    plan = plan_generation(doc.project, title_id, options, measure=measure or qt_measure())
    text = tr("Générer le menu de chapitres")
    with doc.macro(text):
        for page in plan.pages:
            doc.undo_stack.push(AddMenuCommand(doc, page))
        _push_outcome(
            doc,
            plan.edits,
            plan.end_actions,
            plan.menu_end_actions,
            plan.first_play,
            plan.top_menu_id,
            plan.top_menu_end,
            text,
        )
        if plan.remove_menu_id is not None:
            doc.undo_stack.push(RemoveMenuCommand(doc, plan.remove_menu_id))
    return [page.id for page in plan.pages]


def push_series_removal(doc: ProjectDocument, removal: SeriesRemoval, text: str) -> None:
    """The commands of what joins the chapter pages of a series around the pages of titles that
    are removed (:func:`~bdstyler.core.chapter_series.plan_series_removal`), and what moves the
    main menu, the ends of the titles and of the menus and the start of the disc away from them.
    To be pushed in a macro, before the commands that remove the titles and the pages.
    """
    _push_outcome(
        doc,
        removal.edits,
        removal.end_actions,
        removal.menu_end_actions,
        removal.first_play,
        removal.top_menu_id,
        removal.top_menu_end,
        text,
    )


def _push_outcome(
    doc: ProjectDocument,
    edits: tuple[PageEdit, ...],
    end_actions: tuple[tuple[str, Action], ...],
    menu_end_actions: tuple[tuple[str, Action | None], ...],
    first_play: Action | None,
    top_menu_id: str | None,
    top_menu_end: tuple[Action, int | None] | None,
    text: str,
) -> None:
    """The commands of the changes of a plan of a series to the menus that stay and to the
    disc.
    """
    for edit in edits:
        _push_edit(doc, edit, text)
    commands = [
        SetFieldCommand.for_title(doc, title_id, "end_action", action, text)
        for title_id, action in end_actions
    ]
    commands += [
        SetFieldCommand.for_menu(doc, menu_id, "end_action", ending, text)
        for menu_id, ending in menu_end_actions
    ]
    if first_play is not None:
        commands.append(SetFieldCommand.for_project(doc, "first_play", first_play, text))
    if top_menu_id is not None:
        commands.append(SetFieldCommand.for_project(doc, "top_menu_id", top_menu_id, text))
    for command in commands:
        if not command.changes_nothing:
            doc.undo_stack.push(command)
    if top_menu_end is not None:
        assert top_menu_id is not None
        ending, length = top_menu_end
        fields: list[tuple[str, object]] = [("end_action", ending)]
        if length is not None:
            fields.append(("clip_duration_ms", length))
        # made one by one, after the commands above: one of them may have changed the same end
        for field, value in fields:
            command = SetFieldCommand.for_menu(doc, top_menu_id, field, value, text)
            if not command.changes_nothing:
                doc.undo_stack.push(command)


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
    text = tr("Mettre à jour le menu de chapitres")
    with doc.macro(text):
        for menu_id in plan.remove_pages:
            doc.undo_stack.push(RemoveMenuCommand(doc, menu_id))
        for index, page in plan.add_pages:
            doc.undo_stack.push(AddMenuCommand(doc, copy.deepcopy(page), index))
        for edit in plan.edits:
            _push_edit(doc, edit, text)
        for menu_id, ending in plan.menu_end_actions:
            doc.undo_stack.push(SetFieldCommand.for_menu(doc, menu_id, "end_action", ending, text))
    return report


def _report(plan: ChapterMenuUpdate) -> ChapterMenuReport:
    changed = {(edit.menu_id, change.element_id) for edit in plan.edits for change in edit.changes}
    return ChapterMenuReport(
        pages_added=len(plan.add_pages),
        pages_removed=len(plan.remove_pages),
        buttons=sum(len(edit.add) + len(edit.remove) for edit in plan.edits) + len(changed),
    )


def _push_edit(doc: ProjectDocument, edit: PageEdit, text: str) -> None:
    """The commands of what changes in a menu that stays, each made once the one before it is
    done: what it records to give back is then what is there.
    """
    stack, menu_id = doc.undo_stack, edit.menu_id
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
