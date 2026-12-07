"""Packages the application built by ``tools/build_app.py`` into the files of a release.

    python tools/package_app.py [--dist FOLDER] [--out FOLDER] [--work FOLDER] [--arch ARCH]

From ``dist/`` (``--dist``) into ``packages/`` (``--out``), per system:

* **Windows**: ``BDStyler-<version>-windows-<arch>-portable.zip``, the ``BDStyler`` folder to
  unzip anywhere, and ``BDStyler-<version>-windows-<arch>-setup.exe``, an installer made by
  Inno Setup 6.3 or newer from ``packaging/windows/bdstyler.iss`` (for the user alone or for
  all users, Start menu, optional association of ``.bdstyler`` projects and ``.bdtemplate``
  templates, uninstaller);
* **macOS**: ``BDStyler-<version>-macos-<arch>.dmg``, a disk image holding ``BDStyler.app`` and
  a link to the Applications folder (``hdiutil``);
* **Linux**: ``BDStyler-<version>-linux-<arch>.tar.gz``, the ``BDStyler`` folder to unpack
  anywhere, and ``bdstyler_<version>_<arch>.deb`` for Debian and Ubuntu (``dpkg-deb``): the
  application in ``/opt/bdstyler``, the ``bdstyler`` and ``bdstyler-cli`` commands, a menu entry
  and its icons.

``<arch>`` is ``x64`` or ``arm64`` (``amd64`` or ``arm64`` in the name of the Debian package):
the architecture of the Python that built the application, unless ``--arch`` says otherwise.
Nothing is signed with a publisher identity.

Return codes: 0 every package made; 1 a package failed (the others are made); 2 no
application to package.
"""

from __future__ import annotations

import argparse
import math
import os
import platform
import re
import shutil
import subprocess
import sys
import sysconfig
import tarfile
import time
import zipfile
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path

from bdstyler import __version__
from bdstyler.cli import PROGRAM as CLI_NAME

ROOT = Path(__file__).resolve().parent.parent
APP_NAME = "BDStyler"
PACKAGE = "bdstyler"  # Debian package, command and menu entry
PROJECT_URL = "https://github.com/pprriieeuurr/BDStyler"
INNO_SCRIPT = ROOT / "packaging" / "windows" / "bdstyler.iss"
DESKTOP_ENTRY = ROOT / "packaging" / "linux" / "bdstyler.desktop"
#: The types of the project and template files (shared-mime-info), which the menu entry says
#: BDStyler opens.
MIME_TYPE = "application/x-bdstyler-project"
TEMPLATE_MIME_TYPE = "application/x-bdstyler-template"
MIME_PACKAGE = ROOT / "packaging" / "linux" / "bdstyler.xml"
#: Sizes of the menu icons (``/usr/share/icons/hicolor``).
LINUX_ICON_SIZES = (16, 24, 32, 48, 64, 128, 256, 512)
INNO_ARCHITECTURES = {"x64": "x64compatible", "arm64": "arm64"}
DEBIAN_ARCHITECTURES = {"x64": "amd64", "arm64": "arm64"}
_MACHINES = {"amd64": "x64", "x86_64": "x64", "x64": "x64", "arm64": "arm64", "aarch64": "arm64"}
#: What the application takes from the system besides the C library: PyInstaller never copies
#: the OpenGL and EGL libraries, nor libxcb (they belong to the graphics drivers).
DEBIAN_DEPENDS = ("libgl1", "libegl1", "libopengl0", "libxcb1")
HDIUTIL_ATTEMPTS = 3  # hdiutil sometimes finds the image "busy" on the CI machines

Runner = Callable[..., subprocess.CompletedProcess[str]]


class PackageError(RuntimeError):
    """A package could not be made; the message says why."""


# --------------------------------------------------------------------------- #
# Names
# --------------------------------------------------------------------------- #
def architecture(system: str = sys.platform, machine: str | None = None) -> str:
    """``x64`` or ``arm64``: that of this Python, hence of the application it built."""
    if machine is None:
        machine = (
            sysconfig.get_platform().rpartition("-")[2]  # win-amd64, win-arm64
            if system == "win32"
            else platform.machine()  # the running one, even for a universal2 Python
        )
    try:
        return _MACHINES[machine.lower()]
    except KeyError:
        raise PackageError(f"unknown architecture '{machine}': give it with --arch") from None


def debian_version(version: str) -> str:
    """Python version → Debian version: pre-releases sort before the release (``~``)."""
    return re.sub(r"\.?(dev|a|b|rc)(\d*)$", r"~\1\2", version)


