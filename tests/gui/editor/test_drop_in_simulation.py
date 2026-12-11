"""An image dropped on a menu while the simulation plays it adds nothing.

In simulation every command that changes the menu is off: the drop was the one way left, and it
added an element to a menu shown as a player's screen, with an undo step behind the user's back.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from PySide6.QtCore import QMimeData, QPoint, QPointF, Qt, QUrl
from PySide6.QtGui import QDragEnterEvent, QDropEvent, QImage
from PySide6.QtWidgets import QApplication

from bdstyler.gui.main_window import MainWindow
from bdstyler.gui.menu_editor.view import MenuView
from bdstyler.models import ElementKind


@pytest.fixture
def picture(tmp_path: Path) -> Path:
    path = tmp_path / "logo.png"
    image = QImage(40, 20, QImage.Format.Format_ARGB32)
    image.fill(0xFF00AA00)
    assert image.save(str(path))
    return path


@pytest.fixture
def carried() -> Iterator[Callable[[Path], QMimeData]]:
    """What the system carries when a file is dragged; an event does not own it."""
    kept: list[QMimeData] = []

    def make(path: Path) -> QMimeData:
        mime = QMimeData()
        mime.setUrls([QUrl.fromLocalFile(str(path))])
        kept.append(mime)
        return mime

    yield make
    kept.clear()


def drag_in(view: MenuView, mime: QMimeData) -> bool:
    """Whether the view takes what is dragged over it."""
    event = QDragEnterEvent(
        QPoint(200, 150),
        Qt.DropAction.CopyAction,
        mime,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
    )
    event.ignore()
    view.dragEnterEvent(event)
    return event.isAccepted()


def drop(view: MenuView, mime: QMimeData) -> bool:
    event = QDropEvent(
        QPointF(200, 150),
        Qt.DropAction.CopyAction,
        mime,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
    )
    event.ignore()
    view.dropEvent(event)
    QApplication.processEvents()
    return event.isAccepted()


def test_an_image_dropped_in_simulation_adds_nothing(
    window: MainWindow, picture: Path, carried: Callable[[Path], QMimeData]
) -> None:
    doc, view = window.document, window.current_view()
    assert view is not None
    menu = doc.project.menus[0]
    count = len(menu.elements)
    doc.mark_saved()
    window.act_simulation.setChecked(True)
    QApplication.processEvents()
    mime = carried(picture)
    assert not drag_in(view, mime)  # the pointer says so before the drop
    assert not drop(view, mime)
    assert len(menu.elements) == count
    assert doc.undo_stack.index() == 0 and not doc.is_modified


def test_an_image_reported_as_dropped_in_simulation_adds_nothing(
    window: MainWindow, picture: Path
) -> None:
    """The window itself refuses, whoever reports the drop."""
    doc, view = window.document, window.current_view()
    assert view is not None
    menu = doc.project.menus[0]
    count = len(menu.elements)
    window.act_simulation.setChecked(True)
    QApplication.processEvents()
    view.filesDropped.emit([picture], QPointF(800, 500))
    assert len(menu.elements) == count
    assert doc.undo_stack.index() == 0


def test_an_image_dropped_once_the_simulation_is_over_is_added(
    window: MainWindow, picture: Path, carried: Callable[[Path], QMimeData]
) -> None:
    doc, view = window.document, window.current_view()
    assert view is not None
    menu = doc.project.menus[0]
    count = len(menu.elements)
    window.act_simulation.setChecked(True)
    QApplication.processEvents()
    window.act_simulation.setChecked(False)
    QApplication.processEvents()
    mime = carried(picture)
    assert drag_in(view, mime)
    assert drop(view, mime)
    assert len(menu.elements) == count + 1
    assert menu.elements[-1].KIND is ElementKind.IMAGE
