"""The layers panel (``LayersPanel``) on its own, with a scene: rows, toggles, rename, selection."""

from __future__ import annotations

import pytest
from PySide6.QtCore import QCoreApplication, QEvent, Qt
from PySide6.QtGui import QColor, QPainter
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QAbstractItemView, QApplication, QLineEdit, QWidget

from bdstyler.gui import layers_panel
from bdstyler.gui import operations as ops
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.layer_delegate import CELL, LayerColors
from bdstyler.gui.layer_ops import reorder_layers
from bdstyler.gui.layers_panel import LayersPanel
from bdstyler.gui.menu_editor.scene import MenuScene
from bdstyler.models import Menu, Project

from .conftest import BUTTONS, GROUP
from .layers_support import (
    CTRL,
    EYE,
    LOCK,
    NO_KEYS,
    SHIFT,
    cell,
    click,
    row,
    selected,
    selection_changes,
    shape,
)

PLAY, SCENES, EXTRAS = BUTTONS


@pytest.fixture
def menu(named_project: Project, doc: ProjectDocument) -> Menu:
    return doc.project.menus[0]


# --------------------------------------------------------------------------- #
# What it shows
# --------------------------------------------------------------------------- #
class TestRows:
    def test_lists_the_elements_the_foreground_first(self, layers: LayersPanel) -> None:
        assert shape(layers) == ["btn-extras", "btn-scenes", "btn-play", "logo", "titre", "bandeau"]

    def test_a_row_shows_the_name_or_what_the_element_shows(self, layers: LayersPanel) -> None:
        assert [row(layers, ident).text(0) for ident in ("btn-play", "logo", "titre")] == [
            "Lire le film",
            "logo",
            "titre",
        ]

    def test_is_empty_without_a_scene(self, layers: LayersPanel) -> None:
        layers.follow(None)

        assert layers.topLevelItemCount() == 0

    def test_the_eye_and_the_lock_take_their_cells_and_the_names_the_rest(
        self, layers: LayersPanel
    ) -> None:
        """The padding of the headers of the style sheet (the application has it here) made these
        two columns half as wide again, and took that room from the names.
        """
        assert [layers.columnWidth(column) for column in (EYE, LOCK)] == [CELL, CELL]
        assert layers.columnWidth(0) == layers.viewport().width() - 2 * CELL

    def test_it_says_why_it_has_no_row(
        self, layers: LayersPanel, doc: ProjectDocument, menu: Menu
    ) -> None:
        assert layers.empty_text() == ""  # there are rows: nothing to say

        ops.delete_elements(doc, menu.id, [element.id for element in menu.elements])
        assert layers.empty_text() == "Aucun élément dans ce menu."

        layers.follow(None)
        assert layers.empty_text() == "Aucun menu ouvert."

    def test_the_sentence_is_painted_in_the_place_of_the_rows(
        self, layers: LayersPanel, doc: ProjectDocument, menu: Menu
    ) -> None:
        ops.delete_elements(doc, menu.id, [element.id for element in menu.elements])
        layers.flush()
        QApplication.processEvents()

        image = layers.viewport().grab().toImage()
        background = image.pixel(1, image.height() - 2)
        inked = sum(
            image.pixel(x, y) != background
            for x in range(image.width())
            for y in range(image.height() // 3)
        )
        assert inked > 100  # a line of text, and nothing else is drawn in an empty panel

    def test_the_sentence_is_fainter_than_the_names_of_the_rows(
        self,
        layers: LayersPanel,
        doc: ProjectDocument,
        menu: Menu,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """The color of the disabled text was overridden by the style sheet: the sentence was
        drawn in the full color of the text, as a row would be.
        """
        layers.set_colors(
            LayerColors(
                text=QColor("#102030"),
                selected=QColor("#c01060"),
                selected_text=QColor("#f0f0a0"),
                glyph=QColor("#ff00ff"),
            )
        )
        ops.delete_elements(doc, menu.id, [element.id for element in menu.elements])
        layers.flush()
        QApplication.processEvents()

        inks: list[str] = []

        class Recorder(QPainter):
            def drawText(self, *args: object) -> None:
                inks.append(self.pen().color().name())  # the ink, not the pixels of a font
                super().drawText(*args)

        monkeypatch.setattr(layers_panel, "QPainter", Recorder)
        layers.viewport().grab()

        assert inks == ["#ff00ff"]

    def test_follows_another_menu(self, layers: LayersPanel, doc: ProjectDocument) -> None:
        other = MenuScene(doc, doc.project.menus[1].id)
        try:
            layers.follow(other)

            assert shape(layers) == ["btn-ch2", "btn-ch1"]
        finally:
            layers.follow(None)
            other.dispose()

    def test_a_group_is_a_row_over_its_members(self, grouped_layers: LayersPanel) -> None:
        assert shape(grouped_layers) == [
            (GROUP, ["btn-extras", "btn-scenes", "btn-play"]),
            "logo",
            "titre",
            "bandeau",
        ]
        assert row(grouped_layers, GROUP).isExpanded()
        assert row(grouped_layers, GROUP).text(0).endswith("(3)")
        assert not row(grouped_layers, GROUP).flags() & Qt.ItemFlag.ItemIsEditable

    def test_a_long_name_is_kept_whole_and_shown_in_the_tooltip(
        self, layers: LayersPanel, doc: ProjectDocument, menu: Menu
    ) -> None:
        name = "Un nom de calque bien trop long pour la largeur du panneau " * 2
        menu.get_element("logo").name = name
        doc.elementChanged.emit(menu.id, "logo")

        assert row(layers, "logo").text(0) == name
        assert name in row(layers, "logo").toolTip(0)

    def test_the_tooltip_is_text_even_for_a_name_that_looks_like_markup(
        self, layers: LayersPanel, doc: ProjectDocument, menu: Menu
    ) -> None:
        menu.get_element("logo").name = "<b>gras</b> & <img src=x>"
        doc.elementChanged.emit(menu.id, "logo")

        tip = row(layers, "logo").toolTip(0)
        assert "<b>gras" not in tip
        assert "&lt;b&gt;gras&lt;/b&gt; &amp; &lt;img src=x&gt;" in tip

    def test_a_hidden_row_says_it_cannot_be_selected(
        self, layers: LayersPanel, doc: ProjectDocument, menu: Menu
    ) -> None:
        click(layers, "logo", EYE)

        assert "sélectionné" in row(layers, "logo").toolTip(0)
        assert "sélectionné" not in row(layers, "titre").toolTip(0)


# --------------------------------------------------------------------------- #
# Eye and lock
# --------------------------------------------------------------------------- #
class TestToggles:
    def test_the_eye_hides_and_shows_an_element(
        self, layers: LayersPanel, doc: ProjectDocument, menu: Menu
    ) -> None:
        steps = doc.undo_stack.count()

        click(layers, "logo", EYE)
        assert menu.get_element("logo").visible is False
        assert row(layers, "logo").toolTip(EYE) == "<qt>Afficher</qt>"
        assert doc.undo_stack.count() == steps + 1

        click(layers, "logo", EYE)
        assert menu.get_element("logo").visible is True
        assert row(layers, "logo").toolTip(EYE) == "<qt>Masquer</qt>"
        assert doc.undo_stack.count() == steps + 2

    def test_the_lock_locks_and_unlocks_an_element(
        self, layers: LayersPanel, doc: ProjectDocument, menu: Menu
    ) -> None:
        click(layers, "titre", LOCK)
        assert menu.get_element("titre").locked is True
        assert row(layers, "titre").toolTip(LOCK) == "<qt>Déverrouiller</qt>"

        click(layers, "titre", LOCK)
        assert menu.get_element("titre").locked is False
        assert row(layers, "titre").toolTip(LOCK) == "<qt>Verrouiller</qt>"

    def test_a_toggle_is_undone_and_redone(
        self, layers: LayersPanel, doc: ProjectDocument, menu: Menu
    ) -> None:
        click(layers, "logo", EYE)

        doc.undo_stack.undo()
        assert menu.get_element("logo").visible is True
        assert row(layers, "logo").toolTip(EYE) == "<qt>Masquer</qt>"
        doc.undo_stack.redo()
        assert menu.get_element("logo").visible is False
        assert row(layers, "logo").toolTip(EYE) == "<qt>Afficher</qt>"

    def test_a_toggle_does_not_touch_the_selection(
        self, layers: LayersPanel, layers_scene: MenuScene
    ) -> None:
        click(layers, "titre")
        assert layers_scene.selected_ids() == ["titre"]

        click(layers, "logo", EYE)
        click(layers, "btn-play", LOCK)

        assert layers_scene.selected_ids() == ["titre"]
        assert selected(layers) == {"titre"}

    def test_the_other_mouse_buttons_do_nothing(
        self, layers: LayersPanel, menu: Menu, doc: ProjectDocument
    ) -> None:
        steps = doc.undo_stack.count()

        QTest.mouseClick(
            layers.viewport(), Qt.MouseButton.RightButton, NO_KEYS, cell(layers, "logo", EYE)
        )

        assert menu.get_element("logo").visible is True
        assert doc.undo_stack.count() == steps

    def test_a_double_click_on_a_toggle_flips_it_again_and_edits_nothing(
        self, layers: LayersPanel, menu: Menu, doc: ProjectDocument
    ) -> None:
        steps = doc.undo_stack.count()

        click(layers, "logo", EYE)  # what a real double click sends: a click, then the double click
        assert menu.get_element("logo").visible is False
        QTest.mouseDClick(
            layers.viewport(), Qt.MouseButton.LeftButton, NO_KEYS, cell(layers, "logo", EYE)
        )
        QApplication.processEvents()

        assert menu.get_element("logo").visible is True
        assert doc.undo_stack.count() == steps + 2
        assert layers.findChild(QLineEdit) is None

    def test_the_eye_of_a_group_hides_and_shows_all_its_members(
        self, grouped_layers: LayersPanel, doc: ProjectDocument
    ) -> None:
        menu = doc.project.menus[0]
        steps = doc.undo_stack.count()

        click(grouped_layers, GROUP, EYE)
        assert [menu.get_element(button).visible for button in BUTTONS] == [False] * 3
        assert row(grouped_layers, GROUP).toolTip(EYE) == "<qt>Afficher</qt>"
        assert doc.undo_stack.count() == steps + 1

        click(grouped_layers, GROUP, EYE)
        assert [menu.get_element(button).visible for button in BUTTONS] == [True] * 3
        doc.undo_stack.undo()
        assert [menu.get_element(button).visible for button in BUTTONS] == [False] * 3

    def test_a_group_with_a_hidden_member_hides_all_then_shows_all(
        self, grouped_layers: LayersPanel, doc: ProjectDocument
    ) -> None:
        menu = doc.project.menus[0]
        click(grouped_layers, SCENES, EYE)
        assert row(grouped_layers, GROUP).toolTip(EYE) == "<qt>Masquer tout</qt>"

        click(grouped_layers, GROUP, EYE)
        assert [menu.get_element(button).visible for button in BUTTONS] == [False] * 3
        click(grouped_layers, GROUP, EYE)
        assert [menu.get_element(button).visible for button in BUTTONS] == [True] * 3

    def test_the_lock_of_a_group_locks_all_unless_all_are_locked(
        self, grouped_layers: LayersPanel, doc: ProjectDocument
    ) -> None:
        menu = doc.project.menus[0]
        click(grouped_layers, PLAY, LOCK)
        assert row(grouped_layers, GROUP).toolTip(LOCK) == "<qt>Verrouiller tout</qt>"

        click(grouped_layers, GROUP, LOCK)
        assert [menu.get_element(button).locked for button in BUTTONS] == [True] * 3
        assert row(grouped_layers, GROUP).toolTip(LOCK) == "<qt>Déverrouiller</qt>"
        click(grouped_layers, GROUP, LOCK)
        assert [menu.get_element(button).locked for button in BUTTONS] == [False] * 3

    def test_the_eye_of_a_member_changes_the_state_of_its_group(
        self, grouped_layers: LayersPanel
    ) -> None:
        click(grouped_layers, EXTRAS, EYE)
        assert row(grouped_layers, GROUP).toolTip(EYE) == "<qt>Masquer tout</qt>"
        click(grouped_layers, SCENES, EYE)
        click(grouped_layers, PLAY, EYE)
        assert row(grouped_layers, GROUP).toolTip(EYE) == "<qt>Afficher</qt>"


# --------------------------------------------------------------------------- #
# Hidden elements
# --------------------------------------------------------------------------- #
class TestHiddenElements:
    def test_a_hidden_element_cannot_be_selected_in_the_menu_but_the_panel_shows_it_again(
        self, layers: LayersPanel, layers_scene: MenuScene, menu: Menu, doc: ProjectDocument
    ) -> None:
        click(layers, "logo", EYE)

        layers_scene.select_ids(["logo"])
        assert layers_scene.selected_ids() == []
        layers_scene.select_all()
        assert "logo" not in layers_scene.selected_ids()

        steps = doc.undo_stack.count()
        click(layers, "logo", EYE)  # the way back: the eye, no undo needed
        assert menu.get_element("logo").visible is True
        assert doc.undo_stack.count() == steps + 1
        layers_scene.select_ids(["logo"])
        assert layers_scene.selected_ids() == ["logo"]

    def test_selecting_a_hidden_row_selects_nothing_in_the_menu(
        self, layers: LayersPanel, layers_scene: MenuScene
    ) -> None:
        click(layers, "titre")
        assert layers_scene.selected_ids() == ["titre"]
        click(layers, "logo", EYE)

        click(layers, "logo")

        # Delete and Cut act on the selection of the menu: not on "titre", which the layers
        # no longer shows as chosen.
        assert layers_scene.selected_ids() == []
        assert selected(layers) == {"logo"}

    def test_a_hidden_row_stays_selected_with_a_visible_one(
        self, layers: LayersPanel, layers_scene: MenuScene
    ) -> None:
        click(layers, "logo", EYE)

        click(layers, "titre")
        click(layers, "logo", keys=CTRL)

        assert layers_scene.selected_ids() == ["titre"]
        assert selected(layers) == {"titre", "logo"}

    def test_hiding_a_selected_element_keeps_the_row_selected_and_clears_the_menu(
        self, layers: LayersPanel, layers_scene: MenuScene
    ) -> None:
        click(layers, "logo")
        assert layers_scene.selected_ids() == ["logo"]

        click(layers, "logo", EYE)

        assert layers_scene.selected_ids() == []


# --------------------------------------------------------------------------- #
# Selection, in step with the menu
# --------------------------------------------------------------------------- #
class TestSelection:
    def test_a_row_selects_its_element_in_the_menu(
        self, layers: LayersPanel, layers_scene: MenuScene
    ) -> None:
        click(layers, "logo")

        assert layers_scene.selected_ids() == ["logo"]
        assert selected(layers) == {"logo"}

    def test_the_rows_add_to_the_selection_with_control_and_shift(
        self, layers: LayersPanel, layers_scene: MenuScene
    ) -> None:
        click(layers, "titre")
        click(layers, "bandeau", keys=CTRL)
        assert layers_scene.selected_ids() == ["bandeau", "titre"]

        click(layers, "btn-extras")
        click(layers, "btn-play", keys=SHIFT)
        assert layers_scene.selected_ids() == ["btn-play", "btn-scenes", "btn-extras"]
        assert selected(layers) == {"btn-play", "btn-scenes", "btn-extras"}

    def test_the_menu_selects_the_rows(self, layers: LayersPanel, layers_scene: MenuScene) -> None:
        layers_scene.select_ids(["titre", "logo"])

        assert selected(layers) == {"titre", "logo"}

        layers_scene.select_ids([])
        assert selected(layers) == set()

    def test_select_all_in_the_menu_selects_every_row(
        self, layers: LayersPanel, layers_scene: MenuScene
    ) -> None:
        layers_scene.select_all()

        assert selected(layers) == {"bandeau", "titre", "logo", *BUTTONS}

    def test_a_click_selects_once_in_the_menu(
        self, layers: LayersPanel, layers_scene: MenuScene
    ) -> None:
        with selection_changes(layers_scene) as changes:
            click(layers, "logo")
            click(layers, "logo")  # nothing changes: nothing is said
            click(layers, "titre")

        assert changes == [["logo"], ["titre"]]

    def test_a_selection_of_the_menu_is_not_sent_back_to_it(
        self, layers: LayersPanel, layers_scene: MenuScene
    ) -> None:
        layers_scene.select_ids(["logo"])

        with selection_changes(layers_scene) as changes:
            layers_scene.select_ids(["titre", "logo"])

        assert changes == [["titre", "logo"]]

    def test_the_selection_is_kept_when_the_rows_are_made_again(
        self, layers: LayersPanel, layers_scene: MenuScene, doc: ProjectDocument, menu: Menu
    ) -> None:
        click(layers, "titre")
        click(layers, "logo", keys=CTRL)

        layers_scene.select_ids(["titre", "logo"])
        reorder_layers(doc, menu.id, list(reversed([e.id for e in menu.elements])))

        assert selected(layers) == {"titre", "logo"}
        assert layers_scene.selected_ids() == ["logo", "titre"]

    def test_a_group_row_selects_all_its_members(
        self, grouped_layers: LayersPanel, layers_scene: MenuScene
    ) -> None:
        click(grouped_layers, GROUP)

        assert layers_scene.selected_ids() == list(BUTTONS)
        assert selected(grouped_layers) == {GROUP}  # the row of the group stands for them

    def test_a_member_row_selects_only_that_member(
        self, grouped_layers: LayersPanel, layers_scene: MenuScene
    ) -> None:
        click(grouped_layers, SCENES)

        assert layers_scene.selected_ids() == [SCENES]
        assert selected(grouped_layers) == {SCENES}

    def test_the_group_row_follows_the_menu_when_all_its_members_are_selected(
        self, grouped_layers: LayersPanel, layers_scene: MenuScene
    ) -> None:
        layers_scene.select_ids([PLAY])  # a click on the canvas selects the whole group
        assert selected(grouped_layers) == {GROUP, *BUTTONS}

        layers_scene.select_ids([PLAY], whole_groups=False)
        assert selected(grouped_layers) == {PLAY}

    def test_a_group_with_a_hidden_member_is_selected_by_its_visible_ones(
        self, grouped_layers: LayersPanel, layers_scene: MenuScene
    ) -> None:
        click(grouped_layers, SCENES, EYE)

        click(grouped_layers, GROUP)

        assert layers_scene.selected_ids() == [PLAY, EXTRAS]
        assert GROUP in selected(grouped_layers)

    def test_nothing_is_selected_without_a_scene(self, layers: LayersPanel) -> None:
        click(layers, "logo")

        layers.follow(None)

        assert selected(layers) == set()

    def test_following_the_same_scene_again_changes_nothing(
        self, layers: LayersPanel, layers_scene: MenuScene
    ) -> None:
        item = row(layers, "logo")
        click(layers, "logo")

        layers.follow(layers_scene)

        assert row(layers, "logo") is item
        assert selected(layers) == {"logo"}

    def test_another_scene_replaces_the_selection(
        self, layers: LayersPanel, layers_scene: MenuScene, doc: ProjectDocument
    ) -> None:
        click(layers, "logo")
        other = MenuScene(doc, doc.project.menus[1].id)
        try:
            layers.follow(other)
            assert selected(layers) == set()

            other.select_ids(["btn-ch1"])
            assert selected(layers) == {"btn-ch1"}

            layers_scene.select_ids(["titre"])  # the scene that is not followed any more
            assert selected(layers) == {"btn-ch1"}
        finally:
            layers.follow(None)
            other.dispose()


# --------------------------------------------------------------------------- #
# Rename
# --------------------------------------------------------------------------- #
def edit(layers: LayersPanel, ident: str, text: str | None) -> QLineEdit | None:
    """Opens the editor of the name of a row and types ``text`` (``None``: nothing)."""
    layers.editItem(row(layers, ident), 0)
    editor = layers.findChild(QLineEdit)
    if editor is not None and text is not None:
        editor.setText(text)
    return editor


def press(widget: QWidget, key: Qt.Key) -> None:
    """A key press; the editors of the views act on it once the events have been processed."""
    QTest.keyClick(widget, key)
    QApplication.processEvents()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)  # the editor closed


class TestRename:
    def test_a_name_typed_in_the_row_is_the_new_name(
        self, layers: LayersPanel, menu: Menu, doc: ProjectDocument
    ) -> None:
        steps = doc.undo_stack.count()

        editor = edit(layers, "logo", "Mon logo")
        assert editor is not None
        press(editor, Qt.Key.Key_Return)

        assert menu.get_element("logo").name == "Mon logo"
        assert row(layers, "logo").text(0) == "Mon logo"
        assert layers.findChild(QLineEdit) is None
        assert doc.undo_stack.count() == steps + 1
        doc.undo_stack.undo()
        assert row(layers, "logo").text(0) == "logo"

    def test_the_editor_starts_on_the_name_shown(self, layers: LayersPanel) -> None:
        editor = edit(layers, "btn-play", None)

        assert editor is not None
        assert editor.text() == "Lire le film"

    def test_the_editor_leaves_the_kind_of_the_row_visible(self, layers: LayersPanel) -> None:
        editor = edit(layers, "logo", None)

        assert editor is not None
        assert editor.geometry().left() > layers.visualItemRect(row(layers, "logo")).left() + 10

    def test_leaving_the_text_as_shown_does_not_name_the_element(
        self, layers: LayersPanel, menu: Menu, doc: ProjectDocument
    ) -> None:
        steps = doc.undo_stack.count()

        editor = edit(layers, "btn-play", None)
        assert editor is not None
        press(editor, Qt.Key.Key_Return)

        assert menu.get_element("btn-play").name == ""
        assert doc.undo_stack.count() == steps

    def test_an_empty_text_removes_the_name(self, layers: LayersPanel, menu: Menu) -> None:
        editor = edit(layers, "logo", "")
        assert editor is not None
        press(editor, Qt.Key.Key_Return)

        assert menu.get_element("logo").name == ""
        assert row(layers, "logo").text(0) == "logo.png"  # what the image shows

    def test_escape_cancels(self, layers: LayersPanel, menu: Menu, doc: ProjectDocument) -> None:
        steps = doc.undo_stack.count()

        editor = edit(layers, "logo", "Autre")
        assert editor is not None
        press(editor, Qt.Key.Key_Escape)

        assert menu.get_element("logo").name == "logo"
        assert doc.undo_stack.count() == steps

    def test_the_name_is_stripped(self, layers: LayersPanel, menu: Menu) -> None:
        editor = edit(layers, "logo", "   Mon logo  ")
        assert editor is not None
        press(editor, Qt.Key.Key_Return)

        assert menu.get_element("logo").name == "Mon logo"

    def test_a_double_click_on_the_name_edits_it(self, layers: LayersPanel) -> None:
        click(layers, "titre")
        QTest.mouseDClick(
            layers.viewport(), Qt.MouseButton.LeftButton, NO_KEYS, cell(layers, "titre")
        )
        QApplication.processEvents()

        assert layers.findChild(QLineEdit) is not None

    def test_f2_edits_the_current_row(self, layers: LayersPanel) -> None:
        click(layers, "titre")

        QTest.keyClick(layers, Qt.Key.Key_F2)

        editor = layers.findChild(QLineEdit)
        assert editor is not None
        assert editor.text() == "titre"

    def test_f2_does_not_wait_for_the_platform_to_make_it_the_edit_key(
        self, layers: LayersPanel
    ) -> None:
        # Qt makes F2 the key that edits everywhere but on macOS, where Return is: without the
        # key among the triggers, as it is there, F2 (the key of the guide) must still edit.
        layers.setEditTriggers(QAbstractItemView.EditTrigger.DoubleClicked)
        click(layers, "titre")

        QTest.keyClick(layers, Qt.Key.Key_F2)

        editor = layers.findChild(QLineEdit)
        assert editor is not None
        assert editor.text() == "titre"

    def test_f2_on_a_group_opens_nothing(self, grouped_layers: LayersPanel) -> None:
        grouped_layers.setCurrentItem(row(grouped_layers, GROUP))

        QTest.keyClick(grouped_layers, Qt.Key.Key_F2)

        assert grouped_layers.findChild(QLineEdit) is None

    @pytest.mark.parametrize("key", [Qt.Key.Key_F2, Qt.Key.Key_Return], ids=["F2", "Return"])
    @pytest.mark.parametrize("hidden", ["by the filter", "in a closed group"])
    def test_a_row_that_is_not_seen_is_not_renamed(
        self, grouped_layers: LayersPanel, hidden: str, key: Qt.Key
    ) -> None:
        """The line of its name was a sliver at the top of the list, which renamed what was not
        seen.
        """
        grouped_layers.setCurrentItem(row(grouped_layers, EXTRAS))
        if hidden == "by the filter":
            grouped_layers.set_filter("titre")
        else:
            row(grouped_layers, GROUP).setExpanded(False)

        QTest.keyClick(grouped_layers, key)  # Return is the key that edits on macOS

        assert grouped_layers.findChild(QLineEdit) is None

    def test_a_row_scrolled_out_of_view_comes_into_view_to_be_renamed(
        self, layers: LayersPanel
    ) -> None:
        """The line of its name opened above the list, out of sight, which renamed it unseen."""
        layers.resize(layers.width(), 3 * layers.sizeHintForRow(0))
        layers.setCurrentItem(row(layers, "titre"))
        QApplication.processEvents()
        bar = layers.verticalScrollBar()
        bar.setValue(bar.minimum())  # away from the row, as the wheel would leave it
        assert not layers.viewport().rect().intersects(layers.visualItemRect(row(layers, "titre")))

        QTest.keyClick(layers, Qt.Key.Key_F2)
        QApplication.processEvents()

        editor = layers.findChild(QLineEdit)
        assert editor is not None and editor.text() == "titre"
        assert layers.viewport().rect().contains(editor.geometry())

    def test_f2_without_a_current_row_opens_nothing(self, layers: LayersPanel) -> None:
        layers.clearSelection()
        layers.setCurrentItem(None)
        assert layers.currentItem() is None

        QTest.keyClick(layers, Qt.Key.Key_F2)

        assert layers.findChild(QLineEdit) is None

    def test_f2_while_editing_leaves_the_one_editor(self, layers: LayersPanel) -> None:
        assert edit(layers, "logo", None) is not None

        QTest.keyClick(layers, Qt.Key.Key_F2)  # reaches the panel when the editor lets it by

        assert len(layers.findChildren(QLineEdit)) == 1

    def test_the_other_keys_still_reach_the_view(self, layers: LayersPanel) -> None:
        click(layers, "titre")
        before = layers.currentItem()

        QTest.keyClick(layers, Qt.Key.Key_Up)

        assert layers.currentItem() is not before
        assert layers.findChild(QLineEdit) is None

    def test_a_group_has_no_name_to_edit(self, grouped_layers: LayersPanel) -> None:
        grouped_layers.editItem(row(grouped_layers, GROUP), 0)

        assert grouped_layers.findChild(QLineEdit) is None

    def test_the_eye_and_the_lock_cannot_be_edited(self, layers: LayersPanel) -> None:
        layers.editItem(row(layers, "logo"), EYE)
        layers.editItem(row(layers, "logo"), LOCK)

        assert layers.findChild(QLineEdit) is None
