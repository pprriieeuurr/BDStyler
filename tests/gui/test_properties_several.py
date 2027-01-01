"""The Style tab with several elements selected: the fields of the kinds among them, each given to
every one of them that has it, as one undo step; a field whose elements differ says so, and looking
writes nothing.

The fields are driven as the user drives them, in the window and without a modal dialog: a color is
given to its button as the color picker gives it.
"""

from __future__ import annotations

import copy
import dataclasses
import sys
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QAccessible, QFontDatabase
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFontComboBox,
    QFormLayout,
    QLabel,
    QLineEdit,
    QSpinBox,
    QTabWidget,
    QToolButton,
    QWidget,
)

from bdstyler.gui import operations as ops
from bdstyler.gui.commands import SetElementsFieldCommand, SetFieldCommand
from bdstyler.gui.document import ProjectDocument, get_by_path
from bdstyler.gui.group_ops import group_elements
from bdstyler.gui.main_window import MainWindow
from bdstyler.gui.pending_entry import enter_typed_field
from bdstyler.gui.properties_panel import ColorButton, FormSection, PropertiesPanel
from bdstyler.gui.shell.inspector import NAVIGATION, PROPERTIES, STYLE
from bdstyler.models import (
    Button,
    FitMode,
    ImageElement,
    MenuElement,
    Project,
    Rect,
    ShapeElement,
    ShapeKind,
    TextAlign,
    TextElement,
)

from .test_accessible_names import said
from .test_properties_effects import sections

#: A family that the test adds to the list: those of the machine differ from system to system.
ADDED = "Liberation Sans"
TEXTS = ("text-a", "text-b")
SHAPES = ("shape-a", "shape-b")
IMAGES = ("image-a", "image-b")
BUTTONS = ("btn-play", "btn-scenes")
ONE_OF_EACH = ("text-a", "image-a", "shape-a", "btn-play")


@pytest.fixture
def project(sample_project: Project) -> Project:
    """``sample_project`` with, on its main menu, two elements of each kind that differ in most
    of their style: texts, shapes and images, and the buttons "btn-play" and "btn-scenes".
    """
    menu = sample_project.menus[0]
    menu.elements += [
        TextElement(id="text-a", rect=Rect(900, 300, 400, 80), text="A"),
        TextElement(
            id="text-b",
            rect=Rect(900, 400, 400, 80),
            text="B",
            color="#FF0000FF",
            align=TextAlign.CENTER,
            outline_width=3,
            shadow=True,
        ),
        ShapeElement(id="shape-a", rect=Rect(900, 500, 300, 100), corner_radius=8),
        ShapeElement(
            id="shape-b",
            rect=Rect(900, 620, 300, 100),
            shape=ShapeKind.ELLIPSE,
            fill="#00FF00FF",
            stroke_width=4,
            gradient=True,
            gradient_angle=350,
        ),
        ImageElement(id="image-a", rect=Rect(1300, 300, 200, 100), path=Path("img/a.png")),
        ImageElement(id="image-b", rect=Rect(1300, 420, 200, 100), opacity=40),
    ]
    elements = {element.id: element for element in menu.elements}
    text_b = elements["text-b"]
    assert isinstance(text_b, TextElement)
    text_b.font.family, text_b.font.size = ADDED, 30
    play, scenes = elements["btn-play"], elements["btn-scenes"]
    assert isinstance(play, Button) and isinstance(scenes, Button)
    play.style.normal.fill = "#FF0000FF"
    play.style.image_path = Path("img/play.png")
    scenes.style.shape = ShapeKind.ELLIPSE
    return sample_project


def open_window(project: Project) -> MainWindow:
    """The window on ``project``, whose errors fail the test."""
    window = MainWindow(ProjectDocument(project), restore_state=False)
    window.report_error = lambda title, text: pytest.fail(f"{title}: {text}")
    window.ask_save_changes = lambda: pytest.fail("asked about unsaved changes")
    window.resize(1400, 850)
    window.show()
    window.activateWindow()
    QApplication.processEvents()
    return window


@pytest.fixture
def window(qapp: QApplication, project: Project) -> Iterator[MainWindow]:
    window = open_window(project)
    yield window
    window.document.undo_stack.setClean()  # the tests change the project
    window.close()


@pytest.fixture
def added_family(qapp: QApplication, bundled_fonts: Path) -> Iterator[str]:
    font = QFontDatabase.addApplicationFont(str(bundled_fonts / "LiberationSans-Regular.ttf"))
    assert ADDED in QFontDatabase.applicationFontFamilies(font)
    yield ADDED
    QFontDatabase.removeApplicationFont(font)


def select(window: MainWindow, *ids: str) -> None:
    scene = window.current_scene()
    assert scene is not None
    scene.select_ids(ids)
    QApplication.processEvents()


def show(window: MainWindow, tab: str) -> PropertiesPanel:
    window._format_pane.show_page(tab)
    QApplication.processEvents()
    return window._props


def style(window: MainWindow, *ids: str) -> PropertiesPanel:
    """Selects the elements and shows the Style tab."""
    select(window, *ids)
    return show(window, STYLE)


