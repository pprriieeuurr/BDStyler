"""The converter of the web site (``website/bdsite/markdown.py``): what it makes of each construct
that the documents use, and the ones that it refuses, with the line, rather than publish a page
where a table or a link has turned into text.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "website"))

from bdsite.markdown import Converter, MarkdownError, plain
from bdsite.typography import polish


def converter(**settings: object) -> Converter:
    def link(target: str) -> tuple[str, str]:
        return target, ' rel="noopener"' if target.startswith("https:") else ""

    def picture(alt: str, target: str) -> str:
        return f"<figure>{target}|{alt}</figure>"

    return Converter("a.md", link=link, picture=picture, **settings)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("One\nline.\n\nTwo.", "<p>One line.</p>\n<p>Two.</p>"),
        ("# A title\n\n## A part", '<h1 id="a-title">A title</h1>\n<h2 id="a-part">A part</h2>'),
        # The anchors are those of GitHub: the punctuation goes, a hyphen for each space, a
        # number after the second heading of the same name.
        ("## 2. Give it — a name!", '<h2 id="2-give-it--a-name">2. Give it — a name!</h2>'),
        ("## Été\n\n## Été", '<h2 id="été">Été</h2>\n<h2 id="été-1">Été</h2>'),
        ("**bold** and *it*", "<p><strong>bold</strong> and <em>it</em></p>"),
        ("*a **b** c*", "<p><em>a <strong>b</strong> c</em></p>"),
        ("***x***", "<p><strong><em>x</em></strong></p>"),
        ("2 * 3 and 4 * 5", "<p>2 * 3 and 4 * 5</p>"),
        ("a `b < c` & d", "<p>a <code>b &lt; c</code> &amp; d</p>"),
        # An option may be cut after a hyphen inside it, never from the ones that begin it.
        (
            "`a-b --set-size N -y`",
            '<p><code>a-b <span class="whole">--set</span>-size N '
            '<span class="whole">-y</span></code></p>',
        ),
        ("`a/b_c.d`", "<p><code>a/b_c.d</code></p>"),
        (
            "`one/long_path/of:many.parts`",
            "<p><code>one/<wbr>long_<wbr>path/<wbr>of:<wbr>many.<wbr>parts</code></p>",
        ),
        (r"\*not bold\* \[x\]", "<p>*not bold* [x]</p>"),
        ("[a **b**](c.md#d)", '<p><a href="c.md#d">a <strong>b</strong></a></p>'),
        ("[x](https://e.org/)", '<p><a href="https://e.org/" rel="noopener">x</a></p>'),
        (
            "<https://e.org/>",
            '<p><a href="https://e.org/" rel="noopener">https://e.org/</a></p>',
        ),
        ("[not a link]", "<p>[not a link]</p>"),
        ("![A cat](cat.png)", "<figure>cat.png|A cat</figure>"),
        ("---", "<hr>"),
        ("* a\n* b", "<ul>\n<li>a</li>\n<li>b</li>\n</ul>"),
        ("* a\n\n* b", "<ul>\n<li><p>a</p></li>\n<li><p>b</p></li>\n</ul>"),
        ("3. a\n4. b", '<ol start="3">\n<li>a</li>\n<li>b</li>\n</ol>'),
        ("Say:\n* a\n  b", "<p>Say:</p>\n<ul>\n<li>a b</li>\n</ul>"),
        (
            "1. a\n   * b\n2. c",
            "<ol>\n<li>a\n<ul>\n<li>b</li>\n</ul></li>\n<li>c</li>\n</ol>",
        ),
        # What follows a nested list is a paragraph of the item; another item of it is not.
        (
            "* a\n  * b\n  * c\n\n  after",
            "<ul>\n<li><p>a</p>\n<ul>\n<li>b</li>\n<li>c</li>\n</ul>\n<p>after</p></li>\n</ul>",
        ),
        (
            "* a\n  * b\n\n  * c",
            "<ul>\n<li>a\n<ul>\n<li><p>b</p></li>\n<li><p>c</p></li>\n</ul></li>\n</ul>",
        ),
        (
            "a Blu-ray-Recorder, a **BD-R** & `BD-RE`, my-BD-R",
            '<p>a <span class="whole">Blu-ray</span>-Recorder, a <strong><span class="whole">BD-R'
            "</span></strong> &amp; <code>BD-RE</code>, my-BD-R</p>",
        ),
        ("> a\n> b", "<blockquote>\n<p>a b</p>\n</blockquote>"),
        (
            "```text\na <b>\n\nc\n```",
            '<pre tabindex="0" data-language="text"><code>a &lt;b&gt;\n\nc</code></pre>',
        ),
    ],
)  # fmt: skip
def test_a_construct_becomes_the_html_that_is_expected(text: str, expected: str) -> None:
    assert converter().convert(text).html == expected


def test_a_table_keeps_its_columns_and_can_be_scrolled() -> None:
    table = "| Key | Does |\n|---|---:|\n| **F5** | `a \\| b` |\n| x | |"
    html = converter(table_label="Tabelle").convert(table).html
    assert html.startswith('<div class="table" role="group" tabindex="0" aria-label="Tabelle">')
    assert '<th scope="col">Key</th><th scope="col" class="right">Does</th>' in html
    assert '<td><strong>F5</strong></td><td class="right"><code>a | b</code></td>' in html
    assert '<td>x</td><td class="right"></td>' in html


def test_an_alert_takes_its_word_in_the_language_of_the_page() -> None:
    html = converter(alerts={"tip": "Astuce"}).convert("> [!TIP]\n> Try it.").html
    assert html == (
        '<div class="alert alert-tip"><p class="alert-title">Astuce</p>\n<p>Try it.</p></div>'
    )


@pytest.mark.parametrize(
    ("text", "line", "what"),
    [
        ("a\n\n<br>", 3, "raw HTML"),
        ("a &nbsp; b", 1, "an HTML entity"),
        ("see https://e.org", 1, "a bare address"),
        ("[a][b]", 1, "a link by reference"),
        ('[a](b "c")', 1, "a link that cannot be read"),
        ("[a](https://e.org/b_(c))", 1, "a link that cannot be read"),
        ("**a", 1, "never closed"),
        ("a *b", 1, "a * that is never closed"),
        ("*“*a*: *b* c”*", 1, "a * that is never closed"),
        ("`a", 1, "never closed"),
        ("```\na", 1, "never closed"),
        ("a _b_ c", 1, "emphasis with _"),
        ("~~a~~", 1, "struck text"),
        ("a  \nb", 1, "a line break"),
        ("a ![b](c.png)", 1, "a picture inside a line"),
        ("a\n---", 2, "underlined"),
        ("a\n| b | c |", 2, "a blank line is missing"),
        ("| a | b |\n|---|---|\n| c |", 3, "1 cells in a table of 2 columns"),
        ("| a | b |\n|---|\n| c | d |", 1, "does not have the columns"),
        ("| a |\n|---|\n| b |\nc", 4, "a blank line is missing after the table"),
        ("1. a\n3. b", 2, "should be number 2"),
        ("* a\nb", 2, "not indented"),
        ("    a", 1, "an indented code block"),
        ("a\tb", 1, "a tab"),
        ("# a\n\n### b", 3, "a heading of level 3 under one of level 1"),
        ("# a\n\n# b", 3, "a second title"),
        ("> [!HINT]\n> a", 1, "an alert that GitHub does not know"),
        ("> a\nb", 2, "goes on without its >"),
    ],
)
def test_what_is_not_known_is_refused_with_its_line(text: str, line: int, what: str) -> None:
    with pytest.raises(MarkdownError) as error:
        converter().convert(text)
    assert str(error.value).startswith(f"a.md:{line}: ")
    assert what in str(error.value)


def test_the_search_gets_the_text_of_each_heading() -> None:
    text = "# T\n\nIntro.\n\n## A\n\nOne **two**.\n\n* three\n\n| a | b |\n|---|---|\n| c | d |"
    sections = converter().convert(text).sections
    assert [(x.anchor, x.title, x.text) for x in sections] == [
        ("", "T", "Intro."),
        ("a", "A", "One two. three c d a b"),
    ]


def test_the_typography_of_a_language_leaves_the_code_alone() -> None:
    html = converter(typography=polish("fr")).convert("L'image : `l'a : b` « x »").html
    assert html == "<p>L’image\u00a0: <code>l'a : b</code> «\u00a0x\u00a0»</p>"
    assert plain(html) == "L’image\u00a0: l'a : b «\u00a0x\u00a0»".replace("\u00a0", " ")


def test_what_is_read_together_stays_on_one_line() -> None:
    assert polish("en")("5 GB, ✓ ↻ ⚠ ✗, an LG BD350 › x") == (
        "5\u00a0GB, ✓\u00a0↻\u00a0⚠\u00a0✗, an LG\u00a0BD350\u00a0› x"
    )
    html = converter(typography=polish("en")).convert("Is **? not analyzed** or ✓ and so on.").html
    assert html == "<p>Is <strong>?\u00a0not analyzed</strong> or ✓ and so on.</p>"
