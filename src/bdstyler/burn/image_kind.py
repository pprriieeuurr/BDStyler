"""Which disc an image holds, as far as its burn cares: a Blu-ray or an AVCHD one.

The burner takes a DVD as it takes a Blu-ray disc: the image of a Blu-ray disc burned on a DVD is
written as it is, and few players read it there — only an AVCHD disc is meant for a DVD, which in
turn would waste a Blu-ray disc. The version of ``/BDMV/index.bdmv`` tells the images apart:
``0100`` of AVCHD, ``0200`` or ``0300`` of a Blu-ray.

Only what leads to that file is read, of a UDF image (ECMA-167, UDF 1.02 to 2.60, the metadata
partition of 2.50 included) as of a disc folder. Anything else gives no answer. Nothing is
written. No Qt import, nothing of the operating system here.
"""

from __future__ import annotations

import logging
import struct
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO

from bdstyler.i18n import tr

__all__ = ["disc_family", "disc_mismatch", "disc_version", "image_family"]

_LOG = logging.getLogger(__name__)

_SECTOR = 2048
#: Tags of the UDF descriptors met here (ECMA-167 3/7.2.1 and 4/7.2.1).
_ANCHOR, _PARTITION, _LOGICAL_VOLUME, _TERMINATOR = 2, 5, 6, 8
_FILE_IDENTIFIER, _FILE_ENTRY, _EXTENDED_FILE_ENTRY = 257, 261, 266
#: What the flags of a file say of its allocation descriptors (ECMA-167 4/14.6.8).
_SHORT, _LONG, _EMBEDDED = 0, 1, 3
#: File characteristics of an identifier that names no child (ECMA-167 4/14.4.3).
_DELETED_OR_PARENT = 0x04 | 0x08
#: Sectors of the sequence of volume descriptors, and bytes of a directory, read at most.
_SEQUENCE, _DIRECTORY = 64, 1 << 20
#: The names of the index of a disc: a Blu-ray's and the short one of camcorders.
_INDEX_NAMES = ("index.bdmv", "index.bdm")
_BLU_RAY_VERSIONS, _AVCHD_VERSION = frozenset({"0200", "0300"}), "0100"
#: The two families of discs, as they are called in every language.
_BLU_RAY, _DVD = "Blu-ray", "DVD"


def disc_version(path: Path) -> str | None:
    """The version of the index of the disc folder or of the image ``path`` ("0100": AVCHD;
    "0200" or "0300": Blu-ray), ``None`` when it cannot be told.
    """
    try:
        if path.is_dir():
            with (path / "BDMV" / "index.bdmv").open("rb") as index:
                header = index.read(8)
        else:
            with path.open("rb") as image:
                header = _Udf(image).start_of_index()
    except (OSError, ValueError, LookupError, struct.error) as exc:
        _LOG.debug("%s: no disc index read: %s", path, exc)
        return None
    version = header[4:8].decode("ascii", "replace")
    return version if header[:4] == b"INDX" and version.isdigit() else None


def image_family(version: str | None) -> str:
    """The family of disc that an image of ``version`` (:func:`disc_version`) is made for:
    "Blu-ray", "DVD" (AVCHD), or nothing when that cannot be told.
    """
    if version in _BLU_RAY_VERSIONS:
        return _BLU_RAY
    return _DVD if version == _AVCHD_VERSION else ""


def disc_family(disc_kind: str) -> str:
    """The family of a disc of ``disc_kind``: "Blu-ray" ("BD-R"…), "DVD" ("DVD+RW"…), or nothing."""
    if disc_kind.startswith("BD"):
        return _BLU_RAY
    return _DVD if disc_kind.startswith(_DVD) else ""


