"""A drag never takes out of the frame of the menu an element that is in it at the press
(``menu_editor/drag.py``: :class:`DragSession`, and the real mouse on a shown view).

A shape may go beyond the menu, so the box of a selection may be larger than the menu: a shape
turned a quarter turn may fill a box taller than the menu, another may stand partly outside it.
That box cannot be kept inside the frame, which puts it against its top or its left edge, and
the offset that all the members share used to take another member wholly out of the menu: the
check of the project then refused a project that it had accepted at the press. The offset is now
bounded, so that each member that is in the frame at the press (``ElementBase.in_frame``) is
still in it where the release puts it, and never back past the press; nothing else changes.
"""

from __future__ import annotations

import math
import random

import pytest
from PySide6.QtCore import QPointF, QRectF

from bdstyler.core.snapping import Line, LineSource, frame_lines
from bdstyler.gui import operations as ops
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.menu_editor.drag import DragSession, Snapper
from bdstyler.gui.menu_editor.geometry import HandleAnchor
from bdstyler.gui.menu_editor.geometry import placed_box as box_in_the_scene
from bdstyler.gui.menu_editor.scene import MenuScene
from bdstyler.gui.menu_editor.view import MenuView
from bdstyler.models import (
    Button,
    ImageElement,
    MenuElement,
    MenuResolution,
    Project,
    Rect,
    ShapeElement,
    ShapeKind,
    TextElement,
    shapes,
    validate_project,
)

from .conftest import Mouse
from .editor_support import rect_of

MENU = Rect(0, 0, 1920, 1080)
FRAME = QRectF(0, 0, 1920, 1080)
FRAME_LINE = LineSource.FRAME
#: The zoom of each test: a whole pixel of the screen for one of the menu, and a pixel of the
#: screen for a pixel and a quarter of the menu.
ZOOMS = pytest.mark.parametrize("zoom", [1.0, 0.8], ids=["100%", "80%"])
SNAPPING = pytest.mark.parametrize("snap", [True, False], ids=["snapping-on", "snapping-off"])


def out_of_the_frame(doc: ProjectDocument) -> list[str | None]:
    """The elements that the check of the project finds outside the frame of their menu."""
    issues = validate_project(doc.project)
    return [issue.element_id for issue in issues if issue.code == "element.outside"]


def rects(doc: ProjectDocument) -> dict[str, Rect]:
    return {element.id: element.rect for element in doc.project.menus[0].elements}


def shown(editor_view: MenuView, zoom: float, snap: bool, place: tuple[float, float]) -> MenuScene:
    """The menu at ``zoom``, snapping on or off, ``place`` (menu pixels) in the middle of the
    view."""
    editor_view.set_zoom(zoom)
    editor_view.centerOn(QPointF(*place))
    scene = editor_view.menu_scene
    scene.set_snap(snap)
    return scene


def screen(menu_pixels: float, zoom: float) -> int:
    """How far the mouse moves on the screen to move by ``menu_pixels`` of the menu."""
    return round(menu_pixels * zoom)


# --------------------------------------------------------------------------- #
# The arithmetic of the bound, without a scene
# --------------------------------------------------------------------------- #
def placed_box(element: MenuElement, half: tuple[float, float] = (0.0, 0.0)) -> QRectF:
    """The box by which ``element`` is placed, moved by ``half`` (where a lost release leaves
    it, half a pixel off)."""
    box = element.extent
    return QRectF(box.x + half[0], box.y + half[1], box.width, box.height)


def released_in_frame(element: MenuElement, start: QRectF, offset: QPointF) -> bool:
    """Whether the check of the project accepts ``element``, placed by ``start``, where a release
    after a move by ``offset`` puts it: its corner on the nearest whole pixel, halves going up."""
    x, y = math.floor(start.x() + offset.x() + 0.5), math.floor(start.y() + offset.y() + 0.5)
    placed = Rect(x, y, round(start.width()), round(start.height()))
    return element.in_frame(element.rect_of(placed), MENU)


def all_in_frame(
    members: dict[str, MenuElement], starts: dict[str, QRectF], offset: QPointF
) -> bool:
    """Whether the check of the project accepts all ``members`` after a move by ``offset``."""
    return all(
        released_in_frame(element, starts[name], offset) for name, element in members.items()
    )


@pytest.mark.parametrize(("top", "down"), [(900, 130), (1100, 431)], ids=["inside", "outside"])
def test_a_member_outside_the_frame_at_the_press_puts_no_bound(top: int, down: int) -> None:
    """The band fills a box from 431 pixels above the menu: the box of the drag is taller than
    the menu, and the frame puts it 431 pixels lower. A text in the menu stops it when its
    bottom reaches the bottom of the menu; a text already below the menu does not."""
    band = ShapeElement(id="band", rect=Rect(41, 169, 1483, 283), rotation=90)
    text = TextElement(id="text", rect=Rect(100, top, 200, 50))
    starts = {"band": placed_box(band), "text": placed_box(text)}
    snapper = Snapper((), 0.0, None, FRAME, enabled=False)
    drag = DragSession(starts, QPointF(), snapper, {"band": band, "text": text})
    drag.moved(QPointF(0, 0))
    assert drag.delta == QPointF(0, down)


def test_of_two_ways_round_a_corner_the_nearer_is_taken() -> None:
    """``big`` is larger than the menu both ways: the frame puts the box of the drag 450 pixels
    right and 900 down, where ``flat`` has no part in the menu. ``flat`` is in the frame at the
    offsets of a cross: its own box keeps it there as far as 419 right and 479 down, the box that
    it fills at a quarter turn as far as 269 right and 629 down. Bounded along x first, the drag
    would go 419 right and 479 down; along y first, 269 right and 629 down, which is nearer.
    """
    big = ShapeElement(id="big", rect=Rect(-450, -900, 2400, 2000))
    flat = ShapeElement(id="flat", rect=Rect(1500, 600, 400, 100))
    assert shapes.extent(flat.rect, 90) == Rect(1650, 450, 100, 400)
    members: dict[str, MenuElement] = {"big": big, "flat": flat}
    starts = {name: placed_box(element) for name, element in members.items()}
    snapper = Snapper((), 0.0, None, FRAME, enabled=False)
    plain = DragSession(starts, QPointF(), snapper)
    plain.moved(QPointF(0, 0))
    assert plain.delta == QPointF(450, 900)
    drag = DragSession(starts, QPointF(), snapper, members)
    drag.moved(QPointF(0, 0))
    assert drag.delta == QPointF(269, 629)


