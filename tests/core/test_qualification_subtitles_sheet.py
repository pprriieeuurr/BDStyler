"""The options of ``--subtitle-look``, the checklist O of ``docs/QUALIFICATION.md``, the documents
that name the disc, and the pure parts of ``tools/qualification_subtitles.py``.

The project and the judge are in ``test_qualification_subtitles.py`` and
``test_qualification_subtitles_judge.py``; what needs ffmpeg is in
``tests/integration/test_qualification_subtitles.py``. What a player makes of the disc is only said
as a sentence ("Not tried on a player yet"): nothing of it was tried.
"""

from __future__ import annotations

import argparse
import ast
import re
from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from bdstyler.bdmv import subtitle_look as plan_notes
from bdstyler.bdmv.plan import DiscPlan, compile_project
from bdstyler.core import qualification as q
from bdstyler.core import qualification_subtitles as looks
from bdstyler.core.subtitle_look import subtitle_style
from bdstyler.models import FPS_23_976, DiscSettings
from bdstyler.raster import subtitles as raster
from bdstyler.subtitle_layout import text_width
from bdstyler.subtitles import parse_srt, screens

from .qualification_subtitles_support import LOW, looks_disc, reading, shot
from .qualification_support import load_tool, make_sources, media

pytest.importorskip("bdmvkit.pgs")

ROOT = Path(__file__).resolve().parents[2]
GRID = ROOT / "docs" / "QUALIFICATION.md"
TOOLS = ROOT / "tools"


@pytest.fixture
def tool(monkeypatch: pytest.MonkeyPatch) -> Iterator[ModuleType]:
    """``tools/qualification_subtitles.py``, loaded by its path; nothing stays in
    ``sys.modules``.
    """
    yield from load_tool(monkeypatch, "qualification_subtitles.py")


@pytest.fixture
def sources(tmp_path: Path) -> q.QualificationSources:
    return replace(make_sources(tmp_path), cadence=None)


def plan_of(sources: q.QualificationSources, **options: Any) -> DiscPlan:
    return compile_project(q.build_project(sources, **media(sources, FPS_23_976), **options))


# --------------------------------------------------------------------------- #
# The options
# --------------------------------------------------------------------------- #
def parsed(tool: ModuleType, *arguments: str) -> argparse.Namespace:
    """The options of the tool that ``--subtitle-look`` meets, as the main script declares them."""
    parser = argparse.ArgumentParser()
    for name in ("copy", "music", "interlaced", "fields", "keep-audio", "loudness"):
        parser.add_argument(f"--{name}", action="store_true")
    parser.add_argument("--cadence", choices=["25", "29.97"])
    parser.add_argument("--video-format", choices=["1080", "720"], default="1080")
    tool.add_arguments(parser)
    return parser.parse_args(arguments)


