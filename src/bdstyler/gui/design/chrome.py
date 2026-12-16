"""A title bar drawn by BDStyler, on Windows.

The window keeps its system frame, styles and behaviour: shadow, rounded corners, resizing from
its borders, snapping to the sides of the screen, the menu of the system on a right click of the
title bar. Only the caption is taken off its top (``WM_NCCALCSIZE``), and the widgets of our bar
are told apart from the empty room that moves the window (``WM_NCHITTEST``). The maximize button
answers as the one of the system (``HTMAXBUTTON``), so that Windows 11 offers its layouts.

On other systems, and on Windows when the user asks for it, windows keep the title bar of the
system, and our bar only shows what it holds.

A window takes the bar with :class:`ChromeMixin` and :meth:`ChromeMixin.install_chrome`.
"""

from __future__ import annotations

import ctypes
import sys
from typing import TYPE_CHECKING, Any

from PySide6.QtCore import QByteArray, QPoint, Qt
from PySide6.QtGui import QGuiApplication, QShowEvent
from PySide6.QtWidgets import QAbstractButton, QApplication, QLabel, QWidget

__all__ = [
    "ChromeMixin",
    "WindowChrome",
    "custom_chrome_supported",
    "hit_area",
    "use_system_title_bar",
]

# A mixin of widgets: a plain class when running (PySide takes a single Qt class among the bases),
# a widget for the type checker.
if TYPE_CHECKING:
    _Widget = QWidget
else:
    _Widget = object

# Messages and hit-test codes of the Windows API.
_WM_NCCALCSIZE = 0x0083
_WM_NCHITTEST = 0x0084
_WM_NCMOUSEMOVE = 0x00A0
_WM_NCLBUTTONDOWN = 0x00A1
_WM_NCLBUTTONUP = 0x00A2
_WM_NCMOUSELEAVE = 0x02A2
_WM_MOUSEMOVE = 0x0200
HTCLIENT, HTCAPTION, HTMAXBUTTON, HTTOP = 1, 2, 9, 12
_SM_CYFRAME, _SM_CXPADDEDBORDER = 33, 92
_TME_LEAVE, _TME_NONCLIENT = 0x0002, 0x0010
_SWP_FLAGS = 0x0001 | 0x0002 | 0x0004 | 0x0010 | 0x0020  # no move, size, order, activation


# The user asked for the title bar of the system (Preferences).
_system_title_bar = False


def use_system_title_bar(system: bool) -> None:
    """Whether the windows opened from now on keep the title bar of the system."""
    global _system_title_bar
    _system_title_bar = system


def custom_chrome_supported() -> bool:
    """Whether windows draw their own title bar here: on Windows, on a real screen, unless the
    user asked for the title bar of the system.
    """
    return (
        sys.platform == "win32"
        and QGuiApplication.platformName() == "windows"
        and not _system_title_bar
    )


def hit_area(bar: QWidget, pos: QPoint, maximize: QWidget | None) -> int:
    """What the title bar ``bar`` shows at ``pos`` (in its coordinates): the maximize button, a
    widget that answers clicks, or the room that moves the window.

    Labels, pictures and the bare background move the window; so does any widget whose property
    ``chromeDrag`` is true.
    """
    child = bar.childAt(pos)
    while child is not None and child is not bar:
        if maximize is not None and child is maximize:
            return HTMAXBUTTON
        if child.property("chromeDrag"):
            return HTCAPTION
        if isinstance(child, QLabel) and not child.openExternalLinks():
            child = child.parentWidget()
            continue
        if child.focusPolicy() != Qt.FocusPolicy.NoFocus or isinstance(child, QAbstractButton):
            return HTCLIENT
        child = child.parentWidget()
    return HTCAPTION


class _Rect(ctypes.Structure):
    _fields_ = [
        ("left", ctypes.c_long),
        ("top", ctypes.c_long),
        ("right", ctypes.c_long),
        ("bottom", ctypes.c_long),
    ]


class _NcCalcSizeParams(ctypes.Structure):
    _fields_ = [("rgrc", _Rect * 3), ("lppos", ctypes.c_void_p)]


class _Point(ctypes.Structure):
    _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]


class _Msg(ctypes.Structure):
    _fields_ = [
        ("hwnd", ctypes.c_void_p),
        ("message", ctypes.c_uint),
        ("wParam", ctypes.c_size_t),
        ("lParam", ctypes.c_ssize_t),
        ("time", ctypes.c_uint),
        ("pt", _Point),
    ]


class _TrackMouseEvent(ctypes.Structure):
    _fields_ = [
        ("cbSize", ctypes.c_uint),
        ("dwFlags", ctypes.c_uint),
        ("hwndTrack", ctypes.c_void_p),
        ("dwHoverTime", ctypes.c_uint),
    ]


def _user32() -> Any:
    user32 = ctypes.WinDLL("user32")  # type: ignore[attr-defined,unused-ignore]
    handle, uint = ctypes.c_void_p, ctypes.c_uint
    user32.DefWindowProcW.restype = ctypes.c_ssize_t
    user32.DefWindowProcW.argtypes = [handle, uint, ctypes.c_size_t, ctypes.c_ssize_t]
    user32.GetSystemMetricsForDpi.argtypes = [ctypes.c_int, uint]
    user32.GetDpiForWindow.argtypes = [handle]
    user32.IsZoomed.argtypes = [handle]
    user32.ScreenToClient.argtypes = [handle, ctypes.c_void_p]
    user32.SetWindowPos.argtypes = [handle, handle] + [ctypes.c_int] * 4 + [uint]
    user32.TrackMouseEvent.argtypes = [ctypes.c_void_p]
    return user32


