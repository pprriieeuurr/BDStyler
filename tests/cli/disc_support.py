"""What the tests of ``--frame-rate`` and ``--video-format`` share: a disc writer that writes a
pretend disc (and judges plans as the real one does), the sample project made into a file, and
what proves that a file was not written. ``tests/cli/conftest.py`` makes ``writer`` and
``project_file`` fixtures of the whole folder.
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from bdstyler import cli
from bdstyler.bdmv import DiscPlan, WriteOptions, WriteResult
from bdstyler.bdmv.bdmvkit_writer import BdmvkitWriter
from bdstyler.core.project_io import save_project
from bdstyler.models import (
    FPS_25,
    AudioStreamInfo,
    FrameRate,
    MediaInfo,
    Project,
    VideoStreamInfo,
)
from bdstyler.tasks import CancelCheck, ProgressCallback


@dataclasses.dataclass
class Writer:
    """A disc writer that writes a pretend disc and keeps the plans it was given. It refuses what
    the real one refuses (``BdmvkitWriter.unsupported``): the sentences are the real ones.
    """

    name: str = "faux"
    plans: list[DiscPlan] = dataclasses.field(default_factory=list)

    def missing_requirements(self) -> list[str]:
        return []

    def unsupported(self, plan: DiscPlan) -> list[str]:
        self.plans.append(plan)
        return BdmvkitWriter().unsupported(plan)

    def size_bound(self, plan: DiscPlan) -> int | None:
        return 1_000_000_000

    def video_rates(self, plan: DiscPlan) -> tuple[int, ...] | None:
        return None

    def write(
        self,
        plan: DiscPlan,
        assets_dir: Path,
        out_dir: Path,
        *,
        options: WriteOptions | None = None,
        progress: ProgressCallback | None = None,
        cancel: CancelCheck | None = None,
    ) -> WriteResult:
        (out_dir / "BDMV" / "STREAM").mkdir(parents=True)
        (out_dir / "BDMV" / "index.bdmv").write_bytes(b"INDX0200")
        return WriteResult(disc_dir=out_dir, clips=(), warnings=())

    @property
    def rates(self) -> list[FrameRate]:
        """The frame rate of each plan that was judged or written, in order."""
        return [plan.frame_rate for plan in self.plans]


@pytest.fixture
def writer(monkeypatch: pytest.MonkeyPatch) -> Writer:
    fake = Writer()
    monkeypatch.setattr(cli, "default_writer", lambda: fake)
    monkeypatch.setattr(cli, "default_iso_backend", lambda: None)
    return fake


def media(rate: FrameRate) -> MediaInfo:
    """A phone video at ``rate``, analysed: the plan can say what becomes of it."""
    return MediaInfo(
        path=Path("films/demo.mkv"),
        container="matroska,webm",
        duration_ms=3_600_000,  # the chapters of the sample are inside
        video=VideoStreamInfo(codec="h264", width=1920, height=1080, frame_rate=rate),
        audio=[AudioStreamInfo(codec="aac", channels=2)],
    )


@pytest.fixture
def project_file(sample_project: Project, sample_media: Path) -> Path:
    """The sample project, at 23.976, whose film was filmed at 25."""
    sample_project.titles[0].media = media(FPS_25)
    path = sample_media / "demo.bdstyler"
    save_project(sample_project, path)
    return path


def digest(path: Path) -> tuple[str, int]:
    """What proves that a file was not written: its bytes and its time."""
    return hashlib.sha256(path.read_bytes()).hexdigest(), path.stat().st_mtime_ns


def warnings_of(project: Path, run_cli: Callable[..., int], capsys: Any, *args: str) -> list[str]:
    assert run_cli("validate", project, "--json", *args) == cli.SUCCESS
    return list(json.loads(capsys.readouterr().out)["warnings"])
