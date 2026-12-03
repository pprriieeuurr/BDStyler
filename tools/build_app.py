"""Fabrique BDStyler en application autonome avec PyInstaller, puis la vérifie.

    .venv\\Scripts\\python tools\\build_app.py [--out DOSSIER] [--work DOSSIER] [--no-self-test]

Prérequis, installés avec leurs empreintes :

    python -m pip install --require-hashes --no-deps -r requirements-disc.txt
    python -m pip install --require-hashes --no-deps -r requirements-package.txt

Étapes :

1. **vérifications** : PyInstaller, bdmvkit et udfkit aux versions épinglées dans pyproject.toml,
   et complets (aucun fichier installé n'a disparu depuis) ;
2. **icône et ressource de version** (Windows) : ``BDStyler.ico`` peint par Qt (``gui/icon.py``),
   nom et version lisibles dans les propriétés du fichier ;
3. **PyInstaller** : dossier ``dist/BDStyler/`` (``BDStyler.exe`` et ``_internal/``). Un dossier
   plutôt qu'un fichier unique : démarrage immédiat, et les bibliothèques Qt restent des fichiers
   distincts, remplaçables. Application fenêtrée, sans console ;
4. **licences** : ``licences/`` reçoit les textes livrés par chaque composant embarqué, avec un
   inventaire ``LISEZMOI.txt`` qui signale ce qui manque ;
5. **contrôles** : fichiers attendus (greffon de plate-forme Qt, catalogue de chaque langue de
   l'interface et traductions de Qt correspondantes, métadonnées des bibliothèques), puis
   ``BDStyler.exe --self-test`` lancé pour de bon (``gui/self_test.py``) : modules chargés à la
   demande, greffons d'image, catalogues lisibles, fenêtre principale, versions embarquées.

Les catalogues ``src/bdstyler/locale/<langue>.po`` sont recopiés tels quels dans
``_internal/bdstyler/locale`` : l'application les lit au démarrage (``bdstyler/i18n.py``).

ffmpeg n'est pas embarqué : l'utilisateur l'installe et le désigne dans Édition → Préférences.
L'application ne fonctionne que sur le système et l'architecture qui l'ont fabriquée (Windows
ARM64 → Windows ARM64), et n'est pas signée : Smart App Control ou SmartScreen peuvent la bloquer.

Codes de retour : 0 fabriquée et vérifiée ; 1 fabriquée, mais un contrôle échoue ; 2 rien de
fabriqué (prérequis, PyInstaller) ; 3 fabriquée, mais l'auto-test n'a pas pu s'exécuter.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import os
import platform
import re
import shutil
import stat
import subprocess
import sys
import time
import tomllib
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from importlib import metadata
from pathlib import Path
from typing import Any

from bdstyler import __version__, i18n
from bdstyler.gui.app import SELF_TEST_OPTION
from bdstyler.gui.qt_utils import QT_SOURCE_LANGUAGE
from bdstyler.gui.self_test import DISC_DISTRIBUTIONS, REPORT_FORMAT

ROOT = Path(__file__).resolve().parent.parent
ENTRY = ROOT / "src" / "bdstyler" / "__main__.py"
APP_NAME = "BDStyler"
CONTENTS = "_internal"  # dépendances, à côté de l'exécutable (PyInstaller ≥ 6)
LICENCES = "licences"
#: Catalogues de traduction (``<langue>.po``) et leur place dans l'application (comme le paquet).
LOCALE_SOURCE = ROOT / "src" / "bdstyler" / "locale"
LOCALE_TARGET = "bdstyler/locale"
#: Greffon de plate-forme de Qt que l'application doit embarquer, par système.
PLATFORM_PLUGINS = {"win32": "qwindows.dll", "darwin": "libqcocoa.dylib", "linux": "libqxcb.so"}
#: Composants embarqués dont les textes de licence sont recopiés (avec ceux de Python).
LICENSED_COMPONENTS = ("PySide6_Essentials", "shiboken6", *DISC_DISTRIBUTIONS, "pyinstaller")
SELF_TEST_TIMEOUT = 120.0
_LICENCE_NAME = re.compile(r"(licen[cs]e|copying|notice|authors)", re.IGNORECASE)
_GPL_TEXT = re.compile(r"GNU (LESSER |AFFERO )?GENERAL PUBLIC LICENSE")
#: Lancement refusé par Windows : antivirus (225, 226), stratégie logicielle (1260), intégrité du
#: système — Smart App Control, WDAC (ERROR_SYSTEM_INTEGRITY_*, 4550 à 4589).
_REFUSED_BY_WINDOWS = frozenset({225, 226, 1260, *range(4550, 4590)})


class BuildError(RuntimeError):
    """La fabrication ne peut pas continuer ; le message dit pourquoi."""


@dataclass(frozen=True)
class Check:
    name: str
    ok: bool
    detail: str


@dataclass(frozen=True)
class SelfCheck:
    """Lancement de l'auto-test : le rapport, ou pourquoi il manque."""

    report: dict[str, Any] | None
    problem: str | None = None
    refused: bool = False  # Windows a refusé de lancer l'exécutable


