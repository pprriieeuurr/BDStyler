"""What the Kotlin code of the Android application calls: each function answers in JSON."""

from __future__ import annotations

import importlib
import json
import pkgutil
import platform

import bdstyler

#: Packages of BDStyler that the application needs, all their modules included.
PACKAGES = ("bdstyler.models", "bdstyler.core")


def get_environment_info() -> str:
    """The versions of Python and BDStyler, and what stops each package from being imported here
    (``imports``: null if nothing does).
    """
    info = {
        "python": platform.python_version(),
        "bdstyler": bdstyler.__version__,
        "imports": {name: _import_error(name) for name in PACKAGES},
    }
    return json.dumps(info)


def _import_error(package: str) -> str | None:
    try:
        path = importlib.import_module(package).__path__
        for module in pkgutil.iter_modules(path, f"{package}."):
            importlib.import_module(module.name)
    except Exception as exc:
        return f"{type(exc).__name__}: {exc}"
    return None
