"""The qualification disc whose movie has a pop-up menu (``--popup``), really made.

Two groups. The first is quick: the options that the tool refuses, before it makes anything. The
second is slow (``--run-slow``): the whole tool run in its short version, **without** ``--draft``
(the draft encoding is not High 4.1), at 1920x1080 and at 1280x720; and the line of the sheet that
gathers what the independent judge says of the menu, shown to fail on the same disc once its
PlayLists do not name the menu any more, once the menu is on the bonus, and once the disc is not
meant to have one (a judge that cannot fail proves nothing).

Nothing here says what a player does with this disc: what the one that was tried did is in
``docs/QUALIFICATION.md``, §5 (the buttons of its chapters did nothing, which the judge had let
through: it runs their commands as that player does since).
"""

from __future__ import annotations

import copy
import re
from collections.abc import Iterator
from dataclasses import dataclass, replace
from pathlib import Path
from subprocess import CompletedProcess
from types import ModuleType
from typing import Any

import pytest

from bdstyler.bdmv.plan import DiscPlan, compile_project
from bdstyler.core import qualification as q
from bdstyler.core.project_io import load_project
from bdstyler.diagnostics import bdparse, semantics
from bdstyler.diagnostics.expectations import expectations_from_plan
from bdstyler.diagnostics.popup import MENU_CLIP, menu_clip_of

from .qualification_tools_support import loaded_tool, make, probe

pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("real_tools")]
slow = pytest.mark.slow

#: The five clips of every disc of the tool: the movie, the bonus, the three menus.
PICTURES = [f"0000{k}" for k in range(1, 6)]
#: The PlayLists that play the movie (the usual one, and a copy for each choice of tracks that the
#: menus of the disc make), and the clips of its pop-up menu, one for each.
MOVIE = ["00001", "00006", "00007", "00008", "00009", "00010"]
MENUS = ["00006", "00007", "00008", "00009", "00010", "00011"]
LINE = (
    "| pop-up menu: on the movie in each of its PlayLists, its buttons do what they say; none on"
    " the bonus (independent judge) | ✓ |"
)


@dataclass(frozen=True)
class Made:
    out: Path
    done: CompletedProcess[str]

    @property
    def disc(self) -> Path:
        return self.out / "BDSTYLER_ESSAI"

    @property
    def sheet(self) -> str:
        return (self.out / "fiche-de-test.md").read_text(encoding="utf-8")

    @property
    def plan(self) -> DiscPlan:
        """The plan of the project that the tool leaves next to the disc."""
        return compile_project(load_project(self.out / "essai.bdstyler"))


@pytest.fixture(scope="module")
def made(tmp_path_factory: pytest.TempPathFactory) -> Made:
    """The disc of ``--popup``, made once (not ``--draft``: that encoding is not High 4.1)."""
    out = tmp_path_factory.mktemp("popup") / "essai"
    return Made(out, make(out, "--popup"))


@pytest.fixture(scope="module")
def tool() -> Iterator[ModuleType]:
    """``tools/qualification_popup.py`` loaded by its path, as the script finds it."""
    yield from loaded_tool("qualification_popup.py")


def assert_passed(made: Made) -> None:
    assert made.done.returncode == 0, made.done.stdout[-3000:] + made.done.stderr[-2000:]
    assert "RESULT: all passed" in made.done.stdout
    assert "✗" not in made.sheet.split("## Player")[0]  # no software check failed
    # the plan says what it is, in the tool's own output
    assert "expérimentale" in made.done.stdout


def assert_has_the_menu(made: Made) -> None:
    """The files of the menu are where a player looks for them, and the sheet says so."""
    line = next(line for line in made.sheet.splitlines() if line.startswith(LINE[:20]))
    assert line.startswith(LINE), line
    passed, asked, where = re.findall(r"(\d+) checks out of (\d+); (.*?) \|$", line)[0]
    assert passed == asked and int(asked) > 100
    assert where == "PlayLists 00001, 00006 to 00010, their menus in clips 00006 to 00011"
    assert (
        "| the plan announces the pop-up menu of the movie, once, and leaves nothing out of it | ✓"
        " | popup.experimental (Film d'essai) |"
    ) in made.sheet
    read = bdparse.read_disc(made.disc)
    clips = {name: menu_clip_of(found) for name, found in read["playlists"].items()}
    assert [name for name, clip in clips.items() if clip is not None] == MOVIE
    assert [clip for clip in clips.values() if clip is not None] == MENUS
    kinds = {name: found["clip_info"]["application_type"] for name, found in read["clips"].items()}
    assert sorted(kinds) == PICTURES + MENUS
    assert [name for name, kind in kinds.items() if kind == MENU_CLIP] == MENUS
    # small files: the menu and nothing else, so the disc is hardly any longer
    sizes = [(made.disc / f"BDMV/STREAM/{name}.m2ts").stat().st_size for name in MENUS]
    assert max(sizes) < 1_000_000 and all(size % (32 * 192) == 0 for size in sizes)


