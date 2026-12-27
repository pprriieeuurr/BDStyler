"""The SCSI and MMC layer of the burn: what a real drive answered is read as it must be, what
a drive refuses is told, and a drive that is busy is waited for."""

from __future__ import annotations

from collections.abc import Callable

import pytest

from bdstyler.burn import engine, mmc, scsi
from bdstyler.burn.job import DiscState
from bdstyler.burn.mmc import PROFILE_BD_ROM, CloseFunction, DiscStatus, Mmc, SessionState
from bdstyler.burn.scsi import ScsiError, Sense, TransportError, command_name, decode_sense
from bdstyler.burn.simulator import BD25_SECTORS, RecordedDrive, SimulatedClock, SimulatedDrive

Unit = Callable[[str], Mmc]


@pytest.fixture
def unit(recorded: Callable[[str], RecordedDrive]) -> Unit:
    """The commands of a burn, sent to a recording of the real drive."""
    return lambda name: Mmc(recorded(name), sleep=lambda seconds: None)


class TestTheAnswersOfARealDrive:
    """An HL-DT-ST BU40N and a BD-R of 25 GB, recorded during the trials (``data``)."""

    def test_who_the_drive_is(self, unit: Unit) -> None:
        identity = unit("bu40n-blank").inquiry()
        assert (identity.vendor, identity.product, identity.revision) == (
            "HL-DT-ST",
            "BD-RE BU40N",
            "1.04",
        )
        assert identity.optical and identity.removable

    def test_what_the_drive_can_do(self, unit: Unit) -> None:
        configuration = unit("bu40n-blank").configuration()
        assert configuration.current_profile == mmc.PROFILE_BD_R
        assert mmc.profile_name(configuration.current_profile) == "BD-R"
        assert configuration.writes_bd
        # a Blu-ray burner reads and writes the older discs too
        assert {mmc.PROFILE_BD_R, 0x43, 0x40, 0x2B, 0x1B, 0x0A} <= set(configuration.profiles)

    def test_a_blank_disc(self, unit: Unit) -> None:
        drive = unit("bu40n-blank")
        information = drive.disc_information()
        assert information.status is DiscStatus.BLANK
        assert information.last_session is SessionState.EMPTY
        assert (information.sessions, information.last_track_in_last_session) == (1, 1)
        assert not information.erasable
        track = drive.track_information(1)
        assert track.blank and not track.damaged and not track.reserved
        assert (track.start, track.next_writable) == (0, 0)
        assert track.free_blocks == track.size == BD25_SECTORS
        assert drive.read_capacity() == (0, 2048)  # nothing to read yet

    def test_who_made_the_disc(self, unit: Unit) -> None:
        assert unit("bu40n-blank").media_id() == "CMCMAG-BA5-000"

    def test_the_speeds_of_the_drive_for_that_disc(self, unit: Unit) -> None:
        speeds = unit("bu40n-blank").write_speeds()
        assert [speed.kbps for speed in speeds] == [26976, 17984, 8992]  # fastest first
        assert [round(speed.factor) for speed in speeds] == [6, 4, 2]
        assert all(speed.end_lba == BD25_SECTORS - 1 for speed in speeds)
        assert [speed.rotation for speed in speeds] == [1, 1, 0]

    def test_what_formats_the_disc_could_take(self, unit: Unit) -> None:
        first, *others = unit("bu40n-blank").format_capacities()
        assert (first.blocks, first.kind) == (BD25_SECTORS, 1)  # unformatted: all of it
        assert len(others) == 4

    def test_a_rewritable_disc_that_holds_something(self, unit: Unit) -> None:
        disc, target = engine.examine(unit("bu40n-bd-re"))
        assert disc.state is DiscState.OVERWRITABLE and disc.rewritable and not disc.unformatted
        assert (disc.kind, disc.media_id, disc.label) == (
            "BD-RE",
            "CMCMAG-CN2-000",
            "BDSTYLER_ESSAI",
        )
        assert disc.speeds == (8992,)  # 2× only for this disc
        assert target is not None and target.rewritable and not target.formats
        assert target.free == 12_219_392  # all of it: formatted without spare areas
        first, *others = unit("bu40n-bd-re").format_capacities()
        assert (first.blocks, first.kind) == (12_219_392, mmc.FORMATTED)
        assert [line.kind for line in others] == [0x00, 0x30, 0x30, 0x30, 0x31]

    def test_the_drive_certifies_a_whole_disc_or_nothing(self, unit: Unit) -> None:
        # so that a new BD-RE is formatted without certification first
        assert unit("bu40n-bd-re").configuration().certifications == (
            mmc.CERTIFY_NONE,
            mmc.CERTIFY_FULL,
        )

    def test_a_rewritable_disc_that_was_never_formatted(self, unit: Unit) -> None:
        disc, target = engine.examine(unit("bu40n-bd-re-new"))
        assert disc.state is DiscState.BLANK and disc.rewritable and disc.unformatted
        assert disc.describe() == "BD-RE vierge, 24,2 Go, formaté avant la gravure (CMCMAG-CN2-000)"
        assert target is not None
        # spare areas without certification, then with a full one, then the drive's own format
        assert [(wanted.kind, wanted.subtype) for wanted in target.formats] == [
            (mmc.FORMAT_SPARE_AREAS, mmc.CERTIFY_NONE),
            (mmc.FORMAT_SPARE_AREAS, mmc.CERTIFY_FULL),
            (mmc.FORMAT_FULL, mmc.CERTIFY_NONE),
        ]
        with pytest.raises(ScsiError) as refusal:
            unit("bu40n-bd-re-new").read_capacity()
        assert refusal.value.sense.is_(scsi.ILLEGAL_REQUEST, 0x30, 0x10)  # not formatted

    def test_a_track_that_does_not_exist(self, unit: Unit) -> None:
        with pytest.raises(ScsiError) as refusal:
            unit("bu40n-blank").track_information(2)
        assert refusal.value.sense.is_(scsi.ILLEGAL_REQUEST, 0x24, 0x00)
        assert str(refusal.value) == "READ TRACK INFORMATION: [5 24 00] Invalid field in CDB"

    def test_the_blank_disc_can_be_burned(self, unit: Unit) -> None:
        disc, target = engine.examine(unit("bu40n-blank"))
        assert disc.state is DiscState.BLANK and disc.ready
        assert (disc.kind, disc.media_id) == ("BD-R", "CMCMAG-BA5-000")
        assert disc.capacity == BD25_SECTORS * 2048
        assert disc.speeds == (26976, 17984, 8992)
        assert disc.describe() == "BD-R vierge, 25,0 Go (CMCMAG-BA5-000)"
        assert target is not None
        assert (target.track, target.start, target.free) == (1, 0, BD25_SECTORS)

    def test_a_disc_that_holds_a_session(self, unit: Unit) -> None:
        drive = unit("bu40n-session1")
        information = drive.disc_information()
        assert information.status is DiscStatus.APPENDABLE
        # what the drive did at its top speed: the track is closed, its session is not
        assert information.last_session is SessionState.INCOMPLETE
        assert information.last_track_in_last_session == 2
        written = drive.track_information(1)
        assert not written.blank and written.next_writable is None and written.free_blocks == 0
        assert written.size == 152832  # 152802 sectors, up to the end of their cluster
        following = drive.track_information(2)
        assert following.blank and following.next_writable == following.start == 152832

    def test_a_written_disc_is_not_burned_again(self, unit: Unit) -> None:
        disc, target = engine.examine(unit("bu40n-session1"))
        assert disc.state is DiscState.NOT_BLANK and not disc.ready
        assert target is None
        assert disc.describe() == (
            "Le BD-R du graveur a déjà été gravé : il faut un disque vierge ou réinscriptible."
        )

    def test_a_disc_that_bdstyler_closed_is_a_bd_rom_for_the_drive(self, unit: Unit) -> None:
        drive = unit("bu40n-closed")
        assert drive.configuration().current_profile == PROFILE_BD_ROM
        information = drive.disc_information()
        assert information.status is DiscStatus.COMPLETE
        assert information.last_session is SessionState.COMPLETE
        assert (information.sessions, information.last_track_in_last_session) == (1, 1)
        written = drive.track_information(1)
        assert not written.blank and written.next_writable is None and written.free_blocks == 0
        assert written.size == 152802  # the image, to the sector
        assert drive.read_capacity() == (152802, 2048)
        assert drive.read(0, 1) == bytes(2048)  # read at once: the tray was not opened

    def test_a_closed_disc_is_not_burned_again(self, unit: Unit) -> None:
        disc, target = engine.examine(unit("bu40n-closed"))
        assert disc.state is DiscState.NOT_BLANK and not disc.ready
        assert target is None
        assert disc.describe() == (
            "Le disque du graveur est déjà gravé : il faut un disque vierge ou réinscriptible."
        )


