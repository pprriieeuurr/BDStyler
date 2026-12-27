"""Recovery of unsaved changes: the copy a window keeps aside, and the offer at startup.

:class:`RecoveryKeeper` belongs to a window. While its project has unsaved changes, it writes
a copy of it every minute (:mod:`bdstyler.core.recovery`), and removes it when the project is
saved, given up, or when the window closes normally. Each window is a *session*, which holds a
lock next to its copy for as long as it runs (``QLockFile``: Qt knows when the process that
took a lock has died). At startup, the copies whose lock can be taken belong to sessions that
ended badly: :class:`RecoveryDialog` offers to open one, to delete it, or to decide later.

Opening a copy never writes the project file: the project comes back as it was, marked as
modified, and saving it stays the user's decision.
"""

from __future__ import annotations

import contextlib
import logging
from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QDate, QDateTime, QLocale, QLockFile, QObject, Qt, QTime, QTimer
from PySide6.QtWidgets import (
    QDialogButtonBox,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)
from shiboken6 import isValid

from bdstyler.core import recovery
from bdstyler.core.recovery import Recovery
from bdstyler.i18n import tr, trn

from .design.dialog import ShellDialog
from .design.style_dialogs import add_footer_box, size_to_content
from .design.widgets import label
from .document import ProjectDocument
from .qt_utils import literal_tooltip

__all__ = ["RecoveryChoice", "RecoveryDialog", "RecoveryKeeper", "describe"]

_LOG = logging.getLogger(__name__)

#: What the user decided about the copies offered: the one to open, those to delete.
RecoveryChoice = tuple[Recovery | None, list[Recovery]]


