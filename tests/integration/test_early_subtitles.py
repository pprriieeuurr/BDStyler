"""A transport stream, or a Matroska file, whose PGS tracks start before its picture and its
sound, or after them: the subtitles of the disc fall on the pictures that they were on (real
ffmpeg, x264 and ``bdmvkit``). ffmpeg counts the times of an extraction from the earliest stream
that it reads, before the start of the file or not according to its version (up to 7.1 it does,
9 does not), and its ``.sup`` muxer would move each file on its own.
"""

from __future__ import annotations

import json
import struct
from collections.abc import Callable, Sequence
from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication

from bdstyler.bdmv.pgs import Display, write_pgs
from bdstyler.diagnostics.bdparse import parse_mpls, pts_value
from bdstyler.models import EncodingMode, Title

from .copy_support import bluray_source
from .subtitle_disc_support import bar, compile_title, streams_of
from .subtitle_support import FFMPEG, FFPROBE, run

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
    other_sound: float | None = None,
) -> Path:
    """A video whose picture and sound start at ``picture``, with a PGS track for each
    ``(start, sup)``: the file given to ffmpeg, its first packet placed at ``start``; with
    ``other_sound``, a second sound of 2 s that starts there."""
    assert FFMPEG is not None
    film = root / f"film.{container}"
    inputs = [
        "-itsoffset", str(picture), "-f", "lavfi", "-i",
        f"color=c=0x203040:size=1920x1080:rate=24000/1001:duration={SECONDS}",
        "-itsoffset", str(picture), "-f", "lavfi", "-i",
        f"sine=frequency=440:sample_rate=48000:duration={SECONDS}",
    ]  # fmt: skip
    maps = ["-map", "0:v", "-map", "1:a"]
    if other_sound is not None:
        inputs += [
            "-itsoffset", str(other_sound), "-f", "lavfi", "-i",
            "sine=frequency=660:sample_rate=48000:duration=2",
        ]  # fmt: skip
        maps += ["-map", "2:a"]
    first_track = 2 if other_sound is None else 3
    for number, (start, sup) in enumerate(tracks, first_track):
        inputs += ["-itsoffset", str(start), "-i", str(sup)]
        maps += ["-map", f"{number}:s"]
    run(
        FFMPEG, "-hide_banner", "-v", "error", "-y", *inputs, *maps,
        "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "ac3", "-c:s", "copy",
        *(("-f", "mpegts", "-mpegts_m2ts_mode", "1") if container == "ts" else ()), str(film),
    )  # fmt: skip
    return film


def screens_on_the_disc(
    film: Path, root: Path, count: int, tweak_title: Callable[[Title], None] | None = None
) -> list[list[float]]:
    """When the screens of each track of the disc made from ``film`` show (s)."""

    def keep(tracks) -> None:
        for track in tracks:
            track.enabled = True

    _, _, clip = compile_title(film, root, "disc", tweak=keep, tweak_title=tweak_title)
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


def test_a_screen_on_at_the_first_picture_is_shown_from_it(
    tmp_path: Path, qapp: QApplication
) -> None:
    """A screen that starts 1 s before the picture and stays 6 s, and one at 6 s of the video."""
    sup = tmp_path / "piste.sup"
    write_pgs(sup, [Display(1.0, 7.0, bar()), Display(8.0, 9.0, bar())])
    without_opening(sup)
    film = film_with(tmp_path, [(PICTURE - 1.0, sup)])

    (screens,) = screens_on_the_disc(film, tmp_path, 1)
    assert screens == pytest.approx([0.0, 6.0], abs=0.01)


def cut_between_key_pictures(whole: Path, out: Path) -> None:
    """``whole`` from the third picture after its second key one on: the stream then starts with
    pictures that nothing decodes, as a recording cut anywhere does."""
    assert FFPROBE is not None
    answer = run(
        FFPROBE, "-v", "error", "-select_streams", "v:0", "-show_entries", "packet=pos,flags",
        "-of", "json", str(whole),
    )  # fmt: skip
    packets = json.loads(answer.stdout)["packets"]
    keys = [number for number, packet in enumerate(packets) if "K" in packet["flags"]]
    at = int(packets[keys[1] + 2]["pos"]) // 192 * 192
    out.write_bytes(whole.read_bytes()[at:])


