"""The levels of the qualification disc made with ``--loudness`` (since 1.3.0).

A disc whose sources sit at very different levels, so that the setting that brings every sound to
one level (``DiscSettings.normalize_loudness``, :mod:`bdstyler.bdmv.loudness`) has something to
do and can be seen doing it: a quiet French track, an English 5.1 track a little louder, a bonus
much louder, and a menu music that is the loudest. They are far from the level that the writer
brings them to (-23 LUFS) on both sides, so that a disc written **without** the setting has every
sound at least 3 LU away from it, where the checks of ``tools/qualification_loudness.py`` allow 1:
they rely on it to fail on such a disc.

The levels are what the tool *makes*: it measures each sound (its own meter) and gives it the gain
that gets it there, so they are about right, within a few tenths of a LU, not exact. Pure data,
and no code of the writer: neither Qt nor processes.
"""

from __future__ import annotations

from typing import Final, NamedTuple

__all__ = ["LOUDNESS_LEVELS", "SourceLevels"]


class SourceLevels(NamedTuple):
    """The integrated loudness (LUFS) of the four sounds that the disc is made from."""

    #: Track 1 of the movie, the French AC-3 2.0 that a disc without the setting copies.
    film_french: float
    #: Track 2 of the movie, the English 5.1 that a disc converts to AC-3 whatever the setting.
    film_english: float
    #: The only track of the bonus, an AC-3 2.0 that a disc without the setting copies.
    bonus: float
    #: The music of the main menu, played again and again.
    music: float

    @property
    def spread(self) -> float:
        """How far the loudest sound is from the quietest (LU)."""
        return max(self) - min(self)


LOUDNESS_LEVELS: Final = SourceLevels(
    film_french=-35.0, film_english=-30.0, bonus=-20.0, music=-12.0
)
