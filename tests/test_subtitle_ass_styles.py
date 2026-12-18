"""The colors and the places of an ASS or SSA file, for a track that keeps its styles (release
1.5.0, EXPERIMENTAL): ``parse_ass(text, keep_styles=True)`` and the readers of numbers behind it.
"""

from __future__ import annotations

import pytest

from bdstyler.subtitle_ass import parse_ass
from bdstyler.subtitle_ass_styles import MAX_RESOLUTION, parse_color, place_of, play_resolution
from bdstyler.subtitle_layout import Place
from bdstyler.subtitles import Cue

from .test_subtitle_ass import STYLE_FORMAT

WHITE = "&H00FFFFFF"


def style(
    name: str,
    *,
    color: str = WHITE,
    alignment: int = 2,
    margins: tuple[int, int, int] = (10, 10, 10),
    bold: int = 0,
) -> str:
    left, right, vertical = margins
    return (
        f"Style: {name},Arial,20,{color},&H000000FF,&H00000000,&H00000000,{bold},0,0,0,100,100,"
        f"0,0,1,2,2,{alignment},{left},{right},{vertical},1"
    )


def script(
    *events: str,
    styles: tuple[str, ...] = (),
    resolution: tuple[str, str] | None = ("640", "360"),
    info: str = "",
) -> str:
    """A file: the picture of the script (``None`` leaves a line out), the styles (Default is white
    at the bottom, with margins of 10) and the ``Dialogue:`` lines."""
    header = ["[Script Info]", "ScriptType: v4.00+"]
    if resolution is not None and resolution[0]:
        header.append(f"PlayResX: {resolution[0]}")
    if resolution is not None and resolution[1]:
        header.append(f"PlayResY: {resolution[1]}")
    header += [info] if info else []
    return "\n".join(
        [
            *header,
            "",
            "[V4+ Styles]",
            STYLE_FORMAT,
            style("Default"),
            *styles,
            "",
            "[Events]",
            "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
            *events,
            "",
        ]
    )


def line(
    text: str,
    style_name: str = "Default",
    margins: tuple[int, int, int] = (0, 0, 0),
    start: str = "0:00:01.00",
) -> str:
    left, right, vertical = margins
    return f"Dialogue: 0,{start},0:00:03.00,{style_name},,{left},{right},{vertical},,{text}"


def only(text: str, **parts: object) -> Cue:
    (cue,) = parse_ass(script(line(text), **parts), keep_styles=True).cues  # type: ignore[arg-type]
    return cue


def colors(cue: Cue) -> list[list[tuple[str, str | None]]]:
    return [[(span.text, span.color) for span in row] for row in cue.lines]


class TestParseColor:
    @pytest.mark.parametrize(
        ("text", "expected"),
        [
            ("&H0000FF&", "#FF0000"),  # BGR: red
            ("&H00FF00&", "#00FF00"),
            ("&HFF0000&", "#0000FF"),
            ("&H00FFFF&", "#FFFF00"),
            ("&H123456&", "#563412"),
            ("&H00123456", "#563412"),  # an ASS style: AABBGGRR, the alpha dropped
            ("&H80123456", "#563412"),  # a half translucent one: the same letters, opaque
            ("&HFF123456&", "#563412"),
            ("&HFF&", "#FF0000"),  # a short form: the low bytes
            ("&HFFFF&", "#FFFF00"),
            ("&H0&", "#000000"),
            ("&h0000ff&", "#FF0000"),  # no case
            ("&H0000FF", "#FF0000"),  # no closing ampersand
            ("H0000FF&", "#FF0000"),  # no opening one
            ("H0000FF", "#FF0000"),
            ("  &H0000FF&  ", "#FF0000"),
            ("16777215", "#FFFFFF"),  # SSA: a decimal number, the same bytes
            ("65535", "#FFFF00"),
            ("255", "#FF0000"),
            ("0", "#000000"),
            ("-1", "#FFFFFF"),  # a signed 32-bit number, as some SSA files write it
            ("-16777216", "#000000"),
        ],
    )
    def test_the_forms_of_a_color(self, text: str, expected: str) -> None:
        assert parse_color(text) == expected

    @pytest.mark.parametrize(
        "text",
        [
            "",
            " ",
            "&",
            "&H",
            "&H&",
            "&HGG0000&",
            "red",
            "&H000000000&",
            "0xFF",
            "1_0",
            "12.5",
            "--1",
        ],
    )
    def test_what_is_no_color_is_none(self, text: str) -> None:
        assert parse_color(text) is None

    def test_a_number_with_too_many_digits_is_none_not_an_overflow(self) -> None:
        assert parse_color("9" * 40) is None
        assert parse_color("&H" + "F" * 40 + "&") is None


