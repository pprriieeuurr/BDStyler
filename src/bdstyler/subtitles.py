"""Text subtitles: the model of a cue, reading SRT files and flattening the timing.

Leaf module, like ``tasks.py``: it imports nothing from the project nor from Qt, to serve the
interface (preview, number of subtitles) as well as the compilation (rendering as PGS images).
The other text formats read into the same model: ASS and SSA (:mod:`bdstyler.subtitle_ass`),
WebVTT (:mod:`bdstyler.subtitle_vtt`), chosen by the suffix of the file
(:mod:`bdstyler.subtitle_files`); their readers build their lines with :class:`LineBuilder` and
:func:`cue_lines` of this module.

Three steps:

* :func:`read_srt` / :func:`parse_srt`: SRT text → :class:`Cue` (start, end, styled lines,
  alignment). Reading is tolerant — files without an empty line between the blocks, missing
  numbers, one-digit hours, dot instead of comma, microseconds, UTF-8, UTF-16 or Windows-1252
  encoding (Windows-1250 or ISO 8859-2 for a Polish track) —
  and counts what it ignores (unreadable or reversed timing, empty text, or text made of
  characters that draw nothing) instead of failing;
* recognized styles: ``<i>``, ``<b>``, ``<u>`` (and ``{\\i1}``, ``{\\b1}``, ``{\\u1}``),
  ``{\\anN}`` alignment (numeric keypad, 2 = bottom center); colors (``<font>``) and the
  other tags are removed, their text kept;
* :func:`screens`: overlapping subtitles are **merged** into successive "screens" that no
  longer overlap (a PGS stream only shows one composition at a time): during an overlap,
  both texts are shown together, the most recent one above (as libass does). Screens too
  short to be read — and for a player to have time to decode them — are discarded.
"""

from __future__ import annotations

import codecs
import itertools
import math
import re
import unicodedata
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path

from bdstyler.i18n import tr
from bdstyler.subtitle_layout import Place, block_origin

__all__ = [
    "BOX_OPACITY",
    "MIN_DISPLAY_S",
    "Block",
    "Cue",
    "Line",
    "LineBuilder",
    "ParsedSubtitles",
    "Picture",
    "Place",
    "Rect",
    "Screen",
    "Span",
    "SubtitleError",
    "SubtitleStyle",
    "box_rectangles",
    "clock_seconds",
    "cue_lines",
    "decode_text",
    "merged_blocks",
    "outline_directions",
    "parse_srt",
    "read_file_bytes",
    "read_srt",
    "screens",
]

#: Minimum duration of a screen (s): below that, unreadable, and a Blu-ray player needs about
#: five frames between two subtitle compositions to decode the next one.
MIN_DISPLAY_S = 0.2
#: Default alignment (numeric keypad, like ``{\\anN}``): bottom center.
BOTTOM_CENTER = 2

_TIMING = re.compile(
    r"^\s*(?P<start>\d{1,3}:\d{1,2}(?::\d{1,2})?(?:[.,]\d+)?)\s*-->\s*"
    r"(?P<end>\d{1,3}:\d{1,2}(?::\d{1,2})?(?:[.,]\d+)?)"
)
_INDEX = re.compile(r"^\s*\d+\s*$")
#: Recognized tags: ``<i>``, ``<b>``, ``<u>``, ``<s>``, ``<font …>``, ``<br>``, and the ASS
#: blocks ``{\…}``; any other ``<…>`` ("a < b") or ``{…}`` stays text.
_TAG = re.compile(r"<(/?)(i|b|u|s|font|br)\b[^>]*>|\{(\\[^}]*)\}", re.IGNORECASE)
_OVERRIDE = re.compile(r"\\([a-zA-Z]+)(\d*)")
#: Unicode categories of the characters that draw nothing: format marks (zero-width space,
#: direction marks, soft hyphen, a byte order mark left inside a file) and control characters.
_INVISIBLE = frozenset({"Cf", "Cc"})


