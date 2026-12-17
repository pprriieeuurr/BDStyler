"""WebVTT files: the cues, what is skipped, the tags, the entities, and what is not read."""

from __future__ import annotations

import codecs
from pathlib import Path

import pytest

from bdstyler.subtitle_vtt import parse_vtt, read_vtt
from bdstyler.subtitles import Cue, SubtitleError


def vtt(*blocks: str, header: str = "WEBVTT") -> str:
    return header + "\n\n" + "\n\n".join(blocks) + "\n"


def cue_of(payload: str, timing: str = "00:01.000 --> 00:03.000") -> Cue:
    parsed = parse_vtt(vtt(f"{timing}\n{payload}"))
    assert parsed.skipped == 0, payload
    (cue,) = parsed.cues
    return cue


def flags(cue: Cue) -> list[list[tuple[str, str]]]:
    return [
        [
            (
                span.text,
                ("i" if span.italic else "")
                + ("b" if span.bold else "")
                + ("u" if span.underline else ""),
            )
            for span in line
        ]
        for line in cue.lines
    ]


class TestTheCues:
    def test_a_cue_has_its_times_and_its_text_and_is_at_the_bottom(self) -> None:
        parsed = parse_vtt(vtt("00:01.500 --> 00:03.250\nHello"))
        (cue,) = parsed.cues
        assert (cue.start, cue.end, cue.text, cue.alignment) == (1.5, 3.25, "Hello", 2)
        assert parsed.skipped == 0

    @pytest.mark.parametrize(
        ("clock", "seconds"),
        [
            ("00:01.000", 1.0),  # no hours
            ("01:00:01.000", 3601.0),
            ("1:00:01.000", 3601.0),  # one digit of hours
            ("100:00:00.000", 360000.0),  # more than two
            ("00:01.5", 1.5),  # fewer digits of fraction
            ("00:01.50", 1.5),
            ("00:01", 1.0),  # none: tolerated
            ("00:01,500", 1.5),  # the comma of SRT
            ("1:01.250", 61.25),
        ],
    )
    def test_the_forms_of_a_time(self, clock: str, seconds: float) -> None:
        (cue,) = parse_vtt(vtt(f"{clock} --> 999:00:00.000\nx")).cues
        assert cue.start == pytest.approx(seconds)

    @pytest.mark.parametrize(
        "timing",
        [
            "00:03.000 --> 00:01.000",  # reversed
            "00:01.000 --> 00:01.000",  # empty
            "00:01.000 -->",  # no end
            "00:01.000 --> soon",
            "--> 00:03.000",  # no start
            "00:61.000 --> 00:70.000",  # seconds that are not
            "00:01.000 -- 00:03.000",  # no arrow: not a timing line at all
            "00:01.000 --> 00:03.0000",  # four digits
        ],
    )
    def test_a_timing_that_is_none_makes_a_skipped_block(self, timing: str) -> None:
        parsed = parse_vtt(vtt(f"{timing}\nlost", "00:05.000 --> 00:06.000\nkept"))
        assert [cue.text for cue in parsed.cues] == ["kept"]
        assert parsed.skipped == 1

    def test_a_cue_with_no_text_is_skipped_and_counted(self) -> None:
        parsed = parse_vtt(vtt("00:01.000 --> 00:02.000", "00:03.000 --> 00:04.000\nkept"))
        assert [cue.text for cue in parsed.cues] == ["kept"]
        assert parsed.skipped == 1

    def test_a_cue_with_nothing_to_see_is_skipped_and_counted(self) -> None:
        parsed = parse_vtt(
            vtt("00:01.000 --> 00:02.000\n<b></b>", "00:03.000 --> 00:04.000\n\u200b  ")
        )
        assert parsed.cues == () and parsed.skipped == 2

    def test_the_text_may_have_two_lines_or_more(self) -> None:
        cue = cue_of("first\nsecond\nthird")
        assert [line[0].text for line in cue.lines] == ["first", "second", "third"]

    def test_blanks_at_the_ends_of_a_line_are_removed(self) -> None:
        assert [line[0].text for line in cue_of("  a  b  \n c ").lines] == ["a  b", "c"]

    def test_the_cues_are_in_chronological_order_and_ties_keep_the_file_order(self) -> None:
        parsed = parse_vtt(
            vtt(
                "00:09.000 --> 00:10.000\nlate",
                "00:05.000 --> 00:08.000\nfirst of two",
                "00:01.000 --> 00:12.000\nearly",
                "00:05.000 --> 00:06.000\nsecond of two",
            )
        )
        assert [cue.text for cue in parsed.cues] == [
            "early",
            "first of two",
            "second of two",
            "late",
        ]

    def test_a_cue_that_follows_another_with_no_blank_line_is_a_cue_of_its_own(self) -> None:
        """What the standard says: the text of a cue never holds an arrow, so a line that is a
        timing line ends the cue before it (the first reading of this module had it as text,
        which the disc would have drawn)."""
        parsed = parse_vtt(vtt("00:01.000 --> 00:02.000\na\n00:03.000 --> 00:04.000\nb"))
        assert [(cue.start, cue.end, cue.text) for cue in parsed.cues] == [
            (1.0, 2.0, "a"),
            (3.0, 4.0, "b"),
        ]
        assert parsed.skipped == 0

    def test_three_cues_of_a_file_with_one_missing_blank_line(self) -> None:
        """The file of the review: the second cue stuck to the first, the third apart."""
        parsed = parse_vtt(
            "WEBVTT\n\n00:01.000 --> 00:02.000\nFirst\n00:03.000 --> 00:04.000\nSecond\n\n"
            "00:05.000 --> 00:06.000\nThird\n"
        )
        assert [(cue.start, cue.text) for cue in parsed.cues] == [
            (1.0, "First"),
            (3.0, "Second"),
            (5.0, "Third"),
        ]
        assert parsed.skipped == 0

    def test_a_file_with_no_blank_line_at_all_is_read_cue_by_cue(self) -> None:
        text = (
            "WEBVTT\n00:01.000 --> 00:02.000\nline one\nline two\n"
            "00:03.000 --> 00:04.000 align:start\nb\n00:05.000 --> 00:06.000\nc"
        )
        parsed = parse_vtt(text)
        assert [(cue.start, cue.text) for cue in parsed.cues] == [
            (1.0, "line one\nline two"),
            (3.0, "b"),
            (5.0, "c"),
        ]
        assert parsed.skipped == 0

    def test_the_numbers_of_such_a_file_are_not_text_as_in_srt(self) -> None:
        text = (
            "WEBVTT\n\n1\n00:01.000 --> 00:02.000\nFirst\n  2 \n"
            "00:03.000 --> 00:04.000\nSecond\n3\n00:05.000 --> 00:06.000\nThird"
        )
        parsed = parse_vtt(text)
        assert [cue.text for cue in parsed.cues] == ["First", "Second", "Third"]
        assert parsed.skipped == 0

    def test_a_number_that_is_the_whole_text_of_a_cue_followed_by_a_blank_line_stays(self) -> None:
        parsed = parse_vtt(vtt("00:01.000 --> 00:02.000\n42", "00:03.000 --> 00:04.000\nb"))
        assert [cue.text for cue in parsed.cues] == ["42", "b"]

    def test_only_a_line_of_digits_is_the_number_of_the_next_cue(self) -> None:
        text = "WEBVTT\n\n00:01.000 --> 00:02.000\nRoom 2\n3 days later\n00:03.000 --> 00:04.000\nb"
        assert [cue.text for cue in parse_vtt(text).cues] == ["Room 2\n3 days later", "b"]

    def test_a_cue_that_cannot_be_read_does_not_swallow_the_next_one(self) -> None:
        text = "WEBVTT\n\n00:01.000 --> 00:02.000\nok\n00:61.000 --> 00:70.000\nlost\n"
        text += "00:05.000 --> 00:06.000\nback\n"
        parsed = parse_vtt(text)
        assert [cue.text for cue in parsed.cues] == ["ok", "back"]
        assert parsed.skipped == 1

    def test_a_cue_with_no_text_stuck_to_the_next_one_is_counted_and_the_next_is_read(self) -> None:
        parsed = parse_vtt("WEBVTT\n\n00:01.000 --> 00:02.000\n00:03.000 --> 00:04.000\nb\n")
        assert [(cue.start, cue.text) for cue in parsed.cues] == [(3.0, "b")]
        assert parsed.skipped == 1

    def test_an_arrow_in_the_text_that_is_no_timing_stays_text(self) -> None:
        parsed = parse_vtt(vtt("00:01.000 --> 00:02.000\nA --> B\n00:03 --> soon\nend"))
        assert [cue.text for cue in parsed.cues] == ["A --> B\n00:03 --> soon\nend"]
        assert parsed.skipped == 0

    def test_an_empty_line_in_a_payload_splits_the_cue_and_what_follows_is_a_stray_block(
        self,
    ) -> None:
        parsed = parse_vtt(vtt("00:01.000 --> 00:02.000\nfirst part\n\nsecond part"))
        assert [cue.text for cue in parsed.cues] == ["first part"]
        assert parsed.skipped == 1

    def test_a_line_of_blanks_ends_a_cue_as_an_empty_one(self) -> None:
        parsed = parse_vtt(
            "WEBVTT\n\n00:01.000 --> 00:02.000\nfirst\n   \n00:03.000 --> 00:04.000\nsecond\n"
        )
        assert [cue.text for cue in parsed.cues] == ["first", "second"]


