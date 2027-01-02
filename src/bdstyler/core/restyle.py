"""Applying a template to a project that exists: its videos take the places of the template, and
the menus of the disc become those of the template.

What stays: the name of the project, the settings of the disc, the videos with their tracks,
chapters and encoding choices, the pop-up menus that were edited by hand, what follows the main
menu once it has been shown for its length, and, if the person wants them, the title and the music
of the main menu. What goes: every menu of the disc, with its background, texts, pictures, buttons,
music and end. The standard pop-up menus are made again, in the
colors of the template and in the language that they are in, keeping the outline and the shadow of
their labels.

The videos take the places in the order that the person chooses, which is that of the project by
default. A video beyond the places of the template stays on the disc without a button (but for
"play all" buttons, which it joins); a place that no video takes is removed, with its buttons, as by
"Remove the empty slots", unless the person keeps it. The chapter pages that BDStyler generated for
a video are made again, in the style of the template, where the template has a chapter menu for that
video; elsewhere they are left out, and the result says so. It also says what the template adds to
the videos that had none (a pop-up menu, chapters spread over them), and a title of the main menu
that is kept shrinks until the box of the template's title shows it whole, but stays in the largest
letters of its menu.

No Qt here: the window computes what applying a template does (:func:`restyle`), shows it, then
makes the project like the result with its undo commands.
"""

from __future__ import annotations

import copy
import re
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass, replace
from functools import partial
from pathlib import Path

from bdstyler.core.chapter_menu_update import apply_update, plan_update
from bdstyler.core.chapter_menus import (
    MIN_CHAPTERS,
    ChapterMenuOptions,
    TextMeasure,
    chapter_pages,
    estimated_width,
    heading_text,
    page_name,
    page_parts,
    refusal,
)
from bdstyler.core.chapter_series import carried_length
from bdstyler.core.label_placement import Placement
from bdstyler.core.quick_disc import navigate_again, remove_empty_slots, remove_missing_chapters
from bdstyler.core.slots import automatic_moments, is_slot, set_moments, spread_chapters
from bdstyler.core.standard_popup import keep_label_effects, standard_popup, standard_titles
from bdstyler.core.title_names import show_current_names
from bdstyler.i18n import current_language, in_language, tr
from bdstyler.models import (
    Action,
    ActionKind,
    Button,
    FontStyle,
    Menu,
    Project,
    Role,
    TextElement,
    Title,
    button_role,
)
from bdstyler.models.base import new_id
from bdstyler.models.chapter_pages import pages_of, reading_order

__all__ = ["Place", "Restyle", "RestyleChoices", "TextFit", "restyle", "videos_of"]

#: Whether the renderer that draws a text shows it whole in its box.
TextFit = Callable[[TextElement], bool]

#: The actions that play a video.
_PLAYS = (ActionKind.JUMP_TITLE, ActionKind.PLAY_CHAPTER, ActionKind.PLAY_TITLES)
#: How far the letters of a title that is kept shrink so that the box of the template's title
#: shows it whole: to this share of their size.
_HEADING_FLOOR = 0.5
#: How many sizes, from the smallest that such a title can take up, are tried before saying that
#: its box cuts it.
_SIZES_TRIED_FROM_THE_FLOOR = 4
#: What a line of a text takes of the height of its box, in sizes of its letters, at most,
#: where no renderer says.
_LINE_HEIGHT = 1.25
#: Where a line can break when no renderer says: after a space, or after a hyphen between two
#: letters.
_LINE_BREAK = re.compile(r"(?<=[ \t])(?=[^ \t])|(?<=[^\W\d_]-)(?=[^\W\d_])")


@dataclass(frozen=True, slots=True)
class RestyleChoices:
    """What the person chooses when a template is applied."""

    #: The videos (their ids) in the order in which they take the places; ``None``: that of the
    #: project.
    videos: tuple[str, ...] | None = None
    remove_empty: bool = True  # the places that no video takes go, with their buttons
    keep_heading: bool = True  # the title written on the main menu stays
    keep_music: bool = True  # so does its music


@dataclass(frozen=True, slots=True)
class Place:
    """A video place of the template, and the video that takes it (``None``: none does)."""

    name: str  # as the template calls it: "Film", "Bonus 1"
    video_id: str | None