@pytest.mark.parametrize(
    ("big", "flat", "turn", "plain", "bound"),
    [
        (Rect(-518, -630, 2902, 2126), Rect(1804, 640, 341, 202), 90, (518, 630), (115, 439)),
        (Rect(-587, -466, 2827, 1934), Rect(1349, 738, 276, 60), 0, (587, 466), (570, 341)),
    ],
    ids=["x-first-is-nearer", "a-tie-goes-to-x"],
)
def test_x_first_is_taken_when_it_is_the_nearer_way_round_or_as_near(
    big: Rect, flat: Rect, turn: int, plain: tuple[int, int], bound: tuple[int, int]
) -> None:
    """The twin of the test above, where the way round along x first is the one taken. ``big`` is
    larger than the menu both ways: the frame moves the box of the drag by ``plain``, right and
    down, where ``flat`` is no longer in the menu. In the first case, bounded along x first the
    drag goes to (115, 439), 446 pixels from there, and along y first to (46, 509), 487 pixels
    from there. In the second, both ways are as near, 126 pixels: (570, 341) along x first and
    (462, 449) along y first; the tie goes to x.
    """
    members: dict[str, MenuElement] = {
        "big": ShapeElement(id="big", rect=big),
        "flat": ShapeElement(id="flat", rect=flat, rotation=turn),
    }
    starts = {name: placed_box(element) for name, element in members.items()}
    snapper = Snapper((), 0.0, None, FRAME, enabled=False)
    alone = DragSession(starts, QPointF(), snapper)
    alone.moved(QPointF(0, 0))
    assert alone.delta == QPointF(*plain)
    assert not all_in_frame(members, starts, alone.delta)
    drag = DragSession(starts, QPointF(), snapper, members)
    drag.moved(QPointF(0, 0))
    assert drag.delta == QPointF(*bound)
    assert all_in_frame(members, starts, drag.delta)


def test_the_nearer_way_round_is_told_by_the_straight_line_to_the_plain_offset() -> None:
    """The way round that is taken is the one nearest to the plain offset in a straight line, not
    the one whose larger difference along an axis is the smaller. ``big`` is larger than the menu
    both ways: the frame moves the box of the drag by (865, 445), right and down, where ``flat``
    is no longer in the menu. Bounded along x first, the drag goes to (595, 128), 416.40 pixels
    from there, but 317 along its larger difference; along y first, to (545, 179), 416.12 pixels
    from there, but 320 along its larger difference. The drag goes to (545, 179).
    """
    members: dict[str, MenuElement] = {
        "big": ShapeElement(id="big", rect=Rect(-865, -445, 2870, 1294)),
        "flat": ShapeElement(id="flat", rect=Rect(1324, 951, 165, 64)),
    }
    starts = {name: placed_box(element) for name, element in members.items()}
    snapper = Snapper((), 0.0, None, FRAME, enabled=False)
    plain = DragSession(starts, QPointF(), snapper)
    plain.moved(QPointF(0, 0))
    assert plain.delta == QPointF(865, 445)
    assert not all_in_frame(members, starts, plain.delta)
    assert all_in_frame(members, starts, QPointF(595, 128))  # the other way round is one too
    drag = DragSession(starts, QPointF(), snapper, members)
    drag.moved(QPointF(0, 0))
    assert drag.delta == QPointF(545, 179)
    assert all_in_frame(members, starts, drag.delta)


def test_the_bound_never_takes_the_selection_back_past_the_press() -> None:
    """``big`` is larger than the menu both ways: the frame puts the box of the drag 100 pixels
    right and 500 down. 500 pixels lower, ``bar`` has a part in the menu only by the box that it
    fills at a quarter turn, which stands beyond the right edge, and only 11 pixels or more to
    the left: the drag went there, 11 pixels left while the mouse and the snapping went right. It
    goes 100 pixels right, and 329 down, where ``bar`` keeps its last row of pixels in the menu.
    """
    big = ShapeElement(id="big", rect=Rect(-100, -500, 2400, 1700))
    bar = ShapeElement(id="bar", rect=Rect(1730, 750, 500, 100))
    assert shapes.extent(bar.rect, 90) == Rect(1930, 550, 100, 500)
    members: dict[str, MenuElement] = {"big": big, "bar": bar}
    starts = {name: placed_box(element) for name, element in members.items()}
    snapper = Snapper((), 0.0, None, FRAME, enabled=False)
    plain = DragSession(starts, QPointF(), snapper)
    plain.moved(QPointF(0, 0))
    assert plain.delta == QPointF(100, 500)
    assert all_in_frame(members, starts, QPointF(-11, 500))
    drag = DragSession(starts, QPointF(), snapper, members)
    drag.moved(QPointF(0, 0))
    assert drag.delta == QPointF(100, 329)
    assert not all_in_frame(members, starts, QPointF(100, 330))


