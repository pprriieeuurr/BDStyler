"""The picture of a button, in the Style tab of the inspector: one picture for the three states
and the way it is fitted above the tabs of the states, one picture row at the bottom of each state.

Each change is one undo step named after its row; emptying a row, or the button next to it, takes
the picture off; the rows have their room at the narrowest width of the panel in every language.
The file dialog is never opened: ``QFileDialog.getOpenFileName`` answers what the test says.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
import shiboken6
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QFormLayout,
    QLabel,
    QLineEdit,
    QTabWidget,
    QToolButton,
    QWidget,
)

from bdstyler import i18n
from bdstyler.gui.button_picture_rows import FIT_LABELS, fit_options
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.menu_raster import render_button
from bdstyler.gui.properties_panel import FormSection, PropertiesPanel, ValueCombo
from bdstyler.i18n import tr
from bdstyler.models import Button, ButtonState, FitMode, ImageElement

from ..raster.picture_support import RED, flat

STATES = tuple(ButtonState)
SHARED, OWN = "Image des trois états", "Image"


@pytest.fixture
def button(doc: ProjectDocument) -> Button:
    found = doc.project.menus[0].get_button("btn-play")
    assert found is not None
    return found


@pytest.fixture
def panel(doc: ProjectDocument, button: Button, qapp: QApplication) -> Iterator[PropertiesPanel]:
    """The inspector on ``btn-play``, wired as the windows wire it, on its Style tab."""
    widget = PropertiesPanel()
    doc.elementChanged.connect(widget.on_element_changed)
    widget.set_context(doc, doc.project.menus[0].id, [button.id])
    widget.set_tab("style")
    widget.show()
    qapp.processEvents()
    yield widget
    widget.hide()
    shiboken6.delete(widget)


@pytest.fixture
def answers(monkeypatch: pytest.MonkeyPatch) -> Callable[[Path | None], list[str]]:
    """``answers(path)``: the file dialog answers ``path`` (none: it is cancelled) from now on;
    returns the list of the folders it was opened at."""
    opened: list[str] = []

    def choose(path: Path | None) -> list[str]:
        def dialog(parent: QWidget, caption: str, folder: str, file_filter: str) -> tuple[str, str]:
            opened.append(folder)
            return (str(path) if path is not None else "", "")

        monkeypatch.setattr(QFileDialog, "getOpenFileName", staticmethod(dialog))
        return opened

    return choose


def look(panel: PropertiesPanel) -> FormSection:
    return next(
        s for s in panel.findChildren(FormSection) if s.box.title() == tr("Apparence (3 états)")
    )


def state_tabs(panel: PropertiesPanel) -> QTabWidget:
    found = panel.findChild(QTabWidget, "buttonStates")
    assert isinstance(found, QTabWidget)
    return found


def names(form: QFormLayout) -> list[str]:
    """The name of each row of a form that has one, from the top."""
    found = []
    for row in range(form.rowCount()):
        item = form.itemAt(row, QFormLayout.ItemRole.LabelRole)
        if item is not None and isinstance(label := item.widget(), QLabel):
            found.append(label.text())
    return found


def picture_edit(parent: QWidget) -> QLineEdit:
    """The field of the picture in ``parent``: the one with a hint of what an empty field means."""
    hints = {tr("(aucune — boîte seule)"), tr("(celle des trois états)")}
    (found,) = (edit for edit in parent.findChildren(QLineEdit) if edit.placeholderText() in hints)
    return found


def shared_edit(panel: PropertiesPanel) -> QLineEdit:
    hint = tr("(aucune — boîte seule)")
    (found,) = (e for e in panel.findChildren(QLineEdit) if e.placeholderText() == hint)
    return found


def state_edit(panel: PropertiesPanel, state: ButtonState) -> QLineEdit:
    page = state_tabs(panel).widget(STATES.index(state))
    assert page is not None
    return picture_edit(page)


def buttons_of(edit: QLineEdit) -> tuple[QToolButton, QToolButton]:
    """The "…" button and the one that takes the picture off, beside a field."""
    row = edit.parentWidget()
    assert row is not None
    browse, remove = row.findChildren(QToolButton)
    assert browse.text() == "…" and remove.text() == "×"
    return browse, remove


def fit_combo(panel: PropertiesPanel) -> ValueCombo:
    (found,) = (c for c in panel.findChildren(ValueCombo) if c.itemText(0) == tr("Contenir"))
    return found


def pictures(button: Button) -> dict[str, Path | None]:
    """Every place of a picture in a button: shared, then each state's own."""
    style = button.style
    return {
        "shared": style.image_path,
        **{state.value: style.for_state(state).image_path for state in STATES},
    }


