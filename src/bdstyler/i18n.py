"""Translation of BDStyler's interface: gettext catalogs, without Qt.

The interface texts are written in French in the code: French is the source language. Each
text shown to the user goes through one of these functions, which return it in the language
chosen at startup (:func:`install`):

* ``tr("Texte")`` — a text;
* ``trn("{count} titre", "{count} titres", n)`` — a text that agrees with a number;
* ``trc("contexte", "Texte")`` — a short text that a context distinguishes from a homonym;
* ``tr_noop("Texte")`` — only marks: a module constant, translated where it is displayed
  (``tr(CONSTANT)``), once the language is known.

The variable parts are named fields, filled in after translation so that the translator can
move them: ``tr("Titre {number}").format(number=3)``.

The catalogs are the package's ``locale/<language>.po`` files, read as they are at startup:
no ``.mo`` to compile or ship. :func:`parse_po` reads them and :func:`compile_catalog` turns
them into the binary catalog that :class:`gettext.GNUTranslations` expects. A fuzzy
(``#, fuzzy``) or untranslated entry is not used: the text stays in French.
``tools/i18n.py`` extracts the marked texts from the code and keeps the catalogs up to date.
"""

from __future__ import annotations

import gettext
import io
import re
import struct
from collections.abc import Iterable, Iterator, Sequence
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

__all__ = [
    "FALLBACK_LANGUAGE",
    "LOCALE_DIR",
    "MARKERS",
    "SOURCE_LANGUAGE",
    "Message",
    "PoError",
    "SourceTranslations",
    "available_languages",
    "choose_language",
    "compile_catalog",
    "current_language",
    "format_decimal",
    "format_size",
    "header_fields",
    "in_language",
    "install",
    "join_list",
    "language_name",
    "load_catalog",
    "parse_po",
    "placeholders",
    "tr",
    "tr_noop",
    "trc",
    "trn",
]

#: Language in which the interface texts are written in the code.
SOURCE_LANGUAGE = "fr"
#: Language used when no system language has a catalog: more widespread than French.
FALLBACK_LANGUAGE = "en"
#: Folder of the ``<language>.po`` catalogs (bundled as is in the standalone application).
LOCALE_DIR = Path(__file__).resolve().parent / "locale"
#: Name of each language in that language, for the choice in the Preferences: to be completed
#: with each new catalog (a test checks it).
_AUTONYMS = {
    "de": "Deutsch",
    "en": "English",
    "es": "Español",
    "fr": "Français",
    "it": "Italiano",
}
#: Marking functions and role of their literal arguments (read by ``tools/i18n.py``).
MARKERS: dict[str, tuple[str, ...]] = {
    "tr": ("msgid",),
    "trn": ("msgid", "msgid_plural"),
    "trc": ("msgctxt", "msgid"),
    "tr_noop": ("msgid",),
}


# --------------------------------------------------------------------------- .po catalogs
class PoError(ValueError):
    """Malformed ``.po`` catalog; the message gives the file and the line."""


@dataclass(slots=True)
class Message:
    """An entry of a catalog: source text, translation(s) and comments."""

    msgid: str
    #: Translation; one per form when the entry has a plural (``msgstr[0]``, ``msgstr[1]``…).
    translations: list[str] = field(default_factory=lambda: [""])
    msgctxt: str | None = None
    msgid_plural: str | None = None
    #: ``fuzzy``, ``python-brace-format``…
    flags: list[str] = field(default_factory=list)
    #: Files where the text appears (``#:``).
    references: list[str] = field(default_factory=list)
    #: Translator comments (``# …``), kept from one update to the next.
    comments: list[str] = field(default_factory=list)
    #: Entry that is no longer in the code (``#~``), kept for the record.
    obsolete: bool = False

    @property
    def key(self) -> tuple[str | None, str]:
        return self.msgctxt, self.msgid

    @property
    def is_header(self) -> bool:
        return self.msgid == "" and self.msgctxt is None

    @property
    def fuzzy(self) -> bool:
        return "fuzzy" in self.flags

    @property
    def translated(self) -> bool:
        """Complete (all forms) and safe (not fuzzy) translation."""
        return not self.fuzzy and all(self.translations)


_ESCAPES = {"n": "\n", "t": "\t", "r": "\r", '"': '"', "\\": "\\", "a": "\a", "b": "\b", "f": "\f"}
_ESCAPE = re.compile(r"\\(.)")
#: Quote preceded by an even number of backslashes: it is not escaped.
_BARE_QUOTE = re.compile(r'(?<!\\)(?:\\\\)*"')
#: Lone backslash at the end of the string: it escaped the closing quote.
_TRAILING_BACKSLASH = re.compile(r"(?<!\\)(?:\\\\)*\\$")
_KEYWORD = re.compile(r"^(msgctxt|msgid_plural|msgid|msgstr)(?:\[(\d+)\])?\s+(\".*\")$")


