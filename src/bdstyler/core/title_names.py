"""The texts that show the name of a video, and the names of videos read from a list.

A text element, or the label of a button, can show the name of a video (``name_title_id``): it
follows the video when it is renamed (:func:`rename_title`); a text typed by hand lets the video go
(the editor clears the link). The names of the videos can also be read from a plain text file, one
name per line, in the order of the videos of the project (:func:`read_names`); an empty line keeps
the name of that video.

Qt-free: the window turns :func:`planned_names` and :func:`buttons_showing_names` into undoable
commands; the command line and a project made from a template use :func:`apply_names`.
"""

from __future__ import annotations

import unicodedata
from collections.abc import Collection, Iterable, Iterator, Sequence
from pathlib import Path
from typing import Any

from bdstyler.core.standard_popup import popups_follow
from bdstyler.i18n import tr
from bdstyler.models import (
    Action,
    ActionKind,
    Button,
    Menu,
    MenuElement,
    Project,
    TextElement,
    Title,
)
from bdstyler.subtitles import decode_text

__all__ = [
    "NAMES_FILE_LIMIT",
    "NAME_LIMIT",
    "NamesError",
    "apply_names",
    "buttons_showing_names",
    "link_names",
    "linked_elements",
    "name_following_actions",
    "names_beyond",
    "planned_names",
    "read_names",
    "rename_title",
    "show_current_names",
    "showing_names",
    "shown_field",
]

#: Largest list of names read, in bytes: a few thousand names.
NAMES_FILE_LIMIT = 64 * 1024
#: Longest name kept from a list, in characters.
NAME_LIMIT = 200

#: The jumps of a button, of which a disc makes the first one.
_JUMPS = (
    ActionKind.JUMP_TITLE,
    ActionKind.PLAY_CHAPTER,
    ActionKind.JUMP_MENU,
    ActionKind.PLAY_TITLES,
    ActionKind.RESUME,
)
#: Those that play one video, whose name a button may show.
_PLAYS = (ActionKind.JUMP_TITLE, ActionKind.PLAY_CHAPTER)


class NamesError(Exception):
    """A list of names that cannot be used."""


def shown_field(element: MenuElement) -> str:
    """The field of ``element`` that holds the text it shows: a button's label, a text's text."""
    return "label" if isinstance(element, Button) else "text"


def linked_elements(project: Project, title_id: str) -> Iterator[tuple[Menu, Button | TextElement]]:
    """The texts and buttons that show the name of the title, with their menu (pop-up menus too)."""
    for menu in project.every_menu():
        for element in menu.elements:
            if isinstance(element, (Button, TextElement)) and element.name_title_id == title_id:
                yield menu, element


def showing_names(project: Project, elements: Iterable[MenuElement]) -> set[str]:
    """The identifiers of those of ``elements`` that show the name of the video that they follow."""
    return {
        element.id
        for element in elements
        if isinstance(element, (Button, TextElement))
        and (title := project.get_title(element.name_title_id or "")) is not None
        and getattr(element, shown_field(element)) == title.name
    }


def show_current_names(project: Project, elements: Iterable[MenuElement]) -> None:
    """Gives each of ``elements`` that follows a video of the project the name it has now."""
    for element in elements:
        if isinstance(element, (Button, TextElement)):
            title = project.get_title(element.name_title_id or "")
            if title is not None:
                setattr(element, shown_field(element), title.name)


def rename_title(project: Project, title: Title, name: str) -> None:
    """Gives ``title`` this name, and the texts that show its name."""
    title.name = name
    for _menu, element in linked_elements(project, title.id):
        setattr(element, shown_field(element), name)


def name_following_actions(
    project: Project, button: Button, actions: Sequence[Action]
) -> dict[str, Any]:
    """The fields of ``button`` that follow its new ``actions``, in the order to write them: a label
    that shows the name of the video that the button played takes the name of the video that it will
    play, and follows that one; a label that followed it without showing its name follows no video.
    Nothing for a button that follows no video, or that will play none or the same.
    """
    followed = button.name_title_id
    played = _played(button.actions)
    now = _played(actions)
    if followed is None or played != followed or now is None or now == followed:
        return {}
    old, new = project.get_title(followed), project.get_title(now)
    if old is None or new is None or button.label != old.name:
        return {"name_title_id": None}
    fields: dict[str, Any] = {} if new.name == button.label else {"label": new.name}
    fields["name_title_id"] = new.id
    return fields


