"""The qualification disc whose movie keeps two sounds (``--keep-audio``), really made.

Two groups. The first is quick (a few seconds of ffmpeg, no disc): the movie that the tool makes
with its own ffmpeg arguments, and the readers that judge it, on clips that ffmpeg makes the way
the disc has them (the AC-3 tracks, the DTS copied, the lossless one written as LPCM), each judge
shown to refuse the clip that is wrong the way it is meant to find (two channels swapped, a depth
of 16 bits, a track missing). The second is slow (``--run-slow``): the whole tool run in its
short version, **without** ``--draft`` (the draft encoding is not High 4.1), and the options it
refuses.

Nothing here says what a player does with this disc: none was tried (``docs/QUALIFICATION.md``,
checklist M).
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from bdstyler.bdmv.audio_chain import lpcm_args
from bdstyler.core.project_io import load_project

from .audio_keep_support import ffmpeg_with
from .qualification_tools_support import TOOLS, loaded_tool, make, probe, run_ffmpeg

pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("real_tools")]
slow = pytest.mark.slow
SECONDS = 14  # a whole cycle of the six tones, and a little more
SWAPPED = "pan=5.1(side)|c0=c1|c1=c0|c2=c2|c3=c3|c4=c4|c5=c5"  # front left and right exchanged


@pytest.fixture(scope="module")
def tool() -> Iterator[ModuleType]:
    """``tools/qualification_audio.py`` loaded by its path, as the script finds it."""
    yield from loaded_tool("qualification_audio.py")


@pytest.fixture(scope="module")
def ffmpeg() -> str:
    return ffmpeg_with("dca", "pcm_bluray", "flac")


@pytest.fixture(scope="module")
def film(tool: ModuleType, ffmpeg: str, tmp_path_factory: pytest.TempPathFactory) -> Path:
    """The movie of the tool, without its picture: its two AC-3 tracks (the usual 2.0 and 5.1),
    then the DTS and the lossless track that ``film_arguments`` makes.
    """
    folder = tmp_path_factory.mktemp("film-audio")
    inputs, maps, options = tool.film_arguments(SECONDS, first_input=2)
    path = folder / "film.mkv"
    run_ffmpeg(
        "-f", "lavfi", "-i", f"sine=frequency=440:sample_rate=48000:duration={SECONDS}",
        "-f", "lavfi", "-i", f"sine=frequency=880:sample_rate=48000:duration={SECONDS}",
        *inputs, "-map", "0:a", "-map", "1:a", *maps,
        "-c:a:0", "ac3", "-ac:a:0", "2", "-c:a:1", "ac3", "-ac:a:1", "6", *options, path,
    )  # fmt: skip
    return path


def clip_of(film: Path, folder: Path, name: str, *, lossless: list[str], tracks: int = 4) -> Path:
    """The sound of ``film`` as the disc carries it: the AC-3 and the DTS tracks copied, the
    lossless one written as LPCM (24 bits, 48 kHz unless ``lossless`` says otherwise), each on the
    PID of its track, in a BDAV clip.
    """
    clip = folder / f"{name}.m2ts"
    maps = [item for k in range(tracks) for item in ("-map", f"0:a:{k}")]
    streamids = [item for k in range(tracks) for item in ("-streamid", f"{k}:{0x1100 + k}")]
    run_ffmpeg(
        "-i", film, *maps, "-c:a", "copy", *lossless if tracks == 4 else [], *streamids,
        "-f", "mpegts", "-mpegts_m2ts_mode", "1", clip,
    )  # fmt: skip
    return clip


@dataclass(frozen=True)
class Clips:
    good: Path
    swapped: Path  # the front left and the front right of the lossless track exchanged
    sixteen: Path  # the lossless track written at 16 bits
    short: Path  # the two AC-3 tracks only


@pytest.fixture(scope="module")
def clips(film: Path, ffmpeg: str, tmp_path_factory: pytest.TempPathFactory) -> Clips:
    folder = tmp_path_factory.mktemp("clips-audio")
    good = lpcm_args(3, 24, 48_000)
    return Clips(
        good=clip_of(film, folder, "good", lossless=good),
        swapped=clip_of(film, folder, "swapped", lossless=["-filter:a:3", SWAPPED, *good]),
        sixteen=clip_of(film, folder, "sixteen", lossless=lpcm_args(3, 16, 48_000)),
        short=clip_of(film, folder, "short", lossless=[], tracks=2),
    )


def failed(checks: list[Any]) -> list[str]:
    return [check.name for check in checks if not check.ok]


class TestTheMediaOfTheTool:
    def test_the_movie_has_the_four_tracks_that_the_checklist_says(
        self, tool: ModuleType, film: Path
    ) -> None:
        done = subprocess.run(
            [shutil.which("ffprobe") or "ffprobe", "-v", "error", "-select_streams", "a",
             "-show_entries",
             "stream=codec_name,channels,sample_rate,sample_fmt,bits_per_raw_sample"
             ":stream_tags=language,title", "-of", "json", str(film)],
            capture_output=True, text=True, timeout=60, check=True,
        )  # fmt: skip
        found = json.loads(done.stdout)["streams"]
        assert [(s["codec_name"], s["channels"]) for s in found] == [
            ("ac3", 2), ("ac3", 6), ("dts", 6), ("flac", 6),
        ]  # fmt: skip
        assert [s["tags"]["language"] for s in found[2:]] == ["fre", "eng"]
        assert [s["tags"]["title"] for s in found[2:]] == list(tool.TITLES)
        assert (found[3]["sample_fmt"], found[3]["bits_per_raw_sample"]) == ("s32", "24")
        assert {s["sample_rate"] for s in found} == {"48000"}


class TestTheJudges:
    def test_the_clip_of_the_tool_passes_its_checks(self, clips: Clips, tool: ModuleType) -> None:
        checks = tool.checks(clips.good)
        assert len(checks) == 4 and failed(checks) == [], [c.detail for c in checks]
        assert checks[0].detail == "ac3 2 0x1100, ac3 6 0x1101, dts 6 0x1102, pcm_bluray 6 0x1103"
        assert checks[1].detail == "DTS: profile DTS, 48000 Hz; LPCM: 48000 Hz, 24 bits"

    def test_each_tone_is_heard_in_its_own_channel_on_both_tracks(
        self, clips: Clips, tool: ModuleType
    ) -> None:
        for check in tool.check_tones(clips.good):
            assert check.ok, check.detail
            assert check.detail == (
                "front left 400 Hz, front right 500 Hz, center 600 Hz, LFE 60 Hz,"
                " rear left 700 Hz, rear right 800 Hz"
            )

    def test_the_lfe_of_both_tracks_is_heard_above_the_level_that_the_judge_asks_for(
        self, clips: Clips, tool: ModuleType
    ) -> None:
        for track in (tool.DTS, tool.LPCM):  # the DTS encoder keeps only part of the 60 Hz
            slots = tool.measure(tool.decode(clips.good, track))
            assert slots[3][3][0] > tool.HEARD

    def test_two_channels_exchanged_in_the_lpcm_track_are_found_and_the_dts_is_not_blamed(
        self, clips: Clips, tool: ModuleType
    ) -> None:
        dts, lpcm = tool.check_tones(clips.swapped)
        assert dts.ok and not lpcm.ok
        assert "slot 1 (front left, 400 Hz)" in lpcm.detail
        assert "slot 2 (front right, 500 Hz)" in lpcm.detail and "slot 3" not in lpcm.detail

    def test_a_lossless_track_written_at_16_bits_is_refused(
        self, clips: Clips, tool: ModuleType
    ) -> None:
        tracks, sound = tool.check_tracks(clips.sixteen)
        assert tracks.ok and not sound.ok and "LPCM: 48000 Hz, 16 bits" in sound.detail
        assert all(check.ok for check in tool.check_tones(clips.sixteen))  # the tones are there

    def test_a_clip_without_the_two_tracks_fails_its_checks_and_does_not_stop_the_tool(
        self, clips: Clips, tool: ModuleType
    ) -> None:
        found = tool.checks(clips.short)
        assert [c.ok for c in found] == [False, False, False, False]
        assert "cannot decode the sound track 3" in found[2].detail
        assert tool.sound_tracks(clips.short)[1]["channels"] == 6  # it has its two others

    def test_what_ffprobe_says_of_the_clip_is_what_the_check_reads(
        self, clips: Clips, tool: ModuleType
    ) -> None:
        assert probe(clips.good, "stream=codec_name", select="a:3") == "pcm_bluray"
        assert probe(clips.good, "stream=profile", select="a:2") == "DTS"
        assert [s["id"] for s in tool.sound_tracks(clips.good)] == [
            "0x1100", "0x1101", "0x1102", "0x1103",
        ]  # fmt: skip


# --------------------------------------------------------------------------- #
# The whole tool
# --------------------------------------------------------------------------- #
@slow
def test_the_quick_disc_with_its_sound_kept_is_built_checked_and_documented(
    tmp_path: Path,
) -> None:
    out = tmp_path / "essai-son"
    done = make(out, "--keep-audio")  # not --draft: the draft encoding is not High 4.1
    assert done.returncode == 0, done.stdout[-3000:] + done.stderr[-2000:]
    assert "RESULT: all passed" in done.stdout
    assert "copiée en DTS 5.1" in done.stdout and "gardée en LPCM 5.1 24 bits" in done.stdout
    assert "jamais essayé sur une platine" in done.stdout
    sheet = (out / "fiche-de-test.md").read_text(encoding="utf-8")
    assert "✗" not in sheet.split("## Player")[0]  # no software check failed
    clip = "00001.m2ts"
    for line in (
        f"| {clip}: sound tracks (codec, channels, PID) | ✓ | ac3 2 0x1100, ac3 6 0x1101,"
        " dts 6 0x1102, pcm_bluray 6 0x1103 |",
        f"| {clip}: the DTS track at 48 kHz, the LPCM track at 48 kHz and 24 bits | ✓ |",
        f"| {clip}: sound track 3 (DTS): the six tones, each in its own channel (decoded by"
        " ffmpeg) | ✓ | front left 400 Hz, front right 500 Hz, center 600 Hz, LFE 60 Hz,"
        " rear left 700 Hz, rear right 800 Hz |",
        f"| {clip}: sound track 4 (LPCM): the six tones, each in its own channel (decoded by"
        " ffmpeg) | ✓ |",
        "| 00001.mpls: languages of the tracks (audio, then subtitles) | ✓ |"
        " fre, eng, fre, eng, fre, eng, ger |",
        "| sound tracks: coding type and attributes of each, in the PlayList, the clip information"
        " and the PMT (independent judge) | ✓ | 3 checks out of 3 |",
    ):
        assert line in sheet, line
    # the checklist of these discs, and no other optional one
    assert "### M. " in sheet and "Not tried on a player yet" in sheet
    for other in "GHIJKL":
        assert f"### {other}. " not in sheet
    assert "`--keep-audio`, experimental, not tried on a player yet" in sheet
    assert not (out / "BDSTYLER_ESSAI.iso").exists()
    # what is on the disc, and in the project that can be opened in the editor
    stream = out / "BDSTYLER_ESSAI" / "BDMV" / "STREAM"
    assert probe(stream / "00001.m2ts", "stream=codec_name", select="a:2") == "dts"
    assert probe(stream / "00001.m2ts", "stream=codec_name", select="a:3") == "pcm_bluray"
    assert probe(stream / "00002.m2ts", "stream=codec_name", select="a:0") == "ac3"
    project = load_project(out / "essai.bdstyler")
    modes = [track.audio_mode.value for track in project.titles[0].audio_tracks]
    assert modes == ["auto", "auto", "keep", "keep"]
    assert {t.audio_mode.value for t in project.titles[1].audio_tracks} == {"auto"}


@pytest.mark.parametrize(
    ("other", "named"),
    [
        (["--copy"], "--copy"), (["--music"], "--music"), (["--interlaced"], "--interlaced"),
        (["--fields"], "--fields"), (["--cadence", "25"], "--cadence"),
        (["--video-format", "720"], "--video-format 720"),
    ],
)  # fmt: skip
def test_keep_audio_does_not_go_with_the_other_options(
    tmp_path: Path, other: list[str], named: str
) -> None:
    out = tmp_path / "refuse"
    done = make(out, "--keep-audio", *other, timeout=300)
    assert done.returncode == 2
    assert f"--keep-audio does not go with {named}:" in done.stderr
    assert not out.exists()  # nothing made before the refusal


def test_an_ffmpeg_without_a_dts_encoder_stops_the_tool_with_a_sentence(tmp_path: Path) -> None:
    """The tool asks for the encoders before it makes anything: here the check of the module is
    made to fail the way it does for a build that has no ``dca``.
    """
    out = tmp_path / "no-dca"
    script = """
import sys
import make_qualification_disc as tool
from qualification_support import QualificationError


def refuse():
    raise QualificationError("ffmpeg must have the dca encoder to make the sound of --keep-audio")


tool.audio_tool.require_encoders = refuse
sys.exit(tool.main(["--quick", "--keep-audio", "--no-iso", "--out", sys.argv[1]]))
"""
    done = subprocess.run(
        [sys.executable, "-c", script, str(out)],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300,
        check=False, env={**os.environ, "PYTHONPATH": str(TOOLS)},
    )  # fmt: skip
    assert done.returncode == 2, done.stdout[-1500:] + done.stderr[-1500:]
    assert "ERROR: ffmpeg must have the dca encoder" in done.stderr
    assert not (out / "medias").exists()  # nothing was made
