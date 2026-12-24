"""The keyboard state a test leaves to the next one: a key or a click sent with Ctrl, Shift or Alt.

``QTest`` leaves that modifier as the state of the application until the next plain event, and
an extended-selection table that is asked to ``selectRow`` reads the state (nothing else tells it
how the row is chosen): after the tests of Ctrl+G, the next test of the same process selected
two rows where it asked for one. ``no_modifier_left_pressed`` (``conftest.py``) puts the state
back after every test; these tests are about what it does.
"""

from __future__ import annotations

from collections.abc import Callable

import pytest
import shiboken6
from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QAbstractItemView, QTableWidget, QWidget

from .conftest import top_level_widgets

pytestmark = pytest.mark.usefixtures("qapp")

NOTHING = Qt.KeyboardModifier.NoModifier
CTRL = Qt.KeyboardModifier.ControlModifier
SHIFT = Qt.KeyboardModifier.ShiftModifier
ALT = Qt.KeyboardModifier.AltModifier


def held() -> Qt.KeyboardModifier:
    """What the application takes for the keys being held."""
    return QGuiApplication.keyboardModifiers()


def leave_pressed(modifiers: Qt.KeyboardModifier) -> None:
    """What a test of a shortcut does: a key sent with the modifiers, and nothing after it."""
    widget = QWidget()
    QTest.keyClick(widget, Qt.Key.Key_G, modifiers)
    shiboken6.delete(widget)
    if held() == NOTHING:
        pytest.skip("this Qt leaves no modifier behind: there is nothing to put back")


def selected_rows(table: QTableWidget) -> list[int]:
    return sorted({index.row() for index in table.selectedIndexes()})


@pytest.mark.parametrize(
    "modifiers",
    [
        pytest.param(CTRL, id="Ctrl"),
        pytest.param(SHIFT, id="Shift"),
        pytest.param(ALT, id="Alt"),
        pytest.param(CTRL | SHIFT, id="Ctrl+Shift"),
    ],
)
def test_it_puts_the_state_back(
    modifiers: Qt.KeyboardModifier, release_modifiers_now: Callable[[], None]
) -> None:
    leave_pressed(modifiers)
    release_modifiers_now()
    assert held() == NOTHING


def test_it_puts_the_state_back_after_a_click_too(
    release_modifiers_now: Callable[[], None],
) -> None:
    widget = QWidget()
    widget.show()
    QTest.mouseClick(widget, Qt.MouseButton.LeftButton, CTRL)
    shiboken6.delete(widget)
    if held() == NOTHING:
        pytest.skip("this Qt leaves no modifier behind: there is nothing to put back")
    release_modifiers_now()
    assert held() == NOTHING


def test_it_leaves_everything_alone_when_nothing_is_held(
    release_modifiers_now: Callable[[], None],
) -> None:
    release_modifiers_now()  # the state of this test, whatever the one before left
    windows = top_level_widgets()
    release_modifiers_now()
    assert held() == NOTHING
    assert top_level_widgets() == windows  # no probe is made when there is no need


def test_a_row_is_selected_instead_of_added_once_the_state_is_back(
    release_modifiers_now: Callable[[], None],
) -> None:
    table = QTableWidget(3, 1)
    table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
    table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    leave_pressed(SHIFT)
    release_modifiers_now()
    table.selectRow(0)
    table.selectRow(1)
    assert selected_rows(table) == [1]
