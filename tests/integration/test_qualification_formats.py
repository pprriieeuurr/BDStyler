"""The qualification disc made with ``--subtitle-formats``, really made and read back.

Two groups. The first is quick (a few seconds of ffmpeg, no disc): the seven subtitle tracks of the
movie (the three usual ones as files, and the four files of the tool, an ASS that keeps its styles,
a WebVTT, an SRT delayed by 1500 ms and a forced SRT) go through the real chain of the compilation
(the Qt renderer, the writers of the streams, a simulated writer of the disc), are muxed into a clip
at the PIDs of the movie, the tool's reading of it (ffmpeg takes each stream out of the clip,
``bdmvkit`` reads it, the judge's own reader takes the flag byte) is shown to give the pictures that
were made, and the judge to pass that clip and to fail a clip whose tracks are swapped, late,
absent, or made without the options. The second is slow (``--run-slow``): the whole tool run in its
short version, **without** ``--draft`` (the draft encoding is not High 4.1): everything passes, and
with the options taken off the project, which must fail (a judge that cannot fail proves nothing),
and the options it refuses.

Nothing here says what a player does with these tracks: none was tried
(``docs/QUALIFICATION.md``, checklist Q).
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest
from PySide6.QtWidgets import QApplication

from bdstyler.bdmv.plan import DiscPlan
from bdstyler.core import qualification as q
from bdstyler.core import qualification_formats as formats
from bdstyler.core.pipeline import CompileSettings, Outcome, execute, prepare
from bdstyler.core.project_io import load_project
from bdstyler.core.tracks import subtitle_file_track
from bdstyler.gui.subtitle_raster import render_screen
from bdstyler.models import Project

from ..core.qualification_formats_support import project_of, sources_in, without_options
from ..core.test_pipeline_subtitles import Writer, menus
from .audio_keep_support import ffmpeg_with
from .qualification_tools_support import TOOLS, loaded_tool, make, run_ffmpeg

kit = pytest.importorskip("bdmvkit.pgs")
pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("real_tools")]


def slow(test: Callable[..., Any]) -> Callable[..., Any]:
    """The tests that run the whole tool: slow, and in need of more of ffmpeg than the others."""
    return pytest.mark.slow(pytest.mark.usefixtures("_tool_ffmpeg")(test))


READ_BACK = "the subtitle tracks of the movie are read back"
PLAN_CHECK = "the plan announces the styles that track 4 keeps and the forced track 7"
#: The checks of the judge, by the first words of their names, in the tool's order.
COLOURS, PLACES, SEVERAL, TIMED, DELAYED, FORCED = 2, 3, 5, 8, 9, 10
PICTURE_CHECKS = (
    "movie ASS, VTT, OFFSET, FORCED: 6 pictures each, one object for each cue",
    "movie ASS: the colors of the file",
    "movie ASS: each picture where the file puts it",
    "movie ASS: a cue at the top and a cue at the bottom shown together",
    "movie ASS: palettes of several colors",
    "movie ASS, VTT, OFFSET, FORCED: palettes of at most 255 entries",
    "movie VTT: white letters at the bottom centre",
    "movie ASS, VTT, FORCED: each picture shown at its cue's start",
    "movie OFFSET: each picture at the time its cue says",
    "movie FORCED: the flag of a forced subtitle on every object of track 7",
)
PIDS = tuple(0x1200 + k for k in range(7))
SECONDS = q.QUICK.film_seconds


@pytest.fixture(scope="module", autouse=True)
def _ffmpeg() -> None:
    """The clips are made with x264: skipped without it, failing where the tools are required."""
    ffmpeg_with("libx264")


@pytest.fixture(scope="module")
def _tool_ffmpeg() -> None:
    """The whole tool burns text in its clips and makes AC-3 sound: it needs more of ffmpeg."""
    ffmpeg_with("ac3")
    ffmpeg_with("drawtext", kind="filter")


@pytest.fixture(scope="module")
def tool() -> Iterator[ModuleType]:
    """``tools/qualification_formats.py`` loaded by its path, as the script finds it."""
    yield from loaded_tool("qualification_formats.py")


@dataclass
class Made:
    """The movie of a disc through the compilation: the stream (``.sup``) of each of its seven
    subtitle tracks, in order, and the plan of the project."""

    sups: list[Path]
    plan: DiscPlan


def compiled(project: Project, folder: Path) -> Made:
    """``project`` compiled by the real chain with a simulated writer of the disc: the three usual
    tracks of the movie are files here (the extraction of a stream of a video is not what is
    tried), the four others are the tool's own."""
    folder.mkdir(parents=True, exist_ok=True)
    film = project.titles[0]
    for position, (name, text, language) in enumerate(
        (("en", q.film_subtitles_en(q.QUICK), "eng"), ("de", q.film_subtitles_de(q.QUICK), "ger")),
        1,
    ):
        path = folder / f"film.{name}.srt"
        path.write_text(text, encoding="utf-8")
        track = subtitle_file_track(path)
        track.language = language
        film.subtitle_tracks[position] = track
    for title in project.titles:
        assert title.source_path is not None
        title.source_path.write_bytes(b"")  # a file that exists: the writer is simulated
    writer = Writer()
    job = prepare(
        project,
        CompileSettings(folder / "DISC"),
        render_assets=menus,
        writer=writer,
        render_subtitles=render_screen,
    )
    report = execute(job)
    assert report.outcome is Outcome.SUCCEEDED, report.message
    names = [f"t01_s{k:02d}.sup" for k in range(1, 8)]
    for name in names:
        (folder / name).write_bytes(writer.streams[name])
    return Made([folder / name for name in names], job.plan)


