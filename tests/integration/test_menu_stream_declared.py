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
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from bdstyler.bdmv import bdmvkit_writer
from bdstyler.bdmv.bdmvkit_writer import BdmvkitWriter
from bdstyler.core.pipeline import CompileSettings, Outcome, execute, prepare
from bdstyler.diagnostics import bdparse
from bdstyler.encoders.ffprobe import probe_media
from bdstyler.models import (
    FPS_23_976,
    Action,
    ActionKind,
    Button,
    Chapter,
    Menu,
    MenuMusic,
    Project,
    Rect,
    Title,
    TrackSelection,
)

if TYPE_CHECKING:
    from PySide6.QtWidgets import QApplication

pytest.importorskip("bdmvkit")
pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("real_tools")]


@dataclass(frozen=True)
class Written:
    folder: Path  # holds BDMV

    @property
    def streams(self) -> Path:
        return self.folder / "BDMV" / "STREAM"


def ffmpeg(*arguments: str) -> None:
    program = shutil.which("ffmpeg")
    assert program is not None
    command = [program, "-hide_banner", "-nostdin", "-v", "error", "-y", *arguments]
    subprocess.run(command, check=True, timeout=180)


def movie(path: Path, seconds: int, tones: tuple[int, ...]) -> Path:
    """A movie of ``seconds``: the test pattern of ffmpeg in 640×360, a pure tone (Hz) per
    sound.
    """
    inputs = ["-f", "lavfi", "-i", f"testsrc2=size=640x360:rate=24000/1001:duration={seconds}"]
    for tone in tones:
        inputs += ["-f", "lavfi", "-i"]
        inputs.append(f"sine=frequency={tone}:sample_rate=48000:duration={seconds}")
    for stream in range(len(tones) + 1):
        inputs += ["-map", str(stream)]
    ffmpeg(*inputs, "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", str(path))
    return path


def play_button(name: str, place: int, action: Action) -> Button:
    return Button(id=name, label=name, rect=Rect(160, 240 + 130 * place, 480, 90), actions=[action])


def disc_of_two_menus(root: Path) -> Project:
    """A movie with two sounds and two chapters and a short one, a main menu with a music, and
    a menu without one.
    """
    project = Project.new("Lecteurs logiciels")
    project.disc.frame_rate = FPS_23_976
    titles = []
    for name, seconds, tones in (("Film", 4, (440, 880)), ("Bonus", 3, (660,))):
        source = movie(root / f"{name}.mkv", seconds, tones)
        sounds = [TrackSelection(stream_index=1 + number) for number in range(len(tones))]
        titles.append(
            Title(name=name, source_path=source, media=probe_media(source), audio_tracks=sounds)
        )
    film, bonus = titles
    film.chapters = [Chapter(time_ms=0), Chapter(time_ms=2000)]
    project.add_title(film)
    project.add_title(bonus)
    silent = Menu(name="Scènes")
    project.add_menu(silent)
    main = project.menus[0]
    theme = root / "theme.wav"
    ffmpeg("-f", "lavfi", "-i", "sine=frequency=330:sample_rate=48000:duration=3", str(theme))
    main.music = MenuMusic(path=theme)
    scene = Action(kind=ActionKind.PLAY_CHAPTER, title_id=film.id, chapter_number=2)
    main.elements += [
        play_button("Lire", 0, Action(kind=ActionKind.JUMP_TITLE, title_id=film.id)),
        play_button("Bonus", 1, Action(kind=ActionKind.JUMP_TITLE, title_id=bonus.id)),
        play_button("Scènes", 2, Action(kind=ActionKind.JUMP_MENU, menu_id=silent.id)),
    ]
    silent.elements += [
        play_button("Scène 2", 0, scene),
        play_button("Retour", 1, Action(kind=ActionKind.JUMP_MENU)),
    ]
    return project


def write_disc(project: Project, folder: Path) -> Written:
    """Compiles ``project`` in draft into ``folder``, as the interface does."""
    from bdstyler.gui.menu_raster import render_menu_assets

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(bdmvkit_writer, "MUSIC_AT_LEAST_S", 6.0)  # a music of 5 minutes is long
        job = prepare(
            project,
            CompileSettings(folder, None, draft=True),
            render_assets=render_menu_assets,
            writer=BdmvkitWriter(),
        )
        report = execute(job)
    assert report.outcome is Outcome.SUCCEEDED, report.message
    return Written(folder)


@pytest.fixture(scope="module")
def menu_disc(tmp_path_factory: pytest.TempPathFactory, qapp: QApplication) -> Written:
    """The disc of :func:`disc_of_two_menus`."""
    root = tmp_path_factory.mktemp("players")
    return write_disc(disc_of_two_menus(root), root / "disc")


def menu_clips(disc: Written) -> list[Path]:
    """The clips of the menus of the disc: a picture and a menu."""
    found = []
    for path in sorted(disc.streams.glob("*.m2ts")):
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
    def test_their_stream_is_declared_as_data(self, menu_disc: Written) -> None:
        clips = menu_clips(menu_disc)
        assert len(clips) >= 2, "the disc of this test has a menu with a music and one without"
        for path in clips:
            read = bdparse.read_m2ts(path)
            assert read["pmt"]["crc_ok"]
            ig = next(s for s in read["pmt"]["streams"] if s["type"] == "0x91")
            assert (ig["pid"], ig["descriptors"]) == ("0x1400", "05044b4c5641")

    def test_ffprobe_takes_no_menu_for_a_sound(self, menu_disc: Written) -> None:
        for path in menu_clips(menu_disc):
            streams = probed(path)
            assert streams["0x1400"] == "data", streams
