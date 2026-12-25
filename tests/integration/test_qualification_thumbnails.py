"""The qualification disc made with ``--thumbnails``, really made and read back.

Two groups. The first is quick: the picture that the tool cuts for a box (ffmpeg alone) and the
band that it burns across the movie are tried on small clips, and the options that the disc does
not go with are refused by the whole script before it makes anything. The second is slow
(``--run-slow``): the whole tool run in its short version, **without** ``--draft`` (the draft
encoding is not High 4.1): the first picture of the clips of the two menus and the pages of their
streams are read back by the code of ``bdstyler.diagnostics`` (which shares nothing with the
writer), the five boxes are judged against the frames that ffmpeg cuts from the videos, everything
passes, and with the frames taken off the disc, which must fail (a judge that cannot fail proves
nothing), in two ways: the project asked without the five buttons, and the frames cut but not
handed to the compilation.

Nothing here says what a player does with a frame burned in a menu: none was tried
(``docs/QUALIFICATION.md``, checklist T).
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from collections.abc import Callable, Iterator
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from bdstyler.core import qualification as q
from bdstyler.core import qualification_thumbnails as shots
from bdstyler.core.project_io import load_project

from .audio_keep_support import ffmpeg_with
from .qualification_tools_support import TOOL, TOOLS, loaded_tool, make, run_ffmpeg

pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("real_tools")]


def slow(test: Callable[..., Any]) -> Callable[..., Any]:
    """The tests that run the whole tool: slow, and in need of more of ffmpeg than the others."""
    return pytest.mark.slow(pytest.mark.usefixtures("_tool_ffmpeg")(test))


@pytest.fixture(scope="module")
def _tool_ffmpeg() -> None:
    """The whole tool makes clips with x264, burns text in them and makes AC-3 sound."""
    ffmpeg_with("libx264")
    ffmpeg_with("ac3")
    ffmpeg_with("drawtext", kind="filter")


@pytest.fixture(scope="module")
def tool() -> Iterator[ModuleType]:
    """``tools/qualification_thumbnails.py`` loaded by its path, as the script finds it."""
    yield from loaded_tool("qualification_thumbnails.py")


def rgb_at(command: list[str], x: int, y: int, size: tuple[int, int]) -> tuple[int, int, int]:
    """The color of the pixel (x, y) of the one picture that ffmpeg writes with ``command``."""
    done = subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostdin", "-v", "error", *command, "-frames:v", "1",
         "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
        capture_output=True, timeout=300, check=True,
    )  # fmt: skip
    assert len(done.stdout) == 3 * size[0] * size[1]
    start = 3 * (y * size[0] + x)
    return done.stdout[start], done.stdout[start + 1], done.stdout[start + 2]


def near(found: tuple[int, ...], wanted: tuple[int, ...], levels: int) -> bool:
    return all(abs(a - b) <= levels for a, b in zip(found, wanted, strict=True))


# --------------------------------------------------------------------------- #
# The picture of a box, cut by ffmpeg alone
# --------------------------------------------------------------------------- #


@pytest.fixture(scope="module")
def clip(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """1920 × 1080, 3 seconds: red on top, a green band where the band of the movie is
    (``BAND_ROWS``), blue under it; lossless, so that the colors are the stream's."""
    path = tmp_path_factory.mktemp("bands") / "bands.mkv"
    top, extent = shots.BAND_ROWS
    graph = (
        "color=c=0xC83232:s=1920x1080:r=24:d=3,"
        f"drawbox=x=0:y={top}:w=iw:h={extent}:color=0x32C832:t=fill,"
        f"drawbox=x=0:y={top + extent}:w=iw:h={1080 - top - extent}:color=0x3232C8:t=fill"
    )
    run_ffmpeg("-f", "lavfi", "-i", graph, "-c:v", "ffv1", path)
    return path


