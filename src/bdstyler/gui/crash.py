"""Unexpected errors: written to the journal, then told to the user instead of passing in silence.

An exception that nothing catches is a defect of BDStyler. Qt goes on after one raised in a
slot or in an event handler, and the packaged application has no console: without this module
the user saw nothing, only a button that did nothing. :class:`ErrorReporter` takes the place of
``sys.excepthook`` and ``threading.excepthook``:

* the trace goes to the journal (:mod:`bdstyler.core.logs`), always;
* a dialog says that something went wrong, what to do about the open project, and shows the
  details to copy into a report. **Nothing is sent**: "Report the problem" opens the page of
  the project in the browser, and the user pastes what they choose.

The dialog is shown from the event loop, never from inside the handler that raised (an error
in a paint event would open it while the window is being drawn), one at a time, and once only
for the same error: a defect that comes back at each repaint is logged, not shown again and
again.
"""

from __future__ import annotations

import contextlib
import logging
import sys
import threading
import traceback
from collections.abc import Callable
from pathlib import Path
from types import TracebackType

from PySide6.QtCore import QObject, Qt, Signal, Slot
from PySide6.QtGui import QFontDatabase, QGuiApplication
from PySide6.QtWidgets import (
    QDialogButtonBox,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QWidget,
)
from shiboken6 import isValid

from bdstyler.core import logs
from bdstyler.i18n import tr

from . import links
from .design import icons
from .design.dialog import ShellDialog
from .design.style_dialogs import add_footer_box
from .design.tokens import current

__all__ = ["ErrorDialog", "ErrorReporter", "report_details"]

_LOG = logging.getLogger(__name__)

_ExceptHook = Callable[[type[BaseException], BaseException, TracebackType | None], object]


def report_details(trace: str, extra: tuple[tuple[str, str], ...] = ()) -> str:
    """What a bug report needs: what runs (:func:`bdstyler.core.logs.environment`), then the
    trace of the error.
    """
    return "\n".join([*logs.environment(extra), "", trace.rstrip()]) + "\n"


class ErrorDialog(ShellDialog):
    """Says that an unexpected error happened, what to do, and shows its details."""

    def __init__(
        self,
        details: str,
        *,
        log_dir: Path | None,
        open_url: Callable[[str], object],
        open_folder: Callable[[Path], object],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("Erreur inattendue"))
        self.setMinimumSize(640, 420)
        self._details = details
        self._log_dir = log_dir
        self._open_url = open_url
        self._open_folder = open_folder

        layout = self.body_layout
        layout.setContentsMargins(24, 18, 24, 18)
        layout.setSpacing(14)
        warning = QLabel()
        warning.setPixmap(icons.pixmap("warning", current().warning, 32, self.devicePixelRatioF()))
        message = QLabel(
            tr(
                "<b>BDStyler a rencontré une erreur inattendue.</b><br><br>Votre projet reste "
                "ouvert. Par précaution, enregistrez-le sous un autre nom (Fichier → Enregistrer "
                "sous…), puis redémarrez BDStyler.<br><br>Si l'erreur revient, signalez-la : les "
                "détails ci-dessous aident à la corriger. Rien n'est envoyé sans vous : copiez-les "
                "dans votre signalement, après avoir retiré ce que vous ne voulez pas montrer "
                "(noms de fichiers, dossiers)."
            )
        )
        message.setWordWrap(True)
        message.setTextFormat(Qt.TextFormat.RichText)
        row = QHBoxLayout()
        row.setSpacing(16)
        row.addWidget(warning, 0, Qt.AlignmentFlag.AlignTop)
        row.addWidget(message, 1)
        layout.addLayout(row)

        self.details_view = QPlainTextEdit(details)
        self.details_view.setObjectName("errorDetails")
        self.details_view.setAccessibleName(tr("Erreur inattendue"))  # as the dialog
        self.details_view.setReadOnly(True)
        self.details_view.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.details_view.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont))
        layout.addWidget(self.details_view, 1)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        self.copy_button = self._action_button(tr("&Copier les détails"), "copy")
        self.report_button = self._action_button(tr("&Signaler le problème…"), "report_problem")
        self.folder_button = self._action_button(tr("Ouvrir le dossier du &journal"), "log_folder")
        for button in (self.copy_button, self.report_button, self.folder_button):
            buttons.addButton(button, QDialogButtonBox.ButtonRole.ActionRole)
        self.folder_button.setEnabled(log_dir is not None)
        self.copy_button.clicked.connect(self.copy_details)
        self.report_button.clicked.connect(self.report_problem)
        self.folder_button.clicked.connect(self.show_log_folder)
        buttons.rejected.connect(self.reject)
        close = buttons.button(QDialogButtonBox.StandardButton.Close)
        if close is not None:
            close.setProperty("variant", "primary")
        add_footer_box(self, buttons)
        if close is not None:
            close.setDefault(True)
        # The three buttons of the footer have words and an icon: where the font is wide, or the
        # words are long (French, Spanish), they ask for more than 640 px.
        asked = self.outer_layout.totalMinimumSize().width()
        self.setMinimumWidth(max(640, asked))
        self.resize(max(760, asked), 520)

    @staticmethod
    def _action_button(text: str, icon_name: str) -> QPushButton:
        button = QPushButton(icons.themed_icon(icon_name, current()), text)
        button.setProperty("variant", "secondary")
        return button

    def details(self) -> str:
        return self._details

    @Slot()
    def copy_details(self) -> None:
        QGuiApplication.clipboard().setText(self._details)
        self.copy_button.setText(tr("Détails &copiés"))

    @Slot()
    def report_problem(self) -> None:
        self._open_url(links.ISSUES_URL)

    @Slot()
    def show_log_folder(self) -> None:
        if self._log_dir is not None:
            self._open_folder(self._log_dir)


