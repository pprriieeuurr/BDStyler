"""Text subtitles: tolerant SRT reading, styles, alignment, merging of overlaps."""

from __future__ import annotations

import codecs
from pathlib import Path

import pytest

from bdstyler.subtitles import (
    MIN_DISPLAY_S,
    Block,
    Cue,
    Span,
    SubtitleError,
    decode_text,
    parse_srt,
    read_srt,
    screens,
)

SRT = """1
00:00:01,000 --> 00:00:03,500
Bonjour.

2
00:00:04,250 --> 00:00:06,000
Deux lignes
pour ce sous-titre.
"""


def plain(cue: Cue) -> str:
    return cue.text


def cue(start: float, end: float, text: str, alignment: int = 2) -> Cue:
    return Cue(start, end, tuple((Span(line),) for line in text.split("\n")), alignment=alignment)


class TestParse:
    def test_a_regular_file(self) -> None:
        parsed = parse_srt(SRT)
        assert [(c.start, c.end, plain(c)) for c in parsed.cues] == [
            (1.0, 3.5, "Bonjour."),
            (4.25, 6.0, "Deux lignes\npour ce sous-titre."),
        ]
        assert parsed.skipped == 0

    @pytest.mark.parametrize(
        ("timing", "start", "end"),
        [
            ("00:00:01,000 --> 00:00:02,000", 1.0, 2.0),
            ("0:00:01.5 --> 0:00:02.25", 1.5, 2.25),  # dot, one-digit hour
            ("00:01,000 --> 00:02,000", 1.0, 2.0),  # without the hours
            ("01:02:03,004 --> 01:02:04,000 X1:10 X2:20 Y1:30 Y2:40", 3723.004, 3724.0),
            ("00:00:01,000-->00:00:02,000", 1.0, 2.0),
            ("00:00:01.250000 --> 00:00:02.500999", 1.25, 2.5),  # microseconds: dropped
        ],
    )
    def test_timings_in_their_usual_variants(self, timing: str, start: float, end: float) -> None:
        (only,) = parse_srt(f"1\n{timing}\nTexte\n").cues
        assert (only.start, only.end) == pytest.approx((start, end))

    def test_blocks_without_blank_lines_or_numbers(self) -> None:
        text = "00:00:01,000 --> 00:00:02,000\nUn\n2\n00:00:03,000 --> 00:00:04,000\nDeux\n"
        assert [plain(c) for c in parse_srt(text).cues] == ["Un", "Deux"]

    def test_a_number_alone_in_a_subtitle_is_kept(self) -> None:
        text = "1\n00:00:01,000 --> 00:00:02,000\n42\n\n2\n00:00:03,000 --> 00:00:04,000\nB\n"
        assert [plain(c) for c in parse_srt(text).cues] == ["42", "B"]

    def test_bad_timings_and_empty_texts_are_skipped_and_counted(self) -> None:
        text = (
            "1\n00:00:05,000 --> 00:00:04,000\nInversé\n\n"
            "2\n00:00:06,000 --> 00:00:07,000\n\n\n"
            "3\n00:61:00,000 --> 00:62:00,000\nMinutes impossibles\n\n"
            "4\n00:00:08,000 --> 00:00:09,000\nBon\n"
        )
        parsed = parse_srt(text)
        assert [plain(c) for c in parsed.cues] == ["Bon"] and parsed.skipped == 3

    @pytest.mark.parametrize(
        "text",
        [
            "​",  # zero-width space
            "‎",  # left-to-right mark
            "­",  # soft hyphen
            "⁠",  # word joiner
            "﻿",  # a byte order mark left inside the file
            "​ ‎",
            "<i>​</i>",
        ],
    )
    def test_a_text_that_draws_nothing_is_skipped_and_counted(self, text: str) -> None:
        srt = f"1\n00:00:01,000 --> 00:00:02,000\n{text}\n\n2\n00:00:03,000 --> 00:00:04,000\nBon\n"
        parsed = parse_srt(srt)
        assert [plain(c) for c in parsed.cues] == ["Bon"] and parsed.skipped == 1

    def test_a_line_that_draws_nothing_leaves_the_other_lines(self) -> None:
        (only,) = parse_srt("1\n00:00:01,000 --> 00:00:02,000\nUn\n​\nDeux\n").cues
        assert plain(only) == "Un\nDeux"

    def test_invisible_characters_stay_inside_a_text_that_shows(self) -> None:
        (only,) = parse_srt("1\n00:00:01,000 --> 00:00:02,000\nmot­coupé ‎!\n").cues
        assert plain(only) == "mot­coupé ‎!"

    def test_cues_are_sorted_by_start(self) -> None:
        text = "1\n00:00:05,000 --> 00:00:06,000\nB\n\n2\n00:00:01,000 --> 00:00:02,000\nA\n"
        assert [plain(c) for c in parse_srt(text).cues] == ["A", "B"]

    def test_windows_and_old_mac_line_endings(self) -> None:
        assert len(parse_srt(SRT.replace("\n", "\r\n")).cues) == 2
        assert len(parse_srt(SRT.replace("\n", "\r")).cues) == 2


