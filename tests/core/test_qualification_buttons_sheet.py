"""The options of ``--image-buttons``, checklist S of ``docs/QUALIFICATION.md``, the documents that
name the disc, and the parts of ``tools/qualification_buttons.py`` that need neither ffmpeg nor Qt.

The pictures and the project are in ``test_qualification_buttons.py`` and the judge in
``test_qualification_buttons_judge.py``; what needs ffmpeg and Qt is in
``tests/integration/test_qualification_buttons.py``. What a player makes of the pictures is only
said as a sentence ("Not tried on a player yet"): nothing of it was tried.
"""

from __future__ import annotations

import argparse
import ast
import re
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path
from types import ModuleType, SimpleNamespace

import pytest

from bdstyler.bdmv.plan import DiscPlan, compile_project
from bdstyler.core import qualification as q
from bdstyler.core import qualification_buttons as buttons
from bdstyler.core.button_pictures import missing_button_pictures
from bdstyler.diagnostics import bdparse

from ..integration.qualification_tools_support import loaded_tool
from .qualification_buttons_support import decode_png, ideal_reading, project_of, sources_in
from .qualification_support import load_tool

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
)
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
]


@pytest.fixture
def tool(monkeypatch: pytest.MonkeyPatch) -> Iterator[ModuleType]:
    """``tools/qualification_buttons.py``, loaded by its path; nothing stays in ``sys.modules``."""
    yield from load_tool(monkeypatch, "qualification_buttons.py")


@pytest.fixture
def sources(tmp_path: Path) -> q.QualificationSources:
    return sources_in(tmp_path)


