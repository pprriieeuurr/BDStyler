"""The checks of the finished site: every page is read back, and its links, pictures, headings and
attributes are verified. What is found stops the build.
"""

from __future__ import annotations

import posixpath
import re
import urllib.parse
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path

from .config import ADDRESS

VOID = {"area", "br", "col", "hr", "img", "input", "link", "meta", "rect", "path", "source", "wbr"}
PICTURES = {".webp", ".png", ".jpg"}
#: The elements that only their contents name for a screen reader.
NAMED = {"a", "button", "summary"}


@dataclass
class Element:
    tag: str
    attributes: dict[str, str]
    text: str = ""


@dataclass
class Reading(HTMLParser):
    """What the checks need to know of a page."""

    ids: list[str] = field(default_factory=list)
    links: list[tuple[str, dict[str, str]]] = field(default_factory=list)
    files: list[str] = field(default_factory=list)
    headings: list[tuple[int, str]] = field(default_factory=list)
    images: list[dict[str, str]] = field(default_factory=list)
    metas: dict[str, str] = field(default_factory=dict)
    alternates: dict[str, str] = field(default_factory=dict)
    canonical: str = ""
    title: str = ""
    language: str = ""
    errors: list[str] = field(default_factory=list)
    stack: list[Element] = field(default_factory=list)
    text: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        super().__init__(convert_charrefs=True)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = {name: value or "" for name, value in attrs}
        if len(attributes) != len(attrs):
            self.errors.append(f"<{tag}> has an attribute twice")
        for name in attributes:
            if name.startswith("on") or name == "style":
                self.errors.append(f"<{tag}> has an attribute {name}")
        if "id" in attributes:
            self.ids.append(attributes["id"])
        if tag == "html":
            self.language = attributes.get("lang", "")
        elif tag == "a":
            address = attributes.get("href", "")
            if posixpath.splitext(address)[1] in PICTURES and ":" not in address:
                self.files.append(address)  # a picture that one opens in its own size
            else:
                self.links.append((address, attributes))
        elif tag == "img":
            self.images.append(attributes)
            self.files.append(attributes.get("src", ""))
            for candidate in filter(None, attributes.get("srcset", "").split(",")):
                self.files.append(candidate.split()[0])
            for element in self.stack:
                element.text += attributes.get("alt", "")
        elif tag == "script":
            if attributes.get("src"):
                self.files.append(attributes["src"])
            elif attributes.get("type") != "application/ld+json":
                self.errors.append("a script written in the page")
        elif tag == "style":
            self.errors.append("a style written in the page")
        elif tag == "form" and attributes.get("method") != "dialog":
            self.links.append((attributes.get("action", ""), {}))
        elif tag == "input" and "data-index" in attributes:
            self.files.append(attributes["data-index"])
        elif tag == "meta":
            name = attributes.get("name") or attributes.get("property") or ""
            if name:
                self.metas[name] = attributes.get("content", "")
        elif tag == "link":
            kind = attributes.get("rel", "")
            if kind == "canonical":
                self.canonical = attributes["href"]
            elif kind == "alternate":
                self.alternates[attributes["hreflang"]] = attributes["href"]
            else:
                self.files.append(attributes["href"])
        if tag not in VOID:
            label = attributes.get("aria-label", "")
            self.stack.append(Element(tag, attributes, label))

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        """An element of a drawing that closes itself."""

    def handle_endtag(self, tag: str) -> None:
        if not self.stack or self.stack[-1].tag != tag:
            last = self.stack[-1].tag if self.stack else "nothing"
            self.errors.append(f"</{tag}> closes <{last}>")
            return
        element = self.stack.pop()
        text = re.sub(r"\s+", " ", element.text).strip()
        if re.fullmatch(r"h[1-6]", tag):
            # A hidden part is shown in the place of another: the words of a wrong address.
            if not any("hidden" in parent.attributes for parent in self.stack):
                self.headings.append((int(tag[1]), text))
            if not text:
                self.errors.append(f"an empty <{tag}>")
        elif tag == "title":
            self.title = text
        elif tag in NAMED and not text and element.attributes.get("aria-hidden") != "true":
            self.errors.append(f"a <{tag}> without a name: {element.attributes}")

    def handle_data(self, data: str) -> None:
        hidden = any(element.attributes.get("aria-hidden") == "true" for element in self.stack)
        if self.stack and self.stack[-1].tag not in ("script", "style"):
            self.text.append(data)
            if data.strip() == "None":
                self.errors.append(f"a <{self.stack[-1].tag}> that says “None”")
        for element in self.stack:
            if not hidden or element.tag == "title":
                element.text += data


