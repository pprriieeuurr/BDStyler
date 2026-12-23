"""The interactive graphics stream of a pop-up menu (``bdmv/popup_stream.py``): how what lies around
the buttons is cut, how the pictures are coded, and what the segments say.

The stream is read back with the readers of ``popup_support.py``, made from the format; the numbers
expected are those of the format, worked out by hand.
"""

from __future__ import annotations

import random
from collections.abc import Iterator, Sequence
from dataclasses import replace
from itertools import combinations, pairwise
from typing import ClassVar

import pytest

from bdstyler.bdmv.popup_stream import (
    MAX_GROUPS,
    Part,
    PopupError,
    PopupPage,
    PopupPictures,
    Program,
    Segment,
    page_of,
    parts_around,
    places_left_empty,
    segments,
)
from bdstyler.models import Rect

from .popup_support import (
    BAR,
    CLEAR,
    END,
    ICS,
    NORMAL,
    ODS,
    PDS,
    Color,
    ReadGroup,
    ReadPage,
    flat,
    painted,
    pixels_of,
    popup_button,
    read_composition,
    read_objects,
    read_palette,
    shown,
)

FRAME = (320, 180)
#: The code of the rate in the stream: 23.976 pictures a second.
RATE = 1
#: A command as any other, which the stream carries as it is.
COMMAND = bytes(range(12))


def bar(size: tuple[int, int], rect: Rect, buttons: Sequence[Rect]) -> bytes:
    """A bar with a hole at each button: what the menu shows around them."""
    return painted(size, (rect, BAR), *((button, CLEAR) for button in buttons))


# --------------------------------------------------------------------------- #
# What lies around the buttons
# --------------------------------------------------------------------------- #
def cut(size: tuple[int, int], buttons: Sequence[Rect], rect: Rect | None = None) -> list[Part]:
    """The parts of a bar (as large as the frame when ``rect`` is not given) around ``buttons``,
    once checked against what every player asks for: inside the frame, not over a button nor over
    one another, 8 pixels wide and high at least; and each shows what is there in the menu.
    """
    frame = Rect(0, 0, *size)
    panel = bar(size, rect or frame, buttons)
    parts = parts_around(panel, size, buttons)
    for part in parts:
        assert frame.contains(part.rect)
        assert part.rect.width >= 8 and part.rect.height >= 8
        assert not any(part.rect.intersects(button) for button in buttons)
        line = 4 * part.rect.width
        for row in range(part.rect.height):
            at = 4 * ((part.rect.y + row) * size[0] + part.rect.x)
            assert part.picture[row * line : (row + 1) * line] == panel[at : at + line]
    assert not any(one.rect.intersects(other.rect) for one, other in combinations(parts, 2))
    return parts


def lost(size: tuple[int, int], buttons: Sequence[Rect], rect: Rect | None = None) -> int:
    """How many pixels of the bar no part shows: the movie is seen through them. With a bar as
    large as the frame, they are those of the places that the plan of the disc is told of."""
    drawn = pixels_of(size, cut(size, buttons, rect))
    wanted = bar(size, rect or Rect(0, 0, *size), buttons)
    count = sum(one != other for one, other in zip(drawn[3::4], wanted[3::4], strict=True))
    if rect is None:
        empty = places_left_empty(size, buttons)
        assert count == sum(place.width * place.height for place in empty)
        assert all(0 < min(place.width, place.height) < 8 for place in empty)
    return count


def out_of_reach(size: tuple[int, int], buttons: Sequence[Rect]) -> int:
    """How many free pixels no square of 8 pixels can cover without going under a button: no part
    can show them, however the frame is cut."""
    width, height = size
    free = [bytearray(b"\1" * width) for _ in range(height)]
    for button in buttons:
        for row in free[button.y : button.bottom]:
            row[button.x : button.right] = bytes(button.width)
    reached = [bytearray(width) for _ in range(height)]
    for y in range(height - 7):
        columns = [min(column) for column in zip(*free[y : y + 8], strict=True)]
        for x in range(width - 7):
            if all(columns[x : x + 8]):
                for row in reached[y : y + 8]:
                    row[x : x + 8] = b"\1" * 8
    return sum(map(sum, free)) - sum(map(sum, reached))


