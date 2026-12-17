"""A corpus of ASS and SSA files, and what the plain reading of it has always given.

Release 1.5.0 teaches ``parse_ass`` to keep the colors and the places of a file when the track asks
for it (``keep_styles``). A track that does not ask must be read exactly as before: the corpus is
read both ways, and the plain reading is pinned by a digest of what the reader gave before the
colors and the places existed (made with that reader, on this very corpus), so a change of the
plain reading cannot pass for a refactoring. ``CORPUS`` is also what the other tests of the styles
read.
"""

from __future__ import annotations

import hashlib

import pytest

from bdstyler.subtitle_ass import parse_ass
from bdstyler.subtitles import ParsedSubtitles

from .test_subtitle_ass import EVENTS, HEADER, SSA_STYLES, STYLES, ass, dialogue

#: Every kind of text the readers meet: tags of every sort, the escapes, drawings, comments,
#: a missing style, a different order of the fields, an SSA file, odd bytes around the file.
_LINES = [
    "plain",
    "{\\i1}slanted{\\i0} then plain",
    "{\\b1\\u1}heavy",
    "{\\an8}at the top",
    "{\\an7}left top{\\an3}ignored: the first wins",
    "{\\c&H0000FF&}red{\\c&H00FF00&} green{\\c} back",
    "{\\1c&HFF0000&\\3c&H00FF00&}blue with an outline color",
    "{\\pos(100,50)}placed",
    "{\\an9\\pos(380,20)}top right",
    "{\\move(0,0,100,100)}moving",
    "{\\fad(100,200)}fading",
    "{\\k20}ka{\\k30}ra{\\k40}o{\\k50}ke",
    "{\\t(0,500,\\c&HFF&\\i1)}animated",
    "first\\Nsecond\\nthird\\hfourth",
    "{\\p1}m 0 0 l 100 0 100 100{\\p0}after the drawing",
    "{\\p1}m 0 0 l 1 1",
    "a{\\i1}b{\\b1}c{\\u1}d{\\r}e",
    "{\\rSlanted}reset to a style",
    "{\\rNoSuchStyle}reset to nothing",
    "{\\fnArial\\fs30\\bord3\\shad2}fonts and sizes",
    "{unclosed",
    "text with, commas, in it",
    "{\\an5}middle",
    "{\\a6}ssa top",
    "{}{}empty blocks",
    "{\\b700}bold by weight{\\b300} light",
    "{\\c&H12345678&}a long color",
    "{\\c&HGG&}not a color",
    "   spaces around   ",
]
_STYLE_NAMES = ["Default", "Top", "Slanted", "Heavy", "Missing", "*Default", "default"]


def _documents() -> list[tuple[str, str]]:
    """The corpus: (name, text)."""
    documents: list[tuple[str, str]] = []
    for number, text in enumerate(_LINES):
        style_name = _STYLE_NAMES[number % len(_STYLE_NAMES)]
        start = f"0:00:{number:02d}.00"
        end = f"0:00:{number:02d}.90"
        documents.append((f"line-{number}", ass(dialogue(text, start, end, style_name))))
    every_line = [
        dialogue(text, f"0:01:{number:02d}.00", f"0:01:{number:02d}.50", "Default")
        for number, text in enumerate(_LINES)
    ]
    documents.append(("all-lines", ass(*every_line)))
    documents.append(("crlf", ass(*every_line).replace("\n", "\r\n")))
    documents.append(("bom", "\ufeff" + ass(*every_line)))
    documents.append(("no-script-info", STYLES + "\n\n" + EVENTS + "\n".join(every_line) + "\n"))
    documents.append(("no-styles", EVENTS + "\n".join(every_line) + "\n"))
    documents.append(
        (
            "garbage-around",
            HEADER
            + EVENTS
            + "Comment: 0,0:00:01.00,0:00:02.00,Default,,0,0,0,,note\n"
            + "Dialogue: too,few\n"
            + "Dialogue: 0,0:00:05.00,0:00:04.00,Default,,0,0,0,,reversed\n"
            + dialogue("kept", "0:00:06.00", "0:00:07.00")
            + "\n[Fonts]\nfontname: x_0.ttf\n!!!!\n[Graphics]\n",
        )
    )
    documents.append(
        (
            "other-order",
            "[V4+ Styles]\nFormat: Alignment, Italic, Name\nStyle: 8,-1,Odd\n\n"
            "[Events]\nFormat: End, Start, Style, Text\n"
            "Dialogue: 0:00:03.00,0:00:01.00,Odd,hello\n",
        )
    )
    ssa_lines = [
        f"Dialogue: Marked=0,0:00:{number:02d}.00,0:00:{number:02d}.80,{name},,0,0,0,,{text}"
        for number, (name, text) in enumerate(
            [
                ("Default", "plain"),
                ("TopLeft", "top left"),
                ("MidCenter", "middle"),
                ("BottomRight", "bottom right"),
                ("Default", "{\\a5}ssa tag"),
                ("Default", "{\\c&H00FF&}colour"),
                ("Default", "{\\pos(10,10)}pos"),
            ]
        )
    ]
    documents.append(("ssa", SSA_STYLES + "\n".join(ssa_lines) + "\n"))
    return documents


