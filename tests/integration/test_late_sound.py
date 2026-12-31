"""A sound of a transport stream that starts after what ffmpeg reads to analyze the file: its
table lists it, no packet of it is read. Its format is read all the same, so that a 5.1 keeps its
six channels and an AC-3 can be copied (real ffmpeg, x264 and ``bdmvkit``).
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from bdstyler.bdmv import WriteOptions
from bdstyler.bdmv.bdmvkit_writer import BdmvkitWriter
from bdstyler.core import media_import
from bdstyler.encoders.ffprobe import DEEP_PROBE, sounds_of_unknown_rate
from bdstyler.models import Project

from .interlace_support import disc_of

pytest.importorskip("bdmvkit")
pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("real_tools")]

SECONDS = 15
LATE = 12  # after the 7 s that ffmpeg reads of each stream of a transport stream


def late_sounds(out: Path) -> Path:
    """A ``.ts`` whose first sound (AC-3 stereo) is there from the start, and whose two others
    (AC-3 5.1 and E-AC-3 5.1) start at ``LATE`` seconds.
    """
    late = f"sine=frequency=880:sample_rate=48000:duration={SECONDS - LATE}"
    command = [
        str(shutil.which("ffmpeg")), "-hide_banner", "-nostdin", "-v", "error", "-y",
        "-f", "lavfi", "-i", f"color=black:size=320x180:rate=25:duration={SECONDS}",
        "-f", "lavfi", "-i", f"sine=frequency=440:sample_rate=48000:duration={SECONDS}",
        "-itsoffset", str(LATE), "-f", "lavfi", "-i", late,
        "-map", "0:v", "-map", "1:a", "-map", "2:a", "-map", "2:a",
        "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
        "-c:a:0", "ac3", "-ac:a:0", "2", "-c:a:1", "ac3", "-ac:a:1", "6",
        "-c:a:2", "eac3", "-ac:a:2", "6",
        "-f", "mpegts", "-mpegts_m2ts_mode", "1", str(out),
    ]  # fmt: skip
    subprocess.run(command, capture_output=True, check=True, timeout=120)
    return out


def sounds_of(clip: Path) -> list[tuple[str, int]]:
    """The codec and the number of channels of each sound of ``clip``, as a deep reading says."""
    command = [
        str(shutil.which("ffprobe")), "-v", "error", *DEEP_PROBE, "-select_streams", "a",
        "-show_entries", "stream=codec_name,channels", "-of", "json", str(clip),
    ]  # fmt: skip
    done = subprocess.run(command, capture_output=True, check=True, timeout=120, text=True)
    return [(s["codec_name"], s["channels"]) for s in json.loads(done.stdout)["streams"]]


def test_the_sounds_that_start_late_keep_their_channels_and_an_ac3_is_copied(
    tmp_path: Path,
) -> None:
    source = late_sounds(tmp_path / "film.ts")
    assert sounds_of_unknown_rate(source) == {2, 3}  # what a first reading finds of them

    title = media_import.new_title(source, media_import.analyze(source))
    assert title.media is not None
    found = [(s.codec, s.channels, s.sample_rate) for s in title.media.audio]
    assert found == [("ac3", 2, 48_000), ("ac3", 6, 48_000), ("eac3", 6, 48_000)]
    project = Project.new("Son tardif")
    project.add_title(title)

    plan = disc_of(project)
    assert [(a.channels, a.copy) for a in plan.titles[0].audio] == [
        (2, True),
        (6, True),
        (6, False),
    ]
    disc = tmp_path / "disc"
    BdmvkitWriter().write(plan, tmp_path / "images", disc, options=WriteOptions(draft=True))
    clip = disc / "BDMV" / "STREAM" / "00001.m2ts"
    assert sounds_of(clip) == [("ac3", 2), ("ac3", 6), ("ac3", 6)]