class TestTheCut:
    def test_without_a_button_in_the_way_the_bar_is_one_part(self) -> None:
        (part,) = cut(FRAME, [Rect(10, 10, 60, 20)], Rect(20, 100, 280, 60))
        assert part.rect == Rect(20, 100, 280, 60)
        assert part.picture == flat(part.rect, BAR)

    def test_around_one_button_there_are_four_parts(self) -> None:
        button, around = Rect(100, 120, 80, 24), Rect(20, 100, 280, 60)
        assert [part.rect for part in cut(FRAME, [button], around)] == [
            Rect(20, 100, 280, 20),  # above
            Rect(20, 120, 80, 24),  # before
            Rect(180, 120, 120, 24),  # after
            Rect(20, 144, 280, 16),  # below
        ]

    def test_a_row_has_a_part_before_each_button_and_one_after_the_last(self) -> None:
        """So few parts for a menu whose rows are aligned: what a title of 60 chapters can hold."""
        row = [Rect(20 + 50 * place, 60, 40, 24) for place in range(5)]
        below = [Rect(20 + 70 * place, 100, 60, 24) for place in range(4)]
        parts = [part.rect for part in cut(FRAME, [*row, *below])]
        assert len(parts) == (1 + 6) + (1 + 5) + 1
        assert parts[0] == Rect(0, 0, 320, 60) and parts[-1] == Rect(0, 124, 320, 56)
        assert lost(FRAME, [*row, *below]) == 0

    def test_buttons_that_touch_are_not_cut_apart(self) -> None:
        """A list without a gap between its lines: one part on each side of it, whatever its
        length."""
        column = [Rect(100, 20 + 20 * line, 80, 20) for line in range(7)]
        assert [part.rect for part in cut(FRAME, column)] == [
            Rect(0, 0, 320, 20),
            Rect(0, 20, 100, 140),
            Rect(180, 20, 140, 140),
            Rect(0, 160, 320, 20),
        ]

    @pytest.mark.parametrize("lower", range(1, 24))
    def test_buttons_of_a_row_that_are_not_aligned_leave_no_gap(self, lower: int) -> None:
        """A button moved by hand by 3 pixels: the bar used to be missing on these 3 rows, from one
        end of it to the other, above the button and below its neighbor."""
        row = [Rect(40, 60, 100, 30), Rect(180, 60 + lower, 100, 30)]
        assert lost(FRAME, row) == 0

    @pytest.mark.parametrize("wider", range(1, 24))
    def test_nor_do_those_of_a_column(self, wider: int) -> None:
        column = [Rect(60, 20, 100, 30), Rect(60 + wider, 70, 100, 30), Rect(60, 120, 90, 31)]
        assert lost(FRAME, column) == 0

    def test_nor_do_two_rows_that_have_other_columns(self) -> None:
        """No cut goes from the top to the bottom between their buttons: the one that parts the two
        rows stays 8 pixels away from the lowest of the first and from the highest of the second."""
        row = [Rect(20, 30, 80, 24), Rect(110, 33, 80, 24), Rect(200, 30, 80, 24)]
        assert lost(FRAME, [*row, Rect(20, 76, 120, 24), Rect(150, 73, 130, 24)]) == 0

    def test_nor_do_two_columns_whose_rows_are_not_aligned(self) -> None:
        """The rows are too close to each other to be parted without a loss, the columns are not:
        the panel is cut down between them, though it could have been cut across."""
        left = [Rect(20, 30, 80, 24), Rect(20, 70, 80, 24)]
        right = [Rect(110, 33, 80, 24), Rect(110, 73, 80, 24)]
        assert lost(FRAME, left + right) == 0

    def test_a_column_is_parted_from_its_neighbors_before_its_rows_are(self) -> None:
        """Its two buttons are 6 pixels apart, which nothing can fill. A cut between them, from side
        to side, would take the 3 pixels below the button beside them too."""
        column = [Rect(20, 30, 80, 24), Rect(20, 60, 80, 24)]
        beside = [Rect(120, 30, 80, 26), Rect(220, 30, 80, 29)]
        assert lost(FRAME, column + beside) == 6 * 80

    def test_rows_too_close_for_that_only_lose_what_lies_beside_a_button(self) -> None:
        """8 pixels between the two rows at their nearest: the 2 pixels above the button of the
        second one that is lower, along this button and no further."""
        row = [Rect(20, 30, 80, 24), Rect(110, 33, 80, 24), Rect(200, 30, 80, 24)]
        assert lost(FRAME, [*row, Rect(20, 65, 120, 24), Rect(150, 67, 130, 24)]) == 2 * 130

    @pytest.mark.parametrize("gap", range(1, 8))
    def test_only_the_gap_between_two_buttons_that_nearly_touch_stays_empty(self, gap: int) -> None:
        """No decoder is asked for an object less than 8 pixels wide or high."""
        beside = [Rect(40, 60, 100, 30), Rect(140 + gap, 60, 100, 30)]
        assert lost(FRAME, beside) == gap * 30
        below = [Rect(40, 60, 100, 30), Rect(40, 90 + gap, 100, 30)]
        assert lost(FRAME, below) == gap * 100

    def test_eight_pixels_are_enough_for_a_part(self) -> None:
        buttons = [Rect(8, 8, 100, 30), Rect(116, 8, 100, 30), Rect(8, 46, 100, 30)]
        assert lost(FRAME, buttons) == 0

    @pytest.mark.parametrize(
        "button",
        [
            Rect(0, 0, 80, 30),
            Rect(240, 150, 80, 30),
            Rect(0, 60, 320, 30),
            Rect(100, 0, 60, 180),
        ],
        ids=["top left", "bottom right", "from side to side", "from top to bottom"],
    )
    def test_a_button_at_the_edge_of_the_frame(self, button: Rect) -> None:
        assert lost(FRAME, [button]) == 0

    def test_nothing_is_left_around_a_button_as_large_as_the_frame(self) -> None:
        assert cut(FRAME, [Rect(0, 0, *FRAME)]) == []

    def test_buttons_laid_like_the_sails_of_a_windmill(self) -> None:
        """No line goes from one side to the other without crossing one of them."""
        sails = [
            Rect(100, 40, 80, 30),
            Rect(190, 40, 30, 60),
            Rect(140, 110, 80, 30),
            Rect(100, 80, 30, 60),
        ]
        assert lost(FRAME, sails) == 0

    def test_a_menu_without_a_bar_has_no_part(self) -> None:
        panel = bytes(4 * FRAME[0] * FRAME[1])
        assert parts_around(panel, FRAME, [Rect(40, 60, 100, 30)]) == []

    def test_the_color_of_what_is_transparent_does_not_count(self) -> None:
        panel = b"\xff\xff\xff\x00" * (FRAME[0] * FRAME[1])
        assert parts_around(panel, FRAME, [Rect(40, 60, 100, 30)]) == []

    def test_captions_far_from_each_other_are_not_one_large_part(self) -> None:
        """They would only take the memory of the player."""
        top, bottom = Rect(30, 20, 90, 12), Rect(200, 150, 60, 12)
        panel = painted(FRAME, (top, NORMAL), (bottom, NORMAL))
        parts = parts_around(panel, FRAME, [])
        assert [part.rect for part in parts] == [top, bottom]
        assert [part.picture for part in parts] == [flat(top, NORMAL), flat(bottom, NORMAL)]

    def test_the_lines_of_a_text_are_one_part(self) -> None:
        lines = [Rect(30, 20 + 24 * line, 90 - 20 * line, 12) for line in range(3)]
        (part,) = parts_around(painted(FRAME, *((line, NORMAL) for line in lines)), FRAME, [])
        assert part.rect == Rect(30, 20, 90, 60)

    @pytest.mark.parametrize("corner", [(0, 0), (319, 0), (0, 179), (319, 179), (39, 59)])
    def test_a_dot_is_made_a_part_that_a_decoder_takes(self, corner: tuple[int, int]) -> None:
        """8 pixels wide and high, within the frame and not under the button beside it."""
        buttons = [Rect(40, 60, 100, 30)]
        dot = Rect(*corner, 1, 1)
        panel = painted(FRAME, (dot, NORMAL))
        (part,) = parts_around(panel, FRAME, buttons)
        assert (part.rect.width, part.rect.height) == (8, 8)
        assert part.rect.contains(dot) and Rect(0, 0, *FRAME).contains(part.rect)
        assert not part.rect.intersects(buttons[0])
        assert pixels_of(FRAME, [part]) == panel

    def test_a_picture_of_another_size_is_refused(self) -> None:
        with pytest.raises(ValueError, match="320 x 180"):
            parts_around(bytes(4 * 320 * 179), FRAME, [])


