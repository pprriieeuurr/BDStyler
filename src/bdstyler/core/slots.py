"""Video slots: titles that wait for their video, with the menus already wired to them.

A template (:mod:`bdstyler.core.templates`) gives a project whose buttons already lead to titles
that have no video yet (``Title.source_path`` is ``None``, and there is no slideshow): these titles
are the *slots*. The user only brings the videos: they fill the free slots in order, or one slot at
a time, and the buttons, menus and navigation stay as they are. What a template leaves unused can
be removed in one go, buttons included. Whoever composes a template adds slots of their own
(:func:`new_slot`).

Everything here works on the model alone (no Qt): ``gui/operations.py`` turns it into undoable
commands.
"""

from __future__ import annotations

import copy
import re
import unicodedata
from collections import deque
from collections.abc import Collection, Iterator, Mapping, Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

from bdstyler.core.chapter_series import SeriesRemoval, apply_series_removal, plan_series_removal
from bdstyler.core.media_import import (
    Analysis,
    audio_tracks_for,
    chapters_for,
    subtitle_tracks_for,
)
from bdstyler.core.page_edit import PageEdit
from bdstyler.core.standard_popup import standard_titles
from bdstyler.i18n import tr
from bdstyler.models import Action, ActionKind, Button, Chapter, Menu, Project, Title

__all__ = [
    "SlotRemoval",
    "automatic_moments",
    "chapters_needed",
    "empty_slots",
    "even_chapters",
    "is_slot",
    "lists_without",
    "moments_following",
    "natural_order",
    "new_slot",
    "picture_following_actions",
    "plan_slot_removal",
    "set_moments",
    "thumbnail_moments",
    "video_fields",
]

#: Shortest chapter made to match the chapter buttons of a menu.
_MIN_CHAPTER_MS = 1000

#: How far into a chapter the picture of its button is taken: past the black of a first picture.
_PAST_THE_START_MS = 1000

_TITLE_KINDS = (ActionKind.JUMP_TITLE, ActionKind.PLAY_CHAPTER)

#: Actions that lead somewhere; the others (a stop, a setting alone) cannot start a disc.
_DESTINATION_KINDS = (*_TITLE_KINDS, ActionKind.JUMP_MENU, ActionKind.PLAY_TITLES)

#: What the order of the names leaves aside: the accents of the Latin and Greek letters (in other
#: scripts a mark makes another letter: "й" is not "и", nor "ガ" "カ"), and the ligatures.
_ACCENTS = re.compile("(?<=[a-z\u0370-\u03ff])[\u0300-\u036f]+")
_LIGATURES = str.maketrans({"œ": "oe", "æ": "ae"})


def is_slot(title: Title) -> bool:
    """True if the title still waits for its video: no video, and no slideshow in its place."""
    return title.source_path is None and title.slideshow is None


def empty_slots(project: Project) -> list[Title]:
    """Titles without a video nor a slideshow, in the order of the project (the order in which
    they fill up).
    """
    return [title for title in project.titles if is_slot(title)]


