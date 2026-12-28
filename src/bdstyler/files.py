"""Erasing files and folders, even marked "read-only".

Some Windows profiles mark every folder of Documents "read-only", even a folder created a moment
ago: ``os.rmdir`` then fails with "Access denied", and ``shutil.rmtree(..., ignore_errors=True)``
silently leaves the folders in place — empty, since the files inside are erased. The functions
here make such an entry writable and try again. On POSIX, erasing an entry needs the write
permission of its folder: inside the tree being erased, that folder is made writable too.
Nothing outside the tree ever changes.

They raise ``OSError`` when something stays (a file still open, missing rights): the caller says
so rather than claiming that nothing remains. No Qt: used by the compilation
(:mod:`bdstyler.core.pipeline`, the BDMV writer) and by ``tools/build_app.py``.
"""

from __future__ import annotations

import os
import shutil
import stat
import sys
import threading
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any

__all__ = ["folder_found", "remove_all", "remove_empty_folder", "remove_path", "remove_tree"]

#: The operations of ``shutil.rmtree`` that a "read-only" mark can refuse, hence worth a retry.
_REMOVALS: tuple[Callable[..., Any], ...] = (os.unlink, os.remove, os.rmdir)


def folder_found(path: Path, timeout: float = 2.0) -> bool:
    """``path.is_dir()`` without the long wait of a network folder that does not answer: ``False``
    once ``timeout`` seconds have passed (a share of a computer that is off can hold Windows for
    tens of seconds). For a folder that the person kept and that may be gone, checked from a
    window.
    """
    found: list[bool] = []
    check = threading.Thread(
        target=lambda: found.append(path.is_dir()), name="folder-check", daemon=True
    )
    check.start()
    check.join(timeout)
    return bool(found) and found[0]


def remove_tree(path: Path) -> None:
    """Erases the folder ``path`` and everything in it, even marked "read-only"; nothing if it
    does not exist. Raises ``OSError`` if something cannot be erased.
    """
    if not os.path.lexists(path):
        return
    root = _normalized(os.fspath(path))

    def retry(function: Callable[..., Any], failed: str, error: object) -> None:
        if function not in _REMOVALS:
            raise _exception(error)
        _make_writable(failed)
        folder = os.path.dirname(failed)
        if _within(folder, root):  # POSIX: erasing an entry needs its folder's write permission
            _make_writable(folder)
        function(failed)

    if sys.version_info >= (3, 12):
        shutil.rmtree(path, onexc=retry)
    else:  # Python 3.11: onexc does not exist yet
        shutil.rmtree(path, onerror=retry)


def remove_path(path: Path) -> None:
    """Erases the file or the folder ``path`` (a folder with everything in it), even marked
    "read-only"; nothing if it does not exist. Raises ``OSError`` if it cannot be erased.
    """
    try:
        mode = os.lstat(path).st_mode
    except FileNotFoundError:
        return
    if stat.S_ISDIR(mode):  # lstat: a link to a folder is a file here, never followed
        remove_tree(path)
        return
    try:
        os.unlink(path)
    except FileNotFoundError:
        return
    except PermissionError:
        _make_writable(os.fspath(path))
        os.unlink(path)


def remove_empty_folder(path: Path) -> None:
    """Erases the folder ``path`` if it is empty, even marked "read-only"; nothing if it does
    not exist. Raises ``OSError`` if it is not empty or cannot be erased: never its contents.
    """
    try:
        os.rmdir(path)
    except FileNotFoundError:
        return
    except PermissionError:
        _make_writable(os.fspath(path))
        os.rmdir(path)


def remove_all(paths: Iterable[Path]) -> list[Path]:
    """Erases each path (see :func:`remove_path`); returns those that are still there."""
    left: list[Path] = []
    for path in paths:
        try:
            remove_path(path)
        except OSError:
            left.append(path)
    return left


# --------------------------------------------------------------------------- #
# Internals
# --------------------------------------------------------------------------- #
def _make_writable(path: str) -> None:
    """Adds the owner's write permission (Windows: removes the "read-only" mark); for a folder,
    also the permission to list and cross it. A link is left alone: ``chmod`` would follow it.
    """
    try:
        mode = os.lstat(path).st_mode
    except OSError:
        return
    if stat.S_ISLNK(mode):
        return
    current = stat.S_IMODE(mode)
    wanted = current | stat.S_IWRITE
    if stat.S_ISDIR(mode):
        wanted |= stat.S_IREAD | stat.S_IEXEC
    if wanted != current:
        os.chmod(path, wanted)


def _normalized(path: str) -> str:
    return os.path.normcase(os.path.abspath(path))


def _within(path: str, root: str) -> bool:
    """True if ``path`` is ``root`` (normalized) or inside it."""
    path = _normalized(path)
    return path == root or path.startswith(root.rstrip(os.sep) + os.sep)


def _exception(error: object) -> BaseException:
    """The error ``shutil.rmtree`` reports: the exception itself (``onexc``, Python 3.12+) or
    the middle of ``sys.exc_info()`` (``onerror``).
    """
    if isinstance(error, BaseException):
        return error
    if isinstance(error, tuple) and len(error) == 3 and isinstance(error[1], BaseException):
        return error[1]
    return OSError(str(error))
