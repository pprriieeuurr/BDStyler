"""A button in the shape of a decoration (issue #40), drawn by Qt and drawn without it: its fill,
its picture, its video and its border follow the outline, the same in both within the tolerance of
the other pictures of the buttons (8 levels, 1 % of the channels), and its label is as whole as in
a rectangle, moved by the same in both (the letters themselves may differ between the two
renderers, as in every button, so each one's label is compared with that of its own rectangle).
"""

from __future__ import annotations

import math
from itertools import pairwise
from pathlib import Path

import pytest
from PySide6.QtGui import QImage

from bdstyler.core import thumbnail_area
from bdstyler.core.thumbnail_area import layout_of
from bdstyler.encoders.ffmpeg import Frame
from bdstyler.gui.menu_raster import render_button
from bdstyler.models import Button, ButtonState, ButtonStyle, Rect, ShapeKind
from bdstyler.models.shapes import Point, button_figure
from bdstyler.raster import menus

from .picture_support import CLEAR, button_of, halves, style_of
from .test_button_pictures_parity import as_image
from .test_menus import Pair, difference, draw, project_with

STATES = list(ButtonState)
SHAPES = list(ShapeKind)


def both(button: Button, state: ButtonState, fonts: Path, **video: object) -> Pair:
    """The button drawn by Qt, then without it; ``video``: its picture, or the hole."""
    return (
        render_button(button, state, **video),  # type: ignore[arg-type]
        as_image(menus.draw_button(button, state, fonts, **video)),  # type: ignore[arg-type]
    )


def alike(pair: Pair) -> None:
    assert difference(pair, 8) < 0.01


def shaped(shape: ShapeKind, border: int, size: tuple[int, int], label: str = "") -> Button:
    return button_of(style_of("#205080", border, shape=shape), size=size, label=label)


def frame_for(button: Button) -> Frame:
    layout = layout_of(button)
    assert layout is not None and layout.size is not None
    width, height = layout.size
    pixels = bytearray()
    for y in range(height):
        for x in range(width):
            pixels += bytes((60 + x * 160 // width, 60 + y * 160 // height, 90, 255))
    return Frame(width, height, bytes(pixels))


def opacity(image: QImage) -> int:
    """How much of the picture is drawn: the sum of the alpha of its pixels."""
    image = image.convertToFormat(QImage.Format.Format_ARGB32)
    return sum(bytes(image.constBits())[3::4])


def inked(image: QImage) -> list[tuple[int, int]]:
    """The pixels, ``(x, y)``, that are at least half opaque."""
    image = image.convertToFormat(QImage.Format.Format_ARGB32)
    alpha = bytes(image.constBits())[3::4]
    width = image.width()
    spots = [divmod(number, width) for number, value in enumerate(alpha) if value >= 128]
    assert spots
    return [(x, y) for y, x in spots]


def drawn_box(image: QImage) -> tuple[int, int, int, int]:
    """Left, top, right and bottom of what is at least half opaque."""
    columns, rows = zip(*inked(image), strict=True)
    return min(columns), min(rows), max(columns), max(rows)


def place(point: Point, outline: tuple[Point, ...]) -> tuple[bool, float]:
    """Whether ``point`` is inside ``outline``, and how far from its edge."""
    x, y = point
    crossings, nearest = 0, math.inf
    for (ax, ay), (bx, by) in pairwise([*outline, outline[0]]):
        if (ay > y) != (by > y) and x < ax + (y - ay) * (bx - ax) / (by - ay):
            crossings += 1
        dx, dy = bx - ax, by - ay
        length = dx * dx + dy * dy
        along = max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / length)) if length else 0.0
        nearest = min(nearest, math.hypot(x - ax - along * dx, y - ay - along * dy))
    return crossings % 2 == 1, nearest


@pytest.mark.parametrize("border", [0, 4, 25])
@pytest.mark.parametrize("shape", SHAPES)
def test_the_three_states_of_a_shape_are_drawn_alike(
    shape: ShapeKind, border: int, fonts: Path
) -> None:
    for size in ((360, 90), (240, 200)):
        for state in STATES:
            alike(both(shaped(shape, border, size), state, fonts))


@pytest.mark.parametrize("shape", SHAPES)
def test_the_fill_follows_the_outline(shape: ShapeKind, fonts: Path) -> None:
    """Inside the shape the color of the state, outside it nothing."""
    size = (240, 200)
    button = shaped(shape, 0, size)
    outline = button_figure(shape, *size, button.style.corner_radius, 0).area
    for image in both(button, ButtonState.NORMAL, fonts):
        inside = outside = 0
        for x in range(2, size[0], 7):
            for y in range(2, size[1], 7):
                within, edge = place((x + 0.5, y + 0.5), outline)
                if edge < 2:
                    continue  # the smooth edge
                if within:
                    inside += 1
                    assert image.pixelColor(x, y).name() == "#205080", (x, y)
                else:
                    outside += 1
                    assert image.pixelColor(x, y).alpha() == 0, (x, y)
        assert inside > 100
        assert outside > 0 or shape in (ShapeKind.RECTANGLE, ShapeKind.SPEECH_BUBBLE)


