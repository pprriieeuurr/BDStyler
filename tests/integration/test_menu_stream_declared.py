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

import pytest
from PySide6.QtWidgets import QApplication

from bdstyler.bdmv.bdmvkit_writer import BdmvkitWriter
from bdstyler.core.pipeline import CompileSettings, Outcome, execute, prepare
from bdstyler.diagnostics import bdparse
from bdstyler.encoders.ffprobe import probe_media
from bdstyler.gui.menu_raster import render_menu_assets
from bdstyler.models import (
    FPS_23_976,
    Action,
    ActionKind,
    Button,
    Project,
    Rect,
    Title,
    TrackSelection,
)

pytest.importorskip("bdmvkit")
pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("real_tools")]


def movie(path: Path) -> Path:
    """A movie of 4 s: the test pattern of ffmpeg in 640×360, one pure tone."""
    ffmpeg = shutil.which("ffmpeg")
    assert ffmpeg is not None
    command = [
        ffmpeg, "-hide_banner", "-nostdin", "-v", "error", "-y",
        "-f", "lavfi", "-i", "testsrc2=size=640x360:rate=24000/1001:duration=4",
        "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=4",
        "-map", "0", "-map", "1", "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac",
        str(path),
    ]  # fmt: skip
    subprocess.run(command, check=True, timeout=180)
    return path


@pytest.fixture(scope="module")
def menu_disc(tmp_path_factory: pytest.TempPathFactory, qapp: QApplication) -> Path:
    """The folder of the clips of a disc of one movie with a sound and a main menu, compiled in
    draft as the interface does.
    """
    root = tmp_path_factory.mktemp("players")
    source = movie(root / "film.mkv")
    project = Project.new("Menu")
    project.disc.frame_rate = FPS_23_976
    film = Title(
        name="Film",
        source_path=source,
        media=probe_media(source),
        audio_tracks=[TrackSelection(stream_index=1, language="fra")],
    )
    project.add_title(film)
    play = Action(kind=ActionKind.JUMP_TITLE, title_id=film.id)
    project.menus[0].elements.append(
        Button(id="play", label="Lire", rect=Rect(160, 360, 480, 90), actions=[play])
    )
    job = prepare(
        project,
        CompileSettings(root / "disc", None, draft=True),
        render_assets=render_menu_assets,
        writer=BdmvkitWriter(),
    )
    report = execute(job)
    assert report.outcome is Outcome.SUCCEEDED, report.message
    return root / "disc" / "BDMV" / "STREAM"


def menu_clips(streams: Path) -> list[Path]:
    """The clips of the menus of the disc: those that hold a picture and a menu."""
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
    def test_their_stream_is_declared_as_data(self, menu_disc: Path) -> None:
        clips = menu_clips(menu_disc)
        assert clips, "the disc of this test has a main menu"
        for path in clips:
            read = bdparse.read_m2ts(path)
            assert read["pmt"]["crc_ok"]
            ig = next(s for s in read["pmt"]["streams"] if s["type"] == "0x91")
            assert (ig["pid"], ig["descriptors"]) == ("0x1400", "05044b4c5641")

    def test_ffprobe_takes_no_menu_for_a_sound(self, menu_disc: Path) -> None:
        for path in menu_clips(menu_disc):
            streams = probed(path)
            assert streams["0x1400"] == "data", streams
