"""Command line: BDStyler without its window.

    bdstyler-cli validate PROJECT [--iso] [--json]
    bdstyler-cli compile PROJECT --out FOLDER [--iso IMAGE] [--draft]
    bdstyler-cli inspect DISC [--project PROJECT]
    bdstyler-cli burn IMAGE

* ``validate`` says whether a project can be compiled, with the checks of the "Compile disc"
  dialog (:func:`~bdstyler.core.pipeline.assess`): what blocks, what will be degraded, the disc
  it needs. ``--iso``: the ISO image is wanted too, so what it lacks blocks as well.
* ``compile`` writes the disc folder of a project, and its ISO image with ``--iso``, through
  the chain of the dialog (:mod:`bdstyler.core.pipeline`); Qt draws the menus and the subtitles
  without a window (:func:`_start_qt`). The progress goes to the error output, a line at each
  step and every 5 %. Ctrl+C asks the compilation to stop: it removes what it wrote, as in the
  dialog; a second Ctrl+C interrupts it at once, its cleanup included.
* ``inspect`` diagnoses a finished disc as "Diagnose a disc" does
  (:mod:`bdstyler.core.diagnosis`) and writes what it finds as JSON: a disc folder read back by
  the independent judges (:mod:`bdstyler.diagnostics`), its files checked with one another or,
  if ``--project`` names one, against what the project asks; the UDF structures of an ISO
  image; for both, what libbluray makes of them if ffprobe embeds it. The progress goes to the
  error output, as for ``compile``; Ctrl+C stops the reading.
* ``burn`` hands an ISO image to the burning tool of the system
  (:mod:`bdstyler.encoders.burner`), as "Burn the disc" does, and returns at once: the burn is
  started and followed in the window of that tool.

Like the interface, the commands use the ffmpeg folder and the language of the Preferences
(otherwise the system's language); the JSON keys never change. Their output is UTF-8.

Return codes: 0 success; 1 the project cannot be compiled, its compilation failed, the disc has
problems, or no burning tool could be opened; 2 invalid command line, unreadable project,
nothing to inspect or to burn; 130 interrupted (Ctrl+C).
"""

from __future__ import annotations

import argparse
import contextlib
import dataclasses
import io
import json
import os
import signal
import sys
import threading
from collections.abc import Callable, Iterator, Sequence
from pathlib import Path
from types import FrameType
from typing import Any, TextIO

from bdstyler import __version__, i18n
from bdstyler.bdmv import PlanError
from bdstyler.core import diagnosis
from bdstyler.core.pipeline import (
    CompileSettings,
    Outcome,
    PipelineError,
    ReadablePicture,
    assess,
    check_space,
    default_iso_backend,
    default_writer,
    execute,
    prepare,
    size_outlook,
    video_outlook,
)
from bdstyler.core.project_io import ProjectFormatError, load_project
from bdstyler.core.settings import SettingsStore
from bdstyler.diagnostics import semantics, udfcheck
from bdstyler.encoders.burner import (
    BurnError,
    find_burn_tool,
    handed_over,
    missing_tool_hint,
    start_burn,
)
from bdstyler.i18n import join_list, tr, trn
from bdstyler.models import Project
from bdstyler.tasks import OperationCancelled, TaskContext

__all__ = ["INTERRUPTED", "PROBLEMS", "PROGRAM", "SUCCESS", "UNUSABLE", "main"]

