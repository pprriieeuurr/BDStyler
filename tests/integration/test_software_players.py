"""What a real disc (real ffmpeg, x264 and ``bdmvkit``) gives the software players that read it
through FFmpeg, as Kodi does.

* The IG stream of a menu is declared as data in its PMT: FFmpeg knows no codec for it, took it
  for an MP3 track, and Kodi waited for that sound (``bdmv/psi.py``).
* No sound starts before the first picture of its clip: libbluray drops what does, and FFmpeg
  then read 5 MB ahead to know the packets that libbluray renames (``bdmv/early_sound.py``).
* Every packet of a menu announces its length: a large drawing of a button (much text in large
  letters) made packets of unbounded length, which libbluray drops (``bdmv/bounded_graphics.py``).

The disc is read by the independent reader of ``bdstyler.diagnostics`` and by ffprobe. This does
not prove that a player plays it: nothing here runs on one.
"""

from __future__ import annotations

import json
import random
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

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


def disc_of_one_movie(root: Path) -> Project:
    """A movie with a sound, and a main menu of one button."""
    project = Project.new("Grande image")
    project.disc.frame_rate = FPS_23_976
    source = movie(root / "film.mkv", 4, (440,))
    film = Title(name="Film", source_path=source, media=probe_media(source))
    project.add_title(film)
    play = Action(kind=ActionKind.JUMP_TITLE, title_id=film.id)
    project.menus[0].elements.append(play_button("Lire", 0, play))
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
            entries = ffprobe(path, "-show_entries", "stream=id,codec_type")["streams"]
            streams = {s["id"]: s["codec_type"] for s in entries}
            assert streams["0x1400"] == "data", streams


class TestLargePictures:
    def test_every_packet_of_a_menu_announces_its_length(
        self, tmp_path: Path, qapp: QApplication
    ) -> None:
        from bdstyler.bdmv.pes_check import unbounded_pes

        # the text of a button that fills the screen, which run-length coding does not shorten
        # much: each state of the button is > 200 KiB
        letters = random.Random(1)
        words = ["".join(letters.choices("abcdefghijklmnopqrstuvwxyz", k=5)) for _ in range(160)]
        project = disc_of_one_movie(tmp_path)
        button = project.menus[0].buttons()[0]
        button.label = " ".join(words)
        button.rect = Rect(60, 40, 1800, 1000)
        disc = write_disc(project, tmp_path / "disc")
        clips = menu_clips(disc)
        assert clips
        for path in clips:
            assert unbounded_pes(path) == [], path.name
            assert path.stat().st_size > 600_000  # the three pictures are in the clip


class TestTheSound:
    def test_no_sound_starts_before_the_picture(self, menu_disc: Written) -> None:
        with_sound = 0
        for path in sorted(menu_disc.streams.glob("*.m2ts")):
            first = first_times(path)
            if "video" in first and "audio" in first:
                with_sound += 1
                assert first["audio"] >= first["video"], (path.name, first)
        assert with_sound >= 3, "the movies and the menu with a music have a sound"