def disc_mismatch(version: str | None, disc_kind: str) -> str:
    """What to say before the image of a disc of ``version`` (:func:`disc_version`) is burned on
    a disc of ``disc_kind`` ("DVD+R"…) of the other family: a Blu-ray disc on a DVD, or an AVCHD
    disc on a Blu-ray disc; nothing otherwise.
    """
    made_for, on = image_family(version), disc_family(disc_kind)
    if not made_for or not on or made_for == on:
        return ""
    if made_for == _BLU_RAY:
        return tr(
            "L'image est celle d'un disque Blu-ray, et le disque du graveur un {kind} : la plupart "
            "des platines ne le liront pas. Pour un DVD, compilez un disque AVCHD (DVD-5 ou DVD-9)."
        ).format(kind=disc_kind)
    return tr(
        "L'image est celle d'un disque AVCHD, fait pour un DVD, et le disque du graveur un {kind}. "
        "Pour un Blu-ray, compilez un disque BD-25 ou BD-50."
    ).format(kind=disc_kind)


@dataclass(frozen=True, slots=True)
class _Extent:
    partition: int  # reference of the partition that holds it
    block: int
    length: int  # in bytes


class _Udf:
    """The part of a UDF image that leads to the index of its disc."""

    def __init__(self, image: BinaryIO) -> None:
        self._image = image
        anchor = self._sector(256)
        if _tag(anchor) != _ANCHOR:
            raise ValueError("no UDF anchor at sector 256")
        length, location = struct.unpack_from("<II", anchor, 16)
        starts: dict[int, int] = {}  # number of a partition: its first sector
        volume = b""
        for index in range(min(length // _SECTOR, _SEQUENCE)):
            descriptor = self._sector(location + index)
            tag = _tag(descriptor)
            if tag == _PARTITION:
                number = struct.unpack_from("<H", descriptor, 22)[0]
                starts[number] = struct.unpack_from("<I", descriptor, 188)[0]
            elif tag == _LOGICAL_VOLUME:
                volume = descriptor
            elif tag == _TERMINATOR:
                break
        if not volume or not starts:
            raise ValueError("no logical volume")
        #: By partition reference: the first sector, or the extents of the metadata file.
        self._partitions: list[int | list[_Extent] | None] = []
        offset = 440
        for _ in range(struct.unpack_from("<I", volume, 268)[0]):
            kind, size = volume[offset], volume[offset + 1]
            if kind == 1:  # a physical partition
                self._partitions.append(starts[struct.unpack_from("<H", volume, offset + 4)[0]])
            elif b"*UDF Metadata Partition" in volume[offset + 4 : offset + 36]:
                number, place = struct.unpack_from("<HI", volume, offset + 38)
                self._partitions.append(self._metadata(number, place, starts))
            else:  # sparable, virtual: not read
                self._partitions.append(None)
            offset += max(size, 1)
        #: Where the file set descriptor is (long_ad of the logical volume).
        self._file_set = _long_ad(volume, 248)

    def start_of_index(self) -> bytes:
        """The first 8 bytes of ``/BDMV/index.bdmv`` (or ``index.bdm``)."""
        file_set = self._blocks(_Extent(self._file_set.partition, self._file_set.block, _SECTOR))
        root = _long_ad(file_set, 400)
        bdmv = self._child(root, ("bdmv",))
        index = self._child(bdmv, _INDEX_NAMES)
        return self._contents(index, 8)

    # ------------------------------------------------------------------ the structures
    def _sector(self, number: int) -> bytes:
        self._image.seek(number * _SECTOR)
        data = self._image.read(_SECTOR)
        if len(data) != _SECTOR:
            raise ValueError("the image ends early")
        return data

    def _metadata(self, number: int, place: int, starts: dict[int, int]) -> list[_Extent]:
        """The extents of the metadata file, whose file entry is at block ``place`` of the
        physical partition ``number``: their blocks are those of a physical partition."""
        start = starts[number]
        reference = len(self._partitions) + 1  # not used: these extents name no other partition
        _, extents, embedded = _entry(self._sector(start + place), reference)
        if embedded is not None:
            raise ValueError("an embedded metadata file")
        return [_Extent(start, extent.block, extent.length) for extent in extents]

    def _physical(self, partition: int, block: int) -> int:
        """The sector of the image that block ``block`` of the partition ``partition`` is in."""
        place = self._partitions[partition]
        if isinstance(place, int):
            return place + block
        if place is None:
            raise ValueError("a kind of partition that is not read")
        for extent in place:  # of the metadata file: its "partition" is a first sector
            blocks = extent.length // _SECTOR
            if block < blocks:
                return extent.partition + extent.block + block
            block -= blocks
        raise ValueError("a block outside the metadata file")

    def _blocks(self, extent: _Extent) -> bytes:
        if extent.length > _DIRECTORY:  # a length that is no file system's: not read
            raise ValueError("an extent longer than what is read")
        count = -(-extent.length // _SECTOR)
        data = b"".join(
            self._sector(self._physical(extent.partition, extent.block + i)) for i in range(count)
        )
        return data[: extent.length]

    def _contents(self, icb: _Extent, most: int) -> bytes:
        """At most ``most`` bytes of the file whose entry is ``icb``."""
        size, extents, embedded = _entry(self._blocks(icb), icb.partition)
        wanted = min(size, most)
        if embedded is not None:
            return embedded[:wanted]
        data = b""
        for extent in extents:
            if len(data) >= wanted:
                break
            part = min(extent.length, wanted - len(data))
            data += self._blocks(_Extent(extent.partition, extent.block, part))
        return data[:wanted]

    def _child(self, directory: _Extent, names: tuple[str, ...]) -> _Extent:
        """The entry of the child of ``directory`` that has one of ``names`` (in any case)."""
        found: dict[str, _Extent] = {}
        for name, icb in _identifiers(self._contents(directory, _DIRECTORY)):
            found.setdefault(name.casefold(), icb)
        for name in names:
            if name in found:
                return found[name]
        raise ValueError(f"no {names[0]} in the image")


def _tag(descriptor: bytes) -> int:
    return int.from_bytes(descriptor[:2], "little")


def _long_ad(data: bytes, offset: int) -> _Extent:
    length, block, partition = struct.unpack_from("<IIH", data, offset)
    return _Extent(partition, block, length & 0x3FFFFFFF)


def _entry(data: bytes, partition: int) -> tuple[int, list[_Extent], bytes | None]:
    """The size, the recorded extents and the embedded contents of the file entry ``data``, which
    is in the partition of reference ``partition``."""
    tag = _tag(data)
    if tag == _FILE_ENTRY:
        attributes, descriptors, base = *struct.unpack_from("<II", data, 168), 176
    elif tag == _EXTENDED_FILE_ENTRY:
        attributes, descriptors, base = *struct.unpack_from("<II", data, 208), 216
    else:
        raise ValueError("not a file entry")
    size = struct.unpack_from("<Q", data, 56)[0]
    kind = struct.unpack_from("<H", data, 34)[0] & 0x07
    start = base + attributes
    table = data[start : start + descriptors]
    if len(table) != descriptors:
        raise ValueError("allocation descriptors outside their entry")
    if kind == _EMBEDDED:
        return size, [], table
    if kind not in (_SHORT, _LONG):
        raise ValueError("allocation descriptors of a kind that is not read")
    step = 8 if kind == _SHORT else 16
    extents = []
    for offset in range(0, len(table) - step + 1, step):
        length = struct.unpack_from("<I", table, offset)[0]
        kept, length = length >> 30, length & 0x3FFFFFFF
        if not length:
            break
        if kept:  # not recorded, or more descriptors elsewhere: not read
            raise ValueError("an extent that is not recorded")
        if kind == _SHORT:
            block = struct.unpack_from("<I", table, offset + 4)[0]
            extents.append(_Extent(partition, block, length))
        else:
            block, reference = struct.unpack_from("<IH", table, offset + 4)
            extents.append(_Extent(reference, block, length))
    return size, extents, None


def _identifiers(data: bytes) -> Iterator[tuple[str, _Extent]]:
    """The names and the entries of the children that a directory lists."""
    offset = 0
    while offset + 38 <= len(data) and _tag(data[offset : offset + 2]) == _FILE_IDENTIFIER:
        characteristics, length = data[offset + 18], data[offset + 19]
        used = struct.unpack_from("<H", data, offset + 36)[0]
        name = data[offset + 38 + used : offset + 38 + used + length]
        if not characteristics & _DELETED_OR_PARENT and name[:1] in (b"\x08", b"\x10"):
            text = name[1:].decode("latin-1" if name[0] == 8 else "utf-16-be", "replace")
            yield text, _long_ad(data, offset + 20)
        offset += (38 + used + length + 3) & ~3