@pytest.fixture(scope="module")
def made(tool: ModuleType, qapp: QApplication, tmp_path_factory: pytest.TempPathFactory) -> Made:
    """The disc of the tool with its options."""
    folder = tmp_path_factory.mktemp("formats-made")
    return compiled(project_of(sources_in(folder, tool)), folder / "with")


@pytest.fixture(scope="module")
def made_without(
    tool: ModuleType, qapp: QApplication, tmp_path_factory: pytest.TempPathFactory
) -> Made:
    """The same disc made without the options: no style kept, no offset, nothing forced."""
    folder = tmp_path_factory.mktemp("formats-without")
    return compiled(without_options(project_of(sources_in(folder, tool))), folder / "without")


def clip_of(
    folder: Path,
    name: str,
    streams: list[Path],
    pids: tuple[int, ...],
    *,
    late: float = 0.0,
    late_at: int = 0,
) -> Path:
    """A clip with the PIDs of the movie of the disc (the picture 0x1011, the subtitles at
    ``pids``) whose subtitle tracks are ``streams``; the one at ``late_at`` is ``late`` seconds
    late."""
    clip = folder / f"{name}.m2ts"
    picture = f"color=c=0x203040:size=1920x1080:rate=24000/1001:duration={SECONDS}"
    inputs: list[str | Path] = []
    for number, sup in enumerate(streams):
        inputs += ["-itsoffset", str(late if number == late_at else 0.0), "-i", sup]
    maps = [arg for k in range(len(streams)) for arg in ("-map", f"{k + 1}:s")]
    ids = [arg for k, pid in enumerate(pids) for arg in ("-streamid", f"{k + 1}:0x{pid:04x}")]
    run_ffmpeg(
        "-f", "lavfi", "-i", picture, *inputs, "-map", "0:v", *maps,
        "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:s", "copy",
        "-streamid", "0:0x1011", *ids, "-f", "mpegts", clip,
    )  # fmt: skip
    return clip


@pytest.fixture(scope="module")
def clips(made: Made, made_without: Made) -> dict[str, Path]:
    folder = made.sups[0].parent
    swapped = [*made.sups[:3], made.sups[4], made.sups[3], *made.sups[5:]]  # ASS and VTT exchanged
    return {
        "disc": clip_of(folder, "disc", made.sups, PIDS),
        "swapped": clip_of(folder, "swapped", swapped, PIDS),
        "late": clip_of(folder, "late", made.sups, PIDS, late=0.3, late_at=3),
        "early": clip_of(folder, "early", made.sups, PIDS, late=0.3, late_at=5),
        "lacking": clip_of(folder, "lacking", made.sups[:5], PIDS[:5]),
        "without": clip_of(folder, "without", made_without.sups, PIDS),
    }


def failed(checks: list[Any]) -> list[str]:
    return [check.name for check in checks if not check.ok]


def positions(checks: list[Any]) -> list[int]:
    return [k for k, check in enumerate(checks) if not check.ok]