class SubtitleError(ValueError):
    """Unreadable subtitle file; the message is addressed to the user."""


# --------------------------------------------------------------------------- #
# Data
# --------------------------------------------------------------------------- #
@dataclass(frozen=True, slots=True)
class Span:
    """Piece of a line in a single style. ``color`` (``#RRGGBB``) is the color of its letters when
    the file says one and the track keeps it (an ASS or SSA file whose styles are kept, release
    1.5.0, EXPERIMENTAL); ``None``: the color of the look of the track.
    """

    text: str
    italic: bool = False
    bold: bool = False
    underline: bool = False
    color: str | None = None


#: A subtitle line: pieces of possibly different styles.
Line = tuple[Span, ...]


@dataclass(frozen=True, slots=True)
class Cue:
    """A subtitle of the file: shown from ``start`` to ``end`` (seconds)."""

    start: float
    end: float
    lines: tuple[Line, ...]
    alignment: int = BOTTOM_CENTER  # numeric keypad: 1–3 bottom, 4–6 middle, 7–9 top
    #: Where the file puts the cue (its margins, its ``\pos``) when the track keeps the styles of
    #: the file; ``None``: where the look of the disc puts the alignment.
    place: Place | None = None

    @property
    def text(self) -> str:
        return "\n".join("".join(span.text for span in line) for line in self.lines)


@dataclass(frozen=True, slots=True)
class Block:
    """Lines shown together at the same place in the picture."""

    alignment: int
    lines: tuple[Line, ...]
    place: Place | None = None


@dataclass(frozen=True, slots=True)
class Screen:
    """What is on screen from ``start`` to ``end``: one or more blocks (one per alignment and
    place)."""

    start: float
    end: float
    blocks: tuple[Block, ...]


@dataclass(frozen=True, slots=True)
class ParsedSubtitles:
    cues: tuple[Cue, ...]
    #: Ignored blocks (unreadable or reversed timing, empty text, nothing that can be seen).
    skipped: int = 0


@dataclass(frozen=True, slots=True)
class SubtitleStyle:
    """Appearance of the rendered subtitles, for a ``frame_width`` × ``frame_height`` picture.

    Rendering is done in **white** outlined with **black** (antialiasing included): the real
    colors (``fill`` and ``outline``, ``#RRGGBB``) are only applied to the palette of the PGS
    stream. The box behind the text, when there is one (``box``), is black as well, at
    :data:`BOX_OPACITY`, under the outline: it takes the color of the outline, which is black.
    """

    font_family: str = ""  # empty: the system's sans-serif font
    size_px: int = 54  # height of the font (5 % of a 1080-line picture)
    outline_px: float = 3.0
    line_spacing: float = 1.08
    margin_bottom: int = 72  # within the title safe area (90 % of the picture)
    margin_top: int = 72
    margin_side: int = 96
    fill: str = "#FFFFFF"
    outline: str = "#000000"
    frame_width: int = 1920
    frame_height: int = 1080
    #: Padding (pixels) of the black box behind the text, on each side of each line; 0: no box.
    #: The margins are the distance to the text area: the box grows outward from it, so whoever
    #: builds the style (``core/subtitle_look.py``) adds the padding to them.
    box: int = 0


#: Largest outline radius (pixels) that sixteen shifted copies of the text draw smoothly; the
#: default look of every size (at most 65 / 18 = 3.6 pixels on a 1080-line picture) stays below it.
SMOOTH_OUTLINE_PX = 4.0


def outline_directions(radius: float) -> int:
    """How many shifted copies of the text make an outline of ``radius`` pixels, for both
    renderers: 16 up to :data:`SMOOTH_OUTLINE_PX`, which is what the subtitles have always had,
    and 32 above it, where sixteen copies would show scallops along the diagonals of the letters
    (measured on the thick outline of the largest letters: 6.5 pixels).
    """
    return 16 if radius <= SMOOTH_OUTLINE_PX else 32


