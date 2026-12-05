"""Licenses of what the Android application embeds, and their inventory, into its assets.

    python tools/android_licences.py --python 3.15 --chaquopy 17.2.0 --libraries LIBRARIES \
        --bootstrap BOOTSTRAP --requirements FOLDER [--ffmpeg FOLDER] OUT

``android/app/build.gradle.kts`` runs it at each build of the application, with the Python that
builds it (that of Chaquopy), and adds ``OUT`` to its assets: ``licences/README.txt``, the
inventory, and the license texts next to it, one folder per component. The "Licenses" screen of
the application shows them, with those of ffmpeg and x264, which ``android/ffmpeg/build.sh``
puts into ``ffmpeg/``. The inventory is that of the desktop applications (``licences/`` of
``tools/build_app.py``), for what the APK embeds instead of Qt and PyInstaller:

* BDStyler (``LICENSE``) and Python: the license of the Python running this script, without the
  conditions that python.org adds to its Windows build;
* the libraries inside the Python that Chaquopy builds: OpenSSL (Apache License 2.0), libffi,
  bzip2 and Zstandard, whose texts are those that the Python of python.org for Windows ships for
  the same libraries, then SQLite and xz, whose licenses ask for no notice;
* Chaquopy (``LICENSE.txt`` of its tag 17.2.0) and, in its runtime (``--bootstrap``, its
  ``bootstrap.imy``), setuptools (``pkg_resources``) and pyelftools;
* bdmvkit and udfkit, from the metadata that Chaquopy put into the application (the
  ``requirements-*.imy`` of ``--requirements``);
* the Liberation fonts with which ``raster/`` draws (``bdstyler_android/fonts``);
* ffmpeg and x264 (``--ffmpeg``), when the build has them (that of the CI);
* the Android libraries of the build (``--libraries``: ``group:name:version``, one per line,
  from Gradle), under the Apache License 2.0; any other is reported, never assumed.

The texts that no embedded package ships are in ``packaging/licenses/``. What is missing ends
``README.txt`` and is printed: the build goes on, as that of the desktop applications.
"""

from __future__ import annotations

import argparse
import re
import struct
import sys
import zipfile
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from email.message import Message
from email.parser import HeaderParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# Gradle runs this script with the Python of Chaquopy, where BDStyler is not installed: the
# version is that of these sources, never that of another installed BDStyler.
sys.path.insert(0, str(ROOT / "src"))

from bdstyler import __version__  # noqa: E402
from bdstyler.files import remove_tree  # noqa: E402

APP_NAME = "BDStyler"
COPYRIGHT = "Copyright © 2026 the BDStyler authors"
PROJECT_URL = "https://github.com/pprriieeuurr/BDStyler"
LICENCES = "licences"
INVENTORY = "README.txt"
#: Texts that no embedded package ships (see above).
TEXTS = ROOT / "packaging" / "licenses"
FONTS = ROOT / "android" / "app" / "src" / "main" / "python" / "bdstyler_android" / "fonts"
#: The Apache License 2.0, at the root of ``licences/``: OpenSSL and the Android libraries.
APACHE = "Apache-2.0.txt"
#: Where python.org starts the conditions of its Windows build (Microsoft's runtime, the
#: libraries of that build): not those of the Python that Chaquopy builds.
WINDOWS_CONDITIONS = "Additional Conditions for this Windows binary build"
#: The libraries inside the Python of Chaquopy whose license asks for its text: component,
#: license, text in TEXTS.
PYTHON_LIBRARIES = (
    ("OpenSSL", "Apache-2.0", APACHE),
    ("libffi", "MIT", "libffi.txt"),
    ("bzip2", "bzip2-1.0.6", "bzip2.txt"),
    ("Zstandard", "BSD-3-Clause", "Zstandard.txt"),
)
#: The Android libraries under the Apache License 2.0: by group (and the groups below it), or
#: by group and name.
APACHE_GROUPS = ("androidx", "org.jetbrains.kotlin", "org.jetbrains.kotlinx")
APACHE_MODULES = frozenset(
    {
        ("com.google.guava", "listenablefuture"),
        ("org.jetbrains", "annotations"),
        ("org.jspecify", "jspecify"),
    }
)
_DIST_INFO = re.compile(r"^(?:.*/)?[^/]+\.dist-info/(.+)$")
_LICENCE_NAME = re.compile(r"(licen[cs]e|copying|notice|authors)", re.IGNORECASE)
_GPL_TEXT = re.compile(rb"GNU (LESSER |AFFERO )?GENERAL PUBLIC LICENSE")
_FFMPEG_VERSION = re.compile(r"^ffmpeg (\S+): ", re.MULTILINE)


