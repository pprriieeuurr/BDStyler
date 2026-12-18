"""Unexpected errors (``bdstyler.gui.crash``): to the journal, then told once, from the event
loop.
"""

from __future__ import annotations

import logging
import sys
import threading
from collections.abc import Iterator
from pathlib import Path
from types import TracebackType

import pytest
import shiboken6
from PySide6.QtCore import QTimer
from PySide6.QtGui import QClipboard
from PySide6.QtWidgets import QApplication, QWidget

from bdstyler import __version__, i18n
from bdstyler.gui import links
from bdstyler.gui.crash import ErrorDialog, ErrorReporter, report_details

Raised = tuple[type[BaseException], BaseException, TracebackType | None]


def error(text: str = "boom") -> Raised:
    """An exception as an exception hook receives it; the same ``text`` gives the same error."""
    try:
        raise ZeroDivisionError(text)
    except ZeroDivisionError as raised:
        return type(raised), raised, raised.__traceback__


@pytest.fixture
def shown() -> list[str]:
    """The details of the errors told to the user, in place of the dialog."""
    return []


@pytest.fixture
def reporter(qapp: QApplication, shown: list[str]) -> Iterator[ErrorReporter]:
    made = ErrorReporter(extra=(("Qt", "6.12.1"),))
    made.show = shown.append
    yield made
    made.uninstall()
    # It holds itself (``show`` is one of its own methods by default): deleted here, on its own
    # thread, rather than whenever and wherever the collector passes.
    shiboken6.delete(made)


def test_the_details_say_what_runs_then_the_trace() -> None:
    details = report_details("Traceback…\nZeroDivisionError: boom\n\n", (("Qt", "6.12.1"),))
    lines = details.splitlines()
    assert lines[0] == f"BDStyler {__version__} (from source)"
    assert lines[1].startswith("Python ") and lines[2].startswith("System: ")
    assert lines[3:] == ["Qt: 6.12.1", "", "Traceback…", "ZeroDivisionError: boom"]
    assert details.endswith("boom\n")


