"""``--subtitle-formats`` of the qualification tool: a disc whose movie has four subtitle files of
every kind that release 1.5.0 reads.

``tools/make_qualification_disc.py`` builds a disc whose subtitles are text, a file or a PGS track.
With ``--subtitle-formats`` the movie has **four subtitle files more** after its three tracks: an
**ASS file that keeps its styles** (colors, places; experimental), a **WebVTT file**, an **SRT file
that the project delays by 1500 ms** and an **SRT file that is forced** (the flag of a forced
subtitle on every object; experimental). The tool writes the four files; every cue of each says its
track, its number and the time it is due at, as the cues of the other tracks do (since 1.5.0,
**none of it tried on a player yet**; what a player shows of a forced track while the subtitles are
off is the open point of checklist Q).

The software judge reads the written clip back with readers that share no code with the writing:
ffmpeg takes each subtitle track of the movie out of the clip as a ``.sup`` file (with its own
times, counted from the start of the picture), ``bdmvkit.pgs.decode`` reads its pictures and its
palettes, and ``bdstyler.core.qualification_formats`` reads the flag byte of the objects from the
bytes themselves and measures what the options change: the colors, the places, the offset, the
flag. The plan must announce the styles that are kept and the forced track. The sheet adds checklist
Q of ``docs/QUALIFICATION.md``. The project is ``bdstyler.core.qualification``'s.
"""

from __future__ import annotations

import argparse
import struct
import tempfile
from collections import Counter
from collections.abc import Sequence
from pathlib import Path

from qualification_bitmap import extract, video_start
from qualification_support import Check, QualificationError

from bdstyler.bdmv.plan import DiscPlan
from bdstyler.core import qualification as q
from bdstyler.core import qualification_formats as formats

#: Checklist of a disc made with ``--subtitle-formats``, after the others.
START, END = "<!-- subtitle-formats -->", "<!-- /subtitle-formats -->"
#: The codes of the plan's warnings that this disc must carry (``Issue.code``), written out here and
#: not read from the plan (a test makes sure that they are the plan's): the styles that are kept and
#: the forced track are experimental; the other three must not be there.
STYLES_NOTE = "title.subtitle_styles_experimental"
FORCED_NOTE = "title.subtitle_forced_experimental"
NOT_WANTED = (
    "title.subtitle_styles_simplified",
    "title.subtitle_keep_styles_ignored",
    "title.subtitle_forced_ignored",
)
#: The track as the checks name it, and where each is among the subtitle tracks of the clip.
PG_NAMES = {track.pid: f"{track.name} (file)" for track in formats.TRACKS}
SHOWN = [(formats.FIRST + k, f"{track.name} (file)") for k, track in enumerate(formats.TRACKS)]
#: The languages that the PlayList of the movie declares and that its check looks for: two audio
#: tracks, then the subtitles (the new ones' languages that the check does not know are not there).
FILM_LANGUAGES = ["fre", "eng", "fre", "eng", "ger", "fre"]


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--subtitle-formats",
        action="store_true",
        help="four subtitle files more in the movie: an ASS file that keeps its colors and places"
        " (experimental), a WebVTT file, an SRT file delayed by 1500 ms and a forced SRT file"
        " (experimental); not tried on a player; not with --copy, --music, --interlaced,"
        " --fields, --cadence, --keep-audio, --loudness, --subtitle-look, --bitmap-subtitles or"
        " --video-format 720",
    )


def selected(args: argparse.Namespace) -> bool:
    """Whether the disc of the subtitle files is asked for."""
    return bool(args.subtitle_formats)


def refusal(args: argparse.Namespace) -> str | None:
    """Why ``--subtitle-formats`` and another option cannot be asked together, else ``None``."""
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
    if args.bitmap_subtitles:
        asked.append("--bitmap-subtitles")
    if args.video_format != "1080":
        asked.append(f"--video-format {args.video_format}")
    if asked:
        return (
            f"--subtitle-formats does not go with {asked[0]}: the movie of this disc has four"
            " subtitle files more, and this disc must be tried alone."
        )
    return None


