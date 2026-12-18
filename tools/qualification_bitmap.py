"""``--bitmap-subtitles`` of the qualification tool: a disc whose movie has two picture subtitle
tracks, which BDStyler converts to PGS.

``tools/make_qualification_disc.py`` builds a disc whose subtitles are text, a file or a PGS track.
With ``--bitmap-subtitles`` the movie has **two more**, as a DVD and a TV recording have them: a
``dvd_subtitle`` track (the VobSub of a DVD, a canvas of 720 x 480) and a ``dvb_subtitle`` track
(720 x 576), which the disc writes as PGS (since 1.5.0, **experimental, not tried on a player yet**:
pictures scaled up from 480 and 576 lines, of several colors, one of them as big as the picture).
The tool draws six cues for each track with the renderer without Qt (four colors, one cue at the
top, one with a mark near each corner of the canvas), writes them as a ``.sup`` at the canvas of
the track, and lets ffmpeg's own ``dvdsub`` and ``dvbsub`` encoders make a small Matroska file of
each; the movie takes both as its fourth and fifth subtitle tracks (PIDs ``0x1203`` and ``0x1204``).

The software judge reads the written clip back with readers that share no code with the writing:
ffmpeg takes each track out of the clip as a ``.sup`` file and ``bdmvkit.pgs.decode`` reads its
pictures and its palettes. ``bdstyler.core.qualification_bitmap`` measures them against what the
tool made: the count, the position (the canvas stretched over the whole frame), the color of the
letters, the times and the palettes. The plan must announce the conversion. The sheet adds
checklist P of ``docs/QUALIFICATION.md``. The project is ``bdstyler.core.qualification``'s.

The tracks themselves are made with the writer of the PGS streams (the cues, at the canvas of each
track: ffmpeg's encoders take a ``.sup``), which is not what is judged; only the places of their
pictures are taken from them, and the colors and the times are those of the cues.
"""

from __future__ import annotations

import argparse
import re
import struct
import tempfile
from pathlib import Path

from qualification_support import Check, QualificationError, run, tool

from bdstyler.bdmv.pgs_bitmap import BitmapDisplay, quantize_bitmap, write_bitmap_pgs
from bdstyler.bdmv.plan import DiscPlan
from bdstyler.core import qualification as q
from bdstyler.core import qualification_bitmap as bitmaps
from bdstyler.raster.subtitles import render_screen
from bdstyler.subtitles import Picture, SubtitleStyle, parse_srt, screens

ROOT = Path(__file__).resolve().parent.parent
#: The fonts that the renderer without Qt draws with (the ones the Android application bundles).
FONTS = ROOT / "android" / "app" / "src" / "main" / "python" / "bdstyler_android" / "fonts"
#: Checklist of a disc made with ``--bitmap-subtitles``, after the others.
START, END = "<!-- bitmap-subtitles -->", "<!-- /bitmap-subtitles -->"
#: The code of the plan's warning that this disc must carry (``Issue.code``), written out here and
#: not read from the plan (a test makes sure that it is the plan's): the conversion is experimental.
CONVERTED_NOTE = "title.subtitle_converted_experimental"
#: The encoder of ffmpeg that makes each kind of track, and the language and title that the movie
#: gives it (the languages are among those that the checks of the PlayList look for).
ENCODERS = {"dvd_subtitle": "dvdsub", "dvb_subtitle": "dvbsub"}
LANGUAGES = ("fre", "eng")
TITLES = ("Français (DVD, images)", "English (DVB, pictures)")
#: Languages that the PlayList of the movie declares: two audio tracks, then five subtitles.
FILM_LANGUAGES = ["fre", "eng", "fre", "eng", "ger", *LANGUAGES]
#: The picture tracks as the checks name them: the PID of the clip and the label.
PG_NAMES = {track.pid: f"{track.name} (converted)" for track in bitmaps.TRACKS}
#: The position (from 0) of each picture track among the subtitle tracks of the clip.
SHOWN = [(bitmaps.FIRST + k, f"{track.name} (converted)") for k, track in enumerate(bitmaps.TRACKS)]


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--bitmap-subtitles",
        action="store_true",
        help="two picture subtitle tracks in the movie, a DVD and a DVB one, converted to PGS"
        " (experimental, not tried on a player); not with --copy, --music, --interlaced,"
        " --fields, --cadence, --keep-audio, --loudness, --subtitle-look or --video-format 720",
    )


