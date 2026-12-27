"""The options of ``--thumbnails``, the sheet that the main script writes for it, and checklist T of
``docs/QUALIFICATION.md`` with the documents that name the disc.

The parts of ``tools/qualification_thumbnails.py`` that need neither ffmpeg nor Qt (the band of the
movie, the clips as they are read, the checks and the renderer of the menus) are in
``test_qualification_thumbnails_tool.py``; the project and the judge are in
``test_qualification_thumbnails.py`` and ``test_qualification_thumbnails_judge.py``; what needs
ffmpeg and Qt is in ``tests/integration/test_qualification_thumbnails.py``. What a player makes of a
frame burned in a menu is only said as a sentence ("Not tried on a player yet"): nothing of it was
tried.
"""

from __future__ import annotations

import argparse
import ast
import re
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path
from types import ModuleType

import pytest

from bdstyler.core import qualification as q
from bdstyler.core import qualification_thumbnails as shots
from bdstyler.core.thumbnail_area import thumbnail_layout
from bdstyler.models import ButtonStyle

from ..integration.qualification_tools_support import loaded_tool
from .qualification_support import load_tool
from .qualification_thumbnails_support import (
    sources_in,
)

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
]
#: The options that need no refusal here: the plain ones, this one, and the one of the chapter menus
#: (#16), which is the newer variant and refuses this option itself (``qualification_chapters.py``).
#: ``--popup`` came after it: ``qualification_popup.py`` refuses the two together itself, with its
#: own sentence (``test_qualification_popup_sheet.py``); ``--video-menu`` too, after both
#: (``test_qualification_video_menu.py``).
NEUTRAL = {
    "--help", "--out", "--quick", "--draft", "--no-iso",
    "--thumbnails", "--chapter-menus", "--popup", "--video-menu",
}  # fmt: skip


@pytest.fixture
def tool(monkeypatch: pytest.MonkeyPatch) -> Iterator[ModuleType]:
    """``tools/qualification_thumbnails.py``, loaded by its path; nothing stays in ``sys.modules``
    afterwards."""
    yield from load_tool(monkeypatch, "qualification_thumbnails.py")


@pytest.fixture
def sources(tmp_path: Path) -> q.QualificationSources:
    return sources_in(tmp_path)