class TestPlayResolution:
    @pytest.mark.parametrize(
        ("x", "y", "expected"),
        [
            ("640", "360", (640, 360)),
            ("1920", "1080", (1920, 1080)),
            (None, None, (384, 288)),
            ("1280", None, (1280, 1024)),  # the two exceptions of libass
            ("640", None, (640, 480)),
            ("1920", None, (1920, 1440)),
            (None, "1024", (1280, 1024)),
            (None, "480", (640, 480)),
            (None, "1080", (1440, 1080)),
        ],
    )
    def test_the_rules_of_libass(self, x: str | None, y: str | None, expected: tuple[int, int]):
        assert play_resolution(x, y) == expected

    @pytest.mark.parametrize(
        "bad",
        ["0", "-5", "abc", "", " ", str(MAX_RESOLUTION + 1), "99999999999999", "NaN"],
    )
    def test_a_value_that_is_no_picture_is_a_missing_one(self, bad: str) -> None:
        assert play_resolution(bad, bad) == (384, 288)
        assert play_resolution("640", bad) == (640, 480)
        assert play_resolution(bad, "480") == (640, 480)

    def test_the_tiniest_script_has_a_picture(self) -> None:
        assert play_resolution("1", None) == (1, 1)
        assert play_resolution(None, "1") == (1, 1)

    def test_a_value_with_something_after_the_number_is_the_number(self) -> None:
        assert play_resolution("640 ; a comment", "360px") == (640, 360)

    def test_the_largest_that_is_believed_is_believed(self) -> None:
        assert play_resolution(str(MAX_RESOLUTION), "10") == (MAX_RESOLUTION, 10)


class TestPlaceOf:
    def test_margins_and_a_point_are_shares_of_the_picture_of_the_script(self) -> None:
        place = place_of((64, 32, 36), (320.0, 90.0), (640, 360))
        assert place == Place(0.1, 0.05, 0.1, (0.5, 0.25))

    def test_no_point_is_no_point(self) -> None:
        assert place_of((0, 0, 0), None, (640, 360)).point is None

    def test_a_negative_margin_is_none(self) -> None:
        assert place_of((-5, -6, -7), None, (640, 360)) == Place(0, 0, 0)