SMALL = (240, 150)


def rows_of(chance: random.Random, uneven: int) -> Iterator[Rect]:
    """Rows of buttons that touch or not, each moved and made higher by ``uneven`` at most."""
    top = chance.randrange(30)
    while top < SMALL[1] - 45:
        left, height = chance.randrange(40), chance.randrange(16, 26)
        while left < SMALL[0] - 50:
            width = chance.randrange(20, 48)
            y = max(0, top + chance.randint(-uneven, uneven))
            yield Rect(left, y, width, height + chance.randint(-uneven, uneven))
            left += width + chance.choice([0, 8, 12, 20])
        top += height + 3 * uneven + chance.choice([0, 9, 16, 24])


def scattered(chance: random.Random) -> Iterator[Rect]:
    """Buttons anywhere, which do not overlap."""
    taken: list[Rect] = []
    for _ in range(12):
        rect = Rect(
            chance.randrange(SMALL[0] - 40),
            chance.randrange(SMALL[1] - 30),
            chance.randrange(8, 40),
            chance.randrange(8, 30),
        )
        if not any(rect.intersects(other) for other in taken):
            taken.append(rect)
            yield rect


class TestAnyMenu:
    """Menus made at random (always the same ones): parts never overlap anything (:func:`cut` checks
    it) and miss next to nothing."""

    @pytest.mark.parametrize("seed", range(25))
    def test_aligned_rows_lose_nothing(self, seed: int) -> None:
        buttons = list(rows_of(random.Random(seed), 0))
        assert lost(SMALL, buttons) == out_of_reach(SMALL, buttons)

    @pytest.mark.parametrize("seed", range(25))
    def test_uneven_rows_never_lose_a_whole_line(self, seed: int) -> None:
        """At the worst, rows too close to each other: here and there, less than 8 pixels along a
        button. Cut along each of the edges, they lost ten times as much."""
        buttons = list(rows_of(random.Random(seed), 3))
        missing = lost(SMALL, buttons) - out_of_reach(SMALL, buttons)
        assert 0 <= missing <= 0.035 * SMALL[0] * SMALL[1]

    @pytest.mark.parametrize("seed", range(25))
    def test_nor_do_scattered_buttons(self, seed: int) -> None:
        buttons = list(scattered(random.Random(seed)))
        missing = lost(SMALL, buttons) - out_of_reach(SMALL, buttons)
        assert 0 <= missing <= 0.01 * SMALL[0] * SMALL[1]


