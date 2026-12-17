"""The picture tracks of the qualification disc made with ``--bitmap-subtitles`` (since 1.5.0), and
the judge of what the written disc holds of them.

A disc whose movie has two subtitle tracks that are **pictures**, as a DVD and a TV recording have
them (``dvd_subtitle``, the VobSub of a DVD, 720 x 480, and ``dvb_subtitle``, 720 x 576), which
BDStyler **converts** to Blu-ray PGS when it writes the disc: ffmpeg decodes them and stretches
their canvas over the picture, each picture gets a palette of its own of up to 254 colors, and the
stream is written with the timestamps of the decoder model. The tool makes both tracks from the six
cues below (``tools/qualification_bitmap.py``: drawn by the renderer without Qt, in four colors,
one cue at the top of the picture and one with a mark in each corner of the canvas, encoded by
ffmpeg's own ``dvdsub`` and ``dvbsub`` encoders). **None of it was tried on a player yet**: palettes
of several colors, pictures scaled up from 480 and 576 lines and an object as big as the picture
are new to a Blu-ray player, and what was tried of the decoding is the output of ffmpeg's own
encoders, not a real DVD or a real recording.

The judge reads **the pictures that the written stream holds**, as ``bdmvkit.pgs.decode`` (an
implementation that shares no code with the writer) reads them back from the clip, and asks of each
track: one picture for each cue; each picture **where its source is**, stretched over the whole
frame by plain arithmetic (the 720 x 480 or 720 x 576 canvas of the source on 1920 x 1080: nothing
of the writer's geometry is used here); the **colour** of its letters that of the cue; the stamps
of its composition and of its clearing within a tenth of a second of the cue; and a palette of at
most 255 entries, the entry 255 left alone. Its thresholds sit beside it, each with the numbers it
was set from; they are written out here and not read from the writer. A disc made without the two
tracks fails it, and a test says so.

Pure data and arithmetic on bytes: neither Qt, nor a process, nor ``bdmvkit``.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Final, NamedTuple

from bdstyler.core.qualification_subtitles import Verdict
from bdstyler.models import (
    FPS_23_976,
    AudioMode,
    EncodingMode,
    Project,
    VideoFormat,
)

__all__ = [
    "CUES",
    "FRAME",
    "TRACKS",
    "Cue",
    "Picture",
    "Reading",
    "Track",
    "Verdict",
    "chroma",
    "configure",
    "judge",
    "read",
    "stretched",
]

#: The frame of the disc (the variant is 1080 only: ``--video-format 720`` is its own disc).
FRAME: Final = (1920, 1080)


class Track(NamedTuple):
    """A picture track of the movie: its PID in the clip (the fourth and fifth subtitle tracks of
    the movie get ``0x1203`` and ``0x1204``), its name, the codec of the source it comes from and
    the canvas that source was made for (px).
    """

    pid: int
    name: str
    codec: str
    canvas: tuple[int, int]


TRACKS: Final = (
    Track(0x1203, "DVD", "dvd_subtitle", (720, 480)),
    Track(0x1204, "DVB", "dvb_subtitle", (720, 576)),
)
#: Positions (from 0) of the picture tracks among the subtitle tracks of the movie, which are the
#: French SRT file, the English text track, the German PGS track, then these two.
FIRST = 3
#: Where the picture of a cue is: at the bottom of the canvas (the usual place), at the top
#: (``{\an8}``), or with a mark of its own near each corner of the canvas besides the text.
BOTTOM, TOP, CORNERS = "bottom", "top", "corners"
YELLOW, CYAN, RED, WHITE = (255, 255, 0), (0, 255, 255), (255, 0, 0), (255, 255, 255)


class Cue(NamedTuple):
    """One subtitle of a picture track: when it is shown (s), the color of its letters (R, G, B)
    and where its picture is. The text is the tool's: each cue says its own number and time.
    """

    start: float
    end: float
    fill: tuple[int, int, int]
    where: str


#: The six cues of each track, 6 s apart and 4 s long (three times what two screens need to be
#: apart): the first at 0:05 like the first of the other tracks of the movie, all inside the 40 s of
#: the short disc. The last has the marks of the corners, so that its picture is as big as the
#: canvas: the biggest object that the disc can hold.
CUES: Final = (
    Cue(5.0, 9.0, YELLOW, BOTTOM),
    Cue(11.0, 15.0, CYAN, BOTTOM),
    Cue(17.0, 21.0, RED, TOP),
    Cue(23.0, 27.0, WHITE, BOTTOM),
    Cue(29.0, 33.0, YELLOW, BOTTOM),
    Cue(35.0, 39.0, CYAN, CORNERS),
)


def chroma(rgb: tuple[int, int, int]) -> tuple[int, int]:
    """(Cb, Cr) of a colour, BT.709 studio range: what a Blu-ray palette holds of its hue. Written
    out here and not read from the writer (a test pins it to the writer's)."""
    red, green, blue = (value / 255 for value in rgb)
    luma = 0.2126 * red + 0.7152 * green + 0.0722 * blue
    return round(128 + 224 * (blue - luma) / 1.8556), round(128 + 224 * (red - luma) / 1.5748)


def configure(project: Project) -> None:
    """Checks that ``project`` is the disc of the picture tracks: the movie has its five subtitle
    tracks, the last two the DVD and the DVB tracks of its source, ticked. ``ValueError`` if not,
    or if the project is not the plain disc of the tool, which these tracks are tried on alone.
    """
    disc = project.disc
    film = project.titles[0]
    if (
        len(project.titles) != 2
        or project.menus[0].music is not None
        or disc.video_format is not VideoFormat.HD_1080
        or disc.frame_rate != FPS_23_976
        or disc.normalize_loudness
        or any(title.encoding is EncodingMode.REMUX for title in project.titles)
        or any(track.audio_mode is AudioMode.KEEP for track in film.audio_tracks)
    ):
        raise ValueError(
            "a disc with picture subtitle tracks does not go with music, an interlaced source, a"
            " copy, a cadence, a kept sound, a loudness setting or another video format: it is"
            " tried alone"
        )
    codecs = {stream.index: stream.codec for stream in film.media.subtitles} if film.media else {}
    picture = film.subtitle_tracks[FIRST:]
    if len(picture) != len(TRACKS) or any(
        not track.enabled or codecs.get(track.stream_index or -1) != wanted.codec
        for track, wanted in zip(picture, TRACKS, strict=True)
    ):
        raise ValueError(
            "the picture tracks need a movie whose subtitle tracks 4 and 5 are a ticked DVD track"
            " and a ticked DVB track"
        )


# --------------------------------------------------------------------------- #
# What is read of a track
# --------------------------------------------------------------------------- #
#: An entry is opaque from this opacity (the letters and their outline are at 255); a letter is not
#: the black of the outline (Y 16) from this luma (red, the darkest letter, is at 63).
OPAQUE: Final = 250
LETTER: Final = 40

#: What ``bdmvkit.pgs.decode`` gives: per composition its PTS (90 kHz), its pictures (x, y, width,
#: height, one palette index per pixel) and its palette (index: Y, Cr, Cb, opacity).
Decoded = Sequence[
    tuple[int, Sequence[tuple[int, int, int, int, bytes]], Mapping[int, tuple[int, int, int, int]]]
]


class Picture(NamedTuple):
    """One picture of a track, as the stream holds it: when it is shown and when the next
    composition clears it (s; ``None`` if nothing follows), where it is, and the (Cb, Cr) of its
    letters (``None`` for a picture that has no opaque letter).
    """

    start: float
    end: float | None
    x: int
    y: int
    width: int
    height: int
    fill: tuple[int, int] | None


@dataclass(frozen=True, slots=True)
class Reading:
    """What is read of one track: its pictures; how many different opaque colors its palettes
    hold; the highest entry that a palette defines or a picture uses; the most entries that one
    palette defines.
    """

    pictures: tuple[Picture, ...]
    colours: int
    highest: int
    entries: int


def read(decoded: Decoded, origin: float = 0.0) -> Reading:
    """The pictures of a track that ``bdmvkit.pgs.decode`` read back, their times counted from
    ``origin`` (s: the start of the picture of the clip); the compositions that clear the screen
    have none, and each ends the picture that precedes it. The color of the letters of a picture is
    that of the opaque entry that has most of its pixels, outside the outline's black.
    """
    compositions = list(decoded)
    pictures: list[Picture] = []
    colours: set[tuple[int, int, int]] = set()
    highest = entries = 0
    for number, (pts, objects, palette) in enumerate(compositions):
        entries = max(entries, len(palette))
        highest = max([highest, *palette])
        colours.update((y, cr, cb) for y, cr, cb, alpha in palette.values() if alpha >= OPAQUE)
        end = (
            compositions[number + 1][0] / 90000 - origin if number + 1 < len(compositions) else None
        )
        for x, y, width, height, pixels in objects:
            counts = Counter(pixels)
            highest = max([highest, *counts])
            letters = {
                index: count
                for index, count in counts.items()
                if palette.get(index, (0, 0, 0, 0))[3] >= OPAQUE and palette[index][0] > LETTER
            }
            fill = None
            if letters:
                _, cr, cb, _ = palette[max(letters, key=lambda index: letters[index])]
                fill = (cb, cr)
            pictures.append(Picture(pts / 90000 - origin, end, x, y, width, height, fill))
    return Reading(tuple(pictures), len(colours), highest, entries)


def stretched(
    picture: Picture, canvas: tuple[int, int], frame: tuple[int, int] = FRAME
) -> tuple[float, float, float, float]:
    """Where the picture of a source made for ``canvas`` lands when the canvas is stretched over
    the whole ``frame``: its (left, top, right, bottom) there. Plain arithmetic, nothing of the
    writer's."""
    scale_x, scale_y = frame[0] / canvas[0], frame[1] / canvas[1]
    return (
        picture.x * scale_x,
        picture.y * scale_y,
        (picture.x + picture.width) * scale_x,
        (picture.y + picture.height) * scale_y,
    )


# --------------------------------------------------------------------------- #
# What the judge asks
# --------------------------------------------------------------------------- #
#: How far (px) each edge of a picture may be from where its source puts it. MEASURED on a disc
#: (ffmpeg 6.1.1, 6 pictures of each track, 4 edges): at most 1.7 px, from the soft edge of the
#: scaled letters. A picture stretched over the wrong area is hundreds of pixels off (the 4:3 area
#: of a 16:9 frame starts 240 px in), one that is not stretched at all, more.
POSITION_TOLERANCE: Final = 24
#: How far (levels of Cb and of Cr) the letters of a picture may be from the color of their cue.
#: MEASURED: 0 on the DVD track, up to 10 on the DVB one (ffmpeg's encoder maps the colors of a cue
#: to a palette of its own). The four colors are 102 levels apart at the nearest (yellow and red).
COLOUR_TOLERANCE: Final = 30
#: How far (s) the stamp of a picture and of its clearing may be from the cue's start and end.
#: MEASURED: 0.007 s at most (the DVD counts the length of a cue in units of 11.4 ms, so its ends
#: come early), 0 for the starts and on DVB. A track that is late as a whole is hundreds of ms.
TIMING_TOLERANCE_S: Final = 0.1
#: The most entries of a palette (ids 0 to 254): the id 255 is left alone, which the decoder model
#: of some players keeps for itself (MEASURED: 255 entries and the id 254 at most, on both tracks).
#: More than ``SEVERAL`` different opaque colors over a track say that its palettes are real ones
#: (a VobSub has four; MEASURED: 511 on the DVD track, 796 on the DVB one).
MAX_ENTRIES, MAX_ID, SEVERAL = 255, 254, 3


def _names(readings: Mapping[str, Reading]) -> str:
    return ", ".join(readings)


def _counted(readings: Mapping[str, Reading]) -> Verdict:
    counts = {name: len(found.pictures) for name, found in readings.items()}
    return Verdict(
        f"movie {_names(readings)}: {len(CUES)} pictures each, one for each cue",
        all(count == len(CUES) for count in counts.values()),
        ", ".join(f"{name} {count}" for name, count in counts.items()),
    )


def _placed(readings: Mapping[str, Reading], sources: Mapping[str, Reading]) -> Verdict:
    ok, parts = True, []
    for track in TRACKS:
        found, source = readings[track.name].pictures, sources[track.name].pictures
        if len(found) != len(source):
            ok = False
            parts.append(f"{track.name}: {len(found)} pictures against {len(source)} made")
            continue
        off = [
            max(abs(a - b) for a, b in zip((p.x, p.y, p.x + p.width, p.y + p.height),
                                           stretched(s, track.canvas), strict=True))
            for p, s in zip(found, source, strict=True)
        ]  # fmt: skip
        ok &= all(gap <= POSITION_TOLERANCE for gap in off)
        parts.append(f"{track.name} up to {max(off, default=0):.0f} px off")
    return Verdict(
        f"movie {_names(readings)}: each picture where its source is, the canvas stretched over"
        f" the whole frame (within {POSITION_TOLERANCE} px)",
        ok,
        "; ".join(parts),
    )


def _coloured(readings: Mapping[str, Reading]) -> Verdict:
    ok, parts = True, []
    for name, found in readings.items():
        off = [
            max(abs(a - b) for a, b in zip(picture.fill, chroma(cue.fill), strict=True))
            if picture.fill is not None
            else 999
            for picture, cue in zip(found.pictures, CUES, strict=False)
        ]
        ok &= len(off) == len(CUES) and all(gap <= COLOUR_TOLERANCE for gap in off)
        parts.append(f"{name} up to {max(off, default=999)} levels off")
    return Verdict(
        f"movie {_names(readings)}: the letters of each picture are the color of their cue"
        f" (Cb and Cr within {COLOUR_TOLERANCE})",
        ok,
        "; ".join(parts),
    )


def _several(readings: Mapping[str, Reading]) -> Verdict:
    return Verdict(
        f"movie {_names(readings)}: palettes of several colors (more than {SEVERAL} opaque ones"
        " over the track)",
        all(found.colours > SEVERAL for found in readings.values()),
        ", ".join(f"{name} {found.colours}" for name, found in readings.items()),
    )


def _timed(readings: Mapping[str, Reading]) -> Verdict:
    ok, parts = True, []
    for name, found in readings.items():
        off = [
            max(abs(picture.start - cue.start), abs((picture.end or 1e9) - cue.end))
            for picture, cue in zip(found.pictures, CUES, strict=False)
        ]
        ok &= len(off) == len(CUES) and all(gap <= TIMING_TOLERANCE_S for gap in off)
        parts.append(f"{name} up to {max(off, default=1e9):.3f} s off")
    return Verdict(
        f"movie {_names(readings)}: each picture shown at its cue's start and cleared at its end"
        f" (within {TIMING_TOLERANCE_S} s)",
        ok,
        "; ".join(parts),
    )


def _palettes(readings: Mapping[str, Reading]) -> Verdict:
    ok = all(
        found.highest <= MAX_ID and found.entries <= MAX_ENTRIES for found in readings.values()
    )
    return Verdict(
        f"movie {_names(readings)}: palettes of at most {MAX_ENTRIES} entries, entry 255 unused",
        ok,
        ", ".join(
            f"{name} up to {found.entries} entries, highest {found.highest}"
            for name, found in readings.items()
        ),
    )


def judge(readings: Mapping[str, Reading], sources: Mapping[str, Reading]) -> list[Verdict]:
    """Every check of the pictures of the two picture tracks of the movie, by track name (the keys
    of ``TRACKS``): ``readings`` are what the clip holds, ``sources`` what the tool made before
    ffmpeg encoded it (at the canvas of each track, which the positions are judged against).
    """
    return [
        _counted(readings),
        _placed(readings, sources),
        _coloured(readings),
        _several(readings),
        _timed(readings),
        _palettes(readings),
    ]