class ErrorReporter(QObject):
    """Takes the unexpected errors of the whole program: journal, then a dialog.

    ``window``: gives the window the dialog belongs to (``None``: none yet); ``log_dir``: the
    folder of the journal, which the dialog offers to open. ``show``, ``open_url`` and
    ``open_folder`` are replaced by the tests: no modal dialog, no browser.
    """

    #: An error to tell, from any thread: its trace. Reaches the interface thread by the queue.
    _raised = Signal(str)

    def __init__(
        self,
        parent: QObject | None = None,
        *,
        window: Callable[[], QWidget | None] | None = None,
        log_dir: Path | None = None,
        extra: tuple[tuple[str, str], ...] = (),
    ) -> None:
        super().__init__(parent)
        self._window = window
        self._log_dir = log_dir
        self._extra = extra
        self._shown: set[str] = set()
        self._showing = False
        self._previous: tuple[_ExceptHook, Callable[[threading.ExceptHookArgs], object]] | None
        self._previous = None
        #: Errors that were logged without a dialog (the same again, or one already open).
        self.unshown = 0
        self.show: Callable[[str], None] = self._show_dialog
        self.open_url: Callable[[str], object] = links.open_url
        self.open_folder: Callable[[Path], object] = links.open_folder
        # Queued even from the interface thread: the dialog never opens inside the handler that
        # raised (see the module).
        self._raised.connect(self._tell, Qt.ConnectionType.QueuedConnection)

    def set_extra(self, extra: tuple[tuple[str, str], ...]) -> None:
        """What the reports say of this run besides the system, from now on."""
        self._extra = extra

    # ------------------------------------------------------------------ hooks
    def install(self) -> None:
        """Takes ``sys.excepthook`` and ``threading.excepthook``."""
        if self._previous is None:
            self._previous = (sys.excepthook, threading.excepthook)
            sys.excepthook = self.handle
            threading.excepthook = self._handle_thread

    def uninstall(self) -> None:
        """Gives the two hooks back to what held them."""
        if self._previous is not None:
            sys.excepthook, threading.excepthook = self._previous
            self._previous = None

    def handle(
        self, kind: type[BaseException], value: BaseException, trace: TracebackType | None
    ) -> None:
        """An exception that nothing caught: to the journal, then to the user."""
        if issubclass(kind, KeyboardInterrupt):  # Ctrl+C in a terminal: not a defect
            sys.__excepthook__(kind, value, trace)
            return
        text = "".join(traceback.format_exception(kind, value, trace))
        _LOG.error("Unexpected error\n%s", text.rstrip())
        if sys.stderr is not None:  # a console, when there is one, still sees it
            with contextlib.suppress(OSError, ValueError):
                sys.stderr.write(text)
        if isValid(self):
            self._raised.emit(text)

    def _handle_thread(self, args: threading.ExceptHookArgs) -> None:
        if args.exc_value is not None and not issubclass(args.exc_type, SystemExit):
            self.handle(args.exc_type, args.exc_value, args.exc_traceback)

    # ----------------------------------------------------------------- dialog
    @Slot(str)
    def _tell(self, trace: str) -> None:
        key = _signature(trace)
        if self._showing or key in self._shown:
            self.unshown += 1
            return
        self._shown.add(key)
        self._showing = True
        try:
            self.show(report_details(trace, self._extra))
        except Exception:  # the dialog itself failed: the journal has both errors
            _LOG.exception("The error dialog could not be shown")
        finally:
            self._showing = False

    def _show_dialog(self, details: str) -> None:
        parent = self._window() if self._window is not None else None
        if parent is not None and not isValid(parent):
            parent = None
        dialog = ErrorDialog(
            details,
            log_dir=self._log_dir,
            open_url=self.open_url,
            open_folder=self.open_folder,
            parent=parent,
        )
        dialog.exec()
        dialog.deleteLater()


def _signature(trace: str) -> str:
    """What makes two errors "the same": where the last frame is, and what was raised."""
    lines = [line.strip() for line in trace.strip().splitlines() if line.strip()]
    where = next((line for line in reversed(lines) if line.startswith("File ")), "")
    return f"{where}|{lines[-1] if lines else ''}"