@pytest.mark.usefixtures("fake_ffmpeg")
@pytest.mark.parametrize("border", [0, 8])
@pytest.mark.parametrize("shape", SHAPES)
def test_a_picture_is_cut_to_the_shape(
    shape: ShapeKind, border: int, fonts: Path, tmp_path: Path
) -> None:
    picture = halves(tmp_path / "halves.png", 240, 200, "#FF0000", "#0000FF")
    button = button_of(
        style_of(CLEAR, border, shape=shape, image_path=picture), size=(240, 200), label=""
    )
    made = button_figure(shape, 240, 200, button.style.corner_radius, border)
    edge = made.outer  # the outline of the shape, and inside it that of its border
    inside = made.ring[-1][::-1] if made.ring else made.area
    for state in STATES:
        pair = both(button, state, fonts)
        alike(pair)
        for image in pair:
            shown = hidden = 0
            for x in range(3, 240, 11):
                for y in range(3, 200, 11):
                    point = (x + 0.5, y + 0.5)
                    within, near = place(point, inside)
                    if within and near >= 2 and abs(x - 120) >= 3:  # not the line in the middle
                        shown += 1
                        half = "#ff0000" if x < 120 else "#0000ff"
                        assert image.pixelColor(x, y).name() == half
                    within, near = place(point, edge)
                    if not within and near >= 2:
                        hidden += 1
                        assert image.pixelColor(x, y).alpha() == 0, (x, y)
            assert shown > 20
            assert hidden > 0 or shape in (ShapeKind.RECTANGLE, ShapeKind.SPEECH_BUBBLE)


@pytest.mark.parametrize("border", [0, 8])
@pytest.mark.parametrize("shape", SHAPES)
def test_a_video_and_its_hole_are_drawn_alike(shape: ShapeKind, border: int, fonts: Path) -> None:
    button = shaped(shape, border, (360, 300))
    button.thumbnail_title_id = "t"
    frame = frame_for(button)
    for state in STATES:
        alike(both(button, state, fonts))  # the play sign
        alike(both(button, state, fonts, frame=frame))
        alike(both(button, state, fonts, hole=True))


@pytest.mark.parametrize("shape", SHAPES)
@pytest.mark.parametrize(
    ("size", "text"),
    [
        ((360, 90), "Lecture du film"),
        ((240, 200), "Chapitres"),
        ((620, 340), "Lecture du film"),
        # labels on several lines, the words of which a rectangle of the same size wraps the same
        ((240, 200), "Les coulisses du tournage"),
        ((400, 300), "La toute première journée de nos vacances à la mer"),
        ((360, 240), "Lecture\ndu film"),
        # capitals and wide letters, which take more lines than the same number of small ones
        ((360, 400), "LES COULISSES DU TOURNAGE"),
        ((300, 420), "MAMAN ET MOI AU MUSÉE"),
    ],
)
def test_a_shape_cuts_no_label_that_a_rectangle_shows(
    shape: ShapeKind, size: tuple[int, int], text: str, fonts: Path
) -> None:
    """The label alone, in white on nothing: as much of it as the rectangle of the same size draws,
    by both renderers, moved up or down by the same in the two. A video button has at least as much
    of it as the rectangle too. The label is in the font that the renderer without Qt draws with,
    so that both wrap it at the same places.
    """
    for video in (False, True):
        pairs = {}
        for kind in (ShapeKind.RECTANGLE, shape):
            button = button_of(style_of(CLEAR, 0, shape=kind), size=size, label=text)
            button.font.family = "Liberation Sans"
            if video:
                button.thumbnail_title_id = "t"
            hole = {"hole": True} if video else {}
            pairs[kind] = both(button, ButtonState.NORMAL, fonts, **hole)
        moves = []
        for image, plain in zip(pairs[shape], pairs[ShapeKind.RECTANGLE], strict=True):
            assert opacity(plain) > 0
            # a long label of a video button is cut as in the rectangle, through its letters: the
            # shape moves it by a fraction of a pixel, which keeps a row of them more or less (4 %
            # of what is seen of such a label on macOS, whose fonts have a gap between lines)
            least = 0.94 if video else 0.99
            assert opacity(image) >= opacity(plain) * least, (shape, size, video)
            left, top, right, bottom = drawn_box(image)
            x0, y0, x1, y1 = drawn_box(plain)
            if not video:  # the same letters, whole: only higher or lower on the button, or
                # sideways toward the room of an arrow or a chevron
                assert abs((right - left) - (x1 - x0)) <= 1
                if shape not in (ShapeKind.ARROW, ShapeKind.CHEVRON):
                    assert (left, right - left) == (x0, x1 - x0)
                assert abs((bottom - top) - (y1 - y0)) <= 1
            moves.append(top - y0)
        assert video or abs(moves[0] - moves[1]) <= 2, moves


def video_of(
    shape: ShapeKind, size: tuple[int, int], text: str, fonts: Path, points: int = 40
) -> Pair:
    """The label of a video button alone, in white on nothing (its picture is a hole)."""
    button = button_of(style_of(CLEAR, 0, shape=shape), size=size, label=text)
    button.font.family = "Liberation Sans"
    button.font.size = points
    button.thumbnail_title_id = "t"
    return both(button, ButtonState.NORMAL, fonts, hole=True)


