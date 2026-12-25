"""The typography of each language, put in when the pages are made: the texts are written with
plain spaces and apostrophes, as one types them.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from functools import cache

NBSP = "\u00a0"

_UNITS = r"(?:[KMGT]B|[KMGT]o|kb/s|Mbit/s|px|dp|k?Hz|bits?|LUFS|LU|cm|mm|ms|min|h|s|%)"
_NUMBER = re.compile(rf"(?<=\d) (?={_UNITS}(?![\w/’]))")
_APOSTROPHE = re.compile(r"(?<=[^\W\d_])'")
#: The signs of the videos named in a row, the sign that begins a label ("? not analyzed"), and a
#: maker before its model: they stay on one line.
_TOGETHER = re.compile(r"(?<=[✓↻⚠✗]) (?=[✓↻⚠✗])|(?<=^[?✓↻⚠✗]) (?=\w)|(?<=\bLG) (?=B[DU]\d)")
_FRENCH = (
    (re.compile(r"« ?"), "«" + NBSP),
    (re.compile(r" ?»"), NBSP + "»"),
    (re.compile(r" (?=[:;!?%])"), NBSP),
)


@cache
def polish(language: str) -> Callable[[str], str]:
    """The function that sets a text of that language."""

    def set_text(text: str) -> str:
        text = _APOSTROPHE.sub("’", text)
        text = text.replace(" › ", f"{NBSP}› ")
        text = _NUMBER.sub(NBSP, text)
        text = _TOGETHER.sub(NBSP, text)
        if language == "fr":
            for pattern, replacement in _FRENCH:
                text = pattern.sub(replacement, text)
        return text

    return set_text


#: Names that a line must not cut at their hyphen; it may still cut after them ("Blu-ray-Format").
_WHOLE = re.compile(r"(?<![\w-])(?:Blu-rays?|BD-(?:RE|R|25|50)|DP-UB150)(?!\w)")


def whole(words: str) -> str:
    """The same words, already escaped, with those names kept in one piece. (A non-breaking hyphen
    would look the same, but a search for "Blu-ray" in the page would no longer find it.)"""
    return _WHOLE.sub(lambda name: f'<span class="whole">{name[0]}</span>', words)
