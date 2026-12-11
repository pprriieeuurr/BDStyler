"""The check of a disc without a burn (``bdstyler.burn.readback``) on a simulated drive: a disc
that was burned before is read and compared with its image, and nothing is ever written."""

from __future__ import annotations

import os
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest

from bdstyler.burn import engine, readback
from bdstyler.burn.engine import MmcBackend
from bdstyler.burn.job import (
    BurnCancelled,
    BurnError,
    BurnOptions,
    Drive,
    VerifyCancelled,
    VerifyReport,
)
from bdstyler.burn.scsi import (
    DEFAULT_TIMEOUT,
    ILLEGAL_REQUEST,
    SECTOR,
    Buffer,
    ScsiError,
    Sense,
    TransportError,
)
from bdstyler.burn.simulator import SimulatedClock, SimulatedDrive
from bdstyler.tasks import TaskContext

DRIVE = Drive("sim:0", "BDSTYLER SIMULATED BD-R", "S:")
NOT_ASKED = "Le graveur ne relit pas ce disque"


class Wire:
    """The transport of a simulated drive, with what a test wants to count or to cause.

    ``hook`` is called with each command before the drive gets it: it may raise what a drive
    or a system raises, or change the world.
    """

    def __init__(self, drive: SimulatedDrive, hook: Callable[[bytes], None] | None = None) -> None:
        self.drive = drive
        self.hook = hook
        self.max_transfer = drive.max_transfer
        self.claims = self.releases = 0

    def execute(
        self,
        cdb: bytes,
        *,
        data_in: int = 0,
        data_out: Buffer | None = None,
        timeout: float = DEFAULT_TIMEOUT,
    ) -> bytes:
        if self.hook is not None:
            self.hook(cdb)
        return self.drive.execute(cdb, data_in=data_in, data_out=data_out, timeout=timeout)

    def claim(self) -> None:
        self.claims += 1
        self.drive.claim()

    def release(self) -> None:
        self.releases += 1
        self.drive.release()

    def close(self) -> None:
        self.drive.close()


class Check:
    """One check of a disc on a simulated drive, and what was told of it."""

    def __init__(
        self,
        drive: SimulatedDrive,
        image: Path,
        *,
        eject: bool = False,
        cancel: Callable[[], bool] | None = None,
        hook: Callable[[bytes], None] | None = None,
    ) -> None:
        self.drive = drive
        self.wire = Wire(drive, hook)
        self.messages: list[tuple[str, float]] = []
        self.report: VerifyReport | None = None
        self.error: BurnError | None = None
        self.stop: VerifyCancelled | None = None
        clock = SimulatedClock()
        context = TaskContext(
            progress=lambda message, fraction: self.messages.append((message, fraction)),
            cancel=cancel,
        )
        try:
            self.report = readback.verify(
                self.wire, image, DRIVE, context, eject=eject, sleep=clock.sleep, clock=clock
            )
        except VerifyCancelled as exc:
            self.stop = exc
        except BurnError as exc:
            self.error = exc

    @property
    def said(self) -> list[str]:
        return [message for message, _fraction in self.messages]

    @property
    def opcodes(self) -> set[int]:
        return {command[0] for command in self.drive.commands}

    def failure(self) -> str:
        assert self.error is not None, "the check did not fail"
        return str(self.error)

    def left_in_order(self) -> bool:
        """The drive is given back as it must be, whatever happened: claimed once, released as
        often, the eject button unlocked."""
        drive = self.drive
        return (
            self.wire.claims == self.wire.releases == 1 and not drive.claimed and not drive.locked
        )


def after(calls: int) -> Callable[[], bool]:
    """A stop that is asked once the check has looked for it ``calls`` times."""
    count = 0

    def cancel() -> bool:
        nonlocal count
        count += 1
        return count > calls

    return cancel


