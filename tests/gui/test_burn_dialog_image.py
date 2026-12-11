"""The "Burn the disc" dialog and an image that the system does not give: it has a size, and it
does not open (another program holds it without sharing it, its owner denies the reading) or
stops reading (the disk or the share that holds it went away).

The drives are simulated, the dialog and its worker thread are the real ones. What the engine
says of the disc then is tested with it (``tests/burn``); here, the dialog shows it as any failed
burn — in 1.0.1 it said "internal error" and, of a disc that was burned and closed, that it was
lost.
"""

from __future__ import annotations

import contextlib
import errno
import os
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any, BinaryIO

import pytest
import shiboken6
from PySide6.QtWidgets import QApplication

from bdstyler.burn.engine import MmcBackend
from bdstyler.burn.simulator import SimulatedDrive
from bdstyler.gui import burn_dialog
from bdstyler.gui.burn_dialog import BurnDialog

Make = Callable[[SimulatedDrive], BurnDialog]

WRITE = 0x2A  # WRITE(10): one error-correction block of the image, 32 sectors


class GoneFile:
    """The image, open, on a disk that goes away once ``gone()`` holds: it does not read any
    more, and even closing it fails."""

    def __init__(self, file: BinaryIO, gone: Callable[[], bool]) -> None:
        self._file = file
        self._gone = gone

    def __enter__(self) -> GoneFile:
        return self

    def __exit__(self, *raised: object) -> None:
        self.close()

    def seek(self, offset: int, whence: int = os.SEEK_SET) -> int:
        return self._file.seek(offset, whence)

    def read(self, size: int = -1) -> bytes:
        if self._gone():
            raise OSError(errno.EIO, "Input/output error")
        return self._file.read(size)

    def close(self) -> None:
        self._file.close()
        if self._gone():
            raise OSError(errno.EIO, "Input/output error")


@contextlib.contextmanager
def opening(image: Path, opener: Callable[[Callable[[], BinaryIO]], Any]) -> Iterator[None]:
    """For the time of the ``with``, who opens ``image`` gets what ``opener`` makes of it; the
    other files, and the size of this one, are the real ones. The same on every system, where a
    lock or a right would not be."""
    real = Path.open

    def opened(path: Path, *args: Any, **kwargs: Any) -> Any:
        if path != image:
            return real(path, *args, **kwargs)
        return opener(lambda: real(path, *args, **kwargs))

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(Path, "open", opened)
        yield


def refused(image: Path) -> contextlib.AbstractContextManager[None]:
    """``image`` has a size and does not open."""

    def refuse(really: Callable[[], BinaryIO]) -> BinaryIO:
        raise PermissionError(errno.EACCES, "Permission denied", str(image))

    return opening(image, refuse)


def gone(image: Path, when: Callable[[], bool]) -> contextlib.AbstractContextManager[None]:
    """``image`` opens, and its disk goes away once ``when()`` holds."""
    return opening(image, lambda really: GoneFile(really(), when))


def blank(**settings: Any) -> SimulatedDrive:
    """A burner that holds a blank BD-R and makes nobody wait."""
    return SimulatedDrive(settle_polls=0, **settings)


def on_disc(image: Path) -> bytes:
    """The image as a disc holds it: whole sectors, the last one completed with zeros."""
    data = image.read_bytes()
    return data + bytes(-len(data) % 2048)


def writes(drive: SimulatedDrive) -> list[bytes]:
    """The commands that wrote to the disc of ``drive``."""
    return [command for command in drive.commands if command[0] == WRITE]


def said_as_a_failure(dialog: BurnDialog) -> str:
    """What the dialog says of a burn that failed — and not of a defect of the program, whose
    traceback goes to the log."""
    assert dialog.step_label.text() == "Échec."
    assert not dialog.is_running() and dialog.close_button.isEnabled()
    text = dialog.result_label.text()
    assert "Erreur interne" not in text
    assert "Traceback" not in dialog.log_view.toPlainText()
    return text


@pytest.fixture(autouse=True)
def looking_by_hand(monkeypatch: pytest.MonkeyPatch) -> None:
    """The burn dialog looks at its drive by itself every two seconds: here, only the looks
    that a test asks for are made."""
    monkeypatch.setattr(burn_dialog, "_LOOK_EVERY_MS", 3_600_000)