class TestReporter:
    def test_an_error_is_told_from_the_event_loop_not_from_the_handler_that_raised(
        self,
        reporter: ErrorReporter,
        shown: list[str],
        qapp: QApplication,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        reporter.handle(*error())
        assert shown == []  # a paint event that raised is still being handled
        qapp.processEvents()
        (details,) = shown
        assert details.startswith(f"BDStyler {__version__} (from source)\n")
        assert "Qt: 6.12.1\n\nTraceback (most recent call last):" in details
        assert details.endswith("ZeroDivisionError: boom\n")
        assert "ZeroDivisionError: boom" in capsys.readouterr().err  # a console still sees it

    def test_the_trace_goes_to_the_journal(
        self, reporter: ErrorReporter, caplog: pytest.LogCaptureFixture
    ) -> None:
        with caplog.at_level(logging.ERROR, logger="bdstyler"):
            reporter.handle(*error())
        (record,) = [each for each in caplog.records if each.name == "bdstyler.gui.crash"]
        message = record.getMessage()
        assert message.startswith("Unexpected error\nTraceback (most recent call last):")
        assert message.endswith("ZeroDivisionError: boom")

    def test_the_same_error_is_told_once(
        self, reporter: ErrorReporter, shown: list[str], qapp: QApplication
    ) -> None:
        for _ in range(3):  # a defect that comes back at each repaint
            reporter.handle(*error())
        qapp.processEvents()
        assert len(shown) == 1 and reporter.unshown == 2
        reporter.handle(*error("another"))
        qapp.processEvents()
        assert len(shown) == 2 and "ZeroDivisionError: another" in shown[1]

    def test_an_error_while_the_dialog_is_open_waits_for_its_next_time(
        self, reporter: ErrorReporter, qapp: QApplication
    ) -> None:
        shown: list[str] = []

        def dialog(details: str) -> None:  # modal: the event loop runs, another error comes
            shown.append(details)
            if len(shown) == 1:
                reporter.handle(*error("second"))
                qapp.processEvents()

        reporter.show = dialog
        reporter.handle(*error("first"))
        qapp.processEvents()
        assert len(shown) == 1 and reporter.unshown == 1
        reporter.handle(*error("second"))  # it comes back once the dialog is closed: told
        qapp.processEvents()
        assert len(shown) == 2 and "ZeroDivisionError: second" in shown[1]

    def test_a_dialog_that_fails_does_not_hide_the_next_error(
        self,
        reporter: ErrorReporter,
        shown: list[str],
        qapp: QApplication,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        def broken(details: str) -> None:
            raise RuntimeError("no screen")

        reporter.show = broken
        with caplog.at_level(logging.ERROR, logger="bdstyler"):
            reporter.handle(*error("first"))
            qapp.processEvents()
        assert "The error dialog could not be shown" in [r.getMessage() for r in caplog.records]
        reporter.show = shown.append
        reporter.handle(*error("second"))
        qapp.processEvents()
        assert len(shown) == 1

    def test_ctrl_c_in_a_terminal_is_not_a_defect(
        self,
        reporter: ErrorReporter,
        shown: list[str],
        qapp: QApplication,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        passed_on: list[type[BaseException]] = []
        monkeypatch.setattr(sys, "__excepthook__", lambda kind, *rest: passed_on.append(kind))
        reporter.handle(KeyboardInterrupt, KeyboardInterrupt(), None)
        qapp.processEvents()
        assert passed_on == [KeyboardInterrupt] and shown == []

    def test_an_error_after_the_reporter_is_gone_is_still_logged(
        self, qapp: QApplication, caplog: pytest.LogCaptureFixture
    ) -> None:
        # The application is being torn down: the hook may still be called.
        gone = ErrorReporter()
        handle = gone.handle
        shiboken6.delete(gone)
        with caplog.at_level(logging.ERROR, logger="bdstyler"):
            handle(*error())
        assert len(caplog.records) == 1


class TestHooks:
    def test_the_hooks_are_taken_and_given_back(self, reporter: ErrorReporter) -> None:
        before = (sys.excepthook, threading.excepthook)
        reporter.install()
        reporter.install()  # twice: still gives back what was there before the first
        assert sys.excepthook == reporter.handle
        assert threading.excepthook == reporter._handle_thread
        reporter.uninstall()
        assert (sys.excepthook, threading.excepthook) == before
        reporter.uninstall()
        assert (sys.excepthook, threading.excepthook) == before

    def test_an_exception_raised_in_a_slot_reaches_the_user(
        self, reporter: ErrorReporter, shown: list[str], qapp: QApplication
    ) -> None:
        # What a button that "does nothing" was: Qt goes on after the exception of a slot.
        def slot() -> None:
            raise ZeroDivisionError("in a slot")

        reporter.install()
        try:
            QTimer.singleShot(0, slot)
            for _ in range(3):  # the timer, then the error it queued
                qapp.processEvents()
        finally:
            reporter.uninstall()
        (details,) = shown
        assert details.endswith("ZeroDivisionError: in a slot\n")
        assert ", in slot\n" in details  # where it was raised

    def test_an_exception_in_a_thread_is_told_on_the_interface_thread(
        self, reporter: ErrorReporter, qapp: QApplication
    ) -> None:
        told_on: list[threading.Thread] = []
        reporter.show = lambda details: told_on.append(threading.current_thread())

        def work() -> None:
            raise ZeroDivisionError("in a thread")

        reporter.install()
        try:
            worker = threading.Thread(target=work)
            worker.start()
            worker.join()
        finally:
            reporter.uninstall()
        assert told_on == []
        qapp.processEvents()
        assert told_on == [threading.main_thread()]

    def test_a_thread_that_exits_is_not_an_error(
        self, reporter: ErrorReporter, shown: list[str], qapp: QApplication
    ) -> None:
        reporter.install()
        try:
            worker = threading.Thread(target=lambda: sys.exit(3))
            worker.start()
            worker.join()
        finally:
            reporter.uninstall()
        qapp.processEvents()
        assert shown == [] and reporter.unshown == 0


class TestDialog:
    def test_the_dialog_shows_the_details_and_hands_them_out(
        self, qapp: QApplication, offscreen_clipboard: QClipboard, tmp_path: Path
    ) -> None:
        opened: list[object] = []
        dialog = ErrorDialog(
            "what runs\n\nthe trace\n",
            log_dir=tmp_path,
            open_url=opened.append,
            open_folder=opened.append,
        )
        assert dialog.windowTitle() == "Erreur inattendue"
        assert dialog.details() == "what runs\n\nthe trace\n"
        assert dialog.details_view.toPlainText() == "what runs\n\nthe trace\n"
        assert dialog.details_view.isReadOnly()
        dialog.copy_button.click()
        assert offscreen_clipboard.text() == "what runs\n\nthe trace\n"
        assert dialog.copy_button.text() == "Détails &copiés"  # the click did something
        dialog.report_button.click()
        dialog.folder_button.click()
        assert opened == [links.ISSUES_URL, tmp_path]

    @pytest.mark.parametrize("name", i18n.available_languages())
    def test_the_buttons_of_the_footer_keep_their_words_at_the_least_width(
        self, wider_font: None, language: None, tmp_path: Path, name: str
    ) -> None:
        """The dialog cannot be made narrower than what its footer asks for, in any language and
        in a font as wide as DejaVu Sans (the buttons were cut at 640 px)."""
        assert i18n.install(name) == name
        dialog = ErrorDialog(
            "details", log_dir=tmp_path, open_url=lambda url: None, open_folder=lambda path: None
        )
        dialog.show()
        dialog.resize(dialog.minimumWidth(), dialog.height())
        QApplication.processEvents()
        assert dialog.width() == dialog.minimumWidth()
        for button in (dialog.copy_button, dialog.report_button, dialog.folder_button):
            assert button.width() >= button.sizeHint().width(), (name, button.text())
        shiboken6.delete(dialog)

    def test_without_a_journal_there_is_no_folder_to_open(self, qapp: QApplication) -> None:
        opened: list[object] = []
        dialog = ErrorDialog(
            "details", log_dir=None, open_url=opened.append, open_folder=opened.append
        )
        assert not dialog.folder_button.isEnabled()
        dialog.show_log_folder()
        assert opened == []

    def test_the_dialog_of_the_application_belongs_to_its_window(
        self,
        qapp: QApplication,
        monkeypatch: pytest.MonkeyPatch,
        opened_outside: list[str | Path],
        tmp_path: Path,
    ) -> None:
        executed: list[tuple[QWidget | None, str]] = []

        def exec_(dialog: ErrorDialog) -> int:  # the modal loop, without its wait
            executed.append((dialog.parentWidget(), dialog.details()))
            dialog.report_button.click()
            dialog.folder_button.click()
            return 0

        monkeypatch.setattr(ErrorDialog, "exec", exec_)
        window = QWidget()
        reporter = ErrorReporter(window=lambda: window, log_dir=tmp_path)
        try:
            reporter.handle(*error("with a window"))
            qapp.processEvents()
            assert executed[0][0] is window
            assert executed[0][1].endswith("ZeroDivisionError: with a window\n")
            assert opened_outside == [links.ISSUES_URL, tmp_path]
            shiboken6.delete(window)  # closed and destroyed: the dialog stands alone
            reporter.handle(*error("without a window"))
            qapp.processEvents()
            assert executed[1][0] is None
        finally:
            shiboken6.delete(reporter)

    def test_before_any_window_the_dialog_stands_alone(
        self, qapp: QApplication, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        parents: list[QWidget | None] = []
        monkeypatch.setattr(ErrorDialog, "exec", lambda dialog: parents.append(dialog.parent()))
        reporter = ErrorReporter()
        try:
            reporter.handle(*error())
            qapp.processEvents()
        finally:
            shiboken6.delete(reporter)
        assert parents == [None]
