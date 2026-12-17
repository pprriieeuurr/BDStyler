"""PGS stream of pictures that have colors of their own (release 1.5.0, EXPERIMENTAL).

The text path (``bdmv/pgs.py``) draws white letters outlined in black and gives every screen the
same 241-entry palette. The subtitles of a DVD (VobSub) or of a TV recording (DVB) are pictures
with up to four colors and four opacities before they are scaled to the disc, and about a
thousand distinct values after: this module gives each screen **a palette of its own**, as the
format allows (every screen starts an epoch with its own palette), and writes the stream with the
segments, the timestamps of the decoder model and the run-length coding of ``bdmv/pgs.py``:

* **palette**: at most :data:`MAX_COLORS` (254) entries plus entry 0, transparent; entry 255 is
  never written (some decoders keep it for themselves; ffmpeg reads 0 to 255). Up to that number
  of distinct visible values the palette is exact; beyond it, a **median cut** in premultiplied
  space — the coordinates are the opacity and the three channels times the opacity, so that the
  color noise of a nearly transparent pixel weighs nothing —, deterministic (nothing random, a
  fixed order for ties: the same picture always gives the same bytes). An entry is the mean of
  its pixels weighted by their opacity (its color is the *straight* color, as a palette holds
  it), converted to BT.709 "studio" YCrCb by the function of the text path;
* **object**: cropped to the pixels that count (opacity of at least ``VISIBLE_FROM``), at least
  8 × 8, run-length coded at once: a screen keeps its coded bytes (about 30 kB), not a plane of
  indexes;
* **timing**: whatever ``bdmv/pgs.py`` does for text. The decoding time of an object grows with
  its area, but for any object inside the frame the lead is at most 194.4 ms (the whole 1920 ×
  1080 plane cleared, then decoded and transferred), less than :data:`~bdstyler.bdmv.pgs.MIN_GAP_S`
  that separates two screens: the model never refuses a picture, so there is nothing to drop
  here (``bdmv/subtitle_timing.py`` keeps the screens apart and long enough).

Nothing of this has been played by a set-top player: palettes of several colors, pictures scaled
up from 480 or 576 lines and big objects are new (docs/QUALIFICATION.md, sheet P). Pixel
computations go through ``collections.Counter`` and bytes: C speed, no dependency.
"""

from __future__ import annotations

import heapq
import struct
import sys
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from bdstyler.bdmv import pgs
from bdstyler.bdmv.pgs import MIN_GAP_S, PgsError, PgsStats
from bdstyler.i18n import tr
from bdstyler.subtitles import Picture

__all__ = [
    "MAX_COLORS",
    "BitmapDisplay",
    "BitmapObject",
    "quantize_bitmap",
    "write_bitmap_pgs",
]

#: Visible entries of a palette (ids 1 to 254). Entry 0 is transparent; 255 is left unused.
MAX_COLORS = 254
_TRANSPARENT = (0, 16, 128, 128, 0)  # id, Y, Cr, Cb, opacity
_ENTRY = struct.Struct("5B")  # an entry of a palette segment: id, Y, Cr, Cb, opacity
_TOLERANCE = 1e-9  # seconds, as in ``write_pgs``

# A distinct visible pixel value: (opacity × 255, red × opacity, green × opacity, blue × opacity,
# number of pixels, the 32 bits of the pixel). The first four are the premultiplied coordinates
# (all in 0..65025); the last one only makes the order total.
_Color = tuple[int, int, int, int, int, int]
_COUNT, _KEY = 4, 5


@dataclass(frozen=True, slots=True)
class BitmapObject:
    """A picture ready to be shown: its run-length coded object, its place and its palette.

    ``width`` × ``height`` is the size of the coded object (at least 8 × 8, the minimum of some
    decoders: what is below is transparent padding on the right and at the bottom), ``visible``
    the size of what it shows. ``palette`` holds the entries packed five bytes each (id, Y, Cr,
    Cb, opacity), entry 0 first, which keeps a film's worth of screens small.
    """

    coded: bytes
    width: int
    height: int
    x: int
    y: int
    palette: bytes
    visible: tuple[int, int]

    @property
    def entries(self) -> tuple[tuple[int, int, int, int, int], ...]:
        """The palette as (id, Y, Cr, Cb, opacity) entries."""
        return tuple(_ENTRY.iter_unpack(self.palette))