# --------------------------------------------------------------------------- #
# Vérifications
# --------------------------------------------------------------------------- #
def pyproject_pins(extra: str) -> dict[str, str]:
    """Versions exactes d'un extra de pyproject.toml : ``{"nom": "version"}``."""
    data = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    pins: dict[str, str] = {}
    for spec in data["project"]["optional-dependencies"][extra]:
        name, separator, version = spec.partition("==")
        if not separator:
            raise BuildError(f"« {spec} » (extra « {extra} ») n'est pas épinglée avec « == ».")
        pins[name.strip()] = version.strip()
    return pins


def required_versions() -> dict[str, str]:
    """PyInstaller (extra « package ») et les bibliothèques du disque (extra « disc »)."""
    return {**pyproject_pins("package"), **pyproject_pins("disc")}


def installed_version(name: str) -> str | None:
    try:
        return metadata.version(name)
    except metadata.PackageNotFoundError:
        return None


def missing_files(name: str) -> list[str]:
    """Fichiers installés d'une distribution qui ont disparu du disque, d'après son RECORD.

    ``Distribution.files`` ne suffit pas : selon la version de Python, il omet les fichiers absents
    (constaté sous Python 3.15 ; la 3.11 les montre encore).
    """
    distribution = metadata.distribution(name)
    record = distribution.read_text("RECORD") or ""
    base = Path(str(distribution.locate_file("")))
    rows = csv.reader(io.StringIO(record))
    return [row[0] for row in rows if row and not (base / row[0]).exists()]


def check_prerequisites(pins: Mapping[str, str]) -> None:
    problems = []
    damaged = False
    for name, wanted in pins.items():
        found = installed_version(name)
        if found != wanted:
            state = "absent" if found is None else f"{found} installé"
            problems.append(f"{name} {wanted} attendu, {state}")
            continue
        lost = missing_files(name)
        if lost:
            damaged = True
            problems.append(
                f"{name} {found} incomplet : {len(lost)} fichier(s) disparu(s) depuis "
                f"l'installation, dont {lost[0]}"
            )
    if problems:
        reinstall = " --force-reinstall" if damaged else ""
        raise BuildError(
            " ; ".join(problems) + ". Installez-les avec leurs empreintes : python -m pip install"
            f"{reinstall} --require-hashes --no-deps -r requirements-disc.txt"
            " -r requirements-package.txt"
        )


def check_target(app_dir: Path) -> None:
    """PyInstaller remplace ``app_dir`` : refuser si ce n'est pas une application déjà fabriquée."""
    if app_dir.is_dir() and any(app_dir.iterdir()) and not (app_dir / CONTENTS).is_dir():
        raise BuildError(
            f"« {app_dir} » existe et ne contient pas d'application fabriquée : PyInstaller "
            "l'effacerait. Choisissez un autre dossier avec --out."
        )


def _writable_then_retry(function: Callable[[str], object], name: str, *_: object) -> None:
    """Sous Windows, un dossier marqué « lecture seule » refuse d'être effacé (accès refusé) :
    l'attribut est retiré, puis l'opération retentée (une autre erreur se propage)."""
    os.chmod(name, stat.S_IWRITE)
    function(name)


