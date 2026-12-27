"""The burn of a recordable DVD (``bdstyler.burn.dvd``) on a simulated drive, which keeps the
rules of MMC-5: what each kind of DVD asks before its first sector, how it is closed, what a
drive or a disc refuses, and what a stop leaves."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest
from tests.burn.test_engine import DRIVE, KEPT, Burn, after, left_in_order, padded

from bdstyler.burn import dvd, engine, readback
from bdstyler.burn.job import BurnCancelled, BurnOptions, DiscState
from bdstyler.burn.mmc import Mmc, profile_name
from bdstyler.burn.simulator import DVD5_SECTORS, DVD9_SECTORS, SimulatedClock, SimulatedDrive

PLUS_R, PLUS_R_DL, PLUS_RW = 0x1B, 0x2B, 0x1A
DASH_R, DASH_R_DL, DASH_RW, DASH_RW_OVERWRITE = 0x11, 0x15, 0x14, 0x13
#: A DVD-RW that holds something: a disc burned before.
OVER = BurnOptions(eject=False, overwrite=True)


def blocks(image: Path) -> int:
    """Sectors that the image takes on a DVD: whole blocks of 16."""
    return -(-len(padded(image)) // (16 * 2048)) * 16


def filled(image: Path) -> bytes:
    """The image as a DVD holds it: completed to a block of 16 sectors."""
    data = padded(image)
    return data + bytes(blocks(image) * 2048 - len(data))


def sent(drive: SimulatedDrive, operation: int) -> list[bytes]:
    return [command for command in drive.commands if command[0] == operation]


def operations(drive: SimulatedDrive) -> list[int]:
    """The operation codes of the commands, without those that only ask."""
    asking = {0x00, 0x46, 0x51, 0x52, 0x23, 0x25, 0xAC, 0xAD, 0x5A, 0x28}
    return [command[0] for command in drive.commands if command[0] not in asking]


def described(drive: SimulatedDrive) -> str:
    return engine.examine(Mmc(drive, sleep=lambda seconds: None))[0].describe()


class TestADvdPlusR:
    def test_is_written_closed_and_read_again(self, image: Path) -> None:
        drive = SimulatedDrive(profile=PLUS_R)
        burn = Burn(drive, image)
        assert burn.report is not None and burn.report.verified is True and burn.report.closed
        assert drive.image == filled(image)  # completed to a block of 16 sectors
        assert drive.finalized and left_in_order(drive)
        # no parameters, no reservation, no formatting: the track, then the disc, are closed
        assert not {0x55, 0x53, 0x04, 0xA1} & set(operations(drive))
        assert [command[2] for command in sent(drive, 0x5B)] == [0b001, 0b110]
        assert all(int.from_bytes(command[7:9], "big") == 16 for command in sent(drive, 0x2A))
        assert drive.speeds_asked == [5540]  # 4×: the careful speed of a DVD
        assert burn.report.media_id == "BDSTYL-SIM-000"

    def test_a_drive_that_refuses_to_finalize_one_way_is_asked_the_other(self, image: Path) -> None:
        drive = SimulatedDrive(profile=PLUS_R, refused_closes=(0b110,))
        burn = Burn(drive, image)
        assert burn.report is not None and burn.report.closed and drive.finalized
        assert [command[2] for command in sent(drive, 0x5B)] == [0b001, 0b110, 0b101]

    def test_two_layers_are_closed_their_own_way(self, image: Path) -> None:
        drive = SimulatedDrive(profile=PLUS_R_DL)
        burn = Burn(drive, image)
        assert burn.report is not None and burn.report.closed and drive.finalized
        assert drive.capacity == DVD9_SECTORS
        assert [command[2] for command in sent(drive, 0x5B)] == [0b001, 0b101]

    def test_a_burned_one_is_not_burned_again(
        self, image: Path, burned: Callable[..., SimulatedDrive]
    ) -> None:
        drive = burned(profile=PLUS_R)
        assert described(drive) == (
            "Le DVD+R du graveur a déjà été gravé : il faut un disque vierge ou réinscriptible."
        )

    def test_a_first_write_refused_leaves_the_disc(self, image: Path) -> None:
        drive = SimulatedDrive(profile=PLUS_R, fail_write_at=0)
        burn = Burn(drive, image)
        assert burn.error is not None and not burn.error.written
        assert burn.failure().endswith("si un nouvel essai échoue aussi, prenez un disque neuf.")
        assert not drive.finalized and left_in_order(drive)

    def test_a_stop_closes_the_session_not_the_disc(self, image: Path) -> None:
        drive = SimulatedDrive(profile=PLUS_R)
        burn = Burn(drive, image, cancel=after(10))
        assert burn.stop is not None and burn.stop.written and not burn.stop.rewritable
        assert burn.stop.describe() == (
            "Gravure interrompue : le disque est incomplet et ne peut plus servir."
        )
        assert drive.closed_sessions == 1 and not drive.finalized and left_in_order(drive)

    def test_an_image_larger_than_the_disc(self, image: Path) -> None:
        drive = SimulatedDrive(profile=PLUS_R, capacity=1000)
        burn = Burn(drive, image)
        assert burn.failure() == "L'image (3 Mo) ne tient pas sur le disque (2 Mo)."
        assert drive.image == b""


class TestADvdR:
    def test_is_written_in_one_go_its_track_reserved(self, image: Path) -> None:
        drive = SimulatedDrive(profile=DASH_R)
        burn = Burn(drive, image)
        assert burn.report is not None and burn.report.verified is True and burn.report.closed
        assert drive.image == filled(image)
        assert drive.finalized and not drive.closed_short and drive.calibrations == 1
        assert drive.reserved_blocks == blocks(image)
        # parameters, speed, calibration, reservation, then the writes and the flush; the drive
        # closes the disc: no CLOSE TRACK SESSION
        order = operations(drive)
        assert order[: order.index(0x2A)] == [0x1E, 0x55, 0xB6, 0x54, 0x53]
        assert order[-2:] == [0x35, 0x1E]
        assert not sent(drive, 0x5B)
        page = drive.write_page
        assert page[:6] == bytes([0x05, 0x32, 0x42, 0x05, 0x08, 0x00])
        assert page[10:14] == bytes(4)
        assert page[14:16] == bytes([0, 0x96])  # the rest of the page is kept

    def test_a_disc_calibrated_already_is_not_calibrated_again(self, image: Path) -> None:
        drive = SimulatedDrive(profile=DASH_R, calibrated=True)
        assert Burn(drive, image).report is not None
        assert drive.calibrations == 0 and not sent(drive, 0x54)

    @pytest.mark.parametrize(
        ("error", "fails"),
        [((0x3, 0x73, 0x03), True), ((0x5, 0x20, 0x00), False), ((0x1, 0x73, 0x01), False)],
        ids=["calibration area in error", "not a command of this drive", "nearly full"],
    )
    def test_a_calibration_that_fails_stops_only_on_its_area(
        self, image: Path, error: tuple[int, int, int], fails: bool
    ) -> None:
        drive = SimulatedDrive(profile=DASH_R, calibration_error=error)
        burn = Burn(drive, image)
        assert (burn.error is not None) is fails
        if fails:
            assert drive.reserved_blocks is None and drive.image == b""

    def test_a_drive_without_underrun_protection_is_not_asked_for_it(self) -> None:
        page = bytes([0x85, 0x32]) + bytes(48)
        assert dvd.write_parameters(page, underrun_protection=False)[2] == 0x02

    def test_a_flush_does_not_retry_a_write_that_was_lost(self, image: Path) -> None:
        # a disc-at-once must not be flushed before its end: the drive would close it
        drive = SimulatedDrive(profile=DASH_R, fail_write_at=64)
        burn = Burn(drive, image)
        assert burn.error is not None and burn.error.written and not drive.finalized

    def test_a_stop_before_the_first_sector_says_the_track_was_reserved(self, image: Path) -> None:
        drive = SimulatedDrive(profile=DASH_R)
        # the stop is asked once the reservation is made: the first sector is not written
        burn = Burn(drive, image, cancel=lambda: drive.reserved_blocks is not None)
        assert burn.stop is not None and not burn.stop.written
        assert burn.stop.describe() == (
            "Gravure annulée avant d'écrire, mais la piste était réservée : si le graveur ne "
            "dit plus le disque vierge, prenez-en un autre."
        )
        assert drive.image == b"" and left_in_order(drive)

    def test_one_whose_track_a_stopped_burn_reserved_is_not_burned(self, image: Path) -> None:
        drive = SimulatedDrive(profile=DASH_R)
        Burn(drive, image, cancel=lambda: drive.reserved_blocks is not None)
        said = (
            "Une piste est réservée sur le DVD-R du graveur, après une gravure arrêtée avant "
            "d'écrire : BDStyler ne le grave pas, prenez un disque vierge."
        )
        assert described(drive) == said
        assert Burn(drive, image).failure() == said and drive.image == b""

    def test_a_first_write_refused_says_that_the_track_was_reserved(self, image: Path) -> None:
        drive = SimulatedDrive(profile=DASH_R, fail_write_at=0)
        burn = Burn(drive, image)
        assert burn.error is not None and not burn.error.written
        assert burn.failure().endswith(
            "La piste était réservée : le disque est peut-être inutilisable."
        )

    def test_a_stop_while_writing_flushes_only(self, image: Path) -> None:
        drive = SimulatedDrive(profile=DASH_R)
        burn = Burn(drive, image, cancel=after(10))
        assert burn.stop is not None and burn.stop.written
        assert not sent(drive, 0x5B) and drive.closed_short

    def test_the_double_layer_one_is_not_burned(self, image: Path) -> None:
        drive = SimulatedDrive(profile=DASH_R_DL)
        burn = Burn(drive, image)
        assert burn.failure() == (
            "Le disque du graveur est un DVD-R DL, que BDStyler ne grave pas : prenez un DVD+R DL."
        )
        assert drive.image == b""


class TestADvdRw:
    def test_a_blank_one_is_written_as_a_dvd_r(self, image: Path) -> None:
        drive = SimulatedDrive(profile=DASH_RW)
        burn = Burn(drive, image)
        assert burn.report is not None and burn.report.verified is True
        assert drive.blankings == 0 and drive.reserved_blocks == blocks(image)
        assert drive.finalized and drive.image == filled(image)

    def test_one_that_holds_something_is_blanked_once_the_user_agrees(
        self, image: Path, burned: Callable[..., SimulatedDrive]
    ) -> None:
        drive = burned(profile=DASH_RW)
        disc = engine.examine(Mmc(drive, sleep=lambda seconds: None))[0]
        assert disc.state is DiscState.OVERWRITABLE and disc.rewritable
        refused = Burn(drive, image)
        assert refused.failure() == (
            "Le DVD-RW du graveur contient des données : il faut confirmer qu'elles peuvent "
            "être effacées."
        )
        assert drive.blankings == 0
        burn = Burn(drive, image, OVER)
        assert burn.report is not None and burn.report.verified is True
        assert drive.blankings == 1 and drive.finalized and drive.image == filled(image)
        assert "Effacement rapide du DVD-RW…" in burn.said
        assert sent(drive, 0xA1)[0][:2] == bytes([0xA1, 0x11])  # quickly, and at once

    def test_one_formatted_to_be_written_over_is_blanked_too(self, image: Path) -> None:
        drive = SimulatedDrive(profile=DASH_RW_OVERWRITE, data=bytearray(b"\x5a" * 2048 * 300))
        burn = Burn(drive, image, OVER)
        assert burn.report is not None and burn.report.verified is True
        assert drive.profile == DASH_RW and drive.image == filled(image)

    def test_one_whose_track_a_stopped_burn_reserved_is_blanked_and_written(
        self, image: Path
    ) -> None:
        drive = SimulatedDrive(profile=DASH_RW)
        stopped = Burn(drive, image, cancel=lambda: drive.reserved_blocks is not None)
        assert stopped.stop is not None and drive.image == b""
        disc = engine.examine(Mmc(drive, sleep=lambda seconds: None))[0]
        assert disc.state is DiscState.BLANK and disc.capacity == DVD5_SECTORS * 2048
        burn = Burn(drive, image)  # without overwrite: nothing is erased that was written
        assert burn.report is not None and burn.report.verified is True
        assert drive.blankings == 1 and drive.image == filled(image)

    def test_a_drive_that_does_not_blank(self, image: Path) -> None:
        drive = SimulatedDrive(profile=DASH_RW_OVERWRITE, refuses_blank=True)
        burn = Burn(drive, image, OVER)
        assert burn.error is not None and not burn.error.written
        assert burn.failure().endswith("Le disque n'a pas été touché.")

    def test_a_stop_leaves_a_disc_that_can_be_burned_again(self, image: Path) -> None:
        drive = SimulatedDrive(profile=DASH_RW)
        burn = Burn(drive, image, cancel=after(10))
        assert burn.stop is not None and burn.stop.written and burn.stop.rewritable
        assert burn.stop.describe() == (
            "Gravure interrompue : le disque est incomplet ; il peut être gravé à nouveau."
        )


class TestADvdPlusRw:
    def test_a_new_one_is_formatted_while_it_is_written(self, image: Path) -> None:
        drive = SimulatedDrive(profile=PLUS_RW, formatted=False)
        disc = engine.examine(Mmc(drive, sleep=lambda seconds: None))[0]
        assert disc.state is DiscState.BLANK and disc.unformatted
        assert disc.describe() == (
            "DVD+RW vierge, 4,7 Go, formaté avant la gravure (BDSTYL-SIM-000)"
        )
        burn = Burn(drive, image)
        assert burn.report is not None and burn.report.verified is True and burn.report.closed
        assert drive.formats_asked == [(0x26, 0, DVD5_SECTORS, 0)]
        assert drive.image == filled(image)
        # closing the session stops the format, and nothing else is closed
        assert [command[2] for command in sent(drive, 0x5B)] == [0b010]
        assert drive.background_format == 1

    def test_one_that_holds_something_is_written_over(
        self, image: Path, burned: Callable[..., SimulatedDrive]
    ) -> None:
        drive = burned(profile=PLUS_RW)
        disc = engine.examine(Mmc(drive, sleep=lambda seconds: None))[0]
        assert disc.state is DiscState.OVERWRITABLE
        assert Burn(drive, image).error is not None
        burn = Burn(drive, image, OVER)
        assert burn.report is not None and burn.report.verified is True
        assert drive.formats_asked == [] and not sent(drive, 0x04)

    def test_a_format_that_was_stopped_is_resumed(self, image: Path) -> None:
        drive = SimulatedDrive(profile=PLUS_RW, background_format=1)
        assert Burn(drive, image, OVER).report is not None
        assert drive.formats_asked == [(0x26, 1, DVD5_SECTORS, 0)]

    def test_a_first_write_refused_is_tried_slower(self, image: Path) -> None:
        drive = SimulatedDrive(profile=PLUS_RW, fail_write_at=0)
        burn = Burn(drive, image)
        assert drive.speeds_asked == [5540, 3324]
        assert burn.failure().endswith("Le disque n'a pas été touché.")
        assert burn.error is not None and not burn.error.written

    def test_a_stop_stops_the_format(self, image: Path) -> None:
        drive = SimulatedDrive(profile=PLUS_RW, formatted=False)
        burn = Burn(drive, image, cancel=after(10))
        assert burn.stop is not None and burn.stop.written and burn.stop.rewritable
        assert [command[2] for command in sent(drive, 0x5B)] == [0b010]


class TestWhatIsNotBurned:
    @pytest.mark.parametrize(
        ("drive", "said"),
        [
            (
                SimulatedDrive(profile=0x10),
                "Le disque du graveur est déjà gravé : il faut un disque vierge ou réinscriptible.",
            ),
            (
                SimulatedDrive(profile=0x40),
                "Le disque du graveur est déjà gravé : il faut un disque vierge ou réinscriptible.",
            ),
            (
                SimulatedDrive(profile=0x41, burner=False),
                "Ce graveur ne grave pas les disques Blu-ray : il lui faut un DVD vierge ou "
                "réinscriptible.",
            ),
            (
                SimulatedDrive(burner=False, burns_dvd=False),
                "Ce lecteur ne grave ni les disques Blu-ray ni les DVD.",
            ),
        ],
        ids=["a pressed DVD", "a pressed Blu-ray", "a BD-R in a DVD burner", "a reader"],
    )
    def test_the_reason_is_said(self, drive: SimulatedDrive, said: str) -> None:
        assert described(drive) == said

    @pytest.mark.parametrize("profile", sorted(dvd.PROFILES))
    def test_every_kind_of_dvd_has_a_name(self, profile: int) -> None:
        assert profile_name(profile).startswith("DVD")


class TestTheCheckOfADvd:
    @pytest.mark.parametrize("profile", [PLUS_R, DASH_R, PLUS_RW], ids=["+R", "-R", "+RW"])
    def test_a_burned_dvd_is_checked(
        self, image: Path, burned: Callable[..., SimulatedDrive], profile: int
    ) -> None:
        drive = burned(profile=profile)
        clock = SimulatedClock()
        report = readback.verify(drive, image, DRIVE, sleep=clock.sleep, clock=clock)
        assert report.summary().startswith("Disque vérifié")

    @pytest.mark.parametrize("profile", [PLUS_R, DASH_R], ids=["+R", "-R"])
    def test_a_blank_one_holds_nothing_to_check(self, image: Path, profile: int) -> None:
        drive = SimulatedDrive(profile=profile)
        clock = SimulatedClock()
        with pytest.raises(engine.BurnError, match="vierge"):
            readback.verify(drive, image, DRIVE, sleep=clock.sleep, clock=clock)


def test_a_stop_during_the_blanking_waits_for_its_end(image: Path) -> None:
    drive = SimulatedDrive(profile=DASH_RW_OVERWRITE)
    said: list[str] = []
    burn = Burn(drive, image, OVER, cancel=lambda: drive.blankings > 0)
    said.extend(burn.said)
    assert isinstance(burn.stop, BurnCancelled) and burn.stop.erased
    assert burn.stop.describe() == (
        "Gravure annulée avant d'écrire : le disque est effacé, rien n'y est gravé."
    )
    assert "Arrêt demandé : l'effacement doit d'abord se terminer…" in said
    assert drive.image == b"" and KEPT.eject is False
