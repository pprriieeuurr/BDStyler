"""The qualification disc made with ``--subtitle-look``, really made and read back.

Two groups. The first is quick (a few seconds of ffmpeg, no disc): a clip with the three subtitle
tracks of the movie at their PIDs, whose pictures the Qt-free renderer draws with the look and with
the default look, the tool's reading of it (ffmpeg takes each stream out of the clip, ``bdmvkit``
reads it) shown to give the pictures that were muxed, and the judge shown to pass the one clip and
to fail the other. The second is slow (``--run-slow``): the whole tool run in its short version,
**without** ``--draft`` (the draft encoding is not High 4.1), for each margin: everything passes,
and with the same project forced back to the default look, which must fail the checks of the
pictures and of the plan (a judge that cannot fail proves nothing), and the options it refuses.

Nothing here says what a player does with this disc: none was tried (``docs/QUALIFICATION.md``,
checklist O).
"""

from __future__ import annotations

import os
import subprocess
import sys
from collections.abc import Callable, Iterator
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any

import pytest

from bdstyler.core import qualification as q
from bdstyler.core import qualification_subtitles as looks
from bdstyler.core.project_io import load_project
from bdstyler.models import DiscSettings, SubtitleColor, SubtitleMargin, SubtitleOutline

from ..core.qualification_subtitles_support import YELLOW_LARGE, Studio, looks_disc
from .audio_keep_support import ffmpeg_with
from .qualification_tools_support import TOOLS, loaded_tool, make, run_ffmpeg

kit = pytest.importorskip("bdmvkit.pgs")
pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("real_tools")]


def slow(test: Callable[..., Any]) -> Callable[..., Any]:
    """The tests that run the whole tool: slow, and in need of more of ffmpeg than the others."""
    return pytest.mark.slow(pytest.mark.usefixtures("_tool_ffmpeg")(test))


#: The names of the six checks of the pictures, by their first words, in the tool's order.
PICTURE_CHECKS = (
    "movie FR, EN: a box behind the text",
    "movie FR, EN: the thick outline",
    "movie FR, EN: the margin",
    "movie: track 1 white and track 2 yellow",
    "movie: track 2 larger than track 1",
    "movie DE (track 3, a PGS track of the video)",
)
PLAN_CHECK = "the plan announces the box (experimental) and the track that keeps its look"


@pytest.fixture(scope="module", autouse=True)
def _ffmpeg() -> None:
    """The clips of the quick group are made with x264: skipped without it, failing where the tools
    are required (the CI job with ffmpeg).
    """
    ffmpeg_with("libx264")


@pytest.fixture(scope="module")
def _tool_ffmpeg() -> None:
    """The whole tool burns text in its clips and makes AC-3 sound: it needs more of ffmpeg."""
    ffmpeg_with("ac3")
    ffmpeg_with("drawtext", kind="filter")


@pytest.fixture(scope="module")
def tool() -> Iterator[ModuleType]:
    """``tools/qualification_subtitles.py`` loaded by its path, as the script finds it."""
    yield from loaded_tool("qualification_subtitles.py")


@pytest.fixture(scope="module")
def studio(bundled_fonts: Path) -> Studio:
    return Studio(bundled_fonts)


