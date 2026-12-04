"""A task outside the interface thread, behind a dialog that can stop it (``gui/background``)."""

from __future__ import annotations

import threading
import time
from collections.abc import Callable, Iterator

import pytest
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QWidget

from bdstyler.gui.background import TaskDialog, run_task
from bdstyler.tasks import OperationCancelled, TaskContext


@pytest.fixture
def parent(qapp: QApplication) -> Iterator[QWidget]:
    widget = QWidget()
    widget.show()
    yield widget
    widget.close()


def when_shown(parent: QWidget, act: Callable[[TaskDialog], bool]) -> None:
    """Calls ``act`` on the task's dialog, from the interface thread, until it returns True."""

    def look() -> None:
        dialogs = [d for d in parent.findChildren(TaskDialog) if d.isVisible()]
        if not dialogs or not act(dialogs[0]):
            QTimer.singleShot(5, look)

    QTimer.singleShot(0, look)


def until_stopped(context: TaskContext) -> str:
    """A task that reports until it is asked to stop (at most 10 s)."""
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        context.report("Recherche…", 0.0)
        time.sleep(0.002)
    return "jamais arrêtée"


def test_the_task_runs_in_another_thread_and_gives_its_result(parent: QWidget) -> None:
    def task(context: TaskContext) -> bool:
        return threading.current_thread() is threading.main_thread()

    assert run_task(parent, "Analyse des vidéos…", task) is False
    assert [d for d in parent.findChildren(TaskDialog) if d.isVisible()] == []


def test_the_dialog_is_modal_and_shows_the_reports(parent: QWidget) -> None:
    seen: dict[str, object] = {}
    looked = threading.Event()

    def task(context: TaskContext) -> str:
        context.report("Analyse de « b.mkv » (2 sur 4)…", 0.25)
        assert looked.wait(10)
        return "fini"

    def look(dialog: TaskDialog) -> bool:
        if dialog.label.text() == "Analyse des vidéos…":
            return False  # the report is not there yet
        seen.update(
            label=dialog.label.text(),
            value=dialog.bar.value(),
            modal=QApplication.activeModalWidget() is dialog,
        )
        looked.set()
        return True

    when_shown(parent, look)
    assert run_task(parent, "Analyse des vidéos…", task) == "fini"
    assert seen == {"label": "Analyse de « b.mkv » (2 sur 4)…", "value": 250, "modal": True}


def test_a_fraction_of_zero_keeps_the_bar_busy(qapp: QApplication) -> None:
    dialog = TaskDialog("Recherche…")
    dialog.show_progress("12 000 fichiers examinés…", 0.0)
    assert (dialog.bar.minimum(), dialog.bar.maximum()) == (0, 0)
    assert dialog.label.text() == "12 000 fichiers examinés…"
    dialog.deleteLater()


@pytest.mark.parametrize("how", ["cancel", "escape", "close"])
def test_stopping_waits_for_the_task_then_raises(parent: QWidget, how: str) -> None:
    states: list[tuple[bool, str, bool]] = []

    def stop(dialog: TaskDialog) -> bool:
        if how == "cancel":
            dialog.cancel_button.click()
        elif how == "escape":
            dialog.reject()
        else:
            dialog.close()
        states.append((dialog.isVisible(), dialog.label.text(), dialog.cancel_button.isEnabled()))
        dialog.show_progress("Recherche…", 0.5)  # a late report does not hide the stop
        states.append((dialog.isVisible(), dialog.label.text(), dialog.cancel_button.isEnabled()))
        return True

    when_shown(parent, stop)
    with pytest.raises(OperationCancelled):
        run_task(parent, "Recherche…", until_stopped)
    assert states == [(True, "Arrêt en cours…", False)] * 2


def test_a_stop_unnoticed_by_the_task_still_cancels(parent: QWidget) -> None:
    stopped = threading.Event()

    def deaf(context: TaskContext) -> str:  # never reports nor checks
        assert stopped.wait(10)
        return "résultat"

    def stop(dialog: TaskDialog) -> bool:
        dialog.reject()
        stopped.set()
        return True

    when_shown(parent, stop)
    with pytest.raises(OperationCancelled):
        run_task(parent, "Analyse…", deaf)


def test_an_error_of_the_task_is_raised_again(parent: QWidget) -> None:
    def broken(context: TaskContext) -> None:
        raise ValueError("défaut")

    with pytest.raises(ValueError, match="défaut"):
        run_task(parent, "Analyse…", broken)
