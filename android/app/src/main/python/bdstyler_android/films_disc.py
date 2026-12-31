"""A disc made from videos of the device: a template of the core, its slots filled with them.

What the desktop application does when a template is chosen at its start, videos are added and
the empty slots are removed (``gui/operations.py``), done here on the model alone, in two steps:

1. :func:`plan_disc` analyzes the videos (ffprobe), fills the slots of the template with them in
   the order of their names, removes the slots left empty and the buttons that led to them, then
   the buttons that ask a video for a chapter that it does not have, chooses the frame rate of the
   disc, and saves the project in a working folder. It answers what the disc will hold, what
   prevents it or degrades it, and the texts of its menus;
2. :func:`compile_disc` gives the project its name and the texts the user wrote, compiles the
   disc and its ISO image, and checks them (:mod:`.compiling`). Only the image is kept.

The menus keep the layout of the template, and every text and every label of a button can be
changed; the editor of the application (:mod:`.editor`) changes everything else, then
:func:`compile_project` compiles what it saved.
"""

from __future__ import annotations

import re
import shutil
import time
import unicodedata
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from bdstyler.bdmv.plan import DiscPlan, without_forced_copy_box
from bdstyler.bdmv.slideshow_clip import work_bytes
from bdstyler.core import media_import
from bdstyler.core.media_import import disc_frame_rate
from bdstyler.core.pipeline import assess, default_iso_backend, default_writer
from bdstyler.core.project_io import load_project, save_project
from bdstyler.core.quick_disc import (
    fill_slots,
    menu_texts,
    remove_empty_slots,
    remove_missing_chapters,
    set_texts,
)
from bdstyler.core.slots import empty_slots, natural_order
from bdstyler.core.templates import build_template, get_template, templates
from bdstyler.files import remove_tree
from bdstyler.models import Project, Title
from bdstyler.tasks import CancelCheck
from bdstyler_android.compiling import Report, compile_and_check, new_result
from bdstyler_android.rendering import installed_fonts

__all__ = [
    "DISC_FOLDER",
    "IMAGE_MARGIN",
    "PROJECT_FILE",
    "build_project",
    "compile_disc",
    "compile_project",
    "disc_frame_rate",
    "iso_name",
    "menu_texts",
    "plan_disc",
    "remove_empty_slots",
    "remove_missing_chapters",
    "room",
    "set_texts",
    "template_choices",
]

#: The project between the two steps, in the working folder.
PROJECT_FILE = "project.bdstyler"
#: The disc folder, in the working folder: removed once the image is written and checked.
DISC_FOLDER = "DISC"
#: What an image takes beyond the disc it holds, as the core counts it (``check_space``).
IMAGE_MARGIN = 1_000_000


def template_choices() -> list[dict[str, Any]]:
    """The templates that take videos, in the order of the core: ``key``, ``name`` and
    ``description`` (in the language of the interface), and the number of videos it takes
    (``slots``).
    """
    choices = []
    for template in templates():
        slots = len(empty_slots(template.build()))
        if slots:
            choices.append(
                {
                    "key": template.key,
                    "name": template.name,
                    "description": template.description,
                    "slots": slots,
                }
            )
    return choices


def plan_disc(
    videos: Sequence[Path], template: str, folder: Path, report: Report | None = None
) -> dict[str, Any]:
    """Analyzes ``videos``, makes the project of the disc with ``template`` and saves it in
    ``folder``, emptied first. ``report`` hears each video analyzed (phase "analyze").

    Answers the ``name`` proposed for the disc (that of the template), its ``frame_rate``, its
    ``titles`` (``name``, ``file``, ``duration_ms``, and the ``symbol`` and ``status`` of the
    desktop application: ✓ compliant, ↻ to convert, ✗ unusable), the ``texts`` of its menus
    (``id``, ``menu``, ``kind``: "text" or "button", ``text``), the ``errors`` that prevent the
    disc, the ``warnings`` (what will be degraded), the most room it may take (``size_bound``, in
    bytes; ``None``: unknown) and the ``room`` of the phone (:func:`room`). Raises ``ValueError``
    for more videos than the template takes, or none.
    """
    tell = report or _silent
    remove_tree(folder)
    folder.mkdir(parents=True)
    ordered = natural_order(list(videos))  # "Episode 2" before "Episode 10", as on the desktop
    analyses = []
    for number, video in enumerate(ordered):
        tell("analyze", video.name, number / len(ordered))
        analyses.append(media_import.analyze(video))
    project = build_project(template, analyses)
    save_project(project, folder / PROJECT_FILE)
    tell("analyze", "", 1.0)
    with without_forced_copy_box():
        assessment = assess(
            project,
            writer=default_writer(),
            iso_backend=default_iso_backend(),
            fonts=installed_fonts,
        )
    return {
        "name": get_template(template).name,
        "frame_rate": project.disc.frame_rate.label,
        "titles": [_title(title) for title in project.titles],
        "texts": menu_texts(project),
        "errors": [*assessment.errors, *assessment.iso_errors],
        "warnings": list(assessment.warnings),
        "size_bound": assessment.size_bound,
        "room": room(folder, assessment.size_bound),
    }


