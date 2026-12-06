"""Recovery copies: the unsaved changes of a project, kept aside in case BDStyler dies (no Qt).

While a project has unsaved changes, the interface writes a copy of it, every minute, into the
``recovery`` folder of the configuration folder — never over the project file itself: saving
stays the user's decision. The copy is removed when the project is saved, when its changes are
given up, and when BDStyler closes normally. One that is still there at the next start comes
from a session that ended badly (a crash, a power cut, a killed process): the interface offers
to open it.

A copy is a JSON file named after the session that wrote it::

    {
      "format": "bdstyler-recovery",
      "saved_at": "2026-12-06T14:03:27",
      "project_path": "C:/Users/…/Holidays.bdstyler",   (null: never saved)
      "name": "Holidays.bdstyler",
      "document": { … the envelope of a project file, its paths written in full … }
    }

Writing is atomic, like that of a project. Who decides that a copy is orphaned (its session no
longer runs) is the interface, which holds a lock per session: this module only reads and
writes files, and a file it cannot read is left where it is, never deleted.
"""

from __future__ import annotations

import contextlib
import json
import os
import tempfile
import uuid
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from ..models.project import Project
from .project_io import ProjectFormatError, project_from_dict, project_to_dict
from .settings import config_dir

__all__ = [
    "FILE_SUFFIX",
    "FORMAT_ID",
    "LOCK_SUFFIX",
    "Recovery",
    "discard",
    "lock_file",
    "new_session",
    "pending",
    "read",
    "recovery_dir",
    "recovery_file",
    "write",
]

FORMAT_ID = "bdstyler-recovery"
FILE_SUFFIX = ".recovery.json"
#: The lock a running session holds next to its copy (taken by the interface: ``QLockFile``).
LOCK_SUFFIX = ".lock"


@dataclass(frozen=True, slots=True)
class Recovery:
    """A recovery copy found on disk."""

    session: str
    file: Path
    #: When the copy was written (local time); ``None`` if the file does not say.
    saved_at: datetime | None
    #: The project file the changes belong to; ``None``: a project never saved.
    project_path: Path | None
    #: Name shown to the user: that of the project file, or of the project.
    name: str


def recovery_dir(environ: Mapping[str, str] | None = None) -> Path:
    """Folder of the recovery copies, in the configuration folder of BDStyler."""
    return config_dir(environ) / "recovery"


def new_session() -> str:
    """Name of a new session: what its copy and its lock are called."""
    return uuid.uuid4().hex


def recovery_file(folder: Path, session: str) -> Path:
    return folder / f"{session}{FILE_SUFFIX}"


def lock_file(folder: Path, session: str) -> Path:
    return folder / f"{session}{LOCK_SUFFIX}"


def write(
    folder: Path,
    session: str,
    project: Project,
    project_path: Path | None,
    *,
    now: datetime | None = None,
) -> Path:
    """Writes the copy of ``session`` atomically and returns its file; ``OSError`` if that is
    impossible (``TypeError`` or ``ValueError`` for a project that cannot be serialized).
    """
    moment = datetime.now() if now is None else now
    data = {
        "format": FORMAT_ID,
        "saved_at": moment.isoformat(timespec="seconds"),
        "project_path": project_path.as_posix() if project_path is not None else None,
        "name": project_path.name if project_path is not None else project.name,
        # Without a location: every path stays written in full, the copy is not next to them.
        "document": project_to_dict(project),
    }
    text = json.dumps(data, indent=1, ensure_ascii=False) + "\n"
    folder.mkdir(parents=True, exist_ok=True)
    target = recovery_file(folder, session)
    fd, tmp_name = tempfile.mkstemp(prefix=f"{target.name}.", suffix=".tmp", dir=folder)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
        os.replace(tmp_name, target)
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(tmp_name)
        raise
    return target


def discard(folder: Path, session: str) -> None:
    """Removes the copy of ``session``, if there is one; a file that resists is left."""
    with contextlib.suppress(OSError):
        recovery_file(folder, session).unlink()


def pending(folder: Path) -> list[Recovery]:
    """The copies found in ``folder``, the most recent first; those that cannot be read are
    left out (and left on disk).
    """
    try:
        files = sorted(path for path in folder.iterdir() if path.name.endswith(FILE_SUFFIX))
    except OSError:
        return []
    found = []
    for path in files:
        data = _load(path)
        if data is not None:
            found.append(_describe(path, data))
    found.sort(key=lambda each: (each.saved_at or datetime.min, each.session), reverse=True)
    return found


def read(recovery: Recovery) -> Project:
    """The project of a copy; ``OSError`` if the file cannot be read,
    :class:`~bdstyler.core.project_io.ProjectFormatError` if it holds no project.
    """
    data = _load(recovery.file)
    if data is None:
        if not recovery.file.is_file():
            raise FileNotFoundError(str(recovery.file))
        raise ProjectFormatError(str(recovery.file))
    return project_from_dict(data.get("document"))


def _load(path: Path) -> dict[str, Any] | None:
    try:
        data = json.loads(path.read_bytes().decode("utf-8-sig"))
    except (OSError, ValueError, RecursionError):
        return None
    if not isinstance(data, dict) or data.get("format") != FORMAT_ID:
        return None
    return data


def _describe(path: Path, data: dict[str, Any]) -> Recovery:
    saved, project_path, name = data.get("saved_at"), data.get("project_path"), data.get("name")
    moment: datetime | None = None
    if isinstance(saved, str):
        with contextlib.suppress(ValueError):
            moment = datetime.fromisoformat(saved).replace(tzinfo=None)
    return Recovery(
        session=path.name[: -len(FILE_SUFFIX)],
        file=path,
        saved_at=moment,
        project_path=Path(project_path) if isinstance(project_path, str) and project_path else None,
        name=name if isinstance(name, str) and name else path.name,
    )
