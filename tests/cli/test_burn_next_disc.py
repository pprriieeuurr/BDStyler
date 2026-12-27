"""``bdstyler-cli burn IMAGE --copies N``: what the command waits for between two discs. The disc
that was just burned is never the next one — a closed BD-R put back is refused, a BD-RE that was not
seen out of the drive is not written over — and the wait ends with Ctrl+C, or when the burner stops
answering."""

from __future__ import annotations

import signal
from collections.abc import Callable
from pathlib import Path
from typing import Any

from bdstyler import cli
from bdstyler.burn.job import BurnError
from bdstyler.burn.simulator import SimulatedDrive

Run = Callable[..., int]
Watch = Callable[..., Any]

#: A closed BD-R shows itself as a BD-ROM: the burner does not say that it was a BD-R.
BURNED_AGAIN = "Le disque du graveur est déjà gravé : il faut un disque vierge ou réinscriptible."
NOT_CHANGED = (
    "Le disque du graveur n'a pas été changé : ouvrez le tiroir, retirez le disque gravé, "
    "puis insérez le suivant."
)
NOT_READY = "Le graveur n'est pas prêt : il examine peut-être son disque."
NEEDS_OVERWRITE = (
    "Le disque du graveur contient des données : ajoutez --overwrite pour les effacer et graver."
)
CANCELLED_BEFORE_WRITING = "Gravure annulée avant d'écrire : le disque n'a pas été touché."
TRAY_STUCK = (
    "Le graveur n'a pas ouvert son tiroir : retirez le disque gravé, puis insérez le disque "
    "suivant (copie 2 sur 3)."
)


def ctrl_c_at(look: int) -> Callable[[int], None]:
    """What a user does at the ``look``-th look after a burn: Ctrl+C."""

    def press(number: int) -> None:
        if number == look:
            signal.raise_signal(signal.SIGINT)

    return press


class TestTheDiscJustBurned:
    def test_a_closed_disc_that_is_put_back_is_refused_once(
        self, watch: Watch, iso: Path, run_cli: Run, said: Any
    ) -> None:
        drive = SimulatedDrive(settle_polls=0, hand_closes_after=1)
        watched = watch(drive, on_look=ctrl_c_at(9))
        assert run_cli("burn", iso, "--copies", "3") == cli.INTERRUPTED
        out = said()
        assert out.count(BURNED_AGAIN) == 1  # said once, however long it stays
        assert out[-1] == "Copies gravées : 1 sur 3"
        assert watched.burns == 1 and watched.looks == 9
        assert drive.ejections == 1 and not drive.ejected  # the disc is back in, and left alone

    def test_a_closed_disc_that_does_not_come_out_is_refused_too(
        self, watch: Watch, iso: Path, run_cli: Run, said: Any
    ) -> None:
        drive = SimulatedDrive(settle_polls=0)
        watched = watch(drive, on_look=ctrl_c_at(4), tray_stuck=True)
        assert run_cli("burn", iso, "--copies", "3") == cli.INTERRUPTED
        out = said()
        assert out.count(TRAY_STUCK) == 1  # it was said to take the disc out by hand
        assert out.count(BURNED_AGAIN) == 1 and watched.burns == 1

    def test_the_reason_is_said_again_when_the_disc_comes_out_and_back(
        self, watch: Watch, iso: Path, run_cli: Run, said: Any
    ) -> None:
        drive = SimulatedDrive(settle_polls=0, hand_closes_after=1)

        def out_and_back(look: int) -> None:
            if look == 6:
                drive.ejected = True  # taken out…; the hand puts it back at once
            ctrl_c_at(9)(look)

        watch(drive, on_look=out_and_back)
        assert run_cli("burn", iso, "--copies", "2") == cli.INTERRUPTED
        assert said().count(BURNED_AGAIN) == 2

    def test_a_rewritable_disc_that_stays_in_is_never_written_over(
        self, watch: Watch, iso: Path, run_cli: Run, said: Any
    ) -> None:
        """Even with ``--overwrite``: the tray was never seen open, nothing says that the disc was
        changed."""
        drive = SimulatedDrive(settle_polls=0, profile=0x43)
        written: list[int] = []

        def watch_the_writes(look: int) -> None:
            if look == 1:
                written.append(sum(command[0] == 0x2A for command in drive.commands))
            ctrl_c_at(6)(look)

        watched = watch(drive, on_look=watch_the_writes, tray_stuck=True)
        assert run_cli("burn", iso, "--copies", "3", "--overwrite") == cli.INTERRUPTED
        out = said()
        assert out.count(NOT_CHANGED) == 1 and out.count(TRAY_STUCK) == 1
        assert out[-2:] == [CANCELLED_BEFORE_WRITING, "Copies gravées : 1 sur 3"]
        assert watched.burns == 1 and written[0] > 0
        assert sum(command[0] == 0x2A for command in drive.commands) == written[0]  # no more

    def test_a_blank_disc_that_nothing_proves_changed_is_not_burned(
        self, watch: Watch, iso: Path, run_cli: Run, said: Any
    ) -> None:
        """A swap that the burner never showed (the tray was not opened), for a disc of the same
        make."""
        drive = SimulatedDrive(settle_polls=0)

        def swap_quietly(look: int) -> None:
            if look == 2:
                drive.new_disc()
            ctrl_c_at(5)(look)

        watched = watch(drive, on_look=swap_quietly, tray_stuck=True)
        assert run_cli("burn", iso, "--copies", "2") == cli.INTERRUPTED
        assert said().count(NOT_CHANGED) == 1 and watched.burns == 1

    def test_a_disc_that_does_not_come_out_can_be_taken_out_by_hand(
        self, watch: Watch, iso: Path, run_cli: Run, said: Any
    ) -> None:
        drive = SimulatedDrive(settle_polls=0)

        def by_hand(look: int) -> None:
            if look == 3:
                drive.ejected = True  # the tray is opened…
            elif look == 5:
                drive.new_disc()  # …the disc changed, the tray closed

        watched = watch(drive, on_look=by_hand, tray_stuck=True)
        assert run_cli("burn", iso, "--copies", "2") == cli.SUCCESS
        out = said()
        assert out.count(BURNED_AGAIN) == 1 and NOT_CHANGED not in out
        assert out[-2] == "2 copies gravées." and watched.burns == 2