CORPUS = _documents()


def canonical(parsed: ParsedSubtitles) -> str:
    """What the plain reading has always given of a file, written out: the times, the alignment,
    and each piece of each line with its font styles; no color and no place, which did not exist.
    """
    rows = [str(parsed.skipped)]
    for cue in parsed.cues:
        pieces = [
            [(span.text, span.italic, span.bold, span.underline) for span in line]
            for line in cue.lines
        ]
        rows.append(f"{cue.start!r} {cue.end!r} {cue.alignment} {pieces!r}")
    return "\n".join(rows)


def characters(parsed: ParsedSubtitles) -> list[tuple[float, float, int, list[list[tuple]]]]:
    """The same, a letter at a time: pieces of one font style that a color splits are the same
    text, so this is what a track that keeps its colors must still say as a track that does not.
    """
    return [
        (
            cue.start,
            cue.end,
            cue.alignment,
            [
                [
                    (char, span.italic, span.bold, span.underline)
                    for span in line
                    for char in span.text
                ]
                for line in cue.lines
            ],
        )
        for cue in parsed.cues
    ]


def digest(reading: list[tuple[str, ParsedSubtitles]]) -> str:
    text = "\n=====\n".join(f"{name}\n{canonical(parsed)}" for name, parsed in reading)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


#: The digest of the plain reading of CORPUS, computed before ``keep_styles`` existed.
PLAIN_DIGEST = "249249f26cdfb34d572f18160a580386ecea55c7b2e044f38d84593c7fae18a7"


class TestThePlainReading:
    def test_the_corpus_is_as_big_as_it_should_be(self) -> None:
        assert len(CORPUS) >= 35

    def test_the_corpus_reads_to_cues_and_to_skipped_lines(self) -> None:
        cues = sum(len(parse_ass(text).cues) for _, text in CORPUS)
        skipped = sum(parse_ass(text).skipped for _, text in CORPUS)
        assert cues > 100 and skipped > 0

    def test_a_track_that_keeps_nothing_is_read_as_it_always_was(self) -> None:
        reading = [(name, parse_ass(text)) for name, text in CORPUS]
        assert digest(reading) == PLAIN_DIGEST

    def test_the_keyword_says_the_same_as_not_saying_it(self) -> None:
        for name, text in CORPUS:
            assert parse_ass(text, keep_styles=False) == parse_ass(text), name

    @pytest.mark.parametrize("name", [name for name, _ in CORPUS])
    def test_keeping_the_styles_changes_no_text_no_time_no_font_style(self, name: str) -> None:
        text = dict(CORPUS)[name]
        plain, kept = parse_ass(text), parse_ass(text, keep_styles=True)
        assert characters(kept) == characters(plain)
        assert kept.skipped == plain.skipped
