"""The comparison of the texts of two languages: a translation has the same keys, lists of the
same length, the same values to fill in and the same links as the English text.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from typing import Any

_VALUE = re.compile(r"\{[a-z_0-9]+\}")
_LINK = re.compile(r"\]\(([^)\s]+)\)")
_CODE = re.compile(r"`([^`]+)`")
#: Texts that are the same in every language, and are not compared.
FREE = ("common.months", "tutorials.count_words")
#: Keys whose text is not translated: a command to copy, the name of a defect.
SAME = ("command", "until")


def differences(english: Any, other: Any, key: str = "") -> Iterator[str]:
    """What a translation lacks, has too much or has changed."""
    if key in FREE:
        if len(english) != len(other):
            yield f"{key}: {len(other)} texts, {len(english)} in English"
        return
    if type(english) is not type(other):
        yield f"{key}: a {type(other).__name__} in place of a {type(english).__name__}"
    elif isinstance(english, dict):
        for name in english:
            place = f"{key}.{name}".lstrip(".")
            if name not in other:
                yield f"{place}: missing"
            else:
                yield from differences(english[name], other[name], place)
        for name in other:
            if name not in english:
                yield f"{f'{key}.{name}'.lstrip('.')}: not in English"
    elif isinstance(english, list):
        if len(english) != len(other):
            yield f"{key}: {len(other)} items, {len(english)} in English"
            return
        for index, (one, two) in enumerate(zip(english, other, strict=True)):
            yield from differences(one, two, f"{key}[{index}]")
    elif key.rpartition(".")[2] in SAME:
        if english != other:
            yield f"{key}: not the same as in English"
    elif isinstance(english, str):
        for name, pattern in (("values", _VALUE), ("links", _LINK), ("code", _CODE)):
            if sorted(pattern.findall(english)) != sorted(pattern.findall(other)):
                yield (
                    f"{key}: not the same {name}: {sorted(pattern.findall(other))}, "
                    f"{sorted(pattern.findall(english))} in English"
                )
        if english.count("**") != other.count("**"):
            yield f"{key}: not as many words in bold"
        if not other.strip():
            yield f"{key}: empty"
    elif english != other:
        yield f"{key}: {other!r}, {english!r} in English"
