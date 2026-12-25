"""Video slots: titles that wait for their video, with the menus already wired to them.

A template (:mod:`bdstyler.core.templates`) gives a project whose buttons already lead to titles
that have no video yet (``Title.source_path`` is ``None``): these titles are the *slots*. The
user only brings the videos: they fill the free slots in order, or one slot at a time, and the
buttons, menus and navigation stay as they are. What a template leaves unused can be removed in
one go, buttons included.

Everything here works on the model alone (no Qt): ``gui/operations.py`` turns it into undoable
commands.
"""

from __future__ import annotations

import copy
import re
import unicodedata
from collections.abc import Iterator, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from bdstyler.core.media_import import (
    Analysis,
    audio_tracks_for,
    chapters_for,
    subtitle_tracks_for,
)
from bdstyler.i18n import tr
from bdstyler.models import Action, ActionKind, Button, Chapter, Project, Title

__all__ = [
    "SlotRemoval",
    "chapters_needed",
    "empty_slots",
    "even_chapters",
    "is_slot",
    "natural_order",
    "plan_slot_removal",
    "video_fields",
]

#: Shortest chapter made to match the chapter buttons of a menu.
_MIN_CHAPTER_MS = 1000

_TITLE_KINDS = (ActionKind.JUMP_TITLE, ActionKind.PLAY_CHAPTER)

#: Actions that lead somewhere; the others (a stop, a setting alone) cannot start a disc.
_DESTINATION_KINDS = (*_TITLE_KINDS, ActionKind.JUMP_MENU)

#: What the order of the names leaves aside: the accents of the Latin and Greek letters (in other
#: scripts a mark makes another letter: "й" is not "и", nor "ガ" "カ"), and the ligatures.
_ACCENTS = re.compile("(?<=[a-z\u0370-\u03ff])[\u0300-\u036f]+")
_LIGATURES = str.maketrans({"œ": "oe", "æ": "ae"})


def is_slot(title: Title) -> bool:
    """True if the title still waits for its video."""
    return title.source_path is None


def empty_slots(project: Project) -> list[Title]:
    """Titles without a video, in the order of the project (the order in which they fill up)."""
    return [title for title in project.titles if is_slot(title)]


def natural_order(paths: Sequence[Path]) -> list[Path]:
    """Paths sorted by name, numbers by value and accents aside: "Episode 2" before "Episode 10",
    "Été" before "Zoo".
    """

    def key(path: Path) -> tuple[list[tuple[int, int | str]], str]:
        apart = unicodedata.normalize("NFD", path.name.casefold()).translate(_LIGATURES)
        apart = apart.replace("n\u0303", "n~")  # "ñ" is a letter, between "n" and "o"
        plain = unicodedata.normalize("NFC", _ACCENTS.sub("", apart))
        parts: list[tuple[int, int | str]] = [
            (0, int(part)) if part.isdecimal() else (1, part)
            for part in re.split(r"(\d+)", plain)
            if part
        ]
        return parts, path.name  # "Ete" and "Été": the same order, whichever is given first

    return sorted(paths, key=key)


def _actions(project: Project) -> Iterator[Action]:
    """Every navigation action of the project: buttons (those of the pop-up menus too), end of
    the titles, disc startup.
    """
    yield project.first_play
    for title in project.titles:
        yield title.end_action
    for menu in project.every_menu():
        for button in menu.buttons():
            yield from button.actions


def chapters_needed(project: Project, title_id: str) -> int:
    """Highest chapter number that an action of the project asks of this title (0: none)."""
    return max(
        (
            action.chapter_number
            for action in _actions(project)
            if action.kind is ActionKind.PLAY_CHAPTER and action.title_id == title_id
        ),
        default=0,
    )


def even_chapters(duration_ms: int, count: int) -> list[Chapter]:
    """``count`` chapters spread evenly over the video, the first one at 0."""
    return [
        Chapter(
            time_ms=round(number * duration_ms / count),
            name=tr("Chapitre {number}").format(number=number + 1),
        )
        for number in range(count)
    ]


