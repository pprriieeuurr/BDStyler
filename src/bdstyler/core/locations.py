"""Emplacement des fichiers d'un projet : on peut déplacer un projet avec ses vidéos.

À l'enregistrement (:func:`to_stored`), un fichier rangé dans le dossier du projet, ou plus bas,
est noté **relativement** à ce dossier (``videos/film.mkv``) ; les autres gardent leur chemin
complet, et le fichier projet retient le dossier où il a été enregistré (``saved_in``).

À l'ouverture (:func:`from_stored`) :

* un chemin relatif part du dossier où se trouve *maintenant* le projet ;
* un chemin complet est gardé s'il existe ; sinon, il est cherché à la même place **par rapport au
  projet** qu'à l'enregistrement — projet et vidéos déplacés ensemble, vers un autre disque ou un
  autre système (``C:/…`` devenu ``/home/…``) ;
* introuvable, il reste tel quel : :func:`missing_files` le signale, :func:`find_in_folder` le
  cherche par son nom dans un dossier indiqué, :func:`relink` l'y rattache.

Tout passe par :func:`map_paths`, qui parcourt le modèle (dataclasses, listes, dictionnaires) : un
champ ``Path`` ajouté au modèle demain sera traité sans rien changer ici.
"""

from __future__ import annotations

import dataclasses
import ntpath
import os
import posixpath
import re
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path, PurePath
from types import ModuleType
from typing import Any, TypeVar, cast

__all__ = [
    "find_in_folder",
    "from_stored",
    "map_paths",
    "missing_files",
    "project_paths",
    "relink",
    "to_stored",
]

T = TypeVar("T")

#: Nombre de fichiers examinés au plus par :func:`find_in_folder` (un disque entier peut en compter
#: des millions : la recherche doit rester de l'ordre de la seconde).
SEARCH_LIMIT = 200_000
_SEPARATORS = re.compile(r"[\\/]+")


def map_paths(obj: T, transform: Callable[[Path], Path]) -> T:
    """Copie de ``obj`` où chaque chemin est remplacé par ``transform(chemin)``.

    Seuls les objets qui contiennent un chemin modifié sont recréés (``dataclasses.replace``) ; le
    reste est partagé avec ``obj``, qui n'est jamais modifié.
    """
    return cast(T, _map(obj, transform))


def _map(obj: Any, transform: Callable[[Path], Path]) -> Any:
    if isinstance(obj, PurePath):
        return transform(obj if isinstance(obj, Path) else Path(obj))
    if dataclasses.is_dataclass(obj) and not isinstance(obj, type):
        changes = {}
        for field in dataclasses.fields(obj):
            if field.init:
                value = getattr(obj, field.name)
                mapped = _map(value, transform)
                if mapped is not value:
                    changes[field.name] = mapped
        return dataclasses.replace(obj, **changes) if changes else obj
    if isinstance(obj, (list, tuple)):
        items = [_map(item, transform) for item in obj]
        if all(new is old for new, old in zip(items, obj, strict=True)):
            return obj
        return items if isinstance(obj, list) else tuple(items)
    if isinstance(obj, dict):
        mapped_dict = {key: _map(value, transform) for key, value in obj.items()}
        if all(mapped_dict[key] is value for key, value in obj.items()):
            return obj
        return mapped_dict
    return obj


def project_paths(obj: Any) -> list[Path]:
    """Chemins de fichiers cités par ``obj`` (un projet), sans doublon, dans l'ordre du modèle."""
    found: list[Path] = []

    def collect(path: Path) -> Path:
        if path not in found:
            found.append(path)
        return path

    _map(obj, collect)
    return found


def missing_files(obj: Any) -> list[Path]:
    """Chemins cités par ``obj`` qui ne mènent à rien."""
    return [path for path in project_paths(obj) if not path.exists()]