def clip_of(
    studio: Studio, folder: Path, name: str, disc: DiscSettings, *, tracks: int = 3
) -> Path:
    """A clip with the PIDs of the movie of the disc (picture 0x1011, subtitles 0x1200 and the
    next ones) whose subtitle tracks are the pictures that ``disc`` makes: French and English as
    the disc draws them (the English one yellow and large when the disc has the look), German as
    the tool makes it. The picture is a flat one as long as the subtitles.
    """
    english = YELLOW_LARGE if disc.subtitle_box else None
    styles = studio.styles(disc, english)
    sups = [studio.write(label, style, folder / f"{name}-{label}.sup") for label, style in styles]
    clip = folder / f"{name}.m2ts"
    picture = f"color=c=0x203040:size=1920x1080:rate=24000/1001:duration={q.QUICK.film_seconds}"
    inputs = [arg for sup in sups[:tracks] for arg in ("-i", sup)]
    maps = [arg for k in range(tracks) for arg in ("-map", f"{k + 1}:s")]
    pids = [arg for k in range(tracks) for arg in ("-streamid", f"{k + 1}:0x{0x1200 + k:04x}")]
    run_ffmpeg(
        "-f", "lavfi", "-i", picture, *inputs, "-map", "0:v", *maps,
        "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:s", "copy",
        "-streamid", "0:0x1011", *pids, "-f", "mpegts", clip,
    )  # fmt: skip
    return clip


@pytest.fixture(scope="module")
def clips(studio: Studio, tmp_path_factory: pytest.TempPathFactory) -> dict[str, Path]:
    folder = tmp_path_factory.mktemp("look-clips")
    return {
        "low": clip_of(studio, folder, "low", looks_disc("low")),
        "high": clip_of(studio, folder, "high", looks_disc("high")),
        "default": clip_of(studio, folder, "default", DiscSettings()),
        "two": clip_of(studio, folder, "two", looks_disc("low"), tracks=2),
    }


# --------------------------------------------------------------------------- #
# Reading a clip
# --------------------------------------------------------------------------- #
class TestReadingAClip:
    def test_the_pictures_that_the_tool_reads_are_the_ones_that_were_muxed(
        self, tool: ModuleType, studio: Studio, clips: dict[str, Path], tmp_path: Path
    ) -> None:
        wanted = studio.tracks(looks_disc("low"), YELLOW_LARGE)
        found = tool.read_tracks(clips["low"])
        assert len(found) == 3
        for track, was in zip(found, wanted, strict=True):
            assert [s[:4] for s in track.shots] == [s[:4] for s in was.shots]  # where they are
            assert track.fill == was.fill
            for read, made in zip(track.shots, was.shots, strict=True):
                assert (read.box, read.black, read.light) == (made.box, made.black, made.light)

    def test_the_pids_are_those_of_the_movie_and_each_track_is_its_own(
        self, tool: ModuleType, clips: dict[str, Path]
    ) -> None:
        fr, en, de = tool.read_tracks(clips["low"])
        assert fr.fill is not None and en.fill is not None and de.fill is not None
        assert (fr.fill[2], en.fill[2], de.fill[2]) == (128, 24, 128)  # white, yellow, white
        assert min(s.box for s in fr.shots) > 0.2 > max(s.box for s in de.shots)

    def test_a_clip_that_lacks_a_track_fails_with_what_ffmpeg_said(
        self, tool: ModuleType, clips: dict[str, Path]
    ) -> None:
        with pytest.raises(tool.QualificationError, match=r"matches no streams|Stream map"):
            tool.read_tracks(clips["two"])

    def test_the_checks_of_a_clip_that_lacks_a_track_say_so_and_still_judge_the_plan(
        self, tool: ModuleType, clips: dict[str, Path]
    ) -> None:
        plan = SimpleNamespace(titles=[], warnings=[])
        found = tool.checks(plan, clips["two"], "low")
        assert [(c.name, c.ok) for c in found] == [
            ("the subtitle tracks of the movie are read back", False), (PLAN_CHECK, False),
        ]  # fmt: skip
        assert "0x1202" in found[0].detail

    def test_a_file_that_is_not_a_clip_fails_the_same_way(
        self, tool: ModuleType, tmp_path: Path
    ) -> None:
        nothing = tmp_path / "00001.m2ts"
        nothing.write_bytes(b"not a transport stream")
        with pytest.raises(tool.QualificationError):
            tool.read_tracks(nothing)


