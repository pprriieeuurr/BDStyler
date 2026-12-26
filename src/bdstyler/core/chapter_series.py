"""The chapter pages of several titles as the disc's menu: one series (no Qt).

Pages generated with ``ChapterMenuOptions.standalone`` have no "Retour" button: they are the menu
of the disc. "Précédent" and "Suivant" lead from page to page of a title and, at the ends of its
pages, cross to the titles before and after: the last page of a title leads to the first page of
the next one, and back. The first page of the series is the main menu.

Nothing is recorded beyond the buttons. A title is part of the series when no button of its pages
goes back, when it holds the main menu, or when a link of its pages leads to a title that is part
of it; the titles are taken in the order of the project when pages are made.

:func:`plan_generation` makes the pages of a title and says what the pages of the other titles,
the main menu and the start of the disc become; :func:`plan_series_removal` says which pages go
with titles that are removed, and how the pages around them are joined. Neither changes
anything: :func:`apply_generation` and :func:`apply_series_removal` do it to a project, and the
desktop application turns the same plans into commands of its history.
"""

from __future__ import annotations

import copy
from collections.abc import Collection, Mapping
from dataclasses import dataclass

from bdstyler.core.chapter_menus import (
    ChapterMenuError,
    ChapterMenuOptions,
    TextMeasure,
    chapter_pages,
    link_button,
    look_of,
    refusal,
)
from bdstyler.core.disc_start import main_menu_start, title_start
from bdstyler.core.menu_scaling import scaled_menu
from bdstyler.core.page_edit import PageEdit, apply_edit, edit_of, settle_arrows
from bdstyler.models import (
    Action,
    ActionKind,
    Background,
    Button,
    Menu,
    MenuResolution,
    Project,
    Role,
    button_role,
    pages_of,
    reading_order,
)

__all__ = [
    "ChapterMenuGeneration",
    "SeriesRemoval",
    "apply_generation",
    "apply_series_removal",
    "crosses",
    "has_back",
    "is_blank_menu",
    "is_standalone",
    "link_role",
    "page_sets",
    "plan_generation",
    "plan_series_removal",
    "series_members",
    "series_neighbors",
]

_LINKS = (Role.PREVIOUS, Role.NEXT)
_GRID = (Role.CHAPTER, Role.FROM_START)
_TITLE_KINDS = (ActionKind.JUMP_TITLE, ActionKind.PLAY_CHAPTER)


# --------------------------------------------------------------------------- #
# Who is in the series
# --------------------------------------------------------------------------- #
def page_sets(project: Project) -> dict[str, list[Menu]]:
    """The pages of each title of the project that has some, in reading order, by title id, in
    the order of the titles.
    """
    return {
        title.id: reading_order(pages)
        for title in project.titles
        if (pages := pages_of(project, title.id))
    }


def has_back(project: Project, pages: list[Menu]) -> bool:
    """Whether a button of these pages goes back to a menu."""
    return any(
        (found := button_role(project, page, button)) is not None and found[0] is Role.BACK
        for page in pages
        for button in page.buttons()
    )


def crosses(project: Project, page: Menu, button: Button) -> bool:
    """Whether ``button`` of the chapter page ``page`` jumps to a page of another title."""
    marker = page.chapter_pages
    if marker is None or len(button.actions) != 1:
        return False
    action = button.actions[0]
    if action.kind is not ActionKind.JUMP_MENU:
        return False
    target = project.get_menu(action.menu_id)
    return (
        target is not None
        and target.chapter_pages is not None
        and target.chapter_pages.title_id != marker.title_id
    )


def link_role(project: Project, page: Menu, button: Button) -> Role | None:
    """``Role.PREVIOUS`` or ``Role.NEXT`` if ``button`` of the chapter page ``page`` is a link of
    the chapter menus: to another page of the same title (or to a page that was deleted), or, in a
    series, from the first page of a title to the last page of another one and from its last page
    to the first page of another one. ``None`` for every other button: a jump to another title's
    pages from elsewhere is a button of the user's, which nothing moves.
    """
    found = button_role(project, page, button)
    if found is None or found[0] not in _LINKS:
        return None
    role = found[0]
    if not crosses(project, page, button):
        return role
    target = project.get_menu(button.actions[0].menu_id)
    assert page.chapter_pages is not None and target is not None
    assert target.chapter_pages is not None
    own = reading_order(pages_of(project, page.chapter_pages.title_id))
    other = reading_order(pages_of(project, target.chapter_pages.title_id))
    if not own:
        return None
    if role is Role.PREVIOUS:
        return role if page.id == own[0].id and target.id == other[-1].id else None
    return role if page.id == own[-1].id and target.id == other[0].id else None


