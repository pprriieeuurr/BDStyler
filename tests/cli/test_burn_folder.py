"""``bdstyler-cli burn FOLDER``: a disc folder is written as an ISO image, burned, and the image
erased whatever the end; ``--system-tool`` keeps it. The engine is the real one, on simulated
drives, and the image maker is udfkit's (``iso_spy`` watches it)."""

from __future__ import annotations

import signal
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from bdstyler import cli
from bdstyler.burn.engine import MmcBackend
from bdstyler.burn.job import BurnOptions, BurnReport, Drive
from bdstyler.burn.macos import HdiutilBackend
from bdstyler.burn.simulator import SimulatedDrive
from bdstyler.burn.system_tool import BurnTool
from bdstyler.core import folder_image
from bdstyler.core.folder_image import least_image_size
from bdstyler.tasks import BackendError, TaskContext

Run = Callable[..., int]
Machine = Callable[..., MmcBackend]
Watch = Callable[..., Any]
Images = Callable[[Path], list[Path]]

TOOL = BurnTool("Graveur d'essai", Path("graveur"), ("{image}",))


@pytest.fixture(autouse=True)
def no_waiting(monkeypatch: pytest.MonkeyPatch) -> None:
    """An image that cannot be erased is tried again after a pause: nobody waits for it."""
    monkeypatch.setattr(folder_image, "_REMOVE_PAUSE", 0.0)


@pytest.fixture
def drive(machine: Machine) -> SimulatedDrive:
    """The machine has one burner, with a blank BD-R in it."""
    simulated = SimulatedDrive(settle_polls=0)
    machine(simulated)
    return simulated


