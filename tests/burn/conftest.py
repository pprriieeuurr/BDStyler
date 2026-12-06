"""What the tests of the burn share: an image to burn, a clock on which nothing is waited for,
and what a real drive answered (``tests/burn/data``)."""

from __future__ import annotations

import json
import os
from collections.abc import Callable
from pathlib import Path

import pytest

from bdstyler.burn.simulator import RecordedDrive, SimulatedClock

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
