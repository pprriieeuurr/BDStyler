"""The "Burn the disc" dialog: the drives, the disc, the options, the burn, the stop.

The drives are simulated (``bdstyler.burn.simulator``) but the engine and the dialog are the
real ones: a real worker thread, real signals between threads, a real look at the drive in a
thread of its own.
"""

from __future__ import annotations

import sys
import time
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest
import shiboken6
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QTextDocument
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMessageBox, QWidget

from bdstyler.burn import BurnOptions, BurnReport, Disc, DiscState
from bdstyler.burn.scsi import TransportError
from bdstyler.burn.simulator import SimulatedDrive
from bdstyler.gui import burn_dialog
from bdstyler.gui.burn_dialog import BurnDialog, Look, Sight, look_at


# --------------------------------------------------------------------------- #
class TestTheLook:
    def test_the_drives_and_the_disc_of_the_first_one(self, burning: SimpleNamespace) -> None:
        backend = burning.Machine(burning.blank(), SimulatedDrive(loaded=False)).backend()
        sight = look_at(backend, None, list_drives=True)
        assert sight.drives == (burning.Machine.drive(0), burning.Machine.drive(1))
        assert sight.drive == burning.Machine.drive(0) and sight.problem == ""
        assert sight.disc is not None and sight.disc.state is DiscState.BLANK

    def test_the_disc_of_the_drive_that_is_asked(self, burning: SimpleNamespace) -> None:
        backend = burning.Machine(burning.blank(), SimulatedDrive(loaded=False)).backend()
        sight = look_at(backend, burning.Machine.drive(1), list_drives=False)
        assert sight.drives is None and sight.drive == burning.Machine.drive(1)
        assert sight.disc == Disc(DiscState.NO_DISC)

    def test_a_drive_that_has_gone_leaves_the_first_one(self, burning: SimpleNamespace) -> None:
        backend = burning.Machine(burning.blank()).backend()
        sight = look_at(backend, burning.Machine.drive(3), list_drives=True)
        assert sight.drive == burning.Machine.drive(0) and sight.disc is not None

    def test_a_machine_without_a_drive(self, burning: SimpleNamespace) -> None:
        assert look_at(burning.Machine().backend(), None, list_drives=True) == Sight((), None, None)

    def test_a_drive_that_cannot_be_asked_says_why(self, burning: SimpleNamespace) -> None:
        machine = burning.Machine(burning.blank())
        machine.refused[0] = TransportError("refusé", denied=True)
        sight = look_at(machine.backend(), None, list_drives=True)
        assert sight.disc is None and sight.drive == burning.Machine.drive(0)
        assert sight.problem.startswith("Le système refuse l'accès au graveur « S: — BDSTYLER")

    def test_a_defect_is_an_answer_too(self, burning: SimpleNamespace) -> None:
        sight = look_at(burning.Broken(looks=False), None, list_drives=True)
        assert sight.disc is None
        assert sight.problem == (
            "Erreur interne en interrogeant le graveur (détails dans le journal)."
        )

    def test_it_is_made_in_a_thread_of_its_own(self, burning: SimpleNamespace) -> None:
        look = Look(burning.Machine(burning.blank()).backend(), None, list_drives=True)
        look.join(10.0)
        assert look.sight is not None and look.sight.drive == burning.Machine.drive(0)


@pytest.mark.skipif(sys.platform == "win32", reason="no < in a file name on Windows")
def test_the_tooltips_of_the_buttons_show_a_path_as_written(
    make_burn_dialog: Callable[..., BurnDialog], tmp_path: Path
) -> None:
    image = tmp_path / "<b>Film.iso"
    image.write_bytes(b"")  # no image: the buttons say why, with its path
    dialog = make_burn_dialog(path=image)
    assert dialog.image_label.textFormat() == Qt.TextFormat.PlainText
    assert dialog.folder_note.textFormat() == Qt.TextFormat.PlainText
    for button in (dialog.burn_button, dialog.verify_button):
        document = QTextDocument()
        document.setHtml(button.toolTip())
        assert str(image) in document.toPlainText()


def test_the_name_of_a_disc_is_shown_as_written(
    make_burn_dialog: Callable[..., BurnDialog], monkeypatch: pytest.MonkeyPatch
) -> None:
    dialog = make_burn_dialog()
    disc = Disc(DiscState.OVERWRITABLE, "BD-RE", 10**10, rewritable=True, label="<i>Backup</i>")
    dialog._show_disc(disc, "")
    for label in (dialog.disc_label, dialog.step_label, dialog.result_label):
        assert label.textFormat() == Qt.TextFormat.PlainText
    asked: list[str] = []
    monkeypatch.setattr(burn_dialog.QMessageBox, "warning", lambda *args: asked.append(args[2]))
    dialog._confirm_overwrite_box(disc)
    document = QTextDocument()
    document.setHtml(asked[0])
    assert "« <i>Backup</i> »" in document.toPlainText()


