"""Room on a Blu-ray disc, and room that a disc folder takes in a UDF image."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest

from bdstyler.bdmv.capacity import BD25_BYTES, BD50_BYTES, SECTOR, Content, image_size, measure


def disc_folder(root: Path, clips: int, clip_bytes: int) -> Path:
    """A disc folder: ``clips`` clips, the n-th of ``n × clip_bytes`` bytes."""
    stream = root / "BDMV" / "STREAM"
    stream.mkdir(parents=True)
    (root / "BDMV" / "index.bdmv").write_bytes(b"INDX0200")
    (root / "BDMV" / "empty.bin").write_bytes(b"")
    (root / "CERTIFICATE").mkdir()
    for number in range(1, clips + 1):
        (stream / f"{number:05d}.m2ts").write_bytes(b"\x47" * (clip_bytes * number))
    return root


def test_the_capacities_of_recordable_discs() -> None:
    assert (BD25_BYTES, BD50_BYTES) == (25_025_314_816, 50_050_629_632)
    assert BD25_BYTES % SECTOR == 0 and BD50_BYTES == 2 * BD25_BYTES


class TestMeasure:
    def test_files_in_whole_sectors_and_every_entry(self, tmp_path: Path) -> None:
        folder = disc_folder(tmp_path / "disc", clips=2, clip_bytes=192_000)
        # clips of 192,000 and 384,000 bytes: 94 and 188 sectors; index: 1; empty file: 0
        assert measure(folder) == Content(size=(94 + 188 + 1) * SECTOR, entries=7)

    def test_hidden_entries_stay_out_as_they_do_of_the_image(self, tmp_path: Path) -> None:
        folder = disc_folder(tmp_path / "disc", clips=1, clip_bytes=4096)
        before = measure(folder)
        work = folder / ".bdstyler-work-x"
        work.mkdir()
        (work / "title01.m2ts").write_bytes(b"\x47" * 10_000)
        (folder / "BDMV" / ".DS_Store").write_bytes(b"x")
        assert measure(folder) == before

    def test_a_missing_folder_raises(self, tmp_path: Path) -> None:
        with pytest.raises(OSError):
            measure(tmp_path / "absent")


class TestImageSize:
    def test_the_file_system_comes_on_top(self) -> None:
        assert image_size(Content(size=10 * SECTOR, entries=5)) == (10 + 4 * 5 + 400) * SECTOR

    def test_udfkit_writes_no_more_than_the_bound(self, tmp_path: Path) -> None:
        bluray = pytest.importorskip("udfkit.bluray")
        # 60 clips: the STREAM directory takes more than one sector
        folder = disc_folder(tmp_path / "disc", clips=60, clip_bytes=3000)
        image = tmp_path / "disc.iso"
        stats = bluray.write_image(
            str(folder), str(image), "TEST", date=datetime(2026, 12, 4, tzinfo=UTC)
        )
        written = image.stat().st_size
        assert stats["bytes"] == written
        assert written <= image_size(measure(folder)) <= written + 1_000_000
