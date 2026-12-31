"""``--copy [FORMAT]`` of the qualification tool: the bonus copied without re-encoding, per format.

``tools/make_qualification_disc.py --copy`` makes a disc whose bonus video is **copied** onto the
disc as it is (``EncodingMode.REMUX``, experimental). Until 1.3.0 that bonus was one format, 1080p
at 23.976, the only one that a player has played (``docs/QUALIFICATION.md``, G1 to G3). With
``--copy FORMAT`` the bonus, and the disc with it, is another format that the copy accepts since
1.3.0 (a row of ``bdstyler.bdmv.copy_rules``: ``bdstyler.core.qualification_copy`` lists them):
``1440x1080p23.976`` (anamorphic: pixels 4:3, a 16:9 picture), ``1080i25`` and ``1080i29.97`` (a
real interlaced video, its fields coded as MBAFF), ``720p23.976``, ``720p50`` and ``720p59.94``
(a 720p disc). **None of them was tried on a player**: the sheet of each says so, and every
format but the first is tried on a disc of its own.

The bonus is made the way the format wants it (this module's ``bonus_graph`` and ``bonus_video``;
bdmvkit's own Blu-ray settings for its rate, the fields of an interlaced one coded as x264 codes
real fields, the picture of the anamorphic one squeezed to 1440 pixels and flagged 4:3) and the
software judges read the written disc back with readers that share no code with the writing:
ffprobe (size, rate, shape of the pixels, scan), the SPS of the clip, the md5 of every decoded
picture of the clip against the md5 of the source's (a video that was encoded again does not have
them), and the parsers of ``bdstyler.diagnostics`` for the format and rate that ``index.bdmv``,
each clip information file and each PlayList declare. The sheet adds checklist G of
``docs/QUALIFICATION.md``, with the rows of the format. The project is
``bdstyler.core.qualification``'s; the helpers shared with the main script are
``tools/qualification_support.py``'s.
"""

from __future__ import annotations

import argparse
import importlib
import json
import re
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path
from typing import Any

from qualification_720 import declared
from qualification_support import BAR_SPEED, BAR_WIDTH, Check, picture, run, tool

from bdstyler.bdmv import disc_720
from bdstyler.bdmv.copy_rules import describe
from bdstyler.bdmv.h264 import Sps
from bdstyler.bdmv.plan import DiscPlan
from bdstyler.bdmv.video_copy import VideoCopyError, copy_problems, scan_video
from bdstyler.core import qualification as q
from bdstyler.core.qualification_copy import DEFAULT, KEYS, CopyVariant, variant
from bdstyler.i18n import tr
from bdstyler.models import VideoFormat

