"""What a real disc (real ffmpeg, x264 and ``bdmvkit``) gives the software players that read it
through FFmpeg, as Kodi does.

* The IG stream of a menu is declared as data in its PMT: FFmpeg knows no codec for it, took it
  for an MP3 track, and Kodi waited for that sound (``bdmv/psi.py``).
* No sound starts before the first picture of its clip: libbluray drops what does, and FFmpeg
  then read 5 MB ahead to know the packets that libbluray renames (``bdmv/early_sound.py``).

The disc is read by the independent reader of ``bdstyler.diagnostics`` and by ffprobe. This does
not prove that a player plays it: nothing here runs on one.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import TYPE_CHECKING, Any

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
            entries = ffprobe(path, "-show_entries", "stream=id,codec_type")["streams"]
            streams = {s["id"]: s["codec_type"] for s in entries}
            assert streams["0x1400"] == "data", streams


class TestTheSound:
    def test_no_sound_starts_before_the_picture(self, players_disc: Built) -> None:
        with_sound = set()
        for path in clips_of(players_disc):
            first = first_times(path)
            if "video" in first and "audio" in first:
                with_sound.add(path)
                assert first["audio"] >= first["video"], (path.name, first)
        # the two movies, and the menu with a music
        assert len(with_sound) == 3 and with_sound & set(menu_clips(players_disc))
