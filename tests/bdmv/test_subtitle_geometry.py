"""Where the canvas of a converted subtitle track goes on the frame of the disc
(``bdmv/subtitle_geometry.py``): the rectangle of the video, worked out as the video chain does.

The table is the rectangle of each case on a 1080 and on a 720 frame; ``test_geometry_real.py``
checks every line of it against what ffmpeg's real video chain does to a mark of the picture.
"""

from __future__ import annotations

from fractions import Fraction

import pytest

from bdstyler.bdmv.copy_rules import COPY_RULES
from bdstyler.bdmv.subtitle_geometry import Rect, placement, video_rect
from bdstyler.models import VideoFormat

FRAME_1080 = (1920, 1080)
FRAME_720 = (1280, 720)
FRAMES = {VideoFormat.HD_1080: FRAME_1080, VideoFormat.HD_720: FRAME_720}

#: (name, stored size, sample aspect ratio, rectangle on 1920 × 1080, rectangle on 1280 × 720).
CASES = [
    ("full HD", (1920, 1080), Fraction(1), Rect(0, 0, 1920, 1080), Rect(0, 0, 1280, 720)),
    ("HDV", (1440, 1080), Fraction(4, 3), Rect(0, 0, 1920, 1080), Rect(0, 0, 1280, 720)),
    ("NTSC 16:9", (720, 480), Fraction(32, 27), Rect(0, 0, 1920, 1080), Rect(0, 0, 1280, 720)),
    ("NTSC 4:3", (720, 480), Fraction(8, 9), Rect(240, 0, 1440, 1080), Rect(160, 0, 960, 720)),
    ("PAL 16:9", (720, 576), Fraction(64, 45), Rect(0, 0, 1920, 1080), Rect(0, 0, 1280, 720)),
    ("PAL 4:3", (720, 576), Fraction(16, 15), Rect(240, 0, 1440, 1080), Rect(160, 0, 960, 720)),
    ("letterboxed", (1920, 800), Fraction(1), Rect(0, 140, 1920, 800), Rect(0, 92, 1280, 532)),
    ("720p source", (1280, 720), Fraction(1), Rect(0, 0, 1920, 1080), Rect(0, 0, 1280, 720)),
    ("odd width", (853, 480), Fraction(1), Rect(0, 0, 1918, 1080), Rect(0, 0, 1280, 720)),
    (
        "2.35 anamorphic",
        (720, 304),
        Fraction(4, 3),
        Rect(0, 236, 1920, 608),
        Rect(0, 156, 1280, 406),
    ),
]