@dataclass
class Row:
    """A component of the inventory: its version, the license it declares, its texts (paths
    from ``licences/``).
    """

    component: str
    version: str
    licence: str
    files: list[str] = field(default_factory=list)


@dataclass
class Packaged:
    """A Python distribution inside a zip of Chaquopy (``.imy``), with its license texts."""

    name: str
    version: str
    licence: str
    texts: dict[str, bytes]


def packaged(archive: Path) -> list[Packaged]:
    """The distributions whose metadata (``*.dist-info``) a zip of Chaquopy holds, at any depth
    (pyelftools lies in ``java/_vendor`` of its runtime). Their license texts: the ``licenses/``
    folder of their metadata (PEP 639), or LICENSE, COPYING, NOTICE… at its root.
    """
    folders: dict[str, dict[str, bytes]] = {}
    with zipfile.ZipFile(archive) as zipped:
        for name in zipped.namelist():
            match = _DIST_INFO.match(name)
            if match is None or name.endswith("/"):
                continue
            folders.setdefault(name[: match.start(1)], {})[match.group(1)] = zipped.read(name)
    found = []
    for folder, files in sorted(folders.items()):
        metadata = HeaderParser().parsestr(files.get("METADATA", b"").decode("utf-8", "replace"))
        texts = {}
        for path, data in sorted(files.items()):
            parts = path.split("/")
            in_licenses = parts[0] == "licenses" and len(parts) > 1
            if in_licenses or (len(parts) == 1 and _LICENCE_NAME.match(parts[0])):
                texts[parts[-1]] = data
        name = metadata.get("Name") or folder.rstrip("/").rpartition("/")[2]
        found.append(
            Packaged(name, metadata.get("Version") or "?", declared_licence(metadata), texts)
        )
    return found


def declared_licence(metadata: Message) -> str:
    """The license that a distribution declares: its expression (PEP 639), the first line of its
    License field, or its classifier; "not declared" without any of them.
    """
    expression = metadata.get("License-Expression")
    if expression:
        return str(expression)
    lines = str(metadata.get("License") or "").strip().splitlines()
    if lines:
        return lines[0]
    for classifier in metadata.get_all("Classifier") or []:
        if classifier.startswith("License ::"):
            return classifier.rpartition("::")[2].strip()
    return "not declared"


def missing_licence_text(component: str, declared: str, texts: Mapping[str, bytes]) -> str | None:
    """A note if a package ships no license text, or none of the GPL that it declares."""
    if not texts:
        return f"{component}: the package ships no license file."
    if "GPL" not in declared or any(_GPL_TEXT.search(data) for data in texts.values()):
        return None
    return (
        f"{component}: declared license '{declared}', but the package ships no text of "
        "the GPL or the LGPL."
    )


def python_licence(base: Path | None = None, version: Sequence[int] | None = None) -> Path | None:
    """LICENSE.txt of the Python running this script: at the root of its installation (Windows),
    or in its library (elsewhere).
    """
    base = Path(sys.base_prefix) if base is None else base
    major, minor = sys.version_info[:2] if version is None else version[:2]
    candidates = (base / "LICENSE.txt", base / "lib" / f"python{major}.{minor}" / "LICENSE.txt")
    return next((path for path in candidates if path.is_file()), None)


def without_windows_conditions(text: str) -> str:
    """The license of Python without what python.org adds to it for its Windows build."""
    cut = text.find(WINDOWS_CONDITIONS)
    return text if cut < 0 else text[:cut].rstrip() + "\n"


