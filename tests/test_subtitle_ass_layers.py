"""The ``Layer`` of an ASS line: not drawn, but a copy of a line that a higher layer repeats (the
usual shadow or outline under the text) is not stacked over it as a second line of text.
"""

from __future__ import annotations

import pytest

from bdstyler.subtitle_ass import parse_ass

from .test_subtitle_ass import ass
from .test_subtitle_ass_styles import script, style


def layered(
    layer: int | str,
    text: str,
    *,
    style: str = "Default",
    start: str = "0:00:01.00",
    end: str = "0:00:03.00",
    margins: tuple[int, int, int] = (0, 0, 0),
) -> str:
    left, right, vertical = margins
    return f"Dialogue: {layer},{start},{end},{style},,{left},{right},{vertical},,{text}"


def texts(source: str, *, keep_styles: bool = False) -> list[str]:
    parsed = parse_ass(source, keep_styles=keep_styles)
    assert parsed.skipped == 0
    return [cue.text for cue in parsed.cues]


class TestACopyUnderTheText:
    @pytest.mark.parametrize("keep_styles", [False, True])
    def test_the_line_of_a_higher_layer_is_shown_and_its_copy_is_not(
        self, keep_styles: bool
    ) -> None:
        source = ass(layered(0, "Same text"), layered(1, "Same text"))
        assert texts(source, keep_styles=keep_styles) == ["Same text"]

    @pytest.mark.parametrize("keep_styles", [False, True])
    def test_it_does_not_matter_which_comes_first_in_the_file(self, keep_styles: bool) -> None:
        source = ass(layered(1, "Same text"), layered(0, "Same text"))
        assert texts(source, keep_styles=keep_styles) == ["Same text"]

    @pytest.mark.parametrize(
        ("low", "high"), [(0, 5), (-3, -1), (-1, 0), (3, 2_000_000), (-2_000_000, -5)]
    )
    @pytest.mark.parametrize("high_first", [False, True])
    def test_the_line_that_stays_is_the_one_of_the_higher_layer(
        self, low: int, high: int, high_first: bool
    ) -> None:
        """With the styles kept, what is drawn is the color of the layer on top."""
        under = layered(low, "Same text", style="Shadow")
        over = layered(high, "{\\c&H0000FF&}Same text")
        text = script(
            *((over, under) if high_first else (under, over)),
            styles=(style("Shadow", color="&H00000000"),),
        )
        (cue,) = parse_ass(text, keep_styles=True).cues
        assert [span.color for span in cue.lines[0]] == ["#FF0000"]

    def test_three_layers_leave_the_highest(self) -> None:
        source = ass(layered(2, "x"), layered(0, "x"), layered(1, "x"))
        assert len(parse_ass(source).cues) == 1

    def test_layers_that_are_negative_or_large_are_ordered_as_numbers(self) -> None:
        source = ass(layered(-3, "x"), layered(-1, "x"), layered(2_000_000, "x"), layered(7, "x"))
        assert len(parse_ass(source).cues) == 1

    def test_a_layer_that_is_no_number_is_layer_zero(self) -> None:
        source = ass(layered("x", "same"), layered(1, "same"))
        assert texts(source) == ["same"]
        assert len(parse_ass(ass(layered("x", "same"), layered("", "same"))).cues) == 2


class TestWhatIsNotACopy:
    def test_two_lines_of_the_same_layer_are_both_kept(self) -> None:
        """Two voices that say the same word at once: libass moves one of them apart."""
        assert texts(ass(layered(0, "No."), layered(0, "No."))) == ["No.", "No."]
        assert texts(ass(layered(3, "No."), layered(3, "No."))) == ["No.", "No."]

    @pytest.mark.parametrize(
        ("lower", "higher"),
        [
            (layered(0, "same"), layered(1, "other")),  # another text
            (layered(0, "same"), layered(1, "same", end="0:00:03.50")),  # another end
            (layered(0, "same"), layered(1, "same", start="0:00:01.50")),  # another start
            (layered(0, "same"), layered(1, "same", style="Top")),  # another alignment (style)
            (layered(0, "same"), layered(1, "{\\an8}same")),  # another alignment (tag)
            (layered(0, "same"), layered(1, "same!")),
        ],
    )
    def test_a_line_that_differs_in_text_times_or_alignment_is_kept(
        self, lower: str, higher: str
    ) -> None:
        assert len(parse_ass(ass(lower, higher)).cues) == 2

    def test_with_the_places_kept_a_line_at_another_place_is_kept(self) -> None:
        here = script(layered(0, "same"), layered(1, "same", margins=(0, 0, 200)))
        assert len(parse_ass(here, keep_styles=True).cues) == 2

    def test_with_the_places_kept_two_lines_at_one_place_are_one(self) -> None:
        here = script(
            layered(0, "same", margins=(0, 0, 40)), layered(1, "same", margins=(0, 0, 40))
        )
        assert len(parse_ass(here, keep_styles=True).cues) == 1

    def test_the_places_are_not_looked_at_when_they_are_not_kept(self) -> None:
        here = script(layered(0, "same"), layered(1, "same", margins=(0, 0, 200)))
        assert len(parse_ass(here).cues) == 1

    def test_the_text_is_compared_not_the_tags(self) -> None:
        source = ass(layered(0, "{\\blur5}same"), layered(1, "{\\i1}same"))
        assert texts(source) == ["same"]

    def test_a_copy_of_a_line_that_a_cue_elsewhere_hides_is_not_confused_with_it(self) -> None:
        """A line on a higher layer that is another line does not take the copy of the first."""
        source = ass(
            layered(0, "a"), layered(1, "b"), layered(1, "a", start="0:00:05.00", end="0:00:06.00")
        )
        assert texts(source) == ["a", "b", "a"]

    def test_a_script_with_no_layer_column_has_none_to_remove(self) -> None:
        source = (
            "[V4+ Styles]\nFormat: Name, Alignment\nStyle: Default,2\n\n[Events]\n"
            "Format: Start, End, Style, Text\n"
            "Dialogue: 0:00:01.00,0:00:03.00,Default,same\n"
            "Dialogue: 0:00:01.00,0:00:03.00,Default,same\n"
        )
        assert texts(source) == ["same", "same"]

    def test_the_marked_field_of_ssa_is_not_a_layer(self) -> None:
        source = (
            "[V4 Styles]\nFormat: Name, Alignment\nStyle: Default,2\n\n[Events]\n"
            "Format: Marked, Start, End, Style, Text\n"
            "Dialogue: Marked=0,0:00:01.00,0:00:03.00,Default,same\n"
            "Dialogue: Marked=1,0:00:01.00,0:00:03.00,Default,same\n"
        )
        assert texts(source) == ["same", "same"]

    def test_the_order_of_the_cues_is_the_order_of_the_file_for_equal_starts(self) -> None:
        source = ass(layered(0, "a"), layered(1, "a"), layered(0, "b"), layered(0, "c"))
        assert texts(source) == ["a", "b", "c"]
