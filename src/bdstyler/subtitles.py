"""Text subtitles: reading SRT files and flattening the timing.

Leaf module, like ``tasks.py``: it imports nothing from the project nor from Qt, to serve the
interface (preview, number of subtitles) as well as the compilation (rendering as PGS images).

Three steps:

* :func:`read_srt` / :func:`parse_srt`: SRT text → :class:`Cue` (start, end, styled lines,
  alignment). Reading is tolerant — files without an empty line between the blocks, missing
  numbers, one-digit hours, dot instead of comma, microseconds, UTF-8, UTF-16 or Windows-1252
  encoding —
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
import re
import unicodedata
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from pathlib import Path

from bdstyler.i18n import tr

__all__ = [
    "MIN_DISPLAY_S",
    "Block",
    "Cue",
    "Line",
    "ParsedSubtitles",
    "Picture",
    "Screen",
    "Span",
    "SubtitleError",
    "SubtitleStyle",
    "decode_text",
    "parse_srt",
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
    """Piece of a line in a single style."""

    text: str
    italic: bool = False
    bold: bool = False
    underline: bool = False


#: A subtitle line: pieces of possibly different styles.
Line = tuple[Span, ...]


@dataclass(frozen=True, slots=True)
class Cue:
    """A subtitle of the file: shown from ``start`` to ``end`` (seconds)."""

    start: float
    end: float
    lines: tuple[Line, ...]
    alignment: int = BOTTOM_CENTER  # numeric keypad: 1–3 bottom, 4–6 middle, 7–9 top

    @property
    def text(self) -> str:
        return "\n".join("".join(span.text for span in line) for line in self.lines)


@dataclass(frozen=True, slots=True)
class Block:
    """Lines shown together at the same place in the picture."""

    alignment: int
    lines: tuple[Line, ...]


@dataclass(frozen=True, slots=True)
class Screen:
    """What is on screen from ``start`` to ``end``: one or more blocks (one per alignment)."""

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
    stream.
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
def decode_text(data: bytes) -> str:
    """Bytes of a text file → text: UTF-8/UTF-16 byte order mark, otherwise UTF-8, otherwise
    Windows-1252 (old French files). It never fails: a file that starts with a UTF-8 mark but
    holds Windows-1252 bytes (a hand-edited file) is read as Windows-1252, and what a UTF-16
    file has of truncated or unpaired bytes becomes the replacement character.
    """
    if data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        return data.decode("utf-16", errors="replace")
    if data.startswith(codecs.BOM_UTF8):
        data = data[len(codecs.BOM_UTF8) :]
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace")


def read_srt(path: Path) -> ParsedSubtitles:
    """Reads and parses an SRT file; raises :class:`SubtitleError` if it is unreadable."""
    try:
        data = path.read_bytes()
    except OSError as exc:
        raise SubtitleError(
            tr("Lecture impossible de « {name} » : {error}").format(name=path.name, error=exc)
        ) from exc
    parsed = parse_srt(decode_text(data))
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


def _seconds(text: str) -> float | None:
    """``HH:MM:SS,mmm`` (or ``MM:SS.mmm``…) → seconds; what follows the milliseconds (the
    microseconds some tools write) is dropped.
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
    hours, minutes, seconds = numbers
    if minutes >= 60 or seconds >= 60:
        return None
    return hours * 3600 + minutes * 60 + seconds + millis / 1000


def _cue(timing: re.Match[str], body: list[str]) -> Cue | None:
    start, end = _seconds(timing.group("start")), _seconds(timing.group("end"))
    while body and not body[-1].strip():
        body.pop()
    while body and not body[0].strip():
        body.pop(0)
    if start is None or end is None or end <= start or not body:
        return None
    lines, alignment = _styled_lines("\n".join(body))
    # A line of characters that draw nothing is no line: a screen of them alone would leave the
    # renderer without a picture, which the compilation takes for a broken rendering.
    lines = tuple(line for line in lines if any(_visible(span.text) for span in line))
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
    lines: list[list[Span]] = [[]]
    position = 0

    def add(chunk: str) -> None:
        for k, piece in enumerate(chunk.split("\n")):
            if k:
                lines.append([])
            if piece:
                current = lines[-1]
                last = current[-1] if current else None
                if last is not None and (last.italic, last.bold, last.underline) == (
                    italic,
                    bold,
                    underline,
                ):
                    current[-1] = Span(last.text + piece, italic, bold, underline)
                else:
                    current.append(Span(piece, italic, bold, underline))

    for match in _TAG.finditer(text):
        add(text[position : match.start()])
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
                add("\n")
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
    add(text[position:])
    return tuple(tuple(_trimmed(line)) for line in lines), alignment


def _trimmed(spans: Sequence[Span]) -> list[Span]:
    """Removes the blanks at the start and end of a line (without touching the inner blanks)."""
    result = list(spans)
    while result and not result[0].text.strip():
        result.pop(0)
    while result and not result[-1].text.strip():
        result.pop()
    if result:
        first = result[0]
        result[0] = Span(first.text.lstrip(), first.italic, first.bold, first.underline)
        last = result[-1]  # read again: may be the same piece as the first one
        result[-1] = Span(last.text.rstrip(), last.italic, last.bold, last.underline)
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


def _blocks(active: Sequence[Cue]) -> tuple[Block, ...]:
    """Groups the active subtitles by alignment; at the bottom, the most recent one above."""
    groups: dict[int, list[Cue]] = {}
    for cue in active:  # already sorted by start
        groups.setdefault(cue.alignment, []).append(cue)
    blocks = []
    for alignment in sorted(groups):
        ordered = groups[alignment]
        if alignment <= 3:  # at the bottom: each new text stacks above the previous ones
            ordered = list(reversed(ordered))
        lines = tuple(line for cue in ordered for line in cue.lines)
        blocks.append(Block(alignment, lines))
    return tuple(blocks)