@dataclass(frozen=True, slots=True)
class Restyle:
    """The project as the template makes it, and what the person should know before."""

    project: Project  # a new one: the ids of the videos are theirs, the menus are new
    places: tuple[Place, ...]  # in the order of the template
    unplaced: tuple[str, ...]  # the videos that the template has no place for
    own_empty: tuple[str, ...]  # the names of the titles of the project that have no video
    menus_replaced: tuple[str, ...]  # the names of the menus that go
    #: The names of the menus that go whose music no new menu has, and whose video background.
    lost_music: tuple[str, ...]
    lost_videos: tuple[str, ...]
    #: The names of the menus that go whose end (``Menu.end_action``) the menu that takes their
    #: place does not have.
    lost_ends: tuple[str, ...]
    remade: tuple[str, ...]  # the videos whose chapter pages were made again
    #: The videos whose chapters the menus no longer give access to, for want of a chapter menu in
    #: the template; ``short``: for want of two chapters.
    lost: tuple[str, ...]
    short: tuple[str, ...]
    #: The videos with more chapters than the menus of the template show: (video, shown, all).
    partial: tuple[tuple[str, int, int], ...]
    #: The videos without chapters that got some, spread over them, for the chapter menu of the
    #: template: (video, how many).
    spread: tuple[tuple[str, int], ...]
    #: The videos without a pop-up menu that the template gives one.
    popups_added: tuple[str, ...]
    #: How many of the places left to fill no button of a menu plays.
    without_button: int
    #: The title of the main menu that can be kept instead of that of the template ("" if none).
    heading: str
    #: Whether the title that is kept is cut: the box of the template's title does not show it
    #: whole even in the smallest letters that it takes.
    heading_cut: bool
    music: bool  # the music of the main menu can be kept


def videos_of(project: Project) -> list[Title]:
    """The titles that have a video (or a slideshow), in the order of the project."""
    return [title for title in project.titles if not is_slot(title)]


def restyle(
    project: Project,
    template: Project,
    choices: RestyleChoices = RestyleChoices(),
    *,
    measure: TextMeasure | None = None,
    fits: TextFit | None = None,
) -> Restyle:
    """What applying ``template``, built at the video format of the disc (with the linked files of
    a template of the user), gives; neither project is changed. ``ValueError`` for a template
    without a video place (the empty project).

    ``measure``: how wide the renderer draws a line; ``fits``: whether it shows a text whole in
    its box. Without them, both are estimated from widths of letters, the lines broken between
    words.
    """
    built = copy.deepcopy(template)
    if not built.titles:
        raise ValueError("a template without a video place cannot be applied")
    _renew_ids(built)
    places_of = list(built.titles)  # the places, as the template has them
    gives_popups = any(place.popup is not None for place in places_of)
    videos = _videos_in_order(project, choices.videos)
    slots = [title for title in project.titles if is_slot(title)]
    remove_empty = choices.remove_empty and bool(videos)  # with none, the menus stay whole
    # The videos first; if the empty places stay, the person's own empty ones keep theirs (their
    # names), ahead of those of the template.
    takers = videos if remove_empty else [*videos, *slots]
    mapping = {place.id: title.id for place, title in zip(places_of, takers, strict=False)}
    _substitute(built, mapping)
    result = copy.deepcopy(project)
    result.titles = _titles(project, built, mapping)
    result.menus = built.menus
    result.top_menu_id = built.top_menu_id
    result.coloring = built.coloring
    result.first_play = _start(project, built, result)
    extras = [video.id for video in videos if video.id not in mapping.values()]
    _play_extras(result, {mapping.get(place.id, place.id) for place in places_of}, extras)
    spread = _spread(result, videos)
    renewed = _same_menus(project, result)
    taken = {mapping[place.id]: place for place in places_of if place.id in mapping}
    remade, lost = _chapter_pages(project, result, videos, taken, measure, renewed)
    _give_moments(result)
    show_current_names(result, [e for menu in result.menus for e in menu.elements])
    _popups(project, result, gives_popups)
    if remove_empty:
        _remove_empty_places(result)
    remove_missing_chapters(result)
    _retarget(result, renewed)  # last: a menu that took the place of one may have gone with a slot
    # on the main menu that the disc is left with: removing the empty places can change it
    heading = _heading_to_keep(project, result)
    heading_cut = False
    if heading is not None and choices.keep_heading:
        shows = fits or partial(_estimated_fits, measure=measure or estimated_width)
        heading_cut = not _write_heading(result, heading, shows)
    music = _music_to_keep(project, result)
    timed = None  # the main menu as the template times what follows it, if the music changes
    if music and choices.keep_music:
        old, new = project.main_menu(), result.main_menu()
        assert old is not None and new is not None
        timed = copy.copy(new)
        new.music, new.clip_duration_ms = copy.deepcopy(old.music), old.clip_duration_ms
    ended = renewed | _same_pages(project, result)  # an end follows its page, not the first one
    kept = _keep_end(project, result, ended)
    new_main = result.main_menu()
    if timed is not None and not kept and new_main is not None and result.end_of_menu(new_main):
        new_main.clip_duration_ms = carried_length(timed, new_main)  # the end of the template
    lost, short = _chapters_lost(project, result, videos, remade, lost)
    ids = {video.id for video in videos}
    places = tuple(
        Place(place.name, taker if (taker := mapping.get(place.id)) in ids else None)
        for place in places_of
    )
    return Restyle(
        project=result,
        places=places,
        unplaced=tuple(extras),
        own_empty=tuple(slot.name for slot in slots),
        menus_replaced=tuple(menu.name for menu in project.menus),
        lost_music=_lost_files(project.menus, result.menus, _music_of),
        lost_videos=_lost_files(project.menus, result.menus, _video_of),
        lost_ends=_lost_ends(project, result, ended),
        remade=tuple(remade),
        lost=tuple(lost),
        short=tuple(short),
        partial=_partial(result, videos, remade),
        spread=tuple(spread),
        popups_added=_popups_added(videos, result),
        without_button=_without_button(result),
        heading=heading.text if heading is not None else "",
        heading_cut=heading_cut,
        music=music,
    )


