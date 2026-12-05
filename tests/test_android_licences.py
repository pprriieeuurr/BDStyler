"""Licenses of the Android application (``tools/android_licences.py``), on zips made here like
those of Chaquopy: the build that runs it is that of Gradle, which these tests do not start.
"""

from __future__ import annotations

import importlib.util
import sys
import zipfile
from email.parser import HeaderParser
from pathlib import Path
from types import ModuleType

import pytest

from bdstyler import __version__

ROOT = Path(__file__).resolve().parents[1]
GPL = "                    GNU GENERAL PUBLIC LICENSE\n                       Version 3\n"
LGPL = "                   GNU LESSER GENERAL PUBLIC LICENSE\n                       Version 3\n"
PYTHON_LICENCE = (
    "A. HISTORY OF THE SOFTWARE\n\nPYTHON SOFTWARE FOUNDATION LICENSE VERSION 2\n\n\n"
    "Additional Conditions for this Windows binary build\n"
    "---------------------------------------------------\n\n"
    "This program is linked with and uses Microsoft Distributable Code.\n"
)


def load_tool() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "bdstyler_android_licences", ROOT / "tools" / "android_licences.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # dataclasses looks for it there
    spec.loader.exec_module(module)
    return module


android_licences = load_tool()


def metadata(name: str, version: str, *fields: str) -> str:
    return "\n".join(["Metadata-Version: 2.4", f"Name: {name}", f"Version: {version}", *fields])


def imy(path: Path, files: dict[str, str | bytes]) -> Path:
    """A zip like those of Chaquopy (``.imy``)."""
    with zipfile.ZipFile(path, "w") as zipped:
        for name, data in files.items():
            zipped.writestr(name, data)
    return path


def chaquopy(tmp_path: Path, requirements: dict[str, str | bytes] | None = None) -> dict[str, Path]:
    """The runtime of Chaquopy and the packages of BDStyler, as Chaquopy puts them into the
    application.
    """
    bootstrap = imy(
        tmp_path / "bootstrap.imy",
        {
            "java/__init__.pyc": b"",
            "java/_vendor/pyelftools-0.26.dist-info/METADATA": metadata(
                "pyelftools", "0.26", "License: Public domain"
            ),
            "java/_vendor/pyelftools-0.26.dist-info/LICENSE.txt": "This is free and unencumbered",
            "setuptools-68.2.2.dist-info/": b"",
            "setuptools-68.2.2.dist-info/METADATA": metadata(
                "setuptools", "68.2.2", "Classifier: License :: OSI Approved :: MIT License"
            ),
            "setuptools-68.2.2.dist-info/LICENSE": "Permission is hereby granted",
            "setuptools-68.2.2.dist-info/RECORD": "",
        },
    )
    folder = tmp_path / "requirements"
    folder.mkdir()
    imy(
        folder / "requirements-common.imy",
        requirements
        if requirements is not None
        else {
            "bdmvkit/__init__.py": "",
            "bdmvkit-0.8.0.dist-info/METADATA": metadata(
                "bdmvkit", "0.8.0", "License-Expression: LGPL-3.0-or-later"
            ),
            "bdmvkit-0.8.0.dist-info/licenses/COPYING": GPL,
            "bdmvkit-0.8.0.dist-info/licenses/COPYING.LESSER": LGPL,
            "udfkit-0.2.1.dist-info/METADATA": metadata(
                "udfkit", "0.2.1", "License-Expression: Apache-2.0"
            ),
            "udfkit-0.2.1.dist-info/licenses/LICENSE": "Apache License",
            "udfkit-0.2.1.dist-info/licenses/NOTICE": "udfkit",
        },
    )
    imy(folder / "requirements-arm64-v8a.imy", {})
    python = tmp_path / "LICENSE.txt"
    python.write_text(PYTHON_LICENCE, encoding="utf-8")
    return {"bootstrap": bootstrap, "requirements": folder, "python_text": python}


def ffmpeg_assets(tmp_path: Path) -> Path:
    folder = tmp_path / "ffmpeg"
    folder.mkdir()
    (folder / "README.txt").write_text(
        "ffmpeg and ffprobe of BDStyler for Android\n\n"
        "ffmpeg n9.0.3: https://git.ffmpeg.org/ffmpeg.git, commit 76c070aa\n",
        encoding="utf-8",
    )
    (folder / "COPYING.GPLv2").write_text(GPL, encoding="utf-8")
    (folder / "x264-COPYING").write_text(GPL, encoding="utf-8")
    return folder


