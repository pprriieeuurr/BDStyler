"""Builds BDStyler as a standalone application with PyInstaller, then checks it.

    python tools/build_app.py [--out FOLDER] [--work FOLDER] [--no-self-test]

Prerequisites, installed with their hashes:

    python -m pip install --require-hashes --no-deps -r requirements-disc.txt
    python -m pip install --require-hashes --no-deps -r requirements-package.txt

Steps:

1. **prerequisites**: PyInstaller, bdmvkit and udfkit at the versions pinned in pyproject.toml,
   and complete (no installed file has disappeared since);
2. **icon and version resource**: ``BDStyler.ico`` and the version resource of ``BDStyler.exe``
   (Windows), ``BDStyler.icns`` (macOS), painted by Qt (``gui/icon.py``);
3. **PyInstaller**: a windowed application in a folder rather than a single file: immediate
   startup, and the Qt libraries stay separate, replaceable files. Next to it, ``bdstyler-cli``,
   the command line (``bdstyler/cli.py``): a console program, which the windowed executable of
   Windows cannot be; both share the libraries of the folder (a spec file written in the work
   folder). ``dist/BDStyler/`` (``BDStyler.exe`` and ``bdstyler-cli.exe``, or ``BDStyler`` and
   ``bdstyler-cli``, and ``_internal/``) on Windows and Linux, the ``dist/BDStyler.app`` bundle
   on macOS (both in ``Contents/MacOS``);
4. **licenses**: ``licences/`` (in ``Contents/Resources`` on macOS) receives BDStyler's license,
   the texts shipped by each embedded component, the LGPL and GPL texts under which Qt is used
   and, on Linux, the copyright files of the system libraries that PyInstaller copied, with a
   ``README.txt`` inventory that reports what is missing. On macOS, ``Info.plist`` then receives
   the version and the oldest macOS that the wheel of Qt accepts, and the bundle is signed again
   (ad hoc signature, without an Apple identity);
5. **checks**: expected files (both executables, Qt platform plugins, catalog of each
   interface language and the matching Qt translations, metadata of the libraries; on macOS,
   the signature, and that neither ``Info.plist`` nor any program or library of the bundle asks
   for a newer macOS than ``MACOS_MINIMUM``), then ``BDStyler --self-test`` actually started
   (``gui/self_test.py``): modules loaded
   on demand, image plugins, readable catalogs, main window, templates, embedded versions,
   native Qt platform; then ``bdstyler-cli``: its version, and an empty project that
   ``validate`` and ``compile`` must refuse, ``compile`` after starting Qt without a window and
   finding fonts.

The ``src/bdstyler/locale/<language>.po`` catalogs are copied as they are into
``bdstyler/locale``: the application reads them at startup (``bdstyler/i18n.py``).

ffmpeg is not embedded: the user installs it and points to it in Edit → Preferences. The
application only works on the system and architecture that built it (Windows ARM64 → Windows
ARM64), on Linux with a C library at least as recent as the build machine's. It is not signed
with a publisher identity: SmartScreen, Smart App Control or Gatekeeper may block it. On Linux
without a display (DISPLAY, WAYLAND_DISPLAY), the self-test runs on Qt's "offscreen" platform and
the native platform is not checked: ``xvfb-run`` gives it one.

``--installed EXECUTABLE`` builds nothing: it starts the self-test of an application installed
from a package, and the ``bdstyler-cli`` next to it, and judges them like those of a built
application; ``--judge REPORT`` judges a report written elsewhere (in a container, for
example).

Return codes: 0 built and checked; 1 built, but a check fails; 2 nothing built (prerequisites,
PyInstaller); 3 built, but the self-test could not run. With ``--installed`` or ``--judge``:
0 checked, 1 a check fails, 3 no report.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import os
import platform
import plistlib
import re
import shutil
import struct
import subprocess
import sys
import time
import tomllib
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from importlib import metadata
from pathlib import Path
from typing import Any

from bdstyler import __version__, i18n
from bdstyler.cli import PROBLEMS
from bdstyler.cli import PROGRAM as CLI_NAME
from bdstyler.core.project_io import save_project
from bdstyler.core.settings import Settings, write_settings
from bdstyler.files import remove_tree
from bdstyler.gui.app import SELF_TEST_OPTION
from bdstyler.gui.qt_utils import QT_SOURCE_LANGUAGE
from bdstyler.gui.self_test import DISC_DISTRIBUTIONS, REPORT_FORMAT
from bdstyler.models import Project

ROOT = Path(__file__).resolve().parent.parent
ENTRY = ROOT / "src" / "bdstyler" / "__main__.py"
CLI_ENTRY = ROOT / "src" / "bdstyler" / "cli.py"
APP_NAME = "BDStyler"
COPYRIGHT = "Copyright © 2026 the BDStyler authors"
PROJECT_URL = "https://github.com/pprriieeuurr/BDStyler"
#: Identifier of the macOS bundle: the reverse domain name of the project's home.
BUNDLE_ID = "io.github.pprriieeuurr.bdstyler"
#: Types of the project files (a JSON text) and of the template files (a ZIP archive) for
#: macOS, which the bundle declares and opens.
PROJECT_TYPE_ID = f"{BUNDLE_ID}.project"
PROJECT_EXTENSION = "bdstyler"
TEMPLATE_TYPE_ID = f"{BUNDLE_ID}.template"
TEMPLATE_EXTENSION = "bdtemplate"
CONTENTS = "_internal"  # dependencies, next to the executable (PyInstaller ≥ 6)
#: What each executable is, in its version resource (Windows).
DESCRIPTIONS = {APP_NAME: "Blu-ray authoring", CLI_NAME: "command line"}
LICENCES = "licences"
#: Translation catalogs (``<language>.po``) and their place in the application, as in the package.
LOCALE_SOURCE = ROOT / "src" / "bdstyler" / "locale"
LOCALE_TARGET = "bdstyler/locale"
#: Qt platform plugin that the application must embed, per system.
PLATFORM_PLUGINS = {"win32": "qwindows.dll", "darwin": "libqcocoa.dylib", "linux": "libqxcb.so"}
#: Qt platform plugin of bdstyler-cli, which draws without a display (``cli._start_qt``):
#: "offscreen", but on Windows, whose native platform shows nothing as long as no window opens.
OFFSCREEN_PLUGINS = {"darwin": "libqoffscreen.dylib", "linux": "libqoffscreen.so"}
#: Qt platforms that the self-test may report, per system: the real ones, never "offscreen".
NATIVE_PLATFORMS = {"win32": ("windows",), "darwin": ("cocoa",), "linux": ("xcb", "wayland")}
#: Embedded components whose license texts are copied (along with Python's).
LICENSED_COMPONENTS = ("PySide6_Essentials", "shiboken6", *DISC_DISTRIBUTIONS, "pyinstaller")
#: Qt for Python, used under the LGPL v3: its packages only ship a pointer to Qt's commercial
#: license, so the application receives the LGPL v3 and the GPL v3 that it completes.
QT_COMPONENTS = ("PySide6_Essentials", "shiboken6")
QT_LICENCE_TEXTS = {
    "LGPL-3.0.txt": ROOT / "packaging" / "licenses" / "LGPL-3.0.txt",
    "GPL-3.0.txt": ROOT / "LICENSE",
}
SELF_TEST_TIMEOUT = 120.0
#: Why bdstyler-cli refuses an empty project, in French (the Preferences of its check).
EMPTY_PROJECT_ERROR = "Le projet ne contient aucun titre à graver."
_LICENCE_NAME = re.compile(r"(licen[cs]e|copying|notice|authors)", re.IGNORECASE)
_GPL_TEXT = re.compile(r"GNU (LESSER |AFFERO )?GENERAL PUBLIC LICENSE")
_MACOS_TAG = re.compile(r"macosx_(\d+)_(\d+)_")
#: The oldest macOS that the applications must accept: the one that the README and the user
#: guides promise. What decides is the Qt for Python of constraints-macos.txt, whose wheels ask
#: for macOS 14 from 6.12.0 on; a check of the build ("oldest macOS") fails above it.
MACOS_MINIMUM = (13, 0)
#: Mach-O files (programs, libraries, plugins): byte order and header size per magic number.
_MACHO_MAGICS = {
    b"\xcf\xfa\xed\xfe": ("<", 32),  # 64 bits, as arm64 and x86_64 write it
    b"\xce\xfa\xed\xfe": ("<", 28),
    b"\xfe\xed\xfa\xcf": (">", 32),
    b"\xfe\xed\xfa\xce": (">", 28),
}
#: Files of several architectures ("universal"): the format of an entry of their table (the
#: processor, where its image starts and its length, its alignment).
_FAT_MAGICS = {b"\xca\xfe\xba\xbe": ">8xII4x", b"\xca\xfe\xba\xbf": ">8xQQ8x"}
_LC_VERSION_MIN_MACOSX = 0x24  # the oldest macOS of an image, before Xcode 10
_LC_BUILD_VERSION = 0x32  # since: the platform and its oldest version
_PLATFORM_MACOS = 1
#: The bindings of Qt for Python (not the libraries of Qt, which they call). Their headers ask
#: for a newer macOS than their wheel promises: 15.0 in 6.11.3, whose wheel and Qt libraries say
#: 13.0; 26.0 in 6.12.1, whose wheel says 14.0 and which the macOS 15 of the CI loads all the
#: same. macOS does not refuse a library for that number, and those of 6.11.3 take nothing from
#: the system that macOS 13 lacks (their imports, read on 2026-12-11): for them, the "oldest
#: macOS" check trusts the tag of the wheel.
_QT_BINDING = re.compile(
    r"(Qt\w+|Shiboken)\.abi3\.so|lib(pyside6\w*|shiboken6)\.abi3\.[\d.]+dylib|libPySidePlugin\.dylib"
)
_DPKG_FORMAT = "${Version}\t${source:Package} ${source:Version}"
#: Start refused by Windows: antivirus (225, 226), software restriction policy (1260), system
#: integrity — Smart App Control, WDAC (ERROR_SYSTEM_INTEGRITY_*, 4550 to 4589).
_REFUSED_BY_WINDOWS = frozenset({225, 226, 1260, *range(4550, 4590)})

Runner = Callable[..., subprocess.CompletedProcess[str]]


class BuildError(RuntimeError):
    """The build cannot go on; the message says why."""


@dataclass(frozen=True)
class Check:
    name: str
    ok: bool
    detail: str


@dataclass(frozen=True)
class SelfCheck:
    """Start of the self-test: the report, or why it is missing."""

    report: dict[str, Any] | None
    problem: str | None = None
    refused: bool = False  # Windows refused to start the executable


@dataclass(frozen=True)
class SystemLibrary:
    """A library of the build machine that PyInstaller copied into the application (Linux)."""

    name: str  # file name in the application
    package: str = ""  # Debian package that installed it; empty: origin unknown
    version: str = ""
    source: str = ""  # source package and its version
    copyright: Path | None = None  # /usr/share/doc/<package>/copyright


# --------------------------------------------------------------------------- #
# Layout of the application, per system
# --------------------------------------------------------------------------- #
def executable_name(system: str = sys.platform) -> str:
    return f"{APP_NAME}.exe" if system == "win32" else APP_NAME


def app_path(out: Path, system: str = sys.platform) -> Path:
    """The application built in ``out``: ``BDStyler.app`` bundle on macOS, folder elsewhere."""
    return out / (f"{APP_NAME}.app" if system == "darwin" else APP_NAME)


def executable_path(app: Path, system: str = sys.platform) -> Path:
    if system == "darwin":
        return app / "Contents" / "MacOS" / APP_NAME
    return app / executable_name(system)


def cli_executable_name(system: str = sys.platform) -> str:
    return f"{CLI_NAME}.exe" if system == "win32" else CLI_NAME


def cli_executable_path(app: Path, system: str = sys.platform) -> Path:
    """``bdstyler-cli``, next to the executable of the application."""
    return executable_path(app, system).with_name(cli_executable_name(system))


def runtime_dir(app: Path, system: str = sys.platform) -> Path:
    """Where the application finds its modules and data (``sys._MEIPASS``)."""
    return app / "Contents" / "Frameworks" if system == "darwin" else app / CONTENTS


def licences_dir(app: Path, system: str = sys.platform) -> Path:
    """``licences/`` next to the executable; in ``Contents/Resources`` in a macOS bundle."""
    return (app / "Contents" / "Resources" if system == "darwin" else app) / LICENCES


def previous_outputs(out: Path, system: str = sys.platform) -> list[tuple[Path, str]]:
    """What PyInstaller replaces in ``out``, with the folder that proves it built it: the
    ``BDStyler`` folder, and on macOS the ``BDStyler.app`` bundle made from it.
    """
    outputs = [(out / APP_NAME, CONTENTS)]
    if system == "darwin":
        outputs.append((app_path(out, system), "Contents"))
    return outputs


# --------------------------------------------------------------------------- #
# Prerequisites
# --------------------------------------------------------------------------- #
def pyproject_pins(extra: str) -> dict[str, str]:
    """Exact versions of a pyproject.toml extra: ``{"name": "version"}``."""
    data = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    pins: dict[str, str] = {}
    for spec in data["project"]["optional-dependencies"][extra]:
        name, separator, version = spec.partition("==")
        if not separator:
            raise BuildError(f"'{spec}' (extra '{extra}') is not pinned with '=='.")
        pins[name.strip()] = version.strip()
    return pins


def required_versions() -> dict[str, str]:
    """PyInstaller ("package" extra) and the disc libraries ("disc" extra)."""
    return {**pyproject_pins("package"), **pyproject_pins("disc")}


def installed_version(name: str) -> str | None:
    try:
        return metadata.version(name)
    except metadata.PackageNotFoundError:
        return None


def missing_files(name: str) -> list[str]:
    """Installed files of a distribution that are gone from the disk, according to its RECORD.

    ``Distribution.files`` is not enough: depending on the Python version, it omits the files
    that are gone (seen with Python 3.15; 3.11 still lists them).
    """
    distribution = metadata.distribution(name)
    record = distribution.read_text("RECORD") or ""
    base = Path(str(distribution.locate_file("")))
    rows = csv.reader(io.StringIO(record))
    return [row[0] for row in rows if row and not (base / row[0]).exists()]


def check_prerequisites(pins: Mapping[str, str]) -> None:
    problems = []
    damaged = False
    for name, wanted in pins.items():
        found = installed_version(name)
        if found != wanted:
            state = "missing" if found is None else f"{found} installed"
            problems.append(f"{name} {wanted} expected, {state}")
            continue
        lost = missing_files(name)
        if lost:
            damaged = True
            problems.append(
                f"{name} {found} incomplete: {len(lost)} file(s) gone since "
                f"the installation, including {lost[0]}"
            )
    if problems:
        reinstall = " --force-reinstall" if damaged else ""
        raise BuildError(
            "; ".join(problems) + ". Install them with their hashes: python -m pip install"
            f"{reinstall} --require-hashes --no-deps -r requirements-disc.txt"
            " -r requirements-package.txt"
        )


def check_target(folder: Path, marker: str = CONTENTS) -> None:
    """PyInstaller replaces ``folder``: refuse if it is not an application already built
    (recognised by its ``marker`` subfolder).
    """
    if folder.is_dir() and any(folder.iterdir()) and not (folder / marker).is_dir():
        raise BuildError(
            f"'{folder}' exists and does not contain a built application: PyInstaller "
            "would erase it. Choose another folder with --out."
        )


def clear_previous_build(*folders: Path) -> None:
    """Erases the work and the application of a previous build, before PyInstaller.

    PyInstaller erases them itself (``--clean``, ``--noconfirm``), but fails on a folder
    marked "read-only" — some Windows profiles mark all the folders of Documents that way:
    the second build stopped on "Access denied".
    """
    for folder in folders:
        try:
            remove_tree(folder)
        except OSError as exc:
            raise BuildError(f"cannot erase '{folder}' (application still open?): {exc}") from exc


# --------------------------------------------------------------------------- #
# Icon, version resource, PyInstaller
# --------------------------------------------------------------------------- #
def version_numbers(version: str) -> tuple[int, int, int, int]:
    """``0.1.0.dev0`` → (0, 1, 0, 0): the four numbers of a Windows version resource."""
    match = re.match(r"(\d+)(?:\.(\d+))?(?:\.(\d+))?(?:\.(\d+))?", version)
    if match is None:
        raise BuildError(f"Unreadable version: '{version}'.")
    major, minor, micro, build = (int(part or 0) for part in match.groups())
    if max(major, minor, micro, build) > 0xFFFF:
        raise BuildError(f"Version '{version}': each number must stay below 65,536.")
    return major, minor, micro, build


def version_resource(version: str, name: str = APP_NAME) -> str:
    """Version resource of the Windows executable ``name`` (``BDStyler`` or ``bdstyler-cli``), in
    PyInstaller's ``--version-file`` format.
    """
    numbers = version_numbers(version)
    flags = 0x2 if re.search(r"[A-Za-z]", version) else 0x0  # VS_FF_PRERELEASE: dev, a, b, rc
    strings = {
        "CompanyName": APP_NAME,
        "FileDescription": f"{APP_NAME} — {DESCRIPTIONS[name]}",
        "FileVersion": version,
        "InternalName": name,
        "LegalCopyright": f"{COPYRIGHT}. GNU GPL v3 or later.",
        "OriginalFilename": f"{name}.exe",
        "ProductName": APP_NAME,
        "ProductVersion": version,
    }
    table = "".join(
        f"\n        StringStruct({key!r}, {value!r})," for key, value in strings.items()
    )
    return (
        f"# Version resource of {name}.exe, written by tools/build_app.py (UTF-8).\n"
        "VSVersionInfo(\n"
        f"  ffi=FixedFileInfo(filevers={numbers}, prodvers={numbers}, mask=0x3F,\n"
        f"    flags={flags:#x}, OS=0x40004, fileType=0x1, subtype=0x0, date=(0, 0)),\n"
        "  kids=[\n"
        f"    StringFileInfo([StringTable('040904B0', [{table}\n    ])]),\n"
        "    VarFileInfo([VarStruct('Translation', [0x0409, 1200])]),\n"  # English (US), UTF-16
        "  ],\n"
        ")\n"
    )


def write_resources(
    work: Path, *, system: str = sys.platform
) -> tuple[Path | None, dict[str, Path]]:
    """Icon of the application and version resources of its executables (by name): ``.ico`` and
    version resources on Windows, ``.icns`` on macOS; nothing on Linux (the icon of its menus
    comes with the packages, ``tools/package_app.py``).
    """
    if system not in ("win32", "darwin"):
        return None, {}
    from PySide6.QtGui import QGuiApplication

    from bdstyler.gui.icon import icns_bytes, ico_bytes

    app = QGuiApplication.instance() or QGuiApplication([APP_NAME, "-platform", "offscreen"])
    assert app is not None
    if system == "darwin":
        icon = work / f"{APP_NAME}.icns"
        icon.write_bytes(icns_bytes())
        return icon, {}
    icon = work / f"{APP_NAME}.ico"
    icon.write_bytes(ico_bytes())
    versions: dict[str, Path] = {}
    for name in DESCRIPTIONS:
        versions[name] = work / f"version-{name}.txt"
        versions[name].write_text(version_resource(__version__, name), encoding="utf-8")
    return icon, versions


#: Spec file of the application, completed by :func:`pyinstaller_spec`: the options that
#: ``pyi-makespec`` writes for a windowed application in a folder, for each executable.
_SPEC = """\
# {app} and {cli} in one folder, sharing its libraries: written by tools/build_app.py.
from PyInstaller.utils.hooks import collect_submodules, copy_metadata

