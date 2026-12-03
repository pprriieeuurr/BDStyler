"""Traduction de l'interface de BDStyler : catalogues gettext, sans Qt.

Le code est écrit en français, la langue source. Chaque texte montré à l'utilisateur passe par l'une
de ces fonctions, qui le rendent dans la langue choisie au démarrage (:func:`install`) :

* ``tr("Texte")`` — un texte ;
* ``trn("{count} titre", "{count} titres", n)`` — un texte qui s'accorde avec un nombre ;
* ``trc("contexte", "Texte")`` — un texte court qu'un contexte distingue d'un homonyme ;
* ``tr_noop("Texte")`` — marque seulement : une constante de module, traduite là où elle est
  affichée (``tr(CONSTANTE)``), une fois la langue connue.

Les parties variables sont des champs nommés, remplis après la traduction pour que le traducteur
puisse les déplacer : ``tr("Titre {number}").format(number=3)``.

Les catalogues sont les fichiers ``locale/<langue>.po`` du paquet, lus tels quels au démarrage :
aucun ``.mo`` à compiler ni à livrer. :func:`parse_po` les lit et :func:`compile_catalog` en fait le
catalogue binaire qu'attend :class:`gettext.GNUTranslations`. Une entrée floue (``#, fuzzy``) ou non
traduite n'est pas employée : le texte reste en français. ``tools/i18n.py`` extrait les textes
marqués du code et tient les catalogues à jour.
"""

from __future__ import annotations

import gettext
import io
import re
import struct
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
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

#: Langue dans laquelle le code est écrit.
SOURCE_LANGUAGE = "fr"
#: Langue retenue quand aucune langue du système n'a de catalogue : plus répandue que le français.
FALLBACK_LANGUAGE = "en"
#: Dossier des catalogues ``<langue>.po`` (embarqué tel quel dans l'application autonome).
LOCALE_DIR = Path(__file__).resolve().parent / "locale"
#: Nom de chaque langue dans cette langue, pour le choix des Préférences : à compléter avec chaque
#: nouveau catalogue (un test le vérifie).
_AUTONYMS = {"en": "English", "fr": "Français"}
#: Fonctions de marquage et rôle de leurs arguments littéraux (lu par ``tools/i18n.py``).
MARKERS: dict[str, tuple[str, ...]] = {
    "tr": ("msgid",),
    "trn": ("msgid", "msgid_plural"),
    "trc": ("msgctxt", "msgid"),
    "tr_noop": ("msgid",),
}


# --------------------------------------------------------------------------- catalogues .po
class PoError(ValueError):
    """Catalogue ``.po`` mal formé ; le message indique le fichier et la ligne."""


@dataclass(slots=True)
class Message:
    """Une entrée d'un catalogue : texte source, traduction(s) et commentaires."""

    msgid: str
    #: Traduction ; une par forme quand l'entrée a un pluriel (``msgstr[0]``, ``msgstr[1]``…).
    translations: list[str] = field(default_factory=lambda: [""])
    msgctxt: str | None = None
    msgid_plural: str | None = None
    #: ``fuzzy``, ``python-brace-format``…
    flags: list[str] = field(default_factory=list)
    #: Fichiers où le texte apparaît (``#:``).
    references: list[str] = field(default_factory=list)
    #: Commentaires du traducteur (``# …``), gardés d'une mise à jour à l'autre.
    comments: list[str] = field(default_factory=list)
    #: Entrée qui n'est plus dans le code (``#~``), gardée pour mémoire.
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
        """Traduction complète (toutes les formes) et sûre (pas floue)."""
        return not self.fuzzy and all(self.translations)


_ESCAPES = {"n": "\n", "t": "\t", "r": "\r", '"': '"', "\\": "\\", "a": "\a", "b": "\b", "f": "\f"}
_ESCAPE = re.compile(r"\\(.)")
#: Guillemet précédé d'un nombre pair de barres obliques inverses : il n'est pas protégé.
_BARE_QUOTE = re.compile(r'(?<!\\)(?:\\\\)*"')
#: Barre oblique inverse seule en fin de chaîne : elle protégeait le guillemet fermant.
_TRAILING_BACKSLASH = re.compile(r"(?<!\\)(?:\\\\)*\\$")
_KEYWORD = re.compile(r"^(msgctxt|msgid_plural|msgid|msgstr)(?:\[(\d+)\])?\s+(\".*\")$")


