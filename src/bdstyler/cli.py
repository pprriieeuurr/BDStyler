"""Command line: BDStyler without its window.

    bdstyler-cli validate PROJECT [--iso] [--json]
    bdstyler-cli inspect DISC [--project PROJECT]

* ``validate`` says whether a project can be compiled, with the checks of the "Compile disc"
  dialog (:func:`~bdstyler.core.pipeline.assess`): what blocks, what will be degraded, the disc
  it needs. ``--iso``: the ISO image is wanted too, so what it lacks blocks as well.
* ``inspect`` reads a finished disc back with the independent judges
  (:mod:`bdstyler.diagnostics`) and writes what they find as JSON: the navigation and the
  streams of a disc folder — compared with what a project asks, if ``--project`` names one —,
  or the UDF structures of an ISO image.

Like the interface, the commands use the ffmpeg folder and the language of the Preferences
(otherwise the system's language); the JSON keys never change. Their output is UTF-8.

Return codes: 0 success; 1 the project cannot be compiled, or the disc has problems; 2 invalid
command line, unreadable project, nothing to inspect.
"""

from __future__ import annotations

import argparse
import dataclasses
import io
import json
import sys
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any, TextIO

from bdstyler import __version__, i18n
from bdstyler.bdmv import PlanError, compile_project
from bdstyler.core.pipeline import assess, default_iso_backend, default_writer, size_outlook
from bdstyler.core.project_io import ProjectFormatError, load_project
from bdstyler.core.settings import SettingsStore
from bdstyler.diagnostics import bdparse, semantics, udfcheck
from bdstyler.diagnostics.expectations import expectations_from_plan
from bdstyler.i18n import join_list, tr, trn
from bdstyler.models import Project

__all__ = ["PROBLEMS", "PROGRAM", "SUCCESS", "UNUSABLE", "main"]

PROGRAM = "bdstyler-cli"
#: Return codes.
SUCCESS, PROBLEMS, UNUSABLE = 0, 1, 2

Command = Callable[[argparse.Namespace], int]


class _Unusable(Exception):
    """The command cannot do its work; the message says why (return code 2)."""


def main(argv: Sequence[str] | None = None, *, settings: SettingsStore | None = None) -> int:
    """Runs the command of ``argv`` (``sys.argv[1:]`` by default); returns its return code.

    ``settings``: the Preferences to use (by default, those of the user).
    """
    store = SettingsStore.default() if settings is None else settings
    store.apply()  # ffmpeg folder
    i18n.install(i18n.choose_language(store.settings.language, _system_languages()))
    for stream in (sys.stdout, sys.stderr):
        _write_utf8(stream)
    parser = _parser()  # after the language: its texts are translated when it is built
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:  # --help, --version, or an invalid command line (already said)
        return exc.code if isinstance(exc.code, int) else UNUSABLE
    command: Command = args.command
    try:
        return command(args)
    except _Unusable as exc:
        print(f"{PROGRAM}: {exc}", file=sys.stderr)
        return UNUSABLE


def _system_languages() -> list[str]:
    """The languages of the system, in order of preference, as the interface reads them."""
    from PySide6.QtCore import QLocale  # QtCore only: no display needed

    return list(QLocale.system().uiLanguages())


def _write_utf8(stream: TextIO) -> None:
    """Writes UTF-8 whatever the system code page (titles in any script, JSON), as Python 3.15
    does by default.
    """
    if isinstance(stream, io.TextIOWrapper) and stream.encoding.lower() not in ("utf-8", "utf8"):
        stream.reconfigure(encoding="utf-8", errors="replace")


