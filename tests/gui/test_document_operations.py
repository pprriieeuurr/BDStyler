"""Document, commandes d'annulation et opérations d'édition (sans widget)."""

from __future__ import annotations

from bdstyler.gui import operations as ops
from bdstyler.gui.commands import SetFieldCommand
from bdstyler.gui.document import ProjectDocument, get_by_path, set_by_path
from bdstyler.models import (
    Button,
    ElementKind,
    Navigation,
    Project,
    Rect,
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
        assert button is not None and button.label == "Lire le film"  # valeur d'origine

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
        nav.down = "modifié ensuite"  # ne doit pas atteindre le modèle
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
            element = ops.new_element(kind, menu, (0, 0))  # demandé dans un coin
            assert menu.bounds.contains(element.rect), kind
        centered = ops.new_element(ElementKind.BUTTON, menu, (960, 540))
        assert centered.rect.center == (960.0, 540.0)

    def test_new_button_gets_next_number(self, doc: ProjectDocument) -> None:
        menu = doc.require_menu(main_menu_id(doc))
        button = ops.new_element(ElementKind.BUTTON, menu, (500, 500))
        assert isinstance(button, Button) and button.label == "Bouton 4"  # 3 boutons existants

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
        assert extras is not None and extras.navigation.up is None  # pointait vers « scenes »
        assert menu.default_button_id is None  # « play » était le bouton par défaut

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
        assert len(new_ids) == 2 and doc.undo_stack.count() == 1  # une seule étape
        copy_play, copy_scenes = (menu.get_button(i) for i in new_ids)
        assert copy_play is not None and copy_scenes is not None
        assert copy_play.navigation.down == copy_scenes.id  # remappé vers la copie
        assert copy_scenes.navigation.up == copy_play.id
        assert copy_scenes.navigation.down is None  # « extras » n'était pas dupliqué
        assert copy_play.rect == menu.get_button("btn-play").rect.moved(24, 24)  # type: ignore[union-attr]
        doc.undo_stack.undo()
        assert len(menu.elements) == 6

    def test_reorder_modes(self, doc: ProjectDocument) -> None:
        menu_id = main_menu_id(doc)
        menu = doc.require_menu(menu_id)
        ids = lambda: [e.id for e in menu.elements][3:]  # noqa: E731  (3 boutons en queue)
        assert ids() == ["btn-play", "btn-scenes", "btn-extras"]
        assert ops.reorder_elements(doc, menu_id, ["btn-play"], "front")
        assert ids() == ["btn-scenes", "btn-extras", "btn-play"]
        assert not ops.reorder_elements(doc, menu_id, ["btn-play"], "forward")  # déjà devant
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
        assert doc.undo_stack.count() == 1  # fusionné
        doc.undo_stack.undo()
        assert menu.get_button("btn-play").rect == start  # type: ignore[union-attr]
        # Contre le bord : aucun changement, aucune commande.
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
        assert ops.apply_auto_navigation(doc, menu_id) == 0  # déjà à jour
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
        assert doc.project.menus[0].id == top  # réinséré à sa place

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
    assert Rect(0, 0, 1, 1).width == 1  # Rect reste utilisable directement
