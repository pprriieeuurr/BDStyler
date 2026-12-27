"""Diagnosis of a finished disc: the independent judges and libbluray, then a readable report.

What "Diagnose a disc…" (:mod:`bdstyler.gui.diagnosis_dialog`) and ``bdstyler-cli inspect``
(:mod:`bdstyler.cli`) share:

* a disc folder (the one that holds ``BDMV``, or ``BDMV`` itself) is read back by
  :mod:`bdstyler.diagnostics.bdparse`, then checked: against what a project asks if one is given
  (:func:`~bdstyler.diagnostics.semantics.check_disc`), otherwise its files with one another
  (:func:`~bdstyler.diagnostics.semantics.check_files`);
* an ISO image: its UDF structures (:mod:`bdstyler.diagnostics.udfcheck`);
* both: libbluray, the reference implementation for reading, opens them through ``ffprobe
  bluray:``, if ffprobe embeds it. It lists only the titles of at least 3 minutes, and reads the
  longest.

:func:`report` puts a diagnosis in words, section by section. None of this proves that a player
reads the disc: only a player does. :class:`~bdstyler.bdmv.PlanError`, which :func:`expectations`
raises, is re-exported: the interface knows this module, not ``bdmv``.
"""

from __future__ import annotations

import json
import re
import shutil
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from bdstyler.bdmv import PlanError, compile_project
from bdstyler.core.pipeline import format_duration
from bdstyler.diagnostics import bdparse, semantics, udfcheck
from bdstyler.diagnostics.expectations import expectations_from_plan
from bdstyler.diagnostics.popup import menu_clip_of
from bdstyler.encoders.runner import ProcessResult, run_process
from bdstyler.encoders.tools import TOOL_HINT
from bdstyler.i18n import current_language, format_size, join_list, tr, trn
from bdstyler.models import Project
from bdstyler.tasks import CancelCheck, TaskContext, ToolError

__all__ = [
    "LIBBLURAY_MINIMUM_S",
    "Diagnosis",
    "DiagnosisError",
    "Libbluray",
    "Line",
    "PlanError",
    "Section",
    "Stream",
    "diagnose",
    "disc_root",
    "expectations",
    "probe_libbluray",
    "report",
    "verdict",
]

#: libbluray lists only the PlayLists of at least this length (libavformat's ``bluray.c``).
LIBBLURAY_MINIMUM_S = 180
#: Runs a program as :func:`~bdstyler.encoders.runner.run_process` does (replaced in the tests).
Runner = Callable[..., ProcessResult]

_PROTOCOL = re.compile(r"^\s+bluray\s*$", re.MULTILINE)
_USABLE = re.compile(r"\b(\d+) usable playlists")
_PLAYLIST = re.compile(r"\bplaylist (\d{5})\.mpls \((\d+):(\d{2}):(\d{2})\)")
_PREFIX = re.compile(r"^\[bluray @ \w+\]\s*")
#: What ffprobe says of each stream of the longest title.
_ENTRIES = "stream=id,codec_type,codec_name,width,height:stream_tags=language"
#: ffprobe sometimes adds a stream of the null PID, which the disc does not have.
_PHANTOM = "0x1fff"


class DiagnosisError(Exception):
    """There is nothing to diagnose there; the message says why."""


# --------------------------------------------------------------------------- #
# libbluray
# --------------------------------------------------------------------------- #
@dataclass(frozen=True, slots=True)
class Stream:
    """A stream as ffprobe reads it through libbluray."""

    kind: str  # "video", "audio", "subtitle"…
    codec: str
    width: int | None = None
    height: int | None = None
    language: str | None = None


@dataclass(frozen=True, slots=True)
class Libbluray:
    """What libbluray made of a disc, through ``ffprobe bluray:``."""

    #: Why it was not tried (no ffprobe, or one built without libbluray); ``None``: tried.
    skipped: str | None = None
    #: libbluray opened the disc and listed its titles.
    opened: bool = False
    #: Titles listed (those of at least :data:`LIBBLURAY_MINIMUM_S`): PlayList, seconds.
    playlists: tuple[tuple[str, int], ...] = ()
    #: Streams of the longest title, which ffprobe reads.
    streams: tuple[Stream, ...] = ()
    #: What went wrong, in libbluray's words; ``None``: nothing.
    problem: str | None = None