def _parser() -> argparse.ArgumentParser:
    """The commands and their arguments. argparse's own sections and help options are replaced
    by translated ones; its error messages stay in English.
    """
    parser = argparse.ArgumentParser(
        prog=PROGRAM, description=tr("BDStyler en ligne de commande, sans fenêtre."), add_help=False
    )
    commands = parser.add_subparsers(title=tr("commandes"), metavar=tr("COMMANDE"), required=True)
    options = parser.add_argument_group(tr("options"))
    options.add_argument("-h", "--help", action="help", help=tr("affiche cette aide et s'arrête"))
    options.add_argument(
        "--version",
        action="version",
        version=f"BDStyler {__version__}",
        help=tr("affiche la version de BDStyler et s'arrête"),
    )

    validate = commands.add_parser(
        "validate",
        add_help=False,
        help=tr("dit si un projet peut être compilé"),
        description=tr(
            "Vérifie un projet comme la boîte « Compiler le disque » : ce qui bloque, ce qui "
            "sera dégradé, le disque qu'il lui faut. Code de sortie : 0 si le projet peut être "
            "compilé, 1 sinon, 2 s'il est illisible."
        ),
    )
    arguments = validate.add_argument_group(tr("arguments"))
    arguments.add_argument(
        "project", type=Path, metavar=tr("PROJET"), help=tr("fichier de projet (.bdstyler)")
    )
    options = validate.add_argument_group(tr("options"))
    options.add_argument(
        "--iso", action="store_true", help=tr("l'image ISO est voulue : ce qui lui manque bloque")
    )
    options.add_argument("--json", action="store_true", help=tr("écrit le résultat en JSON"))
    options.add_argument("-h", "--help", action="help", help=tr("affiche cette aide et s'arrête"))
    validate.set_defaults(command=_validate)

    inspect = commands.add_parser(
        "inspect",
        add_help=False,
        help=tr("relit un disque terminé avec les juges indépendants"),
        description=tr(
            "Relit un disque terminé avec les juges indépendants de BDStyler et écrit ce qu'ils "
            "trouvent en JSON : la navigation et les flux d'un dossier de disque, comparés à ce "
            "que demande un projet avec --project, ou les structures UDF d'une image ISO. Code "
            "de sortie : 0 sans problème, 1 si un problème est trouvé, 2 si rien n'est lisible."
        ),
    )
    arguments = inspect.add_argument_group(tr("arguments"))
    arguments.add_argument(
        "disc",
        type=Path,
        metavar=tr("DISQUE"),
        help=tr("dossier du disque (celui qui contient BDMV) ou image ISO"),
    )
    options = inspect.add_argument_group(tr("options"))
    options.add_argument(
        "--project",
        type=Path,
        metavar=tr("PROJET"),
        help=tr("compare le dossier du disque à ce que demande ce projet"),
    )
    options.add_argument("-h", "--help", action="help", help=tr("affiche cette aide et s'arrête"))
    inspect.set_defaults(command=_inspect)
    return parser


# --------------------------------------------------------------------------- #
# validate
# --------------------------------------------------------------------------- #
def _validate(args: argparse.Namespace) -> int:
    path: Path = args.project
    wants_iso: bool = args.iso
    assessment = assess(_load(path), writer=default_writer(), iso_backend=default_iso_backend())
    ready = assessment.ready(iso=wants_iso)
    size = None if assessment.size_bound is None else size_outlook(assessment.size_bound)[1]
    if args.json:
        _print_json(
            {
                "project": str(path),
                "ready": ready,
                "errors": list(assessment.errors),
                "iso_errors": list(assessment.iso_errors),
                "warnings": list(assessment.warnings),
                "size_bound": assessment.size_bound,
                "size": size,
            }
        )
        return SUCCESS if ready else PROBLEMS
    errors = [*assessment.errors, *(assessment.iso_errors if wants_iso else ())]
    for error in errors:
        print(tr("Erreur : {error}").format(error=error))
    if not wants_iso:
        for problem in assessment.iso_errors:
            print(tr("Image ISO impossible : {problem}").format(problem=problem))
    for warning in assessment.warnings:
        print(tr("Avertissement : {warning}").format(warning=warning))
    if size is not None:
        print(size)
    if ready:
        print(tr("Le projet peut être compilé."))
        return SUCCESS
    count = len(errors)
    print(
        trn(
            "Le projet ne peut pas être compilé : {count} erreur.",
            "Le projet ne peut pas être compilé : {count} erreurs.",
            count,
        ).format(count=count)
    )
    return PROBLEMS