LIBRARIES = [
    "androidx.compose.ui:ui-android:1.11.4",
    "com.google.guava:listenablefuture:1.0",
    "org.jetbrains.kotlin:kotlin-stdlib:2.2.10",
]


def collect(tmp_path: Path, **changes: object) -> tuple[list[str], Path]:
    arguments: dict[str, object] = {
        "python": "3.15",
        "chaquopy": "17.2.0",
        "libraries": LIBRARIES,
        "ffmpeg": ffmpeg_assets(tmp_path),
        **chaquopy(tmp_path),
    }
    arguments.update(changes)
    out = tmp_path / "out"
    notes = android_licences.collect_licences(out, **arguments)
    return notes, out / "licences"


def test_the_inventory_names_every_component_and_its_texts(tmp_path):
    notes, folder = collect(tmp_path)
    assert notes == []
    inventory = (folder / "README.txt").read_text(encoding="utf-8")
    assert inventory.startswith(
        f"Licenses of the components embedded in BDStyler {__version__} for Android\n"
    )
    assert f"(tag v{__version__})" in inventory
    for row in (
        f"BDStyler            {__version__:<12}GPL-3.0-or-later\n    BDStyler/LICENSE\n",
        "Python              3.15        PSF-2.0\n    Python/LICENSE.txt\n",
        "OpenSSL             in Python   Apache-2.0\n    Apache-2.0.txt\n",
        "libffi              in Python   MIT\n    libffi/LICENSE\n",
        "bzip2               in Python   bzip2-1.0.6\n    bzip2/LICENSE\n",
        "Zstandard           in Python   BSD-3-Clause\n    Zstandard/LICENSE\n",
        "Chaquopy            17.2.0      MIT\n    Chaquopy/LICENSE.txt\n",
        "pyelftools          0.26        Public domain\n    pyelftools/LICENSE.txt\n",
        "setuptools          68.2.2      MIT License\n    setuptools/LICENSE\n",
        "bdmvkit             0.8.0       LGPL-3.0-or-later\n"
        "    bdmvkit/COPYING\n    bdmvkit/COPYING.LESSER\n",
        "udfkit              0.2.1       Apache-2.0\n    udfkit/LICENSE\n    udfkit/NOTICE\n",
        "Liberation Sans     2.1.5       OFL-1.1\n    Liberation/LICENSE\n",
        "ffmpeg, x264        n9.0.3      GPL-2.0-or-later\n"
        "    ../ffmpeg/COPYING.GPLv2\n    ../ffmpeg/README.txt\n    ../ffmpeg/x264-COPYING\n",
    ):
        assert row in inventory
    assert f"BDStyler-{__version__}-android-arm64-ffmpeg-sources.tar" in inventory
    assert "neither ffmpeg nor x264" not in inventory
    assert (
        "Android libraries, under the Apache License, version 2.0 (Apache-2.0.txt):\n"
        + "".join(f"    {library}\n" for library in LIBRARIES)
        in inventory
    )
    assert "unknown license" not in inventory and "Gaps" not in inventory
    # Every file that the inventory names is there; those of ffmpeg next to licences/.
    named = [line.strip() for line in inventory.splitlines() if line.startswith("    ")]
    for name in named:
        if name.startswith("../ffmpeg/"):
            assert (tmp_path / "ffmpeg" / name.removeprefix("../ffmpeg/")).is_file(), name
        elif ":" not in name:  # not an Android library
            assert (folder / name).is_file(), name
    assert (folder / "BDStyler" / "LICENSE").read_bytes() == (ROOT / "LICENSE").read_bytes()
    assert (folder / "bdmvkit" / "COPYING.LESSER").read_text(encoding="utf-8") == LGPL
    packaged = ROOT / "packaging" / "licenses"
    assert (folder / "Apache-2.0.txt").read_bytes() == (packaged / "Apache-2.0.txt").read_bytes()
    assert (folder / "Chaquopy" / "LICENSE.txt").read_bytes() == (
        packaged / "Chaquopy.txt"
    ).read_bytes()


