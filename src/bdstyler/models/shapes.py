"""The outlines of the shapes, in pure Python: the editor (Qt) and the menu renderer of the
Android application (:mod:`bdstyler.raster`) draw the same ones.

Coordinates are in pixels, y downwards, in a box of the size of the element; the outlines go
clockwise on the screen. A stroke stays inside the shape, like that of rectangles and ellipses.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from functools import lru_cache
from itertools import pairwise

from .enums import ShapeKind

__all__ = ["ROUNDED", "Point", "drawing", "inset", "outline"]

Point = tuple[float, float]

#: The shapes whose corners take the radius of the element.
ROUNDED = (ShapeKind.RECTANGLE, ShapeKind.SPEECH_BUBBLE)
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
    body = height * 0.78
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
