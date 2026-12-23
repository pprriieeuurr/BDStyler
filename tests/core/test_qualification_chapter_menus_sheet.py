"""The sheet that the main script writes for ``--chapter-menus``, and checklist U of
``docs/QUALIFICATION.md`` with the documents that name the disc.

The options and the tool are in ``test_qualification_chapter_menus_tool.py``, the project and the
judge in ``test_qualification_chapter_menus.py`` and ``test_qualification_chapter_menus_judge.py``;
what needs ffmpeg is in ``tests/integration/test_qualification_chapters.py``. What a player makes of
a menu of several pages is only said as a sentence ("Not tried on a player yet"): nothing of it was
tried.
"""

from __future__ import annotations

import ast
import re
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path
from types import ModuleType

import pytest

from bdstyler.core import qualification as q
from bdstyler.core import qualification_chapter_menus as pages

from .qualification_support import load_tool

ROOT = Path(__file__).resolve().parents[2]
GRID = ROOT / "docs" / "QUALIFICATION.md"
TOOLS = ROOT / "tools"


@pytest.fixture
def main(monkeypatch: pytest.MonkeyPatch) -> Iterator[ModuleType]:
    pytest.importorskip("PySide6.QtGui")
    yield from load_tool(monkeypatch, "make_qualification_disc.py")


def sheet_of(
    main: ModuleType, folder: Path, monkeypatch: pytest.MonkeyPatch, **options: bool
) -> str:
    monkeypatch.setattr(main, "run", lambda command, **kw: "ffmpeg version test\n")
    monkeypatch.setattr(main, "tool", lambda name: name)
    return main.write_sheet(
        folder,
        None,
        [main.Check("a check", True, "ok")],
        q.QUICK,
        draft=False,
        elapsed=3.0,
        made=datetime(2026, 12, 17, 10, 0),
        stamp="marque",
        **options,
    ).read_text(encoding="utf-8")