class TestTheColorOfTheText:
    def test_the_color_of_the_style_is_the_color_of_the_text(self) -> None:
        assert colors(only("x")) == [[("x", "#FFFFFF")]]
        (cue,) = parse_ass(
            script(line("yellow", "Y"), styles=(style("Y", color="&H0000FFFF"),)),
            keep_styles=True,
        ).cues
        assert colors(cue) == [[("yellow", "#FFFF00")]]

    def test_every_piece_carries_a_color_when_the_styles_are_kept(self) -> None:
        cue = only("a {\\i1}b{\\i0} {\\c&H0000FF&}c")
        assert all(span.color is not None for row in cue.lines for span in row)

    @pytest.mark.parametrize("tag", ["c", "1c"])
    def test_a_color_tag_colors_what_follows(self, tag: str) -> None:
        cue = only(f"a{{\\{tag}&H0000FF&}}b{{\\{tag}&H00FF00&}}c")
        assert colors(cue) == [[("a", "#FFFFFF"), ("b", "#FF0000"), ("c", "#00FF00")]]

    def test_a_color_carries_across_the_lines_of_a_cue(self) -> None:
        cue = only("{\\c&H0000FF&}one\\Ntwo\\Nthree")
        assert colors(cue) == [[("one", "#FF0000")], [("two", "#FF0000")], [("three", "#FF0000")]]

    def test_a_tag_with_no_color_gives_back_that_of_the_style(self) -> None:
        styles = (style("Y", color="&H0000FFFF"),)
        (cue,) = parse_ass(
            script(line("{\\c&H0000FF&}a{\\c}b", "Y"), styles=styles), keep_styles=True
        ).cues
        assert colors(cue) == [[("a", "#FF0000"), ("b", "#FFFF00")]]

    def test_r_gives_back_the_color_of_the_style_and_rname_that_of_a_style(self) -> None:
        styles = (style("Y", color="&H0000FFFF"), style("G", color="&H0000FF00"))
        text = "{\\c&H0000FF&}a{\\r}b{\\c&H0000FF&}c{\\rG}d{\\rNoSuch}e"
        (cue,) = parse_ass(script(line(text, "Y"), styles=styles), keep_styles=True).cues
        assert colors(cue) == [
            [
                ("a", "#FF0000"),
                ("b", "#FFFF00"),
                ("c", "#FF0000"),
                ("d", "#00FF00"),
                ("e", "#FFFF00"),
            ]
        ]

    def test_a_color_that_is_none_is_ignored_and_not_fatal(self) -> None:
        cue = only("a{\\c&H0000FF&}b{\\c&HZZ&}c{\\cxyz}d")
        assert colors(cue) == [[("a", "#FFFFFF"), ("bcd", "#FF0000")]]

    def test_the_alpha_is_ignored(self) -> None:
        cue = only("a{\\c&H0000FF&\\1a&H80&\\alpha&HFF&}b")
        assert colors(cue) == [[("a", "#FFFFFF"), ("b", "#FF0000")]]
        (cue,) = parse_ass(
            script(line("t", "T"), styles=(style("T", color="&HC00000FF"),)), keep_styles=True
        ).cues
        assert colors(cue) == [[("t", "#FF0000")]]

    def test_the_colors_of_the_outline_and_the_shadow_are_not_the_text(self) -> None:
        cue = only("a{\\3c&H0000FF&}b{\\4c&H00FF00&}c{\\2c&HFF0000&}d")
        assert colors(cue) == [[("abcd", "#FFFFFF")]]

    def test_a_color_in_an_animation_is_not_the_color_of_the_line(self) -> None:
        cue = only("{\\t(0,500,\\c&H0000FF&)}a{\\fad(100,100)}b")
        assert colors(cue) == [[("ab", "#FFFFFF")]]

    def test_two_pieces_of_one_color_and_one_font_style_are_one_piece(self) -> None:
        cue = only("a{\\c&H0000FF&}b{\\c&H0000FF&}c")
        assert colors(cue) == [[("a", "#FFFFFF"), ("bc", "#FF0000")]]

    def test_a_style_whose_color_cannot_be_read_is_white(self) -> None:
        (cue,) = parse_ass(
            script(line("t", "Odd"), styles=(style("Odd", color="&Hxyz"),)), keep_styles=True
        ).cues
        assert colors(cue) == [[("t", "#FFFFFF")]]

    def test_a_style_with_a_decimal_color_as_an_ssa_file_writes_it(self) -> None:
        (cue,) = parse_ass(
            script(line("t", "Dec"), styles=(style("Dec", color="65535"),)), keep_styles=True
        ).cues
        assert colors(cue) == [[("t", "#FFFF00")]]

    def test_a_color_is_read_for_an_ssa_file(self) -> None:
        ssa = (
            "[Script Info]\nPlayResX: 640\nPlayResY: 360\n\n[V4 Styles]\n"
            "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, TertiaryColour, "
            "BackColour, Bold, Italic, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, "
            "MarginV, AlphaLevel, Encoding\n"
            "Style: Default,Arial,20,65535,255,0,0,0,0,1,2,1,6,30,40,50,0,0\n\n[Events]\n"
            "Format: Marked, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
            "Dialogue: Marked=0,0:00:01.00,0:00:02.00,Default,,0,0,0,,{\\c&HFF&}red{\\c} yellow\n"
        )
        (cue,) = parse_ass(ssa, keep_styles=True).cues
        assert colors(cue) == [[("red", "#FF0000"), (" yellow", "#FFFF00")]]
        assert cue.alignment == 8  # SSA 6: top center
        assert cue.place == Place(30 / 640, 40 / 640, 50 / 360)

    def test_without_keeping_the_styles_there_is_no_color(self) -> None:
        text = script(line("{\\c&H0000FF&}a{\\pos(10,10)}b"))
        (cue,) = parse_ass(text).cues
        assert cue.place is None and all(s.color is None for row in cue.lines for s in row)


