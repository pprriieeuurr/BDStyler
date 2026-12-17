"""The time offset of a PGS track that is copied from the video (release 1.5.0).

A copied track keeps its pictures, windows and palettes as they are (``pgs.rewrite_pgs``); to
shift it in time only the **presentation time of each display set** changes: the instant of its
composition segment, from which ``pgs._retimed`` works out every other time of the set (decoding,
window, palette, objects, end) as it does for a track that is not shifted. :func:`shift_sets` moves
that instant and decides which sets must go:

* a set that the shift puts before the start of the video (a time below 0) is dropped — a
  composition cannot be shown before the stream starts, and its objects and palette cannot be cut
  to a later start without being drawn again; a screen that only *starts* before 0 is thus lost
  whole, where a screen drawn from a text is shown from 0 (the difference is stated in the guide);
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
    sets: Sequence[Sequence[Segment]], ticks: int, end_ticks: int | None = None
) -> tuple[list[list[Segment]], int]:
    """The display sets ``sets`` shifted by ``ticks`` (positive: later), without the ones that the
    shift takes out of the video (see the module), and how many of those carried an object: the
    screens that are lost. ``end_ticks``: the end of the video, when it is known; only a set that
    the shift moved there is counted, a set that was already past it is dropped without a word
    (as it is cut without a word when the track is not shifted). A shift of 0 returns the sets
    as they are and counts nothing.
    """
    if ticks == 0:
        return [list(each) for each in sets], 0
    result: list[list[Segment]] = []
    lost = 0
    dropping = False  # inside what follows a dropped set, up to a set to start from
    for display_set in sets:
        kind, pts, payload = display_set[0]
        if kind == _PCS and payload[_STATE] != _NORMAL:
            dropping = False
        moved = pts + ticks
        past = end_ticks is not None and moved >= end_ticks
        if moved < 0 or past or dropping:
            dropping = True
            was_past = end_ticks is not None and pts >= end_ticks
            if has_objects(display_set) and not was_past:
                lost += 1
            continue
        result.append([(each, at + ticks, body) for each, at, body in display_set])
    return result, lost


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
