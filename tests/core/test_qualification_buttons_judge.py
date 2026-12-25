"""The judge of the picture buttons of the qualification disc (``core/qualification_buttons.py``),
on pictures made as a writer that does everything right makes them, and on the same pictures with
one thing wrong.

The judge must pass the first, fail each of its checks alone when a single thing is wrong, and
fail the pictures of a disc made without the option, which is its reason to exist. The thresholds
are pinned here with the numbers they were set from (MEASURED on a disc of the tool: the
integration test reads them back from a real one). What a player makes of the pictures is not said
here: nothing of it was tried.
"""

from __future__ import annotations

import re
from dataclasses import replace

import pytest

from bdstyler.bdmv.menu_palette import MAX_COLORS
from bdstyler.core import qualification_buttons as buttons

from .qualification_buttons_support import ideal, ideal_reading, plain_look, rgba, with_pixels

Picture = buttons.Picture

#: The nine checks, by words of their names, in the judge's order.
HEADS = (
    "6 buttons of three pictures of 620 × 110",
    "a picture for each state (button 1)",
    "one picture for the three states (button 2)",
    "a picture with transparent parts on a plate (button 3)",
    "a smooth picture of many colors (button 4)",
    "the buttons with no picture are plain boxes (button 5, button 6)",
    "the border of each state is drawn over the picture",
    "the four corners of every picture are clear",
    "palettes of at most 255 entries",
)
COUNTED, PER_STATE, SHARED, PLATE, SMOOTH, PLAIN, BORDERS, CORNERS, PALETTE = HEADS
LOOKS = buttons.LOOKS
BAND = (buttons.COLUMNS, buttons.ROWS)


def failed(verdicts: list[buttons.Verdict]) -> set[str]:
    """The checks that fail, by the words of ``HEADS``."""
    assert len(verdicts) == len(HEADS)
    for head, verdict in zip(HEADS, verdicts, strict=True):
        assert head in verdict.name, (head, verdict.name)
    return {head for head, verdict in zip(HEADS, verdicts, strict=True) if not verdict.ok}


def worst(verdict: buttons.Verdict) -> int:
    """The most levels that a verdict says the pictures are off by."""
    found = re.match(r"up to (\d+) levels off", verdict.detail)
    assert found, verdict.detail
    return int(found.group(1))


def edited(number: int, state: int, picture: buttons.Picture) -> buttons.Reading:
    """The ideal reading with the picture of one state of one button replaced."""
    reading = ideal_reading()
    states = list(reading.buttons[number])
    states[state] = picture
    rows = list(reading.buttons)
    rows[number] = (states[0], states[1], states[2])
    return replace(reading, buttons=tuple(rows))


def tinted(picture: buttons.Picture, levels: int) -> buttons.Picture:
    """``picture`` with ``levels`` more in the red, the green and the blue of each pixel of the
    bands that are judged (not the border, the corners nor the text)."""
    pixels = bytearray(picture.rgba)
    for y in buttons.ROWS:
        for x in range(*buttons.COLUMNS):
            start = (y * picture.width + x) * 4
            for channel in range(start, start + 3):
                pixels[channel] = max(0, min(255, pixels[channel] + levels))
    return buttons.Picture(picture.width, picture.height, bytes(pixels))


def with_border(
    picture: buttons.Picture, width: int, colour: tuple[int, int, int]
) -> buttons.Picture:
    """``picture`` with the ``width`` first pixels of its rows 40 to 69 (where the border is read)
    of ``colour``."""
    changes = {(x, y): (*colour, 255) for y in range(*buttons.EDGE_ROWS) for x in range(width)}
    return with_pixels(picture, changes)


# --------------------------------------------------------------------------- #
# The good disc
# --------------------------------------------------------------------------- #
def band_gap(picture: buttons.Picture, number: int, state: int) -> buttons.Gap:
    """The gap that the judge finds between ``picture`` and what the state must show, worked out
    here from the public pieces."""
    wanted = buttons.expected(LOOKS[number], state)
    first, end = buttons.COLUMNS
    pairs = []
    for row, line in zip(buttons.ROWS, wanted, strict=True):
        start = (row * picture.width + first) * 4
        shown = picture.rgba[start : start + 4 * (end - first)]
        pairs += [(shown[4 * k : 4 * k + 4], line[k]) for k in range(end - first)]
    return buttons.gap(pairs)