# --------------------------------------------------------------------------- #
class TestTheDrive:
    def test_the_drive_and_its_blank_disc_are_shown(
        self, make_burn_dialog: Callable[..., BurnDialog], image: Path, burning: SimpleNamespace
    ) -> None:
        dialog = make_burn_dialog()
        assert dialog.windowTitle() == "Graver le disque — film.iso"
        assert dialog.image_label.text() == "Image : film.iso (1 Mo)"
        assert dialog.image_label.toolTip() == str(image)
        assert burning.items(dialog.drive_combo) == ["S: — BDSTYLER SIMULATED 0"]
        assert dialog.drive() == burning.Machine.drive(0)
        assert dialog.disc_label.text() == burning.BLANK
        disc = dialog.disc()
        assert disc is not None and disc.ready
        assert burning.items(dialog.speed_combo) == ["Automatique (2×)", "6×", "4×", "2×"]
        assert dialog.speed_combo.currentIndex() == 0
        assert dialog.verify_check.isChecked() and dialog.eject_check.isChecked()
        assert dialog.options() == BurnOptions(speed=None, verify=True, eject=True)
        assert dialog.burn_button.isEnabled() and dialog.burn_button.text() == "Graver"
        assert dialog.obstacle() == "" and dialog.burn_button.toolTip() == ""
        assert not dialog.progress_box.isVisible() and not dialog.result_label.isVisible()
        assert not dialog.cancel_button.isVisible() and dialog.close_button.isEnabled()
        assert not dialog.is_running() and not dialog.is_looking()

    def test_nothing_is_looked_at_before_the_dialog_is_shown(
        self, qapp: QApplication, image: Path, burning: SimpleNamespace
    ) -> None:
        drive = burning.blank()
        dialog = BurnDialog(image, backend=burning.Machine(drive).backend())
        try:
            qapp.processEvents()
            assert drive.commands == [] and not dialog.is_looking()
            assert dialog.disc_label.text() == "Recherche des graveurs…"
            assert not dialog.burn_button.isEnabled()
            assert dialog.obstacle() == "Aucun graveur n'a été trouvé."
            assert not dialog.start()
        finally:
            shiboken6.delete(dialog)

    def test_a_machine_without_a_drive_then_with_one(
        self, make_burn_dialog: Callable[..., BurnDialog], burning: SimpleNamespace
    ) -> None:
        machine = burning.Machine()
        dialog = make_burn_dialog(machine)
        assert dialog.drive() is None and burning.items(dialog.drive_combo) == []
        assert dialog.drive_combo.placeholderText() == "Aucun graveur"
        assert dialog.disc_label.text() == (
            "Aucun graveur n'a été trouvé. Branchez-en un, puis cliquez sur « Actualiser »."
        )
        assert not dialog.burn_button.isEnabled()
        assert dialog.burn_button.toolTip() == "Aucun graveur n'a été trouvé."
        assert burning.items(dialog.speed_combo) == ["Automatique"]
        machine.drives.append(burning.blank())  # a burner is plugged in
        dialog.refresh_button.click()
        assert dialog.disc_label.text() == "Recherche des graveurs…"
        assert dialog.drive_combo.placeholderText() == ""
        assert dialog.wait()
        assert burning.items(dialog.drive_combo) == ["S: — BDSTYLER SIMULATED 0"]
        assert dialog.drive_combo.currentIndex() == 0
        assert dialog.disc_label.text() == burning.BLANK and dialog.burn_button.isEnabled()

    def test_a_disc_that_is_put_in_is_seen_by_itself(
        self,
        make_burn_dialog: Callable[..., BurnDialog],
        monkeypatch: pytest.MonkeyPatch,
        burning: SimpleNamespace,
        pump: Callable[..., None],
    ) -> None:
        monkeypatch.setattr(burn_dialog, "_LOOK_EVERY_MS", 20)
        drive = SimulatedDrive(loaded=False, settle_polls=0)
        dialog = make_burn_dialog(drive)
        assert dialog.disc_label.text() == "Aucun disque dans le graveur."
        assert dialog.disc_label.property("tone") == "error"  # what keeps from burning
        assert not dialog.burn_button.isEnabled()
        assert dialog.burn_button.toolTip() == "Aucun disque dans le graveur."
        assert burning.items(dialog.speed_combo) == ["Automatique"]
        drive.loaded = True
        pump(dialog.burn_button.isEnabled, 10.0)  # without a click
        assert dialog.disc_label.text() == burning.BLANK
        assert burning.items(dialog.speed_combo) == ["Automatique (2×)", "6×", "4×", "2×"]

    def test_nothing_is_looked_at_once_the_dialog_is_closed(
        self,
        make_burn_dialog: Callable[..., BurnDialog],
        monkeypatch: pytest.MonkeyPatch,
        burning: SimpleNamespace,
    ) -> None:
        monkeypatch.setattr(burn_dialog, "_LOOK_EVERY_MS", 20)
        drive = burning.blank()
        dialog = make_burn_dialog(drive)
        dialog.reject()
        assert not dialog.isVisible() and dialog.wait()
        asked = len(drive.commands)
        deadline = time.monotonic() + 0.2
        while time.monotonic() < deadline:
            QApplication.processEvents()
            time.sleep(0.005)
        assert len(drive.commands) == asked and not dialog.is_looking()

    @pytest.mark.parametrize(
        ("drive", "said"),
        [
            (
                SimulatedDrive(profile=0x12),
                "Le disque du graveur est un DVD-RAM : BDStyler grave les BD-R, les BD-RE, les "
                "DVD±R et les DVD±RW.",
            ),
            (
                SimulatedDrive(burner=False, burns_dvd=False),
                "Ce lecteur ne grave ni les disques Blu-ray ni les DVD.",
            ),
            (
                SimulatedDrive(capacity=200),
                "L'image (1 Mo) ne tient pas sur le disque (0 Mo).",
            ),
        ],
    )
    def test_what_cannot_be_burned_says_why(
        self, make_burn_dialog: Callable[..., BurnDialog], drive: SimulatedDrive, said: str
    ) -> None:
        dialog = make_burn_dialog(drive)
        assert dialog.disc_label.text() == said
        assert not dialog.burn_button.isEnabled() and dialog.burn_button.toolTip() == said
        assert not dialog.start() and drive.image == b""

    def test_a_disc_already_burned_is_refused(
        self, make_burn_dialog: Callable[..., BurnDialog], image: Path, burning: SimpleNamespace
    ) -> None:
        drive = burning.blank()
        burning.Machine(drive).backend().burn(
            image, burning.Machine.drive(0), BurnOptions(eject=False)
        )
        dialog = make_burn_dialog(drive)
        assert dialog.disc_label.text() == (
            "Le disque du graveur est déjà gravé : il faut un disque vierge ou réinscriptible."
        )
        assert not dialog.burn_button.isEnabled()

    def test_a_drive_that_the_system_refuses_says_why(
        self, make_burn_dialog: Callable[..., BurnDialog], burning: SimpleNamespace
    ) -> None:
        machine = burning.Machine(burning.blank())
        machine.refused[0] = TransportError("occupé", in_use=True)
        dialog = make_burn_dialog(machine)
        said = dialog.disc_label.text()
        assert said.startswith("Le graveur « S: — BDSTYLER SIMULATED 0 » est utilisé par un autre")
        assert not dialog.burn_button.isEnabled() and dialog.burn_button.toolTip() == said
        del machine.refused[0]  # the other program has left the drive
        dialog.look()
        assert dialog.wait() and dialog.burn_button.isEnabled()

    def test_a_defect_while_looking_is_said(
        self, make_burn_dialog: Callable[..., BurnDialog], burning: SimpleNamespace
    ) -> None:
        dialog = make_burn_dialog(backend=burning.Broken(looks=False))
        assert dialog.disc_label.text() == (
            "Erreur interne en interrogeant le graveur (détails dans le journal)."
        )
        assert not dialog.burn_button.isEnabled()

    def test_the_disc_of_the_drive_that_is_chosen(
        self, make_burn_dialog: Callable[..., BurnDialog], burning: SimpleNamespace
    ) -> None:
        dialog = make_burn_dialog(burning.Machine(SimulatedDrive(loaded=False), burning.blank()))
        assert burning.items(dialog.drive_combo) == [
            "S: — BDSTYLER SIMULATED 0",
            "T: — BDSTYLER SIMULATED 1",
        ]
        assert dialog.disc_label.text() == "Aucun disque dans le graveur."
        dialog.drive_combo.setCurrentIndex(1)
        assert dialog.disc_label.text() == "Examen du disque…"
        assert not dialog.burn_button.isEnabled()  # not before its disc is known
        assert dialog.burn_button.toolTip() == "Le disque du graveur n'a pas encore été examiné."
        assert dialog.wait()
        assert dialog.drive() == burning.Machine.drive(1)
        assert dialog.disc_label.text() == burning.BLANK and dialog.burn_button.isEnabled()

    def test_the_drive_chosen_stays_chosen_when_the_drives_are_listed_again(
        self, make_burn_dialog: Callable[..., BurnDialog], burning: SimpleNamespace
    ) -> None:
        machine = burning.Machine(SimulatedDrive(loaded=False), burning.blank())
        dialog = make_burn_dialog(machine)
        dialog.drive_combo.setCurrentIndex(1)
        dialog.refresh_button.click()  # asked while the disc is looked at: it follows
        assert dialog.wait()
        assert (
            dialog.drive() == burning.Machine.drive(1) and dialog.disc_label.text() == burning.BLANK
        )
        machine.drives.pop()  # the second burner is unplugged
        dialog.refresh_button.click()
        assert dialog.wait()
        assert dialog.drive() == burning.Machine.drive(0)
        assert dialog.disc_label.text() == "Aucun disque dans le graveur."

    def test_an_image_that_does_not_exist(
        self, make_burn_dialog: Callable[..., BurnDialog], tmp_path: Path, burning: SimpleNamespace
    ) -> None:
        missing = tmp_path / "absente.iso"
        dialog = make_burn_dialog(path=missing)
        assert dialog.disc_label.text() == burning.BLANK
        assert not dialog.burn_button.isEnabled()
        assert dialog.burn_button.toolTip() == f"L'image « {missing} » est introuvable."


