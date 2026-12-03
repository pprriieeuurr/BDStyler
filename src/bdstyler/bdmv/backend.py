"""Interface commune des écrivains de dossier BDMV.

``BdmvWriter`` est la seule chose que le reste de l'application connaît du format disque : un
écrivain reçoit un :class:`~bdstyler.bdmv.plan.DiscPlan` et le dossier des images rasterisées,
et produit un dossier ``BDMV/`` prêt pour l'image ISO. L'implémentation actuelle s'appuie sur
``bdmvkit`` (:mod:`bdstyler.bdmv.bdmvkit_writer`) ; un écrivain natif pourra la remplacer sans que
l'application change (docs/BLURAY_MENUS.md §6, option D).

Contrat :

* ``missing_requirements`` dit ce qui manque (bibliothèque, programme) *sans rien lancer* ;
* ``unsupported`` liste ce que ce backend ne sait pas écrire dans ce plan (cadence, taille…) ;
* ``write`` refuse un dossier de sortie non vide, signale la progression, s'arrête à la demande
  (:class:`~bdstyler.tasks.OperationCancelled`) et lève :class:`~bdstyler.tasks.ToolError`
  (ou une sous-classe) pour tout échec attendu.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol, runtime_checkable

from bdstyler.bdmv.plan import DiscPlan
from bdstyler.tasks import CancelCheck, ProgressCallback

__all__ = ["BdmvWriter", "WriteOptions", "WriteResult"]


@dataclass(frozen=True, slots=True, kw_only=True)
class WriteOptions:
    """Réglages d'une écriture (aucun n'est nécessaire en usage normal)."""

    #: Encodage rapide (x264 « ultrafast ») : vidéo en profil Baseline, **non conforme Blu-ray**.
    #: Réservé aux essais et aux tests ; le résultat porte un avertissement.
    draft: bool = False
    #: Dossier de travail des clips encodés. Par défaut : un dossier caché créé *dans* la sortie
    #: (même volume, donc déplacement instantané vers ``BDMV/STREAM``) et supprimé à la fin.
    work_dir: Path | None = None
    #: Ne pas supprimer le dossier de travail créé par défaut (diagnostic).
    keep_work_dir: bool = False


@dataclass(frozen=True, slots=True)
class WriteResult:
    disc_dir: Path  # racine du disque : contient ``BDMV/`` et ``CERTIFICATE/``
    clips: tuple[Path, ...]  # fichiers ``BDMV/STREAM/*.m2ts``
    #: Avertissements propres à l'écrivain (voir aussi ``DiscPlan.warnings``).
    warnings: tuple[str, ...] = ()


@runtime_checkable
class BdmvWriter(Protocol):
    """Écrit un dossier BDMV à partir d'un plan."""

    name: str

    def missing_requirements(self) -> list[str]:
        """Éléments à installer pour que l'écrivain fonctionne (liste vide = prêt)."""
        ...

    def unsupported(self, plan: DiscPlan) -> list[str]:
        """Ce que ce backend ne sait pas écrire dans ``plan`` (liste vide = tout est géré)."""
        ...

    def write(
        self,
        plan: DiscPlan,
        assets_dir: Path,
        out_dir: Path,
        *,
        options: WriteOptions | None = None,
        progress: ProgressCallback | None = None,
        cancel: CancelCheck | None = None,
    ) -> WriteResult:
        """Écrit le disque dans ``out_dir`` (vide ou absent) ; images lues dans ``assets_dir``."""
        ...
