"""The inspector moves and resizes several elements as one block (issue #48): the fields of their
box, the options of a resize, one undo step for one editing, and the fields that are not there
when nothing can be resized.
"""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QCheckBox, QLabel, QPushButton, QSpinBox

from bdstyler.gui import operations as ops
from bdstyler.gui.commands import SetFieldCommand
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.properties_panel import PropertiesPanel
from bdstyler.i18n import tr
from bdstyler.models import Button, Rect, ShapeElement

BUTTONS = ("btn-play", "btn-scenes", "btn-extras")
PLAY, SCENES, EXTRAS = BUTTONS
BOXES = {
    PLAY: Rect(160, 400, 480, 90),
    SCENES: Rect(160, 520, 480, 90),
    EXTRAS: Rect(160, 640, 480, 90),
}
#: The fields of the box of the selection, by their attribute.
FIELDS = {
    "x": "Position horizontale de la sélection",
    "y": "Position verticale de la sélection",
    "width": "Largeur de la sélection",
    "height": "Hauteur de la sélection",
}


@pytest.fixture
def panel(qapp: QApplication, doc: ProjectDocument) -> Iterator[PropertiesPanel]:
    panel = PropertiesPanel()
    doc.elementChanged.connect(panel.on_element_changed)
    doc.menuChanged.connect(panel.on_menu_changed)
    yield panel
    panel.set_context(None, None, [])
    panel.deleteLater()


def show(panel: PropertiesPanel, doc: ProjectDocument, *ids: str) -> None:
    panel.set_context(doc, doc.project.menus[0].id, ids or BUTTONS)


def spin(panel: PropertiesPanel, attr: str) -> QSpinBox:
    (found,) = [s for s in panel.findChildren(QSpinBox) if s.accessibleName() == tr(FIELDS[attr])]
    return found


def check(panel: PropertiesPanel, text: str) -> QCheckBox:
    (found,) = [b for b in panel.findChildren(QCheckBox) if b.text() == tr(text)]
    return found


def keep(panel: PropertiesPanel) -> QCheckBox:
    return check(panel, "Conserver les proportions")


def texts(panel: PropertiesPanel) -> QCheckBox:
    return check(panel, "Redimensionner aussi les textes")


def fields(panel: PropertiesPanel) -> tuple[int, int, int, int]:
    return tuple(spin(panel, attr).value() for attr in FIELDS)  # type: ignore[return-value]


def shown(panel: PropertiesPanel) -> bool:
    """Whether the fields of the box are there to be used."""
    found = [s for s in panel.findChildren(QSpinBox) if s.accessibleName() == tr(FIELDS["x"])]
    return bool(found) and found[0].isVisibleTo(panel)


def element(doc: ProjectDocument, element_id: str):  # type: ignore[no-untyped-def]
    return doc.require_element(doc.project.menus[0].id, element_id)


def boxes(doc: ProjectDocument) -> dict[str, Rect]:
    return {element_id: element(doc, element_id).rect for element_id in BUTTONS}


def set_field(doc: ProjectDocument, element_id: str, field: str, value: object) -> None:
    menu_id = doc.project.menus[0].id
    doc.undo_stack.push(SetFieldCommand.for_element(doc, menu_id, element_id, field, value, field))


class TestTheFields:
    def test_they_show_the_box_of_the_selection(
        self, panel: PropertiesPanel, doc: ProjectDocument
    ) -> None:
        show(panel, doc)
        assert fields(panel) == (160, 400, 480, 330)
        assert keep(panel).isChecked() and not texts(panel).isChecked()
        assert not spin(panel, "width").keyboardTracking()
        assert spin(panel, "x").prefix() == "X " and spin(panel, "height").prefix() == "↕ "
        messages = [label.text() for label in panel.findChildren(QLabel)]
        assert any("3 éléments sélectionnés" in text for text in messages)

    def test_a_locked_element_takes_no_part(
        self, panel: PropertiesPanel, doc: ProjectDocument
    ) -> None:
        set_field(doc, EXTRAS, "locked", True)
        show(panel, doc)
        assert fields(panel) == (160, 400, 480, 210)

    def test_there_are_none_when_everything_is_locked(
        self, panel: PropertiesPanel, doc: ProjectDocument
    ) -> None:
        for element_id in BUTTONS:
            set_field(doc, element_id, "locked", True)
        show(panel, doc)
        assert not shown(panel)
        set_field(doc, PLAY, "locked", False)
        assert shown(panel) and fields(panel) == (160, 400, 480, 90)

    def test_one_element_alone_keeps_its_own_fields(
        self, panel: PropertiesPanel, doc: ProjectDocument
    ) -> None:
        show(panel, doc, PLAY)
        assert not [
            b for b in panel.findChildren(QCheckBox) if b.text() == tr("Conserver les proportions")
        ]

    def test_the_labels_of_video_buttons_are_placed_below_them(
        self, panel: PropertiesPanel, doc: ProjectDocument
    ) -> None:
        button = element(doc, PLAY)
        assert isinstance(button, Button)
        button.thumbnail_title_id = doc.project.titles[0].id
        show(panel, doc)
        assert panel.findChildren(QPushButton, "labelPlace-inside")
        assert shown(panel)


