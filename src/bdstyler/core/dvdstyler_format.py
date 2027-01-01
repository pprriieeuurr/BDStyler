"""A DVDStyler project file (``.dvds``) read safely, and the small languages it holds.

A ``.dvds`` file is XML that ``xml.etree`` refuses: it uses the ``xlink:`` prefix without
declaring it. It is read here with expat, without namespaces, into an ``ElementTree``, after the
checks that keep a hostile file harmless: a size and a number of elements, no DOCTYPE and no
entity declaration. Nothing of it is ever run: the DVD commands are only read.

The rest of the module reads what the file holds in text: CSS styles and colors of the SVG of its
menus, SVG transforms, times and the commands of the DVD virtual machine (dvdauthor syntax).
:mod:`bdstyler.core.dvdstyler_import` turns all that into a BDStyler project.
"""

from __future__ import annotations

import math
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path
from typing import NoReturn
from xml.etree import ElementTree
from xml.parsers import expat

from bdstyler.core.chapters import MAX_TIMECODE_MS
from bdstyler.i18n import tr

__all__ = [
    "IMAGE_SUFFIXES",
    "MAX_ELEMENTS",
    "MAX_FILE_BYTES",
    "VIDEO_SUFFIXES",
    "Command",
    "CommandKind",
    "DvdStylerError",
    "Placement",
    "Style",
    "href",
    "integer",
    "is_file",
    "length",
    "number",
    "parse_color",
    "parse_commands",
    "parse_time",
    "placed",
    "read_document",
]

#: The largest project file read: a real one is a few hundred kilobytes at most.
MAX_FILE_BYTES = 10 * 1024 * 1024
#: The largest number of XML elements of a project, and how deep they may nest.
MAX_ELEMENTS = 100_000
_MAX_DEPTH = 64
#: The files that DVDStyler takes as videos and as pictures.
VIDEO_SUFFIXES = frozenset(
    {".3gp", ".asf", ".avi", ".divx", ".dv", ".flv", ".m2t", ".m2ts", ".m2v", ".m4v", ".mkv",
     ".mov", ".mp4", ".mpeg", ".mpg", ".mts", ".ogm", ".ogv", ".ts", ".vob", ".webm", ".wmv"}
)  # fmt: skip
IMAGE_SUFFIXES = frozenset(
    {".bmp", ".gif", ".ico", ".jpeg", ".jpg", ".png", ".ppm", ".svg", ".tif", ".tiff", ".webp",
     ".xpm"}
)  # fmt: skip


class DvdStylerError(Exception):
    """A file that cannot be imported: unreadable, refused or not a DVDStyler project."""


def read_document(path: Path) -> ElementTree.Element:
    """The root element of the DVDStyler project ``path``; raises :class:`DvdStylerError`."""
    try:
        with path.open("rb") as stream:
            data = stream.read(MAX_FILE_BYTES + 1)
    except OSError as exc:
        raise DvdStylerError(tr("Fichier illisible : {error}").format(error=exc)) from exc
    if len(data) > MAX_FILE_BYTES:
        raise DvdStylerError(
            tr("Fichier trop gros pour un projet DVDStyler (plus de {size} Mio).").format(
                size=MAX_FILE_BYTES // (1024 * 1024)
            )
        )
    root = _parse(data)
    if root.tag != "dvdstyler":
        raise DvdStylerError(tr("Ce fichier n'est pas un projet DVDStyler (.dvds)."))
    return root


def _parse(data: bytes) -> ElementTree.Element:
    """``data`` as an element tree, the ``svg:`` prefix of the element names left out. Without
    namespaces: a prefix that nothing declares (``xlink:``) is part of the name.
    """
    builder = ElementTree.TreeBuilder()
    parser = expat.ParserCreate()
    parser.buffer_text = True
    count = 0
    depth = 0

    def start(tag: str, attributes: dict[str, str]) -> None:
        nonlocal count, depth
        count += 1
        depth += 1
        if count > MAX_ELEMENTS or depth > _MAX_DEPTH:
            raise DvdStylerError(tr("Fichier trop complexe pour un projet DVDStyler : refusé."))
        builder.start(tag.removeprefix("svg:"), attributes)

    def end(tag: str) -> None:
        nonlocal depth
        depth -= 1
        builder.end(tag.removeprefix("svg:"))

    def refuse(*_declaration: object) -> NoReturn:
        raise DvdStylerError(tr("Fichier refusé : il déclare un DOCTYPE ou des entités XML."))

    parser.StartElementHandler = start
    parser.EndElementHandler = end
    parser.CharacterDataHandler = builder.data
    parser.StartDoctypeDeclHandler = refuse
    parser.EntityDeclHandler = refuse
    try:
        parser.Parse(data, True)
    except expat.ExpatError as exc:
        raise DvdStylerError(
            tr("Fichier XML invalide (ligne {line}).").format(line=exc.lineno)
        ) from exc
    except (LookupError, ValueError) as exc:  # an encoding that expat cannot read
        raise DvdStylerError(tr("Fichier XML invalide : encodage non pris en charge.")) from exc
    return builder.close()


