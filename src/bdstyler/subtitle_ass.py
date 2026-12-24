"""ASS and SSA subtitle files (SubStation Alpha), read into the cues of :mod:`bdstyler.subtitles`.

Leaf module, like ``subtitles.py``: no Qt, nothing from the project but the model of a cue. It
reads what ffmpeg's conversion of an ASS stream to SRT keeps, which is what a text track of a video
has always been burned with:

* the text; the italic, bold and underline of the style of the line and of the override tags
  ``{\\i1}``, ``{\\b1}`` and ``{\\u1}`` (``{\\r}`` and ``{\\rStyle}`` give back those of a style);
* the alignment: the ``Alignment`` of the style and the tags ``{\\anN}`` (``{\\aN}`` of SSA); the
  first of them in a line wins, as in libass.

Everything else is read and dropped: colors, fonts, sizes, positions, margins, ``{\\t}``
animations, ``{\\fad}``, ``{\\move}``, karaoke, **unless the track keeps the styles of the file**
(``keep_styles``, release 1.5.0, EXPERIMENTAL): the cues then carry the color of every piece of
text (the ``PrimaryColour`` of the style, ``{\\c}``, ``{\\1c}`` and ``{\\r}``;
:mod:`bdstyler.subtitle_ass_styles` says how a color is read) and a
:class:`~bdstyler.subtitle_layout.Place` (the margins of the style and of the ``Dialogue:`` line,
and the ``{\\pos}`` point), both scaled from the ``PlayResX`` by ``PlayResY`` picture of the script.
Without it the reading is exactly what it has always been.
The ``Layer`` of a line is not drawn; it is read for one thing: a line that another one of a higher
layer repeats, with the same text, times, alignment and place (the copy under the text that gives it
a shadow or an outline of its own) is left out, so that the text is not stacked twice
(:func:`_on_top`).
``{\\p1}`` starts a drawing, which is no text: it is not shown
(ffmpeg's conversion of an embedded stream leaves the commands of a drawing as visible text; that
path is unchanged, a file is read here). ``\\N`` and ``\\n`` are line breaks (libass shows ``\\n``
as a space unless ``WrapStyle`` is 2; ffmpeg's conversion breaks the line for both and so does
this reader), ``\\h`` a no-break space.

Reading is tolerant and counts what it ignores: a line whose fields are too few, a time that is
none, an end that is not after the start, a text of which nothing can be seen. Only the lines
``Dialogue:`` of the ``[Events]`` section are cues; ``Comment:``, the ``;`` comments, the sections
that are not styles or events (``[Fonts]``, ``[Graphics]``) are not looked at. The ``Format:`` lines
say in which order the fields are (the text is the last one and may hold commas); without one, the
order of the format is the usual one. The section ``[V4 Styles]`` is SSA, whose alignments are not
those of the numeric keypad.
"""

from __future__ import annotations

import re
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import NamedTuple

from bdstyler.i18n import tr
from bdstyler.subtitle_ass_styles import DEFAULT_COLOR, parse_color, place_of, play_resolution
from bdstyler.subtitles import (
    BOTTOM_CENTER,
    Cue,
    Line,
    LineBuilder,
    ParsedSubtitles,
    Place,
    SubtitleError,
    clock_seconds,
    decode_text,
    read_file_bytes,
)

__all__ = ["parse_ass", "read_ass"]

