"""The readers of ASS and WebVTT never raise on what they are given, whatever it is, and what they
do with a long odd text takes time in proportion to its length.

The files come from anywhere: a reader that raised on one of them would end a compilation with a
traceback. The only exception allowed is :class:`SubtitleError`, which says that a file has no
subtitle (``read_*``); the functions of a text (``parse_*``) raise nothing.
"""

from __future__ import annotations

import contextlib
import random
import time
from pathlib import Path

import pytest

from bdstyler.subtitle_ass import parse_ass, read_ass
from bdstyler.subtitle_vtt import parse_vtt, read_vtt
from bdstyler.subtitles import Cue, ParsedSubtitles, SubtitleError, decode_text

ASS_PIECES = [
    "[Script Info]", "[V4+ Styles]", "[V4 Styles]", "[V4++ Styles]", "[Events]", "[Fonts]",
    "[Graphics]", "[", "]", "[]", "[Events", "ScriptType: v4.00+", "WrapStyle: 2",
    "PlayResX: 0", "PlayResY: -5", "PlayResX: abc", "PlayResY: 99999999999999999999",
    "PlayResX: 1e999", "PlayResY: nan",
    "Format: Name, Alignment, Italic", "Format: Start, End, Text", "Format: ,,,", "Format:",
    "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    "Style: Default,8,-1", "Style:", "Style: ,,", "Style: *Star,99,x",
    "Dialogue: 0,0:00:01.00,0:00:03.00,Default,,0,0,0,,Hello",
    "Dialogue: 0,0:00:03.00,0:00:01.00,Default,,0,0,0,,reversed",
    "Dialogue: 0,9999999:99:99.9999,0:00:01.00,Nowhere,,0,0,0,,x", "Dialogue:",
    "Dialogue: ,,,",
    "Dialogue: 0,0:00:01.00,0:00:02.00,Default,,0,0,0,,{\\an8\\i1}Up{\\r}",
    "Comment: 0,0:00:01.00,0:00:03.00,Default,,0,0,0,,note", ";", "!:", "\\", "\\\\", "{",
    "}", "{}", "{\\", "{\\i", "{\\i1}", "{\\b700}", "{\\an", "{\\an8}", "{\\a6}", "{\\r}",
    "{\\rDefault}",
    "{\\p1}", "{\\p0}", "{\\pos(", "{\\pos(nan,inf)}", "{\\pos(1e999,-1e999)}",
    "{\\move(1,2,3,4)}", "{\\t(", "{\\t(0,1,\\i1)}", "{\\fad(1,2)}", "{\\clip(m 0 0 l 1 1)}",
    "{\\1c&HFFFFFF&}",
    "{\\c&HGG&}", "{\\k20}", "\\N", "\\n", "\\h", "(", ")", "((", "))", ",", ",,", ":", ".",
    "0:00:01.00",
    "99999999999999999999", "-1", "0", "&H00FF00&", "é", "日本語", "\x00", "\x1f", "\ufeff",
    "\u2028", "\u200b", " ", "  ", "\t", "\n", "\n", "\n", "\r", "\r\n",
]  # fmt: skip
VTT_PIECES = [
    "WEBVTT", "WEBVTT - a title", "NOTE", "NOTE x", "STYLE", "REGION", "::cue {", "}", "-->",
    "00:01.000 --> 00:03.000", "00:03.000 --> 00:01.000", "00:01.000 -->", "--> 00:03.000",
    "1:00:00.000 --> 999999:59:59.999", "99999999999999999999:00.000 --> 00:01.000",
    "00:01.000 --> 00:03.000 line:90% position:10%,line-left align:start size:nan%",
    "00:00:01,000 --> 00:00:02,000", "<", ">", "<>", "</>", "<b>", "</b>", "<i>", "<u>", "<c.x>",
    "<v Fred>", "<lang en>", "<ruby>", "<rt>", "<00:02.000>", "<br>", "<b", "b>", "<<", ">>",
    "<b<i>", "&amp;", "&lt;", "&gt;", "&nbsp;", "&", "&amp", "&#", ";", "intro", "1", "é", "日本語",
    "\x00", "\ufeff", "\u2028", " ", "  ", "\t", "\n", "\n", "\n", "\n\n", "\r", "\r\n",
]  # fmt: skip


def document(pieces: list[str], seed: int) -> str:
    rng = random.Random(seed)
    return "".join(rng.choice(pieces) for _ in range(rng.randrange(1, 220)))


def check(parsed: ParsedSubtitles) -> None:
    """What every result is, whatever the text it was read from."""
    assert isinstance(parsed, ParsedSubtitles) and parsed.skipped >= 0
    starts = [cue.start for cue in parsed.cues]
    assert starts == sorted(starts)
    for cue in parsed.cues:
        assert isinstance(cue, Cue)
        assert 0 <= cue.start < cue.end
        assert 1 <= cue.alignment <= 9
        assert cue.lines and all(line and all(span.text for span in line) for line in cue.lines)
        assert cue.text.strip()


