"""What the tests of ``bdstyler-cli`` share: the command run with Preferences of its own, an
image to burn, and a machine with simulated burners. (``tests/test_cli.py`` has its own
``run``: test modules cannot import one another under ``--import-mode=importlib``.)"""

from __future__ import annotations

import dataclasses
import itertools
import re
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest

from bdstyler import cli, i18n
from bdstyler.burn.engine import MmcBackend
from bdstyler.burn.job import BurnOptions, BurnReport, Disc, Drive, MediaChange
from bdstyler.burn.simulator import SimulatedDrive
from bdstyler.core.settings import SettingsStore
from bdstyler.tasks import TaskContext

#: WRITE(10), the command that no disc may receive a second time.
WRITE = 0x2A

#: More looks at the discs than any test needs.
_LOOKS_AT_MOST = 200


@pytest.fixture(autouse=True)
def source_language() -> Iterator[None]:
    """Each command installs its language: the source language comes back after the test."""
    yield
    i18n.install(None)


@pytest.fixture
def run_cli() -> Callable[..., int]:
    """``run_cli("burn", IMAGE)``: ``bdstyler-cli`` with Preferences of its own (never those of
    the machine); returns its return code."""

    def run(*args: str | Path, language: str = "fr") -> int:
        store = SettingsStore(None, environ={})
        store.settings.language = language
        return cli.main([str(arg) for arg in args], settings=store)

    return run


@pytest.fixture
def iso(tmp_path: Path) -> Path:
    """An image of 300 sectors and a little more."""
    path = tmp_path / "film.iso"
    path.write_bytes(bytes(range(256)) * 8 * 300 + b"fin")
    return path


@pytest.fixture
def machine(monkeypatch: pytest.MonkeyPatch) -> Callable[..., MmcBackend]:
    """``machine(drive, other…)``: the machine has these simulated burners, ``S:``, ``T:``…, and
    the commands burn with them. A simulated drive is opened as often as wanted."""

    def install(*simulated: SimulatedDrive) -> MmcBackend:
        drives = [
            Drive(
                f"sim:{number}",
                "BDSTYLER SIMULATED BD-R" if number == 0 else f"BDSTYLER SIMULATED BD-R {number}",
                f"{chr(ord('S') + number)}:",
            )
            for number in range(len(simulated))
        ]

        def open_drive(wanted: Drive) -> SimulatedDrive:
            drive = simulated[int(wanted.address.split(":")[1])]
            drive.closed = False
            return drive

        backend = MmcBackend(lambda: drives, open_drive)
        monkeypatch.setattr(cli.burning, "backend", lambda: backend)
        return backend

    return install


@pytest.fixture(autouse=True)
def nobody_waits(monkeypatch: pytest.MonkeyPatch) -> None:
    """A burner that is looked at again and again is looked at with no second between two looks,
    and a wait that no look ends fails after a few hundred looks instead of hanging the tests."""
    monkeypatch.setattr(cli, "_WAIT_SECONDS", 0.0)
    looks = itertools.count(1)
    accepted = cli.next_disc_ok

    def next_disc_ok(disc: Disc, media: MediaChange) -> bool:
        assert next(looks) <= _LOOKS_AT_MOST, "the wait for the next disc never ends"
        return accepted(disc, media)

    monkeypatch.setattr(cli, "next_disc_ok", next_disc_ok)


class Said:
    """What a command wrote: ``said()`` gives the lines of its standard output not read yet, the
    lengths of time made alike (they differ from a run to the next); ``said.err`` what it wrote to
    the error output, as far as ``said()`` read."""

    def __init__(self, capsys: pytest.CaptureFixture[str]) -> None:
        self._capsys = capsys
        self.err = ""

    def __call__(self) -> list[str]:
        read = self._capsys.readouterr()
        self.err += read.err
        return [re.sub(r"\d+ min \d\d s", "# min ## s", line) for line in read.out.splitlines()]


