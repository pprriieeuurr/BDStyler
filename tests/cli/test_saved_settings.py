"""``bdstyler-cli burn --saved-settings``: the drive, the speed and the ejection of the last burn
of the burn window, read only when asked, and only where the command line does not say otherwise.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from bdstyler import cli
from bdstyler.burn.simulator import SimulatedDrive
from bdstyler.core.settings import SettingsStore

Machine = Callable[..., object]

#: WRITE(10).
WRITE = 0x2A


def burn(*args: str | Path, **saved: Any) -> int:
    """``bdstyler-cli burn ARGS`` for a user whose burn window left ``saved`` in the settings."""
    store = SettingsStore(None, environ={})
    store.settings.language = "fr"
    for name, value in saved.items():
        setattr(store.settings, name, value)
    return cli.main(["burn", *map(str, args)], settings=store)


@pytest.fixture
def drives(machine: Machine) -> tuple[SimulatedDrive, SimulatedDrive]:
    """The burners S: and T: of the machine, each with a blank disc."""
    simulated = SimulatedDrive(settle_polls=0), SimulatedDrive(settle_polls=0)
    machine(*simulated)
    return simulated


def written(drive: SimulatedDrive) -> bool:
    return any(command[0] == WRITE for command in drive.commands)


#: What the last burn of the window used: the drive T:, 4×, no ejection.
LAST = {"burn_drive": "T:", "burn_speed": 17984, "burn_eject": False}


class TestSavedSettings:
    def test_taken_when_asked(
        self,
        drives: tuple[SimulatedDrive, SimulatedDrive],
        iso: Path,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        first, second = drives
        assert burn("--saved-settings", iso, **LAST) == cli.SUCCESS
        assert (written(first), written(second)) == (False, True)
        assert second.speeds_asked[0] == 17984  # the disc is closed at the slowest
        assert second.ejections == 0
        out = capsys.readouterr().out
        assert "Graveur : T: — BDSTYLER SIMULATED BD-R 1\n" in out
        assert "Vitesse de la dernière gravure : 4×\n" in out

    def test_never_without_it(
        self, drives: tuple[SimulatedDrive, SimulatedDrive], iso: Path
    ) -> None:
        first, second = drives
        assert burn(iso, **LAST) == cli.SUCCESS
        assert (written(first), written(second)) == (True, False)
        assert first.speeds_asked == [8992]  # the careful speed
        assert first.ejections == 1

    def test_the_command_line_wins(
        self,
        drives: tuple[SimulatedDrive, SimulatedDrive],
        iso: Path,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        first, second = drives
        args = ["--saved-settings", "--drive", "S:", "--speed", "6", iso]
        assert burn(*args, **LAST) == cli.SUCCESS
        assert (written(first), written(second)) == (True, False)
        assert first.speeds_asked[0] == 26976
        assert first.ejections == 0  # as saved: the command line says nothing of it
        assert "dernière gravure" not in capsys.readouterr().out

    def test_without_any_burn_yet(
        self,
        drives: tuple[SimulatedDrive, SimulatedDrive],
        iso: Path,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        first, _second = drives
        assert burn("--saved-settings", iso) == cli.SUCCESS
        assert written(first)
        assert first.ejections == 1
        assert "aucune gravure n'a encore été faite" in capsys.readouterr().out

    def test_the_drive_is_gone(
        self,
        drives: tuple[SimulatedDrive, SimulatedDrive],
        iso: Path,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        assert burn("--saved-settings", iso, burn_drive="Z:") == cli.UNUSABLE
        assert "aucun graveur « Z: »" in capsys.readouterr().err
        assert not any(written(drive) for drive in drives)

    def test_checking_a_disc(
        self, drives: tuple[SimulatedDrive, SimulatedDrive], iso: Path
    ) -> None:
        second = drives[1]
        assert burn("--drive", "T:", "--no-eject", iso) == cli.SUCCESS
        assert burn("--verify-only", "--saved-settings", iso, **LAST) == cli.SUCCESS
        assert second.ejections == 0

    def test_not_for_the_tool_of_the_system(
        self, iso: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert burn("--saved-settings", "--system-tool", iso, **LAST) == cli.UNUSABLE
        assert "--saved-settings est incompatible avec --system-tool" in capsys.readouterr().err
