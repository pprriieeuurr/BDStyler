"""``--video-format 720`` of the qualification tool: the disc at 1280 x 720, 50 pictures a second.

``tools/make_qualification_disc.py`` builds a 1080 disc at 23.976 frames per second. With
``--video-format 720`` the same disc, the same menus (converted as the editor converts them), the
same titles, tracks and subtitles, is a **720p disc at 50 pictures a second** (experimental,
**not tried on a player yet**: only 1080p 23.976 ever was). Its media are made at that size and
rate by the main script, with this module's help: the movie also carries a white bar that crosses
a black lane at a steady speed (480 px a second: 9.6 px between two pictures at 50 a second), the
test that every one of the 50 pictures a second is a new one.

The software judges read the written disc back with readers that share no code with the writing:
ffprobe (size, rate, scan), the SPS of the stream, the parsers of ``bdstyler.diagnostics`` for the
format that ``index.bdmv``, each clip information file, each PlayList and the IG stream of each
menu declare, the position of the bar in each picture, and the size of the picture of the
subtitles. The sheet adds checklist L of ``docs/QUALIFICATION.md``. The project is
``bdstyler.core.qualification``'s; the helpers shared with the main script are
``tools/qualification_support.py``'s.
"""

from __future__ import annotations

import argparse
import struct
import subprocess
import tempfile
from dataclasses import dataclass
from itertools import pairwise
from pathlib import Path
from statistics import median
from typing import Any

from qualification_support import Check, streams, tool

from bdstyler.bdmv.video_copy import VideoCopyError, scan_video
from bdstyler.core.pipeline import subtitle_style
from bdstyler.diagnostics import bdparse
from bdstyler.diagnostics.popup import MENU_CLIP
from bdstyler.models import DiscSettings, VideoFormat
from bdstyler.subtitles import SubtitleStyle

#: Checklist of a disc made with ``--video-format 720``, after the others.
START, END = "<!-- 720p -->", "<!-- /720p -->"
#: The frame of the disc and its rate, as ffmpeg writes them.
SIZE = VideoFormat.HD_720.size
RATE = "50"
#: What the disc declares: the video format 5 (1280 x 720 progressive) and the rate code 6 (50).
FORMAT_CODE, RATE_CODE = 5, 6
#: The black lane that the bar crosses (rows of the frame, below the text of the chapters), the
#: row where its position is read, the bar and its speed (px, px a second).
LANE_TOP, LANE_HEIGHT, LANE_ROW = 520, 80, 560
BAR_WIDTH, BAR_HEIGHT, BAR_TOP, SPEED = 108, 240, 440, 480
#: The step of the bar between two pictures, px; a position is read to 1 px, and the encoding
#: moves its edges by about as much, so a step may differ from it by this much.
STEP = SPEED / int(RATE)
TOLERANCE = 3.0
#: A step of at most this many pixels is no move; one back by more than ``WRAP`` is the bar
#: starting again at the left of the picture.
MOVED, WRAP = 4.0, 400.0
#: Pictures read in the movie: the first one, which ffmpeg's constant frame rate shows twice in
#: some clips, then three seconds, long enough to see the bar start again.
SKIPPED, PICTURES_READ = 1, 1 + 3 * int(RATE)
#: What the SPS of a clip of the disc says: High profile, level 4.1 (a ``--draft`` disc is not).
PROFILE, LEVEL = "High", 41


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--video-format",
        choices=["1080", "720"],
        default="1080",
        help="720: a 1280x720 disc at 50 pictures a second, the same movie, menus and subtitles"
        " (experimental, not tried on a player); not with --copy, --music, --interlaced,"
        " --fields or --cadence",
    )


def selected(args: argparse.Namespace) -> bool:
    return bool(args.video_format == "720")


def refusal(args: argparse.Namespace) -> str | None:
    """Why ``--video-format 720`` and another option cannot be asked together, else ``None``."""
    if not selected(args):
        return None
    for name in ("copy", "music", "interlaced", "fields", "cadence"):
        if getattr(args, name):
            return (
                f"--video-format 720 does not go with --{name}: the disc is at 50 pictures a"
                " second, and this one must be tried alone."
            )
    return None


def subtitle_style_720() -> SubtitleStyle:
    """The look of the subtitles that BDStyler draws for a 1280 x 720 disc."""
    return subtitle_style(DiscSettings(video_format=VideoFormat.HD_720))


# --------------------------------------------------------------------------- #
# The moving bar
# --------------------------------------------------------------------------- #
def moving(graph: str, seconds: int) -> str:
    """The lavfi graph ``graph`` (a test picture) with, in its lower part, a black lane and a
    white bar that crosses it from left to right at a steady speed, at every picture.
    """
    lane = f"drawbox=x=0:y={LANE_TOP}:w=iw:h={LANE_HEIGHT}:color=black:t=fill"
    bar = f"color=c=white:size={BAR_WIDTH}x{BAR_HEIGHT}:rate={RATE}:duration={seconds}"
    across = f"mod(t*{SPEED},{SIZE[0] - BAR_WIDTH})"
    return f"{graph},{lane}[fond];{bar}[barre];[fond][barre]overlay=x='{across}':y={BAR_TOP}"


