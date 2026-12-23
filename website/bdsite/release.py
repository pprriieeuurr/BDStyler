"""The latest release of BDStyler: its number, its date, and the files to download.

The site never names a version by itself: it asks GitHub for the latest release when it is built
(``--release fetch``), or reads the answer kept in ``website/data/release.json`` for a build
without a network. A file that is missing from a release stops the build: a download page with a
dead link is worse than one that is a day old.
"""

from __future__ import annotations

import json
import os
import re
import urllib.request
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from .config import REPOSITORY

API = REPOSITORY.replace("https://github.com/", "https://api.github.com/repos/")

#: The files of a release: the name that the site gives each of them, and the one it has there.
FILES = {
    "windows-x64-setup": "BDStyler-{version}-windows-x64-setup.exe",
    "windows-x64-portable": "BDStyler-{version}-windows-x64-portable.zip",
    "windows-arm64-setup": "BDStyler-{version}-windows-arm64-setup.exe",
    "windows-arm64-portable": "BDStyler-{version}-windows-arm64-portable.zip",
    "macos-arm64": "BDStyler-{version}-macos-arm64.dmg",
    "macos-x64": "BDStyler-{version}-macos-x64.dmg",
    "linux-x64-deb": "bdstyler_{version}_amd64.deb",
    "linux-x64-archive": "BDStyler-{version}-linux-x64.tar.gz",
    "linux-arm64-deb": "bdstyler_{version}_arm64.deb",
    "linux-arm64-archive": "BDStyler-{version}-linux-arm64.tar.gz",
    "android": "BDStyler-{version}-android-arm64.apk",
    "sums": "SHA256SUMS.txt",
}


class ReleaseError(ValueError):
    """A release that the site cannot offer."""


@dataclass(frozen=True)
class Asset:
    name: str
    url: str
    size: int  # bytes
    sha256: str  # empty when GitHub does not give it

    @property
    def megabytes(self) -> int:
        """The size as GitHub and Windows show it (1,024 bytes make a kilobyte there)."""
        return round(self.size / 2**20)


@dataclass(frozen=True)
class Release:
    version: str
    day: date
    url: str
    files: dict[str, Asset]

    @property
    def minor(self) -> str:
        return ".".join(self.version.split(".")[:2])


def read(answer: dict[str, object]) -> Release:
    """The release that an answer of the API of GitHub describes, checked."""
    tag = str(answer["tag_name"])
    version = tag.removeprefix("v")
    if answer.get("draft") or answer.get("prerelease"):
        raise ReleaseError(f"{tag} is not a stable release")
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        raise ReleaseError(f"{tag} is not the tag of a stable release")
    assets = answer["assets"]
    assert isinstance(assets, list)
    found = {str(asset["name"]): asset for asset in assets}
    files = {}
    for key, pattern in FILES.items():
        name = pattern.format(version=version)
        asset = found.get(name)
        if asset is None:
            raise ReleaseError(f"the release {tag} has no file {name}")
        url = str(asset["browser_download_url"])
        if url != f"{REPOSITORY}/releases/download/{tag}/{name}":
            raise ReleaseError(f"an address that was not expected for {name}: {url}")
        digest = str(asset.get("digest") or "")
        sha256 = digest.removeprefix("sha256:") if digest.startswith("sha256:") else ""
        if sha256 and not re.fullmatch(r"[0-9a-f]{64}", sha256):
            raise ReleaseError(f"a fingerprint that cannot be read for {name}")
        files[key] = Asset(name, url, int(asset["size"]), sha256)
    day = date.fromisoformat(str(answer["published_at"])[:10])
    return Release(version, day, f"{REPOSITORY}/releases/tag/{tag}", files)


def fetch() -> dict[str, object]:
    """What GitHub answers for the latest release (``GITHUB_TOKEN`` raises the limit of calls)."""
    request = urllib.request.Request(
        f"{API}/releases/latest",
        headers={"Accept": "application/vnd.github+json", "User-Agent": "site-builder"},
    )
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        request.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(request, timeout=30) as reply:
        answer = json.load(reply)
    assert isinstance(answer, dict)
    return answer


def slim(answer: dict[str, object]) -> dict[str, object]:
    """The part of the answer that the site needs: what ``data/release.json`` keeps."""
    assets = answer["assets"]
    assert isinstance(assets, list)
    return {
        **{key: answer[key] for key in ("tag_name", "draft", "prerelease", "published_at")},
        "assets": [
            {key: asset.get(key) for key in ("name", "size", "digest", "browser_download_url")}
            for asset in assets
        ],
    }


def load(source: str) -> Release:
    """The release from ``fetch`` (GitHub) or from a file."""
    if source == "fetch":
        return read(fetch())
    return read(json.loads(Path(source).read_text(encoding="utf-8")))
