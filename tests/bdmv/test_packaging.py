"""Pinned versions (extras, constraints.txt, installs of the workflows), and nothing optional
is loaded at startup.
"""

from __future__ import annotations

import re
import subprocess
import sys
import tomllib
from importlib import metadata
from pathlib import Path
from typing import Any, NamedTuple

import pytest
from packaging.requirements import Requirement  # packaging: a dependency of pytest
from packaging.utils import canonicalize_name
from packaging.version import Version

ROOT = Path(__file__).resolve().parents[2]
WORKFLOWS = ROOT / ".github" / "workflows"
PIN = re.compile(r"(?P<name>[A-Za-z0-9_.-]+)==(?P<version>[0-9][A-Za-z0-9.+!_-]*)")
HASHED_LINE = re.compile(
    r"(?P<name>[A-Za-z0-9_.-]+)==(?P<version>[^\s;]+)"
    r"(?:\s*;\s*(?P<marker>.+?))?"
    r"(?P<hashes>(?:\s+--hash=sha256:[0-9a-f]{64})+)"
)
PLATFORM_MARKER = re.compile(r'sys_platform == "(win32|darwin|linux)"')
# Platforms where the application can be built: a dependency required on one of them
# must be in requirements-package.txt (installed with "--no-deps").
BUILD_PLATFORMS = ("win32", "darwin", "linux")


class Hashed(NamedTuple):
    version: str
    hashes: int
    marker: str | None


def pyproject() -> dict[str, Any]:
    return tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))


def pinned(specs: list[str]) -> dict[str, str]:
    """``["a==1.0", …]`` → ``{"a": "1.0"}``; fails if a dependency is not pinned."""
    result: dict[str, str] = {}
    for spec in specs:
        match = PIN.fullmatch(spec)
        assert match, f"{spec!r} is not pinned with '=='"
        result[match["name"]] = match["version"]
    return result


def hash_file(name: str = "requirements-disc.txt") -> dict[str, Hashed]:
    """Requirements file with hashes → ``{name: (version, number of hashes, marker)}``."""
    text = (ROOT / name).read_text(encoding="utf-8")
    logical = re.sub(r"\\\s*\n\s*", " ", text)  # joins the lines that end with a backslash
    entries: dict[str, Hashed] = {}
    for raw in logical.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        match = HASHED_LINE.fullmatch(line)
        assert match, f"line without a SHA-256 hash: {line!r}"
        entries[match["name"]] = Hashed(
            match["version"], match["hashes"].count("--hash="), match["marker"]
        )
    return entries


def qt_requirement() -> Requirement:
    """The requirement of pyproject.toml on Qt for Python."""
    (qt,) = [
        requirement
        for requirement in map(Requirement, pyproject()["project"]["dependencies"])
        if canonicalize_name(requirement.name) == "pyside6"
    ]
    return qt


def constraints(name: str = "constraints.txt") -> dict[str, str]:
    """A constraints file → ``{canonical name: version}``; fails on a line that is not an exact
    pin.
    """
    pins: dict[str, str] = {}
    for raw in (ROOT / name).read_text(encoding="utf-8").splitlines():
        line = raw.partition("#")[0].strip()
        if line:
            match = PIN.fullmatch(line)
            assert match, f"{name}: {line!r} is not pinned with '=='"
            pins[canonicalize_name(match["name"])] = match["version"]
    return pins


def installs_of_bdstyler(workflow: str) -> list[str]:
    """The commands of a workflow that install BDStyler itself (``pip install -e``)."""
    text = (WORKFLOWS / workflow).read_text(encoding="utf-8")
    return [
        line.strip()
        for line in text.splitlines()
        if re.match(r"\s*python -m pip install .*-e ", line)
    ]


def time_limits(workflow: str) -> dict[str, int]:
    """The ``timeout-minutes`` of each job of a workflow."""
    text = (WORKFLOWS / workflow).read_text(encoding="utf-8")
    found = re.findall(
        r"^  ([\w-]+):\n(?:(?!  \S).*\n)*?    timeout-minutes: (\d+)$", text, re.MULTILINE
    )
    return {job: int(minutes) for job, minutes in found}


def matrix_entries(workflow: str = "ci.yml") -> list[dict[str, str]]:
    """The entries of the matrices of a workflow, each written on one line: ``- { key: value,
    … }``.
    """
    text = (WORKFLOWS / workflow).read_text(encoding="utf-8")
    return [
        {key: value.strip('"') for key, value in re.findall(r'(\w+): ("[^"]*"|[^,]+)', line[1])}
        for line in re.finditer(r"^ +- \{ (.+) \}$", text, re.M)
    ]


def linux_qt_packages(workflow: str) -> list[str]:
    """The ``LINUX_QT_PACKAGES`` list of a workflow (a folded ``>-`` block)."""
    text = (WORKFLOWS / workflow).read_text(encoding="utf-8")
    match = re.search(r"^( *)LINUX_QT_PACKAGES: >-\n((?:\1 +\S.*\n)+)", text, re.M)
    assert match, f"{workflow}: no LINUX_QT_PACKAGES list"
    return match[2].split()


