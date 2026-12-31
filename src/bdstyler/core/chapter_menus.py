"""Paginated chapter menus made from the chapters of a title (since 2.2.0, no Qt).

:func:`chapter_pages` builds the pages of the chapter menu of a title: a grid of buttons, one per
chapter, labelled with the name of the chapter, and under it a row of "Précédent", "Retour" and
"Suivant" buttons that link the pages together. It builds new :class:`~bdstyler.models.Menu`
objects, marked with :class:`~bdstyler.models.chapter_pages.ChapterPages`, and changes nothing
else: the caller adds them to the project (the desktop application, as one undoable step, and the
Android application). No new command is needed on the disc: each page is an ordinary menu, one
interactive page in a clip of its own.

* **Chapters.** The button of chapter *n* plays the *n*-th chapter of the title in time, the
  numbering of the check ``action.chapter_range`` and of the plan. When the first chapter starts
  after the beginning of the video, the disc adds a chapter at 0 s that no number reaches: the
  first page then starts with a button "Depuis le début" that plays the title from its start.
* **Look.** Everything is laid out in 1080 coordinates, as the templates are, with their own helpers
  (:mod:`bdstyler.core.page_layout`), then taken to the size of the disc's menus. The background,
  the style of the buttons (their pictures included) and their font are copied from a menu of the
  project, by default the main one: copies, never shared objects. The music of a menu is never
  copied: every page is a clip of its own, and the music would be written, and start again, with
  each of them.
* **Labels.** A name too long for its button is cut and ends with "…", so that the text is the
  same in the two renderers and never wraps: the name stays whole in the chapter. The width of
  the text comes from a function that the caller gives (``measure``): the desktop application
  measures with the font that it draws with, Android with the font that it bundles; there is no
  font in the core, so that without one an estimate of the width is used.
* **Names that BDStyler writes** ("Chapitre 3", "Depuis le début") are not cut: where the
  play-from-start button would cut "Depuis le début" (a grid of five columns, of four in some
  languages), it says "Début"; where a button would cut "Chapitre 12" (wide letters in five
  columns), the letters of the chapter buttons of all the pages are made smaller, down to a
  floor, until the names are whole (:func:`item_label`). Under a picture, they are measured in
  the letters that draw them. This is decided when the pages are made
  (:func:`_keep_own_names_whole`).
* **Labels beside pictures** (``ChapterMenuOptions.labels_beside``, with thumbnails). Each cell
  of the grid holds a 16:9 picture at its left and the name of the chapter on a plate at its
  right (``Button.label_rect``): the two fill the cell. The name wraps on the lines that the
  plate holds, and the letters of the names of all the pages of the title are made smaller, down
  to a floor, until the names are whole; a name that even the floor would cut does not make the
  others smaller. Where a plate would cut a word of a name that BDStyler writes, such as
  "Chapitre" (a grid of five columns of a 720p disc), the pictures of all the pages are
  narrower and the plates as much wider. This is decided when the pages are made: an update
  keeps the letters and the boxes of the buttons as they are, so that a name that it writes may
  be cut there.

A page with a "Retour" button cannot be the first menu of a project (it would become its main
menu): there must be a menu to go back to, and that is where "Retour" leads, unless the caller
chooses another. Pages generated to be the disc's menu (``ChapterMenuOptions.standalone``) have
no "Retour" and need no menu: the first one becomes the main menu, and the pages of several titles
are joined into one series, which :mod:`bdstyler.core.chapter_series` plans.
"""

from __future__ import annotations

import copy
import math
from collections.abc import Callable
from dataclasses import dataclass, replace

from bdstyler.core.menu_scaling import ratio, scale_length, scale_rect_by_edges, scaled_menu
from bdstyler.core.page_layout import finish, grid
from bdstyler.core.thumbnail_area import (
    LINE_HEIGHT,
    estimated_plate_width,
    fits_lines,
    fitting_size,
    label_font,
    label_room,
    layout_of,
    plate_pieces,
    plate_text_area,
    thumbnail_layout,
)
from bdstyler.i18n import tr, tr_noop, trc
from bdstyler.models import (
    ELLIPSIS,
    MAX_COLUMNS,
    MAX_ROWS,
    Action,
    ActionKind,
    Background,
    Button,
    ButtonStyle,
    ChapterPages,
    FontStyle,
    Menu,
    MenuResolution,
    Project,
    Rect,
    Role,
    TextAlign,
    TextElement,
    Title,
    chapter_labels,
    is_numbered_label,
    needs_from_start,
    pages_of,
    written_as,
)
from bdstyler.models.base import check_range

__all__ = [
    "ELLIPSIS",
    "MIN_CHAPTERS",
    "ChapterMenuError",
    "ChapterMenuOptions",
    "Draft",
    "Item",
    "Look",
    "TextMeasure",
    "chapter_pages",
    "draft_pages",
    "elide_label",
    "estimated_width",
    "fitted_label",
    "item_label",
    "link_button",
    "link_rect",
    "link_words",
    "look_of",
    "page_name",
    "refusal",
    "room",
]

