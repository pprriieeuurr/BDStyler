"""A shape may go beyond its menu, where it is cut: Qt and the drawing without Qt cut it at the
same place, whatever it is made of.

The check of a project accepts a shape as long as some of it is in the menu
(``ShapeElement.in_frame``): each menu here is compiled before it is drawn.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtGui import QImage

from bdstyler.models import Button, Rect, ShapeElement, ShapeKind, validate_project

from .test_menus import Pair, box, difference, draw, project_with

#: The color of the menus of ``project_with``, and their frame.
BACKGROUND = "#203040"
MENU = Rect(0, 0, 1920, 1080)

#: Where a shape of 420 × 240 lies across each edge and each corner of the menu: upright or
#: turned, some of it is in the menu and some is not.
ACROSS: dict[str, Rect] = {
    "left": Rect(-150, 420, 420, 240),
    "right": Rect(1650, 420, 420, 240),
    "top": Rect(750, -100, 420, 240),
    "bottom": Rect(750, 940, 420, 240),
    "top-left": Rect(-150, -100, 420, 240),
    "top-right": Rect(1650, -100, 420, 240),
    "bottom-left": Rect(-150, 940, 420, 240),
    "bottom-right": Rect(1650, 940, 420, 240),
}
#: The kinds of the shapes that are put there, in that order: those that have corners.
CORNERED = (
    ShapeKind.RECTANGLE,
    ShapeKind.ARROW,
    ShapeKind.STAR,
    ShapeKind.TRIANGLE,
    ShapeKind.HEART,
    ShapeKind.RECTANGLE,
    ShapeKind.SPEECH_BUBBLE,
    ShapeKind.HEXAGON,
)

#: What a shape is made of, by name: its color alone, a border, a gradient, a shadow.
LOOKS: dict[str, dict[str, object]] = {
    "plain": {"fill": "#FF8800"},
    "border": {"fill": "#FF8800CC", "stroke_color": "#FFFFFF", "stroke_width": 14},
    "gradient": {
        "fill": "#FF8800",
        "gradient": True,
        "gradient_color": "#0044FF",
        "gradient_angle": 30,
    },
    "shadow": {
        "fill": "#FF8800",
        "corner_radius": 30,
        "shadow": True,
        "shadow_color": "#000000CC",
        "shadow_dx": 18,
        "shadow_dy": 14,
        "shadow_blur": 10,
    },
}

ANGLES = (0, 45, 90)

#: A button out of the way of the shapes: a menu must have one.
BUTTON = Rect(760, 850, 400, 90)


class FurtherApart(AssertionError):
    """Channels of two pictures are more than the 12 levels of :func:`same_shapes` apart."""


def same_shapes(pair: Pair) -> None:
    """The two pictures show the same shapes, as ``test_menu_effects`` asks it: few channels
    more than a level apart (the smooth edges, worked out otherwise), and none far apart, as a
    shape cut at another place would be.
    """
    assert difference(pair, 1) < 0.02
    far = difference(pair, 12)  # a share of the four channels of each pixel
    if far:
        count = round(far * 4 * pair[0].width() * pair[0].height())
        raise FurtherApart(f"{count} channels are more than 12 levels apart")


def around(rect: Rect) -> Rect:
    """What the menu shows of the square in which a shape of 420 × 240 made in ``rect`` draws,
    however it is turned, its shadow included."""
    x, y = rect.x + rect.width // 2, rect.y + rect.height // 2
    left, top = max(x - 280, 0), max(y - 280, 0)
    return Rect(left, top, min(x + 280, MENU.right) - left, min(y + 280, MENU.bottom) - top)


def cut(image: QImage, area: Rect) -> QImage:
    return image.copy(area.x, area.y, area.width, area.height)


def drawn_across(
    kinds: tuple[ShapeKind, ...], look: str, rotation: int, folder: Path, fonts: Path
) -> Pair:
    """The background of a menu of eight shapes of these kinds, one across each edge and each
    corner, made of ``look`` and turned ``rotation`` degrees: by Qt, then without it."""
    shapes = [
        ShapeElement(id=place, shape=kind, rect=rect, rotation=rotation, **LOOKS[look])
        for (place, rect), kind in zip(ACROSS.items(), kinds, strict=True)
    ]
    for shape in shapes:
        assert not MENU.contains(shape.rect) and not MENU.contains(shape.extent), shape.id
    project = project_with(*shapes, Button(label="", rect=BUTTON))
    assert validate_project(project) == []
    background, *_states = draw(project, folder, fonts)
    for image in background:
        assert (image.width(), image.height()) == (1920, 1080)
        # Something is drawn against each of the four edges: no shape was left out as a whole.
        assert box(image, BACKGROUND, other=True) == (0, 0, 1919, 1079)
    return background


@pytest.mark.parametrize("rotation", ANGLES)
@pytest.mark.parametrize("look", list(LOOKS))
def test_shapes_across_the_edges_and_the_corners_of_the_menu_are_cut_alike(
    tmp_path: Path, fonts: Path, look: str, rotation: int
) -> None:
    """In the whole picture, then around each shape: there the share of the channels is counted
    where the shape is, and a shape drawn otherwise is not lost among seven others.
    """
    qt, ours = drawn_across(CORNERED, look, rotation, tmp_path, fonts)
    same_shapes((qt, ours))
    for place, rect in ACROSS.items():
        seen = around(rect)
        alone = (cut(qt, seen), cut(ours, seen))
        assert difference(alone, 12) == 0, place
        assert difference(alone, 1) < 0.02, place


# --------------------------------------------------------------------------- #
# Ellipses
# --------------------------------------------------------------------------- #
#: An ellipse that is not turned and has no gradient is drawn by Qt along curves of its own
#: (``drawEllipse``, and its pen for a border) and without Qt as a polygon (``box_outline``).
#: Their smooth edges are further apart than the 12 levels of ``same_shapes``, inside a menu as
#: across its edges: ``test_box_strokes`` says so of a border (``same_but_for_the_edges``). By
#: look and angle, for the eight ellipses of ``drawn_across``: how many channels are more than
#: 12 levels apart, and by how much the furthest ones are.
UPRIGHT_ELLIPSES: dict[tuple[str, int], tuple[int, int]] = {
    ("plain", 0): (194, 21),
    ("plain", 90): (259, 21),
    ("border", 0): (5346, 87),
    ("border", 90): (7307, 87),
    ("shadow", 0): (221, 23),
    ("shadow", 90): (310, 23),
}


def ellipses() -> list[object]:
    """Each look at each angle, the ones of ``UPRIGHT_ELLIPSES`` expected to fail: by the 12
    levels of ``same_shapes`` and by nothing else, which would be a failure like any other.
    """
    cases: list[object] = []
    for look in LOOKS:
        for rotation in ANGLES:
            if (look, rotation) not in UPRIGHT_ELLIPSES:
                cases.append((look, rotation))
                continue
            channels, most = UPRIGHT_ELLIPSES[look, rotation]
            reason = (
                "Qt and the drawing without Qt do not draw the smooth edge of an upright ellipse "
                f"alike, in a menu or across its edges: {channels} channels are more than 12 "
                f"levels apart, {most} at most"
            )
            expected = pytest.mark.xfail(strict=True, raises=FurtherApart, reason=reason)
            cases.append(pytest.param(look, rotation, marks=expected))
    return cases


@pytest.mark.parametrize(("look", "rotation"), ellipses())
def test_ellipses_across_the_edges_and_the_corners_of_the_menu_are_cut_alike(
    tmp_path: Path, fonts: Path, look: str, rotation: int
) -> None:
    """Each of the eight is drawn by both, and no further apart than ``test_menus`` lets an
    ellipse be inside a menu: few channels more than a level apart, in the whole picture and
    around each of them. Turned, or filled with a gradient, they also are as near as
    ``same_shapes`` asks; upright, their smooth edges are not, in a menu or across its edges
    (``UPRIGHT_ELLIPSES``), and the next test says what the frame has to do with it.
    """
    qt, ours = drawn_across((ShapeKind.ELLIPSE,) * 8, look, rotation, tmp_path, fonts)
    for place, rect in ACROSS.items():
        seen = around(rect)
        assert difference((cut(qt, seen), cut(ours, seen)), 1) < 0.02, place
    same_shapes((qt, ours))  # the whole picture: a level apart, then the 12 levels


#: An ellipse inside the menu, and how far to its right the same one lies across the right edge.
INSIDE = Rect(700, 420, 420, 240)
MOVED = 950


@pytest.mark.parametrize("rotation", [0, 90])
@pytest.mark.parametrize("look", ["plain", "border", "shadow"])
def test_the_edge_of_the_menu_changes_nothing_of_what_each_drawing_shows_of_an_ellipse(
    tmp_path: Path, fonts: Path, look: str, rotation: int
) -> None:
    """In each of the two drawings, what is seen of an upright ellipse across the right edge is,
    pixel for pixel, the left of the same ellipse inside the menu. The two drawings are as far
    apart inside the menu as across its edge: the frame cuts both alike.
    """
    both = [
        ShapeElement(shape=ShapeKind.ELLIPSE, rect=rect, rotation=rotation, **LOOKS[look])
        for rect in (INSIDE, INSIDE.moved(MOVED, 0))
    ]
    background, *_states = draw(project_with(*both, Button(label="", rect=BUTTON)), tmp_path, fonts)
    seen = around(INSIDE.moved(MOVED, 0))
    assert seen.right == MENU.right and seen.width < 420  # some of it only
    there = seen.moved(-MOVED, 0)
    for image in background:
        assert cut(image, seen) == cut(image, there)
    across = (cut(background[0], seen), cut(background[1], seen))
    inside = (cut(background[0], there), cut(background[1], there))
    assert difference(across, 12) == difference(inside, 12) > 0


# --------------------------------------------------------------------------- #
# Larger than the menu
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize(
    ("look", "rotation"),
    [("gradient", 0), *((look, rotation) for look in LOOKS for rotation in (45, 90))],
)
def test_a_shape_larger_than_the_menu_is_cut_alike(
    tmp_path: Path, fonts: Path, look: str, rotation: int
) -> None:
    """As a file written by hand holds it. Upright, it goes beyond the four edges at once, and
    the menu shows the middle of its gradient; standing, beyond the top and the bottom; turned
    an eighth of a turn, it leaves two corners of the menu, where its edges are seen.
    """
    larger = ShapeElement(rect=Rect(-300, -260, 2400, 1500), rotation=rotation, **LOOKS[look])
    background, *_states = draw(project_with(larger), tmp_path, fonts)
    same_shapes(background)


# --------------------------------------------------------------------------- #
# Drawn wholly beyond the menu
# --------------------------------------------------------------------------- #
#: Shapes that the check accepts, for one of their two boxes has pixels in the menu, and of which
#: the menu holds nothing at the angle that they have: by name, their kind, their ``rect`` and
#: their angle. The check does not read that angle, and both drawings are asked for them.
BEYOND: dict[str, tuple[ShapeKind, Rect, int]] = {
    "standing below": (ShapeKind.ELLIPSE, Rect(900, 1000, 20, 400), 90),
    "standing to the right": (ShapeKind.ARROW, Rect(1900, 300, 400, 20), 270),
    "standing to the left": (ShapeKind.RECTANGLE, Rect(-380, 600, 400, 20), 90),
    "standing above": (ShapeKind.STAR, Rect(1200, -380, 20, 400), 270),
    "leaning to the right": (ShapeKind.ARROW, Rect(1910, 700, 400, 20), 45),
    "upright to the right": (ShapeKind.ELLIPSE, Rect(1988, 5, 21, 589), 180),
}


@pytest.mark.parametrize("look", list(LOOKS))
def test_a_shape_drawn_wholly_beyond_the_menu_is_accepted_and_shows_nothing_in_either_drawing(
    tmp_path: Path, fonts: Path, look: str
) -> None:
    """Each drawing gives the menu as it is without these shapes, and neither fails on them."""
    beyond = [
        ShapeElement(id=place, shape=kind, rect=rect, rotation=rotation, **LOOKS[look])
        for place, (kind, rect, rotation) in BEYOND.items()
    ]
    for shape in beyond:
        assert shape.in_frame(shape.rect, MENU), shape.id
        if shape.rotation % 90 == 0:  # the box that it fills is known: it is not in the menu
            assert not MENU.intersects(shape.extent), shape.id
    project = project_with(*beyond, Button(label="", rect=BUTTON))
    assert validate_project(project) == []
    drawn, *_states = draw(project, tmp_path / "with", fonts)
    bare, *_states = draw(project_with(Button(label="", rect=BUTTON)), tmp_path / "without", fonts)
    assert drawn[0] == bare[0]  # Qt
    assert drawn[1] == bare[1]  # without Qt
