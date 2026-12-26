"""Self-test of the application: ``BDStyler --self-test [REPORT.json]``.

Checks that the application is complete, without showing anything or writing anything other
than the report. This is what ``tools/build_app.py`` runs on the application built by
PyInstaller: a module loaded on demand, a Qt plugin or a translation can be missing from it
without the build failing.

* **Checks** (return code 1 if one fails): Qt and its platform, translations of Qt's
  standard buttons and BDStyler's catalogs for each interface language, image formats
  offered on import, icon, main window of each interface (the modern one draws its icons
  with Qt's SVG), templates of the start dialog (built, drawn and valid), disc writing
  libraries (bdmvkit, udfkit) with their modules loaded on demand.
* **Information** (never blocking): ffmpeg and ffprobe, which the user installs themselves
  and designates in the Preferences; how BDStyler burns on this system and the optical drives
  that it finds (they are named, nothing is asked of their disc); the burning tool of the
  system that "Tool of the system" would open, and the search paths of a packaged application
  that such a program is spared (``LD_LIBRARY_PATH`` apart: the application takes its folders
  off it as it starts).

The report is a JSON (``"format": "bdstyler-self-test"``) written to the given file,
otherwise to the standard output. The windowed application has none: give it a file
(otherwise the return code is 2).
"""

from __future__ import annotations

import importlib
import json
import os
import platform
import sys
from collections.abc import Callable, Mapping
from dataclasses import asdict, dataclass
from importlib import metadata
from pathlib import Path
from typing import Any

from PySide6.QtCore import qVersion
from PySide6.QtGui import QGuiApplication, QImageReader

from bdstyler import __version__, i18n
from bdstyler import burn as burning
from bdstyler.burn import Backend
from bdstyler.burn.system_tool import BurnTool, find_burn_tool, system_environment
from bdstyler.core.settings import SettingsStore, inspect_tools
from bdstyler.core.templates import templates
from bdstyler.encoders.tools import ToolInfo
from bdstyler.models import Severity, validate_project

from .main_window import MainWindow
from .modern.window import ModernWindow
from .preferences_dialog import describe_tool
from .qt_utils import IMAGE_EXTENSIONS, QT_SOURCE_LANGUAGE, qt_translator
from .template_dialog import TemplateDialog

__all__ = [
    "DISC_DISTRIBUTIONS",
    "DISC_MODULES",
    "REPORT_FORMAT",
    "Check",
    "burning_information",
    "run_checks",
    "run_self_test",
    "self_test_report",
]

REPORT_FORMAT = "bdstyler-self-test"
REPORT_VERSION = 2  # 2: BDStyler catalogs, "languages" field

#: Modules of the disc libraries that BDStyler imports on demand, when compiling: PyInstaller
#: does not discover them on its own. ``tools/build_app.py`` bundles them, a test checks that
#: the list covers each import of ``src/``.
DISC_MODULES = (
    "bdmvkit",
    "bdmvkit.disc",
    "bdmvkit.encode",
    "bdmvkit.errors",
    "bdmvkit.formats",
    "bdmvkit.hdmv",
    "bdmvkit.igs",
    "bdmvkit.m2ts",
    "bdmvkit.nav",
    "bdmvkit.pgs",
    "bdmvkit.program",
    "udfkit",
    "udfkit.bluray",
    "udfkit.errors",
)
#: Corresponding distributions, whose version is read from the bundled metadata.
DISC_DISTRIBUTIONS = tuple(sorted({module.split(".")[0] for module in DISC_MODULES}))


@dataclass(frozen=True, slots=True)
class Check:
    """A check of the self-test: passed or not, and what was found."""

    name: str
    ok: bool
    detail: str


def run_checks(app: QGuiApplication) -> tuple[list[Check], dict[str, str | None]]:
    """The blocking checks, and the version of each disc library (``None`` if absent) read from
    its metadata.
    """
    disc, versions = check_disc_libraries()
    checks = [
        check_qt(app),
        check_translations(),
        check_catalogs(),
        check_image_formats(),
        check_icon(app),
        check_main_window(),
        check_modern_interface(),
        check_templates(),
        disc,
    ]
    return checks, versions


def check_qt(app: QGuiApplication) -> Check:
    name = app.platformName()
    return Check("Qt", bool(name), f"Qt {qVersion()}, platform '{name}'")


