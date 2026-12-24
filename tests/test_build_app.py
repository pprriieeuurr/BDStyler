"""Build script of the standalone application (``tools/build_app.py``), without PyInstaller.

The build itself (several minutes) is started by hand or by the continuous integration; these
tests cover what prepares it and judges it, on each system: layout of the application, spec
file and arguments, resources, macOS bundle, licenses, checks of the folder, reading of the
self-test, the command line actually started.
"""

from __future__ import annotations

import importlib.util
import itertools
import json
import os
import plistlib
import stat
import struct
import subprocess
import sys
from datetime import datetime
from importlib import metadata
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from bdstyler import i18n
from bdstyler.core.project_io import FILE_EXTENSION
from bdstyler.core.user_templates import FILE_EXTENSION as TEMPLATE_EXTENSION

ROOT = Path(__file__).resolve().parents[1]
PINS = {"pyinstaller": "6.22.3", "bdmvkit": "0.8.0", "udfkit": "0.2.1"}
SYSTEMS = ("win32", "darwin", "linux")


def load_tool() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "bdstyler_build_app", ROOT / "tools" / "build_app.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # dataclasses looks for it there
    spec.loader.exec_module(module)
    return module


build_app = load_tool()


def fake_app(folder: Path, *, system: str = "win32") -> Path:
    """An application as PyInstaller leaves it, without the real files: a folder, or on macOS
    a bundle (modules in Contents/Frameworks, data in Contents/Resources), with the catalog
    and the Qt translations of each language of the sources.
    """
    app = build_app.app_path(folder, system)
    runtime = build_app.runtime_dir(app, system)
    data = app / "Contents" / "Resources" if system == "darwin" else runtime
    qt_languages = [language for language in build_app.interface_languages() if language != "en"]
    platforms = runtime / "PySide6" / "plugins" / "platforms"
    offscreen = build_app.OFFSCREEN_PLUGINS.get(system)
    files = [
        build_app.executable_path(app, system),
        build_app.cli_executable_path(app, system),
        platforms / build_app.PLATFORM_PLUGINS[system],
        *([] if offscreen is None else [platforms / offscreen]),
        *(data / "PySide6" / "translations" / f"qtbase_{name}.qm" for name in qt_languages),
        *(runtime / "bdstyler" / "locale" / catalog.name for catalog in build_app.catalogs()),
        runtime / "bdmvkit-0.8.0.dist-info" / "METADATA",
        runtime / "udfkit-0.2.1.dist-info" / "METADATA",
        build_app.licences_dir(app, system) / "README.txt",
    ]
    for path in files:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"")
    return app


def report(**changes: Any) -> dict[str, Any]:
    """Self-test report of a complete application, modifiable."""
    data: dict[str, Any] = {
        "format": "bdstyler-self-test",
        "frozen": True,
        "python": "3.15.0",
        "machine": "ARM64",
        "platform": "windows",
        "libraries": {"bdmvkit": "0.8.0", "udfkit": "0.2.1"},
        "languages": list(build_app.interface_languages()),
        "checks": [{"name": "Qt", "ok": True, "detail": "Qt 6.12.1"}],
        "information": [],
    }
    data.update(changes)
    return data


