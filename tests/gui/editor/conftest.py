"""Fixtures of the tests of the menu editor in its windows.

``legacy``, ``modern`` and ``window`` (each of the two) are shown windows on ``named_project``,
the sample project whose decor has stable identifiers.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import TypeVar

import pytest
from PySide6.QtWidgets import QApplication

from bdstyler.core.settings import SettingsStore
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.main_window import MainWindow
from bdstyler.gui.modern.window import ModernWindow
from bdstyler.models import Project

#: The three buttons of the main menu of ``named_project``.
BUTTONS = ("btn-play", "btn-scenes", "btn-extras")

W = TypeVar("W", bound=MainWindow)


@pytest.fixture
def named_project(sample_project: Project) -> Project:
    """``sample_project``, whose elements without an identifier of their own have the name for
    identifier: ``bandeau``, ``titre``, ``logo``.
    """
    for element in sample_project.menus[0].elements:
        if element.name:
            element.id = element.name
    return sample_project


def shown(window: W) -> W:
    """``window`` shown at 1400 × 850, whose errors and questions fail the test."""
    window.report_error = lambda title, text: pytest.fail(f"{title}: {text}")
    window.ask_save_changes = lambda: pytest.fail("asked about unsaved changes")
    window.resize(1400, 850)
    window.show()
    QApplication.processEvents()
    return window


@pytest.fixture
def legacy(qapp: QApplication, named_project: Project) -> Iterator[MainWindow]:
    """The classic window on ``named_project``."""
    window = shown(MainWindow(ProjectDocument(named_project), restore_state=False))
    yield window
    window.document.undo_stack.setClean()  # a test may have changed the project
    window.close()


@pytest.fixture
def modern(qapp: QApplication, named_project: Project, tmp_path: Path) -> Iterator[ModernWindow]:
    """The ribbon window on ``named_project``, its settings in a folder of the test."""
    store = SettingsStore(tmp_path / "settings.json", environ={"PATH": ""})
    window = ModernWindow(ProjectDocument(named_project), restore_state=False, settings=store)
    shown(window)
    yield window
    window.document.undo_stack.setClean()
    window.close()


@pytest.fixture(params=["legacy", "modern"])
def window(request: pytest.FixtureRequest) -> MainWindow:
    """Each of the two interfaces."""
    found: MainWindow = request.getfixturevalue(request.param)
    return found
