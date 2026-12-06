"""Entry point of the application (``bdstyler.gui.app``): its journal.

The self-test (``BDStyler --self-test``): ``test_self_test.py``.
"""

from __future__ import annotations

import logging
from collections.abc import Iterator
from pathlib import Path

import pytest
from PySide6.QtCore import QMessageLogContext, QtMsgType, qInstallMessageHandler, qVersion, qWarning
from PySide6.QtWidgets import QApplication

from bdstyler import __version__
from bdstyler.core import logs
from bdstyler.gui.app import log_qt_message, start_journal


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
