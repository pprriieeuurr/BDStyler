"""What a real disc (real ffmpeg, x264 and ``bdmvkit``) gives the software players that read it
through FFmpeg, as Kodi does.

* The IG stream of a menu is declared as data in its PMT: FFmpeg knows no codec for it, took it
  for an MP3 track, and Kodi waited for that sound (``bdmv/psi.py``).
* No sound starts before the first picture of its clip: libbluray drops what does, and FFmpeg
  then read 5 MB ahead to know the packets that libbluray renames (``bdmv/early_sound.py``).
* Every packet of a menu announces its length: the large picture of a button (here a large one
  full of text) made packets of unbounded length, which libbluray drops
  (``bdmv/bounded_graphics.py``).

The disc is read by the independent reader of ``bdstyler.diagnostics`` and by ffprobe. This does
not prove that a player plays it: nothing here runs on one.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest
from PySide6.QtWidgets import QApplication

from bdstyler.bdmv.bdmvkit_writer import BdmvkitWriter
from bdstyler.bdmv.pes_check import unbounded_pes
from bdstyler.core.pipeline import CompileSettings, Outcome, execute, prepare
from bdstyler.core.tracks import subtitle_file_track
from bdstyler.diagnostics import bdparse
from bdstyler.encoders.ffprobe import probe_media
from bdstyler.gui.menu_raster import render_menu_assets
from bdstyler.gui.subtitle_raster import render_screen
from bdstyler.models import (
    FPS_23_976,
    Action,
    ActionKind,
    Button,
    Chapter,
    FontStyle,
    Project,
    Rect,
    Title,
    TrackSelection,
)

pytest.importorskip("bdmvkit")
pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("real_tools")]


def movie(path: Path) -> Path:
    """A movie of 4 s: the test pattern of ffmpeg in 640×360, two pure tones."""
    ffmpeg = shutil.which("ffmpeg")
    assert ffmpeg is not None
    command = [ffmpeg, "-hide_banner", "-nostdin", "-v", "error", "-y"]
    command += ["-f", "lavfi", "-i", "testsrc2=size=640x360:rate=24000/1001:duration=4"]
    for tone in (440, 880):
        command += ["-f", "lavfi", "-i", f"sine=frequency={tone}:sample_rate=48000:duration=4"]
    command += ["-map", "0", "-map", "1", "-map", "2"]
    command += ["-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", str(path)]
    subprocess.run(command, check=True, timeout=180)
    return path


def disc_of_one_movie(root: Path) -> Project:
    """The project of a 1080 disc at 23.976: one movie, two sounds, subtitles, two chapters and
    a main menu.
    """
    project = Project.new("Menu")
    project.disc.frame_rate = FPS_23_976
    source = movie(root / "film.mkv")
    subtitles = root / "film.srt"
    subtitles.write_text("1\n00:00:01,000 --> 00:00:03,000\nOui\n", encoding="utf-8")
    film = Title(
        name="Film",
        source_path=source,
        media=probe_media(source),
        chapters=[Chapter(time_ms=0), Chapter(time_ms=2000)],
        audio_tracks=[
            TrackSelection(stream_index=1, language="fra"),
            TrackSelection(stream_index=2, language="eng"),
        ],
    )
    film.subtitle_tracks.append(subtitle_file_track(subtitles))
    project.add_title(film)
    play = Action(kind=ActionKind.JUMP_TITLE, title_id=film.id)
    project.menus[0].elements.append(
        Button(id="play", label="Lire", rect=Rect(160, 360, 480, 90), actions=[play])
    )
    return project


def write_disc(project: Project, folder: Path) -> Path:
    """Compiles ``project`` in draft into ``folder``, as the interface does; returns the folder of
    its clips.
    """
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
def menu_disc(tmp_path_factory: pytest.TempPathFactory, qapp: QApplication) -> Path:
    """The clips of the disc of :func:`disc_of_one_movie`, compiled once."""
    root = tmp_path_factory.mktemp("players")
    return write_disc(disc_of_one_movie(root), root / "disc")


def menu_clips(streams: Path) -> list[Path]:
    """The clips of the menus of the disc: those that hold a picture and a menu."""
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
            entries = ffprobe(path, "-show_entries", "stream=id,codec_type")["streams"]
            streams = {s["id"]: s["codec_type"] for s in entries}
            assert streams["0x1400"] == "data", streams


class TestLargePictures:
    def test_every_packet_of_a_menu_announces_its_length(
        self, tmp_path: Path, qapp: QApplication
    ) -> None:
        # a button shows no picture of its own here: what makes its object long is a paragraph
        # on a large button, whose edges of letters run-length coding does not shorten
        project = disc_of_one_movie(tmp_path)
        button = project.menus[0].buttons()[0]
        button.label = "Les coulisses du film, des entretiens et des scènes coupées. " * 60
        button.font = FontStyle(size=24)
        button.rect = Rect(160, 90, 1600, 900)
        streams = write_disc(project, tmp_path / "disc")
        clips = menu_clips(streams)
        assert clips
        for path in clips:
            assert unbounded_pes(path) == [], path.name
            assert path.stat().st_size > 600_000  # the three pictures are in the clip


class TestTheSound:
    def test_no_sound_starts_before_the_picture(self, menu_disc: Path) -> None:
        with_sound = 0
        for path in sorted(menu_disc.glob("*.m2ts")):
            first = first_times(path)
            if "video" in first and "audio" in first:
                with_sound += 1
                assert first["audio"] >= first["video"], (path.name, first)
        assert with_sound, "the disc of this test has movies with a sound"
