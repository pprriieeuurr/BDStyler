"""The four subtitle tracks of the qualification disc made with ``--subtitle-formats`` (since
1.5.0), and the judge of what the written disc holds of them.

A disc whose movie has **four subtitle files more**, after its three usual tracks: track 4, **an
ASS file** that keeps its styles (``SubtitleTrack.keep_styles``, EXPERIMENTAL: colors in a line,
styles at the top left and the top right, a cue put at a point, a cue at the top and one at the
bottom shown together as one picture); track 5, **a WebVTT file** with a ``STYLE`` block before its
first cue (which ffmpeg reads no cue of), cue settings and a color class that are ignored; track 6,
**an SRT file written 1.5 s early** that the project delays by 1500 ms (``offset_ms``); track 7,
**a forced SRT file** (``forced``, EXPERIMENTAL: the flag on every object of its pictures). **None
of it was tried on a player yet**, and what a player shows of the forced track while the subtitles
are off is the open point of ``docs/QUALIFICATION.md``, sheet Q: nothing here judges it.

The judge reads **the pictures that the written stream holds**: what ``bdmvkit.pgs.decode`` (which
shares no code with the writer) reads of each track of the clip, and the flag byte of the objects,
which that library does not keep and which :func:`compositions` reads from the stream's own bytes.
It asks for one picture for each cue, each **where its file puts it** (plain arithmetic from the
script's 640 × 360 picture and its margins stretched over the 1920 × 1080 frame: nothing of the
writer's geometry), the **colors** of the letters, the **times** and the **flag**. Its thresholds
sit beside it with the numbers they were set from, written out here and not read from the writer. A
disc made without the options fails the checks of the colors, the places, the offset and the flag,
and a test says so.

Pure data and arithmetic on bytes: neither Qt, nor a process, nor ``bdmvkit``.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Final, NamedTuple

from bdstyler.core.qualification_bitmap import chroma
from bdstyler.core.qualification_subtitles import Verdict
from bdstyler.core.tracks import subtitle_file_track
from bdstyler.models import (
    FPS_23_976,
    AudioMode,
    EncodingMode,
    Project,
    VideoFormat,
)

__all__ = [
    "BLUE",
    "CUES",
    "CYAN",
    "EARLY_S",
    "FRAME",
    "GREEN",
    "OFFSET_MS",
    "PLAIN",
    "RED",
    "SCRIPT",
    "TRACKS",
    "WHITE",
    "YELLOW",
    "Composition",
    "Cue",
    "Picture",
    "Reading",
    "Track",
    "Verdict",
    "add_files",
    "chroma",
    "compositions",
    "configure",
    "judge",
    "read",
]

#: The frame of the disc (the variant is 1080 only: ``--video-format 720`` is its own disc).
FRAME: Final = (1920, 1080)


class Track(NamedTuple):
    """A subtitle file of the movie: its PID in the clip (the fourth to the seventh subtitle track
    get ``0x1203`` to ``0x1206``), its name in the checks, the file the tool writes and the
    language the project gives the track (distinct, so that a player's menu tells them apart; the
    forced one has the language of the movie's sound).
    """

    pid: int
    name: str
    file: str
    language: str


TRACKS: Final = (
    Track(0x1203, "ASS", "film.styled.ass", "ita"),
    Track(0x1204, "VTT", "film.web.vtt", "spa"),
    Track(0x1205, "OFFSET", "film.shifted.srt", "por"),
    Track(0x1206, "FORCED", "film.forced.srt", "fre"),
)
#: The three tracks that every disc has, which this one holds to the flag too (none is forced).
PLAIN: Final = ((0x1200, "FR"), (0x1201, "EN"), (0x1202, "DE"))
#: The position (from 0) of the first of the four among the subtitle tracks of the movie.
FIRST = 3
#: The offset the project gives track 6 (ms) and how early its file is written (s).
OFFSET_MS: Final = 1500
EARLY_S: Final = OFFSET_MS / 1000

RGB = tuple[int, int, int]
RED, GREEN, YELLOW, CYAN = (255, 0, 0), (0, 255, 0), (255, 255, 0), (0, 255, 255)
BLUE, WHITE = (0, 128, 255), (255, 255, 255)
#: Where a picture of the ASS track is: at the bottom centre (the style of the disc), at the top
#: left and the top right (a style with margins of its own), at a point, and together at the top and
#: at the bottom (two cues at the same time).
BOTTOM, LEFT, RIGHT, POINT, BOTH = "bottom", "left", "right", "point", "both"

#: The picture of the ASS file (its ``PlayResX`` and ``PlayResY``): 16:9, so that it is stretched
#: over the frame by 3 in each direction. Its margins and its point, in its own pixels.
SCRIPT: Final = (640, 360)
LEFT_MARGIN, RIGHT_MARGIN, TOP_MARGIN, POINT_AT = 120, 120, 60, (440, 120)


class Cue(NamedTuple):
    """One subtitle of a track: when it is shown (s), the colors of its letters and, for the ASS
    track, where its picture is. The text is the tool's: each cue says its number and its time."""

    start: float
    end: float
    colours: tuple[RGB, ...]
    where: str


#: The cues of the ASS track, 6 s apart and 4 s long (the same grid as the other variants: the
#: first at 0:05, all inside the 40 s of the short disc): red then green in one line, yellow at the
#: top left, cyan at the top right, blue at a point, yellow at the bottom with cyan at the top (one
#: picture), and white (the color of every track that keeps no style).
CUES: Final = (
    Cue(5.0, 9.0, (RED, GREEN), BOTTOM),
    Cue(11.0, 15.0, (YELLOW,), LEFT),
    Cue(17.0, 21.0, (CYAN,), RIGHT),
    Cue(23.0, 27.0, (BLUE,), POINT),
    Cue(29.0, 33.0, (YELLOW, CYAN), BOTH),
    Cue(35.0, 39.0, (WHITE,), BOTTOM),
)


def add_files(project: Project, files: Sequence[Path]) -> None:
    """Adds the four files, in the order of ``TRACKS``, to the tracks of the movie, ticked, and
    gives them their options (:func:`configure`). ``ValueError`` if there are not four of them."""
    if len(files) != len(TRACKS):
        raise ValueError("subtitle_formats needs the four subtitle files of the tool")
    project.titles[0].subtitle_tracks += [subtitle_file_track(path) for path in files]
    configure(project)


def configure(project: Project) -> None:
    """Gives the movie its four tracks the options of the disc: the fourth keeps its styles, the
    sixth is delayed by 1500 ms, the seventh is forced, each with its language. ``ValueError`` if
    the movie does not have its three tracks and the four files after them, ticked, or if the
    project is not the plain disc of the tool, which these tracks are tried on alone.
    """
    disc = project.disc
    film = project.titles[0]
    if (
        len(project.titles) != 2
        or project.menus[0].music is not None
        or disc.video_format is not VideoFormat.HD_1080
        or disc.frame_rate != FPS_23_976
        or disc.normalize_loudness
        or disc.subtitle_box
        or any(title.encoding is EncodingMode.REMUX for title in project.titles)
        or any(track.audio_mode is AudioMode.KEEP for track in film.audio_tracks)
    ):
        raise ValueError(
            "a disc with subtitle files of every format does not go with music, an interlaced"
            " source, a copy, a cadence, a kept sound, a loudness setting, a look of the subtitles"
            " or another video format: it is tried alone"
        )
    files = film.subtitle_tracks[FIRST:]
    if len(film.subtitle_tracks) != FIRST + len(TRACKS) or any(
        track.path is None or not track.enabled or track.path.name != wanted.file
        for track, wanted in zip(files, TRACKS, strict=True)
    ):
        raise ValueError(
            "the subtitle files need a movie whose three tracks are followed by the four files "
            + ", ".join(track.file for track in TRACKS)
            + ", ticked"
        )
    styled, _, shifted, forced = files
    styled.keep_styles = True
    shifted.offset_ms = OFFSET_MS
    forced.forced = True
    for track, wanted in zip(files, TRACKS, strict=True):
        track.language = wanted.language


# --------------------------------------------------------------------------- #
# What is read of a track
# --------------------------------------------------------------------------- #
#: An entry is opaque from this opacity (the letters and their outline are at 255); a letter is not
#: the black of the outline (Y 16) from this luma (red, the darkest letter, is at 63).
OPAQUE: Final = 250
LETTER: Final = 40
#: The flag of a forced subtitle in the flag byte of a composition object (the other bit of that
#: byte, 0x80, says that the object is cropped). Written out here and not read from the writer.
FORCED_FLAG: Final = 0x40
CROPPED_FLAG: Final = 0x80

#: What ``bdmvkit.pgs.decode`` gives: per composition its PTS (90 kHz), its pictures (x, y, width,
#: height, one palette index per pixel) and its palette (index: Y, Cr, Cb, opacity).
Decoded = Sequence[
    tuple[int, Sequence[tuple[int, int, int, int, bytes]], Mapping[int, tuple[int, int, int, int]]]
]


class Composition(NamedTuple):
    """One composition (PCS) of a stream: its PTS (90 kHz) and the flag byte of each of its
    objects."""

    pts: int
    flags: tuple[int, ...]


def compositions(stream: bytes) -> list[Composition]:
    """Every composition of a PGS stream (a ``.sup`` file) with the flag byte of its objects, read
    from the bytes themselves: a segment is ``PG``, a PTS and a DTS (4 bytes each), a type (1) and a
    size (2) then its payload; the payload of a composition (type 0x16) has a header of 11 bytes,
    the last of which counts the objects, and each object is 8 bytes (its id, its window, its
    flags, x, y), 16 when it is cropped. ``ValueError`` for what is not a stream.
    """
    found: list[Composition] = []
    at = 0
    while at < len(stream):
        if stream[at : at + 2] != b"PG" or at + 13 > len(stream):
            raise ValueError(f"no segment of a PGS stream at byte {at}")
        pts = int.from_bytes(stream[at + 2 : at + 6], "big")
        kind = stream[at + 10]
        size = int.from_bytes(stream[at + 11 : at + 13], "big")
        payload = stream[at + 13 : at + 13 + size]
        if len(payload) < size:
            raise ValueError(f"a segment is cut short at byte {at}")
        at += 13 + size
        if kind != 0x16:
            continue
        flags: list[int] = []
        position = 11
        for _ in range(payload[10]):
            flags.append(payload[position + 3])
            position += 16 if payload[position + 3] & CROPPED_FLAG else 8
        found.append(Composition(pts, tuple(flags)))
    return found


class Picture(NamedTuple):
    """One picture of a track, as the stream holds it: when it is shown and when the next
    composition clears it (s; ``None`` if nothing follows), where it is, how many objects its
    composition has, and the opaque colors of its letters as ``(Cb, Cr, pixels)``, one for each
    entry of the palette that is not the black of the outline.
    """

    start: float
    end: float | None
    x: int
    y: int
    width: int
    height: int
    objects: int
    colours: tuple[tuple[int, int, int], ...]


@dataclass(frozen=True, slots=True)
class Reading:
    """What is read of one track: its pictures; how many different opaque hues (Cb, Cr) its
    palettes hold; the highest entry that a palette defines or a picture uses; the most entries
    that one palette defines; how many objects its compositions have and how many of them are
    flagged as forced.
    """

    pictures: tuple[Picture, ...]
    colours: int
    highest: int
    entries: int
    objects: int = 0
    flagged: int = 0


#: What is read of a track that is not there.
NOTHING: Final = Reading((), 0, 0, 0)


def read(decoded: Decoded, stream: bytes, origin: float = 0.0) -> Reading:
    """The pictures of a track that ``bdmvkit.pgs.decode`` read back from ``stream``, their times
    counted from ``origin`` (s: the start of the picture of the clip); the compositions that clear
    the screen have none, and each ends the picture that precedes it. The flag byte of each object
    is read from ``stream`` itself (:func:`compositions`), which must hold the same compositions.
    ``ValueError`` if the two readers disagree.
    """
    shown = list(decoded)
    flags = compositions(stream)
    if [pts for pts, _, _ in shown] != [c.pts for c in flags] or any(
        len(objects) != len(c.flags) for (_, objects, _), c in zip(shown, flags, strict=True)
    ):
        raise ValueError("the two readers of the stream do not find the same compositions")
    pictures: list[Picture] = []
    colours: set[tuple[int, int]] = set()
    highest = entries = 0
    for number, (pts, objects, palette) in enumerate(shown):
        entries = max(entries, len(palette))
        highest = max([highest, *palette])
        colours.update((cb, cr) for _, cr, cb, alpha in palette.values() if alpha >= OPAQUE)
        end = shown[number + 1][0] / 90000 - origin if number + 1 < len(shown) else None
        for x, y, width, height, pixels in objects:
            counts = Counter(pixels)
            highest = max([highest, *counts])
            letters = tuple(
                (palette[index][2], palette[index][1], count)
                for index, count in counts.items()
                if index in palette and palette[index][3] >= OPAQUE and palette[index][0] > LETTER
            )
            pictures.append(
                Picture(pts / 90000 - origin, end, x, y, width, height, len(objects), letters)
            )
    every = [flag for c in flags for flag in c.flags]
    return Reading(
        tuple(pictures),
        len(colours),
        highest,
        entries,
        len(every),
        sum(1 for flag in every if flag & FORCED_FLAG),
    )


# --------------------------------------------------------------------------- #
# What the judge asks
# --------------------------------------------------------------------------- #
#: How many pixels of a color a picture must have for the color to be there: the letters of a
#: cue of this disc have 1,800 to 14,500 pixels of each color (MEASURED), the edge of a letter
#: next to another color a few dozen.
MIN_PIXELS: Final = 300
#: How far (levels of Cb and of Cr) the letters of a picture may be from the color of their cue.
#: MEASURED: 0 (the quantizer keeps a solid color as it is). The colors of the cues are 51 levels
#: apart at the nearest (cyan and blue), and blue, the nearest to the neutral grey, is 69 from it.
COLOUR_TOLERANCE: Final = 30
#: How far (px) the anchored edge of a picture may be from where the file puts it, sideways: the
#: left edge of the cue at the top left, the right edge of the one at the top right, the center of
#: the cue at a point and of a cue at the bottom. MEASURED with the renderer of the desktop (Qt) and
#: the one without Qt: at most 5 px (the first letter's bearing and the outline). A picture where
#: the disc's own margin puts it (96 px from the left edge) is 264 px from the left one.
SIDE_TOLERANCE: Final = 24
#: Vertical windows (px) around the line that a margin or a point gives, where the ink may be: the
#: first line of text starts a little under the top of its block, and the last ends a little above
#: the bottom of its block, by an amount that depends on the font. MEASURED with the two renderers
#: (their fonts differ by 11 px at the top): the top of the ink is 5 px above to 6 px under the
#: line, its bottom 1 px under to 1 px above. A picture where the disc's own margin puts it (72 px
#: from the top edge) is 108 px above the window of the cues at the top left and at the top right.
#: ``OUTWARD``: how far the ink may be past the line, towards the edge of the frame; ``INWARD``:
#: away from the edge.
OUTWARD, INWARD = 12, 44
SPREAD: Final = OUTWARD + INWARD
#: The distance (px) from the frame's edge of the margin of the disc (the usual one on 1080 lines),
#: which a cue at the bottom or at the top with no margin of its own sits at.
DISC_MARGIN: Final = 72
#: How far (s) the stamp of a picture and of its clearing may be from the cue's start and end.
#: MEASURED: 0.001 s at most. A track that is late by its offset is 1500 ms.
TIMING_TOLERANCE_S: Final = 0.1
#: The most entries of a palette (ids 0 to 254): the id 255 is left alone, which the decoder model
#: of some players keeps for itself. More than ``SEVERAL`` different opaque hues (Cb, Cr) over a
#: track say that its palettes are real ones: a track that keeps no style has one, the neutral grey
#: of its white letters and its black outline (MEASURED: 1; the ASS track, several hundred).
MAX_ENTRIES, MAX_ID, SEVERAL = 255, 254, 3
#: A letter is white when its chroma is within ``COLOUR_TOLERANCE`` of the neutral grey, and a
#: track "has no colour" when fewer than ``MIN_PIXELS`` of its pixels are not.
NEUTRAL: Final = (128, 128)


def _near(wanted: tuple[int, int], cb: int, cr: int) -> bool:
    return max(abs(wanted[0] - cb), abs(wanted[1] - cr)) <= COLOUR_TOLERANCE


def _pixels(picture: Picture, rgb: RGB) -> int:
    """How many opaque pixels of the picture's letters are of the color ``rgb``."""
    wanted = chroma(rgb)
    return sum(count for cb, cr, count in picture.colours if _near(wanted, cb, cr))


def _coloured_pixels(picture: Picture) -> int:
    """How many opaque pixels of the letters are not grey (white letters have none)."""
    return sum(count for cb, cr, count in picture.colours if not _near(NEUTRAL, cb, cr))


def _names(readings: Mapping[str, object]) -> str:
    return ", ".join(readings)


def _window(value: float, low: float, high: float) -> float:
    """How far ``value`` is outside ``low`` to ``high`` (0 inside)."""
    return max(low - value, value - high, 0.0)


def _gap(picture: Picture, where: str, frame: tuple[int, int] = FRAME) -> float:
    """How far (px) the picture is from where the file puts the cue ``where``: 0 when every
    anchored edge is inside its window. Plain arithmetic from the script's picture and margins:
    the frame is the script stretched by ``frame / SCRIPT`` in each direction.
    """
    width, height = frame
    scale = width / SCRIPT[0]
    left, top, right, bottom = (
        picture.x,
        picture.y,
        picture.x + picture.width,
        picture.y + picture.height,
    )
    centre = (left + right) / 2
    side = SIDE_TOLERANCE
    if where == LEFT:
        want = LEFT_MARGIN * scale
        return max(_window(left, want - side, want + side), _top(top, TOP_MARGIN * scale))
    if where == RIGHT:
        want = width - RIGHT_MARGIN * scale
        return max(_window(right, want - side, want + side), _top(top, TOP_MARGIN * scale))
    if where == POINT:
        at_x, at_y = POINT_AT[0] * scale, POINT_AT[1] * scale
        return max(
            _window(centre, at_x - side, at_x + side),
            _window((top + bottom) / 2, at_y - SPREAD, at_y + SPREAD),
        )
    if where == BOTH:
        return max(
            _top(top, DISC_MARGIN),
            _bottom(bottom, height),
            _window(centre, width / 2 - 2 * side, width / 2 + 2 * side),
        )
    return max(_bottom(bottom, height), _window(centre, width / 2 - 2 * side, width / 2 + 2 * side))


def _top(top: float, margin: float) -> float:
    return _window(top, margin - OUTWARD, margin + INWARD)


def _bottom(bottom: float, height: int) -> float:
    return _window(bottom, height - DISC_MARGIN - INWARD, height - DISC_MARGIN + OUTWARD)


def _counted(readings: Mapping[str, Reading]) -> Verdict:
    counts = {name: len(found.pictures) for name, found in readings.items()}
    objects = {name: {p.objects for p in found.pictures} for name, found in readings.items()}
    return Verdict(
        f"movie {_names(readings)}: {len(CUES)} pictures each, one object for each cue",
        all(count == len(CUES) for count in counts.values())
        and all(each == {1} for each in objects.values()),
        ", ".join(f"{name} {count}" for name, count in counts.items()),
    )


def _kept_colours(found: Reading) -> Verdict:
    ok, parts = len(found.pictures) == len(CUES), []
    for number, (picture, cue) in enumerate(zip(found.pictures, CUES, strict=False), 1):
        counts = [_pixels(picture, rgb) for rgb in cue.colours]
        ok &= all(count >= MIN_PIXELS for count in counts)
        parts.append(f"{number}: " + "/".join(str(count) for count in counts))
    return Verdict(
        f"movie ASS: the colors of the file, each color of a cue in its picture (at least"
        f" {MIN_PIXELS} px, Cb and Cr within {COLOUR_TOLERANCE})",
        ok,
        "; ".join(parts) or "no picture",
    )


def _kept_places(found: Reading) -> Verdict:
    gaps = [_gap(p, cue.where) for p, cue in zip(found.pictures, CUES, strict=False)]
    return Verdict(
        "movie ASS: each picture where the file puts it (top left and top right at the margins"
        " of the style, one at its point, the others at the bottom or covering both)",
        len(gaps) == len(CUES) and all(gap == 0 for gap in gaps),
        f"up to {max(gaps, default=999):.0f} px outside its window" if gaps else "no picture",
    )


def _together(found: Reading) -> Verdict:
    both = [p for p, cue in zip(found.pictures, CUES, strict=False) if cue.where == BOTH]
    half = FRAME[1] / 2
    ok = len(both) == 1 and both[0].objects == 1 and both[0].y < half < both[0].y + both[0].height
    return Verdict(
        "movie ASS: a cue at the top and a cue at the bottom shown together are one picture"
        " covering both",
        ok,
        f"{both[0].height} px tall, {both[0].objects} object(s)" if both else "no picture",
    )


def _palettes(readings: Mapping[str, Reading]) -> Verdict:
    ok = all(
        found.pictures and found.highest <= MAX_ID and found.entries <= MAX_ENTRIES
        for found in readings.values()
    )
    return Verdict(
        f"movie {_names(readings)}: palettes of at most {MAX_ENTRIES} entries, entry 255 unused",
        ok,
        ", ".join(
            f"{name} up to {found.entries} entries, highest {found.highest}"
            for name, found in readings.items()
        ),
    )


def _several(found: Reading) -> Verdict:
    return Verdict(
        f"movie ASS: palettes of several colors (more than {SEVERAL} opaque hues over the track)",
        found.colours > SEVERAL,
        str(found.colours),
    )


def _web(found: Reading) -> Verdict:
    ok, parts = len(found.pictures) == len(CUES), []
    for number, picture in enumerate(found.pictures, 1):
        coloured = _coloured_pixels(picture)
        gap = _gap(picture, BOTTOM)
        ok &= _pixels(picture, WHITE) >= MIN_PIXELS and coloured < MIN_PIXELS and gap == 0
        parts.append(f"{number}: {coloured} colored px, {gap:.0f} px outside")
    return Verdict(
        "movie VTT: white letters at the bottom centre, whatever the classes and the settings"
        " of the file say",
        ok,
        "; ".join(parts) or "no picture",
    )


def _off(found: Reading) -> list[float]:
    """How far (s) each picture is from its cue: the larger of the gaps of its start and of its
    clearing (a picture that is never cleared is 1e9 s off)."""
    return [
        max(abs(p.start - cue.start), abs((p.end if p.end is not None else 1e9) - cue.end))
        for p, cue in zip(found.pictures, CUES, strict=False)
    ]


def _timed(readings: Mapping[str, Reading]) -> Verdict:
    """Each picture shown at its cue's start and cleared at its end."""
    ok, parts = True, []
    for name, found in readings.items():
        off = _off(found)
        ok &= len(off) == len(CUES) and all(gap <= TIMING_TOLERANCE_S for gap in off)
        parts.append(f"{name} up to {max(off, default=1e9):.3f} s off")
    return Verdict(
        f"movie {_names(readings)}: each picture shown at its cue's start and cleared at its end"
        f" (within {TIMING_TOLERANCE_S} s)",
        ok,
        "; ".join(parts),
    )


def _delayed(found: Reading) -> Verdict:
    """The offset track: each picture shown and cleared at the times its cue says, which are not
    those its file gives (``EARLY_S`` earlier, ten times the tolerance)."""
    off = _off(found)
    return Verdict(
        f"movie OFFSET: each picture at the time its cue says, {EARLY_S:g} s after the time its"
        f" file gives (within {TIMING_TOLERANCE_S} s)",
        len(off) == len(CUES) and all(gap <= TIMING_TOLERANCE_S for gap in off),
        f"up to {max(off):.3f} s from the due time" if off else "no picture",
    )


def _forced(readings: Mapping[str, Reading]) -> Verdict:
    forced = readings.get("FORCED", NOTHING)
    others = {name: found for name, found in readings.items() if name != "FORCED"}
    stray = {name: found.flagged for name, found in others.items() if found.flagged}
    ok = forced.objects > 0 and forced.flagged == forced.objects and not stray
    return Verdict(
        "movie FORCED: the flag of a forced subtitle on every object of track 7, on none of the"
        f" {len(others)} other tracks",
        ok,
        f"FORCED {forced.flagged}/{forced.objects}; "
        + (", ".join(f"{name} {n}" for name, n in stray.items()) or "no other flagged"),
    )


def judge(readings: Mapping[str, Reading]) -> list[Verdict]:
    """Every check of the four tracks of the movie and of the three usual ones, by track name (the
    names of ``TRACKS`` and ``PLAIN``): ``readings`` are what the clip holds. A track that is
    missing reads as one with nothing in it, which fails the checks that ask for it.
    """
    everyone = {name: readings.get(name, NOTHING) for _, name in PLAIN} | {
        track.name: readings.get(track.name, NOTHING) for track in TRACKS
    }
    four = {track.name: everyone[track.name] for track in TRACKS}
    styled, plain_text = everyone["ASS"], {"VTT": everyone["VTT"], "FORCED": everyone["FORCED"]}
    return [
        _counted(four),
        _kept_colours(styled),
        _kept_places(styled),
        _together(styled),
        _several(styled),
        _palettes(four),
        _web(everyone["VTT"]),
        _timed({"ASS": styled, **plain_text}),
        _delayed(everyone["OFFSET"]),
        _forced(everyone),
    ]
