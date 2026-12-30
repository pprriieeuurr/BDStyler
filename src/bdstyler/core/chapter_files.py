"""Chapters read from a file that the user gives, whatever tool wrote it.

Five forms are read, told apart by their content, never by the suffix of the file:

* the simple text of OGM and of mkvmerge: ``CHAPTER01=00:00:00.000`` / ``CHAPTER01NAME=…``;
* the XML of Matroska (``mkvextract chapters``, the chapter editor of MKVToolNix);
* the metadata text of ffmpeg: ``;FFMETADATA1`` then ``[CHAPTER]`` sections;
* a list of instants, one a line, ``HH:MM:SS.mmm`` or ``M:SS``, with or without a name;
* a list of picture numbers, one a line, counted from 0, with or without a name.

Nothing is guessed: a line that the form does not have, a list that mixes instants and picture
numbers, two instants on one line stop the reading with the number of the line.

:func:`import_chapters` reads a file for a video: :func:`read_chapter_file` reads the file alone,
:func:`chapters_from_file` turns what it holds into the chapters of the video, given its duration
and, for picture numbers, the pictures a second (:func:`picture_rate`). No Qt: the window, the
command line and the Android application call this.
"""

from __future__ import annotations

import codecs
import re
import unicodedata
import xml.etree.ElementTree as ElementTree
from collections.abc import Callable, Iterator
from contextlib import suppress
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Final
from xml.parsers import expat

from bdstyler.bdmv.rate_conversion import Timing, timing_of
from bdstyler.core.chapters import MAX_CHAPTERS, MAX_TIMECODE_MS, ChapterError
from bdstyler.encoders.ffprobe import probe_delay
from bdstyler.i18n import tr, trn
from bdstyler.models import Chapter, FrameRate, MediaInfo, VideoStreamInfo
from bdstyler.subtitles import decode_text
from bdstyler.tasks import ToolError

__all__ = [
    "CHAPTER_FILE_LIMIT",
    "CHAPTER_FILE_PATTERNS",
    "NAME_LIMIT",
    "ChapterEntry",
    "ChapterFile",
    "ChapterFileError",
    "ChapterFileFormat",
    "ImportedChapters",
    "chapter_limit_ms",
    "chapters_from_file",
    "import_chapters",
    "parse_chapter_file",
    "picture_rate",
    "read_chapter_file",
    "summary",
]

#: Largest file read (bytes): 999 chapters with names of 200 characters weigh a quarter of it.
CHAPTER_FILE_LIMIT: Final = 1024 * 1024
#: Longest name kept, in characters (as the names read from a list, ``core.title_names``).
NAME_LIMIT: Final = 200
#: What a file chooser shows first. The content alone says what a file is, so any file may be read.
CHAPTER_FILE_PATTERNS: Final = ("*.txt", "*.xml", "*.ogm", "*.chapters", "*.ffmeta", "*.qpf")
#: Above this many pictures a second, the rate of an analysis is the grid of the times of the
#: stream, not a rate of pictures (as ``core.frames``).
_MAX_RATE: Final = 500.0


class ChapterFileError(ChapterError):
    """A file of chapters that cannot be used; the message is for the user."""


class ChapterFileFormat(StrEnum):
    OGM = "ogm"
    MATROSKA = "matroska"
    FFMETADATA = "ffmetadata"
    TIMECODES = "timecodes"
    PICTURES = "pictures"


@dataclass(frozen=True, slots=True)
class ChapterEntry:
    at: int  # milliseconds, or a picture number (``ChapterFileFormat.PICTURES``)
    name: str = ""


@dataclass(frozen=True, slots=True)
class ChapterFile:
    format: ChapterFileFormat
    entries: tuple[ChapterEntry, ...]


@dataclass(frozen=True, slots=True)
class ImportedChapters:
    chapters: tuple[Chapter, ...]
    format: ChapterFileFormat
    #: Instants at the end of the video or after, left out.
    beyond: int = 0
    #: Instants that another chapter already had, left out.
    repeated: int = 0
    #: The pictures a second at which picture numbers were read, else ``None``.
    rate: FrameRate | None = None


