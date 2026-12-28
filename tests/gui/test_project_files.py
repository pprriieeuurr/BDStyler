"""New project, opening, saving and recent projects (``bdstyler.gui.project_files``).

The flows themselves are driven through the window in ``test_main_window.py``.
"""

from __future__ import annotations

import ast
import inspect
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from PySide6.QtCore import QMimeData, QPointF, Qt, QUrl
from PySide6.QtGui import QDropEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox

from bdstyler.core.project_io import save_project
from bdstyler.gui import project_files
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.main_window import MainWindow
from bdstyler.models import Project


@pytest.fixture
def window(qapp: QApplication, sample_project: Project) -> Iterator[MainWindow]:
    win = MainWindow(ProjectDocument(sample_project), restore_state=False)
    win.ask_missing_folder = lambda missing, note: None
    yield win
    win.ask_save_changes = lambda: QMessageBox.StandardButton.Discard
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


@pytest.mark.parametrize(
    "answered",
    [QMessageBox.StandardButton.Save, QMessageBox.StandardButton.Discard],
)
def test_the_question_of_the_unsaved_changes_says_what_is_given_up(
    window: MainWindow, monkeypatch: pytest.MonkeyPatch, answered: QMessageBox.StandardButton
) -> None:
    def answer(box: QMessageBox) -> int:
        discard = box.button(QMessageBox.StandardButton.Discard)
        assert discard.text() == "Ne pas enregistrer"
        assert box.defaultButton() is box.button(QMessageBox.StandardButton.Save)
        assert box.button(QMessageBox.StandardButton.Cancel) is not None
        return answered.value

    monkeypatch.setattr(QMessageBox, "exec", answer)
    assert window._ask_save_changes_box() == answered


def test_enter_looks_for_the_missing_files(
    window: MainWindow, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    defaults: list[str] = []

    def answer(box: QMessageBox) -> int:
        defaults.append(box.defaultButton().text())
        return 0  # nothing clicked: opened without them

    monkeypatch.setattr(QMessageBox, "exec", answer)
    assert window._ask_missing_folder_box([tmp_path / "film.mkv"], "") is None
    assert defaults == ["Chercher dans un dossier…"]


@pytest.mark.parametrize(
    "dismiss",
    [lambda box: QTest.keyClick(box, Qt.Key.Key_Escape), lambda box: box.close()],
    ids=["escape", "close"],
)
def test_the_missing_files_box_is_dismissed_without_looking_for_them(
    window: MainWindow,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    dismiss: Callable[[QMessageBox], object],
) -> None:
    clicked: list[str] = []

    def answer(box: QMessageBox) -> int:
        box.show()
        dismiss(box)
        # macOS presses the button of Escape with an animation: the box goes a moment later
        for _ in range(200):
            if not box.isVisible():
                break
            QTest.qWait(10)
        assert not box.isVisible()
        clicked.append(box.clickedButton().text())
        return 0

    monkeypatch.setattr(QMessageBox, "exec", answer)
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *_: pytest.fail("asked"))
    assert window._ask_missing_folder_box([tmp_path / "film.mkv"], "") is None
    assert clicked == ["Ouvrir sans eux"]  # what is harmless


def test_project_filter_names_the_extension(qapp: QApplication) -> None:
    assert project_files.project_filter() == (
        "Projets BDStyler (*.bdstyler);;Tous les fichiers (*)"
    )


def test_a_project_file_is_known_by_its_extension() -> None:
    assert project_files.is_project_file(Path("Vacances.bdstyler"))
    assert project_files.is_project_file(Path("VACANCES.BDSTYLER"))
    assert not project_files.is_project_file(Path("Vacances.bdstyler.bak"))
    assert not project_files.is_project_file(Path("film.mkv"))


@pytest.fixture
def dropped() -> Callable[..., QDropEvent]:
    """Makes what the system gives when files are dragged over the window, then dropped."""
    carried: list[QMimeData] = []  # an event does not own what it carries: kept for the test

    def make(*paths: Path) -> QDropEvent:
        mime = QMimeData()
        mime.setUrls([QUrl.fromLocalFile(str(path)) for path in paths])
        carried.append(mime)
        return QDropEvent(
            QPointF(10, 10),
            Qt.DropAction.CopyAction,
            mime,
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier,
        )

    return make


