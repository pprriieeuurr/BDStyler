"""Files of more than 4 GiB in a disc image (slow): what a reader of the UDF structures finds.

The film of a BD-50 often weighs more than 4 GiB: its size, and the positions in the file and in
the image, then pass the limits of 32-bit numbers (2^31, signed, and 2^32). The sources are sparse
files, written in a few places (around these limits, at the joins of the extents, every 256 MiB)
and empty elsewhere: little disk and little time. The image, about 4.3 GB, is written for real by
:class:`~bdstyler.encoders.iso.UdfkitBackend`, then read back by the reader below, which follows
the UDF structures as a player does and shares no code with ``udfkit``: every byte of every file
must be the source's. Formerly ``spikes/bdmvkit/big_file_test.py``, run by hand on Windows.
"""

from __future__ import annotations

import binascii
import hashlib
import json
import random
import struct
import sys
import tracemalloc
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import BinaryIO

import pytest

from bdstyler.diagnostics import udfcheck
from bdstyler.encoders.iso import IsoResult, UdfkitBackend

pytest.importorskip("udfkit")

pytestmark = [pytest.mark.integration, pytest.mark.slow]

SECTOR = 2048
BIG = (1 << 32) + 123_456  # past both limits, and not a whole number of sectors
#: The longest extent that UDF allows is just under 1 GiB: a file is cut into such extents.
EXTENT = (1 << 30) - SECTOR
#: Where the big file holds data (2 sectors around each place; zeros elsewhere): every 256 MiB,
#: the joins of its extents, 2^31, 2^32 and its end.
MARKS = sorted(
    {
        *range(0, BIG, 1 << 28),
        *(n * EXTENT - SECTOR for n in range(1, 5)),
        (1 << 31) - SECTOR,
        (1 << 32) - SECTOR,
        BIG - 2 * SECTOR,
    }
)


def sparse_file(path: Path, size: int, marks: dict[int, bytes]) -> Path:
    """A file of ``size`` bytes holding ``marks`` (offset → bytes), holes elsewhere."""
    with path.open("wb") as handle:
        if sys.platform == "win32":
            _set_sparse(handle.fileno())
        for offset, data in marks.items():
            handle.seek(offset)
            handle.write(data)
        handle.truncate(size)
    return path


def _set_sparse(fileno: int) -> None:
    """NTFS writes the holes of a file as zeros, unless the file is first marked sparse. (A file
    system without sparse files writes them anyway: slower, not wrong.)"""
    import ctypes
    import msvcrt
    from ctypes import wintypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    control = kernel32.DeviceIoControl
    control.argtypes = [
        wintypes.HANDLE, wintypes.DWORD, wintypes.LPVOID, wintypes.DWORD,
        wintypes.LPVOID, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD), wintypes.LPVOID,
    ]  # fmt: skip
    control.restype = wintypes.BOOL
    returned = wintypes.DWORD()
    fsctl_set_sparse = 0x000900C4
    control(msvcrt.get_osfhandle(fileno), fsctl_set_sparse, None, 0, None, 0, returned, None)


def _u16(data: bytes, offset: int) -> int:
    return int(struct.unpack_from("<H", data, offset)[0])


def _u32(data: bytes, offset: int) -> int:
    return int(struct.unpack_from("<I", data, offset)[0])


@dataclass(frozen=True)
class Found:
    """A file as the image describes it: its size, and where its bytes lie (start, length)."""

    size: int
    extents: tuple[tuple[int, int], ...]


