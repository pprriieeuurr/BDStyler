"""The pictures and musics that a template of the user keeps as links to files of this computer
(:mod:`bdstyler.core.user_templates`).

A ``.bdtemplate`` file holds a copy of each picture and music of its menus and says nothing of
where they came from: shared, it carries no path of this computer, and a template received from
someone else carries no link. What a template links to is written here instead, beside the
templates (``template-links/<name of the template file>.json``), for that file as it is: the links
are bound to its SHA-256, and are not applied once the file has changed otherwise than through
BDStyler. With each link stand the copies that projects have held in its place, so that saving
such a project as a template of the same name keeps the link.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
import re
import tempfile
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path

__all__ = ["FOLDER", "Links", "links_file", "read_links", "write_links"]

#: The folder of the links, beside the folder of the templates.
FOLDER = "template-links"
FORMAT_ID = "bdstyler-template-links"
FORMAT_VERSION = 1
#: Far beyond the links of any template.
MAX_SIZE = 1024 * 1024
#: The copies that are remembered for each link, the latest ones.
MAX_COPIES = 100
#: A copy, as its name below the folder of the copies says it: "<digest>/image1.png".
_COPY = re.compile(r"[0-9a-f]{32}/(?:image|music)[1-9][0-9]{0,3}\.[a-z0-9]{2,4}")


@dataclass(frozen=True, slots=True)
class Links:
    """The links of a template file."""

    #: The file that each linked picture or music of the template is read from, by its name in
    #: the template ("assets/image1.png").
    targets: Mapping[str, Path] = field(default_factory=dict)
    #: ``False``: they cannot be read, or were made for the template file as it was before.
    current: bool = True
    #: The copies that have stood for each linked file, in the projects made from this template
    #: or from those of its name that it replaced, by the same names as ``targets``; each a name
    #: below the folder of the copies, the latest last.
    copies: Mapping[str, Sequence[str]] = field(default_factory=dict)


def links_file(folder: Path, template: Path) -> Path:
    """Where the links of the template file ``template`` are written, in ``folder``."""
    return folder / f"{template.stem}.json"


def _digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read_links(folder: Path, template: Path) -> Links | None:
    """The links of the template file ``template``; ``None``: it has none."""
    path = links_file(folder, template)
    if not path.is_file():
        return None
    try:
        with path.open("rb") as stream:
            raw = stream.read(MAX_SIZE + 1)
        if len(raw) > MAX_SIZE:
            return Links(current=False)
        data = json.loads(raw.decode("utf-8"))
        if data["format"] != FORMAT_ID or data["version"] != FORMAT_VERSION:
            return Links(current=False)
        targets = {
            inside: Path(target)
            for inside, target in data["links"].items()
            if isinstance(inside, str) and isinstance(target, str)
        }
        copies = {
            inside: [name for name in names if isinstance(name, str) and _COPY.fullmatch(name)]
            for inside, names in data.get("copies", {}).items()
            if inside in targets and isinstance(names, list)
        }
        current = data["template_sha256"] == _digest(template)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, RecursionError):
        return Links(current=False)
    return Links(targets, current, copies)


def write_links(
    folder: Path,
    template: Path,
    targets: Mapping[str, Path],
    copies: Mapping[str, Sequence[str]] | None = None,
) -> None:
    """Writes the links of the template file ``template``, as it is now, with the copies that
    have stood for them (``copies``, the latest last, of which :data:`MAX_COPIES` are kept);
    without any link, removes those that it had; ``OSError``.
    """
    path = links_file(folder, template)
    if not targets:
        path.unlink(missing_ok=True)
        return
    data = {
        "format": FORMAT_ID,
        "version": FORMAT_VERSION,
        "template_sha256": _digest(template),
        "links": {inside: str(target) for inside, target in sorted(targets.items())},
        "copies": {
            inside: list(names)[-MAX_COPIES:]
            for inside, names in sorted((copies or {}).items())
            if inside in targets
        },
    }
    text = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    folder.mkdir(parents=True, exist_ok=True)
    handle, temporary = tempfile.mkstemp(prefix=f"{path.name}.", suffix=".tmp", dir=folder)
    try:
        with os.fdopen(handle, "w", encoding="utf-8", newline="\n") as stream:
            stream.write(text)
        os.replace(temporary, path)
    finally:
        with contextlib.suppress(OSError):
            os.unlink(temporary)
