"""Pages of chapter menus that BDStyler generates: the mark they carry and their buttons' roles.

A menu generated from the chapters of a title (:mod:`bdstyler.core.chapter_menus`) carries a
:class:`ChapterPages` on :attr:`Menu.chapter_pages <bdstyler.models.menu.Menu.chapter_pages>`: the
title whose chapters it lists and the grid it was laid out in. The *pages of a title* are the
menus that carry the mark of that title; an update walks them in the order of the chapters that
they play (:func:`reading_order`), wherever the list of menus puts them, to bring them up to
date, and the check of the project (``menu.chapters_stale``) says when they are not. Both are in
:mod:`bdstyler.models`, which the core imports and which imports no core, so the mark, the role
of a button and the text of a label are here and not with the generator.

The generated buttons carry no flag: a button is recognised by what it does (its *role*). The only
action of a button of such a page is the playing of a chapter of the title (:attr:`Role.CHAPTER`),
its start (:attr:`Role.FROM_START`), a jump to the page before (:attr:`Role.PREVIOUS`) or after
(:attr:`Role.NEXT`) in the set, or any other jump to a menu (:attr:`Role.BACK`). A button made by
hand with such an action, on such a page, counts as generated.

The pages of several titles can be joined into one series, the disc's menu
(:mod:`bdstyler.core.chapter_series`): "Précédent" and "Suivant" then also cross to the pages of
another title. Nothing records it either: a jump to a page of another title counts as a link to
the page before or after by its place, at the left or the right of the page, and as the button
that goes back in the middle. Which of these buttons are the links of the series, and so may be
moved or taken away by an update, is narrower
(:class:`~bdstyler.core.chapter_series.SeriesLinks`): the other buttons that lead to another
title are the user's.

A page of the set that the user deleted by hand (the ordinary command that deletes a menu) leaves
the buttons that led to it aimed at a menu that is not there. Such a button is the link to the page
before or the page after, as far as its place on the page says (the links are at the left and the
right of the page, the button that goes back in the middle): an update aims it at the neighbor that
the pages have now, or takes it away, and makes the missing page again.
"""

from __future__ import annotations

import functools
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

from bdstyler.i18n import SOURCE_LANGUAGE, available_languages, load_catalog, tr, tr_noop

from .action import ActionKind
from .base import check_range
from .button import Button

if TYPE_CHECKING:
    from .menu import Menu
    from .project import Project
    from .title import Title  # which holds its pop-up menu: no import of it here

__all__ = [
    "ELLIPSIS",
    "MAX_COLUMNS",
    "MAX_ROWS",
    "ChapterPages",
    "Role",
    "Staleness",
    "button_role",
    "chapter_label",
    "chapter_labels",
    "is_elision",
    "is_numbered_label",
    "label_matches",
    "needs_from_start",
    "pages_of",
    "reading_order",
    "staleness",
    "written_as",
]

#: The widest and the tallest grid of chapter buttons that a page holds.
MAX_COLUMNS = 5
MAX_ROWS = 4
#: What a label that was cut to fit its button ends with.
ELLIPSIS = "…"
#: The label of the button of a chapter that has no name.
_UNNAMED = tr_noop("Chapitre {number}")


@dataclass(kw_only=True)
class ChapterPages:
    """The mark of a generated chapter page (since 2.2.0, optional).

    ``title_id``: the title whose chapters the page lists; ``columns`` and ``rows``: the grid of
    chapter buttons that the page was laid out in, which an update lays the pages out in again
    (the buttons do not say it: a page of two chapters looks the same in a grid of 2 x 1 and in
    one of 3 x 2).
    """

    title_id: str
    columns: int = 3
    rows: int = 2

    def __post_init__(self) -> None:
        check_range("ChapterPages.columns", self.columns, 1, MAX_COLUMNS)
        check_range("ChapterPages.rows", self.rows, 1, MAX_ROWS)


class Role(StrEnum):
    """What a generated button does."""

    CHAPTER = "chapter"  # plays the chapter whose number is in its action
    FROM_START = "from_start"  # plays the title from the start
    PREVIOUS = "previous"  # shows the page before in the set
    NEXT = "next"  # shows the page after in the set
    BACK = "back"  # shows the menu the pages were opened from


def pages_of(project: Project, title_id: str) -> list[Menu]:
    """The pages generated for the title ``title_id``, in the order of the project."""
    return [
        menu
        for menu in project.menus
        if menu.chapter_pages is not None and menu.chapter_pages.title_id == title_id
    ]


