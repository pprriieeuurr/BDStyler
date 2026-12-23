"""The fonts of the site: Sofia Sans and Sofia Sans Extra Condensed, under the SIL Open Font
License. The pages load them from the site itself, never from a font service.

They are not kept in the repository. The CI downloads the two packages named in
``website/data/fonts.json`` from the registry of npm and checks their fingerprints; a preview on a
computer takes the fonts from Google Fonts instead, and downloads nothing here.
"""

from __future__ import annotations

import base64
import hashlib
import io
import json
import tarfile
import urllib.request
from pathlib import Path
from typing import Any

from .config import WEBSITE


class FontError(ValueError):
    """A font that is not the one expected."""


def _packages() -> list[dict[str, Any]]:
    packages = json.loads((WEBSITE / "data" / "fonts.json").read_text(encoding="utf-8"))
    assert isinstance(packages, list)
    return packages


def fetch() -> dict[str, bytes]:
    """The files of the fonts and their licenses, from the packages of npm."""
    files = {}
    for package in _packages():
        request = urllib.request.Request(package["url"], headers={"User-Agent": "site-builder"})
        with urllib.request.urlopen(request, timeout=60) as reply:
            archive = reply.read()
        kind, _, expected = package["integrity"].partition("-")
        found = base64.b64encode(hashlib.new(kind, archive).digest()).decode()
        if found != expected:
            raise FontError(f"{package['url']} is not the package that was expected")
        with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as tar:
            for inside, name in package["files"].items():
                member = tar.extractfile(inside)
                if member is None:
                    raise FontError(f"{package['url']} does not hold {inside}")
                files[name] = member.read()
    return files


def write(out: Path, source: str) -> None:
    """Puts the fonts in the site, from the network or from a folder."""
    names = [name for package in _packages() for name in package["files"].values()]
    if source == "fetch":
        files = fetch()
    else:
        files = {name: (Path(source) / name).read_bytes() for name in names}
    folder = out / "assets" / "fonts"
    folder.mkdir(parents=True)
    for name in names:
        if name.endswith(".woff2") and files[name][:4] != b"wOF2":
            raise FontError(f"{name} is not a font")
        (folder / name).write_bytes(files[name])