def elements_of(window: MainWindow, *ids: str) -> list[MenuElement]:
    scene = window.current_scene()
    assert scene is not None
    found = {element.id: element for element in scene.menu().elements}
    return [found[element_id] for element_id in ids]


def snapshot(window: MainWindow) -> dict[str, MenuElement]:
    scene = window.current_scene()
    assert scene is not None
    return {element.id: copy.deepcopy(element) for element in scene.menu().elements}


def section(panel: PropertiesPanel, title: str) -> FormSection:
    [found] = [s for s in panel.findChildren(FormSection) if s.box.title() == title]
    return found


def row(scope: QWidget, label: str) -> QWidget:
    """The field of the first row called ``label`` under ``scope``, or its check box."""
    for form in scope.findChildren(QFormLayout):
        for index in range(form.rowCount()):
            name = form.itemAt(index, QFormLayout.ItemRole.LabelRole)
            held = form.itemAt(index, QFormLayout.ItemRole.FieldRole)
            if name is None or held is None:
                continue
            if isinstance(text := name.widget(), QLabel) and text.text() == label:
                return held.widget()
    [box] = [box for box in scope.findChildren(QCheckBox) if box.text() == label]
    return box


def field(panel: PropertiesPanel, title: str, label: str) -> QWidget:
    return row(section(panel, title), label)


def state_page(panel: PropertiesPanel, index: int) -> QWidget:
    [tabs] = panel.findChildren(QTabWidget, "buttonStates")
    return tabs.widget(index)


def path_row(held: QWidget) -> tuple[QLineEdit, QToolButton]:
    """The field of a file and the button that empties it."""
    edit = held.findChild(QLineEdit)
    assert edit is not None
    [remove] = [b for b in held.findChildren(QToolButton) if b.text() == "×"]
    return edit, remove


def shown(widget: QWidget) -> Any:
    """What a field shows; ``None`` when it says that the values differ."""
    if isinstance(widget, QSpinBox):
        line = widget.lineEdit()
        return (
            None
            if not widget.text() and line.placeholderText() == "(plusieurs)"
            else widget.value()
        )
    if isinstance(widget, QCheckBox):
        state = widget.checkState()
        return None if state == Qt.CheckState.PartiallyChecked else state == Qt.CheckState.Checked
    if isinstance(widget, QFontComboBox):
        line = widget.lineEdit()
        return None if line.placeholderText() == "(plusieurs)" else widget.currentFont().family()
    if isinstance(widget, QComboBox):
        return None if widget.currentIndex() < 0 else widget.currentText()
    assert isinstance(widget, ColorButton)
    return None if widget.shown_code() == "(plusieurs)" else widget.color()


def give(widget: QWidget, value: Any) -> None:
    """Gives ``value`` to a field as the user does: typed and entered in a number, clicked in a
    check box, chosen in a list or in the picker of a color.
    """
    if isinstance(widget, QSpinBox):
        widget.setFocus()
        widget.selectAll()
        QTest.keyClicks(widget, str(value))
        QTest.keyClick(widget, Qt.Key.Key_Return)
    elif isinstance(widget, QCheckBox):
        widget.click()
        assert widget.isChecked() is value
    elif isinstance(widget, QComboBox):
        index = widget.findText(value)
        assert index >= 0, value
        widget.setCurrentIndex(index)
        widget.activated.emit(index)
    else:
        assert isinstance(widget, ColorButton)
        widget.set_color(value, notify=True)
    QApplication.processEvents()


def notes(panel: PropertiesPanel, title: str) -> list[str]:
    """What the section says of the elements that its rows set."""
    found = section(panel, title).box.findChildren(QLabel)
    return [label.text() for label in found if label.text().startswith("Appliqué à")]


def type_over(spin: QWidget, text: str) -> None:
    """Types ``text`` over the number of a box, without entering it."""
    assert isinstance(spin, QSpinBox)
    spin.setFocus()
    spin.selectAll()
    QTest.keyClicks(spin, text)


# --------------------------------------------------------------------------- #
# The sections and rows
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize(
    "pair", [TEXTS, SHAPES, IMAGES, BUTTONS], ids=["texts", "shapes", "images", "buttons"]
)
def test_two_elements_of_a_kind_have_the_rows_of_one(
    window: MainWindow, pair: tuple[str, str]
) -> None:
    alone = sections(style(window, pair[0]), STYLE)
    assert alone
    panel = style(window, *pair)
    assert sections(panel, STYLE) == alone
    assert not any(notes(panel, title) for title, _rows in alone)  # all have each row


def test_elements_of_several_kinds_have_the_rows_of_each(window: MainWindow) -> None:
    panel = style(window, *ONE_OF_EACH)
    assert [title for title, _rows in sections(panel, STYLE)] == [
        "Police",
        "Contour",
        "Apparence (3 états)",
        "Remplissage et contour",
        "Dégradé",
        "Ombre",
        "Opacité",
    ]
    rows = dict(sections(panel, STYLE))
    assert rows["Police"] == ["Police", "Taille", "Gras", "Italique", "Couleur", "Alignement"]
    assert rows["Ombre"][0] == "Ombre"
    assert {title: notes(panel, title) for title in rows} == {
        "Police": ["Appliqué à : 1 texte, 1 bouton", "Appliqué à : 1 texte"],
        "Apparence (3 états)": ["Appliqué à : 1 bouton"],
        "Contour": ["Appliqué à : 1 texte, 1 bouton"],
        "Remplissage et contour": ["Appliqué à : 1 forme"],
        "Dégradé": ["Appliqué à : 1 forme"],
        "Ombre": ["Appliqué à : 1 texte, 1 forme, 1 bouton"],
        "Opacité": ["Appliqué à : 1 image"],
    }


