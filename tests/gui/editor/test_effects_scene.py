"""Elements with effects and shapes that are turned, on the canvas of the editor: what is
repainted, what a click takes, where the frame and the handles are, how they move and are resized
(``menu_editor/items.py``, ``scene.py`` and ``geometry.py``).

The menu of these tests holds four elements, far from one another:

* ``title``, a text, is (200, 100, 600, 120);
* ``arrow``, an arrow, is (500, 400, 300, 100): turned a quarter turn, it fills
  (600, 300, 100, 300), the box by which it is then placed;
* ``block``, a rectangle, is (1000, 600, 300, 100): its centre is (1150, 650);
* ``ref`` is (763, 803, 100, 50): its lines, at x = 763, 813 and 863 and y = 803, 828 and 853,
  are on no grid.

The view is that of ``editor_view``: a pixel of the screen is two of the menu, and a line attracts
within 12 pixels of the menu.
"""

from __future__ import annotations

import math
import random
from collections.abc import Callable, Iterator, Sequence
from functools import partial

import pytest
from PySide6.QtCore import QPointF, QRect, QRectF, QSizeF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath

from bdstyler.core import effects
from bdstyler.core.snapping import Line, LineSource
from bdstyler.gui.commands import SetFieldCommand
from bdstyler.gui.design.tokens import current
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.menu_editor.geometry import (
    HandleAnchor,
    handle_cursor,
    handle_position,
    placed_box,
    resized_rect,
    resized_turned,
    unturned_box,
)
from bdstyler.gui.menu_editor.items import ElementItem
from bdstyler.gui.menu_editor.scene import MenuScene
from bdstyler.gui.menu_editor.view import MenuView
from bdstyler.gui.qt_utils import to_rect
from bdstyler.models import (
    Background,
    MenuElement,
    Project,
    Rect,
    ShapeElement,
    ShapeKind,
    TextElement,
    shapes,
    validate_project,
)

from .conftest import ZOOM, Mouse
from .snap_support import render

TITLE, ARROW, BLOCK, REF = "title", "arrow", "block", "ref"
#: The boxes of the arrow and of the block, and the one that the arrow fills turned a quarter turn.
ARROW_BOX = Rect(500, 400, 300, 100)
ARROW_TURNED = Rect(600, 300, 100, 300)
BLOCK_BOX = Rect(1000, 600, 300, 100)
ELEMENT = LineSource.ELEMENT
FRAME = QRectF(0, 0, 1920, 1080)
MENU = Rect(0, 0, 1920, 1080)
#: The angle of a triangle whose sides are 3, 4 and 5: its cosine is 0.8 and its sine 0.6.
THREE_FOUR_FIVE = math.degrees(math.atan2(3, 4))
HOR, VER = Qt.CursorShape.SizeHorCursor, Qt.CursorShape.SizeVerCursor
FDIAG, BDIAG = Qt.CursorShape.SizeFDiagCursor, Qt.CursorShape.SizeBDiagCursor


@pytest.fixture
def effects_project(sample_project: Project) -> Project:
    """The sample project whose main menu holds the four elements of these tests."""
    menu = sample_project.menus[0]
    menu.default_button_id = None
    menu.background = Background(color="#102030")
    menu.elements = [
        TextElement(id=TITLE, rect=Rect(200, 100, 600, 120), text="Titre"),
        ShapeElement(id=ARROW, shape=ShapeKind.ARROW, rect=ARROW_BOX),
        ShapeElement(id=BLOCK, rect=BLOCK_BOX, fill="#00AA00FF"),
        ShapeElement(id=REF, rect=Rect(763, 803, 100, 50)),
    ]
    return sample_project


@pytest.fixture
def scene(effects_project: Project, editor_view: MenuView) -> MenuScene:
    return editor_view.menu_scene


def put(doc: ProjectDocument, element_id: str, **fields: object) -> None:
    """Gives fields of an element of the main menu their values, in one undo step."""
    menu_id = doc.project.menus[0].id
    with doc.macro("Modifier"):
        for name, value in fields.items():
            doc.undo_stack.push(
                SetFieldCommand.for_element(doc, menu_id, element_id, name, value, "Modifier")
            )


def element_of(doc: ProjectDocument, element_id: str) -> MenuElement:
    return doc.require_element(doc.project.menus[0].id, element_id)


def shape_of(doc: ProjectDocument, element_id: str) -> ShapeElement:
    element = element_of(doc, element_id)
    assert isinstance(element, ShapeElement)
    return element


def item_of(scene: MenuScene, element_id: str) -> ElementItem:
    item = scene.item_for(element_id)
    assert item is not None, element_id
    return item


def out_of_the_frame(doc: ProjectDocument) -> list[str | None]:
    """The elements that the check of the project finds outside the frame of their menu."""
    issues = validate_project(doc.project)
    return [issue.element_id for issue in issues if issue.code == "element.outside"]


def drawn(item: ElementItem, element: MenuElement | None = None) -> QRectF:
    """What ``effects.reach`` tells that the element of ``item`` draws, from its corner."""
    element = element or item.element
    left, top, right, bottom = effects.reach(element)
    rect = element.rect
    return QRectF(-left, -top, left + rect.width + right, top + rect.height + bottom)


def plain_bounds(item: ElementItem) -> QRectF:
    """The bounding rectangle of an element that draws nothing beyond its box: the box and the
    margin of the frame of the selection."""
    rect = item.element.rect
    return QRectF(-4, -4, rect.width + 8, rect.height + 8)


def corners_of(element: ShapeElement) -> list[QPointF]:
    """Where the corners of the turned box of a shape are in the menu: those that were its top
    left, top right, bottom right and bottom left ones."""
    rect = element.rect
    turned = shapes.corners(rect.width, rect.height, element.rotation)
    return [QPointF(rect.x + x, rect.y + y) for x, y in turned]


def exact(rect: Rect) -> QRectF:
    """A rectangle of the model as one of the scene."""
    return QRectF(rect.x, rect.y, rect.width, rect.height)


def middle(first: QPointF, second: QPointF) -> QPointF:
    return (first + second) / 2


def apart(first: QPointF, second: QPointF) -> float:
    return math.hypot(first.x() - second.x(), first.y() - second.y())


def handle_places(scene: MenuScene, element_id: str) -> dict[HandleAnchor, QPointF]:
    """Where the handles of an element, selected alone, are in the menu."""
    scene.select_ids([element_id])
    handles = item_of(scene, element_id).handles()
    assert len(handles) == 8 and all(handle.isVisible() for handle in handles)
    return {handle.anchor: handle.mapToScene(handle.rect().center()) for handle in handles}


def grab(scene: MenuScene, mouse: Mouse, element_id: str, anchor: HandleAnchor) -> None:
    """Presses the mouse on a handle of an element, selected alone."""
    place = handle_places(scene, element_id)[anchor]
    mouse.press((place.x(), place.y()))


def box_places(box: Rect) -> dict[HandleAnchor, QPointF]:
    """Where the handles are around a box that is not turned."""
    return {
        anchor: QPointF(box.x + anchor.fx * box.width, box.y + anchor.fy * box.height)
        for anchor in HandleAnchor
    }


def frame_pixels(scene: MenuScene, around: QRect) -> QRect:
    """The box of the pixels of ``around`` where the scene draws the frame of a selection."""
    image = render(scene)
    frame = QColor(current().accent).rgb()
    found = [
        (x, y)
        for y in range(around.top(), around.bottom() + 1)
        for x in range(around.left(), around.right() + 1)
        if image.pixel(x, y) == frame
    ]
    assert found
    xs, ys = [x for x, _ in found], [y for _, y in found]
    return QRect(min(xs), min(ys), max(xs) - min(xs) + 1, max(ys) - min(ys) + 1)