def selected(args: argparse.Namespace) -> bool:
    """Whether the disc of the picture tracks is asked for."""
    return bool(args.bitmap_subtitles)


def refusal(args: argparse.Namespace) -> str | None:
    """Why ``--bitmap-subtitles`` and another option cannot be asked together, else ``None``."""
    if not selected(args):
        return None
    asked = [
        f"--{name.replace('_', '-')}"
        for name in ("copy", "music", "interlaced", "fields", "keep_audio", "loudness")
        if getattr(args, name)
    ]
    if args.cadence:
        asked.append("--cadence")
    if args.subtitle_look:
        asked.append("--subtitle-look")
    if args.video_format != "1080":
        asked.append(f"--video-format {args.video_format}")
    if asked:
        return (
            f"--bitmap-subtitles does not go with {asked[0]}: the movie of this disc has picture"
            " subtitle tracks, and this disc must be tried alone."
        )
    return None


def require_encoders() -> None:
    """Stops with a sentence if ffmpeg cannot make the two picture tracks (most builds can)."""
    listing = run([tool("ffmpeg"), "-hide_banner", "-encoders"])
    for name in ENCODERS.values():
        if re.search(rf"^\s*S\S*\s+{name}\s", listing, re.MULTILINE) is None:
            raise QualificationError(
                f"ffmpeg must have the {name} encoder to make the picture subtitles of"
                " --bitmap-subtitles: use another build."
            )


# --------------------------------------------------------------------------- #
# The media
# --------------------------------------------------------------------------- #
def cue_text(track: bitmaps.Track, number: int, cue: bitmaps.Cue) -> str:
    """What a cue says: its track, its number, its time, and what is special about its picture."""
    head = f"{track.name} n° {number} — prévu à {q.clock(cue.start)}"
    if cue.where == bitmaps.TOP:
        return f"{{\\an8}}{head}\n(en haut de l'image)"
    if cue.where == bitmaps.CORNERS:
        return f"{head}\n(un repère près de chaque coin)"
    return f"{head}\n(sur deux lignes)" if number == 2 else head


