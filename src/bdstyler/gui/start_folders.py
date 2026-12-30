"""Where the file dialogs start.

Qt opens a dialog that is given no folder, a file name alone, or a place that is gone, in the
current folder of the process. A shortcut of Windows makes that the folder where BDStyler is
installed (under Program Files, where nothing can be written), the Finder makes it "/": a new
project was proposed there, and could not be saved. Every dialog is therefore given a complete
path in a folder that is there by :func:`dialog_start`.
"""

from __future__ import annotations

import sys
import tempfile
import threading
from pathlib import Path

from PySide6.QtCore import QStandardPaths

__all__ = [
    "DOCUMENTS",
    "MUSIC",
    "PICTURES",
    "VIDEOS",
    "dialog_start",
    "forget_folders",
    "last_folder",
    "program_folder",
    "remember_folder",
]

_Location = QStandardPaths.StandardLocation
DOCUMENTS = _Location.DocumentsLocation
MUSIC = _Location.MusicLocation
PICTURES = _Location.PicturesLocation
VIDEOS = _Location.MoviesLocation

#: The folder of what was chosen last in this session, for each kind of file: what Qt does on
#: its own when a dialog is given no folder.
_last: dict[QStandardPaths.StandardLocation, Path] = {}


def last_folder(kind: QStandardPaths.StandardLocation) -> Path | None:
    return _last.get(kind)


def remember_folder(kind: QStandardPaths.StandardLocation, chosen: str) -> None:
    """Keeps the folder of ``chosen``, a file that a dialog answered."""
    _last[kind] = Path(chosen).parent


def forget_folders() -> None:
    """Forgets the folders of the files chosen so far: an opened project has its own beside it."""
    _last.clear()


def program_folder() -> Path | None:
    """The folder of the packaged application (the whole bundle on macOS); ``None`` when run
    from the sources.
    """
    if not getattr(sys, "frozen", False):
        return None
    folder = Path(sys.executable).parent
    if folder.name == "MacOS" and folder.parent.name == "Contents":
        return folder.parent.parent
    return folder


def _writable(folder: Path) -> bool:
    try:
        with tempfile.TemporaryFile(dir=folder):
            return True
    except OSError:
        return False


def _closed(folder: Path) -> bool:
    """``folder`` is part of the program, where nothing can be written. A portable copy can be
    written: its folders are those of the person like any other.
    """
    program = program_folder()
    return program is not None and folder.is_relative_to(program) and not _writable(program)


def _file_name(name: str) -> str:
    """``name`` without what the name of a file cannot hold."""
    return "".join("_" if char in '<>:"/\\|?*' or char < " " else char for char in name)


def _folder_found(path: Path, timeout: float = 2.0) -> bool:
    """``path.is_dir()`` without the long wait of a network folder that does not answer: a share
    of a computer that is off can hold Windows for tens of seconds.
    """
    found: list[bool] = []
    check = threading.Thread(
        target=lambda: found.append(path.is_dir()), name="folder-check", daemon=True
    )
    check.start()
    check.join(timeout)
    return bool(found) and found[0]


def dialog_start(
    kind: QStandardPaths.StandardLocation,
    *folders: Path | None,
    current: str = "",
    name: str = "",
) -> str:
    """The starting point to give to a file dialog for files of ``kind``.

    ``current``, what a field already holds, is kept when it is a complete path whose folder is
    there. Otherwise the start is the first of ``folders``, then the folder of the system for
    ``kind``, that is complete, there and not a closed part of the program (the home folder if
    none is), with ``name``, or else the file name of ``current``, proposed in it.
    """
    if current:
        path = Path(current)
        if path.anchor and _folder_found(path.parent):
            return current
        name = name or path.name
    standard = QStandardPaths.writableLocation(kind)
    start = Path.home()
    for folder in (*folders, Path(standard) if standard else None):
        if (
            folder is not None
            and folder.is_absolute()
            and _folder_found(folder)
            and not _closed(folder)
        ):
            start = folder
            break
    return str(start / _file_name(name) if name else start)
