"""The inspector edits the graphic effects of the elements: the outline and the shadow of a text
and of the label of a button, the opacity of an image, the rotation, the gradient and the shadow of
a shape.

Each row is driven as the user drives it, in the window and without a modal dialog: a color is given
to its button as the color picker gives it.
"""

from __future__ import annotations

import dataclasses
import sys
from collections.abc import Iterator
from functools import partial
from operator import attrgetter
from typing import Any

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QPainter
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFormLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QSpinBox,
    QWidget,
)

from bdstyler.gui import properties_panel
from bdstyler.gui.commands import SetFieldCommand
from bdstyler.gui.design import theme as design_theme
from bdstyler.gui.design import tokens
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.main_window import MainWindow
from bdstyler.gui.properties_panel import ColorButton, FormSection, PropertiesPanel
from bdstyler.gui.shell.inspector import PROPERTIES, STYLE
from bdstyler.models import (
    Button,
    ButtonStyle,
    ImageElement,
    MenuElement,
    Project,
    Rect,
    ShapeElement,
    ShapeKind,
    TextElement,
    validate_project,
)
from bdstyler.models.base import BLUR_LIMIT, OUTLINE_LIMIT, SHADOW_OFFSET_LIMIT

SHADOW_ROWS = ["Ombre", "Couleur de l'ombre", "Décalage horizontal", "Décalage vertical", "Flou"]
#: The sections of the form of each kind of element, tab by tab: the title of each and the name of
#: each row (the label of a field, or the text of a check box), from the top.
FORMS = {
    "text": {
        PROPERTIES: [
            ("Texte", ["Nom", "Contenu", "Nom de la vidéo"]),
            ("Position", ["Visible", "Verrouillé"]),
        ],
        STYLE: [
            ("Police", ["Police", "Taille", "Gras", "Italique", "Couleur", "Alignement"]),
            ("Contour", ["Contour", "Épaisseur du contour"]),
            ("Ombre", SHADOW_ROWS),
        ],
    },
    "image": {
        PROPERTIES: [
            ("Image", ["Nom", "Fichier", "Ajustement"]),
            ("Position", ["Visible", "Verrouillé"]),
        ],
        STYLE: [("Opacité", ["Opacité"])],
    },
    "shape": {
        PROPERTIES: [
            ("Forme", ["Nom", "Type", "Rotation"]),
            ("Position", ["Visible", "Verrouillé"]),
        ],
        STYLE: [
            ("Remplissage et contour", ["Remplissage", "Contour", "Épaisseur", "Rayon des coins"]),
            ("Dégradé", ["Dégradé", "Couleur de fin", "Angle du dégradé"]),
            ("Ombre", SHADOW_ROWS),
        ],
    },
}


@dataclasses.dataclass(frozen=True)
class Row:
    """A row of the form of the element ``element``: the field it edits and a value to give it."""

    element: str
    label: str
    field: str
    given: Any

    def __str__(self) -> str:
        return f"{self.element}-{self.field}"


ROWS = [
    Row("text", "Contour", "outline_color", "#AABBCCDD"),
    Row("text", "Épaisseur du contour", "outline_width", 12),
    Row("text", "Ombre", "shadow", False),
    Row("text", "Couleur de l'ombre", "shadow_color", "#01020304"),
    Row("text", "Décalage horizontal", "shadow_dx", 25),
    Row("text", "Décalage vertical", "shadow_dy", -30),
    Row("text", "Flou", "shadow_blur", 14),
    Row("image", "Opacité", "opacity", 65),
    Row("shape", "Rotation", "rotation", 271),
    Row("shape", "Dégradé", "gradient", False),
    Row("shape", "Couleur de fin", "gradient_color", "#AABBCCDD"),
    Row("shape", "Angle du dégradé", "gradient_angle", 45),
    Row("shape", "Ombre", "shadow", False),
    Row("shape", "Couleur de l'ombre", "shadow_color", "#01020304"),
    Row("shape", "Décalage horizontal", "shadow_dx", 25),
    Row("shape", "Décalage vertical", "shadow_dy", -30),
    Row("shape", "Flou", "shadow_blur", 14),
    Row("button", "Contour", "style.text_outline_color", "#AABBCCDD"),
    Row("button", "Épaisseur du contour", "style.text_outline_width", 12),
    Row("button", "Ombre", "style.text_shadow", False),
    Row("button", "Couleur de l'ombre", "style.text_shadow_color", "#01020304"),
    Row("button", "Décalage horizontal", "style.text_shadow_dx", 25),
    Row("button", "Décalage vertical", "style.text_shadow_dy", -30),
    Row("button", "Flou", "style.text_shadow_blur", 14),
]
NUMBERS = [row for row in ROWS if isinstance(row.given, int) and not isinstance(row.given, bool)]
#: What the editor offers for each number, with its unit: the ranges of the model
#: (``models/base.py``) are wider.
RANGES = {
    "outline_width": (0, 50, " px"),
    "shadow_dx": (-200, 200, " px"),
    "shadow_dy": (-200, 200, " px"),
    "shadow_blur": (0, 50, " px"),
    "opacity": (0, 100, " %"),
    "rotation": (0, 359, "°"),
    "gradient_angle": (0, 359, "°"),
}
#: An element whose effects are all on, the same kind of element without any, a check box of
#: their form and the rows that wait for it; the lines of a form are in the order of its rows.
SWITCHES = [
    ("text", "plain-text", "Ombre", SHADOW_ROWS[1:]),
    ("shape", "plain-shape", "Dégradé", ["Couleur de fin", "Angle du dégradé"]),
    ("shape", "plain-shape", "Ombre", SHADOW_ROWS[1:]),
]


