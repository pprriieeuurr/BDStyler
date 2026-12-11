"""What the integration tests of a 720 disc (EXPERIMENTAL, never tried on a player) share: a real
1280×720 source, a project file, ``bdstyler-cli`` run with Preferences of its own, and the video
format that a disc declares in each of its files, read by the independent judge
(:mod:`bdstyler.diagnostics.bdparse`) — ffmpeg and ffprobe must be in the PATH.
"""

from __future__ import annotations

import json
import shutil
import struct
import subprocess
from pathlib import Path
from typing import Any

from bdstyler import cli
from bdstyler.core.project_io import save_project
from bdstyler.core.settings import SettingsStore
from bdstyler.diagnostics import bdparse
from bdstyler.models import (
    Action,
    ActionKind,
    Button,
    FrameRate,
    Project,
    Rect,
    Title,
    VideoFormat,
)

#: What a 720 disc declares for each of its rates: the video format 5 (1280×720 progressive) and
#: the rate code (1: 23.976, 6: 50, 7: 59.94), which the attributes of a stream hold as one byte.
RATE_CODES = {"23.976": 1, "50": 6, "59.94": 7}


def source(folder: Path, *, rate: str = "50", seconds: int = 3, size: str = "1280x720") -> Path:
    """A real movie of ``seconds``, ``size`` at ``rate`` pictures a second ("50", "60000/1001"),
    with one sound track, coded by x264.
    """
    ffmpeg = shutil.which("ffmpeg")
    assert ffmpeg is not None
    path = folder / f"film-{rate.replace('/', '-')}.mkv"
    command = [
        ffmpeg, "-hide_banner", "-nostdin", "-v", "error", "-y",
        "-f", "lavfi", "-i", f"testsrc2=size={size}:rate={rate}:duration={seconds}",
        "-f", "lavfi", "-i", f"sine=frequency=440:sample_rate=48000:duration={seconds}",
        "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", str(path),
    ]  # fmt: skip
    subprocess.run(command, check=True, timeout=180)
    return path