def probe_libbluray(
    target: Path,
    *,
    ffprobe: str | None = None,
    cancel: CancelCheck | None = None,
    run: Runner = run_process,
) -> Libbluray:
    """libbluray on the disc folder or the image ``target``, through ``ffprobe bluray:``.

    ``ffprobe``: the executable (by default, the one of the PATH, where the Preferences place
    their folder). A disc without a title of 3 minutes or more is opened, but there is nothing
    more to read: this is not a problem.
    """
    executable = ffprobe if ffprobe is not None else shutil.which("ffprobe")
    if executable is None:
        return Libbluray(skipped=tr("ffprobe est introuvable ({hint})").format(hint=tr(TOOL_HINT)))
    protocols: list[str] = []
    try:
        run(
            [executable, "-hide_banner", "-protocols"],
            on_line=protocols.append,
            cancel=cancel,
            check=False,
        )
        if _PROTOCOL.search("\n".join(protocols)) is None:
            return Libbluray(skipped=tr("le ffprobe utilisé est construit sans libbluray"))
        out: list[str] = []
        done = run(
            [
                executable, "-hide_banner", "-v", "info", "-show_entries", _ENTRIES,
                "-of", "json", f"bluray:{target}",
            ],
            on_line=out.append,
            cancel=cancel,
            check=False,
            stderr_lines=1000,  # the titles listed, one line each
        )  # fmt: skip
    except ToolError as exc:  # ffprobe cannot be started
        return Libbluray(skipped=str(exc))
    log = done.stderr_tail.splitlines()
    usable = next((int(found.group(1)) for line in log if (found := _USABLE.search(line))), None)
    playlists = tuple(
        (name, int(hours) * 3600 + int(minutes) * 60 + int(seconds))
        for line in log
        for name, hours, minutes, seconds in _PLAYLIST.findall(line)
    )
    if done.returncode == 0:
        return Libbluray(opened=True, playlists=playlists, streams=_streams("\n".join(out)))
    if usable == 0:
        return Libbluray(opened=True)  # nothing of 3 minutes or more to read
    return Libbluray(opened=usable is not None, playlists=playlists, problem=_last_message(log))


def _streams(text: str) -> tuple[Stream, ...]:
    try:
        found = json.loads(text or "{}").get("streams", [])
    except (ValueError, AttributeError, RecursionError):
        return ()
    return tuple(
        Stream(
            kind=str(stream.get("codec_type", "")),
            codec=str(stream.get("codec_name", "")),
            width=stream.get("width"),
            height=stream.get("height"),
            language=(stream.get("tags") or {}).get("language"),
        )
        for stream in found
        if isinstance(stream, dict) and str(stream.get("id", "")).lower() != _PHANTOM
    )


def _last_message(log: Sequence[str]) -> str:
    """libbluray's last message, without ffprobe's prefix nor its final "<url>: I/O error"."""
    lines = [_PREFIX.sub("", line).strip() for line in log]
    lines = [line for line in lines if line and not line.startswith("bluray:")]
    return lines[-1] if lines else tr("aucun message")


# --------------------------------------------------------------------------- #
# Diagnosis
# --------------------------------------------------------------------------- #
@dataclass(frozen=True, slots=True)
class Diagnosis:
    """What the judges and libbluray found on a disc folder or an ISO image."""

    path: Path
    kind: Literal["folder", "image"]
    #: The folder read back (:func:`.bdparse.read_disc`); ``None``: an image, or unreadable.
    disc: Mapping[str, Any] | None = None
    #: Why the folder could not be read back; ``None``: it could.
    unreadable: str | None = None
    checks: tuple[semantics.Check, ...] = ()
    #: The checks compare the folder with what a project asks (otherwise its files only).
    compared: bool = False
    udf: udfcheck.UdfReport | None = None
    #: By default, libbluray was not tried.
    libbluray: Libbluray = Libbluray()

    @property
    def problems(self) -> list[str]:
        """Everything found wrong, in the words of the one who found it."""
        found = [] if self.unreadable is None else [self.unreadable]
        found += semantics.failures(self.checks)
        if self.udf is not None:
            found += self.udf.problems
        if self.libbluray.problem is not None:
            found.append(tr("libbluray : {problem}").format(problem=self.libbluray.problem))
        return found


