"""A disc that starts by playing a title, written for real (real ffmpeg, x264 and ``bdmvkit``, the
draft preset): the intro and then the menu, or the film and then the menu.

The box "Lire au démarrage du disque" of a title, the right-click menu of the title and the ribbon
all call ``operations.set_disc_start``, which is called here on a project of two movies (an intro
and a film) and a main menu that plays either. The disc written from it is read back by the
independent judges of ``bdstyler.diagnostics``, which share no code with the writer: where
"First Playback" leads, where the end of each movie leads and where the Top Menu key leads, and
nothing else of the disc fails.

This does not prove that a player starts the disc this way: nothing here has been tried on one.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication

from bdstyler.bdmv import WriteOptions, compile_project
from bdstyler.bdmv.bdmvkit_writer import BdmvkitWriter
from bdstyler.diagnostics import bdparse, semantics
from bdstyler.diagnostics.expectations import expectations_from_plan
from bdstyler.encoders.ffprobe import probe_media
from bdstyler.gui import operations as ops
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.menu_raster import render_menu_assets
from bdstyler.models import Action, ActionKind, Button, Navigation, Project, Rect, Title

from .interlace_support import Written

pytest.importorskip("bdmvkit")
pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("real_tools")]

#: The numbers of the titles of the index of a disc: the movies come first, then the menus.
INTRO, FILM, MENU = 1, 2, 3


def make_source(path: Path, seconds: int, tone: int) -> Path:
    """A small real movie of ``seconds``: 640×360, one sound track, coded by x264."""
    ffmpeg = shutil.which("ffmpeg")
    assert ffmpeg is not None
    command = [
        ffmpeg, "-hide_banner", "-nostdin", "-v", "error", "-y",
        "-f", "lavfi", "-i", f"testsrc2=size=640x360:rate=24000/1001:duration={seconds}",
        "-f", "lavfi", "-i", f"sine=frequency={tone}:sample_rate=48000:duration={seconds}",
        "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", str(path),
    ]  # fmt: skip
    subprocess.run(command, check=True, timeout=120)
    return path


def button(identifier: str, label: str, top: int, title: Title) -> Button:
    return Button(
        id=identifier,
        label=label,
        rect=Rect(160, top, 480, 90),
        actions=[Action(kind=ActionKind.JUMP_TITLE, title_id=title.id)],
    )


def written_starting_with(root: Path, sources: tuple[Path, Path], number: int) -> Written:
    """A disc of an intro, a film and a main menu that plays either, whose start is the title
    ``number`` (1: the intro, 2: the film) as the box of that title makes it: its plan and its
    folder.
    """
    project = Project.new("Lancement")
    for name, path in zip(("Intro", "Film"), sources, strict=True):
        project.add_title(Title(name=name, source_path=path, media=probe_media(path)))
    intro, film = project.titles
    play, again = button("play", "Lire le film", 300, film), button("intro", "Revoir", 420, intro)
    play.navigation, again.navigation = Navigation(down="intro"), Navigation(up="play")
    project.menus[0].elements.extend([play, again])
    ops.set_disc_start(ProjectDocument(project), project.titles[number - 1].id, True)

    plan = compile_project(project)
    render_menu_assets(project, plan, root / "images")
    disc = root / "disc"
    BdmvkitWriter().write(plan, root / "images", disc, options=WriteOptions(draft=True))
    return Written(plan, disc)


def judged(written: Written) -> list[str]:
    """What the independent judges check on the disc, none of which fails."""
    checks = semantics.check_disc(
        expectations_from_plan(written.plan), bdparse.read_disc(written.disc)
    )
    assert semantics.failures(checks) == []
    return [check.text for check in checks]


@pytest.fixture(scope="module")
def sources(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, Path]:
    root = tmp_path_factory.mktemp("first-play-sources")
    return make_source(root / "intro.mkv", 2, 330), make_source(root / "film.mkv", 3, 440)


@pytest.fixture(scope="module")
def intro_first(
    tmp_path_factory: pytest.TempPathFactory, sources: tuple[Path, Path], qapp: QApplication
) -> Written:
    return written_starting_with(tmp_path_factory.mktemp("intro-first"), sources, INTRO)


@pytest.fixture(scope="module")
def film_first(
    tmp_path_factory: pytest.TempPathFactory, sources: tuple[Path, Path], qapp: QApplication
) -> Written:
    return written_starting_with(tmp_path_factory.mktemp("film-first"), sources, FILM)


class TestADiscThatStartsWithATitle:
    def test_the_intro_plays_first_and_the_menu_follows(self, intro_first: Written) -> None:
        texts = judged(intro_first)
        assert f"First Playback: -> title {INTRO} (expected {INTRO})" in texts
        assert f"title {INTRO}: end: -> title {MENU} (expected {MENU})" in texts
        assert f"title {FILM}: end: -> title {MENU} (expected {MENU})" in texts
        assert f"Top Menu: -> title {MENU} (expected {MENU})" in texts

    def test_the_film_plays_first_and_the_menu_follows(self, film_first: Written) -> None:
        texts = judged(film_first)
        assert f"First Playback: -> title {FILM} (expected {FILM})" in texts
        assert f"title {FILM}: end: -> title {MENU} (expected {MENU})" in texts
        assert f"title {INTRO}: end: -> title {MENU} (expected {MENU})" in texts
        assert f"Top Menu: -> title {MENU} (expected {MENU})" in texts