def read(path: Path) -> Reading:
    reading = Reading()
    reading.feed(path.read_text(encoding="utf-8"))
    reading.close()
    if reading.stack:
        reading.errors.append(f"<{reading.stack[-1].tag}> is never closed")
    return reading


def check(out: Path, downloads: set[str], *, preview: bool) -> Iterator[str]:
    """The faults of the site written in ``out``."""
    pages = {path.relative_to(out).as_posix(): read(path) for path in sorted(out.rglob("*.html"))}
    base = urllib.parse.urlsplit(ADDRESS).path
    titles: Counter[tuple[str, str]] = Counter()
    for name, page in pages.items():
        for error in _page(name, page):
            yield f"{name}: {error}"
        titles[page.language, page.title] += 1
        folder = posixpath.dirname(name)

        def local(address: str, folder: str = folder) -> str:
            """The file of the site that an address of the page means."""
            path = urllib.parse.unquote(address)
            if path.startswith(base):
                path = path[len(base) :]
            else:
                path = posixpath.normpath(posixpath.join(folder, path))
            path = "" if path == "." else path
            return posixpath.join(path, "index.html") if not posixpath.splitext(path)[1] else path

        for address in page.files:
            if address.startswith("https://"):
                if not preview or not address.startswith("https://fonts.googleapis.com/"):
                    yield f"{name}: a file from elsewhere: {address}"
                continue
            if not (out / local(address.partition("?")[0])).is_file():
                yield f"{name}: a file that does not exist: {address}"
        for address, attributes in page.links:
            if address.startswith("https://"):
                if "/releases/download/" in address and address not in downloads:
                    yield f"{name}: a file that the release does not have: {address}"
                if attributes and "noopener" not in attributes.get("rel", ""):
                    yield f"{name}: a link to the outside without rel=noopener: {address}"
                continue
            if re.match(r"[a-z]+:", address) or not address:
                yield f"{name}: an address that was not expected: {address!r}"
                continue
            path, _, anchor = address.partition("#")
            target = local(path) if path else name
            if target not in pages:
                yield f"{name}: a link to a page that does not exist: {address}"
            elif anchor and urllib.parse.unquote(anchor) not in pages[target].ids:
                yield f"{name}: a link to an anchor that does not exist: {address}"
            elif path and not path.endswith("/"):
                yield f"{name}: a link that GitHub Pages would redirect: {address}"
        for language, address in page.alternates.items():
            other = pages.get(posixpath.join(address.removeprefix(ADDRESS), "index.html"))
            if other is None:
                yield f"{name}: no page in {language}: {address}"
            elif other.alternates != page.alternates:
                yield f"{name}: {address} does not name the same translations"
            elif language != "x-default" and other.language != language:
                yield f"{name}: {address} is not in {language}"
    for (language, title), count in titles.items():
        if count > 1:
            yield f"{count} pages have the title “{title}” ({language})"


def _page(name: str, page: Reading) -> Iterator[str]:
    yield from page.errors
    for value, count in Counter(page.ids).items():
        if count > 1:
            yield f"the id {value} is there {count} times"
    if [level for level, _ in page.headings].count(1) != 1:
        yield "it does not have exactly one <h1>"
    # In the footer and the dialog, the headings start again from the second level.
    last = 0
    for level, text in page.headings:
        if last and level > last + 1:
            yield f"the heading “{text}” (h{level}) comes under an h{last}"
        last = level
    for image in page.images:
        if "alt" not in image or not image.get("width") or not image.get("height"):
            yield f"a picture without its alt or its size: {image.get('src')}"
    description = page.metas.get("description", "")
    if not 20 <= len(page.title) <= 90 and name != "404.html":
        yield f"a title of {len(page.title)} characters: {page.title}"
    if not 40 <= len(description) <= 250:
        yield f"a description of {len(description)} characters"
    for words in (page.title, page.metas.get("og:title", ""), description):
        if re.search(r"&(?:amp|quot|lt|gt|#x?[0-9a-fA-F]+);", words):
            yield f"escaped twice: {words}"
    if name != "404.html" and page.canonical != ADDRESS + name.removesuffix("index.html"):
        yield f"it says that its address is {page.canonical}"
    text = " ".join(page.text)
    left = re.search(r"\{[a-z_]+\}|\*\*|\]\(", text)
    if left:
        yield f"something was not filled in: …{text[max(0, left.start() - 30) : left.end() + 20]}…"
