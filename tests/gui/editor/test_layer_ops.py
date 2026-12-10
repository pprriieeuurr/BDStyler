"""What the layers panel changes in a menu: eye, lock, name, stacking order (``gui.layer_ops``)."""

from __future__ import annotations

import pytest

from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.layer_ops import rename_element, reorder_layers, set_flag
from bdstyler.models import Menu, Project

from .conftest import BUTTONS

PLAY, SCENES, EXTRAS = BUTTONS


@pytest.fixture
def menu(named_project: Project, doc: ProjectDocument) -> Menu:
    return doc.project.menus[0]


def order(menu: Menu) -> list[str]:
    return [element.id for element in menu.elements]


class TestSetFlag:
    def test_hides_an_element_in_one_undo_step(self, doc: ProjectDocument, menu: Menu) -> None:
        steps = doc.undo_stack.count()

        assert set_flag(doc, menu.id, ["logo"], "visible", False) == 1

        assert menu.get_element("logo").visible is False
        assert doc.undo_stack.count() == steps + 1
        doc.undo_stack.undo()
        assert menu.get_element("logo").visible is True

    def test_shows_it_again_and_redo_hides_it(self, doc: ProjectDocument, menu: Menu) -> None:
        set_flag(doc, menu.id, ["logo"], "visible", False)

        assert set_flag(doc, menu.id, ["logo"], "visible", True) == 1

        assert menu.get_element("logo").visible is True
        doc.undo_stack.undo()
        assert menu.get_element("logo").visible is False
        doc.undo_stack.redo()
        assert menu.get_element("logo").visible is True

    def test_locks_and_unlocks(self, doc: ProjectDocument, menu: Menu) -> None:
        set_flag(doc, menu.id, ["titre"], "locked", True)
        assert menu.get_element("titre").locked is True

        set_flag(doc, menu.id, ["titre"], "locked", False)
        assert menu.get_element("titre").locked is False

    def test_several_elements_are_one_undo_step(self, doc: ProjectDocument, menu: Menu) -> None:
        steps = doc.undo_stack.count()

        assert set_flag(doc, menu.id, list(BUTTONS), "visible", False) == 3

        assert [menu.get_element(button).visible for button in BUTTONS] == [False] * 3
        assert doc.undo_stack.count() == steps + 1
        assert doc.undo_stack.undoText() == "Masquer"
        doc.undo_stack.undo()
        assert [menu.get_element(button).visible for button in BUTTONS] == [True] * 3
        doc.undo_stack.redo()
        assert [menu.get_element(button).visible for button in BUTTONS] == [False] * 3

    def test_only_the_elements_that_change_are_counted(
        self, doc: ProjectDocument, menu: Menu
    ) -> None:
        menu.get_element(SCENES).locked = True

        assert set_flag(doc, menu.id, list(BUTTONS), "locked", True) == 2

        assert [menu.get_element(button).locked for button in BUTTONS] == [True] * 3

    def test_what_is_already_so_pushes_nothing(self, doc: ProjectDocument, menu: Menu) -> None:
        steps = doc.undo_stack.count()

        assert set_flag(doc, menu.id, ["logo", "titre"], "visible", True) == 0
        assert set_flag(doc, menu.id, ["logo"], "locked", False) == 0
        assert set_flag(doc, menu.id, [], "visible", False) == 0

        assert doc.undo_stack.count() == steps

    def test_an_unknown_identifier_is_ignored(self, doc: ProjectDocument, menu: Menu) -> None:
        steps = doc.undo_stack.count()

        assert set_flag(doc, menu.id, ["nothing"], "visible", False) == 0

        assert doc.undo_stack.count() == steps

    def test_the_undo_texts_say_what_was_done(self, doc: ProjectDocument, menu: Menu) -> None:
        texts = []
        for field, value in (("visible", False), ("visible", True), ("locked", True)):
            set_flag(doc, menu.id, ["logo"], field, value)  # type: ignore[arg-type]
            texts.append(doc.undo_stack.undoText())
        set_flag(doc, menu.id, ["logo"], "locked", False)
        texts.append(doc.undo_stack.undoText())

        assert texts == ["Masquer", "Afficher", "Verrouiller", "Déverrouiller"]

    def test_the_document_says_which_elements_changed(
        self, doc: ProjectDocument, menu: Menu
    ) -> None:
        changed: list[tuple[str, str]] = []
        doc.elementChanged.connect(
            lambda menu_id, element_id: changed.append((menu_id, element_id))
        )

        set_flag(doc, menu.id, [PLAY, EXTRAS], "visible", False)

        assert sorted(changed) == sorted([(menu.id, PLAY), (menu.id, EXTRAS)])


class TestRename:
    def test_gives_a_name_in_one_undo_step(self, doc: ProjectDocument, menu: Menu) -> None:
        steps = doc.undo_stack.count()

        assert rename_element(doc, menu.id, "logo", "Mon logo") is True

        assert menu.get_element("logo").name == "Mon logo"
        assert doc.undo_stack.count() == steps + 1
        assert doc.undo_stack.undoText() == "Renommer"
        doc.undo_stack.undo()
        assert menu.get_element("logo").name == "logo"

    def test_strips_the_name(self, doc: ProjectDocument, menu: Menu) -> None:
        rename_element(doc, menu.id, "logo", "  Mon logo \n")

        assert menu.get_element("logo").name == "Mon logo"

    def test_an_empty_name_removes_it(self, doc: ProjectDocument, menu: Menu) -> None:
        assert rename_element(doc, menu.id, "logo", "   ") is True

        assert menu.get_element("logo").name == ""

    def test_the_same_name_pushes_nothing(self, doc: ProjectDocument, menu: Menu) -> None:
        steps = doc.undo_stack.count()

        assert rename_element(doc, menu.id, "logo", "logo") is False
        assert rename_element(doc, menu.id, "logo", " logo ") is False
        assert rename_element(doc, menu.id, PLAY, "") is False  # a button has no name by default

        assert doc.undo_stack.count() == steps

    def test_keeps_the_other_fields(self, doc: ProjectDocument, menu: Menu) -> None:
        before = menu.get_element(PLAY).label

        rename_element(doc, menu.id, PLAY, "Jouer")

        assert menu.get_element(PLAY).name == "Jouer"
        assert menu.get_element(PLAY).label == before


class TestReorder:
    def test_stacks_the_elements_in_one_undo_step(self, doc: ProjectDocument, menu: Menu) -> None:
        steps = doc.undo_stack.count()
        before = order(menu)

        assert reorder_layers(doc, menu.id, list(reversed(before))) is True

        assert order(menu) == list(reversed(before))
        assert doc.undo_stack.count() == steps + 1
        assert doc.undo_stack.undoText() == "Réordonner les calques"
        doc.undo_stack.undo()
        assert order(menu) == before
        doc.undo_stack.redo()
        assert order(menu) == list(reversed(before))

    def test_the_same_order_pushes_nothing(self, doc: ProjectDocument, menu: Menu) -> None:
        steps = doc.undo_stack.count()

        assert reorder_layers(doc, menu.id, order(menu)) is False

        assert doc.undo_stack.count() == steps