def button_role(project: Project, menu: Menu, button: Button) -> tuple[Role, int | None] | None:
    """The role of ``button`` on the generated page ``menu``, with the number of its chapter for
    :attr:`Role.CHAPTER`; ``None`` for a button of a menu that is not a page, and for a button
    that is none of the generated ones (more than one action, or another kind of action).

    A jump to a menu is :attr:`Role.PREVIOUS` or :attr:`Role.NEXT` when it aims at another page
    of the same set, before or after this one in :func:`reading_order`; at anything else that
    exists and is not a page of another title (a jump without a target, which is the main menu, a
    menu of the user's, this very page) it is :attr:`Role.BACK`.
    A jump to a page of another title, or to a menu that is not in the project any more (a page
    deleted by hand), is told by where the button is on the page: at the left a link to the page
    before, at the right a link to the page after, in the middle the button that goes back.
    """
    marker = menu.chapter_pages
    if marker is None or len(button.actions) != 1:
        return None
    action = button.actions[0]
    if action.title_id == marker.title_id:
        if action.kind is ActionKind.PLAY_CHAPTER:
            return Role.CHAPTER, action.chapter_number
        if action.kind is ActionKind.JUMP_TITLE:
            return Role.FROM_START, None
    if action.kind is ActionKind.JUMP_MENU:
        pages = pages_of(project, marker.title_id)
        order = [page.id for page in pages]
        if menu.id in order and action.menu_id in order and action.menu_id != menu.id:
            earlier = _comes_before(pages[order.index(action.menu_id)], menu, pages)
            return (Role.PREVIOUS if earlier else Role.NEXT), None
        if action.menu_id is not None:
            target = project.get_menu(action.menu_id)
            if target is None or (
                target.chapter_pages is not None
                and target.chapter_pages.title_id != marker.title_id
            ):
                return _by_place(menu, button), None
        return Role.BACK, None
    return None


def _comes_before(page: Menu, other: Menu, pages: list[Menu]) -> bool:
    """Whether ``page`` comes before ``other`` in :func:`reading_order` (``pages``: the pages of
    their set, in the order of the project), without putting them all in order when the chapters
    of the two tell it (which is what every check of the project asks, page after page).
    """
    first, second = _middle_chapter(page), _middle_chapter(other)
    if first is not None and second is not None and first != second:
        return first < second
    order = [p.id for p in reading_order(pages)]
    return order.index(page.id) < order.index(other.id)


def reading_order(pages: list[Menu]) -> list[Menu]:
    """``pages``, the pages of one set in the order of the project, in the order of the chapters
    that they play: the order in which they were made and in which the links "Précédent" and
    "Suivant" lead from one to the next, however the menus were moved in the list since. A page
    without a chapter button stays after the page that is before it in the project; pages that
    play the same chapters keep the order of the project.
    """
    keys: list[int] = []
    last = -1
    for page in pages:
        middle = _middle_chapter(page)
        last = last if middle is None else middle
        keys.append(last)
    return [page for _, page in sorted(zip(keys, pages, strict=True), key=lambda pair: pair[0])]