# --------------------------------------------------------------------------- #
# Enregistrement et ouverture
# --------------------------------------------------------------------------- #
def to_stored(path: Path, project_dir: Path) -> Path:
    """Chemin à écrire dans le projet : relatif s'il est dans ``project_dir`` (chemin complet)."""
    if not path.is_absolute():
        return path
    try:
        relative = os.path.relpath(path, project_dir)
    except ValueError:  # autre lecteur (Windows)
        return path
    parts = Path(relative).parts
    if not parts or parts[0] == os.pardir or Path(relative).is_absolute():
        return path
    return Path(relative)


def from_stored(path: Path, project_dir: Path, saved_in: str | None = None) -> Path:
    """Chemin réel d'un chemin lu dans le projet, qui se trouve maintenant dans ``project_dir``.

    ``saved_in`` : dossier où le projet a été enregistré (``None`` : inconnu, projet ancien).
    """
    text = path.as_posix()
    flavour = _flavour(text)
    if flavour is None:  # relatif : part du dossier du projet
        return Path(os.path.normpath(project_dir / path))
    here = Path(text)
    if here.is_absolute() and here.exists():
        return here
    if saved_in is not None and _flavour(saved_in) is flavour:
        try:
            relative = flavour.relpath(text, saved_in)
        except ValueError:  # autre lecteur
            return here
        parts = [part for part in _SEPARATORS.split(relative) if part not in ("", ".")]
        moved = Path(os.path.normpath(project_dir.joinpath(*parts)))
        if moved.exists():
            return moved
    return here


def _flavour(text: str) -> ModuleType | None:
    """Module de chemins (``ntpath``, ``posixpath``) où ``text`` est complet, sinon ``None``."""
    drive, rest = ntpath.splitdrive(text)
    if drive and rest[:1] in ("/", "\\"):  # « C:/… », « //serveur/partage/… »
        return ntpath
    if text.startswith("/"):
        return posixpath
    return None


# --------------------------------------------------------------------------- #
# Fichiers introuvables
# --------------------------------------------------------------------------- #
def find_in_folder(
    missing: Sequence[Path], folder: Path, *, limit: int = SEARCH_LIMIT
) -> dict[Path, Path]:
    """Cherche chaque fichier de ``missing`` par son nom dans ``folder`` et ses sous-dossiers.

    Plusieurs fichiers du même nom : on garde celui dont les dossiers parents ressemblent le plus
    à ceux du chemin perdu (``saison1/episode.mkv`` plutôt que ``saison2/episode.mkv``), puis le
    premier rencontré. Au plus ``limit`` fichiers sont examinés.
    Rend ``{chemin perdu: chemin trouvé}``.
    """
    wanted: dict[str, list[Path]] = {}
    for path in missing:
        wanted.setdefault(path.name.casefold(), []).append(path)
    best: dict[Path, tuple[int, Path]] = {}
    seen = 0
    for root, dirs, files in os.walk(folder):
        dirs.sort()
        for name in sorted(files):
            seen += 1
            for lost in wanted.get(name.casefold(), ()):
                candidate = Path(root) / name
                score = _common_tail(lost, candidate)
                if lost not in best or score > best[lost][0]:
                    best[lost] = (score, candidate)
            if seen >= limit:
                return {lost: found for lost, (_, found) in best.items()}
    return {lost: found for lost, (_, found) in best.items()}


def _common_tail(a: Path, b: Path) -> int:
    """Nombre de dossiers parents de même nom, en remontant depuis le fichier."""
    count = 0
    for left, right in zip(reversed(a.parts[:-1]), reversed(b.parts[:-1]), strict=False):
        if left.casefold() != right.casefold():
            break
        count += 1
    return count


def relink(obj: T, found: Mapping[Path, Path]) -> T:
    """Copie de ``obj`` où chaque chemin perdu de ``found`` est remplacé par celui retrouvé."""
    return map_paths(obj, lambda path: found.get(path, path))