def series_members(project: Project) -> list[str]:
    """The titles (ids, in the order of the project) whose chapter pages make the series: those
    whose pages have no button that goes back, the one whose page is the main menu, and those
    that a link of one of these leads to or from.
    """
    sets = page_sets(project)
    start = {title_id for title_id, pages in sets.items() if not has_back(project, pages)}
    main = project.main_menu()
    if main is not None and main.chapter_pages is not None:
        start.add(main.chapter_pages.title_id)
    joined: dict[str, set[str]] = {title_id: set() for title_id in sets}
    for title_id, pages in sets.items():
        for page in (pages[0], pages[-1]):
            for button in page.buttons():
                if link_role(project, page, button) is None or not crosses(project, page, button):
                    continue
                target = project.get_menu(button.actions[0].menu_id)
                assert target is not None and target.chapter_pages is not None
                other = target.chapter_pages.title_id
                if other in joined:
                    joined[title_id].add(other)
                    joined[other].add(title_id)
    found: set[str] = set()
    todo = [title_id for title_id in start if title_id in sets]
    while todo:
        title_id = todo.pop()
        if title_id not in found:
            found.add(title_id)
            todo.extend(joined[title_id])
    return [title_id for title_id in sets if title_id in found]


def is_standalone(project: Project, title_id: str) -> bool:
    """Whether the pages of the title are the disc's menu, so that the pages that an update adds
    get no button that goes back: none of its pages has one, or it is part of the series and one
    of its pages has none (a button that the user added on a page, which leads to another menu,
    counts as one that goes back).
    """
    pages = pages_of(project, title_id)
    if not has_back(project, pages):
        return True
    return title_id in series_members(project) and any(
        not has_back(project, [page]) for page in pages
    )


def series_neighbors(project: Project, title_id: str) -> tuple[Menu | None, Menu | None]:
    """The pages of other titles that the first and the last page of the title ``title_id`` lead
    to in the series: the last page of the title of the series before it and the first page of the
    one after it, in the order of the titles (``None`` where there is none).
    """
    sets = page_sets(project)
    members = {*series_members(project), title_id}
    order = [title.id for title in project.titles if title.id in members]
    index = order.index(title_id)
    before = sets[order[index - 1]][-1] if index > 0 else None
    after = sets[order[index + 1]][0] if index + 1 < len(order) else None
    return before, after


def is_blank_menu(menu: Menu) -> bool:
    """A menu as a new project has it: nothing on it, no music, the default background."""
    return (
        menu.chapter_pages is None
        and not menu.elements
        and menu.music is None
        and menu.background == Background()
    )


# --------------------------------------------------------------------------- #
# Making the pages of a title
# --------------------------------------------------------------------------- #
@dataclass(frozen=True, slots=True)
class ChapterMenuGeneration:
    """What generating the chapter menu of a title does to a project, to be done in this order:
    the menus ``pages`` go after the last menu, the menus that stay get their ``edits``, the disc
    gets its main menu ``top_menu_id``, the titles of ``end_actions`` their end of playback, the
    disc its start ``first_play`` (``None``: each stays as it is), and the menu
    ``remove_menu_id`` goes.
    """

    title_id: str
    pages: tuple[Menu, ...]
    edits: tuple[PageEdit, ...] = ()
    top_menu_id: str | None = None
    end_actions: tuple[tuple[str, Action], ...] = ()
    first_play: Action | None = None
    remove_menu_id: str | None = None