def disc_root(path: Path) -> Path:
    """The folder that holds ``BDMV/``: ``path`` itself, or its parent if ``path`` is ``BDMV``."""
    candidates = (path, path.parent) if path.name.upper() == "BDMV" else (path,)
    for root in candidates:
        if (root / "BDMV" / "index.bdmv").is_file():
            return root
    raise DiagnosisError(
        tr("« {path} » n'est pas le dossier d'un disque : BDMV/index.bdmv est introuvable.").format(
            path=path
        )
    )


def expectations(project: Project) -> semantics.ExpectedDisc:
    """What ``project`` asks of its disc; :class:`~bdstyler.bdmv.PlanError` if it gives none."""
    return expectations_from_plan(compile_project(project))


def diagnose(
    path: Path,
    *,
    expected: semantics.ExpectedDisc | None = None,
    context: TaskContext | None = None,
    ffprobe: str | None = None,
    run: Runner = run_process,
) -> Diagnosis:
    """Diagnoses the disc folder or the ISO image ``path``.

    ``expected``: what a project asks of the folder (:func:`expectations`), which the checks then
    compare it with. Raises :class:`DiagnosisError` if there is nothing to diagnose there, and
    :class:`~bdstyler.tasks.OperationCancelled` if ``context`` asks for a stop.
    """
    context = TaskContext() if context is None else context
    if path.is_file():
        if expected is not None:
            raise DiagnosisError(
                tr(
                    "Comparer à un projet demande le dossier du disque : d'une image ISO, seules "
                    "les structures UDF sont lues."
                )
            )
        context.report(tr("Lecture des structures UDF…"), 0.0)
        try:
            udf = udfcheck.check_image(path)
        except OSError as exc:
            raise DiagnosisError(
                tr("« {path} » est illisible : {error}").format(path=path, error=exc)
            ) from exc
        context.report(tr("Ouverture par libbluray…"), 0.5)
        libbluray = probe_libbluray(path, ffprobe=ffprobe, cancel=context.cancel, run=run)
        return Diagnosis(path, "image", udf=udf, libbluray=libbluray)
    if not path.is_dir():
        raise DiagnosisError(tr("« {path} » est introuvable.").format(path=path))
    root = disc_root(path)
    reading = context.window(0.0, 0.9, tr("Lecture du disque…"))
    reading(0.0)
    disc: dict[str, Any] | None = None
    unreadable: str | None = None
    try:
        disc = bdparse.read_disc(
            root, progress=lambda read, total: reading(read / total if total else 1.0)
        )
    except (bdparse.ParseError, OSError) as exc:
        unreadable = str(exc)
    checks: list[semantics.Check] = []
    if disc is not None:
        checks = (
            semantics.check_files(disc)
            if expected is None
            else semantics.check_disc(expected, disc)
        )
    context.report(tr("Ouverture par libbluray…"), 0.9)
    libbluray = probe_libbluray(root, ffprobe=ffprobe, cancel=context.cancel, run=run)
    return Diagnosis(
        root,
        "folder",
        disc=disc,
        unreadable=unreadable,
        checks=tuple(checks),
        compared=expected is not None and disc is not None,
        libbluray=libbluray,
    )


# --------------------------------------------------------------------------- #
# Report
# --------------------------------------------------------------------------- #
@dataclass(frozen=True, slots=True)
class Line:
    """A line of a report."""

    text: str
    #: ``True``: verified; ``False``: a problem; ``None``: information.
    ok: bool | None = None


@dataclass(frozen=True, slots=True)
class Section:
    title: str
    lines: tuple[Line, ...]


