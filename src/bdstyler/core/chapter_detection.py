"""Chapters found in the video itself: at the black pictures, the silences or the cuts of the scene.

One pass of ffmpeg (:mod:`bdstyler.encoders.detection`) finds the intervals; this module says
what to look for and where, and what the intervals mean for chapters:

* :class:`Method` and :class:`Sensitivity`: what the user chooses, with their texts;
* :func:`request_for`: what to detect in a title (or why it cannot be): a
  :class:`DetectionRequest`, a snapshot that the background task owns;
* :func:`detect_chapters`: the job. It runs in a worker thread (it touches no model object and
  no widget) and returns the chapters, merged by
  :func:`~bdstyler.core.chapters.chapters_from_marks`; the document replaces the title's list
  afterwards, in one undo step.

A chapter goes where the black or the silence *ends* (the sequence starts when it stops), at the
cut for a scene change, and at the end of the overlap of a black and a silence for both together.
The thresholds of the three levels of sensitivity are the table :data:`_LEVELS`: ``NORMAL`` is the
set that was checked on real material, ``LOW`` and ``HIGH`` are starting points.

No Qt: the Android application and the command line will call it.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Final

from bdstyler.core.chapters import ChapterError, chapters_from_marks
from bdstyler.core.frames import Unavailable, frame_source, unavailable_text
from bdstyler.core.slideshow import chapters_locked_text
from bdstyler.encoders.detection import Detection, Detector, Interval, run_detection
from bdstyler.i18n import tr, tr_noop
from bdstyler.models import Chapter, Title
from bdstyler.tasks import TaskContext

__all__ = [
    "DEFAULT_MIN_GAP_MINUTES",
    "MAX_GAP_MINUTES",
    "MIN_GAP_MINUTES",
    "DetectionRequest",
    "Method",
    "Sensitivity",
    "audio_stream_for",
    "detect_chapters",
    "detections_for",
    "intersect",
    "marks_from_intervals",
    "request_for",
]

#: The gap between two chapters that the interface proposes (in minutes), and the range it lets
#: the user choose in: cuts closer than 30 s are noise rather than chapters, and a copied video
#: moves each chapter onto a key picture of its own. ``request_for`` itself takes any gap.
DEFAULT_MIN_GAP_MINUTES: Final = 2.0
MIN_GAP_MINUTES: Final = 0.5
MAX_GAP_MINUTES: Final = 240.0

#: A time that the log prints sits a hair below the millisecond it names once it is a float
#: (``1.005 * 1000`` is 1004.9999999999999): the milliseconds are rounded down with this much
#: slack, so as never to put a chapter *after* its picture, nor a millisecond before it.
_FLOAT_NOISE_MS: Final = 1e-6


class Method(StrEnum):
    """What the chapters are placed at."""

    BLACK = "black"
    SILENCE = "silence"
    #: Where a black picture and a silence are found together: the surest sign of an ad break.
    BLACK_AND_SILENCE = "black_and_silence"
    SCENES = "scenes"

    @property
    def label(self) -> str:
        """Its name, in the language of the interface."""
        return tr(_METHOD_LABELS[self])

    @property
    def needs_audio(self) -> bool:
        """The method listens to the sound of the file."""
        return self in (Method.SILENCE, Method.BLACK_AND_SILENCE)


class Sensitivity(StrEnum):
    """How many cuts are found: the higher, the more (and the less sure they are)."""

    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"

    @property
    def label(self) -> str:
        """Its name, in the language of the interface."""
        return tr(_SENSITIVITY_LABELS[self])


# The texts are French, marked here and translated where they are read (``label``).
_METHOD_LABELS: Final = {
    Method.BLACK: tr_noop("Images noires"),
    Method.SILENCE: tr_noop("Silences"),
    Method.BLACK_AND_SILENCE: tr_noop("Noir et silence"),
    Method.SCENES: tr_noop("Changements de scène"),
}
_SENSITIVITY_LABELS: Final = {
    Sensitivity.LOW: tr_noop("Basse"),
    Sensitivity.NORMAL: tr_noop("Normale"),
    Sensitivity.HIGH: tr_noop("Haute"),
}

#: What each detector is told at each level: ``(threshold, shortest interval in seconds)``.
#: Black: the level of luma that counts as black (0 to 1), silence: the level in dB below which
#: the sound is silent, scenes: the score of a cut (0 to 100; a cut has no duration, 0).
_LEVELS: Final = {
    (Detector.BLACK, Sensitivity.LOW): (0.06, 0.8),
    (Detector.BLACK, Sensitivity.NORMAL): (0.10, 0.5),
    (Detector.BLACK, Sensitivity.HIGH): (0.15, 0.3),
    (Detector.SILENCE, Sensitivity.LOW): (-45.0, 2.0),
    (Detector.SILENCE, Sensitivity.NORMAL): (-35.0, 1.5),
    (Detector.SILENCE, Sensitivity.HIGH): (-30.0, 1.0),
    (Detector.SCENES, Sensitivity.LOW): (25.0, 0.0),
    (Detector.SCENES, Sensitivity.NORMAL): (10.0, 0.0),
    (Detector.SCENES, Sensitivity.HIGH): (5.0, 0.0),
}


@dataclass(frozen=True, slots=True)
class DetectionRequest:
    """What to detect and where: everything the job needs, copied from the title.

    The streams are those that the method reads and no other (``None`` for the kind it does
    not read). ``picture_stream`` is the video stream of the file whatever the method: the times
    are counted on its clock, so that a silence is at the same instant of the picture as a black
    one (see :func:`~bdstyler.encoders.detection.run_detection`). ``duration_ms`` is the length
    of the *picture*: the chapters stay inside it, as the compilation demands.
    """

    #: The file, as an absolute path (ffmpeg runs in another folder).
    path: Path
    duration_ms: int
    method: Method
    sensitivity: Sensitivity
    #: The closest two chapters may be, and the shortest the last one may be.
    min_gap_ms: int
    video_stream: int | None
    audio_stream: int | None
    picture_stream: int

    def __post_init__(self) -> None:
        if self.duration_ms < 1:
            raise ValueError(f"the duration must be at least 1 ms, not {self.duration_ms}")
        if self.min_gap_ms < 1:
            raise ValueError(f"the minimum gap must be at least 1 ms, not {self.min_gap_ms}")
        if self.picture_stream < 0:
            raise ValueError(f"a stream index is not negative, not {self.picture_stream}")
        reads_video = self.method is not Method.SILENCE
        if (self.video_stream is not None) != reads_video:
            raise ValueError(f"the video stream does not fit the method {self.method.value}")
        if (self.audio_stream is not None) != self.method.needs_audio:
            raise ValueError(f"the audio stream does not fit the method {self.method.value}")


def audio_stream_for(title: Title) -> int | None:
    """The audio stream whose silences count: the one that the disc plays first.

    That is the first track of the title that is checked, in the order of the list, and that
    the file has; with none checked, the first audio stream of the file. ``None`` if the file
    has no sound (or was not analysed).
    """
    media = title.media
    if media is None:
        return None
    present = {stream.index for stream in media.audio}
    for track in title.audio_tracks:
        if track.enabled and track.stream_index in present:
            return track.stream_index
    return media.audio[0].index if media.audio else None


def request_for(
    title: Title, method: Method, sensitivity: Sensitivity, min_gap_ms: int
) -> DetectionRequest:
    """What to detect in ``title``, or why nothing can be: a
    :class:`~bdstyler.core.chapters.ChapterError` with a text for the user.

    The title must have an analysed video that is still there, as for the picture of a title
    (:func:`~bdstyler.core.frames.frame_source`: one ``stat``), and a sound for the methods that
    listen. ``min_gap_ms`` is the least distance between two chapters (the interface keeps it
    within :data:`MIN_GAP_MINUTES` and :data:`MAX_GAP_MINUTES`); a plain ``ValueError`` below
    1 ms.
    """
    if title.slideshow is not None:  # its chapters are its photos
        raise ChapterError(chapters_locked_text())
    source = frame_source(title)
    if isinstance(source, Unavailable):
        raise ChapterError(unavailable_text(source))
    media = title.media
    assert media is not None  # frame_source found it
    audio = audio_stream_for(title) if method.needs_audio else None
    if method.needs_audio and audio is None:
        raise ChapterError(
            tr("Ce fichier n'a pas de piste audio : la détection des silences est impossible.")
        )
    return DetectionRequest(
        path=source.path.absolute(),
        # the sound can outlast the picture: a chapter after the picture would be refused
        duration_ms=min(media.duration_ms, source.duration_ms),
        method=method,
        sensitivity=sensitivity,
        min_gap_ms=min_gap_ms,
        video_stream=None if method is Method.SILENCE else source.stream,
        audio_stream=audio,
        picture_stream=source.stream,
    )


def detections_for(request: DetectionRequest) -> list[Detection]:
    """What ffmpeg is asked to look for: one detection per stream read; the black one first for
    a black picture and a silence together.
    """
    detections: list[Detection] = []
    if request.video_stream is not None:
        detector = Detector.SCENES if request.method is Method.SCENES else Detector.BLACK
        detections.append(_detection(detector, request.video_stream, request.sensitivity))
    if request.audio_stream is not None:
        detections.append(_detection(Detector.SILENCE, request.audio_stream, request.sensitivity))
    return detections


def intersect(a: Sequence[Interval], b: Sequence[Interval], duration_s: float) -> list[Interval]:
    """The stretches that both ``a`` and ``b`` cover, longer than nothing.

    Each list holds the intervals of one detector: in order of time and apart (what
    :func:`~bdstyler.encoders.detection.parse_log` gives). An interval with no end lasts to
    ``duration_s``. Intervals that only touch have nothing in common.
    """
    common: list[Interval] = []
    first = second = 0
    while first < len(a) and second < len(b):
        end_a, end_b = _end(a[first], duration_s), _end(b[second], duration_s)
        start = max(a[first].start_s, b[second].start_s)
        end = min(end_a, end_b)
        if end > start:
            common.append(Interval(start, end))
        if end_a <= end_b:  # the one that ends first has nothing more to give
            first += 1
        else:
            second += 1
    return common


def marks_from_intervals(
    method: Method, results: Sequence[Sequence[Interval]], duration_ms: int
) -> list[int]:
    """The instants, in whole milliseconds, that the intervals of a detection stand for.

    ``results`` is what ``run_detection`` returned for :func:`detections_for`. The mark of an
    interval is its end (a cut is an interval of no length: its instant), and of a black
    picture and a silence together the end of each overlap. What lasts to the end of the file
    ends at ``duration_ms``: its mark is not inside the video (``chapters_from_marks`` drops
    it). Milliseconds are rounded down, never after the picture.
    """
    duration_s = duration_ms / 1000
    found: Sequence[Interval]
    if method is Method.BLACK_AND_SILENCE:
        black, silence = results
        found = intersect(black, silence, duration_s)
    else:
        (found,) = results
    ends = [_end(interval, duration_s) for interval in found]
    return [max(0, math.floor(seconds * 1000 + _FLOAT_NOISE_MS)) for seconds in ends]


def detect_chapters(request: DetectionRequest, context: TaskContext | None = None) -> list[Chapter]:
    """Runs the detection of ``request`` and returns the chapters it found, the first at 0.

    Blocking (the whole file is decoded, which takes minutes for a film): the interface runs it
    in a task with progress and Cancel. It reads no model object, so it can run in a worker
    thread. Raises :class:`~bdstyler.tasks.OperationCancelled` when the context says stop, and
    the errors of :func:`~bdstyler.encoders.detection.run_detection` (ffmpeg missing or without
    the filter, a stream or a file it cannot read). A list of one chapter means that nothing
    was found.
    """
    if context is None:
        context = TaskContext()
    message = tr("Recherche des chapitres dans « {name} »…").format(name=request.path.name)
    context.report(message, 0.0)
    results = run_detection(
        request.path,
        detections_for(request),
        duration_s=request.duration_ms / 1000,
        picture_stream=request.picture_stream,
        on_fraction=context.window(0.0, 1.0, message),
        cancel=context.cancel,
    )
    context.check()  # a stop asked after the last report must not be forgotten
    marks = marks_from_intervals(request.method, results, request.duration_ms)
    return chapters_from_marks(marks, request.duration_ms, min_gap_ms=request.min_gap_ms)


# --------------------------------------------------------------------------- #
# Internals
# --------------------------------------------------------------------------- #
def _detection(detector: Detector, stream: int, sensitivity: Sensitivity) -> Detection:
    threshold, shortest = _LEVELS[detector, sensitivity]
    return Detection(detector, stream, threshold, shortest)


def _end(interval: Interval, duration_s: float) -> float:
    """Where the interval ends: the end of the file for one that has no end."""
    return duration_s if interval.end_s is None else interval.end_s
