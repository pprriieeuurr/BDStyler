"""What the picture of a title at an instant asks of the model, without Qt.

The chapter editor shows the picture of a title where a chapter would start, and the properties
panel the one of a button's thumbnail. Everything that is not drawing or threading is here, so
that the interface and the tests share it:

* :func:`availability` and :func:`frame_source`: can the title show a picture, and from which
  file, stream and rate; :func:`unavailable_text` says why not, in words;
* the arithmetic of the pictures (:func:`frame_index`, :func:`frame_time_ms`, :func:`snap`,
  :func:`step_frames`, :func:`step_seconds`, :func:`last_frame_ms`), in whole numbers: the chapters
  of the model are whole milliseconds and 23.976 pictures a second is not a whole number of them;
* :class:`FrameKey` and :class:`FrameCache`: pictures already extracted, kept within a budget of
  bytes;
* :func:`extract_for_preview`: the picture that a key stands for, extracted.

Extracting a picture is :func:`bdstyler.encoders.ffmpeg.extract_frame`; its pictures are the
:class:`~bdstyler.encoders.ffmpeg.Frame` that the cache holds. The interface asks for them here
(``Frame``, ``FrameFit`` and ``NoFrameError`` are re-exported), as it does not call the encoders
itself.

The same keys serve the thumbnails of the buttons (since 2.2.0): a thumbnail is asked at the size
of its area, covering it (:attr:`~bdstyler.encoders.ffmpeg.FrameFit.COVER`), so its key also holds
the height and the fit, and never meets the key of a preview of the same width and instant.

A title that is a slideshow (since 2.11.0) shows at an instant the photo of the chapter that the
instant is in, composed in the 16:9 picture of the disc as the slideshow fits it
(:func:`~bdstyler.encoders.ffmpeg.extract_picture`): its key is that of the photo, the same for
every instant of the chapter.
"""

from __future__ import annotations

import math
import stat
from bisect import bisect_right
from collections import OrderedDict
from dataclasses import dataclass
from enum import StrEnum
from fractions import Fraction
from pathlib import Path
from typing import Final

from bdstyler.bdmv.plan import deinterlace_for
from bdstyler.bdmv.rate_conversion import Timing, timing_of
from bdstyler.encoders.ffmpeg import (
    Frame,
    FrameFit,
    NoFrameError,
    extract_frame,
    extract_picture,
)
from bdstyler.encoders.tools import VIDEO_INPUT
from bdstyler.i18n import tr
from bdstyler.models import FitMode, MediaInfo, Title, VideoStreamInfo
from bdstyler.tasks import CancelCheck

__all__ = [
    "BACKGROUND_WIDTH",
    "DEFAULT_BUDGET",
    "Frame",
    "FrameCache",
    "FrameFit",
    "FrameKey",
    "FrameSource",
    "NoFrameError",
    "Stamp",
    "Unavailable",
    "availability",
    "background_key",
    "extract_for_preview",
    "frame_index",
    "frame_key",
    "frame_source",
    "frame_time_ms",
    "keep_offset",
    "last_frame_index",
    "last_frame_ms",
    "snap",
    "step_frames",
    "step_seconds",
    "unavailable_text",
]

#: Width of the picture of the video behind a menu that the editor shows.
BACKGROUND_WIDTH: Final = 1280
#: Bytes of pictures that a cache keeps: 54 pictures of 640x360 (921,600 bytes each).
DEFAULT_BUDGET: Final = 48 * 1024 * 1024
#: Rate of the pictures when the analysis gives none that can be used: only the size of a step.
_UNKNOWN_RATE: Final = Fraction(25)
#: Above this rate two pictures are less than 2 ms apart, so the milliseconds of a time no longer
#: tell them apart (and :func:`bdstyler.encoders.ffmpeg.frame_command` would pick the wrong one).
_MAX_RATE: Final = Fraction(500)

#: The file as it was when it was read: modification time (ns) and size, the same pair at the
#: next call if the file has not been replaced.
Stamp = tuple[int, int]


class Unavailable(StrEnum):
    """Why a title cannot show a picture."""

    #: The title still waits for its video (a template's slot).
    SLOT = "slot"
    #: The video has not been analysed (or the analysis failed), so its duration is unknown.
    NOT_ANALYSED = "not_analysed"
    #: The file has no video stream.
    NO_VIDEO = "no_video"
    #: The file is not there any more (moved, deleted, a drive that is not plugged in).
    MISSING = "missing"
    #: A slideshow without a photo.
    NO_PHOTO = "no_photo"


