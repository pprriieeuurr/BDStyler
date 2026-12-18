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

from bdstyler.core.project_io import turned_as_in_schema_7
from bdstyler.models import MenuElement
from bdstyler.models.serialization import from_jsonable, to_jsonable

#: MIME type of the copied elements.
ELEMENTS_MIME = "application/x-bdstyler-elements"
FORMAT_ID = "bdstyler-elements"
#: 2: the elements of schema 7 of the project files, whose shapes turn about the centre of their
#: box. A window of an earlier version ignores them rather than draw them its own way.
FORMAT_VERSION = 2
#: What the versions before schema 7 copied (the 1.x ones, and 2.0.0b1 and b2): elements as their
#: project files held them. 2.0.0b3, which gave schema 6 to the effects, copies the elements of
#: version 2 already.
_SCHEMA_6_VERSION = 1


def encode_elements(elements: Sequence[MenuElement]) -> bytes:
    """Clipboard content for ``elements`` (UTF-8 JSON)."""
    payload = {
        "format": FORMAT_ID,
        "version": FORMAT_VERSION,
        "elements": [to_jsonable(element) for element in elements],
    }
    return json.dumps(payload, ensure_ascii=False).encode("utf-8")


def decode_elements(data: bytes) -> list[MenuElement]:
    """Elements carried by a clipboard content; empty if it cannot be read as such.

    What a window of an earlier version copied is read as a project of schema 6 is: a shape
    turned a quarter turn is pasted where that version drew it.
    """
    try:
        payload = json.loads(data.decode("utf-8"))
    except (ValueError, RecursionError):  # not UTF-8, not JSON, or nested without end
        return []
    if not isinstance(payload, dict) or payload.get("format") != FORMAT_ID:
        return []
    version, written = payload.get("version"), payload.get("elements")
    if isinstance(version, bool):  # ``true`` is no version, though it equals 1
        return []
    if version == _SCHEMA_6_VERSION and isinstance(written, list):
        written = [turned_as_in_schema_7(element) for element in written]
    elif version != FORMAT_VERSION:
        return []
    try:
        elements: list[MenuElement] = from_jsonable(list[MenuElement], written)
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
