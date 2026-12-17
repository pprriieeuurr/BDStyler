"""What the disc plays first: the "First Playback" of its index (``Project.first_play``).

A disc starts on its main menu unless its project says otherwise: an intro, or the film itself on
a disc without a menu to go through first, starts it by playing a title, and what follows is that
title's own end action. The interfaces (the two of the desktop, the Android editor) ask here what
the start is and what to make of it; the plan (:mod:`bdstyler.bdmv.plan`) writes it on the disc.

Everything here works on the model alone (no Qt).
"""

from __future__ import annotations

from bdstyler.models import Action, ActionKind, Project

__all__ = [
    "main_menu_start",
    "menu_starts_disc",
    "start_after_menu_removal",
    "start_after_title_removal",
    "starts_disc",
    "title_start",
]


def main_menu_start() -> Action:
    """The usual start: the main menu of the project, whichever menu that is."""
    return Action(kind=ActionKind.JUMP_MENU)


def title_start(title_id: str) -> Action:
    """A start that plays the title from its beginning."""
    return Action(kind=ActionKind.JUMP_TITLE, title_id=title_id)


def starts_disc(project: Project, title_id: str) -> bool:
    """Whether the disc starts by playing this title: from its beginning, or from one of its
    chapters (a project file can say so, the interfaces only make the first).
    """
    first_play = project.first_play
    kinds = (ActionKind.JUMP_TITLE, ActionKind.PLAY_CHAPTER)
    return first_play.kind in kinds and first_play.title_id == title_id


def menu_starts_disc(project: Project, menu_id: str) -> bool:
    """Whether the disc starts on this menu instead of its main menu, where a disc usually starts
    (the star of the main menu says so).
    """
    first_play = project.first_play
    main = project.main_menu()
    return (
        first_play.kind is ActionKind.JUMP_MENU
        and first_play.menu_id == menu_id
        and (main is None or main.id != menu_id)
    )


def start_after_title_removal(project: Project, title_id: str) -> Action | None:
    """The start that replaces the disc's when this title is removed: the main menu if the disc
    started with it; ``None`` if the start stays as it is.
    """
    return main_menu_start() if starts_disc(project, title_id) else None


def start_after_menu_removal(project: Project, menu_id: str) -> Action | None:
    """The start that replaces the disc's when this menu is removed: the main menu if the start
    named it; ``None`` if the start stays as it is.
    """
    first_play = project.first_play
    named = first_play.kind is ActionKind.JUMP_MENU and first_play.menu_id == menu_id
    return main_menu_start() if named else None