def verdict(diagnosis: Diagnosis) -> str:
    """One sentence: how many problems were found."""
    count = len(diagnosis.problems)
    if not count:
        return tr("Aucun problème trouvé.")
    return trn("{count} problème trouvé.", "{count} problèmes trouvés.", count).format(count=count)


def report(diagnosis: Diagnosis) -> list[Section]:
    """The diagnosis in words: what the disc holds, what the judges verified, what libbluray
    made of it, what none of this proves, then the detail of the checks.
    """
    sections: list[Section] = []
    if diagnosis.kind == "folder":
        if diagnosis.disc is not None:
            sections.append(Section(tr("Contenu"), tuple(_contents(diagnosis.disc))))
        sections.append(Section(tr("Juges indépendants"), tuple(_judges(diagnosis))))
    elif diagnosis.udf is not None:
        sections.append(Section(tr("Image ISO"), tuple(_image(diagnosis.udf))))
    sections.append(Section("libbluray", tuple(_libbluray(diagnosis.libbluray))))
    limit = tr(
        "Ces contrôles vérifient la structure du disque ; seul un essai sur une platine prouve "
        "qu'elle le lit."
    )
    sections.append(Section(tr("Limites"), (Line(limit),)))
    details = [Line(check.text, check.ok) for check in diagnosis.checks]
    if diagnosis.udf is not None:
        details += [Line(text) for text in diagnosis.udf.lines]
    if details:
        if current_language() != "en":  # the judges write in English only
            details.insert(0, Line(tr("Les intitulés des contrôles sont en anglais.")))
        sections.append(Section(tr("Détail des contrôles"), tuple(details)))
    return sections


def _contents(disc: Mapping[str, Any]) -> Iterator[Line]:
    playbacks = [title.get("playback") for title in disc["index"]["titles"]]
    movies, menus = playbacks.count("movie"), playbacks.count("interactive")
    yield Line(
        tr("Index : {movies} et {menus}.").format(
            movies=trn("{count} film", "{count} films", movies).format(count=movies),
            menus=trn("{count} menu", "{count} menus", menus).format(count=menus),
        )
    )
    for name, playlist in disc["playlists"].items():
        yield Line(tr("{name}.mpls : {details}").format(name=name, details=_playlist(playlist)))
    streams = disc["streams"]
    size = sum(stream["bytes"] for stream in streams.values())
    yield Line(
        trn("{count} flux, {size} en tout.", "{count} flux, {size} en tout.", len(streams)).format(
            count=len(streams), size=format_size(size)
        )
    )


def _playlist(playlist: Mapping[str, Any]) -> str:
    """Duration, chapters and tracks of a PlayList (the stream table of its first item)."""
    items = playlist["items"]
    duration = format_duration(sum(item["duration_s"] for item in items))
    streams = items[0]["streams"] if items else []
    popup = menu_clip_of(playlist) is not None  # a menu over a movie, not a menu of the disc
    if not popup and any(stream["kind"] == "ig" for stream in streams):
        return tr("menu, {duration}").format(duration=duration)
    chapters = sum(1 for mark in playlist["marks"] if mark.get("type") == 1)
    audio = [_language(stream, 1) for stream in streams if stream["kind"] == "audio"]
    subtitles = [_language(stream, 0) for stream in streams if stream["kind"] == "pg"]
    parts = [
        duration,
        trn("{count} chapitre", "{count} chapitres", chapters).format(count=chapters),
        trn("{count} piste audio", "{count} pistes audio", len(audio)).format(count=len(audio))
        + _languages(audio),
        trn("{count} sous-titre", "{count} sous-titres", len(subtitles)).format(
            count=len(subtitles)
        )
        + _languages(subtitles),
    ]
    if popup:
        parts.append(tr("menu pop-up"))
    return ", ".join(parts)


def _language(stream: Mapping[str, Any], offset: int) -> str:
    """The language code of a stream's attributes (after the format byte of an audio stream)."""
    try:
        code = bytes.fromhex(stream.get("attr", ""))[offset : offset + 3]
    except ValueError:
        return ""
    return code.decode("ascii", "replace").strip("\0 ")