@pytest.mark.usefixtures("real_ffmpeg")
class TestTheFrameOfABox:
    def test_the_picture_is_the_size_of_the_box_and_is_the_middle_of_the_video(
        self, tool: ModuleType, clip: Path
    ) -> None:
        """Covered and cropped: 604 columns of 1920 means 200 rows of 1080, around the middle, so
        the band of the movie is the whole picture and neither the red nor the blue is in it."""
        picture = tool.expected_picture(clip, 1)
        assert (picture.width, picture.height) == shots.BOX_SIZE
        colours = {picture.rgba[i : i + 3] for i in range(0, len(picture.rgba), 4)}
        assert all(near(tuple(colour), (50, 200, 50), 4) for colour in colours), len(colours)
        assert {picture.rgba[i + 3] for i in range(0, len(picture.rgba), 4)} == {255}

    def test_the_first_picture_of_a_clip_is_decoded_at_the_size_asked(
        self, tool: ModuleType, clip: Path
    ) -> None:
        picture = tool.first_picture(clip, (1920, 1080))
        assert (picture.width, picture.height) == (1920, 1080)
        row = 4 * 1920 * 540
        assert near(tuple(picture.rgba[row : row + 3]), (50, 200, 50), 4)
        top = 4 * 1920 * 10
        assert near(tuple(picture.rgba[top : top + 3]), (200, 50, 50), 4)

    def test_a_clip_that_is_not_one_gives_an_error_that_names_it(
        self, tool: ModuleType, tmp_path: Path
    ) -> None:
        path = tmp_path / "nothing.mkv"
        path.write_bytes(b"not a video")
        with pytest.raises(tool.QualificationError, match=r"did not give nothing.mkv"):
            tool.expected_picture(path, 1)
        with pytest.raises(tool.QualificationError, match=r"first picture of nothing.mkv"):
            tool.first_picture(path, (1920, 1080))


@pytest.mark.usefixtures("real_ffmpeg")
class TestTheBandsOfTheMovie:
    def test_each_chapter_has_the_band_of_its_color_and_only_it(self, tool: ModuleType) -> None:
        starts = (0, 1, 2, 3)
        graph = tool.with_bands("testsrc2=size=1920x1080:rate=24:duration=4", starts, 4)
        for seconds, wanted in zip((0.5, 1.5, 2.5, 3.5), shots.BAND_COLOURS, strict=True):
            found = rgb_at(
                ["-f", "lavfi", "-i", graph, "-ss", str(seconds)], 100, 540, (1920, 1080)
            )
            assert near(found, wanted, 8), (seconds, found, wanted)

    def test_the_band_is_only_across_the_middle_of_the_picture(self, tool: ModuleType) -> None:
        graph = tool.with_bands("testsrc2=size=1920x1080:rate=24:duration=4", (0, 1, 2, 3), 4)
        top, extent = shots.BAND_ROWS
        inside = rgb_at(["-f", "lavfi", "-i", graph, "-ss", "0.5"], 100, top + 5, (1920, 1080))
        under = rgb_at(["-f", "lavfi", "-i", graph, "-ss", "0.5"], 100, top - 5, (1920, 1080))
        beyond = rgb_at(
            ["-f", "lavfi", "-i", graph, "-ss", "0.5"], 100, top + extent + 5, (1920, 1080)
        )
        assert near(inside, shots.BAND_COLOURS[0], 8)
        assert not near(under, shots.BAND_COLOURS[0], 40) and not near(
            beyond, shots.BAND_COLOURS[0], 40
        )


# --------------------------------------------------------------------------- #
# The whole tool
# --------------------------------------------------------------------------- #
def lines_of(output: str, mark: str) -> list[str]:
    """The lines of the tool's output that begin with ``mark`` (✓ or ✗), without it."""
    return [line.strip()[1:].strip() for line in output.splitlines() if line.strip()[:1] == mark]


#: The checks that the disc adds, by the first words of their names, in the tool's order.
GOT = "the pictures of the 5 videos were got before the menus were drawn, none kept"
ANNOUNCED = "the compilation says once that the thumbnails are experimental"
READ_BACK = "the menus are read back — 6 and 5 buttons"
JUDGED = (
    "menus: 6 and 5 buttons of three pictures of 620 × 110, 5 pictures of video of 604 × 63",
    "the 5 pictures of video are told apart: at least 30 levels between any two",
    "menus: the box of each button holds the picture of its video at its instant, within 25 levels",
    "menus: and not the picture of another button, 20 levels nearer to its own",
    "menus: the three pictures of each button are clear over the box of its video",
    "menus: the border of each state is round the video",
    "menus: the buttons that show no video are plain boxes, with no hole",
    "menus: palettes of at most 255 entries",
)
COUNTED, APART, SHOWN, NOT_ANOTHER, HOLES, BORDERS, PLAIN, PALETTE = JUDGED