@dataclass(frozen=True, slots=True)
class FrameSource:
    """Where the pictures of a title come from and the rate of their arithmetic."""

    path: Path
    #: Index of the video stream in the file (the one the encoder maps).
    stream: int
    duration_ms: int
    #: Pictures a second: that of the analysis, :data:`_UNKNOWN_RATE` when it gives none.
    fps: Fraction
    #: The preview deinterlaces the pictures, as the encoding of the title will (its choice, or
    #: its analysis when the choice is automatic: :func:`~bdstyler.bdmv.plan.deinterlace_for`).
    #: A title that keeps the fields of its source (native 1080i, or a copy) is shown the same way:
    #: a still of fields is a comb, which a player or a TV does not show.
    interlaced: bool
    stamp: Stamp
    #: :attr:`duration_ms` is where the last picture ends, after a picture that starts after its
    #: sound (:attr:`~bdstyler.models.VideoStreamInfo.end_ms`): the pictures are not on the grid.
    late: bool = False
    #: No grid at :attr:`fps` says where the pictures are (a video of a variable rate, or one whose
    #: rate cannot be told): a step of one picture forward goes just after the one that shows.
    irregular: bool = False
    #: A slideshow: where each photo's chapter starts (ms) and its file, in order; empty for a
    #: video. ``path`` is then the first photo, ``stream`` 0, ``stamp`` (0, 0), and the key of an
    #: instant takes the photo of its chapter (:func:`frame_key`).
    slides: tuple[tuple[int, Path], ...] = ()
    #: How the photos of a slideshow fill the picture of the disc; ``None`` for a video.
    photo_fit: FitMode | None = None


@dataclass(frozen=True, slots=True)
class FrameKey:
    """What a picture is: the file as it was, the stream, the instant, the size asked and
    whether it was deinterlaced. Two requests with the same key give the same picture.

    The size is the ``width`` alone, the height following the aspect of the picture (a preview:
    ``height`` is ``None`` and ``fit`` is ``FrameFit.WIDTH``), or the ``width`` and the ``height``
    that the picture covers, what overflows being cropped (a thumbnail: ``FrameFit.COVER``). The
    two last fields come with a default (since 2.2.0): a key made with the first six is a
    preview, as it always was.
    """

    path: Path
    stamp: Stamp
    stream: int
    time_ms: int
    width: int
    deinterlace: bool
    height: int | None = None
    fit: FrameFit = FrameFit.WIDTH
    #: The first picture of the video behind a menu (since 2.8.0, :func:`background_key`), read
    #: as the disc reads it: ``stream`` is then the first video that is not a cover picture.
    background: bool = False
    #: A photo of a slideshow (since 2.11.0), composed in the picture of the disc as this says;
    #: ``time_ms`` is then 0. ``None``: a picture of a video.
    photo_fit: FitMode | None = None


def _analysed(title: Title) -> tuple[Path, MediaInfo, VideoStreamInfo] | Unavailable:
    """The path, the analysis and the video stream of the title, or what is missing."""
    path, media = title.source_path, title.media
    if path is None:  # a slot (core.slots.is_slot)
        return Unavailable.SLOT
    if media is None or media.duration_ms <= 0:
        return Unavailable.NOT_ANALYSED
    if media.video is None:
        return Unavailable.NO_VIDEO
    return path, media, media.video


def _usable_rate(video: VideoStreamInfo) -> Fraction | None:
    """The analysed rate of the video, if it can be told in milliseconds; else ``None``."""
    if video.frame_rate is not None:
        rate = Fraction(video.frame_rate.numerator, video.frame_rate.denominator)
        if rate <= _MAX_RATE:
            return rate
    return None


def _rate(video: VideoStreamInfo) -> Fraction:
    """Pictures a second of the video for the arithmetic of the pictures: the usable analysed
    rate, else :data:`_UNKNOWN_RATE`.
    """
    return _usable_rate(video) or _UNKNOWN_RATE


def availability(title: Title) -> Unavailable | None:
    """Why the title cannot show a picture, ``None`` if it can.

    Reads the model only: no file is touched, so it is cheap enough to ask after every edit.
    :func:`frame_source` also looks at the file.
    """
    if title.slideshow is not None:
        return None if title.slideshow.slides else Unavailable.NO_PHOTO
    found = _analysed(title)
    return found if isinstance(found, Unavailable) else None


def unavailable_text(reason: Unavailable) -> str:
    """Why a title shows no picture, in words (for the picture area, a disabled button, and the
    refusal of a detection that needs the same things from the title).
    """
    match reason:
        case Unavailable.SLOT:
            return tr("Ce titre attend encore sa vidéo.")
        case Unavailable.NOT_ANALYSED:
            return tr("La vidéo n'est pas encore analysée.")
        case Unavailable.NO_VIDEO:
            return tr("Ce fichier ne contient pas de vidéo.")
        case Unavailable.MISSING:
            return tr("Le fichier vidéo est introuvable.")
        case Unavailable.NO_PHOTO:
            return tr("Le diaporama n'a pas encore de photo.")


