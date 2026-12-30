"""A transport stream whose PGS track starts before its picture and its sound: ffmpeg counts the
times of an extraction from the earliest stream that it reads, so the subtitles came as late as
the track starts early (real ffmpeg, x264 and ``bdmvkit``).
"""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication

from bdstyler.bdmv.pgs import Display, write_pgs

from .subtitle_disc_support import bar, compile_title, streams_of
from .subtitle_support import FFMPEG, run

kit = pytest.importorskip("bdmvkit.pgs")
pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("real_tools")]

SECONDS = 10
EARLY = 2  # the track starts 2 s before the picture and the sound


def early_subtitles(root: Path) -> Path:
    """A ``.ts`` whose picture and sound start ``EARLY`` seconds after its PGS track, whose screen
    at 6 to 8 s of the track is at 4 to 6 s of the video.
    """
    assert FFMPEG is not None
    subtitles, film = root / "piste.sup", root / "film.ts"
    write_pgs(subtitles, [Display(6.0, 8.0, bar())])
    run(
        FFMPEG, "-hide_banner", "-v", "error", "-y",
        "-itsoffset", str(EARLY), "-f", "lavfi", "-i",
        f"color=c=0x203040:size=1920x1080:rate=24000/1001:duration={SECONDS}",
        "-itsoffset", str(EARLY), "-f", "lavfi", "-i",
        f"sine=frequency=440:sample_rate=48000:duration={SECONDS}",
        "-i", str(subtitles), "-map", "0:v", "-map", "1:a", "-map", "2:s",
        "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "ac3", "-c:s", "copy",
        "-f", "mpegts", "-mpegts_m2ts_mode", "1", str(film),
    )  # fmt: skip
    return film


def test_the_subtitles_fall_on_the_pictures_that_they_were_on(
    tmp_path: Path, qapp: QApplication
) -> None:
    film = early_subtitles(tmp_path)

    def keep(tracks) -> None:
        for track in tracks:
            track.enabled = True

    _, _, clip = compile_title(film, tmp_path, "disc", tweak=keep)

    stream = streams_of(clip, tmp_path, "disc", [1])[1]
    shown = [(round(pts / 90_000, 2), bool(pictures)) for pts, pictures, _ in kit.decode(stream)]
    assert shown == [(0.0, False), (4.0, True), (6.0, False)]