def test_a_member_a_little_past_its_last_place_goes_nowhere() -> None:
    """A drag whose release was lost left ``text`` 0.4 pixel right of its model, which has it at
    its last place in the menu, its right edge on that of the menu: a release puts it back
    there. ``wide`` makes the box of the drag wider than the menu, which the frame puts against
    its left edge, 300 pixels right. The places that keep ``text`` in the frame end at 1720,
    0.4 pixel before the press, by the reckoning of the bound: no offset between the press and
    300 pixels right is left, and the drag stays at the press, where all are in the frame.
    """
    wide = ShapeElement(id="wide", rect=Rect(-300, 0, 2400, 100))
    text = TextElement(id="text", rect=Rect(1720, 500, 200, 50))
    members: dict[str, MenuElement] = {"wide": wide, "text": text}
    starts = {name: placed_box(element) for name, element in members.items()}
    starts["text"] = QRectF(1720.4, 500, 200, 50)
    assert all_in_frame(members, starts, QPointF(0, 0))
    snapper = Snapper((), 0.0, None, FRAME, enabled=False)
    plain = DragSession(starts, QPointF(), snapper)
    plain.moved(QPointF(0, 0))
    assert plain.delta == QPointF(300, 0)
    assert not all_in_frame(members, starts, plain.delta)
    drag = DragSession(starts, QPointF(), snapper, members)
    drag.moved(QPointF(0, 0))
    assert drag.delta == QPointF(0, 0)


def test_the_texts_judged_as_one_are_judged_where_the_release_puts_them() -> None:
    """A drag whose release was lost left ``wide`` a hair short of half a pixel off: the box of
    the drag, wider than the menu, is put against its left edge, that hair short of 100 pixels
    and a half right. Rounded on its own, that offset is 100 pixels, as far as ``text`` may go;
    but added to the corner of ``text`` first, it is rounded to the half, and a release there
    puts ``text`` 101 pixels right, across the right edge. The drag goes 100 pixels right.
    """
    hair = 0.5 - 3e-14
    wide = ShapeElement(id="wide", rect=Rect(-100, 200, 2400, 100))
    text = TextElement(id="text", rect=Rect(1000, 500, 820, 50))
    other = TextElement(id="other", rect=Rect(100, 600, 100, 50))
    members: dict[str, MenuElement] = {"wide": wide, "text": text, "other": other}
    starts = {name: placed_box(element) for name, element in members.items()}
    starts["wide"] = QRectF(-100 - hair, 200, 2400, 100)
    snapper = Snapper((), 0.0, None, FRAME, enabled=False)
    plain = DragSession(starts, QPointF(), snapper)
    plain.moved(QPointF(0, 0))
    assert plain.delta == QPointF(100 + hair, 0) and math.floor(100 + hair + 0.5) == 100
    assert not all_in_frame(members, starts, plain.delta)
    drag = DragSession(starts, QPointF(), snapper, members)
    drag.moved(QPointF(0, 0))
    assert drag.delta == QPointF(100, 0)
    drag.released()
    assert drag.position("text") == QPointF(1100, 500)


def test_the_texts_judged_as_one_are_judged_at_an_exact_half_too() -> None:
    """The twin of the test above, where the drag whose release was lost left ``wide`` exactly
    half a pixel off: the box of the drag is put against the left edge, 100 pixels and a half
    right. A release puts ``text`` 101 pixels right there, across the right edge, as halves go
    up: rounded to the even pixel, as ``round`` does, the offset would be 100, as far as
    ``text`` may go. The drag goes 100 pixels right.
    """
    wide = ShapeElement(id="wide", rect=Rect(-100, 200, 2400, 100))
    text = TextElement(id="text", rect=Rect(1000, 500, 820, 50))
    other = TextElement(id="other", rect=Rect(100, 600, 100, 50))
    members: dict[str, MenuElement] = {"wide": wide, "text": text, "other": other}
    starts = {name: placed_box(element) for name, element in members.items()}
    starts["wide"] = QRectF(-100.5, 200, 2400, 100)
    snapper = Snapper((), 0.0, None, FRAME, enabled=False)
    plain = DragSession(starts, QPointF(), snapper)
    plain.moved(QPointF(0, 0))
    assert plain.delta == QPointF(100.5, 0) and math.floor(100.5 + 0.5) == 101
    assert not all_in_frame(members, starts, plain.delta)
    drag = DragSession(starts, QPointF(), snapper, members)
    drag.moved(QPointF(0, 0))
    assert drag.delta == QPointF(100, 0)
    drag.released()
    assert drag.position("text") == QPointF(1100, 500)


def test_a_member_beyond_the_limits_of_the_coordinates_is_not_kept() -> None:
    """A project file by hand may hold a shape turned a quarter turn and placed far from the
    menu: the box by which the scene places ``far`` starts at 1,199,995, beyond the limits of the
    coordinates (1,000,000, where the extent of the model is cut), and ``DragSession`` could not
    make a rectangle of its place: it raised at the press. A member that far is not in the
    frame, so it is not kept: the press works, and the drag goes where it goes without ``far``
    in ``elements``. The box of the drag, 600,000 pixels tall, is put 299,895 pixels down by the
    frame; ``text`` stops it 530 pixels down and 20 right, against the edges of the menu.
    """
    members: dict[str, MenuElement] = {
        "wide": ShapeElement(id="wide", rect=Rect(-300, 0, 2400, 100)),
        "text": TextElement(id="text", rect=Rect(1700, 500, 200, 50)),
        "far": ShapeElement(id="far", rect=Rect(900_000, 100, 600_000, 10), rotation=90),
    }
    starts = {name: placed_box(element) for name, element in members.items()}
    starts["far"] = box_in_the_scene(QRectF(900_000, 100, 600_000, 10), 90)
    assert starts["far"].x() == 1_199_995
    snapper = Snapper((), 0.0, None, FRAME, enabled=False)
    near = {name: element for name, element in members.items() if name != "far"}
    plain = DragSession(starts, QPointF(), snapper)
    without = DragSession(starts, QPointF(), snapper, near)
    drag = DragSession(starts, QPointF(), snapper, members)
    for session in (plain, without, drag):
        session.moved(QPointF(0, 0))
    assert plain.delta == QPointF(300, 299_895)
    assert drag.delta == without.delta == QPointF(20, 530)
    drag.released()
    assert drag.position("text") == QPointF(1720, 1030)


