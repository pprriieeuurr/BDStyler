"""The words in bold of the tutorials, compared with what the application shows.

In a tutorial, bold is kept for what one reads on the screen (a button, a tab, a line of a
window) and for the keys of the keyboard. The build compares each of them with the catalogs of
the interface, in the language of the page: a label that changes in the application, or that a
translator guessed, is reported with its line.
"""

from __future__ import annotations

import functools
import re
import sys
import xml.etree.ElementTree as ElementTree
from collections.abc import Iterator

from .config import ROOT

sys.path.insert(0, str(ROOT / "src"))

from bdstyler.i18n import LOCALE_DIR, parse_po

#: The language of the source texts of the application: the ``msgid`` of its catalogs.
SOURCE = "fr"
_ANDROID = ROOT / "android" / "app" / "src" / "main" / "res"
_BOLD = re.compile(r"\*\*(.+?)\*\*")
_FENCE = re.compile(r"^```.*?^```", re.S | re.M)
_SHORTCUT = re.compile(r"F\d{1,2}|[A-Z]|(?:(?:Ctrl|Strg|Alt|Cmd)\+)+(?:[A-Z]|F\d{1,2})")
#: The keys that have a name, and the buttons that have a sign: what the catalogs do not hold.
_KEYS = {
    "en": {"Enter", "Home", "End", "Page Down", "Delete", "Shift", "Ctrl", "Cmd"},
    "fr": {"Entrée", "Début", "Fin", "Pg Suiv", "Suppr", "Maj", "Ctrl", "Cmd"},
    "de": {"Eingabetaste", "Pos1", "Ende", "Bild ab", "Entf", "Umschalt", "Strg", "Cmd"},
    "es": {"Intro", "Inicio", "Fin", "Av Pág", "Supr", "Mayús", "Ctrl", "Cmd"},
    "it": {"Invio", "Home", "Fine", "Pag giù", "Canc", "Maiusc", "Ctrl", "Cmd"},
}
_SIGNS = {"+", "…", "X", "Y"}


def tidy(label: str) -> str:
    """A label without what the eye skips: accelerators, final colon or ellipsis, kinds of
    spaces and of apostrophes."""
    label = label.replace("&&", "\0").replace("&", "").replace("\0", "&").replace("’", "'")
    return " ".join(label.split()).rstrip(":… ")


@functools.cache
def labels(language: str) -> frozenset[str]:
    """What the application may show in that language, on a computer and on Android. A label that
    explains itself, as « Draft mode: fast encoding… » or « Safe areas (action 93%…) », is also
    known by its beginning."""
    found: set[str] = set()
    catalog = LOCALE_DIR / f"{'en' if language == SOURCE else language}.po"
    for message in parse_po(catalog.read_text(encoding="utf-8"), source=catalog.name):
        if message.obsolete or message.is_header:
            continue
        if language == SOURCE:
            found.update(filter(None, (message.msgid, message.msgid_plural)))
        else:
            found.update(message.translations)
    folder = "values" if language == "en" else f"values-{language}"
    for element in ElementTree.parse(_ANDROID / folder / "strings.xml").getroot().iter():
        found.add(re.sub(r"\\(.)", r"\1", element.text or ""))
    whole = set(filter(None, map(tidy, found)))
    return frozenset(whole | {re.split(r" ?: | \(", label)[0] for label in whole})


@functools.cache
def _patterns(language: str) -> re.Pattern[str]:
    """The labels that the application fills in, as « Use {rate} », when some words are left."""
    filled = [
        re.escape(re.sub(r"\{[^}]*\}", "\0", label)).replace("\0", ".+")
        for label in labels(language)
        if "{" in label and len(re.findall(r"\w", re.sub(r"\{[^}]*\}", "", label))) > 2
    ]
    return re.compile("|".join(filled))


def unknown(text: str, language: str) -> Iterator[tuple[int, str]]:
    """The words in bold that are neither a label nor a key, with their line in the text."""
    # What is between two lines of ``` is code: its lines are kept, not its contents.
    text = _FENCE.sub(lambda match: "\n" * match[0].count("\n"), text)
    for match in _BOLD.finditer(text):
        for part in match[1].split(" › "):
            label = tidy(part)
            if part in _SIGNS or part in _KEYS[language] or _SHORTCUT.fullmatch(part):
                continue
            if label not in labels(language) and not _patterns(language).fullmatch(label):
                yield text.count("\n", 0, match.start()) + 1, match[1]