@pytest.fixture
def project(sample_project: Project) -> Project:
    """``sample_project`` with, on its main menu, a text, an image, a shape (an ellipse) and a
    button that hold effects ("text", "image", "shape", "button"), then a text, a shape (a
    rectangle) and a button as they are made, without any ("plain-text", "plain-shape",
    "plain-button").

    No value of an effect is the default of its field, nor what another row of the form shows.
    """
    sample_project.menus[0].elements += [
        TextElement(
            id="text",
            rect=Rect(900, 300, 600, 100),
            outline_color="#102030FF",
            outline_width=7,
            shadow=True,
            shadow_color="#40506070",
            shadow_dx=-12,
            shadow_dy=9,
            shadow_blur=3,
        ),
        ImageElement(id="image", rect=Rect(900, 420, 300, 120), opacity=40),
        ShapeElement(
            id="shape",
            rect=Rect(900, 560, 300, 120),
            shape=ShapeKind.ELLIPSE,
            rotation=33,
            gradient=True,
            gradient_color="#0A0B0CFF",
            gradient_angle=200,
            shadow=True,
            shadow_color="#40506070",
            shadow_dx=-12,
            shadow_dy=9,
            shadow_blur=3,
        ),
        TextElement(id="plain-text", rect=Rect(900, 700, 600, 100)),
        ShapeElement(id="plain-shape", rect=Rect(900, 820, 300, 120)),
        Button(
            id="button",
            rect=Rect(1300, 940, 300, 100),
            label="Bouton",
            style=ButtonStyle(
                text_outline_color="#102030FF",
                text_outline_width=7,
                text_shadow=True,
                text_shadow_color="#40506070",
                text_shadow_dx=-12,
                text_shadow_dy=9,
                text_shadow_blur=3,
            ),
        ),
        Button(id="plain-button", rect=Rect(1620, 940, 280, 100), label="Bouton"),
    ]
    return sample_project


@pytest.fixture
def window(qapp: QApplication, project: Project) -> Iterator[MainWindow]:
    """The window on ``project``, whose errors fail the test."""
    window = MainWindow(ProjectDocument(project), restore_state=False)
    window.report_error = lambda title, text: pytest.fail(f"{title}: {text}")
    window.ask_save_changes = lambda: pytest.fail("asked about unsaved changes")
    window.resize(1400, 850)
    window.show()
    QApplication.processEvents()
    yield window
    window.document.undo_stack.setClean()  # the tests change the project
    window.close()


def select(window: MainWindow, element_id: str) -> MenuElement:
    """Selects the element alone, as a click on it does: the panel shows its form."""
    scene = window.current_scene()
    assert scene is not None
    scene.select_ids([element_id])
    QApplication.processEvents()
    element = scene.menu().get_element(element_id)
    assert element is not None
    return element


def row_names(form: QFormLayout) -> list[str]:
    """The name of each row of a form, from the top: the label of its field, beside it or above
    it, and the text of the check boxes that it holds (the box of a row has no label: its text is
    what "Undo" says).
    """
    names: list[str] = []
    for row in range(form.rowCount()):
        label = form.itemAt(row, QFormLayout.ItemRole.LabelRole)
        if label is not None and isinstance(text := label.widget(), QLabel) and text.text():
            names.append(text.text())
        widgets = []  # a row that spans the form gives its widget for each role
        for role in (QFormLayout.ItemRole.FieldRole, QFormLayout.ItemRole.SpanningRole):
            item = form.itemAt(row, role)
            if item is not None and item.widget() is not None and item.widget() not in widgets:
                widgets.append(item.widget())
        for held in widgets:
            if isinstance(held, QCheckBox):
                names.append(held.text())
            else:
                names += [name.text() for name in held.findChildren(QLabel) if name.buddy()]
                names += [box.text() for box in held.findChildren(QCheckBox)]
    return names


