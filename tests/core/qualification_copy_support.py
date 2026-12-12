"""What the tests of the qualification disc made with ``--copy [FORMAT]`` share: the seven formats
as the command line names them and what each is, the analysis of a bonus of each, and the project
and the plan of the disc of each.
"""

from __future__ import annotations

from typing import Any

import pytest

from bdstyler.bdmv.plan import DiscPlan, compile_project
from bdstyler.core import qualification as q
from bdstyler.core import qualification_copy as qc
from bdstyler.models import (
    FPS_23_976,
    FPS_25,
    FPS_29_97,
    FPS_50,
    FPS_59_94,
    FieldOrder,
    Project,
    ScanType,
    VideoFormat,
    VideoStreamInfo,
)

from .qualification_support import media, video

#: The seven rows of the table of the copy as the command line names them, written out here so that
#: a table or a name that moves is seen.
KEYS = [
    "1080p23.976",
    "1440x1080p23.976",
    "1080i25",
    "1080i29.97",
    "720p23.976",
    "720p50",
    "720p59.94",
]
OTHERS = KEYS[1:]
#: What each variant is: the format of the disc, the size of the bonus and of the picture of the
#: disc, whether the bonus is interlaced, and its rate as ffmpeg writes it.
FACTS = {
    "1080p23.976": (VideoFormat.HD_1080, (1920, 1080), (1920, 1080), False, "24000/1001"),
    "1440x1080p23.976": (VideoFormat.HD_1080, (1440, 1080), (1920, 1080), False, "24000/1001"),
    "1080i25": (VideoFormat.HD_1080, (1920, 1080), (1920, 1080), True, "25"),
    "1080i29.97": (VideoFormat.HD_1080, (1920, 1080), (1920, 1080), True, "30000/1001"),
    "720p23.976": (VideoFormat.HD_720, (1280, 720), (1280, 720), False, "24000/1001"),
    "720p50": (VideoFormat.HD_720, (1280, 720), (1280, 720), False, "50"),
    "720p59.94": (VideoFormat.HD_720, (1280, 720), (1280, 720), False, "60000/1001"),
}  # fmt: skip
#: Twice the rate of each, as ffmpeg writes it (the pictures of an interlaced bonus are woven from
#: two pictures of a source at that rate).
TWICE = {
    "1080p23.976": "48000/1001", "1440x1080p23.976": "48000/1001", "1080i25": "50",
    "1080i29.97": "60000/1001", "720p23.976": "48000/1001", "720p50": "100",
    "720p59.94": "120000/1001",
}  # fmt: skip
RATES = {
    "1080p23.976": FPS_23_976, "1440x1080p23.976": FPS_23_976, "1080i25": FPS_25,
    "1080i29.97": FPS_29_97, "720p23.976": FPS_23_976, "720p50": FPS_50, "720p59.94": FPS_59_94,
}  # fmt: skip
#: What the disc of each variant declares (BD-ROM codes): the video format and the rate.
CODES = {
    "1080p23.976": (6, 1), "1440x1080p23.976": (6, 1), "1080i25": (4, 3), "1080i29.97": (4, 4),
    "720p23.976": (5, 1), "720p50": (5, 6), "720p59.94": (5, 7),
}  # fmt: skip
EVERY = pytest.mark.parametrize("key", KEYS)
OTHER = pytest.mark.parametrize("key", OTHERS)


def stream(found: qc.CopyVariant) -> VideoStreamInfo:
    """What the analysis of the bonus of ``found``, encoded for a Blu-ray, says."""
    result = video(185, found.rate, found.size)
    result.profile, result.level, result.display_aspect_ratio = "High", "4.1", "16:9"
    if found.interlaced:
        result.scan_type, result.field_order = ScanType.INTERLACED, FieldOrder.TFF
    return result


def analyses(sources: q.QualificationSources, found: qc.CopyVariant) -> dict[str, Any]:
    """The media of the tool for the disc of ``found``: all of its size and its rate."""
    infos = media(sources, found.rate, size=found.frame)
    infos["bonus_info"].video = stream(found)
    return infos


def copied(sources: q.QualificationSources, key: str, **options: Any) -> Project:
    return q.build_project(
        sources, **analyses(sources, qc.variant(key)), copy_variant=key, **options
    )


def planned(sources: q.QualificationSources, key: str) -> tuple[DiscPlan, Project]:
    project = copied(sources, key)
    return compile_project(project), project