def _remove_empty_places(result: Project) -> None:
    """The places without a video go, as by "Remove the empty slots", unless every menu would go
    with them: the menus of a template can be the pages of the chapters of one place only.
    """
    trial = copy.deepcopy(result)
    remove_empty_slots(trial, relink_series=True)
    if trial.menus:
        result.titles, result.menus, result.top_menu_id = (
            trial.titles,
            trial.menus,
            trial.top_menu_id,
        )
        result.first_play = trial.first_play


# --------------------------------------------------------------------------- #
# The videos in the places
# --------------------------------------------------------------------------- #
def _videos_in_order(project: Project, order: Sequence[str] | None) -> list[Title]:
    videos = videos_of(project)
    if order is None:
        return videos
    by_id = {video.id: video for video in videos}
    if sorted(order) != sorted(by_id):
        raise ValueError("the order must name each video of the project once")
    return [by_id[video_id] for video_id in order]


def _actions_of(project: Project) -> Iterator[Action]:
    yield project.first_play
    for title in project.titles:
        yield title.end_action
    for menu in project.menus:
        for button in menu.buttons():
            yield from button.actions
        if menu.end_action is not None:
            yield menu.end_action


def _renew_ids(built: Project) -> None:
    """New identifiers for the titles and the menus of the template, followed wherever they are
    named: a template of the user keeps those of the project that it was saved from, which may
    still be there.
    """
    titles = {title.id: new_id() for title in built.titles}
    _substitute(built, titles)
    for title in built.titles:
        title.id = titles[title.id]
    menus = {menu.id: new_id() for menu in built.menus}
    for menu in built.menus:
        menu.id = menus[menu.id]
    for action in _actions_of(built):
        if action.menu_id is not None:
            action.menu_id = menus.get(action.menu_id, action.menu_id)
    if built.top_menu_id is not None:
        built.top_menu_id = menus.get(built.top_menu_id, built.top_menu_id)
    if built.coloring is not None:
        for slot in built.coloring.slots:
            # "id of the menu or of the element:field"
            uses = (use.partition(":") for use in slot.uses)
            slot.uses = [f"{menus.get(owner, owner)}{sep}{field}" for owner, sep, field in uses]


def _substitute(built: Project, mapping: dict[str, str]) -> None:
    """The places of ``mapping`` become the videos that take them, everywhere the menus and the
    navigation of the template name them.
    """
    for action in _actions_of(built):
        if action.title_id is not None:
            action.title_id = mapping.get(action.title_id, action.title_id)
        action.title_ids = [mapping.get(each, each) for each in action.title_ids]
    for menu in built.menus:
        pages = menu.chapter_pages
        if pages is not None:
            pages.title_id = mapping.get(pages.title_id, pages.title_id)
        for element in menu.elements:
            if isinstance(element, (Button, TextElement)) and element.name_title_id is not None:
                element.name_title_id = mapping.get(element.name_title_id, element.name_title_id)
            if isinstance(element, Button) and element.thumbnail_title_id is not None:
                element.thumbnail_title_id = mapping.get(
                    element.thumbnail_title_id, element.thumbnail_title_id
                )


def _titles(project: Project, built: Project, mapping: dict[str, str]) -> list[Title]:
    """The titles of the project, in their order, then the empty places of the template. A video
    that takes a place ends as the place does, unless it went on to another video, or stopped: a
    choice about the videos, which the template does not know.
    """
    taken = {video_id: place for place in built.titles if (video_id := mapping.get(place.id))}
    titles = []
    for title in project.titles:
        title = copy.deepcopy(title)
        place = taken.get(title.id)
        if place is not None and title.end_action.kind is ActionKind.JUMP_MENU:
            title.end_action = copy.deepcopy(place.end_action)
        titles.append(title)
    return titles + [place for place in built.titles if place.id not in mapping]


def _start(project: Project, built: Project, result: Project) -> Action:
    """A disc that starts with a video keeps doing so; else it starts as the template does."""
    played = project.first_play.played_titles()
    if played and all(result.get_title(each) is not None for each in played):
        return copy.deepcopy(project.first_play)
    return copy.deepcopy(built.first_play)


def _play_extras(result: Project, places: set[str], extras: list[str]) -> None:
    """A list of videos to play one after the other that holds every place of the template holds
    the videos beyond them too.
    """
    for menu in result.menus:
        for button in menu.buttons():
            for action in button.actions:
                if action.kind is ActionKind.PLAY_TITLES and places <= set(action.title_ids):
                    action.title_ids += [e for e in extras if e not in action.title_ids]