@pytest.mark.parametrize("shape", [ShapeKind.ARROW, ShapeKind.CHEVRON])
def test_the_label_of_a_video_is_written_under_its_picture(shape: ShapeKind, fonts: Path) -> None:
    """An arrow and a narrow chevron put the picture off the middle of the button: both renderers
    write the label under it.
    """
    size = (320, 240)
    button = button_of(style_of(CLEAR, 0, shape=shape), size=size, label="Film")
    button.thumbnail_title_id = "t"
    layout = layout_of(button)
    assert layout is not None
    middle = (layout.sign.left + layout.sign.right) / 2
    assert abs(middle - size[0] / 2) > 5
    for image in video_of(shape, size, "Film", fonts):
        left, _, right, _ = drawn_box(image)
        assert abs((left + right + 1) / 2 - middle) <= 3


@pytest.mark.parametrize(("shape", "middle"), [(ShapeKind.ARROW, 90), (ShapeKind.CHEVRON, 166)])
def test_the_label_is_written_in_the_room_of_a_shape_off_the_middle(
    shape: ShapeKind, middle: int, fonts: Path
) -> None:
    """Without a video too, both renderers write a short label where an arrow or a narrow chevron
    has room for it, inside its outline, rather than across the notch or the head: in the middle
    of the room of the arrow, and right of that of the chevron, whose notch a word as wide as
    this one would cross there.
    """
    size = (240, 240)
    button = button_of(style_of(CLEAR, 0, shape=shape), size=size, label="Film")
    inside = button_figure(shape, *size, 0, 0).area
    for image in both(button, ButtonState.NORMAL, fonts):
        left, _, right, _ = drawn_box(image)
        assert abs((left + right + 1) / 2 - middle) <= 3
        for x, y in inked(image):
            within, edge = place((x + 0.5, y + 0.5), inside)
            assert within or edge <= 1, (x, y, edge)


@pytest.mark.parametrize(
    ("size", "text"),
    # labels that the widths that the layout counts with put on two lines, and the renderers on one
    [((240, 240), "Les bonus"), ((320, 240), "Lecture du film")],
)
def test_a_label_moved_under_its_picture_keeps_the_padding(
    size: tuple[int, int], text: str, fonts: Path
) -> None:
    for image in video_of(ShapeKind.ARROW, size, text, fonts):
        left, _, right, _ = drawn_box(image)
        assert left >= 8 and right < size[0] - 8


def assert_as_much_label(found: Pair, plain: Pair) -> None:
    for image, rectangle in zip(found, plain, strict=True):
        assert opacity(rectangle) > 0
        assert opacity(image) >= opacity(rectangle) * 0.97


@pytest.mark.parametrize(
    "text",
    # words that a renderer cuts at a sign, which makes lines that spaces alone do not tell of
    ["Bande-annonce", "Marche/Arrêt\u2014ou", "Qui?Quoi!Comment\u2026", "Des années\u20132026"],
)
@pytest.mark.parametrize("shape", [ShapeKind.TRIANGLE, ShapeKind.DIAMOND, ShapeKind.STAR])
def test_a_shape_cuts_no_line_that_a_sign_makes(shape: ShapeKind, text: str, fonts: Path) -> None:
    size = (316, 420)
    assert_as_much_label(
        video_of(shape, size, text, fonts, 56), video_of(ShapeKind.RECTANGLE, size, text, fonts, 56)
    )


@pytest.mark.parametrize("shape", [ShapeKind.TRIANGLE, ShapeKind.CROSS, ShapeKind.HEART])
def test_a_font_that_takes_more_than_the_layout_counts_is_not_cut(
    shape: ShapeKind, fonts: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The layout of a video button counts the lines without the fonts, so that a font that is
    taller or wider than it counts with, which the computer may have, would be cut by the box that
    it gives the label. Both renderers then give the label what its lines take.
    """
    size, text = (360, 300), "La toute première\njournée"
    plain = video_of(ShapeKind.RECTANGLE, size, text, fonts)
    monkeypatch.setattr(thumbnail_area, "LINE_HEIGHT", 0.5)  # as for a font that is much taller
    assert_as_much_label(video_of(shape, size, text, fonts), plain)


def test_a_menu_of_shaped_buttons_is_compiled_and_drawn(tmp_path: Path, fonts: Path) -> None:
    """One button of each shape on a menu of the disc: the pictures that the compilation asks for,
    the background and the three states of each, from both renderers.
    """
    buttons = [
        Button(
            label="",
            rect=Rect(100 + 350 * (number % 5), 120 + 280 * (number // 5), 300, 200),
            style=ButtonStyle(shape=shape),
        )
        for number, shape in enumerate(SHAPES)
    ]
    project = project_with(*buttons)
    pairs = draw(project, tmp_path, fonts)
    assert len(pairs) == 1 + 3 * len(SHAPES)
    for number, pair in enumerate(pairs):
        assert difference(pair, 8) < 0.01, number