class TestTheNextDiscIsTaken:
    def test_a_rewritable_disc_taken_out_and_put_back_counts_as_another(
        self, machine: Any, iso: Path, run_cli: Run, on_disc: Any, said: Any
    ) -> None:
        """The limit that the guide gives: the tray was seen open, and nothing says more. The disc
        holds the copy, so it is erased only with ``--overwrite``, and the same data are written
        again."""
        drive = SimulatedDrive(settle_polls=0, profile=0x43, hand_closes_after=2)
        machine(drive)
        assert run_cli("burn", iso, "--copies", "2") == cli.PROBLEMS
        assert said()[-2:] == [f"Erreur : {NEEDS_OVERWRITE}", "Copies gravées : 1 sur 2"]
        assert drive.ejections == 1

        again = SimulatedDrive(settle_polls=0, profile=0x43, hand_closes_after=2)
        machine(again)
        assert run_cli("burn", iso, "--copies", "2", "--overwrite") == cli.SUCCESS
        assert again.image[: len(on_disc(iso))] == on_disc(iso) and again.ejections == 2

    def test_a_blank_disc_of_another_make_is_taken_as_it_comes(
        self, watch: Watch, iso: Path, run_cli: Run
    ) -> None:
        drive = SimulatedDrive(settle_polls=0)

        def other_make(look: int) -> None:
            if look == 2:
                drive.media_id = ("CMCMAG", "BA5", 0)
                drive.new_disc()  # the tray was not opened: the id alone says it is another disc

        watched = watch(drive, on_look=other_make, tray_stuck=True)
        assert run_cli("burn", iso, "--copies", "2") == cli.SUCCESS
        assert watched.burns == 2

    def test_a_rewritable_disc_that_holds_data_is_erased_only_with_overwrite(
        self, watch: Watch, iso: Path, run_cli: Run, said: Any, on_disc: Any
    ) -> None:
        def used_disc() -> SimulatedDrive:
            return SimulatedDrive(settle_polls=0, profile=0x43, format_polls=0)

        def hand(drive: SimulatedDrive) -> Callable[[int], None]:
            def put_a_used_disc(look: int) -> None:
                if look == 2:
                    drive.new_disc()
                    drive.data = bytearray(b"\x5a" * 2048 * 300)

            return put_a_used_disc

        lone = used_disc()
        lone.data = bytearray(b"\x5a" * 2048 * 300)
        watch(lone)
        assert run_cli("burn", iso) == cli.PROBLEMS
        single = said()[-1]
        assert single == f"Erreur : {NEEDS_OVERWRITE}"

        drive = used_disc()
        watched = watch(drive, on_look=hand(drive))
        assert run_cli("burn", iso, "--copies", "2") == cli.PROBLEMS
        out = said()
        assert out[-2:] == [single, "Copies gravées : 1 sur 2"]  # the rule of a single burn
        assert any(line.startswith("Disque : BD-RE contenant des données") for line in out)
        assert watched.burns == 1 and drive.data[:1] == b"\x5a"  # nothing was erased

        again = used_disc()
        watched = watch(again, on_look=hand(again))
        assert run_cli("burn", iso, "--copies", "2", "--overwrite") == cli.SUCCESS
        assert watched.burns == 2 and again.image[: len(on_disc(iso))] == on_disc(iso)


