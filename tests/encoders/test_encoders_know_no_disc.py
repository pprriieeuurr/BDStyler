"""The dependency rule of the architecture: ``bdmv`` may use ``encoders``, an encoder knows nothing
about the disc format (``docs/ARCHITECTURE.md``, section 2). Each module of ``encoders`` is
imported alone, in a fresh interpreter, and must not load a module of ``bdmv`` (which the type of
the rectangle of ``sub2video`` did, for its disc-format import loads the whole plan).
"""

from __future__ import annotations

import pkgutil
import subprocess
import sys
from pathlib import Path

import pytest

import bdstyler.encoders

ROOT = Path(__file__).resolve().parents[2]
MODULES = sorted(module.name for module in pkgutil.iter_modules(bdstyler.encoders.__path__))


@pytest.mark.parametrize("module", MODULES)
def test_an_encoder_loads_nothing_of_the_disc_format(module: str) -> None:
    code = (
        "import sys\n"
        f"import bdstyler.encoders.{module}\n"
        "print(','.join(sorted(m for m in sys.modules if m.startswith('bdstyler.bdmv'))))\n"
    )
    done = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, check=True, cwd=ROOT
    )
    assert done.stdout.strip() == ""


def test_the_modules_of_the_package_are_found() -> None:
    assert {"ffmpeg", "sub2video", "runner"} <= set(MODULES)