def draw(track: bitmaps.Track, number: int, cue: bitmaps.Cue) -> Picture:
    """The picture of a cue at the canvas of its track: the text drawn by the renderer without Qt
    (white with a black outline, the sizes of 1080 lines scaled to the canvas), made the color of
    the cue, and for a cue with the marks, a square of that color with a black edge near each
    corner of the canvas (4 % in): a picture as big as the canvas.
    """
    width, height = track.canvas
    scale = height / 1080
    style = SubtitleStyle(
        size_px=round(54 * scale), outline_px=3 * scale, margin_bottom=round(72 * scale),
        margin_top=round(72 * scale), margin_side=round(96 * scale),
        frame_width=width, frame_height=height,
    )  # fmt: skip
    blocks = screens(
        parse_srt(f"1\n00:00:00,000 --> 00:00:04,000\n{cue_text(track, number, cue)}\n").cues
    )
    text = render_screen(blocks[0].blocks, style, FONTS)
    if text is None:
        raise QualificationError("Drawing the picture subtitles drew nothing (fonts?).")
    rgba = bytearray(text.rgba)
    grey = bytes(text.rgba[0::4])  # the renderer draws grey levels: red = green = blue
    for channel, value in enumerate(cue.fill):
        rgba[channel::4] = grey.translate(bytes(value * level // 255 for level in range(256)))
    if cue.where != bitmaps.CORNERS:
        return Picture(bytes(rgba), text.width, text.height, text.x, text.y)
    canvas = bytearray(width * height * 4)
    for row in range(text.height):
        start = ((text.y + row) * width + text.x) * 4
        canvas[start : start + text.width * 4] = rgba[row * text.width * 4 :][: text.width * 4]
    size, edge = round(height * 0.05), 2
    inset_x, inset_y = round(width * 0.04), round(height * 0.04)
    for left in (inset_x, width - inset_x - size):
        for top in (inset_y, height - inset_y - size):
            for row in range(-edge, size + edge):
                inside = 0 <= row < size
                colour = bytes((*cue.fill, 255)) if inside else bytes((0, 0, 0, 255))
                black = bytes((0, 0, 0, 255))
                line = (
                    black * edge + colour * size + black * edge
                    if inside
                    else black * (size + 2 * edge)
                )
                start = ((top + row) * width + left - edge) * 4
                canvas[start : start + len(line)] = line
    return Picture(bytes(canvas), width, height, 0, 0)


def source_of(folder: Path, track: bitmaps.Track) -> Path:
    """The ``.sup`` that the tool wrote for a track, at the canvas of its source."""
    return folder / f"film.{track.name.lower()}.sup"


def write_source(folder: Path, track: bitmaps.Track) -> Path:
    """The cues of a track drawn and written as a ``.sup`` at the canvas of its source, in
    ``folder`` (the file stays there: it is what the judge measures the clip against)."""
    displays = [
        BitmapDisplay(cue.start, cue.end, quantize_bitmap(draw(track, number, cue)))
        for number, cue in enumerate(bitmaps.CUES, 1)
    ]
    sup = source_of(folder, track)
    write_bitmap_pgs(sup, displays, size=track.canvas)
    return sup


def make_tracks(folder: Path) -> list[Path]:
    """The two small Matroska files of the picture tracks, in the order of ``bitmaps.TRACKS``:
    each track's source (``write_source``) encoded by ffmpeg's ``dvdsub`` or ``dvbsub`` encoder,
    which is told the length of every cue (``-fix_sub_duration``).
    """
    made = []
    for track in bitmaps.TRACKS:
        sup = write_source(folder, track)
        out = folder / f"film.{track.name.lower()}.mkv"
        run(
            [
                tool("ffmpeg"), "-hide_banner", "-nostdin", "-v", "error", "-y",
                "-fix_sub_duration", "-i", str(sup), "-c:s", ENCODERS[track.codec], str(out),
            ]
        )  # fmt: skip
        made.append(out)
    return made


def film_arguments(files: list[Path], first_input: int) -> tuple[list[str], list[str], list[str]]:
    """What the movie's command of ffmpeg gets more: the inputs (the two small files, numbered from
    ``first_input``), the maps (each feeds one track, after the three others), and the options of
    the output (copied as they are, with a language and a title).
    """
    inputs = [part for file in files for part in ("-i", file.name)]
    maps = [part for k in range(len(files)) for part in ("-map", f"{first_input + k}:s")]
    options: list[str] = []
    for k in range(len(files)):
        position = bitmaps.FIRST - 1 + k  # s:2 and s:3: the tracks that the movie has before
        options += [
            f"-c:s:{position}", "copy",
            f"-metadata:s:s:{position}", f"language={LANGUAGES[k]}",
            f"-metadata:s:s:{position}", f"title={TITLES[k]}",
        ]  # fmt: skip
    return inputs, maps, options


# --------------------------------------------------------------------------- #
# Reading the clip back
# --------------------------------------------------------------------------- #
def decode(stream: bytes, where: str, origin: float = 0.0) -> bitmaps.Reading:
    """What ``bdmvkit.pgs.decode`` reads of a stream, its times counted from ``origin`` (s);
    ``QualificationError`` if it is not one."""
    from bdmvkit import pgs as kit  # on demand, as the writer does: the tool checks for it first

    try:
        return bitmaps.read(kit.decode(stream), origin)
    except (AssertionError, struct.error, IndexError, KeyError, OSError) as exc:
        raise QualificationError(f"{where} cannot be read: {exc!r}") from exc


def extract(clip: Path, pid: int, folder: Path) -> bytes:
    """The subtitle stream of ``clip`` with the PID ``pid``, as a ``.sup`` file that ffmpeg writes
    from the packets of the clip (copied as they are), with their own times (``-copyts``): without
    it ffmpeg starts every file it writes at 0, and a track that was delayed as a whole would read
    as if it were not.
    """
    out = folder / f"{clip.stem}-{pid:04x}.sup"
    run(
        [
            tool("ffmpeg"), "-hide_banner", "-nostdin", "-v", "error", "-y", "-copyts",
            "-i", str(clip), "-map", f"0:#0x{pid:04x}", "-c:s", "copy", "-f", "sup", str(out),
        ]
    )  # fmt: skip
    return out.read_bytes()


def video_start(clip: Path) -> float:
    """The time (s) at which the picture of ``clip`` starts, which the subtitles are counted from:
    a clip of a disc does not start at 0 (a transport stream starts a second and a half in)."""
    text = run(
        [
            tool("ffprobe"), "-v", "error", "-select_streams", "v:0", "-show_entries",
            "stream=start_time", "-of", "default=nokey=1:noprint_wrappers=1", str(clip),
        ]
    ).strip()  # fmt: skip
    try:
        return float(text.split()[0])
    except (ValueError, IndexError):
        raise QualificationError(
            f"{clip.name} has no picture to count the subtitles from"
        ) from None


def read_tracks(clip: Path) -> dict[str, bitmaps.Reading]:
    """The pictures of the two picture tracks of ``clip``, by name, their times counted from the
    start of its picture."""
    origin = video_start(clip)
    with tempfile.TemporaryDirectory() as folder:
        return {
            track.name: decode(
                extract(clip, track.pid, Path(folder)),
                f"the subtitle stream 0x{track.pid:04x} of {clip.name}",
                origin,
            )
            for track in bitmaps.TRACKS
        }


def read_sources(folder: Path) -> dict[str, bitmaps.Reading]:
    """The pictures that the tool made for each track, at its canvas, read from the ``.sup`` it
    wrote (the same reader, so that what is compared is what the clip holds with what was made)."""
    result = {}
    for track in bitmaps.TRACKS:
        sup = source_of(folder, track)
        try:
            result[track.name] = decode(sup.read_bytes(), sup.name)
        except OSError as exc:
            raise QualificationError(f"{sup.name} cannot be read: {exc}") from exc
    return result


# --------------------------------------------------------------------------- #
# The checks
# --------------------------------------------------------------------------- #
def check_announced(plan: DiscPlan) -> Check:
    """The plan says that the movie converts picture tracks, once, naming the tracks 4 and 5."""
    names = {title.source_id: title.name for title in plan.titles}
    found = [
        (names.get(issue.title_id or "", issue.title_id), issue.message)
        for issue in plan.warnings
        if issue.code == CONVERTED_NOTE
    ]
    numbers = ", ".join(str(bitmaps.FIRST + 1 + k) for k in range(len(bitmaps.TRACKS)))
    ok = len(found) == 1 and found[0][0] == q.FILM_NAME and f" {numbers} " in found[0][1]
    return Check(
        "the plan announces that the picture tracks 4 and 5 of the movie are converted",
        ok,
        ", ".join(f"{CONVERTED_NOTE} ({name})" for name, _ in found) or "no warning",
    )


def checks(plan: DiscPlan, clip: Path, folder: Path) -> list[Check]:
    """Every judge of the picture tracks that this disc adds: the pictures of the two tracks read
    back from ``clip`` and judged against the ones made in ``folder``, and the plan's warning.
    """
    try:
        readings, sources = read_tracks(clip), read_sources(folder)
    except QualificationError as exc:
        found = [Check("the picture subtitle tracks of the movie are read back", False, str(exc))]
    else:
        counts = ", ".join(f"{name} {len(each.pictures)}" for name, each in readings.items())
        found = [Check("the picture subtitle tracks of the movie are read back", True, counts)]
        found += [Check(*verdict) for verdict in bitmaps.judge(readings, sources)]
    return [*found, check_announced(plan)]


def banner() -> list[str]:
    """What the test sheet says before the checks, for a disc made with ``--bitmap-subtitles``."""
    return [
        "> **Picture subtitles** (`--bitmap-subtitles`, since 1.5.0, experimental, not tried on a"
        " player yet): the movie has two more subtitle tracks, a DVD one (track 4, a canvas of"
        " 720 × 480) and a DVB one (track 5, 720 × 576), made by ffmpeg's own encoders and"
        " converted to PGS by BDStyler: pictures scaled up from 480 and 576 lines, of several"
        " colors, one of them as big as the picture — checklist P at the end.",
        "",
    ]