def test_a_member_beyond_the_limits_of_the_coordinates_leaves_the_lines_of_the_others() -> None:
    """The twin of the test above, snapping on, where ``far`` is beyond the limits by its x alone
    (its box starts at 1,000,005, 10 pixels wide and 40 tall): the box of the drag is wider than
    the menu, and the frame puts it against the left edge, 300 pixels right, where ``text`` would
    leave the menu: the drag goes 20 pixels right, and the line of the frame that it met there is
    gone. Along y the box is free: its bottom edge, 5 pixels down with the mouse, goes to the
    guide at 558, 8 pixels down, and the drag keeps that line, as it does without ``far``.
    """
    members: dict[str, MenuElement] = {
        "wide": ShapeElement(id="wide", rect=Rect(-300, 0, 2400, 100)),
        "text": TextElement(id="text", rect=Rect(1700, 500, 200, 50)),
        "far": ShapeElement(id="far", rect=Rect(999_990, 100, 40, 10), rotation=90),
    }
    starts = {name: placed_box(element) for name, element in members.items()}
    starts["far"] = box_in_the_scene(QRectF(999_990, 100, 40, 10), 90)
    assert starts["far"] == QRectF(1_000_005, 85, 10, 40)
    guide = Line("y", 558.0, LineSource.GUIDE)
    snapper = Snapper((*frame_lines(1920, 1080), guide), 12.0, None, FRAME)
    near = {name: element for name, element in members.items() if name != "far"}
    plain = DragSession(starts, QPointF(), snapper)
    without = DragSession(starts, QPointF(), snapper, near)
    drag = DragSession(starts, QPointF(), snapper, members)
    for session in (plain, without, drag):
        session.moved(QPointF(300, 5))
    assert plain.delta == QPointF(300, 8)
    assert plain.hit_lines == (Line("x", 0.0, LineSource.FRAME), guide)
    assert drag.delta == without.delta == QPointF(20, 8)
    assert drag.hit_lines == without.hit_lines == (guide,)


def scattered_member(rng: random.Random, name: str) -> MenuElement:
    """An element of any kind, inside the menu, across its edges, larger than it once turned a
    quarter turn, or anywhere."""
    kind = rng.random()
    if kind < 0.4:
        width, height = rng.randint(1, 500), rng.randint(1, 300)
        rect = Rect(rng.randint(0, 1920 - width), rng.randint(0, 1080 - height), width, height)
    elif kind < 0.6:
        width, height = rng.randint(900, 2100), rng.randint(9, 300)
        rect = Rect(rng.randint(-400, 1800), rng.randint(-200, 1050), width, height)
    elif kind < 0.85:
        width, height = rng.randint(1, 700), rng.randint(1, 500)
        rect = Rect(rng.randint(-width, 1920), rng.randint(-height, 1080), width, height)
    else:
        width, height = rng.randint(1, 2600), rng.randint(1, 1600)
        rect = Rect(rng.randint(-1000, 2100), rng.randint(-700, 1300), width, height)
    sort = rng.random()
    if sort < 0.55:
        rotation = rng.choice([0, 90, 180, 270, 30, 89, 135])
        return ShapeElement(id=name, rect=rect, rotation=rotation)
    if sort < 0.75:
        return TextElement(id=name, rect=rect)
    if sort < 0.9:
        return Button(id=name, rect=rect)
    return ImageElement(id=name, rect=rect)


def test_the_offset_is_bounded_only_where_a_member_would_leave_the_frame() -> None:
    """Thousands of drags of two to five elements of :func:`scattered_member`, a few half a
    pixel off, the mouse anywhere, snapping on or off. Where every member that was in the frame
    at the press is still in it at the offset of the snapping alone (that of a drag that is not
    told the elements), that offset is kept with its lines. Elsewhere the offset found keeps them
    all in the frame, the lines of an axis along which it moved are gone, and the others stay;
    along each axis it lies between the press and the offset of the snapping, and along a single
    axis it goes as far toward the latter as it can.
    """
    rng = random.Random("bound")
    bounded = 0
    for _ in range(4000):
        members = {f"m{i}": scattered_member(rng, f"m{i}") for i in range(rng.randint(2, 5))}
        halves = [(0.0, 0.0)] * 6 + [(0.5, 0.0), (0.0, 0.5), (0.5, 0.5)]
        starts = {
            name: placed_box(element, rng.choice(halves)) for name, element in members.items()
        }
        whole = all(start.x().is_integer() and start.y().is_integer() for start in starts.values())
        lines = (
            *frame_lines(1920, 1080),
            Line("x", float(rng.randint(0, 1920)), LineSource.GUIDE),
            Line("y", float(rng.randint(0, 1080)), LineSource.GUIDE),
        )
        enabled = rng.random() < 0.6
        snapper = Snapper(lines, 12.0, rng.choice([None, 10.0]), FRAME, enabled=enabled)
        mouse = QPointF(rng.uniform(-2500, 2500), rng.uniform(-1500, 1500))
        plain = DragSession(starts, QPointF(), snapper)
        plain.moved(mouse)
        drag = DragSession(starts, QPointF(), snapper, members)
        drag.moved(mouse)
        kept = {  # those in the frame at the press
            name: element
            for name, element in members.items()
            if released_in_frame(element, starts[name], QPointF())
        }
        if all_in_frame(kept, starts, plain.delta):
            assert (drag.delta, drag.hit_lines) == (plain.delta, plain.hit_lines)
            continue
        bounded += 1
        assert all_in_frame(kept, starts, drag.delta)
        assert min(0, plain.delta.x()) <= drag.delta.x() <= max(0, plain.delta.x())
        assert min(0, plain.delta.y()) <= drag.delta.y() <= max(0, plain.delta.y())
        moved = {
            axis
            for axis, now, then in (
                ("x", drag.delta.x(), plain.delta.x()),
                ("y", drag.delta.y(), plain.delta.y()),
            )
            if now != then
        }
        assert moved
        assert drag.hit_lines == tuple(line for line in plain.hit_lines if line.axis not in moved)
        if whole and len(moved) == 1:
            step = QPointF(1, 0) if moved == {"x"} else QPointF(0, 1)
            toward = (
                1 if (plain.delta - drag.delta).x() + (plain.delta - drag.delta).y() > 0 else -1
            )
            assert not all_in_frame(kept, starts, drag.delta + step * toward)
    assert bounded > 200