class TestTheJudgeOnAClip:
    @pytest.mark.parametrize("key", ["low", "high"])
    def test_the_clip_of_the_look_passes_every_check_of_its_pictures(
        self, tool: ModuleType, clips: dict[str, Path], key: str
    ) -> None:
        plan = SimpleNamespace(titles=[], warnings=[])
        checks = tool.checks(plan, clips[key], key)
        assert [c.ok for c in checks[:7]] == [True] * 7, [(c.name, c.detail) for c in checks]
        for check, head in zip(checks[1:7], PICTURE_CHECKS, strict=True):
            assert check.name.startswith(head)

    @pytest.mark.parametrize("key", ["low", "high"])
    def test_the_clip_of_the_default_look_fails_what_the_look_changes(
        self, tool: ModuleType, clips: dict[str, Path], key: str
    ) -> None:
        checks = tool.checks(SimpleNamespace(titles=[], warnings=[]), clips["default"], key)
        assert [c.ok for c in checks[:7]] == [True, False, False, False, False, False, True]
        assert not checks[-1].ok  # and the plan said nothing about the box or the German track

    def test_a_clip_of_the_other_margin_fails_the_margin_alone(
        self, tool: ModuleType, clips: dict[str, Path]
    ) -> None:
        checks = tool.checks(SimpleNamespace(titles=[], warnings=[]), clips["low"], "high")
        assert [c.ok for c in checks[:7]] == [True, True, True, False, True, True, True]
        assert "FR bottom 60 px" in checks[3].detail

    def test_a_disc_whose_default_look_is_drawn_with_the_options_of_the_other_fails_too(
        self, tool: ModuleType, studio: Studio, tmp_path: Path
    ) -> None:
        """Only the thick outline and the margin, with no box and no colour: three checks fail."""
        disc = DiscSettings(
            subtitle_outline=SubtitleOutline.THICK, subtitle_margin=SubtitleMargin.LOW
        )
        clip = clip_of(studio, tmp_path, "half", disc)
        checks = tool.checks(SimpleNamespace(titles=[], warnings=[]), clip, "low")
        assert [c.ok for c in checks[1:7]] == [False, True, False, False, False, True]


# --------------------------------------------------------------------------- #
# The whole tool
# --------------------------------------------------------------------------- #
def lines_of(output: str, mark: str) -> list[str]:
    """The lines of the tool's output that begin with ``mark`` (✓ or ✗), without it."""
    return [line.strip()[1:].strip() for line in output.splitlines() if line.strip()[:1] == mark]


@slow
@pytest.mark.parametrize("key", ["low", "high"])
def test_the_quick_disc_with_the_look_of_its_subtitles_is_built_checked_and_documented(
    tmp_path: Path, key: str
) -> None:
    out = tmp_path / f"essai-{key}"
    done = make(out, "--subtitle-look", key)  # not --draft: the draft encoding is not High 4.1
    assert done.returncode == 0, done.stdout[-3000:] + done.stderr[-2000:]
    assert "RESULT: all passed" in done.stdout
    assert lines_of(done.stdout, "✗") == []
    passed = lines_of(done.stdout, "✓")
    for wanted in ("the subtitle tracks of the movie are read back (pictures) — FR 4, EN 4, DE 4",
                   *PICTURE_CHECKS, PLAN_CHECK):  # fmt: skip
        assert any(line.startswith(wanted) for line in passed), wanted
    gap = looks.look_of(key).gap
    margin = next(line for line in passed if line.startswith("movie FR, EN: the margin"))
    assert f"{gap} ±3 px" in margin and f"FR bottom {gap} px; FR top {gap} px" in margin
    assert "track 1 Cb 128, track 2 Cb 24" in next(
        line for line in passed if line.startswith("movie: track 1 white")
    )
    sheet = (out / "fiche-de-test.md").read_text(encoding="utf-8")
    assert "✗" not in sheet.split("## Player")[0]  # no software check failed
    assert "### O. " in sheet and "Not tried on a player yet" in sheet
    for other in "GHIJKLMN":
        assert f"### {other}. " not in sheet
    assert f"`--subtitle-look {key}`, since 1.5.0, not tried on a player yet" in sheet
    rows = [line.split(" | ")[0] for line in sheet.splitlines() if line.startswith("| O")]
    assert rows == [f"| O{k}" for k in range(1, 7)]
    assert not (out / "BDSTYLER_ESSAI.iso").exists()
    project = load_project(out / "essai.bdstyler")
    disc = project.disc
    assert (disc.subtitle_box, disc.subtitle_outline) == (True, SubtitleOutline.THICK)
    assert disc.subtitle_margin is looks.look_of(key).margin
    film = project.titles[0]
    assert [t.color for t in film.subtitle_tracks] == [
        None,
        SubtitleColor.YELLOW,
        SubtitleColor.YELLOW,
    ]