# --------------------------------------------------------------------------- #
# The sheet, in the main script
# --------------------------------------------------------------------------- #
class TestTheMainScript:
    def test_the_sheet_of_the_disc_has_its_banner_and_checklist_u_after_the_grid(
        self, main: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        text = sheet_of(main, tmp_path, monkeypatch, chapter_menus=True)
        assert "**Chapter menus** (`--chapter-menus`, since 2.2.0" in text
        assert "not tried on a player yet" in text.split("## Software checks")[0]
        assert "### U. Chapter menus of two pages" in text
        for other in "GHIJKLMNOPQST":
            assert f"### {other}. " not in text
        assert text.index("## Test checklist") < text.index("### U. ")
        rows = [line.split(" | ")[0] for line in text.splitlines() if re.match(r"\| U\d ", line)]
        assert rows == [f"| U{k}" for k in range(1, 8)]

    def test_the_usual_sheet_and_the_other_variants_have_none_of_it(
        self, main: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        text = sheet_of(main, tmp_path, monkeypatch)
        assert "### U. " not in text and "--chapter-menus" not in text.split("## Player")[0]
        for number, option in enumerate(("thumbnails", "image_buttons", "subtitle_formats")):
            other = tmp_path / f"other{number}"
            other.mkdir()
            text = sheet_of(main, other, monkeypatch, **{option: True})
            assert "### U. " not in text and "Chapter menus" not in text, option

    def test_the_option_is_a_parameter_of_the_sheet_and_comes_after_the_frames(self) -> None:
        tree = ast.parse((TOOLS / "make_qualification_disc.py").read_text(encoding="utf-8"))
        (function,) = (
            node
            for node in ast.walk(tree)
            if isinstance(node, ast.FunctionDef) and node.name == "write_sheet"
        )
        options = function.args.kwonlyargs  # the options come after the ``*`` of the signature
        assert [argument.arg for argument in options][-2:] == ["thumbnails", "chapter_menus"]
        defaults = {
            argument.arg: ast.unparse(default) if default else None
            for argument, default in zip(options, function.args.kw_defaults, strict=True)
        }
        assert defaults["chapter_menus"] == "False"

    def test_the_docstring_of_the_main_script_lists_the_option_and_what_it_does_not_go_with(
        self,
    ) -> None:
        tree = ast.parse((TOOLS / "make_qualification_disc.py").read_text(encoding="utf-8"))
        text = " ".join((ast.get_docstring(tree) or "").split())
        assert "--image-buttons | --thumbnails | --chapter-menus]" in text  # the usage line
        paragraph = text.split("``--chapter-menus``:")[1].split("Return code")[0]
        for wanted in (
            'the "Chapitres" menu is made by the generator',
            "two pages of two chapter buttons",
            '"Retour", "Suivant" and "Précédent"',
            "since 2.2.0, not tried on a player yet",
            "``qualification_chapters.py``",
            "checklist U",
            "alone too",
        ):
            assert wanted in paragraph, wanted

    def test_the_pages_are_made_after_the_project_and_before_it_is_saved(self) -> None:
        """The main script calls ``chapters_tool.configure`` on the project that ``build_project``
        made, and the project that is saved, compiled and judged is the one that has the pages; the
        checks are made only for the disc that asked for them, with the plan of its compilation,
        the folder that was written and the spec."""
        tree = ast.parse((TOOLS / "make_qualification_disc.py").read_text(encoding="utf-8"))
        (function,) = (
            node
            for node in ast.walk(tree)
            if isinstance(node, ast.FunctionDef) and node.name == "main"
        )
        calls = {
            ast.unparse(node.func): node
            for node in ast.walk(function)
            if isinstance(node, ast.Call)
        }
        lines = {name: call.lineno for name, call in calls.items()}
        assert lines["q.build_project"] < lines["chapters_tool.configure"] < lines["save_project"]
        assert lines["chapters_tool.configure"] < lines["prepare"]
        asked = [
            [ast.unparse(statement) for statement in node.body]
            for node in ast.walk(function)
            if isinstance(node, ast.If) and ast.unparse(node.test) == "chapter_menus"
        ]
        assert sorted(asked) == [
            ["chapters_tool.configure(project)"],
            ["checks += chapters_tool.checks(job.plan, disc, spec)"],
        ]
        keywords = {k.arg: ast.unparse(k.value) for k in calls["write_sheet"].keywords}
        assert keywords["chapter_menus"] == "chapter_menus"

    def test_the_media_are_those_of_the_plain_disc(self) -> None:
        """``make_media`` knows nothing of the option: the pages are made of the project, and the
        two videos are the ones that every other disc has."""
        tree = ast.parse((TOOLS / "make_qualification_disc.py").read_text(encoding="utf-8"))
        (function,) = (
            node
            for node in ast.walk(tree)
            if isinstance(node, ast.FunctionDef) and node.name == "make_media"
        )
        assert "chapters_tool" not in ast.unparse(function)
        assert "chapter_menus" not in {argument.arg for argument in function.args.args}


# --------------------------------------------------------------------------- #
# The checklist U
# --------------------------------------------------------------------------- #
def block() -> str:
    text = GRID.read_text(encoding="utf-8")
    return text[text.index("<!-- chapter-menus -->") : text.index("<!-- /chapter-menus -->")]


def intro() -> str:
    text = GRID.read_text(encoding="utf-8").split("<!-- grille -->")[0]
    return " ".join(text.split())


def rows() -> dict[str, str]:
    return {
        line.split("|")[1].strip(): " ".join(line.split())
        for line in block().splitlines()
        if re.match(r"\| U\d \|", line)
    }


class TestGrid:
    def test_the_checklist_follows_the_others_between_its_markers(self) -> None:
        text = GRID.read_text(encoding="utf-8")
        start, end = text.index("<!-- chapter-menus -->"), text.index("<!-- /chapter-menus -->")
        assert text.index("<!-- /thumbnails -->") < start < end
        assert end < text.index("## 4. After the trials")
        assert (
            "### U. Chapter menus of two pages (discs made with `--chapter-menus` only)"
            in text[start:end]
        )
        assert text.count("<!-- chapter-menus -->") == text.count("<!-- /chapter-menus -->") == 1

    def test_the_seven_rows_say_that_nothing_is_tried_on_a_player_yet(self) -> None:
        lines = [line for line in block().splitlines() if re.match(r"\| U\d \|", line)]
        assert [line.split("|")[1].strip() for line in lines] == [f"U{k}" for k in range(1, 8)]
        for line in lines:
            assert line.count("|") == 7, line  # six cells, like the other tables
            assert line.split("|")[4].strip().endswith("Not tried on a player yet"), line
            assert not line.split("|")[5].strip() and not line.split("|")[6].strip(), line
        text = " ".join(block().split())
        assert "**not tried on a player yet**" in text and "since 2.2.0" in text

    def test_the_table_has_the_header_of_the_others(self) -> None:
        header = "| No. | Do | Expected result | What it tests | OK / KO | Notes |"
        assert f"{header}\n| --- | --- | --- | --- | --- | --- |\n| U1 |" in block()

    def test_the_rows_are_the_ones_that_the_pages_are_judged_by(self) -> None:
        found = rows()
        assert "Page 1" in found["U1"] and "side by side" in found["U1"]
        assert '**No "Précédent"**' in found["U1"]
        assert '"Chapitre 1 · 0:00" and "Chapitre 2 · 1:00"' in found["U1"]
        assert "all four buttons" in found["U2"] and "at once" in found["U2"]
        assert "Page 2" in found["U3"] and '**No "Suivant"**' in found["U3"]
        assert '"Chapitre 3 · 2:00" and "Chapitre 4 · 3:00"' in found["U3"]
        assert '"Chapitre 4 · 3:00"' in found["U4"] and "about **3:00**" in found["U4"]
        assert "CHAPITRE 4 / 4" in found["U4"] and "second" in found["U4"]
        assert "Top Menu key" in found["U5"] and "main menu" in found["U5"]
        assert "always shows **page 1**" in found["U5"]
        assert '"Chapitre 2 · 1:00"' in found["U6"] and "CHAPITRE 2 / 4" in found["U6"]
        assert "free text" in found["U7"] and "overscan" in found["U7"]

    def test_the_sheet_describes_the_disc_as_the_tool_makes_it(self) -> None:
        text = " ".join(block().split())
        for wanted in (
            "**two pages**",
            '"Chapitre 1 · 0:00", "Chapitre 2 · 1:00", "Chapitre 3 · 2:00" and "Chapitre 4 · 3:00"',
            "(0:10, 0:20 and 0:30 on a disc made with `--quick`)",
            'there is **no "Précédent"** on it',
            'there is **no "Suivant"** on it',
            "leads to **page 1**, and so does the end of the bonus",
            "**no music**",
            "sections A to F apply as they are",
            "since 2.2.0",
        ):
            assert wanted in text, wanted
        for earlier in ("1.5.0", "1.4.0", "1.3.0", "2.0.0"):
            assert earlier not in text, earlier

    def test_every_label_that_the_sheet_quotes_is_a_label_of_the_judge(self) -> None:
        quoted = set(re.findall(r'"((?:Chapitre \d · \d:\d\d)|Retour|Suivant|Précédent)"', block()))
        wanted = {label for page in pages.wanted_pages(q.FULL) for label in page}
        assert quoted == wanted

    def test_the_building_paragraph_says_what_the_checks_do(self) -> None:
        text = intro()
        building = text.split("`--chapter-menus` makes")[1].split("## 2. Burning")[0]
        for wanted in (
            "since 2.2.0",
            "not tried on a player yet",
            "**two pages of two chapter buttons side by side**",
            "0:10, 0:20 and 0:30 with `--quick`",
            "the **first page**",
            'nothing leads to the second but "Suivant"',
            "the player of the application",
            "bdstyler.diagnostics",
            "core/qualification_chapter_menus.py",
            "the index lists the two movies and four menus",
            "as a test shows",
            "checklist U (§3)",
            "**not what a player shows**",
        ):
            assert wanted in building, wanted
        assert "1.5.0" not in building and "2.0.0" not in building

    def test_the_introduction_says_how_to_make_the_disc_and_how_not_to(self) -> None:
        text = intro()
        assert "qualification-chapters" in text and "without `--draft`" in text
        after = text.split("`--chapter-menus` does not go with")[1][:420]
        for other in (
            "`--copy`",
            "`--music`",
            "`--interlaced`",
            "`--fields`",
            "`--cadence`",
            "`--keep-audio`",
            "`--loudness`",
            "`--subtitle-look`",
            "`--bitmap-subtitles`",
            "`--subtitle-formats`",
            "`--image-buttons`",
            "`--thumbnails`",
            "`--video-format 720`",
        ):
            assert other in after, other

    def test_the_checklists_before_the_grid_point_at_it(self) -> None:
        text = GRID.read_text(encoding="utf-8")
        before = " ".join(text.split("<!-- grille -->")[0].split())
        assert "G to Q and S to U" in before and "G to Q, S and T" not in before
        assert "**U** the one of a disc whose chapter menu is made by the generator" in before
        assert "(`--chapter-menus`, not tried on a player yet)" in before
        assert "(`--thumbnails`, not tried on a player yet)" in before  # T is still there
        landmarks = text.split("### A. Recognition")[0]
        assert "`--chapter-menus`" in landmarks and "(section U)" in landmarks

    def test_the_part_after_the_trials_has_its_paragraph(self) -> None:
        text = GRID.read_text(encoding="utf-8")
        assert "* **U1 to U7** (`--chapter-menus` disc)" in text
        assert (
            text.index("* **S1 to S8**")
            < text.index("* **T1 to T7**")
            < text.index("* **U1 to U7**")
            < text.index("* **I1, I2**")
        )
        paragraph = " ".join(text.split("* **U1 to U7**")[1].split("* **I1, I2**")[0].split())
        for wanted in (
            "core/qualification_chapter_menus.py",
            "the jump of each button",
            "**U1** (a page that does not come up",
            "**U3** and **U5** (a jump to the wrong page",
            "**U4** and **U6**",
            "not tried on a player yet",
        ):
            assert wanted in paragraph, wanted
        for path in re.findall(r"`((?:bdmv|raster|gui|core)/[a-z_]+\.py)", paragraph):
            assert (ROOT / "src" / "bdstyler" / path).is_file(), path


class TestTheOtherDocuments:
    def test_the_architecture_names_every_file_of_the_variant(self) -> None:
        architecture = (ROOT / "docs" / "ARCHITECTURE.md").read_text(encoding="utf-8")
        assert "├─ tools/qualification_chapters.py" in architecture  # its line of the tools
        assert "qualification_chapter_menus.py ✅" in architecture  # the line of the core tree
        assert "`tests/core/test_qualification_chapter_menus.py`" in architecture
        for path in sorted(ROOT.glob("tests/**/*qualification_chapter*.py")):
            assert path.name in architecture, path.name  # every file of the variant is listed

    def test_the_guide_of_the_limits_and_the_readme_name_the_variant(self) -> None:
        guide = (ROOT / "docs" / "advanced-guide" / "10-compatibility-and-limits.md").read_text(
            encoding="utf-8"
        )
        assert "`--chapter-menus` ([QUALIFICATION.md](../QUALIFICATION.md), checklist U)" in guide
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        assert "`--chapter-menus`" in readme