@slow
class TestTheDisc:
    def test_it_is_built_checked_and_documented(self, made: Made) -> None:
        assert_passed(made)
        assert_has_the_menu(made)
        # the checklist of these discs, and no other optional one
        assert "### W. " in made.sheet
        for other in "GHIJKLMNOPQRSTUV":
            assert f"### {other}. " not in made.sheet, other
        assert "(`--popup`, since 2.4.0, experimental, tried on one player)" in made.sheet
        assert not (made.out / "BDSTYLER_ESSAI.iso").exists()

    def test_the_project_next_to_it_has_the_menu_on_the_movie_only(self, made: Made) -> None:
        plan = made.plan
        film, bonus = plan.titles
        assert (film.name, bonus.name) == (q.FILM_NAME, q.BONUS_NAME)
        assert film.popup is not None and bonus.popup is None
        assert [button.label for button in film.popup.buttons] == [
            "Français",
            "English",
            "Aucun",
            "Français",
            "English",
            "Deutsch",
            "1",
            "2",
            "3",
            "4",
            q.BONUS_NAME,
            "Menu principal",
            "Depuis le début",
            "Fermer",
        ]
        assert (film.popup.width, film.popup.height) == (1920, 1080)

    def test_the_line_of_the_sheet_fails_when_the_menu_is_not_what_it_should_be(
        self, made: Made, tool: ModuleType
    ) -> None:
        plan, read = made.plan, bdparse.read_disc(made.disc)

        def line(plan: DiscPlan, read: dict[str, Any]) -> Any:
            wanted = expectations_from_plan(plan)
            return tool.check_judged(semantics.check_disc(wanted, read), read)

        assert line(plan, read).ok
        # every PlayList without the sub-path that names the menu: a disc made without the option
        without = copy.deepcopy(read)
        for playlist in without["playlists"].values():
            playlist["subpaths"] = []
        nowhere = line(plan, without)
        assert not nowhere.ok and "no PlayList has a pop-up menu" in nowhere.detail
        # one of the six only
        lacking = copy.deepcopy(read)
        lacking["playlists"][MOVIE[-1]]["subpaths"] = []
        one = line(plan, lacking)
        assert not one.ok and MOVIE[-1] in one.detail.split("; ", 2)[2], one.detail
        # the menu on the bonus too
        film, bonus = plan.titles
        shared = copy.deepcopy(read)
        shared["playlists"]["00002"]["subpaths"] = read["playlists"]["00001"]["subpaths"]
        both = line(plan, shared)
        assert not both.ok and "title 2: no pop-up menu" in both.detail, both.detail
        # and a disc that was not meant to have one
        plain = replace(plan, titles=(replace(film, popup=None), bonus))
        unwanted = line(plain, read)
        assert not unwanted.ok and "title 1: no pop-up menu" in unwanted.detail, unwanted.detail


@slow
def test_the_same_disc_at_720_has_a_menu_of_its_size(tmp_path: Path) -> None:
    out = tmp_path / "essai-popup-720"
    made = Made(out, make(out, "--popup", "--video-format", "720"))
    assert_passed(made)
    assert_has_the_menu(made)
    assert "### L. " in made.sheet and "### W. " in made.sheet  # both checklists
    for other in "GHIJKMNOPQRSTUV":
        assert f"### {other}. " not in made.sheet, other
    for line in (
        "| menus: IG plane 1280×720 at 50 (ICS of each menu) | ✓ |",
        "disc: 720p at 50 declared (index.bdmv, 11 CLPI, 11 PlayLists) | ✓ |",
        "| 00005.m2ts: 1280×720 at 50 pictures a second, progressive (ffprobe) | ✓ |",
    ):
        assert line in made.sheet, line
    assert "00006.m2ts: 1280×720 at 50 pictures" not in made.sheet  # a clip without a picture
    for name in PICTURES:
        clip = made.disc / "BDMV" / "STREAM" / f"{name}.m2ts"
        assert (probe(clip, "stream=width"), probe(clip, "stream=height")) == ("1280", "720")
    popup = made.plan.titles[0].popup
    assert popup is not None and (popup.width, popup.height) == (1280, 720)
    assert "Deutsch" in [button.label for button in popup.buttons]


@pytest.mark.parametrize(
    "other",
    [
        ["--copy"],
        ["--music"],
        ["--cadence", "25"],
        ["--subtitle-look", "low"],
        ["--loudness"],
        ["--image-buttons"],
        ["--thumbnails"],
        ["--chapter-menus"],
    ],
    ids=lambda options: str(options[0]),
)
def test_the_menu_does_not_go_with_the_other_options(tmp_path: Path, other: list[str]) -> None:
    out = tmp_path / "refuse"
    done = make(out, "--popup", *other, timeout=300)
    assert done.returncode == 2
    assert f"--popup does not go with {other[0]}: " in done.stderr
    assert not out.exists()  # nothing made before the refusal