class RecoveryKeeper(QObject):
    """Keeps a recovery copy of the project of a window while it has unsaved changes.

    ``folder``: where the copies go; ``None``: nothing is ever written (tests, a window
    without persistence).
    """

    #: Delay between two copies (ms) while the project keeps changing.
    INTERVAL_MS = 60_000

    def __init__(self, parent: QObject, folder: Path | None) -> None:
        super().__init__(parent)
        self._folder = folder
        self._session = recovery.new_session()
        self._doc: ProjectDocument | None = None
        self._dirty = False  # changed since the last copy
        self._written = False  # a copy of this session is on disk
        self._lock: QLockFile | None = None
        #: The copies of dead sessions being offered, with the locks taken on them meanwhile.
        self._held: dict[str, QLockFile] = {}
        self._timer = QTimer(self)
        self._timer.setInterval(self.INTERVAL_MS)
        self._timer.timeout.connect(self.save_now)
        if folder is not None:
            self._lock = self._take(self._session)
            self._timer.start()

    @property
    def session(self) -> str:
        return self._session

    @property
    def folder(self) -> Path | None:
        return self._folder

    # ------------------------------------------------------------- the document
    def bind(self, doc: ProjectDocument) -> None:
        """The window shows another project: the previous one was saved or given up, its copy
        goes; the changes of this one are followed.
        """
        self.discard()
        previous, self._doc = self._doc, doc
        if previous is not None and isValid(previous):
            # Its undo stack still speaks when it dies (QUndoStack empties itself): not to us.
            with contextlib.suppress(RuntimeError, TypeError):
                previous.undo_stack.indexChanged.disconnect(self._on_changed)
                previous.modifiedChanged.disconnect(self._on_modified)
        # Bound methods of this QObject: Qt cuts the connections when it is destroyed.
        doc.undo_stack.indexChanged.connect(self._on_changed)
        doc.modifiedChanged.connect(self._on_modified)
        self._dirty = doc.is_modified  # files found again on opening: already differs

    def _on_changed(self, _index: int) -> None:
        self._dirty = True

    def _on_modified(self, modified: bool) -> None:
        if modified:
            self._dirty = True
        else:  # saved, or undone back to what the file holds
            self.discard()

    # ------------------------------------------------------------------ the copy
    def save_now(self) -> bool:
        """Writes the copy if the project changed since the last one; ``True`` if written."""
        doc = self._doc
        if self._folder is None or doc is None or not self._dirty:
            return False
        if not doc.is_modified:
            self.discard()
            return False
        try:
            recovery.write(self._folder, self._session, doc.project, doc.path)
        except (OSError, TypeError, ValueError) as error:
            # No message to the user every minute: the journal says it, saving still works.
            _LOG.warning("Recovery copy not written in %s: %s", self._folder, error)
            return False
        self._dirty, self._written = False, True
        return True

    def discard(self) -> None:
        """Removes the copy of this session: its project is saved, or its changes given up."""
        if self._written and self._folder is not None:
            recovery.discard(self._folder, self._session)
        self._written, self._dirty = False, False

    def close(self) -> None:
        """The window closes normally: no copy, no lock, nothing more written."""
        self._timer.stop()
        self.discard()
        self._doc = None
        for session in list(self._held):
            self.release(session)
        if self._lock is not None:
            self._lock.unlock()
            self._lock = None

    # ------------------------------------------------------ copies of dead sessions
    def orphans(self) -> list[Recovery]:
        """The copies left by sessions that no longer run, the most recent first.

        Their locks are taken until :meth:`release` or :meth:`remove`: another BDStyler that
        starts at the same moment does not offer the same copies.
        """
        if self._folder is None:
            return []
        found = []
        for each in recovery.pending(self._folder):
            if each.session == self._session:
                continue
            if each.session not in self._held:
                lock = self._take(each.session)
                if lock is None:  # its session still runs
                    continue
                self._held[each.session] = lock
            found.append(each)
        self._sweep()
        return found

    def _sweep(self) -> None:
        """Removes the locks that dead sessions left without a copy: they had nothing unsaved
        when they died, and their lock would stay in the folder for ever.
        """
        assert self._folder is not None
        try:
            locks = sorted(self._folder.glob(f"*{recovery.LOCK_SUFFIX}"))
        except OSError:
            return
        for path in locks:
            session = path.name.removesuffix(recovery.LOCK_SUFFIX)
            if session == self._session or session in self._held:
                continue
            if recovery.recovery_file(self._folder, session).exists():
                continue  # unreadable for now: kept with its lock, as it is
            lock = self._take(session)
            if lock is not None:  # taken: its process is dead; unlocking removes the file
                lock.unlock()

    def release(self, session: str) -> None:
        """Leaves the copy of ``session`` for a later start."""
        lock = self._held.pop(session, None)
        if lock is not None:
            lock.unlock()

    def remove(self, session: str) -> None:
        """Deletes the copy of ``session`` (opened here, or given up by the user)."""
        if self._folder is not None:
            recovery.discard(self._folder, session)
        self.release(session)

    def _take(self, session: str) -> QLockFile | None:
        """The lock of ``session``, or ``None`` if a running process holds it (or if the
        folder cannot be written: nothing can then be said of that session).
        """
        assert self._folder is not None
        try:
            self._folder.mkdir(parents=True, exist_ok=True)
        except OSError:
            return None
        lock = QLockFile(str(recovery.lock_file(self._folder, session)))
        # A session lasts for hours: only the death of its process frees its lock, never its age.
        lock.setStaleLockTime(0)
        return lock if lock.tryLock(0) else None


def describe(each: Recovery) -> str:
    """A copy in one line: its name, when it was written, and the project file it belongs to."""
    if each.saved_at is not None:
        at = each.saved_at
        when = QDateTime(QDate(at.year, at.month, at.day), QTime(at.hour, at.minute, at.second))
        moment = QLocale().toString(when, QLocale.FormatType.ShortFormat)
        text = tr("{name} — copie du {moment}").format(name=each.name, moment=moment)
    else:
        text = each.name
    if each.project_path is not None:
        return f"{text}\n{each.project_path}"
    return f"{text}\n" + tr("Projet jamais enregistré")