#: Checklist of a disc whose bonus is copied, after the grid.
START, END = "<!-- copie -->", "<!-- /copie -->"
#: What a disc of each format declares where a player reads it, in the index, the clip information
#: files and the PlayLists: the video format (BD-ROM: 6 is 1080p, 4 is 1080i, 5 is 720p) and the
#: rate code (1 is 23.976, 3 is 25, 4 is 29.97, 6 is 50, 7 is 59.94). Written out here, not read
#: from ``bdmvkit`` or from the writer, which a wrong table of theirs would fool; the anamorphic
#: picture is declared 1080 (the pixels are 4:3, the declared frame is the disc's).
DECLARED = {
    "1080p23.976": (6, 1),
    "1440x1080p23.976": (6, 1),
    "1080i25": (4, 3),
    "1080i29.97": (4, 4),
    "720p23.976": (5, 1),
    "720p50": (5, 6),
    "720p59.94": (5, 7),
}
#: The bar that crosses the picture of an interlaced bonus, below the text of its chapters, at the
#: speed of the bars of the other discs (``qualification_support``): it moves at every field, so
#: the order of the fields is seen on a player (a bar that shakes back and forth is the wrong one).
BAR_HEIGHT, BAR_TOP = 200, 780
#: What ffprobe calls ``field_order`` in a bonus whose fields are woven the top one first, and in a
#: whole-picture one.
INTERLACED_ORDER, PROGRESSIVE_ORDER = "tt", "progressive"
#: What the settings of bdmvkit declare at 25 and 29.97 (whole pictures flagged interlaced), and
#: what an interlaced bonus has in their place: real fields, the top one first
#: (``bdmv/video_chain.py`` does the same for the title that keeps its fields).
_FAKE_INTERLACED = ":fake-interlaced=1:pic-struct=1"
_FIELDS = ":tff=1:pic-struct=1"
#: A row of checklist G, and the format that it is the row of.
_ROW = re.compile(r"^\| G\d+ \|")
_TAG = re.compile(r"`--copy ([^`\s]+)`")


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--copy",
        nargs="?",
        const=DEFAULT,
        choices=KEYS,
        metavar="FORMAT",
        help="the bonus copied without re-encoding (experimental); FORMAT, one of"
        f" {', '.join(KEYS)} (default {DEFAULT}, the only one that a player has played): the"
        " format of the bonus, and of the disc; a format other than the default is not tried on a"
        " player, and the disc is tried alone (not with --music, --interlaced, --fields,"
        " --cadence, --keep-audio, --loudness or --video-format)",
    )


def selected(args: argparse.Namespace) -> CopyVariant | None:
    return variant(args.copy) if args.copy else None


def refusal(args: argparse.Namespace) -> str | None:
    """Why ``--copy FORMAT`` and another option cannot be asked together, else ``None``. The
    default format goes, as it always has, with ``--music`` and ``--interlaced``, and the options
    that cannot go with a copy say so by themselves.
    """
    found = selected(args)
    if found is None or found.key == DEFAULT:
        return None
    asked = [
        f"--{name}"
        for name in ("music", "interlaced", "fields", "keep-audio", "loudness")
        if getattr(args, name.replace("-", "_"))
    ]
    if args.cadence:
        asked.append("--cadence")
    if args.video_format != "1080":
        asked.append(f"--video-format {args.video_format}")
    if asked:
        return (
            f"--copy {found.key} does not go with {asked[0]}: the disc is {found.key} from end"
            " to end, and this one must be tried alone."
        )
    return None


def description(found: CopyVariant) -> str:
    """The format of ``found`` in words: ``1440×1080 progressive (pixels 4:3) at 23.976 pictures
    a second``.
    """
    width, height = found.size
    shape = "interlaced" if found.interlaced else "progressive"
    pixels = (
        "" if found.rule.square_pixels else f" (pixels {found.rule.sar[0]}:{found.rule.sar[1]})"
    )
    return f"{width}×{height} {shape}{pixels} at {found.rate.label} pictures a second"


# --------------------------------------------------------------------------- #
# The media
# --------------------------------------------------------------------------- #
def bonus_graph(folder: Path, spec: q.QualificationSpec, found: CopyVariant) -> str:
    """lavfi graph of the bonus of ``found``: the test picture of the bonus (bars, title, current
    chapter, elapsed time) at the frame of the disc and its rate. An interlaced bonus is drawn at
    twice the rate, with a white bar that moves at every one of those instants, then woven two by
    two into pictures of two fields, the top one first.
    """
    heading, chapters = "TITRE 2 · BONUS", spec.bonus_chapters
    if not found.interlaced:
        return picture(
            folder, "smptehdbars", spec.bonus_seconds, heading, chapters, "bonus",
            found.rate_text, found.frame,
        )  # fmt: skip
    fields = found.field_rate_text
    base = picture(folder, "smptehdbars", spec.bonus_seconds, heading, chapters, "bonus", fields)
    bar = f"color=c=white:size={BAR_WIDTH}x{BAR_HEIGHT}:rate={fields}:duration={spec.bonus_seconds}"
    across = f"mod(t*{BAR_SPEED},{found.frame[0] - BAR_WIDTH})"
    return (
        f"{base}[fond];{bar}[barre];[fond][barre]overlay=x='{across}':y={BAR_TOP},"
        f"interlace=scan=tff,format=yuv420p"
    )


