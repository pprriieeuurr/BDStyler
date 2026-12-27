"""The "Diagnose a disc" dialog: the disc chosen, the reading outside the interface thread, the
report line by line, and its door in the File view (the other one, at the end of a compilation,
is tested in ``tests/gui/test_compile_dialog.py``).

libbluray is replaced, whatever the ffmpeg of the machine; the reading and the judges are the
real ones. The diagnosis itself is tested in ``tests/core/test_diagnosis.py``.
"""

from __future__ import annotations

import dataclasses
import threading
from collections.abc import Callable, Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from PySide6.QtGui import QTextCursor
from PySide6.QtWidgets import QApplication

from bdstyler.core import diagnosis
from bdstyler.core.diagnosis import Diagnosis, Libbluray, Stream
from bdstyler.diagnostics.semantics import Check, ExpectedDisc
from bdstyler.gui.diagnosis_dialog import DiagnosisDialog
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.main_window import MainWindow
from bdstyler.gui.qt_utils import tone
from bdstyler.models import Project
from bdstyler.tasks import OperationCancelled


@dataclasses.dataclass
class FakeLibbluray:
    """libbluray as a test wants it: what it answers, and where and from which thread it is
    asked.
    """

    answer: Libbluray = dataclasses.field(
        default_factory=lambda: Libbluray(skipped="pas d'essai ici")
    )
    targets: list[Path] = dataclasses.field(default_factory=list)
    threads: list[int] = dataclasses.field(default_factory=list)

    def __call__(self, target: Path, **kwargs: Any) -> Libbluray:
        self.targets.append(target)
        self.threads.append(threading.get_ident())
        return self.answer


@pytest.fixture
def libbluray(monkeypatch: pytest.MonkeyPatch) -> FakeLibbluray:
    fake = FakeLibbluray()
    monkeypatch.setattr(diagnosis, "probe_libbluray", fake)
    return fake


@pytest.fixture
def make_dialog(
    qapp: QApplication, sample_project: Project, tmp_path: Path
) -> Iterator[Callable[..., DiagnosisDialog]]:
    created: list[DiagnosisDialog] = []

    def make(project: Project | None = sample_project, **kwargs: Any) -> DiagnosisDialog:
        dialog = DiagnosisDialog(project, base_dir=tmp_path, **kwargs)
        dialog.show()
        created.append(dialog)
        return dialog

    yield make
    for dialog in created:
        dialog.close()


def unreadable_disc(root: Path) -> Path:
    """A disc folder whose index cannot be read: the judges say why."""
    (root / "BDMV").mkdir(parents=True)
    (root / "BDMV" / "index.bdmv").write_bytes(b"INDY0200" + bytes(100))
    return root


def report_lines(dialog: DiagnosisDialog) -> list[str]:
    return dialog.report_view.toPlainText().splitlines()


class TestTheDisc:
    def test_nothing_to_diagnose_without_a_disc(
        self, make_dialog: Callable[..., DiagnosisDialog]
    ) -> None:
        dialog = make_dialog()
        assert dialog.windowTitle() == "Diagnostiquer un disque" and dialog.path_edit.text() == ""
        assert not dialog.diagnose_button.isEnabled()
        assert dialog.compare_check.isEnabled() and not dialog.compare_check.isChecked()
        assert dialog.report_view.placeholderText().startswith("Le disque est relu par les juges")
        dialog.start()  # nothing to read
        assert dialog.found is None and not dialog.verdict_label.isVisible()

    def test_the_browse_buttons_fill_the_field(
        self, make_dialog: Callable[..., DiagnosisDialog], tmp_path: Path
    ) -> None:
        dialog = make_dialog()
        starts: list[Path] = []
        dialog.choose_folder = lambda start: starts.append(start) or tmp_path / "DISQUE"
        dialog.choose_image = lambda start: starts.append(start) or tmp_path / "disque.iso"
        dialog.folder_button.click()
        assert dialog.path_edit.text() == str(tmp_path / "DISQUE")
        assert dialog.diagnose_button.isEnabled()
        dialog.image_button.click()
        assert dialog.path_edit.text() == str(tmp_path / "disque.iso")
        assert starts == [tmp_path, tmp_path / "DISQUE"]  # in base_dir, then at the disc
        dialog.choose_folder = lambda start: None  # canceled: nothing changes
        dialog.folder_button.click()
        assert dialog.path_edit.text() == str(tmp_path / "disque.iso")

    def test_an_image_is_not_compared(
        self, make_dialog: Callable[..., DiagnosisDialog], tmp_path: Path
    ) -> None:
        image = tmp_path / "disque.iso"
        image.write_bytes(bytes(2048))
        dialog = make_dialog(path=image, compare=True)
        assert dialog.compare_check.isChecked() and not dialog.compare_check.isEnabled()
        dialog.path_edit.setText(str(tmp_path))  # a folder: it can be
        assert dialog.compare_check.isEnabled()
        assert not make_dialog(project=None).compare_check.isEnabled()  # nothing to compare with


