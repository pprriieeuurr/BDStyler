"""Extras facultatifs : épinglage cohérent, et rien d'optionnel n'est chargé au démarrage."""

from __future__ import annotations

import re
import subprocess
import sys
import tomllib
from importlib import metadata
from pathlib import Path
from typing import Any, NamedTuple

import pytest

ROOT = Path(__file__).resolve().parents[2]
PIN = re.compile(r"(?P<name>[A-Za-z0-9_.-]+)==(?P<version>[0-9][A-Za-z0-9.+!_-]*)")
HASHED_LINE = re.compile(
    r"(?P<name>[A-Za-z0-9_.-]+)==(?P<version>[^\s;]+)"
    r"(?:\s*;\s*(?P<marker>.+?))?"
    r"(?P<hashes>(?:\s+--hash=sha256:[0-9a-f]{64})+)"
)
PLATFORM_MARKER = re.compile(r'sys_platform == "(win32|darwin|linux)"')
# Plates-formes où l'on peut fabriquer l'application : une dépendance requise sur l'une d'elles
# doit figurer dans requirements-package.txt (installé avec « --no-deps »).
BUILD_PLATFORMS = ("win32", "darwin", "linux")


class Hashed(NamedTuple):
    version: str
    hashes: int
    marker: str | None


def pyproject() -> dict[str, Any]:
    return tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))


def pinned(specs: list[str]) -> dict[str, str]:
    """``["a==1.0", …]`` → ``{"a": "1.0"}`` ; échoue si une dépendance n'est pas épinglée."""
    result: dict[str, str] = {}
    for spec in specs:
        match = PIN.fullmatch(spec)
        assert match, f"{spec!r} n'est pas épinglée avec « == »"
        result[match["name"]] = match["version"]
    return result


def hash_file(name: str = "requirements-disc.txt") -> dict[str, Hashed]:
    """Fichier d'exigences à empreintes → ``{nom: (version, nombre d'empreintes, marqueur)}``."""
    text = (ROOT / name).read_text(encoding="utf-8")
    logical = re.sub(r"\\\s*\n\s*", " ", text)  # recolle les lignes terminées par « \ »
    entries: dict[str, Hashed] = {}
    for raw in logical.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        match = HASHED_LINE.fullmatch(line)
        assert match, f"ligne sans empreinte SHA-256 : {line!r}"
        entries[match["name"]] = Hashed(
            match["version"], match["hashes"].count("--hash="), match["marker"]
        )
    return entries


def test_extras_are_pinned_to_exact_versions() -> None:
    extras = pyproject()["project"]["optional-dependencies"]
    assert set(extras) >= {"bdmvkit", "udfkit", "disc", "package"}
    assert set(pinned(extras["bdmvkit"])) == {"bdmvkit"}
    assert set(pinned(extras["udfkit"])) == {"udfkit"}
    assert set(pinned(extras["package"])) == {"pyinstaller"}


def test_disc_extra_is_the_union_of_the_two_libraries() -> None:
    extras = pyproject()["project"]["optional-dependencies"]
    assert pinned(extras["disc"]) == {**pinned(extras["bdmvkit"]), **pinned(extras["udfkit"])}


def test_hash_file_matches_the_extras() -> None:
    extras = pyproject()["project"]["optional-dependencies"]
    from_hash_file = hash_file()
    assert {name: pin.version for name, pin in from_hash_file.items()} == pinned(extras["disc"])
    assert all(pin.hashes >= 1 and pin.marker is None for pin in from_hash_file.values())


def test_package_hash_file_pins_the_pyinstaller_of_the_extra() -> None:
    extras = pyproject()["project"]["optional-dependencies"]
    entries = hash_file("requirements-package.txt")
    assert entries["pyinstaller"].version == pinned(extras["package"])["pyinstaller"]
    assert entries["pyinstaller"].marker is None
    for name, pin in entries.items():
        assert pin.hashes >= 2, f"{name} : il faut au moins la roue et l'archive source"
        assert pin.marker is None or PLATFORM_MARKER.fullmatch(pin.marker), pin.marker


def test_package_hash_file_lists_every_dependency_it_needs() -> None:
    """Installée avec « --no-deps », la liste doit être close : chaque dépendance déclarée par un
    paquet listé (métadonnées installées) y figure, à une version qui la satisfait."""
    try:
        metadata.distribution("pyinstaller")
    except metadata.PackageNotFoundError:
        pytest.skip("extra « package » non installé (requirements-package.txt)")
    from packaging.requirements import Requirement  # dépendance de PyInstaller
    from packaging.utils import canonicalize_name

    listed = {
        canonicalize_name(name): pin.version
        for name, pin in hash_file("requirements-package.txt").items()
    }
    checked = 0
    for name in listed:
        try:
            requires = metadata.requires(name) or []
        except metadata.PackageNotFoundError:
            continue  # paquet d'une autre plate-forme (macholib hors macOS)
        for spec in requires:
            requirement = Requirement(spec)
            marker = requirement.marker
            if marker is not None and not any(
                marker.evaluate({"sys_platform": platform, "extra": ""})
                for platform in BUILD_PLATFORMS
            ):
                continue  # extra facultatif, ou ancien Python
            dependency = canonicalize_name(requirement.name)
            assert dependency in listed, f"{name} requiert {spec!r}, absent de la liste"
            assert requirement.specifier.contains(listed[dependency], prereleases=True), (
                f"{name} requiert {spec!r}, la liste épingle {listed[dependency]}"
            )
            checked += 1
    assert checked >= 7


def test_the_optional_packages_are_not_required_dependencies() -> None:
    required = pyproject()["project"]["dependencies"]
    assert not any(re.match(r"(bdmvkit|udfkit|pyinstaller)\b", spec) for spec in required)


def test_the_integration_marker_is_registered() -> None:
    markers = pyproject()["tool"]["pytest"]["ini_options"]["markers"]
    assert any(marker.startswith("integration:") for marker in markers)


def test_importing_the_package_loads_neither_qt_nor_the_optional_libraries() -> None:
    code = (
        "import sys\n"
        "import bdstyler.bdmv, bdstyler.bdmv.bdmvkit_writer, bdstyler.bdmv.ats\n"
        "import bdstyler.encoders.iso, bdstyler.tasks\n"
        "print(','.join(m for m in ('PySide6', 'bdmvkit', 'udfkit') if m in sys.modules))\n"
    )
    done = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, check=True, cwd=ROOT
    )
    assert done.stdout.strip() == ""
