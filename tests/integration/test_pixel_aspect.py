"""A movie whose pixels are not square keeps its shape on the disc: the real command of the
writer, run by the real ffmpeg on videos made like copies of DVDs and HDV tapes.

Each source is a white picture: on the clip, the white is what the movie fills of the frame, and
the black around it what the fit added.
"""

from __future__ import annotations

import importlib
import shutil
import subprocess
from pathlib import Path

import pytest

from bdstyler.bdmv.bdmvkit_writer import _clip_command, _ClipJob
from bdstyler.bdmv.plan import TitlePlan

FFMPEG = shutil.which("ffmpeg")
FPS = (24000, 1001)
FRAME = (1920, 1080)


def _has_libx264() -> bool:
    if FFMPEG is None:
        return False
    done = subprocess.run(
        [FFMPEG, "-hide_banner", "-encoders"], capture_output=True, text=True, timeout=60
    )
    return "libx264" in done.stdout


pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(not _has_libx264(), reason="ffmpeg with libx264 required"),
]


def white_video(out: Path, size: str, pixel: str) -> Path:
    """Half a second of white, ``size`` pixels of the shape ``pixel`` (width/height)."""
    assert FFMPEG is not None
    command = [
        FFMPEG, "-hide_banner", "-nostdin", "-v", "error", "-y", "-f", "lavfi",
        "-i", f"color=white:size={size}:rate=25:duration=0.5,setsar={pixel}",
        "-c:v", "libx264", "-preset", "ultrafast", str(out),
    ]  # fmt: skip
    subprocess.run(command, check=True, timeout=300)
    return out


def clip_of(source: Path, out: Path) -> Path:
    """``source`` encoded by the command of the writer (a draft: the quickest encoding)."""
    assert FFMPEG is not None
    encode = importlib.import_module("bdmvkit.encode")
    formats = importlib.import_module("bdmvkit.formats")
    title = TitlePlan(
        number=1, source_id="t", name="Film", source=source, chapters=(0.0,), audio=()
    )
    job = _ClipJob(title=title, video_stream=0, tracks=(), duration_s=0.5)
    command = _clip_command(encode, formats, FFMPEG, job, out, fps=FPS, draft=True)
    subprocess.run(command, check=True, timeout=300)
    return out


def lit(clip: Path) -> tuple[int, int, int, int]:
    """The white of the first picture of ``clip``: left, top, width, height."""
    assert FFMPEG is not None
    command = [
        FFMPEG, "-hide_banner", "-nostdin", "-v", "error", "-i", str(clip), "-frames:v", "1",
        "-pix_fmt", "gray", "-f", "rawvideo", "-",
    ]  # fmt: skip
    pixels = subprocess.run(command, check=True, capture_output=True, timeout=300).stdout
    width, height = FRAME
    assert len(pixels) == width * height  # the clip has the frame of the disc
    row = pixels[(height // 2) * width :][:width]
    column = pixels[width // 2 :: width]
    columns = [x for x in range(width) if row[x] > 128]
    rows = [y for y in range(height) if column[y] > 128]
    return columns[0], rows[0], len(columns), len(rows)


@pytest.mark.parametrize(
    ("size", "pixel", "filled"),
    [
        pytest.param("720x576", "64/45", (0, 0, 1920, 1080), id="PAL DVD 16:9"),
        pytest.param("720x576", "16/15", (240, 0, 1440, 1080), id="PAL DVD 4:3"),
        pytest.param("720x480", "32/27", (0, 0, 1920, 1080), id="NTSC DVD 16:9"),
        pytest.param("720x480", "8/9", (240, 0, 1440, 1080), id="NTSC DVD 4:3"),
        pytest.param("1440x1080", "4/3", (0, 0, 1920, 1080), id="HDV"),
        pytest.param("960x720", "4/3", (0, 0, 1920, 1080), id="DVCPRO HD"),
        pytest.param("720x576", "1/2", (622, 0, 676, 1080), id="narrow pixels"),
        pytest.param("1280x720", "1", (0, 0, 1920, 1080), id="square, 16:9"),
        pytest.param("640x480", "1", (240, 0, 1440, 1080), id="square, 4:3"),
        pytest.param("1920x800", "1", (0, 140, 1920, 800), id="square, scope"),
    ],
)
def test_a_movie_fills_what_its_display_aspect_asks(
    tmp_path: Path, size: str, pixel: str, filled: tuple[int, int, int, int]
) -> None:
    source = white_video(tmp_path / "source.mkv", size, pixel)
    assert lit(clip_of(source, tmp_path / "clip.m2ts")) == filled


def test_square_pixels_reach_the_encoder_as_before(tmp_path: Path) -> None:
    """The filter that squares the pixels leaves square ones alone: the pictures given to the
    encoder are, bit for bit, those of bdmvkit's fit alone (an odd size here, 1001 × 563, that
    a scaling of its own would have changed)."""
    assert FFMPEG is not None
    encode = importlib.import_module("bdmvkit.encode")
    formats = importlib.import_module("bdmvkit.formats")
    source = tmp_path / "source.mkv"
    make = [
        FFMPEG, "-hide_banner", "-nostdin", "-v", "error", "-y", "-f", "lavfi",
        "-i", "testsrc2=size=1001x563:rate=25:duration=0.4",
        "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv444p", str(source),
    ]  # fmt: skip
    subprocess.run(make, check=True, timeout=300)
    title = TitlePlan(
        number=1, source_id="t", name="Film", source=source, chapters=(0.0,), audio=()
    )
    job = _ClipJob(title=title, video_stream=0, tracks=(), duration_s=0.4)
    command = _clip_command(encode, formats, FFMPEG, job, tmp_path / "x", fps=FPS, draft=True)
    ours = command[command.index("-filter_complex") + 1]
    assert ours.startswith("[0:0]") and ours.endswith("[v]")
    theirs = f"[0:0]{encode.fit_filter(FPS)}[v]"
    assert ours != theirs

    def pictures(graph: str) -> str:
        hashed = [
            FFMPEG, "-hide_banner", "-nostdin", "-v", "error", "-i", str(source),
            "-filter_complex", graph, "-map", "[v]", "-f", "md5", "-",
        ]  # fmt: skip
        done = subprocess.run(hashed, check=True, capture_output=True, text=True, timeout=300)
        return done.stdout.strip()

    assert pictures(ours) == pictures(theirs) != ""