class UdfReader:
    """What a player follows to find a file in a UDF 2.50 image (ECMA-167, OSTA UDF 2.50):
    anchor, volume descriptors, partition maps (physical and metadata), file set, directories,
    file entries and their allocation descriptors, each descriptor checked (tag, checksum, CRC,
    location). For this test only: no code in common with ``udfkit`` nor with ``udfcheck``.
    """

    def __init__(self, stream: BinaryIO) -> None:
        self.stream = stream
        anchor = self.descriptor(self.sector(256), 2, 256)  # Anchor Volume Descriptor Pointer
        length, location = _u32(anchor, 16), _u32(anchor, 20)
        starts: dict[int, int] = {}  # partition number → first sector
        volume = b""
        for number in range(location, location + length // SECTOR):
            block = self.sector(number)
            tag = _u16(block, 0)
            self.descriptor(block, tag, number)
            if tag == 5:  # Partition Descriptor
                starts[_u16(block, 22)] = _u32(block, 188)
            elif tag == 6:  # Logical Volume Descriptor
                volume = block
            elif tag == 8:  # Terminating Descriptor
                break
        assert volume and _u32(volume, 212) == SECTOR, "no logical volume of 2048-byte blocks"
        self.maps: list[int | None] = []  # per reference: the first sector, None for metadata
        self.metadata: list[tuple[int, int]] = []  # sectors of the metadata partition
        offset, metadata_file = 440, None
        for _ in range(_u32(volume, 268)):
            if volume[offset] == 1:  # type 1: a physical partition
                self.maps.append(starts[_u16(volume, offset + 4)])
            else:
                assert volume[offset + 5 : offset + 28] == b"*UDF Metadata Partition"
                self.maps.append(None)
                metadata_file = (starts[_u16(volume, offset + 38)], _u32(volume, offset + 40))
            offset += volume[offset + 1]
        assert metadata_file is not None, "UDF 2.50 without a metadata partition"
        start, block = metadata_file
        size, extents = self.entry(self.sector(start + block), block, None)
        for _, position, length in extents:
            self.metadata.append((start + position, -(-length // SECTOR)))
        assert size == sum(length for _, _, length in extents)
        fileset = self.descriptor(
            self.sector(self.locate(_u16(volume, 256), _u32(volume, 252))), 256, _u32(volume, 252)
        )
        self.root = (_u16(fileset, 408), _u32(fileset, 404))

    def sector(self, number: int, count: int = 1) -> bytes:
        self.stream.seek(number * SECTOR)
        data = self.stream.read(count * SECTOR)
        assert len(data) == count * SECTOR, f"sector {number} beyond the image"
        return data

    @staticmethod
    def descriptor(data: bytes, tag: int, location: int | None) -> bytes:
        """``data`` if it starts with a valid tag ``tag``, recorded at ``location`` (the logical
        block that holds it; not checked if ``None``)."""
        assert _u16(data, 0) == tag, f"tag {_u16(data, 0)} instead of {tag}"
        assert (sum(data[0:4]) + sum(data[5:16])) & 0xFF == data[4], f"checksum of tag {tag}"
        length = _u16(data, 10)
        assert binascii.crc_hqx(data[16 : 16 + length], 0) == _u16(data, 8), f"CRC of tag {tag}"
        assert location is None or _u32(data, 12) == location, f"tag {tag} out of its place"
        return data

    def locate(self, reference: int, block: int) -> int:
        """Sector of logical block ``block`` of the partition ``reference``."""
        start = self.maps[reference]
        if start is not None:
            return start + block
        skipped = 0
        for first, count in self.metadata:
            if block < skipped + count:
                return first + block - skipped
            skipped += count
        raise AssertionError(f"block {block} beyond the metadata partition")

    def entry(
        self, data: bytes, block: int, reference: int | None
    ) -> tuple[int, list[tuple[int | None, int, int]]]:
        """A (extended) file entry: its size, and its extents as (partition, block, length)."""
        tag = _u16(data, 0)
        assert tag in (261, 266), f"tag {tag} instead of a file entry"
        self.descriptor(data, tag, block)
        size = int(struct.unpack_from("<Q", data, 56)[0])
        lengths, base = (168, 176) if tag == 261 else (208, 216)
        start = base + _u32(data, lengths)
        area = data[start : start + _u32(data, lengths + 4)]
        kind = _u16(data, 34) & 7  # 0: short descriptors, 1: long ones
        assert kind in (0, 1), f"allocation descriptors of type {kind}"
        step = 8 if kind == 0 else 16
        extents: list[tuple[int | None, int, int]] = []
        while len(area) >= step:
            raw, position = _u32(area, 0), _u32(area, 4)
            length, flavor = raw & 0x3FFFFFFF, raw >> 30
            partition = reference if kind == 0 else _u16(area, 8)
            if length == 0:
                break
            if flavor == 3:  # the list goes on in an Allocation Extent Descriptor
                assert partition is not None
                more = self.descriptor(self.sector(self.locate(partition, position)), 258, position)
                area = more[24 : 24 + _u32(more, 20)]
                continue
            assert flavor == 0, "an extent allocated but not recorded"
            extents.append((partition, position, length))
            area = area[step:]
        return size, extents

    def files(self) -> dict[str, Found]:
        """Every file of the image, by path (``/BDMV/index.bdmv``)."""
        found: dict[str, Found] = {}
        self._walk(*self.root, "", found)
        return found

    def _walk(self, reference: int, block: int, path: str, found: dict[str, Found]) -> None:
        data = self.sector(self.locate(reference, block))
        size, extents = self.entry(data, block, reference)
        if data[27] != 4:  # the file type of its ICB tag: not a directory
            spans = []
            for partition, position, length in extents:
                assert partition is not None and self.maps[partition] is not None, path
                spans.append((self.locate(partition, position) * SECTOR, length))
            assert sum(length for _, length in spans) == size, path
            found[path] = Found(size, tuple(spans))
            return
        content = b"".join(
            self.read_blocks(reference if partition is None else partition, position, length)
            for partition, position, length in extents
        )[:size]
        offset = 0
        while offset < size:
            fid = self.descriptor(content[offset:], 257, None)  # a File Identifier Descriptor
            characteristics, name_length = fid[18], fid[19]
            child = (_u16(fid, 28), _u32(fid, 24))
            used = _u16(fid, 36)
            name = fid[38 + used : 38 + used + name_length]
            offset += (38 + used + name_length + 3) // 4 * 4
            if characteristics & 8:  # the parent directory
                continue
            text = name[1:].decode("latin-1" if name[0] == 8 else "utf-16-be")
            self._walk(*child, f"{path}/{text}", found)

    def read_blocks(self, reference: int, block: int, length: int) -> bytes:
        """``length`` bytes from logical block ``block`` of the partition ``reference``."""
        sectors = range(block, block - (-length // SECTOR))
        return b"".join(self.sector(self.locate(reference, n)) for n in sectors)[:length]

    def chunks(self, file: Found, size: int = 16 << 20) -> Iterator[bytes]:
        """The bytes of ``file``, piece after piece."""
        for start, length in file.extents:
            for offset in range(0, length, size):
                self.stream.seek(start + offset)
                yield self.stream.read(min(size, length - offset))


@dataclass
class Big:
    sources: dict[str, Path]  # path in the image → source file
    image: Path
    result: IsoResult
    peak: int  # the most memory that Python held while the image was written and read back


@pytest.fixture(scope="module")
def big(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Big]:
    root = tmp_path_factory.mktemp("big")
    disc = root / "disc"
    stream = disc / "BDMV" / "STREAM"
    stream.mkdir(parents=True)
    (disc / "CERTIFICATE").mkdir()
    generator = random.Random(2026)
    marks = {offset: generator.randbytes(2 * SECTOR) for offset in MARKS}
    small = stream / "00002.m2ts"
    small.write_bytes(generator.randbytes(1_000_003))
    index = disc / "BDMV" / "index.bdmv"
    index.write_bytes(generator.randbytes(156))
    sources = {
        "/BDMV/STREAM/00001.m2ts": sparse_file(stream / "00001.m2ts", BIG, marks),
        "/BDMV/STREAM/00002.m2ts": small,  # after the big file: beyond 4 GiB in the image
        "/BDMV/index.bdmv": index,
    }
    image = root / "big.iso"
    tracemalloc.start()
    try:
        backend = UdfkitBackend(date=datetime(2026, 12, 4, tzinfo=UTC))
        result = backend.build(disc, "BIG_FILES", image)
        peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
    try:
        yield Big(sources, image, result, peak)
    finally:  # about 4.3 GB: not left in pytest's temporary folders
        for path in (image, *sources.values()):
            path.unlink(missing_ok=True)


def test_the_image_passes_4_gib_and_is_verified(big: Big) -> None:
    assert big.result.verified
    assert big.result.size_bytes == big.image.stat().st_size == big.result.sectors * SECTOR
    assert big.result.size_bytes > BIG > 1 << 32


def test_its_manifest_gives_each_file_the_digest_of_its_source(big: Big) -> None:
    manifest = big.image.with_name(f"{big.image.name}.manifest.json")
    files = {
        entry["path"]: entry for entry in json.loads(manifest.read_text(encoding="utf-8"))["files"]
    }
    assert sorted(files) == sorted(big.sources)
    for path, source in big.sources.items():
        with source.open("rb") as handle:
            digest = hashlib.file_digest(handle, "sha256").hexdigest()
        assert files[path]["bytes"] == source.stat().st_size
        assert files[path]["sha256"].lower() == digest, path


def test_a_reader_of_the_udf_structures_finds_each_file_whole(big: Big) -> None:
    with big.image.open("rb") as stream:
        reader = UdfReader(stream)
        found = reader.files()
        assert sorted(found) == sorted(big.sources)
        for path, source in big.sources.items():
            assert found[path].size == source.stat().st_size, path
            offset = 0
            with source.open("rb") as original:
                for chunk in reader.chunks(found[path]):
                    if original.read(len(chunk)) != chunk:  # not "assert": no diff of 16 MiB
                        pytest.fail(f"{path}: differs from its source within {offset:,} + 16 MiB")
                    offset += len(chunk)
                assert offset == found[path].size and original.read(1) == b""
    extents = found["/BDMV/STREAM/00001.m2ts"].extents
    assert len(extents) >= 5 and all(length < 1 << 30 for _, length in extents)
    assert max(start for file in found.values() for start, _ in file.extents) > 1 << 32


def test_its_descriptors_are_those_of_udf_2_50(big: Big) -> None:
    report = udfcheck.check_image(big.image)
    assert report.ok, report.problems
    assert report.revision == 0x0250 and report.metadata_partition


def test_the_memory_stays_flat_while_the_image_is_written_and_read(big: Big) -> None:
    """``udfkit`` copies and BDStyler reads the image back block after block: whatever the size
    of the files, a few MiB."""
    assert big.peak < 64 << 20, f"{big.peak / (1 << 20):,.0f} MiB"
