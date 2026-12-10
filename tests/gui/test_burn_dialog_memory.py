"""The "Burn the disc" dialog remembers the burner, the speed wished and the ejection of the last
burn (the preferences of the user), and never whether the disc is checked afterwards.

The drives are simulated, the dialog and its preferences are the real ones.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace

import pytest

from bdstyler.burn.mmc import WriteSpeed
from bdstyler.burn.simulator import SimulatedDrive
from bdstyler.core.settings import SettingsStore, read_settings
from bdstyler.gui.burn_dialog import BurnDialog

#: What a drive that offers no more than 2× announces for its disc.
SLOW = (WriteSpeed(kbps=8992, read_kbps=26976, end_lba=12_219_391, rotation=0),)
FOUR_TIMES = 17984


@pytest.fixture
def store(tmp_path: Path) -> SettingsStore:
    """The preferences of the user, in a file of the test."""
    return SettingsStore(tmp_path / "config" / "settings.json", environ={"PATH": ""})


def on_file(store: SettingsStore) -> dict[str, object]:
    """What the preferences file says now."""
    assert store.path is not None
    data: dict[str, object] = json.loads(store.path.read_text(encoding="utf-8"))
    return data


class TestTheDrive:
    def test_the_drive_of_the_last_burn_is_the_one_chosen(
        self,
        make_burn_dialog: Callable[..., BurnDialog],
        burning: SimpleNamespace,
        store: SettingsStore,
    ) -> None:
        store.set_burn_choices(burning.Machine.drive(1).key, None, True)
        dialog = make_burn_dialog(burning.Machine(burning.blank(), burning.blank()), settings=store)
        assert dialog.drive() == burning.Machine.drive(1)
        assert dialog.drive_combo.currentText() == "T: — BDSTYLER SIMULATED 1"
        assert dialog.disc_label.text() == burning.BLANK  # the disc of that drive was looked at
        assert dialog.burn_button.isEnabled()

    def test_without_a_memory_the_first_drive_is_the_one(
        self,
        make_burn_dialog: Callable[..., BurnDialog],
        burning: SimpleNamespace,
        store: SettingsStore,
    ) -> None:
        dialog = make_burn_dialog(burning.Machine(burning.blank(), burning.blank()), settings=store)
        assert dialog.drive() == burning.Machine.drive(0)

    def test_a_drive_that_is_gone_leaves_the_first_one_and_the_memory_alone(
        self,
        make_burn_dialog: Callable[..., BurnDialog],
        burning: SimpleNamespace,
        store: SettingsStore,
    ) -> None:
        store.set_burn_choices("Z:", FOUR_TIMES, False)
        dialog = make_burn_dialog(burning.Machine(burning.blank(), burning.blank()), settings=store)
        assert dialog.drive() == burning.Machine.drive(0)
        assert dialog.burn_button.isEnabled()
        # nobody burned: the burner that is unplugged today is still the one of tomorrow
        assert store.settings.burn_drive == "Z:" and on_file(store)["burn_drive"] == "Z:"
        dialog.look(list_drives=True)
        assert dialog.wait() and dialog.drive() == burning.Machine.drive(0)
        assert on_file(store)["burn_drive"] == "Z:"

    def test_the_burner_that_comes_back_is_not_taken_from_under_the_user(
        self,
        make_burn_dialog: Callable[..., BurnDialog],
        burning: SimpleNamespace,
        store: SettingsStore,
    ) -> None:
        store.set_burn_choices("T:", None, True)
        machine = burning.Machine(burning.blank())  # the burner of the memory is unplugged
        dialog = make_burn_dialog(machine, settings=store)
        assert dialog.drive() == burning.Machine.drive(0)
        machine.drives.append(burning.blank())  # and plugged in again
        dialog.refresh_button.click()
        assert dialog.wait()
        assert burning.items(dialog.drive_combo)[1].startswith("T:")
        assert dialog.drive() == burning.Machine.drive(0)  # what is shown stays

    def test_the_choice_of_the_user_beats_the_memory_for_the_rest_of_the_dialog(
        self,
        make_burn_dialog: Callable[..., BurnDialog],
        burning: SimpleNamespace,
        store: SettingsStore,
    ) -> None:
        store.set_burn_choices("T:", None, True)
        dialog = make_burn_dialog(burning.Machine(burning.blank(), burning.blank()), settings=store)
        assert dialog.drive() == burning.Machine.drive(1)
        dialog.drive_combo.setCurrentIndex(0)
        assert dialog.wait() and dialog.drive() == burning.Machine.drive(0)
        dialog.refresh_button.click()  # the drives are listed again: the user's choice stays
        assert dialog.wait() and dialog.drive() == burning.Machine.drive(0)
        dialog.look()
        assert dialog.wait() and dialog.drive() == burning.Machine.drive(0)

    def test_the_name_of_a_drive_finds_it_too(
        self,
        make_burn_dialog: Callable[..., BurnDialog],
        burning: SimpleNamespace,
        store: SettingsStore,
    ) -> None:
        store.set_burn_choices(burning.Machine.drive(1).name, None, True)
        dialog = make_burn_dialog(burning.Machine(burning.blank(), burning.blank()), settings=store)
        assert dialog.drive() == burning.Machine.drive(1)


class TestTheSpeed:
    def test_the_speed_of_the_last_burn_is_chosen_when_the_disc_offers_it(
        self,
        make_burn_dialog: Callable[..., BurnDialog],
        burning: SimpleNamespace,
        store: SettingsStore,
    ) -> None:
        store.set_burn_choices(None, FOUR_TIMES, True)
        dialog = make_burn_dialog(settings=store)
        assert burning.items(dialog.speed_combo) == ["Automatique (2×)", "6×", "4×", "2×"]
        assert dialog.speed_combo.currentText() == "4×"
        assert dialog.options().speed == FOUR_TIMES

    def test_it_is_the_one_that_burns(
        self,
        make_burn_dialog: Callable[..., BurnDialog],
        burning: SimpleNamespace,
        store: SettingsStore,
    ) -> None:
        store.set_burn_choices(None, FOUR_TIMES, True)
        drive = burning.blank()
        dialog = make_burn_dialog(drive, settings=store)
        dialog.burn_button.click()
        assert dialog.wait()
        assert drive.speeds_asked[0] == FOUR_TIMES
        assert "Vitesse : 4× — " in dialog.log_view.toPlainText()

    def test_a_speed_that_the_disc_does_not_offer_shows_automatic_and_is_not_forgotten(
        self,
        make_burn_dialog: Callable[..., BurnDialog],
        burning: SimpleNamespace,
        store: SettingsStore,
    ) -> None:
        store.set_burn_choices(None, FOUR_TIMES, True)
        machine = burning.Machine(burning.blank(speeds=SLOW))
        dialog = make_burn_dialog(machine, settings=store)
        assert burning.items(dialog.speed_combo) == ["Automatique (2×)", "2×"]
        assert dialog.speed_combo.currentIndex() == 0 and dialog.options().speed is None
        # the wish is still there when another disc, that offers it, comes
        machine.drives[0] = burning.blank()
        dialog.look()
        assert dialog.wait()
        assert dialog.speed_combo.currentText() == "4×" and dialog.options().speed == FOUR_TIMES

    def test_a_burn_at_the_automatic_speed_keeps_the_wish_of_the_user(
        self,
        make_burn_dialog: Callable[..., BurnDialog],
        burning: SimpleNamespace,
        store: SettingsStore,
    ) -> None:
        store.set_burn_choices(None, FOUR_TIMES, True)
        drive = burning.blank(speeds=SLOW)
        dialog = make_burn_dialog(drive, settings=store)
        dialog.burn_button.click()
        assert dialog.wait()
        assert drive.speeds_asked[0] == 8992  # what the disc offers
        assert store.settings.burn_speed == FOUR_TIMES == on_file(store)["burn_speed"]

    def test_the_automatic_speed_chosen_is_a_wish_too(
        self,
        make_burn_dialog: Callable[..., BurnDialog],
        burning: SimpleNamespace,
        store: SettingsStore,
    ) -> None:
        store.set_burn_choices(None, FOUR_TIMES, True)
        dialog = make_burn_dialog(settings=store)
        dialog.speed_combo.setCurrentIndex(0)
        dialog.burn_button.click()
        assert dialog.wait()
        assert store.settings.burn_speed is None and on_file(store)["burn_speed"] is None

    def test_the_speed_chosen_in_the_dialog_beats_the_memory(
        self,
        make_burn_dialog: Callable[..., BurnDialog],
        burning: SimpleNamespace,
        store: SettingsStore,
    ) -> None:
        store.set_burn_choices(None, FOUR_TIMES, True)
        dialog = make_burn_dialog(settings=store)
        dialog.speed_combo.setCurrentIndex(3)  # 2×
        dialog.look()
        assert dialog.wait()
        assert dialog.speed_combo.currentText() == "2×"
        dialog.burn_button.click()
        assert dialog.wait()
        assert store.settings.burn_speed == 8992


class TestWhatIsSaved:
    def test_a_burn_saves_the_burner_the_speed_and_the_ejection(
        self,
        make_burn_dialog: Callable[..., BurnDialog],
        burning: SimpleNamespace,
        store: SettingsStore,
    ) -> None:
        assert store.path is not None and not store.path.exists()
        dialog = make_burn_dialog(burning.Machine(burning.blank(), burning.blank()), settings=store)
        dialog.drive_combo.setCurrentIndex(1)
        assert dialog.wait()
        dialog.speed_combo.setCurrentIndex(2)  # 4×
        dialog.eject_check.setChecked(False)
        assert not store.path.exists()  # not before the burn: choosing is not burning
        assert dialog.start() and dialog.wait()
        saved = on_file(store)
        assert (saved["burn_drive"], saved["burn_speed"], saved["burn_eject"]) == (
            "T:",
            FOUR_TIMES,
            False,
        )
        assert read_settings(store.path).burn_drive == "T:"

    def test_it_is_saved_when_the_burn_starts_not_when_it_ends(
        self,
        make_burn_dialog: Callable[..., BurnDialog],
        burning: SimpleNamespace,
        store: SettingsStore,
    ) -> None:
        dialog = make_burn_dialog(burning.blank(seconds_per_megabyte=1.0), settings=store)
        dialog.eject_check.setChecked(False)
        assert dialog.start()
        assert store.settings.burn_eject is False and on_file(store)["burn_eject"] is False
        dialog.request_cancel()  # even a burn that is stopped was made with these choices
        assert dialog.wait()
        assert on_file(store)["burn_drive"] == "S:"

    def test_a_burn_that_does_not_start_saves_nothing(
        self,
        make_burn_dialog: Callable[..., BurnDialog],
        burning: SimpleNamespace,
        store: SettingsStore,
    ) -> None:
        machine = burning.Machine(burning.blank(), SimulatedDrive(loaded=False))
        dialog = make_burn_dialog(machine, settings=store)
        dialog.drive_combo.setCurrentIndex(1)  # the burner that holds no disc
        assert dialog.wait()
        assert not dialog.start()
        assert store.path is not None and not store.path.exists()
        assert store.settings.burn_drive is None

    def test_a_disc_that_would_be_erased_is_saved_only_once_the_user_agreed(
        self,
        make_burn_dialog: Callable[..., BurnDialog],
        burning: SimpleNamespace,
        store: SettingsStore,
    ) -> None:
        answers = [False, True]
        dialog = make_burn_dialog(
            burning.used(), settings=store, confirm_overwrite=lambda disc: answers.pop(0)
        )
        dialog.eject_check.setChecked(False)
        assert not dialog.start()  # "no"
        assert store.path is not None and not store.path.exists()
        assert dialog.start() and dialog.wait()  # "yes"
        assert on_file(store)["burn_eject"] is False

    def test_a_burn_that_starts_by_itself_saves_too(
        self,
        make_burn_dialog: Callable[..., BurnDialog],
        burning: SimpleNamespace,
        store: SettingsStore,
    ) -> None:
        store.set_burn_choices(None, FOUR_TIMES, False)
        dialog = make_burn_dialog(burning.blank(), auto_start=True, settings=store)
        assert dialog.report is not None
        assert on_file(store)["burn_drive"] == "S:"
        assert (store.settings.burn_speed, store.settings.burn_eject) == (FOUR_TIMES, False)

    def test_the_ejection_of_the_last_burn_is_the_one_shown_next_time(
        self,
        make_burn_dialog: Callable[..., BurnDialog],
        burning: SimpleNamespace,
        store: SettingsStore,
    ) -> None:
        first = burning.blank()
        dialog = make_burn_dialog(first, settings=store)
        assert dialog.eject_check.isChecked()  # nothing remembered: the disc is ejected
        dialog.eject_check.setChecked(False)
        assert dialog.start() and dialog.wait()
        assert not first.ejected
        reopened = SettingsStore(store.path, environ={"PATH": ""})  # another session
        second = burning.blank()
        again = make_burn_dialog(second, settings=reopened)
        assert not again.eject_check.isChecked() and not again.options().eject
        again.eject_check.setChecked(True)
        assert again.start() and again.wait()
        assert second.ejected and reopened.settings.burn_eject is True

    def test_a_profile_that_cannot_be_written_does_not_stop_the_burn(
        self,
        make_burn_dialog: Callable[..., BurnDialog],
        burning: SimpleNamespace,
        tmp_path: Path,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        blocked = tmp_path / "settings.json"
        blocked.mkdir()  # a folder instead of the file: writing fails
        store = SettingsStore(blocked, environ={"PATH": ""})
        drive = burning.blank()
        dialog = make_burn_dialog(drive, settings=store)
        with caplog.at_level(logging.WARNING, logger="bdstyler.gui.burn_dialog"):
            assert dialog.start() and dialog.wait()
        assert dialog.report is not None and drive.finalized  # the disc is burned
        assert dialog.result_label.text().startswith("✓  Disque gravé et vérifié")
        [warning] = [r for r in caplog.records if r.levelno == logging.WARNING]
        assert warning.getMessage().startswith("Préférences non enregistrées")
        assert store.settings.burn_drive == "S:"  # still what the next dialog of the session uses


class TestTheCheckOfTheDisc:
    """A write-once disc is proven good by its read-back alone: it is asked every time."""

    def test_it_is_asked_every_time(
        self,
        make_burn_dialog: Callable[..., BurnDialog],
        burning: SimpleNamespace,
        store: SettingsStore,
    ) -> None:
        first = make_burn_dialog(burning.blank(), settings=store)
        assert first.verify_check.isChecked()
        first.verify_check.setChecked(False)
        assert first.start() and first.wait()
        assert "verify" not in json.dumps(on_file(store))  # nothing about it is written
        second = make_burn_dialog(burning.blank(), settings=store)
        assert second.verify_check.isChecked() and second.options().verify
        reopened = SettingsStore(store.path, environ={"PATH": ""})
        third = make_burn_dialog(burning.blank(), settings=reopened)
        assert third.verify_check.isChecked()

    def test_a_check_left_out_in_the_file_is_not_believed(
        self,
        make_burn_dialog: Callable[..., BurnDialog],
        burning: SimpleNamespace,
        store: SettingsStore,
    ) -> None:
        assert store.path is not None
        store.set_burn_choices("S:", None, True)
        data = {**on_file(store), "burn_verify": False}
        store.path.write_text(json.dumps(data), encoding="utf-8")
        dialog = make_burn_dialog(burning.blank(), settings=SettingsStore(store.path, environ={}))
        assert dialog.verify_check.isChecked()

    def test_unticked_it_is_left_out_for_this_dialog_only(
        self,
        make_burn_dialog: Callable[..., BurnDialog],
        burning: SimpleNamespace,
        store: SettingsStore,
    ) -> None:
        drive = burning.blank()
        dialog = make_burn_dialog(drive, settings=store)
        dialog.verify_check.setChecked(False)
        assert not dialog.options().verify
        assert dialog.start() and dialog.wait()
        assert not any(command[0] == 0x28 for command in drive.commands)  # nothing read again
        assert dialog.result_label.text().startswith("✓  Disque gravé (non vérifié).")


class TestWithoutPreferences:
    def test_a_dialog_without_them_remembers_nothing_and_reads_nothing(
        self,
        make_burn_dialog: Callable[..., BurnDialog],
        burning: SimpleNamespace,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        config = tmp_path / "config"
        monkeypatch.setenv("BDSTYLER_CONFIG_DIR", str(config))
        remembered = SettingsStore(config / "settings.json", environ={"PATH": ""})
        remembered.set_burn_choices("T:", FOUR_TIMES, False)
        before = (config / "settings.json").read_bytes()

        drive = burning.blank()
        dialog = make_burn_dialog(burning.Machine(burning.blank(), drive))
        assert dialog.drive() == burning.Machine.drive(0)  # not the remembered one
        assert dialog.speed_combo.currentIndex() == 0 and dialog.eject_check.isChecked()
        dialog.drive_combo.setCurrentIndex(1)
        assert dialog.wait()
        dialog.speed_combo.setCurrentIndex(2)
        dialog.eject_check.setChecked(False)
        assert dialog.start() and dialog.wait()
        assert drive.finalized
        assert (config / "settings.json").read_bytes() == before  # not a byte changed
        assert [path.name for path in config.iterdir()] == ["settings.json"]
