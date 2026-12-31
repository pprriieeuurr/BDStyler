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
* but the screen on at 0 of a track that starts before the video is shown from 0 with an offset of
  0 or later (the one on at the first picture, or the one that a later offset brings there): the
  sets before 0, from the last one that a decoder can start from, are presented at 0, only the
  composition that the screen is showing. They are kept, composing nothing, when no screen is on at
  0 but a later set of their epoch composes an object, which they may define;
* so is every set of the **normal** kind that follows a dropped set, up to the next set that a
  decoder can start from (an epoch start, or an acquisition point): the clearing that follows a
  dropped screen would show nothing, and an update of the objects of a dropped screen shows an
  object that was never defined;
* an epoch whose start is left out is started by the first set written from it, which a decoder
  can start from;
* with a positive shift and a known end of the video, a set that falls at or after it is dropped
  (the clip is cut there anyway: this is what makes the count of what the shift pushed out
  true).

Sets are the ``(type, PTS, payload)`` tuples that :func:`bdstyler.bdmv.pgs._read` gives, in
90 kHz ticks. The codes below are those of the stream, pinned to ``pgs.py`` by a test (this module
does not import it).
"""

from __future__ import annotations

from collections.abc import Sequence
from itertools import takewhile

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
_NORMAL, _EPOCH_START = 0x00, 0x80
#: Ticks of the 90 kHz clock in a millisecond.
TICKS_PER_MS = 90
_STATE = 7  # offset, in the payload of a composition, of its state
_PALETTE_ONLY = 8  # offset, in the payload of a composition, of its palette update flag
_OBJECTS = 10  # offset, in the payload of a composition, of its number of objects

Segment = tuple[int, int, bytes]  # type, PTS (90 kHz), payload


def has_objects(display_set: Sequence[Segment]) -> bool:
    """True if the set brings at least one object (an object segment, not a clearing)."""
    return any(kind == _ODS for kind, _pts, _payload in display_set)


def _appears(sets: Sequence[Sequence[Segment]], position: int) -> bool:
    """True if the set at ``position`` makes a screen appear: it brings an object, or composes one
    where the screen showed none (an object that an earlier set defined, composed again)."""
    if has_objects(sets[position]):
        return True
    composition = sets[position][0][2]
    if composition[_PALETTE_ONLY] or not composition[_OBJECTS]:
        return False
    before = next(  # what the screen showed
        (sets[k][0][2] for k in reversed(range(position)) if not sets[k][0][2][_PALETTE_ONLY]),
        None,
    )
    return before is None or not before[_OBJECTS]


def is_opening(display_set: Sequence[Segment]) -> bool:
    """True if the set is an empty composition at 0 s that starts an epoch: what opens a stream
    that must start at 0 (the one that ``pgs.write_pgs`` writes first)."""
    kind, pts, payload = display_set[0]
    return kind == _PCS and pts == 0 and payload[_STATE] == _EPOCH_START and not payload[_OBJECTS]


def shift_sets(
    sets: Sequence[Sequence[Segment]],
    ticks: int,
    end_ticks: int | None = None,
    *,
    base_ticks: int = 0,
) -> tuple[list[list[Segment]], int]:
    """The display sets ``sets`` moved by ``base_ticks`` onto the clock of the video, then shifted
    by ``ticks`` (positive: later), without the ones that this takes out of the video (see the
    module), and how many screens the shift lost: the sets that make one appear
    (:func:`_appears`) in what the video would show without it, and are left out. ``end_ticks``:
    the end of the video, when it is known; only a set that the shift moved there is counted, a
    set that was already past it is dropped without a word (as it is cut without a word when the
    track is not shifted). Without a move or a shift, and with no set before 0, the sets come
    back as they are.
    """
    if not ticks and not base_ticks and all(each[0][1] >= 0 for each in sets):
        return [list(each) for each in sets], 0
    moved = [each[0][1] + base_ticks for each in sets]  # without the shift
    early, on = _at_start(sets, moved)
    times = [each + ticks for each in moved]
    # a later shift moves what is on at 0 with the rest; an earlier one takes it before the video
    kept_early, kept_on = _at_start(sets, times) if ticks >= 0 else (range(0), range(0))
    for position in kept_early:
        times[position] = 0
    kept = _inside(sets, times, end_ticks if ticks else None)
    lost = 0
    if ticks:
        for position in early:
            moved[position] = 0
        # what the video shows without the shift: the screen on at its first picture, one whatever
        # updated it (the last of its sets that makes one appear), and what comes in it after
        shown = [k for k in early if _appears(sets, k)][-1:] if on else []
        shown += [k for k in _inside(sets, moved, None) if k not in early]
        there = set(kept)
        lost = sum(
            1
            for k in shown
            if k not in there and _appears(sets, k) and (end_ticks is None or moved[k] < end_ticks)
        )
    return _written(sets, times, kept, set(kept_early) - set(kept_on)), lost


def _at_start(sets: Sequence[Sequence[Segment]], times: Sequence[int]) -> tuple[range, range]:
    """What the video needs of the sets before 0 (their times in ``times``), presented at 0:
    ``(kept, on)``. ``kept`` goes from the last one that a decoder can start from to the last one
    before 0; ``on``, the end of it, composes the screen that is on at 0. Both are empty when no
    screen is on at 0 and no later set of the epoch composes an object, which these may define."""
    before = 0
    while before < len(sets) and times[before] < 0:
        before += 1
    start = next((k for k in reversed(range(before)) if sets[k][0][2][_STATE] != _NORMAL), None)
    if start is None:
        return range(0), range(0)
    # the screen is that of the last composition: an update of the palette alone changes nothing
    last = next(
        (k for k in reversed(range(start, before)) if not sets[k][0][2][_PALETTE_ONLY]), start
    )
    at_zero = next(  # a composition at 0 takes its place, unless it updates what is on
        (
            sets[k][0][2]
            for k in range(before, len(sets))
            if times[k] == 0 and not sets[k][0][2][_PALETTE_ONLY]
        ),
        None,
    )
    shows = sets[last][0][2][_OBJECTS] and (
        at_zero is None or (at_zero[_OBJECTS] and at_zero[_STATE] == _NORMAL)
    )
    later = takewhile(lambda k: sets[k][0][2][_STATE] == _NORMAL, range(before, len(sets)))
    if not shows and not any(sets[k][0][2][_OBJECTS] for k in later):
        return range(0), range(0)
    return range(start, before), range(last, before) if shows else range(0)


def _written(
    sets: Sequence[Sequence[Segment]],
    times: Sequence[int],
    kept: Sequence[int],
    silent: set[int],
) -> list[list[Segment]]:
    """The sets of ``kept``, presented at ``times``: those of ``silent`` compose nothing, and the
    first one written of an epoch starts it, if its start is left out."""
    there, found, started = set(kept), [], False
    for position, display_set in enumerate(sets):
        kind, pts, payload = display_set[0]
        state = payload[_STATE]
        if state == _EPOCH_START:
            started = False
        if position not in there:
            continue
        if position in silent:  # what it defines stays, nothing of it shows
            payload = payload[:_OBJECTS] + b"\x00"
        if state != _NORMAL and not started:
            payload = payload[:_STATE] + bytes([_EPOCH_START]) + payload[_STATE + 1 :]
            started = True
        move = times[position] - pts
        others = [(each, time + move, body) for each, time, body in display_set[1:]]
        found.append([(kind, pts + move, payload), *others])
    return found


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
