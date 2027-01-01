"""Common interface of the BDMV folder writers.

``BdmvWriter`` is the only thing the rest of the application knows about the disc format: a
writer receives a :class:`~bdstyler.bdmv.plan.DiscPlan` and the folder of the rasterized images,
and produces a ``BDMV/`` folder ready for the ISO image. The current implementation relies on
``bdmvkit`` (:mod:`bdstyler.bdmv.bdmvkit_writer`); a native writer could replace it without the
application changing (docs/BLURAY_MENUS.md §6, option D).

Contract:

* ``missing_requirements`` says what is missing (library, program, an encoder of a program):
  nothing runs but a short question to a program, asked once for a given executable;
* ``unsupported`` lists what this backend cannot write in this plan (frame rate, size…);
* ``size_bound`` says how much room the disc may take at most, before anything is encoded;
* ``video_rates`` says, when the plan fits the video to the disc, the average rate each movie
  gets, before anything is encoded;
* ``write`` refuses a non-empty output folder, reports progress, stops on request
  (:class:`~bdstyler.tasks.OperationCancelled`) and raises :class:`~bdstyler.tasks.ToolError`
  (or a subclass) for any expected failure.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol, runtime_checkable

from bdstyler.bdmv.plan import DiscPlan
from bdstyler.tasks import CancelCheck, ProgressCallback

__all__ = ["BdmvWriter", "WriteOptions", "WriteResult"]


@dataclass(frozen=True, slots=True, kw_only=True)
class WriteOptions:
    """Settings of a write (none of them is needed in normal use)."""

    #: Fast encoding (x264 "ultrafast"): Baseline profile video, **not Blu-ray compliant**.
    #: Reserved for trials and tests; the result carries a warning.
    draft: bool = False
    #: Working folder for the encoded clips. By default: a hidden folder created *inside* the output
    #: (same volume, hence an instant move to ``BDMV/STREAM``) and deleted at the end.
    work_dir: Path | None = None
    #: Do not delete the working folder created by default (diagnostics).
    keep_work_dir: bool = False


@dataclass(frozen=True, slots=True)
class WriteResult:
    disc_dir: Path  # disc root: contains ``BDMV/`` and ``CERTIFICATE/``
    clips: tuple[Path, ...]  # ``BDMV/STREAM/*.m2ts`` files
    #: Writer-specific warnings (see also ``DiscPlan.warnings``).
    warnings: tuple[str, ...] = ()


@runtime_checkable
class BdmvWriter(Protocol):
    """Writes a BDMV folder from a plan."""

    name: str

    def missing_requirements(self) -> list[str]:
        """Items to install for the writer to work (empty list = ready)."""
        ...

    def unsupported(self, plan: DiscPlan) -> list[str]:
        """What this backend cannot write in ``plan`` (empty list = everything is handled)."""
        ...

    def size_bound(self, plan: DiscPlan) -> int | None:
        """Most room (bytes) that the written disc may take, file system included; ``None``:
        unknown (a movie of unknown length).
        """
        ...

    def video_rates(self, plan: DiscPlan) -> tuple[int, ...] | None:
        """Average video rate (bit/s) of each movie when ``plan`` fits the video to the disc;
        ``None`` for an encoding at constant quality, while a movie's length is unknown, or when
        nothing is left for the picture (``unsupported`` says so).
        """
        ...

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
        """Writes the disc to ``out_dir`` (empty or absent); images come from ``assets_dir``."""
        ...
