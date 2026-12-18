"""ASS and SSA files: a corpus of files shaped like the real ones, then odd lines and tags."""

from __future__ import annotations

import codecs
from pathlib import Path

import pytest

from bdstyler.subtitle_ass import _closing, _tags, parse_ass, read_ass
from bdstyler.subtitles import Cue, SubtitleError

STYLE_FORMAT = (
    "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
    "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, "
    "Shadow, Alignment, MarginL, MarginR, MarginV, Encoding"
)


def style(name: str, *, bold: int = 0, italic: int = 0, underline: int = 0, alignment: int = 2):
    return (
        f"Style: {name},Arial,20,&H00FFFFFF,&H000000FF,&H00000000,&H00000000,{bold},{italic},"
        f"{underline},0,100,100,0,0,1,2,2,{alignment},10,10,10,1"
    )


STYLES = "\n".join(
    [
        "[V4+ Styles]",
        STYLE_FORMAT,
        style("Default"),
        style("Top", alignment=8),
        style("Slanted", italic=-1),
        style("Heavy", bold=-1, underline=-1, alignment=3),
    ]
)
HEADER = f"[Script Info]\nScriptType: v4.00+\nPlayResX: 640\nPlayResY: 360\n\n{STYLES}\n\n"
EVENTS = (
    "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
)


def dialogue(
    text: str, start: str = "0:00:01.00", end: str = "0:00:03.00", style_name: str = "Default"
) -> str:
    return f"Dialogue: 0,{start},{end},{style_name},,0,0,0,,{text}"


def ass(*events: str, header: str = HEADER) -> str:
    return header + EVENTS + "\n".join(events) + "\n"


def one(text: str, style_name: str = "Default") -> Cue:
    """The only cue of a file made of a single dialogue line."""
    parsed = parse_ass(ass(dialogue(text, style_name=style_name)))
    assert parsed.skipped == 0, text
    (cue,) = parsed.cues
    return cue


def flags(cue: Cue) -> list[list[tuple[str, str]]]:
    """Each line of a cue as (text, flags) pieces: flags is made of i, b and u."""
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


