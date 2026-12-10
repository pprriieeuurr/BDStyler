"""Another disc between two copies (``MediaChange``, ``next_disc_ok``), and the simulated drive
that changes its disc: what proves that the disc in the drive is not the one just burned."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from bdstyler.burn.engine import MmcBackend
from bdstyler.burn.job import (
    BurnOptions,
    BurnReport,
    Disc,
    DiscState,
    Drive,
    MediaChange,
    next_disc_ok,
    why_not_next,
)
from bdstyler.burn.simulator import SimulatedDrive

SIMULATED = Drive("sim:0", "BDSTYLER SIMULATED BD-R", "S:")
#: The media id that the simulated drive reads: maker, type and revision.
MAKE = "BDSTYL-SIM-000"
Machine = Callable[[SimulatedDrive], MmcBackend]
Make = Callable[..., tuple[SimulatedDrive, MmcBackend]]
Burn = Callable[[MmcBackend, bool], BurnReport]


NO_DISC, BLANK = DiscState.NO_DISC, DiscState.BLANK


def disc(state: DiscState, media_id: str = "") -> Disc:
    return Disc(state, media_id=media_id)


def looks(backend: MmcBackend, count: int) -> list[DiscState]:
    """What ``count`` looks at the drive, one after the other, make of its disc."""
    return [backend.disc(SIMULATED).state for _ in range(count)]


class TestWhatProvesAChange:
    def test_nothing_is_changed_at_first(self) -> None:
        assert not MediaChange(MAKE).changed

    @pytest.mark.parametrize(
        "state", [state for state in DiscState if state is not DiscState.NO_DISC]
    )
    @pytest.mark.parametrize("media_id", ["", MAKE])
    def test_a_disc_that_reads_as_the_burned_one_proves_nothing(
        self, state: DiscState, media_id: str
    ) -> None:
        media = MediaChange(MAKE)
        assert media.seen(disc(state, media_id)) is False and not media.changed

    @pytest.mark.parametrize("burned", ["", MAKE])
    def test_the_drive_seen_without_a_disc_is_the_proof(self, burned: str) -> None:
        media = MediaChange(burned)
        assert media.seen(disc(DiscState.NO_DISC)) is True and media.changed

    def test_the_proof_stays_when_the_same_disc_comes_back(self) -> None:
        media = MediaChange(MAKE)
        media.seen(disc(DiscState.NO_DISC))
        assert media.seen(disc(DiscState.NOT_BLANK)) is True
        assert media.seen(disc(DiscState.OVERWRITABLE, MAKE)) is True

    def test_a_disc_of_another_make_is_the_proof_too(self) -> None:
        media = MediaChange(MAKE)
        assert media.seen(disc(DiscState.BLANK, "CMCMAG-BA5-000")) is True

    def test_two_discs_of_one_make_are_not_told_apart_by_their_id(self) -> None:
        media = MediaChange(MAKE)
        assert media.seen(disc(DiscState.BLANK, MAKE)) is False

    def test_an_id_that_one_side_does_not_have_proves_nothing(self) -> None:
        # a closed BD-R reads no id: whatever the next disc says, it may be the same disc
        assert MediaChange("").seen(disc(DiscState.BLANK, "CMCMAG-BA5-000")) is False
        assert MediaChange(MAKE).seen(disc(DiscState.BLANK, "")) is False

    def test_a_drive_that_is_not_ready_neither_proves_nor_forgets(self) -> None:
        media = MediaChange(MAKE)
        assert media.seen(disc(DiscState.NOT_READY)) is False
        media.seen(disc(DiscState.NO_DISC))
        assert media.seen(disc(DiscState.NOT_READY)) is True

    def test_what_the_system_checks_itself_proves_nothing(self) -> None:
        media = MediaChange(MAKE)
        for _ in range(3):
            assert media.seen(disc(DiscState.UNKNOWN)) is False

    def test_each_copy_starts_with_a_tracker_of_its_own(self) -> None:
        first = MediaChange(MAKE)
        first.seen(disc(DiscState.NO_DISC))
        second = MediaChange(MAKE)
        assert first.changed and not second.changed


class TestTheNextDisc:
    @pytest.mark.parametrize("state", [DiscState.BLANK, DiscState.OVERWRITABLE])
    def test_a_disc_that_can_be_burned_and_was_changed(self, state: DiscState) -> None:
        media = MediaChange(MAKE)
        media.seen(disc(DiscState.NO_DISC))
        assert next_disc_ok(disc(state, MAKE), media) is True

    @pytest.mark.parametrize("state", [DiscState.BLANK, DiscState.OVERWRITABLE])
    def test_a_disc_that_can_be_burned_but_may_be_the_one_just_burned(
        self, state: DiscState
    ) -> None:
        assert next_disc_ok(disc(state, MAKE), MediaChange(MAKE)) is False

    @pytest.mark.parametrize(
        "state",
        [
            DiscState.NO_DISC,
            DiscState.NOT_READY,
            DiscState.NOT_BLANK,
            DiscState.UNSUPPORTED,
            DiscState.NOT_A_BURNER,
            DiscState.UNKNOWN,
        ],
    )
    def test_a_disc_that_cannot_be_burned_is_never_the_next_one(self, state: DiscState) -> None:
        media = MediaChange(MAKE)
        media.seen(disc(DiscState.NO_DISC))
        assert next_disc_ok(disc(state, "CMCMAG-BA5-000"), media) is False

    def test_a_disc_that_the_system_checks_itself_is_never_the_next_one(self) -> None:
        """It is "ready" for a burn, but nothing can say that it was changed."""
        assert disc(DiscState.UNKNOWN).ready
        media = MediaChange(MAKE)
        media.seen(disc(DiscState.NO_DISC))
        assert next_disc_ok(disc(DiscState.UNKNOWN), media) is False

    def test_every_look_counts_whatever_the_disc(self) -> None:
        media = MediaChange(MAKE)
        assert next_disc_ok(disc(DiscState.NO_DISC), media) is False  # not a disc to burn…
        assert media.changed  # …but it was seen: the tray was open
        assert next_disc_ok(disc(DiscState.BLANK, MAKE), media) is True


class TestWhyADiscIsNotTheNextOne:
    """What the user is told when the disc in the drive is not the one that the next copy awaits."""

    def test_an_empty_drive_is_what_is_awaited(self) -> None:
        assert why_not_next(disc(DiscState.NO_DISC)) is None

    @pytest.mark.parametrize("state", [DiscState.BLANK, DiscState.OVERWRITABLE, DiscState.UNKNOWN])
    def test_a_disc_that_could_be_burned_may_be_the_one_just_burned(self, state: DiscState) -> None:
        assert why_not_next(disc(state, MAKE)) == (
            "Le disque du graveur n'a pas été changé : ouvrez le tiroir, retirez le disque gravé, "
            "puis insérez le suivant."
        )

    @pytest.mark.parametrize(
        "state",
        [
            DiscState.NOT_READY,
            DiscState.NOT_BLANK,
            DiscState.UNSUPPORTED,
            DiscState.NOT_A_BURNER,
        ],
    )
    def test_a_disc_that_cannot_be_burned_says_what_it_is(self, state: DiscState) -> None:
        other = disc(state, MAKE)
        assert why_not_next(other) == other.describe()


@pytest.fixture
def machine(burner_on: Machine) -> Make:
    """``machine(**fields)``: a simulated burner and what looks at it and burns with it."""

    def make(**fields: Any) -> tuple[SimulatedDrive, MmcBackend]:
        simulated = SimulatedDrive(settle_polls=0, **fields)
        return simulated, burner_on(simulated)

    return make


@pytest.fixture
def burn(image: Path) -> Burn:
    """``burn(backend, eject)``: burns the image, checks it, ejects it or not."""

    def run(backend: MmcBackend, eject: bool) -> BurnReport:
        return backend.burn(image, SIMULATED, BurnOptions(eject=eject))

    return run


class TestOnTheSimulatedDrive:
    """What each kind of disc reads like when it is put back, on the engine's own look."""

    def test_the_disc_just_burned_is_a_disc_that_cannot_be_burned(
        self, machine: Make, burn: Burn
    ) -> None:
        _, backend = machine()
        report = burn(backend, False)
        media = MediaChange(report.media_id)
        looked_at = backend.disc(SIMULATED)
        assert looked_at.state is DiscState.NOT_BLANK and not looked_at.ready
        assert next_disc_ok(looked_at, media) is False and not media.changed

    def test_a_closed_disc_that_is_put_back_is_still_not_burnable(
        self, machine: Make, burn: Burn
    ) -> None:
        simulated, backend = machine()
        media = MediaChange(burn(backend, True).media_id)
        assert simulated.ejected
        assert next_disc_ok(backend.disc(SIMULATED), media) is False
        assert media.changed  # the tray was seen open…
        simulated.ejected = False  # …and the disc is put back
        again = backend.disc(SIMULATED)
        assert again.state is DiscState.NOT_BLANK
        assert next_disc_ok(again, media) is False

    def test_a_rewritable_disc_put_back_without_the_tray_being_seen_open(
        self, machine: Make, burn: Burn
    ) -> None:
        _, backend = machine(profile=0x43)
        media = MediaChange(burn(backend, False).media_id)
        again = backend.disc(SIMULATED)
        assert again.state is DiscState.OVERWRITABLE and again.ready and again.media_id == MAKE
        assert next_disc_ok(again, media) is False  # the same id, no proof: never written over

    def test_a_rewritable_disc_taken_out_and_put_back_counts_as_another(
        self, machine: Make, burn: Burn
    ) -> None:
        """The limit, documented: the same BD-RE is written again, with the same image."""
        simulated, backend = machine(profile=0x43)
        media = MediaChange(burn(backend, True).media_id)
        assert next_disc_ok(backend.disc(SIMULATED), media) is False  # the tray is open
        simulated.ejected = False
        assert next_disc_ok(backend.disc(SIMULATED), media) is True

    def test_a_blank_disc_of_the_same_make_needs_the_tray_to_have_been_seen_open(
        self, machine: Make, burn: Burn
    ) -> None:
        simulated, backend = machine()
        media = MediaChange(burn(backend, False).media_id)
        simulated.new_disc()  # swapped by hand, nobody looked while the tray was open
        blank = backend.disc(SIMULATED)
        assert blank.state is DiscState.BLANK and blank.media_id == MAKE
        assert next_disc_ok(blank, media) is False
        simulated.ejected = True  # now the tray is seen open…
        assert next_disc_ok(backend.disc(SIMULATED), media) is False
        simulated.ejected = False
        assert next_disc_ok(backend.disc(SIMULATED), media) is True  # …and closed on that disc

    def test_a_blank_disc_of_another_make_is_the_next_one_by_itself(
        self, machine: Make, burn: Burn
    ) -> None:
        simulated, backend = machine()
        media = MediaChange(burn(backend, False).media_id)
        simulated.media_id = ("CMCMAG", "BA5", 0)
        simulated.new_disc()
        blank = backend.disc(SIMULATED)
        assert blank.media_id == "CMCMAG-BA5-000"
        assert next_disc_ok(blank, media) is True