class TestProjectFromTheSystem:
    """A project dropped on the window, or double-clicked in the file manager of macOS."""

    @pytest.fixture
    def other(self, tmp_path: Path) -> Path:
        project = Project.new()
        project.name = "Autre projet"
        target = tmp_path / "Autre.bdstyler"
        save_project(project, target)
        return target

    def test_the_window_takes_projects_and_videos_and_nothing_else(
        self,
        window: MainWindow,
        dropped: Callable[..., QDropEvent],
        other: Path,
        tmp_path: Path,
    ) -> None:
        accepted = {}
        for name in ("Autre.bdstyler", "film.mkv", "notes.txt"):
            event = dropped(tmp_path / name)
            window.dragEnterEvent(event)  # type: ignore[arg-type]  # reads what a drop gives
            accepted[name] = event.isAccepted()
        assert accepted == {"Autre.bdstyler": True, "film.mkv": True, "notes.txt": False}

    def test_a_dropped_project_is_opened_once_the_drop_is_over(
        self,
        window: MainWindow,
        qapp: QApplication,
        dropped: Callable[..., QDropEvent],
        other: Path,
    ) -> None:
        event = dropped(other)
        window.dropEvent(event)
        assert event.isAccepted()
        assert window.document.path is None  # the program it comes from still waits
        qapp.processEvents()
        assert window.document.path == other
        assert window.document.project.name == "Autre projet"
        assert window.statusBar().currentMessage() == "Projet « Autre.bdstyler » ouvert"

    def test_the_unsaved_changes_are_asked_about_first(
        self,
        window: MainWindow,
        qapp: QApplication,
        dropped: Callable[..., QDropEvent],
        other: Path,
    ) -> None:
        window.document.mark_modified()
        window.ask_save_changes = lambda: QMessageBox.StandardButton.Cancel
        window.dropEvent(dropped(other))
        qapp.processEvents()
        assert window.document.path is None and window.document.project.name == "Démo"
        window.ask_save_changes = lambda: QMessageBox.StandardButton.Discard
        window.dropEvent(dropped(other))
        qapp.processEvents()
        assert window.document.path == other

    def test_a_project_dropped_with_videos_is_opened_alone(
        self,
        window: MainWindow,
        qapp: QApplication,
        dropped: Callable[..., QDropEvent],
        other: Path,
        tmp_path: Path,
    ) -> None:
        analyzed: list[list[Path]] = []
        window.add_title_paths = analyzed.append  # type: ignore[method-assign]
        window.dropEvent(dropped(tmp_path / "film.mkv", other))
        qapp.processEvents()
        assert window.document.path == other and analyzed == []

    def test_dropped_videos_alone_are_still_added(
        self,
        window: MainWindow,
        qapp: QApplication,
        dropped: Callable[..., QDropEvent],
        tmp_path: Path,
    ) -> None:
        analyzed: list[list[Path]] = []
        window.add_title_paths = analyzed.append  # type: ignore[method-assign]
        window.dropEvent(dropped(tmp_path / "film.mkv", tmp_path / "notes.txt"))
        qapp.processEvents()
        assert analyzed == [[tmp_path / "film.mkv"]]

    def test_a_file_that_is_no_project_is_reported_and_the_project_kept(
        self, window: MainWindow, tmp_path: Path
    ) -> None:
        broken = tmp_path / "Abîmé.bdstyler"
        broken.write_text("{", encoding="utf-8")
        errors: list[tuple[str, str]] = []
        window.report_error = lambda title, text: errors.append((title, text))
        assert not window.open_file(broken)
        ((title, text),) = errors
        assert title == "Ouverture impossible" and text.startswith("Abîmé.bdstyler\n\n")
        assert window.document.project.name == "Démo"

    def test_a_refused_save_keeps_the_project_and_opens_nothing(
        self, window: MainWindow, other: Path
    ) -> None:
        window.document.mark_modified()
        window.ask_save_changes = lambda: QMessageBox.StandardButton.Cancel
        assert not window.open_file(other)
        assert window.document.project.name == "Démo"
        window.document.mark_saved()  # the window closes without a question