def test_a_font_that_all_have_is_said_of_no_one_in_particular(window: MainWindow) -> None:
    panel = style(window, *TEXTS, *BUTTONS)
    assert notes(panel, "Police") == ["Appliqué à : 2 textes"]  # before the color
    assert notes(panel, "Apparence (3 états)") == ["Appliqué à : 2 boutons"]
    panel = style(window, *TEXTS, "shape-a")
    assert notes(panel, "Police") == ["Appliqué à : 2 textes"]  # once: the color follows it


def test_the_other_tabs_keep_the_commands_of_the_selection(window: MainWindow) -> None:
    select(window, *ONE_OF_EACH)
    panel = show(window, PROPERTIES)

    def said(start: str) -> list[QLabel]:
        return [label for label in panel.findChildren(QLabel) if label.text().startswith(start)]

    [message] = said("4 éléments sélectionnés.\nPour changer")
    [box] = said("Zone de la sélection")
    assert message.isVisibleTo(window) and box.isVisibleTo(window)
    assert not sections(panel)  # the style is built when first shown

    show(window, STYLE)
    [header] = said("4 éléments sélectionnés. Chaque réglage")
    assert header.isVisibleTo(window)
    assert not message.isVisibleTo(window) and not box.isVisibleTo(window)
    for tab in (NAVIGATION, PROPERTIES):
        show(window, tab)
        assert message.isVisibleTo(window) and box.isVisibleTo(window)
        assert not header.isVisibleTo(window)
        assert not any(s.isVisibleTo(window) for s in panel.findChildren(FormSection))
    show(window, STYLE)
    assert header.isVisibleTo(window)
    assert all(s.isVisibleTo(window) for s in panel.findChildren(FormSection))
    assert not said("Cet élément n'a pas de réglages")


# --------------------------------------------------------------------------- #
# Mixed values, and what a value given writes
# --------------------------------------------------------------------------- #
def test_values_that_differ_say_so(window: MainWindow, added_family: str) -> None:
    panel = style(window, *TEXTS, *BUTTONS, *SHAPES)
    assert shown(field(panel, "Police", "Police")) is None
    assert shown(field(panel, "Police", "Taille")) is None
    assert shown(field(panel, "Police", "Gras")) is None  # the buttons are bold, not the texts
    assert shown(field(panel, "Police", "Italique")) is False
    assert shown(field(panel, "Police", "Couleur")) is None
    assert shown(field(panel, "Police", "Alignement")) is None
    assert shown(field(panel, "Contour", "Épaisseur du contour")) is None
    assert shown(field(panel, "Ombre", "Ombre")) is None
    assert shown(field(panel, "Apparence (3 états)", "Forme")) is None
    assert shown(field(panel, "Remplissage et contour", "Remplissage")) is None
    normal, selected = state_page(panel, 0), state_page(panel, 1)
    assert shown(row(normal, "Fond")) is None
    [play] = elements_of(window, "btn-play")
    assert shown(row(selected, "Fond")) == play.style.selected.fill
    picture, _remove = path_row(field(panel, "Apparence (3 états)", "Image des trois états"))
    assert picture.text() == "" and picture.placeholderText() == "(plusieurs)"
    of_state, _remove = path_row(row(normal, "Image"))
    assert of_state.text() == "" and of_state.placeholderText() == "(celle des trois états)"


def test_a_number_box_of_values_that_differ_says_so_to_screen_readers(
    window: MainWindow,
) -> None:
    """A screen reader also reads the number that the box holds, which is not that of all."""
    size = field(style(window, *TEXTS), "Police", "Taille")
    assert said(size) == "Taille (plusieurs)"
    told = QAccessible.queryAccessibleInterface(size).text(QAccessible.Text.Description)
    assert told.startswith("Les valeurs diffèrent")
    give(size, 40)
    assert said(size) == "Taille"


@dataclasses.dataclass(frozen=True)
class Given:
    """A row of the tab, the field that it sets, the elements that have it and what is given."""

    title: str
    label: str
    field: str
    ids: tuple[str, ...]
    given: Any
    stored: Any = None  # when the field holds another thing than what is chosen
    state: int | None = None  # the page of the look of a button whose row it is

    def value(self) -> Any:
        return self.given if self.stored is None else self.stored

    def path_in(self, element: MenuElement) -> str:
        """Where ``element`` keeps the field: a button has the outline and the shadow of its label
        in its style.
        """
        if isinstance(element, Button) and self.title in ("Contour", "Ombre"):
            return f"style.text_{self.field}"
        return self.field

    def widget(self, panel: PropertiesPanel) -> QWidget:
        if self.state is None:
            return field(panel, self.title, self.label)
        return row(state_page(panel, self.state), self.label)


