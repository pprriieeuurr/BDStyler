"""Image ISO : interface et implémentation ``udfkit`` (bibliothèque réelle, pur Python, rapide)."""

from __future__ import annotations

import hashlib
import importlib
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from bdstyler.encoders.iso import IsoBackend, IsoConformance, UdfkitBackend
from bdstyler.tasks import BackendError, BackendUnavailableError, OperationCancelled

pytest.importorskip("udfkit")

SECTOR = 2048
FIXED_DATE = datetime(2026, 12, 2, 12, 0, 0, tzinfo=UTC)


@pytest.fixture
def disc_folder(tmp_path: Path) -> Path:
    """Un faux disque : de vrais noms de fichiers, un contenu quelconque (≈ 3 Mio)."""
    root = tmp_path / "disc"
    (root / "BDMV" / "STREAM").mkdir(parents=True)
    (root / "BDMV" / "PLAYLIST").mkdir()
    (root / "CERTIFICATE" / "BACKUP").mkdir(parents=True)
    (root / "BDMV" / "index.bdmv").write_bytes(b"INDX0200" + bytes(148))
    (root / "BDMV" / "PLAYLIST" / "00001.mpls").write_bytes(b"MPLS0200" + bytes(206))
    (root / "BDMV" / "STREAM" / "00001.m2ts").write_bytes(bytes(range(256)) * (12 * 1024))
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
        )  # racine, BDMV, STREAM, PLAYLIST, CERTIFICATE, BACKUP
        # séquence de reconnaissance de volume : BEA01, NSR03 (UDF ≥ 2.00), TEA01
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

    def test_a_corrupted_image_is_caught_by_the_verification(
        self, disc_folder: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        manifest = importlib.import_module("udfkit.manifest")
        real_write = manifest.write_manifest

        def corrupting_write(image: str, extents: Any) -> Any:
            written = real_write(image, extents)
            with open(image, "r+b") as stream:  # on altère l'image après calcul du manifeste
                stream.seek(300 * SECTOR)
                stream.write(b"\xff" * 64)
            return written

        monkeypatch.setattr(manifest, "write_manifest", corrupting_write)
        with pytest.raises(BackendError, match="ne la gravez pas"):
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
        assert any("vérification" in message for message, _ in seen)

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
            return len(calls) > 3  # après quelques blocs écrits

        with pytest.raises(OperationCancelled):
            UdfkitBackend().build(disc_folder, "TEST_DISC", tmp_path / "out.iso", cancel=cancel)
        assert not (tmp_path / "out.iso").exists()  # udfkit supprime l'image partielle
