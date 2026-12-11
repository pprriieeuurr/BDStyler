"""Document, undo commands and editing operations (without widgets)."""

from __future__ import annotations

from bdstyler.gui import operations as ops
from bdstyler.gui.commands import SetFieldCommand
from bdstyler.gui.document import ProjectDocument, get_by_path, set_by_path
from bdstyler.models import (
    Button,
    ElementKind,
    Menu,
    Navigation,
    Project,
    Rect,
    ShapeElement,
    TextElement,
)


def main_menu_id(doc: ProjectDocument) -> str:
    return doc.project.menus[0].id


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


def layout(menu: Menu, ids: list[str]) -> list[tuple[int, int]]:
    """Where each of ``ids`` is from the first of them: what a block keeps when it moves."""
    rects = [next(e.rect for e in menu.elements if e.id == each) for each in ids]
    return [(rect.x - rects[0].x, rect.y - rects[0].y) for rect in rects]


class TestABlockStopsAtTheEdgeAsABlock:
    """Arrow keys, Duplicate and Paste kept each element inside the frame on its own: against
    an edge the first ones stopped, the others went on, and the selection lost its layout for
    good (the keys the other way did not bring it back)."""

    IDS = ["left", "middle", "right"]

    def row(self, menu: Menu) -> list[str]:
        """Three shapes in a row, 60 pixels from the left edge."""
        for name, x in zip(self.IDS, (60, 400, 760), strict=True):
            menu.elements.append(ShapeElement(id=name, rect=Rect(x, 200, 300, 80)))
        return list(self.IDS)

    def test_the_arrow_keys_stop_the_whole_block_at_the_edge(self, doc: ProjectDocument) -> None:
        menu = doc.require_menu(main_menu_id(doc))
        row = self.row(menu)
        before = layout(menu, row)
        for _ in range(10):  # ten pixels each: the edge is reached at the sixth
            ops.nudge_elements(doc, menu.id, row, -10, 0)
        assert layout(menu, row) == before
        assert next(e.rect.x for e in menu.elements if e.id == "left") == 0
        assert ops.nudge_elements(doc, menu.id, row, -10, 0) == 0  # against the edge: no step
        for _ in range(6):
            ops.nudge_elements(doc, menu.id, row, 10, 0)
        assert [next(e.rect.x for e in menu.elements if e.id == each) for each in row] == [
            60,
            400,
            760,
        ]

    def test_a_move_larger_than_the_room_left_moves_all_by_the_room_left(
        self, doc: ProjectDocument
    ) -> None:
        menu = doc.require_menu(main_menu_id(doc))
        row = self.row(menu)
        ops.nudge_elements(doc, menu.id, row, 5000, 5000)
        rects = [next(e.rect for e in menu.elements if e.id == each) for each in row]
        assert [(rect.x, rect.y) for rect in rects] == [
            (menu.bounds.width - 1000, menu.bounds.height - 80),
            (menu.bounds.width - 660, menu.bounds.height - 80),
            (menu.bounds.width - 300, menu.bounds.height - 80),
        ]

    def test_a_duplicate_against_the_edge_keeps_the_layout(self, doc: ProjectDocument) -> None:
        """A band as wide as the menu and its caption: the copy of the band cannot go right,
        so the copy of the caption does not either."""
        menu = doc.require_menu(main_menu_id(doc))
        menu.elements.append(ShapeElement(id="band", rect=Rect(0, 900, menu.bounds.width, 120)))
        menu.elements.append(ShapeElement(id="caption", rect=Rect(100, 920, 600, 80)))
        copies = ops.duplicate_elements(doc, menu.id, ["band", "caption"])
        assert layout(menu, copies) == layout(menu, ["band", "caption"]) == [(0, 0), (100, 20)]
        assert all(menu.bounds.contains(e.rect) for e in menu.elements if e.id in copies)

    def test_a_paste_against_the_edge_keeps_the_layout(self, doc: ProjectDocument) -> None:
        menu = doc.require_menu(main_menu_id(doc))
        band = ShapeElement(id="band", rect=Rect(0, 900, menu.bounds.width, 120))
        caption = ShapeElement(id="caption", rect=Rect(100, 920, 600, 80))
        menu.elements += [band, caption]
        pasted = ops.paste_elements(doc, menu.id, [band, caption])
        assert layout(menu, pasted) == [(0, 0), (100, 20)]
        again = ops.paste_elements(doc, menu.id, [band, caption])
        assert layout(menu, again) == [(0, 0), (100, 20)]
        assert all(menu.bounds.contains(e.rect) for e in menu.elements if e.id in again)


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
        from pathlib import Path

        count = len(doc.project.titles)
        title_id = ops.add_title(doc, Path("C:/videos/mon film.mkv"))
        assert len(doc.project.titles) == count + 1
        assert doc.require_title(title_id).name == "mon film"
        ops.delete_title(doc, title_id)
        assert len(doc.project.titles) == count
        doc.undo_stack.undo()
        assert doc.project.get_title(title_id) is not None


def test_text_elements_use_given_font_defaults(doc: ProjectDocument) -> None:
    menu = doc.require_menu(main_menu_id(doc))
    text = ops.new_element(ElementKind.TEXT, menu, (960, 100))
    assert isinstance(text, TextElement) and text.font.size == 56
    assert text.rect.width == 640 and menu.bounds.contains(text.rect)
    assert Rect(0, 0, 1, 1).width == 1  # Rect stays directly usable
