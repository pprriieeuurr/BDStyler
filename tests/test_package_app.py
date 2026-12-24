"""Packages of a release (``tools/package_app.py``), without Inno Setup, hdiutil or dpkg-deb.

The continuous integration makes the real packages on each system, then installs them and
starts the application they hold; these tests cover their names, their content and the
commands that make them.
"""

from __future__ import annotations

import codecs
import configparser
import importlib.util
import itertools
import re
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path
from types import ModuleType
from typing import Any
from xml.etree import ElementTree

import pytest

from bdstyler import i18n
from bdstyler.core.project_io import FILE_EXTENSION
from bdstyler.core.user_templates import FILE_EXTENSION as TEMPLATE_EXTENSION

ROOT = Path(__file__).resolve().parents[1]
#: Name of each interface language in Inno Setup (its messages: ``Languages\<Name>.isl``).
INNO_LANGUAGES = {
    "de": "german",
    "en": "english",
    "es": "spanish",
    "fr": "french",
    "it": "italian",
    "pl": "polish",
}


def load_tool() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "bdstyler_package_app", ROOT / "tools" / "package_app.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


package_app = load_tool()
VERSION = package_app.__version__


def fake_app(folder: Path) -> Path:
    """A built application, reduced to a few files."""
    app = folder / "BDStyler"
    for relative in ("BDStyler", "bdstyler-cli", "_internal/libdemo.so.1", "licences/README.txt"):
        path = app / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"x" * 3000)
    return app


