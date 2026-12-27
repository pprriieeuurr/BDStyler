"""Recovery of unsaved changes (``bdstyler.gui.recovery``): the copy a window keeps aside, the
sessions that ended badly, the offer at startup.

The files themselves: ``tests/core/test_recovery.py``.
"""

from __future__ import annotations

import itertools
import logging
import subprocess
import sys
from collections.abc import Callable, Iterator
from datetime import datetime
from pathlib import Path

import pytest
import shiboken6
from PySide6.QtCore import QDeadlineTimer, QLocale, QObject
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialog, QLabel, QMessageBox

from bdstyler.core import recovery
from bdstyler.core.project_io import load_project, project_to_dict, save_project
from bdstyler.core.templates import BLANK
from bdstyler.gui import operations as ops
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.main_window import MainWindow
from bdstyler.gui.recovery import RecoveryChoice, RecoveryDialog, RecoveryKeeper, describe
from bdstyler.models import Project

MOMENT = datetime(2026, 12, 6, 14, 3, 27)


def left(folder: Path) -> list[str]:
    """What the folder of the copies holds."""
    return sorted(path.name for path in folder.iterdir()) if folder.is_dir() else []


def names(session: str, *, copy: bool = False) -> list[str]:
    """The files of a running session: its lock, and its copy if it has one."""
    return [f"{session}.lock"] + ([f"{session}.recovery.json"] if copy else [])


def change(doc: ProjectDocument) -> None:
    """An ordinary change of the project, which can be undone."""
    ops.add_menu(doc, "Bonus")


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    return tmp_path / "recovery"


@pytest.fixture
def keepers(qapp: QApplication, folder: Path) -> Iterator[Callable[..., RecoveryKeeper]]:
    """Makes keepers (sessions) on ``folder``; they are closed and deleted after the test."""
    holder = QObject()
    made: list[RecoveryKeeper] = []

    def make(where: Path | None = folder) -> RecoveryKeeper:
        made.append(RecoveryKeeper(holder, where))
        return made[-1]

    yield make
    for keeper in made:
        keeper.close()
    shiboken6.delete(holder)