def frame_source(title: Title) -> FrameSource | Unavailable:
    """The source of the pictures of the title, or why there is none.

    Takes one ``stat`` of the file (the only access to it): :attr:`Unavailable.MISSING` if it is
    not there or not a regular file. The duration is where the picture ends when it comes after
    the start of the file, else that of the video stream when the analysis gives it, the file's
    otherwise. A slideshow takes none: the photo of an instant is looked at by :func:`frame_key`.
    """
    if title.slideshow is not None:
        return _slideshow_source(title)
    found = _analysed(title)
    if isinstance(found, Unavailable):
        return found
    path, media, video = found
    try:
        status = path.stat()
    except (OSError, ValueError):  # ValueError: a NUL character in the path
        return Unavailable.MISSING
    if not stat.S_ISREG(status.st_mode):
        return Unavailable.MISSING
    duration = video.end_ms or video.duration_ms
    if duration is None or duration <= 0:
        duration = media.duration_ms
    return FrameSource(
        path=path,
        stream=video.index,
        duration_ms=duration,
        fps=_rate(video),
        interlaced=deinterlace_for(title),
        stamp=(status.st_mtime_ns, status.st_size),
        late=video.end_ms is not None,
        irregular=_usable_rate(video) is None or timing_of(video) is Timing.IRREGULAR,
    )


def _slideshow_source(title: Title) -> FrameSource | Unavailable:
    """:func:`frame_source` of a slideshow title."""
    show = title.slideshow
    assert show is not None
    if not show.slides:
        return Unavailable.NO_PHOTO
    paths = [slide.path for slide in show.slides]
    return FrameSource(
        path=paths[0],
        stream=0,
        duration_ms=max(1, show.duration_ms),
        fps=_UNKNOWN_RATE,  # only the size of a step
        interlaced=False,
        stamp=(0, 0),
        slides=tuple(zip(show.starts_ms(), paths, strict=True)),
        photo_fit=show.fit,
    )


def _photo_stamp(path: Path) -> Stamp:
    """The stamp of a photo, (0, 0) when it is not there (its extraction then says so)."""
    try:
        status = path.stat()
    except (OSError, ValueError):
        return (0, 0)
    return (status.st_mtime_ns, status.st_size)


# --------------------------------------------------------------------------- #
# Arithmetic of the pictures
# --------------------------------------------------------------------------- #
# Picture k shows at ``k * 1000 * den / num`` ms, rounded down to the millisecond: that is
# also the instant that ``extract_frame`` is asked for, and it still gives picture k (the
# instant is less than a millisecond before the picture, and the one before is more than 2 ms
# earlier). Rounding down is what makes ``frame_index(frame_time_ms(k)) == k``.


