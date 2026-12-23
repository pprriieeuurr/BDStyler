"""The documentation: the booklet with its contents, and one page for each chapter of the books of
``docs/``. The Markdown files stay the only source: nothing of them is copied by hand.
"""

from __future__ import annotations

import html
import posixpath
import re
import urllib.parse
from dataclasses import dataclass, field
from pathlib import Path

from ..config import ADDRESS, BOOKS, DEFAULT, DOCS, GUIDE_GROUPS, REPOSITORY, ROOT, Book
from ..layout import structured
from ..markdown import Converter, Document, MarkdownError, plain
from ..site import Content, SiteError, View
from ..typography import polish

_NUMBER = re.compile(r"(\d+)\. ")
_VERSION = re.compile(r'^__version__ = "(\d+\.\d+)', re.MULTILINE)
_CONTENTS = re.compile(
    r"(?:\d+\.|\*) \[(?P<title>[^\]]+)\]\((?P<file>[\w-]+\.md)\)(?: ?: (?P<text>.+))?"
)


@dataclass
class Chapter:
    book: Book
    language: str
    path: Path
    name: str  # "02-installing", "README"
    document: Document  # converted without its links: its headings and its text
    summary: str = ""

    @property
    def key(self) -> str:
        return f"{self.book.key}:{self.name}"

    @property
    def number(self) -> int:
        match = re.match(r"(\d+)-", self.name)
        return int(match[1]) if match else 0

    @property
    def title(self) -> str:
        """The title of the chapter, without its number."""
        return _NUMBER.sub("", self.document.headings[0].text, count=1)

    @property
    def title_html(self) -> str:
        return _NUMBER.sub("", self.document.headings[0].html, count=1)

    @property
    def folder(self) -> str:
        """Its address under the language: "docs/guide/installing"."""
        if self.name == "README":
            return self.book.path
        return posixpath.join(self.book.path, re.sub(r"^\d+-", "", self.name))

    @property
    def source(self) -> str:
        return self.path.relative_to(ROOT).as_posix()


@dataclass
class Library:
    """The books, read once, in every language."""

    chapters: dict[tuple[str, str], list[Chapter]] = field(default_factory=dict)
    by_path: dict[str, Chapter] = field(default_factory=dict)

    def book(self, key: str, language: str) -> list[Chapter]:
        return self.chapters.get((key, language)) or self.chapters[key, DEFAULT]


def read(languages: list[str]) -> Library:
    library = Library()
    for book in BOOKS:
        for language in book.languages:
            if language not in languages:
                continue
            folder = DOCS / book.folder.format(language=language)
            chapters = [_chapter(book, language, path) for path in sorted(folder.glob("*.md"))]
            index = next(chapter for chapter in chapters if chapter.name == "README")
            numbered = [chapter for chapter in chapters if chapter is not index]
            order = _summaries(index, numbered)
            numbered.sort(key=lambda chapter: order.index(chapter.name))
            library.chapters[book.key, language] = [index, *numbered]
            for chapter in chapters:
                library.by_path[chapter.source] = chapter
    return library


def _chapter(book: Book, language: str, path: Path) -> Chapter:
    source = path.relative_to(ROOT).as_posix()
    converter = Converter(
        source,
        link=lambda target: (target, ""),
        picture=lambda alt, target: "",
        typography=polish(language),
    )
    document = converter.convert(path.read_text(encoding="utf-8"))
    if not document.headings or document.headings[0].level != 1:
        raise MarkdownError(f"{source}: no title on the first line")
    return Chapter(book, language, path, path.stem, document)


def _summaries(index: Chapter, chapters: list[Chapter]) -> list[str]:
    """Gives each chapter the line that the contents of its book have for it; returns the order."""
    text = re.sub(r"\n +", " ", index.path.read_text(encoding="utf-8"))
    names = {chapter.name: chapter for chapter in chapters}
    order = []
    for line in text.split("\n"):
        match = _CONTENTS.match(line)
        if match and match["file"].removesuffix(".md") in names:
            name = match["file"].removesuffix(".md")
            if name in order:
                continue
            order.append(name)
            summary = (match["text"] or "").strip().rstrip(".")
            names[name].summary = summary[:1].upper() + summary[1:] + "." if summary else ""
    missing = set(names) - set(order)
    if missing:
        raise SiteError(f"{index.source} does not list {', '.join(sorted(missing))}")
    return order


