"""The screenshot tool, really run on its quick images (slow: ``--run-slow``).

The tool makes sample videos with ffmpeg and a sample project, then photographs the application
on the "offscreen" platform. The compilation and the diagnosis, which take minutes, are left out:
the images of the windows are enough to notice that a label or a method that the tool relies on
has changed. Run in a separate process, as the maintainer does.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

TOOL = Path(__file__).resolve().parents[2] / "tools" / "make_screenshots.py"
QUICK = ("main-window", "title-panel", "popup-menu", "start-page", "simulation")
PNG_SIGNATURE, WEBP_SIGNATURE = b"\x89PNG\r\n\x1a\n", b"RIFF"


def run_tool(*args: str, timeout: int) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(TOOL), *args],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout,
        check=False,
    )  # fmt: skip


@pytest.mark.integration
@pytest.mark.slow
@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg required")
@pytest.mark.parametrize(
    ("language", "project", "suffix", "signature"),
    [
        ("en", "Summer Holiday", ".png", PNG_SIGNATURE),
        ("de", "Sommerurlaub", ".webp", WEBP_SIGNATURE),
    ],
)
def test_the_quick_images_are_made(
    tmp_path: Path, language: str, project: str, suffix: str, signature: bytes
) -> None:
    work, out = tmp_path / "work", tmp_path / "images"
    done = run_tool(
        "--work", str(work), "--out", str(out), "--scale", "1", "--only", ",".join(QUICK),
        "--language", language, timeout=900,
    )  # fmt: skip
    assert done.returncode == 0, done.stdout[-3000:] + done.stderr[-2000:]
    assert sorted(path.name for path in out.iterdir()) == sorted(name + suffix for name in QUICK)
    for path in out.iterdir():
        data = path.read_bytes()
        assert data.startswith(signature), path.name
        assert len(data) > 10_000, f"{path.name} looks empty ({len(data)} bytes)"
    assert (work / f"{project}.bdstyler").is_file()


def test_a_folder_that_is_not_empty_is_refused(tmp_path: Path) -> None:
    (tmp_path / "already-there.txt").write_text("x", encoding="utf-8")
    done = run_tool("--work", str(tmp_path), "--out", str(tmp_path / "images"), timeout=300)
    assert done.returncode == 2 and "is not empty" in done.stderr
    assert [path.name for path in tmp_path.iterdir()] == ["already-there.txt"]


def test_clean_removes_what_a_previous_run_made_and_nothing_else(tmp_path: Path) -> None:
    work = tmp_path / "work"
    (work / "media").mkdir(parents=True)
    (work / "media" / "Day 1.mkv").write_text("x", encoding="utf-8")
    (work / "SUMMER_HOLIDAY" / "BDMV").mkdir(parents=True)
    # what a complete run leaves: the project, the image and the two files written beside it
    for name in (
        "Summer Holiday.bdstyler",
        "SUMMER_HOLIDAY.iso",
        "SUMMER_HOLIDAY.iso.sha256",
        "SUMMER_HOLIDAY.iso.manifest.json",
    ):
        (work / name).write_text("x", encoding="utf-8")
    (work / "mine.txt").write_text("mine", encoding="utf-8")
    done = run_tool("--work", str(work), "--clean", "--out", str(tmp_path / "images"), timeout=300)
    assert done.returncode == 2 and "is not empty (mine.txt)" in done.stderr  # not the tool's
    assert [path.name for path in work.iterdir()] == ["mine.txt"]


def test_an_unknown_image_is_refused(tmp_path: Path) -> None:
    done = run_tool("--work", str(tmp_path / "work"), "--only", "no-such-image", timeout=300)
    assert done.returncode == 2 and "unknown image" in done.stderr
    assert not (tmp_path / "work").exists()
