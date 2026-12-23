"""Which button a picture of a video is for, and where it goes in it: the one answer that the
paste of the picture in the background and the hole in the three pictures of the button are both
made from, so that they cannot disagree.
"""

from __future__ import annotations

import pytest

from bdstyler.core.thumbnail_area import (
    frame_box,
    frames_of,
    layout_of,
    thumbnail_layout,
)
from bdstyler.encoders.ffmpeg import Frame
from bdstyler.models import Button, ButtonStyle, Rect, StateStyle


def picture(width: int, height: int) -> Frame:
    return Frame(width, height, bytes(width * height * 4))


def video_button(width: int = 620, height: int = 110, style: ButtonStyle | None = None) -> Button:
    return Button(
        rect=Rect(10, 20, width, height), style=style or ButtonStyle(), thumbnail_title_id="film"
    )


class TestTheLayoutOfAButton:
    def test_a_button_that_shows_a_video_has_the_layout_of_its_size_and_look(self) -> None:
        button = video_button(310, 90)
        assert layout_of(button) == thumbnail_layout(310, 90, button.style)

    def test_a_button_that_shows_none_has_none(self) -> None:
        assert layout_of(Button(rect=Rect(0, 0, 620, 110))) is None

    def test_the_place_on_the_menu_is_not_in_it(self) -> None:
        # the box is from the corner of the button: moving the button moves nothing in it
        near = video_button()
        far = Button(rect=Rect(900, 500, 620, 110), thumbnail_title_id="film")
        assert layout_of(near) == layout_of(far)


class TestWhereAFrameGoes:
    def test_a_picture_of_the_size_of_the_box_goes_in_the_box(self) -> None:
        assert frame_box(video_button(), picture(604, 63)) == (8, 4, 612, 67)

    def test_it_goes_there_whatever_the_title_and_the_instant(self) -> None:
        button = video_button()
        button.thumbnail_title_id = "another"
        button.thumbnail_time_ms = 123_456
        assert frame_box(button, picture(604, 63)) == (8, 4, 612, 67)

    def test_no_picture_goes_nowhere(self) -> None:
        assert frame_box(video_button(), None) is None

    @pytest.mark.parametrize(
        ("width", "height"), [(603, 63), (605, 63), (604, 62), (604, 64), (63, 604), (1, 1)]
    )
    def test_a_picture_of_another_size_goes_nowhere(self, width: int, height: int) -> None:
        # the button was resized since it was extracted: the sign stays, and no hole is punched
        assert frame_box(video_button(), picture(width, height)) is None

    def test_a_button_that_shows_no_video_takes_no_picture(self) -> None:
        assert frame_box(Button(rect=Rect(0, 0, 620, 110)), picture(604, 63)) is None

    def test_a_button_too_small_for_a_box_takes_no_picture(self) -> None:
        small = video_button(14, 14)
        layout = layout_of(small)
        assert layout is not None and layout.box is None
        assert frame_box(small, picture(2, 1)) is None

    def test_it_is_the_same_in_the_three_states_whatever_their_borders(self) -> None:
        normal, selected, activated = (StateStyle(border_width=width) for width in (2, 4, 9))
        wide = ButtonStyle(normal=normal, selected=selected, activated=activated)
        button = video_button(style=wide)
        layout = layout_of(button)
        assert layout is not None
        box = frame_box(button, picture(594, 60))
        assert box == layout.box
        assert box == (13, 7, 607, 67)  # the padding of the widest border (9 + 4), in all three


class TestTheFramesOfAMenu:
    frame = picture(4, 3)
    other = picture(5, 3)

    def test_no_pictures_give_none(self) -> None:
        assert frames_of(None, "m1", ["a"]) == {}
        assert frames_of({}, "m1", ["a"]) == {}

    def test_a_menu_has_the_pictures_of_its_own_buttons_by_their_ids(self) -> None:
        frames = {("m1", "a"): self.frame, ("m1", "b"): self.other}
        assert frames_of(frames, "m1", ["a", "b"]) == {"a": self.frame, "b": self.other}

    def test_two_menus_may_have_a_button_of_the_same_id(self) -> None:
        frames = {("m1", "a"): self.frame, ("m2", "a"): self.other}
        assert frames_of(frames, "m1", ["a"]) == {"a": self.frame}
        assert frames_of(frames, "m2", ["a"]) == {"a": self.other}

    def test_a_picture_of_another_menu_or_of_a_button_that_is_not_burned_is_left_out(self) -> None:
        frames = {("m1", "a"): self.frame, ("m1", "hidden"): self.frame, ("m9", "b"): self.frame}
        assert frames_of(frames, "m1", ["a", "b"]) == {"a": self.frame}

    def test_what_comes_back_is_a_copy(self) -> None:
        frames = {("m1", "a"): self.frame}
        shown = frames_of(frames, "m1", iter(["a"]))  # one pass over the ids is enough
        shown["x"] = self.other
        assert frames == {("m1", "a"): self.frame}