def video_fields(project: Project, title: Title, analysis: Analysis) -> dict[str, Any]:
    """Fields to set on ``title`` so that it plays the video analyzed in ``analysis``.

    The title keeps its name, its end of playback and the buttons that lead to it. Its tracks
    are those of the new video (the subtitle files added by hand stay, after them). Its
    chapters are those of the video, otherwise the ones it already had (within the new
    duration). If it then has none while the menus lead to several of its chapters (a chapter
    menu of a template), that many chapters are spread evenly over the video, so that every
    chapter button works. The real chapters of a video are never replaced: if there are fewer
    than buttons, the validation points at the buttons left over.
    """
    files = [track for track in title.subtitle_tracks if track.is_file]
    fields: dict[str, Any] = {"source_path": analysis.path, "media": analysis.info}
    info = analysis.info
    if info is None:  # failed analysis: the streams of the file are unknown
        fields["audio_tracks"] = []
        fields["subtitle_tracks"] = files
        return fields
    fields["audio_tracks"] = audio_tracks_for(info)
    fresh = subtitle_tracks_for(info)
    if any(track.default for track in files):
        for track in fresh:
            track.default = False  # at most one track at startup: the one already chosen
    fields["subtitle_tracks"] = fresh + files
    duration = info.duration_ms
    chapters = chapters_for(info) or [
        chapter for chapter in title.sorted_chapters() if not duration or chapter.time_ms < duration
    ]
    needed = chapters_needed(project, title.id)
    if not chapters and needed > 1 and duration >= needed * _MIN_CHAPTER_MS:
        chapters = even_chapters(duration, needed)
    fields["chapters"] = chapters
    return fields


@dataclass(slots=True)
class SlotRemoval:
    """What removing the empty slots changes; see :func:`plan_slot_removal`."""

    #: Titles without a video, to remove.
    titles: list[str] = field(default_factory=list)
    #: Buttons that lead to one of them, to remove, by menu.
    buttons: dict[str, list[str]] = field(default_factory=dict)
    #: Buttons kept whose video thumbnail came from one of them: (menu, button).
    thumbnails: list[tuple[str, str]] = field(default_factory=list)
    #: New end of playback of the titles kept that went on to a removed title.
    end_actions: dict[str, Action] = field(default_factory=dict)
    #: New startup of the disc if it started a removed title, otherwise ``None``.
    first_play: Action | None = None

    @property
    def button_count(self) -> int:
        return sum(len(ids) for ids in self.buttons.values())


def _leads_to(button: Button, removed: set[str]) -> bool:
    return any(
        action.kind in _TITLE_KINDS and action.title_id in removed for action in button.actions
    )


def _skipping(project: Project, action: Action, removed: set[str]) -> Action:
    """``action``, or what it becomes once the removed titles are skipped: the end of playback
    of a removed title takes its place (a chain of episodes goes on with the next one kept),
    and the main menu if the chain loops on removed titles.
    """
    seen: set[str] = set()
    while action.kind in _TITLE_KINDS and action.title_id in removed:
        if action.title_id in seen:
            return Action(kind=ActionKind.JUMP_MENU)
        seen.add(action.title_id)
        title = project.get_title(action.title_id)
        assert title is not None
        action = title.end_action
    return copy.deepcopy(action)


def plan_slot_removal(project: Project) -> SlotRemoval:
    """Removal of the empty slots, the buttons that lead to them, and what referred to them."""
    removal = SlotRemoval(titles=[title.id for title in empty_slots(project)])
    removed = set(removal.titles)
    if not removed:
        return removal
    # the pop-up menu of a title goes with it
    popups = [t.popup for t in project.titles if t.popup is not None and t.id not in removed]
    for menu in [*project.menus, *popups]:
        gone = [button.id for button in menu.buttons() if _leads_to(button, removed)]
        if gone:
            removal.buttons[menu.id] = gone
        removal.thumbnails += [
            (menu.id, button.id)
            for button in menu.buttons()
            if button.id not in gone and button.thumbnail_title_id in removed
        ]
    for title in project.titles:
        if title.id not in removed:
            action = _skipping(project, title.end_action, removed)
            if action != title.end_action:
                removal.end_actions[title.id] = action
    first_play = _skipping(project, project.first_play, removed)
    if first_play != project.first_play:
        if first_play.kind not in _DESTINATION_KINDS:
            # The plan makes a stop of it and bdmvkit writes a jump to the first title for a
            # stop: the main menu instead, as for a loop of removed titles.
            first_play = _start_that_goes_somewhere(project, removed, first_play)
        removal.first_play = first_play
    return removal


def _start_that_goes_somewhere(project: Project, removed: set[str], start: Action) -> Action:
    """What starts a disc whose start led nowhere: its main menu; where it has none (the check of
    the project refuses a jump to a menu that does not exist), the first title that is kept; where
    nothing is kept either, ``start`` as it was."""
    if project.main_menu() is not None:
        return Action(kind=ActionKind.JUMP_MENU)
    for title in project.titles:
        if title.id not in removed:
            return Action(kind=ActionKind.JUMP_TITLE, title_id=title.id)
    return start
