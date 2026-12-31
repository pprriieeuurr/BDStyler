"""A slideshow of photos played as a title (EXPERIMENTAL, since 2.11.0, schema 15): the photos,
how long each one stays, the transition, the music, and the arithmetic of its timeline.

Each photo is on screen for its duration, the fades into it and out of it included: a fade of ``T``
milliseconds overlaps two photos, so photo ``k`` (from 0) is alone on screen from

    t(k) = d(0) + ... + d(k-1) - (k-1) * T     (k >= 1),     t(0) = 0,

which is where its chapter starts, and the show lasts ``d(0) + ... + d(n-1) - (n-1) * T``. With
cuts, or a single photo, ``T`` is 0. The video of the show is encoded when the disc is made
(:mod:`bdstyler.bdmv.slideshow_clip`).
"""

from __future__ import annotations

from bisect import bisect_right
from dataclasses import dataclass, field
from pathlib import Path

from .enums import FitMode, SlideTransition

#: How long a photo stays on screen when nobody says, its fades included.
DEFAULT_SLIDE_MS = 5000
#: A photo stays on screen at least this long, and at least twice the fade.
MIN_SLIDE_MS = 1000
DEFAULT_TRANSITION_MS = 1000
MIN_TRANSITION_MS = 200
MAX_TRANSITION_MS = 5000
#: Photos of a slideshow at most (each one is a chapter).
MAX_SLIDES = 999


@dataclass(kw_only=True)
class Slide:
    """One photo of a slideshow."""

    path: Path
    #: Time on screen, the fades into it and out of it included.
    duration_ms: int = DEFAULT_SLIDE_MS
    #: Name of its chapter; empty: "Photo N".
    name: str = ""


@dataclass(kw_only=True)
class Slideshow:
    """The photos of a title that is a slideshow, in the order shown."""

    slides: list[Slide] = field(default_factory=list)
    transition: SlideTransition = SlideTransition.FADE
    #: Length of a fade; nothing with :attr:`~bdstyler.models.SlideTransition.CUT`.
    transition_ms: int = DEFAULT_TRANSITION_MS
    #: How a photo of another shape than the screen fills it.
    fit: FitMode = FitMode.CONTAIN
    #: Music of the show, repeated until its end and faded out there; ``None``: silence.
    music: Path | None = None

    @property
    def fade_ms(self) -> int:
        """How long two photos overlap: 0 with cuts, or with a single photo."""
        if self.transition is not SlideTransition.FADE or len(self.slides) < 2:
            return 0
        return max(0, self.transition_ms)

    def starts_ms(self) -> list[int]:
        """From when each photo is alone on screen, where its chapter starts, in order."""
        starts: list[int] = []
        shown = 0  # the sum of the durations of the photos before
        for number, slide in enumerate(self.slides):
            starts.append(max(0, shown - (number - 1) * self.fade_ms) if number else 0)
            shown += slide.duration_ms
        return starts

    @property
    def duration_ms(self) -> int:
        """Length of the show; 0 without a photo."""
        if not self.slides:
            return 0
        overlaps = (len(self.slides) - 1) * self.fade_ms
        return sum(slide.duration_ms for slide in self.slides) - overlaps

    def slide_at(self, time_ms: int) -> int | None:
        """Number (from 0) of the photo whose chapter ``time_ms`` is in: the first one before the
        start, the last one after the end; ``None`` without a photo.
        """
        if not self.slides:
            return None
        return max(0, bisect_right(self.starts_ms(), time_ms) - 1)