class TestNothingRaisesOnWhatIsGiven:
    @pytest.mark.parametrize("seed", range(250))
    def test_ass_pieces_in_any_order(self, seed: int) -> None:
        check(parse_ass(document(ASS_PIECES, seed)))

    @pytest.mark.parametrize("seed", range(250))
    def test_webvtt_pieces_in_any_order(self, seed: int) -> None:
        check(parse_vtt(document(VTT_PIECES, seed)))

    @pytest.mark.parametrize("seed", range(60))
    def test_ass_pieces_after_a_good_header(self, seed: int) -> None:
        head = "[V4+ Styles]\nFormat: Name, Alignment, Italic\nStyle: Default,2,0\n\n[Events]\n"
        head += "Format: Start, End, Style, Text\n"
        check(parse_ass(head + document(ASS_PIECES, 1000 + seed)))

    @pytest.mark.parametrize("seed", range(60))
    def test_bytes_that_are_no_text_at_all(self, seed: int, tmp_path: Path) -> None:
        data = random.Random(seed).randbytes(random.Random(seed + 1).randrange(0, 4000))
        check(parse_ass(decode_text(data)))
        check(parse_vtt(decode_text(data)))
        for reader, name in ((read_ass, "x.ass"), (read_vtt, "x.vtt")):
            path = tmp_path / name
            path.write_bytes(data)
            with contextlib.suppress(SubtitleError):  # the one error that is allowed
                check(reader(path))

    @pytest.mark.parametrize("seed", range(40))
    def test_good_files_that_are_cut_anywhere(self, seed: int) -> None:
        ass = (
            "[V4+ Styles]\nFormat: Name, Alignment\nStyle: Default,2\n\n[Events]\n"
            "Format: Start, End, Style, Text\n"
            "Dialogue: 0:00:01.00,0:00:03.00,Default,{\\an8\\i1}Up\\N{\\t(0,1,\\b1)}down\n"
        )
        vtt = "WEBVTT\n\nNOTE x\n\nid\n00:01.000 --> 00:03.000 line:0\n<b>Up</b>\n<v F>down &amp;\n"
        stuck = (
            "WEBVTT\n1\n00:01.000 --> 00:03.000\nUp\n2\n00:03.000 --> 00:04.000 line:0\ndown\nmore"
        )
        cut = random.Random(seed).randrange(len(ass))
        check(parse_ass(ass[:cut]))
        check(parse_vtt(vtt[: random.Random(seed).randrange(len(vtt))]))
        check(parse_vtt(stuck[: random.Random(seed).randrange(len(stuck))]))  # no empty line

    def test_a_script_with_odd_sizes_and_positions_is_read_all_the_same(self) -> None:
        text = (
            "[Script Info]\nPlayResX: 0\nPlayResY: -3\n\n[Script Info]\nPlayResX: abc\n"
            "PlayResY: 99999999999999999999999\nPlayResX: 1e999\n\n[Events]\n"
            "Format: Start, End, Style, Text\n"
            "Dialogue: 0:00:01.00,0:00:02.00,Default,"
            "{\\pos(nan,inf)}{\\pos(,)}{\\pos(1e999,-1e999)}{\\move(a,b,c,d)}text\n"
        )
        parsed = parse_ass(text)
        assert [cue.text for cue in parsed.cues] == ["text"] and parsed.skipped == 0


def seconds_of(function, *args) -> float:  # type: ignore[no-untyped-def]
    start = time.perf_counter()
    function(*args)
    return time.perf_counter() - start


#: A text of this length takes milliseconds when the time grows with the length; a reader whose time
#: grew with its square (a regular expression that tries again at each length of a word, a string
#: that is copied at each piece) would take a minute. The bound is far above any machine's speed.
LENGTH = 200_000
LIMIT_S = 10.0


def ass_event(text: str) -> str:
    return (
        "[Events]\nFormat: Start, End, Style, Text\n"
        f"Dialogue: 0:00:01.00,0:00:02.00,Default,{text}\n"
    )


