"""The chapter pages of several titles as the disc's menu: one series (no Qt).

Pages generated with ``ChapterMenuOptions.standalone`` have no "Retour" button: they are the menu
of the disc. "Précédent" and "Suivant" lead from page to page of a title and, at the ends of its
pages, cross to the titles before and after: the last page of a title leads to the first page of
the next one, and back. The first page of the series is the main menu.

Nothing is recorded beyond the buttons, which :class:`SeriesLinks` reads. A link that crosses is
at most one button at each end of the pages of a title: the one where the generator puts
"Précédent" or "Suivant", or with those words, that leads to the end of the pages of the
neighbor in the series, or to one that leads back (titles put in another order since). The other
buttons that lead to another title are the user's: nothing moves them or takes them away. A
title is part of the series when no button of its pages goes back, when it holds the main menu,
or when it is linked both ways to such a title; the titles are taken in the order of the project
when pages are made.

:func:`plan_generation` makes the pages of a title and says what the pages of the other titles,
the main menu and the start of the disc become; :func:`plan_series_removal` says which pages go
with titles that are removed, and how the pages around them are joined. Neither changes
anything: :func:`apply_generation` and :func:`apply_series_removal` do it to a project, and the
desktop application turns the same plans into commands of its history.
"""

from __future__ import annotations

import copy
from collections.abc import Callable, Collection, Mapping
from dataclasses import dataclass