# --------------------------------------------------------------------------- #
# Values
# --------------------------------------------------------------------------- #
_INTEGER = re.compile(r"\s*(-?\d{1,9})\s*")
_NUMBER = re.compile(r"\s*([-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d{1,3})?)\s*")
#: The units of a length of SVG that are read.
_UNITS = ("%", "px", "pt", "em")
#: Values beyond this are no position of a menu that any DVD could show.
_LARGEST = 1_000_000.0


def integer(text: str | None) -> int | None:
    """``text`` as a whole number, ``None`` when it is not one."""
    match = _INTEGER.fullmatch(text or "")
    return int(match[1]) if match else None


def number(text: str | None) -> float | None:
    """``text`` as a finite number of a reasonable size, ``None`` otherwise."""
    match = _NUMBER.fullmatch(text or "")
    if not match:
        return None
    value = float(match[1])
    return value if math.isfinite(value) and abs(value) <= _LARGEST else None


def length(text: str | None, reference: float, default: float) -> float:
    """An SVG length in user units: a percentage is of ``reference``, ``pt`` are 4/3 of them;
    ``default`` for none, or one that cannot be read.
    """
    written = (text or "").strip()
    unit = next((each for each in _UNITS if written.endswith(each)), "")
    value = number(written.removesuffix(unit))
    if value is None:
        return default
    if unit == "%":
        return value * reference / 100
    if unit == "pt":
        return value * 4 / 3
    return value


def is_file(path: Path) -> bool:
    """Whether ``path`` is a file that is there; a name that the system refuses is not one."""
    try:
        return path.is_file()
    except (OSError, ValueError):
        return False


def href(element: ElementTree.Element) -> str:
    """What an element points to: ``xlink:href`` (``href`` of SVG 2)."""
    return (element.get("xlink:href") or element.get("href") or "").strip()


_NAMED_COLORS = {
    "aqua": "00ffff", "black": "000000", "blue": "0000ff", "cyan": "00ffff",
    "fuchsia": "ff00ff", "gray": "808080", "green": "008000", "grey": "808080",
    "lime": "00ff00", "magenta": "ff00ff", "maroon": "800000", "navy": "000080",
    "olive": "808000", "orange": "ffa500", "purple": "800080", "red": "ff0000",
    "silver": "c0c0c0", "teal": "008080", "white": "ffffff", "yellow": "ffff00",
}  # fmt: skip
_RGB = re.compile(r"rgba?\(([^)]*)\)")


def parse_color(text: str | None) -> tuple[int, int, int, int] | None:
    """A color of CSS as ``(red, green, blue, alpha)``; ``None`` for no paint (``none``,
    ``transparent``) and for what is not a color (a gradient ``url(...)``).
    """
    value = (text or "").strip().lower()
    value = f"#{_NAMED_COLORS[value]}" if value in _NAMED_COLORS else value
    if value.startswith("#"):
        digits = value[1:]
        if len(digits) in (3, 4):
            digits = "".join(digit * 2 for digit in digits)
        if len(digits) == 6:
            digits += "ff"
        if len(digits) != 8 or any(digit not in "0123456789abcdef" for digit in digits):
            return None
        red, green, blue, alpha = (int(digits[i : i + 2], 16) for i in (0, 2, 4, 6))
        return red, green, blue, alpha
    match = _RGB.fullmatch(value)
    if not match:
        return None
    parts = [part for part in re.split(r"[\s,/]+", match[1].strip()) if part]
    if len(parts) not in (3, 4):
        return None
    channels = [length(part, 255, -1) for part in parts[:3]]
    opacity = length(parts[3], 1, -1) if len(parts) == 4 else 1.0
    if min(channels) < 0 or opacity < 0:
        return None
    red, green, blue = (round(min(channel, 255)) for channel in channels)
    return red, green, blue, round(min(opacity, 1.0) * 255)


# --------------------------------------------------------------------------- #
# The style of the SVG of a menu
# --------------------------------------------------------------------------- #
_PRESENTATION = (
    "display",
    "fill",
    "fill-opacity",
    "font-family",
    "font-size",
    "font-style",
    "font-weight",
    "opacity",
    "stroke",
    "stroke-opacity",
    "stroke-width",
    "text-anchor",
    "visibility",
)
#: Those that the children of an element inherit (``opacity`` and ``display`` work otherwise).
_INHERITED = frozenset(_PRESENTATION) - {"display", "opacity"}


