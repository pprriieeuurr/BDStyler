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

from bdstyler.diagnostics import bdparse
from bdstyler.encoders.ffprobe import probe_media
from bdstyler.models import (
    Action,
    ActionKind,
    Button,
    Menu,
    MenuMusic,
    Project,
    Rect,
    Title,
    TrackSelection,
)

if TYPE_CHECKING:
    from PySide6.QtWidgets import QApplication

    from .test_disc_pipeline import Built

pytest.importorskip("bdmvkit")
pytest.importorskip("udfkit")
pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("real_tools")]


@pytest.fixture(scope="module")
def players_disc(tmp_path_factory: pytest.TempPathFactory, qapp: QApplication) -> Built:
    """A disc of two movies with sounds, a silent main menu and a second menu with a music."""
    from .test_disc_pipeline import build_disc, make_source

    ffmpeg = shutil.which("ffmpeg")
    assert ffmpeg is not None
    root = tmp_path_factory.mktemp("players")
    music = root / "theme.wav"
    tone = ["-f", "lavfi", "-i", "sine=frequency=550:sample_rate=48000:duration=3"]
    command = [ffmpeg, "-hide_banner", "-v", "error", "-y", *tone, str(music)]
    subprocess.run(command, check=True, timeout=60)

    project = Project.new("Lecteurs")
    titles = []
    for name, tones in (("Film", (440, 880)), ("Court", (330, 660))):
        source = root / f"{name}.mkv"
        make_source(source, 4, *tones)
        sounds = [
            TrackSelection(stream_index=1, language="fra"),
            TrackSelection(stream_index=2, language="eng"),
        ]
        media = probe_media(source)
        titles.append(Title(name=name, source_path=source, media=media, audio_tracks=sounds))
        project.add_title(titles[-1])
    extras = Menu(name="Bonus", music=MenuMusic(path=music))
    project.add_menu(extras)
    main = project.menus[0]
    for menu, row, label, action in (
        (main, 300, "Lire", Action(kind=ActionKind.JUMP_TITLE, title_id=titles[0].id)),
        (main, 420, "Bonus", Action(kind=ActionKind.JUMP_MENU, menu_id=extras.id)),
        (extras, 300, "Court", Action(kind=ActionKind.JUMP_TITLE, title_id=titles[1].id)),
    ):
        menu.elements.append(Button(label=label, rect=Rect(160, row, 480, 90), actions=[action]))
    return build_disc(root, project)


def clips_of(disc: Built) -> list[Path]:
    """Every clip of the disc."""
    return sorted((disc.disc / "BDMV" / "STREAM").glob("*.m2ts"))


def menu_clips(disc: Built) -> list[Path]:
    """The clips of the menus of the disc: a picture and a menu."""
    found = []
    for path in clips_of(disc):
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
    def test_their_stream_is_declared_as_data(self, players_disc: Built) -> None:
        clips = menu_clips(players_disc)
        assert len(clips) == 2, "the disc of this test has two menus"
        for path in clips:
            read = bdparse.read_m2ts(path)
            assert read["pmt"]["crc_ok"]
            ig = next(s for s in read["pmt"]["streams"] if s["type"] == "0x91")
            assert (ig["pid"], ig["descriptors"]) == ("0x1400", "05044b4c5641")

    def test_ffprobe_takes_no_menu_for_a_sound(self, players_disc: Built) -> None:
        for path in menu_clips(players_disc):
            streams = probed(path)
            assert streams["0x1400"] == "data", streams