@pytest.mark.parametrize(
    ("formattable", "certifications"),
    [
        (None, (mmc.CERTIFY_QUICK,)),  # a drive that says nothing
        (0x0B, (mmc.CERTIFY_QUICK,)),  # quick and full
        (0x09, (mmc.CERTIFY_NONE, mmc.CERTIFY_FULL)),  # full only
        (0x08, (mmc.CERTIFY_NONE,)),  # neither
    ],
)
def test_what_the_format_of_a_bd_re_may_certify(
    formattable: int | None, certifications: tuple[int, ...]
) -> None:
    features = {}
    if formattable is not None:
        data = bytes([formattable]) + bytes(7)
        features[0x0023] = mmc.Feature(0x0023, 2, False, True, data)
    assert mmc.Configuration(mmc.PROFILE_BD_RE, features).certifications == certifications


def test_a_drive_that_only_reads_dvd_is_not_one_that_writes_it() -> None:
    """Such a drive lists the features of DVD+ too, the "Write" bit of their first byte clear."""
    listed = {code: mmc.Feature(code, 0, False, False, bytes(4)) for code in mmc.FEATURES_DVD_PLUS}
    assert not mmc.Configuration(0, listed).writes_dvd
    for code in mmc.FEATURES_DVD_PLUS:
        writes = {**listed, code: mmc.Feature(code, 0, False, False, bytes([1, 0, 0, 0]))}
        assert mmc.Configuration(0, writes).writes_dvd
    dash = mmc.FEATURE_DVD_R_WRITE  # listed by the drives that write DVD-R and DVD-RW
    assert mmc.Configuration(0, {dash: mmc.Feature(dash, 0, False, False, bytes(4))}).writes_dvd