def _languages(codes: Sequence[str]) -> str:
    known = [code for code in codes if code]
    return f" ({', '.join(known)})" if known else ""


def _judges(diagnosis: Diagnosis) -> Iterator[Line]:
    if diagnosis.unreadable is not None:
        yield Line(
            tr("Le disque n'a pas pu être relu : {error}").format(error=diagnosis.unreadable),
            False,
        )
        return
    if diagnosis.compared:
        yield Line(
            tr(
                "Comparé au projet : titres, chapitres, menus, boutons et destinations, puis "
                "la cohérence des fichiers."
            )
        )
    else:
        yield Line(
            tr(
                "Sans projet : seule la cohérence des fichiers est contrôlée (longueurs, tables "
                "EP, paquets, CRC, copies BACKUP)."
            )
        )
    checks = diagnosis.checks
    passed = sum(1 for check in checks if check.ok)
    yield Line(
        trn(
            "{passed} contrôle réussi sur {total}.",
            "{passed} contrôles réussis sur {total}.",
            passed,
        ).format(passed=passed, total=len(checks)),
        passed == len(checks),
    )
    yield from (_failure(check.text) for check in checks if not check.ok)


def _failure(found: str) -> Line:
    """A failure, introduced in the language of the interface: what the judge found is in
    English, and a check that failed is worded as what it looked for.
    """
    return Line(tr("Vérification en échec : {check}").format(check=found), False)


def _image(udf: udfcheck.UdfReport) -> Iterator[Line]:
    if udf.revision is None:
        yield Line(tr("Aucune structure UDF lisible."), False)
    elif udf.revision == 0x0250 and udf.metadata_partition:
        yield Line(tr("UDF 2.50 avec une partition de métadonnées, comme sur un BD-ROM."), True)
    else:
        yield Line(
            tr(
                "UDF {revision}, {metadata} : BDStyler écrit UDF 2.50 avec une partition de "
                "métadonnées."
            ).format(
                revision=udfcheck.revision_text(udf.revision),
                metadata=tr("avec une partition de métadonnées")
                if udf.metadata_partition
                else tr("sans partition de métadonnées"),
            )
        )
    if udf.revision is not None and not udf.problems:
        yield Line(tr("Descripteurs intacts."), True)
    yield from (_failure(problem) for problem in udf.problems)


def _libbluray(found: Libbluray) -> Iterator[Line]:
    if found.skipped is not None:
        yield Line(tr("Non essayé : {reason}.").format(reason=found.skipped))
        return
    if found.problem is not None:
        yield Line(
            tr("libbluray n'ouvre pas le disque : {problem}").format(problem=found.problem), False
        )
        return
    if not found.opened:
        yield Line(tr("Non essayé."))
        return
    yield Line(tr("libbluray ouvre le disque."), True)
    if not found.playlists:
        yield Line(
            tr(
                "Aucun titre d'au moins 3 minutes : libbluray ne liste que ceux-là, il n'y a rien "
                "de plus à lire."
            )
        )
        return
    titles = join_list(
        f"{name}.mpls ({format_duration(seconds)})" for name, seconds in found.playlists
    )
    yield Line(tr("Titres d'au moins 3 minutes : {titles}.").format(titles=titles))
    if found.streams:
        streams = ", ".join(_stream(stream) for stream in found.streams)
        yield Line(tr("Le plus long se lit : {streams}.").format(streams=streams), True)


def _stream(stream: Stream) -> str:
    language = f" ({stream.language})" if stream.language else ""
    if stream.kind == "video":
        size = f" {stream.width}×{stream.height}" if stream.width and stream.height else ""
        return tr("vidéo {codec}").format(codec=stream.codec) + size
    if stream.kind == "audio":
        return tr("audio {codec}").format(codec=stream.codec) + language
    if stream.kind == "subtitle":
        return tr("sous-titres {codec}").format(codec=stream.codec) + language
    return f"{stream.kind} {stream.codec}".strip() + language