def answer(code: int = 0, stdout: str = "", stderr: str = "") -> Any:
    """A ``subprocess.run`` replacement that records the commands and always answers the same."""

    def run(command: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        run.commands.append(command)  # type: ignore[attr-defined]
        return subprocess.CompletedProcess(command, code, stdout, stderr)

    run.commands = []  # type: ignore[attr-defined]
    return run


def macho(
    minimum: tuple[int, int], *, old: bool = False, order: str = "<", platform: int = 1
) -> bytes:
    """A Mach-O image (64 bits) reduced to its header and two load commands: a segment, then
    the oldest system it accepts, as LC_BUILD_VERSION writes it (``old``: LC_VERSION_MIN_MACOSX).
    """
    version = minimum[0] << 16 | minimum[1] << 8
    if old:
        told = struct.pack(f"{order}IIII", 0x24, 16, version, version)
    else:
        told = struct.pack(f"{order}IIIIII", 0x32, 24, platform, version, version, 0)
    commands = struct.pack(f"{order}II", 0x19, 72) + bytes(64) + told
    header = struct.pack(f"{order}IIIIIII", 0xFEEDFACF, 0x0100000C, 0, 6, 2, len(commands), 0)
    return header + bytes(4) + commands


def universal(images: list[bytes], *, wide: bool = False) -> bytes:
    """A universal file: the table of its images (``wide``: with 64-bit offsets), then them."""
    entry = ">IIQQII" if wide else ">IIIII"
    start = 8 + len(images) * struct.calcsize(entry)
    table, body = b"", b""
    for number, image in enumerate(images):
        place = (start + len(body), len(image), 0)
        table += struct.pack(entry, 0x01000007 + number, 3, *place, *([0] if wide else []))
        body += image
    magic = 0xCAFEBABF if wide else 0xCAFEBABE
    return struct.pack(">II", magic, len(images)) + table + body


class TestLayout:
    def test_a_folder_on_windows_and_linux(self, tmp_path: Path) -> None:
        for system, executable, cli in (
            ("win32", "BDStyler.exe", "bdstyler-cli.exe"),
            ("linux", "BDStyler", "bdstyler-cli"),
        ):
            app = build_app.app_path(tmp_path, system)
            assert app == tmp_path / "BDStyler"
            assert build_app.executable_path(app, system) == app / executable
            assert build_app.cli_executable_path(app, system) == app / cli
            assert build_app.runtime_dir(app, system) == app / "_internal"
            assert build_app.licences_dir(app, system) == app / "licences"

    def test_a_bundle_on_macos(self, tmp_path: Path) -> None:
        app = build_app.app_path(tmp_path, "darwin")
        assert app == tmp_path / "BDStyler.app"
        contents = app / "Contents"
        assert build_app.executable_path(app, "darwin") == contents / "MacOS" / "BDStyler"
        assert build_app.cli_executable_path(app, "darwin") == contents / "MacOS" / "bdstyler-cli"
        assert build_app.runtime_dir(app, "darwin") == contents / "Frameworks"
        assert build_app.licences_dir(app, "darwin") == contents / "Resources" / "licences"

    def test_pyinstaller_also_replaces_the_bundle_on_macos(self, tmp_path: Path) -> None:
        folder = (tmp_path / "BDStyler", "_internal")
        assert build_app.previous_outputs(tmp_path, "linux") == [folder]
        assert build_app.previous_outputs(tmp_path, "darwin") == [
            folder,
            (tmp_path / "BDStyler.app", "Contents"),
        ]


class TestPrerequisites:
    def test_versions_come_from_the_extras_of_pyproject(self) -> None:
        assert build_app.required_versions() == PINS

    def test_missing_or_wrong_versions_stop_the_build(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        installed = {"pyinstaller": "6.22.3", "bdmvkit": "0.7.0"}
        monkeypatch.setattr(build_app, "installed_version", installed.get)
        monkeypatch.setattr(build_app, "missing_files", lambda name: [])
        with pytest.raises(build_app.BuildError) as caught:
            build_app.check_prerequisites(PINS)
        message = str(caught.value)
        assert "bdmvkit 0.8.0 expected, 0.7.0 installed" in message
        assert "udfkit 0.2.1 expected, missing" in message
        assert "pyinstaller" not in message  # the right version is installed
        assert "--require-hashes" in message and "--force-reinstall" not in message

    def test_a_damaged_install_asks_for_a_reinstall(self, monkeypatch: pytest.MonkeyPatch) -> None:
        lost = "PyInstaller/hooks/rthooks/pyi_rth_mplconfig.py"
        monkeypatch.setattr(build_app, "installed_version", PINS.get)
        monkeypatch.setattr(
            build_app, "missing_files", lambda name: [lost] if name == "pyinstaller" else []
        )
        with pytest.raises(build_app.BuildError) as caught:
            build_app.check_prerequisites(PINS)
        message = str(caught.value)
        assert "pyinstaller 6.22.3 incomplete: 1 file(s) gone" in message
        assert f"since the installation, including {lost}" in message
        assert "--force-reinstall --require-hashes" in message

    def test_files_gone_since_installation_are_found(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        site = tmp_path / "site-packages"
        info = site / "demo-1.0.dist-info"
        info.mkdir(parents=True)
        (site / "demo").mkdir()
        (site / "demo" / "present.py").write_text("", encoding="utf-8")
        (info / "METADATA").write_text("Name: demo\nVersion: 1.0\n", encoding="utf-8")
        (info / "RECORD").write_text(
            "demo/present.py,sha256=x,0\ndemo/disparu.py,sha256=y,0\ndemo-1.0.dist-info/RECORD,,\n",
            encoding="utf-8",
        )
        found = metadata.PathDistribution(info)
        # What importlib.metadata shows depends on the Python version: 3.15 omits the
        # missing file, 3.11 keeps it. So build_app reads the RECORD itself.
        shown = {str(path) for path in found.files or []}
        assert {"demo/present.py", "demo-1.0.dist-info/RECORD"} <= shown
        monkeypatch.setattr(build_app.metadata, "distribution", lambda name: found)
        assert build_app.missing_files("demo") == ["demo/disparu.py"]

    def test_an_unrelated_folder_is_never_replaced(self, tmp_path: Path) -> None:
        target = tmp_path / "BDStyler"
        build_app.check_target(target)  # missing: nothing to fear
        target.mkdir()
        build_app.check_target(target)  # empty: same
        (target / "notes.txt").write_text("à garder", encoding="utf-8")
        with pytest.raises(build_app.BuildError, match="--out"):
            build_app.check_target(target)
        (target / "_internal").mkdir()  # an application already built: replaceable
        build_app.check_target(target)

    def test_a_bundle_is_recognised_by_its_contents(self, tmp_path: Path) -> None:
        bundle = tmp_path / "BDStyler.app"
        bundle.mkdir()
        (bundle / "notes.txt").write_text("à garder", encoding="utf-8")
        with pytest.raises(build_app.BuildError, match="--out"):
            build_app.check_target(bundle, "Contents")
        (bundle / "Contents").mkdir()
        build_app.check_target(bundle, "Contents")


class TestPreviousBuild:
    @pytest.mark.skipif(sys.platform != "win32", reason="Windows 'read-only' attribute")
    def test_read_only_folders_are_removed(self, tmp_path: Path) -> None:
        app = fake_app(tmp_path)
        for folder in [app, *app.rglob("*")]:
            if folder.is_dir():
                os.chmod(folder, stat.S_IREAD)  # "read-only" attribute
        build_app.clear_previous_build(app, tmp_path / "absent")
        assert not app.exists()

    def test_a_folder_that_cannot_be_removed_stops_the_build(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def refuse(path: Path, **kwargs: Any) -> None:
            raise PermissionError(13, "fichier ouvert", str(path))

        monkeypatch.setattr(build_app.shutil, "rmtree", refuse)
        with pytest.raises(build_app.BuildError, match="application still open"):
            build_app.clear_previous_build(fake_app(tmp_path))


def run_spec(text: str, monkeypatch: pytest.MonkeyPatch) -> dict[str, list[Any]]:
    """Runs a spec file with stand-ins for PyInstaller: its targets keep their arguments, its
    hooks answer for the disc libraries.
    """
    made: dict[str, list[Any]] = {name: [] for name in ("Analysis", "PYZ", "EXE", "COLLECT")}
    made["BUNDLE"] = []

    def target(kind: str) -> type:
        class Target:
            def __init__(self, *args: Any, **kwargs: Any) -> None:
                self.args, self.kwargs = args, kwargs
                made[kind].append(self)
                if kind == "Analysis":  # what the spec reads from it
                    script = Path(args[0][0]).stem
                    self.pure, self.scripts = f"{script}.pure", f"{script}.scripts"
                    self.binaries, self.datas = f"{script}.binaries", f"{script}.datas"

        return Target

    hooks = ModuleType("PyInstaller.utils.hooks")
    hooks.collect_submodules = lambda name: [f"{name}.sub"]  # type: ignore[attr-defined]
    hooks.copy_metadata = lambda name: [(f"/site/{name}.dist-info", f"{name}.dist-info")]  # type: ignore[attr-defined]
    for name in ("PyInstaller", "PyInstaller.utils"):
        monkeypatch.setitem(sys.modules, name, ModuleType(name))
    monkeypatch.setitem(sys.modules, "PyInstaller.utils.hooks", hooks)
    exec(compile(text, "BDStyler.spec", "exec"), {name: target(name) for name in made})
    return made


class TestSpec:
    """The spec file of the two executables, run with stand-ins for PyInstaller."""

    def test_the_arguments_name_the_spec_and_the_folders(self, tmp_path: Path) -> None:
        spec, dist, work = tmp_path / "BDStyler.spec", tmp_path / "dist", tmp_path / "build"
        arguments = build_app.pyinstaller_arguments(spec=spec, dist=dist, work=work)
        assert {"--noconfirm", "--clean"} <= set(arguments) and arguments[-1] == str(spec)
        pairs = set(itertools.pairwise(arguments))
        assert ("--distpath", str(dist)) in pairs and ("--workpath", str(work)) in pairs
        # the options of the application are in the spec: PyInstaller refuses them with one
        assert not {"--name", "--windowed", "--onedir", "--add-data", "--icon"} & set(arguments)

    def test_a_window_and_a_console_in_one_folder(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        icon = tmp_path / "BDStyler.ico"
        versions = {name: tmp_path / f"version-{name}.txt" for name in ("BDStyler", "bdstyler-cli")}
        spec = build_app.pyinstaller_spec(icon=icon, versions=versions, system="win32")
        made = run_spec(spec, monkeypatch)
        source = ROOT / "src" / "bdstyler"
        scripts = [analysis.args[0] for analysis in made["Analysis"]]
        assert scripts == [[str(source / "__main__.py")], [str(source / "cli.py")]]
        gui, cli = made["EXE"]
        assert (gui.kwargs["name"], gui.kwargs["console"]) == ("BDStyler", False)
        assert (cli.kwargs["name"], cli.kwargs["console"]) == ("bdstyler-cli", True)
        for executable, name in ((gui, "BDStyler"), (cli, "bdstyler-cli")):
            assert executable.kwargs["exclude_binaries"] is True  # a folder, not a single file
            assert executable.kwargs["contents_directory"] == "_internal"
            assert executable.kwargs["icon"] == [str(icon)]
            assert executable.kwargs["version"] == str(versions[name])
        (folder,) = made["COLLECT"]
        # the application first: COLLECT and BUNDLE take it for the main executable
        assert folder.args == (gui, "__main__.binaries", "__main__.datas", cli, "cli.binaries",
                               "cli.datas")  # fmt: skip
        assert folder.kwargs["name"] == "BDStyler"
        assert made["BUNDLE"] == []

    def test_the_disc_libraries_and_the_catalogs_follow(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        made = run_spec(build_app.pyinstaller_spec(system="linux"), monkeypatch)
        catalogs = sorted((ROOT / "src" / "bdstyler" / "locale").glob("*.po"))
        assert catalogs
        for analysis in made["Analysis"]:
            assert analysis.kwargs["pathex"] == [str(ROOT / "src")]
            # imported at compile time only: PyInstaller would not see them on its own
            assert analysis.kwargs["hiddenimports"] == ["bdmvkit.sub", "udfkit.sub"]
            assert analysis.kwargs["datas"] == [
                *((str(path), "bdstyler/locale") for path in catalogs),  # where the package reads
                ("/site/bdmvkit.dist-info", "bdmvkit.dist-info"),
                ("/site/udfkit.dist-info", "udfkit.dist-info"),
            ]

    def test_linux_gets_neither_icon_nor_version_resource(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        assert build_app.write_resources(tmp_path, system="linux") == (None, {})
        made = run_spec(build_app.pyinstaller_spec(system="linux"), monkeypatch)
        for executable in made["EXE"]:
            assert executable.kwargs["icon"] is None and executable.kwargs["version"] is None
        assert made["BUNDLE"] == []

    def test_macos_gets_a_bundle_with_its_icns_icon_and_identifier(
        self, qapp: object, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        icon, versions = build_app.write_resources(tmp_path, system="darwin")
        assert icon == tmp_path / "BDStyler.icns" and icon.read_bytes()[:4] == b"icns"
        assert versions == {}
        spec = build_app.pyinstaller_spec(icon=icon, versions=versions, system="darwin")
        made = run_spec(spec, monkeypatch)
        (bundle,) = made["BUNDLE"]
        assert bundle.args == tuple(made["COLLECT"])
        assert bundle.kwargs == {
            "name": "BDStyler.app",
            "icon": str(icon),
            "bundle_identifier": "io.github.pprriieeuurr.bdstyler",
        }


class TestVersionResource:
    @pytest.mark.parametrize(
        ("version", "numbers"),
        [("0.1.0.dev0", (0, 1, 0, 0)), ("1.2", (1, 2, 0, 0)), ("2.3.4.5", (2, 3, 4, 5))],
    )
    def test_four_numbers(self, version: str, numbers: tuple[int, ...]) -> None:
        assert build_app.version_numbers(version) == numbers

    @pytest.mark.parametrize("version", ["dev", "70000.1"])
    def test_unusable_versions(self, version: str) -> None:
        with pytest.raises(build_app.BuildError):
            build_app.version_numbers(version)

    def test_pyinstaller_reads_it(self, tmp_path: Path) -> None:
        versioninfo = pytest.importorskip("PyInstaller.utils.win32.versioninfo")
        path = tmp_path / "version.txt"
        path.write_text(build_app.version_resource("0.1.0.dev0"), encoding="utf-8")
        info = versioninfo.load_version_info_from_text_file(str(path))
        assert (info.ffi.fileVersionMS, info.ffi.fileVersionLS) == (1, 0)  # 0.1 / 0.0
        assert info.ffi.fileFlags == 0x2  # pre-release
        text = str(info)
        assert "'BDStyler.exe'" in text and "'0.1.0.dev0'" in text and "040904B0" in text
        assert "GNU GPL v3 or later" in text  # LegalCopyright

    def test_the_command_line_has_its_own(self) -> None:
        text = build_app.version_resource("0.5.0", "bdstyler-cli")
        assert "StringStruct('OriginalFilename', 'bdstyler-cli.exe')" in text
        assert "StringStruct('InternalName', 'bdstyler-cli')" in text
        assert "StringStruct('FileDescription', 'BDStyler — command line')" in text
        assert "StringStruct('ProductName', 'BDStyler')" in text

    def test_resources_are_written_for_windows(self, qapp: object, tmp_path: Path) -> None:
        icon, versions = build_app.write_resources(tmp_path, system="win32")
        assert icon == tmp_path / "BDStyler.ico" and icon.read_bytes()[:4] == b"\x00\x00\x01\x00"
        names = ("BDStyler", "bdstyler-cli")
        assert versions == {name: tmp_path / f"version-{name}.txt" for name in names}
        for name, path in versions.items():
            text = path.read_text(encoding="utf-8")
            assert "VSVersionInfo(" in text and f"'{name}.exe'" in text


class TestMacBundle:
    def test_the_oldest_macos_comes_from_the_wheel_tags(self) -> None:
        assert build_app.minimum_macos(["cp310-abi3-macosx_14_0_universal2"]) == "14.0"
        assert build_app.minimum_macos(["cp310-abi3-macosx_13_0_universal2"]) == "13.0"
        tags = ["cp310-abi3-macosx_11_0_arm64", "cp310-abi3-macosx_13_5_x86_64"]
        assert build_app.minimum_macos(tags) == "13.5"
        assert build_app.minimum_macos(["cp310-abi3-win_arm64"]) is None

    def test_the_oldest_macos_of_a_binary_is_read_in_its_header(self, tmp_path: Path) -> None:
        file = tmp_path / "library.dylib"
        file.write_bytes(macho((13, 0)))
        assert build_app.macho_minimum(file) == (13, 0)
        file.write_bytes(macho((10, 13), old=True))  # the command of before Xcode 10
        assert build_app.macho_minimum(file) == (10, 13)
        file.write_bytes(macho((11, 0), order=">"))
        assert build_app.macho_minimum(file) == (11, 0)
        file.write_bytes(macho((17, 0), platform=2))  # iOS: says nothing of macOS
        assert build_app.macho_minimum(file) is None
        # universal: the newest of what its architectures ask, whichever comes first
        for wide in (False, True):
            file.write_bytes(universal([macho((11, 0)), macho((13, 0))], wide=wide))
            assert build_app.macho_minimum(file) == (13, 0)
            file.write_bytes(universal([macho((15, 0)), macho((10, 13), old=True)], wide=wide))
            assert build_app.macho_minimum(file) == (15, 0)

    def test_a_file_that_is_not_a_binary_tells_no_macos(self, tmp_path: Path) -> None:
        file = tmp_path / "file"
        for content in (
            b"",
            b"\xcf\xfa",
            b"#!/bin/sh\n",
            macho((13, 0))[:40],  # cut in its commands
            b"\xca\xfe\xba\xbe\x00\x00\x00\x34" + bytes(64),  # a Java class: version 52
            b"\xca\xfe\xba\xbe\x00\x00\x00\x02" + bytes(8),  # a table cut short
        ):
            file.write_bytes(content)
            assert build_app.macho_minimum(file) is None, content
        assert build_app.macho_minimum(tmp_path / "absent") is None

    def test_the_bundle_asks_for_no_newer_macos_than_promised(self, tmp_path: Path) -> None:
        assert build_app.MACOS_MINIMUM == (13, 0)  # the README and the user guides say so
        app = tmp_path / "BDStyler.app"
        frameworks = app / "Contents" / "Frameworks"
        (frameworks / "PySide6").mkdir(parents=True)
        (app / "Contents" / "MacOS").mkdir()
        (app / "Contents" / "MacOS" / "BDStyler").write_bytes(macho((10, 13), old=True))
        (frameworks / "QtCore").write_bytes(universal([macho((13, 0)), macho((13, 0))]))
        (frameworks / "Python").write_bytes(macho((10, 15)))
        (app / "Contents" / "Info.plist").write_bytes(b"<plist/>")
        check = build_app.macos_check(app, "13.0")
        assert (check.name, check.ok) == ("oldest macOS", True)
        assert check.detail == "Info.plist 13.0; 3 binaries, 13.0 at most"
        # Qt for Python 6.11.3: bindings that say macOS 15 in a wheel tagged for macOS 13
        (frameworks / "PySide6" / "QtCore.abi3.so").write_bytes(macho((15, 0)))
        (frameworks / "libshiboken6.abi3.6.11.dylib").write_bytes(macho((15, 0)))
        (frameworks / "libpyside6.abi3.6.11.dylib").write_bytes(macho((15, 0)))
        check = build_app.macos_check(app, "13.0")
        assert check.ok and check.detail.endswith(
            "3 binaries, 13.0 at most; 3 bindings of Qt for Python say 15.0, their wheel 13.0"
        )
        # the wheel of a newer Qt, or one that tells nothing
        assert not build_app.macos_check(app, "14.0").ok
        assert "14.0" in build_app.macos_check(app, "14.0").detail
        assert not build_app.macos_check(app, None).ok
        assert build_app.macos_check(app, "14.0", promised=(14, 0)).ok
        # a library of Qt itself, or Python, built for a newer macOS
        (frameworks / "QtGui").write_bytes(universal([macho((13, 0)), macho((14, 0))]))
        check = build_app.macos_check(app, "13.0")
        assert not check.ok
        assert check.detail == "1 of 7 binaries ask for more than macOS 13.0: QtGui"

    def test_a_bundle_without_binaries_fails_the_macos_check(self, tmp_path: Path) -> None:
        (tmp_path / "Info.plist").write_bytes(b"<plist/>")
        assert not build_app.macos_check(tmp_path, "13.0").ok

    def test_wheel_tags_of_an_installed_package(self) -> None:
        pytest.importorskip("PySide6")
        tags = build_app.wheel_tags("PySide6_Essentials")
        assert tags and all(tag.startswith("cp") for tag in tags)
        assert build_app.wheel_tags("absent-pour-le-test") == []

    def test_information_of_the_bundle(self) -> None:
        information = build_app.bundle_information("0.3.0.dev1", "14.0")
        assert information["CFBundleShortVersionString"] == "0.3.0"  # three numbers
        assert information["CFBundleVersion"] == "0.3.0"
        assert information["CFBundleIdentifier"] == build_app.BUNDLE_ID
        assert information["LSMinimumSystemVersion"] == "14.0"
        assert "GPL" in information["NSHumanReadableCopyright"]
        assert "LSMinimumSystemVersion" not in build_app.bundle_information("1.0")

    def test_the_bundle_speaks_the_languages_of_the_interface(self) -> None:
        # Without them macOS shows its own dialogs (file choosers, menus) in English only.
        information = build_app.bundle_information("1.0")
        assert information["CFBundleDevelopmentRegion"] == "en"
        assert information["CFBundleLocalizations"] == list(i18n.available_languages())
        assert set(information["CFBundleLocalizations"]) == {"de", "en", "es", "fr", "it", "pl"}

    def test_the_bundle_declares_the_project_and_template_files_and_opens_them(self) -> None:
        information = build_app.bundle_information("1.0")
        declared = information["UTExportedTypeDeclarations"]
        assert [kind["UTTypeIdentifier"] for kind in declared] == [
            f"{build_app.BUNDLE_ID}.project",
            f"{build_app.BUNDLE_ID}.template",
        ]
        # a project is a JSON text; a template, a ZIP archive that is not to be unpacked
        assert [kind["UTTypeConformsTo"] for kind in declared] == [["public.json"], ["public.data"]]
        extensions = [
            [f".{name}" for name in kind["UTTypeTagSpecification"]["public.filename-extension"]]
            for kind in declared
        ]
        assert extensions == [[FILE_EXTENSION], [TEMPLATE_EXTENSION]]
        documents = information["CFBundleDocumentTypes"]
        assert [document["LSItemContentTypes"] for document in documents] == [
            [kind["UTTypeIdentifier"]] for kind in declared
        ]
        assert [document["CFBundleTypeRole"] for document in documents] == ["Editor", "Viewer"]
        assert {document["LSHandlerRank"] for document in documents} == {"Owner"}
        assert plistlib.loads(plistlib.dumps(information)) == information  # a property list

    def test_info_plist_is_completed_then_the_bundle_signed_again(self, tmp_path: Path) -> None:
        app = tmp_path / "BDStyler.app"
        plist = app / "Contents" / "Info.plist"
        plist.parent.mkdir(parents=True)
        # PyInstaller makes the bundle a background program: its last executable is a console one
        written = {
            "CFBundleExecutable": "BDStyler",
            "CFBundleShortVersionString": "0.0.0",
            "LSBackgroundOnly": True,
        }
        plist.write_bytes(plistlib.dumps(written))
        run = answer()
        build_app.finish_bundle(app, version="0.3.0", minimum="14.0", run=run)
        information = plistlib.loads(plist.read_bytes())
        assert information["CFBundleExecutable"] == "BDStyler"  # PyInstaller's keys stay
        assert information["CFBundleShortVersionString"] == "0.3.0"
        assert information["LSMinimumSystemVersion"] == "14.0"
        assert "LSBackgroundOnly" not in information  # BDStyler has a window, in the Dock
        assert information["NSHighResolutionCapable"] is True
        assert run.commands == [["codesign", "--force", "--deep", "--sign", "-", str(app)]]

    def test_a_failed_signature_stops_the_build(self, tmp_path: Path) -> None:
        app = tmp_path / "BDStyler.app"
        (app / "Contents").mkdir(parents=True)
        (app / "Contents" / "Info.plist").write_bytes(plistlib.dumps({}))
        with pytest.raises(build_app.BuildError, match=r"codesign failed.*no identity"):
            build_app.finish_bundle(
                app, version="0.3.0", minimum=None, run=answer(1, stderr="no identity")
            )
        with pytest.raises(build_app.BuildError, match=r"unreadable Info.plist"):
            build_app.finish_bundle(tmp_path / "absent.app", version="0.3.0", minimum=None)

    def test_the_signature_is_checked(self, tmp_path: Path) -> None:
        app = tmp_path / "BDStyler.app"
        run = answer(stderr=f"{app}: valid on disk\n{app}: satisfies its Designated Requirement")
        check = build_app.signature_check(app, run=run)
        assert check.ok and check.detail.endswith("satisfies its Designated Requirement")
        assert run.commands == [["codesign", "--verify", "--deep", "--strict", str(app)]]
        broken = answer(1, stderr="a sealed resource is missing or invalid")
        check = build_app.signature_check(app, run=broken)
        assert not check.ok and check.detail == "a sealed resource is missing or invalid"

    def test_without_codesign_the_signature_fails(self, tmp_path: Path) -> None:
        def missing(command: list[str], **kwargs: Any) -> None:
            raise FileNotFoundError(2, "No such file or directory", command[0])

        check = build_app.signature_check(tmp_path / "BDStyler.app", run=missing)
        assert not check.ok and check.detail.startswith("cannot start codesign")


class TestLicences:
    def test_texts_are_copied_and_listed(self, tmp_path: Path) -> None:
        pytest.importorskip("bdmvkit")
        pytest.importorskip("udfkit")
        folder = tmp_path / "BDStyler" / "licences"
        made = datetime(2026, 12, 3, 14, 30)
        notes = build_app.collect_licences(
            folder, made=made, components=("bdmvkit", "udfkit", "absent-pour-le-test")
        )
        assert (folder / "BDStyler" / "LICENSE").read_bytes() == (ROOT / "LICENSE").read_bytes()
        assert (folder / "bdmvkit" / "COPYING.LESSER").is_file()
        assert (folder / "udfkit" / "LICENSE").is_file() and (
            folder / "udfkit" / "NOTICE"
        ).is_file()
        inventory = (folder / "README.txt").read_text(encoding="utf-8")
        assert "Made on 2026-12-03 at 14:30" in inventory
        version = build_app.__version__
        assert f"{'BDStyler':<20}{version:<12}GPL-3.0-or-later" in inventory
        assert "GNU General Public License, version 3 or later" in inventory
        assert f"https://github.com/pprriieeuurr/BDStyler (tag v{version})" in inventory
        assert f"{'bdmvkit':<20}{'0.8.0':<12}LGPL-3.0-or-later" in inventory
        assert f"{'udfkit':<20}{'0.2.1':<12}Apache-2.0" in inventory
        assert "https://doc.qt.io/qt-6/licenses-used-in-qt.html" in inventory
        assert "not chosen" not in inventory
        assert "absent-pour-le-test: not installed, license not copied." in notes
        assert all(f"- {note}" in inventory for note in notes)

    def test_qt_receives_the_lgpl_and_the_gpl_it_completes(self, tmp_path: Path) -> None:
        pytest.importorskip("PySide6")
        folder = tmp_path / "licences"
        components = ("PySide6_Essentials", "shiboken6")
        notes = build_app.collect_licences(
            folder, made=datetime(2026, 12, 3), components=components
        )
        for component in components:
            lesser = (folder / component / "LGPL-3.0.txt").read_text(encoding="utf-8")
            assert "GNU LESSER GENERAL PUBLIC LICENSE" in lesser and "Version 3" in lesser
            gpl = (folder / component / "GPL-3.0.txt").read_bytes()
            assert gpl == (ROOT / "LICENSE").read_bytes()
        assert not [note for note in notes if note.startswith(components)]
        inventory = (folder / "README.txt").read_text(encoding="utf-8")
        qt = metadata.version("PySide6_Essentials")
        assert f"another build of Qt {qt}" in inventory and f"tag v{qt} of" in inventory

    def test_a_declared_gpl_without_its_text_is_flagged(self, tmp_path: Path) -> None:
        commercial = tmp_path / "LicenseRef-Qt-Commercial.txt"
        commercial.write_text("Licensees holding valid commercial Qt licenses…", encoding="utf-8")
        lesser = tmp_path / "COPYING.LESSER"
        lesser.write_text("GNU LESSER GENERAL PUBLIC LICENSE\nVersion 3", encoding="utf-8")
        declared = "LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only"
        note = build_app.missing_licence_text("PySide6_Essentials", declared, [commercial])
        assert note is not None and "no text of the GPL or the LGPL" in note
        assert build_app.missing_licence_text("x", declared, [commercial, lesser]) is None
        assert build_app.missing_licence_text("x", "Apache-2.0", [commercial]) is None
        assert "no license file" in str(build_app.missing_licence_text("x", "MIT", []))


class TestSystemLibraries:
    """Linux: the libraries of the build machine that PyInstaller copies, and their licenses."""

    def test_each_library_gets_its_debian_package(self, tmp_path: Path) -> None:
        runtime = tmp_path / "_internal"
        (runtime / "PySide6").mkdir(parents=True)  # a folder, not a library
        for name in ("libglib-2.0.so.0", "libpython3.15.so.1.0", "libmystere.so.1", "x.zip"):
            (runtime / name).write_bytes(b"")
        documentation = tmp_path / "doc"
        (documentation / "libglib2.0-0").mkdir(parents=True)
        (documentation / "libglib2.0-0" / "copyright").write_text("GLib", encoding="utf-8")
        answers = {
            ("--search", "*/libglib-2.0.so.0"): (
                "libglib2.0-0:amd64: /usr/lib/x86_64-linux-gnu/libglib-2.0.so.0\n"
            ),
            ("--show", f"--showformat={build_app._DPKG_FORMAT}", "libglib2.0-0:amd64"): (
                "2.72.4-0ubuntu2.6\tglib2.0 2.72.4-0ubuntu2.6"
            ),
        }

        def run(command: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
            assert command[0] == "dpkg-query"
            output = answers.get(tuple(command[1:]))
            return subprocess.CompletedProcess(command, 0 if output else 1, output or "", "")

        found = build_app.system_libraries(runtime, run=run, documentation=documentation)
        assert found == [
            build_app.SystemLibrary(
                "libglib-2.0.so.0",
                "libglib2.0-0",
                "2.72.4-0ubuntu2.6",
                "glib2.0 2.72.4-0ubuntu2.6",
                documentation / "libglib2.0-0" / "copyright",
            ),
            build_app.SystemLibrary("libmystere.so.1"),  # Python's own library is not listed
        ]

    def test_without_dpkg_their_origin_is_unknown(self, tmp_path: Path) -> None:
        (tmp_path / "libz.so.1").write_bytes(b"")

        def missing(command: list[str], **kwargs: Any) -> None:
            raise FileNotFoundError(2, "No such file or directory", command[0])

        assert build_app.system_libraries(tmp_path, run=missing) == [
            build_app.SystemLibrary("libz.so.1")
        ]

    def test_their_licenses_are_copied_and_the_gaps_noted(self, tmp_path: Path) -> None:
        copyright_file = tmp_path / "copyright"
        copyright_file.write_text("zlib License", encoding="utf-8")
        libraries = [
            build_app.SystemLibrary(
                "libz.so.1", "zlib1g", "1:1.2.11", "zlib 1:1.2.11", copyright_file
            ),
            build_app.SystemLibrary("libmystere.so.1"),
            build_app.SystemLibrary("libbof.so.2", "libbof2", "1.0", "bof 1.0"),
        ]
        folder = tmp_path / "licences"
        notes = build_app.collect_licences(
            folder, made=datetime(2026, 12, 3), components=(), libraries=libraries
        )
        assert (folder / "system" / "zlib1g.txt").read_text(encoding="utf-8") == "zlib License"
        inventory = (folder / "README.txt").read_text(encoding="utf-8")
        assert f"{'libz.so.1':<32}{'zlib1g 1:1.2.11':<28}zlib 1:1.2.11" in inventory
        assert "    system/zlib1g.txt" in inventory
        assert "libmystere.so.1: system library of unknown origin." in notes
        assert "libbof.so.2: the package libbof2 has no copyright file." in notes


class TestBundle:
    @pytest.mark.parametrize("system", SYSTEMS)
    def test_a_complete_application_passes(self, tmp_path: Path, system: str) -> None:
        checks = build_app.check_bundle(fake_app(tmp_path, system=system), PINS, system=system)
        assert all(check.ok for check in checks), checks
        # Two executables, platform plugin (and, without Windows, the one without display), two
        # metadata, inventory; for each language, its catalog (but French, the language of the
        # code) and its Qt translations (but English, Qt's).
        plugins = 1 if system == "win32" else 2
        assert len(checks) == 5 + plugins + 2 * (len(build_app.interface_languages()) - 1)
        assert {"BDStyler catalog (it)", "Qt translations (it)"} <= {c.name for c in checks}

    def test_the_bundle_is_described_from_its_root(self, tmp_path: Path) -> None:
        checks = build_app.check_bundle(fake_app(tmp_path, system="darwin"), PINS, system="darwin")
        details = {check.name: check.detail for check in checks}
        assert details["executable"] == "Contents/MacOS/BDStyler"
        assert details["command-line executable"] == "Contents/MacOS/bdstyler-cli"
        assert details["Qt platform plugin"] == "libqcocoa.dylib"
        assert details["Qt platform plugin without display"] == "libqoffscreen.dylib"
        assert details["license inventory"] == "Contents/Resources/licences/README.txt"

    def test_the_command_line_draws_offscreen_but_on_windows(self, tmp_path: Path) -> None:
        for system, plugin in (("linux", "libqoffscreen.so"), ("darwin", "libqoffscreen.dylib")):
            app = fake_app(tmp_path / system, system=system)
            next(app.rglob(plugin)).unlink()
            checks = build_app.check_bundle(app, PINS, system=system)
            failed = {c.name: c.detail for c in checks if not c.ok}
            assert failed == {"Qt platform plugin without display": plugin}
        checks = build_app.check_bundle(fake_app(tmp_path / "win32"), PINS, system="win32")
        assert "Qt platform plugin without display" not in [check.name for check in checks]

    def test_each_missing_file_is_named(self, tmp_path: Path) -> None:
        app = fake_app(tmp_path)
        (app / "bdstyler-cli.exe").unlink()
        (app / "_internal" / "PySide6" / "translations" / "qtbase_fr.qm").unlink()
        (app / "_internal" / "bdstyler" / "locale" / "en.po").unlink()
        (app / "_internal" / "udfkit-0.2.1.dist-info" / "METADATA").unlink()
        failed = [c.name for c in build_app.check_bundle(app, PINS, system="win32") if not c.ok]
        assert failed == [
            "command-line executable",
            "BDStyler catalog (en)",
            "Qt translations (fr)",
            "metadata of udfkit",
        ]

    def test_each_language_needs_its_catalog_and_qt_translations(self, tmp_path: Path) -> None:
        app = fake_app(tmp_path)
        checks = build_app.check_bundle(app, PINS, system="win32", languages=["en", "fr", "pt"])
        failed = {c.name: c.detail for c in checks if not c.ok}
        assert failed == {
            "BDStyler catalog (pt)": "bdstyler/locale/pt.po",
            "Qt translations (pt)": "qtbase_pt.qm",
        }

    @pytest.mark.parametrize("system", SYSTEMS)
    def test_an_empty_folder_fails_without_crashing(self, tmp_path: Path, system: str) -> None:
        checks = build_app.check_bundle(tmp_path / "rien", PINS, system=system)
        assert not any(check.ok for check in checks)


class TestSelfTestReport:
    def test_a_complete_report_passes(self) -> None:
        checks = build_app.assess_report(report(), PINS, system="win32")
        assert all(check.ok for check in checks), checks

    def test_each_problem_is_reported(self) -> None:
        bad = report(
            frozen=False,
            platform="offscreen",
            libraries={"bdmvkit": "0.8.0", "udfkit": None},
            checks=[{"name": "icon", "ok": False, "detail": "no application icon"}],
        )
        checks = build_app.assess_report(bad, PINS, system="win32")
        failed = {c.name: c.detail for c in checks if not c.ok}
        assert "self-test: interface languages" not in failed
        assert failed["self-test: icon"] == "no application icon"
        assert "self-test: standalone application" in failed
        assert failed["self-test: embedded versions"] == "udfkit None instead of 0.2.1"
        assert failed["self-test: native Qt platform"] == "'offscreen'"

    @pytest.mark.parametrize(
        ("system", "platform", "native"),
        [
            ("win32", "windows", True),
            ("darwin", "cocoa", True),
            ("linux", "xcb", True),
            ("linux", "wayland", True),
            ("linux", "offscreen", False),
            ("darwin", "windows", False),
        ],
    )
    def test_each_system_has_its_native_platforms(
        self, system: str, platform: str, native: bool
    ) -> None:
        checks = build_app.assess_report(report(platform=platform), PINS, system=system)
        found = [c for c in checks if c.name == "self-test: native Qt platform"]
        assert [c.ok for c in found] == [native]

    def test_without_a_display_the_platform_is_not_judged(self) -> None:
        checks = build_app.assess_report(
            report(platform="offscreen"), PINS, system="linux", native=False
        )
        assert all(check.ok for check in checks)
        assert "self-test: native Qt platform" not in [check.name for check in checks]

    def test_an_application_without_its_catalogs_is_reported(self) -> None:
        checks = build_app.assess_report(
            report(languages=["fr"]), PINS, system="win32", languages=["en", "fr"]
        )
        failed = {c.name: c.detail for c in checks if not c.ok}
        assert failed == {"self-test: interface languages": "fr instead of en, fr"}

    def test_an_unknown_report_is_refused(self) -> None:
        checks = build_app.assess_report({"format": "autre"}, PINS)
        assert [check.ok for check in checks] == [False]


class TestRunSelfCheck:
    def test_the_report_of_the_real_self_test_is_read(self, tmp_path: Path) -> None:
        pytest.importorskip("bdmvkit")
        pytest.importorskip("udfkit")
        environment = dict(os.environ, BDSTYLER_CONFIG_DIR=str(tmp_path / "config"))
        result = build_app.run_self_check(
            [sys.executable, "-m", "bdstyler"], tmp_path / "rapport.json", env=environment
        )
        assert result.problem is None and result.report is not None
        assert result.report["ok"] is True, result.report["checks"]
        assert result.report["frozen"] is False

    def test_a_program_that_cannot_start(self, tmp_path: Path) -> None:
        result = build_app.run_self_check([str(tmp_path / "absent.exe")], tmp_path / "r.json")
        assert result.report is None and not result.refused
        assert str(result.problem).startswith("cannot start")

    def test_a_launch_refused_by_windows_is_recognised(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def refuse(*_: object, **__: object) -> None:
            error = OSError(22, "Une stratégie de contrôle d'application a bloqué ce fichier")
            error.winerror = 4551  # ERROR_SYSTEM_INTEGRITY_POLICY_VIOLATION
            raise error

        monkeypatch.setattr(build_app.subprocess, "run", refuse)
        result = build_app.run_self_check(["BDStyler.exe"], tmp_path / "r.json")
        assert result.refused and "bloqué ce fichier" in str(result.problem)

    def test_a_program_that_hangs_is_stopped(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def hang(*_: object, **__: object) -> None:
            raise subprocess.TimeoutExpired("BDStyler.exe", 120)

        monkeypatch.setattr(build_app.subprocess, "run", hang)
        result = build_app.run_self_check(["BDStyler.exe"], tmp_path / "r.json", timeout=120)
        assert result.report is None and "no answer in 120 s" in str(result.problem)

    def test_a_program_without_report(self, tmp_path: Path) -> None:
        command = [sys.executable, "-c", "import sys; sys.exit(3)"]
        result = build_app.run_self_check(command, tmp_path / "r.json")
        assert result.report is None and str(result.problem).startswith("no report (code 3)")

    def test_the_real_qt_platform_runs_wherever_there_is_a_display(self) -> None:
        user = {"PATH": "x", "QT_QPA_PLATFORM": "offscreen"}
        for system in ("win32", "darwin"):
            assert build_app.self_test_environment(system, user) == {"PATH": "x"}
        for display in ({"DISPLAY": ":99"}, {"WAYLAND_DISPLAY": "wayland-0"}):
            environment = build_app.self_test_environment("linux", {**user, **display})
            assert environment == {"PATH": "x", **display}

    def test_without_a_display_the_self_test_runs_offscreen(self) -> None:
        assert not build_app.has_display("linux", {"PATH": "x"})
        environment = build_app.self_test_environment("linux", {"PATH": "x"})
        assert environment == {"PATH": "x", "QT_QPA_PLATFORM": "offscreen"}


class TestCommandLineCheck:
    """``bdstyler-cli`` started like that of a built application (``check_cli``)."""

    NAMES = ["command line: version", "command line: validate", "command line: compile"]

    def test_the_real_command_line_passes(self, tmp_path: Path) -> None:
        pytest.importorskip("bdmvkit")
        pytest.importorskip("udfkit")
        command = [sys.executable, "-m", "bdstyler.cli"]
        environment = build_app.self_test_environment()
        checks = build_app.check_cli(command, tmp_path / "cli", env=environment)
        assert [check.name for check in checks] == self.NAMES
        assert all(check.ok for check in checks), checks
        # Preferences of its own, in French: the user's are left alone
        settings = tmp_path / "cli" / "config" / "settings.json"
        assert json.loads(settings.read_text(encoding="utf-8"))["language"] == "fr"

    def test_a_command_line_that_cannot_start(self, tmp_path: Path) -> None:
        checks = build_app.check_cli([str(tmp_path / "absent.exe")], tmp_path / "cli")
        assert [check.name for check in checks] == self.NAMES
        assert not any(check.ok for check in checks)
        assert all(check.detail.startswith("cannot start") for check in checks)

    def test_each_wrong_answer_is_told(self, tmp_path: Path) -> None:
        command = [sys.executable, "-c", "print('BDStyler 0.0')"]  # the same answer to all
        checks = build_app.check_cli(command, tmp_path / "cli")
        found = {check.name: (check.ok, check.detail) for check in checks}
        assert found == dict.fromkeys(self.NAMES, (False, "code 0 BDStyler 0.0"))

    def test_a_command_line_that_hangs_is_given_up(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def hang(*_: object, **__: object) -> None:
            raise subprocess.TimeoutExpired("bdstyler-cli", 5)

        monkeypatch.setattr(build_app.subprocess, "run", hang)
        checks = build_app.check_cli(["bdstyler-cli"], tmp_path / "cli", timeout=5)
        assert [check.detail for check in checks] == ["no answer in 5 s"] * 3


class TestInstalledApplication:
    """``--installed`` and ``--judge``: an application installed from a package, judged
    without building anything.
    """

    NATIVE = build_app.NATIVE_PLATFORMS.get(sys.platform, ("offscreen",))[0]

    def test_a_report_written_elsewhere_is_judged(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        path = tmp_path / "report.json"
        path.write_text(json.dumps(report(platform=self.NATIVE)), encoding="utf-8")
        assert build_app.main(["--judge", str(path)]) == 0
        assert "RESULT: installed application checked" in capsys.readouterr().out

    def test_a_failed_check_is_reported(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        path = tmp_path / "report.json"
        failing = report(platform=self.NATIVE, frozen=False)
        path.write_text(json.dumps(failing), encoding="utf-8")
        assert build_app.main(["--judge", str(path)]) == 1
        assert "✗ self-test: standalone application" in capsys.readouterr().out

    @pytest.mark.parametrize("content", [None, "pas du JSON", "[1, 2]"])
    def test_without_a_readable_report_there_is_no_verdict(
        self, tmp_path: Path, content: str | None
    ) -> None:
        path = tmp_path / "report.json"
        if content is not None:
            path.write_text(content, encoding="utf-8")
        assert build_app.main(["--judge", str(path)]) == 3

    def test_the_installed_executable_is_started(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        started: list[list[str]] = []

        def self_check(command: list[str], report_path: Path, **kwargs: Any) -> Any:
            started.append(command)
            return build_app.SelfCheck(report(platform=self.NATIVE))

        def cli_check(command: list[str], folder: Path, **kwargs: Any) -> list[Any]:
            started.append(command)
            return [build_app.Check("command line: version", True, "BDStyler 0.5.0")]

        monkeypatch.setattr(build_app, "run_self_check", self_check)
        monkeypatch.setattr(build_app, "check_cli", cli_check)
        monkeypatch.setattr(build_app, "has_display", lambda *arguments: True)
        executable = tmp_path / "opt" / "BDStyler"
        code = build_app.main(["--installed", str(executable), "--work", str(tmp_path)])
        # bdstyler-cli is next to it: in the folder, in the bundle, in /usr/bin (Debian)
        cli = executable.with_name(build_app.cli_executable_name())
        assert code == 0 and started == [[str(executable)], [str(cli)]]

    def test_a_failing_command_line_fails_the_installed_application(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        def self_check(command: list[str], report_path: Path, **kwargs: Any) -> Any:
            return build_app.SelfCheck(report(platform=self.NATIVE))

        def cli_check(command: list[str], folder: Path, **kwargs: Any) -> list[Any]:
            return [build_app.Check("command line: compile", False, "code 1 sans polices")]

        monkeypatch.setattr(build_app, "run_self_check", self_check)
        monkeypatch.setattr(build_app, "check_cli", cli_check)
        monkeypatch.setattr(build_app, "has_display", lambda *arguments: True)
        executable = tmp_path / "opt" / "BDStyler"
        assert build_app.main(["--installed", str(executable), "--work", str(tmp_path)]) == 1
        assert "✗ command line: compile — code 1 sans polices" in capsys.readouterr().out

    def test_a_built_application_cannot_also_be_judged(self) -> None:
        with pytest.raises(SystemExit):
            build_app.main(["--installed", "a", "--judge", "b"])


def test_nothing_is_built_when_prerequisites_are_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(build_app, "installed_version", lambda name: None)

    def must_not_run(*_: object, **__: object) -> list[str]:
        raise AssertionError("PyInstaller should not have been started")

    monkeypatch.setattr(build_app, "run_pyinstaller", must_not_run)
    code = build_app.main(["--out", str(tmp_path / "dist"), "--work", str(tmp_path / "build")])
    assert code == 2
    assert "ERROR: pyinstaller 6.22.3 expected, missing" in capsys.readouterr().err
    assert not (tmp_path / "dist").exists()
