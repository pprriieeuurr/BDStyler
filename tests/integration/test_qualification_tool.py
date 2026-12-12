"""The qualification tool, really run in its short version (slow: ``--run-slow``).

Short version (titles of 40 s and 20 s, compliant encoding): the whole tool runs — test media,
project, compilation, ISO image, software checks except libbluray (titles < 180 s), test sheet.
Run in a separate process, as the maintainer does, with the tests' "offscreen" Qt platform:
the tool must then load a font itself. Then the same disc with its bonus copied without
re-encoding (``--copy``), with a music in its main menu (``--music``), with an interlaced
title that is deinterlaced (``--interlaced``), and with a 1080i title that keeps its fields on
a disc at 25 frames per second (``--fields``), without the image.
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
    assert "### I. " not in sheet and "idet" not in sheet  # the interlaced title is an option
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
    # the bonus that a player played: its three trials of the checklist, and none of the others
    rows = [line.split(" | ")[0] for line in sheet.splitlines() if line.startswith("| G")]
    assert rows == ["| G1", "| G2", "| G3"]
    assert "| disc: 1080p23.976 declared (index.bdmv, 5 CLPI, 9 PlayLists) | ✓ |" in sheet
    assert "not tried on a player yet" not in sheet.split("### G. ")[1].split("##")[0]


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


def test_the_quick_disc_with_an_interlaced_title(tmp_path: Path) -> None:
    out = tmp_path / "entrelace"
    done = subprocess.run(
        [sys.executable, str(TOOL), "--quick", "--interlaced", "--no-iso", "--out", str(out)],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=1200,
        check=False,
    )  # fmt: skip
    assert done.returncode == 0, done.stdout[-3000:] + done.stderr[-2000:]
    assert "RESULT: all passed" in done.stdout
    assert "Encodage du film 3/3 : Source entrelacée" in done.stdout
    assert "« Source entrelacée » : source entrelacée, désentrelacée à l'encodage" in done.stdout
    sheet = (out / "fiche-de-test.md").read_text(encoding="utf-8")
    # the source does comb (else the check on the clip would prove nothing), the clip does not
    assert "| entrelace.mkv: pictures of two fields, the top one first (idet) | ✓ |" in sheet
    assert "| 00003.m2ts: interlaced source deinterlaced, no comb (idet) | ✓ |" in sheet
    assert "### I. " in sheet and "interlaced source: no combing on motion" in sheet
    assert "### G. " not in sheet and "### H. " not in sheet
    assert "✗" not in sheet.split("## Player")[0]  # no software check failed
    clip = out / "BDSTYLER_ESSAI" / "BDMV" / "STREAM" / "00003.m2ts"
    length = subprocess.run(
        [shutil.which("ffprobe") or "ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=nokey=1:noprint_wrappers=1", str(clip)],
        capture_output=True, text=True, timeout=120, check=True,
    )  # fmt: skip
    assert abs(float(length.stdout) - 20) <= 0.5  # the quick version: 20 s


def probe(path: Path, entries: str) -> str:
    done = subprocess.run(
        [shutil.which("ffprobe") or "ffprobe", "-v", "error", "-select_streams", "v:0",
         "-show_entries", entries, "-of", "default=nokey=1:noprint_wrappers=1", str(path)],
        capture_output=True, text=True, timeout=120, check=True,
    )  # fmt: skip
    return done.stdout.split()[0]  # ffprobe lists a TS program's video stream twice


def test_the_quick_disc_with_a_1080i_title(tmp_path: Path) -> None:
    out = tmp_path / "champs"
    done = subprocess.run(
        [sys.executable, str(TOOL), "--quick", "--fields", "--no-iso", "--out", str(out)],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=1200,
        check=False,
    )  # fmt: skip
    assert done.returncode == 0, done.stdout[-3000:] + done.stderr[-2000:]
    assert "RESULT: all passed" in done.stdout
    assert "Encodage du film 3/3 : Source entrelacée" in done.stdout
    # the plan keeps the fields (and says it is experimental), it converts no rate
    assert (
        "« Source entrelacée » : 1080i natif, les trames de la source sont gardées" in done.stdout
    )
    assert "convertis en" not in done.stdout  # no "… i/s convertis en 25 i/s" warning
    sheet = (out / "fiche-de-test.md").read_text(encoding="utf-8")
    for name in (
        "| entrelace.mkv: pictures of two fields, the top one first (idet) | ✓ |",
        "| 00003.m2ts: 1080i, top field first (ffprobe field_order) | ✓ | tt |",
        "| 00003.m2ts: fields kept, still of different times, the top one first (idet) | ✓ |",
        "| 00003.m2ts: fields coded as MBAFF (SPS) | ✓ |",
    ):
        assert name in sheet, name
    # the checklist of the 1080i title, not the one of the deinterlaced title
    assert "### J. " in sheet and "1080i title plays, smooth motion, correct field order" in sheet
    assert "### I. " not in sheet and "### G. " not in sheet and "### H. " not in sheet
    assert "`--fields`, experimental, not tried on a player yet" in sheet
    assert "✗" not in sheet.split("## Player")[0]  # no software check failed
    stream = out / "BDSTYLER_ESSAI" / "BDMV" / "STREAM"
    assert probe(stream / "00003.m2ts", "stream=field_order") == "tt"
    # a disc at 25 frames per second: the three titles run at 25, the movie keeps its pictures
    for number in (1, 2, 3):
        assert probe(stream / f"{number:05d}.m2ts", "stream=r_frame_rate") == "25/1"
    length = subprocess.run(
        [shutil.which("ffprobe") or "ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=nokey=1:noprint_wrappers=1", str(stream / "00003.m2ts")],
        capture_output=True, text=True, timeout=120, check=True,
    )  # fmt: skip
    assert abs(float(length.stdout) - 20) <= 0.5  # the quick version: 20 s


@pytest.mark.parametrize("other", ["--copy", "--music", "--interlaced"])
def test_fields_does_not_go_with_the_other_options(tmp_path: Path, other: str) -> None:
    out = tmp_path / "refuse"
    done = subprocess.run(
        [sys.executable, str(TOOL), "--quick", "--fields", other, "--out", str(out)],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300,
        check=False,
    )  # fmt: skip
    assert done.returncode == 2
    assert f"--fields does not go with {other}" in done.stderr
    assert not out.exists()  # nothing made before the refusal
