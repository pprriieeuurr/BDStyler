"""What the tests of the generated chapter menus share: a film with chapters, and a project whose
main menu has a look that the pages must take (issue 16, since 2.2.0).
"""

from __future__ import annotations

import copy
import itertools
from collections.abc import Sequence
from dataclasses import astuple
from pathlib import Path

from bdstyler.core.chapter_menu_update import ChapterMenuUpdate, apply_update, plan_update
from bdstyler.core.chapter_menus import ChapterMenuOptions, TextMeasure, chapter_pages
from bdstyler.core.page_layout import finish
from bdstyler.models import (
    Action,
    ActionKind,
    Background,
    Button,
    ButtonStyle,
    Chapter,
    FontStyle,
    MediaInfo,
    Menu,
    MenuElement,
    MenuMusic,
    Project,
    Rect,
    StateStyle,
    TextAlign,
    TextElement,
    Title,
    VideoStreamInfo,
    pages_of,
)
from bdstyler.raster.fonts import Face, read_face

#: The recognisable look of the main menu that the pages are styled from.
LOOK_BACKGROUND = "#102030FF"
LOOK_STYLE = ButtonStyle(
    normal=StateStyle(
        fill="#112233CC", border_color="#445566FF", border_width=3, text_color="#778899FF"
    ),
    selected=StateStyle(
        fill="#AA2233E6", border_color="#FFCC00FF", border_width=5, text_color="#FFFFFFFF"
    ),
    activated=StateStyle(
        fill="#33AA55F2", border_color="#FFFFFFFF", border_width=5, text_color="#000000FF"
    ),
    corner_radius=7,
)
LOOK_FONT = FontStyle(family="Georgia", size=44, bold=False, italic=True)
HEADING_FONT = FontStyle(family="Impact", size=150, bold=False)
HEADING_COLOR = "#FFCC00FF"


def film(
    chapters: int = 7,
    *,
    first_ms: int = 0,
    step_ms: int = 10_000,
    names: Sequence[str] = (),
    duration_ms: int | None = None,
    name: str = "Film",
    source: bool = True,
    video: bool = True,
) -> Title:
    """A title with ``chapters`` chapters, the first at ``first_ms``, then every ``step_ms``;
    ``names``: the names of the first chapters (the others have none). With a ``duration_ms``
    the video is analysed: it has that length. ``source=False``: a slot, the title of a template
    that waits for its video.
    """
    points = [
        Chapter(time_ms=first_ms + index * step_ms, name=chapter_name)
        for index, chapter_name in zip(
            range(chapters), itertools.chain(names, itertools.repeat("")), strict=False
        )
    ]
    title = Title(name=name, source_path=Path("film.mkv") if source else None, chapters=points)
    if duration_ms is not None:
        title.media = MediaInfo(
            path=Path("film.mkv"),
            duration_ms=duration_ms,
            video=VideoStreamInfo(width=1920, height=1080) if video else None,
        )
    return title


def project_of(*titles: Title, extra_menus: int = 0, music: Path = Path("music.ac3")) -> Project:
    """A project with the titles, and a main menu that has a look of its own: a background colour,
    a big title in its own font, a first button with its own style and font, and music (which a
    generated page must never take; ``music``: its file, which a test that compiles the project
    writes). ``extra_menus``: that many menus more, after it.
    """
    project = Project.new("Pages")
    main = project.menus[0]
    main.background = Background(color=LOOK_BACKGROUND)
    main.music = MenuMusic(path=music, duration_ms=60_000)
    main.elements = [
        TextElement(
            rect=Rect(160, 100, 1600, 160),
            text="Mon film",
            font=copy.deepcopy(HEADING_FONT),
            color=HEADING_COLOR,
            align=TextAlign.CENTER,
        ),
        TextElement(rect=Rect(160, 300, 800, 50), text="Sous-titre", font=FontStyle(size=30)),
        Button(
            label="Lecture",
            rect=Rect(760, 650, 400, 96),
            font=copy.deepcopy(LOOK_FONT),
            style=copy.deepcopy(LOOK_STYLE),
            actions=[Action(kind=ActionKind.JUMP_MENU)],
        ),
        Button(label="Autre", rect=Rect(760, 770, 400, 96), actions=[]),
    ]
    finish(main)
    for title in titles:
        project.add_title(title)
    for number in range(extra_menus):
        other = Menu(
            name=f"Menu {number + 2}",
            elements=[Button(label="Retour", rect=Rect(760, 900, 400, 96))],
        )
        project.add_menu(finish(other))
    return project


def pages_for(
    project: Project,
    title: Title,
    options: ChapterMenuOptions | None = None,
    *,
    measure: TextMeasure | None = None,
    add: bool = True,
) -> list[Menu]:
    """The pages of the chapter menu of ``title``, added to the project unless ``add`` is false."""
    pages = chapter_pages(project, title.id, options, measure=measure)
    if add:
        for page in pages:
            project.add_menu(page)
    return pages