from bdstyler.core.chapter_menus import (
    ChapterMenuError,
    ChapterMenuOptions,
    TextMeasure,
    chapter_pages,
    link_button,
    link_rect,
    link_words,
    look_of,
    refusal,
)
from bdstyler.core.disc_start import main_menu_start, title_start
from bdstyler.core.menu_scaling import scaled_menu
from bdstyler.core.page_edit import PageEdit, apply_edit, edit_of, settle_arrows
from bdstyler.models import (
    AUTOMATIC_END_AFTER_MS,
    DEFAULT_END_AFTER_MS,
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
    "SeriesLinks",
    "SeriesRemoval",
    "apply_generation",
    "apply_series_removal",
    "carried_length",
    "crosses",
    "has_back",
    "is_blank_menu",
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

#: How far, in pixels, a link may be from where the generator puts it and still be there (a menu
#: taken to another size and back moves an edge by a pixel).
_NEAR = 2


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


@dataclass(frozen=True, slots=True)
class _Candidate:
    """A button at an end of the pages of a title that may be the link of the series there."""

    rank: int  # how much it looks like the generator's (:func:`_rank`): the lower, the more
    button_id: str
    other: str  # the title that it leads to
    worded: bool  # it has the words of the generator


class SeriesLinks:
    """Which buttons of the chapter pages of a project are the links of the chapter menus, and
    which titles make the series: read once from the project as it is, for a plan to ask.

    A jump to another page of the same title is a link (:func:`~bdstyler.models.button_role`). A
    jump to another title is one only when it is the link of the series at an end of the pages of
    a title: from the first page to the last page of the title before, from the last page to the
    first page of the title after. It must look like the generator's (at its place, or with its
    words "Précédent" or "Suivant") and lead to the neighbor in the series, or to a title whose own
    link leads back to it, which tells titles that were put in another order since. Every other
    button that leads to another title is the user's: no plan moves it or takes it away.

    In a series, a link to a page that was deleted is told the same way: it looks like the
    generator's, and no other button of its kind that looks so leads anywhere. Elsewhere it is
    told by its place, as :func:`~bdstyler.models.button_role` does.

    The pages left by a title that was removed (a button of the user's was on them) stay in the
    series: their links are those that lead both ways.
    """

    def __init__(self, project: Project) -> None:
        self.project = project
        #: The pages of each title that has some (:func:`page_sets`).
        self.sets = page_sets(project)
        titles = {title.id for title in project.titles}
        removed = dict.fromkeys(
            menu.chapter_pages.title_id
            for menu in project.menus
            if menu.chapter_pages is not None and menu.chapter_pages.title_id not in titles
        )
        #: With those, the pages that titles removed from the project have left.
        self.all_sets = self.sets | {
            title_id: reading_order(pages_of(project, title_id)) for title_id in removed
        }
        self._left = set(removed)
        self._ends = {
            (title_id, role): self._candidates(title_id, role)
            for title_id in self.all_sets
            for role in _LINKS
        }
        #: The titles of the series, in the order of the project (:func:`series_members`).
        self.members = self._members()
        self._crossing = self._crossing_links()
        self._lost = self._lost_links()

    def role(self, page: Menu, button: Button) -> Role | None:
        """``Role.PREVIOUS`` or ``Role.NEXT`` if ``button`` of the chapter page ``page`` is a link
        of the chapter menus; ``None`` for every other button.
        """
        role = self._direction(page, button)
        if role is None:
            return None
        key = (page.id, button.id)
        if crosses(self.project, page, button):
            return role if key in self._crossing else None
        assert page.chapter_pages is not None
        if (
            page.chapter_pages.title_id in self.members
            and self.project.get_menu(button.actions[0].menu_id) is None
        ):
            return role if key in self._lost else None
        return role

    def neighbors(self, title_id: str) -> tuple[Menu | None, Menu | None]:
        """:func:`series_neighbors` of the title ``title_id``."""
        members = {*self.members, title_id}
        order = [title.id for title in self.project.titles if title.id in members]
        index = order.index(title_id)
        before = self.sets[order[index - 1]][-1] if index > 0 else None
        after = self.sets[order[index + 1]][0] if index + 1 < len(order) else None
        return before, after

    def leads(self, start: str, goal: str) -> bool:
        """Whether links that answer each other lead from the title ``start`` on to ``goal``."""
        return _reaches(self._onward, start, goal)

    def is_standalone(self, title_id: str) -> bool:
        """Whether the pages of the title are the disc's menu, so that the pages that an update
        adds get no button that goes back: none of its pages has one, or it is part of the series
        and one of its pages has none (a button that the user added on a page, which leads to
        another menu, counts as one that goes back).
        """
        pages = self.sets.get(title_id, [])
        if not has_back(self.project, pages):
            return True
        return title_id in self.members and any(
            not has_back(self.project, [page]) for page in pages
        )

    def _direction(self, page: Menu, button: Button) -> Role | None:
        """``Role.PREVIOUS`` or ``Role.NEXT`` if ``button`` goes to a page before or after, by
        what it does or, for another title and a deleted page, by where it is.
        """
        found = button_role(self.project, page, button)
        return found[0] if found is not None and found[0] in _LINKS else None

    def _candidates(self, title_id: str, role: Role) -> list[_Candidate]:
        """The buttons at the end of the pages of ``title_id`` that may be its link of ``role``:
        the best first.
        """
        page = self.all_sets[title_id][0 if role is Role.PREVIOUS else -1]
        found: list[_Candidate] = []
        for button in page.buttons():
            if not crosses(self.project, page, button) or self._direction(page, button) is not role:
                continue
            target = self.project.get_menu(button.actions[0].menu_id)
            assert target is not None and target.chapter_pages is not None
            other = target.chapter_pages.title_id
            end = self.all_sets[other][-1 if role is Role.PREVIOUS else 0]
            rank = _rank(page, button, role)
            if target.id == end.id and rank is not None:
                found.append(_Candidate(rank, button.id, other, button.label in link_words(role)))
        return sorted(found, key=lambda candidate: candidate.rank)

    def _answered(self, title_id: str, role: Role, candidate: _Candidate) -> bool:
        """Whether the title that ``candidate`` leads to has a link back, one of the two at least
        with the words of the generator: two buttons of the user's that answer each other are not
        a series.
        """
        back = Role.NEXT if role is Role.PREVIOUS else Role.PREVIOUS
        return any(
            link.other == title_id and (link.worded or candidate.worded)
            for link in self._ends[candidate.other, back]
        )

    def _members(self) -> list[str]:
        start = {t for t, pages in self.sets.items() if not has_back(self.project, pages)}
        main = self.project.main_menu()
        if main is not None and main.chapter_pages is not None:
            start.add(main.chapter_pages.title_id)
        joined: dict[str, set[str]] = {title_id: set() for title_id in self.sets}
        for (title_id, role), candidates in self._ends.items():
            for candidate in candidates:
                if (
                    title_id in joined
                    and candidate.other in joined
                    and self._answered(title_id, role, candidate)
                ):
                    joined[title_id].add(candidate.other)
                    joined[candidate.other].add(title_id)
        found: set[str] = set()
        todo = [title_id for title_id in start if title_id in self.sets]
        while todo:
            title_id = todo.pop()
            if title_id not in found:
                found.add(title_id)
                todo.extend(joined[title_id])
        return [title_id for title_id in self.sets if title_id in found]

    def _crossing_links(self) -> set[tuple[str, str]]:
        """The links that cross to another title, by (page, button)."""
        place = {title_id: index for index, title_id in enumerate(self.members)}
        # The titles that each one leads on to, where the two answer each other.
        onward: dict[str, set[str]] = {}
        for (title_id, role), candidates in self._ends.items():
            for candidate in candidates:
                if self._answered(title_id, role, candidate):
                    first, second = _in_reading_order(title_id, candidate.other, role)
                    onward.setdefault(first, set()).add(second)
        self._onward = onward
        found: set[tuple[str, str]] = set()
        for title_id in [*self.members, *self._left]:
            for role in _LINKS:
                for candidate in self._ends[title_id, role]:
                    if title_id in place and candidate.other in place:
                        first, second = _in_reading_order(title_id, candidate.other, role)
                        if place[second] != place[first] + 1:
                            # Not the neighbor: a title that was put elsewhere since, but not a
                            # button that leads back round, which is a loop of the user's.
                            if not self._answered(title_id, role, candidate):
                                continue
                            if place[first] > place[second] and _reaches(onward, second, first):
                                continue
                    elif not (
                        {title_id, candidate.other} & self._left
                        and self._answered(title_id, role, candidate)
                    ):
                        continue  # pages that a removed title left: only their links both ways
                    page = self.all_sets[title_id][0 if role is Role.PREVIOUS else -1]
                    found.add((page.id, candidate.button_id))
                    break
        return found

    def _lost_links(self) -> set[tuple[str, str]]:
        """In the series, the links to a page that was deleted, by (page, button)."""
        found: set[tuple[str, str]] = set()
        for title_id in self.members:
            for page in self.sets[title_id]:
                leading: set[Role] = set()
                lost: dict[Role, tuple[int, str]] = {}
                for button in page.buttons():
                    role = self._direction(page, button)
                    if role is None:
                        continue
                    rank = _rank(page, button, role)
                    if crosses(self.project, page, button):
                        if (page.id, button.id) in self._crossing:
                            leading.add(role)
                    elif self.project.get_menu(button.actions[0].menu_id) is not None:
                        if rank is not None:  # not a button of the user's to another page
                            leading.add(role)
                    elif rank is not None and (role not in lost or rank < lost[role][0]):
                        lost[role] = (rank, button.id)
                found |= {
                    (page.id, button_id) for r, (_, button_id) in lost.items() if r not in leading
                }
        return found


def _rank(page: Menu, button: Button, role: Role) -> int | None:
    """How much ``button`` of ``page`` looks like the link of ``role`` that the generator makes:
    0 where it puts it and with its words, 1 where it puts it, 2 with its words; ``None``: neither.
    """
    rect, made = button.rect, link_rect(role, page.resolution)
    placed = all(
        abs(here - there) <= _NEAR
        for here, there in (
            (rect.x, made.x),
            (rect.y, made.y),
            (rect.width, made.width),
            (rect.height, made.height),
        )
    )
    if button.label in link_words(role):
        return 0 if placed else 2
    return 1 if placed else None


def _in_reading_order(title_id: str, other: str, role: Role) -> tuple[str, str]:
    """The two titles that a link joins, the one that is read first given first: ``role`` is that
    of the button of ``title_id`` that leads to ``other``.
    """
    return (title_id, other) if role is Role.NEXT else (other, title_id)


def _reaches(onward: Mapping[str, set[str]], start: str, goal: str) -> bool:
    """Whether the links of ``onward`` lead from ``start`` to ``goal``."""
    seen: set[str] = set()
    todo = [start]
    while todo:
        title_id = todo.pop()
        if title_id == goal:
            return True
        if title_id not in seen:
            seen.add(title_id)
            todo.extend(onward.get(title_id, ()))
    return False


def link_role(project: Project, page: Menu, button: Button) -> Role | None:
    """``Role.PREVIOUS`` or ``Role.NEXT`` if ``button`` of the chapter page ``page`` is a link of
    the chapter menus, ``None`` for every other button (:meth:`SeriesLinks.role`, which a caller
    that asks about many buttons uses directly).
    """
    return SeriesLinks(project).role(page, button)


def series_members(project: Project) -> list[str]:
    """The titles (ids, in the order of the project) whose chapter pages make the series: those
    whose pages have no button that goes back, the one whose page is the main menu, and those
    linked both ways to one of these.
    """
    return SeriesLinks(project).members


def series_neighbors(project: Project, title_id: str) -> tuple[Menu | None, Menu | None]:
    """The pages of other titles that the first and the last page of the title ``title_id`` lead
    to in the series: the last page of the title of the series before it and the first page of the
    one after it, in the order of the titles (``None`` where there is none).
    """
    return SeriesLinks(project).neighbors(title_id)


def is_blank_menu(menu: Menu) -> bool:
    """A menu as a new project has it: nothing on it, no music, the default background. It may
    have an end (``Menu.end_action``): without a button it is no menu of a disc all the same.
    """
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
    gets its main menu ``top_menu_id``, the titles of ``end_actions`` and the menus of
    ``menu_end_actions`` their end, the disc its start ``first_play`` (``None``: each stays as it
    is, but for a menu, which no longer ends), the main menu ``top_menu_id`` the end
    ``top_menu_end`` of the menu that it replaces, and the menu ``remove_menu_id`` goes.
    """

    title_id: str
    pages: tuple[Menu, ...]
    edits: tuple[PageEdit, ...] = ()
    top_menu_id: str | None = None
    end_actions: tuple[tuple[str, Action], ...] = ()
    menu_end_actions: tuple[tuple[str, Action | None], ...] = ()
    first_play: Action | None = None
    remove_menu_id: str | None = None
    #: What followed the empty main menu that goes, and the length that the new main menu gets for
    #: it (``None``: automatic); ``None``: that menu keeps what it has.
    top_menu_end: tuple[Action, int | None] | None = None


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
    it (that of a new project); the start of the disc and the ends of the titles and of the menus
    that named it go to the main menu, and what followed it (its ``end_action``) follows the new
    main menu, if that one has no end of its own. A main menu with content stays, but nothing
    leads to it. ``ChapterMenuError`` as :func:`~bdstyler.core.chapter_menus.chapter_pages`.
    """
    options = options or ChapterMenuOptions()
    if not options.standalone:
        pages = chapter_pages(project, title_id, options, measure=measure)
        return ChapterMenuGeneration(title_id, tuple(pages))
    reason = refusal(project, title_id, standalone=True)
    if reason is not None:
        raise ChapterMenuError(reason)
    series = SeriesLinks(project)
    before, after = series.neighbors(title_id)
    pages = chapter_pages(
        project,
        title_id,
        options,
        measure=measure,
        before=before.id if before is not None else None,
        after=after.id if after is not None else None,
    )

    sets = series.sets
    members = {*series.members, title_id}
    order = [title.id for title in project.titles if title.id in members]
    ends = {key: (sets[key][0].id, sets[key][-1].id) for key in order if key != title_id}
    ends[title_id] = (pages[0].id, pages[-1].id)
    changed: dict[str, Menu] = {}  # copies of the menus that the plan changes, by id
    for index, key in enumerate(order):
        if key == title_id:
            continue
        earlier = ends[order[index - 1]][1] if index > 0 else None
        later = ends[order[index + 1]][0] if index + 1 < len(order) else None
        _join(series, sets[key], Role.PREVIOUS, earlier, changed)
        _join(series, sets[key], Role.NEXT, later, changed)

    main = project.main_menu()
    replaced = main if main is not None and main.chapter_pages is None else None
    removed = replaced.id if replaced is not None and is_blank_menu(replaced) else None
    top_menu_end = None
    if removed is not None:
        assert replaced is not None
        _retarget(project, removed, changed)
        top = ends[order[0]][0]
        new_main = next((page for page in pages if page.id == top), None) or project.get_menu(top)
        assert new_main is not None
        top_menu_end = _passed_on_end(project, replaced, new_main, gone={removed})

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
        menu_end_actions=_menu_ends(
            project,
            lambda menu: (
                replaced is not None
                and menu.id != replaced.id
                and menu.end_action is not None
                and named(menu.end_action)
            ),
            ends[order[0]][0],
        ),
        first_play=main_menu_start() if named(project.first_play) else None,
        remove_menu_id=removed,
        top_menu_end=top_menu_end,
    )