# --------------------------------------------------------------------------- #
# The tracks of the tool, through the compilation
# --------------------------------------------------------------------------- #
class TestTheTracksOfTheTool:
    def test_each_track_is_a_stream_of_six_pictures_at_the_times_of_its_cues(
        self, made: Made
    ) -> None:
        for sup in made.sups[3:]:
            stream = sup.read_bytes()
            found = formats.read(kit.decode(stream), stream)
            assert len(found.pictures) == 6, sup.name
        offset = formats.read(kit.decode(made.sups[5].read_bytes()), made.sups[5].read_bytes())
        for picture, cue in zip(offset.pictures, formats.CUES, strict=True):
            assert picture.start == pytest.approx(cue.start, abs=2 / 90_000)  # delayed by 1.5 s

    def test_only_the_forced_track_has_the_flag_and_only_the_ass_track_has_real_colors(
        self, made: Made
    ) -> None:
        read = {}
        for sup in made.sups:
            stream = sup.read_bytes()
            read[sup.name] = formats.read(kit.decode(stream), stream)
        assert [r.flagged for r in read.values()] == [0, 0, 0, 0, 0, 0, 6]
        assert [r.colours > 100 for r in read.values()] == [False] * 3 + [True] + [False] * 3
        assert [r.entries for r in read.values()][3] == 255 and read["t01_s05.sup"].entries == 241


# --------------------------------------------------------------------------- #
# Reading a clip
# --------------------------------------------------------------------------- #
class TestReadingAClip:
    def test_the_pictures_that_the_tool_reads_are_the_ones_that_were_muxed(
        self, tool: ModuleType, made: Made, clips: dict[str, Path]
    ) -> None:
        found = tool.read_tracks(clips["disc"])
        names = ["FR", "EN", "DE", "ASS", "VTT", "OFFSET", "FORCED"]
        assert list(found) == names
        for sup, name in zip(made.sups, names, strict=True):
            stream = sup.read_bytes()
            made_here = formats.read(kit.decode(stream), stream)
            reading = found[name]
            assert [p[2:] for p in reading.pictures] == [p[2:] for p in made_here.pictures]
            assert [t for p in reading.pictures for t in p[:2]] == pytest.approx(
                [t for p in made_here.pictures for t in p[:2]], abs=0.001
            )  # the times are those of the stream, counted from the start of the picture
            assert (reading.colours, reading.highest, reading.objects, reading.flagged) == (
                made_here.colours,
                made_here.highest,
                made_here.objects,
                made_here.flagged,
            )

    def test_a_clip_that_lacks_the_last_pids_fails_with_what_ffmpeg_said(
        self, tool: ModuleType, clips: dict[str, Path]
    ) -> None:
        with pytest.raises(tool.QualificationError, match=r"matches no streams|Stream map"):
            tool.read_tracks(clips["lacking"])

    def test_a_file_that_is_not_a_clip_fails_the_same_way(
        self, tool: ModuleType, tmp_path: Path
    ) -> None:
        nothing = tmp_path / "00001.m2ts"
        nothing.write_bytes(b"not a transport stream")
        with pytest.raises(tool.QualificationError):
            tool.read_tracks(nothing)