# --------------------------------------------------------------------------- #
# Reading
# --------------------------------------------------------------------------- #
_OGM_LINE = re.compile(r"^\s*CHAPTER(\d{1,4})(NAME|LANGUAGE|URL)?\s*=(.*)$", re.IGNORECASE)
_OGM_TIME = re.compile(r"^\s*(\d{1,3}):(\d{1,2}):(\d{1,2})(?:[.,](\d{1,9}))?\s*$")
#: A line of a list, its surrounding spaces taken off: an instant ("M:SS" or "H:MM:SS") or a
#: picture number, alone or followed by a separator and a name. The fraction of an instant
#: comes after a point, or after a comma: one to three digits, as the chapter field of the
#: window reads them, or six to nine; a comma before another count of digits is a separator, as
#: before a name that is a year.
_LIST_TIME = re.compile(
    r"^(?:(\d{1,3}):)?(\d{1,3}):(\d{1,2})"
    r"(?:\.(\d{1,9})|,(\d{1,3}|\d{6,9})(?=\s|[,;]|$))?"
    r"(?:(?:\s*[,;]\s*|\s+)(.*))?$"
)
_LIST_PICTURE = re.compile(r"^(\d{1,9})(?:(?:\s*[,;]\s*|\s+)(.*))?$")
#: HH:MM:SS:FF, and the drop-frame HH:MM:SS;FF of video editors: pictures are counted, the
#: rate of which the line does not say.
_FIELDS_TIMECODE = re.compile(
    r"^(?:\d{1,3}(?::\d{1,2}){3}(?![\d.])|(?:\d{1,3}:){2}\d{1,2};\d{2}(?!\S))"
)
_ANOTHER_TIME = re.compile(r"^\d+:\d\d")
_NUMBERS_ONLY = re.compile(r"^[\d\s,;.:-]+$")
#: The frame type of a line of a x264 "qpfile" ("1234 I -1"): not a name.
_QP_TYPE = re.compile(r"^[IiKkPpBb](?:\s+-?\d+)?$")
_DASH = re.compile(r"^[-–—]\s+")
_COMMENTS = ("#", ";", "//")
#: The longest address of a namespace that a chapter XML may declare: Matroska declares none, the
#: address of XML Schema instances has 41 characters. The parser writes it into the name of every
#: element and attribute of its prefix, so a long one makes a small file cost what a huge one
#: would.
_LONGEST_NAMESPACE: Final = 64
#: The encoding that an XML declares, in the bytes of its declaration.
_XML_ENCODING = re.compile(rb"""<\?xml\s[^>]*?\sencoding\s*=\s*["']([A-Za-z0-9._-]+)""")


def read_chapter_file(path: Path) -> ChapterFile:
    """The chapters that ``path`` holds; :class:`ChapterFileError` if it cannot be read, is too
    large, or is none of the forms of the module.
    """
    try:
        with path.open("rb") as stream:
            data = stream.read(CHAPTER_FILE_LIMIT + 1)
    except OSError as exc:
        raise ChapterFileError(
            tr("Lecture impossible de « {name} » : {error}").format(name=path.name, error=exc)
        ) from exc
    if len(data) > CHAPTER_FILE_LIMIT:
        raise ChapterFileError(
            tr("Fichier de chapitres trop gros (plus de 1 Mio) : {name}").format(name=path.name)
        )
    return parse_chapter_file(data, path.name)


def parse_chapter_file(data: bytes, name: str) -> ChapterFile:
    """:func:`read_chapter_file` of the content ``data``; ``name``: of the file, for messages."""
    text = decode_text(data).lstrip("\ufeff")
    if "\x00" in text or text.lstrip().startswith("{\\rtf"):
        raise ChapterFileError(tr("« {name} » n'est pas un fichier texte.").format(name=name))
    if text.lstrip().startswith("<"):
        found = ChapterFile(ChapterFileFormat.MATROSKA, _matroska(data, text, name))
    else:
        lines = re.split(r"\r\n|\r|\n", text)
        first = next((line.strip() for line in lines if line.strip()), "")
        if first.startswith(";FFMETADATA"):
            found = ChapterFile(ChapterFileFormat.FFMETADATA, _ffmetadata(lines, name))
        elif any(_OGM_LINE.match(line) for line in lines):
            found = ChapterFile(ChapterFileFormat.OGM, _ogm(lines, name))
        else:
            found = _listed(lines, name)
    if not found.entries:
        raise ChapterFileError(tr("Aucun chapitre dans « {name} ».").format(name=name))
    return found