def sections(panel: PropertiesPanel, tab: str | None = None) -> list[tuple[str, list[str]]]:
    """The sections of the form that ``panel`` shows, from the top (those of one tab of the
    inspector, or all): the title of each and the name of its rows.
    """
    found = []
    for section in panel.findChildren(FormSection):
        if tab is None or section.tab == tab:
            found.append((section.box.title(), row_names(section.form)))
    return found


def field(panel: PropertiesPanel, label: str) -> QWidget:
    """The field of the row called ``label`` in the form that ``panel`` shows: the one that has
    that label, beside it or above it, or, for a check box, that text.
    """
    for form in panel.findChildren(QFormLayout):
        for row in range(form.rowCount()):
            name = form.itemAt(row, QFormLayout.ItemRole.LabelRole)
            held = form.itemAt(row, QFormLayout.ItemRole.FieldRole)
            if name is None or held is None:
                continue
            if isinstance(text := name.widget(), QLabel) and text.text() == label:
                return held.widget()
    named = [each for each in panel.findChildren(QLabel) if each.text() == label and each.buddy()]
    if len(named) == 1:
        return named[0].buddy()
    boxes = [box for box in panel.findChildren(QCheckBox) if box.text() == label]
    if len(boxes) == 1:
        return boxes[0]
    raise AssertionError(f"no row called {label!r}")


def spin_box(panel: PropertiesPanel, label: str) -> QSpinBox:
    found = field(panel, label)
    assert isinstance(found, QSpinBox)
    return found


def shown(widget: QWidget) -> Any:
    """What a field shows: the number of a spin box, the state of a check box, the color of a
    color button.
    """
    if isinstance(widget, QSpinBox):
        return widget.value()
    if isinstance(widget, QCheckBox):
        return widget.isChecked()
    assert isinstance(widget, ColorButton)
    return widget.color()


def give(widget: QWidget, value: Any) -> None:
    """Gives ``value`` to a field as the user does: typed in a spin box, clicked in a check box,
    chosen in the picker of a color button.
    """
    if isinstance(widget, QSpinBox):
        widget.setValue(value)
    elif isinstance(widget, QCheckBox):
        assert widget.isChecked() is not value
        widget.click()
    else:
        assert isinstance(widget, ColorButton)
        widget.set_color(value, notify=True)


# --------------------------------------------------------------------------- #
# The rows
# --------------------------------------------------------------------------- #
def test_the_field_of_a_color_leaves_out_the_alpha_of_an_opaque_one(qapp: QApplication) -> None:
    """An "FF" at the end of every code said nothing; a color that is not opaque keeps it."""
    opaque, short, veiled = (ColorButton(code) for code in ("#112233FF", "#112233", "#11223380"))
    for button in (opaque, short, veiled):
        button.resize(200, 30)
    assert opaque.grab().toImage() == short.grab().toImage()  # written the same
    assert (opaque.shown_code(), veiled.shown_code()) == ("#112233", "#11223380")
    assert opaque.text() == opaque.accessibleName() == opaque.color() == "#112233FF"


@pytest.mark.parametrize("color", ["#CCCCCCCC", "#DDDDDDDD"])
def test_the_code_of_a_color_is_whole_in_a_narrow_field(
    qapp: QApplication, monkeypatch: pytest.MonkeyPatch, color: str
) -> None:
    """A form with a long name leaves its fields less room than nine characters of the font take:
    the last letters of a color that is not opaque were cut.
    """
    design_theme.apply(qapp, tokens.theme("blue", "dark"))
    written: list[tuple[int, float]] = []

    class Noting(QPainter):
        def drawText(self, *args: Any) -> None:
            if args[1] == color:
                written.append((self.fontMetrics().horizontalAdvance(color), args[0].width()))
            super().drawText(*args)

    monkeypatch.setattr(properties_panel, "QPainter", Noting)
    button = ColorButton(color)
    button.resize(120, 30)  # the least it takes
    button.grab()
    assert written and written[-1][0] <= written[-1][1], written


def test_the_name_shows_what_the_element_is_called_without_one(window: MainWindow) -> None:
    """The layers call an element without a name by what it shows: the empty field says which,
    and follows what the panel itself writes."""
    select(window, "plain-text")
    name = window._props.findChildren(QLineEdit)[0]
    assert name.text() == "" and name.placeholderText() == "Texte"
    editor = window._props.findChild(QPlainTextEdit)
    assert editor is not None
    editor.setPlainText("Bonne année")
    assert name.placeholderText() == "Bonne année"
    window.document.undo_stack.undo()
    assert name.placeholderText() == "Texte"


@pytest.mark.parametrize("element_id", list(FORMS))
def test_the_form_of_an_element_has_the_rows_of_its_effects(
    window: MainWindow, element_id: str
) -> None:
    select(window, element_id)
    for tab, expected in FORMS[element_id].items():
        assert sections(window._props, tab) == expected