#: A title needs at least this many chapters to have a chapter menu.
MIN_CHAPTERS = 2

#: The width in pixels of a text drawn on one line in a font, as the renderer that draws it
#: measures it.
TextMeasure = Callable[[str, FontStyle], float]

# -- the geometry, in the 1080 coordinates of the templates ---------------------------------
#: The heading: the name of the title.
_HEADING = Rect(160, 80, 1600, 130)
_HEADING_SIZE = 72
#: The room of the grid, below the heading and above the row of navigation buttons: the cells
#: of the 3 x 2 grid are those that the "Chapitres" menu of the templates had before its buttons
#: showed pictures (2.4.0).
_AREA_LEFT, _AREA_WIDTH = 160, 1600
_AREA_TOP, _AREA_HEIGHT = 320, 480
_GAP_Y = 40
_MAX_CELL_WIDTH = 760
_MAX_CELL_HEIGHT = 150
#: The row of navigation buttons: "Précédent" at the left, "Retour" in the middle, "Suivant" at
#: the right.
_NAV_Y, _NAV_WIDTH, _NAV_HEIGHT = 830, 300, 90
_PREVIOUS_X, _BACK_X, _NEXT_X = 160, 810, 1460
#: The size of the letters of the buttons, smaller when the cells are low.
_LABEL_SIZE = 40
_SMALL_LABEL_SIZE = 32
_LOW_CELL = 100
#: What the elision keeps free beside the padding of a button, and beside a heading (pixels).
_MARGIN = 4
_HEADING_MARGIN = 8
#: A label beside its picture: the share of the cell that the picture takes at most, the room
#: between the picture and the plate (pixels), the letters that a line of the plate holds at least,
#: and the smallest letters given to a plate that cannot hold them.
_PICTURE_SHARE = 0.6
_BESIDE_GAP = 8
_LINE_LETTERS = 10
_LEAST_BESIDE_SIZE = 16
#: The smallest letters that the names beside their pictures take so that they stay whole (pixels
#: of a 1080 menu): those of the names under the pictures of a grid of 5 by 4, that a TV shows
#: still. A name that they would cut does not make the others smaller. The names that BDStyler
#: writes take the letters down to that size wherever they are (:func:`_keep_own_names_whole`).
_LEAST_WHOLE_SIZE = 22
#: A picture narrowed so that a plate holds the words of BDStyler keeps at least this many
#: pixels, and this share of the height that it has with the name inside the button.
_LEAST_PICTURE = 16
_LEAST_PICTURE_SHARE = 0.5
#: What a character is wide, in ems, in the estimate that stands for a measure: more than the
#: average letter of the usual sans-serif fonts (0.5), less than the widest capitals.
_ESTIMATED_EM = 0.62
#: How far into a chapter a thumbnail is taken at most (ms): the picture of its first moments,
#: not the black or the fade that often comes right at its start.
_THUMBNAIL_OFFSET_MS = 1000


class ChapterMenuError(ValueError):
    """The chapter menu of a title cannot be made, or updated: the reason, in French, is the
    message. It is raised before anything is built or changed.
    """


@dataclass(frozen=True, slots=True)
class ChapterMenuOptions:
    """What the user chooses for the pages of a chapter menu.

    ``columns`` and ``rows``: the grid of chapter buttons of a page; ``back_menu_id``: the menu
    that "Retour" leads to (``None``: the main menu); ``style_from``: the id of the menu whose
    background, buttons and font the pages take (``None``: the main menu); ``thumbnails``: each
    chapter button shows a picture of the video at the start of its chapter (experimental, not
    tried on a player yet); ``labels_beside``: with thumbnails, the name of the chapter is at the
    right of the picture instead of under it; ``standalone``: the pages are the disc's menu, so
    they have no
    "Retour" button (``back_menu_id`` is not used then), no menu is needed before them, and the
    pages of the other titles made that way are joined to them
    (:mod:`bdstyler.core.chapter_series`). It is a choice of the generation: the project does not
    record it, the buttons say it.
    """

    columns: int = 3
    rows: int = 2
    back_menu_id: str | None = None
    style_from: str | None = None
    thumbnails: bool = False
    standalone: bool = False
    labels_beside: bool = False

    def __post_init__(self) -> None:
        check_range("ChapterMenuOptions.columns", self.columns, 1, MAX_COLUMNS)
        check_range("ChapterMenuOptions.rows", self.rows, 1, MAX_ROWS)


# --------------------------------------------------------------------------- #
# Labels
# --------------------------------------------------------------------------- #
def estimated_width(text: str, font: FontStyle) -> float:
    """What a text is wide when nothing measures it: a fixed share of the size per character."""
    return _ESTIMATED_EM * font.size * len(text)


