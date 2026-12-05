"""The Python side of the Android application (``android/``), where there is no Qt."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

import bdstyler

ANDROID_PYTHON = Path(__file__).resolve().parents[1] / "android" / "app" / "src" / "main" / "python"
#: A stand-in for ffmpeg or ffprobe, which answers what BDStyler asks of them.
FAKE_TOOL = """#!/bin/sh
case "$*" in
  *-encoders*) echo " V....D libx264              libx264 H.264 / AVC / MPEG-4 AVC" ;;
  *) echo "{tool} version 9.9-test Copyright (c) the FFmpeg developers" ;;
esac
"""
posix_only = pytest.mark.skipif(
    sys.platform == "win32", reason="symbolic links and shell scripts: as on Android, not Windows"
)


def run_android(code: str, *arguments: str) -> str:
    """Standard output of ``code``, run as on Android: the Python of the application, no Qt."""
    done = subprocess.run(
        [sys.executable, "-c", "import sys\nsys.modules['PySide6'] = None\n" + code, *arguments],
        capture_output=True,
        text=True,
        check=True,
        env={**os.environ, "PYTHONPATH": str(ANDROID_PYTHON)},
    )
    return done.stdout


def native_libraries(folder: Path) -> Path:
    """``folder``, made as the folder where Android unpacks the programs of the APK."""
    folder.mkdir(parents=True)
    for tool in ("ffmpeg", "ffprobe"):
        program = folder / f"lib{tool}.so"
        program.write_text(FAKE_TOOL.format(tool=tool), encoding="utf-8")
        program.chmod(0o755)
    return folder


def test_the_core_imports_without_qt() -> None:
    info = json.loads(
        run_android("from bdstyler_android import bridge\nprint(bridge.get_environment_info())\n")
    )
    assert info["bdstyler"] == bdstyler.__version__
    assert info["imports"] == {
        "bdstyler.models": None,
        "bdstyler.core": None,
        "bdstyler.diagnostics": None,
        "bdstyler.raster": None,
        "bdstyler_android": None,
    }
    assert set(info["tools"]) == {"ffmpeg", "ffprobe"}


@posix_only
def test_the_programs_of_the_apk_become_ffmpeg_and_ffprobe_in_the_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.syspath_prepend(str(ANDROID_PYTHON))
    monkeypatch.setenv("PATH", os.defpath)
    monkeypatch.delenv("BDSTYLER_TOOLS_DIR", raising=False)  # restored after the test
    from bdstyler_android import tools

    bin_dir = tmp_path / "files" / "bin"
    first = native_libraries(tmp_path / "lib-1")
    assert tools.link_tools(first, bin_dir) == {
        "ffmpeg": first / "libffmpeg.so",
        "ffprobe": first / "libffprobe.so",
    }
    assert shutil.which("ffmpeg") == str(bin_dir / "ffmpeg")
    assert os.readlink(bin_dir / "ffprobe") == str(first / "libffprobe.so")

    # An update of the application moves its libraries: the links follow them.
    second = native_libraries(tmp_path / "lib-2")
    tools.link_tools(second, bin_dir)
    assert os.readlink(bin_dir / "ffmpeg") == str(second / "libffmpeg.so")
    assert os.environ["PATH"].split(os.pathsep).count(str(bin_dir)) == 1
    assert sorted(path.name for path in bin_dir.iterdir()) == ["ffmpeg", "ffprobe"]

    # Built without ffmpeg: no link left, so that the core says that it is missing.
    assert tools.link_tools(tmp_path / "lib-3", bin_dir) == {"ffmpeg": None, "ffprobe": None}
    assert list(bin_dir.iterdir()) == []


@posix_only
def test_set_up_gives_the_core_its_tools_and_the_language_of_the_device(tmp_path: Path) -> None:
    native, files = native_libraries(tmp_path / "lib"), tmp_path / "files"
    code = (
        "from bdstyler_android import bridge\n"
        "print(bridge.set_up(sys.argv[1], sys.argv[2], 'xx-YY,de-DE,en-US'))\n"
        "print(bridge.get_environment_info())\n"
    )
    language, environment = run_android(code, str(native), str(files)).splitlines()
    assert json.loads(language) == {"language": "de"}  # the first one that the core knows
    assert json.loads(environment)["tools"] == {
        "ffmpeg": {"version": "9.9-test", "problem": None},
        "ffprobe": {"version": "9.9-test", "problem": None},
    }
