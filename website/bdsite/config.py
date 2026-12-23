"""What the site is made of: its addresses, its languages, the books of its documentation."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

WEBSITE = Path(__file__).resolve().parents[1]
ROOT = WEBSITE.parent
DOCS = ROOT / "docs"
STATIC = WEBSITE / "static"
TEXTS = WEBSITE / "texts"
TUTORIALS = WEBSITE / "tutorials"

REPOSITORY = "https://github.com/pprriieeuurr/BDStyler"
#: The YouTube channel of the video tutorials, which are in English.
CHANNEL = "https://www.youtube.com/@BDStylerEnglish"
#: Where GitHub Pages serves the site. The pages link to each other with relative addresses: only
#: the head of the pages, the map of the site and the page of a wrong address use this one.
ADDRESS = "https://pprriieeuurr.github.io/BDStyler/"

#: The languages, in the order in which they are offered. The first one is at the root of the
#: site, and is what a reader gets when a page does not exist in their language.
LANGUAGES = {
    "en": "English",
    "fr": "Français",
    "de": "Deutsch",
    "es": "Español",
    "it": "Italiano",
}
DEFAULT = "en"


@dataclass(frozen=True)
class Book:
    """A folder of ``docs/`` that the site turns into pages."""

    key: str  # the word before the colon in the links: "guide:02-installing"
    folder: str  # in docs/, "{language}" standing for the language
    path: str  # in the site, under the language
    languages: tuple[str, ...]


BOOKS = (
    Book("guide", "user-guide/{language}", "docs/guide", tuple(LANGUAGES)),
    Book("advanced", "advanced-guide", "docs/advanced", (DEFAULT,)),
    Book("reference", "reference", "docs/reference", (DEFAULT,)),
)

#: The chapters of the user guide, grouped as the contents of the booklet show them.
GUIDE_GROUPS = (3, 5, 2, 3)

#: The pages of the site, besides the documentation and the tutorials: their key and their path.
PAGES = {
    "home": "",
    "download": "download",
    "templates": "templates",
    "tutorials": "tutorials",
    "docs": "docs",
    "faq": "faq",
}