def _unquote(text: str, where: str) -> str:
    if len(text) < 2 or not text.startswith('"') or not text.endswith('"'):
        raise PoError(f"{where}: quoted string expected")
    inner = text[1:-1]
    if _BARE_QUOTE.search(inner) or _TRAILING_BACKSLASH.search(inner):
        raise PoError(f"{where}: unescaped quote, or wrongly escaped one")

    def replace(match: re.Match[str]) -> str:
        try:
            return _ESCAPES[match.group(1)]
        except KeyError:
            raise PoError(f"{where}: unknown sequence \\{match.group(1)}") from None

    return _ESCAPE.sub(replace, inner)


@dataclass(slots=True)
class _Draft:
    """Entry being read."""

    line: int = 0
    fields: dict[str, str] = field(default_factory=dict)
    plurals: dict[int, str] = field(default_factory=dict)
    flags: list[str] = field(default_factory=list)
    references: list[str] = field(default_factory=list)
    comments: list[str] = field(default_factory=list)
    obsolete: bool = False

    @property
    def started(self) -> bool:
        return bool(self.fields or self.plurals)

    def finish(self, where: str) -> Message | None:
        if not self.started:
            return None
        if "msgid" not in self.fields:
            raise PoError(f"{where}: entry without msgid")
        plural = self.fields.get("msgid_plural")
        if plural is None:
            if self.plurals:
                raise PoError(f"{where}: msgstr[n] without msgid_plural")
            translations = [self.fields.get("msgstr", "")]
        else:
            if "msgstr" in self.fields:
                raise PoError(f"{where}: plain msgstr for a plural entry")
            if sorted(self.plurals) != list(range(len(self.plurals))) or not self.plurals:
                raise PoError(f"{where}: msgstr[n] forms missing or misnumbered")
            translations = [self.plurals[index] for index in range(len(self.plurals))]
        return Message(
            msgid=self.fields["msgid"],
            translations=translations,
            msgctxt=self.fields.get("msgctxt"),
            msgid_plural=plural,
            flags=list(self.flags),
            references=list(self.references),
            comments=list(self.comments),
            obsolete=self.obsolete,
        )


def parse_po(text: str, *, source: str = "<po>") -> list[Message]:
    """The entries of a ``.po`` catalog, header included (``msgid ""``), in file order.

    Raises :class:`PoError` on a line that cannot be read.
    """
    messages: list[Message] = []
    draft = _Draft()
    last: tuple[str, int | None] | None = None  # keyword that the "…" lines continue

    def flush() -> None:
        nonlocal draft, last
        message = draft.finish(f"{source}:{draft.line}")
        if message is not None:
            messages.append(message)
        draft = _Draft()
        last = None

    for number, raw in enumerate(text.splitlines(), 1):
        where = f"{source}:{number}"
        line = raw.strip()
        obsolete = line.startswith("#~")
        if obsolete:
            line = line[2:].strip()
            if line.startswith("|"):  # old msgid of a fuzzy entry: no use here
                continue
        if not line:
            if not obsolete:
                flush()
            continue
        if line.startswith("#"):
            if draft.started:
                flush()
            kind, content = line[1:2], line[2:].strip()
            if kind == ",":
                draft.flags.extend(flag.strip() for flag in content.split(",") if flag.strip())
            elif kind == ":":
                draft.references.extend(content.split())
            elif kind in {".", "|"}:
                pass  # extraction comments (redone by tools/i18n.py), old msgid
            else:
                draft.comments.append(line[1:].removeprefix(" "))
            continue
        keyword = _KEYWORD.match(line)
        if keyword is not None:
            name, index, quoted = keyword.groups()
            if name in {"msgctxt", "msgid"} and "msgid" in draft.fields:
                flush()  # next entry without an empty line in between
            if name == "msgctxt" and draft.started:
                flush()
            if not draft.started:
                draft.line = number
            draft.obsolete = draft.obsolete or obsolete
            value = _unquote(quoted, where)
            if index is not None:
                if name != "msgstr":
                    raise PoError(f"{where}: index on {name}")
                draft.plurals[int(index)] = value
                last = (name, int(index))
            else:
                if name in draft.fields:
                    raise PoError(f"{where}: {name} repeated")
                draft.fields[name] = value
                last = (name, None)
            continue
        if line.startswith('"'):
            if last is None:
                raise PoError(f"{where}: string continuation without a keyword")
            value = _unquote(line, where)
            name, index = last
            if index is None:
                draft.fields[name] += value
            else:
                draft.plurals[index] += value
            continue
        raise PoError(f"{where}: unreadable line")
    flush()
    return messages


