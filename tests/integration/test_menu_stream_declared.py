"""The clips of the menus of a real disc (real ffmpeg, x264 and ``bdmvkit``): their IG stream is
declared as data in the PMT, and ffprobe then takes it for no sound.

FFmpeg knows no codec for the stream type of a menu (0x91): without the declaration it takes the
menu for an MP3 track, and Kodi, which reads the clips through FFmpeg, waits for that sound. The
disc is read by the independent reader of ``bdstyler.diagnostics`` and by ffprobe. This does not
prove that a player plays it: nothing here runs on one.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from bdstyler.bdmv.bdmvkit_writer import BdmvkitWriter
from bdstyler.core.pipeline import CompileSettings, Outcome, execute, prepare
from bdstyler.diagnostics import bdparse
from bdstyler.encoders.ffprobe import probe_media
from bdstyler.gui.menu_raster import render_menu_assets
from bdstyler.gui.subtitle_raster import render_screen
from bdstyler.models import (
    FPS_23_976,
    Action,
    ActionKind,
    Button,
    Navigation,
    Project,
    Rect,
    Title,
    TrackSelection,
)

if TYPE_CHECKING:
    from PySide6.QtWidgets import QApplication

pytest.importorskip("bdmvkit")
pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("real_tools")]


def movie(path: Path, seconds: int) -> Path:
    """A movie of ``seconds``: the test pattern of ffmpeg in 640×360 and a pure tone."""
    program = shutil.which("ffmpeg")
    assert program is not None
    command = [program, "-hide_banner", "-nostdin", "-v", "error", "-y"]
    command += ["-f", "lavfi", "-i", f"testsrc2=size=640x360:rate=24000/1001:duration={seconds}"]
    command += ["-f", "lavfi", "-i", f"sine=frequency=440:sample_rate=48000:duration={seconds}"]
    command += ["-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", str(path)]
    subprocess.run(command, check=True, timeout=180)
    return path


@pytest.fixture(scope="module")
def streams(tmp_path_factory: pytest.TempPathFactory, qapp: QApplication) -> Path:
    """The STREAM folder of a 1080 disc: two movies and a main menu, written in draft as the
    interface does.
    """
    root = tmp_path_factory.mktemp("menu-streams")
    project = Project.new("Menus")
    project.disc.frame_rate = FPS_23_976
    for name in ("Film", "Bonus"):
        source = movie(root / f"{name}.mkv", 4)
        project.add_title(
            Title(
                name=name,
                source_path=source,
                media=probe_media(source),
                audio_tracks=[TrackSelection(stream_index=1, language="fra")],
            )
        )
    buttons = [
        Button(
            id=title.name,
            label=title.name,
            rect=Rect(160, 300 + 120 * place, 480, 90),
            actions=[Action(kind=ActionKind.JUMP_TITLE, title_id=title.id)],
        )
        for place, title in enumerate(project.titles)
    ]
    buttons[0].navigation = Navigation(down=buttons[1].id)
    buttons[1].navigation = Navigation(up=buttons[0].id)
    project.menus[0].elements.extend(buttons)
    disc = root / "disc"
    job = prepare(
        project,
        CompileSettings(disc, None, draft=True),
        render_assets=render_menu_assets,
        writer=BdmvkitWriter(),
        render_subtitles=render_screen,
    )
    report = execute(job)
    assert report.outcome is Outcome.SUCCEEDED, report.message
    return disc / "BDMV" / "STREAM"


def menu_clips(streams: Path) -> list[Path]:
    """The clips of the menus of the disc: a picture and a menu."""
    found = []
    for path in sorted(streams.glob("*.m2ts")):
        types = {stream["type"] for stream in bdparse.read_m2ts(path)["pmt"]["streams"]}
        if {"0x1B", "0x91"} <= types:
            found.append(path)
    return found


def probed(path: Path) -> dict[str, str]:
    """What ffprobe takes each stream of ``path`` for, by its PID."""
    ffprobe = shutil.which("ffprobe")
    assert ffprobe is not None
    command = [ffprobe, "-v", "error", "-of", "json", "-show_entries", "stream=id,codec_type"]
    done = subprocess.run([*command, str(path)], check=True, capture_output=True, timeout=120)
    return {s["id"]: s["codec_type"] for s in json.loads(done.stdout)["streams"]}


class TestTheClipsOfTheMenus:
    def test_their_stream_is_declared_as_data(self, streams: Path) -> None:
        clips = menu_clips(streams)
        assert clips, "the disc of this test has a main menu"
        for path in clips:
            read = bdparse.read_m2ts(path)
            assert read["pmt"]["crc_ok"]
            ig = next(s for s in read["pmt"]["streams"] if s["type"] == "0x91")
            assert (ig["pid"], ig["descriptors"]) == ("0x1400", "05044b4c5641")

    def test_ffprobe_takes_no_menu_for_a_sound(self, streams: Path) -> None:
        for path in menu_clips(streams):
            found = probed(path)
            assert found["0x1400"] == "data", found