class TestTheBlocksThatAreNotCues:
    def test_the_header_may_have_a_title_and_lines_under_it(self) -> None:
        text = "WEBVTT - a title\nKind: captions\nLanguage: en\n\n00:01.000 --> 00:02.000\nHi\n"
        parsed = parse_vtt(text)
        assert [cue.text for cue in parsed.cues] == ["Hi"] and parsed.skipped == 0

    def test_the_header_may_be_followed_by_a_cue_with_no_empty_line_between_them(self) -> None:
        parsed = parse_vtt("WEBVTT\n00:01.000 --> 00:02.000\nHi\n")
        assert [cue.text for cue in parsed.cues] == ["Hi"] and parsed.skipped == 0

    def test_a_file_without_a_header_is_read(self) -> None:
        parsed = parse_vtt("00:01.000 --> 00:02.000\nHi\n\n00:03.000 --> 00:04.000\nThere\n")
        assert [cue.text for cue in parsed.cues] == ["Hi", "There"] and parsed.skipped == 0

    def test_a_word_webvtt_that_is_not_the_first_block_is_not_a_header(self) -> None:
        parsed = parse_vtt(vtt("00:01.000 --> 00:02.000\nHi", "WEBVTT\nnot a cue"))
        assert [cue.text for cue in parsed.cues] == ["Hi"] and parsed.skipped == 1

    def test_a_word_webvtt_that_is_the_identifier_of_a_later_cue_is_no_header(self) -> None:
        parsed = parse_vtt(
            vtt("00:01.000 --> 00:02.000\nHi", "WEBVTT\n00:03.000 --> 00:04.000\nThere")
        )
        assert [cue.text for cue in parsed.cues] == ["Hi", "There"] and parsed.skipped == 0

    def test_a_note_block_of_one_line_and_of_several_is_skipped(self) -> None:
        parsed = parse_vtt(
            vtt(
                "NOTE this is a comment",
                "NOTE\nspanning\nseveral lines\nand 00:09.000 --> 00:10.000 inside",
                "00:01.000 --> 00:02.000\nHi",
                "NOTE\tafter a tab",
            )
        )
        assert [cue.text for cue in parsed.cues] == ["Hi"] and parsed.skipped == 0

    def test_a_style_block_is_skipped(self) -> None:
        """The case that ffmpeg loses: a STYLE block before the first cue, and ffmpeg then reads
        no cue at all."""
        parsed = parse_vtt(
            vtt(
                "STYLE\n::cue {\n  color: red;\n}",
                "STYLE\n::cue(b) { font-weight: bold }",
                "00:01.000 --> 00:02.000\nHi",
            )
        )
        assert [cue.text for cue in parsed.cues] == ["Hi"] and parsed.skipped == 0

    def test_a_region_block_is_skipped(self) -> None:
        parsed = parse_vtt(
            vtt("REGION\nid:fred\nwidth:40%\nlines:3", "00:01.000 --> 00:02.000 region:fred\nHi")
        )
        assert [cue.text for cue in parsed.cues] == ["Hi"] and parsed.skipped == 0

    def test_a_block_with_no_timing_line_is_counted(self) -> None:
        parsed = parse_vtt(vtt("just some text", "00:01.000 --> 00:02.000\nHi", "a\nb\nc"))
        assert [cue.text for cue in parsed.cues] == ["Hi"] and parsed.skipped == 2

    @pytest.mark.parametrize(
        "identifier", ["1", "intro", "chapter 1 - the start", "00:05.000", "a-b", "NOTES"]
    )
    def test_an_identifier_is_not_read(self, identifier: str) -> None:
        parsed = parse_vtt(vtt(f"{identifier}\n00:01.000 --> 00:02.000\nHi"))
        (cue,) = parsed.cues
        assert (cue.text, cue.start) == ("Hi", 1.0) and parsed.skipped == 0

    def test_the_timing_of_the_second_line_only_counts_after_an_identifier_line(self) -> None:
        # a block of two lines with no timing line is stray; the timing line after them is a cue
        parsed = parse_vtt(vtt("id\ntext\n00:01.000 --> 00:02.000\nmore"))
        assert [cue.text for cue in parsed.cues] == ["more"] and parsed.skipped == 1

    def test_a_note_that_has_a_timing_line_second_is_still_a_note(self) -> None:
        """One line before the arrow is an identifier, and ``NOTE`` makes the block a comment."""
        parsed = parse_vtt(
            vtt("NOTE\n00:01.000 --> 00:02.000\nstill the comment", "00:03.000 --> 00:04.000\nb")
        )
        assert [cue.text for cue in parsed.cues] == ["b"] and parsed.skipped == 0

    def test_a_header_with_lines_under_it_and_a_cue_stuck_to_them(self) -> None:
        text = "WEBVTT - t\nKind: captions\nLanguage: en\n00:01.000 --> 00:02.000\nHi\n"
        parsed = parse_vtt(text)
        assert [cue.text for cue in parsed.cues] == ["Hi"] and parsed.skipped == 0

    def test_a_header_with_an_identifier_under_it_and_a_cue_stuck_to_them(self) -> None:
        parsed = parse_vtt("WEBVTT\nintro\n00:01.000 --> 00:02.000\nHi\n")
        assert [cue.text for cue in parsed.cues] == ["Hi"] and parsed.skipped == 0

    def test_only_the_first_word_of_a_block_makes_it_a_note_style_or_region(self) -> None:
        for word in ("NOTES", "STYLED", "REGIONS", "note", "Style"):
            parsed = parse_vtt(vtt(f"{word}\n00:01.000 --> 00:02.000\nHi"))
            assert [cue.text for cue in parsed.cues] == ["Hi"], word


