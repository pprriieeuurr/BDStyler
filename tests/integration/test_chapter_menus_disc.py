"""Generated chapter menus, from project to disc with the real libraries (issue 16, since 2.2.0).

One short film of three chapters becomes two pages of a 2 x 1 grid, is compiled by the whole chain
(Qt images, bdmvkit, udfkit), and the disc that comes out is read back by the independent judges
of ``bdstyler.diagnostics``, which share no code with the writer: each button of each page does
what the plan says (it plays its chapter, it goes to the page before or after, it goes back), and
the image is a valid UDF 2.50. A third disc has its pages updated after a chapter was added, and
must be the disc that a fresh generation makes. A fourth has a first chapter that is not at the
start, so that the first page opens with the button that plays the title from its beginning.

What this proves is that the disc of such pages is well formed and that its buttons are wired as
planned. It does NOT prove that a player does what the judges read: not tried on a player yet.
The film of the qualification of the project (``docs/QUALIFICATION.md``) has its chapters from
its start: the button "Depuis le début" is read back by the judges here and has never been
tried on a player.
"""

from __future__ import annotations

import copy
import re
from dataclasses import dataclass
from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication

from bdstyler.bdmv import compile_project
from bdstyler.bdmv.plan import ButtonPlan, DiscPlan, MenuPlan
from bdstyler.core.chapter_menu_update import apply_update, plan_update
from bdstyler.core.chapter_menus import ChapterMenuOptions, chapter_pages
from bdstyler.diagnostics import bdparse, semantics
from bdstyler.diagnostics.expectations import expectations_from_plan
from bdstyler.encoders.ffprobe import probe_media
from bdstyler.models import (
    Action,
    ActionKind,
    Button,
    Chapter,
    Navigation,
    Project,
    Rect,
    Title,
    pages_of,
)

from .test_disc_pipeline import Built, build_disc, judge, make_source

pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("real_tools")]

GRID = ChapterMenuOptions(columns=2, rows=1)
FROM_ZERO = (0, 3000, 6000)
AFTER_ZERO = (1000, 4000, 7000)


def project_of(film: Path, starts: tuple[int, ...]) -> Project:
    """A project with a main menu ("Lire", "Chapitres") and the two pages of the chapters of the
    film, that "Chapitres" leads to.
    """
    project = Project.new("Chapitres")
    project.disc.volume_label = "Chapitres"
    title = Title(
        name="Film",
        source_path=film,
        media=probe_media(film),
        chapters=[Chapter(time_ms=start) for start in starts],
    )
    project.add_title(title)
    main = project.menus[0]
    play = Button(
        id="play",
        label="Lire",
        rect=Rect(160, 300, 480, 90),
        actions=[Action(kind=ActionKind.JUMP_TITLE, title_id=title.id)],
    )
    scenes = Button(id="scenes", label="Chapitres", rect=Rect(160, 420, 480, 90))
    play.navigation, scenes.navigation = Navigation(down="scenes"), Navigation(up="play")
    main.elements.extend([play, scenes])
    main.default_button_id = play.id
    for page in chapter_pages(project, title.id, GRID):
        project.add_menu(page)
    scenes.actions = [Action(kind=ActionKind.JUMP_MENU, menu_id=pages_of(project, title.id)[0].id)]
    return project


@dataclass
class Disc:
    built: Built
    checks: list[semantics.Check]

    @property
    def plan(self) -> DiscPlan:
        return self.built.plan

    def page(self, number: int) -> MenuPlan:
        """The page ``number`` (1 is the first) of the menus of the plan."""
        return self.plan.menus[number]


def made(root: Path, project: Project) -> Disc:
    built = build_disc(root, project)
    return Disc(built, judge(built.plan, built.disc, built.iso.path))


@pytest.fixture(scope="module")
def film(tmp_path_factory: pytest.TempPathFactory) -> Path:
    path = tmp_path_factory.mktemp("film") / "film.mkv"
    make_source(path, 9, 440, 880)
    return path


@pytest.fixture(scope="module")
def first(tmp_path_factory: pytest.TempPathFactory, qapp: QApplication, film: Path) -> Disc:
    return made(tmp_path_factory.mktemp("first"), project_of(film, FROM_ZERO))


