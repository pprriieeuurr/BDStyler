"""Track language codes: "bibliographic" ISO 639-2 (``fre``, ``ger``), the ones discs use.

:func:`guess_language` guesses the language of a subtitle file from its name, following the
common conventions (``film.fr.srt``, ``film.fre.srt``, ``film.French.srt``, ``film_FRA.srt``);
:func:`language_code` normalizes a code typed or read elsewhere (two or three letters,
"terminological" variant ``fra``/``deu`` brought back to ``fre``/``ger``); :func:`language_label`
names a language on a button, for whoever watches the disc.
"""

from __future__ import annotations

import re
from pathlib import Path

from bdstyler.i18n import tr, tr_noop
from bdstyler.models import TERMINOLOGIC_LANGUAGES

__all__ = [
    "UNDETERMINED",
    "guess_language",
    "has_forced_token",
    "language_code",
    "language_label",
]

UNDETERMINED = "und"

#: ISO 639-1 (two letters) → ISO 639-2/B.
_TWO_LETTERS = {
    "ar": "ara", "bg": "bul", "ca": "cat", "cs": "cze", "da": "dan", "de": "ger",
    "el": "gre", "en": "eng", "es": "spa", "et": "est", "eu": "baq", "fa": "per",
    "fi": "fin", "fr": "fre", "he": "heb", "hi": "hin", "hr": "hrv", "hu": "hun",
    "id": "ind", "is": "ice", "it": "ita", "ja": "jpn", "ko": "kor", "lt": "lit",
    "lv": "lav", "ms": "may", "nl": "dut", "no": "nor", "nb": "nob", "pl": "pol",
    "pt": "por", "ro": "rum", "ru": "rus", "sk": "slo", "sl": "slv", "sr": "srp",
    "sv": "swe", "th": "tha", "tr": "tur", "uk": "ukr", "vi": "vie", "zh": "chi",
}  # fmt: skip
#: Common names found in file names.
_NAMES = {
    "french": "fre", "francais": "fre", "français": "fre", "vf": "fre", "vff": "fre",
    "vfq": "fre", "english": "eng", "anglais": "eng", "german": "ger", "deutsch": "ger",
    "allemand": "ger", "spanish": "spa", "espanol": "spa", "español": "spa", "espagnol": "spa",
    "italian": "ita", "italiano": "ita", "italien": "ita", "portuguese": "por",
    "japanese": "jpn", "japonais": "jpn", "dutch": "dut", "russian": "rus", "chinese": "chi",
    "korean": "kor", "arabic": "ara", "polish": "pol", "swedish": "swe", "danish": "dan",
    "norwegian": "nor", "finnish": "fin", "greek": "gre", "turkish": "tur", "hebrew": "heb",
}  # fmt: skip
#: The languages of the discs in themselves, those written in the Latin alphabet: every font of a
#: menu has their letters, and whoever speaks one looks for that name.
_OWN_NAMES = {
    "alb": "Shqip", "baq": "Euskara", "cat": "Català", "cze": "Čeština", "dan": "Dansk",
    "dut": "Nederlands", "eng": "English", "est": "Eesti", "fin": "Suomi", "fre": "Français",
    "ger": "Deutsch", "hrv": "Hrvatski", "hun": "Magyar", "ice": "Íslenska",
    "ind": "Bahasa Indonesia", "ita": "Italiano", "lav": "Latviešu", "lit": "Lietuvių",
    "may": "Bahasa Melayu", "nob": "Norsk", "nor": "Norsk", "pol": "Polski", "por": "Português",
    "rum": "Română", "slo": "Slovenčina", "slv": "Slovenščina", "spa": "Español",
    "swe": "Svenska", "tur": "Türkçe", "vie": "Tiếng Việt", "wel": "Cymraeg",
}  # fmt: skip
#: The others, in the language of the interface: a font may lack their own letters.
_OTHER_NAMES = {
    "ara": tr_noop("Arabe"), "arm": tr_noop("Arménien"), "bul": tr_noop("Bulgare"),
    "chi": tr_noop("Chinois"), "geo": tr_noop("Géorgien"), "gre": tr_noop("Grec"),
    "heb": tr_noop("Hébreu"), "hin": tr_noop("Hindi"), "jpn": tr_noop("Japonais"),
    "kor": tr_noop("Coréen"), "mac": tr_noop("Macédonien"), "per": tr_noop("Persan"),
    "rus": tr_noop("Russe"), "srp": tr_noop("Serbe"), "tha": tr_noop("Thaï"),
    "tib": tr_noop("Tibétain"), "ukr": tr_noop("Ukrainien"),
}  # fmt: skip
_KNOWN = {*_TWO_LETTERS.values(), *TERMINOLOGIC_LANGUAGES.values(), UNDETERMINED, "mul", "zxx"}
#: The words of a file name: what its spaces, dots, underscores, hyphens and brackets separate.
_TOKEN = re.compile(r"[^\s._\-\[\]()]+")
#: What a file name may say after the language: "film.en.forced.srt", "film.en.hi.srt".
_FLAGS = frozenset({"forced", "sdh", "hi", "cc", "default", "full"})
#: The region or the script that follows the language in a tag: "pt-BR", "es-419", "zh-Hant".
_SUBTAG = re.compile(r"[a-z]{2}|[0-9]{3}|hans|hant|latn|cyrl", re.IGNORECASE)


