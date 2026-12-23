"""Markdown to HTML, for the documentation of the repository and the tutorials of the site.

A small converter rather than a library, for two reasons: the site is built with the standard
library alone, and it is **strict**. It knows the constructs that the documents use, and refuses
the others with the name of the file and the line, instead of publishing a page where a table or
a link has turned into text. When a document needs a construct that is missing here, either write
it another way or add the construct (and its test, in ``tests/test_website.py``).

Known: headings ``#`` to ``####``, paragraphs, lists (nested, ``*``, ``-`` or ``1.``), tables,
block quotes, the alerts of GitHub (``> [!NOTE]``…), fenced code, a picture alone on its line,
and in the text ``**bold**``, ``*italic*``, ``` `code` ```, ``[links](target)``, ``<https://…>``
and the escapes ``\\*``.
"""

from __future__ import annotations

import html
import re
from collections.abc import Callable
from dataclasses import dataclass, field

from .typography import whole

ALERTS = ("NOTE", "TIP", "IMPORTANT", "WARNING", "CAUTION")

_HEADING = re.compile(r"(#{1,6}) +(.+?) *#* *$")
_ITEM = re.compile(r"(?P<marker>[*-]|\d{1,3}\.)(?P<space> +)(?P<text>\S.*)$")
_FENCE = re.compile(r"(?P<ticks>`{3,})(?P<language>[\w+-]*) *$")
_IMAGE = re.compile(r"!\[(?P<alt>[^\]]*)\]\((?P<target>[^)\s]+)\) *$")
_ALERT = re.compile(r"\[!(\w+)\] *$")
_TABLE_RULE = re.compile(r"\|? *:?-+:? *(\| *:?-+:? *)*\|? *$")
_BARE_URL = re.compile(r"https?://")
_RAW_HTML = re.compile(r"<[/!a-zA-Z]")
_AUTOLINK = re.compile(r"<(https?://[^>\s]+)>")
_ENTITY = re.compile(r"&(#\d+|#x[0-9a-fA-F]+|[a-zA-Z]\w*);")
# Where the code may be cut at the end of a line: a long word (a path, a key) after the signs that
# join its parts; an option after the hyphens inside it, never from the ones that begin it.
_LONG_WORD = re.compile(r"\S{23,}")
_JOINT = re.compile(r"(?<=[/_.:|=])(?=\w)")
_OPTION = re.compile(r"(?<![\w;-])--?\w+")
_WHOLE = r'<span class="whole">\g<0></span>'
_ESCAPABLE = set("\\`*_{}[]()#+-.!|<>~&\"'")


class MarkdownError(ValueError):
    """A construct that the converter does not know, with the place where it stands."""


@dataclass(frozen=True)
class Heading:
    level: int
    html: str
    text: str
    anchor: str


@dataclass
class Section:
    """The text of a document from one heading to the next: what the search looks into."""

    anchor: str
    title: str
    text: str


@dataclass
class Document:
    html: str
    headings: list[Heading] = field(default_factory=list)
    sections: list[Section] = field(default_factory=list)

    @property
    def title(self) -> str:
        return self.headings[0].text if self.headings else ""


def slug(text: str) -> str:
    """The anchor that GitHub gives a heading: lower case, no punctuation, hyphens for spaces."""
    return re.sub(r"[^\w\- ]", "", text.lower()).replace(" ", "-")


def plain(markup: str) -> str:
    """The text of a piece of HTML, on one line."""
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", markup))).strip()


#: What a link becomes: from the target written in the document to the ``href`` and its other
#: attributes (``' class="out"'``…).
Linker = Callable[[str], tuple[str, str]]
#: What a picture becomes: from its alternative text and its target to the HTML of a figure.
Pictures = Callable[[str, str], str]
#: The typography of a language: from a text to the same with its spaces and apostrophes.
Typography = Callable[[str], str]


def _no_pictures(alt: str, target: str) -> str:
    raise MarkdownError(f"no picture is expected here: {target}")


def _same(text: str) -> str:
    return text


