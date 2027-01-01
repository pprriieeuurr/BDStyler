"""Command line: BDStyler without its window.

    bdstyler-cli validate PROJECT [--iso] [--json] [--video-format FORMAT] [--frame-rate RATE]
    bdstyler-cli compile PROJECT --out FOLDER [--iso IMAGE] [--draft] [--video-format FORMAT]
                                 [--frame-rate RATE]
    bdstyler-cli inspect DISC [--project PROJECT [--video-format FORMAT] [--frame-rate RATE]]
    bdstyler-cli burn IMAGE|FOLDER [--drive DRIVE] [--speed SPEED] [--no-verify] [--no-eject]
                                   [--overwrite] [--saved-settings] [--copies N]
    bdstyler-cli burn IMAGE --verify-only [--drive DRIVE] [--no-eject] [--saved-settings]
    bdstyler-cli burn --list-drives
    bdstyler-cli burn IMAGE|FOLDER --system-tool
    bdstyler-cli templates [TEMPLATE] [--json] [--language CODE]
    bdstyler-cli new PROJECT VIDEO... --template TEMPLATE [--variant VARIANT] [--name NAME]
                     [--disc bd25|bd50|dvd5|dvd9] [--quality standard|high|fit]
                     [--video-format FORMAT] [--frame-rate RATE] [--subtitle-size SIZE]
                     [--subtitle-color COLOR] [--background [MENU=]IMAGE]
                     [--video-background [MENU=]VIDEO] [--music [MENU=]SOUND]
                     [--menu-length [MENU=]SECONDS] [--fade-in [MENU=]SECONDS]
                     [--fade-out [MENU=]SECONDS]
                     [--picture PICTURE=IMAGE] [--text TEXT=VALUE] [--subtitles VIDEO=FILE]
                     [--chapters VIDEO=FILE] [--names FILE] [--keep-order] [--use-copies]
                     [--overwrite]
                     [--language CODE] [--json]
    bdstyler-cli import-dvdstyler FILE.dvds --out PROJECT [--overwrite] [--language CODE] [--json]

* ``validate`` says whether a project can be compiled, with the checks of the "Compile disc"
  dialog (:func:`~bdstyler.core.pipeline.assess`): what blocks, what will be degraded, the disc
  it needs. ``--iso``: the ISO image is wanted too, so what it lacks blocks as well.
  ``--frame-rate`` (also for ``compile``) judges, or writes, the disc at that frame rate instead
  of the project's, for this command only: the project file is never written. The writer
  refuses a rate that is not one of :data:`~bdstyler.core.disc_choices.DISC_RATES`, as it does
  a project that holds one.
  ``--video-format`` (``1080``, ``720``; also ``1080p``, ``720p``; also for ``compile`` and, with
  ``--project``, ``inspect``) does the same for the video format of the disc, **experimental**
  for 720, which no player has tried: the project is changed in memory as the "Video format" choice
  of the dialog changes it (:func:`~bdstyler.core.video_format.apply_video_format`: the frame
  rate at the nearest of the format, the menus scaled), before ``--frame-rate`` is applied.
* ``compile`` writes the disc folder of a project, and its ISO image with ``--iso``, through
  the chain of the dialog (:mod:`bdstyler.core.pipeline`); Qt draws the menus and the subtitles
  without a window (:func:`_start_qt`). The progress goes to the error output, a line at each
  step and every 5 %. Ctrl+C asks the compilation to stop: it removes what it wrote, as in the
  dialog; a second Ctrl+C interrupts it at once, its cleanup included.
* ``inspect`` diagnoses a finished disc as "Diagnose a disc" does
  (:mod:`bdstyler.core.diagnosis`) and writes what it finds as JSON: a disc folder read back by
  the independent judges (:mod:`bdstyler.diagnostics`), its files checked with one another or,
  if ``--project`` names one, against what the project asks (with ``--video-format`` and
  ``--frame-rate`` as ``compile`` was given them, for a disc made with them); the UDF structures
  of an ISO image; for both, what libbluray makes of them if ffprobe embeds it. The progress
  goes to the error output, as for ``compile``; Ctrl+C stops the reading.
* ``burn`` burns an ISO image on a blank or rewritable disc (BD-R, BD-RE, DVD — the DVD
  EXPERIMENTAL) as "Burn the disc" does (:mod:`bdstyler.burn`): the image is written, a BD-R or
  a DVD±R is closed — a new BD-RE or DVD+RW is formatted first —, the disc is read again and
  compared with the image, then ejected. A rewritable disc that holds data is erased only with
  ``--overwrite``. A Blu-ray image on a DVD is burned after a warning: few players read it there
  (:mod:`bdstyler.burn.image_kind`). The drive is the one that ``--drive`` names
  (``--list-drives`` names them all, with their disc), otherwise the one whose disc goes best
  with the image: it fits, it is of its family, then it erases nothing. The progress goes
  to the error output. Ctrl+C asks the burn to stop — a disc written once whose writing has
  begun is lost, and it is closed so that the drive is left in order; a rewritable disc can be
  burned again —; a second Ctrl+C interrupts at once. ``--system-tool`` hands the image to the
  burning tool of the system instead (:mod:`bdstyler.burn.system_tool`) and
  returns at once: the burn is started and followed in the window of that tool.
  ``--verify-only`` writes nothing: it reads a disc that was burned before and compares it with
  the image (:mod:`bdstyler.burn.readback`), then ejects it unless ``--no-eject``. Without
  ``--drive``, the drive is the first one whose written disc can be the copy of the image (of
  its family, large enough when the drive tells its size, not a pressed DVD). It refuses what
  only a burn does (``--speed``, ``--overwrite``, ``--no-verify``, ``--system-tool``,
  ``--copies``); macOS cannot read a disc without burning it.
  The drive, the speed and the ejection that the burn window used last are only read with
  ``--saved-settings``, and only where the command line does not say otherwise: a script does the
  same thing every time unless it asks for them. Their speed is only asked for a disc that offers
  it, otherwise the automatic one is, as in the window.
  ``--copies N`` burns the image on N discs in a row (1 to 99), one drive: each disc is ejected —
  whatever ``--no-eject``, which only concerns the last —, then the command waits, for as long
  as it takes, until the drive holds another disc: one that was seen out of the drive, or whose
  media id differs (:class:`~bdstyler.burn.job.MediaChange`). The disc that was just burned put
  back at once is not taken for the next one: a BD-R that is closed is refused, a BD-RE is not
  written over; a BD-RE seen out of the drive counts as another disc, and is written again with
  ``--overwrite``. A copy that fails, a disc that cannot be closed, Ctrl+C, or a drive that stops
  answering end the series, and the copies that were burned are counted. Where the system cannot
  look at the disc (macOS), only one copy is burned.
  A disc folder — the one that holds ``BDMV`` — is burned too: an ISO image of it is written
  first (:mod:`bdstyler.core.folder_image`), once for all the copies, burned, and erased at the
  end, whatever the end (``--verify-only``, which compares a disc with an image, refuses a
  folder). ``--system-tool`` keeps that image, beside the folder, for the tool of the system to
  burn: nobody knows when it is done with it, so it is up to the user to erase it.

* ``templates`` names the templates of BDStyler that take videos, and those of the user; with
  TEMPLATE, its menus, and the pictures, texts and linked files that ``new`` can change, numbered.
* ``new`` writes a project made from a template and videos (:mod:`bdstyler.core.quick_disc`), ready
  for ``validate`` and ``compile``: the slots are filled in the order of the names of the videos
  (``--keep-order``: that of the command line), those left empty are removed, as are the buttons of
  the chapters that a video does not have; what would keep the project from being compiled is
  announced. ``--names`` gives the videos the names of a list, one per line, in the order of the
  slots (:mod:`bdstyler.core.title_names`); the texts that show them follow. ``--background``,
  ``--video-background``, ``--music``, ``--picture``, ``--text`` and ``--subtitles`` put other
  files and texts in the place of those of the template, which its linked files
  (:mod:`bdstyler.core.template_links`) then fill; a linked file that cannot be used stops the
  command unless ``--use-copies`` accepts the copy that the template holds. ``--background`` and
  ``--video-background`` cannot both be given to the same menu, nor both without ``MENU=``; one
  that names a menu takes precedence over one without. A menu with music or a video background
  moves: ``--menu-length`` chooses how long its clip lasts (1 to 3600 seconds, 0 for automatic, at
  least 5 minutes), which for a menu with an end action (that of a template) is also how long it is
  shown before it, ``--fade-in`` and ``--fade-out`` the fades of its music (0 to 60 seconds).
  Without ``MENU=``, they apply to every menu that they can apply to (an error if there is none),
  and a menu named that they cannot apply to is an error. A project already there is only replaced
  with ``--overwrite``. Nothing is written if a video cannot be analyzed.
* ``import-dvdstyler``, **experimental**, writes the project made from a DVDStyler project
  (:mod:`bdstyler.core.dvdstyler_import`): the videos with their chapters, the menus and their
  buttons, and lists what could not be converted as it was. Its videos are analyzed; one that
  cannot be, or is not found, is noted and keeps its title. A project already there is only
  replaced with ``--overwrite``. Return code 1 if the DVDStyler project holds neither a video nor
  a menu (nothing is written then), 2 if it cannot be read or is not one.

TEMPLATE is the key of a template of BDStyler ("series"), or a template of the user: its key
("user:Series"), its name, or the path of a .bdtemplate file.

Like the interface, the commands use the ffmpeg folder and the language of the Preferences
(otherwise the system's language); ``--language`` of ``templates``, ``new`` and ``import-dvdstyler``
takes another one, in which the texts of the menus of a template, or those that an import adds, are
made. The JSON keys never change. Their output is UTF-8.

Return codes: 0 success; 1 the project cannot be compiled, its compilation failed, the disc has
problems, the burn or the check of a disc failed or cannot be done, or no burning tool could be
opened; 2 invalid command line, unreadable project or template, nothing to inspect, to burn or to
check, no such drive, a project that cannot be made as asked; 130 interrupted (Ctrl+C).
"""

from __future__ import annotations

import argparse
import contextlib
import dataclasses
import io
import json
import math
import os
import re
import signal
import sys
import threading
import time
from collections.abc import Callable, Iterator, Mapping, Sequence
from pathlib import Path
from types import FrameType
from typing import Any, TextIO