@pytest.mark.parametrize("element_id", list(FORMS))
def test_no_two_rows_of_a_form_have_the_same_name(window: MainWindow, element_id: str) -> None:
    # the name of a row is what "Undo" says of a change made in it
    select(window, element_id)
    labels = [label for _title, rows in sections(window._props) for label in rows]
    assert sorted(set(labels)) == sorted(labels)


@pytest.mark.parametrize("element_id", list(FORMS))
def test_the_inspector_shows_the_rows_of_each_tab_on_that_tab(
    window: MainWindow, element_id: str
) -> None:
    select(window, element_id)
    pane, panel = window._format_pane, window._props
    for tab, expected in FORMS[element_id].items():
        pane.show_page(tab)
        QApplication.processEvents()
        assert pane.isVisible() and pane.current == tab
        assert pane.stack.currentWidget() is panel
        for _title, rows in expected:
            assert all(field(panel, label).isVisibleTo(window) for label in rows)
        for other in set(FORMS[element_id]) - {tab}:  # the rows of the other tab are not shown
            for _title, rows in FORMS[element_id][other]:
                assert not any(field(panel, label).isVisibleTo(window) for label in rows)


@pytest.mark.parametrize("row", ROWS, ids=str)
def test_a_row_shows_its_field_and_a_change_in_it_is_one_undo_step(
    window: MainWindow, row: Row
) -> None:
    element = select(window, row.element)
    stack = window.document.undo_stack
    widget = field(window._props, row.label)
    read = partial(attrgetter(row.field), element)
    held = read()
    assert shown(widget) == held != row.given

    give(widget, row.given)
    assert read() == row.given
    assert stack.count() == 1 and stack.undoText() == row.label
    stack.undo()
    assert read() == held and shown(widget) == held
    stack.redo()
    assert read() == row.given and shown(widget) == row.given


@pytest.mark.parametrize("row", NUMBERS, ids=str)
def test_the_steps_of_a_number_are_one_undo_step(window: MainWindow, row: Row) -> None:
    element = select(window, row.element)
    stack = window.document.undo_stack
    spin = spin_box(window._props, row.label)
    held = spin.value()
    for _ in range(3):
        spin.stepUp()
    assert attrgetter(row.field)(element) == held + 3
    assert stack.count() == 1
    stack.undo()
    assert attrgetter(row.field)(element) == held == spin.value()


@pytest.mark.parametrize("row", NUMBERS, ids=str)
def test_a_number_is_offered_in_the_range_of_the_editor_which_the_model_accepts(
    window: MainWindow, row: Row
) -> None:
    element = select(window, row.element)
    spin = spin_box(window._props, row.label)
    low, high, unit = RANGES[row.field.removeprefix("style.text_")]
    assert (spin.minimum(), spin.maximum(), spin.suffix()) == (low, high, unit)
    for extreme in (low, high):
        spin.setValue(extreme)
        assert attrgetter(row.field)(element) == extreme
        # made again as a project file makes it: nothing is refused
        dataclasses.replace(element.style if isinstance(element, Button) else element)


@pytest.mark.parametrize(
    "label, name", [("Rotation", "rotation"), ("Angle du dégradé", "gradient_angle")]
)
def test_an_angle_goes_round(window: MainWindow, label: str, name: str) -> None:
    shape = select(window, "shape")
    spin = spin_box(window._props, label)
    spin.setValue(358)
    for expected in (359, 0, 1):
        spin.stepUp()
        assert getattr(shape, name) == expected
    for expected in (0, 359):
        spin.stepDown()
        assert getattr(shape, name) == expected


def test_a_value_beyond_what_the_editor_offers_is_left_as_the_project_holds_it(
    window: MainWindow,
) -> None:
    scene = window.current_scene()
    assert scene is not None
    text = scene.menu().get_element("plain-text")
    assert isinstance(text, TextElement)
    # what a project file may hold: the limits of the model
    text.outline_width, text.shadow_blur = OUTLINE_LIMIT, BLUR_LIMIT
    text.shadow_dx, text.shadow_dy = SHADOW_OFFSET_LIMIT, -SHADOW_OFFSET_LIMIT
    select(window, "plain-text")
    stack, panel = window.document.undo_stack, window._props
    assert spin_box(panel, "Flou").value() == 50  # the nearest that the row can show
    assert stack.count() == 0
    give(field(panel, "Ombre"), True)
    stack.undo()  # every row reads the project again
    assert (text.outline_width, text.shadow_blur) == (OUTLINE_LIMIT, BLUR_LIMIT)
    assert (text.shadow_dx, text.shadow_dy) == (SHADOW_OFFSET_LIMIT, -SHADOW_OFFSET_LIMIT)
    assert stack.count() == 1


