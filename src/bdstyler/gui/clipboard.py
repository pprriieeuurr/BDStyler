"""Copy and paste of menu elements through the system clipboard.

The elements travel as JSON (the serialization of the project files) under a private MIME
type: they can be pasted into another menu, into another project or into another BDStyler
window, and other applications ignore them. Image paths are full paths in memory, so a pasted
image finds its file from any project.
"""

from __future__ import annotations

import json
from collections.abc import Sequence

from PySide6.QtCore import QByteArray, QMimeData
from PySide6.QtGui import QGuiApplication

from bdstyler.models import MenuElement
from bdstyler.models.serialization import from_jsonable, to_jsonable

#: MIME type of the copied elements.
ELEMENTS_MIME = "application/x-bdstyler-elements"
FORMAT_ID = "bdstyler-elements"
FORMAT_VERSION = 1


def encode_elements(elements: Sequence[MenuElement]) -> bytes:
    """Clipboard content for ``elements`` (UTF-8 JSON)."""
    payload = {
        "format": FORMAT_ID,
        "version": FORMAT_VERSION,
        "elements": [to_jsonable(element) for element in elements],
    }
    return json.dumps(payload, ensure_ascii=False).encode("utf-8")


def decode_elements(data: bytes) -> list[MenuElement]:
    """Elements carried by a clipboard content; empty if it cannot be read as such."""
    try:
        payload = json.loads(data.decode("utf-8"))
    except (ValueError, RecursionError):  # not UTF-8, not JSON, or nested without end
        return []
    if (
        not isinstance(payload, dict)
        or payload.get("format") != FORMAT_ID
        or payload.get("version") != FORMAT_VERSION
    ):
        return []
    try:
        elements: list[MenuElement] = from_jsonable(list[MenuElement], payload.get("elements"))
    except (TypeError, ValueError):  # SerializationError, or a value refused by a model
        return []
    return elements


def copy_elements(elements: Sequence[MenuElement]) -> None:
    """Puts ``elements`` on the system clipboard."""
    mime = QMimeData()
    mime.setData(ELEMENTS_MIME, QByteArray(encode_elements(elements)))
    QGuiApplication.clipboard().setMimeData(mime)


def has_elements() -> bool:
    """True if the clipboard holds elements (checked without reading them)."""
    mime = QGuiApplication.clipboard().mimeData()
    return mime is not None and mime.hasFormat(ELEMENTS_MIME)


def clipboard_elements() -> list[MenuElement]:
    """The elements on the clipboard; empty if there are none."""
    mime = QGuiApplication.clipboard().mimeData()
    if mime is None or not mime.hasFormat(ELEMENTS_MIME):
        return []
    return decode_elements(bytes(mime.data(ELEMENTS_MIME).data()))