ALL = (*TEXTS, *SHAPES, *IMAGES, *BUTTONS)
GIVEN = [
    Given("Police", "Taille", "font.size", (*TEXTS, *BUTTONS), 64),
    Given("Police", "Gras", "font.bold", (*TEXTS, *BUTTONS), True),
    Given("Police", "Italique", "font.italic", (*TEXTS, *BUTTONS), True),
    Given("Police", "Couleur", "color", TEXTS, "#010203FF"),
    Given("Police", "Alignement", "align", TEXTS, "Droite", TextAlign.RIGHT),
    Given("Contour", "Contour", "outline_color", (*TEXTS, *BUTTONS), "#AABBCCDD"),
    Given("Contour", "Épaisseur du contour", "outline_width", (*TEXTS, *BUTTONS), 12),
    Given("Remplissage et contour", "Remplissage", "fill", SHAPES, "#0A0B0C80"),
    Given("Remplissage et contour", "Contour", "stroke_color", SHAPES, "#0A0B0CFF"),
    Given("Remplissage et contour", "Épaisseur", "stroke_width", SHAPES, 9),
    Given("Remplissage et contour", "Rayon des coins", "corner_radius", SHAPES, 33),
    Given("Dégradé", "Couleur de fin", "gradient_color", SHAPES, "#AABBCCDD"),
    Given("Dégradé", "Angle du dégradé", "gradient_angle", SHAPES, 45),
    Given("Ombre", "Ombre", "shadow", (*TEXTS, *SHAPES, *BUTTONS), True),
    Given("Ombre", "Décalage horizontal", "shadow_dx", (*TEXTS, *SHAPES, *BUTTONS), -25),
    Given("Ombre", "Flou", "shadow_blur", (*TEXTS, *SHAPES, *BUTTONS), 14),
    Given("Opacité", "Opacité", "opacity", IMAGES, 65),
    Given("Apparence (3 états)", "Forme", "style.shape", BUTTONS, "Étoile", ShapeKind.STAR),
    Given(
        "Apparence (3 états)",
        "Ajustement",
        "style.image_fit",
        BUTTONS,
        "Étirer",
        FitMode.STRETCH,
    ),
    Given("Apparence (3 états)", "Fond", "style.normal.fill", BUTTONS, "#0A0B0C80", state=0),
    Given("Apparence (3 états)", "Épaisseur", "style.activated.border_width", BUTTONS, 7, state=2),
    Given("Apparence (3 états)", "Rayon des coins", "style.corner_radius", BUTTONS, 33),
]


@pytest.mark.parametrize("given", GIVEN, ids=lambda g: f"{g.title}-{g.field}")
def test_a_value_reaches_every_element_that_has_the_field_as_one_step(
    window: MainWindow, given: Given
) -> None:
    panel = style(window, *ALL)
    before = snapshot(window)
    stack = window.document.undo_stack
    widget = given.widget(panel)
    first = shown(widget)
    give(widget, given.given)
    after = snapshot(window)
    for element_id, element in after.items():
        if element_id in given.ids:
            assert get_by_path(element, given.path_in(element)) == given.value(), element_id
        else:
            assert element == before[element_id], element_id
    assert shown(widget) == given.given
    assert stack.count() == 1 and stack.undoText() == given.label
    stack.undo()
    QApplication.processEvents()
    assert snapshot(window) == before and shown(widget) == first
    stack.redo()
    QApplication.processEvents()
    assert snapshot(window) == after and shown(widget) == given.given


def test_locked_elements_are_set_too_and_hidden_ones_cannot_be_selected(
    window: MainWindow,
) -> None:
    """A locked element is selected, and set, with its group; a hidden one is left out of the
    selection, even as a member of a group whose others are selected.
    """
    scene = window.current_scene()
    assert scene is not None
    doc, menu_id = window.document, scene.menu_id
    assert group_elements(doc, menu_id, ["text-a", "text-b", "shape-a"])
    for element_id, field_name, value in (("text-a", "locked", True), ("text-b", "visible", False)):
        command = SetFieldCommand.for_element(doc, menu_id, element_id, field_name, value, "")
        doc.undo_stack.push(command)
    panel = style(window, "shape-a")
    give(field(panel, "Police", "Taille"), 70)
    assert [e.font.size for e in elements_of(window, "text-a", "text-b")] == [70, 30]


def test_a_color_is_given_to_all_even_as_the_one_that_the_picker_started_from(
    window: MainWindow,
) -> None:
    elements_of(window, "text-b")[0].shadow_color = "#FF0000FF"
    panel = style(window, "text-a", "text-b", "shape-a", "btn-play")
    button = field(panel, "Ombre", "Couleur de l'ombre")
    assert isinstance(button, ColorButton)
    # "#00000099" is the shadow of all but one, which the picker starts from
    assert shown(button) is None and button.color() == "#00000099"
    button.set_color("#00000099", notify=True)
    assert {e.shadow_color for e in elements_of(window, "text-a", "text-b", "shape-a")} == {
        "#00000099"
    }
    assert shown(button) == "#00000099"
    assert window.document.undo_stack.count() == 1


