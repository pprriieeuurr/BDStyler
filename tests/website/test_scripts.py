"""The scripts of the web site, tested by Node (``node --test``) where it is installed: the
runners of the continuous integration have it, and ``pages.yml`` runs these tests too.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

NODE = shutil.which("node")
FILES = sorted(Path(__file__).parent.glob("*.test.mjs"))


@pytest.mark.skipif(NODE is None, reason="Node is not installed")
@pytest.mark.parametrize("file", FILES, ids=lambda path: path.name)
def test_the_scripts_do_what_the_pages_expect(file: Path) -> None:
    assert NODE is not None
    done = subprocess.run(
        [NODE, "--test", str(file)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        stdin=subprocess.DEVNULL,
        timeout=120,
        check=False,
    )
    assert done.returncode == 0, done.stdout[-4000:] + done.stderr[-2000:]
