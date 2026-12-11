"""What the tests of the clip command share: the command of a movie, built from the real
functions of the pinned ``bdmvkit`` (no ffmpeg run), and the graph of its video.
"""

from __future__ import annotations

import importlib
from pathlib import Path
from typing import Any

import pytest

from bdstyler.bdmv.bdmvkit_writer import _clip_command, _ClipJob, _ClipTrack
from bdstyler.bdmv.plan import TitlePlan
from bdstyler.models import FieldOrder, VideoFormat

FPS = {"23.976": (24000, 1001), "25": (25, 1), "29.97": (30000, 1001)}
#: The rates of a 720 disc: 25 and 29.97 are written at twice their rate there.
FPS_720 = {"23.976": (24000, 1001), "50": (50, 1), "59.94": (60000, 1001)}


def command_for(
    *,
    deinterlace: bool = False,
    field_coding: FieldOrder | None = None,
    fields_built: bool = False,
    frame_pick: int = 1,
    fps: tuple[int, int] = (24000, 1001),
    video_stream: int = 0,
    copy: bool = False,
    tracks: tuple[_ClipTrack, ...] = (_ClipTrack(1, "ac3", 2),),
    draft: bool = False,
    video_bps: int | None = None,
    video_format: VideoFormat = VideoFormat.HD_1080,
    high: bool = False,
) -> list[str]:
    """The ffmpeg command of the clip of a movie at ``fps``, as the writer builds it."""
    encode: Any = pytest.importorskip("bdmvkit.encode")
    formats = importlib.import_module("bdmvkit.formats")
    title = TitlePlan(
        number=1,
        source_id="t",
        name="Film",
        source=Path("film.mkv"),
        chapters=(0.0, 600.0),
        audio=(),
        deinterlace=deinterlace,
        field_coding=field_coding,
        fields_built=fields_built,
        frame_pick=frame_pick,
    )
    job = _ClipJob(
        title=title,
        video_stream=video_stream,
        tracks=tracks,
        duration_s=59.5,
        copy=copy,
        video_bps=video_bps,
    )
    return _clip_command(
        encode,
        formats,
        "ffmpeg",
        job,
        Path("out.m2ts"),
        fps=fps,
        draft=draft,
        high=high,
        video_format=video_format,
    )


def graph_of(command: list[str]) -> str:
    return command[command.index("-filter_complex") + 1]


def fit_filter(fps: tuple[int, int]) -> str:
    encode: Any = pytest.importorskip("bdmvkit.encode")
    return str(encode.fit_filter(fps))


def x264_params(command: list[str]) -> str:
    """The ``-x264-params`` of a command."""
    return command[command.index("-x264-params") + 1]