# --------------------------------------------------------------------------- #
# Numbers
# --------------------------------------------------------------------------- #
def sizes(window: MainWindow) -> list[int]:
    return [e.font.size for e in elements_of(window, *TEXTS, *BUTTONS)]


def test_the_arrows_move_each_number_from_its_own_value(window: MainWindow) -> None:
    panel = style(window, *TEXTS, *BUTTONS)
    spin = field(panel, "Police", "Taille")
    assert isinstance(spin, QSpinBox)
    stack = window.document.undo_stack
    assert sizes(window) == [48, 30, 40, 40]
    spin.stepUp()
    spin.stepUp()
    assert sizes(window) == [50, 32, 42, 42] and shown(spin) is None
    assert stack.count() == 1
    stack.undo()
    assert sizes(window) == [48, 30, 40, 40]
    stack.redo()
    assert sizes(window) == [50, 32, 42, 42]
    stack.undo()
    # back where the steps started: no step left
    spin.stepDown()
    spin.stepUp()
    assert sizes(window) == [48, 30, 40, 40] and stack.count() == 0


def test_the_arrows_of_an_angle_wrap_round_and_stop_elsewhere_at_the_ends(
    window: MainWindow,
) -> None:
    [shape_a] = elements_of(window, "shape-a")
    shape_a.gradient = True  # the angle is enabled as long as one has the gradient
    panel = style(window, *SHAPES)
    angle = field(panel, "Dégradé", "Angle du dégradé")
    assert isinstance(angle, QSpinBox)
    angle.stepBy(20)
    assert [e.gradient_angle for e in elements_of(window, *SHAPES)] == [110, 10]

    stroke = field(panel, "Remplissage et contour", "Épaisseur")
    assert isinstance(stroke, QSpinBox)
    stroke.stepBy(-2)  # from 0 and 4: the first is at the end already
    assert [e.stroke_width for e in elements_of(window, *SHAPES)] == [0, 2]


def test_a_value_beyond_the_offered_range_never_moves_against_the_arrow(
    window: MainWindow,
) -> None:
    elements_of(window, "text-b")[0].outline_width = 60  # offered up to 50
    panel = style(window, *TEXTS)
    spin = field(panel, "Contour", "Épaisseur du contour")
    assert isinstance(spin, QSpinBox)
    spin.stepUp()
    assert [e.outline_width for e in elements_of(window, *TEXTS)] == [1, 60]
    spin.stepDown()
    spin.stepDown()
    assert [e.outline_width for e in elements_of(window, *TEXTS)] == [0, 58]


@pytest.mark.parametrize("end", ["enter", "leave", "save", "selection"])
def test_the_number_of_the_picker_typed_is_written(window: MainWindow, end: str) -> None:
    """40, the commonest size, is the value that the field holds while they differ: Qt takes it
    for no change.
    """
    panel = style(window, *TEXTS, *BUTTONS)
    spin = field(panel, "Police", "Taille")
    assert isinstance(spin, QSpinBox)
    spin.setFocus()
    QTest.keyClicks(spin, "40")
    assert sizes(window) == [48, 30, 40, 40]  # not at each digit
    if end == "enter":
        QTest.keyClick(spin, Qt.Key.Key_Return)
    elif end == "leave":
        spin.clearFocus()
    elif end == "save":
        enter_typed_field(window)
    else:
        select(window, "image-a")
    QApplication.processEvents()
    assert sizes(window) == [40] * 4
    assert window.document.undo_stack.count() == 1


@pytest.mark.parametrize("ids", [TEXTS, ("text-a", "btn-play")], ids=["mixed", "same"])
def test_a_number_typed_and_left_with_the_selection_is_written_once(
    window: MainWindow, ids: tuple[str, str]
) -> None:
    if ids != TEXTS:  # both alike
        for element in elements_of(window, *ids):
            element.font.size = 48
    panel = style(window, *ids)
    spin = field(panel, "Police", "Taille")
    assert isinstance(spin, QSpinBox)
    spin.setFocus()
    spin.selectAll()
    QTest.keyClicks(spin, "55")
    select(window, "image-a")
    assert [e.font.size for e in elements_of(window, *ids)] == [55, 55]
    assert window.document.undo_stack.count() == 1


@pytest.mark.parametrize("end", ["selection", "save"])
def test_one_digit_typed_over_the_whole_text_is_written(window: MainWindow, end: str) -> None:
    """With the unit selected too (a triple click), Qt puts it back and forgets that the line was
    changed: the number is typed all the same.
    """
    panel = style(window, *TEXTS)
    spin = field(panel, "Ombre", "Flou")  # "6 px" for both
    assert isinstance(spin, QSpinBox)
    spin.setFocus()
    spin.lineEdit().selectAll()  # the unit too
    QTest.keyClicks(spin, "9")
    if end == "save":
        enter_typed_field(window)
    else:
        select(window, "image-a")
    QApplication.processEvents()
    assert [e.shadow_blur for e in elements_of(window, *TEXTS)] == [9, 9]
    assert window.document.undo_stack.count() == 1


