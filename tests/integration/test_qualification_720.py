"""The qualification disc at 1280x720, 50 pictures a second (``--video-format 720``), really made.

Two groups. The first is quick (a few seconds of ffmpeg, no disc): the clips that the tool's judges
read, made with ffmpeg the way the tool makes its own, and each judge shown to refuse the clip that
is wrong the way it is meant to find (a 1080 clip, a 25 pictures a second movie shown twice, a
1080 subtitle stream). The second is slow (``--run-slow``): the whole tool run in its short version,
**without** ``--draft`` (the draft encoding is not High 4.1), and the options it refuses.

Nothing here says what a player does with this disc: none was tried (``docs/QUALIFICATION.md``,
checklist L).
"""

from __future__ import annotations

import importlib.util
import shutil
import subprocess
import sys
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from bdstyler.bdmv.pgs import Display, write_pgs
from bdstyler.subtitles import Picture

ROOT = Path(__file__).resolve().parents[2]
TOOLS = ROOT / "tools"
TOOL = TOOLS / "make_qualification_disc.py"

pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("real_tools")]
slow = pytest.mark.slow
X264 = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p"]
BLURAY = ["-profile:v", "high", "-level:v", "4.1", "-bf", "2", "-g", "50"]
M2TS = ["-an", "-f", "mpegts", "-mpegts_m2ts_mode", "1"]


def run_ffmpeg(*arguments: str | Path) -> None:
    done = subprocess.run(
        [shutil.which("ffmpeg") or "ffmpeg", "-hide_banner", "-nostdin", "-v", "error", "-y",
         *map(str, arguments)],
        capture_output=True, text=True, timeout=600, check=False,
    )  # fmt: skip
    assert done.returncode == 0, done.stderr[-2000:]


def probe(path: Path, entries: str, select: str = "v:0") -> str:
    done = subprocess.run(
        [shutil.which("ffprobe") or "ffprobe", "-v", "error", "-select_streams", select,
         "-show_entries", entries, "-of", "default=nokey=1:noprint_wrappers=1", str(path)],
        capture_output=True, text=True, timeout=120, check=True,
    )  # fmt: skip
    return done.stdout.split()[0]  # ffprobe lists a TS program's video stream twice