def bonus_video(found: CopyVariant, keys: list[int]) -> list[str]:
    """The video options of the encoding of the bonus of ``found``: its picture fitted to the
    frame, and the x264 settings of the Blu-ray format of its rate as bdmvkit (or, for a 720p
    disc, ``bdstyler.bdmv.disc_720``) writes them, a key picture at each of ``keys`` (the
    chapters, in seconds).
    """
    rate = (found.rate.numerator, found.rate.denominator)
    formats = importlib.import_module("bdmvkit.formats")
    if found.video_format is VideoFormat.HD_720:
        fit = disc_720.fit_filter(formats, rate)
        video = disc_720.video_args(formats, rate, formats.MAX_VIDEO_BPS, False, keys)
    else:
        encode = importlib.import_module("bdmvkit.encode")
        fit = encode.fit_filter(rate)
        video = encode.video_args(rate, keys=keys)
    if not found.rule.square_pixels:  # the picture of the disc squeezed, its pixels flagged
        width, height = found.size
        sar = f"{found.rule.sar[0]}/{found.rule.sar[1]}"
        fit = f"scale={width}:{height}:flags=lanczos,setsar={sar},fps={rate[0]}/{rate[1]}"
    if found.interlaced:
        at = video.index("-x264-params") + 1
        video[at] = video[at].replace(_FAKE_INTERLACED, _FIELDS)
        video += ["-flags", "+ildct+ilme"]
    return ["-vf", fit, *video]


# --------------------------------------------------------------------------- #
# What the judges read
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class Seen:
    """What ffprobe says of the video of a clip."""

    codec: str
    size: tuple[int, int]
    rate: Fraction | None
    pixels: Fraction | None  # sample aspect ratio, ``None``: none given
    order: str  # ``field_order``

    @property
    def text(self) -> str:
        width, height = self.size
        pixels = (
            "none" if self.pixels is None else f"{self.pixels.numerator}:{self.pixels.denominator}"
        )
        rate = "no rate" if self.rate is None else f"{self.rate.numerator}/{self.rate.denominator}"
        return f"{self.codec} {width}×{height} at {rate}, pixels {pixels}, {self.order}"


def _fraction(text: object, separator: str) -> Fraction | None:
    """A ratio as ffprobe writes it (``24000/1001``, ``4:3``); ``None``: none, or ``0/1``."""
    try:
        found = Fraction(str(text).replace(separator, "/"))
    except (ValueError, ZeroDivisionError):
        return None
    return found if found > 0 else None


def read_picture(clip: Path) -> Seen | None:
    """ffprobe's description of the video of ``clip``; ``None``: it has none."""
    output = run(
        [
            tool("ffprobe"), "-v", "error", "-select_streams", "v:0", "-show_entries",
            "stream=codec_name,width,height,r_frame_rate,sample_aspect_ratio,field_order",
            "-of", "json", str(clip),
        ]
    )  # fmt: skip
    found: list[dict[str, Any]] = json.loads(output).get("streams", [])
    if not found:
        return None
    v = found[0]
    return Seen(
        codec=str(v.get("codec_name")),
        size=(int(v.get("width") or 0), int(v.get("height") or 0)),
        rate=_fraction(v.get("r_frame_rate"), "/"),
        pixels=_fraction(v.get("sample_aspect_ratio"), ":"),
        order=str(v.get("field_order")),
    )


def framemd5(path: Path) -> list[str]:
    """The md5 of each picture of the first video stream of ``path`` once decoded, in order (the
    clock is left out: a clip does not start where its source does). Two files whose pictures are
    the same list are one video; a video that was encoded again is not.
    """
    output = run(
        [
            tool("ffmpeg"), "-hide_banner", "-nostdin", "-v", "error", "-i", str(path),
            "-map", "0:v:0", "-f", "framemd5", "-",
        ]
    )  # fmt: skip
    return [
        line.rsplit(",", 1)[-1].strip()
        for line in output.splitlines()
        if line and not line.startswith("#")
    ]