class TestTheJudgeOnAClip:
    def test_the_clip_of_the_tracks_passes_every_check(
        self, tool: ModuleType, made: Made, clips: dict[str, Path]
    ) -> None:
        checks = tool.checks(made.plan, clips["disc"])
        assert [c.ok for c in checks] == [True] * 12, [(c.name, c.detail) for c in checks]
        heads = [READ_BACK, *PICTURE_CHECKS, PLAN_CHECK]
        assert all(c.name.startswith(head) for c, head in zip(checks, heads, strict=True))
        assert re.fullmatch(
            r"FR \d+, EN 4, DE 4, ASS 6, VTT 6, OFFSET 6, FORCED 6", checks[0].detail
        )

    def test_what_it_measured_on_the_real_clip_sits_inside_what_it_asks(
        self, tool: ModuleType, made: Made, clips: dict[str, Path]
    ) -> None:
        found = tool.read_tracks(clips["disc"])
        scale = formats.FRAME[0] / formats.SCRIPT[0]
        ass = found["ASS"].pictures
        assert abs(ass[1].x - formats.LEFT_MARGIN * scale) <= formats.SIDE_TOLERANCE / 2
        right = ass[2].x + ass[2].width
        assert abs(right - (1920 - formats.RIGHT_MARGIN * scale)) <= formats.SIDE_TOLERANCE / 2
        centre = ass[3].x + ass[3].width / 2
        assert abs(centre - formats.POINT_AT[0] * scale) <= formats.SIDE_TOLERANCE / 2
        for name in ("ASS", "VTT", "FORCED", "OFFSET"):
            for picture, cue in zip(found[name].pictures, formats.CUES, strict=True):
                assert abs(picture.start - cue.start) <= 0.01 < formats.TIMING_TOLERANCE_S, name
        web = tool.checks(made.plan, clips["disc"])[7]
        assert web.name.startswith("movie VTT: white letters") and web.ok
        assert re.findall(r"(\d+) px outside", web.detail) == ["0"] * 6

    def test_a_clip_whose_ass_and_webvtt_tracks_are_exchanged_fails_what_they_are_judged_on(
        self, tool: ModuleType, made: Made, clips: dict[str, Path]
    ) -> None:
        bad = positions(tool.checks(made.plan, clips["swapped"]))
        assert {COLOURS, PLACES, SEVERAL} <= set(bad)
        assert 0 not in bad and 1 not in bad  # read back, and still six pictures each
        assert 11 not in bad  # the plan is the plan of the project

    def test_a_clip_whose_ass_track_is_late_fails_the_time_alone(
        self, tool: ModuleType, made: Made, clips: dict[str, Path]
    ) -> None:
        assert positions(tool.checks(made.plan, clips["late"])) == [TIMED]

    def test_a_clip_whose_delayed_track_is_late_by_more_than_a_tenth_fails_the_offset_alone(
        self, tool: ModuleType, made: Made, clips: dict[str, Path]
    ) -> None:
        assert positions(tool.checks(made.plan, clips["early"])) == [DELAYED]

    def test_a_clip_without_the_last_two_pids_fails_the_reading_and_the_plan_is_still_judged(
        self, tool: ModuleType, made: Made, clips: dict[str, Path]
    ) -> None:
        checks = tool.checks(made.plan, clips["lacking"])
        assert [(c.name, c.ok) for c in checks[:1]] == [(READ_BACK, False)]
        assert len(checks) == 2 and checks[1].ok and "0x1205" in checks[0].detail

    def test_a_disc_made_without_the_options_fails_the_checks_of_the_options_and_the_plan(
        self, tool: ModuleType, made_without: Made, clips: dict[str, Path]
    ) -> None:
        checks = tool.checks(made_without.plan, clips["without"])
        assert positions(checks) == [COLOURS, PLACES, SEVERAL, DELAYED, FORCED, 11]
        assert checks[0].ok and checks[1].ok  # read back, six pictures each
        assert checks[11].detail == "title.subtitle_styles_simplified (Film d'essai)"

    def test_the_plan_of_the_disc_made_without_the_options_is_judged_against_the_good_clip(
        self, tool: ModuleType, made_without: Made, clips: dict[str, Path]
    ) -> None:
        assert positions(tool.checks(made_without.plan, clips["disc"])) == [11]


# --------------------------------------------------------------------------- #
# The whole tool
# --------------------------------------------------------------------------- #
def lines_of(output: str, mark: str) -> list[str]:
    """The lines of the tool's output that begin with ``mark`` (✓ or ✗), without it."""
    return [line.strip()[1:].strip() for line in output.splitlines() if line.strip()[:1] == mark]


@slow
def test_the_quick_disc_with_the_subtitle_files_is_built_checked_and_documented(
    tmp_path: Path,
) -> None:
    out = tmp_path / "essai-formats"
    done = make(out, "--subtitle-formats")  # not --draft: the draft encoding is not High 4.1
    assert done.returncode == 0, done.stdout[-3000:] + done.stderr[-2000:]
    assert "RESULT: all passed" in done.stdout
    assert lines_of(done.stdout, "✗") == []
    passed = lines_of(done.stdout, "✓")
    pgs = ", ".join(f"0x{pid:04x}" for pid in PIDS)
    counts = rf"{READ_BACK} — FR \d+, EN 4, DE 4, ASS 6, VTT 6, OFFSET 6, FORCED 6"
    assert any(re.match(counts, line) for line in passed)
    for wanted in (*PICTURE_CHECKS, PLAN_CHECK, f"00001.m2ts: PGS tracks — {pgs}",
                   *(f"movie: {name} (file) subtitles timestamped per the decoder model"
                     for name in ("ASS", "VTT", "OFFSET", "FORCED")),
                   *(f"movie: {name} (file) subtitles shown on time"
                     for name in ("ASS", "VTT", "OFFSET", "FORCED")),
                   "00001.mpls: languages of the tracks (audio, then subtitles) — "
                   "fre, eng, fre, eng, ger, fre"):  # fmt: skip
        assert any(line.startswith(wanted) for line in passed), wanted
    sheet = (out / "fiche-de-test.md").read_text(encoding="utf-8")
    assert "✗" not in sheet.split("## Player")[0]  # no software check failed
    assert "### Q. " in sheet and "Not tried on a player yet" in sheet
    for other in "GHIJKLMNOP":
        assert f"### {other}. " not in sheet
    assert "`--subtitle-formats`, since 1.5.0, not tried on a player yet" in sheet
    rows = [line.split(" | ")[0] for line in sheet.splitlines() if re.match(r"\| Q\d ", line)]
    assert rows == [f"| Q{k}" for k in range(1, 8)]
    assert not (out / "BDSTYLER_ESSAI.iso").exists()
    film = load_project(out / "essai.bdstyler").titles[0]
    assert [track.enabled for track in film.subtitle_tracks] == [True] * 7
    assert [t.keep_styles for t in film.subtitle_tracks] == [False] * 3 + [True] + [False] * 3
    assert [t.offset_ms for t in film.subtitle_tracks] == [0] * 5 + [1500, 0]
    assert [t.forced for t in film.subtitle_tracks] == [False] * 6 + [True]
    written = {path.name for path in (out / "medias").glob("film.*")}
    assert {t.file for t in formats.TRACKS} <= written  # the four files of the tool, kept


