"""A disc of videos filmed by a phone, made here as on the phone: no Qt, through the functions that
the Kotlin code calls (``bridge.plan_disc``, then ``bridge.compile_disc``).
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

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
#: Plans the disc of the videos (argument 1, JSON) with the template "memories" in the working
#: folder (argument 2), puts a prefix before each text of its menus (argument 4, JSON: by kind of
#: element), then compiles it into the folder of the images (argument 3); stops when asked to
#: (argument 5: after so many questions, never if negative).
MAKE = """
import json, sys
sys.modules["PySide6"] = None  # importing it fails, as on Android
from bdstyler_android import bridge

class Listener:  # what the Kotlin code gives
    reports = []
    def report(self, phase, message, done):
        self.reports.append([phase, message, done])

class Stop:  # likewise
    questions = 0
    def stopRequested(self):
        Stop.questions += 1
        return 0 <= int(sys.argv[5]) < Stop.questions

videos, work, output = json.loads(sys.argv[1]), sys.argv[2], sys.argv[3]
prefixes = json.loads(sys.argv[4])
plan = json.loads(bridge.plan_disc(json.dumps(videos), "memories", work, Listener()))
texts = {text["id"]: prefixes.get(text["kind"], "") + text["text"] for text in plan["texts"]}
result = json.loads(
    bridge.compile_disc(work, "Nos vacances", json.dumps(texts), output, False, Listener(), Stop())
)
print(json.dumps({"plan": plan, "result": result, "reports": Listener.reports}))
"""


@pytest.fixture(scope="module")
def videos(tmp_path_factory: pytest.TempPathFactory) -> list[Path]:
    """Two videos as a phone films them: 1080 lines at 30 images per second, AAC sound, MP4."""
    folder = tmp_path_factory.mktemp("DCIM")
    made = []
    for name, seconds in (("VID 10.mp4", 2), ("VID 9.mp4", 3)):
        path = folder / name
        subprocess.run(
            [
                "ffmpeg", "-hide_banner", "-nostdin", "-v", "error",
                "-f", "lavfi", "-i", f"testsrc2=size=1920x1080:rate=30:duration={seconds}",
                "-f", "lavfi", "-i", f"sine=frequency=440:sample_rate=48000:duration={seconds}",
                "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
                "-c:a", "aac", str(path),
            ],
            check=True, capture_output=True, timeout=300,
        )  # fmt: skip
        made.append(path)
    return made


def make(
    videos: list[Path], folder: Path, prefixes: dict[str, str], stop_after: int = -1
) -> dict[str, Any]:
    done = subprocess.run(
        [
            sys.executable, "-c", MAKE, json.dumps([str(video) for video in videos]),
            str(folder / "work"), str(folder / "Download" / "BDStyler"), json.dumps(prefixes),
            str(stop_after),
        ],
        capture_output=True, encoding="utf-8", timeout=600, check=False,
        env={**os.environ, "PYTHONPATH": str(ANDROID_PYTHON), "PYTHONIOENCODING": "utf-8"},
    )  # fmt: skip
    assert done.returncode == 0, done.stderr
    answer: dict[str, Any] = json.loads(done.stdout)
    return answer


def test_a_disc_of_the_videos_of_a_phone(videos: list[Path], tmp_path: Path) -> None:
    answer = make(videos, tmp_path, {"button": "Vidéo : ", "text": "Texte : "})
    plan, result, reports = answer["plan"], answer["result"], answer["reports"]

    # The plan: the videos in the order of their names, at the frame rate of the phone.
    assert [title["file"] for title in plan["titles"]] == ["VID 9.mp4", "VID 10.mp4"]
    assert [title["duration_ms"] // 1000 for title in plan["titles"]] == [3, 2]
    assert plan["frame_rate"] == "29.97"
    assert plan["errors"] == []
    assert plan["size_bound"] > 0
    assert plan["room"]["needed"] == 2 * plan["size_bound"] + 1_000_000  # the disc, then its image
    assert plan["room"]["free"] > 0
    assert [text["kind"] for text in plan["texts"]] == ["text", "text", "button", "button"]

    # The disc: right, checked by the judges, its image in the folder asked, nothing else left.
    assert result["ok"], result
    assert result["outcome"] == "succeeded" and result["failures"] == []
    assert result["checks"] > 40 and result["iso_verified"] is True
    iso = Path(result["iso_path"])
    assert iso.parent == tmp_path / "Download" / "BDStyler"
    assert iso.name.startswith("Nos vacances ") and iso.stat().st_size == result["iso_bytes"]
    assert sorted(path.name for path in (tmp_path / "work").iterdir()) == ["project.bdstyler"]

    phases = [phase for phase, _, _ in reports]
    assert sorted(set(phases), key=phases.index) == ["analyze", "compile", "check"]
    compiling = [share for phase, _, share in reports if phase != "analyze"]
    assert compiling == sorted(compiling) and compiling[-1] == 1


def test_a_disc_stopped_leaves_nothing(videos: list[Path], tmp_path: Path) -> None:
    answer = make(videos, tmp_path, {}, stop_after=3)
    result = answer["result"]
    assert result["outcome"] == "cancelled" and not result["ok"]
    assert result["iso_path"] is None
    assert list((tmp_path / "Download" / "BDStyler").iterdir()) == []
    assert sorted(path.name for path in (tmp_path / "work").iterdir()) == ["project.bdstyler"]
