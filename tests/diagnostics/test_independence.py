"""The judges share no code with what they judge: neither Qt, nor a disc library, nor the writer.

Only the standard library and, for ``expectations``, the plan (the data the writer receives).
"""

from __future__ import annotations

import ast
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path

import bdstyler.diagnostics

PACKAGE = Path(bdstyler.diagnostics.__file__).parent
ALLOWED = ("bdstyler.diagnostics", "bdstyler.bdmv.plan")
MODULES = sorted(path.stem for path in PACKAGE.glob("*.py") if path.stem != "__init__")


def imports(path: Path) -> Iterator[str]:
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            yield from (alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0, f"{path.name}: relative import"
            assert node.module is not None
            yield node.module


def test_the_modules_import_the_standard_library_and_the_plan_only() -> None:
    assert MODULES == [
        "audio_types",
        "bdparse",
        "expectations",
        "ig_pictures",
        "popup",
        "semantics",
        "udfcheck",
        "video_format",
    ]
    for path in sorted(PACKAGE.glob("*.py")):
        for name in imports(path):
            if name.split(".")[0] == "bdstyler":
                assert name.startswith(ALLOWED), f"{path.name} imports {name}"
            else:
                assert name.split(".")[0] in sys.stdlib_module_names, f"{path.name} imports {name}"


def test_loading_the_judges_loads_neither_qt_nor_a_disc_library() -> None:
    names = ", ".join(f"bdstyler.diagnostics.{module}" for module in MODULES)
    code = (
        f"import sys, {names}\n"
        "print(sorted(name for name in sys.modules if name.split('.')[0] in "
        "('PySide6', 'shiboken6', 'bdmvkit', 'udfkit') or name == 'bdstyler.bdmv.bdmvkit_writer'))"
    )
    done = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, timeout=60, check=True
    )
    assert done.stdout.strip() == "[]"
