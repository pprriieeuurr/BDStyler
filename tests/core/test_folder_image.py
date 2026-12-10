"""The ISO image of a disc folder, written to be burned and erased afterwards."""

from __future__ import annotations

import logging
import os
import re
import subprocess
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from bdstyler.bdmv.capacity import Content, image_size, measure
from bdstyler.core import folder_image
from bdstyler.core.folder_image import (
    IMAGE_PREFIX,
    TemporaryImage,
    build_kept_image,
    folder_name,
    folder_path,
    folder_problem,
    image_label,
    least_image_size,
    left_message,
    scratch_dir,
)
from bdstyler.encoders.iso import IsoConformance, IsoResult
from bdstyler.tasks import (
    BackendError,
    OperationCancelled,
    TaskContext,
    ToolError,
)

pytest.importorskip("udfkit")


class FakeIso:
    """An image maker that writes three files (the image and its two checksums) and counts."""

    name = "fake"
    conformance = IsoConformance.BD_ROM

    def __init__(self, *, error: BaseException | None = None, size: int = 4096) -> None:
        self.calls: list[tuple[Path, str, Path]] = []
        self.error = error
        self.size = size
        self.options: list[dict[str, Any]] = []

    def missing_requirements(self) -> list[str]:
        return []

    def build(
        self, folder: Path, label: str, out_iso: Path, **options: Any
    ) -> IsoResult:  # the IsoBackend contract
        self.calls.append((folder, label, out_iso))
        self.options.append(options)
        out_iso.write_bytes(bytes(self.size))
        out_iso.with_name(out_iso.name + ".sha256").write_text("0" * 64, encoding="utf-8")
        out_iso.with_name(out_iso.name + ".manifest.json").write_text("{}", encoding="utf-8")
        if self.error is not None:
            raise self.error
        return IsoResult(out_iso, self.size, self.size // 2048, 1, 1, "0" * 64, False)


@pytest.fixture(autouse=True)
def no_waiting(monkeypatch: pytest.MonkeyPatch) -> None:
    """Erasing that fails is tried again after a pause: the tests do not wait for it."""
    monkeypatch.setattr(folder_image, "_REMOVE_PAUSE", 0.0)


class Held:
    """``remove_tree`` of a system where a program holds a file: it fails ``times`` times, then
    erases (``times=None``: it never succeeds)."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch, times: int | None) -> None:
        self.calls = 0
        self.times = times
        self._erase = folder_image.remove_tree
        monkeypatch.setattr(folder_image, "remove_tree", self)

    def __call__(self, path: Path) -> None:
        self.calls += 1
        if self.times is None or self.calls <= self.times:
            raise PermissionError(13, "Access is denied")
        self._erase(path)

    def release(self) -> None:
        self.times = 0


class TestTheFolder:
    def test_a_folder_that_holds_bdmv_is_a_disc_folder(self, disc_folder: Path) -> None:
        assert folder_problem(disc_folder) == ""

    def test_a_folder_without_bdmv_is_not(self, tmp_path: Path) -> None:
        assert folder_problem(tmp_path) == f"« {tmp_path} » ne contient pas de dossier BDMV."

    def test_the_bdmv_folder_itself_is_not_one_either(self, disc_folder: Path) -> None:
        assert "ne contient pas de dossier BDMV" in folder_problem(disc_folder / "BDMV")

    def test_a_file_is_not_a_disc_folder(self, tmp_path: Path) -> None:
        file = tmp_path / "film.iso"
        file.write_bytes(b"")
        assert "ne contient pas de dossier BDMV" in folder_problem(file)

    def test_the_least_size_of_the_image_is_the_files_in_whole_sectors(
        self, disc_folder: Path
    ) -> None:
        least = least_image_size(disc_folder)
        assert least == measure(disc_folder).size and least % 2048 == 0
        assert least < image_size(measure(disc_folder))  # the tables of the filesystem come on top

    def test_a_folder_that_cannot_be_read_has_no_size(
        self, disc_folder: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def unreadable(folder: Path) -> Any:
            raise PermissionError(13, "Permission denied")

        monkeypatch.setattr(folder_image, "measure", unreadable)
        with pytest.raises(BackendError, match="ne peut pas être lu : Permission denied"):
            least_image_size(disc_folder)

    @pytest.mark.parametrize(
        ("name", "label"),
        [
            ("Mon disque", "MON_DISQUE"),
            ("Été 2026 — Noël", "ETE_2026_NOEL"),
            ("a" * 50, "A" * 32),
            ("日本語", "BDSTYLER"),
        ],
    )
    def test_the_label_of_the_image_is_the_name_of_the_folder_as_a_disc_writes_it(
        self, tmp_path: Path, name: str, label: str
    ) -> None:
        assert image_label(tmp_path / name) == label

    def test_a_folder_given_as_a_dot_is_named_by_where_it_is(
        self, disc_folder: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.chdir(disc_folder)
        assert image_label(Path(".")) == "MON_DISQUE"

    @pytest.mark.parametrize("given", ["..", "../", "../BDMV/..", "./.."])
    def test_a_folder_given_as_dotdot_is_named_by_the_folder_it_stands_for(
        self, disc_folder: Path, monkeypatch: pytest.MonkeyPatch, given: str
    ) -> None:
        monkeypatch.chdir(disc_folder / "BDMV")
        assert folder_path(Path(given)) == disc_folder.absolute()
        assert folder_name(Path(given)) == "Mon disque"
        assert image_label(Path(given)) == "MON_DISQUE"

    def test_the_root_of_a_volume_has_no_name_and_is_shown_by_its_path(self) -> None:
        root = Path(Path.cwd().anchor)
        assert folder_name(root) == str(root) and image_label(root) == "BDSTYLER"


class TestBuilding:
    def test_the_image_is_written_in_a_directory_of_its_own_beside_the_folder(
        self, disc_folder: Path
    ) -> None:
        with TemporaryImage(disc_folder) as temporary:
            image = temporary.build()
            assert temporary.path == image
            assert image.name == "MON_DISQUE.iso" and image.stat().st_size > 0
            assert image.parent.parent == disc_folder.parent
            assert image.parent.name.startswith(IMAGE_PREFIX)
            assert sorted(path.name for path in image.parent.iterdir()) == [
                "MON_DISQUE.iso",
                "MON_DISQUE.iso.manifest.json",
                "MON_DISQUE.iso.sha256",
            ]

    def test_the_image_is_udfkits_and_is_hashed_but_not_read_back(self, disc_folder: Path) -> None:
        steps: list[str] = []
        context = TaskContext(lambda message, fraction: steps.append(message))
        with TemporaryImage(disc_folder) as temporary:
            data = temporary.build(context).read_bytes()
        assert len(data) % 2048 == 0
        assert b"BEA01" in data[16 * 2048 : 19 * 2048] and b"NSR03" in data[16 * 2048 : 19 * 2048]
        assert "Calcul des empreintes SHA-256" in steps
        assert "Relecture et vérification de l'image" not in steps

    def test_it_is_erased_whole_on_leaving_the_block(self, disc_folder: Path) -> None:
        with TemporaryImage(disc_folder) as temporary:
            directory = temporary.build().parent
            assert directory.is_dir()
        assert not directory.exists()
        assert temporary.path is None
        assert list(disc_folder.parent.iterdir()) == [disc_folder]

    def test_the_folder_is_left_as_it_was(self, disc_folder: Path) -> None:
        before = sorted(path.relative_to(disc_folder) for path in disc_folder.rglob("*"))
        with TemporaryImage(disc_folder) as temporary:
            temporary.build()
        assert sorted(path.relative_to(disc_folder) for path in disc_folder.rglob("*")) == before

    def test_a_second_build_gives_the_image_that_is_there(self, disc_folder: Path) -> None:
        fake = FakeIso()
        with TemporaryImage(disc_folder, fake) as temporary:
            assert temporary.build() == temporary.build()
        assert len(fake.calls) == 1

    def test_the_backend_gets_the_folder_the_label_and_the_progress_and_the_stop(
        self, disc_folder: Path
    ) -> None:
        fake = FakeIso()
        told: list[tuple[str, float]] = []
        context = TaskContext(
            lambda message, fraction: told.append((message, fraction)), lambda: False
        )
        with TemporaryImage(disc_folder, fake) as temporary:
            image = temporary.build(context)
        assert fake.calls == [(disc_folder, "MON_DISQUE", image)]
        assert fake.options[0]["progress"] == context.progress
        assert fake.options[0]["cancel"] == context.cancel

    def test_removed_it_is_built_again(self, disc_folder: Path) -> None:
        fake = FakeIso()
        temporary = TemporaryImage(disc_folder, fake)
        first = temporary.build()
        assert temporary.remove() == []
        assert temporary.path is None and not first.exists()
        second = temporary.build()
        assert second.exists() and second.parent != first.parent and len(fake.calls) == 2
        temporary.remove()

    def test_a_folder_without_bdmv_gets_no_image_and_no_directory(self, tmp_path: Path) -> None:
        fake = FakeIso()
        with pytest.raises(BackendError, match="ne contient pas de dossier BDMV"):
            TemporaryImage(tmp_path, fake).build()
        assert fake.calls == [] and not list(tmp_path.glob(f"{IMAGE_PREFIX}*"))

    def test_a_folder_that_cannot_be_read_is_a_tool_error(
        self, disc_folder: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def unreadable(folder: Path) -> Any:
            raise PermissionError(13, "Permission denied")

        monkeypatch.setattr(folder_image, "measure", unreadable)
        with pytest.raises(BackendError, match="ne peut pas être lu : Permission denied"):
            TemporaryImage(disc_folder, FakeIso()).build()
        assert not list(disc_folder.parent.glob(f"{IMAGE_PREFIX}*"))


class TestWhatStopsTheBuild:
    def test_a_failure_of_the_backend_erases_what_was_written_and_goes_on(
        self, disc_folder: Path, images_left: Callable[[Path], list[Path]]
    ) -> None:
        fake = FakeIso(error=BackendError("udfkit : volume trop grand"))
        temporary = TemporaryImage(disc_folder, fake)
        with pytest.raises(BackendError, match="volume trop grand"):
            temporary.build()
        assert images_left(disc_folder) == [] and temporary.path is None
        assert temporary.remove() == []

    def test_a_stop_erases_what_was_written_and_goes_on(
        self, disc_folder: Path, images_left: Callable[[Path], list[Path]]
    ) -> None:
        temporary = TemporaryImage(disc_folder, FakeIso(error=OperationCancelled()))
        with pytest.raises(OperationCancelled):
            temporary.build()
        assert images_left(disc_folder) == []

    def test_a_stop_through_the_real_image_maker_erases_it_too(
        self, disc_folder: Path, images_left: Callable[[Path], list[Path]]
    ) -> None:
        asked = [False]

        def stop() -> bool:
            asked[0] = True  # the first time that the maker asks
            return True

        with pytest.raises(OperationCancelled):
            TemporaryImage(disc_folder).build(TaskContext(cancel=stop))
        assert asked[0] and images_left(disc_folder) == []

    def test_ctrl_c_erases_it_too(
        self, disc_folder: Path, images_left: Callable[[Path], list[Path]]
    ) -> None:
        temporary = TemporaryImage(disc_folder, FakeIso(error=KeyboardInterrupt()))
        with pytest.raises(KeyboardInterrupt):
            temporary.build()
        assert images_left(disc_folder) == []

    def test_a_disk_that_fails_is_a_tool_error_not_an_os_error(
        self, disc_folder: Path, images_left: Callable[[Path], list[Path]]
    ) -> None:
        fake = FakeIso(error=OSError(28, "No space left on device"))
        with pytest.raises(BackendError, match="n'a pas pu être écrite : No space left on device"):
            TemporaryImage(disc_folder, fake).build()
        assert images_left(disc_folder) == []


class TestErasing:
    def test_nothing_to_erase_is_nothing(self, disc_folder: Path) -> None:
        temporary = TemporaryImage(disc_folder, FakeIso())
        assert temporary.remove() == []
        assert temporary.remove() == []

    def test_erasing_twice_is_erasing_once(self, disc_folder: Path) -> None:
        temporary = TemporaryImage(disc_folder, FakeIso())
        directory = temporary.build().parent
        assert temporary.remove() == [] and not directory.exists()
        assert temporary.remove() == []

    def test_a_file_that_is_still_held_is_tried_again_a_few_times(
        self, disc_folder: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        held = Held(monkeypatch, times=2)
        temporary = TemporaryImage(disc_folder, FakeIso())
        directory = temporary.build().parent
        assert temporary.remove() == [] and held.calls == 3  # released at the third try
        assert not directory.exists()

    def test_what_stays_is_returned_never_raised_and_tried_again_at_the_next_call(
        self, disc_folder: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
    ) -> None:
        held = Held(monkeypatch, times=None)
        temporary = TemporaryImage(disc_folder, FakeIso())
        directory = temporary.build().parent
        with caplog.at_level(logging.WARNING, logger=folder_image.__name__):
            assert temporary.remove() == [directory]
        assert held.calls == folder_image._REMOVE_TRIES and temporary.path is None
        assert directory.is_dir() and "Access is denied" in caplog.text
        held.times = 0  # the program let go
        assert temporary.remove() == [] and not directory.exists()
        assert temporary.remove() == []

    def test_a_build_that_fails_while_a_file_is_held_leaves_it_to_the_next_removal(
        self, disc_folder: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        held = Held(monkeypatch, times=None)
        temporary = TemporaryImage(disc_folder, FakeIso(error=BackendError("échec")))
        with pytest.raises(
            BackendError, match="échec"
        ):  # the error is the build's, not the erasing's
            temporary.build()
        (directory,) = disc_folder.parent.glob(f"{IMAGE_PREFIX}*")
        held.release()
        assert temporary.remove() == [] and not directory.exists()

    def test_a_new_image_does_not_forget_the_directory_that_stayed(
        self, disc_folder: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        held = Held(monkeypatch, times=None)
        temporary = TemporaryImage(disc_folder, FakeIso())
        first = temporary.build().parent
        assert temporary.remove() == [first]
        second = temporary.build().parent
        assert second != first
        assert temporary.remove() == [first, second]
        held.release()
        assert temporary.remove() == [] and not first.exists() and not second.exists()

    def test_the_user_is_told_what_to_erase_by_hand(self, tmp_path: Path) -> None:
        one, two = tmp_path / "un", tmp_path / "deux"
        assert left_message([one]) == (
            f"L'image temporaire n'a pas pu être effacée : effacez « {one} » vous-même."
        )
        assert f"« {one} » ; « {two} »" in left_message([one, two])

    def test_a_real_read_only_file_does_not_hold_it(self, disc_folder: Path) -> None:
        temporary = TemporaryImage(disc_folder)
        image = temporary.build()
        image.chmod(0o444)  # "read-only", as a Windows profile may mark it
        image.parent.chmod(0o555)
        assert temporary.remove() == [] and not image.parent.exists()


class TestWhereTheImageGoes:
    def test_beside_the_folder_when_it_has_the_room(self, disc_folder: Path) -> None:
        content = measure(disc_folder)
        directory = scratch_dir(disc_folder, content)
        try:
            assert directory.parent == disc_folder.parent
        finally:
            directory.rmdir()

    @pytest.mark.parametrize("given", ["..", "../", "../BDMV/.."])
    def test_a_folder_given_as_dotdot_is_imaged_beside_the_folder_it_stands_for(
        self, disc_folder: Path, monkeypatch: pytest.MonkeyPatch, given: str
    ) -> None:
        """``..`` has no parent of its own: the folder above ``BDMV`` is imaged beside itself, and
        no directory of the image is made inside what the image holds."""
        monkeypatch.chdir(disc_folder / "BDMV")
        directory = scratch_dir(Path(given), measure(disc_folder))
        try:
            assert directory.parent == disc_folder.parent
            assert disc_folder not in directory.parents
        finally:
            directory.rmdir()
        fake = FakeIso()
        with TemporaryImage(Path(given), fake) as temporary:
            image = temporary.build()
            assert image.name == "MON_DISQUE.iso" and image.parent.parent == disc_folder.parent
        assert [path.name for path in disc_folder.parent.iterdir()] == ["Mon disque"]

    def test_a_folder_reached_through_a_link_is_never_imaged_inside_itself(
        self, disc_folder: Path, tmp_path: Path
    ) -> None:
        """A link in the folder that leads back to it puts its "parent" inside the folder."""
        link = disc_folder / "retour"
        try:
            link.symlink_to(disc_folder, target_is_directory=True)
        except OSError:  # Windows without the right to make links
            pytest.skip("the system makes no symbolic link")
        system = tmp_path / "temp"
        system.mkdir()
        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(tempfile, "gettempdir", lambda: str(system))
            directory = scratch_dir(link, Content(1_000_000, 3))
        assert directory.parent == system  # not disc_folder, which the link makes its parent

    def test_a_root_has_nowhere_to_put_an_image_that_is_not_inside_it(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """The parent of the root of a volume is the root: and the temporary folder, if it is on
        that volume, is inside it as well. Nothing is made."""
        root = Path(Path.cwd().anchor)
        monkeypatch.setattr(tempfile, "gettempdir", lambda: str(root / "temp"))
        made: list[Any] = []
        monkeypatch.setattr(tempfile, "mkdtemp", lambda **options: made.append(options))
        with pytest.raises(ToolError, match="ne peut être écrite nulle part") as caught:
            scratch_dir(root, Content(1_000_000, 3))
        assert f"« {root} »" in str(caught.value) and made == []

    def test_in_the_temporary_folder_of_the_system_when_the_volume_has_no_room(
        self, disc_folder: Path, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        system = tmp_path / "temp"
        system.mkdir()
        monkeypatch.setattr(tempfile, "gettempdir", lambda: str(system))
        content = measure(disc_folder)

        def usage(place: Path) -> Any:
            return type("Usage", (), {"free": 0 if Path(place) == disc_folder.parent else 10**12})

        monkeypatch.setattr(folder_image.shutil, "disk_usage", usage)
        directory = scratch_dir(disc_folder, content)
        assert directory.parent == system and directory.name.startswith(IMAGE_PREFIX)

    def test_in_the_temporary_folder_when_no_directory_can_be_made_beside_the_folder(
        self, disc_folder: Path, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        system = tmp_path / "temp"
        system.mkdir()
        monkeypatch.setattr(tempfile, "gettempdir", lambda: str(system))
        make = tempfile.mkdtemp

        def mkdtemp(**options: Any) -> str:
            if Path(options["dir"]) == disc_folder.parent:
                raise PermissionError(13, "Permission denied")  # read-only, the root of a drive
            return make(**options)

        monkeypatch.setattr(tempfile, "mkdtemp", mkdtemp)
        directory = scratch_dir(disc_folder, measure(disc_folder))
        assert directory.parent == system

    def test_it_is_a_tool_error_when_no_directory_can_be_made_anywhere(
        self, disc_folder: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def mkdtemp(**options: Any) -> str:
            raise PermissionError(13, "Permission denied")

        monkeypatch.setattr(tempfile, "mkdtemp", mkdtemp)
        with pytest.raises(ToolError, match="ne peut pas être écrite : Permission denied"):
            scratch_dir(disc_folder, measure(disc_folder))

    def test_no_room_anywhere_says_how_much_is_needed_and_how_much_there_is(
        self, disc_folder: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        content = measure(disc_folder)
        monkeypatch.setattr(
            folder_image.shutil, "disk_usage", lambda place: type("U", (), {"free": 1_000_000})
        )
        with pytest.raises(ToolError) as caught:
            scratch_dir(disc_folder, content)
        assert str(caught.value) == (
            "Pas assez de place pour l'image du disque : il en faut au moins 1 Mo, et le "
            "volume qui en a le plus n'a que 1 Mo de libre."
        )
        assert not list(disc_folder.parent.glob(f"{IMAGE_PREFIX}*"))

    def test_a_volume_that_cannot_be_asked_is_passed_over(
        self, disc_folder: Path, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        system = tmp_path / "temp"
        system.mkdir()
        monkeypatch.setattr(tempfile, "gettempdir", lambda: str(system))
        real = folder_image.shutil.disk_usage

        def usage(place: Path) -> Any:
            if Path(place) == disc_folder.parent:
                raise OSError(5, "Input/output error")
            return real(place)

        monkeypatch.setattr(folder_image.shutil, "disk_usage", usage)
        assert scratch_dir(disc_folder, measure(disc_folder)).parent == system

    def test_a_volume_that_may_hold_the_image_is_not_refused(
        self, disc_folder: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """The room that the files alone take is a floor: the image may fit, and the burn says
        at once if it does not."""
        content = measure(disc_folder)
        between = (content.size + 1_000_000 + image_size(content) + 1_000_000) // 2
        assert content.size + 1_000_000 <= between < image_size(content) + 1_000_000
        monkeypatch.setattr(
            folder_image.shutil, "disk_usage", lambda place: type("U", (), {"free": between})
        )
        directory = scratch_dir(disc_folder, content)
        assert directory.parent == disc_folder.parent

    def test_a_volume_below_the_floor_is_refused(
        self, disc_folder: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        content = measure(disc_folder)
        monkeypatch.setattr(
            folder_image.shutil,
            "disk_usage",
            lambda place: type("U", (), {"free": content.size + 1_000_000 - 1}),
        )
        with pytest.raises(ToolError, match="Pas assez de place"):
            scratch_dir(disc_folder, content)

    def test_a_directory_of_an_earlier_run_is_noted_in_the_log_and_never_erased(
        self, disc_folder: Path, caplog: pytest.LogCaptureFixture
    ) -> None:
        left = disc_folder.parent / f"{IMAGE_PREFIX}abc"
        left.mkdir()
        (left / "MON_DISQUE.iso").write_bytes(b"x")
        with (
            caplog.at_level(logging.WARNING, logger=folder_image.__name__),
            TemporaryImage(disc_folder, FakeIso()) as temporary,
        ):
            temporary.build()
        assert str(left) in caplog.text and (left / "MON_DISQUE.iso").is_file()

    def test_a_build_that_has_no_room_writes_nothing(
        self, disc_folder: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        fake = FakeIso()
        monkeypatch.setattr(
            folder_image.shutil, "disk_usage", lambda place: type("U", (), {"free": 0})
        )
        with pytest.raises(ToolError, match="Pas assez de place"):
            TemporaryImage(disc_folder, fake).build()
        assert fake.calls == []


class TestANameThatIsNotText:
    """A system that keeps names as bytes may hold one that is no text (a name from an old
    archive): the image writes names, and the manifest says them in UTF-8."""

    @pytest.fixture
    def folder(self, disc_folder: Path) -> Path:
        bad = disc_folder / "BDMV" / "STREAM" / "\udcff\udcfe.m2ts"
        try:
            bad.write_bytes(bytes(2048))
        except (OSError, UnicodeError):  # Windows, macOS: the volume refuses such a name
            pytest.skip("the system refuses a name that is not text")
        return disc_folder

    def test_it_is_refused_before_anything_is_written(self, folder: Path) -> None:
        fake = FakeIso()
        with pytest.raises(BackendError) as caught:
            TemporaryImage(folder, fake).build()
        assert str(caught.value) == (
            f"Le nom « {folder / 'BDMV' / 'STREAM'}{os.sep}\\udcff\\udcfe.m2ts » ne peut pas être "
            "écrit dans l'image : il n'est pas en Unicode valide (un nom d'une vieille archive ?). "
            "Renommez-le."
        )
        assert fake.calls == [] and sorted(p.name for p in folder.parent.iterdir()) == [
            "Mon disque"
        ]

    def test_the_size_of_such_a_folder_is_refused_too(self, folder: Path) -> None:
        with pytest.raises(BackendError, match="Unicode valide"):
            least_image_size(folder)

    def test_a_kept_image_is_refused_as_well(self, folder: Path, tmp_path: Path) -> None:
        with pytest.raises(BackendError, match="Unicode valide"):
            build_kept_image(folder, tmp_path, backend=FakeIso())
        assert sorted(p.name for p in tmp_path.iterdir()) == ["Mon disque"]

    def test_a_hidden_one_is_not_in_the_image_so_it_is_not_refused(self, disc_folder: Path) -> None:
        hidden = disc_folder / ".\udcff"
        try:
            hidden.write_bytes(bytes(10))
        except (OSError, UnicodeError):
            pytest.skip("the system refuses a name that is not text")
        assert least_image_size(disc_folder) > 0

    def test_an_encoding_error_from_the_image_maker_is_a_tool_error_like_the_others(
        self, disc_folder: Path
    ) -> None:
        error = UnicodeEncodeError("utf-8", "\udcff", 0, 1, "surrogates not allowed")
        with pytest.raises(BackendError, match="n'a pas pu être écrite : 'utf-8' codec"):
            TemporaryImage(disc_folder, FakeIso(error=error)).build()
        assert sorted(p.name for p in disc_folder.parent.iterdir()) == ["Mon disque"]


class TestAKeptImage:
    def test_it_is_named_after_the_folder_and_stays_without_its_checksums(
        self, disc_folder: Path, tmp_path: Path
    ) -> None:
        image = build_kept_image(disc_folder, tmp_path)
        assert image == tmp_path / "MON_DISQUE.iso" and image.stat().st_size > 0
        assert sorted(path.name for path in tmp_path.iterdir()) == ["MON_DISQUE.iso", "Mon disque"]

    def test_the_first_free_name_is_taken(self, disc_folder: Path, tmp_path: Path) -> None:
        (tmp_path / "MON_DISQUE.iso").write_bytes(b"d'avant")
        (tmp_path / "MON_DISQUE-2.iso.sha256").write_text("d'avant", encoding="utf-8")
        image = build_kept_image(disc_folder, tmp_path)
        assert image.name == "MON_DISQUE-3.iso"
        assert (tmp_path / "MON_DISQUE.iso").read_bytes() == b"d'avant"  # never replaced
        assert (tmp_path / "MON_DISQUE-2.iso.sha256").read_text(encoding="utf-8") == "d'avant"

    def test_a_failure_erases_what_it_wrote_and_nothing_else(
        self, disc_folder: Path, tmp_path: Path
    ) -> None:
        (tmp_path / "MON_DISQUE.iso").write_bytes(b"d'avant")
        with pytest.raises(BackendError, match="échec"):
            build_kept_image(disc_folder, tmp_path, backend=FakeIso(error=BackendError("échec")))
        assert sorted(path.name for path in tmp_path.iterdir()) == [
            "MON_DISQUE.iso",
            "Mon disque",
        ]

    def test_a_stop_erases_what_it_wrote(self, disc_folder: Path, tmp_path: Path) -> None:
        with pytest.raises(OperationCancelled):
            build_kept_image(disc_folder, tmp_path, backend=FakeIso(error=OperationCancelled()))
        assert sorted(path.name for path in tmp_path.iterdir()) == ["Mon disque"]

    def test_a_second_ctrl_c_erases_what_it_wrote(self, disc_folder: Path, tmp_path: Path) -> None:
        """The CLI raises ``KeyboardInterrupt`` at the second Ctrl+C: an image of up to 50 GB must
        not stay beside the folder."""
        with pytest.raises(KeyboardInterrupt):
            build_kept_image(disc_folder, tmp_path, backend=FakeIso(error=KeyboardInterrupt()))
        assert sorted(path.name for path in tmp_path.iterdir()) == ["Mon disque"]

    @pytest.mark.parametrize("inside", [".", "BDMV", "BDMV/STREAM", "BDMV/../CERTIFICATE"])
    def test_it_is_never_written_inside_the_folder_it_holds(
        self, disc_folder: Path, inside: str
    ) -> None:
        """The second run would image the first image: a root has no parent, so ``beside`` it is
        the root itself."""
        fake = FakeIso()
        before = sorted(p.name for p in disc_folder.rglob("*"))
        with pytest.raises(ToolError, match=r"ne peut pas être écrite dans « .* » : elle ferait"):
            build_kept_image(disc_folder, disc_folder / inside, backend=fake)
        assert fake.calls == [] and sorted(p.name for p in disc_folder.rglob("*")) == before

    def test_a_folder_given_as_dotdot_keeps_its_image_beside_the_folder_it_stands_for(
        self, disc_folder: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.chdir(disc_folder / "BDMV")
        image = build_kept_image(Path(".."), folder_path(Path("..")).parent, backend=FakeIso())
        assert image == disc_folder.parent / "MON_DISQUE.iso"
        assert sorted(p.name for p in disc_folder.parent.iterdir()) == [
            "MON_DISQUE.iso",
            "Mon disque",
        ]

    def test_a_disk_that_fails_is_a_tool_error(self, disc_folder: Path, tmp_path: Path) -> None:
        with pytest.raises(BackendError, match="No space left"):
            build_kept_image(
                disc_folder, tmp_path, backend=FakeIso(error=OSError(28, "No space left"))
            )
        assert sorted(path.name for path in tmp_path.iterdir()) == ["Mon disque"]

    def test_a_volume_without_room_is_refused_before_anything_is_written(
        self, disc_folder: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(
            folder_image.shutil, "disk_usage", lambda place: type("U", (), {"free": 10})
        )
        fake = FakeIso()
        # (a Windows path is full of backslashes: it is a text to find, not a pattern)
        message = f"le volume de « {tmp_path} » n'a que 0 Mo de libre"
        with pytest.raises(ToolError, match=re.escape(message)):
            build_kept_image(disc_folder, tmp_path, backend=fake)
        assert fake.calls == []

    def test_a_folder_without_bdmv_is_refused(self, tmp_path: Path) -> None:
        with pytest.raises(BackendError, match="ne contient pas de dossier BDMV"):
            build_kept_image(tmp_path, tmp_path)

    def test_the_progress_and_the_stop_reach_the_backend(
        self, disc_folder: Path, tmp_path: Path
    ) -> None:
        fake = FakeIso()
        context = TaskContext(lambda message, fraction: None, lambda: False)
        build_kept_image(disc_folder, tmp_path, context, backend=fake)
        assert fake.options[0]["progress"] == context.progress


def test_the_module_is_imported_without_qt_the_libraries_or_the_burn() -> None:
    """A module of ``core`` knows no window, and the burn engine knows no disc format."""
    code = (
        "import sys, bdstyler.core.folder_image\n"
        "loaded = [name for name in sys.modules if name.split('.')[0] in "
        "('PySide6', 'shiboken6', 'bdmvkit', 'udfkit') or name.startswith('bdstyler.burn')]\n"
        "print(loaded)"
    )
    shown = subprocess.run(
        [sys.executable, "-I", "-c", code], capture_output=True, text=True, check=True
    )
    assert shown.stdout.strip() == "[]"