def remove_tree(path: Path) -> None:
    """Efface ``path`` s'il existe, même marqué « lecture seule »."""
    if not path.exists():
        return
    if sys.version_info >= (3, 12):
        shutil.rmtree(path, onexc=_writable_then_retry)
    else:  # Python 3.11 : onexc n'existe pas encore
        shutil.rmtree(path, onerror=_writable_then_retry)


def clear_previous_build(*folders: Path) -> None:
    """Efface le travail et l'application d'une fabrication précédente, avant PyInstaller.

    PyInstaller les efface lui-même (``--clean``, ``--noconfirm``), mais échoue sur un dossier
    marqué « lecture seule » — certains profils Windows marquent ainsi tous les dossiers de
    Documents : la deuxième fabrication s'arrêtait sur « Accès refusé ».
    """
    for folder in folders:
        try:
            remove_tree(folder)
        except OSError as exc:
            raise BuildError(
                f"impossible d'effacer « {folder} » (application encore ouverte ?) : {exc}"
            ) from exc


# --------------------------------------------------------------------------- #
# Icône, ressource de version, PyInstaller
# --------------------------------------------------------------------------- #
def executable_name(system: str = sys.platform) -> str:
    return f"{APP_NAME}.exe" if system == "win32" else APP_NAME


def version_numbers(version: str) -> tuple[int, int, int, int]:
    """« 0.1.0.dev0 » → (0, 1, 0, 0) : les quatre nombres d'une ressource de version Windows."""
    match = re.match(r"(\d+)(?:\.(\d+))?(?:\.(\d+))?(?:\.(\d+))?", version)
    if match is None:
        raise BuildError(f"Version illisible : « {version} ».")
    major, minor, micro, build = (int(part or 0) for part in match.groups())
    if max(major, minor, micro, build) > 0xFFFF:
        raise BuildError(f"Version « {version} » : chaque nombre doit rester sous 65 536.")
    return major, minor, micro, build


def version_resource(version: str) -> str:
    """Ressource de version de l'exécutable Windows, au format ``--version-file`` de PyInstaller."""
    numbers = version_numbers(version)
    flags = 0x2 if re.search(r"[A-Za-z]", version) else 0x0  # VS_FF_PRERELEASE : dev, a, b, rc
    strings = {
        "CompanyName": APP_NAME,
        "FileDescription": f"{APP_NAME} — authoring Blu-ray",
        "FileVersion": version,
        "InternalName": APP_NAME,
        "OriginalFilename": executable_name("win32"),
        "ProductName": APP_NAME,
        "ProductVersion": version,
    }
    table = "".join(
        f"\n        StringStruct({key!r}, {value!r})," for key, value in strings.items()
    )
    return (
        "# Ressource de version de BDStyler.exe, écrite par tools/build_app.py (UTF-8).\n"
        "VSVersionInfo(\n"
        f"  ffi=FixedFileInfo(filevers={numbers}, prodvers={numbers}, mask=0x3F,\n"
        f"    flags={flags:#x}, OS=0x40004, fileType=0x1, subtype=0x0, date=(0, 0)),\n"
        "  kids=[\n"
        f"    StringFileInfo([StringTable('040C04B0', [{table}\n    ])]),\n"
        "    VarFileInfo([VarStruct('Translation', [0x040C, 1200])]),\n"  # français, UTF-16
        "  ],\n"
        ")\n"
    )


def write_resources(work: Path, *, system: str = sys.platform) -> tuple[Path | None, Path | None]:
    """Icône ``.ico`` et ressource de version de l'exécutable (Windows seulement)."""
    if system != "win32":
        return None, None
    from PySide6.QtGui import QGuiApplication

    from bdstyler.gui.icon import ico_bytes

    app = QGuiApplication.instance() or QGuiApplication([APP_NAME, "-platform", "offscreen"])
    assert app is not None
    icon = work / f"{APP_NAME}.ico"
    icon.write_bytes(ico_bytes())
    version_file = work / "version.txt"
    version_file.write_text(version_resource(__version__), encoding="utf-8")
    return icon, version_file