@pytest.fixture(scope="module")
def tool() -> Iterator[ModuleType]:
    """``tools/qualification_720.py`` loaded by its path, as the script finds it."""
    sys.path.insert(0, str(TOOLS))
    spec = importlib.util.spec_from_file_location(
        "bdstyler_qualification_720_integration", TOOLS / "qualification_720.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # dataclasses looks for it there
    try:
        spec.loader.exec_module(module)
        yield module
    finally:
        sys.path.remove(str(TOOLS))
        for name in (spec.name, "qualification_support"):
            sys.modules.pop(name, None)


@dataclass(frozen=True)
class Clips:
    good: Path  # 1280x720 at 50, the bar at a new place at every picture
    shown_twice: Path  # a 25 pictures a second movie, each picture shown twice
    slow: Path  # the same pictures at 25 a second
    big: Path  # the same picture made 1920x1080


@pytest.fixture(scope="module")
def clips(tool: ModuleType, tmp_path_factory: pytest.TempPathFactory) -> Clips:
    """The movie of the tool (4 s: the bar crosses the picture once and starts again, and there
    are more than the pictures that the judge reads), as the tool's encoding makes it, and three
    that are wrong.
    """
    folder = tmp_path_factory.mktemp("clips-720")
    source = f"testsrc2=size={tool.SIZE[0]}x{tool.SIZE[1]}:rate=50:duration=4"
    graph = tool.moving(source, 4)
    good, twice, slow, big = (folder / f"{name}.m2ts" for name in ("good", "twice", "slow", "big"))
    run_ffmpeg("-f", "lavfi", "-i", graph, *X264, *BLURAY, *M2TS, good)
    run_ffmpeg(
        "-f", "lavfi", "-i", graph, "-vf", "select='not(mod(n\\,2))',fps=50",
        *X264, *BLURAY, *M2TS, twice,
    )  # fmt: skip
    run_ffmpeg("-f", "lavfi", "-i", graph, "-vf", "fps=25", *X264, *BLURAY, *M2TS, slow)
    run_ffmpeg("-f", "lavfi", "-i", graph, "-vf", "scale=1920:1080", *X264, *BLURAY, *M2TS, big)
    return Clips(good, twice, slow, big)


def failed(checks: list[Any]) -> list[str]:
    return [check.name for check in checks if not check.ok]


class TestTheJudges:
    def test_the_clip_of_the_tool_passes_its_checks(self, clips: Clips, tool: ModuleType) -> None:
        checks = tool.check_picture(clips.good)
        assert len(checks) == 2 and failed(checks) == [], [c.detail for c in checks]
        motion = tool.check_motion(clips.good)
        assert motion.ok, motion.detail

    def test_the_bar_is_found_in_every_picture_and_moves_by_the_same_step(
        self, clips: Clips, tool: ModuleType
    ) -> None:
        positions = tool.bar_positions(clips.good)
        assert len(positions) == tool.PICTURES_READ and None not in positions
        seen = tool.pan(positions[tool.SKIPPED :])
        assert seen is not None and seen.steady and seen.wraps >= 1
        assert seen.size == pytest.approx(tool.STEP, abs=tool.TOLERANCE / 2)
        half = tool.BAR_WIDTH / 2  # the position is the middle of the bar
        assert half - 2 <= min(positions) and max(positions) <= tool.SIZE[0] - half + 2

    def test_a_clip_of_1080_is_refused_by_both_picture_checks(
        self, clips: Clips, tool: ModuleType
    ) -> None:
        assert len(failed(tool.check_picture(clips.big))) == 2
        assert probe(clips.big, "stream=width") == "1920"

    def test_a_clip_at_25_pictures_a_second_is_refused(
        self, clips: Clips, tool: ModuleType
    ) -> None:
        found = failed(tool.check_picture(clips.slow))
        assert found and "50 pictures a second" in found[0]
        assert probe(clips.slow, "stream=r_frame_rate") == "25/1"

    def test_a_25_pictures_a_second_movie_shown_twice_is_not_50_different_pictures(
        self, clips: Clips, tool: ModuleType
    ) -> None:
        # it passes the picture checks (1280x720, 50 a second): only the bar tells
        assert failed(tool.check_picture(clips.shown_twice)) == []
        motion = tool.check_motion(clips.shown_twice)
        assert not motion.ok and "still" in motion.detail
        seen = tool.pan(tool.bar_positions(clips.shown_twice)[tool.SKIPPED :])
        assert seen is not None and not seen.steady and seen.still > 10
        assert seen.size == pytest.approx(2 * tool.STEP, abs=tool.TOLERANCE)

    def test_the_motion_judge_finds_no_bar_in_a_picture_without_one(
        self, tool: ModuleType, tmp_path: Path
    ) -> None:
        empty = tmp_path / "empty.m2ts"
        run_ffmpeg(
            "-f", "lavfi", "-i", "color=c=black:size=1280x720:rate=50:duration=4",
            *X264, *BLURAY, *M2TS, empty,
        )  # fmt: skip
        assert tool.pan(tool.bar_positions(empty)) is None
        assert not tool.check_motion(empty).ok


class TestThePictureOfTheSubtitles:
    def stream(self, folder: Path, size: tuple[int, int]) -> Path:
        """A subtitle stream (PGS) of ``size`` with two screens, in a Matroska file."""
        picture = Picture(rgba=b"\xff\xff\xff\xff" * 40 * 20, width=40, height=20, x=100, y=600)
        sup, found = folder / f"{size[0]}.sup", folder / f"{size[0]}.mkv"
        write_pgs(sup, [Display(1.0, 2.0, picture), Display(3.0, 4.0, picture)], size=size)
        run_ffmpeg("-i", sup, "-map", "0:s:0", "-c:s", "copy", found)
        return found

    def test_the_size_of_each_composition_is_read_from_the_stream(
        self, tool: ModuleType, tmp_path: Path
    ) -> None:
        small = tool.pgs_sizes(self.stream(tmp_path, (1280, 720)))
        assert small and set(small) == {(1280, 720)}
        assert tool.check_subtitles(self.stream(tmp_path, (1280, 720))).ok

    def test_a_stream_made_for_1920_by_1080_is_refused(
        self, tool: ModuleType, tmp_path: Path
    ) -> None:
        clip = self.stream(tmp_path, (1920, 1080))
        assert set(tool.pgs_sizes(clip)) == {(1920, 1080)}
        assert not tool.check_subtitles(clip).ok


# --------------------------------------------------------------------------- #
# The whole tool
# --------------------------------------------------------------------------- #
def make(out: Path, *options: str, timeout: int = 1800) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(TOOL), "--quick", *options, "--no-iso", "--out", str(out)],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout,
        check=False,
    )  # fmt: skip