class WindowChrome:
    """The handling of the messages of one window with a bar of its own."""

    def __init__(self, window: QWidget, bar: QWidget, maximize: QAbstractButton | None) -> None:
        self.window = window
        self.bar = bar
        self.maximize = maximize
        self._user32 = _user32()
        self._pressed = False
        self._tracking = False

    def refresh(self) -> None:
        """Computes the frame again, without the caption."""
        hwnd = int(self.window.winId())
        self._user32.SetWindowPos(hwnd, None, 0, 0, 0, 0, _SWP_FLAGS)

    def handle(self, event_type: QByteArray | bytes, message: int) -> tuple[bool, int] | None:
        """The answer to a native message, or ``None`` to leave it to Qt."""
        kind = event_type.data() if isinstance(event_type, QByteArray) else event_type
        if kind != b"windows_generic_MSG":
            return None
        msg = _Msg.from_address(int(message))
        code = msg.message
        if code == _WM_NCCALCSIZE and msg.wParam:
            return self._client_area(msg)
        if code == _WM_NCHITTEST:
            return self._hit_test(msg)
        if code == _WM_NCLBUTTONDOWN and msg.wParam == HTMAXBUTTON:
            self._pressed = True
            return True, 0  # the system would draw its old button and follow it itself
        if code == _WM_NCLBUTTONUP and msg.wParam == HTMAXBUTTON:
            if self._pressed and self.maximize is not None:
                self._pressed = False
                self.maximize.click()
            return True, 0
        if code == _WM_NCMOUSEMOVE:
            self._show_hover(msg.wParam == HTMAXBUTTON)
            self._track_leave(msg.hwnd)
        elif code in (_WM_NCMOUSELEAVE, _WM_MOUSEMOVE):
            self._tracking = False
            self._pressed = False
            self._show_hover(False)
        return None

    def _client_area(self, msg: _Msg) -> tuple[bool, int]:
        """The system frames the window as usual, then the client area takes back the caption."""
        params = _NcCalcSizeParams.from_address(msg.lParam)
        top = params.rgrc[0].top
        result = self._user32.DefWindowProcW(msg.hwnd, msg.message, msg.wParam, msg.lParam)
        if result:
            return True, int(result)
        params.rgrc[0].top = top
        if self._user32.IsZoomed(msg.hwnd):
            # A maximized window reaches beyond the screen by the width of its frame.
            params.rgrc[0].top += self._frame_thickness(msg.hwnd)
        return True, 0

    def _hit_test(self, msg: _Msg) -> tuple[bool, int]:
        result = self._user32.DefWindowProcW(msg.hwnd, msg.message, msg.wParam, msg.lParam)
        if result != HTCLIENT:
            return True, int(result)  # a border of the frame of the system
        point = _Point(
            ctypes.c_short(msg.lParam & 0xFFFF).value,
            ctypes.c_short((msg.lParam >> 16) & 0xFFFF).value,
        )
        self._user32.ScreenToClient(msg.hwnd, ctypes.byref(point))
        ratio = self.window.devicePixelRatioF()
        pos = QPoint(int(point.x / ratio), int(point.y / ratio))
        resizable = self.window.minimumSize() != self.window.maximumSize()
        if (
            resizable
            and not self._user32.IsZoomed(msg.hwnd)
            and point.y < self._frame_thickness(msg.hwnd)
        ):
            return True, HTTOP
        local = self.bar.mapFrom(self.window, pos)
        if self.bar.isVisible() and self.bar.rect().contains(local):
            return True, hit_area(self.bar, local, self.maximize)
        return True, HTCLIENT

    def _frame_thickness(self, hwnd: int | None) -> int:
        dpi = self._user32.GetDpiForWindow(hwnd)
        return int(
            self._user32.GetSystemMetricsForDpi(_SM_CYFRAME, dpi)
            + self._user32.GetSystemMetricsForDpi(_SM_CXPADDEDBORDER, dpi)
        )

    def _track_leave(self, hwnd: int | None) -> None:
        if self._tracking:
            return
        request = _TrackMouseEvent(
            ctypes.sizeof(_TrackMouseEvent), _TME_LEAVE | _TME_NONCLIENT, hwnd, 0
        )
        self._tracking = bool(self._user32.TrackMouseEvent(ctypes.byref(request)))

    def _show_hover(self, hovered: bool) -> None:
        button = self.maximize
        if button is None or bool(button.property("hovered")) == hovered:
            return
        button.setProperty("hovered", hovered)
        style = button.style()
        style.unpolish(button)
        style.polish(button)
        button.update()


class ChromeMixin(_Widget):
    """A window that may draw its own title bar (:meth:`install_chrome`)."""

    _chrome: WindowChrome | None = None

    def install_chrome(self, bar: QWidget, maximize: QAbstractButton | None = None) -> bool:
        """Takes ``bar`` as the title bar of the window, whose frame of the system then loses its
        caption; ``False`` where that is not supported, and the window keeps it.
        """
        if not custom_chrome_supported():
            return False
        if self._chrome is None or self._chrome.bar is not bar:
            self._chrome = WindowChrome(self, bar, maximize)
        if self.isVisible():
            self._chrome.refresh()
        return True

    def has_custom_chrome(self) -> bool:
        return self._chrome is not None

    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        if self._chrome is not None:
            self._chrome.refresh()

    def nativeEvent(self, eventType: Any, message: int) -> object:  # the stubs differ
        chrome = self._chrome
        if chrome is not None and QApplication.instance() is not None:
            answer = chrome.handle(eventType, message)
            if answer is not None:
                return answer
        return super().nativeEvent(eventType, message)