class TestADiscThatChecks:
    def test_a_closed_bd_r_is_identical_to_its_image(
        self, burned: Callable[..., SimulatedDrive], image: Path
    ) -> None:
        drive = burned()
        check = Check(drive, image)
        report = check.report
        assert report is not None and report.size == image.stat().st_size
        assert report.media_id == "BDSTYL-SIM-000" and report.drive == DRIVE
        assert not report.ejected and 0 < report.seconds < 60
        assert report.summary() == "Disque vérifié : il est identique à l'image."
        assert report.duration() == "Durée : 0 min 00 s"
        assert check.left_in_order() and not drive.ejected

    def test_a_bd_re_is_checked_on_the_sectors_of_the_image_only(
        self, burned: Callable[..., SimulatedDrive], image: Path
    ) -> None:
        drive = burned(profile=0x43)
        sectors = -(-image.stat().st_size // SECTOR)
        assert drive.formatted_blocks > 1000 * sectors  # the whole disc is far larger
        check = Check(drive, image)
        assert check.report is not None
        reads = [command for command in drive.commands if command[0] == 0x28]
        assert sum(int.from_bytes(command[7:9], "big") for command in reads) == sectors

    def test_an_image_that_is_the_start_of_what_the_disc_holds(
        self, burned: Callable[..., SimulatedDrive], image: Path, tmp_path: Path
    ) -> None:
        drive = burned()
        start = tmp_path / "start.iso"
        start.write_bytes(image.read_bytes()[: 100 * SECTOR])  # a disc that holds more
        assert Check(drive, start).report is not None

    def test_a_disc_that_holds_more_than_its_image_does_not_pass_for_identical(
        self, burned: Callable[..., SimulatedDrive], image: Path, tmp_path: Path
    ) -> None:
        """Only the first sectors were compared: the verdict says so, with what the disc holds,
        instead of calling a longer disc "identical"."""
        drive = burned()
        held = len(drive.data) // SECTOR
        assert held == 1540
        start = tmp_path / "start.iso"
        start.write_bytes(image.read_bytes()[: 1000 * SECTOR])
        report = Check(drive, start).report
        assert report is not None and report.disc_size == held * SECTOR
        assert report.summary() == (
            "Disque vérifié : l'image (2 Mo) se retrouve à l'identique sur le disque, qui "
            "contient 3 Mo ; le reste n'a pas été comparé."
        )

    def test_a_bd_re_is_said_to_hold_more_than_the_image(
        self, burned: Callable[..., SimulatedDrive], image: Path
    ) -> None:
        drive = burned(profile=0x43)
        report = Check(drive, image).report
        assert report is not None and report.disc_size == drive.formatted_blocks * SECTOR
        assert "qui contient 24,22 Go ; le reste n'a pas été comparé." in report.summary()

    @pytest.mark.parametrize(("sectors", "more"), [(1540, False), (1537, False), (1536, True)])
    def test_the_padding_of_the_last_block_is_not_more_than_the_image(
        self,
        burned: Callable[..., SimulatedDrive],
        image: Path,
        tmp_path: Path,
        sectors: int,
        more: bool,
    ) -> None:
        """The burn pads an image to whole blocks of 32 sectors: a disc that holds no more than
        the image and that padding is the disc of the image; a block more is another matter. (The
        1540 sectors of the disc are padded to 1568 by a real burner.)"""
        short = tmp_path / "short.iso"
        short.write_bytes(image.read_bytes()[: sectors * SECTOR])
        report = Check(burned(), short).report
        assert report is not None and bool(report.disc_size) is more
        assert report.summary().startswith(
            "Disque vérifié : l'image" if more else "Disque vérifié : il est identique"
        )

    def test_the_last_sector_is_compared_with_its_padding(
        self, burned: Callable[..., SimulatedDrive], image: Path
    ) -> None:
        drive = burned()
        drive.data[-1] ^= 0xFF  # the last byte of the last sector, past the end of the image
        last = len(drive.data) // SECTOR - 1
        assert Check(drive, image).failure() == (
            f"Le disque gravé diffère de l'image au secteur {last} : il ne faut pas s'y fier."
        )

    def test_the_progress_is_told_from_start_to_end(
        self, burned: Callable[..., SimulatedDrive], image: Path
    ) -> None:
        check = Check(burned(), image)
        assert check.said[:2] == ["Préparation du graveur…", "Vérification du disque…"]
        assert any(message.startswith("Vérification : ") for message in check.said)
        assert check.messages[-1] == ("Disque vérifié : il est identique à l'image.", 1.0)
        fractions = [fraction for _message, fraction in check.messages]
        assert fractions == sorted(fractions) and all(0.0 <= value <= 1.0 for value in fractions)

    def test_the_disc_is_ejected_when_asked(
        self, burned: Callable[..., SimulatedDrive], image: Path
    ) -> None:
        drive = burned()
        check = Check(drive, image, eject=True)
        assert check.report is not None and check.report.ejected
        assert drive.ejected and drive.ejections == 1 and check.left_in_order()
        kept = burned()
        assert Check(kept, image).report is not None
        assert kept.ejections == 0 and 0x1B not in {command[0] for command in kept.commands}

    def test_an_eject_that_the_drive_refuses_is_not_a_failure(
        self, burned: Callable[..., SimulatedDrive], image: Path
    ) -> None:
        def refuse(cdb: bytes) -> None:
            if cdb[0] == 0x1B:
                raise ScsiError(cdb, Sense(ILLEGAL_REQUEST, 0x53, 0x02))

        check = Check(burned(), image, eject=True, hook=refuse)
        assert check.report is not None and not check.report.ejected

    def test_a_drive_that_is_still_looking_at_its_disc_is_waited_for(
        self, burned: Callable[..., SimulatedDrive], image: Path
    ) -> None:
        drive = burned()
        drive.loading_polls = 5
        assert Check(drive, image).report is not None

    def test_an_adapter_that_carries_less_is_read_in_smaller_pieces(
        self, burned: Callable[..., SimulatedDrive], image: Path
    ) -> None:
        drive = burned(max_transfer=3 * SECTOR)
        check = Check(drive, image)
        assert check.report is not None
        reads = [command for command in drive.commands if command[0] == 0x28]
        sectors = -(-image.stat().st_size // SECTOR)  # 1540: 513 reads of 3 sectors, then 1
        assert [int.from_bytes(command[7:9], "big") for command in reads] == [3] * (
            sectors // 3
        ) + [sectors % 3]

    def test_the_burn_and_the_check_agree_on_what_is_wrong(self, image: Path) -> None:
        # one definition of "identical": the burn reads its disc back with the same loop
        said = "Le disque gravé diffère de l'image au secteur 100 : il ne faut pas s'y fier."
        drive = SimulatedDrive(settle_polls=0, corrupt_sector=100)
        with pytest.raises(BurnError) as burn:
            clock = SimulatedClock()
            engine.burn(
                drive, image, DRIVE, BurnOptions(eject=False), sleep=clock.sleep, clock=clock
            )
        assert str(burn.value) == said and burn.value.written
        check = Check(drive, image)
        assert check.failure() == said
        assert check.error is not None and not check.error.written


class TestADiscThatDoesNotCheck:
    def test_a_sector_that_differs_is_named(
        self, burned: Callable[..., SimulatedDrive], image: Path
    ) -> None:
        drive = burned()
        drive.corrupt_sector = 700
        check = Check(drive, image, eject=True)
        assert check.failure() == (
            "Le disque gravé diffère de l'image au secteur 700 : il ne faut pas s'y fier."
        )
        assert check.error is not None and not check.error.written
        assert check.left_in_order() and not drive.ejected  # a bad disc is kept in

    def test_a_sector_that_does_not_read_is_named_with_what_the_drive_said(
        self, burned: Callable[..., SimulatedDrive], image: Path
    ) -> None:
        drive = burned()
        drive.fail_read_at = 100  # read 32 sectors at a time: the group that starts at 96
        check = Check(drive, image)
        assert check.failure() == (
            "Le disque gravé ne se relit pas au secteur 96 : READ(10): [3 11 00] Unrecovered "
            "read error. Il ne faut pas s'y fier."
        )
        assert check.error is not None and not check.error.written

    def test_a_first_sector_that_does_not_read_is_a_bad_disc_not_a_drive_to_reset(
        self, burned: Callable[..., SimulatedDrive], image: Path
    ) -> None:
        drive = burned()
        drive.fail_read_at = 0
        check = Check(drive, image)
        assert "ne se relit pas au secteur 0" in check.failure()
        assert NOT_ASKED not in check.failure() and check.left_in_order()

    def test_a_drive_that_does_not_see_its_disc_yet_is_not_helped_by_the_check(
        self, burned: Callable[..., SimulatedDrive], image: Path
    ) -> None:
        # the burn mends this by starting the disc again, then by loading it again; a check that
        # did so could hide a bad disc or disturb the tray: the user is told to do it
        clock = SimulatedClock()
        drive = SimulatedDrive(settle_polls=0, stale_until_reload=True)
        report = engine.burn(
            drive, image, DRIVE, BurnOptions(eject=False), sleep=clock.sleep, clock=clock
        )
        assert report.verified is True and drive.ejections == 1  # the burn did reload
        drive.commands.clear()
        drive._stale = True  # what the drive says of a closed disc that it has not reloaded
        check = Check(drive, image, eject=True)
        assert check.failure().startswith(NOT_ASKED)
        assert check.failure().endswith("Sortez-le, remettez-le, puis recommencez la vérification.")
        assert "[5 24 00]" in check.failure()
        assert 0x1B not in check.opcodes and drive.ejections == 1  # no respin, no reload, no eject
        assert check.left_in_order()

    def test_a_blank_disc_has_nothing_to_check(self, image: Path) -> None:
        drive = SimulatedDrive(settle_polls=0)
        check = Check(drive, image)
        assert check.failure() == "Le disque du graveur est vierge : il n'y a rien à vérifier."
        assert 0x28 not in check.opcodes and check.left_in_order()

    def test_a_bd_re_that_was_never_formatted_is_blank_too(self, image: Path) -> None:
        drive = SimulatedDrive(settle_polls=0, profile=0x43, formatted=False)
        assert "est vierge" in Check(drive, image).failure()
        assert 0x28 not in {command[0] for command in drive.commands}

    @pytest.mark.parametrize("how", ["tray open", "no disc"])
    def test_a_drive_without_a_disc(
        self, burned: Callable[..., SimulatedDrive], image: Path, how: str
    ) -> None:
        drive = burned()
        if how == "tray open":
            drive.ejected = True
        else:
            drive.loaded = False
        check = Check(drive, image)
        assert check.failure() == "Aucun disque dans le graveur."
        assert 0x28 not in check.opcodes and check.left_in_order()

    def test_a_drive_that_never_says_it_is_ready(
        self, burned: Callable[..., SimulatedDrive], image: Path
    ) -> None:
        drive = burned()
        drive.loading_polls = 10**6
        check = Check(drive, image)
        assert check.failure() == "Le graveur n'est pas prêt : il examine peut-être son disque."
        assert 0x28 not in check.opcodes and check.left_in_order()

    def test_a_disc_smaller_than_the_image_is_not_the_disc_of_this_image(
        self, burned: Callable[..., SimulatedDrive], image: Path, tmp_path: Path
    ) -> None:
        small = tmp_path / "small.iso"
        small.write_bytes(os.urandom(100 * SECTOR))
        check = Check(burned(of=small), image)
        assert check.failure() == (
            "Le disque contient 0 Mo, moins que l'image (3 Mo) : ce n'est pas le disque "
            "de cette image."
        )
        assert 0x28 not in check.opcodes and check.left_in_order()

    def test_a_capacity_that_the_drive_cannot_tell_does_not_stop_the_check(
        self, burned: Callable[..., SimulatedDrive], image: Path
    ) -> None:
        def refuse(cdb: bytes) -> None:
            if cdb[0] == 0x25:
                raise ScsiError(cdb, Sense(ILLEGAL_REQUEST, 0x24, 0x00))

        assert Check(burned(), image, hook=refuse).report is not None  # the read decides
        drive = burned()
        drive.corrupt_sector = 3
        assert "diffère de l'image au secteur 3" in Check(drive, image, hook=refuse).failure()

    def test_an_image_that_is_missing_or_empty(
        self, burned: Callable[..., SimulatedDrive], tmp_path: Path
    ) -> None:
        drive = burned()
        gone = tmp_path / "absente.iso"
        assert Check(drive, gone).failure().startswith(f"L'image « {gone} » est illisible")
        empty = tmp_path / "vide.iso"
        empty.write_bytes(b"")
        assert Check(drive, empty).failure() == f"L'image « {empty} » est vide."
        assert drive.commands == []  # nothing was asked of the drive, which was never claimed

    def test_an_image_that_does_not_open_leaves_the_drive_alone(
        self, burned: Callable[..., SimulatedDrive], image: Path, disk: Any
    ) -> None:
        """The image has a size, and another program holds it without sharing it, or its owner
        denies the reading (1.2.0: "internal error")."""
        drive = burned()
        with disk.refusing():
            check = Check(drive, image)
        assert check.failure() == f"L'image « {image} » est illisible : Permission denied"
        assert check.error is not None and not check.error.written
        assert drive.commands == [] and check.wire.claims == 0  # the drive was never claimed

    def test_the_image_is_opened_once_before_the_drive_is_asked_anything(
        self, burned: Callable[..., SimulatedDrive], image: Path, disk: Any
    ) -> None:
        drive = burned()
        seen: list[tuple[int, bool]] = []
        disk.on_open = lambda: seen.append((len(drive.commands), drive.claimed))
        with disk.failing():
            check = Check(drive, image)
        assert check.report is not None and seen == [(0, False)]

    def test_an_image_that_goes_away_while_it_is_compared(
        self, burned: Callable[..., SimulatedDrive], image: Path, disk: Any, scsi: Any
    ) -> None:
        """The disk or the share that holds the image went away: the check fails as a check
        does, and the disc, which it never writes, is as it was."""
        drive = burned()
        with disk.failing(when=lambda: 0x28 in {command[0] for command in drive.commands}):
            check = Check(drive, image, eject=True)
        assert check.failure() == "L'image ne se lit plus au secteur 32 : Input/output error."
        assert check.error is not None and not check.error.written
        assert check.left_in_order() and not drive.ejected
        assert check.opcodes <= scsi.READING and not check.opcodes & scsi.WRITING

    def test_an_image_that_shrinks_while_it_is_read(
        self, burned: Callable[..., SimulatedDrive], image: Path, tmp_path: Path
    ) -> None:
        shrinking = tmp_path / "shrinking.iso"
        shrinking.write_bytes(image.read_bytes())
        reads = 0

        def shrink(cdb: bytes) -> None:
            nonlocal reads
            if cdb[0] == 0x28:
                reads += 1
                if reads == 2:
                    shrinking.write_bytes(shrinking.read_bytes()[: 40 * SECTOR])

        check = Check(burned(), shrinking, hook=shrink)
        assert (
            check.failure()
            == "L'image a changé pendant la vérification : elle s'arrête au secteur 64."
        )
        assert check.error is not None and not check.error.written and check.left_in_order()

    def test_a_drive_that_another_program_holds(
        self, burned: Callable[..., SimulatedDrive], image: Path
    ) -> None:
        drive = burned()
        drive.in_use = True
        check = Check(drive, image)
        assert "est utilisé par un autre programme" in check.failure()
        assert check.drive.commands == [] and check.wire.releases == 0  # it was never claimed

    def test_a_drive_that_stops_answering(
        self, burned: Callable[..., SimulatedDrive], image: Path
    ) -> None:
        def lose(cdb: bytes) -> None:
            if cdb[0] == 0x28:
                raise TransportError("the cable was pulled")

        check = Check(burned(), image, hook=lose)
        assert check.failure() == "Le graveur ne répond plus : the cable was pulled."
        assert check.left_in_order()

    def test_what_is_only_told_or_only_a_comfort_may_be_refused(
        self, burned: Callable[..., SimulatedDrive], image: Path
    ) -> None:
        # who made the disc (READ DISC STRUCTURE) and the lock of the eject button (PREVENT
        # ALLOW MEDIUM REMOVAL) are no reason to give up the check
        def refuse(cdb: bytes) -> None:
            if cdb[0] in (0xAD, 0x1E):
                raise ScsiError(cdb, Sense(ILLEGAL_REQUEST, 0x24, 0x00))

        check = Check(burned(), image, hook=refuse)
        assert check.report is not None and check.report.media_id == ""
        assert check.left_in_order()


@dataclass
class World:
    """What a scenario is made of."""

    burned: Callable[..., SimulatedDrive]
    image: Path
    small: Path


def written_disc(world: World) -> SimulatedDrive:
    return world.burned()


def differing(world: World) -> SimulatedDrive:
    drive = world.burned()
    drive.corrupt_sector = 5
    return drive


def unreadable(world: World) -> SimulatedDrive:
    drive = world.burned()
    drive.fail_read_at = 500
    return drive


def not_seen_yet(world: World) -> SimulatedDrive:
    drive = world.burned()
    drive._stale = True
    return drive


def blank(world: World) -> SimulatedDrive:
    return SimulatedDrive(settle_polls=0)


def tray_open(world: World) -> SimulatedDrive:
    drive = world.burned()
    drive.ejected = True
    return drive


def too_small(world: World) -> SimulatedDrive:
    return world.burned(of=world.small)


def rewritable(world: World) -> SimulatedDrive:
    return world.burned(profile=0x43)


SCENARIOS = [
    written_disc,
    differing,
    unreadable,
    not_seen_yet,
    blank,
    tray_open,
    too_small,
    rewritable,
]


class TestNothingIsEverWritten:
    @pytest.fixture
    def world(self, burned: Callable[..., SimulatedDrive], image: Path, tmp_path: Path) -> World:
        small = tmp_path / "small.iso"
        small.write_bytes(os.urandom(100 * SECTOR))
        return World(burned, image, small)

    @pytest.mark.parametrize("eject", [False, True])
    @pytest.mark.parametrize("scenario", SCENARIOS, ids=lambda scenario: scenario.__name__)
    def test_only_commands_that_read_are_sent(
        self, world: World, scenario: Callable[[World], SimulatedDrive], eject: bool, scsi: Any
    ) -> None:
        drive = scenario(world)
        before = (drive.image, list(drive.speeds_asked), list(drive.formats_asked))
        check = Check(drive, world.image, eject=eject)
        assert check.opcodes <= scsi.READING and not check.opcodes & scsi.WRITING
        assert (drive.image, drive.speeds_asked, drive.formats_asked) == before
        assert check.left_in_order()
        if not eject or check.error is not None:
            assert 0x1B not in check.opcodes  # START STOP UNIT: to open the tray, after a success

    @pytest.mark.parametrize("scenario", [written_disc, differing, not_seen_yet])
    def test_the_eject_button_is_locked_for_the_time_of_the_reading_only(
        self, world: World, scenario: Callable[[World], SimulatedDrive]
    ) -> None:
        drive = scenario(world)
        check = Check(drive, world.image)
        prevents = [command[4] & 1 for command in drive.commands if command[0] == 0x1E]
        assert prevents == [1, 0] and check.left_in_order()
        asked = [command[0] for command in drive.commands]
        assert asked[asked.index(0x1E) + 1] in (0x28, 0x1E)  # locked just before the first read

    @pytest.mark.parametrize("scenario", [blank, tray_open, too_small])
    def test_a_disc_that_is_not_read_is_not_locked(
        self, world: World, scenario: Callable[[World], SimulatedDrive]
    ) -> None:
        check = Check(scenario(world), world.image)
        assert check.error is not None and 0x1E not in check.opcodes


class TestAStop:
    def test_a_stop_in_the_middle_of_the_reading(
        self, burned: Callable[..., SimulatedDrive], image: Path, scsi: Any
    ) -> None:
        drive = burned()
        check = Check(drive, image, eject=True, cancel=after(3))
        assert isinstance(check.stop, BurnCancelled) and check.stop.written is False
        assert check.stop.describe() == (
            "Vérification interrompue : rien n'a été écrit, le disque n'a pas été touché."
        )
        assert not check.stop.complete and check.error is None and check.report is None
        reads = [command for command in drive.commands if command[0] == 0x28]
        assert len(reads) == 3 and not drive.ejected and check.left_in_order()
        assert check.opcodes <= scsi.READING

    def test_a_stop_before_the_first_sector(
        self, burned: Callable[..., SimulatedDrive], image: Path
    ) -> None:
        drive = burned()
        check = Check(drive, image, cancel=lambda: True)
        assert check.stop is not None and 0x28 not in check.opcodes
        assert check.left_in_order()

    def test_a_stop_while_the_drive_looks_at_its_disc(
        self, burned: Callable[..., SimulatedDrive], image: Path
    ) -> None:
        drive = burned()
        drive.loading_polls = 10**6
        check = Check(drive, image, cancel=lambda: True)
        assert check.stop is not None and check.left_in_order()
        assert 0x28 not in check.opcodes


class TestOnTheBackend:
    def test_the_backend_checks_and_gives_the_drive_back(
        self,
        burner_on: Callable[[SimulatedDrive], MmcBackend],
        burned: Callable[..., SimulatedDrive],
        image: Path,
    ) -> None:
        drive = burned()
        backend = burner_on(drive)
        report = backend.verify(image, backend.drives()[0], eject=True)
        assert report.size == image.stat().st_size and report.ejected
        assert drive.closed and not drive.claimed and not drive.locked

    def test_a_disc_that_differs_is_a_burn_error_whose_disc_is_untouched(
        self,
        burner_on: Callable[[SimulatedDrive], MmcBackend],
        burned: Callable[..., SimulatedDrive],
        image: Path,
    ) -> None:
        drive = burned()
        drive.corrupt_sector = 9
        backend = burner_on(drive)
        with pytest.raises(BurnError, match="diffère de l'image au secteur 9") as raised:
            backend.verify(image, backend.drives()[0])
        assert not raised.value.written and drive.closed

    def test_a_drive_that_cannot_be_opened(self, image: Path) -> None:
        def refuse(_: Drive) -> SimulatedDrive:
            raise TransportError("held", in_use=True)

        backend = MmcBackend(lambda: [DRIVE], refuse)
        with pytest.raises(BurnError, match="utilisé par un autre programme"):
            backend.verify(image, DRIVE)