def test_python_keeps_its_license_without_the_conditions_of_the_windows_build(tmp_path):
    _, folder = collect(tmp_path)
    kept = (folder / "Python" / "LICENSE.txt").read_text(encoding="utf-8")
    assert kept == "A. HISTORY OF THE SOFTWARE\n\nPYTHON SOFTWARE FOUNDATION LICENSE VERSION 2\n"
    unix = "A. HISTORY\n\nZERO-CLAUSE BSD LICENSE\n"
    assert android_licences.without_windows_conditions(unix) == unix


def test_the_license_of_python_is_that_of_its_installation(tmp_path):
    windows = tmp_path / "windows"
    windows.mkdir()
    (windows / "LICENSE.txt").write_text("PSF", encoding="utf-8")
    assert android_licences.python_licence(windows, (3, 15)) == windows / "LICENSE.txt"
    unix = tmp_path / "unix"
    (unix / "lib" / "python3.15").mkdir(parents=True)
    (unix / "lib" / "python3.15" / "LICENSE.txt").write_text("PSF", encoding="utf-8")
    assert android_licences.python_licence(unix, (3, 15)) == unix / "lib/python3.15/LICENSE.txt"
    assert android_licences.python_licence(tmp_path / "missing", (3, 15)) is None


def test_without_ffmpeg_the_inventory_says_so(tmp_path):
    notes, folder = collect(tmp_path, ffmpeg=tmp_path / "not built")
    inventory = (folder / "README.txt").read_text(encoding="utf-8")
    assert notes == []
    assert "This build embeds neither ffmpeg nor x264." in inventory
    assert "ffmpeg, x264" not in inventory and "ffmpeg-sources" not in inventory


def test_an_android_library_of_unknown_license_is_a_gap(tmp_path):
    notes, folder = collect(tmp_path, libraries=[*LIBRARIES, "org.example:mystery:1.0"])
    assert notes == [
        "org.example:mystery:1.0: Android library whose license tools/android_licences.py "
        "does not know."
    ]
    inventory = (folder / "README.txt").read_text(encoding="utf-8")
    assert "Android libraries of unknown license:\n    org.example:mystery:1.0\n" in inventory
    assert inventory.endswith(f"Gaps found by tools/android_licences.py:\n- {notes[0]}\n")


@pytest.mark.parametrize(
    ("library", "known"),
    [
        ("androidx.compose.ui:ui-android:1.11.4", True),
        ("androidx.core:core:1.16.0", True),
        ("org.jetbrains.kotlin:kotlin-stdlib:2.2.10", True),
        ("org.jetbrains.kotlinx:kotlinx-coroutines-core-jvm:1.9.0", True),
        ("org.jetbrains:annotations:23.0.0", True),
        ("com.google.guava:listenablefuture:1.0", True),
        ("org.jspecify:jspecify:1.0.0", True),
        ("org.jetbrains:markdown:0.7.3", False),  # another library of the same group
        ("com.google.guava:guava:33.4.0", False),
        ("androidxx.core:core:1.0", False),
        ("org.jetbrains.kotlinz:other:1.0", False),
    ],
)
def test_the_android_libraries_known_to_be_under_the_apache_license(library, known):
    assert android_licences.apache_licensed(library) is known


def test_a_package_without_its_license_text_is_a_gap(tmp_path):
    other = tmp_path / "other"
    other.mkdir()
    requirements = {
        "bdmvkit-0.8.0.dist-info/METADATA": metadata(
            "bdmvkit", "0.8.0", "License-Expression: LGPL-3.0-or-later"
        ),
        "bdmvkit-0.8.0.dist-info/licenses/NOTICE": "bdmvkit",
        "udfkit-0.2.1.dist-info/METADATA": metadata("udfkit", "0.2.1"),
    }
    notes, folder = collect(tmp_path, **chaquopy(other, requirements))
    assert notes == [
        "bdmvkit: declared license 'LGPL-3.0-or-later', but the package ships no text of the "
        "GPL or the LGPL.",
        "udfkit: the package ships no license file.",
    ]
    inventory = (folder / "README.txt").read_text(encoding="utf-8")
    assert "udfkit              0.2.1       not declared\n    (no file)\n" in inventory