# --------------------------------------------------------------------------- #
# The options
# --------------------------------------------------------------------------- #
def parsed(tool: ModuleType, *arguments: str) -> argparse.Namespace:
    """The options that ``--thumbnails`` meets, as the main script declares them."""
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
        args = parsed(tool, "--thumbnails", "--video-format", "1080")
        assert tool.selected(args) is True and tool.refusal(args) is None

    def test_nothing_is_refused_without_the_option(self, tool: ModuleType) -> None:
        args = parsed(tool, "--copy", "--music", "--image-buttons", "--cadence", "25")
        assert tool.refusal(args) is None

    @pytest.mark.parametrize(("other", "named"), REFUSED)
    def test_each_option_it_does_not_go_with_is_named(
        self, tool: ModuleType, other: list[str], named: str
    ) -> None:
        why = tool.refusal(parsed(tool, "--thumbnails", *other))
        assert why is not None and f"--thumbnails does not go with {named}:" in why
        assert "show a video" in why and "must be tried alone" in why

    def test_the_picture_buttons_are_refused_too_the_newest_variant_names_them_all(
        self, tool: ModuleType
    ) -> None:
        why = tool.refusal(parsed(tool, "--thumbnails", "--image-buttons"))
        assert why is not None and "does not go with --image-buttons:" in why

    def test_the_first_option_found_is_the_one_named(self, tool: ModuleType) -> None:
        why = tool.refusal(parsed(tool, "--thumbnails", "--image-buttons", "--loudness", "--copy"))
        assert why is not None and "does not go with --copy:" in why
        why = tool.refusal(parsed(tool, "--thumbnails", "--image-buttons", "--video-format", "720"))
        assert why is not None and "does not go with --video-format 720:" in why
        why = tool.refusal(
            parsed(tool, "--thumbnails", "--video-format", "720", "--subtitle-formats")
        )
        assert why is not None and "does not go with --subtitle-formats:" in why

    def test_the_help_says_what_it_is_and_what_it_does_not_go_with(
        self, tool: ModuleType, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("COLUMNS", "500")  # argparse would break "--video-format" at a hyphen
        parser = argparse.ArgumentParser()
        tool.add_arguments(parser)
        text = " ".join(parser.format_help().split())
        for wanted in (
            "--thumbnails",
            "five buttons show a picture of a video",
            "'Chapitres'",
            "since 2.2.0",
            "not tried on a player",
            *(f"--{name}" for name in OTHERS),
            "--cadence",
            "--subtitle-look",
            "--video-format 720",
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
        assert {"--copy", "--image-buttons", "--thumbnails", "--video-format"} <= options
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
        assert main.main(["--thumbnails", *other, "--out", str(out)]) == 2
        assert f"--thumbnails does not go with {named}:" in capsys.readouterr().err
        assert not out.exists()


class TestTheOtherVariantsAreNotTouched:
    """The main script refuses ``--thumbnails`` with every other variant through its own function:
    none of the others knows it, and none of them refuses on its own account more."""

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
        ],
    )
    def test_a_variant_that_does_not_know_it_does_not_refuse_it(self, module: str) -> None:
        args = argparse.Namespace(thumbnails=True)
        args.copy = args.music = args.interlaced = args.fields = False
        args.keep_audio = args.loudness = False
        args.bitmap_subtitles = args.subtitle_formats = args.image_buttons = False
        args.cadence = args.subtitle_look = None
        args.video_format = "1080"
        for other in loaded_tool(module):
            assert other.refusal(args) is None, module
            assert "thumbnails" not in Path(other.__file__).read_text(encoding="utf-8").lower()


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
        assert (tool.START, tool.END) == ("<!-- thumbnails -->", "<!-- /thumbnails -->")
        text = GRID.read_text(encoding="utf-8")
        assert text.count(tool.START) == text.count(tool.END) == 1

    def test_the_tool_reads_the_clips_with_the_diagnostics_and_cuts_the_frames_by_itself(
        self,
    ) -> None:
        path = TOOLS / "qualification_thumbnails.py"
        names = imported(path)
        assert {"bdstyler.diagnostics.bdparse", "bdstyler.diagnostics.ig_pictures"} <= names
        writing = (
            "bdstyler.bdmv.bdmvkit_writer",
            "bdstyler.bdmv.menu_palette",
            "bdstyler.raster",
            "bdstyler.encoders",
            "bdstyler.core.frames",
            "bdstyler.core.thumbnail_area",
            "bdmvkit",
        )
        assert not {n for n in names if n.startswith(writing)}
        assert not {n for n in names if n.startswith("bdstyler.gui") or "PySide6" in n}
        text = path.read_text(encoding="utf-8")
        assert "extract_for_preview" not in text and "frame_command" not in text
        assert "ffmpeg" in text  # the frames of the boxes are cut by its own call

    def test_the_diagnostics_do_not_import_the_tool_nor_the_judge(self) -> None:
        for path in (ROOT / "src" / "bdstyler" / "diagnostics").glob("*.py"):
            names = imported(path)
            assert not {n for n in names if n.startswith("bdstyler.core.qualification")}, path

    def test_the_tool_is_short_enough_to_read(self) -> None:
        assert len((TOOLS / "qualification_thumbnails.py").read_text("utf-8").splitlines()) < 400


# --------------------------------------------------------------------------- #
# The sheet, in the main script
# --------------------------------------------------------------------------- #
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