def _spread(result: Project, videos: Sequence[Title]) -> list[tuple[str, int]]:
    """A video without chapters gets those that the chapter menu of the template asks of it, as
    one that fills a place of a new project does. Returns those that got some: (video, how many).
    """
    spread = []
    for video in videos:
        title = result.get_title(video.id)
        assert title is not None
        if not title.chapters and title.slideshow is None and title.duration_ms:
            title.chapters = spread_chapters(result, title.id, title.duration_ms)
            if title.chapters:
                spread.append((title.id, len(title.chapters)))
    return spread


# --------------------------------------------------------------------------- #
# Chapter pages
# --------------------------------------------------------------------------- #
def _chapter_pages(
    project: Project,
    result: Project,
    videos: Sequence[Title],
    taken: dict[str, Title],
    measure: TextMeasure | None,
    renewed: dict[str, str],
) -> tuple[list[str], list[str]]:
    """The chapter menus of the videos. Pages that the template has (a template of the user) are
    brought up to the chapters of the video, or removed if it has fewer than two; else those that
    the project has are made again where the template has a chapter menu for the same video, in
    its place and its style. Returns the videos whose pages were made again and those whose pages
    go, and adds to ``renewed`` the page that takes the place of each old one.
    ``taken``: by video, the place of the template that it takes.
    """
    remade: list[str] = []
    lost: list[str] = []
    for video in videos:
        old = pages_of(project, video.id)
        if pages_of(result, video.id):
            short = refusal(result, video.id, replacing=True) is not None
            if short:
                _drop_pages(result, video.id)
            else:
                apply_update(result, plan_update(result, video.id, measure=measure))
            pages = reading_order(pages_of(result, video.id))
            if not pages:
                lost.append(video.id)
                continue
            if (place := taken.get(video.id)) is not None:
                _name_pages(pages, place, video, measure)
            if short:  # kept, as the menu of the disc
                continue
        elif not old:
            continue
        else:
            menu = _chapter_menu(result, video.id)
            if menu is None or refusal(result, video.id) is not None:
                lost.append(video.id)
                continue
            options = _options(project, video.id, result, menu)
            pages = chapter_pages(result, video.id, options, measure=measure)
            index = result.menus.index(menu)
            result.menus[index : index + 1] = pages
            renewed[menu.id] = pages[0].id
        if old:
            renewed.update({page.id: pages[0].id for page in old})
            remade.append(video.id)
    return remade, lost


def _drop_pages(result: Project, title_id: str) -> None:
    """The chapter pages that the template has for a video that cannot have them go, with the
    buttons that showed them (one that does something else too shows the main menu instead) and
    the menus that this leaves without a button; the arrows of the other pages lead past them.
    The first page stays where it is the only way to the video, or to keep a button on the main
    menu: the disc refuses a menu without one.
    """
    pages = [page.id for page in reading_order(pages_of(result, title_id))]
    played_elsewhere = any(
        action.kind in (ActionKind.JUMP_TITLE, ActionKind.PLAY_CHAPTER)
        and action.title_id == title_id
        for menu in result.menus
        if menu.id not in pages
        for button in menu.buttons()
        for action in button.actions
    )
    main = result.main_menu()
    had_button = main is not None and _has_button(main)
    for first_stays in (False, True) if played_elsewhere else (True,):
        trial = copy.deepcopy(result)
        _without_pages(trial, set(pages[first_stays:]))
        new_main = trial.main_menu()
        if not had_button or (new_main is not None and _has_button(new_main)):
            result.menus, result.top_menu_id = trial.menus, trial.top_menu_id
            return


def _without_pages(project: Project, gone: set[str]) -> None:
    """The pages ``gone`` go: the arrows of the other pages lead past them, the main menu moves to
    the page after it, and the buttons that only showed them go (see :func:`_close_ways`).
    """
    main = project.main_menu()
    if main is not None and main.id in gone:
        project.top_menu_id = _beyond(project, main.id, Role.NEXT, gone) or next(
            (menu.id for menu in project.menus if menu.id not in gone), None
        )
    for menu in project.menus:
        if menu.id in gone or menu.chapter_pages is None:
            continue
        nowhere: set[str] = set()
        for button in menu.buttons():
            found = button_role(project, menu, button)
            if found is None or found[0] not in (Role.PREVIOUS, Role.NEXT):
                continue
            if button.actions[0].menu_id in gone:
                beyond = _beyond(project, button.actions[0].menu_id, found[0], gone)
                if beyond is None or beyond == menu.id:
                    nowhere.add(button.id)
                else:
                    button.actions[0].menu_id = beyond
        _take_away(menu, nowhere)
    project.menus = [menu for menu in project.menus if menu.id not in gone]
    _close_ways(project, gone)


def _beyond(project: Project, start: str | None, role: Role, gone: set[str]) -> str | None:
    """The page reached from ``start`` by the arrows of ``role`` of the pages ``gone``."""
    seen: set[str] = set()
    current = start
    while current is not None and current in gone and current not in seen:
        seen.add(current)
        page = project.get_menu(current)
        assert page is not None
        current = next(
            (
                button.actions[0].menu_id
                for button in page.buttons()
                if (found := button_role(project, page, button)) is not None and found[0] is role
            ),
            None,
        )
    return None if current in gone else current


