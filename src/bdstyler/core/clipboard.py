"""What a copy of menu elements holds: their JSON and the names of the videos they show.

The computer's editor puts it on the system clipboard (``bdstyler.gui.clipboard``), the Android
editor keeps it in memory: in both, the elements can be pasted into another menu or another
project. They travel as JSON (the serialization of the project files); image paths are full
paths in memory, so a pasted image finds its file from any project. Nothing here knows Qt or
the interface.
"""

from __future__ import annotations

import json
from collections.abc import Collection, Sequence

from ..models import MenuElement
from ..models.serialization import from_jsonable, to_jsonable
from .project_io import turned_as_in_schema_7

#: MIME type of the copied elements on the system clipboard.
ELEMENTS_MIME = "application/x-bdstyler-elements"
FORMAT_ID = "bdstyler-elements"
#: 2: the elements of schema 7 of the project files, whose shapes turn about the centre of their
#: box. A window of an earlier version ignores them rather than draw them its own way.
FORMAT_VERSION = 2
#: What the versions before schema 7 copied (the 1.x ones, and 2.0.0b1 and b2): elements as their
#: project files held them. 2.0.0b3, which gave schema 6 to the effects, copies the elements of
#: version 2 already.
_SCHEMA_6_VERSION = 1
#: Optional key of a copy, which earlier versions leave aside: the identifiers of the copied
#: elements that showed the name of the video they follow. A paste gives them the name that the
#: video has then, should it have been renamed in between.
_NAMED = "named"


def encode_elements(elements: Sequence[MenuElement], named: Collection[str] = ()) -> bytes:
    """Clipboard content for ``elements`` (UTF-8 JSON); ``named``: those of them that show the
    name of the video they follow.
    """
    payload: dict[str, object] = {
        "format": FORMAT_ID,
        "version": FORMAT_VERSION,
        "elements": [to_jsonable(element) for element in elements],
    }
    if named:
        payload[_NAMED] = sorted(named)
    return json.dumps(payload, ensure_ascii=False).encode("utf-8")


def named_elements(data: bytes) -> frozenset[str]:
    """The identifiers that a clipboard content marks as showing the name of their video."""
    try:
        payload = json.loads(data.decode("utf-8"))
    except (ValueError, RecursionError):
        return frozenset()
    written = payload.get(_NAMED) if isinstance(payload, dict) else None
    if not isinstance(written, list):
        return frozenset()
    return frozenset(value for value in written if isinstance(value, str))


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