@pytest.mark.parametrize("workflow", ["ci.yml", "latest.yml"])
def test_a_failed_update_of_the_package_lists_never_skips_an_installation(workflow: str) -> None:
    """Under errexit the first half of ``a && b`` may fail without stopping the step: written
    ``apt-get update && apt-get install``, the installation of the Qt libraries was skipped
    without a word on the day a source of the machine that BDStyler does not use refused the
    update (2026-12-12), and the tests failed further on, for want of ``libEGL``.
    """
    text = (WORKFLOWS / workflow).read_text(encoding="utf-8")
    commands = [line.strip() for line in text.splitlines() if not line.lstrip().startswith("#")]
    updates = [line for line in commands if "apt-get update" in line]
    assert updates, workflow
    for line in updates:
        assert "&&" not in line, line
    # On a machine of GitHub, whose sources are not all ours, a failed update is a warning; the
    # installation that follows it is what succeeds or fails.
    hosted = [line for line in updates if line.startswith("sudo ")]
    assert hosted, workflow
    for line in hosted:
        assert re.fullmatch(r'sudo apt-get update -qq \|\| echo "::warning::[^"]+"', line), line
    for line in commands:
        if "apt-get install" in line:
            assert "||" not in line and not line.startswith("run:"), line


def test_extras_are_pinned_to_exact_versions() -> None:
    extras = pyproject()["project"]["optional-dependencies"]
    assert set(extras) >= {"bdmvkit", "udfkit", "disc", "package", "dev"}
    assert set(pinned(extras["bdmvkit"])) == {"bdmvkit"}
    assert set(pinned(extras["udfkit"])) == {"udfkit"}
    assert set(pinned(extras["package"])) == {"pyinstaller"}
    assert set(pinned(extras["dev"])) == {"pytest", "ruff", "mypy"}  # the versions of the CI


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
        assert pin.hashes >= 2, f"{name}: at least the wheel and the source archive are needed"
        assert pin.marker is None or PLATFORM_MARKER.fullmatch(pin.marker), pin.marker


def test_package_hash_file_lists_every_dependency_it_needs() -> None:
    """Installed with "--no-deps", the list must be closed: each dependency declared by a
    listed package (installed metadata) is in it, at a version that satisfies it.
    """
    try:
        metadata.distribution("pyinstaller")
    except metadata.PackageNotFoundError:
        pytest.skip("'package' extra not installed (requirements-package.txt)")
    listed = {
        canonicalize_name(name): pin.version
        for name, pin in hash_file("requirements-package.txt").items()
    }
    checked = 0
    for name in listed:
        try:
            requires = metadata.requires(name) or []
        except metadata.PackageNotFoundError:
            continue  # package of another platform (macholib outside macOS)
        for spec in requires:
            requirement = Requirement(spec)
            marker = requirement.marker
            if marker is not None and not any(
                marker.evaluate({"sys_platform": platform, "extra": ""})
                for platform in BUILD_PLATFORMS
            ):
                continue  # optional extra, or old Python
            dependency = canonicalize_name(requirement.name)
            assert dependency in listed, f"{name} requires {spec!r}, missing from the list"
            assert requirement.specifier.contains(listed[dependency], prereleases=True), (
                f"{name} requires {spec!r}, the list pins {listed[dependency]}"
            )
            checked += 1
    assert checked >= 7


def test_constraints_pin_qt_at_a_version_that_the_package_accepts() -> None:
    pins = constraints()
    assert set(pins) == {"pyside6"}  # its other distributions follow it (next test)
    qt = qt_requirement()
    assert qt.specifier.contains(pins["pyside6"]), f"{qt} excludes {pins['pyside6']}"


def test_the_ci_tries_the_oldest_qt_that_the_package_accepts() -> None:
    """constraints-oldest.txt pins the floor of pyproject.toml, and the CI installs it for the
    tests with the oldest Python (the one entry of the matrices that names this file).
    """
    floors = [spec.version for spec in qt_requirement().specifier if spec.operator == ">="]
    assert len(floors) == 1, qt_requirement()
    pins = constraints("constraints-oldest.txt")
    assert set(pins) == {"pyside6"}
    assert Version(pins["pyside6"]) == Version(floors[0])
    (entry,) = [
        entry for entry in matrix_entries() if entry["constraints"] == "constraints-oldest.txt"
    ]
    assert "system" in entry, entry  # an entry of the tests
    assert pyproject()["project"]["requires-python"] == f">={entry['python']}"


def test_the_macos_applications_keep_a_qt_that_accepts_macos_13() -> None:
    """constraints-macos.txt pins a Qt for Python older than 6.12.0, whose macOS wheels ask for
    macOS 14 (tools/build_app.py checks what the installed wheel says); the floor of
    pyproject.toml cannot be above what an application ships.
    """
    pins = constraints("constraints-macos.txt")
    assert set(pins) == {"pyside6"}
    assert Version(pins["pyside6"]) < Version("6.12")
    qt = qt_requirement()
    assert qt.specifier.contains(pins["pyside6"]), f"{qt} excludes {pins['pyside6']}"