# --------------------------------------------------------------------------- #
# The pictures
# --------------------------------------------------------------------------- #
def menu_of(
    *rects: Rect,
    size: tuple[int, int] = FRAME,
    default: int = 0,
    around: Rect | None = None,
) -> PopupPictures:
    """A menu whose buttons are named "a", "b"…; ``around``: its bar."""
    buttons = tuple(popup_button(chr(97 + number), rect) for number, rect in enumerate(rects))
    parts = tuple(cut(size, rects, around)) if around is not None else ()
    return PopupPictures(size, buttons[default].id, buttons, parts)


def stream_of(
    page: PopupPage | PopupPictures, programs: dict[str, Program] | None = None
) -> list[Segment]:
    """The stream of a menu, the buttons that ``programs`` does not name running nothing."""
    page = page if isinstance(page, PopupPage) else page_of(page)
    idle = {button.id: Program() for button in page.pictures.buttons}
    return segments(page, idle | (programs or {}), RATE)


ROW = (Rect(40, 100, 60, 24), Rect(110, 100, 60, 24), Rect(180, 100, 100, 24))
AROUND = Rect(20, 80, 280, 80)


class TestThePictures:
    def test_the_player_shows_the_menu_that_was_drawn(self) -> None:
        """Every pixel of the frame, the parts and the buttons put together again: Y, Cr and Cb
        worked out by hand from the colors (BT.709, black at 16, white at 235)."""
        coded = {CLEAR: (16, 128, 128, 0), BAR: (42, 120, 137, 192), NORMAL: (75, 123, 133, 255)}
        drawn = painted(FRAME, (AROUND, BAR), *((rect, NORMAL) for rect in ROW))
        found = shown(stream_of(menu_of(*ROW, around=AROUND)))
        assert found == [
            coded[drawn[at], drawn[at + 1], drawn[at + 2], drawn[at + 3]]
            for at in range(0, len(drawn), 4)
        ]

    def test_each_state_of_a_button_has_its_own_picture(self) -> None:
        stream = stream_of(menu_of(*ROW, around=AROUND))
        objects, palette = read_objects(stream), read_palette(stream[1].payload)
        for group in page_read(stream).groups[:3]:
            (button,) = group.buttons
            found = [
                {palette[entry] for entry in objects[first].pixels}
                for first, _ in (button.normal, button.selected, button.activated)
            ]
            # gray, blue and white
            assert found == [{(75, 123, 133, 255)}, {(90, 96, 191, 255)}, {(231, 128, 128, 255)}]

    def test_only_the_selected_button_changes(self) -> None:
        page = page_of(menu_of(*ROW, around=AROUND))
        stream = stream_of(page)
        both = zip(shown(stream), shown(stream, selected=1), strict=True)
        changed = [at for at, (idle, selected) in enumerate(both) if idle != selected]
        assert changed == [
            y * FRAME[0] + x
            for y in range(ROW[1].y, ROW[1].bottom)
            for x in range(ROW[1].x, ROW[1].right)
        ]

    @pytest.mark.parametrize(
        ("color", "entry"),
        [
            ((255, 255, 255, 255), (235, 128, 128)),
            ((0, 0, 0, 255), (16, 128, 128)),
            ((255, 0, 0, 255), (63, 240, 102)),
            ((0, 255, 0, 255), (173, 26, 42)),
            ((0, 0, 255, 255), (32, 118, 240)),
        ],
        ids=["white", "black", "red", "green", "blue"],
    )
    def test_the_colors_are_those_of_high_definition(
        self, color: Color, entry: tuple[int, int, int]
    ) -> None:
        """Y, Cr, Cb of the color bars in BT.709, black at 16 and white at 235; the entry 0 is what
        is transparent."""
        rect = Rect(0, 0, 16, 16)
        same = flat(rect, color)
        plain = replace(popup_button("a", rect), normal=same, selected=same, activated=same)
        page = page_of(PopupPictures(FRAME, "a", (plain,)))
        palette = read_palette(page.palette)
        assert palette[0][3] == 0
        assert palette == {0: palette[0], 1: (*entry, 255)}

    def test_what_is_half_transparent_stays_so(self) -> None:
        stream = stream_of(menu_of(*ROW, around=AROUND))
        opacities = {entry[3] for entry in read_palette(stream[1].payload).values()}
        assert opacities == {0, BAR[3], 255}

    def test_transparent_pixels_of_any_color_are_the_entry_0(self) -> None:
        rect = Rect(10, 10, 16, 8)
        unseen = b"".join(bytes([k, 255 - k, 2 * k, 0]) for k in range(16 * 8))
        button = replace(popup_button("a", rect), normal=unseen)
        stream = stream_of(PopupPictures(FRAME, "a", (button,)))
        assert read_objects(stream)[0].pixels == bytes(16 * 8)

    def test_no_more_colors_than_a_player_takes(self) -> None:
        """All the pictures share one palette: 254 colors beside the transparent one, and the entry
        255 is not defined (a set-top player showed no button of a menu that had it)."""
        rect = Rect(40, 40, 128, 64)
        chance = random.Random(3)
        noisy = b"".join(
            bytes([*(chance.randrange(256) for _ in range(3)), 255]) for _ in range(128 * 64)
        )
        rich = replace(popup_button("a", rect), normal=noisy)
        page = page_of(PopupPictures(FRAME, "a", (rich,)))
        entries = read_palette(page.palette)
        assert set(entries) <= set(range(255)) and len(entries) > 200
        used = set().union(*(each.pixels for each in read_objects(stream_of(page)).values()))
        assert used <= set(entries)

    def test_the_three_states_of_a_button_have_its_size(self) -> None:
        stream = stream_of(menu_of(*ROW, around=AROUND))
        objects = read_objects(stream)
        for group, rect in zip(page_read(stream).groups[:3], ROW, strict=True):
            (button,) = group.buttons
            states = (button.normal, button.selected, button.activated)
            assert len(set(states)) == 3
            for first, last in states:
                assert first == last  # no animation
                assert (objects[first].width, objects[first].height) == (rect.width, rect.height)

    def test_a_large_picture_is_carried_by_several_segments(self) -> None:
        """A PES packet says its length in 16 bits: a segment is 65,535 bytes at most, all counted.
        A picture that nothing compresses, 200 × 400, takes two."""
        size, rect = (640, 480), Rect(16, 16, 200, 400)
        chance = random.Random(4)
        colors = [bytes([10 * k, 255 - 10 * k, 128, 255]) for k in range(20)]
        noisy = b"".join(chance.choice(colors) for _ in range(rect.width * rect.height))
        rich = replace(popup_button("a", rect), normal=noisy)
        stream = stream_of(PopupPictures(size, "a", (rich,)))
        first, second, *others = [each for each in stream if each.kind == ODS]
        assert [each.payload[:4] for each in (first, second)] == [
            b"\x00\x00\x00\x80",  # object 0, its beginning
            b"\x00\x00\x00\x40",  # object 0, its end
        ]
        assert [each.payload[:4] for each in others] == [b"\x00\x01\x00\xc0", b"\x00\x02\x00\xc0"]
        # with the 3 bytes of the segment and the 13 of the header of its packet
        assert max(len(each.payload) for each in stream) + 3 + 13 <= 0xFFFF
        assert first.payload[4:7] != bytes(3)
        assert len(set(read_objects(stream)[0].pixels)) == 20
        assert second.dts == first.dts  # one picture, decoded at once
        assert second.pts > second.dts


