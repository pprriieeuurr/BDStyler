"""Journal of the application: what it did and what went wrong, kept in a text file (no Qt).

``bdstyler.log`` lives in the ``logs`` folder of the configuration folder
(:func:`bdstyler.core.settings.config_dir`), with up to three older files beside it: a megabyte
each, then the oldest goes. ``crash.log``, next to it, receives what Python can still say when
the program dies for good (:mod:`faulthandler`: an access violation in a library, say).

The journal is what a bug report needs and what a window without a console cannot show: the
version, the system, the steps of a compilation as its dialog showed them, and the trace of
every unexpected error. It stays on the machine — **nothing is ever sent anywhere** — and it
names the files the application worked on: the user reads it before sharing it.

The modules write through the standard :mod:`logging` (``logging.getLogger(__name__)``): the
lower layers need not know this one. Until :func:`start` is called, nothing is written
(``bdstyler/__init__.py`` gives the package a handler that drops everything); a journal that
cannot be written never blocks the application, and never complains on the error output: two
BDStyler running at once share the file, and Windows then refuses to rename it.
"""

from __future__ import annotations

import contextlib
import faulthandler
import logging
import platform
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import TextIO

from bdstyler import __version__

from .settings import config_dir

__all__ = [
    "CRASH_NAME",
    "LOG_NAME",
    "crash_file",
    "environment",
    "log_dir",
    "log_file",
    "start",
    "stop",
    "watch_crashes",
]

LOG_NAME = "bdstyler.log"
CRASH_NAME = "crash.log"
#: Size at which the journal starts a new file, and how many older ones are kept.
_MAX_BYTES = 1_000_000
_OLDER_FILES = 3
_FORMAT = "%(asctime)s %(levelname)-7s %(name)s: %(message)s"

_ROOT = logging.getLogger("bdstyler")


@dataclass(slots=True)
class _Journal:
    """What :func:`start` and :func:`watch_crashes` opened, to replace or close it."""

    handler: logging.Handler | None = None
    crashes: TextIO | None = None
    #: ``faulthandler`` was already on when :func:`watch_crashes` took it (``python -X
    #: faulthandler``): :func:`stop` turns it on again, on the error output.
    faults_were_on: bool = False


_journal = _Journal()


def log_dir(environ: Mapping[str, str] | None = None) -> Path:
    """Folder of the journal, in the configuration folder of BDStyler."""
    return config_dir(environ) / "logs"


def log_file(environ: Mapping[str, str] | None = None) -> Path:
    return log_dir(environ) / LOG_NAME


def crash_file(environ: Mapping[str, str] | None = None) -> Path:
    return log_dir(environ) / CRASH_NAME


class _QuietRotatingFileHandler(RotatingFileHandler):
    """A rotating file that never raises nor writes to the error output.

    Another BDStyler may hold the file: Windows then refuses to rename it, and the journal goes
    on in the same file, larger than planned, until it can start a new one.
    """

    def doRollover(self) -> None:
        try:
            super().doRollover()
        except OSError:
            if self.stream is None:  # closed for the renaming that failed
                with contextlib.suppress(OSError):
                    self.stream = self._open()

    def handleError(self, record: logging.LogRecord) -> None:
        """A line that cannot be written is lost, silently: the journal is a help, not a duty."""


def start(path: Path | None = None) -> Path | None:
    """Starts the journal in ``path`` (by default :func:`log_file`) and returns the file, or
    ``None`` if its folder cannot be made: the application then runs without a journal.

    Called again, it replaces the previous file (the tests give each their own).
    """
    target = log_file() if path is None else path
    stop()
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        handler = _QuietRotatingFileHandler(
            target, maxBytes=_MAX_BYTES, backupCount=_OLDER_FILES, encoding="utf-8", delay=True
        )
    except OSError:
        return None
    handler.setFormatter(logging.Formatter(_FORMAT))
    _ROOT.addHandler(handler)
    _ROOT.setLevel(logging.INFO)
    _journal.handler = handler
    return target


def stop() -> None:
    """Closes the journal; what is logged afterwards is dropped."""
    handler, crashes, faults_were_on = _journal.handler, _journal.crashes, _journal.faults_were_on
    _journal.handler, _journal.crashes, _journal.faults_were_on = None, None, False
    if handler is not None:
        _ROOT.removeHandler(handler)
        _ROOT.setLevel(logging.NOTSET)
        with contextlib.suppress(OSError):
            handler.close()
    if crashes is not None:
        with contextlib.suppress(RuntimeError, ValueError):
            faulthandler.disable()
        with contextlib.suppress(OSError):
            crashes.close()
        if faults_were_on:
            # Without an error output (a window without a console) it stays off.
            with contextlib.suppress(AttributeError, OSError, RuntimeError, ValueError):
                faulthandler.enable()


def watch_crashes(path: Path | None = None) -> Path | None:
    """Has Python write into ``path`` (by default :func:`crash_file`) where each thread was if
    the program dies for good — an access violation in a library, an abort —, since nothing
    else can then be said. ``None`` if the file cannot be opened.

    The file is kept open until :func:`stop`; each start adds a line that says which version
    runs, so that a trace found later can be dated.
    """
    target = crash_file() if path is None else path
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.is_file() and target.stat().st_size > _MAX_BYTES:
            target.unlink()  # traces of old versions: a megabyte of them is enough
        handle = target.open("a", encoding="utf-8")
    except OSError:
        return None
    were_on = faulthandler.is_enabled()
    try:
        started = datetime.now().isoformat(" ", "seconds")
        handle.write(f"--- BDStyler {__version__}, started {started}\n")
        handle.flush()
        faulthandler.enable(file=handle)
    except (OSError, ValueError, RuntimeError):
        with contextlib.suppress(OSError):
            handle.close()
        return None
    previous, _journal.crashes = _journal.crashes, handle
    if previous is None:  # the first time: what was there before this module
        _journal.faults_were_on = were_on
    else:  # faulthandler writes to the new file from now on
        with contextlib.suppress(OSError):
            previous.close()
    return target


def environment(extra: Sequence[tuple[str, str]] = ()) -> list[str]:
    """What runs, in lines for the journal and for a bug report: the version of BDStyler, how
    it was installed, Python, the system; ``extra``: more pairs (Qt, the language…).
    """
    packaged = "standalone application" if getattr(sys, "frozen", False) else "from source"
    lines = [
        f"BDStyler {__version__} ({packaged})",
        f"Python {platform.python_version()} ({platform.machine() or 'unknown machine'})",
        f"System: {platform.platform()}",
    ]
    lines += [f"{name}: {value}" for name, value in extra]
    return lines