class TestStyles:
    def spans(self, text: str) -> tuple[tuple[Span, ...], ...]:
        (only,) = parse_srt(f"1\n00:00:01,000 --> 00:00:02,000\n{text}\n").cues
        return only.lines

    def test_italic_bold_underline(self) -> None:
        (line,) = self.spans("<i>pensée</i> et <b>cri</b> <u>souligné</u>")
        assert line == (
            Span("pensée", italic=True),
            Span(" et "),
            Span("cri", bold=True),
            Span(" "),
            Span("souligné", underline=True),
        )

    def test_a_style_spans_several_lines(self) -> None:
        first, second = self.spans("<i>début\nfin</i> normal")
        assert first == (Span("début", italic=True),)
        assert second == (Span("fin", italic=True), Span(" normal"))

    def test_ass_style_overrides(self) -> None:
        (line,) = self.spans(r"{\i1}penché{\i0} droit {\b1}gras")
        assert line == (Span("penché", italic=True), Span(" droit "), Span("gras", bold=True))

    @pytest.mark.parametrize(("tag", "alignment"), [(r"{\an8}", 8), (r"{\an7}", 7), ("", 2)])
    def test_alignment(self, tag: str, alignment: int) -> None:
        (only,) = parse_srt(f"1\n00:00:01,000 --> 00:00:02,000\n{tag}Texte\n").cues
        assert only.alignment == alignment and plain(only) == "Texte"

    def test_colours_and_unknown_overrides_are_dropped_text_kept(self) -> None:
        (line,) = self.spans(r'<font color="#ff0000">rouge</font> {\pos(10,20)}placé')
        assert "".join(span.text for span in line) == "rouge placé"

    def test_other_angle_brackets_and_braces_are_text(self) -> None:
        (line,) = self.spans("a < b > c {note}")
        assert line == (Span("a < b > c {note}"),)

    def test_ass_line_breaks(self) -> None:
        assert len(self.spans(r"un\Ndeux")) == 2

    def test_lines_are_trimmed(self) -> None:
        (line,) = self.spans("   <i> espacé </i>   ")
        assert line == (Span("espacé", italic=True),)