class TestABurnFromAFolder:
    def test_the_folder_is_imaged_burned_and_the_image_erased(
        self,
        drive: SimulatedDrive,
        disc_folder: Path,
        iso_spy: Any,
        images_left: Images,
        run_cli: Run,
        said: Any,
    ) -> None:
        assert run_cli("burn", disc_folder) == cli.SUCCESS
        assert said() == [
            "Graveur : S: — BDSTYLER SIMULATED BD-R",
            "Disque : BD-R vierge, 25,0 Go (BDSTYL-SIM-000)",
            "Dossier : Mon disque",
            "Image temporaire : MON_DISQUE.iso (1 Mo)",
            "Disque gravé et vérifié : il est identique à l'image.",
            "Durée : # min ## s",
        ]
        assert drive.finalized and drive.ejected
        assert images_left(disc_folder) == []
        assert len(iso_spy.builds) == 1 and iso_spy.builds[0].parent.parent == disc_folder.parent

    def test_the_disc_holds_the_image_that_was_written(
        self, drive: SimulatedDrive, disc_folder: Path, iso_spy: Any, run_cli: Run
    ) -> None:
        assert run_cli("burn", disc_folder) == cli.SUCCESS
        assert drive.image == iso_spy.written[0]
        assert len(iso_spy.written[0]) % 2048 == 0

    def test_the_progress_says_the_image_first_then_the_burn(
        self, drive: SimulatedDrive, disc_folder: Path, iso_spy: Any, run_cli: Run, said: Any
    ) -> None:
        assert run_cli("burn", disc_folder) == cli.SUCCESS
        said()
        steps = [line[7:] for line in said.err.splitlines()]
        assert steps[0] == "Écriture de l'image ISO"
        assert "Calcul des empreintes SHA-256" in steps
        first_burn = next(at for at, step in enumerate(steps) if step.startswith("Préparation"))
        assert steps.index("Image ISO terminée") < first_burn

    def test_what_is_said_follows_the_language(
        self, drive: SimulatedDrive, disc_folder: Path, iso_spy: Any, run_cli: Run, said: Any
    ) -> None:
        assert run_cli("burn", disc_folder, language="en") == cli.SUCCESS
        lines = said()
        assert lines[2:4] == ["Folder: Mon disque", "Temporary image: MON_DISQUE.iso (1 MB)"]
        assert "Écriture" not in said.err and "Writing the ISO image" in said.err

    def test_the_options_of_a_burn_are_the_same_as_for_an_image(
        self, machine: Machine, watch: Watch, disc_folder: Path, iso_spy: Any, run_cli: Run
    ) -> None:
        watched = watch(SimulatedDrive(settle_polls=0))
        assert (
            run_cli("burn", disc_folder, "--speed", "4", "--no-verify", "--no-eject") == cli.SUCCESS
        )
        assert watched.options == [BurnOptions(factor=4, verify=False, eject=False)]

    def test_a_folder_given_relative_to_where_the_command_runs(
        self,
        drive: SimulatedDrive,
        disc_folder: Path,
        iso_spy: Any,
        images_left: Images,
        run_cli: Run,
        said: Any,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        monkeypatch.chdir(disc_folder.parent)
        assert run_cli("burn", disc_folder.name) == cli.SUCCESS
        assert said()[2] == "Dossier : Mon disque" and images_left(disc_folder) == []
        monkeypatch.chdir(disc_folder)
        drive.new_disc()
        assert run_cli("burn", ".") == cli.SUCCESS  # the folder that one stands in
        assert said()[2] == "Dossier : Mon disque" and images_left(disc_folder) == []
        monkeypatch.chdir(disc_folder / "BDMV")
        drive.new_disc()
        assert run_cli("burn", "..") == cli.SUCCESS  # the folder above the one that one stands in
        assert said()[2] == "Dossier : Mon disque" and images_left(disc_folder) == []
        # the image is made beside the folder it stands for, never inside what it images
        assert len(iso_spy.builds) == 3
        assert all(disc_folder not in build.parents for build in iso_spy.builds)
        assert {build.parent.parent for build in iso_spy.builds} == {disc_folder.parent}

    def test_a_disc_folder_with_spaces_and_accents_makes_a_clean_label(
        self, drive: SimulatedDrive, tmp_path: Path, iso_spy: Any, run_cli: Run, said: Any
    ) -> None:
        folder = tmp_path / "Été 2026 — mariage de Léa"
        (folder / "BDMV").mkdir(parents=True)
        (folder / "BDMV" / "index.bdmv").write_bytes(b"INDX0200" + bytes(148))
        assert run_cli("burn", folder) == cli.SUCCESS
        assert said()[3].startswith("Image temporaire : ETE_2026_MARIAGE_DE_LEA.iso (")

    def test_an_image_or_a_file_is_burned_as_before(
        self,
        drive: SimulatedDrive,
        iso: Path,
        iso_spy: Any,
        run_cli: Run,
        said: Any,
        on_disc: Any,
    ) -> None:
        assert run_cli("burn", iso) == cli.SUCCESS
        assert said()[:3] == [
            "Graveur : S: — BDSTYLER SIMULATED BD-R",
            "Disque : BD-R vierge, 25,0 Go (BDSTYL-SIM-000)",
            "Image : film.iso (1 Mo)",
        ]
        assert drive.image == on_disc(iso) and iso_spy.builds == []


class TestTheImageIsErased:
    def test_after_a_burn_that_fails(
        self,
        machine: Machine,
        disc_folder: Path,
        iso_spy: Any,
        images_left: Images,
        run_cli: Run,
        said: Any,
    ) -> None:
        broken = SimulatedDrive(settle_polls=0, fail_write_at=100)
        machine(broken)
        assert run_cli("burn", disc_folder) == cli.PROBLEMS
        assert said()[-1].startswith("Erreur : ")
        assert len(iso_spy.builds) == 1 and images_left(disc_folder) == []

    def test_after_ctrl_c_during_the_burn(
        self,
        watch: Watch,
        disc_folder: Path,
        iso_spy: Any,
        images_left: Images,
        run_cli: Run,
        said: Any,
    ) -> None:
        pressed: list[int] = []

        def press(number: int, message: str) -> None:
            if message.startswith("Gravure : ") and not pressed:
                pressed.append(number)
                signal.raise_signal(signal.SIGINT)

        drive = SimulatedDrive(settle_polls=0, seconds_per_megabyte=2.0)
        watch(drive, on_progress=press)
        assert run_cli("burn", disc_folder) == cli.INTERRUPTED
        assert said()[-1] == "Gravure interrompue : le disque est incomplet et ne peut plus servir."
        assert images_left(disc_folder) == [] and not drive.claimed

    def test_after_a_second_ctrl_c_during_the_burn(
        self,
        watch: Watch,
        disc_folder: Path,
        iso_spy: Any,
        images_left: Images,
        run_cli: Run,
    ) -> None:
        def press(number: int, message: str) -> None:
            if message.startswith("Gravure : "):
                signal.raise_signal(signal.SIGINT)
                signal.raise_signal(signal.SIGINT)

        watch(SimulatedDrive(settle_polls=0, seconds_per_megabyte=2.0), on_progress=press)
        assert run_cli("burn", disc_folder) == cli.INTERRUPTED
        assert images_left(disc_folder) == []

    def test_after_ctrl_c_while_the_image_is_written(
        self,
        drive: SimulatedDrive,
        disc_folder: Path,
        iso_spy: Any,
        images_left: Images,
        run_cli: Run,
        said: Any,
        scsi: Any,
    ) -> None:
        iso_spy.before = lambda: signal.raise_signal(signal.SIGINT)
        before = signal.getsignal(signal.SIGINT)
        assert run_cli("burn", disc_folder) == cli.INTERRUPTED
        lines = said()
        assert lines[-1] == "Gravure annulée avant d'écrire : le disque n'a pas été touché."
        assert "Arrêt en cours…" in said.err
        assert images_left(disc_folder) == [] and not scsi.writes(drive)
        assert signal.getsignal(signal.SIGINT) is before

    def test_after_a_second_ctrl_c_while_the_image_is_written(
        self,
        drive: SimulatedDrive,
        disc_folder: Path,
        iso_spy: Any,
        images_left: Images,
        run_cli: Run,
        scsi: Any,
    ) -> None:
        def twice() -> None:
            signal.raise_signal(signal.SIGINT)
            signal.raise_signal(signal.SIGINT)

        iso_spy.before = twice
        assert run_cli("burn", disc_folder) == cli.INTERRUPTED
        assert images_left(disc_folder) == [] and not scsi.writes(drive)

    def test_after_an_error_of_the_image_maker(
        self,
        drive: SimulatedDrive,
        disc_folder: Path,
        iso_spy: Any,
        images_left: Images,
        run_cli: Run,
        said: Any,
        scsi: Any,
    ) -> None:
        iso_spy.error = BackendError("udfkit : volume illisible")
        assert run_cli("burn", disc_folder) == cli.PROBLEMS
        assert said()[-1] == "Erreur : udfkit : volume illisible"
        assert images_left(disc_folder) == [] and not scsi.writes(drive)

    def test_after_a_disk_that_is_full(
        self,
        drive: SimulatedDrive,
        disc_folder: Path,
        iso_spy: Any,
        images_left: Images,
        run_cli: Run,
        said: Any,
        scsi: Any,
    ) -> None:
        iso_spy.error = OSError(28, "No space left on device")
        assert run_cli("burn", disc_folder) == cli.PROBLEMS
        assert said()[-1] == (
            "Erreur : L'image ISO temporaire n'a pas pu être écrite : No space left on device"
        )
        assert images_left(disc_folder) == [] and not scsi.writes(drive)

    def test_a_disc_that_holds_the_files_but_not_the_image_says_so_and_the_image_goes(
        self,
        machine: Machine,
        disc_folder: Path,
        iso_spy: Any,
        images_left: Images,
        run_cli: Run,
        said: Any,
    ) -> None:
        """The tables of the image come on top of the files, and only the image says by how much:
        a disc that has the room for the files alone is not refused before the image is written."""
        files = least_image_size(disc_folder) // 2048
        small = SimulatedDrive(settle_polls=0, capacity=files + 10)
        machine(small)
        assert run_cli("burn", disc_folder) == cli.PROBLEMS
        assert len(iso_spy.builds) == 1
        assert "ne tient pas sur le disque" in said()[-1]
        assert images_left(disc_folder) == [] and not any(c[0] == 0x2A for c in small.commands)

    def test_when_nothing_can_be_erased_the_user_is_told_what_to_erase(
        self,
        drive: SimulatedDrive,
        disc_folder: Path,
        iso_spy: Any,
        images_left: Images,
        run_cli: Run,
        said: Any,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        def held(path: Path) -> None:
            raise PermissionError(13, "Access is denied")

        monkeypatch.setattr(folder_image, "remove_tree", held)
        assert run_cli("burn", disc_folder) == cli.SUCCESS  # the disc is burned all the same
        (left,) = images_left(disc_folder)
        assert said()[-1] == (
            f"L'image temporaire n'a pas pu être effacée : effacez « {left} » vous-même."
        )

    def test_there_is_no_room_for_the_image_so_nothing_starts(
        self,
        drive: SimulatedDrive,
        disc_folder: Path,
        iso_spy: Any,
        images_left: Images,
        run_cli: Run,
        said: Any,
        monkeypatch: pytest.MonkeyPatch,
        scsi: Any,
    ) -> None:
        monkeypatch.setattr(
            folder_image.shutil, "disk_usage", lambda place: type("Usage", (), {"free": 0})
        )
        assert run_cli("burn", disc_folder) == cli.PROBLEMS
        assert said()[-1].startswith("Erreur : Pas assez de place pour l'image du disque")
        assert iso_spy.builds == [] and not scsi.writes(drive) and images_left(disc_folder) == []


class TestSeveralCopies:
    def test_the_image_is_written_once_for_all_the_discs_and_erased_at_the_end(
        self,
        machine: Machine,
        disc_folder: Path,
        iso_spy: Any,
        images_left: Images,
        run_cli: Run,
        said: Any,
    ) -> None:
        drive = SimulatedDrive(settle_polls=0, replaced_after=1)
        machine(drive)
        assert run_cli("burn", disc_folder, "--copies", "3") == cli.SUCCESS
        lines = said()
        assert len(iso_spy.builds) == 1 and images_left(disc_folder) == []
        assert sum(line.startswith("Image temporaire :") for line in lines) == 1
        assert lines[-2] == "3 copies gravées."
        assert drive.image == iso_spy.written[0] and drive.ejections == 3

    def test_a_copy_that_fails_ends_the_series_and_the_image_goes(
        self,
        machine: Machine,
        swaps: list[int],
        disc_folder: Path,
        iso_spy: Any,
        images_left: Images,
        run_cli: Run,
        said: Any,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        drive = SimulatedDrive(settle_polls=0, replaced_after=1)
        machine(drive)
        change = SimulatedDrive.new_disc

        def broken_second(simulated: SimulatedDrive) -> None:
            change(simulated)
            simulated.fail_write_at = 100  # the second disc cannot be written

        monkeypatch.setattr(SimulatedDrive, "new_disc", broken_second)
        assert run_cli("burn", disc_folder, "--copies", "3") == cli.PROBLEMS
        assert said()[-1] == "Copies gravées : 1 sur 3"
        assert len(iso_spy.builds) == 1 and images_left(disc_folder) == []

    def test_ctrl_c_while_the_next_disc_is_awaited_erases_the_image_too(
        self,
        watch: Watch,
        disc_folder: Path,
        iso_spy: Any,
        images_left: Images,
        run_cli: Run,
        said: Any,
    ) -> None:
        def press(look: int) -> None:
            signal.raise_signal(signal.SIGINT)

        watch(SimulatedDrive(settle_polls=0), on_look=press)
        assert run_cli("burn", disc_folder, "--copies", "2") == cli.INTERRUPTED
        assert said()[-1] == "Copies gravées : 1 sur 2"
        assert len(iso_spy.builds) == 1 and images_left(disc_folder) == []

    def test_a_system_that_cannot_look_at_the_disc_refuses_before_writing_the_image(
        self,
        disc_folder: Path,
        iso_spy: Any,
        images_left: Images,
        run_cli: Run,
        said: Any,
        monkeypatch: pytest.MonkeyPatch,
        scsi: Any,
    ) -> None:
        mac = HdiutilBackend(
            which=lambda name: "/usr/bin/hdiutil", run=lambda command: (0, scsi.HDIUTIL_LIST)
        )
        monkeypatch.setattr(cli.burning, "backend", lambda: mac)
        assert run_cli("burn", disc_folder, "--copies", "2") == cli.PROBLEMS
        assert said()[-1].startswith("Erreur : Ce système ne laisse pas BDStyler regarder")
        assert iso_spy.builds == [] and images_left(disc_folder) == []


class TestWhatIsRefusedBeforeAnythingIsWritten:
    @pytest.fixture(autouse=True)
    def nothing_is_written(
        self,
        drive: SimulatedDrive,
        iso_spy: Any,
        images_left: Images,
        disc_folder: Path,
        scsi: Any,
    ) -> Any:
        yield
        assert iso_spy.builds == [] and images_left(disc_folder) == []
        assert not scsi.writes(drive)

    def test_a_folder_without_bdmv(
        self, tmp_path: Path, run_cli: Run, capsys: pytest.CaptureFixture[str]
    ) -> None:
        empty = tmp_path / "vide"
        empty.mkdir()
        assert run_cli("burn", empty) == cli.UNUSABLE
        assert capsys.readouterr().err == (
            f"bdstyler-cli: « {empty} » ne contient pas de dossier BDMV.\n"
        )

    def test_the_bdmv_folder_itself(
        self, disc_folder: Path, run_cli: Run, capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert run_cli("burn", disc_folder / "BDMV") == cli.UNUSABLE
        assert "ne contient pas de dossier BDMV" in capsys.readouterr().err

    def test_a_path_that_does_not_exist(
        self, tmp_path: Path, run_cli: Run, capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert run_cli("burn", tmp_path / "absent") == cli.UNUSABLE
        assert "est introuvable" in capsys.readouterr().err

    def test_a_check_asks_for_an_image_not_a_folder(
        self, disc_folder: Path, run_cli: Run, capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert run_cli("burn", disc_folder, "--verify-only") == cli.UNUSABLE
        assert capsys.readouterr().err == (
            f"bdstyler-cli: --verify-only compare un disque avec une image ISO : « {disc_folder} » "
            "est un dossier\n"
        )

    def test_a_burner_without_a_disc(
        self, machine: Machine, disc_folder: Path, run_cli: Run, said: Any
    ) -> None:
        """The image takes minutes and the room of a disc: it is not written for no disc."""
        machine(SimulatedDrive(settle_polls=0, loaded=False))
        assert run_cli("burn", disc_folder) == cli.PROBLEMS
        assert said()[-3:] == [
            "Disque : Aucun disque dans le graveur.",
            "Dossier : Mon disque",
            "Erreur : Aucun disque dans le graveur.",
        ]

    def test_a_disc_that_was_burned_already(
        self,
        machine: Machine,
        tmp_path: Path,
        disc_folder: Path,
        run_cli: Run,
        said: Any,
    ) -> None:
        machine(SimulatedDrive(settle_polls=0))
        elsewhere = tmp_path / "ailleurs"  # not beside the folder: it is not an image left
        elsewhere.mkdir()
        (elsewhere / "film.iso").write_bytes(bytes(2048 * 40))
        assert run_cli("burn", elsewhere / "film.iso", "--no-eject") == cli.SUCCESS
        said()
        assert run_cli("burn", disc_folder) == cli.PROBLEMS
        assert said()[-1] == (
            "Erreur : Le disque du graveur est déjà gravé : il faut un disque vierge ou "
            "réinscriptible."
        )

    def test_a_disc_too_small_for_the_files_alone(
        self, machine: Machine, disc_folder: Path, run_cli: Run, said: Any
    ) -> None:
        machine(SimulatedDrive(settle_polls=0, capacity=100))
        assert run_cli("burn", disc_folder) == cli.PROBLEMS
        assert said()[-1] == "Erreur : L'image (0 Mo) ne tient pas sur le disque (0 Mo)."

    def test_a_folder_that_cannot_be_read_is_said_before_the_disc_is_judged(
        self, disc_folder: Path, run_cli: Run, said: Any, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def unreadable(folder: Path) -> Any:
            raise PermissionError(13, "Permission denied")

        monkeypatch.setattr(folder_image, "measure", unreadable)
        assert run_cli("burn", disc_folder) == cli.PROBLEMS
        assert (
            said()[-1]
            == f"Erreur : Le dossier « {disc_folder} » ne peut pas être lu : Permission denied"
        )

    def test_a_name_that_is_not_text_is_refused_with_a_message_not_a_traceback(
        self, disc_folder: Path, run_cli: Run, said: Any
    ) -> None:
        bad = disc_folder / "BDMV" / "STREAM" / "\udcff\udcfe.m2ts"
        try:
            bad.write_bytes(bytes(2048))
        except (OSError, UnicodeError):  # Windows, macOS: the volume refuses such a name
            pytest.skip("the system refuses a name that is not text")
        assert run_cli("burn", disc_folder) == cli.PROBLEMS
        last = said()[-1]
        assert last.startswith("Erreur : Le nom « ") and last.endswith(
            "\\udcff\\udcfe.m2ts » ne peut pas être écrit dans l'image : il n'est pas en Unicode "
            "valide (un nom d'une vieille archive ?). Renommez-le."
        )
        assert "Traceback" not in said.err

    def test_a_bd_re_that_holds_data_without_overwrite(
        self,
        machine: Machine,
        disc_folder: Path,
        run_cli: Run,
        said: Any,
    ) -> None:
        used = SimulatedDrive(settle_polls=0, profile=0x43, data=bytearray(b"\x5a" * 2048 * 300))
        machine(used)
        assert run_cli("burn", disc_folder) == cli.PROBLEMS
        assert said()[-1].startswith("Erreur : Le disque du graveur contient des données")

    def test_a_machine_without_a_burner(
        self,
        disc_folder: Path,
        run_cli: Run,
        machine: Machine,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        machine()
        assert run_cli("burn", disc_folder) == cli.UNUSABLE
        assert "aucun graveur n'a été trouvé" in capsys.readouterr().err

    def test_a_system_where_bdstyler_burns_nothing(
        self,
        disc_folder: Path,
        run_cli: Run,
        monkeypatch: pytest.MonkeyPatch,
        said: Any,
    ) -> None:
        monkeypatch.setattr(cli.burning, "backend", lambda: None)
        assert run_cli("burn", disc_folder) == cli.PROBLEMS
        assert "ne grave pas lui-même sur ce système" in said()[-1]

    def test_an_unknown_drive(
        self, disc_folder: Path, run_cli: Run, capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert run_cli("burn", disc_folder, "--drive", "Z:") == cli.UNUSABLE
        assert "aucun graveur « Z: »" in capsys.readouterr().err


class TestWithTheToolOfTheSystem:
    @pytest.fixture
    def started(self, monkeypatch: pytest.MonkeyPatch) -> list[tuple[BurnTool, Path]]:
        """The system has a burning tool, which is not really started."""
        calls: list[tuple[BurnTool, Path]] = []
        monkeypatch.setattr(cli, "find_burn_tool", lambda: TOOL)
        monkeypatch.setattr(cli, "start_burn", lambda tool, image: calls.append((tool, image)))
        return calls

    def test_the_image_is_kept_beside_the_folder_and_handed_over(
        self,
        disc_folder: Path,
        started: list[tuple[BurnTool, Path]],
        iso_spy: Any,
        images_left: Images,
        run_cli: Run,
        said: Any,
    ) -> None:
        assert run_cli("burn", disc_folder, "--system-tool") == cli.SUCCESS
        kept = disc_folder.parent / "MON_DISQUE.iso"
        assert started == [(TOOL, kept)]
        assert kept.read_bytes() == iso_spy.written[0]
        assert sorted(path.name for path in disc_folder.parent.iterdir()) == [
            "MON_DISQUE.iso",
            "Mon disque",
        ]
        lines = said()
        assert lines[0].startswith("Gravure confiée à « Graveur d'essai ». Dans sa fenêtre, ")
        assert lines[1] == (
            f"L'image « {kept} » reste à côté du dossier : BDStyler ne sait pas quand l'outil "
            "a fini de la lire, effacez-la une fois le disque gravé."
        )

    def test_a_folder_given_as_dotdot_keeps_its_image_beside_the_folder_it_stands_for(
        self,
        disc_folder: Path,
        started: list[tuple[BurnTool, Path]],
        iso_spy: Any,
        run_cli: Run,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        monkeypatch.chdir(disc_folder / "BDMV")
        assert run_cli("burn", "..", "--system-tool") == cli.SUCCESS
        assert started == [(TOOL, disc_folder.parent / "MON_DISQUE.iso")]
        assert sorted(path.name for path in disc_folder.rglob("*.iso")) == []  # none inside it

    def test_an_image_that_would_be_inside_the_folder_is_refused_and_nothing_is_started(
        self,
        disc_folder: Path,
        started: list[tuple[BurnTool, Path]],
        iso_spy: Any,
        run_cli: Run,
        said: Any,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """What happens for the root of a volume, whose parent is itself: the place that the
        command gives is in the folder."""
        monkeypatch.setattr(cli, "folder_path", lambda folder: disc_folder / "BDMV" / "x")
        assert run_cli("burn", disc_folder, "--system-tool") == cli.PROBLEMS
        assert said()[-1].startswith(
            f"Erreur : L'image du disque ne peut pas être écrite dans « {disc_folder / 'BDMV'} »"
        )
        assert started == [] and iso_spy.builds == []
        assert sorted(path.name for path in disc_folder.rglob("*.iso")) == []

    def test_the_first_free_name_is_taken_and_what_was_there_stays(
        self,
        disc_folder: Path,
        started: list[tuple[BurnTool, Path]],
        iso_spy: Any,
        run_cli: Run,
    ) -> None:
        (disc_folder.parent / "MON_DISQUE.iso").write_bytes(b"d'avant")
        assert run_cli("burn", disc_folder, "--system-tool") == cli.SUCCESS
        assert started == [(TOOL, disc_folder.parent / "MON_DISQUE-2.iso")]
        assert (disc_folder.parent / "MON_DISQUE.iso").read_bytes() == b"d'avant"

    def test_no_image_is_written_when_the_system_has_no_tool(
        self,
        disc_folder: Path,
        iso_spy: Any,
        images_left: Images,
        run_cli: Run,
        said: Any,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        monkeypatch.setattr(cli, "find_burn_tool", lambda: None)
        assert run_cli("burn", disc_folder, "--system-tool") == cli.PROBLEMS
        assert said()[0].startswith("Erreur : Aucun ")
        assert iso_spy.builds == [] and images_left(disc_folder) == []

    def test_a_tool_that_does_not_start_leaves_no_image(
        self,
        disc_folder: Path,
        iso_spy: Any,
        images_left: Images,
        run_cli: Run,
        said: Any,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        def refuse(tool: BurnTool, image: Path) -> None:
            raise cli.BurnError("Impossible de lancer « Graveur d'essai » : accès refusé")

        monkeypatch.setattr(cli, "find_burn_tool", lambda: TOOL)
        monkeypatch.setattr(cli, "start_burn", refuse)
        assert run_cli("burn", disc_folder, "--system-tool") == cli.PROBLEMS
        assert said() == ["Erreur : Impossible de lancer « Graveur d'essai » : accès refusé"]
        assert images_left(disc_folder) == []

    def test_an_image_that_cannot_be_written_is_not_handed_over(
        self,
        disc_folder: Path,
        started: list[tuple[BurnTool, Path]],
        iso_spy: Any,
        images_left: Images,
        run_cli: Run,
        said: Any,
    ) -> None:
        iso_spy.error = BackendError("udfkit : volume illisible")
        assert run_cli("burn", disc_folder, "--system-tool") == cli.PROBLEMS
        assert said() == ["Erreur : udfkit : volume illisible"]
        assert started == [] and images_left(disc_folder) == []

    def test_ctrl_c_while_the_image_is_written_leaves_nothing(
        self,
        disc_folder: Path,
        started: list[tuple[BurnTool, Path]],
        iso_spy: Any,
        images_left: Images,
        run_cli: Run,
    ) -> None:
        iso_spy.before = lambda: signal.raise_signal(signal.SIGINT)
        assert run_cli("burn", disc_folder, "--system-tool") == cli.INTERRUPTED
        assert started == [] and images_left(disc_folder) == []

    def test_a_folder_without_bdmv_is_refused(
        self,
        tmp_path: Path,
        started: list[tuple[BurnTool, Path]],
        run_cli: Run,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        assert run_cli("burn", tmp_path, "--system-tool") == cli.UNUSABLE
        assert "ne contient pas de dossier BDMV" in capsys.readouterr().err
        assert started == []

    def test_copies_are_refused_with_a_folder_too(
        self,
        disc_folder: Path,
        started: list[tuple[BurnTool, Path]],
        iso_spy: Any,
        run_cli: Run,
    ) -> None:
        assert run_cli("burn", disc_folder, "--system-tool", "--copies", "2") == cli.UNUSABLE
        assert iso_spy.builds == [] and started == []

    def test_an_image_is_handed_over_as_it_is(
        self,
        iso: Path,
        started: list[tuple[BurnTool, Path]],
        iso_spy: Any,
        run_cli: Run,
    ) -> None:
        assert run_cli("burn", iso, "--system-tool") == cli.SUCCESS
        assert started == [(TOOL, iso)] and iso_spy.builds == []


class TestOnMacOS:
    def test_hdiutil_burns_the_image_of_the_folder_that_is_there_while_it_burns(
        self,
        disc_folder: Path,
        iso_spy: Any,
        images_left: Images,
        run_cli: Run,
        said: Any,
        monkeypatch: pytest.MonkeyPatch,
        scsi: Any,
    ) -> None:
        seen: list[tuple[str, bytes]] = []

        class Mac(HdiutilBackend):
            def burn(
                self,
                image: Path,
                drive: Drive,
                options: BurnOptions,
                context: TaskContext | None = None,
            ) -> BurnReport:
                seen.append((image.name, image.read_bytes()))
                return BurnReport(drive, image.stat().st_size, 1.0, 2.0, verified=True)

        mac = Mac(which=lambda name: "/usr/bin/hdiutil", run=lambda command: (0, scsi.HDIUTIL_LIST))
        monkeypatch.setattr(cli.burning, "backend", lambda: mac)
        assert run_cli("burn", disc_folder) == cli.SUCCESS
        assert seen == [("MON_DISQUE.iso", iso_spy.written[0])]
        lines = said()
        assert lines[0] == "Graveur : HL-DT-ST BD-RE BU40N"
        assert "Dossier : Mon disque" in lines and images_left(disc_folder) == []


class TestADiscForADvd:
    """A Blu-ray disc burned on a DVD is warned about; an AVCHD disc is not."""

    @pytest.fixture
    def dvd(self, machine: Machine) -> SimulatedDrive:
        simulated = SimulatedDrive(profile=0x1B, settle_polls=0)
        machine(simulated)
        return simulated

    @pytest.mark.parametrize("version", ["0200", "0100"], ids=["blu-ray", "avchd"])
    def test_the_warning_follows_the_image(
        self,
        dvd: SimulatedDrive,
        disc_folder: Path,
        iso_spy: Any,
        run_cli: Run,
        said: Any,
        version: str,
    ) -> None:
        (disc_folder / "BDMV" / "index.bdmv").write_bytes(
            b"INDX" + version.encode("ascii") + bytes(148)
        )
        assert run_cli("burn", disc_folder) == cli.SUCCESS
        warnings = [line for line in said() if line.startswith("Avertissement : ")]
        if version == "0200":
            assert len(warnings) == 1 and "DVD+R" in warnings[0] and "AVCHD" in warnings[0]
        else:
            assert warnings == []
        assert dvd.finalized