def project_file(
    folder: Path,
    film: Path,
    *,
    rate: FrameRate,
    video_format: VideoFormat = VideoFormat.HD_1080,
    subtitles: Path | None = None,
) -> Path:
    """A project of one film and a menu that plays it, saved with ``rate`` and ``video_format``
    as its own (the menu is as large as that frame: what the window does when the format is
    chosen). With ``subtitles``, an SRT file that the disc carries as a track.
    """
    from bdstyler.core.tracks import subtitle_file_track
    from bdstyler.core.video_format import apply_video_format

    project = Project.new("Disque 720")
    title = Title(name="Film", source_path=film)
    project.add_title(title)
    if subtitles is not None:
        title.subtitle_tracks.append(subtitle_file_track(subtitles))
    apply_video_format(project, video_format)
    project.disc.frame_rate = rate
    width, height = video_format.size
    project.menus[0].elements.append(
        Button(
            id="play",
            label="Lire",
            rect=Rect(width // 8, height // 3, width // 4, height // 12),
            actions=[Action(kind=ActionKind.JUMP_TITLE, title_id=title.id)],
        )
    )
    path = folder / "disque.bdstyler"
    save_project(project, path)
    return path


def run(*args: str | Path) -> int:
    """``bdstyler-cli`` with Preferences of its own, in French; returns its return code."""
    store = SettingsStore(None, environ={})
    store.settings.language = "fr"
    return cli.main([str(arg) for arg in args], settings=store)


def inspected(
    disc: Path, capsys: Any, *args: str | Path, expect: int | None = None
) -> dict[str, Any]:
    """What ``inspect`` of ``disc`` (with ``args``) writes, as JSON; the status is ``expect`` if
    asked (0 without a problem, 1 with).
    """
    capsys.readouterr()
    status = run("inspect", disc, *args)
    if expect is not None:
        assert status == expect
    result: dict[str, Any] = json.loads(capsys.readouterr().out)
    return result


def read(disc: Path) -> dict[str, Any]:
    """The disc read back by the independent judge (everything that its files declare)."""
    return bdparse.read_disc(disc)


def codes(attributes: str) -> tuple[int, int]:
    """(video format, frame rate) of the attributes of a video stream, as hexadecimal text."""
    first = int(attributes[:2], 16)
    return first >> 4, first & 15


def declared(disc: Path) -> dict[str, Any]:
    """The video format and the frame rate that every file of ``disc`` declares: its index, each
    clip, each PlayList (the first byte of their video attributes, 0x56 for 720p50) and each menu.
    """
    found = read(disc)
    info = found["index"]["app_info"]
    clips = {
        name: {
            codes(stream["attr"])
            for program in clip["programs"]
            for stream in program["streams"]
            if stream["coding"] == "0x1B"
        }
        for name, clip in found["clips"].items()
    }
    playlists = {
        name: {
            codes(stream["attr"])
            for item in playlist["items"]
            for stream in item["streams"]
            if stream["kind"] == "video"
        }
        for name, playlist in found["playlists"].items()
    }
    menus = {
        name: (stream["ig"]["ics"]["width"], stream["ig"]["ics"]["height"],
               stream["ig"]["ics"]["frame_rate_code"])
        for name, stream in found["streams"].items()
        if stream.get("ig") and stream["ig"].get("ics")
    }  # fmt: skip
    return {
        "index": (info["video_format"], info["frame_rate"]),
        "clips": clips,
        "playlists": playlists,
        "menus": menus,
    }


def first_bytes(disc: Path) -> dict[str, int]:
    """The first byte of the video attributes of each clip information file and PlayList (the
    format in its high half, the rate in its low half).
    """
    found = read(disc)
    result = {}
    for name, clip in found["clips"].items():
        (stream,) = (s for p in clip["programs"] for s in p["streams"] if s["coding"] == "0x1B")
        result[f"{name}.clpi"] = int(stream["attr"][:2], 16)
    for name, playlist in found["playlists"].items():
        (stream,) = (
            s for item in playlist["items"] for s in item["streams"] if s["kind"] == "video"
        )
        result[f"{name}.mpls"] = int(stream["attr"][:2], 16)
    return result


def stream_values(clip: Path, *keys: str) -> dict[str, str]:
    """What ffprobe says of the first video stream of ``clip`` for ``keys`` (``width``,
    ``r_frame_rate``, ``level``, ``field_order``…).
    """
    ffprobe = shutil.which("ffprobe")
    assert ffprobe is not None
    command = [ffprobe, "-v", "error", "-select_streams", "v:0", "-print_format", "json"]
    done = subprocess.run(
        [*command, "-show_entries", f"stream={','.join(keys)}", str(clip)],
        capture_output=True,
        text=True,
        check=True,
        timeout=60,
    )
    stream = json.loads(done.stdout)["streams"][0]
    return {key: str(stream[key]) for key in keys}


def pgs_sizes(clip: Path, folder: Path) -> list[tuple[int, int]]:
    """The size of the picture that each composition of the first subtitle track of ``clip``
    declares (the track is taken out as a ``.sup`` file, ``folder`` holds it).
    """
    ffmpeg = shutil.which("ffmpeg")
    assert ffmpeg is not None
    sup = folder / "track.sup"
    command = [ffmpeg, "-hide_banner", "-nostdin", "-v", "error", "-y", "-i", str(clip)]
    subprocess.run(
        [*command, "-map", "0:s:0", "-c:s", "copy", "-f", "sup", str(sup)],
        check=True,
        capture_output=True,
        timeout=120,
    )
    data, offset, sizes = sup.read_bytes(), 0, []
    while offset < len(data):
        assert data[offset : offset + 2] == b"PG"
        kind = data[offset + 10]
        (size,) = struct.unpack_from(">H", data, offset + 11)
        if kind == 0x16:  # the presentation composition: the size of the picture comes first
            sizes.append(struct.unpack_from(">HH", data, offset + 13))
        offset += 13 + size
    return sizes