def package_names(version: str, system: str, arch: str) -> dict[str, str]:
    """File name of each package that ``system`` makes, by kind."""
    stem = f"{APP_NAME}-{version}"
    if system == "win32":
        return {
            "portable": f"{stem}-windows-{arch}-portable.zip",
            "installer": f"{stem}-windows-{arch}-setup.exe",
        }
    if system == "darwin":
        return {"disk image": f"{stem}-macos-{arch}.dmg"}
    return {
        "portable": f"{stem}-linux-{arch}.tar.gz",
        "debian": f"{PACKAGE}_{debian_version(version)}_{DEBIAN_ARCHITECTURES[arch]}.deb",
    }


def app_path(dist: Path, system: str = sys.platform) -> Path:
    """The application built by tools/build_app.py: bundle on macOS, folder elsewhere."""
    return dist / (f"{APP_NAME}.app" if system == "darwin" else APP_NAME)


# --------------------------------------------------------------------------- #
# Archives
# --------------------------------------------------------------------------- #
def write_zip(folder: Path, target: Path) -> None:
    """``folder`` and its content in a zip archive, under the folder's name."""
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in sorted(folder.rglob("*")):
            archive.write(path, path.relative_to(folder.parent).as_posix())


def _anonymous(member: tarfile.TarInfo) -> tarfile.TarInfo:
    """Files owned by root, as in an installation, rather than by the build machine's user."""
    member.uid = member.gid = 0
    member.uname = member.gname = "root"
    return member


def write_tar(folder: Path, target: Path) -> None:
    """``folder`` in a ``.tar.gz`` archive, links and execution rights kept."""
    with tarfile.open(target, "w:gz", compresslevel=9) as archive:
        archive.add(folder, arcname=folder.name, filter=_anonymous)


# --------------------------------------------------------------------------- #
# Icons (painted by Qt, like the application's)
# --------------------------------------------------------------------------- #
def _qt() -> None:
    from PySide6.QtGui import QGuiApplication

    if QGuiApplication.instance() is None:
        QGuiApplication([APP_NAME, "-platform", "offscreen"])


def icon_pngs(sizes: Sequence[int] = LINUX_ICON_SIZES) -> dict[int, bytes]:
    _qt()
    from bdstyler.gui.icon import png_bytes, render_icon

    return {size: png_bytes(render_icon(size)) for size in sizes}


def write_ico(target: Path) -> Path:
    _qt()
    from bdstyler.gui.icon import ico_bytes

    target.write_bytes(ico_bytes())
    return target


# --------------------------------------------------------------------------- #
# Windows installer (Inno Setup)
# --------------------------------------------------------------------------- #
def find_iscc(environ: Mapping[str, str] | None = None) -> Path | None:
    """The Inno Setup 6 compiler: on the PATH, otherwise in its usual folders."""
    environ = os.environ if environ is None else environ
    found = shutil.which("ISCC", path=environ.get("PATH"))
    if found is not None:
        return Path(found)
    for variable in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA"):
        base = environ.get(variable)
        if not base:
            continue
        for folder in ("Inno Setup 6", "Programs/Inno Setup 6"):
            candidate = Path(base) / folder / "ISCC.exe"
            if candidate.is_file():
                return candidate
    return None


def inno_command(
    iscc: Path, *, app: Path, out: Path, name: str, arch: str, icon: Path, version: str
) -> list[str]:
    """Compilation of ``packaging/windows/bdstyler.iss`` into ``out/name.exe``."""
    numbers = re.findall(r"\d+", version)[:4]
    definitions = {
        "AppVersion": version,
        "VersionNumbers": ".".join(numbers + ["0"] * (4 - len(numbers))),
        "SourceDir": str(app),
        "OutputDir": str(out),
        "OutputName": name.removesuffix(".exe"),
        "Architecture": INNO_ARCHITECTURES[arch],
        "IconFile": str(icon),
    }
    return [str(iscc), "/Qp", *(f"/D{key}={value}" for key, value in definitions.items()),
            str(INNO_SCRIPT)]  # fmt: skip


def write_installer(
    app: Path, target: Path, *, arch: str, work: Path, run: Runner = subprocess.run
) -> None:
    iscc = find_iscc()
    if iscc is None:
        raise PackageError("Inno Setup 6 not found (ISCC.exe): https://jrsoftware.org/isinfo.php")
    command = inno_command(
        iscc, app=app, out=target.parent, name=target.name, arch=arch,
        icon=write_ico(work / f"{APP_NAME}.ico"), version=__version__,
    )  # fmt: skip
    _check(run(command, capture_output=True, text=True, check=False), "ISCC")


def _check(done: subprocess.CompletedProcess[str], tool: str) -> None:
    if done.returncode != 0:
        output = (done.stderr or done.stdout or "").strip()[-1500:]
        raise PackageError(f"{tool} failed (code {done.returncode}): {output}")


