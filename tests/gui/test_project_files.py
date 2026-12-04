"""New project, opening, saving and recent projects (``bdstyler.gui.project_files``).

The flows themselves are driven through the window in ``test_main_window.py``.
"""

from __future__ import annotations

import ast
import inspect
from collections.abc import Iterator

import pytest
from PySide6.QtWidgets import QApplication

from bdstyler.gui import project_files
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.main_window import MainWindow
from bdstyler.models import Project


@pytest.fixture
def window(qapp: QApplication, sample_project: Project) -> Iterator[MainWindow]:
    win = MainWindow(ProjectDocument(sample_project), restore_state=False)
    yield win
    win.close()


def declared_for_the_window() -> list[str]:
    """Names of the ``if TYPE_CHECKING:`` block of ``ProjectFiles``: what the window provides."""
    tree = ast.parse(inspect.getsource(project_files))
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "ProjectFiles")
    block = next(n for n in cls.body if isinstance(n, ast.If))
    names = []
    for node in block.body:
        if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            names.append(node.target.id)
        elif isinstance(node, ast.FunctionDef):
            names.append(node.name)
    return names


def test_the_window_provides_what_project_files_uses(window: MainWindow) -> None:
    # Only the type checkers see the declarations: a member renamed in the window would fail
    # at run time, when the menu is used.
    names = declared_for_the_window()
    assert {"document", "set_document", "settings_store", "ask_missing_folder"} <= set(names)
    assert [name for name in names if not hasattr(window, name)] == []


def test_project_filter_names_the_extension(qapp: QApplication) -> None:
    assert project_files.project_filter() == (
        "Projets BDStyler (*.bdstyler);;Tous les fichiers (*)"
    )