@slow
def test_the_quick_720p_disc_is_built_checked_and_documented(tmp_path: Path) -> None:
    out = tmp_path / "essai-720"
    done = make(out, "--video-format", "720")  # not --draft: the draft encoding is not High 4.1
    assert done.returncode == 0, done.stdout[-3000:] + done.stderr[-2000:]
    assert "RESULT: all passed" in done.stdout
    assert "non essayé sur une platine" in done.stdout  # the plan says that it is experimental
    sheet = (out / "fiche-de-test.md").read_text(encoding="utf-8")
    assert "✗" not in sheet.split("## Player")[0]  # no software check failed
    for line in (
        "| 00001.m2ts: 1280×720 at 50 pictures a second, progressive (ffprobe) | ✓ |",
        "| 00001.m2ts: SPS says 1280×720, whole pictures, High level 4.1 | ✓ |",
        "| 00005.m2ts: 1280×720 at 50 pictures a second, progressive (ffprobe) | ✓ |",
        "| menus: IG plane 1280×720 at 50 (ICS of each menu) | ✓ |",
        "| 00001.m2ts: the compositions of the French subtitles are 1280×720 (PGS) | ✓ |",
    ):
        assert line in sheet, line
    assert "disc: 720p at 50 declared (index.bdmv, 5 CLPI, 9 PlayLists) | ✓ |" in sheet
    assert (
        "the bar moves 9.6 px at every picture, never back (50 positions a second) | ✓ |" in sheet
    )
    # the checklist of these discs, and no other optional one
    assert "### L. " in sheet and "Not tried on a player yet" in sheet
    for other in "GHIJK":
        assert f"### {other}. " not in sheet
    assert "`--video-format 720`, experimental, not tried on a player yet" in sheet
    assert not (out / "BDSTYLER_ESSAI.iso").exists()
    # what is on the disc
    stream = out / "BDSTYLER_ESSAI" / "BDMV" / "STREAM"
    clips = sorted(stream.glob("*.m2ts"))
    assert len(clips) == 5  # the movie, the bonus, the three menus
    for clip in clips:
        assert (probe(clip, "stream=width"), probe(clip, "stream=height")) == ("1280", "720")
        assert probe(clip, "stream=r_frame_rate") == "50/1"
        assert probe(clip, "stream=field_order") == "progressive"
    assert not (out / "medias" / "cadence.mkv").exists()


@pytest.mark.parametrize("other", ["--copy", "--music", "--interlaced", "--fields"])
def test_720_does_not_go_with_the_other_options(tmp_path: Path, other: str) -> None:
    out = tmp_path / "refuse"
    done = make(out, "--video-format", "720", other, timeout=300)
    assert done.returncode == 2
    assert f"--video-format 720 does not go with {other}" in done.stderr
    assert not out.exists()  # nothing made before the refusal


def test_720_does_not_go_with_a_cadence(tmp_path: Path) -> None:
    out = tmp_path / "refuse"
    done = make(out, "--video-format", "720", "--cadence", "25", timeout=300)
    assert done.returncode == 2 and "--video-format 720 does not go with --cadence" in done.stderr
    assert not out.exists()


@pytest.mark.parametrize("wrong", ["480", "720p", "4k"])
def test_the_format_is_1080_or_720(tmp_path: Path, wrong: str) -> None:
    out = tmp_path / "refuse"
    done = make(out, "--video-format", wrong, timeout=300)
    assert done.returncode == 2 and "invalid choice" in done.stderr
    assert not out.exists()
