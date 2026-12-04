"""From project to BDMV folder: disc plan, writers, ATS correction.

This subpackage isolates everything related to the *disc format* behind a
:class:`~bdstyler.bdmv.backend.BdmvWriter` interface, so that either a native implementation or
an existing library (``bdmvkit``) can be plugged in without touching the rest of the application.
See ``docs/BLURAY_MENUS.md`` (analysis) and ``docs/SPIKE_BDMVKIT.md`` (disc made and read back).

No module here imports Qt (rasterization lives in ``gui/menu_raster.py``) nor, at import time,
a disc library: ``bdmvkit`` is only imported when writing.

Written modules:

* ``plan``           — :class:`DiscPlan` and :func:`compile_project` (project → numbered plan).
* ``backend``        — ``BdmvWriter`` interface, ``WriteOptions``, ``WriteResult``.
* ``bdmvkit_writer`` — ``BdmvkitWriter``: adapter for the optional ``bdmvkit`` library
  (encodes the movies itself, with progress and cancellation: see the module).
* ``ats``            — rewriting of the arrival time stamps (ATS) of a ``.m2ts`` clip.
* ``menu_palette``   — the palette shared by the buttons of a menu (255 colors, flat areas
  exact), chosen before the writer would drop bits of every channel.

Planned modules (native writer, if the audit or the tests require it):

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
