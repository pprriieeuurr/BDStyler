"""Room on a disc, Blu-ray or DVD, and room that a disc folder takes once in a UDF image.

Capacities of recordable discs, in 2048-byte sectors: 12,219,392 for one layer (BD-25) and
24,438,784 for two (BD-50), the 25.025 and 50.05 GB of the BD-ROM physical format. A DVD
holds 2,295,104 sectors for one layer (DVD-5, 4.7 GB: a DVD+R or a DVD+RW; a DVD-R or a DVD-RW
holds a few more) and 4,171,712 for two (DVD-9, 8.5 GB: a DVD-R DL; a DVD+R DL holds a few
more): the smaller of each pair, so that a disc made for it fits every recordable disc of its
kind.

A UDF image holds the files, each rounded up to whole sectors, and the file system: volume
structures, anchors, a file entry for each file, a directory for each folder, and the copy of
the metadata. :func:`image_size` allows four sectors for each entry and 400 for the rest: more
than udfkit 0.2.1 writes (a test compares them).
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

__all__ = [
    "BD25_BYTES",
    "BD50_BYTES",
    "DVD5_BYTES",
    "DVD9_BYTES",
    "SECTOR",
    "Content",
    "image_size",
    "measure",
]

SECTOR = 2048
BD25_BYTES = 12_219_392 * SECTOR  # 25,025,314,816
BD50_BYTES = 24_438_784 * SECTOR  # 50,050,629,632
DVD5_BYTES = 2_295_104 * SECTOR  # 4,700,372,992
DVD9_BYTES = 4_171_712 * SECTOR  # 8,543,666,176
_ENTRY_SECTORS = 4
_VOLUME_SECTORS = 400


@dataclass(frozen=True, slots=True)
class Content:
    """What a folder puts in an image: its files, in whole sectors (bytes), and its entries."""

    size: int
    entries: int


def measure(folder: Path) -> Content:
    """Files and folders under ``folder``; hidden ones stay out, as they do of the image.

    Raises :class:`OSError` if a folder cannot be read.
    """
    size = entries = 0
    pending = [folder]
    while pending:
        with os.scandir(pending.pop()) as found:
            for entry in found:
                if entry.name.startswith("."):
                    continue
                if entry.is_dir():
                    pending.append(Path(entry.path))
                elif entry.is_file():
                    size += -(-entry.stat().st_size // SECTOR) * SECTOR
                else:
                    continue
                entries += 1
    return Content(size=size, entries=entries)


def image_size(content: Content) -> int:
    """Upper bound of the UDF image of a folder holding ``content``."""
    return content.size + (_ENTRY_SECTORS * content.entries + _VOLUME_SECTORS) * SECTOR