def plan_generation(
    project: Project,
    title_id: str,
    options: ChapterMenuOptions | None = None,
    *,
    measure: TextMeasure | None = None,
) -> ChapterMenuGeneration:
    """What generating the chapter menu of ``title_id`` does (``project`` is not changed).

    Without ``options.standalone``, only the pages of
    :func:`~bdstyler.core.chapter_menus.chapter_pages`. With it, the pages join the series: the
    pages of the titles before and after get the links that cross to them, the first page of the
    series becomes the main menu, and the menu that was the main one is removed when nothing is on
    it (that of a new project); the start of the disc and the ends of the titles that named it go
    to the main menu. A main menu with content stays, but nothing leads to it. ``ChapterMenuError``
    as :func:`~bdstyler.core.chapter_menus.chapter_pages`.
    """
    options = options or ChapterMenuOptions()
    if not options.standalone:
        pages = chapter_pages(project, title_id, options, measure=measure)
        return ChapterMenuGeneration(title_id, tuple(pages))
    reason = refusal(project, title_id, standalone=True)
    if reason is not None:
        raise ChapterMenuError(reason)
    before, after = series_neighbors(project, title_id)
    pages = chapter_pages(
        project,
        title_id,
        options,
        measure=measure,
        before=before.id if before is not None else None,
        after=after.id if after is not None else None,
    )

    sets = page_sets(project)
    members = {*series_members(project), title_id}
    order = [title.id for title in project.titles if title.id in members]
    ends = {key: (sets[key][0].id, sets[key][-1].id) for key in order if key != title_id}
    ends[title_id] = (pages[0].id, pages[-1].id)
    changed: dict[str, Menu] = {}  # copies of the menus that the plan changes, by id
    for index, key in enumerate(order):
        if key == title_id:
            continue
        earlier = ends[order[index - 1]][1] if index > 0 else None
        later = ends[order[index + 1]][0] if index + 1 < len(order) else None
        _join(project, sets[key], Role.PREVIOUS, earlier, changed)
        _join(project, sets[key], Role.NEXT, later, changed)

    main = project.main_menu()
    replaced = main if main is not None and main.chapter_pages is None else None
    removed = replaced.id if replaced is not None and is_blank_menu(replaced) else None
    if removed is not None:
        _retarget(project, removed, changed)

    def named(action: Action) -> bool:
        return (
            replaced is not None
            and action.kind is ActionKind.JUMP_MENU
            and action.menu_id == replaced.id
        )

    return ChapterMenuGeneration(
        title_id,
        tuple(pages),
        edits=_edits(project, changed),
        top_menu_id=ends[order[0]][0],
        end_actions=tuple(
            (title.id, main_menu_start()) for title in project.titles if named(title.end_action)
        ),
        first_play=main_menu_start() if named(project.first_play) else None,
        remove_menu_id=removed,
    )


def apply_generation(project: Project, plan: ChapterMenuGeneration) -> None:
    """Does ``plan`` (made for ``project`` as it is) to ``project``."""
    for page in plan.pages:
        project.add_menu(copy.deepcopy(page))
    _apply(project, plan.edits, plan.end_actions, plan.first_play, plan.top_menu_id)
    if plan.remove_menu_id is not None:
        project.remove_menu(plan.remove_menu_id)


def _join(
    project: Project,
    pages: list[Menu],
    role: Role,
    target: str | None,
    changed: dict[str, Menu],
) -> None:
    """The link of ``role`` at the end of the pages of a title (``pages``, in reading order) leads
    to ``target``: a button is added where there is none, and the one there is taken away where
    there is no page to go to (``None``).
    """
    original = pages[0] if role is Role.PREVIOUS else pages[-1]
    page = changed.get(original.id) or copy.deepcopy(original)
    links = {b.id for b in original.buttons() if link_role(project, original, b) is role}
    if target is None:
        page.elements = [element for element in page.elements if element.id not in links]
    elif links:
        for button in page.buttons():
            if button.id in links:
                button.actions[0].menu_id = target
    else:
        button = _new_link(project, pages, page, role, target)
        if role is Role.PREVIOUS:  # before "Retour" and "Suivant", where the generator puts it
            index = next(
                (
                    index
                    for index, element in enumerate(page.elements)
                    if isinstance(element, Button)
                    and (found := button_role(project, original, element)) is not None
                    and found[0] in (Role.BACK, Role.NEXT)
                ),
                len(page.elements),
            )
            page.elements.insert(index, button)
        else:
            page.elements.append(button)
    changed[original.id] = page