class TestDecode:
    TEXT = "Élève à l'école — « déjà » !\n"

    @pytest.mark.parametrize(
        "data",
        [
            TEXT.encode("utf-8"),
            codecs.BOM_UTF8 + TEXT.encode("utf-8"),
            codecs.BOM_UTF16_LE + TEXT.encode("utf-16-le"),
            codecs.BOM_UTF16_BE + TEXT.encode("utf-16-be"),
        ],
    )
    def test_unicode_encodings(self, data: bytes) -> None:
        assert decode_text(data) == self.TEXT

    def test_old_windows_files(self) -> None:
        assert decode_text("Élève à l'école\n".encode("cp1252")) == "Élève à l'école\n"

    def test_a_utf8_mark_over_windows_1252_bytes_is_read_as_windows_1252(self) -> None:
        # a file edited by hand: the mark of the editor, the bytes of an old file
        data = codecs.BOM_UTF8 + "Élève à l'école\n".encode("cp1252")
        assert decode_text(data) == "Élève à l'école\n"

    @pytest.mark.parametrize(
        ("mark", "encoding"),
        [(codecs.BOM_UTF16_LE, "utf-16-le"), (codecs.BOM_UTF16_BE, "utf-16-be")],
    )
    def test_a_truncated_utf16_file_is_read_up_to_its_end(self, mark: bytes, encoding: str) -> None:
        data = mark + self.TEXT.encode(encoding) + b"\x41"  # a byte that is half a character
        assert decode_text(data).startswith(self.TEXT)

    @pytest.mark.parametrize(
        "data",
        [
            codecs.BOM_UTF8 + b"\xc9\xff\x81 broken",
            codecs.BOM_UTF16_LE + b"\x00\xd8 lone surrogate",
            codecs.BOM_UTF16_BE + b"\xd8\x00\x41",
            b"\xff\xfe",
            b"\xfe\xff\x00",
        ],
    )
    def test_no_byte_string_raises(self, data: bytes) -> None:
        assert isinstance(decode_text(data), str)

    def test_a_srt_file_with_a_mark_and_windows_1252_bytes_is_read(self, tmp_path: Path) -> None:
        path = tmp_path / "film.fr.srt"
        path.write_bytes(codecs.BOM_UTF8 + SRT.replace("Bonjour", "Élève").encode("cp1252"))
        assert read_srt(path).cues[0].text == "Élève."

    def test_reading_a_file(self, tmp_path: Path) -> None:
        path = tmp_path / "film.fr.srt"
        path.write_bytes(codecs.BOM_UTF8 + SRT.encode("utf-8"))
        assert len(read_srt(path).cues) == 2

    def test_a_file_without_subtitles_is_an_error(self, tmp_path: Path) -> None:
        path = tmp_path / "vide.srt"
        path.write_text("ceci n'est pas un SRT", encoding="utf-8")
        with pytest.raises(SubtitleError, match="aucun sous-titre"):
            read_srt(path)

    def test_an_empty_file_has_no_subtitles(self, tmp_path: Path) -> None:
        path = tmp_path / "vide.srt"
        path.write_bytes(b"")
        assert read_srt(path).cues == ()

    def test_a_missing_file_is_an_error(self, tmp_path: Path) -> None:
        with pytest.raises(SubtitleError, match="Lecture impossible"):
            read_srt(tmp_path / "absent.srt")


class TestScreens:
    def test_separate_cues_stay_separate(self) -> None:
        result = screens([cue(1, 2, "A"), cue(3, 4, "B")])
        assert [(s.start, s.end, len(s.blocks)) for s in result] == [(1, 2, 1), (3, 4, 1)]

    def test_overlapping_cues_are_shown_together_newest_on_top(self) -> None:
        first, both, last = screens([cue(1, 3, "A"), cue(2, 4, "B")])
        assert (first.start, first.end, both.start, both.end, last.start, last.end) == (
            1, 2, 2, 3, 3, 4,
        )  # fmt: skip
        (block,) = both.blocks
        assert [line[0].text for line in block.lines] == ["B", "A"]  # at the bottom: B above
        assert [line[0].text for line in last.blocks[0].lines] == ["B"]

    def test_top_cues_stack_downwards_and_each_alignment_has_its_block(self) -> None:
        (screen,) = screens([cue(1, 3, "H1", 8), cue(1, 3, "H2", 8), cue(1, 3, "B")])
        assert [b.alignment for b in screen.blocks] == [2, 8]
        assert [line[0].text for line in screen.blocks[1].lines] == ["H1", "H2"]

    def test_touching_identical_screens_are_merged(self) -> None:
        a = cue(1, 2, "Même")
        b = cue(2, 3, "Même")
        assert [(s.start, s.end) for s in screens([a, b])] == [(1, 3)]

    def test_too_short_screens_are_dropped(self) -> None:
        result = screens([cue(1, 3, "A"), cue(2.9, 5, "B")])  # overlap of 0.1 s
        assert [(s.start, s.end) for s in result] == [(1, 2.9), (3, 5)]
        assert MIN_DISPLAY_S == 0.2

    def test_the_video_length_cuts_the_end(self) -> None:
        result = screens([cue(1, 3, "A"), cue(9.9, 12, "B"), cue(11, 12, "C")], duration=10)
        assert [(s.start, s.end) for s in result] == [(1, 3)]

    def test_negative_starts_are_clamped(self) -> None:
        assert [(s.start, s.end) for s in screens([cue(-1, 2, "A")])] == [(0, 2)]

    def test_blocks_compare_by_content(self) -> None:
        line = (Span("x"),)
        assert Block(2, (line,)) == Block(2, ((Span("x"),),))
