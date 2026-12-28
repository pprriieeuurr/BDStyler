"""Declaring the videos that are copied beyond the Blu-ray standard, EXPERIMENTAL.

A forced copy may put onto a 1080 disc two kinds of 1080p video that the standard has no format
for: one at 50 or 59.94 pictures a second
(:data:`~bdstyler.bdmv.copy_rules.OFF_STANDARD_RULES`), and one of progressive pictures at 25 or
29.97 on a disc at that rate (:func:`~bdstyler.bdmv.copy_rules.forced_interlaced_rule`), which the
standard has as 1080i only. The clip and the PlayList of such a title say what it is (video format
6, 1080p; rate 3, 4, 6 or 7: the codes of ``bluray.h``); everything else of the disc, its
``index.bdmv``, its menus and its other titles, keeps the codes of the disc. Nothing was tried on a
player.

``bdmvkit`` 0.8.0 knows only the three formats of the standard for a 1080 disc (``formats.FORMATS``,
which ``Disc.add_title`` refuses other rates by and which the navigation files take their codes
from), and its pinned version is left as it is: while such a disc is written, the other formats are
added to that table (:func:`declared_rates`), as other modules complete its navigation for the time
of a writing (:mod:`bdstyler.bdmv.kept_selection`). The table goes by the rate, so a title declared
1080p at the rate of the disc is given that rate written twice over (:func:`progressive_key`).
``index.bdmv`` takes its codes from the first title, which may be one of them:
:func:`declare_in_index` gives it the disc's afterwards.

No Qt here.
"""

from __future__ import annotations

import importlib
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from bdstyler.models import FPS_25, FPS_29_97, FPS_50, FPS_59_94, FrameRate

__all__ = [
    "PROGRESSIVE_CODES",
    "VIDEO_CODES",
    "declare_in_index",
    "declared_rates",
    "progressive_key",
]

#: (video format, frame rate) codes of the titles of these rates: 1080p is format 6, 50 pictures a
#: second rate 6 and 59.94 rate 7.
VIDEO_CODES: dict[FrameRate, tuple[int, int]] = {FPS_50: (6, 6), FPS_59_94: (6, 7)}

#: (video format, frame rate) codes of the titles declared 1080p at the rate of a 25 or 29.97 disc,
#: whose own codes are 1080i (``TitlePlan.declared_progressive``).
PROGRESSIVE_CODES: dict[FrameRate, tuple[int, int]] = {FPS_25: (6, 3), FPS_29_97: (6, 4)}

#: The byte of ``index.bdmv`` that says the format and the rate of the disc, in its high and low
#: halves: after "INDX0200", two offsets and 24 bytes kept in reserve (40 bytes in all), the length
#: of the block of the application (4 bytes) and the first byte of that block.
_INDEX_VIDEO_BYTE = 45

#: The writings that have the two formats in the table of ``bdmvkit`` now, which the last one takes
#: out; two discs written at once must not take them away from each other.
_LOCK = threading.Lock()
_users = 0


def progressive_key(rate: FrameRate) -> tuple[int, int]:
    """What ``bdmvkit`` is given as the rate of a title declared 1080p at the disc's ``rate``: the
    same rate written twice over, which its table tells apart from the disc's.
    """
    return 2 * rate.numerator, 2 * rate.denominator


@contextmanager
def declared_rates() -> Iterator[None]:
    """Within this context, ``bdmvkit`` takes a title of 1080p at 50 or 59.94 pictures a second,
    or one declared 1080p at 25 or 29.97 (:func:`progressive_key`), and declares it as such (see
    the module). The table is left as it was once the last writing that uses it is over.
    """
    global _users
    formats: Any = importlib.import_module("bdmvkit.formats")
    added = {(rate.numerator, rate.denominator): codes for rate, codes in VIDEO_CODES.items()}
    added |= {progressive_key(rate): codes for rate, codes in PROGRESSIVE_CODES.items()}
    with _LOCK:
        formats.FORMATS.update(added)
        _users += 1
    try:
        yield
    finally:
        with _LOCK:
            _users -= 1
            if not _users:
                for rate in added:
                    formats.FORMATS.pop(rate, None)


def declare_in_index(out_dir: Path, codes: tuple[int, int]) -> None:
    """Makes the ``index.bdmv`` of the disc written in ``out_dir``, and its backup, declare the
    (video format, frame rate) ``codes`` of the disc.
    """
    for index in (out_dir / "BDMV" / "index.bdmv", out_dir / "BDMV" / "BACKUP" / "index.bdmv"):
        data = bytearray(index.read_bytes())
        data[_INDEX_VIDEO_BYTE] = codes[0] << 4 | codes[1]
        index.write_bytes(data)
