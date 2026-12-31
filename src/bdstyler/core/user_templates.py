"""The templates that the user made: a ``.bdtemplate`` file each, to keep, reuse and share.

A template is a ZIP file holding ``template.json`` — its name, its description and a project in
which every title is an empty video slot — and, in ``assets/``, the pictures and musics that its
menus show and play. Videos, subtitles and chapters are not part of it; neither are the settings
of the disc, but its video format (the size of its menus) and the look of the subtitles
(:func:`template_project`).

A template received from someone else is untrusted: nothing in it is run, none of its files is
written but where BDStyler chooses and under names that BDStyler checks, its pictures and musics
must be what their names say (a "music" that is in fact a playlist would let ffmpeg read other
files), its sizes are limited, and only the compressions that BDStyler writes are read
(:func:`read_template`).

The templates of the user are kept in their own folder (:class:`TemplateStore`). A project made
from one refers to copies of its files, kept apart under names given by their content, so that
neither renaming nor deleting the template takes them away.

A template of the user may also keep some of them as links to files of this computer, so that a
project made from it reads them as they are then (a picture made anew for each disc, for
instance): the links are written beside the templates, never in them
(:mod:`bdstyler.core.template_links`), and the copy that the template holds stands for a file that
is not there. They are written after the template file: :class:`LinksError` says that only they
could not be.
"""

from __future__ import annotations

import contextlib
import copy
import hashlib
import json
import logging
import os
import re
import shutil
import stat
import tempfile
import zipfile
import zlib
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import IO, Any

from bdstyler.core import project_io, template_links
from bdstyler.core.locations import project_paths
from bdstyler.core.slots import automatic_moments
from bdstyler.core.templates import Variant
from bdstyler.core.video_format import apply_video_format
from bdstyler.encoders.ffprobe import ProbeError, probe_sound
from bdstyler.i18n import join_list, tr
from bdstyler.models import (
    BackgroundKind,
    Button,
    DiscSettings,
    ImageElement,
    Menu,
    Project,
    Title,
    VideoFormat,
    to_jsonable,
)
from bdstyler.tasks import BackendUnavailableError

from .. import __version__

__all__ = [
    "FILE_EXTENSION",
    "FORMAT_VERSION",
    "KEY_PREFIX",
    "LinksError",
    "TemplateContent",
    "TemplateError",
    "TemplateFile",
    "TemplateStore",
    "UserTemplate",
    "check_menu_file",
    "extract_template",
    "is_template_file",
    "name_key",
    "read_template",
    "suggested_file_name",
    "template_files",
    "template_project",
    "write_template",
]

_LOG = logging.getLogger(__name__)

FILE_EXTENSION = ".bdtemplate"
FORMAT_ID = "bdstyler-template"
#: Version of the format; a template of a later one is refused.
FORMAT_VERSION = 1
#: The keys of the templates of the user start with it (those of BDStyler never do).
KEY_PREFIX = "user:"
JSON_NAME = "template.json"

MAX_NAME = 100
MAX_DESCRIPTION = 1000
#: Largest numbers and sizes accepted: far beyond any menu, short of filling a disk.
MAX_ENTRIES = 200
MAX_JSON = 4 * 1024 * 1024
MAX_FILE = 256 * 1024 * 1024
MAX_TOTAL = 512 * 1024 * 1024

#: The files of a template: "assets/image1.png", "assets/music2.mp3".
_ASSET = re.compile(r"assets/(?P<kind>image|music)[1-9][0-9]{0,3}\.(?P<ext>[a-z0-9]{2,4})")
#: Formats stored as they are in the ZIP: compressing them again would save nothing.
_COMPRESSED = frozenset({"png", "jpg", "gif", "webp", "mp3", "m4a", "aac", "flac", "ogg", "wma"})
#: How the entries of a template may be compressed: as BDStyler writes them.
_METHODS = frozenset({zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED})
#: Names that Windows keeps for its devices, whatever the extension.
_RESERVED = frozenset(
    {"CON", "PRN", "AUX", "NUL"}
    | {f"{port}{number}" for port in ("COM", "LPT") for number in range(10)}
)
#: The number that an import adds to a name already taken: "Film (2)".
_NUMBER = re.compile(r" \(([0-9]+)\)\Z")
#: What a broken archive or file raises while it is read.
_BROKEN = (
    OSError,
    zipfile.BadZipFile,
    zlib.error,
    EOFError,
    NotImplementedError,  # a way of writing ZIP files that Python does not know
    RuntimeError,
    ValueError,  # text that is not UTF-8 or not JSON
    RecursionError,
)


class TemplateError(Exception):
    """A template that cannot be read or written; the message says why."""


class LinksError(TemplateError):
    """The template file was written, but what it links to could not be; the message says why."""


