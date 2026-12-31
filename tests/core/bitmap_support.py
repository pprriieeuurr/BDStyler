"""What the tests of the conversion of picture subtitles share: small pictures written as PNG files
as ffmpeg writes them, a stand-in for the two tools that read a source (ffprobe and ffmpeg), and
the plans of a movie with picture tracks.
"""

from __future__ import annotations

import shutil
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from fractions import Fraction
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from bdstyler.bdmv.plan import AudioPlan, SubtitlePlan, SubtitleSource, TitlePlan
from bdstyler.core.bitmap_subtitles import BitmapTask
from bdstyler.encoders.sub2video import CanvasGroup, SourceFacts
from bdstyler.models import FPS_23_976
from bdstyler.tasks import OperationCancelled

from ..encoders.png_support import png

__all__ = ["FRAME", "Fake", "blank", "facts_of", "job_of", "movie", "picture", "write_frames"]

#: The frame of the pictures in these tests: small, so that a test does not wait for 8 MB frames.
FRAME = (64, 36)
YELLOW = (255, 255, 0)


def picture(
    color: tuple[int, int, int] = YELLOW,
    box: tuple[int, int, int, int] = (10, 20, 20, 8),
    alpha: int = 255,
    frame: tuple[int, int] = FRAME,
) -> bytes:
    """A picture of ``frame`` (RGBA, straight alpha): transparent, with a rectangle (left, top,
    width, height) of ``color`` at ``alpha``."""
    width, height = frame
    left, top, wide, high = box
    pixels = bytearray(width * height * 4)
    line = bytes((*color, alpha)) * wide
    for row in range(top, top + high):
        start = (row * width + left) * 4
        pixels[start : start + len(line)] = line
    return bytes(pixels)


def blank(frame: tuple[int, int] = FRAME) -> bytes:
    """A picture of nothing: the canvas that ffmpeg gives when a subtitle goes away."""
    return bytes(frame[0] * frame[1] * 4)


def write_frames(
    folder: Path,
    frames: Mapping[int, bytes] | Sequence[tuple[int, bytes]],
    frame: tuple[int, int] = FRAME,
) -> None:
    """The pictures of one track in ``folder``, as the extraction names them: by their time in
    sixteenths of a millisecond, the millisecond times 16 plus the rank of the picture among those
    of that millisecond (``<ms * 16 + rank>.png``). ``frames``: the picture of each time in ms, or,
    when several come at one time, a sequence of (ms, picture) in the order that they were made."""
    folder.mkdir(parents=True, exist_ok=True)
    ranks: Counter[int] = Counter()
    for millis, pixels in frames.items() if isinstance(frames, Mapping) else frames:
        (folder / f"{millis * 16 + ranks[millis]}.png").write_bytes(png(*frame, pixels))
        ranks[millis] += 1


def facts_of(
    video: tuple[int, int] | None = (720, 480),
    sar: Fraction = Fraction(1),
    origin: float = 0.0,
    codecs: Mapping[int, str] | None = None,
) -> SourceFacts:
    """What the source says: a video of ``video`` pixels whose pixels are ``sar`` wide, its clock
    starting at ``origin``, and the codec of each subtitle stream (a VobSub at stream 3 and at
    stream 5 by default, as the tracks of :func:`movie`)."""
    return SourceFacts(
        video_size=video,
        sar=sar,
        origin_s=origin,
        declared={},
        codecs={3: "dvd_subtitle", 5: "dvd_subtitle"} if codecs is None else codecs,
    )


def movie(
    number: int = 1,
    streams: Sequence[int] = (3,),
    *,
    source: str = "film.mkv",
    audio: Sequence[int | None] = (1,),
    duration: float | None = 60.0,
    copy: bool = False,
    first: int = 1,
) -> tuple[TitlePlan, list[BitmapTask]]:
    """A movie with a converted track for each of ``streams``: its plan, and the tasks of the
    pipeline (movie, number of the track on the disc from ``first``, plan of the track)."""
    subtitles = tuple(
        SubtitlePlan(
            source=SubtitleSource.BITMAP,
            language="fre",
            stream_index=stream,
            asset=f"subtitles/t{number:02d}_s{k:02d}.sup",
        )
        for k, stream in enumerate(streams, first)
    )
    plan = TitlePlan(
        number=number,
        source_id=f"t{number}",
        name=f"Film {number}",
        source=Path(source),
        chapters=(0.0,),
        audio=tuple(AudioPlan(stream_index=index) for index in audio),
        subtitles=subtitles,
        duration_s=duration,
        copy_video=copy,
    )
    return plan, [(plan, k, sub) for k, sub in enumerate(subtitles, first)]


def job_of(folder: Path, frame: tuple[int, int] = FRAME) -> Any:
    """What the conversion reads of a compile job: the frame and the rate of the disc, and the
    folder of the streams to write."""
    plan = SimpleNamespace(frame_size=frame, frame_rate=FPS_23_976)
    return SimpleNamespace(plan=plan, assets_dir=folder)


class Fake:
    """Stands in for ffprobe and ffmpeg: ``frames`` are the pictures of each stream index of the
    source, by time in ms; what was asked is kept in ``probed`` and ``extracted``."""

    def __init__(
        self,
        frames: Mapping[int, Mapping[int, bytes]],
        *,
        facts: SourceFacts | None = None,
        on_extract: Callable[[], None] | None = None,
        size: tuple[int, int] | None = None,
    ) -> None:
        self.frames = frames
        self.facts = facts or facts_of(codecs=dict.fromkeys(frames, "dvd_subtitle"))
        self.on_extract = on_extract
        self.size = size  # the size of the pictures, when it is not the frame that is asked for
        self.probed: list[tuple[Path, list[int]]] = []
        self.extracted: list[dict[str, Any]] = []

    def probe(self, path: Path, audio_streams: Sequence[int] = ()) -> SourceFacts:
        self.probed.append((path, list(audio_streams)))
        return self.facts

    def extract(
        self,
        source: Path,
        groups: Sequence[CanvasGroup],
        frame: tuple[int, int],
        rect: Any,
        **options: Any,
    ) -> None:
        self.extracted.append(
            {"source": source, "groups": list(groups), "frame": frame, "rect": rect, **options}
        )
        if self.on_extract is not None:
            self.on_extract()
        cancel = options.get("cancel")
        if cancel is not None and cancel():
            raise OperationCancelled
        folder = options["folder"]
        shutil.rmtree(folder, ignore_errors=True)
        for group in groups:
            for track in group.tracks:
                write_frames(folder / track.folder, self.frames[track.stream], self.size or frame)
