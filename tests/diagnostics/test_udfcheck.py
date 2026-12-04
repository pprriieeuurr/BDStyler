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