class TestSense:
    def test_the_fixed_format(self) -> None:
        raw = bytes.fromhex("700002000000000a000000000408008080 00".replace(" ", ""))
        sense = decode_sense(raw)
        assert sense.code == (scsi.NOT_READY, 0x04, 0x08)
        assert sense.progress == pytest.approx(0.5)  # the drive says how far it is
        assert sense.not_ready_yet and not sense.no_medium
        assert sense.describe() == "[2 04 08] Logical unit not ready, long write in progress"

    def test_the_descriptor_format(self) -> None:
        sense = decode_sense(bytes.fromhex("7205240000000000"))
        assert sense.code == (scsi.ILLEGAL_REQUEST, 0x24, 0x00)
        assert sense.progress is None

    def test_nothing_or_too_little(self) -> None:
        assert decode_sense(b"").code == (0, 0, 0)
        assert decode_sense(b"\x70").code == (0, 0, 0)

    def test_what_a_drive_without_a_disc_says(self) -> None:
        assert Sense(scsi.NOT_READY, 0x3A, 0x01).no_medium
        assert Sense(scsi.NOT_READY, 0x3A, 0x02).no_medium  # tray open
        assert not Sense(scsi.NOT_READY, 0x04, 0x01).no_medium

    def test_a_sense_that_is_not_known_is_still_told(self) -> None:
        assert Sense(scsi.HARDWARE_ERROR, 0x44, 0x97).describe().startswith("[4 44 97] ")
        assert Sense(0x0B, 0x7F, 0x7F).describe().startswith("[B 7F 7F]")

    def test_the_names_of_the_commands(self) -> None:
        assert command_name(bytes([0x2A, 0, 0, 0, 0, 0, 0, 0, 32, 0])) == "WRITE(10)"
        assert command_name(bytes([0x5B, 0, 0, 0, 0, 0, 0, 0, 0, 0])) == "CLOSE TRACK SESSION"
        assert command_name(bytes([0xEE])) == "command EEh"

    def test_a_drive_that_is_busy(self) -> None:
        busy = ScsiError(bytes(6), Sense(0, 0, 0), scsi.BUSY)
        assert busy.busy and str(busy) == "TEST UNIT READY: busy"
        assert not ScsiError(bytes(6), Sense(scsi.NOT_READY, 0x3A, 0x01)).busy

    def test_what_the_system_refuses(self) -> None:
        error = TransportError("accès refusé", code=5, denied=True)
        assert (str(error), error.code, error.denied, error.in_use) == (
            "accès refusé",
            5,
            True,
            False,
        )


