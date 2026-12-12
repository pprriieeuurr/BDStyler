"""The qualification disc whose sounds sit at very different levels (``--loudness``), really made.

Two groups. The first is quick (a few seconds of ffmpeg, no disc): the gains that the tool gives its
sounds, its meter read against the independent one of ``loudness_support.py`` on a clip that has
the PIDs of a disc, and the judges shown to pass the clip that is at the level and to refuse the
one that is not, or whose sound is too short. The second is slow (``--run-slow``): the whole tool
run in its short version, **without** ``--draft`` (the draft encoding is not High 4.1), with the
setting on — everything passes — and with the same project forced to have it off, which must fail
the checks of the levels and of the announcement (a judge that cannot fail proves nothing), and
the options it refuses.

Nothing here says what a player does with this disc: none was tried (``docs/QUALIFICATION.md``,
checklist N).
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from collections.abc import Iterator
from math import ceil
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any

import pytest

from bdstyler.core import qualification as q
from bdstyler.core.project_io import load_project

from .audio_keep_support import ffmpeg_with
from .loudness_support import meter as independent_meter
from .qualification_tools_support import TOOLS, loaded_tool, make, probe, run_ffmpeg

pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("real_tools")]
slow = pytest.mark.slow
PICTURE_S = 6  # the picture of a clip made here
TARGET = -23.0  # what the tests expect, written out again here: not read from the tool
#: How far the two meters (the tool's and the tests') may read the same sound apart (LU).
AGREEMENT = 0.2
#: What the tool's checks that look at the levels, and at the plan's announcement, are called.
LEVEL_CHECK = "-23 LUFS ±1, true peak under -1 dBFS"
ANNOUNCEMENT = "the AC-3 tracks that are encoded again are announced by the plan"


@pytest.fixture(scope="module", autouse=True)
def _ffmpeg() -> None:
    """The tool and the tests read the sounds with ``ebur128`` and make clips with x264 and AC-3:
    skipped without them, failing where the tools are required (the CI job with ffmpeg).
    """
    ffmpeg_with("ebur128", kind="filter")
    ffmpeg_with("libx264", "ac3")


@pytest.fixture(scope="module")
def tool() -> Iterator[ModuleType]:
    """``tools/qualification_loudness.py`` loaded by its path, as the script finds it."""
    yield from loaded_tool("qualification_loudness.py")


@pytest.fixture(scope="module")
def folder(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return tmp_path_factory.mktemp("loudness")


def sound_clip(tool: ModuleType, path: Path, lufs: float, *, sound_s: float = PICTURE_S) -> Path:
    """A clip with the PIDs of the disc (picture 0x1011, sound 0x1100): a flat picture and a tone
    at ``lufs`` (found by the tool's meter, then set), the sound made ``sound_s`` seconds long.
    """
    base = tool.meter(tool.sine(440, 10)).integrated
    run_ffmpeg(
        "-f", "lavfi", "-i", f"testsrc=size=320x180:rate=25:duration={PICTURE_S}",
        *tool.sine(440, ceil(sound_s), gain_db=lufs - base),
        "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "ultrafast",
        "-pix_fmt", "yuv420p", "-c:a", "ac3", "-b:a", "192k",
        "-streamid", "0:0x1011", "-streamid", "1:0x1100", "-f", "mpegts", path,
    )  # fmt: skip
    return path


def lone_plan(name: str = "Film d'essai") -> Any:
    """What the judges read of a plan: one title with one sound, and no menu."""
    title = SimpleNamespace(name=name, audio=[object()])
    return SimpleNamespace(titles=[title], menus=[])


# --------------------------------------------------------------------------- #
# The media of the tool
# --------------------------------------------------------------------------- #
class TestTheMediaOfTheTool:
    def test_each_source_is_made_at_its_level_by_the_gain_that_the_tool_measured(
        self, tool: ModuleType, folder: Path
    ) -> None:
        gains = tool.gains()
        wanted = {
            "film_french": (q.FILM_FRENCH_TONE, False, -35.0),
            "film_english": (q.FILM_ENGLISH_TONE, True, -30.0),
            "bonus": (q.BONUS_TONE, False, -20.0),
            "music": (q.MUSIC_NOTES[1], False, -12.0),
        }
        for name, (hertz, beeps, level) in wanted.items():
            gain = getattr(gains, name)
            assert gain is not None
            wav = folder / f"{name}.wav"
            run_ffmpeg(*tool.sine(hertz, 10, beeps=beeps, gain_db=gain), wav)
            found = independent_meter(wav).integrated
            # the two meters differ by a tenth or two, and the gain is rounded
            assert abs(found - level) <= 0.3, (name, found)

    def test_a_sine_without_a_gain_is_the_one_of_every_other_disc(
        self, tool: ModuleType, folder: Path
    ) -> None:
        plain, none = folder / "plain.wav", folder / "none.wav"
        run_ffmpeg(*tool.sine(440, 5), plain)
        run_ffmpeg(*tool.sine(440, 5, gain_db=None), none)
        assert plain.read_bytes() == none.read_bytes()
        louder = folder / "louder.wav"
        run_ffmpeg(*tool.sine(440, 5, gain_db=6.0), louder)
        rise = independent_meter(louder).integrated - independent_meter(plain).integrated
        assert abs(rise - 6.0) < 0.1

    def test_the_sources_are_judged_far_apart_when_they_are_and_not_when_they_are_not(
        self, tool: ModuleType, folder: Path
    ) -> None:
        sources: list[tuple[str, list[str]]] = []
        for number, gain in enumerate((-30.0, -20.0, -10.0)):
            wav = folder / f"spread{number}.wav"
            run_ffmpeg(*tool.sine(440, 5, gain_db=gain), wav)
            sources.append((f"s{number}", tool.source_sound(wav, 0)))
        assert tool.check_sources(sources).ok
        assert not tool.check_sources(sources[:1] + sources[:1]).ok  # the same sound twice
        assert not tool.check_sources([("nothing", ["-i", str(folder / "nothing.wav")])]).ok


# --------------------------------------------------------------------------- #
# The judges
# --------------------------------------------------------------------------- #
class TestTheJudges:
    def test_the_meter_of_the_tool_reads_a_clip_as_the_independent_one_does(
        self, tool: ModuleType, folder: Path
    ) -> None:
        clip = sound_clip(tool, folder / "at-target.m2ts", TARGET)
        ours = tool.meter(tool.clip_sound(clip, 0x1100))
        theirs = independent_meter(clip, "0:a:0")
        assert abs(ours.integrated - theirs.integrated) <= AGREEMENT
        assert abs(ours.peak - theirs.peak) <= AGREEMENT
        assert abs(ours.lra - theirs.lra) <= AGREEMENT
        assert abs(ours.integrated - TARGET) <= 0.5  # the AC-3 encoder adds its tenths

    def test_the_peak_that_the_tool_reads_is_the_true_peak_not_the_highest_sample(
        self, tool: ModuleType, folder: Path
    ) -> None:
        """A tone at a quarter of the rate, a phase away from its crests: its samples never reach
        its crest (-9 dBFS at the samples, -6 between them), as a tone does at a high pitch.
        """
        graph = "aevalsrc='0.5*sin(2*PI*12000*t+PI/4)':s=48000:d=3"
        wav = folder / "intersample.wav"
        run_ffmpeg("-f", "lavfi", "-i", graph, wav)
        ours = tool.meter(tool.source_sound(wav, 0))
        assert abs(ours.peak - independent_meter(wav).peak) <= AGREEMENT
        assert ours.peak > -7.0  # the highest sample alone would say -9

    def test_a_clip_at_the_target_passes_and_a_quiet_one_does_not(
        self, tool: ModuleType, folder: Path
    ) -> None:
        for lufs, ok in ((TARGET, True), (-22.2, True), (-35.0, False), (-12.0, False)):
            clip = sound_clip(tool, folder / f"level{lufs}.m2ts", lufs)
            reading = tool.meter(tool.clip_sound(clip, 0x1100))
            assert tool.level_check("a sound", reading).ok is ok, (lufs, reading)

    def test_the_levels_of_a_disc_are_read_in_its_stream_folder_by_pid(
        self, tool: ModuleType, folder: Path
    ) -> None:
        stream = folder / "STREAM"
        stream.mkdir(exist_ok=True)
        sound_clip(tool, stream / "00001.m2ts", TARGET)
        (check,) = tool.check_levels(lone_plan(), stream)
        assert check.ok, check.detail
        assert "Film d'essai" in check.name and "PID 0x1100" in check.name
        sound_clip(tool, stream / "00001.m2ts", -35.0)
        assert not tool.check_levels(lone_plan(), stream)[0].ok

    def test_a_clip_without_the_stream_fails_its_check_and_does_not_stop_the_tool(
        self, tool: ModuleType, folder: Path
    ) -> None:
        stream = folder / "NOSOUND"
        stream.mkdir(exist_ok=True)
        run_ffmpeg("-f", "lavfi", "-i", "testsrc=size=320x180:rate=25:duration=2",
                   "-c:v", "libx264", "-preset", "ultrafast", "-f", "mpegts",
                   stream / "00001.m2ts")  # fmt: skip
        (check,) = tool.check_levels(lone_plan(), stream)
        assert not check.ok and "ffmpeg cannot read the sound" in check.detail
        (check,) = tool.check_levels(lone_plan(), folder / "no such folder")
        assert not check.ok

    def test_what_ffprobe_says_of_the_clip_is_what_the_length_check_reads(
        self, tool: ModuleType, folder: Path
    ) -> None:
        clip = sound_clip(tool, folder / "lengths.m2ts", TARGET)
        found = tool.durations(clip)
        assert set(found) == {"0x1011", "0x1100"}
        assert found["0x1011"] == ("video", pytest.approx(float(probe(clip, "stream=duration"))))
        assert found["0x1100"] == ("audio", pytest.approx(PICTURE_S, abs=0.1))

    def test_a_sound_cut_short_fails_the_length_check_and_a_whole_one_passes(
        self, tool: ModuleType, folder: Path
    ) -> None:
        stream = folder / "LENGTHS"
        stream.mkdir(exist_ok=True)
        sound_clip(tool, stream / "00001.m2ts", TARGET)
        (whole,) = tool.check_lengths(lone_plan(), stream)
        assert whole.ok, whole.detail
        sound_clip(tool, stream / "00001.m2ts", TARGET, sound_s=3)
        (cut,) = tool.check_lengths(lone_plan(), stream)
        assert not cut.ok and "sound 3." in cut.detail and "picture 6.0" in cut.detail

    def test_the_filter_that_the_tool_needs_is_the_one_that_this_ffmpeg_has(
        self, tool: ModuleType
    ) -> None:
        tool.require_filters()  # does not raise: the module is skipped without the filter


# --------------------------------------------------------------------------- #
# The whole tool
# --------------------------------------------------------------------------- #
def lines_of(output: str, mark: str) -> list[str]:
    """The lines of the tool's output that begin with ``mark`` (✓ or ✗), without it."""
    return [line.strip()[1:].strip() for line in output.splitlines() if line.strip()[:1] == mark]


@slow
def test_the_quick_disc_with_its_sounds_at_different_levels_is_built_checked_and_documented(
    tmp_path: Path,
) -> None:
    out = tmp_path / "essai-volume"
    done = make(out, "--loudness")  # not --draft: the draft encoding is not High 4.1
    assert done.returncode == 0, done.stdout[-3000:] + done.stderr[-2000:]
    assert "RESULT: all passed" in done.stdout
    assert lines_of(done.stdout, "✗") == []
    passed = lines_of(done.stdout, "✓")
    for wanted in (
        "the sources are at very different levels (10 LU apart at least)",
        f"00001.m2ts (Film d'essai): sound 1 (PID 0x1100) at {LEVEL_CHECK}",
        f"00001.m2ts (Film d'essai): sound 2 (PID 0x1101) at {LEVEL_CHECK}",
        f"00002.m2ts (Bonus): sound 1 (PID 0x1100) at {LEVEL_CHECK}",
        f"00003.m2ts (Menu principal): sound 1 (PID 0x1100) at {LEVEL_CHECK}",
        f"{ANNOUNCEMENT} — Film d'essai: 1, Bonus: 1",
        "00001.m2ts (Film d'essai): no sound shorter than the picture",
        "00002.m2ts (Bonus): no sound shorter than the picture",
        "00003.m2ts (Menu principal): no sound shorter than the picture",
    ):
        assert any(line.startswith(wanted) for line in passed), wanted
    # the sources of the tool, as it measured them: each at the level that its name says
    spread = next(line for line in passed if line.startswith("the sources are at very"))
    heard = dict(re.findall(r"(film French|film English|bonus|music) (-\d+\.\d)", spread))
    wanted = {"film French": -35.0, "film English": -30.0, "bonus": -20.0, "music": -12.0}
    assert set(heard) == set(wanted), spread
    for name, level in wanted.items():
        assert abs(float(heard[name]) - level) <= 0.5, (name, spread)
    sheet = (out / "fiche-de-test.md").read_text(encoding="utf-8")
    assert "✗" not in sheet.split("## Player")[0]  # no software check failed
    assert "| 00001.m2ts (Film d'essai): sound 1 (PID 0x1100) at -23 LUFS ±1" in sheet
    # the checklist of these discs, and no other optional one
    assert "### N. " in sheet and "Not tried on a player yet" in sheet
    for other in "GHIJKLM":
        assert f"### {other}. " not in sheet
    assert "`--loudness`, not tried on a player yet" in sheet
    assert not (out / "BDSTYLER_ESSAI.iso").exists()
    # what is on the disc, measured again by the meter of the tests, and the project of the editor
    stream = out / "BDSTYLER_ESSAI" / "BDMV" / "STREAM"
    for clip, track in (("00001.m2ts", 0), ("00001.m2ts", 1), ("00002.m2ts", 0),
                        ("00003.m2ts", 0)):  # fmt: skip
        found = independent_meter(stream / clip, f"0:a:{track}")
        assert abs(found.integrated - TARGET) <= 1.0, (clip, track, found)
        assert found.peak < -1.0
    assert probe(stream / "00001.m2ts", "stream=codec_name", select="a:0") == "ac3"
    project = load_project(out / "essai.bdstyler")
    assert project.disc.normalize_loudness is True
    assert project.menus[0].music is not None


@slow
def test_the_same_disc_with_the_setting_off_fails_the_levels_and_the_announcement(
    tmp_path: Path,
) -> None:
    """The proof that the checks can fail: the project of the tool is made, then the setting is
    taken out of it, as a writer that ignored it would leave the disc.
    """
    out = tmp_path / "essai-sans"
    script = """
import sys
import make_qualification_disc as tool

build = tool.q.build_project


def without(*args, **kwargs):
    project = build(*args, **kwargs)
    project.disc.normalize_loudness = False
    return project


tool.q.build_project = without
sys.exit(tool.main(["--quick", "--loudness", "--no-iso", "--out", sys.argv[1]]))
"""
    done = subprocess.run(
        [sys.executable, "-c", script, str(out)],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=1800,
        check=False, env={**os.environ, "PYTHONPATH": str(TOOLS)},
    )  # fmt: skip
    assert done.returncode == 1, done.stdout[-3000:] + done.stderr[-2000:]
    failed = lines_of(done.stdout, "✗")
    assert len(failed) == 5, failed
    assert sum(LEVEL_CHECK in line for line in failed) == 4  # every sound of the disc
    assert sum(line.startswith(ANNOUNCEMENT) for line in failed) == 1
    announcement = next(line for line in failed if line.startswith(ANNOUNCEMENT))
    assert announcement.endswith("no warning")
    assert "RESULT: 5 check(s) failed" in done.stdout
    # the sources were at different levels all the same: it is the disc that did not change them
    assert any(line.startswith("the sources are at very different levels") for line in
               lines_of(done.stdout, "✓"))  # fmt: skip
    # what the sheet says of it
    sheet = (out / "fiche-de-test.md").read_text(encoding="utf-8")
    assert sheet.count("✗") >= 5


@pytest.mark.parametrize(
    ("other", "named"),
    [
        (["--copy"], "--copy"), (["--music"], "--music"), (["--interlaced"], "--interlaced"),
        (["--fields"], "--fields"), (["--keep-audio"], "--keep-audio"),
        (["--cadence", "25"], "--cadence"), (["--video-format", "720"], "--video-format 720"),
    ],
)  # fmt: skip
def test_loudness_does_not_go_with_the_other_options(
    tmp_path: Path, other: list[str], named: str
) -> None:
    out = tmp_path / "refuse"
    done = make(out, "--loudness", *other, timeout=300)
    assert done.returncode == 2
    assert f"--loudness does not go with {named}:" in done.stderr
    assert not out.exists()  # nothing made before the refusal


def test_an_ffmpeg_without_the_meter_stops_the_tool_with_a_sentence(tmp_path: Path) -> None:
    """The tool asks for the filter before it makes anything: here the listing of the filters
    that it reads is the one of a build that has no ``ebur128``.
    """
    out = tmp_path / "no-meter"
    script = """
import sys
import make_qualification_disc as tool

tool.loudness_tool.run = lambda command, **options: " ... volume          A->A  Change the volume"
sys.exit(tool.main(["--quick", "--loudness", "--no-iso", "--out", sys.argv[1]]))
"""
    done = subprocess.run(
        [sys.executable, "-c", script, str(out)],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300,
        check=False, env={**os.environ, "PYTHONPATH": str(TOOLS)},
    )  # fmt: skip
    assert done.returncode == 2, done.stdout[-1500:] + done.stderr[-1500:]
    assert "ERROR: ffmpeg must have the ebur128 filter" in done.stderr
    assert not (out / "medias").exists()  # nothing was made
