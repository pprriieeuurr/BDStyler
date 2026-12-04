"""The Python side of the Android application (``android/``), where there is no Qt."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import bdstyler

ANDROID_PYTHON = Path(__file__).resolve().parents[1] / "android" / "app" / "src" / "main" / "python"


def test_the_core_imports_without_qt() -> None:
    code = (
        "import sys\n"
        "sys.modules['PySide6'] = None  # importing it fails, as on Android\n"
        "from bdstyler_android import bridge\n"
        "print(bridge.get_environment_info())\n"
    )
    done = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        check=True,
        env={**os.environ, "PYTHONPATH": str(ANDROID_PYTHON)},
    )
    info = json.loads(done.stdout)
    assert info["bdstyler"] == bdstyler.__version__
    assert info["imports"] == {"bdstyler.models": None, "bdstyler.core": None}
