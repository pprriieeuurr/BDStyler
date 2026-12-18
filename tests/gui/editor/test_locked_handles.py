"""The handles of an element follow its lock, whenever it is locked.

They used to be settled by the selection alone: an element locked while it was selected kept its
eight handles, and a drag of one of them resized the element whose lock says that it stays as it
is; one unlocked while it was selected had none until it was selected again.
"""

from __future__ import annotations

import pytest
from PySide6.QtWidgets import QCheckBox, QFormLayout, QLabel

from bdstyler.gui.commands import SetFieldCommand
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.main_window import MainWindow
from bdstyler.gui.menu_editor.geometry import HandleAnchor
from bdstyler.gui.menu_editor.items import ElementItem
from bdstyler.gui.menu_editor.scene import MenuScene
from bdstyler.gui.menu_editor.view import MenuView

from .conftest import Mouse
from .editor_support import lock, rect_of
from .layers_support import LOCK, click

TITLE, LOGO = "titre", "logo"

pytestmark = pytest.mark.usefixtures("named_project")


@pytest.fixture
def scene(editor_view: MenuView) -> MenuScene:
    return editor_view.menu_scene


def item_of(scene: MenuScene, element_id: str) -> ElementItem:
    item = scene.item_for(element_id)
    assert item is not None, element_id
    return item


def shown(scene: MenuScene, element_id: str) -> int:
    """How many handles of an element are shown."""
    return sum(handle.isVisible() for handle in item_of(scene, element_id).handles())


def unlock(doc: ProjectDocument, element_id: str) -> None:
    doc.undo_stack.push(
        SetFieldCommand.for_element(doc, doc.project.menus[0].id, element_id, "locked", False, "")
    )


def lock_box(window: MainWindow) -> QCheckBox:
    """The box “Verrouillé” of the Properties tab, for the element that is selected."""
    for form in window._props.findChildren(QFormLayout):
        for row in range(form.rowCount()):
            label = form.itemAt(row, QFormLayout.ItemRole.LabelRole)
            field = form.itemAt(row, QFormLayout.ItemRole.FieldRole)
            if label is None or field is None:
                continue
            text, box = label.widget(), field.widget()
            if isinstance(text, QLabel) and text.text() == "Verrouillé":
                assert isinstance(box, QCheckBox)
                return box
    pytest.fail("no box “Verrouillé”")


class TestTheLockOfAnElementThatIsSelected:
    def test_locking_it_takes_its_handles_away(
        self, doc: ProjectDocument, scene: MenuScene
    ) -> None:
        scene.select_ids([TITLE])
        assert shown(scene, TITLE) == 8
        lock(doc, TITLE)
        assert shown(scene, TITLE) == 0
        assert scene.selected_ids() == [TITLE]  # it is still the one that is selected

    def test_unlocking_it_gives_them_back(self, doc: ProjectDocument, scene: MenuScene) -> None:
        lock(doc, TITLE)
        scene.select_ids([TITLE])
        assert shown(scene, TITLE) == 0
        unlock(doc, TITLE)
        assert shown(scene, TITLE) == 8

    def test_undoing_and_redoing_the_lock_do_the_same(
        self, doc: ProjectDocument, scene: MenuScene
    ) -> None:
        scene.select_ids([TITLE])
        lock(doc, TITLE)
        assert shown(scene, TITLE) == 0
        doc.undo_stack.undo()
        assert shown(scene, TITLE) == 8
        doc.undo_stack.redo()
        assert shown(scene, TITLE) == 0

    def test_the_lock_of_another_element_changes_nothing_for_the_one_that_is_selected(
        self, doc: ProjectDocument, scene: MenuScene
    ) -> None:
        scene.select_ids([TITLE])
        lock(doc, LOGO)
        assert (shown(scene, TITLE), shown(scene, LOGO)) == (8, 0)
        unlock(doc, LOGO)  # not selected: nothing to give back
        assert (shown(scene, TITLE), shown(scene, LOGO)) == (8, 0)

    def test_two_elements_that_are_selected_have_no_handles_whatever_their_lock(
        self, doc: ProjectDocument, scene: MenuScene
    ) -> None:
        scene.select_ids([TITLE, LOGO])
        assert (shown(scene, TITLE), shown(scene, LOGO)) == (0, 0)
        lock(doc, TITLE)
        unlock(doc, TITLE)
        assert (shown(scene, TITLE), shown(scene, LOGO)) == (0, 0)

    def test_the_handles_are_not_given_back_in_the_simulation(
        self, doc: ProjectDocument, scene: MenuScene
    ) -> None:
        scene.select_ids([TITLE])
        lock(doc, TITLE)
        scene.set_simulation(True)
        unlock(doc, TITLE)
        assert shown(scene, TITLE) == 0


class TestAHandleAndALockedElement:
    def test_the_handle_that_was_there_is_gone_when_the_element_is_locked(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        scene.select_ids([TITLE])
        handle = next(h for h in item_of(scene, TITLE).handles() if h.anchor is HandleAnchor.E)
        centre = handle.mapToScene(handle.rect().center())
        lock(doc, TITLE)
        before, steps = rect_of(doc, TITLE), doc.undo_stack.count()
        mouse.drag((centre.x(), centre.y()), 30, 0)
        assert rect_of(doc, TITLE) == before
        assert doc.undo_stack.count() == steps

    def test_a_handle_that_is_shown_all_the_same_resizes_nothing(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        scene.select_ids([TITLE])
        item = item_of(scene, TITLE)
        lock(doc, TITLE)
        item.set_handles_visible(True)  # as if the scene had left them
        handle = next(h for h in item.handles() if h.anchor is HandleAnchor.E)
        assert handle.isVisible()
        centre = handle.mapToScene(handle.rect().center())
        before, steps = rect_of(doc, TITLE), doc.undo_stack.count()
        mouse.drag((centre.x(), centre.y()), 30, 0)
        assert rect_of(doc, TITLE) == before
        assert doc.undo_stack.count() == steps

    def test_the_handle_of_an_element_that_is_not_locked_resizes_it(
        self, doc: ProjectDocument, scene: MenuScene, mouse: Mouse
    ) -> None:
        lock(doc, TITLE)
        scene.select_ids([TITLE])
        unlock(doc, TITLE)  # the handles come back, and are good for use
        handle = next(h for h in item_of(scene, TITLE).handles() if h.anchor is HandleAnchor.E)
        centre = handle.mapToScene(handle.rect().center())
        before = rect_of(doc, TITLE)
        mouse.drag((centre.x(), centre.y()), 30, 0)  # 60 menu pixels wider
        assert rect_of(doc, TITLE).width == before.width + 60


class TestTheWaysToLockAnElementInEachInterface:
    """The places of the two interfaces that lock the element that is selected."""

    def test_the_box_of_the_properties_tab(self, window: MainWindow) -> None:
        scene = window.current_scene()
        assert scene is not None
        scene.select_ids([TITLE])
        assert shown(scene, TITLE) == 8
        lock_box(window).click()
        assert window.document.project.menus[0].get_element(TITLE).locked
        assert shown(scene, TITLE) == 0
        lock_box(window).click()
        assert shown(scene, TITLE) == 8

    def test_the_padlock_of_the_layers_panel(self, window: MainWindow) -> None:
        scene = window.current_scene()
        assert scene is not None
        scene.select_ids([TITLE])
        assert shown(scene, TITLE) == 8
        click(window._layers, TITLE, LOCK)
        assert window.document.project.menus[0].get_element(TITLE).locked
        assert shown(scene, TITLE) == 0
        click(window._layers, TITLE, LOCK)
        assert shown(scene, TITLE) == 8
