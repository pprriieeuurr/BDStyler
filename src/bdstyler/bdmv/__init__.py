"""Du projet au dossier BDMV : plan de disque, écrivains, correction des ATS.

Ce sous-paquet isole tout ce qui touche au *format disque* derrière une interface
:class:`~bdstyler.bdmv.backend.BdmvWriter`, pour pouvoir brancher soit une implémentation
native, soit une bibliothèque existante (``bdmvkit``) sans toucher au reste de l'application.
Voir ``docs/BLURAY_MENUS.md`` (analyse) et ``docs/SPIKE_BDMVKIT.md`` (disque produit et relu).

Aucun module d'ici n'importe Qt (la rasterisation vit dans ``gui/menu_raster.py``) ni, au
chargement, une bibliothèque de disque : ``bdmvkit`` n'est importé qu'à l'écriture.

Modules écrits :

* ``plan``           — :class:`DiscPlan` et :func:`compile_project` (projet → plan numéroté).
* ``backend``        — interface ``BdmvWriter``, ``WriteOptions``, ``WriteResult``.
* ``bdmvkit_writer`` — ``BdmvkitWriter`` : adaptateur de la bibliothèque facultative ``bdmvkit``
  (encode lui-même les films, avec progression et annulation : voir le module).
* ``ats``            — réécriture des horodatages d'arrivée (ATS) d'un clip ``.m2ts``.

Modules prévus (écrivain natif, si l'audit ou les tests l'exigent) :

* ``hdmv`` · ``index`` · ``movie_object`` · ``playlist`` · ``clipinfo`` · ``igs`` · ``m2ts``.
"""

from __future__ import annotations

from .backend import BdmvWriter, WriteOptions, WriteResult
from .plan import (
    STOP,
    DiscPlan,
    PlanError,
    compile_project,
    normalize_volume_label,
    plan_from_json,
    plan_to_json,
)

__all__ = [
    "STOP",
    "BdmvWriter",
    "DiscPlan",
    "PlanError",
    "WriteOptions",
    "WriteResult",
    "compile_project",
    "normalize_volume_label",
    "plan_from_json",
    "plan_to_json",
]