@slow
def test_the_same_disc_with_the_default_look_fails_the_pictures_and_the_plan(
    tmp_path: Path,
) -> None:
    """The proof that the checks can fail: the project of the tool is made, then its look is taken
    out of it, as a writer that ignored the settings would leave the disc.
    """
    out = tmp_path / "essai-sans"
    script = """
import sys
import make_qualification_disc as tool
from bdstyler.models import DiscSettings

build = tool.q.build_project
usual = DiscSettings()


def without(*args, **kwargs):
    project = build(*args, **kwargs)
    disc = project.disc
    disc.subtitle_box, disc.subtitle_outline = usual.subtitle_box, usual.subtitle_outline
    disc.subtitle_margin = usual.subtitle_margin
    for title in project.titles:
        for track in title.subtitle_tracks:
            track.color = track.size = None
    return project


tool.q.build_project = without
sys.exit(tool.main(["--quick", "--subtitle-look", "low", "--no-iso", "--out", sys.argv[1]]))
"""
    done = subprocess.run(
        [sys.executable, "-c", script, str(out)],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=1800,
        check=False, env={**os.environ, "PYTHONPATH": str(TOOLS)},
    )  # fmt: skip
    assert done.returncode == 1, done.stdout[-3000:] + done.stderr[-2000:]
    failed = lines_of(done.stdout, "✗")
    assert len(failed) == 6, failed
    for head in PICTURE_CHECKS[:5]:
        assert any(line.startswith(head) for line in failed), head
    assert any(line.startswith(PLAN_CHECK) and line.endswith("no warning") for line in failed)
    passed = lines_of(done.stdout, "✓")
    assert any(line.startswith(PICTURE_CHECKS[5]) for line in passed)  # DE: made so on any disc
    assert "RESULT: 6 check(s) failed" in done.stdout
    sheet = (out / "fiche-de-test.md").read_text(encoding="utf-8")
    assert sheet.count("✗") >= 6


@pytest.mark.parametrize(
    ("other", "named"),
    [
        (["--copy"], "--copy"), (["--music"], "--music"), (["--interlaced"], "--interlaced"),
        (["--fields"], "--fields"), (["--keep-audio"], "--keep-audio"),
        (["--loudness"], "--loudness"), (["--cadence", "25"], "--cadence"),
        (["--video-format", "720"], "--video-format 720"),
    ],
)  # fmt: skip
def test_the_look_does_not_go_with_the_other_options(
    tmp_path: Path, other: list[str], named: str
) -> None:
    out = tmp_path / "refuse"
    done = make(out, "--subtitle-look", "low", *other, timeout=300)
    assert done.returncode == 2
    assert f"--subtitle-look does not go with {named}:" in done.stderr
    assert not out.exists()  # nothing made before the refusal


def test_a_margin_that_does_not_exist_is_refused_by_the_parser(tmp_path: Path) -> None:
    done = make(tmp_path / "x", "--subtitle-look", "middle", timeout=300)
    assert done.returncode == 2 and "invalid choice: 'middle'" in done.stderr
