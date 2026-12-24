"""WebVTT subtitle files, read into the cues of :mod:`bdstyler.subtitles`.

Leaf module, like ``subtitles.py``: no Qt, nothing from the project but the model of a cue. It
reads what is shown (the text and its italic, bold and underline) and nothing of where:

* the blocks ``NOTE``, ``STYLE`` and ``REGION`` and the header are skipped; the identifier line
  of a cue is not read;
* the **cue settings** (``line``, ``position``, ``align``, ``size``, ``vertical``, ``region``) are
  ignored: every cue is at the bottom, in the center, as an SRT subtitle is;
* the tags ``<b>``, ``<i>`` and ``<u>`` are the styles; ``<c>``, ``<v>``, ``<lang>``, ``<ruby>``,
  ``<rt>``, the time stamps and every other tag are dropped, their text kept; ``<br>``, which
  WebVTT does not have, is a line break, as in SRT;
* ``&amp;``, ``&lt;``, ``&gt;``, ``&nbsp;``, ``&lrm;`` and ``&rlm;`` are the characters they name.

Reading is tolerant — no header, hours that are missing from a time, a comma for the dot, one to
three digits of fraction — and counts what it ignores: a block with no timing line, a time that is
none or an end that is not after the start, a cue with no text. A cue stops at the first empty
line, as it does in the standard: what follows is a block of its own, which has no timing line. It
also stops at a timing line (the standard: the text of a cue never holds an arrow), so that a file
that leaves no empty line between its cues is read as if it had one; a number alone on the line
before such a timing line is the number of that cue, as in SRT, and is not text.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from pathlib import Path

from bdstyler.i18n import tr
from bdstyler.subtitles import (
    Cue,
    Line,
    LineBuilder,
    ParsedSubtitles,
    SubtitleError,
    clock_seconds,
    decode_text,
    read_file_bytes,
)

__all__ = ["parse_vtt", "read_vtt"]

_TIME = r"(?:\d{1,6}:)?\d{1,2}:\d{1,2}(?:[.,]\d{1,3})?"
#: The timing line: two times around ``-->``, then, after a blank, the cue settings (ignored).
_TIMING = re.compile(rf"\s*({_TIME})\s*-->\s*({_TIME})(?=\s|$)")
#: A tag of the text of a cue: a name, its class and annotation; or a time stamp (``<00:01.500>``).
#: What follows a name is looked at before the name is given up, so that an opening angle bracket
#: with a very long word after it and no closing one is not tried again at each length of the word.
_TAG = re.compile(
    r"<(/?)([A-Za-z][A-Za-z0-9]*)(?=[\s./>])[^<>]*>|<\d{1,6}:\d{2}(?::\d{2})?\.\d{3}>"
)
#: A line of digits alone: the number of a cue (``1``), which the text does not hold.
_INDEX = re.compile(r"^\s*\d+\s*$")
_ENTITY = re.compile(r"&(amp|lt|gt|nbsp|lrm|rlm);")
_ENTITIES = {
    "amp": "&",
    "lt": "<",
    "gt": ">",
    "nbsp": "\u00a0",
    "lrm": "\u200e",
    "rlm": "\u200f",
}
#: What a block that is not a cue says it is, on its first line.
_NOT_CUES = ("NOTE", "STYLE", "REGION")


def read_vtt(path: Path, *, language: str = "und") -> ParsedSubtitles:
    """Reads and parses a WebVTT file; raises :class:`~bdstyler.subtitles.SubtitleError` if it is
    unreadable or holds no subtitle.
    """
    text = decode_text(read_file_bytes(path), language)
    parsed = parse_vtt(text)
    if not parsed.cues and text.strip():
        raise SubtitleError(
            tr("« {name} » ne contient aucun sous-titre WebVTT lisible.").format(name=path.name)
        )
    return parsed


def parse_vtt(text: str) -> ParsedSubtitles:
    """WebVTT text → subtitles, in chronological order."""
    cues: list[Cue] = []
    skipped = 0
    lines = text.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n").split("\n")
    for number, block in enumerate(_blocks(lines)):
        if number == 0 and block[0].startswith("WEBVTT"):
            continue  # the header (a block of its own: a timing line ends it)
        if _is_other_block(block[0]):
            continue
        cue = _cue(block)
        if cue is None:
            skipped += 1
        else:
            cues.append(cue)
    cues.sort(key=lambda cue: cue.start)  # stable sort: the order of the file breaks ties
    return ParsedSubtitles(tuple(cues), skipped)


def _is_timing(line: str) -> bool:
    """Whether a line is the timing line of a cue (its times are not looked at yet)."""
    return "-->" in line and _TIMING.match(line) is not None


def _blocks(lines: list[str]) -> Iterator[list[str]]:
    """The blocks of a file: the runs of lines between two empty ones, cut also before a timing
    line that cannot belong to the block it stands in. A timing line is the first line of its
    block or its second, under an identifier; anywhere else (the one line of the header is no
    identifier) it starts the next cue, as in the standard, and a line of digits that precedes it
    is the number of that cue.
    """
    block: list[str] = []
    started = False  # a block was given by an empty line: the next is not the header
    for line in [*lines, ""]:
        if not line.strip():
            if block:
                yield block
                started = True
            block = []
            continue
        if block and _is_timing(line):
            under_identifier = len(block) == 1 and not (
                _is_timing(block[0]) or (not started and block[0].startswith("WEBVTT"))
            )
            if not under_identifier:
                if len(block) > 1 and _INDEX.match(block[-1]):
                    block.pop()
                yield block
                block = []
        block.append(line)


def _is_other_block(first_line: str) -> bool:
    """Whether a block is a comment, the style sheet or a region, which the cues do not read."""
    word = first_line.split(None, 1)[0] if first_line.strip() else ""
    return word in _NOT_CUES


def _cue(block: list[str]) -> Cue | None:
    """A block of lines → a cue: an optional identifier, the timing line, then the text. ``None``
    if there is no timing line (a header that is more than a line, a stray block), no text, or
    times that are none.
    """
    index = next((k for k, line in enumerate(block[:2]) if "-->" in line), None)
    if index is None:
        return None
    timing = _TIMING.match(block[index])
    if timing is None:
        return None
    start, end = clock_seconds(timing[1]), clock_seconds(timing[2])
    if start is None or end is None or end <= start:
        return None
    lines = _styled_lines("\n".join(block[index + 1 :]))
    if not lines:
        return None
    return Cue(start=start, end=end, lines=lines)


def _styled_lines(text: str) -> tuple[Line, ...]:
    """The text of a cue → lines of styled pieces."""
    builder = LineBuilder()
    italic = bold = underline = False
    position = 0

    def add(chunk: str) -> None:
        builder.add(
            _ENTITY.sub(lambda entity: _ENTITIES[entity[1]], chunk),
            italic=italic,
            bold=bold,
            underline=underline,
        )

    for match in _TAG.finditer(text):
        add(text[position : match.start()])
        position = match.end()
        closing, name = match.groups()
        tag = name.lower() if name is not None else ""  # a time stamp has no name
        if tag == "i":
            italic = not closing
        elif tag == "b":
            bold = not closing
        elif tag == "u":
            underline = not closing
        elif tag == "br":
            builder.add("\n")
    add(text[position:])
    return builder.lines()