class TestTheTimeIsInProportionToTheLength:
    @pytest.mark.parametrize(
        "text",
        [
            "{" * LENGTH,  # no brace closes any of them
            "}" * LENGTH,
            "{}" * (LENGTH // 2),
            "{\\" * (LENGTH // 2),
            "{\\t(" * (LENGTH // 4),
            "{\\t(" + "(" * LENGTH + "}",
            "{\\t(" + ")" * LENGTH + "}",
            "{\\pos(" + "(" * LENGTH,
            "{\\i1}a" * (LENGTH // 6),  # a style that changes at each piece
            "{}a" * (LENGTH // 3),  # pieces of one style, many of them
            "a{\\fs20}" * (LENGTH // 8),
            "\\N" * (LENGTH // 2),
            "\\h\\n" * (LENGTH // 4),
            "{\\p1}" + "m 0 0 l 1 1 " * (LENGTH // 12),
            "{\\r" + "x" * LENGTH + "}a",
            "{\\" + "i" * LENGTH + "}a",
            "{\\i" + "1" * LENGTH + "}a",
            "{\\" + "1" * LENGTH + "}a",
            "{" + "\\" * LENGTH + "}a",
            "a" * LENGTH,
            " " * LENGTH + "a",
        ],
        ids=lambda text: f"{text[:12]!r}-{len(text)}",
    )
    def test_ass_text(self, text: str) -> None:
        assert seconds_of(parse_ass, ass_event(text)) < LIMIT_S

    @pytest.mark.parametrize(
        "line",
        [
            "Dialogue: " + "," * LENGTH,
            "Dialogue: " + "9" * LENGTH + ":00:00.00,0:00:02.00,x,y",
            "Dialogue: 0:00:01." + "9" * LENGTH + ",0:00:02.00,x,y",
            "Dialogue: " + " " * LENGTH,
            "Format: " + ",".join("x" * 3 for _ in range(LENGTH // 4)),
            "Style: " + ",".join("x" * 3 for _ in range(LENGTH // 4)),
            "[" * LENGTH,
            "[" + "x" * LENGTH,
            "[Events" + " " * LENGTH,
        ],
        ids=lambda line: f"{line[:14]!r}-{len(line)}",
    )
    def test_ass_lines(self, line: str) -> None:
        text = (
            f"[V4+ Styles]\n{line}\n[Events]\n{line}\n{line}\nDialogue: 0:00:01.00,0:00:02.00,x,y\n"
        )
        assert seconds_of(parse_ass, text) < LIMIT_S

    def test_a_file_of_fifty_thousand_dialogues(self) -> None:
        lines = [
            f"Dialogue: 0:00:{k % 60:02d}.00,0:{k // 60 % 60:02d}:{(k + 1) % 60:02d}.50,Default,x"
            for k in range(50_000)
        ]
        text = "[Events]\nFormat: Start, End, Style, Text\n" + "\n".join(lines)
        assert seconds_of(parse_ass, text) < LIMIT_S

    @pytest.mark.parametrize(
        "payload",
        [
            "<" * LENGTH,
            ">" * LENGTH,
            "<b" * (LENGTH // 2),
            "<b>" * (LENGTH // 3),
            "</b>" * (LENGTH // 4),
            "<" + "a" * LENGTH,  # a name that nothing closes: the case of a regular expression
            "<b " + "a" * LENGTH,
            "<b." + "a" * LENGTH,
            "<" + "a" * 100 + "<" + "a" * 100 + "<" * LENGTH,
            "<00:01" * (LENGTH // 6),
            "<00:01.000" * (LENGTH // 10),
            "&" * LENGTH,
            "&amp;" * (LENGTH // 5),
            "&amp" * (LENGTH // 4),
            "a\n" * (LENGTH // 2),
            "a" * LENGTH,
            " " * LENGTH + "a",
        ],
        ids=lambda text: f"{text[:12]!r}-{len(text)}",
    )
    def test_webvtt_payload(self, payload: str) -> None:
        assert seconds_of(parse_vtt, f"WEBVTT\n\n00:01.000 --> 00:02.000\n{payload}\n") < LIMIT_S

    @pytest.mark.parametrize(
        "line",
        [
            " " * LENGTH,
            "9" * LENGTH + ":00.000 --> 00:01.000",
            "00:01.000 --> " + "9" * LENGTH,
            "00:01.000 --> 00:02.000" + " " * LENGTH,
            "-->" * (LENGTH // 3),
            "0" * LENGTH,
            "NOTE" + " " * LENGTH,
            "WEBVTT" + " " * LENGTH,
        ],
        ids=lambda line: f"{line[:14]!r}-{len(line)}",
    )
    def test_webvtt_lines(self, line: str) -> None:
        text = f"{line}\n\n{line}\nx\n\n00:01.000 --> 00:02.000\n{line}\n"
        assert seconds_of(parse_vtt, text) < LIMIT_S

    def test_a_file_of_fifty_thousand_cues(self) -> None:
        cues = [f"00:{k % 60:02d}.000 --> 00:{k % 60:02d}.500\nline {k}" for k in range(50_000)]
        assert seconds_of(parse_vtt, "WEBVTT\n\n" + "\n\n".join(cues)) < LIMIT_S

    def test_a_file_of_fifty_thousand_cues_with_no_empty_line_between_them(self) -> None:
        cues = [
            f"{k}\n00:{k % 60:02d}.000 --> 00:{k % 60:02d}.500\nline {k}" for k in range(50_000)
        ]
        assert seconds_of(parse_vtt, "WEBVTT\n" + "\n".join(cues)) < LIMIT_S