def language_code(text: str) -> str | None:
    """ISO 639-2/B code of ``text`` (``fr``, ``fre``, ``fra``, ``French``…), or ``None``."""
    token = text.strip().lower()
    if token in _NAMES:
        return _NAMES[token]
    if len(token) == 2:
        return _TWO_LETTERS.get(token)
    if len(token) == 3:
        token = TERMINOLOGIC_LANGUAGES.get(token, token)
        return token if token in _KNOWN else None
    return None


def language_label(code: str) -> str | None:
    """Name of a language on a button of the disc: in itself ("Français", "English"), or in the
    language of the interface when it is not written in the Latin alphabet; ``None`` for a code
    that has no name here (``und``…).
    """
    known = language_code(code) or ""
    if known in _OWN_NAMES:
        return _OWN_NAMES[known]
    return tr(_OTHER_NAMES[known]) if known in _OTHER_NAMES else None


def guess_language(path: Path) -> str:
    """Language of a subtitle file from its name; ``und`` if nothing indicates it.

    The language is read at the end of the name only, where it is written
    (``film.forced.fr.srt`` → ``fre``): a word of the title is no language ("La Vie en Rose" is
    not in English), and the first word never is one ("Fargo"). What may follow the language is
    passed over: ``forced``, ``sdh``, ``hi``, ``cc``, ``default`` and ``full``
    (``film.en.hi.srt``, for the hearing impaired, is not in Hindi; ``film.hi.srt`` is), and the
    region or the script of a tag (``film.pt-BR.srt`` → ``por``).
    """
    stem = path.stem
    tokens = list(_TOKEN.finditer(stem))[1:]
    flags: list[str] = []
    while tokens and tokens[-1][0].lower() in _FLAGS:
        flags.append(tokens.pop()[0])
    candidates: list[str | None] = []
    if tokens:
        candidates = [language_code(tokens[-1][0])]
    if len(tokens) > 1:
        # "fr-CA" is the French of Canada, not Catalan; "pt_BR" is read when "BR" says nothing.
        before, last = tokens[-2:]
        hyphen, underscore = (_tag_language(stem, before, last, sign) for sign in "-_")
        candidates = [hyphen, *candidates, underscore]
    # Then what was passed over, when nothing before it is a language: "hi" is Hindi too.
    candidates += [language_code(flag) for flag in flags]
    return next((code for code in candidates if code is not None), UNDETERMINED)


def has_forced_token(path: Path) -> bool:
    """True if the name of a subtitle file says that its subtitles are forced: a ``forced`` word
    in the run that ends the name and is made of what a name may say after its title, flags and
    languages (``film.forced.fr.srt``, ``film.fr.forced.srt``, ``film.forced.pt-BR.srt``,
    ``film.forced.zh-Hant.srt``). A ``forced`` word of the title is no flag, and the first word
    always is the title: ``The.Forced.Hand.fr.srt`` and ``forced.fr.srt`` are not forced. Read as
    :func:`guess_language` reads the name, so the two agree on where the title ends.
    """
    stem = path.stem
    tokens = list(_TOKEN.finditer(stem))[1:]
    forced = False
    while tokens:
        last = tokens[-1]
        word = last[0].lower()
        if word in _FLAGS:
            forced = forced or word == "forced"
        elif language_code(word) is None and not (
            len(tokens) > 1
            and any(_tag_language(stem, tokens[-2], last, sign) is not None for sign in "-_")
        ):
            break  # a word of the title: what is before it is not said after the title
        tokens.pop()
    return forced


def _tag_language(stem: str, before: re.Match[str], last: re.Match[str], sign: str) -> str | None:
    """The language of a tag that ends ``stem``, its two parts joined by ``sign``, or ``None``.

    A tag stands on its own: "film.pt-BR", not the end of "Tout-en-un".
    """
    joined = stem[before.end() : last.start()] == sign
    if not joined or stem[before.start() - 1] == "-" or _SUBTAG.fullmatch(last[0]) is None:
        return None
    return language_code(before[0])