def page_read(stream: Sequence[Segment]) -> ReadPage:
    (page,) = read_composition(stream[0].payload).pages
    return page


# --------------------------------------------------------------------------- #
# The segments
# --------------------------------------------------------------------------- #
class TestTheComposition:
    def test_it_is_preloaded_and_waits_for_the_popup_key(self) -> None:
        """The byte that makes a pop-up menu, 0xC0; and no time-out: the menu stays until it is
        closed."""
        stream = stream_of(menu_of(*ROW, around=AROUND))
        composition = read_composition(stream[0].payload)
        assert composition.preloaded and composition.popup
        assert stream[0].payload[12] == 0xC0
        assert composition.user_timeout == 0
        assert composition.state == 2  # an epoch starts here
        assert len(composition.pages) == 1 and composition.pages[0].id == 0

    @pytest.mark.parametrize("size", [(1920, 1080), (1280, 720)])
    @pytest.mark.parametrize("rate", [1, 2, 3, 4, 6, 7])
    def test_its_size_and_its_rate_are_those_of_the_movie(
        self, size: tuple[int, int], rate: int
    ) -> None:
        """On set-top players, a menu of another size than the movie is absent or out of place."""
        page = page_of(menu_of(*ROW, size=size))
        idle = {name: Program() for name in "abc"}
        composition = read_composition(segments(page, idle, rate)[0].payload)
        assert (composition.size, composition.rate) == (size, rate)

    def test_each_button_is_alone_in_its_group(self) -> None:
        """A player shows one button of a group at a time; and the areas of two groups may not
        overlap."""
        stream = stream_of(menu_of(*ROW, around=AROUND))
        page, objects = page_read(stream), read_objects(stream)
        assert [len(group.buttons) for group in page.groups] == [1] * len(page.groups)
        assert [group.default for group in page.groups] == [g.buttons[0].id for g in page.groups]
        numbers = [group.buttons[0].id for group in page.groups]
        assert len(set(numbers)) == len(numbers) and max(numbers) <= 0x1FDF
        areas = []
        for (each,) in (group.buttons for group in page.groups):
            drawn = objects[each.normal[0]]
            areas.append(Rect(*each.place, drawn.width, drawn.height))
        assert not any(one.intersects(other) for one, other in combinations(areas, 2))
        assert all(Rect(0, 0, *FRAME).contains(area) for area in areas)

    def test_the_buttons_are_at_their_places_and_none_runs_by_itself(self) -> None:
        page = page_read(stream_of(menu_of(*ROW, around=AROUND)))
        buttons = [group.buttons[0] for group in page.groups[:3]]
        assert [button.place for button in buttons] == [(rect.x, rect.y) for rect in ROW]
        assert {button.auto for group in page.groups for button in group.buttons} == {0}
        assert {button.repeated for button in buttons} == {(0, 0)}
        assert {button.sounds for button in buttons} == {(0xFF, 0xFF)}  # no sound effect

    @pytest.mark.parametrize("default", [0, 1, 2])
    def test_the_button_selected_as_the_menu_opens(self, default: int) -> None:
        page = page_read(stream_of(menu_of(*ROW, default=default, around=AROUND)))
        assert page.selected == default
        assert page.activated == 0xFFFF  # none is pressed by itself

    def test_the_arrows_go_where_they_are_told(self) -> None:
        a = popup_button("a", ROW[0], (None, "c", None, "b"))
        b = popup_button("b", ROW[1], ("c", None, "a", "c"))
        c = popup_button("c", ROW[2], ("a", "b", "b", None))
        page = page_read(stream_of(PopupPictures(FRAME, "a", (a, b, c))))
        # up, down, left, right; a key that does nothing leads to the button itself
        assert [group.buttons[0].neighbors for group in page.groups] == [
            (0, 2, 0, 1),
            (2, 1, 0, 2),
            (0, 1, 1, 2),
        ]

    def test_a_part_does_nothing_and_no_key_leads_to_it(self) -> None:
        stream = stream_of(menu_of(*ROW, default=1, around=AROUND))
        groups = [group.buttons[0] for group in page_read(stream).groups]
        buttons, parts = groups[:3], groups[3:]
        assert len(parts) == 6  # above, below, and four in the row
        assert not {to for button in buttons for to in button.neighbors} & {p.id for p in parts}
        for part in parts:
            assert part.commands == ()
            assert part.digit == 0xFFFF  # not a number of the remote
            assert part.normal == part.selected == part.activated
            assert part.neighbors == (1, 1, 1, 1)  # selected with a mouse, any arrow leaves it

    def test_the_digits_of_the_remote_are_the_buttons_from_1(self) -> None:
        page = page_read(stream_of(menu_of(*ROW, around=AROUND)))
        assert [group.buttons[0].digit for group in page.groups[:3]] == [1, 2, 3]

    def test_each_button_carries_its_own_commands(self) -> None:
        run = {"a": Program((COMMAND,)), "c": Program((COMMAND, COMMAND[::-1]))}
        page = page_read(stream_of(menu_of(*ROW), run))
        assert [group.buttons[0].commands for group in page.groups] == [
            (COMMAND,),
            (),
            (COMMAND, COMMAND[::-1]),
        ]

    def test_no_key_of_the_remote_is_refused(self) -> None:
        assert page_read(stream_of(menu_of(*ROW))).masked == bytes(8)