# --------------------------------------------------------------------------- the links
class Linker:
    """The links of a document of the repository, turned into those of the site: to a page of the
    site when the file is one, else to the file on GitHub. A link that leads nowhere is an error."""

    def __init__(self, view: View, library: Library, chapter: Chapter) -> None:
        self.view = view
        self.library = library
        self.chapter = chapter

    def fail(self, target: str) -> SiteError:
        return SiteError(f"{self.chapter.source}: a link that leads nowhere: {target}")

    def link(self, target: str) -> tuple[str, str]:
        if target.startswith(("https://", "http://")):
            return target, ' rel="noopener"'
        path, _, anchor = target.partition("#")
        anchor = urllib.parse.unquote(anchor)
        if not path:
            file = self.chapter.source
        else:
            folder = posixpath.dirname(self.chapter.source)
            file = posixpath.normpath(posixpath.join(folder, urllib.parse.unquote(path)))
        chapter = self.library.by_path.get(file)
        if chapter is None:
            place = ROOT / file
            if not place.exists():
                raise self.fail(target)
            kind = "tree" if place.is_dir() else "blob"
            address = f"{REPOSITORY}/{kind}/main/{urllib.parse.quote(file)}"
            return f"{address}#{anchor}" if anchor else address, ' rel="noopener"'
        if anchor and anchor not in {heading.anchor for heading in chapter.document.headings}:
            raise self.fail(target)
        page = self.view.site.pages[chapter.key, chapter.language]
        more = f' hreflang="{chapter.language}"' if chapter.language != self.view.language else ""
        return self.view.to(page, urllib.parse.quote(anchor)), more

    def picture(self, alt: str, target: str) -> str:
        folder = posixpath.dirname(self.chapter.source)
        file = posixpath.normpath(posixpath.join(folder, target))
        if not file.startswith("docs/images/") or not (ROOT / file).is_file():
            raise self.fail(target)
        address, width, height = self.view.docs_picture(ROOT / file)
        label = self.view.tw("docs.picture")
        return (
            f'<figure><a href="{address}" title="{label}"><img src="{address}" width="{width}" '
            f'height="{height}" alt="{html.escape(alt)}" loading="lazy" decoding="async"></a></figure>'
        )


# --------------------------------------------------------------------------- the pages
def search_box(view: View, *, large: bool = False) -> str:
    """The field of the search; without a script, it leads to the contents."""
    action = view.to(view.site.find("docs", view.language))
    size = " large" if large else ""
    label = view.tw("docs.search")
    return (
        f'<form class="search{size}" role="search" action="{action}" method="get">'
        f'<label><span class="hidden">{label}</span>{view.icon("search", 28 if large else 22)}'
        f'<input type="search" name="q" autocomplete="off" spellcheck="false" '
        f'placeholder="{view.tw("docs.search_example") if large else label}" '
        f'data-index="{view.relative(f"assets/search/{view.language}.json")}" '
        f'data-root="{view.relative("")}" data-one="{view.tw("docs.search_result")}" '
        f'data-many="{html.escape(view.get("docs.search_results"))}" '
        f'data-none="{view.tw("docs.search_none")}" data-error="{view.tw("docs.search_error")}">'
        f'</label><div class="results" hidden></div></form>'
    )


def described() -> str:
    """The version that the books describe ("2.1"): the one of the sources beside them."""
    found = _VERSION.search((ROOT / "src/bdstyler/__init__.py").read_text(encoding="utf-8"))
    if not found:
        raise SiteError("src/bdstyler/__init__.py: the version is not where it was")
    return found[1]


def ahead(view: View, version: str) -> str:
    """The books are written before the release that they describe comes out: a line says so."""

    def rank(minor: str) -> list[int]:
        return [int(part) for part in minor.split(".")]

    if rank(version) <= rank(view.release.minor):
        return ""
    return f'<p class="ahead">{view.t("docs.ahead", next=version)}</p>'