class TestTheSettings:
    @pytest.mark.parametrize(
        "settings",
        [
            "line:0",
            "line:90% position:10%,line-left align:start",
            "position:50% align:center size:80%",
            "vertical:rl line:-1",
            "align:left",
            "align:end line:1",
            "region:fred",
            "line:0 position:0% size:20% align:right vertical:lr region:r1",
        ],
    )
    def test_the_cue_settings_are_ignored_and_the_cue_is_at_the_bottom_center(
        self, settings: str
    ) -> None:
        cue = cue_of("Hi", f"00:01.000 --> 00:03.000 {settings}")
        assert (cue.start, cue.end, cue.text, cue.alignment) == (1.0, 3.0, "Hi", 2)

    def test_settings_after_tabs_or_many_blanks(self) -> None:
        assert cue_of("Hi", "00:01.000 -->\t00:03.000\t\talign:start").end == 3.0
        assert cue_of("Hi", "  00:01.000   -->   00:03.000    line:0").end == 3.0

    def test_the_arrow_needs_no_blanks_around_it(self) -> None:
        assert cue_of("Hi", "00:01.000-->00:03.000").end == 3.0


class TestTheTags:
    @pytest.mark.parametrize(
        ("payload", "expected"),
        [
            ("<b>x</b>", [[("x", "b")]]),
            ("<i>x</i>", [[("x", "i")]]),
            ("<u>x</u>", [[("x", "u")]]),
            (
                "a <b>b</b> <i>c</i> <u>d</u>",
                [[("a ", ""), ("b", "b"), (" ", ""), ("c", "i"), (" ", ""), ("d", "u")]],
            ),
            ("<b><i>x</i></b>", [[("x", "ib")]]),
            ("<b>x<i>y</i>z</b>", [[("x", "b"), ("y", "ib"), ("z", "b")]]),
            ("<i>a\nb</i>", [[("a", "i")], [("b", "i")]]),  # kept over a line
            ("<b>never closed", [[("never closed", "b")]]),
            ("<B>x</B>", [[("x", "b")]]),  # a capital letter is tolerated
            ("<b.loud>x</b>", [[("x", "b")]]),  # with a class
            ("<i.foreign.more>x</i>", [[("x", "i")]]),
        ],
    )
    def test_bold_italic_and_underline_are_kept(self, payload: str, expected: list) -> None:
        assert flags(cue_of(payload)) == expected

    @pytest.mark.parametrize(
        ("payload", "text"),
        [
            ("<c>x</c>", "x"),
            ("<c.yellow>x</c>", "x"),
            ("<c.yellow.bg_blue>x</c>", "x"),
            ("<v Fred>x</v>", "x"),
            ("<v.loud Esme>x", "x"),
            ("<lang en-US>x</lang>", "x"),
            ("<ruby>漢<rt>kan</rt></ruby>", "漢kan"),  # the annotation is text that is kept
            ("a <00:02.000>b <00:02.500>c", "a b c"),  # time stamps
            ("a <01:00:02.000>b", "a b"),
            ('<font color="red">x</font>', "x"),  # not a tag of WebVTT: dropped, text kept
            ("<span>x</span>", "x"),
            ("<foo bar=baz>x</foo>", "x"),
        ],
    )
    def test_the_other_tags_are_dropped_and_their_text_kept(self, payload: str, text: str) -> None:
        cue = cue_of(payload)
        assert cue.text == text and flags(cue) == [[(text, "")]]

    def test_a_br_is_a_line_break_as_in_srt(self) -> None:
        assert flags(cue_of("a<br>b<br/>c")) == [[("a", "")], [("b", "")], [("c", "")]]

    @pytest.mark.parametrize(
        ("payload", "text"),
        [
            ("a < b", "a < b"),
            ("1 <3 2", "1 <3 2"),
            ("a<>b", "a<>b"),
            ("x<", "x<"),
            ("<", "<"),
            ("<b", "<b"),
            ("a <b c", "a <b c"),  # nothing closes it
            ("<1>", "<1>"),
            ("<-b>", "<-b>"),
            ("5 < 6 > 4 <- 3", "5 < 6 > 4 <- 3"),
            ("<<b>x</b>", "<x"),  # the first bracket is text, the second opens a tag
            ("<b<i>x", "<bx"),
        ],
    )
    def test_what_is_not_a_tag_stays_text(self, payload: str, text: str) -> None:
        assert cue_of(payload).text == text

    def test_a_tag_may_run_over_a_line_as_the_standard_lets_it(self) -> None:
        # ``<b`` ... ``>`` with its annotation on the next line is one start tag
        assert cue_of("a <b\nc> d").text == "a  d"