def header_fields(messages: Iterable[Message]) -> dict[str, str]:
    """Header fields (``Language``, ``Plural-Forms``…); empty without a header."""
    for message in messages:
        if message.is_header and not message.obsolete:
            fields: dict[str, str] = {}
            for line in message.translations[0].splitlines():
                name, colon, value = line.partition(":")
                if colon:
                    fields[name.strip()] = value.strip()
            return fields
    return {}


_MO_MAGIC = 0x950412DE
_MO_HEADER = struct.Struct("<7I")
_MO_PAIR = struct.Struct("<2I")


def compile_catalog(messages: Iterable[Message]) -> bytes:
    """GNU binary catalog (content of a ``.mo``): the header and the translated entries.

    Fuzzy, incomplete or obsolete entries are left aside: their text will stay in the source
    language. The header gets the UTF-8 charset if it does not declare one.
    """
    pairs: dict[bytes, bytes] = {}
    header = ""
    for message in messages:
        if message.obsolete:
            continue
        if message.is_header:
            header = message.translations[0]
            continue
        if not message.translated:
            continue
        key = message.msgid
        if message.msgid_plural is not None:
            key += "\0" + message.msgid_plural
        if message.msgctxt is not None:
            key = message.msgctxt + "\x04" + key
        pairs[key.encode("utf-8")] = "\0".join(message.translations).encode("utf-8")
    if "charset=" not in header.lower():
        header = "Content-Type: text/plain; charset=UTF-8\n" + header
    pairs[b""] = header.encode("utf-8")
    keys = sorted(pairs)  # the header first: it gives the charset of the following ones
    count = len(keys)
    originals = _MO_HEADER.size
    translations = originals + count * _MO_PAIR.size
    offset = translations + count * _MO_PAIR.size
    tables = io.BytesIO()
    data = io.BytesIO()
    for table_strings in (keys, [pairs[key] for key in keys]):
        for string in table_strings:
            tables.write(_MO_PAIR.pack(len(string), offset + data.tell()))
            data.write(string + b"\0")  # ended by a null byte, as gettext expects
    head = _MO_HEADER.pack(_MO_MAGIC, 0, count, originals, translations, 0, offset)
    return head + tables.getvalue() + data.getvalue()


_PLACEHOLDER = re.compile(r"\{\{|\}\}|\{[^{}]*\}")


def placeholders(text: str) -> list[str]:
    """``{name…}`` fields of a text to format, sorted (doubled braces are not fields)."""
    return sorted(m for m in _PLACEHOLDER.findall(text) if m not in {"{{", "}}"})


# --------------------------------------------------------------------------- languages
class SourceTranslations(gettext.NullTranslations):
    """The source language: the texts of the code as they are, agreed according to the French
    rule (singular for 0 and 1).
    """

    def ngettext(self, msgid1: str, msgid2: str, n: int) -> str:
        return msgid1 if n <= 1 else msgid2

    def npgettext(self, context: str, msgid1: str, msgid2: str, n: int) -> str:
        return self.ngettext(msgid1, msgid2, n)


def available_languages(directory: Path = LOCALE_DIR) -> tuple[str, ...]:
    """Languages of the interface: the source language and that of each catalog, sorted."""
    found = {path.stem for path in directory.glob("*.po")} if directory.is_dir() else set()
    return tuple(sorted({SOURCE_LANGUAGE, *found}))


def language_name(language: str) -> str:
    """Name of the language in that language ("English", "Français"); its code otherwise."""
    return _AUTONYMS.get(language, language)


def choose_language(
    preferred: str | None, system_languages: Iterable[str], available: Sequence[str] | None = None
) -> str:
    """The language of the interface.

    ``preferred`` (Preferences) if it has a catalog; otherwise the first of the system
    languages (``fr-FR``, ``en_US``…, in order of preference) that has one; otherwise
    :data:`FALLBACK_LANGUAGE`.
    """
    choices = available_languages() if available is None else tuple(available)
    if preferred in choices:
        return preferred
    for tag in system_languages:
        language = tag.replace("_", "-").split("-")[0].lower()
        if language in choices:
            return language
    return FALLBACK_LANGUAGE if FALLBACK_LANGUAGE in choices else SOURCE_LANGUAGE


