"""The burn of a BD-R (``bdstyler.burn.engine``) on a simulated drive: what goes well, what a
drive or a disc refuses, what the drive of the trials did at its top speed, the stops, and an
image that the system does not give."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from bdstyler.burn import engine
from bdstyler.burn.engine import MmcBackend
from bdstyler.burn.job import (
    BurnCancelled,
    BurnError,
    BurnOptions,
    BurnReport,
    DiscState,
    Drive,
)
from bdstyler.burn.mmc import DiscStatus, Mmc, SessionState
from bdstyler.burn.scsi import TransportError
from bdstyler.burn.simulator import SimulatedClock, SimulatedDrive
from bdstyler.tasks import TaskContext

DRIVE = Drive("sim:0", "BDSTYLER SIMULATED BD-R", "S:")
KEPT = BurnOptions(eject=False)  # the disc stays in the drive, to be looked at


def padded(image: Path) -> bytes:
    """The image as a disc holds it: whole sectors, the last one completed with zeros."""
    data = image.read_bytes()
    return data + bytes(-len(data) % 2048)


class Burn:
    """One burn on a simulated drive, and what was told of it."""

    def __init__(
        self,
        drive: SimulatedDrive,
        image: Path,
        options: BurnOptions = KEPT,
        *,
        cancel: Callable[[], bool] | None = None,
        finalize: bool = True,
        appendable: bool = False,
    ) -> None:
        self.drive = drive
        self.messages: list[tuple[str, float]] = []
        self.report: BurnReport | None = None
        self.error: BurnError | None = None
        self.stop: BurnCancelled | None = None
        self.clock = SimulatedClock()
        context = TaskContext(
            progress=lambda message, fraction: self.messages.append((message, fraction)),
            cancel=cancel,
        )
        try:
            self.report = engine.burn(
                drive,
                image,
                DRIVE,
                options,
                context,
                finalize=finalize,
                appendable=appendable,
                sleep=self.clock.sleep,
                clock=self.clock,
            )
        except BurnCancelled as exc:
            self.stop = exc
        except BurnError as exc:
            self.error = exc

    @property
    def said(self) -> list[str]:
        return [message for message, _fraction in self.messages]

    @property
    def fractions(self) -> list[float]:
        return [fraction for _message, fraction in self.messages]

    def failure(self) -> str:
        assert self.error is not None, "the burn did not fail"
        return str(self.error)


def after(calls: int) -> Callable[[], bool]:
    """A stop that is asked once the burn has looked for it ``calls`` times."""
    count = 0

    def cancel() -> bool:
        nonlocal count
        count += 1
        return count > calls

    return cancel


def left_in_order(drive: SimulatedDrive) -> bool:
    """The drive is given back as it must be: unlocked, and to the other programs."""
    return not drive.locked and not drive.claimed


class TestABurnThatGoesWell:
    def test_the_disc_holds_the_image_and_is_closed_for_good(self, image: Path) -> None:
        drive = SimulatedDrive()
        burn = Burn(drive, image)
        report = burn.report
        assert report is not None and report.verified is True and report.closed
        assert report.summary() == "Disque gravé et vérifié : il est identique à l'image."
        assert report.size == image.stat().st_size and report.media_id == "BDSTYL-SIM-000"
        assert drive.image == padded(image)
        assert drive.finalized and drive.closed_sessions == 1
        information = Mmc(drive, sleep=lambda seconds: None).disc_information()
        assert information.status is DiscStatus.COMPLETE
        assert left_in_order(drive) and not drive.ejected and not report.ejected

    def test_the_progress_is_told_from_start_to_end(self, image: Path) -> None:
        burn = Burn(SimulatedDrive(), image)
        assert burn.said[:2] == ["Préparation du graveur…", "Le graveur se prépare à écrire…"]
        assert any(message.startswith("Gravure : ") for message in burn.said)
        assert "Fermeture du disque…" in burn.said
        assert any(message.startswith("Vérification : ") for message in burn.said)
        assert burn.messages[-1] == ("Disque gravé et vérifié : il est identique à l'image.", 1.0)
        assert burn.fractions == sorted(burn.fractions)  # it never goes back
        assert all(0.0 <= fraction <= 1.0 for fraction in burn.fractions)

    def test_the_disc_is_ejected_at_the_end(self, image: Path) -> None:
        drive = SimulatedDrive()
        report = Burn(drive, image, BurnOptions()).report
        assert report is not None and report.ejected
        assert drive.ejected and drive.ejections == 1 and left_in_order(drive)

    def test_without_the_check_nothing_is_read_again(self, image: Path) -> None:
        drive = SimulatedDrive()
        burn = Burn(drive, image, BurnOptions(verify=False, eject=False))
        report = burn.report
        assert report is not None and report.verified is None
        assert report.summary() == "Disque gravé (non vérifié)."
        assert not any(command[0] == 0x28 for command in drive.commands)  # no READ(10)
        assert drive.image == padded(image) and drive.finalized
        assert burn.fractions[-1] == 1.0

    def test_the_tray_is_locked_while_the_disc_is_written(self, image: Path) -> None:
        drive = SimulatedDrive()
        Burn(drive, image)
        locks = [command[4] & 1 for command in drive.commands if command[0] == 0x1E]
        assert locks == [1, 0]  # locked before the first sector, unlocked at the end
        first_write = next(i for i, command in enumerate(drive.commands) if command[0] == 0x2A)
        lock = next(i for i, command in enumerate(drive.commands) if command[0] == 0x1E)
        assert lock < first_write

    def test_one_error_correction_block_per_command(self, image: Path) -> None:
        drive = SimulatedDrive()
        Burn(drive, image)
        sizes = [int.from_bytes(c[7:9], "big") for c in drive.commands if c[0] == 0x2A]
        assert set(sizes[:-1]) == {32}
        assert sum(sizes) * 2048 == len(padded(image))

    def test_an_adapter_that_carries_less(self, image: Path) -> None:
        drive = SimulatedDrive(max_transfer=16 * 2048)
        assert Burn(drive, image).report is not None
        sizes = [int.from_bytes(c[7:9], "big") for c in drive.commands if c[0] == 0x2A]
        assert max(sizes) == 16 and drive.image == padded(image)

    def test_a_drive_that_is_slow_to_answer_is_waited_for(self, image: Path) -> None:
        drive = SimulatedDrive(busy_writes=7, attentions=2, loading_polls=3, settle_polls=9)
        burn = Burn(drive, image)
        assert burn.report is not None and burn.report.verified is True
        assert drive.image == padded(image) and drive.finalized
        assert burn.clock.slept > 0


class TestTheSpeed:
    def test_by_itself_the_burn_is_careful(self, image: Path) -> None:
        drive = SimulatedDrive()
        Burn(drive, image)
        assert drive.speeds_asked == [8992]  # 2×, when the drive offers 6× and 4×

    @pytest.mark.parametrize(("asked", "used"), [(26976, 8992), (17984, 8992), (8992, 8992)])
    def test_the_speed_that_is_asked_is_the_one_that_writes(
        self, image: Path, asked: int, used: int
    ) -> None:
        drive = SimulatedDrive()
        Burn(drive, image, BurnOptions(speed=asked, eject=False))
        assert drive.speeds_asked[0] == asked
        assert drive.speed == used  # the closing is never done faster than the careful speed

    def test_a_speed_between_two_is_the_one_below(self, image: Path) -> None:
        drive = SimulatedDrive()
        Burn(drive, image, BurnOptions(speed=20000, eject=False))
        assert drive.speeds_asked[0] == 17984

    def test_a_drive_that_refuses_the_speed_keeps_its_own(self, image: Path) -> None:
        drive = SimulatedDrive(refuse_speed=True)
        burn = Burn(drive, image)
        assert burn.report is not None and burn.report.verified is True
        assert drive.speed is None


class TestWhatCannotBeBurned:
    @pytest.mark.parametrize(
        ("drive", "reason"),
        [
            (SimulatedDrive(loaded=False), "Aucun disque dans le graveur."),
            (
                SimulatedDrive(profile=0x1B),
                "Le disque du graveur est un DVD+R : il faut un BD-R vierge ou un BD-RE.",
            ),
            (
                SimulatedDrive(burner=False, profile=0x40),
                "Ce lecteur ne grave pas les disques Blu-ray.",
            ),
        ],
        ids=["no disc", "a DVD", "not a burner"],
    )
    def test_the_reason_is_said_and_the_drive_left_alone(
        self, image: Path, drive: SimulatedDrive, reason: str
    ) -> None:
        burn = Burn(drive, image)
        assert burn.failure() == reason
        assert burn.error is not None and not burn.error.written
        assert not any(command[0] == 0x2A for command in drive.commands)
        assert left_in_order(drive)

    def test_an_image_larger_than_the_disc(self, image: Path) -> None:
        drive = SimulatedDrive(capacity=1000)
        burn = Burn(drive, image)
        assert burn.failure() == "L'image (3 Mo) ne tient pas sur le disque (2 Mo)."
        assert drive.image == b""

    def test_a_disc_that_was_burned_already(self, image: Path) -> None:
        # the drive of the trials calls a BD-R that it has closed a BD-ROM
        drive = SimulatedDrive()
        assert Burn(drive, image).report is not None
        again = Burn(drive, image)
        assert again.failure() == (
            "Le disque du graveur est déjà gravé : il faut un BD-R vierge ou un BD-RE."
        )
        assert again.error is not None and not again.error.written

    def test_a_disc_that_was_burned_already_and_is_still_called_a_bd_r(self, image: Path) -> None:
        drive = SimulatedDrive(rom_once_closed=False)
        assert Burn(drive, image).report is not None
        again = Burn(drive, image)
        assert again.failure() == (
            "Le BD-R du graveur a déjà été gravé : il faut un BD-R vierge ou un BD-RE."
        )
        assert again.error is not None and not again.error.written

    def test_a_drive_that_another_program_holds(self, image: Path) -> None:
        burn = Burn(SimulatedDrive(in_use=True), image)
        assert burn.failure() == (
            "Le graveur « S: — BDSTYLER SIMULATED BD-R » est utilisé par un autre programme, ou "
            "des fichiers de son disque sont ouverts : fermez-les, puis recommencez."
        )

    def test_a_drive_that_still_looks_at_its_disc_is_waited_for(self, image: Path) -> None:
        burn = Burn(SimulatedDrive(loading_polls=40), image)
        assert burn.report is not None  # half a minute of "becoming ready", then the burn

    def test_an_image_that_is_missing_or_empty(self, tmp_path: Path) -> None:
        drive = SimulatedDrive()
        missing = Burn(drive, tmp_path / "absente.iso")
        assert missing.failure().startswith("L'image « ") and "illisible" in missing.failure()
        empty = tmp_path / "vide.iso"
        empty.write_bytes(b"")
        assert Burn(drive, empty).failure() == f"L'image « {empty} » est vide."
        assert drive.commands == []  # the drive was not even asked


class TestWhatGoesWrong:
    def test_a_sector_that_cannot_be_written_loses_the_disc(self, image: Path) -> None:
        drive = SimulatedDrive(fail_write_at=1000)
        burn = Burn(drive, image)
        assert burn.failure() == (
            "La gravure a échoué au secteur 992 : WRITE(10): [3 0C 00] Write error. Le disque est "
            "inutilisable."
        )
        assert burn.error is not None and burn.error.written
        assert left_in_order(drive)

    def test_a_bd_r_whose_first_write_fails_is_not_written_again(self, image: Path) -> None:
        """The drive of the trials refused the first sector of three BD-R at 4×, saying them
        still blank; written again at once at 2×, none of them could be used (1.0.0rc2)."""
        drive = SimulatedDrive(fail_write_at=0)
        burn = Burn(drive, image, BurnOptions(speed=17984, eject=False))
        assert burn.failure() == (
            "Le graveur a refusé d'écrire le premier secteur : WRITE(10): [3 0C 00] Write error. "
            "Rien d'autre n'a été écrit, et le graveur dit le disque encore vierge, mais un BD-R "
            "gravé à nouveau après un tel échec ne s'est pas relu lors des essais : prenez "
            "plutôt un disque neuf."
        )
        assert burn.error is not None and not burn.error.written
        assert len(sent(drive, WRITE)) == 1 and drive.speeds_asked == [17984]  # no second try
        assert engine.examine(Mmc(drive, sleep=lambda seconds: None))[0].state is DiscState.BLANK
        assert left_in_order(drive)

    def test_a_sector_that_does_not_read_back(self, image: Path) -> None:
        drive = SimulatedDrive(fail_read_at=1500)
        burn = Burn(drive, image)
        assert burn.failure() == (
            "Le disque gravé ne se relit pas au secteur 1472 : READ(10): [3 11 00] Unrecovered "
            "read error. Il ne faut pas s'y fier."
        )
        assert burn.error is not None and burn.error.written and left_in_order(drive)

    def test_a_first_sector_that_does_not_read_back_is_not_loaded_again(self, image: Path) -> None:
        """A medium error: the drive reads the disc and cannot correct it. The disc is started
        again once, then the burn fails at once, without the ten minutes of a loading that
        mends nothing (1.0.0rc2 said "loaded again" of such a disc)."""
        drive = SimulatedDrive(fail_read_at=0)
        burn = Burn(drive, image)
        assert burn.failure() == (
            "Le disque gravé ne se relit pas au secteur 0 : READ(10): [3 11 00] Unrecovered "
            "read error. Il ne faut pas s'y fier."
        )
        assert burn.error is not None and burn.error.written
        assert drive.ejections == 0 and burn.clock.now < 120 and left_in_order(drive)

    def test_a_sector_that_reads_back_altered(self, image: Path) -> None:
        drive = SimulatedDrive(corrupt_sector=1234)
        burn = Burn(drive, image)
        assert burn.failure() == (
            "Le disque gravé diffère de l'image au secteur 1234 : il ne faut pas s'y fier."
        )
        assert burn.error is not None and burn.error.written

    def test_a_failed_disc_is_not_ejected_as_a_good_one(self, image: Path) -> None:
        drive = SimulatedDrive(corrupt_sector=10)
        Burn(drive, image, BurnOptions())
        assert not drive.ejected and left_in_order(drive)

    def test_an_image_that_shrinks_while_it_is_burned(self, image: Path) -> None:
        whole = image.read_bytes()
        calls = 0

        def shrink() -> bool:
            nonlocal calls
            calls += 1
            if calls == 5:
                image.write_bytes(whole[: 40 * 2048])
            return False

        burn = Burn(SimulatedDrive(), image, cancel=shrink)
        assert burn.failure().startswith("L'image a changé pendant la gravure : ")
        assert burn.failure().endswith("Le disque est inutilisable.")


class TestWhatTheDriveOfTheTrialsDid:
    """At its top speed, the BU40N answered "done" to closings that it did not record, and did
    not answer at all when asked to write on; once closed, a disc was sometimes not read until
    it was loaded again."""

    def test_a_closing_forgotten_at_the_top_speed_is_not_met_at_the_careful_one(
        self, image: Path
    ) -> None:
        drive = SimulatedDrive(forgets_closing_above=20000, stalls_above=20000)
        burn = Burn(drive, image)
        assert burn.report is not None and burn.report.closed and drive.finalized

    def test_asked_for_the_top_speed_the_closing_is_still_made_at_the_careful_one(
        self, image: Path
    ) -> None:
        drive = SimulatedDrive(forgets_closing_above=20000)
        burn = Burn(drive, image, BurnOptions(speed=26976, eject=False))
        assert burn.report is not None and burn.report.closed
        assert drive.finalized and drive.speed == 8992

    def test_a_closing_that_no_speed_records_is_told(self, image: Path) -> None:
        drive = SimulatedDrive(forgets_closing_above=0)
        burn = Burn(drive, image)
        report = burn.report
        assert report is not None and not report.closed and report.verified is True
        assert report.summary() == (
            "Disque gravé et vérifié : il est identique à l'image. Le graveur n'a toutefois pas "
            "pu fermer le disque : certains lecteurs peuvent le refuser."
        )
        assert drive.speed == 8992  # asked again at the slowest speed, in vain
        assert not drive.finalized

    def test_a_first_write_never_answered_on_a_bd_r_is_not_tried_again(self, image: Path) -> None:
        drive = SimulatedDrive(stalls_above=20000)
        burn = Burn(drive, image, BurnOptions(speed=26976, eject=False))
        assert burn.failure() == (
            "Le graveur ne répond plus : the simulated drive did not answer in time. Rien d'autre "
            "n'a été écrit, et le graveur dit le disque encore vierge, mais un BD-R gravé à "
            "nouveau après un tel échec ne s'est pas relu lors des essais : prenez plutôt un "
            "disque neuf."
        )
        assert burn.error is not None and not burn.error.written
        assert drive.speeds_asked == [26976] and drive.image == b""

    def test_a_first_write_never_answered_on_a_bd_re_is_tried_again_slower(
        self, image: Path
    ) -> None:
        drive = SimulatedDrive(profile=0x43, stalls_above=20000)
        burn = Burn(drive, image, BurnOptions(speed=26976, eject=False))
        assert burn.report is not None and burn.report.verified is True
        assert drive.speed == 8992 and drive.image[: len(padded(image))] == padded(image)

    def test_a_closed_disc_that_a_tray_with_a_motor_loads_again(self, image: Path) -> None:
        drive = SimulatedDrive(stale_until_reload=True)
        burn = Burn(drive, image)
        assert burn.report is not None and burn.report.verified is True
        assert drive.ejections == 1 and not drive.ejected  # opened, closed, read

    def test_a_closed_disc_whose_tray_is_pushed_back_by_hand(self, image: Path) -> None:
        drive = SimulatedDrive(stale_until_reload=True, motor_tray=False, hand_closes_after=5)
        burn = Burn(drive, image, BurnOptions())
        assert burn.report is not None and burn.report.verified is True
        assert "Refermez le tiroir du graveur : le disque va être vérifié." in burn.said
        assert drive.ejections == 2  # for its check, then at the end

    def test_a_closed_disc_that_nobody_pushes_back(self, image: Path) -> None:
        drive = SimulatedDrive(stale_until_reload=True, motor_tray=False)
        burn = Burn(drive, image)
        assert burn.failure().startswith(
            "Le disque est gravé, mais le graveur ne le relit pas tant qu'il n'a pas été rechargé"
        )
        assert burn.error is not None and burn.error.written
        assert 600 <= burn.clock.now < 700  # ten minutes were given

    def test_the_wait_for_the_tray_can_be_stopped(self, image: Path) -> None:
        drive = SimulatedDrive(stale_until_reload=True, motor_tray=False)
        burn = Burn(drive, image, cancel=after(150))
        assert burn.stop is not None and burn.stop.written and burn.stop.complete


class TestAStop:
    def test_before_the_first_sector_the_disc_is_as_it_was(self, image: Path) -> None:
        drive = SimulatedDrive()
        burn = Burn(drive, image, cancel=lambda: True)
        assert burn.stop is not None and not burn.stop.written and not burn.stop.complete
        assert burn.stop.describe() == (
            "Gravure annulée avant d'écrire : le disque n'a pas été touché."
        )
        assert drive.image == b"" and left_in_order(drive)
        assert engine.examine(Mmc(drive, sleep=lambda seconds: None))[0].state is DiscState.BLANK

    def test_while_writing_the_disc_is_lost_and_closed_properly(self, image: Path) -> None:
        drive = SimulatedDrive()
        burn = Burn(drive, image, cancel=after(20))
        assert burn.stop is not None and burn.stop.written and not burn.stop.complete
        assert burn.stop.describe() == (
            "Gravure interrompue : le disque est incomplet et ne peut plus servir."
        )
        assert burn.said[-1] == "Arrêt de la gravure : fermeture du disque…"
        assert burn.fractions == sorted(burn.fractions)
        assert 0 < len(drive.image) < len(padded(image))
        # what was written is closed: the drive does not find a half-open disc next time
        information = Mmc(drive, sleep=lambda seconds: None).disc_information()
        assert information.last_session is SessionState.EMPTY and drive.closed_sessions == 1
        assert not drive.finalized and left_in_order(drive) and not drive.ejected

    def test_while_checking_the_disc_is_burned(self, image: Path) -> None:
        drive = SimulatedDrive()
        burn = Burn(drive, image, cancel=after(60))
        assert burn.stop is not None and burn.stop.written and burn.stop.complete
        assert burn.stop.describe() == (
            "Vérification interrompue : le disque est gravé, mais n'a pas été relu."
        )
        assert drive.image == padded(image) and drive.finalized and left_in_order(drive)

    def test_a_fault_of_the_program_closes_what_was_written(self, image: Path) -> None:
        drive = SimulatedDrive()
        calls = 0

        def crash() -> bool:
            nonlocal calls
            calls += 1
            if calls == 20:
                raise KeyboardInterrupt
            return False

        with pytest.raises(KeyboardInterrupt):
            Burn(drive, image, cancel=crash)
        assert drive.closed_sessions == 1 and left_in_order(drive)


class TestSessionsOneAfterTheOther:
    """For trials on a disc that is given up: ``finalize=False`` and ``appendable=True``."""

    def test_each_burn_goes_after_the_one_before(self, image: Path) -> None:
        drive = SimulatedDrive()
        first = Burn(drive, image, finalize=False, appendable=True)
        assert first.report is not None and not drive.finalized and drive.closed_sessions == 1
        second = Burn(drive, image, finalize=False, appendable=True)
        assert second.report is not None and second.report.verified is True
        assert drive.closed_sessions == 2
        assert drive.image[-len(padded(image)) :] == padded(image)
        refused = Burn(drive, image)  # an ordinary burn does not take such a disc
        assert refused.failure().endswith("il faut un BD-R vierge ou un BD-RE.")
        last = Burn(drive, image, appendable=True)
        assert last.report is not None and drive.finalized
        assert Burn(drive, image, appendable=True).error is not None  # nothing after that


def sent(drive: SimulatedDrive, operation: int) -> list[bytes]:
    """The commands of this operation code that the drive received."""
    return [command for command in drive.commands if command[0] == operation]


FORMAT, WRITE, SYNCHRONIZE, CLOSE = 0x04, 0x2A, 0x35, 0x5B
OVERWRITE = BurnOptions(eject=False, overwrite=True)
HELD = bytearray(b"\x5a" * 2048 * 300)  # what a disc that was used holds


class TestARewritableDisc:
    """A BD-RE: formatted when it is new, written over from its first sector, never closed."""

    def test_what_the_drive_says_of_it(self) -> None:
        for drive, state, text in [
            (
                SimulatedDrive(profile=0x43, formatted=False),
                DiscState.BLANK,
                "BD-RE vierge, 24,2 Go, formaté avant la gravure (BDSTYL-SIM-000)",
            ),
            (
                SimulatedDrive(profile=0x43),
                DiscState.BLANK,
                "BD-RE vierge, 24,2 Go (BDSTYL-SIM-000)",
            ),
            (
                SimulatedDrive(profile=0x43, data=bytearray(HELD)),
                DiscState.OVERWRITABLE,
                "BD-RE contenant des données, 24,2 Go : la gravure les effacera",
            ),
        ]:
            disc, target = engine.examine(Mmc(drive))
            assert disc.state is state and disc.rewritable and disc.describe() == text
            assert target is not None and target.rewritable
            assert disc.speeds == (26976, 17984, 8992)
            assert not sent(drive, FORMAT) and not sent(drive, WRITE)

    def test_a_new_one_is_formatted_with_spare_areas_then_burned(self, image: Path) -> None:
        drive = SimulatedDrive(profile=0x43, formatted=False)
        burn = Burn(drive, image)
        report = burn.report
        assert report is not None and report.verified is True and report.closed
        assert report.summary() == "Disque gravé et vérifié : il est identique à l'image."
        # the spare areas that the drive proposes first, certified quickly
        assert drive.formats_asked == [(0x30, 0b11, 11_826_176, 12_288)]
        assert drive.image[: len(padded(image))] == padded(image)
        assert not sent(drive, CLOSE) and sent(drive, SYNCHRONIZE)
        formatting = [f for m, f in burn.messages if m.startswith("Formatage du disque")]
        assert len(formatting) > 1 and max(formatting) <= 0.15
        assert burn.fractions == sorted(burn.fractions) and burn.fractions[-1] == 1.0
        assert drive.speed == 8992 and left_in_order(drive)

    def test_the_sectors_are_written_in_whole_blocks(self, image: Path) -> None:
        drive = SimulatedDrive(profile=0x43)
        assert Burn(drive, image).report is not None
        writes = sent(drive, WRITE)
        assert writes and all(int.from_bytes(command[7:9], "big") == 32 for command in writes)
        assert len(drive.image) % (32 * 2048) == 0
        assert drive.image[: len(padded(image))] == padded(image)
        assert not any(drive.image[len(padded(image)) :])  # completed with zeros
        assert drive.formats_asked == []  # formatted already

    def test_an_adapter_that_carries_less_than_a_block(self, image: Path) -> None:
        drive = SimulatedDrive(profile=0x43, max_transfer=32 * 1024)
        assert Burn(drive, image).report is not None
        assert drive.image[: len(padded(image))] == padded(image)

    def test_one_that_holds_data_is_burned_only_once_agreed(self, image: Path) -> None:
        drive = SimulatedDrive(profile=0x43, data=bytearray(HELD))
        refused = Burn(drive, image)
        assert refused.failure() == (
            "Le BD-RE du graveur contient des données : il faut confirmer qu'elles peuvent être "
            "effacées."
        )
        assert refused.error is not None and not refused.error.written
        assert not sent(drive, WRITE) and not sent(drive, FORMAT) and left_in_order(drive)
        agreed = Burn(drive, image, OVERWRITE)
        assert agreed.report is not None and agreed.report.verified is True
        assert drive.image[: len(padded(image))] == padded(image)
        assert drive.formats_asked == []  # written over, not formatted

    def test_it_is_burned_again_and_again(self, image: Path) -> None:
        drive = SimulatedDrive(profile=0x43, formatted=False)
        assert Burn(drive, image).report is not None
        assert Burn(drive, image).error is not None  # it holds the first burn now
        assert Burn(drive, image, OVERWRITE).report is not None
        assert len(drive.formats_asked) == 1

    def test_a_disc_that_cannot_be_read_is_not_taken_for_empty(self, image: Path) -> None:
        burn = Burn(SimulatedDrive(profile=0x43, blank_reads_fail=True), image)
        assert burn.failure().startswith("Le BD-RE du graveur contient des données")

    def test_a_format_that_the_drive_refuses_gives_way_to_its_own(self, image: Path) -> None:
        drive = SimulatedDrive(profile=0x43, formatted=False, refused_formats=(0x30,))
        assert Burn(drive, image).report is not None
        assert drive.formats_asked == [
            (0x30, 0b11, 11_826_176, 12_288),
            (0x00, 0, 11_826_176, 2048),
        ]

    def test_a_drive_without_quick_certification(self, image: Path) -> None:
        # no certification rather than a full one, which checks the whole disc for an hour
        drive = SimulatedDrive(profile=0x43, formatted=False, quick_certification=False)
        assert Burn(drive, image).report is not None
        assert drive.formats_asked == [(0x30, 0b00, 11_826_176, 12_288)]

    def test_a_drive_that_insists_on_a_certification(self, image: Path) -> None:
        drive = SimulatedDrive(
            profile=0x43, formatted=False, quick_certification=False, refused_certifications=(0,)
        )
        assert Burn(drive, image).report is not None
        assert [asked[:2] for asked in drive.formats_asked] == [(0x30, 0b00), (0x30, 0b10)]

    def test_a_drive_that_refuses_every_format(self, image: Path) -> None:
        drive = SimulatedDrive(profile=0x43, formatted=False, refused_formats=(0x30, 0x00))
        burn = Burn(drive, image)
        assert burn.failure().startswith("Le graveur a refusé une commande : FORMAT UNIT")
        assert burn.failure().endswith("Le disque n'a pas été touché.")
        assert not sent(drive, WRITE) and left_in_order(drive)

    def test_an_image_larger_than_the_disc(self, image: Path) -> None:
        drive = SimulatedDrive(profile=0x43, formatted_blocks=1000)
        assert Burn(drive, image).failure() == ("L'image (3 Mo) ne tient pas sur le disque (2 Mo).")
        assert not sent(drive, WRITE)

    def test_a_write_error_leaves_a_disc_to_burn_again(self, image: Path) -> None:
        burn = Burn(SimulatedDrive(profile=0x43, fail_write_at=1000), image)
        assert burn.failure() == (
            "La gravure a échoué au secteur 992 : WRITE(10): [3 0C 00] Write error. Le disque "
            "peut être gravé à nouveau."
        )
        assert burn.error is not None and burn.error.written

    def test_a_sector_that_reads_back_altered(self, image: Path) -> None:
        burn = Burn(SimulatedDrive(profile=0x43, corrupt_sector=700), image)
        assert burn.failure() == (
            "Le disque gravé diffère de l'image au secteur 700 : il ne faut pas s'y fier."
        )

    def test_a_stop_during_the_format_waits_for_its_end(self, image: Path) -> None:
        drive = SimulatedDrive(profile=0x43, formatted=False, format_polls=5)
        burn = Burn(drive, image, cancel=after(1))  # asked once the format has begun
        assert burn.stop is not None and burn.stop.formatted and not burn.stop.written
        assert burn.stop.describe() == (
            "Gravure annulée avant d'écrire : le disque est formaté, rien n'y est gravé."
        )
        assert drive.formatted and not sent(drive, WRITE) and left_in_order(drive)
        assert "Arrêt demandé : le formatage doit d'abord se terminer…" in burn.said

    def test_a_stop_before_anything_leaves_it_as_it_was(self, image: Path) -> None:
        drive = SimulatedDrive(profile=0x43, formatted=False)
        burn = Burn(drive, image, cancel=lambda: True)
        assert burn.stop is not None and not burn.stop.written and not burn.stop.formatted
        assert not sent(drive, FORMAT) and left_in_order(drive)

    def test_a_stop_while_writing_leaves_a_disc_to_burn_again(self, image: Path) -> None:
        drive = SimulatedDrive(profile=0x43)
        burn = Burn(drive, image, cancel=after(3))
        assert burn.stop is not None and burn.stop.written and burn.stop.rewritable
        assert burn.stop.describe() == (
            "Gravure interrompue : le disque est incomplet ; il peut être gravé à nouveau."
        )
        assert sent(drive, SYNCHRONIZE) and not sent(drive, CLOSE) and left_in_order(drive)

    def test_a_fault_of_the_program_flushes_what_was_written(self, image: Path) -> None:
        drive = SimulatedDrive(profile=0x43)
        calls = 0

        def crash() -> bool:
            nonlocal calls
            calls += 1
            if calls > 3:
                raise KeyboardInterrupt
            return False

        with pytest.raises(KeyboardInterrupt):
            Burn(drive, image, cancel=crash)
        assert sent(drive, SYNCHRONIZE) and not sent(drive, CLOSE) and left_in_order(drive)


READ = 0x28
NOT_CHECKED = (
    " Le disque est gravé, mais il n'a pas pu être comparé à l'image : il n'a pas été vérifié."
)


class TestAnImageThatTheSystemDoesNotGive:
    """The image has a size, and the system refuses to open it or stops reading it (``disk``):
    a failure of the burn that says what is true of the disc then, never a fault of the program
    (1.0.1 let the ``OSError`` through: "internal error, the disc is lost")."""

    @pytest.mark.parametrize(
        ("holding", "options"),
        [
            (SimulatedDrive, KEPT),
            (lambda: SimulatedDrive(profile=0x43, formatted=False), KEPT),
            (lambda: SimulatedDrive(profile=0x43, data=bytearray(HELD)), OVERWRITE),
        ],
        ids=["a blank BD-R", "a new BD-RE", "a BD-RE to erase"],
    )
    def test_one_that_does_not_open_costs_nothing(
        self,
        image: Path,
        disk: Any,
        holding: Callable[[], SimulatedDrive],
        options: BurnOptions,
    ) -> None:
        """Another program holds the image without sharing it, or its owner denies the
        reading: the drive is not even asked, and a new BD-RE is not formatted for nothing."""
        drive = holding()
        held = bytes(drive.data)
        with disk.refusing():
            burn = Burn(drive, image, options)
        assert burn.failure() == f"L'image « {image} » est illisible : Permission denied"
        assert burn.error is not None and not burn.error.written
        assert drive.commands == [] and left_in_order(drive)
        assert drive.formats_asked == [] and bytes(drive.data) == held

    def test_it_is_opened_once_before_the_drive_is_asked_anything(
        self, image: Path, disk: Any
    ) -> None:
        """Opened for the writing and kept for the check: the image that was written is the one
        that is compared, whatever becomes of its name in between."""
        drive = SimulatedDrive()
        seen: list[tuple[int, bool]] = []
        disk.on_open = lambda: seen.append((len(drive.commands), drive.claimed))
        with disk.failing():
            burn = Burn(drive, image)
        assert burn.report is not None and burn.report.verified is True
        assert seen == [(0, False)]

    @pytest.mark.parametrize("profile", [0x41, 0x43], ids=["BD-R", "BD-RE"])
    def test_one_that_goes_away_before_the_check_leaves_a_burned_disc(
        self, image: Path, disk: Any, profile: int
    ) -> None:
        """The disc is complete, and closed if it is a BD-R: it was not compared, and nothing
        says that it is lost."""
        drive = SimulatedDrive(profile=profile)
        with disk.failing(when=lambda: bool(sent(drive, SYNCHRONIZE))):  # all is written
            burn = Burn(drive, image, BurnOptions())
        assert burn.failure() == (
            "L'image ne se lit plus au secteur 0 : Input/output error." + NOT_CHECKED
        )
        assert burn.error is not None and burn.error.written
        assert drive.image[: len(padded(image))] == padded(image)
        assert drive.finalized is (profile == 0x41)
        assert left_in_order(drive) and not drive.ejected  # a disc that was not checked stays in

    def test_one_that_goes_away_during_the_check_names_where(self, image: Path, disk: Any) -> None:
        drive = SimulatedDrive()
        with disk.failing(when=lambda: len(sent(drive, READ)) >= 3):
            burn = Burn(drive, image)
        assert burn.failure() == (
            "L'image ne se lit plus au secteur 96 : Input/output error." + NOT_CHECKED
        )
        assert burn.error is not None and burn.error.written
        assert drive.image == padded(image) and drive.finalized and left_in_order(drive)

    @pytest.mark.parametrize("profile", [0x41, 0x43], ids=["BD-R", "BD-RE"])
    def test_one_that_shrinks_once_the_disc_is_written_leaves_a_burned_disc(
        self, image: Path, profile: int
    ) -> None:
        """Shorter than it was once the disc is complete: the disc was not compared, and nothing
        says that it is lost, nor that it is to burn again (1.0.1: "the disc is unusable")."""
        whole, on_disc = image.read_bytes(), padded(image)
        drive = SimulatedDrive(profile=profile)

        def shrink() -> bool:
            if sent(drive, SYNCHRONIZE) and image.stat().st_size == len(whole):  # all is written
                image.write_bytes(whole[: 40 * 2048])
            return False

        burn = Burn(drive, image, cancel=shrink)
        assert burn.failure() == (
            "L'image a changé pendant la gravure : elle s'arrête au secteur 40." + NOT_CHECKED
        )
        assert burn.error is not None and burn.error.written
        assert drive.image[: len(on_disc)] == on_disc
        assert drive.finalized is (profile == 0x41) and left_in_order(drive)

    def test_one_that_goes_away_while_a_bd_r_is_written_loses_the_disc(
        self, image: Path, disk: Any
    ) -> None:
        """What was written is closed as after a stop: the drive does not find a half-open disc
        next time."""
        drive = SimulatedDrive()
        with disk.failing(when=lambda: len(sent(drive, WRITE)) >= 5):
            burn = Burn(drive, image)
        assert burn.failure() == (
            "L'image ne se lit plus au secteur 160 : Input/output error. Le disque est "
            "inutilisable."
        )
        assert burn.error is not None and burn.error.written
        assert burn.said[-1] == "Arrêt de la gravure : fermeture du disque…"
        assert len(drive.image) == 160 * 2048 and drive.image == padded(image)[: 160 * 2048]
        assert drive.closed_sessions == 1 and not drive.finalized
        assert left_in_order(drive) and not drive.ejected

    def test_one_that_goes_away_while_a_bd_re_is_written_leaves_a_disc_to_burn_again(
        self, image: Path, disk: Any
    ) -> None:
        drive = SimulatedDrive(profile=0x43)
        with disk.failing(when=lambda: len(sent(drive, WRITE)) >= 5):
            burn = Burn(drive, image)
        assert burn.failure() == (
            "L'image ne se lit plus au secteur 160 : Input/output error. Le disque peut être "
            "gravé à nouveau."
        )
        assert burn.error is not None and burn.error.written
        assert burn.said[-1] == "Arrêt de la gravure…"
        assert sent(drive, SYNCHRONIZE) and not sent(drive, CLOSE) and left_in_order(drive)

    def test_one_that_goes_away_before_the_first_sector_leaves_the_disc_as_it_was(
        self, image: Path, disk: Any
    ) -> None:
        drive = SimulatedDrive()
        with disk.failing(when=lambda: True):
            burn = Burn(drive, image)
        assert burn.failure() == (
            "L'image ne se lit plus au secteur 0 : Input/output error. Le disque n'a pas été "
            "touché."
        )
        assert burn.error is not None and not burn.error.written
        assert not sent(drive, WRITE) and not sent(drive, CLOSE) and left_in_order(drive)
        assert engine.examine(Mmc(drive, sleep=lambda seconds: None))[0].state is DiscState.BLANK


class TestTheBackend:
    @staticmethod
    def backend(drive: SimulatedDrive) -> MmcBackend:
        def open_drive(_: Drive) -> SimulatedDrive:
            drive.closed = False  # a drive is opened as often as wanted
            return drive

        return MmcBackend(lambda: [DRIVE], open_drive)

    def test_the_drives_and_the_disc(self) -> None:
        drive = SimulatedDrive()
        backend = self.backend(drive)
        assert backend.drives() == [DRIVE]
        disc = backend.disc(DRIVE)
        assert disc.state is DiscState.BLANK and disc.speeds == (26976, 17984, 8992)
        assert drive.closed  # what was opened to look is closed
        assert not drive.claimed and not any(c[0] in (0x2A, 0x5B, 0x1E) for c in drive.commands)

    def test_a_burn_through_the_backend(self, image: Path) -> None:
        drive = SimulatedDrive(settle_polls=0)
        report = self.backend(drive).burn(image, DRIVE, BurnOptions(verify=False))
        assert report.closed and report.ejected and drive.closed
        assert drive.image == padded(image)

    def test_a_list_of_drives_that_fails_is_an_empty_list(self) -> None:
        def broken() -> list[Drive]:
            raise OSError("no such device")

        assert MmcBackend(broken, lambda drive: SimulatedDrive()).drives() == []

    def test_a_drive_that_does_not_open(self, image: Path) -> None:
        def refuse(_: Drive) -> SimulatedDrive:
            raise TransportError("Accès refusé (error 5)", code=5, denied=True)

        backend = MmcBackend(lambda: [DRIVE], refuse)
        with pytest.raises(BurnError, match="Le système refuse l'accès au graveur"):
            backend.disc(DRIVE)
        with pytest.raises(BurnError, match="Le système refuse l'accès au graveur"):
            backend.burn(image, DRIVE, BurnOptions())

    def test_a_drive_that_has_gone(self) -> None:
        def gone(_: Drive) -> SimulatedDrive:
            raise OSError(2, "No such file or directory")

        with pytest.raises(BurnError, match="ne répond pas : No such file or directory"):
            MmcBackend(lambda: [DRIVE], gone).disc(DRIVE)
