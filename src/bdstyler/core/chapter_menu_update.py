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
* **Labels apart from pictures** (``Button.label_rect``): the cell of the grid is what the button
  covers, picture and label together. A button that covers it already is left where it is;
  another one is laid out in it as it was in what it covered. A new button takes the arrangement
  of the first chapter button.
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
* **The series** (:mod:`bdstyler.core.chapter_series`): the links at the ends of the pages of a
  title that cross to the pages of another title stay. The one of the last page moves with it: the
  button itself, with its label and its look, goes to the page that is last once the update is done,
  and the page that was last gets a link to the next page of the title. The links of the other
  titles that led into these pages lead into them as they are then. Which buttons those links are
  is what :class:`~bdstyler.core.chapter_series.SeriesLinks` says: every other button that leads
  to another title is the user's, and stays as it is, as all of them do on pages with "Retour"
  buttons. Pages that have no button that goes back get none.

The label of a button is cut with the ``measure`` that the caller gives, as the generator does.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass
from fractions import Fraction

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
from bdstyler.core.chapter_series import SeriesLinks, crosses
from bdstyler.core.disc_start import main_menu_start, start_after_menu_removal
from bdstyler.core.menu_scaling import scale_length, scaled_menu
from bdstyler.core.page_edit import FieldChange, PageEdit, apply_edit, edit_of, settle_arrows
from bdstyler.core.page_layout import finish
from bdstyler.i18n import trc
from bdstyler.models import (
    Action,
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

_GRID = (Role.CHAPTER, Role.FROM_START)
#: What the chapter buttons do.
_PLAYS = (ActionKind.JUMP_TITLE, ActionKind.PLAY_CHAPTER)


@dataclass(frozen=True, slots=True)
class _Arrangement:
    """Where the picture and the label of a chapter button are in what it covers (its
    ``footprint``), for one whose label is apart from its picture.
    """

    width: int
    height: int
    picture: Rect  # from the corner of the footprint, as ``label``
    label: Rect


def _arrangement(button: Button) -> _Arrangement | None:
    label = button.active_label()
    if label is None:
        return None
    whole = button.footprint()
    return _Arrangement(
        whole.width,
        whole.height,
        button.rect.moved(-whole.x, -whole.y),
        label.moved(-whole.x, -whole.y),
    )


def _arrange(button: Button, cell: Rect, arrangement: _Arrangement) -> None:
    """Lays ``button`` out in ``cell`` as ``arrangement`` says, stretched to its size."""
    across = Fraction(cell.width, arrangement.width)
    down = Fraction(cell.height, arrangement.height)

    def stretched(rect: Rect) -> Rect:
        left, right = scale_length(rect.x, across), scale_length(rect.right, across)
        top, bottom = scale_length(rect.y, down), scale_length(rect.bottom, down)
        return Rect(left, top, max(1, right - left), max(1, bottom - top))

    picture, label = stretched(arrangement.picture), stretched(arrangement.label)
    button.rect = picture.moved(cell.x, cell.y)
    button.label_rect = label.moved(-picture.x, -picture.y)


def _placed_in(button: Button, cell: Rect) -> None:
    """Puts ``button``, which plays a chapter, in its ``cell`` of the grid: its box there, or, if
    its label is apart, the box and the label together, arranged as they are now.
    """
    arrangement = _arrangement(button)
    if arrangement is None:
        button.rect = cell
    elif button.footprint() != cell:
        _arrange(button, cell, arrangement)


@dataclass(frozen=True, slots=True)
class ChapterMenuUpdate:
    """What brings the pages of a title up to date, to be done in this order: take away the pages
    ``remove_pages`` (by id, the last one first), put in ``add_pages`` (each with its place among
    the menus of the project, in increasing order), then the edit of each page that changes, and
    the new end of each menu of ``menu_end_actions`` (``None``: it no longer ends).
    """

    title_id: str
    add_pages: tuple[tuple[int, Menu], ...] = ()
    remove_pages: tuple[str, ...] = ()
    edits: tuple[PageEdit, ...] = ()
    menu_end_actions: tuple[tuple[str, Action | None], ...] = ()

    @property
    def is_empty(self) -> bool:
        """Whether the pages are up to date: there is nothing to do."""
        return not (self.add_pages or self.remove_pages or self.edits or self.menu_end_actions)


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
    of the disc, or its main menu: the main menu takes over, as when a menu is deleted, and so it
    does at the end of the menus that led there.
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
        apply_edit(menu, edit)
    for menu_id, ending in plan.menu_end_actions:
        ended = project.get_menu(menu_id)
        if ended is None:
            raise KeyError(menu_id)
        ended.end_action = copy.deepcopy(ending)


class _Planner:
    """One update: the pages as they are (``pages``, not changed), and what they become."""

    def __init__(self, project: Project, title: Title, measure: TextMeasure) -> None:
        self.project, self.title, self.measure = project, title, measure
        #: The pages, in the order of their chapters (not of the list of menus, which the user
        #: may have put in another order): the n-th page gets the n-th share of the chapters.
        self.pages = reading_order(pages_of(project, title.id))
        marker = self.pages[0].chapter_pages
        assert marker is not None
        #: Which buttons are the links of the chapter menus, on these pages and on the others.
        self.series = SeriesLinks(project)
        self.role: dict[tuple[str, str], tuple[Role, int | None]] = {}
        for page in self.pages:
            for button in page.buttons():
                found = button_role(project, page, button)
                if found is None:
                    continue
                if (
                    found[0] in (Role.PREVIOUS, Role.NEXT)
                    and self.series.role(page, button) is None
                ):
                    found = (Role.BACK, None)  # a button of the user's, which no link moves
                self.role[page.id, button.id] = found
        #: The pages of other titles that the first and the last page lead to, in a series.
        self.before, self.after = self._neighbors()
        #: The button of the last page that leads to another title: it goes to the page that is
        #: last once the update is done.
        last = self.pages[-1]
        self.onward = next(
            (
                button
                for button in last.buttons()
                if crosses(project, last, button) and self._role(last, button) is Role.NEXT
            ),
            None,
        )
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
        #: How the first chapter button has its label apart from its picture, for the new buttons.
        self.arrangement = _arrangement(first) if first is not None else None
        self.options = ChapterMenuOptions(
            columns=marker.columns,
            rows=marker.rows,
            thumbnails=self.shows,
            standalone=self.series.is_standalone(title.id),
            # whatever the side (or inside, without room for it), the box of the whole button is
            # the cell: the ideal pages give the cells, and each button keeps, or takes from the
            # first, its own arrangement
            label_place="right" if self.arrangement is not None else "inside",
        )
        self.look = look_of(self.pages[-1])
        self.drafts: dict[MenuResolution, list[Draft]] = {}
        self.names = {menu.name for menu in project.menus}  # the names that the pages cannot take

    # -- the series -----------------------------------------------------------------------
    def _neighbors(self) -> tuple[str | None, str | None]:
        """The pages of other titles that the first and the last page lead to: those that they
        lead to now; else those whose links lead to them; else, for a title of the series, the
        pages next to them that a page that was deleted left with a link that leads nowhere, and
        that no third title led to; else those whose link led to a page that these pages have lost
        too (the titles were put in another order since); else the pages next to them with such a
        link. None of the last three is taken if it would close a loop of links.
        """
        first, last = self.pages[0], self.pages[-1]
        before = self._leading_from(first, Role.PREVIOUS) or self._leading_to(first, Role.NEXT)
        after = self._leading_from(last, Role.NEXT) or self._leading_to(last, Role.PREVIOUS)
        if (before is None or after is None) and self.title.id in self.series.members:
            earlier, later = self.series.neighbors(self.title.id)
            if before is None and earlier is not None and self._dangles(earlier, Role.NEXT):
                before = self._unlooped(earlier.id, Role.PREVIOUS, after)
            if after is None and later is not None and self._dangles(later, Role.PREVIOUS):
                after = self._unlooped(later.id, Role.NEXT, before)
            lost = {target for page in self.pages for target in self._dead_links(page)}
            before = before or self._led_into(lost, Role.NEXT, after)
            after = after or self._led_into(lost, Role.PREVIOUS, before)
            if before is None and earlier is not None and self._dead_links(earlier, Role.NEXT):
                before = self._unlooped(earlier.id, Role.PREVIOUS, after)
            if after is None and later is not None and self._dead_links(later, Role.PREVIOUS):
                after = self._unlooped(later.id, Role.NEXT, before)
        return before, after

    def _leading_from(self, page: Menu, role: Role) -> str | None:
        """The page of another title that the link of ``role`` of ``page`` leads to."""
        return next(
            (
                button.actions[0].menu_id
                for button in page.buttons()
                if crosses(self.project, page, button) and self.series.role(page, button) is role
            ),
            None,
        )

    def _leading_to(self, page: Menu, role: Role) -> str | None:
        """The end of the pages of another title whose link of ``role`` leads to ``page``."""
        for pages in self.series.all_sets.values():
            end = pages[-1] if role is Role.NEXT else pages[0]
            for button in end.buttons():
                if (
                    button.actions
                    and button.actions[0].menu_id == page.id
                    and crosses(self.project, end, button)
                    and self.series.role(end, button) is role
                ):
                    return end.id
        return None

    def _title_of(self, page_id: str) -> str:
        page = self.project.get_menu(page_id)
        assert page is not None and page.chapter_pages is not None
        return page.chapter_pages.title_id

    def _unlooped(self, page_id: str, role: Role, other: str | None) -> str | None:
        """``page_id``, taken as the page before (``Role.PREVIOUS``) or after (``Role.NEXT``) with
        the page ``other`` on the other side; ``None`` if that would close a loop of links.
        """
        found = self._title_of(page_id)
        ends = [self.title.id] + ([self._title_of(other)] if other is not None else [])
        if role is Role.PREVIOUS:
            looped = any(self.series.leads(end, found) for end in ends)
        else:
            looped = any(self.series.leads(found, end) for end in ends)
        return None if looped else page_id

    def _dead_links(self, page: Menu, role: Role | None = None) -> set[str]:
        """The deleted pages that the links of ``page`` (those of ``role``, if given) lead to."""
        return {
            target
            for button in page.buttons()
            if (found := self.series.role(page, button)) is not None
            and (role is None or found is role)
            and (target := button.actions[0].menu_id) is not None
            and self.project.get_menu(target) is None
        }

    def _dangles(self, page: Menu, role: Role) -> bool:
        """Whether the link of ``role`` of ``page`` leads to a deleted page, and no link of a
        third title leads there: that page was then one of this title, or of the title of ``page``.
        """
        gone = self._dead_links(page, role)
        assert page.chapter_pages is not None
        two = (self.title.id, page.chapter_pages.title_id)
        return bool(gone) and not any(
            gone & self._dead_links(other)
            for title_id, pages in self.series.sets.items()
            if title_id not in two
            for other in pages
        )

    def _led_into(self, lost: set[str], role: Role, other: str | None) -> str | None:
        """The end of the pages of another title whose link of ``role`` leads to one of the deleted
        pages ``lost``, with the page ``other`` on the other side (:meth:`_unlooped`).
        """
        side = Role.PREVIOUS if role is Role.NEXT else Role.NEXT
        for title_id, pages in self.series.sets.items():
            if title_id == self.title.id:
                continue
            end = pages[-1] if role is Role.NEXT else pages[0]
            if lost & self._dead_links(end, role) and self._unlooped(end.id, side, other):
                return end.id
        return None

    def _incoming(self, ids: list[str]) -> list[PageEdit]:
        """The links of the pages of the other titles that led into these pages lead into them as
        they will be: "Suivant" to the first page, "Précédent" to the last one (``ids``: all the
        pages that there will be).
        """
        going = {page.id for page in self.pages[len(ids) :]}
        edits = []
        for title_id, pages in self.series.all_sets.items():
            if title_id == self.title.id:
                continue
            changed: dict[str, Menu] = {}
            for end, role, led_to, leads_to, neighbor in (
                (pages[-1], Role.NEXT, self.pages[0].id, ids[0], self.before),
                (pages[0], Role.PREVIOUS, self.pages[-1].id, ids[-1], self.after),
            ):
                for button in end.buttons():
                    if self.series.role(end, button) is not role:
                        continue
                    target = button.actions[0].menu_id
                    lost = neighbor == end.id and self.project.get_menu(target) is None
                    if target == leads_to or not (target == led_to or target in going or lost):
                        continue
                    page = changed.setdefault(end.id, copy.deepcopy(end))
                    self._existing(page, button.id).actions[0].menu_id = leads_to
            for end in (pages[0], pages[-1]):
                copied = changed.pop(end.id, None)
                if copied is not None and (edit := edit_of(end, copied)) is not None:
                    edits.append(edit)
        return edits

    # -- what there is ------------------------------------------------------------------
    def _role(self, page: Menu, element: ElementBase) -> Role | None:
        found = self.role.get((page.id, element.id))
        return found[0] if found is not None else None

    def _ideal(self, resolution: MenuResolution) -> list[Draft]:
        """The pages as the generator lays them out now, in the size ``resolution``."""
        if resolution not in self.drafts:
            self.drafts[resolution] = draft_pages(
                self.title,
                self.look,
                self.options,
                resolution,
                self.measure,
                before=self.before,
                after=self.after,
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
        # the letters of a chapter button may have been made small for its name: not for an
        # arrow styled on one, nor for a button without a picture styled on a name apart
        arrow = button.actions[0].kind is ActionKind.JUMP_MENU and source.actions[0].kind in _PLAYS
        if arrow or (button.thumbnail_title_id is None and source.active_label() is not None):
            button.font.size = size

    def _arrival(self, made: Button, donor: tuple[Menu, Button] | None, menu: Menu) -> Button:
        """The button ``made`` by the generator, new in the page ``menu``, with a look."""
        button = copy.deepcopy(made)
        button.id = new_id()
        self._style(button, donor, menu)
        return button

    # -- the buttons that stay ------------------------------------------------------------
    def _cut(self, button: Button, item: Item) -> None:
        button.label = item_label(button, item, self.measure)

    def _rewrite(self, button: Button, item: Item, cell: Rect, was: Role | None) -> None:
        """The chapter button ``button`` becomes the one that ``item`` asks for, in ``cell``."""
        if button.actions != [item.action]:
            button.actions = [copy.copy(item.action)]
        if self.shows:  # first: a picture makes a label apart count
            self._thumbnail(button, item)
        _placed_in(button, cell)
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

    def _take_arrangement(self, button: Button) -> None:
        """A new chapter button, laid out by the generator in its cell, takes the arrangement of
        the first one of the pages.
        """
        if self.arrangement is not None:
            _arrange(button, button.footprint(), self.arrangement)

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
                self._rewrite(buttons[rank], item, made.footprint(), was)
                continue
            button = self._arrival(made, self._look_of_rank(rank, number), page)
            self._take_arrangement(button)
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
            (Role.PREVIOUS, ids[number - 1] if number > 0 else self.before, ideal.previous),
            (Role.NEXT, ids[number + 1] if number + 1 < len(ids) else self.after, ideal.following),
        ):
            here = [b for b in page.buttons() if self._role(original, b) is role]
            if role is Role.NEXT and self.onward is not None:
                if number + 1 < len(ids):  # not the last page any more: the button leaves it
                    here = [b for b in here if b.id != self.onward.id]
                    page.elements = [e for e in page.elements if e.id != self.onward.id]
                elif original.id != self.pages[-1].id:  # the page that is last now takes it
                    gone = {button.id for button in here}
                    page.elements = [e for e in page.elements if e.id not in gone]
                    page.elements.append(self._onward(page, target))
                    continue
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
                index = self._before_navigation(original, page, Role.BACK, Role.NEXT)
                page.elements.insert(index, button)
            else:
                page.elements.append(button)

    def _arrows(self, original: Menu, page: Menu) -> None:
        """The arrows of the generated buttons of a page where a button was put in, taken away or
        moved are computed again; a default button that is gone gives way to the first chapter.
        """
        buttons = original.buttons()
        generated = {b.id for b in buttons if self._role(original, b) is not None}
        grid = {b.id for b in buttons if self._role(original, b) in _GRID}
        settle_arrows(original, page, generated=generated, grid=grid)

    def _onward(self, page: Menu, target: str | None) -> Button:
        """The link to the next title as ``page`` takes it from the page that was last: the same
        button, under a new id.
        """
        assert self.onward is not None
        source, button = self.pages[-1], self.onward
        if source.resolution is not page.resolution:
            button = scaled_menu(source, page.resolution).get_button(button.id) or button
        moved = copy.deepcopy(button)
        moved.id, moved.group_id = new_id(), None
        moved.actions[0].menu_id = target
        return moved

    # -- a page that comes ------------------------------------------------------------------
    def _new(self, number: int, ids: list[str]) -> Menu:
        """The page ``number`` (it did not exist), with the background and the heading of the last
        page, the look of the buttons that the pages have, and the button that goes back of the
        first page.
        """
        ideal = self._wanted()[number]
        page = ideal.menu
        page.name = self._free_name(number)
        last = self.pages[-1]  # the new page ends as the last one does, after the same time
        if last.end_action is not None:
            page.end_action = copy.deepcopy(last.end_action)
            if page.end_action.menu_id == last.id:
                page.end_action.menu_id = page.id
            page.clip_duration_ms = last.clip_duration_ms
        for rank, (item, grid_id) in enumerate(zip(ideal.items, ideal.grid, strict=True)):
            button = self._existing(page, grid_id)
            self._style(button, self._look_of_rank(rank, len(self.pages)), page)
            self._take_arrangement(button)
            self._cut(button, item)
        after = ids[number + 1] if number + 1 < len(ids) else self.after
        links: list[tuple[Role, str | None, str | None]] = [
            (Role.PREVIOUS, ideal.previous, ids[number - 1]),
            (Role.NEXT, ideal.following, after),
        ]
        for role, button_id, target in links:
            if button_id is not None:
                if role is Role.NEXT and self.onward is not None and number + 1 == len(ids):
                    index = next(i for i, e in enumerate(page.elements) if e.id == button_id)
                    page.elements[index] = self._onward(page, target)
                    continue
                button = self._existing(page, button_id)
                self._style(button, self._look_of_role(role, number), page)
                button.actions[0].menu_id = target
        back = self._back()
        if back is not None and ideal.back is not None:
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
        edits = [edit for edit in map(edit_of, self.pages, kept) if edit is not None]
        new = [self._new(number, ids) for number in range(staying, len(wanted))]
        edits += self._incoming(ids)
        last = next(i for i, menu in enumerate(self.project.menus) if menu.id == self.pages[-1].id)
        removed = tuple(page.id for page in reversed(self.pages[staying:]))
        return ChapterMenuUpdate(
            self.title.id,
            add_pages=tuple((last + 1 + n, menu) for n, menu in enumerate(new)),
            remove_pages=removed,
            edits=tuple(edits),
            menu_end_actions=self._ends_without(set(removed)),
        )

    def _ends_without(self, removed: set[str]) -> tuple[tuple[str, Action | None], ...]:
        """The new end of the menus that stay and led, at their end, to one of the pages
        ``removed``: the main menu, and none for the main menu itself.
        """
        staying = [menu for menu in self.project.menus if menu.id not in removed]
        main = self.project.main_menu()
        main_id = main.id if main is not None and main.id not in removed else None
        if main_id is None and staying:
            main_id = staying[0].id
        return tuple(
            (menu.id, None if menu.id == main_id else main_menu_start())
            for menu in staying
            if menu.end_action is not None
            and menu.end_action.kind is ActionKind.JUMP_MENU
            and menu.end_action.menu_id in removed
        )