#: "Enable button": the command that shows and selects a button of the page.
ENABLE = bytes.fromhex("31800004")
JUMP, END_OF_MENU = b"jump".ljust(12, b"\0"), b"close".ljust(12, b"\0")


class TestTheRelays:
    """A button that a set-top player leaves at its jump has the rest done by another one: a second
    button in its group. It does it itself too, for libbluray, which goes on after the jump."""

    RUN: ClassVar[dict[str, Program]] = {
        "a": Program((COMMAND, JUMP), after=(END_OF_MENU,)),
        "c": Program((JUMP,), after=(COMMAND, END_OF_MENU)),
    }

    @pytest.fixture
    def groups(self) -> list[ReadGroup]:
        """Those of three buttons in a bar, the first and the last one having a relay."""
        return list(page_read(stream_of(menu_of(*ROW, around=AROUND), self.RUN)).groups)

    def test_only_the_buttons_that_need_one_have_a_relay(self, groups: list[ReadGroup]) -> None:
        assert [len(group.buttons) for group in groups] == [2, 1, 2, *[1] * 6]
        assert [group.default for group in groups] == list(range(9))  # shown as the menu opens
        assert [group.buttons[0].id for group in groups] == list(range(9))
        # numbered after everything else, the six parts of the bar included
        assert [groups[place].buttons[1].id for place in (0, 2)] == [9, 10]

    def test_a_button_enables_its_relay_just_before_it_jumps(self, groups: list[ReadGroup]) -> None:
        first, _, last = (group.buttons[0] for group in groups[:3])
        assert first.commands[:3] == (COMMAND, ENABLE + b"\0\0\0\x09" + bytes(4), JUMP)
        assert last.commands[:2] == (ENABLE + b"\0\0\0\x0a" + bytes(4), JUMP)

    def test_what_it_runs_after_the_jump_is_what_its_relay_runs(
        self, groups: list[ReadGroup]
    ) -> None:
        for place, jump in ((0, 2), (2, 1)):
            button, relay = groups[place].buttons
            assert button.commands[jump + 1 :] == relay.commands

    def test_the_relay_puts_its_button_back_then_does_the_rest(
        self, groups: list[ReadGroup]
    ) -> None:
        assert groups[0].buttons[1].commands == (ENABLE + bytes(4) + bytes(4), END_OF_MENU)
        assert groups[2].buttons[1].commands == (
            ENABLE + b"\0\0\0\x02" + bytes(4),
            COMMAND,
            END_OF_MENU,
        )

    def test_it_runs_by_itself_and_no_key_leads_to_it(self, groups: list[ReadGroup]) -> None:
        for place in (0, 2):
            button, relay = groups[place].buttons
            assert (button.auto, relay.auto) == (0, 0x80)
            assert (button.digit, relay.digit) == (place + 1, 0xFFFF)
        relays = {9, 10}
        for group in groups:
            for each in group.buttons:
                assert not (relays - {each.id}) & set(each.neighbors)

    def test_the_arrows_lead_from_it_where_they_lead_from_its_button(self) -> None:
        """One that leads nowhere, or back to the button, names the button that it leaves: the
        format lets it name no other button of the same group."""
        a = popup_button("a", ROW[0], ("a", "c", None, "b"))
        b = popup_button("b", ROW[1], ("c", None, "a", "c"))
        c = popup_button("c", ROW[2], ("a", "b", "b", None))
        groups = page_read(stream_of(PopupPictures(FRAME, "a", (a, b, c)), self.RUN)).groups
        # up, down, left, right
        assert [each.neighbors for each in groups[0].buttons] == [(0, 2, 0, 1), (3, 2, 3, 1)]
        assert [each.neighbors for each in groups[2].buttons] == [(0, 1, 1, 2), (0, 1, 1, 4)]

    def test_nothing_moves_on_the_screen_when_it_takes_the_place(self) -> None:
        """Its pictures are those of its button, not copies: nothing more to decode."""
        page = page_of(menu_of(*ROW, around=AROUND))
        without, stream = stream_of(page), stream_of(page, self.RUN)
        assert stream[1:] == without[1:]
        for group in page_read(stream).groups[:3]:
            seen = {
                (each.place, each.normal, each.selected, each.activated, each.repeated, each.sounds)
                for each in group.buttons
            }
            assert len(seen) == 1

    def test_the_groups_are_counted_and_the_relays_are_not(self) -> None:
        """As many groups as a page can have, a relay in each."""
        full = page_of(menu_of(*crowd(MAX_GROUPS), size=(1920, 1080)))
        run = {each.id: Program((JUMP,), after=(END_OF_MENU,)) for each in full.pictures.buttons}
        groups = page_read(stream_of(full, run)).groups
        assert [group.buttons[1].id for group in groups] == list(range(255, 510))