class TestTheWait:
    def test_the_reason_of_a_look_that_is_not_the_next_disc_is_said_once(
        self, watch: Watch, iso: Path, run_cli: Run, said: Any
    ) -> None:
        drive = SimulatedDrive(settle_polls=0, replaced_after=1)

        def becoming_ready(look: int) -> None:
            if look == 1:
                drive.loading_polls = 3  # the burner reads the new disc for a while

        watch(drive, on_look=becoming_ready)
        assert run_cli("burn", iso, "--copies", "2") == cli.SUCCESS
        out = said()
        assert out.count(NOT_READY) == 1
        assert out.count("Insérez le disque suivant (copie 2 sur 2).") == 1  # asked once

    def test_five_looks_in_a_row_that_fail_end_the_series(
        self, watch: Watch, iso: Path, run_cli: Run, said: Any
    ) -> None:
        def fail(look: int) -> None:
            raise BurnError("Le graveur « S: » ne répond pas : pilote absent")

        watched = watch(SimulatedDrive(settle_polls=0, replaced_after=1), on_look=fail)
        assert run_cli("burn", iso, "--copies", "3") == cli.PROBLEMS
        out = said()
        assert out.count("Le graveur « S: » ne répond pas : pilote absent") == 1  # said once…
        assert out[-2:] == [  # …then the last look gives up
            "Erreur : Le graveur « S: » ne répond pas : pilote absent",
            "Copies gravées : 1 sur 3",
        ]
        assert watched.looks == 5

    def test_four_looks_that_fail_then_a_good_one(
        self, watch: Watch, iso: Path, run_cli: Run, said: Any
    ) -> None:
        def four_failures(look: int) -> None:
            if look <= 4:
                raise BurnError(f"Le graveur « S: » ne répond pas : essai {look}")

        watched = watch(SimulatedDrive(settle_polls=0, replaced_after=1), on_look=four_failures)
        assert run_cli("burn", iso, "--copies", "2") == cli.SUCCESS
        assert [line for line in said() if "ne répond pas" in line] == [
            f"Le graveur « S: » ne répond pas : essai {look}" for look in (1, 2, 3, 4)
        ]
        assert watched.burns == 2

    def test_a_look_that_fails_now_and_then_does_not_end_the_wait(
        self, watch: Watch, iso: Path, run_cli: Run
    ) -> None:
        def every_other_look(look: int) -> None:
            if look % 2 == 1 and look <= 15:
                raise BurnError("Le graveur « S: » ne répond pas : occupé")

        watched = watch(SimulatedDrive(settle_polls=0, replaced_after=6), on_look=every_other_look)
        assert run_cli("burn", iso, "--copies", "2") == cli.SUCCESS
        assert watched.looks_in_all >= 16 and watched.burns == 2  # eight failures, none in a row

    def test_ctrl_c_while_waiting_stops_the_series_and_writes_nothing(
        self, watch: Watch, iso: Path, run_cli: Run, said: Any
    ) -> None:
        drive = SimulatedDrive(settle_polls=0)
        before = signal.getsignal(signal.SIGINT)
        watched = watch(drive, on_look=ctrl_c_at(2))
        assert run_cli("burn", iso, "--copies", "3") == cli.INTERRUPTED
        assert said()[-2:] == [CANCELLED_BEFORE_WRITING, "Copies gravées : 1 sur 3"]
        assert "Arrêt en cours…" in said.err
        assert watched.burns == 1 and drive.ejections == 1
        assert not drive.claimed and not drive.locked
        assert signal.getsignal(signal.SIGINT) is before

    def test_a_second_ctrl_c_gives_up_at_once(
        self, watch: Watch, iso: Path, run_cli: Run, said: Any
    ) -> None:
        def twice(look: int) -> None:
            if look == 2:
                signal.raise_signal(signal.SIGINT)
                signal.raise_signal(signal.SIGINT)

        watched = watch(SimulatedDrive(settle_polls=0), on_look=twice)
        assert run_cli("burn", iso, "--copies", "3") == cli.INTERRUPTED
        assert said()[-2:] == ["Gravure interrompue.", "Copies gravées : 1 sur 3"]
        assert watched.burns == 1

    def test_ctrl_c_during_a_burn_stops_it_and_the_series(
        self, watch: Watch, iso: Path, run_cli: Run, said: Any
    ) -> None:
        drive = SimulatedDrive(settle_polls=0, replaced_after=1)
        pressed: list[int] = []

        def slow_down(look: int) -> None:
            drive.seconds_per_megabyte = (
                2.0  # slow enough for the writing to be told before its end
            )

        def press(number: int, message: str) -> None:
            if number == 2 and message.startswith("Gravure : ") and not pressed:
                pressed.append(number)
                signal.raise_signal(signal.SIGINT)

        watched = watch(drive, on_look=slow_down, on_progress=press)
        assert run_cli("burn", iso, "--copies", "3") == cli.INTERRUPTED
        assert said()[-2:] == [
            "Gravure interrompue : le disque est incomplet et ne peut plus servir.",
            "Copies gravées : 1 sur 3",
        ]
        assert watched.burns == 2 and not drive.locked and not drive.claimed
