"""The native messages that the title bar drawn by BDStyler answers (Windows only: the other
systems keep their own title bar, and have no such messages)."""

from __future__ import annotations

import ctypes
import sys
from collections.abc import Iterator

import pytest
from PySide6.QtCore import QByteArray
from PySide6.QtWidgets import QApplication, QWidget

from bdstyler.gui.design import chrome

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="the title bar of Windows")


@pytest.fixture
def window_chrome(qapp: QApplication) -> Iterator[chrome.WindowChrome]:
    window, bar = QWidget(), QWidget()
    yield chrome.WindowChrome(window, bar, None)
    window.deleteLater()


def press_on_maximize() -> chrome._Msg:
    """The message of a press on the maximize button: answered without asking the system."""
    message = chrome._Msg()
    message.message = chrome._WM_NCLBUTTONDOWN
    message.wParam = chrome.HTMAXBUTTON
    return message


@pytest.mark.parametrize("kind", [QByteArray(b"windows_generic_MSG"), b"windows_generic_MSG"])
def test_a_message_of_windows_is_answered_whatever_holds_its_type(
    window_chrome: chrome.WindowChrome, kind: QByteArray | bytes
) -> None:
    message = press_on_maximize()
    assert window_chrome.handle(kind, ctypes.addressof(message)) == (True, 0)


@pytest.mark.parametrize("kind", [QByteArray(b"xcb_generic_event_t"), b"xcb_generic_event_t"])
def test_an_event_of_another_system_is_left_to_qt(
    window_chrome: chrome.WindowChrome, kind: QByteArray | bytes
) -> None:
    message = press_on_maximize()
    assert window_chrome.handle(kind, ctypes.addressof(message)) is None
