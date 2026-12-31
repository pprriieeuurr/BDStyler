"""Copy and paste of menu elements through the system clipboard.

The elements travel as JSON (:mod:`bdstyler.core.clipboard`) under a private MIME type: they can
be pasted into another menu, into another project or into another BDStyler window, and other
applications ignore them.
"""

from __future__ import annotations

from collections.abc import Collection, Sequence

from PySide6.QtCore import QByteArray, QMimeData
from PySide6.QtGui import QGuiApplication

from bdstyler.core.clipboard import (
    ELEMENTS_MIME,
    FORMAT_ID,
    FORMAT_VERSION,
    decode_elements,
    encode_elements,
    named_elements,
)
from bdstyler.models import MenuElement

__all__ = [
    "ELEMENTS_MIME",
    "FORMAT_ID",
    "FORMAT_VERSION",
    "clipboard_elements",
    "clipboard_named",
    "copy_elements",
    "decode_elements",
    "encode_elements",
    "has_elements",
    "named_elements",
]


def copy_elements(elements: Sequence[MenuElement], named: Collection[str] = ()) -> None:
    """Puts ``elements`` on the system clipboard (``named``: see :func:`encode_elements`)."""
    mime = QMimeData()
    mime.setData(ELEMENTS_MIME, QByteArray(encode_elements(elements, named)))
    QGuiApplication.clipboard().setMimeData(mime)


def has_elements() -> bool:
    """True if the clipboard holds elements (checked without reading them)."""
    mime = QGuiApplication.clipboard().mimeData()
    return mime is not None and mime.hasFormat(ELEMENTS_MIME)


def clipboard_elements() -> list[MenuElement]:
    """The elements on the clipboard; empty if there are none."""
    return decode_elements(_content())


def clipboard_named() -> frozenset[str]:
    """Those of the elements on the clipboard that showed the name of their video."""
    return named_elements(_content())


def _content() -> bytes:
    mime = QGuiApplication.clipboard().mimeData()
    if mime is None or not mime.hasFormat(ELEMENTS_MIME):
        return b""
    return bytes(mime.data(ELEMENTS_MIME).data())
