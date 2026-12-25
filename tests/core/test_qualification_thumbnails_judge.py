"""The judge of the frames in the buttons of the qualification disc
(``core/qualification_thumbnails.py: judge``), on what the clips of a disc hold when a writer does
everything right, and on the same readings with one thing wrong.

The judge must pass the first, fail each of its checks alone when a single thing is wrong (and
exactly on the threshold, one step on each side), and fail what a disc made without the option
holds: that is its reason to exist. The thresholds are pinned here with the numbers they were set
from (MEASURED on the quick disc of the tool: ``tests/integration/test_qualification_thumbnails.py``
reads them back from a real one). What a player makes of a frame burned in a menu is not said
here: nothing of it was tried.
"""

from __future__ import annotations

import random
import re
from dataclasses import replace

import pytest

from bdstyler.core import qualification_thumbnails as shots

from .qualification_thumbnails_support import (
    BACKGROUND,
    frame_of,
    ideal,
    ideal_reading,
    laid,
    pages_of,
    spot_frames,
    with_pixels,
)

Picture = shots.Picture
LEFT, TOP, RIGHT, BOTTOM = shots.BOX

#: The eight checks, by the start of their names, in the judge's order.
HEADS = (
    "menus: 6 and 5 buttons of three pictures of 620 × 110, 5 pictures of video of 604 × 63",
    "the 5 pictures of video are told apart: at least 30 levels",
    "menus: the box of each button holds the picture of its video at its instant, within 25 levels",
    "menus: and not the picture of another button, 20 levels nearer to its own",
    "menus: the three pictures of each button are clear over the box of its video",
    "menus: the border of each state is round the video",
    "menus: the buttons that show no video are plain boxes, with no hole",
    "menus: palettes of at most 255 entries",
)
COUNTED, APART, SHOWN, NOT_ANOTHER, HOLES, BORDERS, PLAIN, PALETTE = range(8)
NAMES = ("counted", "apart", "shown", "not another", "holes", "borders", "plain", "palette")


def failed(verdicts: list[shots.Verdict]) -> set[str]:
    """The checks that fail, by their short names: the names of all eight are checked first."""
    assert len(verdicts) == len(HEADS)
    for head, verdict in zip(HEADS, verdicts, strict=True):
        assert verdict.name.startswith(head), (head, verdict.name)
    return {NAMES[number] for number, verdict in enumerate(verdicts) if not verdict.ok}


def judged(**changes: object) -> list[shots.Verdict]:
    return shots.judge(ideal_reading(**changes))


def levels(verdict: shots.Verdict) -> float:
    found = re.match(r"up to ([\d.]+) levels off", verdict.detail)
    assert found, verdict.detail
    return float(found.group(1))


def grays(*values: int) -> tuple[Picture, ...]:
    return tuple(frame_of((value, value, value)) for value in values)


def reading_of(
    shown: tuple[Picture, ...], expected: tuple[Picture, ...] | None = None
) -> shots.Reading:
    """The clips with ``shown`` in the boxes, for a disc whose boxes must show ``expected``."""
    return shots.Reading(pages_of(shown), expected or shown)


def with_button(
    reading: shots.Reading, menu: int, number: int, state: int, picture: Picture
) -> shots.Reading:
    """``reading`` with the picture of one state of one button replaced."""
    page = reading.pages[menu]
    button = page.buttons[number]
    states = list(button.pictures)
    states[state] = picture
    buttons = list(page.buttons)
    buttons[number] = button._replace(pictures=(states[0], states[1], states[2]))
    pages = list(reading.pages)
    pages[menu] = replace(page, buttons=tuple(buttons))
    return replace(reading, pages=(pages[0], pages[1]))


def with_page(reading: shots.Reading, menu: int, **changes: object) -> shots.Reading:
    pages = list(reading.pages)
    pages[menu] = replace(pages[menu], **changes)
    return replace(reading, pages=(pages[0], pages[1]))