def new_slot(project: Project) -> Title:
    """A slot ready to add to ``project``: a title that waits for its video, as the templates have.

    It is named after its place in the list of titles, and passes over a number whose name another
    title has already, so that the two can be told apart. No button leads to it yet.
    """
    names = {" ".join(title.name.split()) for title in project.titles}
    number = len(project.titles) + 1
    while (name := tr("Vidéo {number}").format(number=number)) in names:
        number += 1
    return Title(name=name)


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
    the titles and of the menus, disc startup.
    """
    yield project.first_play
    for title in project.titles:
        yield title.end_action
    for menu in project.menus:
        if menu.end_action is not None:
            yield menu.end_action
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


def spread_chapters(project: Project, title_id: str, duration_ms: int) -> list[Chapter]:
    """Chapters spread over a video that has none, as many as the menus ask of it (a chapter menu
    of a template); none if they ask for one at most, or if the video is too short for them (a
    second each at least).
    """
    needed = chapters_needed(project, title_id)
    if needed > 1 and duration_ms >= needed * _MIN_CHAPTER_MS:
        return even_chapters(duration_ms, needed)
    return []


def video_fields(
    project: Project,
    title: Title,
    analysis: Analysis,
    chapters: Sequence[Chapter] | None = None,
) -> dict[str, Any]:
    """Fields to set on ``title`` so that it plays the video analyzed in ``analysis``.

    The title keeps its name, its end of playback and the buttons that lead to it. Its tracks
    are those of the new video (the subtitle files added by hand stay, after them). Its
    chapters are those of the video, otherwise the ones it already had (within the new
    duration). A slideshow gives way to the video, its chapters, which followed its photos,
    with it. If it then has none while the menus lead to several of its chapters (a chapter
    menu of a template), that many chapters are spread evenly over the video, so that every
    chapter button works. The real chapters of a video are never replaced: if there are fewer
    than buttons, the validation points at the buttons left over. ``chapters``, when given, are
    the chapters of the video instead of all of that.
    """
    files = [track for track in title.subtitle_tracks if track.is_file]
    fields: dict[str, Any] = {"source_path": analysis.path, "media": analysis.info}
    own_chapters = title.sorted_chapters()
    if title.slideshow is not None:
        fields["slideshow"] = None
        own_chapters = []
    info = analysis.info
    if info is None:  # failed analysis: the streams of the file are unknown
        fields["audio_tracks"] = []
        fields["subtitle_tracks"] = files
        if title.slideshow is not None:
            fields["chapters"] = []
        return fields
    fields["audio_tracks"] = audio_tracks_for(info)
    fresh = subtitle_tracks_for(info)
    if any(track.default for track in files):
        for track in fresh:
            track.default = False  # at most one track at startup: the one already chosen
    fields["subtitle_tracks"] = fresh + files
    if chapters is not None:
        fields["chapters"] = list(chapters)
        return fields
    duration = info.duration_ms
    chapters = chapters_for(info) or [
        chapter for chapter in own_chapters if not duration or chapter.time_ms < duration
    ]
    fields["chapters"] = chapters or spread_chapters(project, title.id, duration)
    return fields


def thumbnail_moments(
    project: Project, title: Title, fields: Mapping[str, Any]
) -> list[tuple[str, str, int]]:
    """Where the buttons that show the video of ``title`` take their picture once it plays the
    video of ``fields`` (:func:`video_fields`): (menu, button, time).

    The first picture of a video is often black, so a button that nobody gave a moment takes it
    elsewhere (:func:`automatic_moments`). Nobody gave one to a button at 0 of a video whose
    duration is not known (a slot, a video that could not be analyzed), nor, when a video takes
    the place of another, to a button still at the moment that was made for the other one. The
    other moments stay. A video whose duration is not known takes back the moments made for the
    other one, which the next video then gives again.
    """
    info = fields.get("media")
    before = automatic_moments(project, title)
    if info is None or not info.duration_ms:
        return [
            (menu.id, button.id, 0)
            for menu in project.menus
            for button in menu.buttons()
            if button.thumbnail_time_ms
            and button.thumbnail_time_ms == before.get((menu.id, button.id))
        ]
    unknown = not title.duration_ms
    after = _moments(project, title.id, fields.get("chapters", []), info.duration_ms)
    found: list[tuple[str, str, int]] = []
    for menu in project.menus:
        for button in menu.buttons():
            key = (menu.id, button.id)
            if key not in after:
                continue
            now = button.thumbnail_time_ms
            automatic = (now == 0 and unknown) or (now != 0 and now == before.get(key))
            automatic = automatic or now >= info.duration_ms  # past the end of the new video
            if automatic and now != after[key]:
                found.append((*key, after[key]))
    return found


def moments_following(
    project: Project, title: Title, fields: Mapping[str, Any]
) -> list[tuple[str, str, int]]:
    """Where the buttons that show the video of ``title`` take their picture once it has the
    ``fields`` given (its chapters changed, its video analyzed again, its slideshow changed):
    (menu, button, time).

    Those still at the moment made for what it has now follow to the one made for what it will
    have, as do those past the end of a video that became shorter, and those at 0 of a video
    whose duration was not known; the moments that were chosen stay.
    """
    duration = _duration_with(title, fields)
    if not duration:
        return []
    known = bool(title.duration_ms)
    before = automatic_moments(project, title)
    after = _moments(project, title.id, fields.get("chapters", title.chapters), duration)
    found: list[tuple[str, str, int]] = []
    for menu in project.menus:
        for button in menu.buttons():
            key = (menu.id, button.id)
            if key not in after:
                continue
            now = button.thumbnail_time_ms
            automatic = now == before.get(key) or (now == 0 and not known)
            if (automatic or now >= duration) and now != after[key]:
                found.append((*key, after[key]))
    return found


def _duration_with(title: Title, fields: Mapping[str, Any]) -> int | None:
    """:attr:`~bdstyler.models.Title.duration_ms` of ``title`` once it has ``fields``."""
    show = fields.get("slideshow", title.slideshow)
    if show is not None:
        return show.duration_ms or None
    media = fields.get("media", title.media)
    return media.duration_ms if media is not None else None


def automatic_moments(project: Project, title: Title) -> dict[tuple[str, str], int]:
    """The moment that each button showing the video of ``title`` takes when nobody gives it one:
    a little after the start of the chapter that it plays, otherwise a tenth of the way through
    the video, by (menu, button). Nothing for a title without a video of known duration.
    """
    duration = title.duration_ms
    if not duration:
        return {}
    return _moments(project, title.id, title.chapters, duration)


def picture_following_actions(
    project: Project, button: Button, actions: Sequence[Action]
) -> dict[str, Any]:
    """The fields of the video picture of ``button`` that follow its new ``actions``: a picture at
    the moment made for what the button played takes the one made for what it will play, and shows
    the video that it will play if it showed the one that it played, or if the button played none.
    The picture of a video that was deleted gives way to that of the one that the button will
    play. Nothing for a button without a video picture, or whose moment was chosen.
    """
    shown = button.thumbnail_title_id
    if shown is None:
        return {}
    title = project.get_title(shown)
    played, now = _played(button.actions), _played(actions)
    new = project.get_title(now) if now is not None else None
    if title is None:  # the video was deleted: its moment means nothing for another one
        if new is None or played not in (None, shown):
            return {}
        return {"thumbnail_title_id": new.id, "thumbnail_time_ms": _moment_of(actions, new)}
    if button.thumbnail_time_ms != _moment_of(button.actions, title):
        return {}
    fields: dict[str, Any] = {}
    if new is not None and new.id != title.id and played in (None, title.id):
        title = new
        fields["thumbnail_title_id"] = title.id
    time = _moment_of(actions, title)
    if time != button.thumbnail_time_ms:
        fields["thumbnail_time_ms"] = time
    return fields


def _played(actions: Sequence[Action]) -> str | None:
    """The title that ``actions`` play, the first one of a list of titles."""
    return next((played[0] for action in actions if (played := action.played_titles())), None)


def _moment_of(actions: Sequence[Action], title: Title) -> int:
    """The moment of a button of these ``actions`` showing ``title``, when nobody gives it one:
    0 while the duration of its video is not known.
    """
    duration = title.duration_ms
    if not duration:
        return 0
    return _moment(actions, title.id, title.chapters, duration)


def _moment(
    actions: Sequence[Action], title_id: str, chapters: Sequence[Chapter], duration: int
) -> int:
    """:func:`_moment_of` a video of this duration and these chapters."""
    starts = sorted(chapter.time_ms for chapter in chapters)
    number = next(
        (
            action.chapter_number
            for action in actions
            if action.kind is ActionKind.PLAY_CHAPTER and action.title_id == title_id
        ),
        0,
    )
    if 1 <= number <= len(starts):
        start, end = starts[number - 1], starts[number] if number < len(starts) else duration
        return start + max(0, min(_PAST_THE_START_MS, (end - start) // 2))
    return duration // 10


def _moments(
    project: Project, title_id: str, chapters: Sequence[Chapter], duration: int
) -> dict[tuple[str, str], int]:
    """:func:`automatic_moments` of a video of this duration and these chapters."""
    return {
        (menu.id, button.id): _moment(button.actions, title_id, chapters, duration)
        for menu in project.menus
        for button in menu.buttons()
        if button.thumbnail_title_id == title_id
    }


def set_moments(project: Project, moments: Sequence[tuple[str, str, int]]) -> None:
    """Sets on the buttons the moments of :func:`thumbnail_moments`."""
    for menu_id, button_id, time in moments:
        menu = project.get_menu(menu_id)
        button = menu.get_button(button_id) if menu is not None else None
        if button is not None:
            button.thumbnail_time_ms = time


@dataclass(slots=True)
class SlotRemoval:
    """What removing the empty slots changes; see :func:`plan_slot_removal`."""

    #: Titles without a video, to remove.
    titles: list[str] = field(default_factory=list)
    #: Buttons that lead to one of them, or to a menu of ``menus``, to remove, by menu.
    buttons: dict[str, list[str]] = field(default_factory=dict)
    #: Menus to remove: the pages of videos, or of chapters, that have none left and keep nothing
    #: but buttons to other menus, unless something would be out of reach without them, or a menu
    #: left without any button; with ``relink_series``, also a menu whose every button led to the
    #: pages of a series that go.
    menus: list[str] = field(default_factory=list)
    #: New actions of the buttons kept that showed a removed menu, by (menu, button): the main menu
    #: takes its place where the button also chooses a sound or subtitle track, and nothing does
    #: where a disc never showed it, the button jumping somewhere else first. A menu that cannot go
    #: and whose every button led to the pages of a series that go gets another destination.
    actions: dict[tuple[str, str], list[Action]] = field(default_factory=dict)
    #: Buttons kept whose video thumbnail came from one of them: (menu, button).
    thumbnails: list[tuple[str, str]] = field(default_factory=list)
    #: New end of playback of the titles kept that went on to a removed title.
    end_actions: dict[str, Action] = field(default_factory=dict)
    #: New end of the menus kept whose end led to a removed title or menu; ``None``: the menu
    #: no longer ends (what it led to is now the menu itself).
    menu_end_actions: dict[str, Action | None] = field(default_factory=dict)
    #: New startup of the disc if it started a removed title, otherwise ``None``.
    first_play: Action | None = None
    #: How many buttons led to one of ``titles``, those on a removed menu included.
    led_count: int = 0
    #: With ``relink_series``, the changes of the chapter pages of a series that stay, which
    #: join the titles before and after the pages that go (made before everything else).
    relinks: list[PageEdit] = field(default_factory=list)
    #: The new main menu if the main one was a page of a series that goes, otherwise ``None``.
    top_menu_id: str | None = None
    #: With it, what followed that page and for how long it was shown, for the new main menu (see
    #: :attr:`~bdstyler.core.chapter_series.SeriesRemoval.top_menu_end`); made with ``relinks``.
    top_menu_end: tuple[Action, int | None] | None = None

    @property
    def button_count(self) -> int:
        return sum(len(ids) for ids in self.buttons.values())


def _leads_to(button: Button, removed: set[str]) -> bool:
    """Whether ``button`` goes with the titles ``removed``: it plays them, and nothing else
    (a button that plays several titles stays while one of them does).
    """
    return any(action.leads_only_to(removed) for action in button.actions)


def _without_titles(actions: Sequence[Action], removed: Collection[str]) -> list[Action]:
    """``actions`` with the titles ``removed`` taken out of the lists of titles that they play;
    a list of removed titles only stays as it is, and leads nowhere, as the jump to one of them.
    """
    changed = []
    for action in actions:
        if action.kind is ActionKind.PLAY_TITLES and not action.leads_only_to(removed):
            left = [title_id for title_id in action.title_ids if title_id not in removed]
            action = replace(action, title_ids=left)
        changed.append(action)
    return changed


def lists_without(
    project: Project, removed: Collection[str]
) -> dict[tuple[str, str], list[Action]]:
    """New actions of the buttons, those of the pop-up menus too, whose lists of titles to play
    in turn lose the titles ``removed``, by (menu, button): for when these titles are removed.
    """
    found: dict[tuple[str, str], list[Action]] = {}
    for menu in project.every_menu():
        for button in menu.buttons():
            actions = _without_titles(button.actions, removed)
            if actions != button.actions:
                found[menu.id, button.id] = actions
    return found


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


def plan_slot_removal(project: Project, *, relink_series: bool = False) -> SlotRemoval:
    """Removal of the empty slots, the buttons that lead to them, and what referred to them.

    With ``relink_series``, the chapter pages of an empty slot that are part of a series
    (:mod:`bdstyler.core.chapter_series`) go too, unless a button of the user's is on one, and
    the pages around them are joined (the desktop application and the command line ask for it).
    """
    removal = SlotRemoval(titles=[title.id for title in empty_slots(project)])
    removed = set(removal.titles)
    if not removed:
        return removal
    series = plan_series_removal(project, removed) if relink_series else SeriesRemoval()
    joined = _with_the_series_joined(project, series)
    # the pop-up menu of a title goes with it; the standard ones are made again
    standard = standard_titles(project)  # by title; the language is not needed here
    popups = [
        t.popup
        for t in project.titles
        if t.popup is not None and t.id not in removed and t.id not in standard
    ]
    for menu in [*project.menus, *popups]:
        gone = [button.id for button in menu.buttons() if _leads_to(button, removed)]
        if gone:
            removal.buttons[menu.id] = gone
            removal.led_count += len(gone)
        removal.thumbnails += [
            (menu.id, button.id)
            for button in menu.buttons()
            if button.id not in gone and button.thumbnail_title_id in removed
        ]
    removal.menus, removal.actions = _emptied_menus(
        joined, removal.buttons, popups, removed, forced=set(series.pages), kept=set(series.kept)
    )
    removal.relinks = list(series.edits)
    removal.top_menu_id = series.top_menu_id
    removal.top_menu_end = series.top_menu_end
    emptied = set(removal.menus)
    for menu in [*joined.menus, *popups]:
        out = set(removal.buttons.get(menu.id, ()))
        for button in menu.buttons():
            if menu.id in emptied or button.id in out:
                continue
            key = (menu.id, button.id)
            actions = removal.actions.get(key, button.actions)
            if (left := _without_titles(actions, removed)) != actions:
                removal.actions[key] = left
    removal.thumbnails = [
        (menu_id, button_id)
        for menu_id, button_id in removal.thumbnails
        if menu_id not in emptied and button_id not in removal.buttons.get(menu_id, ())
    ]
    for title in project.titles:
        if title.id not in removed:
            action = _leaving(_skipping(project, title.end_action, removed), emptied)
            if action != title.end_action:
                removal.end_actions[title.id] = action
    main = project.main_menu()
    main_id = removal.top_menu_id or (main.id if main is not None else None)
    for menu in joined.menus:
        if menu.id in emptied or menu.end_action is None:
            continue
        ending = _leaving(_skipping(project, menu.end_action, removed), emptied)
        if ending != menu.end_action:
            itself = ending.kind is ActionKind.JUMP_MENU and (ending.menu_id or main_id) == menu.id
            removal.menu_end_actions[menu.id] = None if itself else ending
    first_play = _leaving(_skipping(project, project.first_play, removed), emptied)
    if first_play != project.first_play:
        if first_play.kind not in _DESTINATION_KINDS:
            # The plan makes a stop of it and bdmvkit writes a jump to the first title for a
            # stop: the main menu instead, as for a loop of removed titles.
            first_play = _start_that_goes_somewhere(project, removed, first_play)
        removal.first_play = first_play
    if len(emptied) == len(project.menus) and first_play.kind is ActionKind.JUMP_MENU:
        # no menu is left (the pages of a series were the only ones): play a title that stays
        stays = next((title.id for title in project.titles if title.id not in removed), None)
        if stays is not None:
            removal.first_play = Action(kind=ActionKind.JUMP_TITLE, title_id=stays)
    return removal


def _with_the_series_joined(project: Project, series: SeriesRemoval) -> Project:
    """The project as it is once the pages of the series that stay are joined around those that
    go, on which what goes with them is then planned; the project itself where nothing does.
    """
    if not series.pages:
        return project
    copied = copy.deepcopy(project)
    joined = SeriesRemoval(
        edits=series.edits, top_menu_id=series.top_menu_id, top_menu_end=series.top_menu_end
    )
    apply_series_removal(copied, joined)
    return copied


def _emptied_menus(
    project: Project,
    buttons: dict[str, list[str]],
    popups: Sequence[Menu],
    removed: set[str],
    *,
    forced: set[str],
    kept: set[str],
) -> tuple[list[str], dict[tuple[str, str], list[Action]]]:
    """The menus to remove: the pages that lost the buttons of videos of their own and keep nothing
    but buttons to other menus, the main menu aside, unless they are needed (:func:`_needed`). The
    pages of a series that go whatever happens are ``forced``, those of a series that hold a
    button of the user's and stay ``kept``. A menu that would be left without a button, all of
    them leading to pages that go, goes too; the main menu and the pages of ``kept`` stay, and
    their buttons lead elsewhere (:func:`_instead`). The buttons that go with one of the menus are
    added to ``buttons``, and those of these menus are taken out of it: they go whole. Returns also
    the new actions of the other buttons that showed one of them, by (menu, button).
    """
    main = project.main_menu()
    going = {
        menu.id
        for menu in project.menus
        if menu is not main
        and menu.id in buttons
        and menu.id not in kept
        and all(_only_shows_a_menu(b) for b in menu.buttons() if b.id not in buttons[menu.id])
    } | forced
    while needed := _needed(project, buttons, removed, going) - forced:
        going -= needed
    # A disc refuses a menu without a button, and the pages of ``forced`` cannot be kept for it.
    # (Without them, no menu is left so: _needed keeps what one would be shown.)
    held = kept | ({main.id} if main is not None else set())
    while stranded := {
        menu.id
        for menu in project.menus
        if menu.id not in going and menu.id not in held and _stranded(menu, buttons, going)
    }:
        going |= stranded
    changed: dict[tuple[str, str], list[Action]] = {}
    for menu in [*project.menus, *popups]:
        if menu.id in going:
            continue
        holding = menu.id in held and _stranded(menu, buttons, going)
        leading: list[str] = []
        for button in menu.buttons():
            if button.id in buttons.get(menu.id, ()):
                continue
            if _goes(button, going):
                if holding:
                    changed[menu.id, button.id] = [_instead(project, menu, removed)]
                else:
                    leading.append(button.id)
            elif any(_shows(button, each) for each in going):
                changed[menu.id, button.id] = _without(button, going)
        if leading:
            buttons.setdefault(menu.id, []).extend(leading)
    for menu_id in going:
        buttons.pop(menu_id, None)
    return [menu.id for menu in project.menus if menu.id in going], changed


def _needed(
    project: Project,
    buttons: Mapping[str, Sequence[str]],
    removed: set[str],
    going: set[str],
) -> set[str]:
    """Those of ``going``, menus about to be removed, that must stay: without them, a menu that is
    kept would lose its last button, which a disc menu needs, or a menu or a video that can be
    reached would no longer be.
    """
    menus = {menu.id: menu for menu in project.menus}
    needed: set[str] = set()
    for menu in project.menus:
        if menu.id in going:
            continue
        if _stranded(menu, buttons, going):
            out = set(buttons.get(menu.id, ()))
            left = [b for b in menu.buttons() if b.visible and b.id not in out]
            jumps = [jump.menu_id for b in left if (jump := _first_jump(b)) is not None]
            shown = {each for each in going if each in jumps}
            # those with a button of their own, if any: a disc refuses a menu without one
            needed |= {
                each
                for each in shown
                if any(
                    b.visible and b.id not in buttons.get(each, ()) for b in menus[each].buttons()
                )
            } or shown
    before = _ways(project, buttons, removed, set())
    after = _ways(project, buttons, removed, going)
    for node in before:
        if node not in after and node not in going:
            step: str | None = node
            while step is not None:
                if step in going:
                    needed.add(step)
                step = before[step]
    return needed


def _stranded(menu: Menu, buttons: Mapping[str, Sequence[str]], going: set[str]) -> bool:
    """Whether every button of ``menu`` that stays would go with the menus of ``going``, leaving it
    without one that shows (those of ``buttons`` go already).
    """
    out = set(buttons.get(menu.id, ()))
    left = [b for b in menu.buttons() if b.visible and b.id not in out]
    return bool(left) and all(_goes(b, going) for b in left)


def _instead(project: Project, menu: Menu, removed: set[str]) -> Action:
    """Where a button of ``menu``, which cannot go, leads instead of to a page that goes: the main
    menu, and for the main menu itself the first video that is kept, where there is one.
    """
    if menu is project.main_menu():
        for title in project.titles:
            if title.id not in removed:
                return Action(kind=ActionKind.JUMP_TITLE, title_id=title.id)
    return Action(kind=ActionKind.JUMP_MENU)


def _ways(
    project: Project,
    buttons: Mapping[str, Sequence[str]],
    removed: set[str],
    without: set[str],
) -> dict[str, str | None]:
    """Each menu and each video reached once the buttons of ``buttons``, the videos of
    ``removed`` and the menus of ``without`` are gone, with the one that it is first reached from
    (``None``: the disc starts there, or it is the main menu). Through the buttons that show, as a
    disc presses them (their first jump), the ends of the menus and of the videos reached and
    their pop-up menus: those made by BDStyler are made again, and lead at least where they lead
    now.
    """
    main = project.main_menu()
    main_id = main.id if main is not None else None
    menus = {menu.id: menu for menu in project.menus}
    titles = {title.id: title for title in project.titles if title.id not in removed}

    def destinations(action: Action) -> tuple[str | None, ...]:
        if action.kind is ActionKind.JUMP_MENU:
            return (action.menu_id or main_id,)
        return action.played_titles()

    def pressed(menu: Menu) -> list[Action]:
        out = set(buttons.get(menu.id, ()))
        jumps = (_first_jump(b) for b in menu.buttons() if b.visible and b.id not in out)
        return [jump for jump in jumps if jump is not None]

    found: dict[str, str | None] = {}
    starts = destinations(_skipping(project, project.first_play, removed))
    todo: deque[tuple[str | None, str | None]] = deque(
        [(main_id, None), *((start, None) for start in starts)]
    )
    while todo:
        node, source = todo.popleft()
        if node is None or node in found or node in without:
            continue
        if node in menus:
            actions = pressed(menus[node])
            if (ending := project.end_of_menu(menus[node])) is not None:
                actions.append(_skipping(project, ending, removed))
        elif node in titles:
            title = titles[node]
            actions = [_skipping(project, title.end_action, removed)]
            if title.popup is not None:
                actions += pressed(title.popup)
        else:
            continue
        found[node] = source
        todo.extend((each, node) for action in actions for each in destinations(action))
    return found


def _only_shows_a_menu(button: Button) -> bool:
    return bool(button.actions) and all(a.kind is ActionKind.JUMP_MENU for a in button.actions)


def _first_jump(button: Button) -> Action | None:
    """The jump that a disc makes when ``button`` is pressed: it keeps the first one only, which
    may be to resume the movie that was left.
    """
    kinds = (*_DESTINATION_KINDS, ActionKind.RESUME)
    return next((a for a in button.actions if a.kind in kinds), None)


def _goes(button: Button, going: set[str]) -> bool:
    """Whether ``button`` goes with the menus of ``going``: a disc would show one of them, and
    nothing of the button would be left, its sound or subtitle choice being what it keeps.
    """
    jump = _first_jump(button)
    return (
        jump is not None
        and jump.kind is ActionKind.JUMP_MENU
        and jump.menu_id in going
        and not any(
            a.kind in (ActionKind.SET_AUDIO, ActionKind.SET_SUBTITLE) for a in button.actions
        )
    )


def _without(button: Button, going: set[str]) -> list[Action]:
    """The actions of ``button`` once the menus of ``going`` are removed: the main menu takes the
    place of the one that a disc would show; the others, which a disc ignores, are left out.
    """
    jump = _first_jump(button)
    actions: list[Action] = []
    for action in button.actions:
        if action.kind is ActionKind.JUMP_MENU and action.menu_id in going:
            if action is jump:
                actions.append(Action(kind=ActionKind.JUMP_MENU))
        else:
            actions.append(copy.deepcopy(action))
    return actions


def _shows(button: Button, menu_id: str) -> bool:
    return any(a.kind is ActionKind.JUMP_MENU and a.menu_id == menu_id for a in button.actions)


def _leaving(action: Action, emptied: set[str]) -> Action:
    """``action``, or the main menu if it shows a menu that goes."""
    if action.kind is ActionKind.JUMP_MENU and action.menu_id in emptied:
        return Action(kind=ActionKind.JUMP_MENU)
    return action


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
