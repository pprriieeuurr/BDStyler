"""Self-test of the application (``BDStyler --self-test``): report, reported failures, dispatch."""

from __future__ import annotations

import ast
import json
import os
import sys
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from bdstyler import burn as burning
from bdstyler.burn.engine import MmcBackend
from bdstyler.burn.simulator import SimulatedDrive
from bdstyler.burn.system_tool import BurnTool
from bdstyler.core.settings import Settings, SettingsStore
from bdstyler.encoders.tools import ToolInfo
from bdstyler.gui import app as app_module
from bdstyler.gui import self_test
from bdstyler.gui.app import install_qt_translations, main, self_test_target
from bdstyler.gui.icon import app_icon
from bdstyler.gui.preferences_dialog import describe_tool

SRC = Path(__file__).resolve().parents[2] / "src"
CHECK_NAMES = [
    "Qt",
    "Qt translations",
    "BDStyler catalogs",
    "image formats",
    "icon",
    "main window",
    "modern interface",
    "templates",
    "disc libraries",
]


class FakeInspector:
    """Replaces the inspection of ffmpeg (no program started) and notes the requested folder."""

    def __init__(self) -> None:
        self.asked: list[Path | None] = []

    def __call__(self, tools_dir: Path | None) -> list[ToolInfo]:
        self.asked.append(tools_dir)
        return [
            ToolInfo("ffmpeg", Path("outils/ffmpeg.exe"), "9.0", libx264=True),
            ToolInfo("ffprobe", problem="introuvable"),
        ]


@pytest.fixture
def ready_app(qapp: QApplication) -> Iterator[QApplication]:
    """The application as BDStyler prepares it: French translations and icon."""
    translator = install_qt_translations(qapp, "fr")
    previous = qapp.windowIcon()
    qapp.setWindowIcon(app_icon())
    yield qapp
    if translator is not None:
        qapp.removeTranslator(translator)  # the other tests keep the original texts
    qapp.setWindowIcon(previous)


@pytest.fixture
def disc_libraries() -> None:
    pytest.importorskip("bdmvkit")
    pytest.importorskip("udfkit")


def read(report: Path) -> dict[str, object]:
    data = json.loads(report.read_text(encoding="utf-8"))
    assert isinstance(data, dict)
    return data


