"""Track language codes: "bibliographic" ISO 639-2 (``fre``, ``ger``), the ones discs use.

:func:`guess_language` guesses the language of a subtitle file from its name, following the
common conventions (``film.fr.srt``, ``film.fre.srt``, ``film.French.srt``, ``film_FRA.srt``);
:func:`language_code` normalizes a code typed or read elsewhere (two or three letters,
"terminological" variant ``fra``/``deu`` brought back to ``fre``/``ger``).
"""

from __future__ import annotations

import re
from pathlib import Path

__all__ = ["UNDETERMINED", "guess_language", "language_code"]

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
#: ISO 639-2/T (terminological) → 639-2/B, for the languages where they differ.
_TERMINOLOGIC = {
    "fra": "fre", "deu": "ger", "nld": "dut", "zho": "chi", "ces": "cze", "ell": "gre",
    "ron": "rum", "slk": "slo", "eus": "baq", "fas": "per", "isl": "ice", "msa": "may",
    "hye": "arm", "kat": "geo", "mkd": "mac", "sqi": "alb", "cym": "wel", "bod": "tib",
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
_KNOWN = {*_TWO_LETTERS.values(), *_TERMINOLOGIC.values(), UNDETERMINED, "mul", "zxx"}
_SEPARATORS = re.compile(r"[\s._\-\[\]()]+")


def language_code(text: str) -> str | None:
    """ISO 639-2/B code of ``text`` (``fr``, ``fre``, ``fra``, ``French``…), or ``None``."""
    token = text.strip().lower()
    if token in _NAMES:
        return _NAMES[token]
    if len(token) == 2:
        return _TWO_LETTERS.get(token)
    if len(token) == 3:
        token = _TERMINOLOGIC.get(token, token)
        return token if token in _KNOWN else None
    return None


def guess_language(path: Path) -> str:
    """Language of a subtitle file from its name; ``und`` if nothing indicates it.

    The tokens are read from the end to the start (``film.forced.fr.srt`` → ``fre``), ignoring
    the first one, which is usually the name of the movie ("Fargo" is not a language).
    """
    tokens = [token for token in _SEPARATORS.split(path.stem) if token]
    for token in reversed(tokens[1:]):
        code = language_code(token)
        if code is not None:
            return code
    return UNDETERMINED