def test_what_the_ci_tests_on_macos_is_what_it_ships() -> None:
    """The tests on macOS, both macOS applications and one run of mypy take the same Qt
    (constraints-macos.txt) and the same Python, the newest that this Qt accepts; nothing else
    takes them.
    """
    entries = matrix_entries()
    on_macos = [entry for entry in entries if entry.get("os", "").startswith("macos-")]
    assert {entry.get("target", "tests") for entry in on_macos} == {
        "tests",
        "macos-arm64",
        "macos-x64",
    }
    with_its_qt = [entry for entry in entries if entry["constraints"] == "constraints-macos.txt"]
    assert all(entry in with_its_qt for entry in on_macos), on_macos
    (typing,) = [entry for entry in with_its_qt if entry not in on_macos]  # the stubs of this Qt
    assert "os" not in typing and "target" not in typing, typing
    (python,) = {entry["python"] for entry in with_its_qt}
    assert all(entry["python"] != python for entry in entries if entry not in with_its_qt)
    # Qt for Python tells the Pythons that it accepts: checked where it is the installed one.
    if Version(metadata.version("PySide6")) == Version(
        constraints("constraints-macos.txt")["pyside6"]
    ):
        accepted = metadata.metadata("PySide6")["Requires-Python"]
        assert Requirement(f"python{accepted}").specifier.contains(f"{python}.0"), accepted
        newer = f"3.{int(python.partition('.')[2]) + 1}.0"
        assert not Requirement(f"python{accepted}").specifier.contains(newer), accepted


def test_qt_requires_its_other_distributions_at_exact_versions() -> None:
    """What makes one line of constraints.txt enough: the installed PySide6 requires its other
    distributions at exact versions, and so do they, down to shiboken6.
    """
    found: set[str] = set()
    pending = ["pyside6"]
    while pending:
        for spec in metadata.requires(pending.pop()) or []:
            requirement = Requirement(spec)
            name = canonicalize_name(requirement.name)
            marker = requirement.marker
            if not name.startswith(("pyside6", "shiboken6")) or (
                marker is not None and not marker.evaluate({"extra": ""})
            ):
                continue  # tomli for old Pythons; examples and generator of the "full" extra
            operators = [specifier.operator for specifier in requirement.specifier]
            assert operators == ["=="], f"{spec!r} is not an exact version"
            if name not in found:
                found.add(name)
                pending.append(name)
    # BDStyler imports QtCore, QtGui and QtWidgets: PySide6_Essentials, over shiboken6.
    assert {"pyside6-essentials", "shiboken6"} <= found, found


def test_the_ci_installs_the_pinned_qt_and_the_tools_of_the_dev_extra() -> None:
    installs = installs_of_bdstyler("ci.yml")
    assert len(installs) == 4, installs  # tests, tests-ffmpeg, typing, app
    # Each install names a constraints file: its own, or the one of its entry of the matrix.
    files = [line.rpartition(" -c ")[2] for line in installs]
    assert sorted(files) == ["${{ matrix.constraints }}"] * 3 + ["constraints.txt"], installs
    entries = matrix_entries()
    assert len(entries) == 12, entries  # tests: 4, typing: 2, applications: 6
    assert all(re.fullmatch(r"3\.\d+", entry["python"]) for entry in entries), entries
    assert {entry["constraints"] for entry in entries} == {
        "constraints.txt",
        "constraints-oldest.txt",
        "constraints-macos.txt",
    }
    text = (WORKFLOWS / "ci.yml").read_text(encoding="utf-8")
    assert text.count('python-version: "') == 2, "tests-ffmpeg and android name their Python"
    assert text.count("python-version: ${{ matrix.python }}") == 3
    assert not re.search(r"\b(pytest|ruff|mypy)==", text)  # their versions: the "dev" extra
    assert 'BDSTYLER_REQUIRE_INTEGRATION: "1"' in text  # tests/integration/test_required_tools.py


def test_the_latest_versions_workflow_installs_without_the_constraints() -> None:
    installs = installs_of_bdstyler("latest.yml")
    assert len(installs) >= 2, installs  # tests, typing
    assert not any("constraints" in line for line in installs), installs
    assert linux_qt_packages("latest.yml") == linux_qt_packages("ci.yml")


def test_the_latest_versions_workflow_has_the_time_that_the_ci_gives_the_same_tests() -> None:
    # Its limit had stayed at 30 minutes while the tests grew: it was cut every week.
    ci, latest = time_limits("ci.yml"), time_limits("latest.yml")
    assert latest["tests"] >= max(ci["tests"], ci["tests-ffmpeg"])
    assert latest["typing"] >= ci["typing"]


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
        "import bdstyler.bdmv.video_chain, bdstyler.bdmv.rate_conversion\n"
        "import bdstyler.bdmv.field_coding, bdstyler.bdmv.copy_rules, bdstyler.bdmv.video_copy\n"
        "import bdstyler.encoders.iso, bdstyler.tasks\n"
        "print(','.join(m for m in ('PySide6', 'bdmvkit', 'udfkit') if m in sys.modules))\n"
    )
    done = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, check=True, cwd=ROOT
    )
    assert done.stdout.strip() == ""