@dataclass(frozen=True, slots=True)
class BitmapDisplay:
    """A screen to display from ``start`` to ``end`` (seconds); ``obj`` is ``None`` for a
    picture with nothing visible, which shows nothing and is not written.
    """

    start: float
    end: float
    obj: BitmapObject | None


# --------------------------------------------------------------------------- #
# Quantization
# --------------------------------------------------------------------------- #
def quantize_bitmap(picture: Picture, *, limit: int = MAX_COLORS) -> BitmapObject | None:
    """RGBA image (*straight* opacity, any colors; a whole frame is fine) → the object of the
    pixels that count, cropped, with a palette of its own of at most ``limit`` visible entries;
    ``None`` if nothing is visible. Raises :class:`PgsError` if the pixels do not fit the size.
    """
    if not 1 <= limit <= MAX_COLORS:
        raise ValueError(f"limit must be between 1 and {MAX_COLORS}, not {limit}")
    box = pgs.visible_box(picture)
    if box is None:
        return None
    _alpha, _visible, top, bottom, left, right = box
    stride = picture.width * 4
    if right - left + 1 == picture.width:
        pixels = picture.rgba[top * stride : (bottom + 1) * stride]
    else:
        pixels = b"".join(
            picture.rgba[row * stride + left * 4 : row * stride + (right + 1) * 4]
            for row in range(top, bottom + 1)
        )
    words = memoryview(pixels).cast("I")  # one integer per pixel, in the machine's byte order
    counts = Counter(words)
    colors: list[_Color] = []
    for key, count in counts.items():
        red, green, blue, alpha = key.to_bytes(4, sys.byteorder)
        if alpha >= pgs.VISIBLE_FROM:
            colors.append((alpha * 255, red * alpha, green * alpha, blue * alpha, count, key))
    groups = [[color] for color in colors] if len(colors) <= limit else _median_cut(colors, limit)
    groups.sort(key=lambda group: min(group))
    index_of = dict.fromkeys(counts, 0)  # what is not visible is transparent
    entries = [_TRANSPARENT]
    for index, group in enumerate(groups, start=1):
        entries.append(_entry(index, group))
        for color in group:
            index_of[color[_KEY]] = index
    indices = bytes(map(index_of.__getitem__, words))
    crop_w, crop_h = right - left + 1, bottom - top + 1
    indices, width, height, x, y = pgs.padded(
        indices, crop_w, crop_h, picture.x + left, picture.y + top
    )
    return BitmapObject(
        coded=pgs.rle(indices, width, height),
        width=width,
        height=height,
        x=x,
        y=y,
        palette=b"".join(bytes(entry) for entry in entries),
        visible=(crop_w, crop_h),
    )


def _entry(index: int, group: Sequence[_Color]) -> tuple[int, int, int, int, int]:
    """The palette entry of a group of colors: their mean weighted by pixels and by opacity."""
    pixels = sum(color[_COUNT] for color in group)
    weight = sum(color[0] * color[_COUNT] for color in group)  # opacity × 255 × pixels
    channels = []
    for channel in (1, 2, 3):
        # sum of (channel × opacity) / sum of opacity: the straight color; never above 255 since
        # a channel times its opacity is at most 255 times it
        total = sum(color[channel] * color[_COUNT] for color in group)
        channels.append(round(total * 255 / weight))
    y, cr, cb = pgs.ycrcb((channels[0], channels[1], channels[2]))
    return index, y, cr, cb, round(weight / 255 / pixels)


def _box(colors: list[_Color]) -> tuple[int, int, list[_Color]]:
    """A box of the median cut as a heap item: the larger the spread of its widest coordinate
    and the number of its pixels, the sooner it is split. Equal scores go to the box whose
    widest coordinate comes first, then to the one whose colors come first: a total order, since
    a color is in one box only.
    """
    axis, spread = 0, -1
    for candidate in range(4):
        values = [color[candidate] for color in colors]
        if (width := max(values) - min(values)) > spread:
            axis, spread = candidate, width
    return -(spread * sum(color[_COUNT] for color in colors)), axis, colors