#: Opacity (0 to 255) of the box behind the text. 153 is 9 times 17: exactly the alpha of the ninth
#: of the fifteen levels of opacity of the palette of ``bdmv/pgs.py``, so the black of the box has
#: an entry of its own and is not rounded to another level: a fixed value, not a choice.
BOX_OPACITY = 153

#: A rectangle of the picture, in pixels: left, top, right and bottom, the last two excluded.
Rect = tuple[int, int, int, int]
#: Float noise of the layout (a margin plus a height that is a sum of line heights) that must not
#: turn a pixel row that the box ends on into one more.
_EDGE = 1e-6


def box_rectangles(
    rows: Iterable[tuple[float, float, float, float]], style: SubtitleStyle
) -> list[Rect]:
    """The box behind the text: each line (``rows``: left, top, right and bottom of the room it
    takes) made ``style.box`` pixels larger on every side and cut to the picture, then their
    union cut into rectangles that do not overlap. Two lines laid one over the other, translucent
    as the box is, would be darker where they meet; with the union, every pixel of the box is
    drawn once, whatever the widths of the lines (a staircase for a centered text).

    Both renderers draw what this gives: one function, so that they cannot disagree on the shape.
    Rectangles are sorted from the top, then from the left; an empty ``rows`` gives none.
    """
    pad = style.box
    padded: list[Rect] = []
    for left, top, right, bottom in rows:
        rect = (
            max(0, math.floor(left - pad + _EDGE)),
            max(0, math.floor(top - pad + _EDGE)),
            min(style.frame_width, math.ceil(right + pad - _EDGE)),
            min(style.frame_height, math.ceil(bottom + pad - _EDGE)),
        )
        if rect[0] < rect[2] and rect[1] < rect[3]:  # a line out of the picture draws nothing
            padded.append(rect)
    # Slice the picture where a rectangle starts or ends: in each slice, the spans of the
    # rectangles that cover it are merged, so they cannot overlap.
    levels = sorted({y for _, top, _, bottom in padded for y in (top, bottom)})
    slices: list[Rect] = []
    for top, bottom in itertools.pairwise(levels):
        merged: list[list[int]] = []
        for left, right in sorted((x, r) for x, t, r, b in padded if t <= top and bottom <= b):
            if merged and left <= merged[-1][1]:
                merged[-1][1] = max(merged[-1][1], right)
            else:
                merged.append([left, right])
        slices += [(left, top, right, bottom) for left, right in merged]
    # a slice that continues the one above it (same span, touching) is one rectangle with it
    pieces: list[Rect] = []
    for left, top, right, bottom in slices:
        above = next(
            (
                i
                for i, piece in enumerate(pieces)
                if piece[0] == left and piece[2] == right and piece[3] == top
            ),
            None,
        )
        if above is None:
            pieces.append((left, top, right, bottom))
        else:
            pieces[above] = (left, pieces[above][1], right, bottom)
    return sorted(pieces, key=lambda piece: (piece[1], piece[0]))


@dataclass(frozen=True, slots=True)
class Picture:
    """Rendered image of a screen: RGBA pixels (``width`` × ``height``) placed at (``x``, ``y``)."""

    rgba: bytes = field(repr=False)
    width: int
    height: int
    x: int
    y: int


# --------------------------------------------------------------------------- #
# Reading
# --------------------------------------------------------------------------- #
#: The bytes that ISO 8859-2 reads as Ą ą Ś ś Ź ź, where Windows-1250 has signs that a Polish
#: text hardly holds.
_ISO_8859_2_POLISH = frozenset(b"\xa1\xa6\xac\xb1\xb6\xbc")
#: Where Windows-1250 has letters and quotes (Ś, Ź, „ ” …), ISO 8859-2 only has control codes.
_CONTROL_CODES = frozenset(range(0x80, 0xA0))


