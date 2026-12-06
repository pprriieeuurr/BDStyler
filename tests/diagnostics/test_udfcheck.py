"""The UDF judge on an image of ``udfkit`` (through BDStyler's backend), sound, then damaged."""

from __future__ import annotations

import re
from datetime import UTC, datetime
from pathlib import Path

import pytest

from bdstyler.diagnostics import udfcheck
from bdstyler.diagnostics.udfcheck import SECTOR
from bdstyler.encoders.iso import UdfkitBackend

pytest.importorskip("udfkit")


@pytest.fixture(scope="module")
def image(tmp_path_factory: pytest.TempPathFactory) -> Path:
    root = tmp_path_factory.mktemp("udf")
    disc = root / "disc"
    (disc / "BDMV" / "STREAM").mkdir(parents=True)
    (disc / "CERTIFICATE").mkdir()
    (disc / "BDMV" / "index.bdmv").write_bytes(b"INDX0200" + bytes(148))
    (disc / "BDMV" / "STREAM" / "00001.m2ts").write_bytes(bytes(192 * 10_000))
    backend = UdfkitBackend(date=datetime(2026, 12, 2, tzinfo=UTC))
    return backend.build(disc, "JUDGE", root / "disc.iso").path


def changed(image: Path, folder: Path, sector: int, offset: int) -> Path:
    """A copy of ``image`` with one byte inverted."""
    data = bytearray(image.read_bytes())
    data[sector * SECTOR + offset] ^= 0xFF
    copy = folder / "damaged.iso"
    copy.write_bytes(bytes(data))
    return copy


def sector_of(report: udfcheck.UdfReport, name: str) -> int:
    (line,) = (line for line in report.lines if re.match(rf"sector \d+: {name} ", line))
    return int(line.split()[1].rstrip(":"))


def test_an_image_of_udfkit_is_udf_2_50_with_a_metadata_partition(image: Path) -> None:
    report = udfcheck.check_image(image)
    assert report.ok, report.problems
    assert report.revision == 0x0250 and report.metadata_partition
    assert report.integrity == (0x0250, 0x0250, 0x0250)
    assert [partition.contents for partition in report.partitions] == ["+NSR03"]
    assert "volume recognition: BEA01 NSR03 TEA01" in report.lines
    assert sum("anchor valid" in line for line in report.lines) == 2


def test_a_damaged_descriptor_is_named(image: Path, tmp_path: Path) -> None:
    lvd = sector_of(udfcheck.check_image(image), "LVD")
    report = udfcheck.check_image(changed(image, tmp_path, lvd, 300))
    assert f"damaged LVD descriptor at sector {lvd}" in report.problems
    assert not report.ok and report.revision is None


def test_a_damaged_anchor_leaves_one(image: Path, tmp_path: Path) -> None:
    report = udfcheck.check_image(changed(image, tmp_path, 256, 20))
    assert report.problems == (
        "damaged anchor at sector 256",
        "1 valid anchor, at least 2 expected",
    )
    assert report.revision == 0x0250  # the other anchor still leads to the volume


def with_sectors(image: Path, folder: Path, sectors: dict[int, bytes]) -> Path:
    """A copy of ``image`` where each sector of ``sectors`` starts with the bytes given."""
    data = bytearray(image.read_bytes())
    for sector, start in sectors.items():
        data[sector * SECTOR : sector * SECTOR + len(start)] = start
    copy = folder / "changed.iso"
    copy.write_bytes(bytes(data))
    return copy


def third_anchor(image: Path) -> tuple[int, bytes]:
    """The third place of an anchor, N - 256, and the anchor of sector 256 written for it:
    the same body, a tag that says where it is recorded and sums right again."""
    data = image.read_bytes()
    place = len(data) // SECTOR - 1 - 256
    assert place > 256 and not any(data[place * SECTOR : (place + 1) * SECTOR])  # file data
    block = bytearray(data[256 * SECTOR : 257 * SECTOR])
    block[12:16] = place.to_bytes(4, "little")
    block[4] = (sum(block[:16]) - block[4]) % 256
    return place, bytes(block)


#: The first bytes of the sector that made the judge call a sound image damaged (qualification
#: disc 4, 2026-12-06): file data, which happens to start like the identifier of an anchor.
DATA_LIKE_A_TAG = bytes.fromhex("02008405000000840500c26402008405000000840500c264")


def test_file_data_that_starts_like_an_anchor_is_no_damaged_anchor(
    image: Path, tmp_path: Path
) -> None:
    # udfkit records two anchors, at sector 256 and in the last sector: where a third one could
    # be lies file data, which may start with anything.
    place, _ = third_anchor(image)
    assert int.from_bytes(DATA_LIKE_A_TAG[:2], "little") == 2  # "anchor", for a tag
    report = udfcheck.check_image(
        with_sectors(image, tmp_path, {place: DATA_LIKE_A_TAG, place + 1: DATA_LIKE_A_TAG})
    )
    assert report.ok, report.problems
    assert f"sector {place}: no anchor" in report.lines
    assert sum("anchor valid" in line for line in report.lines) == 2


def test_the_third_anchor_is_read_256_sectors_before_the_last_one(
    image: Path, tmp_path: Path
) -> None:
    place, anchor = third_anchor(image)
    report = udfcheck.check_image(with_sectors(image, tmp_path, {place: anchor}))
    assert report.ok, report.problems
    assert sum("anchor valid" in line for line in report.lines) == 3
    line = f"sector {place}: anchor valid, main sequence of 32768 bytes at sector 32"
    assert line in report.lines


def test_two_anchors_are_enough_wherever_they_are(image: Path, tmp_path: Path) -> None:
    # Other tools record sector 256 and N - 256, and nothing in the last sector.
    place, anchor = third_anchor(image)
    last = place + 256
    report = udfcheck.check_image(
        with_sectors(image, tmp_path, {place: anchor, last: bytes(SECTOR)})
    )
    assert report.ok, report.problems
    assert f"sector {last}: no anchor" in report.lines


def test_a_damaged_third_anchor_is_named(image: Path, tmp_path: Path) -> None:
    place, anchor = third_anchor(image)
    damaged = bytearray(anchor)
    damaged[20] ^= 0xFF  # in its body: the tag still sums right, its CRC no longer matches
    report = udfcheck.check_image(with_sectors(image, tmp_path, {place: bytes(damaged)}))
    assert report.problems == (f"damaged anchor at sector {place}",)
    assert report.revision == 0x0250  # the two others lead to the volume


def test_a_truncated_image_is_reported_without_a_crash(image: Path, tmp_path: Path) -> None:
    cut = tmp_path / "cut.iso"
    data = image.read_bytes()
    cut.write_bytes(data[: len(data) // 2 + 1000])
    report = udfcheck.check_image(cut)
    assert f"size not a multiple of {SECTOR} bytes" in report.problems
    assert "1 valid anchor, at least 2 expected" in report.problems


@pytest.mark.parametrize("content", [b"", bytes(SECTOR * 600)])
def test_a_file_that_is_no_udf_image(tmp_path: Path, content: bytes) -> None:
    path = tmp_path / "other.iso"
    path.write_bytes(content)
    report = udfcheck.check_image(path)
    assert report.problems == (
        "incomplete volume recognition sequence (BEA01, NSR0x, TEA01)",
        "no valid anchor (AVDP)",
    )


def test_crc_itu_t_check_value() -> None:
    assert udfcheck.crc_itu_t(b"123456789") == 0x31C3