_STYLES_SECTIONS = frozenset({"v4 styles", "v4+ styles", "v4++ styles"})
_ASS_STYLE_FORMAT = (
    "name", "fontname", "fontsize", "primarycolour", "secondarycolour", "outlinecolour",
    "backcolour", "bold", "italic", "underline", "strikeout", "scalex", "scaley", "spacing",
    "angle", "borderstyle", "outline", "shadow", "alignment", "marginl", "marginr", "marginv",
    "encoding",
)  # fmt: skip
_SSA_STYLE_FORMAT = (
    "name", "fontname", "fontsize", "primarycolour", "secondarycolour", "tertiarycolour",
    "backcolour", "bold", "italic", "borderstyle", "outline", "shadow", "alignment", "marginl",
    "marginr", "marginv", "alphalevel", "encoding",
)  # fmt: skip
#: The first field is the layer of ASS (see :func:`_on_top`) and the "Marked=0" of SSA (not read).
_EVENT_FORMAT = (
    "layer", "start", "end", "style", "name", "marginl", "marginr", "marginv", "effect", "text",
)  # fmt: skip
#: The alignment of SSA (``\a`` and the style of ``[V4 Styles]``): 1 to 3 bottom, 5 to 7 top and
#: 9 to 11 in the middle, left, center and right; as numbers of the numeric keypad.
_SSA_ALIGNMENT = {1: 1, 2: 2, 3: 3, 5: 7, 6: 8, 7: 9, 9: 4, 10: 5, 11: 6}

_SECTION = re.compile(r"\[([^\]]*)\]")
_TIME = re.compile(r"\d{1,5}:\d{1,2}:\d{1,2}(?:\.\d{1,3})?")
_INTEGER = re.compile(r"\s*([+-]?\d{1,9})")
_ESCAPE = re.compile(r"\\([Nnh])")
#: The name of a tag: a letter or more, or the number of a color or an alpha (``1c``, ``3a``).
_NAME = re.compile(r"[1-4][ac]|[A-Za-z]+")
_PARENTHESIS = re.compile(r"[()]")
#: What ``\b`` takes as a weight: from this one, the letters are bold.
_BOLD_WEIGHT = 600
#: The farthest from the origin (in the pixels of the script) that a ``\pos`` is believed to be: a
#: number beyond it is a mistake, which the picture of the disc would turn into an overflow.
_FARTHEST_POINT = 1_000_000.0


@dataclass(frozen=True, slots=True)
class _Style:
    """What a style says of the text: the three font styles, the alignment (keypad number), the
    color of the letters (``#RRGGBB``) and the margins (left, right, vertical, in the script's
    pixels); the last two are read only by a track that keeps the styles.
    """

    italic: bool = False
    bold: bool = False
    underline: bool = False
    alignment: int = BOTTOM_CENTER
    color: str = DEFAULT_COLOR
    margins: tuple[int, int, int] = (0, 0, 0)


@dataclass(frozen=True, slots=True)
class _Event:
    start: float
    end: float
    style: str  # the key of the style (see _key)
    text: str
    margins: tuple[int, int, int] = (0, 0, 0)  # of the line: 0 is the style's
    layer: int = 0


# --------------------------------------------------------------------------- #
# Reading
# --------------------------------------------------------------------------- #
def read_ass(path: Path, *, keep_styles: bool = False, language: str = "und") -> ParsedSubtitles:
    """Reads and parses an ASS or SSA file; raises :class:`~bdstyler.subtitles.SubtitleError` if
    it is unreadable or holds no subtitle. ``keep_styles``: see :func:`parse_ass`. ``language``:
    that of the track, for a file that is not Unicode.
    """
    text = decode_text(read_file_bytes(path), language)
    parsed = parse_ass(text, keep_styles=keep_styles)
    if not parsed.cues and text.strip():
        raise SubtitleError(
            tr("« {name} » ne contient aucun sous-titre ASS lisible.").format(name=path.name)
        )
    return parsed


