"""Common contract of long tasks: progress, cancellation and tool errors.

This module imports nothing from the project: ``bdmv``, ``encoders`` and ``core`` can
therefore all use it without creating a dependency cycle, and nothing here touches Qt. The
interface layer adapts these Python callbacks to signals (``gui/compile_dialog.py``).
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass

from bdstyler.i18n import join_list, tr

#: ``(message, fraction)`` — ``fraction`` goes from 0.0 to 1.0 (overall progress of the task).
ProgressCallback = Callable[[str, float], None]
#: Polled regularly by the task; returns ``True`` when the user requests a stop.
CancelCheck = Callable[[], bool]


class OperationCancelled(Exception):
    """The task was interrupted at the user's request (this is not an error)."""


class ToolError(Exception):
    """An external tool or a library failed; the message is addressed to the user."""


class BackendUnavailableError(ToolError):
    """The backend cannot serve: Python library or external program missing."""


class BackendError(ToolError):
    """The backend failed while writing (unreadable source file, tool error…)."""


class UnsupportedPlanError(BackendError):
    """The plan asks for something that this backend cannot write."""

    def __init__(self, problems: Sequence[str]) -> None:
        self.problems = tuple(problems)
        super().__init__(
            tr("Plan non pris en charge : {problems}").format(problems=join_list(self.problems))
        )


@dataclass(slots=True)
class TaskContext:
    """Groups progress and cancellation, so that each step stays readable.

    ``report`` and ``window`` are also cancellation points: a task that regularly reports its
    progress therefore stops by itself after a ``cancel``.
    """

    progress: ProgressCallback | None = None
    cancel: CancelCheck | None = None

    def check(self) -> None:
        """Raises :class:`OperationCancelled` if a stop was requested."""
        if self.cancel is not None and self.cancel():
            raise OperationCancelled

    def report(self, message: str, fraction: float) -> None:
        self.check()
        if self.progress is not None:
            self.progress(message, min(1.0, max(0.0, fraction)))

    def window(self, start: float, end: float, message: str) -> Callable[[float], None]:
        """Sub-progress callback: ``f(0..1)`` is brought into ``[start, end]``."""

        def callback(fraction: float) -> None:
            self.report(message, start + (end - start) * fraction)

        return callback

    def scaled(self, start: float, end: float) -> TaskContext:
        """Context of a subtask: its 0..1 progress takes up ``[start, end]`` of ours."""
        parent = self.progress
        if parent is None:
            return self

        def mapped(message: str, fraction: float) -> None:
            parent(message, start + (end - start) * fraction)

        return TaskContext(progress=mapped, cancel=self.cancel)