def recorder(*codes: int) -> Any:
    """A ``subprocess.run`` replacement that records the commands; it answers the given return
    codes in turn, then 0.
    """
    answers = list(codes)

    def run(command: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        run.commands.append(command)  # type: ignore[attr-defined]
        code = answers.pop(0) if answers else 0
        return subprocess.CompletedProcess(command, code, "", "busy" if code else "")

    run.commands = []  # type: ignore[attr-defined]
    return run


class TestNames:
    @pytest.mark.parametrize(
        ("system", "machine", "arch"),
        [
            ("win32", "amd64", "x64"),
            ("win32", "arm64", "arm64"),
            ("darwin", "x86_64", "x64"),
            ("darwin", "arm64", "arm64"),
            ("linux", "x86_64", "x64"),
            ("linux", "aarch64", "arm64"),
        ],
    )
    def test_architecture(self, system: str, machine: str, arch: str) -> None:
        assert package_app.architecture(system, machine) == arch

    def test_an_unknown_architecture_must_be_given(self) -> None:
        with pytest.raises(package_app.PackageError, match="--arch"):
            package_app.architecture("linux", "riscv64")

    def test_this_python_has_a_known_architecture(self) -> None:
        assert package_app.architecture() in ("x64", "arm64")

    @pytest.mark.parametrize(
        ("version", "debian"),
        [("0.3.0", "0.3.0"), ("0.3.0.dev1", "0.3.0~dev1"), ("1.0rc2", "1.0~rc2")],
    )
    def test_pre_releases_sort_before_the_release_in_debian(
        self, version: str, debian: str
    ) -> None:
        assert package_app.debian_version(version) == debian

    def test_names_of_each_system(self) -> None:
        assert package_app.package_names("0.3.0", "win32", "arm64") == {
            "portable": "BDStyler-0.3.0-windows-arm64-portable.zip",
            "installer": "BDStyler-0.3.0-windows-arm64-setup.exe",
        }
        assert package_app.package_names("0.3.0", "darwin", "x64") == {
            "disk image": "BDStyler-0.3.0-macos-x64.dmg"
        }
        assert package_app.package_names("0.3.0", "linux", "x64") == {
            "portable": "BDStyler-0.3.0-linux-x64.tar.gz",
            "debian": "bdstyler_0.3.0_amd64.deb",
        }

    def test_the_application_is_a_bundle_on_macos(self, tmp_path: Path) -> None:
        assert package_app.app_path(tmp_path, "darwin") == tmp_path / "BDStyler.app"
        assert package_app.app_path(tmp_path, "linux") == tmp_path / "BDStyler"


class TestArchives:
    def test_the_zip_holds_the_folder_under_its_name(self, tmp_path: Path) -> None:
        app = fake_app(tmp_path)
        target = tmp_path / "app.zip"
        package_app.write_zip(app, target)
        with zipfile.ZipFile(target) as archive:
            names = archive.namelist()
            assert archive.testzip() is None
        assert "BDStyler/BDStyler" in names and "BDStyler/licences/README.txt" in names
        assert all(name.startswith("BDStyler/") for name in names)

    def test_the_tar_belongs_to_root(self, tmp_path: Path) -> None:
        app = fake_app(tmp_path)
        target = tmp_path / "app.tar.gz"
        package_app.write_tar(app, target)
        with tarfile.open(target) as archive:
            members = {member.name: member for member in archive.getmembers()}
        assert "BDStyler/_internal/libdemo.so.1" in members
        assert all(name.split("/")[0] == "BDStyler" for name in members)
        assert {(m.uid, m.gid, m.uname, m.gname) for m in members.values()} == {
            (0, 0, "root", "root")
        }

    @pytest.mark.skipif(sys.platform == "win32", reason="POSIX execution rights")
    def test_the_tar_keeps_execution_rights(self, tmp_path: Path) -> None:
        app = fake_app(tmp_path)
        (app / "BDStyler").chmod(0o755)
        target = tmp_path / "app.tar.gz"
        package_app.write_tar(app, target)
        with tarfile.open(target) as archive:
            assert archive.getmember("BDStyler/BDStyler").mode & 0o111


def inno_script() -> str:
    """The script of the Windows installer. Its BOM makes Inno Setup read it as UTF-8, rather
    than in the code page of the machine that compiles it.
    """
    raw = package_app.INNO_SCRIPT.read_bytes()
    assert raw.startswith(codecs.BOM_UTF8)
    return raw.decode("utf-8-sig")


class TestWindowsInstaller:
    def test_the_script_gets_every_definition_it_uses(self, tmp_path: Path) -> None:
        command = package_app.inno_command(
            Path("ISCC.exe"), app=tmp_path / "BDStyler", out=tmp_path, arch="arm64",
            name="BDStyler-0.3.0-windows-arm64-setup.exe", icon=tmp_path / "BDStyler.ico",
            version="0.3.0",
        )  # fmt: skip
        definitions = dict(
            argument[2:].split("=", 1) for argument in command if argument.startswith("/D")
        )
        script = inno_script()
        used = set(re.findall(r"\{#(\w+)\}", script))
        assert used and used == set(definitions)
        assert definitions["VersionNumbers"] == "0.3.0.0"
        assert definitions["Architecture"] == "arm64"
        assert definitions["OutputName"] == "BDStyler-0.3.0-windows-arm64-setup"
        assert definitions["SourceDir"] == str(tmp_path / "BDStyler")
        assert command[0] == "ISCC.exe" and command[-1] == str(package_app.INNO_SCRIPT)

    def test_the_installer_speaks_each_language_of_the_interface(self) -> None:
        script = inno_script()
        declared = re.findall(r'^Name: "(\w+)"; MessagesFile: ', script, re.MULTILINE)
        wanted = [INNO_LANGUAGES[language] for language in i18n.available_languages()]
        assert sorted(declared) == sorted(wanted)
        for name in declared:
            for message in ("AssociateProjects", "ProjectFile", "TemplateFile"):
                assert re.search(rf"^{name}\.{message}=\S", script, re.MULTILINE), (name, message)

    @pytest.mark.parametrize(
        ("extension", "kind"),
        [(FILE_EXTENSION, "BDStyler.Project"), (TEMPLATE_EXTENSION, "BDStyler.Template")],
    )
    def test_the_installer_associates_projects_and_templates(
        self, extension: str, kind: str
    ) -> None:
        entries = [line for line in inno_script().splitlines() if line.startswith("Root: HKA;")]
        keys = {entry.split('Subkey: "', 1)[1].split('"', 1)[0] for entry in entries}
        assert {
            rf"Software\Classes\{extension}\OpenWithProgids",
            rf"Software\Classes\{kind}",
            rf"Software\Classes\{kind}\DefaultIcon",
            rf"Software\Classes\{kind}\shell\open\command",
        } <= keys
        assert any(f'ValueName: "{extension}"' in entry for entry in entries)  # SupportedTypes
        assert all(entry.endswith("Tasks: associate") for entry in entries)

    def test_an_x64_installer_also_runs_on_arm64_windows(self, tmp_path: Path) -> None:
        command = package_app.inno_command(
            Path("ISCC.exe"), app=tmp_path, out=tmp_path, arch="x64", name="setup.exe",
            icon=tmp_path / "i.ico", version="1.2.3.dev4",
        )  # fmt: skip
        assert "/DArchitecture=x64compatible" in command
        assert "/DVersionNumbers=1.2.3.4" in command

    def test_the_compiler_is_found_in_its_usual_folder(self, tmp_path: Path) -> None:
        iscc = tmp_path / "x86" / "Inno Setup 6" / "ISCC.exe"
        iscc.parent.mkdir(parents=True)
        iscc.write_bytes(b"")
        environ = {"PATH": str(tmp_path / "empty"), "ProgramFiles(x86)": str(tmp_path / "x86")}
        assert package_app.find_iscc(environ) == iscc
        assert package_app.find_iscc({"PATH": str(tmp_path / "empty")}) is None


class TestDiskImage:
    def test_the_bundle_and_a_link_to_applications(self, tmp_path: Path) -> None:
        app = tmp_path / "BDStyler.app"
        run = recorder()
        package_app.write_dmg(app, tmp_path / "x.dmg", work=tmp_path / "work", run=run)
        staging = tmp_path / "work" / "dmg"
        ditto, link, create = run.commands
        assert ditto == ["ditto", str(app), str(staging / "BDStyler.app")]
        assert link == ["ln", "-s", "/Applications", str(staging / "Applications")]
        assert create[:2] == ["hdiutil", "create"] and create[-1] == str(tmp_path / "x.dmg")
        assert ("-srcfolder", str(staging)) in itertools.pairwise(create)
        assert ("-volname", f"BDStyler {VERSION}") in itertools.pairwise(create)

    def test_a_busy_hdiutil_is_tried_again(self, tmp_path: Path) -> None:
        pauses: list[float] = []
        run = recorder(0, 0, 1, 1)  # ditto, ln, then hdiutil busy twice
        package_app.write_dmg(
            tmp_path / "BDStyler.app", tmp_path / "x.dmg", work=tmp_path, run=run,
            pause=pauses.append,
        )  # fmt: skip
        assert [command[0] for command in run.commands] == ["ditto", "ln", *["hdiutil"] * 3]
        assert pauses == [10.0, 10.0]

    def test_hdiutil_gives_up_after_three_attempts(self, tmp_path: Path) -> None:
        with pytest.raises(package_app.PackageError, match=r"hdiutil failed.*busy"):
            package_app.write_dmg(
                tmp_path / "BDStyler.app", tmp_path / "x.dmg", work=tmp_path,
                run=recorder(0, 0, 1, 1, 1), pause=lambda seconds: None,
            )  # fmt: skip


class TestDebianPackage:
    def test_the_tree_of_the_package(self, tmp_path: Path) -> None:
        app = fake_app(tmp_path)
        staging = tmp_path / "deb"
        package_app.stage_deb(app, staging, arch="x64", icons={48: b"png48"}, glibc="2.35")
        assert (staging / "opt" / "bdstyler" / "BDStyler").is_file()
        assert (staging / "opt" / "bdstyler" / "bdstyler-cli").is_file()
        assert (staging / "opt" / "bdstyler" / "licences" / "README.txt").is_file()
        command = (staging / "usr" / "bin" / "bdstyler-cli").read_text(encoding="utf-8")
        assert command == '#!/bin/sh\nexec /opt/bdstyler/bdstyler-cli "$@"\n'
        command = (staging / "usr" / "bin" / "bdstyler").read_text(encoding="utf-8")
        assert command == '#!/bin/sh\nexec /opt/bdstyler/BDStyler "$@"\n'
        share = staging / "usr" / "share"
        assert (share / "applications" / "bdstyler.desktop").is_file()
        assert (share / "mime" / "packages" / "bdstyler.xml").read_bytes() == (
            package_app.MIME_PACKAGE.read_bytes()
        )
        assert (share / "icons" / "hicolor" / "48x48" / "apps" / "bdstyler.png").read_bytes() == (
            b"png48"
        )
        copyright_text = (share / "doc" / "bdstyler" / "copyright").read_text(encoding="utf-8")
        assert "GPL-3.0-or-later" in copyright_text and "licences/README.txt" in copyright_text
        control = (staging / "DEBIAN" / "control").read_text(encoding="utf-8")
        fields = dict(
            line.split(": ", 1) for line in control.splitlines() if not line.startswith(" ")
        )
        assert fields["Package"] == "bdstyler" and fields["Architecture"] == "amd64"
        assert fields["Version"] == package_app.debian_version(VERSION)
        assert fields["Depends"].startswith("libc6 (>= 2.35), libgl1")
        assert fields["Recommends"] == "ffmpeg"
        assert int(fields["Installed-Size"]) >= 12  # four files of 3000 bytes, at least

    def test_the_control_file_is_well_formed(self) -> None:
        control = package_app.debian_control(
            version="0.3.0.dev1", arch="arm64", installed_kib=1, glibc=None
        )
        assert control.endswith("\n") and "\n\n" not in control
        for line in control.splitlines():
            assert re.match(r"^([A-Z][A-Za-z-]+: \S| \S)", line), line
        assert "Version: 0.3.0~dev1\n" in control and "Architecture: arm64\n" in control
        assert "Depends: libc6, libgl1" in control

    def test_the_menu_entry(self) -> None:
        entry = configparser.ConfigParser(interpolation=None)
        entry.optionxform = str  # type: ignore[assignment,method-assign]  # keys keep their case
        entry.read(package_app.DESKTOP_ENTRY, encoding="utf-8")
        desktop = entry["Desktop Entry"]
        assert desktop["Type"] == "Application" and desktop["Exec"] == "bdstyler %f"
        assert desktop["Icon"] == "bdstyler" and desktop["Terminal"] == "false"
        assert desktop["Categories"].endswith(";") and "AudioVideo" in desktop["Categories"]
        # BDStyler opens its projects and its templates
        types = (package_app.MIME_TYPE, package_app.TEMPLATE_MIME_TYPE)
        assert desktop["MimeType"] == "".join(f"{name};" for name in types)
        for language in i18n.available_languages():  # English is the default
            if language != "en":
                assert desktop[f"GenericName[{language}]"] and desktop[f"Comment[{language}]"]

    def test_the_types_of_the_project_and_template_files(self) -> None:
        # What makes a file manager show "BDStyler project" and open the file with BDStyler.
        space = "{http://www.freedesktop.org/standards/shared-mime-info}"
        root = ElementTree.parse(package_app.MIME_PACKAGE).getroot()
        assert root.tag == f"{space}mime-info"
        declared = root.findall(f"{space}mime-type")
        assert [kind.get("type") for kind in declared] == [
            package_app.MIME_TYPE,
            package_app.TEMPLATE_MIME_TYPE,
        ]
        assert package_app.MIME_TYPE == "application/x-bdstyler-project"
        expected = [
            (FILE_EXTENSION, "application/json", "BDStyler project"),  # a text editor opens it too
            (TEMPLATE_EXTENSION, "application/zip", "BDStyler template"),
        ]
        for kind, (extension, parent, name) in zip(declared, expected, strict=True):
            globs = [glob.get("pattern") for glob in kind.findall(f"{space}glob")]
            assert globs == [f"*{extension}"]
            parents = [above.get("type") for above in kind.findall(f"{space}sub-class-of")]
            assert parents == [parent]
            icon = kind.find(f"{space}icon")
            assert icon is not None and icon.get("name") == "bdstyler"
            comments = {
                comment.get("{http://www.w3.org/XML/1998/namespace}lang"): comment.text
                for comment in kind.findall(f"{space}comment")
            }
            assert comments[None] == name  # English is the default
            assert set(comments) == {None, *(set(i18n.available_languages()) - {"en"})}
            assert all(comments.values())

    def test_dpkg_deb_builds_with_xz_and_root_ownership(self, qapp: object, tmp_path: Path) -> None:
        run = recorder()
        target = tmp_path / "bdstyler.deb"
        package_app.write_deb(fake_app(tmp_path), target, arch="arm64", work=tmp_path, run=run)
        assert run.commands == [
            ["dpkg-deb", "-Zxz", "--root-owner-group", "--build", str(tmp_path / "deb"),
             str(target)]
        ]  # fmt: skip
        icons = tmp_path / "deb" / "usr" / "share" / "icons" / "hicolor"
        assert sorted(int(path.name.split("x")[0]) for path in icons.iterdir()) == list(
            package_app.LINUX_ICON_SIZES
        )


class TestProgram:
    def test_each_package_is_made_and_a_failure_does_not_stop_the_others(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def broken(*_: object, **__: object) -> None:
            raise package_app.PackageError("dpkg-deb failed (code 2)")

        monkeypatch.setattr(package_app, "write_deb", broken)
        made = package_app.make_packages(
            fake_app(tmp_path), tmp_path, work=tmp_path, system="linux", arch="x64"
        )
        tar, deb = package_app.package_names(VERSION, "linux", "x64").values()
        assert made[tar] == tmp_path / tar and (tmp_path / tar).is_file()
        assert isinstance(made[deb], package_app.PackageError)

    def test_without_an_application_nothing_is_made(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        code = package_app.main(["--dist", str(tmp_path), "--out", str(tmp_path / "out")])
        assert code == 2 and "build it with tools/build_app.py" in capsys.readouterr().err
        assert not (tmp_path / "out").exists()
