"""The chapter menu of a title on the phone (since 2.2.0).

What the pages are, and what an update changes, is decided by the code that the computer runs
(:mod:`bdstyler.core.chapter_menus`, :mod:`bdstyler.core.chapter_menu_update`): this module gives
it what only the phone knows, how wide a text is in the font that the phone draws with, and puts
the result in the project. The editor makes each of the two changes one step of its history.

The pages have the choices that the dialog of the computer starts from: a grid of 3 columns by 2
rows, "Retour" to the main menu, the look of the main menu, no picture of the video on the
buttons. They go after the last menu of the project; nothing leads to them until the user adds a
button that goes to the first.
"""

from __future__ import annotations

from typing import Any

from bdstyler.core.chapter_menu_update import apply_update, plan_update
from bdstyler.core.chapter_menus import chapter_pages, estimated_width, refusal
from bdstyler.models import FontStyle, Project, pages_of
from bdstyler.raster import RasterError
from bdstyler.raster.fonts import read_face
from bdstyler_android.rendering import FONTS

__all__ = ["generate", "measure", "state", "update"]


def measure(text: str, font: FontStyle) -> float:
    """How wide the phone draws ``text`` on one line in ``font``, with its Liberation Sans: the
    text of a button is cut to the room it has with that width. A text that the phone cannot draw
    at all (an alphabet that is not Latin, Greek or Cyrillic) has the estimate of the core: the
    page is made, and compiling it says which text is the trouble, as for a button written by
    hand.
    """
    try:
        return read_face(FONTS, font.bold, font.italic).place(text, font.size)[1]
    except RasterError:
        return estimated_width(text, font)


def generate(project: Project, title_id: str) -> list[str]:
    """Adds the pages of the chapter menu of the title after the last menu of the project; their
    identifiers, in order. ``ChapterMenuError`` if the title cannot have one, or has it already:
    the project is not changed then.
    """
    pages = chapter_pages(project, title_id, measure=measure)
    for page in pages:
        project.add_menu(page)
    return [page.id for page in pages]


def update(project: Project, title_id: str) -> None:
    """Brings the pages of the chapter menu of the title up to date with its chapters.
    ``ChapterMenuError`` if it has none to update, or cannot have any now: the project is not
    changed then.
    """
    apply_update(project, plan_update(project, title_id, measure=measure))


def state(project: Project, title_id: str) -> dict[str, Any]:
    """What the Titles screen shows of the chapter menu of a title: how many pages it has, and why
    its chapter menu cannot be generated (it has no pages) or updated (it has), in the language
    of the phone; the empty text if it can.
    """
    pages = pages_of(project, title_id)
    return {
        "chapter_menu_pages": len(pages),
        "chapter_menu_reason": refusal(project, title_id, replacing=bool(pages)) or "",
    }