# --------------------------------------------------------------------------- #
class TestTheOptions:
    def test_the_burn_follows_them(
        self, make_burn_dialog: Callable[..., BurnDialog], image: Path, burning: SimpleNamespace
    ) -> None:
        drive = burning.blank()
        dialog = make_burn_dialog(drive)
        dialog.speed_combo.setCurrentIndex(3)
        dialog.verify_check.setChecked(False)
        dialog.eject_check.setChecked(False)
        assert dialog.options() == BurnOptions(speed=8992, verify=False, eject=False)
        dialog.burn_button.click()
        assert dialog.wait()
        assert drive.image == burning.on_disc(image) and drive.finalized and not drive.ejected
        assert drive.speeds_asked[0] == 8992
        assert not any(command[0] == 0x28 for command in drive.commands)  # nothing read again
        assert dialog.result_label.text().startswith("✓  Disque gravé (non vérifié).")
        assert "Le disque a été éjecté." not in dialog.result_label.text()
        assert "Vitesse : 2× — vérification : non — éjection : non" in (
            dialog.log_view.toPlainText()
        )

    def test_by_itself_the_speed_does_not_exceed_2x(
        self, make_burn_dialog: Callable[..., BurnDialog], burning: SimpleNamespace
    ) -> None:
        drive = burning.blank()
        dialog = make_burn_dialog(drive)
        dialog.burn_button.click()
        assert dialog.wait()
        assert drive.speeds_asked[0] == 8992
        assert "Vitesse : Automatique (2×) — vérification : oui — éjection : oui" in (
            dialog.log_view.toPlainText()
        )

    def test_the_speed_chosen_is_kept_for_the_next_disc(
        self, make_burn_dialog: Callable[..., BurnDialog], burning: SimpleNamespace
    ) -> None:
        machine = burning.Machine(burning.blank())
        dialog = make_burn_dialog(machine)
        dialog.speed_combo.setCurrentIndex(3)
        dialog.look()
        assert dialog.wait()
        assert dialog.speed_combo.currentText() == "2×"  # the same disc, looked at again
        machine.drives[0].loaded = False  # the disc is taken out…
        dialog.look()
        assert dialog.wait()
        assert burning.items(dialog.speed_combo) == ["Automatique"]
        machine.drives[0] = burning.blank()  # …and another one put in
        dialog.look()
        assert dialog.wait()
        assert dialog.speed_combo.currentText() == "2×"
        assert dialog.options().speed == 8992
        dialog.speed_combo.setCurrentIndex(0)  # back to the automatic speed
        machine.drives[0] = burning.blank(speeds=())  # a drive that announces no speed
        dialog.look()
        assert dialog.wait()
        assert (
            burning.items(dialog.speed_combo) == ["Automatique"] and dialog.options().speed is None
        )