class TestTheRows:
    def test_the_look_has_the_shared_picture_and_its_fit_above_the_tabs_of_the_states(
        self, panel: PropertiesPanel
    ) -> None:
        assert names(look(panel).form) == [
            tr("Forme"),
            tr(SHARED),
            tr("Ajustement"),
            tr("Rayon des coins"),
        ]
        form = look(panel).form
        tabs_row = next(
            row
            for row in range(form.rowCount())
            if (item := form.itemAt(row, QFormLayout.ItemRole.SpanningRole)) is not None
            and item.widget() is state_tabs(panel)
        )
        shared, fit = (
            form.itemAt(row, QFormLayout.ItemRole.FieldRole).widget() for row in (1, 2)
        )  # under the shape of the button
        assert shared_edit(panel) in shared.findChildren(QLineEdit)
        assert fit is fit_combo(panel)
        assert tabs_row == 3  # under both of them

    @pytest.mark.parametrize("state", STATES)
    def test_each_state_ends_with_its_own_picture_row(
        self, panel: PropertiesPanel, state: ButtonState
    ) -> None:
        page = state_tabs(panel).widget(STATES.index(state))
        assert page is not None
        form = page.layout()
        assert isinstance(form, QFormLayout)
        assert names(form) == [
            tr(label) for label in ("Fond", "Bordure", "Épaisseur", "Texte", OWN)
        ]

    def test_the_picture_of_the_three_states_and_the_picture_of_one_are_not_called_alike(
        self, panel: PropertiesPanel
    ) -> None:
        # the name of a row is what "Undo" says
        assert tr(SHARED) != tr(OWN)
        assert len(set(names(look(panel).form))) == len(names(look(panel).form))

    def test_the_fields_say_what_they_do_when_they_are_empty(self, panel: PropertiesPanel) -> None:
        assert shared_edit(panel).placeholderText() == tr("(aucune — boîte seule)")
        for state in STATES:
            assert state_edit(panel, state).placeholderText() == tr("(celle des trois états)")
        assert shared_edit(panel).toolTip() and state_edit(panel, ButtonState.NORMAL).toolTip()

    def test_the_fields_are_named_for_a_screen_reader(self, panel: PropertiesPanel) -> None:
        assert shared_edit(panel).accessibleName() == tr(SHARED)
        for state in STATES:
            assert state_edit(panel, state).accessibleName() == tr(OWN)

    def test_the_fields_show_what_the_button_holds(
        self, doc: ProjectDocument, panel: PropertiesPanel, button: Button
    ) -> None:
        button.style.image_path = Path("shared.png")
        button.style.selected.image_path = Path("own.png")
        panel.refresh()
        assert shared_edit(panel).text() == "shared.png"
        assert state_edit(panel, ButtonState.NORMAL).text() == ""
        assert state_edit(panel, ButtonState.SELECTED).text() == "own.png"
        assert fit_combo(panel).currentIndex() == list(FIT_LABELS).index(FitMode.COVER)

    def test_the_fit_is_offered_as_the_form_of_an_image_offers_it(self) -> None:
        assert fit_options() == [
            (FitMode.CONTAIN, tr("Contenir")),
            (FitMode.COVER, tr("Remplir (rogner)")),
            (FitMode.STRETCH, tr("Étirer")),
        ]


class TestTheFormOfAnImageIsAsItWas:
    """The list of the ways to fit is shared with the form of an image element."""

    def test_it_offers_the_same_entries_in_the_same_order(
        self, doc: ProjectDocument, qapp: QApplication
    ) -> None:
        image = next(e for e in doc.project.menus[0].elements if isinstance(e, ImageElement))
        widget = PropertiesPanel()
        try:
            widget.set_context(doc, doc.project.menus[0].id, [image.id])
            (combo,) = (
                c for c in widget.findChildren(ValueCombo) if c.itemText(0) == tr("Contenir")
            )
            assert [combo.itemText(i) for i in range(combo.count())] == [
                tr("Contenir"),
                tr("Remplir (rogner)"),
                tr("Étirer"),
            ]
            assert [combo.value_at(i) for i in range(3)] == [
                FitMode.CONTAIN,
                FitMode.COVER,
                FitMode.STRETCH,
            ]
        finally:
            widget.hide()
            shiboken6.delete(widget)


