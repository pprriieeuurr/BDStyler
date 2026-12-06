"""Entry point of the graphical application."""

from __future__ import annotations

import logging
import sys
from collections.abc import Sequence
from pathlib import Path

from PySide6.QtCore import (
    QCoreApplication,
    QLocale,
    QMessageLogContext,
    QTimer,
    QtMsgType,
    QTranslator,
    qInstallMessageHandler,
    qVersion,
)
from PySide6.QtWidgets import QApplication

from bdstyler import __version__, i18n
from bdstyler.core import logs, recovery
from bdstyler.core.settings import SettingsStore

from .crash import ErrorReporter
from .icon import app_icon
from .main_window import MainWindow
from .qt_utils import qt_translator
from .self_test import run_self_test

_LOG = logging.getLogger(__name__)

#: ``BDStyler --self-test [REPORT.json]``: checks the application without showing it (self_test.py).
SELF_TEST_OPTION = "--self-test"


def create_application(argv: Sequence[str] | None = None) -> QApplication:
    """Creates (or gets) the ``QApplication`` with BDStyler's identity and style."""
    existing = QApplication.instance()
    if isinstance(existing, QApplication):
        return existing
    app = QApplication(list(sys.argv if argv is None else argv))
    app.setApplicationName("BDStyler")
    app.setOrganizationName("BDStyler")
    app.setApplicationVersion(__version__)
    app.setDesktopFileName("bdstyler")  # menu entry of the Linux packages (icon under Wayland)
    app.setStyle("Fusion")  # identical rendering on Windows, macOS and Linux
    app.setWindowIcon(app_icon())
    return app


def install_language(
    app: QCoreApplication, preferred: str | None, system_languages: Sequence[str] | None = None
) -> str:
    """Installs the interface language and returns it: the one from the Preferences (``preferred``),
    otherwise the system's (:func:`bdstyler.i18n.choose_language`).

    Before creating the windows: their texts are translated when they are built.
    """
    system = QLocale.system().uiLanguages() if system_languages is None else system_languages
    language = i18n.install(i18n.choose_language(preferred, system))
    install_qt_translations(app, language)
    return language


def install_qt_translations(app: QCoreApplication, language: str) -> QTranslator | None:
    """Qt's standard buttons and dialogs ("Cancel", "Save"…) in BDStyler's language.

    The translations come from PySide6 (``qtbase_fr.qm``…); if missing, Qt stays in English.
    """
    translator = qt_translator(language, parent=app)
    if translator is not None:
        app.installTranslator(translator)
    return translator


def self_test_target(args: Sequence[str]) -> tuple[bool, Path | None]:
    """``--self-test`` requested? And the report file that may follow it."""
    if SELF_TEST_OPTION not in args[1:]:
        return False, None
    following = list(args[args.index(SELF_TEST_OPTION) + 1 :])
    if following and not following[0].startswith("-"):
        return True, Path(following[0])
    return True, None


def log_qt_message(kind: QtMsgType, _context: QMessageLogContext, message: str) -> None:
    """What Qt itself complains about goes to the journal: warnings and worse (its debug and
    information chatter is dropped).
    """
    if kind in (QtMsgType.QtDebugMsg, QtMsgType.QtInfoMsg):
        return
    level = logging.WARNING if kind == QtMsgType.QtWarningMsg else logging.ERROR
    logging.getLogger("bdstyler.qt").log(level, "%s", message)


def start_journal(language: str) -> Path | None:
    """Starts the journal of this run and writes what runs into it; returns its folder, or
    ``None`` if no journal can be kept.
    """
    journal = logs.start()
    if journal is None:
        return None
    logs.watch_crashes()
    extra = (("Qt", qVersion()), ("Interface language", language))
    for line in logs.environment(extra):
        _LOG.info("%s", line)
    qInstallMessageHandler(log_qt_message)
    return journal.parent


def run_event_loop(app: QApplication) -> int:
    """Runs the application until its window is closed (the tests give their own loop)."""
    return app.exec()


def main(argv: Sequence[str] | None = None) -> int:
    """Starts BDStyler; an optional argument designates a ``.bdstyler`` project to open.

    Once the window is shown, the unsaved changes of a session that ended badly are offered
    for recovery; then, without a project to open, the start dialog offers the templates and
    the recent projects.
    """
    args = list(sys.argv if argv is None else argv)
    wanted, report = self_test_target(args)
    if wanted:
        return run_self_test(create_application(args[:1]), report)
    app = create_application(args)
    settings = SettingsStore.default()  # recent projects, ffmpeg folder, language
    settings.apply()
    language = install_language(app, settings.settings.language)
    log_dir = start_journal(language)
    window = MainWindow(settings=settings, recovery_dir=recovery.recovery_dir(), log_dir=log_dir)
    reporter = ErrorReporter(
        app,
        window=lambda: window,
        log_dir=log_dir,
        extra=(("Qt", qVersion()), ("Interface language", language)),
    )
    reporter.install()
    paths = [arg for arg in args[1:] if not arg.startswith("-")]
    if paths:
        window.open_project_path(Path(paths[0]))
    window.show()
    QTimer.singleShot(0, lambda: window.show_startup(start_dialog=not paths))
    try:
        return run_event_loop(app)
    finally:
        reporter.uninstall()
        _LOG.info("BDStyler closed")
        logs.stop()


if __name__ == "__main__":
    raise SystemExit(main())
