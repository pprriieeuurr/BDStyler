"""The qualification disc made with ``--chapter-menus``, really made and read back.

Two groups. The first is quick: the whole script refuses the option together with another before it
makes anything. The second is slow (``--run-slow``): the whole tool run in its short version,
**without** ``--draft`` (the draft encoding is not High 4.1): the plan of the disc is played with
the player of the application, the disc that was written is read back by the code of
``bdstyler.diagnostics`` (which shares nothing with the writer) and held to what the sheet says,
everything passes, and with the pages taken off the disc, which must fail (a judge that cannot fail
proves nothing), in two ways: the project asked without its pages, and the pages made with a
button that leads to the wrong page, which the judge that is derived from the plan cannot see and
the one that is written out can.

Nothing here says what a player does with a menu of several pages: none was tried
(``docs/QUALIFICATION.md``, checklist U).
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from bdstyler.core.project_io import load_project

from .audio_keep_support import ffmpeg_with
from .qualification_tools_support import TOOLS, make

pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("real_tools")]


def slow(test: Callable[..., Any]) -> Callable[..., Any]:
    """The tests that run the whole tool: slow, and in need of more of ffmpeg than the others."""
    return pytest.mark.slow(pytest.mark.usefixtures("_tool_ffmpeg")(test))


@pytest.fixture(scope="module")
def _tool_ffmpeg() -> None:
    """The whole tool makes clips with x264, burns text in them and makes AC-3 sound."""
    ffmpeg_with("libx264")
    ffmpeg_with("ac3")
    ffmpeg_with("drawtext", kind="filter")


def lines_of(output: str, mark: str) -> list[str]:
    """The lines of the tool's output that begin with ``mark`` (✓ or ✗), without it."""
    return [line.strip()[1:].strip() for line in output.splitlines() if line.strip()[:1] == mark]


# --------------------------------------------------------------------------- #
# Refused before anything is made
# --------------------------------------------------------------------------- #
class TestTheWholeScriptRefusesTheOthers:
    @pytest.mark.parametrize("other", ["--thumbnails", "--image-buttons", "--loudness"])
    def test_the_option_with_another_one_makes_nothing_and_says_why(
        self, tmp_path: Path, other: str
    ) -> None:
        out = tmp_path / "refuse"
        done = make(out, "--chapter-menus", other, timeout=300)
        assert done.returncode == 2, done.stdout[-2000:] + done.stderr[-2000:]
        assert f"--chapter-menus does not go with {other}:" in done.stderr
        assert "must be tried alone" in done.stderr
        assert not out.exists()


# --------------------------------------------------------------------------- #
# The whole tool
# --------------------------------------------------------------------------- #
#: The checks that the disc adds, by the first words of their names, in the tool's order.
PLAYED = (
    "menus: 2 pages, 2 chapters on each with 'Précédent', 'Retour' and 'Suivant'",
    "pages: each opens with its first chapter selected",
    "pages: the arrows reach every button from the one that the page opens on",
    "pages: no music",
    "main menu: 'Chapitres' shows the first page",
    "pages: 'Suivant' shows the page after",
    "pages: 'Précédent' shows the page before",
    "pages: each chapter button starts the movie at its time, on every page",
    "pages: 'Retour' shows the main menu, on every page",
    "pages: the Top Menu key shows the main menu",
    "the end of the bonus shows the first page",
)
#: What the structure check says of a plan that has not the pages, instead of the first of these.
NO_PAGES = "menus: the main menu, 2 pages of the chapter menu and the language tests (4 in all)"
#: And of the disc that cannot be held to the sheet, which has not its pages.
NOT_HELD = "pages: the disc is held to the sheet"
READ_BACK = "the written disc is read back — 6 streams"
INDEX = "index: 2 movies and 4 menus"
WRITTEN = "pages: the written disc does what the sheet says (buttons, places, neighbors, jumps)"
(STRUCTURE, DEFAULT, ARROWS, SILENT, FIRST, NEXT, PREVIOUS, CHAPTERS, BACK, TOP, BONUS) = PLAYED