class TestChoosingAPicture:
    def test_the_shared_row_chooses_one_picture_in_one_step(
        self,
        doc: ProjectDocument,
        panel: PropertiesPanel,
        button: Button,
        answers: Callable[[Path | None], list[str]],
        tmp_path: Path,
    ) -> None:
        chosen = flat(tmp_path / "shared.png", 4, 4, RED)
        answers(chosen)
        buttons_of(shared_edit(panel))[0].click()
        stack = doc.undo_stack
        assert stack.count() == 1 and stack.undoText() == tr(SHARED)
        assert button.style.image_path == chosen and isinstance(button.style.image_path, Path)
        # the shared row writes the shared field only
        assert pictures(button) == {
            "shared": chosen,
            "normal": None,
            "selected": None,
            "activated": None,
        }
        assert shared_edit(panel).text() == str(chosen)
        stack.undo()
        assert pictures(button)["shared"] is None and shared_edit(panel).text() == ""
        stack.redo()
        assert button.style.image_path == chosen and shared_edit(panel).text() == str(chosen)

    @pytest.mark.parametrize("state", STATES)
    def test_the_row_of_a_state_chooses_the_picture_of_that_state_only(
        self,
        state: ButtonState,
        doc: ProjectDocument,
        panel: PropertiesPanel,
        button: Button,
        answers: Callable[[Path | None], list[str]],
        tmp_path: Path,
    ) -> None:
        chosen = flat(tmp_path / "own.png", 4, 4, RED)
        answers(chosen)
        buttons_of(state_edit(panel, state))[0].click()
        stack = doc.undo_stack
        assert stack.count() == 1 and stack.undoText() == tr(OWN)
        assert pictures(button) == {s.value: chosen if s is state else None for s in STATES} | {
            "shared": None
        }
        assert button.style.image_for(state) == chosen
        assert all(button.style.image_for(other) is None for other in STATES if other is not state)
        stack.undo()
        assert pictures(button) == dict.fromkeys(("shared", *(s.value for s in STATES)))
        assert state_edit(panel, state).text() == ""
        stack.redo()
        assert button.style.for_state(state).image_path == chosen

    def test_the_three_states_and_the_shared_picture_are_independent(
        self,
        doc: ProjectDocument,
        panel: PropertiesPanel,
        button: Button,
        answers: Callable[[Path | None], list[str]],
        tmp_path: Path,
    ) -> None:
        made = {
            name: flat(tmp_path / f"{name}.png", 4, 4, RED)
            for name in ("shared", "normal", "selected")
        }
        for name, edit in (
            ("shared", shared_edit(panel)),
            ("normal", state_edit(panel, ButtonState.NORMAL)),
            ("selected", state_edit(panel, ButtonState.SELECTED)),
        ):
            answers(made[name])
            buttons_of(edit)[0].click()
        assert doc.undo_stack.count() == 3
        assert pictures(button) == {**made, "activated": None}
        # the state without a picture of its own shows the shared one
        assert button.style.image_for(ButtonState.ACTIVATED) == made["shared"]
        assert button.style.image_for(ButtonState.SELECTED) == made["selected"]

    def test_the_dialog_opens_where_the_field_points_and_a_cancel_changes_nothing(
        self,
        doc: ProjectDocument,
        panel: PropertiesPanel,
        button: Button,
        answers: Callable[[Path | None], list[str]],
        tmp_path: Path,
    ) -> None:
        held = tmp_path / "a.png"  # the file may be gone: the dialog opens its folder
        button.style.image_path = held
        panel.refresh()
        opened = answers(None)
        buttons_of(shared_edit(panel))[0].click()
        assert opened == [str(held)]
        assert doc.undo_stack.count() == 0 and button.style.image_path == held

    def test_a_path_typed_is_one_step_and_the_same_path_again_is_none(
        self, doc: ProjectDocument, panel: PropertiesPanel, button: Button
    ) -> None:
        edit = shared_edit(panel)
        edit.setText("  menus/fond.png  ")  # the spaces around it are not a part of the name
        edit.editingFinished.emit()
        assert button.style.image_path == Path("menus/fond.png")
        assert isinstance(button.style.image_path, Path)
        assert doc.undo_stack.count() == 1
        edit.editingFinished.emit()  # the same text, committed again (the field loses focus)
        edit.setText("menus/fond.png")
        edit.editingFinished.emit()
        assert doc.undo_stack.count() == 1


