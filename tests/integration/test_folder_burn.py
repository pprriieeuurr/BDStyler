"""A disc folder is burned from its own temporary image: written by the real ``udfkit``, burned by
the real engine on a simulated drive, read back, and the image erased.

What the drive holds at the end is the image of the folder: the checks here read it with
BDStyler's own UDF reader.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest

from bdstyler.burn.engine import MmcBackend
from bdstyler.burn.job import BurnOptions
from bdstyler.burn.simulator import SimulatedDrive
from bdstyler.core.folder_image import IMAGE_PREFIX, TemporaryImage
from bdstyler.diagnostics import udfcheck
from bdstyler.tasks import TaskContext

pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("no_real_drive")]

pytest.importorskip("udfkit")

Burner = Callable[[SimulatedDrive], MmcBackend]


def held_by(drive: SimulatedDrive, tmp_path: Path) -> Path:
    """What the drive holds, as a file that the UDF reader can open."""
    image = tmp_path / "disc.iso"
    image.write_bytes(bytes(drive.image))
    return image


def test_the_folder_is_imaged_burned_read_back_and_the_image_erased(
    disc_folder: Path, burner_on: Burner, tmp_path: Path
) -> None:
    drive = SimulatedDrive(settle_polls=0)
    backend = burner_on(drive)
    (found,) = backend.drives()
    steps: list[str] = []
    context = TaskContext(progress=lambda message, fraction: steps.append(message))
    with TemporaryImage(disc_folder) as temporary:
        image = temporary.build(context)
        assert image.name == "MON_DISQUE.iso" and image.parent.name.startswith(IMAGE_PREFIX)
        report = backend.burn(image, found, BurnOptions(eject=False), context)
        assert report.verified is True and report.closed and drive.finalized
        assert drive.image == image.read_bytes()  # whole sectors: no padding to add
        # verify-only: the disc, read back again later, is identical to that image
        verified = backend.verify(image, found, context)  # a difference would raise
        assert verified.size == image.stat().st_size
        assert verified.summary() == "Disque vérifié : il est identique à l'image."
        # and what is on the disc is a UDF 2.50 volume of this folder, as the reader says it
        udf = udfcheck.check_image(held_by(drive, tmp_path))
        assert udf.ok and udf.revision == 0x0250 and udf.metadata_partition
        assert any("logical volume 'MON_DISQUE'" in line for line in udf.lines)
        assert any("3 files, 6 folders" in line for line in udf.lines)
    assert "Écriture de l'image ISO" in steps and "Image ISO terminée" in steps
    assert sorted(path.name for path in disc_folder.parent.iterdir()) == ["Mon disque", "disc.iso"]
    assert not image.exists() and not image.parent.exists()  # the directory is gone too


def test_a_folder_given_as_dotdot_is_imaged_without_a_directory_of_the_image_in_it(
    disc_folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``..`` has no parent of its own: a directory made "beside" it was made inside the folder,
    and the image held the directory that was being written for it."""
    monkeypatch.chdir(disc_folder / "BDMV")
    with TemporaryImage(Path("..")) as temporary:
        image = temporary.build()
        assert image.name == "MON_DISQUE.iso" and image.parent.parent == disc_folder.parent
        udf = udfcheck.check_image(image)
        assert udf.ok and any("3 files, 6 folders" in line for line in udf.lines)
        assert IMAGE_PREFIX.encode() not in image.read_bytes()
    assert sorted(path.name for path in disc_folder.parent.iterdir()) == ["Mon disque"]