def _bad_line(name: str, number: int, line: str) -> ChapterFileError:
    shown = line.strip()
    if len(shown) > 60:
        shown = shown[:59] + "…"
    return ChapterFileError(
        tr("« {name} », ligne {line} : « {text} » n'est pas compris.").format(
            name=name, line=number, text=shown
        )
    )


def _milliseconds(
    hours: str | None, minutes: str, seconds: str, fraction: str | None
) -> int | None:
    """``None``: out of the limits of a timecode. The fraction is rounded down to milliseconds."""
    h, m, s = int(hours or 0), int(minutes), int(seconds)
    if s >= 60 or (hours is not None and m >= 60):
        return None
    millis = int(fraction.ljust(3, "0")[:3]) if fraction else 0
    time_ms = ((h * 60 + m) * 60 + s) * 1000 + millis
    return time_ms if time_ms <= MAX_TIMECODE_MS else None


def _ogm(lines: list[str], name: str) -> tuple[ChapterEntry, ...]:
    """``CHAPTERnn=`` and ``CHAPTERnnNAME=`` lines, paired by their number, in any order."""
    times: dict[int, int] = {}
    names: dict[int, tuple[str, int]] = {}
    for number, line in enumerate(lines, start=1):
        stripped = line.strip()
        if not stripped or stripped.startswith(_COMMENTS):
            continue
        match = _OGM_LINE.match(line)
        if match is None:
            raise _bad_line(name, number, line)
        key, kind, value = int(match[1]), (match[2] or "").upper(), match[3]
        if kind == "NAME":
            if key in names:
                raise _bad_line(name, number, line)
            names[key] = (value, number)
        elif not kind:
            time = _OGM_TIME.match(value)
            time_ms = None if time is None else _milliseconds(*time.groups())
            if time_ms is None or key in times:
                raise _bad_line(name, number, line)
            times[key] = time_ms
    for key, (_value, number) in names.items():
        if key not in times:
            raise _bad_line(name, number, lines[number - 1])
    return tuple(
        ChapterEntry(at=times[key], name=_cleaned(names.get(key, ("", 0))[0])) for key in times
    )


def _listed(lines: list[str], name: str) -> ChapterFile:
    """A list, one instant or one picture number a line."""
    kind: ChapterFileFormat | None = None
    entries: list[ChapterEntry] = []
    for number, line in enumerate(lines, start=1):
        stripped = line.strip()
        if not stripped or stripped.startswith(_COMMENTS):
            continue
        if _FIELDS_TIMECODE.match(stripped):
            raise ChapterFileError(
                tr(
                    "« {name} », ligne {line} : les instants HH:MM:SS:images ne sont pas lus. "
                    "Donnez HH:MM:SS.mmm ou des numéros d'images."
                ).format(name=name, line=number)
            )
        time = _LIST_TIME.match(stripped)
        if time is not None:
            found = ChapterFileFormat.TIMECODES
            hours, minutes, seconds, dot, comma, rest = time.groups()
            at = _milliseconds(hours, minutes, seconds, dot or comma)
            if at is None:
                raise _bad_line(name, number, line)
        else:
            picture = _LIST_PICTURE.match(stripped)
            if picture is None:
                raise _bad_line(name, number, line)
            found = ChapterFileFormat.PICTURES
            at, rest = int(picture[1]), picture[2]
        if kind is None:
            kind = found
        elif kind is not found:
            raise ChapterFileError(
                tr(
                    "« {name} » mêle des numéros d'images et des instants (ligne {line}) : "
                    "un seul genre à la fois."
                ).format(name=name, line=number)
            )
        label = _DASH.sub("", rest or "")
        if _ANOTHER_TIME.match(label) or (
            found is ChapterFileFormat.PICTURES and label and _NUMBERS_ONLY.match(label)
        ):
            raise _bad_line(name, number, line)  # two instants on a line: not a name
        if found is ChapterFileFormat.PICTURES and _QP_TYPE.match(label):
            label = ""
        entries.append(ChapterEntry(at=at, name=_cleaned(label)))
    return ChapterFile(kind or ChapterFileFormat.TIMECODES, tuple(entries))