def _has_button(menu: Menu) -> bool:
    """Whether the menu shows a button."""
    return any(button.visible for button in menu.buttons())


def _take_away(menu: Menu, removed: set[str]) -> None:
    """The buttons ``removed`` of ``menu`` go, and the navigation of the others is made again."""
    if removed:
        menu.elements = [e for e in menu.elements if e.id not in removed]
        if menu.default_button_id in removed:
            menu.default_button_id = None
        navigate_again(menu)


def _close_ways(result: Project, gone: set[str]) -> None:
    """The buttons that only showed the menus ``gone`` go, those that do something else too show
    the main menu instead, and so on with the menus that are left without a button.
    """
    main = result.main_menu()
    while gone:
        emptied: set[str] = set()
        for menu in result.menus:
            removed: set[str] = set()
            for button in menu.buttons():
                jumps = [a for a in button.actions if a.menu_id in gone]
                if jumps and len(jumps) == len(button.actions):
                    removed.add(button.id)
                for action in jumps:
                    action.menu_id = None
            _take_away(menu, removed)
            if removed and menu is not main and not _has_button(menu):
                emptied.add(menu.id)
        result.menus = [menu for menu in result.menus if menu.id not in emptied]
        gone = emptied


def _name_pages(
    pages: Sequence[Menu], place: Title, video: Title, measure: TextMeasure | None
) -> None:
    """The pages that a template has for a place take the name of the video that takes it, as
    those that are generated do: their names and their headings are not linked to it.
    """
    # what the pages call the video: the name of the place, or the one that it had when the
    # template was saved, which the names of the pages say (with their numbers, which may have
    # gaps)
    named = {page.id: parts for page in pages if (parts := page_parts(page.name)) is not None}
    was = {place.name.strip()} | {title for _number, title in named.values()}
    was.discard("")
    name = video.name.strip() or tr("Chapitres")
    for page in pages:
        if (parts := named.get(page.id)) is not None:
            page.name = page_name(video, parts[0])
        for element in page.elements:
            if isinstance(element, TextElement) and _is_heading(element, was):
                if element.name.strip() in was or element.name == element.text:
                    element.name = name  # the name in the list of the layers
                element.text = heading_text(name, element, measure)


def _is_heading(element: TextElement, names: set[str]) -> bool:
    """Whether the text of a chapter page is its heading, which says one of ``names``, maybe cut."""
    text = element.text.strip()
    if element.name.strip() in names or text in names:
        return True
    cut = text.removesuffix("\u2026").rstrip() if text.endswith("\u2026") else ""
    return bool(cut) and any(name.startswith(cut) for name in names)


def _chapter_menu(result: Project, title_id: str) -> Menu | None:
    """The menu of the template that lists chapters of the video (two at least), plays nothing
    else, and whose other buttons only go back (to the main menu, or to one nearer to it), if it
    has one besides the main menu. A menu with a shortcut to a chapter among other things is not
    one: they would be lost with it.
    """
    main = result.main_menu()
    distances = _distances(result)
    for menu in result.menus:
        if menu is main:
            continue
        here = distances.get(menu.id)
        back = {None, *(other for other, far in distances.items() if here is None or far < here)}
        chapters: set[int] = set()
        for button in menu.buttons():
            played = [a for a in button.actions if a.kind in _PLAYS]
            if played:
                if not all(
                    a.kind is ActionKind.PLAY_CHAPTER and a.title_id == title_id for a in played
                ):
                    break
                chapters |= {a.chapter_number for a in played}
            elif not all(
                a.kind is ActionKind.JUMP_MENU and a.menu_id in back for a in button.actions
            ):
                break
        else:
            if len(chapters) >= MIN_CHAPTERS:
                return menu
    return None


def _distances(result: Project) -> dict[str, int]:
    """How many buttons lead to each menu from the main one (none for the main one)."""
    main = result.main_menu()
    distances = {} if main is None else {main.id: 0}
    todo = list(distances)
    for menu_id in todo:  # grows while it is read: breadth first
        menu = result.get_menu(menu_id)
        assert menu is not None
        for button in menu.buttons():
            for action in button.actions:
                target = action.menu_id
                if action.kind is not ActionKind.JUMP_MENU or target is None:
                    continue
                if target not in distances and result.get_menu(target) is not None:
                    distances[target] = distances[menu_id] + 1
                    todo.append(target)
    return distances


def _options(project: Project, title_id: str, result: Project, menu: Menu) -> ChapterMenuOptions:
    """The grid, the pictures and the place of the names of the old pages, in the style of
    ``menu``, going back to the menu that leads to it.
    """
    pages = reading_order(pages_of(project, title_id))
    marker = pages[0].chapter_pages
    assert marker is not None
    first = next(
        (
            button
            for page in pages
            for button in page.buttons()
            if any(
                a.kind is ActionKind.PLAY_CHAPTER and a.title_id == title_id for a in button.actions
            )
        ),
        None,
    )
    main = result.main_menu()
    back = next(
        (
            other.id
            for other in result.menus
            if other is not menu
            for button in other.buttons()
            for action in button.actions
            if action.kind is ActionKind.JUMP_MENU and action.menu_id == menu.id
        ),
        None,
    )
    return ChapterMenuOptions(
        columns=marker.columns,
        rows=marker.rows,
        back_menu_id=None if main is not None and back == main.id else back,
        style_from=menu.id,
        thumbnails=first is not None and first.thumbnail_title_id is not None,
        label_place=_label_place(first) if first is not None else "inside",
    )