def is_template_file(path: Path) -> bool:
    """A file named like a template (its content is judged when it is read)."""
    return path.suffix.lower() == FILE_EXTENSION


def template_project(project: Project) -> Project:
    """What a template keeps of ``project`` (a copy): its menus, its titles as empty video slots,
    what they play when they end, what the disc starts with, and how its colors follow the
    variants of a template; of the settings of the disc, only its video format (the size of its
    menus) and the look of the subtitles. A video background becomes a solid color, and a picture
    that a background does not show is left out. So are the pop-up menus: their buttons are the
    tracks and the chapters of a video that the template does not have. A button that takes its
    picture at the moment made for that video takes it again from the next one.
    """
    kept = copy.deepcopy(project)
    for title in project.titles:
        for (menu_id, button_id), time in automatic_moments(project, title).items():
            menu = kept.get_menu(menu_id)
            button = menu.get_button(button_id) if menu is not None else None
            if button is not None and button.thumbnail_time_ms == time:
                button.thumbnail_time_ms = 0
    kept.name = ""  # a project made from it is named as usual
    kept.disc = DiscSettings(
        video_format=project.disc.video_format,
        subtitle_size=project.disc.subtitle_size,
        subtitle_color=project.disc.subtitle_color,
        subtitle_outline=project.disc.subtitle_outline,
        subtitle_margin=project.disc.subtitle_margin,
        subtitle_box=project.disc.subtitle_box,
        subtitle_font=project.disc.subtitle_font,
    )
    kept.titles = [
        Title(id=title.id, name=title.name, end_action=title.end_action) for title in kept.titles
    ]
    for menu in kept.menus:
        background = menu.background
        if background.kind is BackgroundKind.VIDEO:
            background.kind = BackgroundKind.COLOR
        background.video_path = None
        background.video_duration_ms = None
        if background.kind is not BackgroundKind.IMAGE:
            background.image_path = None
    return kept


def _map_files(project: Project, transform: Callable[[Path, str], Path]) -> None:
    """Replaces, in ``project`` itself, each file of its menus by ``transform(path, kind)``;
    ``kind``: "image" or "music". The pictures of a button (the one that its states share and
    those of each state) are images like the others.
    """
    for menu in project.menus:
        _map_menu_files(menu, transform)


def _map_menu_files(menu: Menu, transform: Callable[[Path, str], Path]) -> None:
    if menu.background.image_path is not None:
        menu.background.image_path = transform(menu.background.image_path, "image")
    for element in menu.elements:
        if isinstance(element, ImageElement) and element.path is not None:
            element.path = transform(element.path, "image")
        elif isinstance(element, Button):
            for carrier in element.style.image_carriers():
                if carrier.image_path is not None:
                    carrier.image_path = transform(carrier.image_path, "image")
    if menu.music is not None:
        menu.music.path = transform(menu.music.path, "music")


@dataclass(frozen=True, slots=True)
class TemplateFile:
    """A picture or a music that a template of a project copies."""

    path: Path
    kind: str  # "image" or "music"
    menus: tuple[str, ...]  # the names of the menus that use it, each once
    menu_count: int  # how many menus use it: two can bear the same name


def template_files(project: Project) -> list[TemplateFile]:
    """The pictures and musics that a template of ``project`` would copy, in the order of the
    menus.
    """
    found: dict[tuple[Path, str], dict[int, str]] = {}  # the menus, by their place
    for index, menu in enumerate(template_project(project).menus):

        def collect(path: Path, kind: str, place: int = index, name: str = menu.name) -> Path:
            found.setdefault((path, kind), {})[place] = name
            return path

        _map_menu_files(menu, collect)
    return [
        TemplateFile(path, kind, tuple(dict.fromkeys(menus.values())), len(menus))
        for (path, kind), menus in found.items()
    ]


def _files_of(project: Project) -> list[tuple[Path, str]]:
    found: list[tuple[Path, str]] = []

    def collect(path: Path, kind: str) -> Path:
        if (path, kind) not in found:
            found.append((path, kind))
        return path

    _map_files(project, collect)
    return found


# --------------------------------------------------------------------------- #
# What a file holds
# --------------------------------------------------------------------------- #
def _at(stream: IO[bytes], offset: int, size: int) -> bytes:
    stream.seek(offset)
    return stream.read(size)


def _image_format(stream: IO[bytes]) -> str | None:
    head = _at(stream, 0, 12)
    for magic, extension in (
        (b"\x89PNG\r\n\x1a\n", "png"),
        (b"\xff\xd8\xff", "jpg"),
        (b"GIF87a", "gif"),
        (b"GIF89a", "gif"),
        (b"BM", "bmp"),
        (b"II*\x00", "tif"),
        (b"MM\x00*", "tif"),
    ):
        if head.startswith(magic):
            return extension
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "webp"
    return None


