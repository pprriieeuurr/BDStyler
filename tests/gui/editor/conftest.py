"""Fixtures of the tests that use the menu editor with a real mouse, and of its window.

* ``named_project`` is the sample project whose decor has stable identifiers, and
  ``grouped_project`` the same with its three buttons in one group;
* ``editor_view`` shows the main menu of ``doc`` in a view at a known zoom (``ZOOM``);
* ``window`` is a shown window on ``named_project``, its preferences in a file of the test;
* ``mac_window`` is the same on macOS, whose window keeps a menu bar (the others have none);
* ``mouse`` presses, moves and releases the real mouse on that view, with menu elements or
  menu pixels as places, so that the tests of the editor need not repeat the arithmetic of the
  view's transform.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
import shiboken6
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from bdstyler.core.settings import SettingsStore
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.layers_panel import LayersPanel
from bdstyler.gui.main_window import MainWindow
from bdstyler.gui.menu_editor.scene import MenuScene
from bdstyler.gui.menu_editor.view import MenuView
from bdstyler.models import Project

#: The group of the three buttons of ``grouped_project``.
GROUP = "group-of-buttons"
BUTTONS = ("btn-play", "btn-scenes", "btn-extras")
#: Zoom of ``editor_view``: a screen pixel is two menu pixels.
ZOOM = 0.5

Place = str | tuple[float, float]
NO_KEYS = Qt.KeyboardModifier.NoModifier


@pytest.fixture
def named_project(sample_project: Project) -> Project:
    """``sample_project`` (``doc`` is made on it), whose elements without an identifier of their
    own have the name for identifier: ``bandeau``, ``titre``, ``logo``.
    """
    for element in sample_project.menus[0].elements:
        if element.name:
            element.id = element.name
    return sample_project


@pytest.fixture
def grouped_project(named_project: Project) -> Project:
    """``named_project`` with its three ``BUTTONS`` in the group ``GROUP``."""
    for element in named_project.menus[0].elements:
        if element.id in BUTTONS:
            element.group_id = GROUP
    return named_project


class Mouse:
    """The real mouse on a shown :class:`MenuView`.

    A place is the identifier of an element (its centre) or a point of the menu in menu pixels.
    A movement is given in screen pixels, as the user makes it: at ``ZOOM`` one screen pixel is
    two menu pixels.
    """

    def __init__(self, view: MenuView) -> None:
        self.view = view
        self.last = QPoint()

    def at(self, place: Place) -> QPoint:
        """The viewport position of ``place``."""
        if isinstance(place, str):
            item = self.view.menu_scene.item_for(place)
            assert item is not None, place
            return self.view.mapFromScene(item.mapToScene(item.boundingRect().center()))
        return self.view.mapFromScene(QPointF(*place))

    def press(self, place: Place, keys: Qt.KeyboardModifier = NO_KEYS) -> None:
        self.last = self.at(place)
        QTest.mousePress(self.view.viewport(), Qt.MouseButton.LeftButton, keys, self.last)

    def move(self, dx: int, dy: int) -> None:
        """Moves by ``dx``, ``dy`` screen pixels from where the mouse was."""
        self.last = self.last + QPoint(dx, dy)
        QTest.mouseMove(self.view.viewport(), self.last)

    def release(self, keys: Qt.KeyboardModifier = NO_KEYS) -> None:
        QTest.mouseRelease(self.view.viewport(), Qt.MouseButton.LeftButton, keys, self.last)
        QApplication.processEvents()

    def click(self, place: Place, keys: Qt.KeyboardModifier = NO_KEYS) -> None:
        self.press(place, keys)
        self.release(keys)

    def double_click(self, place: Place) -> None:
        """What a real double click sends: press, release, double click, release (QTest's own
        ``mouseDClick`` sends the double click alone, which leaves the item grabbing the mouse)."""
        self.click(place)
        QTest.mouseDClick(self.view.viewport(), Qt.MouseButton.LeftButton, NO_KEYS, self.last)
        self.release()

    def drag(self, place: Place, dx: int, dy: int, keys: Qt.KeyboardModifier = NO_KEYS) -> None:
        """Presses on ``place``, moves by ``dx``, ``dy`` screen pixels in two steps, releases."""
        self.press(place, keys)
        self.move(dx // 2, dy // 2)
        self.move(dx - dx // 2, dy - dy // 2)
        self.release(keys)


@pytest.fixture
def editor_view(qapp: QApplication, doc: ProjectDocument) -> Iterator[MenuView]:
    """The main menu of ``doc`` shown at ``ZOOM`` in a view of 1100 × 700 pixels."""
    scene = MenuScene(doc, doc.project.menus[0].id)  # the view does not own it: kept here
    view = MenuView(scene)
    view.resize(1100, 700)
    view.show()
    qapp.processEvents()
    view.set_zoom(ZOOM)
    yield view
    view.close()
    scene.dispose()


@pytest.fixture
def mouse(editor_view: MenuView) -> Mouse:
    return Mouse(editor_view)


@pytest.fixture
def ruled_view(qapp: QApplication, editor_view: MenuView) -> MenuView:
    """``editor_view`` with its rulers: the menu is at 60, 70 of the viewport, a pixel of the
    screen for two of the menu."""
    editor_view.set_rulers_visible(True)
    qapp.processEvents()
    return editor_view


@pytest.fixture
def layers_scene(
    qapp: QApplication, named_project: Project, doc: ProjectDocument
) -> Iterator[MenuScene]:
    """A scene on the main menu of ``doc``, which the layers panel follows."""
    scene = MenuScene(doc, doc.project.menus[0].id)
    yield scene
    scene.dispose()


@pytest.fixture
def layers(
    qapp: QApplication, doc: ProjectDocument, layers_scene: MenuScene
) -> Iterator[LayersPanel]:
    """A layers panel of 300 × 400 pixels on ``layers_scene``, shown."""
    panel = LayersPanel()
    panel.resize(300, 400)
    panel.set_document(doc)
    panel.follow(layers_scene)
    panel.show()
    qapp.processEvents()
    yield panel
    panel.close()
    panel.set_document(None)
    panel.follow(None)


@pytest.fixture
def grouped_layers(grouped_project: Project, layers: LayersPanel) -> LayersPanel:
    """``layers`` on a menu whose three buttons are in the group ``GROUP``."""
    return layers


def shown(window: MainWindow) -> MainWindow:
    """``window`` shown at 1400 × 850, whose errors and questions fail the test."""
    window.report_error = lambda title, text: pytest.fail(f"{title}: {text}")
    window.ask_save_changes = lambda: pytest.fail("asked about unsaved changes")
    window.resize(1400, 850)
    window.show()
    QApplication.processEvents()
    return window


def closed(window: MainWindow) -> None:
    """``window``, shown by :func:`shown`, closed and deleted: a window left alive is restyled
    by every later change of the main color, which gets slower with each one left.
    """
    window.document.undo_stack.setClean()  # a test may have changed the project
    window.close()
    shiboken6.delete(window)


def _window_on(project: Project, folder: Path) -> Iterator[MainWindow]:
    store = SettingsStore(folder / "settings.json", environ={"PATH": ""})
    window = shown(MainWindow(ProjectDocument(project), restore_state=False, settings=store))
    yield window
    closed(window)


@pytest.fixture
def window(qapp: QApplication, named_project: Project, tmp_path: Path) -> Iterator[MainWindow]:
    """The window on ``named_project``, whose menu has no group."""
    yield from _window_on(named_project, tmp_path)


@pytest.fixture
def mac_window(
    qapp: QApplication,
    named_project: Project,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[MainWindow]:
    """The window as macOS has it: with the menu bar that the system shows at the top of the
    screen (elsewhere, the window has no menu bar)."""
    monkeypatch.setattr(MainWindow, "_uses_system_menu_bar", lambda self: True)
    yield from _window_on(named_project, tmp_path)
