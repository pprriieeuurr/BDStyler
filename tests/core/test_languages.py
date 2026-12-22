"""The name of a language on a button of the disc, for whoever watches it: in itself where any font
can write it, in the language of the interface otherwise.
"""

from __future__ import annotations

import unicodedata
from itertools import product
from string import ascii_lowercase

import pytest

from bdstyler import i18n
from bdstyler.core.languages import language_code, language_label
from bdstyler.models import TERMINOLOGIC_LANGUAGES

#: Every language that BDStyler tells from the others, by the code that the discs use.
CODES = sorted(
    {language_code("".join(pair)) for pair in product(ascii_lowercase, repeat=2)} - {None}
    | set(TERMINOLOGIC_LANGUAGES.values())
)
#: Those that are not written in the Latin alphabet, with their names in French.
FOREIGN = {
    "ara": "Arabe",
    "arm": "Arménien",
    "bul": "Bulgare",
    "chi": "Chinois",
    "geo": "Géorgien",
    "gre": "Grec",
    "heb": "Hébreu",
    "hin": "Hindi",
    "jpn": "Japonais",
    "kor": "Coréen",
    "mac": "Macédonien",
    "per": "Persan",
    "rus": "Russe",
    "srp": "Serbe",
    "tha": "Thaï",
    "tib": "Tibétain",
    "ukr": "Ukrainien",
}


@pytest.mark.parametrize("code", CODES)
def test_every_language_has_its_name(code: str) -> None:
    name = language_label(code)
    assert name and name[0].isupper() and name != code
    if code in FOREIGN:
        assert name == FOREIGN[code]
    else:  # letters that every font of a menu has
        assert all("LATIN" in unicodedata.name(letter) for letter in name.replace(" ", "")), name


@pytest.mark.parametrize("text", ["fr", "fre", "fra", "FRE", " fr ", "French", "VF"])
def test_a_language_has_one_name_however_it_is_written(text: str) -> None:
    assert language_label(text) == "Français"


@pytest.mark.parametrize("text", ["und", "mul", "zxx", "", "xx", "xyz", "klingon"])
def test_what_is_no_known_language_has_none(text: str) -> None:
    assert language_label(text) is None


@pytest.mark.usefixtures("language")
@pytest.mark.parametrize("interface", i18n.available_languages())
def test_only_the_names_that_a_font_may_not_write_follow_the_interface(interface: str) -> None:
    own = {code: language_label(code) for code in CODES if code not in FOREIGN}
    i18n.install(interface)
    assert {code: language_label(code) for code in own} == own
    assert {code: language_label(code) for code in FOREIGN} == {
        code: i18n.tr(name) for code, name in FOREIGN.items()
    }


@pytest.mark.usefixtures("language")
@pytest.mark.parametrize("interface", i18n.available_languages())
def test_two_languages_never_have_the_same_name(interface: str) -> None:
    """But Norwegian, which has two codes: two buttons that say the same choose at random."""
    i18n.install(interface)
    names = [language_label(code) for code in CODES if code != "nob"]
    assert language_label("nob") == language_label("nor")
    assert len(set(names)) == len(names)
