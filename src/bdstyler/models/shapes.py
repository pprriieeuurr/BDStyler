"""The outlines of the shapes, in pure Python: the editor (Qt) and the menu renderer of the
Android application (:mod:`bdstyler.raster`) draw the same ones.

Coordinates are in pixels, y downwards, in a box of the size of the element; the outlines go
clockwise on the screen. A stroke stays inside the shape; that of a rectangle or an ellipse, which
is as wide as asked, comes out of it once it is wider than a side (:func:`box_drawing`).

A shape is made in its box and turned about the centre of that box, by any angle: it may go beyond
the box. A quarter turn keeps to whole pixels: the shape is made in the box turned with it
(:func:`quarter_box`), by the arithmetic of a shape that is not turned, and is as sharp.

A button may have any of these shapes, upright: :func:`button_figure` draws it, :func:`content_box`
is the room that the shape leaves inside, where :func:`label_box` puts the label.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Iterable, Sequence
from functools import lru_cache
from itertools import pairwise
from typing import NamedTuple, TypeVar

from .base import COORDINATE_LIMIT
from .enums import ShapeKind
from .geometry import Rect

__all__ = [
    "ROUNDED",
    "Figure",
    "Point",
    "box_drawing",
    "box_outline",
    "box_stroke_fits",
    "button_figure",
    "content_box",
    "corners",
    "drawing",
    "extent",
    "figure",
    "inset",
    "inside_middle",
    "label_box",
    "outline",
    "quarter_box",
    "shifted_toward",
    "turned",
    "unturned",
]

Point = tuple[float, float]
_Size = TypeVar("_Size", int, float)

#: The shapes whose corners take the radius of the element.
ROUNDED = (ShapeKind.RECTANGLE, ShapeKind.SPEECH_BUBBLE)
#: The shapes drawn as a box: their stroke is that of a pen, as wide as asked.
_BOXES = (ShapeKind.RECTANGLE, ShapeKind.ELLIPSE)
#: How high the body of a speech bubble is, the rest being its tail, as a share of its box.
_BUBBLE_BODY = 0.78
#: What an ellipse and an octagon leave out of their box on each side to hold a rectangle: half of
#: what a square inscribed in a circle leaves of its diameter.
_ROUND_INSET = (1 - math.sqrt(0.5)) / 2
#: The room that a button leaves inside its shape (:func:`content_box`), as shares of its box:
#: left, top, right, bottom. The other shapes have a room that depends on their proportions.
_CONTENT: dict[ShapeKind, tuple[float, float, float, float]] = {
    ShapeKind.RECTANGLE: (0, 0, 1, 1),
    ShapeKind.ELLIPSE: (_ROUND_INSET, _ROUND_INSET, 1 - _ROUND_INSET, 1 - _ROUND_INSET),
    ShapeKind.TRIANGLE: (0.25, 0.5, 0.75, 1),
    ShapeKind.DIAMOND: (0.25, 0.25, 0.75, 0.75),
    ShapeKind.PENTAGON: (0.2, 0.23, 0.8, 1),
    ShapeKind.HEXAGON: (0.175, 0.15, 0.825, 0.85),
    ShapeKind.OCTAGON: (_ROUND_INSET, _ROUND_INSET, 1 - _ROUND_INSET, 1 - _ROUND_INSET),
    ShapeKind.STAR: (0.3, 0.38, 0.7, 0.73),
    ShapeKind.HEART: (0.2, 0.17, 0.8, 0.64),
    ShapeKind.SPEECH_BUBBLE: (0, 0, 1, _BUBBLE_BODY),
}
#: The most that the moved edge of a round corner may cut off the true one, in pixels, before it
#: is given more points: what the smooth edges of the two renderers differ by anyway.
_MOST_CUT = 0.25
#: The widest stroke of each polygonal shape, as a share of its smallest side: beyond, opposite
#: edges of its thinnest part would cross.
_STROKE_SHARE = {
    ShapeKind.TRIANGLE: 0.2,
    ShapeKind.DIAMOND: 0.25,
    ShapeKind.PENTAGON: 0.25,
    ShapeKind.HEXAGON: 0.25,
    ShapeKind.OCTAGON: 0.25,
    ShapeKind.STAR: 0.14,
    ShapeKind.HEART: 0.22,
    ShapeKind.ARROW: 0.18,
    ShapeKind.CHEVRON: 0.15,
    ShapeKind.PARALLELOGRAM: 0.2,
    ShapeKind.CROSS: 0.14,
    ShapeKind.BANNER: 0.2,
    ShapeKind.SPEECH_BUBBLE: 0.2,
}


def outline(
    shape: ShapeKind, width: float, height: float, *, radius: float = 0, rotation: int = 0
) -> list[Point]:
    """The edge of ``shape`` filling a ``width`` × ``height`` box, turned ``rotation`` degrees
    clockwise (0, 90, 180 or 270); ``radius``: that of the corners (:data:`ROUNDED`).
    """
    turned = rotation in (90, 270)
    own_width, own_height = (height, width) if turned else (width, height)
    points = _MAKERS[shape](own_width, own_height, radius)
    if rotation == 90:
        points = [(width - y, x) for x, y in points]
    elif rotation == 180:
        points = [(width - x, height - y) for x, y in points]
    elif rotation == 270:
        points = [(y, height - x) for x, y in points]
    return _distinct(points)


@lru_cache(maxsize=256)
def drawing(
    shape: ShapeKind,
    width: int,
    height: int,
    radius: int = 0,
    rotation: int = 0,
    stroke: int = 0,
) -> tuple[tuple[Point, ...], tuple[tuple[Point, ...], ...]]:
    """What draws a shape: the area of its color and, with a stroke, the two outlines of its edge
    (the outer one, then the inner one reversed, so that filling both leaves a ring).
    """
    points = outline(shape, width, height, radius=radius, rotation=rotation)
    share = _STROKE_SHARE.get(shape, 0.25)
    thickness = min(float(stroke), min(width, height) * share)
    if thickness <= 0:
        return tuple(points), ()
    # The color goes to the middle of the stroke, as under the pen of a rectangle.
    area = inset(points, thickness / 2)
    inner = inset(points, thickness)
    return tuple(area), (tuple(points), tuple(reversed(inner)))


def inset(points: Sequence[Point], distance: float) -> list[Point]:
    """The outline ``distance`` inside ``points``, with sharp corners.

    Edges that shrink to nothing (small rounded corners, tips) leave their neighbours to meet.
    """
    edges: list[tuple[Point, Point]] = []  # a point of each moved edge, and its direction
    for start, end in zip(points, [*points[1:], points[0]], strict=True):
        length = math.dist(start, end)
        if length < 1e-9:
            continue
        ux, uy = (end[0] - start[0]) / length, (end[1] - start[1]) / length
        # Inwards, on the right of the way as seen on the screen.
        edges.append(((start[0] - uy * distance, start[1] + ux * distance), (ux, uy)))
    while True:
        corners = [_meet(edges[index - 1], edges[index]) for index in range(len(edges))]
        following = [*corners[1:], corners[0]]
        runs = [
            (next_[0] - corner[0]) * ux + (next_[1] - corner[1]) * uy
            for (_point, (ux, uy)), corner, next_ in zip(edges, corners, following, strict=True)
        ]
        worst = min(range(len(runs)), key=runs.__getitem__)
        if runs[worst] >= -1e-6 or len(edges) <= 3:
            return _distinct(corners)
        del edges[worst]  # turned back: it vanishes


def box_outline(
    left: float, top: float, right: float, bottom: float, radius: float, outwards: float = 0
) -> list[Point]:
    """The edge of a box with round corners (an ellipse if ``radius`` is infinite), moved
    ``outwards``.

    A box given the wrong way round, its right side before its left one or its bottom above its
    top, is rounded by half of the side that is negative, as the painter of Qt rounds it: the
    sign of a video, in a button too small for its margins, is such a box.
    """
    rx, ry = min(radius, (right - left) / 2), min(radius, (bottom - top) / 2)
    return _round_box(left, top, right, bottom, rx, ry, outwards)


def _round_box(
    left: float,
    top: float,
    right: float,
    bottom: float,
    rx: float,
    ry: float,
    outwards: float,
    *,
    far: bool = False,
) -> list[Point]:
    """The edge of a box whose corners are quarters of an ellipse of radii ``rx`` and ``ry``,
    moved ``outwards``.

    ``far``: for an edge moved further than its corners are round. A flat ellipse turns nearly all
    at once at its tips, and its edge moved far away is a wide arc there: the edge then has points
    where its direction has turned by equal angles as well.
    """
    steps = _steps(rx, ry)
    across_first = down_first = [step / steps for step in range(steps + 1)]  # shares of a quarter
    if far and rx and ry:
        turns = math.ceil(2.5 * math.sqrt(abs(outwards) + max(rx, ry)))
        ways = [turn / turns * math.pi / 2 for turn in range(1, turns)]
        across_first = sorted([*across_first, *(_share_turned(way, rx, ry) for way in ways)])
        down_first = sorted([*down_first, *(_share_turned(way, ry, rx) for way in ways)])
    centres = [
        (right - rx, bottom - ry),
        (left + rx, bottom - ry),
        (left + rx, top + ry),
        (right - rx, top + ry),
    ]
    points = []
    for quarter, (x, y) in enumerate(centres):
        for share in down_first if quarter % 2 else across_first:
            angle = (quarter + share) * math.pi / 2
            cos, sin = math.cos(angle), math.sin(angle)
            across, down = (ry or 1) * cos, (rx or 1) * sin  # at right angles to the edge
            shift = outwards / math.hypot(across, down)
            points.append((x + rx * cos + shift * across, y + ry * sin + shift * down))
    return points


def _steps(rx: float, ry: float) -> int:
    """How many chords make a quarter of an ellipse of these radii, both negative in a box given
    the wrong way round both ways.
    """
    longest = max(rx, ry)
    if longest < 0:
        longest = max(-rx, -ry)
    return math.ceil(2.5 * math.sqrt(longest)) or 1  # square corners: as Qt, 1 cuts a border's


def _share_turned(way: float, first: float, second: float) -> float:
    """The share of a quarter of an ellipse after which its edge has turned by the angle ``way``,
    ``first`` being the radius along which the quarter starts and ``second`` the other one.
    """
    return math.atan2(second * math.sin(way), first * math.cos(way)) / (math.pi / 2)


def _cut(rx: float, ry: float, distance: float) -> float:
    """How much the edge of a corner of these radii, moved ``distance`` away with no more points
    than the corner has, cuts off the true one at most.

    From a point to the next one the corner turns, and its moved edge goes straight where the
    true one is an arc, ``distance`` away from the corner: it cuts off what that arc bulges by. A
    corner turns most between the tip of its longer radius and the next point: nearly a quarter
    turn at once, when it is flat.
    """
    turn = math.atan(max(rx, ry) / min(rx, ry) * math.tan(math.pi / 2 / _steps(rx, ry)))
    return distance * (1 - math.cos(turn / 2))


def box_stroke_fits(width: float, height: float, radius: float, stroke: float) -> bool:
    """Whether the stroke of a ``width`` × ``height`` box is simply what lies between the edges
    that its middle gives, moved by half of it outwards and inwards point by point: so is one
    that fits well in its box, which can then be drawn by that arithmetic alone.

    Under the pen of Qt, it is not so for (and :func:`box_drawing` tells what is drawn):

    * a stroke as wide as a side of the box, or wider;
    * square corners, when the inner edges of the stroke have gone through each other both ways
      and far enough to leave a hole between them, where the pen leaves none: three times the
      stroke is then more than the two sides together;
    * round corners whose edge is moved far for the few points that it has: the moved edge
      would cut more than a quarter of a pixel off the true one, at the tips of a flat ellipse
      above all.
    """
    if stroke >= min(width, height):
        return False
    if radius <= 0:
        return 3 * stroke <= width + height
    rx, ry = min(radius, (width - stroke) / 2), min(radius, (height - stroke) / 2)
    return _cut(rx, ry, stroke / 2) <= _MOST_CUT


def box_drawing(
    left: float, top: float, right: float, bottom: float, radius: float, stroke: float
) -> tuple[list[Point], list[list[Point]]]:
    """What draws a box with round corners (an ellipse if ``radius`` is infinite) whose stroke is
    ``stroke`` wide, as the pen of Qt draws it: the area of its color, then the outlines of its
    stroke (the outer one and, where the pen has an inner edge, that one reversed).

    The pen follows the middle of the stroke, half of it on each side: the color goes that far,
    and the stroke stays inside the box as long as it is no wider than a side. Wider, the middle
    of an edge is beyond that of the opposite one: the pen goes round the rectangle that these
    lines make all the same, and the stroke comes out of the box by what it has too much. Qt then
    makes round corners as round as that rectangle allows, the way the pen is too wide.

    With square corners, a pen wider than half of what it goes round covers it. With round ones,
    Qt moves the edge inwards all the same, and it comes out on the far side: one way, the pen
    still covers everything, but both of its edges count in the pixels that they share; both
    ways, the edge leaves an inside again. As wide as a side exactly, the pen goes along a line
    and back: the line, with flat ends, is drawn twice over, and an end that stops half way
    through a pixel fills it. Along no line at all, the pen draws nothing.
    """
    half = stroke / 2
    wider = stroke > right - left, stroke > bottom - top
    # An edge moved far has more points than the one it comes from (see ``_round_box``).
    far = not box_stroke_fits(right - left, bottom - top, radius, stroke)
    left, right = sorted((left + half, right - half))
    top, bottom = sorted((top + half, bottom - half))
    across, down = right - left, bottom - top
    rx = across / 2 if wider[0] and radius > 0 else min(radius, across / 2)
    ry = down / 2 if wider[1] and radius > 0 else min(radius, down / 2)
    area = _round_box(left, top, right, bottom, rx, ry, 0)
    if not half or not (across or down):
        return area, []
    if not (across and down):
        x, y = (0.0, half) if across else (half, 0.0)
        line = box_outline(left - x, top - y, right + x, bottom + y, 0)
        return area, [line, line]
    outer = _round_box(left, top, right, bottom, rx, ry, half, far=far)
    # What the pen leaves inside it, each way: less than nothing once the two sides of the stroke
    # have gone through each other.
    inside = across - stroke, down - stroke
    if min(inside) > 0 or (rx > 0 and ry > 0 and min(inside) < 0):
        inner = _round_box(left, top, right, bottom, rx, ry, -half, far=far)
        return area, [outer, inner[::-1]]
    return area, [outer]


def quarter_box(width: _Size, height: _Size, rotation: int) -> tuple[_Size, _Size, _Size, _Size]:
    """The box that a ``width`` × ``height`` one becomes, turned by a multiple of 90° about its
    centre: its size, then its corner from the corner of the box.

    The corner is at whole pixels: when the sides differ by an odd number, the centre moves by
    half a pixel rather than every edge by as much.
    """
    if rotation % 180 == 0:
        return width, height, 0, 0
    return height, width, (width - height) // 2, (height - width) // 2


def turned(points: Iterable[Point], width: float, height: float, rotation: int) -> list[Point]:
    """Where ``points`` of a ``width`` × ``height`` box go when the box is turned ``rotation``
    degrees clockwise about its centre.

    A quarter turn takes them into the box of :func:`quarter_box`, and rounds nothing.
    """
    quarter, rest = divmod(rotation % 360, 90)
    if rest == 0:
        own_width, own_height, ox, oy = quarter_box(width, height, rotation)
        if quarter == 0:
            return list(points)
        if quarter == 1:
            return [((own_width - y) + ox, x + oy) for x, y in points]
        if quarter == 2:
            return [(width - x, height - y) for x, y in points]
        return [(y + ox, (own_height - x) + oy) for x, y in points]
    angle = math.radians(rotation)
    cos, sin = math.cos(angle), math.sin(angle)
    cx, cy = width / 2, height / 2
    return [
        (cx + (x - cx) * cos - (y - cy) * sin, cy + (x - cx) * sin + (y - cy) * cos)
        for x, y in points
    ]


def corners(width: float, height: float, rotation: int) -> tuple[Point, Point, Point, Point]:
    """The corners of a ``width`` × ``height`` box turned ``rotation`` degrees clockwise about its
    centre, from the corner it had before: those that were its top left, top right, bottom right
    and bottom left ones.
    """
    box: list[Point] = [(0, 0), (width, 0), (width, height), (0, height)]
    first, second, third, fourth = turned(box, width, height, rotation)
    return first, second, third, fourth


def extent(rect: Rect, rotation: int) -> Rect:
    """The box by which a shape turned ``rotation`` degrees is placed in its menu, ``rect`` being
    its own box.

    Turned a quarter turn (90° or 270°), it is the box that the shape fills, on whole pixels
    (:func:`quarter_box`). At any other angle it is ``rect`` itself: the box of a shape does not
    turn with it, and the shape may go beyond it.
    """
    if rotation % 180 != 90:
        return rect
    width, height, ox, oy = quarter_box(rect.width, rect.height, rotation)
    left, top = rect.x + ox, rect.y + oy
    return _within_limits(left, top, left + width, top + height)


def unturned(extent: Rect, rotation: int) -> Rect:
    """The box of the shape turned ``rotation`` degrees that is placed by ``extent``: the one
    that :func:`extent` gives ``extent`` for.
    """
    if rotation % 180 != 90:
        return extent
    width, height, ox, oy = quarter_box(extent.width, extent.height, rotation)
    # An extent is its box moved by the offsets of that box: those of the extent, each along the
    # other axis (not their opposites, when the sides differ by an odd number).
    left, top = extent.x - oy, extent.y - ox
    return _within_limits(left, top, left + width, top + height)


def _within_limits(left: int, top: int, right: int, bottom: int) -> Rect:
    """The rectangle between these edges, cut to what a :class:`Rect` may hold: a shape turned
    at the very limit of the coordinates, far from any menu, still has an extent.
    """
    x = max(-COORDINATE_LIMIT, min(COORDINATE_LIMIT, left))
    y = max(-COORDINATE_LIMIT, min(COORDINATE_LIMIT, top))
    width = max(1, min(COORDINATE_LIMIT, right - x))
    height = max(1, min(COORDINATE_LIMIT, bottom - y))
    return Rect(x, y, width, height)


class Figure(NamedTuple):
    """What draws a shape turned by any angle, from the corner of its box."""

    #: The outline that holds the color: it goes to the middle of the stroke.
    area: tuple[Point, ...]
    #: The stroke: its outer outline, then its inner one reversed, so that filling both leaves a
    #: ring; for a box, what :func:`box_drawing` gives (the outer one alone, or twice the same
    #: one); empty without a stroke.
    ring: tuple[tuple[Point, ...], ...]
    #: The silhouette: the edge of the shape, its stroke included.
    outer: tuple[Point, ...]


@lru_cache(maxsize=256)
def figure(
    shape: ShapeKind,
    width: int,
    height: int,
    radius: int = 0,
    rotation: int = 0,
    stroke: int = 0,
) -> Figure:
    """What both renderers fill for a shape turned ``rotation`` degrees clockwise about the centre
    of its ``width`` × ``height`` box, from the corner of that box.

    At a quarter turn, the outlines are those of the shape made in the turned box
    (:func:`quarter_box`), moved to its place and otherwise the same to the last bit; at any other
    angle, those of the shape that is not turned, through :func:`turned`.
    """
    rotation %= 360
    if rotation % 90 == 0:
        own_width, own_height, ox, oy = quarter_box(width, height, rotation)
        made = _figure_in_a_box(shape, own_width, own_height, radius, rotation, stroke)
        if (ox, oy) == (0, 0):
            return made
        return _placed(made, lambda points: [(x + ox, y + oy) for x, y in points])
    made = _figure_in_a_box(shape, width, height, radius, 0, stroke)
    return _placed(made, lambda points: turned(points, width, height, rotation))


def _figure_in_a_box(
    shape: ShapeKind, width: int, height: int, radius: int, rotation: int, stroke: int
) -> Figure:
    """The figure of a shape that fills a ``width`` × ``height`` box, turned by quarter turns."""
    if shape not in _BOXES:
        area, ring = drawing(shape, width, height, radius, rotation, stroke)
        return Figure(area, ring, ring[0] if ring else area)
    corner = math.inf if shape is ShapeKind.ELLIPSE else radius
    color, stroked = box_drawing(0, 0, width, height, corner, stroke)
    area, ring = tuple(color), tuple(tuple(part) for part in stroked)
    return Figure(area, ring, ring[0] if ring else area)


def _placed(made: Figure, place: Callable[[tuple[Point, ...]], list[Point]]) -> Figure:
    """``made`` with each of its outlines taken where ``place`` puts its points."""
    area = tuple(place(made.area))
    ring = tuple(tuple(place(part)) for part in made.ring)
    return Figure(area, ring, ring[0] if ring else area)


def button_figure(shape: ShapeKind, width: int, height: int, radius: int, stroke: int) -> Figure:
    """What draws a button of another shape than a rectangle, under a border ``stroke`` wide:
    the figure of its shape, upright, whose corners take ``radius`` for the shapes that have one.
    """
    return figure(shape, width, height, radius if shape in ROUNDED else 0, 0, stroke)


def content_box(shape: ShapeKind, width: float, height: float) -> tuple[float, float, float, float]:
    """The rectangle of a ``width`` × ``height`` shape in which what a button holds goes, the
    label and the picture of a video: ``(left, top, right, bottom)``, inside the outline of the
    shape (round corners aside); the whole box for a rectangle.
    """
    if shape is ShapeKind.ARROW:  # the shaft, and half of the head
        head = min(width / 2, height * 0.6)
        return 0, height * 0.28, width - head / 2, height * 0.72
    if shape is ShapeKind.CHEVRON:  # from the notch, to the point, a narrow one a little lower
        depth = min(width / 2, height / 2)
        narrow = max(0.0, (3 * depth - width) / (4 * depth))
        right = width - depth + 2 * depth * narrow
        return depth, narrow * height, right, (1 - narrow) * height
    if shape is ShapeKind.PARALLELOGRAM:
        skew = min(width * 0.3, height * 0.4)
        return skew, 0, width - skew, height
    if shape is ShapeKind.BANNER:
        notch = min(width * 0.15, height * 0.4)
        return notch, 0, width - notch, height
    if shape is ShapeKind.CROSS:  # the arm that goes across
        arm = min(width, height) / 3
        return 0, (height - arm) / 2, width, (height + arm) / 2
    left, top, right, bottom = _CONTENT[shape]
    return left * width, top * height, right * width, bottom * height


def inside_middle(
    shape: ShapeKind,
    width: float,
    height: float,
    middle: float,
    rows: tuple[float, float],
    widest: float,
    gap: float,
) -> float:
    """``middle``, the column on which the lines of a label are centred, moved sideways as far as
    it takes for the widest of them, ``widest`` pixels, to be inside the outline of a ``width`` ×
    ``height`` button of ``shape`` over the ``rows`` that they take (the first and the last),
    ``gap`` pixels from it if there is room. As it was where the line does not fit inside.
    """
    points = outline(shape, width, height)
    first, last = rows
    levels = [first, last, *(y for _, y in points if first < y < last)]
    spans = [span for y in levels if (span := _across(points, y, middle)) is not None]
    if len(spans) < len(levels):
        return middle
    near, far = max(left for left, _ in spans), min(right for _, right in spans)
    if widest > far - near:
        return middle
    kept = widest / 2 + min(gap, (far - near - widest) / 2)
    return min(max(middle, near + kept), far - kept)


def _across(points: Sequence[Point], y: float, middle: float) -> tuple[float, float] | None:
    """The stretch of the row ``y`` that is inside the outline ``points`` and holds the column
    ``middle``; ``None`` if that column is outside.
    """
    crossings = sorted(
        px + (y - py) * (qx - px) / (qy - py)
        for (px, py), (qx, qy) in pairwise([*points, points[0]])
        if (py <= y) != (qy <= y)
    )
    for left, right in zip(crossings[::2], crossings[1::2], strict=True):
        if left <= middle <= right:
            return left, right
    return None


def shifted_toward(left: float, right: float, middle: float, widest: float) -> tuple[float, float]:
    """``(left, right)`` of the box of a label moved sideways toward ``middle``, as far as the
    widest of its lines, ``widest`` pixels wide and centred in the box, stays where the box was.
    """
    off = middle - (left + right) / 2
    shift = math.copysign(min(abs(off), max((right - left - widest) / 2, 0.0)), off)
    return left + shift, right + shift


def label_box(
    shape: ShapeKind, width: float, height: float, padding: float, text_height: float, widest: float
) -> tuple[float, float, float, float]:
    """Where the label of a button that shows no video goes: ``(left, top, right, bottom)``.

    A rectangle keeps its padding all round. Another shape gives the label the width of a
    rectangle, so that no shape cuts a word that a rectangle shows and the label wraps where it
    does there, and moves it up or down to the middle of its content box (:func:`content_box`), as
    high as the padding of the button allows around that middle. It is at least as high as the
    lines of the label take once wrapped to that width (``text_height``), with a little room around
    them, moved away from the middle if it must: a shape cuts no line that a rectangle shows. Where
    the content box is off the middle of the button (an arrow, a narrow chevron), the box is moved
    sideways toward it, further if the widest line (``widest``) would cross the outline there and
    can be inside it (:func:`inside_middle`), as far as that line keeps the padding. A label may
    run over the edge of a narrow shape onto the menu.
    """
    first, last = padding / 2, height - padding / 2
    if shape is ShapeKind.RECTANGLE:
        return padding, first, width - padding, last
    left, top, right, bottom = content_box(shape, width, height)
    middle = (top + bottom) / 2
    taken = min(text_height + padding / 2, last - first)
    high = max(taken, 2 * min(middle - first, last - middle))
    start = min(max(middle - high / 2, first), last - high)
    centre, half = start + high / 2, min(text_height, high) / 2  # the lines are centred
    rows = (centre - half, centre + half)
    across = inside_middle(shape, width, height, (left + right) / 2, rows, widest, padding)
    near, far = shifted_toward(padding, width - padding, across, widest)
    return near, start, far, start + high


def _meet(first: tuple[Point, Point], second: tuple[Point, Point]) -> Point:
    """Where the lines of two moved edges meet."""
    (p, u), (q, v) = first, second
    cross = u[0] * v[1] - u[1] * v[0]
    if abs(cross) < 1e-9:  # in line
        return q
    along = ((q[0] - p[0]) * v[1] - (q[1] - p[1]) * v[0]) / cross
    return p[0] + u[0] * along, p[1] + u[1] * along


def _distinct(points: Sequence[Point]) -> list[Point]:
    """Without the points repeated one after the other."""
    kept: list[Point] = []
    for point in points:
        if not kept or math.dist(point, kept[-1]) > 1e-6:
            kept.append(point)
    if len(kept) > 1 and math.dist(kept[0], kept[-1]) <= 1e-6:
        kept.pop()
    return kept


def _fitted(points: Sequence[Point], width: float, height: float) -> list[Point]:
    """``points`` stretched so that their bounds are the box."""
    left, right = min(x for x, _ in points), max(x for x, _ in points)
    top, bottom = min(y for _, y in points), max(y for _, y in points)
    return [
        ((x - left) / (right - left) * width, (y - top) / (bottom - top) * height)
        for x, y in points
    ]


def _arc(cx: float, cy: float, rx: float, ry: float, start: float, end: float) -> list[Point]:
    """An arc of ellipse from the angle ``start`` up to ``end`` (degrees, clockwise on the
    screen, 0 on the right), with a point at each quarter turn: the arc reaches its bounds.
    """
    quarters = [90.0 * n for n in range(math.floor(start / 90) + 1, math.ceil(end / 90))]
    angles = [start]
    for low, high in pairwise([start, *quarters, end]):
        steps = max(1, math.ceil((high - low) / 90 * 2.5 * math.sqrt(max(rx, ry, 1))))
        angles += [low + (high - low) * step / steps for step in range(1, steps + 1)]
    turns = [math.radians(angle) for angle in angles]
    return [(cx + rx * math.cos(a), cy + ry * math.sin(a)) for a in turns]


def _rounded(left: float, top: float, right: float, bottom: float, radius: float) -> list[Point]:
    """A box with round corners (square ones if ``radius`` is 0), from the left of its top."""
    r = max(0.0, min(radius, (right - left) / 2, (bottom - top) / 2))
    if r == 0:
        return [(left, top), (right, top), (right, bottom), (left, bottom)]
    return [
        *_arc(right - r, top + r, r, r, -90, 0),
        *_arc(right - r, bottom - r, r, r, 0, 90),
        *_arc(left + r, bottom - r, r, r, 90, 180),
        *_arc(left + r, top + r, r, r, 180, 270),
    ]


def _rectangle(width: float, height: float, radius: float) -> list[Point]:
    return _rounded(0, 0, width, height, radius)


def _ellipse(width: float, height: float, _radius: float) -> list[Point]:
    return _arc(width / 2, height / 2, width / 2, height / 2, 0, 360)[:-1]


def _triangle(width: float, height: float, _radius: float) -> list[Point]:
    return [(width / 2, 0), (width, height), (0, height)]


def _diamond(width: float, height: float, _radius: float) -> list[Point]:
    return [(width / 2, 0), (width, height / 2), (width / 2, height), (0, height / 2)]


def _regular(sides: int, ratio: float | None = None) -> list[Point]:
    """A regular polygon, or a star if ``ratio`` is the radius of its hollows, point up."""
    count = sides if ratio is None else 2 * sides
    points = []
    for index in range(count):
        angle = math.radians(-90 + 360 * index / count)
        length = 1.0 if ratio is None or index % 2 == 0 else ratio
        points.append((length * math.cos(angle), length * math.sin(angle)))
    return points


def _pentagon(width: float, height: float, _radius: float) -> list[Point]:
    return _fitted(_regular(5), width, height)


def _hexagon(width: float, height: float, _radius: float) -> list[Point]:
    quarter = width / 4
    return [
        (quarter, 0),
        (width - quarter, 0),
        (width, height / 2),
        (width - quarter, height),
        (quarter, height),
        (0, height / 2),
    ]


def _octagon(width: float, height: float, _radius: float) -> list[Point]:
    x, y = width / (2 + math.sqrt(2)), height / (2 + math.sqrt(2))
    return [
        (x, 0),
        (width - x, 0),
        (width, y),
        (width, height - y),
        (width - x, height),
        (x, height),
        (0, height - y),
        (0, y),
    ]


def _star(width: float, height: float, _radius: float) -> list[Point]:
    return _fitted(_regular(5, 0.4), width, height)


def _heart(width: float, height: float, _radius: float) -> list[Point]:
    """A square standing on its point, with a half circle on each of its two upper sides."""
    lobe = math.sqrt(2) / 2  # their radius, the square going from (-1, -1) to (1, -1)
    across, down = width / (1 + 2 * lobe), height / (1.5 + lobe)

    def at(x: float, y: float) -> Point:  # from the point at the bottom, y downwards
        return width / 2 + x * across, height + y * down

    return [
        at(0, 0),
        at(-1, -1),
        *_arc(*at(-0.5, -1.5), lobe * across, lobe * down, 135, 315),
        *_arc(*at(0.5, -1.5), lobe * across, lobe * down, 225, 405),
        at(1, -1),
    ]


def _arrow(width: float, height: float, _radius: float) -> list[Point]:
    head = min(width / 2, height * 0.6)
    top, bottom = height * 0.28, height * 0.72
    return [
        (0, top),
        (width - head, top),
        (width - head, 0),
        (width, height / 2),
        (width - head, height),
        (width - head, bottom),
        (0, bottom),
    ]


def _chevron(width: float, height: float, _radius: float) -> list[Point]:
    depth = min(width / 2, height / 2)
    return [
        (0, 0),
        (width - depth, 0),
        (width, height / 2),
        (width - depth, height),
        (0, height),
        (depth, height / 2),
    ]


def _parallelogram(width: float, height: float, _radius: float) -> list[Point]:
    skew = min(width * 0.3, height * 0.4)
    return [(skew, 0), (width, 0), (width - skew, height), (0, height)]


def _cross(width: float, height: float, _radius: float) -> list[Point]:
    arm = min(width, height) / 3
    left, right = (width - arm) / 2, (width + arm) / 2
    top, bottom = (height - arm) / 2, (height + arm) / 2
    return [
        (left, 0),
        (right, 0),
        (right, top),
        (width, top),
        (width, bottom),
        (right, bottom),
        (right, height),
        (left, height),
        (left, bottom),
        (0, bottom),
        (0, top),
        (left, top),
    ]


def _banner(width: float, height: float, _radius: float) -> list[Point]:
    notch = min(width * 0.15, height * 0.4)
    return [
        (0, 0),
        (width, 0),
        (width - notch, height / 2),
        (width, height),
        (0, height),
        (notch, height / 2),
    ]


def _speech_bubble(width: float, height: float, radius: float) -> list[Point]:
    body = height * _BUBBLE_BODY
    r = max(0.0, min(radius, width * 0.3, body / 2))
    base = max(width * 0.22, r)
    tail = [(base + width * 0.16, body), (base - width * 0.06, height), (base, body)]
    # The tail goes into the bottom edge, which runs leftwards: after the bottom right corner
    # and before the bottom left one. The corners are made here, as :func:`_rounded` makes them,
    # rather than looked for in its outline: the arc of the bottom left one ends at ``body - r +
    # r``, which is not ``body`` to the last bit for every size.
    if r == 0:
        return [(0, 0), (width, 0), (width, body), *tail, (0, body)]
    return [
        *_arc(width - r, r, r, r, -90, 0),
        *_arc(width - r, body - r, r, r, 0, 90),
        *tail,
        *_arc(r, body - r, r, r, 90, 180),
        *_arc(r, r, r, r, 180, 270),
    ]


_MAKERS: dict[ShapeKind, Callable[[float, float, float], list[Point]]] = {
    ShapeKind.RECTANGLE: _rectangle,
    ShapeKind.ELLIPSE: _ellipse,
    ShapeKind.TRIANGLE: _triangle,
    ShapeKind.DIAMOND: _diamond,
    ShapeKind.PENTAGON: _pentagon,
    ShapeKind.HEXAGON: _hexagon,
    ShapeKind.OCTAGON: _octagon,
    ShapeKind.STAR: _star,
    ShapeKind.HEART: _heart,
    ShapeKind.ARROW: _arrow,
    ShapeKind.CHEVRON: _chevron,
    ShapeKind.PARALLELOGRAM: _parallelogram,
    ShapeKind.CROSS: _cross,
    ShapeKind.BANNER: _banner,
    ShapeKind.SPEECH_BUBBLE: _speech_bubble,
}