def _median_cut(colors: list[_Color], limit: int) -> list[list[_Color]]:
    """``colors`` (more than ``limit``, in any order) → ``limit`` groups, by splitting the box of
    greatest spread × pixels along its widest coordinate where half of its pixels are on each
    side. Deterministic whatever the order of the colors: they are sorted on the whole tuple, so
    that two colors never tie, and so are the boxes (see :func:`_box`).
    """
    heap = [_box(colors)]
    done: list[list[_Color]] = []
    while heap and len(heap) + len(done) < limit:
        _score, axis, group = heapq.heappop(heap)
        if len(group) < 2:  # a single color: nothing left to split
            done.append(group)
            continue
        group.sort(key=lambda color: (color[axis], color))
        half = sum(color[_COUNT] for color in group) / 2
        seen, cut = 0, len(group) - 1  # a last color heavier than the rest goes alone
        for position in range(len(group) - 1):
            seen += group[position][_COUNT]
            if seen >= half:
                cut = position + 1
                break
        for part in (group[:cut], group[cut:]):
            heapq.heappush(heap, _box(part))
    return done + [item[2] for item in heap]


# --------------------------------------------------------------------------- #
# Writing
# --------------------------------------------------------------------------- #
def write_bitmap_pgs(
    path: Path,
    displays: Sequence[BitmapDisplay],
    *,
    size: tuple[int, int] = (1920, 1080),
    forced: bool = False,
) -> PgsStats:
    """Writes the ``.sup`` stream of the screens ``displays`` (in order, without overlap, at
    least :data:`~bdstyler.bdmv.pgs.MIN_GAP_S` apart), each with its own palette, as
    :func:`~bdstyler.bdmv.pgs.write_pgs` writes text: a screen replaces the previous one at once
    if it comes less than ``MIN_GAP_S`` after its end, otherwise the window is cleared first.
    Raises :class:`PgsError` for what cannot be written (outside the frame, no duration, too
    close, overlapping); a screen with nothing visible is skipped. ``forced``: the object of every
    screen is flagged forced (:func:`~bdstyler.bdmv.pgs.write_pgs`).
    """
    shown = [(display, display.obj) for display in displays if display.obj is not None]
    segments = pgs.opening(size)
    number, compositions = 1, 1
    previous_start: float | None = None
    for position, (display, obj) in enumerate(shown):
        width, height = obj.visible
        if obj.x < 0 or obj.y < 0 or obj.x + width > size[0] or obj.y + height > size[1]:
            raise PgsError(
                tr("Image hors du cadre {width}×{height} à {start:.3f} s.").format(
                    width=size[0], height=size[1], start=display.start
                )
            )
        if display.end <= display.start:
            raise PgsError(tr("Écran sans durée à {start:.3f} s.").format(start=display.start))
        if previous_start is not None and display.start < previous_start + MIN_GAP_S - _TOLERANCE:
            raise PgsError(
                tr("Écrans trop rapprochés à {start:.3f} s.").format(start=display.start)
            )
        x, y = min(obj.x, size[0] - obj.width), min(obj.y, size[1] - obj.height)  # padded
        segments += pgs.show_coded(
            pgs.ticks(display.start),
            size,
            number,
            obj.coded,
            obj.width,
            obj.height,
            x,
            y,
            obj.entries,
            forced,
        )
        number, compositions = number + 1, compositions + 1
        previous_start = display.start
        following = shown[position + 1][0] if position + 1 < len(shown) else None
        if following is not None and following.start < display.end:
            raise PgsError(
                tr("Écrans qui se chevauchent à {start:.3f} s.").format(start=following.start)
            )
        if following is None or following.start - display.end >= MIN_GAP_S:
            segments += pgs.clear_window(
                pgs.ticks(display.end), size, number, (x, y, obj.width, obj.height)
            )
            number, compositions = number + 1, compositions + 1
    data = pgs.stamp(segments)
    path.write_bytes(data)
    return PgsStats(displays=len(shown), compositions=compositions, size_bytes=len(data))