# --------------------------------------------------------------------------- #
# The rows that wait for a check box
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("on, off, switch, rows", SWITCHES)
def test_the_rows_of_an_effect_wait_for_its_check_box(
    window: MainWindow, on: str, off: str, switch: str, rows: list[str]
) -> None:
    panel, stack = window._props, window.document.undo_stack

    def waiting() -> list[str]:
        """The rows of the form whose field is off, from the top."""
        labels = [label for _title, names in sections(panel) for label in names]
        return [label for label in labels if not field(panel, label).isEnabled()]

    select(window, off)  # no effect is on: the rows of each one wait, and only they do
    assert waiting() == [label for kind, _, _, names in SWITCHES if kind == on for label in names]
    select(window, on)  # another element: its form is made on what it holds
    always = waiting()
    assert always == (["Rayon des coins"] if on == "shape" else [])  # an ellipse has no corners

    give(field(panel, switch), False)
    assert waiting() == always + rows
    stack.undo()
    assert waiting() == always
    stack.redo()
    assert waiting() == always + rows
    give(field(panel, switch), True)
    assert waiting() == always


def test_the_label_of_a_button_has_the_sections_of_a_text_before_its_look(
    window: MainWindow,
) -> None:
    select(window, "button")
    found = sections(window._props, STYLE)
    assert [title for title, _rows in found] == [
        "Police",
        "Contour du texte",
        "Ombre du texte",
        "Apparence (3 états)",
    ]
    assert dict(found[1:3]) == {
        "Contour du texte": ["Contour", "Épaisseur du contour"],
        "Ombre du texte": SHADOW_ROWS,
    }


def test_the_rows_of_the_shadow_of_a_label_wait_for_its_check_box(window: MainWindow) -> None:
    def waiting() -> list[str]:
        return [each for each in SHADOW_ROWS[1:] if not field(window._props, each).isEnabled()]

    select(window, "plain-button")
    assert waiting() == SHADOW_ROWS[1:]
    select(window, "button")
    assert waiting() == []
    give(field(window._props, "Ombre"), False)
    assert waiting() == SHADOW_ROWS[1:]
    window.document.undo_stack.undo()
    assert waiting() == []


# --------------------------------------------------------------------------- #
# The rotation
# --------------------------------------------------------------------------- #
def test_a_shape_of_any_kind_can_be_turned(window: MainWindow) -> None:
    panel = window._props
    for element_id in ("plain-shape", "shape"):  # a rectangle and an ellipse, when the form opens
        select(window, element_id)
        assert field(panel, "Rotation").isEnabled()
    shape = select(window, "plain-shape")
    assert isinstance(shape, ShapeElement)
    kinds = field(panel, "Type")
    assert isinstance(kinds, QComboBox)
    seen = set()
    for index in range(kinds.count()):
        kinds.setCurrentIndex(index)
        kinds.activated.emit(index)
        seen.add(shape.shape)
        assert field(panel, "Rotation").isEnabled(), shape.shape
    assert seen == set(ShapeKind)


# --------------------------------------------------------------------------- #
# The place of a turned shape
# --------------------------------------------------------------------------- #
def place(panel: PropertiesPanel) -> dict[str, QSpinBox]:
    """The four fields of the place and of the size of the element that ``panel`` shows, by what
    each one holds of a rectangle (the name that each has for a screen reader).
    """
    names = {
        "Position horizontale": "x",
        "Position verticale": "y",
        "Largeur": "width",
        "Hauteur": "height",
    }
    found = {
        names[spin.accessibleName()]: spin
        for spin in panel.findChildren(QSpinBox)
        if spin.accessibleName() in names
    }
    assert sorted(found) == sorted(names.values())
    return {name: found[name] for name in names.values()}


def placed(panel: PropertiesPanel) -> Rect:
    """The rectangle that the fields of the place and of the size show."""
    spins = place(panel)
    return Rect(*(spins[name].value() for name in ("x", "y", "width", "height")))


@pytest.mark.parametrize("quarter", [90, 270])
def test_the_place_shown_is_that_of_the_box_which_a_turned_shape_fills(
    window: MainWindow, quarter: int
) -> None:
    shape = select(window, "plain-shape")
    panel, stack = window._props, window.document.undo_stack
    box = Rect(900, 820, 300, 120)
    assert placed(panel) == shape.rect == box

    give(field(panel, "Rotation"), quarter)  # the panel's own change: the fields still follow
    assert shape.rect == box  # turning a shape does not move it
    assert placed(panel) == shape.extent == Rect(990, 730, 120, 300)
    stack.undo()
    assert placed(panel) == shape.extent == box
    stack.redo()
    assert placed(panel) == Rect(990, 730, 120, 300)
    give(field(panel, "Rotation"), 45)  # at any other angle the box does not turn
    assert placed(panel) == shape.extent == box

    select(window, "plain-text")
    shape.rotation = quarter  # as a project file holds it: read when the form is made
    select(window, "plain-shape")
    assert placed(panel) == Rect(990, 730, 120, 300)