# --------------------------------------------------------------------------- #
# The four files
# --------------------------------------------------------------------------- #
def head(name: str, number: int, due: float) -> str:
    """What a cue says first: its track, its number and the time it is due at."""
    return f"{name} n° {number} — prévu à {q.clock(due)}"


def _stamp(seconds: float, comma: str) -> str:
    millis = round(seconds * 1000)
    hours, rest = divmod(millis, 3_600_000)
    minutes, rest = divmod(rest, 60_000)
    secs, millis = divmod(rest, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}{comma}{millis:03d}"


def srt(cues: Sequence[tuple[float, float, str]]) -> str:
    """An SRT file of ``(start, end, text)`` cues."""
    return "\n".join(
        f"{n}\n{_stamp(start, ',')} --> {_stamp(end, ',')}\n{text}\n"
        for n, (start, end, text) in enumerate(cues, 1)
    )


def _ass_clock(seconds: float) -> str:
    """``H:MM:SS.cc``: an ASS time."""
    return _stamp(seconds, ".")[1:-1]


def ass_colour(rgb: formats.RGB) -> str:
    """A color as an override tag writes it: ``&HBBGGRR&``."""
    return f"&H{rgb[2]:02X}{rgb[1]:02X}{rgb[0]:02X}&"


def _style(name: str, rgb: formats.RGB, alignment: int, left: int, right: int, down: int) -> str:
    colour = f"&H00{rgb[2]:02X}{rgb[1]:02X}{rgb[0]:02X}"  # the color of a style: &HAABBGGRR
    return (
        f"Style: {name},Arial,24,{colour},&H000000FF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,"
        f"1,2,1,{alignment},{left},{right},{down},1"
    )


def ass_text() -> str:
    """The ASS file: a script of 640 × 360 whose styles and tags give each cue of
    ``formats.CUES`` its colors and its place (the margins and the point are those of the judge).
    The cue 5 is two lines at the same time, one at the bottom and one at the top."""
    red, green, yellow, cyan, blue = (
        ass_colour(c)
        for c in (formats.RED, formats.GREEN, formats.YELLOW, formats.CYAN, formats.BLUE)
    )
    at = formats.POINT_AT
    due = [q.clock(cue.start) for cue in formats.CUES]
    cues = formats.CUES
    events = [  # (style, cue, text)
        ("Default", cues[0], f"{{\\c{red}}}ASS n° 1 {{\\c{green}}}— prévu à {due[0]}"),
        ("Gauche", cues[1], f"{head('ASS', 2, cues[1].start)}\\N(en haut à gauche, jaune)"),
        ("Droite", cues[2], f"{head('ASS', 3, cues[2].start)}\\N(en haut à droite, cyan)"),
        (
            "Default",
            cues[3],
            f"{{\\an5\\pos({at[0]},{at[1]})\\c{blue}}}{head('ASS', 4, cues[3].start)}"
            "\\N(à un point, bleu)",
        ),
        ("Default", cues[4], f"{{\\c{yellow}}}{head('ASS', 5, cues[4].start)} (en bas, jaune)"),
        ("Default", cues[4], f"{{\\an8\\c{cyan}}}ASS n° 5 bis — prévu à {due[4]} (en haut, cyan)"),
        ("Default", cues[5], f"{head('ASS', 6, cues[5].start)} (blanc : la couleur du style)"),
    ]
    layout = (
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour,"
        " BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle,"
        " BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding"
    )
    return "\n".join(
        [
            "[Script Info]",
            "Title: Qualification BDStyler",
            "ScriptType: v4.00+",
            f"PlayResX: {formats.SCRIPT[0]}",
            f"PlayResY: {formats.SCRIPT[1]}",
            "WrapStyle: 0",
            "",
            "[V4+ Styles]",
            layout,
            _style("Default", formats.WHITE, 2, 10, 10, 10),
            _style("Gauche", formats.YELLOW, 7, formats.LEFT_MARGIN, 10, formats.TOP_MARGIN),
            _style("Droite", formats.CYAN, 9, 10, formats.RIGHT_MARGIN, formats.TOP_MARGIN),
            "",
            "[Events]",
            "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
            *(
                f"Dialogue: 0,{_ass_clock(cue.start)},{_ass_clock(cue.end)},{kind},,0,0,0,,{text}"
                for kind, cue, text in events
            ),
            "",
        ]
    )


