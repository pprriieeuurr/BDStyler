"""Chapter pages that are the disc's menu, from project to disc with the real libraries.

Two short films become pages of a 2 x 1 grid with no "Retour", linked into one series: two pages
for the first film (three chapters), one for the second (two). The disc is compiled by the whole
chain (Qt images, bdmvkit, udfkit) and read back by the independent judges of
``bdstyler.diagnostics``, which share no code with the writer: the menu key leads to the first
page, "Suivant" and "Précédent" cross from one film to the other, and no check of the disc or of
its image fails.

What this proves is that the disc is well formed and that its buttons are wired as planned. It
does NOT prove that a player does what the judges read: not tried on a player.
"""

from __future__ import annotations

from dataclasses import dataclass

import pytest
from PySide6.QtWidgets import QApplication

from bdstyler.bdmv.plan import MenuPlan
from bdstyler.core.chapter_menus import ChapterMenuOptions
from bdstyler.core.chapter_series import apply_generation, plan_generation
from bdstyler.diagnostics import semantics
from bdstyler.encoders.ffprobe import probe_media
from bdstyler.models import Chapter, Project, Title, pages_of

from .test_disc_pipeline import Built, build_disc, judge, make_source

pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("real_tools")]

GRID = ChapterMenuOptions(columns=2, rows=1, standalone=True)


@dataclass
class Disc:
    built: Built
    checks: list[semantics.Check]

    def page(self, number: int) -> MenuPlan:
        """The menus of the plan: the first is the main menu."""
        return self.built.plan.menus[number]

    def passed(self, menu: MenuPlan, label: str) -> str:
        """What the judges read of the button ``label`` of ``menu``, all of it passed."""
        start = f"menu {menu.name} / '{label}':"
        lines = [c.text for c in self.checks if c.text.startswith(start)]
        assert lines
        return "\n".join(lines)

    def goes_to(self, menu: MenuPlan, label: str, target: int) -> None:
        """The button leads to the menu ``target`` (its number in the plan) of the disc."""
        expected = self.built.plan.menu_title_number(target)
        assert f"-> title {expected} (expected {expected})" in self.passed(menu, label)


@pytest.fixture(scope="module")
def disc(tmp_path_factory: pytest.TempPathFactory, qapp: QApplication) -> Disc:
    root = tmp_path_factory.mktemp("series")
    project = Project.new("Series")
    project.disc.volume_label = "Series"
    for name, seconds, starts in (("A", 9, (0, 3000, 6000)), ("B", 6, (0, 3000))):
        source = root / f"{name}.mkv"
        make_source(source, seconds, 440, 880)
        project.add_title(
            Title(
                name=name,
                source_path=source,
                media=probe_media(source),
                chapters=[Chapter(time_ms=start) for start in starts],
            )
        )
    for title in project.titles:
        apply_generation(project, plan_generation(project, title.id, GRID))
    built = build_disc(root, project)
    return Disc(built, judge(built.plan, built.disc, built.iso.path))


def test_the_menu_key_shows_the_first_page(disc: Disc) -> None:
    project, plan = disc.built.project, disc.built.plan
    first = pages_of(project, project.titles[0].id)[0]
    assert next(menu.source_id for menu in plan.menus) == first.id
    assert len(plan.menus) == 3  # no other menu: the empty one of the new project is gone
    number = plan.menu_title_number(plan.menus[0].number)
    assert f"Top Menu: -> title {number} (expected {number})" in [c.text for c in disc.checks]


def test_suivant_and_precedent_cross_from_one_film_to_the_other(disc: Disc) -> None:
    one, two, three = (disc.page(number) for number in range(3))
    disc.goes_to(one, "Suivant", two.number)
    disc.goes_to(two, "Précédent", one.number)
    disc.goes_to(two, "Suivant", three.number)
    disc.goes_to(three, "Précédent", two.number)
    assert [button.label for button in one.buttons if button.label == "Précédent"] == []
    assert [button.label for button in three.buttons if button.label == "Suivant"] == []


def test_no_page_has_a_retour(disc: Disc) -> None:
    assert not any(b.label == "Retour" for menu in disc.built.plan.menus for b in menu.buttons)
