"""The pictures of ``raster/canvas.py`` held to plain loops that take the pixels one by one: a
picture laid over another, the mask of outlines, and outlines filled with a gradient."""

from __future__ import annotations

import random
from collections.abc import Iterable, Iterator

import pytest

from bdstyler.core.effects import Gradient, gradient
from bdstyler.models import RGBA
from bdstyler.raster import canvas as canvas_module
from bdstyler.raster.canvas import Box, Canvas, Cover, Polygon, Run, runs

#: Outlines with corners between pixels, one over the other, one partly beyond a 90 × 60 picture.
OUTLINES: list[Polygon] = [
    [(10.3, 4.6), (71.8, 12.2), (64.5, 51.9), (5.1, 40.4)],
    [(30, 20), (50, 20), (50, 40), (30, 40)],
    [(60.5, -8.25), (99.75, 30.5), (70.25, 70.5)],
]


def box(left: float, top: float, right: float, bottom: float) -> Polygon:
    return [(left, top), (right, top), (right, bottom), (left, bottom)]


def coverage(polygons: list[Polygon], width: int, height: int, cut: Box | None = None) -> bytes:
    """The mask of outlines on a picture whose corner is their own (0, 0)."""
    return Cover(polygons).mask(0, 0, width, height, cut)


def painted(width: int, height: int, seed: int = 3) -> Canvas:
    """A picture that is nowhere empty: stripes of any color down it, translucent ones across."""
    rng = random.Random(seed)
    canvas = Canvas(width, height)
    for x in range(width):
        color = RGBA(rng.randrange(256), rng.randrange(256), rng.randrange(256), 255)
        canvas.fill([box(x, 0, x + 1, height)], color)
    for y in range(height):
        color = RGBA(rng.randrange(256), rng.randrange(256), rng.randrange(256), rng.randrange(200))
        canvas.fill([box(0, y, width, y + 1)], color)
    return canvas


def over(pixel: bytes, below: bytes) -> bytes:
    """A pixel laid over another one, the colors of both multiplied by their opacity."""
    rest = 255 - pixel[3]
    return bytes(
        min(255, value + round(under * rest / 255))
        for value, under in zip(pixel, below, strict=True)
    )


