"""What the tests of the qualification disc share (``test_qualification_cadence.py``,
``test_qualification_720.py``): the analysis of the media that the tool makes, the sources it
writes, and the JSON of a project made comparable.
"""

from __future__ import annotations

import importlib.util
import json
import re
import sys
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from bdstyler.core import qualification as q
from bdstyler.core.project_io import project_to_dict
from bdstyler.models import (
    AudioStreamInfo,
    FrameRate,
    MediaInfo,
    Project,
    ScanType,
    SubtitleStreamInfo,
    VideoStreamInfo,
)

FRAME_1080 = (1920, 1080)
TOOLS = Path(__file__).resolve().parents[2] / "tools"


def tool_modules() -> list[str]:
    """The modules of ``tools/`` that are in ``sys.modules`` (a tool imports its siblings)."""
    return [
        loaded
        for loaded, module in sys.modules.items()
        if Path(getattr(module, "__file__", None) or "").parent == TOOLS
    ]


def load_tool(monkeypatch: pytest.MonkeyPatch, filename: str) -> Iterator[ModuleType]:
    """``tools/<filename>`` loaded by its path, as the script finds it (the fixture of a test that
    reads a variant of the qualification tool); nothing stays in ``sys.modules`` afterwards, nor
    anything it imported from ``tools/``.
    """
    monkeypatch.syspath_prepend(str(TOOLS))
    name = f"bdstyler_{Path(filename).stem}_unit"
    spec = importlib.util.spec_from_file_location(name, TOOLS / filename)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module  # dataclasses looks for it there
    try:
        spec.loader.exec_module(module)
        yield module
    finally:
        for loaded in [name, *tool_modules()]:
            sys.modules.pop(loaded, None)


def make_sources(folder: Path) -> q.QualificationSources:
    """The sources of the tool, their subtitle files written (the media themselves are not)."""
    result = q.QualificationSources(
        film=folder / "film.mkv",
        bonus=folder / "bonus.mkv",
        film_srt=folder / "film.fr.srt",
        bonus_srt=folder / "bonus.fr.srt",
        bonus_srt_en=folder / "bonus.en.srt",
        cadence=folder / "cadence.mkv",
    )
    result.film_srt.write_text(q.film_subtitles_fr(), encoding="utf-8")
    result.bonus_srt.write_text(q.bonus_subtitles_fr(), encoding="utf-8")
    result.bonus_srt_en.write_text(q.bonus_subtitles_en(), encoding="utf-8")
    return result


def video(seconds: int, rate: FrameRate, size: tuple[int, int] = FRAME_1080) -> VideoStreamInfo:
    found = VideoStreamInfo(
        index=0, codec="h264", width=size[0], height=size[1], frame_rate=rate,
        average_frame_rate=rate, duration_ms=seconds * 1000,
    )  # fmt: skip
    found.scan_type = ScanType.PROGRESSIVE
    found.pixel_format = "yuv420p"
    return found


def analysis(
    path: Path, seconds: int, rate: FrameRate, size: tuple[int, int] = FRAME_1080, **tracks: Any
) -> MediaInfo:
    """What the analysis of a medium that the tool makes gives."""
    audio = tracks.get("audio") or [
        AudioStreamInfo(index=1, codec="ac3", channels=2, bit_rate=192_000, language="fre")
    ]
    return MediaInfo(
        path=path,
        duration_ms=seconds * 1000,
        video=video(seconds, rate, size),
        audio=audio,
        subtitles=tracks.get("subtitles") or [],
    )


def media(
    sources: q.QualificationSources,
    rate: FrameRate,
    twice: FrameRate | None = None,
    size: tuple[int, int] = FRAME_1080,
) -> dict[str, Any]:
    """The analyses that ``build_project`` takes: media at ``rate`` and ``size``, and a source
    at ``twice`` (the cadence discs).
    """
    film = analysis(
        sources.film,
        240,
        rate,
        size,
        audio=[
            AudioStreamInfo(index=1, codec="ac3", channels=2, bit_rate=192_000, language="fre"),
            AudioStreamInfo(index=2, codec="aac", channels=6, bit_rate=384_000, language="eng"),
        ],
        subtitles=[
            SubtitleStreamInfo(index=3, codec="subrip", language="eng"),
            SubtitleStreamInfo(index=4, codec="hdmv_pgs_subtitle", language="ger"),
        ],
    )
    found: dict[str, Any] = {
        "film_info": film,
        "bonus_info": analysis(sources.bonus, 185, rate, size),
    }
    if twice is not None and sources.cadence is not None:
        found["cadence_info"] = analysis(sources.cadence, 185, twice, size)
    return found


def numbered(value: Any) -> str:
    """The JSON of ``value`` (a project as ``project_to_dict`` gives it, or a part of one), its
    identifiers numbered by their first appearance (they are drawn at random, and say nothing about
    what the project is).
    """
    text = json.dumps(value, sort_keys=True, ensure_ascii=False)
    seen: dict[str, int] = {}
    return re.sub(r"\b[0-9a-f]{32}\b", lambda m: f"#{seen.setdefault(m.group(0), len(seen))}", text)


def normalized(project: Project) -> str:
    """The JSON of a project, its identifiers numbered by their first appearance."""
    return numbered(project_to_dict(project))


def key_paths(value: Any, prefix: str = "") -> set[str]:
    """Every path of keys of a JSON value (the list items under one name): its shape."""
    if isinstance(value, dict):
        found = {f"{prefix}/{key}" for key in value}
        for key, item in value.items():
            found |= key_paths(item, f"{prefix}/{key}")
        return found
    if isinstance(value, list):
        return set().union(*(key_paths(item, prefix) for item in value)) if value else set()
    return set()