#: Python's names of UTF-8, of which the XML parser knows "UTF-8" only.
_UTF8_CODECS = frozenset({"utf-8", "utf-8-sig"})


def _declared_encoding(data: bytes) -> str | None:
    """The name of the encoding that an XML declares, if it declares one."""
    declared = _XML_ENCODING.match(data.removeprefix(codecs.BOM_UTF8))
    return None if declared is None else declared[1].decode("ascii")


def _codec_name(encoding: str) -> str | None:
    """Python's name of the codec of ``encoding``, ``None`` for one that it does not know."""
    try:
        return codecs.lookup(encoding).name
    except (LookupError, ValueError):
        return None


def _byte_table(codec: str) -> str | None:
    """What each byte reads as under ``codec``, as the XML parser takes an encoding that it does
    not have itself: the 256 bytes decoded at once, a character each, ASCII kept as it is.
    ``None`` for any other codec.
    """
    try:
        table = bytes(range(256)).decode(codec, errors="replace")
    except (LookupError, ValueError):
        return None
    if len(table) != 256 or table[:128] != bytes(range(128)).decode("ascii"):
        return None
    return table


def _as_parsed(data: bytes, text: str) -> tuple[str, int]:
    """``data`` as the XML parser reads it, so that its line and column find the place of a
    fault: UTF-8 (under any of its names), else a declared encoding of a byte a character, what
    does not decode replaced; and the columns that the parser counts for a UTF-8 mark at the
    start of the first line, which this reading has not. ``text``, the reading of the
    application, when the parser refuses the declared encoding itself.
    """
    declared = _declared_encoding(data)
    codec = "utf-8" if declared is None else _codec_name(declared)
    mark = data.startswith(codecs.BOM_UTF8)
    if codec in _UTF8_CODECS:  # the mark is one character
        return data.decode("utf-8-sig", errors="replace"), int(mark)
    table = None if codec is None else _byte_table(codec)
    if table is None:
        return text, 0
    # byte by byte, as the parser does: no codec of the file's choosing ever reads it whole, and
    # the mark is then three characters
    body = data.removeprefix(codecs.BOM_UTF8).decode("latin-1")
    return body.translate(table), len(codecs.BOM_UTF8) if mark else 0


def _refuse_long_namespaces(source: bytes, encoding: str | None) -> None:
    """:class:`ValueError` if a start tag of ``source`` declares a namespace whose address is
    longer than :data:`_LONGEST_NAMESPACE`. Read without the processing of namespaces, which
    copies that address into the name of every attribute of its prefix, and which the parser of
    the tree goes on doing after a handler has refused the file: minutes, or gigabytes, for a
    file of 1 MiB.
    """

    def start(_tag: str, attributes: dict[str, str]) -> None:
        for key, value in attributes.items():
            if (key == "xmlns" or key.startswith("xmlns:")) and len(value) > _LONGEST_NAMESPACE:
                raise ValueError("namespace address too long")

    parser = expat.ParserCreate(encoding)
    parser.StartElementHandler = start
    # on a fault, the parser of the tree stops there too, and gives its line
    with suppress(expat.ExpatError):
        parser.Parse(source, True)


class _ChapterTree(ElementTree.TreeBuilder):
    """The tree of a chapter XML, without its comments and processing instructions: it does not
    keep them, and many of them in one text would cost a time that grows with the square of
    their number.
    """

    def comment(self, text: str | None) -> None:  # type: ignore[override]
        pass

    def pi(self, target: str, text: str | None = None) -> None:  # type: ignore[override]
        pass