def pyinstaller_arguments(
    *, dist: Path, work: Path, icon: Path | None = None, version_file: Path | None = None
) -> list[str]:
    """Arguments de PyInstaller : application fenêtrée en dossier, avec les bibliothèques du disque.

    bdmvkit et udfkit ne sont importées qu'au moment de compiler : PyInstaller ne les verrait pas
    seul. Leurs métadonnées suivent (versions, licences).
    """
    arguments = [
        "--noconfirm",
        "--clean",
        "--log-level", "WARN",
        "--name", APP_NAME,
        "--onedir",
        "--windowed",
        "--contents-directory", CONTENTS,
        "--distpath", str(dist),
        "--workpath", str(work),
        "--specpath", str(work),
        "--paths", str(ROOT / "src"),
    ]  # fmt: skip
    for distribution in DISC_DISTRIBUTIONS:
        arguments += ["--collect-submodules", distribution, "--copy-metadata", distribution]
    for catalog in catalogs():  # des données : PyInstaller ne les voit pas seul
        arguments += ["--add-data", f"{catalog}:{LOCALE_TARGET}"]
    if icon is not None:
        arguments += ["--icon", str(icon)]
    if version_file is not None:
        arguments += ["--version-file", str(version_file)]
    return [*arguments, str(ENTRY)]


def catalogs(locale: Path = LOCALE_SOURCE) -> list[Path]:
    """Catalogues des langues de l'interface ; le français, langue du code, n'en a pas besoin."""
    return sorted(locale.glob("*.po"))


def interface_languages(locale: Path = LOCALE_SOURCE) -> tuple[str, ...]:
    """Langues de l'interface : celles de l'application fabriquée, français compris."""
    return i18n.available_languages(locale)


def run_pyinstaller(arguments: Sequence[str], log: Path, *, timeout: float = 3600) -> list[str]:
    """Lance PyInstaller ; rend ses avertissements (journal complet dans ``log``)."""
    command = [sys.executable, "-m", "PyInstaller", *arguments]
    try:
        done = subprocess.run(
            command, capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=timeout, check=False, cwd=ROOT,
        )  # fmt: skip
    except subprocess.TimeoutExpired as exc:
        raise BuildError(f"PyInstaller n'a pas fini en {timeout:.0f} s.") from exc
    output = done.stdout + done.stderr
    log.write_text(output, encoding="utf-8")
    if done.returncode != 0:
        raise BuildError(
            f"PyInstaller a échoué (code {done.returncode}), journal : {log}\n"
            + output.strip()[-1500:]
        )
    return [line.strip() for line in output.splitlines() if "WARNING" in line or "ERROR" in line]


# --------------------------------------------------------------------------- #
# Licences
# --------------------------------------------------------------------------- #
def licence_files(distribution: metadata.Distribution) -> list[Path]:
    """Textes de licence d'une distribution installée : dossier ``licenses/`` de ses métadonnées
    (PEP 639), ou fichiers LICENSE, COPYING, NOTICE… à leur racine."""
    found = []
    for entry in distribution.files or []:
        parts = entry.parts
        if not parts[0].endswith(".dist-info"):
            continue
        if "licenses" in parts[1:-1] or (len(parts) == 2 and _LICENCE_NAME.match(parts[-1])):
            found.append(Path(str(distribution.locate_file(entry))))
    return sorted(found)


def declared_licence(distribution: metadata.Distribution) -> str:
    fields = distribution.metadata
    expression = fields.get("License-Expression")
    if expression:
        return str(expression)
    lines = str(fields.get("License") or "").strip().splitlines()
    return lines[0] if lines else "non déclarée"


def python_licence() -> Path | None:
    base = Path(sys.base_prefix)
    candidates = (
        base / "LICENSE.txt",  # Windows (python.org)
        base / "lib" / f"python{sys.version_info.major}.{sys.version_info.minor}" / "LICENSE.txt",
    )
    return next((path for path in candidates if path.is_file()), None)