@slow
def test_the_quick_disc_with_thumbnails_is_built_checked_and_documented(tmp_path: Path) -> None:
    out = tmp_path / "essai-vignettes"
    done = make(out, "--thumbnails")  # not --draft: the draft encoding is not High 4.1
    assert done.returncode == 0, done.stdout[-3000:] + done.stderr[-2000:]
    assert "RESULT: all passed" in done.stdout
    assert lines_of(done.stdout, "✗") == []
    passed = lines_of(done.stdout, "✓")
    for wanted in (GOT, ANNOUNCED, READ_BACK, *JUDGED):
        assert any(line.startswith(wanted) for line in passed), wanted
    for usual in (  # the checks of every disc still pass, A to F's software side included
        "the disc does what the plan asks (independent judge)",
        "menus: palette of the buttons, entry 255 left alone (independent judge)",
        "00001.m2ts: H.264 High 4.1 video, 1920×1080",
    ):
        assert any(line.startswith(usual) for line in passed), usual
    assert "Vignettes vidéo : 5 extraites." in done.stdout  # the batch, before the compilation
    sheet = (out / "fiche-de-test.md").read_text(encoding="utf-8")
    assert "✗" not in sheet.split("## Player")[0]  # no software check failed
    assert "### T. A frame of a video in the buttons" in sheet
    assert "Not tried on a player yet" in sheet
    for other in "GHIJKLMNOPQS":
        assert f"### {other}. " not in sheet
    assert "`--thumbnails`, since 2.2.0, not tried on a player yet" in sheet
    rows = [line.split(" | ")[0] for line in sheet.splitlines() if re.match(r"\| T\d ", line)]
    assert rows == [f"| T{k}" for k in range(1, 8)]
    assert not (out / "BDSTYLER_ESSAI.iso").exists()
    project = load_project(out / "essai.bdstyler")  # the project that was compiled
    main, chapters = project.menus[0].buttons(), project.menus[1].buttons()
    film, bonus = project.titles
    assert [b.thumbnail_title_id for b in chapters] == [film.id] * 4 + [None]
    assert [b.thumbnail_time_ms for b in chapters[:4]] == [1000, 11000, 21000, 31000]
    assert main[3].thumbnail_title_id == bonus.id and main[3].thumbnail_time_ms == 5000
    assert [b.label for b in main if b.thumbnail_title_id] == ["Bonus"]


@slow
def test_the_numbers_that_the_judge_measured_are_those_of_the_thresholds(tmp_path: Path) -> None:
    """The documents say what was measured; the thresholds keep a margin from it (a disc made
    here is not the one they were set from, but the same arithmetic)."""
    done = make(tmp_path / "essai-mesures", "--thumbnails")
    assert done.returncode == 0, done.stdout[-3000:] + done.stderr[-2000:]
    passed = lines_of(done.stdout, "✓")

    def number(head: str, pattern: str) -> float:
        line = next(line for line in passed if line.startswith(head))
        found = re.search(pattern, line)
        assert found, line
        return float(found.group(1))

    own = number(SHOWN, r"up to ([\d.]+) levels off")
    margin = number(NOT_ANOTHER, r"([\d.]+) levels nearer at least")
    nearest = number(APART, r"([\d.]+) levels between the two nearest")
    border = number(BORDERS, r"up to ([\d.]+) levels off")
    assert own * 2 <= shots.TOLERANCE, own
    assert margin >= shots.MARGIN * 1.25, margin
    assert nearest >= shots.APART * 1.25, nearest
    assert border <= shots.BORDER_MAX / 2, border
    holes = next(line for line in passed if line.startswith(HOLES))
    assert holes.endswith("0 pixels not clear in the boxes, 0 not opaque next to them")
    assert next(line for line in passed if line.startswith(PLAIN)).endswith(
        "0 pixels not opaque in the places of the boxes"
    )


@slow
def test_the_movie_of_the_disc_has_the_band_of_each_chapter(tmp_path: Path) -> None:
    out = tmp_path / "essai-bandes"
    done = make(out, "--thumbnails")
    assert done.returncode == 0, done.stdout[-3000:] + done.stderr[-2000:]
    clip = out / "BDSTYLER_ESSAI" / "BDMV" / "STREAM" / "00001.m2ts"
    for chapter, start in enumerate(q.QUICK.film_chapters):
        found = rgb_at(["-ss", str(start + 1), "-i", str(clip)], 100, 540, (1920, 1080))
        # the colors of the disc are converted with the matrix of a stream that is tagged: the
        # band is its own color to about 25 levels, and the others are over 100 away
        wanted = shots.BAND_COLOURS[chapter]
        assert near(found, wanted, 30), (chapter, found, wanted)
        others = [c for number, c in enumerate(shots.BAND_COLOURS) if number != chapter]
        assert not any(near(found, other, 60) for other in others), (chapter, found)


SCRIPT = """
import sys
import make_qualification_disc as tool

{patch}
sys.exit(tool.main(["--quick", "--thumbnails", "--no-iso", "--out", sys.argv[1]]))
"""
#: A disc made without the option: the project is not given its five buttons.
WITHOUT_THE_BUTTONS = """
tool.thumbnails_tool.configure = lambda project: None  # the tool asks, nothing is done
"""
#: A disc whose frames are cut but not handed to the compilation: the renderer is the plain one.
WITHOUT_THE_RENDERER = """
burned = tool.thumbnails_tool.burned


def forgetful(project, render_assets, asked):
    assert asked is True  # the tool asks for the frames
    _, batch = burned(project, render_assets, asked)
    return render_assets, batch


tool.thumbnails_tool.burned = forgetful
"""