class TestDiagnosis:
    def test_a_folder_read_back_outside_the_interface_thread(
        self, make_dialog: Callable[..., DiagnosisDialog], libbluray: FakeLibbluray, tmp_path: Path
    ) -> None:
        disc = unreadable_disc(tmp_path / "DISQUE")
        dialog = make_dialog(path=disc / "BDMV")
        dialog.diagnose_button.click()
        found = dialog.found
        assert found is not None and (found.kind, found.path, found.compared) == (
            "folder",
            disc,
            False,
        )
        assert libbluray.targets == [disc] and libbluray.threads[0] != threading.get_ident()
        assert dialog.verdict_label.text() == f"✗  1 problème trouvé.\n{disc}"
        assert dialog.verdict_label.property("tone") == "error"
        lines = report_lines(dialog)
        assert lines[:2] == [
            "Juges indépendants",
            "✗  Le disque n'a pas pu être relu : signature b'INDY' instead of b'INDX'",
        ]
        assert lines[2:4] == ["libbluray", "•  Non essayé : pas d'essai ici."]

    def test_an_image_without_a_problem(
        self, make_dialog: Callable[..., DiagnosisDialog], libbluray: FakeLibbluray, tmp_path: Path
    ) -> None:
        pytest.importorskip("udfkit")
        from bdstyler.encoders.iso import UdfkitBackend

        backend = UdfkitBackend(date=datetime(2026, 12, 4, tzinfo=UTC))
        folder = unreadable_disc(tmp_path / "DISQUE")  # an image holds what it is given
        image = backend.build(folder, "DIAGNOSTIC", tmp_path / "disque.iso").path
        dialog = make_dialog(path=image)
        dialog.start()
        found = dialog.found
        assert found is not None and found.kind == "image" and found.problems == []
        assert dialog.verdict_label.text() == f"✓  Aucun problème trouvé.\n{image}"
        assert dialog.verdict_label.property("tone") == "success"
        assert report_lines(dialog)[:3] == [
            "Image ISO",
            "✓  UDF 2.50 avec une partition de métadonnées, comme sur un BD-ROM.",
            "✓  Descripteurs intacts.",
        ]
        assert libbluray.targets == [image]

    def test_each_line_of_the_report_after_its_mark(
        self,
        make_dialog: Callable[..., DiagnosisDialog],
        monkeypatch: pytest.MonkeyPatch,
        tmp_path: Path,
    ) -> None:
        found = Diagnosis(
            tmp_path,
            "folder",
            checks=(
                Check(ok=True, text="index.bdmv: consistent lengths"),
                Check(ok=False, text="BACKUP/index.bdmv identical to index.bdmv"),
            ),
            libbluray=Libbluray(
                opened=True,
                playlists=(("00001", 185),),
                streams=(Stream("video", "h264", 1920, 1080),),
            ),
        )
        monkeypatch.setattr(diagnosis, "diagnose", lambda path, **kwargs: found)
        dialog = make_dialog(path=tmp_path)
        dialog.start()
        assert report_lines(dialog) == [
            "Juges indépendants",
            "•  Sans projet : seule la cohérence des fichiers est contrôlée (longueurs, tables "
            "EP, paquets, CRC, copies BACKUP).",
            "✗  1 contrôle réussi sur 2.",
            "✗  Vérification en échec : BACKUP/index.bdmv identical to index.bdmv",
            "libbluray",
            "✓  libbluray ouvre le disque.",
            "•  Titres d'au moins 3 minutes : 00001.mpls (3:05).",
            "✓  Le plus long se lit : vidéo h264 1920×1080.",
            "Limites",
            "•  Ces contrôles vérifient la structure du disque ; seul un essai sur une platine "
            "prouve qu'elle le lit.",
            "Détail des contrôles",
            "•  Les intitulés des contrôles sont en anglais.",
            "✓  index.bdmv: consistent lengths",
            "✗  BACKUP/index.bdmv identical to index.bdmv",
        ]
        html = dialog.report_view.toHtml()
        assert tone("success") in html and tone("error") in html  # the marks in their colors

    def test_the_first_problem_of_a_long_report_is_in_view(
        self,
        make_dialog: Callable[..., DiagnosisDialog],
        monkeypatch: pytest.MonkeyPatch,
        tmp_path: Path,
    ) -> None:
        # the contents alone fill the view, before what the judges say of the disc
        playlist = {"items": [{"duration_s": 60, "streams": []}], "marks": []}
        disc = {
            "index": {"titles": []},
            "playlists": {f"{number:05d}": playlist for number in range(80)},
            "streams": {},
        }
        check = Check(ok=False, text="BACKUP/index.bdmv identical to index.bdmv")
        found = Diagnosis(tmp_path, "folder", disc=disc, checks=(check,))
        monkeypatch.setattr(diagnosis, "diagnose", lambda path, **kwargs: found)
        dialog = make_dialog(path=tmp_path)
        dialog.start()
        QApplication.processEvents()
        view = dialog.report_view
        document = view.document()
        shown = [document.findBlockByNumber(n) for n in range(document.blockCount())]
        first = next(block for block in shown if block.text().startswith("✗"))
        title = next(block for block in shown if block.text() == "Juges indépendants")
        for block in (title, first):
            place = view.cursorRect(QTextCursor(block))
            assert 0 <= place.top() and place.bottom() <= view.viewport().height()
        assert not view.textCursor().hasSelection()

    def test_compared_with_the_open_project(
        self,
        make_dialog: Callable[..., DiagnosisDialog],
        monkeypatch: pytest.MonkeyPatch,
        sample_project: Project,
        tmp_path: Path,
    ) -> None:
        asked: list[ExpectedDisc | None] = []

        def diagnose(
            path: Path, *, expected: ExpectedDisc | None = None, **kwargs: Any
        ) -> Diagnosis:
            asked.append(expected)
            return Diagnosis(path, "folder", compared=expected is not None)

        monkeypatch.setattr(diagnosis, "diagnose", diagnose)
        dialog = make_dialog(path=tmp_path, compare=True)
        dialog.start()
        assert dialog.found is not None and dialog.found.compared
        dialog.compare_check.setChecked(False)
        dialog.start()
        assert asked == [diagnosis.expectations(sample_project), None]

    def test_a_project_that_gives_no_disc(
        self,
        make_dialog: Callable[..., DiagnosisDialog],
        monkeypatch: pytest.MonkeyPatch,
        sample_project: Project,
        tmp_path: Path,
    ) -> None:
        monkeypatch.setattr(diagnosis, "diagnose", lambda *args, **kwargs: pytest.fail("lu"))
        sample_project.titles.clear()
        dialog = make_dialog(path=tmp_path, compare=True)
        dialog.start()
        assert dialog.found is None
        assert dialog.verdict_label.text().startswith("✗  Le projet ne peut pas être compilé : ")

    def test_nothing_to_diagnose_there(
        self, make_dialog: Callable[..., DiagnosisDialog], libbluray: FakeLibbluray, tmp_path: Path
    ) -> None:
        dialog = make_dialog(path=tmp_path)
        dialog.start()
        assert dialog.found is None and report_lines(dialog) == []
        assert dialog.verdict_label.text() == (
            f"✗  « {tmp_path} » n'est pas le dossier d'un disque : BDMV/index.bdmv est introuvable."
        )
        assert libbluray.targets == []

    def test_a_stopped_reading_leaves_no_report(
        self,
        make_dialog: Callable[..., DiagnosisDialog],
        libbluray: FakeLibbluray,
        monkeypatch: pytest.MonkeyPatch,
        tmp_path: Path,
    ) -> None:
        dialog = make_dialog(path=unreadable_disc(tmp_path / "DISQUE"))
        dialog.start()
        assert dialog.found is not None and report_lines(dialog)

        def stopped(path: Path, **kwargs: Any) -> Diagnosis:
            raise OperationCancelled

        monkeypatch.setattr(diagnosis, "diagnose", stopped)
        dialog.start()
        assert dialog.found is None and report_lines(dialog) == []
        assert dialog.verdict_label.text() == "■  Diagnostic annulé."
        assert dialog.verdict_label.property("tone") is None


