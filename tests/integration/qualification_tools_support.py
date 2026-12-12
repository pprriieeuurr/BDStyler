"""What the integration tests of the variants of the qualification tool share: ffmpeg and ffprobe
run on a clip, the whole tool run in its short version, and a module of ``tools/`` loaded by its
path, as the script finds it.
"""

from __future__ import annotations

import importlib.util
import shutil
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType

ROOT = Path(__file__).resolve().parents[2]
TOOLS = ROOT / "tools"
TOOL = TOOLS / "make_qualification_disc.py"


def run_ffmpeg(*arguments: str | Path) -> None:
    done = subprocess.run(
        [shutil.which("ffmpeg") or "ffmpeg", "-hide_banner", "-nostdin", "-v", "error", "-y",
         *map(str, arguments)],
        capture_output=True, text=True, timeout=600, check=False,
    )  # fmt: skip
    assert done.returncode == 0, done.stderr[-2000:]


def probe(path: Path, entries: str, select: str = "v:0") -> str:
    done = subprocess.run(
        [shutil.which("ffprobe") or "ffprobe", "-v", "error", "-select_streams", select,
         "-show_entries", entries, "-of", "default=nokey=1:noprint_wrappers=1", str(path)],
        capture_output=True, text=True, timeout=120, check=True,
    )  # fmt: skip
    return done.stdout.split()[0]  # ffprobe lists a TS program's video stream twice


def make(out: Path, *options: str, timeout: int = 1800) -> subprocess.CompletedProcess[str]:
    """The whole tool, in its short version and without the image, in a process of its own."""
    return subprocess.run(
        [sys.executable, str(TOOL), "--quick", *options, "--no-iso", "--out", str(out)],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout,
        check=False,
    )  # fmt: skip


def loaded_tool(filename: str) -> Iterator[ModuleType]:
    """``tools/<filename>`` loaded by its path (the body of a fixture); what it imported from
    ``tools/`` leaves ``sys.modules`` and the path afterwards.
    """
    sys.path.insert(0, str(TOOLS))
    name = f"bdstyler_{Path(filename).stem}_integration"
    spec = importlib.util.spec_from_file_location(name, TOOLS / filename)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module  # dataclasses looks for it there
    try:
        spec.loader.exec_module(module)
        yield module
    finally:
        sys.path.remove(str(TOOLS))
        siblings = [
            loaded
            for loaded, imported in sys.modules.items()
            if Path(getattr(imported, "__file__", None) or "").parent == TOOLS
        ]
        for loaded in [name, *siblings]:
            sys.modules.pop(loaded, None)
