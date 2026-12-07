"""Changing the interface without restarting.

The window of the other interface takes over the project of the one it replaces: the same
document, so its undo history and unsaved changes stay, the same open menus and view options, at
the same place on the screen. The replaced window then deletes itself.
:class:`InterfaceSwitcher` holds the window of the application, which changes with it.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from functools import partial

from PySide6.QtCore import QObject, QTimer, Slot

from .main_window import MainWindow

__all__ = ["InterfaceSwitcher"]

_LOG = logging.getLogger(__name__)


class InterfaceSwitcher(QObject):
    """Makes the windows of the application, and replaces the window shown when it asks for the
    other interface (:attr:`MainWindow.interfaceRequested`).

    ``create``: a new window of the interface given ("modern" or "legacy").
    """

    def __init__(self, create: Callable[[str], MainWindow], parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._create = create
        self._window: MainWindow | None = None
        #: Called with the new window after each switch (what follows the window of the app).
        self.replaced: list[Callable[[MainWindow], None]] = []

    @property
    def window(self) -> MainWindow:
        """The window of the application now."""
        assert self._window is not None, "no window opened yet"
        return self._window

    def open(self, interface: str) -> MainWindow:
        """Makes the first window, of ``interface``; the caller shows it."""
        window = self._create(interface)
        self._adopt(window)
        return window

    def _adopt(self, window: MainWindow) -> None:
        window.interfaceRequested.connect(self._on_interface_requested)
        self._window = window

    @Slot(str)
    def _on_interface_requested(self, interface: str) -> None:
        # Later: the request comes from the window that is going to be replaced, which must not
        # be taken apart while it still runs the code that asked.
        QTimer.singleShot(0, self, partial(self.switch, interface))

    def switch(self, interface: str) -> MainWindow:
        """Replaces the window by one of ``interface``, with the same project; returns the window
        of the application (unchanged if it already has that interface).
        """
        old = self.window
        if interface == old.INTERFACE:
            return old
        _LOG.info("Interface switched to %s", interface)
        state = old.work_state()
        geometry = old.saveGeometry()
        visible = old.isVisible()
        old.save_window_settings()
        new = self._create(interface)
        new.take_over(old.release_document(), state)
        new.recovery.save_now()  # the unsaved changes stay on disk throughout
        new.restoreGeometry(geometry)  # same place and size, maximized or not
        self._adopt(new)
        if visible:
            new.show()
            new.activateWindow()
        old.retire()
        for follow in self.replaced:
            follow(new)
        return new
