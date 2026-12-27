"""Pictures of the menus cut so that each packet announces its length: a complement to the IG
streams of ``bdmvkit``.

``bdmvkit`` cuts the picture of a button (its object) into segments of at most 65,535 bytes, all
that the length field of a segment holds. ffmpeg then puts each segment in a PES packet of its
own, whose length field (16 bits) also counts 3 header bytes, up to 10 of time stamps and the 3
of the segment's type and length: beyond 65,519 bytes of segment, the packet is too long to be
announced, and ffmpeg writes 0 ("unbounded"), which MPEG-2 allows for video only. libbluray,
which Kodi reads discs with, drops such a packet, and the button is not shown: on this line, a
large button full of text. A set-top player may refuse it too, as one did for a large subtitle
(docs/QUALIFICATION.md, C9; :mod:`bdstyler.bdmv.pgs` cuts subtitles for this reason).

``bdmvkit.igs`` reads the size of its segments from ``bdmvkit.pgs.MAX_SEGMENT``, and its pinned
version is left as it is: while a disc is written, that size is :data:`MAX_SEGMENT`
(:func:`bounded_graphics`).
"""

from __future__ import annotations

import importlib
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

__all__ = ["MAX_SEGMENT", "bounded_graphics"]

#: The longest segment, after its type and length, that fits a PES packet of announced length:
#: 65,535 − 3 (header) − 10 (PTS and DTS) − 3 (type and length of the segment).
MAX_SEGMENT = 0xFFEF
#: Two discs written at once must not restore each other's value.
_LOCK = threading.Lock()


@contextmanager
def bounded_graphics() -> Iterator[None]:
    """Within this context, ``bdmvkit`` cuts the pictures of the menus into segments of at most
    :data:`MAX_SEGMENT` bytes (see the module).
    """
    segments: Any = importlib.import_module("bdmvkit.pgs")
    with _LOCK:
        longest = segments.MAX_SEGMENT
        segments.MAX_SEGMENT = min(longest, MAX_SEGMENT)
        try:
            yield
        finally:
            segments.MAX_SEGMENT = longest
