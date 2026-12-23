"""``bdstyler-cli burn IMAGE --verify-only``: a disc that was burned before is read and compared
with its image, on a simulated drive; nothing is written."""

from __future__ import annotations

import re
import signal
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from bdstyler import cli
from bdstyler.burn.engine import MmcBackend
from bdstyler.burn.job import Drive, VerifyReport
from bdstyler.burn.macos import HdiutilBackend
from bdstyler.burn.simulator import SimulatedDrive
from bdstyler.tasks import TaskContext

Run = Callable[..., int]
Machine = Callable[..., MmcBackend]


@pytest.fixture
def written(machine: Machine, iso: Path, run_cli: Run) -> SimulatedDrive:
    """The machine has one burner, which holds a disc that was burned with ``iso``."""
    drive = SimulatedDrive(settle_polls=0)
    machine(drive)
    assert run_cli("burn", iso, "--no-eject") == cli.SUCCESS
    drive.commands.clear()
    return drive


class TestACheckThatGoesWell:
    def test_a_disc_identical_to_its_image(
        self, written: SimulatedDrive, iso: Path, run_cli: Run, capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert run_cli("burn", iso, "--verify-only") == cli.SUCCESS
        said = capsys.readouterr()
        lines = said.out.splitlines()
        assert lines[:3] == [
            "Graveur : S: — BDSTYLER SIMULATED BD-R",
            "Image : film.iso (1 Mo)",
            "Disque vérifié : il est identique à l'image.",
        ]
        assert re.fullmatch(r"Durée : 0 min 0\d s", lines[3]) and len(lines) == 4
        assert not any(line.startswith("Disque :") for line in lines)  # a burn says that
        progress = said.err.splitlines()
        assert progress[0].endswith("Préparation du graveur…")
        assert any("Vérification" in line for line in progress)
        assert progress[-1].startswith("100 %")

    def test_the_disc_is_ejected_unless_asked_not_to(
        self, written: SimulatedDrive, iso: Path, run_cli: Run
    ) -> None:
        assert run_cli("burn", iso, "--verify-only", "--no-eject") == cli.SUCCESS
        assert not written.ejected
        assert run_cli("burn", iso, "--verify-only") == cli.SUCCESS
        assert written.ejected and written.ejections == 1

    def test_nothing_is_written(
        self, written: SimulatedDrive, iso: Path, run_cli: Run, scsi: Any
    ) -> None:
        before = written.image
        assert run_cli("burn", iso, "--verify-only") == cli.SUCCESS
        opcodes = {command[0] for command in written.commands}
        assert opcodes <= scsi.READING and not opcodes & scsi.WRITING
        assert written.image == before and not written.locked and not written.claimed

    def test_what_is_said_follows_the_language(
        self, written: SimulatedDrive, iso: Path, run_cli: Run, capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert run_cli("burn", iso, "--verify-only", language="en") == cli.SUCCESS
        said = capsys.readouterr()
        assert "Disc verified: it is identical to the image." in said.out
        assert "Graveur" not in said.out and "Vérification" not in said.err
        assert "Verifying" in said.err

    @pytest.mark.parametrize("name", ["T:", "t", "sim:1", "bdstyler simulated bd-r 1"])
    def test_the_drive_can_be_named(
        self, machine: Machine, iso: Path, run_cli: Run, name: str
    ) -> None:
        blank, burned = SimulatedDrive(settle_polls=0), SimulatedDrive(settle_polls=0)
        machine(blank, burned)
        assert run_cli("burn", iso, "--drive", "T:", "--no-eject") == cli.SUCCESS
        assert run_cli("burn", iso, "--verify-only", "--drive", name) == cli.SUCCESS
        assert not blank.commands or blank.image == b""

    def test_the_drive_is_the_first_one_that_holds_a_written_disc(
        self,
        machine: Machine,
        iso: Path,
        run_cli: Run,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        blank, burned, other = (SimulatedDrive(settle_polls=0) for _ in range(3))
        machine(blank, burned, other)
        assert run_cli("burn", iso, "--drive", "T:", "--no-eject") == cli.SUCCESS
        assert run_cli("burn", iso, "--drive", "U:", "--no-eject") == cli.SUCCESS
        capsys.readouterr()
        assert run_cli("burn", iso, "--verify-only", "--no-eject") == cli.SUCCESS
        assert capsys.readouterr().out.splitlines()[0] == (
            "Graveur : T: — BDSTYLER SIMULATED BD-R 1"
        )

    def test_a_rewritable_disc_is_checked_too(
        self, machine: Machine, iso: Path, run_cli: Run
    ) -> None:
        drive = SimulatedDrive(settle_polls=0, profile=0x43)
        machine(drive)
        assert run_cli("burn", iso, "--no-eject") == cli.SUCCESS
        assert run_cli("burn", iso, "--verify-only", "--no-eject") == cli.SUCCESS


class TestACheckThatFails:
    def test_a_disc_that_differs(
        self, written: SimulatedDrive, iso: Path, run_cli: Run, capsys: pytest.CaptureFixture[str]
    ) -> None:
        written.corrupt_sector = 100
        assert run_cli("burn", iso, "--verify-only") == cli.PROBLEMS
        assert capsys.readouterr().out.splitlines()[-1] == (
            "Erreur : Le disque gravé diffère de l'image au secteur 100 : il ne faut pas s'y fier."
        )
        assert not written.ejected

    def test_a_disc_that_does_not_read(
        self, written: SimulatedDrive, iso: Path, run_cli: Run, capsys: pytest.CaptureFixture[str]
    ) -> None:
        written.fail_read_at = 40
        assert run_cli("burn", iso, "--verify-only") == cli.PROBLEMS
        assert "ne se relit pas au secteur 32" in capsys.readouterr().out

    def test_a_blank_disc(
        self, machine: Machine, iso: Path, run_cli: Run, capsys: pytest.CaptureFixture[str]
    ) -> None:
        drive = SimulatedDrive(settle_polls=0)
        machine(drive)
        assert run_cli("burn", iso, "--verify-only") == cli.PROBLEMS
        assert capsys.readouterr().out.splitlines()[-1] == (
            "Erreur : Le disque du graveur est vierge : il n'y a rien à vérifier."
        )
        assert 0x28 not in {command[0] for command in drive.commands}

    def test_a_drive_without_a_disc_is_a_problem_as_for_a_burn(
        self, machine: Machine, iso: Path, run_cli: Run, capsys: pytest.CaptureFixture[str]
    ) -> None:
        drive = SimulatedDrive(settle_polls=0, loaded=False)
        machine(drive)
        assert run_cli("burn", iso, "--verify-only") == cli.PROBLEMS
        assert capsys.readouterr().out.splitlines()[-1] == "Erreur : Aucun disque dans le graveur."
        assert run_cli("burn", iso) == cli.PROBLEMS  # the same code as a burn without a disc

    def test_a_drive_that_another_program_holds(
        self, written: SimulatedDrive, iso: Path, run_cli: Run, capsys: pytest.CaptureFixture[str]
    ) -> None:
        written.in_use = True
        assert run_cli("burn", iso, "--verify-only") == cli.PROBLEMS
        assert "est utilisé par un autre programme" in capsys.readouterr().out

    def test_macos_cannot_read_a_disc_without_burning_it(
        self,
        iso: Path,
        run_cli: Run,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
        scsi: Any,
    ) -> None:
        mac = HdiutilBackend(
            which=lambda name: "/usr/bin/hdiutil", run=lambda command: (0, scsi.HDIUTIL_LIST)
        )
        monkeypatch.setattr(cli.burning, "backend", lambda: mac)
        assert run_cli("burn", iso, "--verify-only") == cli.PROBLEMS
        out = capsys.readouterr().out.splitlines()
        assert out[0].startswith("Graveur : ") and out[-1].startswith("Erreur : macOS ne relit pas")

    def test_where_bdstyler_reads_nothing_itself(
        self, iso: Path, run_cli: Run, capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert run_cli("burn", iso, "--verify-only") == cli.PROBLEMS  # no engine for this system
        assert capsys.readouterr().out.strip() == (
            "Erreur : BDStyler ne relit pas de disque lui-même sur ce système."
        )


class TestACommandThatMakesNoSense:
    def test_an_image_that_does_not_exist(
        self,
        written: SimulatedDrive,
        tmp_path: Path,
        run_cli: Run,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        assert run_cli("burn", tmp_path / "absente.iso", "--verify-only") == cli.UNUSABLE
        assert "est introuvable" in capsys.readouterr().err
        assert run_cli("burn", "--verify-only") == cli.UNUSABLE
        assert "aucune image à graver n'est donnée" in capsys.readouterr().err
        assert written.commands == []

    def test_a_folder_is_no_image(
        self, written: SimulatedDrive, tmp_path: Path, run_cli: Run
    ) -> None:
        assert run_cli("burn", tmp_path, "--verify-only") == cli.UNUSABLE
        assert written.commands == []

    def test_a_drive_that_the_machine_does_not_have(
        self,
        written: SimulatedDrive,
        iso: Path,
        run_cli: Run,
        capsys: pytest.CaptureFixture[str],
        scsi: Any,
    ) -> None:
        assert run_cli("burn", iso, "--verify-only", "--drive", "Z:") == cli.UNUSABLE
        assert capsys.readouterr().err.strip() == (
            "bdstyler-cli: aucun graveur « Z: » ; ceux de la machine : S: — BDSTYLER SIMULATED BD-R"
        )
        # the disc of the machine was only looked at to name the drives: nothing was read or sent
        assert not {command[0] for command in written.commands} & (scsi.WRITING | {0x28})

    def test_a_machine_without_a_burner(
        self,
        iso: Path,
        run_cli: Run,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        monkeypatch.setattr(cli.burning, "backend", lambda: MmcBackend(list, SimulatedDrive))
        assert run_cli("burn", iso, "--verify-only") == cli.UNUSABLE
        assert "aucun graveur n'a été trouvé" in capsys.readouterr().err

    @pytest.mark.parametrize(
        ("options", "named"),
        [
            (["--speed", "4"], "--speed"),
            (["--overwrite"], "--overwrite"),
            (["--no-verify"], "--no-verify"),
            (["--copies", "2"], "--copies"),
            (["--copies", "1"], "--copies"),  # given is enough: it makes no sense for a check
            (["--system-tool"], "--system-tool"),
        ],
    )
    def test_what_only_a_burn_does_is_refused(
        self,
        written: SimulatedDrive,
        iso: Path,
        run_cli: Run,
        options: list[str],
        named: str,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        assert run_cli("burn", iso, "--verify-only", *options) == cli.UNUSABLE
        assert capsys.readouterr().err.strip() == (
            f"bdstyler-cli: option incompatible avec --verify-only : {named}"
        )
        assert written.commands == []  # nothing was asked of the drive

    def test_several_options_are_named_together(
        self, written: SimulatedDrive, iso: Path, run_cli: Run, capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert run_cli("burn", iso, "--verify-only", "--speed", "2", "--overwrite") == cli.UNUSABLE
        assert capsys.readouterr().err.strip() == (
            "bdstyler-cli: options incompatibles avec --verify-only : --speed ; --overwrite"
        )

    def test_the_help_lists_the_option(
        self, run_cli: Run, capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert run_cli("burn", "--help") == cli.SUCCESS
        # an option may be wrapped at one of its hyphens
        out = " ".join(capsys.readouterr().out.split()).replace("- ", "-")
        assert "--verify-only" in out
        assert "relit un disque déjà gravé et le compare à l'image, sans rien écrire" in out
        assert "seuls --drive, --no-eject et --saved-settings s'y ajoutent" in out


class TestCtrlC:
    @pytest.fixture
    def pressed(
        self, written: SimulatedDrive, monkeypatch: pytest.MonkeyPatch
    ) -> Callable[[Callable[[TaskContext], None]], None]:
        """Puts in the machine the same burner, whose check does ``act`` with its context."""
        backend = cli.burning.backend()
        assert backend is not None

        def install(act: Callable[[TaskContext], None]) -> None:
            class Pressed:
                drives = backend.drives
                disc = backend.disc

                def verify(
                    self, image: Path, drive: Drive, context: TaskContext, *, eject: bool = False
                ) -> VerifyReport:
                    act(context)
                    return backend.verify(image, drive, context, eject=eject)

            monkeypatch.setattr(cli.burning, "backend", Pressed)

        return install

    def test_ctrl_c_stops_the_check_and_leaves_the_disc_as_it_was(
        self,
        written: SimulatedDrive,
        pressed: Callable[[Callable[[TaskContext], None]], None],
        iso: Path,
        run_cli: Run,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        before = signal.getsignal(signal.SIGINT)
        pressed(lambda context: signal.raise_signal(signal.SIGINT))
        assert run_cli("burn", iso, "--verify-only") == cli.INTERRUPTED
        said = capsys.readouterr()
        assert said.out.splitlines()[-1] == (
            "Vérification interrompue : rien n'a été écrit, le disque n'a pas été touché."
        )
        assert "Arrêt en cours…" in said.err
        assert not written.locked and not written.claimed and not written.ejected
        assert 0x28 not in {command[0] for command in written.commands}  # stopped before reading
        assert signal.getsignal(signal.SIGINT) is before

    def test_a_second_ctrl_c_interrupts_at_once(
        self,
        written: SimulatedDrive,
        pressed: Callable[[Callable[[TaskContext], None]], None],
        iso: Path,
        run_cli: Run,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        def twice(context: TaskContext) -> None:
            signal.raise_signal(signal.SIGINT)
            signal.raise_signal(signal.SIGINT)

        pressed(twice)
        assert run_cli("burn", iso, "--verify-only") == cli.INTERRUPTED
        assert capsys.readouterr().out.splitlines()[-1] == (
            "Vérification interrompue : rien n'a été écrit, le disque n'a pas été touché."
        )
