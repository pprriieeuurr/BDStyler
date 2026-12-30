"""Each chapter of a disc opens on the picture that the chapter editor shows at its time, also
where the time, kept in whole milliseconds, falls just after its picture, and where the disc does
not run at the rate of the video (real ffmpeg, x264 and ``bdmvkit``, numbered pictures).

A conversion of the rate leaves pictures of the source out of the disc: a chapter on one of them
opens on the next picture that the disc holds.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from fractions import Fraction
from pathlib import Path

import pytest

from bdstyler.bdmv import WriteOptions
from bdstyler.bdmv.bdmvkit_writer import BdmvkitWriter
from bdstyler.core.frames import FrameSource, frame_source
from bdstyler.diagnostics import bdparse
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
from .test_late_picture import numbers_of, previewed, with_sound

pytest.importorskip("bdmvkit")
pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("real_tools")]


def opened(project: Project, folder: Path, *, fields: bool = False) -> tuple[list[int], list]:
    """The disc of ``project``, written in ``folder``: the number of the picture of each picture of
    its film (of each field with ``fields``), and, for each of its marks, the numbers of the
    picture it opens on (of its two fields with ``fields``).
    """
    disc = folder / "disc"
    plan = disc_of(project)
    BdmvkitWriter().write(plan, folder / "images", disc, options=WriteOptions(draft=True))

    shown = numbers_of(disc / "BDMV" / "STREAM" / "00001.m2ts", fields=fields)
    playlist = bdparse.parse_mpls((disc / "BDMV" / "PLAYLIST" / "00001.mpls").read_bytes())
    start = playlist["items"][0]["in_time"]
    fps = plan.frame_rate.numerator / plan.frame_rate.denominator
    marks = [(mark["time"] - start) / 45000 for mark in playlist["marks"]]
    per = 2 if fields else 1
    indexes = [math.ceil(mark * fps - 0.01) for mark in marks]
    return shown, [shown[index * per : index * per + per] for index in indexes]


def check(
    source: Path,
    rate: FrameRate,
    times_ms: tuple[int, ...],
    folder: Path,
    *,
    mode: Deinterlace = Deinterlace.AUTO,
    fields: bool = False,
) -> None:
    project = project_of({"Film": (source, mode)}, rate)
    project.titles[0].chapters = [Chapter(time_ms=time) for time in times_ms]

    shown, marked = opened(project, folder, fields=fields)

    wanted = [previewed(source, time) for time in times_ms]
    held = set(shown)
    # a picture that the conversion of the rate leaves out: the next one that the disc holds
    expected = [n if n in held else min(x for x in held if x > n) for n in wanted]
    assert len(marked) == len(times_ms)
    assert all(n in pictures for n, pictures in zip(expected, marked, strict=True)), (
        expected,
        marked,
    )


def at(fps: str, *pictures: int, after_ms: int = 0) -> tuple[int, ...]:
    """The start of the disc, then the times of those pictures of a video at ``fps``, each to the
    nearest millisecond, as a chapter that was detected or read from the video keeps them,
    ``after_ms`` later.
    """
    rate = Fraction(fps)
    return (0, *(round(n * 1000 / rate) + after_ms for n in pictures))


@pytest.mark.parametrize(
    ("source_fps", "rate", "pictures", "seconds"),
    [
        # a time rounded up to the next millisecond falls after its picture
        ("24000/1001", FPS_23_976, (25, 49, 66, 100), 8),
        ("30000/1001", FPS_29_97, (30, 49, 68, 87, 106), 8),
        # the disc runs slower than the video: one picture in a thousand is left out
        ("24", FPS_23_976, (12, 100, 499, 505, 560), 24),
        ("30", FPS_29_97, (15, 131, 500, 503, 620), 24),
        # a picture of the video in twenty-four or so is left out (25 on 23.976), or shown twice
        # (23.976 on 25)
        ("25", FPS_23_976, (12, 25, 39, 51, 64, 77, 90), 8),
        ("24000/1001", FPS_25, (25, 77, 103, 130, 142, 168), 8),
    ],
)
def test_a_chapter_opens_on_the_picture_that_the_editor_shows(
    tmp_path: Path,
    numbered_clip: Callable[..., Path],
    source_fps: str,
    rate: FrameRate,
    pictures: tuple[int, ...],
    seconds: int,
) -> None:
    picture = numbered_clip("mp4", seconds=seconds, fps=source_fps, gop=30)
    source = with_sound(picture, tmp_path / "film.mkv", late=0)

    check(source, rate, at(source_fps, *pictures), tmp_path)


@pytest.mark.parametrize(
    ("source_fps", "rate", "pictures"),
    [("25", FPS_25, (10, 48, 86, 143)), ("24000/1001", FPS_23_976, (24, 72, 120, 141))],
)
def test_a_chapter_just_after_a_picture_opens_on_the_next_one(
    tmp_path: Path,
    numbered_clip: Callable[..., Path],
    source_fps: str,
    rate: FrameRate,
    pictures: tuple[int, ...],
) -> None:
    """One millisecond after a picture, the editor shows the next one, and so does the disc."""
    picture = numbered_clip("mp4", seconds=6, fps=source_fps, gop=30)
    source = with_sound(picture, tmp_path / "film.mkv", late=0)

    check(source, rate, at(source_fps, *pictures, after_ms=1), tmp_path)


@pytest.mark.parametrize("container", ["mp4", "mkv", "ts"])
def test_a_chapter_in_the_last_second_of_a_picture_that_starts_late(
    tmp_path: Path, numbered_clip: Callable[..., Path], container: str
) -> None:
    """The picture starts a second after the sound and so ends a second later than it lasts: the
    editor reaches it and the disc makes its chapter.
    """
    picture = numbered_clip("mp4", seconds=6, fps="25", gop=25)
    source = with_sound(picture, tmp_path / f"film.{container}", late=1.0)
    project = project_of({"Film": (source, Deinterlace.AUTO)}, FPS_25)
    frames = frame_source(project.titles[0])
    assert isinstance(frames, FrameSource)
    # a transport stream is counted from its first picture: 6 s; the others from the start,
    # which the AC-3 sound of ffmpeg 6 puts 5 ms before 0 in Matroska
    end = 6000 if container == "ts" else 7000
    assert end <= frames.duration_ms <= end + 10

    check(source, FPS_25, (0, end - 500), tmp_path)


@pytest.mark.parametrize("late_ms", [0, 500])
def test_the_chapters_of_built_fields_open_on_the_picture_of_the_editor(
    tmp_path: Path, numbered_clip: Callable[..., Path], late_ms: int
) -> None:
    """59.94 pictures a second woven into the fields of a 1080i29.97 disc: each chapter opens on
    the picture of the disc that holds its field.
    """
    picture = numbered_clip("mp4", seconds=6, fps="60000/1001", gop=30)
    source = with_sound(picture, tmp_path / "film.mkv", late=late_ms / 1000)
    times = at("60000/1001", 41, 65, 92, 119, 146, 200)

    check(source, FPS_29_97, times, tmp_path, mode=Deinterlace.FIELDS, fields=True)


@pytest.mark.parametrize("late_ms", [0, 730])
@pytest.mark.parametrize(("source_fps", "rate"), [("50", FPS_25), ("60000/1001", FPS_29_97)])
def test_a_chapter_on_a_picture_that_one_picture_in_two_leaves_out_opens_on_the_next(
    tmp_path: Path,
    numbered_clip: Callable[..., Path],
    source_fps: str,
    rate: FrameRate,
    late_ms: int,
) -> None:
    """A video at twice the rate of the disc, which takes one picture in two."""
    picture = numbered_clip("mp4", seconds=6, fps=source_fps, gop=30)
    source = with_sound(picture, tmp_path / "film.mkv", late=late_ms / 1000)

    check(source, rate, at(source_fps, 21, 52, 83, 115, 147, 241), tmp_path)


@pytest.mark.parametrize("late_ms", [250, 1000])
def test_the_chapters_of_a_late_video_at_23976_open_on_the_picture_of_the_editor(
    tmp_path: Path, numbered_clip: Callable[..., Path], late_ms: int
) -> None:
    """With the chapter times of the editor, in whole milliseconds; the second chapter is before
    the picture of a late video starts.
    """
    picture = numbered_clip("mp4", seconds=8, fps="24000/1001", gop=30)
    source = with_sound(picture, tmp_path / "film.mkv", late=late_ms / 1000)
    times = at("24000/1001", 12, 41, 55, 90, 130, 170)

    check(source, FPS_23_976, times, tmp_path)
