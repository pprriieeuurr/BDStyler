"""The options of ``--subtitle-formats``, checklist Q of ``docs/QUALIFICATION.md``, the documents
that name the disc, and the parts of ``tools/qualification_formats.py`` that need no ffmpeg.

The project, the files and the numbers are in ``test_qualification_formats.py`` and the judge in
``test_qualification_formats_judge.py``; what needs ffmpeg is in
``tests/integration/test_qualification_formats.py``. What a player makes of the tracks is only said
as a sentence ("Not tried on a player yet"): nothing of it was tried, and what a player shows of a
forced track while the subtitles are off is the open point of the sheet (Q5).
"""

from __future__ import annotations

import argparse
import ast
import re
from collections.abc import Iterator
from dataclasses import replace
from datetime import datetime
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from bdstyler.bdmv import subtitle_notes
from bdstyler.bdmv.plan import DiscPlan, compile_project
from bdstyler.core import qualification as q
from bdstyler.core import qualification_formats as formats

from ..integration.qualification_tools_support import loaded_tool
from .qualification_formats_support import Studio, project_of, sources_in, without_options
from .qualification_support import load_tool

kit = pytest.importorskip("bdmvkit.pgs")

ROOT = Path(__file__).resolve().parents[2]
GRID = ROOT / "docs" / "QUALIFICATION.md"
TOOLS = ROOT / "tools"
OTHERS = ("copy", "music", "interlaced", "fields", "keep-audio", "loudness", "bitmap-subtitles")


@pytest.fixture
def tool(monkeypatch: pytest.MonkeyPatch) -> Iterator[ModuleType]:
    """``tools/qualification_formats.py``, loaded by its path; nothing stays in ``sys.modules``."""
    pytest.importorskip("PySide6.QtGui")
    yield from load_tool(monkeypatch, "qualification_formats.py")


@pytest.fixture
def sources(tmp_path: Path, tool: ModuleType) -> q.QualificationSources:
    return sources_in(tmp_path, tool)


def plan_of(sources: q.QualificationSources, **options: Any) -> DiscPlan:
    return compile_project(project_of(sources, **options))