def _vtt_time(seconds: float, hours: bool) -> str:
    """A WebVTT time: ``MM:SS.mmm``, with the hours when ``hours`` (the format allows both)."""
    stamp = _stamp(seconds, ".")
    return stamp if hours else stamp.removeprefix("00:")


def vtt_text() -> str:
    """The WebVTT file: a title after the header, a note, a ``STYLE`` block before the first cue
    (ffmpeg reads no cue of such a file), identifiers, cue settings that BDStyler ignores, hours
    on one cue and not on the others, a class, bold and italic."""
    cues = formats.CUES
    shown = [
        (" line:10% position:20% align:start", head("VTT", 1, cues[0].start)),
        ("", f"<i>{head('VTT', 2, cues[1].start)}</i>\n(en italique)"),
        ("", f"<c.yellow>{head('VTT', 3, cues[2].start)}</c>\n(la classe est ignorée : blanc)"),
        ("", f"<b>{head('VTT', 4, cues[3].start)}</b>"),
        ("", head("VTT", 5, cues[4].start)),
        ("", f"{head('VTT', 6, cues[5].start)}\n(sur deux lignes)"),
    ]
    blocks = [
        "WEBVTT - Qualification BDStyler",
        "NOTE\nUn bloc STYLE avant le premier sous-titre : ffmpeg n'en lit aucun.",
        "STYLE\n::cue {\n  color: yellow;\n}",
    ]
    for number, (cue, (settings, text)) in enumerate(zip(cues, shown, strict=True), 1):
        hours = number == 5  # the hours may be left out: one cue has them
        stamps = f"{_vtt_time(cue.start, hours)} --> {_vtt_time(cue.end, hours)}"
        blocks.append(f"cue-{number}\n{stamps}{settings}\n{text}")
    return "\n\n".join(blocks) + "\n"


def shifted_srt_text() -> str:
    """The SRT file written ``EARLY_S`` seconds before the time each cue is due at: delayed by the
    project's offset, each is shown at the time it says."""
    return srt(
        [
            (
                cue.start - formats.EARLY_S,
                cue.end - formats.EARLY_S,
                f"{head('OFFSET', number, cue.start)}\n(le fichier le donne 1,5 s plus tôt)",
            )
            for number, cue in enumerate(formats.CUES, 1)
        ]
    )


def forced_srt_text() -> str:
    """The SRT file of the forced track, on time."""
    return srt(
        [
            (cue.start, cue.end, f"{head('FORCED', number, cue.start)}\n(sous-titre forcé)")
            for number, cue in enumerate(formats.CUES, 1)
        ]
    )


def write_sources(folder: Path) -> tuple[Path, ...]:
    """The four files in ``folder``, in the order of ``formats.TRACKS``."""
    texts = (ass_text(), vtt_text(), shifted_srt_text(), forced_srt_text())
    paths = []
    for track, text in zip(formats.TRACKS, texts, strict=True):
        path = folder / track.file
        # Bytes, not write_text: on Windows a text file would get CRLF line ends, and neither the
        # disc nor the judge may depend on the system that made them.
        path.write_bytes(text.encode("utf-8"))
        paths.append(path)
    return tuple(paths)