class TestResizing:
    def test_a_width_keeps_the_proportions_from_the_top_left(
        self, panel: PropertiesPanel, doc: ProjectDocument
    ) -> None:
        show(panel, doc)
        spin(panel, "width").setValue(960)
        assert boxes(doc) == {
            PLAY: Rect(160, 400, 960, 180),
            SCENES: Rect(160, 640, 960, 180),
            EXTRAS: Rect(160, 880, 960, 180),
        }
        assert fields(panel) == (160, 400, 960, 660)
        assert doc.undo_stack.undoText() == "Redimensionner"

    def test_without_the_proportions_each_axis_goes_its_way(
        self, panel: PropertiesPanel, doc: ProjectDocument
    ) -> None:
        show(panel, doc)
        keep(panel).setChecked(False)
        assert not panel.resize_options.keep_proportions
        spin(panel, "width").setValue(960)
        assert boxes(doc)[EXTRAS] == Rect(160, 640, 960, 90)
        spin(panel, "height").setValue(660)  # the width of this editing is kept
        assert boxes(doc)[EXTRAS] == Rect(160, 880, 960, 180)

    def test_the_block_is_held_in_the_frame(
        self, panel: PropertiesPanel, doc: ProjectDocument
    ) -> None:
        show(panel, doc)
        spin(panel, "width").setValue(1920)  # the height would leave the frame
        extras = boxes(doc)[EXTRAS]
        assert extras.bottom == 1080
        assert fields(panel)[3] == 680 and fields(panel)[2] < 1920

    def test_x_and_y_move_the_block(self, panel: PropertiesPanel, doc: ProjectDocument) -> None:
        show(panel, doc)
        spin(panel, "x").setValue(300)
        spin(panel, "y").setValue(100)
        assert boxes(doc) == {key: rect.moved(140, -300) for key, rect in BOXES.items()}
        assert doc.undo_stack.undoText() == "Déplacer"
        spin(panel, "x").setValue(1900)  # held where the block fits
        assert fields(panel) == (1440, 100, 480, 330)

    def test_the_hidden_members_of_a_group_follow(
        self, panel: PropertiesPanel, doc: ProjectDocument
    ) -> None:
        for element_id in BUTTONS:
            set_field(doc, element_id, "group_id", "g")
        set_field(doc, EXTRAS, "visible", False)
        show(panel, doc, PLAY, SCENES)
        spin(panel, "width").setValue(960)
        assert boxes(doc)[EXTRAS] == Rect(160, 880, 960, 180)

    def test_a_leaning_shape_imposes_the_proportions(
        self, panel: PropertiesPanel, doc: ProjectDocument
    ) -> None:
        panel.resize_options.keep_proportions = False
        menu_id = doc.project.menus[0].id
        ops.add_element(
            doc, menu_id, ShapeElement(id="leaning", rect=Rect(800, 100, 80, 80), rotation=20)
        )
        show(panel, doc, PLAY, "leaning")
        assert keep(panel).isChecked() and not keep(panel).isEnabled()
        spin(panel, "width").setValue(1440)  # the box is 720 wide
        assert element(doc, "leaning").rect.height == 160
        assert not panel.resize_options.keep_proportions  # the choice is kept

    @pytest.mark.parametrize("on", [False, True])
    def test_the_letters_follow_when_asked(
        self, panel: PropertiesPanel, doc: ProjectDocument, on: bool
    ) -> None:
        button = element(doc, PLAY)
        assert isinstance(button, Button)
        size = button.font.size
        show(panel, doc)
        texts(panel).setChecked(on)
        spin(panel, "width").setValue(240)
        assert button.font.size == (size // 2 if on else size)
        texts(panel).setChecked(False)
        spin(panel, "width").setValue(360)  # from the letters of the start
        assert button.font.size == size


class TestOneUndoStep:
    def test_the_steps_of_one_editing_merge(
        self, panel: PropertiesPanel, doc: ProjectDocument
    ) -> None:
        show(panel, doc)
        before = doc.undo_stack.count()
        for value in (481, 500, 700, 960):
            spin(panel, "width").setValue(value)
        spin(panel, "x").setValue(200)
        assert doc.undo_stack.count() == before + 1
        doc.undo_stack.undo()
        assert boxes(doc) == BOXES
        assert fields(panel) == (160, 400, 480, 330)
        doc.undo_stack.redo()
        assert boxes(doc)[EXTRAS] == Rect(200, 880, 960, 180)

    def test_back_where_it_started_leaves_no_step(
        self, panel: PropertiesPanel, doc: ProjectDocument
    ) -> None:
        show(panel, doc)
        before = doc.undo_stack.count()
        spin(panel, "width").setValue(700)
        spin(panel, "width").setValue(480)
        assert doc.undo_stack.count() == before and boxes(doc) == BOXES

    def test_nothing_drifts_over_the_steps_of_an_arrow(
        self, panel: PropertiesPanel, doc: ProjectDocument
    ) -> None:
        show(panel, doc)
        width = spin(panel, "width")
        for _ in range(37):
            width.stepUp()
        for _ in range(37):
            width.stepDown()
        assert boxes(doc) == BOXES

    def test_anything_else_done_starts_another_editing(
        self, panel: PropertiesPanel, doc: ProjectDocument
    ) -> None:
        show(panel, doc)
        spin(panel, "width").setValue(960)
        set_field(doc, PLAY, "name", "Lecture")
        before = doc.undo_stack.count()
        spin(panel, "width").setValue(720)  # from the elements as they are now
        assert doc.undo_stack.count() == before + 1
        doc.undo_stack.undo()
        assert boxes(doc)[EXTRAS] == Rect(160, 880, 960, 180)

    def test_an_undo_starts_another_editing(
        self, panel: PropertiesPanel, doc: ProjectDocument
    ) -> None:
        show(panel, doc)
        spin(panel, "x").setValue(300)
        doc.undo_stack.undo()
        spin(panel, "width").setValue(960)  # from the boxes of before the move
        assert boxes(doc)[PLAY] == Rect(160, 400, 960, 180)

    def test_a_saved_step_takes_no_more(self, panel: PropertiesPanel, doc: ProjectDocument) -> None:
        show(panel, doc)
        spin(panel, "width").setValue(960)
        doc.mark_saved()
        spin(panel, "width").setValue(720)
        doc.undo_stack.undo()
        assert boxes(doc)[PLAY] == Rect(160, 400, 960, 180) and doc.undo_stack.isClean()

    def test_another_selection_starts_another_editing(
        self, panel: PropertiesPanel, doc: ProjectDocument
    ) -> None:
        show(panel, doc)
        spin(panel, "x").setValue(300)
        show(panel, doc)
        before = doc.undo_stack.count()
        spin(panel, "x").setValue(400)
        assert doc.undo_stack.count() == before + 1

    def test_a_number_typed_and_left_without_return_is_written(
        self, panel: PropertiesPanel, doc: ProjectDocument
    ) -> None:
        panel.show()
        show(panel, doc)
        width = spin(panel, "width")
        width.setFocus()
        width.selectAll()
        QTest.keyClicks(width, "960")
        show(panel, doc, PLAY)  # the form is taken down before the number is entered
        QApplication.processEvents()
        assert boxes(doc) == {
            PLAY: Rect(160, 400, 960, 180),
            SCENES: Rect(160, 640, 960, 180),
            EXTRAS: Rect(160, 880, 960, 180),
        }

    def test_a_number_typed_is_one_step(self, panel: PropertiesPanel, doc: ProjectDocument) -> None:
        panel.show()
        show(panel, doc)
        before = doc.undo_stack.count()
        width = spin(panel, "width")
        width.setFocus()
        width.selectAll()
        QTest.keyClicks(width, "960")
        assert boxes(doc) == BOXES  # not at each digit
        QTest.keyClick(width, Qt.Key.Key_Return)
        assert boxes(doc)[PLAY] == Rect(160, 400, 960, 180)
        assert doc.undo_stack.count() == before + 1
