"""Auto-test de l'application : ``BDStyler --self-test [RAPPORT.json]``.

Vérifie que l'application est complète, sans rien afficher ni rien écrire d'autre que le rapport.
C'est ce que lance ``tools/build_app.py`` sur l'application fabriquée par PyInstaller : un module
chargé à la demande, un greffon Qt ou une traduction peut y manquer sans que la fabrication échoue.

* **Contrôles** (code de retour 1 si l'un échoue) : Qt et sa plate-forme, traductions des boutons
  standard de Qt et catalogues de BDStyler pour chaque langue de l'interface, formats d'image
  proposés à l'import, icône, fenêtre principale, bibliothèques d'écriture du disque (bdmvkit,
  udfkit) avec leurs modules chargés à la demande.
* **Informations** (jamais bloquantes) : ffmpeg et ffprobe, que l'utilisateur installe lui-même
  et désigne dans les Préférences.

Le rapport est un JSON (``"format": "bdstyler-self-test"``) écrit dans le fichier indiqué, sinon
sur la sortie standard. L'application fenêtrée n'en a pas : lui indiquer un fichier (sans quoi le
code de retour est 2).
"""

from __future__ import annotations

import importlib
import json
import platform
import sys
from collections.abc import Callable
from dataclasses import asdict, dataclass
from importlib import metadata
from pathlib import Path
from typing import Any

from PySide6.QtCore import qVersion
from PySide6.QtGui import QGuiApplication, QImageReader

from bdstyler import __version__, i18n
from bdstyler.core.settings import SettingsStore, inspect_tools
from bdstyler.encoders.tools import ToolInfo

from .main_window import MainWindow
from .preferences_dialog import describe_tool
from .qt_utils import IMAGE_EXTENSIONS, QT_SOURCE_LANGUAGE, qt_translator

__all__ = [
    "DISC_DISTRIBUTIONS",
    "DISC_MODULES",
    "REPORT_FORMAT",
    "Check",
    "run_checks",
    "run_self_test",
    "self_test_report",
]

REPORT_FORMAT = "bdstyler-self-test"
REPORT_VERSION = 2  # 2 : catalogues de BDStyler, champ « languages »

#: Modules des bibliothèques du disque que BDStyler importe à la demande, au moment de compiler :
#: PyInstaller ne les découvre pas seul. ``tools/build_app.py`` les embarque, un test vérifie que
#: la liste couvre chaque import de ``src/``.
DISC_MODULES = (
    "bdmvkit",
    "bdmvkit.encode",
    "bdmvkit.formats",
    "udfkit",
    "udfkit.bluray",
    "udfkit.errors",
    "udfkit.manifest",
)
#: Distributions correspondantes, dont la version est lue dans les métadonnées embarquées.
DISC_DISTRIBUTIONS = tuple(sorted({module.split(".")[0] for module in DISC_MODULES}))


@dataclass(frozen=True, slots=True)
class Check:
    """Un contrôle de l'auto-test : réussi ou non, et ce qui a été constaté."""

    name: str
    ok: bool
    detail: str


def run_checks(app: QGuiApplication) -> tuple[list[Check], dict[str, str | None]]:
    """Les contrôles bloquants, et la version de chaque bibliothèque du disque (``None`` si absente)
    lue dans ses métadonnées."""
    disc, versions = check_disc_libraries()
    checks = [
        check_qt(app),
        check_translations(),
        check_catalogs(),
        check_image_formats(),
        check_icon(app),
        check_main_window(),
        disc,
    ]
    return checks, versions


def check_qt(app: QGuiApplication) -> Check:
    name = app.platformName()
    return Check("Qt", bool(name), f"Qt {qVersion()}, plate-forme « {name} »")


def check_translations(folder: str | None = None) -> Check:
    """Boutons standard de Qt traduits dans chaque langue de l'interface (l'anglais est celle de
    Qt) ; ``folder`` : dossier des traductions de Qt, celui de PySide6 par défaut."""
    found: list[str] = []
    missing: list[str] = []
    for language in i18n.available_languages():
        if language == QT_SOURCE_LANGUAGE:
            continue
        translator = qt_translator(language, folder)
        cancel = translator.translate("QPlatformTheme", "Cancel") if translator else ""
        if cancel:
            found.append(f"{language} : « Cancel » → « {cancel} »")
        else:
            missing.append(f"qtbase_{language}")
    if missing:
        detail = f"absentes : {', '.join(missing)} — les boutons standard resteraient en anglais"
        return Check("traductions de Qt", False, detail)
    return Check("traductions de Qt", True, " ; ".join(found) or "aucune langue à traduire")


