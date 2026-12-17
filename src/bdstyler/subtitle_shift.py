"""Shifting the cues of a subtitle file in time (release 1.5.0): the offset of a track.

Leaf module, like ``subtitles.py``, which it builds on: no Qt, nothing of the project.

:func:`shifted` moves every cue of a track by the same time, before :func:`~bdstyler.subtitles.
screens` flattens them: a positive shift delays the track, a negative one advances it. What the
shift pushes out of the video is **counted**, not hidden:

* a cue that ends at or before 0 once shifted is gone (the video has no such time) and counted
  in :attr:`Shifted.before_start`; a cue that only starts before 0 stays, its start is brought
  to 0 by ``screens`` as it is for any cue;
* a cue that started before the end of the video and starts at or after it once shifted is gone
  too and counted in :attr:`Shifted.after_end`; a cue that merely ends after the end of the video
  is cut there by ``screens``, as it is without a shift.

Only what the shift did is counted: the cues that were already outside the video are left to
``screens``, which drops them silently as before, so a track shifted by 0 reports nothing.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, replace

from bdstyler.subtitles import Cue

__all__ = ["Shifted", "shifted"]


@dataclass(frozen=True, slots=True)
class Shifted:
    """The cues of a track after its shift, and what the shift pushed out of the video."""

    cues: tuple[Cue, ...]
    #: Cues that ended at or before the start of the video once shifted (dropped).
    before_start: int = 0
    #: Cues that started at or after the end of the video once shifted (dropped).
    after_end: int = 0

    @property
    def lost(self) -> int:
        """Cues that the shift took out of the video."""
        return self.before_start + self.after_end


def shifted(cues: Iterable[Cue], seconds: float, *, duration: float | None = None) -> Shifted:
    """``cues`` moved by ``seconds`` (positive: later), and what that pushed out of the video.

    ``duration``: the end of the video (``None`` if unknown: nothing is then counted past it). A
    shift of 0 returns the very cues it was given, and counts nothing.
    """
    kept = tuple(cues)
    if seconds == 0:
        return Shifted(kept)
    result: list[Cue] = []
    before_start = after_end = 0
    for cue in kept:
        start, end = cue.start + seconds, cue.end + seconds
        if end <= 0 < cue.end:
            before_start += 1
        elif duration is not None and cue.start < duration <= start:
            after_end += 1
        else:
            result.append(replace(cue, start=start, end=end))
    return Shifted(tuple(result), before_start, after_end)