@slow
def test_the_same_disc_made_without_its_options_fails_the_checks_of_them(tmp_path: Path) -> None:
    """The proof that the checks can fail: the project of the tool is made, then the options are
    taken off its four tracks (no style kept, no offset, nothing forced), as a writer that
    ignored them would leave the disc."""
    out = tmp_path / "essai-sans"
    script = """
import sys
import make_qualification_disc as tool

build = tool.q.build_project


def without(*args, **kwargs):
    assert kwargs["subtitle_formats"] is True  # the tool asks the project for the four files
    project = build(*args, **kwargs)
    for track in project.titles[0].subtitle_tracks[3:]:
        track.keep_styles, track.offset_ms, track.forced = False, 0, False
    return project


tool.q.build_project = without
sys.exit(tool.main(["--quick", "--subtitle-formats", "--no-iso", "--out", sys.argv[1]]))
"""
    done = subprocess.run(
        [sys.executable, "-c", script, str(out)],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=1800,
        check=False, env={**os.environ, "PYTHONPATH": str(TOOLS)},
    )  # fmt: skip
    assert done.returncode == 1, done.stdout[-3000:] + done.stderr[-2000:]
    bad = lines_of(done.stdout, "✗")
    assert len(bad) == 6, bad
    for wanted in (PICTURE_CHECKS[1], PICTURE_CHECKS[2], PICTURE_CHECKS[4], PICTURE_CHECKS[8],
                   PICTURE_CHECKS[9], PLAN_CHECK):  # fmt: skip
        assert any(line.startswith(wanted) for line in bad), wanted
    passed = lines_of(done.stdout, "✓")
    for wanted in (READ_BACK, PICTURE_CHECKS[0], PICTURE_CHECKS[3], PICTURE_CHECKS[6],
                   PICTURE_CHECKS[7], "movie: FORCED (file) subtitles shown on time"):  # fmt: skip
        assert any(line.startswith(wanted) for line in passed), wanted
    assert "RESULT: 6 check(s) failed" in done.stdout
    sheet = (out / "fiche-de-test.md").read_text(encoding="utf-8")
    assert sheet.count("✗") >= 6


@pytest.mark.parametrize(
    ("other", "named"),
    [
        (["--copy"], "--copy"), (["--music"], "--music"), (["--interlaced"], "--interlaced"),
        (["--fields"], "--fields"), (["--keep-audio"], "--keep-audio"),
        (["--loudness"], "--loudness"), (["--cadence", "25"], "--cadence"),
        (["--subtitle-look", "low"], "--subtitle-look"),
        (["--bitmap-subtitles"], "--bitmap-subtitles"),
        (["--video-format", "720"], "--video-format 720"),
    ],
)  # fmt: skip
def test_the_subtitle_files_do_not_go_with_the_other_options(
    tmp_path: Path, other: list[str], named: str
) -> None:
    out = tmp_path / "refuse"
    done = make(out, "--subtitle-formats", *other, timeout=300)
    assert done.returncode == 2
    assert f"--subtitle-formats does not go with {named}:" in done.stderr
    assert not out.exists()  # nothing made before the refusal
