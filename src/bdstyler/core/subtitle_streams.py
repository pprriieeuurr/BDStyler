"""Writing the PGS stream of a track whose screens were drawn from a text.

Qt-free, like the writers it calls. A track drawn with the look of the disc is white letters
outlined in black: the stream gets the palette of ``bdmv/pgs.py``, which holds the colors of the
look (the same two-color palette every disc has always had). A track that keeps the styles of its
ASS or SSA file (release 1.5.0, EXPERIMENTAL) is drawn in true colors, which no fixed palette
holds: each screen goes through the general-palette path of the pictures of a DVD or a DVB
recording (``bdmv/pgs_bitmap.py``: at most 254 colors and the transparent one, a palette for each
screen), so that there is one encoder of colored pictures and not two.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from bdstyler.bdmv.pgs import Display, PgsStats, write_pgs
from bdstyler.bdmv.pgs_bitmap import BitmapDisplay, quantize_bitmap, write_bitmap_pgs
from bdstyler.i18n import tr
from bdstyler.subtitles import SubtitleError, SubtitleStyle

__all__ = ["not_drawn", "write_displays"]


def not_drawn(start: float) -> SubtitleError:
    """The error for a screen at ``start`` seconds that the renderer drew as nothing: a screen
    always has text, so a picture with none means the rendering is broken."""
    return SubtitleError(
        tr(
            "le sous-titre de {start:.3f} s n'a pas pu être dessiné (aucune police disponible ?)"
        ).format(start=start)
    )


def write_displays(
    target: Path,
    displays: Sequence[Display],
    style: SubtitleStyle,
    *,
    forced: bool,
    true_colors: bool,
) -> PgsStats:
    """Writes the ``.sup`` stream of the drawn screens ``displays`` at ``target``, for a picture of
    the size of ``style``. ``true_colors`` False: white letters, whose colors are those of the look
    (``style.fill``, ``style.outline``), in the palette that every text track has always had.
    ``true_colors`` True: the pictures have their own colors and each screen gets a palette of its
    own; a picture of which nothing can be seen is the rendering broken (:func:`not_drawn`).
    ``forced``: every picture is flagged as a forced subtitle.
    """
    size = (style.frame_width, style.frame_height)
    if not true_colors:
        return write_pgs(
            target, displays, size=size, fill=style.fill, outline=style.outline, forced=forced
        )
    shown = []
    for display in displays:
        obj = quantize_bitmap(display.picture)
        if obj is None:
            raise not_drawn(display.start)
        shown.append(BitmapDisplay(display.start, display.end, obj))
    return write_bitmap_pgs(target, shown, size=size, forced=forced)