# --------------------------------------------------------------------------- #
# macOS disk image
# --------------------------------------------------------------------------- #
def write_dmg(
    app: Path,
    target: Path,
    *,
    work: Path,
    run: Runner = subprocess.run,
    pause: Callable[[float], None] = time.sleep,
) -> None:
    """Disk image with ``BDStyler.app`` and a link to Applications, to drag it there."""
    staging = work / "dmg"
    shutil.rmtree(staging, ignore_errors=True)
    staging.mkdir(parents=True)
    # ditto copies the bundle as it is: links, rights and signature.
    _check(run(["ditto", str(app), str(staging / app.name)], capture_output=True, text=True,
               check=False), "ditto")  # fmt: skip
    _check(run(["ln", "-s", "/Applications", str(staging / "Applications")],
               capture_output=True, text=True, check=False), "ln")  # fmt: skip
    command = [
        "hdiutil", "create", "-volname", f"{APP_NAME} {__version__}", "-srcfolder", str(staging),
        "-fs", "HFS+", "-format", "UDZO", "-imagekey", "zlib-level=9", "-ov", str(target),
    ]  # fmt: skip
    for attempt in range(1, HDIUTIL_ATTEMPTS + 1):
        done = run(command, capture_output=True, text=True, check=False)
        if done.returncode == 0 or attempt == HDIUTIL_ATTEMPTS:
            break
        pause(10.0)
    _check(done, "hdiutil")


# --------------------------------------------------------------------------- #
# Debian package
# --------------------------------------------------------------------------- #
def glibc_version() -> str | None:
    """Version of the build machine's C library: the oldest one the application accepts."""
    library, version = platform.libc_ver()
    return version if library == "glibc" and version else None


def debian_control(*, version: str, arch: str, installed_kib: int, glibc: str | None) -> str:
    depends = [f"libc6 (>= {glibc})" if glibc else "libc6", *DEBIAN_DEPENDS]
    lines = [
        f"Package: {PACKAGE}",
        f"Version: {debian_version(version)}",
        f"Architecture: {DEBIAN_ARCHITECTURES[arch]}",
        f"Maintainer: The BDStyler authors <{PROJECT_URL}/issues>",
        f"Installed-Size: {installed_kib}",
        f"Depends: {', '.join(depends)}",
        "Recommends: ffmpeg",
        "Section: video",
        "Priority: optional",
        f"Homepage: {PROJECT_URL}",
        "Description: Blu-ray authoring with interactive menus",
        " BDStyler makes Blu-ray discs, as a BDMV folder or an ISO image, with",
        " interactive HDMV menus and chapters, the way DVDStyler does for DVDs.",
        " Pre-alpha: no compatibility is promised with set-top players.",
        " .",
        " This package installs the standalone application in /opt/bdstyler, Python",
        " and Qt included. Encoding needs ffmpeg built with libx264. The bdstyler-cli",
        " command validates, compiles and inspects discs without a window.",
    ]
    return "\n".join(lines) + "\n"


def debian_copyright() -> str:
    return (
        "BDStyler\n"
        "Copyright 2026 the BDStyler authors\n"
        f"Source: {PROJECT_URL}\n"
        "\n"
        "License: GPL-3.0-or-later\n"
        " BDStyler is free software: you can redistribute it and modify it under the terms of\n"
        " the GNU General Public License as published by the Free Software Foundation, either\n"
        " version 3 of the License, or (at your option) any later version. It comes with no\n"
        " warranty. Full text: /opt/bdstyler/licences/BDStyler/LICENSE.\n"
        "\n"
        "The application embeds Python, Qt for Python, bdmvkit, udfkit, the bootloader of\n"
        "PyInstaller and libraries of the build system, each under its own license: see\n"
        "/opt/bdstyler/licences/README.txt and the texts next to it.\n"
    )


def _normalise_modes(folder: Path) -> None:
    """Rights of an installed package: folders and programs 755, other files 644."""
    for path in folder.rglob("*"):
        if path.is_symlink():
            continue
        if path.is_dir() or path.stat().st_mode & 0o111:
            path.chmod(0o755)
        else:
            path.chmod(0o644)


