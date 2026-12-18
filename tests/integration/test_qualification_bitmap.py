"""The qualification disc made with ``--bitmap-subtitles``, really made and read back.

Two groups. The first is quick (a few seconds of ffmpeg, no disc): the two picture tracks that the
tool makes with ffmpeg's own ``dvdsub`` and ``dvbsub`` encoders, converted to PGS by the real
chain of the compilation (ffprobe, ffmpeg's sub2video, the quantizer, the writer of the streams),
muxed into a clip at the PIDs of the movie, the tool's reading of it (ffmpeg takes each stream out
of the clip, ``bdmvkit`` reads it) shown to give the pictures that were made, and the judge shown to
pass that clip and to fail a clip whose pictures are elsewhere, late, or not there. The second is
slow (``--run-slow``): the whole tool run in its short version, **without** ``--draft`` (the draft
encoding is not High 4.1): everything passes, and with the two tracks unticked in the project,
which must fail (a judge that cannot fail proves nothing), and the options it refuses.

Nothing here says what a player does with these tracks: none was tried, and the decoding was tried
on tracks that ffmpeg's own encoders made, not on a real DVD or a real recording
(``docs/QUALIFICATION.md``, checklist P).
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

from bdstyler.bdmv.plan import compile_project
from bdstyler.core import bitmap_subtitles
from bdstyler.core import qualification_bitmap as bitmaps
from bdstyler.core.project_io import load_project
from bdstyler.tasks import TaskContext

from ..core.bitmap_support import job_of, movie
from ..core.qualification_bitmap_support import project_of, sources_in
from .audio_keep_support import ffmpeg_with
from .qualification_tools_support import TOOLS, loaded_tool, make, run_ffmpeg

kit = pytest.importorskip("bdmvkit.pgs")
pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("real_tools")]


def slow(test: Callable[..., Any]) -> Callable[..., Any]:
    """The tests that run the whole tool: slow, and in need of more of ffmpeg than the others."""
    return pytest.mark.slow(pytest.mark.usefixtures("_tool_ffmpeg")(test))


#: The checks of the pictures, by the first words of their names, in the tool's order.
READ_BACK = "the picture subtitle tracks of the movie are read back"
PICTURE_CHECKS = (
    "movie DVD, DVB: 6 pictures each, one for each cue",
    "movie DVD, DVB: each picture where its source is",
    "movie DVD, DVB: the letters of each picture are the color of their cue",
    "movie DVD, DVB: palettes of several colors",
    "movie DVD, DVB: each picture shown at its cue's start and cleared at its end",
    "movie DVD, DVB: palettes of at most 255 entries",
)
PLAN_CHECK = "the plan announces that the picture tracks 4 and 5 of the movie are converted"
SECONDS = 40


@pytest.fixture(scope="module", autouse=True)
def _ffmpeg() -> None:
    """The tracks are made by ffmpeg's own encoders and the clips with x264: skipped without
    them, failing where the tools are required (the CI job with ffmpeg: a skip there would turn
    the real tests of the feature into skipped ones without a word).
    """
    ffmpeg_with("libx264", "dvdsub", "dvbsub")


@pytest.fixture(scope="module")
def _tool_ffmpeg() -> None:
    """The whole tool burns text in its clips and makes AC-3 sound: it needs more of ffmpeg."""
    ffmpeg_with("ac3")
    ffmpeg_with("drawtext", kind="filter")


@pytest.fixture(scope="module")
def tool() -> Iterator[ModuleType]:
    """``tools/qualification_bitmap.py`` loaded by its path, as the script finds it."""
    yield from loaded_tool("qualification_bitmap.py")


@dataclass
class Made:
    """What the tracks of the tool become: the folder of the sources the judge measures against,
    and the two converted streams (``.sup``) that the compilation writes for them."""

    folder: Path
    sups: list[Path]


@pytest.fixture(scope="module")
def made(tool: ModuleType, tmp_path_factory: pytest.TempPathFactory) -> Made:
    """The two tracks made by the tool (ffmpeg's encoders), put in a movie with a flat picture, and
    converted to PGS by the compilation's own conversion: the stream of each, as it reaches a disc.
    """
    folder = tmp_path_factory.mktemp("bitmap-tracks")
    dvd, dvb = tool.make_tracks(folder)
    film = folder / "film.mkv"
    picture = f"color=c=0x203040:size=1920x1080:rate=24000/1001:duration={SECONDS}"
    run_ffmpeg(
        "-f", "lavfi", "-i", picture, "-i", dvd, "-i", dvb, "-map", "0:v", "-map", "1:s",
        "-map", "2:s", "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
        "-c:s", "copy", film,
    )  # fmt: skip
    _, tasks = movie(streams=(1, 2), source=str(film), audio=(), duration=float(SECONDS))
    assets = folder / "assets"
    notes = bitmap_subtitles.produce(
        job_of(assets, bitmaps.FRAME), tasks, folder / "frames", TaskContext()
    )
    assert notes == []  # nothing dropped, nothing cut
    return Made(folder, [assets / "subtitles" / f"t01_s{k:02d}.sup" for k in (1, 2)])


def clip_of(
    folder: Path, name: str, streams: list[Path], pids: tuple[int, ...], *, late: float = 0.0
) -> Path:
    """A clip with the PIDs of the movie of the disc (the picture 0x1011, the subtitles at
    ``pids``) whose subtitle tracks are ``streams``; the first is ``late`` seconds late."""
    clip = folder / f"{name}.m2ts"
    picture = f"color=c=0x203040:size=1920x1080:rate=24000/1001:duration={SECONDS}"
    inputs: list[str | Path] = []
    for number, sup in enumerate(streams):
        inputs += ["-itsoffset", str(late if number == 0 else 0.0), "-i", sup]
    maps = [arg for k in range(len(streams)) for arg in ("-map", f"{k + 1}:s")]
    ids = [arg for k, pid in enumerate(pids) for arg in ("-streamid", f"{k + 1}:0x{pid:04x}")]
    run_ffmpeg(
        "-f", "lavfi", "-i", picture, *inputs, "-map", "0:v", *maps,
        "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:s", "copy",
        "-streamid", "0:0x1011", *ids, "-f", "mpegts", clip,
    )  # fmt: skip
    return clip


@pytest.fixture(scope="module")
def clips(made: Made) -> dict[str, Path]:
    dvd, dvb = made.sups
    pids = tuple(track.pid for track in bitmaps.TRACKS)
    return {
        "disc": clip_of(made.folder, "disc", [dvd, dvb], pids),
        "swapped": clip_of(made.folder, "swapped", [dvb, dvd], pids),
        "late": clip_of(made.folder, "late", [dvd, dvb], pids, late=0.3),
        "lacking": clip_of(made.folder, "lacking", [dvd, dvb], (0x1200, 0x1201)),
    }


@pytest.fixture
def plan(tmp_path: Path) -> Any:
    return compile_project(project_of(sources_in(tmp_path)))


def failed(checks: list[Any]) -> list[str]:
    return [check.name for check in checks if not check.ok]


# --------------------------------------------------------------------------- #
# The tracks of the tool, converted
# --------------------------------------------------------------------------- #
class TestTheTracksOfTheTool:
    def test_each_track_is_converted_to_six_pictures_at_the_times_of_its_cues(
        self, made: Made
    ) -> None:
        for sup in made.sups:
            found = bitmaps.read(kit.decode(sup.read_bytes()))
            assert len(found.pictures) == 6
            for picture, cue in zip(found.pictures, bitmaps.CUES, strict=True):
                assert picture.start == pytest.approx(cue.start, abs=0.03)
                assert picture.end == pytest.approx(cue.end, abs=0.03)

    def test_the_conversion_makes_palettes_of_several_colours_without_the_entry_255(
        self, made: Made
    ) -> None:
        for sup in made.sups:
            found = bitmaps.read(kit.decode(sup.read_bytes()))
            assert found.highest <= bitmaps.MAX_ID and found.colours > 100


# --------------------------------------------------------------------------- #
# Reading a clip
# --------------------------------------------------------------------------- #
class TestReadingAClip:
    def test_the_pictures_that_the_tool_reads_are_the_ones_that_were_muxed(
        self, tool: ModuleType, made: Made, clips: dict[str, Path]
    ) -> None:
        found = tool.read_tracks(clips["disc"])
        assert list(found) == ["DVD", "DVB"]
        for sup, name in zip(made.sups, found, strict=True):
            made_here = bitmaps.read(kit.decode(sup.read_bytes()))
            assert [p[2:] for p in found[name].pictures] == [p[2:] for p in made_here.pictures]
            assert [t for p in found[name].pictures for t in p[:2]] == pytest.approx(
                [t for p in made_here.pictures for t in p[:2]], abs=0.001
            )  # the times are those of the stream, counted from the start of the picture
            assert (found[name].colours, found[name].highest) == (
                made_here.colours,
                made_here.highest,
            )

    def test_the_sources_are_the_pictures_that_the_tool_made_at_each_canvas(
        self, tool: ModuleType, made: Made
    ) -> None:
        found = tool.read_sources(made.folder)
        for track in bitmaps.TRACKS:
            assert len(found[track.name].pictures) == 6
            widths = [picture.width for picture in found[track.name].pictures]
            assert max(widths) <= track.canvas[0]

    def test_a_clip_that_lacks_the_two_pids_fails_with_what_ffmpeg_said(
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
        self, tool: ModuleType, made: Made, clips: dict[str, Path], plan: Any
    ) -> None:
        checks = tool.checks(plan, clips["disc"], made.folder)
        assert [c.ok for c in checks] == [True] * 8, [(c.name, c.detail) for c in checks]
        heads = [READ_BACK, *PICTURE_CHECKS, PLAN_CHECK]
        assert all(c.name.startswith(head) for c, head in zip(checks, heads, strict=True))
        assert checks[0].detail == "DVD 6, DVB 6"

    def test_what_it_measured_on_the_real_conversion_sits_inside_what_it_asks(
        self, tool: ModuleType, made: Made, clips: dict[str, Path], plan: Any
    ) -> None:
        checks = tool.checks(plan, clips["disc"], made.folder)
        off = [int(px) for px in re.findall(r"up to (\d+) px", checks[2].detail)]
        assert len(off) == 2 and max(off) < bitmaps.POSITION_TOLERANCE / 4  # 2 px against 24
        colours = [int(n) for n in re.findall(r"up to (\d+) levels", checks[3].detail)]
        assert len(colours) == 2 and max(colours) <= 10 < bitmaps.COLOUR_TOLERANCE
        times = [float(n) for n in re.findall(r"up to ([\d.]+) s off", checks[5].detail)]
        assert len(times) == 2 and max(times) <= 0.01 < bitmaps.TIMING_TOLERANCE_S

    def test_a_clip_whose_tracks_are_the_pictures_of_the_other_fails_the_place_alone(
        self, tool: ModuleType, made: Made, clips: dict[str, Path], plan: Any
    ) -> None:
        names = failed(tool.checks(plan, clips["swapped"], made.folder))
        assert len(names) == 1 and names[0].startswith(PICTURE_CHECKS[1])

    def test_a_clip_whose_first_track_is_late_fails_the_time_alone(
        self, tool: ModuleType, made: Made, clips: dict[str, Path], plan: Any
    ) -> None:
        names = failed(tool.checks(plan, clips["late"], made.folder))
        assert len(names) == 1 and names[0].startswith(PICTURE_CHECKS[4])

    def test_a_clip_without_the_two_pids_fails_the_reading_and_the_plan_is_still_judged(
        self, tool: ModuleType, made: Made, clips: dict[str, Path], plan: Any
    ) -> None:
        checks = tool.checks(plan, clips["lacking"], made.folder)
        assert [(c.name, c.ok) for c in checks] == [(READ_BACK, False), (PLAN_CHECK, True)]
        assert "0x1203" in checks[0].detail

    def test_the_plan_of_a_disc_made_without_the_tracks_fails_what_it_announces(
        self, tool: ModuleType, made: Made, clips: dict[str, Path], tmp_path: Path
    ) -> None:
        project = project_of(sources_in(tmp_path))
        for track in project.titles[0].subtitle_tracks[bitmaps.FIRST :]:
            track.enabled = False
        plan = compile_project(project)
        checks = tool.checks(plan, clips["disc"], made.folder)
        assert failed(checks) == [PLAN_CHECK]


# --------------------------------------------------------------------------- #
# The whole tool
# --------------------------------------------------------------------------- #
def lines_of(output: str, mark: str) -> list[str]:
    """The lines of the tool's output that begin with ``mark`` (✓ or ✗), without it."""
    return [line.strip()[1:].strip() for line in output.splitlines() if line.strip()[:1] == mark]


@slow
def test_the_quick_disc_with_the_picture_tracks_is_built_checked_and_documented(
    tmp_path: Path,
) -> None:
    out = tmp_path / "essai-images"
    done = make(out, "--bitmap-subtitles")  # not --draft: the draft encoding is not High 4.1
    assert done.returncode == 0, done.stdout[-3000:] + done.stderr[-2000:]
    assert "RESULT: all passed" in done.stdout
    assert lines_of(done.stdout, "✗") == []
    passed = lines_of(done.stdout, "✓")
    for wanted in (f"{READ_BACK} — DVD 6, DVB 6", *PICTURE_CHECKS, PLAN_CHECK,
                   "00001.m2ts: PGS tracks — 0x1200, 0x1201, 0x1202, 0x1203, 0x1204",
                   "movie: DVD (converted) subtitles timestamped per the decoder model",
                   "movie: DVB (converted) subtitles timestamped per the decoder model",
                   "movie: DVD (converted) subtitles shown on time",
                   "movie: DVB (converted) subtitles shown on time",
                   "00001.mpls: languages of the tracks (audio, then subtitles) — "
                   "fre, eng, fre, eng, ger, fre, eng"):  # fmt: skip
        assert any(line.startswith(wanted) for line in passed), wanted
    sheet = (out / "fiche-de-test.md").read_text(encoding="utf-8")
    assert "✗" not in sheet.split("## Player")[0]  # no software check failed
    assert "### P. " in sheet and "Not tried on a player yet" in sheet
    for other in "GHIJKLMNO":
        assert f"### {other}. " not in sheet
    assert "`--bitmap-subtitles`, since 1.5.0, experimental, not tried on a player yet" in sheet
    rows = [line.split(" | ")[0] for line in sheet.splitlines() if re.match(r"\| P\d ", line)]
    assert rows == [f"| P{k}" for k in range(1, 7)]
    assert not (out / "BDSTYLER_ESSAI.iso").exists()
    film = load_project(out / "essai.bdstyler").titles[0]
    assert [track.enabled for track in film.subtitle_tracks] == [True] * 5
    assert (out / "medias" / "film.dvd.sup").is_file() and (
        out / "medias" / "film.dvb.mkv"
    ).is_file()


@slow
def test_the_same_disc_made_without_its_two_tracks_fails_the_checks_of_them(
    tmp_path: Path,
) -> None:
    """The proof that the checks can fail: the project of the tool is made, then the two picture
    tracks are unticked, as a writer that left them out would leave the disc."""
    out = tmp_path / "essai-sans"
    script = """
import sys
import make_qualification_disc as tool

build = tool.q.build_project


def without(*args, **kwargs):
    assert kwargs["bitmap_subtitles"] is True  # the tool asks the project for the picture tracks
    project = build(*args, **kwargs)
    for track in project.titles[0].subtitle_tracks[3:]:
        track.enabled = False
    return project


tool.q.build_project = without
sys.exit(tool.main(["--quick", "--bitmap-subtitles", "--no-iso", "--out", sys.argv[1]]))
"""
    done = subprocess.run(
        [sys.executable, "-c", script, str(out)],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=1800,
        check=False, env={**os.environ, "PYTHONPATH": str(TOOLS)},
    )  # fmt: skip
    assert done.returncode == 1, done.stdout[-3000:] + done.stderr[-2000:]
    bad = lines_of(done.stdout, "✗")
    for wanted in (READ_BACK, PLAN_CHECK, "00001.m2ts: PGS tracks — 0x1200, 0x1201, 0x1202",
                   "movie: DVD (converted) subtitles timestamped per the decoder model",
                   "movie: DVB (converted) subtitles timestamped per the decoder model",
                   "movie: DVD (converted) subtitles shown on time — no such track",
                   "movie: DVB (converted) subtitles shown on time — no such track",
                   "00001.mpls: languages of the tracks"):  # fmt: skip
        assert any(line.startswith(wanted) for line in bad), wanted
    assert len(bad) == 8, bad
    passed = lines_of(done.stdout, "✓")
    assert any(line.startswith("movie: FR (SRT file) subtitles shown on time") for line in passed)
    assert "RESULT: 8 check(s) failed" in done.stdout
    sheet = (out / "fiche-de-test.md").read_text(encoding="utf-8")
    assert sheet.count("✗") >= 8


@pytest.mark.parametrize(
    ("other", "named"),
    [
        (["--copy"], "--copy"), (["--music"], "--music"), (["--interlaced"], "--interlaced"),
        (["--fields"], "--fields"), (["--keep-audio"], "--keep-audio"),
        (["--loudness"], "--loudness"), (["--cadence", "25"], "--cadence"),
        (["--subtitle-look", "low"], "--subtitle-look"),
        (["--video-format", "720"], "--video-format 720"),
    ],
)  # fmt: skip
def test_the_picture_tracks_do_not_go_with_the_other_options(
    tmp_path: Path, other: list[str], named: str
) -> None:
    out = tmp_path / "refuse"
    done = make(out, "--bitmap-subtitles", *other, timeout=300)
    assert done.returncode == 2
    assert f"--bitmap-subtitles does not go with {named}:" in done.stderr
    assert not out.exists()  # nothing made before the refusal
