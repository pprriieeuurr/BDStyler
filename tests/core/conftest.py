"""Fixtures of the tests of ``tests/core`` that several files share."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest

from bdstyler.models import Project, Title

from .thumbnails_support import Camera


@pytest.fixture
def camera() -> Camera:
    return Camera()


@pytest.fixture
def video(analysed_title: Callable[..., Title], sample_project: Project) -> Callable[..., Title]:
    """``video(index=0, file_ms=3_600_000, **stream)``: the title ``index`` of the sample project,
    given an analysed video whose file is there (see ``analysed_title``; ``duration_ms=`` is that
    of the video stream)."""

    def give(index: int = 0, file_ms: int = 3_600_000, **stream: Any) -> Title:
        made = analysed_title(file_ms, **stream)
        title = sample_project.titles[index]
        title.source_path, title.media = made.source_path, made.media
        return title

    return give
