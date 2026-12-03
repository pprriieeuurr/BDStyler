"""Fixtures des tests d'interface (la ``QApplication`` de session : ``tests/conftest.py``)."""

from __future__ import annotations

import pytest
from PySide6.QtWidgets import QApplication

from bdstyler.gui.document import ProjectDocument
from bdstyler.models import Project


@pytest.fixture
def doc(qapp: QApplication, sample_project: Project) -> ProjectDocument:
    """Document sur le projet d'exemple ; ``menus[0]`` est le menu principal."""
    return ProjectDocument(sample_project)