def subtitle_segments(clip: Path) -> list[tuple[int, int, int]]:
    """(PTS, type, number of composed objects) of each segment of the first subtitle stream of
    ``clip``, one a packet; the number is 0 but for a composition."""
    data, found = clip.read_bytes(), []
    for start in range(4, len(data), 192):
        packet = data[start : start + 188]
        if not packet[1] & 0x40 or (packet[1] & 0x1F) << 8 | packet[2] != 0x1200:
            continue
        head = 5 + packet[4] if packet[3] & 0x20 else 4
        segment = packet[head + 9 + packet[head + 8] :]
        objects = segment[3 + 10] if segment[0] == 0x16 else 0
        found.append((pts_value(packet[head + 9 : head + 14]), segment[0], objects))
    return found


@pytest.mark.parametrize(
    ("track", "cut", "screens"),
    [
        ("pgs", False, ((0.2, 6.0), (7.0, 8.0))),  # the sound leads by half a second
        ("pgs", True, ((1.7, 6.0), (7.0, 8.0))),  # and the stream starts between two key pictures
        ("text", False, ((0.2, 6.0), (7.0, 8.0))),  # a track that BDStyler draws
    ],
    ids=["sound ahead", "cut between key pictures", "text track"],
)
def test_a_copied_video_times_no_subtitle_before_its_first_picture(
    tmp_path: Path,
    qapp: QApplication,
    track: str,
    cut: bool,
    screens: tuple[tuple[float, float], ...],
) -> None:
    """A copy starts its playlist on its first picture, which comes after the start of its clip:
    a player drops what is timed before it, so the screen on then is shown from it."""
    video = bluray_source(tmp_path / "video.mkv", frames=240)
    if track == "pgs":
        subtitles = tmp_path / "piste.sup"
        write_pgs(subtitles, [Display(start, end, bar()) for start, end in screens])
        muxed = ["-c:s", "copy", "-f", "mpegts", "-mpegts_m2ts_mode", "1"]
        suffix = ".ts"
    else:
        subtitles = tmp_path / "piste.srt"
        lines = [
            f"{number}\n00:00:{start:06.3f} --> 00:00:{end:06.3f}\nLigne {number}\n"
            for number, (start, end) in enumerate(screens, 1)
        ]
        subtitles.write_text("\n".join(lines).replace(".", ","), encoding="utf-8")
        muxed, suffix = ["-c:s", "srt"], ".mkv"
    whole = tmp_path / f"entier{suffix}"
    run(
        FFMPEG, "-hide_banner", "-v", "error", "-y", "-itsoffset", "0.5", "-i", str(video),
        "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=11",
        "-i", str(subtitles), "-map", "0:v", "-map", "1:a", "-map", "2:s", "-c:v", "copy",
        "-c:a", "ac3", *muxed, str(whole),
    )  # fmt: skip
    film = tmp_path / f"film{suffix}"
    if cut:
        cut_between_key_pictures(whole, film)
    else:
        film.write_bytes(whole.read_bytes())

    def copy(title: Title) -> None:
        title.encoding = EncodingMode.REMUX

    def keep(tracks) -> None:
        for track in tracks:
            track.enabled = True

    _, report, clip = compile_title(film, tmp_path, "disc", tweak=keep, tweak_title=copy)
    assert not any("copie de la vidéo refusée" in warning for warning in report.warnings)
    (playlist,) = (tmp_path / "disc" / "BDMV" / "PLAYLIST").glob("00001.mpls")
    first = parse_mpls(playlist.read_bytes())["items"][0]["in_time"] * 2

    segments = subtitle_segments(clip)
    after = segments[3:]  # after the empty composition that opens the stream, its window and end
    assert min(pts for pts, _, _ in after) >= first
    shown = [pts for pts, kind, objects in after if kind == 0x16 and objects]
    cleared = [pts for pts, kind, objects in after if kind == 0x16 and not objects]
    assert 0 <= shown[0] - first <= 2
    assert shown[1] - cleared[0] == pytest.approx(90_000, abs=2)  # from 6 to 7 s of the file


def test_a_sound_not_taken_before_the_track_does_not_lose_it(
    tmp_path: Path, qapp: QApplication
) -> None:
    """A sound left out starts the file at 8 s, the track at 9 s, the picture at 20 s: the
    screen at 9 s is over before the video, those after it keep their times."""
    sup = tmp_path / "piste.sup"
    write_pgs(
        sup, [Display(1.0, 2.0, bar()), Display(13.0, 14.0, bar()), Display(16.0, 17.0, bar())]
    )
    without_opening(sup)
    film = film_with(tmp_path, [(9.0, sup)], picture=20.0, other_sound=8.0)

    def leave_the_other_sound(title: Title) -> None:
        assert len(title.audio_tracks) == 2
        title.audio_tracks[1].enabled = False

    (screens,) = screens_on_the_disc(film, tmp_path, 1, tweak_title=leave_the_other_sound)
    assert screens == pytest.approx([1.0, 4.0], abs=0.01)