class TestTakingAPictureOff:
    def test_the_button_next_to_the_field_takes_the_picture_off_in_one_step(
        self, doc: ProjectDocument, panel: PropertiesPanel, button: Button
    ) -> None:
        button.style.image_path = Path("shared.png")
        panel.refresh()
        buttons_of(shared_edit(panel))[1].click()
        assert button.style.image_path is None and shared_edit(panel).text() == ""
        assert doc.undo_stack.count() == 1 and doc.undo_stack.undoText() == tr(SHARED)
        doc.undo_stack.undo()
        assert button.style.image_path == Path("shared.png")
        assert shared_edit(panel).text() == "shared.png"

    @pytest.mark.parametrize("state", STATES)
    def test_so_does_the_one_of_a_state_and_only_that_one(
        self, state: ButtonState, doc: ProjectDocument, panel: PropertiesPanel, button: Button
    ) -> None:
        for other in STATES:
            button.style.for_state(other).image_path = Path(f"{other.value}.png")
        button.style.image_path = Path("shared.png")
        panel.refresh()
        buttons_of(state_edit(panel, state))[1].click()
        assert pictures(button) == {
            "shared": Path("shared.png"),
            **{s.value: None if s is state else Path(f"{s.value}.png") for s in STATES},
        }
        assert doc.undo_stack.count() == 1 and doc.undo_stack.undoText() == tr(OWN)

    def test_an_empty_field_emptied_again_is_no_step(
        self, doc: ProjectDocument, panel: PropertiesPanel
    ) -> None:
        for edit in (shared_edit(panel), state_edit(panel, ButtonState.SELECTED)):
            buttons_of(edit)[1].click()
        assert doc.undo_stack.count() == 0

    def test_a_field_emptied_by_hand_is_the_same_step(
        self, doc: ProjectDocument, panel: PropertiesPanel, button: Button
    ) -> None:
        button.style.selected.image_path = Path("own.png")
        panel.refresh()
        edit = state_edit(panel, ButtonState.SELECTED)
        edit.setText("")
        edit.editingFinished.emit()
        assert button.style.selected.image_path is None
        assert doc.undo_stack.count() == 1


class TestTheFit:
    def test_it_shows_cover_where_nothing_was_chosen(self, panel: PropertiesPanel) -> None:
        combo = fit_combo(panel)
        assert combo.value_at(combo.currentIndex()) is FitMode.COVER

    @pytest.mark.parametrize("fit", [FitMode.CONTAIN, FitMode.STRETCH])
    def test_a_fit_chosen_is_one_step_and_a_fit_of_the_model(
        self, fit: FitMode, doc: ProjectDocument, panel: PropertiesPanel, button: Button
    ) -> None:
        combo = fit_combo(panel)
        index = [value for value, _ in fit_options()].index(fit)
        combo.setCurrentIndex(index)
        combo.activated.emit(index)
        assert button.style.image_fit is fit
        assert doc.undo_stack.count() == 1 and doc.undo_stack.undoText() == tr("Ajustement")
        doc.undo_stack.undo()
        assert button.style.image_fit is FitMode.COVER
        assert combo.value_at(combo.currentIndex()) is FitMode.COVER
        doc.undo_stack.redo()
        assert button.style.image_fit is fit and combo.value_at(combo.currentIndex()) is fit

    def test_the_fit_shown_chosen_again_is_no_step(
        self, doc: ProjectDocument, panel: PropertiesPanel
    ) -> None:
        combo = fit_combo(panel)
        combo.activated.emit(combo.currentIndex())
        assert doc.undo_stack.count() == 0

    def test_it_changes_the_fit_of_the_style_and_nothing_else(
        self, doc: ProjectDocument, panel: PropertiesPanel, button: Button
    ) -> None:
        before = button.style.normal.fill, button.style.corner_radius
        combo = fit_combo(panel)
        combo.activated.emit(0)
        assert (button.style.normal.fill, button.style.corner_radius) == before
        assert pictures(button) == dict.fromkeys(("shared", *(s.value for s in STATES)))


