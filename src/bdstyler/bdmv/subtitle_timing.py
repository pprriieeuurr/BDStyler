"""Timing of the screens of a converted subtitle track (release 1.5.0, EXPERIMENTAL).

The screens that a DVD or a TV recording gives — each with a start and, most of the time, an
end — are not always what :func:`~bdstyler.bdmv.pgs_bitmap.write_bitmap_pgs` accepts: ends are
missing, a screen runs into the next one, two screens come a few milliseconds apart, a screen
starts after the video. :func:`normalise` settles all this once, deterministically, and counts
what it did (:class:`TimingReport`), where the pipeline would otherwise raise at write time:

1. spans are put in order of their start (stable: spans that start together keep their order,
   and the last one wins), a start before 0 becomes 0;
2. a span that starts at or after the end of the video (``duration``) is **cut** away;
3. an end that is missing, not after the start, or after the start of the next span is moved to
   that start — the picture is replaced, it does not wait. A span with no end (or no usable one)
   lasts until the next span, or at most :data:`OPEN_END_S` seconds, or until the end of the
   video, whichever comes first; an end after the end of the video is moved to it. An end more
   than :data:`STATED_END_MAX_S` after the start is **not believed**: it is read as no end, and
   counted (:attr:`TimingReport.shortened`), for the decoders make such ends up for a subtitle
   that no stop command ends;
4. a span shorter than ``min_display`` is **dropped**: a player's decoder needs about five frames
   between two compositions, and the clearing is one too — the text path throws such screens
   away for the same reason (:func:`~bdstyler.subtitles.screens`);
5. a span that shows the same picture as the one before it and starts less than ``min_gap``
   after its end is **merged** into it: no clearing and no new composition for a picture that
   does not change.

Whatever is kept ends after it starts, before the next one starts, and starts at least
``min_gap`` — :data:`~bdstyler.bdmv.pgs.MIN_GAP_S` — after the previous one starts: what
``write_bitmap_pgs`` requires.

The time offset of a track (:func:`shifted_spans`) comes before all this: a span that a negative
shift puts wholly before the start of the video is removed there and counted
(:attr:`TimingReport.early`), for ``normalise`` would take a span whose end is not after its start
for one with no end and show it for :data:`OPEN_END_S` seconds from 0. A span that a positive shift
puts after the end of the video needs nothing of the kind: it is the **cut** of step 2.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Generic, TypeVar

from bdstyler.bdmv.pgs import MIN_GAP_S
from bdstyler.subtitles import MIN_DISPLAY_S

__all__ = [
    "OPEN_END_S",
    "STATED_END_MAX_S",
    "Span",
    "Timed",
    "TimingReport",
    "normalise",
    "shifted_spans",
]

#: How long (s) a screen that has no end stays when nothing follows it: a few lines of text are
#: read in much less, and a stream that forgot to clear its last picture must not leave it
#: for the whole film (the decoders of DVD and DVB themselves make up ends 745 s and 30 s away).
OPEN_END_S = 10.0
#: An end that is more than this long (s) after the start is taken for no end at all: the ends that
#: the decoders make up for a subtitle that a stream does not end are 745 s (VobSub, a stop of
#: 0xFFFF) and 30 s (DVB, the page time-out as ffmpeg's encoder writes it) away.
STATED_END_MAX_S = 20.0
#: Half of the tolerance of ``write_pgs`` (1e-9 s): what is kept here is accepted there.
_EPSILON = 5e-10

T = TypeVar("T")


@dataclass(frozen=True, slots=True)
class Span(Generic[T]):
    """What is shown (``payload``) from ``start``, until ``end`` (seconds; ``None`` if unknown)."""

    start: float
    end: float | None
    payload: T


@dataclass(frozen=True, slots=True)
class Timed(Generic[T]):
    """A span whose end has been settled: shown from ``start`` to ``end`` (seconds)."""

    start: float
    end: float
    payload: T


@dataclass(frozen=True, slots=True)
class TimingReport:
    """What :func:`normalise` did, in spans: the sum of ``kept``, ``merged``, ``dropped`` and
    ``cut`` is the number of spans it was given; ``clamped`` (starts moved to 0, ends that were
    missing or moved to the next start, to the end of the video or to ``OPEN_END_S``) loses
    no span, and neither does ``shortened`` (spans that were given an end more than
    ``longest`` after their start, which was not believed; counted in ``clamped`` too).
    ``early`` is not from :func:`normalise` but from :func:`shifted_spans`, which runs before it
    (the spans that the offset of the track left before the start of the video: they were not
    given to ``normalise``, so they are in no other count); ``normalise`` leaves it at 0.
    """

    kept: int = 0
    merged: int = 0
    dropped: int = 0
    cut: int = 0
    clamped: int = 0
    shortened: int = 0
    early: int = 0

    @property
    def lost(self) -> int:
        """Spans that are not on the disc and not in another one: dropped, cut, or left before
        the start of the video by the offset."""
        return self.dropped + self.cut + self.early


def shifted_spans(spans: Sequence[Span[T]], seconds: float) -> tuple[list[Span[T]], int]:
    """``spans`` moved by ``seconds`` (positive: later), and how many of them the shift left wholly
    before the start of the video — those whose end is known and, once shifted, is at or before
    0 — which are removed. A span with no end stays: it has none to be before 0. A shift of 0
    returns the spans as they are, and counts nothing.
    """
    if seconds == 0:
        return list(spans), 0
    result: list[Span[T]] = []
    early = 0
    for span in spans:
        end = None if span.end is None else span.end + seconds
        if end is not None and end <= 0:
            early += 1
        else:
            result.append(Span(span.start + seconds, end, span.payload))
    return result, early


def normalise(
    spans: Sequence[Span[T]],
    *,
    duration: float | None,
    open_end: float = OPEN_END_S,
    longest: float = STATED_END_MAX_S,
    min_display: float = MIN_DISPLAY_S,
    min_gap: float = MIN_GAP_S,
) -> tuple[list[Timed[T]], TimingReport]:
    """``spans`` → spans that the PGS writer accepts, and what was done to get them (see the
    module). ``duration`` is the end of the video (``None`` if unknown); an end more than
    ``longest`` after the start is read as no end. ``min_display`` must be at least ``min_gap``
    for the writer to accept the result, as it is by default.
    """
    ordered = sorted(spans, key=lambda span: span.start)  # stable
    clamped = cut = shortened = 0
    pending: list[tuple[float, float | None, T]] = []
    for span in ordered:
        start = span.start
        if start < 0:
            start, clamped = 0.0, clamped + 1
        if duration is not None and start >= duration:
            cut += 1
            continue
        pending.append((start, span.end, span.payload))
    settled: list[Timed[T]] = []
    for position, (start, end, payload) in enumerate(pending):
        following = pending[position + 1][0] if position + 1 < len(pending) else None
        far = end is not None and end - start > longest
        settled_end = start + open_end if end is None or end <= start or far else end
        if following is not None and settled_end > following:
            settled_end = following
        if duration is not None and settled_end > duration:
            settled_end = duration
        if settled_end != end:
            clamped += 1
        if far:
            shortened += 1
        settled.append(Timed(start, settled_end, payload))
    kept: list[Timed[T]] = []
    merged = dropped = 0
    for screen in settled:
        if screen.end - screen.start < min_display - _EPSILON:
            dropped += 1
            continue
        previous = kept[-1] if kept else None
        if (
            previous is not None
            and screen.start - previous.end < min_gap - _EPSILON
            and screen.payload == previous.payload
        ):
            kept[-1] = Timed(previous.start, screen.end, previous.payload)
            merged += 1
            continue
        kept.append(screen)
    return kept, TimingReport(
        kept=len(kept),
        merged=merged,
        dropped=dropped,
        cut=cut,
        clamped=clamped,
        shortened=shortened,
    )
