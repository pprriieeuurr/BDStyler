"""The "Burn the disc" dialog checks a disc that was burned before: it is read and compared with the
image, and nothing is written.

The drives are simulated, the dialog and its worker threads are the real ones. What the checking
itself finds (sectors, errors, ejection) is the burn engine's and is tested there
(``tests/burn/test_verify.py``); here is what the dialog does with it.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from bdstyler.burn import BurnError, BurnReport
from bdstyler.burn.engine import MmcBackend
from bdstyler.core.settings import SettingsStore
from bdstyler.gui.burn_dialog import BurnDialog

Make = Callable[..., BurnDialog]
Pump = Callable[..., None]

pytestmark = pytest.mark.usefixtures("looking_by_hand")

OFFERED = "Relit le disque du graveur et le compare à l'image, sans rien écrire"
IDENTICAL = "✓  Disque vérifié : il est identique à l'image."
# A BD-RE reads as large as its whole formatted area: only the image is compared, and it is said.
BEYOND_THE_IMAGE = (
    "✓  Disque vérifié : l'image (1 Mo) se retrouve à l'identique sur le disque, "
    "qui contient 24,22 Go ; le reste n'a pas été comparé."
)
STOPPED = "■  Vérification interrompue : rien n'a été écrit, le disque n'a pas été touché."


@pytest.fixture
def burned(make_burn_dialog: Make, burning: SimpleNamespace) -> SimpleNamespace:
    """A dialog on a drive whose BD-R the dialog burned with the image, and which was put back
    afterwards: the drive shows a written disc, which can be checked. ``commands`` is cleared:
    what is sent from now on is what the check sends."""
    machine = burning.Machine(burning.blank())
    dialog = make_burn_dialog(machine)
    dialog.burn_button.click()
    assert dialog.wait()
    drive = machine.drives[0]
    drive.ejected = False
    drive.commands.clear()
    dialog.look()
    assert dialog.wait()
    return SimpleNamespace(dialog=dialog, drive=drive, machine=machine, report=dialog.report)


# --------------------------------------------------------------------------- #
class TestWhenTheCheckIsOffered:
    def test_a_written_disc_can_be_checked(self, burned: SimpleNamespace) -> None:
        dialog = burned.dialog
        assert dialog.verify_button.text() == "Vérifier un disque"
        assert dialog.verify_button.isVisible() and dialog.verify_button.isEnabled()
        assert dialog.verify_button.toolTip() == OFFERED
        assert dialog.verify_obstacle() == ""
        assert dialog.disc_label.text().startswith("Le disque du graveur est déjà gravé")

    def test_a_rewritable_disc_that_holds_the_image_can_be_checked(
        self, make_burn_dialog: Make, burning: SimpleNamespace, image: Path
    ) -> None:
        drive = burning.rewritable(data=bytearray(burning.on_disc(image)))
        dialog = make_burn_dialog(drive)
        assert dialog.disc_label.text().startswith("BD-RE contenant des données")
        assert dialog.verify_button.isEnabled() and dialog.verify_button.toolTip() == OFFERED
        assert dialog.verify() and dialog.wait()
        # Deliberately changed with the larger-disc wording: this disc holds far more than the
        # image, so "identical to the image" would claim more than was compared.
        assert dialog.result_label.text().startswith(BEYOND_THE_IMAGE)
        assert not dialog.result_label.text().startswith(IDENTICAL)
        assert not burning.writes(drive)

    def test_a_blank_disc_has_nothing_to_check(
        self, make_burn_dialog: Make, burning: SimpleNamespace
    ) -> None:
        dialog = make_burn_dialog(burning.blank())
        reason = "Le disque du graveur est vierge : il n'y a rien à vérifier."
        assert dialog.verify_button.isVisible() and not dialog.verify_button.isEnabled()
        assert dialog.verify_button.toolTip() == reason
        assert not dialog.verify() and not dialog.is_running()
        assert dialog.burn_button.isEnabled()  # a blank disc is for burning

    def test_a_drive_without_a_disc_has_nothing_to_check(
        self, make_burn_dialog: Make, burning: SimpleNamespace
    ) -> None:
        drive = burning.blank()
        drive.ejected = True
        dialog = make_burn_dialog(drive)
        assert not dialog.verify_button.isEnabled()
        assert dialog.verify_button.toolTip() == "Aucun disque dans le graveur."
        assert not dialog.verify()

    def test_a_machine_without_a_burner_has_nothing_to_check(
        self, make_burn_dialog: Make, burning: SimpleNamespace
    ) -> None:
        dialog = make_burn_dialog(burning.Machine())
        assert not dialog.verify_button.isEnabled()
        assert dialog.verify_button.toolTip() == "Aucun graveur n'a été trouvé."
        assert not dialog.verify() and not dialog.is_running()

    def test_a_disc_that_is_not_burned_is_not_checked_either(
        self, make_burn_dialog: Make, burning: SimpleNamespace
    ) -> None:
        dialog = make_burn_dialog(burning.blank(profile=0x09))  # a CD-R
        assert not dialog.verify_button.isEnabled()
        assert dialog.verify_button.toolTip() == dialog.disc().describe()

    def test_a_blank_dvd_holds_nothing_to_check(
        self, make_burn_dialog: Make, burning: SimpleNamespace
    ) -> None:
        dialog = make_burn_dialog(burning.blank(profile=0x2B))  # a DVD+R DL
        assert not dialog.verify_button.isEnabled()
        assert dialog.verify_button.toolTip() == (
            "Le disque du graveur est vierge : il n'y a rien à vérifier."
        )

    def test_a_dvd_r_whose_track_is_reserved_has_nothing_to_check(
        self, make_burn_dialog: Make, burning: SimpleNamespace
    ) -> None:
        drive = burning.blank(profile=0x11)  # a DVD-R
        drive.reserved_blocks = 100  # a burn was stopped before it wrote
        dialog = make_burn_dialog(drive)
        assert not dialog.verify_button.isEnabled()
        assert dialog.verify_button.toolTip() == dialog.disc().describe()
        assert dialog.disc().describe().startswith("Une piste est réservée sur le DVD-R")

    def test_the_system_that_does_not_read_a_disc_back_does_not_offer_it(
        self, make_burn_dialog: Make, burning: SimpleNamespace
    ) -> None:
        backend = burning.Unlooked()
        dialog = make_burn_dialog(backend=backend)
        assert not dialog.verify_button.isEnabled()
        assert dialog.verify_button.toolTip().startswith("macOS ne relit pas un disque sans le")
        assert not dialog.verify() and not dialog.is_running()

    def test_a_disc_folder_is_not_checked_against_an_image_that_is_gone(
        self, make_burn_dialog: Make, burning: SimpleNamespace, disc_folder: Path
    ) -> None:
        dialog = make_burn_dialog(
            burning.rewritable(data=bytearray(b"\x5a" * 2048)), path=disc_folder
        )
        assert dialog.disc_label.text().startswith("BD-RE contenant des données")
        assert not dialog.verify_button.isEnabled()
        assert dialog.verify_button.toolTip().startswith(
            "Le disque gravé depuis un dossier se compare à l'image temporaire, effacée après"
        )
        assert not dialog.verify() and not dialog.is_running()

    def test_an_image_that_is_missing_is_not_checked_against(
        self, make_burn_dialog: Make, burning: SimpleNamespace, tmp_path: Path
    ) -> None:
        missing = tmp_path / "absent.iso"
        dialog = make_burn_dialog(burning.rewritable(data=bytearray(b"\x5a" * 2048)), path=missing)
        assert dialog.verify_button.toolTip() == f"L'image « {missing} » est introuvable."
        assert not dialog.verify_button.isEnabled() and not dialog.verify()

    def test_it_is_not_offered_while_a_disc_burns(
        self, make_burn_dialog: Make, burning: SimpleNamespace
    ) -> None:
        dialog = make_burn_dialog(burning.blank(seconds_per_megabyte=2.0))
        dialog.burn_button.click()
        assert dialog.is_running() and not dialog.verify_button.isEnabled()
        assert not dialog.verify()
        dialog.cancel_button.click()
        assert dialog.wait()


# --------------------------------------------------------------------------- #
class TestACheckThatGoesWell:
    @pytest.mark.parametrize("eject", [True, False])
    def test_the_disc_is_identical_to_its_image(
        self, burned: SimpleNamespace, burning: SimpleNamespace, eject: bool
    ) -> None:
        dialog, drive = burned.dialog, burned.drive
        dialog.eject_check.setChecked(eject)
        image_before, burns = drive.image, []
        dialog.burned.connect(burns.append)
        dialog.verify_button.click()
        assert dialog.is_running()
        assert dialog.safety_label.isHidden()  # nothing is written: it is of the burns
        assert dialog.wait()
        lines = dialog.result_label.text().splitlines()
        assert lines[0] == IDENTICAL and lines[1].startswith("Durée : ")
        assert (lines[2:] == ["Le disque a été éjecté."]) is eject and len(lines) == 2 + eject
        assert dialog.step_label.text() == "Terminé."
        assert dialog.progress_bar.format() == "100,0 %" and dialog.progress_bar.value() == 1000
        assert dialog.windowTitle() == "Graver le disque — film.iso"
        assert drive.ejected is eject
        assert not burning.writes(drive) and drive.image == image_before  # nothing was written
        assert not burns and dialog.report is burned.report  # it is no burn
        assert not dialog.is_running() and dialog.close_button.isEnabled()
        assert dialog.cancel_button.isHidden() and dialog.burn_button.isVisible()

    def test_the_log_tells_what_was_checked(self, burned: SimpleNamespace) -> None:
        dialog = burned.dialog
        assert dialog.verify() and dialog.wait()
        log = dialog.log_view.toPlainText()
        assert "Vérification lancée : " in log and "film.iso sur S: — BDSTYLER SIMULATED 0" in log
        assert "Vérification du disque…" in log or "Vérification :" in log
        assert "Disque vérifié : il est identique à l'image." in log
        assert "Gravure lancée" not in log.split("Vérification lancée")[-1]

    def test_the_check_can_be_done_again_while_the_disc_stays(
        self, burned: SimpleNamespace
    ) -> None:
        dialog = burned.dialog
        dialog.eject_check.setChecked(False)
        assert dialog.verify() and dialog.wait()
        assert not dialog.verify_button.isEnabled()  # what the drive holds is looked at again
        dialog.look()
        assert dialog.wait()
        assert dialog.verify_button.isEnabled()
        assert dialog.verify() and dialog.wait()
        assert dialog.result_label.text().startswith(IDENTICAL)

    def test_a_disc_that_was_ejected_is_not_offered_again(self, burned: SimpleNamespace) -> None:
        dialog = burned.dialog
        assert dialog.verify() and dialog.wait()  # the tray is open now
        dialog.look()
        assert dialog.wait()
        assert not dialog.verify_button.isEnabled()
        assert dialog.verify_button.toolTip() == "Aucun disque dans le graveur."

    def test_what_the_user_chose_for_the_burn_is_left_alone(
        self, make_burn_dialog: Make, burning: SimpleNamespace, image: Path, tmp_path: Path
    ) -> None:
        store = SettingsStore(tmp_path / "config" / "settings.json", environ={"PATH": ""})
        saved: list[tuple[Any, ...]] = []
        store.set_burn_choices = lambda *choices: saved.append(choices)  # type: ignore[method-assign]
        drive = burning.rewritable(data=bytearray(burning.on_disc(image)))
        dialog = make_burn_dialog(drive, settings=store)
        dialog.speed_combo.setCurrentIndex(1)
        dialog.eject_check.setChecked(False)
        assert dialog.verify() and dialog.wait()
        assert saved == [] and not drive.ejected  # only a burn is remembered
        assert dialog.options().speed == 26976


# --------------------------------------------------------------------------- #
class TestACheckThatFails:
    def test_a_sector_that_differs_is_named(
        self, burned: SimpleNamespace, burning: SimpleNamespace
    ) -> None:
        dialog, drive = burned.dialog, burned.drive
        drive.corrupt_sector = 10
        assert dialog.verify() and dialog.wait()
        assert dialog.result_label.text() == (
            "✗  Le disque gravé diffère de l'image au secteur 10 : il ne faut pas s'y fier."
        )
        assert dialog.step_label.text() == "Échec."
        assert not drive.ejected and not burning.writes(drive)
        assert not dialog.is_running() and dialog.close_button.isEnabled()

    def test_a_disc_that_is_not_the_one_of_this_image_does_not_match(
        self, make_burn_dialog: Make, burning: SimpleNamespace, image: Path
    ) -> None:
        other = bytearray(burning.on_disc(image))
        other[2048 * 7] ^= 0xFF
        dialog = make_burn_dialog(burning.rewritable(data=other))
        assert dialog.verify() and dialog.wait()
        assert "au secteur 7 : il ne faut pas s'y fier." in dialog.result_label.text()

    def test_an_error_of_the_backend_is_said_as_it_is(
        self, burned: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def refuse(*args: Any, **kwargs: Any) -> None:
            raise BurnError("Le graveur ne répond plus.")

        monkeypatch.setattr(MmcBackend, "verify", refuse)
        dialog = burned.dialog
        assert dialog.verify() and dialog.wait()
        assert dialog.result_label.text() == "✗  Le graveur ne répond plus."
        assert dialog.step_label.text() == "Échec."
        assert not dialog.is_running() and dialog.close_button.isEnabled()

    def test_a_defect_of_the_program_is_said_to_leave_the_disc_alone(
        self, burned: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def crash(*args: Any, **kwargs: Any) -> None:
            raise RuntimeError("défaut simulé de la vérification")

        monkeypatch.setattr(MmcBackend, "verify", crash)
        dialog = burned.dialog
        assert dialog.verify() and dialog.wait()
        assert dialog.result_label.text() == (
            "✗  Erreur interne pendant la vérification (détails dans le journal). Rien n'a été "
            "écrit."
        )
        assert "défaut simulé de la vérification" in dialog.log_view.toPlainText()
        assert not dialog.is_running()
        monkeypatch.undo()
        dialog.look()
        assert dialog.wait()
        assert dialog.verify() and dialog.wait()  # the dialog is usable again
        assert dialog.result_label.text().startswith("✓")


# --------------------------------------------------------------------------- #
class TestWhileTheDiscIsChecked:
    @pytest.fixture
    def checking(self, burned: SimpleNamespace, pump: Pump) -> SimpleNamespace:
        """A check on a slow drive, in progress, read once."""
        burned.drive.seconds_per_megabyte = 4.0  # three seconds for the image
        assert burned.dialog.verify()
        pump(lambda: burned.dialog.step_label.text().startswith("Vérification :"), 10.0)
        return burned

    def test_the_dialog_is_busy_and_only_the_stop_is_offered(
        self, checking: SimpleNamespace
    ) -> None:
        dialog = checking.dialog
        assert dialog.is_running() and not dialog.is_looking()
        assert dialog.progress_box.isVisible() and not dialog.burn_button.isVisible()
        assert dialog.cancel_button.isVisible() and dialog.cancel_button.isEnabled()
        assert dialog.cancel_button.text() == "Arrêter la vérification"
        for widget in (
            dialog.drive_combo,
            dialog.refresh_button,
            dialog.speed_combo,
            dialog.copies_spin,
            dialog.verify_check,
            dialog.eject_check,
            dialog.system_button,
            dialog.verify_button,
            dialog.close_button,
        ):
            assert not widget.isEnabled()
        assert dialog.windowTitle().endswith(" % — Vérification de film.iso")
        assert not dialog.verify() and not dialog.start()  # one thing at a time
        dialog.look()  # nobody talks to the drive while it is read
        assert not dialog.is_looking()
        dialog.cancel_button.click()
        assert dialog.wait()

    def test_a_stop_ends_it_and_gives_everything_back(
        self, checking: SimpleNamespace, burning: SimpleNamespace
    ) -> None:
        dialog, drive = checking.dialog, checking.drive
        dialog.cancel_button.click()
        assert not dialog.cancel_button.isEnabled()  # asked once
        assert dialog.step_label.text() == (
            "Arrêt en cours… (le graveur termine ce qu'il a commencé)"
        )
        assert dialog.is_running()  # until the drive is left in order
        assert dialog.wait()
        assert dialog.result_label.text() == STOPPED
        assert dialog.step_label.text() == "Arrêté."
        assert not burning.writes(drive) and not drive.ejected
        for widget in (
            dialog.drive_combo,
            dialog.refresh_button,
            dialog.speed_combo,
            dialog.copies_spin,
            dialog.verify_check,
            dialog.eject_check,
            dialog.close_button,
        ):
            assert widget.isEnabled()
        dialog.look()
        assert dialog.wait()
        assert dialog.verify_button.isEnabled()  # and the disc can be checked once more

    def test_closing_stops_the_check_at_once_without_a_question(
        self, checking: SimpleNamespace
    ) -> None:
        dialog = checking.dialog
        dialog.reject()  # "confirm_cancel" fails the test: nothing is lost by stopping a check
        assert not dialog.cancel_button.isEnabled() and dialog.is_running()
        assert dialog.wait()
        assert dialog.result_label.text() == STOPPED and dialog.isVisible()
        dialog.reject()  # and now it closes
        assert not dialog.isVisible()

    def test_the_close_button_of_the_window_does_the_same(self, checking: SimpleNamespace) -> None:
        dialog = checking.dialog
        assert not dialog.close() and dialog.isVisible()
        assert dialog.wait()
        assert dialog.result_label.text() == STOPPED and dialog.isVisible()

    def test_a_check_that_was_stopped_does_not_stop_the_next_one(
        self, checking: SimpleNamespace
    ) -> None:
        dialog, drive = checking.dialog, checking.drive
        dialog.cancel_button.click()
        assert dialog.wait()
        drive.seconds_per_megabyte = 0.0
        dialog.look()
        assert dialog.wait()
        assert dialog.verify() and dialog.wait()
        assert dialog.result_label.text().startswith(IDENTICAL)


# --------------------------------------------------------------------------- #
class TestACheckAfterABurn:
    def test_the_burn_leaves_the_disc_to_be_checked_by_hand(
        self, make_burn_dialog: Make, burning: SimpleNamespace
    ) -> None:
        """A disc burned without the automatic check is checked afterwards, from the same dialog."""
        drive = burning.blank()
        dialog = make_burn_dialog(drive)
        dialog.verify_check.setChecked(False)
        dialog.eject_check.setChecked(False)
        dialog.burn_button.click()
        assert dialog.wait()
        report: BurnReport = dialog.report
        assert report.verified is None and not drive.ejected
        assert (
            dialog.result_label.text().splitlines()[0].startswith("✓  Disque gravé (non vérifié)")
        )
        dialog.look()
        assert dialog.wait()
        assert dialog.verify_button.isEnabled()
        writes = len(burning.writes(drive))
        assert dialog.verify() and dialog.wait()
        assert dialog.result_label.text().startswith(IDENTICAL)
        assert len(burning.writes(drive)) == writes  # the check wrote nothing
        assert dialog.burn_button.text() == "Graver un autre disque"
