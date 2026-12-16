"""What the tests of the editor share: reading and locking the elements of the main menu of a
document, a key pressed in a window.
"""

from __future__ import annotations

import time

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from bdstyler.gui.commands import SetFieldCommand
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.main_window import MainWindow
from bdstyler.models import Rect


def rect_of(doc: ProjectDocument, element_id: str) -> Rect:
    """Where an element of the first menu is."""
    return doc.require_element(doc.project.menus[0].id, element_id).rect


def lock(doc: ProjectDocument, element_id: str) -> None:
    """Locks an element of the first menu (an undo step of its own)."""
    doc.undo_stack.push(
        SetFieldCommand.for_element(doc, doc.project.menus[0].id, element_id, "locked", True, "")
    )


def press(window: MainWindow, key: Qt.Key, modifiers: Qt.KeyboardModifier) -> None:
    """A key pressed in the active window, then the events that follow it.

    The window is active when the key goes: a shortcut of the window is ignored while another
    window (a menu that has just closed) is still the active one, and the platform activates a
    window with an event of its own, handled by the loop (macOS did not do it before the key).
    """
    window.activateWindow()
    deadline = time.monotonic() + 2
    while QApplication.activeWindow() is not window and time.monotonic() < deadline:
        QApplication.processEvents()
    QTest.keyClick(window, key, modifiers)
    QApplication.processEvents()
