"""The templates of the user (``.bdtemplate``) in the editor of the Android application: those of
:mod:`bdstyler.core.user_templates`, with their files in the private storage of the application.
The copies of their pictures and musics that a project made from one of them names go in the media
folder of the phone, as the other pictures and musics of a project do, so that a saved project can
travel to a computer with them.

Each function answers what the application shows: ``error`` is the sentence of a failure, ``None``
without one.
"""

from __future__ import annotations

import tempfile
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from bdstyler.core.user_templates import TemplateError, TemplateStore, UserTemplate
from bdstyler.i18n import tr
from bdstyler.models import Project

__all__ = [
    "build",
    "delete",
    "export",
    "import_file",
    "rename",
    "save",
    "store",
    "suggested_name",
]

#: The folder of the copies, below the media folder.
COPIES = "Templates"


def store(files_dir: Path, media_dirs: Sequence[Path], *, copying: bool = False) -> TemplateStore:
    """The templates of the user. Their files are below ``files_dir``; the copies of their
    pictures and musics are below the first of ``media_dirs`` that can be written (that of the
    phone, then that of the application: before Android 11, the former needs a permission),
    which is checked only when copies are about to be made (``copying``). Without any, they are
    below ``files_dir``.
    """
    folders = [*media_dirs, files_dir / "media"]
    media = next((each for each in folders if not copying or _usable(each / COPIES)), folders[-1])
    return TemplateStore(files_dir / "user-templates", files=media / COPIES)


def _usable(folder: Path) -> bool:
    """Whether a file can be written in ``folder``, which is made if it is not there."""
    try:
        folder.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=folder):
            pass
    except OSError:
        return False
    return True


def suggested_name(project: Project) -> str:
    """The name proposed for a template of ``project``: its own, but that of a new project."""
    return "" if project.name == tr("Nouveau projet") else project.name


def build(templates: TemplateStore, key: str, variant: str | None) -> Project:
    """A new project made from the template ``key``; :class:`TemplateError`, also for one that is
    no longer there.
    """
    return _found(templates, key).build(variant)


def save(
    templates: TemplateStore, project: Project, name: str, description: str, replace: bool
) -> dict[str, Any]:
    """Makes a template of ``project``. Where one has this name already, nothing is written and
    ``exists`` says so, unless ``replace``; ``name``: that of the template.
    """
    existing = templates.named(name)
    if existing is not None and not replace:
        return {"exists": True, "name": existing.name, "error": None}
    try:
        saved = templates.add(project, name, description, replacing=existing)
    except TemplateError as exc:
        return {"exists": False, "name": name, "error": str(exc)}
    return {"exists": False, "name": saved.name, "error": None}


def import_file(templates: TemplateStore, source: Path) -> dict[str, Any]:
    """Adds the template of the file ``source``; ``new``: it was not among them yet."""
    before = {template.key for template in templates.templates()}
    try:
        template = templates.import_file(source)
    except TemplateError as exc:
        return {"name": "", "new": False, "error": str(exc)}
    return {"name": template.name, "new": template.key not in before, "error": None}


def export(templates: TemplateStore, key: str, destination: Path) -> dict[str, Any]:
    """Writes the template ``key`` to ``destination``, to share it."""
    try:
        template = _found(templates, key)
        templates.export(template, destination)
    except TemplateError as exc:
        return {"name": "", "error": str(exc)}
    return {"name": template.name, "error": None}


def rename(templates: TemplateStore, key: str, name: str, description: str) -> dict[str, Any]:
    """Gives the template ``key`` another name and description."""
    try:
        template = _found(templates, key)
        other = templates.named(name)
        if other is not None and other.key != template.key:
            raise TemplateError(tr("Un autre modèle porte déjà ce nom."))
        renamed = templates.rename(template, name, description)
    except TemplateError as exc:
        return {"name": name, "error": str(exc)}
    return {"name": renamed.name, "error": None}


def delete(templates: TemplateStore, key: str) -> dict[str, Any]:
    """Removes the template ``key``; the projects made from it keep their files."""
    try:
        template = _found(templates, key)
        templates.delete(template)
    except TemplateError as exc:
        return {"name": "", "error": str(exc)}
    return {"name": template.name, "error": None}


def _found(templates: TemplateStore, key: str) -> UserTemplate:
    try:
        return templates.get(key)
    except KeyError:
        raise TemplateError(tr("Ce modèle n'existe plus.")) from None
