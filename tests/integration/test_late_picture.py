"""A source whose picture starts after its sound, as a television capture does, really written
(real ffmpeg, x264 and ``bdmvkit``): no picture of its end is lost, and each chapter falls on the
picture that the chapter editor shows at its time.

Every picture of the source has its number drawn in its top rows (``numbered_clip``), so that the
picture of a mark of the disc and the picture of the preview can be told. The chapters that a
list of frame numbers gives (``core.chapter_files``) fall on those very pictures.
"""

from __future__ import annotations

import math
import shutil
import subprocess
from collections.abc import Callable
from pathlib import Path

import pytest

from bdstyler.bdmv import WriteOptions
from bdstyler.bdmv.bdmvkit_writer import BdmvkitWriter
from bdstyler.core.chapter_files import import_chapters
from bdstyler.core.frames import FrameSource, frame_source, keep_offset, step_frames
from bdstyler.diagnostics import bdparse
from bdstyler.encoders.ffmpeg import extract_frame
from bdstyler.models import FPS_25, Chapter, Deinterlace, Project

from .interlace_support import disc_of, project_of

pytest.importorskip("bdmvkit")
pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("real_tools")]

FPS = 25
SECONDS = 6
PICTURES = SECONDS * FPS
# 3325 ms: between two pictures, where a delay of 10 ms moves the next one (83 or 84)
CHAPTERS_MS = (0, 500, 2000, 3325, 4520, 5000)


def number_of(row: Callable[[int, int], float]) -> int:
    """The number that the 16 cells of 4 pixels of the two middle rows of the top strip say."""
    found = 0
    for cell in range(16):
        level = sum(row(y, 4 * cell + dx) for y in (2, 3) for dx in range(4)) / 8
        found |= (level > 128) << cell
    return found


def numbers_of(clip: Path) -> list[int]:
    """The number of the picture of the source that each picture of ``clip`` shows."""
    command = [
        str(shutil.which("ffmpeg")), "-hide_banner", "-nostdin", "-v", "error", "-i", str(clip),
        "-map", "0:v:0", "-vf", "crop=1920:180:0:0,scale=64:6:flags=area,format=gray",
        "-fps_mode", "passthrough", "-f", "rawvideo", "-",
    ]  # fmt: skip
    raw = subprocess.run(command, capture_output=True, check=True, timeout=300).stdout
    size = 64 * 6
    return [number_of(lambda y, x, at=at: raw[at + y * 64 + x]) for at in range(0, len(raw), size)]


def previewed(source: Path, time_ms: int) -> int:
    """The number of the picture that the chapter editor shows at ``time_ms``."""
    frame = extract_frame(source, time_ms / 1000, stream="V:0", width=64)
    return number_of(lambda y, x: frame.rgba[(y * frame.width + x) * 4])


def with_sound(picture: Path, out: Path, *, late: float) -> Path:
    """``picture`` with a sound, the picture starting ``late`` seconds after it."""
    command = [
        str(shutil.which("ffmpeg")), "-hide_banner", "-nostdin", "-v", "error", "-y",
        "-itsoffset", str(late), "-i", str(picture),
        "-f", "lavfi", "-i", f"sine=frequency=440:sample_rate=48000:duration={SECONDS + late}",
        "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "ac3", str(out),
    ]  # fmt: skip
    subprocess.run(command, capture_output=True, check=True, timeout=120)
    return out


def written(project: Project, folder: Path) -> tuple[list[int], list[int]]:
    """The disc of ``project``, made in ``folder``: the number of each picture of its movie, and
    that of the picture of each of its chapter marks.
    """
    disc = folder / "disc"
    plan, draft = disc_of(project), WriteOptions(draft=True)
    BdmvkitWriter().write(plan, folder / "images", disc, options=draft)
    shown = numbers_of(disc / "BDMV" / "STREAM" / "00001.m2ts")
    playlist = bdparse.parse_mpls((disc / "BDMV" / "PLAYLIST" / "00001.mpls").read_bytes())
    start = playlist["items"][0]["in_time"]
    marks = [(mark["time"] - start) / 45000 for mark in playlist["marks"]]
    return shown, [shown[math.ceil(mark * FPS - 0.01)] for mark in marks]


@pytest.mark.parametrize("container", ["ts", "mkv", "mp4"])
# 0.01 and 0.03 s: less than a picture, as the few milliseconds by which many captures' sound leads
@pytest.mark.parametrize("late", [0.0, 0.01, 0.03, 1.0])
def test_the_film_is_whole_and_its_chapters_are_on_the_pictures_of_the_editor(
    tmp_path: Path, numbered_clip: Callable[..., Path], container: str, late: float
) -> None:
    picture = numbered_clip("mp4", seconds=SECONDS, fps=FPS, gop=FPS)
    source = with_sound(picture, tmp_path / f"film.{container}", late=late)
    project = project_of({"Film": (source, Deinterlace.AUTO)}, FPS_25)
    project.titles[0].chapters = [Chapter(time_ms=time) for time in CHAPTERS_MS]
    shown, marked = written(project, tmp_path)

    # nothing of the end is lost, and only the wait for the first picture is added before it
    assert shown[-1] == PICTURES - 1
    assert len(shown) == PICTURES + round(late * FPS)
    assert shown[round(late * FPS) :] == list(range(PICTURES))
    # each mark shows what the editor shows at the time of its chapter (the first stays at the
    # start of the disc, on the first picture)
    assert marked == [previewed(source, time) for time in CHAPTERS_MS]


# under half a picture the disc holds nothing, and over it one; the chapters are counted from
# the first picture either way
@pytest.mark.parametrize("late", [0.01, 0.02, 0.03])
def test_the_chapters_of_a_list_of_frame_numbers_are_on_those_pictures(
    tmp_path: Path, numbered_clip: Callable[..., Path], late: float
) -> None:
    picture = numbered_clip("mp4", seconds=SECONDS, fps=FPS, gop=FPS)
    source = with_sound(picture, tmp_path / "film.mkv", late=late)
    project = project_of({"Film": (source, Deinterlace.AUTO)}, FPS_25)
    numbers = [0, 13, 62, 125]
    listed = tmp_path / "frames.txt"
    listed.write_text("".join(f"{number}\n" for number in numbers), encoding="utf-8")
    [title] = project.titles
    title.chapters = list(import_chapters(listed, title.media, title.name).chapters)
    _, marked = written(project, tmp_path)
    assert marked == numbers


def test_the_preview_of_a_chapter_between_two_pictures_steps_one_picture_at_a_time(
    tmp_path: Path, numbered_clip: Callable[..., Path]
) -> None:
    picture = numbered_clip("mp4", seconds=SECONDS, fps=FPS, gop=FPS)
    source = with_sound(picture, tmp_path / "film.mkv", late=0.01)
    project = project_of({"Film": (source, Deinterlace.AUTO)}, FPS_25)
    [title] = project.titles
    listed = tmp_path / "frames.txt"
    listed.write_text("62\n", encoding="utf-8")
    at = import_chapters(listed, title.media, title.name).chapters[-1].time_ms
    frames = frame_source(title)
    assert isinstance(frames, FrameSource)
    around = [keep_offset(frames, at, step_frames(frames, at, count)) for count in (-1, 0, 1)]
    assert [previewed(source, time) for time in around] == [61, 62, 63]
