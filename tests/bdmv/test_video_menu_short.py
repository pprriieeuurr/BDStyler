"""A video shorter than a picture of the disc behind a menu (since 2.8.0): ``fps`` rounded its only
instant away, and the period, made over a color that has no end, was encoded forever.

The commands of :mod:`bdstyler.bdmv.video_menu`, and the real ffmpeg (skipped if missing) with a
time limit: what they give, and that they end.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

from bdstyler.bdmv import video_menu
from bdstyler.bdmv.plan import MenuPlan
from bdstyler.encoders.ffprobe import probe_menu_video

FFMPEG = shutil.which("ffmpeg")

#: The rate of the disc of these tests, and its frame (small: the pictures are only looked at).
FPS = (24000, 1001)
SIZE = (320, 180)


def _has_x264() -> bool:
    if FFMPEG is None or shutil.which("ffprobe") is None:
        return False
    command = [FFMPEG, "-hide_banner", "-encoders"]
    done = subprocess.run(command, capture_output=True, text=True, timeout=60, check=False)
    return "libx264" in done.stdout


def menu_plan(video: Path, video_s: float, stream: int = 0) -> MenuPlan:
    """A menu of color blue with ``video``, ``video_s`` long, behind it."""
    return MenuPlan(
        number=1,
        slug="m1",
        source_id="m",
        name="Menu principal",
        width=1920,
        height=1080,
        background="menus/m1/background.png",
        default_button="b",
        buttons=(),
        video=video,
        video_s=video_s,
        video_stream=stream,
        background_color="#0000FF",
    )


@pytest.mark.parametrize(
    ("video_s", "passed"),
    [
        (0.001, True),
        (0.02, True),
        (1001 / 24000 - 1e-6, True),
        (1001 / 24000, False),  # a picture of the disc: as any video
        (3.0, False),
    ],
)
def test_only_a_video_shorter_than_a_picture_keeps_its_last_one(
    video_s: float, passed: bool
) -> None:
    menu = menu_plan(Path("loop.mp4"), video_s)
    graph = video_menu.background_graph(menu, "[0:0]", SIZE, FPS)
    assert ("fps=24000/1001:eof_action=pass," in graph) == passed
    assert ("fps=24000/1001," in graph) != passed


# --------------------------------------------------------------------------- #
# The real ffmpeg
# --------------------------------------------------------------------------- #
def _ffmpeg(*arguments: str) -> bytes:
    assert FFMPEG is not None
    command = [FFMPEG, "-hide_banner", "-nostdin", "-v", "error", "-y", *arguments]
    return subprocess.run(command, check=True, capture_output=True, timeout=120).stdout


def _one_picture(path: Path) -> Path:
    """A video of one red picture, shorter than one of the disc: 17 ms (MP4) or 20 ms (GIF)."""
    red = ["-f", "lavfi", "-i", f"color=c=red:s=160x90:r={60 if path.suffix == '.mp4' else 50}"]
    if path.suffix == ".mp4":
        _ffmpeg(*red, "-frames:v", "1", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(path))
    else:
        _ffmpeg(*red, "-frames:v", "1", "-final_delay", "2", str(path))
    return path


def _period(menu: MenuPlan, out: Path, seconds: float) -> list[tuple[int, int, int]]:
    """The color at the center of each picture of the period of ``menu``."""
    assert FFMPEG is not None
    command = video_menu.period_command(FFMPEG, menu, out, size=SIZE, fps=FPS, seconds=seconds)
    subprocess.run(command, check=True, capture_output=True, timeout=120)  # it ends
    pictures = _ffmpeg("-i", str(out), "-f", "rawvideo", "-pix_fmt", "rgb24", "-")
    width, height = SIZE
    frame = width * height * 3
    center = (height // 2 * width + width // 2) * 3
    assert len(pictures) % frame == 0
    colors = []
    for start in range(center, len(pictures), frame):
        red, green, blue = pictures[start : start + 3]
        colors.append((red, green, blue))
    return colors


integration = pytest.mark.integration
needs_x264 = pytest.mark.skipif(not _has_x264(), reason="ffmpeg with libx264 required")


@integration
@needs_x264
@pytest.mark.parametrize("name", ["one.mp4", "one.gif"])
def test_the_period_of_a_video_shorter_than_a_picture_is_its_picture(
    name: str, tmp_path: Path
) -> None:
    video = _one_picture(tmp_path / name)
    measured = probe_menu_video(video)
    assert measured.duration_s < FPS[1] / FPS[0]
    menu = menu_plan(video, measured.duration_s, measured.stream)
    ((red, green, blue),) = _period(menu, tmp_path / "period.mkv", seconds=9.0)
    assert red > 200 and green < 60 and blue < 60  # the video, not the color of the menu


@integration
@needs_x264
def test_the_period_ends_with_the_clip_whatever_the_video_gives(tmp_path: Path) -> None:
    video = _one_picture(tmp_path / "one.mp4")
    menu = menu_plan(video, 3.0)  # as a length wrongly measured: no picture comes from it
    pictures = _period(menu, tmp_path / "period.mkv", seconds=2.0)
    assert len(pictures) <= 73  # 3 s, a second past the clip
    assert all(blue > 200 and red < 60 for red, _green, blue in pictures)
