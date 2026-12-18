"""Where the picture of a converted subtitle track lands on the frame of the disc (since 1.5.0).

A picture subtitle (DVD, DVB) is drawn on the canvas of the picture it was made for, and the
player stretches that canvas over the picture it shows. The converted track is a PGS stream on the
frame of the disc, so the canvas has to be stretched over the rectangle where the *video* lands,
and what is left of the frame stays transparent: a subtitle whose mark sits at a corner of the
picture then sits at that corner of the picture on the disc. This module says where that
rectangle is. It does no ffmpeg and no pixel work: the decoder (:mod:`bdstyler.encoders.sub2video`)
is told the rectangle and scales the canvas onto it. The type of the rectangle is the decoder's
(an encoder knows nothing of the disc format; the disc format may use an encoder).

The rectangle mirrors what the video goes through on its way to the disc, step by step:

1. a picture whose pixels are not square is first scaled to the size its display aspect takes in
   the frame (:func:`bdstyler.bdmv.video_chain.square_pixels`: a 16:9 DVD, 720 × 480 pixels 32:27
   wide, becomes 1920 × 1080 in a frame of that size);
2. then ``bdmvkit.encode.fit_filter`` (and ``disc_720.fit_filter`` for a 720 disc, the same rule)
   scales it to fit inside the frame without changing its shape and pads what is left, centered,
   the offsets rounded down to even numbers (the padding is aligned on the chroma of the picture);
   a size that this makes odd (1919 columns, 533 rows) is drawn one pixel short, for the picture is
   copied into the padding in whole chroma units.

The sizes are computed with the arithmetic of ffmpeg's expressions: in doubles, in their order,
with ``round`` (halves away from zero) in the first step, and ``av_rescale`` (to the nearest,
halves away from zero) in the second. That is exact for the sizes of the tests (the table of the
DVD, HD and scope pictures and the half way cases) and for every film-like even size tried; the
scaler of ffmpeg 6.1.1 itself rounds some odd sizes and extreme ratios otherwise (a pixel or two,
more at absurd ratios), which no subtitle shows.

A video that is *copied* (``TitlePlan.copy_video``) is not fitted: the player stretches the
stream over the whole frame, and so the subtitle canvas goes over the whole frame too. For
every format that the copy accepts (:data:`bdstyler.bdmv.copy_rules.COPY_RULES`) the two rules
give the same rectangle, so a copy that the writer turns into an encode after all needs no second
computation.

The frame is the disc's (1920 × 1080, or 1280 × 720 on a 720 disc): always an argument, never a
constant.
"""

from __future__ import annotations

import math
from fractions import Fraction

from bdstyler.encoders.sub2video import Rect

__all__ = ["Rect", "placement", "video_rect"]


def _round(value: float) -> int:
    """``round`` of C (and of the expressions of ffmpeg's filters): to the nearest, halves away
    from zero."""
    nearest = math.floor(abs(value))
    if abs(value) - nearest >= 0.5:
        nearest += 1
    return nearest if value >= 0 else -nearest


def _rescale(a: int, b: int, c: int) -> int:
    """``av_rescale``: ``a * b / c`` to the nearest integer, halves away from zero (positive
    numbers, which is all that a size is)."""
    return (2 * a * b + c) // (2 * c)


def video_rect(stored: tuple[int, int], sar: Fraction | None, frame: tuple[int, int]) -> Rect:
    """The rectangle of ``frame`` that a video of ``stored`` pixels (width, height) whose pixels
    are ``sar`` wide for one high takes when it is encoded onto a disc.

    ``sar`` ``None``, 0 or 1 says square pixels (an unknown shape is read as square, as the
    ``square_pixels`` filter reads it). The result is at least one pixel in each direction.
    """
    width, height = stored
    frame_width, frame_height = frame
    if sar is None or sar <= 0 or sar == 1:
        shown_width, shown_height = width, height
    else:  # the display aspect ratio, in the size it takes in the frame (the first scale)
        # in doubles, in the order of ffmpeg's expressions: a half-way case must fall where its
        # arithmetic makes it fall
        dar = (width / height) * (sar.numerator / sar.denominator)
        shown_width = min(frame_width, max(2, 2 * _round(frame_height * dar / 2)))
        shown_height = min(frame_height, max(2, 2 * _round(frame_width / dar / 2)))
    fitted_width = min(frame_width, _rescale(frame_height, shown_width, shown_height))
    fitted_height = min(frame_height, _rescale(frame_width, shown_height, shown_width))
    return Rect(
        ((frame_width - fitted_width) // 2) & ~1,  # the padding is aligned on the chroma
        ((frame_height - fitted_height) // 2) & ~1,
        # the picture is copied into the padding in whole chroma units (a disc is 4:2:0): an odd
        # size loses its last column or row (1919 wide is 1918 on the frame, measured)
        max(1, fitted_width & ~1),
        max(1, fitted_height & ~1),
    )


def placement(
    stored: tuple[int, int] | None,
    sar: Fraction | None,
    frame: tuple[int, int],
    *,
    copy: bool,
) -> Rect:
    """Where the canvas of a subtitle track is stretched in ``frame``: the rectangle of the
    video (:func:`video_rect`), or the whole frame for a video that is copied (``copy``) and for
    a source whose size is unknown (``stored`` ``None``, or not a size).
    """
    if copy or stored is None or stored[0] < 1 or stored[1] < 1:
        return Rect(0, 0, frame[0], frame[1])
    return video_rect(stored, sar, frame)
