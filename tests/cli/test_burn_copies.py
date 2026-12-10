"""``bdstyler-cli burn IMAGE --copies N``: the same image on several discs, one burner, a change of
disc between two. The engine is the real one, on simulated drives whose disc a hand changes
(``replaced_after``). What the series waits for, and what it refuses, is in
``test_burn_next_disc.py``."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from bdstyler import cli
from bdstyler.burn.engine import MmcBackend
from bdstyler.burn.job import (
    BurnError,
    BurnOptions,
    BurnReport,
    Disc,
    DiscState,
    Drive,
    speed_of,
)
from bdstyler.burn.macos import HdiutilBackend
from bdstyler.burn.simulator import SimulatedDrive
from bdstyler.tasks import TaskContext

Run = Callable[..., int]
Machine = Callable[..., MmcBackend]
Watch = Callable[..., Any]

WITH_THE_SUMMARY = [
    "Disque gravé et vérifié : il est identique à l'image.",
    "Durée : # min ## s",
]


class TestSeveralDiscs:
    def test_the_image_is_burned_on_each_disc_in_turn(
        self, machine: Machine, swaps: list[int], iso: Path, run_cli: Run, said: Any, on_disc: Any
    ) -> None:
        drive = SimulatedDrive(settle_polls=0, replaced_after=1)
        machine(drive)
        assert run_cli("burn", iso, "--copies", "3") == cli.SUCCESS
        assert said() == [
            "Graveur : S: — BDSTYLER SIMULATED BD-R",
            "Disque : BD-R vierge, 25,0 Go (BDSTYL-SIM-000)",
            "Image : film.iso (1 Mo)",
            "Copie 1 sur 3.",
            *WITH_THE_SUMMARY,
            "Insérez le disque suivant (copie 2 sur 3).",
            "Copie 2 sur 3.",
            "Disque : BD-R vierge, 25,0 Go (BDSTYL-SIM-000)",
            *WITH_THE_SUMMARY,
            "Insérez le disque suivant (copie 3 sur 3).",
            "Copie 3 sur 3.",
            "Disque : BD-R vierge, 25,0 Go (BDSTYL-SIM-000)",
            *WITH_THE_SUMMARY,
            "3 copies gravées.",
            "Durée : # min ## s",
        ]
        assert drive.image == on_disc(iso) and drive.finalized  # the last disc
        assert len(swaps) == 2 and drive.ejections == 3

    def test_every_disc_is_written_once_and_only_after_a_change_of_disc(
        self, machine: Machine, swaps: list[int], iso: Path, run_cli: Run, writes_per_disc: Any
    ) -> None:
        reference = SimulatedDrive(settle_polls=0)
        machine(reference)
        assert run_cli("burn", iso) == cli.SUCCESS
        once = writes_per_disc(reference, [])[0]
        assert once > 1
        drive = SimulatedDrive(settle_polls=0, replaced_after=2)
        machine(drive)
        assert run_cli("burn", iso, "--copies", "3") == cli.SUCCESS
        assert writes_per_disc(drive, swaps) == [once, once, once]

    def test_a_rewritable_disc_is_not_written_twice_either(
        self,
        machine: Machine,
        swaps: list[int],
        iso: Path,
        run_cli: Run,
        writes_per_disc: Any,
        on_disc: Any,
    ) -> None:
        drive = SimulatedDrive(settle_polls=0, profile=0x43, replaced_after=1)
        machine(drive)
        assert run_cli("burn", iso, "--copies", "2") == cli.SUCCESS
        first, second = writes_per_disc(drive, swaps)
        assert first == second and drive.image[: len(on_disc(iso))] == on_disc(iso)

    def test_the_discs_are_ejected_between_the_copies_and_at_the_end(
        self, watch: Watch, iso: Path, run_cli: Run
    ) -> None:
        drive = SimulatedDrive(settle_polls=0, replaced_after=1)
        watched = watch(drive)
        assert run_cli("burn", iso, "--copies", "3") == cli.SUCCESS
        assert [options.eject for options in watched.options] == [True, True, True]
        assert drive.ejections == 3 and drive.ejected

    def test_no_eject_only_concerns_the_last_disc(
        self, watch: Watch, iso: Path, run_cli: Run, said: Any
    ) -> None:
        drive = SimulatedDrive(settle_polls=0, replaced_after=1)
        watched = watch(drive)
        assert run_cli("burn", iso, "--copies", "3", "--no-eject") == cli.SUCCESS
        assert [options.eject for options in watched.options] == [True, True, False]
        assert drive.ejections == 2 and not drive.ejected  # the last disc stays in
        note = (
            "Remarque : les disques sont éjectés entre les copies, pour être changés ; "
            "--no-eject ne vaut que pour la dernière."
        )
        assert said().count(note) == 1

    def test_the_other_options_go_to_every_copy(
        self, watch: Watch, iso: Path, run_cli: Run
    ) -> None:
        drive = SimulatedDrive(settle_polls=0, replaced_after=1)
        watched = watch(drive)
        assert run_cli("burn", iso, "--copies", "2", "--speed", "4", "--no-verify") == cli.SUCCESS
        assert [(o.speed, o.verify) for o in watched.options] == [(speed_of(4), False)] * 2
        asked = drive.speeds_asked  # what a burn asks of the drive, twice as many for two discs
        assert len(asked) == 4 and asked[:2] == asked[2:]
        assert 0x28 not in {command[0] for command in drive.commands}  # nothing was read again

    def test_each_copy_tells_its_progress_from_the_start(
        self, machine: Machine, iso: Path, run_cli: Run, capsys: pytest.CaptureFixture[str]
    ) -> None:
        machine(SimulatedDrive(settle_polls=0, replaced_after=1))
        assert run_cli("burn", iso, "--copies", "3") == cli.SUCCESS
        progress = capsys.readouterr().err.splitlines()
        assert sum(line.endswith("Préparation du graveur…") for line in progress) == 3
        assert sum(line.startswith("100 %  Disque gravé et vérifié") for line in progress) == 3

    def test_what_is_said_follows_the_language(
        self, machine: Machine, iso: Path, run_cli: Run, capsys: pytest.CaptureFixture[str]
    ) -> None:
        machine(SimulatedDrive(settle_polls=0, replaced_after=1))
        assert run_cli("burn", iso, "--copies", "2", "--no-eject", language="en") == cli.SUCCESS
        out = capsys.readouterr().out
        for text in (
            "Copy 1 of 2.",
            "Insert the next disc (copy 2 of 2).",
            "2 copies burned.",
            "Note: the discs are ejected between the copies",
        ):
            assert text in out
        assert "Copie" not in out and "Insérez" not in out and "gravées" not in out


class TestACopyIsAPlainBurn:
    def test_one_copy_says_and_does_what_a_burn_does(
        self, machine: Machine, iso: Path, run_cli: Run, said: Any
    ) -> None:
        plain, one = SimulatedDrive(settle_polls=0), SimulatedDrive(settle_polls=0)
        machine(plain)
        assert run_cli("burn", iso) == cli.SUCCESS
        plain_out, plain_err = said(), said.err
        said.err = ""
        machine(one)
        assert run_cli("burn", iso, "--copies", "1") == cli.SUCCESS
        assert said() == plain_out and said.err == plain_err
        assert one.image == plain.image and one.commands == plain.commands
        assert len(plain_out) == 5 and "Copie" not in "".join(plain_out)

    def test_one_copy_that_fails_ends_like_a_burn_that_fails(
        self, machine: Machine, iso: Path, run_cli: Run, said: Any
    ) -> None:
        machine(SimulatedDrive(settle_polls=0, corrupt_sector=100))
        assert run_cli("burn", iso, "--copies", "1") == cli.PROBLEMS
        assert said()[-1] == (  # and no count of copies
            "Erreur : Le disque gravé diffère de l'image au secteur 100 : il ne faut pas s'y fier."
        )


class TestASeriesThatStops:
    def test_a_copy_that_fails_ends_the_series(
        self, watch: Watch, iso: Path, run_cli: Run, said: Any
    ) -> None:
        drive = SimulatedDrive(settle_polls=0, replaced_after=1)

        def break_the_next_one(look: int) -> None:
            if look == 1:
                drive.fail_write_at = 10  # the second disc cannot be written

        watched = watch(drive, on_look=break_the_next_one)
        assert run_cli("burn", iso, "--copies", "3") == cli.PROBLEMS
        out = said()
        assert out[-2].startswith("Erreur : ") and out[-1] == "Copies gravées : 1 sur 3"
        assert "Copie 3 sur 3." not in out
        assert "Insérez le disque suivant (copie 3 sur 3)." not in out
        assert watched.burns == 2

    def test_a_disc_that_the_burner_could_not_close_ends_the_series(
        self, watch: Watch, iso: Path, run_cli: Run, said: Any
    ) -> None:
        drive = SimulatedDrive(settle_polls=0, replaced_after=1)

        def forget_the_closing(look: int) -> None:
            if look == 1:
                drive.forgets_closing_above = 0

        watched = watch(drive, on_look=forget_the_closing)
        assert run_cli("burn", iso, "--copies", "3") == cli.PROBLEMS
        out = said()
        assert any("n'a toutefois pas pu fermer le disque" in line for line in out)
        assert out[-1] == "Copies gravées : 1 sur 3"  # the disc that is not closed is not counted
        assert watched.burns == 2

    def test_the_first_disc_that_cannot_be_closed(
        self, machine: Machine, iso: Path, run_cli: Run, said: Any
    ) -> None:
        machine(SimulatedDrive(settle_polls=0, forgets_closing_above=0))
        assert run_cli("burn", iso, "--copies", "2") == cli.PROBLEMS
        assert said()[-1] == "Copies gravées : 0 sur 2"

    def test_a_disc_that_cannot_hold_the_image_ends_the_series(
        self, watch: Watch, iso: Path, run_cli: Run, said: Any
    ) -> None:
        drive = SimulatedDrive(settle_polls=0, replaced_after=1)

        def shrink(look: int) -> None:
            if look == 1:
                drive.capacity = 100  # the next disc is too small

        watch(drive, on_look=shrink)
        assert run_cli("burn", iso, "--copies", "2") == cli.PROBLEMS
        assert said()[-1] == "Copies gravées : 1 sur 2"

    def test_a_burner_that_another_program_holds_burns_nothing(
        self, machine: Machine, iso: Path, run_cli: Run, said: Any
    ) -> None:
        drive = SimulatedDrive(settle_polls=0, in_use=True)
        machine(drive)
        assert run_cli("burn", iso, "--copies", "3") == cli.PROBLEMS
        out = said()
        assert "est utilisé par un autre programme" in out[-2]
        assert out[-1] == "Copies gravées : 0 sur 3" and drive.image == b""

    def test_a_burner_that_cannot_be_looked_at_is_burned_all_the_same(
        self,
        machine: Machine,
        monkeypatch: pytest.MonkeyPatch,
        iso: Path,
        run_cli: Run,
        said: Any,
    ) -> None:
        """The first look says nothing (the burn tells why when it cannot go on), as for one disc;
        the look that waits for the next disc is the one that gives up, after five failures."""
        drive = SimulatedDrive(settle_polls=0)
        backend = machine(drive)

        def deaf(_: Drive) -> Disc:
            raise BurnError("Le graveur « S: » ne répond pas : pilote absent")

        monkeypatch.setattr(backend, "disc", deaf)
        assert run_cli("burn", iso, "--copies", "3") == cli.PROBLEMS
        out = said()
        assert not any(line.startswith("Disque :") for line in out)
        assert out[-2:] == [
            "Erreur : Le graveur « S: » ne répond pas : pilote absent",
            "Copies gravées : 1 sur 3",
        ]
        assert drive.finalized  # the first disc was burned


class TestWhatCannotBeDone:
    @pytest.mark.parametrize("copies", ["0", "100", "x", "", "-1", "1.5", "2 ou 3"])
    def test_a_number_of_copies_that_makes_no_sense(
        self,
        machine: Machine,
        iso: Path,
        run_cli: Run,
        copies: str,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        drive = SimulatedDrive(settle_polls=0)
        machine(drive)
        assert run_cli("burn", iso, "--copies", copies) == cli.UNUSABLE
        assert capsys.readouterr().err.strip() == (
            f"bdstyler-cli: nombre de copies « {copies} » incompris : un entier de 1 à 99"
        )
        assert drive.commands == [] and drive.image == b""

    @pytest.mark.parametrize(("text", "count"), [("1", 1), (" 3 ", 3), ("99", 99), ("07", 7)])
    def test_the_numbers_that_do(self, text: str, count: int) -> None:
        assert cli._copies(text) == count
        assert cli._copies(None) == 1

    @pytest.mark.parametrize("copies", ["1", "2"])
    def test_the_tool_of_the_system_burns_one_disc_at_a_time(
        self,
        iso: Path,
        run_cli: Run,
        monkeypatch: pytest.MonkeyPatch,
        copies: str,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        def never(*arguments: object) -> None:
            raise AssertionError("the tool must not be started")

        monkeypatch.setattr(cli, "find_burn_tool", never)
        monkeypatch.setattr(cli, "start_burn", never)
        assert run_cli("burn", iso, "--copies", copies, "--system-tool") == cli.UNUSABLE
        assert capsys.readouterr().err.strip() == (
            "bdstyler-cli: --copies est incompatible avec --system-tool : l'outil du système "
            "grave un disque à la fois"
        )

    def test_the_check_of_a_disc_has_no_copies(
        self, machine: Machine, iso: Path, run_cli: Run, capsys: pytest.CaptureFixture[str]
    ) -> None:
        drive = SimulatedDrive(settle_polls=0)
        machine(drive)
        assert run_cli("burn", iso, "--copies", "2", "--verify-only") == cli.UNUSABLE
        assert capsys.readouterr().err.strip() == (
            "bdstyler-cli: option incompatible avec --verify-only : --copies"
        )
        assert drive.commands == []

    def test_the_help_names_the_option(
        self, run_cli: Run, capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert run_cli("burn", "--help") == cli.SUCCESS
        out = " ".join(capsys.readouterr().out.split())
        assert "--copies NOMBRE" in out
        assert "grave l'image sur ce nombre de disques (1 à 99)" in out
        assert "--copies grave plusieurs disques à la suite" in out


class Blind:
    """A system that does not let BDStyler look at the disc (macOS): a burn is all it does."""

    def __init__(self) -> None:
        self.burns = 0

    def drives(self) -> list[Drive]:
        return [Drive("mac:0", "HL-DT-ST BD-RE BU40N")]

    def disc(self, drive: Drive) -> Disc:
        return Disc(DiscState.UNKNOWN)

    def burn(
        self, image: Path, drive: Drive, options: BurnOptions, context: TaskContext
    ) -> BurnReport:
        self.burns += 1
        return BurnReport(drive, image.stat().st_size, 1.0, 1.0, verified=True, ejected=True)


class TestWhereTheDiscCannotBeLookedAt:
    @pytest.fixture
    def blind(self, monkeypatch: pytest.MonkeyPatch) -> Blind:
        system = Blind()
        monkeypatch.setattr(cli.burning, "backend", lambda: system)
        return system

    def test_several_copies_are_refused_before_anything_is_burned(
        self, blind: Blind, iso: Path, run_cli: Run, said: Any
    ) -> None:
        assert run_cli("burn", iso, "--copies", "2") == cli.PROBLEMS
        assert said()[-1] == (
            "Erreur : Ce système ne laisse pas BDStyler regarder le disque du graveur : il ne peut "
            "pas voir que le disque a été changé entre deux copies. Gravez une copie à la fois."
        )
        assert blind.burns == 0

    def test_one_copy_is_a_plain_burn(
        self, blind: Blind, iso: Path, run_cli: Run, said: Any
    ) -> None:
        assert run_cli("burn", iso, "--copies", "1") == cli.SUCCESS
        assert blind.burns == 1
        assert said()[-2] == "Disque gravé et vérifié : il est identique à l'image."

    def test_hdiutil_is_not_started_for_two_copies(
        self, iso: Path, run_cli: Run, monkeypatch: pytest.MonkeyPatch, said: Any, scsi: Any
    ) -> None:
        def never(command: object) -> None:
            raise AssertionError("hdiutil must not be started")

        mac = HdiutilBackend(
            which=lambda name: "/usr/bin/hdiutil",
            run=lambda command: (0, scsi.HDIUTIL_LIST),
            start=never,  # type: ignore[arg-type]
        )
        monkeypatch.setattr(cli.burning, "backend", lambda: mac)
        assert run_cli("burn", iso, "--copies", "2") == cli.PROBLEMS
        assert said()[-1].startswith("Erreur : Ce système ne laisse pas BDStyler regarder")