# --------------------------------------------------------------------------- #
# A selection taller than the menu
# --------------------------------------------------------------------------- #
#: The first example found: ``band``, turned a quarter turn, fills (641, -431, 283, 1483), from
#: 431 pixels above the menu; ``post`` fills (1193, 751, 727, 329), against the right edge.
#: ``low`` and ``middle`` are upside down; ``note`` is locked.
STANDING = {
    "button": Rect(388, 393, 58, 211),
    "note": Rect(1005, 531, 422, 49),
    "block": Rect(815, 129, 183, 253),
    "low": Rect(1136, 923, 347, 125),
    "middle": Rect(855, 721, 311, 218),
    "band": Rect(41, 169, 1483, 283),
    "post": Rect(1392, 552, 329, 727),
}
MOVING = ("button", "block", "low", "middle", "band", "post")
#: How far down the selection goes: the box of the selection, 1511 pixels tall, is put against
#: the top of the menu, 431 pixels lower, but ``low`` (923 to 1048) keeps a row of pixels of the
#: box that it fills at a quarter turn (812 to 1159) in the menu only as far as 267 pixels lower.
DOWN = 267


@pytest.fixture
def standing(sample_project: Project) -> Project:
    menu = sample_project.menus[0]
    menu.default_button_id = None
    angles = {"block": 0, "low": 180, "middle": 180, "band": 90, "post": 90}
    elements: list[MenuElement] = [
        Button(id="button", rect=STANDING["button"], label="B"),
        TextElement(id="note", rect=STANDING["note"], text="Note", locked=True),
    ]
    elements += [
        ShapeElement(id=name, rect=STANDING[name], rotation=angle) for name, angle in angles.items()
    ]
    menu.elements = elements
    return sample_project


@ZOOMS
@SNAPPING
def test_a_selection_taller_than_the_menu_leaves_no_member_out_of_it(
    standing: Project,
    doc: ProjectDocument,
    editor_view: MenuView,
    mouse: Mouse,
    zoom: float,
    snap: bool,
) -> None:
    """All but the locked text, dragged from the button: the selection goes ``DOWN`` pixels
    lower, wherever the mouse goes along y, and the check of the project has nothing to say."""
    assert shapes.extent(STANDING["band"], 90) == Rect(641, -431, 283, 1483)
    assert out_of_the_frame(doc) == []
    scene = shown(editor_view, zoom, snap, (417, 498))
    scene.select_all()
    before, steps = rects(doc), doc.undo_stack.count()
    mouse.press((417, 498))  # on the button
    mouse.move(1, 1)
    for name in MOVING:
        item = scene.item_for(name)
        assert item is not None
        assert item.pos() == QPointF(before[name].x, before[name].y + DOWN), name
    # along x the box stays against the right edge of the menu, on its line; along y the bound
    # moved it, and it lies on no line there
    lit = (Line("x", 1920, FRAME_LINE),) if snap else ()
    assert scene.hit_lines == lit
    mouse.move(0, screen(429, zoom))  # its top a pixel above the menu, which the top edge attracts
    assert scene.hit_lines == lit  # but the box is not there
    mouse.release()
    assert out_of_the_frame(doc) == []
    assert rects(doc) == {
        name: rect.moved(0, DOWN) if name in MOVING else rect for name, rect in before.items()
    }
    assert doc.undo_stack.count() == steps + 1 and doc.undo_stack.undoText() == "Déplacer"
    doc.undo_stack.undo()
    assert rects(doc) == before


# --------------------------------------------------------------------------- #
# A group whose box is taller than the menu
# --------------------------------------------------------------------------- #
#: The second example found: the group of ``bar``, a button 9 pixels high on the bottom of the
#: menu, and of ``post``, turned three quarters of a turn, which fills (561, -241, 843, 1547).
#: The others are of no group, or of another one.
BAR, POST = Rect(1197, 1069, 476, 9), Rect(209, 111, 1547, 843)


@pytest.fixture
def grouped(sample_project: Project) -> Project:
    menu = sample_project.menus[0]
    menu.default_button_id = None
    menu.elements = [
        Button(id="bar", rect=BAR, label="B", group_id="g1"),
        TextElement(id="tall", rect=Rect(999, 316, 36, 636), text="T", group_id="g0"),
        TextElement(id="side", rect=Rect(84, 791, 184, 199), text="S"),
        ShapeElement(id="wide", rect=Rect(311, 595, 1223, 248), rotation=180, group_id="g0"),
        ShapeElement(id="post", rect=POST, rotation=270, group_id="g1"),
    ]
    return sample_project


@ZOOMS
@SNAPPING
def test_a_group_taller_than_the_menu_keeps_its_button_inside(
    grouped: Project,
    doc: ProjectDocument,
    editor_view: MenuView,
    mouse: Mouse,
    zoom: float,
    snap: bool,
) -> None:
    """The box of the group, 1547 pixels tall, would be put against the top of the menu, 241
    pixels lower, which took the button below the menu: it goes 2 pixels lower, the bottom of the
    button on the bottom of the menu. Along x the group follows the mouse, to the left edge.
    """
    assert out_of_the_frame(doc) == []
    scene = shown(editor_view, zoom, snap, (1435, 1073))
    before, steps = rects(doc), doc.undo_stack.count()
    mouse.press((1435, 1073.5))  # on the button: the group is taken
    mouse.move(screen(-560, zoom), 0)  # the box, from 561, to 1 pixel from the left edge
    across = -561 if snap else -560  # snapped, onto the left edge of the menu
    assert scene.hit_lines == ((Line("x", 0, FRAME_LINE),) if snap else ())
    mouse.release()
    assert out_of_the_frame(doc) == []
    assert rect_of(doc, "bar") == BAR.moved(across, 2) and rect_of(doc, "bar").bottom == 1080
    assert rect_of(doc, "post") == POST.moved(across, 2)
    assert {name: rect for name, rect in rects(doc).items() if name not in ("bar", "post")} == {
        name: rect for name, rect in before.items() if name not in ("bar", "post")
    }
    assert doc.undo_stack.count() == steps + 1 and doc.undo_stack.undoText() == "Déplacer"
    doc.undo_stack.undo()
    assert rects(doc) == before


