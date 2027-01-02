"""A source whose picture starts after its sound, as a television capture does, really written
(real ffmpeg, x264 and ``bdmvkit``): no picture of its end is lost, none is dropped or doubled on
the way, and each chapter falls on the picture that the chapter editor shows at its time.

Every picture of the source has its number drawn in its top rows (``numbered_clip``), so that the
picture of a mark of the disc and the picture of the preview can be told. The chapters that a
list of frame numbers gives (``core.chapter_files``) fall on those very pictures.
"""

from __future__ import annotations

import math
import shutil
import subprocess
from collections.abc import Callable
from fractions import Fraction
from pathlib import Path

import pytest

from bdstyler.bdmv import WriteOptions
from bdstyler.bdmv.bdmvkit_writer import BdmvkitWriter
from bdstyler.core.chapter_files import import_chapters
from bdstyler.core.frames import FrameSource, frame_source, keep_offset, step_frames
from bdstyler.diagnostics import bdparse
from bdstyler.encoders.ffmpeg import extract_frame
from bdstyler.models import (
    FPS_23_976,
    FPS_25,
    FPS_29_97,
    Chapter,
    Deinterlace,
    FrameRate,
    Project,
)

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


def numbers_of(clip: Path, *, fields: bool = False) -> list[int]:
    """The number of the picture of the source that each picture of ``clip`` shows; with
    ``fields``, that of each field, the two of a picture one after the other, the top one first.
    """
    split = "separatefields,crop=1920:90:0:0" if fields else "crop=1920:180:0:0"
    command = [
        str(shutil.which("ffmpeg")), "-hide_banner", "-nostdin", "-v", "error", "-i", str(clip),
        "-map", "0:v:0", "-vf", f"{split},scale=64:6:flags=area,format=gray",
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


def interlaced_numbers(path: Path, *, seconds: int = 2) -> Path:
    """A 1920×1080 movie at 29.97 whose pictures are numbered and coded as interlaced, top field
    first, both fields alike: ffprobe calls it interlaced.
    """
    cells = (
        "geq=lum='if(lt(Y,6),255*mod(floor(N/pow(2,floor(X/4))),2),lum(X,Y))'"
        ":cb='cb(X,Y)':cr='cr(X,Y)'"
    )
    graph = (
        f"testsrc2=size=64x36:duration={seconds}:rate=30000/1001,{cells},"
        "scale=1920:1080:flags=neighbor,setfield=tff,format=yuv420p"
    )
    command = [
        str(shutil.which("ffmpeg")), "-hide_banner", "-nostdin", "-v", "error", "-y",
        "-f", "lavfi", "-i", graph, "-c:v", "libx264", "-preset", "ultrafast",
        "-x264-params", "tff=1", str(path),
    ]  # fmt: skip
    subprocess.run(command, capture_output=True, check=True, timeout=120)
    return path


def written(project: Project, folder: Path, *, fields: bool = False) -> tuple[list[int], list[int]]:
    """The disc of ``project``, written in ``folder``: the number of each picture of its film (of
    each field with ``fields``), and that of the picture of each of its marks.
    """
    disc = folder / "disc"
    plan, draft = disc_of(project), WriteOptions(draft=True)
    BdmvkitWriter().write(plan, folder / "images", disc, options=draft)

    shown = numbers_of(disc / "BDMV" / "STREAM" / "00001.m2ts", fields=fields)
    playlist = bdparse.parse_mpls((disc / "BDMV" / "PLAYLIST" / "00001.mpls").read_bytes())
    start = playlist["items"][0]["in_time"]
    fps = plan.frame_rate.numerator / plan.frame_rate.denominator
    marks = [(mark["time"] - start) / 45000 for mark in playlist["marks"]]
    per_picture = 2 if fields else 1
    return shown, [shown[math.ceil(mark * fps - 0.01) * per_picture] for mark in marks]


@pytest.mark.parametrize("container", ["ts", "mkv", "mp4"])
# 10 and 30 ms: less than a picture, as the few milliseconds by which many captures' sound leads;
# 580 ms: 14 pictures and a half, which floating point counts a hair short
@pytest.mark.parametrize("late_ms", [0, 10, 30, 580, 1000])
def test_the_film_is_whole_and_its_chapters_are_on_the_pictures_of_the_editor(
    tmp_path: Path, numbered_clip: Callable[..., Path], container: str, late_ms: int
) -> None:
    picture = numbered_clip("mp4", seconds=SECONDS, fps=FPS, gop=FPS)
    source = with_sound(picture, tmp_path / f"film.{container}", late=late_ms / 1000)
    project = project_of({"Film": (source, Deinterlace.AUTO)}, FPS_25)
    project.titles[0].chapters = [Chapter(time_ms=time) for time in CHAPTERS_MS]
    held = (late_ms * FPS + 500) // 1000  # half a picture counted as one

    shown, marked = written(project, tmp_path)

    # nothing of the end is lost, and only the wait for the first picture is added before it
    assert shown[-1] == PICTURES - 1
    assert len(shown) == PICTURES + held
    assert shown[held:] == list(range(PICTURES))
    # each mark shows what the editor shows at the time of its chapter (the first stays at the
    # start of the disc, on the first picture)
    assert marked == [previewed(source, time) for time in CHAPTERS_MS]


@pytest.mark.parametrize(
    ("source_fps", "rate", "late_ms", "held", "picked"),
    [
        # a Matroska file gives its times in whole milliseconds: with a delay of about half a
        # picture, the pictures would fall one side or the other of it at random
        ("30000/1001", FPS_29_97, 17, 1, 1),
        ("24000/1001", FPS_23_976, 21, 1, 1),
        ("60000/1001", FPS_29_97, 17, 1, 2),
        ("30000/1001", FPS_29_97, 8, 0, 1),
    ],
)
def test_a_picture_late_by_about_half_a_picture_of_the_disc_loses_and_doubles_nothing(
    tmp_path: Path,
    numbered_clip: Callable[..., Path],
    source_fps: str,
    rate: FrameRate,
    late_ms: int,
    held: int,
    picked: int,
) -> None:
    picture = numbered_clip("mp4", seconds=2, fps=source_fps, gop=30)
    source = with_sound(picture, tmp_path / "film.mkv", late=late_ms / 1000)
    project = project_of({"Film": (source, Deinterlace.AUTO)}, rate)

    shown, _ = written(project, tmp_path)

    # the pictures of the source that the disc takes, after the wait for the first one
    pictures = range(0, math.ceil(2 * float(Fraction(source_fps)) - 0.01), picked)
    assert shown == [0] * held + list(pictures)


@pytest.mark.parametrize("mode", [Deinterlace.AUTO, Deinterlace.FIELDS])
def test_an_interlaced_picture_late_by_about_half_a_picture_loses_and_doubles_nothing(
    tmp_path: Path, mode: Deinterlace
) -> None:
    """Deinterlaced, or its fields kept (native 1080i)."""
    picture = interlaced_numbers(tmp_path / "picture.mp4")
    source = with_sound(picture, tmp_path / "film.mkv", late=0.017)
    project = project_of({"Film": (source, mode)}, FPS_29_97)

    shown, _ = written(project, tmp_path)

    assert shown == [0, *range(60)]


@pytest.mark.parametrize(
    ("late_ms", "held"),
    # half a picture of the fit (59.94): what a Matroska file gives would fall one side or the
    # other at random; 9 ms: one picture of the disc is held, and the end of the film follows
    [(0, 0), (9, 1), (25, 1), (42, 2)],
)
def test_built_fields_of_a_late_picture_are_whole_and_their_pairs_are_kept(
    tmp_path: Path, numbered_clip: Callable[..., Path], late_ms: int, held: int
) -> None:
    picture = numbered_clip("mp4", seconds=2, fps="60000/1001", gop=30)
    source = with_sound(picture, tmp_path / "film.mkv", late=late_ms / 1000)
    project = project_of({"Film": (source, Deinterlace.FIELDS)}, FPS_29_97)

    shown, _ = written(project, tmp_path, fields=True)

    fields = list(zip(shown[0::2], shown[1::2], strict=True))
    assert fields == [(0, 1)] * held + [(number, number + 1) for number in range(0, 120, 2)]


def test_the_chapters_of_built_fields_are_on_the_pictures_of_the_editor(
    tmp_path: Path, numbered_clip: Callable[..., Path]
) -> None:
    """A 50 pictures a second Matroska file that is 10 ms late on a 1080i25 disc: the fit holds
    half a picture of the disc more than the disc counts, and one picture of the disc is held.
    """
    picture = numbered_clip("mp4", seconds=SECONDS, fps=50, gop=FPS)
    source = with_sound(picture, tmp_path / "film.mkv", late=0.01)
    # pictures that begin a picture of the disc (even numbers), at their instant (530) and between
    # two pictures, where the editor shows the next one (1000, 1520, 2000)
    times = (0, 530, 1000, 1520, 2000)
    project = project_of({"Film": (source, Deinterlace.FIELDS)}, FPS_25)
    project.titles[0].chapters = [Chapter(time_ms=time) for time in times]

    _, marked = written(project, tmp_path, fields=True)

    assert marked == [previewed(source, time) for time in times]


# under half a picture the disc holds nothing, and over it one; the chapters are counted from
# the first picture either way. A second late, the last pictures of an MP4 come after the length
# of its video stream: their chapters are kept
@pytest.mark.parametrize(
    ("container", "late"), [("mkv", 0.01), ("mkv", 0.02), ("mkv", 0.03), ("mp4", 1.0)]
)
def test_the_chapters_of_a_list_of_frame_numbers_are_on_those_pictures(
    tmp_path: Path, numbered_clip: Callable[..., Path], container: str, late: float
) -> None:
    picture = numbered_clip("mp4", seconds=SECONDS, fps=FPS, gop=FPS)
    source = with_sound(picture, tmp_path / f"film.{container}", late=late)
    project = project_of({"Film": (source, Deinterlace.AUTO)}, FPS_25)
    numbers = [0, 13, 62, 125, PICTURES - 1]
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