def missing_licence_text(component: str, declared: str, files: Sequence[Path]) -> str | None:
    """Une note si la licence déclarée n'a pas son texte parmi les fichiers livrés."""
    if not files:
        return f"{component} : le paquet ne livre aucun fichier de licence."
    if "GPL" not in declared:
        return None
    for path in files:
        if _GPL_TEXT.search(path.read_text(encoding="utf-8", errors="replace")):
            return None
    return (
        f"{component} : licence déclarée « {declared} », mais le paquet ne livre aucun texte de "
        "la GPL ou de la LGPL — joindre celui de la licence retenue."
    )


def collect_licences(
    app_dir: Path, *, made: datetime, components: Sequence[str] = LICENSED_COMPONENTS
) -> list[str]:
    """Recopie les textes de licence dans ``licences/`` et écrit l'inventaire ; rend les manques."""
    folder = app_dir / LICENCES
    rows: list[tuple[str, str, str, list[str]]] = []
    notes: list[str] = []

    def copy(component: str, files: Sequence[Path]) -> list[str]:
        (folder / component).mkdir(parents=True, exist_ok=True)
        for path in files:
            shutil.copy2(path, folder / component / path.name)
        return [f"{component}/{path.name}" for path in files]

    python_text = python_licence()
    if python_text is None:
        notes.append(f"Python : LICENSE.txt introuvable dans {sys.base_prefix}.")
    python_files = copy("Python", [] if python_text is None else [python_text])
    rows.append(("Python", platform.python_version(), "PSF-2.0", python_files))
    for component in components:
        try:
            distribution = metadata.distribution(component)
        except metadata.PackageNotFoundError:
            notes.append(f"{component} : non installé, licence non recopiée.")
            continue
        files = licence_files(distribution)
        declared = declared_licence(distribution)
        rows.append((component, distribution.version, declared, copy(component, files)))
        note = missing_licence_text(component, declared, files)
        if note is not None:
            notes.append(note)

    lines = [
        f"Licences des composants embarqués dans {APP_NAME} {__version__}",
        f"Fabriqué le {made:%d/%m/%Y à %H:%M} avec PyInstaller {installed_version('pyinstaller')}, "
        f"Python {platform.python_version()}, {platform.system()} {platform.machine()}.",
        "",
        f"{APP_NAME} : licence pas encore choisie (préversion de développement, ne pas diffuser).",
        "ffmpeg n'est pas embarqué : l'utilisateur l'installe lui-même.",
        "",
        f"{'Composant':<20}{'Version':<12}Licence déclarée",
    ]
    for component, version, declared, copied in rows:
        lines.append(f"{component:<20}{version:<12}{declared}")
        lines += [f"    {name}" for name in copied] or ["    (aucun fichier)"]
    lines += ["", "À régler avant toute diffusion :", f"- la licence de {APP_NAME} ;"]
    lines += [f"- {note}" for note in notes]
    (folder / "LISEZMOI.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return notes


# --------------------------------------------------------------------------- #
# Contrôles
# --------------------------------------------------------------------------- #
def _dist_info(name: str, version: str) -> str:
    return f"{re.sub(r'[-_.]+', '_', name).lower()}-{version}.dist-info"


def check_bundle(
    app_dir: Path,
    pins: Mapping[str, str],
    *,
    system: str = sys.platform,
    languages: Sequence[str] | None = None,
) -> list[Check]:
    """Les fichiers que l'application doit contenir ; ``languages`` : celles de l'interface
    (par défaut, celles des sources)."""
    internal = app_dir / CONTENTS
    exe = app_dir / executable_name(system)
    checks = [Check("exécutable", exe.is_file(), exe.name)]
    plugin = PLATFORM_PLUGINS.get(system)
    if plugin is not None:
        found = next(internal.rglob(plugin), None) if internal.is_dir() else None
        checks.append(Check("greffon de plate-forme Qt", found is not None, plugin))
    for language in languages if languages is not None else interface_languages():
        if language != i18n.SOURCE_LANGUAGE:  # le français est dans le code
            catalog = internal / LOCALE_TARGET / f"{language}.po"
            name = f"catalogue de BDStyler ({language})"
            checks.append(Check(name, catalog.is_file(), f"{LOCALE_TARGET}/{language}.po"))
        if language != QT_SOURCE_LANGUAGE:  # boutons standard, dialogues de Qt
            qm = f"qtbase_{language}.qm"
            found = next(internal.rglob(qm), None) if internal.is_dir() else None
            checks.append(Check(f"traductions de Qt ({language})", found is not None, qm))
    present = {path.name.lower(): path for path in internal.glob("*.dist-info")}
    for name in DISC_DISTRIBUTIONS:
        wanted = _dist_info(name, pins[name])
        folder = present.get(wanted.lower())
        found = folder is not None and (folder / "METADATA").is_file()  # lu pour la version
        checks.append(Check(f"métadonnées de {name}", found, wanted))
    inventory = app_dir / LICENCES / "LISEZMOI.txt"
    checks.append(Check("inventaire des licences", inventory.is_file(), f"{LICENCES}/LISEZMOI.txt"))
    return checks


def self_test_environment(system: str = sys.platform) -> dict[str, str]:
    """Environnement de l'auto-test : celui de l'utilisateur ; sous Windows, la vraie plate-forme
    Qt (« windows ») même si QT_QPA_PLATFORM est posée."""
    environment = dict(os.environ)
    if system == "win32":
        environment.pop("QT_QPA_PLATFORM", None)
    return environment


def run_self_check(
    command: Sequence[str],
    report: Path,
    *,
    timeout: float = SELF_TEST_TIMEOUT,
    env: Mapping[str, str] | None = None,
) -> SelfCheck:
    """Lance ``command --self-test report`` et lit le rapport."""
    report.unlink(missing_ok=True)
    try:
        done = subprocess.run(
            [*command, SELF_TEST_OPTION, str(report)], capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=timeout, check=False,
            stdin=subprocess.DEVNULL, env=None if env is None else dict(env),
        )  # fmt: skip
    except subprocess.TimeoutExpired:
        return SelfCheck(
            None,
            f"pas de réponse en {timeout:.0f} s — une boîte d'erreur attend peut-être : lancez "
            f"l'application à la main pour la voir",
        )
    except OSError as exc:
        refused = getattr(exc, "winerror", None) in _REFUSED_BY_WINDOWS
        return SelfCheck(None, f"lancement impossible : {exc}", refused=refused)
    if not report.is_file():
        error = (done.stderr or done.stdout).strip()[-600:]
        return SelfCheck(None, f"aucun rapport (code {done.returncode}) {error}".strip())
    try:
        data = json.loads(report.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return SelfCheck(None, f"rapport illisible : {exc}")
    return SelfCheck(data)


def assess_report(
    report: Mapping[str, Any],
    pins: Mapping[str, str],
    *,
    system: str = sys.platform,
    languages: Sequence[str] | None = None,
) -> list[Check]:
    """Contrôles du rapport d'auto-test de l'application fabriquée ; ``languages`` : celles que
    l'interface doit proposer (par défaut, celles des sources)."""
    if report.get("format") != REPORT_FORMAT:
        return [Check("auto-test", False, f"rapport inattendu (format {report.get('format')!r})")]
    checks = [
        Check(f"auto-test : {item['name']}", bool(item["ok"]), str(item["detail"]))
        for item in report.get("checks", [])
    ]
    checks.append(
        Check(
            "auto-test : application autonome",
            report.get("frozen") is True,
            f"Python {report.get('python')}, {report.get('machine')}",
        )
    )
    libraries = report.get("libraries") or {}
    wrong = [
        f"{name} {libraries.get(name)} au lieu de {pins[name]}"
        for name in DISC_DISTRIBUTIONS
        if libraries.get(name) != pins[name]
    ]
    embedded = ", ".join(f"{name} {version}" for name, version in libraries.items())
    checks.append(Check("auto-test : versions embarquées", not wrong, "; ".join(wrong) or embedded))
    expected = list(languages if languages is not None else interface_languages())
    offered = report.get("languages")
    shown = ", ".join(map(str, offered)) if isinstance(offered, list) else repr(offered)
    detail = shown if offered == expected else f"{shown} au lieu de {', '.join(expected)}"
    checks.append(Check("auto-test : langues de l'interface", offered == expected, detail))
    if system == "win32":
        name = report.get("platform")
        checks.append(Check("auto-test : plate-forme Qt native", name == "windows", f"« {name} »"))
    return checks


def folder_size(folder: Path) -> int:
    return sum(path.stat().st_size for path in folder.rglob("*") if path.is_file())


# --------------------------------------------------------------------------- #
# Programme
# --------------------------------------------------------------------------- #
def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--out", type=Path, default=ROOT / "dist", help="dossier de l'application")
    parser.add_argument("--work", type=Path, default=ROOT / "build", help="dossier de travail")
    parser.add_argument("--no-self-test", action="store_true", help="ne pas lancer l'application")
    parser.add_argument("--timeout", type=float, default=SELF_TEST_TIMEOUT, help="auto-test (s)")
    args = parser.parse_args(argv)
    out: Path = args.out.resolve()
    work: Path = args.work.resolve()
    app_dir = out / APP_NAME
    started, made = time.monotonic(), datetime.now()
    try:
        print("1/5 Vérifications", flush=True)
        pins = required_versions()
        check_prerequisites(pins)
        check_target(app_dir)
        print(
            "  "
            + ", ".join(f"{name} {version}" for name, version in pins.items())
            + f" ; Python {platform.python_version()}, {platform.system()} {platform.machine()}",
            flush=True,
        )
        print("2/5 Icône et ressource de version", flush=True)
        clear_previous_build(work / APP_NAME, app_dir)  # app_dir : vérifié par check_target
        work.mkdir(parents=True, exist_ok=True)
        icon, version_file = write_resources(work)
        print("3/5 PyInstaller (quelques minutes)", flush=True)
        arguments = pyinstaller_arguments(dist=out, work=work, icon=icon, version_file=version_file)
        warnings = run_pyinstaller(arguments, work / "pyinstaller.log")
        for line in warnings[:15]:
            print(f"  ⚠ {line}")
        if len(warnings) > 15:
            print(f"  … {len(warnings) - 15} autre(s) : {work / 'pyinstaller.log'}")
        print("4/5 Licences", flush=True)
        for note in collect_licences(app_dir, made=made):
            print(f"  ⚠ {note}")
    except BuildError as exc:
        print(f"ÉCHEC : {exc}", file=sys.stderr)
        return 2

    print("5/5 Contrôles", flush=True)
    checks = check_bundle(app_dir, pins)
    unverified: str | None = "auto-test non lancé (--no-self-test)" if args.no_self_test else None
    information: list[str] = []
    if not args.no_self_test:
        result = run_self_check(
            [str(app_dir / executable_name())],
            work / "self-test.json",
            timeout=args.timeout,
            env=self_test_environment(),
        )
        if result.report is not None:
            checks += assess_report(result.report, pins)
            information = [str(line) for line in result.report.get("information", [])]
        else:
            unverified = f"auto-test impossible — {result.problem}"
            if result.refused:
                unverified += (
                    ". Windows refuse cet exécutable non signé (Smart App Control, stratégie de "
                    "contrôle des applications ou antivirus). Ne désactivez pas Smart App Control "
                    "pour ce test : il ne se réactive qu'en réinstallant Windows. Vérifiez "
                    "l'application sur une autre machine de même architecture, ou signez-la."
                )
    for check in checks:
        print(f"  {'✓' if check.ok else '✗'} {check.name} — {check.detail}", flush=True)
    for line in information:
        print(f"  ℹ {line}")

    elapsed = time.monotonic() - started
    size = folder_size(app_dir) / 1e6 if app_dir.is_dir() else 0.0
    print(f"\nApplication : {app_dir} ({size:.0f} Mo, fabriquée en {elapsed:.0f} s)")
    print(f"Elle ne démarre que sous {platform.system()} {platform.machine()}.")
    failed = [check for check in checks if not check.ok]
    if failed:
        print(f"RÉSULTAT : {len(failed)} contrôle(s) en échec")
        return 1
    if unverified is not None:
        print(f"RÉSULTAT : fabriquée, mais non vérifiée : {unverified}")
        return 3
    print("RÉSULTAT : fabriquée et vérifiée")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
