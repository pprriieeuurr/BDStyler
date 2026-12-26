"""What a real disc (real ffmpeg, x264 and ``bdmvkit``) gives the software players that read it
through FFmpeg, as Kodi does.

* The IG stream of a menu is declared as data in its PMT: FFmpeg knows no codec for it, took it
  for an MP3 track, and Kodi waited for that sound (``bdmv/psi.py``).
* No sound starts before the first picture of its clip: libbluray drops what does, and FFmpeg
  then read 5 MB ahead to know the packets that libbluray renames (``bdmv/early_sound.py``).
* Every packet of a menu announces its length: a large picture of a button made packets of
  unbounded length, which libbluray drops (``bdmv/bounded_graphics.py``).

The disc is read by the independent reader of ``bdstyler.diagnostics`` and by ffprobe. This does
not prove that a player plays it: nothing here runs on one.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from collections.abc import Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Any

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


def disc_of(root: Path, names: Sequence[str]) -> Project:
    """The project of a 1080 disc: a movie with a sound for each name, and a main menu with a
    button that plays each one.
    """
    project = Project.new("Menus")
    project.disc.frame_rate = FPS_23_976
    for name in names:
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
    for place, button in enumerate(buttons):
        button.navigation = Navigation(
            up=buttons[place - 1].id, down=buttons[(place + 1) % len(buttons)].id
        )
    project.menus[0].elements.extend(buttons)
    return project


def write_disc(project: Project, folder: Path) -> Path:
    """Compiles ``project`` in draft into ``folder``, as the interface does: its STREAM folder."""
    job = prepare(
        project,
        CompileSettings(folder, None, draft=True),
        render_assets=render_menu_assets,
        writer=BdmvkitWriter(),
        render_subtitles=render_screen,
    )
    report = execute(job)
    assert report.outcome is Outcome.SUCCEEDED, report.message
    return folder / "BDMV" / "STREAM"


@pytest.fixture(scope="module")
def streams(tmp_path_factory: pytest.TempPathFactory, qapp: QApplication) -> Path:
    """The STREAM folder of a disc of two movies and a main menu."""
    root = tmp_path_factory.mktemp("players")
    return write_disc(disc_of(root, ("Film", "Bonus")), root / "disc")


def menu_clips(streams: Path) -> list[Path]:
    """The clips of the menus of the disc: a picture and a menu."""
    found = []
    for path in sorted(streams.glob("*.m2ts")):
        types = {stream["type"] for stream in bdparse.read_m2ts(path)["pmt"]["streams"]}
        if {"0x1B", "0x91"} <= types:
            found.append(path)
    return found


def ffprobe(path: Path, *what: str) -> dict[str, Any]:
    program = shutil.which("ffprobe")
    assert program is not None
    command = [program, "-v", "error", "-of", "json", *what, str(path)]
    done = subprocess.run(command, check=True, capture_output=True, timeout=120)
    result: dict[str, Any] = json.loads(done.stdout)
    return result


def first_times(path: Path) -> dict[str, int]:
    """The earliest PTS of the pictures and of the sounds in the first second of ``path``."""
    read = ffprobe(
        path,
        "-read_intervals", "%+1",
        "-show_entries", "stream=index,codec_type:packet=stream_index,pts",
    )  # fmt: skip
    kinds = {stream["index"]: stream["codec_type"] for stream in read["streams"]}
    first: dict[str, int] = {}
    for packet in read["packets"]:
        kind = kinds[packet["stream_index"]]
        if kind in ("video", "audio") and "pts" in packet:
            first[kind] = min(int(packet["pts"]), first.get(kind, int(packet["pts"])))
    return first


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
            entries = ffprobe(path, "-show_entries", "stream=id,codec_type")["streams"]
            found = {s["id"]: s["codec_type"] for s in entries}
            assert found["0x1400"] == "data", found


class TestLargePictures:
    def test_every_packet_of_a_menu_announces_its_length(
        self, tmp_path: Path, qapp: QApplication
    ) -> None:
        from bdstyler.bdmv.pes_check import unbounded_pes

        project = disc_of(tmp_path, ("Film",))
        button = project.menus[0].buttons()[0]
        # small letters all over a large button: run-length coding does not shorten their edges
        button.rect = Rect(160, 90, 1600, 900)
        button.label = "Chapitre " * 200
        button.font.size = 30
        clips = menu_clips(write_disc(project, tmp_path / "disc"))
        assert clips
        for path in clips:
            assert unbounded_pes(path) == [], path.name
            assert path.stat().st_size > 300_000  # the three pictures are in the clip


class TestTheSound:
    def test_no_sound_starts_before_the_picture(self, streams: Path) -> None:
        with_sound = 0
        for path in sorted(streams.glob("*.m2ts")):
            first = first_times(path)
            if "video" in first and "audio" in first:
                with_sound += 1
                assert first["audio"] >= first["video"], (path.name, first)
        assert with_sound, "the disc of this test has movies with a sound"
