"""What the Kotlin code of the Android application calls: each function answers in JSON."""

from __future__ import annotations

import importlib
import json
import pkgutil
import platform
from pathlib import Path
from typing import Protocol

import bdstyler
from bdstyler import i18n
from bdstyler.encoders.tools import TOOLS, inspect_tool
from bdstyler_android import tools

#: Packages that the application needs, all their modules included.
PACKAGES = (
    "bdstyler.models",
    "bdstyler.core",
    "bdstyler.diagnostics",
    "bdstyler.raster",
    "bdstyler_android",
)


class ProgressListener(Protocol):
    """What the Kotlin code gives to follow a long task (``ProgressListener`` in Kotlin): see
    :data:`.compiling.Report`."""

    def report(self, phase: str, message: str, done: float) -> None: ...


class StopSignal(Protocol):
    """What the Kotlin code gives to stop a long task (``StopSignal`` in Kotlin): asked regularly
    whether the user wants it stopped."""

    def stopRequested(self) -> bool: ...  # named as in Kotlin


def set_up(native_library_dir: str, files_dir: str, languages: str) -> str:
    """Prepares this process for the core, once Python has started: ffmpeg and ffprobe of the
    application in the PATH (:func:`.tools.link_tools`, links in ``files_dir/bin``), and the
    language of the messages, the first of ``languages`` (those of the device, in order of
    preference: "fr-FR,en-US") that the core knows.

    Answers ``{"language": ...}``, the language chosen.
    """
    tools.link_tools(Path(native_library_dir), Path(files_dir) / "bin")
    tags = [tag for tag in languages.split(",") if tag]
    return json.dumps({"language": i18n.install(i18n.choose_language(None, tags))})


def get_environment_info() -> str:
    """The versions of Python and BDStyler, what stops each package from being imported here
    (``imports``: null if nothing does), and the version of each tool with what is wrong with it
    (``tools``: ``problem`` null if nothing is).
    """
    info = {
        "python": platform.python_version(),
        "bdstyler": bdstyler.__version__,
        "imports": {name: _import_error(name) for name in PACKAGES},
        "tools": {name: _tool(name) for name in TOOLS},
    }
    return json.dumps(info)


def compile_sample_disc(work_dir: str, listener: ProgressListener | None = None) -> str:
    """The sample disc, made in ``work_dir`` (:func:`.sample_disc.compile_sample_disc`)."""
    from bdstyler_android import sample_disc  # here: a module that fails to import fails here

    report = None if listener is None else listener.report
    return json.dumps(sample_disc.compile_sample_disc(Path(work_dir), report))


def get_templates() -> str:
    """The templates that take videos (:func:`.films_disc.template_choices`)."""
    from bdstyler_android import films_disc

    return json.dumps(films_disc.template_choices())


def plan_disc(
    videos: str, template: str, work_dir: str, listener: ProgressListener | None = None
) -> str:
    """The disc of the videos (a JSON list of their paths) with a template, prepared in
    ``work_dir`` (:func:`.films_disc.plan_disc`).
    """
    from bdstyler_android import films_disc

    paths = [Path(path) for path in json.loads(videos)]
    report = None if listener is None else listener.report
    return json.dumps(films_disc.plan_disc(paths, template, Path(work_dir), report))


def compile_disc(
    work_dir: str,
    name: str,
    texts: str,
    output_dir: str,
    draft: bool,
    listener: ProgressListener | None = None,
    stop: StopSignal | None = None,
) -> str:
    """The disc prepared in ``work_dir``, named ``name``, with the ``texts`` of its menus (a JSON
    object: identifier of an element → its text), compiled into an ISO image in ``output_dir``
    (:func:`.films_disc.compile_disc`).
    """
    from bdstyler_android import films_disc

    result = films_disc.compile_disc(
        Path(work_dir),
        name,
        json.loads(texts),
        Path(output_dir),
        None if listener is None else listener.report,
        draft=bool(draft),
        cancel=None if stop is None else lambda: bool(stop.stopRequested()),
    )
    return json.dumps(result)


def _import_error(package: str) -> str | None:
    try:
        path = importlib.import_module(package).__path__
        for module in pkgutil.iter_modules(path, f"{package}."):
            importlib.import_module(module.name)
    except Exception as exc:
        return f"{type(exc).__name__}: {exc}"
    return None


def _tool(name: str) -> dict[str, str | None]:
    info = inspect_tool(name, tools.linked_dir())  # the links of set_up, then the system PATH
    return {"version": info.version, "problem": info.problem}
