"""The tool of ``--chapter-menus`` (``tools/qualification_chapters.py``): its option and what it
does not go with, how the main script chains it, the checks that read the written disc back and its
banner.

The project and the judges are in ``test_qualification_chapter_menus.py`` and
``test_qualification_chapter_menus_judge.py``, the sheet and the documents in
``test_qualification_chapter_menus_sheet.py``; what needs ffmpeg is in
``tests/integration/test_qualification_chapters.py``. What a player makes of a menu of several
pages is only said as a sentence ("not tried on a player yet"): nothing of it was tried.
"""

from __future__ import annotations

import argparse
import ast
import re
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from bdstyler.core import qualification as q
from bdstyler.core import qualification_chapter_menus as pages
from bdstyler.diagnostics import bdparse, semantics

from ..integration.qualification_tools_support import loaded_tool
from .qualification_chapter_menus_support import plan_of, project_of, sources_in
from .qualification_support import load_tool, normalized

ROOT = Path(__file__).resolve().parents[2]
GRID = ROOT / "docs" / "QUALIFICATION.md"
TOOLS = ROOT / "tools"
OTHERS = (
    "copy",
    "music",
    "interlaced",
    "fields",
    "keep-audio",
    "loudness",
    "bitmap-subtitles",
    "subtitle-formats",
    "image-buttons",
    "thumbnails",
)
#: Every option that the disc does not go with, as it is asked and as the sentence names it.
REFUSED = [
    (["--copy"], "--copy"),
    (["--music"], "--music"),
    (["--interlaced"], "--interlaced"),
    (["--fields"], "--fields"),
    (["--keep-audio"], "--keep-audio"),
    (["--loudness"], "--loudness"),
    (["--cadence", "25"], "--cadence"),
    (["--cadence", "29.97"], "--cadence"),
    (["--subtitle-look", "low"], "--subtitle-look"),
    (["--subtitle-look", "high"], "--subtitle-look"),
    (["--bitmap-subtitles"], "--bitmap-subtitles"),
    (["--subtitle-formats"], "--subtitle-formats"),
    (["--video-format", "720"], "--video-format 720"),
    (["--image-buttons"], "--image-buttons"),
    (["--thumbnails"], "--thumbnails"),
]
#: ``--popup`` came after it: ``qualification_popup.py`` refuses the two together itself, with its
#: own sentence (``test_qualification_popup_sheet.py``); ``--video-menu`` too, after both
#: (``test_qualification_video_menu.py``).
NEUTRAL = {
    "--help", "--out", "--quick", "--draft", "--no-iso", "--chapter-menus", "--popup",
    "--video-menu",
}  # fmt: skip
#: What a test asks of ``checks`` that the plan does not hold: the verdicts, in the order played.
PLAYED = 11


@pytest.fixture
def tool(monkeypatch: pytest.MonkeyPatch) -> Iterator[ModuleType]:
    """``tools/qualification_chapters.py``, loaded by its path; nothing stays in ``sys.modules``
    afterwards."""
    yield from load_tool(monkeypatch, "qualification_chapters.py")


@pytest.fixture
def sources(tmp_path: Path) -> q.QualificationSources:
    return sources_in(tmp_path)


# --------------------------------------------------------------------------- #
# The options
# --------------------------------------------------------------------------- #
def parsed(tool: ModuleType, *arguments: str) -> argparse.Namespace:
    """The options that ``--chapter-menus`` meets, as the main script declares them."""
    parser = argparse.ArgumentParser()
    for name in OTHERS:
        parser.add_argument(f"--{name}", action="store_true")
    parser.add_argument("--cadence", choices=["25", "29.97"])
    parser.add_argument("--subtitle-look", choices=["low", "high"])
    parser.add_argument("--video-format", choices=["1080", "720"], default="1080")
    tool.add_arguments(parser)
    return parser.parse_args(arguments)