def without(out: Path, patch: str) -> subprocess.CompletedProcess[str]:
    """The tool run in a process of its own, with ``patch`` applied to its module first; the
    ``PYTHONPATH`` of this process stays after ``tools/``, so that the package is the one that
    this run tests."""
    path = os.pathsep.join(filter(None, [str(TOOLS), os.environ.get("PYTHONPATH")]))
    return subprocess.run(
        [sys.executable, "-c", SCRIPT.format(patch=patch), str(out)],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=1800,
        check=False, env={**os.environ, "PYTHONPATH": path},
    )  # fmt: skip


@slow
def test_the_same_disc_made_without_its_five_buttons_fails_the_checks_of_them(
    tmp_path: Path,
) -> None:
    """The proof that the checks can fail: the project of the tool is not given its five buttons,
    as a disc made without the option would not be, and the tool checks it for them all the same."""
    out = tmp_path / "essai-sans"
    done = without(out, WITHOUT_THE_BUTTONS)
    assert done.returncode == 1, done.stdout[-3000:] + done.stderr[-2000:]
    bad = lines_of(done.stdout, "✗")
    assert len(bad) == 5, bad
    for wanted in (GOT, ANNOUNCED, SHOWN, NOT_ANOTHER, HOLES):
        assert any(line.startswith(wanted) for line in bad), wanted
    passed = lines_of(done.stdout, "✓")
    for wanted in (READ_BACK, COUNTED, APART, BORDERS, PLAIN, PALETTE):
        assert any(line.startswith(wanted) for line in passed), wanted
    assert "RESULT: 5 check(s) failed" in done.stdout
    sheet = (out / "fiche-de-test.md").read_text(encoding="utf-8")
    assert sheet.count("✗") >= 5


@slow
def test_frames_that_are_cut_but_not_given_to_the_compilation_fail_the_checks_too(
    tmp_path: Path,
) -> None:
    """The disc that the tool made before the frames were handed to ``prepare``: the batch is
    there, the buttons are there, and the menus hold none of it."""
    done = without(tmp_path / "essai-oublie", WITHOUT_THE_RENDERER)
    assert done.returncode == 1, done.stdout[-3000:] + done.stderr[-2000:]
    bad = lines_of(done.stdout, "✗")
    passed = lines_of(done.stdout, "✓")
    for wanted in (SHOWN, HOLES):
        assert any(line.startswith(wanted) for line in bad), wanted
    for wanted in (GOT, ANNOUNCED, READ_BACK, COUNTED, APART, BORDERS, PLAIN, PALETTE):
        assert any(line.startswith(wanted) for line in passed), wanted
    assert "RESULT: " in done.stdout and "all passed" not in done.stdout


# --------------------------------------------------------------------------- #
# The options
# --------------------------------------------------------------------------- #
def test_the_help_of_the_whole_script_lists_the_option_and_what_it_does_not_go_with() -> None:
    done = subprocess.run(
        [sys.executable, str(TOOL), "--help"],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300,
        check=False, env={**os.environ, "COLUMNS": "500"},
    )  # fmt: skip
    assert done.returncode == 0, done.stderr[-2000:]
    text = " ".join(done.stdout.split())
    assert "--thumbnails" in text and "five buttons show a picture of a video" in text
    tail = text.split("--thumbnails five buttons show")[1][:900]
    for other in ("--copy", "--music", "--interlaced", "--fields", "--cadence", "--keep-audio",
                  "--loudness", "--subtitle-look", "--bitmap-subtitles", "--subtitle-formats",
                  "--image-buttons", "--video-format 720"):  # fmt: skip
        assert other in tail, other


@pytest.mark.parametrize(
    ("other", "named"),
    [
        (["--copy"], "--copy"), (["--music"], "--music"), (["--interlaced"], "--interlaced"),
        (["--fields"], "--fields"), (["--keep-audio"], "--keep-audio"),
        (["--loudness"], "--loudness"), (["--cadence", "25"], "--cadence"),
        (["--subtitle-look", "low"], "--subtitle-look"),
        (["--bitmap-subtitles"], "--bitmap-subtitles"),
        (["--subtitle-formats"], "--subtitle-formats"),
        (["--video-format", "720"], "--video-format 720"),
        (["--image-buttons"], "--image-buttons"),
    ],
)  # fmt: skip
def test_the_thumbnails_do_not_go_with_the_other_options(
    tmp_path: Path, other: list[str], named: str
) -> None:
    out = tmp_path / "refuse"
    done = make(out, "--thumbnails", *other, timeout=300)
    assert done.returncode == 2
    assert f"--thumbnails does not go with {named}:" in done.stderr
    assert not out.exists()  # nothing made before the refusal
