"""The update of the chapter menu of a title (since 2.2.0, no Qt).

The chapters of a title change after its pages were generated (:mod:`bdstyler.core.chapter_menus`):
one is added, deleted, renamed, moved. :func:`plan_update` says what to do to bring the pages up to
date and changes nothing; :func:`apply_update` does it to a project (the desktop application
turns the same plan into commands of its history, as one step). The plan is the difference between
the pages as they are and the pages as the generator would lay them out now, kept to the buttons
that the generator made:

* **What is rewritten**: the buttons that play a chapter or the start of the title, and those
  that go to the page before and the page after (recognised by what they do,
  :func:`~bdstyler.models.chapter_pages.button_role`; a button made by hand with such an action,
  on such a page, counts as generated). The *n*-th of them on a page is the *n*-th cell of the
  grid of that page: it gets the action, the place and, when the name of the chapter changed, the
  label of that cell. The pages are taken in the order of the chapters they play, wherever the
  list of menus puts them (:func:`~bdstyler.models.chapter_pages.reading_order`): pages are
  added after the last one, or taken away from the end, as the chapters need; the links between
  the pages are made again, and the arrows of a page whose buttons changed (those of its
  generated buttons) are computed again.
* **What stays**: the decorations, the texts and the heading, the background, the music, the
  guides, the name of every page, the buttons made by hand and the button that goes back (its
  target is the choice of whoever generated the pages, an update has none to offer), and the look
  of every button that stays: a button that was restyled keeps its look. A button that is new takes
  the look of the one that has its rank on the page before, else of the first one of the pages;
  a page that is new has the background and the heading of the last page, and the button that
  goes back of the first one.
* **What an update keeps from the person who made the pages**: a label that shows what its chapter
  is called, whole or cut short, in any language of the interface (a chapter that has no name is
  "Chapitre n" in the language of the interface that made it), and the moment of a thumbnail that
  falls inside its chapter. A label that was cut short stays as it was cut, wherever that was,
  unless nothing but "…" is left of it and some of the name fits.

The label of a button is cut with the ``measure`` that the caller gives, as the generator does.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass
from typing import Any

from bdstyler.core.chapter_menus import (
    ELLIPSIS,
    ChapterMenuError,
    ChapterMenuOptions,
    Draft,
    Item,
    TextMeasure,
    draft_pages,
    estimated_width,
    item_label,
    look_of,
    page_name,
    refusal,
)
from bdstyler.core.disc_start import start_after_menu_removal
from bdstyler.core.menu_scaling import scaled_menu
from bdstyler.core.navigation import auto_navigation
from bdstyler.core.page_layout import finish
from bdstyler.i18n import trc
from bdstyler.models import (
    ActionKind,
    Button,
    ElementBase,
    Menu,
    MenuResolution,
    Project,
    Rect,
    Role,
    Title,
    button_role,
    label_matches,
    new_id,
    pages_of,
    reading_order,
)

__all__ = [
    "ChapterMenuUpdate",
    "FieldChange",
    "PageEdit",
    "apply_update",
    "plan_update",
]

#: The fields of a button that an update changes.
_FIELDS = ("label", "actions", "rect", "navigation", "thumbnail_title_id", "thumbnail_time_ms")
_GRID = (Role.CHAPTER, Role.FROM_START)
#: What the chapter buttons do.
_PLAYS = (ActionKind.JUMP_TITLE, ActionKind.PLAY_CHAPTER)


@dataclass(frozen=True, slots=True)
class FieldChange:
    """``element_id`` of a page gets ``value`` in its field ``field``."""

    element_id: str
    field: str
    value: Any


@dataclass(frozen=True, slots=True)
class PageEdit:
    """What changes in a page that stays: the buttons to take away (by id), the buttons to put in
    (with their place among the elements of the page as it ends up, in increasing order), the
    fields that change, and the default button if it is another one.
    """

    menu_id: str
    remove: tuple[str, ...] = ()
    add: tuple[tuple[int, Button], ...] = ()
    changes: tuple[FieldChange, ...] = ()
    set_default: bool = False
    default_button_id: str | None = None


@dataclass(frozen=True, slots=True)
class ChapterMenuUpdate:
    """What brings the pages of a title up to date, to be done in this order: take away the pages
    ``remove_pages`` (by id, the last one first), put in ``add_pages`` (each with its place among
    the menus of the project, in increasing order), then the edit of each page that changes.
    """

    title_id: str
    add_pages: tuple[tuple[int, Menu], ...] = ()
    remove_pages: tuple[str, ...] = ()
    edits: tuple[PageEdit, ...] = ()

    @property
    def is_empty(self) -> bool:
        """Whether the pages are up to date: there is nothing to do."""
        return not (self.add_pages or self.remove_pages or self.edits)


def plan_update(
    project: Project, title_id: str, *, measure: TextMeasure | None = None
) -> ChapterMenuUpdate:
    """What to do to bring the pages of the chapter menu of ``title_id`` up to date with its
    chapters; ``project`` is not changed. ``ChapterMenuError`` if it cannot be done
    (:func:`~bdstyler.core.chapter_menus.refusal`: the title has no pages, no video, or fewer than
    two chapters).
    """
    reason = refusal(project, title_id, replacing=True)
    if reason is not None:
        raise ChapterMenuError(reason)
    title = project.get_title(title_id)
    assert title is not None
    return _Planner(project, title, measure or estimated_width).plan()


def apply_update(project: Project, plan: ChapterMenuUpdate) -> None:
    """Does ``plan`` (made for ``project`` as it is) to ``project``. A page that goes was the start
    of the disc, or its main menu: the main menu takes over, as when a menu is deleted.
    """
    for menu_id in plan.remove_pages:
        start = start_after_menu_removal(project, menu_id)
        project.remove_menu(menu_id)
        if project.top_menu_id == menu_id:
            project.top_menu_id = project.menus[0].id if project.menus else None
        if start is not None:
            project.first_play = start
    for index, page in plan.add_pages:
        project.add_menu(copy.deepcopy(page), index)
    for edit in plan.edits:
        menu = project.get_menu(edit.menu_id)
        if menu is None:
            raise KeyError(edit.menu_id)
        _apply(menu, edit)


def _apply(menu: Menu, edit: PageEdit) -> None:
    gone = set(edit.remove)
    menu.elements = [element for element in menu.elements if element.id not in gone]
    for button in menu.buttons():
        for button_id in gone:
            button.navigation.clear_target(button_id)
    if menu.default_button_id in gone:
        menu.default_button_id = None
    for index, button in edit.add:
        menu.elements.insert(index, copy.deepcopy(button))
    for change in edit.changes:
        element = menu.get_element(change.element_id)
        if element is None:
            raise KeyError(change.element_id)
        setattr(element, change.field, copy.deepcopy(change.value))
    if edit.set_default:
        menu.default_button_id = edit.default_button_id


class _Planner:
    """One update: the pages as they are (``pages``, not changed), and what they become."""

    def __init__(self, project: Project, title: Title, measure: TextMeasure) -> None:
        self.project, self.title, self.measure = project, title, measure
        #: The pages, in the order of their chapters (not of the list of menus, which the user
        #: may have put in another order): the n-th page gets the n-th share of the chapters.
        self.pages = reading_order(pages_of(project, title.id))
        marker = self.pages[0].chapter_pages
        assert marker is not None
        self.role: dict[tuple[str, str], tuple[Role, int | None]] = {}
        for page in self.pages:
            for button in page.buttons():
                found = button_role(project, page, button)
                if found is not None:
                    self.role[page.id, button.id] = found
        #: The chapter buttons of each page, in order: the n-th is the n-th cell of the grid.
        self.grid = [
            [button for button in page.buttons() if self._role(page, button) in _GRID]
            for page in self.pages
        ]
        #: Whether a chapter button already reads the short name of the play-from-start button
        #: (its chapter is called that): two buttons that read alike are then not new.
        short = trc("bouton de menu", "Début").casefold()
        self.short_taken = any(
            " ".join(button.label.split()).casefold() == short
            for page, grid in zip(self.pages, self.grid, strict=True)
            for button in grid
            if self._role(page, button) is Role.CHAPTER
        )
        first = next((grid[0] for grid in self.grid if grid), None)
        #: The first chapter button shows a picture of the video: so do all the others.
        self.shows = first is not None and first.thumbnail_title_id is not None
        self.options = ChapterMenuOptions(
            columns=marker.columns, rows=marker.rows, thumbnails=self.shows
        )
        self.look = look_of(scaled_menu(self.pages[-1], MenuResolution.HD_1080))
        self.drafts: dict[MenuResolution, list[Draft]] = {}
        self.added: set[str] = set()  # the buttons that the update puts in
        self.names = {menu.name for menu in project.menus}  # the names that the pages cannot take

    # -- what there is ------------------------------------------------------------------
    def _role(self, page: Menu, element: ElementBase) -> Role | None:
        found = self.role.get((page.id, element.id))
        return found[0] if found is not None else None

    def _ideal(self, resolution: MenuResolution) -> list[Draft]:
        """The pages as the generator lays them out now, in the size ``resolution``."""
        if resolution not in self.drafts:
            self.drafts[resolution] = draft_pages(
                self.title, self.look, self.options, resolution, self.measure
            )
        return self.drafts[resolution]

    def _wanted(self) -> list[Draft]:
        return self._ideal(self.project.disc.menu_resolution)

    def _find(self, *roles: Role, pages: list[Menu] | None = None) -> tuple[Menu, Button] | None:
        """The first button of the pages that has one of these roles."""
        for page in self.pages if pages is None else pages:
            for button in page.buttons():
                if self._role(page, button) in roles:
                    return page, button
        return None

    def _look_of_rank(self, rank: int, before: int) -> tuple[Menu, Button] | None:
        """The button whose look the chapter button of rank ``rank`` takes when it is new: the
        one that has that rank on the nearest page before, else the first button that was made.
        """
        for index in range(min(before, len(self.pages)) - 1, -1, -1):
            if len(self.grid[index]) > rank:
                return self.pages[index], self.grid[index][rank]
        return self._find(*_GRID) or self._find(*Role)

    def _look_of_role(self, role: Role, number: int) -> tuple[Menu, Button] | None:
        """The button whose look a new button of navigation takes: the first of its kind on the
        pages, else the one that goes back (on its own page, else on any), else the first button
        that was made.
        """
        own = self.pages[number : number + 1]
        return (
            self._find(role)
            or self._find(Role.BACK, pages=own)
            or self._find(Role.BACK)
            or self._find(*_GRID)
            or self._find(*Role)
        )

    def _style(self, button: Button, donor: tuple[Menu, Button] | None, menu: Menu) -> None:
        """``button``, of ``menu``, takes the style and the font of ``donor`` (a button of a page,
        taken to the size of ``menu``).
        """
        if donor is None:
            return
        page, source = donor
        if page.resolution is not menu.resolution:
            source = scaled_menu(page, menu.resolution).get_button(source.id) or source
        size = button.font.size
        button.style = copy.deepcopy(source.style)
        button.font = copy.deepcopy(source.font)
        if button.actions[0].kind is ActionKind.JUMP_MENU and source.actions[0].kind in _PLAYS:
            # an arrow styled on a chapter button: the letters of those may have been made
            # small for their names, which an arrow does not have
            button.font.size = size

    def _arrival(self, made: Button, donor: tuple[Menu, Button] | None, menu: Menu) -> Button:
        """The button ``made`` by the generator, new in the page ``menu``, with a look."""
        button = copy.deepcopy(made)
        button.id = new_id()
        self.added.add(button.id)
        self._style(button, donor, menu)
        return button

    # -- the buttons that stay ------------------------------------------------------------
    def _cut(self, button: Button, item: Item) -> None:
        button.label = item_label(button, item, self.measure)

    def _rewrite(self, button: Button, item: Item, cell: Rect, was: Role | None) -> None:
        """The chapter button ``button`` becomes the one that ``item`` asks for, in ``cell``."""
        if button.actions != [item.action]:
            button.actions = [copy.copy(item.action)]
        button.rect = cell
        if self.shows:  # first: under a picture, names are drawn smaller
            self._thumbnail(button, item)
        if item.action.kind is ActionKind.JUMP_TITLE:
            keep = was is Role.FROM_START  # whoever worded that button knew what it says
            # but not the short name that BDStyler writes, once a chapter comes to be called that
            keep = keep and (
                item.short != ""
                or self.short_taken
                or button.label != trc("bouton de menu", "Début")
            )
        else:
            keep = label_matches(self.title, item.action.chapter_number, button.label)
            keep = keep and not self._bare(button, item)
        if not keep:
            self._cut(button, item)

    def _bare(self, button: Button, item: Item) -> bool:
        """Whether the label of ``button`` is nothing but "…" and some of the name of its chapter
        fits now. A label that was cut short is otherwise left as it is, wherever it was cut:
        which letter that is depends on the measure of whoever cut it.
        """
        if button.label != ELLIPSIS:
            return False
        return item_label(button, item, self.measure) != ELLIPSIS

    def _thumbnail(self, button: Button, item: Item) -> None:
        """A picture of the video where there is none; its instant is moved when it is no longer
        within the chapter (a thumbnail that the user chose inside it stays).
        """
        if button.thumbnail_title_id is None:
            button.thumbnail_title_id = self.title.id
            button.thumbnail_time_ms = item.instant_ms
        elif button.thumbnail_title_id == self.title.id:
            time = button.thumbnail_time_ms
            if time < item.start_ms or (item.end_ms is not None and time >= item.end_ms):
                button.thumbnail_time_ms = item.instant_ms

    # -- a page that stays ------------------------------------------------------------------
    def _kept(self, number: int, ids: list[str]) -> Menu:
        """The page ``number`` as it will be; ``ids``: those of all the pages that there will be."""
        original = self.pages[number]
        page = copy.deepcopy(original)
        ideal = self._ideal(page.resolution)[number]
        buttons = [self._existing(page, button.id) for button in self.grid[number]]
        for rank, (item, made_id) in enumerate(zip(ideal.items, ideal.grid, strict=True)):
            made = ideal.menu.get_button(made_id)
            assert made is not None
            if rank < len(buttons):
                was = self._role(original, self.grid[number][rank])
                self._rewrite(buttons[rank], item, made.rect, was)
                continue
            button = self._arrival(made, self._look_of_rank(rank, number), page)
            self._cut(button, item)
            after = [e.id for e in page.elements].index(buttons[-1].id) + 1 if buttons else None
            page.elements.insert(
                self._before_navigation(original, page) if after is None else after, button
            )
            buttons.append(button)
        surplus = {button.id for button in buttons[len(ideal.items) :]}
        page.elements = [element for element in page.elements if element.id not in surplus]
        self._link(number, ids, original, page, ideal)
        self._arrows(original, page)
        return page

    @staticmethod
    def _existing(page: Menu, button_id: str) -> Button:
        button = page.get_button(button_id)
        assert button is not None
        return button

    def _before_navigation(self, original: Menu, page: Menu, *roles: Role) -> int:
        """Where the first button of navigation (of these roles; any) is among the elements of
        ``page``; the end if it has none.
        """
        wanted = roles or (Role.PREVIOUS, Role.BACK, Role.NEXT)
        return next(
            (i for i, e in enumerate(page.elements) if self._role(original, e) in wanted),
            len(page.elements),
        )

    def _link(self, number: int, ids: list[str], original: Menu, page: Menu, ideal: Draft) -> None:
        """The buttons of ``page`` that go to the page before and to the page after: it has them if
        it needs them, and they go where they should.
        """
        for role, target, made_id in (
            (Role.PREVIOUS, ids[number - 1] if number > 0 else None, ideal.previous),
            (Role.NEXT, ids[number + 1] if number + 1 < len(ids) else None, ideal.following),
        ):
            here = [b for b in page.buttons() if self._role(original, b) is role]
            if target is None:
                gone = {button.id for button in here}
                page.elements = [e for e in page.elements if e.id not in gone]
                continue
            for button in here:
                button.actions[0].menu_id = target
            if here:
                continue
            made = ideal.menu.get_button(made_id)
            assert made is not None
            button = self._arrival(made, self._look_of_role(role, number), page)
            button.actions[0].menu_id = target
            if role is Role.PREVIOUS:
                page.elements.insert(self._before_navigation(original, page, Role.BACK), button)
            else:
                page.elements.append(button)

    def _arrows(self, original: Menu, page: Menu) -> None:
        """The arrows of the generated buttons of a page where a button was put in, taken away or
        moved are computed again (those of the others are left as they are); nothing leads to a
        button that is gone, and the first chapter is the default button if that one is gone.
        """
        before = {element.id: element for element in original.elements}
        gone = set(before) - {element.id for element in page.elements}
        for button in page.buttons():
            for button_id in gone:
                button.navigation.clear_target(button_id)
        if (
            gone
            or self.added & {e.id for e in page.elements}
            or any(b.id in before and before[b.id].rect != b.rect for b in page.buttons())
        ):
            arrows = auto_navigation(page.buttons())
            for button in page.buttons():
                if button.id in self.added or self._role(original, button) is not None:
                    button.navigation = arrows[button.id]
        if original.default_button_id in gone:
            buttons = page.buttons()
            chapters = [b for b in buttons if self._role(original, b) in _GRID]
            first = chapters or buttons
            page.default_button_id = first[0].id if first else None

    # -- a page that comes ------------------------------------------------------------------
    def _new(self, number: int, ids: list[str]) -> Menu:
        """The page ``number`` (it did not exist), with the background and the heading of the last
        page, the look of the buttons that the pages have, and the button that goes back of the
        first page.
        """
        ideal = self._wanted()[number]
        page = ideal.menu
        page.name = self._free_name(number)
        for rank, (item, grid_id) in enumerate(zip(ideal.items, ideal.grid, strict=True)):
            button = self._existing(page, grid_id)
            self._style(button, self._look_of_rank(rank, len(self.pages)), page)
            self._cut(button, item)
        after = ids[number + 1] if number + 1 < len(ids) else None
        links: list[tuple[Role, str | None, str | None]] = [
            (Role.PREVIOUS, ideal.previous, ids[number - 1]),
            (Role.NEXT, ideal.following, after),
        ]
        for role, button_id, target in links:
            if button_id is not None:
                button = self._existing(page, button_id)
                self._style(button, self._look_of_role(role, number), page)
                button.actions[0].menu_id = target
        back = self._back()
        if back is not None:
            copied = copy.deepcopy(back)
            copied.id, copied.group_id = new_id(), None
            index = next(i for i, e in enumerate(page.elements) if e.id == ideal.back)
            page.elements[index] = copied
        return finish(page)

    def _free_name(self, number: int) -> str:
        """The name of the page ``number`` that comes: the next number that no menu of the project
        has in its name already (a page that the user deleted leaves the numbers of the others as
        they are, and the pages must be told apart).
        """
        counted = number + 1
        while (name := page_name(self.title, counted)) in self.names:
            counted += 1
        self.names.add(name)
        return name

    def _back(self) -> Button | None:
        """The button that goes back of the first page, else of the first that has one."""
        found = self._find(Role.BACK)
        if found is None:
            return None
        page, button = found
        if page.resolution is self.project.disc.menu_resolution:
            return button
        return scaled_menu(page, self.project.disc.menu_resolution).get_button(button.id) or button

    # -- the plan -----------------------------------------------------------------------------
    def plan(self) -> ChapterMenuUpdate:
        wanted = self._wanted()
        staying = min(len(wanted), len(self.pages))
        ids = [page.id for page in self.pages[:staying]] + [d.menu.id for d in wanted[staying:]]
        kept = [self._kept(number, ids) for number in range(staying)]
        edits = [edit for edit in map(self._edit, self.pages, kept) if edit is not None]
        new = [self._new(number, ids) for number in range(staying, len(wanted))]
        last = next(i for i, menu in enumerate(self.project.menus) if menu.id == self.pages[-1].id)
        return ChapterMenuUpdate(
            self.title.id,
            add_pages=tuple((last + 1 + n, menu) for n, menu in enumerate(new)),
            remove_pages=tuple(page.id for page in reversed(self.pages[staying:])),
            edits=tuple(edits),
        )

    @staticmethod
    def _edit(original: Menu, page: Menu) -> PageEdit | None:
        """What turns ``original`` into ``page``; ``None`` if nothing."""
        before = {element.id: element for element in original.elements}
        now = {element.id for element in page.elements}
        changes = []
        for element in page.elements:
            old = before.get(element.id)
            if isinstance(element, Button) and isinstance(old, Button):
                changes += [
                    FieldChange(element.id, name, copy.deepcopy(getattr(element, name)))
                    for name in _FIELDS
                    if getattr(element, name) != getattr(old, name)
                ]
        edit = PageEdit(
            original.id,
            remove=tuple(element_id for element_id in before if element_id not in now),
            add=tuple(
                (index, element)
                for index, element in enumerate(page.elements)
                if element.id not in before and isinstance(element, Button)
            ),
            changes=tuple(changes),
            set_default=page.default_button_id != original.default_button_id,
            default_button_id=page.default_button_id,
        )
        if edit.remove or edit.add or edit.changes or edit.set_default:
            return edit
        return None