def ticks(pixels: int, bytes_a_second: int) -> float:
    return 90_000 * pixels / bytes_a_second


class TestTheTimes:
    """The model of the decoder: the pictures are decoded one after the other at 64 Mbit/s, the
    frame is drawn at 128."""

    def test_the_composition_comes_first_then_the_palette_the_pictures_and_the_end(self) -> None:
        stream = stream_of(menu_of(*ROW, around=AROUND))
        kinds = [segment.kind for segment in stream]
        assert kinds == [ICS, PDS, *[ODS] * (3 * 3 + 6), END]
        assert stream[-1].payload == b""
        numbers = [each.payload[:2] for each in stream if each.kind == ODS]
        assert numbers == [number.to_bytes(2, "big") for number in range(15)]

    def test_each_picture_has_the_time_that_its_decoding_takes(self) -> None:
        stream = stream_of(menu_of(*ROW, around=AROUND))
        pictures = [segment for segment in stream if segment.kind == ODS]
        assert pictures[0].dts >= stream[1].pts  # its palette is there
        for segment, drawn in zip(pictures, read_objects(stream).values(), strict=True):
            needed = ticks(drawn.width * drawn.height, 8_000_000)
            assert needed <= segment.pts - segment.dts < needed + 1
        for one, after in pairwise(pictures):
            assert after.dts == one.pts
        assert stream[-1].pts == stream[-1].dts == pictures[-1].pts

    @pytest.mark.parametrize(
        ("size", "clearing"), [((1920, 1080), 11_664), ((1280, 720), 5_184)], ids=["1080", "720"]
    )
    def test_the_menu_is_there_once_the_frame_is_cleared_and_drawn(
        self, size: tuple[int, int], clearing: int
    ) -> None:
        """Clearing 1920 × 1080 pixels takes 11,664 ticks; the discs of the studios give as much."""
        around = Rect(0, size[1] - 200, size[0], 200)
        buttons = [Rect(100 + 300 * k, size[1] - 150, 250, 100) for k in range(3)]
        stream = stream_of(menu_of(*buttons, size=size, around=around))
        composition, *_, end = stream
        assert composition.dts == 0  # it is decoded first
        assert composition.pts >= end.pts + clearing + ticks(around.width * 200, 16_000_000)
        assert composition.pts < 90_000  # a menu of this size is ready in less than a second

    def test_time_never_goes_back(self) -> None:
        stream = stream_of(menu_of(*ROW, around=AROUND))
        assert all(segment.pts >= segment.dts >= 0 for segment in stream)
        assert all(one.dts <= after.dts for one, after in pairwise(stream))