def _css(text: str) -> dict[str, str]:
    """The declarations of a ``style`` attribute."""
    found = {}
    for declaration in text.split(";"):
        name, separator, value = declaration.partition(":")
        if separator:
            found[name.strip().lower()] = value.strip()
    return found


def _fraction(text: str | None) -> float:
    """An opacity (``0.5``, ``50%``) from 0 to 1; 1 when there is none or it cannot be read."""
    return min(max(length(text, 1.0, 1.0), 0.0), 1.0)


@dataclass(frozen=True)
class Style:
    """The style that an element of the SVG of a menu has, inherited values included."""

    values: Mapping[str, str] = field(default_factory=dict)
    #: The product of the ``opacity`` of the element and of those above it.
    opacity: float = 1.0
    #: ``display: none`` on the element or above it.
    removed: bool = False

    def of(self, element: ElementTree.Element) -> Style:
        """The style of ``element``, a child of the element of this style: its attributes, then
        its ``style``, over what it inherits.
        """
        own = {
            name: value
            for name in _PRESENTATION
            if (value := element.get(name)) is not None and value.strip()
        }
        own.update(_css(element.get("style", "")))
        values = dict(self.values)
        values.update(
            (name, value)
            for name, value in own.items()
            if name in _INHERITED and value != "inherit"
        )
        return Style(
            values=values,
            opacity=self.opacity * _fraction(own.get("opacity")),
            removed=self.removed or own.get("display") == "none",
        )

    def get(self, name: str, default: str = "") -> str:
        return self.values.get(name, default)

    @property
    def hidden(self) -> bool:
        return self.removed or self.get("visibility") in ("hidden", "collapse")

    def paint(self, name: str, default: str = "none") -> tuple[int, int, int, int] | None:
        """The color of ``fill`` or ``stroke`` with its opacities applied, ``None`` for none."""
        color = parse_color(self.get(name, default))
        if color is None:
            return None
        red, green, blue, alpha = color
        opacity = self.opacity * _fraction(self.values.get(f"{name}-opacity"))
        return red, green, blue, round(alpha * opacity)


# --------------------------------------------------------------------------- #
# Positions
# --------------------------------------------------------------------------- #
#: A name and its arguments. A match starts where its name does, and its arguments hold no
#: parenthesis: a long value is read in one pass.
_TRANSFORM = re.compile(r"(?<![a-zA-Z])([a-zA-Z]+)\s*\(([^()]*)\)")


@dataclass(frozen=True, slots=True)
class Placement:
    """A box placed by an SVG ``transform``: the box, turned by ``angle`` degrees clockwise about
    its centre.
    """

    x: float
    y: float
    width: float
    height: float
    angle: float = 0.0
    #: The transform scales or skews, which is left out.
    partial: bool = False


def placed(x: float, y: float, width: float, height: float, transform: str) -> Placement:
    """Where the box ``x, y, width, height`` is once ``transform`` moved and turned it: its
    ``translate`` and ``rotate``, applied as SVG does, the last one first.
    """
    cx, cy = x + width / 2, y + height / 2
    angle = 0.0
    partial = False
    for name, arguments in reversed(_TRANSFORM.findall(transform or "")):
        values = [number(value) for value in re.split(r"[\s,]+", arguments.strip()) if value]
        numbers = [value for value in values if value is not None]
        if len(numbers) != len(values):
            partial = True
        elif name == "translate" and len(numbers) in (1, 2):
            cx += numbers[0]
            cy += numbers[1] if len(numbers) == 2 else 0
        elif name == "rotate" and len(numbers) in (1, 3):
            turn = math.radians(numbers[0])
            pivot_x, pivot_y = numbers[1:] if len(numbers) == 3 else (0.0, 0.0)
            dx, dy = cx - pivot_x, cy - pivot_y
            cx = pivot_x + dx * math.cos(turn) - dy * math.sin(turn)
            cy = pivot_y + dx * math.sin(turn) + dy * math.cos(turn)
            angle += numbers[0]
        else:
            partial = True
    return Placement(cx - width / 2, cy - height / 2, width, height, angle % 360, partial)


# --------------------------------------------------------------------------- #
# Times
# --------------------------------------------------------------------------- #
_TIME_PART = re.compile(r"\d{1,9}(\.\d{0,6})?")


def parse_time(text: str, frame_rate: float = 25.0) -> int | None:
    """A time of a DVDStyler project in milliseconds: seconds, ``M:SS``, ``H:MM:SS`` (with a
    fraction of second) or ``H:MM:SS:FF``, whose frames are at ``frame_rate``; ``None`` for
    anything else.
    """
    parts = text.strip().split(":")
    if len(parts) > 4 or not all(_TIME_PART.fullmatch(part) for part in parts):
        return None
    frames = float(parts.pop()) / frame_rate if len(parts) == 4 else 0.0
    seconds = 0.0
    for part in parts:
        seconds = seconds * 60 + float(part)
    milliseconds = round((seconds + frames) * 1000)
    return milliseconds if milliseconds <= MAX_TIMECODE_MS else None