def apply_generation(project: Project, plan: ChapterMenuGeneration) -> None:
    """Does ``plan`` (made for ``project`` as it is) to ``project``."""
    for page in plan.pages:
        project.add_menu(copy.deepcopy(page))
    _apply(
        project,
        plan.edits,
        plan.end_actions,
        plan.menu_end_actions,
        plan.first_play,
        plan.top_menu_id,
        plan.top_menu_end,
    )
    if plan.remove_menu_id is not None:
        project.remove_menu(plan.remove_menu_id)


def _join(
    series: SeriesLinks,
    pages: list[Menu],
    role: Role,
    target: str | None,
    changed: dict[str, Menu],
) -> None:
    """The link of ``role`` at the end of the pages of a title (``pages``, in reading order) leads
    to ``target``: a button is added where there is none, and the one there is taken away where
    there is no page to go to (``None``).
    """
    project = series.project
    original = pages[0] if role is Role.PREVIOUS else pages[-1]
    page = changed.get(original.id) or copy.deepcopy(original)
    links = {b.id for b in original.buttons() if series.role(original, b) is role}
    if target is None:
        page.elements = [element for element in page.elements if element.id not in links]
    elif links:
        for button in page.buttons():
            if button.id in links:
                button.actions[0].menu_id = target
    else:
        button = _new_link(series, pages, page, role, target)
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