class TestPatience:
    def test_a_unit_attention_is_said_once_and_the_command_sent_again(self) -> None:
        drive = SimulatedDrive(attentions=2)
        assert Mmc(drive, sleep=lambda seconds: None).disc_information().status is DiscStatus.BLANK

    def test_too_many_unit_attentions_are_an_error(self) -> None:
        drive = SimulatedDrive(attentions=9)
        with pytest.raises(ScsiError) as refusal:
            Mmc(drive, sleep=lambda seconds: None).disc_information()
        assert refusal.value.sense.key == scsi.UNIT_ATTENTION

    def test_a_drive_that_looks_at_its_disc_is_waited_for(self, clock: SimulatedClock) -> None:
        drive = SimulatedDrive(loading_polls=3)
        Mmc(drive, sleep=clock.sleep, clock=clock).run(bytes(6), patience=30.0)
        assert clock.slept > 0

    def test_without_patience_the_refusal_comes_at_once(self, clock: SimulatedClock) -> None:
        drive = SimulatedDrive(loading_polls=3)
        with pytest.raises(ScsiError) as refusal:
            Mmc(drive, sleep=clock.sleep, clock=clock).test_unit_ready()
        assert refusal.value.sense.not_ready_yet and clock.slept == 0

    def test_the_end_of_an_operation_is_waited_for(self, clock: SimulatedClock) -> None:
        drive = SimulatedDrive(settle_polls=5)
        commands = Mmc(drive, sleep=clock.sleep, clock=clock)
        told: list[float | None] = []
        commands.synchronize_cache()
        commands.wait_until_ready(progress=told.append)
        assert told == [0.5] * 5  # how far the drive said it was, each time it was asked
        commands.test_unit_ready()  # ready indeed

    def test_an_operation_that_never_ends(self, clock: SimulatedClock) -> None:
        drive = SimulatedDrive(settle_polls=10_000)
        commands = Mmc(drive, sleep=clock.sleep, clock=clock)
        commands.synchronize_cache()
        with pytest.raises(ScsiError):
            commands.wait_until_ready(patience=20.0)
        assert 20.0 <= clock.now < 25.0

    def test_no_disc_is_not_waited_for(self, clock: SimulatedClock) -> None:
        commands = Mmc(SimulatedDrive(loaded=False), sleep=clock.sleep, clock=clock)
        with pytest.raises(ScsiError) as refusal:
            commands.wait_until_ready()
        assert refusal.value.sense.no_medium


class TestTheCommandsOfABurn:
    def test_a_write_goes_where_the_drive_says(self) -> None:
        drive = SimulatedDrive()
        commands = Mmc(drive, sleep=lambda seconds: None)
        commands.write(0, bytes(32 * 2048))
        assert commands.track_information(1).next_writable == 32
        with pytest.raises(ScsiError):  # a BD-R is written in order, each sector once
            commands.write(0, bytes(32 * 2048))
        with pytest.raises(ScsiError):
            commands.write(64, bytes(32 * 2048))

    def test_the_speed_is_asked_with_what_the_drive_offered(self) -> None:
        drive = SimulatedDrive()
        commands = Mmc(drive, sleep=lambda seconds: None)
        slowest = commands.write_speeds()[-1]
        commands.set_write_speed(slowest)
        assert drive.speed == slowest.kbps == 8992

    def test_closing_the_track_then_the_disc(self) -> None:
        drive = SimulatedDrive(settle_polls=0)
        commands = Mmc(drive, sleep=lambda seconds: None)
        commands.write(0, bytes(32 * 2048))
        commands.synchronize_cache()
        commands.close(CloseFunction.TRACK, 1)
        commands.close(CloseFunction.FINALIZE)
        assert drive.finalized
        assert commands.disc_information().status is DiscStatus.COMPLETE
        assert commands.read_capacity() == (32, 2048)
        assert commands.read(0, 32) == bytes(32 * 2048)

    def test_the_tray(self) -> None:
        drive = SimulatedDrive()
        commands = Mmc(drive, sleep=lambda seconds: None)
        commands.prevent_removal(True)
        assert drive.locked
        commands.prevent_removal(False)
        commands.eject()
        assert drive.ejected and not drive.locked
