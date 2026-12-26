"""Document, undo commands and editing operations (without widgets)."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from functools import partial
from itertools import pairwise
from pathlib import Path

import pytest

from bdstyler.bdmv.plan import Destination, compile_project
from bdstyler.core.alignment import AlignMode, Axis, enclosing
from bdstyler.core.chapters import ChapterError, chapters_from_marks
from bdstyler.core.disc_start import main_menu_start, title_start
from bdstyler.core.palette import color_uses, use_variant
from bdstyler.core.templates import build_template, infer_coloring
from bdstyler.gui import operations as ops
from bdstyler.gui.commands import SetFieldCommand
from bdstyler.gui.document import ProjectDocument, get_by_path, set_by_path
from bdstyler.models import (
    Action,
    ActionKind,
    Button,
    Chapter,
    ElementKind,
    MediaInfo,
    Navigation,
    Project,
    Rect,
    ShapeElement,
    ShapeKind,
    TextElement,
    Title,
    to_jsonable,
    validate_project,
)


def main_menu_id(doc: ProjectDocument) -> str:
    return doc.project.menus[0].id


def start_issues(doc: ProjectDocument) -> list[str]:
    """What the checks of the project say of the start of its disc (nothing if it is sound)."""
    return [
        issue.message
        for issue in validate_project(doc.project)
        if issue.message.startswith("Lancement du disque")
    ]


class TestPaths:
    def test_get_set_nested(self) -> None:
        button = Button()
        set_by_path(button, "style.normal.fill", "#112233FF")
        assert get_by_path(button, "style.normal.fill") == "#112233FF"


class TestSetField:
    def test_undo_redo_and_signal(self, doc: ProjectDocument) -> None:
        menu_id = main_menu_id(doc)
        seen: list[tuple[str, str]] = []
        doc.elementChanged.connect(lambda m, e: seen.append((m, e)))
        doc.undo_stack.push(
            SetFieldCommand.for_element(doc, menu_id, "btn-play", "label", "Jouer", "Renommer")
        )
        button = doc.require_menu(menu_id).get_button("btn-play")
        assert button is not None and button.label == "Jouer"
        assert seen == [(menu_id, "btn-play")]
        doc.undo_stack.undo()
        assert button.label == "Lire le film"
        doc.undo_stack.redo()
        assert button.label == "Jouer"

    def test_mergeable_edits_collapse_into_one_step(self, doc: ProjectDocument) -> None:
        menu_id = main_menu_id(doc)
        for text in ("J", "Jo", "Jou", "Jouer"):
            doc.undo_stack.push(
                SetFieldCommand.for_element(
                    doc, menu_id, "btn-play", "label", text, "Texte", mergeable=True
                )
            )
        assert doc.undo_stack.count() == 1
        doc.undo_stack.undo()
        button = doc.require_menu(menu_id).get_button("btn-play")
        assert button is not None and button.label == "Lire le film"  # original value

    def test_different_fields_do_not_merge(self, doc: ProjectDocument) -> None:
        menu_id = main_menu_id(doc)
        for field, value in (("label", "A"), ("font.size", 30)):
            doc.undo_stack.push(
                SetFieldCommand.for_element(
                    doc, menu_id, "btn-play", field, value, "x", mergeable=True
                )
            )
        assert doc.undo_stack.count() == 2

    def test_edits_with_the_same_key_merge_and_those_with_another_do_not(
        self, doc: ProjectDocument
    ) -> None:
        """A field that holds several things (the subtitle tracks of a title) merges the changes
        of one of them: the key says which."""
        title = doc.project.titles[0]

        def push(text: str, key: object) -> None:
            command = SetFieldCommand.for_title(
                doc, title.id, "name", text, "Nom", mergeable=True, merge_key=key
            )
            doc.undo_stack.push(command)

        push("A", ("piste", 0))
        push("B", ("piste", 0))
        assert doc.undo_stack.count() == 1
        push("C", ("piste", 1))
        assert doc.undo_stack.count() == 2
        push("D", ("piste", 1))
        assert doc.undo_stack.count() == 2
        push("E", None)  # no key: not the key of the others
        assert doc.undo_stack.count() == 3
        doc.undo_stack.undo()
        assert title.name == "D"
        doc.undo_stack.undo()
        assert title.name == "B"

    def test_a_key_does_not_make_an_edit_mergeable(self, doc: ProjectDocument) -> None:
        title = doc.project.titles[0]
        for text in ("A", "B"):
            doc.undo_stack.push(
                SetFieldCommand.for_title(doc, title.id, "name", text, "Nom", merge_key=("p", 0))
            )
        assert doc.undo_stack.count() == 2

    def test_value_is_copied(self, doc: ProjectDocument) -> None:
        menu_id = main_menu_id(doc)
        nav = Navigation(down="btn-extras")
        doc.undo_stack.push(
            SetFieldCommand.for_element(doc, menu_id, "btn-play", "navigation", nav, "Nav")
        )
        nav.down = "modifié ensuite"  # must not reach the model
        button = doc.require_menu(menu_id).get_button("btn-play")
        assert button is not None and button.navigation.down == "btn-extras"

    def test_project_and_title_scopes(self, doc: ProjectDocument) -> None:
        doc.undo_stack.push(SetFieldCommand.for_project(doc, "name", "Autre", "Nom"))
        assert doc.project.name == "Autre"
        title = doc.project.titles[0]
        doc.undo_stack.push(SetFieldCommand.for_title(doc, title.id, "name", "Long métrage", "Nom"))
        assert title.name == "Long métrage"
        doc.undo_stack.undo()
        assert title.name == "Film"


class TestModifiedFlag:
    def test_clean_after_save_dirty_after_edit(self, doc: ProjectDocument) -> None:
        events: list[bool] = []
        doc.modifiedChanged.connect(events.append)
        assert not doc.is_modified
        doc.undo_stack.push(SetFieldCommand.for_project(doc, "name", "X", "Nom"))
        assert doc.is_modified
        doc.mark_saved()
        assert not doc.is_modified
        doc.undo_stack.undo()
        assert doc.is_modified
        assert events == [True, False, True]


class TestElements:
    def test_add_undo_redo_keeps_position(self, doc: ProjectDocument) -> None:
        menu_id = main_menu_id(doc)
        menu = doc.require_menu(menu_id)
        before = [e.id for e in menu.elements]
        element = ops.new_element(ElementKind.TEXT, menu, (960, 540))
        ops.add_element(doc, menu_id, element)
        assert [e.id for e in menu.elements] == [*before, element.id]
        doc.undo_stack.undo()
        assert [e.id for e in menu.elements] == before
        doc.undo_stack.redo()
        assert menu.elements[-1] is element

    def test_new_elements_are_centered_and_inside_the_frame(self, doc: ProjectDocument) -> None:
        menu = doc.require_menu(main_menu_id(doc))
        for kind in ElementKind:
            element = ops.new_element(kind, menu, (0, 0))  # requested in a corner
            assert menu.bounds.contains(element.rect), kind
        centered = ops.new_element(ElementKind.BUTTON, menu, (960, 540))
        assert centered.rect.center == (960.0, 540.0)

    def test_new_button_gets_next_number(self, doc: ProjectDocument) -> None:
        menu = doc.require_menu(main_menu_id(doc))
        button = ops.new_element(ElementKind.BUTTON, menu, (500, 500))
        assert isinstance(button, Button) and button.label == "Bouton 4"  # 3 existing buttons

    def test_image_size_is_limited_to_half_the_frame(self, doc: ProjectDocument) -> None:
        menu = doc.require_menu(main_menu_id(doc))
        image = ops.new_element(ElementKind.IMAGE, menu, (960, 540), image_size=(4000, 2000))
        assert (image.rect.width, image.rect.height) == (960, 480)

    def test_delete_clears_references_and_undo_restores_everything(
        self, doc: ProjectDocument
    ) -> None:
        menu_id = main_menu_id(doc)
        menu = doc.require_menu(menu_id)
        ops.delete_elements(doc, menu_id, ["btn-scenes", "btn-play"])
        assert menu.get_element("btn-scenes") is None
        extras = menu.get_button("btn-extras")
        assert extras is not None and extras.navigation.up is None  # pointed to "scenes"
        assert menu.default_button_id is None  # "play" was the default button

        doc.undo_stack.undo()
        assert [e.id for e in menu.elements][3:] == ["btn-play", "btn-scenes", "btn-extras"]
        extras = menu.get_button("btn-extras")
        assert extras is not None and extras.navigation.up == "btn-scenes"
        assert menu.default_button_id == "btn-play"
        doc.undo_stack.redo()
        assert menu.get_element("btn-play") is None

    def test_duplicate_remaps_navigation_between_copies(self, doc: ProjectDocument) -> None:
        menu_id = main_menu_id(doc)
        menu = doc.require_menu(menu_id)
        new_ids = ops.duplicate_elements(doc, menu_id, ["btn-play", "btn-scenes"])
        assert len(new_ids) == 2 and doc.undo_stack.count() == 1  # a single step
        copy_play, copy_scenes = (menu.get_button(i) for i in new_ids)
        assert copy_play is not None and copy_scenes is not None
        assert copy_play.navigation.down == copy_scenes.id  # remapped to the copy
        assert copy_scenes.navigation.up == copy_play.id
        assert copy_scenes.navigation.down is None  # "extras" was not duplicated
        assert copy_play.rect == menu.get_button("btn-play").rect.moved(24, 24)  # type: ignore[union-attr]
        doc.undo_stack.undo()
        assert len(menu.elements) == 6

    def test_reorder_modes(self, doc: ProjectDocument) -> None:
        menu_id = main_menu_id(doc)
        menu = doc.require_menu(menu_id)
        ids = lambda: [e.id for e in menu.elements][3:]  # noqa: E731  (3 buttons at the end)
        assert ids() == ["btn-play", "btn-scenes", "btn-extras"]
        assert ops.reorder_elements(doc, menu_id, ["btn-play"], "front")
        assert ids() == ["btn-scenes", "btn-extras", "btn-play"]
        assert not ops.reorder_elements(doc, menu_id, ["btn-play"], "forward")  # already in front
        assert ops.reorder_elements(doc, menu_id, ["btn-play"], "backward")
        assert ids() == ["btn-scenes", "btn-play", "btn-extras"]
        assert ops.reorder_elements(doc, menu_id, ["btn-extras"], "back")
        assert menu.elements[0].id == "btn-extras"
        doc.undo_stack.undo()
        assert menu.elements[0].name == "bandeau"

    def test_nudge_clamps_to_frame_and_merges(self, doc: ProjectDocument) -> None:
        menu_id = main_menu_id(doc)
        menu = doc.require_menu(menu_id)
        start = menu.get_button("btn-play").rect  # type: ignore[union-attr]
        for _ in range(3):
            assert ops.nudge_elements(doc, menu_id, ["btn-play"], 1, 0) == 1
        assert menu.get_button("btn-play").rect == start.moved(3, 0)  # type: ignore[union-attr]
        assert doc.undo_stack.count() == 1  # merged
        doc.undo_stack.undo()
        assert menu.get_button("btn-play").rect == start  # type: ignore[union-attr]
        # Against the edge: no change, no command.
        assert ops.nudge_elements(doc, menu_id, ["btn-play"], -5000, 0) == 1
        assert menu.get_button("btn-play").rect.x == 0  # type: ignore[union-attr]
        assert ops.nudge_elements(doc, menu_id, ["btn-play"], -1, 0) == 0

    def test_locked_elements_do_not_move(self, doc: ProjectDocument) -> None:
        menu_id = main_menu_id(doc)
        menu = doc.require_menu(menu_id)
        button = menu.get_button("btn-play")
        assert button is not None
        button.locked = True
        assert ops.nudge_elements(doc, menu_id, ["btn-play"], 5, 5) == 0

    def test_set_geometries_multiple_is_one_undo_step(self, doc: ProjectDocument) -> None:
        menu_id = main_menu_id(doc)
        menu = doc.require_menu(menu_id)
        a = menu.get_button("btn-play")
        b = menu.get_button("btn-scenes")
        assert a is not None and b is not None
        old_a, old_b = a.rect, b.rect
        n = ops.set_geometries(
            doc, menu_id, {a.id: old_a.moved(10, 0), b.id: old_b.moved(10, 0)}, text="Déplacer"
        )
        assert n == 2 and doc.undo_stack.count() == 1
        doc.undo_stack.undo()
        assert (a.rect, b.rect) == (old_a, old_b)


def require_button(doc: ProjectDocument, menu_id: str, button_id: str) -> Button:
    button = doc.require_menu(menu_id).get_button(button_id)
    assert button is not None
    return button


class TestPasteAndCut:
    def test_paste_into_another_menu_keeps_places_actions_and_links_between_copies(
        self, doc: ProjectDocument
    ) -> None:
        main_id, chapters = main_menu_id(doc), doc.project.menus[1]
        play, scenes = (require_button(doc, main_id, i) for i in ("btn-play", "btn-scenes"))
        before = len(chapters.elements)
        new_ids = ops.paste_elements(doc, chapters.id, [play, scenes])
        assert len(new_ids) == 2 and not {play.id, scenes.id} & set(new_ids)
        assert [e.id for e in chapters.elements][before:] == new_ids  # in the foreground
        copy_play, copy_scenes = (require_button(doc, chapters.id, i) for i in new_ids)
        assert (copy_play.rect, copy_scenes.rect) == (play.rect, scenes.rect)  # nothing there
        assert copy_play.actions == play.actions and copy_play.actions is not play.actions
        assert copy_play.navigation.down == copy_scenes.id  # remapped to the copy
        assert copy_scenes.navigation.down is None  # "extras" was not pasted
        assert doc.undo_stack.count() == 1 and doc.undo_stack.undoText() == "Coller"
        doc.undo_stack.undo()
        assert len(chapters.elements) == before
        assert play.navigation.down == "btn-scenes"  # the sources are untouched

    def test_a_paste_on_the_originals_moves_one_step_per_layer(self, doc: ProjectDocument) -> None:
        menu_id = main_menu_id(doc)
        play = require_button(doc, menu_id, "btn-play")
        first = ops.paste_elements(doc, menu_id, [play])
        second = ops.paste_elements(doc, menu_id, [play])
        step = ops.PASTE_STEP
        assert require_button(doc, menu_id, first[0]).rect == play.rect.moved(step, step)
        assert require_button(doc, menu_id, second[0]).rect == play.rect.moved(2 * step, 2 * step)

    def test_a_pasted_element_stays_in_the_frame(self, doc: ProjectDocument) -> None:
        menu = doc.require_menu(main_menu_id(doc))
        huge = TextElement(name="large", rect=Rect(3000, 2000, 400, 100), text="Ailleurs")
        corner = TextElement(name="corner", rect=Rect(1820, 980, 100, 100), text="Coin")
        menu.elements.append(corner)
        pasted = ops.paste_elements(doc, menu.id, [huge, corner])
        rects = [element.rect for element in menu.elements if element.id in pasted]
        assert all(menu.bounds.contains(rect) for rect in rects)
        assert rects[0] == Rect(1520, 980, 400, 100)  # pushed back into a 1920 × 1080 frame

    def test_nothing_to_paste(self, doc: ProjectDocument) -> None:
        assert ops.paste_elements(doc, main_menu_id(doc), []) == []
        assert doc.undo_stack.count() == 0

    def test_cut_deletes_as_a_cut_step(self, doc: ProjectDocument) -> None:
        menu_id = main_menu_id(doc)
        menu = doc.require_menu(menu_id)
        ops.cut_elements(doc, menu_id, ["btn-play"])
        assert menu.get_element("btn-play") is None and menu.default_button_id is None
        assert require_button(doc, menu_id, "btn-scenes").navigation.up is None
        assert doc.undo_stack.undoText() == "Couper"
        doc.undo_stack.undo()
        assert menu.get_element("btn-play") is not None and menu.default_button_id == "btn-play"
        ops.cut_elements(doc, menu_id, [])
        assert doc.undo_stack.count() == 1  # nothing selected: no step


class TestAlignment:
    def test_a_single_element_aligns_on_the_menu(self, doc: ProjectDocument) -> None:
        menu_id = main_menu_id(doc)
        play = require_button(doc, menu_id, "btn-play")
        assert ops.align_elements(doc, menu_id, ["btn-play"], "right") == 1
        assert play.rect == Rect(1440, 400, 480, 90)
        assert ops.align_elements(doc, menu_id, ["btn-play"], "vcenter") == 1
        assert play.rect == Rect(1440, 495, 480, 90)
        assert doc.undo_stack.undoText() == "Centrer verticalement"
        doc.undo_stack.undo()
        doc.undo_stack.undo()
        assert play.rect == Rect(160, 400, 480, 90)

    def test_several_elements_align_on_the_rectangle_around_them(
        self, doc: ProjectDocument
    ) -> None:
        menu_id = main_menu_id(doc)
        ids = ["btn-play", "btn-scenes", "btn-extras"]
        assert ops.align_elements(doc, menu_id, ids, "bottom") == 2  # "extras" is already there
        assert [require_button(doc, menu_id, i).rect.y for i in ids] == [640, 640, 640]
        assert doc.undo_stack.count() == 1  # a single step
        doc.undo_stack.undo()
        assert [require_button(doc, menu_id, i).rect.y for i in ids] == [400, 520, 640]

    def test_locked_elements_stay_but_still_count(self, doc: ProjectDocument) -> None:
        menu = doc.require_menu(main_menu_id(doc))
        title, logo = menu.elements[1], menu.elements[2]  # x 160 to 1360, x 1500 to 1800
        logo.locked = True
        assert ops.align_elements(doc, menu.id, [title.id, logo.id], "right") == 1
        assert (title.rect.right, logo.rect.x) == (1800, 1500)  # aligned on the locked logo
        assert ops.align_elements(doc, menu.id, [title.id, logo.id], "right") == 0
        assert doc.undo_stack.count() == 1  # nothing moved: no step

    def test_distribute_leaves_equal_gaps_between_the_outer_ones(
        self, doc: ProjectDocument
    ) -> None:
        menu_id = main_menu_id(doc)
        ids = ["btn-play", "btn-scenes", "btn-extras"]
        assert ops.distribute_elements(doc, menu_id, ids, "vertical") == 0  # already even
        scenes = require_button(doc, menu_id, "btn-scenes")
        scenes.rect = Rect(160, 430, 480, 90)
        assert ops.distribute_elements(doc, menu_id, ids, "vertical") == 1
        assert scenes.rect == Rect(160, 520, 480, 90)  # 30 pixels above and below
        assert doc.undo_stack.undoText() == "Répartir verticalement"
        assert ops.distribute_elements(doc, menu_id, ids[:2], "vertical") == 0  # needs three
        scenes.rect = Rect(160, 430, 480, 90)
        scenes.locked = True
        assert ops.distribute_elements(doc, menu_id, ids, "vertical") == 0


#: The widths of the arrow of ``TestTurnedShapes``, made lying and 100 pixels high: its sides
#: differ by an even number of pixels, then by an odd one (its centre is then on a half pixel).
WIDTHS = (300, 301)
QUARTER_TURNS = (90, 270)
OTHER_ANGLES = (0, 30, 180)
MODES: tuple[AlignMode, ...] = ("left", "hcenter", "right", "top", "vcenter", "bottom")
AXES: tuple[Axis, ...] = ("horizontal", "vertical")


def arrow(doc: ProjectDocument, rect: Rect, rotation: int) -> ShapeElement:
    """An arrow made in ``rect`` and turned ``rotation`` degrees, added to the main menu."""
    shape = ShapeElement(id="arrow", shape=ShapeKind.ARROW, rect=rect, rotation=rotation)
    doc.require_menu(main_menu_id(doc)).elements.append(shape)
    return shape


def is_aligned(box: Rect, mode: AlignMode, reference: Rect) -> bool:
    """Whether ``box`` is where ``mode`` puts it in ``reference``; a centre, to the half pixel."""
    if mode == "left":
        return box.x == reference.x
    if mode == "right":
        return box.right == reference.right
    if mode == "top":
        return box.y == reference.y
    if mode == "bottom":
        return box.bottom == reference.bottom
    axis = 0 if mode == "hcenter" else 1
    return abs(box.center[axis] - reference.center[axis]) <= 0.5


def gaps(boxes: Iterable[Rect], axis: Axis) -> list[int]:
    """The room between each box and the next one along ``axis``."""
    spans = sorted((b.x, b.right) if axis == "horizontal" else (b.y, b.bottom) for b in boxes)
    return [following[0] - span[1] for span, following in pairwise(spans)]


def out_of_the_frame(doc: ProjectDocument) -> list[str | None]:
    """The elements that the check of the project finds outside the frame of their menu."""
    issues = validate_project(doc.project)
    return [issue.element_id for issue in issues if issue.code == "element.outside"]


class TestTurnedShapes:
    """A shape turned a quarter turn is placed by the box it fills (its extent), as it was when
    that box was its rectangle: an arrow made lying, 300 × 100, stands 100 pixels wide in the
    middle of its box and goes 100 pixels beyond it, above and below. Turned by any other angle,
    it is placed by its own box, which does not turn.
    """

    @pytest.mark.parametrize(("width", "top"), [(300, 100), (301, 101)])
    @pytest.mark.parametrize("rotation", QUARTER_TURNS)
    def test_a_nudge_stops_when_what_stands_touches_the_edge(
        self, doc: ProjectDocument, rotation: int, width: int, top: int
    ) -> None:
        menu_id = main_menu_id(doc)
        shape = arrow(doc, Rect(400, 500, width, 100), rotation)

        def nudged(dx: int, dy: int) -> Rect:
            ops.nudge_elements(doc, menu_id, ["arrow"], dx, dy)
            return shape.rect

        assert nudged(-5000, 0) == Rect(-100, 500, width, 100) and shape.extent.x == 0
        assert ops.nudge_elements(doc, menu_id, ["arrow"], -1, 0) == 0  # against the edge
        assert nudged(5000, 0) == Rect(1720, 500, width, 100) and shape.extent.right == 1920
        assert nudged(0, -5000) == Rect(1720, top, width, 100) and shape.extent.y == 0
        assert nudged(0, 5000) == Rect(1720, 880, width, 100) and shape.extent.bottom == 1080
        assert ops.nudge_elements(doc, menu_id, ["arrow"], 1, 1) == 0
        assert doc.undo_stack.count() == 1 and doc.undo_stack.undoText() == "Déplacer"
        doc.undo_stack.undo()
        assert shape.rect == Rect(400, 500, width, 100)
        doc.undo_stack.redo()
        assert shape.rect == Rect(1720, 880, width, 100)

    @pytest.mark.parametrize("width", WIDTHS)
    @pytest.mark.parametrize("rotation", OTHER_ANGLES)
    def test_at_any_other_angle_a_nudge_stops_when_the_box_touches_the_edge(
        self, doc: ProjectDocument, rotation: int, width: int
    ) -> None:
        menu_id = main_menu_id(doc)
        shape = arrow(doc, Rect(400, 500, width, 100), rotation)
        ops.nudge_elements(doc, menu_id, ["arrow"], -5000, -5000)
        assert shape.rect == Rect(0, 0, width, 100)
        ops.nudge_elements(doc, menu_id, ["arrow"], 5000, 5000)
        assert shape.rect == Rect(1920 - width, 980, width, 100)

    @pytest.mark.parametrize("mode", MODES)
    @pytest.mark.parametrize("width", WIDTHS)
    @pytest.mark.parametrize("rotation", [*QUARTER_TURNS, *OTHER_ANGLES])
    def test_a_shape_alone_is_aligned_on_the_menu_by_its_extent(
        self, doc: ProjectDocument, rotation: int, width: int, mode: AlignMode
    ) -> None:
        menu = doc.require_menu(main_menu_id(doc))
        shape = arrow(doc, Rect(400, 500, width, 100), rotation)
        start, seen = shape.rect, shape.extent
        assert (seen != start) is (rotation in QUARTER_TURNS)
        assert ops.align_elements(doc, menu.id, ["arrow"], mode) == 1
        aligned = shape.rect
        assert is_aligned(shape.extent, mode, menu.bounds)
        # Its rectangle went along, by as much and one way only.
        shift = (aligned.x - start.x, aligned.y - start.y)
        assert shift == (shape.extent.x - seen.x, shape.extent.y - seen.y) and 0 in shift
        assert (aligned.width, aligned.height) == (width, 100)
        assert doc.undo_stack.count() == 1 and doc.undo_stack.undoText() == ops.ALIGN_LABELS[mode]
        doc.undo_stack.undo()
        assert shape.rect == start
        doc.undo_stack.redo()
        assert shape.rect == aligned

    @pytest.mark.parametrize("rotation", QUARTER_TURNS)
    def test_the_box_of_a_shape_that_stands_against_an_edge_goes_beyond_it(
        self, doc: ProjectDocument, rotation: int
    ) -> None:
        menu_id = main_menu_id(doc)
        shape = arrow(doc, Rect(400, 500, 300, 100), rotation)
        ops.align_elements(doc, menu_id, ["arrow"], "left")
        assert (shape.extent, shape.rect) == (Rect(0, 400, 100, 300), Rect(-100, 500, 300, 100))
        ops.align_elements(doc, menu_id, ["arrow"], "bottom")
        assert (shape.extent, shape.rect) == (Rect(0, 780, 100, 300), Rect(-100, 880, 300, 100))
        ops.align_elements(doc, menu_id, ["arrow"], "hcenter")
        assert (shape.extent, shape.rect) == (Rect(910, 780, 100, 300), Rect(810, 880, 300, 100))

    @pytest.mark.parametrize("mode", MODES)
    @pytest.mark.parametrize("width", WIDTHS)
    @pytest.mark.parametrize("rotation", [*QUARTER_TURNS, *OTHER_ANGLES])
    def test_a_selection_is_aligned_on_the_box_around_its_extents(
        self, doc: ProjectDocument, rotation: int, width: int, mode: AlignMode
    ) -> None:
        menu = doc.require_menu(main_menu_id(doc))
        others = [
            ShapeElement(id="wide", rect=Rect(520, 300, 400, 60)),
            ShapeElement(id="small", rect=Rect(700, 800, 80, 80)),
        ]
        menu.elements += others
        chosen = [arrow(doc, Rect(400, 500, width, 100), rotation), *others]
        before = [element.rect for element in chosen]
        around = enclosing(element.extent for element in chosen)
        moved = ops.align_elements(doc, menu.id, ["arrow", "wide", "small"], mode)
        after = [element.rect for element in chosen]
        assert all(is_aligned(element.extent, mode, around) for element in chosen)
        assert around.contains(enclosing(element.extent for element in chosen))
        assert moved == sum(now != was for now, was in zip(after, before, strict=True)) >= 2
        assert doc.undo_stack.count() == 1
        doc.undo_stack.undo()
        assert [element.rect for element in chosen] == before
        doc.undo_stack.redo()
        assert [element.rect for element in chosen] == after

    @pytest.mark.parametrize("rotation", QUARTER_TURNS)
    def test_a_locked_shape_that_stands_is_a_reference_where_it_is_seen(
        self, doc: ProjectDocument, rotation: int
    ) -> None:
        """The arrow stands from 500 to 600 across and from 400 to 700 down, in a box that lies
        from 400 to 700 across and from 500 to 600 down.
        """
        menu = doc.require_menu(main_menu_id(doc))
        wide = ShapeElement(id="wide", rect=Rect(620, 450, 400, 60))
        menu.elements.append(wide)
        shape = arrow(doc, Rect(400, 500, 300, 100), rotation)
        shape.locked = True
        for mode, corner in (("left", (500, 450)), ("top", (500, 400)), ("bottom", (500, 640))):
            assert ops.align_elements(doc, menu.id, ["arrow", "wide"], mode) == 1
            assert (wide.rect.x, wide.rect.y) == corner
        assert shape.rect == Rect(400, 500, 300, 100)

    @pytest.mark.parametrize(
        ("rotation", "kept"),
        [
            (90, Rect(-100, 500, 300, 100)),
            (270, Rect(-100, 500, 300, 100)),
            (0, Rect(0, 500, 300, 100)),
            (30, Rect(0, 500, 300, 100)),
            (180, Rect(0, 500, 300, 100)),
        ],
    )
    def test_a_shape_aligned_on_an_element_out_of_the_frame_stays_inside_by_its_extent(
        self, doc: ProjectDocument, rotation: int, kept: Rect
    ) -> None:
        """The reference is a locked element left across the edge, as by a menu made smaller: the
        arrow goes to it as far as the frame lets what is seen of it go.
        """
        menu = doc.require_menu(main_menu_id(doc))
        menu.elements.append(ShapeElement(id="astray", rect=Rect(-60, 300, 200, 100), locked=True))
        shape = arrow(doc, Rect(400, 500, 300, 100), rotation)
        assert ops.align_elements(doc, menu.id, ["arrow", "astray"], "left") == 1
        assert shape.rect == kept and shape.extent.x == 0

    #: Where three squares of 100 pixels are, in a row and in a column: the arrow is spread out
    #: with them, between the first and the second.
    SQUARES: dict[Axis, tuple[tuple[int, int], ...]] = {
        "horizontal": ((100, 200), (900, 200), (1600, 200)),
        "vertical": ((200, 0), (200, 800), (200, 980)),
    }

    @pytest.mark.parametrize("axis", AXES)
    @pytest.mark.parametrize("width", WIDTHS)
    @pytest.mark.parametrize("rotation", [*QUARTER_TURNS, *OTHER_ANGLES])
    def test_distributing_leaves_equal_gaps_between_the_extents(
        self, doc: ProjectDocument, rotation: int, width: int, axis: Axis
    ) -> None:
        menu = doc.require_menu(main_menu_id(doc))
        others = [
            ShapeElement(id=name, rect=Rect(x, y, 100, 100))
            for name, (x, y) in zip("abc", self.SQUARES[axis], strict=True)
        ]
        menu.elements += others
        chosen = [arrow(doc, Rect(400, 500, width, 100), rotation), *others]
        before = [element.rect for element in chosen]
        assert ops.distribute_elements(doc, menu.id, ["arrow", "a", "b", "c"], axis) == 2
        after = [element.rect for element in chosen]
        between = gaps((element.extent for element in chosen), axis)
        assert max(between) - min(between) <= 1 and min(between) > 0  # equal, to the pixel
        assert (after[1], after[3]) == (before[1], before[3])  # the outermost ones stay
        assert doc.undo_stack.count() == 1
        assert doc.undo_stack.undoText() == ops.DISTRIBUTE_LABELS[axis]
        doc.undo_stack.undo()
        assert [element.rect for element in chosen] == before
        doc.undo_stack.redo()
        assert [element.rect for element in chosen] == after

    @pytest.mark.parametrize("rotation", QUARTER_TURNS)
    def test_the_gaps_are_counted_from_where_a_shape_that_stands_is_seen(
        self, doc: ProjectDocument, rotation: int
    ) -> None:
        """Four shapes in a row from 100 to 1700, each 100 pixels wide once the arrow stands:
        1200 pixels of room, 400 between each. Counted from the box of the arrow, 300 wide, the
        gaps would be 333 pixels and those around the arrow that is seen 100 more.
        """
        menu = doc.require_menu(main_menu_id(doc))
        row = [
            ShapeElement(id=name, rect=Rect(x, y, 100, 100))
            for name, (x, y) in zip("abc", self.SQUARES["horizontal"], strict=True)
        ]
        menu.elements += row
        shape = arrow(doc, Rect(400, 500, 300, 100), rotation)
        ops.distribute_elements(doc, menu.id, ["arrow", "a", "b", "c"], "horizontal")
        assert (shape.extent, shape.rect) == (Rect(600, 400, 100, 300), Rect(500, 500, 300, 100))
        assert [element.rect.x for element in row] == [100, 1100, 1600]

    @pytest.mark.parametrize(
        ("lying", "copied"),
        [
            (Rect(1700, 800, 300, 100), Rect(1720, 824, 300, 100)),
            (Rect(1700, 800, 301, 100), Rect(1720, 824, 301, 100)),
        ],
    )
    @pytest.mark.parametrize("rotation", QUARTER_TURNS)
    def test_the_copy_of_a_shape_that_stands_near_an_edge_stands_inside(
        self, doc: ProjectDocument, rotation: int, lying: Rect, copied: Rect
    ) -> None:
        """The arrow stands 20 pixels from the right edge, its box across it: its copy goes
        these 20 pixels to the right, and 24 down.
        """
        menu = doc.require_menu(main_menu_id(doc))
        shape = arrow(doc, lying, rotation)
        assert menu.bounds.contains(shape.extent) and not menu.bounds.contains(lying)
        (new,) = ops.duplicate_elements(doc, menu.id, ["arrow"])
        copy = menu.get_element(new)
        assert isinstance(copy, ShapeElement) and copy.rotation == rotation
        assert copy.rect == copied and copy.extent == shape.extent.moved(20, 24)
        assert menu.bounds.contains(copy.extent) and shape.rect == lying

    @pytest.mark.parametrize("rotation", QUARTER_TURNS)
    def test_the_copy_of_a_shape_that_stands_across_an_edge_is_brought_inside(
        self, doc: ProjectDocument, rotation: int
    ) -> None:
        """Turned in the editor near the top of the menu, the arrow goes 90 pixels beyond it, its
        box inside. Its copy is where it is wholly seen; the arrow itself stays.
        """
        menu = doc.require_menu(main_menu_id(doc))
        shape = arrow(doc, Rect(100, 10, 300, 100), rotation)
        assert shape.extent == Rect(200, -90, 100, 300)
        (new,) = ops.duplicate_elements(doc, menu.id, ["arrow"])
        copy = menu.get_element(new)
        assert copy is not None and copy.extent == Rect(224, 0, 100, 300)
        assert (copy.rect, shape.rect) == (Rect(124, 100, 300, 100), Rect(100, 10, 300, 100))

    @pytest.mark.parametrize("width", WIDTHS)
    @pytest.mark.parametrize("rotation", OTHER_ANGLES)
    def test_at_any_other_angle_a_copy_is_kept_inside_by_its_own_box(
        self, doc: ProjectDocument, rotation: int, width: int
    ) -> None:
        menu = doc.require_menu(main_menu_id(doc))
        arrow(doc, Rect(1600, 800, width, 100), rotation)
        (new,) = ops.duplicate_elements(doc, menu.id, ["arrow"])
        copy = menu.get_element(new)
        assert copy is not None and copy.rect == Rect(1920 - width, 824, width, 100)

    @pytest.mark.parametrize("width", WIDTHS)
    @pytest.mark.parametrize("rotation", QUARTER_TURNS)
    def test_a_shape_that_stands_against_an_edge_is_pasted_where_it_was(
        self, doc: ProjectDocument, rotation: int, width: int
    ) -> None:
        """Copied where it stood against the right edge, its box across it, and pasted into
        another menu: it stands against the edge there too. Pasted again, it cannot go further
        right and goes a step down.
        """
        chapters = doc.project.menus[1]
        lying = Rect(1720, 800, width, 100)
        copied = ShapeElement(shape=ShapeKind.ARROW, rect=lying, rotation=rotation)
        (first,) = ops.paste_elements(doc, chapters.id, [copied])
        pasted = doc.require_element(chapters.id, first)
        assert pasted.rect == lying and pasted.extent.right == chapters.bounds.right
        (second,) = ops.paste_elements(doc, chapters.id, [copied])
        assert doc.require_element(chapters.id, second).rect == lying.moved(0, ops.PASTE_STEP)

    @pytest.mark.parametrize("width", WIDTHS)
    @pytest.mark.parametrize("rotation", [*QUARTER_TURNS, *OTHER_ANGLES])
    def test_a_pasted_shape_is_brought_into_the_frame_by_its_extent(
        self, doc: ProjectDocument, rotation: int, width: int
    ) -> None:
        """From beyond the bottom right corner of the menu: what stands comes back into that
        corner, its box across the right edge and 100 pixels above the bottom one; a shape turned
        otherwise comes back by its box.
        """
        chapters = doc.project.menus[1]
        far = ShapeElement(
            shape=ShapeKind.ARROW, rect=Rect(3000, 2000, width, 100), rotation=rotation
        )
        (new,) = ops.paste_elements(doc, chapters.id, [far])
        pasted = doc.require_element(chapters.id, new)
        if rotation in QUARTER_TURNS:
            assert pasted.rect == Rect(1720, 880, width, 100)
            assert pasted.extent == Rect(1820, 1080 - width, 100, width)
        else:
            assert pasted.rect == pasted.extent == Rect(1920 - width, 980, width, 100)

    @pytest.mark.parametrize("rotation", QUARTER_TURNS)
    def test_a_paste_moves_a_step_when_it_lands_where_another_element_is_seen(
        self, doc: ProjectDocument, rotation: int
    ) -> None:
        """The arrow that stands exactly where a text is moves a step; the one whose box, which
        lies, is that of a shape which lies too is not seen where that shape is: it stays.
        """
        chapters = doc.project.menus[1]
        chapters.elements.append(TextElement(id="text", rect=Rect(500, 400, 100, 300)))
        chapters.elements.append(ShapeElement(id="lying", rect=Rect(900, 500, 300, 100)))
        on_the_text = ShapeElement(
            shape=ShapeKind.ARROW, rect=Rect(400, 500, 300, 100), rotation=rotation
        )
        (new,) = ops.paste_elements(doc, chapters.id, [on_the_text])
        assert doc.require_element(chapters.id, new).rect == Rect(424, 524, 300, 100)
        in_the_same_box = ShapeElement(
            shape=ShapeKind.ARROW, rect=Rect(900, 500, 300, 100), rotation=rotation
        )
        (new,) = ops.paste_elements(doc, chapters.id, [in_the_same_box])
        assert doc.require_element(chapters.id, new).rect == Rect(900, 500, 300, 100)

    #: Bands wider than the menu is high, down to the one that is as wide as the menu: each one
    #: lies inside the frame and, turned a quarter turn, fills a box taller than the menu.
    BANDS = (Rect(210, 490, 1500, 100), Rect(210, 480, 1700, 120), Rect(0, 0, 1920, 220))

    #: What the editor does to a band, by name: the arrow keys, the alignments on the menu and
    #: "Duplicate".
    MOVES: dict[str, Callable[[ProjectDocument, str], object]] = {
        "right": lambda doc, menu_id: ops.nudge_elements(doc, menu_id, ["band"], 1, 0),
        "left": lambda doc, menu_id: ops.nudge_elements(doc, menu_id, ["band"], -1, 0),
        "down": lambda doc, menu_id: ops.nudge_elements(doc, menu_id, ["band"], 0, 1),
        "up": lambda doc, menu_id: ops.nudge_elements(doc, menu_id, ["band"], 0, -1),
        **{
            f"align-{mode}": partial(ops.align_elements, element_ids=["band"], mode=mode)
            for mode in MODES
        },
        "duplicate": lambda doc, menu_id: ops.duplicate_elements(doc, menu_id, ["band"]),
    }

    @pytest.mark.parametrize("move", list(MOVES))
    @pytest.mark.parametrize("rotation", QUARTER_TURNS)
    @pytest.mark.parametrize("box", BANDS, ids=["1500x100", "1700x120", "1920x220"])
    def test_moving_a_standing_band_taller_than_the_menu_never_puts_it_out_of_the_frame(
        self, doc: ProjectDocument, box: Rect, rotation: int, move: str
    ) -> None:
        """No place holds what such a band fills: a move puts the top of it at the top of the
        menu, and its own box may then lie across an edge. The check of the project accepts it
        where the editor puts it, and its copy as well.
        """
        menu = doc.require_menu(main_menu_id(doc))
        band = ShapeElement(id="band", rect=box, rotation=rotation)
        menu.elements.append(band)
        assert menu.bounds.contains(box) and band.extent.height > menu.bounds.height

        def out_of_the_frame() -> list[str | None]:
            issues = validate_project(doc.project)
            return [issue.element_id for issue in issues if issue.code == "element.outside"]

        assert out_of_the_frame() == []
        self.MOVES[move](doc, menu.id)
        assert out_of_the_frame() == []
        doc.undo_stack.undo()
        assert band.rect == box and out_of_the_frame() == []

    def test_a_pillar_turned_since_it_stood_in_the_menu_is_aligned_and_stays_in_the_frame(
        self, doc: ProjectDocument
    ) -> None:
        """A pillar of 300 × 1500 that an earlier version made standing: turned a quarter turn, it
        fills a box inside the menu, and its own box goes 200 pixels above the menu and 220 below.
        Turned to 45 degrees it is placed by that box, which no place of the menu holds: "Align
        left" puts it at the left and at the top, where the menu cuts it, and the check of the
        project accepts it at each step.
        """
        menu = doc.require_menu(main_menu_id(doc))
        pillar = ShapeElement(id="band", rect=Rect(810, -200, 300, 1500), rotation=90)
        menu.elements.append(pillar)
        assert pillar.extent == Rect(210, 400, 1500, 300) and out_of_the_frame(doc) == []

        doc.undo_stack.push(
            SetFieldCommand.for_element(doc, menu.id, "band", "rotation", 45, "Rotation")
        )
        assert pillar.extent == pillar.rect == Rect(810, -200, 300, 1500)
        assert out_of_the_frame(doc) == []
        assert ops.align_elements(doc, menu.id, ["band"], "left") == 1
        assert pillar.rect == Rect(0, 0, 300, 1500)
        assert out_of_the_frame(doc) == []
        doc.undo_stack.undo()
        doc.undo_stack.undo()
        assert (pillar.rect, pillar.rotation) == (Rect(810, -200, 300, 1500), 90)
        assert out_of_the_frame(doc) == []

    #: Shapes that go beyond the menu, where they are cut, by name: the box and the angle of
    #: each. A pillar and an arrow that stood inside the menu when an earlier version made them,
    #: turned since by another angle; an arrow turned a quarter turn in the editor near the top
    #: of the menu; a band that stands from the top of the menu, taller than it; a block that
    #: was dragged across a corner.
    BEYOND: dict[str, tuple[Rect, int]] = {
        "pillar": (Rect(810, -200, 300, 1500), 45),
        "arrow-at-91": (Rect(-370, 470, 800, 60), 91),
        "arrow-near-the-top": (Rect(100, 10, 300, 100), 90),
        "band-at-the-left-edge": (Rect(-700, 700, 1500, 100), 270),
        "block-across-a-corner": (Rect(1800, 1000, 400, 300), 0),
    }

    @pytest.mark.parametrize("move", list(MOVES))
    @pytest.mark.parametrize("name", list(BEYOND))
    def test_moving_a_shape_that_goes_beyond_the_menu_never_puts_it_out_of_the_frame(
        self, doc: ProjectDocument, name: str, move: str
    ) -> None:
        """Whatever the editor does to it, and to its copy: a move brings one of its two boxes
        into the menu as far as it fits, and never leaves it without a pixel there.
        """
        menu = doc.require_menu(main_menu_id(doc))
        box, rotation = self.BEYOND[name]
        shape = ShapeElement(id="band", rect=box, rotation=rotation)
        menu.elements.append(shape)
        assert not (menu.bounds.contains(box) and menu.bounds.contains(shape.extent))
        assert out_of_the_frame(doc) == []
        self.MOVES[move](doc, menu.id)
        assert out_of_the_frame(doc) == []
        doc.undo_stack.undo()
        assert shape.rect == box and out_of_the_frame(doc) == []


class TestNavigationOps:
    def test_auto_navigation_is_one_step_and_idempotent(self, doc: ProjectDocument) -> None:
        menu_id = main_menu_id(doc)
        menu = doc.require_menu(menu_id)
        for button in menu.buttons():
            button.navigation = Navigation()
        assert ops.apply_auto_navigation(doc, menu_id) == 3
        assert doc.undo_stack.count() == 1
        scenes = menu.get_button("btn-scenes")
        assert scenes is not None
        assert (scenes.navigation.up, scenes.navigation.down) == ("btn-play", "btn-extras")
        assert ops.apply_auto_navigation(doc, menu_id) == 0  # already up to date
        doc.undo_stack.undo()
        assert all(not b.navigation.targets() for b in menu.buttons())

    def test_set_default_button(self, doc: ProjectDocument) -> None:
        menu_id = main_menu_id(doc)
        ops.set_default_button(doc, menu_id, "btn-extras")
        assert doc.require_menu(menu_id).default_button_id == "btn-extras"
        doc.undo_stack.undo()
        assert doc.require_menu(menu_id).default_button_id == "btn-play"


class TestMenusAndTitles:
    def test_add_and_remove_menu_with_undo(self, doc: ProjectDocument) -> None:
        added: list[str] = []
        removed: list[str] = []
        doc.menuAdded.connect(added.append)
        doc.menuRemoved.connect(removed.append)
        new_id = ops.add_menu(doc, "Extras")
        assert doc.project.get_menu(new_id) is not None and added == [new_id]
        doc.undo_stack.undo()
        assert doc.project.get_menu(new_id) is None and removed == [new_id]

    def test_removing_the_top_menu_elects_another_and_undo_restores(
        self, doc: ProjectDocument
    ) -> None:
        top = doc.project.top_menu_id
        assert top == doc.project.menus[0].id
        ops.delete_menu(doc, top)
        assert doc.project.top_menu_id == doc.project.menus[0].id != top
        doc.undo_stack.undo()
        assert doc.project.top_menu_id == top
        assert doc.project.menus[0].id == top  # reinserted in its place

    def test_first_menu_added_to_empty_project_becomes_main_and_undo_clears(
        self, qapp: object
    ) -> None:
        empty = ProjectDocument(Project())
        menu_id = ops.add_menu(empty)
        assert empty.project.top_menu_id == menu_id
        empty.undo_stack.undo()
        assert empty.project.top_menu_id is None and not empty.project.menus

    def test_add_and_delete_title(self, doc: ProjectDocument) -> None:
        count = len(doc.project.titles)
        title_id = ops.add_title(doc, Path("C:/videos/mon film.mkv"))
        assert len(doc.project.titles) == count + 1
        assert doc.require_title(title_id).name == "mon film"
        ops.delete_title(doc, title_id)
        assert len(doc.project.titles) == count
        doc.undo_stack.undo()
        assert doc.project.get_title(title_id) is not None


class TestDuplicateMenu:
    """``duplicate_menu``: a copy right after its menu, in one undo step, which changes neither
    the main menu nor what the disc does.
    """

    def test_the_copy_comes_right_after_its_menu_with_the_next_free_number(
        self, doc: ProjectDocument
    ) -> None:
        main, chapters = doc.project.menus
        added: list[str] = []
        doc.menuAdded.connect(added.append)
        copy_id = ops.duplicate_menu(doc, main.id)
        assert added == [copy_id]
        assert [m.id for m in doc.project.menus] == [main.id, copy_id, chapters.id]
        assert doc.require_menu(copy_id).name == f"{main.name} (2)"
        # a copy of the copy, then another of the menu itself: the numbers go on
        again = ops.duplicate_menu(doc, copy_id)
        third = ops.duplicate_menu(doc, main.id)
        assert [m.name for m in doc.project.menus] == [
            main.name,
            f"{main.name} (4)",
            f"{main.name} (2)",
            f"{main.name} (3)",
            chapters.name,
        ]
        assert [m.id for m in doc.project.menus] == [
            main.id,
            third,
            copy_id,
            again,
            chapters.id,
        ]

    def test_one_undo_step_which_undoes_all_of_it(self, doc: ProjectDocument) -> None:
        before = to_jsonable(doc.project)
        steps = doc.undo_stack.count()
        copy_id = ops.duplicate_menu(doc, main_menu_id(doc))
        assert doc.undo_stack.count() == steps + 1
        assert doc.undo_stack.undoText() == "Dupliquer le menu"
        after = to_jsonable(doc.project)
        doc.undo_stack.undo()
        assert to_jsonable(doc.project) == before and doc.project.get_menu(copy_id) is None
        doc.undo_stack.redo()
        assert to_jsonable(doc.project) == after
        doc.undo_stack.undo()
        assert to_jsonable(doc.project) == before

    def test_the_copy_has_identifiers_and_groups_of_its_own(self, doc: ProjectDocument) -> None:
        main = doc.project.menus[0]
        for element in main.elements:
            if element.id in ("btn-play", "btn-scenes"):
                element.group_id = "buttons"
        clone = doc.require_menu(ops.duplicate_menu(doc, main.id))
        ids = {e.id for menu in (main, clone) for e in menu.elements}
        assert len(ids) == len(main.elements) + len(clone.elements)
        groups = {e.group_id for e in clone.elements if e.group_id is not None}
        assert len(groups) == 1 and groups != {"buttons"}
        assert [e.rect for e in clone.elements] == [e.rect for e in main.elements]
        play, scenes, extras = clone.buttons()
        assert play.navigation == Navigation(down=scenes.id)
        assert scenes.navigation == Navigation(up=play.id, down=extras.id)
        assert clone.default_button_id == play.id

    def test_a_button_that_jumps_to_its_menu_jumps_to_the_copy(
        self, doc: ProjectDocument, sample_media: Path
    ) -> None:
        main, chapters = doc.project.menus
        back = Button(
            id="btn-top",
            label="Retour",
            rect=Rect(800, 700, 300, 80),
            actions=[Action(kind=ActionKind.JUMP_MENU)],  # the main menu
        )
        again = Button(
            id="btn-again",
            label="Encore",
            rect=Rect(800, 800, 300, 80),
            actions=[Action(kind=ActionKind.JUMP_MENU, menu_id=chapters.id)],
        )
        chapters.elements += [back, again]
        doc.project.first_play = Action(kind=ActionKind.JUMP_MENU, menu_id=chapters.id)
        clone = doc.require_menu(ops.duplicate_menu(doc, chapters.id))
        jumps = [b.actions[0].menu_id for b in clone.buttons()[-2:]]
        assert jumps == [None, clone.id]
        assert again.actions[0].menu_id == chapters.id
        assert doc.project.first_play.menu_id == chapters.id  # the disc starts as before
        # the disc still compiles: the main menu first, then the chapters and their copy
        plan = compile_project(doc.project)
        assert [menu.source_id for menu in plan.menus] == [main.id, chapters.id, clone.id]
        assert plan.menus[2].buttons[-1].jump == Destination.to_menu(3)
        assert plan.menus[2].buttons[-2].jump == Destination.to_menu(1)
        assert plan.first_play == Destination.to_menu(2)

    @pytest.mark.parametrize("unnamed", [None, "gone"])
    @pytest.mark.parametrize("copied", [0, 1])
    def test_the_main_menu_stays_the_one_it_was(
        self, doc: ProjectDocument, unnamed: str | None, copied: int
    ) -> None:
        """While no menu is named (or the one named is gone), the main menu is the first one, and
        adding a menu would make it the main one.
        """
        main = doc.project.menus[0]
        doc.project.top_menu_id = unnamed
        ops.duplicate_menu(doc, doc.project.menus[copied].id)
        assert doc.project.main_menu() is main and doc.project.top_menu_id == main.id
        doc.undo_stack.undo()
        assert doc.project.top_menu_id == unnamed

    def test_the_colors_of_an_older_project_of_a_template_are_recorded(self, qapp: object) -> None:
        """A project made from a template by a version that recorded no colors: they are found
        by comparing the menus with the template, which a copy would make impossible. In this
        template, a copy whose colors were not recorded would take other ones in one variant.
        """
        project = build_template("sport")
        project.coloring = None
        doc = ProjectDocument(project)
        before = to_jsonable(project)
        source = project.menus[0]
        copy_id = ops.duplicate_menu(doc, source.id)

        def painted(menu_id: str) -> list[tuple[str, str]]:
            return [(u.field, u.color) for u in color_uses(project) if u.menu_id == menu_id]

        coloring = project.coloring
        assert coloring is not None
        for variant in coloring.variants:
            assert project.coloring is not None
            changes, after = use_variant(project, project.coloring, variant)
            ops.recolor(doc, changes, after)
            assert painted(copy_id) == painted(source.id)
        while doc.undo_stack.canUndo():
            doc.undo_stack.undo()
        assert to_jsonable(project) == before


class TestMoveMenu:
    """``move_menu``: a menu at another place of the list, in one undo step, which changes
    neither the main menu nor where the buttons lead.
    """

    @pytest.fixture
    def three(self, doc: ProjectDocument) -> list[str]:
        """The sample project with a third menu, "Scènes", after its two."""
        ops.add_menu(doc, "Scènes")
        return [menu.id for menu in doc.project.menus]

    def test_the_menu_goes_to_its_place_and_the_others_close_up(
        self, doc: ProjectDocument, three: list[str]
    ) -> None:
        main, chapters, scenes = three
        changed: list[bool] = []
        doc.projectChanged.connect(lambda: changed.append(True))

        def order() -> list[str]:
            return [menu.id for menu in doc.project.menus]

        assert ops.move_menu(doc, scenes, 0) and order() == [scenes, main, chapters]
        assert ops.move_menu(doc, scenes, 1) and order() == [main, scenes, chapters]
        assert ops.move_menu(doc, main, 10) and order() == [scenes, chapters, main]  # the end
        assert ops.move_menu(doc, main, -3) and order() == [main, scenes, chapters]  # the start
        assert len(changed) == 4

    def test_one_undo_step_which_puts_it_back(self, doc: ProjectDocument, three: list[str]) -> None:
        before = to_jsonable(doc.project)
        steps = doc.undo_stack.count()
        assert ops.move_menu(doc, three[2], 0)
        assert doc.undo_stack.count() == steps + 1
        assert doc.undo_stack.undoText() == "Déplacer le menu"
        after = to_jsonable(doc.project)
        doc.undo_stack.undo()
        assert to_jsonable(doc.project) == before
        doc.undo_stack.redo()
        assert to_jsonable(doc.project) == after
        doc.undo_stack.undo()
        assert to_jsonable(doc.project) == before

    @pytest.mark.parametrize(("moved", "index"), [(0, 0), (0, -1), (2, 2), (2, 7), (1, 1)])
    def test_a_menu_that_is_there_already_is_no_step(
        self, doc: ProjectDocument, three: list[str], moved: int, index: int
    ) -> None:
        before, steps = to_jsonable(doc.project), doc.undo_stack.count()
        assert not ops.move_menu(doc, three[moved], index)
        assert doc.undo_stack.count() == steps and to_jsonable(doc.project) == before

    @pytest.mark.parametrize("unnamed", [None, "gone"])
    @pytest.mark.parametrize(("moved", "index"), [(0, 2), (1, 0)])
    def test_the_main_menu_stays_the_one_it_was(
        self,
        doc: ProjectDocument,
        three: list[str],
        unnamed: str | None,
        moved: int,
        index: int,
    ) -> None:
        """While no menu is named (or the one named is gone), the main menu is the first one, and
        another order would make another menu the main one.
        """
        main = doc.project.menus[0]
        doc.project.top_menu_id = unnamed
        assert ops.move_menu(doc, three[moved], index)
        assert doc.project.main_menu() is main and doc.project.top_menu_id == main.id
        doc.undo_stack.undo()
        assert doc.project.top_menu_id == unnamed

    def test_the_disc_numbers_the_other_menus_in_their_new_order(
        self, doc: ProjectDocument, sample_media: Path
    ) -> None:
        """The main menu first, whatever its place, then the others as they are listed; the
        buttons lead where they did.
        """
        main, chapters = (menu.id for menu in doc.project.menus)
        copied = ops.duplicate_menu(doc, chapters)
        jump = compile_project(doc.project).menus[0].buttons[1].jump
        assert jump == Destination.to_menu(2)  # "Chapitres"
        assert ops.move_menu(doc, copied, 0)
        plan = compile_project(doc.project)
        assert [menu.source_id for menu in plan.menus] == [main, copied, chapters]
        assert plan.menus[0].buttons[1].jump == Destination.to_menu(3)  # still "Chapitres"
        assert plan.first_play == Destination.to_menu(1)

    def test_the_colors_of_an_older_project_of_a_template_are_recorded(self, qapp: object) -> None:
        """A project made from a template by a version that recorded no colors: they are found
        by comparing its menus with the template, in the order of the template.
        """
        project = build_template("movie-bonuses")
        project.coloring = None
        found = infer_coloring(project)
        assert found is not None
        doc = ProjectDocument(project)
        before = to_jsonable(project)
        assert ops.move_menu(doc, project.menus[2].id, 0)
        assert project.coloring == found
        assert infer_coloring(project) is None  # they could not be found any more
        doc.undo_stack.undo()
        assert to_jsonable(project) == before

    def test_a_menu_that_is_gone_is_refused(self, doc: ProjectDocument) -> None:
        with pytest.raises(KeyError):
            ops.move_menu(doc, "gone", 0)


class TestTheStartOfTheDisc:
    """``set_disc_start``: the disc starts by playing a title, or on its main menu again."""

    @pytest.fixture
    def film(self, doc: ProjectDocument) -> Title:
        return doc.project.titles[0]

    def test_a_title_starts_the_disc_in_one_undo_step(
        self, doc: ProjectDocument, film: Title
    ) -> None:
        steps = doc.undo_stack.count()
        ops.set_disc_start(doc, film.id, True)
        assert doc.project.first_play == title_start(film.id)
        assert doc.undo_stack.count() == steps + 1
        assert doc.undo_stack.undoText() == "Lancement du disque"
        doc.undo_stack.undo()
        assert doc.project.first_play == main_menu_start()
        doc.undo_stack.redo()
        assert doc.project.first_play == title_start(film.id)

    def test_the_title_gives_the_start_back_to_the_main_menu_in_one_undo_step(
        self, doc: ProjectDocument, film: Title
    ) -> None:
        doc.project.first_play = title_start(film.id)
        steps = doc.undo_stack.count()
        ops.set_disc_start(doc, film.id, False)
        assert doc.project.first_play == main_menu_start()
        assert doc.undo_stack.count() == steps + 1
        doc.undo_stack.undo()
        assert doc.project.first_play == title_start(film.id)

    @pytest.mark.parametrize("start", ["usual", "the other title", "a menu", "a chapter"])
    def test_a_title_takes_the_start_whoever_had_it(
        self, doc: ProjectDocument, film: Title, start: str
    ) -> None:
        bonus = doc.project.titles[1]
        doc.project.first_play = {
            "usual": main_menu_start(),
            "the other title": title_start(bonus.id),
            "a menu": Action(kind=ActionKind.JUMP_MENU, menu_id=doc.project.menus[1].id),
            "a chapter": Action(kind=ActionKind.PLAY_CHAPTER, title_id=film.id, chapter_number=2),
        }[start]
        ops.set_disc_start(doc, film.id, True)
        assert doc.project.first_play == title_start(film.id)

    @pytest.mark.parametrize("start", ["usual", "the other title", "a menu", "nothing"])
    def test_a_title_does_not_take_back_a_start_that_is_not_its_own(
        self, doc: ProjectDocument, film: Title, start: str
    ) -> None:
        bonus = doc.project.titles[1]
        doc.project.first_play = {
            "usual": main_menu_start(),
            "the other title": title_start(bonus.id),
            "a menu": Action(kind=ActionKind.JUMP_MENU, menu_id=doc.project.menus[1].id),
            "nothing": Action(kind=ActionKind.NONE),
        }[start]
        before = doc.project.first_play
        steps = doc.undo_stack.count()
        ops.set_disc_start(doc, film.id, False)
        assert doc.project.first_play == before
        assert doc.undo_stack.count() == steps and not doc.is_modified

    def test_a_start_from_a_chapter_goes_back_to_the_main_menu_with_the_title(
        self, doc: ProjectDocument, film: Title
    ) -> None:
        doc.project.first_play = Action(
            kind=ActionKind.PLAY_CHAPTER, title_id=film.id, chapter_number=2
        )
        ops.set_disc_start(doc, film.id, False)
        assert doc.project.first_play == main_menu_start()

    def test_the_start_that_the_title_has_already_is_not_an_undo_step(
        self, doc: ProjectDocument, film: Title
    ) -> None:
        doc.project.first_play = title_start(film.id)
        steps = doc.undo_stack.count()
        ops.set_disc_start(doc, film.id, True)
        assert doc.undo_stack.count() == steps and not doc.is_modified

    def test_it_signals_a_change_of_the_project_and_of_no_title(
        self, doc: ProjectDocument, film: Title
    ) -> None:
        project_changes: list[bool] = []
        title_changes: list[str] = []
        doc.projectChanged.connect(lambda: project_changes.append(True))
        doc.titleChanged.connect(title_changes.append)
        ops.set_disc_start(doc, film.id, True)
        assert project_changes == [True] and title_changes == []


class TestDeletingWhatStartsTheDisc:
    """A disc that starts with a title or on a menu that is deleted starts on its main menu: the
    project never names what is gone (it could not be compiled), and undo gives the start back.
    """

    @pytest.fixture
    def film(self, doc: ProjectDocument) -> Title:
        return doc.project.titles[0]

    def test_a_deleted_title_that_started_the_disc_leaves_it_on_the_main_menu(
        self, doc: ProjectDocument, film: Title
    ) -> None:
        doc.project.first_play = title_start(film.id)
        ops.delete_title(doc, film.id)
        assert doc.project.first_play == main_menu_start()
        assert start_issues(doc) == []

    def test_undo_gives_back_the_title_and_its_start_in_the_same_step(
        self, doc: ProjectDocument, film: Title
    ) -> None:
        doc.project.first_play = title_start(film.id)
        steps = doc.undo_stack.count()
        ops.delete_title(doc, film.id)
        assert doc.undo_stack.count() == steps + 1
        assert doc.undo_stack.undoText() == "Supprimer le titre"
        doc.undo_stack.undo()
        assert doc.project.get_title(film.id) is film
        assert doc.project.first_play == title_start(film.id)
        doc.undo_stack.redo()
        assert doc.project.get_title(film.id) is None
        assert doc.project.first_play == main_menu_start()
        doc.undo_stack.undo()
        assert doc.project.first_play == title_start(film.id)

    def test_a_start_from_a_chapter_comes_back_as_it_was(
        self, doc: ProjectDocument, film: Title
    ) -> None:
        doc.project.first_play = Action(
            kind=ActionKind.PLAY_CHAPTER, title_id=film.id, chapter_number=2
        )
        ops.delete_title(doc, film.id)
        assert doc.project.first_play == main_menu_start()
        doc.undo_stack.undo()
        assert doc.project.first_play == Action(
            kind=ActionKind.PLAY_CHAPTER, title_id=film.id, chapter_number=2
        )

    def test_no_signal_is_sent_while_the_start_names_a_title_that_is_gone(
        self, doc: ProjectDocument, film: Title
    ) -> None:
        doc.project.first_play = title_start(film.id)
        dangling: list[str] = []

        project = doc.project

        def look(*_args: object) -> None:
            start = project.first_play
            if start.kind is ActionKind.JUMP_TITLE and project.get_title(start.title_id) is None:
                dangling.append(str(start.title_id))

        for signal in (doc.titleRemoved, doc.titleAdded, doc.projectChanged):
            signal.connect(look)
        ops.delete_title(doc, film.id)
        doc.undo_stack.undo()
        doc.undo_stack.redo()
        doc.undo_stack.undo()
        assert dangling == []

    def test_another_title_that_is_deleted_leaves_the_start_alone(
        self, doc: ProjectDocument, film: Title
    ) -> None:
        bonus = doc.project.titles[1]
        doc.project.first_play = title_start(film.id)
        changed: list[bool] = []
        doc.projectChanged.connect(lambda: changed.append(True))
        ops.delete_title(doc, bonus.id)
        doc.undo_stack.undo()
        assert doc.project.first_play == title_start(film.id)
        assert changed == []

    def test_the_usual_start_stays_when_a_title_is_deleted(
        self, doc: ProjectDocument, film: Title
    ) -> None:
        changed: list[bool] = []
        doc.projectChanged.connect(lambda: changed.append(True))
        ops.delete_title(doc, film.id)
        doc.undo_stack.undo()
        assert doc.project.first_play == main_menu_start()
        assert changed == []

    def test_a_deleted_menu_that_started_the_disc_leaves_it_on_the_main_menu(
        self, doc: ProjectDocument
    ) -> None:
        chapters = doc.project.menus[1]
        doc.project.first_play = Action(kind=ActionKind.JUMP_MENU, menu_id=chapters.id)
        steps = doc.undo_stack.count()
        ops.delete_menu(doc, chapters.id)
        assert doc.undo_stack.count() == steps + 1
        assert doc.project.first_play == main_menu_start()
        assert start_issues(doc) == []
        doc.undo_stack.undo()
        assert doc.project.get_menu(chapters.id) is chapters
        assert doc.project.first_play == Action(kind=ActionKind.JUMP_MENU, menu_id=chapters.id)
        doc.undo_stack.redo()
        assert doc.project.first_play == main_menu_start()

    def test_a_start_that_names_the_main_menu_goes_to_the_one_that_replaces_it(
        self, doc: ProjectDocument
    ) -> None:
        main, chapters = doc.project.menus
        doc.project.first_play = Action(kind=ActionKind.JUMP_MENU, menu_id=main.id)
        ops.delete_menu(doc, main.id)
        assert doc.project.top_menu_id == chapters.id
        assert doc.project.first_play == main_menu_start()
        assert start_issues(doc) == []
        doc.undo_stack.undo()
        assert doc.project.top_menu_id == main.id
        assert doc.project.first_play == Action(kind=ActionKind.JUMP_MENU, menu_id=main.id)

    def test_no_signal_is_sent_while_the_start_names_a_menu_that_is_gone(
        self, doc: ProjectDocument
    ) -> None:
        chapters = doc.project.menus[1]
        doc.project.first_play = Action(kind=ActionKind.JUMP_MENU, menu_id=chapters.id)
        dangling: list[str] = []

        project = doc.project

        def look(*_args: object) -> None:
            start = project.first_play
            if (
                start.kind is ActionKind.JUMP_MENU
                and start.menu_id is not None
                and project.get_menu(start.menu_id) is None
            ):
                dangling.append(start.menu_id)

        for signal in (doc.menuRemoved, doc.menuAdded, doc.projectChanged):
            signal.connect(look)
        ops.delete_menu(doc, chapters.id)
        doc.undo_stack.undo()
        doc.undo_stack.redo()
        doc.undo_stack.undo()
        assert dangling == []

    def test_another_menu_that_is_deleted_leaves_the_start_alone(
        self, doc: ProjectDocument, film: Title
    ) -> None:
        doc.project.first_play = title_start(film.id)
        ops.delete_menu(doc, doc.project.menus[1].id)
        doc.undo_stack.undo()
        assert doc.project.first_play == title_start(film.id)


class TestRemovingTheEmptySlotThatStartsTheDisc:
    """Removing the empty slots moves the start of the disc from a slot to where the slot went on,
    in the same undo step; the repair of a deleted title, which only knows the main menu, comes
    after and finds nothing left to repair.
    """

    @pytest.mark.parametrize("goes_on_to", ["a title", "a menu", "a chapter"])
    def test_the_start_goes_where_the_slot_went_on(
        self, doc: ProjectDocument, goes_on_to: str
    ) -> None:
        film = doc.project.titles[0]
        chapters = doc.project.menus[1]
        end = {
            "a title": title_start(film.id),
            "a menu": Action(kind=ActionKind.JUMP_MENU, menu_id=chapters.id),
            "a chapter": Action(kind=ActionKind.PLAY_CHAPTER, title_id=film.id, chapter_number=2),
        }[goes_on_to]
        intro = Title(name="Intro", end_action=end)  # no video yet: an empty slot
        doc.project.add_title(intro, 0)
        doc.project.first_play = title_start(intro.id)
        steps = doc.undo_stack.count()
        removal = ops.remove_empty_slots(doc)
        assert removal.titles == [intro.id]
        assert doc.project.first_play == end
        assert start_issues(doc) == []
        assert doc.undo_stack.count() == steps + 1
        doc.undo_stack.undo()
        assert doc.project.get_title(intro.id) is intro
        assert doc.project.first_play == title_start(intro.id)
        doc.undo_stack.redo()
        assert doc.project.first_play == end

    def test_a_slot_that_ends_on_a_stop_leaves_the_disc_on_the_main_menu(
        self, doc: ProjectDocument
    ) -> None:
        intro = Title(name="Intro", end_action=Action(kind=ActionKind.NONE))
        doc.project.add_title(intro, 0)
        doc.project.first_play = title_start(intro.id)
        ops.remove_empty_slots(doc)
        assert doc.project.first_play == main_menu_start()
        doc.undo_stack.undo()
        assert doc.project.first_play == title_start(intro.id)


def test_removing_the_empty_slots_keeps_a_button_that_chooses_a_track(
    doc: ProjectDocument,
) -> None:
    empty = Title(name="Making of")
    doc.project.add_title(empty)
    extras = ops.add_menu(doc, "Extras")
    video = Button(actions=[Action(kind=ActionKind.JUMP_TITLE, title_id=empty.id)])
    doc.require_menu(extras).elements.append(video)
    track = Action(kind=ActionKind.SET_AUDIO, stream_number=1)
    button = require_button(doc, main_menu_id(doc), "btn-scenes")
    button.actions = [track, Action(kind=ActionKind.JUMP_MENU, menu_id=extras)]
    before = list(button.actions)
    steps = doc.undo_stack.count()
    removal = ops.remove_empty_slots(doc)
    assert removal.menus == [extras]
    assert button.actions == [track, Action(kind=ActionKind.JUMP_MENU)]
    assert doc.undo_stack.count() == steps + 1
    doc.undo_stack.undo()
    assert button.actions == before
    assert doc.project.get_menu(extras) is not None
    doc.undo_stack.redo()
    assert button.actions == [track, Action(kind=ActionKind.JUMP_MENU)]


class TestDetectedChapters:
    """``detect_chapter_title``: what a detection found replaces the chapters, in one step."""

    HOUR = 3_600_000

    @pytest.fixture
    def film(self, doc: ProjectDocument) -> Title:
        """The first title, analysed: one hour, chapters "Début" at 0 and "Milieu" at 10 min."""
        film = doc.project.titles[0]
        film.media = MediaInfo(path=Path("films/demo.mkv"), duration_ms=self.HOUR)
        return film

    def detected(self) -> list[Chapter]:
        return chapters_from_marks([300_000, 1_800_000], self.HOUR, min_gap_ms=120_000)

    def test_the_chapters_are_replaced_and_counted(self, doc: ProjectDocument, film: Title) -> None:
        assert ops.detect_chapter_title(doc, film.id, self.detected()) == 3
        assert [(c.time_ms, c.name) for c in film.chapters] == [
            (0, "Chapitre 1"),
            (300_000, "Chapitre 2"),
            (1_800_000, "Chapitre 3"),
        ]

    def test_it_is_one_undo_step_that_brings_the_old_list_back(
        self, doc: ProjectDocument, film: Title
    ) -> None:
        steps, changed = doc.undo_stack.count(), []
        doc.titleChanged.connect(changed.append)
        ops.detect_chapter_title(doc, film.id, self.detected())
        assert doc.undo_stack.count() == steps + 1
        assert doc.undo_stack.undoText() == "Détection des chapitres"
        assert changed == [film.id] and doc.is_modified
        doc.undo_stack.undo()
        assert [(c.time_ms, c.name) for c in film.chapters] == [(0, "Début"), (600_000, "Milieu")]
        assert not doc.is_modified
        doc.undo_stack.redo()
        assert [c.time_ms for c in film.chapters] == [0, 300_000, 1_800_000]

    def test_the_document_holds_copies(self, doc: ProjectDocument, film: Title) -> None:
        given = self.detected()
        ops.detect_chapter_title(doc, film.id, given)
        given[1].time_ms = 1
        given.append(Chapter(time_ms=2_000_000))
        assert [c.time_ms for c in film.chapters] == [0, 300_000, 1_800_000]
        film.chapters[0].name = "Autre"
        assert given[0].name == "Chapitre 1"

    def test_a_list_in_any_order_is_stored_in_order(
        self, doc: ProjectDocument, film: Title
    ) -> None:
        ops.detect_chapter_title(doc, film.id, list(reversed(self.detected())))
        assert [c.time_ms for c in film.chapters] == [0, 300_000, 1_800_000]

    def test_a_result_equal_to_the_list_pushes_nothing(
        self, doc: ProjectDocument, film: Title
    ) -> None:
        ops.detect_chapter_title(doc, film.id, self.detected())
        steps = doc.undo_stack.count()
        assert ops.detect_chapter_title(doc, film.id, list(reversed(self.detected()))) == 3
        assert doc.undo_stack.count() == steps
        # the same instants under other names are another list
        renamed = [Chapter(time_ms=c.time_ms, name="x") for c in self.detected()]
        assert ops.detect_chapter_title(doc, film.id, renamed) == 3
        assert doc.undo_stack.count() == steps + 1

    def test_the_other_titles_are_left_alone(self, doc: ProjectDocument, film: Title) -> None:
        other = doc.project.titles[1]
        before = [(c.time_ms, c.name) for c in other.chapters]
        ops.detect_chapter_title(doc, film.id, self.detected())
        assert [(c.time_ms, c.name) for c in other.chapters] == before

    def test_a_title_never_analysed_has_no_known_duration(self, doc: ProjectDocument) -> None:
        bonus = doc.project.titles[1]
        steps = doc.undo_stack.count()
        with pytest.raises(ChapterError, match="Durée inconnue"):
            ops.detect_chapter_title(doc, bonus.id, self.detected())
        assert doc.undo_stack.count() == steps

    @pytest.mark.parametrize(
        ("chapters", "fragment"),
        [
            ([Chapter(time_ms=0)], "Aucune coupure trouvée"),
            ([], "Aucune coupure trouvée"),
            ([Chapter(time_ms=0), Chapter(time_ms=3_600_000)], "au-delà de la fin"),
            ([Chapter(time_ms=0), Chapter(time_ms=4_000_000)], "au-delà de la fin"),
            ([Chapter(time_ms=0), Chapter(time_ms=5_000), Chapter(time_ms=5_000)], "commence déjà"),
        ],
        ids=["only the first", "empty", "at the end", "after the end", "twice the same instant"],
    )
    def test_a_refusal_pushes_nothing(
        self, doc: ProjectDocument, film: Title, chapters: list[Chapter], fragment: str
    ) -> None:
        steps = doc.undo_stack.count()
        with pytest.raises(ChapterError, match=fragment):
            ops.detect_chapter_title(doc, film.id, chapters)
        assert doc.undo_stack.count() == steps and not doc.is_modified
        assert [(c.time_ms, c.name) for c in film.chapters] == [(0, "Début"), (600_000, "Milieu")]

    def test_a_negative_instant_is_refused(self, doc: ProjectDocument, film: Title) -> None:
        early = Chapter(time_ms=5)
        early.time_ms = -1
        with pytest.raises(ChapterError, match="avant le début"):
            ops.detect_chapter_title(doc, film.id, [Chapter(time_ms=0), early])
        assert doc.undo_stack.count() == 0

    def test_an_unknown_title_is_a_key_error_like_the_other_operations(
        self, doc: ProjectDocument
    ) -> None:
        with pytest.raises(KeyError):
            ops.detect_chapter_title(doc, "absent", self.detected())
        with pytest.raises(KeyError):
            ops.auto_chapter_title(doc, "absent", 5)


def test_text_elements_use_given_font_defaults(doc: ProjectDocument) -> None:
    menu = doc.require_menu(main_menu_id(doc))
    text = ops.new_element(ElementKind.TEXT, menu, (960, 100))
    assert isinstance(text, TextElement) and text.font.size == 56
    assert text.rect.width == 640 and menu.bounds.contains(text.rect)
    assert Rect(0, 0, 1, 1).width == 1  # Rect stays directly usable
