"""Entry point of the application (``bdstyler.gui.app``): the journal, the unexpected errors, the
projects handed by the system, what happens at startup.

The self-test (``BDStyler --self-test``): ``test_self_test.py``.
"""

from __future__ import annotations

import logging
import os
import subprocess
import sys
import threading
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest
import shiboken6
from PySide6.QtCore import (
    QCoreApplication,
    QMessageLogContext,
    QProcess,
    QtMsgType,
    QTranslator,
    QUrl,
    qInstallMessageHandler,
    qVersion,
    qWarning,
)
from PySide6.QtGui import QFileOpenEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMessageBox

from bdstyler import __version__, i18n
from bdstyler.core import logs
from bdstyler.core.project_io import save_project
from bdstyler.core.settings import (
    LEGACY_INTERFACE,
    MODERN_INTERFACE,
    Settings,
    read_settings,
    write_settings,
)
from bdstyler.core.templates import get_template
from bdstyler.core.user_templates import write_template
from bdstyler.gui import app as app_module
from bdstyler.gui.app import FileOpener, log_qt_message, main, start_journal
from bdstyler.gui.crash import ErrorReporter
from bdstyler.gui.design import chrome
from bdstyler.gui.main_window import MainWindow
from bdstyler.models import Project


class Opens:
    """Stands for the window: notes the projects it is asked to open."""

    def __init__(self) -> None:
        self.files: list[Path] = []

    def open_file(self, path: Path) -> bool:
        self.files.append(path)
        return True


@pytest.fixture
def opener(qapp: QApplication) -> Iterator[Opens]:
    window = Opens()
    made = FileOpener(window)  # type: ignore[arg-type]  # only ``open_file`` is used
    qapp.installEventFilter(made)
    yield window
    qapp.removeEventFilter(made)
    shiboken6.delete(made)


class TestFileOpener:
    """macOS gives a double-clicked document as an event, not on the command line."""

    def test_a_project_is_opened_once_the_event_is_delivered(
        self, opener: Opens, qapp: QApplication, tmp_path: Path
    ) -> None:
        target = tmp_path / "Vacances d'été.bdstyler"
        assert QCoreApplication.sendEvent(qapp, QFileOpenEvent(str(target)))
        assert opener.files == []  # opening may ask about unsaved changes: not in the event
        qapp.processEvents()
        assert opener.files == [target]

    def test_the_address_of_a_project_file_is_opened_too(
        self, opener: Opens, qapp: QApplication, tmp_path: Path
    ) -> None:
        target = tmp_path / "Vacances.BDSTYLER"
        assert QCoreApplication.sendEvent(qapp, QFileOpenEvent(QUrl.fromLocalFile(str(target))))
        qapp.processEvents()
        assert opener.files == [target]

    def test_what_is_not_a_project_is_left_to_qt(
        self, opener: Opens, qapp: QApplication, tmp_path: Path
    ) -> None:
        QCoreApplication.sendEvent(qapp, QFileOpenEvent(str(tmp_path / "film.mkv")))
        QCoreApplication.sendEvent(qapp, QFileOpenEvent(QUrl("https://example.org/a.bdstyler")))
        qapp.processEvents()
        assert opener.files == []


def test_what_qt_complains_about_goes_to_the_journal(caplog: pytest.LogCaptureFixture) -> None:
    context = QMessageLogContext()
    with caplog.at_level(logging.DEBUG, logger="bdstyler"):
        log_qt_message(QtMsgType.QtDebugMsg, context, "chatter")
        log_qt_message(QtMsgType.QtInfoMsg, context, "information")
        log_qt_message(QtMsgType.QtWarningMsg, context, "QPainter::begin: no engine")
        log_qt_message(QtMsgType.QtCriticalMsg, context, "critical")
        log_qt_message(QtMsgType.QtFatalMsg, context, "fatal")
    assert [(each.name, each.levelname, each.getMessage()) for each in caplog.records] == [
        ("bdstyler.qt", "WARNING", "QPainter::begin: no engine"),
        ("bdstyler.qt", "ERROR", "critical"),
        ("bdstyler.qt", "ERROR", "fatal"),
    ]