# --------------------------------------------------------------------------- #
# What is repainted
# --------------------------------------------------------------------------- #
class TestBoundingRectangle:
    @pytest.mark.parametrize(
        ("element_id", "fields"),
        [
            (TITLE, {"shadow": True}),
            (TITLE, {"outline_width": 8}),
            (TITLE, {"shadow": True, "shadow_dx": -40, "shadow_dy": 25, "outline_width": 3}),
            (BLOCK, {"shadow": True, "shadow_blur": 30}),
            (ARROW, {"rotation": 30}),
            (ARROW, {"rotation": 90}),
            (ARROW, {"rotation": 270, "shadow": True}),
            (BLOCK, {"rotation": 45, "stroke_width": 12, "stroke_color": "#FFFFFFFF"}),
        ],
    )
    def test_it_holds_all_that_the_element_draws_and_follows_the_field(
        self, doc: ProjectDocument, scene: MenuScene, element_id: str, fields: dict[str, object]
    ) -> None:
        item = item_of(scene, element_id)
        assert item.boundingRect() == plain_bounds(item)
        put(doc, element_id, **fields)
        assert max(effects.reach(item.element)) > ElementItem.MARGIN  # the margin would not do
        assert item.boundingRect().contains(drawn(item))
        doc.undo_stack.undo()
        assert item.boundingRect() == plain_bounds(item)
        doc.undo_stack.redo()
        assert item.boundingRect().contains(drawn(item))

    def test_it_holds_the_frame_of_a_turned_shape_which_goes_further_than_the_shape(
        self, doc: ProjectDocument, scene: MenuScene
    ) -> None:
        put(doc, ARROW, rotation=30)
        item = item_of(scene, ARROW)
        corners = [item.mapFromScene(corner) for corner in corners_of(shape_of(doc, ARROW))]
        assert not all(drawn(item).contains(corner) for corner in corners)
        assert all(item.boundingRect().contains(corner) for corner in corners)

    def test_it_follows_the_size_shown_while_the_element_is_resized(
        self, doc: ProjectDocument, scene: MenuScene
    ) -> None:
        """A turned shape goes the further beyond its box the larger it is, and its shadow with
        it."""
        put(doc, BLOCK, rotation=30, shadow=True, shadow_dx=150, shadow_dy=150)
        item = item_of(scene, BLOCK)
        as_it_is = drawn(item)
        item.apply_scene_rect(QRectF(900, 500, 600, 400))
        shown = item.display_element()
        assert (shown.rect.width, shown.rect.height) == (600, 400)
        assert drawn(item, shown).bottom() - 400 > as_it_is.bottom() - 100 + ElementItem.MARGIN
        assert item.boundingRect().contains(drawn(item, shown))

    def test_it_is_the_one_that_qt_was_told_until_the_scene_hears_of_a_change(
        self, doc: ProjectDocument, scene: MenuScene
    ) -> None:
        """The document changes the model, then tells: in between, the item must still answer
        what Qt has on record for it."""
        item = item_of(scene, BLOCK)
        block = shape_of(doc, BLOCK)
        block.rotation, block.shadow = 30, True
        assert item.boundingRect() == plain_bounds(item)
        assert item.shape().boundingRect() == QRectF(0, 0, 300, 100)
        doc.elementChanged.emit(scene.menu_id, BLOCK)
        assert item.boundingRect().contains(drawn(item))

    def test_a_shadow_is_painted_where_the_box_of_its_element_is_not_shown(
        self, doc: ProjectDocument, scene: MenuScene
    ) -> None:
        """Qt paints the items whose bounding rectangle meets what is shown."""
        put(
            doc,
            BLOCK,
            shadow=True,
            shadow_color="#FF0000FF",
            shadow_dx=60,
            shadow_dy=60,
            shadow_blur=0,
        )
        beside = QRectF(1310, 710, 40, 40)  # beyond the right and the bottom of the block
        image = QImage(40, 40, QImage.Format.Format_ARGB32_Premultiplied)
        image.fill(0)
        painter = QPainter(image)
        scene.render(painter, QRectF(0, 0, 40, 40), beside)
        painter.end()
        assert image.pixelColor(20, 20).name() == "#ff0000"

    def test_an_effect_adds_no_item_to_the_scene(
        self, doc: ProjectDocument, scene: MenuScene
    ) -> None:
        put(doc, TITLE, shadow=True, outline_width=4)
        put(doc, ARROW, rotation=30, shadow=True, gradient=True)
        again = MenuScene(doc, scene.menu_id)
        try:
            assert len(again.items()) == 4
            assert all(not item.childItems() for item in again.items())
        finally:
            again.dispose()