class TestThePlaceOfACue:
    def test_the_margins_of_the_style_are_the_place(self) -> None:
        styles = (style("M", margins=(64, 32, 36)),)
        (cue,) = parse_ass(script(line("t", "M"), styles=styles), keep_styles=True).cues
        assert cue.place == Place(64 / 640, 32 / 640, 36 / 360)

    def test_a_margin_of_the_line_that_is_not_zero_replaces_that_of_the_style(self) -> None:
        styles = (style("M", margins=(64, 32, 36)),)
        text = script(line("t", "M", (128, 0, 18)), styles=styles)
        (cue,) = parse_ass(text, keep_styles=True).cues
        assert cue.place == Place(128 / 640, 32 / 640, 18 / 360)  # the right one stays the style's

    def test_every_cue_has_a_place_when_the_styles_are_kept(self) -> None:
        assert only("plain").place == Place(10 / 640, 10 / 640, 10 / 360)

    def test_the_picture_of_the_script_is_what_the_margins_are_shares_of(self) -> None:
        styles = (style("M", margins=(60, 60, 60)),)
        for resolution, expected in (
            (("1920", "1080"), Place(60 / 1920, 60 / 1920, 60 / 1080)),
            (("640", "360"), Place(60 / 640, 60 / 640, 60 / 360)),
            (("1280", ""), Place(60 / 1280, 60 / 1280, 60 / 1024)),  # 1280 x 1024
            (("640", ""), Place(60 / 640, 60 / 640, 60 / 480)),
            (("", "480"), Place(60 / 640, 60 / 640, 60 / 480)),
            (("", "1024"), Place(60 / 1280, 60 / 1280, 60 / 1024)),
            (None, Place(60 / 384, 60 / 384, 60 / 288)),
            (("0", "-3"), Place(60 / 384, 60 / 384, 60 / 288)),
            (("abc", "def"), Place(60 / 384, 60 / 384, 60 / 288)),
        ):
            text = script(line("t", "M"), styles=styles, resolution=resolution)
            (cue,) = parse_ass(text, keep_styles=True).cues
            assert cue.place == expected, resolution

    def test_a_script_picture_far_too_large_falls_back_to_the_default(self) -> None:
        text = script(line("t"), resolution=("99999999999", "99999999999"))
        (cue,) = parse_ass(text, keep_styles=True).cues
        assert cue.place == Place(10 / 384, 10 / 384, 10 / 288)

    def test_pos_gives_a_point_in_shares_of_the_picture(self) -> None:
        cue = only("{\\pos(320,90)}t")
        assert cue.place is not None and cue.place.point == (0.5, 0.25)

    def test_the_first_pos_of_a_line_wins(self) -> None:
        cue = only("{\\pos(64,36)}a{\\pos(320,180)}b")
        assert cue.place is not None and cue.place.point == (0.1, 0.1)

    @pytest.mark.parametrize(
        "tag",
        [
            "\\pos(10)",
            "\\pos(a,b)",
            "\\pos(nan,1)",
            "\\pos(1,inf)",
            "\\pos(1,2,3)",
            "\\pos()",
            "\\pos",
        ],
    )
    def test_a_pos_that_is_none_is_ignored(self, tag: str) -> None:
        cue = only(f"{{{tag}}}t")
        assert cue.place is not None and cue.place.point is None

    @pytest.mark.parametrize("tag", ["\\pos(1e308,1)", "\\pos(1,-1e300)", "\\pos(1000001,0)"])
    def test_a_point_far_beyond_any_picture_is_ignored(self, tag: str) -> None:
        cue = only(f"{{{tag}}}t")
        assert cue.place is not None and cue.place.point is None

    def test_the_farthest_point_that_is_believed_is_believed(self) -> None:
        cue = only("{\\pos(1000000,-1000000)}t")
        assert cue.place is not None and cue.place.point == (1_000_000 / 640, -1_000_000 / 360)

    def test_a_bad_pos_does_not_stop_a_good_one_after_it(self) -> None:
        cue = only("{\\pos(nan,1)\\pos(320,180)}t")
        assert cue.place is not None and cue.place.point == (0.5, 0.5)

    def test_pos_may_have_decimals_and_blanks_and_lie_outside(self) -> None:
        cue = only("{\\pos( 32.5 , -10 )}t")
        assert cue.place is not None and cue.place.point == (32.5 / 640, -10 / 360)

    def test_move_is_not_a_place(self) -> None:
        cue = only("{\\move(0,0,100,100)}t")
        assert cue.place is not None and cue.place.point is None

    def test_a_pos_in_an_animation_is_not_the_place_of_the_line(self) -> None:
        cue = only("{\\t(0,500,\\pos(100,100))}t")
        assert cue.place is not None and cue.place.point is None

    def test_the_alignment_of_a_style_and_of_a_tag_go_with_the_place(self) -> None:
        styles = (style("Top", alignment=8),)
        (cue,) = parse_ass(
            script(line("{\\an3\\pos(1,2)}t", "Top"), styles=styles), keep_styles=True
        ).cues
        assert cue.alignment == 3 and cue.place is not None and cue.place.point is not None
        (cue,) = parse_ass(script(line("t", "Top"), styles=styles), keep_styles=True).cues
        assert cue.alignment == 8

    def test_without_keeping_the_styles_the_place_is_not_read(self) -> None:
        assert parse_ass(script(line("{\\pos(1,2)}t"))).cues[0].place is None

    def test_a_line_with_unreadable_margins_has_the_margins_of_its_style(self) -> None:
        text = script(
            "Dialogue: 0,0:00:01.00,0:00:03.00,Default,,abc,,x,,text",
            styles=(),
        )
        (cue,) = parse_ass(text, keep_styles=True).cues
        assert cue.place == Place(10 / 640, 10 / 640, 10 / 360)

    def test_a_style_that_stops_early_is_read_as_far_as_it_goes(self) -> None:
        """Many tools leave out the encoding, the last field of a style: it is a style still."""
        short = (
            "Style: Early,Arial,20,&H0000FFFF,&H000000FF,&H00000000,&H00000000,0,0,0,0,100,100,"
            "0,0,1,2,2,7,64,32,36"
        )
        (cue,) = parse_ass(script(line("t", "Early"), styles=(short,)), keep_styles=True).cues
        assert (cue.alignment, colors(cue), cue.place) == (
            7,
            [[("t", "#FFFF00")]],
            Place(64 / 640, 32 / 640, 36 / 360),
        )
        (plain,) = parse_ass(script(line("t", "Early"), styles=(short,))).cues
        assert plain.alignment == 7  # the plain reading takes it too


class TestWhatIsStillDropped:
    def test_drawings_are_dropped_and_the_cue_of_a_drawing_alone_is_skipped(self) -> None:
        text = script(line("{\\p1}m 0 0 l 1 1{\\p0}shown"), line("{\\p1}m 0 0 l 5 5"))
        parsed = parse_ass(text, keep_styles=True)
        assert [cue.text for cue in parsed.cues] == ["shown"] and parsed.skipped == 1

    def test_animations_fades_karaoke_and_fonts_change_nothing(self) -> None:
        plain = only("a{\\fad(1,2)}b{\\k20}c{\\fnArial\\fs50\\bord9\\shad3\\frz45\\fscx200}d")
        assert plain.text == "abcd"
        assert plain.place is not None and plain.place.point is None