def contents(
    view: View, chapters: list[Chapter], current: Chapter | None, *, summaries: bool
) -> str:
    """The numbered contents of a book, those of the user guide in groups."""
    out = []
    groups = [(None, chapters[1:])]
    if chapters[0].book.key == "guide":
        names = view.get("docs.groups")
        groups = []
        start = 1
        for name, size in zip(names, GUIDE_GROUPS, strict=True):
            groups.append((name, chapters[start : start + size]))
            start += size
        assert start == len(chapters), "GUIDE_GROUPS does not hold every chapter of the guide"
    for name, group in groups:
        items = []
        for chapter in group:
            page = view.site.pages[chapter.key, chapter.language]
            here = ' aria-current="page"' if chapter is current else ""
            number = f"<b>{chapter.number}</b>" if chapter.number else "<b></b>"
            text = f"<em>{summary(view, chapter)}</em>" if summaries and chapter.summary else ""
            items.append(
                f'<li><a href="{view.to(page)}"{here}>{number}'
                f"<span><strong>{chapter.title_html}</strong>{text}</span></a></li>"
            )
        # Beside a chapter, the contents come before its title: no heading there.
        tag, kind = ("h3", "") if current is None else ("p", ' class="contents-name"')
        title = f"<{tag}{kind}>{view.md(name)}</{tag}>" if name else ""
        out.append(f'<div class="contents-group">{title}<ul>{"".join(items)}</ul></div>')
    return "".join(out)


def summary(view: View, chapter: Chapter) -> str:
    converter = Converter(
        chapter.source, link=lambda _: ("", ""), typography=polish(chapter.language)
    )
    return converter.inline(chapter.summary)


def render_home(view: View, library: Library) -> Content:
    guide = library.book("guide", view.language)
    start = "".join(
        f"<li><h3>{view.md(title)}</h3><p>{view.md(text)}</p></li>"
        for title, text in view.get("docs.start")
    )
    sought = []
    for title, target in view.get("docs.sought"):
        address, _ = view.link(target)
        sought.append(f'<li><a href="{address}">{view.md(title)}</a></li>')
    keys = "".join(
        f"<li><span>{''.join(f'<kbd>{html.escape(key)}</kbd>' for key in keys.split('+'))}</span>"
        f"<b>{view.md(text)}</b></li>"
        for keys, text in view.get("docs.keys")
    )
    books = []
    for index, (book, texts) in enumerate(zip(BOOKS, view.get("docs.books"), strict=True)):
        page = view.site.find(f"{book.key}:README", view.language)
        foreign = f' hreflang="{page.language}"' if page.language != view.language else ""
        books.append(
            f'<li><a class="book book-{index + 1}" href="{view.to(page)}"{foreign}><b>{view.md(texts[0])}</b>'
            f"<span>{view.md(texts[1])}</span><i>{view.md(texts[2])}</i></a></li>"
        )
    body = f"""<section class="docs-top"><div class="in">
<h1>{view.t("docs.heading")}</h1>
<div><p>{view.t("docs.lead")}</p>{search_box(view, large=True)}<p class="search-hint">{view.t("docs.search_hint")}</p>{ahead(view, described())}</div>
</div></section>
<section class="booklet"><div class="booklet-left"><h2 id="contents">{view.t("docs.contents")}</h2>
{contents(view, guide, None, summaries=True)}</div>
<div class="booklet-right"><h2>{view.t("docs.start_title")}</h2><ul class="starts">{start}</ul>
<div class="sought"><h3>{view.t("docs.sought_title")}</h3><ul>{"".join(sought)}</ul></div></div>
<i class="staple staple-1"></i><i class="staple staple-2"></i></section>
<section class="books"><div class="in"><h2>{view.t("docs.books_title")}</h2><ul class="pile">{"".join(books)}</ul></div></section>
<section class="keys"><div class="in"><h2>{view.tt("docs.keys_title")}</h2><div><ul>{keys}</ul><p>{view.t("docs.keys_more")}</p></div></div></section>"""
    return Content(
        title=view.words(view.get("docs.title")),
        description=view.words(view.get("docs.description")),
        body=body,
        kind="docs",
    )