@pytest.mark.parametrize("quarter", [90, 270])
def test_a_field_of_the_place_moves_and_sizes_the_box_which_a_turned_shape_fills(
    window: MainWindow, quarter: int
) -> None:
    shape = select(window, "plain-shape")
    panel, stack = window._props, window.document.undo_stack
    give(field(panel, "Rotation"), quarter)
    turned = stack.index()
    spins = place(panel)

    spins["x"].setValue(1000)
    assert shape.extent == Rect(1000, 730, 120, 300)
    assert shape.rect == Rect(910, 820, 300, 120)  # the shape itself, which is drawn turned
    assert stack.undoText() == "Géométrie"
    stack.undo()
    assert stack.index() == turned
    assert placed(panel) == shape.extent == Rect(990, 730, 120, 300)
    stack.redo()
    assert placed(panel) == shape.extent == Rect(1000, 730, 120, 300)

    spins["y"].setValue(700)
    spins["width"].setValue(121)  # the sides now differ by an odd number: no pixel is lost
    spins["height"].setValue(200)
    assert placed(panel) == shape.extent == Rect(1000, 700, 121, 200)
    assert (shape.rect.width, shape.rect.height) == (200, 121)
    assert shape.rotation == quarter


def test_at_any_other_angle_the_fields_of_the_place_are_those_of_the_rectangle(
    window: MainWindow,
) -> None:
    shape = select(window, "shape")  # turned by 33 degrees
    panel = window._props
    assert placed(panel) == shape.rect == Rect(900, 560, 300, 120)
    place(panel)["width"].setValue(280)
    assert shape.rect == shape.extent == Rect(900, 560, 280, 120)


# --------------------------------------------------------------------------- #
# A box that goes beyond the menu
# --------------------------------------------------------------------------- #
#: What the fields of the place offer for an element that lies inside its menu, of 1920 × 1080.
ORDINARY = {"x": (0, 1920), "y": (0, 1080), "width": (1, 1920), "height": (1, 1080)}


def ranges(panel: PropertiesPanel) -> dict[str, tuple[int, int]]:
    """What each field of the place admits: its least and its greatest value."""
    return {name: (spin.minimum(), spin.maximum()) for name, spin in place(panel).items()}


def held(window: MainWindow, element_id: str, rect: Rect, rotation: int = 0) -> ShapeElement:
    """Gives a shape of the main menu its box and its angle as a project file holds them, before
    any form shows it."""
    scene = window.current_scene()
    assert scene is not None
    shape = scene.menu().get_element(element_id)
    assert isinstance(shape, ShapeElement)
    shape.rect, shape.rotation = rect, rotation
    return shape


def out_of_the_frame(window: MainWindow) -> list[str | None]:
    """The elements that the check of the project finds outside the frame of their menu."""
    issues = validate_project(window.document.project)
    return [issue.element_id for issue in issues if issue.code == "element.outside"]


@pytest.mark.parametrize("element_id", ["text", "image", "shape", "plain-text", "plain-shape"])
def test_the_fields_of_the_place_offer_what_the_menu_holds(
    window: MainWindow, element_id: str
) -> None:
    select(window, element_id)
    assert ranges(window._props) == ORDINARY
    assert {spin.suffix() for spin in place(window._props).values()} == {" px"}


def test_the_place_fields_show_a_box_that_starts_beyond_the_frame(window: MainWindow) -> None:
    """An arrow that stands against the left edge of the menu, as an earlier version made it. One
    step of the Rotation field away from the quarter turn, what places it is its own box, which
    lies 370 pixels before the menu: X shows that, and steps from there.
    """
    lying = Rect(-370, 470, 800, 60)
    shape = held(window, "plain-shape", lying, 90)
    select(window, "plain-shape")
    panel, stack = window._props, window.document.undo_stack
    assert placed(panel) == shape.extent == Rect(0, 100, 60, 800)
    assert ranges(panel) == ORDINARY

    spin_box(panel, "Rotation").stepUp()  # the panel's own change: the fields still follow
    assert shape.rotation == 91 and shape.rect == lying
    assert placed(panel) == lying
    assert ranges(panel) == {**ORDINARY, "x": (-370, 1920)}
    assert stack.count() == 1  # reading the shape again changed nothing of it

    select(window, "plain-text")  # another element: nothing is kept of the last one
    assert ranges(panel) == ORDINARY
    select(window, "plain-shape")  # its form made again, on what the project holds
    assert placed(panel) == lying
    assert ranges(panel) == {**ORDINARY, "x": (-370, 1920)}

    place(panel)["x"].stepUp()
    assert shape.rect == Rect(-369, 470, 800, 60)
    stack.undo()
    assert placed(panel) == shape.rect == lying
    stack.undo()  # a quarter turn again: the box it fills is inside the menu
    assert placed(panel) == shape.extent == Rect(0, 100, 60, 800)
    assert ranges(panel) == ORDINARY


