"""UDF structures of a disc image, read independently of the library that wrote it.

Only what tells the revision and the integrity of an image is read: the volume recognition
sequence (sectors 16 to 24), the anchors (AVDP), the main volume descriptor sequence (PVD, PD,
LVD, IUVD…), the partition maps (type 1, and type 2 for the metadata partition) and the logical
volume integrity descriptor (LVID). The tag of each descriptor is checked: its checksum, its
CRC-ITU-T and the sector it says it is recorded at. ECMA-167 and OSTA UDF 2.50; standard library
only, all values little-endian. The file system itself (folders, files) is not walked.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO

SECTOR = 2048
TAGS = {
    1: "PVD",
    2: "AVDP",
    3: "VDP",
    4: "IUVD",
    5: "PD",
    6: "LVD",
    7: "USD",
    8: "TD",
    9: "LVID",
    256: "FSD",
    257: "FID",
    261: "FE",
    266: "EFE",
}
#: Contents of a partition holding a UDF file system (ECMA-167 3/10.5.5).
_FILE_SYSTEM_CONTENTS = ("+NSR02", "+NSR03")


def crc_itu_t(data: bytes) -> int:
    """CRC-ITU-T (polynomial 0x1021, initial value 0) of the descriptor tags."""
    crc = 0
    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) & 0xFFFF if crc & 0x8000 else (crc << 1) & 0xFFFF
    return crc


@dataclass(frozen=True, slots=True)
class Tag:
    """The tag that starts every descriptor (ECMA-167 3/7.2)."""

    id: int
    version: int
    checksum_ok: bool
    crc_ok: bool
    location: int
    location_ok: bool

    @property
    def name(self) -> str:
        return TAGS.get(self.id, f"?{self.id}")

    @property
    def ok(self) -> bool:
        return self.checksum_ok and self.crc_ok and self.location_ok


def read_tag(block: bytes, expected_location: int | None = None) -> Tag:
    """The tag at the start of ``block`` (one sector); ``expected_location``: where it was read."""
    ident, version, checksum, _reserved, _serial, crc, crc_length, location = struct.unpack(
        "<HHBBHHHI", block[:16]
    )
    body = block[16 : 16 + crc_length]
    return Tag(
        id=ident,
        version=version,
        checksum_ok=(sum(block[:16]) - block[4]) % 256 == checksum,
        crc_ok=len(body) == crc_length and crc_itu_t(body) == crc,
        location=location,
        location_ok=expected_location in (None, location),
    )


def _entity(field: bytes) -> tuple[str, bytes]:
    """An entity identifier (regid): its name and its 8-byte suffix."""
    return field[1:24].split(b"\0")[0].decode("latin-1"), field[24:32]


def _dstring(field: bytes) -> str:
    """A fixed-length string (dstring): compression byte, characters, then used length."""
    if not field or field[-1] == 0:
        return ""
    used = field[-1]
    if field[0] == 16:
        return field[1:used].decode("utf-16-be", "replace")
    return field[1:used].decode("latin-1", "replace")


def revision_text(revision: int) -> str:
    """``0x0250`` → ``"2.50"``."""
    return f"{revision >> 8}.{revision & 0xFF:02X}"


@dataclass(frozen=True, slots=True)
class Partition:
    number: int
    contents: str
    access: int
    start: int
    length: int  # in sectors


@dataclass(frozen=True, slots=True)
class UdfReport:
    """What :func:`check_image` read: a readable account, the problems and the main facts."""

    lines: tuple[str, ...]
    problems: tuple[str, ...]
    #: UDF revision declared by the logical volume (``0x0250`` = 2.50); ``None`` if unread.
    revision: int | None = None
    #: True if a partition map is a metadata partition (required by UDF 2.50 for Blu-ray).
    metadata_partition: bool = False
    #: Revisions of the integrity descriptor: minimum read, minimum write, maximum write.
    integrity: tuple[int, int, int] | None = None
    partitions: tuple[Partition, ...] = ()

    @property
    def ok(self) -> bool:
        return not self.problems


class _Image:
    def __init__(self, handle: BinaryIO, size: int) -> None:
        self.handle = handle
        self.sectors = size // SECTOR

    def sector(self, number: int) -> bytes | None:
        """A whole sector, or ``None`` if the image does not hold it."""
        if not 0 <= number < self.sectors:
            return None
        self.handle.seek(number * SECTOR)
        block = self.handle.read(SECTOR)
        return block if len(block) == SECTOR else None


def check_image(path: Path) -> UdfReport:
    """Reads the UDF structures of the image ``path``; never raises for a damaged image."""
    size = path.stat().st_size
    lines = [f"{path.name}: {size:,} bytes = {size / SECTOR:g} sectors of {SECTOR}"]
    problems: list[str] = []
    if size % SECTOR:
        problems.append(f"size not a multiple of {SECTOR} bytes")
    with path.open("rb") as handle:
        return _check(_Image(handle, size), lines, problems)


def _check(image: _Image, lines: list[str], problems: list[str]) -> UdfReport:
    # Volume recognition sequence
    idents = []
    for number in range(16, 25):
        block = image.sector(number)
        if block is None:
            break
        ident = block[1:6].decode("latin-1")
        if block[0] == 0 and ident.isalnum():
            idents.append(ident)
    lines.append(f"volume recognition: {' '.join(idents) or 'none'}")
    if (
        "BEA01" not in idents
        or "TEA01" not in idents
        or not any(ident.startswith("NSR0") for ident in idents)
    ):
        problems.append("incomplete volume recognition sequence (BEA01, NSR0x, TEA01)")

    # Anchors: at least two of sectors 256, N - 256 and N, N being the last sector of the volume
    # (ECMA-167 3/8.4.2.1). An image need not have all three, and file data may lie where it
    # has none: only a sector whose tag says "anchor" and sums right is one, sound or damaged.
    # Data that merely starts with the two bytes of that identifier is no damaged anchor.
    main: tuple[int, int] | None = None
    anchors = 0
    last = image.sectors - 1
    for location in dict.fromkeys((256, last - 256, last)):
        block = image.sector(location)
        tag = read_tag(block, location) if block is not None else None
        if block is None or tag is None or tag.id != 2 or not tag.checksum_ok:
            lines.append(f"sector {location}: no anchor")
            continue
        length, start = struct.unpack("<II", block[16:24])
        lines.append(
            f"sector {location}: anchor {'valid' if tag.ok else 'DAMAGED'}, "
            f"main sequence of {length} bytes at sector {start}"
        )
        if not tag.ok:
            problems.append(f"damaged anchor at sector {location}")
            continue
        anchors += 1
        if main is None:
            main = (start, length)
    if main is None:
        problems.append("no valid anchor (AVDP)")
        return UdfReport(tuple(lines), tuple(problems))
    if anchors < 2:
        problems.append(f"{anchors} valid anchor, at least 2 expected")

    # Main volume descriptor sequence
    start, length = main
    partitions: list[Partition] = []
    volume: bytes | None = None
    for offset in range(length // SECTOR):
        block = image.sector(start + offset)
        if block is None:
            problems.append(f"descriptor at sector {start + offset} beyond the end of the image")
            break
        tag = read_tag(block, start + offset)
        lines.append(
            f"sector {start + offset}: {tag.name} (tag {tag.id}, version {tag.version}) "
            f"{'valid' if tag.ok else 'DAMAGED'}"
        )
        if not tag.ok:
            problems.append(f"damaged {tag.name} descriptor at sector {start + offset}")
            continue
        if tag.id == 5:
            (number,) = struct.unpack("<H", block[22:24])
            contents, _ = _entity(block[24:56])
            access, first, count = struct.unpack("<III", block[184:196])
            partitions.append(Partition(number, contents, access, first, count))
            lines.append(
                f"  partition {number}: {contents}, access {access}, "
                f"{count} sectors from sector {first}"
            )
            if contents not in _FILE_SYSTEM_CONTENTS:
                problems.append(f"partition {number}: unexpected contents {contents}")
        elif tag.id == 6:
            volume = block
        elif tag.id == 8:  # terminating descriptor
            break
    if volume is None:
        problems.append("no logical volume descriptor (LVD)")
        return UdfReport(tuple(lines), tuple(problems), partitions=tuple(partitions))

    # Logical volume: domain, revision, partition maps
    (block_size,) = struct.unpack("<I", volume[212:216])
    domain, suffix = _entity(volume[216:248])
    (revision,) = struct.unpack("<H", suffix[:2])
    lines.append(
        f"logical volume '{_dstring(volume[84:212])}': blocks of {block_size} bytes, "
        f"domain {domain}, UDF {revision_text(revision)}"
    )
    if block_size != SECTOR:
        problems.append(f"logical blocks of {block_size} bytes instead of {SECTOR}")
    (map_count,) = struct.unpack("<I", volume[268:272])
    position = 440
    metadata = False
    for _ in range(map_count):
        if position + 2 > len(volume):
            problems.append("partition maps beyond the descriptor")
            break
        kind, map_length = volume[position], volume[position + 1]
        if kind == 1:
            lines.append("  partition map: type 1")
        elif kind == 2:
            ident, _ = _entity(volume[position + 4 : position + 36])
            lines.append(f"  partition map: type 2, {ident}")
            metadata = metadata or "Metadata" in ident
        else:
            lines.append(f"  partition map: type {kind}")
        if map_length == 0:
            problems.append("partition map of length 0")
            break
        position += map_length
    lines.append(f"metadata partition: {'yes' if metadata else 'no'}")

    # Integrity
    integrity: tuple[int, int, int] | None = None
    integrity_length, integrity_location = struct.unpack("<II", volume[432:440])
    block = image.sector(integrity_location) if integrity_length else None
    if block is None:
        problems.append("no integrity descriptor (LVID)")
    else:
        tag = read_tag(block, integrity_location)
        if tag.id != 9 or not tag.ok:
            problems.append(f"damaged integrity descriptor at sector {integrity_location}")
        else:
            partition_count, use_length = struct.unpack("<II", block[72:80])
            use = block[80 + 8 * partition_count : 80 + 8 * partition_count + use_length]
            if len(use) < 46:
                problems.append("integrity descriptor too short")
            else:
                implementation, _ = _entity(use[:32])
                files, folders, min_read, min_write, max_write = struct.unpack("<IIHHH", use[32:46])
                integrity = (min_read, min_write, max_write)
                lines.append(
                    f"integrity: {files} files, {folders} folders, implementation "
                    f"{implementation}, UDF read {revision_text(min_read)}, "
                    f"write {revision_text(min_write)} to {revision_text(max_write)}"
                )
    return UdfReport(
        tuple(lines),
        tuple(problems),
        revision=revision,
        metadata_partition=metadata,
        integrity=integrity,
        partitions=tuple(partitions),
    )