class TestTheGoodPictures:
    def test_pictures_made_as_they_should_be_pass_every_check(self) -> None:
        verdicts = buttons.judge(ideal_reading())
        assert failed(verdicts) == set()
        assert all(verdict.detail for verdict in verdicts)
        assert verdicts[1].detail == "up to 0 levels off, 0.00 on average"

    def test_the_names_of_the_checks_say_what_they_ask_and_the_numbers_they_ask_it_with(
        self,
    ) -> None:
        verdicts = buttons.judge(ideal_reading())
        names = {head: verdict.name for head, verdict in zip(HEADS, verdicts, strict=True)}
        assert "within 4 levels" in names[PER_STATE] and "within 4 levels" in names[PLAIN]
        assert "within 12 levels on average and 64 at most" in names[SMOOTH]
        assert "more than 32 colors kept" in names[SMOOTH]
        assert "within 8 levels" in names[BORDERS]
        assert all(name.startswith("main menu: ") for name in names.values())

    def test_the_palette_that_the_tool_read_from_a_real_disc_passes_as_it_was_read(self) -> None:
        # 255 entries (ids 0 to 254), the highest being 254
        reading = replace(ideal_reading(), entries=255, highest=254)
        assert failed(buttons.judge(reading)) == set()


# --------------------------------------------------------------------------- #
# One thing wrong
# --------------------------------------------------------------------------- #
class TestWhatIsWrong:
    def test_two_states_swapped_fail_the_picture_of_each_state_and_the_border(self) -> None:
        reading = ideal_reading()
        first = reading.buttons[0]
        swapped = replace(reading, buttons=((first[1], first[0], first[2]), *reading.buttons[1:]))
        assert failed(buttons.judge(swapped)) == {PER_STATE, BORDERS}
        assert worst(buttons.judge(swapped)[1]) > 10 * buttons.FLAT_MAX  # nowhere near a threshold

    def test_the_pictures_of_two_buttons_swapped_fail_both(self) -> None:
        reading = ideal_reading()
        rows = list(reading.buttons)
        rows[0], rows[1] = rows[1], rows[0]
        found = failed(buttons.judge(replace(reading, buttons=tuple(rows))))
        assert {PER_STATE, SHARED} <= found

    @pytest.mark.parametrize(
        ("number", "head", "shifts"),
        [
            (0, PER_STATE, ((1, 0), (0, 1), (-1, 0))),
            (1, SHARED, ((1, 0), (0, 1), (-1, 0))),
            (2, PLATE, ((1, 0), (-1, 0), (2, 0))),  # vertical bars: a shift up is no shift
        ],
        ids=["checkerboard", "stripes", "bars"],
    )
    def test_a_picture_one_pixel_off_fails_the_flat_pictures(
        self, number: int, head: str, shifts: tuple[tuple[int, int], ...]
    ) -> None:
        for state, shift in enumerate(shifts):
            shifted = ideal(LOOKS[number], state, shift)
            found = buttons.judge(edited(number, state, shifted))
            assert failed(found) == {head}, (state, shift)
            assert worst(found[HEADS.index(head)]) > 10 * buttons.FLAT_MAX

    @pytest.mark.parametrize(
        "where",
        [(24, 8), (595, 8), (24, 23), (595, 23), (24, 86), (595, 86), (24, 101), (595, 101)],
    )
    def test_the_bands_are_judged_to_their_first_and_last_row_and_column(
        self, where: tuple[int, int]
    ) -> None:
        red, green, blue, _ = buttons.art(buttons.NORMAL, *where)
        wrong = with_pixels(ideal(LOOKS[0], 0), {where: (255 - red, 255 - green, 255 - blue, 255)})
        assert failed(buttons.judge(edited(0, 0, wrong))) == {PER_STATE}

    def test_a_flat_picture_is_allowed_exactly_its_threshold_and_not_a_level_more(self) -> None:
        for number, head in ((0, PER_STATE), (1, SHARED), (2, PLATE)):
            exact = tinted(ideal(LOOKS[number], 0), buttons.FLAT_MAX)
            assert failed(buttons.judge(edited(number, 0, exact))) == set()
            over = tinted(ideal(LOOKS[number], 0), buttons.FLAT_MAX + 1)
            assert failed(buttons.judge(edited(number, 0, over))) == {head}

    def test_the_same_color_that_is_clear_is_not_the_same_pixel(self) -> None:
        picture = ideal(LOOKS[2], 0)  # a gap between two bars: the plate, opaque
        gap_pixel = (60, 10)
        assert picture.rgba[(10 * picture.width + 60) * 4 + 3] == 255
        clear = with_pixels(picture, {gap_pixel: (0x33, 0x41, 0x55, 0)})  # the plate's color
        assert failed(buttons.judge(edited(2, 0, clear))) == {PLATE}

    @pytest.mark.parametrize("number", [buttons.MISSING_BUTTON, buttons.PLAIN_BUTTON])
    def test_a_plain_box_that_shows_a_picture_fails_the_plain_boxes(self, number: int) -> None:
        fake = ideal(replace(LOOKS[number], shared=buttons.SHARED), 1)
        assert failed(buttons.judge(edited(number, 1, fake))) == {PLAIN}

    def test_a_plain_box_may_not_be_another_fill_either(self) -> None:
        other = tinted(ideal(LOOKS[5], 2), -(buttons.FLAT_MAX + 2))
        assert failed(buttons.judge(edited(5, 2, other))) == {PLAIN}

    def test_a_smooth_picture_may_be_off_by_its_mean_and_not_a_level_more(self) -> None:
        base = ideal(LOOKS[3], 0)
        limit = int(buttons.SMOOTH_MEAN)
        assert failed(buttons.judge(edited(3, 0, tinted(base, limit)))) == set()
        found = buttons.judge(edited(3, 0, tinted(base, limit + 1)))
        assert failed(found) == {SMOOTH}
        mean = float(found[4].detail.split(" levels off, ")[1].split(" on average")[0])
        assert buttons.SMOOTH_MEAN < mean < buttons.SMOOTH_MEAN + 1.5  # a few pixels are clamped

    def test_a_smooth_picture_may_be_off_by_exactly_its_mean_and_not_a_hair_more(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        picture = tinted(ideal(LOOKS[3], 0), int(buttons.SMOOTH_MEAN))
        mean = band_gap(picture, 3, 0).mean
        reading = edited(3, 0, picture)
        monkeypatch.setattr(buttons, "SMOOTH_MEAN", mean)
        assert failed(buttons.judge(reading)) == set()
        monkeypatch.setattr(buttons, "SMOOTH_MEAN", mean - 1e-9)
        assert failed(buttons.judge(reading)) == {SMOOTH}

    def test_a_smooth_picture_must_keep_more_colors_than_the_threshold_and_not_that_many(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        found = re.search(r"(\d+) colors", buttons.judge(ideal_reading())[4].detail)
        assert found
        kept = int(found.group(1))
        monkeypatch.setattr(buttons, "MANY_COLOURS", kept - 1)
        assert failed(buttons.judge(ideal_reading())) == set()
        monkeypatch.setattr(buttons, "MANY_COLOURS", kept)
        assert failed(buttons.judge(ideal_reading())) == {SMOOTH}

    @pytest.mark.parametrize("state", [0, 1, 2])
    def test_each_state_of_the_smooth_picture_is_judged(self, state: int) -> None:
        picture = tinted(ideal(LOOKS[3], state), int(buttons.SMOOTH_MEAN) + 1)
        assert failed(buttons.judge(edited(3, state, picture))) == {SMOOTH}

    def test_a_smooth_picture_may_have_one_pixel_as_far_off_as_its_worst_and_not_one_more(
        self,
    ) -> None:
        base = ideal(LOOKS[3], 0)
        x, y = 100, 10  # in the band that is judged
        red, green, blue, _ = buttons.art(buttons.SMOOTH, x, y)
        assert red > buttons.SMOOTH_MAX + 1
        fine = with_pixels(base, {(x, y): (red - buttons.SMOOTH_MAX, green, blue, 255)})
        assert failed(buttons.judge(edited(3, 0, fine))) == set()
        bad = with_pixels(base, {(x, y): (red - buttons.SMOOTH_MAX - 1, green, blue, 255)})
        found = buttons.judge(edited(3, 0, bad))
        assert failed(found) == {SMOOTH} and worst(found[4]) == buttons.SMOOTH_MAX + 1

    def test_a_smooth_picture_that_has_lost_its_colors_fails_though_the_error_were_allowed(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(buttons, "SMOOTH_MEAN", 1000.0)  # only the colors are asked now
        monkeypatch.setattr(buttons, "SMOOTH_MAX", 1000)
        base = ideal(LOOKS[3], 0)
        assert failed(buttons.judge(edited(3, 0, base))) == set()
        reading = ideal_reading()
        rows = list(reading.buttons)
        rows[3] = tuple(
            with_pixels(
                ideal(LOOKS[3], state),
                {
                    (x, y): (128, 128, 128, 255)
                    for y in buttons.ROWS
                    for x in range(*buttons.COLUMNS)
                },
            )
            for state in range(3)
        )  # type: ignore[assignment]
        found = buttons.judge(replace(reading, buttons=tuple(rows)))
        assert failed(found) == {SMOOTH} and "1 colors" in found[4].detail

    def test_a_border_of_the_wrong_color_fails_the_borders_and_only_them(self) -> None:
        for number, state in ((0, 1), (1, 0), (1, 2), (2, 1), (3, 0), (5, 2)):
            look = LOOKS[number]
            colour, width = look.borders[state]
            wanted = rgba(colour)
            other = (wanted[0] ^ 0x80, wanted[1], wanted[2])
            picture = with_border(ideal(look, state), width, other)
            assert failed(buttons.judge(edited(number, state, picture))) == {BORDERS}

    def test_a_border_of_the_wrong_width_fails_the_borders_and_only_them(self) -> None:
        for number, state in ((0, 1), (1, 0), (1, 2), (2, 1), (3, 0), (5, 2)):
            look = LOOKS[number]
            width = look.borders[state][1]
            for other in (width - 1, width + 1):
                if other >= min(buttons.ROWS):
                    continue  # 8 px of border is the most a band is clear of: 9 touches the band
                picture = ideal(look, state, border=other)
                assert failed(buttons.judge(edited(number, state, picture))) == {BORDERS}, (
                    number,
                    state,
                    other,
                )

    def test_a_border_that_goes_on_is_a_fault_where_it_does_on_more_than_half_of_the_rows(
        self,
    ) -> None:
        look = LOOKS[0]
        color, width = look.borders[0]
        first, last = buttons.EDGE_ROWS
        base = ideal(look, 0)

        def wider(rows: int) -> buttons.Reading:
            more = {(width, y): rgba(color) for y in range(first, first + rows)}
            return edited(0, 0, with_pixels(base, more))

        assert failed(buttons.judge(wider((last - first) // 2))) == set()
        found = buttons.judge(wider((last - first) // 2 + 1))
        assert failed(found) == {BORDERS} and found[6].detail.endswith("1 too thick")

    def test_a_border_may_be_off_by_its_threshold_and_not_by_a_level_more(self) -> None:
        look, state = LOOKS[1], 0
        colour, width = look.borders[state]
        wanted = rgba(colour)
        for levels, passes in ((buttons.BORDER_MAX, True), (buttons.BORDER_MAX + 1, False)):
            shown = (wanted[0] - levels, wanted[1], wanted[2])
            picture = with_border(ideal(look, state), width, shown)
            assert (failed(buttons.judge(edited(1, state, picture))) == set()) is passes, levels

    def test_a_picture_that_sticks_out_of_a_corner_fails_the_corners(self) -> None:
        picture = ideal(LOOKS[0], 0)
        for x, y in ((0, 0), (619, 0), (0, 109), (619, 109)):
            spoiled = with_pixels(picture, {(x, y): (255, 0, 0, 255)})
            assert failed(buttons.judge(edited(0, 0, spoiled))) == {CORNERS}

    def test_a_corner_may_hold_its_threshold_of_opacity_and_not_one_more(self) -> None:
        picture = ideal(LOOKS[4], 1)
        fine = with_pixels(picture, {(0, 0): (0, 0, 0, buttons.CORNER_OPACITY)})
        assert failed(buttons.judge(edited(4, 1, fine))) == set()
        bad = with_pixels(picture, {(0, 0): (0, 0, 0, buttons.CORNER_OPACITY + 1)})
        assert failed(buttons.judge(edited(4, 1, bad))) == {CORNERS}

    def test_a_palette_with_the_entry_255_in_it_fails_the_palettes(self) -> None:
        for entries, highest in ((256, 255), (255, 255), (256, 254)):
            reading = replace(ideal_reading(), entries=entries, highest=highest)
            assert failed(buttons.judge(reading)) == {PALETTE}, (entries, highest)
        assert failed(buttons.judge(replace(ideal_reading(), entries=254, highest=253))) == set()

    def test_a_page_without_its_six_buttons_fails_the_count_and_says_nothing_else(self) -> None:
        reading = ideal_reading()
        short = buttons.judge(replace(reading, buttons=reading.buttons[:5]))
        assert [v.ok for v in short] == [False] and COUNTED in short[0].name
        assert buttons.judge(replace(reading, buttons=()))[0].detail.startswith("0 buttons")

    def test_a_picture_that_is_not_the_size_of_its_button_fails_the_count(self) -> None:
        reading = ideal_reading()
        small = buttons.Picture(10, 10, bytes(400))
        states = (small, *reading.buttons[0][1:])
        found = buttons.judge(replace(reading, buttons=(states, *reading.buttons[1:])))
        assert [v.ok for v in found] == [False] and "(10, 10)" in found[0].detail


# --------------------------------------------------------------------------- #
# A disc made without the option
# --------------------------------------------------------------------------- #
class TestADiscMadeWithoutThePictures:
    def test_buttons_all_in_the_default_style_fail_the_pictures_the_smooth_one_and_the_border(
        self,
    ) -> None:
        default = tuple(buttons.Look(look.kind, look.label) for look in LOOKS)
        assert failed(buttons.judge(ideal_reading(default))) == {
            PER_STATE,
            SHARED,
            PLATE,
            SMOOTH,
            BORDERS,
        }

    def test_the_boxes_that_have_their_own_plates_and_borders_still_fail_the_pictures(self) -> None:
        plain = tuple(plain_look(look) for look in LOOKS)
        assert failed(buttons.judge(ideal_reading(plain))) == {PER_STATE, SHARED, PLATE, SMOOTH}

    def test_what_a_disc_without_pictures_has_right_passes_there_as_everywhere(self) -> None:
        verdicts = buttons.judge(ideal_reading(tuple(plain_look(look) for look in LOOKS)))
        assert [v.ok for v in verdicts[5:]] == [True] * 4  # boxes, borders, corners, palettes


# --------------------------------------------------------------------------- #
# The numbers
# --------------------------------------------------------------------------- #
class TestTheThresholds:
    def test_they_are_the_numbers_that_were_measured_with_a_margin(self) -> None:
        assert buttons.FLAT_MAX == 4  # 1 measured on the disc of the tool
        assert buttons.BORDER_MAX == 8  # 5 measured: a border color merged into a near entry
        assert (buttons.SMOOTH_MEAN, buttons.SMOOTH_MAX) == (12.0, 64)  # 6.96 and 36 measured
        assert buttons.MANY_COLOURS == 32  # 110 measured in the bands that are judged
        assert buttons.CORNER_OPACITY == 8  # 0 measured: the corner is outside the outline
        assert (buttons.MAX_ENTRIES, buttons.MAX_ID) == (255, 254)  # 255 and 254 measured
        assert buttons.EDGE_ROWS == (40, 70)
        assert buttons.BACKGROUNDS == ((0, 0, 0), (255, 255, 255))
        assert buttons.FLAT_MAX < buttons.BORDER_MAX < buttons.SMOOTH_MAX

    def test_the_palette_limits_are_the_menu_palettes_and_are_written_out_in_the_judge(
        self,
    ) -> None:
        assert buttons.MAX_ID == MAX_COLORS  # the entry 255 is never written
        assert buttons.MAX_ENTRIES == buttons.MAX_ID + 1  # ids 0 to 254

    def test_a_color_in_front_of_another_is_laid_over_it_by_the_opacity_of_both(self) -> None:
        front, back = (200, 100, 50, 128), (10, 20, 30, 204)
        behind = 204 * (255 - 128) / 255  # what the front lets through of the opacity behind it
        opacity = 128 + behind
        wanted = tuple(
            round((f * 128 + b * behind) / opacity)
            for f, b in zip(front[:3], back[:3], strict=True)
        )
        assert buttons._stacked(front, back) == (*wanted, round(opacity)) == (116, 65, 41, 230)
        assert buttons._stacked((1, 2, 3, 255), back) == (1, 2, 3, 255)
        assert buttons._stacked((1, 2, 3, 0), back) == back
        assert buttons._stacked(front, (9, 9, 9, 0)) == front

    def test_the_gap_of_nothing_is_nothing_and_the_gap_is_laid_over_both_backgrounds(self) -> None:
        assert buttons.gap([]) == buttons.Gap(0, 0.0)
        assert buttons.gap([((9, 9, 9, 255), (9, 9, 9, 255))]) == buttons.Gap(0, 0.0)
        # opaque: 10 levels of red over both backgrounds, a mean over 6 values (3 channels twice)
        assert buttons.gap([((10, 0, 0, 255), (0, 0, 0, 255))]) == buttons.Gap(10, 20 / 6)
        # clear against opaque white: 255 over black, nothing over white
        assert buttons.gap([((0, 0, 0, 0), (255, 255, 255, 255))]).maximum == 255
        # the same pixel twice weighs as much as two pixels
        twice = buttons.gap([((10, 0, 0, 255), (0, 0, 0, 255))] * 2 + [((1, 1, 1, 255),) * 2])
        assert twice == buttons.Gap(10, 40 / 18)
