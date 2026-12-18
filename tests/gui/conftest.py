"""Fixtures of the interface tests (the session ``QApplication``: ``tests/conftest.py``)."""

from __future__ import annotations

import gc
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
import shiboken6
from PySide6.QtCore import QRect
from PySide6.QtGui import QClipboard, QGuiApplication
from PySide6.QtWidgets import QApplication

from bdstyler.gui import links, screen_fit
from bdstyler.gui.burn_dialog import BurnDialog
from bdstyler.gui.compile_dialog import CompileDialog
from bdstyler.gui.diagnosis_dialog import DiagnosisDialog
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.preferences_dialog import PreferencesDialog
from bdstyler.gui.recovery import RecoveryDialog
from bdstyler.gui.title_panel import TitlePanel
from bdstyler.models import Project

#: Windows held by reference cycles of their own: only the cyclic garbage collector frees them
#: (in the tests, ``MainWindow`` is never freed and ``TrackTable`` at once). Without a parent,
#: such a window would die on whatever thread runs the collector, maybe the worker of a later
#: test, while Qt widgets must die on their own thread: the CI of v0.7.1 crashed so once.
FREED_BY_THE_COLLECTOR = (
    BurnDialog,
    CompileDialog,
    DiagnosisDialog,
    PreferencesDialog,
    RecoveryDialog,
    TitlePanel,
)


@pytest.fixture(autouse=True)
def delete_parentless_windows() -> Iterator[None]:
    """After each test, deletes on the main thread the windows above that it left without a
    parent; a compilation or a burn still running is left alone (deleting its thread would
    abort), and ``make_dialog`` deletes its dialogs itself once their work has ended.
    """
    yield
    if QApplication.instance() is None:
        return
    # The collector is kept off while the list is made: before Python 3.12, the Python objects
    # made for it could start it halfway, destroy a window still to be listed and crash the
    # interpreter (the CI of v0.12.0, on Python 3.11).
    gc.disable()
    try:
        widgets = QApplication.topLevelWidgets()
    finally:
        gc.enable()
    for widget in widgets:
        if (
            isinstance(widget, FREED_BY_THE_COLLECTOR)
            and shiboken6.isValid(widget)  # not deleted with a window before it
            and widget.parent() is None
            and not (isinstance(widget, (BurnDialog, CompileDialog)) and widget.is_running())
        ):
            shiboken6.delete(widget)


@pytest.fixture(autouse=True)
def opened_outside(monkeypatch: pytest.MonkeyPatch) -> list[str | Path]:
    """No test opens a browser or a file manager: what BDStyler would have handed to the
    system (:mod:`bdstyler.gui.links`, its only doors) is noted here instead, the addresses as
    they are and the folders as their path.
    """
    opened: list[str | Path] = []

    def note(target: str | Path) -> bool:
        opened.append(target)
        return True

    monkeypatch.setattr(links, "open_url", note)
    monkeypatch.setattr(links, "open_folder", note)
    return opened


@pytest.fixture
def doc(qapp: QApplication, sample_project: Project) -> ProjectDocument:
    """Document on the sample project; ``menus[0]`` is the main menu."""
    return ProjectDocument(sample_project)


@pytest.fixture
def offscreen_clipboard(qapp: QApplication) -> Iterator[QClipboard]:
    """The clipboard of the "offscreen" platform, emptied before and after the test.

    That clipboard lives in the test process. On a real platform (``QT_QPA_PLATFORM`` set to
    something else), the test is skipped: it would overwrite the clipboard of the user.
    """
    if QGuiApplication.platformName() != "offscreen":
        pytest.skip("needs the offscreen platform: the system clipboard is left alone")
    board = QGuiApplication.clipboard()
    board.clear()
    yield board
    board.clear()


@pytest.fixture
def on_screen(monkeypatch: pytest.MonkeyPatch) -> Callable[[QRect], None]:
    """``on_screen(rect)``: the windows that fit themselves to their screen
    (``gui/screen_fit.py``) find ``rect`` as the usable part of it, the taskbar left out."""

    def use(available: QRect) -> None:
        monkeypatch.setattr(screen_fit, "available_geometry", lambda widget: available)

    return use