class TestTheDialogueLines:
    def test_a_line_is_a_cue_with_its_times_and_its_text(self) -> None:
        parsed = parse_ass(ass(dialogue("Hello", "0:00:01.50", "0:00:03.25")))
        (cue,) = parsed.cues
        assert (cue.start, cue.end, cue.text, cue.alignment) == (1.5, 3.25, "Hello", 2)
        assert parsed.skipped == 0

    @pytest.mark.parametrize(
        ("clock", "seconds"),
        [
            ("0:00:01.00", 1.0),
            ("0:00:01.5", 1.5),  # one digit of fraction is a decimal one
            ("0:00:01.05", 1.05),
            ("0:00:01.123", 1.123),  # three digits: milliseconds
            ("0:00:01", 1.0),  # no fraction
            ("1:02:03.04", 3723.04),
            ("10:00:00.00", 36000.0),  # hours over 9
            ("100:00:00.00", 360000.0),  # and over 99
            ("12:34:56.78", 45296.78),
            ("0:1:2.00", 62.0),  # one-digit minutes and seconds
            (" 0:00:01.00 ", 1.0),  # blanks around
        ],
    )
    def test_the_forms_of_a_time(self, clock: str, seconds: float) -> None:
        (cue,) = parse_ass(ass(dialogue("x", clock, "9999:00:00.00"))).cues
        assert cue.start == pytest.approx(seconds)

    @pytest.mark.parametrize(
        ("start", "end"),
        [
            ("0:00:03.00", "0:00:03.00"),  # empty
            ("0:00:04.00", "0:00:03.00"),  # reversed
            ("soon", "0:00:03.00"),
            ("0:00:01.00", ""),
            ("0:60:01.00", "1:00:00.00"),  # minutes that are not
            ("0:00:61.00", "1:00:00.00"),
            ("-0:00:01.00", "0:00:03.00"),  # negative
            ("0:00:01.0000", "0:00:03.00"),  # four digits of fraction
            ("123456:00:00.00", "999999:00:00.00"),  # more hours than a time has
            ("0:00:01.00:5", "0:00:03.00"),
        ],
    )
    def test_a_time_that_is_none_makes_a_skipped_line(self, start: str, end: str) -> None:
        parsed = parse_ass(
            ass(dialogue("x", start, end), dialogue("kept", "0:00:05.00", "0:00:06.00"))
        )
        assert [cue.text for cue in parsed.cues] == ["kept"]
        assert parsed.skipped == 1

    def test_the_text_is_what_is_left_of_the_line_commas_included(self) -> None:
        assert one("Well, well, well, ...").text == "Well, well, well, ..."

    def test_the_text_may_be_empty_or_hold_nothing_to_see(self) -> None:
        parsed = parse_ass(
            ass(
                dialogue(""),
                dialogue("   "),
                dialogue("{\\i1}"),  # tags and nothing else
                dialogue("{a comment}"),
                dialogue("\\N\\N"),  # breaks only
                dialogue("\u200b"),  # a zero-width space
                dialogue("kept", "0:00:05.00", "0:00:06.00"),
            )
        )
        assert [cue.text for cue in parsed.cues] == ["kept"]
        assert parsed.skipped == 6

    def test_the_fields_come_in_the_order_the_format_line_says(self) -> None:
        text = (
            HEADER
            + "[Events]\nFormat: Start, End, Text, Style\n"  # a text that is not last: odd
            + "Dialogue: 0:00:01.00,0:00:02.00,Hello,Top\n"
        )
        # the last field takes what is left of the line, so a format whose text is not last
        # reads the style from the text's field: this is what the standard asks of the file
        parsed = parse_ass(text)
        assert parsed.cues[0].start == 1.0

    def test_the_text_is_found_where_the_format_line_puts_it(self) -> None:
        text = (
            HEADER
            + "[Events]\nFormat: Marked, Start, End, Style, Text\n"
            + "Dialogue: Marked=0,0:00:01.00,0:00:02.00,Top,Up, there\n"
        )
        (cue,) = parse_ass(text).cues
        assert (cue.text, cue.alignment) == ("Up, there", 8)

    def test_a_line_with_fewer_fields_than_the_format_is_skipped(self) -> None:
        parsed = parse_ass(ass("Dialogue: 0,0:00:01.00,0:00:03.00,Default", dialogue("ok")))
        assert [cue.text for cue in parsed.cues] == ["ok"]
        assert parsed.skipped == 1

    def test_a_format_without_the_fields_to_read_skips_every_line(self) -> None:
        text = HEADER + "[Events]\nFormat: Layer, Style, Text\nDialogue: 0,Default,Hello\n"
        parsed = parse_ass(text)
        assert parsed.cues == () and parsed.skipped == 1

    def test_without_a_format_line_the_usual_order_is_read(self) -> None:
        text = HEADER + "[Events]\n" + dialogue("Hello") + "\n"
        (cue,) = parse_ass(text).cues
        assert (cue.start, cue.end, cue.text) == (1.0, 3.0, "Hello")

    def test_comments_and_the_other_lines_of_the_events_are_not_cues(self) -> None:
        parsed = parse_ass(
            ass(
                "Comment: 0,0:00:01.00,0:00:03.00,Default,,0,0,0,,not shown",
                "; a comment",
                "!: another kind of comment",
                "Picture: 0,0:00:01.00,0:00:03.00,Default,,0,0,0,,logo.png",
                "Sound: 0,0:00:01.00,0:00:03.00,Default,,0,0,0,,x.wav",
                "",
                "   ",
                dialogue("shown"),
                "garbage",
            )
        )
        assert [cue.text for cue in parsed.cues] == ["shown"]
        assert parsed.skipped == 0  # none of these was a dialogue line

    def test_the_key_is_read_without_case_and_with_blanks(self) -> None:
        text = (
            HEADER
            + "[Events]\n  FORMAT : Start, End, Style, Text\n"
            + "  dialogue :  0:00:01.00,0:00:02.00,Default,Hi\n"
        )
        assert [cue.text for cue in parse_ass(text).cues] == ["Hi"]

    def test_the_cues_are_in_chronological_order_and_ties_keep_the_order_of_the_file(self) -> None:
        parsed = parse_ass(
            ass(
                dialogue("late", "0:00:09.00", "0:00:10.00"),
                dialogue("first of two", "0:00:05.00", "0:00:08.00"),
                dialogue("early", "0:00:01.00", "0:00:12.00"),  # overlaps the others
                dialogue("second of two", "0:00:05.00", "0:00:06.00"),
            )
        )
        assert [cue.text for cue in parsed.cues] == [
            "early",
            "first of two",
            "second of two",
            "late",
        ]


