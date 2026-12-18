"""What the disc plays first: the title or the menu that starts it, and what replaces the start of
a title or a menu that is removed.

What the start does on a disc: ``tests/integration/test_first_play.py``; the commands and the
panels that use it: ``tests/gui``.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

import bdstyler
from bdstyler.core.disc_start import (
    main_menu_start,
    menu_starts_disc,
    start_after_menu_removal,
    start_after_title_removal,
    starts_disc,
    title_start,
)
from bdstyler.models import Action, ActionKind, Project


class TestTheStarts:
    def test_the_usual_start_is_the_main_menu_whichever_it_is(self) -> None:
        start = main_menu_start()
        assert (start.kind, start.menu_id, start.title_id) == (ActionKind.JUMP_MENU, None, None)
        assert start == Project.new("Démo").first_play

    def test_each_one_is_a_new_action(self) -> None:
        start = main_menu_start()
        start.kind = ActionKind.NONE  # what one project does to its start is its own
        assert main_menu_start().kind is ActionKind.JUMP_MENU
        assert title_start("t") is not title_start("t")

    def test_a_title_is_played_from_its_beginning(self) -> None:
        assert title_start("film") == Action(kind=ActionKind.JUMP_TITLE, title_id="film")


class TestTheTitleThatStartsTheDisc:
    def test_none_does_while_the_disc_starts_on_its_menu(self, sample_project: Project) -> None:
        assert [starts_disc(sample_project, title.id) for title in sample_project.titles] == [
            False,
            False,
        ]

    def test_the_title_played_does_and_the_others_do_not(self, sample_project: Project) -> None:
        film, bonus = sample_project.titles
        sample_project.first_play = title_start(film.id)
        assert starts_disc(sample_project, film.id)
        assert not starts_disc(sample_project, bonus.id)

    def test_a_start_from_a_chapter_counts_for_its_title(self, sample_project: Project) -> None:
        film, bonus = sample_project.titles
        sample_project.first_play = Action(
            kind=ActionKind.PLAY_CHAPTER, title_id=film.id, chapter_number=2
        )
        assert starts_disc(sample_project, film.id)
        assert not starts_disc(sample_project, bonus.id)

    @pytest.mark.parametrize(
        "kind",
        [ActionKind.NONE, ActionKind.JUMP_MENU, ActionKind.SET_AUDIO, ActionKind.SET_SUBTITLE],
    )
    def test_a_start_that_plays_no_title_is_not_theirs_whatever_it_carries(
        self, sample_project: Project, kind: ActionKind
    ) -> None:
        film = sample_project.titles[0]
        sample_project.first_play = Action(kind=kind, title_id=film.id, stream_number=1)
        assert not starts_disc(sample_project, film.id)


class TestTheMenuThatStartsTheDisc:
    def test_none_does_while_the_disc_starts_on_its_main_menu(
        self, sample_project: Project
    ) -> None:
        assert [menu_starts_disc(sample_project, menu.id) for menu in sample_project.menus] == [
            False,
            False,
        ]

    def test_a_menu_that_is_not_the_main_one_does_when_the_disc_starts_on_it(
        self, sample_project: Project
    ) -> None:
        main, chapters = sample_project.menus
        sample_project.first_play = Action(kind=ActionKind.JUMP_MENU, menu_id=chapters.id)
        assert menu_starts_disc(sample_project, chapters.id)
        assert not menu_starts_disc(sample_project, main.id)

    def test_the_main_menu_never_does_even_when_the_start_names_it(
        self, sample_project: Project
    ) -> None:
        main = sample_project.menus[0]
        sample_project.first_play = Action(kind=ActionKind.JUMP_MENU, menu_id=main.id)
        assert not menu_starts_disc(sample_project, main.id)

    def test_a_start_that_names_a_menu_that_stopped_being_the_main_one_does(
        self, sample_project: Project
    ) -> None:
        main, chapters = sample_project.menus
        sample_project.first_play = Action(kind=ActionKind.JUMP_MENU, menu_id=main.id)
        sample_project.top_menu_id = chapters.id
        assert menu_starts_disc(sample_project, main.id)
        assert not menu_starts_disc(sample_project, chapters.id)

    def test_a_title_start_is_not_a_menu_start(self, sample_project: Project) -> None:
        sample_project.first_play = title_start(sample_project.titles[0].id)
        assert not any(menu_starts_disc(sample_project, menu.id) for menu in sample_project.menus)


class TestWhatReplacesTheStartOfARemovedTitle:
    def test_the_main_menu_replaces_the_title_that_started_the_disc(
        self, sample_project: Project
    ) -> None:
        film = sample_project.titles[0]
        sample_project.first_play = title_start(film.id)
        assert start_after_title_removal(sample_project, film.id) == main_menu_start()

    def test_the_main_menu_replaces_a_chapter_that_started_the_disc(
        self, sample_project: Project
    ) -> None:
        film = sample_project.titles[0]
        sample_project.first_play = Action(
            kind=ActionKind.PLAY_CHAPTER, title_id=film.id, chapter_number=2
        )
        assert start_after_title_removal(sample_project, film.id) == main_menu_start()

    def test_the_start_of_another_title_stays(self, sample_project: Project) -> None:
        film, bonus = sample_project.titles
        sample_project.first_play = title_start(film.id)
        assert start_after_title_removal(sample_project, bonus.id) is None

    def test_the_usual_start_stays(self, sample_project: Project) -> None:
        assert start_after_title_removal(sample_project, sample_project.titles[0].id) is None


class TestWhatReplacesTheStartOfARemovedMenu:
    def test_the_main_menu_replaces_the_menu_that_started_the_disc(
        self, sample_project: Project
    ) -> None:
        chapters = sample_project.menus[1]
        sample_project.first_play = Action(kind=ActionKind.JUMP_MENU, menu_id=chapters.id)
        assert start_after_menu_removal(sample_project, chapters.id) == main_menu_start()

    def test_the_usual_start_replaces_a_main_menu_that_the_start_names(
        self, sample_project: Project
    ) -> None:
        # the start follows the main menu that takes its place, instead of naming one that is gone
        main = sample_project.menus[0]
        sample_project.first_play = Action(kind=ActionKind.JUMP_MENU, menu_id=main.id)
        replacement = start_after_menu_removal(sample_project, main.id)
        assert replacement == main_menu_start()
        assert replacement is not None and replacement.menu_id is None

    def test_the_start_on_another_menu_stays(self, sample_project: Project) -> None:
        main, chapters = sample_project.menus
        sample_project.first_play = Action(kind=ActionKind.JUMP_MENU, menu_id=chapters.id)
        assert start_after_menu_removal(sample_project, main.id) is None

    def test_the_usual_start_stays_even_when_the_main_menu_goes(
        self, sample_project: Project
    ) -> None:
        assert start_after_menu_removal(sample_project, sample_project.menus[0].id) is None

    def test_a_title_start_stays(self, sample_project: Project) -> None:
        sample_project.first_play = title_start(sample_project.titles[0].id)
        assert start_after_menu_removal(sample_project, sample_project.menus[1].id) is None


def test_the_module_needs_no_qt() -> None:
    """The Android editor imports ``core/disc_start.py`` and bundles ``core/`` without Qt."""
    source = Path(bdstyler.__file__).resolve().parents[1]  # the folder of the package under test
    code = (
        "import sys, bdstyler.core.disc_start;"
        "assert not any(name.startswith(('PySide6', 'shiboken6')) for name in sys.modules)"
    )
    environment = {**os.environ, "PYTHONPATH": str(source)}
    done = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, env=environment
    )
    assert done.returncode == 0, done.stderr