def check_translations(folder: str | None = None) -> Check:
    """Qt's standard buttons translated into each interface language (English is Qt's own);
    ``folder``: Qt's translations folder, PySide6's by default.
    """
    found: list[str] = []
    missing: list[str] = []
    for language in i18n.available_languages():
        if language == QT_SOURCE_LANGUAGE:
            continue
        translator = qt_translator(language, folder)
        cancel = translator.translate("QPlatformTheme", "Cancel") if translator else ""
        if cancel:
            found.append(f"{language}: 'Cancel' → '{cancel}'")
        else:
            missing.append(f"qtbase_{language}")
    if missing:
        detail = f"missing: {', '.join(missing)} — the standard buttons would stay in English"
        return Check("Qt translations", False, detail)
    return Check("Qt translations", True, "; ".join(found) or "no language to translate")


def check_catalogs(directory: Path = i18n.LOCALE_DIR) -> Check:
    """BDStyler's catalogs (``locale/*.po``): present, readable, and how many texts each one
    translates.
    """
    name = "BDStyler catalogs"
    languages = [
        language
        for language in i18n.available_languages(directory)
        if language != i18n.SOURCE_LANGUAGE
    ]
    if not languages:
        return Check(name, False, f"none in {directory}: the interface would stay in French")
    found: list[str] = []
    problems: list[str] = []
    for language in languages:
        path = directory / f"{language}.po"
        try:
            messages = i18n.parse_po(path.read_text(encoding="utf-8"), source=str(path))
            i18n.load_catalog(language, directory)  # header included (plural rule)
        except (OSError, ValueError) as exc:
            problems.append(f"{language} ({type(exc).__name__}: {exc})")
            continue
        entries = [m for m in messages if not m.is_header and not m.obsolete]
        done = sum(message.translated for message in entries)
        found.append(f"{language}: {done}/{len(entries)} texts translated")
    if problems:
        return Check(name, False, "unreadable: " + "; ".join(problems))
    return Check(name, True, "; ".join(found))


def check_image_formats() -> Check:
    readable = {
        bytes(name.data()).decode("ascii", "replace").lower()
        for name in QImageReader.supportedImageFormats()
    }
    wanted = sorted(extension.lstrip(".") for extension in IMAGE_EXTENSIONS)
    missing = [extension for extension in wanted if extension not in readable]
    if missing:
        return Check("image formats", False, "unreadable: " + ", ".join(missing))
    return Check("image formats", True, ", ".join(wanted))


def check_icon(app: QGuiApplication) -> Check:
    icon = app.windowIcon()
    sizes = sorted({size.width() for size in icon.availableSizes()})
    if icon.isNull() or not sizes:
        return Check("icon", False, "no application icon")
    return Check("icon", True, f"{len(sizes)} sizes, from {sizes[0]} to {sizes[-1]} px")


def check_main_window() -> Check:
    try:
        window = MainWindow(restore_state=False)  # preferences in memory: nothing is written
        menus = [action.text().replace("&", "") for action in window.menuBar().actions()]
    except Exception as exc:  # the self-test reports the failure instead of stopping
        return Check("main window", False, f"{type(exc).__name__}: {exc}")
    return Check("main window", bool(menus), "menus: " + ", ".join(menus))


def check_modern_interface() -> Check:
    """The modern interface: its ribbon built, and its icons drawn (which needs Qt's SVG)."""
    name = "modern interface"
    try:
        window = ModernWindow(restore_state=False)
        tabs = window.ribbon_tabs()
        image = window.act_compile.icon().pixmap(32, 32).toImage()
        drawn = any(
            image.pixelColor(x, y).alpha()
            for x in range(image.width())
            for y in range(image.height())
        )
    except Exception as exc:  # the self-test reports the failure instead of stopping
        return Check(name, False, f"{type(exc).__name__}: {exc}")
    if not drawn:
        return Check(name, False, "its icons are blank: Qt's SVG renderer draws nothing")
    return Check(name, bool(tabs), "ribbon: " + ", ".join(tabs))


def check_templates() -> Check:
    """The start dialog: every template is built and drawn, in each of its variants, and none of
    these projects has an error.
    """
    try:
        dialog = TemplateDialog(startup=True)
        shown = dialog.gallery.count()
        drawn = 0
        for key in dialog.template_keys():
            dialog.select_template(key)
            drawn += dialog.variants.count()
        dialog.deleteLater()
        invalid = []
        offered = 0
        for template in templates():
            offered += len(template.variants)
            keys: list[str | None] = [variant.key for variant in template.variants]
            for variant in keys or [None]:
                issues = validate_project(template.build(variant))
                if any(issue.severity is Severity.ERROR for issue in issues):
                    invalid.append(f"{template.key}/{variant or '-'}")
    except Exception as exc:  # the self-test reports the failure instead of stopping
        return Check("templates", False, f"{type(exc).__name__}: {exc}")
    detail = f"{shown} templates in the start dialog, {drawn} variants"
    if invalid:
        detail += ", invalid: " + ", ".join(invalid)
    complete = shown == len(templates()) and drawn == offered
    return Check("templates", complete and not invalid, detail)