def parse_ass(text: str, *, keep_styles: bool = False) -> ParsedSubtitles:
    """ASS or SSA text → subtitles, in chronological order. ``keep_styles``: the pieces of text
    carry their colors and the cues their place (EXPERIMENTAL); otherwise neither is read.
    """
    styles: dict[str, _Style] = {}
    events: list[_Event] = []
    picture: dict[str, str] = {}  # PlayResX and PlayResY of [Script Info]
    skipped = 0
    section = ""  # "info", "styles", "events", or "" for a section that is not looked at
    ssa = False
    style_format: Sequence[str] | None = None
    event_format: Sequence[str] | None = None
    for raw in text.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        line = raw.strip()
        if not line or line.startswith((";", "!:")):
            continue
        if line[0] == "[" and (header := _SECTION.match(line)) is not None:
            name = header[1].strip().lower()
            section = (
                "styles"
                if name in _STYLES_SECTIONS
                else "events"
                if name == "events"
                else "info"
                if name == "script info"
                else ""
            )
            ssa = name == "v4 styles"
            style_format = event_format = None
            continue
        key, _, value = line.partition(":")
        key, value = key.strip().lower(), value.lstrip()
        if section == "info":
            if key in ("playresx", "playresy"):
                picture[key] = value
        elif section == "styles":
            if key == "format":
                style_format = _fields(value)
            elif key == "style":
                row = _row(
                    style_format or (_SSA_STYLE_FORMAT if ssa else _ASS_STYLE_FORMAT),
                    value,
                    whole=False,
                )
                if row is not None and row.get("name"):
                    styles[_key(row["name"])] = _style(row, ssa)
        elif section == "events":
            if key == "format":
                event_format = _fields(value)
            elif key == "dialogue":
                event = _event(_row(event_format or _EVENT_FORMAT, value))
                if event is None:
                    skipped += 1
                else:
                    events.append(event)

    default = styles.get("default", _Style())
    resolution = play_resolution(picture.get("playresx"), picture.get("playresy"))
    layered: list[tuple[Cue, int]] = []
    for event in events:
        base = styles.get(event.style, default)
        said = _lines(event.text, base, styles, keep_styles)
        if said.lines:
            place = None
            if keep_styles:
                (l1, r1, v1), (l2, r2, v2) = event.margins, base.margins
                place = place_of((l1 or l2, r1 or r2, v1 or v2), said.point, resolution)
            layered.append(
                (Cue(event.start, event.end, said.lines, said.alignment, place), event.layer)
            )
        else:
            skipped += 1
    cues = _on_top(layered)
    cues.sort(key=lambda cue: cue.start)  # stable sort: the order of the file breaks ties
    return ParsedSubtitles(tuple(cues), skipped)


def _on_top(layered: Sequence[tuple[Cue, int]]) -> list[Cue]:
    """The cues, less those that a cue of a higher layer covers. Layers are not drawn: a script
    that puts a thick black copy of a line under the line itself (the usual way to give a shadow
    or an outline of its own) would show the text twice, one over the other. A cue with the same
    text, times, alignment and place as another one on a higher layer is that copy, and is left
    out; two cues of one layer are both kept (two voices that say the same word). Nothing is
    counted: the line was read, and what it shows is on the disc.
    """
    keys = [(cue.start, cue.end, cue.text, cue.alignment, cue.place) for cue, _ in layered]
    top: dict[tuple[float, float, str, int, Place | None], int] = {}
    for key, (_, layer) in zip(keys, layered, strict=True):
        top[key] = max(layer, top.get(key, layer))
    return [cue for key, (cue, layer) in zip(keys, layered, strict=True) if layer == top[key]]


def _fields(value: str) -> list[str]:
    return [name.strip().lower() for name in value.split(",")]


def _row(fields: Sequence[str], value: str, *, whole: bool = True) -> dict[str, str] | None:
    """The values of a ``Style:`` or ``Dialogue:`` line by field name; the last field takes what is
    left of the line, commas included. ``None`` if the line has fewer values than fields, unless
    it is not ``whole``: a style that stops early (many tools leave out the last field, the
    encoding) keeps the fields it has, as libass reads it.
    """
    values = value.split(",", len(fields) - 1)
    if whole and len(values) < len(fields):
        return None
    return dict(zip(fields, values, strict=False))  # as many as the line has


def _key(name: str) -> str:
    """How a style is looked up: without case, and without the star some tools put before it."""
    return name.strip().removeprefix("*").lower()