def pasted_by_pixel(canvas: Canvas, picture: bytes, width: int, x: int, y: int) -> bytes:
    """What ``paste`` must make of the picture: each of its pixels over the one below."""
    pixels = bytearray(canvas.premultiplied())
    for number in range(len(picture) // 4):
        column, row = x + number % width, y + number // width
        if 0 <= column < canvas.width and 0 <= row < canvas.height:
            at = 4 * (row * canvas.width + column)
            pixels[at : at + 4] = over(picture[4 * number :][:4], pixels[at : at + 4])
    return bytes(pixels)


def shaded_by_pixel(
    canvas: Canvas, polygons: list[Polygon], shade: Gradient, x: int, y: int, cut: Box | None = None
) -> bytes:
    """What ``shade`` must make of the picture: over each pixel, as much as the outlines cover
    of it, the color of the band where its centre is.
    """
    pixels = bytearray(canvas.premultiplied())
    for number, share in enumerate(coverage(polygons, canvas.width, canvas.height, cut)):
        column, row = number % canvas.width, number // canvas.width
        color = shade.colors[shade.band(column - x + 0.5, row - y + 0.5)]
        pixel = bytes(round(value * share / 255) for value in color)
        pixels[4 * number : 4 * number + 4] = over(pixel, pixels[4 * number :][:4])
    return bytes(pixels)


def some_line(rng: random.Random, width: int) -> bytes:
    """A line of a picture: stretches of any length, empty, opaque, of one opacity, of one color,
    or of pixels that are all different.
    """
    line = bytearray()
    while len(line) < 4 * width:
        length = rng.choice((1, 2, 5, 30, 70, 200))
        opacity = rng.choice((0, 1, 128, 254, 255, rng.randrange(256)))
        kind = rng.randrange(5)
        if kind == 0:
            line += bytes(4 * length)
        elif kind == 1:
            line += bytes(rng.randint(0, opacity) for _ in range(3)) * length
            line[-3 * length :] = bytes((*line[-3:], opacity)) * length
        else:
            for _ in range(length):
                a = opacity if kind == 2 else rng.randrange(256)
                line += bytes((rng.randint(0, a), rng.randint(0, a), rng.randint(0, a), a))
    return bytes(line[: 4 * width])


# --------------------------------------------------------------------------- #
# A picture over another
# --------------------------------------------------------------------------- #
class TestPaste:
    @pytest.mark.parametrize("seed", range(6))
    def test_each_pixel_goes_over_the_one_below(self, seed: int) -> None:
        rng = random.Random(seed)
        for _ in range(12):
            canvas = painted(rng.choice((1, 30, 300)), rng.randrange(1, 4), seed)
            width, height = rng.choice((1, 20, 250, 400)), rng.randrange(1, 5)
            picture = b"".join(some_line(rng, width) for _ in range(height))
            x = rng.randrange(-width - 2, canvas.width + 2)
            y = rng.randrange(-height - 1, canvas.height + 1)
            expected = pasted_by_pixel(canvas, picture, width, x, y)
            canvas.paste(picture, width, x, y)
            assert canvas.premultiplied() == expected, (width, height, x, y)

    @pytest.mark.parametrize("even", [True, False], ids=["one opacity a line", "every opacity"])
    def test_every_level_under_every_opacity(self, even: bool) -> None:
        """Whole lines, stretches of them and pieces too short for the arithmetic of whole lines
        are not laid by the same instructions: all give the same picture.
        """
        picture = bytearray()
        for row in range(256):
            for column in range(256):
                opacity = row if even else (row + column) % 256
                picture += bytes((opacity, opacity // 2, column % (opacity + 1), opacity))
        expected = b""
        for piece in (256, 64, 16):
            canvas = Canvas(256, 256)
            for level in range(256):  # the four values of a pixel are the number of its column
                canvas.fill([box(level, 0, level + 1, 256)], RGBA(255, 255, 255, level))
            expected = expected or pasted_by_pixel(canvas, bytes(picture), 256, 0, 0)
            for left in range(0, 256, piece):
                rows = [picture[4 * (256 * row + left) :][: 4 * piece] for row in range(256)]
                canvas.paste(b"".join(rows), piece, left, 0)
            assert canvas.premultiplied() == expected, piece

    def test_an_opaque_picture_takes_the_place_of_what_is_below(self) -> None:
        canvas = painted(40, 3)
        picture = bytes((200, 100, 0, 255)) * (30 * 2)
        canvas.paste(picture, 30, 5, 1)
        pixels = canvas.premultiplied()
        assert pixels[4 * (40 + 5) :][: 4 * 30] == picture[: 4 * 30]
        assert pixels[: 4 * 40] == painted(40, 3).premultiplied()[: 4 * 40]

    def test_an_empty_picture_changes_nothing(self) -> None:
        canvas = painted(300, 2)
        canvas.paste(bytes(4 * 300 * 2), 300, 0, 0)
        assert canvas.premultiplied() == painted(300, 2).premultiplied()

    @pytest.mark.parametrize(
        ("x", "y"),
        [(30, 0), (31, 1), (500, 0), (-20, 0), (-21, 1), (0, 4), (0, -2), (30, 4), (-20, -2)],
    )
    def test_a_picture_beyond_an_edge_changes_nothing(self, x: int, y: int) -> None:
        canvas = painted(30, 4)
        before = canvas.premultiplied()
        canvas.paste(bytes((9, 8, 7, 200)) * (20 * 2), 20, x, y)
        assert canvas.premultiplied() == before
        assert len(canvas.rgb()) == 3 * 30 * 4

    def test_a_picture_across_an_edge_is_cut_there(self) -> None:
        for x, y in ((-7, -1), (25, 3), (-7, 3), (25, -1)):
            canvas = painted(30, 4)
            picture = some_line(random.Random(x), 20 * 2)
            expected = pasted_by_pixel(canvas, picture, 20, x, y)
            canvas.paste(picture, 20, x, y)
            assert canvas.premultiplied() == expected


# --------------------------------------------------------------------------- #
# A hole
# --------------------------------------------------------------------------- #
def erased_by_pixel(canvas: Canvas, box: Box) -> bytes:
    """What ``erase`` must make of the picture: each pixel of the box nothing, the others as they
    were.
    """
    left, top, right, bottom = box
    pixels = bytearray(canvas.premultiplied())
    for row in range(canvas.height):
        for column in range(canvas.width):
            if left <= column < right and top <= row < bottom:
                at = 4 * (row * canvas.width + column)
                pixels[at : at + 4] = bytes(4)
    return bytes(pixels)


class TestErase:
    @pytest.mark.parametrize(
        "box",
        [(3, 2, 9, 7), (0, 0, 20, 10), (0, 0, 1, 1), (19, 9, 20, 10), (5, 0, 6, 10), (0, 4, 20, 5)],
    )
    def test_the_pixels_of_the_box_are_nothing_and_the_others_as_they_were(self, box: Box) -> None:
        canvas = painted(20, 10)
        expected = erased_by_pixel(canvas, box)
        canvas.erase(box)
        assert canvas.premultiplied() == expected

    def test_every_plane_is_exactly_zero_not_nearly(self) -> None:
        canvas = painted(20, 10)
        canvas.erase((2, 2, 18, 8))
        for row in range(2, 8):
            line = canvas.premultiplied()[4 * (row * 20 + 2) : 4 * (row * 20 + 18)]
            assert line == bytes(4 * 16)
        # and in the other forms of the picture
        assert canvas.rgba()[4 * (3 * 20 + 3) :][:4] == bytes(4)
        assert canvas.rgb()[3 * (3 * 20 + 3) :][:3] == bytes(3)

    def test_a_translucent_color_over_an_opaque_one_is_erased_too(self) -> None:
        canvas = Canvas(6, 2)
        canvas.fill([box(0, 0, 6, 2)], RGBA(10, 200, 30, 255))
        canvas.fill([box(0, 0, 6, 2)], RGBA(255, 0, 0, 77))
        assert canvas.premultiplied()[3] == 255
        canvas.erase((1, 0, 5, 2))
        assert canvas.premultiplied()[4 : 4 + 16] == bytes(16)
        assert canvas.premultiplied()[3] == 255  # the pixel before the box stays

    @pytest.mark.parametrize(
        "box",
        [(-5, -5, 3, 3), (15, 5, 40, 40), (-10, 3, 100, 6), (2, -9, 7, 100), (-9, -9, 99, 99)],
    )
    def test_a_box_beyond_the_picture_is_cut_at_its_edge(self, box: Box) -> None:
        canvas = painted(20, 10)
        left, top, right, bottom = box
        cut = max(left, 0), max(top, 0), min(right, 20), min(bottom, 10)
        expected = erased_by_pixel(canvas, cut)
        canvas.erase(box)
        assert canvas.premultiplied() == expected

    @pytest.mark.parametrize(
        "box",
        [
            (5, 5, 5, 8),  # no width
            (5, 5, 8, 5),  # no height
            (8, 2, 3, 7),  # right of the left edge, reversed
            (3, 7, 9, 2),  # bottom above the top
            (20, 0, 30, 10),  # beyond the right edge
            (0, 10, 20, 20),  # beyond the bottom
            (-9, 0, -1, 10),  # before the left edge
            (0, -9, 20, 0),  # above the top
        ],
    )
    def test_an_empty_or_outside_box_changes_nothing(self, box: Box) -> None:
        canvas = painted(20, 10)
        before = canvas.premultiplied()
        canvas.erase(box)
        assert canvas.premultiplied() == before

    def test_what_is_drawn_after_it_is_drawn_on_nothing(self) -> None:
        canvas = painted(20, 10)
        canvas.erase((4, 4, 10, 8))
        canvas.fill([box(0, 0, 20, 10)], RGBA(255, 0, 0, 128))
        # over nothing, half a red is half a red; over what was there it is more
        assert canvas.premultiplied()[4 * (5 * 20 + 6) :][:4] == bytes((128, 0, 0, 128))
        assert canvas.premultiplied()[4 * (5 * 20 + 12) :][:4] != bytes((128, 0, 0, 128))


def test_a_picture_is_at_the_corner_of_what_it_shows() -> None:
    canvas = Canvas(3, 2)
    assert (canvas.left, canvas.top) == (0, 0)


# --------------------------------------------------------------------------- #
# The mask of outlines
# --------------------------------------------------------------------------- #
class TestMask:
    @pytest.mark.parametrize("cut", [None, (20, 10, 60, 45), (-5, -5, 40, 200), (50, 50, 50, 60)])
    def test_it_is_the_opacity_of_the_outlines_filled_with_an_opaque_color(
        self, cut: Box | None
    ) -> None:
        canvas = Canvas(90, 60)
        canvas.fill(OUTLINES, RGBA(255, 255, 255, 255), cut)
        mask = coverage(OUTLINES, 90, 60, cut)
        assert mask == canvas.premultiplied()[3::4]
        assert len(mask) == 90 * 60
        assert (len(set(mask)) > 2) == (cut != (50, 50, 50, 60))  # smooth edges, or nothing

    def test_whole_pixels_are_full_and_the_others_empty(self) -> None:
        mask = coverage([box(2, 1, 5, 3)], 6, 4)
        rows = [mask[at : at + 6] for at in range(0, 24, 6)]
        assert [row.hex() for row in rows] == ["0" * 12, "0000ffffff00", "0000ffffff00", "0" * 12]

    def test_half_a_pixel_is_half_covered(self) -> None:
        assert coverage([box(0.5, 0, 2, 1)], 3, 1) == bytes((128, 255, 0))

    def test_no_outline_no_pixel(self) -> None:
        assert coverage([], 4, 3) == bytes(12)
        assert coverage(OUTLINES, 0, 5) == b""


# --------------------------------------------------------------------------- #
# Outlines drawn more than once
# --------------------------------------------------------------------------- #
@pytest.fixture
def worked_out(monkeypatch: pytest.MonkeyPatch) -> list[Box]:
    """The boxes for which the pieces of lines of outlines are worked out, from now on."""
    asked: list[Box] = []
    real = canvas_module.runs

    def counted(polygons: Iterable[Polygon], box: Box) -> Iterator[Run]:
        asked.append(box)
        return real(polygons, box)

    monkeypatch.setattr(canvas_module, "runs", counted)
    return asked


class TestCover:
    #: A box, then others in the order they are asked: within it, the same, across its edges,
    #: around it, empty, and away from the outlines.
    BOXES: list[Box] = [
        (0, 0, 90, 60), (20, 10, 60, 45), (0, 0, 90, 60), (-5, 30, 40, 200), (-50, -50, 300, 300),
        (50, 50, 50, 60), (200, 0, 300, 60), (61, 0, 62, 60),
    ]  # fmt: skip

    def test_its_pieces_of_lines_are_those_of_its_outlines_in_any_box(self) -> None:
        cover = Cover(OUTLINES)
        for asked in self.BOXES:
            assert sorted(cover.runs(asked)) == sorted(runs(OUTLINES, asked)), asked

    def test_they_are_worked_out_once_for_a_box_and_those_that_it_holds(
        self, worked_out: list[Box]
    ) -> None:
        cover = Cover(OUTLINES)
        assert worked_out == []  # not before they are asked
        cover.runs((0, 0, 90, 60))
        assert len(worked_out) == 1
        for held in [(20, 10, 60, 45), (0, 0, 90, 60), (89, 59, 90, 60), (50, 50, 50, 60)]:
            cover.runs(held)
        cover.mask(10, 5, 30, 40)
        cover.mask(0, 0, 90, 60, (20, 10, 60, 45))
        assert len(worked_out) == 1
        cover.runs((-5, 30, 40, 200))  # the left of it was not asked yet
        assert len(worked_out) == 2

    def test_a_box_beyond_the_outlines_is_as_good_as_all_of_them(
        self, worked_out: list[Box]
    ) -> None:
        """Nothing is inside outlines further than their points."""
        cover = Cover([box(30.5, 20, 50, 40.25)])
        everything = cover.runs((-1000, -1000, 1000, 1000))
        assert sorted(everything) == sorted(runs([box(30.5, 20, 50, 40.25)], (0, 0, 90, 60)))
        assert cover.runs((0, 0, 90, 60)) == everything
        assert cover.runs((30, 20, 50, 41)) == everything
        assert cover.runs((60, 0, 90, 60)) == []
        assert len(worked_out) == 1

    @pytest.mark.parametrize("cut", [None, (20, 10, 60, 45), (-5, -5, 40, 200), (50, 50, 50, 60)])
    @pytest.mark.parametrize("corner", [(0, 0), (-7, 12), (40, -30), (500, 500)])
    def test_its_mask_is_that_of_a_picture_whose_corner_is_anywhere(
        self, corner: tuple[int, int], cut: Box | None
    ) -> None:
        x, y = corner
        mask = Cover(OUTLINES).mask(x, y, 70, 50, cut)
        assert mask == mask_by_pixel(OUTLINES, x, y, 70, 50, cut)
        if cut is None:
            assert any(mask) == (corner != (500, 500))

    def test_no_outline_no_pixel(self) -> None:
        assert Cover([]).runs((0, 0, 10, 10)) == []
        assert Cover([[]]).mask(0, 0, 4, 3) == bytes(12)

    def test_a_picture_is_filled_from_it_as_from_its_outlines(self, worked_out: list[Box]) -> None:
        cuts = (None, (20, 10, 60, 45), (-5, -5, 40, 200))
        filled = [painted(90, 60) for _ in cuts]
        del worked_out[:]
        cover = Cover(OUTLINES)
        silhouette = cover.mask(-10, -10, 120, 90)
        for canvas, cut in zip(filled, cuts, strict=True):
            canvas.fill(cover, RGBA(255, 136, 0, 200), cut)
        assert len(worked_out) == 1  # for the mask, which holds all that the pictures show
        for canvas, cut in zip(filled, cuts, strict=True):
            expected = painted(90, 60)
            expected.fill(OUTLINES, RGBA(255, 136, 0, 200), cut)
            assert canvas.premultiplied() == expected.premultiplied()
        rows = [silhouette[at : at + 120] for at in range(0, len(silhouette), 120)]
        assert b"".join(row[10:100] for row in rows[10:70]) == coverage(OUTLINES, 90, 60)


def mask_by_pixel(
    polygons: list[Polygon], left: int, top: int, width: int, height: int, cut: Box | None
) -> bytes:
    """What ``Cover.mask`` must give: each pixel of each piece of line, one by one."""
    mask = bytearray(width * height)
    for y, start, end, share in runs(polygons, cut or (left, top, left + width, top + height)):
        for x in range(start, end):
            if left <= x < left + width and top <= y < top + height:
                mask[(y - top) * width + x - left] = share
    return bytes(mask)


# --------------------------------------------------------------------------- #
# Outlines filled with a gradient
# --------------------------------------------------------------------------- #
class TestShade:
    @pytest.mark.parametrize("angle", [0, 90, 180, 30, 211])
    @pytest.mark.parametrize(
        ("fill", "end"),
        [("#FF8800", "#0044FF"), ("#FF8800CC", "#0044FF00"), ("#102030", "#122232")],
        ids=["opaque", "to transparent", "three bands"],
    )
    def test_each_pixel_takes_the_color_of_its_band(self, angle: int, fill: str, end: str) -> None:
        shade = gradient(fill, end, angle, box(0, 0, 70, 50))
        for x, y in ((8, 5), (-13, 21)):
            canvas = painted(90, 60)
            expected = shaded_by_pixel(canvas, OUTLINES, shade, x, y)
            canvas.shade(OUTLINES, shade, x, y)
            assert canvas.premultiplied() == expected, (x, y)

    def test_the_lines_of_a_box_on_whole_pixels(self) -> None:
        """Every line is cut alike by a gradient from left to right: the same pixels again."""
        shade = gradient("#FF880080", "#0044FF", 0, box(0, 0, 60, 30))
        canvas = painted(90, 60)
        expected = shaded_by_pixel(canvas, [box(10, 5, 70, 35)], shade, 10, 5)
        canvas.shade([box(10, 5, 70, 35)], shade, 10, 5)
        assert canvas.premultiplied() == expected

    def test_nothing_is_drawn_outside_the_box(self) -> None:
        shade = gradient("#FF8800", "#0044FF", 30, box(0, 0, 70, 50))
        canvas = painted(90, 60)
        cut = (20, 10, 200, 45)
        expected = shaded_by_pixel(canvas, OUTLINES, shade, 8, 5, cut)
        canvas.shade(OUTLINES, shade, 8, 5, cut)
        assert canvas.premultiplied() == expected
        assert expected[: 4 * 90 * 10] == painted(90, 60).premultiplied()[: 4 * 90 * 10]

    @pytest.mark.parametrize("angle", [0, 45, 90])
    def test_a_gradient_of_one_opaque_color_is_that_color(self, angle: int) -> None:
        shade = gradient("#FF8800", "#FF8800", angle, box(0, 0, 70, 50))
        shaded, filled = painted(90, 60), painted(90, 60)
        shaded.shade(OUTLINES, shade, 8, 5)
        filled.fill(OUTLINES, RGBA.from_hex("#FF8800"))
        assert shaded.premultiplied() == filled.premultiplied()
