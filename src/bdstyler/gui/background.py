"""A task outside the interface thread, behind a progress dialog that can cancel it.

Analysing videos with ffprobe (up to a minute for a file that does not answer) and looking for
a project's lost files in a folder (up to 200 000 files) used to run in the interface thread,
under a wait cursor: the window froze, and nothing could stop them. :func:`run_task` runs such
a task in a worker thread and returns its result, so that the calling code stays sequential.

Meanwhile a dialog, modal for the window from the start, shows what the task reports through
its :class:`~bdstyler.tasks.TaskContext`. Cancel (or Escape, or closing the dialog) asks the
task to stop: it does at its next ``report`` or ``check``, and the dialog says so until then.
"""

from __future__ import annotations

import threading
from collections.abc import Callable
from typing import TypeVar, cast

from PySide6.QtCore import QEventLoop, Qt, QThread, Signal
from PySide6.QtWidgets import QLabel, QProgressBar, QWidget

from bdstyler.i18n import tr
from bdstyler.tasks import OperationCancelled, TaskContext

from .design.dialog import ShellDialog
from .output_parts import dialog_button

__all__ = ["TaskDialog", "run_task"]

T = TypeVar("T")

_STEPS = 1000  # resolution of the bar


class TaskDialog(ShellDialog):
    """Progress of a task run by :func:`run_task`; its Cancel button asks the task to stop."""

    def __init__(self, text: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("taskDialog")
        self.setWindowTitle("BDStyler")
        self.setWindowModality(Qt.WindowModality.WindowModal)
        self.setMinimumWidth(420)
        self.label = QLabel(text)
        self.label.setWordWrap(True)
        self.bar = QProgressBar()
        self.bar.setRange(0, 0)  # busy, until the task says how far it is
        self.bar.setTextVisible(False)
        self.cancel_button = dialog_button(tr("Annuler"))
        self.cancel_button.setAutoDefault(False)  # Enter does not cancel
        self.cancel_button.clicked.connect(self.reject)
        self.body_layout.setContentsMargins(24, 18, 24, 18)
        self.body_layout.setSpacing(12)
        self.body_layout.addWidget(self.label)
        self.body_layout.addWidget(self.bar)
        self.footer_layout.addStretch(1)
        self.add_footer(self.cancel_button)
        #: Set once a stop is asked for: read by the task's thread.
        self.stop = threading.Event()

    def show_progress(self, message: str, fraction: float) -> None:
        if self.stop.is_set():
            return  # "Stopping…" stays until the task has stopped
        self.label.setText(message)
        if fraction > 0:
            self.bar.setRange(0, _STEPS)
            self.bar.setValue(round(fraction * _STEPS))
        needed = self.outer_layout.totalHeightForWidth(self.width())
        if needed > self.height():
            self.resize(self.width(), needed)  # a long message takes more lines

    def reject(self) -> None:
        """Cancel, Escape or the close button: asks for a stop; the dialog waits for it."""
        if not self.stop.is_set():
            self.stop.set()
            self.cancel_button.setEnabled(False)
            self.label.setText(tr("Arrêt en cours…"))


class _Worker(QThread):
    """Runs the task in its own thread: only ``run`` leaves the interface thread."""

    progressed = Signal(str, float)

    def __init__(
        self, task: Callable[[TaskContext], object], cancel: Callable[[], bool], parent: QWidget
    ) -> None:
        super().__init__(parent)
        self._task = task
        self._cancel = cancel
        self.result: object = None
        self.error: BaseException | None = None

    def run(self) -> None:  # worker thread
        context = TaskContext(progress=self.progressed.emit, cancel=self._cancel)
        try:
            self.result = self._task(context)
        except BaseException as exc:  # raised again in the interface thread
            self.error = exc


def run_task(parent: QWidget, text: str, task: Callable[[TaskContext], T]) -> T:
    """Runs ``task`` outside the interface thread and returns its result.

    ``text`` is shown until the task's first report. An exception of the task is raised here
    again; :class:`~bdstyler.tasks.OperationCancelled` if the user stopped it.
    """
    dialog = TaskDialog(text, parent)
    worker = _Worker(task, dialog.stop.is_set, dialog)
    worker.progressed.connect(dialog.show_progress)
    loop = QEventLoop()
    worker.finished.connect(loop.quit)  # queued: delivered once the loop runs
    dialog.show()
    worker.start()
    loop.exec()
    worker.wait()
    dialog.accept()
    dialog.deleteLater()
    if worker.error is not None:
        raise worker.error
    if dialog.stop.is_set():  # the task ended without noticing the stop
        raise OperationCancelled
    return cast(T, worker.result)