def _matroska(data: bytes, text: str, name: str) -> tuple[ChapterEntry, ...]:
    """The atoms of the default edition (else the first one) of a Matroska chapter XML, their
    sub-chapters left out, as the analysis of a video (ffprobe) reads an MKV.
    """
    unreadable = ChapterFileError(
        tr("« {name} » n'est pas un fichier de chapitres Matroska lisible.").format(name=name)
    )
    # Refused before anything is expanded, as a chapter file holds none and each makes a small
    # file cost what a huge one would: an entity, a default value of an attribute (copied into
    # every element of its name). A long namespace too, found by a first reading.
    if "<!ENTITY" in text or "<!ATTLIST" in text:
        raise unreadable
    wide = data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE))
    if wide:
        # The text checked above, not the bytes: the declaration of a UTF-16 file can switch the
        # parser to an encoding of a byte a character, in which what follows is not checked
        source, utf8 = text.encode("utf-8"), True
    else:
        # The parser knows "UTF-8" and not its other names (UTF8, utf_8): it is told which.
        declared = _declared_encoding(data)
        source, utf8 = data, declared is not None and _codec_name(declared) in _UTF8_CODECS
    encoding = "utf-8" if utf8 else None
    try:
        _refuse_long_namespaces(source, encoding)
        parser = ElementTree.XMLParser(target=_ChapterTree(), encoding=encoding)
        # bytes: the parser follows the declared encoding
        root = ElementTree.fromstring(source, parser=parser)
    except ElementTree.ParseError as exc:
        number, column = exc.position
        parsed, mark = (text, 0) if wide else _as_parsed(data, text)
        if number == 1:
            column = max(0, column - mark)
        lines = re.split(r"\r\n|\r|\n", parsed)
        # (none to name when the file is cut short right after a line)
        if number <= len(lines) and lines[number - 1].strip():
            line = lines[number - 1].rstrip()
            column = min(column, len(line))  # a file cut short faults past its last blanks
            # a long line (an XML written on one line) is shown from just before the fault,
            # which its start would not reach
            if len(line.strip()) > 60 and column - (len(line) - len(line.lstrip())) > 50:
                line = "…" + line[column - 30 :]
            raise _bad_line(name, number, line) from exc
        raise unreadable from exc
    except (ValueError, LookupError) as exc:
        raise unreadable from exc
    editions = root.findall("EditionEntry")
    if root.tag != "Chapters" or not editions:
        raise unreadable
    edition = next(
        (e for e in editions if (e.findtext("EditionFlagDefault") or "").strip() == "1"),
        editions[0],
    )
    entries: list[ChapterEntry] = []
    for atom in edition.findall("ChapterAtom"):
        if (atom.findtext("ChapterFlagHidden") or "").strip() == "1":
            continue
        if (atom.findtext("ChapterFlagEnabled") or "").strip() == "0":
            continue
        time = _OGM_TIME.match(atom.findtext("ChapterTimeStart") or "")
        time_ms = None if time is None else _milliseconds(*time.groups())
        if time_ms is None:
            raise unreadable
        display = atom.find("ChapterDisplay")
        label = "" if display is None else (display.findtext("ChapterString") or "")
        entries.append(ChapterEntry(at=time_ms, name=_cleaned(label)))
    return tuple(entries)


def _ffmetadata_lines(lines: list[str]) -> Iterator[tuple[int, str]]:
    """The lines of ffmetadata, a line that ends with an escaping backslash joined to the next."""
    pending, start = "", 0
    for number, line in enumerate(lines, start=1):
        if not pending:
            start = number
        trailing = len(line) - len(line.rstrip("\\"))
        if trailing % 2:
            pending += line[:-1] + "\n"
            continue
        yield start, pending + line
        pending = ""