# --------------------------------------------------------------------------- #
# The software judges
# --------------------------------------------------------------------------- #
def check_seen(found: CopyVariant, clip: Path, seen: Seen | None) -> Check:
    """ffprobe says the clip is the format of ``found``: H.264 of its size, rate and pixels, whole
    pictures or fields (``tt``: the top one first).
    """
    rule = found.rule
    name = f"{clip.name}: bonus is {found.key} ({description(found)}) as ffprobe reads it"
    if seen is None:
        return Check(name, False, "no video")
    order = INTERLACED_ORDER if found.interlaced else PROGRESSIVE_ORDER
    ok = (
        seen.codec == "h264"
        and seen.size == found.size
        and seen.rate == Fraction(found.rate.numerator, found.rate.denominator)
        and seen.pixels == Fraction(*rule.sar)
        and seen.order == order
    )
    return Check(name, ok, seen.text)


def check_sps(found: CopyVariant, clip: Path, sps: Sps | None) -> Check:
    """The SPS of the clip says it too: the size, the pixels, the rate, whole frames only or
    interlaced coding with the fields announced picture by picture.
    """
    rule = found.rule
    name = f"{clip.name}: SPS of the bonus is that of {found.key}"
    if sps is None:
        return Check(name, False, "no SPS read")
    rate = Fraction(found.rate.numerator, found.rate.denominator)
    ok = (
        (sps.width, sps.height) == found.size
        and (sps.sar or (1, 1)) == rule.sar
        and sps.frame_rate == rate
        and sps.frame_mbs_only is not found.interlaced
        and sps.pic_struct_present is found.interlaced
    )
    detail = (
        f"{sps.width}×{sps.height}, pixels {sps.sar}, frame rate {sps.frame_rate},"
        f" frame_mbs_only={sps.frame_mbs_only}, mbaff={sps.mb_adaptive_frame_field},"
        f" pic_struct={sps.pic_struct_present}"
    )
    return Check(name, ok, detail)


def check_same_pictures(clip: Path, source: list[str], written: list[str]) -> Check:
    """Every decoded picture of the clip is the one of the source, in order: the video was copied
    onto the disc, not encoded again.
    """
    name = f"{clip.name}: bonus pictures are those of its source (copied bit for bit, framemd5)"
    if not source or source != written:
        first = next(
            (k for k, pair in enumerate(zip(source, written, strict=False)) if pair[0] != pair[1]),
            None,
        )
        where = "" if first is None else f", the first difference at picture {first + 1}"
        return Check(
            name, False, f"{len(source)} pictures in the source, {len(written)} in the clip{where}"
        )
    return Check(name, True, f"{len(source)} pictures, all the same")


def check_declared(found: CopyVariant, read: dict[str, Any]) -> list[Check]:
    """The disc says what it is where a player reads it: the format and the rate of ``found`` in
    ``index.bdmv``, each clip information file and each PlayList, and the plane and the rate of
    each menu. ``read`` is what :func:`qualification_720.declared` gives.
    """
    wanted = DECLARED[found.key]
    clips, playlists = read["files"]
    names = ("index", "clips", "playlists")
    size = found.frame
    return [
        Check(
            f"disc: {found.key} declared (index.bdmv, {clips} CLPI, {playlists} PlayLists)",
            all(read[name] == {wanted} for name in names),
            ", ".join(f"{name} {sorted(read[name])}" for name in names)
            + f" (format, rate; wanted {wanted[0]}, {wanted[1]})",
        ),
        Check(
            f"menus: IG plane {size[0]}×{size[1]} at rate code {wanted[1]} (ICS of each menu)",
            bool(read["menus"]) and read["menus"] == {(*size, wanted[1])},
            f"{sorted(read['menus'])} (width, height, rate code)",
        ),
    ]


