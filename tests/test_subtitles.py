"""Text subtitles: tolerant SRT reading, styles, alignment, merging of overlaps."""

from __future__ import annotations

import codecs
import re
from pathlib import Path

import pytest

from bdstyler.subtitles import (
    MIN_DISPLAY_S,
    Block,
    Cue,
    LineBuilder,
    Place,
    Span,
    SubtitleError,
    SubtitleStyle,
    clock_seconds,
    cue_lines,
    decode_text,
    merged_blocks,
    parse_srt,
    read_file_bytes,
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

    @pytest.mark.parametrize("encoding", ["cp1250", "iso8859_2"])
    def test_old_polish_files(self, encoding: str) -> None:
        text = "Zażółć gęślą jaźń. ŁÓDŹ, ŚWIĘTO, ŻÓŁĆ, Ą, źródło.\n"
        assert decode_text(text.encode(encoding), "pol") == text

    def test_the_quotes_and_dashes_of_windows_1250(self) -> None:
        text = "– „Są” … i są, ą to ą.\n"
        assert decode_text(text.encode("cp1250"), "pol") == text

    @pytest.mark.parametrize("language", ["und", "fre", "eng", "ger"])
    def test_another_language_stays_windows_1252(self, language: str) -> None:
        text = "Élève : ¿Qué tal ? 100 ± 5 m³\n"
        assert decode_text(text.encode("cp1252"), language) == text

    def test_a_unicode_file_is_unicode_whatever_the_language(self) -> None:
        text = "Zażółć gęślą jaźń\n"
        assert decode_text(text.encode("utf-8"), "pol") == text
        assert decode_text(codecs.BOM_UTF16_LE + text.encode("utf-16-le"), "pol") == text

    def test_a_utf8_mark_over_windows_1252_bytes_is_read_as_windows_1252(self) -> None:
        # a script edited by hand: the mark of the editor, the bytes of an old file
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


def placed(
    start: float,
    end: float,
    text: str,
    alignment: int,
    place: Place | None,
    color: str | None = None,
) -> Cue:
    return Cue(start, end, ((Span(text, color=color),),), alignment=alignment, place=place)


class TestColorsAndPlaces:
    """What a track that keeps the styles of its ASS file adds to the model: a color on a piece of
    text, a place on a cue and on a block. None of it exists for any other track.
    """

    def test_there_is_no_color_and_no_place_by_default(self) -> None:
        assert Span("x").color is None
        assert Cue(0, 1, ((Span("x"),),)).place is None
        assert Block(2, ((Span("x"),),)).place is None

    def test_what_an_srt_file_is_read_to_has_no_color_and_no_place(self) -> None:
        for each in parse_srt(SRT).cues:
            assert each.place is None
            assert all(span.color is None for line in each.lines for span in line)

    def test_a_color_tells_two_pieces_apart(self) -> None:
        builder = LineBuilder()
        builder.add("a", color="#FF0000")
        builder.add("b", color="#FF0000")
        builder.add("c", color="#00FF00")
        builder.add("d")
        assert builder.lines() == (
            (
                Span("ab", color="#FF0000"),
                Span("c", color="#00FF00"),
                Span("d"),
            ),
        )

    def test_the_trimming_of_a_line_keeps_the_color_of_its_ends(self) -> None:
        builder = LineBuilder()
        builder.add("  a ", color="#FF0000", italic=True)
        builder.add(" b  ", color="#00FF00")
        assert builder.lines() == (
            (Span("a ", italic=True, color="#FF0000"), Span(" b", color="#00FF00")),
        )

    def test_a_cue_with_a_place_makes_a_block_with_that_place(self) -> None:
        here = Place(0.1, 0.1, 0.0, (0.5, 0.5))
        (screen,) = screens([placed(1, 3, "A", 5, here)])
        assert screen.blocks == (Block(5, ((Span("A"),),), here),)

    def test_a_color_goes_from_the_cue_to_the_screen(self) -> None:
        (screen,) = screens([placed(1, 3, "A", 2, None, "#FF0000")])
        assert screen.blocks[0].lines == ((Span("A", color="#FF0000"),),)

    def test_the_same_alignment_at_the_same_place_stacks_in_one_block(self) -> None:
        here = Place(0.0, 0.0, 0.1)
        (screen,) = screens(
            [placed(1, 3, "A", 2, here), placed(1, 3, "B", 2, Place(0.0, 0.0, 0.1))]
        )
        assert len(screen.blocks) == 1
        assert [line[0].text for line in screen.blocks[0].lines] == ["B", "A"]  # newest above

    def test_the_same_alignment_at_another_place_is_another_block(self) -> None:
        a, b = Place(0.0, 0.0, 0.1), Place(0.0, 0.0, 0.3)
        (screen,) = screens([placed(1, 3, "A", 2, a), placed(1, 3, "B", 2, b)])
        assert [(block.alignment, block.place) for block in screen.blocks] == [(2, a), (2, b)]

    def test_a_place_and_the_absence_of_one_are_two_blocks_and_never_compared(self) -> None:
        """The sort of the blocks looks at the alignment: a place cannot be less than ``None``."""
        here = Place(0.0, 0.0, 0.2, (0.3, 0.3))
        for cues in (
            [placed(1, 3, "A", 2, here), placed(1, 3, "B", 2, None)],
            [placed(1, 3, "B", 2, None), placed(1, 3, "A", 2, here)],
        ):
            (screen,) = screens(cues)
            assert [block.place for block in screen.blocks] == [c.place for c in cues]

    def test_the_blocks_are_in_the_order_of_the_alignments_then_of_the_first_cue_of_each_place(
        self,
    ) -> None:
        low, high = (
            Place(0.0, 0, 0.05),
            Place(0.4, 0, 0.4),
        )  # the first to appear has the larger left
        cues = [
            placed(1, 3, "top", 8, None),
            placed(1, 3, "second", 2, high),
            placed(1, 3, "first", 2, low),
            placed(1, 3, "third", 2, high),
        ]
        (screen,) = screens(cues)
        assert [(b.alignment, b.place) for b in screen.blocks] == [(2, high), (2, low), (8, None)]
        assert [line[0].text for line in screen.blocks[0].lines] == ["third", "second"]

    def test_top_and_bottom_cues_are_two_blocks_of_one_screen(self) -> None:
        (screen,) = screens(
            [placed(1, 3, "up", 8, Place(0, 0, 0.1)), placed(1, 3, "down", 2, None)]
        )
        assert [b.alignment for b in screen.blocks] == [2, 8]
        assert (screen.start, screen.end) == (1, 3)

    def test_equal_screens_with_the_same_place_still_extend(self) -> None:
        here = Place(0, 0, 0.1, (0.2, 0.2))
        result = screens([placed(1, 2, "same", 7, here), placed(2, 3, "same", 7, here)])
        assert [(s.start, s.end) for s in result] == [(1, 3)]

    def test_equal_screens_at_another_place_do_not_extend(self) -> None:
        result = screens(
            [placed(1, 2, "same", 7, Place(0, 0, 0.1)), placed(2, 3, "same", 7, Place(0, 0, 0.2))]
        )
        assert [(s.start, s.end) for s in result] == [(1, 2), (2, 3)]

    def test_equal_screens_of_another_color_do_not_extend(self) -> None:
        result = screens(
            [placed(1, 2, "same", 2, None, "#FF0000"), placed(2, 3, "same", 2, None, "#00FF00")]
        )
        assert [(s.start, s.end) for s in result] == [(1, 2), (2, 3)]

    def test_the_srt_screens_are_what_they_were(self) -> None:
        shots = screens(parse_srt(SRT).cues)
        assert [(s.start, s.end, s.blocks) for s in shots] == [
            (1.0, 3.5, (Block(2, ((Span("Bonjour."),),)),)),
            (
                4.25,
                6.0,
                (Block(2, ((Span("Deux lignes"),), (Span("pour ce sous-titre."),))),),
            ),
        ]


class TestMergedBlocks:
    """Blocks of a screen that the look of the disc puts at one place are one block, so that they
    are stacked and not drawn over each other (a renderer asks for them first)."""

    STYLE = SubtitleStyle()  # margins of 72 above and below, 96 at the sides
    BOXED = SubtitleStyle(margin_bottom=88, margin_top=88, margin_side=112, box=16)

    def block(self, text: str, alignment: int = 2, place: Place | None = None) -> Block:
        return Block(alignment, ((Span(text),),), place)

    def test_two_places_under_the_margins_of_the_disc_are_one_block(self) -> None:
        a, b = Place(0.01, 0.01, 10 / 288), Place(0.02, 0.0, 15 / 288)  # 37 and 56 px: both < 72
        merged = merged_blocks([self.block("A", place=a), self.block("B", place=b)], self.STYLE)
        assert merged == [Block(2, ((Span("B"),), (Span("A"),)), a)]  # at the bottom: B above A

    def test_two_places_that_are_really_apart_stay_two_blocks(self) -> None:
        a, b = Place(0, 0, 10 / 288), Place(0, 0, 100 / 288)  # 72 px (the disc's) and 375 px
        blocks = [self.block("A", place=a), self.block("B", place=b)]
        assert merged_blocks(blocks, self.STYLE) == blocks

    def test_what_is_the_same_at_the_sides_is_not_the_same_place_for_a_left_row(self) -> None:
        left = Place(0.3, 0, 0.0)
        blocks = [self.block("A", 1, Place(0, 0, 0)), self.block("B", 1, left)]
        assert len(merged_blocks(blocks, self.STYLE)) == 2

    def test_the_box_pushes_the_margins_the_same_way_for_both(self) -> None:
        a, b = Place(0, 0, 20 / 1080), Place(0, 0, 40 / 1080)  # both inside 72 + the padding
        assert (
            len(merged_blocks([self.block("A", place=a), self.block("B", place=b)], self.BOXED))
            == 1
        )

    def test_blocks_at_a_point_are_never_merged(self) -> None:
        here = Place(0, 0, 0, (0.5, 0.5))
        blocks = [self.block("A", 5, here), self.block("B", 5, Place(0, 0, 0, (0.5, 0.5)))]
        assert merged_blocks(blocks, self.STYLE) == blocks

    def test_blocks_of_two_alignments_are_never_merged(self) -> None:
        place = Place(0, 0, 0)
        blocks = [self.block("A", 2, place), self.block("B", 8, place), self.block("C", 1, place)]
        assert merged_blocks(blocks, self.STYLE) == blocks

    def test_blocks_of_two_alignments_are_apart_even_where_a_style_makes_them_meet(self) -> None:
        """With margins of half the picture, every alignment puts an empty block at its middle: the
        alignment is part of the place."""
        meeting = SubtitleStyle(margin_bottom=540, margin_top=540, margin_side=960)
        place = Place(0, 0, 0)
        blocks = [self.block(str(k), k, place) for k in (1, 2, 3, 4, 5, 6, 7, 8, 9)]
        assert merged_blocks(blocks, meeting) == blocks

    def test_two_places_a_fraction_of_a_pixel_apart_are_two_places(self) -> None:
        a, b = Place(0, 0, 200 / 1080), Place(0, 0, 200.4 / 1080)
        blocks = [self.block("A", place=a), self.block("B", place=b)]
        assert merged_blocks(blocks, self.STYLE) == blocks

    def test_a_screen_of_a_file_with_no_places_is_what_it_was(self) -> None:
        blocks = [self.block("A", 2), self.block("B", 8), self.block("C", 5)]
        assert merged_blocks(blocks, self.STYLE) == blocks
        assert merged_blocks([], self.STYLE) == []

    def test_three_blocks_at_one_place_are_one_in_their_order(self) -> None:
        places = [Place(0.0, 0.0, f / 288) for f in (5, 10, 15)]
        merged = merged_blocks(
            [self.block(t, place=p) for t, p in zip("ABC", places, strict=True)], self.STYLE
        )
        assert len(merged) == 1
        assert [line[0].text for line in merged[0].lines] == ["C", "B", "A"]

    def test_a_block_with_a_place_and_one_without_that_land_together_are_one(self) -> None:
        under = Place(0.0, 0.0, 5 / 288)
        merged = merged_blocks([self.block("A"), self.block("B", place=under)], self.STYLE)
        assert [line[0].text for line in merged[0].lines] == ["B", "A"] and len(merged) == 1

    @pytest.mark.parametrize(
        ("alignment", "order"),
        [
            (1, "CBA"),  # at the bottom the most recent is above
            (2, "CBA"),
            (3, "CBA"),
            (4, "ABC"),  # in the middle and at the top the next one is under
            (5, "ABC"),
            (6, "ABC"),
            (7, "ABC"),
            (8, "ABC"),
            (9, "ABC"),
        ],
    )
    def test_the_blocks_are_stacked_as_the_cues_of_one_place_are(
        self, alignment: int, order: str
    ) -> None:
        places = [Place(0.0, 0.0, f / 288) for f in (5, 8, 10)]  # all inside the margins of 72
        blocks = [self.block(t, alignment, p) for t, p in zip("ABC", places, strict=True)]
        (merged,) = merged_blocks(blocks, self.STYLE)
        assert "".join(line[0].text for line in merged.lines) == order

    @pytest.mark.parametrize("alignment", [1, 2, 3, 5, 8])
    def test_merged_cues_are_in_the_order_of_the_same_cues_at_one_place(
        self, alignment: int
    ) -> None:
        """Two cues of one alignment whose margins differ, both inside the margins of the disc,
        are stacked as if they had the same margin."""
        near, far = Place(0.0, 0.0, 10 / 288), Place(0.0, 0.0, 12 / 288)

        def stacked(places: tuple[Place, Place]) -> list[str]:
            cues = [
                placed(1, 5, "OLDER", alignment, places[0]),
                placed(2, 5, "NEWER", alignment, places[1]),
            ]
            (screen,) = [s for s in screens(cues) if s.start == 2]
            (block,) = merged_blocks(screen.blocks, self.STYLE)
            return [line[0].text for line in block.lines]

        assert stacked((near, far)) == stacked((near, near))
        assert stacked((far, near)) == stacked((near, near))

    def test_the_list_it_is_given_is_not_changed(self) -> None:
        a, b = Place(0, 0, 5 / 288), Place(0, 0, 8 / 288)
        blocks = [self.block("A", place=a), self.block("B", place=b)]
        merged_blocks(blocks, self.STYLE)
        assert [b.lines for b in blocks] == [((Span("A"),),), ((Span("B"),),)]


class TestLineBuilder:
    """What the readers of ASS and WebVTT make their lines with (the SRT reader does too)."""

    def test_pieces_of_one_style_are_one_piece(self) -> None:
        builder = LineBuilder()
        builder.add("a")
        builder.add("b")
        builder.add("c", italic=True)
        builder.add("d", italic=True)
        builder.add("e")
        assert builder.lines() == ((Span("ab"), Span("cd", italic=True), Span("e")),)

    def test_a_break_starts_a_new_line_and_keeps_the_style_in_both(self) -> None:
        builder = LineBuilder()
        builder.add("a\nb", bold=True)
        builder.add("c\n\nd", underline=True)
        assert builder.lines() == (
            (Span("a", bold=True),),
            (Span("b", bold=True), Span("c", underline=True)),
            (Span("d", underline=True),),  # the empty line between is no line
        )

    def test_the_three_styles_tell_the_pieces_apart(self) -> None:
        builder = LineBuilder()
        for italic, bold, underline in [(1, 0, 0), (0, 1, 0), (0, 0, 1), (1, 1, 1)]:
            builder.add("x", italic=bool(italic), bold=bool(bold), underline=bool(underline))
        assert [(s.italic, s.bold, s.underline) for s in builder.lines()[0]] == [
            (True, False, False),
            (False, True, False),
            (False, False, True),
            (True, True, True),
        ]

    def test_blanks_at_the_ends_of_a_line_go_and_the_inner_ones_stay(self) -> None:
        builder = LineBuilder()
        builder.add("  a ", italic=True)
        builder.add(" b  ")
        assert builder.lines() == ((Span("a ", italic=True), Span(" b")),)

    def test_nothing_gives_no_line(self) -> None:
        assert LineBuilder().lines() == ()
        builder = LineBuilder()
        builder.add("")
        builder.add("\n\n")
        builder.add("  \t ")
        assert builder.lines() == ()

    def test_many_small_pieces_make_one_without_a_cost_that_grows_with_their_number(self) -> None:
        builder = LineBuilder()
        for _ in range(50_000):
            builder.add("ab")
        (line,) = builder.lines()
        assert line == (Span("ab" * 50_000),)


class TestCueLines:
    def test_a_line_of_characters_that_draw_nothing_is_no_line(self) -> None:
        lines = cue_lines(
            [
                (Span("\u200b"),),  # a zero-width space
                (Span("a"),),
                (Span("  "), Span("\u00ad\u200e")),  # blanks, a soft hyphen, a direction mark
                (),
            ]
        )
        assert lines == ((Span("a"),),)

    def test_a_piece_that_is_blank_at_the_edge_goes_and_the_edges_are_trimmed(self) -> None:
        lines = cue_lines([(Span(" "), Span(" a ", italic=True), Span(" "))])
        assert lines == ((Span("a", italic=True),),)

    def test_a_cue_of_such_lines_has_none(self) -> None:
        assert cue_lines([(Span("\u200b"),)]) == ()
        assert parse_srt("1\n00:00:01,000 --> 00:00:02,000\n\u200b\n").skipped == 1


class TestClockSeconds:
    @pytest.mark.parametrize(
        ("text", "seconds"),
        [
            ("00:00:01,500", 1.5),
            ("00:00:01.500", 1.5),
            ("1:02:03.04", 3723.04),
            ("01:02.250", 62.25),  # no hours
            ("0:00:01.5", 1.5),
            ("0:00:01.123456", 1.123),  # microseconds are dropped
            ("100:00:00", 360000.0),
        ],
    )
    def test_the_forms_of_a_time(self, text: str, seconds: float) -> None:
        assert clock_seconds(text) == pytest.approx(seconds)

    @pytest.mark.parametrize(
        "text",
        [
            "",
            "x",
            "00:60:00",
            "00:00:60",
            "1",
            "a:b:c",
            "00:00:01.x",
            "1:2:3:4",
            "-1:00:00",
            "0:-1:0",
        ],
    )
    def test_a_time_that_is_none(self, text: str) -> None:
        assert clock_seconds(text) is None


class TestReadFileBytes:
    def test_the_content_of_a_file(self, tmp_path: Path) -> None:
        path = tmp_path / "x.srt"
        path.write_bytes(b"\x00abc")
        assert read_file_bytes(path) == b"\x00abc"

    def test_a_file_that_cannot_be_read_is_a_subtitle_error_with_its_name(
        self, tmp_path: Path
    ) -> None:
        with pytest.raises(SubtitleError, match=re.escape("Lecture impossible de « absent.vtt »")):
            read_file_bytes(tmp_path / "absent.vtt")
        with pytest.raises(SubtitleError, match="Lecture impossible"):
            read_file_bytes(tmp_path)  # a folder
