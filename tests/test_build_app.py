"""Script de fabrication de l'application autonome (``tools/build_app.py``), hors PyInstaller.

La fabrication elle-même (plusieurs minutes) se lance à la main ; ces essais couvrent ce qui la
prépare et la juge : arguments, ressources, licences, contrôles du dossier, lecture de l'auto-test.
"""

from __future__ import annotations

import importlib.util
import itertools
import os
import stat
import subprocess
import sys
from datetime import datetime
from importlib import metadata
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
PINS = {"pyinstaller": "6.22.3", "bdmvkit": "0.8.0", "udfkit": "0.2.1"}


def load_tool() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "bdstyler_build_app", ROOT / "tools" / "build_app.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # dataclasses le cherche là
    spec.loader.exec_module(module)
    return module


build_app = load_tool()


def fake_app(folder: Path, *, system: str = "win32") -> Path:
    """Un dossier d'application tel que PyInstaller le laisse, sans les vrais fichiers."""
    app = folder / "BDStyler"
    internal = app / "_internal"
    files = [
        app / build_app.executable_name(system),
        internal / "PySide6" / "plugins" / "platforms" / "qwindows.dll",
        internal / "PySide6" / "translations" / "qtbase_fr.qm",
        internal / "bdstyler" / "locale" / "en.po",
        internal / "bdmvkit-0.8.0.dist-info" / "METADATA",
        internal / "udfkit-0.2.1.dist-info" / "METADATA",
        app / "licences" / "LISEZMOI.txt",
    ]
    for path in files:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"")
    return app


def report(**changes: Any) -> dict[str, Any]:
    """Rapport d'auto-test d'une application complète, modifiable."""
    data: dict[str, Any] = {
        "format": "bdstyler-self-test",
        "frozen": True,
        "python": "3.15.0",
        "machine": "ARM64",
        "platform": "windows",
        "libraries": {"bdmvkit": "0.8.0", "udfkit": "0.2.1"},
        "languages": ["en", "fr"],
        "checks": [{"name": "Qt", "ok": True, "detail": "Qt 6.12.1"}],
        "information": [],
    }
    data.update(changes)
    return data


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
        assert "bdmvkit 0.8.0 attendu, 0.7.0 installé" in message
        assert "udfkit 0.2.1 attendu, absent" in message
        assert "pyinstaller" not in message  # la bonne version est installée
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
        assert "pyinstaller 6.22.3 incomplet : 1 fichier(s) disparu(s)" in message
        assert f"depuis l'installation, dont {lost}" in message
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
        # Ce que montre importlib.metadata dépend de la version de Python : la 3.15 omet le
        # fichier disparu, la 3.11 le garde. build_app relit donc le RECORD lui-même.
        shown = {str(path) for path in found.files or []}
        assert {"demo/present.py", "demo-1.0.dist-info/RECORD"} <= shown
        monkeypatch.setattr(build_app.metadata, "distribution", lambda name: found)
        assert build_app.missing_files("demo") == ["demo/disparu.py"]

    def test_an_unrelated_folder_is_never_replaced(self, tmp_path: Path) -> None:
        target = tmp_path / "BDStyler"
        build_app.check_target(target)  # absent : rien à craindre
        target.mkdir()
        build_app.check_target(target)  # vide : idem
        (target / "notes.txt").write_text("à garder", encoding="utf-8")
        with pytest.raises(build_app.BuildError, match="--out"):
            build_app.check_target(target)
        (target / "_internal").mkdir()  # une application déjà fabriquée : remplaçable
        build_app.check_target(target)