def _frame_format(head: bytes) -> str | None:
    """MPEG audio or AAC (ADTS) frames, from their first bytes."""
    if len(head) < 2 or head[0] != 0xFF:
        return None
    if head[1] & 0xF6 == 0xF0:
        return "aac"
    if head[1] & 0xE0 == 0xE0 and head[1] & 0x06:
        return "mp3"
    return None


def _sound_format(stream: IO[bytes]) -> str | None:
    head = _at(stream, 0, 16)
    if head.startswith(b"ID3") and len(head) >= 10:
        # a tag first, its size in 4 bytes of 7 bits; the sound must follow it, as ffmpeg skips
        # the tag before it guesses the format
        size = 0
        for byte in head[6:10]:
            size = size << 7 | byte & 0x7F
        # only a tag of version 2.4 has a footer: what reads an earlier one takes no account of
        # the flag, and would start reading before what was checked here
        footer = 10 if head[3] == 4 and head[5] & 0x10 else 0
        after = _at(stream, 10 + size + footer, 64 * 1024).lstrip(b"\x00")
        if after.startswith(b"fLaC"):
            return "flac"
        return _frame_format(after)
    for magic, extension in (
        (b"fLaC", "flac"),
        (b"OggS", "ogg"),
        (b"ADIF", "aac"),
        (b"\x0b\x77", "ac3"),
        (b"\x1a\x45\xdf\xa3", "mka"),
        (b"\x30\x26\xb2\x75\x8e\x66\xcf\x11\xa6\xd9\x00\xaa\x00\x62\xce\x6c", "wma"),
    ):
        if head.startswith(magic):
            return extension
    if head[:4] == b"RIFF" and head[8:12] == b"WAVE":
        return "wav"
    # a box "ftyp" of an MP4 is small (its brands): a huge size is text that begins the file
    if head[4:8] == b"ftyp" and 8 <= int.from_bytes(head[:4], "big") <= 4096:
        return "m4a"
    return _frame_format(head)


def _format_of(stream: IO[bytes], kind: str) -> str | None:
    return _image_format(stream) if kind == "image" else _sound_format(stream)


def _unsupported(name: str) -> TemplateError:
    return TemplateError(
        tr("« {name} » n'est pas une image ou un son qu'un modèle accepte.").format(name=name)
    )


# --------------------------------------------------------------------------- #
# Writing
# --------------------------------------------------------------------------- #
def _checked_name(name: str) -> str:
    name = " ".join(name.split())[:MAX_NAME]
    if not name:
        raise TemplateError(tr("Donnez un nom au modèle."))
    return name