# --------------------------------------------------------------------------- #
# The commands of the DVD virtual machine
# --------------------------------------------------------------------------- #
class CommandKind(StrEnum):
    """What a command of dvdauthor does, as far as a Blu-ray disc can follow it."""

    TITLE = "title"  # jump or call to a title
    MENU = "menu"  # jump or call to a menu
    CHAPTER = "chapter"  # to a chapter of the title playing
    CELL = "cell"  # to a cell: DVDStyler loops a menu with it
    LAST_MENU = "last_menu"
    NEXT_TITLE = "next_title"
    AUDIO = "audio"  # number: the track, from 0
    SUBTITLE = "subtitle"  # number: 64 + the track from 0 to show it, below 64 for none
    BUTTON = "button"  # number: the highlighted button times 1024
    EXIT = "exit"
    RESUME = "resume"
    OTHER = "other"  # registers, conditions: not followed


@dataclass(frozen=True, slots=True)
class Command:
    kind: CommandKind
    #: As written, shortened, for the notes.
    text: str
    #: The domain of the target: -1 for the VMGM, 0... for a titleset, ``None``: that of the
    #: command.
    domain: int | None = None
    #: Menu or title (from 1), chapter or cell (from 1), or the value set.
    number: int | None = None
    #: The chapter of the title jumped to, from 1.
    chapter: int | None = None
    #: The entry of the menu jumped to (``root``, ``title``, ``audio``...).
    entry: str = ""


_JUMP = re.compile(
    r"(?:jump|call)"
    r"(?:\s+(?P<vmgm>vmgm)|\s+titleset\s+(?P<titleset>\d{1,4}))?"
    r"\s+(?:"
    r"menu(?:\s+entry\s+(?P<entry>[a-z]+)|\s+(?P<menu>\d{1,4}))?"
    r"|title\s+(?P<title>\d{1,4})(?:\s+chapter\s+(?P<of_title>\d{1,4}))?"
    r"|(?P<last>last\s+menu)"
    r"|(?P<next>next\s+title)"
    r"|chapter\s+(?P<chapter>\d{1,4})"
    r"|(?:cell|program)\s+(?P<cell>\d{1,4})"
    r")(?:\s+resume\s+\d{1,4})?"
)
_SET = re.compile(
    r"(?P<name>audio|subtitle|button)\s*=\s*(?P<value>\d{1,6})(?:\s*\*\s*(?P<factor>\d{1,6}))?"
)
#: A comment, up to the end of the text when it is not closed: looking for the end of each
#: "/*" again would take a time that grows with the square of the length of the script.
_COMMENT = re.compile(r"/\*.*?(?:\*/|\Z)", re.DOTALL)
_CONDITION = re.compile(r"\bif\b|\{", re.IGNORECASE)
_SHOWN_COMMAND = 80


def parse_commands(text: str | None) -> list[Command]:
    """The commands of ``text``, separated by ``;``. A script with a condition is a single
    command that is not followed (``OTHER``).
    """
    script = _COMMENT.sub(" ", text or "").strip()
    if not script:
        return []
    if _CONDITION.search(script):
        return [Command(CommandKind.OTHER, _shortened(script))]
    commands = []
    for part in script.split(";"):
        if words := " ".join(part.split()):
            commands.append(_command(words.lower(), _shortened(words)))
    return commands


def _shortened(text: str) -> str:
    text = " ".join(text.split())
    return text if len(text) <= _SHOWN_COMMAND else text[: _SHOWN_COMMAND - 1] + "…"


def _command(words: str, text: str) -> Command:
    if words in (CommandKind.EXIT, CommandKind.RESUME):
        return Command(CommandKind(words), text)
    if match := _SET.fullmatch(words):
        value = int(match["value"]) * int(match["factor"] or 1)
        return Command(CommandKind(match["name"]), text, number=value)
    match = _JUMP.fullmatch(words)
    if not match:
        return Command(CommandKind.OTHER, text)
    domain = -1 if match["vmgm"] else None
    if match["titleset"]:
        domain = int(match["titleset"]) - 1
    if match["title"]:
        chapter = integer(match["of_title"])
        return Command(CommandKind.TITLE, text, domain, int(match["title"]), chapter)
    if match["last"]:
        return Command(CommandKind.LAST_MENU, text)
    if match["next"]:
        return Command(CommandKind.NEXT_TITLE, text)
    if match["chapter"]:
        return Command(CommandKind.CHAPTER, text, number=int(match["chapter"]))
    if match["cell"]:
        return Command(CommandKind.CELL, text, number=int(match["cell"]))
    return Command(
        CommandKind.MENU,
        text,
        domain,
        integer(match["menu"]),
        entry=match["entry"] or "",
    )
