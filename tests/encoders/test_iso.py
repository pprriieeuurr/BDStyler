"""ISO image: interface and ``udfkit`` implementation (real library, pure Python, fast), with
the SHA-256 digests and the read-back that BDStyler computes itself."""

from __future__ import annotations

import hashlib
import importlib
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from bdstyler.encoders import iso as iso_module
from bdstyler.encoders.iso import (
    ImageDigests,
    IsoBackend,
    IsoConformance,
    UdfkitBackend,
    hash_image,
    write_manifest,
)
from bdstyler.tasks import BackendError, BackendUnavailableError, OperationCancelled

pytest.importorskip("udfkit")

SECTOR = 2048
FIXED_DATE = datetime(2026, 12, 2, 12, 0, 0, tzinfo=UTC)
CLIP = bytes(range(256)) * (12 * 1024)  # the movie of the fake disc, 3 MiB
HASHING = "Calcul des empreintes SHA-256"
CHECKING = "Relecture et vérification de l'image"


@pytest.fixture
def disc_folder(tmp_path: Path) -> Path:
    """A fake disc: real file names, arbitrary content (≈ 3 MiB)."""
    root = tmp_path / "disc"
    (root / "BDMV" / "STREAM").mkdir(parents=True)
    (root / "BDMV" / "PLAYLIST").mkdir()
    (root / "CERTIFICATE" / "BACKUP").mkdir(parents=True)
    (root / "BDMV" / "index.bdmv").write_bytes(b"INDX0200" + bytes(148))
    (root / "BDMV" / "PLAYLIST" / "00001.mpls").write_bytes(b"MPLS0200" + bytes(206))
    (root / "BDMV" / "STREAM" / "00001.m2ts").write_bytes(CLIP)
    return root


