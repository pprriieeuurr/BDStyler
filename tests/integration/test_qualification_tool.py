"""The qualification tool, really run in its short version (slow: ``--run-slow``).

Short version (titles of 40 s and 20 s, compliant encoding): the whole tool runs — test media,
project, compilation, ISO image, software checks except libbluray (titles < 180 s), test sheet.
Run in a separate process, as the maintainer does, with the tests' "offscreen" Qt platform:
the tool must then load a font itself. Then the same disc with its bonus copied without
re-encoding (``--copy``), and with a music in its main menu (``--music``), without the image.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

TOOL = Path(__file__).resolve().parents[2] / "tools" / "make_qualification_disc.py"

pytest.importorskip("bdmvkit")
pytest.importorskip("udfkit")
pytestmark = [
    pytest.mark.integration,
    pytest.mark.slow,
    pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg required"),
]


def test_the_quick_disc_is_built_checked_and_documented(tmp_path: Path) -> None:
    out = tmp_path / "essai"
    done = subprocess.run(
        [sys.executable, str(TOOL), "--quick", "--out", str(out)],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=1200,
        check=False,
    )  # fmt: skip
    assert done.returncode == 0, done.stdout[-3000:] + done.stderr[-2000:]
    assert "RESULT: all passed" in done.stdout
    assert (out / "BDSTYLER_ESSAI.iso").is_file() and (out / "essai.bdstyler").is_file()
    sheet = (out / "fiche-de-test.md").read_text(encoding="utf-8")
    assert "| SHA-256 |" in sheet and "## Test checklist" in sheet
    assert "✗" not in sheet.split("## Player")[0]  # no software check failed
    # the clips of the three menus follow those of the two titles; their buttons hold more colors
    # than a palette, which ends at entry 254: the format keeps entry 255 transparent
    ends = ", ".join(f"{clip:05d}.m2ts: entries up to 254" for clip in (3, 4, 5))
    name = "menus: palette of the buttons, entry 255 left alone (independent judge)"
    assert f"| {name} | ✓ | {ends} |" in sheet


def test_a_folder_that_is_not_empty_is_refused(tmp_path: Path) -> None:
    (tmp_path / "deja-la.txt").write_text("x", encoding="utf-8")
    done = subprocess.run(
        [sys.executable, str(TOOL), "--quick", "--out", str(tmp_path)],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300,
        check=False,
    )  # fmt: skip
    assert done.returncode == 2 and "is not empty" in done.stderr
    assert [p.name for p in tmp_path.iterdir()] == ["deja-la.txt"]


def test_the_quick_disc_with_its_bonus_copied(tmp_path: Path) -> None:
    out = tmp_path / "copie"
    done = subprocess.run(
        [sys.executable, str(TOOL), "--quick", "--copy", "--no-iso", "--out", str(out)],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=1200,
        check=False,
    )  # fmt: skip
    assert done.returncode == 0, done.stdout[-3000:] + done.stderr[-2000:]
    assert "RESULT: all passed" in done.stdout
    assert "Copie de la vidéo du film 2/2 : Bonus" in done.stdout
    assert "Encodage du film 2/2" not in done.stdout  # the movie only is encoded
    sheet = (out / "fiche-de-test.md").read_text(encoding="utf-8")
    assert "| bonus: video copied, not re-encoded | ✓ | copied |" in sheet
    assert "### G. " in sheet and not (out / "BDSTYLER_ESSAI.iso").exists()


def test_the_quick_disc_with_music_in_its_main_menu(tmp_path: Path) -> None:
    out = tmp_path / "musique"
    done = subprocess.run(
        [sys.executable, str(TOOL), "--quick", "--music", "--no-iso", "--out", str(out)],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=1200,
        check=False,
    )  # fmt: skip
    assert done.returncode == 0, done.stdout[-3000:] + done.stderr[-2000:]
    assert "RESULT: all passed" in done.stdout
    assert "Musique des menus : fonction expérimentale" in done.stdout  # the plan's warnings
    assert (out / "medias" / "musique.flac").is_file()
    sheet = (out / "fiche-de-test.md").read_text(encoding="utf-8")
    # the clips of the three menus follow those of the two titles: the main menu's is the third
    assert "| 00003.m2ts (main menu): its music, one stereo AC-3 track | ✓ | 0x1100: 2 |" in sheet
    heard = "262 Hz, 330 Hz, 392 Hz, then a peak of 0"
    assert (
        f"| 00003.m2ts (main menu): its three notes in order, then a silence | ✓ | {heard} |"
        in sheet
    )
    assert "| 00003.m2ts (main menu): its music 3 time(s) in a row (12 s) | ✓ |" in sheet
    assert "| 00003.m2ts (main menu): its first note again at 4 s | ✓ | 262 Hz |" in sheet
    assert "| other menus: silent | ✓ | 2 clip(s) without sound |" in sheet
    assert "### H. " in sheet and "### G. " not in sheet
    assert "✗" not in sheet.split("## Player")[0]  # no software check failed