def _legacy_encoding(data: bytes, language: str) -> str:
    """The encoding of a file that is neither UTF-8 nor UTF-16: Windows-1252, and for a track in
    Polish Windows-1250, or ISO 8859-2 where the bytes say so.
    """
    if language != "pol":
        return "cp1252"
    present = frozenset(data)
    if present & _ISO_8859_2_POLISH and not present & _CONTROL_CODES:
        return "iso8859_2"
    return "cp1250"


def decode_text(data: bytes, language: str = "und") -> str:
    """Bytes of a text file → text: UTF-8/UTF-16 byte order mark, otherwise UTF-8, otherwise
    Windows-1252 (old French files), or, for a track in ``language`` "pol", the Windows-1250 or
    ISO 8859-2 of old Polish files. It never fails: a file that starts with a UTF-8 mark but holds
    other bytes (a hand-edited script) is read in one of these, and what a UTF-16 file has of
    truncated or unpaired bytes becomes the replacement character.
    """
    if data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        return data.decode("utf-16", errors="replace")
    if data.startswith(codecs.BOM_UTF8):
        data = data[len(codecs.BOM_UTF8) :]
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return data.decode(_legacy_encoding(data, language), errors="replace")


def read_file_bytes(path: Path) -> bytes:
    """The content of a subtitle file; raises :class:`SubtitleError` if it cannot be read."""
    try:
        return path.read_bytes()
    except OSError as exc:
        raise SubtitleError(
            tr("Lecture impossible de « {name} » : {error}").format(name=path.name, error=exc)
        ) from exc


def read_srt(path: Path, *, language: str = "und") -> ParsedSubtitles:
    """Reads and parses an SRT file; raises :class:`SubtitleError` if it is unreadable.
    ``language``: that of the track, for a file that is not Unicode (:func:`decode_text`).
    """
    data = read_file_bytes(path)
    parsed = parse_srt(decode_text(data, language))
    if not parsed.cues and data.strip():
        raise SubtitleError(
            tr("« {name} » ne contient aucun sous-titre SRT lisible.").format(name=path.name)
        )
    return parsed


def parse_srt(text: str) -> ParsedSubtitles:
    """SRT text → subtitles, in chronological order."""
    cues: list[Cue] = []
    skipped = 0
    timing: re.Match[str] | None = None
    body: list[str] = []

    def flush() -> None:
        nonlocal skipped
        if timing is None:
            return
        cue = _cue(timing, body)
        if cue is None:
            skipped += 1
        else:
            cues.append(cue)

    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    for number, line in enumerate(lines):
        match = _TIMING.match(line)
        if match is not None:
            flush()
            timing, body = match, []
            continue
        if timing is None:
            continue  # before the first timing: number, stray lines
        nxt = lines[number + 1] if number + 1 < len(lines) else ""
        if _INDEX.match(line) and _TIMING.match(nxt):
            continue  # number of the next block (file without an empty line between the blocks)
        body.append(line)
    flush()
    cues.sort(key=lambda cue: cue.start)  # stable sort: the order of the file breaks ties
    return ParsedSubtitles(tuple(cues), skipped)


def clock_seconds(text: str) -> float | None:
    """``HH:MM:SS,mmm`` (or ``MM:SS.mmm``, ``H:MM:SS.cc``…) → seconds; what follows the
    milliseconds (the microseconds some tools write) is dropped; ``None`` for a time that is
    none (minutes or seconds of 60 or more, no number).
    """
    whole, _, fraction = text.replace(",", ".").partition(".")
    parts = whole.split(":")
    try:
        numbers = [int(part) for part in parts]
        millis = int(fraction.ljust(3, "0")[:3]) if fraction else 0
    except ValueError:
        return None
    if len(numbers) == 2:
        numbers.insert(0, 0)
    if len(numbers) != 3 or min(numbers) < 0:
        return None
    hours, minutes, seconds = numbers
    if minutes >= 60 or seconds >= 60:
        return None
    return hours * 3600 + minutes * 60 + seconds + millis / 1000


