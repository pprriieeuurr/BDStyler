"""The sample disc of the Android application, compiled here as on a phone: no Qt, menus and
subtitles drawn in pure Python, through the functions that the Kotlin code calls.

The CI also compiles it with the ffmpeg built for the application ("android" job, through qemu).
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

pytest.importorskip("bdmvkit")
pytest.importorskip("udfkit")
pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        not (shutil.which("ffmpeg") and shutil.which("ffprobe")), reason="ffmpeg required"
    ),
]

ANDROID_PYTHON = Path(__file__).resolve().parents[2] / "android" / "app" / "src" / "main" / "python"
COMPILE = """
import json, sys
sys.modules["PySide6"] = None  # importing it fails, as on Android
from bdstyler_android import bridge

class Listener:  # what MainActivity.kt gives
    reports = []
    def report(self, phase, message, done):
        self.reports.append([phase, message, done])

result = json.loads(bridge.compile_sample_disc(sys.argv[1], Listener()))
print(json.dumps({"result": result, "reports": Listener.reports}))
"""


def test_the_sample_disc_is_compiled_and_passes_the_judges(tmp_path: Path) -> None:
    done = subprocess.run(
        [sys.executable, "-c", COMPILE, str(tmp_path / "sample")],
        capture_output=True, encoding="utf-8", timeout=600, check=False,
        env={**os.environ, "PYTHONPATH": str(ANDROID_PYTHON), "PYTHONIOENCODING": "utf-8"},
    )  # fmt: skip
    assert done.returncode == 0, done.stderr
    answer = json.loads(done.stdout)
    result, reports = answer["result"], answer["reports"]
    assert result["ok"], result
    assert result["outcome"] == "succeeded" and result["failures"] == []
    assert result["iso_verified"] is True and result["iso_bytes"] > 0
    assert result["checks"] > 40
    assert list(result["seconds"]) == ["film", "compile", "check"]
    assert result["warnings"] == []  # the film was analyzed, as when it is added on a computer

    # The phases in order, the share of the work done never going back, up to all of it.
    phases = [phase for phase, _, _ in reports]
    assert sorted(set(phases), key=phases.index) == ["film", "compile", "check"]
    shares = [share for _, _, share in reports]
    assert shares == sorted(shares) and shares[0] == 0 and shares[-1] == 1
    assert any(message for _, message, _ in reports)  # what the core says of its work