def check_catalogs(directory: Path = i18n.LOCALE_DIR) -> Check:
    """Catalogues de BDStyler (``locale/*.po``) : présents, lisibles, et combien de textes chacun
    traduit."""
    name = "catalogues de BDStyler"
    languages = [
        language
        for language in i18n.available_languages(directory)
        if language != i18n.SOURCE_LANGUAGE
    ]
    if not languages:
        return Check(name, False, f"aucun dans {directory} : l'interface resterait en français")
    found: list[str] = []
    problems: list[str] = []
    for language in languages:
        path = directory / f"{language}.po"
        try:
            messages = i18n.parse_po(path.read_text(encoding="utf-8"), source=str(path))
            i18n.load_catalog(language, directory)  # en-tête compris (règle du pluriel)
        except (OSError, ValueError) as exc:
            problems.append(f"{language} ({type(exc).__name__} : {exc})")
            continue
        entries = [m for m in messages if not m.is_header and not m.obsolete]
        done = sum(message.translated for message in entries)
        found.append(f"{language} : {done}/{len(entries)} textes traduits")
    if problems:
        return Check(name, False, "illisible : " + " ; ".join(problems))
    return Check(name, True, " ; ".join(found))


def check_image_formats() -> Check:
    readable = {
        bytes(name.data()).decode("ascii", "replace").lower()
        for name in QImageReader.supportedImageFormats()
    }
    wanted = sorted(extension.lstrip(".") for extension in IMAGE_EXTENSIONS)
    missing = [extension for extension in wanted if extension not in readable]
    if missing:
        return Check("formats d'image", False, "illisibles : " + ", ".join(missing))
    return Check("formats d'image", True, ", ".join(wanted))


def check_icon(app: QGuiApplication) -> Check:
    icon = app.windowIcon()
    sizes = sorted({size.width() for size in icon.availableSizes()})
    if icon.isNull() or not sizes:
        return Check("icône", False, "aucune icône d'application")
    return Check("icône", True, f"{len(sizes)} tailles, de {sizes[0]} à {sizes[-1]} px")


def check_main_window() -> Check:
    try:
        window = MainWindow(restore_state=False)  # préférences en mémoire : rien n'est écrit
        menus = [action.text().replace("&", "") for action in window.menuBar().actions()]
    except Exception as exc:  # l'auto-test rapporte la panne au lieu de s'arrêter
        return Check("fenêtre principale", False, f"{type(exc).__name__} : {exc}")
    return Check("fenêtre principale", bool(menus), "menus : " + ", ".join(menus))


def check_disc_libraries() -> tuple[Check, dict[str, str | None]]:
    problems: list[str] = []
    for module in DISC_MODULES:
        try:
            importlib.import_module(module)
        except Exception as exc:  # module absent, ou cassé à l'import
            problems.append(f"module {module} ({type(exc).__name__} : {exc})")
    versions: dict[str, str | None] = {}
    for distribution in DISC_DISTRIBUTIONS:
        try:
            versions[distribution] = metadata.version(distribution)
        except metadata.PackageNotFoundError:
            versions[distribution] = None
            problems.append(f"métadonnées de {distribution}")
    name = "bibliothèques du disque"
    if problems:
        return Check(name, False, "manque : " + " ; ".join(problems)), versions
    return Check(name, True, ", ".join(f"{d} {v}" for d, v in versions.items())), versions


def self_test_report(
    app: QGuiApplication,
    *,
    settings: SettingsStore,
    inspect: Callable[[Path | None], list[ToolInfo]] = inspect_tools,
) -> dict[str, Any]:
    """Le rapport complet, prêt à écrire en JSON."""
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
        "information": [describe_tool(info) for info in inspect(settings.settings.tools_dir)],
    }


def run_self_test(
    app: QGuiApplication,
    report: Path | None,
    *,
    settings: SettingsStore | None = None,
    inspect: Callable[[Path | None], list[ToolInfo]] = inspect_tools,
) -> int:
    """Écrit le rapport ; 0 si l'application est complète, 1 sinon, 2 si rien n'a pu être rendu.

    ``settings`` : préférences à consulter pour ffmpeg (celles de l'utilisateur par défaut, lues
    sans être modifiées).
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