class TestTheEntities:
    @pytest.mark.parametrize(
        ("payload", "text"),
        [
            ("a &amp; b", "a & b"),
            ("&lt;done&gt;", "<done>"),
            ("a&nbsp;b", "a\u00a0b"),
            ("a&lrm;b", "a\u200eb"),
            ("a&rlm;b", "a\u200fb"),
            ("&amp;lt;", "&lt;"),  # decoded once
            ("&amp;amp;", "&amp;"),
            ("&AMP;", "&AMP;"),  # the names are lower case
            ("&quot;&apos;&#39;&copy;", "&quot;&apos;&#39;&copy;"),  # not in the standard: text
            ("a & b", "a & b"),
            ("&amp", "&amp"),
            ("&", "&"),
        ],
    )
    def test_the_six_entities_of_the_standard(self, payload: str, text: str) -> None:
        assert cue_of(payload).text == text

    def test_an_entity_is_not_a_tag_and_does_not_hide_one(self) -> None:
        assert cue_of("&lt;b&gt;x&lt;/b&gt;").text == "<b>x</b>"
        assert flags(cue_of("&lt;<b>x</b>")) == [[("<", ""), ("x", "b")]]

    def test_an_entity_in_a_styled_piece_keeps_the_style(self) -> None:
        assert flags(cue_of("<i>a &amp; b</i>")) == [[("a & b", "i")]]


