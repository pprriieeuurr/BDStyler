"""The operations on the guides of a menu: one undo step each, and nothing else wakes up."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from PySide6.QtCore import QObject
from PySide6.QtWidgets import QApplication

from bdstyler.core import recovery
from bdstyler.core.project_io import load_project, save_project
from bdstyler.core.user_templates import template_project
from bdstyler.gui import operations as ops
from bdstyler.gui.commands import SetGuidesCommand
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.guide_ops import add_guide, clear_guides, move_guide, remove_guide
from bdstyler.gui.main_window import MainWindow
from bdstyler.gui.recovery import RecoveryKeeper
from bdstyler.models import Guide, GuideOrientation, Menu, Project

VERTICAL, HORIZONTAL = GuideOrientation.VERTICAL, GuideOrientation.HORIZONTAL


@pytest.fixture
def menu(doc: ProjectDocument) -> Menu:
    return doc.project.menus[0]


def guides_of(menu: Menu) -> list[tuple[str, int]]:
    return [(guide.orientation.value, guide.position) for guide in menu.guides]


class Heard:
    """What the document says while a test works on it."""

    def __init__(self, doc: ProjectDocument) -> None:
        self.guides: list[str] = []
        self.others: list[str] = []
        doc.guidesChanged.connect(self.guides.append)
        doc.menuChanged.connect(lambda _id: self.others.append("menuChanged"))
        doc.elementChanged.connect(lambda *_ids: self.others.append("elementChanged"))
        doc.projectChanged.connect(lambda: self.others.append("projectChanged"))


@pytest.fixture
def heard(doc: ProjectDocument) -> Heard:
    return Heard(doc)


class TestAdd:
    def test_adds_a_guide_in_one_undo_step(self, doc: ProjectDocument, menu: Menu) -> None:
        steps = doc.undo_stack.count()
        assert add_guide(doc, menu.id, VERTICAL, 960)
        assert guides_of(menu) == [("vertical", 960)]
        assert doc.undo_stack.count() == steps + 1
        assert doc.undo_stack.undoText() == "Ajouter un repère"

    def test_undo_and_redo_give_the_list_back_in_its_order(
        self, doc: ProjectDocument, menu: Menu
    ) -> None:
        add_guide(doc, menu.id, VERTICAL, 100)
        add_guide(doc, menu.id, HORIZONTAL, 200)
        add_guide(doc, menu.id, VERTICAL, 50)
        both = guides_of(menu)
        doc.undo_stack.undo()
        assert guides_of(menu) == both[:2]
        doc.undo_stack.undo()
        doc.undo_stack.undo()
        assert menu.guides == []
        for _ in range(3):
            doc.undo_stack.redo()
        assert guides_of(menu) == both

    def test_a_guide_that_is_there_is_not_added_again(
        self, doc: ProjectDocument, menu: Menu
    ) -> None:
        add_guide(doc, menu.id, VERTICAL, 100)
        steps = doc.undo_stack.count()
        assert not add_guide(doc, menu.id, VERTICAL, 100)
        assert doc.undo_stack.count() == steps
        # the same number in the other direction is another guide
        assert add_guide(doc, menu.id, HORIZONTAL, 100)
        assert len(menu.guides) == 2

    def test_a_position_is_rounded_to_a_whole_pixel(self, doc: ProjectDocument, menu: Menu) -> None:
        add_guide(doc, menu.id, VERTICAL, 100.4)
        add_guide(doc, menu.id, VERTICAL, 200.6)
        add_guide(doc, menu.id, HORIZONTAL, -3.2)
        assert guides_of(menu) == [("vertical", 100), ("vertical", 201), ("horizontal", -3)]
        assert all(isinstance(guide.position, int) for guide in menu.guides)

    def test_a_guide_beyond_the_menu_is_kept(self, doc: ProjectDocument, menu: Menu) -> None:
        assert add_guide(doc, menu.id, VERTICAL, 5000)
        assert guides_of(menu) == [("vertical", 5000)]

    @pytest.mark.parametrize("position", [1_000_001, -1_000_001, float("nan")])
    def test_a_position_that_is_no_coordinate_is_refused(
        self, doc: ProjectDocument, menu: Menu, position: float
    ) -> None:
        steps = doc.undo_stack.count()
        with pytest.raises(ValueError):
            add_guide(doc, menu.id, VERTICAL, position)
        assert menu.guides == [] and doc.undo_stack.count() == steps

    def test_an_unknown_menu_is_refused(self, doc: ProjectDocument) -> None:
        with pytest.raises(KeyError):
            add_guide(doc, "nowhere", VERTICAL, 10)


class TestMove:
    @pytest.fixture(autouse=True)
    def two_guides(self, doc: ProjectDocument, menu: Menu) -> None:
        add_guide(doc, menu.id, VERTICAL, 100)
        add_guide(doc, menu.id, HORIZONTAL, 200)

    def test_moves_a_guide_in_one_undo_step_and_keeps_its_place_in_the_list(
        self, doc: ProjectDocument, menu: Menu
    ) -> None:
        steps = doc.undo_stack.count()
        assert move_guide(doc, menu.id, 0, 400)
        assert guides_of(menu) == [("vertical", 400), ("horizontal", 200)]
        assert doc.undo_stack.count() == steps + 1
        assert doc.undo_stack.undoText() == "Déplacer un repère"
        doc.undo_stack.undo()
        assert guides_of(menu) == [("vertical", 100), ("horizontal", 200)]
        doc.undo_stack.redo()
        assert guides_of(menu) == [("vertical", 400), ("horizontal", 200)]

    def test_a_guide_does_not_change_direction(self, doc: ProjectDocument, menu: Menu) -> None:
        move_guide(doc, menu.id, 1, 7)
        assert menu.guides[1].orientation is HORIZONTAL

    def test_moving_a_guide_where_it_is_changes_nothing(
        self, doc: ProjectDocument, menu: Menu
    ) -> None:
        steps = doc.undo_stack.count()
        assert not move_guide(doc, menu.id, 0, 100)
        assert not move_guide(doc, menu.id, 0, 100.3)  # the same pixel
        assert doc.undo_stack.count() == steps

    def test_a_guide_does_not_go_onto_another_of_its_direction(
        self, doc: ProjectDocument, menu: Menu
    ) -> None:
        add_guide(doc, menu.id, VERTICAL, 300)
        steps = doc.undo_stack.count()
        assert not move_guide(doc, menu.id, 0, 300)
        assert doc.undo_stack.count() == steps
        assert move_guide(doc, menu.id, 1, 300)  # the other direction: no clash

    @pytest.mark.parametrize("index", [-1, 2, 99])
    def test_there_is_no_guide_at_such_an_index(
        self, doc: ProjectDocument, menu: Menu, index: int
    ) -> None:
        steps = doc.undo_stack.count()
        assert not move_guide(doc, menu.id, index, 10)
        assert doc.undo_stack.count() == steps

    def test_a_position_that_is_no_coordinate_is_refused(
        self, doc: ProjectDocument, menu: Menu
    ) -> None:
        with pytest.raises(ValueError):
            move_guide(doc, menu.id, 0, 2_000_000)
        assert guides_of(menu) == [("vertical", 100), ("horizontal", 200)]


class TestRemoveAndClear:
    @pytest.fixture(autouse=True)
    def three_guides(self, doc: ProjectDocument, menu: Menu) -> None:
        for orientation, position in ((VERTICAL, 100), (HORIZONTAL, 200), (VERTICAL, 300)):
            add_guide(doc, menu.id, orientation, position)

    def test_removes_one_guide_in_one_undo_step(self, doc: ProjectDocument, menu: Menu) -> None:
        steps = doc.undo_stack.count()
        assert remove_guide(doc, menu.id, 1)
        assert guides_of(menu) == [("vertical", 100), ("vertical", 300)]
        assert doc.undo_stack.count() == steps + 1
        assert doc.undo_stack.undoText() == "Supprimer un repère"
        doc.undo_stack.undo()
        assert guides_of(menu) == [("vertical", 100), ("horizontal", 200), ("vertical", 300)]

    @pytest.mark.parametrize("index", [-1, 3, 10])
    def test_there_is_no_guide_to_remove_at_such_an_index(
        self, doc: ProjectDocument, menu: Menu, index: int
    ) -> None:
        steps = doc.undo_stack.count()
        assert not remove_guide(doc, menu.id, index)
        assert doc.undo_stack.count() == steps

    def test_clears_all_the_guides_in_one_undo_step(self, doc: ProjectDocument, menu: Menu) -> None:
        before = guides_of(menu)
        steps = doc.undo_stack.count()
        assert clear_guides(doc, menu.id)
        assert menu.guides == []
        assert doc.undo_stack.count() == steps + 1
        assert doc.undo_stack.undoText() == "Effacer les repères"
        doc.undo_stack.undo()
        assert guides_of(menu) == before
        doc.undo_stack.redo()
        assert menu.guides == []

    def test_clearing_no_guide_changes_nothing(self, doc: ProjectDocument, menu: Menu) -> None:
        clear_guides(doc, menu.id)
        steps = doc.undo_stack.count()
        assert not clear_guides(doc, menu.id)
        assert doc.undo_stack.count() == steps

    def test_the_guides_of_another_menu_are_left_alone(self, doc: ProjectDocument) -> None:
        other = doc.project.menus[1]
        add_guide(doc, other.id, VERTICAL, 640)
        clear_guides(doc, doc.project.menus[0].id)
        assert guides_of(other) == [("vertical", 640)]


class TestWhatItWakes:
    def test_only_guides_changed_is_said(
        self, doc: ProjectDocument, menu: Menu, heard: Heard
    ) -> None:
        add_guide(doc, menu.id, VERTICAL, 100)
        move_guide(doc, menu.id, 0, 200)
        remove_guide(doc, menu.id, 0)
        add_guide(doc, menu.id, HORIZONTAL, 50)
        clear_guides(doc, menu.id)
        doc.undo_stack.undo()
        doc.undo_stack.redo()
        assert heard.guides == [menu.id] * 7
        assert heard.others == []  # no menuChanged, elementChanged, projectChanged

    def test_the_document_becomes_modified_and_clean_again_by_undo(
        self, doc: ProjectDocument, menu: Menu
    ) -> None:
        doc.mark_saved()
        assert not doc.is_modified
        add_guide(doc, menu.id, VERTICAL, 100)
        assert doc.is_modified
        doc.undo_stack.undo()
        assert not doc.is_modified

    def test_the_command_does_not_merge(self, doc: ProjectDocument, menu: Menu) -> None:
        add_guide(doc, menu.id, VERTICAL, 100)
        for position in (110, 120, 130):
            move_guide(doc, menu.id, 0, position)
        assert doc.undo_stack.count() == 4

    def test_the_command_keeps_its_own_lists(self, doc: ProjectDocument, menu: Menu) -> None:
        new = [Guide(VERTICAL, 5)]
        command = SetGuidesCommand(doc, menu.id, new, "x")
        new.append(Guide(VERTICAL, 6))  # after the fact: not the command's
        command.redo()
        assert guides_of(menu) == [("vertical", 5)]
        menu.guides.append(Guide(HORIZONTAL, 1))  # the model changes: undo gives what it was
        command.undo()
        assert menu.guides == []


class TestTheWindowIsNotWoken:
    """What a menu change wakes (thumbnails, size gauge, simulation, properties) stays asleep."""

    @pytest.fixture
    def window(self, qapp: QApplication, sample_project: Project) -> Iterator[MainWindow]:
        shown = MainWindow(ProjectDocument(sample_project), restore_state=False)
        shown._size_timer.stop()  # what opening the project scheduled
        yield shown
        shown.document.undo_stack.setClean()
        shown.close()

    def test_the_disc_does_not_see_a_guide(self, window: MainWindow) -> None:
        menu_id = window.document.project.menus[0].id
        changes = window._disc_changes
        add_guide(window.document, menu_id, VERTICAL, 100)
        move_guide(window.document, menu_id, 0, 200)
        clear_guides(window.document, menu_id)
        window.document.undo_stack.undo()
        assert window._disc_changes == changes  # the simulation is not made again
        assert not window._size_timer.isActive()  # nor the size gauge

    def test_a_change_of_the_menu_does_wake_them(self, window: MainWindow) -> None:
        """The check above can fail: the same measures see a change that is one."""
        menu = window.document.project.menus[0]
        changes = window._disc_changes
        ops.nudge_elements(window.document, menu.id, [menu.elements[0].id], 1, 1)
        assert window._disc_changes > changes
        assert window._size_timer.isActive()


class TestKept:
    def test_a_saved_project_reopens_with_its_guides(
        self, doc: ProjectDocument, menu: Menu, tmp_path: Path
    ) -> None:
        add_guide(doc, menu.id, VERTICAL, 960)
        add_guide(doc, menu.id, HORIZONTAL, 540)
        add_guide(doc, menu.id, VERTICAL, 5000)
        save_project(doc.project, tmp_path / "guides.bdstyler")
        again = load_project(tmp_path / "guides.bdstyler")
        assert guides_of(again.menus[0]) == guides_of(menu)
        assert again.menus[1].guides == []

    def test_a_template_made_of_the_project_carries_them_apart(
        self, doc: ProjectDocument, menu: Menu
    ) -> None:
        add_guide(doc, menu.id, VERTICAL, 960)
        copied = template_project(doc.project)
        assert guides_of(copied.menus[0]) == [("vertical", 960)]
        copied.menus[0].guides.append(Guide(HORIZONTAL, 1))  # the copy is its own
        assert guides_of(menu) == [("vertical", 960)]


class TestRecovery:
    def test_a_guide_step_is_copied_like_any_other(
        self, qapp: QApplication, doc: ProjectDocument, menu: Menu, tmp_path: Path
    ) -> None:
        folder = tmp_path / "recovery"
        holder = QObject()
        keeper = RecoveryKeeper(holder, folder)
        try:
            keeper.bind(doc)
            assert not keeper.save_now()  # the project is as its file
            add_guide(doc, menu.id, VERTICAL, 960)
            assert keeper.save_now()
            (found,) = recovery.pending(folder)
            assert guides_of(recovery.read(found).menus[0]) == [("vertical", 960)]
            assert not keeper.save_now()
            move_guide(doc, menu.id, 0, 100)
            assert keeper.save_now()
            doc.undo_stack.undo()
            doc.undo_stack.undo()  # back to the file: the copy goes
            assert recovery.pending(folder) == []
        finally:
            keeper.close()
