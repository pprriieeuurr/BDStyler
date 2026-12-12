"""``--cadence`` of the qualification tool: the discs at 25 and at 29.97 frames per second.

``tools/make_qualification_disc.py`` builds the disc at 23.976 frames per second. With
``--cadence 25`` or ``--cadence 29.97`` the whole disc runs at that rate (experimental, **not tried
on a player yet**: only 23.976 ever was) and two more titles play the same source, a progressive
1080 movie at **twice the rate of the disc** (50 or 59.94 pictures a second) in which a white bar
crosses a black lane at a steady speed, once for each way BDStyler has of putting such a source on
a disc at half its rate:

* "Cadence double : images supprimées": one picture in two is dropped (the default, whole pictures
  that the format declares as 1080i, as every 25 and 29.97 title of the disc is);
* "Cadence double : trames (1080i)": real fields are built from the pictures, the top one first
  (the choice "1080i natif" of the title), so that all the motion is kept.

The software judges read both clips back with three readers that share no code with the writing
(ffprobe, ``idet``, the SPS) and by the position of the bar in each field. The sheet adds
checklist K of ``docs/QUALIFICATION.md``. The project is ``bdstyler.core.qualification``'s;
the helpers shared with the main script are ``tools/qualification_support.py``'s.
"""

from __future__ import annotations

import argparse
import subprocess
from dataclasses import dataclass
from fractions import Fraction
from itertools import pairwise
from pathlib import Path

from qualification_support import (
    BAR_HEIGHT,
    BAR_SPEED,
    BAR_WIDTH,
    Check,
    idet,
    picture,
    run,
    sine,
    streams,
    tool,
)

from bdstyler.bdmv.video_copy import VideoCopyError, scan_video
from bdstyler.core import qualification as q
from bdstyler.diagnostics import bdparse
from bdstyler.models import FPS_25, FPS_29_97, FrameRate

#: Checklist of a disc made with ``--cadence``, after the others.
CADENCE_START, CADENCE_END = "<!-- cadence -->", "<!-- /cadence -->"
#: The clips of the disc: the movie, the bonus, then the two titles of the double rate.
DROPPED_CLIP, FIELDS_CLIP = "00003.m2ts", "00004.m2ts"
#: The lane the bar crosses, black so that the bar is told from the test pattern behind it (rows
#: of the frame), and the row where its position is read, in the middle of it.
LANE_TOP, LANE_HEIGHT, LANE_ROW = 480, 120, 540
#: A change of position of more than this many pixels is a move (the position is read to 2 px).
MOVED = 6
#: Between two fields a bar never goes back; a jump of more than this is it starting again.
WRAP = 400
#: Fields read in each clip: about four seconds, long enough to see the bar start again.
SECONDS_READ = 4


@dataclass(frozen=True)
class Cadence:
    """A disc at 25 or at 29.97 frames per second, and what its tests are made of."""

    name: str  # what ``--cadence`` takes
    rate: FrameRate
    text: str  # the rate of the disc as ffmpeg writes it
    double: str  # twice that rate
    code: int  # the frame rate code that the disc declares (BD-ROM: 3 is 25, 4 is 29.97)

    @property
    def label(self) -> str:
        return self.rate.label

    @property
    def double_label(self) -> str:
        return {"50": "50", "60000/1001": "59.94"}[self.double]


CADENCES = {
    "25": Cadence("25", FPS_25, "25", "50", 3),
    "29.97": Cadence("29.97", FPS_29_97, "30000/1001", "60000/1001", 4),
}
#: The video format of the whole disc, 1080i (BD-ROM: 4), at either rate.
VIDEO_FORMAT_1080I = 4


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--cadence",
        choices=sorted(CADENCES),
        help="a disc at 25 or 29.97 frames per second, with two titles made from a source at"
        " twice that rate: one picture in two dropped, or real 1080i fields (experimental, not"
        " tried on a player); not with --copy, --music, --interlaced or --fields",
    )


def selected(args: argparse.Namespace) -> Cadence | None:
    return CADENCES[args.cadence] if args.cadence else None