# --------------------------------------------------------------------------- #
class TestTheBurn:
    def test_return_typed_in_a_field_does_not_start_it(
        self, make_burn_dialog: Callable[..., BurnDialog], burning: SimpleNamespace
    ) -> None:
        drive = burning.blank()
        dialog = make_burn_dialog(drive)
        for widget in (
            dialog.copies_spin,
            dialog.drive_combo,
            dialog.speed_combo,
            dialog.verify_check,
            dialog.eject_check,
            dialog,
        ):
            widget.setFocus()
            for key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                QTest.keyClick(widget, key)
                assert not dialog.is_running()
        assert not burning.writes(drive)
        dialog.burn_button.setFocus()
        QTest.keyClick(dialog.burn_button, Qt.Key.Key_Return)  # the button that was asked for
        assert dialog.is_running()
        assert dialog.wait()
        assert drive.finalized

    def test_no_key_stops_a_burn_that_has_just_started(
        self, make_burn_dialog: Callable[..., BurnDialog], burning: SimpleNamespace
    ) -> None:
        drive = burning.blank(seconds_per_megabyte=2.0)
        dialog = make_burn_dialog(drive)
        dialog.burn_button.setFocus()
        QTest.keyClick(dialog.burn_button, Qt.Key.Key_Return)
        assert dialog.is_running()
        for key in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            QTest.keyClick(dialog.focusWidget(), key)
        assert dialog.cancel_button.isEnabled()  # no stop was asked
        assert dialog.wait() and drive.finalized

    def test_a_disc_is_burned_checked_and_ejected(
        self,
        make_burn_dialog: Callable[..., BurnDialog],
        image: Path,
        burning: SimpleNamespace,
        pump: Callable[..., None],
    ) -> None:
        drive = burning.blank(seconds_per_megabyte=1.0)
        dialog = make_burn_dialog(drive)
        burned: list[BurnReport] = []
        dialog.burned.connect(burned.append)
        dialog.burn_button.click()
        # while it burns: nothing can be changed, and only stopping is offered
        assert dialog.is_running() and not dialog.is_looking()
        assert dialog.progress_box.isVisible() and not dialog.burn_button.isVisible()
        assert dialog.cancel_button.isVisible() and dialog.cancel_button.isEnabled()
        assert dialog._settings_area.property("locked") is True  # shown, readable
        assert dialog.safety_label.isVisible()  # leave the burner plugged in
        for widget in (
            dialog.drive_combo,
            dialog.refresh_button,
            dialog.speed_combo,
            dialog.verify_check,
            dialog.eject_check,
            dialog.system_button,
            dialog.close_button,
        ):
            assert not widget.isEnabled()
        assert not dialog.start() and not dialog.use_system_tool()
        pump(lambda: dialog.step_label.text().startswith("Gravure :"), 10.0)
        assert dialog.windowTitle().endswith(" % — Gravure de film.iso")
        assert dialog.time_label.text().startswith("Écoulé : ")
        assert dialog.wait()

        assert drive.image == burning.on_disc(image) and drive.finalized and drive.ejected
        assert not drive.claimed and not drive.locked  # the drive is given back
        report = dialog.report
        assert report is not None and burned == [report]
        assert report.verified is True and report.closed and report.ejected
        assert report.size == image.stat().st_size
        assert dialog.result_label.isVisible()
        lines = dialog.result_label.text().splitlines()
        assert lines[0] == "✓  Disque gravé et vérifié : il est identique à l'image."
        assert lines[1].startswith("Durée : 0 min 0") and lines[2] == "Le disque a été éjecté."
        QApplication.processEvents()
        assert dialog._settings_area.property("locked") is False
        assert not dialog.safety_label.isVisible()
        assert dialog.disc_label.text() == "Examen du disque…"  # until the next look
        assert dialog.result_label.y() < dialog.progress_box.y()  # the verdict comes first
        assert dialog.step_label.text() == "Terminé."
        assert dialog.progress_bar.value() == dialog.progress_bar.maximum()
        assert dialog.progress_bar.format() == "100,0 %"
        assert dialog.windowTitle() == "Graver le disque — film.iso"
        log = dialog.log_view.toPlainText()
        for said in (
            f"Gravure lancée : {image} sur S: — BDSTYLER SIMULATED 0",
            f"Disque : {burning.BLANK}",
            "Préparation du graveur…",
            "Gravure : ",
            "Fermeture du disque…",
            "Vérification",
            "Disque gravé et vérifié : il est identique à l'image.",
        ):
            assert said in log, said
        # another disc can be burned from the same dialog, once it is in the drive
        assert not dialog.is_running() and dialog.close_button.isEnabled()
        assert dialog.burn_button.isVisible() and not dialog.burn_button.isEnabled()
        assert dialog.burn_button.text() == "Graver un autre disque"

    def test_the_dialog_makes_room_for_what_appears(
        self,
        make_burn_dialog: Callable[..., BurnDialog],
        burning: SimpleNamespace,
        pump: Callable[..., None],
    ) -> None:
        # the progress box, then the result, appear in a dialog that was shown without them
        dialog = make_burn_dialog(burning.blank(seconds_per_megabyte=1.0))
        box, result, buttons = dialog.progress_box, dialog.result_label, dialog.close_button

        def held() -> bool:
            # each has the room that it needs at its width, above the row of the buttons
            QApplication.processEvents()
            needs = [(box, box.layout().totalMinimumHeightForWidth(box.width()))]
            if result.isVisible():
                needs.append((result, result.heightForWidth(result.width())))
            row = buttons.mapTo(dialog, QPoint(0, 0)).y()  # the row is in the footer
            return all(
                widget.height() >= least
                and widget.mapTo(dialog, QPoint(0, 0)).y() + widget.height() <= row
                for widget, least in needs
            )

        def shrunk() -> bool:
            dialog.resize(dialog.width(), dialog.minimumHeight())  # as small as a hand makes it
            return held()

        compact = dialog.height()
        dialog.burn_button.click()
        assert held() and dialog.height() > compact
        assert dialog.log_view.height() > dialog.log_view.minimumHeight()  # and a log to read
        assert shrunk()
        pump(lambda: dialog.step_label.text().startswith("Gravure :"), 10.0)
        assert held()
        assert dialog.wait()
        assert result.isVisible() and held() and shrunk()

    def test_another_disc_is_burned_from_the_same_dialog(
        self, make_burn_dialog: Callable[..., BurnDialog], image: Path, burning: SimpleNamespace
    ) -> None:
        machine = burning.Machine(burning.blank())
        dialog = make_burn_dialog(machine)
        burned: list[BurnReport] = []
        dialog.burned.connect(burned.append)
        assert dialog.start() and dialog.wait()
        first = machine.drives[0]
        dialog.look()
        assert dialog.wait()
        assert dialog.disc_label.text() == "Aucun disque dans le graveur."  # it was ejected
        assert dialog.disc_label.property("tone") is None  # nothing went wrong: not an error
        machine.drives[0] = second = burning.blank()
        dialog.look()
        assert dialog.wait()
        assert dialog.burn_button.isEnabled()
        dialog.burn_button.click()
        assert not dialog.result_label.isVisible()  # what was said of the first disc has gone
        assert dialog.wait()
        assert first.image == second.image == burning.on_disc(image)
        assert len(burned) == 2 and dialog.report is burned[1]

    def test_a_disc_that_reads_back_differently_is_a_failure(
        self, make_burn_dialog: Callable[..., BurnDialog], burning: SimpleNamespace
    ) -> None:
        drive = burning.blank(corrupt_sector=10)
        dialog = make_burn_dialog(drive)
        burned: list[BurnReport] = []
        dialog.burned.connect(burned.append)
        dialog.burn_button.click()
        assert dialog.wait()
        assert dialog.result_label.text() == (
            "✗  Le disque gravé diffère de l'image au secteur 10 : il ne faut pas s'y fier."
        )
        assert dialog.step_label.text() == "Échec."
        assert dialog.report is None and burned == []
        assert dialog.burn_button.text() == "Graver"  # no disc was burned here
        assert not dialog.is_running() and dialog.close_button.isEnabled()
        assert not drive.claimed and not drive.locked

    def test_a_drive_held_by_another_program_is_left_alone(
        self, make_burn_dialog: Callable[..., BurnDialog], burning: SimpleNamespace
    ) -> None:
        drive = burning.blank(in_use=True)
        dialog = make_burn_dialog(drive)
        assert dialog.burn_button.isEnabled()  # looking at the disc claims nothing
        dialog.burn_button.click()
        assert dialog.wait()
        said = dialog.result_label.text()
        assert said.startswith("✗  Le graveur « S: — BDSTYLER SIMULATED 0 » est utilisé par")
        assert drive.image == b"" and not drive.finalized
        drive.in_use = False
        dialog.look()
        assert dialog.wait() and dialog.burn_button.isEnabled()  # the disc is still blank

    def test_a_stop_while_writing_loses_the_disc_and_says_so(
        self,
        make_burn_dialog: Callable[..., BurnDialog],
        image: Path,
        burning: SimpleNamespace,
        pump: Callable[..., None],
    ) -> None:
        drive = burning.blank(seconds_per_megabyte=2.0)
        dialog = make_burn_dialog(drive)
        dialog.burn_button.click()
        pump(lambda: dialog.step_label.text().startswith("Gravure :"), 10.0)
        dialog.cancel_button.click()
        assert not dialog.cancel_button.isEnabled()  # asked once
        assert dialog.step_label.text() == (
            "Arrêt en cours… (le graveur termine ce qu'il a commencé)"
        )
        assert dialog.is_running()  # until the drive is left in order
        assert dialog.wait()
        assert dialog.result_label.text() == (
            "■  Gravure interrompue : le disque est incomplet et ne peut plus servir."
        )
        assert dialog.step_label.text() == "Arrêté."
        assert 0 < len(drive.image) < len(burning.on_disc(image))
        assert not drive.claimed and not drive.locked and dialog.report is None
        assert "Arrêt demandé." in dialog.log_view.toPlainText()

    def test_closing_while_it_burns_asks_before_stopping(
        self,
        make_burn_dialog: Callable[..., BurnDialog],
        burning: SimpleNamespace,
        pump: Callable[..., None],
    ) -> None:
        drive = burning.blank(seconds_per_megabyte=2.0)
        dialog = make_burn_dialog(drive)
        answers = [False, False, True]
        asked: list[bool] = []

        def confirm() -> bool:
            asked.append(answers[len(asked)])
            return asked[-1]

        dialog.confirm_cancel = confirm
        dialog.burn_button.click()
        pump(lambda: dialog.step_label.text().startswith("Gravure :"), 10.0)
        dialog.reject()  # Esc: "no", the burn goes on
        assert asked == [False] and dialog.is_running() and dialog.isVisible()
        assert dialog.cancel_button.isEnabled()
        dialog.close()  # the close button of the window: the same question
        assert asked == [False, False] and dialog.is_running() and dialog.isVisible()
        dialog.reject()  # "yes": the stop is asked, the dialog waits for the drive
        assert asked == [False, False, True] and dialog.isVisible()
        assert not dialog.cancel_button.isEnabled()
        dialog.reject()  # the stop is on its way: nothing more to ask
        assert len(asked) == 3
        assert dialog.wait()
        assert dialog.result_label.text().startswith("■  Gravure interrompue")
        assert dialog.isVisible()  # what happened stays readable
        dialog.reject()
        assert not dialog.isVisible()

    def test_a_defect_in_the_burn_is_reported_not_frozen(
        self, make_burn_dialog: Callable[..., BurnDialog], burning: SimpleNamespace
    ) -> None:
        dialog = make_burn_dialog(backend=burning.Broken())
        assert dialog.burn_button.isEnabled()
        dialog.burn_button.click()
        assert dialog.wait()
        assert dialog.result_label.text() == (
            "✗  Erreur interne pendant la gravure (détails dans le journal). Si l'écriture "
            "avait commencé, le disque est perdu."
        )
        assert "RuntimeError: défaut simulé de la gravure" in dialog.log_view.toPlainText()
        assert not dialog.is_running() and dialog.close_button.isEnabled()