def _unquote(text: str, where: str) -> str:
    if len(text) < 2 or not text.startswith('"') or not text.endswith('"'):
        raise PoError(f"{where} : chaîne entre guillemets attendue")
    inner = text[1:-1]
    if _BARE_QUOTE.search(inner) or _TRAILING_BACKSLASH.search(inner):
        raise PoError(f"{where} : guillemet non protégé, ou protégé à tort")

    def replace(match: re.Match[str]) -> str:
        try:
            return _ESCAPES[match.group(1)]
        except KeyError:
            raise PoError(f"{where} : séquence inconnue \\{match.group(1)}") from None

    return _ESCAPE.sub(replace, inner)


@dataclass(slots=True)
class _Draft:
    """Entrée en cours de lecture."""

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
            raise PoError(f"{where} : entrée sans msgid")
        plural = self.fields.get("msgid_plural")
        if plural is None:
            if self.plurals:
                raise PoError(f"{where} : msgstr[n] sans msgid_plural")
            translations = [self.fields.get("msgstr", "")]
        else:
            if "msgstr" in self.fields:
                raise PoError(f"{where} : msgstr simple pour une entrée au pluriel")
            if sorted(self.plurals) != list(range(len(self.plurals))) or not self.plurals:
                raise PoError(f"{where} : formes msgstr[n] manquantes ou mal numérotées")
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
    """Les entrées d'un catalogue ``.po``, en-tête compris (``msgid ""``), dans l'ordre du fichier.

    Lève :class:`PoError` sur une ligne qui ne se lit pas.
    """
    messages: list[Message] = []
    draft = _Draft()
    last: tuple[str, int | None] | None = None  # mot-clé que prolongent les lignes "…"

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
            if line.startswith("|"):  # ancien msgid d'une entrée floue : sans usage ici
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
                pass  # commentaires d'extraction (refaits par tools/i18n.py), ancien msgid
            else:
                draft.comments.append(line[1:].removeprefix(" "))
            continue
        keyword = _KEYWORD.match(line)
        if keyword is not None:
            name, index, quoted = keyword.groups()
            if name in {"msgctxt", "msgid"} and "msgid" in draft.fields:
                flush()  # entrée suivante sans ligne vide entre les deux
            if name == "msgctxt" and draft.started:
                flush()
            if not draft.started:
                draft.line = number
            draft.obsolete = draft.obsolete or obsolete
            value = _unquote(quoted, where)
            if index is not None:
                if name != "msgstr":
                    raise PoError(f"{where} : indice sur {name}")
                draft.plurals[int(index)] = value
                last = (name, int(index))
            else:
                if name in draft.fields:
                    raise PoError(f"{where} : {name} répété")
                draft.fields[name] = value
                last = (name, None)
            continue
        if line.startswith('"'):
            if last is None:
                raise PoError(f"{where} : suite de chaîne sans mot-clé")
            value = _unquote(line, where)
            name, index = last
            if index is None:
                draft.fields[name] += value
            else:
                draft.plurals[index] += value
            continue
        raise PoError(f"{where} : ligne illisible")
    flush()
    return messages


def header_fields(messages: Iterable[Message]) -> dict[str, str]:
    """Champs de l'en-tête (``Language``, ``Plural-Forms``…) ; vide sans en-tête."""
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
    """Catalogue binaire GNU (contenu d'un ``.mo``) : l'en-tête et les entrées traduites.

    Les entrées floues, incomplètes ou obsolètes sont laissées de côté : leur texte restera dans la
    langue source. L'en-tête reçoit le jeu de caractères UTF-8 s'il ne le déclare pas.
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
    keys = sorted(pairs)  # l'en-tête d'abord : il donne le jeu de caractères des suivants
    count = len(keys)
    originals = _MO_HEADER.size
    translations = originals + count * _MO_PAIR.size
    offset = translations + count * _MO_PAIR.size
    tables = io.BytesIO()
    data = io.BytesIO()
    for table_strings in (keys, [pairs[key] for key in keys]):
        for string in table_strings:
            tables.write(_MO_PAIR.pack(len(string), offset + data.tell()))
            data.write(string + b"\0")  # terminé par un octet nul, comme l'attend gettext
    head = _MO_HEADER.pack(_MO_MAGIC, 0, count, originals, translations, 0, offset)
    return head + tables.getvalue() + data.getvalue()


_PLACEHOLDER = re.compile(r"\{\{|\}\}|\{[^{}]*\}")


def placeholders(text: str) -> list[str]:
    """Champs ``{nom…}`` d'un texte à formater, triés (les accolades doublées n'en sont pas)."""
    return sorted(m for m in _PLACEHOLDER.findall(text) if m not in {"{{", "}}"})


# --------------------------------------------------------------------------- langues
class SourceTranslations(gettext.NullTranslations):
    """La langue source : les textes du code tels quels, accordés selon la règle française
    (singulier pour 0 et 1)."""

    def ngettext(self, msgid1: str, msgid2: str, n: int) -> str:
        return msgid1 if n <= 1 else msgid2

    def npgettext(self, context: str, msgid1: str, msgid2: str, n: int) -> str:
        return self.ngettext(msgid1, msgid2, n)


def available_languages(directory: Path = LOCALE_DIR) -> tuple[str, ...]:
    """Langues de l'interface : la langue source et celle de chaque catalogue, triées."""
    found = {path.stem for path in directory.glob("*.po")} if directory.is_dir() else set()
    return tuple(sorted({SOURCE_LANGUAGE, *found}))


