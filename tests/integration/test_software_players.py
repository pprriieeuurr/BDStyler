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

if TYPE_CHECKING:
    from .popup_disc_support import PopupDisc

pytest.importorskip("bdmvkit")
pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("real_tools")]


def menu_clips(disc: PopupDisc) -> list[Path]:
    """The clips of the menus of the disc that are played on their own: a picture and a menu."""
    found = []
    for path in sorted(disc.streams.glob("*.m2ts")):
        types = {stream["type"] for stream in bdparse.read_m2ts(path)["pmt"]["streams"]}
        if {"0x1B", "0x91"} <= types:  # a pop-up menu has a clip of its own, without picture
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
    def test_their_stream_is_declared_as_data(self, popup_disc: PopupDisc) -> None:
        clips = menu_clips(popup_disc)
        assert clips, "the disc of this test has a main menu"
        for path in clips:
            read = bdparse.read_m2ts(path)
            assert read["pmt"]["crc_ok"]
            ig = next(s for s in read["pmt"]["streams"] if s["type"] == "0x91")
            assert (ig["pid"], ig["descriptors"]) == ("0x1400", "05044b4c5641")

    def test_ffprobe_takes_no_menu_for_a_sound(self, popup_disc: PopupDisc) -> None:
        for path in menu_clips(popup_disc):
            entries = ffprobe(path, "-show_entries", "stream=id,codec_type")["streams"]
            streams = {s["id"]: s["codec_type"] for s in entries}
            assert streams["0x1400"] == "data", streams


class TestTheSound:
    def test_no_sound_starts_before_the_picture(self, popup_disc: PopupDisc) -> None:
        with_sound = 0
        for path in sorted(popup_disc.streams.glob("*.m2ts")):
            first = first_times(path)
            if "video" in first and "audio" in first:
                with_sound += 1
                assert first["audio"] >= first["video"], (path.name, first)
        assert with_sound, "the disc of this test has movies with a sound"