@pytest.mark.usefixtures("disc_libraries")
class TestCompleteInstall:
    def test_every_check_passes_and_the_report_says_so(
        self, ready_app: QApplication, tmp_path: Path
    ) -> None:
        report = tmp_path / "rapport.json"
        inspector = FakeInspector()
        code = self_test.run_self_test(
            ready_app, report, settings=SettingsStore(), inspect=inspector
        )
        data = read(report)
        assert code == 0 and data["ok"] is True
        assert (data["format"], data["version"]) == ("bdstyler-self-test", 2)
        assert data["languages"] == ["de", "en", "es", "fr", "it"]
        checks = data["checks"]
        assert isinstance(checks, list)
        assert [check["name"] for check in checks] == CHECK_NAMES
        assert all(check["ok"] for check in checks), checks
        libraries = data["libraries"]
        assert isinstance(libraries, dict) and set(libraries) == {"bdmvkit", "udfkit"}
        assert all(libraries.values())
        assert data["frozen"] is False  # started from the sources, not by PyInstaller
        assert data["platform"] == ready_app.platformName()

    def test_ffmpeg_is_information_only(self, ready_app: QApplication, tmp_path: Path) -> None:
        report = tmp_path / "rapport.json"
        inspector = FakeInspector()
        store = SettingsStore()
        store.settings = Settings(tools_dir=tmp_path / "ffmpeg", recent_projects=[])
        code = self_test.run_self_test(ready_app, report, settings=store, inspect=inspector)
        assert code == 0  # ffprobe not found: reported, not blocking
        assert inspector.asked == [tmp_path / "ffmpeg"]  # the folder chosen in the Preferences
        information = read(report)["information"]
        assert isinstance(information, list)
        tools = [describe_tool(i) for i in inspector(None)]
        assert information[: len(tools)] == tools
        # then how BDStyler burns here, and the burning tool of the system: which ones is
        # the machine's own business
        assert information[len(tools)].startswith("burning engine: ")
        assert any(line.startswith("burning tool: ") for line in information)

    def test_what_burns_is_information_too(
        self, burner_on: Callable[[SimulatedDrive], MmcBackend]
    ) -> None:
        tool = BurnTool("Graveur d'essai", Path("/usr/bin/graveur"), ("{image}",))
        bundle = os.path.join(os.sep, "opt", "bdstyler", "_internal")
        environ = {"LD_LIBRARY_PATH": bundle, "QT_PLUGIN_PATH": bundle, "LANG": "fr_FR.UTF-8"}
        assert self_test.burning_information(lambda: None, {"LANG": "C"}, engine="") == [
            "burning engine: none on this system",
            "burning tool: none known on this system",
        ]
        backend = burner_on(SimulatedDrive())
        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(sys, "_MEIPASS", bundle, raising=False)  # a packaged application
            assert self_test.burning_information(
                lambda: tool, environ, backend=lambda: backend, engine="SCSI commands of a test"
            ) == [
                "burning engine: SCSI commands of a test",
                "optical drives: S: — BDSTYLER SIMULATED BD-R",
                f"burning tool: Graveur d'essai — {tool.program}",
                "kept from the programs of the system: LD_LIBRARY_PATH, QT_PLUGIN_PATH",
            ]

    def test_the_engine_is_the_one_of_this_system(self) -> None:
        # no test lists the drives of the machine: the engine is named, and that is all
        name = burning.backend_name()
        assert self_test.burning_information(lambda: None, {})[0] == (
            f"burning engine: {name or 'none on this system'}"
        )

    def test_a_machine_without_a_drive_and_drives_that_cannot_be_listed(self) -> None:
        def none() -> MmcBackend:
            return MmcBackend(list, lambda drive: pytest.fail("aucun graveur à ouvrir"))

        def broken() -> MmcBackend:
            raise RuntimeError("défaut simulé")

        said = self_test.burning_information(lambda: None, {}, backend=none, engine="essai")
        assert said[1] == "optical drives: none found"
        said = self_test.burning_information(lambda: None, {}, backend=broken, engine="essai")
        assert said[1:] == [
            "optical drives: not listed (RuntimeError: défaut simulé)",
            "burning tool: none known on this system",
        ]

    def test_without_file_the_report_goes_to_stdout(
        self, ready_app: QApplication, capsys: pytest.CaptureFixture[str]
    ) -> None:
        code = self_test.run_self_test(
            ready_app, None, settings=SettingsStore(), inspect=FakeInspector()
        )
        assert code == 0
        assert json.loads(capsys.readouterr().out)["ok"] is True

    def test_a_missing_module_fails_the_self_test_and_is_named(
        self, ready_app: QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        absent = "bdmvkit.absent_pour_le_test"
        monkeypatch.setattr(self_test, "DISC_MODULES", (*self_test.DISC_MODULES, absent))
        report = tmp_path / "rapport.json"
        code = self_test.run_self_test(
            ready_app, report, settings=SettingsStore(), inspect=FakeInspector()
        )
        data = read(report)
        assert code == 1 and data["ok"] is False
        checks = data["checks"]
        assert isinstance(checks, list)
        failed = [check for check in checks if not check["ok"]]
        assert [check["name"] for check in failed] == ["disc libraries"]
        assert absent in failed[0]["detail"]


class TestFailures:
    def test_without_qt_translations(self, qapp: QApplication, tmp_path: Path) -> None:
        check = self_test.check_translations(str(tmp_path))  # folder without qtbase_fr.qm
        assert not check.ok and "qtbase_fr" in check.detail and "English" in check.detail

    def test_without_catalogs(self, tmp_path: Path) -> None:
        check = self_test.check_catalogs(tmp_path)  # application built without locale/
        assert not check.ok and "would stay in French" in check.detail

    def test_an_unreadable_catalog_is_named(self, tmp_path: Path) -> None:
        (tmp_path / "en.po").write_text('msgid "ouvert\n', encoding="utf-8")
        check = self_test.check_catalogs(tmp_path)
        assert not check.ok and check.detail.startswith("unreadable: en (PoError")

    def test_without_icon(self, qapp: QApplication) -> None:
        previous = qapp.windowIcon()
        qapp.setWindowIcon(QIcon())
        try:
            assert not self_test.check_icon(qapp).ok
        finally:
            qapp.setWindowIcon(previous)

    def test_unreadable_image_formats_are_listed(
        self, qapp: QApplication, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(self_test, "IMAGE_EXTENSIONS", frozenset({".png", ".inexistant"}))
        check = self_test.check_image_formats()
        assert not check.ok and check.detail == "unreadable: inexistant"

    def test_a_broken_main_window_is_reported_not_raised(
        self, qapp: QApplication, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def broken(**_: object) -> None:
            raise RuntimeError("panne simulée")

        monkeypatch.setattr(self_test, "MainWindow", broken)
        check = self_test.check_main_window()
        assert not check.ok and check.detail == "RuntimeError: panne simulée"

    def test_without_any_output_the_code_says_so(
        self, ready_app: QApplication, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(sys, "stdout", None)  # windowed application, without a report file
        code = self_test.run_self_test(
            ready_app, None, settings=SettingsStore(), inspect=FakeInspector()
        )
        assert code == 2


class TestCommandLine:
    @pytest.mark.parametrize(
        ("args", "expected"),
        [
            (["bdstyler"], (False, None)),
            (["bdstyler", "projet.bdstyler"], (False, None)),
            (["bdstyler", "--self-test"], (True, None)),
            (["bdstyler", "--self-test", "rapport.json"], (True, Path("rapport.json"))),
            (["bdstyler", "--self-test", "--autre"], (True, None)),
            (["--self-test"], (False, None)),  # argv[0]: the program, not an option
        ],
    )
    def test_option_and_report_file(
        self, args: list[str], expected: tuple[bool, Path | None]
    ) -> None:
        assert self_test_target(args) == expected

    def test_main_runs_the_self_test_instead_of_the_window(
        self, qapp: QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        calls: list[tuple[object, Path | None]] = []

        def fake(app: object, report: Path | None) -> int:
            calls.append((app, report))
            return 7

        monkeypatch.setattr(app_module, "run_self_test", fake)
        report = tmp_path / "rapport.json"
        assert main(["bdstyler", "--self-test", str(report)]) == 7
        assert calls == [(qapp, report)]


def test_disc_modules_are_exactly_those_imported_on_demand() -> None:
    """``importlib.import_module("bdmvkit…")`` escapes PyInstaller: the list must cover them."""
    found: set[str] = set()
    for path in SRC.rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            names: list[str] = []
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
                names = [node.module]
            elif (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr == "import_module"
                and node.args
                and isinstance(node.args[0], ast.Constant)
                and isinstance(node.args[0].value, str)
            ):
                names = [node.args[0].value]
            found |= {name for name in names if name.split(".")[0] in {"bdmvkit", "udfkit"}}
    assert found == set(self_test.DISC_MODULES)
    assert self_test.DISC_DISTRIBUTIONS == ("bdmvkit", "udfkit")
