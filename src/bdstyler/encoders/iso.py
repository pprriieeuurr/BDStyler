"""Making the ISO image of a disc: ``IsoBackend`` interface and ``udfkit`` implementation.

A BD-ROM requires UDF 2.50 *with a metadata partition*; few free tools can write it from a
folder (docs/BLURAY_MENUS.md §3 and §7). ``udfkit`` (Apache-2.0, pure Python, no dependency)
does it; the spike (docs/SPIKE_BDMVKIT.md) checked its structures with an independent parser,
its reading by libbluray and by Windows, files larger than 4 GiB and a constant memory
(≈ 21 MiB). The conformance of each backend is declared (:class:`IsoConformance`) so that the
interface can warn when falling back on a tool that does not produce real UDF 2.50.

The library is imported on demand: the rest of the application runs without it.
"""

from __future__ import annotations

import importlib
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from pathlib import Path
from typing import Any, Protocol, runtime_checkable

from bdstyler.i18n import join_list, tr
from bdstyler.tasks import (
    BackendError,
    BackendUnavailableError,
    CancelCheck,
    ProgressCallback,
    TaskContext,
)

__all__ = ["IsoBackend", "IsoConformance", "IsoResult", "UdfkitBackend"]


class IsoConformance(StrEnum):
    """What the backend guarantees about the disc format."""

    BD_ROM = "bd-rom"  # UDF 2.50 with a metadata partition
    PARTIAL = "partial"  # readable by many players, not compliant in every respect
    NON_COMPLIANT = "non-compliant"  # e.g. "bridge" UDF 1.02: to be reported to the user


@dataclass(frozen=True, slots=True)
class IsoResult:
    path: Path
    size_bytes: int
    sectors: int  # 2,048-byte sectors
    files: int
    directories: int
    sha256: str  # checksum of the whole image (also written to ``<image>.sha256``)
    verified: bool  # the image was read back and compared with its manifest


@runtime_checkable
class IsoBackend(Protocol):
    """Writes an ISO image from a disc folder (containing ``BDMV/``)."""

    name: str
    conformance: IsoConformance

    def missing_requirements(self) -> list[str]:
        """Items to install for the backend to work (empty list = ready)."""
        ...

    def build(
        self,
        folder: Path,
        label: str,
        out_iso: Path,
        *,
        progress: ProgressCallback | None = None,
        cancel: CancelCheck | None = None,
    ) -> IsoResult:
        """Writes ``out_iso``; ``label``: volume name (A–Z, 0–9, ``_``, 32 characters at most)."""
        ...


class UdfkitBackend:
    """UDF 2.50 + metadata image with ``udfkit``, its SHA-256 manifest and a read-back.

    ``date`` sets the timestamp of the image (the current time by default): with the same date,
    the same input gives the same image, byte for byte. ``verify`` reads the image back after
    writing and compares it with its manifest (one extra read pass); ``overwrite`` allows
    replacing an existing image.
    """

    name = "udfkit"
    conformance = IsoConformance.BD_ROM

    def __init__(
        self, *, date: datetime | None = None, verify: bool = True, overwrite: bool = False
    ) -> None:
        self._date = date
        self._verify = verify
        self._overwrite = overwrite

    def missing_requirements(self) -> list[str]:
        try:
            importlib.import_module("udfkit")
        except ImportError:
            return [tr('la bibliothèque Python « udfkit » (pip install "bdstyler[udfkit]")')]
        return []

    def build(
        self,
        folder: Path,
        label: str,
        out_iso: Path,
        *,
        progress: ProgressCallback | None = None,
        cancel: CancelCheck | None = None,
    ) -> IsoResult:
        missing = self.missing_requirements()
        if missing:
            raise BackendUnavailableError(
                tr("Éléments manquants : {items}").format(items=join_list(missing))
            )
        if not (folder / "BDMV").is_dir():
            raise BackendError(
                tr("« {folder} » ne contient pas de dossier BDMV.").format(folder=folder)
            )
        if out_iso.exists() and not self._overwrite:
            raise BackendError(tr("L'image « {out_iso} » existe déjà.").format(out_iso=out_iso))
        bluray: Any = importlib.import_module("udfkit.bluray")
        manifest: Any = importlib.import_module("udfkit.manifest")
        udf_error: type[Exception] = importlib.import_module("udfkit.errors").UdfError

        context = TaskContext(progress, cancel)
        context.report(tr("Écriture de l'image ISO"), 0.0)
        try:
            stats = bluray.write_image(
                str(folder),
                str(out_iso),
                label,
                date=self._date,
                on_progress=context.window(0.0, 0.6, tr("Écriture de l'image ISO")),
            )
            context.report(tr("Calcul des empreintes SHA-256"), 0.6)
            sum_path, _ = manifest.write_manifest(stats["path"], stats["extents"])
            if self._verify:
                context.report(tr("Relecture et vérification de l'image"), 0.8)
                outcome = manifest.verify(stats["path"])
                if not outcome["ok"]:
                    differing = outcome["bad_files"] or tr("aucun fichier, structures altérées")
                    raise BackendError(
                        tr(
                            "L'image écrite ne correspond pas à son manifeste : ne la gravez pas "
                            "(fichiers différents : {differing})."
                        ).format(differing=differing)
                    )
        except udf_error as exc:
            hint = getattr(exc, "hint", None)
            message = tr("udfkit : {error}").format(error=exc)
            if hint:
                message = tr("{message} ({hint})").format(message=message, hint=hint)
            raise BackendError(message) from exc
        context.report(tr("Image ISO terminée"), 1.0)
        digest = Path(sum_path).read_text(encoding="utf-8").split()[0]
        return IsoResult(
            path=out_iso,
            size_bytes=stats["bytes"],
            sectors=stats["sectors"],
            files=stats["files"],
            directories=stats["directories"],
            sha256=digest,
            verified=self._verify,
        )