def _integer(text: str | None) -> int | None:
    match = _INTEGER.match(text) if text is not None else None
    return int(match[1]) if match is not None else None


def _style(row: dict[str, str], ssa: bool) -> _Style:
    number = _integer(row.get("alignment"))
    if ssa:
        alignment = _SSA_ALIGNMENT.get(number, BOTTOM_CENTER) if number is not None else 2
    else:
        alignment = number if number is not None and 1 <= number <= 9 else BOTTOM_CENTER
    return _Style(
        italic=bool(_integer(row.get("italic"))),
        bold=bool(_integer(row.get("bold"))),
        underline=bool(_integer(row.get("underline"))),
        alignment=alignment,
        color=parse_color(row.get("primarycolour", "")) or DEFAULT_COLOR,
        margins=_margins(row),
    )


def _margins(row: dict[str, str]) -> tuple[int, int, int]:
    """The left, right and vertical margins of a style or of a ``Dialogue:`` line (0 for one that
    is missing or unreadable)."""
    return (
        _integer(row.get("marginl")) or 0,
        _integer(row.get("marginr")) or 0,
        _integer(row.get("marginv")) or 0,
    )


def _event(row: dict[str, str] | None) -> _Event | None:
    if row is None:
        return None
    start, end = _time(row.get("start")), _time(row.get("end"))
    if start is None or end is None or end <= start or "text" not in row:
        return None
    layer = _integer(row.get("layer")) or 0
    return _Event(start, end, _key(row.get("style", "")), row["text"], _margins(row), layer)


def _time(text: str | None) -> float | None:
    """``H:MM:SS.cc`` → seconds; the fraction is a decimal one, of one to three digits."""
    if text is None or _TIME.fullmatch(text.strip()) is None:
        return None
    return clock_seconds(text.strip())


# --------------------------------------------------------------------------- #
# The text of a line
# --------------------------------------------------------------------------- #
class _Run:
    """The text of one ``Dialogue:`` line as it is read: the style it has at this point, and the
    lines made so far.
    """

    def __init__(self, base: _Style, styles: Mapping[str, _Style], keep_styles: bool) -> None:
        self._base, self._styles, self._keep = base, styles, keep_styles
        self._italic, self._bold, self._underline = base.italic, base.bold, base.underline
        self._color = base.color if keep_styles else None
        self.alignment = base.alignment
        self._aligned = False  # an alignment tag was met: the first one of a line is the one
        self.point: tuple[float, float] | None = None  # the first \pos of the line is the one
        self._drawing = False
        self.builder = LineBuilder()

    def text(self, chunk: str) -> None:
        """Text outside the override blocks, with its escapes."""
        position = 0
        for match in _ESCAPE.finditer(chunk):
            self._add(chunk[position : match.start()])
            self._add("\u00a0" if match[1] == "h" else "\n")
            position = match.end()
        self._add(chunk[position:])

    def _add(self, text: str) -> None:
        if text and not self._drawing:
            self.builder.add(
                text,
                italic=self._italic,
                bold=self._bold,
                underline=self._underline,
                color=self._color,
            )

    def block(self, content: str) -> None:
        """The tags of an override block (what is between the braces)."""
        for name, argument in _tags(content):
            if name == "i":
                self._italic = _flag(argument, self._italic, self._base.italic)
            elif name == "b":
                self._bold = _weight(argument, self._bold, self._base.bold)
            elif name == "u":
                self._underline = _flag(argument, self._underline, self._base.underline)
            elif name == "an":
                self._align(_integer(argument))
            elif name == "a":
                number = _integer(argument)
                self._align(_SSA_ALIGNMENT.get(number) if number is not None else None)
            elif name == "p":
                self._drawing = bool(_integer(argument))
            elif name in ("c", "1c") and self._keep:
                self._paint(argument)
            elif name == "pos" and self._keep:
                self._place(argument)
            elif name[0] == "r":
                self._reset(name[1:] + argument)

    def _paint(self, argument: str) -> None:
        """``{\\c&H0000FF&}``: the color of the letters; no color at all gives back that of the
        style, and what is not a color changes nothing."""
        if not argument.strip():
            self._color = self._base.color
        elif (color := parse_color(argument)) is not None:
            self._color = color

    def _place(self, argument: str) -> None:
        """``{\\pos(x,y)}``: the first one of a line is the one, and two numbers are needed."""
        numbers = argument.split(",")
        if self.point is not None or len(numbers) != 2:
            return
        try:
            x, y = float(numbers[0]), float(numbers[1])
        except ValueError:
            return
        if abs(x) <= _FARTHEST_POINT and abs(y) <= _FARTHEST_POINT:  # false for nan and inf too
            self.point = (x, y)

    def _align(self, number: int | None) -> None:
        if number is not None and 1 <= number <= 9 and not self._aligned:
            self.alignment, self._aligned = number, True

    def _reset(self, style: str) -> None:
        """``{\\r}``: the font styles of the style of the line; ``{\\rName}``: those of ``Name``
        (the style of the line if there is none of that name).
        """
        base = self._styles.get(_key(style), self._base) if style.strip() else self._base
        self._italic, self._bold, self._underline = base.italic, base.bold, base.underline
        if self._keep:
            self._color = base.color