def _json_of(project: Project, name: str, description: str) -> bytes:
    data = {
        "format": FORMAT_ID,
        "format_version": FORMAT_VERSION,
        "app_version": __version__,
        "name": name,
        "description": description,
        "schema_version": Project.SCHEMA_VERSION,
        "project": to_jsonable(project),
    }
    return (json.dumps(data, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


@contextlib.contextmanager
def _replacing(path: Path) -> Iterator[Path]:
    """A temporary file next to ``path`` that takes its place once written without error."""
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, name = tempfile.mkstemp(prefix=f"{path.name}.", suffix=".tmp", dir=path.parent)
    os.close(handle)
    temporary = Path(name)
    try:
        yield temporary
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def write_template(
    path: Path, project: Project, name: str, description: str = ""
) -> dict[tuple[Path, str], str]:
    """Writes ``project``, as :func:`template_project` keeps it, as the template ``path``, with
    a copy of the pictures and musics of its menus; :class:`TemplateError`. Returns the name in
    the template of each of these files, by the file and its kind.

    The template is written beside ``path`` and read back before it takes its place: when it
    cannot be written, or would not be read, what ``path`` held stays as it was.
    """
    name = _checked_name(name)
    description = description.strip()[:MAX_DESCRIPTION]
    kept = template_project(project)
    missing = [file.name for file, _kind in _files_of(kept) if not file.is_file()]
    if missing:
        raise TemplateError(
            tr("Fichiers introuvables : {files}").format(files=join_list(sorted(set(missing))))
        )
    entries: dict[tuple[Path, str], str] = {}
    sources: dict[str, Path] = {}
    total = 0

    def entry(file: Path, kind: str) -> Path:
        nonlocal total
        if (file, kind) not in entries:
            try:
                size = file.stat().st_size
                with file.open("rb") as stream:
                    extension = _format_of(stream, kind)
            except OSError as exc:
                raise TemplateError(f"{file.name}\n\n{exc}") from exc
            if extension is None:
                raise _unsupported(file.name)
            total += size
            if size > MAX_FILE or total > MAX_TOTAL:
                raise TemplateError(tr("Le modèle est trop volumineux."))
            number = sum(1 for _file, of in entries if of == kind) + 1
            entries[file, kind] = f"assets/{kind}{number}.{extension}"
            sources[entries[file, kind]] = file
        return Path(entries[file, kind])

    _map_files(kept, entry)
    if any(not _ASSET.fullmatch(file.as_posix()) for file in project_paths(kept)):
        raise TemplateError(tr("Ce projet utilise des fichiers qu'un modèle ne peut pas contenir."))
    if 1 + len(sources) > MAX_ENTRIES:  # with its JSON: what :func:`read_template` would refuse
        raise TemplateError(
            tr("Un modèle ne peut pas contenir plus de {count} images et musiques.").format(
                count=MAX_ENTRIES - 1
            )
        )
    try:
        with _replacing(path) as temporary:
            with zipfile.ZipFile(temporary, "w") as archive:
                archive.writestr(JSON_NAME, _json_of(kept, name, description), zipfile.ZIP_DEFLATED)
                for inside, file in sources.items():
                    stored = inside.rpartition(".")[2] in _COMPRESSED
                    method = zipfile.ZIP_STORED if stored else zipfile.ZIP_DEFLATED
                    archive.write(file, inside, method)
            # Read back before it takes the place of ``path``: a template that would not be read
            # (one of the limits of :func:`read_template`) must not replace one that is.
            read_template(temporary)
    except OSError as exc:
        raise TemplateError(f"{path.name}\n\n{exc}") from exc
    return entries


# --------------------------------------------------------------------------- #
# Reading
# --------------------------------------------------------------------------- #
@dataclass(frozen=True, slots=True)
class TemplateContent:
    """What a template file holds, checked."""

    name: str
    description: str
    project: Project  # its files named as in the archive ("assets/image1.png")
    files: tuple[str, ...]  # those that it shows or plays


def _entries_of(archive: zipfile.ZipFile) -> dict[str, zipfile.ZipInfo]:
    infos = archive.infolist()
    if len(infos) > MAX_ENTRIES:
        raise TemplateError(tr("Le modèle est trop volumineux."))
    entries: dict[str, zipfile.ZipInfo] = {}
    total = 0
    for info in infos:
        name = info.filename
        if name == "assets/":
            continue
        known = name == JSON_NAME or _ASSET.fullmatch(name) is not None
        encrypted = info.flag_bits & 0x1
        if not known or name in entries or encrypted or info.compress_type not in _METHODS:
            raise TemplateError(
                tr("Le modèle contient un fichier inattendu : {name}").format(name=name[:100])
            )
        total += info.file_size
        if info.file_size > (MAX_JSON if name == JSON_NAME else MAX_FILE) or total > MAX_TOTAL:
            raise TemplateError(tr("Le modèle est trop volumineux."))
        entries[name] = info
    return entries


def _not_a_template() -> TemplateError:
    return TemplateError(tr("Ce fichier n'est pas un modèle BDStyler."))


def _newer() -> TemplateError:
    return TemplateError(tr("Ce modèle a été créé par une version plus récente de BDStyler."))


def _duplicate_id(project: Project) -> str | None:
    """An identifier that two titles, two menus or two elements of a menu of ``project`` share."""
    groups = [[title.id for title in project.titles], [menu.id for menu in project.menus]]
    groups += [[element.id for element in menu.elements] for menu in project.menus]
    for identifiers in groups:
        seen: set[str] = set()
        for identifier in identifiers:
            if identifier in seen:
                return identifier
            seen.add(identifier)
    return None


def _content(archive: zipfile.ZipFile) -> TemplateContent:
    entries = _entries_of(archive)
    if JSON_NAME not in entries:
        raise _not_a_template()
    data: Any = json.loads(archive.read(entries[JSON_NAME]).decode("utf-8-sig"))
    if not isinstance(data, dict) or data.get("format") != FORMAT_ID:
        raise _not_a_template()
    version, schema = data.get("format_version"), data.get("schema_version")
    if not isinstance(version, int) or version < 1:
        raise _not_a_template()
    if version > FORMAT_VERSION or (isinstance(schema, int) and schema > Project.SCHEMA_VERSION):
        raise _newer()
    name, description = data.get("name"), data.get("description")
    if not isinstance(name, str):
        raise _not_a_template()
    try:
        project = project_io.project_from_dict(
            {
                "format": project_io.FORMAT_ID,
                "schema_version": schema,
                "project": data.get("project"),
            }
        )
    except project_io.ProjectFormatError as exc:
        raise TemplateError(tr("Modèle invalide — {error}").format(error=exc)) from exc
    project = template_project(project)  # whatever it held: slots, no video
    if duplicate := _duplicate_id(project):  # a title or an element would stand for another
        raise TemplateError(
            tr("Modèle invalide — {error}").format(
                error=tr("Identifiant en double : {duplicate}").format(duplicate=duplicate[:100])
            )
        )
    # a lone surrogate, such as the JSON escape "\ud800", cannot be written anywhere: refused
    json.dumps([name, description, to_jsonable(project)], ensure_ascii=False).encode("utf-8")

    def check(file: Path, kind: str) -> Path:
        inside = file.as_posix()
        match = _ASSET.fullmatch(inside)
        if match is None or match["kind"] != kind:
            raise TemplateError(
                tr("Le modèle contient un fichier inattendu : {name}").format(name=inside[:100])
            )
        if inside not in entries:
            raise TemplateError(
                tr("Le modèle est incomplet : il manque {name}.").format(name=inside)
            )
        return file

    _map_files(project, check)
    files = [file.as_posix() for file, _kind in _files_of(project)]
    if len(project_paths(project)) != len(files):
        raise TemplateError(tr("Ce projet utilise des fichiers qu'un modèle ne peut pas contenir."))
    for file, kind in _files_of(project):
        inside = file.as_posix()
        with archive.open(entries[inside]) as stream:
            if _format_of(stream, kind) != inside.rpartition(".")[2]:
                raise _unsupported(inside)
    return TemplateContent(
        name=_checked_name(name),
        description=description.strip()[:MAX_DESCRIPTION] if isinstance(description, str) else "",
        project=project,
        files=tuple(files),
    )


@contextlib.contextmanager
def _opened(path: Path) -> Iterator[zipfile.ZipFile]:
    try:
        with zipfile.ZipFile(path) as archive:
            yield archive
    except TemplateError:
        raise
    except zipfile.BadZipFile as exc:
        raise _not_a_template() from exc
    except _BROKEN as exc:
        raise TemplateError(tr("Modèle illisible : {error}").format(error=exc)) from exc


def read_template(path: Path) -> TemplateContent:
    """Reads and checks the template ``path``; :class:`TemplateError`."""
    with _opened(path) as archive:
        return _content(archive)


def _copy_name(archive: zipfile.ZipFile, inside: str) -> str:
    """The name of the copy of the file ``inside``, below the folder of the copies: given by its
    content.
    """
    digest = hashlib.sha256()
    with archive.open(inside) as stream:
        while block := stream.read(1 << 20):
            digest.update(block)
    return f"{digest.hexdigest()[:32]}/{PurePosixPath(inside).name}"


def _extracted(archive: zipfile.ZipFile, inside: str, folder: Path) -> Path:
    """The copy of the file ``inside`` in ``folder``, under a name given by its content."""
    info = archive.getinfo(inside)
    target = folder / _copy_name(archive, inside)
    if target.is_file() and target.stat().st_size == info.file_size:
        return target
    try:
        with (
            _replacing(target) as temporary,
            archive.open(info) as stream,
            temporary.open("wb") as out,
        ):
            shutil.copyfileobj(stream, out)
    except OSError as exc:
        raise TemplateError(f"{target}\n\n{exc}") from exc
    return target


def extract_template(path: Path, folder: Path) -> Project:
    """A new project made from the template ``path``, its pictures and musics copied into
    ``folder``; :class:`TemplateError`.
    """
    return _extracted_project(path, folder)[0]


def _extracted_project(path: Path, folder: Path) -> tuple[Project, dict[str, Path]]:
    """:func:`extract_template`, with the copy of each file by its name in the template."""
    with _opened(path) as archive:
        content = _content(archive)
        copies = {inside: _extracted(archive, inside, folder) for inside in content.files}
    project = content.project
    _map_files(project, lambda file, _kind: copies[file.as_posix()])
    project.name = tr("Nouveau projet")
    return project, copies


def check_menu_file(target: Path, kind: str, readable: Callable[[Path], bool] | None) -> int | None:
    """Whether ``target`` can be a picture (``kind`` "image") or a music ("music") of a menu as
    a template takes it: the file must be of a format that a template accepts, a picture one that
    ``readable`` reads, a music one with sound, whose length in milliseconds is returned
    (``None``: unknown, or not a music); :class:`TemplateError`.
    """
    missing = tr("Fichier introuvable : {path}").format(path=target)
    if not target.is_absolute() or str(target).startswith(("\\\\.\\", "\\\\?\\")):
        raise TemplateError(missing)
    try:
        status = target.stat()
        if not stat.S_ISREG(status.st_mode):
            raise TemplateError(missing)
        if status.st_size > MAX_FILE:
            raise TemplateError(tr("Fichier trop volumineux : {path}").format(path=target))
        with target.open("rb") as stream:
            known = _format_of(stream, kind) is not None
    except (OSError, ValueError) as exc:  # ValueError: a path that no file can have
        raise TemplateError(missing) from exc
    if kind == "image":
        if not known or (readable is not None and not readable(target)):
            raise TemplateError(tr("Image illisible : {path}").format(path=target))
        return None
    if not known:
        raise _unsupported(str(target))
    try:
        info = probe_sound(target)
    except BackendUnavailableError:
        return None  # the compilation analyses it
    except ProbeError as exc:
        raise TemplateError(str(exc)) from exc
    if not info.audio:
        raise TemplateError(
            tr("« {name} » ne contient aucune piste audio.").format(name=target.name)
        )
    return info.duration_ms if info.duration_ms > 0 else None


# --------------------------------------------------------------------------- #
# The templates of the user
# --------------------------------------------------------------------------- #
@dataclass
class UserTemplate:
    """A template of the user, as the choice of templates shows it (like those of BDStyler, see
    :class:`~bdstyler.core.templates.Template`).
    """

    key: str
    name: str
    description: str
    path: Path
    files: Path  # where its pictures and musics are copied
    #: The project once made: its files are read and copied only once.
    _built: Project | None = field(default=None, init=False, repr=False, compare=False)

    @property
    def variants(self) -> list[Variant]:
        """None: its colors are those it was saved with (the palette changes them)."""
        return []

    def build(self, variant: str | None = None, video_format: VideoFormat | None = None) -> Project:
        """A new project, for a disc of the format of the template unless ``video_format`` says
        another (its menus are then converted); :class:`TemplateError` if the template can no
        longer be read.
        """
        if variant is not None:
            raise KeyError(variant)
        if self._built is None:
            self._built = extract_template(self.path, self.files)
        project = copy.deepcopy(self._built)
        if video_format is not None:
            apply_video_format(project, video_format)
        return project


def _stem(name: str) -> str:
    """A file name for the template ``name``, valid on every system."""
    cleaned = "".join(c if c.isalnum() or c in " -_" else "_" for c in name)
    cleaned = " ".join(cleaned.split())[:60].strip(" ._") or "template"
    return f"_{cleaned}" if cleaned.upper() in _RESERVED else cleaned


def suggested_file_name(name: str) -> str:
    """The file name proposed to share the template ``name``."""
    return f"{_stem(name)}{FILE_EXTENSION}"


def name_key(name: str) -> str:
    """Two templates of the same name, as this function sees it, cannot be told apart: spaces
    and capitals do not count.
    """
    return " ".join(name.split())[:MAX_NAME].casefold()


class TemplateStore:
    """The folder of the templates of the user, below ``base``; ``None``: there is none (no
    template, none can be saved). ``files``: where the pictures and musics of the templates are
    copied for the projects made from them; below ``base`` by default.
    """

    def __init__(self, base: Path | None, files: Path | None = None) -> None:
        # absolute, as the projects made from a template name its copies: a relative one would
        # be read from the folder of each project
        self.base = None if base is None else base.absolute()
        self._files = None if files is None else files.absolute()

    @property
    def available(self) -> bool:
        return self.base is not None

    def _folder(self, name: str = "templates") -> Path:
        if self.base is None:
            raise TemplateError(tr("Aucun dossier de modèles."))
        return self.base / name

    def _files_folder(self) -> Path:
        """Where the copies of the pictures and musics of the templates are."""
        return self._folder("template-files") if self._files is None else self._files

    def _template(self, path: Path, content: TemplateContent) -> UserTemplate:
        return UserTemplate(
            key=KEY_PREFIX + path.stem,
            name=content.name,
            description=content.description,
            path=path,
            files=self._files_folder(),
        )

    def _paths(self) -> list[Path]:
        if self.base is None:
            return []
        try:
            return sorted(p for p in self._folder().iterdir() if is_template_file(p))
        except OSError:  # no folder yet
            return []

    def signature(self) -> tuple[tuple[str, int, int], ...]:
        """What changes when the templates do: their files, with their sizes and times. Reading
        it costs far less than reading the templates.
        """
        found: list[tuple[str, int, int]] = []
        for path in self._paths():
            with contextlib.suppress(OSError):  # deleted meanwhile
                stat = path.stat()
                found.append((path.name, stat.st_size, stat.st_mtime_ns))
        return tuple(found)

    def templates(self) -> list[UserTemplate]:
        """Those that can be read, in the order of their names."""
        found: list[UserTemplate] = []
        for path in self._paths():
            try:
                found.append(self._template(path, read_template(path)))
            except TemplateError as exc:
                _LOG.warning("Template left aside: %s (%s)", path, exc)
        return sorted(found, key=lambda template: (template.name.casefold(), template.key))

    def get(self, key: str) -> UserTemplate:
        """The template ``key``; ``KeyError`` if there is no such one."""
        for template in self.templates():
            if template.key == key:
                return template
        raise KeyError(key)

    def named(self, name: str) -> UserTemplate | None:
        """The template of that name, whatever its capitals, if any."""
        wanted = name_key(name)
        return next((t for t in self.templates() if name_key(t.name) == wanted), None)

    def at(self, path: Path) -> UserTemplate:
        """The template of the file ``path``: one of the store, or one that it does not keep,
        whose pictures and musics are copied where those of the store are; :class:`TemplateError`.
        """
        folder = self._folder()
        own = False
        with contextlib.suppress(OSError):
            own = is_template_file(path) and path.parent.samefile(folder)
        if own:
            path = folder / path.name
        template = self._template(path, read_template(path))
        if not own:
            template.key = str(path)  # not one of the store: it has no links
        return template

    def _new_path(self, name: str) -> Path:
        folder, stem = self._folder(), _stem(name)
        path, number = folder / f"{stem}{FILE_EXTENSION}", 1
        while path.exists():
            number += 1
            path = folder / f"{stem} ({number}){FILE_EXTENSION}"
        return path

    def add(
        self,
        project: Project,
        name: str,
        description: str = "",
        *,
        replacing: UserTemplate | None = None,
        links: Mapping[Path, Path] | None = None,
    ) -> UserTemplate:
        """Makes a template of ``project``, in place of ``replacing`` if given. ``links``: the
        pictures and musics of the project that the template keeps as links, each by the path
        that the project gives it, with the file that the projects made from the template read
        (usually that very one). The template keeps no other link, not even those of the one that
        it replaces, but it remembers the copies that have stood for the files that it keeps
        linked (:meth:`linked_files`). :class:`LinksError`: the template is written, not its
        links.
        """
        path = replacing.path if replacing is not None else self._new_path(_checked_name(name))
        previous = self.links_of(replacing) if replacing is not None else None
        written = write_template(path, project, name, description)
        targets = {
            inside: Path(os.path.abspath(links[file]))
            for (file, _kind), inside in written.items()
            if links is not None and file in links
        }
        try:
            self._write_links(path, targets, self._copies_history(path, targets, previous))
        except TemplateError as exc:
            raise LinksError(str(exc)) from exc
        return self._template(path, read_template(path))

    # ------------------------------------------------------------------ links
    def links_of(self, template: UserTemplate) -> template_links.Links | None:
        """What the template keeps as links; ``None``: nothing, as for a template that the store
        does not keep.
        """
        if template.path.parent != self._folder():
            return None
        return template_links.read_links(self._folder(template_links.FOLDER), template.path)

    def _copies_history(
        self,
        path: Path,
        targets: Mapping[str, Path],
        previous: template_links.Links | None,
    ) -> dict[str, list[str]]:
        """The copies that have stood for each file of ``targets``, by its name in the template
        just written to ``path``: those that the links of the template it replaced
        (``previous``) remember, and its own, the latest last.
        """
        if not targets:
            return {}
        before: dict[Path, list[str]] = {}
        if previous is not None:
            for inside, target in previous.targets.items():
                before.setdefault(target, []).extend(previous.copies.get(inside, ()))
        with _opened(path) as archive:
            now = {inside: _copy_name(archive, inside) for inside in targets}
        history: dict[str, list[str]] = {}
        for inside, target in targets.items():
            earlier = [name for name in before.get(target, ()) if name != now[inside]]
            history[inside] = [*dict.fromkeys(earlier), now[inside]]
        return history

    def _write_links(
        self,
        path: Path,
        targets: Mapping[str, Path],
        copies: Mapping[str, Sequence[str]] | None = None,
    ) -> None:
        try:
            template_links.write_links(self._folder(template_links.FOLDER), path, targets, copies)
        except (OSError, UnicodeError) as exc:  # UnicodeError: a name of file not in UTF-8
            if not targets:  # nothing is lost: what stays is out of date for this file
                _LOG.warning("Links of a template not removed: %s (%s)", path, exc)
                return
            raise LinksError(f"{path.name}\n\n{exc}") from exc

    def linked_files(self, template: UserTemplate, *, stale: bool = False) -> dict[Path, Path]:
        """What stands, in a project made from ``template``, for what it links to: each linked
        file, and the copies that have taken its place when it could not be used, of this
        template and of those of its name that it replaced; each with the linked file. Nothing
        for links that are out of date, unless ``stale``: they then say nothing of the copies
        that the template holds now.
        """
        links = self.links_of(template)
        if links is None or not (links.current or stale):
            return {}
        folder = self._files_folder()
        found = {target: target for target in links.targets.values()}
        for inside, target in links.targets.items():
            for name in links.copies.get(inside, ()):
                found[folder / name] = target
        if links.current:
            copies = _extracted_project(template.path, template.files)[1]
            for inside, target in links.targets.items():
                if inside in copies:
                    found[copies[inside]] = target
        return found

    def is_copy(self, file: Path) -> bool:
        """``file`` is a copy that a template of the user gave to a project."""
        return self.base is not None and file.is_relative_to(self._files_folder())

    def apply_links(
        self,
        template: UserTemplate,
        project: Project,
        *,
        readable: Callable[[Path], bool] | None = None,
    ) -> list[str]:
        """Makes ``project``, made from ``template``, read the files that the template links to
        in place of its copies, where they can take their place (:func:`check_menu_file`;
        ``readable``: whether a picture can be read). Returns what stays a copy and why, for the
        user. Files that the project no longer uses are not looked at.
        """
        links = self.links_of(template)
        if links is None:
            return []
        if not links.current:
            return [
                tr(
                    "Les liens du modèle « {name} » ne sont plus à jour : ses images et sa "
                    "musique sont les copies qu'il contient."
                ).format(name=template.name)
            ]
        copies = _extracted_project(template.path, template.files)[1]
        used = set(_files_of(project))
        replaced: dict[tuple[Path, str], Path] = {}
        lengths: dict[Path, int | None] = {}  # of the linked musics
        problems: list[str] = []
        for inside, target in sorted(links.targets.items()):
            match = _ASSET.fullmatch(inside)
            if match is None or inside not in copies or (copies[inside], match["kind"]) not in used:
                continue
            try:
                length = check_menu_file(target, match["kind"], readable)
            except TemplateError as exc:
                problems.append(str(exc))
                continue
            replaced[copies[inside], match["kind"]] = target
            if match["kind"] == "music":
                lengths[target] = length
        _map_files(project, lambda file, kind: replaced.get((file, kind), file))
        for menu in project.menus:
            if menu.music is not None and menu.music.path in lengths:
                menu.music.duration_ms = lengths[menu.music.path]
        return problems

    def import_file(self, source: Path) -> UserTemplate:
        """Adds the template ``source`` to those of the user, checked and written again; a name
        already taken gets a number. A template already there with the same content, under that
        name or under one so numbered, is returned instead.
        """
        content = read_template(source)
        project = extract_template(source, self._files_folder())
        fingerprint = _fingerprint(source)
        for template in self.templates():
            if _came_as(template.name, content.name) and _fingerprint(template.path) == fingerprint:
                return template
        name, number = content.name, 1
        while self.named(name) is not None:
            number += 1
            name = _numbered(content.name, number)
        return self.add(project, name, content.description)

    def export(self, template: UserTemplate, destination: Path) -> None:
        """Copies the template to ``destination``, to share it."""
        try:
            with _replacing(destination) as temporary:
                shutil.copyfile(template.path, temporary)
        except OSError as exc:
            raise TemplateError(f"{destination}\n\n{exc}") from exc

    def rename(self, template: UserTemplate, name: str, description: str) -> UserTemplate:
        """Gives the template another name and description; its file keeps its name.
        :class:`LinksError`: it is renamed, but its links could not be written again.
        """
        name = _checked_name(name)
        links = self.links_of(template)  # read before the file changes
        with _opened(template.path) as source:
            content = _content(source)
            files = [(source.getinfo(inside), source.read(inside)) for inside in content.files]
        data = _json_of(content.project, name, description.strip()[:MAX_DESCRIPTION])
        try:  # written once the source is closed: Windows replaces no file that is open
            with (
                _replacing(template.path) as temporary,
                zipfile.ZipFile(temporary, "w") as target,
            ):
                target.writestr(JSON_NAME, data, zipfile.ZIP_DEFLATED)
                for info, blob in files:
                    target.writestr(info, blob)
        except OSError as exc:
            raise TemplateError(f"{template.path.name}\n\n{exc}") from exc
        if links is not None and links.current:  # out-of-date ones stay out of date
            self._write_links(template.path, links.targets, links.copies)
        return self._template(template.path, read_template(template.path))

    def delete(self, template: UserTemplate) -> None:
        """Removes the template; projects made from it keep their files."""
        try:
            template.path.unlink(missing_ok=True)
        except OSError as exc:
            raise TemplateError(f"{template.path.name}\n\n{exc}") from exc
        self._write_links(template.path, {})


def _numbered(name: str, number: int) -> str:
    return f"{name[: MAX_NAME - 6]} ({number})"


def _came_as(name: str, received: str) -> bool:
    """``name`` is the name ``received``, or what an import made of it because it was taken."""
    number = _NUMBER.search(name)
    if number is not None and name_key(name) == name_key(_numbered(received, int(number[1]))):
        return True
    return name_key(name) == name_key(received)


def _fingerprint(path: Path) -> tuple[object, ...]:
    """What makes two template files hold the same template, whatever its name and the version
    that wrote it: the project that they hold, and the size and checksum of each file.

    The project is the one that this version reads: the file of an earlier version, which says
    less (or another schema), is the same template as the copy that this version made of it.
    """
    with _opened(path) as archive:
        project = _content(archive).project
        files = sorted(
            (info.filename, info.file_size, info.CRC)
            for info in archive.infolist()
            if info.filename != JSON_NAME
        )
    return (json.dumps(to_jsonable(project), sort_keys=True), tuple(files))
