"""The site as a whole: its pages, their addresses in each language, its texts and pictures."""

from __future__ import annotations

import hashlib
import html
import posixpath
import re
import tomllib
import urllib.parse
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import pictures
from .config import ADDRESS, CHANNEL, DEFAULT, DOCS, LANGUAGES, REPOSITORY, STATIC, TEXTS
from .icons import icon
from .markdown import Converter, plain
from .release import Release
from .typography import polish

Render = Callable[["View"], "Content"]


class SiteError(ValueError):
    """Something that the site refers to and that does not exist."""


@dataclass
class Content:
    """What a page puts between the header and the footer that all of them share."""

    title: str  # escaped, as the description is: they go in attributes as they are
    description: str
    body: str
    kind: str = ""  # the class of the <main> of the page
    head: str = ""
    #: What the search finds in the page: an anchor, a heading, a text.
    search: list[tuple[str, str, str]] = field(default_factory=list)


@dataclass
class Page:
    key: str  # "home", "guide:02-installing", "tutorial:first-disc"…
    language: str
    path: str  # in the site, without a slash at its ends; "" for the first page
    render: Render
    #: The anchors of its headings, in their order (the documentation and the tutorials).
    anchors: list[str] = field(default_factory=list)
    file: str = ""  # its name in the site when it is not <path>/index.html

    @property
    def output(self) -> str:
        return self.file or posixpath.join(self.path, "index.html")

    @property
    def folder(self) -> str:
        return f"{self.path}/" if self.path else ""

    @property
    def section(self) -> str:
        """The entry of the main menu that the page belongs to."""
        kind = self.key.partition(":")[0]
        return {"guide": "docs", "advanced": "docs", "reference": "docs"}.get(
            kind, "tutorials" if kind == "tutorial" else kind
        )


@dataclass
class Site:
    release: Release
    texts: dict[str, dict[str, Any]]
    fonts: str = "none"  # "none", "web" (the preview on a computer) or "files" (the real site)
    pages: dict[tuple[str, str], Page] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    #: The pictures that the pages show: they are the ones that are published.
    pictures: set[str] = field(default_factory=set)

    def add(self, page: Page) -> Page:
        assert (page.key, page.language) not in self.pages, page.key
        self.pages[page.key, page.language] = page
        return page

    def find(self, key: str, language: str) -> Page:
        """The page in that language, or in English when it exists in English only."""
        page = self.pages.get((key, language)) or self.pages.get((key, DEFAULT))
        if page is None:
            raise SiteError(f"no page {key}")
        return page

    def translations(self, page: Page) -> dict[str, Page]:
        return {
            language: self.pages[page.key, language]
            for language in LANGUAGES
            if (page.key, language) in self.pages
        }

    def warn(self, text: str) -> None:
        if text not in self.warnings:
            self.warnings.append(text)


def load_texts() -> dict[str, dict[str, Any]]:
    """The texts of the site in each language that has some."""
    return {
        language: tomllib.loads(path.read_text(encoding="utf-8"))
        for language in LANGUAGES
        if (path := TEXTS / f"{language}.toml").is_file()
    }


_PLACEHOLDER = re.compile(r"\{([a-z_0-9]+)\}")
#: The first day of a month, where it is not written as the others.
_FIRST = {"fr": "1er", "it": "1º"}


