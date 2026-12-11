"""What the tests of the burn share: an image to burn, the disk that holds it and may refuse it
or go away, a disc burned with it, a clock on which nothing is waited for, and what a real drive
answered (``tests/burn/data``)."""

from __future__ import annotations

import contextlib
import errno
import json
import os
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any, BinaryIO

import pytest

from bdstyler.burn import engine
from bdstyler.burn.job import BurnOptions, Drive
from bdstyler.burn.simulator import RecordedDrive, SimulatedClock, SimulatedDrive

DATA = Path(__file__).parent / "data"


@pytest.fixture
def clock() -> SimulatedClock:
    return SimulatedClock()


@pytest.fixture
def image(tmp_path: Path) -> Path:
    """A disc image of an odd size: its last sector is not full."""
    path = tmp_path / "image.iso"
    path.write_bytes(os.urandom(3 * 1024 * 1024 + 3 * 2048 + 100))
    return path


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
            raise OSError(errno.EIO, Disk.GONE)
        return self._file.read(size)

    def close(self) -> None:
        self._file.close()
        if self._gone():
            raise OSError(errno.EIO, Disk.GONE)


class Disk:
    """The disk that holds the image of a test, and what it does to who opens the image: it
    refuses (:meth:`refusing`), or goes away (:meth:`failing`).

    It stands between ``Path.open`` and this image only, for the time of a ``with``: the same on
    every system, where a lock or a right would not be. The size of the image is always given
    (``stat``), and the test reads its image as it likes outside the ``with``.
    """

    #: What the system says of an image that it does not let read, and of a disk that went away.
    DENIED = "Permission denied"
    GONE = "Input/output error"

    def __init__(self, image: Path) -> None:
        self.image = image
        #: Called each time the image is opened: a test notes what the drive had been asked.
        self.on_open: Callable[[], None] = lambda: None

    @contextlib.contextmanager
    def refusing(self) -> Iterator[None]:
        """The image has a size and does not open: another program holds it without sharing it,
        or its owner denies the reading."""

        def refuse(really: Callable[[], BinaryIO]) -> BinaryIO:
            raise PermissionError(errno.EACCES, self.DENIED, str(self.image))

        with self._opening(refuse):
            yield

    @contextlib.contextmanager
    def failing(self, when: Callable[[], bool] = lambda: False) -> Iterator[None]:
        """The image opens, and its disk goes away once ``when()`` holds (:class:`GoneFile`);
        never, by default: the image is only watched (:attr:`on_open`)."""
        with self._opening(lambda really: GoneFile(really(), when)):
            yield

    @contextlib.contextmanager
    def _opening(self, opener: Callable[[Callable[[], BinaryIO]], Any]) -> Iterator[None]:
        real = Path.open

        def opened(path: Path, *args: Any, **kwargs: Any) -> Any:
            if path != self.image:
                return real(path, *args, **kwargs)
            self.on_open()
            return opener(lambda: real(path, *args, **kwargs))

        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(Path, "open", opened)
            yield


@pytest.fixture
def disk(image: Path) -> Disk:
    """The disk that holds the ``image`` of the test: ``with disk.refusing():`` and ``with
    disk.failing(when):`` make a burn or a check meet an image that cannot be read."""
    return Disk(image)


@pytest.fixture
def recorded() -> Callable[[str], RecordedDrive]:
    """What the drive of the trials answered: ``recorded("bu40n-blank")``."""

    def load(name: str) -> RecordedDrive:
        text = (DATA / f"{name}.json").read_text(encoding="utf-8")
        return RecordedDrive(json.loads(text)["exchanges"])

    return load


@pytest.fixture
def burned(image: Path) -> Callable[..., SimulatedDrive]:
    """A simulated drive that holds a disc burned with the engine: what a user puts back.

    ``burned()`` burns the ``image`` of the test; ``burned(of=OTHER)`` another one; the other
    arguments are fields of the simulated drive. The commands of the burn are forgotten.
    """

    def make(of: Path | None = None, **fields: Any) -> SimulatedDrive:
        drive = SimulatedDrive(settle_polls=0, **fields)
        clock = SimulatedClock()
        engine.burn(
            drive,
            of or image,
            Drive("sim:0", "BDSTYLER SIMULATED BD-R", "S:"),
            BurnOptions(eject=False),
            sleep=clock.sleep,
            clock=clock,
        )
        drive.commands.clear()
        return drive

    return make