@pytest.fixture
def config(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """The configuration folder of BDStyler (preferences, journal, recovery copies), in the
    folder of the test.
    """
    folder = tmp_path / "config"
    monkeypatch.setenv("BDSTYLER_CONFIG_DIR", str(folder))
    return folder


@pytest.fixture
def crash_files(monkeypatch: pytest.MonkeyPatch) -> Iterator[list[Path | None]]:
    """The crash files asked for, in place of the real redirection (pytest keeps its own
    fault handler: ``tests/core/test_logs.py``). After the test: no journal, and the messages
    of Qt go where they went.
    """
    asked: list[Path | None] = []
    monkeypatch.setattr(logs, "watch_crashes", lambda path=None: asked.append(path))
    yield asked
    qInstallMessageHandler(None)
    logs.stop()


def journal(config: Path) -> list[str]:
    """The lines of the journal, without their date."""
    text = (config / "logs" / "bdstyler.log").read_text(encoding="utf-8")
    return [line.split(" ", 2)[2] for line in text.splitlines()]


class TestJournal:
    def test_the_journal_starts_with_what_runs(
        self, qapp: QApplication, config: Path, crash_files: list[Path | None]
    ) -> None:
        assert start_journal("de") == config / "logs"
        qWarning("a complaint of Qt")
        logs.stop()
        lines = journal(config)
        assert lines[0] == f"INFO    bdstyler.gui.app: BDStyler {__version__} (from source)"
        assert lines[1].startswith("INFO    bdstyler.gui.app: Python ")
        assert lines[2].startswith("INFO    bdstyler.gui.app: System: ")
        assert lines[3:] == [
            f"INFO    bdstyler.gui.app: Qt: {qVersion()}",
            "INFO    bdstyler.gui.app: Interface language: de",
            "WARNING bdstyler.qt: a complaint of Qt",
        ]
        assert crash_files == [None]  # the crash file, at its usual place

    def test_without_a_journal_the_application_starts_all_the_same(
        self,
        qapp: QApplication,
        monkeypatch: pytest.MonkeyPatch,
        tmp_path: Path,
        crash_files: list[Path | None],
    ) -> None:
        blocker = tmp_path / "file"
        blocker.write_text("not a folder", encoding="utf-8")
        monkeypatch.setenv("BDSTYLER_CONFIG_DIR", str(blocker / "config"))
        assert start_journal("fr") is None
        assert crash_files == []


@dataclass
class Run:
    """What ``main`` had set up when its event loop ran."""

    window: MainWindow
    startups: list[bool]
    hooks: tuple[object, object]
    reporters: list[ErrorReporter]
    openers: list[FileOpener]
    told: list[str]  # the titles of what the window said in a box
    system_title_bars: list[bool]  # what main() had asked of each window as it made it


@pytest.fixture
def run(
    qapp: QApplication,
    config: Path,
    crash_files: list[Path | None],
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[Callable[..., tuple[int, Run]]]:
    """Runs ``main`` with these arguments, on the application of the tests: its event loop is
    a moment long, its window keeps the saved geometry of the user out of it and notes what
    startup asks instead of opening a dialog. Everything ``main`` installed is taken away
    afterwards.
    """
    write_settings(Settings(language="fr"), config / "settings.json")
    language = i18n.current_language()
    translators = len(qapp.findChildren(QTranslator))
    # The choice of the title bar of the process, put back afterwards.
    monkeypatch.setattr(chrome, "_system_title_bar", chrome._system_title_bar)
    windows: list[MainWindow] = []
    startups: list[bool] = []
    told: list[str] = []
    title_bars: list[bool] = []
    runs: list[Run] = []

    class Window(MainWindow):
        """The window, which asks nothing and notes its startup."""

        def __init__(self, **options: Any) -> None:
            title_bars.append(chrome._system_title_bar)
            super().__init__(restore_state=False, **options)
            # No modal dialog here: it would wait for a user who is not there.
            self.report_error = lambda title, text: pytest.fail(f"{title}: {text}")
            self.ask_missing_folder = lambda missing, note: None
            self.show_information = lambda title, text: told.append(title)
            windows.append(self)

        def show_startup(self, *, start_dialog: bool = True) -> None:
            startups.append(start_dialog)

    def loop(app: QApplication) -> int:
        QTest.qWait(app_module._MACOS_START_DELAY_MS + 200 if sys.platform == "darwin" else 50)
        runs.append(
            Run(
                windows[-1],
                list(startups),
                (sys.excepthook, threading.excepthook),
                app.findChildren(ErrorReporter),
                app.findChildren(FileOpener),
                list(told),
                list(title_bars),
            )
        )
        return 7

    monkeypatch.setattr(app_module, "MainWindow", Window)
    monkeypatch.setattr(app_module, "run_event_loop", loop)

    def start(*arguments: str) -> tuple[int, Run]:
        return main(["bdstyler", *arguments]), runs[-1]

    yield start
    for window in windows:
        window.ask_save_changes = lambda: QMessageBox.StandardButton.Discard
        window.close()
    for opener in qapp.findChildren(FileOpener):
        qapp.removeEventFilter(opener)
        shiboken6.delete(opener)
    for reporter in qapp.findChildren(ErrorReporter):
        shiboken6.delete(reporter)
    for translator in qapp.findChildren(QTranslator)[translators:]:
        qapp.removeTranslator(translator)  # the other tests keep the original texts of Qt
        shiboken6.delete(translator)
    i18n.install(language)


#: The search paths of Qt that PyInstaller points inside a packaged BDStyler.
QT_PATHS = ("QT_PLUGIN_PATH", "QML2_IMPORT_PATH")


def given_by_qt(*names: str) -> str:
    """What a program that Qt starts, as it does the file manager and the browser, finds in
    the variables ``names``.
    """
    process = QProcess()
    process.start(sys.executable, ["-c", f"import os; print(*map(os.environ.get, {names!r}))"])
    assert process.waitForFinished(60_000) and process.exitCode() == 0
    return bytes(process.readAllStandardOutput().data()).decode("utf-8").strip()


def saved_project(path: Path) -> Path:
    """A project file whose opening asks nothing (no video to look for)."""
    project = Project.new()
    project.name = "Vacances"
    save_project(project, path)
    return path


class TestMain:
    def test_a_project_named_on_the_command_line_is_opened_without_the_start_dialog(
        self, run: Callable[..., tuple[int, Run]], config: Path, tmp_path: Path
    ) -> None:
        project_file = saved_project(tmp_path / "Vacances.bdstyler")
        code, seen = run(str(project_file))
        assert code == 7  # what the event loop returned
        assert seen.window.document.path == project_file
        assert seen.window.isVisible() and seen.startups == [False]
        assert read_settings(config / "settings.json").recent_projects == [project_file]
        lines = journal(config)
        assert lines[0] == f"INFO    bdstyler.gui.app: BDStyler {__version__} (from source)"
        assert "INFO    bdstyler.gui.app: Interface language: fr" in lines
        assert f"INFO    bdstyler.gui.project_files: Project opened: {project_file}" in lines
        assert lines[-1] == "INFO    bdstyler.gui.app: BDStyler closed"

    def test_a_template_named_on_the_command_line_is_added_before_the_start_dialog(
        self, run: Callable[..., tuple[int, Run]], config: Path, tmp_path: Path
    ) -> None:
        # what a double click on a template received from someone else does
        template = tmp_path / "Sea.bdtemplate"
        write_template(template, get_template("movie").build(), "Sea")
        code, seen = run(str(template))
        assert code == 7
        assert [own.name for own in seen.window.template_store.templates()] == ["Sea"]
        assert seen.window.template_store.base == config
        assert seen.window.document.path is None and not seen.window.document.is_modified
        assert seen.told == ["Modèle importé"] and seen.startups == [True]
        assert not any("Project not opened" in line for line in journal(config))

    def test_without_a_project_startup_offers_the_start_dialog(
        self, run: Callable[..., tuple[int, Run]]
    ) -> None:
        code, seen = run()
        assert code == 7
        assert seen.window.document.path is None and seen.startups == [True]

    def test_the_window_keeps_its_copies_and_its_journal_in_the_configuration_folder(
        self,
        run: Callable[..., tuple[int, Run]],
        config: Path,
        crash_files: list[Path | None],
    ) -> None:
        _, seen = run()
        assert seen.window.recovery.folder == config / "recovery"
        assert seen.window.log_dir == config / "logs"
        assert crash_files == [None]  # hard crashes leave their trace next to the journal

    def test_unexpected_errors_are_taken_while_the_application_runs(
        self, run: Callable[..., tuple[int, Run]]
    ) -> None:
        before = (sys.excepthook, threading.excepthook)
        _, seen = run()
        (reporter,) = seen.reporters
        assert seen.hooks == (reporter.handle, reporter._handle_thread)
        assert reporter._window() is seen.window  # its dialog belongs to the window
        assert [name for name, _ in reporter._extra] == ["Qt", "Interface language"]
        assert (sys.excepthook, threading.excepthook) == before  # given back at the end

    def test_the_projects_handed_by_the_system_reach_the_window(
        self, run: Callable[..., tuple[int, Run]], qapp: QApplication, tmp_path: Path
    ) -> None:
        project_file = saved_project(tmp_path / "Depuis le Finder.bdstyler")
        _, seen = run()
        assert len(seen.openers) == 1
        QCoreApplication.sendEvent(qapp, QFileOpenEvent(str(project_file)))
        qapp.processEvents()
        assert seen.window.document.path == project_file

    def test_an_option_is_not_a_project(self, run: Callable[..., tuple[int, Run]]) -> None:
        _, seen = run("--unknown-option")
        assert seen.window.document.path is None and seen.startups == [True]

    @pytest.mark.parametrize("chosen", [None, MODERN_INTERFACE, LEGACY_INTERFACE])
    def test_the_interface_chosen_in_1x_is_kept_and_the_one_window_opens(
        self,
        run: Callable[..., tuple[int, Run]],
        config: Path,
        tmp_path: Path,
        chosen: str | None,
    ) -> None:
        write_settings(Settings(language="fr", interface=chosen), config / "settings.json")
        project_file = saved_project(tmp_path / "Vacances.bdstyler")
        _, seen = run(str(project_file))  # opening a project writes the preferences again
        assert seen.window.isVisible() and seen.window.document.path == project_file
        settings = read_settings(config / "settings.json")
        assert settings.recent_projects == [project_file]
        assert settings.interface == chosen  # for 1.x, which may still be there
        assert not any("Interface: " in line for line in journal(config))

    @pytest.mark.parametrize("system", [False, True])
    def test_the_title_bar_of_the_preferences_is_chosen_before_the_window_is_made(
        self, run: Callable[..., tuple[int, Run]], config: Path, system: bool
    ) -> None:
        write_settings(Settings(language="fr", system_title_bar=system), config / "settings.json")
        _, seen = run()
        assert seen.system_title_bars == [system]

    def test_a_packaged_application_gives_its_programs_the_library_path_of_the_system(
        self,
        run: Callable[..., tuple[int, Run]],
        packaged: str,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        seen: list[str | None] = []
        monkeypatch.setattr(
            app_module.SettingsStore,
            "apply",
            lambda store: seen.append(os.environ.get("LD_LIBRARY_PATH")),
        )
        code, _ = run()
        assert code == 7 and seen[0] is None  # gone as the application starts, not at its end

    def test_the_self_test_of_a_packaged_application_has_it_too(
        self, qapp: QApplication, packaged: str, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        seen: list[str | None] = []

        def self_test(app: QApplication, report: Path | None) -> int:
            seen.append(os.environ.get("LD_LIBRARY_PATH"))
            return 0

        monkeypatch.setattr(app_module, "run_self_test", self_test)
        assert main(["bdstyler", "--self-test"]) == 0
        assert seen == [None]  # before it asks ffmpeg for its version

    def test_a_packaged_application_keeps_its_qt_folders_from_what_it_opens(
        self,
        run: Callable[..., tuple[int, Run]],
        packaged: str,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        create, loop = app_module.create_application, app_module.run_event_loop  # the run's
        read_by_qt: list[str | None] = []
        opened: list[str] = []

        def creating(argv: Sequence[str] | None = None) -> QApplication:
            read_by_qt.extend(os.environ.get(name) for name in QT_PATHS)
            return create(argv)

        def opening(app: QApplication) -> int:
            opened.append(given_by_qt(*QT_PATHS))  # as from the running window
            return loop(app)

        monkeypatch.setattr(app_module, "create_application", creating)
        monkeypatch.setattr(app_module, "run_event_loop", opening)
        code, _ = run()
        assert code == 7
        assert None not in read_by_qt  # Qt reads them as its application is made
        assert opened == ["None None"]

    def test_the_self_test_of_a_packaged_application_runs_without_them_too(
        self, qapp: QApplication, packaged: str, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        seen: list[str] = []

        def self_test(app: QApplication, report: Path | None) -> int:
            seen.append(given_by_qt(*QT_PATHS))
            return 0

        monkeypatch.setattr(app_module, "run_self_test", self_test)
        assert main(["bdstyler", "--self-test"]) == 0
        assert seen == ["None None"]  # it loads the plugins of BDStyler as the window does


def test_the_value_of_an_option_of_qt_is_not_a_project(tmp_path: Path) -> None:
    # "BDStyler -platform offscreen Vacances.bdstyler", in a process of its own: Qt takes its
    # options out of the arguments, and what it leaves names the project. The whole startup is
    # real here (journal, crash file, recovery folder), its event loop a moment long.
    project_file = saved_project(tmp_path / "Vacances d'été.bdstyler")
    config = tmp_path / "config"
    script = (
        "import sys\n"
        "from PySide6.QtTest import QTest\n"
        "from PySide6.QtWidgets import QApplication\n"
        "from bdstyler.gui import app as app_module\n"
        "from bdstyler.gui.main_window import MainWindow\n"
        "seen = {}\n"
        "class Window(MainWindow):\n"
        "    def __init__(self, **options):\n"
        "        super().__init__(restore_state=False, **options)\n"
        "        seen['window'] = self\n"
        "        self.report_error = lambda title, text: seen.setdefault('error', title)\n"
        "        self.ask_missing_folder = lambda missing, note: None\n"
        "    def show_startup(self, *, start_dialog=True):\n"
        "        seen['start_dialog'] = start_dialog\n"
        "def loop(app):\n"
        "    for _ in range(300):  # until startup has asked its question, 3 s at most\n"
        "        if 'start_dialog' in seen:\n"
        "            break\n"
        "        QTest.qWait(10)\n"
        "    window = seen['window']\n"
        "    out = sys.stdout.buffer\n"
        "    out.write(f'PATH {window.document.path}\\n'.encode('utf-8'))\n"
        "    out.write(f'ERROR {seen.get(\"error\")}\\n'.encode('utf-8'))\n"
        "    out.write(f'START {seen.get(\"start_dialog\")}\\n'.encode('utf-8'))\n"
        "    out.write(f'PLATFORM {QApplication.platformName()}\\n'.encode('utf-8'))\n"
        "    window.close()\n"
        "    return 0\n"
        "app_module.MainWindow = Window\n"
        "app_module.run_event_loop = loop\n"
        "raise SystemExit(app_module.main(sys.argv))\n"
    )
    environ = {name: value for name, value in os.environ.items() if name != "QT_QPA_PLATFORM"}
    environ["BDSTYLER_CONFIG_DIR"] = str(config)
    done = subprocess.run(
        [sys.executable, "-c", script, "-platform", "offscreen", str(project_file)],
        capture_output=True,
        env=environ,
        timeout=300,
        check=False,
    )
    assert done.returncode == 0, done.stderr.decode("utf-8", "replace")
    assert done.stdout.decode("utf-8").splitlines() == [
        f"PATH {project_file}",
        "ERROR None",
        "START False",
        "PLATFORM offscreen",
    ]
    lines = journal(config)
    assert f"INFO    bdstyler.gui.project_files: Project opened: {project_file}" in lines
    assert lines[-1] == "INFO    bdstyler.gui.app: BDStyler closed"
    crashes = (config / "logs" / "crash.log").read_text(encoding="utf-8")
    assert crashes.startswith(f"--- BDStyler {__version__}, started ")
    assert sorted(path.name for path in (config / "recovery").iterdir()) == []  # closed normally