class Converter:
    """Converts one document. ``source`` names it in the errors."""

    def __init__(
        self,
        source: str,
        *,
        link: Linker,
        picture: Pictures = _no_pictures,
        typography: Typography = _same,
        alerts: dict[str, str] | None = None,
        shift: int = 0,
        drop_title: bool = False,
        table_label: str = "",
    ) -> None:
        self.source = source
        self.link = link
        self.picture = picture
        self.typography = typography
        self.alerts = alerts or {}
        self.shift = shift
        self.drop_title = drop_title
        self.table_label = table_label
        self.line = 0
        self.headings: list[Heading] = []
        self.sections: list[Section] = []
        self._anchors: dict[str, int] = {}

    # ------------------------------------------------------------------ the document
    def convert(self, text: str) -> Document:
        lines = text.replace("\r\n", "\n").split("\n")
        for number, line in enumerate(lines, 1):
            if "\t" in line:
                self.line = number
                self.fail("a tab; write spaces")
        out = self.blocks(lines, 1)
        return Document(out, self.headings, self.sections)

    def fail(self, what: str) -> None:
        raise MarkdownError(f"{self.source}:{self.line}: {what}")

    # ------------------------------------------------------------------ the blocks
    def blocks(self, lines: list[str], first: int, *, tight: bool = False) -> str:
        out: list[str] = []
        index = 0
        while index < len(lines):
            line = lines[index]
            self.line = first + index
            if not line.strip():
                index += 1
                continue
            if line.startswith("    "):
                self.fail("an indented code block; write it between ``` lines")
            if line.startswith(" "):
                self.fail("a line that starts with spaces outside a list")
            if _FENCE.match(line):
                index = self.fence(lines, index, first, out)
            elif line.startswith("#"):
                self.heading(line, out)
                index += 1
            elif line.startswith(">"):
                index = self.quote(lines, index, first, out)
            elif _ITEM.match(line):
                index = self.items(lines, index, first, out)
            elif line.startswith("|"):
                index = self.table(lines, index, first, out)
            elif _IMAGE.match(line):
                match = _IMAGE.match(line)
                assert match
                out.append(self.picture(self.typography(match["alt"]), match["target"]))
                index += 1
            elif re.match(r"([-*_] *){3,}$", line):
                out.append("<hr>")
                index += 1
            else:
                index = self.paragraph(lines, index, out, tight=tight)
        return "\n".join(out)

    def paragraph(self, lines: list[str], index: int, out: list[str], *, tight: bool) -> int:
        start = index
        while index < len(lines) and lines[index].strip():
            line = lines[index]
            if index > start:
                if re.match(r"(=+|-+) *$", line):
                    self.line += index - start
                    self.fail("a heading underlined with = or -; write it with #")
                item = _ITEM.match(line)
                if item and item["marker"] in ("*", "-", "1."):
                    break  # as on GitHub, a list may follow the line that announces it
                if line.startswith(("#", ">", "|")) or _FENCE.match(line) or item:
                    # GitHub lets some of these interrupt a paragraph and not the others.
                    self.line += index - start
                    self.fail("a blank line is missing before this line")
                if line.startswith(" "):
                    self.line += index - start
                    self.fail("a line of a paragraph that starts with spaces")
            index += 1
        text = "\n".join(lines[start:index])
        self.note(text)
        body = self.inline(text)
        out.append(body if tight else f"<p>{body}</p>")
        return index

    def heading(self, line: str, out: list[str]) -> None:
        match = _HEADING.match(line)
        if not match:
            self.fail("a # that is not a heading")
        assert match
        level = len(match[1])
        if level > 4:
            self.fail("a heading of level 5 or 6")
        body = self.inline(match[2])
        text = plain(body)
        # The anchor is the one of GitHub, made from the text as it is written.
        base = slug(plain(self.inline(match[2], typography=False)))
        count = self._anchors.get(base, 0)
        self._anchors[base] = count + 1
        anchor = f"{base}-{count}" if count else base
        if level == 1 and self.headings:
            self.fail("a second title")
        if self.headings and level > self.headings[-1].level + 1:
            self.fail(f"a heading of level {level} under one of level {self.headings[-1].level}")
        self.headings.append(Heading(level, body, text, anchor))
        self.sections.append(Section("" if level == 1 else anchor, text, ""))
        if level == 1 and self.drop_title:
            return
        tag = f"h{min(6, level + self.shift)}"
        out.append(f'<{tag} id="{html.escape(anchor)}">{body}</{tag}>')

    def fence(self, lines: list[str], index: int, first: int, out: list[str]) -> int:
        match = _FENCE.match(lines[index])
        assert match
        end = index + 1
        while end < len(lines) and lines[end].rstrip() != match["ticks"]:
            end += 1
        if end == len(lines):
            self.fail("a ``` that is never closed")
        code = "\n".join(lines[index + 1 : end])
        self.note(code, code=True)
        language = match["language"]
        kind = f' data-language="{language}"' if language else ""
        out.append(f'<pre tabindex="0"{kind}><code>{html.escape(code, quote=False)}</code></pre>')
        return end + 1

    def quote(self, lines: list[str], index: int, first: int, out: list[str]) -> int:
        start = index
        inner: list[str] = []
        while index < len(lines) and lines[index].startswith(">"):
            line = lines[index][1:]
            inner.append(line[1:] if line.startswith(" ") else line)
            index += 1
        if index < len(lines) and lines[index].strip():
            self.line = first + index
            self.fail("a block quote goes on without its >")
        alert = _ALERT.match(inner[0])
        if alert:
            kind = alert[1]
            if kind not in ALERTS:
                self.fail(f"an alert that GitHub does not know: {kind}")
            label = self.alerts.get(kind.lower(), kind.capitalize())
            body = self.blocks(inner[1:], first + start + 1)
            out.append(
                f'<div class="alert alert-{kind.lower()}">'
                f'<p class="alert-title">{html.escape(label)}</p>\n{body}</div>'
            )
        else:
            body = self.blocks(inner, first + start)
            out.append(f"<blockquote>\n{body}\n</blockquote>")
        return index

    def items(self, lines: list[str], index: int, first: int, out: list[str]) -> int:
        """A list: its items, each made of blocks, until a line that belongs to none."""
        head = _ITEM.match(lines[index])
        assert head
        ordered = head["marker"][-1] == "."
        number = int(head["marker"][:-1]) if ordered else 0
        expected = number
        items: list[tuple[int, list[str]]] = []
        loose = False
        while index < len(lines):
            match = _ITEM.match(lines[index])
            if not match or (match["marker"][-1] == ".") != ordered:
                break
            if ordered:
                if int(match["marker"][:-1]) != expected:
                    self.line = first + index
                    self.fail(f"the item of the list should be number {expected}")
                expected += 1
            if len(match["space"]) > 4:
                self.line = first + index
                self.fail("too many spaces after the mark of the item")
            width = len(match["marker"]) + len(match["space"])
            begin = index
            body = [match["text"]]
            index += 1
            while index < len(lines):
                line = lines[index]
                if not line.strip():
                    after = next((x for x in lines[index:] if x.strip()), "")
                    if not after.startswith(" " * width):
                        break
                    body.append("")
                elif line.startswith(" " * width):
                    body.append(line[width:])
                elif _ITEM.match(line):
                    break
                else:
                    self.line = first + index
                    self.fail("a line of the list that is not indented under its item")
                index += 1
            items.append((first + begin, body))
            following = index
            while following < len(lines) and not lines[following].strip():
                following += 1
            again = following < len(lines) and _ITEM.match(lines[following])
            if again and (again["marker"][-1] == ".") == ordered:
                loose = loose or following > index
                index = following
            else:
                index = following
                break
        # A list is loose when a blank line separates two items, or two blocks of an item.
        for _, body in items:
            if any(not line for line in body) and not self._only_nested(body):
                loose = True
        cells = []
        for begin, body in items:
            cells.append(f"<li>{self.blocks(body, begin, tight=not loose)}</li>")
        tag = "ol" if ordered else "ul"
        start = f' start="{number}"' if ordered and number != 1 else ""
        out.append(f"<{tag}{start}>\n" + "\n".join(cells) + f"\n</{tag}>")
        return index

    @staticmethod
    def _only_nested(body: list[str]) -> bool:
        """Whether the blank lines of an item are all inside a list or a block of code of it."""
        inside = False
        fenced = False
        for place, line in enumerate(body):
            if _FENCE.match(line):
                fenced = not fenced
                inside = True
            elif fenced:
                continue
            elif _ITEM.match(line):
                inside = True
            elif not line:
                after = next(filter(None, body[place:]), "")
                if not inside or not (after.startswith(" ") or _ITEM.match(after)):
                    return False
            elif not line.startswith(" "):
                inside = False
        return True

    def table(self, lines: list[str], index: int, first: int, out: list[str]) -> int:
        rows = []
        while index < len(lines) and lines[index].startswith("|"):
            rows.append(lines[index])
            index += 1
        if index < len(lines) and lines[index].strip():
            self.line = first + index
            self.fail("a blank line is missing after the table")
        if len(rows) < 3 or not _TABLE_RULE.match(rows[1]):
            self.fail("a table without its |---| line, or without a row")
        head = self.cells(rows[0])
        rule = self.cells(rows[1])
        if len(head) != len(rule):
            self.fail("the |---| line of the table does not have the columns of its first line")
        sides = [
            ' class="right"' if x.endswith(":") and not x.startswith(":") else "" for x in rule
        ]
        start = self.line
        body = []
        for offset, row in enumerate(rows[2:], 2):
            self.line = start + offset
            cells = self.cells(row)
            if len(cells) != len(head):
                self.fail(f"{len(cells)} cells in a table of {len(head)} columns")
            self.note(" ".join(cells))
            pieces = [
                f"<td{side}>{self.inline(cell)}</td>"
                for cell, side in zip(cells, sides, strict=True)
            ]
            body.append(f"<tr>{''.join(pieces)}</tr>")
        self.line = start
        top = ""
        if any(head):
            self.note(" ".join(head))
            titles = [
                f'<th scope="col"{side}>{self.inline(cell)}</th>'
                for cell, side in zip(head, sides, strict=True)
            ]
            top = f"<thead><tr>{''.join(titles)}</tr></thead>\n"
        label = html.escape(self.table_label or "Table")
        out.append(
            f'<div class="table" role="region" tabindex="0" aria-label="{label}"><table>\n{top}'
            f"<tbody>\n{chr(10).join(body)}\n</tbody></table></div>"
        )
        return index

    def cells(self, row: str) -> list[str]:
        """The cells of a row: cut at the ``|`` that no backslash precedes."""
        inner = row.strip()
        if not inner.endswith("|"):
            self.fail("a row of a table that does not end with |")
        inner = inner[1:-1]
        parts = re.split(r"(?<!\\)\|", inner)
        for part in parts:
            if part.count("`") % 2:
                self.fail("a | inside the code of a table: write it \\|")
        return [part.strip() for part in parts]

    # ------------------------------------------------------------------ the text
    def note(self, text: str, *, code: bool = False) -> None:
        """Keeps the text of a block for the search."""
        if not self.sections:
            self.sections.append(Section("", "", ""))
        words = text if code else plain(self.inline(text, typography=False))
        section = self.sections[-1]
        section.text = f"{section.text} {words}".strip() if section.text else words

    def inline(self, text: str, *, typography: bool = True) -> str:
        polish = self.typography if typography else _same
        out: list[str] = []
        buffer: list[str] = []

        def flush() -> None:
            if buffer:
                words = html.escape(polish("".join(buffer)), quote=False)
                out.append(whole(words) if typography else words)
                buffer.clear()

        index = 0
        size = len(text)
        while index < size:
            char = text[index]
            if char == "\\" and index + 1 < size and text[index + 1] in _ESCAPABLE:
                buffer.append(text[index + 1])
                index += 2
            elif char == "`":
                if text.startswith("``", index):
                    self.fail("code between double backquotes")
                end = text.find("`", index + 1)
                if end < 0:
                    self.fail("a ` that is never closed")
                flush()
                code = text[index + 1 : end].replace("\n", " ").replace("\\|", "|")
                body = html.escape(code, quote=False)
                body = _LONG_WORD.sub(lambda word: _JOINT.sub("<wbr>", word[0]), body)
                out.append(f"<code>{_OPTION.sub(_WHOLE, body)}</code>")
                index = end + 1
            elif char == "!" and text.startswith("![", index):
                self.fail("a picture inside a line: put it alone on its line")
            elif char == "[":
                end = self.closing(text, index)
                if end < 0 or end + 1 >= size or text[end + 1] not in "([":
                    buffer.append(char)
                    index += 1
                    continue
                if text[end + 1] == "[":
                    self.fail("a link by reference: write its target in the text")
                stop = text.find(")", end)
                target = text[end + 2 : stop]
                if stop < 0 or not target or re.search(r"[\s(]", target):
                    self.fail("a link that cannot be read (a title, a space or a ( in its target?)")
                flush()
                href, more = self.link(target)
                inner = self.inline(text[index + 1 : end], typography=typography)
                out.append(f'<a href="{html.escape(href)}"{more}>{inner}</a>')
                index = stop + 1
            elif char == "*":
                width = 2 if text.startswith("**", index) else 1
                end = self.emphasis(text, index, width)
                if end < 0:
                    if width == 2 or (index + 1 < size and not text[index + 1].isspace()):
                        self.fail(f"a {'*' * width} that is never closed; write \\* for the sign")
                    buffer.append(char)
                    index += 1
                    continue
                flush()
                tag = "strong" if width == 2 else "em"
                inner = self.inline(text[index + width : end], typography=typography)
                out.append(f"<{tag}>{inner}</{tag}>")
                index = end + width
            elif char == "<":
                auto = _AUTOLINK.match(text, index)
                if auto:
                    flush()
                    href, more = self.link(auto[1])
                    out.append(f'<a href="{html.escape(href)}"{more}>{html.escape(auto[1])}</a>')
                    index = auto.end()
                    continue
                if _RAW_HTML.match(text, index):
                    self.fail("raw HTML")
                buffer.append(char)
                index += 1
            elif char == "&" and _ENTITY.match(text, index):
                self.fail("an HTML entity: write the character itself")
            elif char == "h" and _BARE_URL.match(text, index):
                self.fail("a bare address: write [a name](address) or <address>")
            elif char == "~" and text.startswith("~~", index):
                self.fail("struck text")
            elif char == "_" and re.match(r"_(?=\S)[^_\n]*\S_(?!\w)", text[index:]):
                if index and (text[index - 1].isalnum() or text[index - 1] == "_"):
                    buffer.append(char)
                    index += 1
                    continue
                self.fail("emphasis with _: write it with *")
            elif char == "\n":
                if text[:index].endswith("  "):
                    self.fail("two spaces at the end of a line (a line break)")
                buffer.append(" ")
                index += 1
            else:
                buffer.append(char)
                index += 1
        flush()
        return "".join(out)

    def closing(self, text: str, index: int) -> int:
        """The ``]`` that closes the ``[`` at ``index``, code skipped; -1 without one."""
        depth = 0
        while index < len(text):
            char = text[index]
            if char == "\\":
                index += 1
            elif char == "`":
                end = text.find("`", index + 1)
                if end < 0:
                    return -1
                index = end
            elif char == "[":
                depth += 1
            elif char == "]":
                depth -= 1
                if not depth:
                    return index
            index += 1
        return -1

    @staticmethod
    def emphasis(text: str, index: int, width: int) -> int:
        """Where the emphasis that starts at ``index`` ends; -1 when it is not one."""
        mark = "*" * width
        after = index + width
        if after >= len(text) or text[after].isspace():
            return -1
        while after < len(text):
            char = text[after]
            if char == "\\":
                after += 2
                continue
            if char == "`":
                end = text.find("`", after + 1)
                if end < 0:
                    return -1
                after = end + 1
                continue
            if char == "*" and not text[after - 1].isspace():
                run = len(text[after:]) - len(text[after:].lstrip("*"))
                if width == 1 and run == 2:  # the start or the end of a bold inside the italic
                    after += 2
                    continue
                if run >= width and text.startswith(mark, after):
                    # Three stars close the italic opened in a bold, then the bold.
                    return after + (run - 1 if width == 1 else int(run == 3))
            elif char == "*" and width == 1 and text.startswith("**", after):
                after += 2
                continue
            after += 1
        return -1