@slow
def test_the_quick_disc_with_chapter_menus_is_built_checked_and_documented(
    tmp_path: Path,
) -> None:
    out = tmp_path / "essai-chapitres"
    done = make(out, "--chapter-menus")  # not --draft: the draft encoding is not High 4.1
    assert done.returncode == 0, done.stdout[-3000:] + done.stderr[-2000:]
    assert "RESULT: all passed" in done.stdout
    assert lines_of(done.stdout, "✗") == []
    passed = lines_of(done.stdout, "✓")
    for wanted in (*PLAYED, READ_BACK, INDEX, WRITTEN):
        assert any(line.startswith(wanted) for line in passed), wanted
    written = next(line for line in passed if line.startswith(WRITTEN))
    assert written.endswith("checks, 0 failed")
    assert int(re.search(r"— (\d+) checks", written).group(1)) > 200  # type: ignore[union-attr]
    for usual in (  # the checks of every disc still pass, A to F's software side included
        "the disc does what the plan asks (independent judge)",
        "menus: palette of the buttons, entry 255 left alone (independent judge)",
        "00001.m2ts: H.264 High 4.1 video, 1920×1080",
    ):
        assert any(line.startswith(usual) for line in passed), usual
    sheet = (out / "fiche-de-test.md").read_text(encoding="utf-8")
    assert "✗" not in sheet.split("## Player")[0]  # no software check failed
    assert "### U. Chapter menus of two pages" in sheet
    assert "Not tried on a player yet" in sheet
    for other in "GHIJKLMNOPQST":
        assert f"### {other}. " not in sheet
    assert "`--chapter-menus`, since 2.2.0, not tried on a player yet" in sheet
    rows = [line.split(" | ")[0] for line in sheet.splitlines() if re.match(r"\| U\d ", line)]
    assert rows == [f"| U{k}" for k in range(1, 8)]
    assert not (out / "BDSTYLER_ESSAI.iso").exists()
    streams = sorted(path.name for path in (out / "BDSTYLER_ESSAI" / "BDMV" / "STREAM").iterdir())
    assert streams == [f"{n:05d}.m2ts" for n in range(1, 7)]  # 2 movies and 4 menus
    project = load_project(out / "essai.bdstyler")  # the project that was compiled
    assert [menu.name for menu in project.menus] == [
        "Menu principal",
        "Page 1 — Film d'essai",
        "Page 2 — Film d'essai",
        "Langues (essais)",
    ]
    assert [c.name for c in project.titles[0].sorted_chapters()] == [
        "Chapitre 1 · 0:00",
        "Chapitre 2 · 0:10",
        "Chapitre 3 · 0:20",
        "Chapitre 4 · 0:30",
    ]


SCRIPT = """
import sys
import make_qualification_disc as tool

{patch}
sys.exit(tool.main(["--quick", "--chapter-menus", "--no-iso", "--out", sys.argv[1]]))
"""
#: A disc made without the option: the project is not given its pages.
WITHOUT_THE_PAGES = """
tool.chapters_tool.configure = lambda project: None  # the tool asks, nothing is done
"""
#: A disc whose first page has a "Suivant" that leads to the main menu: the project is given its
#: pages, one of them wrong, and the plan, the compilation and the disc all agree on it.
WITH_A_WRONG_BUTTON = """
configure = tool.chapters_tool.configure


def careless(project):
    configure(project)
    (button,) = (b for b in project.menus[1].buttons() if b.label == "Suivant")
    button.actions[0].menu_id = None  # the main menu of the project


tool.chapters_tool.configure = careless
"""


def without(out: Path, patch: str) -> subprocess.CompletedProcess[str]:
    """The tool run in a process of its own, with ``patch`` applied to its module first; the
    ``PYTHONPATH`` of this process stays after ``tools/``, so that the package is the one that
    this run tests."""
    path = os.pathsep.join(filter(None, [str(TOOLS), os.environ.get("PYTHONPATH")]))
    return subprocess.run(
        [sys.executable, "-c", SCRIPT.format(patch=patch), str(out)],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=1800,
        check=False, env={**os.environ, "PYTHONPATH": path},
    )  # fmt: skip


@slow
def test_the_same_disc_made_without_its_pages_fails_the_checks_of_them(tmp_path: Path) -> None:
    """The proof that the checks can fail: the project of the tool is not given its pages, as a
    disc made without the option would not be, and the tool checks it for them all the same."""
    out = tmp_path / "essai-sans"
    done = without(out, WITHOUT_THE_PAGES)
    assert done.returncode == 1, done.stdout[-3000:] + done.stderr[-2000:]
    bad = lines_of(done.stdout, "✗")
    assert len(bad) == 3, bad
    for wanted in (NO_PAGES, INDEX, NOT_HELD):
        assert any(line.startswith(wanted) for line in bad), wanted
    assert "3 menus: 'Menu principal', 'Chapitres', 'Langues (essais)'" in "".join(bad)
    passed = lines_of(done.stdout, "✓")
    for wanted in (  # it is a disc that works: of two movies and three menus
        "the written disc is read back — 5 streams",
        "the disc does what the plan asks (independent judge)",
    ):
        assert any(line.startswith(wanted) for line in passed), wanted
    assert "RESULT: 3 check(s) failed" in done.stdout
    sheet = (out / "fiche-de-test.md").read_text(encoding="utf-8")
    assert sheet.count("✗") >= 3


@slow
def test_a_page_with_a_button_that_leads_to_the_wrong_page_fails_what_the_plan_cannot_see(
    tmp_path: Path,
) -> None:
    """The judge that is derived from the plan agrees with a disc that does what its plan says,
    wrong or not; the plan played with the player of the application and the disc held to the sheet
    do not."""
    done = without(tmp_path / "essai-faux", WITH_A_WRONG_BUTTON)
    assert done.returncode == 1, done.stdout[-3000:] + done.stderr[-2000:]
    bad = lines_of(done.stdout, "✗")
    assert len(bad) == 2, bad
    for wanted in (NEXT, WRITTEN):
        assert any(line.startswith(wanted) for line in bad), wanted
    assert any("0 of 1 pages lead to the page after" in line for line in bad)
    assert any("1 failed" in line for line in bad)
    passed = lines_of(done.stdout, "✓")
    for wanted in (
        STRUCTURE,
        FIRST,
        PREVIOUS,
        CHAPTERS,
        BACK,
        TOP,
        BONUS,
        "the disc does what the plan asks (independent judge)",  # the plan's own judge agrees
    ):
        assert any(line.startswith(wanted) for line in passed), wanted