def _cue(timing: re.Match[str], body: list[str]) -> Cue | None:
    start, end = clock_seconds(timing.group("start")), clock_seconds(timing.group("end"))
    while body and not body[-1].strip():
        body.pop()
    while body and not body[0].strip():
        body.pop(0)
    if start is None or end is None or end <= start or not body:
        return None
    lines, alignment = _styled_lines("\n".join(body))
    if not lines:
        return None
    return Cue(start=start, end=end, lines=lines, alignment=alignment)


def _visible(text: str) -> bool:
    """Whether ``text`` holds a character that can be seen: neither a space nor a format or
    control character (zero-width space, direction mark, soft hyphen…).
    """
    return any(not char.isspace() and unicodedata.category(char) not in _INVISIBLE for char in text)


def _styled_lines(text: str) -> tuple[tuple[Line, ...], int]:
    """Tagged text → lines of styled pieces, and the ``{\\anN}`` alignment if any."""
    text = text.replace("\\N", "\n").replace("\\n", "\n").replace("\\h", "\u00a0")
    italic = bold = underline = False
    alignment = BOTTOM_CENTER
    builder = LineBuilder()
    position = 0
    for match in _TAG.finditer(text):
        builder.add(text[position : match.start()], italic=italic, bold=bold, underline=underline)
        position = match.end()
        closing, name, override = match.groups()
        if name is not None:
            state = not closing
            tag = name.lower()
            if tag == "i":
                italic = state
            elif tag == "b":
                bold = state
            elif tag == "u":
                underline = state
            elif tag == "br":
                builder.add("\n")
        elif override is not None:
            for key, value in _OVERRIDE.findall(override):
                if key == "an" and value and 1 <= int(value) <= 9:
                    alignment = int(value)
                elif key == "i" and value:
                    italic = value != "0"
                elif key == "b" and value:
                    bold = value != "0"
                elif key == "u" and value:
                    underline = value != "0"
    builder.add(text[position:], italic=italic, bold=bold, underline=underline)
    return builder.lines(), alignment


class LineBuilder:
    """Pieces of text, each in a style, laid in lines: what the readers of the text formats build
    the lines of a cue with. Neighbouring pieces of the same style are one piece, and a line
    break in a piece starts a new line. The text of a piece is kept in a list and joined once, so
    that a line of many small pieces is read in linear time.
    """

    def __init__(self) -> None:
        self._lines: list[list[tuple[tuple[bool, bool, bool, str | None], list[str]]]] = [[]]

    def add(
        self,
        text: str,
        *,
        italic: bool = False,
        bold: bool = False,
        underline: bool = False,
        color: str | None = None,
    ) -> None:
        style = (italic, bold, underline, color)
        for k, piece in enumerate(text.split("\n")):
            if k:
                self._lines.append([])
            if piece:
                line = self._lines[-1]
                if line and line[-1][0] == style:
                    line[-1][1].append(piece)
                else:
                    line.append((style, [piece]))

    def lines(self) -> tuple[Line, ...]:
        """The lines of the cue, as :func:`cue_lines` makes them."""
        return cue_lines(
            tuple(Span("".join(chunks), *style) for style, chunks in line) for line in self._lines
        )


def cue_lines(lines: Iterable[Sequence[Span]]) -> tuple[Line, ...]:
    """The lines of a cue from the lines that were read: the blanks at the ends of each line
    removed, and the lines that draw nothing dropped. A screen of such lines alone would leave the
    renderer without a picture, which the compilation takes for a broken rendering.
    """
    trimmed = (tuple(_trimmed(line)) for line in lines)
    return tuple(line for line in trimmed if any(_visible(span.text) for span in line))


def _trimmed(spans: Sequence[Span]) -> list[Span]:
    """Removes the blanks at the start and end of a line (without touching the inner blanks)."""
    result = list(spans)
    while result and not result[0].text.strip():
        result.pop(0)
    while result and not result[-1].text.strip():
        result.pop()
    if result:
        result[0] = replace(result[0], text=result[0].text.lstrip())
        result[-1] = replace(result[-1], text=result[-1].text.rstrip())  # may be the first one
    return result