def _ffmetadata(lines: list[str], name: str) -> tuple[ChapterEntry, ...]:
    """The ``[CHAPTER]`` sections: ``START`` in units of ``TIMEBASE`` (1 ns without one)."""
    # the line of the section, its tags and their lines
    chapters: list[tuple[int, dict[str, tuple[str, int]]]] = []
    current: dict[str, tuple[str, int]] | None = None
    for number, line in _ffmetadata_lines(lines):
        if not line.strip() or line.startswith((";", "#")):
            continue
        if line.startswith("["):
            if line.strip().upper() == "[CHAPTER]":
                current = {}
                chapters.append((number, current))
            else:
                current = None
            continue
        if current is None:
            continue
        key, sep, value = line.partition("=")
        if sep:
            current[key.strip().lower()] = value, number
    entries: list[ChapterEntry] = []
    for number, chapter in chapters:
        # a tag is named by its own line; the section by its own without a START
        written, base_line = chapter.get("timebase", ("1/1000000000", number))
        base = re.fullmatch(r"\s*(\d{1,20})\s*/\s*(\d{1,20})\s*", written)
        if base is None or int(base[2]) == 0:
            raise _bad_line(name, base_line, lines[base_line - 1])
        written, start_line = chapter.get("start", ("", number))
        start = re.fullmatch(r"\s*(\d{1,20})\s*", written)
        if start is None:
            raise _bad_line(name, start_line, lines[start_line - 1])
        time_ms = int(start[1]) * int(base[1]) * 1000 // int(base[2])
        if time_ms > MAX_TIMECODE_MS:
            raise _bad_line(name, start_line, lines[start_line - 1])
        written, _ = chapter.get("title", ("", number))
        title = re.sub(r"\\(.)", r"\1", written, flags=re.DOTALL)
        entries.append(ChapterEntry(at=time_ms, name=_cleaned(title)))
    return tuple(entries)


def _cleaned(label: str) -> str:
    """``label`` without control characters and surrounding spaces, cut to :data:`NAME_LIMIT`."""
    text = "".join(" " if unicodedata.category(c) == "Cc" else c for c in label).strip()
    return text[:NAME_LIMIT].rstrip()


# --------------------------------------------------------------------------- #
# For a video
# --------------------------------------------------------------------------- #
def picture_rate(video: VideoStreamInfo | None, name: str) -> FrameRate:
    """Pictures a second of ``video``, for picture numbers; refused when the analysis does not
    give a constant rate. ``name``: of the title, for the message.
    """
    if video is None or video.frame_rate is None:
        raise ChapterFileError(
            tr(
                "La cadence de la vidéo de « {name} » est inconnue : analysez-la avant d'importer "
                "des numéros d'images."
            ).format(name=name)
        )
    if timing_of(video) is Timing.IRREGULAR or video.frame_rate.value > _MAX_RATE:
        raise ChapterFileError(
            tr(
                "La vidéo de « {name} » n'a pas une cadence constante : des numéros d'images n'y "
                "désignent pas un instant sûr. Donnez des instants HH:MM:SS.mmm."
            ).format(name=name)
        )
    return video.frame_rate


def _first_picture_ms(video: Path) -> int:
    """When the first picture of ``video`` comes on the clock of the chapter editor, in
    milliseconds rounded down: after 0 for an MKV or an MP4 whose picture starts after its sound,
    however little, at 0 for a transport stream, whose editor starts with the picture. The disc
    counts its chapters from the first picture (``bdmvkit_writer._late_picture``).
    """
    try:
        delay = probe_delay(video)
    except ToolError as exc:
        raise ChapterFileError(str(exc)) from exc
    # counted in microseconds, as ffprobe gives the times: 1.4 - 1.317 is not quite 0.083
    return round((delay.picture_s - delay.editor_s) * 1_000_000) // 1000


