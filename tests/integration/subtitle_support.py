"""What the integration tests of the subtitles read a finished clip with: ffmpeg's own decoder (a
picture of the clip with a subtitle track laid over it, at a given time) and the stream of one
track taken out as a ``.sup``. Both share nothing with the writer of the disc.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

__all__ = ["FFMPEG", "FFPROBE", "changed", "gray", "pgs_stream", "run"]

FFMPEG, FFPROBE = shutil.which("ffmpeg"), shutil.which("ffprobe")


def run(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(args, capture_output=True, text=True, timeout=300, check=True)


def pgs_stream(clip: Path, pid: int, out: Path) -> bytes:
    """The PGS stream of ``clip`` at transport stream PID ``pid``, as ffmpeg demuxes it."""
    assert FFMPEG is not None
    run(
        FFMPEG, "-hide_banner", "-nostdin", "-v", "error", "-y", "-i", str(clip),
        "-map", f"0:#0x{pid:04x}", "-c:s", "copy", "-f", "sup", str(out),
    )  # fmt: skip
    return out.read_bytes()


def gray(clip: Path, at: float, track: int | None) -> bytes:
    """The picture of ``clip`` at ``at`` s as 192 x 108 grey levels, with the subtitle track
    ``track`` (1 is the first) laid over it by ffmpeg's decoder; ``None``: the picture alone."""
    assert FFMPEG is not None
    graph = (
        f"[0:v:0][0:s:{track - 1}]overlay,scale=192:108[v]"
        if track is not None
        else "[0:v:0]scale=192:108[v]"
    )
    done = subprocess.run(
        [
            FFMPEG, "-hide_banner", "-v", "error", "-i", str(clip), "-filter_complex", graph,
            "-map", "[v]", "-ss", f"{at}", "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "gray",
            "-",
        ],
        capture_output=True, timeout=120, check=True,
    )  # fmt: skip
    return done.stdout


def changed(clip: Path, at: float, track: int) -> int:
    """How many pixels ffmpeg's decoder changes at ``at`` s by showing the subtitle track ``track``
    (a 192 x 108 picture): none when the track shows nothing."""
    plain, covered = gray(clip, at, None), gray(clip, at, track)
    return sum(1 for a, b in zip(plain, covered, strict=True) if abs(a - b) > 10)
