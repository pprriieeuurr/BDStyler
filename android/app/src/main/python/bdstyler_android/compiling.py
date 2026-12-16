"""A disc compiled on the device, then checked: what the sample disc and a disc of the user's
videos share.

The disc is compiled as the desktop application compiles it (``core.pipeline``: the menus and the
subtitles drawn without Qt, the real encoding unless a draft is asked, the ISO image read back),
then the judges of ``bdstyler.diagnostics`` check the disc folder against the plan.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from bdstyler.bdmv.plan import without_forced_copy_box
from bdstyler.core.pipeline import (
    CompileSettings,
    Outcome,
    PipelineError,
    default_iso_backend,
    default_writer,
    execute,
    prepare,
)
from bdstyler.diagnostics import bdparse, semantics
from bdstyler.diagnostics.expectations import expectations_from_plan
from bdstyler.models import Project
from bdstyler.tasks import CancelCheck
from bdstyler_android.rendering import installed_fonts, render_menu_assets, render_screen

#: How the work goes: its phase, what the core says of it ("" when nothing), and the share of the
#: whole work that is done, from 0 to 1.
Report = Callable[[str, str, float], None]


def new_result() -> dict[str, Any]:
    """What a compilation answers, before it has done anything (see :func:`compile_and_check`)."""
    return {
        "ok": False, "outcome": Outcome.FAILED.value, "message": "", "seconds": {},
        "iso_bytes": None, "iso_verified": None, "checks": 0, "failures": [], "warnings": [],
    }  # fmt: skip


def compile_and_check(
    project: Project,
    disc_dir: Path,
    iso_path: Path,
    report: Report,
    *,
    start: float = 0.0,
    checking: float = 0.95,
    draft: bool = False,
    cancel: CancelCheck | None = None,
    result: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Compiles ``project`` into ``disc_dir`` and its image ``iso_path`` (phase "compile", from
    ``start`` to ``checking`` of the whole work), then checks the disc (phase "check", up to 1).

    Answers, in ``result`` if given (:func:`new_result`): ``ok`` (the disc and its image are
    right), ``outcome`` and ``message`` of the compilation (``message`` in the language of the
    interface), the ``seconds`` of each phase done, ``iso_bytes`` and ``iso_verified``, the number
    of ``checks`` of the judges and the text of each one that failed (``failures``), and the
    ``warnings`` of the compilation. ``cancel`` is asked regularly whether to stop: the outcome is
    then "cancelled", and nothing remains of the disc or of its image.
    """
    result = new_result() if result is None else result
    seconds: dict[str, float] = result["seconds"]
    began = time.monotonic()
    report("compile", "", start)
    try:
        with without_forced_copy_box():
            job = prepare(
                project,
                CompileSettings(disc_dir, iso_path, draft=draft),
                render_assets=render_menu_assets,
                writer=default_writer(),
                iso_backend=default_iso_backend(),
                render_subtitles=render_screen,
                fonts=installed_fonts,
            )
    except PipelineError as exc:
        seconds["compile"] = time.monotonic() - began
        result["message"] = str(exc)
        return result
    share = checking - start
    with without_forced_copy_box():
        compiled = execute(
            job,
            progress=lambda message, part: report("compile", message, start + share * part),
            cancel=cancel,
        )
    seconds["compile"] = time.monotonic() - began
    result.update(
        outcome=compiled.outcome.value, message=compiled.message, warnings=list(compiled.warnings)
    )
    if compiled.iso is not None:
        result.update(iso_bytes=compiled.iso.size_bytes, iso_verified=compiled.iso.verified)
    if compiled.outcome is not Outcome.SUCCEEDED:
        return result

    began = time.monotonic()
    report("check", "", checking)
    checks = semantics.check_disc(expectations_from_plan(job.plan), bdparse.read_disc(disc_dir))
    seconds["check"] = time.monotonic() - began
    failures = semantics.failures(checks)
    result.update(checks=len(checks), failures=failures)
    result["ok"] = bool(checks) and not failures and result["iso_verified"] is True
    report("check", "", 1.0)
    return result