# --------------------------------------------------------------------------- #
# The options
# --------------------------------------------------------------------------- #
def parsed(tool: ModuleType, *arguments: str) -> argparse.Namespace:
    """The options that ``--image-buttons`` meets, as the main script declares them."""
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
        args = parsed(tool, "--image-buttons", "--video-format", "1080")
        assert tool.selected(args) is True and tool.refusal(args) is None

    def test_nothing_is_refused_without_the_option(self, tool: ModuleType) -> None:
        args = parsed(tool, "--copy", "--music", "--loudness", "--cadence", "25")
        assert tool.refusal(args) is None

    @pytest.mark.parametrize(("other", "named"), REFUSED)
    def test_each_option_it_does_not_go_with_is_named(
        self, tool: ModuleType, other: list[str], named: str
    ) -> None:
        why = tool.refusal(parsed(tool, "--image-buttons", *other))
        assert why is not None and f"--image-buttons does not go with {named}:" in why
        assert "pictures" in why and "must be tried alone" in why

    def test_the_first_option_found_is_the_one_named(self, tool: ModuleType) -> None:
        why = tool.refusal(parsed(tool, "--image-buttons", "--loudness", "--copy"))
        assert why is not None and "does not go with --copy:" in why
        why = tool.refusal(
            parsed(tool, "--image-buttons", "--video-format", "720", "--subtitle-formats")
        )
        assert why is not None and "does not go with --subtitle-formats:" in why

    def test_every_option_that_the_main_script_has_is_refused(self, tool: ModuleType) -> None:
        refused = {named for _, named in REFUSED}
        assert {f"--{name}" for name in OTHERS} <= refused  # none of the others is forgotten

    def test_the_help_says_what_it_is_and_what_it_does_not_go_with(
        self, tool: ModuleType, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("COLUMNS", "500")  # argparse would break "--video-format" at a hyphen
        parser = argparse.ArgumentParser()
        tool.add_arguments(parser)
        text = " ".join(parser.format_help().split())
        for wanted in (
            "--image-buttons",
            "pictures on the six buttons of the main menu",
            "since 2.2.0",
            "not tried on a player",
            "--copy",
            "--music",
            "--interlaced",
            "--fields",
            "--cadence",
            "--keep-audio",
            "--loudness",
            "--subtitle-look",
            "--bitmap-subtitles",
            "--subtitle-formats",
            "--video-format 720",
        ):
            assert wanted in text, wanted


class TestTheOtherVariantsAreNotTouched:
    """The main script refuses ``--image-buttons`` with every other variant through its own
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
        ],
    )
    def test_a_variant_that_does_not_know_it_does_not_refuse_it(self, module: str) -> None:
        args = argparse.Namespace(image_buttons=True)
        args.copy = args.music = args.interlaced = args.fields = False
        args.keep_audio = args.loudness = False
        args.bitmap_subtitles = args.subtitle_formats = False
        args.cadence = args.subtitle_look = None
        args.video_format = "1080"
        for other in loaded_tool(module):
            assert other.refusal(args) is None, module
            assert not hasattr(other, "image_buttons")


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
        assert (tool.START, tool.END) == ("<!-- image-buttons -->", "<!-- /image-buttons -->")
        text = GRID.read_text(encoding="utf-8")
        assert text.count(tool.START) == text.count(tool.END) == 1

    def test_the_tool_reads_the_clip_with_the_diagnostics_and_not_with_what_it_judges(self) -> None:
        names = imported(TOOLS / "qualification_buttons.py")
        assert {"bdstyler.diagnostics.bdparse", "bdstyler.diagnostics.ig_pictures"} <= names
        writing = (
            "bdstyler.bdmv.bdmvkit_writer",
            "bdstyler.bdmv.menu_palette",
            "bdstyler.core.pipeline",
            "bdstyler.raster",
            "bdstyler.encoders",
            "bdmvkit",
        )
        assert not {n for n in names if n.startswith(writing)}
        assert not {n for n in names if n.startswith("bdstyler.gui") or "PySide6" in n}

    def test_the_diagnostics_do_not_import_the_tool_nor_the_judge(self) -> None:
        for path in (ROOT / "src" / "bdstyler" / "diagnostics").glob("*.py"):
            names = imported(path)
            assert not {n for n in names if n.startswith("bdstyler.core.qualification")}, path

    def test_the_pictures_are_written_where_the_project_looks_for_them(
        self, tool: ModuleType, sources: q.QualificationSources
    ) -> None:
        assert sources.buttons == sources.film.parent / tool.FOLDER
        assert tool.STATES == ("normal", "selected", "activated")


# --------------------------------------------------------------------------- #
# The pictures, written
# --------------------------------------------------------------------------- #
class TestThePngFiles:
    def test_each_picture_is_a_png_that_gives_back_the_pixels_of_its_formula(
        self, tool: ModuleType, tmp_path: Path
    ) -> None:
        folder = tool.write_sources(tmp_path)
        assert folder == tmp_path / tool.FOLDER
        for name in buttons.PICTURES:
            width, height, rgba = decode_png((folder / name).read_bytes())
            assert (width, height) == buttons.SIZE
            assert rgba == buttons.render(name), name

    def test_the_picture_of_the_fifth_button_is_not_written_and_nothing_else_is(
        self, tool: ModuleType, tmp_path: Path
    ) -> None:
        folder = tool.write_sources(tmp_path)
        assert sorted(path.name for path in folder.iterdir()) == sorted(buttons.PICTURES)
        assert not (folder / buttons.ABSENT).exists()

    def test_the_same_pictures_make_the_same_files_each_time(
        self, tool: ModuleType, tmp_path: Path
    ) -> None:
        first = {p.name: p.read_bytes() for p in tool.write_sources(tmp_path / "one").iterdir()}
        again = {p.name: p.read_bytes() for p in tool.write_sources(tmp_path / "two").iterdir()}
        assert first == again
        tool.write_sources(tmp_path / "one")  # a folder that is there is written over
        assert {p.name: p.read_bytes() for p in (tmp_path / "one" / tool.FOLDER).iterdir()} == first

    def test_a_png_is_what_the_format_says_for_a_small_picture(self, tool: ModuleType) -> None:
        pixels = bytes(range(24))  # 3 × 2 pixels of 4 bytes
        assert decode_png(tool.png(3, 2, pixels)) == (3, 2, pixels)

    @pytest.mark.parametrize("size", [7, 25])
    def test_pixels_that_are_not_the_size_given_are_refused(
        self, tool: ModuleType, size: int
    ) -> None:
        with pytest.raises(ValueError, match=rf"{size} bytes for a picture of 3 × 2 pixels"):
            tool.png(3, 2, bytes(size))


# --------------------------------------------------------------------------- #
# What is read of the clip, and the checks
# --------------------------------------------------------------------------- #
def fake_clip(
    monkeypatch: pytest.MonkeyPatch, tool: ModuleType, reading: buttons.Reading, asked: list[object]
) -> None:
    """The clip of a disc whose page holds ``reading``, as ``bdstyler.diagnostics`` hands it over:
    the summary of the page, the pictures by object id, the palettes."""
    pictures: dict[int, SimpleNamespace] = {}
    groups = []
    for number, states in enumerate(reading.buttons):
        ids = {}
        for state, name in enumerate(tool.STATES):
            identifier = 100 * number + state
            pictures[identifier] = SimpleNamespace(
                width=states[state].width, height=states[state].height, rgba=states[state].rgba
            )
            ids[name] = {"start": identifier}
        groups.append({"buttons": [ids]})
    summary = {
        "ics": {"pages": [{"palette_id": 7, "bogs": groups}]},
        "palettes": [
            {"entries": 12, "max_index": 11},
            {"entries": reading.entries, "max_index": reading.highest},
            {"entries": 3, "max_index": None},
        ],
    }

    def shown(segments: object, palette_id: int) -> dict[int, SimpleNamespace]:
        asked.append((segments, palette_id))
        return pictures

    def read(clip: Path) -> dict[str, object]:
        asked.append(("clip", clip))
        return {"ig_segments": "segments"}

    monkeypatch.setattr(tool.bdparse, "read_m2ts", read)
    monkeypatch.setattr(tool.bdparse, "summarize_ig", lambda segments: summary)
    monkeypatch.setattr(tool.ig_pictures, "pictures", shown)


class TestReadingAClip:
    def test_the_buttons_come_in_the_order_of_the_page_and_the_states_in_theirs(
        self, tool: ModuleType, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        reading = ideal_reading()
        asked: list[object] = []
        fake_clip(monkeypatch, tool, reading, asked)
        found = tool.read_page(Path("00003.m2ts"))
        assert found == reading
        # the clip that is asked for, then the palette that the page names
        assert asked == [("clip", Path("00003.m2ts")), ("segments", 7)]

    def test_the_most_entries_and_the_highest_entry_of_the_palettes_of_the_stream_are_read(
        self, tool: ModuleType, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        fake_clip(monkeypatch, tool, ideal_reading(), [])
        found = tool.read_page(Path("00003.m2ts"))
        assert (found.entries, found.highest) == (255, 254)  # not the first palette, not the last

    @pytest.mark.parametrize(
        "error",
        [
            OSError("no such clip"),
            KeyError("ig_segments"),
            ValueError("bad palette"),
            IndexError("no page"),
            TypeError("no entries"),
            bdparse.ParseError("not a stream"),
        ],
        ids=lambda error: type(error).__name__,
    )
    def test_a_clip_that_cannot_be_read_fails_with_its_name_and_what_went_wrong(
        self, tool: ModuleType, monkeypatch: pytest.MonkeyPatch, error: Exception
    ) -> None:
        def broken(clip: Path) -> dict[str, object]:
            raise error

        monkeypatch.setattr(tool.bdparse, "read_m2ts", broken)
        with pytest.raises(tool.QualificationError, match=r"the menu stream of 00003.m2ts cannot"):
            tool.read_page(Path("00003.m2ts"))

    def test_a_page_with_no_pictures_fails_the_same_way(
        self, tool: ModuleType, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(tool.bdparse, "read_m2ts", lambda clip: {"ig_segments": []})
        monkeypatch.setattr(tool.bdparse, "summarize_ig", lambda segments: {"ics": {"pages": []}})
        with pytest.raises(tool.QualificationError, match=r"cannot be read"):
            tool.read_page(Path("00003.m2ts"))


def announced(tool: ModuleType, sources: q.QualificationSources) -> tuple[str, ...]:
    """What the compilation says of the pictures of the project once the tool has written them
    (the real sentences of ``core/button_pictures.py``)."""
    tool.write_sources(sources.film.parent)
    return missing_button_pictures(project_of(sources), None)


class TestAnnounced:
    def test_the_compilation_says_once_that_the_fifth_picture_is_not_found_and_nothing_else(
        self, tool: ModuleType, sources: q.QualificationSources
    ) -> None:
        said = announced(tool, sources)
        assert len(said) == 1 and buttons.ABSENT in said[0]
        check = tool.check_announced(said)
        assert check.ok and check.detail == f"1 warning(s) for {buttons.ABSENT}"

    def test_a_compilation_that_says_nothing_fails(self, tool: ModuleType) -> None:
        check = tool.check_announced(())
        assert not check.ok and check.detail == f"0 warning(s) for {buttons.ABSENT}"

    def test_a_compilation_that_says_it_twice_fails(
        self, tool: ModuleType, sources: q.QualificationSources
    ) -> None:
        said = announced(tool, sources)
        assert not tool.check_announced((*said, *said)).ok

    def test_the_pictures_that_are_missing_in_other_buttons_fail_it_too(
        self, tool: ModuleType, sources: q.QualificationSources
    ) -> None:
        said = missing_button_pictures(project_of(sources), None)  # nothing was written
        check = tool.check_announced(said)
        assert not check.ok and "for the other pictures" in check.detail

    @pytest.mark.parametrize("label", ["Lire le film", "Bonus", "Langues (essais)"])
    def test_a_warning_about_another_button_with_the_same_file_name_does_not_count(
        self, tool: ModuleType, label: str
    ) -> None:  # "Bonus" is the beginning of the label of the fifth button, and not that label
        wrong = f"l'image « {buttons.ABSENT} » du bouton « {label} » est introuvable"
        assert not tool.check_announced((wrong,)).ok

    def test_a_warning_that_names_the_button_but_not_the_file_does_not_count(
        self, tool: ModuleType
    ) -> None:
        label = buttons.LOOKS[buttons.MISSING_BUTTON].label
        assert not tool.check_announced((f"l'image « autre.png » du bouton « {label} »",)).ok

    @pytest.mark.parametrize("name", buttons.PICTURES)
    def test_a_warning_that_names_any_picture_that_is_there_fails_it(
        self, tool: ModuleType, sources: q.QualificationSources, name: str
    ) -> None:
        said = announced(tool, sources)
        check = tool.check_announced((*said, f"l'image « {name} » du bouton « Lire le film »"))
        assert not check.ok and check.detail.endswith(", 1 for the other pictures")


class TestChecks:
    def plan(self, sources: q.QualificationSources) -> DiscPlan:
        return compile_project(project_of(sources))

    def test_the_pictures_of_a_good_clip_pass_every_check_the_tool_adds(
        self,
        tool: ModuleType,
        sources: q.QualificationSources,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        asked: list[Path] = []

        def read(clip: Path) -> buttons.Reading:
            asked.append(clip)
            return ideal_reading()

        monkeypatch.setattr(tool, "read_page", read)
        plan = self.plan(sources)
        found = tool.checks(plan, announced(tool, sources), tmp_path)
        assert [check.ok for check in found] == [True] * 11
        assert found[0].name == "the pictures of the main menu are read back"
        assert found[0].detail == "6 buttons, 3 states each"
        assert [check.name for check in found[1:-1]] == [
            v.name for v in buttons.judge(ideal_reading())
        ]
        assert found[-1].name.startswith("the compilation says that the picture of button 5")
        assert asked == [tmp_path / f"{plan.menu_title_number(plan.menus[0].number):05d}.m2ts"]

    def test_a_clip_that_cannot_be_read_fails_the_first_check_and_still_asks_the_warnings(
        self,
        tool: ModuleType,
        sources: q.QualificationSources,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        def broken(clip: Path) -> buttons.Reading:
            raise tool.QualificationError("the menu stream of 00003.m2ts cannot be read: boom")

        monkeypatch.setattr(tool, "read_page", broken)
        found = tool.checks(self.plan(sources), (), tmp_path)
        assert [check.ok for check in found] == [False, False]
        assert found[0].detail.endswith("boom")

    def test_the_checks_of_a_disc_made_without_the_pictures_fail(
        self,
        tool: ModuleType,
        sources: q.QualificationSources,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        plain = tuple(buttons.Look(look.kind, look.label) for look in buttons.LOOKS)
        monkeypatch.setattr(tool, "read_page", lambda clip: ideal_reading(plain))
        found = tool.checks(self.plan(sources), (), tmp_path)
        assert [check.ok for check in found].count(
            False
        ) == 6  # 4 pictures, the borders, the warning
        assert found[0].ok and found[-1].ok is False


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
    def test_the_sheet_of_the_disc_has_its_banner_and_checklist_s_after_the_grid(
        self, main: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        text = sheet_of(main, tmp_path, monkeypatch, image_buttons=True)
        assert "**Pictures on the buttons** (`--image-buttons`, since 2.2.0" in text
        assert "not tried on a player yet" in text.split("## Software checks")[0]
        assert "### S. Pictures on the buttons" in text
        for other in "GHIJKLMNOPQ":
            assert f"### {other}. " not in text
        assert text.index("## Test checklist") < text.index("### S. ")
        rows = [line.split(" | ")[0] for line in text.splitlines() if re.match(r"\| S\d ", line)]
        assert rows == [f"| S{k}" for k in range(1, 9)]

    def test_the_banner_says_what_the_disc_is(self, tool: ModuleType) -> None:
        text = " ".join(" ".join(tool.banner()).split())
        for wanted in (
            "`--image-buttons`",
            "since 2.2.0",
            "not tried on a player yet",
            "keep their texts and their actions",
            "a picture for each state (button 1)",
            "one picture for the three states with a border of its own in each (2)",
            "transparent parts in front of a plate (3)",
            "a smooth picture of many colors (4)",
            "a picture that is not there, burned as a plain box (5)",
            "no picture (6)",
            "checklist S",
        ):
            assert wanted in text, wanted

    def test_the_usual_sheet_has_none_of_it(
        self, main: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        text = sheet_of(main, tmp_path, monkeypatch)
        assert "### S. " not in text and "--image-buttons" not in text.split("## Player")[0]

    def test_the_other_variants_sheets_do_not_get_it_either(
        self, main: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        text = sheet_of(main, tmp_path, monkeypatch, subtitle_formats=True)
        assert "### Q. " in text and "### S. " not in text

    @pytest.mark.parametrize(("other", "named"), REFUSED)
    def test_the_main_script_refuses_the_other_options_with_a_sentence_and_makes_nothing(
        self,
        main: ModuleType,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
        other: list[str],
        named: str,
    ) -> None:
        out = tmp_path / "refuse"
        assert main.main(["--image-buttons", *other, "--out", str(out)]) == 2
        assert f"--image-buttons does not go with {named}:" in capsys.readouterr().err
        assert not out.exists()

    def test_the_main_script_asks_the_project_for_the_pictures_and_the_judge_for_the_checks(
        self,
    ) -> None:
        source = (TOOLS / "make_qualification_disc.py").read_text(encoding="utf-8")
        assert "image_buttons=image_buttons" in source
        assert "buttons_tool.checks(job.plan, job.warnings, stream_dir)" in source


# --------------------------------------------------------------------------- #
# The checklist S
# --------------------------------------------------------------------------- #
def block() -> str:
    text = GRID.read_text(encoding="utf-8")
    return text[text.index("<!-- image-buttons -->") : text.index("<!-- /image-buttons -->")]


def intro() -> str:
    text = GRID.read_text(encoding="utf-8").split("<!-- grille -->")[0]
    return " ".join(text.split())


def rows() -> dict[str, str]:
    return {
        line.split("|")[1].strip(): " ".join(line.split())
        for line in block().splitlines()
        if re.match(r"\| S\d \|", line)
    }


class TestGrid:
    def test_the_checklist_follows_the_others_between_its_markers(self) -> None:
        text = GRID.read_text(encoding="utf-8")
        start, end = text.index("<!-- image-buttons -->"), text.index("<!-- /image-buttons -->")
        assert text.index("<!-- /subtitle-formats -->") < start < end
        assert end < text.index("## 4. After the trials")
        assert "### S. " in text[start:end]

    def test_the_eight_rows_say_that_nothing_is_tried_on_a_player_yet(self) -> None:
        lines = [line for line in block().splitlines() if re.match(r"\| S\d \|", line)]
        assert [line.split("|")[1].strip() for line in lines] == [f"S{k}" for k in range(1, 9)]
        for line in lines:
            assert line.count("|") == 7, line  # six cells, like the other tables
            assert line.split("|")[4].strip().endswith("Not tried on a player yet"), line
            assert not line.split("|")[5].strip() and not line.split("|")[6].strip(), line
        text = " ".join(block().split())
        assert "**not tried on a player yet**" in text and "since 2.2.0" in text

    def test_the_rows_are_the_ones_that_the_six_buttons_are_judged_by(self) -> None:
        found = rows()
        assert "none blank and none missing" in found["S1"] and "corners are rounded" in found["S1"]
        assert "bdmv/menu_palette.py" in found["S1"] and "raster/menus.py" in found["S1"]
        assert "blue and slate" in found["S2"] and "orange and red" in found["S2"]
        assert "green and lime" in found["S2"] and "own picture" in found["S2"]
        assert "stripes are the same" in found["S3"] and "border" in found["S3"]
        assert "plate shows between the bars" in found["S4"] and "brown" in found["S4"]
        assert "smooth" in found["S5"] and "bands" in found["S5"] and "how visible" in found["S5"]
        assert "look alike" in found["S6"] and "core/button_pictures.py" in found["S6"]
        assert "at once" in found["S7"] and "nothing blank" in found["S7"]
        assert "free text" in found["S8"] and "overscan" in found["S8"]

    def test_the_sheet_describes_the_pictures_as_the_tool_makes_them(self) -> None:
        text = " ".join(block().split())
        for wanted in (
            "**blue and slate**",
            "**green and lime**",
            "**orange and red**",
            "diagonal stripes",
            "**light grey and thin**",
            "**yellow and thick**",
            "**rose and thick**",
            "vertical bars",
            "**slate**",
            "**teal**",
            "**brown**",
            f"a checkerboard of {buttons.CELL} px squares",
            "since 2.2.0",
            "sections A to F apply as they are",
            '**"Lire le film"**',
            '**"Film en VO sous-titrée"**',
            '**"Chapitres"**',
            '**"Bonus"**',
            '**"Bonus sans sous-titres"**',
            '**"Langues (essais)"**',
        ):
            assert wanted in text, wanted
        for earlier in ("1.5.0", "1.4.0", "1.3.0", "2.0.0"):
            assert earlier not in text, earlier
        for look in buttons.LOOKS:  # every button the sheet names is one of the menu
            assert f'**"{look.label}"**' in text

    def test_the_numbers_of_the_building_paragraph_are_those_of_the_judge(self) -> None:
        text = intro()
        for wanted in (
            f"within {buttons.FLAT_MAX} levels** of what each state must show (1 measured)",
            f"the plain boxes within {buttons.FLAT_MAX} levels (1)",
            f"within {buttons.SMOOTH_MEAN:g} levels on average and {buttons.SMOOTH_MAX} at most",
            f"more than {buttons.MANY_COLOURS} colours",
            f"within {buttons.BORDER_MAX} levels",
            f"rows {buttons.ROWS[0]} to {buttons.ROWS[15]} and {buttons.ROWS[16]} to "
            f"{buttons.ROWS[-1]}",
            f"columns {buttons.COLUMNS[0]} to {buttons.COLUMNS[1] - 1}",
            f"{buttons.WIDTH} × {buttons.HEIGHT} pixels",
            f"{buttons.CELL} px squares",
            f"{buttons.BAR} px wide and {buttons.BAR} px apart",
            "about 64,000 colours",
            "palettes of at most 255 entries with the entry 255 left alone",
        ):
            assert wanted in text, wanted
        widths = [width for _, width in buttons.HIGHLIGHT]
        assert f"light grey {widths[0]} px, yellow {widths[1]} px, rose {widths[2]} px" in text

    def test_the_introduction_says_how_to_make_the_disc_and_how_not_to(self) -> None:
        text = intro()
        for wanted in (
            "`--image-buttons` makes",
            "not tried on a player yet",
            "since 2.2.0",
            "bdstyler.diagnostics",
            "without `--draft`",
            "checklist S",
            "qualification-buttons",
            "no picture file is shipped",
            "**not what a player shows**",
        ):
            assert wanted in text, wanted
        after = text.split("`--image-buttons` does not go with")[1][:300]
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
            "`--video-format 720`",
        ):
            assert other in after, other
        building = text.split("`--image-buttons` makes")[1].split("## 2. Burning")[0]
        assert "1.5.0" not in building and "1.4.0" not in building and "2.0.0" not in building

    def test_the_checklists_before_the_grid_point_at_it(self) -> None:
        text = GRID.read_text(encoding="utf-8")
        before = " ".join(text.split("<!-- grille -->")[0].split())
        # T is the frames' (#1) and U the pages' (#16): the range was "G to Q, S and T" until U
        assert "G to Q" in before and "G to Q and S to U" in before
        assert "G to P" not in before
        assert "**S** the one of a disc whose main menu shows pictures on its buttons" in before
        assert "(`--image-buttons`, not tried on a player yet)" in before
        assert "(`--subtitle-formats`, not tried on a player yet)" in before  # Q is still there
        landmarks = text.split("### A. Recognition")[0]
        assert "`--image-buttons`" in landmarks and "(section S)" in landmarks

    def test_the_part_after_the_trials_has_its_paragraph(self) -> None:
        text = GRID.read_text(encoding="utf-8")
        assert "* **S1 to S8** (`--image-buttons` disc)" in text
        assert (
            text.index("* **Q1 to Q7**") < text.index("* **S1 to S8**") < text.index("* **I1, I2**")
        )
        assert text.index("* **O1") < text.index("* **P1") < text.index("* **Q1 to Q7**")
        paragraph = " ".join(text.split("* **S1 to S8**")[1].split("* **I1, I2**")[0].split())
        for wanted in (
            "core/qualification_buttons.py",
            "bdmv/menu_palette.py",
            "raster/menus.py",
            "raster/canvas.py",
            "gui/painting.py",
            "palette",
            "**S5** is not a failure either way",
            "not tried on a player yet",
        ):
            assert wanted in paragraph, wanted
        for path in re.findall(r"`((?:bdmv|raster|gui|core)/[a-z_]+\.py)", paragraph):
            assert (ROOT / "src" / "bdstyler" / path).is_file(), path
