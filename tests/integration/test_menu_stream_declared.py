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


def probed(path: Path) -> dict[str, str]:
    """What ffprobe takes each stream of ``path`` for, by its PID."""
    ffprobe = shutil.which("ffprobe")
    assert ffprobe is not None
    command = [ffprobe, "-v", "error", "-of", "json", "-show_entries", "stream=id,codec_type"]
    done = subprocess.run([*command, str(path)], check=True, capture_output=True, timeout=120)
    return {s["id"]: s["codec_type"] for s in json.loads(done.stdout)["streams"]}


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
            streams = probed(path)
            assert streams["0x1400"] == "data", streams