# --------------------------------------------------------------------------- #
# What a click takes
# --------------------------------------------------------------------------- #
class TestClicking:
    #: A place of the block turned by 30 degrees that is above its box, and a corner of its box
    #: that the turned block leaves empty.
    ON_THE_TURNED_BLOCK = (1046, 590)
    IN_THE_EMPTY_CORNER = (1290, 610)

    def test_a_click_on_a_turned_shape_outside_its_box_selects_it(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        mouse.click(self.ON_THE_TURNED_BLOCK)
        assert scene.selected_ids() == []  # not turned, the block is not there
        put(doc, BLOCK, rotation=30)
        mouse.click(self.ON_THE_TURNED_BLOCK)
        assert scene.selected_ids() == [BLOCK]

    def test_a_click_in_the_corner_of_its_box_that_a_turned_shape_leaves_selects_nothing(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        mouse.click(self.IN_THE_EMPTY_CORNER)
        assert scene.selected_ids() == [BLOCK]  # not turned, the block is there
        scene.clearSelection()
        put(doc, BLOCK, rotation=30)
        mouse.click(self.IN_THE_EMPTY_CORNER)
        assert scene.selected_ids() == []

    @pytest.mark.parametrize("rotation", [90, 270])
    def test_a_shape_turned_a_quarter_turn_is_taken_by_the_box_that_it_fills(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse, rotation: int
    ) -> None:
        put(doc, ARROW, rotation=rotation)
        mouse.click((520, 450))  # in its own box, beside the one it fills
        assert scene.selected_ids() == []
        mouse.click((650, 320))  # in the box it fills, above its own
        assert scene.selected_ids() == [ARROW]

    def test_a_shape_turned_upside_down_is_taken_by_its_box(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        put(doc, ARROW, rotation=180)
        mouse.click((510, 410))
        assert scene.selected_ids() == [ARROW]

    def test_a_shadow_is_not_clickable(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        put(doc, BLOCK, shadow=True, shadow_color="#000000FF", shadow_dx=60, shadow_dy=60)
        mouse.click((1330, 730))  # on the shadow, beyond the block
        assert scene.selected_ids() == []
        mouse.click((1290, 690))
        assert scene.selected_ids() == [BLOCK]

    def test_the_outline_of_a_text_is_not_clickable(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        put(doc, TITLE, outline_width=40, shadow=True)
        item = item_of(scene, TITLE)
        assert item.boundingRect().contains(item.mapFromScene(QPointF(180, 90)))
        mouse.click((180, 90))  # within the reach of the outline, beside the box of the text
        assert scene.selected_ids() == []
        mouse.click((210, 110))
        assert scene.selected_ids() == [TITLE]

    def test_a_marquee_takes_a_turned_shape_by_what_is_seen_of_it(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        put(doc, BLOCK, rotation=30)
        mouse.press((1340, 560))  # over the corner of the box that the turned block leaves
        mouse.move(-30, 30)
        mouse.release()
        assert scene.selected_ids() == []
        mouse.press((960, 500))  # over the corner of the turned block, above its box
        mouse.move(50, 30)
        mouse.release()
        assert scene.selected_ids() == [BLOCK]


# --------------------------------------------------------------------------- #
# The frame and the handles
# --------------------------------------------------------------------------- #
class TestFrameAndHandles:
    @pytest.mark.parametrize("rotation", [90, 270])
    @pytest.mark.parametrize("box", [ARROW_BOX, Rect(500, 400, 301, 100)])
    def test_at_a_quarter_turn_the_handles_are_on_the_box_that_the_shape_fills(
        self, doc: ProjectDocument, scene: MenuScene, rotation: int, box: Rect
    ) -> None:
        put(doc, ARROW, rect=box, rotation=rotation)
        filled = shape_of(doc, ARROW).extent
        assert filled != box
        assert handle_places(scene, ARROW) == box_places(filled)
        item = item_of(scene, ARROW)
        assert {handle.anchor: handle.cursor().shape() for handle in item.handles()} == {
            anchor: anchor.cursor for anchor in HandleAnchor
        }

    def test_at_another_angle_the_handles_are_on_the_turned_corners_and_sides(
        self, doc: ProjectDocument, scene: MenuScene
    ) -> None:
        put(doc, ARROW, rotation=30)
        top_left, top_right, bottom_right, bottom_left = corners_of(shape_of(doc, ARROW))
        expected = {
            HandleAnchor.NW: top_left,
            HandleAnchor.N: middle(top_left, top_right),
            HandleAnchor.NE: top_right,
            HandleAnchor.E: middle(top_right, bottom_right),
            HandleAnchor.SE: bottom_right,
            HandleAnchor.S: middle(bottom_right, bottom_left),
            HandleAnchor.SW: bottom_left,
            HandleAnchor.W: middle(bottom_left, top_left),
        }
        places = handle_places(scene, ARROW)
        assert all(apart(places[anchor], expected[anchor]) < 1e-6 for anchor in HandleAnchor)
        assert apart(places[HandleAnchor.NW], QPointF(500, 400)) > 60  # not where the box is

    def test_the_handles_follow_the_shape_when_it_is_turned(
        self, doc: ProjectDocument, scene: MenuScene
    ) -> None:
        assert handle_places(scene, ARROW) == box_places(ARROW_BOX)
        put(doc, ARROW, rotation=90)
        assert handle_places(scene, ARROW) == box_places(ARROW_TURNED)
        put(doc, ARROW, rotation=180)
        assert handle_places(scene, ARROW) == box_places(ARROW_BOX)
        doc.undo_stack.undo()
        assert handle_places(scene, ARROW) == box_places(ARROW_TURNED)

    def test_the_cursor_of_a_handle_shows_the_way_it_pulls_once_turned(
        self, doc: ProjectDocument, scene: MenuScene
    ) -> None:
        scene.select_ids([ARROW])
        item = item_of(scene, ARROW)

        def cursors() -> dict[HandleAnchor, Qt.CursorShape]:
            return {handle.anchor: handle.cursor().shape() for handle in item.handles()}

        upright = {anchor: anchor.cursor for anchor in HandleAnchor}
        assert cursors() == upright
        put(doc, ARROW, rotation=45)  # an eighth of a turn: each handle has the cursor of the next
        assert cursors() == {
            HandleAnchor.NW: VER,
            HandleAnchor.N: BDIAG,
            HandleAnchor.NE: HOR,
            HandleAnchor.E: FDIAG,
            HandleAnchor.SE: VER,
            HandleAnchor.S: BDIAG,
            HandleAnchor.SW: HOR,
            HandleAnchor.W: FDIAG,
        }
        doc.undo_stack.undo()
        assert cursors() == upright

    def test_the_frame_of_a_turned_shape_is_drawn_around_the_turned_box(
        self, doc: ProjectDocument, scene: MenuScene
    ) -> None:
        put(doc, BLOCK, rotation=30)
        scene.select_ids([BLOCK])
        item_of(scene, BLOCK).set_handles_visible(False)  # they are of the color of the frame
        corners = corners_of(shape_of(doc, BLOCK))
        xs, ys = [corner.x() for corner in corners], [corner.y() for corner in corners]
        found = frame_pixels(scene, QRect(900, 450, 500, 400))
        # the line is two pixels wide and the corner of a polygon is a point: a few pixels off
        assert abs(found.left() - min(xs)) <= 3 and abs(found.right() - max(xs)) <= 3
        assert abs(found.top() - min(ys)) <= 3 and abs(found.bottom() - max(ys)) <= 3
        assert found.top() < BLOCK_BOX.y - 60 and found.bottom() > BLOCK_BOX.bottom + 60

    def test_the_frame_of_a_quarter_turn_is_drawn_around_the_box_that_the_shape_fills(
        self, doc: ProjectDocument, scene: MenuScene
    ) -> None:
        put(doc, ARROW, rotation=90)
        scene.select_ids([ARROW])
        item_of(scene, ARROW).set_handles_visible(False)
        found = frame_pixels(scene, QRect(400, 200, 500, 500))
        assert abs(found.left() - 600) <= 1 and abs(found.right() - 700) <= 1
        assert abs(found.top() - 300) <= 1 and abs(found.bottom() - 600) <= 1


# --------------------------------------------------------------------------- #
# The look of a selection
# --------------------------------------------------------------------------- #
def rgb(color: QColor) -> tuple[int, int, int]:
    return color.red(), color.green(), color.blue()


def off_the_segment(color: QColor, start: QColor, end: QColor) -> float:
    """How far ``color`` is, in the red, green and blue, from the colors between ``start`` and
    ``end``: 0 for a mix of the two."""
    a, b, c = rgb(start), rgb(end), rgb(color)
    along = [q - p for p, q in zip(a, b, strict=True)]
    length = sum(step * step for step in along)
    share = sum((x - p) * step for x, p, step in zip(c, a, along, strict=True)) / length
    share = min(1.0, max(0.0, share))
    return math.dist(c, [p + share * step for p, step in zip(a, along, strict=True)])


class TestTheLookOfASelection:
    """What the canvas draws round a selected element, in the look of 2.0 (the effects were made
    for another one): a solid line of the main color over a faint halo, or a dashed line with no
    halo round an element that is locked, and handles that are white with a ring of the main
    color. The menu is light and the block green, so that the halo shows."""

    MIDDLE = 1100  # a column along the top edge of the block, far from its corners

    @pytest.fixture
    def light(self, doc: ProjectDocument, scene: MenuScene) -> Iterator[MenuScene]:
        doc.project.menus[0].background = Background(color="#F0F0F0")
        again = MenuScene(doc, scene.menu_id)
        try:
            yield again
        finally:
            again.dispose()

    @staticmethod
    def selected(doc: ProjectDocument, scene: MenuScene, *, locked: bool) -> QImage:
        """The scene with the block selected, without its handles."""
        put(doc, BLOCK, locked=locked)
        scene.select_ids([BLOCK])
        item_of(scene, BLOCK).set_handles_visible(False)
        return render(scene)

    def test_the_frame_of_a_locked_element_is_dashed_and_the_one_of_another_is_solid(
        self, doc: ProjectDocument, light: MenuScene
    ) -> None:
        accent = QColor(current().accent).rgb()
        solid = self.selected(doc, light, locked=False)
        dashed = self.selected(doc, light, locked=True)
        edge = range(BLOCK_BOX.y - 4, BLOCK_BOX.y + 4)
        top = next(y for y in edge if solid.pixel(self.MIDDLE, y) == accent)
        row = range(BLOCK_BOX.x + 20, BLOCK_BOX.right - 20)
        assert all(solid.pixel(x, top) == accent for x in row)
        drawn_pixels = [x for x in row if dashed.pixel(x, top) == accent]
        # dashes and gaps, both of them, all along the edge
        assert 0.5 * len(row) < len(drawn_pixels) < 0.95 * len(row)
        assert any(dashed.pixel(x, top) != accent for x in range(self.MIDDLE, self.MIDDLE + 40))

    def test_an_element_that_is_not_locked_has_a_faint_halo_under_its_frame(
        self, doc: ProjectDocument, light: MenuScene
    ) -> None:
        accent = QColor(current().accent).rgb()
        plain = render(light)
        frame = BLOCK_BOX
        around = [
            (x, y)
            for y in range(frame.y - 6, frame.bottom + 6)
            for x in range(frame.x - 6, frame.right + 6)
        ]

        def halo(image: QImage) -> list[tuple[int, int]]:
            """The pixels that the selection changed but did not color with the main color."""
            return [
                (x, y) for x, y in around if image.pixel(x, y) not in (plain.pixel(x, y), accent)
            ]

        shown = self.selected(doc, light, locked=False)
        found = halo(shown)
        assert len(found) > 2 * (frame.width + frame.height) // 2
        for x, y in found:  # it only darkens
            assert shown.pixelColor(x, y).lightness() < plain.pixelColor(x, y).lightness()
        assert halo(self.selected(doc, light, locked=True)) == []

    def test_the_handles_are_white_with_a_ring_of_the_main_color(
        self, doc: ProjectDocument, light: MenuScene
    ) -> None:
        places = handle_places(light, BLOCK)
        place = places[HandleAnchor.E]
        x, y = round(place.x()), round(place.y())
        image = render(light)
        white, accent = QColor("white"), QColor(current().accent)
        assert image.pixelColor(x, y) == white
        # The ring is made of the main color: round the white, the pixels of its edge are mixes
        # of the two (the edge is smoothed, so none is the main color itself).
        crop = [image.pixelColor(x + dx, y + dy) for dx in range(-6, 7) for dy in range(-6, 7)]
        ring = [
            color
            for color in crop
            if off_the_segment(color, accent, white) < 10 and math.dist(rgb(color), rgb(white)) > 30
        ]
        assert len(ring) >= 24
        # the handles of an element that is locked are not there
        put(doc, BLOCK, locked=True)
        light.clearSelection()
        light.select_ids([BLOCK])
        assert not any(handle.isVisible() for handle in item_of(light, BLOCK).handles())


# --------------------------------------------------------------------------- #
# Moving
# --------------------------------------------------------------------------- #
class TestMoving:
    def test_a_quarter_turned_shape_stops_when_the_box_it_fills_touches_the_edge(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        put(doc, ARROW, rotation=90)
        steps = doc.undo_stack.count()
        mouse.drag(ARROW, 800, 0)  # far beyond the right edge of the menu
        arrow = shape_of(doc, ARROW)
        assert arrow.extent == Rect(1820, 300, 100, 300)
        assert arrow.rect == Rect(1720, 400, 300, 100)  # its own box goes beyond the menu
        assert doc.undo_stack.count() == steps + 1 and doc.undo_stack.undoText() == "Déplacer"
        item = item_of(scene, ARROW)
        assert (item.pos().x(), item.pos().y()) == (1720, 400)
        mouse.drag(ARROW, -1200, -400)  # and beyond the top left corner
        assert arrow.extent == Rect(0, 0, 100, 300) and arrow.rect == Rect(-100, 100, 300, 100)
        doc.undo_stack.undo()
        doc.undo_stack.undo()
        assert arrow.rect == ARROW_BOX and (item.pos().x(), item.pos().y()) == (500, 400)

    def test_a_quarter_turned_shape_snaps_by_the_box_it_fills(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        put(doc, ARROW, rotation=90)
        mouse.press(ARROW)
        mouse.move(40, 0)
        mouse.move(40, 0)  # 160 pixels of the menu: the left of the box it fills, 760, is 3 off
        assert Line("x", 763, ELEMENT) in scene.hit_lines
        mouse.release()
        assert shape_of(doc, ARROW).extent == Rect(763, 300, 100, 300)
        assert scene.hit_lines == ()

    def test_the_box_of_a_shape_with_an_odd_side_moves_whole(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        put(doc, ARROW, rect=Rect(500, 400, 301, 100), rotation=270)
        assert shape_of(doc, ARROW).extent == Rect(600, 299, 100, 301)
        mouse.drag(ARROW, 10, -20)  # 20 and 40 pixels of the menu: (620, 259), on the grid 260
        assert shape_of(doc, ARROW).extent == Rect(620, 260, 100, 301)
        assert shape_of(doc, ARROW).rect == Rect(520, 361, 301, 100)
        assert doc.undo_stack.undoText() == "Déplacer"

    def test_without_snapping_a_quarter_turned_shape_moves_by_the_exact_offset(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        put(doc, ARROW, rotation=90)
        scene.set_snap(False)
        mouse.drag(ARROW, 3, -7)
        assert shape_of(doc, ARROW).rect == ARROW_BOX.moved(6, -14)

    def test_two_elements_one_of_them_turned_keep_their_layout(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        put(doc, ARROW, rotation=90)
        scene.select_ids([ARROW, BLOCK])
        steps = doc.undo_stack.count()
        mouse.drag(BLOCK, 12, 12)  # 24 pixels of the menu: the box of the two goes to the grid
        assert shape_of(doc, ARROW).rect == ARROW_BOX.moved(20, 20)
        assert shape_of(doc, BLOCK).rect == BLOCK_BOX.moved(20, 20)
        assert doc.undo_stack.count() == steps + 1

    def test_the_box_of_a_selection_is_that_of_what_its_shapes_fill(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        put(doc, ARROW, rotation=90)
        scene.select_ids([ARROW, BLOCK])
        mouse.drag(BLOCK, -800, -500)  # far beyond the top left corner
        # the box, (600, 300) to (1300, 700), stops at the corner: not that of their own boxes
        assert shape_of(doc, ARROW).extent == Rect(0, 0, 100, 300)
        assert shape_of(doc, BLOCK).rect == BLOCK_BOX.moved(-600, -300)

    def test_a_shape_turned_by_another_angle_is_kept_in_the_menu_by_its_own_box(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        put(doc, BLOCK, rotation=30)
        mouse.drag(BLOCK, 500, 300)
        assert shape_of(doc, BLOCK).rect == Rect(1620, 980, 300, 100)

    def test_a_quarter_turned_shape_put_somewhere_is_kept_inside_by_the_box_it_fills(
        self, doc: ProjectDocument, scene: MenuScene
    ) -> None:
        put(doc, ARROW, rotation=90)
        item = item_of(scene, ARROW)
        # from its corner, the box it fills is at (100, -100)
        assert scene.constrain_position(item, QPointF(-500, -500)) == QPointF(-100, 100)
        assert scene.constrain_position(item, QPointF(5000, 5000)) == QPointF(1720, 880)
        assert scene.constrain_position(item, QPointF(663, 404)) == QPointF(663, 400)

    def test_a_standing_band_taller_than_the_menu_is_dragged_without_leaving_the_frame(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        """A band of 1500 × 100 turned a quarter turn fills a box taller than the menu: a drag
        puts the top of it at the top of the menu, its own box across the left edge. The check of
        the project says nothing of it, there and when it is dragged back.
        """
        put(doc, BLOCK, rect=Rect(210, 490, 1500, 100), rotation=90)
        band = shape_of(doc, BLOCK)
        assert band.extent == Rect(910, -210, 100, 1500)
        assert out_of_the_frame(doc) == []
        scene.set_snap(False)
        mouse.drag(BLOCK, -300, 0)  # 600 pixels of the menu to the left
        assert band.extent == Rect(310, 0, 100, 1500)
        assert band.rect == Rect(-390, 700, 1500, 100)
        assert out_of_the_frame(doc) == []
        mouse.drag(BLOCK, 100, 0)
        assert band.rect == Rect(-190, 700, 1500, 100)
        assert out_of_the_frame(doc) == []


# --------------------------------------------------------------------------- #
# Resizing a shape turned a quarter turn
# --------------------------------------------------------------------------- #
class TestResizingAQuarterTurn:
    def test_a_handle_resizes_the_box_that_the_shape_fills(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        put(doc, ARROW, rotation=90)
        steps = doc.undo_stack.count()
        grab(scene, mouse, ARROW, HandleAnchor.E)
        mouse.move(28, 0)  # 56 pixels of the menu: the edge, 756, goes to the line of "ref"
        assert scene.hit_lines == (Line("x", 763, ELEMENT),)
        mouse.release()
        arrow = shape_of(doc, ARROW)
        assert arrow.extent == Rect(600, 300, 163, 300)  # the other edges stay
        assert arrow.rect == Rect(532, 369, 300, 163)
        assert doc.undo_stack.count() == steps + 1
        assert doc.undo_stack.undoText() == "Redimensionner"
        assert scene.hit_lines == ()
        doc.undo_stack.undo()
        assert arrow.rect == ARROW_BOX

    @pytest.mark.parametrize("rotation", [90, 270])
    @pytest.mark.parametrize("box", [ARROW_BOX, Rect(500, 400, 301, 100)])
    @pytest.mark.parametrize(
        ("anchor", "dx", "dy"),
        [
            (HandleAnchor.E, 28, 0),  # to the line of "ref" at 763
            (HandleAnchor.SE, 28, 101),  # and to its line at 803
            (HandleAnchor.S, 0, 40),
            (HandleAnchor.W, -28, 0),  # 544: the grid
            (HandleAnchor.NW, -28, -31),
            (HandleAnchor.N, 9, -31),
            (HandleAnchor.E, -200, 0),  # the smallest size
        ],
    )
    def test_the_box_it_fills_is_resized_as_the_box_of_a_shape_that_is_not_turned(
        self,
        doc: ProjectDocument,
        scene: MenuScene,
        mouse: Mouse,
        rotation: int,
        box: Rect,
        anchor: HandleAnchor,
        dx: int,
        dy: int,
    ) -> None:
        put(doc, ARROW, rect=box, rotation=rotation)
        arrow = shape_of(doc, ARROW)
        filled = arrow.extent
        grab(scene, mouse, ARROW, anchor)
        mouse.move(dx, dy)
        lines = scene.hit_lines
        mouse.release()
        resized = arrow.extent
        assert resized != filled
        # the edges that the handle does not carry stay where they are
        assert anchor.moves_left or resized.x == filled.x
        assert anchor.moves_right or resized.right == filled.right
        assert anchor.moves_top or resized.y == filled.y
        assert anchor.moves_bottom or resized.bottom == filled.bottom
        doc.undo_stack.undo()
        assert arrow.rect == box
        # the same handle of the same box, the shape not turned
        put(doc, ARROW, rect=filled, rotation=0)
        grab(scene, mouse, ARROW, anchor)
        mouse.move(dx, dy)
        assert scene.hit_lines == lines
        mouse.release()
        assert arrow.rect == resized

    def test_a_preview_between_two_pixels_is_rounded_by_the_edges_of_the_box_it_fills(
        self, doc: ProjectDocument, scene: MenuScene
    ) -> None:
        put(doc, ARROW, rotation=90)
        item = item_of(scene, ARROW)
        box = QRectF(600.4, 299.6, 160.3, 301.2)
        item.apply_placed_rect(box)
        assert apart(item.placed_rect().topLeft(), box.topLeft()) < 1e-9
        assert apart(item.placed_rect().bottomRight(), box.bottomRight()) < 1e-9
        scene.commit_geometries([item])
        assert shape_of(doc, ARROW).extent == to_rect(box) == Rect(600, 300, 161, 301)
        assert doc.undo_stack.undoText() == "Redimensionner"

    def test_a_shape_turned_upside_down_is_resized_by_its_own_box(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        put(doc, ARROW, rotation=180)
        grab(scene, mouse, ARROW, HandleAnchor.E)
        mouse.move(20, 0)
        mouse.release()
        assert shape_of(doc, ARROW).rect == Rect(500, 400, 340, 100)

    def test_a_handle_leaves_where_they_are_the_edges_beyond_the_frame_that_it_does_not_carry(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        """Turned near the top of the menu, the arrow fills a box that starts 90 pixels above
        it: no handle brings that edge back but the one that carries it. The menu cuts what is
        above it, and the project can be burned after each of these handles."""
        put(doc, ARROW, rect=Rect(100, 10, 300, 100), rotation=90)
        arrow = shape_of(doc, ARROW)
        assert arrow.extent == Rect(200, -90, 100, 300)
        assert out_of_the_frame(doc) == []
        scene.set_snap(False)
        grab(scene, mouse, ARROW, HandleAnchor.E)
        mouse.move(20, 0)  # 40 pixels of the menu
        mouse.release()
        assert arrow.extent == Rect(200, -90, 140, 300)
        assert out_of_the_frame(doc) == []
        grab(scene, mouse, ARROW, HandleAnchor.SW)
        mouse.move(-10, 5)
        mouse.release()
        assert arrow.extent == Rect(180, -90, 160, 310)
        assert out_of_the_frame(doc) == []

        steps = doc.undo_stack.count()
        grab(scene, mouse, ARROW, HandleAnchor.N)
        mouse.move(0, -30)  # upwards: the top goes no further out
        mouse.release()
        assert arrow.extent == Rect(180, -90, 160, 310)
        assert doc.undo_stack.count() == steps
        assert out_of_the_frame(doc) == []
        grab(scene, mouse, ARROW, HandleAnchor.N)
        mouse.move(0, 60)  # and its own handle still brings it into the menu
        mouse.release()
        assert arrow.extent == Rect(180, 30, 160, 190)
        assert out_of_the_frame(doc) == []

    def test_a_handle_pulled_past_an_edge_of_the_menu_stops_there(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        """Whether the box starts inside the menu or beyond another edge of it."""
        scene.set_snap(False)
        for box, stopped in (
            (Rect(1500, 400, 300, 100), Rect(1600, 300, 320, 300)),
            (Rect(1500, 10, 300, 100), Rect(1600, -90, 320, 300)),
        ):
            put(doc, ARROW, rect=box, rotation=90)
            grab(scene, mouse, ARROW, HandleAnchor.E)
            mouse.move(150, 0)  # 300 pixels of the menu: the right edge of the menu is 220 away
            mouse.release()
            assert shape_of(doc, ARROW).extent == stopped
            assert out_of_the_frame(doc) == []
        put(doc, BLOCK, rect=Rect(1500, 900, 300, 100))  # a shape that is not turned
        grab(scene, mouse, BLOCK, HandleAnchor.SE)
        mouse.move(60, 60)  # 120 pixels of the menu: its corner is 120 and 80 from the edges
        mouse.release()
        assert shape_of(doc, BLOCK).rect == Rect(1500, 900, 420, 180)
        assert out_of_the_frame(doc) == []


# --------------------------------------------------------------------------- #
# Resizing a shape turned by another angle
# --------------------------------------------------------------------------- #
class TestResizingATurnedShape:
    def test_the_opposite_corner_stays_and_the_handle_follows_the_mouse(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        put(doc, BLOCK, rotation=30)
        block = shape_of(doc, BLOCK)
        top_left, _, bottom_right, _ = corners_of(block)
        steps = doc.undo_stack.count()
        grab(scene, mouse, BLOCK, HandleAnchor.SE)
        mouse.move(20, 10)
        mouse.move(20, 10)  # 80 and 40 pixels of the menu
        mouse.release()
        assert (block.rect.width, block.rect.height) == (389, 95)  # along its own axes
        now_top_left, _, now_bottom_right, _ = corners_of(block)
        assert apart(now_top_left, top_left) <= 1
        assert apart(now_bottom_right, bottom_right + QPointF(80, 40)) <= 2
        assert doc.undo_stack.count() == steps + 1
        assert doc.undo_stack.undoText() == "Redimensionner"
        doc.undo_stack.undo()
        assert block.rect == BLOCK_BOX

    def test_a_handle_of_a_side_leaves_the_middle_of_the_opposite_side_where_it_is(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        put(doc, BLOCK, rotation=30)
        block = shape_of(doc, BLOCK)
        top_left, top_right, _, _ = corners_of(block)
        grab(scene, mouse, BLOCK, HandleAnchor.S)
        mouse.move(-20, 40)
        mouse.release()
        assert block.rect.width == 300 and block.rect.height > 160
        now_top_left, now_top_right, _, _ = corners_of(block)
        assert apart(middle(now_top_left, now_top_right), middle(top_left, top_right)) <= 1

    def test_nothing_snaps(self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse) -> None:
        put(doc, BLOCK, rotation=30)
        grab(scene, mouse, BLOCK, HandleAnchor.E)
        mouse.move(10, 0)
        assert scene.hit_lines == ()
        mouse.release()
        # 20 pixels of the menu are 17.3 along the block: neither a line nor the grid
        assert shape_of(doc, BLOCK).rect.width == 317

    def test_a_step_that_would_take_the_box_out_of_the_menu_is_refused(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        put(doc, BLOCK, rect=Rect(1600, 600, 300, 100), rotation=30)
        block = shape_of(doc, BLOCK)
        steps = doc.undo_stack.count()
        grab(scene, mouse, BLOCK, HandleAnchor.E)
        mouse.move(10, 0)
        item = item_of(scene, BLOCK)
        shown = to_rect(item.scene_rect())
        assert shown.width == 317 and shown.right <= 1920
        mouse.move(100, 0)  # 491 wide, its box would end beyond the menu: the last one is kept
        assert to_rect(item.scene_rect()) == shown
        mouse.release()
        assert block.rect == shown
        assert doc.undo_stack.count() == steps + 1

    def test_a_drag_that_is_refused_from_its_first_step_changes_nothing(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        put(doc, BLOCK, rect=Rect(1600, 600, 300, 100), rotation=30)
        steps = doc.undo_stack.count()
        grab(scene, mouse, BLOCK, HandleAnchor.E)
        mouse.move(200, 0)
        mouse.release()
        assert shape_of(doc, BLOCK).rect == Rect(1600, 600, 300, 100)
        assert doc.undo_stack.count() == steps

    def test_a_handle_resizes_a_turned_shape_whose_box_starts_beyond_the_frame(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        """An arrow that stood against the left edge, one degree off the quarter turn: its box
        lies 370 pixels beyond that edge, and its bottom side is the one on the left. A step
        is refused when it takes the box further out than it was, or when the check would
        refuse the shape after it.
        """
        box = Rect(-370, 470, 800, 60)
        put(doc, ARROW, rect=box, rotation=91)
        arrow = shape_of(doc, ARROW)
        assert out_of_the_frame(doc) == []
        steps = doc.undo_stack.count()
        grab(scene, mouse, ARROW, HandleAnchor.S)
        mouse.move(-20, 0)  # away from the arrow: thicker, its box would start further left
        mouse.release()
        assert arrow.rect == box and doc.undo_stack.count() == steps
        assert out_of_the_frame(doc) == []
        grab(scene, mouse, ARROW, HandleAnchor.S)
        mouse.move(20, 0)  # 40 pixels of the menu into the arrow: it gets thinner
        mouse.release()
        assert arrow.rect == Rect(-350, 490, 800, 20)
        assert doc.undo_stack.count() == steps + 1
        assert doc.undo_stack.undoText() == "Redimensionner"
        assert out_of_the_frame(doc) == []
        grab(scene, mouse, ARROW, HandleAnchor.E)
        mouse.move(0, -20)  # its tip, at the bottom, pulled 40 pixels of the menu up
        mouse.release()
        assert arrow.rect == Rect(-330, 470, 760, 20)
        assert out_of_the_frame(doc) == []

    def test_the_smallest_size_stops_the_handle(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        put(doc, BLOCK, rotation=30)
        block = shape_of(doc, BLOCK)
        top_left, _, _, bottom_left = corners_of(block)
        grab(scene, mouse, BLOCK, HandleAnchor.E)
        mouse.move(-300, -100)
        mouse.release()
        assert (block.rect.width, block.rect.height) == (16, 100)
        now_top_left, _, _, now_bottom_left = corners_of(block)
        assert apart(middle(now_top_left, now_bottom_left), middle(top_left, bottom_left)) <= 1


# --------------------------------------------------------------------------- #
# The handles and the frame of the menu
# --------------------------------------------------------------------------- #
def pull(
    scene: MenuScene, mouse: Mouse, element_id: str, anchor: HandleAnchor, *moves: tuple[int, int]
) -> None:
    """Presses a handle of an element, moves it by each of ``moves`` (pixels of the screen, one
    after the other) and releases it."""
    grab(scene, mouse, element_id, anchor)
    for dx, dy in moves:
        mouse.move(dx, dy)
    mouse.release()


def alone(doc: ProjectDocument, element_id: str) -> None:
    """Hides the other elements of the menu: an element above another one is in the way of
    its handles."""
    for other in (TITLE, ARROW, BLOCK, REF):
        if element_of(doc, other).visible is not (other == element_id):
            put(doc, other, visible=other == element_id)


def pulled(
    start: Rect,
    rotation: int,
    anchor: HandleAnchor,
    moves: Sequence[tuple[int, int]],
    bounds: QRectF,
    accepted: Callable[[Rect], bool] = lambda rect: True,
    largest: QSizeF | None = None,
) -> Rect:
    """The rectangle that :func:`pull` leaves a shape made in ``start`` and turned ``rotation``
    degrees, by the arithmetic of ``geometry.py`` alone and without snapping: each step is worked
    out from the box as it was pressed, within ``bounds`` and no larger than ``largest``, and
    counts only if ``accepted`` says so of the rectangle that it gives.
    """
    pressed = exact(shapes.extent(start, rotation))
    box, mouse = pressed, QPointF()
    for dx, dy in moves:
        mouse += QPointF(dx / ZOOM, dy / ZOOM)
        if rotation % 90:
            step = resized_turned(pressed, anchor, mouse, rotation, bounds=bounds, largest=largest)
        else:
            step = resized_rect(pressed, anchor, mouse, bounds=bounds, largest=largest)
        if step is not None and accepted(shapes.unturned(to_rect(step), rotation)):
            box = step
    return shapes.unturned(to_rect(box), rotation)


def largest_for(box: Rect) -> QSizeF:
    """How wide and tall a handle may make a box pressed as ``box``: as the menu, or as the box
    itself where it is larger."""
    return QSizeF(max(MENU.width, box.width), max(MENU.height, box.height))


def beyond_the_menu(rng: random.Random) -> tuple[Rect, int]:
    """The box and the angle of a shape that is in the frame of the menu though one of its two
    boxes goes beyond it, of one of three kinds:

    * turned a quarter turn in the editor: its own box is inside the menu, the one that it fills
      is not;
    * standing taller than the menu, the top of what it fills at the top of the menu, where a
      move of the editor puts it;
    * standing inside the menu when an earlier version made it, and turned since by another
      angle: its own box goes beyond the menu.
    """
    kind = rng.randrange(3)
    while True:
        if kind == 0:
            width, height = rng.randint(200, 900), rng.randint(40, 180)
            x = rng.choice([0, 1920 - width, rng.randint(0, 1920 - width)])
            y = rng.choice([0, 1080 - height, rng.randint(0, 1080 - height)])
            box, rotation = Rect(x, y, width, height), rng.choice([90, 270])
            if not MENU.contains(shapes.extent(box, 90)):
                return box, rotation
        elif kind == 1:
            width, height = rng.randint(40, 300), rng.randint(1100, 1900)
            x = rng.choice([0, 1920 - width, rng.randint(0, 1920 - width)])
            rotation = rng.choice([90, 270])
            return shapes.unturned(Rect(x, 0, width, height), rotation), rotation
        else:
            width, height = rng.randint(40, 200), rng.randint(300, 1000)
            x = rng.choice([0, 1920 - width, rng.randint(0, 1920 - width)])
            y = rng.choice([0, 1080 - height, rng.randint(0, 1080 - height)])
            box = shapes.unturned(Rect(x, y, width, height), 90)
            if not MENU.contains(box):
                return box, rng.choice([91, 89, 45, 60, 120, 135, 271, 300])


class TestHandlesAndTheFrame:
    """A shape may go beyond the menu, where it is cut, and a handle resizes it there: an edge
    that stands beyond the menu stays where it is unless the handle carries it, and no handle
    takes out of the frame a shape that is in it (``ShapeElement.in_frame``). An element that the
    check of the project refuses is resized within the menu alone, as it always was: its box is
    cut at the edges of the menu, and a handle pulled into the menu brings it back.
    """

    @pytest.mark.parametrize(
        ("box", "rotation", "anchor", "move", "resized"),
        [
            # An arrow turned a quarter turn near the top of the menu: it fills
            # (200, -90, 100, 300). Made wider, then longer.
            (Rect(100, 10, 300, 100), 90, HandleAnchor.E, (20, 0), Rect(120, -10, 300, 140)),
            (Rect(100, 10, 300, 100), 90, HandleAnchor.S, (0, 20), Rect(80, 30, 340, 100)),
            # A band as wide as the menu, turned a quarter turn: it fills (850, -850, 220, 1920).
            (Rect(0, 0, 1920, 220), 90, HandleAnchor.E, (20, 0), Rect(20, -20, 1920, 260)),
            (Rect(0, 0, 1920, 220), 90, HandleAnchor.S, (0, -50), Rect(50, -50, 1820, 220)),
            # Bands that stand from the top of the menu, where a move puts them.
            (Rect(-700, 700, 1500, 100), 90, HandleAnchor.N, (0, 50), Rect(-650, 750, 1400, 100)),
            (Rect(-1, 850, 1920, 220), 270, HandleAnchor.N, (0, 50), Rect(49, 900, 1820, 220)),
            # An arrow that stood against the left edge, turned since: its tip pulled inwards,
            # then its corner outwards.
            (Rect(-370, 470, 800, 60), 45, HandleAnchor.E, (-35, -35), Rect(-356, 435, 701, 60)),
            (Rect(-370, 470, 800, 60), 91, HandleAnchor.NW, (61, -59), Rect(-369, 351, 920, 180)),
        ],
    )
    def test_a_shape_that_goes_beyond_the_menu_is_resized_and_stays_in_the_frame(
        self,
        doc: ProjectDocument,
        scene: MenuScene,
        mouse: Mouse,
        box: Rect,
        rotation: int,
        anchor: HandleAnchor,
        move: tuple[int, int],
        resized: Rect,
    ) -> None:
        put(doc, ARROW, rect=box, rotation=rotation)
        arrow = shape_of(doc, ARROW)
        assert not (MENU.contains(box) and MENU.contains(arrow.extent))
        assert out_of_the_frame(doc) == []
        scene.set_snap(False)
        steps = doc.undo_stack.count()
        pull(scene, mouse, ARROW, anchor, move)
        assert arrow.rect == resized
        assert out_of_the_frame(doc) == []
        assert doc.undo_stack.count() == steps + 1
        doc.undo_stack.undo()
        assert arrow.rect == box and out_of_the_frame(doc) == []

    def test_a_handle_cannot_shrink_a_shape_out_of_the_menu(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        """The arrow stands from 90 pixels above the menu to 210 pixels below its top. Its
        bottom pulled above that edge, neither the box it fills nor its own would have a pixel in
        the menu: the step is refused, and the box stays as the last step left it.
        """
        box = Rect(100, 10, 300, 100)
        put(doc, ARROW, rect=box, rotation=90)
        arrow = shape_of(doc, ARROW)
        assert arrow.extent == Rect(200, -90, 100, 300)
        scene.set_snap(False)
        steps = doc.undo_stack.count()
        pull(scene, mouse, ARROW, HandleAnchor.S, (0, -120))  # at once: 30 pixels above the menu
        assert arrow.rect == box and doc.undo_stack.count() == steps
        assert out_of_the_frame(doc) == []

        grab(scene, mouse, ARROW, HandleAnchor.S)
        mouse.move(0, -40)  # 80 pixels of the menu: 130 are left in the menu
        item = item_of(scene, ARROW)
        assert to_rect(item.placed_rect()) == Rect(200, -90, 100, 220)
        mouse.move(0, -80)  # 30 pixels above the menu
        assert to_rect(item.placed_rect()) == Rect(200, -90, 100, 220)
        mouse.release()
        assert arrow.extent == Rect(200, -90, 100, 220)
        assert out_of_the_frame(doc) == []
        assert doc.undo_stack.count() == steps + 1

    def test_a_handle_cannot_shrink_a_turned_shape_out_of_the_menu(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        """An arrow that stood against the left edge, turned since to 45 degrees: its box starts
        370 pixels before the menu. Its tip pulled back along it, the box gets shorter from the
        right: the step that would leave it wholly before the menu is refused.
        """
        box = Rect(-370, 470, 800, 60)
        put(doc, ARROW, rect=box, rotation=45)
        arrow = shape_of(doc, ARROW)
        scene.set_snap(False)
        steps = doc.undo_stack.count()
        pull(scene, mouse, ARROW, HandleAnchor.E, (-200, -200))  # at once: to 234 pixels long
        assert arrow.rect == box and doc.undo_stack.count() == steps
        pull(scene, mouse, ARROW, HandleAnchor.E, (-100, -100), (-200, -200))
        assert arrow.rect == Rect(-329, 370, 517, 60)  # the first step: 188 pixels in the menu
        assert out_of_the_frame(doc) == []
        assert doc.undo_stack.count() == steps + 1

    def test_how_far_a_handle_goes_is_settled_when_it_is_pressed(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        """The top of the arrow, 90 pixels above the menu, is pulled into the menu, then back
        above it in the same drag: it goes as far as it was when the handle was pressed, and no
        further.
        """
        put(doc, ARROW, rect=Rect(100, 10, 300, 100), rotation=90)
        arrow = shape_of(doc, ARROW)
        scene.set_snap(False)
        steps = doc.undo_stack.count()
        grab(scene, mouse, ARROW, HandleAnchor.N)
        mouse.move(0, 60)  # 120 pixels of the menu down: 30 below the top of the menu
        assert to_rect(item_of(scene, ARROW).placed_rect()) == Rect(200, 30, 100, 180)
        mouse.move(0, -40)  # 80 back up: 50 above the menu
        mouse.release()
        assert arrow.extent == Rect(200, -50, 100, 260)
        assert out_of_the_frame(doc) == []
        pull(scene, mouse, ARROW, HandleAnchor.N, (0, 60), (0, -200))  # down, then far above
        assert arrow.extent == Rect(200, -50, 100, 260)
        assert doc.undo_stack.count() == steps + 1

    def test_a_text_placed_beyond_the_menu_is_brought_back_by_a_handle(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        """As the X field can place it: 180 pixels beyond the right edge, where the check of the
        project refuses it. Any handle cuts its box at the edge of the menu.
        """
        put(doc, TITLE, rect=Rect(1800, 500, 300, 100))
        assert out_of_the_frame(doc) == [TITLE]
        scene.set_snap(False)
        pull(scene, mouse, TITLE, HandleAnchor.N, (0, -20))
        assert element_of(doc, TITLE).rect == Rect(1800, 460, 120, 140)
        assert out_of_the_frame(doc) == []

    @pytest.mark.parametrize("rotation", [0, 90])
    def test_a_shape_wholly_outside_the_menu_is_brought_back_by_a_handle(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse, rotation: int
    ) -> None:
        """As a file written by hand may hold it: beyond the right edge, lying and standing. Its
        left side pulled into the menu, its box is cut at the edge of the menu.
        """
        outside = shapes.unturned(Rect(2000, 300, 300, 200), rotation)
        put(doc, BLOCK, rect=outside, rotation=rotation)
        assert out_of_the_frame(doc) == [BLOCK]
        scene.set_snap(False)
        pull(scene, mouse, BLOCK, HandleAnchor.W, (-100, 0))
        assert shape_of(doc, BLOCK).extent == Rect(1800, 300, 120, 200)  # not 500 wide
        assert out_of_the_frame(doc) == []

    def test_a_shape_that_the_check_accepts_is_in_the_frame_for_a_handle(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        """What a handle asks at the press is what the check of the project asks: of the box in
        which the shape was made. This one stands wholly before the menu, and is in the frame by
        one column of that box alone: its left edge stays where it stands.
        """
        put(doc, ARROW, rect=Rect(-299, 500, 300, 101), rotation=90)
        arrow = shape_of(doc, ARROW)
        assert arrow.extent == Rect(-200, 400, 101, 300)
        assert not arrow.in_frame(arrow.extent, MENU) and out_of_the_frame(doc) == []
        scene.set_snap(False)
        pull(scene, mouse, ARROW, HandleAnchor.E, (100, 0))
        assert arrow.extent == Rect(-200, 400, 301, 300)
        assert out_of_the_frame(doc) == []

    def test_a_shape_in_the_frame_is_still_in_it_after_any_handle(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        """Three hundred shapes that go beyond the menu (:func:`beyond_the_menu`), a handle of
        each pulled any way, near or far, in one or two steps: the check of the project has
        nothing to say after any of them. The handle went where its arithmetic takes it between
        the menu and the box as it was pressed, no wider and no taller than the menu or than
        that box, less the steps after which the check would refuse it.
        """
        rng = random.Random(1912)
        scene.set_snap(False)
        alone(doc, ARROW)
        arrow = shape_of(doc, ARROW)
        in_the_frame = partial(arrow.in_frame, bounds=MENU)
        changed = refused = stopped = 0
        for _ in range(300):
            box, rotation = beyond_the_menu(rng)
            put(doc, ARROW, rect=box, rotation=rotation)
            assert out_of_the_frame(doc) == []
            anchor = rng.choice(list(HandleAnchor))
            count = rng.randint(1, 2)
            moves = [(rng.randint(-800, 800), rng.randint(-800, 800)) for _ in range(count)]
            pull(scene, mouse, ARROW, anchor, *moves)
            case = (box, rotation, anchor, moves)
            assert out_of_the_frame(doc) == [], case
            pressed = shapes.extent(box, rotation)
            room, largest = FRAME.united(exact(pressed)), largest_for(pressed)
            resized = pulled(box, rotation, anchor, moves, room, in_the_frame, largest)
            assert arrow.rect == resized, case
            now = shapes.extent(arrow.rect, rotation)  # the box that the handle resized
            assert now.width <= largest.width() and now.height <= largest.height(), case
            changed += arrow.rect != box
            refused += arrow.rect != pulled(box, rotation, anchor, moves, room, largest=largest)
            stopped += resized != pulled(box, rotation, anchor, moves, room, in_the_frame)
        assert changed > 150
        assert refused > 10  # steps out of the frame were met, and refused
        assert stopped > 10  # and edges that would have made the box larger than the menu

    def test_a_box_inside_the_menu_is_resized_as_it_always_was(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        """Two hundred texts and shapes whose box lies inside the menu, turned or not, a handle
        of each pulled any way in one to three steps: the frame of the menu alone stops the
        handle, as it did before a shape could go beyond it.
        """
        rng = random.Random(1912)
        scene.set_snap(False)
        changed = 0
        for _ in range(200):
            target = rng.choice([ARROW, BLOCK, TITLE])
            angles = [0, 90, 270, 180, 30, 45, 91, 200, rng.randrange(360)]
            rotation = 0 if target == TITLE else rng.choice(angles)
            width, height = rng.randint(48, 900), rng.randint(48, 700)  # no handle on another
            x = rng.choice([0, 1920 - width, rng.randint(0, 1920 - width)])
            y = rng.choice([0, 1080 - height, rng.randint(0, 1080 - height)])
            box = shapes.unturned(Rect(x, y, width, height), rotation)
            alone(doc, target)
            if target == TITLE:
                put(doc, TITLE, rect=box)
            else:
                put(doc, target, rect=box, rotation=rotation)
            assert MENU.contains(element_of(doc, target).extent)
            anchor = rng.choice(list(HandleAnchor))
            count = rng.randint(1, 3)
            moves = [(rng.randint(-250, 250), rng.randint(-180, 180)) for _ in range(count)]
            pull(scene, mouse, target, anchor, *moves)
            resized = pulled(box, rotation, anchor, moves, FRAME)
            case = (target, box, rotation, anchor, moves)
            assert element_of(doc, target).rect == resized, case
            # one undo step if the box changed, none otherwise: the last one is then ``put``'s
            last = "Redimensionner" if resized != box else "Modifier"
            assert doc.undo_stack.undoText() == last, case
            assert out_of_the_frame(doc) == [], case
            changed += resized != box
        assert changed > 120


class TestHandlesAndTheSizeOfTheMenu:
    """A handle never makes the box that it resizes wider or taller than the menu, or than that
    box was when the handle was pressed if it was larger: the edge that moves stops there. The
    bounds of a handle reach beyond the menu where the box does when it is pressed: without that
    stop, the fields of the place and a handle, one after the other, would make a shape as long
    as one likes.
    """

    def test_the_fields_of_the_place_and_a_handle_make_a_shape_no_wider_than_the_menu(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        """X typed 1919 puts the arrow one column into the menu. Its west handle pulled past the
        left edge of the menu would make it 2219 pixels wide, then 4138 at the next round: it
        stops at the width of the menu, snapping on as it is by default, and the next round
        makes it no wider.
        """
        alone(doc, ARROW)
        arrow = shape_of(doc, ARROW)
        put(doc, ARROW, rect=Rect(1919, 400, 300, 100))  # as the X field writes it
        assert out_of_the_frame(doc) == []
        pull(scene, mouse, ARROW, HandleAnchor.W, (-600, 0), (-400, 0))  # 2000 pixels of the menu
        assert arrow.rect == Rect(299, 400, 1920, 100)
        assert out_of_the_frame(doc) == []
        put(doc, ARROW, rect=Rect(1919, 400, 1920, 100))
        steps = doc.undo_stack.count()
        pull(scene, mouse, ARROW, HandleAnchor.W, (-600, 0), (-400, 0))
        assert arrow.rect == Rect(1919, 400, 1920, 100)
        assert doc.undo_stack.count() == steps
        assert out_of_the_frame(doc) == []

    def test_at_a_quarter_turn_the_box_that_a_shape_fills_grows_no_taller_than_the_menu(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        """Turned a quarter turn, the arrow fills a box 300 pixels tall, which Y typed 1079 puts
        on the last row of the menu. Its north handle pulled past the top of the menu stops
        when that box is as tall as the menu, and the next round makes it no taller.
        """
        alone(doc, ARROW)
        put(doc, ARROW, rect=shapes.unturned(Rect(600, 1079, 100, 300), 90), rotation=90)
        arrow = shape_of(doc, ARROW)
        assert arrow.extent == Rect(600, 1079, 100, 300)
        assert out_of_the_frame(doc) == []
        scene.set_snap(False)
        pull(scene, mouse, ARROW, HandleAnchor.N, (0, -400), (0, -400))
        assert arrow.extent == Rect(600, 299, 100, 1080)
        assert out_of_the_frame(doc) == []
        put(doc, ARROW, rect=shapes.unturned(Rect(600, 1079, 100, 1080), 90))
        steps = doc.undo_stack.count()
        pull(scene, mouse, ARROW, HandleAnchor.N, (0, -400), (0, -400))
        assert arrow.extent == Rect(600, 1079, 100, 1080)
        assert doc.undo_stack.count() == steps
        assert out_of_the_frame(doc) == []

    def test_at_another_angle_the_turned_box_grows_no_taller_than_the_menu(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        """Turned 30 degrees, a box 900 pixels tall that ends 420 pixels below the menu. Its
        north-west corner pulled up would make it 1470 pixels tall along its own axis: it stops
        at 1080, while its width follows the mouse, and the opposite corner stays where it is.
        """
        alone(doc, ARROW)
        put(doc, ARROW, rect=Rect(200, 600, 400, 900), rotation=30)
        arrow = shape_of(doc, ARROW)
        assert out_of_the_frame(doc) == []
        _, _, bottom_right, _ = corners_of(arrow)
        pull(scene, mouse, ARROW, HandleAnchor.NW, (50, -300))
        assert arrow.rect == Rect(46, 379, 613, 1080)
        _, _, now_bottom_right, _ = corners_of(arrow)
        assert apart(now_bottom_right, bottom_right) <= 1
        assert out_of_the_frame(doc) == []

    @pytest.mark.parametrize(
        ("box", "rotation", "anchor", "outwards", "held", "inwards", "shrunk"),
        [
            # A band as wide as the menu turned a quarter turn: it fills (850, -850, 220, 1920),
            # and its bottom is 10 pixels above that of the menu.
            (
                Rect(0, 0, 1920, 220), 90, HandleAnchor.S,
                (0, 30), (220, 1920), (0, -50), (220, 1820),
            ),
            # A shape wider than the menu, as an earlier version made it.
            (
                Rect(500, 400, 2219, 100), 0, HandleAnchor.W,
                (-200, 0), (2219, 100), (100, 0), (2019, 100),
            ),
            # Taller than the menu along its own axis, turned 30 degrees: pulled up, its corner
            # would make it 1287 pixels tall. Its height is held while its width follows.
            (
                Rect(200, 100, 400, 1200), 30, HandleAnchor.NW,
                (0, -50), (450, 1200), (-25, 43), (450, 1101),
            ),
        ],
    )  # fmt: skip
    def test_a_box_larger_than_the_menu_when_pressed_grows_no_larger_and_still_shrinks(
        self,
        doc: ProjectDocument,
        scene: MenuScene,
        mouse: Mouse,
        box: Rect,
        rotation: int,
        anchor: HandleAnchor,
        outwards: tuple[int, int],
        held: tuple[int, int],
        inwards: tuple[int, int],
        shrunk: tuple[int, int],
    ) -> None:
        alone(doc, ARROW)
        put(doc, ARROW, rect=box, rotation=rotation)
        arrow = shape_of(doc, ARROW)
        pressed = arrow.extent
        assert out_of_the_frame(doc) == []
        scene.set_snap(False)
        steps = doc.undo_stack.count()
        pull(scene, mouse, ARROW, anchor, outwards)
        assert (arrow.extent.width, arrow.extent.height) == held
        if held == (pressed.width, pressed.height):  # nothing moved: no step to undo
            assert arrow.rect == box and doc.undo_stack.count() == steps
        assert out_of_the_frame(doc) == []
        pull(scene, mouse, ARROW, anchor, inwards)
        assert (arrow.extent.width, arrow.extent.height) == shrunk
        assert out_of_the_frame(doc) == []


class TestResizedTurned:
    """``resized_turned``, on a box of 200 × 100 whose centre is (200, 150), turned by the angle
    of a 3-4-5 triangle: its axes are (0.8, 0.6) and (-0.6, 0.8)."""

    START = QRectF(100, 100, 200, 100)

    def resize(
        self,
        anchor: HandleAnchor,
        dx: float,
        dy: float,
        rotation: float = THREE_FOUR_FIVE,
        largest: QSizeF | None = None,
    ) -> QRectF | None:
        return resized_turned(
            self.START, anchor, QPointF(dx, dy), rotation, bounds=FRAME, largest=largest
        )

    def test_a_handle_of_a_side_moves_along_the_axis_of_the_box(self) -> None:
        # 50 along the first axis: the middle of the left side, (120, 90), stays
        assert self.resize(HandleAnchor.E, 40, 30) == QRectF(95, 115, 250, 100)
        # 50 along the second one: the middle of the top side, (230, 110), stays
        assert self.resize(HandleAnchor.S, -30, 40) == QRectF(85, 95, 200, 150)
        assert self.resize(HandleAnchor.W, -40, -30) == QRectF(55, 85, 250, 100)
        assert self.resize(HandleAnchor.N, 30, -40) == QRectF(115, 55, 200, 150)

    def test_a_move_across_the_axis_of_a_side_handle_does_nothing(self) -> None:
        assert self.resize(HandleAnchor.E, -30, 40) == self.START
        assert self.resize(HandleAnchor.S, 40, 30) == self.START

    def test_a_handle_of_a_corner_moves_along_both_axes(self) -> None:
        # 50 along each axis: the top left corner, (150, 50), stays
        assert self.resize(HandleAnchor.SE, 10, 70) == QRectF(80, 110, 250, 150)
        # and the bottom right one, (250, 250)
        assert self.resize(HandleAnchor.NW, -10, -70) == QRectF(70, 40, 250, 150)
        assert self.resize(HandleAnchor.NE, 70, -10) == QRectF(110, 70, 250, 150)
        assert self.resize(HandleAnchor.SW, -70, 10) == QRectF(40, 80, 250, 150)

    def test_the_box_is_in_whole_pixels_and_what_is_opposite_stays_within_a_pixel(self) -> None:
        rect = self.resize(HandleAnchor.E, 7, 0)  # 5.6 along the axis
        assert rect == QRectF(99, 102, 206, 100)
        # the middle of its left side, turned about its centre: (120, 90) as it started
        centre = rect.center()
        left = QPointF(centre.x() - 103 * 0.8, centre.y() - 103 * 0.6)
        assert apart(left, QPointF(120, 90)) <= 1

    def test_the_smallest_size_stops_the_edge_that_moves(self) -> None:
        assert self.resize(HandleAnchor.E, -400, -300) == QRectF(118, 45, 16, 100)
        # the top pulled far below the bottom: the middle of the bottom side, (170, 190), stays
        assert self.resize(HandleAnchor.N, -300, 400) == QRectF(75, 176, 200, 16)
        assert self.resize(HandleAnchor.NW, 400, 300) == self.resize(HandleAnchor.NW, 800, 600)
        small = resized_turned(
            self.START, HandleAnchor.S, QPointF(60, -80), THREE_FOUR_FIVE, bounds=FRAME, min_size=40
        )
        assert small is not None and (small.width(), small.height()) == (200, 40)

    def test_a_box_that_would_leave_the_bounds_is_refused(self) -> None:
        def within(right: float) -> QRectF | None:
            bounds = QRectF(0, 0, right, 1080)
            return resized_turned(
                self.START, HandleAnchor.E, QPointF(40, 30), THREE_FOUR_FIVE, bounds=bounds
            )

        assert within(345) == QRectF(95, 115, 250, 100)  # it ends at 345: on the edge
        assert within(344) is None
        assert self.resize(HandleAnchor.W, -400, -300) is None  # beyond the corner of the menu

    def test_the_bounds_hold_the_box_not_the_corners_of_the_turned_shape(self) -> None:
        tight = QRectF(95, 100, 250, 115)  # the turned box has a corner at (150, 50), above them
        rect = resized_turned(
            self.START, HandleAnchor.E, QPointF(40, 30), THREE_FOUR_FIVE, bounds=tight
        )
        assert rect == QRectF(95, 115, 250, 100)

    def test_the_largest_size_stops_the_edge_that_moves(self) -> None:
        # 50 along the first axis would make it 250 wide: it stops at 230, and the middle of the
        # left side, (120, 90), stays where it is
        rect = self.resize(HandleAnchor.E, 40, 30, largest=QSizeF(230, 120))
        assert rect is not None and rect == QRectF(97, 109, 230, 100)
        left = rect.center() - QPointF(115 * 0.8, 115 * 0.6)
        assert apart(left, QPointF(120, 90)) < 1e-9
        # 50 along the second one would make it 150 tall: it stops at 130
        assert self.resize(HandleAnchor.S, -30, 40, largest=QSizeF(230, 130)) == QRectF(
            91, 97, 200, 130
        )

    def test_a_box_stopped_at_the_largest_size_is_not_refused_for_the_larger_one(self) -> None:
        bounds = QRectF(0, 0, 330, 1080)  # the box 250 wide would end at 345, beyond them
        start, delta = self.START, QPointF(40, 30)
        assert resized_turned(start, HandleAnchor.E, delta, THREE_FOUR_FIVE, bounds=bounds) is None
        stopped = resized_turned(
            start, HandleAnchor.E, delta, THREE_FOUR_FIVE, bounds=bounds, largest=QSizeF(230, 120)
        )
        assert stopped == QRectF(97, 109, 230, 100)

    def test_not_turned_it_is_the_resize_of_a_box_without_snapping(self) -> None:
        for anchor in HandleAnchor:
            plain = resized_rect(self.START, anchor, QPointF(51, -30), bounds=FRAME)
            assert self.resize(anchor, 51, -30, rotation=0) == plain

    @pytest.mark.parametrize(("dx", "dy"), [(61, -40), (-61, 40)])
    def test_not_turned_the_largest_size_stops_it_as_it_stops_a_box(
        self, dx: float, dy: float
    ) -> None:
        largest = QSizeF(230, 120)
        for anchor in HandleAnchor:
            plain = resized_rect(self.START, anchor, QPointF(dx, dy), bounds=FRAME, largest=largest)
            assert self.resize(anchor, dx, dy, rotation=0, largest=largest) == plain
            assert plain.width() <= 230 and plain.height() <= 120
            # the edges that the handle does not carry stay where they are
            assert anchor.moves_left or plain.left() == self.START.left()
            assert anchor.moves_right or plain.right() == self.START.right()
            assert anchor.moves_top or plain.top() == self.START.top()
            assert anchor.moves_bottom or plain.bottom() == self.START.bottom()

    def test_a_box_that_is_not_turned_stops_at_the_largest_size_within_its_bounds(self) -> None:
        start, bounds = QRectF(1500, 400, 300, 100), QRectF(0, 0, 2000, 1080)
        west = resized_rect(
            start, HandleAnchor.W, QPointF(-1600, 0), bounds=bounds, largest=QSizeF(1000, 1080)
        )
        assert west == QRectF(800, 400, 1000, 100)
        south_east = resized_rect(
            start, HandleAnchor.SE, QPointF(400, 2000), bounds=bounds, largest=QSizeF(500, 600)
        )
        assert south_east == QRectF(1500, 400, 500, 600)  # 500 wide at the bounds, 600 tall


class TestTurnedBoxes:
    BOXES = (ARROW_BOX, Rect(500, 400, 301, 100), Rect(-20, 7, 100, 301), Rect(3, 4, 5, 5))

    @staticmethod
    def exact(rect: Rect) -> QRectF:
        return QRectF(rect.x, rect.y, rect.width, rect.height)

    @pytest.mark.parametrize("rotation", [0, 30, 90, 180, 270, 359])
    def test_the_box_that_places_a_rectangle_of_the_scene_is_that_of_the_model(
        self, rotation: int
    ) -> None:
        for rect in self.BOXES:
            box = placed_box(self.exact(rect), rotation)
            assert box == self.exact(shapes.extent(rect, rotation))
            assert unturned_box(box, rotation) == self.exact(rect)
            assert unturned_box(self.exact(rect), rotation) == self.exact(
                shapes.unturned(rect, rotation)
            )

    def test_a_box_between_two_pixels_is_turned_and_back(self) -> None:
        rect = QRectF(10.5, 20.25, 300.5, 100.75)
        for rotation in (90, 270):
            box = placed_box(rect, rotation)
            assert (box.width(), box.height()) == (100.75, 300.5)
            assert unturned_box(box, rotation) == rect
        assert placed_box(rect, 45) == rect and unturned_box(rect, 45) == rect

    def test_the_handles_of_a_box_that_is_not_turned_are_where_they_always_were(self) -> None:
        for anchor in HandleAnchor:
            assert handle_position(anchor, 301, 100, 0) == QPointF(anchor.fx * 301, anchor.fy * 100)
            assert handle_position(anchor, 301, 100, 180) == handle_position(anchor, 301, 100, 0)
            assert handle_cursor(anchor, 0) == anchor.cursor
            assert handle_cursor(anchor, 180) == anchor.cursor

    def test_the_handles_of_a_quarter_turn_are_those_of_the_box_that_is_filled(self) -> None:
        for rotation in (90, 270):
            assert handle_position(HandleAnchor.NW, 301, 100, rotation) == QPointF(100, -101)
            assert handle_position(HandleAnchor.E, 301, 100, rotation) == QPointF(200, 49.5)
            assert handle_position(HandleAnchor.SE, 301, 100, rotation) == QPointF(200, 200)
            assert all(handle_cursor(anchor, rotation) == anchor.cursor for anchor in HandleAnchor)

    def test_the_handles_of_another_angle_turn_with_the_box(self) -> None:
        # a 200 × 100 box turned about (100, 50) by the angle of a 3-4-5 triangle
        turn = round(THREE_FOUR_FIVE)  # 37 degrees: the nearest whole angle
        east = handle_position(HandleAnchor.E, 200, 100, turn)
        assert apart(east, QPointF(100 + 100 * 0.8, 50 + 100 * 0.6)) < 0.5
        corner = handle_position(HandleAnchor.NW, 200, 100, turn)
        assert apart(corner, QPointF(100 - 80 + 30, 50 - 60 - 40)) < 0.5

    @pytest.mark.parametrize(
        ("rotation", "east", "south_east", "south"),
        [
            (1, HOR, FDIAG, VER),
            (22, HOR, FDIAG, VER),
            (23, FDIAG, VER, BDIAG),
            (45, FDIAG, VER, BDIAG),
            (67, FDIAG, VER, BDIAG),
            (68, VER, BDIAG, HOR),
            (135, BDIAG, HOR, FDIAG),
            (200, HOR, FDIAG, VER),
            (300, BDIAG, HOR, FDIAG),
            (359, HOR, FDIAG, VER),
        ],
    )
    def test_the_cursor_of_a_handle_is_the_nearest_to_the_way_it_pulls(
        self,
        rotation: int,
        east: Qt.CursorShape,
        south_east: Qt.CursorShape,
        south: Qt.CursorShape,
    ) -> None:
        assert handle_cursor(HandleAnchor.E, rotation) == east
        assert handle_cursor(HandleAnchor.SE, rotation) == south_east
        assert handle_cursor(HandleAnchor.S, rotation) == south
        # a handle pulls the way the opposite one does
        assert handle_cursor(HandleAnchor.W, rotation) == east
        assert handle_cursor(HandleAnchor.NW, rotation) == south_east
        assert handle_cursor(HandleAnchor.N, rotation) == south


# --------------------------------------------------------------------------- #
# Elements without effect
# --------------------------------------------------------------------------- #
class TestWithoutEffect:
    """Nothing changes for an element that is not turned and draws nothing beyond its box: the
    elements of the sample menu (a shape, a text, an image, a button)."""

    @pytest.fixture
    def plain_scene(self, named_project: Project, editor_view: MenuView) -> MenuScene:
        return editor_view.menu_scene

    @pytest.mark.parametrize("element_id", ["bandeau", "titre", "logo", "btn-play"])
    def test_its_geometry_is_that_of_its_box(self, plain_scene: MenuScene, element_id: str) -> None:
        item = item_of(plain_scene, element_id)
        rect = item.element.rect
        assert item.turn == 0
        assert item.boundingRect() == QRectF(-4, -4, rect.width + 8, rect.height + 8)
        box = QPainterPath()
        box.addRect(QRectF(0, 0, rect.width, rect.height))
        assert item.shape() == box
        assert item.placed_rect() == item.scene_rect()
        assert item.scene_rect() == QRectF(rect.x, rect.y, rect.width, rect.height)
        assert item.placed_offset() == QPointF(0, 0)
        assert item.settled_rect() == rect

    @pytest.mark.parametrize("element_id", ["bandeau", "titre", "logo", "btn-play"])
    def test_its_handles_are_around_its_box(self, plain_scene: MenuScene, element_id: str) -> None:
        plain_scene.select_ids([element_id])
        item = item_of(plain_scene, element_id)
        rect = item.element.rect
        for handle in item.handles():
            anchor = handle.anchor
            assert handle.pos() == QPointF(anchor.fx * rect.width, anchor.fy * rect.height)
            assert handle.cursor().shape() == anchor.cursor

    def test_a_shape_turned_upside_down_keeps_the_geometry_of_its_box(
        self, doc: ProjectDocument, scene: MenuScene
    ) -> None:
        item = item_of(scene, ARROW)
        upright = item.boundingRect(), item.shape(), handle_places(scene, ARROW)
        put(doc, ARROW, rotation=180)
        assert item.turn == 180
        assert (item.boundingRect(), item.shape(), handle_places(scene, ARROW)) == upright
        assert item.placed_rect() == item.scene_rect()