@pytest.fixture
def said(capsys: pytest.CaptureFixture[str]) -> Said:
    return Said(capsys)


@pytest.fixture
def on_disc(scsi: Any) -> Callable[[Path], bytes]:
    """What a drive holds once an image is burned: the file, padded to a whole sector."""
    return scsi.on_disc  # type: ignore[no-any-return]


@pytest.fixture
def swaps(monkeypatch: pytest.MonkeyPatch) -> list[int]:
    """The commands that a simulated drive had received each time a hand changed its disc."""
    done: list[int] = []
    change = SimulatedDrive.new_disc

    def recorded(drive: SimulatedDrive) -> None:
        done.append(len(drive.commands))
        change(drive)

    monkeypatch.setattr(SimulatedDrive, "new_disc", recorded)
    return done


@pytest.fixture
def writes_per_disc() -> Callable[[SimulatedDrive, list[int]], list[int]]:
    """``writes_per_disc(drive, swaps)``: the WRITE commands that each disc of the drive
    received, the discs being told apart by the changes of disc."""

    def count(drive: SimulatedDrive, swaps: list[int]) -> list[int]:
        cuts = [0, *swaps, len(drive.commands)]
        return [
            sum(1 for command in drive.commands[start:end] if command[0] == WRITE)
            for start, end in itertools.pairwise(cuts)
        ]

    return count


class Watched:
    """The burner of the machine, with a hand on it: ``on_look(n)`` is called before the n-th look
    that follows a burn (it may change the disc, press Ctrl+C, make the look fail), ``on_progress``
    for what each burn says, and ``tray_stuck`` makes the burner keep the disc that it was told to
    eject."""

    def __init__(
        self,
        backend: MmcBackend,
        drive: SimulatedDrive,
        *,
        on_look: Callable[[int], None] | None = None,
        on_progress: Callable[[int, str], None] | None = None,
        tray_stuck: bool = False,
    ) -> None:
        self._backend = backend
        self._drive = drive
        self._on_look = on_look
        self._on_progress = on_progress
        self._tray_stuck = tray_stuck
        self.burns = 0
        #: Looks since the last burn, and in all since the first.
        self.looks = 0
        self.looks_in_all = 0
        #: The options of each burn.
        self.options: list[BurnOptions] = []

    def drives(self) -> list[Drive]:
        return self._backend.drives()

    def disc(self, drive: Drive) -> Disc:
        if self.burns:
            self.looks += 1
            self.looks_in_all += 1
            if self._on_look is not None:
                self._on_look(self.looks)
        return self._backend.disc(drive)

    def burn(
        self, image: Path, drive: Drive, options: BurnOptions, context: TaskContext
    ) -> BurnReport:
        self.burns += 1
        self.looks = 0
        self.options.append(options)
        number = self.burns

        def told(message: str, fraction: float) -> None:
            assert context.progress is not None
            context.progress(message, fraction)
            if self._on_progress is not None:
                self._on_progress(number, message)

        report = self._backend.burn(image, drive, options, TaskContext(told, context.cancel))
        if self._tray_stuck and report.ejected:
            self._drive.ejected = False  # the tray did not open: the disc is still there
            report = dataclasses.replace(report, ejected=False)
        return report


@pytest.fixture
def watch(
    machine: Callable[..., MmcBackend], monkeypatch: pytest.MonkeyPatch
) -> Callable[..., Any]:
    """``watch(drive, on_look=…)``: the machine has this simulated burner, watched; returns the
    :class:`Watched` burner."""

    def install(drive: SimulatedDrive, **hands: Any) -> Watched:
        watched = Watched(machine(drive), drive, **hands)
        monkeypatch.setattr(cli.burning, "backend", lambda: watched)
        return watched

    return install


# the fixtures of the tests of --frame-rate and --video-format (disc_support.py)
from .disc_support import project_file, writer  # noqa: E402, F401
