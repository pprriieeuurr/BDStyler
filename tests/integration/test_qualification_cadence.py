"""The qualification discs at 25 and at 29.97 frames per second (``--cadence``), really made.

Two groups. The first is quick (a few seconds of ffmpeg, no disc): the source at twice the rate
that the tool makes and the readers that judge the two titles made from it, on clips that ffmpeg
makes the two ways that BDStyler has (one picture in two dropped; real fields built), each judge
shown to refuse the clip of the other way. The second is slow (``--run-slow``): the whole tool run
in its short version, **without** ``--draft`` (the draft encoding is not High 4.1: each of the four
clips then fails the check that says so), once per rate, and the options it refuses.

Nothing here says what a player does with these discs: none was tried (``docs/QUALIFICATION.md``,
checklist K).
"""

from __future__ import annotations

import importlib.util
import shutil
import subprocess
import sys
from collections.abc import Iterator
from dataclasses import dataclass, replace
from fractions import Fraction
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from bdstyler.core import qualification as q

ROOT = Path(__file__).resolve().parents[2]
TOOLS = ROOT / "tools"
TOOL = TOOLS / "make_qualification_disc.py"

pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("real_tools")]
slow = pytest.mark.slow
RATES = ["25", "29.97"]
TEXT = {"25": "25/1", "29.97": "30000/1001"}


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


def length(path: Path) -> float:
    done = subprocess.run(
        [shutil.which("ffprobe") or "ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=nokey=1:noprint_wrappers=1", str(path)],
        capture_output=True, text=True, timeout=120, check=True,
    )  # fmt: skip
    return float(done.stdout)