#: A spot of each menu, and the plain buttons of each: "Bonus" and the "Chapitres" buttons.
SPOT_MAIN, SPOT_CHAPTER = (0, 3), (1, 0)
PLAIN_MAIN, PLAIN_CHAPTER = (0, 0), (1, 4)


# --------------------------------------------------------------------------- #
# A disc made right
# --------------------------------------------------------------------------- #
class TestADiscMadeRight:
    def test_it_passes_every_check(self) -> None:
        verdicts = judged()
        assert failed(verdicts) == set()
        assert all(verdict.detail for verdict in verdicts)

    def test_the_details_say_what_was_measured(self) -> None:
        verdicts = judged()
        assert verdicts[COUNTED].detail.startswith("6 and 5 buttons, sizes [(620, 110)]")
        assert "5 pictures [(604, 63)]" in verdicts[COUNTED].detail
        assert "backgrounds [(1920, 1080)]" in verdicts[COUNTED].detail
        assert verdicts[SHOWN].detail == "up to 0.0 levels off, 0.0 on average"
        assert (
            verdicts[HOLES].detail == "0 pixels not clear in the boxes, 0 not opaque next to them"
        )
        assert verdicts[PLAIN].detail == "0 pixels not opaque in the places of the boxes"
        assert verdicts[PALETTE].detail == "up to 255 entries, the highest being 254"

    def test_the_frames_of_the_stand_in_are_far_apart_as_the_real_ones_are(self) -> None:
        detail = judged()[APART].detail
        found = re.match(r"([\d.]+) levels between the two nearest, ([\d.]+)", detail)
        assert found and float(found.group(1)) >= 2 * shots.APART

    def test_the_judge_reads_the_position_of_each_button_from_its_page(self) -> None:
        """A button at another place of the screen has its box there, not where the others are."""
        reading = reading_of(spot_frames())
        main = reading.pages[0]
        moved = main.buttons[3]._replace(x=main.buttons[3].x - 100)  # the stream says 960, not 1060
        buttons = (*main.buttons[:3], moved, *main.buttons[4:])
        assert "shown" in failed(shots.judge(with_page(reading, 0, buttons=buttons)))