datas = {datas!r}
hiddenimports = []
for distribution in {distributions!r}:
    hiddenimports += collect_submodules(distribution)  # only imported at compile time
    datas += copy_metadata(distribution)  # versions, licenses


def program(script, name, console, version):
    analysis = Analysis(
        [script], pathex={pathex!r}, binaries=[], datas=datas, hiddenimports=hiddenimports,
        hookspath=[], hooksconfig={{}}, runtime_hooks=[], excludes=[], noarchive=False, optimize=0,
    )
    executable = EXE(
        PYZ(analysis.pure), analysis.scripts, [], exclude_binaries=True, name=name, debug=False,
        bootloader_ignore_signals=False, strip=False, upx=True, console=console,
        disable_windowed_traceback=False, argv_emulation=False, target_arch=None,
        codesign_identity=None, entitlements_file=None, contents_directory={contents!r},
        icon={exe_icon!r}, version=version,
    )
    return [executable, analysis.binaries, analysis.datas]


# The application first: COLLECT and BUNDLE take it for the main executable.
coll = COLLECT(
    *program({entry!r}, {app!r}, False, {app_version!r}),
    *program({cli_entry!r}, {cli!r}, True, {cli_version!r}),
    strip=False, upx=True, upx_exclude=[], name={app!r},
)
"""
_BUNDLE = "app = BUNDLE(coll, name={name!r}, icon={icon!r}, bundle_identifier={identifier!r})\n"


def pyinstaller_spec(
    *,
    icon: Path | None = None,
    versions: Mapping[str, Path] | None = None,
    system: str = sys.platform,
) -> str:
    """Spec file of the application: ``BDStyler``, windowed, and ``bdstyler-cli``, a console
    program, in one folder whose libraries they share; the ``BDStyler.app`` bundle on macOS.

    bdmvkit and udfkit are only imported at compile time: PyInstaller would not see them on
    its own. Their metadata follow (versions, licenses), and the catalogs, data that
    PyInstaller does not see either.
    """
    versions = versions or {}

    def text(path: Path | None) -> str | None:
        return None if path is None else str(path)

    spec = _SPEC.format(
        app=APP_NAME,
        cli=CLI_NAME,
        datas=[(str(catalog), LOCALE_TARGET) for catalog in catalogs()],
        distributions=list(DISC_DISTRIBUTIONS),
        pathex=[str(ROOT / "src")],
        contents=CONTENTS,
        exe_icon=None if icon is None else [str(icon)],
        entry=str(ENTRY),
        app_version=text(versions.get(APP_NAME)),
        cli_entry=str(CLI_ENTRY),
        cli_version=text(versions.get(CLI_NAME)),
    )
    if system == "darwin":
        spec += _BUNDLE.format(name=f"{APP_NAME}.app", icon=text(icon), identifier=BUNDLE_ID)
    return spec


def pyinstaller_arguments(*, spec: Path, dist: Path, work: Path) -> list[str]:
    """PyInstaller arguments: the spec file, a clean build, the output folders."""
    return [
        "--noconfirm",
        "--clean",
        "--log-level", "WARN",
        "--distpath", str(dist),
        "--workpath", str(work),
        str(spec),
    ]  # fmt: skip


def catalogs(locale: Path = LOCALE_SOURCE) -> list[Path]:
    """Catalogs of the interface languages; French, the language of the code, needs none."""
    return sorted(locale.glob("*.po"))


def interface_languages(locale: Path = LOCALE_SOURCE) -> tuple[str, ...]:
    """Languages of the interface: those of the built application, French included."""
    return i18n.available_languages(locale)


def run_pyinstaller(arguments: Sequence[str], log: Path, *, timeout: float = 3600) -> list[str]:
    """Runs PyInstaller; returns its warnings (full log in ``log``)."""
    command = [sys.executable, "-m", "PyInstaller", *arguments]
    try:
        done = subprocess.run(
            command, capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=timeout, check=False, cwd=ROOT,
        )  # fmt: skip
    except subprocess.TimeoutExpired as exc:
        raise BuildError(f"PyInstaller did not finish in {timeout:.0f} s.") from exc
    output = done.stdout + done.stderr
    log.write_text(output, encoding="utf-8")
    if done.returncode != 0:
        raise BuildError(
            f"PyInstaller failed (code {done.returncode}), log: {log}\n" + output.strip()[-1500:]
        )
    return [line.strip() for line in output.splitlines() if "WARNING" in line or "ERROR" in line]


# --------------------------------------------------------------------------- #
# macOS bundle: Info.plist and signature
# --------------------------------------------------------------------------- #
def minimum_macos(tags: Iterable[str]) -> str | None:
    """Oldest macOS that wheels tagged ``tags`` accept (``macosx_14_0_universal2`` → "14.0")."""
    versions = [
        (int(match[1]), int(match[2])) for tag in tags for match in _MACOS_TAG.finditer(tag)
    ]
    return "{}.{}".format(*max(versions)) if versions else None


def _image_minimum(file: io.BufferedReader, start: int) -> tuple[int, int] | None:
    """The oldest macOS of the Mach-O image that starts at ``start`` of ``file``."""
    file.seek(start)
    header = file.read(32)
    layout = _MACHO_MAGICS.get(header[:4])
    if layout is None or len(header) < 28:
        return None
    order, size = layout
    count, total = struct.unpack_from(f"{order}II", header, 16)
    file.seek(start + size)
    commands = file.read(min(total, 1 << 20))
    position = 0
    for _ in range(count):
        if position + 16 > len(commands):
            break
        command, length, first, second = struct.unpack_from(f"{order}IIII", commands, position)
        if length < 8:
            break
        # A version: major on 16 bits, then minor and patch on 8 bits each.
        if command == _LC_BUILD_VERSION and first == _PLATFORM_MACOS:
            return second >> 16, second >> 8 & 0xFF
        if command == _LC_VERSION_MIN_MACOSX:
            return first >> 16, first >> 8 & 0xFF
        position += length
    return None


def macho_minimum(path: Path) -> tuple[int, int] | None:
    """The oldest macOS that a program, a library or a plugin accepts, as its Mach-O header says
    (what ``vtool -show-build`` shows); of a universal file, the newest of what its
    architectures ask. ``None``: not such a file, or it does not say.
    """
    try:
        with path.open("rb") as file:
            magic = file.read(4)
            if magic in _MACHO_MAGICS:
                return _image_minimum(file, 0)
            entry = _FAT_MAGICS.get(magic)
            if entry is None:
                return None
            (count,) = struct.unpack(">I", file.read(4).ljust(4, b"\0"))
            if not 0 < count <= 16:  # a compiled Java class starts with the same four bytes
                return None
            table = file.read(count * struct.calcsize(entry))
            found = [
                _image_minimum(file, offset) for offset, _length in struct.iter_unpack(entry, table)
            ]
    except (OSError, struct.error):
        return None
    return max((minimum for minimum in found if minimum is not None), default=None)


def macos_check(
    app: Path, declared: str | None, *, promised: tuple[int, int] = MACOS_MINIMUM
) -> Check:
    """Nothing in the bundle asks for a newer macOS than ``promised``: neither ``Info.plist``
    (``declared``, its ``LSMinimumSystemVersion``: the tag of the wheel of Qt) nor one of its
    programs and libraries, Python and Qt included. The bindings of Qt for Python are counted
    apart (``_QT_BINDING``): the tag of their wheel answers for them. No macOS that old runs
    the CI: this stands for starting the application on it, without replacing it.
    """
    name = "oldest macOS"
    wanted = "{}.{}".format(*promised)
    if declared is None:
        return Check(name, False, "the wheel of Qt does not tell which macOS it accepts")
    if tuple(map(int, declared.split("."))) > promised:
        return Check(name, False, f"Qt asks for macOS {declared}, more than {wanted}")
    asked: dict[Path, tuple[int, int]] = {}
    for path in sorted(app.rglob("*")):
        if path.is_file() and not path.is_symlink():  # a framework links to its own library
            minimum = macho_minimum(path)
            if minimum is not None:
                asked[path] = minimum
    if not asked:
        return Check(name, False, "no program or library of the bundle tells its macOS")
    fine = [minimum for minimum in asked.values() if minimum <= promised]
    newer = {path: minimum for path, minimum in asked.items() if minimum > promised}
    bindings = [minimum for path, minimum in newer.items() if _QT_BINDING.fullmatch(path.name)]
    refused = [path.name for path in newer if not _QT_BINDING.fullmatch(path.name)]
    if refused:
        shown = ", ".join(refused[:5]) + (", …" if len(refused) > 5 else "")
        return Check(
            name,
            False,
            f"{len(refused)} of {len(asked)} binaries ask for more than macOS {wanted}: {shown}",
        )
    detail = f"Info.plist {declared}"
    if fine:
        detail += "; {} binaries, {}.{} at most".format(len(fine), *max(fine))
    if bindings:
        detail += "; {} bindings of Qt for Python say {}.{}, their wheel {}".format(
            len(bindings), *max(bindings), declared
        )
    return Check(name, True, detail)


def wheel_tags(name: str) -> list[str]:
    """Tags of the installed wheel of a distribution (``Tag:`` lines of its WHEEL file)."""
    try:
        text = metadata.distribution(name).read_text("WHEEL") or ""
    except metadata.PackageNotFoundError:
        return []
    return [line.partition(":")[2].strip() for line in text.splitlines() if line.startswith("Tag:")]


def bundle_information(version: str, minimum: str | None = None) -> dict[str, Any]:
    """What ``Info.plist`` gets on top of what PyInstaller writes: versions (three numbers, as
    macOS wants them), copyright, category, the oldest macOS that Qt accepts, the languages of
    the interface (the dialogs of macOS itself then follow them), and the project and template
    files: their types are declared, and BDStyler opens them (the Finder sends a double-clicked
    file as an event: ``gui.app.FileOpener``).
    """
    numbers = ".".join(str(number) for number in version_numbers(version)[:3])
    information: dict[str, Any] = {
        "CFBundleDisplayName": APP_NAME,
        "CFBundleIdentifier": BUNDLE_ID,
        "CFBundleShortVersionString": numbers,
        "CFBundleVersion": numbers,
        "NSHumanReadableCopyright": f"{COPYRIGHT}. GNU GPL v3 or later.",
        "LSApplicationCategoryType": "public.app-category.video",
        "NSHighResolutionCapable": True,
        "CFBundleDevelopmentRegion": "en",
        "CFBundleLocalizations": list(i18n.available_languages()),
        "UTExportedTypeDeclarations": [
            {
                "UTTypeIdentifier": PROJECT_TYPE_ID,
                "UTTypeDescription": f"{APP_NAME} project",
                "UTTypeConformsTo": ["public.json"],
                "UTTypeTagSpecification": {"public.filename-extension": [PROJECT_EXTENSION]},
            },
            {
                "UTTypeIdentifier": TEMPLATE_TYPE_ID,
                "UTTypeDescription": f"{APP_NAME} template",
                # not "public.zip-archive": it is not to be unpacked
                "UTTypeConformsTo": ["public.data"],
                "UTTypeTagSpecification": {"public.filename-extension": [TEMPLATE_EXTENSION]},
            },
        ],
        "CFBundleDocumentTypes": [
            {
                "CFBundleTypeName": f"{APP_NAME} project",
                "CFBundleTypeRole": "Editor",
                "LSHandlerRank": "Owner",
                "LSItemContentTypes": [PROJECT_TYPE_ID],
            },
            {
                "CFBundleTypeName": f"{APP_NAME} template",
                "CFBundleTypeRole": "Viewer",  # read, to be added to those of the user
                "LSHandlerRank": "Owner",
                "LSItemContentTypes": [TEMPLATE_TYPE_ID],
            },
        ],
    }
    if minimum is not None:
        information["LSMinimumSystemVersion"] = minimum
    return information


def _run(command: Sequence[str], run: Runner) -> subprocess.CompletedProcess[str]:
    try:
        return run(list(command), capture_output=True, text=True, check=False)
    except OSError as exc:
        raise BuildError(f"cannot start {command[0]}: {exc}") from exc


def finish_bundle(
    app: Path, *, version: str, minimum: str | None, run: Runner = subprocess.run
) -> None:
    """Completes ``Info.plist``, then signs the bundle again, ad hoc: PyInstaller signed it
    before ``Info.plist`` and ``licences/`` changed, and macOS refuses a broken signature.
    """
    plist = app / "Contents" / "Info.plist"
    try:
        information = plistlib.loads(plist.read_bytes())
    except (OSError, plistlib.InvalidFileException) as exc:
        raise BuildError(f"unreadable Info.plist: {exc}") from exc
    information.update(bundle_information(version, minimum))
    # bdstyler-cli, a console program, is the last executable of the bundle: PyInstaller then
    # makes it all a background program, without Dock icon or menu bar. BDStyler has a window.
    information.pop("LSBackgroundOnly", None)
    plist.write_bytes(plistlib.dumps(information))
    done = _run(["codesign", "--force", "--deep", "--sign", "-", str(app)], run)
    if done.returncode != 0:
        raise BuildError(f"codesign failed (code {done.returncode}): {done.stderr.strip()}")


def signature_check(app: Path, *, run: Runner = subprocess.run) -> Check:
    """The signature of the bundle covers all its files (``codesign --verify --strict``)."""
    try:
        done = _run(["codesign", "--verify", "--deep", "--strict", str(app)], run)
    except BuildError as exc:
        return Check("signature (ad hoc)", False, str(exc))
    detail = (done.stderr or done.stdout).strip().splitlines()
    shown = detail[-1] if detail else "valid"
    return Check("signature (ad hoc)", done.returncode == 0, shown)


# --------------------------------------------------------------------------- #
# Licenses
# --------------------------------------------------------------------------- #
def licence_files(distribution: metadata.Distribution) -> list[Path]:
    """License texts of an installed distribution: ``licenses/`` folder of its metadata
    (PEP 639), or LICENSE, COPYING, NOTICE… files at their root.
    """
    found = []
    for entry in distribution.files or []:
        parts = entry.parts
        if not parts[0].endswith(".dist-info"):
            continue
        if "licenses" in parts[1:-1] or (len(parts) == 2 and _LICENCE_NAME.match(parts[-1])):
            found.append(Path(str(distribution.locate_file(entry))))
    return sorted(found)


def declared_licence(distribution: metadata.Distribution) -> str:
    fields = distribution.metadata
    expression = fields.get("License-Expression")
    if expression:
        return str(expression)
    lines = str(fields.get("License") or "").strip().splitlines()
    return lines[0] if lines else "not declared"


def python_licence() -> Path | None:
    base = Path(sys.base_prefix)
    candidates = (
        base / "LICENSE.txt",  # Windows (python.org)
        base / "lib" / f"python{sys.version_info.major}.{sys.version_info.minor}" / "LICENSE.txt",
    )
    return next((path for path in candidates if path.is_file()), None)


def missing_licence_text(component: str, declared: str, files: Sequence[Path]) -> str | None:
    """A note if the declared license does not have its text among the shipped files."""
    if not files:
        return f"{component}: the package ships no license file."
    if "GPL" not in declared:
        return None
    for path in files:
        if _GPL_TEXT.search(path.read_text(encoding="utf-8", errors="replace")):
            return None
    return (
        f"{component}: declared license '{declared}', but the package ships no text of "
        "the GPL or the LGPL — include the text of the chosen license."
    )


def _dpkg_query(arguments: Sequence[str], run: Runner) -> str:
    """What dpkg-query answers; nothing if it fails or is missing (not a Debian system)."""
    try:
        done = run(["dpkg-query", *arguments], capture_output=True, text=True, check=False)
    except OSError:
        return ""
    return done.stdout if done.returncode == 0 else ""


def system_libraries(
    runtime: Path, *, run: Runner = subprocess.run, documentation: Path = Path("/usr/share/doc")
) -> list[SystemLibrary]:
    """Shared libraries at the root of ``runtime``, where PyInstaller copies those of the system
    (Linux), each with its Debian package (``dpkg-query``). Python's own library is not one, nor
    the links to the libraries of Python packages.
    """
    libraries = []
    for path in sorted(runtime.glob("*.so*")):
        if path.is_symlink() or not path.is_file() or path.name.startswith("libpython"):
            continue
        # "libglib2.0-0:amd64: /usr/lib/x86_64-linux-gnu/libglib-2.0.so.0"
        found = _dpkg_query(["--search", f"*/{path.name}"], run).splitlines()
        owner = found[0].partition(": ")[0].split(",")[0].strip() if found else ""
        if not owner:
            libraries.append(SystemLibrary(path.name))
            continue
        shown = _dpkg_query(["--show", f"--showformat={_DPKG_FORMAT}", owner], run)
        version, _, source = shown.partition("\t")
        package = owner.split(":")[0]
        copyright_file = documentation / package / "copyright"
        libraries.append(
            SystemLibrary(
                path.name,
                package,
                version.strip(),
                source.strip(),
                copyright_file if copyright_file.is_file() else None,
            )
        )
    return libraries


def system_name() -> str:
    """Name of the build machine's system: "Ubuntu 22.04.5 LTS" rather than "Linux"."""
    try:
        return platform.freedesktop_os_release().get("PRETTY_NAME") or platform.system()
    except OSError:
        return f"{platform.system()} {platform.release()}"


