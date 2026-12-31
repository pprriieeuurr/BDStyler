"""A transport stream, or a Matroska file, whose PGS tracks start before its picture and its
sound, or after them: the subtitles of the disc fall on the pictures that they were on (real
ffmpeg, x264 and ``bdmvkit``). ffmpeg counts the times of an extraction from the earliest stream
that it reads, before the start of the file or not according to its version (up to 7.1 it does,
9 does not), and its ``.sup`` muxer would move each file on its own.
"""

from __future__ import annotations

import struct
from collections.abc import Sequence
from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication

from bdstyler.bdmv.pgs import Display, write_pgs

from .subtitle_disc_support import bar, compile_title, streams_of
from .subtitle_support import FFMPEG, run

kit = pytest.importorskip("bdmvkit.pgs")
pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("real_tools")]

SECONDS = 10
PICTURE = 3.0  # when the picture and the sound start in the file (before the mux delay)


def without_opening(sup: Path) -> None:
    """Takes out of ``sup`` the empty composition that opens it: its first packet is a screen."""
    data, at = sup.read_bytes(), 0
    while True:
        kind, length = data[at + 10], struct.unpack_from(">H", data, at + 11)[0]
        at += 13 + length
        if kind == 0x80:  # the end of the first display set
            break
    sup.write_bytes(data[at:])


def film_with(
    root: Path,
    tracks: Sequence[tuple[float, Path]],
    container: str = "ts",
    picture: float = PICTURE,
) -> Path:
    """A video whose picture and sound start at ``picture``, with a PGS track for each
    ``(start, sup)``: the file given to ffmpeg, its first packet placed at ``start``."""
    assert FFMPEG is not None
    film = root / f"film.{container}"
    inputs = [
        "-itsoffset", str(picture), "-f", "lavfi", "-i",
        f"color=c=0x203040:size=1920x1080:rate=24000/1001:duration={SECONDS}",
        "-itsoffset", str(picture), "-f", "lavfi", "-i",
        f"sine=frequency=440:sample_rate=48000:duration={SECONDS}",
    ]  # fmt: skip
    maps = ["-map", "0:v", "-map", "1:a"]
    for number, (start, sup) in enumerate(tracks, 2):
        inputs += ["-itsoffset", str(start), "-i", str(sup)]
        maps += ["-map", f"{number}:s"]
    run(
        FFMPEG, "-hide_banner", "-v", "error", "-y", *inputs, *maps,
        "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "ac3", "-c:s", "copy",
        *(("-f", "mpegts", "-mpegts_m2ts_mode", "1") if container == "ts" else ()), str(film),
    )  # fmt: skip
    return film


def screens_on_the_disc(film: Path, root: Path, count: int) -> list[list[float]]:
    """When the screens of each track of the disc made from ``film`` show (s)."""

    def keep(tracks) -> None:
        for track in tracks:
            track.enabled = True

    _, _, clip = compile_title(film, root, "disc", tweak=keep)
    found = streams_of(clip, root, "disc", range(1, count + 1))
    return [
        [pts / 90_000 for pts, pictures, _ in kit.decode(found[track]) if pictures]
        for track in range(1, count + 1)
    ]


def test_the_subtitles_fall_on_the_pictures_that_they_were_on(
    tmp_path: Path, qapp: QApplication
) -> None:
    """A track that starts 2 s before the picture and the sound, with an empty composition."""
    sup = tmp_path / "piste.sup"
    write_pgs(sup, [Display(6.0, 8.0, bar())])  # at 4 to 6 s of the video
    film = film_with(tmp_path, [(PICTURE - 2.0, sup)])

    (screens,) = screens_on_the_disc(film, tmp_path, 1)
    assert screens == pytest.approx([4.0], abs=0.01)


@pytest.mark.parametrize(
    ("container", "early"),
    # more, or less, than a second before the picture, and more than the 10 s from which
    # ffmpeg takes a gap for a jump of the clock
    [("ts", 2.0), ("ts", 0.5), ("mkv", 2.0), ("ts", 15.0)],
)
def test_each_track_keeps_its_own_times(
    tmp_path: Path, qapp: QApplication, container: str, early: float
) -> None:
    """A track whose first packet is a screen before the picture, and one that starts after it:
    the screen before the video is left out, the others fall where they were."""
    first, second = tmp_path / "avant.sup", tmp_path / "apres.sup"
    # relative to the picture: a screen at -early, then one at 1 s; the other track one at 4 s
    write_pgs(first, [Display(1.0, 1.3, bar()), Display(2.0 + early, 3.0 + early, bar())])
    without_opening(first)
    write_pgs(second, [Display(1.0, 2.0, bar())])
    without_opening(second)
    picture = max(PICTURE, early + 1.0)  # the file given to ffmpeg starts at 0 or later
    tracks = [(picture - early, first), (picture + 4.0, second)]
    film = film_with(tmp_path, tracks, container, picture)

    early_track, late_track = screens_on_the_disc(film, tmp_path, 2)
    assert early_track == pytest.approx([1.0], abs=0.01)
    assert late_track == pytest.approx([4.0], abs=0.01)