def test_a_number_being_typed_stays_while_the_menu_is_reordered(window: MainWindow) -> None:
    """The values then come in another order, but they have not changed."""
    panel = style(window, *TEXTS)
    size = field(panel, "Police", "Taille")
    type_over(size, "25")
    scene = window.current_scene()
    assert scene is not None
    assert ops.reorder_elements(window.document, scene.menu_id, ["text-a"], "front")
    QApplication.processEvents()
    QTest.keyClick(size, Qt.Key.Key_Return)
    assert [e.font.size for e in elements_of(window, *TEXTS)] == [25, 25]


@pytest.mark.parametrize("hidden_by", ["another tab", "the pane switched off"])
def test_a_number_typed_is_taken_when_its_box_is_hidden(window: MainWindow, hidden_by: str) -> None:
    """The box is hidden before it loses the focus, and Qt then reads what is typed: typed as the
    number that the blank box holds, which Qt takes for unchanged, it is given to all the same.
    """
    panel = style(window, *TEXTS, *BUTTONS)
    type_over(field(panel, "Police", "Taille"), "40")  # that of the buttons, the commonest
    if hidden_by == "another tab":
        QTest.mouseClick(window._format_pane.tabs[PROPERTIES], Qt.MouseButton.LeftButton)
    else:
        window.act_format_pane.trigger()
    QApplication.processEvents()
    assert sizes(window) == [40] * 4
    assert window.document.undo_stack.count() == 1


def test_a_typed_number_that_an_arrow_leaves_as_it_is_is_given_to_all(window: MainWindow) -> None:
    """The blank box holds one of the values: at an end of the range, a step from that one
    changes nothing for Qt.
    """
    ids = ("text-a", "text-b", "shape-a")
    for element, blur in zip(elements_of(window, *ids), (0, 0, 7), strict=True):
        assert isinstance(element, (TextElement, ShapeElement))
        element.shadow, element.shadow_blur = True, blur
    panel = style(window, *ids)
    spin = field(panel, "Ombre", "Flou")
    type_over(spin, "0")
    QTest.keyClick(spin, Qt.Key.Key_Down)
    assert [e.shadow_blur for e in elements_of(window, *ids)] == [0, 0, 0]
    assert window.document.undo_stack.count() == 1


def test_a_family_typed_and_left_with_the_selection_is_written(
    window: MainWindow, added_family: str
) -> None:
    panel = style(window, *TEXTS, *BUTTONS)
    family = field(panel, "Police", "Police")
    assert isinstance(family, QFontComboBox)
    family.setFocus()
    QTest.keyClicks(family.lineEdit(), ADDED)
    select(window, "image-a")
    assert [e.font.family for e in elements_of(window, *TEXTS, *BUTTONS)] == [ADDED] * 4
    assert window.document.undo_stack.count() == 1


def test_a_family_typed_gives_way_to_an_undo_of_a_family(
    window: MainWindow, added_family: str
) -> None:
    """As a number typed: what was typed before an Undo that changes one of the families is not
    written over it when the list is left, which would drop the Redo.
    """
    scene = window.current_scene()
    assert scene is not None
    doc = window.document
    was = elements_of(window, "text-a")[0].font.family
    assert was != added_family
    command = SetFieldCommand.for_element(
        doc, scene.menu_id, "text-a", "font.family", "Courier New", "Police"
    )
    doc.undo_stack.push(command)
    family = field(style(window, *TEXTS), "Police", "Police")
    assert isinstance(family, QFontComboBox)
    family.setFocus()
    family.lineEdit().selectAll()
    QTest.keyClicks(family.lineEdit(), added_family)
    window.act_undo.trigger()
    QApplication.processEvents()
    family.lineEdit().clearFocus()
    QApplication.processEvents()
    assert [e.font.family for e in elements_of(window, *TEXTS)] == [was, added_family]
    assert doc.undo_stack.canRedo()


def test_a_family_chosen_in_the_list_is_given_to_all(window: MainWindow, added_family: str) -> None:
    panel = style(window, *TEXTS, *BUTTONS)
    family = field(panel, "Police", "Police")
    assert isinstance(family, QFontComboBox)
    give(family, ADDED)
    assert [e.font.family for e in elements_of(window, *TEXTS, *BUTTONS)] == [ADDED] * 4
    assert family.lineEdit().text() == ADDED
    stack = window.document.undo_stack
    assert stack.count() == 1
    stack.undo()
    assert [e.font.family for e in elements_of(window, "text-a", "text-b")] == ["Arial", ADDED]
    assert shown(family) is None and family.lineEdit().text() == ""
    stack.redo()
    assert family.lineEdit().text() == ADDED  # also after showing none


