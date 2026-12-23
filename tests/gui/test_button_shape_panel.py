"""The shape of a button, in the Style tab of the inspector (issue #40): the list of the shapes of
the decorations at the top of the look of the three states; choosing one is one undo step, and the
corner radius is offered only to the shapes that have corners to round.
"""

from __future__ import annotations

from collections.abc import Iterator

import pytest
import shiboken6
from PySide6.QtCore import QSizeF
from PySide6.QtWidgets import QApplication, QFormLayout, QSpinBox

from bdstyler.gui import operations as ops
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.menu_editor.items import badge_place
from bdstyler.gui.properties_panel import FormSection, PropertiesPanel, ValueCombo
from bdstyler.i18n import tr
from bdstyler.models import Button, Rect, ShapeKind, to_jsonable


@pytest.fixture
def button(doc: ProjectDocument) -> Button:
    found = doc.project.menus[0].get_button("btn-play")
    assert found is not None
    return found


@pytest.fixture
def panel(doc: ProjectDocument, button: Button, qapp: QApplication) -> Iterator[PropertiesPanel]:
    widget = PropertiesPanel()
    doc.elementChanged.connect(widget.on_element_changed)
    widget.set_context(doc, doc.project.menus[0].id, [button.id])
    widget.set_tab("style")
    widget.show()
    qapp.processEvents()
    yield widget
    widget.hide()
    shiboken6.delete(widget)


def shapes_of(panel: PropertiesPanel) -> ValueCombo:
    (found,) = (c for c in panel.findChildren(ValueCombo) if c.itemText(0) == tr("Rectangle"))
    return found


def radius_of(panel: PropertiesPanel) -> QSpinBox:
    section = next(
        s for s in panel.findChildren(FormSection) if s.box.title() == tr("Apparence (3 états)")
    )
    form = section.form
    for row in range(form.rowCount()):
        label = form.itemAt(row, QFormLayout.ItemRole.LabelRole)
        if label is not None and label.widget().text() == tr("Rayon des coins"):
            found = form.itemAt(row, QFormLayout.ItemRole.FieldRole).widget()
            assert isinstance(found, QSpinBox)
            return found
    raise AssertionError("no corner radius")


def choose(combo: ValueCombo, shape: ShapeKind) -> None:
    index = [combo.value_at(number) for number in range(combo.count())].index(shape)
    combo.setCurrentIndex(index)
    combo.activated.emit(index)


def test_the_fifteen_shapes_of_the_decorations_are_offered(panel: PropertiesPanel) -> None:
    combo = shapes_of(panel)
    assert [combo.value_at(i) for i in range(combo.count())] == list(ops.SHAPE_LABELS)
    assert combo.count() == len(ShapeKind)
    assert [combo.itemText(i) for i in range(combo.count())] == [
        tr(label) for label in ops.SHAPE_LABELS.values()
    ]
    assert combo.currentText() == tr("Rectangle")


def test_choosing_a_shape_is_one_step_that_undo_takes_back(
    doc: ProjectDocument, panel: PropertiesPanel, button: Button
) -> None:
    before = to_jsonable(doc.project)
    stack = doc.undo_stack
    assert radius_of(panel).isEnabled()

    choose(shapes_of(panel), ShapeKind.STAR)
    assert button.style.shape is ShapeKind.STAR
    assert (stack.count(), stack.text(0)) == (1, tr("Forme"))
    assert not radius_of(panel).isEnabled()

    stack.undo()
    assert to_jsonable(doc.project) == before
    assert shapes_of(panel).currentText() == tr("Rectangle")
    assert radius_of(panel).isEnabled()

    stack.redo()
    assert button.style.shape is ShapeKind.STAR
    assert not radius_of(panel).isEnabled()


def test_a_speech_bubble_has_corners_to_round_too(
    doc: ProjectDocument, panel: PropertiesPanel, button: Button
) -> None:
    choose(shapes_of(panel), ShapeKind.SPEECH_BUBBLE)
    assert radius_of(panel).isEnabled()
    choose(shapes_of(panel), ShapeKind.ELLIPSE)
    assert not radius_of(panel).isEnabled()


def test_the_shape_chosen_again_is_no_step(doc: ProjectDocument, panel: PropertiesPanel) -> None:
    choose(shapes_of(panel), ShapeKind.RECTANGLE)
    assert doc.undo_stack.count() == 0


def test_the_radius_of_a_shaped_button_is_greyed_when_it_is_shown(
    doc: ProjectDocument, button: Button, qapp: QApplication
) -> None:
    button.style.shape = ShapeKind.HEXAGON
    widget = PropertiesPanel()
    try:
        widget.set_context(doc, doc.project.menus[0].id, [button.id])
        widget.set_tab("style")
        assert not radius_of(widget).isEnabled()
        assert shapes_of(widget).currentText() == tr("Hexagone")
    finally:
        widget.hide()
        shiboken6.delete(widget)


@pytest.mark.parametrize("shape", list(ShapeKind))
def test_the_number_of_a_shaped_button_is_placed(qapp: QApplication, shape: ShapeKind) -> None:
    """The number that the editor puts on a button: beside its label when that leaves room, in the
    corner otherwise, whatever the shape.
    """
    button = Button(label="Film", rect=Rect(0, 0, 740, 100))
    button.style.shape = shape
    place, radius = badge_place(button, QSizeF(740, 100), 0.35)
    assert 6.5 <= radius <= 14
    assert place.y() == 50  # beside: a wide button with a short label
    assert place.x() * 0.35 - radius >= 0