def _label_place(button: Button) -> Placement:
    label = button.active_label()
    if label is None:
        return "inside"
    if label.y >= button.rect.bottom:
        return "below"
    if label.bottom <= button.rect.y:
        return "above"
    return "right" if label.x >= button.rect.right else "left"


def _same_menus(project: Project, result: Project) -> dict[str, str]:
    """The new menu that has the name of each old one, but for the main menu: what jumped to a
    menu that goes jumps to its like. Menus of one name are matched in their order (the last new
    one serving the old ones beyond it), and a chapter page never with one of another video, whose
    pages can have its name until they take that of the video in their place.
    """
    main = project.main_menu()
    new_main = result.main_menu()
    named: dict[str, list[Menu]] = {}
    for menu in result.menus:
        if menu is not new_main:
            named.setdefault(menu.name.strip().casefold(), []).append(menu)
    found: dict[str, str] = {}
    met: dict[tuple[str, str | None], int] = {}
    for menu in project.menus:
        if menu is main:
            continue
        name = menu.name.strip().casefold()
        video = None if menu.chapter_pages is None else menu.chapter_pages.title_id
        likes = [
            like
            for like in named.get(name, ())
            if video is None or like.chapter_pages is None or like.chapter_pages.title_id == video
        ]
        if likes:
            rank = met.get((name, video), 0)
            met[name, video] = rank + 1
            found[menu.id] = likes[min(rank, len(likes) - 1)].id
    return found


def _retarget(result: Project, renewed: dict[str, str]) -> None:
    """The jumps to a menu that is not there any more show the menu that took its place, else the
    main menu.
    """
    ids = {menu.id for menu in result.menus}
    actions = [*_actions_of(result)]
    actions += [
        action
        for title in result.titles
        if title.popup is not None
        for button in title.popup.buttons()
        for action in button.actions
    ]
    for action in actions:
        if action.kind is ActionKind.JUMP_MENU and action.menu_id not in (None, *ids):
            action.menu_id = _successor(action.menu_id, ids, renewed)
    for menu in result.menus:  # the main menu taking the place of one may be the menu itself
        ending = menu.end_action
        jumps = ending is not None and ending.kind is ActionKind.JUMP_MENU
        if jumps and result.end_of_menu(menu) is None:
            menu.end_action = None


def _same_pages(project: Project, result: Project) -> dict[str, str]:
    """The chapter page of the result that has the rank, among those of its video, of each page of
    the project: what the ends of the menus are compared and carried with, where ``_chapter_pages``
    has the first page take the place of them all. A page beyond those of the result has none.
    """
    found: dict[str, str] = {}
    for title in project.titles:
        old = reading_order(pages_of(project, title.id))
        new = reading_order(pages_of(result, title.id))
        found.update((before.id, after.id) for before, after in zip(old, new, strict=False))
    return found


def _successor(menu_id: str | None, ids: set[str], renewed: dict[str, str]) -> str | None:
    """The menu among ``ids`` that took the place of ``menu_id``, itself if it is there; ``None``
    (the main menu) if none did. A menu of the template may have given way to pages, or have gone
    with the slots that it showed.
    """
    while menu_id is not None and menu_id not in ids:
        menu_id = renewed.get(menu_id)
    return menu_id


def _followed(ending: Action, result: Project, renewed: dict[str, str]) -> Action:
    """The end ``ending`` of a menu of the project as the menus of the result name them: the menu
    that took the place of the one that it showed, else the main menu.
    """
    ending = copy.deepcopy(ending)
    ending.menu_id = _successor(ending.menu_id, {menu.id for menu in result.menus}, renewed)
    return ending


def _keep_end(project: Project, result: Project, renewed: dict[str, str]) -> bool:
    """What follows the main menu, and after how long, goes to the new one, whatever the person
    keeps of its music; not where it led to a video that is not on the disc any more. Returns
    whether the new main menu has the end of the project.
    """
    old, new = project.main_menu(), result.main_menu()
    if old is None or new is None or (ending := project.end_of_menu(old)) is None:
        return False
    ending = _followed(ending, result, renewed)
    if ending.title_id is not None and result.get_title(ending.title_id) is None:
        return False
    new.end_action = ending
    if result.end_of_menu(new) is None:
        new.end_action = None  # the menu that it showed gave way to the main menu
        return False
    new.clip_duration_ms = carried_length(old, new)
    return True


def _on_main(ending: Action | None, project: Project) -> Action | None:
    """``ending`` with the main menu of ``project`` said one way: both editors offer to name it,
    or to say "the main menu".
    """
    main = project.main_menu()
    if ending is None or ending.kind is not ActionKind.JUMP_MENU or main is None:
        return ending
    return replace(ending, menu_id=None) if ending.menu_id == main.id else ending


