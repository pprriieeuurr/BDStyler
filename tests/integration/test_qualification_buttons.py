"""The qualification disc made with ``--image-buttons``, really made and read back.

Two groups. The first is quick: the pictures that the tool writes (pure Python, with the standard
library) are read by the decoder of the project, which is ffmpeg's, and give the pixels of their
formulas; and the options that the disc does not go with are refused by the whole script before it
makes anything. The second is slow (``--run-slow``): the whole tool run in its short version,
**without** ``--draft`` (the draft encoding is not High 4.1): the pictures of the six buttons in
their three states are read back from the clip of the main menu by the code of
``bdstyler.diagnostics`` (which shares nothing with the writer) and judged against the formulas,
everything passes, and with the pictures taken off the project, which must fail (a judge that
cannot fail proves nothing).

Nothing here says what a player does with these pictures: none was tried
(``docs/QUALIFICATION.md``, checklist S).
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

from bdstyler.core import qualification_buttons as buttons
from bdstyler.core.project_io import load_project
from bdstyler.models import ButtonState, FitMode
from bdstyler.raster.picture_decode import decode

from ..core.qualification_buttons_support import decode_png
from .audio_keep_support import ffmpeg_with
from .qualification_tools_support import TOOLS, loaded_tool, make

pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("real_tools")]

STATES = (ButtonState.NORMAL, ButtonState.SELECTED, ButtonState.ACTIVATED)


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
    """``tools/qualification_buttons.py`` loaded by its path, as the script finds it."""
    yield from loaded_tool("qualification_buttons.py")


# --------------------------------------------------------------------------- #
# The pictures
# --------------------------------------------------------------------------- #
@pytest.mark.usefixtures("real_ffmpeg")
class TestThePicturesAreReadByTheProject:
    def test_ffmpeg_reads_each_file_as_the_formula_gives_it(
        self, tool: ModuleType, tmp_path: Path
    ) -> None:
        folder = tool.write_sources(tmp_path)
        for name in buttons.PICTURES:
            data = (folder / name).read_bytes()
            assert decode_png(data)[2] == buttons.render(name)  # the pixels, written
            read = decode(folder / name, FitMode.COVER, *buttons.SIZE)  # the pixels, as read
            assert read == buttons.render(name), (
                name
            )  # opaque or clear: premultiplying changes none

    def test_a_picture_of_the_size_of_its_button_is_not_changed_by_any_fit(
        self, tool: ModuleType, tmp_path: Path
    ) -> None:
        path = tool.write_sources(tmp_path) / buttons.NORMAL
        fits = {fit: decode(path, fit, *buttons.SIZE) for fit in FitMode}
        assert len(set(fits.values())) == 1

    def test_the_fifth_picture_is_not_a_file_and_the_decoder_says_so(
        self, tool: ModuleType, tmp_path: Path
    ) -> None:
        assert (
            decode(tool.write_sources(tmp_path) / buttons.ABSENT, FitMode.COVER, 620, 110) is None
        )


# --------------------------------------------------------------------------- #
# The whole tool
# --------------------------------------------------------------------------- #
def lines_of(output: str, mark: str) -> list[str]:
    """The lines of the tool's output that begin with ``mark`` (✓ or ✗), without it."""
    return [line.strip()[1:].strip() for line in output.splitlines() if line.strip()[:1] == mark]


#: The checks that the disc adds, by the first words of their names, in the tool's order.
READ_BACK = "the pictures of the main menu are read back — 6 buttons, 3 states each"
PICTURE_CHECKS = (
    "main menu: 6 buttons of three pictures of 620 × 110, as the project asks",
    "main menu: a picture for each state (button 1), within 4 levels",
    "main menu: one picture for the three states (button 2), within 4 levels",
    "main menu: a picture with transparent parts on a plate (button 3), within 4 levels",
    "main menu: a smooth picture of many colors (button 4) within 12 levels on average and 64 at",
    "main menu: the buttons with no picture are plain boxes (button 5, button 6), within 4 levels",
    "main menu: the border of each state is drawn over the picture",
    "main menu: the four corners of every picture are clear",
    "main menu: palettes of at most 255 entries, the entry 255 left alone",
)
ANNOUNCED = "the compilation says that the picture of button 5 is not found, and no other"