class TestInTheWindow:
    def test_the_file_view_opens_it_next_to_the_project(
        self, qapp: QApplication, sample_project: Project, tmp_path: Path
    ) -> None:
        window = MainWindow(
            ProjectDocument(sample_project, tmp_path / "demo.bdstyler"), restore_state=False
        )
        window.report_error = lambda title, text: pytest.fail(f"{title}: {text}")
        window.show()
        qapp.processEvents()
        window.open_backstage()
        commands = window._backstage.command_buttons
        offered = [action for _button, action in commands]
        assert offered.index(window.act_compile) < offered.index(window.act_diagnose)
        assert window.act_diagnose.text() == "&Diagnostiquer un disque…"
        (button,) = [button for button, action in commands if action is window.act_diagnose]
        assert button.text() == "Diagnostiquer un disque" and button.isEnabled()
        button.click()
        assert not window._backstage_open()  # back to the project, then the dialog
        dialog = window.diagnosis_dialog
        assert dialog is not None and dialog.isVisible() and dialog.isModal()
        assert dialog.path_edit.text() == "" and not dialog.compare_check.isChecked()
        starts: list[Path] = []
        dialog.choose_folder = lambda start: starts.append(start) or None
        dialog.folder_button.click()
        assert starts == [tmp_path]  # the folder of the project
        dialog.reject()
        again = window.diagnose_disc(tmp_path, compare=True)
        assert again is not dialog and window.diagnosis_dialog is again
        assert again.path_edit.text() == str(tmp_path) and again.compare_check.isChecked()
        again.reject()