# --------------------------------------------------------------------------- #
USED = "BD-RE contenant des données, 24,2 Go : la gravure les effacera"


class TestARewritableDisc:
    """A BD-RE: burned as it is when it holds nothing, erased once the user agreed."""

    def test_one_that_holds_nothing_is_burned_without_a_question(
        self, make_burn_dialog: Callable[..., BurnDialog], image: Path, burning: SimpleNamespace
    ) -> None:
        drive = burning.rewritable(formatted=False)
        dialog = make_burn_dialog(drive)
        assert dialog.disc_label.text() == (
            "BD-RE vierge, 24,2 Go, formaté avant la gravure (BDSTYL-SIM-000)"
        )
        assert dialog.burn_button.isEnabled()
        dialog.burn_button.click()  # the fixture fails the test if a question is asked
        assert dialog.wait()
        assert dialog.result_label.text().startswith("✓  Disque gravé et vérifié")
        assert drive.image[: len(burning.on_disc(image))] == burning.on_disc(image)
        assert len(drive.formats_asked) == 1

    def test_one_that_holds_data_is_erased_only_once_agreed(
        self, make_burn_dialog: Callable[..., BurnDialog], image: Path, burning: SimpleNamespace
    ) -> None:
        drive = burning.used()
        asked: list[Disc] = []
        answers = [False, True]

        def confirm(disc: Disc) -> bool:
            asked.append(disc)
            return answers[len(asked) - 1]

        dialog = make_burn_dialog(drive, confirm_overwrite=confirm)
        assert dialog.disc_label.text() == USED
        assert dialog.disc_label.property("tone") == "warning"
        assert dialog.burn_button.isEnabled()
        assert not dialog.start()  # "no"
        assert [disc.state for disc in asked] == [DiscState.OVERWRITABLE]
        assert not dialog.is_running() and not dialog.progress_box.isVisible()
        assert bytes(drive.image[:2048]) == b"\x5a" * 2048  # untouched
        dialog.look()  # the looks go on
        assert dialog.wait() and dialog.disc_label.text() == USED
        dialog.burn_button.click()  # "yes"
        assert dialog.wait()
        assert len(asked) == 2
        assert dialog.result_label.text().startswith("✓  Disque gravé et vérifié")
        assert drive.image[: len(burning.on_disc(image))] == burning.on_disc(image)

    def test_after_a_burn_the_disc_just_burned_is_not_a_warning(
        self, make_burn_dialog: Callable[..., BurnDialog], burning: SimpleNamespace
    ) -> None:
        asked: list[Disc] = []

        def confirm(disc: Disc) -> bool:
            asked.append(disc)
            return False

        drive = burning.rewritable()
        dialog = make_burn_dialog(drive, confirm_overwrite=confirm)
        dialog.eject_check.setChecked(False)
        assert dialog.start() and dialog.wait()
        dialog.look()
        assert dialog.wait()
        assert dialog.disc_label.text() == USED  # the image of the test is no file system
        assert dialog.disc_label.property("tone") is None
        assert dialog.burn_button.text() == "Graver un autre disque"
        assert asked == []
        assert not dialog.start() and len(asked) == 1  # burning it again asks first

    def test_the_question_names_what_would_be_erased(
        self, make_burn_dialog: Callable[..., BurnDialog], monkeypatch: pytest.MonkeyPatch
    ) -> None:
        dialog = make_burn_dialog()
        asked: list[tuple[str, str]] = []
        answers = [QMessageBox.StandardButton.No, QMessageBox.StandardButton.Yes]

        def warning(
            parent: QWidget,
            title: str,
            text: str,
            buttons: QMessageBox.StandardButton,
            default: QMessageBox.StandardButton,
        ) -> QMessageBox.StandardButton:
            assert parent is dialog and default == QMessageBox.StandardButton.No
            asked.append((title, text))
            return answers[len(asked) - 1]

        monkeypatch.setattr(burn_dialog.QMessageBox, "warning", warning)
        disc = Disc(DiscState.OVERWRITABLE, "BD-RE", 10**10, rewritable=True, label="VACANCES")
        assert not dialog._confirm_overwrite_box(disc)
        assert dialog._confirm_overwrite_box(replace(disc, label=""))
        assert asked == [
            (
                "Effacer le disque ?",
                "Le BD-RE du graveur contient « VACANCES ». La gravure l'effacera "
                "définitivement. Continuer ?",
            ),
            (
                "Effacer le disque ?",
                "Le BD-RE du graveur contient des données. La gravure les effacera "
                "définitivement. Continuer ?",
            ),
        ]

    def test_a_stop_while_writing_leaves_a_disc_to_burn_again(
        self,
        make_burn_dialog: Callable[..., BurnDialog],
        monkeypatch: pytest.MonkeyPatch,
        burning: SimpleNamespace,
        pump: Callable[..., None],
    ) -> None:
        drive = burning.rewritable(seconds_per_megabyte=2.0)
        dialog = make_burn_dialog(drive)
        questions: list[str] = []

        def question(*args: object) -> QMessageBox.StandardButton:
            questions.append(str(args[2]))
            return QMessageBox.StandardButton.Yes

        monkeypatch.setattr(burn_dialog.QMessageBox, "question", question)
        dialog.confirm_cancel = dialog._confirm_cancel_box
        dialog.burn_button.click()
        pump(lambda: dialog.step_label.text().startswith("Gravure :"), 10.0)
        dialog.reject()
        assert dialog.wait()
        assert questions == ["Arrêter la gravure ? Le disque devra être gravé à nouveau."]
        assert dialog.result_label.text() == (
            "■  Gravure interrompue : le disque est incomplet ; il peut être gravé à nouveau."
        )

    def test_a_defect_in_its_burn_does_not_call_it_lost(
        self, make_burn_dialog: Callable[..., BurnDialog], burning: SimpleNamespace
    ) -> None:
        dialog = make_burn_dialog(backend=burning.Broken(rewritable=True))
        dialog.burn_button.click()
        assert dialog.wait()
        assert dialog.result_label.text() == (
            "✗  Erreur interne pendant la gravure (détails dans le journal). Si l'écriture "
            "avait commencé, le disque est à graver à nouveau."
        )


