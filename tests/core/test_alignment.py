"""Alignment and distribution of rectangles (pure geometry, without Qt)."""

from __future__ import annotations

import pytest

from bdstyler.core.alignment import AlignMode, aligned, distributed, enclosing
from bdstyler.models import Rect


class TestEnclosing:
    def test_smallest_rectangle_around_all_of_them(self) -> None:
        rects = (Rect(100, 50, 10, 10), Rect(20, 300, 200, 40))
        assert enclosing(rects) == Rect(20, 50, 200, 290)
        assert enclosing(rect for rect in rects) == Rect(20, 50, 200, 290)  # any iterable

    def test_a_single_rectangle_encloses_itself(self) -> None:
        assert enclosing([Rect(5, 6, 7, 8)]) == Rect(5, 6, 7, 8)

    def test_needs_at_least_one_rectangle(self) -> None:
        with pytest.raises(ValueError):
            enclosing([])


class TestAligned:
    RECTS = {"a": Rect(100, 50, 200, 40), "b": Rect(400, 300, 100, 80)}
    REFERENCE = Rect(100, 50, 400, 330)  # encloses RECTS

    @pytest.mark.parametrize(
        ("mode", "a", "b"),
        [
            ("left", (100, 50), (100, 300)),
            ("hcenter", (200, 50), (250, 300)),
            ("right", (300, 50), (400, 300)),
            ("top", (100, 50), (400, 50)),
            ("vcenter", (100, 195), (400, 175)),
            ("bottom", (100, 340), (400, 300)),
        ],
    )
    def test_each_mode_moves_one_coordinate(
        self, mode: AlignMode, a: tuple[int, int], b: tuple[int, int]
    ) -> None:
        assert enclosing(self.RECTS.values()) == self.REFERENCE
        result = aligned(self.RECTS, mode, self.REFERENCE)
        assert {key: (rect.x, rect.y) for key, rect in result.items()} == {"a": a, "b": b}
        assert all(  # sizes are kept
            (rect.width, rect.height) == (self.RECTS[key].width, self.RECTS[key].height)
            for key, rect in result.items()
        )

    def test_centering_on_a_menu(self) -> None:
        menu = Rect(0, 0, 1920, 1080)
        button = {"play": Rect(10, 10, 480, 90)}
        centered = aligned(aligned(button, "hcenter", menu), "vcenter", menu)["play"]
        assert centered == Rect(720, 495, 480, 90)
        assert centered.center == menu.center


class TestDistributed:
    def test_equal_gaps_and_the_outer_ones_stay_in_place(self) -> None:
        rects = {
            "a": Rect(0, 10, 100, 50),
            "b": Rect(130, 20, 50, 50),
            "c": Rect(500, 30, 100, 50),
        }
        result = distributed(rects, "horizontal")
        assert result == {
            "a": rects["a"],
            "b": Rect(275, 20, 50, 50),  # 175 pixels on each side, its y is kept
            "c": rects["c"],
        }

    def test_the_order_is_that_of_the_centers_not_of_the_mapping(self) -> None:
        rects = {
            "bottom": Rect(0, 600, 10, 100),
            "top": Rect(0, 0, 10, 100),
            "middle": Rect(0, 150, 10, 100),
        }
        result = distributed(rects, "vertical")
        assert result["middle"] == Rect(0, 300, 10, 100)  # gaps of 200 pixels
        assert (result["top"], result["bottom"]) == (rects["top"], rects["bottom"])

    def test_without_room_they_overlap_evenly(self) -> None:
        rects = {"a": Rect(0, 0, 10, 100), "b": Rect(0, 50, 10, 100), "c": Rect(0, 120, 10, 100)}
        assert distributed(rects, "vertical")["b"] == Rect(0, 60, 10, 100)  # gaps of -40

    def test_fewer_than_three_rectangles_do_not_move(self) -> None:
        rects = {"a": Rect(0, 0, 10, 10), "b": Rect(500, 7, 10, 10)}
        assert distributed(rects, "horizontal") == rects
        assert distributed({}, "vertical") == {}