def test_the_place_fields_show_a_box_that_starts_above_the_menu(window: MainWindow) -> None:
    """An arrow that lies near the top of the menu, turned a quarter turn in the editor: the box
    it fills starts 90 pixels above the menu. Y shows that, and one step is one pixel.
    """
    shape = held(window, "plain-shape", Rect(100, 10, 300, 100))
    select(window, "plain-shape")
    panel = window._props
    give(field(panel, "Rotation"), 90)
    assert placed(panel) == shape.extent == Rect(200, -90, 100, 300)
    assert ranges(panel) == {**ORDINARY, "y": (-90, 1080)}
    place(panel)["y"].stepUp()
    assert shape.extent == Rect(200, -89, 100, 300)
    assert shape.rect == Rect(100, 11, 300, 100)
    give(field(panel, "Rotation"), 45)  # the box no longer turns: the fields show it, inside
    assert placed(panel) == shape.rect == Rect(100, 11, 300, 100)
    assert ranges(panel) == ORDINARY


def test_the_place_fields_show_a_box_taller_than_the_menu(window: MainWindow) -> None:
    """A band as wide as the menu, turned a quarter turn: the box it fills is 1920 pixels high.
    Height shows that, and a step down makes the band one pixel shorter, still in the frame.
    """
    shape = held(window, "plain-shape", Rect(0, 0, 1920, 220))
    select(window, "plain-shape")
    panel, stack = window._props, window.document.undo_stack
    give(field(panel, "Rotation"), 90)
    assert placed(panel) == shape.extent == Rect(850, -850, 220, 1920)
    assert ranges(panel) == {**ORDINARY, "y": (-850, 1080), "height": (1, 1920)}
    assert out_of_the_frame(window) == []

    place(panel)["height"].stepDown()
    assert shape.extent == Rect(850, -850, 220, 1919)
    assert shape.rect == Rect(1, 0, 1919, 220)
    assert out_of_the_frame(window) == []
    stack.undo()
    assert placed(panel) == Rect(850, -850, 220, 1920)
    stack.undo()  # the band lies again
    assert placed(panel) == shape.rect == Rect(0, 0, 1920, 220)
    assert ranges(panel) == ORDINARY


def test_a_box_brought_back_into_the_menu_from_elsewhere_is_read_and_nothing_else(
    window: MainWindow,
) -> None:
    """The range of a field comes back with its value, and the field says nothing of it: a value
    that the narrower range no longer holds is not written to the project in passing.
    """
    lying = Rect(-370, 470, 800, 60)
    shape = held(window, "plain-shape", lying, 91)
    select(window, "plain-shape")
    panel, document = window._props, window.document
    stack = document.undo_stack
    assert placed(panel) == lying and ranges(panel)["x"] == (-370, 1920)

    inside = Rect(100, 470, 800, 60)
    menu_id = document.project.menus[0].id
    stack.push(  # as a drag on the canvas does: not a change of the panel
        SetFieldCommand.for_element(document, menu_id, "plain-shape", "rect", inside, "Déplacer")
    )
    assert shape.rect == inside and placed(panel) == inside
    assert ranges(panel) == ORDINARY
    assert stack.count() == 1 and stack.undoText() == "Déplacer"
    stack.undo()
    assert shape.rect == lying and placed(panel) == lying
    assert ranges(panel) == {**ORDINARY, "x": (-370, 1920)}
    assert stack.count() == 1 and stack.index() == 0


# --------------------------------------------------------------------------- #
# A number typed in a field of the place
# --------------------------------------------------------------------------- #
def typed(spin: QSpinBox, text: str) -> None:
    """Types ``text`` over what a field shows, one key after the other, as the keyboard does."""
    spin.setFocus()
    assert spin.hasFocus()
    spin.selectAll()
    for character in text:
        QTest.keyClick(spin, character)


def test_a_negative_number_is_typed_one_digit_at_a_time(window: MainWindow) -> None:
    """The X of an arrow whose box starts 370 pixels before the menu. Each digit moves the arrow,
    and the field goes on offering what it offered when the entry began: -2 is on the way to
    -200. Only the end of the entry brings the range to the value.
    """
    lying = Rect(-370, 470, 800, 60)
    shape = held(window, "plain-shape", lying, 91)
    select(window, "plain-shape")
    panel, stack = window._props, window.document.undo_stack
    x = place(panel)["x"]
    x.setFocus()
    x.selectAll()
    for character, value in (("-", -370), ("2", -2), ("0", -20), ("0", -200)):
        QTest.keyClick(x, character)
        assert shape.rect == Rect(value, 470, 800, 60)
        assert ranges(panel) == {**ORDINARY, "x": (-370, 1920)}
    QTest.keyClick(x, Qt.Key.Key_Return)
    assert shape.rect == placed(panel) == Rect(-200, 470, 800, 60)
    assert ranges(panel) == {**ORDINARY, "x": (-200, 1920)}
    assert stack.count() == 1 and stack.undoText() == "Géométrie"
    assert out_of_the_frame(window) == []