class TestTheMainScript:
    def test_the_sheet_of_the_disc_has_its_banner_and_checklist_t_after_the_grid(
        self, main: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        text = sheet_of(main, tmp_path, monkeypatch, thumbnails=True)
        assert "**Thumbnails** (`--thumbnails`, since 2.2.0" in text
        assert "not tried on a player yet" in text.split("## Software checks")[0]
        assert "### T. A frame of a video in the buttons" in text
        for other in "GHIJKLMNOPQS":
            assert f"### {other}. " not in text
        assert text.index("## Test checklist") < text.index("### T. ")
        rows = [line.split(" | ")[0] for line in text.splitlines() if re.match(r"\| T\d ", line)]
        assert rows == [f"| T{k}" for k in range(1, 8)]

    def test_the_banner_says_what_the_disc_is(self, tool: ModuleType) -> None:
        text = " ".join(" ".join(tool.banner()).split())
        for wanted in (
            "`--thumbnails`",
            "since 2.2.0",
            "not tried on a player yet",
            "five buttons keep their texts and their actions",
            'the four of the "Chapitres" menu the movie one second after the start of their '
            "chapter",
            "red, green, blue, yellow",
            '"Bonus" of the main menu the bonus, the color bars',
            "burned in the background of the menu",
            "checklist T",
        ):
            assert wanted in text, wanted

    def test_the_usual_sheet_has_none_of_it(
        self, main: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        text = sheet_of(main, tmp_path, monkeypatch)
        assert "### T. " not in text and "--thumbnails" not in text.split("## Player")[0]

    def test_the_other_variants_sheets_do_not_get_it_either(
        self, main: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        text = sheet_of(main, tmp_path, monkeypatch, image_buttons=True)
        assert "### S. " in text and "### T. " not in text
        text = sheet_of(main, tmp_path, monkeypatch, subtitle_formats=True)
        assert "### Q. " in text and "### T. " not in text

    def test_the_docstring_of_the_main_script_lists_the_option_and_what_it_does_not_go_with(
        self,
    ) -> None:
        tree = ast.parse((TOOLS / "make_qualification_disc.py").read_text(encoding="utf-8"))
        text = " ".join((ast.get_docstring(tree) or "").split())
        assert "--image-buttons | --thumbnails" in text  # the usage line (--chapter-menus follows)
        paragraph = text.split("``--thumbnails``:")[1].split("Return code")[0]
        for wanted in (
            "five buttons show a video",
            "since 2.2.0, not tried on a player yet",
            "``qualification_thumbnails.py``",
            "checklist T",
            "alone too",
        ):
            assert wanted in paragraph, wanted

    def test_the_movie_gets_its_bands_only_when_the_option_is_asked(self) -> None:
        """``make_media`` puts the bands over the picture of the movie, with the starts of the
        chapters of the spec, before the movie is encoded; without the option it does not."""
        tree = ast.parse((TOOLS / "make_qualification_disc.py").read_text(encoding="utf-8"))
        (function,) = (
            node
            for node in ast.walk(tree)
            if isinstance(node, ast.FunctionDef) and node.name == "make_media"
        )
        (asked,) = (
            node
            for node in ast.walk(function)
            if isinstance(node, ast.If) and ast.unparse(node.test) == "thumbnails"
        )
        (assigned,) = asked.body
        assert isinstance(assigned, ast.Assign)
        assert [ast.unparse(target) for target in assigned.targets] == ["film_graph"]
        assert ast.unparse(assigned.value) == (
            "thumbnails_tool.with_bands(film_graph, spec.film_chapters, spec.film_seconds)"
        )
        assert not asked.orelse
        first_encoding = min(
            node.lineno
            for node in ast.walk(function)
            if isinstance(node, ast.Call) and ast.unparse(node.func) == "run"
        )
        made = [
            node.lineno
            for node in ast.walk(function)
            if isinstance(node, ast.Assign)
            and [ast.unparse(target) for target in node.targets] == ["film_graph"]
        ]
        assert made[0] < asked.lineno < first_encoding  # after the picture, before the encoding

    def test_the_frames_are_cut_before_the_compilation_and_given_to_it(self) -> None:
        """The main script calls ``prepare`` itself: the batch of the pictures comes first, and
        the renderer that ``prepare`` is given is the one that carries them (a disc whose menus
        were drawn without them has no frame in it, and the judge fails on the tool's own disc)."""
        tree = ast.parse((TOOLS / "make_qualification_disc.py").read_text(encoding="utf-8"))
        (function,) = (
            node
            for node in ast.walk(tree)
            if isinstance(node, ast.FunctionDef) and node.name == "main"
        )
        calls: list[tuple[int, str, ast.Call]] = []
        for node in ast.walk(function):
            if isinstance(node, ast.Call):
                name = ast.unparse(node.func)
                calls.append((node.lineno, name, node))
        lines = {name: line for line, name, _ in calls}
        assert lines["thumbnails_tool.configure"] > lines["q.build_project"]
        assert lines["thumbnails_tool.configure"] < lines["save_project"]
        assert lines["thumbnails_tool.burned"] < lines["prepare"]
        (prepare,) = (call for _, name, call in calls if name == "prepare")
        keywords = {keyword.arg: ast.unparse(keyword.value) for keyword in prepare.keywords}
        assert keywords["render_assets"] == "render_assets"
        (burned,) = (call for _, name, call in calls if name == "thumbnails_tool.burned")
        assert [ast.unparse(argument) for argument in burned.args] == [
            "project", "render_menu_assets", "thumbnails"
        ]  # fmt: skip
        (checks,) = (call for _, name, call in calls if name == "thumbnails_tool.checks")
        assert [ast.unparse(argument) for argument in checks.args][:2] == [
            "job.plan",
            "job.warnings",
        ]
        assert ast.unparse(checks.args[-2]) == "batch"


# --------------------------------------------------------------------------- #
# The checklist T
# --------------------------------------------------------------------------- #
def block() -> str:
    text = GRID.read_text(encoding="utf-8")
    return text[text.index("<!-- thumbnails -->") : text.index("<!-- /thumbnails -->")]


def intro() -> str:
    text = GRID.read_text(encoding="utf-8").split("<!-- grille -->")[0]
    return " ".join(text.split())


def rows() -> dict[str, str]:
    return {
        line.split("|")[1].strip(): " ".join(line.split())
        for line in block().splitlines()
        if re.match(r"\| T\d \|", line)
    }


class TestGrid:
    def test_the_checklist_follows_the_others_between_its_markers(self) -> None:
        text = GRID.read_text(encoding="utf-8")
        start, end = text.index("<!-- thumbnails -->"), text.index("<!-- /thumbnails -->")
        assert text.index("<!-- /image-buttons -->") < start < end
        assert end < text.index("## 4. After the trials")
        assert "### T. " in text[start:end]

    def test_the_seven_rows_say_that_nothing_is_tried_on_a_player_yet(self) -> None:
        lines = [line for line in block().splitlines() if re.match(r"\| T\d \|", line)]
        assert [line.split("|")[1].strip() for line in lines] == [f"T{k}" for k in range(1, 8)]
        for line in lines:
            assert line.count("|") == 7, line  # six cells, like the other tables
            assert line.split("|")[4].strip().endswith("Not tried on a player yet"), line
            assert not line.split("|")[5].strip() and not line.split("|")[6].strip(), line
        text = " ".join(block().split())
        assert "**not tried on a player yet**" in text and "since 2.2.0" in text

    def test_the_rows_are_the_ones_that_the_five_buttons_are_judged_by(self) -> None:
        found = rows()
        assert "colour bars" in found["T1"] and "Nothing black or blank" in found["T1"]
        assert "transparent area" in found["T1"] and "raster/thumbnails.py" in found["T1"]
        assert "frame is the same" in found["T2"] and "three looks" in found["T2"]
        assert "right colours" in found["T2"] and "in the three states" in found["T2"]
        assert (
            "Four frames" in found["T3"]
            and "Début attendu" in found["T3"]
            and "0:30" in found["T3"]
        )
        assert "No flicker" in found["T4"] and "at once" in found["T4"]
        assert "continuous" in found["T5"] and "No gap" in found["T5"]
        assert "at the chapter" in found["T6"] and "PLAY_CHAPTER" in found["T6"]
        assert "free text" in found["T7"] and "overscan" in found["T7"]

    def test_the_sheet_describes_the_disc_as_the_tool_makes_it(self) -> None:
        text = " ".join(block().split())
        for wanted in (
            "**red** for chapter 1 (0:00)",
            "**green** for chapter 2 (0:10)",
            "**blue** for chapter 3 (0:20)",
            "**yellow** for chapter 4 (0:30)",
            '**"Chapitres"**',
            '**"Bonus"**',
            '"Retour au menu"',
            "one second after the start of their chapter",
            "sections A to F apply as they are",
            "(its background)",
            "since 2.2.0",
        ):
            assert wanted in text, wanted
        for earlier in ("1.5.0", "1.4.0", "1.3.0", "2.0.0"):
            assert earlier not in text, earlier

    def test_the_numbers_of_the_building_paragraph_are_those_of_the_judge(self) -> None:
        text = intro()
        building = text.split("`--thumbnails` makes")[1].split("## 2. Burning")[0]
        for wanted in (
            f"{shots.GRID[0]} × {shots.GRID[1]} cells",
            f"**within {shots.TOLERANCE:g} levels** of its own frame (8.3 measured, 4.8 on average",
            f"**at least {shots.MARGIN:g} levels nearer** to its own frame",
            "(32.5 measured at least)",
            f"**at least {shots.APART:g} levels apart** (43.1 measured at least, 106.6 at most",
            f"{shots.BOX_SIZE[0]} × {shots.BOX_SIZE[1]} pixels",
            f"{shots.BORDER_MAX} levels of its colour and of its width (1 measured)",
            f"{shots.CORNER} px corners",
            f"palettes of at most {shots.MAX_ENTRIES} entries with the entry 255 left alone",
            f"smaller ({shots.LABEL_SIZE} px)",
            "1.4 to 3.9 levels",
            "since 2.2.0",
            "not tried on a player yet",
        ):
            assert wanted in building, wanted

    def test_the_introduction_says_how_to_make_the_disc_and_how_not_to(self) -> None:
        text = intro()
        for wanted in (
            "`--thumbnails` makes",
            "bdstyler.diagnostics",
            "straight from the video with ffmpeg",
            "without `--draft`",
            "checklist T",
            "qualification-thumbnails",
            "**not what a player shows**",
            "As a test shows",
        ):
            assert wanted.lower() in text.lower(), wanted
        after = text.split("`--thumbnails` does not go with")[1][:400]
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
            "`--video-format 720`",
        ):
            assert other in after, other
        building = text.split("`--thumbnails` makes")[1].split("## 2. Burning")[0]
        assert "1.5.0" not in building and "1.4.0" not in building and "2.0.0" not in building

    def test_the_play_sign_is_said_to_be_the_unit_tests_and_has_no_row(self) -> None:
        building = " ".join(
            intro().split("`--thumbnails` makes")[1].split("## 2. Burning")[0].split()
        )
        assert "keeps the play sign: this disc has none" in building
        assert "no row of T asks for it" in building
        # the smallest button that holds a frame, as ``core.thumbnail_area`` has it (a test of its
        # own pins 18 x 9): the reason why the disc cannot have a sign that a person can judge
        assert "under 18 × 9 pixels" in building
        assert thumbnail_layout(18, 9, ButtonStyle()).box is not None
        assert thumbnail_layout(17, 9, ButtonStyle()).box is None
        assert thumbnail_layout(18, 8, ButtonStyle()).box is None
        assert not any("play sign" in row for row in rows().values())

    def test_the_checklists_before_the_grid_point_at_it(self) -> None:
        text = GRID.read_text(encoding="utf-8")
        before = " ".join(text.split("<!-- grille -->")[0].split())
        # the range grew with the chapter menus (U, #16): it was "G to Q, S and T" until then
        assert "G to Q and S to U" in before and "G to Q, S and T" not in before
        assert "**T** the one of a disc whose buttons show a frame of a video" in before
        assert "(`--thumbnails`, not tried on a player yet)" in before
        assert "(`--image-buttons`, not tried on a player yet)" in before  # S is still there
        landmarks = text.split("### A. Recognition")[0]
        assert "`--thumbnails`" in landmarks and "(section T)" in landmarks

    def test_the_part_after_the_trials_has_its_paragraph(self) -> None:
        text = GRID.read_text(encoding="utf-8")
        assert "* **T1 to T7** (`--thumbnails` disc)" in text
        assert (
            text.index("* **S1 to S8**") < text.index("* **T1 to T7**") < text.index("* **I1, I2**")
        )
        paragraph = " ".join(text.split("* **T1 to T7**")[1].split("* **I1, I2**")[0].split())
        for wanted in (
            "core/qualification_thumbnails.py",
            "core/thumbnails.py",
            "core/thumbnail_area.py",
            "raster/thumbnails.py",
            "transparent area",
            "**T4** (a flicker, a delay)",
            "not tried on a player yet",
            "**experimental**",
        ):
            assert wanted in paragraph, wanted
        for path in re.findall(r"`((?:bdmv|raster|gui|core)/[a-z_]+\.py)", paragraph):
            assert (ROOT / "src" / "bdstyler" / path).is_file(), path

    def test_the_other_documents_name_the_variant(self) -> None:
        architecture = (ROOT / "docs" / "ARCHITECTURE.md").read_text(encoding="utf-8")
        assert "tools/qualification_thumbnails.py" in architecture
        assert "qualification_thumbnails.py ✅" in architecture  # the line of the core tree
        assert "`tests/core/test_qualification_thumbnails.py`" in architecture
        for path in sorted(ROOT.glob("tests/**/*qualification_thumbnails*.py")):
            assert path.name in architecture, path.name  # every file of the variant is listed
        guide = (ROOT / "docs" / "advanced-guide" / "10-compatibility-and-limits.md").read_text(
            encoding="utf-8"
        )
        assert "`--thumbnails` ([QUALIFICATION.md](../QUALIFICATION.md), checklist T)" in guide
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        assert "`--thumbnails`" in readme