# --------------------------------------------------------------------------- #
# A menu of 1280 x 720
# --------------------------------------------------------------------------- #
@pytest.fixture
def small(sample_project: Project) -> Project:
    """A menu of 1280 x 720: ``band``, turned a quarter turn, fills (550, -150, 100, 1000), from
    150 pixels above the menu; ``text`` stands 20 pixels above its bottom."""
    menu = sample_project.menus[0]
    menu.default_button_id = None
    menu.resolution = MenuResolution.HD_720
    menu.elements = [
        ShapeElement(id="band", rect=Rect(100, 300, 1000, 100), rotation=90),
        TextElement(id="text", rect=Rect(900, 600, 200, 100), text="T"),
    ]
    return sample_project


@ZOOMS
@SNAPPING
def test_a_menu_of_720_bounds_the_drag_by_its_own_frame(
    small: Project,
    doc: ProjectDocument,
    editor_view: MenuView,
    mouse: Mouse,
    zoom: float,
    snap: bool,
) -> None:
    """The box of both, 1000 pixels tall, is put against the top of the menu, 150 pixels lower,
    which would take the text below a menu of 720 pixels: it goes 20 pixels lower, its bottom on
    the bottom of the menu."""
    assert shapes.extent(Rect(100, 300, 1000, 100), 90) == Rect(550, -150, 100, 1000)
    assert out_of_the_frame(doc) == []
    scene = shown(editor_view, zoom, snap, (1000, 650))
    scene.select_all()
    mouse.press((1000, 650))  # on the text
    mouse.move(0, 1)
    mouse.release()
    assert out_of_the_frame(doc) == []
    assert rect_of(doc, "text").y == 620 and rect_of(doc, "text").bottom == 720
    assert rect_of(doc, "band").y == 320


