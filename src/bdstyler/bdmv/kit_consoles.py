"""No console window for the programs that ``bdmvkit`` starts: a complement to the library.

``bdmvkit.encode`` starts ffmpeg and ffprobe itself, with a plain ``subprocess.run``. On Windows,
a program started this way by an application without a console opens a console window of its own:
while a disc was written, one stayed up for as long as a menu took to encode (minutes, with
music), and closing it stopped ffmpeg, and with it the disc. Its pinned version is left as it is:
:func:`hide_consoles` gives that one module a ``subprocess`` whose ``run`` passes
:data:`~bdstyler.encoders.console.NO_WINDOW`; every other name is the real module's.

A process that has a console (``bdstyler-cli`` in a terminal) shares it with the programs of the
library, which then open no window of their own, and they are left in it: Ctrl+C reaches them.
The library does not look for a cancellation while it encodes a menu.
"""

from __future__ import annotations

import ctypes
import sys
from typing import Any

from bdstyler.encoders.console import NO_WINDOW

__all__ = ["hide_consoles"]


def _has_console() -> bool:
    """Whether this process has a console (Windows), which the programs it starts share."""
    return sys.platform == "win32" and bool(ctypes.windll.kernel32.GetConsoleCP())


class _NoWindow:
    """``subprocess``, whose ``run`` shows no console window."""

    def __init__(self, module: Any) -> None:
        self._module = module

    def __getattr__(self, name: str) -> Any:
        return getattr(self._module, name)

    def run(self, *args: Any, **options: Any) -> Any:
        options.setdefault("creationflags", 0 if _has_console() else NO_WINDOW)
        return self._module.run(*args, **options)


def hide_consoles(encode: Any) -> None:
    """Makes ``encode`` (``bdmvkit.encode``) start its programs without a console window; does
    nothing when that is already so, or to a module that starts none (a stand-in of the tests).
    """
    module = getattr(encode, "subprocess", None)
    if module is not None and not isinstance(module, _NoWindow):
        encode.subprocess = _NoWindow(module)