class TestTheSections:
    def test_only_the_events_section_holds_cues(self) -> None:
        text = (
            "[Script Info]\n"
            + dialogue("in the script info")
            + "\n\n"
            + "[Fonts]\nfontname: x.ttf\n"
            + dialogue("in the fonts")
            + "\n\n"
            + "[Graphics]\nfilename: y.png\n\n"
            + EVENTS
            + dialogue("kept")
            + "\n"
        )
        parsed = parse_ass(text)
        assert [cue.text for cue in parsed.cues] == ["kept"]
        assert parsed.skipped == 0

    def test_the_uuencoded_lines_of_the_embedded_fonts_are_not_looked_at(self) -> None:
        fonts = "[Fonts]\nfontname: arial_0.ttf\n" + "\n".join(
            "!" * 20 + "Dialogue: 0,0:00:01.00,0:00:02.00,x" + chr(33 + k % 60) * 20
            for k in range(50)
        )
        parsed = parse_ass(fonts + "\n\n" + ass(dialogue("kept")))
        assert [cue.text for cue in parsed.cues] == ["kept"]

    def test_the_names_of_the_sections_are_read_without_case_and_blanks(self) -> None:
        text = (
            "[ v4+ styles ]\n" + STYLE_FORMAT + "\n" + style("Top", alignment=8) + "\n\n[EVENTS]\n"
        )
        text += dialogue("Up", style_name="Top") + "\n"
        (cue,) = parse_ass(text).cues
        assert cue.alignment == 8

    def test_the_section_of_the_extended_format_is_a_styles_section(self) -> None:
        text = "[V4++ Styles]\n" + STYLE_FORMAT + "\n" + style("Top", alignment=8) + "\n\n"
        text += EVENTS + dialogue("Up", style_name="Top") + "\n"
        assert parse_ass(text).cues[0].alignment == 8

    def test_a_file_without_an_events_section_has_no_cue(self) -> None:
        assert parse_ass(HEADER).cues == ()
        assert parse_ass(HEADER + dialogue("lost") + "\n").cues == ()

    def test_a_line_before_any_section_is_not_read(self) -> None:
        text = dialogue("lost") + "\n" + ass(dialogue("kept"))
        assert [cue.text for cue in parse_ass(text).cues] == ["kept"]

    def test_two_events_sections_are_both_read(self) -> None:
        text = (
            ass(dialogue("one"))
            + "\n"
            + EVENTS
            + dialogue("two", "0:00:05.00", "0:00:06.00")
            + "\n"
        )
        assert [cue.text for cue in parse_ass(text).cues] == ["one", "two"]

    def test_a_style_defined_after_the_events_is_still_found(self) -> None:
        text = EVENTS + dialogue("Up", style_name="Late") + "\n\n[V4+ Styles]\n" + STYLE_FORMAT
        text += "\n" + style("Late", alignment=8) + "\n"
        assert parse_ass(text).cues[0].alignment == 8


class TestTheFile:
    def write(self, tmp_path: Path, data: bytes, name: str = "film.ass") -> Path:
        path = tmp_path / name
        path.write_bytes(data)
        return path

    def test_windows_unix_and_old_mac_line_ends_read_the_same(self) -> None:
        text = ass(dialogue("one"), dialogue("two", "0:00:05.00", "0:00:06.00"))
        expected = parse_ass(text)
        for end in ("\r\n", "\r"):
            assert parse_ass(text.replace("\n", end)) == expected

    def test_a_utf8_byte_order_mark_is_not_read(self, tmp_path: Path) -> None:
        data = codecs.BOM_UTF8 + ass(dialogue("Hé")).encode("utf-8")
        (cue,) = read_ass(self.write(tmp_path, data)).cues
        assert cue.text == "Hé"

    def test_a_byte_order_mark_left_in_the_text_is_not_read_either(self) -> None:
        assert parse_ass("\ufeff" + ass(dialogue("x"))).cues[0].text == "x"
        # the first line of the file is a section header that the mark must not hide
        text = "\ufeff" + EVENTS + dialogue("first") + "\n"
        assert [cue.text for cue in parse_ass(text).cues] == ["first"]

    @pytest.mark.parametrize("encoding", ["utf-16", "utf-16-le", "utf-16-be"])
    def test_utf16_with_its_mark(self, tmp_path: Path, encoding: str) -> None:
        mark = {"utf-16": b"", "utf-16-le": codecs.BOM_UTF16_LE, "utf-16-be": codecs.BOM_UTF16_BE}
        data = mark[encoding] + ass(dialogue("Hé 日本")).encode(encoding)
        (cue,) = read_ass(self.write(tmp_path, data)).cues
        assert cue.text == "Hé 日本"

    def test_an_old_windows_file_is_read_as_windows_1252(self, tmp_path: Path) -> None:
        data = ass(dialogue("Où êtes-vous ?")).encode("cp1252")
        (cue,) = read_ass(self.write(tmp_path, data)).cues
        assert cue.text == "Où êtes-vous ?"

    def test_a_mark_over_windows_1252_bytes_is_read_not_a_crash(self, tmp_path: Path) -> None:
        data = codecs.BOM_UTF8 + ass(dialogue("Où êtes-vous ?")).encode("cp1252")
        (cue,) = read_ass(self.write(tmp_path, data)).cues
        assert cue.text == "Où êtes-vous ?"

    def test_a_truncated_utf16_file_is_read_not_a_crash(self, tmp_path: Path) -> None:
        data = codecs.BOM_UTF16_BE + ass(dialogue("Hé")).encode("utf-16-be") + b"\x00"
        (cue,) = read_ass(self.write(tmp_path, data)).cues
        assert cue.text == "Hé"

    def test_a_file_that_cannot_be_read_says_so(self, tmp_path: Path) -> None:
        with pytest.raises(SubtitleError, match="Lecture impossible"):
            read_ass(tmp_path / "absent.ass")

    def test_a_file_with_text_and_no_cue_is_an_error_with_its_name(self, tmp_path: Path) -> None:
        path = self.write(tmp_path, HEADER.encode("utf-8"), "film.fr.ass")
        with pytest.raises(SubtitleError) as error:
            read_ass(path)
        assert "film.fr.ass" in str(error.value) and "aucun sous-titre ASS lisible" in str(
            error.value
        )

    def test_a_file_with_only_unreadable_dialogues_is_an_error_too(self, tmp_path: Path) -> None:
        path = self.write(tmp_path, ass(dialogue("x", "0:00:03.00", "0:00:01.00")).encode())
        with pytest.raises(SubtitleError, match="aucun sous-titre ASS lisible"):
            read_ass(path)

    @pytest.mark.parametrize("data", [b"", b"  \n\r\n\t ", codecs.BOM_UTF8])
    def test_an_empty_file_is_no_error_and_no_cue(self, tmp_path: Path, data: bytes) -> None:
        parsed = read_ass(self.write(tmp_path, data))
        assert parsed.cues == () and parsed.skipped == 0

    def test_the_whole_file_is_read_by_the_function_of_its_text(self, tmp_path: Path) -> None:
        text = ass(dialogue("one"), dialogue("two", "0:00:05.00", "0:00:06.00"))
        assert read_ass(self.write(tmp_path, text.encode())) == parse_ass(text)


