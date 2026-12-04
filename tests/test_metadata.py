"""What the package says of itself: the versions of Python it claims (classifiers,
``requires-python``) are those that the CI tests, and its docstring names every subpackage.
"""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

import bdstyler

ROOT = Path(__file__).resolve().parents[1]
CLASSIFIER = re.compile(r"Programming Language :: Python :: 3\.(\d+)")


def pythons_of_the_ci() -> list[int]:
    """Minor versions of Python 3 that the CI installs: ``python: "3.N"`` in a matrix,
    ``python-version: "3.N"`` elsewhere.
    """
    text = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    return sorted({int(minor) for minor in re.findall(r'python(?:-version)?: "3\.(\d+)"', text)})


def test_the_classifiers_span_the_pythons_that_the_ci_tests() -> None:
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    tested = pythons_of_the_ci()
    assert len(tested) >= 2, tested  # the oldest and the newest at least
    assert project["requires-python"] == f">=3.{tested[0]}"
    claimed = [int(found[1]) for c in project["classifiers"] if (found := CLASSIFIER.fullmatch(c))]
    assert claimed == list(range(tested[0], tested[-1] + 1))


def test_the_docstring_of_the_package_names_every_subpackage() -> None:
    source = ROOT / "src" / "bdstyler"
    subpackages = sorted(path.name for path in source.iterdir() if (path / "__init__.py").is_file())
    assert sorted(re.findall(r":mod:`bdstyler\.(\w+)`", bdstyler.__doc__ or "")) == subpackages
