"""Fabrication de l'image ISO d'un disque : interface ``IsoBackend`` et implémentation ``udfkit``.

Un BD-ROM exige de l'UDF 2.50 *avec partition de métadonnées* ; peu d'outils libres savent
l'écrire depuis un dossier (docs/BLURAY_MENUS.md §3 et §7). ``udfkit`` (Apache-2.0, Python pur,
sans dépendance) le fait ; le spike (docs/SPIKE_BDMVKIT.md) a vérifié ses structures par un
analyseur indépendant, sa relecture par libbluray et par Windows, les fichiers de plus de 4 Gio
et une mémoire constante (≈ 21 Mio). La conformité de chaque backend est déclarée
(:class:`IsoConformance`) pour que l'interface puisse avertir quand on se rabat sur un outil
qui ne produit pas du vrai UDF 2.50.

La bibliothèque est importée à la demande : le reste de l'application tourne sans.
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
    """Ce que le backend garantit quant au format du disque."""

    BD_ROM = "bd-rom"  # UDF 2.50 avec partition de métadonnées
    PARTIAL = "partial"  # lisible par beaucoup de lecteurs, pas conforme en tout point
    NON_COMPLIANT = "non-compliant"  # p. ex. UDF 1.02 en « pont » : à signaler à l'utilisateur


@dataclass(frozen=True, slots=True)
class IsoResult:
    path: Path
    size_bytes: int
    sectors: int  # secteurs de 2 048 octets
    files: int
    directories: int
    sha256: str  # empreinte de l'image entière (aussi écrite dans ``<image>.sha256``)
    verified: bool  # l'image a été relue et comparée à son manifeste


@runtime_checkable
class IsoBackend(Protocol):
    """Écrit une image ISO à partir d'un dossier de disque (contenant ``BDMV/``)."""

    name: str
    conformance: IsoConformance

    def missing_requirements(self) -> list[str]:
        """Éléments à installer pour que le backend fonctionne (liste vide = prêt)."""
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
        """Écrit ``out_iso`` ; ``label`` : nom de volume (A–Z, 0–9, ``_``, 32 signes au plus)."""
        ...


class UdfkitBackend:
    """Image UDF 2.50 + métadonnées avec ``udfkit``, son manifeste SHA-256 et une relecture.

    ``date`` fixe l'horodatage de l'image (par défaut l'heure courante) : avec la même date, la
    même entrée donne la même image, octet pour octet. ``verify`` relit l'image après écriture et
    la compare à son manifeste (une passe de lecture supplémentaire) ; ``overwrite`` autorise le
    remplacement d'une image existante.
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
