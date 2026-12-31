"""The subtitle tracks that BDStyler draws (from a text, or from the pictures of a DVD or a
recording) for a video whose sound starts before its picture (real ffmpeg, x264 and ``bdmvkit``):
their times are those of the clip, which begins with the sound and holds the first picture until it
comes, so the video ends the lead of the sound later than its picture lasts. A line of the last
moments is on the disc, and nothing is said of it; a copy, whose playlist starts on the first
picture, says which lines its negative offset takes before it.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication

from bdstyler.models import EncodingMode, SubtitleTrack, Title

from .copy_support import bluray_source
from .subtitle_disc_support import compile_title, streams_of
from .subtitle_support import FFMPEG, run

kit = pytest.importorskip("bdmvkit.pgs")
pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("real_tools")]

#: The lead of the sound on the picture, and how long the picture lasts (s): the clip ends at 8 s.
LEAD = 2.0
PICTURE = 6.0
#: A line near the end of the video, on the clock of the clip: after the 6 s that the picture lasts,
#: before the 8 s where it ends.
LAST = (6.6, 7.4)
#: A line that is on in the middle of the picture.
MIDDLE = (3.0, 4.0)


def srt(path: Path, lines: Sequence[tuple[float, float]]) -> Path:
    cues = [
        f"{number}\n00:00:{start:06.3f} --> 00:00:{end:06.3f}\nLigne {number}\n"
        for number, (start, end) in enumerate(lines, 1)
    ]
    path.write_text("\n".join(cues).replace(".", ","), encoding="utf-8")
    return path


def late_film(out: Path, *, subtitles: Path | None = None) -> Path:
    """A video of ``PICTURE`` s that starts ``LEAD`` s after its sound, in the container that
    ``out`` names, with the track of ``subtitles`` copied into it."""
    assert FFMPEG is not None
    inputs = [
        "-itsoffset", str(LEAD), "-f", "lavfi", "-i",
        f"color=c=0x203040:size=1920x1080:rate=24000/1001:duration={PICTURE}",
        "-f", "lavfi", "-i", f"sine=frequency=440:sample_rate=48000:duration={LEAD + PICTURE}",
    ]  # fmt: skip
    maps = ["-map", "0:v", "-map", "1:a"]
    codecs = ["-c:v", "libx264", "-preset", "ultrafast", "-c:a", "ac3"]
    if out.suffix == ".vob":  # the coding of a DVD; the muxer would fill the lead with pictures
        codecs = ["-c:v", "mpeg2video", "-b:v", "4M", "-c:a", "ac3", "-fps_mode", "passthrough"]
    if subtitles is not None:
        inputs += ["-i", str(subtitles)]
        maps += ["-map", "2:s"]
        codecs += ["-c:s", "copy"]
    muxers = {".ts": ["-f", "mpegts"], ".vob": ["-f", "vob"]}  # DVB is no stream of an m2ts
    muxer = muxers.get(out.suffix, [])
    run(FFMPEG, "-hide_banner", "-v", "error", "-y", *inputs, *maps, *codecs, *muxer, str(out))
    return out


def screens_of(clip: Path, root: Path, name: str) -> list[tuple[float, float]]:
    """(start, end) of each screen of the first subtitle track of ``clip`` (s)."""
    found = kit.decode(streams_of(clip, root, name, [1])[1])
    times = [(pts / 90_000, len(pictures)) for pts, pictures, _ in found]
    return [
        (start, times[position + 1][0])
        for position, (start, objects) in enumerate(times)
        if objects
    ]


def enabled(tracks: list[SubtitleTrack]) -> None:
    for track in tracks:
        track.enabled = True


# an MKV written by ffmpeg states the time where its video ends as its length: nothing was cut there
@pytest.mark.parametrize("container", ["mp4", "ts", "mkv"])
def test_a_line_of_the_last_moments_is_on_the_disc(
    tmp_path: Path, qapp: QApplication, container: str
) -> None:
    """A SubRip file whose last line comes after the length of the picture, before its end."""
    film = late_film(tmp_path / f"film.{container}")
    lines = srt(tmp_path / "piste.srt", (MIDDLE, LAST))

    _, report, clip = compile_title(film, tmp_path, "disc", files=[lines], tweak=enabled)

    assert screens_of(clip, tmp_path, "disc") == [
        pytest.approx(MIDDLE, abs=0.05),
        pytest.approx(LAST, abs=0.05),
    ]
    said = " ".join(report.warnings)
    assert "gravé" not in said and "repoussé" not in said, said


def test_a_line_that_the_offset_pushes_past_the_picture_length_stays_and_says_nothing(
    tmp_path: Path, qapp: QApplication
) -> None:
    """A line at 5 s that a delay of 1.6 s brings to 6.6 s: in the video still."""
    film = late_film(tmp_path / "film.mkv")
    lines = srt(tmp_path / "piste.srt", ((5.0, 5.8),))

    def later(tracks: list[SubtitleTrack]) -> None:
        enabled(tracks)
        tracks[0].offset_ms = 1600

    _, report, clip = compile_title(film, tmp_path, "disc", files=[lines], tweak=later)

    assert screens_of(clip, tmp_path, "disc") == [pytest.approx((6.6, 7.4), abs=0.05)]
    said = " ".join(report.warnings)
    assert "gravé" not in said and "repoussé" not in said, said


def test_a_line_past_the_end_of_the_video_is_still_cut_there(
    tmp_path: Path, qapp: QApplication
) -> None:
    """The end of the video is at 8 s on the clock of the clip: a line at 8.2 s is not in it, and
    one that is still on there is cut at it."""
    film = late_film(tmp_path / "film.mkv")
    lines = srt(tmp_path / "piste.srt", ((7.5, 9.0), (8.2, 8.8)))

    _, _, clip = compile_title(film, tmp_path, "disc", files=[lines], tweak=enabled)

    assert screens_of(clip, tmp_path, "disc") == [pytest.approx((7.5, 8.0), abs=0.05)]


@pytest.mark.parametrize(("container", "kind"), [("ts", "dvb"), ("vob", "dvd")])
def test_a_picture_track_keeps_its_last_line(
    tmp_path: Path, qapp: QApplication, bitmap_stream, container: str, kind: str
) -> None:
    """The same for a DVB track of a recording and a DVD one."""
    cues = (
        (*MIDDLE, "Au milieu", (255, 255, 255)),
        (*LAST, "Le dernier", (255, 255, 255)),
    )
    subtitles = bitmap_stream(kind, "mkv", cues)
    film = late_film(tmp_path / f"film.{container}", subtitles=subtitles)

    _, report, clip = compile_title(film, tmp_path, "disc", tweak=enabled)

    assert screens_of(clip, tmp_path, "disc") == [
        pytest.approx(MIDDLE, abs=0.05),
        pytest.approx(LAST, abs=0.05),
    ]
    said = " ".join(report.warnings)
    assert "gravé" not in said and "repoussé" not in said, said


def copy(title: Title) -> None:
    title.encoding = EncodingMode.REMUX


def test_a_copy_says_the_lines_that_its_offset_takes_before_its_first_picture(
    tmp_path: Path, qapp: QApplication
) -> None:
    """A copy starts its playlist on its first picture, here at 2 s: a negative offset takes there
    a line that would show without it (1.5 and 3 to 3.5 s), the one that stays on at the first
    picture (6 to 7 s), and keeps a line that was over before it without a word (0.2 to 1 s)."""
    video = bluray_source(tmp_path / "video.mkv", frames=192)  # 8 s
    lines = srt(tmp_path / "piste.srt", ((0.2, 1.0), (1.5, 2.5), (3.0, 3.5), (5.5, 7.0)))
    film = tmp_path / "film.mkv"
    run(
        FFMPEG, "-hide_banner", "-v", "error", "-y", "-itsoffset", str(LEAD), "-i", str(video),
        "-f", "lavfi", "-i", f"sine=frequency=440:sample_rate=48000:duration={LEAD + 8}",
        "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "ac3", str(film),
    )  # fmt: skip

    def earlier(tracks: list[SubtitleTrack]) -> None:
        enabled(tracks)
        tracks[0].offset_ms = -1500

    _, report, clip = compile_title(
        film, tmp_path, "disc", files=[lines], tweak=earlier, tweak_title=copy
    )

    # shifted: (-1.3, -0.5) is out of any video (said by the pipeline), (0, 1) and (1.5, 2) are over
    # when the first picture comes, (4, 5.5) is not
    said = " ".join(report.warnings)
    assert "1 sous-titre repoussé hors de la vidéo par le décalage de -1500 ms" in said
    assert "2 écrans repoussés hors de la vidéo par le décalage de -1500 ms" in said
    screens = screens_of(clip, tmp_path, "disc")
    assert screens == [pytest.approx((4.0, 5.5), abs=0.1)]


def test_a_copy_says_nothing_of_a_line_that_stays_on_at_its_first_picture(
    tmp_path: Path, qapp: QApplication
) -> None:
    video = bluray_source(tmp_path / "video.mkv", frames=192)
    lines = srt(tmp_path / "piste.srt", ((3.0, 4.5), (5.5, 7.0)))
    film = tmp_path / "film.mkv"
    run(
        FFMPEG, "-hide_banner", "-v", "error", "-y", "-itsoffset", str(LEAD), "-i", str(video),
        "-f", "lavfi", "-i", f"sine=frequency=440:sample_rate=48000:duration={LEAD + 8}",
        "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "ac3", str(film),
    )  # fmt: skip

    def earlier(tracks: list[SubtitleTrack]) -> None:
        enabled(tracks)
        tracks[0].offset_ms = -1500

    _, report, clip = compile_title(
        film, tmp_path, "disc", files=[lines], tweak=earlier, tweak_title=copy
    )

    assert not any("décalage" in warning for warning in report.warnings)
    first = 2.0
    assert screens_of(clip, tmp_path, "disc") == [
        pytest.approx((first, 3.0), abs=0.1),
        pytest.approx((4.0, 5.5), abs=0.1),
    ]