# --------------------------------------------------------------------------- #
# A number typed and not entered, at an undo or a redo
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize(
    ("ids", "switch", "chosen", "number"),
    [
        (("text-a", "shape-a"), ("Ombre", "Ombre"), True, ("Ombre", "Flou")),
        (
            BUTTONS,
            ("Apparence (3 états)", "Forme"),
            "Rectangle",
            ("Apparence (3 états)", "Rayon des coins"),
        ),
    ],
    ids=["shadow", "radius"],
)
def test_an_undo_that_greys_a_row_writes_nothing_typed_in_it(
    window: MainWindow,
    ids: tuple[str, ...],
    switch: tuple[str, str],
    chosen: Any,
    number: tuple[str, str],
) -> None:
    """The box loses the focus while the step is undone: entering what it holds then would drop
    the steps to redo.
    """
    if ids == BUTTONS:  # two ellipses, which have no corners
        [play] = elements_of(window, "btn-play")
        assert isinstance(play, Button)
        play.style.shape = ShapeKind.ELLIPSE
    panel = style(window, *ids)
    before = snapshot(window)
    give(field(panel, *switch), chosen)
    type_over(field(panel, *number), "20")
    window.act_undo.trigger()
    QApplication.processEvents()
    assert not field(panel, *number).isEnabled()
    assert snapshot(window) == before
    stack = window.document.undo_stack
    assert stack.count() == 1 and stack.canRedo()


def test_a_redo_that_greys_a_row_writes_nothing_typed_in_it(window: MainWindow) -> None:
    panel = style(window, "text-a", "shape-a")
    shadow = field(panel, "Ombre", "Ombre")
    give(shadow, True)
    give(shadow, False)
    window.act_undo.trigger()
    QApplication.processEvents()
    type_over(field(panel, "Ombre", "Flou"), "20")
    window.act_redo.trigger()  # the last step: nothing left to redo, but the row is greyed
    QApplication.processEvents()
    assert [e.shadow_blur for e in elements_of(window, "text-a", "shape-a")] == [6, 6]
    stack = window.document.undo_stack
    assert stack.count() == 2 and stack.index() == 2


@pytest.mark.parametrize("elsewhere", [False, True], ids=["of the elements", "of another menu"])
def test_an_undo_forgets_a_number_typed_and_not_entered(
    window: MainWindow, elsewhere: bool
) -> None:
    """Entered once the box is left, it would drop the steps to redo."""
    panel = style(window, *TEXTS)
    doc = window.document
    if elsewhere:  # a step that the form does not show
        other = doc.project.menus[1]
        button_id = other.elements[0].id
        doc.undo_stack.push(
            SetFieldCommand.for_element(doc, other.id, button_id, "label", "X", "Libellé")
        )
    else:
        give(field(panel, "Police", "Italique"), True)
    size = field(panel, "Police", "Taille")
    type_over(size, "22")
    window.act_undo.trigger()
    QApplication.processEvents()
    after_undo = shown(size)
    view = window.current_view()
    assert view is not None
    view.setFocus()
    QApplication.processEvents()
    assert [e.font.size for e in elements_of(window, *TEXTS)] == [48, 30]
    assert doc.undo_stack.count() == 1 and doc.undo_stack.canRedo()
    assert after_undo is None  # "(plusieurs)" again at once


# --------------------------------------------------------------------------- #
# What writes nothing
# --------------------------------------------------------------------------- #
def walk(window: MainWindow, panel: PropertiesPanel) -> None:
    """Gives the keyboard to each field in turn and presses Return in each number and line."""
    numbers = 0
    for widget in panel.findChildren(QWidget):
        if widget.focusPolicy() == Qt.FocusPolicy.NoFocus or not widget.isVisibleTo(window):
            continue
        widget.setFocus()
        QApplication.processEvents()
        if isinstance(widget, (QSpinBox, QLineEdit)):
            numbers += isinstance(widget, QSpinBox) and widget.hasFocus()
            QTest.keyClick(widget, Qt.Key.Key_Return)
    assert numbers  # the fields were reached


@pytest.mark.parametrize(
    "ids", [(*TEXTS, *SHAPES, *IMAGES, *BUTTONS), TEXTS], ids=["mixed", "alike"]
)
def test_looking_writes_nothing(
    window: MainWindow, ids: tuple[str, ...], added_family: str
) -> None:
    before = snapshot(window)
    stack = window.document.undo_stack
    panel = style(window, *ids)
    walk(window, panel)
    for tab in (PROPERTIES, NAVIGATION, STYLE):
        show(window, tab)
    walk(window, panel)
    select(window, "image-a")
    select(window, *ids)
    select(window)
    assert stack.count() == 0 and stack.isClean()
    assert snapshot(window) == before


def test_looking_keeps_what_can_be_redone(window: MainWindow) -> None:
    panel = style(window, *ALL)
    give(field(panel, "Police", "Taille"), 64)
    stack = window.document.undo_stack
    stack.undo()
    QApplication.processEvents()
    walk(window, panel)
    select(window, "image-a")
    assert stack.canRedo()


# --------------------------------------------------------------------------- #
# Pictures and dependent rows
# --------------------------------------------------------------------------- #
def test_removing_the_picture_of_buttons_that_differ_removes_all(window: MainWindow) -> None:
    panel = style(window, *BUTTONS)
    edit, remove = path_row(field(panel, "Apparence (3 états)", "Image des trois états"))
    remove.click()
    QApplication.processEvents()
    play, scenes = elements_of(window, *BUTTONS)
    assert play.style.image_path is None and scenes.style.image_path is None
    assert edit.text() == "" and edit.placeholderText() == "(aucune — boîte seule)"
    stack = window.document.undo_stack
    assert stack.count() == 1
    stack.undo()
    assert elements_of(window, "btn-play")[0].style.image_path == Path("img/play.png")