def narrow(text: str, font: FontStyle) -> float:
    """A stand-in for the measure of a font: 10 pixels a character, whatever the size."""
    return 10.0 * len(text)


def chapter_buttons(menu: Menu) -> list[Button]:
    """The buttons of a page that play a chapter or the title, in order."""
    return [
        button
        for button in menu.buttons()
        if button.actions
        and button.actions[0].kind in (ActionKind.PLAY_CHAPTER, ActionKind.JUMP_TITLE)
    ]


def labels(menu: Menu) -> list[str]:
    """The labels of all the buttons of a page, in order."""
    return [button.label for button in menu.buttons()]


def named(menu: Menu, label: str) -> Button:
    """The one button of a page that has this label."""
    found = [button for button in menu.buttons() if button.label == label]
    assert len(found) == 1, (label, labels(menu))
    return found[0]


def liberation(fonts: Path) -> TextMeasure:
    """The measure of the renderer without Qt: the width that the bundled font gives a text."""
    faces: dict[tuple[bool, bool], Face] = {}

    def measure(text: str, font: FontStyle) -> float:
        key = (font.bold, font.italic)
        if key not in faces:
            faces[key] = read_face(fonts, *key)
        return faces[key].place(text, font.size)[1]

    return measure


def updated(
    project: Project, title: Title, *, measure: TextMeasure | None = narrow
) -> ChapterMenuUpdate:
    """The update of the pages of ``title``, made and done to ``project``; what it was."""
    plan = plan_update(project, title.id, measure=measure)
    apply_update(project, plan)
    return plan


def shape(project: Project, title_id: str) -> list[list[tuple[object, ...]]]:
    """What the pages of a title show and do, with nothing that tells two generations apart: for
    each page its name, size, mark, background and default button, then its elements in order
    (a button: label, what it does, place, look, picture, arrows; another element: its kind, place,
    text, font and color). Pages are told apart by their place in the set and buttons by their
    place in the page, not by id, so that two projects with the same pages made at different
    times compare equal.
    """
    pages = pages_of(project, title_id)
    order = {page.id: number for number, page in enumerate(pages)}

    def does(action: Action) -> tuple[object, ...]:
        if action.kind is ActionKind.JUMP_MENU:
            return (action.kind, order.get(action.menu_id or "", action.menu_id))
        return (action.kind, action.title_id == title_id, action.chapter_number)

    def element(page: Menu, found: MenuElement) -> tuple[object, ...]:
        places = {e.id: n for n, e in enumerate(page.elements)}
        if isinstance(found, Button):
            arrows = tuple(places.get(t or "", t) for t in astuple(found.navigation))
            picture = (found.thumbnail_title_id == title_id, found.thumbnail_time_ms)
            return (
                found.label,
                tuple(does(a) for a in found.actions),
                found.rect,
                found.style,
                found.font,
                picture,
                arrows,
            )
        if isinstance(found, TextElement):
            return (type(found), found.rect, found.text, found.font, found.color)
        return (type(found), found.rect)

    return [
        [
            (
                page.name,
                page.resolution,
                page.chapter_pages,
                page.background,
                page.music,
                next(
                    (n for n, e in enumerate(page.elements) if e.id == page.default_button_id), None
                ),
            ),
            *[element(page, e) for e in page.elements],
        ]
        for page in pages
    ]


def regenerated(
    project: Project,
    title_id: str,
    options: ChapterMenuOptions | None = None,
    *,
    measure: TextMeasure | None = narrow,
) -> list[list[tuple[object, ...]]]:
    """The pages that the generator would make now, in the shape of :func:`shape`: the project
    without the pages of the title, and the pages generated into it.
    """
    clean = copy.deepcopy(project)
    clean.menus = [m for m in clean.menus if m.chapter_pages is None]
    for page in chapter_pages(clean, title_id, options, measure=measure):
        clean.add_menu(page)
    return shape(clean, title_id)


def snapshot(menu: Menu) -> dict[str, str]:
    """Each element of a menu as text, by id: two snapshots equal say nothing changed in them."""
    return {element.id: repr(element) for element in menu.elements}


def anonymous(jsonable: object) -> object:
    """``jsonable`` with each identifier replaced by its rank of appearance: two updates of the
    same pages make buttons and pages that are the same but for the identifiers, which are drawn
    each time.
    """
    ranks: dict[str, str] = {}

    def collect(node: object) -> None:
        if isinstance(node, dict):
            if isinstance(node.get("id"), str):
                ranks.setdefault(node["id"], f"#{len(ranks)}")
            for value in node.values():
                collect(value)
        elif isinstance(node, list):
            for value in node:
                collect(value)

    def replace(node: object) -> object:
        if isinstance(node, dict):
            return {key: replace(value) for key, value in node.items()}
        if isinstance(node, list):
            return [replace(value) for value in node]
        return ranks.get(node, node) if isinstance(node, str) else node

    collect(jsonable)
    return replace(jsonable)
