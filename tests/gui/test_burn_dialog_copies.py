"""The "Burn the disc" dialog burns copies: the same image on as many discs as asked, one after the
other. After a copy it waits for the next disc, and burns it by itself once it is *another* disc
than the one just burned.

The drives are simulated, and so is the hand that changes the disc: ``machine.drives[0] = ...``
puts a new disc in. The engine and the dialog are the real ones, with real worker threads.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from PySide6.QtWidgets import QApplication

from bdstyler.burn import BurnReport, Disc, DiscState
from bdstyler.burn.simulator import SimulatedDrive
from bdstyler.core.settings import SettingsStore
from bdstyler.gui.burn_dialog import BurnDialog
from bdstyler.gui.burn_series import Series

Make = Callable[..., BurnDialog]
Pump = Callable[..., None]
Left = Callable[[Path], list[Path]]

NOT_CHANGED = (
    "Le disque du graveur n'a pas été changé : ouvrez le tiroir, retirez le disque gravé, puis "
    "insérez le suivant."
)
ALREADY_BURNED = "Le disque du graveur est déjà gravé : il faut un disque vierge ou réinscriptible."
NEXT_OF_2 = "Insérez le disque suivant : copie 2 sur 2"
NEXT_OF_3 = "Insérez le disque suivant : copie 2 sur 3"
FOUR_TIMES = 17984
SIX_TIMES = 26976


pytestmark = pytest.mark.usefixtures("looking_by_hand", "no_waiting_for_images")


def look(dialog: BurnDialog) -> None:
    """The dialog looks at the drive, and does what the look makes it do (burns, then)."""
    dialog.look()
    assert dialog.wait()


def put_in(dialog: BurnDialog, machine: Any, disc: SimulatedDrive) -> None:
    """What the user does between two copies: the tray is open — the dialog sees it —, then ``disc``
    is in the drive, which the dialog sees too."""
    look(dialog)
    machine.drives[0] = disc
    look(dialog)


def first_copy(
    make: Make, burning: SimpleNamespace, copies: int, **fields: Any
) -> tuple[BurnDialog, Any, SimulatedDrive]:
    """A dialog on a machine with a blank disc, set for ``copies``, and its first copy burned:
    the dialog, the machine and the disc that was burned."""
    machine = burning.Machine(burning.blank(**fields))
    dialog = make(machine)
    dialog.copies_spin.setValue(copies)
    assert dialog.start() and dialog.wait()
    return dialog, machine, machine.drives[0]


# --------------------------------------------------------------------------- #
def test_the_next_disc_is_asked_above_the_result_of_the_copy_burned(
    make_burn_dialog: Make, burning: SimpleNamespace
) -> None:
    """The verdict of a burn comes before its progress, but not while a series waits: what is
    asked of the user comes first then."""
    dialog, _machine, _burned = first_copy(make_burn_dialog, burning, 2)
    QApplication.processEvents()
    assert dialog.step_label.text() == NEXT_OF_2 and dialog.result_label.isVisible()
    assert dialog.progress_box.y() < dialog.result_label.y()
    # and it stands out: the card of the progress and the words of the step
    assert dialog.step_label.property("waiting") and dialog.progress_card.property("waiting")
    assert dialog.step_label.fontInfo().pixelSize() == 16
    dialog.cancel_button.click()  # the series is given up: its verdict is the news
    QApplication.processEvents()
    assert dialog.result_label.y() < dialog.progress_box.y()
    assert not dialog.step_label.property("waiting")
    assert dialog.step_label.fontInfo().pixelSize() == 14


def test_the_disc_awaited_is_signalled_to_the_system(
    make_burn_dialog: Make, burning: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    alerted: list[object] = []
    monkeypatch.setattr(QApplication, "alert", lambda widget, msecs: alerted.append(widget))
    dialog, _machine, _burned = first_copy(make_burn_dialog, burning, 2)
    assert dialog.step_label.text() == NEXT_OF_2 and alerted == [dialog]


class TestOneDiscOrSeveral:
    def test_a_single_disc_is_the_burn_that_it_always_was(
        self, make_burn_dialog: Make, burning: SimpleNamespace
    ) -> None:
        drive = burning.blank()
        dialog = make_burn_dialog(drive)
        assert dialog.copies_spin.value() == 1
        assert (dialog.copies_spin.minimum(), dialog.copies_spin.maximum()) == (1, 99)
        assert dialog.eject_check.toolTip() == ""
        dialog.burn_button.click()
        assert dialog.wait()
        assert dialog.windowTitle() == "Graver le disque — film.iso"
        assert dialog.result_label.text().splitlines()[0].startswith("✓  Disque gravé et vérifié")
        assert "copie" not in (dialog.result_label.text() + dialog.log_view.toPlainText()).lower()
        assert dialog.step_label.text() == "Terminé."
        assert dialog.burn_button.text() == "Graver un autre disque"
        assert not dialog.cancel_button.isVisible() and dialog.copies_spin.isEnabled()
        assert drive.ejected
        assert burning.writes(drive)  # the helper does see a burn: the checks below are not empty

    def test_the_number_of_copies_changes_what_the_dialog_says_of_the_ejection(
        self, make_burn_dialog: Make
    ) -> None:
        dialog = make_burn_dialog()
        assert dialog.copies_spin.toolTip().startswith(
            "Nombre de disques gravés l'un après l'autre"
        )
        dialog.copies_spin.setValue(2)
        assert dialog.eject_check.toolTip() == (
            "Entre deux copies, le disque est toujours éjecté : ce choix vaut pour la dernière."
        )
        dialog.copies_spin.setValue(1)
        assert dialog.eject_check.toolTip() == ""

    def test_nothing_is_changed_while_a_copy_burns(
        self, make_burn_dialog: Make, burning: SimpleNamespace
    ) -> None:
        dialog = make_burn_dialog(burning.blank(seconds_per_megabyte=2.0))
        dialog.copies_spin.setValue(2)
        dialog.burn_button.click()
        assert dialog.is_running() and not dialog.copies_spin.isEnabled()
        assert dialog.cancel_button.text() == "Arrêter la gravure"
        dialog.cancel_button.click()
        assert dialog.wait()

    def test_after_a_copy_the_dialog_waits_for_the_next_disc(self, make_burn_dialog: Make) -> None:
        dialog = make_burn_dialog()
        dialog.copies_spin.setValue(3)
        dialog.eject_check.setChecked(False)
        burned: list[BurnReport] = []
        dialog.burned.connect(burned.append)
        assert dialog.start() and dialog.wait()
        assert len(burned) == 1 and burned[0].ejected  # the unticked box is not what a series does
        assert not dialog.is_running()
        assert dialog.step_label.text() == NEXT_OF_3
        assert dialog.windowTitle() == "Graver le disque — film.iso (copie 2 sur 3)"
        assert dialog.result_label.text().splitlines()[0].startswith("✓  Disque gravé et vérifié")
        assert "copies gravées" not in dialog.result_label.text()
        log = dialog.log_view.toPlainText()
        assert "Copie 1 sur 3." in log and "éjection : oui" in log
        # nothing to burn yet, only the series to give up; one drive, one number of copies
        assert dialog.burn_button.text() == "Graver la copie 2 sur 3"
        assert dialog.burn_button.isVisible() and not dialog.burn_button.isEnabled()
        assert dialog.cancel_button.isVisible() and dialog.cancel_button.isEnabled()
        assert dialog.cancel_button.text() == "Arrêter la série"
        assert dialog.close_button.isEnabled() and not dialog.is_running()
        assert not dialog.copies_spin.isEnabled() and not dialog.drive_combo.isEnabled()
        assert not dialog.verify_button.isVisible()
        assert dialog.speed_combo.isEnabled() and dialog.verify_check.isEnabled()

    def test_a_disc_that_stayed_in_the_drive_is_asked_to_be_taken_out(
        self, burning: SimpleNamespace
    ) -> None:
        drive = burning.Machine.drive(0)
        report = BurnReport(drive, 1, 1.0, 1.0, media_id="X", ejected=False)
        series = Series(3, drive)
        assert series.burned(report)
        assert BurnDialog._next_disc_step(series, report) == (
            "Retirez le disque gravé, puis insérez le suivant : copie 2 sur 3"
        )
        report = BurnReport(drive, 1, 1.0, 1.0, media_id="X", ejected=True)
        assert BurnDialog._next_disc_step(series, report) == NEXT_OF_3


# --------------------------------------------------------------------------- #
class TestTheDiscThatIsTheNextOne:
    def test_the_disc_just_burned_put_back_is_never_burned(
        self, make_burn_dialog: Make, burning: SimpleNamespace
    ) -> None:
        dialog, _, first = first_copy(make_burn_dialog, burning, 3)
        burned = len(burning.writes(first))
        assert burned > 0
        first.ejected = False  # put back before a look saw the tray open
        for _ in range(3):
            look(dialog)
            assert not dialog.is_running() and len(burning.writes(first)) == burned
        assert dialog.disc_label.text() == ALREADY_BURNED
        assert not dialog.burn_button.isEnabled()
        assert dialog.burn_button.toolTip() == ALREADY_BURNED
        assert dialog.step_label.text() == NEXT_OF_3
        assert not dialog.start() and len(burning.writes(first)) == burned  # nor by a click

    def test_a_rewritable_disc_put_back_is_never_burned_over_either(
        self, make_burn_dialog: Make, burning: SimpleNamespace
    ) -> None:
        # a BD-RE holds the copy and is "ready" again: only a change of disc makes it the next one
        machine = burning.Machine(burning.rewritable())
        dialog = make_burn_dialog(machine)  # a question would fail the test
        dialog.copies_spin.setValue(2)
        assert dialog.start() and dialog.wait()
        first = machine.drives[0]
        burned = len(burning.writes(first))
        assert burned > 0
        first.ejected = False
        for _ in range(3):
            look(dialog)
        assert dialog.disc_label.text().startswith("BD-RE contenant des données")
        assert not dialog.is_running() and len(burning.writes(first)) == burned
        assert dialog.burn_button.toolTip() == NOT_CHANGED and not dialog.burn_button.isEnabled()
        assert dialog.step_label.text() == NEXT_OF_2
        assert not dialog.start() and len(burning.writes(first)) == burned  # nor by a click

    def test_a_blank_disc_of_the_same_make_swapped_between_two_looks_waits_for_the_tray(
        self, make_burn_dialog: Make, burning: SimpleNamespace, image: Path
    ) -> None:
        """The limit, documented: two discs of one make read alike, so a disc that was swapped
        with no look at the open tray is not taken for the next one, until the tray is seen."""
        dialog, machine, _ = first_copy(make_burn_dialog, burning, 2)
        quick = burning.blank()
        machine.drives[0] = quick
        look(dialog)
        assert dialog.disc_label.text() == burning.BLANK
        assert not dialog.is_running() and quick.image == b""
        assert dialog.burn_button.toolTip() == NOT_CHANGED and not dialog.start()
        quick.ejected = True  # the tray is seen open…
        look(dialog)
        quick.ejected = False  # …and closed on the disc
        look(dialog)
        assert quick.image == burning.on_disc(image)

    def test_the_tray_seen_open_makes_the_rewritable_disc_another_one(
        self, make_burn_dialog: Make, burning: SimpleNamespace
    ) -> None:
        """The limit, documented: a BD-RE taken out and put back is burned again."""
        machine = burning.Machine(burning.rewritable())
        dialog = make_burn_dialog(machine, confirm_overwrite=lambda disc: True)
        dialog.copies_spin.setValue(2)
        assert dialog.start() and dialog.wait()
        first = machine.drives[0]
        before = len(burning.writes(first))
        look(dialog)  # the tray is open
        first.ejected = False  # and the same disc is back
        look(dialog)
        assert len(burning.writes(first)) > before
        assert dialog.result_label.text().splitlines()[-1] == "2 copies gravées."

    def test_the_next_disc_starts_by_itself_with_the_same_options(
        self, make_burn_dialog: Make, burning: SimpleNamespace, image: Path
    ) -> None:
        machine = burning.Machine(burning.blank())
        dialog = make_burn_dialog(machine)
        dialog.copies_spin.setValue(3)
        dialog.speed_combo.setCurrentIndex(1)  # 6×, which is not the automatic speed (2×)
        assert dialog.options().speed == SIX_TIMES
        dialog.verify_check.setChecked(False)
        burned: list[BurnReport] = []
        dialog.burned.connect(burned.append)
        assert dialog.start() and dialog.wait()
        first = machine.drives[0]
        assert first.speeds_asked[0] == SIX_TIMES
        second = burning.blank()
        put_in(dialog, machine, second)  # nobody clicked: the disc is burned
        assert len(burned) == 2
        assert dialog.step_label.text() == "Insérez le disque suivant : copie 3 sur 3"
        assert second.image == first.image == burning.on_disc(image)
        assert second.speeds_asked[0] == SIX_TIMES
        assert [report.verified for report in burned] == [None, None]  # the unticked box, twice
        assert second.ejected  # not the last one
        third = burning.blank()
        put_in(dialog, machine, third)
        assert len(burned) == 3 and third.image == burning.on_disc(image)
        assert third.speeds_asked[0] == SIX_TIMES

    @pytest.mark.parametrize("eject", [True, False])
    def test_the_last_copy_respects_the_ejection_box(
        self, make_burn_dialog: Make, burning: SimpleNamespace, eject: bool
    ) -> None:
        machine = burning.Machine(burning.blank())
        dialog = make_burn_dialog(machine)
        dialog.copies_spin.setValue(2)
        dialog.eject_check.setChecked(eject)
        assert dialog.start() and dialog.wait()
        assert machine.drives[0].ejected  # the first copy is ejected, whatever the box says
        last = burning.blank()
        put_in(dialog, machine, last)
        assert last.ejected is eject
        assert dialog.result_label.text().splitlines()[-1] == "2 copies gravées."

    def test_a_disc_too_small_for_the_image_is_not_started_and_the_series_goes_on(
        self, make_burn_dialog: Make, burning: SimpleNamespace, image: Path
    ) -> None:
        dialog, machine, _ = first_copy(make_burn_dialog, burning, 2)
        small = burning.blank(capacity=100)
        put_in(dialog, machine, small)
        assert not dialog.is_running() and small.image == b""
        tip = dialog.burn_button.toolTip()
        assert tip.startswith("L'image (") and "ne tient pas sur le disque" in tip
        assert dialog.step_label.text() == NEXT_OF_2 and not dialog.burn_button.isEnabled()
        good = burning.blank()
        put_in(dialog, machine, good)  # the tray is seen open again, and another disc is in
        assert good.image == burning.on_disc(image)


# --------------------------------------------------------------------------- #
class TestTheEndOfASeries:
    def test_the_series_ends_with_its_last_copy_and_another_can_begin(
        self, make_burn_dialog: Make, burning: SimpleNamespace
    ) -> None:
        dialog, machine, _ = first_copy(make_burn_dialog, burning, 2)
        burned: list[BurnReport] = []
        dialog.burned.connect(burned.append)
        put_in(dialog, machine, burning.blank())
        lines = dialog.result_label.text().splitlines()
        assert lines[0] == "✓  Disque gravé et vérifié : il est identique à l'image."
        assert lines[-1] == "2 copies gravées." and len(burned) == 1
        assert dialog.step_label.text() == "Terminé."
        assert dialog.windowTitle() == "Graver le disque — film.iso"
        assert dialog.burn_button.text() == "Graver un autre disque"
        assert not dialog.cancel_button.isVisible() and dialog.copies_spin.isEnabled()
        assert dialog.drive_combo.isEnabled() and dialog.verify_button.isVisible()
        # a disc that is put in now is not burned: the series is over
        later = burning.blank()
        put_in(dialog, machine, later)
        assert not dialog.is_running() and later.image == b"" and dialog.burn_button.isEnabled()
        # and what the user asks next is a new series, from its first copy
        dialog.copies_spin.setValue(3)
        dialog.burn_button.click()
        assert dialog.wait()
        assert "Copie 1 sur 3." in dialog.log_view.toPlainText()
        assert dialog.step_label.text() == NEXT_OF_3
        assert len(burned) == 2 and later.image != b""

    def test_a_copy_that_fails_ends_the_series(
        self, make_burn_dialog: Make, burning: SimpleNamespace
    ) -> None:
        dialog, machine, _ = first_copy(make_burn_dialog, burning, 3)
        put_in(dialog, machine, burning.blank(corrupt_sector=10))
        assert dialog.result_label.text() == (
            "✗  Le disque gravé diffère de l'image au secteur 10 : il ne faut pas s'y fier.\n"
            "Copies gravées : 1 sur 3"
        )
        assert dialog.step_label.text() == "Échec."
        assert "Copies gravées : 1 sur 3" in dialog.log_view.toPlainText()
        # the third copy does not start by itself on the next disc, which is offered a new series
        third = burning.blank()
        put_in(dialog, machine, third)
        assert not dialog.is_running() and third.image == b""
        assert dialog.burn_button.isEnabled()
        assert dialog.burn_button.text() == "Graver un autre disque"
        assert dialog.copies_spin.isEnabled() and not dialog.cancel_button.isVisible()
        assert dialog.windowTitle() == "Graver le disque — film.iso"

    def test_a_disc_that_the_burner_did_not_close_ends_the_series(
        self, make_burn_dialog: Make, burning: SimpleNamespace
    ) -> None:
        dialog, machine, _ = first_copy(make_burn_dialog, burning, 3)
        put_in(dialog, machine, burning.blank(forgets_closing_above=0))
        lines = dialog.result_label.text().splitlines()
        assert "n'a toutefois pas pu fermer le disque" in lines[0]
        assert lines[-1] == "Copies gravées : 1 sur 3"  # the disc that is not closed is not counted
        assert not dialog.cancel_button.isVisible() and not dialog.is_running()
        later = burning.blank()
        put_in(dialog, machine, later)
        assert later.image == b"" and not dialog.is_running()

    def test_a_stop_while_a_copy_is_burned_ends_the_series(
        self, make_burn_dialog: Make, burning: SimpleNamespace, pump: Pump
    ) -> None:
        dialog, machine, _ = first_copy(make_burn_dialog, burning, 3)
        look(dialog)  # the tray is seen open
        machine.drives[0] = burning.blank(seconds_per_megabyte=2.0)
        dialog.look()  # the disc is seen: the copy starts, and takes its time
        pump(lambda: dialog.step_label.text().startswith("Gravure :"), 10.0)
        assert dialog.windowTitle().endswith(" % — Gravure de film.iso (copie 2 sur 3)")
        assert "Copie 2 sur 3." in dialog.log_view.toPlainText()
        assert dialog.cancel_button.text() == "Arrêter la gravure"
        dialog.cancel_button.click()
        assert dialog.wait()
        assert dialog.result_label.text().startswith("■  Gravure interrompue")
        assert dialog.result_label.text().splitlines()[-1] == "Copies gravées : 1 sur 3"
        assert dialog.step_label.text() == "Arrêté." and not dialog.cancel_button.isVisible()
        third = burning.blank()
        put_in(dialog, machine, third)
        assert third.image == b"" and not dialog.is_running()

    def test_the_series_can_be_given_up_while_it_waits(
        self, make_burn_dialog: Make, burning: SimpleNamespace
    ) -> None:
        dialog, machine, _ = first_copy(make_burn_dialog, burning, 3)
        dialog.cancel_button.click()
        assert dialog.result_label.text() == "■  Série interrompue.\nCopies gravées : 1 sur 3"
        assert dialog.step_label.text() == "Arrêté."
        assert dialog.windowTitle() == "Graver le disque — film.iso"
        assert not dialog.cancel_button.isVisible() and dialog.copies_spin.isEnabled()
        assert dialog.drive_combo.isEnabled() and dialog.verify_button.isVisible()
        assert dialog.burn_button.text() == "Graver un autre disque"
        later = burning.blank()
        put_in(dialog, machine, later)  # nothing is awaited any more
        assert later.image == b"" and not dialog.is_running()
        dialog.request_cancel()  # and nothing is left to give up
        assert dialog.result_label.text().count("Série interrompue") == 1

    def test_closing_the_dialog_while_it_waits_ends_the_series_without_a_question(
        self, make_burn_dialog: Make, burning: SimpleNamespace
    ) -> None:
        dialog, machine, _ = first_copy(make_burn_dialog, burning, 3)
        assert dialog.close_button.isEnabled() and not dialog.is_running()
        dialog.close_button.click()  # nothing burns: it closes, and "confirm_cancel" fails the test
        assert not dialog.isVisible()
        later = burning.blank()
        machine.drives[0] = later
        look(dialog)
        assert later.image == b"" and not dialog.is_running()


# --------------------------------------------------------------------------- #
class TestARewritableDiscBetweenCopies:
    @pytest.mark.parametrize(
        "media_id", [("BDSTYL", "SIM", 0), ("CMCMAG", "BA5", 0)], ids=["same make", "other make"]
    )
    def test_a_rewritable_disc_with_data_is_asked_about_and_refused_it_waits(
        self,
        make_burn_dialog: Make,
        burning: SimpleNamespace,
        media_id: tuple[str, str, int],
    ) -> None:
        asked: list[Disc] = []
        answers = [False, True]

        def confirm(disc: Disc) -> bool:
            asked.append(disc)
            return answers[len(asked) - 1]

        dialog, machine, _ = first_copy(make_burn_dialog, burning, 2)
        dialog.confirm_overwrite = confirm
        used = burning.used(media_id=media_id)
        put_in(dialog, machine, used)  # the question, and "no"
        assert [disc.state for disc in asked] == [DiscState.OVERWRITABLE]
        assert not dialog.is_running() and used.image == b"\x5a" * 2048 * 300
        for _ in range(3):  # the same disc is not asked about every time it is looked at
            look(dialog)
        assert len(asked) == 1
        assert dialog.disc_label.text().startswith("BD-RE contenant des données")
        assert dialog.burn_button.toolTip() == NOT_CHANGED and not dialog.burn_button.isEnabled()
        assert dialog.step_label.text() == NEXT_OF_2 and not burning.writes(used)
        used.ejected = True  # taken out, and put back: it is another disc, for all the drive says
        look(dialog)
        used.ejected = False
        look(dialog)  # the question again, and "yes"
        assert len(asked) == 2 and not dialog.is_running()
        assert dialog.result_label.text().splitlines()[-1] == "2 copies gravées."
        assert burning.writes(used)

    def test_a_rewritable_disc_that_is_empty_is_burned_without_a_question(
        self, make_burn_dialog: Make, burning: SimpleNamespace, image: Path
    ) -> None:
        dialog, machine, _ = first_copy(make_burn_dialog, burning, 2)
        empty = burning.rewritable()
        put_in(dialog, machine, empty)  # the dialog of the tests fails if a question is asked
        assert empty.image[: len(burning.on_disc(image))] == burning.on_disc(image)


# --------------------------------------------------------------------------- #
class TestWhatTheDialogRemembers:
    def test_the_choices_of_the_user_are_saved_once_at_the_first_copy(
        self, make_burn_dialog: Make, burning: SimpleNamespace, tmp_path: Path
    ) -> None:
        store = SettingsStore(tmp_path / "config" / "settings.json", environ={"PATH": ""})
        saved: list[tuple[Any, ...]] = []
        original = store.set_burn_choices

        def remember(*choices: Any) -> str | None:
            saved.append(choices)
            return original(*choices)

        store.set_burn_choices = remember  # type: ignore[method-assign]
        machine = burning.Machine(burning.blank())
        dialog = make_burn_dialog(machine, settings=store)
        dialog.copies_spin.setValue(3)
        dialog.eject_check.setChecked(False)
        dialog.speed_combo.setCurrentIndex(2)  # 4×
        assert dialog.start() and dialog.wait()
        put_in(dialog, machine, burning.blank())
        key = burning.Machine.drive(0).key
        assert saved == [(key, FOUR_TIMES, False)]  # the ejection of the user, not the forced one
        assert store.settings.burn_eject is False
        put_in(dialog, machine, burning.blank())
        assert len(saved) == 1 and store.settings.burn_speed == FOUR_TIMES

    def test_the_number_of_copies_is_not_remembered(
        self, make_burn_dialog: Make, tmp_path: Path
    ) -> None:
        store = SettingsStore(tmp_path / "config" / "settings.json", environ={"PATH": ""})
        dialog = make_burn_dialog(settings=store)
        dialog.copies_spin.setValue(4)
        assert dialog.start() and dialog.wait()
        assert store.path is not None and "copies" not in store.path.read_text(encoding="utf-8")
        assert make_burn_dialog(settings=store).copies_spin.value() == 1


# --------------------------------------------------------------------------- #
class TestTheImageOfAFolder:
    def test_one_image_serves_the_whole_series(
        self,
        make_burn_dialog: Make,
        burning: SimpleNamespace,
        disc_folder: Path,
        iso_spy: Any,
        left: Left,
    ) -> None:
        machine = burning.Machine(burning.blank())
        dialog = make_burn_dialog(machine, path=disc_folder)
        dialog.copies_spin.setValue(2)
        assert dialog.start() and dialog.wait()
        first = machine.drives[0]
        assert len(iso_spy.builds) == 1 and first.image == iso_spy.written[0]
        assert len(left(disc_folder)) == 1  # between two copies the image is there, for the next
        assert dialog.step_label.text() == NEXT_OF_2
        second = burning.blank()
        put_in(dialog, machine, second)
        assert len(iso_spy.builds) == 1  # not written again
        assert second.image == iso_spy.written[0] and second.finalized
        assert left(disc_folder) == []  # the series is over
        assert dialog.result_label.text().splitlines()[-1] == "2 copies gravées."

    @pytest.mark.parametrize("how", ["give up", "close", "window", "failure"])
    def test_the_image_is_erased_whatever_ends_the_series(
        self,
        make_burn_dialog: Make,
        burning: SimpleNamespace,
        disc_folder: Path,
        iso_spy: Any,
        left: Left,
        how: str,
    ) -> None:
        machine = burning.Machine(burning.blank())
        dialog = make_burn_dialog(machine, path=disc_folder)
        dialog.copies_spin.setValue(3)
        assert dialog.start() and dialog.wait()
        assert len(left(disc_folder)) == 1
        if how == "give up":
            dialog.cancel_button.click()
        elif how == "close":
            dialog.close_button.click()
        elif how == "window":
            dialog.close()  # the window's own button, or the end of the application
        else:
            put_in(dialog, machine, burning.blank(corrupt_sector=10))
        assert left(disc_folder) == []
        assert len(iso_spy.builds) == 1

    def test_a_new_series_writes_its_own_image(
        self,
        make_burn_dialog: Make,
        burning: SimpleNamespace,
        disc_folder: Path,
        iso_spy: Any,
        left: Left,
    ) -> None:
        machine = burning.Machine(burning.blank())
        dialog = make_burn_dialog(machine, path=disc_folder)
        assert dialog.start() and dialog.wait()
        assert left(disc_folder) == [] and len(iso_spy.builds) == 1
        put_in(dialog, machine, burning.blank())
        assert dialog.start() and dialog.wait()
        assert len(iso_spy.builds) == 2 and left(disc_folder) == []


# --------------------------------------------------------------------------- #
class TestWhereTheSystemDoesNotSay:
    """macOS' ``hdiutil`` says nothing of the disc: there is no telling that it was changed, so
    the discs are burned one at a time, by the user."""

    def test_one_disc_at_a_time(self, make_burn_dialog: Make, burning: SimpleNamespace) -> None:
        backend = burning.Unlooked()
        dialog = make_burn_dialog(backend=backend)
        assert not dialog.copies_spin.isEnabled()
        assert dialog.copies_spin.toolTip().startswith("Le système ne dit pas si le disque a été")
        assert dialog.eject_check.toolTip() == ""
        dialog.burn_button.click()
        assert dialog.wait()
        assert len(backend.burned) == 1
        assert dialog.step_label.text() == "Terminé."
        assert dialog.burn_button.text() == "Graver un autre disque"
        assert dialog.windowTitle() == "Graver le disque — film.iso"

    def test_a_number_of_copies_that_was_set_is_not_used(
        self, make_burn_dialog: Make, burning: SimpleNamespace
    ) -> None:
        backend = burning.Unlooked()
        dialog = make_burn_dialog(backend=backend)
        dialog.copies_spin.setValue(3)  # what it showed before the first look
        assert dialog.eject_check.toolTip() == ""
        assert dialog.start() and dialog.wait()
        assert len(backend.burned) == 1 and not backend.burned[0][1].overwrite
        assert dialog.step_label.text() == "Terminé."
        assert not dialog.cancel_button.isVisible()
        assert dialog.burn_button.text() == "Graver un autre disque"
