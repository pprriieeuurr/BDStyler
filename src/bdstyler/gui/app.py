"""Entry point of the graphical application."""

from __future__ import annotations

import logging
import sys
from collections.abc import Sequence
from pathlib import Path

from PySide6.QtCore import (
    QCoreApplication,
    QEvent,
    QLocale,
    QMessageLogContext,
    QObject,
    QTimer,
    QtMsgType,
    QTranslator,
    qInstallMessageHandler,
    qVersion,
)
from PySide6.QtGui import QFileOpenEvent
from PySide6.QtWidgets import QApplication

from bdstyler import __version__, i18n
from bdstyler.burn.system_tool import restore_library_path, restore_qt_paths
from bdstyler.core import logs, recovery
from bdstyler.core.settings import SettingsStore, config_dir
from bdstyler.core.user_templates import TemplateStore, is_template_file

from .crash import ErrorReporter
from .design.chrome import use_system_title_bar
from .icon import app_icon
from .main_window import MainWindow
from .project_files import is_project_file
from .qt_utils import qt_translator
from .self_test import run_self_test

_LOG = logging.getLogger(__name__)

#: Delay (ms) before the start page of the File view on macOS: a project double-clicked in the
#: Finder reaches the application as an event, shortly after its start, and must find the
#: window free to open it.
_MACOS_START_DELAY_MS = 300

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


class FileOpener(QObject):
    """Opens the projects that the system hands to the running application, and adds the
    templates to those of the user.

    macOS does not give a double-clicked document on the command line: it sends the
    application a ``FileOpen`` event, at its start or while it runs. An event filter on the
    application gives them to ``open_file`` (:meth:`MainWindow.open_file`).
    """

    def __init__(self, window: MainWindow, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._window = window

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if event.type() == QEvent.Type.FileOpen and isinstance(event, QFileOpenEvent):
            name = event.file()
            if name and (is_project_file(Path(name)) or is_template_file(Path(name))):
                path = Path(name)
                # Outside the delivery of the event: opening may ask about unsaved changes.
                QTimer.singleShot(0, lambda: self._window.open_file(path))
                return True
        return super().eventFilter(watched, event)


def log_qt_message(kind: QtMsgType, _context: QMessageLogContext, message: str) -> None:
    """What Qt itself complains about goes to the journal: warnings and worse (its debug and
    information chatter is dropped).
    """
    if kind in (QtMsgType.QtDebugMsg, QtMsgType.QtInfoMsg):
        return
    level = logging.WARNING if kind == QtMsgType.QtWarningMsg else logging.ERROR
    logging.getLogger("bdstyler.qt").log(level, "%s", message)


def _environment(language: str) -> tuple[tuple[str, str], ...]:
    """What a journal or an error report says of this run, besides the system."""
    return (("Qt", qVersion()), ("Interface language", language))


def start_journal(language: str) -> Path | None:
    """Starts the journal of this run and writes what runs into it; returns its folder, or
    ``None`` if no journal can be kept.
    """
    journal = logs.start()
    if journal is None:
        return None
    logs.watch_crashes()
    extra = _environment(language)
    for line in logs.environment(extra):
        _LOG.info("%s", line)
    qInstallMessageHandler(log_qt_message)
    return journal.parent


def run_event_loop(app: QApplication) -> int:
    """Runs the application until its window is closed (the tests give their own loop)."""
    return app.exec()


def main(argv: Sequence[str] | None = None) -> int:
    """Starts BDStyler; an optional argument designates a ``.bdstyler`` project to open, or a
    ``.bdtemplate`` template to add to those of the user.

    Once the window is shown, the unsaved changes of a session that ended badly are offered
    for recovery; then, without a project to open, the File view offers the templates and the
    recent projects.
    """
    restore_library_path()  # before ffmpeg or any other program is started
    args = list(sys.argv if argv is None else argv)
    wanted, report = self_test_target(args)
    already = QApplication.instance() is not None
    app = create_application(args[:1] if wanted else args)
    restore_qt_paths()  # not before: Qt reads them as its application is made
    if wanted:
        return run_self_test(app, report)
    # Qt takes its own options out of the arguments ("-platform xcb", "-style fusion"): the
    # value of one of them is not a project to open. An application made before this call
    # (the tests) took nothing of ``args``.
    remaining = args[1:] if already else app.arguments()[1:]
    settings = SettingsStore.default()  # recent projects, ffmpeg folder, language, colors
    settings.apply()
    language = install_language(app, settings.settings.language)
    use_system_title_bar(settings.settings.system_title_bar)
    log_dir = start_journal(language)
    window = MainWindow(
        settings=settings,
        recovery_dir=recovery.recovery_dir(),
        log_dir=log_dir,
        template_store=TemplateStore(config_dir()),
    )
    reporter = ErrorReporter(
        app, window=lambda: window, log_dir=log_dir, extra=_environment(language)
    )
    reporter.install()
    opener = FileOpener(window, app)
    app.installEventFilter(opener)
    paths = [arg for arg in remaining if not arg.startswith("-")]
    given = Path(paths[0]) if paths else None
    # A project is opened at once. A template is added to those of the user once the window is
    # there, and the New page then offers it.
    template = given if given is not None and is_template_file(given) else None
    if given is not None and template is None:
        window.open_project_path(given)
    window.show()

    def started() -> None:
        if template is not None:
            window.import_template(template)
        window.show_startup(start_dialog=given is None or template is not None)

    delay = _MACOS_START_DELAY_MS if sys.platform == "darwin" and not paths else 0
    QTimer.singleShot(delay, started)
    try:
        return run_event_loop(app)
    finally:
        reporter.uninstall()
        _LOG.info("BDStyler closed")
        logs.stop()


if __name__ == "__main__":
    raise SystemExit(main())
