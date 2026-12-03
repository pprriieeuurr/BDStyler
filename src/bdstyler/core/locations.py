"""Location of a project's files: a project can be moved along with its videos.

On saving (:func:`to_stored`), a file stored in the project folder, or below, is recorded
**relative** to this folder (``videos/film.mkv``); the others keep their full path, and the
project file remembers the folder it was saved in (``saved_in``).

On opening (:func:`from_stored`):

* a relative path starts from the folder where the project is *now*;
* a full path is kept if it exists; otherwise, it is looked for at the same place **relative
  to the project** as when saving — project and videos moved together, to another drive or
  another system (``C:/…`` become ``/home/…``);
* if not found, it stays as is: :func:`missing_files` reports it, :func:`find_in_folder`
  looks for it by name in a given folder, :func:`relink` links it there.

Everything goes through :func:`map_paths`, which walks the model (dataclasses, lists,
dictionaries): a ``Path`` field added to the model tomorrow will be handled without changing
anything here.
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

#: Maximum number of files examined by :func:`find_in_folder` (a whole drive can hold millions
#: of them: the search must stay in the order of a second).
SEARCH_LIMIT = 200_000
_SEPARATORS = re.compile(r"[\\/]+")


def map_paths(obj: T, transform: Callable[[Path], Path]) -> T:
    """Copy of ``obj`` where each path is replaced by ``transform(path)``.

    Only the objects that contain a changed path are recreated (``dataclasses.replace``); the
    rest is shared with ``obj``, which is never modified.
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
    """File paths cited by ``obj`` (a project), without duplicates, in model order."""
    found: list[Path] = []

    def collect(path: Path) -> Path:
        if path not in found:
            found.append(path)
        return path

    _map(obj, collect)
    return found


def missing_files(obj: Any) -> list[Path]:
    """Paths cited by ``obj`` that lead nowhere."""
    return [path for path in project_paths(obj) if not path.exists()]


# --------------------------------------------------------------------------- #
# Saving and opening
# --------------------------------------------------------------------------- #
def to_stored(path: Path, project_dir: Path) -> Path:
    """Path to write in the project: relative if it is inside ``project_dir`` (full path)."""
    if not path.is_absolute():
        return path
    try:
        relative = os.path.relpath(path, project_dir)
    except ValueError:  # other drive (Windows)
        return path
    parts = Path(relative).parts
    if not parts or parts[0] == os.pardir or Path(relative).is_absolute():
        return path
    return Path(relative)


def from_stored(path: Path, project_dir: Path, saved_in: str | None = None) -> Path:
    """Real path of a path read from the project, which is now located in ``project_dir``.

    ``saved_in``: folder where the project was saved (``None``: unknown, old project).
    """
    text = path.as_posix()
    flavour = _flavour(text)
    if flavour is None:  # relative: starts from the project folder
        return Path(os.path.normpath(project_dir / path))
    here = Path(text)
    if here.is_absolute() and here.exists():
        return here
    if saved_in is not None and _flavour(saved_in) is flavour:
        try:
            relative = flavour.relpath(text, saved_in)
        except ValueError:  # other drive
            return here
        parts = [part for part in _SEPARATORS.split(relative) if part not in ("", ".")]
        moved = Path(os.path.normpath(project_dir.joinpath(*parts)))
        if moved.exists():
            return moved
    return here


def _flavour(text: str) -> ModuleType | None:
    """Path module (``ntpath``, ``posixpath``) in which ``text`` is absolute, else ``None``."""
    drive, rest = ntpath.splitdrive(text)
    if drive and rest[:1] in ("/", "\\"):  # "C:/…", "//server/share/…"
        return ntpath
    if text.startswith("/"):
        return posixpath
    return None


# --------------------------------------------------------------------------- #
# Missing files
# --------------------------------------------------------------------------- #
def find_in_folder(
    missing: Sequence[Path], folder: Path, *, limit: int = SEARCH_LIMIT
) -> dict[Path, Path]:
    """Looks for each file of ``missing`` by name in ``folder`` and its subfolders.

    Several files with the same name: the one whose parent folders most resemble those of the
    lost path wins (``season1/episode.mkv`` rather than ``season2/episode.mkv``), then the first
    one found. At most ``limit`` files are examined.
    Returns ``{lost path: found path}``.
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
    """Number of parent folders with the same name, going up from the file."""
    count = 0
    for left, right in zip(reversed(a.parts[:-1]), reversed(b.parts[:-1]), strict=False):
        if left.casefold() != right.casefold():
            break
        count += 1
    return count


def relink(obj: T, found: Mapping[Path, Path]) -> T:
    """Copy of ``obj`` where each lost path of ``found`` is replaced by the one found again."""
    return map_paths(obj, lambda path: found.get(path, path))