class TestTheRectangleOfTheVideo:
    @pytest.mark.parametrize(("name", "stored", "sar", "on_1080", "on_720"), CASES)
    def test_the_table_on_a_1080_frame(
        self, name: str, stored: tuple[int, int], sar: Fraction, on_1080: Rect, on_720: Rect
    ) -> None:
        assert video_rect(stored, sar, FRAME_1080) == on_1080, name

    @pytest.mark.parametrize(("name", "stored", "sar", "on_1080", "on_720"), CASES)
    def test_the_table_on_a_720_frame(
        self, name: str, stored: tuple[int, int], sar: Fraction, on_1080: Rect, on_720: Rect
    ) -> None:
        assert video_rect(stored, sar, FRAME_720) == on_720, name

    def test_the_frame_is_an_argument_not_a_constant(self) -> None:
        for frame in ((1920, 1080), (1280, 720), (1600, 900), (640, 360)):
            assert video_rect((720, 480), Fraction(32, 27), frame) == Rect(0, 0, *frame)

    def test_the_halves_of_the_offsets_are_rounded_down_to_an_even_number(self) -> None:
        # 1078 high leaves one line each side: the padding of the video starts at line 0
        assert video_rect((1920, 1078), Fraction(1), FRAME_1080) == Rect(0, 0, 1920, 1078)
        assert video_rect((1918, 1080), Fraction(1), FRAME_1080) == Rect(0, 0, 1918, 1080)
        # three lines each side: 3 is rounded down to 2
        assert video_rect((1920, 1074), Fraction(1), FRAME_1080) == Rect(0, 2, 1920, 1074)

    def test_a_size_that_is_half_way_is_rounded_as_ffmpeg_does(self) -> None:
        # 3833 × 2160 on 1920 × 1080: 1080 × 3833 / 2160 = 1916.5, which av_rescale makes 1917
        # (a rounding to even would make it 1916 and move the picture two columns right)
        assert video_rect((3833, 2160), Fraction(1), FRAME_1080) == Rect(0, 0, 1916, 1080)
        # 202.5 of the first scale: round() of C is 203, where Python's own is 202
        assert video_rect((600, 800), Fraction(1, 2), FRAME_1080) == Rect(756, 0, 406, 1080)

    def test_a_size_that_is_odd_is_one_pixel_short_for_the_padding_copies_chroma_units(
        self,
    ) -> None:
        # fitted: 1919 and 533, drawn 1918 and 532 (measured on ffmpeg's own chain)
        assert video_rect((853, 480), Fraction(1), FRAME_1080).width == 1918
        assert video_rect((1920, 800), Fraction(1), FRAME_720) == Rect(0, 92, 1280, 532)
        # the offsets come from the size before the loss: 1917 → 1 → 0
        assert video_rect((3833, 2160), Fraction(1), FRAME_1080).x == 0

    def test_the_pixels_whose_shape_is_not_said_are_square(self) -> None:
        square = video_rect((720, 480), Fraction(1), FRAME_1080)
        assert square == Rect(150, 0, 1620, 1080)  # 720 × 480 fitted by its pixel grid
        for unsaid in (None, Fraction(0), Fraction(-3, 2)):
            assert video_rect((720, 480), unsaid, FRAME_1080) == square

    def test_a_picture_of_one_pixel_keeps_a_rectangle_that_can_be_scaled_to(self) -> None:
        for stored in ((1, 1), (1, 4000), (4000, 1), (2, 3000)):
            rect = video_rect(stored, Fraction(1), FRAME_1080)
            assert rect.width >= 1 and rect.height >= 1
            assert rect.x + rect.width <= 1920 and rect.y + rect.height <= 1080


class TestThePlacement:
    @pytest.mark.parametrize(("name", "stored", "sar", "on_1080", "on_720"), CASES)
    def test_a_copied_video_fills_the_frame_whatever_it_is(
        self, name: str, stored: tuple[int, int], sar: Fraction, on_1080: Rect, on_720: Rect
    ) -> None:
        assert placement(stored, sar, FRAME_1080, copy=True) == Rect(0, 0, 1920, 1080), name
        assert placement(stored, sar, FRAME_720, copy=True) == Rect(0, 0, 1280, 720), name

    @pytest.mark.parametrize(("name", "stored", "sar", "on_1080", "on_720"), CASES)
    def test_an_encoded_video_gives_its_rectangle(
        self, name: str, stored: tuple[int, int], sar: Fraction, on_1080: Rect, on_720: Rect
    ) -> None:
        assert placement(stored, sar, FRAME_1080, copy=False) == on_1080, name
        assert placement(stored, sar, FRAME_720, copy=False) == on_720, name

    @pytest.mark.parametrize("stored", [None, (0, 480), (720, 0), (-720, 480), (0, 0)])
    def test_a_source_without_a_size_gives_the_whole_frame(
        self, stored: tuple[int, int] | None
    ) -> None:
        assert placement(stored, Fraction(8, 9), FRAME_1080, copy=False) == Rect(0, 0, 1920, 1080)
        assert placement(stored, None, FRAME_720, copy=False) == Rect(0, 0, 1280, 720)

    @pytest.mark.parametrize("sar", [None, Fraction(0), Fraction(1)])
    def test_every_way_of_saying_square_is_handled(self, sar: Fraction | None) -> None:
        assert placement((1280, 720), sar, FRAME_1080, copy=False) == Rect(0, 0, 1920, 1080)

    def test_the_whole_frame_rule_agrees_with_the_fit_for_every_format_a_copy_admits(self) -> None:
        """A copy that the writer turns into an encode after all needs no second computation."""
        assert COPY_RULES
        for rule in COPY_RULES:
            frame = FRAMES[rule.video_format]
            sar = Fraction(rule.sar[0], rule.sar[1])
            assert placement(rule.size, sar, frame, copy=False) == placement(
                rule.size, sar, frame, copy=True
            ), rule