def _new_link(project: Project, pages: list[Menu], page: Menu, role: Role, target: str) -> Button:
    """The button of ``role`` that the page ``page`` of a title gets: where the generator puts it,
    with the look of the link of that kind that the pages of the title have (and its text), else
    of their other link, else of the buttons of the page.
    """
    made = link_button(look_of(scaled_menu(page, MenuResolution.HD_1080)), role, target)
    if page.resolution is not MenuResolution.HD_1080:
        holder = Menu(resolution=MenuResolution.HD_1080, elements=[made])
        made = scaled_menu(holder, page.resolution).buttons()[0]
    links = [
        (other, button, found)
        for other in pages
        for button in other.buttons()
        if (found := link_role(project, other, button)) is not None
    ]
    same = next((link for link in links if link[2] is role), None)
    donor = same or next(iter(links), None)
    if donor is None:
        donor = next(((page, button, role) for button in page.buttons()), None)
    if donor is not None:
        source_page, source, _ = donor
        if source_page.resolution is not page.resolution:
            source = scaled_menu(source_page, page.resolution).get_button(source.id) or source
        made.style, made.font = copy.deepcopy(source.style), copy.deepcopy(source.font)
    if same is not None:
        made.label = same[1].label
    return made


def _retarget(project: Project, removed: str, changed: dict[str, Menu]) -> None:
    """The buttons that show the menu ``removed``, which goes, show the main menu instead."""
    for menu in project.every_menu():
        if menu.id == removed:
            continue
        naming = [
            button.id
            for button in menu.buttons()
            if any(a.kind is ActionKind.JUMP_MENU and a.menu_id == removed for a in button.actions)
        ]
        if not naming:
            continue
        page = changed.get(menu.id) or copy.deepcopy(menu)
        for button in page.buttons():
            if button.id in naming:
                for action in button.actions:
                    if action.kind is ActionKind.JUMP_MENU and action.menu_id == removed:
                        action.menu_id = None
        changed[menu.id] = page


# --------------------------------------------------------------------------- #
# Removing titles
# --------------------------------------------------------------------------- #
@dataclass(frozen=True, slots=True)
class SeriesRemoval:
    """What goes with titles that are removed from the series, to be done in this order: the menus
    that stay get their ``edits``, the disc gets its main menu ``top_menu_id``, the titles of
    ``end_actions`` their end of playback, the disc its start ``first_play`` (``None``: each stays
    as it is), and then the menus ``pages`` go.
    """

    pages: tuple[str, ...] = ()
    #: Pages of removed titles that stay, a button of the user's being on them.
    kept: tuple[str, ...] = ()
    edits: tuple[PageEdit, ...] = ()
    top_menu_id: str | None = None
    end_actions: tuple[tuple[str, Action], ...] = ()
    first_play: Action | None = None


def plan_series_removal(project: Project, removed: Collection[str]) -> SeriesRemoval:
    """What goes with the titles ``removed`` (ids) if their chapter pages are part of the series
    (``project`` is not changed; the titles themselves are not removed). Their pages go, unless a
    button of the user's is on one (it stays in the series then); the links of the pages around
    them join the titles before and after; if the main menu goes, the first page that is left takes
    its place; the titles and the start of the disc that showed a page that goes show the main menu,
    and when no menu at all is left, the start of the disc plays the first title that stays.
    """
    removed = set(removed)
    sets = page_sets(project)
    members = series_members(project)
    leaving: set[str] = set()
    kept: list[str] = []
    for title_id in members:
        if title_id not in removed:
            continue
        for page in sets[title_id]:
            only = all(
                _leads_to(button, removed) or link_role(project, page, button) is not None
                for button in page.buttons()
            )
            if only:
                leaving.add(page.id)
            else:
                kept.append(page.id)
    if not leaving:
        return SeriesRemoval(kept=tuple(kept))

    changed: dict[str, Menu] = {}
    for pages in sets.values():
        for page in pages:
            if page.id not in leaving:
                _route_around(project, page, leaving, changed)

    main = project.main_menu()
    top = None
    first_play = None
    if main is not None and main.id in leaving:
        left = [p.id for key in members for p in sets[key] if p.id not in leaving]
        left = left or [menu.id for menu in project.menus if menu.id not in leaving]
        top = left[0] if left else None

    def shows(action: Action) -> bool:
        return action.kind is ActionKind.JUMP_MENU and action.menu_id in leaving

    if shows(project.first_play):
        first_play = main_menu_start()
    if main is not None and main.id in leaving and top is None:
        # No menu is left: a start on a menu, or on a title that goes, would lead nowhere.
        start = first_play or project.first_play
        lost = start.kind is ActionKind.JUMP_MENU or (
            start.kind in _TITLE_KINDS and start.title_id in removed
        )
        stays = next((title.id for title in project.titles if title.id not in removed), None)
        if lost and stays is not None:
            first_play = title_start(stays)
    return SeriesRemoval(
        pages=tuple(menu.id for menu in project.menus if menu.id in leaving),
        kept=tuple(kept),
        edits=_edits(project, changed),
        top_menu_id=top,
        end_actions=tuple(
            (title.id, main_menu_start())
            for title in project.titles
            if title.id not in removed and shows(title.end_action)
        ),
        first_play=first_play,
    )