class RecoveryDialog(ShellDialog):
    """At startup: the unsaved changes that a session that ended badly left behind."""

    def __init__(self, copies: list[Recovery], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("Récupération de projets"))
        self.setMinimumWidth(600)
        self._copies = list(copies)
        self._opened: Recovery | None = None
        self._deleted: list[Recovery] = []
        #: Confirms the deletion of a copy (replaced by the tests).
        self.confirm_delete: Callable[[Recovery], bool] = self._confirm_delete_box

        layout = self.body_layout
        layout.setContentsMargins(24, 18, 24, 14)
        layout.setSpacing(12)
        message = QLabel(
            trn(
                "BDStyler ne s'est pas fermé normalement. Les modifications non enregistrées "
                "de ce projet ont été conservées :",
                "BDStyler ne s'est pas fermé normalement. Les modifications non enregistrées "
                "de ces projets ont été conservées :",
                len(copies),
            )
        )
        message.setWordWrap(True)
        layout.addWidget(message)
        self.list = QListWidget()
        self.list.setObjectName("recoveryList")
        # Items are laid out as they are added: the style sheet's room around them must be there.
        self.list.ensurePolished()
        # the folders of a long path are cut in their middle, not scrolled
        self.list.setTextElideMode(Qt.TextElideMode.ElideMiddle)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        for each in copies:
            item = QListWidgetItem(describe(each))
            item.setData(Qt.ItemDataRole.UserRole, each.session)
            if each.project_path is not None:
                item.setToolTip(literal_tooltip(str(each.project_path)))
            self.list.addItem(item)
        self.list.setCurrentRow(0)
        message.setBuddy(self.list)  # what a screen reader calls the list
        self.list.itemDoubleClicked.connect(self._open)
        layout.addWidget(self.list, 1)
        note = label(
            tr(
                "« Récupérer » rouvre le projet tel qu'il était, sans toucher à son fichier : "
                "enregistrez-le ensuite si vous voulez le garder. « Plus tard » repose la "
                "question au prochain démarrage."
            ),
            "muted",
        )
        note.setWordWrap(True)
        # A widget of the dialog itself, and the header moved after it: the labels keep the
        # order in which they are read (the message first, the note last).
        note_row = QWidget()
        note_layout = QVBoxLayout(note_row)
        note_layout.setContentsMargins(24, 0, 24, 16)
        note_layout.addWidget(note)
        outer = self.layout()
        assert isinstance(outer, QVBoxLayout)
        outer.insertWidget(outer.indexOf(self.footer), note_row)
        self.header.stackUnder(note_row)

        buttons = QDialogButtonBox()
        self.open_button = QPushButton(tr("&Récupérer"))
        self.open_button.setProperty("variant", "primary")
        self.delete_button = QPushButton(tr("&Supprimer la copie"))
        self.delete_button.setProperty("variant", "danger")
        self.later_button = QPushButton(tr("&Plus tard"))
        self.later_button.setProperty("variant", "secondary")
        buttons.addButton(self.open_button, QDialogButtonBox.ButtonRole.AcceptRole)
        # An action role puts it at the left, apart from the two buttons that lose nothing.
        buttons.addButton(self.delete_button, QDialogButtonBox.ButtonRole.ActionRole)
        buttons.addButton(self.later_button, QDialogButtonBox.ButtonRole.RejectRole)
        add_footer_box(self, buttons)
        self.open_button.setDefault(True)
        self.open_button.clicked.connect(self._open)
        self.delete_button.clicked.connect(self.delete_current)
        self.later_button.clicked.connect(self.reject)
        size_to_content(self)

    def choice(self) -> RecoveryChoice:
        """The copy to open (``None``: none) and those the user deleted."""
        return self._opened, list(self._deleted)

    def current(self) -> Recovery | None:
        item = self.list.currentItem()
        session = item.data(Qt.ItemDataRole.UserRole) if item is not None else None
        return next((each for each in self._copies if each.session == session), None)

    def _open(self, *_args: object) -> None:
        self._opened = self.current()
        if self._opened is not None:
            self.accept()

    def delete_current(self) -> None:
        """Deletes the selected copy, once confirmed; the dialog closes with the last one."""
        each = self.current()
        if each is None or not self.confirm_delete(each):
            return
        self._deleted.append(each)
        self._copies.remove(each)
        self.list.takeItem(self.list.currentRow())
        if not self._copies:
            self.reject()

    def _confirm_delete_box(self, each: Recovery) -> bool:
        answer = QMessageBox.question(
            self,
            tr("Supprimer la copie"),
            tr(
                "Supprimer la copie de « {name} » ? Les modifications qu'elle contient seront "
                "perdues."
            ).format(name=each.name),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        return answer == QMessageBox.StandardButton.Yes