def qt_note(version: str | None) -> list[str]:
    """How Qt is used, and where its source code is: the LGPL v3 asks for both."""
    shown = version or "(version not found)"
    return [
        "Qt and Qt for Python (PySide6, shiboken6) are used under the GNU Lesser General Public",
        "License, version 3: LGPL-3.0.txt, which completes GPL-3.0.txt, next to their license",
        "files. Their libraries stay separate files of the application, which can be replaced",
        f"with another build of Qt {shown}. Source code: tag v{shown} of",
        "https://code.qt.io/cgit/qt/qt5.git (Qt) and of",
        "https://code.qt.io/cgit/pyside/pyside-setup.git (Qt for Python). Licenses of the",
        "third-party code inside Qt: https://doc.qt.io/qt-6/licenses-used-in-qt.html",
    ]


def collect_licences(
    folder: Path,
    *,
    made: datetime,
    components: Sequence[str] = LICENSED_COMPONENTS,
    libraries: Sequence[SystemLibrary] = (),
) -> list[str]:
    """Copies the license texts into ``folder`` (``licences/``), writes the inventory; returns
    the gaps.
    """
    rows: list[tuple[str, str, str, list[str]]] = []
    notes: list[str] = []

    def copy(component: str, files: Mapping[str, Path]) -> list[str]:
        (folder / component).mkdir(parents=True, exist_ok=True)
        for name, path in files.items():
            shutil.copy2(path, folder / component / name)
        return [f"{component}/{name}" for name in files]

    rows.append(
        (APP_NAME, __version__, "GPL-3.0-or-later", copy(APP_NAME, {"LICENSE": ROOT / "LICENSE"}))
    )
    python_text = python_licence()
    if python_text is None:
        notes.append(f"Python: LICENSE.txt not found in {sys.base_prefix}.")
    python_files = copy("Python", {} if python_text is None else {python_text.name: python_text})
    rows.append(("Python", platform.python_version(), "PSF-2.0", python_files))
    for component in components:
        try:
            distribution = metadata.distribution(component)
        except metadata.PackageNotFoundError:
            notes.append(f"{component}: not installed, license not copied.")
            continue
        files = {path.name: path for path in licence_files(distribution)}
        if component in QT_COMPONENTS:
            files.update(QT_LICENCE_TEXTS)
        declared = declared_licence(distribution)
        rows.append((component, distribution.version, declared, copy(component, files)))
        note = missing_licence_text(component, declared, list(files.values()))
        if note is not None:
            notes.append(note)

    lines = [
        f"Licenses of the components embedded in {APP_NAME} {__version__}",
        f"Made on {made:%Y-%m-%d at %H:%M} with PyInstaller {installed_version('pyinstaller')}, "
        f"Python {platform.python_version()}, {platform.system()} {platform.machine()}.",
        "",
        f"{APP_NAME} is free software: you can redistribute it and modify it under the terms of",
        "the GNU General Public License, version 3 or later (BDStyler/LICENSE). It comes with",
        f"no warranty. {COPYRIGHT}.",
        f"Source code: {PROJECT_URL} (tag v{__version__}).",
        "ffmpeg is not embedded: the user installs it.",
        "",
        f"{'Component':<20}{'Version':<12}Declared license",
    ]
    for component, version, declared, copied in rows:
        lines.append(f"{component:<20}{version:<12}{declared}")
        lines += [f"    {name}" for name in copied] or ["    (no file)"]
    lines += ["", *qt_note(installed_version("PySide6_Essentials"))]
    if libraries:
        lines += [
            "",
            f"System libraries copied from {system_name()} by PyInstaller: license in",
            "system/<package>.txt, source code in the source package (apt-get source).",
            f"{'File':<32}{'Package':<28}Source package",
        ]
        for library in libraries:
            if not library.package:
                lines.append(f"{library.name:<32}(origin unknown)")
                notes.append(f"{library.name}: system library of unknown origin.")
                continue
            package = f"{library.package} {library.version}".strip()
            lines.append(f"{library.name:<32}{package:<28}{library.source}")
            if library.copyright is None:
                notes.append(
                    f"{library.name}: the package {library.package} has no copyright file."
                )
            else:
                (folder / "system").mkdir(parents=True, exist_ok=True)
                shutil.copy2(library.copyright, folder / "system" / f"{library.package}.txt")
                lines.append(f"    system/{library.package}.txt")
    if notes:
        lines += ["", "Gaps found by tools/build_app.py:", *[f"- {note}" for note in notes]]
    (folder / "README.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return notes


# --------------------------------------------------------------------------- #
# Checks
# --------------------------------------------------------------------------- #
def _dist_info(name: str, version: str) -> str:
    return f"{re.sub(r'[-_.]+', '_', name).lower()}-{version}.dist-info"


def check_bundle(
    app: Path,
    pins: Mapping[str, str],
    *,
    system: str = sys.platform,
    languages: Sequence[str] | None = None,
) -> list[Check]:
    """The files that the application must contain; ``languages``: those of the interface
    (by default, those of the sources).
    """
    runtime = runtime_dir(app, system)
    # Everything besides the executable: Frameworks and Resources of a macOS bundle.
    contents = app / "Contents" if system == "darwin" else runtime
    checks = [
        Check(name, path.is_file(), path.relative_to(app).as_posix())
        for name, path in (
            ("executable", executable_path(app, system)),
            ("command-line executable", cli_executable_path(app, system)),
        )
    ]
    for name, plugin in (
        ("Qt platform plugin", PLATFORM_PLUGINS.get(system)),
        ("Qt platform plugin without display", OFFSCREEN_PLUGINS.get(system)),
    ):
        if plugin is not None:
            found = next(contents.rglob(plugin), None) if contents.is_dir() else None
            checks.append(Check(name, found is not None, plugin))
    for language in languages if languages is not None else interface_languages():
        if language != i18n.SOURCE_LANGUAGE:  # French is in the code
            catalog = runtime / LOCALE_TARGET / f"{language}.po"
            name = f"BDStyler catalog ({language})"
            checks.append(Check(name, catalog.is_file(), f"{LOCALE_TARGET}/{language}.po"))
        if language != QT_SOURCE_LANGUAGE:  # standard buttons, Qt dialogs
            qm = f"qtbase_{language}.qm"
            found = next(contents.rglob(qm), None) if contents.is_dir() else None
            checks.append(Check(f"Qt translations ({language})", found is not None, qm))
    present = {path.name.lower(): path for path in runtime.glob("*.dist-info")}
    for name in DISC_DISTRIBUTIONS:
        wanted = _dist_info(name, pins[name])
        folder = present.get(wanted.lower())
        found = folder is not None and (folder / "METADATA").is_file()  # read for the version
        checks.append(Check(f"metadata of {name}", found, wanted))
    inventory = licences_dir(app, system) / "README.txt"
    shown = inventory.relative_to(app).as_posix()
    checks.append(Check("license inventory", inventory.is_file(), shown))
    return checks


def has_display(system: str = sys.platform, environ: Mapping[str, str] | None = None) -> bool:
    """A native Qt platform can start: always on Windows and macOS, with an X11 or Wayland
    display elsewhere.
    """
    if system in ("win32", "darwin"):
        return True
    environ = os.environ if environ is None else environ
    return bool(environ.get("DISPLAY") or environ.get("WAYLAND_DISPLAY"))


def self_test_environment(
    system: str = sys.platform, environ: Mapping[str, str] | None = None
) -> dict[str, str]:
    """Environment of the self-test: the user's, with the real Qt platform even if
    QT_QPA_PLATFORM is set; "offscreen" without a display, where no other can start.
    """
    environment = dict(os.environ if environ is None else environ)
    if has_display(system, environment):
        environment.pop("QT_QPA_PLATFORM", None)
    else:
        environment["QT_QPA_PLATFORM"] = "offscreen"
    return environment


def run_self_check(
    command: Sequence[str],
    report: Path,
    *,
    timeout: float = SELF_TEST_TIMEOUT,
    env: Mapping[str, str] | None = None,
) -> SelfCheck:
    """Runs ``command --self-test report`` and reads the report."""
    report.unlink(missing_ok=True)
    try:
        done = subprocess.run(
            [*command, SELF_TEST_OPTION, str(report)], capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=timeout, check=False,
            stdin=subprocess.DEVNULL, env=None if env is None else dict(env),
        )  # fmt: skip
    except subprocess.TimeoutExpired:
        return SelfCheck(
            None,
            f"no answer in {timeout:.0f} s — an error box may be waiting: start "
            f"the application by hand to see it",
        )
    except OSError as exc:
        refused = getattr(exc, "winerror", None) in _REFUSED_BY_WINDOWS
        return SelfCheck(None, f"cannot start: {exc}", refused=refused)
    if not report.is_file():
        error = (done.stderr or done.stdout).strip()[-600:]
        return SelfCheck(None, f"no report (code {done.returncode}) {error}".strip())
    return read_report(report)


def read_report(report: Path) -> SelfCheck:
    """A self-test report already written (by an application started elsewhere)."""
    try:
        data = json.loads(report.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return SelfCheck(None, f"no report: {report}")
    except (OSError, ValueError) as exc:
        return SelfCheck(None, f"unreadable report: {exc}")
    if not isinstance(data, dict):
        return SelfCheck(None, "unreadable report: not a JSON object")
    return SelfCheck(data)


@dataclass(frozen=True)
class ProgramRun:
    """A program run to its end, or why it did not answer (``code`` is then None)."""

    code: int | None
    out: str = ""
    err: str = ""

    def failure(self) -> str:
        """What a failed check shows: the problem, or the code and the end of the output."""
        if self.code is None:
            return self.err
        return f"code {self.code} {(self.err or self.out).strip()[-600:]}".strip()


def run_program(
    command: Sequence[str], *, timeout: float = SELF_TEST_TIMEOUT, env: Mapping[str, str]
) -> ProgramRun:
    try:
        done = subprocess.run(
            list(command), capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=timeout, check=False, stdin=subprocess.DEVNULL, env=dict(env),
        )  # fmt: skip
    except subprocess.TimeoutExpired:
        return ProgramRun(None, err=f"no answer in {timeout:.0f} s")
    except OSError as exc:
        return ProgramRun(None, err=f"cannot start: {exc}")
    return ProgramRun(done.returncode, done.stdout, done.stderr)


def check_cli(
    command: Sequence[str],
    folder: Path,
    *,
    timeout: float = SELF_TEST_TIMEOUT,
    env: Mapping[str, str] | None = None,
) -> list[Check]:
    """``bdstyler-cli`` (``command``) actually started, with Preferences of its own in ``folder``
    (French, the language of the code): its version, then an empty project that ``validate`` and
    ``compile`` must refuse (code 1) — ``compile`` once Qt runs without a window and finds fonts.
    """
    remove_tree(folder)
    config = folder / "config"
    write_settings(Settings(language=i18n.SOURCE_LANGUAGE), config / "settings.json")
    project = folder / "vide.bdstyler"
    save_project(Project.new("Essai"), project)
    disc = folder / "disque"
    environment = {**(os.environ if env is None else env), "BDSTYLER_CONFIG_DIR": str(config)}

    def run(*arguments: str) -> ProgramRun:
        return run_program([*command, *arguments], timeout=timeout, env=environment)

    wanted = f"BDStyler {__version__}"
    version = run("--version")
    validated = run("validate", "--json", str(project))
    compiled = run("compile", str(project), "--out", str(disc))
    refusal = f"Erreur : {EMPTY_PROJECT_ERROR}"
    results = [
        ("version", version, version.code == 0 and version.out.strip() == wanted, wanted),
        (
            "validate",
            validated,
            validated.code == PROBLEMS and _refused_for_want_of_titles(validated.out),
            "empty project refused (code 1)",
        ),
        (
            "compile",
            compiled,
            compiled.code == PROBLEMS
            and refusal in compiled.out.splitlines()
            and not disc.exists(),
            "Qt without a window, fonts found; empty project refused (code 1)",
        ),
    ]
    return [
        Check(f"command line: {name}", ok, detail if ok else done.failure())
        for name, done, ok, detail in results
    ]


def _refused_for_want_of_titles(output: str) -> bool:
    """The JSON of ``validate``: the project cannot be compiled, for want of titles."""
    try:
        result = json.loads(output)
    except ValueError:
        return False
    return (
        isinstance(result, dict)
        and result.get("ready") is False
        and EMPTY_PROJECT_ERROR in result.get("errors", [])
    )


def assess_report(
    report: Mapping[str, Any],
    pins: Mapping[str, str],
    *,
    system: str = sys.platform,
    languages: Sequence[str] | None = None,
    native: bool = True,
) -> list[Check]:
    """Checks of the self-test report of the built application; ``languages``: those that the
    interface must offer (by default, those of the sources); ``native``: the report must name
    a real Qt platform of the system (not when the self-test ran without a display).
    """
    if report.get("format") != REPORT_FORMAT:
        return [Check("self-test", False, f"unexpected report (format {report.get('format')!r})")]
    checks = [
        Check(f"self-test: {item['name']}", bool(item["ok"]), str(item["detail"]))
        for item in report.get("checks", [])
    ]
    checks.append(
        Check(
            "self-test: standalone application",
            report.get("frozen") is True,
            f"Python {report.get('python')}, {report.get('machine')}",
        )
    )
    libraries = report.get("libraries") or {}
    wrong = [
        f"{name} {libraries.get(name)} instead of {pins[name]}"
        for name in DISC_DISTRIBUTIONS
        if libraries.get(name) != pins[name]
    ]
    embedded = ", ".join(f"{name} {version}" for name, version in libraries.items())
    checks.append(Check("self-test: embedded versions", not wrong, "; ".join(wrong) or embedded))
    expected = list(languages if languages is not None else interface_languages())
    offered = report.get("languages")
    shown = ", ".join(map(str, offered)) if isinstance(offered, list) else repr(offered)
    detail = shown if offered == expected else f"{shown} instead of {', '.join(expected)}"
    checks.append(Check("self-test: interface languages", offered == expected, detail))
    if native and system in NATIVE_PLATFORMS:
        name = report.get("platform")
        checks.append(
            Check("self-test: native Qt platform", name in NATIVE_PLATFORMS[system], f"'{name}'")
        )
    return checks


def folder_size(folder: Path) -> int:
    """Bytes of the files of ``folder``; the links of a macOS bundle count for nothing."""
    files = (path for path in folder.rglob("*") if path.is_file() and not path.is_symlink())
    return sum(path.stat().st_size for path in files)


def judge_installed(
    result: SelfCheck,
    *,
    system: str = sys.platform,
    native: bool = True,
    extra: Sequence[Check] = (),
) -> int:
    """Verdict on the self-test of an application installed from a package, or started
    elsewhere, with the ``extra`` checks (of its ``bdstyler-cli``): 0 checked, 1 a check fails,
    3 no report.
    """
    if result.report is None:
        print(f"RESULT: not checked, the self-test could not run — {result.problem}")
        return 3
    checks = assess_report(result.report, required_versions(), system=system, native=native)
    checks += extra
    for check in checks:
        print(f"  {'✓' if check.ok else '✗'} {check.name} — {check.detail}", flush=True)
    for line in result.report.get("information", []):
        print(f"  ℹ {line}")
    failed = [check for check in checks if not check.ok]
    if failed:
        print(f"RESULT: {len(failed)} check(s) failed")
        return 1
    print("RESULT: installed application checked")
    return 0


# --------------------------------------------------------------------------- #
# Program
# --------------------------------------------------------------------------- #
def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--out", type=Path, default=ROOT / "dist", help="application folder")
    parser.add_argument("--work", type=Path, default=ROOT / "build", help="work folder")
    parser.add_argument("--no-self-test", action="store_true", help="do not start the application")
    parser.add_argument("--timeout", type=float, default=SELF_TEST_TIMEOUT, help="self-test (s)")
    checks_only = parser.add_mutually_exclusive_group()
    checks_only.add_argument(
        "--installed",
        type=Path,
        metavar="EXECUTABLE",
        help="build nothing: start the self-test of an application installed from a package",
    )
    checks_only.add_argument(
        "--judge",
        type=Path,
        metavar="REPORT",
        help="build nothing: judge a self-test report written elsewhere (container, machine)",
    )
    args = parser.parse_args(argv)
    out: Path = args.out.resolve()
    work: Path = args.work.resolve()
    system = sys.platform
    if args.judge is not None:
        return judge_installed(read_report(args.judge), system=system)
    if args.installed is not None:
        work.mkdir(parents=True, exist_ok=True)
        environment = self_test_environment(system)
        result = run_self_check(
            [str(args.installed)],
            work / "self-test-installed.json",
            timeout=args.timeout,
            env=environment,
        )
        extra: list[Check] = []
        if result.report is not None:  # bdstyler-cli is next to it, in every package
            cli = args.installed.with_name(cli_executable_name(system))
            extra = check_cli(
                [str(cli)], work / "cli-installed", timeout=args.timeout, env=environment
            )
        return judge_installed(result, system=system, native=has_display(system), extra=extra)
    app = app_path(out, system)
    replaced = previous_outputs(out, system)
    started, made = time.monotonic(), datetime.now()
    minimum: str | None = None  # macOS: the oldest that the wheel of Qt accepts
    try:
        print("1/5 Prerequisites", flush=True)
        pins = required_versions()
        check_prerequisites(pins)
        for folder, marker in replaced:
            check_target(folder, marker)
        print(
            "  "
            + ", ".join(f"{name} {version}" for name, version in pins.items())
            + f"; Python {platform.python_version()}, {platform.system()} {platform.machine()}",
            flush=True,
        )
        print("2/5 Icon and version resources", flush=True)
        # The folders of ``replaced`` were checked by check_target.
        clear_previous_build(work / APP_NAME, *(folder for folder, _ in replaced))
        work.mkdir(parents=True, exist_ok=True)
        icon, versions = write_resources(work, system=system)
        spec = work / f"{APP_NAME}.spec"
        spec.write_text(
            pyinstaller_spec(icon=icon, versions=versions, system=system), encoding="utf-8"
        )
        print("3/5 PyInstaller (a few minutes)", flush=True)
        arguments = pyinstaller_arguments(spec=spec, dist=out, work=work)
        warnings = run_pyinstaller(arguments, work / "pyinstaller.log")
        for line in warnings[:15]:
            print(f"  ⚠ {line}")
        if len(warnings) > 15:
            print(f"  … {len(warnings) - 15} more: {work / 'pyinstaller.log'}")
        print("4/5 Licenses", flush=True)
        libraries = system_libraries(runtime_dir(app, system)) if system == "linux" else []
        for note in collect_licences(licences_dir(app, system), made=made, libraries=libraries):
            print(f"  ⚠ {note}")
        if system == "darwin":
            minimum = minimum_macos(wheel_tags("PySide6_Essentials"))
            finish_bundle(app, version=__version__, minimum=minimum)
    except BuildError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    print("5/5 Checks", flush=True)
    checks = check_bundle(app, pins, system=system)
    if system == "darwin":
        checks.append(signature_check(app))
        checks.append(macos_check(app, minimum))
    unverified: str | None = "self-test not run (--no-self-test)" if args.no_self_test else None
    information: list[str] = []
    if not args.no_self_test:
        native = has_display(system)
        environment = self_test_environment(system)
        result = run_self_check(
            [str(executable_path(app, system))],
            work / "self-test.json",
            timeout=args.timeout,
            env=environment,
        )
        if result.report is not None:
            checks += assess_report(result.report, pins, system=system, native=native)
            cli = str(cli_executable_path(app, system))
            checks += check_cli([cli], work / "cli-check", timeout=args.timeout, env=environment)
            information = [str(line) for line in result.report.get("information", [])]
            if not native:
                information.append(
                    "native Qt platform not checked: no display (DISPLAY, WAYLAND_DISPLAY), "
                    "the self-test ran on 'offscreen' — xvfb-run gives it a display"
                )
        else:
            unverified = f"self-test could not run — {result.problem}"
            if result.refused:
                unverified += (
                    ". Windows refuses this unsigned executable (Smart App Control, application "
                    "control policy or antivirus). Do not turn off Smart App Control "
                    "for this test: only a reinstall of Windows turns it back on. Check "
                    "the application on another machine of the same architecture, or sign it."
                )
    for check in checks:
        print(f"  {'✓' if check.ok else '✗'} {check.name} — {check.detail}", flush=True)
    for line in information:
        print(f"  ℹ {line}")

    elapsed = time.monotonic() - started
    size = folder_size(app) / 1e6 if app.is_dir() else 0.0
    print(f"\nApplication: {app} ({size:.0f} MB, built in {elapsed:.0f} s)")
    print(f"It only starts on {platform.system()} {platform.machine()}.")
    failed = [check for check in checks if not check.ok]
    if failed:
        print(f"RESULT: {len(failed)} check(s) failed")
        return 1
    if unverified is not None:
        print(f"RESULT: built, but not checked: {unverified}")
        return 3
    print("RESULT: built and checked")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