def _load(path: Path) -> Project:
    try:
        return load_project(path)
    except (OSError, ProjectFormatError) as exc:
        raise _Unusable(
            tr("impossible d'ouvrir « {path} » : {error}").format(path=path, error=exc)
        ) from exc


# --------------------------------------------------------------------------- #
# inspect
# --------------------------------------------------------------------------- #
def _inspect(args: argparse.Namespace) -> int:
    path: Path = args.disc
    project: Path | None = args.project
    if path.is_file():
        if project is not None:
            raise _Unusable(
                tr(
                    "--project demande un dossier de disque : d'une image ISO, seules les "
                    "structures UDF sont lues."
                )
            )
        result = _inspect_image(path)
    elif path.is_dir():
        result = _inspect_folder(_disc_root(path), project)
    else:
        raise _Unusable(tr("« {path} » est introuvable.").format(path=path))
    _print_json(result)
    return PROBLEMS if result["problems"] else SUCCESS


def _inspect_image(path: Path) -> dict[str, Any]:
    report = udfcheck.check_image(path)
    integrity: dict[str, str] | None = None
    if report.integrity is not None:
        minimum_read, minimum_write, maximum_write = report.integrity
        integrity = {
            "minimum_read": udfcheck.revision_text(minimum_read),
            "minimum_write": udfcheck.revision_text(minimum_write),
            "maximum_write": udfcheck.revision_text(maximum_write),
        }
    udf = {
        "revision": None if report.revision is None else udfcheck.revision_text(report.revision),
        "metadata_partition": report.metadata_partition,
        "integrity": integrity,
        "partitions": [dataclasses.asdict(partition) for partition in report.partitions],
        "lines": list(report.lines),
    }
    return {"path": str(path), "kind": "image", "udf": udf, "problems": list(report.problems)}


def _disc_root(path: Path) -> Path:
    """The folder that holds ``BDMV/``: ``path`` itself, or its parent if ``path`` is ``BDMV``."""
    candidates = (path, path.parent) if path.name.upper() == "BDMV" else (path,)
    for root in candidates:
        if (root / "BDMV" / "index.bdmv").is_file():
            return root
    raise _Unusable(
        tr("« {path} » n'est pas le dossier d'un disque : BDMV/index.bdmv est introuvable.").format(
            path=path
        )
    )


def _inspect_folder(root: Path, project: Path | None) -> dict[str, Any]:
    expected = None if project is None else _expected(project)  # before the long reading
    result: dict[str, Any] = {"path": str(root), "kind": "folder", "disc": None, "problems": []}
    try:
        disc = bdparse.read_disc(root)
    except (bdparse.ParseError, OSError) as exc:
        result["problems"] = [str(exc)]
        return result
    result["disc"] = disc
    if expected is not None:
        checks = semantics.check_disc(expected, disc)
        result["checks"] = [dataclasses.asdict(check) for check in checks]
        result["problems"] = semantics.failures(checks)
    return result


def _expected(path: Path) -> semantics.ExpectedDisc:
    """What the project of ``path`` asks of its disc."""
    try:
        plan = compile_project(_load(path))
    except PlanError as exc:
        raise _Unusable(
            tr("« {path} » ne donne pas de disque : {problems}").format(
                path=path, problems=join_list(issue.message for issue in exc.issues)
            )
        ) from exc
    return expectations_from_plan(plan)


# --------------------------------------------------------------------------- #
# Output
# --------------------------------------------------------------------------- #
def _print_json(value: object) -> None:
    print(json.dumps(value, ensure_ascii=False, indent=2, default=_plain))


def _plain(value: object) -> object:
    """What ``json`` cannot write by itself: bytes in hexadecimal, dataclasses as objects."""
    if isinstance(value, (bytes, bytearray)):
        return value.hex()
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return dataclasses.asdict(value)
    raise TypeError(f"{type(value).__name__} cannot be written as JSON")


if __name__ == "__main__":
    raise SystemExit(main())