@pytest.mark.parametrize("finished_by", ["the Return key", "the Tab key", "another field"])
def test_an_entry_finished_in_a_field_of_the_place_brings_back_what_the_menu_holds(
    window: MainWindow, finished_by: str
) -> None:
    """The same arrow, its X typed 100: once the entry is finished the field offers what the menu
    holds, as the field of an element that never left it. The minus sign of -300 is not taken.
    """
    shape = held(window, "plain-shape", Rect(-370, 470, 800, 60), 91)
    select(window, "plain-shape")
    panel = window._props
    spins = place(panel)
    typed(spins["x"], "100")
    assert shape.rect == Rect(100, 470, 800, 60)
    assert ranges(panel) == {**ORDINARY, "x": (-370, 1920)}  # the entry is not finished
    if finished_by == "the Return key":
        QTest.keyClick(spins["x"], Qt.Key.Key_Return)
    elif finished_by == "the Tab key":
        QTest.keyClick(spins["x"], Qt.Key.Key_Tab)
        assert not spins["x"].hasFocus()
    else:
        spins["y"].setFocus()
    assert ranges(panel) == ORDINARY
    assert shape.rect == placed(panel) == Rect(100, 470, 800, 60)
    typed(spins["x"], "-300")
    assert shape.rect == placed(panel) == Rect(300, 470, 800, 60)

    text = select(window, "plain-text")  # an element that never left the menu
    spins = place(panel)
    spins["x"].setValue(100)
    typed(spins["x"], "-300")
    assert text.rect == placed(panel) == Rect(300, 700, 600, 100)


def test_an_entry_finished_in_the_height_of_a_band_brings_back_the_height_of_the_menu(
    window: MainWindow,
) -> None:
    """A band as wide as the menu, turned a quarter turn: 1920 pixels high. Its height typed 1000
    and finished, the field stops at the 1080 pixels of the menu, as that of any element: the
    last digit of 1900 is not taken. Its top is still 850 pixels above the menu, and Y shows it.
    """
    shape = held(window, "plain-shape", Rect(0, 0, 1920, 220), 90)
    select(window, "plain-shape")
    panel = window._props
    height = place(panel)["height"]
    assert ranges(panel) == {**ORDINARY, "y": (-850, 1080), "height": (1, 1920)}
    typed(height, "1000")
    assert shape.extent == Rect(850, -850, 220, 1000)
    assert ranges(panel) == {**ORDINARY, "y": (-850, 1080), "height": (1, 1920)}
    QTest.keyClick(height, Qt.Key.Key_Return)
    assert ranges(panel) == {**ORDINARY, "y": (-850, 1080)}
    assert out_of_the_frame(window) == []
    typed(height, "1900")
    # (The fields place a box and do not judge it: this one ends above the menu.)
    assert shape.extent == placed(panel) == Rect(850, -850, 220, 190)


def test_a_field_of_the_place_left_for_another_selection_reads_and_writes_nothing(
    window: MainWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A field that has the focus when its form is replaced finishes its entry too, with no
    element of its own left to read: neither the menu nor the element selected next is.
    """
    errors: list[BaseException] = []  # what a slot raises is given to the hook, not to the test
    monkeypatch.setattr(sys, "excepthook", lambda _kind, error, _trace: errors.append(error))
    shape = held(window, "plain-shape", Rect(-370, 470, 800, 60), 91)
    select(window, "plain-shape")
    panel, stack = window._props, window.document.undo_stack
    scene = window.current_scene()
    assert scene is not None
    typed(place(panel)["x"], "-2")
    assert shape.rect == Rect(-2, 470, 800, 60) and stack.count() == 1

    scene.clearSelection()  # the form of the menu
    QApplication.processEvents()
    assert errors == []
    assert shape.rect == Rect(-2, 470, 800, 60) and stack.count() == 1

    select(window, "plain-shape")
    typed(place(panel)["x"], "5")
    text = select(window, "plain-text")  # the form of another element
    assert errors == []
    assert shape.rect == Rect(5, 470, 800, 60) and text.rect == Rect(900, 700, 600, 100)
    assert placed(panel) == text.rect and ranges(panel) == ORDINARY
    assert stack.count() == 1