class TestTheStyles:
    @pytest.mark.parametrize(
        ("name", "expected"),
        [
            ("Default", [[("x", "")]]),
            ("Slanted", [[("x", "i")]]),
            ("Heavy", [[("x", "bu")]]),
            ("slanted", [[("x", "i")]]),  # without regard to case
            ("  Slanted ", [[("x", "i")]]),
            ("*Slanted", [[("x", "i")]]),  # the star that some tools write
            ("Unknown", [[("x", "")]]),  # the Default one
        ],
    )
    def test_a_line_takes_the_font_styles_of_its_style(
        self, name: str, expected: list[list[tuple[str, str]]]
    ) -> None:
        assert flags(one("x", style_name=name)) == expected

    def test_a_style_may_be_defined_with_a_star_and_without_case(self) -> None:
        styles = "[V4+ Styles]\n" + STYLE_FORMAT + "\n" + style("*Fancy", italic=-1) + "\n\n"
        (cue,) = parse_ass(ass(dialogue("x", style_name="fancy"), header=styles)).cues
        assert flags(cue) == [[("x", "i")]]

    def test_a_style_that_does_not_exist_falls_back_to_the_default_one_of_the_file(self) -> None:
        styles = "[V4+ Styles]\n" + STYLE_FORMAT + "\n" + style("Default", bold=-1) + "\n\n"
        (cue,) = parse_ass(ass(dialogue("x", style_name="Nowhere"), header=styles)).cues
        assert flags(cue) == [[("x", "b")]]

    def test_a_file_without_styles_has_plain_bottom_text(self) -> None:
        (cue,) = parse_ass(EVENTS + dialogue("x", style_name="Any") + "\n").cues
        assert (flags(cue), cue.alignment) == ([[("x", "")]], 2)

    def test_the_last_definition_of_a_style_wins(self) -> None:
        styles = "[V4+ Styles]\n" + STYLE_FORMAT + "\n" + style("A") + "\n" + style("A", italic=-1)
        (cue,) = parse_ass(ass(dialogue("x", style_name="A"), header=styles + "\n\n")).cues
        assert flags(cue) == [[("x", "i")]]

    @pytest.mark.parametrize("value", ["-1", "1", "700", " -1 "])
    def test_what_a_style_takes_for_true(self, value: str) -> None:
        line = style("S").replace(",0,0,0,0,100", f",{value},0,0,0,100", 1)
        styles = "[V4+ Styles]\n" + STYLE_FORMAT + "\n" + line + "\n\n"
        (cue,) = parse_ass(ass(dialogue("x", style_name="S"), header=styles)).cues
        assert flags(cue) == [[("x", "b")]]

    @pytest.mark.parametrize(
        ("value", "expected"), [(n, n) for n in range(1, 10)] + [(0, 2), (10, 2), (-3, 2)]
    )
    def test_the_alignment_of_an_ass_style_is_the_numeric_keypad(
        self, value: int, expected: int
    ) -> None:
        styles = "[V4+ Styles]\n" + STYLE_FORMAT + "\n" + style("S", alignment=value) + "\n\n"
        (cue,) = parse_ass(ass(dialogue("x", style_name="S"), header=styles)).cues
        assert cue.alignment == expected

    def test_a_style_without_a_number_for_its_alignment_is_at_the_bottom(self) -> None:
        line = style("S").replace(",1,2,2,2,10,10,10,1", ",1,2,2,top,10,10,10,1")
        styles = "[V4+ Styles]\n" + STYLE_FORMAT + "\n" + line + "\n\n"
        (cue,) = parse_ass(ass(dialogue("x", style_name="S"), header=styles)).cues
        assert cue.alignment == 2

    def test_a_style_line_with_too_few_fields_is_ignored(self) -> None:
        styles = "[V4+ Styles]\n" + STYLE_FORMAT + "\nStyle: Short,Arial\n\n"
        (cue,) = parse_ass(ass(dialogue("x", style_name="Short"), header=styles)).cues
        assert flags(cue) == [[("x", "")]]

    def test_the_style_format_may_list_the_fields_in_another_order(self) -> None:
        styles = "[V4+ Styles]\nFormat: Alignment, Italic, Name\nStyle: 8,-1,Odd\n\n"
        (cue,) = parse_ass(ass(dialogue("x", style_name="Odd"), header=styles)).cues
        assert (flags(cue), cue.alignment) == ([[("x", "i")]], 8)