def font_version(path: Path) -> str | None:
    """The version that a TrueType font gives itself — its name 5 for Windows, "Version 2.1.5",
    without the word — or None.
    """
    try:
        data = path.read_bytes()
        (tables,) = struct.unpack_from(">H", data, 4)
        for index in range(tables):
            tag, _, offset, _ = struct.unpack_from(">4sIII", data, 12 + 16 * index)
            if tag != b"name":
                continue
            _, count, storage = struct.unpack_from(">3H", data, offset)
            for record in range(count):
                platform, encoding, _, name, length, at = struct.unpack_from(
                    ">6H", data, offset + 6 + 12 * record
                )
                if name == 5 and platform == 3 and encoding == 1:
                    start = offset + storage + at
                    text = data[start : start + length].decode("utf-16-be")
                    return text.removeprefix("Version ").split(";")[0].strip() or None
    except (OSError, struct.error, UnicodeDecodeError):
        return None
    return None


def apache_licensed(library: str) -> bool:
    """Whether an Android library (``group:name:version``) is one of those known to be under
    the Apache License 2.0.
    """
    group, _, rest = library.partition(":")
    name = rest.partition(":")[0]
    by_group = any(group == known or group.startswith(known + ".") for known in APACHE_GROUPS)
    return by_group or (group, name) in APACHE_MODULES


def collect_licences(
    out: Path,
    *,
    python: str,
    chaquopy: str,
    libraries: Sequence[str],
    bootstrap: Path,
    requirements: Path,
    ffmpeg: Path | None = None,
    python_text: Path | None = None,
) -> list[str]:
    """Writes ``out/licences/``: the license texts and their inventory, README.txt. Returns
    what is missing, also written at the end of README.txt. ``python_text``: the license of
    Python, by default that of the Python running this script.
    """
    folder = out / LICENCES
    remove_tree(folder)
    folder.mkdir(parents=True)
    notes: list[str] = []

    def put(component: str | None, name: str, data: bytes) -> str:
        relative = name if component is None else f"{component}/{name}"
        target = folder / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return relative

    def text(name: str) -> bytes:
        return (TEXTS / name).read_bytes()

    rows = [
        Row(
            APP_NAME,
            __version__,
            "GPL-3.0-or-later",
            [put(APP_NAME, "LICENSE", (ROOT / "LICENSE").read_bytes())],
        )
    ]
    python_row = Row("Python", python, "PSF-2.0")
    licence = python_licence() if python_text is None else python_text
    if licence is None or not licence.is_file():
        notes.append(f"Python: LICENSE.txt not found in {sys.base_prefix}.")
    else:
        kept = without_windows_conditions(licence.read_text(encoding="utf-8"))
        python_row.files.append(put("Python", "LICENSE.txt", kept.encode("utf-8")))
    rows.append(python_row)
    for component, declared, name in PYTHON_LIBRARIES:
        if name == APACHE:
            shown = put(None, APACHE, text(APACHE))
        else:
            shown = put(component, "LICENSE", text(name))
        rows.append(Row(component, "in Python", declared, [shown]))

    rows.append(
        Row("Chaquopy", chaquopy, "MIT", [put("Chaquopy", "LICENSE.txt", text("Chaquopy.txt"))])
    )
    rows += _packaged_rows(bootstrap, notes, put)  # setuptools (pkg_resources), pyelftools
    archives = sorted(requirements.glob("requirements-*.imy")) if requirements.is_dir() else []
    if not archives:
        notes.append(
            f"{requirements}: no requirements-*.imy, "
            "the licenses of bdmvkit and udfkit are missing."
        )
    for archive in archives:
        rows += _packaged_rows(archive, notes, put)

    versions = sorted({version for path in FONTS.glob("*.ttf") if (version := font_version(path))})
    if not versions:
        notes.append(f"Liberation Sans: no version found in the fonts of {FONTS}.")
    fonts = put("Liberation", "LICENSE", (FONTS / "LICENSE").read_bytes())
    rows.append(Row("Liberation Sans", ", ".join(versions) or "?", "OFL-1.1", [fonts]))

    ffmpeg_readme = None if ffmpeg is None else ffmpeg / "README.txt"
    with_ffmpeg = ffmpeg_readme is not None and ffmpeg_readme.is_file()
    if with_ffmpeg:
        assert ffmpeg is not None and ffmpeg_readme is not None
        found = _FFMPEG_VERSION.search(ffmpeg_readme.read_text(encoding="utf-8"))
        files = [f"../ffmpeg/{path.name}" for path in sorted(ffmpeg.iterdir()) if path.is_file()]
        rows.append(
            Row("ffmpeg, x264", found.group(1) if found else "?", "GPL-2.0-or-later", files)
        )

    apache_libraries = [library for library in libraries if apache_licensed(library)]
    others = [library for library in libraries if not apache_licensed(library)]
    notes += [
        f"{library}: Android library whose license tools/android_licences.py does not know."
        for library in others
    ]

    lines = [
        f"Licenses of the components embedded in {APP_NAME} {__version__} for Android",
        f"Made with Chaquopy {chaquopy} and its Python {python}.",
        "",
        f"{APP_NAME} is free software: you can redistribute it and modify it under the terms of",
        "the GNU General Public License, version 3 or later (BDStyler/LICENSE). It comes with",
        f"no warranty. {COPYRIGHT}.",
        f"Source code: {PROJECT_URL} (tag v{__version__}).",
        "",
        f"{'Component':<20}{'Version':<12}Declared license",
    ]
    for row in rows:
        lines.append(f"{row.component:<20}{row.version:<12}{row.licence}")
        lines += [f"    {name}" for name in row.files] or ["    (no file)"]
    lines += [
        "",
        f"Python {python}, as Chaquopy builds it for Android, holds OpenSSL, libffi, bzip2 and",
        "Zstandard (above), then SQLite, in the public domain, and xz, in the public domain or",
        "under the 0BSD license: neither asks for a notice. The code of Python under other",
        f"licenses: https://docs.python.org/{python}/license.html",
        "The runtime of Chaquopy holds pkg_resources, from setuptools, and pyelftools (above).",
    ]
    if with_ffmpeg:
        lines += [
            "ffmpeg is built with x264. Their sources are published with each release of",
            f"{APP_NAME}, next to the application: "
            f"{APP_NAME}-{__version__}-android-arm64-ffmpeg-sources.tar.",
        ]
    else:
        lines.append("This build embeds neither ffmpeg nor x264.")
    lines += ["", f"Android libraries, under the Apache License, version 2.0 ({APACHE}):"]
    lines += [f"    {library}" for library in apache_libraries] or ["    (none)"]
    if others:
        lines += [
            "",
            "Android libraries of unknown license:",
            *[f"    {library}" for library in others],
        ]
    if notes:
        lines += ["", "Gaps found by tools/android_licences.py:", *[f"- {note}" for note in notes]]
    (folder / INVENTORY).write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return notes