def load_catalog(language: str, directory: Path = LOCALE_DIR) -> gettext.GNUTranslations:
    """The ``<directory>/<language>.po`` catalog, ready to translate.

    What it does not translate stays in the source language. Raises ``OSError`` (missing or
    unreadable file) or ``ValueError`` (:class:`PoError`, encoding, invalid ``Plural-Forms``
    header).
    """
    path = directory / f"{language}.po"
    messages = parse_po(path.read_text(encoding="utf-8"), source=str(path))
    translations = gettext.GNUTranslations(io.BytesIO(compile_catalog(messages)))
    translations.add_fallback(SourceTranslations())
    return translations


@dataclass(slots=True)
class _State:
    language: str = SOURCE_LANGUAGE
    translations: gettext.NullTranslations = field(default_factory=SourceTranslations)


_state = _State()

#: The language of :func:`in_language` in this thread or task, and its texts.
_override: ContextVar[tuple[str, gettext.NullTranslations] | None] = ContextVar(
    "bdstyler_language", default=None
)


def install(language: str | None, directory: Path = LOCALE_DIR) -> str:
    """Uses ``language`` for all marked texts; returns the effective language.

    The source language, a language without a catalog or an unreadable catalog: original
    texts. To be called at startup, before building the interface (texts are translated when
    they are created).
    """
    if not language or language == SOURCE_LANGUAGE:
        _state.translations, _state.language = SourceTranslations(), SOURCE_LANGUAGE
        return _state.language
    translations: gettext.NullTranslations
    try:
        translations = load_catalog(language, directory)
    except (OSError, ValueError):  # missing, unreadable, malformed (PoError, Plural-Forms header)
        translations, language = SourceTranslations(), SOURCE_LANGUAGE
    _state.translations, _state.language = translations, language
    return language


def current_language() -> str:
    """Language of the texts at the moment (:func:`install`, :func:`in_language`)."""
    found = _override.get()
    return _state.language if found is None else found[0]


@contextmanager
def in_language(language: str) -> Iterator[None]:
    """Within the block, the texts of this thread or task are in ``language`` (the source
    language, or one with a catalog: else as at the moment), and the language of the rest of the
    application is not changed.
    """
    if language == current_language():
        yield
        return
    translations: gettext.NullTranslations
    if language == SOURCE_LANGUAGE:
        translations = SourceTranslations()
    else:
        try:
            translations = _cached_catalog(language)
        except (OSError, ValueError):
            yield
            return
    token = _override.set((language, translations))
    try:
        yield
    finally:
        _override.reset(token)


@lru_cache(maxsize=8)
def _cached_catalog(language: str) -> gettext.GNUTranslations:
    """:func:`load_catalog` of the interface, read once: parsing a catalog takes a while."""
    return load_catalog(language)


def _translations() -> gettext.NullTranslations:
    found = _override.get()
    return _state.translations if found is None else found[1]


# --------------------------------------------------------------------------- marking
def tr(message: str) -> str:
    """``message`` in the language of the interface."""
    return _translations().gettext(message)


def trn(singular: str, plural: str, count: int) -> str:
    """The text that agrees with ``count`` (``count`` remains to be formatted in the result)."""
    return _translations().ngettext(singular, plural, count)


def trc(context: str, message: str) -> str:
    """``message`` translated in ``context``, which distinguishes it from a homonym ("Titre" of a
    movie or of a menu…).
    """
    return _translations().pgettext(context, message)


def tr_noop(message: str) -> str:
    """Marks ``message`` without translating it: for a constant translated later by ``tr()``."""
    return message


def format_decimal(value: float, decimals: int) -> str:
    """``value`` rounded to ``decimals`` places, with the language's separator ("1,5" in French)."""
    return f"{value:.{decimals}f}".replace(".", trc("séparateur décimal", ","))


def join_list(items: Iterable[str]) -> str:
    """Enumeration separated as the language wants: "a ; b" in French, "a; b" in English."""
    return trc("séparateur d'énumération", " ; ").join(items)


def format_size(size_bytes: int, decimals: int = 1) -> str:
    """Readable size, in the language's units: "4.37 GB" ("4,37 Go" in French; ``decimals``
    decimals above a gigabyte), "812 MB" below.
    """
    if size_bytes >= 1_000_000_000:
        return tr("{size} Go").format(size=format_decimal(size_bytes / 1e9, decimals))
    return tr("{size} Mo").format(size=format_decimal(size_bytes / 1e6, 0))


def format_rate(bits_per_second: int) -> str:
    """Readable rate, in megabits per second: "17.8 Mbit/s" ("17,8 Mbit/s" in French)."""
    return tr("{rate} Mbit/s").format(rate=format_decimal(bits_per_second / 1e6, 1))