def _new_link(
    series: SeriesLinks, pages: list[Menu], page: Menu, role: Role, target: str
) -> Button:
    """The button of ``role`` that the page ``page`` of a title gets: where the generator puts it,
    with the look of the link of that kind that the pages of the title have (and its text), else
    of their other link, else of the buttons of the page.
    """
    made = link_button(look_of(page), role, target)
    if page.resolution is not MenuResolution.HD_1080:
        holder = Menu(resolution=MenuResolution.HD_1080, elements=[made])
        made = scaled_menu(holder, page.resolution).buttons()[0]
    links = [
        (other, button, found)
        for other in pages
        for button in other.buttons()
        if (found := series.role(other, button)) is not None
    ]
    same = next((link for link in links if link[2] is role), None)
    donor = same or next(iter(links), None)
    if donor is None:
        donor = next(((page, button, role) for button in page.buttons()), None)
    if donor is not None:
        source_page, source, _ = donor
        if source_page.resolution is not page.resolution:
            source = scaled_menu(source_page, page.resolution).get_button(source.id) or source
        size = made.font.size
        made.style, made.font = copy.deepcopy(source.style), copy.deepcopy(source.font)
        chapter = bool(source.actions) and source.actions[0].kind in _TITLE_KINDS
        if chapter or source.active_label() is not None:
            made.font.size = size  # not the letters made small for the names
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
    ``end_actions`` and the menus of ``menu_end_actions`` their end, the disc its start
    ``first_play`` (``None``: each stays as it is, but for a menu, which no longer ends), the main
    menu ``top_menu_id`` the end ``top_menu_end`` of the page that it replaces, and then the menus
    ``pages`` go.
    """

    pages: tuple[str, ...] = ()
    #: Pages of removed titles that stay, a button of the user's being on them.
    kept: tuple[str, ...] = ()
    edits: tuple[PageEdit, ...] = ()
    top_menu_id: str | None = None
    end_actions: tuple[tuple[str, Action], ...] = ()
    menu_end_actions: tuple[tuple[str, Action | None], ...] = ()
    first_play: Action | None = None
    #: What followed the main menu that goes, and the length that the new main menu gets for it
    #: (``None``: automatic); ``None``: that menu keeps what it has.
    top_menu_end: tuple[Action, int | None] | None = None


def plan_series_removal(project: Project, removed: Collection[str]) -> SeriesRemoval:
    """What goes with the titles ``removed`` (ids) if their chapter pages are part of the series
    (``project`` is not changed; the titles themselves are not removed). Their pages go, unless a
    button of the user's is on one (it stays in the series then); the links of the pages around
    them join the titles before and after; if the main menu goes, the first page that is left takes
    its place, and what followed it (its ``end_action``) follows that page, unless the page has an
    end of its own or the end played a title of ``removed`` or showed a page that goes or that page
    itself (it is lost then). The titles, the menus (at their end) and the start of the disc that
    showed a page that goes show the main menu, and when no menu at all is left, the start of the
    disc plays the first title that stays. A button of the user's that showed a page that goes is
    left as it is, without a destination.
    """
    removed = set(removed)
    series = SeriesLinks(project)
    sets, members = series.sets, series.members
    leaving: set[str] = set()
    kept: list[str] = []
    for title_id in members:
        if title_id not in removed:
            continue
        for page in sets[title_id]:
            only = all(
                _leads_to(button, removed) or series.role(page, button) is not None
                for button in page.buttons()
            )
            if only:
                leaving.add(page.id)
            else:
                kept.append(page.id)
    if not leaving:
        return SeriesRemoval(kept=tuple(kept))

    changed: dict[str, Menu] = {}
    for pages in series.all_sets.values():
        for page in pages:
            if page.id not in leaving:
                _route_around(series, page, leaving, changed)

    main = project.main_menu()
    top = None
    first_play = None
    if main is not None and main.id in leaving:
        left = [p.id for key in members for p in sets[key] if p.id not in leaving]
        left = left or [menu.id for menu in project.menus if menu.id not in leaving]
        top = left[0] if left else None
    top_menu_end = None
    if top is not None:
        new_main = project.get_menu(top)
        assert main is not None and new_main is not None
        top_menu_end = _passed_on_end(project, main, new_main, gone=leaving, removed=removed)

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
    main_after = top or (main.id if main is not None and main.id not in leaving else None)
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
        menu_end_actions=_menu_ends(
            project,
            lambda menu: (
                menu.id not in leaving and menu.end_action is not None and shows(menu.end_action)
            ),
            main_after,
        ),
        first_play=first_play,
        top_menu_end=top_menu_end,
    )


def _passed_on_end(
    project: Project,
    old: Menu,
    new: Menu,
    *,
    gone: Collection[str],
    removed: Collection[str] = (),
) -> tuple[Action, int | None] | None:
    """What followed the main menu ``old``, and the length that it was shown for, for ``new``,
    which takes its place while the menus ``gone`` and the titles ``removed`` go. ``None``: ``new``
    keeps what it has, because it has an end of its own, or ``old`` had none that can follow it:
    one that plays a removed title, or shows a menu that goes or ``new`` itself.

    The length goes with the end (:func:`carried_length`), even when none was chosen: what a still
    menu has left from an end that it no longer has would count.
    """
    ending = project.end_of_menu(old)
    if ending is None or ending.title_id in removed:
        return None
    here = {new.id, *gone}  # showing one of these from ``new``, once main, shows it again
    if ending.kind is ActionKind.JUMP_MENU and ending.menu_id in here:
        return None
    own = new.end_action
    if own is not None and not (
        own.kind is ActionKind.JUMP_MENU and (own.menu_id is None or own.menu_id in here)
    ):
        return None
    return copy.deepcopy(ending), carried_length(old, new)


def carried_length(old: Menu, new: Menu) -> int | None:
    """The length with which ``new`` takes over the end of ``old``, so that it comes about as long
    after the menu appears: the one chosen for ``old``; without one, automatic again, or, from a
    still menu to one that moves or back, what ``old`` was shown for: 60 s for a still menu,
    5 minutes, the shortest automatic length, for one that moves.
    """
    if old.clip_duration_ms is not None or old.moves == new.moves:
        return old.clip_duration_ms
    return DEFAULT_END_AFTER_MS if new.moves else AUTOMATIC_END_AFTER_MS


def _menu_ends(
    project: Project, changes: Callable[[Menu], bool], main_id: str | None
) -> tuple[tuple[str, Action | None], ...]:
    """The new end of the menus of ``changes``, whose end showed a menu that the main menu
    ``main_id`` takes the place of: the main menu, and none for the main menu itself, which would
    show itself.
    """
    return tuple(
        (menu.id, None if menu.id == main_id else main_menu_start())
        for menu in project.menus
        if changes(menu)
    )


def apply_series_removal(project: Project, removal: SeriesRemoval) -> None:
    """Does ``removal`` (made for ``project`` as it is) to ``project``; the titles are removed
    by the caller.
    """
    _apply(
        project,
        removal.edits,
        removal.end_actions,
        removal.menu_end_actions,
        removal.first_play,
        removal.top_menu_id,
        removal.top_menu_end,
    )
    for menu_id in removal.pages:
        project.remove_menu(menu_id)
    if project.top_menu_id in removal.pages:
        project.top_menu_id = project.menus[0].id if project.menus else None


def _leads_to(button: Button, removed: set[str]) -> bool:
    return any(a.leads_only_to(removed) for a in button.actions)


def _route_around(
    series: SeriesLinks, page: Menu, leaving: set[str], changed: dict[str, Menu]
) -> None:
    """The links of ``page`` that lead to a page that goes lead to the next one that stays, or are
    taken away where there is none (the end of the series).
    """
    copied: Menu | None = None
    for button in page.buttons():
        role = series.role(page, button)
        if role is None or button.actions[0].menu_id not in leaving:
            continue
        target = _beyond(series, button.actions[0].menu_id, role, leaving)
        copied = copied or copy.deepcopy(page)
        if target is None or target == page.id:
            copied.elements = [e for e in copied.elements if e.id != button.id]
        else:
            found = copied.get_button(button.id)
            assert found is not None
            found.actions[0].menu_id = target
    if copied is not None:
        changed[page.id] = copied


def _beyond(series: SeriesLinks, start: str | None, role: Role, leaving: set[str]) -> str | None:
    """The page reached from ``start`` with the links of ``role`` through the pages that go;
    ``None`` if there is none.
    """
    project = series.project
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
                if series.role(page, button) is role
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
    menu_end_actions: tuple[tuple[str, Action | None], ...],
    first_play: Action | None,
    top_menu_id: str | None,
    top_menu_end: tuple[Action, int | None] | None,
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
    for menu_id, ending in menu_end_actions:
        menu = project.get_menu(menu_id)
        if menu is None:
            raise KeyError(menu_id)
        menu.end_action = copy.deepcopy(ending)
    if first_play is not None:
        project.first_play = copy.deepcopy(first_play)
    if top_menu_id is not None:
        project.top_menu_id = top_menu_id
    if top_menu_end is not None:
        main = project.main_menu()
        assert main is not None
        ending, length = top_menu_end
        main.end_action = copy.deepcopy(ending)
        main.clip_duration_ms = length
