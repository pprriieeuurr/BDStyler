"""Où sont ffmpeg et ffprobe, et lesquels : recherche, version, présence de libx264.

BDStyler cherche ses outils avec ``shutil.which``, et ``bdmvkit`` aussi (encodage des menus, lecture
des images). Le dossier choisi dans les préférences est donc placé **en tête du PATH du processus**
(:func:`use_tools_dir`) : nos appels et ceux de la bibliothèque trouvent le même exécutable, et les
programmes lancés en héritent. Le dossier placé est retenu dans une variable d'environnement, pour
être remplacé ou retiré proprement.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from collections.abc import Mapping, MutableMapping
from dataclasses import dataclass
from pathlib import Path

from bdstyler.i18n import tr, tr_noop

__all__ = [
    "TOOLS",
    "TOOL_HINT",
    "ToolInfo",
    "inspect_tool",
    "locate_tools_dir",
    "system_path",
    "use_tools_dir",
]

#: Outils externes indispensables, dans l'ordre où on les présente.
TOOLS = ("ffmpeg", "ffprobe")
#: Que faire quand un outil manque (message commun à toute l'application).
TOOL_HINT = tr_noop(
    "installez ffmpeg, puis indiquez son dossier dans Édition → Préférences ou ajoutez-le au PATH"
)
#: Variable d'environnement : dossier que BDStyler a placé en tête du PATH.
_MARK = "BDSTYLER_TOOLS_DIR"
_CREATION_FLAGS = getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0
_VERSION = re.compile(r"\bversion\s+(\S+)")
_X264 = re.compile(r"^\s*V\S*\s+libx264\s", re.MULTILINE)


@dataclass(frozen=True, slots=True)
class ToolInfo:
    """Ce que BDStyler emploiera pour un outil, avec ces réglages."""

    name: str
    #: Exécutable trouvé ; ``None`` : introuvable.
    path: Path | None = None
    #: Numéro de version annoncé (``7.1``, ``N-118000-g…``) ; ``None`` : inconnu.
    version: str | None = None
    #: ffmpeg seulement : son encodeur ``libx264`` existe-t-il ? (``None`` : sans objet ou inconnu)
    libx264: bool | None = None
    #: Ce qui ne va pas, en clair ; ``None`` : utilisable.
    problem: str | None = None

    @property
    def usable(self) -> bool:
        return self.path is not None and self.problem is None


def system_path(environ: Mapping[str, str] | None = None) -> str:
    """PATH du processus sans le dossier qu'y a placé BDStyler."""
    env = os.environ if environ is None else environ
    entries = env.get("PATH", "").split(os.pathsep)
    mark = env.get(_MARK)
    if mark and entries and entries[0] == mark:
        entries = entries[1:]
    return os.pathsep.join(entries)


def use_tools_dir(tools_dir: Path | None, environ: MutableMapping[str, str] | None = None) -> None:
    """Place ``tools_dir`` en tête du PATH ; ``None`` retire celui placé auparavant."""
    env = os.environ if environ is None else environ
    base = system_path(env)
    if tools_dir is None:
        env.pop(_MARK, None)
        env["PATH"] = base
        return
    entry = str(tools_dir)
    env[_MARK] = entry
    env["PATH"] = os.pathsep.join([entry, base]) if base else entry


def locate_tools_dir(folder: Path) -> Path:
    """Dossier qui contient vraiment ffmpeg : ``folder`` lui-même ou son sous-dossier ``bin``.

    Les archives de ffmpeg pour Windows rangent les exécutables dans ``bin`` : choisir le dossier
    décompressé suffit.
    """
    nested = folder / "bin"
    if shutil.which("ffmpeg", path=str(folder)) is None and (
        shutil.which("ffmpeg", path=str(nested)) is not None
    ):
        return nested
    return folder


def inspect_tool(
    name: str,
    tools_dir: Path | None = None,
    *,
    environ: Mapping[str, str] | None = None,
    timeout: float = 10.0,
) -> ToolInfo:
    """Exécutable que BDStyler emploiera pour ``name`` avec ``tools_dir``, et ce qu'il vaut.

    L'outil est cherché dans ``tools_dir`` puis dans le PATH du système, comme après
    :func:`use_tools_dir`. Il est lancé (``-version``, et ``-encoders`` pour ffmpeg) : cette
    fonction prend quelques dixièmes de seconde.
    """
    search = system_path(environ)
    if tools_dir is not None:
        search = os.pathsep.join([str(tools_dir), search]) if search else str(tools_dir)
    found = shutil.which(name, path=search)
    if found is None:
        return ToolInfo(name, problem="introuvable")
    path = Path(found)
    output, problem = _run([found, "-version"], timeout)
    if problem is not None:
        return ToolInfo(name, path, problem=problem)
    first = next((line for line in output.splitlines() if line.strip()), "")
    match = _VERSION.search(first)
    version = match.group(1) if match else None
    if name != "ffmpeg":
        return ToolInfo(name, path, version)
    encoders, problem = _run([found, "-hide_banner", "-encoders"], timeout)
    if problem is not None:
        return ToolInfo(name, path, version, problem=problem)
    if _X264.search(encoders) is None:
        return ToolInfo(
            name,
            path,
            version,
            libx264=False,
            problem=tr(
                "construit sans l'encodeur libx264 : les films ne pourraient pas être encodés"
            ),
        )
    return ToolInfo(name, path, version, libx264=True)


def _run(command: list[str], timeout: float) -> tuple[str, str | None]:
    """Sortie standard d'un programme bref, ou ce qui l'a empêché de répondre."""
    try:
        done = subprocess.run(
            command,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
            creationflags=_CREATION_FLAGS,
        )
    except subprocess.TimeoutExpired:
        return "", tr("ne répond pas (plus de {timeout:g} s)").format(timeout=timeout)
    except OSError as exc:
        return "", tr("ne se lance pas ({error})").format(error=exc.strerror or exc)
    if done.returncode != 0:
        return "", tr("a échoué (code {returncode})").format(returncode=done.returncode)
    return done.stdout, None