def apply_series_removal(project: Project, removal: SeriesRemoval) -> None:
    """Does ``removal`` (made for ``project`` as it is) to ``project``; the titles are removed
    by the caller.
    """
    _apply(project, removal.edits, removal.end_actions, removal.first_play, removal.top_menu_id)
    for menu_id in removal.pages:
        project.remove_menu(menu_id)
    if project.top_menu_id in removal.pages:
        project.top_menu_id = project.menus[0].id if project.menus else None


def _leads_to(button: Button, removed: set[str]) -> bool:
    return any(a.kind in _TITLE_KINDS and a.title_id in removed for a in button.actions)


def _route_around(
    project: Project, page: Menu, leaving: set[str], changed: dict[str, Menu]
) -> None:
    """The links of ``page`` that lead to a page that goes lead to the next one that stays, or are
    taken away where there is none (the end of the series).
    """
    copied: Menu | None = None
    for button in page.buttons():
        role = link_role(project, page, button)
        if role is None or button.actions[0].menu_id not in leaving:
            continue
        target = _beyond(project, button.actions[0].menu_id, role, leaving)
        copied = copied or copy.deepcopy(page)
        if target is None or target == page.id:
            copied.elements = [e for e in copied.elements if e.id != button.id]
        else:
            found = copied.get_button(button.id)
            assert found is not None
            found.actions[0].menu_id = target
    if copied is not None:
        changed[page.id] = copied


def _beyond(project: Project, start: str | None, role: Role, leaving: set[str]) -> str | None:
    """The page reached from ``start`` with the links of ``role`` through the pages that go;
    ``None`` if there is none.
    """
    seen: set[str] = set()
    current = start
    while current is not None and current in leaving and current not in seen:
        seen.add(current)
        page = project.get_menu(current)
        assert page is not None
        current = next(
            (
                button.actions[0].menu_id
                for button in page.buttons()
                if link_role(project, page, button) is role
            ),
            None,
        )
    if current is None or current in leaving or project.get_menu(current) is None:
        return None
    return current


# --------------------------------------------------------------------------- #
# What both plans are made of
# --------------------------------------------------------------------------- #
def _edits(project: Project, changed: Mapping[str, Menu]) -> tuple[PageEdit, ...]:
    """The plans of the menus of ``changed`` (copies, by id, of menus of the project), their
    arrows settled.
    """
    edits = []
    for menu_id, page in changed.items():
        original = project.find_menu(menu_id)
        assert original is not None
        roles = {
            button.id: found[0]
            for button in original.buttons()
            if (found := button_role(project, original, button)) is not None
        }
        grid = {button_id for button_id, role in roles.items() if role in _GRID}
        settle_arrows(original, page, generated=roles.keys(), grid=grid)
        if (edit := edit_of(original, page)) is not None:
            edits.append(edit)
    return tuple(edits)


def _apply(
    project: Project,
    edits: tuple[PageEdit, ...],
    end_actions: tuple[tuple[str, Action], ...],
    first_play: Action | None,
    top_menu_id: str | None,
) -> None:
    for edit in edits:
        menu = project.find_menu(edit.menu_id)
        if menu is None:
            raise KeyError(edit.menu_id)
        apply_edit(menu, edit)
    for title_id, action in end_actions:
        title = project.get_title(title_id)
        if title is None:
            raise KeyError(title_id)
        title.end_action = copy.deepcopy(action)
    if first_play is not None:
        project.first_play = copy.deepcopy(first_play)
    if top_menu_id is not None:
        project.top_menu_id = top_menu_id
