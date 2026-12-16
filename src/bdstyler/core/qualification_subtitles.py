"""The look of the qualification disc made with ``--subtitle-look`` (since 1.5.0), and the judge of
the pictures of its subtitles.

A disc whose subtitles have the look that release 1.5.0 lets the project choose: a **box** behind
the text (``DiscSettings.subtitle_box``, experimental), the **thick outline**, a **margin**, low or
high (the tool makes one disc of each: the margin is one setting for the whole disc), and a look
of its own for a track (``SubtitleTrack.color`` and ``size``): the English track of the movie, a
text track of the video, is yellow and larger than the French one. The German track of the movie
is a PGS track of the video, which the disc copies as it is, and the project asks it to be yellow
and large too: it must keep the pictures it has, and the plan must say so. **None of it was tried
on a player yet.**

The judge reads **the pictures that the written stream holds** and not the project: the objects
and the palette of each track that ``bdmvkit.pgs.decode`` (an implementation that shares no code
with the writer) reads back from the clip. It measures what each look changes in them: the share
of a picture that is the black of the box (the palette entry of black at the opacity 153), how
many opaque pixels the outline has beside those of the letters, how far the picture is from the
edges of the frame, the colour of the letters and the height of a single line. Its thresholds sit
beside it, each with the numbers it was set from; every one of them is written out here and not
read from the writer's tables (a test pins the numbers to those tables), so that a writer that
changes a number does not move the judge with it. A disc made with the default look fails it,
and a test says so.

Pure data and arithmetic on bytes: neither Qt, nor a process, nor ``bdmvkit``.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Final, NamedTuple

from bdstyler.models import (
    FPS_23_976,
    AudioMode,
    EncodingMode,
    Project,
    SubtitleColor,
    SubtitleMargin,
    SubtitleOutline,
    SubtitleSize,
    VideoFormat,
)

__all__ = [
    "FRAME",
    "KEYS",
    "LOOKS",
    "TRACKS",
    "Look",
    "Reading",
    "Shot",
    "Verdict",
    "configure",
    "judge",
    "look_of",
    "read",
]

#: The two discs of the variant, by the name that the tool is given.
KEYS: Final = ("low", "high")
#: The frame of the disc (the variant is 1080 only: ``--video-format 720`` is its own disc).
FRAME: Final = (1920, 1080)
#: The subtitle tracks of the movie as the clip holds them: PID (``0x1200`` and the next ones) and
#: name. The first is the French SRT file, the second the English text track of the video, the
#: third the German PGS track of the video.
TRACKS: Final = ((0x1200, "FR"), (0x1201, "EN"), (0x1202, "DE"))
#: Positions (from 0) of the movie's tracks that get a look of their own: the English one, which
#: takes it, and the German one, a PGS track that the disc copies, which does not.
ENGLISH, GERMAN = 1, 2


class Look(NamedTuple):
    """One of the two discs: the margin it sets and the distance (px) between the edge of the
    frame and the box that this margin gives, written out here: 60 and 120 on a 1080 disc.
    """

    key: str
    margin: SubtitleMargin
    gap: int


LOOKS: Final = {
    "low": Look("low", SubtitleMargin.LOW, 60),
    "high": Look("high", SubtitleMargin.HIGH, 120),
}


def look_of(key: str) -> Look:
    """The disc named ``key``; ``ValueError`` (that lists them) for any other."""
    try:
        return LOOKS[key]
    except KeyError:
        raise ValueError(
            f"unknown look of the subtitles {key!r}: the discs are {', '.join(KEYS)}"
        ) from None


def configure(project: Project, key: str) -> None:
    """The project of the disc ``key``: box, thick outline and the margin of the disc, the
    English track of the movie yellow and large, and the German track asked for the same (a PGS
    track that is copied keeps the pictures it has; the plan says so). ``ValueError`` if the
    project is not the plain disc of the tool, which the look is tried on alone.
    """
    look = look_of(key)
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
            "a disc with the look of its subtitles set does not go with music, an interlaced"
            " source, a copy, a cadence, a kept sound, a loudness setting or another video format:"
            " it is tried alone"
        )
    if len(film.subtitle_tracks) != len(TRACKS):
        raise ValueError(
            "the look of the subtitles needs a movie that has its three subtitle tracks"
        )
    disc.subtitle_box = True
    disc.subtitle_outline = SubtitleOutline.THICK
    disc.subtitle_margin = look.margin
    for position in (ENGLISH, GERMAN):
        track = film.subtitle_tracks[position]
        track.color, track.size = SubtitleColor.YELLOW, SubtitleSize.LARGE


# --------------------------------------------------------------------------- #
# What is read of a track
# --------------------------------------------------------------------------- #
#: The black of the box in the palette of the stream: black (Y 16, Cr and Cb 128) at the opacity
#: 153, the ninth of its fifteen levels (``DiscSettings.subtitle_box``, ``subtitles.BOX_OPACITY``).
BOX_ALPHA: Final = 153
BLACK_Y, BLACK_C = 16, 128
#: An entry is opaque from this opacity (the outline and the letters are at 255).
OPAQUE: Final = 250
#: Luma (Y) of an opaque entry: up to ``DARK`` is the outline's black, from ``LIGHT`` a letter's.
DARK, LIGHT = 20, 100

#: What ``bdmvkit.pgs.decode`` gives: per composition its PTS, its pictures (x, y, width, height,
#: one palette index per pixel) and its palette (index: Y, Cr, Cb, opacity).
Decoded = Sequence[
    tuple[int, Sequence[tuple[int, int, int, int, bytes]], Mapping[int, tuple[int, int, int, int]]]
]


class Shot(NamedTuple):
    """One picture of a track, as the stream holds it: where it is and what it is made of."""

    x: int
    y: int
    width: int
    height: int
    #: The share of its pixels that are the black of the box.
    box: float
    #: How many of its pixels are opaque and black (the outline), and opaque and light (letters).
    black: int
    light: int


@dataclass(frozen=True, slots=True)
class Reading:
    """What is read of one track: its pictures, and the colour of its letters (Y, Cr, Cb of the
    lightest opaque entry that its pictures use; ``None`` for a track that has none).
    """

    shots: tuple[Shot, ...]
    fill: tuple[int, int, int] | None


def read(decoded: Decoded) -> Reading:
    """The pictures of a track that ``bdmvkit.pgs.decode`` read back (the compositions that clear
    the screen have none)."""
    shots: list[Shot] = []
    lightest: tuple[int, int, int] | None = None
    for _, pictures, palette in decoded:
        for x, y, width, height, pixels in pictures:
            box = black = light = 0
            for index, count in Counter(pixels).items():
                luma, cr, cb, alpha = palette.get(index, (BLACK_Y, BLACK_C, BLACK_C, 0))
                if (alpha, luma, cr, cb) == (BOX_ALPHA, BLACK_Y, BLACK_C, BLACK_C):
                    box += count
                elif alpha >= OPAQUE:
                    if luma <= DARK:
                        black += count
                    elif luma >= LIGHT:
                        light += count
                    if lightest is None or luma > lightest[0]:
                        lightest = (luma, cr, cb)
            shots.append(Shot(x, y, width, height, box / max(1, width * height), black, light))
    return Reading(tuple(shots), lightest)


# --------------------------------------------------------------------------- #
# What the judge asks
# --------------------------------------------------------------------------- #
#: The share of a picture that is the box. MEASURED on the cues of the disc (Qt-free renderer, 1080,
#: every size): 0.42 to 0.68 with the box (the text and its thick outline cover the rest), 0.002 to
#: 0.006 without it (the soft edge of an outline has the same black at 153 in places). A track that
#: has the box has at least ``BOXED`` of every picture; a track that has none at most ``UNBOXED``.
BOXED, UNBOXED = 0.20, 0.05
#: Opaque outline pixels for one opaque pixel of letter, over a whole track. MEASURED: 1.05 to 1.11
#: with the usual outline (a size over 18), 2.00 to 2.31 with the thick one (over 10), the same at
#: the three sizes, with the box or without it. Between the two: at least ``THICK`` for a thick one,
#: under it for the usual one.
THICK: Final = 1.5
#: How far (px) the edge of the box may be from the margin that was asked: it sits exactly at it
#: (measured 60 and 120), and a picture is placed to the pixel.
EDGE_TOLERANCE: Final = 3
#: The title safe area, a share of the height of the frame: nothing of a picture may be nearer to
#: the edge (54 px on 1080).
SAFE_AREA: Final = 0.05
#: Cb of the letters: 128 for white, about 24 for yellow (#FFE600); a letter is white from
#: ``WHITE_CB`` and yellow up to ``YELLOW_CB``.
WHITE_CB, YELLOW_CB = 120, 60
#: How much taller a picture of a single line of the large track must be than that of the normal
#: one. MEASURED with the box (its height is the line and its padding): 1.21 (119 px against 98).
LARGER: Final = 1.1


class Verdict(NamedTuple):
    """One check: what it asks, whether the pictures answer it, and what was measured."""

    name: str
    ok: bool
    detail: str


def _spread(values: Sequence[float], unit: str, digits: int = 0) -> str:
    low, high = min(values), max(values)
    text = f"{low:.{digits}f}" if low == high else f"{low:.{digits}f} to {high:.{digits}f}"
    return text + unit


def _edges(reading: Reading, height: int) -> tuple[list[int], list[int]]:
    """How far each picture is from the bottom edge of the frame (the ones in its lower half), and
    from the top edge (the ones in its upper half)."""
    bottom = [height - (shot.y + shot.height) for shot in reading.shots if _lower(shot, height)]
    top = [shot.y for shot in reading.shots if not _lower(shot, height)]
    return bottom, top


def _lower(shot: Shot, height: int) -> bool:
    return shot.y + shot.height / 2 > height / 2


def _ratio(reading: Reading) -> float:
    return sum(shot.black for shot in reading.shots) / max(1, sum(s.light for s in reading.shots))


def _boxes(readings: Mapping[str, Reading]) -> Verdict:
    shares = {name: [shot.box for shot in found.shots] for name, found in readings.items()}
    ok = all(values and min(values) >= BOXED for values in shares.values())
    detail = "; ".join(
        f"{name} {_spread([100 * share for share in values], ' %', 1)}"
        if values
        else f"{name}: no picture"
        for name, values in shares.items()
    )
    return Verdict(
        f"movie {', '.join(readings)}: a box behind the text, at least {BOXED:.0%} of each picture",
        ok,
        detail,
    )


def _outlines(readings: Mapping[str, Reading]) -> Verdict:
    ratios = {name: _ratio(found) for name, found in readings.items()}
    return Verdict(
        f"movie {', '.join(readings)}: the thick outline, at least {THICK:g} outline pixels for"
        " one of the letters",
        all(ratio >= THICK for ratio in ratios.values()),
        "; ".join(f"{name} {ratio:.2f}" for name, ratio in ratios.items()),
    )


def _margin(
    readings: Mapping[str, Reading], look: Look, frame: tuple[int, int], at_top: Sequence[str]
) -> Verdict:
    """Every picture sits where the margin puts it: the box (its edge is the picture's) is
    ``look.gap`` px from the bottom edge of the frame, or from the top edge for the pictures of the
    upper half, and no nearer than the title safe area. The tracks ``at_top`` must have a picture
    there (the French track has a cue at the top, ``{\\an8}``), or its margin would not be judged.
    """
    safe = round(SAFE_AREA * frame[1])
    ok, parts = True, []
    for name, found in readings.items():
        bottom, top = _edges(found, frame[1])
        for side, gaps, needed in (("bottom", bottom, True), ("top", top, name in at_top)):
            if gaps:
                ok &= all(abs(gap - look.gap) <= EDGE_TOLERANCE and gap >= safe for gap in gaps)
                parts.append(f"{name} {side} {_spread(gaps, ' px')}")
            elif needed:
                ok = False
                parts.append(f"{name} {side}: no picture")
    return Verdict(
        f"movie {', '.join(readings)}: the margin, {look.gap} ±{EDGE_TOLERANCE} px between the"
        f" box and the edge of the picture ({look.key}), inside the title safe area ({safe} px)",
        ok,
        "; ".join(parts),
    )


def _colours(first: Reading, second: Reading) -> Verdict:
    cbs = (first.fill[2] if first.fill else None, second.fill[2] if second.fill else None)
    ok = cbs[0] is not None and cbs[0] >= WHITE_CB and cbs[1] is not None and cbs[1] <= YELLOW_CB
    return Verdict(
        "movie: track 1 white and track 2 yellow (Cb of the letters 128, then about 24)",
        ok,
        "no letters read" if None in cbs else f"track 1 Cb {cbs[0]}, track 2 Cb {cbs[1]}",
    )


def _larger(first: Reading, second: Reading) -> Verdict:
    heights = [min((s.height for s in found.shots), default=0) for found in (first, second)]
    ratio = heights[1] / heights[0] if heights[0] else 0.0
    return Verdict(
        f"movie: track 2 larger than track 1, a line {LARGER:g} times as tall at least",
        ratio >= LARGER,
        f"a line is {heights[1]} px against {heights[0]} px: {ratio:.2f} times",
    )


def _kept(reading: Reading) -> Verdict:
    boxes = [shot.box for shot in reading.shots]
    ok = (
        bool(boxes)
        and max(boxes) <= UNBOXED
        and _ratio(reading) < THICK
        and reading.fill is not None
        and reading.fill[2] >= WHITE_CB
    )
    return Verdict(
        "movie DE (track 3, a PGS track of the video): as it was made, with no box, the usual"
        " outline and white letters, whatever the project asked for it",
        ok,
        "no picture read"
        if not boxes
        else f"box {100 * max(boxes):.1f} %, outline {_ratio(reading):.2f}, "
        + ("no letters" if reading.fill is None else f"Cb {reading.fill[2]}"),
    )


def judge(
    french: Reading,
    english: Reading,
    german: Reading,
    look: Look,
    frame: tuple[int, int] = FRAME,
) -> list[Verdict]:
    """Every check of the pictures of the three tracks of the movie, for the disc ``look``: the
    French and the English ones have the box, the thick outline and the margin, the English one is
    yellow and larger than the French one, which is white, and the German one is as it was made.
    """
    drawn = {TRACKS[0][1]: french, TRACKS[1][1]: english}
    return [
        _boxes(drawn),
        _outlines(drawn),
        _margin(drawn, look, frame, at_top=[TRACKS[0][1]]),
        _colours(french, english),
        _larger(french, english),
        _kept(german),
    ]