class TestContract:
    def test_it_is_an_iso_backend_and_declares_its_conformance(self) -> None:
        backend = UdfkitBackend()
        assert isinstance(backend, IsoBackend)
        assert backend.name == "udfkit" and backend.conformance is IsoConformance.BD_ROM
        assert backend.missing_requirements() == []

    def test_missing_library_is_reported(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        real_import = importlib.import_module

        def import_module(name: str, *args: Any) -> Any:
            if name.startswith("udfkit"):
                raise ImportError(name)
            return real_import(name, *args)

        monkeypatch.setattr(importlib, "import_module", import_module)
        backend = UdfkitBackend()
        assert "udfkit" in backend.missing_requirements()[0]
        with pytest.raises(BackendUnavailableError):
            backend.build(tmp_path, "LABEL", tmp_path / "x.iso")


class TestBuild:
    def test_the_image_is_udf_2_50_and_verified(self, disc_folder: Path, tmp_path: Path) -> None:
        iso = tmp_path / "out.iso"
        result = UdfkitBackend(date=FIXED_DATE).build(disc_folder, "TEST_DISC", iso)
        data = iso.read_bytes()
        assert len(data) == result.size_bytes == result.sectors * SECTOR
        assert (
            result.files == 3 and result.directories == 6
        )  # root, BDMV, STREAM, PLAYLIST, CERTIFICATE, BACKUP
        # volume recognition sequence: BEA01, NSR03 (UDF ≥ 2.00), TEA01
        assert [data[(16 + n) * SECTOR + 1 : (16 + n) * SECTOR + 6] for n in range(3)] == [
            b"BEA01",
            b"NSR03",
            b"TEA01",
        ]
        assert result.sha256 == hashlib.sha256(data).hexdigest()
        assert result.verified is True

    def test_manifest_files_are_written_beside_the_image(
        self, disc_folder: Path, tmp_path: Path
    ) -> None:
        iso = tmp_path / "out.iso"
        result = UdfkitBackend(date=FIXED_DATE).build(disc_folder, "TEST_DISC", iso)
        assert (tmp_path / "out.iso.sha256").read_text().split()[0] == result.sha256
        assert (tmp_path / "out.iso.manifest.json").is_file()

    def test_same_input_and_date_give_the_same_image(
        self, disc_folder: Path, tmp_path: Path
    ) -> None:
        first = UdfkitBackend(date=FIXED_DATE).build(disc_folder, "TEST_DISC", tmp_path / "a.iso")
        second = UdfkitBackend(date=FIXED_DATE).build(disc_folder, "TEST_DISC", tmp_path / "b.iso")
        assert first.sha256 == second.sha256

    def test_verification_can_be_skipped(self, disc_folder: Path, tmp_path: Path) -> None:
        result = UdfkitBackend(date=FIXED_DATE, verify=False).build(
            disc_folder, "TEST_DISC", tmp_path / "out.iso"
        )
        assert result.verified is False and len(result.sha256) == 64

    @pytest.mark.parametrize(
        ("where", "named"),
        [
            ("file", "/BDMV/STREAM/00001.m2ts"),
            ("structures", "aucun fichier, structures altérées"),  # the NSR03 descriptor
        ],
    )
    def test_a_corrupted_image_is_caught_by_the_verification(
        self,
        disc_folder: Path,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        where: str,
        named: str,
    ) -> None:
        def corrupting_write(image: Path, extents: Any, digests: ImageDigests) -> Any:
            written = write_manifest(image, extents, digests)
            sector = extents["/BDMV/STREAM/00001.m2ts"][0] if where == "file" else 17
            with image.open("r+b") as stream:  # image altered after the manifest is computed
                stream.seek(sector * SECTOR + 8)
                stream.write(b"\xff" * 64)
            return written

        monkeypatch.setattr(iso_module, "write_manifest", corrupting_write)
        with pytest.raises(BackendError, match="ne la gravez pas") as caught:
            UdfkitBackend(date=FIXED_DATE).build(disc_folder, "TEST_DISC", tmp_path / "out.iso")
        assert f"(fichiers différents : {named})" in str(caught.value)

    def test_an_image_that_cannot_be_read_back_is_reported(
        self, disc_folder: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def unreadable(image: Path, *args: Any, **kwargs: Any) -> ImageDigests:
            raise PermissionError(13, "Permission denied", str(image))

        monkeypatch.setattr(iso_module, "hash_image", unreadable)
        with pytest.raises(BackendError, match=r"Relecture de .*out\.iso.* impossible"):
            UdfkitBackend(date=FIXED_DATE).build(disc_folder, "TEST_DISC", tmp_path / "out.iso")

    def test_an_existing_image_is_never_overwritten_silently(
        self, disc_folder: Path, tmp_path: Path
    ) -> None:
        iso = tmp_path / "out.iso"
        iso.write_bytes(b"precieux")
        with pytest.raises(BackendError, match="existe déjà"):
            UdfkitBackend().build(disc_folder, "TEST_DISC", iso)
        assert iso.read_bytes() == b"precieux"
        UdfkitBackend(overwrite=True, date=FIXED_DATE).build(disc_folder, "TEST_DISC", iso)
        assert iso.stat().st_size > 1_000_000

    def test_a_folder_without_bdmv_is_refused(self, tmp_path: Path) -> None:
        (tmp_path / "vide").mkdir()
        with pytest.raises(BackendError, match="pas de dossier BDMV"):
            UdfkitBackend().build(tmp_path / "vide", "TEST_DISC", tmp_path / "out.iso")

    def test_an_invalid_label_is_reported_by_the_library(
        self, disc_folder: Path, tmp_path: Path
    ) -> None:
        with pytest.raises(BackendError, match="invalid volume label"):
            UdfkitBackend().build(disc_folder, "mon disque", tmp_path / "out.iso")
        assert not (tmp_path / "out.iso").exists()


class TestDigestsAndManifest:
    """What ``udfkit.manifest`` would compute and write, from a single read with progress."""

    def test_digests_of_the_image_and_of_each_file(self, disc_folder: Path, tmp_path: Path) -> None:
        bluray = importlib.import_module("udfkit.bluray")
        image = tmp_path / "out.iso"
        stats = bluray.write_image(str(disc_folder), str(image), "TEST_DISC", date=FIXED_DATE)
        digests = hash_image(image, stats["extents"])
        data = image.read_bytes()
        assert digests.size == len(data) and digests.sha256 == hashlib.sha256(data).hexdigest()
        assert digests.files["/BDMV/STREAM/00001.m2ts"] == hashlib.sha256(CLIP).hexdigest()
        sector, size = stats["extents"]["/BDMV/index.bdmv"]
        index = data[sector * SECTOR : sector * SECTOR + size]
        assert index.startswith(b"INDX0200") and len(index) == 156
        assert digests.files["/BDMV/index.bdmv"] == hashlib.sha256(index).hexdigest()

    def test_the_manifest_is_udfkits_byte_for_byte(self, disc_folder: Path, tmp_path: Path) -> None:
        bluray = importlib.import_module("udfkit.bluray")
        manifest = importlib.import_module("udfkit.manifest")
        image = tmp_path / "out.iso"
        stats = bluray.write_image(str(disc_folder), str(image), "TEST_DISC", date=FIXED_DATE)
        ours = write_manifest(image, stats["extents"], hash_image(image, stats["extents"]))
        written = [path.read_bytes() for path in ours]
        theirs = manifest.write_manifest(str(image), stats["extents"])  # same two paths
        assert [Path(path) for path in theirs] == list(ours)
        assert [Path(path).read_bytes() for path in theirs] == written

    def test_udfkit_verify_reads_what_bdstyler_wrote(
        self, disc_folder: Path, tmp_path: Path
    ) -> None:
        iso = tmp_path / "out.iso"
        UdfkitBackend(date=FIXED_DATE).build(disc_folder, "TEST_DISC", iso)
        outcome = importlib.import_module("udfkit.manifest").verify(str(iso))
        assert outcome["ok"] and outcome["files"] == 3 and outcome["sha256_file"] is True

    def test_progress_a_thousand_times_at_most_and_a_stop_after_any_block(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        image = tmp_path / "image.bin"
        image.write_bytes(bytes(1 << 16))
        monkeypatch.setattr(iso_module, "_BLOCK", 16)  # 4,096 blocks
        shares: list[float] = []
        hash_image(image, {}, progress=shares.append)
        assert shares == sorted(set(shares)) and shares[-1] == 1.0 and len(shares) == 1000

        blocks: list[int] = []

        def check() -> None:
            blocks.append(1)
            if len(blocks) == 2:
                raise OperationCancelled

        with pytest.raises(OperationCancelled):
            hash_image(image, {}, check=check)
        assert len(blocks) == 2


class TestTaskIntegration:
    def test_progress_is_monotonic_and_ends_at_one(self, disc_folder: Path, tmp_path: Path) -> None:
        seen: list[tuple[str, float]] = []
        UdfkitBackend(date=FIXED_DATE).build(
            disc_folder,
            "TEST_DISC",
            tmp_path / "out.iso",
            progress=lambda message, fraction: seen.append((message, fraction)),
        )
        fractions = [fraction for _, fraction in seen]
        assert fractions == sorted(fractions) and fractions[0] == 0.0 and fractions[-1] == 1.0
        hashing = [fraction for message, fraction in seen if message == HASHING]
        checking = [fraction for message, fraction in seen if message == CHECKING]
        # each read of the image moves the bar, block after block (no more frozen bar)
        assert hashing[0] == 0.6 and hashing[-1] == pytest.approx(0.8) and len(hashing) > 2
        assert checking[0] == 0.8 and checking[-1] == pytest.approx(1.0) and len(checking) > 2

    def test_without_verification_the_digests_take_the_end_of_the_bar(
        self, disc_folder: Path, tmp_path: Path
    ) -> None:
        seen: list[tuple[str, float]] = []
        UdfkitBackend(date=FIXED_DATE, verify=False).build(
            disc_folder,
            "TEST_DISC",
            tmp_path / "out.iso",
            progress=lambda message, fraction: seen.append((message, fraction)),
        )
        hashing = [fraction for message, fraction in seen if message == HASHING]
        assert hashing[0] == 0.6 and hashing[-1] == pytest.approx(1.0)
        assert all(message != CHECKING for message, _ in seen)

    def test_cancel_before_start_writes_nothing(self, disc_folder: Path, tmp_path: Path) -> None:
        with pytest.raises(OperationCancelled):
            UdfkitBackend().build(
                disc_folder, "TEST_DISC", tmp_path / "out.iso", cancel=lambda: True
            )
        assert not (tmp_path / "out.iso").exists()

    def test_cancel_during_the_write_removes_the_partial_image(
        self, disc_folder: Path, tmp_path: Path
    ) -> None:
        calls: list[int] = []

        def cancel() -> bool:
            calls.append(1)
            return len(calls) > 3  # after a few blocks written

        with pytest.raises(OperationCancelled):
            UdfkitBackend().build(disc_folder, "TEST_DISC", tmp_path / "out.iso", cancel=cancel)
        assert not (tmp_path / "out.iso").exists()  # udfkit deletes the partial image

    @pytest.mark.parametrize("step", [HASHING, CHECKING])
    def test_cancel_while_reading_the_image_back_leaves_nothing(
        self, disc_folder: Path, tmp_path: Path, step: str
    ) -> None:
        seen: list[str] = []
        with pytest.raises(OperationCancelled):
            UdfkitBackend(date=FIXED_DATE).build(
                disc_folder,
                "TEST_DISC",
                tmp_path / "out.iso",
                progress=lambda message, fraction: seen.append(message),
                cancel=lambda: step in seen,  # from the first block of that read
            )
        assert step in seen
        assert [path.name for path in tmp_path.iterdir()] == ["disc"]  # no image, no manifest