def language_name(language: str) -> str:
    """Nom de la langue dans cette langue (« English », « Français ») ; son code à défaut."""
    return _AUTONYMS.get(language, language)


def choose_language(
    preferred: str | None, system_languages: Iterable[str], available: Sequence[str] | None = None
) -> str:
    """La langue de l'interface.

    ``preferred`` (Préférences) si elle a un catalogue ; sinon la première des langues du système
    (``fr-FR``, ``en_US``…, par ordre de préférence) qui en a un ; sinon :data:`FALLBACK_LANGUAGE`.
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
    """Le catalogue ``<directory>/<language>.po``, prêt à traduire.

    Ce qu'il ne traduit pas reste dans la langue source. Lève ``OSError`` (fichier absent ou
    illisible) ou ``ValueError`` (:class:`PoError`, encodage, en-tête ``Plural-Forms`` invalide).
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


def install(language: str | None, directory: Path = LOCALE_DIR) -> str:
    """Emploie ``language`` pour tous les textes marqués ; rend la langue effective.

    La langue source, une langue sans catalogue ou un catalogue illisible : textes d'origine. À
    appeler au démarrage, avant de construire l'interface (les textes sont traduits à leur
    création).
    """
    if not language or language == SOURCE_LANGUAGE:
        _state.translations, _state.language = SourceTranslations(), SOURCE_LANGUAGE
        return _state.language
    translations: gettext.NullTranslations
    try:
        translations = load_catalog(language, directory)
    except (OSError, ValueError):  # absent, illisible, mal formé (PoError, en-tête Plural-Forms)
        translations, language = SourceTranslations(), SOURCE_LANGUAGE
    _state.translations, _state.language = translations, language
    return language


def current_language() -> str:
    """Langue des textes en ce moment (:func:`install`)."""
    return _state.language


# --------------------------------------------------------------------------- marquage
def tr(message: str) -> str:
    """``message`` dans la langue de l'interface."""
    return _state.translations.gettext(message)


def trn(singular: str, plural: str, count: int) -> str:
    """Le texte qui s'accorde avec ``count`` (``count`` reste à formater dans le résultat)."""
    return _state.translations.ngettext(singular, plural, count)


def trc(context: str, message: str) -> str:
    """``message`` traduit dans ``context``, qui le distingue d'un homonyme (« Titre » d'un film ou
    d'un menu…)."""
    return _state.translations.pgettext(context, message)


def tr_noop(message: str) -> str:
    """Marque ``message`` sans le traduire : pour une constante traduite plus tard par ``tr()``."""
    return message


def format_decimal(value: float, decimals: int) -> str:
    """``value`` arrondi à ``decimals`` décimales, avec le séparateur de la langue (« 1,5 »)."""
    return f"{value:.{decimals}f}".replace(".", trc("séparateur décimal", ","))


def join_list(items: Iterable[str]) -> str:
    """Énumération séparée comme le veut la langue : « a ; b » en français, « a; b » en anglais."""
    return trc("séparateur d'énumération", " ; ").join(items)


def format_size(size_bytes: int, decimals: int = 1) -> str:
    """Taille lisible, dans les unités de la langue : « 4,37 Go » (``decimals`` décimales au-delà
    d'un gigaoctet), « 812 Mo » en dessous."""
    if size_bytes >= 1_000_000_000:
        return tr("{size} Go").format(size=format_decimal(size_bytes / 1e9, decimals))
    return tr("{size} Mo").format(size=format_decimal(size_bytes / 1e6, 0))