def elide_label(text: str, font: FontStyle, available: float, measure: TextMeasure) -> str:
    """``text`` if ``measure`` says it fits in ``available`` pixels on one line, else its longest
    beginning followed by "…" that does: a prefix of the text, so that a check can tell a label
    that was cut from one that was changed.
    """
    if measure(text, font) <= available:
        return text
    for end in range(len(text) - 1, 0, -1):
        cut = text[:end].rstrip() + ELLIPSIS
        if measure(cut, font) <= available:
            return cut
    return ELLIPSIS


def room(button: Button) -> float:
    """The width that the label of ``button`` has, in the pixels of its menu: what the renderers
    leave between the padding of the widest border (the same one with and without a thumbnail),
    less a margin.
    """
    layout = thumbnail_layout(button.rect.width, button.rect.height, button.style)
    return layout.label.width - _MARGIN


def fitted_label(button: Button, text: str, measure: TextMeasure) -> str:
    """``text`` cut to what ``button`` shows of it (:func:`elide_label`): one line in its box, or,
    for a label apart from the picture, the lines that its plate holds in the letters of the
    button.
    """
    if button.active_label() is None:
        return elide_label(text, button.font, room(button), measure)
    holds = _plate_holds(button, measure)
    if holds is None or holds(text):  # too small a plate to show a letter: nothing to cut for
        return text
    for end in range(len(text) - 1, 0, -1):
        cut = text[:end].rstrip() + ELLIPSIS
        if holds(cut):
            return cut
    return ELLIPSIS


def item_label(button: Button, item: Item, measure: TextMeasure) -> str:
    """What ``button``, which stands for ``item``, shows of its name: cut to what it holds
    (:func:`fitted_label`). A name that BDStyler writes itself is whole if the button holds it in
    the letters that draw it, smaller under a picture (:func:`~bdstyler.core.thumbnail_area
    .label_font`), and where the play-from-start button would cut "Depuis le début", it says
    "Début" (:attr:`Item.short`).
    """
    if _is_own(item):
        for name in filter(None, (item.label, item.short)):
            if _shows(button, name, measure):
                return name
    return fitted_label(button, item.label, measure)


def _shows(button: Button, name: str, measure: TextMeasure) -> bool:
    """Whether ``button`` shows ``name`` whole."""
    if button.active_label() is None:
        return measure(name, label_font(button)) <= room(button)
    holds = _plate_holds(button, measure)
    return holds is None or holds(name)


def _plate_holds(button: Button, measure: TextMeasure) -> Callable[[str], bool] | None:
    """Whether the plate of the label of ``button`` holds a text whole, in the letters of the
    button: ``None`` for a plate too small to show a letter.
    """
    area = plate_text_area(button)
    if area is None:
        return None
    size = button.font.size
    lines = max(1, int(area.height / (LINE_HEIGHT * size)))

    def holds(candidate: str) -> bool:
        # both by the measure of the caller and by the estimate that shrinks the letters of a
        # plate whose label does not fit it (so that none of the page is drawn smaller)
        return fits_lines(
            candidate, area.width - _MARGIN, lines, lambda piece: measure(piece, button.font)
        ) and fits_lines(
            candidate, area.width, lines, lambda piece: estimated_plate_width(piece, size)
        )

    return holds


def _beside(cell: Rect) -> tuple[Rect, Rect]:
    """The box of the picture of a chapter button whose name is beside it, and the box of the
    plate of that name (from the corner of the picture's): a 16:9 picture at the left of ``cell``,
    as high as it (at most :data:`_PICTURE_SHARE` of its width), and the plate for the rest, as
    high as the cell. The two cover the cell.
    """
    width = max(1, min(round(cell.height * 16 / 9), round(cell.width * _PICTURE_SHARE)))
    height = max(1, min(cell.height, round(width * 9 / 16)))
    top = (cell.height - height) // 2
    plate = max(1, cell.width - width - _BESIDE_GAP)
    return (
        Rect(cell.x, cell.y + top, width, height),
        Rect(cell.width - plate, -top, plate, cell.height),
    )