@pytest.fixture
def image(tmp_path: Path) -> Path:
    path = tmp_path / "film.iso"
    path.write_bytes(bytes(range(256)) * 8 * 300 + b"fin")  # 300 sectors and a little more
    return path


@pytest.fixture
def make_dialog(
    qapp: QApplication, image: Path, burner_on: Callable[[SimulatedDrive], MmcBackend]
) -> Iterator[Make]:
    """Dialogs that burn ``image`` on a simulated drive, shown, their first look made."""
    created: list[BurnDialog] = []

    def make(drive: SimulatedDrive) -> BurnDialog:
        dialog = BurnDialog(image, backend=burner_on(drive))
        dialog.confirm_cancel = lambda: pytest.fail("confirmation inattendue")
        dialog.confirm_overwrite = lambda disc: pytest.fail("effacement demandé sans raison")
        dialog.system_burner.find = lambda: pytest.fail("outil du système inattendu")
        created.append(dialog)
        dialog.show()
        assert dialog.wait()
        return dialog

    yield make
    for dialog in created:  # never a burn nor a look still running at the end of a test
        if not shiboken6.isValid(dialog):
            continue
        dialog.request_cancel()
        ended = dialog.wait()
        dialog.stop_looking(5.0)
        # Without a parent, the dialog would wait for the cyclic garbage collector, which can
        # run on the worker thread of a later test: Qt widgets die on their own thread, here.
        if ended:
            shiboken6.delete(dialog)


def test_an_image_that_does_not_open_fails_before_the_drive_is_touched(
    make_dialog: Make, image: Path
) -> None:
    drive = blank()
    dialog = make_dialog(drive)
    with refused(image):
        dialog.burn_button.click()
        assert dialog.wait()
    assert said_as_a_failure(dialog) == f"✗  L'image « {image} » est illisible : Permission denied"
    assert not writes(drive) and drive.image == b""
    assert not drive.claimed and not drive.locked and dialog.report is None
    dialog.look()
    assert dialog.wait() and dialog.burn_button.isEnabled()  # the disc is still blank
    dialog.burn_button.click()  # the other program let the image go
    assert dialog.wait()
    assert dialog.result_label.text().startswith("✓  Disque gravé et vérifié")


def test_a_new_rewritable_disc_is_not_formatted_for_an_image_that_does_not_open(
    make_dialog: Make, image: Path
) -> None:
    drive = blank(profile=0x43, format_polls=0, formatted=False)
    dialog = make_dialog(drive)
    with refused(image):
        dialog.burn_button.click()
        assert dialog.wait()
    assert said_as_a_failure(dialog).endswith("est illisible : Permission denied")
    assert drive.formats_asked == [] and not drive.formatted and not writes(drive)


def test_an_image_that_goes_away_before_the_check_leaves_a_burned_disc(
    make_dialog: Make, image: Path
) -> None:
    """The USB stick or the share that holds the image is gone once the disc is written: the
    disc is complete and closed, only its check is missing."""
    drive = blank()
    dialog = make_dialog(drive)
    with gone(image, when=lambda: drive.finalized):
        dialog.burn_button.click()
        assert dialog.wait()
    assert said_as_a_failure(dialog) == (
        "✗  L'image ne se lit plus au secteur 0 : Input/output error. Le disque est gravé, "
        "mais il n'a pas pu être comparé à l'image : il n'a pas été vérifié."
    )
    assert drive.image == on_disc(image) and drive.finalized
    assert not drive.claimed and not drive.locked and not drive.ejected


def test_an_image_that_goes_away_while_it_is_written_loses_the_disc_and_says_so(
    make_dialog: Make, image: Path
) -> None:
    drive = blank()
    dialog = make_dialog(drive)
    with gone(image, when=lambda: len(writes(drive)) >= 2):
        dialog.burn_button.click()
        assert dialog.wait()
    assert said_as_a_failure(dialog) == (
        "✗  L'image ne se lit plus au secteur 64 : Input/output error. Le disque est inutilisable."
    )
    assert 0 < len(drive.image) < len(on_disc(image))
    assert drive.closed_sessions == 1 and not drive.finalized  # closed as after a stop
    assert not drive.claimed and not drive.locked and not drive.ejected