class TestTheSimulatedDriveChangesItsDisc:
    def test_a_new_disc_is_a_blank_one_that_can_be_burned_again(
        self,
        machine: Make,
        burn: Burn,
        tmp_path: Path,
    ) -> None:
        simulated, backend = machine()
        burn(backend, False)
        assert simulated.finalized and simulated.closed_sessions == 1
        simulated.new_disc()
        assert simulated.image == b"" and not simulated.finalized and not simulated.ejected
        assert simulated.closed_sessions == 0 and len(simulated.tracks) == 1
        assert backend.disc(SIMULATED).state is DiscState.BLANK
        other = tmp_path / "autre.iso"
        other.write_bytes(bytes(range(256)) * 8 * 40)
        report = backend.burn(other, SIMULATED, BurnOptions(eject=False))
        assert report.verified and report.closed
        assert simulated.image == other.read_bytes() and simulated.finalized

    def test_what_the_drive_was_asked_is_kept(self, machine: Make, burn: Burn) -> None:
        simulated, backend = machine()
        burn(backend, True)
        asked, ejections, speeds = (
            len(simulated.commands),
            simulated.ejections,
            list(simulated.speeds_asked),
        )
        simulated.new_disc()
        assert len(simulated.commands) == asked and simulated.ejections == ejections
        assert simulated.speeds_asked == speeds
        assert simulated.media_id == ("BDSTYL", "SIM", 0) and simulated.profile == 0x41

    def test_a_new_rewritable_disc_is_blank_too(self, machine: Make, burn: Burn) -> None:
        simulated, backend = machine(profile=0x43)
        burn(backend, False)
        assert backend.disc(SIMULATED).state is DiscState.OVERWRITABLE
        simulated.new_disc()
        assert backend.disc(SIMULATED).state is DiscState.BLANK

    def test_a_hand_changes_the_disc_after_some_looks_at_the_open_tray(
        self, machine: Make, burn: Burn
    ) -> None:
        simulated, backend = machine(replaced_after=2)
        burn(backend, True)
        # the tray is open for two looks, and the third is the one that finds it closed — the
        # drive had read its profile before it knew (as it does with ``hand_closes_after``)
        assert looks(backend, 5) == [NO_DISC] * 3 + [BLANK] * 2
        assert not simulated.ejected and simulated.image == b""

    def test_the_count_starts_again_at_each_eject(self, machine: Make, burn: Burn) -> None:
        simulated, backend = machine(replaced_after=1)
        burn(backend, True)
        assert looks(backend, 3) == [NO_DISC, NO_DISC, BLANK]
        burn(backend, True)  # the second disc
        assert looks(backend, 3) == [NO_DISC, NO_DISC, BLANK]
        assert simulated.ejections == 2

    def test_a_disc_that_stays_is_not_changed(self, machine: Make, burn: Burn) -> None:
        simulated, backend = machine(replaced_after=0)
        burn(backend, False)  # not ejected: no hand comes
        assert looks(backend, 3) == [DiscState.NOT_BLANK] * 3
        assert simulated.image != b""

    @pytest.mark.parametrize(("closes", "replaces"), [(5, 1), (2, 2), (None, 1)])
    def test_the_hand_that_changes_the_disc_comes_first(
        self, machine: Make, burn: Burn, closes: int | None, replaces: int
    ) -> None:
        simulated, backend = machine(hand_closes_after=closes, replaced_after=replaces)
        burn(backend, True)
        assert looks(backend, replaces + 3) == [NO_DISC] * (replaces + 1) + [BLANK] * 2
        assert simulated.image == b""

    def test_the_hand_that_pushes_the_tray_back_comes_first_when_it_is_quicker(
        self, machine: Make, burn: Burn
    ) -> None:
        simulated, backend = machine(hand_closes_after=1, replaced_after=4)
        burn(backend, True)
        # the same disc, back: it is never replaced afterwards
        assert looks(backend, 6) == [NO_DISC] * 2 + [DiscState.NOT_BLANK] * 4
        assert simulated.image != b""

    def test_a_hand_that_only_pushes_the_tray_back_still_does(
        self, machine: Make, burn: Burn
    ) -> None:
        simulated, backend = machine(hand_closes_after=2)
        burn(backend, True)
        assert looks(backend, 5) == [NO_DISC] * 3 + [DiscState.NOT_BLANK] * 2
        assert simulated.image != b""