class TestKeeper:
    def test_nothing_is_written_while_the_project_is_as_its_file(
        self, keepers: Callable[..., RecoveryKeeper], doc: ProjectDocument, folder: Path
    ) -> None:
        keeper = keepers()
        keeper.bind(doc)
        assert not keeper.save_now()
        assert left(folder) == names(keeper.session)  # the lock of a session that runs

    def test_a_change_is_copied_once_and_the_copy_gives_the_project_back(
        self, keepers: Callable[..., RecoveryKeeper], doc: ProjectDocument, folder: Path
    ) -> None:
        keeper = keepers()
        keeper.bind(doc)
        change(doc)
        assert keeper.save_now()
        assert not keeper.save_now()  # nothing changed since: the file is not written again
        assert left(folder) == names(keeper.session, copy=True)
        (copy,) = recovery.pending(folder)
        assert copy.session == keeper.session and copy.name == "Démo"
        assert project_to_dict(recovery.read(copy)) == project_to_dict(doc.project)
        doc.project.name = "Renommé"  # the next change replaces the copy
        doc.undo_stack.undo()
        doc.undo_stack.redo()
        assert keeper.save_now()
        assert recovery.read(recovery.pending(folder)[0]).name == "Renommé"

    def test_the_copy_names_the_file_of_the_project(
        self, keepers: Callable[..., RecoveryKeeper], sample_project: Project, folder: Path
    ) -> None:
        keeper = keepers()
        doc = ProjectDocument(sample_project, folder.parent / "Vacances.bdstyler")
        keeper.bind(doc)
        doc.mark_modified()  # files found again on opening: no command, yet it differs
        assert keeper.save_now()
        (copy,) = recovery.pending(folder)
        assert copy.project_path == folder.parent / "Vacances.bdstyler"
        assert copy.name == "Vacances.bdstyler"

    def test_a_project_already_modified_when_bound_is_copied(
        self, keepers: Callable[..., RecoveryKeeper], doc: ProjectDocument
    ) -> None:
        doc.mark_modified()
        keeper = keepers()
        keeper.bind(doc)
        assert keeper.save_now()

    def test_saving_removes_the_copy(
        self, keepers: Callable[..., RecoveryKeeper], doc: ProjectDocument, folder: Path
    ) -> None:
        keeper = keepers()
        keeper.bind(doc)
        change(doc)
        assert keeper.save_now()
        doc.mark_saved()
        assert left(folder) == names(keeper.session)
        assert not keeper.save_now()
        change(doc)  # and the next change is followed again
        assert keeper.save_now()

    def test_undoing_back_to_the_file_removes_the_copy(
        self, keepers: Callable[..., RecoveryKeeper], doc: ProjectDocument, folder: Path
    ) -> None:
        keeper = keepers()
        keeper.bind(doc)
        change(doc)
        assert keeper.save_now()
        doc.undo_stack.undo()
        assert left(folder) == names(keeper.session)

    def test_another_project_drops_the_copy_of_the_previous_one(
        self,
        keepers: Callable[..., RecoveryKeeper],
        doc: ProjectDocument,
        folder: Path,
        qapp: QApplication,
    ) -> None:
        keeper = keepers()
        keeper.bind(doc)
        change(doc)
        assert keeper.save_now()
        other = ProjectDocument(Project.new())
        keeper.bind(other)  # the changes of the first were given up
        assert left(folder) == names(keeper.session)
        change(doc)  # the project left behind no longer speaks to the keeper
        doc.deleteLater()  # nor its undo stack when it dies (it empties itself)
        qapp.processEvents()
        assert not keeper.save_now()
        change(other)
        assert keeper.save_now()
        assert recovery.read(recovery.pending(folder)[0]).name == other.project.name

    def test_a_copy_that_cannot_be_written_is_tried_again(
        self,
        keepers: Callable[..., RecoveryKeeper],
        doc: ProjectDocument,
        folder: Path,
        monkeypatch: pytest.MonkeyPatch,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        keeper = keepers()
        keeper.bind(doc)
        change(doc)

        def full(*args: object, **kwargs: object) -> Path:
            raise OSError(28, "No space left on device")

        with monkeypatch.context() as patched, caplog.at_level(logging.WARNING, "bdstyler"):
            patched.setattr(recovery, "write", full)
            assert not keeper.save_now()  # no message to the user: the journal says it
        (record,) = caplog.records
        assert record.levelname == "WARNING" and "No space left" in record.getMessage()
        assert keeper.save_now()  # the minute after, with room again

    def test_closing_leaves_nothing_and_writes_nothing_more(
        self, keepers: Callable[..., RecoveryKeeper], doc: ProjectDocument, folder: Path
    ) -> None:
        keeper = keepers()
        keeper.bind(doc)
        change(doc)
        assert keeper.save_now()
        keeper.close()
        assert left(folder) == []
        change(doc)
        assert not keeper.save_now()
        assert left(folder) == []

    def test_the_copy_is_written_by_itself_while_the_project_changes(
        self,
        keepers: Callable[..., RecoveryKeeper],
        doc: ProjectDocument,
        folder: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        assert RecoveryKeeper.INTERVAL_MS == 60_000  # every minute
        monkeypatch.setattr(RecoveryKeeper, "INTERVAL_MS", 20)
        keeper = keepers()
        keeper.bind(doc)
        change(doc)
        written = names(keeper.session, copy=True)
        # Not a fixed delay: the timer waits its turn behind all that the tests before left
        # Qt to do, which takes longer on a slow machine.
        deadline = QDeadlineTimer(10_000)
        while left(folder) != written and not deadline.hasExpired():
            QTest.qWait(20)
        assert left(folder) == written

    def test_without_a_folder_nothing_is_ever_written(
        self, keepers: Callable[..., RecoveryKeeper], doc: ProjectDocument, folder: Path
    ) -> None:
        keeper = keepers(None)
        assert keeper.folder is None
        keeper.bind(doc)
        change(doc)
        assert not keeper.save_now()
        assert keeper.orphans() == []
        keeper.remove("anything")  # nothing to do, no error
        assert not folder.exists()

    def test_a_folder_that_cannot_be_made_leaves_the_window_without_copies(
        self, keepers: Callable[..., RecoveryKeeper], doc: ProjectDocument, tmp_path: Path
    ) -> None:
        blocker = tmp_path / "file"
        blocker.write_text("not a folder", encoding="utf-8")
        keeper = keepers(blocker / "recovery")
        keeper.bind(doc)
        change(doc)
        assert not keeper.save_now()
        assert keeper.orphans() == []


class TestDeadSessions:
    def test_the_copy_of_a_session_that_no_longer_runs_is_an_orphan(
        self, keepers: Callable[..., RecoveryKeeper], sample_project: Project, folder: Path
    ) -> None:
        recovery.write(folder, "dead", sample_project, None, now=MOMENT)
        keeper = keepers()
        (found,) = keeper.orphans()
        assert found.session == "dead" and found.saved_at == MOMENT
        assert keeper.orphans() == [found]  # asked twice: the same answer
        keeper.remove("dead")
        assert left(folder) == names(keeper.session)

    def test_the_copies_of_running_sessions_are_not_offered(
        self, keepers: Callable[..., RecoveryKeeper], doc: ProjectDocument, folder: Path
    ) -> None:
        first, second = keepers(), keepers()
        first.bind(doc)
        change(doc)
        assert first.save_now()
        assert first.orphans() == []  # its own
        assert second.orphans() == []  # that of a session which runs
        first.close()
        assert second.orphans() == []  # closed normally: nothing left to offer

    def test_two_starts_at_once_do_not_offer_the_same_copy(
        self, keepers: Callable[..., RecoveryKeeper], sample_project: Project, folder: Path
    ) -> None:
        recovery.write(folder, "dead", sample_project, None, now=MOMENT)
        first, second = keepers(), keepers()
        assert [each.session for each in first.orphans()] == ["dead"]
        assert second.orphans() == []  # the first one is asking its user
        first.release("dead")  # "later"
        assert [each.session for each in second.orphans()] == ["dead"]
        second.release("dead")
        assert "dead.recovery.json" in left(folder) and "dead.lock" not in left(folder)

    def test_the_most_recent_copy_comes_first(
        self, keepers: Callable[..., RecoveryKeeper], sample_project: Project, folder: Path
    ) -> None:
        for session, day in (("old", 1), ("new", 3), ("middle", 2)):
            recovery.write(folder, session, sample_project, None, now=datetime(2026, 12, day))
        assert [each.session for each in keepers().orphans()] == ["new", "middle", "old"]

    def test_closing_gives_back_the_copies_being_offered(
        self, keepers: Callable[..., RecoveryKeeper], sample_project: Project, folder: Path
    ) -> None:
        recovery.write(folder, "dead", sample_project, None, now=MOMENT)
        first = keepers()
        assert len(first.orphans()) == 1
        first.close()  # the window was closed with the question still open
        assert left(folder) == ["dead.recovery.json"]
        assert len(keepers().orphans()) == 1

    def test_a_session_killed_leaves_its_copy_to_the_next_start(
        self, keepers: Callable[..., RecoveryKeeper], folder: Path
    ) -> None:
        # For real: another process holds its session, then dies without closing anything.
        script = (
            "import os, sys\n"
            "from pathlib import Path\n"
            "from PySide6.QtCore import QCoreApplication, QObject\n"
            "from bdstyler.gui.document import ProjectDocument\n"
            "from bdstyler.gui.recovery import RecoveryKeeper\n"
            "from bdstyler.models import Project\n"
            "app = QCoreApplication([])\n"
            "holder = QObject()\n"
            "keeper = RecoveryKeeper(holder, Path(sys.argv[1]))\n"
            "doc = ProjectDocument(Project.new())\n"
            "keeper.bind(doc)\n"
            "doc.project.name = 'Left behind'\n"
            "doc.mark_modified()\n"
            "assert keeper.save_now()\n"
            "print(keeper.session, flush=True)\n"
            "sys.stdin.readline()\n"
            "os._exit(1)\n"
        )
        child = subprocess.Popen(
            [sys.executable, "-c", script, str(folder)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
        )
        try:
            assert child.stdin is not None and child.stdout is not None
            session = child.stdout.readline().strip()
            assert len(session) == 32, "the other process did not start its session"
            keeper = keepers()
            assert keeper.orphans() == []  # it lives: its copy is its own
            assert sorted(left(folder)) == sorted(names(session, copy=True) + names(keeper.session))
            child.stdin.write("die\n")
            child.stdin.flush()
            assert child.wait(timeout=60) == 1
            (found,) = keeper.orphans()  # it died: its lock can be taken
            assert found.session == session and found.name == "Left behind"
            assert recovery.read(found).name == "Left behind"
            keeper.remove(session)
            assert left(folder) == names(keeper.session)
        finally:
            if child.poll() is None:
                child.kill()
                child.wait(timeout=60)
            for stream in (child.stdin, child.stdout):
                if stream is not None:
                    stream.close()

    def test_the_lock_of_a_dead_session_without_a_copy_is_swept_away(
        self, keepers: Callable[..., RecoveryKeeper], folder: Path
    ) -> None:
        # Died with nothing unsaved: only its lock stays, written as QLockFile writes them
        # (the number of a process that no longer runs, then the program and the machine).
        dead = subprocess.Popen([sys.executable, "-c", "pass"])
        dead.wait(timeout=60)
        folder.mkdir()
        (folder / "gone.lock").write_text(f"{dead.pid}\npython\n\n", encoding="utf-8")
        (folder / "torn.lock").write_text("left by a power cut", encoding="utf-8")
        (folder / "torn.recovery.json").write_text("{", encoding="utf-8")
        keeper = keepers()
        assert keeper.orphans() == []
        # The lock without a copy is gone; an unreadable copy keeps its lock, as it is.
        assert left(folder) == sorted([*names(keeper.session), "torn.lock", "torn.recovery.json"])


class TestDescribe:
    @pytest.fixture(autouse=True)
    def french_dates(self) -> Iterator[None]:
        previous = QLocale()
        QLocale.setDefault(QLocale(QLocale.Language.French, QLocale.Country.France))
        yield
        QLocale.setDefault(previous)

    def test_a_copy_says_its_name_its_moment_and_its_file(self, tmp_path: Path) -> None:
        path = tmp_path / "Vacances.bdstyler"
        copy = recovery.Recovery("s", tmp_path / "s.recovery.json", MOMENT, path, path.name)
        assert describe(copy) == f"Vacances.bdstyler — copie du 06/12/2026 14:03\n{path}"

    def test_a_project_never_saved_says_so(self, tmp_path: Path) -> None:
        copy = recovery.Recovery("s", tmp_path / "s.recovery.json", MOMENT, None, "Démo")
        assert describe(copy) == "Démo — copie du 06/12/2026 14:03\nProjet jamais enregistré"

    def test_a_copy_without_a_date_only_gives_its_name(self, tmp_path: Path) -> None:
        copy = recovery.Recovery("s", tmp_path / "s.recovery.json", None, None, "Démo")
        assert describe(copy) == "Démo\nProjet jamais enregistré"


def copies(count: int, tmp_path: Path) -> list[recovery.Recovery]:
    return [
        recovery.Recovery(
            f"s{number}", tmp_path / f"s{number}.recovery.json", MOMENT, None, f"Projet {number}"
        )
        for number in range(1, count + 1)
    ]


class TestDialog:
    def test_the_copies_are_listed_the_first_one_selected(
        self, qapp: QApplication, tmp_path: Path
    ) -> None:
        dialog = RecoveryDialog(copies(2, tmp_path))
        assert dialog.windowTitle() == "Récupération de projets"
        assert dialog.list.count() == 2 and dialog.list.currentRow() == 0
        assert dialog.list.item(1).text().startswith("Projet 2 — copie du ")
        assert dialog.current() == copies(2, tmp_path)[0]
        assert dialog.choice() == (None, [])
        assert dialog.open_button.isDefault()
        message = dialog.findChildren(QLabel)[0].text()
        assert message.startswith("BDStyler ne s'est pas fermé normalement.")
        assert message.endswith("de ces projets ont été conservées :")

    def test_one_copy_is_told_in_the_singular(self, qapp: QApplication, tmp_path: Path) -> None:
        dialog = RecoveryDialog(copies(1, tmp_path))
        assert dialog.findChildren(QLabel)[0].text().endswith("de ce projet ont été conservées :")

    def test_the_entries_of_the_list_do_not_overlap(
        self, qapp: QApplication, tmp_path: Path
    ) -> None:
        """The items are laid out when they are added: with the room that the style sheet puts
        around them, or each one covers the foot of the one above.
        """
        dialog = RecoveryDialog(copies(3, tmp_path))
        dialog.show()
        qapp.processEvents()
        rects = [dialog.list.visualItemRect(dialog.list.item(row)) for row in range(3)]
        assert all(above.bottom() < below.top() for above, below in itertools.pairwise(rects))
        assert all(rect.height() == dialog.list.sizeHintForRow(0) for rect in rects)
        dialog.close()

    def test_recover_opens_the_selected_copy(self, qapp: QApplication, tmp_path: Path) -> None:
        dialog = RecoveryDialog(copies(2, tmp_path))
        dialog.list.setCurrentRow(1)
        dialog.open_button.click()
        assert dialog.result() == QDialog.DialogCode.Accepted
        assert dialog.choice() == (copies(2, tmp_path)[1], [])

    def test_a_double_click_opens_too(self, qapp: QApplication, tmp_path: Path) -> None:
        dialog = RecoveryDialog(copies(2, tmp_path))
        dialog.list.setCurrentRow(1)
        dialog.list.itemDoubleClicked.emit(dialog.list.item(1))
        assert dialog.result() == QDialog.DialogCode.Accepted
        assert dialog.choice()[0] == copies(2, tmp_path)[1]

    def test_later_decides_nothing(self, qapp: QApplication, tmp_path: Path) -> None:
        dialog = RecoveryDialog(copies(2, tmp_path))
        dialog.later_button.click()
        assert dialog.result() == QDialog.DialogCode.Rejected
        assert dialog.choice() == (None, [])

    def test_a_copy_is_deleted_only_once_confirmed(
        self, qapp: QApplication, tmp_path: Path
    ) -> None:
        first, second = copies(2, tmp_path)
        dialog = RecoveryDialog([first, second])
        dialog.show()
        asked: list[recovery.Recovery] = []
        dialog.confirm_delete = lambda each: bool(asked.append(each))  # "No"
        dialog.delete_button.click()
        assert asked == [first] and dialog.list.count() == 2 and dialog.choice() == (None, [])
        dialog.confirm_delete = lambda each: True
        dialog.delete_button.click()
        assert dialog.list.count() == 1 and dialog.current() == second
        assert dialog.choice() == (None, [first]) and dialog.isVisible()
        dialog.open_button.click()  # the other one can still be opened
        assert dialog.choice() == (second, [first])

    def test_the_dialog_closes_with_its_last_copy(self, qapp: QApplication, tmp_path: Path) -> None:
        (only,) = copies(1, tmp_path)
        dialog = RecoveryDialog([only])
        dialog.show()
        dialog.confirm_delete = lambda each: True
        dialog.delete_button.click()
        assert not dialog.isVisible() and dialog.result() == QDialog.DialogCode.Rejected
        assert dialog.choice() == (None, [only])


@pytest.fixture
def windows(qapp: QApplication, folder: Path) -> Iterator[Callable[..., MainWindow]]:
    """Makes windows whose copies go to ``folder``; any dialog fails the test unless the test
    replaces it. They are closed after the test, their changes given up.
    """
    made: list[MainWindow] = []

    def make(project: Project | None = None, path: Path | None = None) -> MainWindow:
        doc = ProjectDocument(project, path) if project is not None else None
        window = MainWindow(doc, restore_state=False, recovery_dir=folder)
        window.report_error = lambda title, text: pytest.fail(f"{title}: {text}")
        window.ask_recovery = lambda found: pytest.fail("a recovery was offered")
        window.ask_save_changes = lambda: pytest.fail("saving the changes was asked")
        made.append(window)
        return window

    yield make
    for window in made:
        window.ask_save_changes = lambda: QMessageBox.StandardButton.Discard
        window.close()


def left_behind(folder: Path, project: Project, path: Path | None = None) -> None:
    """The copy of a session that ended badly, with a change its file does not have."""
    project.name = "Modifié puis perdu"
    recovery.write(folder, "dead", project, path, now=MOMENT)


def start_page(window: MainWindow) -> bool:
    """Whether the window shows its start page, the Home page of the File view: what startup
    shows when there is no project to open.
    """
    return window._backstage_open() and window._backstage.current_page == "home"


class TestWindow:
    def test_the_changes_are_put_aside_and_saving_removes_the_copy(
        self,
        windows: Callable[..., MainWindow],
        sample_project: Project,
        folder: Path,
        tmp_path: Path,
    ) -> None:
        window = windows(sample_project)
        session = window.recovery.session
        assert left(folder) == names(session)
        change(window.document)
        assert window.recovery.save_now()
        assert left(folder) == names(session, copy=True)
        assert window.save_to(tmp_path / "Démo.bdstyler")
        assert left(folder) == names(session)

    def test_a_window_closed_normally_leaves_nothing_to_recover(
        self, windows: Callable[..., MainWindow], sample_project: Project, folder: Path
    ) -> None:
        window = windows(sample_project)
        change(window.document)
        assert window.recovery.save_now()
        window.ask_save_changes = lambda: QMessageBox.StandardButton.Discard
        assert window.close()
        assert left(folder) == []

    def test_a_close_that_is_cancelled_keeps_the_copy(
        self, windows: Callable[..., MainWindow], sample_project: Project, folder: Path
    ) -> None:
        window = windows(sample_project)
        change(window.document)
        assert window.recovery.save_now()
        window.ask_save_changes = lambda: QMessageBox.StandardButton.Cancel
        assert not window.close()
        assert left(folder) == names(window.recovery.session, copy=True)
        change(window.document)  # the session goes on
        assert window.recovery.save_now()

    def test_a_new_project_drops_the_copy_of_the_one_given_up(
        self, windows: Callable[..., MainWindow], sample_project: Project, folder: Path
    ) -> None:
        window = windows(sample_project)
        change(window.document)
        assert window.recovery.save_now()
        window.ask_save_changes = lambda: QMessageBox.StandardButton.Discard
        window.new_project()  # the templates, on the New page of the File view
        backstage = window._backstage
        backstage.gallery.setCurrentRow(backstage.gallery.values().index(BLANK))
        backstage.create_button.click()
        assert not window._backstage_open() and window.document.path is None
        assert left(folder) == names(window.recovery.session)
        assert not window.recovery.save_now()

    def test_without_a_copy_startup_goes_straight_to_the_start_page(
        self, windows: Callable[..., MainWindow]
    ) -> None:
        window = windows()
        window.show_startup()
        assert start_page(window)

    def test_a_project_given_at_startup_keeps_the_start_page_away(
        self, windows: Callable[..., MainWindow], sample_project: Project, tmp_path: Path
    ) -> None:
        given = windows(sample_project)
        given.show_startup(start_dialog=False)  # named on the command line
        opened = windows(sample_project, tmp_path / "ouvert.bdstyler")
        opened.show_startup()  # opened meanwhile
        modified = windows()
        modified.document.mark_modified()  # videos dropped while the window was starting
        modified.show_startup()
        assert not any(window._backstage_open() for window in (given, opened, modified))

    def test_the_changes_of_a_session_that_ended_badly_come_back(
        self,
        windows: Callable[..., MainWindow],
        sample_project: Project,
        folder: Path,
        tmp_path: Path,
    ) -> None:
        project_file = tmp_path / "Vacances.bdstyler"
        save_project(sample_project, project_file)
        left_behind(folder, sample_project, project_file)
        window = windows()
        offered: list[list[recovery.Recovery]] = []
        window.ask_recovery = lambda found: (offered.append(found), (found[0], []))[1]
        window.show_startup()
        assert not window._backstage_open()  # no start page: the project is there
        assert [each.name for each in offered[0]] == ["Vacances.bdstyler"]
        document = window.document
        assert document.project.name == "Modifié puis perdu"
        assert document.path == project_file and document.is_modified
        assert load_project(project_file).name == "Démo"  # its file is untouched
        assert window.statusBar().currentMessage() == (
            "« Vacances.bdstyler » récupéré : enregistrez-le pour garder ses modifications."
        )
        # This session keeps it from now on: the copy of the dead one is gone.
        assert left(folder) == names(window.recovery.session, copy=True)
        assert window.save()  # into its file, without asking where
        assert load_project(project_file).name == "Modifié puis perdu"
        assert left(folder) == names(window.recovery.session)

    def test_a_recovered_project_never_saved_has_no_file(
        self, windows: Callable[..., MainWindow], sample_project: Project, folder: Path
    ) -> None:
        left_behind(folder, sample_project)
        window = windows()
        window.ask_recovery = lambda found: (found[0], [])
        window.show_startup()
        assert not window._backstage_open()
        assert window.document.path is None and window.document.is_modified
        assert window.document.project.name == "Modifié puis perdu"

    def test_later_leaves_the_copy_for_the_next_start(
        self, windows: Callable[..., MainWindow], sample_project: Project, folder: Path
    ) -> None:
        left_behind(folder, sample_project)
        window = windows()
        window.ask_recovery = lambda found: (None, [])
        window.show_startup()
        assert start_page(window)  # nothing recovered: the start page, as usual
        assert left(folder) == sorted(["dead.recovery.json", *names(window.recovery.session)])
        other = windows()
        other.ask_recovery = lambda found: (found[0], [])
        other.show_startup()
        assert not other._backstage_open()
        assert other.document.project.name == "Modifié puis perdu"

    def test_a_copy_deleted_by_the_user_is_gone(
        self, windows: Callable[..., MainWindow], sample_project: Project, folder: Path
    ) -> None:
        left_behind(folder, sample_project)
        window = windows()
        window.ask_recovery = lambda found: (None, list(found))
        window.show_startup()
        assert start_page(window)
        assert left(folder) == names(window.recovery.session)

    def test_a_copy_that_cannot_be_opened_is_reported_and_kept(
        self, windows: Callable[..., MainWindow], sample_project: Project, folder: Path
    ) -> None:
        left_behind(folder, sample_project)
        window = windows()
        errors: list[tuple[str, str]] = []

        def torn_meanwhile(found: list[recovery.Recovery]) -> RecoveryChoice:
            found[0].file.write_text('{"format": "bdstyler-recovery", "document": 5}', "utf-8")
            return found[0], []

        window.ask_recovery = torn_meanwhile
        window.report_error = lambda title, text: errors.append((title, text))
        window.show_startup()
        ((title, text),) = errors
        assert title == "Récupération impossible" and text.startswith("Modifié puis perdu\n\n")
        assert window.document.project.name != "Modifié puis perdu"
        assert start_page(window)
        assert "dead.recovery.json" in left(folder) and "dead.lock" not in left(folder)

    def test_a_copy_opened_stays_until_this_session_has_its_own(
        self,
        windows: Callable[..., MainWindow],
        sample_project: Project,
        folder: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        left_behind(folder, sample_project)
        window = windows()
        window.ask_recovery = lambda found: (found[0], [])
        real = recovery.write

        def full(*args: object, **kwargs: object) -> Path:
            raise OSError(28, "No space left on device")

        monkeypatch.setattr(recovery, "write", full)
        window.show_startup()
        assert not window._backstage_open()
        assert window.document.project.name == "Modifié puis perdu"
        # The copy of this session could not be written: that of the dead one is still the
        # only one, and stays for the next start.
        assert left(folder) == sorted(["dead.recovery.json", *names(window.recovery.session)])
        monkeypatch.setattr(recovery, "write", real)

    def test_the_dialog_of_the_window_gives_the_choice_of_the_user(
        self,
        windows: Callable[..., MainWindow],
        sample_project: Project,
        folder: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        left_behind(folder, sample_project)
        window = windows()
        shown: list[tuple[object, int]] = []

        def exec_(dialog: RecoveryDialog) -> int:  # the modal loop, with a user who recovers
            shown.append((dialog.parent(), dialog.list.count()))
            dialog.open_button.click()
            return dialog.result()

        monkeypatch.setattr(RecoveryDialog, "exec", exec_)
        window.ask_recovery = window._ask_recovery_box
        window.show_startup()
        assert not window._backstage_open()
        assert shown == [(window, 1)]
        assert window.document.project.name == "Modifié puis perdu"
