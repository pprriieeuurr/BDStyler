"""The time offset of a PGS track that is copied from the video (release 1.5.0).

A copied track keeps its pictures, windows and palettes as they are (``pgs.rewrite_pgs``); to
shift it in time only the **presentation time of each display set** changes: the instant of its
composition segment, from which ``pgs._retimed`` works out every other time of the set (decoding,
window, palette, objects, end) as it does for a track that is not shifted. :func:`shift_sets` moves
that instant (onto the clock of the clip first, for a track that ffmpeg counted otherwise, then by
the offset) and decides which sets must go:

* a set that falls before the start of the video (a time below 0) is dropped — a
  composition cannot be shown before the stream starts; a screen that the offset makes start
  before 0 is thus lost whole, where a screen drawn from a text is shown from 0 (the difference is
  stated in the guide);
* but the screen that the video itself shows from its first picture, its track starting before it
  (still on at 0 before any offset), is shown from 0 with an offset of 0 or later: the sets of its
  epoch before 0, from the last one that a decoder can start from, are presented at 0;
* so is every set of the **normal** kind that follows a dropped set, up to the next set that a
  decoder can start from (an epoch start, or an acquisition point): the clearing that follows a
  dropped screen would show nothing, and an update of the objects of a dropped screen shows an
  object that was never defined;
* with a positive shift and a known end of the video, a set that falls at or after it is dropped
  (the clip is cut there anyway: this is what makes the count of what the shift pushed out
  true).

Sets are the ``(type, PTS, payload)`` tuples that :func:`bdstyler.bdmv.pgs._read` gives, in
90 kHz ticks. The codes below are those of the stream, pinned to ``pgs.py`` by a test (this module
does not import it).
"""

from __future__ import annotations

from collections.abc import Sequence

from bdstyler.i18n import tr, trn

__all__ = [
    "TICKS_PER_MS",
    "Segment",
    "has_objects",
    "is_opening",
    "lost_note",
    "shift_sets",
    "shifted_suffix",
]

#: Segment types and the states of a composition: what the stream writes.
_PCS, _ODS = 0x16, 0x15
_NORMAL = 0x00
#: Ticks of the 90 kHz clock in a millisecond.
TICKS_PER_MS = 90
_STATE = 7  # offset, in the payload of a composition, of its state
_PALETTE_ONLY = 8  # offset, in the payload of a composition, of its palette update flag
_OBJECTS = 10  # offset, in the payload of a composition, of its number of objects

Segment = tuple[int, int, bytes]  # type, PTS (90 kHz), payload


def has_objects(display_set: Sequence[Segment]) -> bool:
    """True if the set brings at least one object (an object segment, not a clearing)."""
    return any(kind == _ODS for kind, _pts, _payload in display_set)


def is_opening(display_set: Sequence[Segment]) -> bool:
    """True if the set is an empty composition at 0 s: what opens a stream that must start at 0
    (the empty composition that ``pgs.write_pgs`` writes first)."""
    kind, pts, payload = display_set[0]
    return kind == _PCS and pts == 0 and payload[_OBJECTS] == 0


def shift_sets(
    sets: Sequence[Sequence[Segment]],
    ticks: int,
    end_ticks: int | None = None,
    *,
    base_ticks: int = 0,
) -> tuple[list[list[Segment]], int]:
    """The display sets ``sets`` moved by ``base_ticks`` onto the clock of the video, then shifted
    by ``ticks`` (positive: later), without the ones that this takes out of the video (see the
    module), and how many screens the shift lost: the sets with an object that the video would
    show without it. ``end_ticks``: the end of the video, when it is known; only a set that the
    shift moved there is counted, a set that was already past it is dropped without a word (as
    it is cut without a word when the track is not shifted). Without a move or a shift, and with
    no set before 0, the sets come back as they are.
    """
    if not ticks and not base_ticks and all(each[0][1] >= 0 for each in sets):
        return [list(each) for each in sets], 0
    unshifted = [each[0][1] + base_ticks for each in sets]
    on = _on_at_start(sets, unshifted)
    for position in on:
        unshifted[position] = 0
    times = [each[0][1] + base_ticks + ticks for each in sets]
    if ticks >= 0:
        for position in on:
            times[position] = max(times[position], 0)
    kept = _inside(sets, times, end_ticks if ticks else None)
    lost = 0
    if ticks:
        there = set(kept)
        # at 0, the video shows one screen: the last of its sets that brings an object
        covered = set([position for position in on if has_objects(sets[position])][:-1])
        lost = sum(
            1
            for position in _inside(sets, unshifted, None)
            if position not in there
            and position not in covered
            and has_objects(sets[position])
            and (end_ticks is None or unshifted[position] < end_ticks)
        )
    moved = []
    for k in kept:
        move = times[k] - sets[k][0][1]
        moved.append([(kind, pts + move, body) for kind, pts, body in sets[k]])
    return moved, lost


def _on_at_start(sets: Sequence[Sequence[Segment]], times: Sequence[int]) -> range:
    """The places of the screen that the video shows from its first picture, its sets before 0
    (their times in ``times``): from the last one that a decoder can start from, when what they
    compose is still on at 0."""
    before = 0
    while before < len(sets) and times[before] < 0:
        before += 1
    start = next((k for k in reversed(range(before)) if sets[k][0][2][_STATE] != _NORMAL), None)
    if start is None:
        return range(0)
    # an update of the palette alone changes nothing of what is on the screen
    shown = next(
        (sets[k][0][2] for k in reversed(range(start, before)) if not sets[k][0][2][_PALETTE_ONLY]),
        sets[start][0][2],
    )
    if not shown[_OBJECTS]:
        return range(0)
    if before < len(sets) and times[before] == 0:
        payload = sets[before][0][2]  # at 0, what was on is cleared, or another epoch starts
        if not payload[_OBJECTS] or payload[_STATE] != _NORMAL:
            return range(0)
    return range(start, before)


def _inside(
    sets: Sequence[Sequence[Segment]], times: Sequence[int], end_ticks: int | None
) -> list[int]:
    """The places in ``sets`` of those that are in the video, presented at ``times``."""
    found: list[int] = []
    dropping = False  # inside what follows a dropped set, up to a set to start from
    for position, display_set in enumerate(sets):
        kind, _pts, payload = display_set[0]
        if kind == _PCS and payload[_STATE] != _NORMAL:
            dropping = False
        at = times[position]
        if at < 0 or (end_ticks is not None and at >= end_ticks) or dropping:
            dropping = True
            continue
        found.append(position)
    return found


def shifted_suffix(offset_ms: int) -> str:
    """The part of the name of the file of a track shifted by ``offset_ms`` that tells it: nothing
    for 0 (the name that a copied track has always had), else the way and the amount."""
    if offset_ms == 0:
        return ""
    return f"-{'p' if offset_ms > 0 else 'm'}{abs(offset_ms)}"


def lost_note(film: int, track: int, language: str, offset_ms: int, count: int) -> str:
    """The warning that the offset of a copied track took ``count`` of its screens out of the
    video: the track is named as the steps of the compilation name it."""
    name = tr("Sous-titres du film {film}, piste {track} ({language})").format(
        film=film, track=track, language=language
    )
    detail = trn(
        "{count} écran repoussé hors de la vidéo par le décalage de {offset:+d} ms : non gravé",
        "{count} écrans repoussés hors de la vidéo par le décalage de {offset:+d} ms : non gravés",
        count,
    ).format(count=count, offset=offset_ms)
    return tr("{name} : {detail}").format(name=name, detail=detail)
