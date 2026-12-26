"""The picture of a video in a button, drawn without Qt (experimental, since 2.2.0).

On the disc it is laid in the background of the menu, at the place of its button among the other
elements, and the three pictures of the button are exactly transparent where it is. In an editor
it is drawn in the button instead. A button that has none keeps its play sign and no hole.

Every picture is held to what it must be, worked out pixel by pixel in ``thumbnail_support``.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from bdstyler.core.thumbnail_area import layout_of
from bdstyler.encoders.ffmpeg import Frame
from bdstyler.models import Button, ButtonState, Menu, Rect, ShapeElement, ShapeKind
from bdstyler.raster import menus
from bdstyler.raster.canvas import Canvas
from bdstyler.raster.thumbnails import opaque

from .thumbnail_support import (
    BOX_AT,
    GREEN,
    MENU_RGB,
    PLACE,
    box_of,
    check_the_cut,
    erased,
    faint,
    frame_for,
    gradient,
    laid,
    made_by,
    menu_project,
    photograph,
    pixel_of,
    places,
    region,
    rgb_pixel,
    solid,
    thick,
    video_button,
    without_video,
)

NOT_THE_SIZE = [(603, 63), (605, 63), (604, 62), (604, 64), (63, 604)]


def background(menu: Menu, fonts: Path, frames: dict[str, Frame] | None = None) -> Canvas:
    return menus._background(menu, fonts, None, frames)


def nothing_on(menu: Menu) -> bytes:
    """The background of a menu of one colour with nothing on it."""
    width, height = menu.size
    return MENU_RGB * (width * height)


class TestTheFrameInTheBackground:
    def test_it_is_laid_pixel_for_pixel_in_its_box_and_nothing_else_is_touched(
        self, bundled_fonts: Path
    ) -> None:
        menu = menu_project(video_button(PLACE)).menus[0]
        button = menu.buttons()[0]
        frame = frame_for(button)
        assert (frame.width, frame.height) == (604, 63)
        picture = background(menu, bundled_fonts, {button.id: frame})
        assert picture.rgb() == laid(menu.size, frame, *BOX_AT)

    def test_each_corner_of_the_picture_is_a_corner_of_the_box(self, bundled_fonts: Path) -> None:
        menu = menu_project(video_button(PLACE)).menus[0]
        button = menu.buttons()[0]
        frame = frame_for(button)
        rgb = background(menu, bundled_fonts, {button.id: frame}).rgb()
        width = menu.size[0]
        left, top = BOX_AT
        right, bottom = left + 604, top + 63
        for x, y in ((left, top), (right - 1, top), (left, bottom - 1), (right - 1, bottom - 1)):
            assert rgb_pixel(rgb, width, x, y) == bytes(pixel_of(frame, x - left, y - top)[:3])
        for x, y in ((left - 1, top), (right, top), (left, top - 1), (left, bottom)):
            assert rgb_pixel(rgb, width, x, y) == MENU_RGB

    def test_a_frame_has_no_opacity_to_give(self, bundled_fonts: Path) -> None:
        menu = menu_project(video_button(PLACE)).menus[0]
        button = menu.buttons()[0]
        frame = frame_for(button)
        picture = background(menu, bundled_fonts, {button.id: faint(frame)})
        assert picture.rgb() == laid(menu.size, frame, *BOX_AT)

    def test_opaque_gives_every_pixel_its_full_opacity_and_keeps_the_frame(self) -> None:
        frame = Frame(2, 2, bytes((1, 2, 3, 0, 4, 5, 6, 77, 7, 8, 9, 255, 10, 11, 12, 1)))
        assert opaque(frame) == bytes((1, 2, 3, 255, 4, 5, 6, 255, 7, 8, 9, 255, 10, 11, 12, 255))
        assert frame.rgba[3] == 0

    @pytest.mark.parametrize("given", [None, {}, {"another": gradient(604, 63)}])
    def test_no_frame_for_the_button_leaves_the_menu_as_it_was(
        self, bundled_fonts: Path, given: dict[str, Frame] | None
    ) -> None:
        menu = menu_project(video_button(PLACE)).menus[0]
        assert background(menu, bundled_fonts, given).rgb() == nothing_on(menu)

    @pytest.mark.parametrize(("width", "height"), NOT_THE_SIZE)
    def test_a_frame_that_is_not_the_size_of_the_box_is_not_laid(
        self, bundled_fonts: Path, width: int, height: int
    ) -> None:
        # the button was resized since the picture was extracted: it is not stretched here
        menu = menu_project(video_button(PLACE)).menus[0]
        button = menu.buttons()[0]
        picture = background(menu, bundled_fonts, {button.id: gradient(width, height)})
        assert picture.rgb() == nothing_on(menu)

    def test_a_button_that_shows_no_video_takes_no_frame(self, bundled_fonts: Path) -> None:
        plain = without_video(video_button(PLACE))
        menu = menu_project(plain).menus[0]
        picture = background(menu, bundled_fonts, {plain.id: gradient(604, 63)})
        assert picture.rgb() == nothing_on(menu)

    def test_a_button_too_small_for_a_box_takes_no_frame(self, bundled_fonts: Path) -> None:
        small = video_button(Rect(300, 300, 14, 14))
        menu = menu_project(small).menus[0]
        assert box_is_none(small)
        picture = background(menu, bundled_fonts, {small.id: gradient(2, 1)})
        assert picture.rgb() == nothing_on(menu)

    def test_the_smallest_box_that_there_is(self, bundled_fonts: Path) -> None:
        tiny = video_button(Rect(300, 300, 18, 9))
        menu = menu_project(tiny).menus[0]
        assert box_of(tiny) == (8, 4, 10, 5)
        frame = Frame(2, 1, bytes((9, 8, 7, 255, 6, 5, 4, 255)))
        picture = background(menu, bundled_fonts, {tiny.id: frame})
        assert picture.rgb() == laid(menu.size, frame, 308, 304)

    def test_two_buttons_have_each_their_own_picture_at_their_own_place(
        self, bundled_fonts: Path
    ) -> None:
        first = video_button(Rect(50, 50, 620, 110))
        second = video_button(Rect(900, 600, 310, 90))
        menu = menu_project(first, second).menus[0]
        one, two = frame_for(first), frame_for(second, photograph)
        picture = background(menu, bundled_fonts, {first.id: one, second.id: two})
        both = laid(menu.size, two, 908, 604)
        expected = bytearray(laid(menu.size, one, 58, 54))
        for row in range(two.height):
            start = 3 * ((604 + row) * menu.size[0] + 908)
            expected[start : start + 3 * two.width] = both[start : start + 3 * two.width]
        assert picture.rgb() == bytes(expected)

    def test_a_button_beyond_an_edge_of_the_menu_is_cut_there(self, bundled_fonts: Path) -> None:
        edge = video_button(Rect(-100, -20, 620, 110))
        menu = menu_project(edge).menus[0]
        frame = frame_for(edge)
        rgb = background(menu, bundled_fonts, {edge.id: frame}).rgb()
        width = menu.size[0]
        # the box starts at (-92, -16) on the menu and ends at (512, 47)
        assert len(rgb) == 3 * width * menu.size[1]
        assert rgb_pixel(rgb, width, 0, 0) == bytes(pixel_of(frame, 92, 16)[:3])
        assert rgb_pixel(rgb, width, 511, 46) == bytes(pixel_of(frame, 603, 62)[:3])
        assert rgb_pixel(rgb, width, 512, 46) == MENU_RGB
        assert rgb_pixel(rgb, width, 511, 47) == MENU_RGB

    @pytest.mark.parametrize("radius", [0, 12, 36])
    def test_a_corner_of_the_box_that_the_button_leaves_out_is_not_laid(
        self, bundled_fonts: Path, radius: int
    ) -> None:
        menu = menu_project(video_button(PLACE, radius=radius)).menus[0]
        button = menu.buttons()[0]
        frame = frame_for(button)
        rgb = background(menu, bundled_fonts, {button.id: frame}).rgb()
        corner = rgb_pixel(rgb, menu.size[0], *BOX_AT)
        # the circle of a radius of 36 cuts the corner of the box; one of 12 or none does not
        assert corner == (MENU_RGB if radius == 36 else bytes(pixel_of(frame, 0, 0)[:3]))
        middle = rgb_pixel(rgb, menu.size[0], BOX_AT[0] + 300, BOX_AT[1] + 30)
        assert middle == bytes(pixel_of(frame, 300, 30)[:3])

    def test_the_ends_of_a_round_button_are_half_circles_that_cut_its_picture(
        self, bundled_fonts: Path
    ) -> None:
        pill = video_button(PLACE, radius=55)
        menu = menu_project(pill).menus[0]
        frame = frame_for(pill)
        rgb = background(menu, bundled_fonts, {pill.id: frame}).rgb()
        left, top = BOX_AT
        assert rgb_pixel(rgb, menu.size[0], left, top) == MENU_RGB  # far outside the circle
        assert rgb_pixel(rgb, menu.size[0], left, top + 31) == bytes(pixel_of(frame, 0, 31)[:3])

    def test_what_is_over_the_button_stays_over_its_picture(self, bundled_fonts: Path) -> None:
        button = video_button(PLACE)
        under = ShapeElement(rect=Rect(80, 70, 400, 200), fill="#FF0000")
        over = ShapeElement(rect=Rect(300, 100, 100, 100), fill="#00FF00")
        menu = menu_project(under, button, over).menus[0]
        frame = frame_for(button)
        rgb = background(menu, bundled_fonts, {button.id: frame}).rgb()
        width = menu.size[0]
        # the shape that is below the button is under its picture, and shows beside it
        assert rgb_pixel(rgb, width, 150, 90) == bytes(pixel_of(frame, 150 - 108, 90 - 84)[:3])
        assert rgb_pixel(rgb, width, 85, 75) == bytes((255, 0, 0))
        # the shape that is over the button stays over it: this pixel is inside the box of the
        # frame (y 84 to 146) and under the green shape (y 100 to 199), so only the order says
        assert rgb_pixel(rgb, width, 350, 120) == bytes((0, 255, 0))
        # and it is the frame that shows there once the shape is gone
        alone = menu_project(under, button).menus[0]
        bare = background(alone, bundled_fonts, {button.id: frame}).rgb()
        assert rgb_pixel(bare, width, 350, 120) == bytes(pixel_of(frame, 350 - 108, 120 - 84)[:3])

    def test_a_hidden_button_is_not_laid(self, bundled_fonts: Path) -> None:
        hidden = video_button(PLACE, visible=False)
        menu = menu_project(hidden).menus[0]
        picture = background(menu, bundled_fonts, {hidden.id: frame_for(hidden)})
        assert picture.rgb() == nothing_on(menu)

    def test_the_box_of_a_wide_border_is_where_the_layout_says(self, bundled_fonts: Path) -> None:
        wide = video_button(PLACE, style=thick(9))
        menu = menu_project(wide).menus[0]
        frame = frame_for(wide)
        assert box_of(wide) == (13, 7, 607, 67)
        picture = background(menu, bundled_fonts, {wide.id: frame})
        assert picture.rgb() == laid(menu.size, frame, PLACE.x + 13, PLACE.y + 7)


def box_is_none(button: Button) -> bool:
    layout = layout_of(button)
    return layout is not None and layout.box is None


class TestTheHoleInTheButton:
    """``hole``: what the pictures of a button have, on the disc, where its sign would be."""

    @pytest.mark.parametrize("state", list(ButtonState))
    @pytest.mark.parametrize("radius", [0, 12])
    def test_the_box_is_exactly_nothing_in_every_state_and_only_the_box(
        self, bundled_fonts: Path, state: ButtonState, radius: int
    ) -> None:
        button = video_button(style=thick(2), radius=radius)
        picture = menus.draw_button(button, state, bundled_fonts, hole=True)
        plain = menus.draw_button(without_video(button), state, bundled_fonts)
        assert region(picture.premultiplied(), picture.width, box_of(button)) == bytes(4 * 604 * 63)
        assert made_by(picture.premultiplied(), plain.premultiplied(), picture.width) == places(
            box_of(button)
        )

    @pytest.mark.parametrize("state", list(ButtonState))
    @pytest.mark.parametrize(("radius", "border"), [(0, 0), (12, 2), (36, 4), (1000, 3)])
    def test_the_rest_is_that_of_a_button_that_shows_no_video_and_the_border_is_over_it(
        self, bundled_fonts: Path, state: ButtonState, radius: int, border: int
    ) -> None:
        video = video_button(style=thick(border), radius=radius)
        holed = menus.draw_button(video, state, bundled_fonts, hole=True)
        drawn = menus.draw_button(without_video(video), state, bundled_fonts)
        # the border, drawn alone: where a big radius brings it into the box, it is not erased
        ring = menus.draw_button(
            without_video(video_button(style=thick(border, fill="#00000000"), radius=radius)),
            state,
            bundled_fonts,
        )
        box = box_of(video)
        expected = bytearray(drawn.premultiplied())
        for row in range(box[1], box[3]):
            start = 4 * (row * drawn.width + box[0])
            expected[start : start + 4 * (box[2] - box[0])] = region(
                ring.premultiplied(), ring.width, (box[0], row, box[2], row + 1)
            )
        assert holed.premultiplied() == bytes(expected)

    def test_a_border_that_reaches_into_the_box_is_not_erased(self, bundled_fonts: Path) -> None:
        pill = video_button(style=thick(4), radius=55)
        picture = menus.draw_button(pill, ButtonState.NORMAL, bundled_fonts, hole=True)
        left, top, _, bottom = box_of(pill)
        inside = region(picture.premultiplied(), picture.width, box_of(pill))
        assert inside != bytes(len(inside))  # the border of the half circles
        assert any(
            picture.premultiplied()[4 * (y * picture.width + x) + 3] == 255
            for y in range(top, bottom)
            for x in range(left, left + 12)
        )

    def test_the_box_is_the_same_in_the_three_states_of_a_new_button(
        self, bundled_fonts: Path
    ) -> None:
        # the borders of a new button, with square corners: with 12, the border of 4 pixels of the
        # two other states is over the first pixels of the box, which it covers (and the next test)
        button = video_button(style=thick(2, 4, 4), radius=0)
        for state in ButtonState:
            picture = menus.draw_button(button, state, bundled_fonts, hole=True)
            plain = menus.draw_button(without_video(button), state, bundled_fonts)
            assert made_by(picture.premultiplied(), plain.premultiplied(), picture.width) == places(
                (8, 4, 612, 67)
            ), state

    def test_the_label_is_drawn_after_the_hole_and_under_it(self, bundled_fonts: Path) -> None:
        bare = video_button(style=thick(2))
        labelled = video_button(style=thick(2), label="Chapitre 1")
        layout = layout_of(labelled)
        assert layout is not None
        one = menus.draw_button(bare, ButtonState.NORMAL, bundled_fonts, hole=True)
        two = menus.draw_button(labelled, ButtonState.NORMAL, bundled_fonts, hole=True)
        different = {
            (n % one.width, n // one.width)
            for n in range(one.width * one.height)
            if one.premultiplied()[4 * n : 4 * n + 4] != two.premultiplied()[4 * n : 4 * n + 4]
        }
        assert different  # the label is there
        assert {y for _, y in different} <= set(range(int(layout.label_top), 106))
        assert region(two.premultiplied(), two.width, box_of(labelled)) == bytes(4 * 604 * 63)

    def test_without_a_hole_the_box_has_its_fill_and_the_play_sign(
        self, bundled_fonts: Path
    ) -> None:
        button = video_button(style=thick(2))
        box = box_of(button)
        picture = menus.draw_button(button, ButtonState.NORMAL, bundled_fonts)
        flat = menus.draw_button(without_video(button), ButtonState.NORMAL, bundled_fonts)
        assert made_by(picture.premultiplied(), flat.premultiplied(), picture.width) == set()
        assert region(picture.premultiplied(), picture.width, box) != region(
            flat.premultiplied(), flat.width, box
        )  # the sign
        by_default = menus.draw_button(button, ButtonState.NORMAL, bundled_fonts, frame=None)
        assert by_default.premultiplied() == picture.premultiplied()

    def test_the_sign_is_over_the_border_as_it_always_was(self, bundled_fonts: Path) -> None:
        # a border of 4 pixels with round corners reaches the corner of the area of the sign
        button = video_button()
        with_sign = menus.draw_button(button, ButtonState.SELECTED, bundled_fonts)
        without = menus.draw_button(without_video(button), ButtonState.SELECTED, bundled_fonts)
        at = 4 * (4 * with_sign.width + 10)
        assert with_sign.premultiplied()[at : at + 4] != without.premultiplied()[at : at + 4]

    def test_the_sign_does_not_go_beyond_the_round_corners_of_a_card(
        self, bundled_fonts: Path
    ) -> None:
        button = video_button(Rect(0, 0, 440, 300), radius=60)
        layout = layout_of(button)
        assert layout is not None
        with_sign = menus.draw_button(button, ButtonState.NORMAL, bundled_fonts)
        without = menus.draw_button(without_video(button), ButtonState.NORMAL, bundled_fonts)
        corner = 4 * (int(layout.sign.top + 1) * with_sign.width + int(layout.sign.left + 1))
        assert with_sign.premultiplied()[corner : corner + 4] == bytes(4)  # outside the card
        assert without.premultiplied()[corner : corner + 4] == bytes(4)
        middle = 4 * (int(layout.sign.top + 1) * with_sign.width + with_sign.width // 2)
        assert with_sign.premultiplied()[middle : middle + 4] != bytes(4)  # the sign is there

    @pytest.mark.parametrize(
        ("rect", "shape", "radius"),
        [
            (Rect(0, 0, 200, 46), ShapeKind.RECTANGLE, 100),  # corners wider than high
            (Rect(0, 0, 440, 300), ShapeKind.SPEECH_BUBBLE, 200),
        ],
    )
    def test_the_sign_stays_inside_wide_round_corners(
        self, bundled_fonts: Path, rect: Rect, shape: ShapeKind, radius: int
    ) -> None:
        look = thick(2)
        look.shape, look.corner_radius = shape, radius
        button = video_button(rect, style=look)
        with_sign = menus.draw_button(button, ButtonState.NORMAL, bundled_fonts).premultiplied()
        without = menus.draw_button(without_video(button), ButtonState.NORMAL, bundled_fonts)
        empty = [at for at in range(3, len(with_sign), 4) if without.premultiplied()[at] == 0]
        assert empty and max(with_sign[at] for at in empty) <= 40  # the softened edge aside

    @pytest.mark.parametrize("width", [14, 15])
    def test_a_button_without_a_box_or_without_a_video_has_no_hole_even_if_asked(
        self, bundled_fonts: Path, width: int
    ) -> None:
        for button in (
            without_video(video_button(style=thick(2))),
            video_button(Rect(0, 0, width, 14), style=thick(2)),
        ):
            asked = menus.draw_button(button, ButtonState.NORMAL, bundled_fonts, hole=True)
            plain = menus.draw_button(button, ButtonState.NORMAL, bundled_fonts)
            assert asked.premultiplied() == plain.premultiplied()

    def test_the_smallest_box_that_there_is(self, bundled_fonts: Path) -> None:
        tiny = video_button(Rect(0, 0, 18, 9), style=thick(2))
        picture = menus.draw_button(tiny, ButtonState.NORMAL, bundled_fonts, hole=True)
        plain = menus.draw_button(without_video(tiny), ButtonState.NORMAL, bundled_fonts)
        assert made_by(picture.premultiplied(), plain.premultiplied(), picture.width) == {
            (8, 4),
            (9, 4),
        }


class TestTheFrameInTheButton:
    """``frame``: the picture in the box of its button, which is what an editor shows."""

    @pytest.mark.parametrize("state", list(ButtonState))
    def test_it_is_laid_in_the_box_instead_of_the_sign(
        self, bundled_fonts: Path, state: ButtonState
    ) -> None:
        button = video_button(style=thick(2))
        frame = frame_for(button)
        picture = menus.draw_button(button, state, bundled_fonts, frame=frame)
        assert region(picture.premultiplied(), picture.width, box_of(button)) == opaque(frame)

    def test_the_rest_is_that_of_a_button_that_shows_no_video(self, bundled_fonts: Path) -> None:
        button = video_button(style=thick(2, 4, 4))
        box = box_of(button)
        for state in ButtonState:
            framed = menus.draw_button(button, state, bundled_fonts, frame=frame_for(button))
            drawn = menus.draw_button(without_video(button), state, bundled_fonts)
            assert erased(framed.premultiplied(), framed.width, box) == erased(
                drawn.premultiplied(), drawn.width, box
            )

    def test_a_frame_has_no_opacity_to_give(self, bundled_fonts: Path) -> None:
        button = video_button(style=thick(2))
        frame = frame_for(button)
        picture = menus.draw_button(button, ButtonState.NORMAL, bundled_fonts, frame=faint(frame))
        assert region(picture.premultiplied(), picture.width, box_of(button)) == opaque(frame)

    def test_it_is_cut_to_the_outline_of_the_button(self, bundled_fonts: Path) -> None:
        pill = video_button(style=thick(2), radius=55)
        frame = frame_for(pill)
        picture = menus.draw_button(pill, ButtonState.NORMAL, bundled_fonts, frame=frame)
        pixels = picture.premultiplied()
        left, top, _, _ = box_of(pill)

        def at(x: int, y: int) -> bytes:
            return pixels[4 * ((top + y) * picture.width + left + x) :][:4]

        assert at(0, 0) != bytes((*pixel_of(frame, 0, 0)[:3], 255))  # outside the half circle
        assert at(0, 31) == bytes(pixel_of(frame, 0, 31))
        assert at(300, 30) == bytes(pixel_of(frame, 300, 30))

    @pytest.mark.parametrize(("width", "height"), NOT_THE_SIZE[:4])
    def test_a_frame_that_is_not_the_size_of_the_box_leaves_the_play_sign(
        self, bundled_fonts: Path, width: int, height: int
    ) -> None:
        button = video_button(style=thick(2))
        shown = menus.draw_button(
            button, ButtonState.NORMAL, bundled_fonts, frame=gradient(width, height)
        )
        sign = menus.draw_button(button, ButtonState.NORMAL, bundled_fonts)
        assert shown.premultiplied() == sign.premultiplied()

    def test_a_button_that_shows_no_video_takes_no_frame(self, bundled_fonts: Path) -> None:
        plain = without_video(video_button(style=thick(2)))
        shown = menus.draw_button(plain, ButtonState.NORMAL, bundled_fonts, frame=gradient(604, 63))
        bare = menus.draw_button(plain, ButtonState.NORMAL, bundled_fonts)
        assert shown.premultiplied() == bare.premultiplied()

    def test_a_picture_and_a_hole_are_not_asked_for_together(self, bundled_fonts: Path) -> None:
        button = video_button()
        with pytest.raises(ValueError, match="not both"):
            menus.draw_button(
                button, ButtonState.NORMAL, bundled_fonts, frame=frame_for(button), hole=True
            )


#: A radius, the borders of the three states, and whether the outline then cuts a corner of the box.
OUTLINES = [
    (60, (12,), True),
    (60, (2, 4, 12), True),
    (40, (10, 2, 4), True),
    (90, (8,), True),
    (30, (6,), True),
    (100, (4,), True),
    (12, (4,), False),
    (0, (9,), False),
]


def round_video_button(radius: int, borders: tuple[int, ...]) -> Button:
    """A button of 500 x 230 with big corners and thick borders, which shows a video."""
    return video_button(Rect(100, 80, 500, 230), style=thick(*borders), radius=radius)


class TestTheFrameIsCutToTheOutline:
    """The outline is that of the fill with the widest border of the three states, in every state,
    so that the picture of the background, which they share, never shows a corner beyond the
    border of any of them, however round the corners and however thick the borders.
    """

    @pytest.mark.parametrize(("radius", "borders", "cut"), OUTLINES)
    def test_the_background_has_the_frame_inside_the_outline_and_nothing_outside_it(
        self, bundled_fonts: Path, radius: int, borders: tuple[int, ...], cut: bool
    ) -> None:
        menu = menu_project(round_video_button(radius, borders)).menus[0]
        button = menu.buttons()[0]
        frame = frame_for(button, solid(*GREEN))
        rgb = background(menu, bundled_fonts, {button.id: frame}).rgb()
        assert (check_the_cut(rgb, menu.size[0], button, GREEN) > 0) is cut

    @pytest.mark.parametrize(("radius", "borders", "cut"), OUTLINES)
    def test_no_pixel_of_it_shows_beyond_the_button_in_any_state(
        self, bundled_fonts: Path, radius: int, borders: tuple[int, ...], cut: bool
    ) -> None:
        menu = menu_project(round_video_button(radius, borders)).menus[0]
        button = menu.buttons()[0]
        frame = frame_for(button, solid(*GREEN))
        rgb = background(menu, bundled_fonts, {button.id: frame}).rgb()
        left, top, right, bottom = box_of(button)
        width = button.rect.width
        for state in ButtonState:
            # where the button, drawn with no video, has no opacity at all, it is not there
            plain = menus.draw_button(without_video(button), state, bundled_fonts).premultiplied()
            for y in range(top, bottom):
                for x in range(left, right):
                    if plain[4 * (y * width + x) + 3] == 0:
                        place = (button.rect.x + x, button.rect.y + y)
                        assert rgb_pixel(rgb, menu.size[0], *place) == MENU_RGB, (state, x, y)

    @pytest.mark.parametrize(("radius", "borders", "cut"), OUTLINES)
    def test_drawn_in_the_button_it_does_not_show_beyond_it_either(
        self, bundled_fonts: Path, radius: int, borders: tuple[int, ...], cut: bool
    ) -> None:
        button = round_video_button(radius, borders)
        frame = frame_for(button, solid(*GREEN))
        left, top, right, bottom = box_of(button)
        width = button.rect.width
        for state in ButtonState:
            plain = menus.draw_button(without_video(button), state, bundled_fonts).premultiplied()
            shown = menus.draw_button(button, state, bundled_fonts, frame=frame).premultiplied()
            for y in range(top, bottom):
                for x in range(left, right):
                    if plain[4 * (y * width + x) + 3] == 0:
                        assert shown[4 * (y * width + x) + 3] == 0, (state, x, y)

    def test_the_outline_is_the_same_whichever_state_has_the_widest_border(
        self, bundled_fonts: Path
    ) -> None:
        pictures = []
        for borders in [(12, 2, 4), (2, 12, 4), (4, 2, 12)]:
            menu = menu_project(round_video_button(60, borders)).menus[0]
            button = menu.buttons()[0]
            frame = frame_for(button, solid(*GREEN))
            pictures.append(background(menu, bundled_fonts, {button.id: frame}).rgb())
        assert pictures[0] == pictures[1] == pictures[2]

    def test_a_thin_border_does_not_move_the_outline_of_a_picture_that_the_border_does_not_reach(
        self, bundled_fonts: Path
    ) -> None:
        # the corner of the box of this button is inside its outline: nothing is cut, the picture
        # is the whole box, as it was when the outline was that of the button without a border
        menu = menu_project(video_button(PLACE, style=thick(2), radius=12)).menus[0]
        button = menu.buttons()[0]
        frame = frame_for(button, solid(*GREEN))
        rgb = background(menu, bundled_fonts, {button.id: frame}).rgb()
        assert rgb == laid(menu.size, frame, *BOX_AT)