class TestPreviousBuild:
    @pytest.mark.skipif(sys.platform != "win32", reason="attribut « lecture seule » de Windows")
    def test_read_only_folders_are_removed(self, tmp_path: Path) -> None:
        app = fake_app(tmp_path)
        for folder in [app, *app.rglob("*")]:
            if folder.is_dir():
                os.chmod(folder, stat.S_IREAD)  # attribut « lecture seule »
        build_app.clear_previous_build(app, tmp_path / "absent")
        assert not app.exists()

    def test_a_folder_that_cannot_be_removed_stops_the_build(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def refuse(path: Path, **kwargs: Any) -> None:
            raise PermissionError(13, "fichier ouvert", str(path))

        monkeypatch.setattr(build_app.shutil, "rmtree", refuse)
        with pytest.raises(build_app.BuildError, match="application encore ouverte"):
            build_app.clear_previous_build(fake_app(tmp_path))


class TestPyInstallerArguments:
    def test_a_windowed_folder_with_the_disc_libraries(self, tmp_path: Path) -> None:
        icon, version = tmp_path / "BDStyler.ico", tmp_path / "version.txt"
        arguments = build_app.pyinstaller_arguments(
            dist=tmp_path / "dist", work=tmp_path / "build", icon=icon, version_file=version
        )
        assert {"--noconfirm", "--clean", "--onedir", "--windowed"} <= set(arguments)
        assert "--onefile" not in arguments
        pairs = set(itertools.pairwise(arguments))
        for library in ("bdmvkit", "udfkit"):
            assert ("--collect-submodules", library) in pairs
            assert ("--copy-metadata", library) in pairs
        assert ("--name", "BDStyler") in pairs and ("--contents-directory", "_internal") in pairs
        assert ("--icon", str(icon)) in pairs and ("--version-file", str(version)) in pairs
        assert ("--distpath", str(tmp_path / "dist")) in pairs
        catalog = ROOT / "src" / "bdstyler" / "locale" / "en.po"
        assert ("--add-data", f"{catalog}:bdstyler/locale") in pairs
        assert arguments[-1] == str(ROOT / "src" / "bdstyler" / "__main__.py")

    def test_every_catalog_is_added_where_the_package_reads_it(self, tmp_path: Path) -> None:
        added = [b for a, b in itertools.pairwise(build_app.pyinstaller_arguments(
            dist=tmp_path, work=tmp_path)) if a == "--add-data"]  # fmt: skip
        catalogs = sorted((ROOT / "src" / "bdstyler" / "locale").glob("*.po"))
        assert added == [f"{path}:bdstyler/locale" for path in catalogs]
        assert catalogs and "bdstyler.pot" not in " ".join(added)  # le modèle reste aux sources

    def test_no_icon_nor_version_outside_windows(self, tmp_path: Path) -> None:
        assert build_app.write_resources(tmp_path, system="linux") == (None, None)
        arguments = build_app.pyinstaller_arguments(dist=tmp_path, work=tmp_path)
        assert "--icon" not in arguments and "--version-file" not in arguments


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
        assert info.ffi.fileFlags == 0x2  # préversion
        text = str(info)
        assert "'BDStyler.exe'" in text and "'0.1.0.dev0'" in text and "040C04B0" in text

    def test_resources_are_written_for_windows(self, qapp: object, tmp_path: Path) -> None:
        icon, version = build_app.write_resources(tmp_path, system="win32")
        assert icon == tmp_path / "BDStyler.ico" and icon.read_bytes()[:4] == b"\x00\x00\x01\x00"
        assert version == tmp_path / "version.txt" and "VSVersionInfo(" in version.read_text(
            encoding="utf-8"
        )


class TestLicences:
    def test_texts_are_copied_and_listed(self, tmp_path: Path) -> None:
        pytest.importorskip("bdmvkit")
        pytest.importorskip("udfkit")
        app = tmp_path / "BDStyler"
        made = datetime(2026, 12, 3, 14, 30)
        notes = build_app.collect_licences(
            app, made=made, components=("bdmvkit", "udfkit", "absent-pour-le-test")
        )
        folder = app / "licences"
        assert (folder / "bdmvkit" / "COPYING.LESSER").is_file()
        assert (folder / "udfkit" / "LICENSE").is_file() and (
            folder / "udfkit" / "NOTICE"
        ).is_file()
        inventory = (folder / "LISEZMOI.txt").read_text(encoding="utf-8")
        assert "Fabriqué le 03/12/2026 à 14:30" in inventory
        assert f"{'bdmvkit':<20}{'0.8.0':<12}LGPL-3.0-or-later" in inventory
        assert f"{'udfkit':<20}{'0.2.1':<12}Apache-2.0" in inventory
        assert "licence pas encore choisie" in inventory
        assert "absent-pour-le-test : non installé, licence non recopiée." in notes
        assert all(f"- {note}" in inventory for note in notes)

    def test_a_declared_gpl_without_its_text_is_flagged(self, tmp_path: Path) -> None:
        commercial = tmp_path / "LicenseRef-Qt-Commercial.txt"
        commercial.write_text("Licensees holding valid commercial Qt licenses…", encoding="utf-8")
        lesser = tmp_path / "COPYING.LESSER"
        lesser.write_text("GNU LESSER GENERAL PUBLIC LICENSE\nVersion 3", encoding="utf-8")
        declared = "LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only"
        note = build_app.missing_licence_text("PySide6_Essentials", declared, [commercial])
        assert note is not None and "aucun texte de la GPL ou de la LGPL" in note
        assert build_app.missing_licence_text("x", declared, [commercial, lesser]) is None
        assert build_app.missing_licence_text("x", "Apache-2.0", [commercial]) is None
        assert "aucun fichier" in str(build_app.missing_licence_text("x", "MIT", []))


class TestBundle:
    def test_a_complete_folder_passes(self, tmp_path: Path) -> None:
        checks = build_app.check_bundle(fake_app(tmp_path), PINS, system="win32")
        assert all(check.ok for check in checks), checks
        assert len(checks) == 7

    def test_each_missing_file_is_named(self, tmp_path: Path) -> None:
        app = fake_app(tmp_path)
        (app / "_internal" / "PySide6" / "translations" / "qtbase_fr.qm").unlink()
        (app / "_internal" / "bdstyler" / "locale" / "en.po").unlink()
        (app / "_internal" / "udfkit-0.2.1.dist-info" / "METADATA").unlink()
        failed = [c.name for c in build_app.check_bundle(app, PINS, system="win32") if not c.ok]
        assert failed == [
            "catalogue de BDStyler (en)",
            "traductions de Qt (fr)",
            "métadonnées de udfkit",
        ]

    def test_each_language_needs_its_catalog_and_qt_translations(self, tmp_path: Path) -> None:
        app = fake_app(tmp_path)
        checks = build_app.check_bundle(app, PINS, system="win32", languages=["de", "en", "fr"])
        failed = {c.name: c.detail for c in checks if not c.ok}
        assert failed == {
            "catalogue de BDStyler (de)": "bdstyler/locale/de.po",
            "traductions de Qt (de)": "qtbase_de.qm",
        }

    def test_an_empty_folder_fails_without_crashing(self, tmp_path: Path) -> None:
        checks = build_app.check_bundle(tmp_path / "rien", PINS, system="win32")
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
            checks=[{"name": "icône", "ok": False, "detail": "aucune icône d'application"}],
        )
        failed = {c.name: c.detail for c in build_app.assess_report(bad, PINS) if not c.ok}
        assert "auto-test : langues de l'interface" not in failed
        assert failed["auto-test : icône"] == "aucune icône d'application"
        assert "auto-test : application autonome" in failed
        assert failed["auto-test : versions embarquées"] == "udfkit None au lieu de 0.2.1"
        if sys.platform == "win32":
            assert failed["auto-test : plate-forme Qt native"] == "« offscreen »"

    def test_an_application_without_its_catalogs_is_reported(self) -> None:
        checks = build_app.assess_report(report(languages=["fr"]), PINS, languages=["en", "fr"])
        failed = {c.name: c.detail for c in checks if not c.ok}
        assert failed == {"auto-test : langues de l'interface": "fr au lieu de en, fr"}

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
        assert str(result.problem).startswith("lancement impossible")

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
        assert result.report is None and "pas de réponse en 120 s" in str(result.problem)

    def test_a_program_without_report(self, tmp_path: Path) -> None:
        command = [sys.executable, "-c", "import sys; sys.exit(3)"]
        result = build_app.run_self_check(command, tmp_path / "r.json")
        assert result.report is None and str(result.problem).startswith("aucun rapport (code 3)")

    def test_windows_runs_the_real_qt_platform(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
        assert "QT_QPA_PLATFORM" not in build_app.self_test_environment("win32")
        assert build_app.self_test_environment("linux")["QT_QPA_PLATFORM"] == "offscreen"


def test_nothing_is_built_when_prerequisites_are_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(build_app, "installed_version", lambda name: None)

    def must_not_run(*_: object, **__: object) -> list[str]:
        raise AssertionError("PyInstaller ne devait pas être lancé")

    monkeypatch.setattr(build_app, "run_pyinstaller", must_not_run)
    code = build_app.main(["--out", str(tmp_path / "dist"), "--work", str(tmp_path / "build")])
    assert code == 2
    assert "ÉCHEC : pyinstaller 6.22.3 attendu, absent" in capsys.readouterr().err
    assert not (tmp_path / "dist").exists()