def check_disc_libraries() -> tuple[Check, dict[str, str | None]]:
    problems: list[str] = []
    for module in DISC_MODULES:
        try:
            importlib.import_module(module)
        except Exception as exc:  # module missing, or broken on import
            problems.append(f"module {module} ({type(exc).__name__}: {exc})")
    versions: dict[str, str | None] = {}
    for distribution in DISC_DISTRIBUTIONS:
        try:
            versions[distribution] = metadata.version(distribution)
        except metadata.PackageNotFoundError:
            versions[distribution] = None
            problems.append(f"metadata of {distribution}")
    name = "disc libraries"
    if problems:
        return Check(name, False, "missing: " + "; ".join(problems)), versions
    return Check(name, True, ", ".join(f"{d} {v}" for d, v in versions.items())), versions


def burning_information(
    find: Callable[[], BurnTool | None] = find_burn_tool,
    environ: Mapping[str, str] | None = None,
    *,
    backend: Callable[[], Backend | None] | None = None,
    engine: str | None = None,
) -> list[str]:
    """How BDStyler burns here and the optical drives it finds (none is required), the burning
    tool of the system that would be opened instead, then the search paths that this
    application still holds changed and that a program of the system is spared (its own
    folders are already off ``LD_LIBRARY_PATH``).

    ``backend`` gives what burns on this system and ``engine`` names it (by default, those of
    :mod:`bdstyler.burn`).
    """
    env = os.environ if environ is None else environ
    name = burning.backend_name() if engine is None else engine
    lines = [f"burning engine: {name or 'none on this system'}"]
    try:
        found = (backend or burning.backend)()
        if found is not None:
            drives = [drive.label for drive in found.drives()]
            lines.append("optical drives: " + ("; ".join(drives) if drives else "none found"))
    except Exception as exc:  # an information: what goes wrong is said, and blocks nothing
        lines.append(f"optical drives: not listed ({type(exc).__name__}: {exc})")
    tool = find()
    lines.append(
        "burning tool: none known on this system"
        if tool is None
        else f"burning tool: {tool.name} — {tool.program}"
    )
    for_the_system = system_environment(env)
    spared = sorted(name for name, value in env.items() if for_the_system.get(name) != value)
    if spared:
        lines.append("kept from the programs of the system: " + ", ".join(spared))
    return lines


def self_test_report(
    app: QGuiApplication,
    *,
    settings: SettingsStore,
    inspect: Callable[[Path | None], list[ToolInfo]] = inspect_tools,
) -> dict[str, Any]:
    """The complete report, ready to be written as JSON."""
    checks, versions = run_checks(app)
    return {
        "format": REPORT_FORMAT,
        "version": REPORT_VERSION,
        "bdstyler": __version__,
        "python": platform.python_version(),
        "machine": platform.machine(),
        "frozen": bool(getattr(sys, "frozen", False)),
        "executable": sys.executable,
        "qt": qVersion(),
        "platform": app.platformName(),
        "libraries": versions,
        "languages": list(i18n.available_languages()),
        "ok": all(check.ok for check in checks),
        "checks": [asdict(check) for check in checks],
        "information": [
            *(describe_tool(info) for info in inspect(settings.settings.tools_dir)),
            *burning_information(),
        ],
    }


def run_self_test(
    app: QGuiApplication,
    report: Path | None,
    *,
    settings: SettingsStore | None = None,
    inspect: Callable[[Path | None], list[ToolInfo]] = inspect_tools,
) -> int:
    """Writes the report; 0 if the application is complete, 1 if not, 2 if it could not be output.

    ``settings``: preferences to consult for ffmpeg (the user's by default, read without being
    modified).
    """
    store = SettingsStore.default() if settings is None else settings
    data = self_test_report(app, settings=store, inspect=inspect)
    text = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    if report is not None:
        report.write_text(text, encoding="utf-8")
    elif sys.stdout is not None:
        sys.stdout.write(text)
    else:
        return 2
    return 0 if data["ok"] else 1