def room(
    folder: Path, size_bound: int | None, plan: DiscPlan | None = None
) -> dict[str, int] | None:
    """The ``free`` bytes where ``folder`` is, and the most that a compilation may ``need`` there:
    the disc folder and its image side by side, until the folder is removed, and the videos made
    of the slideshows of ``plan``. ``None``: unknown.

    The image goes elsewhere (``Download``), but on the same storage of the phone, even where
    Android gives them two device numbers (its folder of the application mounted apart): the
    check of the core (``pipeline.check_space``) would then count them apart, and miss a disc
    whose image no longer fits after hours of encoding.
    """
    if size_bound is None:
        return None
    try:
        free = shutil.disk_usage(folder).free
    except OSError:
        return None
    made = 0 if plan is None else work_bytes(plan)
    return {"free": free, "needed": 2 * size_bound + IMAGE_MARGIN + made}


def build_project(template: str, analyses: Sequence[media_import.Analysis]) -> Project:
    """The project of ``template`` whose slots play the analyzed videos, in this order, as
    :func:`bdstyler.core.quick_disc.fill_slots` makes it.
    """
    project = build_template(template)
    slots = empty_slots(project)
    if not analyses or len(analyses) > len(slots):
        raise ValueError(f"{template}: {len(slots)} videos at most, not {len(analyses)}")
    fill_slots(project, analyses)
    return project


def compile_disc(
    folder: Path,
    name: str,
    texts: Mapping[str, str],
    output_dir: Path,
    report: Report | None = None,
    *,
    draft: bool = False,
    cancel: CancelCheck | None = None,
) -> dict[str, Any]:
    """Compiles the project that :func:`plan_disc` saved in ``folder``, named ``name``, with
    ``texts`` (by element), into an ISO image in ``output_dir``; then checks the disc.

    Answers what :func:`.compiling.compile_and_check` answers, and the ``iso_path`` of the image
    (``None`` if there is none). The disc folder is removed in every case: the image holds it.
    """
    project = load_project(folder / PROJECT_FILE)
    project.name = name
    project.disc.volume_label = name  # made of A–Z, 0–9 and "_" by the plan
    set_texts(project, texts)
    return _compile(project, folder, output_dir, report, draft=draft, cancel=cancel)


def compile_project(
    folder: Path,
    output_dir: Path,
    report: Report | None = None,
    *,
    draft: bool = False,
    cancel: CancelCheck | None = None,
) -> dict[str, Any]:
    """Compiles the project that the editor wrote in ``folder`` (``Editor.write_copy``), as
    :func:`compile_disc` does a disc of videos.
    """
    project = load_project(folder / PROJECT_FILE)
    return _compile(project, folder, output_dir, report, draft=draft, cancel=cancel)


def _compile(
    project: Project,
    folder: Path,
    output_dir: Path,
    report: Report | None,
    *,
    draft: bool,
    cancel: CancelCheck | None,
) -> dict[str, Any]:
    tell = report or _silent
    result = new_result()
    output_dir.mkdir(parents=True, exist_ok=True)
    iso = output_dir / iso_name(project.name)
    disc_dir = folder / DISC_FOLDER
    remove_tree(disc_dir)
    try:
        compile_and_check(project, disc_dir, iso, tell, draft=draft, cancel=cancel, result=result)
    finally:
        remove_tree(disc_dir)
    result["iso_path"] = str(iso) if iso.is_file() else None
    return result


def iso_name(name: str, when: float | None = None) -> str:
    """Name of the image of the disc ``name`` made at ``when`` (now by default): the name, without
    what file systems refuse, then the date and the time, so that it never takes the place of an
    image already there, even one that this application no longer sees (one made before it was
    installed again).
    """
    text = re.sub(r'[\x00-\x1f\x7f/\\:*?"<>|]+', " ", unicodedata.normalize("NFC", name))
    text = " ".join(text.split()).strip(" .") or "BDStyler"
    stamp = time.strftime("%Y-%m-%d %H.%M.%S", time.localtime(when))
    return f"{text[:80]} {stamp}.iso"


def _title(title: Title) -> dict[str, Any]:
    symbol, status = media_import.title_status(title)
    return {
        "name": title.name,
        "file": title.source_path.name if title.source_path is not None else "",
        "duration_ms": title.media.duration_ms if title.media is not None else 0,
        "symbol": symbol,
        "status": status,
    }


def _silent(phase: str, message: str, done: float) -> None:
    pass