def render_chapter(view: View, library: Library, chapter: Chapter) -> Content:
    linker = Linker(view, library, chapter)
    converter = Converter(
        chapter.source,
        link=linker.link,
        picture=linker.picture,
        typography=polish(view.language),
        alerts={
            kind: view.get(f"common.{kind}")
            for kind in ("note", "tip", "important", "warning", "caution")
        },
        drop_title=True,
        table_label=view.get("common.table"),
    )
    document = converter.convert(chapter.path.read_text(encoding="utf-8"))
    chapters = library.book(chapter.book.key, chapter.language)
    numbered = chapters[1:]
    book_title = view.t(f"docs.{chapter.book.key}")
    book = view.site.pages[chapters[0].key, chapter.language]
    count = str(len(numbered))
    parts = [heading for heading in document.headings if heading.level == 2]
    inside = ""
    if len(parts) > 1:
        links = "".join(
            f'<li><a href="#{urllib.parse.quote(heading.anchor)}">{heading.html}</a></li>'
            for heading in parts
        )
        inside = (
            f'<nav class="inside" aria-label="{view.tw("docs.inside")}"><details><summary>'
            f"{view.t('docs.inside')}{view.icon('chevron_down', 20)}</summary><ol>{links}</ol></details></nav>"
        )
    turns = []
    place = chapters.index(chapter)
    for other, name, icon in (
        (place - 1, "previous", "arrow_left"),
        (place + 1, "next", "arrow_right"),
    ):
        if 0 <= other < len(chapters):
            target = chapters[other]
            page = view.site.pages[target.key, target.language]
            turns.append(
                f'<a class="turn turn-{name}" rel="{name[:4]}" href="{view.to(page)}">{view.icon(icon, 26)}'
                f"<span><i>{view.t(f'docs.{name}')}</i><b>{target.title_html}</b></span></a>"
            )
    number = f'<b class="num">{chapter.number}</b>' if chapter.number else ""
    where = (
        view.t("docs.chapter", number=str(chapter.number), count=count) if chapter.number else ""
    )
    docs = view.to(view.site.find("docs", view.language))
    edit = f"{REPOSITORY}/blob/main/{urllib.parse.quote(chapter.source)}"
    body = f"""<div class="chapter-top"><div class="in"><p class="trail"><a href="{docs}">{view.t("nav.docs")}</a> <a href="{view.to(book)}">{book_title}</a></p>{search_box(view)}</div></div>
<div class="open-book">
<nav class="book-contents" aria-label="{view.tw("docs.contents")}"><details><summary><span>{book_title}</span>{view.icon("chevron_down", 20)}</summary>
{contents(view, chapters, chapter, summaries=False)}</details></nav>
<article class="chapter">
<header>{number}<h1>{chapter.title_html}</h1></header>
{ahead(view, described())}
{inside}
<div class="prose">{document.html}</div>
<nav class="turns" aria-label="{view.tw("docs.contents")}">{"".join(turns)}</nav>
<p class="folio"><span>{where}</span><a href="{edit}" rel="noopener">{view.t("docs.edit")}</a></p>
</article>
<i class="staple staple-1"></i><i class="staple staple-2"></i>
</div>"""
    crumbs = [
        (view.get("nav.docs"), view.site.find("docs", view.language).folder),
        (view.get(f"docs.{chapter.book.key}"), book.folder),
        (chapter.title, view.page.folder),
    ]
    data = {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": index, "name": name, "item": ADDRESS + address}
            for index, (name, address) in enumerate(crumbs, 1)
        ],
    }
    return Content(
        title=tab_title(view, chapter, plain(book_title)),
        description=description(document),
        body=body,
        kind="reading",
        head=structured(data),
        search=[
            (section.anchor, _NUMBER.sub("", section.title, count=1), section.text)
            for section in chapter.document.sections
        ],
    )


def tab_title(view: View, chapter: Chapter, book_title: str) -> str:
    """What the tab of the browser and the search engines show. The title of the first page of a
    book is the name of the book, which says BDStyler already."""
    if chapter.name == "README":
        return f"{html.escape(chapter.title)} | {view.t('nav.docs')}"
    return f"{html.escape(chapter.title)} | {html.escape(book_title)} | BDStyler"


def description(document: Document) -> str:
    """The beginning of the chapter, cut at the end of a word."""
    text = next((section.text for section in document.sections if section.text), document.title)
    if len(text) > 158:
        text = text[:158].rsplit(" ", 1)[0].rstrip(" ,;:(") + "…"
    return html.escape(text)