class View:
    """One page being made: the texts, links and pictures as that page writes them."""

    def __init__(self, site: Site, page: Page) -> None:
        self.site = site
        self.page = page
        self.language = page.language
        self.texts = site.texts[page.language]
        self.release = site.release
        self.values = {
            "version": site.release.version,
            "minor": site.release.minor,
            "date": self.day(),
        }

    # ------------------------------------------------------------------ the texts
    def get(self, key: str) -> Any:
        """The text, the list or the group of texts of that name: ``"home.hero.title"``."""
        value: Any = self.texts
        for part in key.split("."):
            if not isinstance(value, dict) or part not in value:
                raise SiteError(f"{self.language}.toml has no text {key}")
            value = value[part]
        return value

    def fill(self, text: str, **values: str) -> str:
        """Replaces ``{version}`` and the other names between braces."""
        known = {**self.values, **values}

        def value(match: re.Match[str]) -> str:
            if match[1] not in known:
                raise SiteError(f"{self.language}: nothing to put in {match[0]} ({text[:60]})")
            return known[match[1]]

        return _PLACEHOLDER.sub(value, text)

    def md(self, text: str, **values: str) -> str:
        """A text with its light Markdown (bold, code, links), as HTML."""
        converter = Converter(
            f"{self.language}: “{text[:40]}”", link=self.link, typography=polish(self.language)
        )
        return converter.inline(self.fill(text, **values))

    def t(self, key: str, **values: str) -> str:
        """The text of that name, as HTML."""
        text = self.get(key)
        if not isinstance(text, str):
            raise SiteError(f"{self.language}.toml: {key} is not a text")
        return self.md(text, **values)

    def t_text(self, text: str, **values: str) -> str:
        """A text at hand with its values filled in, as HTML."""
        return self.md(text, **values)

    def title(self, text: str) -> str:
        """A title: a line break is one, which the styles remove where the window is too narrow."""
        return " <br>".join(self.md(line) for line in text.split("\n"))

    def tt(self, key: str) -> str:
        return self.title(self.get(key))

    def words(self, text: str, **values: str) -> str:
        """A text without any mark-up, ready for an attribute."""
        return html.escape(plain(self.md(text, **values)))

    def tw(self, key: str, **values: str) -> str:
        return self.words(self.get(key), **values)

    def each(self, key: str) -> Iterator[dict[str, Any]]:
        yield from self.get(key)

    def day(self) -> str:
        """The date of the release, as one writes it in the language."""
        months = self.texts["common"]["months"]
        day = self.site.release.day
        number = _FIRST.get(self.language, "1") if day.day == 1 else str(day.day)
        pattern: str = self.texts["common"]["date"]
        return (
            pattern.replace("{day}", number)
            .replace("{month}", months[day.month - 1])
            .replace("{year}", str(day.year))
        )

    def bytes(self, megabytes: int) -> str:
        pattern: str = self.texts["common"]["megabytes"]
        return polish(self.language)(pattern.replace("{size}", str(megabytes)))

    # ------------------------------------------------------------------ the addresses
    def relative(self, path: str) -> str:
        """The address of a path of the site, from the page."""
        if self.page.file:  # the page of a wrong address, shown at any depth
            return urllib.parse.urlsplit(ADDRESS).path + path
        start = self.page.path or "."
        address = posixpath.relpath(path.rstrip("/") or ".", start)
        if path.endswith("/") or not path:
            address = "./" if address == "." else f"{address}/"
        return address

    def to(self, page: Page, anchor: str = "") -> str:
        """The address of a page of the site, from this one."""
        if page is self.page and anchor:
            return f"#{anchor}"
        address = self.relative(page.folder)
        return f"{address}#{anchor}" if anchor else address

    def url(self, target: str) -> str:
        """The address that a text of the site means: ``page:download``, ``tutorial:wedding``,
        ``guide:02-installing#installing-ffmpeg`` (always with the anchor of the English
        chapter), ``repo:issues``, ``youtube:`` (the channel of the videos), or a complete
        address."""
        if target.startswith("#"):
            return target
        kind, _, rest = target.partition(":")
        if kind in ("https", "http"):
            return target
        if kind == "repo":
            return f"{REPOSITORY}/{rest}".rstrip("/")
        if kind == "latest":
            return self.release.url
        if kind == "youtube":
            return CHANNEL
        name, _, anchor = rest.partition("#")
        key = name if kind == "page" else f"{kind}:{name}"
        page = self.site.find(key, self.language)
        if anchor and page.anchors:
            english = self.site.find(key, DEFAULT).anchors
            if anchor not in english:
                raise SiteError(f"{self.page.key}: no heading {anchor} in {key}")
            anchor = page.anchors[english.index(anchor)]
        elif anchor and kind != "page":
            raise SiteError(f"{self.page.key}: no headings are known in {key}")
        return self.to(page, urllib.parse.quote(anchor))

    def link(self, target: str) -> tuple[str, str]:
        address = self.url(target)
        more = ""
        if address.startswith("http"):
            more = ' rel="noopener"'
        elif target.startswith(("advanced:", "reference:")) and self.language != DEFAULT:
            more = ' hreflang="en"'
        return address, more

    # ------------------------------------------------------------------ the pictures
    def icon(self, name: str, size: int = 24, cls: str = "") -> str:
        return icon(name, size, cls)

    def picture_file(self, name: str) -> tuple[str, Path]:
        """The picture of that name: in the language of the page if its words are in it."""
        for folder in (self.language, "all"):
            for suffix in (".webp", ".png", ".jpg"):
                path = STATIC / "img" / folder / f"{name}{suffix}"
                if path.is_file():
                    return f"assets/img/{folder}/{name}{suffix}", path
        for suffix in (".webp", ".png", ".jpg"):
            path = STATIC / "img" / DEFAULT / f"{name}{suffix}"
            if path.is_file():
                self.site.warn(f"the picture {name} is in English only ({self.language})")
                return f"assets/img/{DEFAULT}/{name}{suffix}", path
        raise SiteError(f"{self.page.key}: no picture {name}")

    def picture_url(self, name: str) -> str:
        address, _ = self.picture_file(name)
        self.site.pictures.add(address)
        return self.relative(address)

    def img(
        self, name: str, alt: str = "", *, cls: str = "", eager: bool = False, small: str = ""
    ) -> str:
        """An ``<img>`` with its size; ``alt`` is already HTML (``words``). ``small`` names a
        lighter version of the picture and says how wide the picture is shown (a CSS length)."""
        address = self.picture_url(name)
        width, height = pictures.size(self.picture_file(name)[1])
        more = f' class="{cls}"' if cls else ""
        if small:
            other, _, sizes = small.partition("|")
            light = self.picture_url(other)
            narrow, _ = pictures.size(self.picture_file(other)[1])
            more += f' srcset="{light} {narrow}w, {address} {width}w" sizes="{sizes}"'
        more += ' fetchpriority="high"' if eager else ' loading="lazy"'
        return (
            f'<img src="{address}" width="{width}" height="{height}" alt="{alt}"{more} '
            f'decoding="async">'
        )

    def opened(self, name: str, alt: str) -> str:
        """A picture that opens in its full size: a phone shows a window too small to be read."""
        address = self.picture_url(name)
        return f'<a href="{address}" title="{self.tw("docs.picture")}">{self.img(name, alt)}</a>'

    def docs_picture(self, path: Path) -> tuple[str, int, int]:
        """The address and the size of a picture of ``docs/images/``, or of its folder of a
        language."""
        address = f"assets/img/docs/{path.relative_to(DOCS / 'images').as_posix()}"
        self.site.pictures.add(address)
        return self.relative(address), *pictures.size(path)


def digest(path: Path) -> str:
    """A few characters that change with a file: its address changes with them, and a browser
    never keeps an old style for a new page."""
    return hashlib.sha256(path.read_bytes()).hexdigest()[:10]