def stage_deb(
    app: Path, staging: Path, *, arch: str, icons: Mapping[int, bytes], glibc: str | None
) -> None:
    """The tree of the Debian package in ``staging``, ``DEBIAN/control`` included."""
    shutil.rmtree(staging, ignore_errors=True)
    shutil.copytree(app, staging / "opt" / PACKAGE, symlinks=True)
    (staging / "usr" / "bin").mkdir(parents=True)
    for command, executable in ((PACKAGE, APP_NAME), (CLI_NAME, CLI_NAME)):
        script = staging / "usr" / "bin" / command
        script.write_text(f'#!/bin/sh\nexec /opt/{PACKAGE}/{executable} "$@"\n', encoding="utf-8")
        script.chmod(0o755)
    share = staging / "usr" / "share"
    (share / "applications").mkdir(parents=True)
    shutil.copyfile(DESKTOP_ENTRY, share / "applications" / f"{PACKAGE}.desktop")
    # The types of the .bdstyler and .bdtemplate files: dpkg then has shared-mime-info and
    # desktop-file-utils update their databases (their triggers on these two folders), where
    # they are installed.
    (share / "mime" / "packages").mkdir(parents=True)
    shutil.copyfile(MIME_PACKAGE, share / "mime" / "packages" / f"{PACKAGE}.xml")
    for size, png in icons.items():
        icon = share / "icons" / "hicolor" / f"{size}x{size}" / "apps" / f"{PACKAGE}.png"
        icon.parent.mkdir(parents=True)
        icon.write_bytes(png)
    (share / "doc" / PACKAGE).mkdir(parents=True)
    (share / "doc" / PACKAGE / "copyright").write_text(debian_copyright(), encoding="utf-8")
    _normalise_modes(staging)
    files = (path for path in staging.rglob("*") if path.is_file() and not path.is_symlink())
    installed_kib = math.ceil(sum(path.stat().st_size for path in files) / 1024)
    control = staging / "DEBIAN" / "control"
    control.parent.mkdir(mode=0o755)
    control.write_text(
        debian_control(version=__version__, arch=arch, installed_kib=installed_kib, glibc=glibc),
        encoding="utf-8",
    )
    control.chmod(0o644)


def write_deb(
    app: Path, target: Path, *, arch: str, work: Path, run: Runner = subprocess.run
) -> None:
    staging = work / "deb"
    stage_deb(app, staging, arch=arch, icons=icon_pngs(), glibc=glibc_version())
    # xz rather than zstd: older Debian versions cannot read zstd packages.
    command = ["dpkg-deb", "-Zxz", "--root-owner-group", "--build", str(staging), str(target)]
    _check(run(command, capture_output=True, text=True, check=False), "dpkg-deb")


# --------------------------------------------------------------------------- #
# Program
# --------------------------------------------------------------------------- #
def make_packages(
    app: Path, out: Path, *, work: Path, system: str, arch: str
) -> dict[str, Path | PackageError]:
    """Makes each package of ``system``; returns the file made, or the error, by name."""
    made: dict[str, Path | PackageError] = {}
    for kind, name in package_names(__version__, system, arch).items():
        target = out / name
        target.unlink(missing_ok=True)
        try:
            if system == "win32":
                if kind == "portable":
                    write_zip(app, target)
                else:
                    write_installer(app, target, arch=arch, work=work)
            elif system == "darwin":
                write_dmg(app, target, work=work)
            elif kind == "portable":
                write_tar(app, target)
            else:
                write_deb(app, target, arch=arch, work=work)
        except (OSError, PackageError) as exc:
            made[name] = exc if isinstance(exc, PackageError) else PackageError(str(exc))
        else:
            made[name] = target
    return made


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--dist", type=Path, default=ROOT / "dist", help="built application")
    parser.add_argument("--out", type=Path, default=ROOT / "packages", help="packages folder")
    parser.add_argument("--work", type=Path, default=ROOT / "build" / "packages", help="work")
    parser.add_argument("--arch", choices=sorted(INNO_ARCHITECTURES), help="x64 or arm64")
    args = parser.parse_args(argv)
    system = sys.platform
    app = app_path(args.dist.resolve(), system)
    if not app.is_dir():
        print(f"ERROR: no application in {app}: build it with tools/build_app.py", file=sys.stderr)
        return 2
    try:
        arch = args.arch or architecture(system)
    except PackageError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    out: Path = args.out.resolve()
    work: Path = args.work.resolve()
    out.mkdir(parents=True, exist_ok=True)
    work.mkdir(parents=True, exist_ok=True)
    print(f"Packages of {APP_NAME} {__version__} ({system}, {arch}) in {out}", flush=True)
    made = make_packages(app, out, work=work, system=system, arch=arch)
    for name, result in made.items():
        if isinstance(result, Path):
            print(f"  ✓ {name} ({result.stat().st_size / 1e6:.0f} MB)")
        else:
            print(f"  ✗ {name} — {result}")
    return 1 if any(isinstance(result, PackageError) for result in made.values()) else 0


if __name__ == "__main__":
    raise SystemExit(main())
