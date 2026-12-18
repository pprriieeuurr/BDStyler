"""What the tests of the pure functions of ``core/tracks.py`` for the subtitle tracks share: the
three tracks that they change one of, and a stream of a video.
"""

from __future__ import annotations

from pathlib import Path

from bdstyler.models import SubtitleColor, SubtitleStreamInfo, SubtitleTrack

__all__ = ["stream", "three_tracks"]


def three_tracks(file: str = "film.ger.srt") -> list[SubtitleTrack]:
    """A text track of the video (the default one), a track of it that is not on the disc, and a
    file called ``file`` that is yellow."""
    return [
        SubtitleTrack(stream_index=3, language="fre", default=True),
        SubtitleTrack(stream_index=4, language="eng", enabled=False),
        SubtitleTrack(path=Path(file), language="ger", color=SubtitleColor.YELLOW),
    ]


def stream(index: int, codec: str, *, forced: bool = False) -> SubtitleStreamInfo:
    """A French subtitle stream of the video, forced or not."""
    return SubtitleStreamInfo(index=index, codec=codec, language="fre", forced=forced)