def folder_of_version(root: Path, version: str) -> Path:
    """A disc folder whose index is of ``version`` ("0100": AVCHD, "0200": Blu-ray)."""
    bdmv = root / "disc" / "BDMV"
    (bdmv / "STREAM").mkdir(parents=True)
    (bdmv / "index.bdmv").write_bytes(b"INDX" + version.encode("ascii") + bytes(1000))
    (bdmv / "STREAM" / "00000.m2ts").write_bytes(b"G" * 6144 * 8)
    return root / "disc"


# --------------------------------------------------------------------------- #
class TestADvd:
    """A DVD: its own speeds, and a DVD-RW that holds data is erased only once the user agreed."""

    def test_a_blank_dvd_plus_r_is_burned(
        self, make_burn_dialog: Callable[..., BurnDialog], image: Path, burning: SimpleNamespace
    ) -> None:
        drive = SimulatedDrive(profile=0x1B)
        dialog = make_burn_dialog(drive)
        assert dialog.disc_label.text() == "DVD+R vierge, 4,7 Go (BDSTYL-SIM-000)"
        assert burning.items(dialog.speed_combo) == ["Automatique (4×)", "8×", "4×", "2,4×"]
        dialog.burn_button.click()
        assert dialog.wait()
        assert dialog.result_label.text().startswith("✓  Disque gravé et vérifié")
        assert drive.finalized and drive.speeds_asked == [5540]

    def test_a_dvd_rw_that_holds_data_is_asked_about_first(
        self, make_burn_dialog: Callable[..., BurnDialog], image: Path, burning: SimpleNamespace
    ) -> None:
        drive = SimulatedDrive(profile=0x13, data=bytearray(b"\x5a" * 2048 * 32))
        asked: list[Disc] = []

        def confirm(disc: Disc) -> bool:
            asked.append(disc)
            return True

        dialog = make_burn_dialog(drive, confirm_overwrite=confirm)
        dialog.burn_button.click()
        assert dialog.wait()
        assert [disc.kind for disc in asked] == ["DVD-RW"]
        assert dialog.result_label.text().startswith("✓  Disque gravé et vérifié")
        assert drive.blankings == 1

    @pytest.mark.parametrize("answer", [True, False], ids=["agreed", "refused"])
    def test_a_blu_ray_image_on_a_dvd_is_asked_about_first(
        self, make_burn_dialog: Callable[..., BurnDialog], tmp_path: Path, answer: bool
    ) -> None:
        drive = SimulatedDrive(profile=0x1B)
        asked: list[str] = []

        def confirm(warning: str) -> bool:
            asked.append(warning)
            return answer

        dialog = make_burn_dialog(
            drive, path=folder_of_version(tmp_path, "0200"), confirm_mismatch=confirm
        )
        dialog.burn_button.click()
        assert dialog.wait()
        assert len(asked) == 1 and "DVD+R" in asked[0] and "AVCHD" in asked[0]
        assert bool(drive.image) is answer

    def test_an_avchd_image_on_a_blu_ray_disc_is_asked_about_first(
        self, make_burn_dialog: Callable[..., BurnDialog], tmp_path: Path
    ) -> None:
        asked: list[str] = []

        def confirm(warning: str) -> bool:
            asked.append(warning)
            return False

        dialog = make_burn_dialog(
            path=folder_of_version(tmp_path, "0100"), confirm_mismatch=confirm
        )
        dialog.burn_button.click()
        assert dialog.wait()
        assert len(asked) == 1 and "BD-R" in asked[0] and "BD-25" in asked[0]

    def test_the_question_of_a_burn_that_starts_by_itself_is_signalled_to_the_system(
        self,
        make_burn_dialog: Callable[..., BurnDialog],
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        events: list[str] = []
        monkeypatch.setattr(QApplication, "alert", lambda widget, msecs: events.append("alert"))

        def confirm(warning: str) -> bool:
            events.append("question")  # asked of someone who may have left the window
            return False

        dialog = make_burn_dialog(
            SimulatedDrive(profile=0x1B),
            path=folder_of_version(tmp_path, "0200"),
            auto_start=True,
            confirm_mismatch=confirm,
        )
        assert dialog.wait()
        assert events[:2] == ["alert", "question"]

    def test_an_avchd_image_is_burned_without_a_question(
        self, make_burn_dialog: Callable[..., BurnDialog], tmp_path: Path
    ) -> None:
        drive = SimulatedDrive(profile=0x1B)
        dialog = make_burn_dialog(drive, path=folder_of_version(tmp_path, "0100"))
        dialog.burn_button.click()
        assert dialog.wait()
        assert drive.finalized


# --------------------------------------------------------------------------- #
class TestAskedBeforeTheCompilation:
    def test_a_blank_disc_is_burned_at_once(
        self, make_burn_dialog: Callable[..., BurnDialog], image: Path, burning: SimpleNamespace
    ) -> None:
        drive = burning.blank()
        dialog = make_burn_dialog(drive, auto_start=True)  # shown, and waited for
        assert drive.image == burning.on_disc(image) and drive.finalized
        assert dialog.report is not None and dialog.isVisible()
        assert dialog.result_label.text().startswith("✓  Disque gravé et vérifié")

    def test_nothing_starts_without_a_disc_to_burn(
        self, make_burn_dialog: Callable[..., BurnDialog]
    ) -> None:
        drive = SimulatedDrive(loaded=False, settle_polls=0)
        dialog = make_burn_dialog(drive, auto_start=True)
        assert not dialog.is_running() and dialog.report is None
        drive.loaded = True  # a disc put in later is burned when the user says so
        dialog.look()
        assert dialog.wait()
        assert dialog.burn_button.isEnabled() and drive.image == b""

    def test_a_disc_that_would_be_erased_is_asked_for_first(
        self, make_burn_dialog: Callable[..., BurnDialog], image: Path, burning: SimpleNamespace
    ) -> None:
        asked: list[Disc] = []

        def confirm(disc: Disc) -> bool:
            asked.append(disc)
            return False

        drive = burning.used()
        dialog = make_burn_dialog(drive, auto_start=True, confirm_overwrite=confirm)
        assert len(asked) == 1 and dialog.report is None and not dialog.is_running()
        assert dialog.burn_button.isEnabled()  # the user can still say yes
        dialog.confirm_overwrite = lambda disc: True
        dialog.burn_button.click()
        assert dialog.wait()
        assert drive.image[: len(burning.on_disc(image))] == burning.on_disc(image)

    def test_a_drive_that_examines_its_disc_is_waited_for(
        self, make_burn_dialog: Callable[..., BurnDialog], image: Path, burning: SimpleNamespace
    ) -> None:
        drive = burning.blank(loading_polls=1)
        dialog = make_burn_dialog(drive, auto_start=True)
        assert dialog.disc_label.text() == (
            "Le graveur n'est pas prêt : il examine peut-être son disque."
        )
        assert not dialog.is_running() and drive.image == b""
        dialog.look()  # what the dialog does by itself every two seconds
        assert dialog.wait()
        assert drive.image == burning.on_disc(image) and dialog.report is not None

    def test_a_machine_without_a_drive(
        self, make_burn_dialog: Callable[..., BurnDialog], burning: SimpleNamespace
    ) -> None:
        machine = burning.Machine()
        dialog = make_burn_dialog(machine, auto_start=True)
        machine.drives.append(burning.blank())
        dialog.refresh_button.click()
        assert dialog.wait()
        assert dialog.burn_button.isEnabled() and machine.drives[0].image == b""


# --------------------------------------------------------------------------- #
class TestTheToolOfTheSystem:
    def test_the_image_can_be_handed_to_it_instead(
        self, make_burn_dialog: Callable[..., BurnDialog], image: Path, burning: SimpleNamespace
    ) -> None:
        drive = SimulatedDrive(profile=0x1A)  # a DVD+RW: not for BDStyler
        dialog = make_burn_dialog(drive)
        handed: list[Path] = []
        dialog.system_burner.find = lambda: burning.BURN_TOOL
        dialog.system_burner.start = lambda tool, path: handed.append(path)
        assert dialog.system_button.isEnabled()
        assert dialog.system_button.text() == "Outil du système…"
        dialog.system_button.click()
        assert handed == [image]
        assert dialog.result_label.isVisible()
        assert dialog.result_label.text().startswith(burning.HANDED_OVER)
        assert dialog.isVisible() and drive.image == b""

    def test_without_such_a_tool_the_reason_is_said(
        self, make_burn_dialog: Callable[..., BurnDialog]
    ) -> None:
        dialog = make_burn_dialog()
        said: list[str] = []
        dialog.system_burner.find = lambda: None
        dialog.system_burner.report = said.append
        assert not dialog.use_system_tool()
        assert len(said) == 1 and said[0].startswith("Aucun ")
        assert not dialog.result_label.isVisible()
