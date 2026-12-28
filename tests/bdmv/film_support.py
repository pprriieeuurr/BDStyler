"""What the tests of the plan share: an analyzed film, and the warnings the plan gives it."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from bdstyler.bdmv.plan import DiscPlan
from bdstyler.core.video_format import apply_video_format
from bdstyler.models import (
    FPS_23_976,
    AudioStreamInfo,
    FieldOrder,
    FrameRate,
    MediaInfo,
    Project,
    ScanType,
    SubtitleStreamInfo,
    Title,
    TrackSelection,
    VideoFormat,
    VideoStreamInfo,
)


def analyze_film(
    project: Project,
    *,
    codec: str = "h264",
    frame_rate: FrameRate | None = FPS_23_976,
    average_frame_rate: FrameRate | Literal["same"] | None = "same",
    scan: ScanType = ScanType.PROGRESSIVE,
    field_order: FieldOrder | None = None,
    interlaced_coding: bool | None = None,
    width: int = 1920,
    height: int = 1080,
    pixel_format: str = "yuv420p",
    display_aspect_ratio: str | None = None,
    audio: list[AudioStreamInfo] | None = None,
    subtitles: list[SubtitleStreamInfo] | None = None,
) -> Title:
    """Gives the movie of the sample project an ffprobe analysis (compliant video by default).
    Its pictures come at ``frame_rate``, unless ``average_frame_rate`` says another average.
    """
    film = project.titles[0]
    average = frame_rate if average_frame_rate == "same" else average_frame_rate
    film.media = MediaInfo(
        path=Path("films/demo.mkv"),
        duration_ms=3_600_000,
        video=VideoStreamInfo(
            index=0,
            codec=codec,
            profile="High",
            level="4.1",
            width=width,
            height=height,
            frame_rate=frame_rate,
            average_frame_rate=average,
            scan_type=scan,
            field_order=field_order,
            interlaced_coding=interlaced_coding,
            pixel_format=pixel_format,
            display_aspect_ratio=display_aspect_ratio,
        ),
        audio=audio
        if audio is not None
        else [
            AudioStreamInfo(index=1, codec="ac3", channels=6, bit_rate=448_000, language="fre"),
            AudioStreamInfo(index=2, codec="truehd", channels=8, language="eng"),
        ],
        subtitles=subtitles if subtitles is not None else [],
    )
    film.audio_tracks = [
        TrackSelection(stream_index=stream.index, language=stream.language)
        for stream in film.media.audio
    ]
    return film


def to_720(project: Project, rate: FrameRate | None = None) -> Project:
    """``project`` made a 720 disc as the application does it (its menus follow), at ``rate``
    instead of the one that the change picks, if given.
    """
    apply_video_format(project, VideoFormat.HD_720)
    if rate is not None:
        project.disc.frame_rate = rate
    return project


def film_warnings(plan: DiscPlan, film: Title) -> set[str]:
    """The codes of the warnings of the plan about ``film``."""
    return {w.code for w in plan.warnings if w.title_id == film.id}
