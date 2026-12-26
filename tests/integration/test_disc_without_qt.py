"""A disc compiled as on Android: without Qt, its menus and subtitles drawn in pure Python."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from bdstyler.bdmv.plan import plan_from_json
from bdstyler.core.project_io import save_project
from bdstyler.core.standard_popup import standard_popup
from bdstyler.core.tracks import subtitle_file_track
from bdstyler.diagnostics import bdparse, semantics
from bdstyler.diagnostics.expectations import expectations_from_plan
from bdstyler.encoders.ffprobe import probe_media
from bdstyler.models import (
    Action,
    ActionKind,
    Button,
    Project,
    TextElement,
    Title,
    TrackSelection,
)

from .audio_keep_support import ffmpeg_with
from .loudness_support import Track, at_the_level, level, make_movie, written_clips

pytest.importorskip("bdmvkit")
FFMPEG = shutil.which("ffmpeg")
pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(not (FFMPEG and shutil.which("ffprobe")), reason="ffmpeg required"),
]

ANDROID_PYTHON = Path(__file__).resolve().parents[2] / "android" / "app" / "src" / "main" / "python"
COMPILE = """
import sys
sys.modules["PySide6"] = None  # importing it fails, as on Android
from pathlib import Path
from bdstyler.bdmv.bdmvkit_writer import BdmvkitWriter
from bdstyler.bdmv.plan import plan_to_json
from bdstyler.core.pipeline import CompileSettings, execute, prepare
from bdstyler.core.project_io import load_project
from bdstyler_android.rendering import render_menu_assets, render_screen

job = prepare(
    load_project("project.bdstyler"),
    CompileSettings(Path("DISC").resolve(), None, draft=True),
    render_assets=render_menu_assets,
    writer=BdmvkitWriter(),
    render_subtitles=render_screen,
)
report = execute(job)
assert report.outcome == "succeeded", report.message
Path("plan.json").write_text(plan_to_json(job.plan), encoding="utf-8")
"""
#: The modules of the loudness, imported where Qt cannot be: none of them may need it.
LOUDNESS_MODULES = (
    "bdstyler.bdmv.loudness",
    "bdstyler.bdmv.writer_loudness",
    "bdstyler.encoders.loudness",
)
IMPORT = f"""
import importlib, sys
sys.modules["PySide6"] = None  # importing it fails, as on Android
for name in {LOUDNESS_MODULES!r}:
    importlib.import_module(name)
    assert name in sys.modules, name
assert not [n for n in sys.modules if n.startswith("PySide6.") or n == "bdstyler.gui"], "Qt loaded"
"""


def test_a_disc_compiled_without_qt_passes_the_judges(tmp_path: Path) -> None:
    """Its film has a pop-up menu: a stream of its own, drawn in pure Python as the menu is."""
    assert FFMPEG is not None
    film, srt = tmp_path / "film.mkv", tmp_path / "film.fr.srt"
    subprocess.run(
        [
            FFMPEG, "-v", "error", "-f", "lavfi", "-i", "testsrc2=size=640x360:rate=24:duration=4",
            "-c:v", "libx264", "-preset", "ultrafast", str(film),
        ],
        check=True, timeout=120,
    )  # fmt: skip
    srt.write_text("1\n00:00:01,000 --> 00:00:03,000\n<i>Où est-il ?</i>\n", encoding="utf-8")
    project = Project.new("Sans Qt")
    title = Title(name="Film", source_path=film, subtitle_tracks=[subtitle_file_track(srt)])
    project.add_title(title)
    play = Action(kind=ActionKind.JUMP_TITLE, title_id=title.id)
    project.menus[0].elements += [TextElement(text="Été"), Button(label="Lire", actions=[play])]
    title.popup = standard_popup(project, title)
    save_project(project, tmp_path / "project.bdstyler")
    done = subprocess.run(
        [sys.executable, "-c", COMPILE],
        capture_output=True, text=True, timeout=600, check=False, cwd=tmp_path,
        env={**os.environ, "PYTHONPATH": str(ANDROID_PYTHON)},
    )  # fmt: skip
    assert done.returncode == 0, done.stderr
    plan = plan_from_json((tmp_path / "plan.json").read_text(encoding="utf-8"))
    checks = semantics.check_disc(
        expectations_from_plan(plan), bdparse.read_disc(tmp_path / "DISC")
    )
    assert semantics.failures(checks) == []
    texts = [check.text for check in checks]
    assert "title 1: 1 subtitle track(s) in the MPLS (expected 1)" in texts
    # no subtitles, those of the film, the main menu, from the start, and closing it
    assert "pop-up menu of title 1: 5 buttons (expected 5)" in texts


def test_the_loudness_modules_import_without_qt() -> None:
    done = subprocess.run(
        [sys.executable, "-c", IMPORT],
        capture_output=True, text=True, timeout=120, check=False,
        env={**os.environ, "PYTHONPATH": str(ANDROID_PYTHON)},
    )  # fmt: skip
    assert done.returncode == 0, done.stderr


def test_a_disc_compiled_without_qt_has_its_loudness_set(tmp_path: Path) -> None:
    """The real compile of Android, its writer measuring and levelling with the same two passes: the
    sound of the written clip, a quiet one, is read back at -23 LUFS by a meter of its own."""
    ffmpeg_with("ebur128", kind="filter")
    film = make_movie(tmp_path / "film.mkv", [Track(-35.0)], seconds=6)
    media = probe_media(film)
    project = Project.new("Sans Qt, au niveau")
    sounds = [TrackSelection(stream_index=a.index, language=a.language) for a in media.audio]
    title = Title(name="Film", source_path=film, media=media, audio_tracks=sounds)
    project.add_title(title)
    play = Action(kind=ActionKind.JUMP_TITLE, title_id=title.id)
    project.menus[0].elements += [TextElement(text="Été"), Button(label="Lire", actions=[play])]
    project.disc.normalize_loudness = True
    save_project(project, tmp_path / "project.bdstyler")
    assert abs(level(film) - (-35.0)) < 1.0  # the source is as quiet as it is said to be
    done = subprocess.run(
        [sys.executable, "-c", COMPILE],
        capture_output=True, text=True, timeout=600, check=False, cwd=tmp_path,
        env={**os.environ, "PYTHONPATH": str(ANDROID_PYTHON)},
    )  # fmt: skip
    assert done.returncode == 0, done.stderr
    plan = plan_from_json((tmp_path / "plan.json").read_text(encoding="utf-8"))
    assert plan.normalize_loudness
    written = written_clips(tmp_path / "DISC")[0].level()
    assert at_the_level(written), written
