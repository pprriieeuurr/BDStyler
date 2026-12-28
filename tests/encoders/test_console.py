"""No console window on Windows for the programs that BDStyler starts
(:mod:`bdstyler.encoders.console`).

On Windows, a console program that an application without a console starts opens a window of its
own, unless it is started with ``CREATE_NO_WINDOW``. During the compilation of a disc, such
windows kept coming up over the user's work, and closing one stopped the compilation.
"""

from __future__ import annotations

import ast
import subprocess
import sys
from pathlib import Path

import pytest

import bdstyler
from bdstyler.encoders.console import NO_WINDOW

PACKAGE = Path(bdstyler.__file__).parent
#: Never run on Windows.
NOT_ON_WINDOWS = {"burn/linux.py", "burn/macos.py"}
#: Starts the burning tool of the system, which has its own window: flags of its own.
OWN_FLAGS = {"burn/system_tool.py": "_CREATION_FLAGS"}
STARTERS = {"Popen", "call", "check_call", "check_output", "run"}


def _sources() -> list[tuple[str, ast.Module]]:
    return [
        (path.relative_to(PACKAGE).as_posix(), ast.parse(path.read_text(encoding="utf-8")))
        for path in sorted(PACKAGE.rglob("*.py"))
    ]


def _starts(tree: ast.Module) -> list[ast.Call]:
    """The calls ``subprocess.run(…)``, ``subprocess.Popen(…)`` and their kind."""
    return [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr in STARTERS
        and isinstance(node.func.value, ast.Name)
        and node.func.value.id == "subprocess"
    ]


def test_every_program_started_on_windows_gets_no_console_window() -> None:
    checked: list[str] = []
    wrong: list[str] = []
    for name, tree in _sources():
        if name in NOT_ON_WINDOWS:
            continue
        for call in _starts(tree):
            flags = {keyword.arg: keyword.value for keyword in call.keywords}.get("creationflags")
            expected = OWN_FLAGS.get(name, "NO_WINDOW")
            checked.append(name)
            if not (isinstance(flags, ast.Name) and flags.id == expected):
                wrong.append(f"{name}:{call.lineno}")
    assert wrong == []
    # the check does see the launchers (ffmpeg, ffprobe and the reading of pictures)
    assert {
        "encoders/ffprobe.py",
        "encoders/runner.py",
        "encoders/tools.py",
        "raster/picture_decode.py",
    } <= set(checked)


def test_subprocess_is_only_reached_through_its_module() -> None:
    # "from subprocess import run" would slip past the check above
    found = [
        name
        for name, tree in _sources()
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom) and node.module == "subprocess"
    ]
    assert found == []


@pytest.mark.skipif(sys.platform != "win32", reason="console windows are a Windows matter")
def test_a_program_started_by_an_application_without_console_has_no_window(
    tmp_path: Path,
) -> None:
    assert NO_WINDOW == subprocess.CREATE_NO_WINDOW
    windowless = Path(sys.executable).with_name("pythonw.exe")
    if not windowless.is_file():
        pytest.skip("no pythonw.exe beside the interpreter")
    answer = tmp_path / "answer.txt"
    # what the parent runs: BDStyler's launcher, with a child that says whether it has a window
    script = (
        "import sys\n"
        "from pathlib import Path\n"
        "sys.path.insert(0, sys.argv[3])\n"
        "from bdstyler.encoders.runner import run_capture\n"
        "code = 'import ctypes; print(ctypes.windll.kernel32.GetConsoleWindow())'\n"
        "done = run_capture([sys.argv[2], '-I', '-c', code], timeout=60)\n"
        "Path(sys.argv[1]).write_bytes(done.stdout)\n"
    )
    subprocess.run(
        [str(windowless), "-I", "-c", script, str(answer), sys.executable, str(PACKAGE.parent)],
        check=True,
        timeout=120,
    )
    assert answer.read_bytes().strip() == b"0"