class TestOptions:
    def test_the_default_is_the_disc_that_it_always_was(self, tool: ModuleType) -> None:
        args = parsed(tool)
        assert tool.selected(args) is None and tool.refusal(args) is None

    @pytest.mark.parametrize("key", ["low", "high"])
    def test_the_option_names_the_disc_that_it_asks_for(self, tool: ModuleType, key: str) -> None:
        assert tool.selected(parsed(tool, "--subtitle-look", key)) == key

    def test_any_other_margin_is_refused_by_the_parser(
        self, tool: ModuleType, capsys: pytest.CaptureFixture[str]
    ) -> None:
        for bad in ("middle", "normal", ""):
            with pytest.raises(SystemExit):
                parsed(tool, "--subtitle-look", bad)
        assert "invalid choice" in capsys.readouterr().err

    def test_the_option_without_its_margin_is_refused_by_the_parser(self, tool: ModuleType) -> None:
        with pytest.raises(SystemExit):
            parsed(tool, "--subtitle-look")

    def test_the_option_alone_is_not_refused(self, tool: ModuleType) -> None:
        assert (
            tool.refusal(parsed(tool, "--subtitle-look", "low", "--video-format", "1080")) is None
        )

    def test_nothing_is_refused_without_the_option(self, tool: ModuleType) -> None:
        args = parsed(tool, "--copy", "--music", "--loudness", "--cadence", "25")
        assert tool.refusal(args) is None

    @pytest.mark.parametrize(
        ("other", "named"),
        [
            (["--copy"], "--copy"), (["--music"], "--music"),
            (["--interlaced"], "--interlaced"), (["--fields"], "--fields"),
            (["--keep-audio"], "--keep-audio"), (["--loudness"], "--loudness"),
            (["--cadence", "25"], "--cadence"), (["--cadence", "29.97"], "--cadence"),
            (["--video-format", "720"], "--video-format 720"),
        ],
    )  # fmt: skip
    def test_each_option_it_does_not_go_with_is_named(
        self, tool: ModuleType, other: list[str], named: str
    ) -> None:
        why = tool.refusal(parsed(tool, "--subtitle-look", "high", *other))
        assert why is not None and f"--subtitle-look does not go with {named}:" in why
        assert "a look of their own" in why and "must be tried alone" in why

    def test_the_first_option_found_is_the_one_named(self, tool: ModuleType) -> None:
        why = tool.refusal(parsed(tool, "--subtitle-look", "low", "--loudness", "--copy"))
        assert why is not None and "does not go with --copy:" in why
        why = tool.refusal(
            parsed(tool, "--subtitle-look", "low", "--video-format", "720", "--loudness")
        )
        assert why is not None and "does not go with --loudness:" in why

    def test_the_help_names_the_margins_and_what_it_does_not_go_with(
        self, tool: ModuleType, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("COLUMNS", "500")  # argparse would break "--video-format" at a hyphen
        parser = argparse.ArgumentParser()
        tool.add_arguments(parser)
        text = " ".join(parser.format_help().split())
        for wanted in ("low", "high", "--copy", "--music", "--interlaced", "--fields",
                       "--cadence", "--keep-audio", "--loudness", "--video-format 720",
                       "not tried on a player", "experimental"):  # fmt: skip
            assert wanted in text, wanted

    def test_the_margins_are_the_discs_of_the_core(self, tool: ModuleType) -> None:
        parser = argparse.ArgumentParser()
        tool.add_arguments(parser)
        (action,) = [a for a in parser._actions if a.dest == "subtitle_look"]
        assert tuple(action.choices or ()) == looks.KEYS


# --------------------------------------------------------------------------- #
# The tool's own numbers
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
    def test_the_codes_of_the_warnings_are_the_plans_but_written_out_in_the_tool(
        self, tool: ModuleType
    ) -> None:
        assert (
            tool.BOX_NOTE
            == plan_notes.SUBTITLE_BOX_EXPERIMENTAL
            == "disc.subtitle_box_experimental"
        )
        assert (
            tool.IGNORED_NOTE == plan_notes.SUBTITLE_LOOK_IGNORED == "title.subtitle_look_ignored"
        )
        source = (TOOLS / "qualification_subtitles.py").read_text(encoding="utf-8")
        assert re.search(r'^BOX_NOTE = "disc\.subtitle_box_experimental"$', source, re.MULTILINE)
        assert re.search(r'^IGNORED_NOTE = "title\.subtitle_look_ignored"$', source, re.MULTILINE)

    def test_the_tool_shares_no_code_with_the_writer_that_it_judges(self) -> None:
        names = imported(TOOLS / "qualification_subtitles.py")
        assert not {n for n in names if n.startswith("bdstyler.encoders")}
        allowed = {"bdstyler.bdmv.plan", "bdstyler.bdmv.plan.DiscPlan"}
        assert not {n for n in names if n.startswith("bdstyler.bdmv.") and n not in allowed}
        assert not {n for n in names if n.startswith("bdstyler.gui") or "PySide6" in n}
        assert not {n for n in names if n.startswith("bdstyler.raster")}
        assert "bdmvkit" in names or "bdmvkit.pgs" in names  # the independent reader

    def test_the_markers_of_the_sheet_are_those_of_the_grid(self, tool: ModuleType) -> None:
        assert (tool.START, tool.END) == ("<!-- subtitle-look -->", "<!-- /subtitle-look -->")
        text = GRID.read_text(encoding="utf-8")
        assert text.count(tool.START) == text.count(tool.END) == 1

    @pytest.mark.parametrize("key", ["low", "high"])
    def test_the_banner_of_the_sheet(self, tool: ModuleType, key: str) -> None:
        banner = tool.banner(key)
        text = " ".join(banner)
        for wanted in (f"`--subtitle-look {key}`", "not tried on a player yet", "since 1.5.0",
                       "experimental", "yellow and larger", "checklist O", "thick outline",
                       f"{looks.look_of(key).gap} px"):  # fmt: skip
            assert wanted in text, wanted
        assert banner[-1] == ""  # a blank line before what follows
        assert "1.4.0" not in text and "1.3.0" not in text


# --------------------------------------------------------------------------- #
# Reading a clip back
# --------------------------------------------------------------------------- #
class TestExtract:
    def test_the_stream_is_taken_out_of_the_clip_by_its_pid_and_copied(
        self, tool: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        asked: list[list[str]] = []

        def fake_run(command: list[str], **options: Any) -> str:
            asked.append(command)
            Path(command[-1]).write_bytes(b"PG-stream")
            return ""

        monkeypatch.setattr(tool, "tool", lambda name: name)
        monkeypatch.setattr(tool, "run", fake_run)
        assert tool.extract(tmp_path / "00001.m2ts", 0x1201, tmp_path) == b"PG-stream"
        (command,) = asked
        assert command[0] == "ffmpeg" and "-nostdin" in command
        assert command[command.index("-map") + 1] == "0:#0x1201"
        assert command[command.index("-c:s") + 1] == "copy"
        assert command[command.index("-f") + 1] == "sup"
        assert command[command.index("-i") + 1] == str(tmp_path / "00001.m2ts")
        assert Path(command[-1]).parent == tmp_path and Path(command[-1]).suffix == ".sup"

    def test_a_stream_that_is_not_one_fails_with_the_clip_and_the_pid(
        self, tool: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(tool, "extract", lambda clip, pid, folder: b"not a sup file")
        with pytest.raises(tool.QualificationError, match=r"0x1200 of 00001\.m2ts cannot be read"):
            tool.read_track(tmp_path / "00001.m2ts", 0x1200, tmp_path)

    def test_a_clip_that_ffmpeg_cannot_read_fails_with_what_ffmpeg_said(
        self, tool: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def broken(command: list[str], **options: Any) -> str:
            raise tool.QualificationError(
                "ffmpeg failed: Stream map '0:#0x1200' matches no streams"
            )

        monkeypatch.setattr(tool, "tool", lambda name: name)
        monkeypatch.setattr(tool, "run", broken)
        with pytest.raises(tool.QualificationError, match="matches no streams"):
            tool.read_track(tmp_path / "00001.m2ts", 0x1200, tmp_path)

    def test_the_three_tracks_are_read_in_the_order_of_the_movie(
        self, tool: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        pids: list[int] = []

        def fake(clip: Path, pid: int, folder: Path) -> looks.Reading:
            pids.append(pid)
            assert folder.is_dir()
            return reading(shot())

        monkeypatch.setattr(tool, "read_track", fake)
        assert len(tool.read_tracks(tmp_path / "00001.m2ts")) == 3
        assert pids == [0x1200, 0x1201, 0x1202]


class TestChecks:
    @pytest.fixture
    def good(self) -> list[looks.Reading]:
        return [
            reading(shot(), shot(y=60, height=120)),
            reading(shot(y=880, height=140), cb=24),
            reading(shot(box=0, black=500)),
        ]

    def test_every_check_of_the_pictures_follows_the_one_that_says_they_were_read(
        self,
        tool: ModuleType,
        sources: q.QualificationSources,
        good: list[looks.Reading],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        monkeypatch.setattr(tool, "read_tracks", lambda clip: good)
        found = tool.checks(plan_of(sources, subtitle_look="low"), Path("00001.m2ts"), "low")
        assert [c.ok for c in found] == [True] * 8
        assert found[0].name.startswith("the subtitle tracks of the movie are read back")
        assert found[0].detail == "FR 2, EN 1, DE 1"
        assert [c.name for c in found[1:7]] == [v.name for v in looks.judge(*good, LOW)]
        assert found[-1].name.startswith("the plan announces the box")

    def test_the_key_chooses_the_margin_that_is_judged(
        self,
        tool: ModuleType,
        sources: q.QualificationSources,
        good: list[looks.Reading],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        monkeypatch.setattr(tool, "read_tracks", lambda clip: good)
        plan = plan_of(sources, subtitle_look="high")
        found = tool.checks(plan, Path("00001.m2ts"), "high")
        assert [c.ok for c in found] == [True, True, True, False, True, True, True, True]
        assert "(high)" in found[3].name

    def test_a_clip_that_cannot_be_read_fails_one_check_and_the_plan_is_still_judged(
        self, tool: ModuleType, sources: q.QualificationSources, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def broken(clip: Path) -> list[looks.Reading]:
            raise tool.QualificationError("no clip here")

        monkeypatch.setattr(tool, "read_tracks", broken)
        found = tool.checks(plan_of(sources, subtitle_look="low"), Path("00001.m2ts"), "low")
        assert [(c.name, c.ok) for c in found] == [
            ("the subtitle tracks of the movie are read back", False),
            ("the plan announces the box (experimental) and the track that keeps its look", True),
        ]
        assert found[0].detail == "no clip here"

    def test_an_unknown_key_is_refused_before_anything_is_read(
        self, tool: ModuleType, sources: q.QualificationSources, good: list[looks.Reading],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:  # fmt: skip
        monkeypatch.setattr(tool, "read_tracks", lambda clip: good)
        with pytest.raises(ValueError, match="unknown look of the subtitles"):
            tool.checks(plan_of(sources), Path("00001.m2ts"), "middle")


class TestAnnounced:
    def test_the_disc_announces_the_box_once_and_the_german_track_once(
        self, tool: ModuleType, sources: q.QualificationSources
    ) -> None:
        check = tool.check_announced(plan_of(sources, subtitle_look="low"))
        assert check.ok, check.detail
        assert check.detail == (
            "title.subtitle_look_ignored (Film d'essai): 1, disc.subtitle_box_experimental: 1"
        )

    def test_a_disc_made_with_the_default_look_announces_nothing_and_fails(
        self, tool: ModuleType, sources: q.QualificationSources
    ) -> None:
        check = tool.check_announced(plan_of(sources))
        assert not check.ok and check.detail == "no warning"

    def test_the_box_alone_is_not_enough(
        self, tool: ModuleType, sources: q.QualificationSources
    ) -> None:
        project = q.build_project(sources, **media(sources, FPS_23_976))
        project.disc = replace(project.disc, subtitle_box=True)
        check = tool.check_announced(compile_project(project))
        assert not check.ok and check.detail == "disc.subtitle_box_experimental: 1"

    def test_the_german_track_alone_is_not_enough(
        self, tool: ModuleType, sources: q.QualificationSources
    ) -> None:
        project = q.build_project(sources, **media(sources, FPS_23_976), subtitle_look="low")
        project.disc = replace(project.disc, subtitle_box=False)
        check = tool.check_announced(compile_project(project))
        assert not check.ok and check.detail == "title.subtitle_look_ignored (Film d'essai): 1"

    def test_a_warning_twice_or_for_another_track_fails(
        self, tool: ModuleType, sources: q.QualificationSources
    ) -> None:
        plan = plan_of(sources, subtitle_look="low")
        ignored = next(w for w in plan.warnings if w.code == tool.IGNORED_NOTE)
        twice = replace(plan, warnings=[*plan.warnings, ignored])
        assert not tool.check_announced(twice).ok
        other = replace(ignored, message=ignored.message.replace(" 3 ", " 2 "))
        moved = replace(plan, warnings=[other if w is ignored else w for w in plan.warnings])
        assert not tool.check_announced(moved).ok

    def test_a_warning_of_the_second_title_is_not_the_movie_s(
        self, tool: ModuleType, sources: q.QualificationSources
    ) -> None:
        plan = plan_of(sources, subtitle_look="low")
        ignored = next(w for w in plan.warnings if w.code == tool.IGNORED_NOTE)
        elsewhere = replace(ignored, title_id=plan.titles[1].source_id)
        moved = replace(plan, warnings=[elsewhere if w is ignored else w for w in plan.warnings])
        check = tool.check_announced(moved)
        assert not check.ok and "Bonus" in check.detail


# --------------------------------------------------------------------------- #
# The checklist O
# --------------------------------------------------------------------------- #
def block() -> str:
    text = GRID.read_text(encoding="utf-8")
    return text[text.index("<!-- subtitle-look -->") : text.index("<!-- /subtitle-look -->")]


def intro() -> str:
    text = GRID.read_text(encoding="utf-8").split("<!-- grille -->")[0]
    return " ".join(text.split())


class TestGrid:
    def test_the_checklist_follows_the_others_between_its_markers(self) -> None:
        text = GRID.read_text(encoding="utf-8")
        start, end = text.index("<!-- subtitle-look -->"), text.index("<!-- /subtitle-look -->")
        assert text.index("<!-- /loudness -->") < start < end < text.index("## 4. After the trials")
        assert text.count("<!-- subtitle-look -->") == text.count("<!-- /subtitle-look -->") == 1
        assert "### O. " in text[start:end]

    def test_the_six_rows_say_that_nothing_is_tried_on_a_player_yet(self) -> None:
        rows = [line for line in block().splitlines() if re.match(r"\| O\d \|", line)]
        assert [row.split("|")[1].strip() for row in rows] == [f"O{k}" for k in range(1, 7)]
        for row in rows:
            assert row.count("|") == 7, row  # six cells, like the other tables
            assert row.split("|")[4].strip().endswith("Not tried on a player yet"), row
            assert not row.split("|")[5].strip() and not row.split("|")[6].strip(), row
        assert "**not tried on a player yet**" in block()

    def test_the_rows_are_the_ones_that_the_look_is_judged_by(self) -> None:
        rows = {
            line.split("|")[1].strip(): " ".join(line.split()) for line in block().splitlines()
            if re.match(r"\| O\d \|", line)
        }  # fmt: skip
        assert "boxed subtitles on time, the box fully drawn, no flash" in rows["O1"]
        assert "the thick outline" in rows["O2"]
        assert "the margin" in rows["O3"] and "60 px" in rows["O3"] and "120 px" in rows["O3"]
        assert "a look of its own for a track" in rows["O4"] and "track 3" in rows["O4"]
        assert "clearing" in rows["O5"] and "nothing of the box stays" in rows["O5"]
        assert "free text" in rows["O6"] and "overscan" in rows["O6"]

    @staticmethod
    def rows_of(blocks: Any, disc: DiscSettings, fonts: Path) -> int:
        """How many rows the renderer without Qt wraps the lines of ``blocks`` to."""
        style = subtitle_style(disc)
        width = text_width(None, style)  # the blocks of a cue have no place of their own
        return sum(
            len(raster._rows(line, style, fonts, width)) for block in blocks for line in block.lines
        )

    def test_no_4_is_three_rows_with_the_box_and_without_it_as_the_sheet_says(
        self, bundled_fonts: Path
    ) -> None:
        """The cue says "deux lignes centrées", but at the usual size its last word goes to a third
        row, on the disc with the usual look as on the discs with the box: a tester who sees three
        rows must have been told so, not take them for a defect of the box.
        """
        (shown,) = [each for each in screens(parse_srt(q.film_subtitles_fr(q.FULL)).cues)
                    if each.start == 35.0]  # fmt: skip
        assert self.rows_of(shown.blocks, DiscSettings(), bundled_fonts) == 3
        for key in looks.LOOKS:
            assert self.rows_of(shown.blocks, looks_disc(key), bundled_fonts) == 3, key
        row = next(each for each in block().splitlines() if each.startswith("| O1 |"))
        row = " ".join(row.split())
        assert "**three rows**" in row and "no. 4, in three rows" in row
        assert "with the box or without it" in row

    def test_the_box_narrows_the_lines_so_that_a_line_may_need_one_more_row(
        self, bundled_fonts: Path
    ) -> None:
        """What the documents say of the box: its padding is taken from the room of the text on
        each side, so a line that just fitted in one row takes two, and none takes fewer.
        """
        counts = []
        for width in range(80):  # the last word grows a letter at a time, 12 pixels or so
            text = " ".join(["mmmm"] * 7) + " " + "i" * width
            (shown,) = screens(parse_srt(f"1\n00:00:00,000 --> 00:00:01,000\n{text}\n").cues)
            counts.append(
                (
                    self.rows_of(shown.blocks, DiscSettings(), bundled_fonts),
                    self.rows_of(shown.blocks, DiscSettings(subtitle_box=True), bundled_fonts),
                )
            )
        assert all(plain <= boxed for plain, boxed in counts)
        assert (1, 2) in counts

    def test_the_box_is_called_experimental_where_the_disc_is_described(self) -> None:
        text = " ".join(block().split())
        assert "**experimental**" in text
        assert "no player was tried" in text
        assert "title.subtitle_look_ignored" in text
        assert "sections A to F apply as they are" in text

    def test_the_numbers_of_the_checklist_are_those_of_the_judge(self) -> None:
        text = " ".join(block().split()) + " " + intro()
        for look in looks.LOOKS.values():
            assert f"{look.gap} px" in text, look
        for wanted in (f"{looks.BOXED:.0%}".replace("%", " %"), f"{looks.THICK:g}",
                       f"within {looks.EDGE_TOLERANCE} px",
                       f"{round(looks.SAFE_AREA * looks.FRAME[1])} px",
                       f"{looks.LARGER:g} times"):  # fmt: skip
            assert wanted in text, wanted

    def test_the_introduction_says_how_to_make_the_disc_and_how_not_to(self) -> None:
        text = intro()
        assert "`--subtitle-look low` and `--subtitle-look high`" in text
        for wanted in ("not tried on a player yet", "experimental", "bdmvkit.pgs.decode",
                       "without `--draft`", "checklist O", "qualification-look-low",
                       "qualification-look-high", "title safe area"):  # fmt: skip
            assert wanted in text, wanted
        after = text.split("`--subtitle-look` does not go with")[1][:260]
        for other in ("`--copy`", "`--music`", "`--interlaced`", "`--fields`", "`--cadence`",
                      "`--keep-audio`", "`--loudness`", "`--video-format 720`"):  # fmt: skip
            assert other in after, other
        building = text.split("`--subtitle-look low` and")[1].split("## 2. Burning")[0]
        assert "1.4.0" not in building and "1.2.0" not in building

    def test_the_checklists_before_the_grid_point_at_it(self) -> None:
        text = GRID.read_text(encoding="utf-8")
        before = " ".join(text.split("<!-- grille -->")[0].split())
        assert (
            "G to Q and S" in before
            and "**O** the one of a disc whose subtitles have a box" in before
        )
        landmarks = text.split("### A. Recognition")[0]
        assert "`--subtitle-look`" in landmarks and "(section O)" in landmarks

    def test_the_part_after_the_trials_has_its_paragraph(self) -> None:
        text = GRID.read_text(encoding="utf-8")
        assert "* **O1 to O6** (`--subtitle-look` disc)" in text
        assert text.index("* **N1 to N5**") < text.index("* **O1 to O6**")
        assert text.index("* **O1 to O6**") < text.index("* **I1, I2**")
        paragraph = " ".join(text.split("* **O1 to O6**")[1].split("* **I1, I2**")[0].split())
        for wanted in ("size of the object", "palette", "entry 9", "194.4 ms", "overscan"):
            assert wanted in paragraph, wanted