def _lost_ends(project: Project, result: Project, renewed: dict[str, str]) -> tuple[str, ...]:
    """The names of the menus of the project whose end the menu that takes their place (the main
    menu for the main one, else the menu of ``renewed``) does not have.
    """
    main, new_main = project.main_menu(), result.main_menu()
    ids = {menu.id for menu in result.menus}
    lost = []
    for menu in project.menus:
        if (ending := project.end_of_menu(menu)) is None:
            continue
        place = new_main if menu is main else result.get_menu(_successor(menu.id, ids, renewed))
        if place is None or _on_main(result.end_of_menu(place), result) != _on_main(
            _followed(ending, result, renewed), result
        ):
            lost.append(menu.name)
    return tuple(lost)


# --------------------------------------------------------------------------- #
# What the menus show
# --------------------------------------------------------------------------- #
def _give_moments(result: Project) -> None:
    """The buttons of the template that show a video take the moments that a new project gives,
    but for a moment chosen in a template of the user that the video has.
    """
    for title in videos_of(result):
        moments = automatic_moments(result, title)
        duration = title.duration_ms or 0
        set_moments(
            result,
            [
                (menu.id, button.id, moments[menu.id, button.id])
                for menu in result.menus
                for button in menu.buttons()
                if (menu.id, button.id) in moments and not 0 < button.thumbnail_time_ms < duration
            ],
        )


def _shown_texts(menu: Menu) -> list[TextElement]:
    """The texts of ``menu`` that show words."""
    return [e for e in menu.elements if isinstance(e, TextElement) and e.visible and e.text.strip()]


def _main_heading(project: Project) -> TextElement | None:
    """The title of the main menu: its shown text in the largest letters, if it has one."""
    menu = project.main_menu()
    if menu is None:
        return None
    return max(_shown_texts(menu), key=lambda text: text.font.size, default=None)


def _heading_to_keep(project: Project, result: Project) -> TextElement | None:
    """The title that was written on the old main menu, if it says something else than that of
    the new one. Not a text that follows the name of a video, and neither menu a chapter page,
    whose heading is the name of its video.
    """
    main, new_main = project.main_menu(), result.main_menu()
    if main is None or main.chapter_pages is not None:
        return None
    if new_main is not None and new_main.chapter_pages is not None:
        return None
    old, new = _main_heading(project), _main_heading(result)
    if old is None or new is None or old.name_title_id is not None or old.text == new.text:
        return None
    return old


def _write_heading(result: Project, old: TextElement, fits: TextFit) -> bool:
    """Writes ``old`` in the title of the new main menu, shrunk to fit its box
    (:func:`_fit_heading`); False if the box cuts it even so.
    """
    menu, new = result.main_menu(), _main_heading(result)
    assert menu is not None and new is not None
    if new.name == new.text:  # the name in the list of the layers followed the text
        new.name = old.text
    new.text = old.text
    new.name_title_id = (
        old.name_title_id if result.get_title(old.name_title_id or "") is not None else None
    )
    others = [text.font.size for text in _shown_texts(menu) if text is not new]
    return _fit_heading(new, max(others, default=0), fits)


def _fit_heading(element: TextElement, others: int, fits: TextFit) -> bool:
    """Makes the letters of ``element`` as small as its box needs to show its text whole (a text
    that fits keeps them), down to half their size, but larger than ``others``, the largest letters
    of the other texts of its menu: it stays the title of the menu, which a template applied again
    keeps. False if the box cuts it even so. The box stays as it is: the templates put their
    subtitles right under it.
    """
    size = element.font.size
    floor = min(size, max(round(size * _HEADING_FLOOR), others + 1))

    def shows(letters: int) -> bool:
        element.font = replace(element.font, size=letters)
        return fits(element)

    if shows(size):
        return True
    # A size can cut a text that a larger one shows whole: a letter then leans over the edge of
    # the box by a pixel. So a few sizes from the floor up are tried before saying that the box
    # cuts it.
    smallest = range(floor, min(floor + _SIZES_TRIED_FROM_THE_FLOOR, size))
    fitting = next((letters for letters in smallest if shows(letters)), None)
    if fitting is None:
        element.font = replace(element.font, size=floor)
        return False
    # The largest size that shows it whole, found by halving, as a renderer takes a while to say.
    too_large = size
    while too_large - fitting > 1:
        middle = (fitting + too_large) // 2
        if shows(middle):
            fitting = middle
        else:
            too_large = middle
    element.font = replace(element.font, size=fitting)
    return True


def _estimated_fits(element: TextElement, *, measure: TextMeasure) -> bool:
    """Whether the box of ``element`` shows its text whole, where no renderer says: on one line,
    or on lines that its height holds. A single line always counts as held: the capitals of a large
    title in a low box are drawn whole all the same.
    """
    font, width = element.font, element.rect.width
    # what ends the text without a letter takes no room that shows
    lines = _word_wrap(element.text.rstrip(), font, width, measure=measure)
    if any(measure(line, font) > width for line in lines):
        return False  # a word alone is wider than the box
    return len(lines) <= 1 or len(lines) * font.size * _LINE_HEIGHT <= element.rect.height