# --------------------------------------------------------------------------- #
# The options
# --------------------------------------------------------------------------- #
def parsed(tool: ModuleType, *arguments: str) -> argparse.Namespace:
    """The options that ``--subtitle-formats`` meets, as the main script declares them."""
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
        args = parsed(tool, "--subtitle-formats", "--video-format", "1080")
        assert tool.selected(args) is True and tool.refusal(args) is None

    def test_nothing_is_refused_without_the_option(self, tool: ModuleType) -> None:
        args = parsed(tool, "--copy", "--music", "--loudness", "--cadence", "25")
        assert tool.refusal(args) is None

    @pytest.mark.parametrize(
        ("other", "named"),
        [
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
            (["--video-format", "720"], "--video-format 720"),
        ],
    )
    def test_each_option_it_does_not_go_with_is_named(
        self, tool: ModuleType, other: list[str], named: str
    ) -> None:
        why = tool.refusal(parsed(tool, "--subtitle-formats", *other))
        assert why is not None and f"--subtitle-formats does not go with {named}:" in why
        assert "four subtitle files" in why and "must be tried alone" in why

    def test_the_first_option_found_is_the_one_named(self, tool: ModuleType) -> None:
        why = tool.refusal(parsed(tool, "--subtitle-formats", "--loudness", "--copy"))
        assert why is not None and "does not go with --copy:" in why
        why = tool.refusal(
            parsed(tool, "--subtitle-formats", "--video-format", "720", "--bitmap-subtitles")
        )
        assert why is not None and "does not go with --bitmap-subtitles:" in why

    def test_the_help_says_what_it_is_and_what_it_does_not_go_with(
        self, tool: ModuleType, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("COLUMNS", "500")  # argparse would break "--video-format" at a hyphen
        parser = argparse.ArgumentParser()
        tool.add_arguments(parser)
        text = " ".join(parser.format_help().split())
        for wanted in (
            "--subtitle-formats",
            "ASS",
            "WebVTT",
            "SRT",
            "forced",
            "experimental",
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
            "--video-format 720",
        ):
            assert wanted in text, wanted


class TestTheOtherVariantsAreNotTouched:
    """The main script refuses ``--subtitle-formats`` with every other variant through its own
    function: none of the others knows it, and none of them refuses on its own account more."""

    @pytest.mark.parametrize("module", ["qualification_bitmap.py", "qualification_subtitles.py"])
    def test_a_variant_that_does_not_know_it_does_not_refuse_it(self, module: str) -> None:
        args = argparse.Namespace(subtitle_formats=True, bitmap_subtitles=True, subtitle_look="low")
        args.copy = args.music = args.interlaced = args.fields = False
        args.keep_audio = args.loudness = False
        args.cadence, args.video_format = None, "1080"
        for tool in loaded_tool(module):
            assert tool.refusal(args) is None or "subtitle-formats" not in tool.refusal(args)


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
        assert tool.STYLES_NOTE == subtitle_notes.SUBTITLE_STYLES_EXPERIMENTAL
        assert tool.FORCED_NOTE == subtitle_notes.SUBTITLE_FORCED_EXPERIMENTAL
        assert set(tool.NOT_WANTED) == {
            subtitle_notes.SUBTITLE_STYLES_SIMPLIFIED,
            subtitle_notes.SUBTITLE_KEEP_STYLES_IGNORED,
            subtitle_notes.SUBTITLE_FORCED_IGNORED,
        }
        source = (TOOLS / "qualification_formats.py").read_text(encoding="utf-8")
        for code in (tool.STYLES_NOTE, tool.FORCED_NOTE, *tool.NOT_WANTED):
            assert f'"{code}"' in source

    def test_the_tool_does_not_use_what_it_judges_to_make_its_sources_or_to_read_them(self) -> None:
        names = imported(TOOLS / "qualification_formats.py")
        writing = (
            "bdstyler.bdmv.pgs",
            "bdstyler.bdmv.pgs_bitmap",
            "bdstyler.core.pipeline",
            "bdstyler.core.subtitle_streams",
            "bdstyler.subtitle_ass",
            "bdstyler.subtitle_vtt",
            "bdstyler.subtitle_files",
            "bdstyler.encoders",
        )
        assert not {n for n in names if n.startswith(writing)}
        assert not {n for n in names if n.startswith("bdstyler.gui") or "PySide6" in n}
        assert "bdmvkit" in names or "bdmvkit.pgs" in names  # the independent reader

    def test_the_judge_imports_only_the_models_the_judges_and_the_track_it_adds(self) -> None:
        names = imported(ROOT / "src" / "bdstyler" / "core" / "qualification_formats.py")
        ours = {n for n in names if n.startswith("bdstyler")}
        assert ours <= {
            "bdstyler.core.qualification_bitmap",
            "bdstyler.core.qualification_bitmap.chroma",
            "bdstyler.core.qualification_subtitles",
            "bdstyler.core.qualification_subtitles.Verdict",
            "bdstyler.core.tracks",
            "bdstyler.core.tracks.subtitle_file_track",
            "bdstyler.models",
            *{
                f"bdstyler.models.{n}"
                for n in ("FPS_23_976", "AudioMode", "EncodingMode", "Project", "VideoFormat")
            },
        }
        assert not {n for n in names if n in ("bdmvkit", "subprocess", "PySide6")}

    def test_the_markers_of_the_sheet_are_those_of_the_grid(self, tool: ModuleType) -> None:
        assert (tool.START, tool.END) == ("<!-- subtitle-formats -->", "<!-- /subtitle-formats -->")
        text = GRID.read_text(encoding="utf-8")
        assert text.count(tool.START) == text.count(tool.END) == 1

    def test_the_names_the_checks_give_the_tracks(self, tool: ModuleType) -> None:
        assert tool.PG_NAMES == {
            0x1203: "ASS (file)",
            0x1204: "VTT (file)",
            0x1205: "OFFSET (file)",
            0x1206: "FORCED (file)",
        }
        assert tool.SHOWN == [
            (3, "ASS (file)"),
            (4, "VTT (file)"),
            (5, "OFFSET (file)"),
            (6, "FORCED (file)"),
        ]

    def test_the_languages_are_the_ones_the_playlist_check_knows_of(self, tool: ModuleType) -> None:
        assert tool.FILM_LANGUAGES == ["fre", "eng", "fre", "eng", "ger", "fre"]
        known = {"fre", "eng", "ger"}
        assert [t.language for t in formats.TRACKS if t.language in known] == ["fre"]

    def test_the_banner_of_the_sheet(self, tool: ModuleType) -> None:
        banner = tool.banner()
        text = " ".join(banner)
        for wanted in (
            "`--subtitle-formats`",
            "not tried on a player yet",
            "since 1.5.0",
            "experimental",
            "ASS",
            "WebVTT",
            "1500 ms",
            "forced",
            "checklist Q",
            "track 4",
            "track 7",
        ):
            assert wanted in text, wanted
        assert banner[-1] == ""  # a blank line before what follows
        assert "1.4.0" not in text and "1.3.0" not in text


# --------------------------------------------------------------------------- #
# The small parts of the tool
# --------------------------------------------------------------------------- #
class TestTheTexts:
    def test_a_cue_says_its_track_its_number_and_its_time(self, tool: ModuleType) -> None:
        assert tool.head("ASS", 3, 17) == "ASS n° 3 — prévu à 0:17"
        assert tool.head("OFFSET", 6, 35.0) == "OFFSET n° 6 — prévu à 0:35"

    def test_an_srt_file_is_numbered_from_one_with_commas_and_the_hours(
        self, tool: ModuleType
    ) -> None:
        text = tool.srt([(1.5, 3661.25, "a"), (4.0, 5.0, "b\nc")])
        assert (
            text
            == "1\n00:00:01,500 --> 01:01:01,250\na\n\n2\n00:00:04,000 --> 00:00:05,000\nb\nc\n"
        )

    def test_a_time_is_rounded_to_the_millisecond_not_cut(self, tool: ModuleType) -> None:
        text = tool.srt([(0.0016, 2.9996, "a")])
        assert "00:00:00,002 --> 00:00:03,000" in text

    def test_the_times_of_a_webvtt_file_may_leave_the_hours_out(self, tool: ModuleType) -> None:
        assert tool._vtt_time(5.0, hours=False) == "00:05.000"
        assert tool._vtt_time(5.0, hours=True) == "00:00:05.000"
        assert tool._vtt_time(3725.5, hours=True) == "01:02:05.500"

    def test_the_cues_five_and_five_bis_of_the_ass_file_have_the_same_times(
        self, tool: ModuleType
    ) -> None:
        events = [line for line in tool.ass_text().splitlines() if line.startswith("Dialogue")]
        assert len(events) == 7
        assert (
            events[4].split(",")[1:3] == events[5].split(",")[1:3] == ["0:00:29.00", "0:00:33.00"]
        )

    def test_the_ass_script_is_the_picture_the_judge_computes_with(self, tool: ModuleType) -> None:
        text = tool.ass_text()
        assert f"PlayResX: {formats.SCRIPT[0]}\nPlayResY: {formats.SCRIPT[1]}" in text
        assert f",{formats.LEFT_MARGIN},10,{formats.TOP_MARGIN},1" in text  # the style on the left
        assert f",10,{formats.RIGHT_MARGIN},{formats.TOP_MARGIN},1" in text  # and on the right
        assert f"\\pos({formats.POINT_AT[0]},{formats.POINT_AT[1]})" in text

    def test_the_colors_of_the_styles_are_written_with_their_alpha_and_in_blue_green_red(
        self, tool: ModuleType
    ) -> None:
        text = tool.ass_text()
        assert "Style: Gauche,Arial,24,&H0000FFFF," in text  # yellow
        assert "Style: Droite,Arial,24,&H00FFFF00," in text  # cyan
        assert "Style: Default,Arial,24,&H00FFFFFF," in text  # white


# --------------------------------------------------------------------------- #
# Reading the clip back
# --------------------------------------------------------------------------- #
@pytest.fixture(scope="module")
def made(
    tmp_path_factory: pytest.TempPathFactory, bundled_fonts: Path
) -> tuple[Studio, dict[str, formats.Reading]]:
    folder = tmp_path_factory.mktemp("formats-sheet")
    for tool in loaded_tool("qualification_formats.py"):
        sources = sources_in(folder, tool)
    studio = Studio(folder, bundled_fonts)
    return studio, studio.readings(project_of(sources))


class TestReadingAClip:
    def test_a_stream_that_is_not_one_fails_with_where_it_was(self, tool: ModuleType) -> None:
        with pytest.raises(tool.QualificationError, match=r"the stream 0x1203 cannot be read"):
            tool.decode(b"not a sup file", "the stream 0x1203")

    def test_a_stream_with_nothing_in_it_reads_as_nothing(self, tool: ModuleType) -> None:
        found = tool.decode(b"", "an empty one")
        assert found.pictures == () and (found.colours, found.objects) == (0, 0)

    def test_the_seven_tracks_are_taken_out_of_the_clip_by_their_pids_and_read(
        self,
        tool: ModuleType,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        made: tuple[Studio, dict[str, formats.Reading]],
    ) -> None:
        studio, readings = made
        streams = {pid: studio.streams[name] for pid, name in (*formats.PLAIN, *_by_pid())}
        asked: list[tuple[Path, int]] = []

        def extract(clip: Path, pid: int, folder: Path) -> bytes:
            asked.append((clip, pid))
            assert folder.is_dir()
            return streams[pid]

        monkeypatch.setattr(tool, "extract", extract)
        monkeypatch.setattr(tool, "video_start", lambda clip: 0.0)
        found = tool.read_tracks(tmp_path / "00001.m2ts")
        pids = [0x1200, 0x1201, 0x1202, 0x1203, 0x1204, 0x1205, 0x1206]
        assert asked == [(tmp_path / "00001.m2ts", pid) for pid in pids]
        assert list(found) == list(readings) == ["FR", "EN", "DE", "ASS", "VTT", "OFFSET", "FORCED"]
        assert found == readings

    def test_the_times_are_counted_from_the_start_of_the_picture_of_the_clip(
        self,
        tool: ModuleType,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        made: tuple[Studio, dict[str, formats.Reading]],
    ) -> None:
        studio, _ = made
        monkeypatch.setattr(tool, "extract", lambda clip, pid, folder: studio.streams["FORCED"])
        monkeypatch.setattr(tool, "video_start", lambda clip: 1.25)
        found = tool.read_tracks(tmp_path / "00001.m2ts")["FORCED"]
        assert [p.start for p in found.pictures] == pytest.approx(
            [c.start - 1.25 for c in formats.CUES]
        )

    def test_a_clip_that_lacks_a_track_fails_with_what_ffmpeg_said(
        self, tool: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def broken(clip: Path, pid: int, folder: Path) -> bytes:
            raise tool.QualificationError(
                "ffmpeg failed: Stream map '0:#0x1203' matches no streams"
            )

        monkeypatch.setattr(tool, "extract", broken)
        monkeypatch.setattr(tool, "video_start", lambda clip: 0.0)
        with pytest.raises(tool.QualificationError, match="matches no streams"):
            tool.read_tracks(tmp_path / "00001.m2ts")

    def test_the_stream_comes_out_of_the_clip_with_the_times_of_the_clip_like_the_other_variants(
        self, tool: ModuleType
    ) -> None:
        for bitmap in loaded_tool("qualification_bitmap.py"):
            assert tool.extract.__code__.co_filename == bitmap.extract.__code__.co_filename
            assert tool.video_start.__code__.co_filename == bitmap.video_start.__code__.co_filename


def _by_pid() -> list[tuple[int, str]]:
    return [(track.pid, track.name) for track in formats.TRACKS]


# --------------------------------------------------------------------------- #
# The checks
# --------------------------------------------------------------------------- #
class TestChecks:
    @pytest.fixture
    def good(
        self,
        made: tuple[Studio, dict[str, formats.Reading]],
        monkeypatch: pytest.MonkeyPatch,
        tool: ModuleType,
    ) -> None:
        monkeypatch.setattr(tool, "read_tracks", lambda clip: made[1])

    @pytest.mark.usefixtures("good")
    def test_every_check_of_the_tracks_follows_the_one_that_says_they_were_read(
        self,
        tool: ModuleType,
        sources: q.QualificationSources,
        made: tuple[Studio, dict[str, formats.Reading]],
    ) -> None:
        found = tool.checks(plan_of(sources), Path("00001.m2ts"))
        assert [c.ok for c in found] == [True] * 12, [(c.name, c.detail) for c in found if not c.ok]
        assert found[0].name == "the subtitle tracks of the movie are read back"
        assert found[0].detail == "FR 4, EN 4, DE 4, ASS 6, VTT 6, OFFSET 6, FORCED 6"
        assert [c.name for c in found[1:11]] == [v.name for v in formats.judge(made[1])]
        assert found[-1].name.startswith("the plan announces the styles that track 4 keeps")

    def test_a_clip_that_cannot_be_read_fails_one_check_and_the_plan_is_still_judged(
        self, tool: ModuleType, sources: q.QualificationSources, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def broken(clip: Path) -> dict[str, formats.Reading]:
            raise tool.QualificationError("no clip here")

        monkeypatch.setattr(tool, "read_tracks", broken)
        found = tool.checks(plan_of(sources), Path("00001.m2ts"))
        assert [c.ok for c in found] == [False, True]
        assert found[0].name == "the subtitle tracks of the movie are read back"
        assert found[1].name.startswith("the plan announces the styles")
        assert found[0].detail == "no clip here"

    def test_a_disc_whose_pictures_are_not_there_fails_the_checks_that_ask_for_them(
        self, tool: ModuleType, sources: q.QualificationSources, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(tool, "read_tracks", lambda clip: {})
        found = tool.checks(plan_of(sources), Path("00001.m2ts"))
        assert [c.ok for c in found] == [True] + [False] * 10 + [True]  # read: nothing is an error

    def test_a_disc_made_without_the_options_fails_the_checks_of_the_options(
        self,
        tool: ModuleType,
        sources: q.QualificationSources,
        tmp_path: Path,
        bundled_fonts: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        project = without_options(project_of(sources))
        (tmp_path / "plain").mkdir()
        readings = Studio(tmp_path / "plain", bundled_fonts).readings(project)
        monkeypatch.setattr(tool, "read_tracks", lambda clip: readings)
        found = tool.checks(compile_project(project), Path("00001.m2ts"))
        # the colors, the places, the hues, the offset and the flag, then the plan's announcement
        assert [k for k, c in enumerate(found) if not c.ok] == [2, 3, 5, 9, 10, 11]
        assert not found[-1].ok  # the plan says that the colors of the file are dropped, not kept
        assert found[-1].detail == "title.subtitle_styles_simplified (Film d'essai)"


class TestAnnounced:
    def test_the_disc_announces_the_styles_and_the_forced_track_once_for_the_movie(
        self, tool: ModuleType, sources: q.QualificationSources
    ) -> None:
        check = tool.check_announced(plan_of(sources))
        assert check.ok, check.detail
        assert check.detail == (
            "title.subtitle_forced_experimental (Film d'essai), "
            "title.subtitle_styles_experimental (Film d'essai)"
        )

    def test_a_disc_made_without_the_options_announces_nothing_and_fails(
        self, tool: ModuleType, sources: q.QualificationSources
    ) -> None:
        plan = compile_project(without_options(project_of(sources)))
        check = tool.check_announced(plan)
        assert not check.ok
        assert (
            check.detail == "title.subtitle_styles_simplified (Film d'essai)"
        )  # the file is plain

    def test_a_warning_twice_or_for_another_title_or_other_tracks_fails(
        self, tool: ModuleType, sources: q.QualificationSources
    ) -> None:
        plan = plan_of(sources)
        styles = next(w for w in plan.warnings if w.code == tool.STYLES_NOTE)
        forced = next(w for w in plan.warnings if w.code == tool.FORCED_NOTE)
        assert not tool.check_announced(replace(plan, warnings=[*plan.warnings, styles])).ok
        elsewhere = replace(styles, title_id=plan.titles[1].source_id)
        moved = replace(plan, warnings=[elsewhere if w is styles else w for w in plan.warnings])
        assert not tool.check_announced(moved).ok
        for note, old, new in ((styles, " 4 ", " 3 "), (forced, " 7 ", " 6 ")):
            other = replace(note, message=note.message.replace(old, new))
            changed = replace(plan, warnings=[other if w is note else w for w in plan.warnings])
            assert not tool.check_announced(changed).ok
        without = replace(plan, warnings=[w for w in plan.warnings if w is not forced])
        assert not tool.check_announced(without).ok

    @pytest.mark.parametrize(
        "code",
        [
            "title.subtitle_styles_simplified",
            "title.subtitle_keep_styles_ignored",
            "title.subtitle_forced_ignored",
        ],
    )
    def test_a_warning_that_says_the_options_are_dropped_fails_it(
        self, tool: ModuleType, sources: q.QualificationSources, code: str
    ) -> None:
        plan = plan_of(sources)
        note = next(w for w in plan.warnings if w.code == tool.STYLES_NOTE)
        extra = replace(note, code=code)
        check = tool.check_announced(replace(plan, warnings=[*plan.warnings, extra]))
        assert not check.ok and code in check.detail


# --------------------------------------------------------------------------- #
# The sheet, in the main script
# --------------------------------------------------------------------------- #
@pytest.fixture
def main(monkeypatch: pytest.MonkeyPatch) -> Iterator[ModuleType]:
    pytest.importorskip("PySide6.QtGui")
    yield from load_tool(monkeypatch, "make_qualification_disc.py")


class TestTheMainScript:
    def test_the_sheet_of_the_disc_has_its_banner_and_checklist_q_after_the_grid(
        self, main: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(main, "run", lambda command, **options: "ffmpeg version test\n")
        monkeypatch.setattr(main, "tool", lambda name: name)
        sheet = main.write_sheet(
            tmp_path,
            None,
            [main.Check("a check", True, "ok")],
            q.QUICK,
            draft=False,
            elapsed=3.0,
            made=datetime(2026, 12, 17, 10, 0),
            stamp="marque",
            subtitle_formats=True,
        )
        text = sheet.read_text(encoding="utf-8")
        assert "**Subtitle files** (`--subtitle-formats`" in text
        assert "### Q. Subtitle files" in text and "### P. " not in text and "### O. " not in text
        assert text.index("## Test checklist") < text.index("### Q. ")
        rows = [line.split(" | ")[0] for line in text.splitlines() if re.match(r"\| Q\d ", line)]
        assert rows == [f"| Q{k}" for k in range(1, 8)]

    def test_the_usual_sheet_has_none_of_it(
        self, main: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(main, "run", lambda command, **options: "ffmpeg version test\n")
        monkeypatch.setattr(main, "tool", lambda name: name)
        sheet = main.write_sheet(
            tmp_path,
            None,
            [],
            q.QUICK,
            draft=False,
            elapsed=3.0,
            made=datetime(2026, 12, 17, 10, 0),
            stamp="marque",
        )
        text = sheet.read_text(encoding="utf-8")
        assert "### Q. " not in text and "--subtitle-formats" not in text.split("## Player")[0]


# --------------------------------------------------------------------------- #
# The checklist Q
# --------------------------------------------------------------------------- #
def block() -> str:
    text = GRID.read_text(encoding="utf-8")
    return text[text.index("<!-- subtitle-formats -->") : text.index("<!-- /subtitle-formats -->")]


def intro() -> str:
    text = GRID.read_text(encoding="utf-8").split("<!-- grille -->")[0]
    return " ".join(text.split())


class TestGrid:
    def test_the_checklist_follows_the_others_between_its_markers(self) -> None:
        text = GRID.read_text(encoding="utf-8")
        start, end = (
            text.index("<!-- subtitle-formats -->"),
            text.index("<!-- /subtitle-formats -->"),
        )
        assert (
            text.index("<!-- /bitmap-subtitles -->")
            < start
            < end
            < text.index("## 4. After the trials")
        )
        assert (
            text.count("<!-- subtitle-formats -->") == text.count("<!-- /subtitle-formats -->") == 1
        )
        assert "### Q. " in text[start:end]

    def test_the_seven_rows_say_that_nothing_is_tried_on_a_player_yet(self) -> None:
        rows = [line for line in block().splitlines() if re.match(r"\| Q\d \|", line)]
        assert [row.split("|")[1].strip() for row in rows] == [f"Q{k}" for k in range(1, 8)]
        for row in rows:
            assert row.count("|") == 7, row  # six cells, like the other tables
            assert row.split("|")[4].strip().endswith("Not tried on a player yet"), row
            assert not row.split("|")[5].strip() and not row.split("|")[6].strip(), row
        assert "**not tried on a player yet**" in block() and "**experimental**" in block()

    def test_the_rows_are_the_ones_that_the_four_files_are_judged_by(self) -> None:
        rows = {
            line.split("|")[1].strip(): " ".join(line.split())
            for line in block().splitlines()
            if re.match(r"\| Q\d \|", line)
        }
        assert "track 4 (the ASS one)" in rows["Q1"] and "red then green" in rows["Q1"]
        assert "yellow at the top left" in rows["Q1"] and "cyan at the top right" in rows["Q1"]
        assert "at the same time" in rows["Q1"] and "254 colours" in rows["Q1"]
        assert "track 5 (the WebVTT one)" in rows["Q2"] and "white" in rows["Q2"]
        assert "bottom centre" in rows["Q2"] and "STYLE" in rows["Q2"]
        assert "track 6 (the delayed one)" in rows["Q3"] and "1.5 s" in rows["Q3"]
        assert "track 7 (the forced one)" in rows["Q4"] and "0x40" in rows["Q4"]
        assert "The open point" in rows["Q5"] and "subtitles off" in rows["Q5"]
        assert "at once" in rows["Q6"] and "nothing of a picture stays" in rows["Q6"]
        assert "free text" in rows["Q7"] and "overscan" in rows["Q7"]

    def test_the_open_point_says_what_is_not_known_and_what_was_found_out(self) -> None:
        row = " ".join(
            next(row for row in block().splitlines() if row.startswith("| Q5 |")).split()
        )
        for wanted in (
            "not known",
            "forced_on_flag not implemented",
            "strings",
            "nothing run",
            "nothing was run with VLC",
            "bluray:",
            "BLURAY_MENUS.md",
            "10.3",
            "which PG stream it keeps selected",
            "Not tried on a player yet",
        ):
            assert wanted in row, wanted

    def test_the_sheet_describes_the_cues_as_the_tool_makes_them(self) -> None:
        text = " ".join(block().split())
        for number, cue in enumerate(formats.CUES, 1):  # "no. 3 (0:17) **cyan** …"
            assert f"({q.clock(cue.start)})" in text or f"{q.clock(cue.start)}" in text, number
        for wanted in (
            "**red** then **green**",
            "**yellow** at the **top left**",
            "**cyan** at the **top right**",
            "**blue**",
            "**white**",
            "6 s apart and 4 s long",
            "ASS n° k",
            "Italian",
            "Spanish",
            "Portuguese",
            "SRT file written 1.5 s early",
            "**delays by 1500 ms**",
            "**forced** SRT file",
            "since 1.5.0",
            "sections A to F apply as they are",
            "seven subtitle tracks",
        ):
            assert wanted in text, wanted
        assert "1.4.0" not in text and "1.3.0" not in text

    def test_the_numbers_of_the_building_paragraph_are_those_of_the_judge(self) -> None:
        text = intro()
        for wanted in (
            f"within {formats.SIDE_TOLERANCE} px",
            f"within {formats.COLOUR_TOLERANCE} levels",
            f"within {formats.TIMING_TOLERANCE_S} s",
            f"at least {formats.MIN_PIXELS} pixels",
            f"more than {formats.SEVERAL} opaque",
            "at most 255 entries",
            f"{formats.LEFT_MARGIN * 3} and {1920 - formats.RIGHT_MARGIN * 3} px",
            f"{formats.POINT_AT[0] * 3} and {formats.POINT_AT[1] * 3} px",
            "1500 ms",
        ):
            assert wanted in text, wanted

    def test_the_introduction_says_how_to_make_the_disc_and_how_not_to(self) -> None:
        text = intro()
        for wanted in (
            "`--subtitle-formats` makes",
            "not tried on a player yet",
            "experimental",
            "bdmvkit.pgs.decode",
            "without `--draft`",
            "checklist Q",
            "qualification-formats",
            "title.subtitle_styles_experimental",
            "title.subtitle_forced_experimental",
            "what a player shows of a forced track while the subtitles are off is not known",
        ):
            assert wanted in text, wanted
        after = text.split("`--subtitle-formats` does not go with")[1][:260]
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
            "`--video-format 720`",
        ):
            assert other in after, other
        building = text.split("`--subtitle-formats` makes")[1].split("## 2. Burning")[0]
        assert "1.4.0" not in building and "1.2.0" not in building

    def test_the_checklists_before_the_grid_point_at_it(self) -> None:
        text = GRID.read_text(encoding="utf-8")
        before = " ".join(text.split("<!-- grille -->")[0].split())
        assert (
            "G to Q and S" in before
            and "**Q** the one of a disc whose movie has four subtitle files" in before
        )
        assert (
            "G to P" not in before and "(`--subtitle-formats`, not tried on a player yet)" in before
        )
        landmarks = text.split("### A. Recognition")[0]
        assert "`--subtitle-formats`" in landmarks and "(section Q)" in landmarks

    def test_the_part_after_the_trials_has_its_paragraph(self) -> None:
        text = GRID.read_text(encoding="utf-8")
        assert "* **Q1 to Q7** (`--subtitle-formats` disc)" in text
        assert (
            text.index("* **P1 to P6**") < text.index("* **Q1 to Q7**") < text.index("* **I1, I2**")
        )
        paragraph = " ".join(text.split("* **Q1 to Q7**")[1].split("* **I1, I2**")[0].split())
        for wanted in (
            "palette",
            "covers two places",
            "subtitle_layout.py",
            "subtitle_vtt.py",
            "subtitle_shift.py",
            "0x40",
            "BLURAY_MENUS.md",
            "not a failure either way",
            "experimental",
        ):
            assert wanted in paragraph, wanted
        assert "Q4" in paragraph and "Q5" in paragraph

    def test_the_documents_that_name_the_disc_say_it_is_experimental_and_for_1_5_0(self) -> None:
        guide = " ".join(
            (ROOT / "docs" / "advanced-guide" / "03-subtitles.md").read_text("utf-8").split()
        )
        assert "`--subtitle-formats`" in guide and "sheet Q" in guide
        architecture = (ROOT / "docs" / "ARCHITECTURE.md").read_text("utf-8")
        assert "`--subtitle-formats` (sheet Q of `QUALIFICATION.md`" in architecture
        assert "EXPERIMENTAL" in architecture and "1.5.0" in architecture