# --------------------------------------------------------------------------- #
# What the format does not allow
# --------------------------------------------------------------------------- #
def crowd(count: int) -> list[Rect]:
    """That many buttons of 8 × 8 pixels, 8 pixels apart."""
    return [Rect(16 * (k % 100), 16 * (k // 100), 8, 8) for k in range(count)]


class TestRefusals:
    def test_a_menu_without_a_button(self) -> None:
        with pytest.raises(PopupError, match="au moins un bouton"):
            page_of(PopupPictures(FRAME, "", ()))

    def test_a_page_counts_its_groups_in_one_byte(self) -> None:
        size = (1920, 1080)
        full = page_of(menu_of(*crowd(MAX_GROUPS), size=size))
        assert MAX_GROUPS == 255
        assert len(page_read(stream_of(full)).groups) == 255
        with pytest.raises(PopupError, match="256 morceaux à afficher, 255 au plus"):
            page_of(menu_of(*crowd(256), size=size))

    def test_the_parts_count_as_the_buttons(self) -> None:
        size = (1920, 1080)
        buttons = tuple(popup_button(str(k), rect) for k, rect in enumerate(crowd(200)))
        dots = [Rect(16 * k, 600, 8, 8) for k in range(56)]
        parts = tuple(Part(rect, flat(rect, BAR)) for rect in dots)
        page_of(PopupPictures(size, "0", buttons, parts[:55]))
        with pytest.raises(PopupError, match="256 morceaux"):
            page_of(PopupPictures(size, "0", buttons, parts))

    def test_the_memory_of_the_player(self) -> None:
        """16 MiB for all the pictures: a frame of 1920 × 1080 for each state of two buttons would
        take 12.4 million bytes, of three, 18.7."""
        frame = Rect(0, 0, 1920, 1080)
        one = popup_button("a", frame)
        page_of(PopupPictures((1920, 1080), "a", (one, replace(one, id="b"))))
        three = (one, replace(one, id="b"), replace(one, id="c"))
        with pytest.raises(PopupError, match="mémoire d'une platine : 16 millions"):
            page_of(PopupPictures((1920, 1080), "a", three))

    def test_commands_that_do_not_fit_in_a_segment(self) -> None:
        page = page_of(menu_of(Rect(0, 0, 40, 20)))
        stream_of(page, {"a": Program((COMMAND,) * 5000)})
        with pytest.raises(PopupError, match="trop de boutons"):
            stream_of(page, {"a": Program((COMMAND,) * 5500)})
        # what comes after a jump is there twice: in the button and in its relay
        stream_of(page, {"a": Program((JUMP,), after=(COMMAND,) * 2500)})
        with pytest.raises(PopupError, match="trop de boutons"):
            stream_of(page, {"a": Program((JUMP,), after=(COMMAND,) * 2750)})

    @pytest.mark.parametrize("rect", [Rect(300, 20, 40, 20), Rect(-1, 20, 40, 20)])
    def test_a_button_out_of_the_frame(self, rect: Rect) -> None:
        with pytest.raises(ValueError, match="not inside the frame of 320 x 180"):
            page_of(menu_of(rect))

    def test_a_picture_that_is_not_of_the_size_of_its_button(self) -> None:
        button = popup_button("a", Rect(0, 0, 40, 20))
        short = replace(button, selected=button.selected[:-4])
        with pytest.raises(ValueError, match="not 40 x 20"):
            page_of(PopupPictures(FRAME, "a", (short,)))

    def test_a_command_that_is_not_one(self) -> None:
        page = menu_of(Rect(0, 0, 40, 20))
        with pytest.raises(ValueError, match="12 bytes"):
            stream_of(page, {"a": Program((b"\0" * 11,))})
        with pytest.raises(ValueError, match="12 bytes"):  # nor among those that come after a jump
            stream_of(page, {"a": Program((JUMP,), after=(b"\0" * 11,))})