def test_what_chaquopy_did_not_put_is_a_gap(tmp_path):
    notes, folder = collect(
        tmp_path, bootstrap=tmp_path / "missing.imy", requirements=tmp_path / "nothing"
    )
    assert notes == [
        f"{tmp_path / 'missing.imy'}: not found, the licenses of the packages inside are missing.",
        f"{tmp_path / 'nothing'}: no requirements-*.imy, the licenses of bdmvkit and udfkit "
        "are missing.",
    ]
    table = (folder / "README.txt").read_text(encoding="utf-8").partition("\n\nPython 3.15")[0]
    assert "Chaquopy            17.2.0" in table
    assert "setuptools" not in table and "bdmvkit" not in table


def test_a_second_build_replaces_the_licenses_of_the_first(tmp_path):
    _, folder = collect(tmp_path)
    stale = folder / "Old" / "LICENSE"
    stale.parent.mkdir()
    stale.write_text("from a previous build", encoding="utf-8")
    android_licences.collect_licences(
        tmp_path / "out",
        python="3.15",
        chaquopy="17.2.0",
        libraries=LIBRARIES,
        bootstrap=tmp_path / "bootstrap.imy",
        requirements=tmp_path / "requirements",
        python_text=tmp_path / "LICENSE.txt",
    )
    assert not stale.parent.exists()
    assert (folder / "README.txt").is_file()


@pytest.mark.parametrize(
    ("fields", "declared"),
    [
        (["License-Expression: LGPL-3.0-or-later", "License: ignored"], "LGPL-3.0-or-later"),
        (["License: Public domain\n        and more"], "Public domain"),
        (["Classifier: License :: OSI Approved :: MIT License"], "MIT License"),
        (["Classifier: Programming Language :: Python"], "not declared"),
    ],
)
def test_the_license_that_a_package_declares(fields, declared):
    parsed = HeaderParser().parsestr(metadata("package", "1.0", *fields))
    assert android_licences.declared_licence(parsed) == declared


def test_the_fonts_give_their_version(tmp_path):
    fonts = sorted(android_licences.FONTS.glob("*.ttf"))
    assert len(fonts) == 4
    assert {android_licences.font_version(font) for font in fonts} == {"2.1.5"}
    not_a_font = tmp_path / "LICENSE"
    not_a_font.write_text("SIL OPEN FONT LICENSE", encoding="utf-8")
    assert android_licences.font_version(not_a_font) is None
    assert android_licences.font_version(tmp_path / "missing.ttf") is None


def test_the_texts_that_no_package_ships():
    texts = android_licences.TEXTS
    apache = (texts / "Apache-2.0.txt").read_text(encoding="utf-8")
    assert "Version 2.0, January 2004" in apache
    assert apache.rstrip().endswith("END OF TERMS AND CONDITIONS")
    chaquopy_text = (texts / "Chaquopy.txt").read_text(encoding="utf-8")
    assert chaquopy_text.startswith("Copyright (c) 2017-2025 Chaquo Ltd and contributors\n")
    assert "Permission is hereby granted, free of charge" in chaquopy_text
    assert "Julian R Seward" in (texts / "bzip2.txt").read_text(encoding="utf-8")
    assert "Anthony Green" in (texts / "libffi.txt").read_text(encoding="utf-8")
    assert "For Zstandard software" in (texts / "Zstandard.txt").read_text(encoding="utf-8")


def test_the_command_line(tmp_path, capsys):
    places = chaquopy(tmp_path)
    libraries = tmp_path / "libraries.txt"
    libraries.write_text(
        "\n".join([*LIBRARIES, "org.example:mystery:1.0"]) + "\n", encoding="utf-8"
    )
    code = android_licences.main(
        [
            "--python",
            "3.15",
            "--chaquopy",
            "17.2.0",
            "--libraries",
            str(libraries),
            "--bootstrap",
            str(places["bootstrap"]),
            "--requirements",
            str(places["requirements"]),
            str(tmp_path / "out"),
        ]
    )
    assert code == 0  # the build goes on, as that of the desktop applications
    assert capsys.readouterr().out == (
        "Licenses: org.example:mystery:1.0: Android library whose license "
        "tools/android_licences.py does not know.\n"
    )
    inventory = (tmp_path / "out" / "licences" / "README.txt").read_text(encoding="utf-8")
    assert "This build embeds neither ffmpeg nor x264." in inventory
    assert "    androidx.compose.ui:ui-android:1.11.4\n" in inventory
