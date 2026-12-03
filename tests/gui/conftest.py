"""Fixtures of the interface tests (the session ``QApplication``: ``tests/conftest.py``)."""

from __future__ import annotations

import pytest
from PySide6.QtWidgets import QApplication

from bdstyler.gui.document import ProjectDocument
from bdstyler.models import Project


@pytest.fixture
def doc(qapp: QApplication, sample_project: Project) -> ProjectDocument:
    """Document on the sample project; ``menus[0]`` is the main menu."""
    return ProjectDocument(sample_project)