SSA_STYLES = """[Script Info]
ScriptType: v4.00

[V4 Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, TertiaryColour, BackColour, \
Bold, Italic, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, AlphaLevel, \
Encoding
Style: Default,Arial,20,16777215,65535,0,0,0,0,1,2,1,2,10,10,10,0,0
Style: TopLeft,Arial,20,255,65535,0,0,-1,-1,1,2,1,5,10,10,10,0,0
Style: TopCenter,Arial,20,255,65535,0,0,0,0,1,2,1,6,10,10,10,0,0
Style: TopRight,Arial,20,255,65535,0,0,0,0,1,2,1,7,10,10,10,0,0
Style: MidLeft,Arial,20,255,65535,0,0,0,0,1,2,1,9,10,10,10,0,0
Style: MidCenter,Arial,20,255,65535,0,0,0,0,1,2,1,10,10,10,10,0,0
Style: MidRight,Arial,20,255,65535,0,0,0,0,1,2,1,11,10,10,10,0,0
Style: BottomLeft,Arial,20,255,65535,0,0,0,0,1,2,1,1,10,10,10,0,0
Style: BottomRight,Arial,20,255,65535,0,0,0,0,1,2,1,3,10,10,10,0,0
Style: Broken,Arial,20,255,65535,0,0,0,0,1,2,1,4,10,10,10,0,0
Style: Blank,Arial,20,255,65535,0,0,0,0,1,2,1,,10,10,10,0,0
Style: Words,Arial,20,255,65535,0,0,0,0,1,2,1,top,10,10,10,0,0

[Events]
Format: Marked, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


class TestSsa:
    def read(self, style_name: str, text: str = "x") -> Cue:
        line = f"Dialogue: Marked=0,0:00:01.00,0:00:03.00,{style_name},,0,0,0,,{text}"
        (cue,) = parse_ass(SSA_STYLES + line + "\n").cues
        return cue

    @pytest.mark.parametrize(
        ("name", "keypad"),
        [
            ("Default", 2),
            ("BottomLeft", 1),
            ("BottomRight", 3),
            ("TopLeft", 7),
            ("TopCenter", 8),
            ("TopRight", 9),
            ("MidLeft", 4),
            ("MidCenter", 5),
            ("MidRight", 6),
            ("Broken", 2),  # 4 is no alignment of SSA
            ("Blank", 2),  # nothing is no alignment either: the bottom centre
            ("Words", 2),  # nor is a word
        ],
    )
    def test_the_alignments_of_ssa_are_not_those_of_the_keypad(
        self, name: str, keypad: int
    ) -> None:
        assert self.read(name).alignment == keypad

    def test_the_marked_field_and_the_decimal_colors_are_no_trouble(self) -> None:
        cue = self.read("TopLeft", "text")
        assert (cue.text, cue.start, cue.end) == ("text", 1.0, 3.0)
        assert flags(cue) == [[("text", "ib")]]

    @pytest.mark.parametrize(
        ("code", "keypad"),
        [(1, 1), (2, 2), (3, 3), (5, 7), (6, 8), (7, 9), (9, 4), (10, 5), (11, 6)],
    )
    def test_the_a_tag_is_the_alignment_of_ssa(self, code: int, keypad: int) -> None:
        assert self.read("Default", f"{{\\a{code}}}x").alignment == keypad

    @pytest.mark.parametrize("code", [0, 4, 8, 12, 99, -1])
    def test_an_a_tag_that_is_no_alignment_changes_nothing(self, code: int) -> None:
        assert self.read("TopLeft", f"{{\\a{code}}}x").alignment == 7

    def test_an_ass_file_is_not_read_with_the_codes_of_ssa(self) -> None:
        styles = "[V4+ Styles]\n" + STYLE_FORMAT + "\n" + style("S", alignment=6) + "\n\n"
        (cue,) = parse_ass(ass(dialogue("x", style_name="S"), header=styles)).cues
        assert cue.alignment == 6  # middle right on the keypad

    def test_a_script_type_does_not_decide_it_the_name_of_the_section_does(self) -> None:
        text = SSA_STYLES.replace("ScriptType: v4.00", "ScriptType: v4.00+")
        line = "Dialogue: Marked=0,0:00:01.00,0:00:03.00,TopCenter,,0,0,0,,x\n"
        assert parse_ass(text + line).cues[0].alignment == 8


class TestTheOverrideTags:
    @pytest.mark.parametrize(
        ("text", "expected"),
        [
            ("{\\i1}x{\\i0}y", [[("x", "i"), ("y", "")]]),
            ("{\\b1}x{\\b0}y", [[("x", "b"), ("y", "")]]),
            ("{\\u1}x{\\u0}y", [[("x", "u"), ("y", "")]]),
            ("{\\i1\\b1\\u1}x", [[("x", "ibu")]]),  # several tags in a block
            ("{\\i1}{\\b1}x", [[("x", "ib")]]),  # in several blocks
            ("Hel{\\i1}lo{\\i0}", [[("Hel", ""), ("lo", "i")]]),  # in the middle of a word
            ("{\\i1}x", [[("x", "i")]]),  # never closed: to the end of the line
            ("{\\i1}a\\Nb", [[("a", "i")], [("b", "i")]]),  # kept over a break
            ("{\\i2}x", [[("x", "i")]]),  # any number but 0
            ("{\\i}x", [[("x", "")]]),  # no number: the style's
            ("{\\i1}a{\\i}b", [[("a", "i"), ("b", "")]]),  # the style's, not the one before
            ("{\\u1}a{\\u}b", [[("a", "u"), ("b", "")]]),
            ("{\\ix}x", [[("x", "")]]),  # not a number: nothing changes
            ("{\\i 1}x", [[("x", "i")]]),
        ],
    )
    def test_italic_bold_and_underline(self, text: str, expected: list) -> None:
        assert flags(one(text)) == expected

    @pytest.mark.parametrize(
        ("tag", "bold"),
        [
            ("\\b1", True),
            ("\\b0", False),
            ("\\b700", True),
            ("\\b600", True),
            ("\\b900", True),
            ("\\b100", False),  # a weight under 600
            ("\\b400", False),
            ("\\b599", False),
            ("\\b2", False),  # neither a boolean nor a weight: nothing changes
            ("\\b", False),  # the style's, which is not bold
            ("\\bx", False),
        ],
    )
    def test_the_weights_of_bold(self, tag: str, bold: bool) -> None:
        assert flags(one("{" + tag + "}x")) == [[("x", "b" if bold else "")]]

    @pytest.mark.parametrize("tag", ["\\b!", "\\b-", "\\b.5", "\\b%", "\\b+"])
    def test_an_argument_that_is_no_number_changes_nothing_whatever_was_on(self, tag: str) -> None:
        assert flags(one("{" + tag + "}x")) == [[("x", "")]]
        assert flags(one("{\\b1}a{" + tag + "}b")) == [[("ab", "b")]]
        assert flags(one("{\\b0}a{" + tag + "}b", "Heavy")) == [[("ab", "u")]]

    def test_a_weight_is_told_from_the_one_just_under_it_whatever_was_on(self) -> None:
        # 99 is neither a boolean nor a weight: nothing changes; 100 is a weight, and a light one
        assert flags(one("{\\b1}a{\\b99}b{\\b100}c{\\b1}d{\\b599}e")) == [
            [("ab", "b"), ("c", ""), ("d", "b"), ("e", "")]
        ]

    @pytest.mark.parametrize(
        ("text", "shown"), [("a{}b", "ab"), ("{}a", "a"), ("a{}", "a"), ("a{}{}b", "ab")]
    )
    def test_an_empty_override_block_is_nothing(self, text: str, shown: str) -> None:
        parsed = parse_ass(ass(dialogue(text)))
        assert [cue.text for cue in parsed.cues] == [shown] and parsed.skipped == 0

    @pytest.mark.parametrize("text", ["{}", "{}{}", "{} {}"])
    def test_a_line_of_nothing_but_empty_blocks_has_no_text_to_show(self, text: str) -> None:
        parsed = parse_ass(ass(dialogue(text)))
        assert parsed.cues == () and parsed.skipped == 1

    def test_a_bold_style_loses_it_with_b0_and_gets_it_back_with_a_bare_b_or_a_heavy_weight(
        self,
    ) -> None:
        cue = one("{\\b0}a{\\b}b{\\b400}c{\\b2}d", "Heavy")
        # 400 is a weight under 600, which is not bold; 2 is neither a boolean nor a weight
        assert flags(cue) == [[("a", "u"), ("b", "bu"), ("cd", "u")]]

    def test_a_style_font_style_is_turned_off_by_a_tag_and_back_on_by_r(self) -> None:
        cue = one("{\\i0}a{\\r}b", "Slanted")
        assert flags(cue) == [[("a", ""), ("b", "i")]]

    def test_r_gives_back_the_style_of_the_line_and_rname_the_style_of_that_name(self) -> None:
        cue = one("{\\i1\\b1}a{\\r}b{\\rSlanted}c{\\rHeavy}d{\\r}e", "Default")
        assert flags(cue) == [[("a", "ib"), ("b", ""), ("c", "i"), ("d", "bu"), ("e", "")]]

    def test_r_with_a_style_that_does_not_exist_gives_back_the_style_of_the_line(self) -> None:
        assert flags(one("{\\i0}a{\\rNowhere}b", "Slanted")) == [[("a", ""), ("b", "i")]]
        assert flags(one("{\\b1}a{\\rNowhere}b", "Default")) == [[("a", "b"), ("b", "")]]

    def test_r_followed_by_digits_names_a_style_with_digits(self) -> None:
        styles = "[V4+ Styles]\n" + STYLE_FORMAT + "\n" + style("Alt2", italic=-1) + "\n\n"
        (cue,) = parse_ass(ass(dialogue("{\\rAlt2}x"), header=styles)).cues
        assert flags(cue) == [[("x", "i")]]

    def test_r_does_not_undo_an_alignment(self) -> None:
        assert one("{\\an8}a{\\r}b").alignment == 8

    def test_a_tag_in_a_block_that_has_other_things_in_it(self) -> None:
        assert flags(one("{a note \\i1 another note}x")) == [[("x", "i")]]
        assert flags(one("{\\fnArial Black\\fs30\\i1\\bord2}x")) == [[("x", "i")]]

    def test_the_tags_that_are_not_read_leave_the_text_alone(self) -> None:
        cue = one(
            "{\\pos(100,50)\\fad(200,300)\\move(0,0,100,100)\\clip(0,0,50,50)\\org(5,5)}"
            "{\\k20}ka{\\kf30}ra{\\ko10}o{\\K5}ke{\\blur2\\be1\\shad3\\fscx90\\frz10\\q2}!"
        )
        assert cue.text == "karaoke!" and flags(cue) == [[("karaoke!", "")]]

    def test_what_is_inside_parentheses_is_one_argument_and_is_not_read(self) -> None:
        """A ``\\t`` animation holds tags of its own: they are not tags of the line."""
        assert flags(one("{\\t(0,500,\\i1\\b1)}x")) == [[("x", "")]]
        assert flags(one("{\\t(\\i1)\\u1}x")) == [[("x", "u")]]  # what follows is read
        assert flags(one("{\\t(0,100,\\fs30\\t(\\i1))\\b1}x")) == [[("x", "b")]]  # nested

    def test_an_alignment_tag_in_parentheses_is_not_read(self) -> None:
        assert one("{\\t(\\an8)}x").alignment == 2

    def test_a_tag_name_is_read_whole(self) -> None:
        """\\bord, \\blur, \\be, \\iclip, \\alpha, \\u... are not \\b, \\i, \\a, \\u."""
        assert flags(one("{\\bord3\\blur1\\be1\\iclip(0,0,1,1)\\alpha&H80&\\shad2}x")) == [
            [("x", "")]
        ]
        assert one("{\\alpha&H80&\\pos(1,2)\\fax1}x").alignment == 2

    def test_a_numbered_tag_is_read_whole_too(self) -> None:
        assert flags(one("{\\1c&HFF&\\3c&H0&\\4a&H80&\\2a&H1&\\i1}x")) == [[("x", "i")]]


class TestTheAlignmentTags:
    @pytest.mark.parametrize("number", range(1, 10))
    def test_an_sets_the_alignment_of_the_whole_cue(self, number: int) -> None:
        assert one(f"{{\\an{number}}}x").alignment == number
        assert one(f"before {{\\an{number}}}x").alignment == number
        assert one(f"x{{\\an{number}}}").alignment == number

    def test_it_replaces_the_alignment_of_the_style(self) -> None:
        assert one("{\\an2}x", "Top").alignment == 2
        assert one("x", "Top").alignment == 8

    def test_the_first_one_of_a_line_wins(self) -> None:
        assert one("{\\an8}a{\\an1}b").alignment == 8
        assert one("{\\an8\\an1}x").alignment == 8
        assert one("{\\an7}a{\\a2}b").alignment == 7  # a and an share the rule
        assert one("{\\a6}a{\\an1}b").alignment == 8

    @pytest.mark.parametrize("value", ["0", "10", "99", "x", ""])
    def test_a_number_out_of_range_is_not_an_alignment_and_does_not_count_as_the_first(
        self, value: str
    ) -> None:
        assert one(f"{{\\an{value}}}x").alignment == 2
        assert one(f"{{\\an{value}\\an9}}x").alignment == 9
        assert one(f"{{\\an{value}}}x", "Top").alignment == 8

    def test_each_line_of_the_file_has_its_own(self) -> None:
        parsed = parse_ass(
            ass(
                dialogue("{\\an8}up", "0:00:01.00", "0:00:02.00"),
                dialogue("down", "0:00:03.00", "0:00:04.00"),
            )
        )
        assert [cue.alignment for cue in parsed.cues] == [8, 2]


class TestTheTextOfALine:
    def test_the_breaks_and_the_no_break_space(self) -> None:
        cue = one("a\\Nb\\nc\\hd")
        assert [line[0].text for line in cue.lines] == ["a", "b", "c\u00a0d"]
        assert cue.text == "a\nb\nc\u00a0d"

    def test_a_break_next_to_a_tag(self) -> None:
        assert flags(one("{\\i1}a\\N{\\i0}b")) == [[("a", "i")], [("b", "")]]

    def test_a_backslash_that_is_no_escape_stays(self) -> None:
        assert one("a\\xb\\").text == "a\\xb\\"

    def test_blanks_at_the_ends_of_a_line_are_removed_and_the_inner_ones_kept(self) -> None:
        cue = one("  a   b  \\N  c  ")
        assert [line[0].text for line in cue.lines] == ["a   b", "c"]

    def test_an_empty_line_between_two_breaks_is_not_a_line(self) -> None:
        assert one("a\\N\\Nb").text == "a\nb"

    def test_neighbouring_pieces_of_a_style_are_one_piece(self) -> None:
        assert flags(one("a{\\fs20}b{\\c&H0000FF&}c{\\i1}d{\\i0}e")) == [
            [("abc", ""), ("d", "i"), ("e", "")]
        ]

    def test_braces_that_nothing_closes_are_text(self) -> None:
        assert one("a { b").text == "a { b"
        assert one("a {\\i1 b").text == "a {\\i1 b"
        assert one("a } b").text == "a } b"
        assert flags(one("{\\i1}a { b")) == [[("a { b", "i")]]

    def test_an_opening_brace_inside_a_block_does_not_open_another(self) -> None:
        # libass finds the closing brace from the first opening one
        assert one("a{b{\\i1}c").text == "ac"
        assert flags(one("a{b{\\i1}c")) == [[("a", ""), ("c", "i")]]

    def test_angle_brackets_are_text_not_tags(self) -> None:
        assert flags(one("<i>a</i> and <b>b</b>")) == [[("<i>a</i> and <b>b</b>", "")]]

    def test_unicode_is_kept(self) -> None:
        assert one("日本語 — Ünïcödé ♪").text == "日本語 — Ünïcödé ♪"


class TestDrawings:
    def test_the_text_of_a_drawing_is_not_shown(self) -> None:
        cue = one("{\\p1}m 0 0 l 100 0 100 100{\\p0}Visible")
        assert cue.text == "Visible"

    def test_a_cue_made_of_a_drawing_only_is_skipped_and_counted(self) -> None:
        parsed = parse_ass(
            ass(
                dialogue("{\\p1}m 0 0 l 100 0 100 100{\\p0}"),
                dialogue("{\\p2}m 0 0 b 1 1 2 2 3 3", "0:00:04.00", "0:00:05.00"),  # never closed
                dialogue("shown", "0:00:06.00", "0:00:07.00"),
            )
        )
        assert [cue.text for cue in parsed.cues] == ["shown"]
        assert parsed.skipped == 2

    @pytest.mark.parametrize(
        ("text", "shown"),
        [
            ("a{\\p1}drawing{\\p0}b", "ab"),
            ("a{\\p4}drawing{\\p0}b", "ab"),
            ("a{\\p1}drawing{\\p}b", "ab"),  # no number: off
            ("a{\\p1}drawing{\\p0}b{\\p1}more{\\p0}c", "abc"),
            ("{\\p0}a", "a"),
            ("{\\p1}x{\\p1}y{\\p0}z", "z"),
            ("a{\\p1}x{\\i1}y{\\p0}b", "ab"),  # other tags inside a drawing do not end it
        ],
    )
    def test_a_drawing_goes_from_p_with_a_number_to_p0(self, text: str, shown: str) -> None:
        assert one(text).text == shown

    def test_a_break_inside_a_drawing_is_not_a_break(self) -> None:
        assert one("a{\\p1}m 0 0\\N l 1 1{\\p0}b").text == "ab"

    def test_a_position_or_a_pbo_tag_is_not_a_drawing_tag(self) -> None:
        assert one("{\\pos(1,2)\\pbo-5}text").text == "text"


class TestTheHelpers:
    def test_tags_come_as_name_and_argument(self) -> None:
        assert list(_tags("\\i1\\b700\\an8\\fnArial Black\\pos(10,20)\\r")) == [
            ("i", "1"),
            ("b", "700"),
            ("an", "8"),
            ("fnArial", " Black"),
            ("pos", "10,20"),
            ("r", ""),
        ]

    def test_a_parenthesis_is_one_argument_whatever_it_holds(self) -> None:
        assert list(_tags("\\t(0,100,\\i1\\t(\\b1))\\u1")) == [
            ("t", "0,100,\\i1\\t(\\b1)"),
            ("u", "1"),
        ]

    def test_colour_tags_have_the_number_in_their_name(self) -> None:
        assert list(_tags("\\1c&HFF&\\3a&H80&\\c&H0&")) == [
            ("1c", "&HFF&"),
            ("3a", "&H80&"),
            ("c", "&H0&"),
        ]

    @pytest.mark.parametrize("block", ["", "no tag", "\\", "\\\\\\", "\\1", "\\ 5", "a\\"])
    def test_a_block_with_no_tag_gives_none(self, block: str) -> None:
        assert list(_tags(block)) == []

    def test_an_unclosed_parenthesis_goes_to_the_end_of_the_block(self) -> None:
        assert list(_tags("\\t(\\i1\\b1")) == [("t", "\\i1\\b1")]
        assert _closing("(((", 0) == 3 and _closing("(a)b", 0) == 2 and _closing("((a)", 0) == 4
