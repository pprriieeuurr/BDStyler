"""The addresses BDStyler sends its user to, and what opens them.

Nothing here reads the network: a link is handed to the browser (or, for a folder, to the file
manager) of the system, when the user asks for it. :func:`open_url` and :func:`open_folder`
are the only doors, so that the tests can close them: no test opens a browser.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices

__all__ = [
    "DOCUMENTATION_URL",
    "ISSUES_URL",
    "PROJECT_URL",
    "RELEASES_URL",
    "open_folder",
    "open_url",
]

PROJECT_URL = "https://github.com/pprriieeuurr/BDStyler"
#: The README of the project: installation, usage, command line.
DOCUMENTATION_URL = f"{PROJECT_URL}#readme"
#: Where a problem is reported (the page offers the forms of the project).
ISSUES_URL = f"{PROJECT_URL}/issues/new/choose"
#: The newest release, with its notes and its downloads.
RELEASES_URL = f"{PROJECT_URL}/releases/latest"


def open_url(url: str) -> bool:
    """Opens ``url`` in the browser of the system; ``False`` if nothing took it."""
    return QDesktopServices.openUrl(QUrl(url))


def open_folder(path: Path) -> bool:
    """Shows the folder ``path`` in the file manager of the system; ``False`` if nothing did."""
    return QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))