def refusal(args: argparse.Namespace) -> str | None:
    """Why ``--cadence`` and another option cannot be asked together, else ``None``."""
    cadence = selected(args)
    if cadence is None:
        return None
    for name in ("copy", "music", "interlaced", "fields"):
        if getattr(args, name):
            return (
                f"--cadence does not go with --{name}: the disc is at {cadence.label} frames per"
                " second with the six buttons of its last menu used, and this one must be tried"
                " alone."
            )
    return None


def durations(spec: q.QualificationSpec) -> dict[str, int]:
    """The length each of the two titles of the double rate must have, by clip name without its
    extension (libbluray lists them).
    """
    return {Path(clip).stem: spec.cadence_seconds for clip in (DROPPED_CLIP, FIELDS_CLIP)}


# --------------------------------------------------------------------------- #
# The source at twice the rate
# --------------------------------------------------------------------------- #
def double_picture(folder: Path, seconds: int, cadence: Cadence) -> str:
    """lavfi graph of the source: the test pattern, the title, the elapsed time, a black lane and
    a white bar that crosses the picture, all at twice the rate of the disc. The pictures are
    progressive: a bar moves 14.4 px between two of them at 50 a second.
    """
    base = picture(
        folder, "testsrc2", seconds, "TITRE 3 · CADENCE DOUBLE", (), "cadence", rate=cadence.double
    )
    lane = f"drawbox=x=0:y={LANE_TOP}:w=iw:h={LANE_HEIGHT}:color=black:t=fill"
    bar = f"color=c=white:size={BAR_WIDTH}x{BAR_HEIGHT}:rate={cadence.double}:duration={seconds}"
    across = f"mod(t*{BAR_SPEED},{1920 - BAR_WIDTH})"
    return (
        f"{base},{lane}[fond];{bar}[barre];[fond][barre]overlay=x='{across}':y=300,format=yuv420p"
    )


def make_source(folder: Path, spec: q.QualificationSpec, cadence: Cadence) -> Path:
    """The source at twice the rate, a movie of ``spec.cadence_seconds`` with an AC-3 tone, in a
    Matroska file like the others (where the picture times are rounded to the millisecond).
    """
    out = folder / "cadence.mkv"
    run(
        [
            tool("ffmpeg"), "-hide_banner", "-v", "error", "-y", "-f", "lavfi", "-i",
            double_picture(folder, spec.cadence_seconds, cadence),
            *sine(q.CADENCE_TONE, spec.cadence_seconds),
            "-map", "0:v", "-map", "1:a",
            "-c:v", "libx264", "-preset", "ultrafast", "-crf", "18", "-pix_fmt", "yuv420p",
            "-c:a", "ac3", "-b:a", "192k", "-ac", "2",
            "-metadata:s:a:0", "language=fre",
            "-metadata:s:a:0", f"title=Français 2.0 · {q.CADENCE_TONE} Hz",
            str(out),
        ],
        cwd=folder,
    )  # fmt: skip
    return out


