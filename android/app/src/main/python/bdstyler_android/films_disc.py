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

from bdstyler.core import media_import
from bdstyler.core.navigation import auto_navigation
from bdstyler.core.pipeline import assess, default_iso_backend, default_writer
from bdstyler.core.project_io import load_project, save_project
from bdstyler.core.slots import empty_slots, natural_order, plan_slot_removal, video_fields
from bdstyler.core.templates import build_template, get_template, templates
from bdstyler.files import remove_tree
from bdstyler.models import (
    FPS_23_976,
    FPS_25,
    FPS_29_97,
    ActionKind,
    Button,
    FrameRate,
    Menu,
    Project,
    TextElement,
    Title,
)
from bdstyler.tasks import CancelCheck
from bdstyler_android.compiling import Report, compile_and_check, new_result

#: The project between the two steps, in the working folder.
PROJECT_FILE = "project.bdstyler"
#: The disc folder, in the working folder: removed once the image is written and checked.
DISC_FOLDER = "DISC"
#: The frame rates of a disc that BDStyler can write, in 1080 lines: progressive at 23.976,
#: interlaced at 25 and 29.97 images per second (``BdmvkitWriter.unsupported`` refuses the others,
#: 24 included, which a Blu-ray disc may have: a video at exactly 24 goes on a disc at 23.976).
#: Phones film at 30 or 60, and at 25 or 50 where the mains are at 50 Hz.
DISC_RATES = (FPS_23_976, FPS_25, FPS_29_97)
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
    assessment = assess(project, writer=default_writer(), iso_backend=default_iso_backend())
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


def room(folder: Path, size_bound: int | None) -> dict[str, int] | None:
    """The ``free`` bytes where ``folder`` is, and the most that a compilation may ``need`` there:
    the disc folder and its image side by side, until the folder is removed. ``None``: unknown.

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
    return {"free": free, "needed": 2 * size_bound + IMAGE_MARGIN}


def build_project(template: str, analyses: Sequence[media_import.Analysis]) -> Project:
    """The project of ``template`` whose slots play the analyzed videos, in this order; the slots
    left empty are removed, with the buttons that led to them, and so are the buttons that ask a
    video for a chapter that it does not have (:func:`remove_missing_chapters`).
    """
    project = build_template(template)
    slots = empty_slots(project)
    if not analyses or len(analyses) > len(slots):
        raise ValueError(f"{template}: {len(slots)} videos at most, not {len(analyses)}")
    for slot, analysis in zip(slots, analyses, strict=False):
        for name, value in video_fields(project, slot, analysis).items():
            setattr(slot, name, value)
    remove_empty_slots(project)
    remove_missing_chapters(project)
    project.disc.frame_rate = disc_frame_rate(analyses)
    return project


def remove_empty_slots(project: Project) -> None:
    """The titles without a video and the buttons that led to them are removed, as by "Remove
    the empty slots" of the desktop application (``gui.operations.remove_empty_slots``): what went
    on to a removed title goes on to what followed it, and the menus that lost buttons get their
    navigation computed again.
    """
    removal = plan_slot_removal(project)
    for menu_id, button_ids in removal.buttons.items():
        menu = _menu(project, menu_id)
        gone = set(button_ids)
        menu.elements = [element for element in menu.elements if element.id not in gone]
        if menu.default_button_id in gone:
            menu.default_button_id = None
    for menu_id, button_id in removal.thumbnails:
        button = _menu(project, menu_id).get_button(button_id)
        if button is not None:
            button.thumbnail_title_id = None
    for title_id, action in removal.end_actions.items():
        title = project.get_title(title_id)
        if title is not None:
            title.end_action = action
    if removal.first_play is not None:
        project.first_play = removal.first_play
    for title_id in removal.titles:
        project.remove_title(title_id)
    for menu_id in removal.buttons:
        _navigate_again(_menu(project, menu_id))


def remove_missing_chapters(project: Project) -> None:
    """The buttons that ask a video for a chapter that it does not have are removed, and the menus
    that lose some get their navigation computed again.

    A chapter menu of a template gets as many chapters as it has buttons, spread over a video
    without any (``core.slots.video_fields``), unless the video is too short for them (a second
    each at least); the chapters of a video that has some are kept, even fewer than the buttons.
    The desktop application then points at the buttons left over, for the user to remove them:
    a disc of videos is compiled without an editor, and would be refused.
    """
    chapters = {
        title.id: max(1, len(title.chapters))  # a title without chapters has its start
        for title in project.titles
        if title.source_path is not None
    }

    def asks_too_much(button: Button) -> bool:
        return any(
            action.kind is ActionKind.PLAY_CHAPTER
            and action.chapter_number > chapters.get(action.title_id or "", action.chapter_number)
            for action in button.actions
        )

    for menu in project.menus:
        gone = {button.id for button in menu.buttons() if asks_too_much(button)}
        if gone:
            menu.elements = [element for element in menu.elements if element.id not in gone]
            if menu.default_button_id in gone:
                menu.default_button_id = None
            _navigate_again(menu)


def disc_frame_rate(analyses: Sequence[media_import.Analysis]) -> FrameRate:
    """The frame rate of the disc that suits the videos best: the closest one to each video (one
    image out of two above 40 images per second), that of most of the length.
    """
    lengths: dict[FrameRate, int] = {}
    for analysis in analyses:
        info = analysis.info
        video = info.video if info is not None else None
        if info is None or video is None or video.frame_rate is None:
            continue
        rate = video.frame_rate.value
        if rate > 40:
            rate /= 2
        closest = min(DISC_RATES, key=lambda disc: abs(disc.value - rate))
        lengths[closest] = lengths.get(closest, 0) + max(info.duration_ms, 1)
    if not lengths:
        return FPS_23_976
    return max(lengths, key=lambda rate: lengths[rate])  # on a tie, the first video's


def menu_texts(project: Project) -> list[dict[str, str]]:
    """The texts of the menus and the labels of their buttons, menu after menu."""
    texts = []
    for menu in project.menus:
        for element in menu.elements:
            if isinstance(element, Button):
                kind, text = "button", element.label
            elif isinstance(element, TextElement):
                kind, text = "text", element.text
            else:
                continue
            texts.append({"id": element.id, "menu": menu.name, "kind": kind, "text": text})
    return texts


def set_texts(project: Project, texts: Mapping[str, str]) -> None:
    """Gives the elements named in ``texts`` (by identifier) their text or their label."""
    for menu in project.menus:
        for element in menu.elements:
            text = texts.get(element.id)
            if text is None:
                continue
            if isinstance(element, Button):
                element.label = text
            elif isinstance(element, TextElement):
                element.text = text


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


def _menu(project: Project, menu_id: str) -> Menu:
    menu = project.get_menu(menu_id)
    assert menu is not None, menu_id
    return menu


def _navigate_again(menu: Menu) -> None:
    """The navigation of the buttons left in ``menu``, computed again; without a default button,
    the first one is selected.
    """
    for button_id, navigation in auto_navigation(menu.buttons()).items():
        button = menu.get_button(button_id)
        if button is not None:
            button.navigation = navigation


def _silent(phase: str, message: str, done: float) -> None:
    pass
