"""The index of the search: for each language, the text of the chapters, of the tutorials and of
the questions, cut at their headings, then the books that exist in English only. The browser loads
it when the field is used.
"""

from __future__ import annotations

import json

from .config import DEFAULT
from .site import Content, Page, Site

#: The order of the pages in the results that are worth the same: what helps a beginner first.
KINDS = ("faq", "tutorial", "guide", "advanced", "reference")


def index(site: Site, language: str, contents: dict[tuple[str, str], Content]) -> str:
    """The JSON of a language: its pages (address, title, kind, 1 if it is in another language),
    then their sections (page, anchor, heading, text)."""
    pages: list[list[object]] = []
    sections: list[list[object]] = []
    texts = site.texts[language]
    names = {
        "faq": texts["nav"]["faq"],
        "tutorial": texts["nav"]["tutorials"],
        "guide": texts["docs"]["guide"],
        "advanced": texts["docs"]["advanced"],
        "reference": texts["docs"]["reference"],
    }

    def kind(page: Page) -> str:
        return page.key.partition(":")[0]

    shown = [
        page
        for (key, its), page in site.pages.items()
        if (its == language or (its == DEFAULT and (key, language) not in site.pages))
        and key.partition(":")[0] in KINDS
        and contents[key, its].search
    ]
    shown.sort(key=lambda page: KINDS.index(kind(page)))
    for page in shown:
        content = contents[page.key, page.language]
        title = texts["faq"]["heading"] if page.key == "faq" else content.search[0][1]
        for anchor, heading, text in content.search:
            if text or heading != title:
                sections.append([len(pages), anchor, "" if heading == title else heading, text])
        name = names[kind(page)]
        if page.language != language:
            name += f" ({page.language.upper()})"
        pages.append([page.folder, title, name, int(page.language != language)])
    return json.dumps(
        {"pages": pages, "sections": sections}, ensure_ascii=False, separators=(",", ":")
    )