def check_plan_and_steps(
    found: CopyVariant, plan: DiscPlan, steps: list[str], problems: list[str], seen: str
) -> list[Check]:
    """The plan asks for the copy and says in which format, the writing copies (it re-encodes a
    copy that its examination refuses: the steps it announced tell), and the clip is judged picture
    by picture as a copy is (``bdmv/video_copy.py``, the table of the format).
    """
    bonus = plan.titles[1]
    names = {"number": bonus.number, "count": len(plan.titles), "name": bonus.name}
    copied = tr("Copie de la vidéo du film {number}/{count} : {name}").format(**names) in steps
    encoded = tr("Encodage du film {number}/{count} : {name}").format(**names) in steps
    said = [
        w for w in plan.warnings if w.code == "title.video_copied" and w.title_id == bonus.source_id
    ]
    return [
        Check(
            "bonus: copy of its video accepted by the plan",
            bonus.copy_video and len(said) == 1 and describe(found.rule) in said[0].message,
            f"copy, announced as {description(found)}"
            if bonus.copy_video and said
            else "refused: see the warnings",
        ),
        Check(
            "bonus: video copied, not re-encoded",
            copied and not encoded,
            "re-encoded" if encoded else "copied" if copied else "no copy step",
        ),
        Check(
            "bonus: copied clip judged picture by picture",
            not problems,
            "; ".join(problems) or seen,
        ),
    ]


def checks(
    found: CopyVariant, plan: DiscPlan, bonus_clip: Path, source: Path, steps: list[str], disc: Path
) -> list[Check]:
    """Every judge of the copy of the bonus on the disc of ``found``."""
    try:
        scan = scan_video(bonus_clip)
    except VideoCopyError as exc:  # a clip that cannot be read
        scan, problems, summary = None, [str(exc)], ""
    else:
        problems = copy_problems(scan, found.rate, video_format=found.video_format)
        summary = (
            f"{scan.pictures} pictures, {len(scan.idr_entries)} IDR entry points,"
            f" {len(scan.chapter_entries)} key pictures where a chapter can go"
        )
    return [
        *check_plan_and_steps(found, plan, steps, problems, summary),
        check_seen(found, bonus_clip, read_picture(bonus_clip)),
        check_sps(found, bonus_clip, scan.sps if scan is not None else None),
        check_same_pictures(bonus_clip, framemd5(source), framemd5(bonus_clip)),
        *check_declared(found, declared(disc)),
    ]


# --------------------------------------------------------------------------- #
# The sheet
# --------------------------------------------------------------------------- #
def banner(found: CopyVariant) -> list[str]:
    """What the test sheet says before the checks, for a disc made with ``--copy``."""
    if found.key == DEFAULT:
        return [
            "> **Bonus copied without re-encoding** (`--copy`, experimental): its video is the"
            " file's, examined picture by picture — checklist G at the end.",
            "",
        ]
    return [
        f"> **Bonus copied without re-encoding, {found.key}** (`--copy {found.key}`, experimental,"
        " not tried on a player yet): the disc, its movie and its bonus are"
        f" {description(found)}, and the video of the bonus is the file's, examined picture by"
        " picture — checklist G at the end: G1 to G3, and the row of this format.",
        "",
    ]


def checklist(block: str, found: CopyVariant) -> str:
    """The checklist G of ``docs/QUALIFICATION.md`` for the disc of ``found``: every row of the
    checklist but the ones that name another format (``--copy FORMAT`` in the row): G1 to G3 are
    the same on every disc, each other row is the one of its own format.
    """
    kept = []
    for line in block.splitlines():
        tag = _TAG.search(line) if _ROW.match(line) else None
        if tag is None or tag.group(1) == found.key:
            kept.append(line)
    return "\n".join(kept)
