"""Fixtures of the interface tests (the session ``QApplication``: ``tests/conftest.py``)."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from PySide6.QtGui import QClipboard, QGuiApplication
from PySide6.QtWidgets import QApplication

from bdstyler.gui.document import ProjectDocument
from bdstyler.models import Project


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
