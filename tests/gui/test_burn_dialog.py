"""The "Burn the disc" dialog: the drives, the disc, the options, the burn, the stop.

The drives are simulated (``bdstyler.burn.simulator``) but the engine and the dialog are the
real ones: a real worker thread, real signals between threads, a real look at the drive in a
thread of its own.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Iterator
from dataclasses import replace
from pathlib import Path

import pytest
import shiboken6
from PySide6.QtWidgets import QApplication, QMessageBox, QWidget

from bdstyler.burn import BurnOptions, BurnReport, Disc, DiscState, Drive
from bdstyler.burn.engine import MmcBackend
from bdstyler.burn.scsi import TransportError
from bdstyler.burn.simulator import SimulatedDrive
from bdstyler.burn.system_tool import BurnTool
from bdstyler.gui import burn_dialog
from bdstyler.gui.burn_dialog import BurnDialog, Look, Sight, look_at
from bdstyler.gui.qt_utils import tone
from bdstyler.tasks import TaskContext

BURN_TOOL = BurnTool("Graveur d'essai", Path("graveur"), ("{image}",))
HANDED_OVER = "Gravure confiée à « Graveur d'essai ». Dans sa fenêtre, choisissez le graveur"
BLANK = "BD-R vierge, 25,0 Go (BDSTYL-SIM-000)"
LETTERS = "STUV"


class Machine:
    """A machine and its burners, ``S:``, ``T:``… — simulated drives that a test can change
    (a disc that is put in), swap (a new blank disc) or take away (a drive unplugged)."""

    def __init__(self, *drives: SimulatedDrive) -> None:
        self.drives = list(drives)
        #: A drive that the system refuses to open, by its number.
        self.refused: dict[int, TransportError] = {}

    def backend(self) -> MmcBackend:
        return MmcBackend(self._list, self._open)

    def _list(self) -> list[Drive]:
        return [self.drive(number) for number in range(len(self.drives))]

    @staticmethod
    def drive(number: int) -> Drive:
        return Drive(f"sim:{number}", f"BDSTYLER SIMULATED {number}", f"{LETTERS[number]}:")

    def _open(self, drive: Drive) -> SimulatedDrive:
        number = int(drive.address.removeprefix("sim:"))
        if number in self.refused:
            raise self.refused[number]
        simulated = self.drives[number]
        simulated.closed = False
        return simulated


class Broken:
    """A burning backend with a defect: what is asked of it raises something unexpected."""

    def __init__(self, *, looks: bool = True, rewritable: bool = False) -> None:
        self.looks = looks
        self.rewritable = rewritable

    def drives(self) -> list[Drive]:
        return [Machine.drive(0)]

    def disc(self, drive: Drive) -> Disc:
        if not self.looks:
            raise RuntimeError("défaut simulé du regard")
        kind = "BD-RE" if self.rewritable else "BD-R"
        return Disc(
            DiscState.BLANK,
            kind,
            25_025_314_816,
            "SIM",
            (17984, 8992),
            rewritable=self.rewritable,
        )

    def burn(
        self, image: Path, drive: Drive, options: BurnOptions, context: TaskContext | None = None
    ) -> BurnReport:
        raise RuntimeError("défaut simulé de la gravure")


def blank(**settings: object) -> SimulatedDrive:
    """A burner that holds a blank BD-R and makes nobody wait."""
    return SimulatedDrive(settle_polls=0, **settings)  # type: ignore[arg-type]


def rewritable(**settings: object) -> SimulatedDrive:
    """A burner that holds a BD-RE, empty unless ``data`` says otherwise."""
    return blank(profile=0x43, format_polls=0, **settings)


def used(**settings: object) -> SimulatedDrive:
    """A burner that holds a BD-RE with something on it."""
    return rewritable(data=bytearray(b"\x5a" * 2048 * 300), **settings)


def on_disc(image: Path) -> bytes:
    data = image.read_bytes()
    return data + bytes(-len(data) % 2048)


def process_until(condition: Callable[[], bool], timeout: float = 10.0) -> None:
    deadline = time.monotonic() + timeout
    while not condition():
        assert time.monotonic() < deadline, "timeout exceeded"
        QApplication.processEvents()
        time.sleep(0.005)


def items(combo: object) -> list[str]:
    return [combo.itemText(index) for index in range(combo.count())]  # type: ignore[attr-defined]


@pytest.fixture
def image(tmp_path: Path) -> Path:
    path = tmp_path / "film.iso"
    path.write_bytes(bytes(range(256)) * 8 * 300 + b"fin")  # 300 sectors and a little more
    return path


@pytest.fixture
def make_dialog(qapp: QApplication, image: Path) -> Iterator[Callable[..., BurnDialog]]:
    """Dialogs on a machine (or on a backend), shown, their first look made — and their burn
    ended when it started by itself."""
    created: list[BurnDialog] = []

    def make(
        machine: Machine | SimulatedDrive | None = None,
        *,
        backend: object = None,
        auto_start: bool = False,
        path: Path | None = None,
        confirm_overwrite: Callable[[Disc], bool] | None = None,
    ) -> BurnDialog:
        if isinstance(machine, SimulatedDrive):
            machine = Machine(machine)
        if backend is None:
            backend = (machine or Machine(blank())).backend()
        dialog = BurnDialog(path or image, backend=backend, auto_start=auto_start)  # type: ignore[arg-type]
        dialog.confirm_cancel = lambda: pytest.fail("confirmation inattendue")
        dialog.confirm_overwrite = confirm_overwrite or (
            lambda disc: pytest.fail("effacement demandé sans raison")
        )
        dialog.system_burner.find = lambda: pytest.fail("outil du système inattendu")
        created.append(dialog)
        dialog.show()
        assert dialog.wait()
        return dialog

    yield make
    for dialog in created:  # never a burn nor a look still running at the end of a test
        if not shiboken6.isValid(dialog):
            continue
        dialog.request_cancel()
        ended = dialog.wait()
        dialog.stop_looking(5.0)
        # Without a parent, the dialog would wait for the cyclic garbage collector, which can
        # run on the worker thread of a later test: Qt widgets die on their own thread, here.
        if ended:
            shiboken6.delete(dialog)


# --------------------------------------------------------------------------- #
class TestTheLook:
    def test_the_drives_and_the_disc_of_the_first_one(self) -> None:
        backend = Machine(blank(), SimulatedDrive(loaded=False)).backend()
        sight = look_at(backend, None, list_drives=True)
        assert sight.drives == (Machine.drive(0), Machine.drive(1))
        assert sight.drive == Machine.drive(0) and sight.problem == ""
        assert sight.disc is not None and sight.disc.state is DiscState.BLANK

    def test_the_disc_of_the_drive_that_is_asked(self) -> None:
        backend = Machine(blank(), SimulatedDrive(loaded=False)).backend()
        sight = look_at(backend, Machine.drive(1), list_drives=False)
        assert sight.drives is None and sight.drive == Machine.drive(1)
        assert sight.disc == Disc(DiscState.NO_DISC)

    def test_a_drive_that_has_gone_leaves_the_first_one(self) -> None:
        backend = Machine(blank()).backend()
        sight = look_at(backend, Machine.drive(3), list_drives=True)
        assert sight.drive == Machine.drive(0) and sight.disc is not None

    def test_a_machine_without_a_drive(self) -> None:
        assert look_at(Machine().backend(), None, list_drives=True) == Sight((), None, None)

    def test_a_drive_that_cannot_be_asked_says_why(self) -> None:
        machine = Machine(blank())
        machine.refused[0] = TransportError("refusé", denied=True)
        sight = look_at(machine.backend(), None, list_drives=True)
        assert sight.disc is None and sight.drive == Machine.drive(0)
        assert sight.problem.startswith("Le système refuse l'accès au graveur « S: — BDSTYLER")

    def test_a_defect_is_an_answer_too(self) -> None:
        sight = look_at(Broken(looks=False), None, list_drives=True)
        assert sight.disc is None
        assert sight.problem == (
            "Erreur interne en interrogeant le graveur (détails dans le journal)."
        )

    def test_it_is_made_in_a_thread_of_its_own(self) -> None:
        look = Look(Machine(blank()).backend(), None, list_drives=True)
        look.join(10.0)
        assert look.sight is not None and look.sight.drive == Machine.drive(0)


# --------------------------------------------------------------------------- #
class TestTheDrive:
    def test_the_drive_and_its_blank_disc_are_shown(
        self, make_dialog: Callable[..., BurnDialog], image: Path
    ) -> None:
        dialog = make_dialog()
        assert dialog.windowTitle() == "Graver le disque — film.iso"
        assert dialog.image_label.text() == "Image : film.iso (1 Mo)"
        assert dialog.image_label.toolTip() == str(image)
        assert items(dialog.drive_combo) == ["S: — BDSTYLER SIMULATED 0"]
        assert dialog.drive() == Machine.drive(0)
        assert dialog.disc_label.text() == BLANK
        disc = dialog.disc()
        assert disc is not None and disc.ready
        assert items(dialog.speed_combo) == ["Automatique (4×)", "6×", "4×", "2×"]
        assert dialog.speed_combo.currentIndex() == 0
        assert dialog.verify_check.isChecked() and dialog.eject_check.isChecked()
        assert dialog.options() == BurnOptions(speed=None, verify=True, eject=True)
        assert dialog.burn_button.isEnabled() and dialog.burn_button.text() == "Graver"
        assert dialog.obstacle() == "" and dialog.burn_button.toolTip() == ""
        assert not dialog.progress_box.isVisible() and not dialog.result_label.isVisible()
        assert not dialog.cancel_button.isVisible() and dialog.close_button.isEnabled()
        assert not dialog.is_running() and not dialog.is_looking()

    def test_nothing_is_looked_at_before_the_dialog_is_shown(
        self, qapp: QApplication, image: Path
    ) -> None:
        drive = blank()
        dialog = BurnDialog(image, backend=Machine(drive).backend())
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
        self, make_dialog: Callable[..., BurnDialog]
    ) -> None:
        machine = Machine()
        dialog = make_dialog(machine)
        assert dialog.drive() is None and items(dialog.drive_combo) == []
        assert dialog.disc_label.text() == (
            "Aucun graveur n'a été trouvé. Branchez-en un, puis cliquez sur « Actualiser »."
        )
        assert not dialog.burn_button.isEnabled()
        assert dialog.burn_button.toolTip() == "Aucun graveur n'a été trouvé."
        assert items(dialog.speed_combo) == ["Automatique"]
        machine.drives.append(blank())  # a burner is plugged in
        dialog.refresh_button.click()
        assert dialog.disc_label.text() == "Recherche des graveurs…"
        assert dialog.wait()
        assert items(dialog.drive_combo) == ["S: — BDSTYLER SIMULATED 0"]
        assert dialog.disc_label.text() == BLANK and dialog.burn_button.isEnabled()

    def test_a_disc_that_is_put_in_is_seen_by_itself(
        self, make_dialog: Callable[..., BurnDialog], monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(burn_dialog, "_LOOK_EVERY_MS", 20)
        drive = SimulatedDrive(loaded=False, settle_polls=0)
        dialog = make_dialog(drive)
        assert dialog.disc_label.text() == "Aucun disque dans le graveur."
        assert "color" in dialog.disc_label.styleSheet()  # what keeps from burning
        assert not dialog.burn_button.isEnabled()
        assert dialog.burn_button.toolTip() == "Aucun disque dans le graveur."
        assert items(dialog.speed_combo) == ["Automatique"]
        drive.loaded = True
        process_until(dialog.burn_button.isEnabled)  # without a click
        assert dialog.disc_label.text() == BLANK
        assert items(dialog.speed_combo) == ["Automatique (4×)", "6×", "4×", "2×"]

    def test_nothing_is_looked_at_once_the_dialog_is_closed(
        self, make_dialog: Callable[..., BurnDialog], monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(burn_dialog, "_LOOK_EVERY_MS", 20)
        drive = blank()
        dialog = make_dialog(drive)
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
                SimulatedDrive(profile=0x1A),
                "Le disque du graveur est un DVD+RW : il faut un BD-R vierge ou un BD-RE.",
            ),
            (SimulatedDrive(burner=False), "Ce lecteur ne grave pas les disques Blu-ray."),
            (
                SimulatedDrive(capacity=200),
                "L'image (1 Mo) ne tient pas sur le disque (0 Mo).",
            ),
        ],
    )
    def test_what_cannot_be_burned_says_why(
        self, make_dialog: Callable[..., BurnDialog], drive: SimulatedDrive, said: str
    ) -> None:
        dialog = make_dialog(drive)
        assert dialog.disc_label.text() == said
        assert not dialog.burn_button.isEnabled() and dialog.burn_button.toolTip() == said
        assert not dialog.start() and drive.image == b""

    def test_a_disc_already_burned_is_refused(
        self, make_dialog: Callable[..., BurnDialog], image: Path
    ) -> None:
        drive = blank()
        Machine(drive).backend().burn(image, Machine.drive(0), BurnOptions(eject=False))
        dialog = make_dialog(drive)
        assert dialog.disc_label.text() == (
            "Le disque du graveur est déjà gravé : il faut un BD-R vierge ou un BD-RE."
        )
        assert not dialog.burn_button.isEnabled()

    def test_a_drive_that_the_system_refuses_says_why(
        self, make_dialog: Callable[..., BurnDialog]
    ) -> None:
        machine = Machine(blank())
        machine.refused[0] = TransportError("occupé", in_use=True)
        dialog = make_dialog(machine)
        said = dialog.disc_label.text()
        assert said.startswith("Le graveur « S: — BDSTYLER SIMULATED 0 » est utilisé par un autre")
        assert not dialog.burn_button.isEnabled() and dialog.burn_button.toolTip() == said
        del machine.refused[0]  # the other program has left the drive
        dialog.look()
        assert dialog.wait() and dialog.burn_button.isEnabled()

    def test_a_defect_while_looking_is_said(self, make_dialog: Callable[..., BurnDialog]) -> None:
        dialog = make_dialog(backend=Broken(looks=False))
        assert dialog.disc_label.text() == (
            "Erreur interne en interrogeant le graveur (détails dans le journal)."
        )
        assert not dialog.burn_button.isEnabled()

    def test_the_disc_of_the_drive_that_is_chosen(
        self, make_dialog: Callable[..., BurnDialog]
    ) -> None:
        dialog = make_dialog(Machine(SimulatedDrive(loaded=False), blank()))
        assert items(dialog.drive_combo) == [
            "S: — BDSTYLER SIMULATED 0",
            "T: — BDSTYLER SIMULATED 1",
        ]
        assert dialog.disc_label.text() == "Aucun disque dans le graveur."
        dialog.drive_combo.setCurrentIndex(1)
        assert dialog.disc_label.text() == "Examen du disque…"
        assert not dialog.burn_button.isEnabled()  # not before its disc is known
        assert dialog.burn_button.toolTip() == "Le disque du graveur n'a pas encore été examiné."
        assert dialog.wait()
        assert dialog.drive() == Machine.drive(1)
        assert dialog.disc_label.text() == BLANK and dialog.burn_button.isEnabled()

    def test_the_drive_chosen_stays_chosen_when_the_drives_are_listed_again(
        self, make_dialog: Callable[..., BurnDialog]
    ) -> None:
        machine = Machine(SimulatedDrive(loaded=False), blank())
        dialog = make_dialog(machine)
        dialog.drive_combo.setCurrentIndex(1)
        dialog.refresh_button.click()  # asked while the disc is looked at: it follows
        assert dialog.wait()
        assert dialog.drive() == Machine.drive(1) and dialog.disc_label.text() == BLANK
        machine.drives.pop()  # the second burner is unplugged
        dialog.refresh_button.click()
        assert dialog.wait()
        assert dialog.drive() == Machine.drive(0)
        assert dialog.disc_label.text() == "Aucun disque dans le graveur."

    def test_an_image_that_does_not_exist(
        self, make_dialog: Callable[..., BurnDialog], tmp_path: Path
    ) -> None:
        missing = tmp_path / "absente.iso"
        dialog = make_dialog(path=missing)
        assert dialog.disc_label.text() == BLANK
        assert not dialog.burn_button.isEnabled()
        assert dialog.burn_button.toolTip() == f"L'image « {missing} » est introuvable."


# --------------------------------------------------------------------------- #
class TestTheOptions:
    def test_the_burn_follows_them(
        self, make_dialog: Callable[..., BurnDialog], image: Path
    ) -> None:
        drive = blank()
        dialog = make_dialog(drive)
        dialog.speed_combo.setCurrentIndex(3)
        dialog.verify_check.setChecked(False)
        dialog.eject_check.setChecked(False)
        assert dialog.options() == BurnOptions(speed=8992, verify=False, eject=False)
        dialog.burn_button.click()
        assert dialog.wait()
        assert drive.image == on_disc(image) and drive.finalized and not drive.ejected
        assert drive.speeds_asked[0] == 8992
        assert not any(command[0] == 0x28 for command in drive.commands)  # nothing read again
        assert dialog.result_label.text().startswith("✓  Disque gravé (non vérifié).")
        assert "Le disque a été éjecté." not in dialog.result_label.text()
        assert "Vitesse : 2× — vérification : non — éjection : non" in (
            dialog.log_view.toPlainText()
        )

    def test_by_itself_the_speed_does_not_exceed_4x(
        self, make_dialog: Callable[..., BurnDialog]
    ) -> None:
        drive = blank()
        dialog = make_dialog(drive)
        dialog.burn_button.click()
        assert dialog.wait()
        assert drive.speeds_asked[0] == 17984
        assert "Vitesse : Automatique (4×) — vérification : oui — éjection : oui" in (
            dialog.log_view.toPlainText()
        )

    def test_the_speed_chosen_is_kept_for_the_next_disc(
        self, make_dialog: Callable[..., BurnDialog]
    ) -> None:
        machine = Machine(blank())
        dialog = make_dialog(machine)
        dialog.speed_combo.setCurrentIndex(3)
        dialog.look()
        assert dialog.wait()
        assert dialog.speed_combo.currentText() == "2×"  # the same disc, looked at again
        machine.drives[0].loaded = False  # the disc is taken out…
        dialog.look()
        assert dialog.wait()
        assert items(dialog.speed_combo) == ["Automatique"]
        machine.drives[0] = blank()  # …and another one put in
        dialog.look()
        assert dialog.wait()
        assert dialog.speed_combo.currentText() == "2×"
        assert dialog.options().speed == 8992
        dialog.speed_combo.setCurrentIndex(0)  # back to the automatic speed
        machine.drives[0] = blank(speeds=())  # a drive that announces no speed
        dialog.look()
        assert dialog.wait()
        assert items(dialog.speed_combo) == ["Automatique"] and dialog.options().speed is None


# --------------------------------------------------------------------------- #
class TestTheBurn:
    def test_a_disc_is_burned_checked_and_ejected(
        self, make_dialog: Callable[..., BurnDialog], image: Path
    ) -> None:
        drive = blank(seconds_per_megabyte=1.0)
        dialog = make_dialog(drive)
        burned: list[BurnReport] = []
        dialog.burned.connect(burned.append)
        dialog.burn_button.click()
        # while it burns: nothing can be changed, and only stopping is offered
        assert dialog.is_running() and not dialog.is_looking()
        assert dialog.progress_box.isVisible() and not dialog.burn_button.isVisible()
        assert dialog.cancel_button.isVisible() and dialog.cancel_button.isEnabled()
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
        process_until(lambda: dialog.step_label.text().startswith("Gravure :"))
        assert dialog.windowTitle().endswith(" % — Gravure de film.iso")
        assert dialog.time_label.text().startswith("Écoulé : ")
        assert dialog.wait()

        assert drive.image == on_disc(image) and drive.finalized and drive.ejected
        assert not drive.claimed and not drive.locked  # the drive is given back
        report = dialog.report
        assert report is not None and burned == [report]
        assert report.verified is True and report.closed and report.ejected
        assert report.size == image.stat().st_size
        assert dialog.result_label.isVisible()
        lines = dialog.result_label.text().splitlines()
        assert lines[0] == "✓  Disque gravé et vérifié : il est identique à l'image."
        assert lines[1].startswith("Durée : 0 min 0") and lines[2] == "Le disque a été éjecté."
        assert dialog.step_label.text() == "Terminé."
        assert dialog.progress_bar.value() == dialog.progress_bar.maximum()
        assert dialog.progress_bar.format() == "100,0 %"
        assert dialog.windowTitle() == "Graver le disque — film.iso"
        log = dialog.log_view.toPlainText()
        for said in (
            f"Gravure lancée : {image} sur S: — BDSTYLER SIMULATED 0",
            f"Disque : {BLANK}",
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
        self, make_dialog: Callable[..., BurnDialog]
    ) -> None:
        # the progress box, then the result, appear in a dialog that was shown without them
        dialog = make_dialog(blank(seconds_per_megabyte=1.0))
        box, result, buttons = dialog.progress_box, dialog.result_label, dialog.close_button

        def held() -> bool:
            # each has the room that it needs at its width, above the row of the buttons
            QApplication.processEvents()
            needs = [(box, box.layout().totalMinimumHeightForWidth(box.width()))]
            if result.isVisible():
                needs.append((result, result.heightForWidth(result.width())))
            return all(
                widget.height() >= least and widget.geometry().bottom() < buttons.geometry().top()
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
        process_until(lambda: dialog.step_label.text().startswith("Gravure :"))
        assert held()
        assert dialog.wait()
        assert result.isVisible() and held() and shrunk()

    def test_another_disc_is_burned_from_the_same_dialog(
        self, make_dialog: Callable[..., BurnDialog], image: Path
    ) -> None:
        machine = Machine(blank())
        dialog = make_dialog(machine)
        burned: list[BurnReport] = []
        dialog.burned.connect(burned.append)
        assert dialog.start() and dialog.wait()
        first = machine.drives[0]
        dialog.look()
        assert dialog.wait()
        assert dialog.disc_label.text() == "Aucun disque dans le graveur."  # it was ejected
        assert dialog.disc_label.styleSheet() == ""  # nothing went wrong: no color of an error
        machine.drives[0] = second = blank()
        dialog.look()
        assert dialog.wait()
        assert dialog.burn_button.isEnabled()
        dialog.burn_button.click()
        assert not dialog.result_label.isVisible()  # what was said of the first disc has gone
        assert dialog.wait()
        assert first.image == second.image == on_disc(image)
        assert len(burned) == 2 and dialog.report is burned[1]

    def test_a_disc_that_reads_back_differently_is_a_failure(
        self, make_dialog: Callable[..., BurnDialog]
    ) -> None:
        drive = blank(corrupt_sector=10)
        dialog = make_dialog(drive)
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
        self, make_dialog: Callable[..., BurnDialog]
    ) -> None:
        drive = blank(in_use=True)
        dialog = make_dialog(drive)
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
        self, make_dialog: Callable[..., BurnDialog], image: Path
    ) -> None:
        drive = blank(seconds_per_megabyte=2.0)
        dialog = make_dialog(drive)
        dialog.burn_button.click()
        process_until(lambda: dialog.step_label.text().startswith("Gravure :"))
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
        assert 0 < len(drive.image) < len(on_disc(image))
        assert not drive.claimed and not drive.locked and dialog.report is None
        assert "Arrêt demandé." in dialog.log_view.toPlainText()

    def test_closing_while_it_burns_asks_before_stopping(
        self, make_dialog: Callable[..., BurnDialog]
    ) -> None:
        drive = blank(seconds_per_megabyte=2.0)
        dialog = make_dialog(drive)
        answers = [False, False, True]
        asked: list[bool] = []

        def confirm() -> bool:
            asked.append(answers[len(asked)])
            return asked[-1]

        dialog.confirm_cancel = confirm
        dialog.burn_button.click()
        process_until(lambda: dialog.step_label.text().startswith("Gravure :"))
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
        self, make_dialog: Callable[..., BurnDialog]
    ) -> None:
        dialog = make_dialog(backend=Broken())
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
        self, make_dialog: Callable[..., BurnDialog], image: Path
    ) -> None:
        drive = rewritable(formatted=False)
        dialog = make_dialog(drive)
        assert dialog.disc_label.text() == (
            "BD-RE vierge, 24,2 Go, formaté avant la gravure (BDSTYL-SIM-000)"
        )
        assert dialog.burn_button.isEnabled()
        dialog.burn_button.click()  # the fixture fails the test if a question is asked
        assert dialog.wait()
        assert dialog.result_label.text().startswith("✓  Disque gravé et vérifié")
        assert drive.image[: len(on_disc(image))] == on_disc(image)
        assert len(drive.formats_asked) == 1

    def test_one_that_holds_data_is_erased_only_once_agreed(
        self, make_dialog: Callable[..., BurnDialog], image: Path
    ) -> None:
        drive = used()
        asked: list[Disc] = []
        answers = [False, True]

        def confirm(disc: Disc) -> bool:
            asked.append(disc)
            return answers[len(asked) - 1]

        dialog = make_dialog(drive, confirm_overwrite=confirm)
        assert dialog.disc_label.text() == USED
        assert dialog.disc_label.styleSheet() == f"color: {tone('warning')};"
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
        assert drive.image[: len(on_disc(image))] == on_disc(image)

    def test_after_a_burn_the_disc_just_burned_is_not_a_warning(
        self, make_dialog: Callable[..., BurnDialog]
    ) -> None:
        asked: list[Disc] = []

        def confirm(disc: Disc) -> bool:
            asked.append(disc)
            return False

        drive = rewritable()
        dialog = make_dialog(drive, confirm_overwrite=confirm)
        dialog.eject_check.setChecked(False)
        assert dialog.start() and dialog.wait()
        dialog.look()
        assert dialog.wait()
        assert dialog.disc_label.text() == USED  # the image of the test is no file system
        assert dialog.disc_label.styleSheet() == ""
        assert dialog.burn_button.text() == "Graver un autre disque"
        assert asked == []
        assert not dialog.start() and len(asked) == 1  # burning it again asks first

    def test_the_question_names_what_would_be_erased(
        self, make_dialog: Callable[..., BurnDialog], monkeypatch: pytest.MonkeyPatch
    ) -> None:
        dialog = make_dialog()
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
        self, make_dialog: Callable[..., BurnDialog], monkeypatch: pytest.MonkeyPatch
    ) -> None:
        drive = rewritable(seconds_per_megabyte=2.0)
        dialog = make_dialog(drive)
        questions: list[str] = []

        def question(*args: object) -> QMessageBox.StandardButton:
            questions.append(str(args[2]))
            return QMessageBox.StandardButton.Yes

        monkeypatch.setattr(burn_dialog.QMessageBox, "question", question)
        dialog.confirm_cancel = dialog._confirm_cancel_box
        dialog.burn_button.click()
        process_until(lambda: dialog.step_label.text().startswith("Gravure :"))
        dialog.reject()
        assert dialog.wait()
        assert questions == ["Arrêter la gravure ? Le disque devra être gravé à nouveau."]
        assert dialog.result_label.text() == (
            "■  Gravure interrompue : le disque est incomplet ; il peut être gravé à nouveau."
        )

    def test_a_defect_in_its_burn_does_not_call_it_lost(
        self, make_dialog: Callable[..., BurnDialog]
    ) -> None:
        dialog = make_dialog(backend=Broken(rewritable=True))
        dialog.burn_button.click()
        assert dialog.wait()
        assert dialog.result_label.text() == (
            "✗  Erreur interne pendant la gravure (détails dans le journal). Si l'écriture "
            "avait commencé, le disque est à graver à nouveau."
        )


# --------------------------------------------------------------------------- #
class TestAskedBeforeTheCompilation:
    def test_a_blank_disc_is_burned_at_once(
        self, make_dialog: Callable[..., BurnDialog], image: Path
    ) -> None:
        drive = blank()
        dialog = make_dialog(drive, auto_start=True)  # shown, and waited for
        assert drive.image == on_disc(image) and drive.finalized
        assert dialog.report is not None and dialog.isVisible()
        assert dialog.result_label.text().startswith("✓  Disque gravé et vérifié")

    def test_nothing_starts_without_a_disc_to_burn(
        self, make_dialog: Callable[..., BurnDialog]
    ) -> None:
        drive = SimulatedDrive(loaded=False, settle_polls=0)
        dialog = make_dialog(drive, auto_start=True)
        assert not dialog.is_running() and dialog.report is None
        drive.loaded = True  # a disc put in later is burned when the user says so
        dialog.look()
        assert dialog.wait()
        assert dialog.burn_button.isEnabled() and drive.image == b""

    def test_a_disc_that_would_be_erased_is_asked_for_first(
        self, make_dialog: Callable[..., BurnDialog], image: Path
    ) -> None:
        asked: list[Disc] = []

        def confirm(disc: Disc) -> bool:
            asked.append(disc)
            return False

        drive = used()
        dialog = make_dialog(drive, auto_start=True, confirm_overwrite=confirm)
        assert len(asked) == 1 and dialog.report is None and not dialog.is_running()
        assert dialog.burn_button.isEnabled()  # the user can still say yes
        dialog.confirm_overwrite = lambda disc: True
        dialog.burn_button.click()
        assert dialog.wait()
        assert drive.image[: len(on_disc(image))] == on_disc(image)

    def test_a_drive_that_examines_its_disc_is_waited_for(
        self, make_dialog: Callable[..., BurnDialog], image: Path
    ) -> None:
        drive = blank(loading_polls=1)
        dialog = make_dialog(drive, auto_start=True)
        assert dialog.disc_label.text() == (
            "Le graveur n'est pas prêt : il examine peut-être son disque."
        )
        assert not dialog.is_running() and drive.image == b""
        dialog.look()  # what the dialog does by itself every two seconds
        assert dialog.wait()
        assert drive.image == on_disc(image) and dialog.report is not None

    def test_a_machine_without_a_drive(self, make_dialog: Callable[..., BurnDialog]) -> None:
        machine = Machine()
        dialog = make_dialog(machine, auto_start=True)
        machine.drives.append(blank())
        dialog.refresh_button.click()
        assert dialog.wait()
        assert dialog.burn_button.isEnabled() and machine.drives[0].image == b""


# --------------------------------------------------------------------------- #
class TestTheToolOfTheSystem:
    def test_the_image_can_be_handed_to_it_instead(
        self, make_dialog: Callable[..., BurnDialog], image: Path
    ) -> None:
        drive = SimulatedDrive(profile=0x1A)  # a DVD+RW: not for BDStyler
        dialog = make_dialog(drive)
        handed: list[Path] = []
        dialog.system_burner.find = lambda: BURN_TOOL
        dialog.system_burner.start = lambda tool, path: handed.append(path)
        assert dialog.system_button.isEnabled()
        assert dialog.system_button.text() == "Outil du système…"
        dialog.system_button.click()
        assert handed == [image]
        assert dialog.result_label.isVisible()
        assert dialog.result_label.text().startswith(HANDED_OVER)
        assert dialog.isVisible() and drive.image == b""

    def test_without_such_a_tool_the_reason_is_said(
        self, make_dialog: Callable[..., BurnDialog]
    ) -> None:
        dialog = make_dialog()
        said: list[str] = []
        dialog.system_burner.find = lambda: None
        dialog.system_burner.report = said.append
        assert not dialog.use_system_tool()
        assert len(said) == 1 and said[0].startswith("Aucun ")
        assert not dialog.result_label.isVisible()