class TestOptions:
    def test_the_default_is_the_disc_that_it_always_was(self, tool: ModuleType) -> None:
        args = parsed(tool)
        assert tool.selected(args) is False and tool.refusal(args) is None

    def test_the_option_asks_for_the_disc_and_alone_it_is_not_refused(
        self, tool: ModuleType
    ) -> None:
        args = parsed(tool, "--chapter-menus", "--video-format", "1080")
        assert tool.selected(args) is True and tool.refusal(args) is None

    def test_nothing_is_refused_without_the_option(self, tool: ModuleType) -> None:
        args = parsed(tool, "--copy", "--music", "--thumbnails", "--cadence", "25")
        assert tool.selected(args) is False and tool.refusal(args) is None

    @pytest.mark.parametrize(("other", "named"), REFUSED)
    def test_each_option_it_does_not_go_with_is_named(
        self, tool: ModuleType, other: list[str], named: str
    ) -> None:
        why = tool.refusal(parsed(tool, "--chapter-menus", *other))
        assert why is not None and f"--chapter-menus does not go with {named}:" in why
        assert "replaced by two generated pages" in why and why.endswith("tried alone.")

    def test_the_newest_variant_names_all_the_others_the_frames_and_the_pictures_too(
        self, tool: ModuleType
    ) -> None:
        for named in ("--thumbnails", "--image-buttons"):
            why = tool.refusal(parsed(tool, "--chapter-menus", named))
            assert why is not None and f"does not go with {named}:" in why

    def test_the_first_option_found_is_the_one_named(self, tool: ModuleType) -> None:
        why = tool.refusal(parsed(tool, "--chapter-menus", "--thumbnails", "--loudness", "--copy"))
        assert why is not None and "does not go with --copy:" in why
        why = tool.refusal(parsed(tool, "--chapter-menus", "--thumbnails", "--video-format", "720"))
        assert why is not None and "does not go with --video-format 720:" in why
        why = tool.refusal(parsed(tool, "--chapter-menus", "--thumbnails", "--image-buttons"))
        assert why is not None and "does not go with --image-buttons:" in why

    def test_the_help_says_what_it_is_and_what_it_does_not_go_with(
        self, tool: ModuleType, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("COLUMNS", "500")  # argparse would break "--video-format" at a hyphen
        parser = argparse.ArgumentParser()
        tool.add_arguments(parser)
        text = " ".join(parser.format_help().split())
        for wanted in (
            "--chapter-menus",
            "'Chapitres' menu is made by the generator",
            "two pages of two chapter buttons",
            "'Suivant' and 'Précédent'",
            "since 2.2.0",
            "not tried on a player yet",
            "not with --copy, --music, --interlaced, --fields, --cadence, --keep-audio,"
            " --loudness, --subtitle-look, --bitmap-subtitles, --subtitle-formats,"
            " --image-buttons, --thumbnails or --video-format 720",
        ):
            assert wanted in text, wanted


class TestTheMainScriptRefusesEveryOther:
    @pytest.fixture
    def main(self, monkeypatch: pytest.MonkeyPatch) -> Iterator[ModuleType]:
        pytest.importorskip("PySide6.QtGui")
        yield from load_tool(monkeypatch, "make_qualification_disc.py")

    def test_every_option_that_the_main_script_has_is_refused(
        self, main: ModuleType, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("COLUMNS", "500")
        with pytest.raises(SystemExit):
            main.main(["--help"])
        options = set(re.findall(r"^ {2}(--[a-z0-9-]+)", capsys.readouterr().out, re.MULTILINE))
        assert {"--copy", "--thumbnails", "--chapter-menus", "--video-format"} <= options
        refused = {named.split()[0] for _, named in REFUSED}
        assert options - NEUTRAL <= refused, options - NEUTRAL - refused  # none is forgotten

    @pytest.mark.parametrize(("other", "named"), REFUSED)
    def test_the_main_script_says_so_with_a_sentence_and_makes_nothing(
        self,
        main: ModuleType,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
        other: list[str],
        named: str,
    ) -> None:
        out = tmp_path / "refuse"
        assert main.main(["--chapter-menus", *other, "--out", str(out)]) == 2
        assert f"--chapter-menus does not go with {named}:" in capsys.readouterr().err
        assert not out.exists()

    def test_the_option_is_chained_after_the_others(self) -> None:
        tree = ast.parse((TOOLS / "make_qualification_disc.py").read_text(encoding="utf-8"))
        (function,) = (
            node
            for node in ast.walk(tree)
            if isinstance(node, ast.FunctionDef) and node.name == "main"
        )
        (why,) = (
            node.value
            for node in ast.walk(function)
            if isinstance(node, ast.Assign)
            and [ast.unparse(target) for target in node.targets] == ["why"]
        )
        assert isinstance(why, ast.BoolOp) and isinstance(why.op, ast.Or)
        chain = [ast.unparse(value) for value in why.values]
        assert chain[-3:] == [
            "thumbnails_tool.refusal(args)",
            "chapters_tool.refusal(args)",
            "video_menu_tool.refusal(args)",  # the newer variant, which refuses this one itself
        ]
        assert len(chain) == 13  # the eleven variants before it, this one and the newer one


class TestTheOtherVariantsAreNotTouched:
    """The main script refuses ``--chapter-menus`` with every other variant through its own
    function: none of the others knows it, and none of them refuses on its own account more."""

    @pytest.mark.parametrize(
        "module",
        [
            "qualification_copy.py",
            "qualification_cadence.py",
            "qualification_720.py",
            "qualification_audio.py",
            "qualification_loudness.py",
            "qualification_subtitles.py",
            "qualification_bitmap.py",
            "qualification_formats.py",
            "qualification_buttons.py",
            "qualification_thumbnails.py",
        ],
    )
    def test_a_variant_that_does_not_know_it_does_not_refuse_it(self, module: str) -> None:
        args = argparse.Namespace(chapter_menus=True)
        args.copy = args.music = args.interlaced = args.fields = False
        args.keep_audio = args.loudness = False
        args.bitmap_subtitles = args.subtitle_formats = False
        args.image_buttons = args.thumbnails = False
        args.cadence = args.subtitle_look = None
        args.video_format = "1080"
        for other in loaded_tool(module):
            assert other.refusal(args) is None, module
            text = Path(other.__file__).read_text(encoding="utf-8").lower()
            assert "chapter-menus" not in text and "chapter_menus" not in text, module
            assert "chapters_tool" not in text, module

    def test_the_older_tool_that_asks_for_a_disc_of_its_own_is_not_refused_either(self) -> None:
        for other in loaded_tool("qualification_thumbnails.py"):
            args = argparse.Namespace(thumbnails=True, chapter_menus=True)
            args.copy = args.music = args.interlaced = args.fields = False
            args.keep_audio = args.loudness = args.image_buttons = False
            args.bitmap_subtitles = args.subtitle_formats = False
            args.cadence = args.subtitle_look = None
            args.video_format = "1080"
            assert other.refusal(args) is None  # the newer variant says it, with its own sentence


# --------------------------------------------------------------------------- #
# The tool's own parts
# --------------------------------------------------------------------------- #
def imported(path: Path) -> set[str]:
    found: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            found |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module is not None:
            found.add(node.module)
            found |= {f"{node.module}.{alias.name}" for alias in node.names}
    return found


class TestConstants:
    def test_the_markers_are_the_ones_of_the_checklist_and_come_once_in_the_document(
        self, tool: ModuleType
    ) -> None:
        assert (tool.START, tool.END) == ("<!-- chapter-menus -->", "<!-- /chapter-menus -->")
        text = GRID.read_text(encoding="utf-8")
        assert text.count(tool.START) == text.count(tool.END) == 1

    def test_the_tool_reads_the_disc_with_the_diagnostics_and_does_not_write_anything(self) -> None:
        path = TOOLS / "qualification_chapters.py"
        names = imported(path)
        assert "bdstyler.diagnostics.bdparse" in names
        writing = (
            "bdstyler.bdmv.bdmvkit_writer",
            "bdstyler.bdmv.menu_palette",
            "bdstyler.raster",
            "bdstyler.encoders",
            "bdmvkit",
            "subprocess",
        )
        assert not {n for n in names if n.startswith(writing)}
        assert not {n for n in names if n.startswith("bdstyler.gui") or "PySide6" in n}

    def test_the_diagnostics_do_not_import_the_tool_nor_the_judge(self) -> None:
        for path in (ROOT / "src" / "bdstyler" / "diagnostics").glob("*.py"):
            names = imported(path)
            assert not {n for n in names if n.startswith("bdstyler.core.qualification")}, path

    def test_the_tool_is_short_enough_to_read(self) -> None:
        assert len((TOOLS / "qualification_chapters.py").read_text("utf-8").splitlines()) < 400


# --------------------------------------------------------------------------- #
# The project
# --------------------------------------------------------------------------- #
class TestConfigure:
    def test_the_plain_disc_gets_its_two_pages(
        self, tool: ModuleType, sources: q.QualificationSources
    ) -> None:
        project = project_of(sources, configured=False)
        tool.configure(project)
        assert normalized(project) == normalized(project_of(sources))

    def test_any_other_project_is_refused_with_the_tool_s_error_and_left_as_it_was(
        self, tool: ModuleType, sources: q.QualificationSources
    ) -> None:
        project = project_of(sources, configured=False)
        project.titles.pop()
        before = normalized(project)
        with pytest.raises(tool.QualificationError, match="tried alone"):
            tool.configure(project)
        assert normalized(project) == before


# --------------------------------------------------------------------------- #
# The checks that read the disc back
# --------------------------------------------------------------------------- #
def streams(count: int = 6) -> dict[str, Any]:
    """What ``read_disc`` gives of a disc, as far as the checks read it."""
    kinds = ["movie"] * 2 + ["interactive"] * 4
    return {
        "streams": {f"{n:05d}.m2ts": {} for n in range(1, count + 1)},
        "index": {"titles": [{"playback": kind} for kind in kinds]},
    }


class TestChecks:
    @pytest.fixture
    def held(self, monkeypatch: pytest.MonkeyPatch) -> list[Any]:
        """The calls of the semantic judge, which says that the disc does what it is held to."""
        calls: list[Any] = []

        def check(expected: semantics.ExpectedDisc, read: Any) -> list[semantics.Check]:
            calls.append((expected, read))
            return [semantics.Check(True, "one"), semantics.Check(True, "two")]

        monkeypatch.setattr(semantics, "check_disc", check)
        return calls

    def test_the_plan_is_played_then_the_disc_is_read_and_judged(
        self,
        tool: ModuleType,
        sources: q.QualificationSources,
        monkeypatch: pytest.MonkeyPatch,
        held: list[Any],
        tmp_path: Path,
    ) -> None:
        disc, read = tmp_path / "disc", streams()
        asked: list[Path] = []
        monkeypatch.setattr(bdparse, "read_disc", lambda path: asked.append(path) or read)
        found = tool.checks(plan_of(sources), disc, q.FULL)
        assert all(isinstance(check, tool.Check) for check in found)
        assert [check.ok for check in found] == [True] * (PLAYED + 3)
        assert [check.name for check in found][PLAYED] == "the written disc is read back"
        assert found[PLAYED].detail == "6 streams"
        assert [check.name.split(":")[0] for check in found[PLAYED + 1 :]] == [
            "index",
            "pages",
        ]
        assert asked == [disc] and len(held) == 1 and held[0][1] is read

    def test_a_disc_made_without_the_option_fails_the_plan_and_the_disc(
        self,
        tool: ModuleType,
        sources: q.QualificationSources,
        monkeypatch: pytest.MonkeyPatch,
        held: list[Any],
        tmp_path: Path,
    ) -> None:
        monkeypatch.setattr(bdparse, "read_disc", lambda path: streams())
        found = tool.checks(plan_of(sources, configured=False), tmp_path, q.FULL)
        assert [check.ok for check in found] == [False, True, True, False]
        assert found[0].name.startswith("menus: the main menu, 2 pages of the chapter menu")
        assert "has not the pages of the sheet" in found[-1].detail
        assert held == []

    @pytest.mark.parametrize(
        "error",
        [
            bdparse.ParseError("index.bdmv: too short"),
            OSError("no such file"),
            KeyError("index"),
            ValueError("bad"),
        ],
        ids=lambda error: type(error).__name__,
    )
    def test_a_disc_that_cannot_be_read_back_is_one_failing_check_and_not_a_crash(
        self,
        tool: ModuleType,
        sources: q.QualificationSources,
        monkeypatch: pytest.MonkeyPatch,
        tmp_path: Path,
        error: Exception,
    ) -> None:
        def broken(path: Path) -> Any:
            raise error

        monkeypatch.setattr(bdparse, "read_disc", broken)
        found = tool.checks(plan_of(sources), tmp_path, q.FULL)
        assert [check.ok for check in found] == [True] * PLAYED + [False]
        assert found[-1].name == "the written disc is read back"
        assert type(error).__name__ in found[-1].detail

    def test_a_disc_whose_index_is_not_the_one_of_the_sheet_fails_its_check(
        self,
        tool: ModuleType,
        sources: q.QualificationSources,
        monkeypatch: pytest.MonkeyPatch,
        held: list[Any],
        tmp_path: Path,
    ) -> None:
        read = streams()
        read["index"]["titles"].pop()  # five titles: one menu is missing
        monkeypatch.setattr(bdparse, "read_disc", lambda path: read)
        found = tool.checks(plan_of(sources), tmp_path, q.FULL)
        assert [check.ok for check in found].count(False) == 1
        (bad,) = (check for check in found if not check.ok)
        assert bad.name.startswith("index: 2 movies and 4 menus")


# --------------------------------------------------------------------------- #
# The banner
# --------------------------------------------------------------------------- #
class TestBanner:
    def test_the_banner_says_what_the_disc_is(self, tool: ModuleType) -> None:
        lines = tool.banner()
        assert lines[-1] == "" and len(lines) == 2
        text = " ".join(lines[0].split())
        for wanted in (
            "`--chapter-menus`",
            "since 2.2.0",
            "not tried on a player yet",
            "made by the generator of the application",
            "**two pages** of two chapter buttons",
            '"Chapitre 1 · 0:00", "Chapitre 2 · 1:00"',
            '"Chapitre 3 · 2:00", "Chapitre 4 · 3:00"',
            '"Retour" to the main menu on both',
            '"Suivant" on the first',
            '"Précédent" on the second',
            "end of the bonus lead to the first page",
            "checklist U",
        ):
            assert wanted in text, wanted
        assert lines[0].startswith("> ")

    def test_the_banner_names_every_button_that_the_judge_wants(self, tool: ModuleType) -> None:
        text = tool.banner()[0]
        for page in pages.wanted_pages(q.FULL):
            for label in page:
                assert f'"{label}"' in text, label
