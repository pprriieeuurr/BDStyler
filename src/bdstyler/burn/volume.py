"""What a rewritable disc holds: is anything on it, and under which name.

Asked before a BD-RE is written over, so that the burn says what it would erase. Nothing here
writes. A Blu-ray disc is UDF: its name is found from the anchor volume descriptor pointer at
sector 256, which gives where the volume descriptors are (ECMA-167). An ISO 9660 disc names
itself at sector 16. A disc whose sectors 0, 16 to 19 and 256 hold only zeros holds nothing; one
of which they cannot be read is taken to hold something, so that it is not erased unasked.

No Qt import, nothing of the operating system here.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

from .mmc import Mmc
from .scsi import SECTOR, ScsiError

__all__ = ["Contents", "contents"]

_LOG = logging.getLogger(__name__)

#: Tags of the UDF descriptors met here (ECMA-167 3/7.2.1).
_PRIMARY_VOLUME, _ANCHOR, _LOGICAL_VOLUME, _TERMINATOR = 1, 2, 6, 8
#: Sectors of the sequence of volume descriptors that are looked through at most.
_SEQUENCE = 16


@dataclass(frozen=True, slots=True)
class Contents:
    """What a formatted disc holds."""

    empty: bool
    #: The name of its volume ("BDSTYLER_ESSAI"); empty when none can be read.
    name: str = ""


def contents(drive: Mmc, capacity: int) -> Contents:
    """What the formatted disc of ``capacity`` sectors in the drive holds.

    A sector that the drive does not read makes the disc one that holds something. Raises
    :class:`~.scsi.TransportError` when the drive is lost.
    """
    try:
        first = drive.read(0, 1)
        recognition = drive.read(16, 4)  # ISO 9660, or the recognition sequence of UDF
        anchor = drive.read(256, 1)
    except ScsiError as exc:
        _LOG.info("what the disc holds cannot be read: %s", exc)
        return Contents(empty=False)
    if not (any(first) or any(recognition) or any(anchor)):
        return Contents(empty=True)
    try:
        name = _udf_name(drive, anchor, capacity) or _iso_name(recognition)
    except ScsiError as exc:
        _LOG.info("the name of the disc cannot be read: %s", exc)
        name = ""
    return Contents(empty=False, name=name)


def _udf_name(drive: Mmc, anchor: bytes, capacity: int) -> str:
    """The logical volume identifier of a UDF disc, otherwise its volume identifier."""
    if int.from_bytes(anchor[0:2], "little") != _ANCHOR:
        return ""
    length = int.from_bytes(anchor[16:20], "little")
    start = int.from_bytes(anchor[20:24], "little")
    end = min(start + min(length // SECTOR, _SEQUENCE), capacity)
    primary = logical = ""
    for lba in range(start, end):
        descriptor = drive.read(lba, 1)
        tag = int.from_bytes(descriptor[0:2], "little")
        if tag == _PRIMARY_VOLUME:
            primary = _dstring(descriptor[24:56])
        elif tag == _LOGICAL_VOLUME:
            logical = _dstring(descriptor[84:212])
        elif tag == _TERMINATOR:
            break
    return logical or primary


def _dstring(field: bytes) -> str:
    """A string of a UDF field (OSTA CS0): a byte that gives its coding, the characters, and in
    the last byte of the field how many bytes of it are used."""
    used = field[-1]
    if not 1 < used < len(field):
        return ""
    coding, body = field[0], field[1:used]
    if coding == 8:
        return _printable(body.decode("latin-1"))
    if coding == 16:
        return _printable(body.decode("utf-16-be", errors="replace"))
    return ""


def _iso_name(recognition: bytes) -> str:
    """The volume identifier of an ISO 9660 disc (its primary volume descriptor, sector 16)."""
    if recognition[0:6] != b"\x01CD001":
        return ""
    return _printable(recognition[40:72].decode("latin-1"))


def _printable(text: str) -> str:
    """The text without what a message cannot show."""
    return "".join(character for character in text if character.isprintable()).strip()