class _Text(NamedTuple):
    """What the text of a ``Dialogue:`` line says: its lines, its alignment, its ``\\pos`` point."""

    lines: tuple[Line, ...]
    alignment: int
    point: tuple[float, float] | None


def _lines(text: str, base: _Style, styles: Mapping[str, _Style], keep_styles: bool) -> _Text:
    """The text of a ``Dialogue:`` line → its lines of styled pieces, its alignment and its point.
    A brace that nothing closes is text, as it is for libass.
    """
    run = _Run(base, styles, keep_styles)
    position = 0
    while (start := text.find("{", position)) >= 0 and (end := text.find("}", start + 1)) >= 0:
        run.text(text[position:start])
        run.block(text[start + 1 : end])
        position = end + 1
    run.text(text[position:])
    return _Text(run.builder.lines(), run.alignment, run.point)


def _tags(block: str) -> Iterator[tuple[str, str]]:
    """The tags of an override block as (name, argument): the name is a run of letters (or the
    ``1c`` of a color), the argument what is between the parentheses that follow it or, without
    any, the text up to the next backslash. A tag of ``{\\t(...)}`` is not met on its own: the
    parentheses are read as one argument.
    """
    i = block.find("\\")
    while i >= 0:
        match = _NAME.match(block, i + 1)
        if match is None:
            i = block.find("\\", i + 1)
        elif block.startswith("(", match.end()):
            end = _closing(block, match.end())
            yield match[0], block[match.end() + 1 : end]
            i = block.find("\\", end + 1)
        else:
            i = block.find("\\", match.end())
            yield match[0], block[match.end() : i if i >= 0 else None]


def _closing(block: str, start: int) -> int:
    """The index of the parenthesis that closes the one at ``start``; the end of the block if
    nothing closes it.
    """
    depth = 0
    for match in _PARENTHESIS.finditer(block, start):
        depth += 1 if match[0] == "(" else -1
        if depth == 0:
            return match.start()
    return len(block)


def _flag(argument: str, current: bool, base: bool) -> bool:
    """The value of ``\\i`` or ``\\u``: 0 off, another number on, no number that of the style, and
    anything else changes nothing.
    """
    if not argument.strip():
        return base
    number = _integer(argument)
    return current if number is None else number != 0


def _weight(argument: str, current: bool, base: bool) -> bool:
    """The value of ``\\b``: 0 off, 1 on, a weight (100 and more) bold from 600, no number that of
    the style; anything else changes nothing.
    """
    if not argument.strip():
        return base
    number = _integer(argument)
    if number is None:
        return current
    if number in (0, 1):
        return bool(number)
    return number >= _BOLD_WEIGHT if number >= 100 else current
