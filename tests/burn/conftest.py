"""What the tests of the burn share: an image to burn, a disc burned with it, a clock on which
nothing is waited for, and what a real drive answered (``tests/burn/data``)."""

from __future__ import annotations

import json
import os
from collections.abc import Callable
from pathlib import Path
from typing import Any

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
