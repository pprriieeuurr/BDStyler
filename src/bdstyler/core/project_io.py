"""Lecture / écriture des fichiers projet ``.bdstyler`` (JSON UTF-8).

Format du fichier ::

    {
      "format": "bdstyler-project",
      "schema_version": 2,
      "app_version": "0.1.0",
      "saved_in": "C:/Users/…/Mes disques",
      "project": { ... }
    }

Chemins des fichiers (schéma 2) : relatifs au dossier du projet quand ils y sont rangés, complets
sinon ; ``saved_in`` est le dossier où le projet a été enregistré. À l'ouverture, ils sont rendus
complets et retrouvés si le projet a été déplacé avec ses vidéos (:mod:`bdstyler.core.locations`).

L'écriture est *atomique* (fichier temporaire dans le même dossier puis
``os.replace``) : un plantage pendant l'enregistrement ne détruit jamais la
version précédente du projet.

Évolution du format : incrémenter ``Project.SCHEMA_VERSION`` et enregistrer dans
``_MIGRATIONS`` une fonction qui transforme le JSON de la version N vers N+1.
"""

from __future__ import annotations

import contextlib
import json
import os
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

from bdstyler.i18n import tr

from .. import __version__
from ..models.project import Project
from ..models.serialization import SerializationError, from_jsonable, to_jsonable
from .locations import from_stored, map_paths, to_stored

FORMAT_ID = "bdstyler-project"
FILE_EXTENSION = ".bdstyler"


class ProjectFormatError(Exception):
    """Fichier projet illisible, corrompu ou produit par une version plus récente."""


#: ``N -> fonction`` transformant le contenu de ``"project"`` du schéma N vers N+1.
_MIGRATIONS: dict[int, Callable[[dict[str, Any]], dict[str, Any]]] = {
    # 1 → 2 : chemins relatifs au projet permis ; les chemins complets du schéma 1 restent valables.
    1: lambda payload: payload,
}


def project_to_dict(project: Project, location: Path | None = None) -> dict[str, Any]:
    """Enveloppe JSON complète d'un projet (sans écrire de fichier).

    ``location`` : fichier où le projet sera écrit ; les chemins rangés dans son dossier y sont
    alors notés relativement à lui. Sans ``location``, les chemins sont écrits tels quels.
    """
    data: dict[str, Any] = {
        "format": FORMAT_ID,
        "schema_version": Project.SCHEMA_VERSION,
        "app_version": __version__,
    }
    if location is not None:
        folder = Path(os.path.abspath(location)).parent
        data["saved_in"] = folder.as_posix()
        project = map_paths(project, lambda path: to_stored(path, folder))
    data["project"] = to_jsonable(project)
    return data


def project_from_dict(data: Any, location: Path | None = None) -> Project:
    """Reconstruit un projet depuis son enveloppe JSON ; lève :class:`ProjectFormatError`.

    ``location`` : fichier d'où vient le projet ; ses chemins relatifs partent alors de son dossier,
    et ceux devenus introuvables sont cherchés là où le déplacement du projet les a menés.
    """
    if not isinstance(data, dict) or data.get("format") != FORMAT_ID:
        raise ProjectFormatError(tr("Ce fichier n'est pas un projet BDStyler."))
    version = data.get("schema_version")
    if not isinstance(version, int) or isinstance(version, bool) or version < 1:
        raise ProjectFormatError(tr("Version de schéma absente ou invalide."))
    if version > Project.SCHEMA_VERSION:
        raise ProjectFormatError(
            tr(
                "Ce projet a été créé par une version plus récente de BDStyler (schéma "
                "{version}, cette version comprend jusqu'au schéma {schema_version})."
            ).format(version=version, schema_version=Project.SCHEMA_VERSION)
        )
    payload = data.get("project")
    if not isinstance(payload, dict):
        raise ProjectFormatError(tr("Contenu du projet absent."))
    while version < Project.SCHEMA_VERSION:
        migrate = _MIGRATIONS.get(version)
        if migrate is None:
            raise ProjectFormatError(
                tr("Aucune migration disponible depuis le schéma {version}.").format(
                    version=version
                )
            )
        payload = migrate(payload)
        version += 1
    try:
        project: Project = from_jsonable(Project, payload)
    except SerializationError as exc:
        raise ProjectFormatError(tr("Projet invalide — {error}").format(error=exc)) from exc
    if location is not None:
        folder = Path(os.path.abspath(location)).parent
        saved_in = data.get("saved_in")
        origin = saved_in if isinstance(saved_in, str) and saved_in else None
        project = map_paths(project, lambda path: from_stored(path, folder, origin))
    return project


def save_project(project: Project, path: str | os.PathLike[str]) -> None:
    """Écrit le projet dans ``path`` de façon atomique (UTF-8, indenté, lisible en diff)."""
    target = Path(path)
    text = json.dumps(project_to_dict(project, target), indent=2, ensure_ascii=False) + "\n"
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f"{target.name}.", suffix=".tmp", dir=target.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
        os.replace(tmp_name, target)
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(tmp_name)
        raise


def load_project(path: str | os.PathLike[str]) -> Project:
    """Lit un fichier projet ; ``OSError`` si illisible, :class:`ProjectFormatError` si invalide."""
    raw = Path(path).read_bytes()
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ProjectFormatError(tr("Fichier JSON invalide : {error}").format(error=exc)) from exc
    return project_from_dict(data, Path(path))
