"""The chapter pages of the qualification disc made with ``--chapter-menus`` (since 2.2.0), and the
judges of what they do.

A disc whose "Chapitres" menu is made by the generator of release 2.2.0 (``core/chapter_menus.py``)
instead of by hand: **none of it was tried on a player yet**, and no set of pages generated this way
was ever played. The disc is the plain one, and:

1. the four chapters of the movie are named as the buttons of the hand-made menu were
   ("Chapitre 1 · 0:00" and so on): the generator labels a button with the name of its chapter;
2. the "Chapitres" menu is replaced by **two pages** of a grid of two chapter buttons side by side
   (the movie has four chapters): page 1 has chapters 1 and 2, "Retour" and "Suivant"; page 2 has
   chapters 3 and 4, "Précédent" and "Retour". A page is an ordinary menu, a clip of its own;
3. what led to the old menu, the "Chapitres" button of the main menu and the end of the bonus,
   leads to the first page.

The labels are cut with the estimate of the generator and not with a font, so that the pages are
the same on every machine; no label of this disc is long enough to be cut (a test says so).

There are two judges, both pure data and made of what the sheet (``docs/QUALIFICATION.md``,
checklist U) says, **not** of the generator's own rules. :func:`judge_plan` plays the plan with the
player of the application, as a viewer with a remote would: the main menu leads to page 1, "Suivant"
to page 2, a chapter chosen on either page starts the movie at its time, "Précédent" and "Retour"
go back, the Top Menu key goes to the main menu and the end of the bonus to page 1; the arrows reach
every button and no page has music. :func:`judge_disc` hands the semantic judge of
``bdstyler.diagnostics`` an expectation that has the pages written out, with the jump of each of
their buttons, and the disc that was written and read back must do just that. A disc made without
the option fails both, and a test says so.

Neither Qt, nor a process, nor ``bdmvkit``.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from dataclasses import replace
from typing import Any, Final

from bdstyler.bdmv.plan import ButtonPlan, DiscPlan, MenuPlan
from bdstyler.core.chapter_menus import ChapterMenuOptions, chapter_pages, estimated_width
from bdstyler.core.playback import Playback, Player, Screen
from bdstyler.core.qualification import QualificationSpec, chapter_label
from bdstyler.core.qualification_subtitles import Verdict
from bdstyler.diagnostics import semantics
from bdstyler.diagnostics.expectations import expectations_from_plan
from bdstyler.models import (
    FPS_23_976,
    Action,
    ActionKind,
    AudioMode,
    EncodingMode,
    Project,
    VideoFormat,
)

__all__ = [
    "BACK",
    "BONUS",
    "CHAPTERS",
    "COLUMNS",
    "NEXT",
    "PER_PAGE",
    "PREVIOUS",
    "ROWS",
    "Verdict",
    "configure",
    "expected_disc",
    "judge_disc",
    "judge_plan",
    "wanted_pages",
]

#: The grid of chapter buttons of a page: two side by side, so that the four chapters of the movie
#: make two pages and "Suivant" is a real button.
COLUMNS, ROWS = 2, 1
PER_PAGE: Final = COLUMNS * ROWS
OPTIONS: Final = ChapterMenuOptions(columns=COLUMNS, rows=ROWS)

#: The texts the sheet quotes, in the language of the disc (French, written out here and not read
#: from the generator): the "Chapitres" menu that the pages replace and the button of the main
#: menu that leads to it, the button of the main menu that starts the bonus, the three buttons of
#: navigation of a page.
CHAPTERS: Final = "Chapitres"
BONUS: Final = "Bonus"
PREVIOUS, BACK, NEXT = "Précédent", "Retour", "Suivant"
#: Where things stand in the project of the plain disc: the movie and the bonus, the main menu, the
#: "Chapitres" menu that the pages replace, the menu of the language tests.
FILM = 0
MAIN, CHAPTERS_MENU, LANGUAGES = 0, 1, 2
LANGUAGES_NAME: Final = "Langues (essais)"
#: The title number of the movie on the disc (from 1).
FILM_NUMBER: Final = 1


# --------------------------------------------------------------------------- #
# The project
# --------------------------------------------------------------------------- #
def _actions(project: Project) -> Iterator[Action]:
    """Every navigation action of the project: the start of the disc, the end of each title and
    of each menu, the buttons."""
    yield project.first_play
    for title in project.titles:
        yield title.end_action
    for menu in project.menus:
        for button in menu.buttons():
            yield from button.actions
        if menu.end_action is not None:
            yield menu.end_action


def configure(project: Project) -> None:
    """Replaces the "Chapitres" menu by its two pages, made by the generator, and names the
    chapters of the movie after the buttons they replace. ``ValueError`` if the project is not the
    plain disc of the tool (two titles, the main menu, the "Chapitres" menu and the menu of the
    language tests), which these pages are tried on alone.

    The pages go where the old menu was, the main menu and the end of the bonus lead to the first of
    them, and "Retour" of each leads to the main menu. The labels are cut with the estimate of the
    generator: the same pages on every machine.
    """
    disc = project.disc
    if (
        len(project.titles) != 2
        or [menu.name for menu in project.menus[CHAPTERS_MENU:]] != [CHAPTERS, LANGUAGES_NAME]
        or project.menus[MAIN].music is not None
        or disc.video_format is not VideoFormat.HD_1080
        or disc.frame_rate != FPS_23_976
        or disc.normalize_loudness
        or disc.subtitle_box
        or len(project.titles[FILM].chapters) != 2 * PER_PAGE
        or any(title.encoding is EncodingMode.REMUX for title in project.titles)
        or any(track.audio_mode is AudioMode.KEEP for track in project.titles[FILM].audio_tracks)
    ):
        raise ValueError(
            "a disc whose chapter menu is generated needs the plain disc of the tool (a movie of "
            "four chapters, a bonus, the main menu, the 'Chapitres' menu and the language "
            "tests) and does not go with music, an interlaced source, a copy, a cadence, a kept "
            "sound, a loudness setting, a look of the subtitles or another video format: it is "
            "tried alone"
        )
    film, old = project.titles[FILM], project.menus[CHAPTERS_MENU]
    for number, chapter in enumerate(film.sorted_chapters(), 1):
        chapter.name = chapter_label(number, chapter.time_ms // 1000)
    pages = chapter_pages(project, film.id, OPTIONS, measure=estimated_width)
    for action in _actions(project):
        if action.kind is ActionKind.JUMP_MENU and action.menu_id == old.id:
            action.menu_id = pages[0].id
    project.menus[CHAPTERS_MENU : CHAPTERS_MENU + 1] = pages


# --------------------------------------------------------------------------- #
# What the sheet says
# --------------------------------------------------------------------------- #
def wanted_pages(spec: QualificationSpec) -> list[list[str]]:
    """The labels of the buttons of each page, as the sheet says them: the chapters of the movie
    (``spec``) a page at a time, then "Précédent" (but on the first page), "Retour" and "Suivant"
    (but on the last page)."""
    labels = [chapter_label(number, start) for number, start in enumerate(spec.film_chapters, 1)]
    chunks = [labels[start : start + PER_PAGE] for start in range(0, len(labels), PER_PAGE)]
    return [
        [*chunk, *([PREVIOUS] if page else []), BACK, *([NEXT] if page < len(chunks) - 1 else [])]
        for page, chunk in enumerate(chunks)
    ]


def _pages(plan: DiscPlan, spec: QualificationSpec) -> list[MenuPlan] | None:
    """The menus of the plan that are the pages, ``None`` if it has not the menus of the disc: the
    main menu, the pages, the language tests."""
    count = len(wanted_pages(spec))
    if len(plan.menus) != 2 + count:
        return None
    return list(plan.menus[CHAPTERS_MENU : CHAPTERS_MENU + count])


def _labels(menu: MenuPlan) -> list[str]:
    return [button.label for button in menu.buttons]


def _button(menu: MenuPlan | None, label: str) -> ButtonPlan | None:
    return (
        next((button for button in menu.buttons if button.label == label), None) if menu else None
    )


def _structure(plan: DiscPlan, spec: QualificationSpec) -> Verdict:
    """The disc has the main menu, the pages and the language tests, and each page has the buttons
    that the sheet says, whatever their order."""
    wanted = wanted_pages(spec)
    pages = _pages(plan, spec)
    if pages is None:
        named = ", ".join(f"'{menu.name}'" for menu in plan.menus)
        return Verdict(
            f"menus: the main menu, {len(wanted)} pages of the chapter menu and the language "
            f"tests ({2 + len(wanted)} in all)",
            False,
            f"{len(plan.menus)} menus: {named}",
        )
    return Verdict(
        f"menus: {len(wanted)} pages, {PER_PAGE} chapters on each with '{PREVIOUS}', '{BACK}' and "
        f"'{NEXT}' where the sheet says",
        [sorted(_labels(page)) for page in pages] == [sorted(page) for page in wanted],
        " | ".join(", ".join(_labels(page)) for page in pages),
    )


# --------------------------------------------------------------------------- #
# The plan, played
# --------------------------------------------------------------------------- #
class _Viewer:
    """A person with a remote: the player of the application, and the keys that he presses by the
    label of the button."""

    def __init__(self, plan: DiscPlan) -> None:
        self.player = Player(plan)

    def at(self, menu: MenuPlan) -> None:
        self.player.show_menu(menu.source_id)

    def press(self, label: str) -> Playback:
        """OK on the button ``label`` of the menu shown (the state is returned as it is when the
        menu has none: nothing happens, and the next check says where the viewer is)."""
        state = self.player.state
        button = _button(state.menu, label) if state.screen is Screen.MENU else None
        return state if button is None else self.player.activate(button.id)


def _on(state: Playback, menu: MenuPlan) -> bool:
    return (
        state.screen is Screen.MENU and state.menu is not None
        and state.menu.source_id == menu.source_id
    )  # fmt: skip


def _where(state: Playback) -> str:
    if state.screen is Screen.MENU and state.menu is not None:
        return f"menu '{state.menu.name}'"
    if state.screen is Screen.MOVIE and state.title is not None:
        return f"'{state.title.name}' at {state.title.chapters[state.chapter - 1]:g} s"
    return "nothing"


def _default(plan: DiscPlan, pages: list[MenuPlan], spec: QualificationSpec) -> Verdict:
    """A page opens on its first chapter."""
    first = [labels[0] for labels in wanted_pages(spec)]
    found = [
        button.label
        for page in pages
        for button in page.buttons
        if button.id == page.default_button
    ]
    return Verdict(
        "pages: each opens with its first chapter selected",
        found == first,
        ", ".join(found) or "no default button",
    )


def _reached(page: MenuPlan) -> set[str]:
    """The buttons that the arrows reach from the one that the page opens on."""
    near = {
        button.id: {
            found
            for found in (
                button.neighbors.up,
                button.neighbors.down,
                button.neighbors.left,
                button.neighbors.right,
            )
            if found is not None
        }
        for button in page.buttons
    }
    seen, queue = set(), [page.default_button]
    while queue:
        current = queue.pop()
        if current not in seen and current in near:
            seen.add(current)
            queue.extend(near[current])
    return seen


def _arrows(pages: list[MenuPlan]) -> Verdict:
    unreached = [
        button.label for page in pages for button in page.buttons if button.id not in _reached(page)
    ]
    return Verdict(
        "pages: the arrows reach every button from the one that the page opens on",
        not unreached,
        ", ".join(unreached) or "every button reached",
    )


def _silent(pages: list[MenuPlan]) -> Verdict:
    noisy = [page.name for page in pages if page.music is not None]
    return Verdict(
        "pages: no music (a page is a clip of its own: the music would start again at each)",
        not noisy,
        ", ".join(noisy) or "none has music",
    )


def _first_page(viewer: _Viewer, main: MenuPlan, pages: list[MenuPlan]) -> Verdict:
    viewer.at(main)
    state = viewer.press(CHAPTERS)
    return Verdict(
        f"main menu: '{CHAPTERS}' shows the first page", _on(state, pages[0]), _where(state)
    )


def _between(viewer: _Viewer, pages: list[MenuPlan]) -> list[Verdict]:
    """'Suivant' shows the next page and 'Précédent' the page before, from every page."""
    forward, backward = [], []
    for number in range(len(pages) - 1):
        viewer.at(pages[number])
        forward.append(_on(viewer.press(NEXT), pages[number + 1]))
        viewer.at(pages[number + 1])
        backward.append(_on(viewer.press(PREVIOUS), pages[number]))
    return [
        Verdict(
            f"pages: '{label}' shows the page {where}",
            all(found),
            f"{sum(found)} of {len(found)} pages lead to the page {where}",
        )
        for label, where, found in ((NEXT, "after", forward), (PREVIOUS, "before", backward))
    ]


def _chapters(viewer: _Viewer, pages: list[MenuPlan], spec: QualificationSpec) -> Verdict:
    """Each chapter button, on its own page, starts the movie at the time that its label says."""
    times = {
        chapter_label(number, start): start for number, start in enumerate(spec.film_chapters, 1)
    }
    seen, wrong = [], []
    for page, labels in zip(pages, wanted_pages(spec), strict=True):
        for label in (label for label in labels if label in times):
            viewer.at(page)
            state = viewer.press(label)
            title = state.title
            right = (
                state.screen is Screen.MOVIE
                and title is not None
                and title.number == FILM_NUMBER
                and title.chapters[state.chapter - 1] == times[label]
            )
            seen.append(f"{label}: {_where(state)}")
            if not right:
                wrong.append(label)
    return Verdict(
        "pages: each chapter button starts the movie at its time, on every page",
        not wrong,
        "; ".join(seen) or "no chapter button",
    )


def _back(viewer: _Viewer, main: MenuPlan, pages: list[MenuPlan]) -> list[Verdict]:
    """'Retour' of every page and the Top Menu key show the main menu."""
    led = []
    for page in pages:
        viewer.at(page)
        led.append(_on(viewer.press(BACK), main))
    viewer.at(pages[-1])
    state = viewer.player.top_menu()
    return [
        Verdict(
            f"pages: '{BACK}' shows the main menu, on every page",
            all(led),
            f"{sum(led)} of {len(led)} pages lead back",
        ),
        Verdict("pages: the Top Menu key shows the main menu", _on(state, main), _where(state)),
    ]


def _end_of_the_bonus(viewer: _Viewer, main: MenuPlan, pages: list[MenuPlan]) -> Verdict:
    viewer.at(main)
    state = viewer.press(BONUS)
    started = state.screen is Screen.MOVIE and state.title is not None
    ended = viewer.player.end_of_title() if started else state
    return Verdict(
        "the end of the bonus shows the first page",
        started and _on(ended, pages[0]),
        _where(ended),
    )


def judge_plan(plan: DiscPlan, spec: QualificationSpec) -> list[Verdict]:
    """Every check of the pages of ``plan`` (the disc of ``spec``): the menus and their buttons,
    then the way through them with the player of the application. A plan that has not the menus
    of the disc fails the first check and has no other."""
    structure = _structure(plan, spec)
    pages = _pages(plan, spec)
    if not structure.ok or pages is None:
        return [structure]
    main, viewer = plan.menus[MAIN], _Viewer(plan)
    return [
        structure,
        _default(plan, pages, spec),
        _arrows(pages),
        _silent(pages),
        _first_page(viewer, main, pages),
        *_between(viewer, pages),
        _chapters(viewer, pages, spec),
        *_back(viewer, main, pages),
        _end_of_the_bonus(viewer, main, pages),
    ]


# --------------------------------------------------------------------------- #
# The written disc
# --------------------------------------------------------------------------- #
def expected_disc(plan: DiscPlan, spec: QualificationSpec) -> semantics.ExpectedDisc:
    """What the sheet says that the written disc does, in the terms of the semantic judge: the
    movies, the main menu and the language tests as the plan has them, but the jump of the buttons
    that lead to the pages and of the buttons of the pages themselves, the end of the movie and of
    the bonus and the Top Menu key written out here, with the numbers of the sheet. ``ValueError``
    if the plan has not the menus and the buttons of the disc (:func:`judge_plan` says which).
    """
    wanted = wanted_pages(spec)
    structure = _structure(plan, spec)
    if not structure.ok:
        raise ValueError(f"the plan has not the pages of the sheet: {structure.detail}")
    base = expectations_from_plan(plan)
    slugs = [menu.slug for menu in plan.menus]
    names = {
        chapter_label(number, start): f"chapter:{FILM_NUMBER}:{number}"
        for number, start in enumerate(spec.film_chapters, 1)
    }
    menus = list(base.menus)
    for number, labels in enumerate(wanted):
        place = CHAPTERS_MENU + number
        jumps = {
            **names,
            BACK: f"menu:{slugs[MAIN]}",
            PREVIOUS: f"menu:{slugs[place - 1]}",
            NEXT: f"menu:{slugs[place + 1]}",
        }
        buttons = tuple(replace(found, jump=jumps[found.label]) for found in menus[place].buttons)
        first = next(found.id for found in buttons if found.label == labels[0])
        menus[place] = replace(menus[place], buttons=buttons, default=first)
    main = menus[MAIN]
    main = replace(
        main,
        buttons=tuple(
            replace(found, jump=f"menu:{slugs[CHAPTERS_MENU]}")
            if found.label == CHAPTERS
            else found
            for found in main.buttons
        ),
    )
    menus[MAIN] = main
    film, bonus = base.titles
    return replace(
        base,
        menus=tuple(menus),
        titles=(
            replace(film, end=f"menu:{slugs[MAIN]}"),
            replace(bonus, end=f"menu:{slugs[CHAPTERS_MENU]}"),
        ),
        top_menu=f"menu:{slugs[MAIN]}",
    )


def judge_disc(plan: DiscPlan, spec: QualificationSpec, read: Mapping[str, Any]) -> list[Verdict]:
    """The written disc (``read``: what ``bdstyler.diagnostics.bdparse.read_disc`` gives of its
    folder) against the sheet: its index lists the two movies and the menus that the sheet has, and
    :func:`expected_disc` is what the semantic judge holds it to: the number of buttons of each
    page, their places, their neighbors, the jump of each and the page that opens."""
    menus = 2 + len(wanted_pages(spec))
    titles = read["index"]["titles"]
    kinds = [title.get("playback") for title in titles]
    verdicts = [
        Verdict(
            f"index: 2 movies and {menus} menus (the main menu, the pages, the language tests)",
            kinds == ["movie"] * 2 + ["interactive"] * menus,
            f"{len(titles)} titles: {', '.join(str(kind) for kind in kinds)}",
        )
    ]
    try:
        expected = expected_disc(plan, spec)
    except ValueError as exc:
        return [*verdicts, Verdict("pages: the disc is held to the sheet", False, str(exc))]
    checks = semantics.check_disc(expected, read)
    failed = semantics.failures(checks)
    return [
        *verdicts,
        Verdict(
            "pages: the written disc does what the sheet says (buttons, places, neighbors, jumps)",
            not failed,
            f"{len(checks)} checks, {len(failed)} failed"
            + (": " + "; ".join(failed[:3]) if failed else ""),
        ),
    ]