def chapters_from_file(
    found: ChapterFile,
    *,
    name: str,
    duration_ms: int | None,
    rate: FrameRate | None = None,
    offset_ms: int = 0,
) -> ImportedChapters:
    """The chapters of a video of ``duration_ms`` (``None``: unknown) from what a file holds:
    sorted, those at the end or after left out, one only of those at the same instant.
    ``name``: of the file, for messages. ``rate``: pictures a second, needed for picture numbers
    (``ValueError`` without it). The picture ``n`` shows ``n / rate`` seconds after
    ``offset_ms``, rounded down to the millisecond as in ``core.frames.frame_time_ms``; the first
    picture is shown from 0, and its chapter stays there. ``offset_ms``: when the first picture
    comes, for a picture that starts after the sound (:func:`import_chapters`), else 0. A chapter
    without a name is "Chapitre N".
    """
    if found.format is ChapterFileFormat.PICTURES:
        if rate is None:
            raise ValueError("picture numbers need a rate")
        timed = [
            (e.at * 1000 * rate.denominator // rate.numerator + (offset_ms if e.at else 0), e.name)
            for e in found.entries
        ]
    else:
        rate = None
        timed = [(e.at, e.name) for e in found.entries]
    timed.sort(key=lambda pair: pair[0])
    kept: list[tuple[int, str]] = []
    beyond = repeated = 0
    for time_ms, label in timed:
        if (duration_ms and time_ms >= duration_ms) or time_ms > MAX_TIMECODE_MS:
            beyond += 1
        elif kept and kept[-1][0] == time_ms:
            repeated += 1
            if not kept[-1][1]:
                kept[-1] = (time_ms, label)
        else:
            kept.append((time_ms, label))
    if not kept:
        raise ChapterFileError(
            tr("Aucun chapitre de « {name} » ne commence avant la fin de la vidéo.").format(
                name=name
            )
        )
    if len(kept) > MAX_CHAPTERS:
        raise ChapterFileError(
            tr("« {name} » a {count} chapitres : un titre en prend {maximum} au plus.").format(
                name=name, count=len(kept), maximum=MAX_CHAPTERS
            )
        )
    chapters = tuple(
        Chapter(time_ms=time_ms, name=label or tr("Chapitre {number}").format(number=number))
        for number, (time_ms, label) in enumerate(kept, start=1)
    )
    return ImportedChapters(chapters, found.format, beyond, repeated, rate)


def chapter_limit_ms(media: MediaInfo | None) -> int | None:
    """The instant that a chapter must start before: the end of the picture when the analysis
    gives its duration (the disc's writer refuses a chapter after it), else the end of the file.
    ``None``: not known.
    """
    if media is None:
        return None
    lengths: list[int | None] = [media.duration_ms]
    if media.video is not None:
        lengths.append(media.video.duration_ms)
    known = [length for length in lengths if length and length > 0]
    return min(known) if known else None


def _now(read: Callable[[], int]) -> int:
    return read()


def import_chapters(
    path: Path,
    media: MediaInfo | None,
    name: str,
    *,
    run_probe: Callable[[Callable[[], int]], int] = _now,
) -> ImportedChapters:
    """The chapters that the file ``path`` gives to the video analysed as ``media`` (``None``:
    not analysed); ``name``: of the title, for messages. :class:`ChapterFileError` when nothing
    can be taken from the file. For picture numbers, ffprobe reads again where the first picture
    of the video comes: ``run_probe`` runs that read (the interface runs it outside its thread).
    """
    found = read_chapter_file(path)
    rate, offset_ms = None, 0
    if found.format is ChapterFileFormat.PICTURES:
        rate = picture_rate(None if media is None else media.video, name)
        assert media is not None  # picture_rate refuses a video that was not analysed
        video = media.path
        offset_ms = run_probe(lambda: _first_picture_ms(video))
    return chapters_from_file(
        found, name=path.name, duration_ms=chapter_limit_ms(media), rate=rate, offset_ms=offset_ms
    )


def summary(imported: ImportedChapters, *more: str) -> str:
    """What the import did, for the user; ``more``: what else to say in the same sentence."""
    count = len(imported.chapters)
    parts = [
        trn(
            "{count} chapitre importé du fichier", "{count} chapitres importés du fichier", count
        ).format(count=count)
    ]
    if imported.rate is not None:
        parts.append(tr("numéros d'images lus à {rate} i/s").format(rate=imported.rate.label))
    if imported.beyond:
        parts.append(
            trn(
                "{count} laissé de côté : après la fin de la vidéo",
                "{count} laissés de côté : après la fin de la vidéo",
                imported.beyond,
            ).format(count=imported.beyond)
        )
    if imported.repeated:
        parts.append(
            trn(
                "{count} laissé de côté : au même instant qu'un autre",
                "{count} laissés de côté : au même instant qu'un autre",
                imported.repeated,
            ).format(count=imported.repeated)
        )
    return " — ".join([*parts, *more]) + "."