PROGRAM = "bdstyler-cli"
#: Return codes (130: interrupted by Ctrl+C, as a shell says it).
SUCCESS, PROBLEMS, UNUSABLE, INTERRUPTED = 0, 1, 2, 130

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
    except KeyboardInterrupt:  # Ctrl+C, outside a compilation
        return INTERRUPTED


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

    compile_disc = commands.add_parser(
        "compile",
        add_help=False,
        help=tr("compile le disque d'un projet"),
        description=tr(
            "Compile le disque d'un projet comme la boîte « Compiler le disque » : son "
            "dossier, et son image ISO avec --iso. Les menus et les sous-titres sont dessinés "
            "sans fenêtre. Ctrl+C arrête la compilation, qui efface ce qu'elle a écrit. Code de "
            "sortie : 0 si le disque est compilé, 1 si la compilation est impossible ou échoue, "
            "2 si le projet est illisible, 130 si elle est interrompue."
        ),
    )
    arguments = compile_disc.add_argument_group(tr("arguments"))
    arguments.add_argument(
        "project", type=Path, metavar=tr("PROJET"), help=tr("fichier de projet (.bdstyler)")
    )
    options = compile_disc.add_argument_group(tr("options"))
    options.add_argument(
        "--out",
        type=Path,
        required=True,
        metavar=tr("DOSSIER"),
        help=tr("dossier du disque à écrire, vide ou absent (obligatoire)"),
    )
    options.add_argument(
        "--iso", type=Path, metavar=tr("IMAGE"), help=tr("écrit aussi l'image ISO du disque")
    )
    options.add_argument(
        "--draft",
        action="store_true",
        help=tr("encodage rapide, NON conforme : pour un essai, pas pour graver"),
    )
    options.add_argument("-h", "--help", action="help", help=tr("affiche cette aide et s'arrête"))
    compile_disc.set_defaults(command=_compile)

    inspect = commands.add_parser(
        "inspect",
        add_help=False,
        help=tr("relit un disque terminé avec les juges indépendants"),
        description=tr(
            "Diagnostique un disque terminé comme « Diagnostiquer un disque » et écrit ce qui "
            "est trouvé en JSON : un dossier de disque relu par les juges indépendants de "
            "BDStyler, ses fichiers contrôlés entre eux ou, avec --project, comparés à ce que "
            "demande le projet ; les structures UDF d'une image ISO ; pour les deux, ce qu'en "
            "fait libbluray si ffprobe l'embarque. Ctrl+C arrête la lecture. Code de sortie : 0 "
            "sans problème, 1 si un problème est trouvé, 2 si rien n'est lisible, 130 si la "
            "lecture est interrompue."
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

    burn = commands.add_parser(
        "burn",
        add_help=False,
        help=tr("grave une image ISO avec l'outil de gravure du système"),
        description=tr(
            "Ouvre l'outil de gravure du système sur une image ISO, comme « Graver le disque », "
            "et rend la main aussitôt : la gravure se lance et se suit dans la fenêtre de cet "
            "outil. Windows : le graveur d'image disque de Windows. Linux : Brasero, K3b ou "
            "Xfburn. macOS : hdiutil dans une fenêtre du Terminal, qui grave dès qu'un disque "
            "est dans le graveur. Code de sortie : 0 si l'outil est ouvert, 1 s'il n'y en a "
            "aucun ou s'il ne se lance pas, 2 si l'image est introuvable."
        ),
    )
    arguments = burn.add_argument_group(tr("arguments"))
    arguments.add_argument(
        "image", type=Path, metavar=tr("IMAGE"), help=tr("image ISO du disque à graver")
    )
    options = burn.add_argument_group(tr("options"))
    options.add_argument("-h", "--help", action="help", help=tr("affiche cette aide et s'arrête"))
    burn.set_defaults(command=_burn)
    return parser


# --------------------------------------------------------------------------- #
# validate
# --------------------------------------------------------------------------- #
def _validate(args: argparse.Namespace) -> int:
    path: Path = args.project
    wants_iso: bool = args.iso
    assessment = assess(
        _load(path),
        writer=default_writer(),
        iso_backend=default_iso_backend(),
        readable=_qt_reading(),
    )
    ready = assessment.ready(iso=wants_iso)
    plan, bound, rates = assessment.plan, assessment.size_bound, assessment.video_rates
    warnings = assessment.all_warnings(draft=False)
    size = None if plan is None or bound is None else size_outlook(bound, plan)[1]
    video = None if plan is None else video_outlook(plan, rates)
    if args.json:
        _print_json(
            {
                "project": str(path),
                "ready": ready,
                "errors": list(assessment.errors),
                "iso_errors": list(assessment.iso_errors),
                "warnings": list(warnings),
                "size_bound": bound,
                "size": size,
                "video": video,
                "video_rates": None if rates is None else list(rates),
            }
        )
        return SUCCESS if ready else PROBLEMS
    errors = [*assessment.errors, *(assessment.iso_errors if wants_iso else ())]
    for error in errors:
        print(tr("Erreur : {error}").format(error=error))
    if not wants_iso:
        for problem in assessment.iso_errors:
            print(tr("Image ISO impossible : {problem}").format(problem=problem))
    for warning in warnings:
        print(tr("Avertissement : {warning}").format(warning=warning))
    if video is not None:
        print(video)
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
# compile
# --------------------------------------------------------------------------- #
def _compile(args: argparse.Namespace) -> int:
    project = _load(args.project)
    out: Path = args.out
    iso: Path | None = args.iso
    settings = CompileSettings(
        disc_dir=out.resolve(),  # full paths, as the pipeline wants them
        iso_path=None if iso is None else iso.resolve(),
        draft=args.draft,
    )
    _qt = _start_qt()  # kept until the end of the compilation
    if not _font_families():
        message = tr("Aucune police n'est disponible pour dessiner les menus et les sous-titres.")
        print(tr("Erreur : {error}").format(error=message))
        return PROBLEMS
    from bdstyler.gui.menu_raster import render_menu_assets  # Qt: only to compile
    from bdstyler.gui.qt_utils import picture_readable
    from bdstyler.gui.subtitle_raster import render_screen

    writer = default_writer()
    stop = threading.Event()
    try:
        with _stopped_by_ctrl_c(stop):
            try:
                job = prepare(
                    project,
                    settings,
                    render_assets=render_menu_assets,
                    writer=writer,
                    iso_backend=None if settings.iso_path is None else default_iso_backend(),
                    render_subtitles=render_screen,
                    readable=picture_readable,
                )
            except PipelineError as exc:
                for problem in exc.problems:
                    print(tr("Erreur : {error}").format(error=problem))
                return PROBLEMS
            bound = job.size_bound
            for warning in (*job.warnings, *check_space(settings, bound)):
                print(tr("Avertissement : {warning}").format(warning=warning))
            if not settings.draft:  # a draft is encoded as such: its note said so
                print(video_outlook(job.plan, job.video_rates))
            if bound is not None:
                print(size_outlook(bound, job.plan)[1])
            sys.stdout.flush()  # seen before the long encode, even through a pipe
            report = execute(job, progress=_Progress(sys.stderr), cancel=stop.is_set)
    except KeyboardInterrupt:  # a second Ctrl+C: the compilation cleaned up, then gave way
        print(tr("Compilation annulée."))
        return INTERRUPTED
    for warning in report.warnings:
        if warning not in job.warnings:  # what the compilation itself found
            print(tr("Avertissement : {warning}").format(warning=warning))
    print(report.message)
    if stop.is_set() or report.outcome is Outcome.CANCELLED:
        return INTERRUPTED
    return SUCCESS if report.outcome is Outcome.SUCCEEDED else PROBLEMS


def _start_qt() -> object:
    """Qt without a window, to draw the menus and the subtitles.

    Windows: the native platform, which knows the fonts of the system and shows nothing as long
    as no window opens; elsewhere "offscreen", without a display, which reads them through
    fontconfig (Linux) or Core Text (macOS). ``QT_QPA_PLATFORM`` can choose another one.
    """
    os.environ.setdefault("QT_QPA_PLATFORM", "windows" if sys.platform == "win32" else "offscreen")
    from PySide6.QtGui import QGuiApplication

    return QGuiApplication.instance() or QGuiApplication([PROGRAM])


def _qt_reading() -> ReadablePicture | None:
    """Whether Qt reads a picture of the menus, as it will to draw them (no window, no Qt
    application needed); ``None`` where Qt cannot be loaded: only the missing pictures are then
    announced.
    """
    try:
        from bdstyler.gui.qt_utils import picture_readable
    except ImportError:
        return None
    return picture_readable


def _font_families() -> list[str]:
    """The fonts Qt can draw with: without any, menus and subtitles would lose their text."""
    from PySide6.QtGui import QFontDatabase

    return QFontDatabase.families()


@contextlib.contextmanager
def _stopped_by_ctrl_c(stop: threading.Event) -> Iterator[None]:
    """Ctrl+C sets ``stop``, which the command reads: a compilation then removes what it wrote,
    a reading stops. A second Ctrl+C raises ``KeyboardInterrupt``, which the compilation also
    cleans up after.
    """

    def ask(signum: int, frame: FrameType | None) -> None:
        if stop.is_set():
            raise KeyboardInterrupt
        stop.set()
        print(tr("Arrêt en cours…"), file=sys.stderr, flush=True)

    previous = signal.signal(signal.SIGINT, ask)
    try:
        yield
    finally:
        signal.signal(signal.SIGINT, previous)


class _Progress:
    """Writes the progress of a command: a line at each new step, then every 5 %."""

    STEP = 5

    def __init__(self, stream: TextIO) -> None:
        self._stream = stream
        self._message: str | None = None
        self._percent = 0

    def __call__(self, message: str, fraction: float) -> None:
        percent = max(0, min(100, int(fraction * 100)))
        if message == self._message and percent < self._percent + self.STEP:
            return
        self._message, self._percent = message, percent
        shown = tr("{percent} %").format(percent=percent)
        print(f"{shown:>5}  {message}", file=self._stream, flush=True)


# --------------------------------------------------------------------------- #
# burn
# --------------------------------------------------------------------------- #
def _burn(args: argparse.Namespace) -> int:
    image: Path = args.image
    if not image.is_file():
        raise _Unusable(tr("l'image « {path} » est introuvable").format(path=image))
    tool = find_burn_tool()
    if tool is None:
        print(tr("Erreur : {error}").format(error=missing_tool_hint()))
        return PROBLEMS
    try:
        start_burn(tool, image)
    except BurnError as exc:
        print(tr("Erreur : {error}").format(error=exc))
        return PROBLEMS
    print(handed_over(tool))
    return SUCCESS


# --------------------------------------------------------------------------- #
# inspect
# --------------------------------------------------------------------------- #
def _inspect(args: argparse.Namespace) -> int:
    path: Path = args.disc
    project: Path | None = args.project
    expected: semantics.ExpectedDisc | None = None
    if project is not None:
        if path.is_file():
            raise _Unusable(
                tr(
                    "--project demande un dossier de disque : d'une image ISO, seules les "
                    "structures UDF sont lues."
                )
            )
        expected = _expected(project)  # before the long reading
    stop = threading.Event()
    context = TaskContext(progress=_Progress(sys.stderr), cancel=stop.is_set)
    try:
        with _stopped_by_ctrl_c(stop):
            found = diagnosis.diagnose(path, expected=expected, context=context)
    except diagnosis.DiagnosisError as exc:
        raise _Unusable(str(exc)) from exc
    except (OperationCancelled, KeyboardInterrupt):
        print(tr("Lecture annulée."), file=sys.stderr)
        return INTERRUPTED
    _print_json(_inspection(found))
    return PROBLEMS if found.problems else SUCCESS


def _inspection(found: diagnosis.Diagnosis) -> dict[str, Any]:
    """What ``inspect`` writes: the facts of the diagnosis, under keys that never change."""
    result: dict[str, Any] = {"path": str(found.path), "kind": found.kind}
    if found.udf is not None:
        result["udf"] = _udf(found.udf)
    if found.kind == "folder":
        result["disc"] = found.disc
        result["compared"] = found.compared
        result["checks"] = [dataclasses.asdict(check) for check in found.checks]
    result["libbluray"] = dataclasses.asdict(found.libbluray)
    result["problems"] = found.problems
    return result


def _udf(report: udfcheck.UdfReport) -> dict[str, Any]:
    integrity: dict[str, str] | None = None
    if report.integrity is not None:
        minimum_read, minimum_write, maximum_write = report.integrity
        integrity = {
            "minimum_read": udfcheck.revision_text(minimum_read),
            "minimum_write": udfcheck.revision_text(minimum_write),
            "maximum_write": udfcheck.revision_text(maximum_write),
        }
    return {
        "revision": None if report.revision is None else udfcheck.revision_text(report.revision),
        "metadata_partition": report.metadata_partition,
        "integrity": integrity,
        "partitions": [dataclasses.asdict(partition) for partition in report.partitions],
        "lines": list(report.lines),
    }


def _expected(path: Path) -> semantics.ExpectedDisc:
    """What the project of ``path`` asks of its disc."""
    try:
        return diagnosis.expectations(_load(path))
    except PlanError as exc:
        raise _Unusable(
            tr("« {path} » ne donne pas de disque : {problems}").format(
                path=path, problems=join_list(issue.message for issue in exc.issues)
            )
        ) from exc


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