# --------------------------------------------------------------------------- #
# Screens
# --------------------------------------------------------------------------- #
def screens(
    cues: Iterable[Cue],
    *,
    duration: float | None = None,
    min_display: float = MIN_DISPLAY_S,
) -> list[Screen]:
    """Subtitles (which may overlap) → successive screens that do not overlap.

    ``duration``: end of the video; whatever goes beyond is cut. A screen shorter than
    ``min_display`` is discarded (the previous one then stays shown until the next one, without
    flicker, when they touch).
    """
    kept = []
    for cue in cues:
        start, end = max(0.0, cue.start), cue.end
        if duration is not None:
            end = min(end, duration)
        if end > start:
            kept.append((start, end, cue))
    kept.sort(key=lambda item: item[0])
    bounds = sorted({time for start, end, _ in kept for time in (start, end)})
    result: list[Screen] = []
    active: list[tuple[float, float, Cue]] = []
    upcoming = 0
    for first, second in itertools.pairwise(bounds):  # sweep: each elementary interval
        while upcoming < len(kept) and kept[upcoming][0] <= first:
            active.append(kept[upcoming])
            upcoming += 1
        active = [item for item in active if item[1] > first]
        if not active:
            continue
        blocks = _blocks([cue for _, _, cue in active])
        previous = result[-1] if result else None
        if previous is not None and previous.end == first and previous.blocks == blocks:
            result[-1] = Screen(previous.start, second, blocks)  # same content: extend it
        else:
            result.append(Screen(first, second, blocks))
    return [screen for screen in result if screen.end - screen.start >= min_display - 1e-9]


def merged_blocks(blocks: Sequence[Block], style: SubtitleStyle) -> list[Block]:
    """The blocks of a screen that ``style`` puts at the same place made one block, their lines
    one after the other. A script may give two styles margins that are different and both smaller
    than what the look of the disc leaves (the title safe area): the two blocks then land on the
    same pixels and would be drawn over each other, where one block stacks them. The blocks come
    in the order in which their first cues began, and a block that comes later goes above the
    earlier ones at the bottom (alignments 1 to 3) and below them elsewhere, as the cues of one
    place do (:func:`_blocks`). The blocks that sit at a point (``\\pos``) are never merged, and
    neither are blocks of two alignments: they are where the script puts them, over each other if
    it says so. Both renderers call this first.
    """
    merged: list[Block] = []
    where: dict[tuple[int, float, float], int] = {}
    for block in blocks:
        if block.place is not None and block.place.point is not None:
            merged.append(block)
            continue
        top, (left,) = block_origin(block.alignment, block.place, style, [0.0], 0.0)
        key = (block.alignment, round(top, 3), round(left, 3))
        if key not in where:
            where[key] = len(merged)
            merged.append(block)
        else:
            first = merged[where[key]]
            lines = block.lines + first.lines if block.alignment <= 3 else first.lines + block.lines
            merged[where[key]] = Block(first.alignment, lines, first.place)
    return merged


def _blocks(active: Sequence[Cue]) -> tuple[Block, ...]:
    """Groups the active subtitles by alignment and place; at the bottom, the most recent one
    above. The blocks are in the order of the alignments, and, for one alignment, of the first cue
    of each place (a place and the absence of one are not compared: the sort looks at the
    alignment only).
    """
    groups: dict[tuple[int, Place | None], list[Cue]] = {}
    for cue in active:  # already sorted by start
        groups.setdefault((cue.alignment, cue.place), []).append(cue)
    blocks = []
    for alignment, place in sorted(groups, key=lambda key: key[0]):  # stable
        ordered = groups[(alignment, place)]
        if alignment <= 3:  # at the bottom: each new text stacks above the previous ones
            ordered = list(reversed(ordered))
        lines = tuple(line for cue in ordered for line in cue.lines)
        blocks.append(Block(alignment, lines, place))
    return tuple(blocks)