from bdstyler import __version__, i18n
from bdstyler import burn as burning
from bdstyler.bdmv import PlanError, normalize_volume_label
from bdstyler.burn import (
    Backend,
    BurnCancelled,
    BurnError,
    BurnOptions,
    BurnReport,
    Disc,
    DiscState,
    Drive,
    MediaChange,
    VerifyCancelled,
    format_duration,
    next_disc_ok,
    why_not_next,
)
from bdstyler.burn.image_kind import disc_family, disc_mismatch, disc_version, image_family
from bdstyler.burn.job import FASTEST_KBPS, MAX_COPIES, format_speed
from bdstyler.burn.readback import LOAD_PATIENCE
from bdstyler.burn.system_tool import (
    find_burn_tool,
    handed_over,
    missing_tool_hint,
    restore_library_path,
    start_burn,
)
from bdstyler.core import diagnosis, dvdstyler_import, quick_disc
from bdstyler.core.chapter_files import ChapterFileError, import_chapters, summary
from bdstyler.core.disc_choices import DISC_RATES, VIDEO_FORMAT
from bdstyler.core.folder_image import (
    TemporaryImage,
    build_kept_image,
    folder_name,
    folder_path,
    folder_problem,
    least_image_size,
    left_message,
)
from bdstyler.core.frames import extract_for_preview
from bdstyler.core.media_import import Analysis, analyze
from bdstyler.core.pipeline import (
    CompileSettings,
    InstalledFonts,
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
from bdstyler.core.project_io import (
    FILE_EXTENSION,
    ProjectFormatError,
    load_project,
    save_project,
)
from bdstyler.core.settings import Settings, SettingsStore, config_dir
from bdstyler.core.slots import empty_slots, natural_order
from bdstyler.core.standard_popup import popups_follow
from bdstyler.core.templates import Template, templates
from bdstyler.core.thumbnails import (
    ThumbnailBatch,
    extract_thumbnails,
    wanted_thumbnails,
    with_frames,
)
from bdstyler.core.title_names import NamesError, apply_names, names_beyond, read_names
from bdstyler.core.user_templates import (
    TemplateError,
    TemplateStore,
    UserTemplate,
    read_template,
)
from bdstyler.core.video_format import RATES, apply_video_format
from bdstyler.diagnostics import semantics, udfcheck
from bdstyler.files import remove_all
from bdstyler.i18n import format_size, join_list, tr, trn
from bdstyler.models import (
    ActionKind,
    BackgroundKind,
    Button,
    Chapter,
    DiscType,
    FrameRate,
    ImageElement,
    MediaInfo,
    Menu,
    MenuElement,
    Project,
    SubtitleColor,
    SubtitleSize,
    Title,
    VideoFormat,
    VideoQuality,
)
from bdstyler.models.menu import CLIP_MS_MAX, FADE_MS_MAX
from bdstyler.tasks import OperationCancelled, TaskContext, ToolError

__all__ = ["INTERRUPTED", "PROBLEMS", "PROGRAM", "SUCCESS", "UNUSABLE", "main"]

PROGRAM = "bdstyler-cli"
#: Return codes (130: interrupted by Ctrl+C, as a shell says it).
SUCCESS, PROBLEMS, UNUSABLE, INTERRUPTED = 0, 1, 2, 130
#: Seconds between two looks at the drive while the next disc is awaited, and the looks in a row
#: that may fail before the wait gives up.
_WAIT_SECONDS = 2.0
_LOOK_ATTEMPTS = 5
#: Characters that a terminal obeys (the control characters), that reorder the text around them
#: (the marks of direction) or that end a line: the first ones below U+0020, which JSON escapes,
#: then the others.
_OTHER_UNPRINTABLE = "\x7f-\x9f\u061c\u200e\u200f\u2028\u2029\u202a-\u202e\u2066-\u2069"
_UNPRINTABLE = re.compile(f"[\x00-\x1f{_OTHER_UNPRINTABLE}]")
#: Those that :mod:`json` writes as they are.
_RAW_IN_JSON = re.compile(f"[{_OTHER_UNPRINTABLE}]")
#: Containers for which ffprobe may tell no duration: those of a video stream alone, and Matroska
#: (or WebM) written as a stream, to a pipe or by a recording that was cut.
_MAY_LACK_DURATION = frozenset(
    {
        "av1",
        "dirac",
        "h261",
        "h263",
        "h264",
        "hevc",
        "m4v",
        "matroska,webm",
        "mpegvideo",
        "obu",
        "vc1",
        "vvc",
    }
)

Command = Callable[[argparse.Namespace], int]


class _Unusable(Exception):
    """The command cannot do its work; the message says why (return code 2)."""


def main(argv: Sequence[str] | None = None, *, settings: SettingsStore | None = None) -> int:
    """Runs the command of ``argv`` (``sys.argv[1:]`` by default); returns its return code.

    ``settings``: the Preferences to use (by default, those of the user).
    """
    restore_library_path()  # before ffmpeg or any other program is started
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
    args.preferences = store.settings
    try:
        return command(args)
    except _Unusable as exc:
        print(f"{PROGRAM}: {_printable(str(exc), lines=True)}", file=sys.stderr)
        return UNUSABLE
    except KeyboardInterrupt:  # Ctrl+C, outside a compilation
        return INTERRUPTED


def _system_languages() -> list[str]:
    """The languages of the system, in order of preference, as the interface reads them."""
    from PySide6.QtCore import QLocale  # QtCore only: no display needed

    return list(QLocale.system().uiLanguages())


def _write_utf8(stream: TextIO) -> None:
    """Writes UTF-8 whatever the system code page (titles in any script, JSON), as Python 3.15
    does by default, and never fails on what is not text (a file name of Linux in another
    encoding, a lone surrogate): it is written escaped.
    """
    if not isinstance(stream, io.TextIOWrapper):
        return
    if stream.encoding.lower() not in ("utf-8", "utf8"):
        stream.reconfigure(encoding="utf-8", errors="replace")
    elif stream.errors in ("strict", "surrogateescape"):  # the latter in the C locale
        stream.reconfigure(errors="backslashreplace")


def _printable(text: str, *, lines: bool = False) -> str:
    """``text``, which may come from a file that someone else made, as a terminal can write it
    safely: what it would obey or what would reorder the line is replaced, and so are the ends
    of lines unless ``lines``.
    """

    def replaced(match: re.Match[str]) -> str:
        found = match[0]
        if found == "\n" and lines:
            return found
        return " " if found in "\t\n\r\u2028\u2029" else "\ufffd"

    return _UNPRINTABLE.sub(replaced, text)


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
    _add_video_format(options)
    _add_frame_rate(options)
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
    _add_video_format(options)
    _add_frame_rate(options)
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
    _add_video_format(options, inspecting=True)
    _add_frame_rate(options)
    options.add_argument("-h", "--help", action="help", help=tr("affiche cette aide et s'arrête"))
    inspect.set_defaults(command=_inspect)

    burn = commands.add_parser(
        "burn",
        add_help=False,
        help=tr("grave une image ISO, ou un dossier de disque, sur un BD ou un DVD"),
        description=tr(
            "Grave une image ISO sur un disque vierge ou réinscriptible, BD-R ou BD-RE, ou DVD "
            "(expérimental), comme « Graver le disque » : l'image est écrite, le disque est relu "
            "en entier et comparé à l'image, puis éjecté. Un BD-R ou un DVD±R est fermé ; un "
            "BD-RE ou un DVD+RW neuf est d'abord formaté, et un disque réinscriptible qui contient "
            "des données n'est effacé qu'avec --overwrite. Sans --drive, le graveur est celui qui "
            "contient un disque à graver ; sans --speed, la vitesse est prudente (2× au plus sur "
            "un BD, 4× sur un DVD, 2× sous macOS). Ctrl+C arrête la gravure : un disque qui ne "
            "s'écrit qu'une fois et dont l'écriture a commencé est perdu, un disque "
            "réinscriptible peut être gravé à nouveau. Un dossier de disque (celui qui contient "
            "BDMV) est d'abord écrit "
            "en image ISO temporaire, effacée à la fin : il faut de la place pour "
            "une image entière. --copies grave plusieurs disques à la suite : chacun "
            "est éjecté, puis le graveur attend un autre disque. --system-tool ouvre à la place "
            "l'outil de gravure du système sur l'image et rend la main aussitôt ; l'image d'un "
            "dossier est alors gardée à côté de lui, à effacer ensuite. --verify-only "
            "ne grave rien : il relit un disque déjà gravé et le compare à l'image. Code de "
            "sortie : 0 si le disque est gravé (ou identique à l'image), 1 si la gravure ou la "
            "vérification échoue ou est impossible, 2 si l'image ou le graveur est introuvable, "
            "130 si elle est interrompue."
        ),
    )
    arguments = burn.add_argument_group(tr("arguments"))
    arguments.add_argument(
        "image",
        type=Path,
        nargs="?",
        metavar=tr("IMAGE"),
        help=tr("image ISO du disque à graver, ou dossier du disque (celui qui contient BDMV)"),
    )
    options = burn.add_argument_group(tr("options"))
    options.add_argument(
        "--drive",
        metavar=tr("GRAVEUR"),
        help=tr("graveur à utiliser, comme --list-drives le nomme (D:, /dev/sr0)"),
    )
    options.add_argument(
        "--speed",
        metavar=tr("VITESSE"),
        help=tr(
            "vitesse d'écriture : un multiple (2, 4, 6…) ou « max » ; sinon 2× au plus sur un "
            "Blu-ray, 4× sur un DVD (2× sous macOS)"
        ),
    )
    options.add_argument(
        "--no-verify", action="store_true", help=tr("ne relit pas le disque après la gravure")
    )
    options.add_argument(
        "--no-eject", action="store_true", help=tr("n'éjecte pas le disque à la fin")
    )
    options.add_argument(
        "--overwrite",
        action="store_true",
        help=tr("efface un disque réinscriptible qui contient des données, et le grave"),
    )
    options.add_argument(
        "--saved-settings",
        action="store_true",
        help=tr(
            "reprend le graveur, la vitesse et l'éjection de la dernière gravure faite dans "
            "BDStyler, quand la ligne de commande ne les dit pas"
        ),
    )
    options.add_argument(
        "--copies",
        metavar=tr("NOMBRE"),
        help=tr(
            "grave l'image sur ce nombre de disques (1 à {maximum}) : chaque disque est éjecté, "
            "puis le graveur attend qu'on en insère un autre"
        ).format(maximum=MAX_COPIES),
    )
    options.add_argument(
        "--list-drives",
        action="store_true",
        help=tr("nomme les graveurs de la machine et leur disque, et s'arrête"),
    )
    options.add_argument(
        "--system-tool",
        action="store_true",
        help=tr("ouvre l'outil de gravure du système sur l'image, au lieu de la graver"),
    )
    options.add_argument(
        "--verify-only",
        action="store_true",
        help=tr(
            "relit un disque déjà gravé et le compare à l'image, sans rien écrire : seuls "
            "--drive, --no-eject et --saved-settings s'y ajoutent"
        ),
    )
    options.add_argument("-h", "--help", action="help", help=tr("affiche cette aide et s'arrête"))
    burn.set_defaults(command=_burn)
    _add_template_commands(commands)
    _add_import_command(commands)
    return parser


def _add_import_command(commands: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """``import-dvdstyler``."""
    importing = commands.add_parser(
        "import-dvdstyler",
        add_help=False,
        help=tr("importe un projet DVDStyler (expérimental)"),
        description=tr(
            "Crée un projet depuis un projet DVDStyler (.dvds), EXPÉRIMENTAL : ses vidéos et leurs "
            "chapitres, ses menus et leurs boutons. Ce qui n'a pas pu être repris tel quel est "
            "listé. Code de sortie : 0 si le projet est écrit, 1 si le projet DVDStyler ne "
            "contient ni vidéo ni menu, 2 sinon."
        ),
    )
    arguments = importing.add_argument_group(tr("arguments"))
    arguments.add_argument(
        "source", type=Path, metavar=tr("FICHIER"), help=tr("projet DVDStyler (.dvds)")
    )
    options = importing.add_argument_group(tr("options"))
    options.add_argument(
        "--out",
        required=True,
        type=Path,
        metavar=tr("PROJET"),
        help=tr("fichier de projet (.bdstyler) à écrire (obligatoire)"),
    )
    options.add_argument("--overwrite", action="store_true", help=tr("remplace un projet déjà là"))
    options.add_argument(
        "--language",
        metavar=tr("LANGUE"),
        help=tr("langue des textes ajoutés au projet et des messages : {codes}").format(
            codes=", ".join(i18n.available_languages())
        ),
    )
    options.add_argument("--json", action="store_true", help=tr("écrit le résultat en JSON"))
    options.add_argument("-h", "--help", action="help", help=tr("affiche cette aide et s'arrête"))
    importing.set_defaults(command=_import_dvdstyler)


def _add_template_commands(commands: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """``templates`` and ``new``."""
    listing = commands.add_parser(
        "templates",
        add_help=False,
        help=tr("nomme les modèles, et ce que « new » peut y changer"),
        description=tr(
            "Nomme les modèles de BDStyler qui reçoivent des vidéos, et les vôtres. Avec un "
            "modèle, ses menus, avec les images, les textes et les fichiers liés que « new » "
            "peut changer, numérotés."
        ),
    )
    arguments = listing.add_argument_group(tr("arguments"))
    arguments.add_argument(
        "template",
        nargs="?",
        metavar=tr("MODÈLE"),
        help=tr("clé (series, user:Série), nom d'un de vos modèles ou fichier .bdtemplate"),
    )
    options = listing.add_argument_group(tr("options"))
    options.add_argument("--json", action="store_true", help=tr("écrit le résultat en JSON"))
    _add_language(options)
    options.add_argument("-h", "--help", action="help", help=tr("affiche cette aide et s'arrête"))
    listing.set_defaults(command=_templates)

    new = commands.add_parser(
        "new",
        add_help=False,
        help=tr("crée un projet depuis un modèle et des vidéos"),
        description=tr(
            "Crée un projet depuis un modèle : ses emplacements reçoivent les vidéos, ceux qui "
            "restent vides sont retirés. Il se vérifie et se compile ensuite comme tout projet. "
            "Les vidéos se donnent les unes à la suite des autres, sans option entre elles. Code "
            "de sortie : 0 si le projet est écrit, 2 sinon."
        ),
    )
    arguments = new.add_argument_group(tr("arguments"))
    arguments.add_argument(
        "project", type=Path, metavar=tr("PROJET"), help=tr("fichier de projet (.bdstyler)")
    )
    arguments.add_argument(
        "video",
        type=Path,
        nargs="+",
        metavar=tr("VIDÉO"),
        help=tr("vidéos des emplacements, dans l'ordre de leurs noms"),
    )
    options = new.add_argument_group(tr("options"))
    options.add_argument(
        "--template",
        required=True,
        metavar=tr("MODÈLE"),
        help=tr("modèle, comme « templates » le nomme (obligatoire)"),
    )
    options.add_argument(
        "--variant",
        metavar=tr("VARIANTE"),
        help=tr("couleurs d'un modèle de BDStyler : leur clé ou leur numéro"),
    )
    options.add_argument(
        "--name",
        metavar=tr("NOM"),
        help=tr("nom du projet et du disque (par défaut, celui du fichier)"),
    )
    options.add_argument(
        "--disc", choices=[disc.value for disc in DiscType], help=tr("disque visé")
    )
    options.add_argument(
        "--quality",
        choices=[quality.value for quality in VideoQuality],
        help=tr("qualité de la vidéo ; fit remplit le disque"),
    )
    options.add_argument(
        "--video-format",
        metavar=tr("FORMAT"),
        help=tr(
            "format vidéo du disque : 1080 ou 720 (expérimental) ; par défaut, celui du modèle "
            "(1080 pour ceux de BDStyler)"
        ),
    )
    options.add_argument(
        "--frame-rate",
        metavar=tr("CADENCE"),
        help=tr("cadence du disque (par défaut, celle qui convient aux vidéos)"),
    )
    options.add_argument(
        "--subtitle-size",
        choices=[size.value for size in SubtitleSize],
        help=tr("taille des sous-titres dessinés depuis un texte"),
    )
    options.add_argument(
        "--subtitle-color",
        choices=[color.value for color in SubtitleColor],
        help=tr("couleur des sous-titres dessinés depuis un texte"),
    )
    options.add_argument(
        "--background",
        action="append",
        default=[],
        metavar=tr("[MENU=]IMAGE"),
        help=tr("image de fond d'un menu (nom ou numéro), ou de tous"),
    )
    options.add_argument(
        "--video-background",
        action="append",
        default=[],
        metavar=tr("[MENU=]VIDÉO"),
        help=tr("vidéo de fond d'un menu (nom ou numéro), ou de tous"),
    )
    options.add_argument(
        "--music",
        action="append",
        default=[],
        metavar=tr("[MENU=]SON"),
        help=tr("musique d'un menu (nom ou numéro), ou de tous"),
    )
    options.add_argument(
        "--menu-length",
        action="append",
        default=[],
        metavar=tr("[MENU=]SECONDES"),
        help=tr(
            "durée d'un menu avec musique, vidéo de fond ou action de fin (nom ou numéro), ou de "
            "tous ; 0 : automatique"
        ),
    )
    options.add_argument(
        "--fade-in",
        action="append",
        default=[],
        metavar=tr("[MENU=]SECONDES"),
        help=tr("fondu d'entrée de la musique d'un menu (nom ou numéro), ou de tous"),
    )
    options.add_argument(
        "--fade-out",
        action="append",
        default=[],
        metavar=tr("[MENU=]SECONDES"),
        help=tr("fondu de sortie de la musique d'un menu (nom ou numéro), ou de tous"),
    )
    options.add_argument(
        "--picture",
        action="append",
        default=[],
        metavar=tr("IMAGE=FICHIER"),
        help=tr("remplace une image posée sur un menu, désignée comme par « templates »"),
    )
    options.add_argument(
        "--text",
        action="append",
        default=[],
        metavar=tr("TEXTE=NOUVEAU"),
        help=tr("remplace un texte ou le libellé d'un bouton, désigné comme par « templates »"),
    )
    options.add_argument(
        "--subtitles",
        action="append",
        default=[],
        metavar=tr("VIDÉO=FICHIER"),
        help=tr("ajoute un fichier de sous-titres (SRT, ASS, SSA ou WebVTT) à une vidéo"),
    )
    options.add_argument(
        "--chapters",
        action="append",
        default=[],
        metavar=tr("VIDÉO=FICHIER"),
        help=tr(
            "remplace les chapitres d'une vidéo par ceux d'un fichier (OGM, XML Matroska, "
            "ffmetadata, instants ou numéros d'images)"
        ),
    )
    options.add_argument(
        "--names",
        type=Path,
        metavar=tr("FICHIER"),
        help=tr("liste des noms des vidéos, un par ligne, dans l'ordre des emplacements"),
    )
    options.add_argument(
        "--keep-order",
        action="store_true",
        help=tr("place les vidéos dans l'ordre de la ligne de commande"),
    )
    options.add_argument(
        "--use-copies",
        action="store_true",
        help=tr("prend la copie du modèle pour un fichier lié qui ne peut pas être lu"),
    )
    options.add_argument("--overwrite", action="store_true", help=tr("remplace un projet déjà là"))
    _add_language(options)
    options.add_argument("--json", action="store_true", help=tr("écrit le résultat en JSON"))
    options.add_argument("-h", "--help", action="help", help=tr("affiche cette aide et s'arrête"))
    new.set_defaults(command=_new)


def _add_language(group: argparse._ArgumentGroup) -> None:
    group.add_argument(
        "--language",
        metavar=tr("LANGUE"),
        help=tr("langue des textes du modèle et des messages : {codes}").format(
            codes=", ".join(i18n.available_languages())
        ),
    )


def _add_frame_rate(group: argparse._ArgumentGroup) -> None:
    """``--frame-rate`` of ``validate`` and ``compile``: read by :func:`_load`."""
    group.add_argument(
        "--frame-rate",
        metavar=tr("CADENCE"),
        help=tr(
            "cadence du disque pour cette commande seulement, le projet n'est pas modifié : "
            "{rates} ; 29.97 s'écrit 29.97 ou 30000/1001, pas 30"
        ).format(rates=", ".join(rate.label for rate in DISC_RATES)),
    )


def _add_video_format(group: argparse._ArgumentGroup, *, inspecting: bool = False) -> None:
    """``--video-format`` of ``validate``, ``compile`` and ``inspect``: read by :func:`_load`."""
    if inspecting:
        help_text = tr(
            "avec --project, le format vidéo du disque que le projet est censé demander (celui "
            "donné à compile) : 1080 ou 720 (expérimental)"
        )
    else:
        help_text = tr(
            "format vidéo du disque pour cette commande seulement, le projet n'est pas modifié : "
            "1080 ou 720 (1280×720 en 23.976, 50 ou 59.94 i/s ; EXPÉRIMENTAL, essayé en partie sur "
            "une seule platine, à 50 i/s) ; la cadence et les menus suivent le format, avant "
            "--frame-rate"
        )
    group.add_argument("--video-format", metavar=tr("FORMAT"), help=help_text)


# --------------------------------------------------------------------------- #
# validate
# --------------------------------------------------------------------------- #
def _validate(args: argparse.Namespace) -> int:
    path: Path = args.project
    wants_iso: bool = args.iso
    assessment = assess(
        _load(path, args.frame_rate, args.video_format),
        writer=default_writer(),
        iso_backend=default_iso_backend(),
        readable=_qt_reading(),
        fonts=_qt_fonts(),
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


def _load(path: Path, frame_rate: str | None = None, video_format: str | None = None) -> Project:
    """The project of ``path``; with ``video_format`` (``--video-format``), at that video format
    of the disc, its frame rate and its menus following; then with ``frame_rate``
    (``--frame-rate``), at that frame rate of the disc instead of its own: the project in memory
    only, the file is not written.
    """
    try:
        project = load_project(path)
    except (OSError, ProjectFormatError) as exc:
        raise _Unusable(
            tr("impossible d'ouvrir « {path} » : {error}").format(path=path, error=exc)
        ) from exc
    if video_format is not None:
        apply_video_format(project, _video_format(video_format))
    if frame_rate is not None:
        project.disc.frame_rate = _frame_rate(frame_rate)
    return project


def _video_format(text: str) -> VideoFormat:
    """``--video-format``: 1080 or 720, with or without the "p" of 1080p and 720p."""
    word = text.strip().lower()
    for video_format in VideoFormat:
        if word in (video_format.value, f"{video_format.value}p"):
            return video_format
    raise _Unusable(
        tr(
            "format vidéo « {format} » incompris : 1080 ou 720 (1080p et 720p sont acceptés)"
        ).format(format=text)
    )


def _frame_rate(text: str) -> FrameRate:
    """``--frame-rate``: a number of images per second or a fraction. Whether the disc can have
    it is for the writer to say, with the checks of the project.
    """
    try:
        return FrameRate.parse(text)
    except ValueError as exc:
        raise _Unusable(
            tr(
                "cadence « {rate} » incomprise : un nombre d'images par seconde (25, 29.97…) "
                "ou une fraction (30000/1001)"
            ).format(rate=text)
        ) from exc


# --------------------------------------------------------------------------- #
# compile
# --------------------------------------------------------------------------- #
def _compile(args: argparse.Namespace) -> int:
    project = _load(args.project, args.frame_rate, args.video_format)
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
            # The pictures of the videos that buttons show, before the menus are drawn: the
            # renderer never runs ffmpeg. A compilation that is refused afterwards has paid for
            # them; ``validate`` says what would refuse it without extracting anything.
            batch = _thumbnails(project, stop)
            try:
                job = prepare(
                    project,
                    settings,
                    render_assets=(
                        render_menu_assets
                        if batch is None
                        else with_frames(render_menu_assets, batch)
                    ),
                    writer=writer,
                    iso_backend=None if settings.iso_path is None else default_iso_backend(),
                    render_subtitles=render_screen,
                    readable=picture_readable,
                    fonts=_font_families,
                )
            except PipelineError as exc:
                for problem in exc.problems:
                    print(tr("Erreur : {error}").format(error=problem))
                return PROBLEMS
            bound = job.size_bound
            found = () if batch is None else batch.warnings
            space = check_space(settings, bound, job.plan)
            for warning in (*job.warnings, *found, *space):
                print(tr("Avertissement : {warning}").format(warning=warning))
            if batch is not None:
                print(batch.log_line())
            if not settings.draft:  # a draft is encoded as such: its note said so
                print(video_outlook(job.plan, job.video_rates))
            if bound is not None:
                print(size_outlook(bound, job.plan)[1])
            sys.stdout.flush()  # seen before the long encode, even through a pipe
            report = execute(job, progress=_Progress(sys.stderr), cancel=stop.is_set)
    except (KeyboardInterrupt, OperationCancelled):
        # a second Ctrl+C: the compilation cleaned up, then gave way; or the first one, which
        # stopped the pictures of the videos (nothing was made yet)
        print(tr("Compilation annulée."))
        return INTERRUPTED
    for warning in report.warnings:
        if warning not in job.warnings:  # what the compilation itself found
            print(tr("Avertissement : {warning}").format(warning=warning))
    print(report.message)
    if stop.is_set() or report.outcome is Outcome.CANCELLED:
        return INTERRUPTED
    return SUCCESS if report.outcome is Outcome.SUCCEEDED else PROBLEMS


def _thumbnails(project: Project, stop: threading.Event) -> ThumbnailBatch | None:
    """The pictures of the videos that buttons show, got one at a time with their progress on the
    error output; ``None`` when no button shows one (the compilation is what it always was).
    ``OperationCancelled``: Ctrl+C was pressed.
    """
    if not wanted_thumbnails(project):
        return None
    context = TaskContext(progress=_Progress(sys.stderr), cancel=stop.is_set)
    return extract_thumbnails(project, extract=extract_for_preview, context=context)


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
    """Whether Qt reads a picture of the menus, as it will to draw them; ``None`` where Qt cannot
    be loaded: only the missing pictures are then announced.

    Qt starts, without a window, before a drawing is read (:func:`_may_be_drawing`): drawing
    its text without it would end the process.
    """
    try:
        from bdstyler.gui.qt_utils import picture_readable
    except ImportError:
        return None
    started: list[object] = []  # the Qt application, kept for as long as pictures are read

    def readable(path: Path) -> bool:
        if not started and _may_be_drawing(path):
            started.append(_start_qt())
        return picture_readable(path)

    return readable


def _may_be_drawing(path: Path) -> bool:
    """Whether ``path`` may be a drawing of shapes and text, not a picture of pixels: an SVG,
    compressed or not, whatever its name.
    """
    try:
        with path.open("rb") as stream:
            head = stream.read(1024)
    except OSError:
        return False
    if head.startswith((b"\x1f\x8b", b"\xff\xfe", b"\xfe\xff")):  # SVGZ, or XML in UTF-16
        return True
    return bool(head) and head.removeprefix(b"\xef\xbb\xbf").lstrip()[:1] in (b"<", b"")


def _font_families() -> list[str]:
    """The fonts Qt can draw with: without any, menus and subtitles would lose their text."""
    from bdstyler.gui.qt_utils import installed_fonts

    return installed_fonts()


def _qt_fonts() -> InstalledFonts | None:
    """The fonts Qt can draw with, for the check of the font of the subtitles; ``None`` where Qt
    cannot be loaded (nothing is then announced).

    The list is read when the check asks for it, which it does only for a project that names a
    font and draws subtitles from a text: Qt then starts (the application stays alive as long as
    the list does), and a project that names none never starts it.
    """
    try:
        import bdstyler.gui.qt_utils  # noqa: F401  (only to know that Qt can be loaded)
    except ImportError:
        return None
    started: list[object] = []  # the Qt application, kept for as long as the list is read

    def families() -> list[str]:
        if not started:
            started.append(_start_qt())
        return _font_families()

    return families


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
# templates and new
# --------------------------------------------------------------------------- #
def _use_language(code: str | None) -> None:
    if code is None:
        return
    if code not in i18n.available_languages():
        raise _Unusable(
            tr("langue « {code} » inconnue : {codes}").format(
                code=code, codes=", ".join(i18n.available_languages())
            )
        )
    i18n.install(code)


def _template_store() -> TemplateStore:
    return TemplateStore(config_dir())


def _templates(args: argparse.Namespace) -> int:
    _use_language(args.language)
    store = _template_store()
    if args.template is None:
        return _list_templates(store, args.json)
    try:
        template = quick_disc.find_template(store, args.template)
        described = _described(store, template)
    except (quick_disc.QuickDiscError, TemplateError) as exc:
        raise _Unusable(str(exc)) from exc
    if args.json:
        _print_json(described)
    else:
        _print_template(described)
    return SUCCESS


def _list_templates(store: TemplateStore, as_json: bool) -> int:
    """The templates that take videos."""
    listed: list[dict[str, Any]] = []
    for template in templates():
        project = template.build()
        if empty_slots(project):
            listed.append(_summary(template, project, store))
    for own in store.templates():
        try:
            content = read_template(own.path)  # without copying its files
        except TemplateError:
            continue  # deleted meanwhile
        listed.append(_summary(own, content.project, store))
    if as_json:
        _print_json(listed)
        return SUCCESS
    for entry in listed:
        print(_template_line(entry))
        if entry["description"]:  # its lines stay below the template
            print("    " + _printable(entry["description"], lines=True).replace("\n", "\n    "))
        if entry["video_format"] != VideoFormat.HD_1080.value:
            print("    " + _format_line(entry["video_format"]))
        if entry["variants"]:
            print("    " + tr("Variantes : {list}").format(list=", ".join(entry["variants"])))
        if entry["links"]:
            print("    " + tr("Fichiers liés : {count}").format(count=entry["links"]))
    return SUCCESS


def _template_line(entry: dict[str, Any]) -> str:
    """The key, the name and the number of videos of a template."""
    count = entry["slots"]
    videos = trn("{count} vidéo", "{count} vidéos", count).format(count=count)
    return tr("{key}  « {name} » : {videos}").format(
        key=_printable(entry["key"]), name=_printable(entry["name"]), videos=videos
    )


def _format_line(video_format: str) -> str:
    """The video format of a template, as ``templates`` says it."""
    option = VIDEO_FORMAT.option(VideoFormat(video_format))
    return tr("{what} : {value}").format(what=tr("Format vidéo"), value=option.name)


def _summary(
    template: Template | UserTemplate, project: Project, store: TemplateStore
) -> dict[str, Any]:
    """What ``templates`` says of ``template``, whose project is ``project``."""
    own = isinstance(template, UserTemplate)
    links = store.links_of(template) if isinstance(template, UserTemplate) else None
    return {
        "key": template.key,
        "name": template.name,
        "description": template.description,
        "user": own,
        "slots": len(empty_slots(project)),
        "video_format": project.disc.video_format.value,
        "variants": [variant.key for variant in template.variants],
        "links": 0 if links is None or not links.current else len(links.targets),
    }


def _described(store: TemplateStore, template: Template | UserTemplate) -> dict[str, Any]:
    """The menus of ``template``, with what ``new`` can change in them."""
    links = None
    targets: Mapping[str, Path] = {}  # by the name of each linked file in the template
    if isinstance(template, UserTemplate):
        project = read_template(template.path).project  # its files are not copied
        links = store.links_of(template)
        if links is not None and links.current:
            targets = links.targets
    else:
        project = template.build()

    def file(path: Path | None) -> dict[str, Any] | None:
        if path is None:
            return None
        target = targets.get(path.as_posix())
        return {
            "file": (target or path).name,
            "linked": None if target is None else str(target),
        }

    menus = []
    pictures = quick_disc.picture_items(project)
    texts = quick_disc.text_items(project)
    for number, menu in enumerate(project.menus, start=1):
        background = menu.background
        menus.append(
            {
                "number": number,
                "name": menu.name,
                "background": file(background.image_path)
                if background.kind is BackgroundKind.IMAGE
                else None,
                "music": None if menu.music is None else file(menu.music.path),
                "pictures": [
                    {"number": item.number, "name": item.element.name, **(file(path) or {})}
                    for item in pictures
                    if item.menu is menu
                    for path in [_picture(item.element)]
                ],
                "texts": [
                    {
                        "number": item.number,
                        "name": item.element.name,
                        "kind": "button" if isinstance(item.element, Button) else "text",
                        "text": quick_disc.shown_text(item.element),
                    }
                    for item in texts
                    if item.menu is menu
                ],
            }
        )
    return {
        **_summary(template, project, store),
        "links_out_of_date": links is not None and not links.current,
        "menus": menus,
    }


def _picture(element: object) -> Path | None:
    return element.path if isinstance(element, ImageElement) else None


def _print_template(described: dict[str, Any]) -> None:
    print(_template_line(described))
    print(_format_line(described["video_format"]))
    if described["variants"]:
        print(tr("Variantes : {list}").format(list=", ".join(described["variants"])))
    if described["links_out_of_date"]:
        print(
            tr(
                "Les liens du modèle ne sont plus à jour : « new » ne prend ses copies qu'avec "
                "--use-copies."
            )
        )

    def shown(entry: dict[str, Any] | None) -> str:
        if entry is None or "file" not in entry:
            return tr("aucune")
        if entry["linked"] is None:
            return _printable(entry["file"])
        return tr("{file} (lié à {path})").format(
            file=_printable(entry["file"]), path=_printable(entry["linked"])
        )

    for menu in described["menus"]:
        name = _printable(menu["name"])
        print(tr("Menu {number} « {name} »").format(number=menu["number"], name=name))
        if menu["background"] is not None:
            print("    " + tr("fond : {file}").format(file=shown(menu["background"])))
        print("    " + tr("musique : {file}").format(file=shown(menu["music"])))
        for picture in menu["pictures"]:
            what = tr("image {number}").format(number=picture["number"])
            if picture["name"]:
                what = tr("{what} « {name} »").format(what=what, name=_printable(picture["name"]))
            print("    " + tr("{what} : {value}").format(what=what, value=shown(picture)))
        for entry in menu["texts"]:
            if entry["kind"] == "button":
                what = tr("texte {number} (bouton)").format(number=entry["number"])
            else:
                what = tr("texte {number}").format(number=entry["number"])
            value = tr("« {text} »").format(text=_printable(entry["text"]))
            print("    " + tr("{what} : {value}").format(what=what, value=value))


def _new(args: argparse.Namespace) -> int:
    _use_language(args.language)
    _check_writable(args)
    target = quick_disc.absolute(args.project)
    videos = [quick_disc.absolute(video) for video in args.video]
    _check_new_project(target, videos, args)
    for video in videos:
        if not video.is_file():
            raise _Unusable(tr("la vidéo « {path} » est introuvable").format(path=video))
    video_format = None if args.video_format is None else _video_format(args.video_format)
    frame_rate = None if args.frame_rate is None else _frame_rate(args.frame_rate)
    store = _template_store()
    readable = _qt_reading()
    try:
        names = None if args.names is None else read_names(quick_disc.absolute(args.names))
        template = quick_disc.find_template(store, args.template)
        project = template.build(_variant(template, args.variant), video_format)
        if frame_rate is not None and frame_rate not in RATES[project.disc.video_format]:
            raise _Unusable(
                tr("cadence « {rate} » impossible pour ce disque : {rates}").format(
                    rate=args.frame_rate,
                    rates=", ".join(r.label for r in RATES[project.disc.video_format]),
                )
            )
        warnings, changed = _personalize(args, store, template, project, videos, readable)
        if names is not None:  # after --text, which names the texts as the template has them
            typed = {
                identifier for _reference, identifiers in changed for identifier in identifiers
            }
            apply_names(project, names, typed)
            if names_beyond(project, names):
                warnings.append(
                    tr("la liste a plus de noms que le modèle n'a d'emplacements vidéo")
                )
        slots = empty_slots(project)
        if len(videos) > len(slots):
            raise _Unusable(
                trn(
                    "le modèle « {name} » prend {count} vidéo, pas {given}",
                    "le modèle « {name} » prend {count} vidéos, pas {given}",
                    len(slots),
                ).format(name=template.name, count=len(slots), given=len(videos))
            )
        ordered = videos if args.keep_order else natural_order(videos)
        subtitles = _subtitles(args, videos)
        chapter_files = _chapter_files(args, videos)
        analyses = _analyses(ordered)
        chapters, left_out = _chapters(chapter_files, analyses)
        warnings += left_out
        name = (args.name or "").strip() or target.stem
        project.name = name
        project.disc.volume_label = normalize_volume_label(name)
        if args.disc is not None:
            project.disc.disc_type = DiscType(args.disc)
        if args.quality is not None:
            project.disc.video_quality = VideoQuality(args.quality)
        if args.subtitle_size is not None:
            project.disc.subtitle_size = SubtitleSize(args.subtitle_size)
        if args.subtitle_color is not None:
            project.disc.subtitle_color = SubtitleColor(args.subtitle_color)
        before = _contents(project)
        titles = quick_disc.fill_slots(project, analyses, relink_series=True, chapters=chapters)
        kept = _contents(project)
        gone = {identifier for identifier in before if identifier not in kept}
        if frame_rate is not None:
            project.disc.frame_rate = frame_rate
        with popups_follow(project):
            for title, video in zip(titles, ordered, strict=True):
                quick_disc.add_subtitles(title, subtitles.get(video, []))
    except (quick_disc.QuickDiscError, TemplateError, NamesError, ChapterFileError) as exc:
        raise _Unusable(str(exc)) from exc
    try:
        save_project(project, target)
    except (OSError, UnicodeError) as exc:
        raise _Unusable(
            tr("impossible d'écrire « {path} » : {error}").format(path=target, error=exc)
        ) from exc
    filled = {title.id for title in titles}
    warnings += [
        tr(
            "« {name} » : ce qu'il désigne a été retiré du disque (emplacement non rempli ou "
            "chapitre absent)"
        ).format(name=reference)
        for reference, identifiers in changed
        if gone.issuperset(identifiers)
    ]
    _report_new(
        args,
        target,
        template,
        project,
        list(zip(titles, ordered, strict=True)),
        removed=len(slots) - len(videos),
        chapters=sum(
            isinstance(each := before[identifier], Button) and _asks_chapter(each, filled)
            for identifier in gone
        ),
        warnings=warnings,
        errors=assess(project, writer=default_writer()).errors,
        reordered=ordered != videos,
    )
    return SUCCESS


def _check_writable(args: argparse.Namespace) -> None:
    """A project is written in UTF-8: a name of file or a text that is not (a file name of Linux
    in another encoding) cannot be kept in it.
    """
    values = [
        str(args.project),
        *map(str, args.video),
        args.name or "",
        *args.text,
        *args.background,
        *args.video_background,
        *args.music,
        *args.menu_length,
        *args.fade_in,
        *args.fade_out,
        *args.picture,
        *args.subtitles,
        *args.chapters,
    ]
    for value in values:
        try:
            value.encode("utf-8")
        except UnicodeEncodeError:
            raise _Unusable(
                tr(
                    "« {value} » n'est pas en UTF-8 : un projet ne peut pas le garder (renommez "
                    "le fichier)"
                ).format(value=value.encode("utf-8", "backslashreplace").decode("utf-8"))
            ) from None


def _contents(project: Project) -> dict[str, Menu | MenuElement]:
    """The menus of the disc and what they hold, by identifier."""
    found: dict[str, Menu | MenuElement] = {menu.id: menu for menu in project.menus}
    found |= {element.id: element for menu in project.menus for element in menu.elements}
    return found


def _asks_chapter(button: Button, titles: set[str]) -> bool:
    """Whether ``button`` played a chapter of one of the ``titles``."""
    return any(
        action.kind is ActionKind.PLAY_CHAPTER and action.title_id in titles
        for action in button.actions
    )


def _check_new_project(target: Path, videos: list[Path], args: argparse.Namespace) -> None:
    """What the project written by ``new`` may replace: only a project, and only if asked."""
    if target.suffix.lower() != FILE_EXTENSION:
        raise _Unusable(tr("« {path} » n'est pas un nom de projet (.bdstyler)").format(path=target))
    if not os.path.lexists(target):
        return
    if not args.overwrite:
        raise _Unusable(tr("« {path} » existe déjà (--overwrite le remplace)").format(path=target))
    try:
        load_project(target)
    except (OSError, ProjectFormatError) as exc:
        raise _Unusable(
            tr("« {path} » n'est pas un projet BDStyler : il n'est pas remplacé").format(
                path=target
            )
        ) from exc
    if any(video.exists() and os.path.samefile(video, target) for video in videos):
        raise _Unusable(tr("« {path} » est aussi une des vidéos").format(path=target))


def _variant(template: Template | UserTemplate, wanted: str | None) -> str | None:
    """``--variant``: a key, or a number (from 1) in the list of the colors of the template."""
    if wanted is None:
        return None
    keys = [variant.key for variant in template.variants]
    if wanted.isdecimal() and 0 < int(wanted) <= len(keys):
        return keys[int(wanted) - 1]
    if wanted in keys:
        return wanted
    if not keys:
        raise _Unusable(tr("le modèle « {name} » n'a pas de variantes").format(name=template.name))
    raise _Unusable(
        tr("variante « {variant} » inconnue : {list}").format(variant=wanted, list=", ".join(keys))
    )


def _personalize(
    args: argparse.Namespace,
    store: TemplateStore,
    template: Template | UserTemplate,
    project: Project,
    videos: list[Path],
    readable: ReadablePicture | None,
) -> tuple[list[str], list[tuple[str, tuple[str, ...]]]]:
    """Puts in the project what takes the place of parts of the template, then its linked files;
    returns the warnings, and what each text and picture changed named
    (:func:`~bdstyler.core.quick_disc.apply_changes`).
    """
    linked = store.linked_files(template) if isinstance(template, UserTemplate) else {}
    changes = quick_disc.Changes(
        texts=[_pair(value, "--text") for value in args.text],
        pictures=[
            (ref, _file(path)) for ref, path in (_pair(v, "--picture") for v in args.picture)
        ],
        backgrounds=[_menu_file(project, value) for value in args.background],
        videos=[_menu_file(project, value) for value in args.video_background],
        musics=[_menu_file(project, value) for value in args.music],
        lengths=[_menu_seconds(project, value, "--menu-length") for value in args.menu_length],
        fades_in=[_menu_seconds(project, value, "--fade-in") for value in args.fade_in],
        fades_out=[_menu_seconds(project, value, "--fade-out") for value in args.fade_out],
    )
    changed = quick_disc.apply_changes(project, changes, linked=linked, readable=readable)
    if not isinstance(template, UserTemplate):
        return [], changed
    problems = store.apply_links(template, project, readable=readable)
    if problems and not args.use_copies:
        raise _Unusable(
            "\n".join(
                [
                    tr(
                        "des fichiers liés du modèle ne peuvent pas être pris (--use-copies "
                        "prend à leur place les copies du modèle) :"
                    ),
                    *problems,
                ]
            )
        )
    return problems, changed


def _file(path: str) -> Path:
    return quick_disc.absolute(path)


def _pair(value: str, option: str) -> tuple[str, str]:
    """``NAME=VALUE``, split at its first "="."""
    name, separator, rest = value.partition("=")
    if not separator or not name:
        raise _Unusable(
            tr("{option} attend « nom=valeur », pas « {value} »").format(option=option, value=value)
        )
    return name, rest


def _menu_file(project: Project, value: str) -> tuple[str, Path]:
    """``[MENU=]FILE``: the part before an "=" is a menu only if one is so named (a path may hold
    "=").
    """
    at = value.find("=")
    while at >= 0:
        if quick_disc.find_menus(project, value[:at]):
            return value[:at], _file(value[at + 1 :])
        at = value.find("=", at + 1)
    if "=" in value and not Path(value).is_file():
        menu = value.partition("=")[0]
        raise _Unusable(
            tr("aucun menu « {name} » : la commande templates les nomme").format(name=menu)
        )
    return "", _file(value)


def _menu_seconds(project: Project, value: str, option: str) -> tuple[str, int]:
    """``[MENU=]SECONDS`` of ``--menu-length``, ``--fade-in`` or ``--fade-out``, in ms. A number
    holds no "=": what comes before the last one names the menu.
    """
    name, separator, number = value.rpartition("=")
    if separator and not quick_disc.find_menus(project, name):
        raise _Unusable(
            tr("aucun menu « {name} » : la commande templates les nomme").format(name=name)
        )
    try:
        seconds = float(number.replace(",", "."))
    except ValueError:
        seconds = math.nan
    if option == "--menu-length":  # 0 is automatic
        if not (seconds == 0 or 1 <= seconds <= CLIP_MS_MAX / 1000):
            raise _Unusable(
                tr(
                    "--menu-length attend de 1 à 3600 secondes, ou 0 (automatique), pas « {value} »"
                ).format(value=value)
            )
    elif not 0 <= seconds <= FADE_MS_MAX / 1000:  # NaN is out of every range
        raise _Unusable(
            tr("{option} attend de 0 à 60 secondes, pas « {value} »").format(
                option=option, value=value
            )
        )
    return name, round(seconds * 1000)


def _subtitles(args: argparse.Namespace, videos: list[Path]) -> dict[Path, list[Path]]:
    """``--subtitles VIDEO=FILE``."""
    return _of_videos("--subtitles", args.subtitles, videos)


def _chapter_files(args: argparse.Namespace, videos: list[Path]) -> dict[Path, Path]:
    """``--chapters VIDEO=FILE``: one file for a video."""
    found = _of_videos("--chapters", args.chapters, videos)
    for video, files in found.items():
        if len(files) > 1:
            raise _Unusable(
                tr("--chapters : un seul fichier par vidéo, pas plusieurs pour « {video} »").format(
                    video=video.name
                )
            )
    return {video: files[0] for video, files in found.items()}


def _chapters(
    files: Mapping[Path, Path], analyses: Sequence[Analysis]
) -> tuple[dict[Path, tuple[Chapter, ...]], list[str]]:
    """The chapters that the files of ``--chapters`` give to their videos, and what to say of
    the instants left out; :class:`~bdstyler.core.chapter_files.ChapterFileError` for a file that
    gives none.
    """
    chapters: dict[Path, tuple[Chapter, ...]] = {}
    notes: list[str] = []
    for analysis in analyses:
        path = files.get(analysis.path)
        if path is None:
            continue
        imported = import_chapters(path, analysis.info, analysis.path.name)
        chapters[analysis.path] = imported.chapters
        if imported.beyond or imported.repeated:
            notes.append(
                tr("{what} : {value}").format(what=analysis.path.name, value=summary(imported))
            )
    return chapters, notes


def _of_videos(option: str, values: Sequence[str], videos: list[Path]) -> dict[Path, list[Path]]:
    """The ``VIDEO=FILE`` values of ``option``, the video being one of ``videos``: a path of the
    video, or its file name when only one of the videos has it.
    """
    found: dict[Path, list[Path]] = {}
    for value in values:
        at = value.find("=")
        while at >= 0:
            name = value[:at]
            matches = [video for video in videos if video == _file(name)]
            matches = matches or [video for video in videos if video.name == name]
            if len(set(matches)) == 1:
                found.setdefault(matches[0], []).append(_file(value[at + 1 :]))
                break
            at = value.find("=", at + 1)
        else:
            raise _Unusable(
                tr(
                    "{option} attend « vidéo=fichier », la vidéo étant une de celles données : "
                    "« {value} »"
                ).format(option=option, value=value)
            )
    return found


def _analyses(videos: list[Path]) -> list[Analysis]:
    """The analyses of the videos; :class:`_Unusable` if one cannot be, or has no picture."""
    progress = _Progress(sys.stderr)
    analyses = []
    for number, video in enumerate(videos):
        progress(tr("Analyse de {file}").format(file=video.name), number / len(videos))
        analyses.append(analyze(video))
    errors = [_refusal(a) for a in analyses if a.info is None or not _moving(a.info)]
    if errors:
        raise _Unusable("\n".join([tr("des vidéos ne peuvent pas être prises :"), *errors]))
    return analyses


def _refusal(analysis: Analysis) -> str:
    """Why ``analysis`` cannot fill a video slot."""
    info = analysis.info
    if info is None:
        error = analysis.error
    elif info.video is not None and info.duration_ms <= 0 and info.container in _MAY_LACK_DURATION:
        error = tr("durée inconnue")
    else:
        return tr("{file} : ce n'est pas une vidéo").format(file=analysis.path.name)
    return tr("{file} : {error}").format(file=analysis.path.name, error=error)


def _moving(info: MediaInfo) -> bool:
    """Whether the file holds a video: not a sound only, nor a picture ("png_pipe", "image2",
    "gif", or a still AVIF, which lasts no time).
    """
    container = info.container or ""
    if info.video is None or container in ("image2", "gif", "apng") or container.endswith("_pipe"):
        return False
    return info.duration_ms > 0


def _report_new(
    args: argparse.Namespace,
    target: Path,
    template: Template | UserTemplate,
    project: Project,
    filled: list[tuple[Title, Path]],
    *,
    removed: int,
    chapters: int,
    warnings: list[str],
    errors: Sequence[str],
    reordered: bool,
) -> None:
    if args.json:
        _print_json(
            {
                "project": str(target),
                "template": {"key": template.key, "name": template.name},
                "name": project.name,
                "titles": [{"name": title.name, "video": str(video)} for title, video in filled],
                "removed_slots": removed,
                "removed_chapter_buttons": chapters,
                "frame_rate": project.disc.frame_rate.label,
                "warnings": warnings,
                "errors": list(errors),
            }
        )
        return
    name, key = _printable(template.name), _printable(template.key)
    print(tr("Modèle : « {name} » ({key})").format(name=name, key=key))
    for title, video in filled:
        value = tr("{what} : {value}").format(
            what=tr("« {text} »").format(text=_printable(title.name)),
            value=_printable(video.name),
        )
        print(value)
    if reordered:
        print(
            tr(
                "Les vidéos sont placées dans l'ordre de leurs noms, pas dans celui de la ligne de "
                "commande (--keep-order garde celui-ci)."
            )
        )
    if removed:
        print(
            trn(
                "{count} emplacement non rempli retiré, avec les boutons qui y menaient.",
                "{count} emplacements non remplis retirés, avec les boutons qui y menaient.",
                removed,
            ).format(count=removed)
        )
    if chapters:
        print(
            trn(
                "{count} bouton de chapitre retiré : son chapitre n'existe pas.",
                "{count} boutons de chapitre retirés : leurs chapitres n'existent pas.",
                chapters,
            ).format(count=chapters)
        )
    print(tr("Cadence du disque : {rate}").format(rate=project.disc.frame_rate.label))
    for warning in warnings:
        print(tr("Avertissement : {warning}").format(warning=_printable(warning)))
    for error in errors:
        warning = tr("le projet ne peut pas encore être compilé : {error}").format(
            error=_printable(error)
        )
        print(tr("Avertissement : {warning}").format(warning=warning))
    print(tr("Projet enregistré : {path}").format(path=target))


# --------------------------------------------------------------------------- #
# import-dvdstyler
# --------------------------------------------------------------------------- #
def _import_dvdstyler(args: argparse.Namespace) -> int:
    _use_language(args.language)
    source = quick_disc.absolute(args.source)
    target = quick_disc.absolute(args.out)
    _check_new_project(target, [], args)
    try:
        imported = dvdstyler_import.import_dvdstyler(source)
    except dvdstyler_import.DvdStylerError as exc:
        raise _Unusable(tr("« {path} » : {error}").format(path=source, error=exc)) from exc
    if imported.is_empty:
        _report_import(args, None, imported)
        return PROBLEMS
    progress = _Progress(sys.stderr)
    videos = dvdstyler_import.video_paths(imported.project)
    analyses = []
    for number, video in enumerate(videos):
        progress(tr("Analyse de {file}").format(file=video.name), number / len(videos))
        analyses.append(analyze(video))
    dvdstyler_import.apply_analyses(imported, analyses)
    try:
        save_project(imported.project, target)
    except (OSError, UnicodeError) as exc:
        raise _Unusable(
            tr("impossible d'écrire « {path} » : {error}").format(path=target, error=exc)
        ) from exc
    _report_import(args, target, imported)
    return SUCCESS


def _report_import(
    args: argparse.Namespace, target: Path | None, imported: dvdstyler_import.DvdStylerImport
) -> None:
    """What was imported into ``target`` (``None``: nothing was written) and the notes."""
    project = imported.project
    if args.json:
        _print_json(
            {
                "project": None if target is None else str(target),
                "source": str(imported.source),
                "titles": [
                    {"name": title.name, "video": str(title.source_path or "")}
                    for title in project.titles
                ],
                "menus": [menu.name for menu in project.menus],
                "notes": imported.notes,
            }
        )
        return
    if target is None:
        print(tr("Rien à importer : ni vidéo ni menu."))
    else:
        titles, menus = len(project.titles), len(project.menus)
        print(trn("{count} vidéo", "{count} vidéos", titles).format(count=titles))
        print(trn("{count} menu", "{count} menus", menus).format(count=menus))
    for note in imported.notes:
        print(tr("Remarque : {note}").format(note=_printable(note)))
    if target is not None:
        print(
            tr(
                "L'importation de DVDStyler est expérimentale : vérifiez les menus, les boutons "
                "et la navigation avant de graver."
            )
        )
        print(tr("Projet enregistré : {path}").format(path=target))


# --------------------------------------------------------------------------- #
# burn
# --------------------------------------------------------------------------- #
def _burn(args: argparse.Namespace) -> int:
    backend = burning.backend()
    if args.list_drives:
        return _list_drives(backend)
    if args.saved_settings:
        _use_saved_burn_settings(args)
    if args.verify_only:
        _refuse_with_verify_only(args)
    image: Path | None = args.image
    if image is None:
        raise _Unusable(tr("aucune image à graver n'est donnée"))
    folder = image.is_dir()
    if folder:
        _accept_folder(args, image)
    elif not image.is_file():
        raise _Unusable(tr("l'image « {path} » est introuvable").format(path=image))
    if args.verify_only:
        return _verify_only(args, backend, image)
    copies = _copies(args.copies)
    if args.system_tool:
        if args.copies is not None:
            raise _Unusable(
                tr(
                    "--copies est incompatible avec --system-tool : l'outil du système grave "
                    "un disque à la fois"
                )
            )
        return _hand_over(image)
    speed, factor = _speed(args.speed)
    #: the speed of the last burn of the window, asked only of a disc that offers it
    saved = args.preferences.burn_speed if args.saved_settings and args.speed is None else None
    if backend is None:
        print(
            tr("Erreur : {error}").format(
                error=tr(
                    "BDStyler ne grave pas lui-même sur ce système : --system-tool ouvre "
                    "l'outil de gravure du système."
                )
            )
        )
        return PROBLEMS
    version = disc_version(image)
    drive, disc = _drive_to_burn(backend, args.drive, version, _least_size(image))
    print(tr("Graveur : {drive}").format(drive=drive.label))
    # what the disc is decides what comes next: said, then waited for, as the burn would
    if disc is not None and disc.state is DiscState.NOT_READY:
        print(tr("Disque : {disc}").format(disc=disc.describe()), flush=True)
        disc = _disc_once_looked_at(backend, drive, disc)
    if disc is not None:
        print(tr("Disque : {disc}").format(disc=disc.describe()))
    if saved is not None:
        speed = _saved_speed(saved, disc)
    if folder:
        print(tr("Dossier : {name}").format(name=folder_name(image)))
        refusal = _folder_refusal(image, disc)
        if refusal:  # before the image is written: it takes minutes, and a whole disc of room
            print(tr("Erreur : {error}").format(error=refusal))
            return PROBLEMS
    else:
        print(
            tr("Image : {name} ({size})").format(
                name=image.name, size=format_size(image.stat().st_size, 2)
            )
        )
    if copies > 1 and disc is not None and disc.state is DiscState.UNKNOWN:
        print(
            tr("Erreur : {error}").format(
                error=tr(
                    "Ce système ne laisse pas BDStyler regarder le disque du graveur : il ne "
                    "peut pas voir que le disque a été changé entre deux copies. Gravez une "
                    "copie à la fois."
                )
            )
        )
        return PROBLEMS
    if disc is not None and disc.erases and not args.overwrite:
        print(tr("Erreur : {error}").format(error=_overwrite_needed()))
        return PROBLEMS
    if disc is not None and disc.ready:  # a disc that cannot be burned is not advised about
        _say_mismatch(version, disc)
    options = BurnOptions(
        speed=speed,
        factor=factor,
        verify=not args.no_verify,
        eject=not args.no_eject,
        overwrite=args.overwrite,
    )
    if copies > 1 and args.no_eject:
        print(
            tr(
                "Remarque : les disques sont éjectés entre les copies, pour être changés ; "
                "--no-eject ne vaut que pour la dernière."
            )
        )
    sys.stdout.flush()  # seen before the progress, even through a pipe
    first = disc.kind if disc is not None else ""
    if folder:
        return _burn_folder(image, backend, drive, options, copies, saved, first)
    return _CopySeries(backend, drive, image, options, copies, saved, first).run()


def _say_mismatch(version: str | None, disc: Disc) -> None:
    """Says that the image is made for the other family of discs (a Blu-ray disc on a DVD, which
    few players read, or an AVCHD disc on a Blu-ray): the burn goes on."""
    warning = disc_mismatch(version, disc.kind)
    if warning:
        print(tr("Avertissement : {warning}").format(warning=warning))


def _least_size(image: Path) -> int:
    """What the disc of ``image``, an image or a disc folder, must hold at least; 0 when that
    cannot be told (:func:`_folder_refusal` says why)."""
    if not image.is_dir():
        return image.stat().st_size
    try:
        return least_image_size(image)
    except ToolError:
        return 0


def _saved_speed(wanted: int, disc: Disc | None) -> int | None:
    """The speed of ``--saved-settings`` for ``disc``: the one of the last burn of the burn window
    if the disc offers it, otherwise the automatic one (``None``), as that window does; says which.
    """
    if disc is not None and wanted in disc.speeds:
        said = format_speed(wanted, disc.kind)
        print(tr("Vitesse de la dernière gravure : {speed}").format(speed=said))
        return wanted
    if disc is not None and disc.ready:  # otherwise, nothing is known of what it offers
        # no multiple: that of the disc of the last burn may be another (Blu-ray, DVD)
        print(
            tr(
                "La vitesse de la dernière gravure n'est pas proposée pour ce disque : la vitesse "
                "automatique est prise."
            )
        )
    return None


def _use_saved_burn_settings(args: argparse.Namespace) -> None:
    """``--saved-settings``: the drive and the ejection of the last burn of the burn window,
    where the command line does not say otherwise (its speed is taken by :func:`_burn`).
    """
    if args.system_tool:
        raise _Unusable(
            tr(
                "--saved-settings est incompatible avec --system-tool : l'outil du système a ses "
                "propres réglages"
            )
        )
    preferences: Settings = args.preferences
    if preferences.burn_drive is None:
        print(
            tr(
                "Remarque : aucune gravure n'a encore été faite dans BDStyler, ses réglages par "
                "défaut sont pris."
            )
        )
    if args.drive is None:
        args.drive = preferences.burn_drive
    args.no_eject = args.no_eject or not preferences.burn_eject


def _accept_folder(args: argparse.Namespace, folder: Path) -> None:
    """A folder is burned through an image of it, which only a disc folder can give."""
    if args.verify_only:
        raise _Unusable(
            tr(
                "--verify-only compare un disque avec une image ISO : « {path} » est un dossier"
            ).format(path=folder)
        )
    problem = folder_problem(folder)
    if problem:
        raise _Unusable(problem)


def _folder_refusal(folder: Path, disc: Disc | None) -> str:
    """Why the disc in the drive cannot take the image of ``folder``, said before the image is
    made, from the least that it takes (the burn compares the real size once it is written);
    empty: nothing is refused yet. A disc that could not be looked at is not judged."""
    if disc is None:
        return ""
    try:
        return disc.obstacle(least_image_size(folder)) or ""
    except ToolError as exc:  # the folder cannot be read
        return str(exc)


def _burn_folder(
    folder: Path,
    backend: Backend,
    drive: Drive,
    options: BurnOptions,
    copies: int,
    saved: int | None,
    first: str = "",
) -> int:
    """Burns the disc folder: its image is written once, whatever the number of copies, and
    erased at the end — a burn that fails or that Ctrl+C stops, included. ``first``: the kind of
    the disc in the drive."""
    temporary = TemporaryImage(folder)
    try:
        image, code = _make_image(temporary.build)
        if image is None:
            return code
        print(
            tr("Image temporaire : {name} ({size})").format(
                name=image.name, size=format_size(image.stat().st_size, 2)
            )
        )
        sys.stdout.flush()  # seen before the progress, even through a pipe
        return _CopySeries(backend, drive, image, options, copies, saved, first).run()
    finally:
        left = temporary.remove()
        if left:
            print(left_message(left))


def _make_image(build: Callable[[TaskContext], Path]) -> tuple[Path | None, int]:
    """Runs ``build``, which writes the image of a disc folder, with its progress and Ctrl+C:
    the image, or ``None`` and the return code of the command."""
    stop = threading.Event()
    context = TaskContext(progress=_Progress(sys.stderr), cancel=stop.is_set)
    try:
        with _stopped_by_ctrl_c(stop):
            return build(context), SUCCESS
    except (OperationCancelled, KeyboardInterrupt):  # nothing was written to a disc yet
        print(BurnCancelled(written=False).describe())
        return None, INTERRUPTED
    except ToolError as exc:
        print(tr("Erreur : {error}").format(error=exc))
        return None, PROBLEMS


def _overwrite_needed() -> str:
    return tr(
        "Le disque du graveur contient des données : ajoutez --overwrite pour les effacer et "
        "graver."
    )


def _copies(text: str | None) -> int:
    """``--copies``: how many discs, from 1 to :data:`MAX_COPIES`; one by default."""
    if text is None:
        return 1
    try:
        count = int(text.strip())
    except ValueError:
        count = 0
    if not 1 <= count <= MAX_COPIES:
        raise _Unusable(
            tr("nombre de copies « {copies} » incompris : un entier de 1 à {maximum}").format(
                copies=text, maximum=MAX_COPIES
            )
        )
    return count


class _CopySeries:
    """The discs of one ``burn``, all burned from the same image on the same drive.

    A disc is ejected once it is burned — what ``--no-eject`` asks is kept for the last one —,
    and the next one is awaited by looking at the drive again and again: the disc that was just
    burned, put back at once, is not taken for it (:class:`~bdstyler.burn.job.MediaChange`: a
    disc is another only once the drive was seen empty, or read another media id). Nothing
    limits the wait but Ctrl+C. Every end that is not the last copy says how many discs were
    burned.
    """

    def __init__(
        self,
        backend: Backend,
        drive: Drive,
        image: Path,
        options: BurnOptions,
        copies: int,
        saved: int | None = None,
        first: str = "",
    ) -> None:
        self._backend = backend
        self._drive = drive
        self._image = image
        #: The kind of the disc of the first copy, and the version of the disc of the image: the
        #: further copies are burned on discs of the family of one of them (:meth:`_wrong_family`).
        self._first = first
        self._version = disc_version(image)
        #: Those of the first disc; ``saved``: the speed of the burn window, asked of each disc
        #: that offers it (:func:`_saved_speed`).
        self._options = options
        self._copies = copies
        self._saved = saved
        #: Discs that were burned, and closed; seconds that they took.
        self._burned = 0
        self._seconds = 0.0

    def run(self) -> int:
        """Burns the discs; returns the return code of the command."""
        stop = threading.Event()
        try:
            with _stopped_by_ctrl_c(stop):
                code = self._burn_all(stop)
        except BurnCancelled as exc:
            print(exc.describe())
            code = INTERRUPTED
        except BurnError as exc:
            print(tr("Erreur : {error}").format(error=exc))
            code = PROBLEMS
        except KeyboardInterrupt:  # a second Ctrl+C: the burn closed what it could, then gave way
            print(tr("Gravure interrompue."))
            code = INTERRUPTED
        if self._copies > 1:
            if code == SUCCESS:
                print(
                    trn("{count} copie gravée.", "{count} copies gravées.", self._copies).format(
                        count=self._copies
                    )
                )
                print(format_duration(self._seconds))
            else:
                print(
                    tr("Copies gravées : {done} sur {total}").format(
                        done=self._burned, total=self._copies
                    )
                )
        return code

    def _burn_all(self, stop: threading.Event) -> int:
        report: BurnReport | None = None
        for number in range(1, self._copies + 1):
            disc = None if report is None else self._await_next(number, report, stop)
            if self._copies > 1:
                print(tr("Copie {number} sur {total}.").format(number=number, total=self._copies))
            if disc is not None:  # the first disc was looked at, and said, by the command
                print(tr("Disque : {disc}").format(disc=disc.describe()))
                _say_mismatch(self._version, disc)
                if disc.erases and not self._options.overwrite:
                    raise BurnError(_overwrite_needed())
                if self._saved is not None:
                    speed = _saved_speed(self._saved, disc)
                    self._options = dataclasses.replace(self._options, speed=speed)
            last = number == self._copies
            options = self._options if last else dataclasses.replace(self._options, eject=True)
            context = TaskContext(progress=_BurnProgress(sys.stderr), cancel=stop.is_set)
            report = self._backend.burn(self._image, self._drive, options, context)
            print(report.summary())
            print(report.duration())
            if not report.closed:
                return PROBLEMS
            self._burned += 1
            self._seconds += report.total_seconds
        return SUCCESS

    def _await_next(self, number: int, burned: BurnReport, stop: threading.Event) -> Disc:
        """Waits, as long as it takes, until the drive holds the disc of copy ``number``."""
        if burned.ejected:
            prompt = tr("Insérez le disque suivant (copie {number} sur {total}).")
        else:
            prompt = tr(
                "Le graveur n'a pas ouvert son tiroir : retirez le disque gravé, puis insérez "
                "le disque suivant (copie {number} sur {total})."
            )
        print(prompt.format(number=number, total=self._copies), flush=True)
        media = MediaChange(burned.media_id)
        told: str | None = None  # what was said of the last look: it is said once
        failures = 0
        while True:
            reason: str | None
            try:
                disc = self._backend.disc(self._drive)
            except BurnError as exc:
                failures += 1
                if failures >= _LOOK_ATTEMPTS:
                    raise
                reason = str(exc)
            else:
                failures = 0
                if not next_disc_ok(disc, media):
                    reason = why_not_next(disc)
                elif not (reason := self._wrong_family(disc)):
                    return disc
            if reason is not None and reason != told:
                print(reason, flush=True)
            told = reason
            if stop.wait(_WAIT_SECONDS):  # Ctrl+C
                raise BurnCancelled(written=False)

    def _wrong_family(self, disc: Disc) -> str:
        """Why a blank or rewritable disc is not taken as the next one, when its family is neither
        the one that the image is made for nor the one that the first copy was burned on (a DVD
        put in among the Blu-ray discs): another is awaited; empty: it is taken."""
        family = disc_family(disc.kind)
        wanted = (disc_family(self._first), image_family(self._version))
        if family and any(wanted) and family not in wanted:
            return tr(
                "Les copies se font sur des disques {family}, comme la première : retirez ce "
                "{kind} et insérez le suivant."
            ).format(family=wanted[0] or wanted[1], kind=disc.kind)
        return ""


def _refuse_with_verify_only(args: argparse.Namespace) -> None:
    """``--verify-only`` only reads a disc: what a burn asks of it makes no sense."""
    refused = [
        option
        for option, given in (
            ("--speed", args.speed is not None),
            ("--overwrite", args.overwrite),
            ("--no-verify", args.no_verify),
            ("--copies", args.copies is not None),
            ("--system-tool", args.system_tool),
        )
        if given
    ]
    if refused:
        raise _Unusable(
            trn(
                "option incompatible avec --verify-only : {options}",
                "options incompatibles avec --verify-only : {options}",
                len(refused),
            ).format(options=join_list(refused))
        )


def _verify_only(args: argparse.Namespace, backend: Backend | None, image: Path) -> int:
    """``--verify-only``: the disc of the drive is read and compared with the image; nothing is
    written."""
    if backend is None:
        print(
            tr("Erreur : {error}").format(
                error=tr("BDStyler ne relit pas de disque lui-même sur ce système.")
            )
        )
        return PROBLEMS
    drive = _drive_to_verify(backend, args.drive, disc_version(image), image.stat().st_size)
    print(tr("Graveur : {drive}").format(drive=drive.label))
    print(
        tr("Image : {name} ({size})").format(
            name=image.name, size=format_size(image.stat().st_size, 2)
        )
    )
    sys.stdout.flush()  # seen before the progress, even through a pipe
    stop = threading.Event()
    context = TaskContext(progress=_BurnProgress(sys.stderr), cancel=stop.is_set)
    try:
        with _stopped_by_ctrl_c(stop):
            report = backend.verify(image, drive, context, eject=not args.no_eject)
    except BurnCancelled as exc:
        print(exc.describe())
        return INTERRUPTED
    except BurnError as exc:
        print(tr("Erreur : {error}").format(error=exc))
        return PROBLEMS
    except KeyboardInterrupt:  # a second Ctrl+C: nothing was written, there is nothing to close
        print(VerifyCancelled().describe())
        return INTERRUPTED
    print(report.summary())
    print(report.duration())
    return SUCCESS


def _hand_over(image: Path) -> int:
    """``--system-tool``: the burning tool of the system is opened on the image. A disc folder
    is imaged first, beside it, and the image is kept: the tool goes on reading it after
    BDStyler has returned."""
    tool = find_burn_tool()
    if tool is None:
        print(tr("Erreur : {error}").format(error=missing_tool_hint()))
        return PROBLEMS
    folder = image.is_dir()
    if folder:
        made, code = _make_image(
            lambda context: build_kept_image(image, folder_path(image).parent, context)
        )
        if made is None:
            return code
        image = made
    try:
        start_burn(tool, image)
    except BurnError as exc:
        print(tr("Erreur : {error}").format(error=exc))
        if folder:
            remove_all([image])  # it served no one
        return PROBLEMS
    print(handed_over(tool))
    if folder:
        print(
            tr(
                "L'image « {path} » reste à côté du dossier : BDStyler ne sait pas quand l'outil "
                "a fini de la lire, effacez-la une fois le disque gravé."
            ).format(path=image)
        )
    return SUCCESS


def _list_drives(backend: Backend | None) -> int:
    drives = [] if backend is None else backend.drives()
    if backend is None or not drives:
        print(tr("Aucun graveur n'a été trouvé."))
        return SUCCESS
    for drive in drives:
        try:
            state = backend.disc(drive).describe()
        except BurnError as exc:
            state = str(exc)
        print(tr("{drive} : {state}").format(drive=drive.label, state=state))
    return SUCCESS


def _speed(text: str | None) -> tuple[int | None, float | None]:
    """``--speed``: the speed (thousands of bytes per second) and the multiple of the nominal
    speed of the disc; both ``None``: the careful speed of BDStyler. "max" is a speed; a multiple
    stays one until the disc is known, for a DVD and a Blu-ray disc do not count it alike.
    """
    if text is None:
        return None, None
    if text.strip().lower() == "max":
        return FASTEST_KBPS, None
    try:
        factor = float(text.strip().rstrip("xX×").replace(",", "."))
    except ValueError:
        factor = 0.0
    if not 0.5 <= factor <= 64:
        raise _Unusable(
            tr("vitesse « {speed} » incomprise : un multiple (2, 4, 6…) ou « max »").format(
                speed=text
            )
        )
    return None, factor


def _drive_to_burn(
    backend: Backend, wanted: str | None, version: str | None = None, size: int = 0
) -> tuple[Drive, Disc | None]:
    """The drive to burn with, and its disc when it could be looked at: the one that
    ``--drive`` names, otherwise the drive with the best disc to burn — one that the image
    (``size`` bytes at least) fits on, then one of the family that the image is made for
    (``version``, :func:`~bdstyler.burn.image_kind.disc_version`: a Blu-ray disc is not burned
    on a DVD while a Blu-ray disc waits in another drive), then one that erases nothing, the
    first of them —, otherwise the first drive.
    """

    def suits(disc: Disc) -> bool:  # a disc to erase does not end the wait for a blank one
        fits = disc.ready and disc.obstacle(size) is None and not disc.erases
        return fits and not disc_mismatch(version, disc.kind)

    candidates = _awaited(backend, _candidate_drives(backend, wanted), suits)
    ready = [(drive, disc) for drive, disc in candidates if disc is not None and disc.ready]
    if not ready:
        return candidates[0]
    return min(
        ready,
        key=lambda found: (
            found[1].obstacle(size) is not None,
            bool(disc_mismatch(version, found[1].kind)),
            found[1].erases,
        ),
    )


#: What a drive that holds a disc written before shows: a BD-R that is closed, a BD-RE with data.
_WRITTEN = (DiscState.NOT_BLANK, DiscState.OVERWRITABLE)


def _drive_to_verify(
    backend: Backend, wanted: str | None, version: str | None = None, size: int = 0
) -> Drive:
    """The drive whose disc is checked: the one that ``--drive`` names, otherwise the one with a
    written disc that can be the copy of the image — not a pressed DVD, large enough when the
    drive tells its size, of the family that the image is made for (``version``) —, the first of
    them; otherwise the written disc that comes closest, and without any the first drive (the
    check says what is wrong with its disc, or that the system cannot read it)."""

    def suits(disc: Disc) -> bool:
        written = disc.state in _WRITTEN and not (disc.reserved or disc.pressed)
        return written and not 0 < disc.capacity < size and not disc_mismatch(version, disc.kind)

    candidates = _awaited(backend, _candidate_drives(backend, wanted), suits)
    written = [
        (drive, disc)
        for drive, disc in candidates
        # a reserved DVD-R holds nothing: a burn was stopped before it wrote
        if disc is not None and disc.state in _WRITTEN and not disc.reserved
    ]
    if not written:
        return candidates[0][0]
    return min(
        written,
        key=lambda found: (
            found[1].pressed,
            0 < found[1].capacity < size,
            bool(disc_mismatch(version, found[1].kind)),
        ),
    )[0]


def _awaited(
    backend: Backend,
    candidates: list[tuple[Drive, Disc | None]],
    suits: Callable[[Disc], bool],
) -> list[tuple[Drive, Disc | None]]:
    """``candidates``; when there are several drives and no disc seen suits, the discs that
    drives are still looking at are waited for first: a Blu-ray disc that loads is not passed
    over for a blank DVD. A single drive is waited for later, whatever it holds."""
    if len(candidates) < 2 or any(disc is not None and suits(disc) for _, disc in candidates):
        return candidates
    looked = []
    for drive, disc in candidates:
        if disc is not None and disc.state is DiscState.NOT_READY:
            said = tr("En attente de {drive} : le graveur examine son disque…")
            print(said.format(drive=drive.label), flush=True)
            disc = _disc_once_looked_at(backend, drive, disc)
        looked.append((drive, disc))
    return looked


def _candidate_drives(backend: Backend, wanted: str | None) -> list[tuple[Drive, Disc | None]]:
    """The drives that a command may use, each with its disc when it could be looked at: the one
    that ``--drive`` names, otherwise all of them."""
    drives = backend.drives()
    if not drives:
        raise _Unusable(tr("aucun graveur n'a été trouvé"))
    if wanted is None:
        return [(drive, _disc(backend, drive)) for drive in drives]
    for drive in drives:
        if drive.matches(wanted):
            return [(drive, _disc(backend, drive))]
    raise _Unusable(
        tr("aucun graveur « {name} » ; ceux de la machine : {drives}").format(
            name=wanted, drives=join_list([drive.label for drive in drives])
        )
    )


def _disc(backend: Backend, drive: Drive) -> Disc | None:
    try:
        return backend.disc(drive)
    except BurnError:
        return None  # the burn will say why


def _disc_once_looked_at(backend: Backend, drive: Drive, disc: Disc) -> Disc | None:
    """``disc``, which ``drive`` is still looking at, once it has done: it tells no speed until
    then. The burn itself waits as long before it gives up.
    """
    looked: Disc | None = disc
    since = time.monotonic()
    while looked is not None and looked.state is DiscState.NOT_READY:
        if time.monotonic() - since >= LOAD_PATIENCE:
            break
        time.sleep(0.5)
        looked = _disc(backend, drive)
    return looked


class _BurnProgress:
    """Writes the progress of a burn: a line at each new step, then every 5 % or every half
    minute — a burn says where it is several times a second, with the megabytes written."""

    STEP = 5
    EVERY_S = 30.0

    def __init__(self, stream: TextIO, clock: Callable[[], float] = time.monotonic) -> None:
        self._stream = stream
        self._clock = clock
        self._step: str | None = None
        self._percent = 0
        self._said_at = 0.0

    def __call__(self, message: str, fraction: float) -> None:
        percent = max(0, min(100, int(fraction * 100)))
        step = message.split(":", 1)[0]  # "Burning: 12 MB of 300 MB": the step is "Burning"
        now = self._clock()
        if (
            step == self._step
            and percent < self._percent + self.STEP
            and now - self._said_at < self.EVERY_S
            and fraction < 1.0
        ):
            return
        self._step, self._percent, self._said_at = step, percent, now
        shown = tr("{percent} %").format(percent=percent)
        print(f"{shown:>5}  {message}", file=self._stream, flush=True)


# --------------------------------------------------------------------------- #
# inspect
# --------------------------------------------------------------------------- #
def _inspect(args: argparse.Namespace) -> int:
    path: Path = args.disc
    project: Path | None = args.project
    expected: semantics.ExpectedDisc | None = None
    if project is None and (args.video_format is not None or args.frame_rate is not None):
        raise _Unusable(
            tr(
                "--video-format et --frame-rate disent ce que le projet demande : ils "
                "n'ont de sens qu'avec --project."
            )
        )
    if project is not None:
        if path.is_file():
            raise _Unusable(
                tr(
                    "--project demande un dossier de disque : d'une image ISO, seules les "
                    "structures UDF sont lues."
                )
            )
        expected = _expected(project, args.frame_rate, args.video_format)  # before the long reading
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


def _expected(
    path: Path, frame_rate: str | None = None, video_format: str | None = None
) -> semantics.ExpectedDisc:
    """What the project of ``path`` asks of its disc (with the video format and the frame rate
    that ``compile`` was given, if it was: the project is read as it was compiled).
    """
    try:
        return diagnosis.expectations(_load(path, frame_rate, video_format))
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
    text = json.dumps(value, ensure_ascii=False, indent=2, default=_plain)
    # written as escapes, those characters read the same
    print(_RAW_IN_JSON.sub(lambda found: f"\\u{ord(found[0]):04x}", text))


def _plain(value: object) -> object:
    """What ``json`` cannot write by itself: bytes in hexadecimal, dataclasses as objects."""
    if isinstance(value, (bytes, bytearray)):
        return value.hex()
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return dataclasses.asdict(value)
    raise TypeError(f"{type(value).__name__} cannot be written as JSON")


if __name__ == "__main__":
    raise SystemExit(main())