# --------------------------------------------------------------------------- #
# Reading the clip back
# --------------------------------------------------------------------------- #
def decode(stream: bytes, where: str, origin: float = 0.0) -> formats.Reading:
    """What ``bdmvkit.pgs.decode`` and the flag reader of ``formats`` read of a stream, its times
    counted from ``origin`` (s); ``QualificationError`` if it is not one."""
    from bdmvkit import pgs as kit  # on demand, as the writer does: the tool checks for it first

    try:
        return formats.read(kit.decode(stream), stream, origin)
    except (AssertionError, struct.error, IndexError, KeyError, ValueError, OSError) as exc:
        raise QualificationError(f"{where} cannot be read: {exc!r}") from exc


def read_tracks(clip: Path) -> dict[str, formats.Reading]:
    """The pictures of the seven subtitle tracks of ``clip``, by name, their times counted from the
    start of its picture."""
    origin = video_start(clip)
    tracks = [(pid, name) for pid, name in formats.PLAIN]
    tracks += [(track.pid, track.name) for track in formats.TRACKS]
    with tempfile.TemporaryDirectory() as folder:
        return {
            name: decode(
                extract(clip, pid, Path(folder)),
                f"the subtitle stream 0x{pid:04x} of {clip.name}",
                origin,
            )
            for pid, name in tracks
        }


# --------------------------------------------------------------------------- #
# The checks
# --------------------------------------------------------------------------- #
def check_announced(plan: DiscPlan) -> Check:
    """The plan says that track 4 of the movie keeps its styles and that track 7 is forced, once
    each, and does not say that the styles of an ASS file are dropped, that a track that is not
    ASS asked to keep them, or that a copied track was asked to be forced.
    """
    names = {title.source_id: title.name for title in plan.titles}
    wanted_codes = (STYLES_NOTE, FORCED_NOTE, *NOT_WANTED)
    found = [
        (issue.code, names.get(issue.title_id or "", issue.title_id), issue.message)
        for issue in plan.warnings
        if issue.code in wanted_codes
    ]
    count = Counter((code, name) for code, name, _ in found)
    numbers = {STYLES_NOTE: f" {formats.FIRST + 1} ", FORCED_NOTE: f" {formats.FIRST + 4} "}
    ok = count == {(STYLES_NOTE, q.FILM_NAME): 1, (FORCED_NOTE, q.FILM_NAME): 1} and all(
        numbers[code] in message for code, _, message in found
    )
    return Check(
        "the plan announces the styles that track 4 keeps and the forced track 7 of the movie,"
        " once each",
        ok,
        ", ".join(f"{code} ({name})" for code, name, _ in found) or "no warning",
    )


def checks(plan: DiscPlan, clip: Path) -> list[Check]:
    """Every judge of the subtitle files that this disc adds: the seven tracks read back from
    ``clip`` and judged, and the plan's warnings."""
    try:
        readings = read_tracks(clip)
    except QualificationError as exc:
        found = [Check("the subtitle tracks of the movie are read back", False, str(exc))]
    else:
        counts = ", ".join(f"{name} {len(each.pictures)}" for name, each in readings.items())
        found = [Check("the subtitle tracks of the movie are read back", True, counts)]
        found += [Check(*verdict) for verdict in formats.judge(readings)]
    return [*found, check_announced(plan)]


def banner() -> list[str]:
    """What the test sheet says before the checks, for a disc made with ``--subtitle-formats``."""
    return [
        "> **Subtitle files** (`--subtitle-formats`, since 1.5.0, not tried on a player yet): the"
        " movie has four subtitle files more, after its three tracks — track 4, an ASS file that"
        " keeps its colors and places (experimental); track 5, a WebVTT file; track 6, an SRT file"
        " written 1.5 s early that the project delays by 1500 ms; track 7, a forced SRT file"
        " (experimental) — checklist Q at the end.",
        "",
    ]