# --------------------------------------------------------------------------- #
# What the boxes show
# --------------------------------------------------------------------------- #
class TestTheBoxes:
    @pytest.mark.parametrize("number", range(5))
    def test_a_box_that_shows_the_frame_of_another_button_fails(self, number: int) -> None:
        frames = spot_frames()
        shown = list(frames)
        shown[number] = frames[(number + 1) % 5]
        assert failed(shots.judge(reading_of(tuple(shown), frames))) == {"shown", "not another"}

    def test_two_buttons_that_swapped_their_frames_fail(self) -> None:
        frames = spot_frames()
        shown = (frames[1], frames[0], *frames[2:])
        assert failed(shots.judge(reading_of(shown, frames))) == {"shown", "not another"}

    def test_a_box_that_shows_nothing_of_the_video_fails(self) -> None:
        """The sign, or the menu itself, where the frame must be: the background of the menu."""
        frames = spot_frames()
        nothing = frame_of(BACKGROUND[:3])
        for number in range(5):
            shown = list(frames)
            shown[number] = nothing
            found = failed(shots.judge(reading_of(tuple(shown), frames)))
            assert "shown" in found, number

    def test_a_box_that_shows_a_play_sign_on_a_plate_fails(self) -> None:
        """A light sign on the dark plate of a button at rest: nothing like the frame."""
        frames = spot_frames()
        light = Picture(40, 40, bytes((255, 255, 255, 255)) * 40 * 40)
        sign = laid(frame_of((31, 41, 55)), light, 282, 11)
        for number in range(5):
            shown = list(frames)
            shown[number] = sign
            assert "shown" in failed(shots.judge(reading_of(tuple(shown), frames))), number

    def test_a_frame_that_covers_half_of_its_box_fails(self) -> None:
        frames = spot_frames()
        half = laid(frame_of(BACKGROUND[:3]), frames[0], 0, 0)  # a picture of the size of a box
        assert half.width == shots.BOX_SIZE[0]
        pixels = bytearray(frames[0].rgba)
        width, height = shots.BOX_SIZE
        for y in range(height):
            start = y * width * 4
            pixels[start : start + (width // 2) * 4] = bytes(BACKGROUND) * (width // 2)
        shown = (Picture(width, height, bytes(pixels)), *frames[1:])
        assert "shown" in failed(shots.judge(reading_of(shown, frames)))

    def test_a_box_a_little_off_in_its_colors_still_passes_up_to_the_tolerance(self) -> None:
        """Exactly 25 levels of every channel is within, and 26 is not: the red of the first."""
        frames = spot_frames()
        red = shots.BAND_COLOURS[0]
        for off, wanted in ((25, set()), (26, {"shown"})):
            tinted = frame_of(tuple(level + off for level in red))  # type: ignore[arg-type]
            shown = (tinted, *frames[1:])
            verdicts = shots.judge(reading_of(shown, frames))
            assert failed(verdicts) == wanted, off
            assert levels(verdicts[SHOWN]) == off

    def test_the_tolerance_is_the_mean_of_the_cells_not_one_pixel(self) -> None:
        frames = spot_frames()
        width, _ = shots.BOX_SIZE
        pixels = bytearray(frames[0].rgba)
        pixels[(30 * width + 300) * 4 : (30 * width + 300) * 4 + 4] = bytes((0, 0, 0, 255))
        shown = (Picture(frames[0].width, frames[0].height, bytes(pixels)), *frames[1:])
        assert failed(shots.judge(reading_of(shown, frames))) == set()  # a dot is not a picture

    def test_the_margin_is_twenty_levels_exactly(self) -> None:
        """Pictures 60 apart in grays: the second box at 80 is 20 from its own (60) and 40 from
        the third (120): 20 nearer, within; at 81 it is 18 nearer, and still within 25 of its
        own."""
        expected = grays(0, 60, 120, 180, 240)
        for value, wanted in ((80, set()), (81, {"not another"})):
            shown = (expected[0], frame_of((value,) * 3), *expected[2:])
            verdicts = shots.judge(reading_of(shown, expected))
            assert failed(verdicts) == wanted, value
        assert shots.MARGIN == 20.0

    def test_the_frames_must_be_thirty_levels_apart_exactly(self) -> None:
        for second, wanted in ((30, set()), (29, {"apart"})):
            expected = grays(0, second, 100, 170, 240)
            assert failed(shots.judge(reading_of(expected))) == wanted, second

    def test_two_buttons_that_must_show_the_same_picture_cannot_be_told_apart(self) -> None:
        """The plain test pattern of two chapters: no judge can say which box shows which."""
        expected = (*grays(0, 0), *grays(120, 180, 240))
        assert failed(shots.judge(reading_of(expected))) == {"apart", "not another"}

    def test_a_disc_without_frames_shows_the_menu_in_every_box(self) -> None:
        """What a disc made without the option holds: the background everywhere, no hole."""
        frames = spot_frames()
        empty = tuple(frame_of(BACKGROUND[:3]) for _ in frames)
        found = failed(shots.judge(shots.Reading(pages_of(empty, holes=False), frames)))
        assert {"shown", "not another", "holes"} <= found
        assert found.isdisjoint({"counted", "apart", "plain", "palette"})


# --------------------------------------------------------------------------- #
# The hole
# --------------------------------------------------------------------------- #
OPAQUE = (255, 255, 255, 255)


class TestTheHole:
    @pytest.mark.parametrize("state", range(3))
    @pytest.mark.parametrize("spot", [SPOT_MAIN, SPOT_CHAPTER])
    def test_an_opaque_pixel_in_the_box_of_one_state_of_one_button_fails(
        self, spot: tuple[int, int], state: int
    ) -> None:
        picture = with_pixels(ideal(state, True), {(300, 30): OPAQUE})
        reading = with_button(ideal_reading(), *spot, state, picture)
        verdicts = shots.judge(reading)
        assert failed(verdicts) == {"holes"}
        assert verdicts[HOLES].detail.startswith("1 pixels not clear in the boxes")

    def test_a_pixel_that_is_all_but_clear_is_not_clear(self) -> None:
        for opacity, wanted in ((0, set()), (1, {"holes"})):
            picture = with_pixels(ideal(1, True), {(300, 30): (0, 0, 0, opacity)})
            reading = with_button(ideal_reading(), *SPOT_CHAPTER, 1, picture)
            assert failed(shots.judge(reading)) == wanted, opacity

    def test_each_of_the_three_pictures_of_every_button_of_a_spot_is_looked_at(self) -> None:
        for spot in shots.SPOTS:
            for state in range(3):
                picture = with_pixels(ideal(state, True), {(LEFT, TOP + 20): OPAQUE})
                reading = with_button(ideal_reading(), spot.menu, spot.button, state, picture)
                assert failed(shots.judge(reading)) == {"holes"}, (spot, state)

    def test_a_button_with_no_hole_at_all_fails_in_every_state(self) -> None:
        verdict = judged(pages=pages_of(spot_frames(), holes=False))[HOLES]
        assert not verdict.ok
        assert verdict.detail.startswith(f"{5 * 3 * ((RIGHT - LEFT) * (BOTTOM - TOP) - 4 * 64)} ")

    @pytest.mark.parametrize(
        ("x", "y", "name"),
        [
            (300, TOP - 1, "above the box"),
            (300, BOTTOM, "under the box"),
            (LEFT - 1, 30, "left of the box"),
            (RIGHT, 30, "right of the box"),
        ],
    )
    def test_a_transparent_pixel_round_the_box_fails(self, x: int, y: int, name: str) -> None:
        picture = with_pixels(ideal(1, True), {(x, y): (0, 0, 0, 0)})
        reading = with_button(ideal_reading(), *SPOT_CHAPTER, 1, picture)
        verdicts = shots.judge(reading)
        assert failed(verdicts) == {"holes"}, name
        assert verdicts[HOLES].detail.endswith("1 not opaque next to them")

    def test_the_hole_is_the_box_a_column_too_wide_or_too_narrow_fails(self) -> None:
        wide = with_pixels(
            ideal(0, True), {(RIGHT, y): (0, 0, 0, 0) for y in range(TOP + 8, BOTTOM - 8)}
        )
        narrow = with_pixels(ideal(0, True), {(RIGHT - 1, y): OPAQUE for y in range(TOP, BOTTOM)})
        for picture in (wide, narrow):
            reading = with_button(ideal_reading(), *SPOT_CHAPTER, 0, picture)
            assert failed(shots.judge(reading)) == {"holes"}

    def test_the_hole_one_pixel_off_to_the_right_fails(self) -> None:
        shifted = ideal(1, False)
        clear = {
            (x, y): (0, 0, 0, 0) for y in range(TOP, BOTTOM) for x in range(LEFT + 1, RIGHT + 1)
        }
        reading = with_button(ideal_reading(), *SPOT_MAIN, 1, with_pixels(shifted, clear))
        assert failed(shots.judge(reading)) == {"holes"}

    def test_the_four_corners_of_the_box_are_left_to_the_border(self) -> None:
        """A rounded border comes into the corners of the box: 8 pixels at most, in each
        direction. An opaque pixel just inside the corner square passes; one past it fails."""
        inside = [
            (LEFT, TOP),
            (LEFT + 7, TOP + 7),
            (RIGHT - 1, TOP),
            (RIGHT - 8, TOP + 7),
            (LEFT, BOTTOM - 1),
            (LEFT + 7, BOTTOM - 8),
            (RIGHT - 1, BOTTOM - 1),
            (RIGHT - 8, BOTTOM - 8),
        ]
        outside = [
            (LEFT + 8, TOP),
            (LEFT, TOP + 8),
            (RIGHT - 9, TOP),
            (RIGHT - 1, TOP + 8),
            (LEFT + 8, BOTTOM - 1),
            (LEFT, BOTTOM - 9),
            (RIGHT - 9, BOTTOM - 1),
            (RIGHT - 1, BOTTOM - 9),
        ]
        for x, y in inside:
            reading = with_button(
                ideal_reading(), *SPOT_CHAPTER, 1, with_pixels(ideal(1, True), {(x, y): OPAQUE})
            )
            assert failed(shots.judge(reading)) == set(), (x, y)
        for x, y in outside:
            reading = with_button(
                ideal_reading(), *SPOT_CHAPTER, 1, with_pixels(ideal(1, True), {(x, y): OPAQUE})
            )
            assert failed(shots.judge(reading)) == {"holes"}, (x, y)

    def test_the_ring_round_the_box_leaves_its_corners_out_too(self) -> None:
        """A transparent pixel on the ring, beside a corner of the box (where the border is
        rounded, and may be cut) is not judged: beyond that, it is."""
        ring = [(LEFT + 7, TOP - 1), (LEFT - 1, TOP + 7), (RIGHT - 8, BOTTOM), (RIGHT, BOTTOM - 8)]
        past = [(LEFT + 8, TOP - 1), (LEFT - 1, TOP + 8), (RIGHT - 9, BOTTOM), (RIGHT, BOTTOM - 9)]
        for x, y in ring:
            picture = with_pixels(ideal(1, True), {(x, y): (0, 0, 0, 0)})
            reading = with_button(ideal_reading(), *SPOT_CHAPTER, 1, picture)
            assert failed(shots.judge(reading)) == set(), (x, y)
        for x, y in past:
            picture = with_pixels(ideal(1, True), {(x, y): (0, 0, 0, 0)})
            reading = with_button(ideal_reading(), *SPOT_CHAPTER, 1, picture)
            assert failed(shots.judge(reading)) == {"holes"}, (x, y)

    def test_the_ring_must_be_opaque_at_200_and_more(self) -> None:
        """The fill of the most transparent state is 204 (#1F2937CC): 200 is the least."""
        for opacity, wanted in ((200, set()), (199, {"holes"})):
            picture = with_pixels(ideal(0, True), {(300, TOP - 1): (31, 41, 55, opacity)})
            reading = with_button(ideal_reading(), *SPOT_MAIN, 0, picture)
            assert failed(shots.judge(reading)) == wanted, opacity
        assert shots.OPAQUE_MIN == 200


# --------------------------------------------------------------------------- #
# The buttons that show nothing
# --------------------------------------------------------------------------- #
class TestThePlainButtons:
    @pytest.mark.parametrize("plain", [PLAIN_MAIN, PLAIN_CHAPTER])
    def test_a_button_that_shows_no_video_but_has_a_hole_fails(
        self, plain: tuple[int, int]
    ) -> None:
        reading = with_button(ideal_reading(), *plain, 0, ideal(0, True))
        verdicts = shots.judge(reading)
        assert failed(verdicts) == {"plain"}
        assert verdicts[PLAIN].detail.startswith("38052 pixels")  # 604 × 63, nothing opaque

    def test_one_pixel_of_a_hole_is_enough(self) -> None:
        for opacity, wanted in ((200, set()), (199, {"plain"})):
            picture = with_pixels(ideal(2, False), {(LEFT + 100, TOP + 20): (0, 0, 0, opacity)})
            reading = with_button(ideal_reading(), *PLAIN_MAIN, 2, picture)
            assert failed(shots.judge(reading)) == wanted, opacity

    def test_the_box_is_where_it_is_looked_at_not_elsewhere(self) -> None:
        """The corners of a rounded plain button are clear, as is anything outside the box."""
        changes = {(0, 0): (0, 0, 0, 0), (LEFT - 1, 30): (0, 0, 0, 0), (300, BOTTOM): (0, 0, 0, 0)}
        reading = with_button(
            ideal_reading(), *PLAIN_CHAPTER, 1, with_pixels(ideal(1, False), changes)
        )
        assert failed(shots.judge(reading)) == set()
        edge = {(LEFT, TOP): (0, 0, 0, 0)}  # the corner of the box itself is looked at
        reading = with_button(
            ideal_reading(), *PLAIN_CHAPTER, 1, with_pixels(ideal(1, False), edge)
        )
        assert failed(shots.judge(reading)) == {"plain"}

    def test_the_five_buttons_of_the_spots_are_not_among_them(self) -> None:
        """Their holes are the point of the disc: they are judged as holes only."""
        verdicts = judged()
        assert verdicts[PLAIN].ok and verdicts[HOLES].ok


# --------------------------------------------------------------------------- #
# The borders
# --------------------------------------------------------------------------- #
class TestTheBorders:
    def test_a_color_off_by_eight_levels_passes_and_nine_fails(self) -> None:
        for off, wanted in ((8, set()), (9, {"borders"})):
            picture = with_pixels(ideal(1, True), {(0, 30): (251 - off, 191, 36, 255)})
            reading = with_button(ideal_reading(), *SPOT_CHAPTER, 1, picture)
            verdicts = shots.judge(reading)
            assert failed(verdicts) == wanted, off
        assert shots.BORDER_MAX == 8

    def test_a_border_too_thick_fails_and_so_does_a_border_too_thin(self) -> None:
        thick = with_pixels(ideal(0, True), {(2, 30): (75, 85, 99, 255)})  # a third pixel of ring
        thin = with_pixels(ideal(0, True), {(1, 30): (31, 41, 55, 204)})  # fill where ring is
        for picture in (thick, thin):
            reading = with_button(ideal_reading(), *SPOT_CHAPTER, 0, picture)
            assert failed(shots.judge(reading)) == {"borders"}

    def test_only_the_rows_away_from_the_corners_and_the_text_are_read(self) -> None:
        """Rows 20 to 49: the first and the last of them count, the ones beside them do not."""
        assert shots.EDGE_ROWS == (20, 50)
        wrong = (0, 0, 0, 255)
        for y, wanted in ((19, set()), (20, {"borders"}), (49, {"borders"}), (50, set())):
            picture = with_pixels(ideal(2, True), {(0, y): wrong})
            reading = with_button(ideal_reading(), *SPOT_MAIN, 2, picture)
            assert failed(shots.judge(reading)) == wanted, y

    def test_a_state_that_has_the_border_of_another_fails(self) -> None:
        """The thin grey ring of the state at rest in the selected state: color and width."""
        reading = with_button(ideal_reading(), *SPOT_CHAPTER, 1, ideal(0, True))
        assert failed(shots.judge(reading)) == {"borders"}

    def test_the_fill_after_the_border_is_looked_at_as_well(self) -> None:
        """A picture whose border is right and whose fill is not (the wrong plate)."""
        picture = with_pixels(ideal(1, True), {(x, 30): (255, 0, 0, 255) for x in range(4, 8)})
        reading = with_button(ideal_reading(), *SPOT_CHAPTER, 1, picture)
        assert failed(shots.judge(reading)) == {"borders"}

    def test_the_fill_next_to_the_border_is_held_to_the_same_levels(self) -> None:
        """The fill of the state at rest, 204 of 255 opaque: 9 less is 8 levels off over white,
        and passes; 10 less is 9 levels off, and does not."""
        for opacity, wanted in ((204 - 9, set()), (204 - 10, {"borders"})):
            picture = with_pixels(ideal(0, True), {(2, 30): (31, 41, 55, opacity)})
            reading = with_button(ideal_reading(), *SPOT_CHAPTER, 0, picture)
            assert failed(shots.judge(reading)) == wanted, opacity

    def test_the_border_of_a_button_with_no_frame_is_not_this_judges(self) -> None:
        picture = with_pixels(ideal(1, False), {(0, 30): (0, 0, 0, 255)})
        reading = with_button(ideal_reading(), *PLAIN_MAIN, 1, picture)
        assert failed(shots.judge(reading)) == set()


# --------------------------------------------------------------------------- #
# The palettes
# --------------------------------------------------------------------------- #
class TestThePalettes:
    @pytest.mark.parametrize("menu", [0, 1])
    def test_255_entries_and_the_highest_254_pass_and_one_more_fails(self, menu: int) -> None:
        for entries, highest, wanted in (
            (255, 254, set()),
            (256, 254, {"palette"}),
            (255, 255, {"palette"}),
            (1, 0, set()),
        ):
            reading = with_page(ideal_reading(), menu, entries=entries, highest=highest)
            assert failed(shots.judge(reading)) == wanted, (entries, highest)

    def test_the_worst_of_the_two_pages_is_the_one_judged(self) -> None:
        reading = with_page(with_page(ideal_reading(), 0, entries=10, highest=9), 1, entries=256)
        verdicts = shots.judge(reading)
        assert failed(verdicts) == {"palette"}
        assert verdicts[PALETTE].detail == "up to 256 entries, the highest being 254"


# --------------------------------------------------------------------------- #
# What is counted
# --------------------------------------------------------------------------- #
class TestWhatIsCounted:
    def counted_only(self, reading: shots.Reading) -> shots.Verdict:
        verdicts = shots.judge(reading)
        assert len(verdicts) == 1 and verdicts[0].name.startswith(HEADS[COUNTED])
        assert not verdicts[0].ok
        return verdicts[0]

    @pytest.mark.parametrize("menu", [0, 1])
    def test_a_page_with_a_button_missing_or_one_more(self, menu: int) -> None:
        reading = ideal_reading()
        page = reading.pages[menu]
        less = with_page(reading, menu, buttons=page.buttons[:-1])
        more = with_page(reading, menu, buttons=(*page.buttons, page.buttons[0]))
        for found in (less, more):
            self.counted_only(found)

    def test_a_picture_of_a_button_of_another_size(self) -> None:
        picture = Picture(619, 110, bytes(619 * 110 * 4))
        self.counted_only(with_button(ideal_reading(), 1, 4, 2, picture))

    def test_a_background_that_is_not_the_same_on_both_menus(self) -> None:
        small = Picture(1280, 720, bytes(1280 * 720 * 4))
        verdict = self.counted_only(with_page(ideal_reading(), 1, background=small))
        assert "(1280, 720)" in verdict.detail and "(1920, 1080)" in verdict.detail

    def test_frames_of_another_size_or_a_frame_missing(self) -> None:
        frames = spot_frames()
        self.counted_only(replace(ideal_reading(), expected=frames[:4]))
        self.counted_only(replace(ideal_reading(), expected=(*frames, frames[0])))
        wide = Picture(605, 63, bytes(605 * 63 * 4))
        self.counted_only(replace(ideal_reading(), expected=(wide, *frames[1:])))


# --------------------------------------------------------------------------- #
# The grid
# --------------------------------------------------------------------------- #
class TestTheGrid:
    def noise(self, width: int = 700, height: int = 100) -> Picture:
        generator = random.Random(7)
        return Picture(
            width, height, bytes(generator.randrange(256) for _ in range(width * height * 4))
        )

    def test_the_means_are_those_of_a_plain_computation_cell_by_cell(self) -> None:
        picture = self.noise()
        box = (13, 9, 13 + 604, 9 + 63)
        found = shots.means(picture, box)
        columns, rows = shots.GRID
        assert len(found) == columns * rows
        for row in range(rows):
            for column in range(columns):
                x0 = 13 + 604 * column // columns
                x1 = 13 + 604 * (column + 1) // columns
                y0 = 9 + 63 * row // rows
                y1 = 9 + 63 * (row + 1) // rows
                pixels = [
                    picture.rgba[(y * picture.width + x) * 4 : (y * picture.width + x) * 4 + 3]
                    for y in range(y0, y1)
                    for x in range(x0, x1)
                ]
                wanted = tuple(sum(pixel[c] for pixel in pixels) / len(pixels) for c in range(3))
                assert found[row * columns + column] == pytest.approx(wanted), (row, column)

    def test_the_cells_cover_the_box_once_each_pixel_in_one_cell(self) -> None:
        """A picture whose every pixel is 1 in the red has the mean 1 in each cell, and a box that
        is one pixel wider than a cell has no empty cell."""
        ones = Picture(700, 100, bytes((1, 0, 0, 255)) * 700 * 100)
        assert set(shots.means(ones, (13, 9, 13 + 604, 9 + 63))) == {(1.0, 0.0, 0.0)}

    def test_the_alpha_is_not_a_color(self) -> None:
        clear = Picture(700, 100, bytes((10, 20, 30, 0)) * 700 * 100)
        assert set(shots.means(clear, (0, 0, 604, 63))) == {(10.0, 20.0, 30.0)}

    def test_the_distance_is_the_mean_gap_of_a_channel(self) -> None:
        assert shots.distance([(10.0, 20.0, 30.0)], [(13.0, 20.0, 25.0)]) == pytest.approx(8 / 3)
        one = [(0.0, 0.0, 0.0), (100.0, 100.0, 100.0)]
        two = [(0.0, 0.0, 0.0), (0.0, 0.0, 0.0)]
        assert shots.distance(one, two) == 50.0
        assert shots.distance(one, one) == 0.0

    def test_a_distance_between_lists_of_two_sizes_is_an_error_not_a_guess(self) -> None:
        with pytest.raises(ValueError):
            shots.distance([(0.0, 0.0, 0.0)], [(0.0, 0.0, 0.0)] * 2)


# --------------------------------------------------------------------------- #
# The thresholds, with the numbers they were set from
# --------------------------------------------------------------------------- #
class TestThresholds:
    """MEASURED on the quick disc of the tool, with the frames cut by ffmpeg and the first picture
    of each clip decoded by ffmpeg (``docs/QUALIFICATION.md``, §1): the five boxes are 8.3 levels
    off at most (4.8 on average) from their frames; a box is at least 32.5 levels nearer to its own
    than to another; the frames are 43.1 levels apart at the nearest and 106.6 at the farthest; the
    borders are 1 level off; no pixel of any hole is not clear and no pixel round it not opaque."""

    OWN, MARGIN, APART_NEAREST, APART_FARTHEST, BORDER = 8.3, 32.5, 43.1, 106.6, 1

    def test_the_numbers(self) -> None:
        assert shots.GRID == (16, 3)
        assert (shots.TOLERANCE, shots.MARGIN, shots.APART) == (25.0, 20.0, 30.0)
        assert (shots.CORNER, shots.OPAQUE_MIN, shots.EDGE_ROWS) == (8, 200, (20, 50))
        assert (shots.BORDER_MAX, shots.MAX_ENTRIES, shots.MAX_ID) == (8, 255, 254)

    def test_each_threshold_is_far_from_what_was_measured_and_from_a_wrong_picture(self) -> None:
        assert self.OWN * 3 <= shots.TOLERANCE  # three times the worst measured: the colors move
        assert shots.MARGIN <= self.MARGIN * 0.65  # a good disc is well above it
        assert shots.APART <= self.APART_NEAREST * 0.7
        assert self.BORDER * 8 <= shots.BORDER_MAX
        # a box that shows another picture is at least the distance between the two: far beyond
        assert shots.TOLERANCE < shots.APART
        assert self.APART_NEAREST < self.APART_FARTHEST

    def test_the_shift_of_the_colors_that_the_tolerance_allows_for(self) -> None:
        """``bdmvkit`` converts the background of a menu with BT.601 and tags it BT.709: a red of
        (200, 50, 50) comes out as (212, 62, 47), a green of (50, 200, 50) as (37, 176, 45)."""
        red_gap = (abs(200 - 212) + abs(50 - 62) + abs(50 - 47)) / 3
        green_gap = (abs(50 - 37) + abs(200 - 176) + abs(50 - 45)) / 3
        assert max(red_gap, green_gap) < shots.TOLERANCE
        assert max(red_gap, green_gap) > self.OWN  # the measured disc is a little under that
