"""The judges of the qualification disc made with ``--chapter-menus``
(``core/qualification_chapter_menus.py``): the plan played with the player of the application, and
the expectation that the written disc is held to.

A judge that cannot fail proves nothing: each check is shown to fail on a plan that is wrong in
exactly that way (made with ``dataclasses.replace`` from the plan of the right disc), and the plan
of a disc made without the option fails and does not raise. The disc that was written is read with
``bdstyler.diagnostics``, which needs a real disc: the part of ``judge_disc`` that does not need
one is tested here with the semantic judge stubbed, the rest in
``tests/integration/test_qualification_chapters.py``.
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from bdstyler.bdmv.plan import Destination, DiscPlan
from bdstyler.core import qualification as q
from bdstyler.core import qualification_chapter_menus as pages
from bdstyler.core.qualification_subtitles import Verdict
from bdstyler.diagnostics import semantics
from bdstyler.diagnostics.expectations import expectations_from_plan

from .qualification_chapter_menus_support import (
    MAIN,
    PAGE_1,
    PAGE_2,
    plan_of,
    retargeted,
    sources_in,
    unlinked,
    with_default,
    with_end,
    with_music,
)

#: What the checks are called, as the sheet says them (the beginning of each, in the order played).
CHECKS = [
    "menus: 2 pages, 2 chapters on each",
    "pages: each opens with its first chapter selected",
    "pages: the arrows reach every button",
    "pages: no music",
    "main menu: 'Chapitres' shows the first page",
    "pages: 'Suivant' shows the page after",
    "pages: 'Précédent' shows the page before",
    "pages: each chapter button starts the movie at its time",
    "pages: 'Retour' shows the main menu, on every page",
    "pages: the Top Menu key shows the main menu",
    "the end of the bonus shows the first page",
]
# the menus of the plan are numbered from 1: the main menu, the pages, the languages
MENU = {
    "main": Destination.to_menu(1),
    "one": Destination.to_menu(2),
    "two": Destination.to_menu(3),
}


@pytest.fixture
def plan(tmp_path: Path) -> DiscPlan:
    return plan_of(sources_in(tmp_path))


def failed(verdicts: list[Verdict]) -> list[str]:
    """The checks that failed, by the beginning of their name."""
    return [
        wanted
        for verdict, wanted in zip(verdicts, CHECKS, strict=False)
        if not verdict.ok and verdict.name.startswith(wanted)
    ]


# --------------------------------------------------------------------------- #
# What the sheet says
# --------------------------------------------------------------------------- #
class TestWhatTheSheetSays:
    def test_the_pages_of_the_full_disc(self) -> None:
        assert pages.wanted_pages(q.FULL) == [
            ["Chapitre 1 · 0:00", "Chapitre 2 · 1:00", "Retour", "Suivant"],
            ["Chapitre 3 · 2:00", "Chapitre 4 · 3:00", "Précédent", "Retour"],
        ]

    def test_the_pages_of_the_quick_disc_have_the_times_of_its_chapters(self) -> None:
        assert pages.wanted_pages(q.QUICK) == [
            ["Chapitre 1 · 0:00", "Chapitre 2 · 0:10", "Retour", "Suivant"],
            ["Chapitre 3 · 0:20", "Chapitre 4 · 0:30", "Précédent", "Retour"],
        ]

    def test_the_texts_of_the_buttons_are_written_out_in_french(self) -> None:
        assert (pages.PREVIOUS, pages.BACK, pages.NEXT) == ("Précédent", "Retour", "Suivant")
        assert (pages.CHAPTERS, pages.BONUS) == ("Chapitres", "Bonus")
        assert pages.LANGUAGES_NAME == "Langues (essais)"


# --------------------------------------------------------------------------- #
# The plan, played
# --------------------------------------------------------------------------- #
class TestThePlanOfTheRightDisc:
    @pytest.mark.parametrize("spec", [q.FULL, q.QUICK], ids=["full", "quick"])
    def test_every_check_passes_and_each_is_named(
        self, tmp_path: Path, spec: q.QualificationSpec
    ) -> None:
        verdicts = pages.judge_plan(plan_of(sources_in(tmp_path), spec=spec), spec)
        assert [verdict.ok for verdict in verdicts] == [True] * len(CHECKS)
        for verdict, wanted in zip(verdicts, CHECKS, strict=True):
            assert verdict.name.startswith(wanted), (verdict.name, wanted)
            assert verdict.detail

    def test_the_details_say_where_the_viewer_is(self, plan: DiscPlan) -> None:
        details = " ".join(verdict.detail for verdict in pages.judge_plan(plan, q.FULL))
        assert "menu 'Page 1 — Film d'essai'" in details
        assert "'Film d'essai' at 180 s" in details  # chapter 4, from the page 2
        assert "menu 'Menu principal'" in details


class TestThePlanOfADiscMadeWithoutTheOption:
    def test_it_fails_with_one_verdict_and_does_not_raise(self, tmp_path: Path) -> None:
        plain = plan_of(sources_in(tmp_path), configured=False)
        verdicts = pages.judge_plan(plain, q.FULL)
        assert len(verdicts) == 1 and not verdicts[0].ok
        assert verdicts[0].name.startswith("menus: the main menu, 2 pages of the chapter menu")
        assert "3 menus: 'Menu principal', 'Chapitres', 'Langues (essais)'" in verdicts[0].detail

    @pytest.mark.parametrize("count", [0, 1, 2, 3, 5])
    def test_a_plan_with_another_number_of_menus_fails_too(
        self, plan: DiscPlan, count: int
    ) -> None:
        menus = (*plan.menus, *plan.menus)[:count]
        verdicts = pages.judge_plan(replace(plan, menus=menus), q.FULL)
        assert len(verdicts) == 1 and not verdicts[0].ok

    def test_the_pages_of_the_full_disc_are_not_those_of_the_quick_one(
        self, plan: DiscPlan
    ) -> None:
        verdicts = pages.judge_plan(plan, q.QUICK)  # "Chapitre 2 · 1:00" is not "… · 0:10"
        assert not verdicts[0].ok and len(verdicts) == 1


class TestEachCheckFailsOnAPlanThatIsWrongInThatWay:
    def only(self, plan: DiscPlan, wanted: str) -> None:
        verdicts = pages.judge_plan(plan, q.FULL)
        assert failed(verdicts) == [wanted], [(v.name, v.ok) for v in verdicts]
        assert [verdict.ok for verdict in verdicts].count(False) == 1  # and none else

    def test_suivant_that_leads_to_the_main_menu(self, plan: DiscPlan) -> None:
        self.only(retargeted(plan, PAGE_1, "Suivant", MENU["main"]), CHECKS[5])

    def test_suivant_that_leads_to_its_own_page(self, plan: DiscPlan) -> None:
        self.only(retargeted(plan, PAGE_1, "Suivant", MENU["one"]), CHECKS[5])

    def test_precedent_that_leads_to_the_main_menu(self, plan: DiscPlan) -> None:
        self.only(retargeted(plan, PAGE_2, "Précédent", MENU["main"]), CHECKS[6])

    def test_a_button_of_the_page_that_does_nothing(self, plan: DiscPlan) -> None:
        self.only(retargeted(plan, PAGE_1, "Suivant", None), CHECKS[5])

    @pytest.mark.parametrize(
        "jump",
        [Destination.to_chapter(1, 3), Destination.to_title(1), Destination.to_chapter(2, 1)],
        ids=["the chapter before", "the movie from its start", "the bonus"],
    )
    def test_a_chapter_button_of_the_second_page_that_aims_at_the_wrong_chapter(
        self, plan: DiscPlan, jump: Destination
    ) -> None:
        self.only(retargeted(plan, PAGE_2, "Chapitre 4 · 3:00", jump), CHECKS[7])

    def test_a_chapter_button_of_the_first_page_that_aims_at_the_wrong_chapter(
        self, plan: DiscPlan
    ) -> None:
        self.only(
            retargeted(plan, PAGE_1, "Chapitre 2 · 1:00", Destination.to_chapter(1, 1)), CHECKS[7]
        )

    def test_the_first_chapter_that_starts_the_bonus_at_the_same_time(self, plan: DiscPlan) -> None:
        # chapter 1 of the bonus starts at 0 s, like chapter 1 of the movie: only the title tells
        self.only(
            retargeted(plan, PAGE_1, "Chapitre 1 · 0:00", Destination.to_chapter(2, 1)), CHECKS[7]
        )

    def test_retour_of_the_second_page_that_leads_to_the_first(self, plan: DiscPlan) -> None:
        self.only(retargeted(plan, PAGE_2, "Retour", MENU["one"]), CHECKS[8])

    def test_the_chapters_button_that_leads_to_the_second_page(self, plan: DiscPlan) -> None:
        self.only(retargeted(plan, MAIN, "Chapitres", MENU["two"]), CHECKS[4])

    def test_the_chapters_button_that_still_leads_to_nowhere(self, plan: DiscPlan) -> None:
        self.only(retargeted(plan, MAIN, "Chapitres", None), CHECKS[4])

    def test_the_end_of_the_bonus_that_leads_to_the_main_menu(self, plan: DiscPlan) -> None:
        self.only(with_end(plan, 1, MENU["main"]), CHECKS[10])

    def test_the_end_of_the_bonus_that_leads_to_the_second_page(self, plan: DiscPlan) -> None:
        self.only(with_end(plan, 1, MENU["two"]), CHECKS[10])

    def test_the_bonus_button_that_shows_the_first_page_instead_of_starting_the_bonus(
        self, plan: DiscPlan
    ) -> None:
        # the page that the end of the bonus should show is shown, but nothing was ended
        self.only(retargeted(plan, MAIN, "Bonus", MENU["one"]), CHECKS[10])

    def test_the_top_menu_key_that_shows_a_page(self, plan: DiscPlan) -> None:
        self.only(replace(plan, top_menu=MENU["one"]), CHECKS[9])

    def test_a_page_that_opens_on_another_button(self, plan: DiscPlan) -> None:
        self.only(with_default(plan, PAGE_1, "Retour"), CHECKS[1])

    def test_a_page_with_music(self, plan: DiscPlan) -> None:
        self.only(with_music(plan, PAGE_2), CHECKS[3])

    def test_a_button_that_no_arrow_reaches(self, plan: DiscPlan) -> None:
        self.only(unlinked(plan, PAGE_1, "Suivant"), CHECKS[2])

    def test_a_button_that_no_arrow_reaches_on_the_second_page(self, plan: DiscPlan) -> None:
        self.only(unlinked(plan, PAGE_2, "Chapitre 4 · 3:00"), CHECKS[2])


class TestTheOrderOfTheButtonsOfAPage:
    def test_is_not_what_the_sheet_says_and_changes_no_verdict(self, plan: DiscPlan) -> None:
        menus = tuple(
            replace(menu, buttons=tuple(reversed(menu.buttons)))
            if place in (PAGE_1, PAGE_2)
            else menu
            for place, menu in enumerate(plan.menus)
        )
        verdicts = pages.judge_plan(replace(plan, menus=menus), q.FULL)
        assert len(verdicts) == len(CHECKS)
        assert [verdict.ok for verdict in verdicts] == [True] * len(CHECKS)


class TestAPlanWithoutTheButtonsOfTheSheetFailsTheStructureAlone:
    @pytest.mark.parametrize(
        ("place", "label"),
        [
            (PAGE_1, "Suivant"),
            (PAGE_1, "Retour"),
            (PAGE_1, "Chapitre 2 · 1:00"),
            (PAGE_2, "Précédent"),
            (PAGE_2, "Retour"),
            (PAGE_2, "Chapitre 3 · 2:00"),
        ],
    )
    def test_a_missing_button(self, plan: DiscPlan, place: int, label: str) -> None:
        verdicts = pages.judge_plan(unlinked(plan, place, label, remove=True), q.FULL)
        assert len(verdicts) == 1 and not verdicts[0].ok  # nothing is played on such a page
        assert verdicts[0].name.startswith(CHECKS[0])
        assert label not in verdicts[0].detail.split(" | ")[place - 1]

    def test_a_button_that_the_sheet_does_not_have(self, plan: DiscPlan) -> None:
        page = plan.menus[PAGE_1]
        extra = replace(page.buttons[-1], id="extra", label="Précédent")
        menus = list(plan.menus)
        menus[PAGE_1] = replace(page, buttons=(*page.buttons, extra))
        verdicts = pages.judge_plan(replace(plan, menus=tuple(menus)), q.FULL)
        assert len(verdicts) == 1 and not verdicts[0].ok

    def test_a_label_that_is_not_the_one_of_the_sheet(self, plan: DiscPlan) -> None:
        page = plan.menus[PAGE_1]
        buttons = tuple(
            replace(button, label="Next") if button.label == "Suivant" else button
            for button in page.buttons
        )
        menus = list(plan.menus)
        menus[PAGE_1] = replace(page, buttons=buttons)
        verdicts = pages.judge_plan(replace(plan, menus=tuple(menus)), q.FULL)
        assert len(verdicts) == 1 and not verdicts[0].ok
        assert "Next" in verdicts[0].detail


# --------------------------------------------------------------------------- #
# The written disc
# --------------------------------------------------------------------------- #
def jumps(disc: semantics.ExpectedDisc, place: int) -> dict[str, str | None]:
    return {button.label: button.jump for button in disc.menus[place].buttons}


class TestWhatTheDiscIsHeldTo:
    def test_the_jumps_are_those_of_the_sheet(self, plan: DiscPlan) -> None:
        disc = pages.expected_disc(plan, q.FULL)
        assert [menu.id for menu in disc.menus] == ["m1", "m2", "m3", "m4"]
        assert jumps(disc, 1) == {
            "Chapitre 1 · 0:00": "chapter:1:1",
            "Chapitre 2 · 1:00": "chapter:1:2",
            "Retour": "menu:m1",
            "Suivant": "menu:m3",
        }
        assert jumps(disc, 2) == {
            "Chapitre 3 · 2:00": "chapter:1:3",
            "Chapitre 4 · 3:00": "chapter:1:4",
            "Précédent": "menu:m2",
            "Retour": "menu:m1",
        }
        assert jumps(disc, 0)["Chapitres"] == "menu:m2"
        assert [title.end for title in disc.titles] == ["menu:m1", "menu:m2"]
        assert disc.top_menu == "menu:m1" and disc.first_play == "menu:m1"

    def test_each_page_opens_on_its_first_chapter(self, plan: DiscPlan) -> None:
        disc = pages.expected_disc(plan, q.FULL)
        for place, first in ((1, "Chapitre 1 · 0:00"), (2, "Chapitre 3 · 2:00")):
            menu = disc.menus[place]
            (opens,) = (button.label for button in menu.buttons if button.id == menu.default)
            assert opens == first

    def test_the_rest_is_what_the_plan_says(self, plan: DiscPlan) -> None:
        disc, base = pages.expected_disc(plan, q.FULL), expectations_from_plan(plan)
        assert disc.menus[3] == base.menus[3]  # the languages
        assert disc.video == base.video and disc.titles[0].chapters == 4
        for place in (1, 2):  # the places and the neighbors of the buttons
            assert [(b.x, b.y, b.neighbors) for b in disc.menus[place].buttons] == [
                (b.x, b.y, b.neighbors) for b in base.menus[place].buttons
            ]
        assert [b.label for b in disc.menus[0].buttons] == [b.label for b in base.menus[0].buttons]

    def test_it_is_not_made_of_the_jumps_of_the_plan(self, plan: DiscPlan) -> None:
        """The plan is wrong (Suivant leads to the main menu); the plan's own expectation says so
        and agrees with the disc written from it, while the sheet does not."""
        wrong = retargeted(plan, PAGE_1, "Suivant", MENU["main"])
        derived = {b.label: b.jump for b in expectations_from_plan(wrong).menus[1].buttons}
        assert derived["Suivant"] == "menu:m1"
        assert jumps(pages.expected_disc(wrong, q.FULL), 1)["Suivant"] == "menu:m3"

    def test_a_plan_that_has_not_the_pages_is_refused(self, tmp_path: Path) -> None:
        plain = plan_of(sources_in(tmp_path), configured=False)
        with pytest.raises(ValueError, match="has not the pages of the sheet"):
            pages.expected_disc(plain, q.FULL)


def read_of(*, movies: int = 2, menus: int = 4) -> dict[str, Any]:
    """What ``read_disc`` gives of the index of a disc, as far as the judge reads it."""
    kinds = ["movie"] * movies + ["interactive"] * menus
    return {"index": {"titles": [{"playback": kind} for kind in kinds]}}


class TestJudgeDisc:
    @pytest.fixture
    def held(self, monkeypatch: pytest.MonkeyPatch) -> list[tuple[semantics.ExpectedDisc, Any]]:
        """The calls of the semantic judge, which says that the disc does what it is held to."""
        calls: list[tuple[semantics.ExpectedDisc, Any]] = []

        def check(expected: semantics.ExpectedDisc, read: Any) -> list[semantics.Check]:
            calls.append((expected, read))
            return [semantics.Check(True, "one"), semantics.Check(True, "two")]

        monkeypatch.setattr(pages.semantics, "check_disc", check)
        return calls

    def test_the_index_and_the_disc_are_judged(
        self, plan: DiscPlan, held: list[tuple[semantics.ExpectedDisc, Any]]
    ) -> None:
        read = read_of()
        verdicts = pages.judge_disc(plan, q.FULL, read)
        assert [verdict.ok for verdict in verdicts] == [True, True]
        assert verdicts[0].name.startswith("index: 2 movies and 4 menus")
        assert (
            verdicts[0].detail
            == "6 titles: movie, movie, interactive, interactive, interactive, interactive"
        )
        assert verdicts[1].detail == "2 checks, 0 failed"
        ((expected, given),) = held
        assert expected == pages.expected_disc(plan, q.FULL) and given is read

    def test_a_disc_that_does_not_do_what_the_sheet_says_fails_with_what_it_does_wrong(
        self, plan: DiscPlan, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def check(expected: semantics.ExpectedDisc, read: Any) -> list[semantics.Check]:
            return [
                semantics.Check(True, "fine"),
                semantics.Check(False, "page 2: Suivant leads nowhere"),
                semantics.Check(False, "page 1: Retour is not there"),
            ]

        monkeypatch.setattr(pages.semantics, "check_disc", check)
        verdicts = pages.judge_disc(plan, q.FULL, read_of())
        assert [verdict.ok for verdict in verdicts] == [True, False]
        assert verdicts[1].detail == (
            "3 checks, 2 failed: page 2: Suivant leads nowhere; page 1: Retour is not there"
        )

    def test_a_disc_whose_index_has_not_the_titles_fails_the_first_verdict(
        self, plan: DiscPlan, held: list[tuple[semantics.ExpectedDisc, Any]]
    ) -> None:
        for read in (read_of(menus=3), read_of(menus=5), read_of(movies=1), read_of(movies=3)):
            verdicts = pages.judge_disc(plan, q.FULL, read)
            assert [verdict.ok for verdict in verdicts] == [False, True], read

    def test_an_index_whose_menus_are_movies_fails_it_too(
        self, plan: DiscPlan, held: list[tuple[semantics.ExpectedDisc, Any]]
    ) -> None:
        read = {"index": {"titles": [{"playback": "movie"}] * 6}}
        assert not pages.judge_disc(plan, q.FULL, read)[0].ok

    def test_the_plan_of_a_disc_made_without_the_option_fails_and_is_not_held_to_anything(
        self, tmp_path: Path, held: list[tuple[semantics.ExpectedDisc, Any]]
    ) -> None:
        plain = plan_of(sources_in(tmp_path), configured=False)
        verdicts = pages.judge_disc(plain, q.FULL, read_of(menus=3))
        assert [verdict.ok for verdict in verdicts] == [False, False]
        assert "has not the pages of the sheet" in verdicts[1].detail
        assert held == []  # the semantic judge was not asked