class TestTheFile:
    def write(self, tmp_path: Path, data: bytes, name: str = "film.vtt") -> Path:
        path = tmp_path / name
        path.write_bytes(data)
        return path

    def test_windows_unix_and_old_mac_line_ends_read_the_same(self) -> None:
        text = vtt("00:01.000 --> 00:02.000\na\nb", "NOTE x\ny", "00:03.000 --> 00:04.000\nc")
        expected = parse_vtt(text)
        assert expected.skipped == 0 and len(expected.cues) == 2
        for end in ("\r\n", "\r"):
            assert parse_vtt(text.replace("\n", end)) == expected

    def test_a_byte_order_mark_is_not_part_of_the_header(self, tmp_path: Path) -> None:
        data = codecs.BOM_UTF8 + vtt("00:01.000 --> 00:02.000\nHé").encode("utf-8")
        parsed = read_vtt(self.write(tmp_path, data))
        assert [cue.text for cue in parsed.cues] == ["Hé"] and parsed.skipped == 0

    def test_a_mark_left_in_the_text_is_not_read_either(self) -> None:
        assert parse_vtt("\ufeff" + vtt("00:01.000 --> 00:02.000\nHi")).skipped == 0

    def test_utf16_with_its_mark(self, tmp_path: Path) -> None:
        data = codecs.BOM_UTF16_LE + vtt("00:01.000 --> 00:02.000\n日本語").encode("utf-16-le")
        assert read_vtt(self.write(tmp_path, data)).cues[0].text == "日本語"

    def test_an_old_windows_file_is_read_as_windows_1252(self, tmp_path: Path) -> None:
        data = vtt("00:01.000 --> 00:02.000\nOù êtes-vous ?").encode("cp1252")
        assert read_vtt(self.write(tmp_path, data)).cues[0].text == "Où êtes-vous ?"

    def test_a_mark_over_windows_1252_bytes_is_read_not_a_crash(self, tmp_path: Path) -> None:
        data = codecs.BOM_UTF8 + vtt("00:01.000 --> 00:02.000\nOù êtes-vous ?").encode("cp1252")
        assert read_vtt(self.write(tmp_path, data)).cues[0].text == "Où êtes-vous ?"

    def test_a_truncated_utf16_file_is_read_not_a_crash(self, tmp_path: Path) -> None:
        text = vtt("00:01.000 --> 00:02.000\n日本語").encode("utf-16-le")
        data = codecs.BOM_UTF16_LE + text + b"\x41"
        assert read_vtt(self.write(tmp_path, data)).cues[0].text.startswith("日本語")

    def test_a_file_that_cannot_be_read_says_so(self, tmp_path: Path) -> None:
        with pytest.raises(SubtitleError, match="Lecture impossible"):
            read_vtt(tmp_path / "absent.vtt")

    def test_a_file_with_text_and_no_cue_is_an_error_that_names_the_file_and_the_format(
        self, tmp_path: Path
    ) -> None:
        path = self.write(tmp_path, b"WEBVTT\n\nNOTE nothing else\n", "movie.fr.vtt")
        with pytest.raises(SubtitleError) as error:
            read_vtt(path)
        assert "movie.fr.vtt" in str(error.value) and "aucun sous-titre WebVTT lisible" in str(
            error.value
        )

    def test_a_file_that_is_not_webvtt_at_all_is_that_error_too(self, tmp_path: Path) -> None:
        path = self.write(tmp_path, b"1\n00:00:01,000 --> 00:00:02,000\nthis is SRT\n")
        # an SRT timing line with the comma of SRT and hours is read: WebVTT is tolerant
        assert read_vtt(path).cues[0].text == "this is SRT"
        path = self.write(tmp_path, b"[Script Info]\nTitle: x\n", "b.vtt")
        with pytest.raises(SubtitleError, match="aucun sous-titre WebVTT lisible"):
            read_vtt(path)

    @pytest.mark.parametrize("data", [b"", b"  \n\r\n\t ", codecs.BOM_UTF8])
    def test_an_empty_file_is_no_error_and_no_cue(self, tmp_path: Path, data: bytes) -> None:
        parsed = read_vtt(self.write(tmp_path, data))
        assert parsed.cues == () and parsed.skipped == 0

    def test_a_header_and_nothing_else_is_a_file_with_no_subtitle(self, tmp_path: Path) -> None:
        assert parse_vtt("WEBVTT\n").cues == ()
        with pytest.raises(SubtitleError, match="aucun sous-titre WebVTT lisible"):
            read_vtt(self.write(tmp_path, b"WEBVTT\n"))

    def test_the_whole_file_is_read_by_the_function_of_its_text(self, tmp_path: Path) -> None:
        text = vtt("00:01.000 --> 00:02.000\na", "00:03.000 --> 00:04.000\nb")
        assert read_vtt(self.write(tmp_path, text.encode())) == parse_vtt(text)

    def test_a_real_world_file(self) -> None:
        text = (
            "\ufeffWEBVTT - Example\n"
            "Kind: captions\n"
            "Language: en\n"
            "\n"
            "STYLE\n"
            "::cue {\n"
            "  background-image: linear-gradient(to bottom, dimgray, lightgray);\n"
            "  color: papayawhip;\n"
            "}\n"
            '/* Style blocks cannot use blank lines nor "dash dash greater than" */\n'
            "\n"
            "NOTE comment blocks can be used between style blocks.\n"
            "\n"
            "STYLE\n"
            "::cue(b) {\n"
            "  color: peachpuff;\n"
            "}\n"
            "\n"
            "00:00:00.000 --> 00:00:10.000\n"
            "- Hello <b>world</b>.\n"
            "\n"
            "NOTE style blocks cannot appear after the first cue.\n"
            "\n"
            "intro\n"
            "00:00:11.000 --> 00:00:20.000 line:90% align:start\n"
            "<v Roger Bingham>We are in New York City</v>\n"
            "<v Esme>- It&apos;s &lt;fast&gt;</v>\n"
        )
        parsed = parse_vtt(text)
        assert parsed.skipped == 0
        assert [(cue.start, cue.end) for cue in parsed.cues] == [(0.0, 10.0), (11.0, 20.0)]
        assert parsed.cues[0].text == "- Hello world."
        assert parsed.cues[1].text == "We are in New York City\n- It&apos;s <fast>"