@pytest.fixture(scope="module")
def tool() -> Iterator[ModuleType]:
    """``tools/qualification_cadence.py`` loaded by its path, as the script finds it."""
    sys.path.insert(0, str(TOOLS))
    spec = importlib.util.spec_from_file_location(
        "bdstyler_qualification_cadence_integration", TOOLS / "qualification_cadence.py"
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
    cadence: Any  # the Cadence of the tool
    source: Path
    dropped: Path  # one picture in two dropped, whole pictures
    built: Path  # real fields from the pictures, the top one first, MBAFF


@pytest.fixture(scope="module", params=RATES)
def clips(
    request: pytest.FixtureRequest, tool: ModuleType, tmp_path_factory: pytest.TempPathFactory
) -> Clips:
    """The source that the tool makes (3 s: the bar crosses the picture once and starts again),
    and the two clips that BDStyler makes from it, the way its encoder does.
    """
    cadence = tool.CADENCES[request.param]
    folder = tmp_path_factory.mktemp(f"cadence-{request.param}")
    source = tool.make_source(folder, replace(q.QUICK, cadence_seconds=3), cadence)
    dropped, built = folder / "dropped.m2ts", folder / "built.m2ts"
    x264 = ["-c:v", "libx264", "-preset", "ultrafast", "-crf", "18", "-pix_fmt", "yuv420p"]
    m2ts = ["-an", "-f", "mpegts", "-mpegts_m2ts_mode", "1"]
    run_ffmpeg(
        "-i", source, "-vf",
        f"select='not(mod(n\\,2))',setpts=N/({cadence.text})/TB,fps={cadence.text}",
        *x264, *m2ts, dropped,
    )  # fmt: skip
    run_ffmpeg(
        "-i", source, "-vf", "format=yuv420p,interlace=scan=tff",
        *x264, "-x264-params", "tff=1:pic-struct=1", *m2ts, built,
    )  # fmt: skip
    return Clips(cadence, source, dropped, built)


def failed(checks: list[Any]) -> list[str]:
    return [check.name for check in checks if not check.ok]


class TestTheSource:
    def test_it_runs_at_twice_the_rate_of_the_disc(self, clips: Clips, tool: ModuleType) -> None:
        assert tool._is(tool._rate_of(clips.source), clips.cadence.double)
        assert probe(clips.source, "stream=width") == "1920"
        assert probe(clips.source, "stream=height") == "1080"
        assert probe(clips.source, "stream=field_order") in ("progressive", "unknown")
        assert abs(length(clips.source) - 3) <= 0.1

    def test_the_bar_moves_at_every_picture_and_starts_again(
        self, clips: Clips, tool: ModuleType
    ) -> None:
        # the pictures are whole: the two fields that are read of one of them show one position
        double = float(Fraction(clips.cadence.double))
        seen = tool.motion(
            tool.bar_positions(clips.source, round(6 * double))
        )  # 3 s, 2 fields each
        assert seen is not None
        assert seen.pairs and seen.back == 0 and seen.wraps >= 1
        assert seen.size == pytest.approx(720 / double, abs=3)  # 14.4 px at 50, 12 at 59.94


class TestTheJudges:
    def test_the_picture_dropped_clip_passes_its_checks(
        self, clips: Clips, tool: ModuleType
    ) -> None:
        checks = tool.check_dropped(clips.cadence, clips.dropped)
        assert len(checks) == 2 and failed(checks) == [], [c.detail for c in checks]

    def test_the_built_clip_passes_its_checks(self, clips: Clips, tool: ModuleType) -> None:
        checks = tool.check_built(clips.cadence, clips.built)
        assert len(checks) == 4 and failed(checks) == [], [c.detail for c in checks]

    def test_the_dropped_checks_refuse_the_built_clip(self, clips: Clips, tool: ModuleType) -> None:
        # both of them: it is not whole pictures, and its bar does not stand still in pairs
        assert len(failed(tool.check_dropped(clips.cadence, clips.built))) == 2

    def test_every_built_check_refuses_the_dropped_clip(
        self, clips: Clips, tool: ModuleType
    ) -> None:
        assert len(failed(tool.check_built(clips.cadence, clips.dropped))) == 4

    def test_the_built_checks_refuse_fields_in_the_wrong_order(
        self, clips: Clips, tool: ModuleType, tmp_path: Path
    ) -> None:
        wrong = tmp_path / "bottom.m2ts"
        run_ffmpeg(
            "-i", clips.source, "-vf", "format=yuv420p,interlace=scan=bff",
            "-c:v", "libx264", "-preset", "ultrafast", "-crf", "18", "-pix_fmt", "yuv420p",
            "-x264-params", "bff=1:pic-struct=1", "-an", "-f", "mpegts", "-mpegts_m2ts_mode", "1",
            wrong,
        )  # fmt: skip
        found = failed(tool.check_built(clips.cadence, wrong))
        assert any("top field first (ffprobe" in name for name in found)
        assert any("the top one first (idet)" in name for name in found)

    def test_the_built_checks_refuse_a_bar_that_stops(
        self, clips: Clips, tool: ModuleType, tmp_path: Path
    ) -> None:
        # the same fields, but the picture of one in two repeated: the bar waits a field
        slow = tmp_path / "waits.m2ts"
        run_ffmpeg(
            "-i", clips.source, "-vf", "select='not(mod(n\\,2))',fps=" + clips.cadence.double
            + ",format=yuv420p,interlace=scan=tff",
            "-c:v", "libx264", "-preset", "ultrafast", "-crf", "18", "-pix_fmt", "yuv420p",
            "-x264-params", "tff=1:pic-struct=1", "-an", "-f", "mpegts", "-mpegts_m2ts_mode", "1",
            slow,
        )  # fmt: skip
        found = failed(tool.check_built(clips.cadence, slow))
        assert [name for name in found if "the bar moves at every field" in name], found

    def test_the_source_is_read_at_twice_the_rate_of_the_clips(
        self, clips: Clips, tool: ModuleType, tmp_path: Path
    ) -> None:
        stream = tmp_path / "STREAM"
        stream.mkdir()
        for number in (1, 2, 3, 4):  # the four clips of a disc, here the same one
            shutil.copy(clips.dropped, stream / f"{number:05d}.m2ts")
        checks = tool.check_rates(clips.cadence, clips.source, stream)
        assert [c.ok for c in checks] == [True] * 5, [c.detail for c in checks]
        # a source at the rate of the disc is not a source at twice that rate
        wrong = tool.check_rates(clips.cadence, clips.dropped, stream)
        assert next(c.ok for c in wrong) is False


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
@pytest.mark.parametrize("rate", RATES)
def test_the_quick_disc_at_each_rate_is_built_checked_and_documented(
    tmp_path: Path, rate: str
) -> None:
    out = tmp_path / f"cadence-{rate}"
    done = make(out, "--cadence", rate)  # not --draft: the draft encoding is not High 4.1
    assert done.returncode == 0, done.stdout[-3000:] + done.stderr[-2000:]
    assert "RESULT: all passed" in done.stdout
    # the plan says what it does to each title, and that it is not tried
    assert f"« {q.CADENCE_DROPPED_NAME} » : " in done.stdout
    assert "une image sur deux supprimée" in done.stdout
    assert (
        f"« {q.CADENCE_FIELDS_NAME} » : " in done.stdout and "vraies trames, 1080i" in done.stdout
    )
    assert "non essayé sur une platine" in done.stdout
    assert f"Encodage du film 3/4 : {q.CADENCE_DROPPED_NAME}" in done.stdout
    assert f"Encodage du film 4/4 : {q.CADENCE_FIELDS_NAME}" in done.stdout
    sheet = (out / "fiche-de-test.md").read_text(encoding="utf-8")
    assert "✗" not in sheet.split("## Player")[0]  # no software check failed
    shown = "50" if rate == "25" else "59.94"
    for line in (
        f"| cadence.mkv: {shown} pictures a second (ffprobe) | ✓ |",
        f"| 00001.m2ts: {rate} pictures a second (ffprobe) | ✓ |",
        f"| 00004.m2ts: {rate} pictures a second (ffprobe) | ✓ |",
        f"| disc: 1080i at {rate} declared (index.bdmv, CLPI of the four clips) | ✓ |",
        "| 00003.m2ts: whole pictures, no fields (ffprobe field_order, idet) | ✓ |",
        f"| 00003.m2ts: one picture in two dropped, {rate} positions a second | ✓ |",
        "| 00004.m2ts: 1080i, top field first (ffprobe field_order) | ✓ | tt |",
        "| 00004.m2ts: fields of different times, the top one first (idet) | ✓ |",
        "| 00004.m2ts: fields coded as MBAFF (SPS) | ✓ |",
        f"| 00004.m2ts: the bar moves at every field, never back ({shown} positions"
        " a second) | ✓ |",
    ):
        assert line in sheet, line
    # the checklist of these discs, and no other optional one
    assert "### K. " in sheet and "smooth horizontal pan, no combing, no field-order" in sheet
    for other in "GHIJ":
        assert f"### {other}. " not in sheet
    assert f"`--cadence {rate}`, experimental, not tried on a player yet" in sheet
    assert q.CADENCE_DROPPED_NAME in sheet and q.CADENCE_FIELDS_NAME in sheet
    assert not (out / "BDSTYLER_ESSAI.iso").exists()
    # what is on the disc
    stream = out / "BDSTYLER_ESSAI" / "BDMV" / "STREAM"
    for number in (1, 2, 3, 4):
        assert probe(stream / f"{number:05d}.m2ts", "stream=r_frame_rate") == TEXT[rate]
    assert probe(stream / "00004.m2ts", "stream=field_order") == "tt"
    for number in (3, 4):  # the quick version: 20 s, as the interlaced title of the other discs
        assert abs(length(stream / f"{number:05d}.m2ts") - 20) <= 0.5
    media = out / "medias" / "cadence.mkv"
    assert media.is_file() and abs(length(media) - 20) <= 0.5


@pytest.mark.parametrize("other", ["--copy", "--music", "--interlaced", "--fields"])
def test_cadence_does_not_go_with_the_other_options(tmp_path: Path, other: str) -> None:
    out = tmp_path / "refuse"
    done = make(out, "--cadence", "25", other, timeout=300)
    assert done.returncode == 2
    assert f"--cadence does not go with {other}" in done.stderr
    assert not out.exists()  # nothing made before the refusal


def test_cadence_takes_the_two_rates_of_1080i_only(tmp_path: Path) -> None:
    out = tmp_path / "refuse"
    done = make(out, "--cadence", "23.976", timeout=300)
    assert done.returncode == 2 and "invalid choice" in done.stderr
    assert not out.exists()