class TestTheEditorShowsIt:
    def test_a_picture_chosen_in_the_row_is_what_the_button_is_drawn_with(
        self,
        panel: PropertiesPanel,
        button: Button,
        answers: Callable[[Path | None], list[str]],
        tmp_path: Path,
    ) -> None:
        button.label = ""
        button.style.normal.fill = "#00000000"
        button.style.normal.border_width = 0
        answers(flat(tmp_path / "red.png", 8, 8, RED))
        buttons_of(shared_edit(panel))[0].click()
        shown = render_button(button, ButtonState.NORMAL)
        center = shown.pixelColor(button.rect.width // 2, button.rect.height // 2)
        assert (center.red(), center.green(), center.blue(), center.alpha()) == (255, 0, 0, 255)


@pytest.mark.parametrize("language", i18n.available_languages())
class TestTheNarrowestPanel:
    """At 310 px, the width under which the panel does not go, a picture row has its room, in
    each language: nothing is cut, the panel does not scroll sideways, a path can be read."""

    def at_310(
        self, language: str, doc: ProjectDocument, button: Button, qapp: QApplication, named: bool
    ) -> Iterator[PropertiesPanel]:
        """The panel at its narrowest in ``language``, on a button that names its pictures (long
        paths, which must not widen the panel) or on one that names none."""
        previous = i18n.current_language()
        widget = None
        try:
            assert i18n.install(language) == language
            if named:
                button.style.image_path = Path(
                    "/a/very/long/folder/of/the/pictures/of/a/menu/cover.png"
                )
                button.style.normal.image_path = Path("/the/picture/of/this/state/at/its/rest.png")
            widget = PropertiesPanel()
            widget.set_context(doc, doc.project.menus[0].id, [button.id])
            widget.set_tab("style")
            widget.resize(widget.minimumWidth(), 1200)
            widget.show()
            qapp.processEvents()
            yield widget
        finally:
            if widget is not None:
                widget.hide()
                shiboken6.delete(widget)
            i18n.install(previous)
            qapp.processEvents()

    @pytest.fixture
    def narrow(
        self, language: str, doc: ProjectDocument, button: Button, qapp: QApplication
    ) -> Iterator[PropertiesPanel]:
        yield from self.at_310(language, doc, button, qapp, named=True)

    @pytest.fixture
    def bare(
        self, language: str, doc: ProjectDocument, button: Button, qapp: QApplication
    ) -> Iterator[PropertiesPanel]:
        yield from self.at_310(language, doc, button, qapp, named=False)

    def inside(self, panel: PropertiesPanel, widget: QWidget) -> bool:
        """The whole of ``widget`` is in the visible part of the panel."""
        area = panel.viewport().rect()
        corners = (widget.rect().topLeft(), widget.rect().bottomRight())
        return all(area.contains(widget.mapTo(panel.viewport(), corner)) for corner in corners)

    def test_the_panel_is_not_cut_and_does_not_scroll_sideways(
        self, narrow: PropertiesPanel
    ) -> None:
        assert narrow.width() == narrow.minimumWidth() == 310
        assert not narrow.horizontalScrollBar().isVisible()

    def test_what_an_empty_field_says_is_read_whole(
        self, bare: PropertiesPanel, qapp: QApplication
    ) -> None:
        tabs = state_tabs(bare)
        for index, state in enumerate(STATES):
            tabs.setCurrentIndex(index)
            qapp.processEvents()
            for edit in (shared_edit(bare), state_edit(bare, state)):
                assert edit.text() == ""
                said = edit.fontMetrics().horizontalAdvance(edit.placeholderText())
                # with some room to spare: the fonts of a desktop are wider than the test's, and
                # the English sentence once cut at 310 px on one of them was 175 pixels here
                assert said * 1.15 <= edit.contentsRect().width() - 12, edit.placeholderText()

    def test_each_row_has_its_field_its_two_buttons_and_its_room(
        self, narrow: PropertiesPanel, qapp: QApplication
    ) -> None:
        tabs = state_tabs(narrow)
        cases: list[tuple[str, int | None]] = [("shared", None)]
        cases += [(state.value, index) for index, state in enumerate(STATES)]
        for name, tab in cases:
            if tab is not None:
                tabs.setCurrentIndex(tab)
                qapp.processEvents()
            edit = shared_edit(narrow) if tab is None else state_edit(narrow, STATES[tab])
            row = edit.parentWidget()
            assert row is not None and edit.isVisibleTo(narrow)
            for widget in (row, edit, *buttons_of(edit)):
                assert widget.width() > 0 and self.inside(narrow, widget), (name, widget)
            room = edit.fontMetrics().horizontalAdvance("0") * 12  # a dozen of characters
            assert edit.width() >= room, (name, edit.width(), room)
            assert not narrow.horizontalScrollBar().isVisible()

    def test_the_fit_and_the_names_of_the_rows_are_not_cut(self, narrow: PropertiesPanel) -> None:
        combo = fit_combo(narrow)
        assert self.inside(narrow, combo) and combo.width() > 0
        for label in look(narrow).box.findChildren(QLabel):
            if label.text() in (tr(SHARED), tr("Ajustement")):
                assert self.inside(narrow, label)
                assert label.width() >= label.fontMetrics().horizontalAdvance(label.text()) or (
                    label.wordWrap()
                ), label.text()