def bar_positions(clip: Path, pictures: int = PICTURES_READ) -> list[float | None]:
    """Where the white bar is, in pixels of the frame, in each of the first ``pictures`` pictures
    of ``clip`` (``None``: no bar in that picture): the middle of the bright pixels of one row.
    """
    command = [
        tool("ffmpeg"), "-hide_banner", "-nostdin", "-v", "error", "-i", str(clip),
        "-map", "0:v:0", "-vf", f"format=gray,crop=iw:1:0:{LANE_ROW}",
        "-frames:v", str(pictures), "-fps_mode", "passthrough", "-f", "rawvideo", "-",
    ]  # fmt: skip
    raw = subprocess.run(command, capture_output=True, check=True, timeout=300).stdout
    width, found = SIZE[0], []
    for start in range(0, len(raw) // width * width, width):
        bright = [x for x, value in enumerate(raw[start : start + width]) if value > 128]
        found.append(sum(bright) / len(bright) if bright else None)
    return found


@dataclass(frozen=True)
class Pan:
    """How the bar moved from picture to picture."""

    steps: tuple[float, ...]  # the steps forward, px
    still: int  # steps of at most ``MOVED`` px: the picture is the one before
    back: int  # steps backwards, the bar starting again not counted
    wraps: int  # times the bar started again

    @property
    def size(self) -> float:
        return median(self.steps) if self.steps else 0.0

    @property
    def steady(self) -> bool:
        """A new position at every picture, always the same step forward, never back."""
        return (
            bool(self.steps)
            and self.still == 0
            and self.back == 0
            and all(abs(step - self.size) <= TOLERANCE for step in self.steps)
        )

    def __str__(self) -> str:
        return (
            f"{len(self.steps) + self.wraps} steps forward (of {self.size:.1f} px),"
            f" {self.still} still, {self.back} back"
        )


def pan(positions: list[float | None]) -> Pan | None:
    """The motion of the bar, ``None`` if a picture has no bar or there are too few to tell."""
    values = [p for p in positions if p is not None]
    if len(values) != len(positions) or len(values) < 4:
        return None
    steps = [b - a for a, b in pairwise(values)]
    return Pan(
        steps=tuple(s for s in steps if MOVED < s <= WRAP),
        still=sum(abs(s) <= MOVED for s in steps),
        back=sum(-WRAP <= s < -MOVED for s in steps),
        wraps=sum(s < -WRAP for s in steps),
    )


# --------------------------------------------------------------------------- #
# The software judges
# --------------------------------------------------------------------------- #
def check_picture(clip: Path) -> list[Check]:
    """ffprobe and the SPS agree: 1280 x 720 whole pictures, 50 a second, High 4.1."""
    found = [s for s in streams(clip) if s.get("codec_name") == "h264"]
    v = found[0] if found else {}
    try:
        sps = scan_video(clip).sps
    except VideoCopyError:  # a clip that cannot be read
        sps = None
    coded = (
        None
        if sps is None
        else (sps.width, sps.height, sps.frame_mbs_only, sps.level_idc, sps.profile)
    )
    return [
        Check(
            f"{clip.name}: 1280×720 at 50 pictures a second, progressive (ffprobe)",
            (v.get("width"), v.get("height"), v.get("r_frame_rate"), v.get("field_order"))
            == (*SIZE, f"{RATE}/1", "progressive"),
            f"{v.get('width')}×{v.get('height')} at {v.get('r_frame_rate')},"
            f" {v.get('field_order')}",
        ),
        Check(
            f"{clip.name}: SPS says 1280×720, whole pictures, High level 4.1",
            coded == (*SIZE, True, LEVEL, PROFILE),
            "no SPS read" if coded is None else ", ".join(map(str, coded)),
        ),
    ]


def check_motion(clip: Path) -> Check:
    """The 50 pictures a second are 50 different pictures: the bar moves by the same step at
    every one of them, never still (a 25 pictures a second movie shown twice would be) nor back.
    """
    seen = pan(bar_positions(clip)[SKIPPED:])
    return Check(
        f"{clip.name}: the bar moves {STEP:.1f} px at every picture, never back"
        f" ({RATE} positions a second)",
        seen is not None and seen.steady and abs(seen.size - STEP) <= TOLERANCE / 2,
        str(seen) if seen is not None else "no bar found in a picture",
    )


def _codes(attribute: str) -> tuple[int, int]:
    """(video format, rate code): the two halves of the first byte of a video attribute."""
    first = int(attribute[:2], 16)
    return first >> 4, first & 15


def declared(disc: Path) -> dict[str, Any]:
    """What each file of ``disc`` declares, read by the parsers of ``bdstyler.diagnostics``: the
    format and rate of the index, of the clips and of the PlayLists, the plane of each menu.
    """
    found = bdparse.read_disc(disc)
    info = found["index"]["app_info"]
    return {
        "index": {(info["video_format"], info["frame_rate"])},
        "clips": {
            _codes(stream["attr"])
            for clip in found["clips"].values()
            for program in clip["programs"]
            for stream in program["streams"]
            if stream["coding"] == "0x1B"
        },
        "playlists": {
            _codes(stream["attr"])
            for playlist in found["playlists"].values()
            for item in playlist["items"]
            for stream in item["streams"]
            if stream["kind"] == "video"
        },
        "menus": {
            (ig["ics"]["width"], ig["ics"]["height"], ig["ics"]["frame_rate_code"])
            for stream in found["streams"].values()
            if (ig := stream.get("ig")) and ig.get("ics")
        },
        "files": (len(found["clips"]), len(found["playlists"])),
    }


def check_declared(disc: Path) -> list[Check]:
    """The disc says 720p at 50 where a player reads it, and its menus are drawn on 1280 x 720."""
    read = declared(disc)
    wanted = {(FORMAT_CODE, RATE_CODE)}
    clips, playlists = read["files"]
    return [
        Check(
            f"disc: 720p at 50 declared (index.bdmv, {clips} CLPI, {playlists} PlayLists)",
            all(read[name] == wanted for name in ("index", "clips", "playlists")),
            ", ".join(f"{name} {sorted(read[name])}" for name in ("index", "clips", "playlists"))
            + f" (format, rate; wanted {FORMAT_CODE}, {RATE_CODE})",
        ),
        Check(
            "menus: IG plane 1280×720 at 50 (ICS of each menu)",
            bool(read["menus"]) and read["menus"] == {(*SIZE, RATE_CODE)},
            f"{sorted(read['menus'])} (width, height, rate code)",
        ),
    ]


def composition_sizes(data: bytes) -> list[tuple[int, int]]:
    """The size of the picture that each presentation composition of a ``.sup`` stream declares
    (the segments are read one after the other, each 13 bytes of header then its length).
    """
    offset, sizes = 0, []
    while offset + 13 <= len(data) and data[offset : offset + 2] == b"PG":
        (length,) = struct.unpack_from(">H", data, offset + 11)
        if data[offset + 10] == 0x16:  # a presentation composition: the size of the picture first
            sizes.append(struct.unpack_from(">HH", data, offset + 13))
        offset += 13 + length
    return sizes


def pgs_sizes(clip: Path, track: int = 0) -> list[tuple[int, int]]:
    """The size of the picture of each composition of subtitle track ``track`` of ``clip`` (the
    track is taken out as a ``.sup`` file).
    """
    with tempfile.TemporaryDirectory() as folder:
        sup = Path(folder) / "piste.sup"
        command = [tool("ffmpeg"), "-hide_banner", "-nostdin", "-v", "error", "-y", "-i", str(clip)]
        subprocess.run(
            [*command, "-map", f"0:s:{track}", "-c:s", "copy", "-f", "sup", str(sup)],
            capture_output=True, check=True, timeout=300,
        )  # fmt: skip
        return composition_sizes(sup.read_bytes())


def check_subtitles(film: Path) -> Check:
    """The subtitles that BDStyler draws are compositions of 1280 x 720, like the picture."""
    sizes = pgs_sizes(film)
    return Check(
        f"{film.name}: the compositions of the French subtitles are 1280×720 (PGS)",
        bool(sizes) and set(sizes) == {SIZE},
        f"{len(sizes)} compositions, sizes {sorted(set(sizes))}",
    )


def has_picture(clip: Path) -> bool:
    """Whether ``clip`` is one with a video, as its clip information says: that of a pop-up menu
    (``--popup``) holds nothing but the menu, whose plane :func:`check_declared` reads.
    """
    information = clip.parent.parent / "CLIPINF" / f"{clip.stem}.clpi"
    info = bdparse.parse_clpi(information.read_bytes())
    return bool(info["clip_info"]["application_type"] != MENU_CLIP)


def checks(disc: Path) -> list[Check]:
    """Every judge of the 720p disc: its clips, the bar of the movie, what its files declare."""
    stream_dir = disc / "BDMV" / "STREAM"
    found: list[Check] = []
    for clip in sorted(stream_dir.glob("*.m2ts")):  # the movie, the bonus, the three menus
        if has_picture(clip):
            found += check_picture(clip)
    film = stream_dir / "00001.m2ts"
    return [*found, check_motion(film), check_subtitles(film), *check_declared(disc)]


def banner() -> list[str]:
    """What the test sheet says before the checks, for a disc made with ``--video-format 720``."""
    return [
        "> **720p disc** (`--video-format 720`, experimental, not tried on a player yet): the"
        " disc, its menus, its movie, its bonus and its subtitles are 1280×720 at 50 pictures a"
        " second, a white bar crosses the movie at a steady speed — checklist L at the end.",
        "",
    ]