@slow
def test_the_quick_disc_with_picture_buttons_is_built_checked_and_documented(
    tmp_path: Path,
) -> None:
    out = tmp_path / "essai-boutons"
    done = make(out, "--image-buttons")  # not --draft: the draft encoding is not High 4.1
    assert done.returncode == 0, done.stdout[-3000:] + done.stderr[-2000:]
    assert "RESULT: all passed" in done.stdout
    assert lines_of(done.stdout, "✗") == []
    passed = lines_of(done.stdout, "✓")
    for wanted in (READ_BACK, *PICTURE_CHECKS, ANNOUNCED):
        assert any(line.startswith(wanted) for line in passed), wanted
    sheet = (out / "fiche-de-test.md").read_text(encoding="utf-8")
    assert "✗" not in sheet.split("## Player")[0]  # no software check failed
    assert "### S. " in sheet and "Not tried on a player yet" in sheet
    for other in "GHIJKLMNOPQ":
        assert f"### {other}. " not in sheet
    assert "`--image-buttons`, since 2.1.0, not tried on a player yet" in sheet
    rows = [line.split(" | ")[0] for line in sheet.splitlines() if re.match(r"\| S\d ", line)]
    assert rows == [f"| S{k}" for k in range(1, 9)]
    assert not (out / "BDSTYLER_ESSAI.iso").exists()
    written = sorted(path.name for path in (out / "medias" / "images").iterdir())
    assert written == sorted(buttons.PICTURES)  # the fifth is never written
    main = load_project(out / "essai.bdstyler").menus[0].buttons()
    assert [button.label for button in main] == [look.label for look in buttons.LOOKS]
    for button, look in zip(main, buttons.LOOKS, strict=True):  # the project that was compiled
        shown = [button.style.image_for(state) for state in STATES]
        assert [path.name if path else None for path in shown] == [
            look.picture(state) for state in range(3)
        ]


@slow
def test_the_same_disc_made_without_its_pictures_fails_the_checks_of_them(tmp_path: Path) -> None:
    """The proof that the checks can fail: the project of the tool is asked without the pictures,
    as a disc made without the option would be, and the tool checks it for them all the same."""
    out = tmp_path / "essai-sans"
    script = """
import sys
import make_qualification_disc as tool

build = tool.q.build_project


def without(*args, **kwargs):
    assert kwargs["image_buttons"] is True  # the tool asks the project for the pictures
    return build(*args, **{**kwargs, "image_buttons": False})


tool.q.build_project = without
sys.exit(tool.main(["--quick", "--image-buttons", "--no-iso", "--out", sys.argv[1]]))
"""
    done = subprocess.run(
        [sys.executable, "-c", script, str(out)],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=1800,
        check=False, env={**os.environ, "PYTHONPATH": str(TOOLS)},
    )  # fmt: skip
    assert done.returncode == 1, done.stdout[-3000:] + done.stderr[-2000:]
    bad = lines_of(done.stdout, "✗")
    assert len(bad) == 6, bad
    for wanted in (PICTURE_CHECKS[1], PICTURE_CHECKS[2], PICTURE_CHECKS[3], PICTURE_CHECKS[4],
                   PICTURE_CHECKS[6], ANNOUNCED):  # fmt: skip
        assert any(line.startswith(wanted) for line in bad), wanted
    passed = lines_of(done.stdout, "✓")
    for wanted in (READ_BACK, PICTURE_CHECKS[0], PICTURE_CHECKS[5], PICTURE_CHECKS[7],
                   PICTURE_CHECKS[8]):  # fmt: skip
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
        (["--subtitle-formats"], "--subtitle-formats"),
        (["--video-format", "720"], "--video-format 720"),
    ],
)  # fmt: skip
def test_the_picture_buttons_do_not_go_with_the_other_options(
    tmp_path: Path, other: list[str], named: str
) -> None:
    out = tmp_path / "refuse"
    done = make(out, "--image-buttons", *other, timeout=300)
    assert done.returncode == 2
    assert f"--image-buttons does not go with {named}:" in done.stderr
    assert not out.exists()  # nothing made before the refusal