def _word_wrap(text: str, font: FontStyle, width: float, *, measure: TextMeasure) -> list[str]:
    """``text`` wrapped word after word in ``width`` pixels, each line without the spaces that
    end it; a word wider than that has a line of its own.
    """
    lines = []
    for paragraph in text.split("\n"):
        line = ""
        for piece in _LINE_BREAK.split(paragraph):
            if line and measure((line + piece).rstrip(), font) > width:
                lines.append(line.rstrip())
                line = piece
            else:
                line += piece
        lines.append(line.rstrip())
    return lines


def _music_to_keep(project: Project, result: Project) -> bool:
    old, new = project.main_menu(), result.main_menu()
    if old is None or new is None or old.music is None:
        return False
    return new.music is None or new.music.path != old.music.path


# --------------------------------------------------------------------------- #
# Pop-up menus
# --------------------------------------------------------------------------- #
def _popups(project: Project, result: Project, gives: bool) -> None:
    """The pop-up menus edited by hand stay. The standard ones are made again in the colors of the
    new menus, each in the language that it is in, with the outline and the shadow that their
    labels had; so does a title without one get one, if the template gives one to its videos
    (``gives``).
    """
    standard = standard_titles(project)  # by title, with the language of its texts
    usual = next(iter(standard.values()), current_language())
    for title in result.titles:
        old = project.get_title(title.id)
        before = old.popup if old is not None else None
        if before is not None and title.id not in standard:
            continue  # edited by hand: its jumps are retargeted with the others
        if gives or before is not None:
            with in_language(standard.get(title.id, usual)):
                title.popup = standard_popup(result, title)
            if before is not None:
                keep_label_effects(title.popup, before)
        else:
            title.popup = None


def _popups_added(videos: Sequence[Title], result: Project) -> tuple[str, ...]:
    """The videos without a pop-up menu that have one now."""
    return tuple(
        video.id
        for video in videos
        if video.popup is None
        and (title := result.get_title(video.id)) is not None
        and title.popup is not None
    )


# --------------------------------------------------------------------------- #
# What the person is told
# --------------------------------------------------------------------------- #
def _chapter_videos(menus: Sequence[Menu]) -> set[str | None]:
    """The videos some chapter of which a button of ``menus`` plays."""
    return {
        action.title_id
        for menu in menus
        for button in menu.buttons()
        for action in button.actions
        if action.kind is ActionKind.PLAY_CHAPTER
    }


def _chapters_lost(
    project: Project,
    result: Project,
    videos: Sequence[Title],
    remade: Sequence[str],
    unplaced_pages: Sequence[str],
) -> tuple[list[str], list[str]]:
    """The videos whose chapter pages have no place (``unplaced_pages``) or whose chapters no
    menu leads to any more: those that the template has no chapter menu for, then those with fewer
    than two chapters.
    """
    before, after = _chapter_videos(project.menus), _chapter_videos(result.menus)
    gone = [
        video.id
        for video in videos
        if video.id not in remade
        and (video.id in unplaced_pages or (video.id in before and video.id not in after))
    ]
    enough = {title.id for title in result.titles if len(title.chapters) >= MIN_CHAPTERS}
    return [each for each in gone if each in enough], [each for each in gone if each not in enough]


def _without_button(result: Project) -> int:
    """How many of the titles without a video no button of a menu plays."""
    played = {
        title_id
        for menu in result.menus
        for button in menu.buttons()
        if button.visible
        for action in button.actions
        for title_id in action.played_titles()
    }
    return sum(is_slot(title) and title.id not in played for title in result.titles)


def _music_of(menu: Menu) -> Path | None:
    return None if menu.music is None else menu.music.path


def _video_of(menu: Menu) -> Path | None:
    return menu.background.video


def _lost_files(
    old: Sequence[Menu], new: Sequence[Menu], file_of: Callable[[Menu], Path | None]
) -> tuple[str, ...]:
    """The names of the menus of ``old`` whose file (``file_of``) no menu of ``new`` has."""
    kept = {file_of(menu) for menu in new}
    return tuple(
        menu.name for menu in old if (file := file_of(menu)) is not None and file not in kept
    )


def _partial(
    result: Project, videos: Sequence[Title], remade: Sequence[str]
) -> tuple[tuple[str, int, int], ...]:
    """The videos some of whose chapters no menu shows: (video, shown, all); the pages made again
    show them all.
    """
    found = []
    for video in videos:
        title = result.get_title(video.id)
        if title is None or title.id in remade:
            continue
        shown = {
            action.chapter_number
            for menu in result.menus
            for button in menu.buttons()
            for action in button.actions
            if action.kind is ActionKind.PLAY_CHAPTER and action.title_id == title.id
        }
        if shown and len(shown) < len(title.chapters):
            found.append((title.id, len(shown), len(title.chapters)))
    return tuple(found)
