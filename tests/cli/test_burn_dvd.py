"""``bdstyler-cli burn`` on a machine that also has DVD (EXPERIMENTAL): which drive burns or is
checked, and what a series of copies takes for its next disc. The image of a Blu-ray disc is not
burned on a DVD while a Blu-ray disc waits in another drive, nor an AVCHD image on a Blu-ray disc
while a DVD does. The engine is the real one, on simulated drives."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from bdstyler import cli
from bdstyler.burn.engine import MmcBackend
from bdstyler.burn.simulator import SimulatedDrive

Run = Callable[..., int]
Machine = Callable[..., MmcBackend]
Watch = Callable[..., Any]

BD_R, BD_RE, PLUS_R, DASH_R, DVD_ROM, BD_ROM = 0x41, 0x43, 0x1B, 0x11, 0x10, 0x40
NEEDS_OVERWRITE = "ajoutez --overwrite"


def of_version(folder: Path, version: str) -> Path:
    """The disc folder ``folder``, its index saying ``version``: "0200" of a Blu-ray disc,
    "0100" of an AVCHD one."""
    (folder / "BDMV" / "index.bdmv").write_bytes(b"INDX" + version.encode("ascii") + bytes(148))
    return folder


def image_of(folder: Path, out: Path) -> Path:
    udfkit = pytest.importorskip("udfkit.bluray")
    udfkit.write_image(str(folder), str(out), "ESSAI")
    return out


def dvd(**kwargs: Any) -> SimulatedDrive:
    return SimulatedDrive(profile=PLUS_R, settle_polls=0, **kwargs)


def bd(**kwargs: Any) -> SimulatedDrive:
    return SimulatedDrive(settle_polls=0, **kwargs)


def drive_of(out: list[str]) -> str:
    """The letter of the drive that the command said it uses."""
    return next(line for line in out if line.startswith("Graveur : ")).split()[2]


def warnings(out: list[str]) -> list[str]:
    return [line for line in out if line.startswith("Avertissement : ")]


class TestTheDriveThatBurns:
    @pytest.mark.parametrize("version", ["0200", "0100"], ids=["blu-ray", "avchd"])
    def test_the_disc_of_the_family_of_the_image(
        self,
        machine: Machine,
        disc_folder: Path,
        iso_spy: Any,
        run_cli: Run,
        said: Any,
        version: str,
    ) -> None:
        other, right = (dvd(), bd()) if version == "0200" else (bd(), dvd())
        machine(other, right)  # the other one first
        assert run_cli("burn", of_version(disc_folder, version)) == cli.SUCCESS
        out = said()
        assert drive_of(out) == "T:" and warnings(out) == []
        assert right.finalized and other.image == b""

    def test_a_blu_ray_disc_with_data_is_asked_about_rather_than_a_blank_dvd_burned(
        self, machine: Machine, disc_folder: Path, iso_spy: Any, run_cli: Run, said: Any
    ) -> None:
        blank, held = dvd(), bd(profile=BD_RE, data=bytearray(b"\x5a" * 2048 * 300))
        machine(blank, held)
        assert run_cli("burn", disc_folder) == cli.PROBLEMS
        out = said()
        assert drive_of(out) == "T:" and NEEDS_OVERWRITE in out[-1]
        assert blank.image == b"" and iso_spy.builds == []

    def test_a_blank_disc_that_loads_is_waited_for_rather_than_one_erased(
        self, machine: Machine, disc_folder: Path, iso_spy: Any, run_cli: Run, said: Any
    ) -> None:
        kept = b"\x5a" * 2048 * 300
        held, blank = bd(profile=BD_RE, data=bytearray(kept)), bd(loading_polls=3)
        machine(held, blank)
        assert run_cli("burn", disc_folder, "--overwrite") == cli.SUCCESS
        assert drive_of(said()) == "T:" and blank.finalized and held.image == kept

    def test_a_disc_that_cannot_hold_the_image_is_passed_over(
        self, machine: Machine, disc_folder: Path, iso_spy: Any, run_cli: Run, said: Any
    ) -> None:
        small, large = dvd(capacity=100), dvd()
        machine(small, large)
        assert run_cli("burn", of_version(disc_folder, "0100")) == cli.SUCCESS
        assert drive_of(said()) == "T:" and large.finalized and small.image == b""

    def test_a_blank_dvd_alone_takes_a_blu_ray_after_a_warning(
        self, machine: Machine, disc_folder: Path, iso_spy: Any, run_cli: Run, said: Any
    ) -> None:
        drive = dvd()
        machine(drive)
        assert run_cli("burn", disc_folder) == cli.SUCCESS
        out = said()
        assert len(warnings(out)) == 1 and "AVCHD" in warnings(out)[0] and drive.finalized

    def test_a_drive_still_looking_at_its_disc_is_waited_for_before_the_warning(
        self, machine: Machine, disc_folder: Path, iso_spy: Any, run_cli: Run, said: Any
    ) -> None:
        drive = dvd(loading_polls=1)
        machine(drive)
        assert run_cli("burn", disc_folder) == cli.SUCCESS
        out = said()
        assert "Disque : Le graveur n'est pas prêt : il examine peut-être son disque." in out
        assert len(warnings(out)) == 1 and drive.finalized

    def test_a_blu_ray_disc_that_loads_is_waited_for_rather_than_a_dvd_burned(
        self, machine: Machine, disc_folder: Path, iso_spy: Any, run_cli: Run, said: Any
    ) -> None:
        other, right = dvd(), bd(loading_polls=3)
        machine(other, right)
        assert run_cli("burn", disc_folder) == cli.SUCCESS
        out = said()
        assert any(line.startswith("En attente de T:") for line in out)
        assert drive_of(out) == "T:" and warnings(out) == []
        assert right.finalized and other.image == b""

    @pytest.mark.parametrize(
        ("version", "profile"),
        [("0200", DVD_ROM), ("0100", BD_ROM)],
        ids=["a Blu-ray image on a pressed DVD", "an AVCHD image on a pressed Blu-ray"],
    )
    def test_a_disc_that_cannot_be_burned_is_not_advised_about(
        self,
        machine: Machine,
        disc_folder: Path,
        tmp_path: Path,
        run_cli: Run,
        said: Any,
        version: str,
        profile: int,
    ) -> None:
        image = image_of(of_version(disc_folder, version), tmp_path / "disc.iso")
        drive = SimulatedDrive(profile=profile, settle_polls=0)
        machine(drive)
        assert run_cli("burn", image) == cli.PROBLEMS  # a folder is refused before any advice
        out = said()
        assert warnings(out) == [] and drive.image == b""


class TestTheSeries:
    def test_a_dvd_put_among_the_blu_ray_discs_is_left_and_another_awaited(
        self,
        watch: Watch,
        monkeypatch: pytest.MonkeyPatch,
        disc_folder: Path,
        iso_spy: Any,
        run_cli: Run,
        said: Any,
    ) -> None:
        change = SimulatedDrive.new_disc
        put_in = iter([PLUS_R, BD_R])  # a DVD by mistake, then a BD-R

        def hand(drive: SimulatedDrive) -> None:
            change(drive)
            drive.profile = next(put_in)

        monkeypatch.setattr(SimulatedDrive, "new_disc", hand)
        drive = bd(replaced_after=1)
        looks_at_the_dvd: list[int] = []

        def take_the_dvd_out(look: int) -> None:
            if drive.profile == PLUS_R and not drive.ejected:
                looks_at_the_dvd.append(look)
                if len(looks_at_the_dvd) == 3:
                    drive.ejected = True

        watched = watch(drive, on_look=take_the_dvd_out)
        assert run_cli("burn", disc_folder, "--copies", "2") == cli.SUCCESS
        out = said()
        refused = (
            "Les copies se font sur des disques Blu-ray, comme la première : retirez ce DVD+R et "
            "insérez le suivant."
        )
        assert out.count(refused) == 1
        assert watched.burns == 2 and drive.profile == BD_R and drive.finalized
        assert warnings(out) == []

    def test_a_series_begun_on_dvds_goes_on_with_dvds(
        self, watch: Watch, disc_folder: Path, iso_spy: Any, run_cli: Run, said: Any
    ) -> None:
        drive = dvd(replaced_after=1)
        watched = watch(drive)
        assert run_cli("burn", disc_folder, "--copies", "2") == cli.SUCCESS
        out = said()
        assert watched.burns == 2 and len(warnings(out)) == 2  # said of each disc


class TestTheCheck:
    def test_the_written_disc_of_the_family_of_the_image_is_checked(
        self,
        machine: Machine,
        disc_folder: Path,
        iso: Path,
        tmp_path: Path,
        run_cli: Run,
        said: Any,
    ) -> None:
        image = image_of(disc_folder, tmp_path / "disc.iso")
        other, copy = dvd(), bd()
        machine(other, copy)
        assert run_cli("burn", iso, "--drive", "S:", "--no-eject") == cli.SUCCESS
        assert run_cli("burn", image, "--drive", "T:", "--no-eject") == cli.SUCCESS
        said()
        assert run_cli("burn", image, "--verify-only") == cli.SUCCESS
        assert drive_of(said()) == "T:"

    def test_a_dvd_r_whose_track_is_reserved_is_not_taken_for_a_written_one(
        self,
        machine: Machine,
        disc_folder: Path,
        tmp_path: Path,
        run_cli: Run,
        said: Any,
    ) -> None:
        image = image_of(of_version(disc_folder, "0100"), tmp_path / "disc.iso")
        reserved, written = SimulatedDrive(profile=DASH_R, settle_polls=0), dvd()
        reserved.reserved_blocks = 100  # a burn was stopped before it wrote
        machine(reserved, written)
        assert run_cli("burn", image, "--drive", "T:", "--no-eject") == cli.SUCCESS
        said()
        assert run_cli("burn", image, "--verify-only") == cli.SUCCESS
        assert drive_of(said()) == "T:"

    def test_a_disc_that_loads_is_waited_for_before_another_is_checked(
        self, machine: Machine, disc_folder: Path, tmp_path: Path, run_cli: Run, said: Any
    ) -> None:
        image = image_of(disc_folder, tmp_path / "disc.iso")
        other, copy = dvd(), bd()
        machine(other, copy)
        assert run_cli("burn", image, "--drive", "S:", "--no-eject") == cli.SUCCESS
        assert run_cli("burn", image, "--drive", "T:", "--no-eject") == cli.SUCCESS
        said()
        copy.loading_polls = 3  # put back a moment ago
        assert run_cli("burn", image, "--verify-only") == cli.SUCCESS
        assert drive_of(said()) == "T:"

    def test_a_blu_ray_read_as_bd_rom_is_not_taken_for_the_copy_of_an_avchd_image(
        self, machine: Machine, disc_folder: Path, tmp_path: Path, run_cli: Run, said: Any
    ) -> None:
        image = image_of(of_version(disc_folder, "0100"), tmp_path / "disc.iso")
        other, written = SimulatedDrive(profile=BD_ROM, settle_polls=0), dvd()
        machine(other, written)
        assert run_cli("burn", image, "--drive", "T:", "--no-eject") == cli.SUCCESS
        said()
        assert run_cli("burn", image, "--verify-only") == cli.SUCCESS
        assert drive_of(said()) == "T:"

    def test_a_pressed_dvd_is_not_taken_for_a_written_disc(
        self, machine: Machine, disc_folder: Path, tmp_path: Path, run_cli: Run, said: Any
    ) -> None:
        image = image_of(of_version(disc_folder, "0100"), tmp_path / "disc.iso")
        pressed, written = SimulatedDrive(profile=DVD_ROM, settle_polls=0), dvd()
        machine(pressed, written)
        assert run_cli("burn", image, "--drive", "T:", "--no-eject") == cli.SUCCESS
        said()
        assert run_cli("burn", image, "--verify-only") == cli.SUCCESS
        assert drive_of(said()) == "T:"