def _middle_chapter(page: Menu) -> int | None:
    """The middle one, in the order of their numbers, of the chapters that the buttons of the
    generated page ``page`` play (the later of the two in the middle for an even count), 0
    standing for the button that plays its title from the start; ``None``: it has none. A button
    that the user aimed at another chapter (to play again from the first one, say) does not move
    a page of three chapters or more before or after the others.
    """
    marker = page.chapter_pages
    numbers: list[int] = []
    for button in page.buttons():
        if marker is None or len(button.actions) != 1:
            continue
        action = button.actions[0]
        if action.title_id == marker.title_id:
            if action.kind is ActionKind.PLAY_CHAPTER:
                numbers.append(action.chapter_number)
            elif action.kind is ActionKind.JUMP_TITLE:
                numbers.append(0)
    return sorted(numbers)[len(numbers) // 2] if numbers else None


def _by_place(menu: Menu, button: Button) -> Role:
    """What a button of the generated page ``menu`` that leads to a page of another title, or to
    a menu that is no longer in the project (a page that the user deleted), is: the link to the
    page before when it is in the left third of the page, the link to the page after in the right
    third, where the generator puts them; in the middle, where the button that goes back is, it is
    that one (its target is not the update's to choose: the check of the project reports it).
    """
    width = menu.resolution.size[0]
    middle = button.rect.x + button.rect.width / 2
    if middle < width / 3:
        return Role.PREVIOUS
    if middle > 2 * width / 3:
        return Role.NEXT
    return Role.BACK


def needs_from_start(title: Title) -> bool:
    """Whether the first chapter of ``title`` starts after the beginning of the video: the disc
    then adds a chapter at 0 s that no chapter number reaches, and the first page of the menu
    starts with a button that plays the title from the start.
    """
    return bool(title.chapters) and min(chapter.time_ms for chapter in title.chapters) > 0


def _names_of(title: Title) -> list[str]:
    """The names of the chapters of ``title`` in time order, each on one line; empty if none."""
    return [" ".join(chapter.name.split()) for chapter in title.sorted_chapters()]


def chapter_label(title: Title, number: int) -> str:
    """The label of the button of chapter ``number`` (1 is the first, in time) of ``title``: the
    name of the chapter, on one line, or "Chapitre n" in the language of the interface when it has
    none. The caller keeps it within the button (:func:`bdstyler.core.chapter_menus.elide_label`).
    """
    return chapter_labels(title)[number - 1]


def chapter_labels(title: Title) -> list[str]:
    """The labels of the buttons of all the chapters of ``title``, in time order (what
    :func:`chapter_label` says of each, with the chapters put in order once).
    """
    return [
        name or tr(_UNNAMED).format(number=number)
        for number, name in enumerate(_names_of(title), 1)
    ]


@functools.cache
def _in_other_languages(message: str) -> tuple[str, ...]:
    """``message`` in every language that has a catalog: read once, from the catalogs that ship
    with the package, when a text is not in the language of the interface.
    """
    texts = []
    for language in available_languages():
        if language == SOURCE_LANGUAGE:
            continue
        try:
            texts.append(load_catalog(language).gettext(message))
        except (OSError, ValueError):  # a catalog that cannot be read says nothing
            continue
    return tuple(texts)


def written_as(message: str) -> Iterator[str]:
    """What an interface may have written for the source text ``message``: the text as the
    interface writes it now, then as the source has it, then in every other language (a project
    made in one language is opened in another).
    """
    yield tr(message)
    yield message
    yield from _in_other_languages(message)


def is_numbered_label(label: str) -> bool:
    """Whether ``label`` is "Chapitre 3", the name that BDStyler gives to a chapter (one without a
    name, or one that its tools find), in any language.
    """
    for text in written_as(_UNNAMED):
        before, mark, after = text.partition("{number}")
        number = label[len(before) : len(label) - len(after)]
        if mark and label.startswith(before) and label.endswith(after) and number.isdigit():
            return True
    return False


def _whole_labels(name: str, number: int) -> Iterator[str]:
    """What the button of chapter ``number``, whose name is ``name``, may show, whole: the name;
    for a chapter without one, "Chapitre n" as the interface writes it, then in every other
    language (its buttons are no older for having been made in another).
    """
    if name:
        yield name
        return
    seen = set()
    for text in written_as(_UNNAMED):
        label = text.format(number=number)
        if label not in seen:
            seen.add(label)
            yield label


def is_elision(label: str, whole: str) -> bool:
    """Whether ``label`` is ``whole`` cut short and ended with "…" (what ``elide_label`` makes)."""
    return label.endswith(ELLIPSIS) and len(label) <= len(whole) and whole.startswith(label[:-1])


def label_matches(title: Title, number: int, label: str) -> bool:
    """Whether ``label`` is what the button of chapter ``number`` of ``title`` shows: its whole
    label (:func:`chapter_label`, or, for a chapter without a name, the same in another language)
    or a beginning of it that ends with "…". Which letter a label is cut at depends on the font
    of the renderer that measured it: a cut label is taken as it is.
    """
    return _matches(_names_of(title)[number - 1], number, label)


def _matches(name: str, number: int, label: str) -> bool:
    return any(label == whole or is_elision(label, whole) for whole in _whole_labels(name, number))


@dataclass(frozen=True, slots=True)
class Staleness:
    """How far the pages of a title are from its chapters (what an update brings right)."""

    #: The chapters (their numbers) that no page has a button for.
    missing: tuple[int, ...] = ()
    #: How many buttons play a chapter that does not exist, or a chapter that another button
    #: plays already.
    surplus: int = 0
    #: The start of the title: a button is missing (the first chapter is after it) or is too many.
    from_start_missing: bool = False
    from_start_surplus: int = 0
    #: The chapters (their numbers) whose button does not show their name.
    renamed: tuple[int, ...] = ()

    def __bool__(self) -> bool:
        return bool(
            self.missing
            or self.surplus
            or self.from_start_missing
            or self.from_start_surplus
            or self.renamed
        )


def staleness(project: Project, title: Title) -> Staleness:
    """Whether the buttons of the pages of ``title`` cover exactly its chapters, 1 to N (N is how
    many it has), each once, with the label that an update would write, and the start of the
    title when its first chapter is after it. Nothing else of a page is judged: not the place of
    a button, nor its look, nor what it says when it is not a chapter.
    """
    count = len(title.chapters)
    names = _names_of(title)  # once: sorting the chapters for each button is what a long film costs
    played: Counter[int] = Counter()
    renamed: set[int] = set()
    starts = 0
    for page in pages_of(project, title.id):
        for button in page.buttons():
            found = button_role(project, page, button)
            if found is None:
                continue
            role, number = found
            if role is Role.FROM_START:
                starts += 1
            elif role is Role.CHAPTER and number is not None:
                played[number] += 1
                if 1 <= number <= count and not _matches(names[number - 1], number, button.label):
                    renamed.add(number)
    wanted = int(needs_from_start(title))
    return Staleness(
        missing=tuple(number for number in range(1, count + 1) if not played[number]),
        surplus=sum(
            times if not 1 <= number <= count else times - 1 for number, times in played.items()
        ),
        from_start_missing=starts < wanted,
        from_start_surplus=max(0, starts - wanted),
        renamed=tuple(sorted(renamed)),
    )
