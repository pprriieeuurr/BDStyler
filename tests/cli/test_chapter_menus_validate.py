"""``validate`` says when the chapter menu of a title is out of date with its chapters (issue 16,
since 2.2.0): a warning, which does not stop the compilation.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest

from bdstyler import cli
from bdstyler.core.chapter_menus import chapter_pages
from bdstyler.core.project_io import load_project, save_project
from bdstyler.models import Chapter

from .disc_support import Writer, warnings_of

STALE = "menu.chapters_stale"


def with_pages(path: Path) -> None:
    """The project of the file, with the chapters of its film made into pages."""
    project = load_project(path)
    film = project.titles[0]
    film.chapters += [Chapter(time_ms=1_200_000), Chapter(time_ms=1_800_000)]
    for page in chapter_pages(project, film.id):
        project.add_menu(page)
    save_project(project, path)


def chapter_added(path: Path) -> None:
    project = load_project(path)
    project.titles[0].chapters.append(Chapter(time_ms=2_400_000))
    save_project(project, path)


class TestValidate:
    def test_pages_that_match_the_chapters_say_nothing(
        self,
        writer: Writer,
        project_file: Path,
        run_cli: Callable[..., int],
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        with_pages(project_file)
        assert not [w for w in warnings_of(project_file, run_cli, capsys) if "chapitres" in w]

    def test_a_chapter_that_came_after_the_pages_is_a_warning_and_not_a_problem(
        self,
        writer: Writer,
        project_file: Path,
        run_cli: Callable[..., int],
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        with_pages(project_file)
        chapter_added(project_file)
        assert run_cli("validate", project_file) == cli.SUCCESS
        lines = capsys.readouterr().out.splitlines()
        (warning,) = [line for line in lines if "ont changé" in line]
        assert "Page 1 — Film" in warning and "« Film »" in warning
        assert "1 chapitre sans bouton" in warning
        assert "Mettre à jour le menu de chapitres." in warning
        assert lines[-1] == "Le projet peut être compilé."

    def test_the_warning_is_in_the_report_in_json_and_in_english_too(
        self,
        writer: Writer,
        project_file: Path,
        run_cli: Callable[..., int],
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        with_pages(project_file)
        chapter_added(project_file)
        found = [w for w in warnings_of(project_file, run_cli, capsys) if "ont changé" in w]
        assert len(found) == 1
        assert run_cli("validate", project_file, "--json", language="en") == cli.SUCCESS
        assert "Update the chapter menu." in capsys.readouterr().out

    def test_a_project_without_pages_says_nothing(
        self,
        writer: Writer,
        project_file: Path,
        run_cli: Callable[..., int],
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        chapter_added(project_file)
        assert not [w for w in warnings_of(project_file, run_cli, capsys) if "ont changé" in w]