def frame_index(source: FrameSource, time_ms: int) -> int:
    """Number of the first picture that shows at ``time_ms`` or after: the one that extraction
    gives for that instant. Not limited to the video: negative before it, past the last picture
    after it (see :func:`snap`).
    """
    return -((-time_ms * source.fps.numerator) // (1000 * source.fps.denominator))


def frame_time_ms(source: FrameSource, index: int) -> int:
    """Instant, in whole milliseconds, at which picture ``index`` shows."""
    return index * 1000 * source.fps.denominator // source.fps.numerator


def last_frame_index(source: FrameSource) -> int:
    """Number of the last picture: the last one that ends by the end of the video.

    The duration is a whole number of milliseconds taken from a time that was rounded, so one
    millisecond of slack is allowed: a video of 2157 pictures at 24000/1001 (89964.875 ms) is
    89964 or 89965 ms long and has 2157 pictures either way. Where it is the end of a late picture
    (:attr:`FrameSource.late`), it is the number on the grid of the last instant
    (:func:`last_frame_ms`).
    """
    if source.late:
        return frame_index(source, last_frame_ms(source))
    pictures = (source.duration_ms + 1) * source.fps.numerator // (1000 * source.fps.denominator)
    return max(0, pictures - 1)


def last_frame_ms(source: FrameSource) -> int:
    """Instant of the last picture: the end of what a slider or a typed time can reach. Where the
    pictures of a late one are not on the grid (:attr:`FrameSource.late`), it is a picture before
    their end, where only the last one can show.
    """
    if source.late:
        number, over = source.fps.numerator, source.fps.denominator
        return max(0, (source.duration_ms * number - 1000 * over) // number)
    return frame_time_ms(source, last_frame_index(source))


def _instant(source: FrameSource, index: int) -> int:
    """Instant of picture ``index``, kept within the video."""
    index = min(max(index, 0), last_frame_index(source))
    return min(frame_time_ms(source, index), last_frame_ms(source))


def snap(source: FrameSource, time_ms: int) -> int:
    """Instant of the picture shown at ``time_ms``, kept within the video."""
    return _instant(source, frame_index(source, time_ms))


def step_frames(source: FrameSource, time_ms: int, frames: int) -> int:
    """Instant ``frames`` pictures after (before, if negative) the picture shown at ``time_ms``,
    kept within the video: the start is snapped to its picture, the result is too.
    """
    return _instant(source, frame_index(source, time_ms) + frames)


def step_seconds(source: FrameSource, time_ms: int, seconds: int) -> int:
    """Instant ``seconds`` after (before, if negative) the picture shown at ``time_ms``.

    A step is the whole number of pictures that make about that many seconds (24 for one second
    at 23.976 pictures a second, 1.001 s), not a number of milliseconds: that is how a step
    forward followed by the same step back comes to the same picture, whatever the rate.
    """
    if seconds == 0:
        return snap(source, time_ms)
    pictures = max(1, int(abs(seconds) * source.fps + Fraction(1, 2)))
    return step_frames(source, time_ms, pictures if seconds > 0 else -pictures)


def keep_offset(
    source: FrameSource, time_ms: int, target_ms: int, shown: Fraction | None = None
) -> int:
    """The instant that a step from ``time_ms`` goes to; ``target_ms`` is the one of the grid.

    ``shown`` is when the picture shown at ``time_ms`` shows, in seconds
    (:attr:`~bdstyler.encoders.ffmpeg.Frame.time`): the step goes to the picture that many
    pictures from it, so that each picture shows once, also from an instant just after a picture
    and on a video whose pictures are not those of the grid (a picture that starts after its
    sound). The instant keeps its place between two pictures where that shows the right one, and
    else is just before the picture. Without ``shown`` (no picture read yet), an instant between
    two pictures (a chapter's own) keeps its offset from the grid.
    """
    moved = frame_index(source, target_ms) - frame_index(source, time_ms)
    if shown is None:
        if time_ms == snap(source, time_ms):
            return target_ms
        offset = moved * 1000 * source.fps.denominator // source.fps.numerator
        return min(max(time_ms + offset, 0), last_frame_ms(source))
    period = 1000 / source.fps  # milliseconds from a picture to the next
    forward = source.late and target_ms >= time_ms > 0  # a step forward, in a late one
    if forward and shown * 1000 + period > source.duration_ms - period / 2:
        return time_ms  # the last picture shows: nothing comes after it
    if not moved:
        # the pictures of a late one go a little further than the grid: a step forward at the end
        # of the grid still goes to the next picture
        if not forward:
            return time_ms
        moved = 1
    if source.irregular and moved == 1:
        # no grid says when the next picture shows: just after this one, the first that shows is it
        return min(math.ceil(shown * 1000) + 1, last_frame_ms(source))
    # the grid shows the pictures of the video where it puts them (the times of a file are
    # rounded, a millisecond in Matroska)
    lead = shown * 1000 - frame_index(source, time_ms) * period
    if time_ms == snap(source, time_ms) and Fraction(-1, 2) <= lead <= 1:
        return target_ms
    wanted = shown * 1000 + moved * period  # when the picture that the step goes to shows
    instant = time_ms + moved * period
    # (before the first picture, a step back goes back in time, the picture staying the same)
    if (moved > 0 or shown * 1000 - time_ms < period) and not (
        wanted - period / 2 <= instant <= wanted - 1
    ):
        instant = wanted - 1
    return min(max(math.floor(instant), 0), last_frame_ms(source))


def frame_key(
    source: FrameSource,
    time_ms: int,
    width: int,
    height: int | None = None,
    fit: FrameFit = FrameFit.WIDTH,
) -> FrameKey:
    """The key of the picture of ``source`` at ``time_ms``, ``width`` pixels wide (a preview), or
    ``width`` x ``height`` with ``fit`` :attr:`~bdstyler.encoders.ffmpeg.FrameFit.COVER` (a
    thumbnail): the picture is then exactly that size, what overflows being cropped. For a
    slideshow, the picture of the photo of the chapter of ``time_ms`` (one ``stat`` of it).
    """
    if source.slides:
        number = max(0, bisect_right(source.slides, time_ms, key=lambda slide: slide[0]) - 1)
        path = source.slides[number][1]
        return FrameKey(
            path=path,
            stamp=_photo_stamp(path),
            stream=0,
            time_ms=0,
            width=width,
            deinterlace=False,
            height=height,
            fit=fit,
            photo_fit=source.photo_fit,
        )
    return FrameKey(
        path=source.path,
        stamp=source.stamp,
        stream=source.stream,
        time_ms=time_ms,
        width=width,
        deinterlace=source.interlaced,
        height=height,
        fit=fit,
    )


def background_key(path: Path) -> FrameKey | None:
    """The key of the first picture of the video behind a menu (since 2.8.0), as the editor shows
    it; ``None`` if the file is not there. One ``stat``.
    """
    try:
        status = path.stat()
    except OSError:
        return None
    if not stat.S_ISREG(status.st_mode):
        return None
    return FrameKey(
        path=path,
        stamp=(status.st_mtime_ns, status.st_size),
        stream=0,
        time_ms=0,
        width=BACKGROUND_WIDTH,
        deinterlace=True,
        background=True,
    )


def extract_for_preview(key: FrameKey, cancel: CancelCheck) -> Frame:
    """The picture that ``key`` stands for: one ffmpeg run, which lasts as long as the file takes
    to read and stops, killed, as soon as ``cancel`` says so (``OperationCancelled``).

    Blocking, so the interface runs it in a thread. The errors are those of
    :func:`~bdstyler.encoders.ffmpeg.extract_frame`: ``ToolError`` for ffmpeg missing or failing
    or the time limit (``NoFrameError`` when it writes no picture).
    """
    if key.photo_fit is not None:
        return _extract_photo(key, cancel)
    if key.background:  # as the disc reads it: its formats, its first video, its fields
        return extract_frame(
            key.path,
            0.0,
            stream="V:0",
            width=key.width,
            deinterlace=key.deinterlace,
            flagged_only=True,
            input_options=VIDEO_INPUT,
            cancel=cancel,
        )
    return extract_frame(
        key.path,
        key.time_ms / 1000,
        stream=key.stream,
        width=key.width,
        height=key.height,
        fit=key.fit,
        deinterlace=key.deinterlace,
        cancel=cancel,
    )


def _extract_photo(key: FrameKey, cancel: CancelCheck) -> Frame:
    """The picture of a key of a slideshow photo: the photo in the 16:9 picture of the disc, then,
    for a thumbnail, covering its box as a picture of a video does.
    """
    assert key.photo_fit is not None
    if key.height is None:  # a preview: the picture of the disc, at this width
        canvas = (key.width, max(1, round(key.width * 9 / 16)))
        return extract_picture(key.path, canvas=canvas, fit=key.photo_fit, cancel=cancel)
    wide = max(key.width, -(-key.height * 16 // 9))  # large enough to cover the box
    return extract_picture(
        key.path,
        canvas=(wide, max(1, round(wide * 9 / 16))),
        fit=key.photo_fit,
        box=(key.width, key.height),
        cancel=cancel,
    )


class FrameCache:
    """Pictures already extracted, within a budget of bytes: the one used least recently goes
    first once they weigh more than that.

    A picture that alone weighs more than the budget is not kept. A failure is not a picture:
    the caller puts nothing for it, so the next request tries again. Not thread-safe: only the
    interface thread touches it.
    """

    def __init__(self, budget_bytes: int = DEFAULT_BUDGET) -> None:
        if budget_bytes < 0:
            raise ValueError("a budget in bytes is not negative")
        self._budget = budget_bytes
        self._frames: OrderedDict[FrameKey, Frame] = OrderedDict()
        self._nbytes = 0

    def __len__(self) -> int:
        return len(self._frames)

    @property
    def nbytes(self) -> int:
        """Bytes of the pictures kept."""
        return self._nbytes

    def get(self, key: FrameKey) -> Frame | None:
        """The picture, which becomes the most recently used, or ``None``."""
        frame = self._frames.get(key)
        if frame is not None:
            self._frames.move_to_end(key)
        return frame

    def put(self, key: FrameKey, frame: Frame) -> None:
        """Keeps the picture (as the most recently used) and drops the oldest ones that no
        longer fit.
        """
        size = len(frame.rgba)
        if size > self._budget:
            return
        previous = self._frames.pop(key, None)
        if previous is not None:
            self._nbytes -= len(previous.rgba)
        self._frames[key] = frame
        self._nbytes += size
        while self._nbytes > self._budget:
            _, oldest = self._frames.popitem(last=False)
            self._nbytes -= len(oldest.rgba)

    def clear(self) -> None:
        self._frames.clear()
        self._nbytes = 0