@pytest.fixture(scope="module")
def updated(
    tmp_path_factory: pytest.TempPathFactory, qapp: QApplication, film: Path, first: Disc
) -> Disc:
    """The disc of the first project after a chapter was added and the pages were updated."""
    project = copy.deepcopy(first.built.project)
    project.titles[0].chapters.append(Chapter(time_ms=8000))
    apply_update(project, plan_update(project, project.titles[0].id))
    return made(tmp_path_factory.mktemp("updated"), project)


@pytest.fixture(scope="module")
def late(tmp_path_factory: pytest.TempPathFactory, qapp: QApplication, film: Path) -> Disc:
    return made(tmp_path_factory.mktemp("late"), project_of(film, AFTER_ZERO))


def wiring(menu: MenuPlan, button: ButtonPlan) -> dict[str, int]:
    """The neighbors of a button as the disc writes them: the number of the button in the menu
    that each arrow leads to, the button itself where the arrow leads nowhere.
    """
    order = [b.id for b in menu.buttons]
    own = order.index(button.id)
    arrows = {
        "up": button.neighbors.up,
        "down": button.neighbors.down,
        "left": button.neighbors.left,
        "right": button.neighbors.right,
    }
    return {name: own if target is None else order.index(target) for name, target in arrows.items()}


def passed(disc: Disc, menu: MenuPlan, label: str) -> str:
    """What the judges read of the button ``label`` of ``menu``, one check per line, all of them
    passed (``made`` does not let a failed one by).
    """
    lines = [c.text for c in disc.checks if c.text.startswith(f"menu {menu.name} / '{label}':")]
    assert lines and all(c.ok for c in disc.checks if c.text in lines)
    return "\n".join(lines)


def plays(disc: Disc, menu: MenuPlan, label: str, chapter: int) -> None:
    """The disc starts the chapter ``chapter`` of the movie of the plan at that button: the
    first chapter is the movie itself (a jump to its title), the others a play at a chapter.
    """
    text = passed(disc, menu, label)
    if chapter == 1:
        assert "chapter 1 -> title 1 (expected 1)" in text, text
    else:
        assert re.search(
            rf"chapter {chapter} of title 1 -> PLAY_PL_PM \(1, {chapter}\) "
            rf"\(expected \(1, {chapter}\)\)",
            text,
        ), text


def goes_to(disc: Disc, menu: MenuPlan, label: str, target: int) -> None:
    """The button leads to the menu ``target`` (its number in the plan) of the disc."""
    expected = disc.plan.menu_title_number(target)
    assert f"-> title {expected} (expected {expected})" in passed(disc, menu, label)


class TestTwoPages:
    def test_the_judges_accept_the_disc_and_its_image(self, first: Disc) -> None:
        assert len(first.checks) >= 100

    def test_the_pages_are_two_menus_more_than_the_main_menu_alone(self, first: Disc) -> None:
        assert [m.name for m in first.plan.menus] == [
            "Menu principal",
            "Page 1 — Film",
            "Page 2 — Film",
        ]
        clips = sorted(p.name for p in (first.built.disc / "BDMV" / "STREAM").iterdir())
        # the movie, the main menu and the two pages: two clips more than the main menu alone
        assert clips == ["00001.m2ts", "00002.m2ts", "00003.m2ts", "00004.m2ts"]
        assert len(first.plan.menus) - 1 == 2

    def test_every_button_of_the_first_page_does_what_it_says(self, first: Disc) -> None:
        page = first.page(1)
        assert [b.label for b in page.buttons] == ["Chapitre 1", "Chapitre 2", "Retour", "Suivant"]
        plays(first, page, "Chapitre 1", 1)
        plays(first, page, "Chapitre 2", 2)
        goes_to(first, page, "Retour", 1)
        goes_to(first, page, "Suivant", 3)

    def test_every_button_of_the_second_page_does_what_it_says(self, first: Disc) -> None:
        page = first.page(2)
        assert [b.label for b in page.buttons] == ["Chapitre 3", "Précédent", "Retour"]
        plays(first, page, "Chapitre 3", 3)
        goes_to(first, page, "Précédent", 2)
        goes_to(first, page, "Retour", 1)

    def test_the_main_menu_leads_to_the_first_page(self, first: Disc) -> None:
        goes_to(first, first.page(0), "Chapitres", 2)

    def test_the_buttons_are_wired_to_the_neighbors_of_the_plan(self, first: Disc) -> None:
        for menu in first.plan.menus[1:]:
            for button in menu.buttons:
                assert f"neighbors {wiring(menu, button)}" in passed(first, menu, button.label), (
                    menu.name,
                    button.label,
                )

    def test_every_chapter_has_a_button_and_the_disc_has_that_many_chapters(
        self, first: Disc
    ) -> None:
        played = {
            b.jump.chapter
            for menu in first.plan.menus[1:]
            for b in menu.buttons
            if b.jump is not None and b.label.startswith("Chapitre")
        }
        assert played == {1, 2, 3} and len(first.plan.titles[0].chapters) == 3

    def test_the_clips_of_the_pages_hold_a_stream_of_buttons(self, first: Disc) -> None:
        for menu in first.plan.menus[1:]:
            clip = first.built.disc / "BDMV" / "STREAM"
            number = first.plan.menu_title_number(menu.number)
            segments = bdparse.read_m2ts(clip / f"{number:05d}.m2ts")["ig_segments"]
            (page,) = bdparse.summarize_ig(segments)["ics"]["pages"]
            assert sum(len(group["buttons"]) for group in page["bogs"]) == len(menu.buttons)