# --------------------------------------------------------------------------- #
# Drags of all kinds, with the real mouse
# --------------------------------------------------------------------------- #
def scattered(rng: random.Random) -> list[MenuElement]:
    """A band turned a quarter turn whose box is taller than the menu, or one wider than the
    menu, and two to five texts, buttons, images and shapes, inside the menu or across its
    edges: the box of a selection that holds the band is larger than the menu.
    """
    elements: list[MenuElement] = []
    if rng.random() < 0.7:
        width, height = rng.randint(40, 300), rng.randint(1100, 1700)
        top = rng.randint(-(height - 1080) - 200, 0)
        filled = Rect(rng.randint(0, 1920 - width), top, width, height)
        rotation = rng.choice([90, 270])
        elements.append(
            ShapeElement(id="band", rect=shapes.unturned(filled, rotation), rotation=rotation)
        )
    else:
        width, height = rng.randint(1950, 2400), rng.randint(40, 200)
        box = Rect(
            rng.randint(-(width - 1920) - 200, 0), rng.randint(0, 1080 - height), width, height
        )
        elements.append(ShapeElement(id="band", rect=box, rotation=rng.choice([0, 15, 180])))
    for index in range(rng.randint(2, 5)):
        width, height = rng.randint(20, 400), rng.randint(9, 300)
        x = rng.choice([rng.randint(0, 1920 - width), 1920 - width - rng.randint(0, 40)])
        y = rng.choice([rng.randint(0, 1080 - height), 1080 - height - rng.randint(0, 40)])
        kind, name = rng.random(), f"e{index}"
        if kind < 0.25:
            elements.append(TextElement(id=name, rect=Rect(x, y, width, height), text="T"))
        elif kind < 0.45:
            elements.append(Button(id=name, rect=Rect(x, y, width, height), label="B"))
        elif kind < 0.55:
            elements.append(ImageElement(id=name, rect=Rect(x, y, width, height)))
        else:  # a shape, maybe across an edge
            x += rng.choice([0, 0, -width // 2, width // 2])
            y += rng.choice([0, 0, -height // 2, height // 2])
            shape = rng.choice(list(ShapeKind))
            rotation = rng.choice([0, 90, 180, 270, 30, 135])
            elements.append(
                ShapeElement(
                    id=name, rect=Rect(x, y, width, height), shape=shape, rotation=rotation
                )
            )
    return elements


def press_point(view: MenuView, rng: random.Random, element_id: str) -> QPointF | None:
    """A point of the menu where a press takes the element (not another one above it, nor a
    handle), put in the middle of the view; ``None`` if none is found."""
    item = view.menu_scene.item_for(element_id)
    assert item is not None
    area = item.mapToScene(item.shape()).boundingRect().intersected(FRAME)
    for _ in range(20):
        point = QPointF(
            area.left() + rng.random() * area.width(), area.top() + rng.random() * area.height()
        )
        view.centerOn(point)
        if view.itemAt(view.mapFromScene(point)) is item:
            return point
    return None


@pytest.mark.parametrize(
    ("zoom", "snap"),
    [(1.0, True), (1.0, False), (0.8, True), (0.8, False)],
    ids=["100%-snapping-on", "100%-snapping-off", "80%-snapping-on", "80%-snapping-off"],
)
def test_drags_of_all_kinds_take_no_member_out_of_the_frame(
    sample_project: Project,
    doc: ProjectDocument,
    editor_view: MenuView,
    mouse: Mouse,
    zoom: float,
    snap: bool,
) -> None:
    """Forty menus of :func:`scattered`, four drags on each from where the last one left it:
    the whole menu or some of it selected, pressed anywhere, the mouse moved near or far, once or
    more. After each, every element that the check of the project accepted at the press is still
    accepted, the members moved by one offset, at their sizes, in one undo step.
    """
    rng = random.Random(f"keep-in-the-frame-{zoom}-{snap}")
    menu = doc.project.menus[0]
    menu.default_button_id = None
    scene = shown(editor_view, zoom, snap, (960, 540))
    drags = 0
    for _ in range(40):
        ops.delete_elements(doc, menu.id, [element.id for element in menu.elements])
        for element in scattered(rng):
            ops.add_element(doc, menu.id, element)
        for _ in range(4):
            ids = [element.id for element in menu.elements]
            chosen = ids if rng.random() < 0.6 else rng.sample(ids, rng.randint(1, len(ids)))
            scene.select_ids(chosen, whole_groups=False)
            target = rng.choice(chosen)
            point = press_point(editor_view, rng, target)
            if point is None:
                continue
            accepted = {element.id for element in menu.elements} - set(out_of_the_frame(doc))
            before, steps = rects(doc), doc.undo_stack.count()
            mouse.press((point.x(), point.y()))
            for _ in range(rng.randint(1, 3)):
                reach = rng.choice([4, 60, 600, 2500])
                mouse.move(rng.randint(-reach, reach), rng.randint(-reach, reach))
            mouse.release()
            drags += 1
            after = rects(doc)
            assert accepted.isdisjoint(out_of_the_frame(doc)), (before, after)
            moved = {name for name in after if after[name] != before[name]}
            offsets = {(after[n].x - before[n].x, after[n].y - before[n].y) for n in moved}
            assert len(offsets) <= 1, (before, after)
            assert all(
                (after[n].width, after[n].height) == (before[n].width, before[n].height)
                for n in moved
            )
            assert doc.undo_stack.count() == steps + (1 if moved else 0)
    assert drags >= 120


# --------------------------------------------------------------------------- #
# A project file with a member beyond the limits of the coordinates
# --------------------------------------------------------------------------- #
@pytest.fixture
def beyond(sample_project: Project) -> Project:
    """A text in the menu, and ``far``, a shape turned a quarter turn that a project file made by
    hand places 900,000 pixels right of the menu, where the box that it fills starts beyond the
    limits of the coordinates (1,199,995)."""
    menu = sample_project.menus[0]
    menu.default_button_id = None
    menu.elements = [
        TextElement(id="text", rect=Rect(200, 200, 300, 80), text="T"),
        ShapeElement(id="far", rect=Rect(900_000, 100, 600_000, 10), rotation=90),
    ]
    return sample_project


def test_a_click_on_a_menu_with_a_member_beyond_the_limits_changes_nothing(
    beyond: Project, doc: ProjectDocument, editor_view: MenuView, mouse: Mouse
) -> None:
    """Everything is selected, ``far`` too, and the press on the text starts a drag that holds
    both: it used to raise there, as the box of ``far`` could not be made a rectangle. Pressed and
    released where it stands, nothing moves, and the project is as it was."""
    scene = shown(editor_view, 1.0, True, (350, 240))
    scene.select_all()
    assert scene.selected_ids() == ["text", "far"]
    before, steps = rects(doc), doc.undo_stack.count()
    mouse.click((350, 240))
    assert rects(doc) == before
    assert doc.undo_stack.count() == steps


#: Where ``beyond`` has ``far``, and where its item is drawn when nothing moves it.
FAR = Rect(900_000, 100, 600_000, 10)
FAR_DRAWN = QRectF(900_000, 100, 600_000, 10)


def test_a_member_beyond_the_limits_has_no_rectangle_to_settle(
    beyond: Project, doc: ProjectDocument, editor_view: MenuView
) -> None:
    """The box that places ``far`` is beyond the limits of the coordinates: its item has none to
    write, and the text has its own. Committed with the text, both moved by hand to a preview,
    only the text is written, as one step, and ``far`` is drawn where the model has it again.
    """
    scene = shown(editor_view, 1.0, True, (350, 240))
    text, far = scene.item_for("text"), scene.item_for("far")
    assert text is not None and far is not None
    assert text.settled_rect() == Rect(200, 200, 300, 80)
    assert far.settled_rect() is None
    steps = doc.undo_stack.count()
    text.apply_scene_rect(QRectF(260, 250, 300, 80))
    far.apply_scene_rect(QRectF(899_000, 50, 600_000, 10))
    scene.commit_geometries([text, far])
    assert rects(doc) == {"text": Rect(260, 250, 300, 80), "far": FAR}
    assert doc.undo_stack.count() == steps + 1
    assert far.scene_rect() == FAR_DRAWN


@SNAPPING
def test_a_drag_that_holds_a_member_beyond_the_limits_writes_the_others_as_one_step(
    beyond: Project, doc: ProjectDocument, editor_view: MenuView, mouse: Mouse, snap: bool
) -> None:
    """Everything is selected, ``far`` too, and the press on a text takes it along. At the
    release ``far`` has no rectangle to write: it keeps the one that the model has, and is drawn
    there; the two texts move by the same offset, in one undo step that puts both back.
    """
    menu = beyond.menus[0]
    ops.add_element(doc, menu.id, TextElement(id="other", rect=Rect(600, 400, 200, 60), text="U"))
    scene = shown(editor_view, 1.0, snap, (350, 240))
    scene.select_all()
    assert sorted(scene.selected_ids()) == ["far", "other", "text"]
    before, steps = rects(doc), doc.undo_stack.count()
    mouse.press((350, 240))
    mouse.move(30, 40)
    mouse.move(5, 5)
    mouse.release()
    after = rects(doc)
    assert after["far"] == FAR
    offsets = {(after[n].x - before[n].x, after[n].y - before[n].y) for n in ("text", "other")}
    assert len(offsets) == 1 and offsets != {(0, 0)}
    assert all(
        (after[n].width, after[n].height) == (before[n].width, before[n].height)
        for n in ("text", "other")
    )
    assert {"text", "other"}.isdisjoint(out_of_the_frame(doc))
    assert doc.undo_stack.count() == steps + 1
    far = scene.item_for("far")
    assert far is not None and far.scene_rect() == FAR_DRAWN
    doc.undo_stack.undo()
    assert rects(doc) == before


@pytest.mark.parametrize("pulled", [(0, 0), (-30, -40), (30, 40)], ids=["click", "up-left", "down"])
@pytest.mark.parametrize("anchor", list(HandleAnchor), ids=lambda anchor: anchor.name)
def test_a_handle_of_a_member_beyond_the_limits_leaves_it_as_the_model_has_it(
    beyond: Project,
    doc: ProjectDocument,
    editor_view: MenuView,
    mouse: Mouse,
    anchor: HandleAnchor,
    pulled: tuple[int, int],
) -> None:
    """``far`` alone is selected, and a handle of it is pressed, pulled or not, and released: the
    box that its preview fills is beyond the limits of the coordinates, which the model cannot
    hold. Nothing is written, there is no undo step, and the item is drawn where the model has
    it, not where the handle left it.
    """
    scene = shown(editor_view, 1.0, True, (350, 240))
    scene.select_ids(["far"], whole_groups=False)
    far = scene.item_for("far")
    assert far is not None
    handle = next(h for h in far.handles() if h.anchor is anchor)
    centre = handle.mapToScene(handle.rect().center())
    before, steps = rects(doc), doc.undo_stack.count()
    mouse.press((centre.x(), centre.y()))
    if pulled != (0, 0):
        mouse.move(*pulled)
        mouse.move(pulled[0] // 6, pulled[1] // 6)
        assert far.scene_rect() != FAR_DRAWN  # it did follow the handle
    mouse.release()
    assert rects(doc) == before
    assert doc.undo_stack.count() == steps
    assert far.scene_rect() == FAR_DRAWN


def hand_made_group(project: Project, far_group: str | None) -> Project:
    """A group of ``text`` and two hidden members that follow it: ``near``, which has room to go
    left, and ``edge``, which a project file made by hand puts 10 pixels from the left limit of
    the coordinates, where a shift to the left takes it beyond. ``far`` is as in ``beyond``, in
    the group ``far_group``."""
    menu = project.menus[0]
    menu.default_button_id = None
    menu.elements = [
        TextElement(id="text", rect=Rect(200, 200, 300, 80), text="T", group_id="g"),
        TextElement(id="near", rect=Rect(700, 100, 100, 40), text="N", group_id="g", visible=False),
        TextElement(
            id="edge", rect=Rect(-999_990, 600, 100, 40), text="E", group_id="g", visible=False
        ),
        ShapeElement(id="far", rect=FAR, rotation=90, group_id=far_group),
    ]
    return project


@pytest.fixture
def followed(sample_project: Project) -> Project:
    return hand_made_group(sample_project, None)


@pytest.fixture
def followed_with_far(sample_project: Project) -> Project:
    return hand_made_group(sample_project, "g")


@pytest.mark.parametrize("far_selected", [False, True], ids=["far-left-alone", "far-selected"])
@SNAPPING
def test_a_hidden_member_that_the_shift_takes_beyond_the_limits_stays_where_it_is(
    followed: Project,
    doc: ProjectDocument,
    editor_view: MenuView,
    mouse: Mouse,
    snap: bool,
    far_selected: bool,
) -> None:
    """The drag of ``text`` moves its group whole: ``near`` follows it by the same shift, and
    ``edge`` stays where it is, as the shift gives it no rectangle (it used to raise at the
    release). With ``far`` selected too, which keeps its rectangle, the shift is that of the box
    of both; the text is written in one undo step, which puts all back.
    """
    scene = shown(editor_view, 1.0, snap, (350, 240))
    if far_selected:
        scene.select_all()
        assert sorted(scene.selected_ids()) == ["far", "text"]
    else:
        scene.select_ids(["text"], whole_groups=True)
    before, steps = rects(doc), doc.undo_stack.count()
    mouse.press((350, 240))
    mouse.move(-20, 0)
    mouse.move(-10, 0)
    mouse.release()
    after = rects(doc)
    shift = (after["text"].x - before["text"].x, after["text"].y - before["text"].y)
    assert shift[0] < 0
    assert after["near"] == before["near"].moved(*shift)
    assert after["edge"] == before["edge"] and after["far"] == before["far"]
    assert {"text", "near"}.isdisjoint(out_of_the_frame(doc))
    assert doc.undo_stack.count() == steps + 1
    far = scene.item_for("far")
    assert far is not None and far.scene_rect() == FAR_DRAWN
    doc.undo_stack.undo()
    assert rects(doc) == before


@SNAPPING
def test_a_group_with_a_member_beyond_the_limits_is_not_moving_whole(
    followed_with_far: Project,
    doc: ProjectDocument,
    editor_view: MenuView,
    mouse: Mouse,
    snap: bool,
) -> None:
    """``far`` is in the group of ``text``, and has no rectangle to be written: it is left out of
    what the release writes, not counted as moved by its own rectangle. The group is then not
    moving whole, as when one member is picked out: ``text`` moves alone, and the hidden members
    of the group, ``near`` which could have followed, stay where they are."""
    scene = shown(editor_view, 1.0, snap, (350, 240))
    scene.select_ids(["text"], whole_groups=True)
    assert sorted(scene.selected_ids()) == ["far", "text"]
    before, steps = rects(doc), doc.undo_stack.count()
    mouse.press((350, 240))
    mouse.move(-20, 0)
    mouse.move(-10, 0)
    mouse.release()
    after = rects(doc)
    assert after["text"] != before["text"] and "text" not in out_of_the_frame(doc)
    assert {n: after[n] for n in ("near", "edge", "far")} == {
        n: before[n] for n in ("near", "edge", "far")
    }
    assert doc.undo_stack.count() == steps + 1
    far = scene.item_for("far")
    assert far is not None and far.scene_rect() == FAR_DRAWN
    doc.undo_stack.undo()
    assert rects(doc) == before