def _narrower_picture(button: Button, by: int) -> Button:
    """A copy of ``button``, whose name is beside its picture, its picture ``by`` pixels narrower,
    still 16:9 to a pixel and in the middle of its own height, and its plate as much wider: the
    two cover the same cell, the same distance apart.
    """
    cell, picture, label = button.footprint(), button.rect, button.active_label()
    assert label is not None
    width = max(1, picture.width - by)
    # from the height that it had, not from its width, which the rounding of the cells makes a
    # pixel more or less from one column to the next: the pictures of a row stay level
    height = max(1, picture.height - (picture.width - width) * 9 // 16)
    narrowed = Rect(cell.x, picture.y + (picture.height - height) // 2, width, height)
    gap = label.x - picture.right
    plate = Rect(narrowed.right + gap, cell.y, cell.right - narrowed.right - gap, cell.height)
    return replace(button, rect=narrowed, label_rect=plate.moved(-narrowed.x, -narrowed.y))


def _keeps_a_picture(button: Button, cell: Rect) -> bool:
    """Whether the picture of ``button``, whose name is beside it in ``cell``, is no sliver beside
    the one that the button would show with its name inside.
    """
    layout = layout_of(button)
    if layout is None or layout.size is None:
        return False
    inside = thumbnail_layout(cell.width, cell.height, button.style).size
    width, height = layout.size
    return width >= _LEAST_PICTURE and height >= max(
        _LEAST_PICTURE, _LEAST_PICTURE_SHARE * (inside[1] if inside else 0)
    )


# --------------------------------------------------------------------------- #
# What can be refused
# --------------------------------------------------------------------------- #
def refusal(
    project: Project, title_id: str, *, replacing: bool = False, standalone: bool = False
) -> str | None:
    """Why the chapter menu of the title cannot be generated, in French; ``None`` if it can.

    A title without its video (a slot of a template), a file without video, a title with fewer
    than two chapters and a title that has pages already (the update is what is offered then) are
    refused, and so is a project without a menu to go back to, unless ``standalone`` (the pages
    are then the disc's menu). ``replacing``: the question is about updating the pages that
    exist: they must exist, and nothing else about the project is asked.
    """
    title = project.get_title(title_id)
    if title is None:
        return tr("Ce titre n'existe pas dans le projet.")
    if title.source_path is None:
        return tr(
            "« {title} » n'a pas encore de vidéo : choisissez-en une avant de créer ou de "
            "mettre à jour son menu de chapitres."
        ).format(title=title.name)
    if title.media is not None and title.media.video is None:
        return tr(
            "Le fichier de « {title} » ne contient pas de vidéo : il ne peut pas avoir de menu "
            "de chapitres."
        ).format(title=title.name)
    if len(title.chapters) < MIN_CHAPTERS:
        return tr(
            "« {title} » doit avoir au moins deux chapitres pour avoir un menu de chapitres : "
            "il en a {count}."
        ).format(title=title.name, count=len(title.chapters))
    exists = bool(pages_of(project, title_id))
    if replacing:
        if exists:
            return None
        return tr("« {title} » n'a pas de menu de chapitres à mettre à jour.").format(
            title=title.name
        )
    if exists:
        return tr(
            "« {title} » a déjà un menu de chapitres : mettez-le à jour plutôt que d'en créer un "
            "autre."
        ).format(title=title.name)
    if not standalone and project.main_menu() is None:
        return tr(
            "Le projet n'a aucun menu : créez-en un avant de générer le menu de chapitres, qui "
            "doit pouvoir renvoyer vers un menu."
        )
    return None


# --------------------------------------------------------------------------- #
# The look of the pages
# --------------------------------------------------------------------------- #
@dataclass(frozen=True, slots=True)
class Look:
    """What the pages take from the menu they are styled from, in 1080 coordinates."""

    background: Background
    style: ButtonStyle
    font: FontStyle
    heading: FontStyle
    heading_color: str


def look_of(source: Menu) -> Look:
    """The look of ``source`` (a menu of 1920 × 1080 pixels): its background, the style and the
    font of its first button (those that a new button has when it has none), and, for the
    heading, the font and the color of its largest text.
    """
    buttons = source.buttons()
    style = copy.deepcopy(buttons[0].style) if buttons else ButtonStyle()
    font = copy.deepcopy(buttons[0].font) if buttons else FontStyle(size=_LABEL_SIZE, bold=True)
    texts = [element for element in source.elements if isinstance(element, TextElement)]
    if texts:
        largest = max(texts, key=lambda text: text.font.size)
        heading, color = copy.deepcopy(largest.font), largest.color
    else:
        heading, color = copy.deepcopy(font), style.normal.text_color
    heading.size = _HEADING_SIZE
    return Look(copy.deepcopy(source.background), style, font, heading, color)


def _cells(columns: int, rows: int) -> list[Rect]:
    """The cells of the chapter buttons of a page, row by row, in the room of the grid: as wide as
    it allows (at most 760 pixels), as high as it allows (at most 150), and centered.
    """
    gap_x = 80 if columns <= 3 else 40
    width = min((_AREA_WIDTH - gap_x * (columns - 1)) // columns, _MAX_CELL_WIDTH)
    height = min(_MAX_CELL_HEIGHT, (_AREA_HEIGHT - _GAP_Y * (rows - 1)) // rows)
    left = _AREA_LEFT + (_AREA_WIDTH - (columns * width + gap_x * (columns - 1))) // 2
    return grid(
        columns,
        rows,
        x=left,
        y=_AREA_TOP,
        width=width,
        height=height,
        gap_x=gap_x,
        gap_y=_GAP_Y,
    )


def _label_size(cell: Rect, style: ButtonStyle, thumbnails: bool, beside: bool) -> int:
    """The size of the letters of the chapter buttons: 40, or 32 in cells that are low; under a
    thumbnail, what one line of the room that is left for the label takes; beside it, smaller on
    a narrow plate, so that a line holds some ten letters.
    """
    size = _LABEL_SIZE if cell.height >= _LOW_CELL else _SMALL_LABEL_SIZE
    if thumbnails and beside:
        picture, label = _beside(cell)
        sample = Button(rect=picture, label_rect=label, thumbnail_title_id="sample", style=style)
        area = plate_text_area(sample)
        if area is not None:
            narrow = max(_LEAST_BESIDE_SIZE, int(area.width / (_LINE_LETTERS * _ESTIMATED_EM)))
            size = min(size, narrow, fitting_size(area.height))
    elif thumbnails:
        size = min(size, fitting_size(label_room(cell.width, cell.height, style)))
    return max(1, size)


# --------------------------------------------------------------------------- #
# What a page lists
# --------------------------------------------------------------------------- #
@dataclass(frozen=True, slots=True)
class Item:
    """A button of the grid: its text, what it does, and the span of the video it stands for."""

    label: str
    action: Action
    start_ms: int
    end_ms: int | None  # the next chapter, the end of the title, ``None``: not known
    #: What the button says where its name would be cut: the short name of the play-from-start
    #: button, ``""`` for a chapter, and when a chapter is called that already.
    short: str = ""

    @property
    def instant_ms(self) -> int:
        """Where its thumbnail is taken: a little after the start, within the first half of the
        span, so that it is a picture of this chapter and never of the next one.
        """
        if self.end_ms is None:
            return self.start_ms + _THUMBNAIL_OFFSET_MS
        return self.start_ms + max(0, min(_THUMBNAIL_OFFSET_MS, (self.end_ms - self.start_ms) // 2))


def _items(title: Title) -> list[Item]:
    """The buttons of the grid, in order: the start of the title if the first chapter is after it,
    then one for each chapter in time.
    """
    starts = [chapter.time_ms for chapter in title.sorted_chapters()]
    ends: list[int | None] = [*starts[1:], title.duration_ms or None]
    items: list[Item] = []
    wording = chapter_labels(title)
    if needs_from_start(title):
        action = Action(kind=ActionKind.JUMP_TITLE, title_id=title.id)
        short = trc("bouton de menu", "Début")
        if short.casefold() in {" ".join(name.split()).casefold() for name in wording}:
            short = ""  # the two buttons would read alike
        items.append(Item(tr("Depuis le début"), action, 0, starts[0], short))
    for number, (start, end) in enumerate(zip(starts, ends, strict=True), 1):
        action = Action(kind=ActionKind.PLAY_CHAPTER, title_id=title.id, chapter_number=number)
        items.append(Item(wording[number - 1], action, start, end))
    return items


# --------------------------------------------------------------------------- #
# The pages
# --------------------------------------------------------------------------- #
@dataclass(slots=True)
class _Built:
    """A page in 1080 coordinates and what the caller still has to do with it."""

    menu: Menu
    heading: TextElement
    #: What each chapter button stands for, and the buttons (the whole label of an item is what
    #: the label of its button is cut from).
    items: list[Item]
    grid: list[Button]
    #: ``None`` for pages that are the disc's menu.
    back: Button | None
    #: The buttons that lead to the page before and the page after, once the pages are known.
    previous: Button | None = None
    following: Button | None = None


@dataclass(frozen=True, slots=True)
class Draft:
    """A page as the generator lays it out, taken to the size of a menu and its labels cut: what
    the update of the pages (:mod:`bdstyler.core.chapter_menu_update`) takes the places, the
    texts and the links of the buttons from. The buttons are named by their id in ``menu``: the
    chapter buttons in the order of the grid, ``items`` saying what each stands for, then the
    buttons of navigation (``previous`` and ``following`` are ``None`` on the first and the last
    page, unless they lead to the pages of another title; ``back`` is ``None`` on pages that are
    the disc's menu).
    """

    menu: Menu
    items: tuple[Item, ...]
    grid: tuple[str, ...]
    back: str | None = None
    previous: str | None = None
    following: str | None = None


def page_name(title: Title, number: int) -> str:
    """The name of page ``number`` of the chapter menu of ``title``: the number of the page and the
    name of the title, which tell the pages apart in the list of the menus. The number comes
    first because the cards of that list, the tabs and the choice of a menu cut a long name at
    its end: a name that began with the title would leave three pages that read the same.
    """
    name = title.name.strip() or tr("Chapitres")
    return tr("Page {number} — {title}").format(title=name, number=number)


def _navigation_button(look: Look, label: str, x: int, action: Action) -> Button:
    font = copy.deepcopy(look.font)
    font.size = _LABEL_SIZE
    return Button(
        rect=Rect(x, _NAV_Y, _NAV_WIDTH, _NAV_HEIGHT),
        label=label,
        font=font,
        style=copy.deepcopy(look.style),
        actions=[action],
    )


#: The words of the two arrows, marked apart so that those of a project made in another language
#: are still known (:func:`link_words`).
_PREVIOUS_WORDS = tr_noop("Précédent")
_NEXT_WORDS = tr_noop("Suivant")


def link_button(look: Look, role: Role, target: str | None) -> Button:
    """The button "Précédent" (``Role.PREVIOUS``) or "Suivant" (``Role.NEXT``) of a page, in 1080
    coordinates, as the generator makes it; it leads to the menu ``target``.
    """
    action = Action(kind=ActionKind.JUMP_MENU, menu_id=target)
    if role is Role.PREVIOUS:
        return _navigation_button(look, tr(_PREVIOUS_WORDS), _PREVIOUS_X, action)
    return _navigation_button(look, tr(_NEXT_WORDS), _NEXT_X, action)


def link_rect(role: Role, resolution: MenuResolution) -> Rect:
    """Where the generator puts "Précédent" (``Role.PREVIOUS``) or "Suivant" (``Role.NEXT``) on a
    page of the size ``resolution``.
    """
    x = _PREVIOUS_X if role is Role.PREVIOUS else _NEXT_X
    rect = Rect(x, _NAV_Y, _NAV_WIDTH, _NAV_HEIGHT)
    return scale_rect_by_edges(rect, ratio(MenuResolution.HD_1080, resolution))


def link_words(role: Role) -> frozenset[str]:
    """What the generator writes on "Précédent" (``Role.PREVIOUS``) or "Suivant"
    (``Role.NEXT``), in any language of the interface.
    """
    return frozenset(written_as(_PREVIOUS_WORDS if role is Role.PREVIOUS else _NEXT_WORDS))


def _page(
    title: Title,
    look: Look,
    chunk: list[Item],
    number: int,
    count: int,
    options: ChapterMenuOptions,
    *,
    before: bool = False,
    after: bool = False,
) -> _Built:
    """Page ``number`` of ``count`` listing ``chunk``, in 1080 coordinates; its links to the other
    pages are made by the caller, who knows them. ``before`` and ``after``: there is a page of
    another title before the first page, after the last one.
    """
    name = title.name.strip() or tr("Chapitres")
    cells = _cells(options.columns, options.rows)
    beside = options.thumbnails and options.labels_beside
    size = _label_size(cells[0], look.style, options.thumbnails, beside)
    heading = TextElement(
        name=name,
        rect=_HEADING,
        text=name,
        font=copy.deepcopy(look.heading),
        color=look.heading_color,
        align=TextAlign.CENTER,
    )
    menu = Menu(
        name=page_name(title, number),
        resolution=MenuResolution.HD_1080,
        background=copy.deepcopy(look.background),
        elements=[heading],
        chapter_pages=ChapterPages(title_id=title.id, columns=options.columns, rows=options.rows),
    )
    back = None
    if not options.standalone:
        action = Action(kind=ActionKind.JUMP_MENU, menu_id=options.back_menu_id)
        back = _navigation_button(look, tr("Retour"), _BACK_X, action)
    built = _Built(menu, heading, list(chunk), [], back)
    for item, cell in zip(chunk, cells, strict=False):
        font = copy.deepcopy(look.font)
        font.size = size
        button = Button(
            rect=cell,
            label=item.label,
            font=font,
            style=copy.deepcopy(look.style),
            actions=[item.action],
        )
        if options.thumbnails:
            button.thumbnail_title_id = title.id
            button.thumbnail_time_ms = item.instant_ms
        if beside:
            button.rect, button.label_rect = _beside(cell)
        built.grid.append(button)
        menu.elements.append(button)
    if number > 1 or before:
        built.previous = link_button(look, Role.PREVIOUS, None)
        menu.elements.append(built.previous)
    if built.back is not None:
        menu.elements.append(built.back)
    if number < count or after:
        built.following = link_button(look, Role.NEXT, None)
        menu.elements.append(built.following)
    finish(menu)
    return built


def _least_size(top: int, resolution: MenuResolution) -> int:
    """The smallest letters that the names beside their pictures take so that they stay whole, on
    menus of the size ``resolution``: ``top``: those of the pages as they are made.
    """
    return min(top, scale_length(_LEAST_WHOLE_SIZE, ratio(MenuResolution.HD_1080, resolution)))


def _is_own(item: Item) -> bool:
    """Whether the name of ``item`` is one that BDStyler writes itself ("Chapitre 3", "Depuis le
    début"), not one of the user's or of the video.
    """
    return item.action.kind is ActionKind.JUMP_TITLE or is_numbered_label(item.label)


def _own_words(item: Item) -> set[str]:
    """The words of the name of ``item``, as the lines of a plate take them, if it is a name that
    BDStyler writes itself (:func:`_is_own`); none for a name of the user's.
    """
    if not _is_own(item):
        return set()
    return {piece.rstrip() for piece in plate_pieces(item.label)}


def _hold_own_words(
    built: list[_Built],
    pages: list[Menu],
    options: ChapterMenuOptions,
    measure: TextMeasure,
    resolution: MenuResolution,
) -> None:
    """With the names beside their pictures: where a plate would cut a word of a name that
    BDStyler writes itself ("Chapitre 3", "Depuis le début"), in the smallest letters that the
    names take (the share of the cell that the picture leaves it being less, as on a grid of five
    columns of a 720p disc, whose letters do not shrink), narrows the pictures of all the pages
    until every plate holds every such word, unless one of them would then be a sliver
    (:func:`_keeps_a_picture`). Where no name of BDStyler's is cut, the pictures stay as they are.
    ``pages``: those of ``built``, taken to the size ``resolution``.
    """
    held: list[tuple[Button, Item]] = []
    for page, menu in zip(built, pages, strict=True):
        for stand, item in zip(page.grid, page.items, strict=True):
            button = menu.get_button(stand.id)
            assert button is not None
            held.append((button, item))
    own = [_own_words(item) for _button, item in held]
    words = {word for mine in own for word in mine}
    if not words:
        return
    least = _least_size(held[0][0].font.size, resolution)
    cut, short = False, 0.0
    for (button, _item), mine in zip(held, own, strict=True):
        area = plate_text_area(button)
        if area is None:
            return
        font = replace(button.font, size=least)
        for word in words:
            needed = max(measure(word, font) + _MARGIN, estimated_plate_width(word, least))
            short = max(short, needed - area.width)
            cut = cut or (word in mine and needed > area.width)
    if not cut:
        return
    narrowed = [_narrower_picture(button, math.ceil(short)) for button, _item in held]
    factor = ratio(MenuResolution.HD_1080, resolution)
    cells = [scale_rect_by_edges(cell, factor) for cell in _cells(options.columns, options.rows)]
    if not all(  # the pages are full but the last
        _keeps_a_picture(button, cells[index % len(cells)]) for index, button in enumerate(narrowed)
    ):
        return
    for (button, _item), made in zip(held, narrowed, strict=True):
        button.rect, button.label_rect = made.rect, made.label_rect


def _keep_names_whole(
    built: list[_Built], pages: list[Menu], measure: TextMeasure, resolution: MenuResolution
) -> None:
    """With the names beside their pictures, makes the letters of the chapter buttons smaller,
    the same on every page, until their plates hold the names whole, down to
    :data:`_LEAST_WHOLE_SIZE`; ``pages``: those of ``built``, taken to the size ``resolution``.
    A name that even those letters would cut does not count: it is cut in the letters that the
    others take.
    """
    named: list[tuple[Button, str]] = []
    for page, menu in zip(built, pages, strict=True):
        for stand, item in zip(page.grid, page.items, strict=True):
            button = menu.get_button(stand.id)
            assert button is not None
            named.append((button, item.label))
    top = named[0][0].font.size
    least = _least_size(top, resolution)

    def whole(button: Button, name: str, size: int) -> bool:
        button.font.size = size
        holds = _plate_holds(button, measure)
        return holds is None or holds(name)

    wanted = [(button, name) for button, name in named if whole(button, name, least)]
    size = top
    while size > least and not all(whole(button, name, size) for button, name in wanted):
        size -= 1
    for button, _ in named:
        button.font.size = size


def _keep_own_names_whole(
    built: list[_Built],
    pages: list[Menu],
    measure: TextMeasure,
    resolution: MenuResolution,
) -> None:
    """Makes the letters of the chapter buttons of all the pages smaller, down to
    :data:`_LEAST_WHOLE_SIZE`, until the names that BDStyler writes are whole
    (:func:`item_label`, which first writes the short name of the play-from-start button). A name
    that even those letters would cut does not count. Where none is cut, the letters stay as they
    are. ``pages``: those of ``built``, taken to the size ``resolution``.
    """
    held: list[tuple[Button, Item]] = []
    for page, menu in zip(built, pages, strict=True):
        for stand, item in zip(page.grid, page.items, strict=True):
            button = menu.get_button(stand.id)
            assert button is not None
            held.append((button, item))
    named = [(button, item) for button, item in held if _is_own(item)]
    if not named:
        return
    top = held[0][0].font.size
    floor = min(top, scale_length(_LEAST_WHOLE_SIZE, ratio(MenuResolution.HD_1080, resolution)))

    def whole(button: Button, item: Item, size: int) -> bool:
        trial = replace(button, font=replace(button.font, size=size))
        return item_label(trial, item, measure) in (item.label, item.short)

    wanted = [(button, item) for button, item in named if whole(button, item, floor)]
    size = top
    while size > floor and not all(whole(button, item, size) for button, item in wanted):
        size -= 1
    for button, _item in held:
        button.font.size = size


def _cut(built: _Built, page: Menu, measure: TextMeasure) -> None:
    """Cuts the heading and the chapter labels of ``page`` (``built`` taken to the size of the
    disc's menus) to the room they have *there*: the padding of a button does not scale with it,
    nor does the width of the letters with the rounding of their size.
    """
    heading = page.get_element(built.heading.id)
    assert isinstance(heading, TextElement)
    heading.text = elide_label(
        built.heading.text, heading.font, heading.rect.width - _HEADING_MARGIN, measure
    )
    for stand, item in zip(built.grid, built.items, strict=True):
        button = page.get_button(stand.id)
        assert button is not None
        button.label = item_label(button, item, measure)


def draft_pages(
    title: Title,
    look: Look,
    options: ChapterMenuOptions,
    resolution: MenuResolution,
    measure: TextMeasure,
    *,
    before: str | None = None,
    after: str | None = None,
) -> list[Draft]:
    """The pages that the chapters of ``title`` make in a grid of ``options.columns`` by
    ``options.rows``, taken from the look ``look`` to the size ``resolution``: the buttons of
    navigation lead from page to page; the one that goes back, unless ``options.standalone``,
    leads to ``options.back_menu_id``. ``before`` and ``after``: the pages of other titles that
    the first page leads to with "Précédent" and the last one with "Suivant". ``title`` has the
    chapters that a menu needs: :func:`refusal` says it, and is not asked again.
    """
    items = _items(title)
    size = options.columns * options.rows
    chunks = [items[start : start + size] for start in range(0, len(items), size)]
    built = [
        _page(
            title,
            look,
            chunk,
            number,
            len(chunks),
            options,
            before=number == 1 and before is not None,
            after=number == len(chunks) and after is not None,
        )
        for number, chunk in enumerate(chunks, 1)
    ]
    for page, earlier, later in zip(built, [None, *built[:-1]], [*built[1:], None], strict=True):
        if page.previous is not None:
            page.previous.actions[0].menu_id = earlier.menu.id if earlier is not None else before
        if page.following is not None:
            page.following.actions[0].menu_id = later.menu.id if later is not None else after
    menus = [scaled_menu(page.menu, resolution) for page in built]
    if options.thumbnails and options.labels_beside:
        _hold_own_words(built, menus, options, measure, resolution)
        _keep_names_whole(built, menus, measure, resolution)
    else:  # beside them, _hold_own_words narrows the pictures
        _keep_own_names_whole(built, menus, measure, resolution)
    drafts = []
    for page, menu in zip(built, menus, strict=True):
        _cut(page, menu, measure)
        drafts.append(
            Draft(
                menu,
                tuple(page.items),
                tuple(button.id for button in page.grid),
                page.back.id if page.back is not None else None,
                page.previous.id if page.previous is not None else None,
                page.following.id if page.following is not None else None,
            )
        )
    return drafts


def chapter_pages(
    project: Project,
    title_id: str,
    options: ChapterMenuOptions | None = None,
    *,
    measure: TextMeasure | None = None,
    before: str | None = None,
    after: str | None = None,
) -> list[Menu]:
    """The pages of the chapter menu of the title ``title_id``: new menus, in order, which are not
    in the project yet (the caller adds them after its last menu); ``project`` is not changed.

    ``before`` and ``after``: the pages of other titles that the first and the last page lead to,
    in a series (:func:`~bdstyler.core.chapter_series.plan_generation` chooses them and also makes
    what the pages of those titles, the main menu and the start of the disc become).
    ``ChapterMenuError`` if the title cannot have a chapter menu (:func:`refusal`) or a menu that
    ``options`` names does not exist. ``measure``: see the module.
    """
    options = options or ChapterMenuOptions()
    reason = refusal(project, title_id, standalone=options.standalone)
    if reason is not None:
        raise ChapterMenuError(reason)
    title = project.get_title(title_id)
    assert title is not None
    back = None if options.standalone else options.back_menu_id
    if back is not None and project.get_menu(back) is None:
        raise ChapterMenuError(tr("Le menu vers lequel « Retour » mène n'existe pas."))
    source = project.get_menu(options.style_from) if options.style_from else project.main_menu()
    if source is None:
        if options.style_from or not options.standalone:
            raise ChapterMenuError(tr("Le menu dont les pages reprennent le style n'existe pas."))
        source = Menu()  # pages that are the disc's menu, on a disc that has none: the default look
    look = look_of(scaled_menu(source, MenuResolution.HD_1080))
    drafts = draft_pages(
        title,
        look,
        options,
        project.disc.menu_resolution,
        measure or estimated_width,
        before=before,
        after=after,
    )
    return [draft.menu for draft in drafts]