def _packaged_rows(
    archive: Path, notes: list[str], put: Callable[[str | None, str, bytes], str]
) -> list[Row]:
    if not archive.is_file():
        notes.append(f"{archive}: not found, the licenses of the packages inside are missing.")
        return []
    rows = []
    for package in packaged(archive):
        files = [put(package.name, name, data) for name, data in package.texts.items()]
        rows.append(Row(package.name, package.version, package.licence, files))
        note = missing_licence_text(package.name, package.licence, package.texts)
        if note is not None:
            notes.append(note)
    return rows


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.partition("\n")[0])
    parser.add_argument("--python", required=True, help="version of the Python of Chaquopy (3.15)")
    parser.add_argument("--chaquopy", required=True, help="version of Chaquopy (17.2.0)")
    parser.add_argument(
        "--libraries",
        type=Path,
        required=True,
        help="the Android libraries: group:name:version, one per line",
    )
    parser.add_argument(
        "--bootstrap", type=Path, required=True, help="bootstrap.imy, the runtime of Chaquopy"
    )
    parser.add_argument(
        "--requirements",
        type=Path,
        required=True,
        help="folder of the requirements-*.imy of Chaquopy",
    )
    parser.add_argument(
        "--ffmpeg", type=Path, help="assets/ffmpeg of android/ffmpeg/build.sh, if built"
    )
    parser.add_argument("out", type=Path, help="folder that receives licences/")
    arguments = parser.parse_args(argv)
    libraries = arguments.libraries.read_text(encoding="utf-8").split()
    notes = collect_licences(
        arguments.out,
        python=arguments.python,
        chaquopy=arguments.chaquopy,
        libraries=libraries,
        bootstrap=arguments.bootstrap,
        requirements=arguments.requirements,
        ffmpeg=arguments.ffmpeg,
    )
    for note in notes:
        print(f"Licenses: {note}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