def _played(actions: Sequence[Action]) -> str | None:
    """The title that ``actions`` play."""
    return next((action.title_id for action in actions if action.kind in _PLAYS), None)


def buttons_showing_names(
    project: Project, title_ids: Collection[str] | None = None, own: Collection[str] = ()
) -> Iterator[tuple[Menu, Button, Title]]:
    """The buttons of the menus of the disc that play a video (of ``title_ids``, or any) and bear
    its name without following it yet, but for those of ``own`` (identifiers), given a text of
    their own. The pop-up menus are left out: the standard ones are made again from the names.
    """
    titles = {
        title.id: title for title in project.titles if title_ids is None or title.id in title_ids
    }
    for menu in project.menus:
        for button in menu.buttons():
            if button.name_title_id is not None or button.id in own:
                continue
            jump = next((action for action in button.actions if action.kind in _JUMPS), None)
            if jump is None or jump.kind is not ActionKind.JUMP_TITLE:
                continue
            title = titles.get(jump.title_id or "")
            if title is not None and button.label == title.name:
                yield menu, button, title


def link_names(
    project: Project, title_ids: Collection[str] | None = None, own: Collection[str] = ()
) -> None:
    """Makes the buttons of :func:`buttons_showing_names` follow the video that they play."""
    for _menu, button, title in buttons_showing_names(project, title_ids, own):
        button.name_title_id = title.id


def read_names(path: Path) -> list[str]:
    """The names of a list file, one per line, UTF-8 or UTF-16 (or Windows-1252); an empty line
    gives "" (the video keeps its name), the empty lines at the end are left out.
    :class:`NamesError` for a file that cannot be read, is not text, is too large or holds no
    name.
    """
    try:
        with path.open("rb") as stream:
            data = stream.read(NAMES_FILE_LIMIT + 1)
    except OSError as exc:
        raise NamesError(
            tr("Liste de noms illisible : {path}\n{error}").format(path=path, error=exc)
        ) from exc
    if len(data) > NAMES_FILE_LIMIT:
        raise NamesError(
            tr("Liste de noms trop grosse (plus de 64 Kio) : {path}").format(path=path)
        )
    text = decode_text(data)
    if "\x00" in text or text.lstrip().startswith("{\\rtf"):  # rich text, not a list of names
        raise NamesError(tr("Ce n'est pas un fichier texte : {path}").format(path=path))
    names = [_cleaned(line) for line in text.splitlines()]
    while names and not names[-1]:
        names.pop()
    if not names:
        raise NamesError(tr("La liste ne contient aucun nom : {path}").format(path=path))
    return names


def _cleaned(line: str) -> str:
    """``line`` without control characters and surrounding spaces, cut to :data:`NAME_LIMIT`."""
    text = "".join(" " if unicodedata.category(char) == "Cc" else char for char in line).strip()
    return text[:NAME_LIMIT].rstrip()


def planned_names(project: Project, names: Sequence[str]) -> list[tuple[Title, str]]:
    """The titles that the list renames, in the order of the videos, with their new name."""
    return [
        (title, name)
        for title, name in zip(project.titles, names, strict=False)
        if name and name != title.name
    ]


def names_beyond(project: Project, names: Sequence[str]) -> int:
    """How many names of the list are beyond the videos of ``project``: its empty lines are none."""
    return sum(1 for name in names[len(project.titles) :] if name)


def apply_names(project: Project, names: Sequence[str], own: Collection[str] = ()) -> int:
    """Renames the videos of ``project`` after the list, with the texts that show their names (the
    buttons that bore the old name follow from now on, but for those of ``own``, given a text of
    their own); the standard pop-up menus are made again. Returns how many videos were renamed.
    """
    planned = planned_names(project, names)
    if planned:
        with popups_follow(project):
            link_names(project, {title.id for title, _name in planned}, own)
            for title, name in planned:
                rename_title(project, title, name)
    return len(planned)