def test_removing_the_picture_of_buttons_without_one_writes_nothing(window: MainWindow) -> None:
    panel = style(window, "btn-extras", "btn-scenes")
    _edit, remove = path_row(field(panel, "Apparence (3 états)", "Image des trois états"))
    remove.click()
    assert window.document.undo_stack.count() == 0


def test_the_rows_of_an_effect_wait_for_one_element_to_have_it(window: MainWindow) -> None:
    for element in elements_of(window, *TEXTS, "shape-a", "shape-b"):
        element.shadow = False
    panel = style(window, "text-a", "text-b", "shape-a")
    fields = [field(panel, "Ombre", name) for name in ("Couleur de l'ombre", "Flou")]
    assert not any(each.isEnabled() for each in fields)
    give(field(panel, "Ombre", "Ombre"), True)
    assert all(each.isEnabled() for each in fields)
    window.document.undo_stack.undo()
    QApplication.processEvents()
    assert not any(each.isEnabled() for each in fields)


def test_the_radius_waits_for_a_shape_that_has_corners(window: MainWindow) -> None:
    [shape_a] = elements_of(window, "shape-a")
    shape_a.shape = ShapeKind.ELLIPSE
    panel = style(window, *SHAPES)
    radius = field(panel, "Remplissage et contour", "Rayon des coins")
    assert not radius.isEnabled()
    panel = style(window, "btn-play", "btn-scenes")  # a rectangle and an ellipse
    assert field(panel, "Apparence (3 états)", "Rayon des coins").isEnabled()


# --------------------------------------------------------------------------- #
# Elsewhere
# --------------------------------------------------------------------------- #
def test_the_buttons_of_a_pop_up_menu_have_their_style(window: MainWindow) -> None:
    title = window.document.project.titles[0]
    popup_id = ops.add_popup(window.document, title.id)
    window.open_menu(popup_id)
    QApplication.processEvents()
    scene = window.current_scene()
    assert scene is not None and scene.menu_id == popup_id
    buttons = [e.id for e in scene.menu().elements if isinstance(e, Button)][:2]
    assert len(buttons) == 2
    count = window.document.undo_stack.count()
    panel = style(window, *buttons)
    give(field(panel, "Police", "Taille"), 33)
    assert [e.font.size for e in elements_of(window, *buttons)] == [33, 33]
    assert window.document.undo_stack.count() == count + 1


@pytest.mark.parametrize("ids", [TEXTS, ("text-a", "btn-play")], ids=["differ", "alike"])
def test_a_window_destroyed_with_the_font_list_in_use_raises_nothing(
    qapp: QApplication,
    project: Project,
    clean_up_now: Callable[[], None],
    monkeypatch: pytest.MonkeyPatch,
    ids: tuple[str, ...],
) -> None:
    """The line of the list goes before the list, which is then left."""
    errors: list[BaseException] = []
    monkeypatch.setattr(sys, "excepthook", lambda _kind, error, _trace: errors.append(error))
    window = open_window(project)
    family = field(style(window, *ids), "Police", "Police")
    family.setFocus()
    assert family.hasFocus()
    clean_up_now()  # destroys the window, as at the end of every test
    assert errors == []


# --------------------------------------------------------------------------- #
# The command
# --------------------------------------------------------------------------- #
@pytest.fixture
def doc(project: Project) -> ProjectDocument:
    return ProjectDocument(project)


def command(
    doc: ProjectDocument, values: dict[str, int], *, field: str = "font.size", **options: bool
) -> SetElementsFieldCommand:
    return SetElementsFieldCommand(doc, doc.project.menus[0].id, field, values, "Taille", **options)


def test_the_command_that_changes_nothing_says_so(doc: ProjectDocument) -> None:
    assert command(doc, {"text-a": 48, "text-b": 30}).changes_nothing
    assert not command(doc, {"text-a": 48, "text-b": 31}).changes_nothing


def test_consecutive_changes_of_one_field_of_the_same_elements_merge(
    doc: ProjectDocument,
) -> None:
    stack = doc.undo_stack
    stack.push(command(doc, {"text-a": 50, "text-b": 32}, mergeable=True))
    stack.push(command(doc, {"text-a": 52, "text-b": 34}, mergeable=True))
    assert stack.count() == 1
    stack.push(command(doc, {"text-a": 48, "text-b": 30}, mergeable=True))
    assert stack.count() == 0  # back where it was: nothing to undo

    stack.push(command(doc, {"text-a": 50, "text-b": 32}, mergeable=True))
    stack.push(command(doc, {"text-a": 52}, mergeable=True))  # other elements
    stack.push(command(doc, {"text-a": 2}, field="outline_width", mergeable=True))
    stack.push(command(doc, {"text-a": 3}, field="outline_width"))  # not mergeable
    assert stack.count() == 4


def test_the_command_says_when_its_elements_are_gone(doc: ProjectDocument) -> None:
    change = command(doc, {"text-a": 50, "text-b": 32})
    assert change.has_target()
    ops.delete_elements(doc, doc.project.menus[0].id, ["text-b"])
    assert not change.has_target()
