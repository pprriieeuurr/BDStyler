"""The "Burn the disc" dialog burns a disc folder: the worker writes it as a temporary ISO image,
burns that, and the dialog erases the image whatever the end.

The drives are simulated and the image maker is udfkit's (``iso_spy`` watches it); the dialog and
its worker threads are the real ones.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from PySide6.QtWidgets import QApplication

from bdstyler.burn import BurnCancelled, BurnOptions, BurnReport, Disc, DiscState
from bdstyler.core import folder_image
from bdstyler.core.folder_image import TemporaryImage
from bdstyler.gui import burn_workers
from bdstyler.gui.burn_dialog import BurnDialog
from bdstyler.gui.burn_workers import BUILD_SHARE, BurnWorker
from bdstyler.tasks import BackendError, OperationCancelled, TaskContext

Make = Callable[..., BurnDialog]
Pump = Callable[..., None]
Left = Callable[[Path], list[Path]]

USED = "BD-RE contenant des données, 24,2 Go : la gravure les effacera"


pytestmark = pytest.mark.usefixtures("no_waiting_for_images")


# --------------------------------------------------------------------------- #
class TestWhatIsToBurn:
    def test_the_dialog_says_it_is_a_folder_and_what_it_costs(
        self, make_burn_dialog: Make, disc_folder: Path, burning: SimpleNamespace
    ) -> None:
        dialog = make_burn_dialog(path=disc_folder)
        assert dialog.windowTitle() == "Graver le disque — Mon disque"
        assert dialog.image_label.text() == "Dossier : Mon disque (≈ 0 Mo, image ISO temporaire)"
        assert dialog.image_label.toolTip() == str(disc_folder)
        assert dialog.folder_note.isVisible()
        assert "image ISO dans un dossier temporaire, effacé à la fin" in dialog.folder_note.text()
        assert dialog.disc_label.text() == burning.BLANK
        assert dialog.burn_button.isEnabled() and dialog.burn_button.toolTip() == ""

    def test_an_image_is_what_it_was(self, make_burn_dialog: Make, image: Path) -> None:
        dialog = make_burn_dialog()
        assert dialog.windowTitle() == "Graver le disque — film.iso"
        assert dialog.image_label.text() == "Image : film.iso (1 Mo)"
        assert not dialog.folder_note.isVisible()
        assert dialog.system_button.isEnabled()

    def test_the_folder_a_dot_names_is_the_one_that_one_stands_in(
        self, make_burn_dialog: Make, disc_folder: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.chdir(disc_folder)
        dialog = make_burn_dialog(path=Path("."))
        assert dialog.windowTitle() == "Graver le disque — Mon disque"
        assert dialog.burn_button.isEnabled()

    def test_the_folder_dotdot_names_is_the_one_above(
        self, make_burn_dialog: Make, disc_folder: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.chdir(disc_folder / "BDMV")
        dialog = make_burn_dialog(path=Path(".."))
        assert dialog.windowTitle() == "Graver le disque — Mon disque"
        assert dialog.image_label.text().startswith("Dossier : Mon disque (")
        assert dialog.burn_button.isEnabled()

    def test_a_name_that_is_not_text_is_no_disc_to_burn(
        self, make_burn_dialog: Make, disc_folder: Path, iso_spy: Any
    ) -> None:
        try:
            (disc_folder / "BDMV" / "STREAM" / "\udcff.m2ts").write_bytes(bytes(2048))
        except (OSError, UnicodeError):  # Windows, macOS: the volume refuses such a name
            pytest.skip("the system refuses a name that is not text")
        dialog = make_burn_dialog(path=disc_folder)
        assert "ne peut pas être écrit dans l'image" in dialog.obstacle()
        assert not dialog.burn_button.isEnabled() and not dialog.start()
        assert iso_spy.builds == []

    def test_a_folder_without_bdmv_is_no_disc_to_burn(
        self, make_burn_dialog: Make, tmp_path: Path, iso_spy: Any, left: Left
    ) -> None:
        empty = tmp_path / "vide"
        empty.mkdir()
        dialog = make_burn_dialog(path=empty)
        message = f"« {empty} » ne contient pas de dossier BDMV."
        assert dialog.obstacle() == message
        assert not dialog.burn_button.isEnabled() and dialog.burn_button.toolTip() == message
        assert not dialog.start() and not dialog.is_running()
        assert iso_spy.builds == [] and left(empty) == []

    def test_a_folder_that_cannot_be_read_is_no_disc_to_burn(
        self,
        make_burn_dialog: Make,
        disc_folder: Path,
        iso_spy: Any,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        def unreadable(folder: Path) -> Any:
            raise PermissionError(13, "Permission denied")

        monkeypatch.setattr(folder_image, "measure", unreadable)
        dialog = make_burn_dialog(path=disc_folder)
        assert (
            dialog.obstacle()
            == f"Le dossier « {disc_folder} » ne peut pas être lu : Permission denied"
        )
        assert not dialog.burn_button.isEnabled() and not dialog.start()
        assert iso_spy.builds == []

    def test_a_folder_does_not_go_to_the_tool_of_the_system(
        self, make_burn_dialog: Make, disc_folder: Path, iso_spy: Any
    ) -> None:
        dialog = make_burn_dialog(path=disc_folder)
        assert dialog.drive() is not None and dialog.burn_button.isEnabled()
        assert not dialog.system_button.isEnabled()
        assert "un dossier ne peut pas lui être confié d'ici" in dialog.system_button.toolTip()
        assert "bdstyler-cli burn --system-tool" in dialog.system_button.toolTip()
        assert not dialog.use_system_tool()  # the fixture fails the test if the tool is looked up
        assert iso_spy.builds == []

    def test_a_disc_that_is_too_small_for_the_files_is_no_disc_for_it(
        self, make_burn_dialog: Make, disc_folder: Path, burning: SimpleNamespace, iso_spy: Any
    ) -> None:
        dialog = make_burn_dialog(burning.blank(capacity=100), path=disc_folder)
        assert dialog.obstacle() == "L'image (0 Mo) ne tient pas sur le disque (0 Mo)."
        assert not dialog.burn_button.isEnabled() and not dialog.start()
        assert iso_spy.builds == []


# --------------------------------------------------------------------------- #
class TestBurningAFolder:
    def test_it_is_written_as_an_image_then_burned_checked_and_the_image_erased(
        self,
        make_burn_dialog: Make,
        disc_folder: Path,
        burning: SimpleNamespace,
        iso_spy: Any,
        left: Left,
    ) -> None:
        drive = burning.blank()
        dialog = make_burn_dialog(drive, path=disc_folder)
        burned: list[BurnReport] = []
        dialog.burned.connect(burned.append)
        dialog.burn_button.click()
        assert dialog.wait()

        assert len(iso_spy.builds) == 1 and iso_spy.builds[0].name == "MON_DISQUE.iso"
        assert iso_spy.builds[0].parent.parent == disc_folder.parent  # beside the folder
        assert drive.image == iso_spy.written[0] and drive.finalized and drive.ejected
        report = dialog.report
        assert report is not None and burned == [report]
        assert report.verified is True and report.size == len(iso_spy.written[0])
        lines = dialog.result_label.text().splitlines()
        assert lines[0] == "✓  Disque gravé et vérifié : il est identique à l'image."
        assert "bdstyler-image" not in dialog.result_label.text()
        assert dialog.step_label.text() == "Terminé."
        assert dialog.progress_bar.value() == dialog.progress_bar.maximum()
        assert dialog.windowTitle() == "Graver le disque — Mon disque"
        assert left(disc_folder) == []  # the image is gone, and so is its directory
        assert sorted(path.name for path in disc_folder.parent.iterdir()) == [
            "Mon disque",
            "film.iso",
        ]

    def test_the_log_tells_the_image_then_the_burn(
        self, make_burn_dialog: Make, disc_folder: Path, iso_spy: Any
    ) -> None:
        dialog = make_burn_dialog(path=disc_folder)
        dialog.burn_button.click()
        assert dialog.wait()
        log = dialog.log_view.toPlainText()
        assert f"Gravure lancée : {disc_folder} sur S: — BDSTYLER SIMULATED 0" in log
        steps = ["Écriture de l'image ISO", "Image ISO terminée", "Préparation du graveur…"]
        positions = [log.index(step) for step in steps]
        assert positions == sorted(positions), log

    def test_the_image_exists_while_it_burns_and_is_the_one_that_burns(
        self,
        make_burn_dialog: Make,
        disc_folder: Path,
        burning: SimpleNamespace,
        iso_spy: Any,
        left: Left,
        pump: Pump,
    ) -> None:
        drive = burning.blank(seconds_per_megabyte=2.0)
        dialog = make_burn_dialog(drive, path=disc_folder)
        dialog.burn_button.click()
        pump(lambda: dialog.step_label.text().startswith("Gravure :"), 10.0)
        (directory,) = left(disc_folder)  # the image is there while the disc is written
        assert directory.name.startswith("bdstyler-image-")
        assert [path.name for path in directory.glob("*.iso")] == ["MON_DISQUE.iso"]
        dialog.request_cancel()
        assert dialog.wait()
        assert left(disc_folder) == []

    def test_while_the_image_is_written_only_stopping_is_offered(
        self, make_burn_dialog: Make, disc_folder: Path, held: Any, pump: Pump
    ) -> None:
        dialog = make_burn_dialog(path=disc_folder)
        dialog.burn_button.click()
        pump(held.reached.is_set, 10.0)
        assert dialog.is_running() and not dialog.is_looking()
        assert dialog.progress_box.isVisible() and not dialog.burn_button.isVisible()
        assert dialog.cancel_button.isVisible() and dialog.cancel_button.isEnabled()
        for widget in (dialog.drive_combo, dialog.speed_combo, dialog.system_button):
            assert not widget.isEnabled()
        assert not dialog.start() and not dialog.close_button.isEnabled()
        held.release.set()
        assert dialog.wait()
        assert dialog.result_label.text().startswith("✓  Disque gravé et vérifié")

    def test_the_options_of_the_dialog_reach_the_burn(
        self, make_burn_dialog: Make, disc_folder: Path, burning: SimpleNamespace, iso_spy: Any
    ) -> None:
        drive = burning.blank()
        dialog = make_burn_dialog(drive, path=disc_folder)
        dialog.verify_check.setChecked(False)
        dialog.eject_check.setChecked(False)
        dialog.burn_button.click()
        assert dialog.wait()
        assert dialog.result_label.text().startswith("✓  Disque gravé (non vérifié).")
        assert not drive.ejected and drive.image == iso_spy.written[0]

    def test_another_disc_is_burned_from_a_new_image(
        self,
        make_burn_dialog: Make,
        disc_folder: Path,
        burning: SimpleNamespace,
        iso_spy: Any,
        left: Left,
    ) -> None:
        drive = burning.blank()
        dialog = make_burn_dialog(drive, path=disc_folder)
        dialog.eject_check.setChecked(False)
        assert dialog.start() and dialog.wait()
        assert left(disc_folder) == []  # nothing waits, between two discs, for the next
        drive.new_disc()
        dialog.look()
        assert dialog.wait()
        assert (
            dialog.burn_button.text() == "Graver un autre disque" and dialog.burn_button.isEnabled()
        )
        assert dialog.start() and dialog.wait()
        assert len(iso_spy.builds) == 2
        assert drive.image == iso_spy.written[1]
        assert dialog.result_label.text().startswith("✓  Disque gravé et vérifié")
        assert left(disc_folder) == []

    def test_what_changed_in_the_folder_between_two_discs_is_in_the_second_one(
        self, make_burn_dialog: Make, disc_folder: Path, burning: SimpleNamespace, iso_spy: Any
    ) -> None:
        drive = burning.blank()
        dialog = make_burn_dialog(drive, path=disc_folder)
        dialog.eject_check.setChecked(False)
        assert dialog.start() and dialog.wait()
        (disc_folder / "BDMV" / "STREAM" / "00002.m2ts").write_bytes(b"\x01" * 100_000)
        drive.new_disc()
        dialog.look()
        assert dialog.wait() and dialog.start() and dialog.wait()
        assert len(iso_spy.written[1]) > len(iso_spy.written[0])
        assert drive.image == iso_spy.written[1]

    def test_the_settings_of_the_user_are_kept_as_for_an_image(
        self, make_burn_dialog: Make, disc_folder: Path, tmp_path: Path, iso_spy: Any
    ) -> None:
        from bdstyler.core.settings import SettingsStore

        store = SettingsStore(tmp_path / "config" / "settings.json", environ={"PATH": ""})
        dialog = make_burn_dialog(path=disc_folder, settings=store)
        dialog.eject_check.setChecked(False)
        assert dialog.start() and dialog.wait()
        assert store.settings.burn_drive is not None and store.settings.burn_eject is False


# --------------------------------------------------------------------------- #
class TestWhatEndsTheBurnOfAFolder:
    def test_a_stop_while_the_image_is_written_burns_nothing_and_erases_it(
        self,
        make_burn_dialog: Make,
        disc_folder: Path,
        burning: SimpleNamespace,
        held: Any,
        left: Left,
        pump: Pump,
    ) -> None:
        drive = burning.blank()
        dialog = make_burn_dialog(drive, path=disc_folder)
        dialog.burn_button.click()
        pump(held.reached.is_set, 10.0)
        dialog.request_cancel()
        assert not dialog.cancel_button.isEnabled()
        held.release.set()
        assert dialog.wait()
        assert dialog.result_label.text() == (
            "■  Gravure annulée avant d'écrire : le disque n'a pas été touché."
        )
        assert dialog.step_label.text() == "Arrêté."
        assert not burning.writes(drive) and not any(drive.image)
        assert not drive.finalized and left(disc_folder) == []
        assert dialog.burn_button.isVisible() and dialog.close_button.isEnabled()

    def test_closing_while_the_image_is_written_asks_to_stop_and_waits_for_the_end(
        self,
        make_burn_dialog: Make,
        disc_folder: Path,
        held: Any,
        left: Left,
        pump: Pump,
    ) -> None:
        dialog = make_burn_dialog(path=disc_folder)
        asked: list[bool] = []
        dialog.confirm_cancel = lambda: asked.append(True) or True
        dialog.burn_button.click()
        pump(held.reached.is_set, 10.0)
        dialog.reject()  # Esc: it stops the burn, and the dialog stays until it has ended
        assert asked == [True] and dialog.isVisible() and dialog.is_running()
        assert not dialog.close()  # the window cannot be closed under the burn either
        assert dialog.isVisible()
        held.release.set()
        assert dialog.wait()
        assert dialog.result_label.text().startswith("■  Gravure annulée avant d'écrire")
        assert left(disc_folder) == []
        dialog.reject()  # the burn is over: now it closes
        assert not dialog.isVisible()

    def test_a_failure_of_the_image_is_said_and_nothing_stays(
        self,
        make_burn_dialog: Make,
        disc_folder: Path,
        burning: SimpleNamespace,
        iso_spy: Any,
        left: Left,
    ) -> None:
        drive = burning.blank()
        iso_spy.error = BackendError("Écriture impossible : le disque est plein")
        dialog = make_burn_dialog(drive, path=disc_folder)
        dialog.burn_button.click()
        assert dialog.wait()
        assert dialog.result_label.text() == "✗  Écriture impossible : le disque est plein"
        assert dialog.step_label.text() == "Échec."
        assert not burning.writes(drive) and left(disc_folder) == []
        # and the next try, once the fault is gone, is a whole burn
        iso_spy.error = None
        dialog.look()
        assert dialog.wait() and dialog.start() and dialog.wait()
        assert dialog.result_label.text().startswith("✓  Disque gravé et vérifié")
        assert left(disc_folder) == []

    def test_no_room_for_the_image_is_said_and_nothing_is_written(
        self,
        make_burn_dialog: Make,
        disc_folder: Path,
        burning: SimpleNamespace,
        iso_spy: Any,
        left: Left,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        drive = burning.blank()
        dialog = make_burn_dialog(drive, path=disc_folder)
        monkeypatch.setattr(folder_image, "_free", lambda place: 0)
        dialog.burn_button.click()
        assert dialog.wait()
        text = dialog.result_label.text()
        assert text.startswith(
            "✗  Pas assez de place pour l'image du disque : il en faut au moins "
        )
        assert iso_spy.builds == [] and not burning.writes(drive) and left(disc_folder) == []

    def test_a_failure_of_the_burn_erases_the_image_too(
        self,
        make_burn_dialog: Make,
        disc_folder: Path,
        burning: SimpleNamespace,
        iso_spy: Any,
        left: Left,
    ) -> None:
        drive = burning.blank(fail_write_at=10)
        dialog = make_burn_dialog(drive, path=disc_folder)
        dialog.burn_button.click()
        assert dialog.wait()
        assert dialog.result_label.text().startswith("✗  ")
        assert dialog.step_label.text() == "Échec."
        assert len(iso_spy.builds) == 1 and left(disc_folder) == []

    def test_a_defect_of_the_burn_erases_the_image_too(
        self,
        make_burn_dialog: Make,
        disc_folder: Path,
        burning: SimpleNamespace,
        iso_spy: Any,
        left: Left,
    ) -> None:
        dialog = make_burn_dialog(backend=burning.Broken(), path=disc_folder)
        dialog.burn_button.click()
        assert dialog.wait()
        assert dialog.result_label.text().startswith("✗  Erreur interne pendant la gravure")
        assert len(iso_spy.builds) == 1 and left(disc_folder) == []

    def test_an_image_that_cannot_be_erased_is_left_to_the_user_and_said(
        self,
        make_burn_dialog: Make,
        disc_folder: Path,
        iso_spy: Any,
        left: Left,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        erase = folder_image.remove_tree

        def held_by_another_program(path: Path) -> None:
            raise PermissionError(13, "Accès refusé")

        dialog = make_burn_dialog(path=disc_folder)
        monkeypatch.setattr(folder_image, "remove_tree", held_by_another_program)
        dialog.burn_button.click()
        assert dialog.wait()
        (directory,) = left(disc_folder)
        lines = dialog.result_label.text().splitlines()
        assert lines[0].startswith("✓  Disque gravé et vérifié")
        assert lines[-1] == (
            f"L'image temporaire n'a pas pu être effacée : effacez « {directory} » vous-même."
        )
        assert lines[-1] in dialog.log_view.toPlainText()
        erase(directory)  # the test's own cleaning


# --------------------------------------------------------------------------- #
class TestARewritableDiscAndAFolder:
    """The question comes before the minutes that the image takes, so the worker looks at the disc
    again once the image is written: another disc is not the one that the user agreed to erase."""

    def test_the_question_is_asked_before_the_image_is_written(
        self,
        make_burn_dialog: Make,
        disc_folder: Path,
        burning: SimpleNamespace,
        iso_spy: Any,
        left: Left,
    ) -> None:
        drive = burning.used()
        asked: list[tuple[Disc, int]] = []

        def confirm(disc: Disc) -> bool:
            asked.append((disc, len(iso_spy.builds)))
            return len(asked) == 2

        dialog = make_burn_dialog(drive, path=disc_folder, confirm_overwrite=confirm)
        assert dialog.disc_label.text() == USED
        assert not dialog.start()  # "no": the image is not even written
        assert iso_spy.builds == [] and left(disc_folder) == []
        assert bytes(drive.image[:2048]) == b"\x5a" * 2048
        dialog.look()
        assert dialog.wait()
        assert dialog.start() and dialog.wait()  # "yes"
        assert [(disc.state, builds) for disc, builds in asked] == [(DiscState.OVERWRITABLE, 0)] * 2
        assert dialog.result_label.text().startswith("✓  Disque gravé et vérifié")
        assert drive.image[: len(iso_spy.written[0])] == iso_spy.written[0]
        assert left(disc_folder) == []

    @pytest.mark.parametrize(
        "other",
        [
            pytest.param({"media_id": ("TAIYO", "YDN", 0)}, id="another BD-RE"),
            pytest.param({"formatted_blocks": 11_000_000}, id="a smaller one"),
        ],
    )
    def test_another_disc_than_the_one_agreed_to_is_not_erased(
        self,
        make_burn_dialog: Make,
        disc_folder: Path,
        burning: SimpleNamespace,
        iso_spy: Any,
        left: Left,
        other: dict[str, Any],
    ) -> None:
        machine = burning.Machine(burning.used())
        replaced = burning.used(**other)
        held_before = bytes(replaced.image)

        def swap() -> None:  # the user changes the disc while the image is written
            machine.drives[0] = replaced

        iso_spy.before = swap
        dialog = make_burn_dialog(machine, path=disc_folder, confirm_overwrite=lambda disc: True)
        dialog.burn_button.click()
        assert dialog.wait()
        assert dialog.result_label.text() == (
            "✗  Le disque du graveur n'est plus celui dont vous avez accepté l'effacement "
            "pendant la préparation de l'image : rien n'a été écrit. Recommencez la gravure."
        )
        assert len(iso_spy.builds) == 1 and left(disc_folder) == []
        assert not burning.writes(replaced) and bytes(replaced.image) == held_before
        assert not replaced.finalized

    def test_a_blank_disc_put_in_its_place_is_not_burned_either(
        self,
        make_burn_dialog: Make,
        disc_folder: Path,
        burning: SimpleNamespace,
        iso_spy: Any,
        left: Left,
    ) -> None:
        machine = burning.Machine(burning.used())
        replaced = burning.blank()
        iso_spy.before = lambda: machine.drives.__setitem__(0, replaced)
        dialog = make_burn_dialog(machine, path=disc_folder, confirm_overwrite=lambda disc: True)
        dialog.burn_button.click()
        assert dialog.wait()
        assert dialog.result_label.text().startswith("✗  Le disque du graveur n'est plus celui")
        assert not burning.writes(replaced) and left(disc_folder) == []

    def test_the_same_disc_is_burned_as_agreed(
        self,
        make_burn_dialog: Make,
        disc_folder: Path,
        burning: SimpleNamespace,
        iso_spy: Any,
    ) -> None:
        drive = burning.used()
        dialog = make_burn_dialog(drive, path=disc_folder, confirm_overwrite=lambda disc: True)
        dialog.burn_button.click()
        assert dialog.wait()
        assert dialog.result_label.text().startswith("✓  Disque gravé et vérifié")
        assert drive.image[: len(iso_spy.written[0])] == iso_spy.written[0]

    def test_an_image_burned_on_a_disc_that_holds_data_is_asked_for_the_same_way(
        self,
        make_burn_dialog: Make,
        image: Path,
        burning: SimpleNamespace,
    ) -> None:
        # no image to write for an ISO: the disc is not looked at a second time
        drive = burning.used()
        dialog = make_burn_dialog(drive, confirm_overwrite=lambda disc: True)
        dialog.burn_button.click()
        assert dialog.wait()
        assert dialog.result_label.text().startswith("✓  Disque gravé et vérifié")


# --------------------------------------------------------------------------- #
class Backend:
    """A burning backend of its own, to see what the worker asks of it."""

    def __init__(self, disc: Disc, *, later: Disc | None = None) -> None:
        self.disc_now = disc
        self.later = later
        self.looks = 0
        self.burned: list[tuple[Path, bool]] = []
        self.progress: list[tuple[str, float]] = []

    def drives(self) -> list[Any]:
        return []

    def disc(self, drive: Any) -> Disc:
        self.looks += 1
        return self.later or self.disc_now

    def burn(
        self, image: Path, drive: Any, options: BurnOptions, context: TaskContext | None = None
    ) -> BurnReport:
        assert context is not None
        self.burned.append((image, image.exists()))
        context.report("Gravure : début", 0.0)
        context.report("Gravure : fin", 1.0)
        return BurnReport(drive, image.stat().st_size, 1.0, 1.0, verified=True)


class FakeIso:
    """An image maker that reports its progress in steps."""

    name = "fake"

    def __init__(self, error: BaseException | None = None, *, stoppable: bool = False) -> None:
        self.error = error
        self.stoppable = stoppable

    def missing_requirements(self) -> list[str]:
        return []

    def build(self, folder: Path, label: str, out_iso: Path, **options: Any) -> Any:
        from bdstyler.encoders.iso import IsoResult

        progress = options["progress"]
        progress("Écriture", 0.0)
        out_iso.write_bytes(bytes(4096))
        if self.stoppable and options["cancel"]():
            raise OperationCancelled
        if self.error is not None:
            raise self.error
        progress("Écriture", 1.0)
        return IsoResult(out_iso, 4096, 2, 1, 1, "0" * 64, False)


def run_worker(
    qapp: QApplication,
    backend: Backend,
    source: Path | TemporaryImage,
    options: BurnOptions,
    *,
    confirmed: Disc | None = None,
    stop_first: bool = False,
) -> dict[str, list[Any]]:
    """Runs a worker to its end; what it said, by signal."""
    drive = burn_workers.Drive("sim:0", "SIM", "S:")
    worker = BurnWorker(backend, source, drive, options, confirmed=confirmed)
    said: dict[str, list[Any]] = {
        name: [] for name in ("progressed", "succeeded", "failed", "stopped", "crashed")
    }
    for name in said:
        getattr(worker, name).connect(lambda *args, name=name: said[name].append(args))
    if stop_first:
        worker.cancel()
    worker.start()
    assert worker.wait(20_000)
    qapp.processEvents()
    return said


BLANK = Disc(DiscState.BLANK, "BD-R", 25_000_000_000, "SIM")
ERASES = Disc(
    DiscState.OVERWRITABLE, "BD-RE", 25_000_000_000, "SIM", rewritable=True, label="PHOTOS"
)


class TestTheWorker:
    @pytest.fixture
    def folder(self, disc_folder: Path) -> TemporaryImage:
        return TemporaryImage(disc_folder, FakeIso())  # type: ignore[arg-type]

    def test_the_image_is_the_first_part_of_the_progress_and_is_what_burns(
        self, qapp: QApplication, folder: TemporaryImage
    ) -> None:
        backend = Backend(BLANK)
        said = run_worker(qapp, backend, folder, BurnOptions())
        assert len(said["succeeded"]) == 1 and not said["failed"] and not said["crashed"]
        fractions = [(message, fraction) for message, fraction in said["progressed"]]
        build = [fraction for message, fraction in fractions if message == "Écriture"]
        burn = [fraction for message, fraction in fractions if message.startswith("Gravure")]
        assert build and max(build) == pytest.approx(BUILD_SHARE)
        assert burn == [pytest.approx(BUILD_SHARE), pytest.approx(1.0)]
        assert [fraction for _, fraction in fractions] == sorted(
            fraction for _, fraction in fractions
        )
        ((image, existed),) = backend.burned
        assert existed and image.name == "MON_DISQUE.iso" and folder.path == image

    def test_an_image_is_burned_as_it_is_with_all_the_progress(
        self, qapp: QApplication, image: Path
    ) -> None:
        backend = Backend(BLANK)
        said = run_worker(qapp, backend, image, BurnOptions(), confirmed=ERASES)
        assert backend.burned == [(image, True)] and backend.looks == 0
        assert [fraction for message, fraction in said["progressed"]] == [0.0, 1.0]

    def test_the_disc_is_not_looked_at_again_when_nothing_is_to_be_erased(
        self, qapp: QApplication, folder: TemporaryImage
    ) -> None:
        backend = Backend(BLANK)
        run_worker(qapp, backend, folder, BurnOptions())
        assert backend.looks == 0 and len(backend.burned) == 1

    def test_the_disc_agreed_to_is_looked_at_again_after_the_image(
        self, qapp: QApplication, folder: TemporaryImage
    ) -> None:
        backend = Backend(ERASES)
        said = run_worker(qapp, backend, folder, BurnOptions(overwrite=True), confirmed=ERASES)
        assert backend.looks == 1 and len(said["succeeded"]) == 1

    def test_the_speeds_and_what_the_drive_says_are_not_what_makes_a_disc_another(
        self, qapp: QApplication, folder: TemporaryImage
    ) -> None:
        from dataclasses import replace

        backend = Backend(replace(ERASES, speeds=(17984,), detail="prêt"))
        said = run_worker(qapp, backend, folder, BurnOptions(overwrite=True), confirmed=ERASES)
        assert len(said["succeeded"]) == 1

    @pytest.mark.parametrize(
        "other",
        [
            BLANK,
            Disc(DiscState.NO_DISC),
            Disc(DiscState.NOT_READY),
            Disc(
                DiscState.OVERWRITABLE,
                "BD-RE",
                25_000_000_000,
                "SIM",
                rewritable=True,
                label="TAXES",
            ),
            Disc(
                DiscState.OVERWRITABLE,
                "BD-RE",
                25_000_000_000,
                "OTHER",
                rewritable=True,
                label="PHOTOS",
            ),
            Disc(
                DiscState.OVERWRITABLE,
                "BD-RE",
                23_000_000_000,
                "SIM",
                rewritable=True,
                label="PHOTOS",
            ),
            Disc(DiscState.OVERWRITABLE, "BD-RE", 25_000_000_000, "SIM", rewritable=True),
        ],
        ids=["blank", "none", "not ready", "label", "media", "capacity", "no label"],
    )
    def test_another_disc_stops_the_burn_before_anything_is_written(
        self, qapp: QApplication, folder: TemporaryImage, other: Disc
    ) -> None:
        backend = Backend(ERASES, later=other)
        said = run_worker(qapp, backend, folder, BurnOptions(overwrite=True), confirmed=ERASES)
        assert backend.burned == [] and not said["succeeded"]
        ((message, written),) = said["failed"]
        assert message.startswith("Le disque du graveur n'est plus celui dont vous avez accepté")
        assert written is False
        assert folder.path is not None and folder.path.exists()  # its owner erases it
        folder.remove()
        assert folder.path is None

    def test_a_stop_while_the_image_is_written_burns_nothing_and_leaves_no_image(
        self, qapp: QApplication, disc_folder: Path
    ) -> None:
        folder = TemporaryImage(disc_folder, FakeIso(stoppable=True))  # type: ignore[arg-type]
        backend = Backend(BLANK)
        said = run_worker(qapp, backend, folder, BurnOptions(), stop_first=True)
        ((stop,),) = said["stopped"]
        assert isinstance(stop, BurnCancelled) and stop.written is False
        assert backend.burned == [] and folder.path is None  # the build erased what it wrote
        assert not said["succeeded"] and not said["failed"]
        assert not list(disc_folder.parent.glob("bdstyler-image-*"))

    def test_a_stop_that_comes_once_the_image_is_written_burns_nothing_either(
        self, qapp: QApplication, folder: TemporaryImage
    ) -> None:
        # an image maker that does not look at the stop: the worker does, before the burn
        backend = Backend(BLANK)
        said = run_worker(qapp, backend, folder, BurnOptions(), stop_first=True)
        ((stop,),) = said["stopped"]
        assert isinstance(stop, BurnCancelled) and stop.written is False
        assert backend.burned == [] and not said["succeeded"] and not said["failed"]
        assert folder.path is not None and folder.path.exists()  # its owner erases it
        folder.remove()
        assert folder.path is None

    def test_a_failure_of_the_image_is_a_failure_of_the_burn_that_wrote_nothing(
        self, qapp: QApplication, disc_folder: Path
    ) -> None:
        folder = TemporaryImage(disc_folder, FakeIso(BackendError("disque plein")))  # type: ignore[arg-type]
        backend = Backend(BLANK)
        said = run_worker(qapp, backend, folder, BurnOptions())
        assert said["failed"] == [("disque plein", False)] and backend.burned == []
        assert folder.path is None and not list(disc_folder.parent.glob("bdstyler-image-*"))

    def test_a_defect_of_the_image_maker_is_reported_as_one(
        self, qapp: QApplication, disc_folder: Path
    ) -> None:
        folder = TemporaryImage(disc_folder, FakeIso(RuntimeError("défaut")))  # type: ignore[arg-type]
        said = run_worker(qapp, Backend(BLANK), folder, BurnOptions())
        ((details,),) = said["crashed"]
        assert "RuntimeError: défaut" in details
        assert not list(disc_folder.parent.glob("bdstyler-image-*"))

    def test_a_disc_that_cannot_be_looked_at_again_fails_the_burn(
        self, qapp: QApplication, folder: TemporaryImage
    ) -> None:
        from bdstyler.burn import BurnError

        class Blind(Backend):
            def disc(self, drive: Any) -> Disc:
                raise BurnError("Le graveur ne répond plus.")

        backend = Blind(ERASES)
        said = run_worker(qapp, backend, folder, BurnOptions(overwrite=True), confirmed=ERASES)
        assert said["failed"] == [("Le graveur ne répond plus.", False)]
        assert backend.burned == []