# --------------------------------------------------------------------------- #
# Software checks
# --------------------------------------------------------------------------- #
def bar_positions(clip: Path, fields: int) -> list[float | None]:
    """Where the white bar is, in pixels of the frame, in each of the first ``fields`` fields of
    ``clip`` in time order (``None``: no bar in that field). A picture of whole pictures declared
    interlaced gives its one position twice. The place is the middle of the bright pixels of one
    row of the field, in the black lane, seen at half the width: 2 px is the finest it tells.
    """
    command = [
        tool("ffmpeg"), "-hide_banner", "-nostdin", "-v", "error", "-i", str(clip),
        "-map", "0:v:0", "-vf",
        f"separatefields,format=gray,crop=iw:1:0:{LANE_ROW // 2},scale=960:1:flags=area",
        "-frames:v", str(fields), "-fps_mode", "passthrough", "-f", "rawvideo", "-",
    ]  # fmt: skip
    raw = subprocess.run(command, capture_output=True, check=True, timeout=300).stdout
    found: list[float | None] = []
    for start in range(0, len(raw) // 960 * 960, 960):
        bright = [x for x, value in enumerate(raw[start : start + 960]) if value > 128]
        found.append(2 * sum(bright) / len(bright) if bright else None)
    return found


@dataclass(frozen=True)
class Motion:
    """How a bar moved from field to field. A step of its position is forward, still or back (a
    jump of more than ``WRAP`` px is the bar starting again: a forward step, counted apart).
    """

    forward: int  # steps forward of more than ``MOVED`` px
    still: int  # steps of at most ``MOVED`` px
    back: int  # steps backwards of more than ``MOVED`` px
    wraps: int  # times the bar started again
    pairs: bool  # still and forward steps alternate: each picture shows one position twice
    size: float  # the median step forward, px

    @property
    def steady(self) -> bool:
        """The bar moves forward at each field: never still, never back."""
        return self.forward > 0 and self.still == 0 and self.back == 0

    def __str__(self) -> str:
        return (
            f"{self.forward + self.wraps} steps forward (of {self.size:.0f} px),"
            f" {self.still} still, {self.back} back"
        )


def motion(positions: list[float | None]) -> Motion | None:
    """The motion of the bar, ``None`` if a field has no bar or there are too few to tell."""
    values = [p for p in positions if p is not None]
    if len(values) != len(positions) or len(values) < 4:
        return None
    steps = [b - a for a, b in pairwise(values)]
    wraps = sum(abs(s) > WRAP for s in steps)
    forward = sorted(s for s in steps if MOVED < s <= WRAP)
    kinds = [abs(s) > MOVED for s in steps]  # True: the picture changed, False: the same one
    return Motion(
        forward=len(forward),
        still=sum(abs(s) <= MOVED for s in steps),
        back=sum(-WRAP <= s < -MOVED for s in steps),
        wraps=wraps,
        pairs=all(a != b for a, b in pairwise(kinds))
        and not any(-WRAP <= s < -MOVED for s in steps),
        size=forward[len(forward) // 2] if forward else 0.0,
    )


def _rate_of(clip: Path) -> float | None:
    """The rate that ffprobe reads in the first video stream of ``clip``, pictures a second."""
    found = [s for s in streams(clip) if s.get("codec_name") == "h264"]
    try:
        return float(Fraction(str(found[0].get("r_frame_rate")))) if found else None
    except (ValueError, ZeroDivisionError):
        return None


def _is(rate: float | None, wanted: str) -> bool:
    """Whether ``rate`` is ``wanted`` ("25", "30000/1001") to within 0.01 picture a second, the
    way ``FrameRate.parse`` snaps a rate: a Matroska file rounds its picture times.
    """
    return rate is not None and abs(rate - float(Fraction(wanted))) < 0.01


def check_rates(cadence: Cadence, source: Path, stream_dir: Path) -> list[Check]:
    """The source runs at twice the rate of the disc, and every clip of the disc at its rate."""
    twice = _rate_of(source)
    checks = [
        Check(
            f"{source.name}: {cadence.double_label} pictures a second (ffprobe)",
            _is(twice, cadence.double),
            f"{twice:.3f}" if twice is not None else "no video",
        )
    ]
    for number in (1, 2, 3, 4):
        clip = stream_dir / f"{number:05d}.m2ts"
        rate = _rate_of(clip)
        checks.append(
            Check(
                f"{clip.name}: {cadence.label} pictures a second (ffprobe)",
                _is(rate, cadence.text),
                f"{rate:.3f}" if rate is not None else "no video",
            )
        )
    return checks


def check_declared(cadence: Cadence, disc: Path) -> Check:
    """The disc declares 1080i at its rate where a player reads it: ``AppInfoBDMV`` of
    ``index.bdmv`` and the video attributes of the CLPI of each of the four clips, read by the
    parsers of ``bdstyler.diagnostics`` (the format 4 and the rate code of the BD-ROM tables).
    """
    index = bdparse.parse_index((disc / "BDMV" / "index.bdmv").read_bytes())["app_info"]
    declared = [(index["video_format"], index["frame_rate"])]
    for number in (1, 2, 3, 4):
        data = (disc / "BDMV" / "CLIPINF" / f"{number:05d}.clpi").read_bytes()
        found = [
            s for s in bdparse.parse_clpi(data)["programs"][0]["streams"] if s["coding"] == "0x1B"
        ]
        attribute = int(found[0]["attr"][:2], 16) if found else 0
        declared.append((attribute >> 4, attribute & 15))
    wanted = (VIDEO_FORMAT_1080I, cadence.code)
    return Check(
        f"disc: 1080i at {cadence.label} declared (index.bdmv, CLPI of the four clips)",
        all(item == wanted for item in declared),
        ", ".join(f"{fmt}/{rate}" for fmt, rate in declared)
        + f" (format/rate, wanted {wanted[0]}/{wanted[1]})",
    )


def check_dropped(cadence: Cadence, clip: Path) -> list[Check]:
    """One picture in two dropped: whole pictures (ffprobe ``progressive``, ``idet``), each one
    showing the bar at one position, a new one at every second field.
    """
    tff, bff, whole = idet(clip)
    found = [s for s in streams(clip) if s.get("codec_name") == "h264"]
    order = str(found[0].get("field_order")) if found else "no video"
    seen = motion(bar_positions(clip, round(2 * float(Fraction(cadence.text)) * SECONDS_READ)))
    return [
        Check(
            f"{clip.name}: whole pictures, no fields (ffprobe field_order, idet)",
            order == "progressive" and whole > 4 * (tff + bff),
            f"{order}; {whole} whole, {tff} top field first, {bff} bottom field first",
        ),
        Check(
            f"{clip.name}: one picture in two dropped, {cadence.label} positions a second",
            seen is not None and seen.pairs and seen.back == 0,
            str(seen) if seen is not None else "no bar found in a field",
        ),
    ]


def check_built(cadence: Cadence, clip: Path) -> list[Check]:
    """Real 1080i from the pictures: ffprobe reads ``tt``, ``idet`` finds the top field first, the
    SPS says MBAFF, and the bar moves forward at every field, twice as often as in the other.
    """
    tff, bff, whole = idet(clip)
    found = [s for s in streams(clip) if s.get("codec_name") == "h264"]
    order = str(found[0].get("field_order")) if found else "no video"
    try:
        sps = scan_video(clip).sps
    except VideoCopyError:  # a clip that cannot be read
        sps = None
    coded = sps is not None and not sps.frame_mbs_only and sps.mb_adaptive_frame_field
    seen = motion(bar_positions(clip, round(2 * float(Fraction(cadence.text)) * SECONDS_READ)))
    return [
        Check(f"{clip.name}: 1080i, top field first (ffprobe field_order)", order == "tt", order),
        Check(
            f"{clip.name}: fields of different times, the top one first (idet)",
            tff > 4 * (whole + bff),
            f"{tff} top field first, {bff} bottom field first, {whole} whole",
        ),
        Check(
            f"{clip.name}: fields coded as MBAFF (SPS)",
            coded,
            "no SPS read"
            if sps is None
            else f"frame_mbs_only={sps.frame_mbs_only}, mbaff={sps.mb_adaptive_frame_field}",
        ),
        Check(
            f"{clip.name}: the bar moves at every field, never back"
            f" ({cadence.double_label} positions a second)",
            seen is not None and seen.steady,
            str(seen) if seen is not None else "no bar found in a field",
        ),
    ]


def checks(cadence: Cadence, source: Path, stream_dir: Path, disc: Path) -> list[Check]:
    """Every judge of the two titles of the double rate and of the rate of the disc."""
    return [
        *check_rates(cadence, source, stream_dir),
        check_declared(cadence, disc),
        *check_dropped(cadence, stream_dir / DROPPED_CLIP),
        *check_built(cadence, stream_dir / FIELDS_CLIP),
    ]


def banner(cadence: Cadence) -> list[str]:
    """What the test sheet says before the checks, for a disc made with ``--cadence``."""
    return [
        f"> **Disc at {cadence.label} frames per second, a source at {cadence.double_label}**"
        f" (`--cadence {cadence.name}`, experimental, not tried on a player yet): the three videos"
        f" run at {cadence.label} pictures a second, and two more titles play the same source at"
        f' {cadence.double_label}, "{q.CADENCE_DROPPED_NAME}" and "{q.CADENCE_FIELDS_NAME}"'
        ' (the last two buttons of the "Langues (essais)" menu) — checklist K at the end.',
        "",
    ]