class TestAfterAnUpdate:
    def test_the_judges_accept_the_disc_and_its_image(self, updated: Disc) -> None:
        assert len(updated.checks) >= 100

    def test_the_new_chapter_has_its_button_on_the_second_page(self, updated: Disc) -> None:
        page = updated.page(2)
        assert [b.label for b in page.buttons] == [
            "Chapitre 3",
            "Chapitre 4",
            "Précédent",
            "Retour",
        ]
        plays(updated, page, "Chapitre 3", 3)
        plays(updated, page, "Chapitre 4", 4)
        goes_to(updated, page, "Précédent", 2)

    def test_the_first_page_is_as_it_was(self, updated: Disc, first: Disc) -> None:
        old, new = first.page(1), updated.page(1)
        assert [(b.label, b.jump, b.rect) for b in new.buttons] == [
            (b.label, b.jump, b.rect) for b in old.buttons
        ]

    def test_the_disc_is_the_one_that_a_fresh_generation_makes(
        self, updated: Disc, film: Path
    ) -> None:
        fresh = compile_project(project_of(film, (*FROM_ZERO, 8000)))

        def shape(plan: DiscPlan) -> list[tuple[str, list[tuple[object, ...]]]]:
            return [
                (m.name, [(b.label, b.jump, b.rect, wiring(m, b)) for b in m.buttons])
                for m in plan.menus
            ]

        assert shape(updated.plan) == shape(fresh)
        assert (
            semantics.failures(
                semantics.check_disc(
                    expectations_from_plan(fresh), bdparse.read_disc(updated.built.disc)
                )
            )
            == []
        )


class TestFromTheStart:
    """A first chapter after the start of the video: the disc adds a chapter at 0 s that no chapter
    button reaches, and the first page opens with "Depuis le début".
    """

    def test_the_judges_accept_the_disc_and_its_image(self, late: Disc) -> None:
        assert len(late.checks) >= 100

    def test_the_first_page_opens_with_the_start_of_the_title(self, late: Disc) -> None:
        page = late.page(1)
        assert [b.label for b in page.buttons] == [
            "Depuis le début",
            "Chapitre 1",
            "Retour",
            "Suivant",
        ]
        assert "-> title 1 (expected 1)" in passed(late, page, "Depuis le début")

    def test_the_chapters_are_those_of_the_disc_shifted_by_the_chapter_at_the_start(
        self, late: Disc
    ) -> None:
        """The button of the chapter n plays the chapter n + 1 of the disc: the disc has one more
        chapter than the title, the one at 0 s."""
        assert len(late.plan.titles[0].chapters) == 4
        plays(late, late.page(1), "Chapitre 1", 2)
        plays(late, late.page(2), "Chapitre 2", 3)
        plays(late, late.page(2), "Chapitre 3", 4)

    def test_the_pages_are_two_as_the_four_buttons_need(self, late: Disc) -> None:
        assert [m.name for m in late.plan.menus] == [
            "Menu principal",
            "Page 1 — Film",
            "Page 2 — Film",
        ]
        goes_to(late, late.page(1), "Suivant", 3)
        goes_to(late, late.page(2), "Précédent", 2)
