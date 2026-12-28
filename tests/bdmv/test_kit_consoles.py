"""The programs that ``bdmvkit`` starts show no console window on Windows
(:mod:`bdstyler.bdmv.kit_consoles`).
"""

from __future__ import annotations

import ast
import subprocess
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from bdstyler.bdmv import bdmvkit_writer, kit_consoles
from bdstyler.bdmv.kit_consoles import hide_consoles
from bdstyler.encoders.console import NO_WINDOW


def fake_library() -> tuple[SimpleNamespace, list[tuple[Any, dict[str, Any]]]]:
    """A stand-in for ``bdmvkit.encode``: what its ``subprocess.run`` is called with."""
    calls: list[tuple[Any, dict[str, Any]]] = []

    def run(command: Any, **options: Any) -> str:
        calls.append((command, options))
        return "done"

    return SimpleNamespace(subprocess=SimpleNamespace(run=run, PIPE=-1)), calls


@pytest.fixture(autouse=True)
def no_console(monkeypatch: pytest.MonkeyPatch) -> None:
    """As the installed application: the tests run in a terminal."""
    monkeypatch.setattr(kit_consoles, "_has_console", lambda: False)


class TestHideConsoles:
    def test_run_gets_the_flag_and_keeps_the_rest(self) -> None:
        library, calls = fake_library()
        hide_consoles(library)
        assert library.subprocess.run(["ffprobe"], capture_output=True, text=True) == "done"
        assert calls == [
            (["ffprobe"], {"capture_output": True, "text": True, "creationflags": NO_WINDOW})
        ]

    def test_a_process_with_a_console_leaves_its_programs_in_it(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # bdstyler-cli: Ctrl+C must reach the menu that the library is encoding
        monkeypatch.setattr(kit_consoles, "_has_console", lambda: True)
        library, calls = fake_library()
        hide_consoles(library)
        library.subprocess.run(["ffmpeg"])
        assert calls == [(["ffmpeg"], {"creationflags": 0})]

    def test_flags_that_are_given_are_kept(self) -> None:
        library, calls = fake_library()
        hide_consoles(library)
        library.subprocess.run(["ffmpeg"], creationflags=123)
        assert calls == [(["ffmpeg"], {"creationflags": 123})]

    def test_the_other_names_of_subprocess_are_the_real_ones(self) -> None:
        library, _ = fake_library()
        real = library.subprocess
        hide_consoles(library)
        assert library.subprocess.PIPE == real.PIPE

    def test_a_module_that_starts_no_program_is_left_alone(self) -> None:
        library = SimpleNamespace()
        hide_consoles(library)
        assert not hasattr(library, "subprocess")

    def test_a_second_call_changes_nothing(self) -> None:
        library, _ = fake_library()
        hide_consoles(library)
        first = library.subprocess
        hide_consoles(library)
        assert library.subprocess is first


class TestWithTheLibrary:
    def test_its_probes_get_no_window(self, monkeypatch: pytest.MonkeyPatch) -> None:
        pytest.importorskip("bdmvkit.encode")
        _, encode, _ = bdmvkit_writer._import_kit()
        seen: list[Any] = []

        def run(command: Any, **options: Any) -> subprocess.CompletedProcess[str]:
            seen.append(options.get("creationflags"))
            return subprocess.CompletedProcess(command, 0, "12.5\n", "")

        monkeypatch.setattr(subprocess, "run", run)
        assert encode.media_seconds("menu.mp4", "ffmpeg") == 12.5
        assert seen == [NO_WINDOW]

    def test_it_starts_programs_only_where_the_complement_is(self) -> None:
        # a new version of the library that started a program elsewhere, or otherwise, would
        # show its windows again: the complement only covers bdmvkit.encode and its run
        found: set[tuple[str, str, str]] = set()
        for name in ("bdmvkit", "udfkit"):
            library = pytest.importorskip(name)
            root = Path(library.__file__).parent
            for path in root.rglob("*.py"):
                for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                    where = path.relative_to(root).as_posix()
                    if isinstance(node, ast.ImportFrom) and node.module == "subprocess":
                        found.add((name, where, "from subprocess"))
                    elif isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
                        module = node.value.id
                        if module == "subprocess" or (
                            module == "os" and node.attr in {"system", "popen", "startfile"}
                        ):
                            found.add((name, where, f"{module}.{node.attr}"))
        assert found == {("bdmvkit", "encode.py", "subprocess.run")}
